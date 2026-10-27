"""PyInstaller entry point: quietOS.exe"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

from quietos.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
