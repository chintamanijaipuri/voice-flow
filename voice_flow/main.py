"""Main entry point for Voice Flow."""

import sys
import ctypes
import logging
import threading
import time
from pathlib import Path
import winsound

import pyperclip
import keyboard

# Windows named mutex used to guarantee a single running instance. Without it,
# two Voice Flow processes (e.g. auto-start + a manual launch) would both
# register the same global hotkey and both paste the dictation -> double text.
MUTEX_NAME = "Global\\VoiceFlow_SingleInstance"

from .config import Config
from .audio import AudioRecorder
from .transcription import get_transcription_backend
from .polish import get_polish_backend
from .hotkey import HotkeyManager
from .tray import TrayIndicator
from .memory import CorrectionMemory
from .commands import CommandProcessor

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(Path.home() / "voice_flow.log", encoding="utf-8")
    ]
)
logger = logging.getLogger(__name__)


class VoiceFlow:
    """Main Voice Flow application."""

    def __init__(self, config_path: Path = None):
        self.config = Config.load(config_path)
        self.audio = AudioRecorder(self.config.audio)
        self.transcriber = get_transcription_backend(self.config)
        self.polisher = get_polish_backend(self.config)
        self.command_processor = CommandProcessor()

        # Correction memory (self-improving dictionary) — built before tray so the
        # tray menu can show learned-correction details.
        self.memory = CorrectionMemory(self.config.memory.memory_file) if self.config.memory.enabled else None

        self.hotkey = HotkeyManager(self.config)
        self.tray = TrayIndicator(self.config, on_exit=self._request_stop, memory=self.memory)

        self._processing = False
        self._lock = threading.Lock()
        self._stop = threading.Event()

        # Guards against the keyboard library firing duplicate press/release
        # callbacks (once per registered hook thread). Only the first press that
        # actually starts a recording, and only the release that stops one,
        # are acted on — preventing double recordings / double pastes.
        self._recording_lock = threading.Lock()
        self._recording_active = False

        # Correction-capture state
        self._last_pasted_text = None          # most recent successfully pasted dictation
        self._last_paste_time = 0.0            # time.monotonic() of that paste
        self._correction_batch = False         # dictation happening shortly after a paste
        self._spoken_candidate = None          # fixed text the user dictated as a correction
        self._spoken_candidate_time = 0.0

        # Set up hotkey callbacks
        self.hotkey.set_callbacks(
            on_press=self._on_hotkey_press,
            on_release=self._on_hotkey_release
        )

        # Save-correction tap hotkey
        if self.memory and self.config.memory.save_hotkey:
            self.hotkey.set_action_hotkey(self.config.memory.save_hotkey, self._save_correction)

    def _request_stop(self) -> None:
        """Request clean shutdown (called from tray Exit)."""
        self._stop.set()

    def run(self) -> int:
        """Run the application. Returns exit code."""
        logger.info("Starting Voice Flow...")
        logger.info(f"Config: hotkey={self.config.hotkey}, backend={self.config.get_effective_backend()}, "
                    f"model={self.config.whisper_model}, polish={self.config.enable_polish}")

        # Start components
        if not self.hotkey.start():
            logger.error("Failed to start hotkey manager. Exiting.")
            return 1

        if not self.tray.start():
            logger.warning("Tray indicator failed to start, continuing without it")

        # Preload the transcription model in the background so the first
        # dictation doesn't stall waiting for the model to load.
        threading.Thread(target=self._warmup, name="warmup", daemon=True).start()

        logger.info("Voice Flow is running. Hold the configured hotkey to record.")
        logger.info("Press Ctrl+C in this console to exit.")
        if self.memory:
            logger.info(f"Memory: {self.memory.count} learned corrections "
                        f"(press {self.config.memory.save_hotkey} after fixing text to learn more)")

        try:
            # Keep main thread alive until tray Exit is clicked or Ctrl+C
            while not self._stop.wait(1):
                pass
        except KeyboardInterrupt:
            logger.info("Shutdown requested")
        finally:
            self.shutdown()

        return 0

    def _warmup(self) -> None:
        """Load heavy resources (e.g. the local whisper model) at startup."""
        try:
            self.transcriber.warmup()
        except Exception as e:
            logger.warning(f"Model warmup failed (will lazy-load on first dictation): {e}")

    def shutdown(self) -> None:
        """Clean shutdown."""
        logger.info("Shutting down Voice Flow...")
        self.hotkey.stop()
        self.tray.stop()
        logger.info("Shutdown complete")

    def _on_hotkey_press(self) -> None:
        """Handle hotkey press - start recording."""
        if self._processing:
            logger.warning("Already processing, ignoring hotkey press")
            return

        # Idempotency: duplicate keyboard press events must not start recording
        # twice. Exactly one press per "hold" is acted on.
        with self._recording_lock:
            if self._recording_active:
                logger.warning("Already recording, ignoring duplicate hotkey press")
                return
            self._recording_active = True

        # If the user starts dictating shortly after a paste, they are likely
        # speaking a correction of that pasted text. Flag it so the next
        # transcription becomes a correction candidate for the memory.
        self._correction_batch = bool(
            self.memory and self._last_paste_time > 0
            and time.monotonic() - self._last_paste_time <= self.config.memory.capture_window_seconds
        )
        if not self._correction_batch:
            self._spoken_candidate = None
            self._spoken_candidate_time = 0.0

        logger.info("Hotkey pressed - starting recording")
        self.tray.set_state("recording")
        winsound.PlaySound("SystemQuestion", winsound.SND_ALIAS)

        if not self.audio.start():
            logger.error("Failed to start audio recording")
            with self._recording_lock:
                self._recording_active = False
            self.tray.set_state("error")
            return

    def _on_hotkey_release(self) -> None:
        """Handle hotkey release - stop recording and process."""
        # Claim processing here, synchronously, so a duplicate release event
        # (keyboard fires on every hook thread) can never start a second
        # _process_recording and paste the text twice.
        with self._lock:
            if self._processing:
                return
            self._processing = True

        # Idempotency: duplicate keyboard release events must not process the
        # same recording twice.
        with self._recording_lock:
            if not self._recording_active:
                with self._lock:
                    self._processing = False
                logger.warning("No active recording, ignoring duplicate hotkey release")
                return
            self._recording_active = False

        logger.info("Hotkey released - stopping recording")
        self.tray.set_state("processing")
        winsound.PlaySound("SystemExit", winsound.SND_ALIAS)

        # Stop recording in a separate thread to not block the hotkey handler
        thread = threading.Thread(target=self._process_recording, daemon=True)
        thread.start()

    def _process_recording(self) -> None:
        """Process the recorded audio: transcribe, polish, paste."""
        try:
            start_time = time.monotonic()

            # Get recorded audio
            audio_data = self.audio.stop()
            if audio_data is None or len(audio_data) == 0:
                logger.warning("No audio data recorded")
                self.tray.set_state("idle")
                return

            # Transcribe
            logger.info("Transcribing audio...")
            transcribe_start = time.monotonic()
            transcript = self.transcriber.transcribe(audio_data, self.config.audio.sample_rate)
            transcribe_duration = time.monotonic() - transcribe_start
            logger.info(f"Transcription took {transcribe_duration:.2f}s")

            if not transcript.strip():
                logger.warning("Empty transcript")
                self.tray.set_state("idle")
                return

            logger.info(f"Raw transcript: {transcript[:200]}...")

            # Apply learned corrections from memory to the transcript
            if self.memory:
                enriched = self.memory.apply(transcript)
                if enriched != transcript:
                    logger.info(f"Memory applied: {transcript[:100]!r} -> {enriched[:100]!r}")
                transcript = enriched

            # Polish if enabled and available
            final_text = transcript
            if self.polisher and self.config.enable_polish:
                logger.info("Polishing text...")
                polish_start = time.monotonic()
                final_text = self.polisher.polish(final_text)
                polish_duration = time.monotonic() - polish_start
                logger.info(f"Polishing took {polish_duration:.2f}s")

            # Process commands
            final_text, is_command = self.command_processor.process(final_text)
            if is_command:
                self.tray.set_state("idle")
                return

            # Paste the text
            self._paste_text(final_text)

            total_duration = time.monotonic() - start_time
            logger.info(f"Total processing time: {total_duration:.2f}s")

            self.tray.set_state("idle")

        except Exception as e:
            logger.error(f"Error processing recording: {e}", exc_info=True)
            self.tray.set_state("error")
        finally:
            with self._lock:
                self._processing = False

    def _paste_text(self, text: str) -> bool:
        """Paste text at current cursor position using clipboard + Ctrl+V. Returns success."""
        try:
            # Save current clipboard
            old_clipboard = ""
            try:
                old_clipboard = pyperclip.paste()
            except Exception:
                pass

            # Set new text to clipboard
            pyperclip.copy(text)

            # Small delay to ensure clipboard is ready
            time.sleep(0.05)

            # Send Ctrl+V
            keyboard.send("ctrl+v")

            # Small delay then restore clipboard
            time.sleep(0.1)
            try:
                pyperclip.copy(old_clipboard)
            except Exception:
                pass

            logger.info("Text pasted successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to paste text: {e}")
            return False

    def _save_correction(self) -> None:
        """Called from the save hotkey: remember the user's correction of the last dictation."""
        if not self.memory:
            return
        now = time.monotonic()
        original = self._last_pasted_text
        if not original or not self._last_paste_time or now - self._last_paste_time > self.config.memory.capture_window_seconds:
            logger.info("Correction memory: no recent dictation to correct. "
                        "Dictate or fix text and press save within "
                        f"{int(self.config.memory.capture_window_seconds)}s.")
            return

        corrected = None

        # 1) Prefer the selected/edited text if the user copied it (clipboard changed)
        if self.config.memory.clipboard_capture:
            try:
                before = pyperclip.paste()
                keyboard.send("ctrl+c")
                time.sleep(0.15)
                clip = pyperclip.paste()
                if clip and clip != before and clip.strip():
                    corrected = clip.strip()
            except Exception as e:
                logger.error(f"Correction memory: clipboard capture failed: {e}")

        # 2) Otherwise use the phrase the user dictated as a correction
        if not corrected and self._spoken_candidate and self._spoken_candidate.strip():
            candidate = self._spoken_candidate.strip()
            if CorrectionMemory._normalize(candidate) != CorrectionMemory._normalize(original):
                corrected = candidate

        if corrected:
            self.memory.remember(original, corrected)
            logger.info(f"Correction learned: '{original}' -> '{corrected}'")
        self.tray.update_menu()
        return


def main():
    """Entry point."""
    import argparse

    # Single-instance guard: if another Voice Flow is already running, exit
    # immediately. This prevents double-registration of the hotkey and the
    # resulting double-pasted dictation when auto-start and a manual launch
    # overlap.
    kernel32 = ctypes.windll.kernel32
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_bool, ctypes.c_wchar_p]
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.GetLastError.restype = ctypes.c_ulong
    try:
        handle = kernel32.CreateMutexW(None, False, MUTEX_NAME)
        if not handle or kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            logger.warning("Another Voice Flow instance is already running; exiting.")
            return 0
    except Exception as e:
        logger.warning(f"Single-instance guard unavailable: {e}")
        handle = None

    # Keep the mutex handle alive for the lifetime of the process so another
    # instance cannot acquire it while this one is running.
    globals()["_mutex_handle"] = handle

    parser = argparse.ArgumentParser(description="Voice Flow - Voice Dictation Utility")
    parser.add_argument("--config", type=Path, help="Path to config file")
    parser.add_argument("--test-audio", action="store_true", help="Test audio devices and exit")
    parser.add_argument("--test-transcribe", action="store_true", help="Test transcription and exit")
    args = parser.parse_args()

    if args.test_audio:
        config = Config.load(args.config)
        audio = AudioRecorder(config.audio)
        devices = audio.get_available_devices()
        print("Available input devices:")
        for d in devices:
            print(f"  [{d['index']}] {d['name']}")
        return 0

    if args.test_transcribe:
        config = Config.load(args.config)
        transcriber = get_transcription_backend(config)
        print(f"Transcription backend: {type(transcriber).__name__}")
        print(f"Available: {transcriber.is_available()}")
        return 0

    app = VoiceFlow(args.config)
    return app.run()


if __name__ == "__main__":
    sys.exit(main())