"""Allow `python -m voice_flow` to run the app."""

from .main import main
import sys

if __name__ == "__main__":
    sys.exit(main())