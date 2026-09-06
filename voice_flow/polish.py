"""LLM polish step for Voice Flow."""

import logging
from abc import ABC, abstractmethod
from typing import Optional

from .config import Config

logger = logging.getLogger(__name__)

# System prompt for the polish step
POLISH_SYSTEM_PROMPT = """Clean up this dictated speech: remove filler words and false starts, fix grammar, keep the same meaning, tone, and language. Return ONLY the cleaned text, nothing else."""


class PolishBackend(ABC):
    """Abstract base class for LLM polish backends."""

    @abstractmethod
    def polish(self, text: str) -> str:
        """Polish the transcribed text."""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Check if this backend is available/configured."""
        pass


class AnthropicPolishBackend(PolishBackend):
    """Polish using Anthropic Claude."""

    def __init__(self, config: Config):
        self.config = config
        self._client = None

    def _get_client(self):
        """Lazy initialize Anthropic client."""
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.config.anthropic_api_key)
            except Exception as e:
                logger.error(f"Failed to initialize Anthropic client: {e}")
                raise

    def is_available(self) -> bool:
        return bool(self.config.anthropic_api_key)

    def polish(self, text: str) -> str:
        if not self.is_available():
            raise RuntimeError("Anthropic API key not configured")

        self._get_client()

        try:
            response = self._client.messages.create(
                model="claude-3-haiku-20240307",
                max_tokens=1024,
                temperature=0,
                system=POLISH_SYSTEM_PROMPT,
                messages=[{"role": "user", "content": text}]
            )

            result = response.content[0].text.strip()
            logger.info(f"Polished text: {result[:100]}...")
            return result

        except Exception as e:
            logger.error(f"Anthropic polish failed: {e}")
            raise


class OpenAIPolishBackend(PolishBackend):
    """Polish using OpenAI GPT."""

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
        return bool(self.config.openai_api_key)

    def polish(self, text: str) -> str:
        if not self.is_available():
            raise RuntimeError("OpenAI API key not configured")

        self._get_client()

        try:
            response = self._client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": POLISH_SYSTEM_PROMPT},
                    {"role": "user", "content": text}
                ],
                temperature=0,
                max_tokens=1024
            )

            result = response.choices[0].message.content.strip()
            logger.info(f"Polished text: {result[:100]}...")
            return result

        except Exception as e:
            logger.error(f"OpenAI polish failed: {e}")
            raise


class OpenRouterPolishBackend(PolishBackend):
    """Polish using any model via OpenRouter (OpenAI-compatible API)."""

    def __init__(self, config: Config):
        self.config = config
        self._client = None

    def _get_client(self):
        """Lazy initialize an OpenAI-SDK client pointed at OpenRouter's endpoint."""
        if self._client is None:
            try:
                from openai import OpenAI
                self._client = OpenAI(
                    api_key=self.config.openrouter_api_key,
                    base_url="https://openrouter.ai/api/v1",
                )
            except Exception as e:
                logger.error(f"Failed to initialize OpenRouter client: {e}")
                raise

    def is_available(self) -> bool:
        return bool(self.config.openrouter_api_key)

    def polish(self, text: str) -> str:
        if not self.is_available():
            raise RuntimeError("OpenRouter API key not configured")

        self._get_client()

        try:
            response = self._client.chat.completions.create(
                model=self.config.openrouter_model,
                messages=[
                    {"role": "system", "content": POLISH_SYSTEM_PROMPT},
                    {"role": "user", "content": text}
                ],
                temperature=0,
                max_tokens=1024,
                extra_headers={
                    "HTTP-Referer": "https://github.com/voice-flow",
                    "X-Title": "Voice Flow",
                },
            )

            result = response.choices[0].message.content.strip()
            logger.info(f"Polished text: {result[:100]}...")
            return result

        except Exception as e:
            logger.error(f"OpenRouter polish failed: {e}")
            raise


def get_polish_backend(config: Config) -> Optional[PolishBackend]:
    """Factory function to get the appropriate polish backend."""
    if not config.enable_polish:
        logger.info("Polish step disabled in config")
        return None

    if config.polish_provider == "anthropic":
        backend = AnthropicPolishBackend(config)
        if backend.is_available():
            logger.info("Using Anthropic for polish step")
            return backend
        logger.warning("Anthropic API key not set, polish step will be skipped")

    elif config.polish_provider == "openai":
        backend = OpenAIPolishBackend(config)
        if backend.is_available():
            logger.info("Using OpenAI for polish step")
            return backend
        logger.warning("OpenAI API key not set, polish step will be skipped")

    elif config.polish_provider == "openrouter":
        backend = OpenRouterPolishBackend(config)
        if backend.is_available():
            logger.info(f"Using OpenRouter ({config.openrouter_model}) for polish step")
            return backend
        logger.warning("OpenRouter API key not set, polish step will be skipped")

    return None