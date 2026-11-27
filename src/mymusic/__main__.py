"""Module entry point for `python -m mymusic`."""

import sys

from mymusic.gui import run_app

if __name__ == "__main__":
    raise SystemExit(run_app())
