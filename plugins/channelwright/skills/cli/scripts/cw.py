#!/usr/bin/env python3
"""Entry point for the channelwright command-line tool.

Run `python3 cw.py --help` for the command list. Standard library only.
"""

import sys
from pathlib import Path

if sys.version_info < (3, 9):
    sys.exit("channelwright needs Python 3.9 or newer.")

sys.path.insert(0, str(Path(__file__).resolve().parent))

from channelwright.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
