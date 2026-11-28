"""System tray indicator for Voice Flow."""

import threading
import logging
import os
from typing import Optional
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

from .config import Config
from . import startup

logger = logging.getLogger(__name__)


class TrayIndicator:
    """System tray icon with state indication."""

    def __init__(self, config: Config, on_exit=None, memory=None):
        self.config = config
        self.on_exit = on_exit
        self.memory = memory
        self._icon: Optional[pystray.Icon] = None
        self._thread: Optional[threading.Thread] = None
        self._state = "idle"  # idle, recording, processing
        self._lock = threading.Lock()

        # Create simple colored icons
        self._icons = {
            "idle": self._create_icon("#808080"),      # Gray
            "recording": self._create_icon("#FF0000"), # Red
            "processing": self._create_icon("#FFA500"), # Orange
            "error": self._create_icon("#FF0000"),     # Red
        }

    def _create_icon(self, color: str) -> Image.Image:
        """Create a simple circular icon with the given color."""
        size = 64
        img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        # Draw a circle
        margin = 4
        draw.ellipse([margin, margin, size - margin, size - margin], fill=color)
        return img

    def start(self) -> bool:
        """Start the system tray icon."""
        if not self.config.show_tray_icon:
            logger.info("Tray icon disabled in config")
            return True

        try:
            menu_items = [
                pystray.MenuItem("Voice Flow", None, enabled=False),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Status: Idle", self._get_status_text, enabled=False),
                pystray.Menu.SEPARATOR,
            ]
            if self.memory:
                menu_items += [
                    pystray.MenuItem(self._get_memory_text, None, enabled=False),
                    pystray.MenuItem("Open memory file", self._open_memory),
                ]
            menu_items += [
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(
                    "Run on Startup",
                    self._toggle_startup,
                    checked=lambda item: startup.is_configured_to_run_on_startup()
                ),
                pystray.MenuItem("Exit", self._on_exit),
            ]
            menu = pystray.Menu(*menu_items)

            self._icon = pystray.Icon(
                "voice_flow",
                self._icons["idle"],
                "Voice Flow - Idle",
                menu
            )

            self._thread = threading.Thread(target=self._icon.run, daemon=True)
            self._thread.start()
            logger.info("System tray icon started")
            return True
        except Exception as e:
            logger.error(f"Failed to start system tray: {e}")
            return False

    def stop(self) -> None:
        """Stop the system tray icon."""
        if self._icon:
            try:
                self._icon.stop()
                logger.info("System tray icon stopped")
            except Exception as e:
                logger.error(f"Error stopping tray icon: {e}")

    def set_state(self, state: str) -> None:
        """Update the tray icon state."""
        with self._lock:
            if state not in self._icons:
                logger.warning(f"Unknown tray state: {state}")
                return

            self._state = state
            if self._icon:
                try:
                    self._icon.icon = self._icons[state]
                    status_text = {
                        "idle": "Idle (hold hotkey to record)",
                        "recording": "Recording...",
                        "processing": "Transcribing...",
                        "error": "Error occurred"
                    }
                    self._icon.title = f"Voice Flow - {status_text.get(state, state)}"
                    # Update menu item
                    self.update_menu()
                except Exception as e:
                    logger.error(f"Error updating tray icon: {e}")

    def update_menu(self) -> None:
        """Update the menu to reflect current state."""
        if self._icon and self._icon.menu:
            # This forces pystray to re-render the menu items
            self._icon.update_menu()

    def _get_status_text(self, item) -> str:
        """Get status text for menu."""
        return f"Status: {self._state.capitalize()}"

    def _get_memory_text(self) -> str:
        """Get memory count for menu."""
        if self.memory:
            return f"Learned corrections: {self.memory.count}"
        return "Learned corrections: N/A"

    def _open_memory(self, item) -> None:
        """Open the memory file in the default editor."""
        try:
            if self.memory and self.memory.path.exists():
                os.startfile(str(self.memory.path))
        except Exception as e:
            logger.error(f"Error opening memory file: {e}")

    def _on_exit(self, item) -> None:
        """Handle exit menu click."""
        if self._icon:
            self._icon.stop()
        if self.on_exit:
            self.on_exit()

    def _toggle_startup(self, item):
        """Toggle running the application on startup."""
        startup.configure_run_on_startup(not startup.is_configured_to_run_on_startup())