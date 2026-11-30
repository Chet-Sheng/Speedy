#!/usr/bin/env -S uv run --quiet --script
# /// script
# requires-python = ">=3.11"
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


def pick_backend(backend: str) -> str:
    if backend != "auto":
        return backend
    if sys.platform == "darwin" and os.uname().machine == "arm64":
        try:
            import mlx_whisper  # noqa: F401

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
        if self.backend == "mlx":
            self.repo = MLX_REPOS.get(model, model)
            log(f"[voice_input] loading {self.repo!r} with MLX (GPU) ...")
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
            log(f"[voice_input] loading {model!r} with faster-whisper on {device}/{compute_type} ...")
            self.model = WhisperModel(model, device=device, compute_type=compute_type,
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
            import mlx_whisper

            r = mlx_whisper.transcribe(audio, path_or_hf_repo=self.repo, language=language,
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
            try:
                res = tr.transcribe(audio, lang)
            except Exception as e:  # report, keep serving
                return self._json(500, {"error": repr(e)})
            log(f"[voice_input] {res['audio_seconds']}s audio -> {res['seconds']}s [{res['language']}] {res['text'][:80]}")
            self._json(200, res)

    httpd = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    log(f"[voice_input] listening on http://127.0.0.1:{args.port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


# --------------------------------------------------------------------------- client

def url(port: int, path: str) -> str:
    return f"http://127.0.0.1:{port}{path}"


def health(port: int) -> dict | None:
    try:
        with urllib.request.urlopen(url(port, "/health"), timeout=0.5) as r:
            return json.load(r)
    except Exception:
        return None


def ensure_server(args, wait: bool = True) -> bool:
    """Start the server in the background if it is not running."""
    if health(args.port):
        return True
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    lock = STATE_DIR / "starting"
    if not lock.exists() or time.time() - lock.stat().st_mtime > 300:
        lock.touch()
        logf = open(STATE_DIR / "server.log", "ab")
        cmd = [sys.executable, str(SCRIPT), "--port", str(args.port), "--model", args.model, "serve"]
        subprocess.Popen(cmd, stdout=logf, stderr=logf, stdin=subprocess.DEVNULL, start_new_session=True)
    if not wait:
        return False
    deadline = time.time() + 600  # first run may download the model
    while time.time() < deadline:
        if health(args.port):
            lock.unlink(missing_ok=True)
            return True
        time.sleep(0.3)
    return False


def remote_transcribe(args, audio) -> dict:
    q = f"?language={args.language}" if args.language else ""
    req = urllib.request.Request(url(args.port, "/transcribe" + q), data=audio.astype("<f4").tobytes(),
                                 headers={"Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return json.load(r)


class Recorder:
    def __init__(self):
        import sounddevice as sd

        self.q: queue.Queue = queue.Queue()
        self.level = 0.0
        self.stream = sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32", callback=self._cb)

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
        tty_print("\r\n  starting local speech model (first time can take a while)…\r\n")
        threading.Thread(target=ensure_server, args=(args,), daemon=True).start()
    action, audio = record_interactive(args)
    if action == "editor":
        run_fallback_editor(path)
    if action == "cancel":
        return
    tty_print("  transcribing…")
    if not ensure_server(args):
        tty_print("\r\n  server did not start, see ~/.cache/voice_input/server.log\r\n")
        time.sleep(2)
        return
    res = remote_transcribe(args, audio)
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
        threading.Thread(target=ensure_server, args=(args,), daemon=True).start()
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
            res = remote_transcribe(args, audio)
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
    if pick_backend(args.backend) == "mlx":
        from huggingface_hub import snapshot_download

        out = snapshot_download(MLX_REPOS.get(args.model, args.model), local_dir=args.out)
    else:
        from faster_whisper.utils import download_model

        out = download_model(args.model, output_dir=args.out)
    print(out)


def cmd_status(args):
    h = health(args.port)
    print(json.dumps(h, ensure_ascii=False) if h else "not running")


def cmd_stop(args):
    try:
        urllib.request.urlopen(urllib.request.Request(url(args.port, "/shutdown"), data=b""), timeout=2)
        print("stopped")
    except Exception:
        print("not running")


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
    sub.add_parser("stop").set_defaults(fn=cmd_stop)

    args = ap.parse_args()
    args.fn(args)


if __name__ == "__main__":
    main()
