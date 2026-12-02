#!/usr/bin/env -S uv run --quiet --python >=3.9 --script
# /// script
# requires-python = ">=3.9"
# dependencies = [
#   "faster-whisper>=1.1.0",
#   "mlx-whisper>=0.4.2; sys_platform == 'darwin' and platform_machine == 'arm64'",
#   "sounddevice>=0.4.6",
#   "numpy",
#   "opencc-python-reimplemented",
#   "pynput>=1.7.6",
# ]
# ///
"""Local, offline voice input (English + Chinese) for Claude Code.

A small local server keeps a Whisper model loaded, bound to 127.0.0.1 only.
On Apple Silicon it runs on the GPU through MLX (mlx-whisper); elsewhere it
uses faster-whisper (CPU int8, or CUDA when present). Clients record from the microphone and send raw audio to it.
No audio ever leaves the machine.

Subcommands (see README.md):
  serve        run the transcription server in the foreground
  edit FILE    used as $VISUAL for Claude Code: Ctrl+G -> record -> text lands
               in the prompt box
  once         record once, print the text and copy it to the clipboard
  hotkey       global hotkey: press to start, press again to stop; the text is
               pasted into whatever window has focus (e.g. the VS Code extension)
  file PATH    transcribe an audio file (for testing)
  download     download the model into a local folder (for offline machines)
  status       show whether the server is up and which model it holds
  stop         stop the background server
"""

from __future__ import annotations

import argparse
import json
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

SAMPLE_RATE = 16_000
DEFAULT_PORT = int(os.environ.get("VOICE_INPUT_PORT", "8765"))
DEFAULT_MODEL = os.environ.get("VOICE_INPUT_MODEL", "large-v3-turbo")
STATE_DIR = Path(os.environ.get("VOICE_INPUT_HOME", Path.home() / ".cache" / "voice_input"))
VOCAB_FILE = Path(os.environ.get("VOICE_INPUT_VOCAB", Path.home() / ".config" / "voice_input" / "vocab.txt"))
SCRIPT = Path(__file__).resolve()

# A short bilingual prompt nudges Whisper to keep English terms in English inside
# Chinese sentences, and to write Simplified rather than Traditional characters.
BASE_PROMPT = "以下是普通话和English混合的句子，使用简体中文。我在用Claude Code修改Python代码，帮我refactor这个function。"

# Phrases Whisper is known to invent on silence or noise (it learned them from
# subtitle credits). Dropped when they are the whole output.
HALLUCINATIONS = {
    "字幕由amara.org社区提供", "请不吝点赞 订阅 转发 打赏支持明镜与点点栏目",
    "谢谢观看", "谢谢大家", "thank you.", "thanks for watching!", "thank you for watching.",
    "you", "bye.", "优优独播剧场——yoyo television series exclusive",
}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# --------------------------------------------------------------------------- server

MLX_REPOS = {
    "large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
    "turbo": "mlx-community/whisper-large-v3-turbo",
    "large-v3": "mlx-community/whisper-large-v3-mlx",
    "medium": "mlx-community/whisper-medium-mlx",
    "small": "mlx-community/whisper-small-mlx",
    "base": "mlx-community/whisper-base-mlx",
    "tiny": "mlx-community/whisper-tiny-mlx",
}


# Exact commits of the default models. Without a pin, every server start asks
# Hugging Face for the latest version and silently pulls in any upstream change.
PINNED = {
    "mlx-community/whisper-large-v3-turbo": "a4aaeec0636e6fef84abdcbe3544cb2bf7e9f6fb",
    "mobiuslabsgmbh/faster-whisper-large-v3-turbo": "0a363e9161cbc7ed1431c9597a8ceaf0c4f78fcf",
}
FW_FILES = ["config.json", "preprocessor_config.json", "model.bin", "tokenizer.json", "vocabulary.*"]


def model_repo(model: str, backend: str) -> str:
    if backend == "mlx":
        return MLX_REPOS.get(model, model)
    from faster_whisper.utils import _MODELS

    return _MODELS.get(model, model)


def resolve_model(model: str, backend: str, out_dir: str | None = None) -> str:
    """Return a local folder holding the model.

    A local folder is used as is. Otherwise the Hugging Face cache is read with
    no network access at all; only if the model is not cached yet is it
    downloaded, once, at the pinned commit.
    """
    local = Path(model).expanduser()
    if local.is_dir():
        return str(local)
    from huggingface_hub import snapshot_download

    repo = model_repo(model, backend)
    rev = PINNED.get(repo)
    patterns = None if backend == "mlx" else FW_FILES
    if out_dir is None:
        try:
            return snapshot_download(repo, revision=rev, allow_patterns=patterns, local_files_only=True)
        except Exception:
            log(f"[voice_input] {repo} not in cache, downloading it once ({rev or 'latest'}) ...")
    return snapshot_download(repo, revision=rev, allow_patterns=patterns, local_dir=out_dir)


def import_mlx_whisper():
    """Import mlx_whisper without its word-timestamp module.

    mlx_whisper.timing pulls in numba and scipy, which take up to 6 s to import
    when they are not in the OS file cache (after a reboot or an idle exit).
    Word timestamps are never used here, so a stub stands in for it.
    """
    import types

    if "mlx_whisper" not in sys.modules and "mlx_whisper.timing" not in sys.modules:
        stub = types.ModuleType("mlx_whisper.timing")
        stub.add_word_timestamps = None
        sys.modules["mlx_whisper.timing"] = stub
    import mlx_whisper

    return mlx_whisper


def pick_backend(backend: str) -> str:
    if backend != "auto":
        return backend
    if sys.platform == "darwin" and os.uname().machine == "arm64":
        try:
            import_mlx_whisper()
            return "mlx"
        except ImportError:
            pass
    return "faster-whisper"


class Transcriber:
    def __init__(self, model: str, backend: str, device: str, compute_type: str):
        import numpy as np

        self.backend = pick_backend(backend)
        self.name = model
        self.lock = threading.Lock()
        t = time.time()
        path = resolve_model(model, self.backend)
        if self.backend == "mlx":
            self.repo = path  # a local folder, so mlx_whisper never goes online
            log(f"[voice_input] loading {path} with MLX (GPU) ...")
        else:
            from faster_whisper import WhisperModel

            if device == "auto":
                device = "cpu"
                try:
                    import ctranslate2

                    if ctranslate2.get_cuda_device_count() > 0:
                        device = "cuda"
                except Exception:
                    pass
            if compute_type == "auto":
                compute_type = "float16" if device == "cuda" else "int8"
            log(f"[voice_input] loading {path} with faster-whisper on {device}/{compute_type} ...")
            self.model = WhisperModel(path, device=device, compute_type=compute_type,
                                      cpu_threads=max(1, (os.cpu_count() or 4) - 1))
        self._run(np.zeros(SAMPLE_RATE, dtype=np.float32), "en")  # load + warm up
        log(f"[voice_input] model ready in {time.time() - t:.1f}s")
        try:
            import opencc

            self.t2s = opencc.OpenCC("t2s").convert
        except Exception:
            self.t2s = lambda s: s

    def _run(self, audio, language):
        """Returns (list of segment texts, detected language)."""
        if self.backend == "mlx":
            r = import_mlx_whisper().transcribe(audio, path_or_hf_repo=self.repo, language=language,
                                       initial_prompt=self.prompt(), condition_on_previous_text=False,
                                       verbose=None)
            return [s["text"].strip() for s in r.get("segments", [])], r.get("language")
        segments, info = self.model.transcribe(
            audio, language=language, task="transcribe", beam_size=5,
            vad_filter=True, vad_parameters={"min_silence_duration_ms": 500},
            condition_on_previous_text=False, initial_prompt=self.prompt(),
        )
        return [s.text.strip() for s in segments], info.language

    def prompt(self) -> str:
        p = BASE_PROMPT
        if VOCAB_FILE.exists():
            words = [w.strip() for w in VOCAB_FILE.read_text(encoding="utf-8").splitlines()
                     if w.strip() and not w.startswith("#")]
            if words:
                p += " " + ", ".join(words)
        return p

    def transcribe(self, audio, language: str | None) -> dict:
        import numpy as np

        if audio.size < SAMPLE_RATE * 0.3 or float(np.sqrt(np.mean(audio ** 2))) < 0.002:
            return {"text": "", "language": None, "seconds": 0.0, "audio_seconds": audio.size / SAMPLE_RATE}
        t = time.time()
        with self.lock:
            parts, lang = self._run(audio, language or None)
        text = join_segments(parts)
        if lang in ("zh", "yue"):
            text = self.t2s(text)
        if text.strip().lower() in HALLUCINATIONS:
            text = ""
        return {"text": text, "language": lang,
                "seconds": round(time.time() - t, 2), "audio_seconds": round(audio.size / SAMPLE_RATE, 2)}


def join_segments(parts: list[str]) -> str:
    """Join with a space only between two Latin-script ends; CJK needs none."""
    out = ""
    for p in filter(None, parts):
        if out and out[-1].isascii() and p[0].isascii() and out[-1] not in " \n":
            out += " "
        out += p
    return out


def serve(args):
    import numpy as np
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    tr = Transcriber(args.model, args.backend, args.device, args.compute_type)
    last_used = [time.time()]

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *a):  # keep stderr quiet
            pass

        def _json(self, code, obj):
            body = json.dumps(obj, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/health":
                self._json(200, {"ok": True, "model": tr.name, "backend": tr.backend, "pid": os.getpid()})
            else:
                self._json(404, {"error": "not found"})

        def do_POST(self):
            from urllib.parse import parse_qs, urlparse

            u = urlparse(self.path)
            if u.path == "/shutdown":
                self._json(200, {"ok": True})
                threading.Thread(target=httpd.shutdown, daemon=True).start()
                return
            if u.path != "/transcribe":
                return self._json(404, {"error": "not found"})
            n = int(self.headers.get("Content-Length", "0"))
            audio = np.frombuffer(self.rfile.read(n), dtype="<f4").astype(np.float32)
            lang = (parse_qs(u.query).get("language") or [None])[0]
            last_used[0] = time.time()
            try:
                res = tr.transcribe(audio, lang)
            except Exception as e:  # report, keep serving
                return self._json(500, {"error": repr(e)})
            finally:
                last_used[0] = time.time()
            log(f"[voice_input] {res['audio_seconds']}s audio -> {res['seconds']}s [{res['language']}] {res['text'][:80]}")
            self._json(200, res)

    def idle_watch(limit: float):
        # Exit when unused, so the model (about 2.3 GB) does not sit in memory
        # for days. The next use loads it again from disk in a few seconds.
        while True:
            time.sleep(min(30.0, limit))
            if not tr.lock.locked() and time.time() - last_used[0] > limit:
                log(f"[voice_input] idle for {limit / 60:g} min, exiting to free memory")
                httpd.shutdown()
                return

    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    log(f"[voice_input] listening on http://127.0.0.1:{args.port}"
        + (f", exits after {args.idle_minutes:g} min idle" if args.idle_minutes > 0 else ""))
    if args.idle_minutes > 0:
        threading.Thread(target=idle_watch, args=(args.idle_minutes * 60,), daemon=True).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    httpd.server_close()
    sys.stderr.flush()
    os._exit(0)  # do not wait on threads left behind by the ML runtime


# --------------------------------------------------------------------------- client

# Talk to 127.0.0.1 directly. Company machines often set HTTP(S)_PROXY, and
# urllib would otherwise send even local requests through the proxy.
_local = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def url(port: int, path: str) -> str:
    return f"http://127.0.0.1:{port}{path}"


def health(port: int) -> dict | None:
    try:
        with _local.open(url(port, "/health"), timeout=0.5) as r:
            return json.load(r)
    except Exception:
        return None


class ServerError(RuntimeError):
    pass


_spawned: dict[int, subprocess.Popen] = {}  # servers started by this process


def _server_alive(pid: int) -> bool:
    proc = _spawned.get(pid)
    if proc is not None:
        return proc.poll() is None
    try:
        cmd = subprocess.run(["ps", "-o", "command=", "-p", str(pid)], capture_output=True, text=True).stdout
    except OSError:
        return False
    return _is_voice_cmd(cmd.strip(), "serve")


def _log_tail(path: Path, start: int, n: int = 6) -> str:
    try:
        with open(path, "rb") as f:
            f.seek(start)
            lines = [l for l in f.read().decode(errors="replace").splitlines() if l.strip()]
    except OSError:
        return ""
    return "\n".join(lines[-n:])


def ensure_server(args, wait: bool = True) -> bool:
    """Start the server in the background if it is not running.

    With wait=True, return once it answers, or raise ServerError as soon as the
    server process exits (bad model path, port in use, out of memory, ...).
    """
    if health(args.port):
        return True
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    pid_file = STATE_DIR / "server.pid"
    log_path = STATE_DIR / "server.log"
    log_start = log_path.stat().st_size if log_path.exists() else 0
    try:
        pid = int(pid_file.read_text())
    except (OSError, ValueError):
        pid = 0
    if not (pid and _server_alive(pid)):
        logf = open(log_path, "ab")
        cmd = [sys.executable, str(SCRIPT), "--port", str(args.port), "--model", args.model, "serve"]
        proc = subprocess.Popen(cmd, stdout=logf, stderr=logf, stdin=subprocess.DEVNULL, start_new_session=True)
        logf.close()
        pid = proc.pid
        _spawned[pid] = proc
        pid_file.write_text(str(pid))
    if not wait:
        return False
    deadline = time.time() + 1800  # a first run may be downloading the model
    while time.time() < deadline:
        if health(args.port):
            return True
        if not _server_alive(pid):
            if health(args.port):  # it was a duplicate that lost the race for the port
                return True
            tail = _log_tail(log_path, log_start)
            raise ServerError(f"speech server exited during startup. Log: {log_path}" + (f"\n{tail}" if tail else ""))
        time.sleep(0.3)
    raise ServerError(f"speech server did not become ready in 30 min. Log: {log_path}")


def _preload(args):
    """Start loading the model while the user is still speaking."""
    try:
        ensure_server(args, wait=False)
    except Exception:
        pass


def remote_transcribe(args, audio) -> dict:
    q = f"?language={args.language}" if args.language else ""
    req = urllib.request.Request(url(args.port, "/transcribe" + q), data=audio.astype("<f4").tobytes(),
                                 headers={"Content-Type": "application/octet-stream"})
    with _local.open(req, timeout=300) as r:
        return json.load(r)


def _microphone() -> int | str | None:
    """Return the sounddevice input from VOICE_INPUT_MIC: an index, a name substring, or None for the default."""
    mic = os.environ.get("VOICE_INPUT_MIC") or None
    return int(mic) if mic and mic.isdigit() else mic


class Recorder:
    def __init__(self):
        import sounddevice as sd

        self.q: queue.Queue = queue.Queue()
        self.level = 0.0
        self.stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                                     callback=self._cb, device=_microphone())

    def _cb(self, data, frames, t, status):
        self.q.put(data.copy())
        self.level = float(abs(data).max())

    def start(self):
        self.t0 = time.time()
        self.stream.start()

    def stop(self):
        import numpy as np

        self.stream.stop()
        self.stream.close()
        chunks = []
        while not self.q.empty():
            chunks.append(self.q.get())
        return np.concatenate(chunks)[:, 0] if chunks else np.zeros(0, dtype=np.float32)


def read_key_tty(tty) -> str:
    return os.read(tty.fileno(), 8).decode(errors="ignore")


def record_interactive(args) -> tuple[str, object | None]:
    """Record until a key is pressed. Returns (action, audio)."""
    import termios
    import tty as ttymod

    tty = open("/dev/tty", "r+b", buffering=0)
    out = lambda s: (tty.write(s.encode()), tty.flush())
    old = termios.tcgetattr(tty)
    rec = Recorder()
    action = "stop"
    try:
        ttymod.setcbreak(tty)
        rec.start()
        out("\r\n  \x1b[1;31m●\x1b[0m Recording (中文 / English) — "
            "\x1b[1mEnter\x1b[0m/Space: done   \x1b[1mEsc\x1b[0m: cancel   \x1b[1me\x1b[0m: text editor\r\n")
        import select

        while True:
            r, _, _ = select.select([tty], [], [], 0.1)
            if r:
                k = read_key_tty(tty)
                if k in ("\r", "\n", " "):
                    break
                if k.startswith("\x1b") or k in ("q", "\x03"):
                    action = "cancel"
                    break
                if k == "e":
                    action = "editor"
                    break
            bar = "▮" * min(20, int(rec.level * 60))
            out(f"\r  {time.time() - rec.t0:5.1f}s  {bar:<20}")
            if args.max_seconds and time.time() - rec.t0 > args.max_seconds:
                break
        audio = rec.stop()
    finally:
        termios.tcsetattr(tty, termios.TCSADRAIN, old)
    out("\r\n")
    tty.close()
    return action, audio


def tty_print(s: str):
    try:
        with open("/dev/tty", "w") as t:
            t.write(s)
    except OSError:
        log(s)


def run_fallback_editor(path: str):
    ed = os.environ.get("VOICE_INPUT_FALLBACK_EDITOR") or "vi"
    os.execvp("sh", ["sh", "-c", f'{ed} "$1"', "sh", path])


def cmd_edit(args):
    """$VISUAL hook. Claude Code writes the current prompt to FILE and waits."""
    path = args.file
    # Claude Code names its file claude-prompt-<id>.md. Anything else (git commit
    # messages, crontab, ...) goes to a normal editor, so $VISUAL can stay set.
    is_claude = Path(path).name.startswith("claude-prompt") or os.environ.get("VOICE_INPUT_ANY_FILE")
    if not is_claude or not os.isatty(sys.stdin.fileno()) or os.environ.get("VOICE_INPUT_DISABLE"):
        run_fallback_editor(path)
    if not health(args.port):
        tty_print("\r\n  loading local speech model…\r\n")
        _preload(args)
    action, audio = record_interactive(args)
    if action == "editor":
        run_fallback_editor(path)
    if action == "cancel":
        return
    tty_print("  transcribing…")
    try:
        ensure_server(args)
        res = remote_transcribe(args, audio)
    except Exception as e:
        tty_print("\r\n  " + str(e).replace("\n", "\r\n  ") + "\r\n  (press any key)")
        try:
            with open("/dev/tty", "rb", buffering=0) as t:
                import termios
                import tty as ttymod

                old = termios.tcgetattr(t)
                ttymod.setcbreak(t)
                try:
                    os.read(t.fileno(), 8)
                finally:
                    termios.tcsetattr(t, termios.TCSADRAIN, old)
        except OSError:
            time.sleep(3)
        return
    text = res.get("text", "").strip()
    if not text:
        return
    p = Path(path)
    old = p.read_text(encoding="utf-8") if p.exists() else ""
    old = old.rstrip()
    p.write_text(old + (" " if old else "") + text, encoding="utf-8")


def copy_clipboard(text: str):
    if shutil.which("pbcopy"):
        subprocess.run(["pbcopy"], input=text.encode(), check=False)
    elif shutil.which("wl-copy"):
        subprocess.run(["wl-copy"], input=text.encode(), check=False)
    elif shutil.which("xclip"):
        subprocess.run(["xclip", "-selection", "clipboard"], input=text.encode(), check=False)


def cmd_once(args):
    if not health(args.port):
        _preload(args)
    action, audio = record_interactive(args)
    if action != "stop":
        return
    ensure_server(args)
    res = remote_transcribe(args, audio)
    text = res.get("text", "")
    copy_clipboard(text)
    print(text)
    log(f"[{res.get('language')}] {res.get('audio_seconds')}s audio, {res.get('seconds')}s to transcribe; copied")


def notify(msg: str):
    if sys.platform == "darwin":
        subprocess.Popen(["osascript", "-e", f'display notification "{msg}" with title "voice_input"'],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cmd_hotkey(args):
    from pynput import keyboard

    ensure_server(args)
    kb = keyboard.Controller()
    paste_mod = keyboard.Key.cmd if sys.platform == "darwin" else keyboard.Key.ctrl
    state = {"rec": None}
    busy = threading.Lock()

    def finish(rec):
        with busy:
            audio = rec.stop()
            try:
                ensure_server(args)  # it may have exited while idle
                res = remote_transcribe(args, audio)
            except Exception as e:
                log(f"[voice_input] {e}")
                notify("transcription failed, see the terminal")
                return
            text = res.get("text", "").strip()
            log(f"[{res.get('language')}] {text}")
            if not text:
                return
            copy_clipboard(text)
            time.sleep(0.05)
            with kb.pressed(paste_mod):
                kb.press("v")
                kb.release("v")

    def toggle():
        if state["rec"] is None:
            _preload(args)
            state["rec"] = Recorder()
            state["rec"].start()
            log("● recording")
            if args.sound and sys.platform == "darwin":
                subprocess.Popen(["afplay", "/System/Library/Sounds/Tink.aiff"])
        else:
            rec, state["rec"] = state["rec"], None
            log("■ stopped, transcribing")
            if args.sound and sys.platform == "darwin":
                subprocess.Popen(["afplay", "/System/Library/Sounds/Pop.aiff"])
            threading.Thread(target=finish, args=(rec,), daemon=True).start()

    log(f"[voice_input] hotkey {args.key} toggles recording; text is pasted into the focused window. Ctrl+C to quit.")
    with keyboard.GlobalHotKeys({args.key: toggle}) as h:
        h.join()


def cmd_file(args):
    from faster_whisper.audio import decode_audio

    audio = decode_audio(args.path, sampling_rate=SAMPLE_RATE)
    ensure_server(args)
    res = remote_transcribe(args, audio)
    print(json.dumps(res, ensure_ascii=False, indent=2))


def cmd_download(args):
    """Fetch the model for the chosen backend into --out, for machines that cannot reach Hugging Face."""
    print(resolve_model(args.model, pick_backend(args.backend), out_dir=args.out))


def cmd_status(args):
    h = health(args.port)
    if not h:
        stuck = _voice_pids("serve")
        print(f"not answering; server processes: {sorted(stuck)} (run `stop`)" if stuck else "not running")
        return
    rss = subprocess.run(["ps", "-o", "rss=", "-p", str(h["pid"])], capture_output=True, text=True).stdout.strip()
    mem = f", resident memory {int(rss) / 1024 / 1024:.1f} GB" if rss.isdigit() else ""
    print(f"running: pid {h['pid']}, model {h['model']} ({h['backend']}){mem}")


def _is_voice_cmd(command: str, what: str) -> bool:
    """True for `<python> .../voice_input.py [options] <what>`; not for shells or editors
    that merely mention it."""
    tok = command.split()
    return (len(tok) >= 3 and "python" in os.path.basename(tok[0]).lower()
            and tok[1].endswith("voice_input.py") and what in tok[2:])


def _voice_pids(what: str) -> set[int]:
    """PIDs of voice_input processes running `what` (serve / hotkey), found by command line."""
    try:
        out = subprocess.run(["ps", "-axo", "pid=,command="], capture_output=True, text=True).stdout
    except OSError:
        return set()
    pids = set()
    for line in out.splitlines():
        pid, _, cmd = line.strip().partition(" ")
        if pid.isdigit() and _is_voice_cmd(cmd, what):
            pids.add(int(pid))
    return pids - {os.getpid()}


def cmd_stop(args):
    """Stop the server (and with --all, hotkey listeners). No PID needed.

    Asks the server to exit; if it is stuck, sends SIGTERM, then SIGKILL.
    """
    import signal

    targets = _voice_pids("serve") | (_voice_pids("hotkey") if args.all else set())
    try:
        targets.add(int((STATE_DIR / "server.pid").read_text()))
    except (OSError, ValueError):
        pass
    targets = {p for p in targets if _server_alive(p) or p in _voice_pids("hotkey")}
    try:
        _local.open(urllib.request.Request(url(args.port, "/shutdown"), data=b""), timeout=2)
    except Exception:
        pass
    if not targets:
        print("not running")
        return
    for sig, wait in ((None, 3.0), (signal.SIGTERM, 3.0), (signal.SIGKILL, 1.0)):
        if sig is not None:
            for p in targets:
                try:
                    os.kill(p, sig)
                except ProcessLookupError:
                    pass
        deadline = time.time() + wait
        while time.time() < deadline:
            targets = {p for p in targets if _pid_exists(p)}
            if not targets:
                print("stopped")
                return
            time.sleep(0.1)
    print(f"could not stop: {sorted(targets)}")


def _pid_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    # a zombie still "exists" to kill(0); ps reports it as Z
    st = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], capture_output=True, text=True).stdout.strip()
    return bool(st) and not st.startswith("Z")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=DEFAULT_PORT)
    ap.add_argument("--model", default=DEFAULT_MODEL,
                    help="model name (large-v3-turbo, medium, small, ...) or a local model folder")
    ap.add_argument("--language", default=os.environ.get("VOICE_INPUT_LANGUAGE") or None,
                    help="force a language (zh, en). Default: auto-detect")
    ap.add_argument("--max-seconds", type=float, default=300)
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("serve")
    s.add_argument("--backend", default=os.environ.get("VOICE_INPUT_BACKEND", "auto"),
                   choices=["auto", "mlx", "faster-whisper"])
    s.add_argument("--idle-minutes", type=float, default=float(os.environ.get("VOICE_INPUT_IDLE_MINUTES", "5")),
                   help="exit after this many minutes without a request (0 = never)")
    s.add_argument("--device", default="auto")
    s.add_argument("--compute-type", default="auto")
    s.set_defaults(fn=serve)

    s = sub.add_parser("edit")
    s.add_argument("file")
    s.set_defaults(fn=cmd_edit)

    sub.add_parser("once").set_defaults(fn=cmd_once)

    s = sub.add_parser("hotkey")
    s.add_argument("--key", default="<ctrl>+<alt>+<space>", help="pynput hotkey string")
    s.add_argument("--no-sound", dest="sound", action="store_false")
    s.set_defaults(fn=cmd_hotkey)

    s = sub.add_parser("file")
    s.add_argument("path")
    s.set_defaults(fn=cmd_file)

    s = sub.add_parser("download")
    s.add_argument("--backend", default="auto", choices=["auto", "mlx", "faster-whisper"])
    s.add_argument("--out", required=True)
    s.set_defaults(fn=cmd_download)

    sub.add_parser("status").set_defaults(fn=cmd_status)
    s = sub.add_parser("stop", help="stop the background server, even if it is stuck")
    s.add_argument("--all", action="store_true", help="also stop running `hotkey` listeners")
    s.set_defaults(fn=cmd_stop)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
