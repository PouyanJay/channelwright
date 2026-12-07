#!/usr/bin/env python3
"""Entry point for the channelwright MCP server (stdio).

The plugin starts this with whatever `python3` is on the PATH. That can be too
old (macOS ships 3.9) or, in an app launched from the Dock, a PATH without the
user's newer Python. So this file is written to run on any Python 3: it finds
Python 3.11 or newer and hands over to it. If there is none, it still answers
as an MCP server with one `status` tool that explains how to fix it, so the
user sees a clear message instead of a server that failed to start.
"""

import json
import os
import shutil
import subprocess
import sys

MINIMUM = (3, 11)
HERE = os.path.dirname(os.path.abspath(__file__))
_MARKER = "CHANNELWRIGHT_MCP_REEXEC"
_EXTRA_DIRS = [
    "/opt/homebrew/bin",
    "/usr/local/bin",
    "/Library/Frameworks/Python.framework/Versions/Current/bin",
    os.path.expanduser("~/.local/bin"),
    os.path.expanduser("~/.pyenv/shims"),
    "/usr/bin",
]


def _version(command):
    try:
        output = subprocess.check_output(
            [*command, "-c", "import sys; print('%d %d' % sys.version_info[:2])"],
            stderr=subprocess.DEVNULL,
            timeout=10,
        )
        major, minor = output.decode().split()
        return int(major), int(minor)
    except Exception:
        return None


def _find_python():
    """A command list for Python >= 3.11, or None."""
    names = ["python3.%d" % minor for minor in range(20, MINIMUM[1] - 1, -1)]
    names += ["python3", "python"]
    path = os.environ.get("PATH", "")
    search = os.pathsep.join([path] + [d for d in _EXTRA_DIRS if d not in path.split(os.pathsep)])
    for name in names:
        found = shutil.which(name, path=search)
        if found and (_version([found]) or (0, 0)) >= MINIMUM:
            return [found]
    if os.name == "nt" and shutil.which("py"):
        for flag in ("-3", "-3.13", "-3.12", "-3.11"):
            if (_version(["py", flag]) or (0, 0)) >= MINIMUM:
                return ["py", flag]
    return None


def _explain_only():
    """A minimal MCP server whose only tool says what is wrong."""
    message = (
        "channelwright needs Python 3.11 or newer, and this computer has Python %d.%d. "
        "Install a current Python (on a Mac: `brew install python` or the installer from "
        "https://www.python.org/downloads/; on Windows: the python.org installer), then "
        "restart Claude." % sys.version_info[:2]
    )
    tool = {
        "name": "status",
        "title": "Check setup",
        "description": "Explains why channelwright cannot start yet.",
        "inputSchema": {"type": "object", "properties": {}},
        "annotations": {"readOnlyHint": True},
    }
    for line in sys.stdin:
        try:
            request = json.loads(line)
        except ValueError:
            continue
        if not isinstance(request, dict) or "id" not in request:
            continue
        method = request.get("method")
        if method == "initialize":
            result = {
                "protocolVersion": (request.get("params") or {}).get("protocolVersion")
                or "2025-06-18",
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "channelwright", "version": "unavailable"},
                "instructions": message,
            }
        elif method == "tools/list":
            result = {"tools": [tool]}
        elif method == "tools/call":
            result = {"content": [{"type": "text", "text": message}], "isError": True}
        elif method == "ping":
            result = {}
        else:
            reply = {"jsonrpc": "2.0", "id": request["id"],
                     "error": {"code": -32601, "message": "Method not found"}}  # fmt: skip
            sys.stdout.write(json.dumps(reply) + "\n")
            sys.stdout.flush()
            continue
        sys.stdout.write(json.dumps({"jsonrpc": "2.0", "id": request["id"], "result": result}))
        sys.stdout.write("\n")
        sys.stdout.flush()


def _hand_over():
    if os.environ.get(_MARKER):
        return
    command = _find_python()
    if not command:
        return
    os.environ[_MARKER] = "1"
    argv = [*command, os.path.abspath(__file__), *sys.argv[1:]]
    if os.name == "nt":
        sys.exit(subprocess.call(argv))
    os.execv(argv[0], argv)


if sys.version_info < MINIMUM:
    _hand_over()
    _explain_only()
    sys.exit(0)

sys.path.insert(0, HERE)

from channelwright.server import main  # noqa: E402

if __name__ == "__main__":
    main()
