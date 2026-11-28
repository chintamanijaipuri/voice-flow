"""Handles application startup on Windows login."""

import os
import sys
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

def get_startup_folder() -> Path:
    """Get the Windows Startup folder path."""
    return Path(os.getenv("APPDATA")) / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup"

def is_configured_to_run_on_startup() -> bool:
    """Check if the application is configured to run on startup."""
    shortcut_path = get_startup_folder() / "VoiceFlow.lnk"
    return shortcut_path.exists()

def configure_run_on_startup(enable: bool):
    """Enable or disable running the application on startup."""
    shortcut_path = get_startup_folder() / "VoiceFlow.lnk"
    if enable:
        if not is_configured_to_run_on_startup():
            create_shortcut(shortcut_path)
    else:
        if is_configured_to_run_on_startup():
            try:
                shortcut_path.unlink()
                logger.info("Startup shortcut removed.")
            except Exception as e:
                logger.error(f"Failed to remove startup shortcut: {e}")

def create_shortcut(shortcut_path: Path):
    """Create a shortcut to the application in the specified path."""
    try:
        import winshell
        from win32com.client import Dispatch

        shell = Dispatch("WScript.Shell")
        shortcut = shell.CreateShortCut(str(shortcut_path))
        shortcut.Targetpath = sys.executable
        shortcut.Arguments = f"-m voice_flow"
        shortcut.WorkingDirectory = str(Path.cwd())
        shortcut.IconLocation = sys.executable
        shortcut.save()
        logger.info(f"Startup shortcut created at {shortcut_path}")
    except ImportError:
        logger.error("Could not create startup shortcut: winshell or pywin32 is not installed. Please install it with 'pip install winshell pywin32'")
    except Exception as e:
        logger.error(f"Failed to create startup shortcut: {e}")
