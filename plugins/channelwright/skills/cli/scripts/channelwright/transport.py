"""HTTP transport built on urllib: proxy aware, no redirects, bounded retries."""

from __future__ import annotations

import json
import socket
import time
import urllib.error
import urllib.request
from typing import Any, Optional
from urllib.parse import urlencode, urlsplit

from . import __version__

USER_AGENT = f"channelwright/{__version__}"
RETRY_STATUSES = {429, 500, 502, 503, 504}
BACKOFF_BASE = 0.5  # seconds; tests set this to 0


class TransportError(Exception):
    """The request never produced an HTTP response (DNS, TLS, reset, timeout)."""


class ApiError(Exception):
    """The server answered with an error status."""

    def __init__(self, status: int, message: str, reason: str = "", payload: Any = None):
        super().__init__(message)
        self.status = status
        self.reason = reason
        self.payload = payload


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never follow redirects.

    A resumable upload answers 308 without a Location header, and a bearer
    token must never be replayed against a host the caller did not choose.
    """

    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: D102
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _without_query(url: str) -> str:
    parts = urlsplit(url)
    return f"{parts.scheme}://{parts.netloc}{parts.path}"


def raw(method: str, url: str, headers: Optional[dict] = None, data: Optional[bytes] = None,
        timeout: float = 120):
    """Send one request. Returns (status, headers, body) for every HTTP status."""
    merged = {"User-Agent": USER_AGENT}
    merged.update(headers or {})
    request = urllib.request.Request(url, data=data, method=method, headers=merged)
    try:
        with _OPENER.open(request, timeout=timeout) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read()
        finally:
            exc.close()
        return exc.code, exc.headers, body
    except (urllib.error.URLError, socket.timeout, ConnectionError, TimeoutError) as exc:
        reason = getattr(exc, "reason", exc)
        raise TransportError(f"Network error calling {_without_query(url)}: {reason}") from exc


def parse_error(status: int, body: Optional[bytes]) -> ApiError:
    """Turn a Google or OpenAI error body into an ApiError."""
    text = body.decode("utf-8", "replace") if body else ""
    try:
        payload = json.loads(text) if text else None
    except ValueError:
        return ApiError(status, text.strip()[:500] or f"HTTP {status}")
    error = payload.get("error") if isinstance(payload, dict) else None
    if isinstance(error, dict):
        reason = ""
        details = error.get("errors") or []
        if details and isinstance(details[0], dict):
            reason = details[0].get("reason", "") or ""
        reason = reason or str(error.get("status") or error.get("code") or "")
        return ApiError(status, str(error.get("message") or f"HTTP {status}"), reason, payload)
    if isinstance(error, str):
        return ApiError(status, str(payload.get("error_description") or error), error, payload)
    return ApiError(status, f"HTTP {status}", "", payload)


def sleep(seconds: float) -> None:
    """Single place that waits, so tests can replace it."""
    time.sleep(seconds)


def backoff(attempt: int) -> None:
    sleep(BACKOFF_BASE * (2 ** attempt))


def _clean(params: dict) -> dict:
    return {key: value for key, value in params.items() if value is not None and value != ""}


def call_json(method: str, url: str, *, params: Optional[dict] = None, body: Any = None,
              form: Optional[dict] = None, token: Optional[str] = None,
              headers: Optional[dict] = None, retries: int = 4, timeout: float = 120) -> Any:
    """Call a JSON API, retrying transient failures, and return the decoded body."""
    if params:
        query = urlencode(_clean(params), doseq=True)
        if query:
            url = f"{url}{'&' if '?' in url else '?'}{query}"
    merged = {"Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        merged["Content-Type"] = "application/json; charset=UTF-8"
    elif form is not None:
        data = urlencode(form).encode("utf-8")
        merged["Content-Type"] = "application/x-www-form-urlencoded"
    if token:
        merged["Authorization"] = f"Bearer {token}"
    merged.update(headers or {})

    attempt = 0
    while True:
        try:
            status, _headers, payload = raw(method, url, headers=merged, data=data, timeout=timeout)
        except TransportError:
            if attempt >= retries:
                raise
            backoff(attempt)
            attempt += 1
            continue
        if status in RETRY_STATUSES and attempt < retries:
            backoff(attempt)
            attempt += 1
            continue
        if 200 <= status < 300:
            if not payload:
                return {}
            try:
                return json.loads(payload.decode("utf-8"))
            except ValueError as exc:
                raise ApiError(status, "The server returned a response that is not JSON.") from exc
        raise parse_error(status, payload)
