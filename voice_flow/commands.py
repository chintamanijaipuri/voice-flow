"""Voice command processing for Voice Flow."""

import logging
import keyboard

logger = logging.getLogger(__name__)

# Basic command vocabulary
# Maps spoken phrases (normalized) to actions.
# Actions can be keyboard hotkeys or functions.
COMMAND_VOCABULARY = {
    "new line": "enter",
    "enter": "enter",
    "delete word": "ctrl+backspace",
    "delete previous word": "ctrl+backspace",
    "backspace": "backspace",
    "delete": "delete",
    "select all": "ctrl+a",
    "copy": "ctrl+c",
    "paste": "ctrl+v",
    "cut": "ctrl+x",
    "undo": "ctrl+z",
    "redo": "ctrl+y",
    "tab": "tab",
    "next field": "tab",
}

class CommandProcessor:
    """Processes transcribed text for voice commands."""

    def __init__(self, vocabulary: dict = None):
        self.vocabulary = {self._normalize(k): v for k, v in (vocabulary or COMMAND_VOCABULARY).items()}

    @staticmethod
    def _normalize(text: str) -> str:
        return " ".join(text.split()).strip().lower()

    def process(self, text: str) -> tuple[str, bool]:
        """
        Check if the text is a command.
        Returns (processed_text, is_command)
        """
        normalized_text = self._normalize(text)

        if normalized_text in self.vocabulary:
            action = self.vocabulary[normalized_text]
            logger.info(f"Command detected: '{normalized_text}' -> executing '{action}'")
            try:
                if callable(action):
                    action()
                else:
                    keyboard.send(action)
                return "", True  # Command executed, no text to paste
            except Exception as e:
                logger.error(f"Error executing command action '{action}': {e}")
                return text, False # Return original text on error

        return text, False # Not a command
