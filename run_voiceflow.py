"""PyInstaller entry point for Voice Flow (run as script, not module)."""

from voice_flow.main import main
import sys

if __name__ == "__main__":
    sys.exit(main())