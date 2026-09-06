"""Transcription backends for Voice Flow."""

import os
import logging
from abc import ABC, abstractmethod
from typing import Optional
from pathlib import Path

import numpy as np

from .config import Config

logger = logging.getLogger(__name__)


class TranscriptionBackend(ABC):
    """Abstract base class for transcription backends."""

    @abstractmethod
    def transcribe(self, audio_data: np.ndarray, sample_rate: int) -> str:
        """Transcribe audio data to text."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this backend is available/configured."""
        pass


class LocalWhisperBackend(TranscriptionBackend):
    """Local transcription using faster-whisper."""

    def __init__(self, config: Config):
        self.config = config
        self._model = None
        self._model_size = config.whisper_model

    def _load_model(self):
        """Lazy load the faster-whisper model."""
        if self._model is None:
            try:
                from faster_whisper import WhisperModel
                logger.info(f"Loading faster-whisper model: {self._model_size}")
                # Use CPU with int8 quantization for speed on CPU-only systems
                # download_root=None reuses the standard HF hub cache (already
                # populated on first run) instead of re-downloading elsewhere.
                self._model = WhisperModel(
                    self._model_size,
                    device="cpu",
                    compute_type="int8",
                    download_root=None
                )
                logger.info("Model loaded successfully")
            except Exception as e:
                logger.error(f"Failed to load faster-whisper model: {e}")
                raise

    def is_available(self) -> bool:
        """Local backend is always available (model downloads on first use)."""
        return True

    def _vad_available(self) -> bool:
        """Silero VAD filter needs onnxruntime; skip it gracefully if absent."""
        try:
            import onnxruntime  # noqa: F401
            return True
        except Exception as e:
            logger.warning(f"VAD filter unavailable (onnxruntime not usable: {e}), "
                           f"transcribing without it")
            return False

    def _transcribe(self, audio_data: np.ndarray, language: Optional[str]) -> str:
        """Run faster-whisper once with the given language ('hi'/'en'/... or None = auto)."""
        segments, info = self._model.transcribe(
            audio_data,
            language=language,
            beam_size=5,
            vad_filter=self._vad_available(),
            vad_parameters=dict(min_silence_duration_ms=500)
        )
        text_parts = []
        for segment in segments:
            text_parts.append(segment.text)
        return " ".join(text_parts).strip(), info.language

    def transcribe(self, audio_data: np.ndarray, sample_rate: int) -> str:
        """Transcribe using faster-whisper."""
        self._load_model()

        try:
            # faster-whisper expects float32 audio in range [-1, 1]
            # Ensure audio is mono
            if audio_data.ndim > 1:
                audio_data = audio_data[:, 0]

            language = self.config.language or None

            # Transcribe
            result, detected = self._transcribe(audio_data, language)

            # Auto-detect really can't tell Hindi from Urdu (same spoken
            # language, different scripts). If it lands on 'ur' while we were
            # not forcing a language, re-run with 'hi' so Hindi speech comes
            # out in Devanagari instead of Arabic-script Urdu.
            if language is None and detected == "ur":
                logger.info("Auto-detect picked Urdu; likely Hindi, re-transcribing as 'hi' (Devanagari)")
                result, detected = self._transcribe(audio_data, "hi")

            result = result.strip()
            logger.info(f"Transcribed ({detected}): {result[:100]}...")
            return result

        except Exception as e:
            logger.error(f"Transcription failed: {e}")
            raise


class OpenAIWhisperBackend(TranscriptionBackend):
    """Transcription using OpenAI Whisper API."""

    def __init__(self, config: Config):
        self.config = config
        self._client = None

    def _get_client(self):
        """Lazy initialize OpenAI client."""
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(api_key=self.config.openai_api_key)
            except Exception as e:
                logger.error(f"Failed to initialize OpenAI client: {e}")
                raise

    def is_available(self) -> bool:
        """Check if OpenAI API key is configured."""
        return bool(self.config.openai_api_key)

    def transcribe(self, audio_data: np.ndarray, sample_rate: int) -> str:
        """Transcribe using OpenAI Whisper API."""
        if not self.is_available():
            raise RuntimeError("OpenAI API key not configured")

        self._get_client()

        try:
            import io
            import wave

            # Convert numpy array to WAV bytes
            # Ensure audio is mono float32 in [-1, 1]
            if audio_data.ndim > 1:
                audio_data = audio_data[:, 0]

            # Convert to int16 for WAV
            audio_int16 = (audio_data * 32767).astype(np.int16)

            # Write to bytes buffer
            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)  # 16-bit
                wf.setframerate(sample_rate)
                wf.writeframes(audio_int16.tobytes())

            buffer.seek(0)
            buffer.name = "audio.wav"

            # Call API
            response = self._client.audio.transcriptions.create(
                model="whisper-1",
                file=buffer,
                response_format="text",
                language=self.config.language or None
            )

            result = response.strip()
            logger.info(f"OpenAI transcription: {result[:100]}...")
            return result

        except Exception as e:
            logger.error(f"OpenAI transcription failed: {e}")
            raise


class GroqWhisperBackend(TranscriptionBackend):
    """Transcription using Groq Whisper API."""

    def __init__(self, config: Config):
        self.config = config
        self._client = None

    def _get_client(self):
        """Lazy initialize Groq client."""
        if self._client is None:
            try:
                from groq import Groq
                self._client = Groq(api_key=self.config.groq_api_key)
            except Exception as e:
                logger.error(f"Failed to initialize Groq client: {e}")
                raise

    def is_available(self) -> bool:
        """Check if Groq API key is configured."""
        return bool(self.config.groq_api_key)

    def transcribe(self, audio_data: np.ndarray, sample_rate: int) -> str:
        """Transcribe using Groq Whisper API."""
        if not self.is_available():
            raise RuntimeError("Groq API key not configured")

        self._get_client()

        try:
            import io
            import wave

            # Convert numpy array to WAV bytes
            if audio_data.ndim > 1:
                audio_data = audio_data[:, 0]

            audio_int16 = (audio_data * 32767).astype(np.int16)

            buffer = io.BytesIO()
            with wave.open(buffer, "wb") as wf:
                wf.setnchannels(1)
                wf.setsampwidth(2)
                wf.setframerate(sample_rate)
                wf.writeframes(audio_int16.tobytes())

            buffer.seek(0)
            buffer.name = "audio.wav"

            # Call API (Groq uses whisper-large-v3)
            response = self._client.audio.transcriptions.create(
                model="whisper-large-v3",
                file=buffer,
                response_format="text",
                language=self.config.language or None
            )

            result = response.strip()
            logger.info(f"Groq transcription: {result[:100]}...")
            return result

        except Exception as e:
            logger.error(f"Groq transcription failed: {e}")
            raise


def get_transcription_backend(config: Config) -> TranscriptionBackend:
    """Factory function to get the appropriate transcription backend."""
    backend_type = config.get_effective_backend()

    if backend_type == "openai":
        backend = OpenAIWhisperBackend(config)
        if backend.is_available():
            logger.info("Using OpenAI Whisper API backend")
            return backend
        logger.warning("OpenAI API key not set, falling back to local")

    elif backend_type == "groq":
        backend = GroqWhisperBackend(config)
        if backend.is_available():
            logger.info("Using Groq Whisper API backend")
            return backend
        logger.warning("Groq API key not set, falling back to local")

    logger.info(f"Using local faster-whisper backend (model: {config.whisper_model})")
    return LocalWhisperBackend(config)