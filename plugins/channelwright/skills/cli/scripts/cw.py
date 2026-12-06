#!/usr/bin/env python3
"""Entry point for the channelwright command-line tool.

Run `python3 cw.py --help` for the command list. Standard library only.
"""

import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit(
        "channelwright needs Python 3.11 or newer; this is Python %d.%d. "
        "Run cw.py with a newer python3.x if one is installed, or install one "
        "(on a Mac: `brew install python`, or https://www.python.org/downloads/)."
        % sys.version_info[:2]
    )

sys.path.insert(0, str(Path(__file__).resolve().parent))

from channelwright.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
