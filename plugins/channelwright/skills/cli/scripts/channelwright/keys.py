"""API keys for the image and voice services.

A key comes from the plugin's own settings first (entered when the plugin is
installed, passed to the MCP server as CHANNELWRIGHT_*_API_KEY), then from the
service's usual environment variable, then from a file in the config home that
only the owner can read. Keys reach that file through the local connect page,
never through a chat. Nothing here prints or returns a
key value: callers get the key itself only from `get`.
"""

from __future__ import annotations

import json
import os

from . import config, transport

# provider -> what it is for, its environment variable, and where to get a key
PROVIDERS = {
    "openai": {
        "label": "OpenAI",
        "purpose": "AI thumbnail art (GPT Image)",
        "env": "OPENAI_API_KEY",
        "plugin_env": "CHANNELWRIGHT_OPENAI_API_KEY",
        "get_key_url": "https://platform.openai.com/api-keys",
    },
    "elevenlabs": {
        "label": "ElevenLabs",
        "purpose": "AI narration (text to speech)",
        "env": "ELEVENLABS_API_KEY",
        "plugin_env": "CHANNELWRIGHT_ELEVENLABS_API_KEY",
        "get_key_url": "https://elevenlabs.io/app/settings/api-keys",
    },
}

_KEYS_FILE = "keys.json"


class KeyRejected(Exception):
    """The service refused the key, or could not check it."""


def _check(provider: str) -> dict:
    if provider not in PROVIDERS:
        raise ValueError(f"Unknown service {provider!r}. Use one of: {', '.join(PROVIDERS)}.")
    return PROVIDERS[provider]


def _load() -> dict:
    path = config.home() / _KEYS_FILE
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _lookup(provider: str) -> tuple[str | None, str | None]:
    info = _check(provider)
    for variable, label in ((info["plugin_env"], "plugin settings"), (info["env"], "environment")):
        value = os.environ.get(variable, "").strip()
        if value:
            return value, label
    saved = _load().get(provider)
    return (str(saved), "saved") if saved else (None, None)


def get(provider: str) -> str | None:
    """Return the key for a provider, or None."""
    return _lookup(provider)[0]


def source(provider: str) -> str | None:
    """Where the key comes from: plugin settings, environment, saved, or None."""
    return _lookup(provider)[1]


def save(provider: str, key: str) -> None:
    _check(provider)
    key = key.strip()
    if not key or any(char.isspace() for char in key) or len(key) > 512:
        raise ValueError("That does not look like an API key.")
    data = _load()
    data[provider] = key
    config.write_private(config.home() / _KEYS_FILE, json.dumps(data, indent=2) + "\n")


def remove(provider: str) -> bool:
    _check(provider)
    data = _load()
    if provider not in data:
        return False
    del data[provider]
    path = config.home() / _KEYS_FILE
    if data:
        config.write_private(path, json.dumps(data, indent=2) + "\n")
    else:
        path.unlink()
    return True


def status() -> dict:
    """Which keys are available and where they come from. Never the values."""
    return {
        provider: {
            "set": bool(get(provider)),
            "source": source(provider),
            "purpose": info["purpose"],
        }
        for provider, info in PROVIDERS.items()
    }


def verify(provider: str, key: str) -> dict:
    """Ask the service whether the key works, with one cheap read-only call."""
    _check(provider)
    if provider == "openai":
        url = config.openai_base() + "/models"
        headers = {"Authorization": f"Bearer {key}"}
    else:
        url = config.elevenlabs_base() + "/v2/voices?page_size=1"
        headers = {"xi-api-key": key}
    status_code, _headers, body = transport.raw("GET", url, headers=headers, timeout=30)
    if 200 <= status_code < 300:
        return {"ok": True}
    if status_code == 401:
        raise KeyRejected(f"{PROVIDERS[provider]['label']} did not accept that key.")
    if status_code == 403:
        # A restricted key can still work for the one thing channelwright needs.
        return {"ok": True, "note": "The key works but cannot list resources; that is fine."}
    error = transport.parse_error(status_code, body)
    raise KeyRejected(f"{PROVIDERS[provider]['label']} answered {status_code}: {error}")
