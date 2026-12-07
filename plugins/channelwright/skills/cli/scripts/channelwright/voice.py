"""Narration through the ElevenLabs text-to-speech API.

Needs an ElevenLabs key, from ELEVENLABS_API_KEY or saved by the connect page.
Long scripts are split at paragraph and sentence boundaries, voiced piece by
piece with the neighbouring text as context, and joined into one MP3.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

from . import config, keys, transport
from .images import MissingDependency

DEFAULT_MODEL = "eleven_multilingual_v2"
DEFAULT_FORMAT = "mp3_44100_128"
WORDS_PER_MINUTE = 155  # matches the production criteria's default narration pace

# Characters per request, by model. Unknown models get the smallest safe size.
_MODEL_LIMITS = {
    "eleven_v4": 100_000,
    "eleven_v4_turbo": 40_000,
    "eleven_v3": 5_000,
    "eleven_multilingual_v2": 10_000,
    "eleven_flash_v2_5": 40_000,
}
_FALLBACK_LIMIT = 5_000
_CONTEXT_CHARS = 300


def _key() -> str:
    key = keys.get("elevenlabs")
    if not key:
        raise MissingDependency(
            "No ElevenLabs key is connected. Run `connect` to add one on the local connect page "
            "(never paste it into a chat), or set ELEVENLABS_API_KEY."
        )
    return key


def list_voices(search: str | None = None, limit: int = 30) -> dict:
    """The voices this account can use, newest first as ElevenLabs orders them."""
    response = transport.call_json(
        "GET",
        config.elevenlabs_base() + "/v2/voices",
        params={"search": search, "page_size": max(1, min(limit, 100))},
        headers={"xi-api-key": _key()},
        retries=2,
        timeout=60,
    )
    voices = []
    for item in response.get("voices") or []:
        labels = item.get("labels") or {}
        voices.append(
            {
                "voice_id": item.get("voice_id"),
                "name": item.get("name"),
                "category": item.get("category"),
                "description": item.get("description")
                or ", ".join(str(value) for value in labels.values() if value),
                "preview_url": item.get("preview_url"),
            }
        )
    return {"voices": voices, "default_voice": config.load_settings().get("voice")}


def split_text(text: str, limit: int) -> list[str]:
    """Split text into pieces of at most `limit` characters without breaking sentences."""
    text = text.strip()
    if len(text) <= limit:
        return [text] if text else []
    pieces: list[str] = []
    current = ""
    units = []
    for paragraph in re.split(r"\n\s*\n", text):
        paragraph = paragraph.strip()
        if not paragraph:
            continue
        if len(paragraph) <= limit:
            units.append(paragraph)
            continue
        sentences = re.split(r"(?<=[.!?])\s+", paragraph)
        for sentence in sentences:
            while len(sentence) > limit:  # A single sentence longer than the limit.
                cut = sentence.rfind(" ", 0, limit)
                cut = cut if cut > 0 else limit
                units.append(sentence[:cut].strip())
                sentence = sentence[cut:].strip()
            if sentence:
                units.append(sentence)
    for unit in units:
        joiner = "\n\n" if current else ""
        if len(current) + len(joiner) + len(unit) <= limit:
            current += joiner + unit
        else:
            pieces.append(current)
            current = unit
    if current:
        pieces.append(current)
    return pieces


def _speak(key: str, voice_id: str, body: dict, output_format: str) -> bytes:
    url = f"{config.elevenlabs_base()}/v1/text-to-speech/{voice_id}?output_format={output_format}"
    headers = {"xi-api-key": key, "Content-Type": "application/json", "Accept": "audio/mpeg"}
    data = json.dumps(body).encode("utf-8")
    attempt = 0
    while True:
        try:
            status, _headers, payload = transport.raw(
                "POST", url, headers=headers, data=data, timeout=600
            )
        except transport.TransportError:
            if attempt >= 2:
                raise
            transport.backoff(attempt)
            attempt += 1
            continue
        if status in transport.RETRY_STATUSES and attempt < 2:
            transport.backoff(attempt)
            attempt += 1
            continue
        if 200 <= status < 300:
            if not payload:
                raise transport.ApiError(502, "The voice API returned no audio.")
            return payload
        error = transport.parse_error(status, payload)
        detail = (error.payload or {}).get("detail") if isinstance(error.payload, dict) else None
        if isinstance(detail, dict) and detail.get("message"):
            raise transport.ApiError(status, str(detail["message"]), str(detail.get("status", "")))
        raise error


def generate(
    text: str,
    destination: Path,
    voice_id: str | None = None,
    model: str | None = None,
    output_format: str = DEFAULT_FORMAT,
) -> dict:
    """Voice a script and save it as one audio file."""
    key = _key()
    voice_id = voice_id or config.load_settings().get("voice")
    if not voice_id:
        raise ValueError(
            "No voice chosen. Run `voice list`, pick one with the user, and pass --voice, "
            "or save a default with `config set voice <voice_id>`."
        )
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", voice_id):
        raise ValueError("That voice id does not look right. Copy it from `voice list`.")
    if not re.fullmatch(r"[a-z0-9_]{1,32}", output_format):
        raise ValueError("Unknown audio format. Use a value such as mp3_44100_128.")
    model = model or os.environ.get("CHANNELWRIGHT_VOICE_MODEL") or DEFAULT_MODEL
    pieces = split_text(text, _MODEL_LIMITS.get(model, _FALLBACK_LIMIT))
    if not pieces:
        raise ValueError("The narration text is empty.")

    audio = bytearray()
    for index, piece in enumerate(pieces):
        body = {"text": piece, "model_id": model}
        if index > 0:
            body["previous_text"] = pieces[index - 1][-_CONTEXT_CHARS:]
        if index + 1 < len(pieces):
            body["next_text"] = pieces[index + 1][:_CONTEXT_CHARS]
        audio += _speak(key, voice_id, body, output_format)

    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(bytes(audio))
    words = len(text.split())
    return {
        "file": str(destination),
        "voice_id": voice_id,
        "model": model,
        "characters": sum(len(piece) for piece in pieces),
        "requests": len(pieces),
        "estimated_minutes": round(words / WORDS_PER_MINUTE, 1),
        "bytes": len(audio),
    }
