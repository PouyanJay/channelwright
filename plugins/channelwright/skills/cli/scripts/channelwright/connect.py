"""The connect page: one local web page that connects every service channelwright uses.

`cw connect` serves it on 127.0.0.1 and opens it in the browser. From there
the channel owner signs in to YouTube with their own Google OAuth client and
adds the image and voice keys. Secrets travel only between the browser and
this process on the same machine: they never pass through a chat, and the
page never shows a saved key again.

Protections, because any web page in the browser can try to reach a local
port:

* the page lives under a random path, and every request must use it
* the Host header must name this server (stops DNS rebinding)
* changes need a JSON body and a matching Origin (stops cross-site forms)
* responses are never cached, never framed, and send no Referer
"""

from __future__ import annotations

import contextlib
import json
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import keys, oauth, transport, youtube

MAX_BODY = 256 * 1024
_PAGE_FILE = Path(__file__).with_name("connect.html")

GOOGLE_STEPS = [
    ("Create a Google Cloud project", "https://console.cloud.google.com/projectcreate"),
    (
        "Enable YouTube Data API v3",
        "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
    ),
    (
        "Enable YouTube Analytics API",
        "https://console.cloud.google.com/apis/library/youtubeanalytics.googleapis.com",
    ),
    (
        "Set up the consent screen (Get started, Audience: External)",
        "https://console.cloud.google.com/auth/overview",
    ),
    (
        "Publish the app so sign-ins do not expire weekly",
        "https://console.cloud.google.com/auth/audience",
    ),
    (
        "Create an OAuth client of type Desktop app, then Download JSON",
        "https://console.cloud.google.com/auth/clients/create",
    ),
]


class Dashboard:
    """The connect page's state and server. `serve` blocks until Done or timeout."""

    def __init__(self, scope_set: str = "full", port: int = 0):
        self.scope_set = scope_set
        self.token = secrets.token_urlsafe(18)
        self.done = False
        self.pending: oauth.LoopbackRequest | None = None
        self.channel: dict | None = None
        self.channel_error: str | None = None
        self.changes: list[str] = []
        handler = type("BoundHandler", (_Handler,), {"dashboard": self})
        self.server = oauth.LocalHTTPServer(("127.0.0.1", port), handler)
        self.server.timeout = 0.5
        self.port = self.server.server_port
        self.origin = f"http://127.0.0.1:{self.port}"
        self.url = f"{self.origin}/{self.token}/"

    # ---- state ------------------------------------------------------------
    def _load_channel(self) -> None:
        self.channel, self.channel_error = None, None
        if not oauth.load_token():
            return
        try:
            found = youtube.get_channel()
            self.channel = {key: found.get(key) for key in ("title", "handle", "id")}
        except (oauth.AuthError, transport.ApiError, transport.TransportError) as exc:
            self.channel_error = str(exc)

    def status(self) -> dict:
        auth = oauth.status()
        return {
            "youtube": {
                "client_file": auth["desktop_client_file"],
                "signed_in": auth["signed_in"],
                "scopes": auth.get("scopes", []),
                "channel": self.channel,
                "error": self.channel_error,
            },
            "keys": keys.status(),
        }

    def summary(self, finished: str) -> dict:
        result = self.status()
        result.update({"finished": finished, "changes": self.changes})
        return result

    # ---- actions ----------------------------------------------------------
    def save_key(self, provider: str, key: str) -> dict:
        check = keys.verify(provider, key.strip())
        keys.save(provider, key)
        self.changes.append(f"{provider} key saved")
        return check

    def remove_key(self, provider: str) -> None:
        if keys.remove(provider):
            self.changes.append(f"{provider} key removed")

    def save_client(self, text: str) -> None:
        oauth.import_client_text(text, "desktop")
        self.changes.append("Google OAuth client saved")

    def start_sign_in(self) -> str:
        self.pending = oauth.LoopbackRequest(self.scope_set, self.origin + "/")
        return self.pending.url

    def finish_sign_in(self, answer: dict) -> None:
        if not self.pending:
            raise oauth.AuthError("No sign-in is in progress. Start it from the connect page.")
        request, self.pending = self.pending, None
        request.finish(answer)
        self._load_channel()
        self.changes.append("YouTube signed in")

    def sign_out(self) -> None:
        oauth.logout(revoke=True)
        self.channel, self.channel_error = None, None
        self.changes.append("YouTube signed out")

    # ---- serving ----------------------------------------------------------
    def serve(self, timeout: int = 1800, open_browser: bool = True) -> dict:
        self._load_channel()
        if open_browser:
            with contextlib.suppress(Exception):  # A missing browser must not abort.
                webbrowser.open(self.url)
        deadline = time.time() + timeout
        try:
            while not self.done and time.time() < deadline:
                self.server.handle_request()
        finally:
            self.server.server_close()
        return self.summary("done" if self.done else "timeout")


class _Handler(BaseHTTPRequestHandler):
    dashboard: Dashboard = None  # set per server

    def log_message(self, *args):  # Never log paths: they carry the page token.
        return

    # ---- responses --------------------------------------------------------
    def _headers(self, status: int, content_type: str, length: int, extra: dict | None = None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; "
            "connect-src 'self'; img-src 'self' data:; form-action 'none'; "
            "frame-ancestors 'none'",
        )
        for key, value in (extra or {}).items():
            self.send_header(key, value)
        self.end_headers()

    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self._headers(status, "application/json", len(body))
        self.wfile.write(body)

    def _html(self, status: int, page: str) -> None:
        body = page.encode("utf-8")
        self._headers(status, "text/html; charset=utf-8", len(body))
        self.wfile.write(body)

    def _redirect(self, location: str) -> None:
        self._headers(303, "text/plain", 0, {"Location": location})

    def _refuse(self, status: int = 404) -> None:
        self._json(status, {"error": "not found" if status == 404 else "refused"})

    # ---- checks -----------------------------------------------------------
    def _host_ok(self) -> bool:
        host = self.headers.get("Host", "")
        port = self.dashboard.port
        return host in (f"127.0.0.1:{port}", f"localhost:{port}")

    def _route(self) -> str | None:
        """The path after the page token, or None when the token is missing or wrong."""
        path = urlparse(self.path).path
        prefix, _, rest = path.lstrip("/").partition("/")
        if not secrets.compare_digest(prefix, self.dashboard.token):
            return None
        return "/" + rest

    def _read_body(self) -> bytes | None:
        """Read the whole request body, or None when its length is missing or too large.

        The body is read even when the request will be refused: closing a socket that still
        holds unread data makes Windows reset the connection, and the reply is lost.
        """
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = -1
        if length <= 0 or length > MAX_BODY:
            self.close_connection = True
            return None
        return self.rfile.read(length)

    def _body(self) -> dict | None:
        raw = self._read_body()
        if raw is None:
            return None
        if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/json":
            return None
        origin = self.headers.get("Origin")
        if origin and origin not in (
            self.dashboard.origin,
            f"http://localhost:{self.dashboard.port}",
        ):
            return None
        try:
            data = json.loads(raw.decode("utf-8"))
        except ValueError:
            return None
        return data if isinstance(data, dict) else None

    # ---- GET --------------------------------------------------------------
    def do_GET(self):
        if not self._host_ok():
            return self._refuse(403)
        board = self.dashboard
        parsed = urlparse(self.path)
        if parsed.path == "/":
            return self._oauth_callback(parse_qs(parsed.query))
        route = self._route()
        if route is None:
            return self._refuse()
        if route == "/":
            return self._html(200, _page(board))
        if route == "/status":
            return self._json(200, board.status())
        if route == "/youtube/start":
            try:
                return self._redirect(board.start_sign_in())
            except oauth.AuthError as exc:
                return self._html(400, _message("Sign-in could not start", str(exc), board))
        return self._refuse()

    def _oauth_callback(self, query: dict) -> None:
        board = self.dashboard
        answer = {key: values[0] for key, values in query.items()}
        if "code" not in answer and "error" not in answer:
            return self._refuse()
        try:
            board.finish_sign_in(answer)
        except (oauth.AuthError, transport.ApiError, transport.TransportError) as exc:
            return self._html(400, _message("Sign-in did not complete", str(exc), board))
        return self._redirect(board.url + "#youtube")

    # ---- POST -------------------------------------------------------------
    def do_POST(self):
        if not self._host_ok():
            self._read_body()
            return self._refuse(403)
        route = self._route()
        if route is None:
            self._read_body()
            return self._refuse()
        data = self._body()
        if data is None:
            return self._refuse(400)
        board = self.dashboard
        try:
            if route == "/key":
                note = board.save_key(str(data.get("provider")), str(data.get("key") or ""))
                return self._json(200, {"ok": True, "note": note.get("note"), **board.status()})
            if route == "/key/remove":
                board.remove_key(str(data.get("provider")))
            elif route == "/youtube/client":
                board.save_client(str(data.get("text") or ""))
            elif route == "/youtube/signout":
                board.sign_out()
            elif route == "/done":
                board.done = True
            else:
                return self._refuse()
        except (ValueError, keys.KeyRejected, oauth.AuthError) as exc:
            return self._json(400, {"ok": False, "error": str(exc)})
        except (transport.ApiError, transport.TransportError) as exc:
            return self._json(502, {"ok": False, "error": str(exc)})
        return self._json(200, {"ok": True, **board.status()})


# --------------------------------------------------------------------------
# The page
# --------------------------------------------------------------------------


def _escape(text: str) -> str:
    return (
        str(text)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _message(title: str, detail: str, board: Dashboard) -> str:
    return (
        "<!doctype html><meta charset='utf-8'><title>channelwright</title>"
        "<body style='font-family:system-ui;margin:4rem auto;max-width:34rem;padding:0 1rem'>"
        f"<h1>{_escape(title)}</h1><p>{_escape(detail)}</p>"
        f"<p><a href='{_escape(board.url)}'>Back to the connect page</a></p></body>"
    )


def _page(board: Dashboard) -> str:
    steps = "".join(
        f"<li><span>{_escape(label)}</span>"
        f'<a class="btn ghost" href="{_escape(url)}" target="_blank" '
        f'rel="noopener noreferrer">Open</a></li>'
        for label, url in GOOGLE_STEPS
    )
    providers = {
        name: {"label": info["label"], "purpose": info["purpose"], "url": info["get_key_url"]}
        for name, info in keys.PROVIDERS.items()
    }
    return (
        _PAGE_FILE.read_text(encoding="utf-8")
        .replace("__BASE__", _escape(board.url.rstrip("/")))
        .replace("__STEPS__", steps)
        .replace("__PROVIDERS__", json.dumps(providers).replace("<", "\\u003c"))
    )
