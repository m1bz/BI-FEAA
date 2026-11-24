"""Convenience launcher for the Streamlit dashboard."""
from pathlib import Path
import subprocess
import sys


PROJECT_DIR = Path(__file__).resolve().parent
APP_FILE = PROJECT_DIR / "app.py"


def main():
    arguments = sys.argv[1:]
    # Accept the familiar `runserver` spelling as an optional alias.
    if arguments and arguments[0] == "runserver":
        arguments = arguments[1:]
    command = [sys.executable, "-m", "streamlit", "run", str(APP_FILE), *arguments]
    return subprocess.call(command, cwd=PROJECT_DIR)


if __name__ == "__main__":
    raise SystemExit(main())
