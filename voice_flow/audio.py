"""Audio recording functionality for Voice Flow."""

import threading
import queue
import numpy as np
import sounddevice as sd
from typing import Optional, Callable
import logging

from .config import AudioConfig

logger = logging.getLogger(__name__)


class AudioRecorder:
    """Handles microphone audio recording with a callback-based approach."""

    def __init__(self, config: AudioConfig):
        self.config = config
        self._stream: Optional[sd.InputStream] = None
        self._audio_queue: queue.Queue = queue.Queue()
        self._is_recording = False
        self._lock = threading.Lock()
        self._callback: Optional[Callable[[np.ndarray], None]] = None

    def set_callback(self, callback: Callable[[np.ndarray], None]) -> None:
        """Set callback function to receive audio chunks."""
        self._callback = callback

    def _audio_callback(self, indata: np.ndarray, frames: int, time, status) -> None:
        """Internal callback from sounddevice."""
        if status:
            logger.warning(f"Audio callback status: {status}")
        if self._is_recording:
            # Copy the data to avoid issues with the buffer being reused
            audio_chunk = indata.copy()
            self._audio_queue.put(audio_chunk)
            if self._callback:
                try:
                    self._callback(audio_chunk)
                except Exception as e:
                    logger.error(f"Error in audio callback: {e}")

    def start(self) -> bool:
        """Start recording audio. Returns True on success."""
        with self._lock:
            if self._is_recording:
                logger.warning("Already recording")
                return False

            try:
                self._stream = sd.InputStream(
                    samplerate=self.config.sample_rate,
                    channels=self.config.channels,
                    dtype=np.float32,
                    callback=self._audio_callback,
                    blocksize=int(self.config.sample_rate * self.config.chunk_duration_ms / 1000),
                )
                self._stream.start()
                self._is_recording = True
                logger.info("Audio recording started")
                return True
            except Exception as e:
                logger.error(f"Failed to start audio recording: {e}")
                self._is_recording = False
                return False

    def stop(self) -> Optional[np.ndarray]:
        """Stop recording and return the concatenated audio data."""
        with self._lock:
            if not self._is_recording:
                logger.warning("Not currently recording")
                return None

            self._is_recording = False

            if self._stream:
                self._stream.stop()
                self._stream.close()
                self._stream = None

            # Collect all queued audio chunks
            chunks = []
            while not self._audio_queue.empty():
                try:
                    chunks.append(self._audio_queue.get_nowait())
                except queue.Empty:
                    break

            if not chunks:
                logger.warning("No audio data recorded")
                return None

            # Concatenate all chunks
            audio_data = np.concatenate(chunks, axis=0)
            logger.info(f"Audio recording stopped. Duration: {len(audio_data) / self.config.sample_rate:.2f}s")
            return audio_data

    def is_recording(self) -> bool:
        """Check if currently recording."""
        return self._is_recording

    def get_available_devices(self) -> list:
        """Get list of available input devices."""
        devices = sd.query_devices()
        input_devices = []
        for i, device in enumerate(devices):
            if device["max_input_channels"] > 0:
                input_devices.append({"index": i, "name": device["name"]})
        return input_devices