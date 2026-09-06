"""Global hotkey handling for Voice Flow."""

import keyboard
import threading
import logging
from typing import Callable, Optional

from .config import Config

logger = logging.getLogger(__name__)

# Mapping of config hotkey names to keyboard library names
HOTKEY_MAP = {
    "right_ctrl": "right ctrl",
    "left_ctrl": "left ctrl",
    "right_alt": "right alt",
    "left_alt": "left alt",
    "right_shift": "right shift",
    "left_shift": "left shift",
    "space": "space",
    "caps_lock": "caps lock",
    "tab": "tab",
    "enter": "enter",
    "escape": "esc",
    "backspace": "backspace",
    "delete": "delete",
    "home": "home",
    "end": "end",
    "page_up": "page up",
    "page_down": "page down",
    "up": "up",
    "down": "down",
    "left": "left",
    "right": "right",
    "f1": "f1", "f2": "f2", "f3": "f3", "f4": "f4",
    "f5": "f5", "f6": "f6", "f7": "f7", "f8": "f8",
    "f9": "f9", "f10": "f10", "f11": "f11", "f12": "f12",
}


class HotkeyManager:
    """Manages global hotkey for hold-to-record functionality."""

    def __init__(self, config: Config):
        self.config = config
        self._hotkey_name = HOTKEY_MAP.get(config.hotkey.lower(), config.hotkey)
        self._on_press: Optional[Callable] = None
        self._on_release: Optional[Callable] = None
        self._action_name: Optional[str] = None
        self._action: Optional[Callable] = None
        self._is_pressed = False
        self._lock = threading.Lock()
        self._hooks_registered = False

    def set_callbacks(self, on_press: Callable, on_release: Callable) -> None:
        """Set callbacks for press and release events."""
        self._on_press = on_press
        self._on_release = on_release

    def set_action_hotkey(self, name: str, action: Callable) -> None:
        """Register a tap hotkey (e.g. 'right_alt') that fires action() on a single press."""
        if not name or not action:
            return
        key = HOTKEY_MAP.get(name.lower(), name)
        if key == self._hotkey_name:
            logger.warning(f"Action hotkey '{key}' is the same as the record hotkey; ignoring")
            return
        self._action_name = key
        self._action = action

    def start(self) -> bool:
        """Register global hotkey hooks. Returns True on success."""
        try:
            # Register hook for key down
            keyboard.on_press_key(self._hotkey_name, self._handle_press, suppress=False)
            # Register hook for key up
            keyboard.on_release_key(self._hotkey_name, self._handle_release, suppress=False)
            # Register tap-to-act hotkey
            if self._action_name and self._action:
                keyboard.on_press_key(self._action_name, self._handle_action, suppress=False)
                logger.info(f"Action hotkey registered: {self._action_name}")
            self._hooks_registered = True
            logger.info(f"Global hotkey registered: {self._hotkey_name} (hold to record)")
            return True
        except Exception as e:
            logger.error(f"Failed to register global hotkey '{self._hotkey_name}': {e}")
            logger.error("On Windows, the keyboard library may require running as Administrator for global hooks.")
            return False

    def stop(self) -> None:
        """Unregister hotkey hooks."""
        if self._hooks_registered:
            try:
                keyboard.unhook_all()
                self._hooks_registered = False
                logger.info("Global hotkey unregistered")
            except Exception as e:
                logger.error(f"Error unregistering hotkey: {e}")

    def _handle_press(self, event) -> None:
        """Handle key press event."""
        with self._lock:
            if not self._is_pressed:
                self._is_pressed = True
                if self._on_press:
                    try:
                        self._on_press()
                    except Exception as e:
                        logger.error(f"Error in press callback: {e}")

    def _handle_release(self, event) -> None:
        """Handle key release event."""
        with self._lock:
            if self._is_pressed:
                self._is_pressed = False
                if self._on_release:
                    try:
                        self._on_release()
                    except Exception as e:
                        logger.error(f"Error in release callback: {e}")

    def _handle_action(self, event) -> None:
        """Handle action hotkey press (single tap)."""
        if self._action:
            try:
                self._action()
            except Exception as e:
                logger.error(f"Error in action hotkey callback: {e}")

    def is_pressed(self) -> bool:
        """Check if hotkey is currently pressed."""
        return self._is_pressed