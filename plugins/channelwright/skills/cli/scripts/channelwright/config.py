"""Paths, endpoints and non-secret settings.

Nothing in this module reads, prints or returns a secret value.
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
from pathlib import Path
from urllib.parse import urlparse

APP = "channelwright"

# Google endpoints. Overrides exist for tests only and are honoured only when
# they point at this machine, so an environment variable can never redirect a
# sign-in or an upload to another host.
_ENDPOINTS = {
    "CHANNELWRIGHT_YOUTUBE_API": "https://www.googleapis.com/youtube/v3",
    "CHANNELWRIGHT_UPLOAD_API": "https://www.googleapis.com/upload/youtube/v3",
    "CHANNELWRIGHT_ANALYTICS_API": "https://youtubeanalytics.googleapis.com/v2",
    "CHANNELWRIGHT_AUTH_URL": "https://accounts.google.com/o/oauth2/v2/auth",
    "CHANNELWRIGHT_TOKEN_URL": "https://oauth2.googleapis.com/token",
    "CHANNELWRIGHT_DEVICE_URL": "https://oauth2.googleapis.com/device/code",
    "CHANNELWRIGHT_REVOKE_URL": "https://oauth2.googleapis.com/revoke",
}

_LOOPBACK = {"127.0.0.1", "localhost", "::1"}
_SECRET_WORDS = ("key", "secret", "token", "password", "credential")


def is_loopback(url: str) -> bool:
    return (urlparse(url).hostname or "") in _LOOPBACK


def cloud_session() -> bool:
    """True inside a Claude Code cloud session, whose VM sets CLAUDE_CODE_REMOTE=true.

    A cloud workspace is temporary and the user's browser cannot reach its loopback
    address, so the connect page and saved sign-ins do not work there.
    """
    return os.environ.get("CLAUDE_CODE_REMOTE", "").lower() == "true"


def endpoint(name: str) -> str:
    """Return the base URL for a Google endpoint."""
    default = _ENDPOINTS[name]
    override = os.environ.get(name)
    if not override:
        return default
    if is_loopback(override):
        return override.rstrip("/")
    print(
        f"warning: ignoring {name}: overrides must point at 127.0.0.1 or localhost",
        file=sys.stderr,
    )
    return default


def _https_base(variable: str, default: str) -> str:
    """A service base URL that may be overridden, but only with https or loopback."""
    override = os.environ.get(variable)
    if not override:
        return default
    if override.startswith("https://") or is_loopback(override):
        return override.rstrip("/")
    print(f"warning: ignoring {variable}: it must use https", file=sys.stderr)
    return default


def openai_base() -> str:
    """Base URL for the OpenAI API. Honours OPENAI_BASE_URL."""
    return _https_base("OPENAI_BASE_URL", "https://api.openai.com/v1")


def elevenlabs_base() -> str:
    """Base URL for the ElevenLabs API. Honours ELEVENLABS_BASE_URL."""
    return _https_base("ELEVENLABS_BASE_URL", "https://api.elevenlabs.io")


def home() -> Path:
    """Directory that holds the sign-in files. Never inside the plugin folder."""
    override = os.environ.get("CHANNELWRIGHT_HOME")
    if override:
        return Path(override).expanduser()
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base_dir = Path(xdg).expanduser() if xdg else Path.home() / ".config"
    return base_dir / APP


def _restrict(path: Path, mode: int) -> None:
    with contextlib.suppress(OSError):  # Not every filesystem supports POSIX modes.
        os.chmod(path, mode)


def ensure_home() -> Path:
    directory = home()
    directory.mkdir(parents=True, exist_ok=True)
    _restrict(directory, 0o700)
    return directory


def write_private(path: Path, text: str) -> None:
    """Write a file that only the current user can read, atomically."""
    ensure_home()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(text)
    os.replace(str(tmp), str(path))
    _restrict(path, 0o600)


def _settings_path() -> Path:
    return home() / "config.json"


def load_settings() -> dict:
    path = _settings_path()
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def set_setting(key: str, value: str) -> dict:
    """Store a non-secret setting such as the channel workspace path."""
    lowered = key.lower()
    if any(word in lowered for word in _SECRET_WORDS):
        raise ValueError(
            "Secrets are never stored in settings. Connect the service with `connect`, "
            "or set its environment variable such as OPENAI_API_KEY."
        )
    settings = load_settings()
    settings[key] = value
    write_private(_settings_path(), json.dumps(settings, indent=2, sort_keys=True) + "\n")
    return settings
