# voice_input

Local voice input for Claude Code, in English, Chinese, or a mix of both.
Press **Ctrl+G** in the Claude Code prompt box and speak. Press **Enter** and the
text appears in the prompt box. Review it, then send it.

Transcription runs on this machine. Audio never goes to Claude, OpenAI, or any
other service. The only network access is downloading the model once from
Hugging Face. On a machine that can't reach Hugging Face, see "Offline machines"
below.

## How it works

```
Claude Code ──Ctrl+G──▶ $VISUAL = voice-editor claude-prompt-XXXX.md
                              │ records the mic until Enter
                              ▼
                     POST 127.0.0.1:8765/transcribe   (raw 16 kHz float32)
                              │
                     voice_input.py serve   (Whisper large-v3-turbo stays loaded)
                              │ text
                              ▼
            appended to claude-prompt-XXXX.md ──▶ editor exits ──▶ text is in the prompt box
```

- **Server** (`serve`): keeps the model loaded and listens on `127.0.0.1` only.
  The first client that needs it starts it in the background, and it keeps
  running after that. Logs go to `~/.cache/voice_input/server.log`.
- **Backend**: on Apple Silicon, `mlx-whisper` on the GPU. Elsewhere,
  `faster-whisper` on the CPU (int8), or on CUDA if there is one.
- **Mixed Chinese and English**: the language is detected automatically. A
  bilingual prompt keeps English terms in English inside Chinese sentences.
  Chinese output is converted to Simplified with OpenCC. Common Whisper
  "silence hallucinations" such as "谢谢观看" are dropped.

Measured on an Apple M4 with `large-v3-turbo` (MLX): about 1.6 s for a 4–5 s
clip. faster-whisper on the CPU took about 7.5 s for the same clip. The first
start downloads about 1.6 GB and takes about 1.5 min.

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
- `status` / `stop`: check or stop the background server.

## Options

| env var / flag | default | meaning |
|---|---|---|
| `VOICE_INPUT_MODEL` / `--model` | `large-v3-turbo` | `large-v3`, `medium`, `small`, …, or a local model folder |
| `VOICE_INPUT_LANGUAGE` / `--language` | auto | force `zh` or `en` |
| `VOICE_INPUT_BACKEND` / `serve --backend` | `auto` | `mlx` or `faster-whisper` |
| `VOICE_INPUT_PORT` / `--port` | `8765` | server port (127.0.0.1) |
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
