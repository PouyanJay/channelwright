"""Shared test support: a local stand-in for Google and OpenAI, and a CLI runner.

Nothing in the test suite touches the network beyond 127.0.0.1.
"""

from __future__ import annotations

import base64
import contextlib
import io
import json
import os
import re
import shutil
import socketserver
import sys
import tempfile
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

REPO = Path(__file__).resolve().parent.parent
PLUGIN = REPO / "plugins" / "channelwright"
SCRIPTS = PLUGIN / "skills" / "cli" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from channelwright import cli, transport  # noqa: E402

FULL_SCOPES = [
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]

# A valid 1x1 PNG.
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def video_item(video_id: str, title: str = "A video", privacy: str = "private") -> dict:
    return {
        "id": video_id,
        "snippet": {
            "title": title,
            "description": "Existing description",
            "categoryId": "28",
            "tags": ["one", "two"],
            "publishedAt": "2026-01-01T00:00:00Z",
            "thumbnails": {"high": {"url": f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg"}},
        },
        "contentDetails": {"duration": "PT1H2M3S"},
        "statistics": {"viewCount": "1200", "likeCount": "40", "commentCount": "7"},
        "status": {
            "privacyStatus": privacy,
            "uploadStatus": "processed",
            "selfDeclaredMadeForKids": False,
            "embeddable": True,
        },
    }


class FakeState:
    """Everything the fake server remembers, so tests can assert on it."""

    def __init__(self):
        self.requests = []  # (method, path, query, headers, body)
        self.upload_bytes = bytearray()
        self.upload_meta = None
        self.upload_total = None
        self.upload_fail_once = False  # accept half a chunk, then answer 503
        self.upload_location_override = None
        self.device_pending_polls = 2
        self.flaky_failures = 2
        self.thumbnail_status = 200
        self.quota_exhausted = False
        self.puts = []
        self.video_status = {}  # video id -> status fields saved by PUT
        self.privacy_lock = False  # YouTube's audit lock: keeps every video private
        self.privacy_refuse = False  # answer 403 to a visibility change

    def calls(self, method: str, path_prefix: str) -> list:
        return [
            entry
            for entry in self.requests
            if entry[0] == method and entry[1].startswith(path_prefix)
        ]


class Handler(BaseHTTPRequestHandler):
    state: FakeState = None  # set per server
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        return

    # ---- helpers ---------------------------------------------------------
    def _send(self, status: int, payload=None, headers=None):
        body = b"" if payload is None else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        for key, value in (headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _read(self) -> bytes:
        length = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(length) if length else b""

    def _handle(self, method: str):
        parsed = urlparse(self.path)
        query = {key: values[0] for key, values in parse_qs(parsed.query).items()}
        body = self._read()
        state = self.state
        state.requests.append((method, parsed.path, query, dict(self.headers), body))
        path = parsed.path

        # ---- OAuth -------------------------------------------------------
        if path == "/token":
            form = {key: values[0] for key, values in parse_qs(body.decode()).items()}
            grant = form.get("grant_type")
            if grant == "authorization_code":
                if form.get("code") != "good-code" or not form.get("code_verifier"):
                    return self._send(
                        400, {"error": "invalid_grant", "error_description": "Bad code"}
                    )
                return self._send(
                    200,
                    {
                        "access_token": "at-1",
                        "refresh_token": "rt-1",
                        "expires_in": 3600,
                        "scope": " ".join(FULL_SCOPES),
                    },
                )
            if grant == "refresh_token":
                if form.get("refresh_token") == "revoked":
                    return self._send(
                        400,
                        {
                            "error": "invalid_grant",
                            "error_description": "Token has been expired or revoked.",
                        },
                    )
                return self._send(200, {"access_token": "at-refreshed", "expires_in": 3600})
            if grant == "urn:ietf:params:oauth:grant-type:device_code":
                if state.device_pending_polls > 0:
                    state.device_pending_polls -= 1
                    return self._send(428, {"error": "authorization_pending"})
                return self._send(
                    200,
                    {
                        "access_token": "at-device",
                        "refresh_token": "rt-device",
                        "expires_in": 3600,
                        "scope": "https://www.googleapis.com/auth/youtube",
                    },
                )
            return self._send(400, {"error": "unsupported_grant_type"})
        if path == "/device/code":
            return self._send(
                200,
                {
                    "device_code": "dc-1",
                    "user_code": "ABCD-EFGH",
                    "verification_url": "https://www.google.com/device",
                    "expires_in": 1800,
                    "interval": 5,
                },
            )
        if path == "/revoke":
            return self._send(200, {})

        # ---- key checks and voice (their own auth headers) ----------------
        if path == "/openai/v1/models":
            if self.headers.get("Authorization") == "Bearer good-openai":
                return self._send(200, {"data": [{"id": "gpt-image-2.6-sunburst"}]})
            return self._send(401, {"error": {"message": "Incorrect API key provided"}})
        if path.startswith("/elevenlabs/"):
            if self.headers.get("xi-api-key") != "good-eleven":
                return self._send(401, {"detail": {"status": "invalid_api_key", "message": "Bad"}})
            if path == "/elevenlabs/v2/voices":
                return self._send(
                    200,
                    {
                        "voices": [
                            {
                                "voice_id": "voice-1",
                                "name": "Ava",
                                "category": "premade",
                                "labels": {"accent": "american", "age": "young"},
                                "preview_url": "https://example.test/ava.mp3",
                            }
                        ]
                    },
                )
            if path.startswith("/elevenlabs/v1/text-to-speech/"):
                request = json.loads(body.decode())
                audio = b"MP3:" + request["text"][:8].encode()
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Length", str(len(audio)))
                self.end_headers()
                self.wfile.write(audio)
                return None

        # ---- everything below needs a bearer token -----------------------
        if not (self.headers.get("Authorization") or "").startswith("Bearer "):
            return self._send(
                401,
                {
                    "error": {
                        "code": 401,
                        "message": "Missing token",
                        "errors": [{"reason": "authError"}],
                    }
                },
            )
        if state.quota_exhausted:
            return self._send(
                403,
                {
                    "error": {
                        "code": 403,
                        "message": "Quota exceeded",
                        "errors": [{"reason": "quotaExceeded"}],
                    }
                },
            )

        # ---- YouTube Data API --------------------------------------------
        if path == "/youtube/v3/channels":
            if query.get("id") == "flaky" and state.flaky_failures > 0:
                state.flaky_failures -= 1
                return self._send(503, {"error": {"code": 503, "message": "Backend error"}})
            if query.get("forHandle") == "@nobody":
                return self._send(200, {"items": []})
            mine = query.get("mine") == "true"
            return self._send(
                200,
                {
                    "items": [
                        {
                            "id": "UC-mine" if mine else "UC-other",
                            "snippet": {
                                "title": "My Channel" if mine else "Reference Channel",
                                "customUrl": "@mine" if mine else query.get("forHandle", "@other"),
                                "description": "About",
                            },
                            "statistics": {
                                "subscriberCount": "1500",
                                "viewCount": "90000",
                                "videoCount": "60",
                            },
                            "contentDetails": {"relatedPlaylists": {"uploads": "UU-uploads"}},
                            "brandingSettings": {"channel": {"keywords": "ai ml"}, "image": {}},
                            "status": {"madeForKids": False, "longUploadsStatus": "allowed"},
                        }
                    ]
                },
            )
        if path == "/youtube/v3/playlistItems" and method == "GET":
            wanted = int(query.get("maxResults", 50))
            if query.get("pageToken") == "page2":
                ids = [f"v{index}" for index in range(50, 50 + wanted)]
                return self._send(200, {"items": [{"contentDetails": {"videoId": i}} for i in ids]})
            ids = [f"v{index}" for index in range(0, wanted)]
            payload = {"items": [{"contentDetails": {"videoId": i}} for i in ids]}
            if wanted == 50:
                payload["nextPageToken"] = "page2"
            return self._send(200, payload)
        if path == "/youtube/v3/playlistItems" and method == "POST":
            return self._send(200, {"id": "pli-1"})
        if path == "/youtube/v3/playlists" and method == "GET":
            return self._send(
                200,
                {
                    "items": [
                        {
                            "id": "PL1",
                            "snippet": {"title": "Series"},
                            "status": {"privacyStatus": "public"},
                            "contentDetails": {"itemCount": 4},
                        }
                    ]
                },
            )
        if path == "/youtube/v3/playlists" and method == "POST":
            return self._send(200, {"id": "PL-new"})
        if path == "/youtube/v3/videos" and method == "GET":
            ids = [item for item in query.get("id", "").split(",") if item]
            items = [video_item(i, title=f"Video {i}") for i in ids]
            for item in items:
                item["status"].update(state.video_status.get(item["id"], {}))
            return self._send(200, {"items": items})
        if path == "/youtube/v3/videos" and method == "PUT":
            sent = json.loads(body.decode())
            state.puts.append(sent)
            status = sent.get("status") or {}
            showing = status.get("privacyStatus") != "private" or status.get("publishAt")
            if status and showing and state.privacy_refuse:
                refusal = {"code": 403, "message": "Forbidden", "errors": [{"reason": "forbidden"}]}
                return self._send(403, {"error": refusal})
            if status and not state.privacy_lock:
                state.video_status[sent["id"]] = {
                    key: status[key] for key in ("privacyStatus", "publishAt") if key in status
                }
            return self._send(200, {"id": sent["id"]})
        if path == "/youtube/v3/commentThreads":
            return self._send(
                200,
                {
                    "items": [
                        {
                            "id": "thread-1",
                            "snippet": {
                                "videoId": "v1",
                                "totalReplyCount": 0,
                                "topLevelComment": {
                                    "id": "comment-1",
                                    "snippet": {
                                        "authorDisplayName": "Viewer",
                                        "textDisplay": "How does this scale?",
                                        "likeCount": 3,
                                        "publishedAt": "2026-02-01T00:00:00Z",
                                    },
                                },
                            },
                        }
                    ]
                },
            )
        if path == "/youtube/v3/comments" and method == "POST":
            return self._send(200, {"id": "reply-1"})

        # ---- uploads -----------------------------------------------------
        if path == "/upload/youtube/v3/videos" and method == "POST":
            state.upload_meta = json.loads(body.decode())
            state.upload_total = int(self.headers.get("X-Upload-Content-Length"))
            location = state.upload_location_override or (
                f"http://127.0.0.1:{self.server.server_port}/upload/session/1"
            )
            return self._send(200, {}, {"Location": location})
        if path == "/upload/session/1" and method == "PUT":
            content_range = self.headers.get("Content-Range", "")
            probe = re.match(r"bytes \*/(\d+)$", content_range)
            if probe:
                return self._resume_answer()
            match = re.match(r"bytes (\d+)-(\d+)/(\d+)$", content_range)
            start, end, total = (int(part) for part in match.groups())
            assert start == len(state.upload_bytes), "client resumed at the wrong offset"
            if state.upload_fail_once:
                state.upload_fail_once = False
                state.upload_bytes.extend(body[: len(body) // 2])
                return self._send(503, {"error": {"code": 503, "message": "Backend error"}})
            state.upload_bytes.extend(body)
            if end + 1 == total:
                sent = state.upload_meta.get("status", {})
                status = {"privacyStatus": sent.get("privacyStatus", "private")}
                if sent.get("publishAt"):
                    status["publishAt"] = sent["publishAt"]
                if state.privacy_lock:
                    status = {"privacyStatus": "private"}
                return self._send(200, {"id": "vid-123", "status": status})
            return self._resume_answer()
        if path == "/upload/youtube/v3/thumbnails/set":
            if state.thumbnail_status != 200:
                return self._send(
                    state.thumbnail_status,
                    {
                        "error": {
                            "code": state.thumbnail_status,
                            "message": (
                                "The authenticated user doesn't have permissions "
                                "to upload and set custom video thumbnails."
                            ),
                            "errors": [{"reason": "forbidden"}],
                        }
                    },
                )
            return self._send(200, {"items": [{}]})
        if path == "/upload/youtube/v3/captions":
            return self._send(200, {"id": "cap-1"})

        # ---- analytics ---------------------------------------------------
        if path == "/analytics/v2/reports":
            if query.get("dimensions") == "video":
                return self._send(
                    200,
                    {
                        "columnHeaders": [{"name": "video"}, {"name": "views"}],
                        "rows": [["v1", 900], ["v2", 300]],
                    },
                )
            return self._send(
                200,
                {
                    "columnHeaders": [
                        {"name": name} for name in query.get("metrics", "").split(",")
                    ],
                    "rows": [
                        [index + 1 for index, _ in enumerate(query.get("metrics", "").split(","))]
                    ],
                },
            )

        # ---- OpenAI ------------------------------------------------------
        if path == "/openai/v1/images/generations":
            request = json.loads(body.decode())
            encoded = base64.b64encode(TINY_PNG).decode()
            return self._send(
                200,
                {
                    "data": [{"b64_json": encoded}] * request.get("n", 1),
                    "size": request.get("size"),
                    "usage": {"total_tokens": 10},
                },
            )

        return self._send(404, {"error": {"code": 404, "message": f"No route for {method} {path}"}})

    def _resume_answer(self):
        stored = len(self.state.upload_bytes)
        headers = {"Range": f"bytes=0-{stored - 1}"} if stored else {}
        self.send_response(308)
        self.send_header("Content-Length", "0")
        for key, value in headers.items():
            self.send_header(key, value)
        self.end_headers()

    def do_GET(self):
        self._handle("GET")

    def do_POST(self):
        self._handle("POST")

    def do_PUT(self):
        self._handle("PUT")


_ENV_KEYS = (
    "CHANNELWRIGHT_HOME",
    "CHANNELWRIGHT_YOUTUBE_API",
    "CHANNELWRIGHT_UPLOAD_API",
    "CHANNELWRIGHT_ANALYTICS_API",
    "CHANNELWRIGHT_TOKEN_URL",
    "CHANNELWRIGHT_DEVICE_URL",
    "CHANNELWRIGHT_AUTH_URL",
    "CHANNELWRIGHT_REVOKE_URL",
    "CHANNELWRIGHT_CLIENT_FILE",
    "CHANNELWRIGHT_IMAGE_MODEL",
    "OPENAI_BASE_URL",
    "OPENAI_API_KEY",
    "ELEVENLABS_BASE_URL",
    "ELEVENLABS_API_KEY",
    "CHANNELWRIGHT_VOICE_MODEL",
    "NO_PROXY",
    "CLAUDE_CODE_REMOTE",
    "no_proxy",
    "XDG_CONFIG_HOME",
)


class _Server(ThreadingHTTPServer):
    """Skips the reverse DNS lookup that can stall HTTPServer for half a minute."""

    def server_bind(self):
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


class CliTestCase(unittest.TestCase):
    """Starts the fake server, points the CLI at it, and isolates the config home."""

    def setUp(self):
        self.state = FakeState()
        handler = type("BoundHandler", (Handler,), {"state": self.state})
        self.server = _Server(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(
            target=lambda: self.server.serve_forever(poll_interval=0.02), daemon=True
        )
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        self.tmp = Path(tempfile.mkdtemp(prefix="cw-test-"))
        self.home = self.tmp / "home"

        self._saved_env = {key: os.environ.get(key) for key in _ENV_KEYS}
        os.environ.update(
            {
                "CHANNELWRIGHT_HOME": str(self.home),
                "CHANNELWRIGHT_YOUTUBE_API": self.base + "/youtube/v3",
                "CHANNELWRIGHT_UPLOAD_API": self.base + "/upload/youtube/v3",
                "CHANNELWRIGHT_ANALYTICS_API": self.base + "/analytics/v2",
                "CHANNELWRIGHT_TOKEN_URL": self.base + "/token",
                "CHANNELWRIGHT_DEVICE_URL": self.base + "/device/code",
                "CHANNELWRIGHT_AUTH_URL": self.base + "/auth",
                "CHANNELWRIGHT_REVOKE_URL": self.base + "/revoke",
                "OPENAI_BASE_URL": self.base + "/openai/v1",
                "ELEVENLABS_BASE_URL": self.base + "/elevenlabs",
                "NO_PROXY": "127.0.0.1,localhost",
                "no_proxy": "127.0.0.1,localhost",
            }
        )
        for key in (
            "OPENAI_API_KEY",
            "ELEVENLABS_API_KEY",
            "CHANNELWRIGHT_CLIENT_FILE",
            "CHANNELWRIGHT_IMAGE_MODEL",
            "CHANNELWRIGHT_VOICE_MODEL",
            "CLAUDE_CODE_REMOTE",
        ):
            os.environ.pop(key, None)

        self._saved_sleep = transport.sleep
        transport.sleep = lambda seconds: None

    def tearDown(self):
        transport.sleep = self._saved_sleep
        self.server.shutdown()
        self.server.server_close()
        for key, value in self._saved_env.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(self.tmp, ignore_errors=True)

    # ---- fixtures --------------------------------------------------------
    def write_client(self, kind: str = "desktop") -> Path:
        self.home.mkdir(parents=True, exist_ok=True)
        name = "client_secret_device.json" if kind == "device" else "client_secret.json"
        path = self.home / name
        path.write_text(json.dumps({"installed": {"client_id": "cid", "client_secret": "csecret"}}))
        return path

    def sign_in(self, scopes=None, expires_in: int = 3600, refresh_token: str = "rt-1"):
        self.write_client()
        token = {
            "access_token": "at-1",
            "refresh_token": refresh_token,
            "expires_at": int(time.time()) + expires_in,
            "scopes": scopes or FULL_SCOPES,
            "client_kind": "desktop",
            "client_id": "cid",
        }
        (self.home / "token.json").write_text(json.dumps(token))

    def write_json(self, name: str, data: dict) -> Path:
        path = self.tmp / name
        path.write_text(json.dumps(data))
        return path

    def meta(self, **overrides) -> Path:
        data = {
            "title": "How retrieval really works",
            "description": "Line one.\n\n00:00 Intro",
            "tags": ["rag", "retrieval"],
            "categoryId": "28",
            "privacyStatus": "private",
            "madeForKids": False,
            "containsSyntheticMedia": True,
        }
        data.update(overrides)
        data = {key: value for key, value in data.items() if value is not None}
        return self.write_json("meta.json", data)

    # ---- runner ----------------------------------------------------------
    def run_cli(self, *argv):
        """Run the CLI in-process. Returns (exit_code, parsed_stdout_or_None, stderr_text)."""
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = cli.main([str(item) for item in argv])
            except SystemExit as exc:  # argparse usage errors
                code = exc.code
        text = out.getvalue().strip()
        try:
            parsed = json.loads(text) if text else None
        except ValueError:
            parsed = text
        return code, parsed, err.getvalue()
