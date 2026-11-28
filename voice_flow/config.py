"""Configuration management for Voice Flow."""

import os
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional
import yaml

from .memory import DEFAULT_MEMORY_FILE


@dataclass
class AudioConfig:
    """Audio recording configuration."""
    sample_rate: int = 16000
    channels: int = 1
    chunk_duration_ms: int = 100


@dataclass
class MemoryConfig:
    """Correction memory configuration."""
    enabled: bool = True
    save_hotkey: str = "right_alt"
    capture_window_seconds: float = 25.0
    clipboard_capture: bool = True
    memory_file: str = DEFAULT_MEMORY_FILE


@dataclass
class Config:
    """Main configuration class."""
    hotkey: str = "right_ctrl"
    transcription_backend: str = "local"
    whisper_model: str = "base"
    # CPU threads for the local whisper model. Default 0 = auto (use all cores).
    cpu_threads: int = 0
    # 1 = greedy decoding (fastest); 2-5 = beam search (slower, marginally
    # more accurate). For dictation, greedy is effectively indistinguishable.
    whisper_beam_size: int = 1
    # Trim leading/trailing silence before decoding. Reduces decode time on
    # long clips but adds a small overhead on very short ones.
    whisper_vad: bool = True
    # ISO-639-1 language for transcription. Empty = auto-detect.
    # Auto-detect readily confuses Hindi with Urdu (same spoken language);
    # speaking Hindi can then come out in Arabic (Urdu) script. Set "hi" to
    # force Devanagari, "ur" to force Urdu, "en" for English, etc.
    language: str = ""
    enable_polish: bool = True
    polish_provider: str = "anthropic"
    audio: AudioConfig = field(default_factory=AudioConfig)
    memory: MemoryConfig = field(default_factory=MemoryConfig)
    show_tray_icon: bool = True

    # API keys (loaded from environment)
    openai_api_key: Optional[str] = field(default=None, init=False)
    groq_api_key: Optional[str] = field(default=None, init=False)
    anthropic_api_key: Optional[str] = field(default=None, init=False)
    openrouter_api_key: Optional[str] = field(default=None, init=False)
    openrouter_model: str = "anthropic/claude-3-haiku"

    def __post_init__(self):
        """Load API keys from environment after initialization."""
        self.openai_api_key = os.getenv("OPENAI_API_KEY")
        self.groq_api_key = os.getenv("GROQ_API_KEY")
        self.anthropic_api_key = os.getenv("ANTHROPIC_API_KEY")
        self.openrouter_api_key = os.getenv("OPENROUTER_API_KEY")

    @classmethod
    def load(cls, config_path: Optional[Path] = None) -> "Config":
        """Load configuration from YAML file with environment variable overrides."""
        # Default config
        config_data = {}

        # Load from default config.yaml
        default_path = Path(__file__).parent.parent / "config.yaml"
        if default_path.exists():
            with open(default_path, "r", encoding="utf-8") as f:
                config_data = yaml.safe_load(f) or {}

        # Load from local override if provided
        if config_path and config_path.exists():
            with open(config_path, "r", encoding="utf-8") as f:
                local_data = yaml.safe_load(f) or {}
                config_data.update(local_data)

        # Extract nested audio config
        audio_data = config_data.pop("audio", {})
        # Extract nested memory config
        memory_data = config_data.pop("memory", {})

        # Create config object
        config = cls(**config_data)
        config.audio = AudioConfig(**audio_data)
        config.memory = MemoryConfig(**memory_data)

        return config

    def get_effective_backend(self) -> str:
        """Determine the effective transcription backend based on available API keys."""
        if self.transcription_backend == "openai" and self.openai_api_key:
            return "openai"
        elif self.transcription_backend == "groq" and self.groq_api_key:
            return "groq"
        return "local"

    def has_polish_key(self) -> bool:
        """Check if polish provider API key is available."""
        if self.polish_provider == "anthropic":
            return bool(self.anthropic_api_key)
        elif self.polish_provider == "openai":
            return bool(self.openai_api_key)
        elif self.polish_provider == "openrouter":
            return bool(self.openrouter_api_key)
        return False