Build a working Windows desktop voice-dictation utility in Python, replicating the CORE FUNCTIONALITY of the commercial app "Wispr Flow" (NOT copying any of their code — this must be entirely original implementation using standard public libraries/APIs). Do not ask any clarifying questions — make reasonable defaults and document them in the README.

CORE BEHAVIOR:
1. User holds down a configurable global hotkey (default: Right Ctrl) anywhere in Windows — in any app, any text field.
2. While held, record microphone audio.
3. On release, transcribe the recorded audio to text.
4. (Optional, only if an API key is configured) Send the raw transcript to an LLM to clean it up: remove filler words ("um", "uh", false starts), fix grammar, keep the speaker's meaning and tone intact. This is the "polish" step.
5. Paste the final text at the current cursor position in whatever application currently has focus (use clipboard + simulated Ctrl+V — do not attempt deep OS accessibility API integration, that's out of scope for v1).
6. Show a small, unobtrusive always-on-top indicator (a simple system tray icon that changes color/icon while recording is enough — does not need animation) so the user knows when it's listening.

TRANSCRIPTION BACKEND — must be pluggable via a config file, with two options:
  a) LOCAL (default, no API key required): use `faster-whisper` with the "base" or "small" model running on CPU (this machine has no discrete GPU, Intel integrated graphics only — plan for CPU-only inference, and note in the README that a larger model will be slow on this hardware).
  b) API-based (optional, faster): support OpenAI's Whisper API and/or Groq's Whisper API if the user sets OPENAI_API_KEY or GROQ_API_KEY as an environment variable. If a key is present, prefer the API for speed; otherwise fall back to local.

POLISH STEP (optional): if ANTHROPIC_API_KEY or OPENAI_API_KEY is set, use it to clean up the transcript via a single short LLM call with a system prompt like "Clean up this dictated speech: remove filler words and false starts, fix grammar, keep the same meaning, tone, and language. Return ONLY the cleaned text, nothing else." If no key is set, skip this step and just paste the raw transcript (still fully usable).

OTHER REQUIREMENTS:
- Global hotkey via the `keyboard` library, hold-to-record (not toggle) as the default, but make it configurable.
- Audio capture via `sounddevice` (or `pyaudio` if that's more reliable on Windows — your call).
- A `config.yaml` or `config.json` for: hotkey choice, which transcription backend to prefer, whether polish is enabled, and which Whisper model size to use locally.
- A README.md covering: what this does, how it differs from Wispr Flow (this is a from-scratch original build, not their code), setup instructions (pip install requirements, first-run will download the local Whisper model — note the download size and that it needs internet once), how to run it, how to set it to start automatically on Windows login (a simple instructions section, doesn't need to be automated), and known limitations (no accessibility-API context-awareness, no multi-language auto-detect beyond what faster-whisper supports out of the box, no cloud sync, no "vocabulary/snippets" features — this is v1 core dictation only).
- A requirements.txt with pinned or reasonably recent versions.
- Basic error handling: if the microphone isn't available, if no hotkey library permission (Windows sometimes needs the `keyboard` library run as admin for global hooks — document this in the README if you hit it), and if the transcription call fails, don't crash silently — print a clear error and keep the tray app running.

Keep the whole thing in one clear, well-organized Python package (a handful of files, not a monorepo) — this is a personal utility, not a product. Test that it actually imports and the entry point runs without crashing (you won't be able to test the actual hotkey/mic loop end-to-end without physical interaction, but verify all imports resolve, syntax is valid, and there are no obvious logic errors on read-through).

Save everything in the current directory (C:\Users\chint\Projects\voice-flow). Do not run any git commands. Do not fabricate that something works if you couldn't verify it — be explicit in the README about what you tested vs what needs the user to try live.
