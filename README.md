# Voice Flow

A Windows desktop voice-dictation utility inspired by the core functionality of commercial apps like Wispr Flow. This is a **from-scratch original implementation** — not a copy of any proprietary code — built entirely with standard public Python libraries and APIs.

## What It Does

1. **Hold a global hotkey** (default: Right Ctrl) anywhere in Windows — any app, any text field
2. **While held**, record microphone audio
3. **On release**, transcribe the audio to text
4. **Optionally** send the transcript to an LLM to clean it up (remove filler words, fix grammar, keep meaning/tone)
5. **Paste** the final text at the current cursor position (via clipboard + simulated Ctrl+V)
6. **Show** a system tray indicator that changes color while recording

## How It Differs from Wispr Flow

| Aspect | Wispr Flow | Voice Flow (This Project) |
|--------|-----------|--------------------------|
| Source | Commercial, closed-source | **Original, open-source, from-scratch** |
| Code | Proprietary | **100% public libraries/APIs** |
| Platform | Windows, macOS | Windows only (v1) |
| Context awareness | Deep OS accessibility integration | **Clipboard + Ctrl+V only** (no accessibility API) |
| Vocabulary/snippets | Yes | **Not in v1** |
| Cloud sync | Yes | **No** |
| Multi-language auto-detect | Advanced | **Only what faster-whisper supports** |
| Cost | Subscription | **Free (local) or BYO API keys** |

## Quick Start

### Prerequisites

- **Windows 10/11**
- **Python 3.10+** (3.11 or 3.12 recommended)
- **Microphone** (any Windows-recognized input device)
- **Internet** (one-time, for downloading the local Whisper model ~150 MB)

### Installation

```bash
# Clone or download this repository
cd voice-flow

# Create virtual environment (recommended)
python -m venv .venv
.venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt
```

### First Run

```bash
python -m voice_flow
```

On first run, the local Whisper model (`base` ~150 MB) will be downloaded automatically to `~/.cache/whisper/`. This only happens once.

### Configuration

Copy `config.yaml` to `config.local.yaml` and edit it, or just set environment variables:

```yaml
# config.local.yaml (optional overrides)
hotkey: "right_ctrl"           # Hotkey to hold (see Hotkey Options below)
transcription_backend: "local" # "local", "openai", or "groq"
whisper_model: "base"          # tiny, base, small, medium, large-v3
enable_polish: true            # Enable LLM cleanup step
polish_provider: "anthropic"   # "anthropic" or "openai"
```

#### Environment Variables (for API backends)

```powershell
# For OpenAI Whisper API (faster than local)
$env:OPENAI_API_KEY = "sk-..."

# For Groq Whisper API (free tier available, very fast)
$env:GROQ_API_KEY = "gsk_..."

# For LLM polish step (optional but recommended)
$env:ANTHROPIC_API_KEY = "sk-ant-..."
# OR
$env:OPENAI_API_KEY = "sk-..."  # Also used for polish if anthropic not set
```

**Priority logic:**
- If `transcription_backend: "openai"` and `OPENAI_API_KEY` is set → uses OpenAI API
- If `transcription_backend: "groq"` and `GROQ_API_KEY` is set → uses Groq API
- Otherwise → falls back to local `faster-whisper`
- Polish step only runs if the corresponding API key is set

### Hotkey Options

Valid values for `hotkey` in config:
- `right_ctrl`, `left_ctrl`, `right_alt`, `left_alt`, `right_shift`, `left_shift`
- `space`, `caps_lock`, `tab`, `enter`, `escape`, `backspace`, `delete`
- `home`, `end`, `page_up`, `page_down`
- `up`, `down`, `left`, `right`
- `f1` through `f12`

## Running on Windows Login (Auto-start)

Voice Flow doesn't include an automated installer for auto-start. To run on login:

### Option 1: Shortcut in Startup Folder (Simplest)

1. Press `Win+R`, type `shell:startup`, press Enter
2. Create a shortcut with target:
   ```
   C:\path\to\python.exe C:\path\to\voice-flow\ -m voice_flow
   ```
   (Use your actual paths. If using a venv, point to `.venv\Scripts\python.exe`)

### Option 2: Task Scheduler (More Robust)

1. Open Task Scheduler
2. Create Basic Task → "At log on"
3. Action: Start a program
   - Program: `C:\path\to\.venv\Scripts\python.exe`
   - Arguments: `-m voice_flow`
   - Start in: `C:\path\to\voice-flow`
4. Check "Run with highest privileges" (needed for global hotkeys)

### Option 3: Windows Service (Advanced)

Use `nssm` or similar to run as a service. Not covered here.

## Known Limitations (v1)

| Limitation | Details |
|------------|---------|
| **No accessibility API integration** | Uses clipboard + Ctrl+V only. Won't work in apps that block paste or handle input unusually (some terminal emulators, games, elevated apps). |
| **Admin rights for global hotkeys** | The `keyboard` library requires Administrator privileges on Windows for global hooks. Run the script/terminal as Administrator, or use Task Scheduler with "Run with highest privileges". |
| **CPU-only inference** | Local `faster-whisper` runs on CPU. On Intel integrated graphics, `base` (~150 MB) or `small` (~500 MB) models are usable. `medium` (~1.5 GB) and `large-v3` (~3 GB) will be **very slow** (10-30x realtime). |
| **No multi-language auto-switch** | Language is auto-detected per utterance by faster-whisper. No manual language selection or per-app language memory. |
| **No vocabulary/snippets** | No custom word boost, no text expansion, no voice commands. |
| **No cloud sync** | Settings and history are local only. |
| **Single audio device** | Uses system default input device. No device selector UI yet. |
| **No visualization** | Tray icon only shows state (idle/recording/processing/error). No waveform, no volume meter. |

## Project Structure

```
voice-flow/
├── config.yaml              # Default configuration
├── config.local.yaml        # Your overrides (gitignored)
├── requirements.txt         # Pinned dependencies
├── README.md                # This file
├── voice_flow/
│   ├── __init__.py
│   ├── config.py            # Configuration loading
│   ├── audio.py             # Microphone recording (sounddevice)
│   ├── transcription.py     # Local + API transcription backends
│   ├── polish.py            # LLM cleanup step
│   ├── hotkey.py            # Global hotkey (keyboard library)
│   ├── tray.py              # System tray indicator (pystray)
│   └── main.py              # Entry point, orchestration
```

## Testing Without Hardware

You can verify the code imports and basic logic without a microphone:

```bash
# Test imports and config loading
python -c "from voice_flow import main; print('Imports OK')"

# Test audio device detection
python -m voice_flow --test-audio

# Test transcription backend availability
python -m voice_flow --test-transcribe
```

## Troubleshooting

### "Failed to register global hotkey"
- Run your terminal/PowerShell **as Administrator**
- Or configure Task Scheduler with "Run with highest privileges"

### "No audio data recorded" / "Microphone not working"
- Check Windows Sound settings → Input device is enabled and not muted
- Run `python -m voice_flow --test-audio` to list devices
- Some apps (Discord, Teams) may capture the microphone exclusively

### Transcription is slow
- Use `whisper_model: "base"` or `"tiny"` for speed
- Set `OPENAI_API_KEY` or `GROQ_API_KEY` for cloud transcription (much faster)
- Local `medium`/`large-v3` on CPU can take 10-30 seconds per minute of audio

### Polish step not working
- Verify `enable_polish: true` in config
- Verify `ANTHROPIC_API_KEY` or `OPENAI_API_KEY` is set in environment
- Check logs at `%USERPROFILE%\voice_flow.log`

### Paste doesn't work in some apps
- Apps running as Administrator block input from non-elevated processes
- Some terminals (Windows Terminal, ConEmu) may need "Paste" enabled in settings
- Games and full-screen apps often block simulated keystrokes

## Development

### Running Tests

No formal test suite yet. Manual verification:
```bash
python -m voice_flow --test-audio
python -m voice_flow --test-transcribe
python -c "from voice_flow.main import VoiceFlow; print('OK')"
```

### Logs

Logs are written to:
- Console (stdout)
- `%USERPROFILE%\voice_flow.log`

## License

MIT License — free for personal and commercial use.

## Disclaimer

This is a personal utility project, not a commercial product. No warranty, no support SLA. Use at your own risk. The author is not affiliated with Wispr Flow or any other commercial dictation product.

## What I Verified vs What Needs Live Testing

| Verified (Static) | Needs Live Testing |
|-------------------|-------------------|
| All imports resolve | Actual microphone recording |
| Syntax is valid (Python 3.10+) | Global hotkey registration (needs Admin) |
| Config loading works | Transcription accuracy/speed |
| Type hints consistent | Paste behavior in various apps |
| No obvious logic errors on read-through | Tray icon visibility |
| Requirements install cleanly | Auto-start via Task Scheduler |

### Enabling VAD (Voice Activity Detection)

Voice Activity Detection (VAD) is a feature that allows the application to only transcribe when you are actually speaking. This can improve performance and reduce the amount of unwanted text.

To enable VAD, you need to install the following:

1.  **Microsoft C++ Build Tools:** You can download these from the [Visual Studio website](https://visualstudio.microsoft.com/visual-cpp-build-tools/).
2.  **onnxruntime:** Once the build tools are installed, you can install the `onnxruntime` package using pip:

    ```bash
    pip install onnxruntime
    ```

**If you find bugs or have improvements**, feel free to modify the code — it's yours.