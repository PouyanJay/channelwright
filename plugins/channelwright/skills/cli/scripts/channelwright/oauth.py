"""Google sign-in for a user's own OAuth client.

Two flows are supported:

* loopback (default): opens the browser on this machine and receives the
  answer on 127.0.0.1. Full scopes. Uses a "Desktop app" OAuth client.
* device: shows a short code to type at google.com/device. For machines with
  no browser. Google limits this flow to the `youtube` and `youtube.readonly`
  scopes, so comments, captions and analytics are not available through it.
  Uses a "TVs and Limited Input devices" OAuth client.

Tokens are written to the config home with owner-only permissions and are
never printed.
"""

from __future__ import annotations

import base64
import contextlib
import hashlib
import json
import os
import secrets
import socketserver
import sys
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

from . import config, transport


class AuthError(Exception):
    """Sign-in is missing, expired, or was refused."""


class LocalHTTPServer(HTTPServer):
    """An HTTP server on 127.0.0.1 that skips the reverse DNS lookup.

    HTTPServer looks up the machine's full host name when it starts, which can
    stall for half a minute on some networks. A loopback server never needs it.
    """

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


_SCOPE_BASE = "https://www.googleapis.com/auth/"
SCOPE_SETS = {
    # Manage videos, comments and captions, plus read analytics.
    "full": [_SCOPE_BASE + "youtube.force-ssl", _SCOPE_BASE + "yt-analytics.readonly"],
    # Upload and manage videos and playlists. No comments, captions or analytics.
    "publish": [_SCOPE_BASE + "youtube"],
    # Look, do not touch.
    "readonly": [_SCOPE_BASE + "youtube.readonly", _SCOPE_BASE + "yt-analytics.readonly"],
}
DEVICE_SCOPE_SETS = {
    "publish": [_SCOPE_BASE + "youtube"],
    "readonly": [_SCOPE_BASE + "youtube.readonly"],
}

INVALID_GRANT_HELP = (
    "Google rejected the saved sign-in (invalid_grant). It was revoked or it expired. "
    "If your Google Cloud app is still in 'Testing', sign-ins expire after 7 days: "
    "set the app to 'In production' on the OAuth consent screen, then run `auth login` again."
)

_TOKEN_FILE = "token.json"
_PENDING_DEVICE_FILE = "pending_device.json"
_AUTH_URL_FILE = "auth_url.txt"


# --------------------------------------------------------------------------
# OAuth client files
# --------------------------------------------------------------------------


def client_path(kind: str) -> Path:
    name = "client_secret_device.json" if kind == "device" else "client_secret.json"
    return config.home() / name


def _parse_client(text: str) -> tuple[str, str]:
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise AuthError("The OAuth client file is not valid JSON.") from exc
    if isinstance(data, dict):
        for wrapper in ("installed", "web"):
            if isinstance(data.get(wrapper), dict):
                data = data[wrapper]
                break
    client_id = data.get("client_id") if isinstance(data, dict) else None
    if not client_id:
        raise AuthError(
            "The OAuth client file has no client_id. Download the JSON for your OAuth "
            "client from Google Cloud Console (Clients > your client > Download JSON)."
        )
    return str(client_id), str(data.get("client_secret") or "")


def import_client(source: str, kind: str) -> Path:
    """Copy a downloaded client file into the config home with private permissions."""
    path = Path(source).expanduser()
    if not path.is_file():
        raise AuthError(f"OAuth client file not found: {path}")
    return import_client_text(path.read_text(encoding="utf-8"), kind)


def import_client_text(text: str, kind: str) -> Path:
    """Save the contents of a client file, as the connect page receives it."""
    client_id, client_secret = _parse_client(text)
    destination = client_path(kind)
    payload = {"installed": {"client_id": client_id, "client_secret": client_secret}}
    config.write_private(destination, json.dumps(payload, indent=2) + "\n")
    return destination


def load_client(kind: str) -> tuple[str, str]:
    candidates = []
    env = os.environ.get("CHANNELWRIGHT_CLIENT_FILE")
    if env and kind != "device":
        candidates.append(Path(env).expanduser())
    candidates.append(client_path(kind))
    for candidate in candidates:
        if candidate.is_file():
            return _parse_client(candidate.read_text(encoding="utf-8"))
    label = "TVs and Limited Input devices" if kind == "device" else "Desktop app"
    raise AuthError(
        f"No OAuth client file found. Create a '{label}' OAuth client in Google Cloud "
        f"Console, download its JSON, and pass it once with --client-file, or save it as "
        f"{client_path(kind)}."
    )


# --------------------------------------------------------------------------
# Token storage
# --------------------------------------------------------------------------


def load_token() -> dict | None:
    path = config.home() / _TOKEN_FILE
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def _store(
    response: dict, scopes: list, kind: str, client_id: str, previous: dict | None = None
) -> dict:
    previous = previous or {}
    now = int(time.time())
    granted = str(response.get("scope") or "").split() or list(scopes)
    token = {
        "access_token": response["access_token"],
        "refresh_token": response.get("refresh_token") or previous.get("refresh_token"),
        "expires_at": now + int(response.get("expires_in", 3600)),
        "scopes": granted,
        "client_kind": kind,
        "client_id": client_id,
        "created_at": previous.get("created_at", now),
    }
    config.write_private(config.home() / _TOKEN_FILE, json.dumps(token, indent=2) + "\n")
    return token


def refresh(token: dict) -> dict:
    if not token.get("refresh_token"):
        raise AuthError("The sign-in has expired and cannot be renewed. Run `auth login` again.")
    kind = token.get("client_kind", "desktop")
    client_id, client_secret = load_client(kind)
    try:
        response = transport.call_json(
            "POST",
            config.endpoint("CHANNELWRIGHT_TOKEN_URL"),
            form={
                "client_id": client_id,
                "client_secret": client_secret,
                "refresh_token": token["refresh_token"],
                "grant_type": "refresh_token",
            },
        )
    except transport.ApiError as exc:
        if exc.reason == "invalid_grant":
            raise AuthError(INVALID_GRANT_HELP) from exc
        raise
    return _store(response, token.get("scopes", []), kind, client_id, previous=token)


def access_token() -> str:
    """Return a valid access token, renewing it when it is about to expire."""
    token = load_token()
    if not token:
        raise AuthError("Not signed in to YouTube. Run `auth login` first.")
    if token.get("expires_at", 0) - 60 > time.time():
        return token["access_token"]
    return refresh(token)["access_token"]


def has_scope(short_name: str) -> bool:
    token = load_token() or {}
    return (_SCOPE_BASE + short_name) in token.get("scopes", [])


# --------------------------------------------------------------------------
# Loopback flow
# --------------------------------------------------------------------------

_DONE_PAGE = (
    "<!doctype html><meta charset='utf-8'><title>channelwright</title>"
    "<body style='font-family:system-ui;margin:4rem auto;max-width:32rem'>"
    "<h1>{title}</h1><p>{detail}</p></body>"
)


class LoopbackRequest:
    """One browser sign-in: the consent address to open and what is needed to finish it."""

    def __init__(self, scope_set: str, redirect_uri: str):
        self.scopes = SCOPE_SETS[scope_set]
        self.client_id, self.client_secret = load_client("desktop")
        self.redirect_uri = redirect_uri
        self.verifier = secrets.token_urlsafe(64)
        self.state = secrets.token_urlsafe(24)
        challenge = (
            base64.urlsafe_b64encode(hashlib.sha256(self.verifier.encode("ascii")).digest())
            .rstrip(b"=")
            .decode("ascii")
        )
        self.url = (
            config.endpoint("CHANNELWRIGHT_AUTH_URL")
            + "?"
            + urlencode(
                {
                    "client_id": self.client_id,
                    "redirect_uri": redirect_uri,
                    "response_type": "code",
                    "scope": " ".join(self.scopes),
                    "access_type": "offline",
                    "prompt": "consent",
                    "state": self.state,
                    "code_challenge": challenge,
                    "code_challenge_method": "S256",
                }
            )
        )

    def finish(self, answer: dict) -> dict:
        """Check Google's answer, trade the code for tokens, and save them."""
        if "error" in answer:
            raise AuthError(f"Google sign-in was not approved: {answer['error']}")
        if not secrets.compare_digest(str(answer.get("state", "")), self.state):
            raise AuthError("The sign-in answer did not match this request. Sign in again.")
        if not answer.get("code"):
            raise AuthError("Google sent no sign-in code. Sign in again.")
        response = transport.call_json(
            "POST",
            config.endpoint("CHANNELWRIGHT_TOKEN_URL"),
            form={
                "client_id": self.client_id,
                "client_secret": self.client_secret,
                "code": answer["code"],
                "code_verifier": self.verifier,
                "redirect_uri": self.redirect_uri,
                "grant_type": "authorization_code",
            },
        )
        return _store(response, self.scopes, "desktop", self.client_id)


def login_loopback(
    scope_set: str, open_browser: bool = True, port: int = 0, timeout: int = 300
) -> dict:
    answer: dict = {}
    holder: dict = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            query = parse_qs(urlparse(self.path).query)
            if "code" not in query and "error" not in query:
                self.send_response(404)
                self.end_headers()
                return
            answer.update({key: values[0] for key, values in query.items()})
            ok = "code" in query and query.get("state", [""])[0] == holder["request"].state
            page = _DONE_PAGE.format(
                title="Signed in" if ok else "Sign-in did not complete",
                detail="You can close this tab and return to Claude."
                if ok
                else "Return to Claude for details.",
            ).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(page)))
            self.end_headers()
            self.wfile.write(page)

        def log_message(self, *args):  # Keep the code out of any log.
            return

    server = LocalHTTPServer(("127.0.0.1", port), Handler)
    server.timeout = 0.5
    try:
        request = LoopbackRequest(scope_set, f"http://127.0.0.1:{server.server_port}")
    except AuthError:
        server.server_close()
        raise
    holder["request"] = request
    url_file = config.home() / _AUTH_URL_FILE
    config.write_private(url_file, request.url + "\n")
    print("Open this address in a browser on this machine to sign in:", file=sys.stderr)
    print(request.url, file=sys.stderr)
    sys.stderr.flush()
    if open_browser:
        with contextlib.suppress(Exception):  # A missing browser must not abort the flow.
            webbrowser.open(request.url)

    deadline = time.time() + timeout
    try:
        while not answer and time.time() < deadline:
            server.handle_request()
    finally:
        server.server_close()
        with contextlib.suppress(OSError):
            url_file.unlink()

    if not answer:
        raise AuthError(
            f"No answer from the browser within {timeout} seconds. Run `auth login` again "
            "and finish the Google consent screen while the command is waiting."
        )
    return request.finish(answer)


# --------------------------------------------------------------------------
# Device flow
# --------------------------------------------------------------------------


def device_start(scope_set: str) -> dict:
    if scope_set not in DEVICE_SCOPE_SETS:
        raise AuthError(
            "Device sign-in supports only the 'publish' and 'readonly' scope sets. "
            "Google does not allow comments, captions or analytics through this flow."
        )
    scopes = DEVICE_SCOPE_SETS[scope_set]
    client_id, _secret = load_client("device")
    response = transport.call_json(
        "POST",
        config.endpoint("CHANNELWRIGHT_DEVICE_URL"),
        form={"client_id": client_id, "scope": " ".join(scopes)},
    )
    pending = {
        "device_code": response["device_code"],
        "interval": int(response.get("interval", 5)),
        "expires_at": int(time.time()) + int(response.get("expires_in", 1800)),
        "scopes": scopes,
    }
    config.write_private(config.home() / _PENDING_DEVICE_FILE, json.dumps(pending) + "\n")
    return {
        "verification_url": response.get("verification_url") or response.get("verification_uri"),
        "user_code": response["user_code"],
        "expires_in_seconds": int(response.get("expires_in", 1800)),
        "next": "Ask the user to open the address and type the code, then run "
        "`auth login --device --finish`.",
    }


def device_finish(wait: int = 180) -> dict:
    path = config.home() / _PENDING_DEVICE_FILE
    if not path.is_file():
        raise AuthError("No device sign-in is in progress. Run `auth login --device` first.")
    pending = json.loads(path.read_text(encoding="utf-8"))
    client_id, client_secret = load_client("device")
    interval = max(1, int(pending.get("interval", 5)))
    deadline = min(time.time() + wait, pending.get("expires_at", time.time() + wait))
    while True:
        status, _headers, body = transport.raw(
            "POST",
            config.endpoint("CHANNELWRIGHT_TOKEN_URL"),
            headers={
                "Content-Type": "application/x-www-form-urlencoded",
                "Accept": "application/json",
            },
            data=urlencode(
                {
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "device_code": pending["device_code"],
                    "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                }
            ).encode("utf-8"),
        )
        if 200 <= status < 300:
            path.unlink()
            return _store(json.loads(body.decode("utf-8")), pending["scopes"], "device", client_id)
        error = transport.parse_error(status, body)
        if error.reason == "authorization_pending":
            pass
        elif error.reason == "slow_down":
            interval += 5
        elif error.reason in ("access_denied", "expired_token"):
            path.unlink()
            raise AuthError(
                f"Device sign-in ended: {error.reason}. Run `auth login --device` again."
            )
        else:
            raise error
        if time.time() + interval > deadline:
            raise AuthError(
                "Still waiting for the code to be entered. Run `auth login --device --finish` "
                "again once the user has approved the request."
            )
        transport.sleep(interval)


# --------------------------------------------------------------------------
# Status and sign-out
# --------------------------------------------------------------------------


def status() -> dict:
    token = load_token()
    info = {
        "signed_in": bool(token),
        "config_home": str(config.home()),
        "desktop_client_file": client_path("desktop").is_file()
        or bool(os.environ.get("CHANNELWRIGHT_CLIENT_FILE")),
        "device_client_file": client_path("device").is_file(),
    }
    if token:
        info.update(
            {
                "flow": token.get("client_kind", "desktop"),
                "scopes": [scope.replace(_SCOPE_BASE, "") for scope in token.get("scopes", [])],
                "can_renew": bool(token.get("refresh_token")),
                "access_token_expires_in_seconds": max(
                    0, int(token.get("expires_at", 0) - time.time())
                ),
            }
        )
    return info


def logout(revoke: bool = False) -> dict:
    token = load_token()
    revoked = False
    if token and revoke:
        secret = token.get("refresh_token") or token.get("access_token")
        try:
            status_code, _headers, _body = transport.raw(
                "POST",
                config.endpoint("CHANNELWRIGHT_REVOKE_URL"),
                headers={"Content-Type": "application/x-www-form-urlencoded"},
                data=urlencode({"token": secret}).encode("utf-8"),
            )
            revoked = 200 <= status_code < 300
        except transport.TransportError:
            revoked = False
    removed = False
    for name in (_TOKEN_FILE, _PENDING_DEVICE_FILE, _AUTH_URL_FILE):
        target = config.home() / name
        if target.is_file():
            target.unlink()
            removed = removed or name == _TOKEN_FILE
    return {"signed_out": True, "token_file_removed": removed, "revoked_at_google": revoked}
