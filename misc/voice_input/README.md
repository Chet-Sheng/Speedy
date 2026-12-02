# voice_input

Local voice input for Claude Code, in English, Chinese, or a mix of both.
Press **Ctrl+G** in the Claude Code prompt box and speak. Press **Enter** and the
text appears in the prompt box. Review it, then send it.

Transcription runs on this machine. Audio never goes to Claude, OpenAI, or any
other service. The only network access is downloading the model the first
time it is needed, from Hugging Face. After that it loads from disk with no
network access. On a machine that can't reach Hugging Face, see "Offline
machines" below.

## How it works

```
Claude Code ──Ctrl+G──▶ $VISUAL = voice-editor claude-prompt-XXXX.md
                              │ records the mic until Enter
                              ▼
                     POST 127.0.0.1:8765/transcribe   (raw 16 kHz float32)
                              │
                     voice_input.py serve   (Whisper large-v3-turbo, loaded until 5 min idle)
                              │ text
                              ▼
            appended to claude-prompt-XXXX.md ──▶ editor exits ──▶ text is in the prompt box
```

- **Server** (`serve`): holds the model in memory and listens on `127.0.0.1`
  only. Logs go to `~/.cache/voice_input/server.log`.
- **Backend**: on Apple Silicon, `mlx-whisper` on the GPU. Elsewhere,
  `faster-whisper` on the CPU (int8), or on CUDA if there is one.
- **Mixed Chinese and English**: the language is detected automatically. A
  bilingual prompt keeps English terms in English inside Chinese sentences.
  Chinese output is converted to Simplified with OpenCC. Common Whisper
  "silence hallucinations" such as "谢谢观看" are dropped.

### When things run, and what they cost

Nothing runs at login, at boot, or when a terminal opens. Setting `VISUAL` only
sets an environment variable. The server starts only when you use voice input:
Ctrl+G in Claude Code, `once`, `hotkey` or `file`.

| event | what happens |
|---|---|
| very first use | `uv` builds the Python environment (about 900 MB), the model is downloaded (about 1.5 GB), then loaded |
| first use after a reboot or idle exit | the server starts and loads the model from disk: about 2.8 s on an M4. It starts as soon as recording starts, so usually it is ready before you finish speaking |
| server running and idle | 0% CPU, **about 2.3 GB of memory** (measured on an M4 with MLX) |
| 5 min with no transcription | the server exits and gives the memory back (`VOICE_INPUT_IDLE_MINUTES`, 0 = never) |
| server fails to start | the error and the last lines of the log are shown at once; the prompt is unchanged |

Where things are kept (normal caches with no expiry, kept across reboots;
`uv cache clean` or deleting the folder removes them):

| what | where |
|---|---|
| model | `~/.cache/huggingface/hub/models--mlx-community--whisper-large-v3-turbo` (Apple Silicon) or `models--mobiuslabsgmbh--faster-whisper-large-v3-turbo` (other machines); `HF_HOME` moves it |
| Python environment | `~/.cache/uv/environments-v2/voice-input-*` |
| server log, pid | `~/.cache/voice_input/` |

**Model and safety.** The default model is OpenAI's Whisper large-v3-turbo (MIT
license), in a community conversion: `mlx-community` for MLX, `mobiuslabsgmbh`
for faster-whisper. Both are plain weight files (safetensors / CTranslate2),
not pickles, so loading them runs no code. The default model is pinned to an
exact commit (`PINNED` in `voice_input.py`), so an upstream change is never
pulled in silently. Other model names are downloaded at their latest commit
the first time, then always loaded from the cache.

The client ignores `HTTP(S)_PROXY` for its requests to `127.0.0.1`.

`mlx-whisper` depends on numba and scipy, for word timestamps. They are
installed with it but never imported: word timestamps aren't used, and skipping
them cuts the server start from 8–10 s to under 3 s.

The launchers ask `uv` for any Python ≥ 3.9 explicitly. Without that, a
`.python-version` file in the directory you run Claude Code from could make
`uv` rebuild the environment on every run.

### Speed

Measured on an Apple M4 with `large-v3-turbo` (MLX): about 1.6 s for a 4–5 s
clip. faster-whisper on the CPU took about 7.5 s for the same clip. The first
start downloads about 1.5 GB and takes about 1.5 min.

## Setup (macOS)

Requires [`uv`](https://docs.astral.sh/uv/). The script declares its own
dependencies (PEP 723), so there is nothing to install by hand.

```sh
# 1. Warm up: builds the environment, downloads the model, starts the server
misc/voice_input/voice_input.py status        # prints "not running" the first time
misc/voice_input/voice_input.py once          # speak, press Enter: text is printed and copied

# 2. Point Claude Code's external editor at the voice editor (~/.zshrc)
export VISUAL="$HOME/repo/Speedy/misc/voice_input/voice-editor"
export VOICE_INPUT_FALLBACK_EDITOR="vim"      # or: "code --wait"
```

Then, inside `claude`, press **Ctrl+G**:

| key | action |
|---|---|
| Enter / Space | stop and transcribe; the text is appended to the current prompt |
| Esc / q | cancel; the prompt is unchanged |
| e | open the prompt in `$VOICE_INPUT_FALLBACK_EDITOR` instead |

`voice-editor` only records for Claude Code's own temp file
(`claude-prompt-*.md`). Every other file, such as a `git commit` message, goes
straight to `$VOICE_INPUT_FALLBACK_EDITOR`, so `VISUAL` can stay set globally.
If you'd rather not set it globally, use an alias:
`alias claude='VISUAL=…/voice-editor claude'`.

The first time, macOS asks to let the terminal app (Terminal, iTerm, VS Code)
use the microphone. Allow it.

To rebind Ctrl+G, edit `chat:externalEditor` in `~/.claude/keybindings.json`.

## Other ways to use it

- **VS Code Claude Code extension, or any other app**: Ctrl+G only works in the
  CLI. For the extension's chat box, run a global hotkey:
  ```sh
  misc/voice_input/voice_input.py hotkey                      # default <ctrl>+<alt>+<space>
  misc/voice_input/voice_input.py hotkey --key '<cmd>+<shift>+;'
  ```
  Press once to start and again to stop. The text is pasted into the focused
  window through the clipboard with Cmd+V. This needs the terminal to have
  **Accessibility** and **Input Monitoring** permission (System Settings ▸
  Privacy & Security). On a managed company Mac, IT may block these; Ctrl+G
  needs neither.
- `once`: record, print, and copy to the clipboard.
- `file PATH`: transcribe an audio file (for testing).
- `status` / `stop`: check or stop the background server (see below).

## Stopping it by hand

You don't need a PID. From anywhere:

```sh
~/repo/Speedy/misc/voice_input/voice_input.py status       # running? which PID, how much memory
~/repo/Speedy/misc/voice_input/voice_input.py stop         # stop the background server
~/repo/Speedy/misc/voice_input/voice_input.py stop --all   # also stop any `hotkey` listener
```

`stop` asks the server to exit. If it is stuck, `stop` sends SIGTERM and then
SIGKILL, so it works on a hung process too. It finds the processes by command
line, so a lost PID file doesn't matter. Short aliases for `~/.zshrc`:

```sh
alias voice-status="$HOME/repo/Speedy/misc/voice_input/voice_input.py status"
alias voice-stop="$HOME/repo/Speedy/misc/voice_input/voice_input.py stop --all"
```

If even that fails, this stops every voice_input process: `pkill -f voice_input.py`.

## Options

| env var / flag | default | meaning |
|---|---|---|
| `VOICE_INPUT_MODEL` / `--model` | `large-v3-turbo` | `large-v3`, `medium`, `small`, …, or a local model folder |
| `VOICE_INPUT_LANGUAGE` / `--language` | auto | force `zh` or `en` |
| `VOICE_INPUT_BACKEND` / `serve --backend` | `auto` | `mlx` or `faster-whisper` |
| `VOICE_INPUT_MIC` | system default input | microphone: index or part of its name, e.g. `LG UltraFine` (list: `uv run --with sounddevice python -m sounddevice`) |
| `VOICE_INPUT_PORT` / `--port` | `8765` | server port (127.0.0.1) |
| `VOICE_INPUT_IDLE_MINUTES` / `serve --idle-minutes` | `5` | exit after this long without a transcription; `0` keeps it loaded |
| `VOICE_INPUT_VOCAB` | `~/.config/voice_input/vocab.txt` | one term per line (project names, jargon), added to the prompt to improve spelling |
| `VOICE_INPUT_FALLBACK_EDITOR` | `vi` | editor for the `e` key and for non-Claude files |
| `VOICE_INPUT_DISABLE` | unset | set it to skip voice and always open the fallback editor |

After changing the model or backend, run `voice_input.py stop`. The next use
restarts the server with the new settings.

## Offline machines

If the company network blocks Hugging Face, download the model on another
machine, copy the folder over, and point `--model` at it. The backend must be
the same on both machines (`mlx` for Apple Silicon):

```sh
voice_input.py download --out ~/models/whisper-turbo-mlx              # on a machine with internet
export VOICE_INPUT_MODEL=~/models/whisper-turbo-mlx                    # on the company machine
```

If PyPI is also blocked, the Python dependencies have to come through
whatever package mirror the company provides (for example, set
`UV_INDEX_URL`).
