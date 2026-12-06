#!/usr/bin/env python3
"""Entry point for the channelwright command-line tool.

Run `python3 cw.py --help` for the command list. Standard library only.
"""

import sys
from pathlib import Path

if sys.version_info < (3, 11):
    sys.exit(
        "channelwright needs Python 3.11 or newer; this is Python %d.%d. "
        "Run cw.py with a newer Python if one is installed (python3.N, or `py -3` "
        "on Windows), or install one from https://www.python.org/downloads/ "
        "(on a Mac, `brew install python` also works)."
        % sys.version_info[:2]
    )

sys.path.insert(0, str(Path(__file__).resolve().parent))

from channelwright.cli import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
