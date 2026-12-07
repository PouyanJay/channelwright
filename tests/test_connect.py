import contextlib
import json
import os
import threading
import urllib.error
import urllib.request
from urllib.parse import parse_qs, urlparse

from support import CliTestCase

from channelwright import connect, voice


class SavedKeys(CliTestCase):
    def test_doctor_reports_keys_without_values(self):
        os.environ["ELEVENLABS_API_KEY"] = "good-eleven"
        code, output, _err = self.run_cli("doctor")
        self.assertEqual(code, 0)
        self.assertEqual(output["keys"]["elevenlabs"]["source"], "environment")
        self.assertFalse(output["keys"]["openai"]["set"])
        self.assertTrue(output["ready"]["ai_narration"])
        self.assertFalse(output["onboarded"])
        self.assertNotIn("good-eleven", json.dumps(output))

    def test_a_saved_key_is_used_and_private(self):
        from channelwright import keys

        keys.save("openai", "test-key")
        path = self.home / "keys.json"
        if os.name != "nt":
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
        prompt = self.tmp / "prompt.txt"
        prompt.write_text("anything")
        code, _output, err = self.run_cli(
            "image", "generate", "--prompt-file", prompt, "--out", self.tmp / "art"
        )
        self.assertEqual(code, 0, err)
        call = self.state.calls("POST", "/openai/v1/images/generations")[0]
        self.assertEqual(call[3]["Authorization"], "Bearer test-key")

    def test_connect_refuses_in_a_cloud_session(self):
        os.environ["CLAUDE_CODE_REMOTE"] = "true"
        code, _output, err = self.run_cli("connect", "--no-browser", "--timeout", "1")
        self.assertEqual(code, 2)
        self.assertIn("local session", err)

    def test_disconnect_removes_a_saved_key(self):
        from channelwright import keys

        keys.save("elevenlabs", "good-eleven")
        code, output, _err = self.run_cli("disconnect", "elevenlabs")
        self.assertEqual(code, 0)
        self.assertTrue(output["removed"])
        self.assertFalse(output["elevenlabs"]["set"])
        self.assertFalse((self.home / "keys.json").exists())

    def test_secrets_are_refused_as_settings(self):
        code, _output, err = self.run_cli("config", "set", "openai_key", "x")
        self.assertEqual(code, 2)
        self.assertIn("connect", err)


class Voice(CliTestCase):
    def test_list_voices(self):
        os.environ["ELEVENLABS_API_KEY"] = "good-eleven"
        code, output, err = self.run_cli("voice", "list")
        self.assertEqual(code, 0, err)
        self.assertEqual(output["voices"][0]["voice_id"], "voice-1")
        self.assertIn("american", output["voices"][0]["description"])

    def test_generate_uses_the_saved_voice_and_header(self):
        os.environ["ELEVENLABS_API_KEY"] = "good-eleven"
        self.run_cli("config", "set", "voice", "voice-1")
        script = self.tmp / "narration.txt"
        script.write_text("Hello there. This is the narration.")
        code, output, err = self.run_cli(
            "voice", "generate", "--text-file", script, "--out", self.tmp / "narration.mp3"
        )
        self.assertEqual(code, 0, err)
        self.assertEqual(output["requests"], 1)
        self.assertEqual(output["model"], voice.DEFAULT_MODEL)
        self.assertTrue((self.tmp / "narration.mp3").read_bytes().startswith(b"MP3:"))
        call = self.state.calls("POST", "/elevenlabs/v1/text-to-speech/voice-1")[0]
        self.assertEqual(call[3]["Xi-Api-Key"], "good-eleven")
        self.assertEqual(call[2]["output_format"], "mp3_44100_128")
        self.assertNotIn("good-eleven", json.dumps(output) + err)

    def test_long_scripts_are_split_with_context(self):
        os.environ["ELEVENLABS_API_KEY"] = "good-eleven"
        os.environ["CHANNELWRIGHT_VOICE_MODEL"] = "eleven_v3"  # 5,000 characters a request
        paragraph = "This sentence is part of a long narration script. " * 40
        script = self.tmp / "long.txt"
        script.write_text("\n\n".join([paragraph] * 5))
        code, output, err = self.run_cli(
            "voice", "generate", "--text-file", script, "--out", self.tmp / "long.mp3",
            "--voice", "voice-1",
        )  # fmt: skip
        self.assertEqual(code, 0, err)
        self.assertGreater(output["requests"], 1)
        bodies = [json.loads(call[4]) for call in self.state.calls("POST", "/elevenlabs/v1/")]
        self.assertTrue(all(len(body["text"]) <= 5000 for body in bodies))
        self.assertIn("next_text", bodies[0])
        self.assertIn("previous_text", bodies[-1])

    def test_no_voice_chosen_is_refused_before_any_call(self):
        os.environ["ELEVENLABS_API_KEY"] = "good-eleven"
        script = self.tmp / "n.txt"
        script.write_text("Hello.")
        code, _output, err = self.run_cli(
            "voice", "generate", "--text-file", script, "--out", self.tmp / "n.mp3"
        )
        self.assertEqual(code, 2)
        self.assertIn("voice list", err)
        self.assertEqual(self.state.calls("POST", "/elevenlabs/"), [])

    def test_missing_key(self):
        code, _output, err = self.run_cli("voice", "list")
        self.assertEqual(code, 5)
        self.assertIn("connect", err)

    def test_split_never_exceeds_the_limit(self):
        text = ("word " * 3000).strip()  # one giant sentence, no paragraph breaks
        pieces = voice.split_text(text, 1000)
        self.assertTrue(all(len(piece) <= 1000 for piece in pieces))
        self.assertEqual(" ".join(pieces).split(), text.split())


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class ConnectPage(CliTestCase):
    def setUp(self):
        super().setUp()
        self.board = connect.Dashboard()
        self.thread = threading.Thread(
            target=lambda: self.result.update(self.board.serve(timeout=30, open_browser=False))
        )
        self.result = {}
        self.thread.start()
        self.opener = urllib.request.build_opener(_NoRedirect)

    def tearDown(self):
        if self.thread.is_alive():
            self.board.done = True
            with contextlib.suppress(urllib.error.URLError):
                self.request("POST", "/done", {})
            self.thread.join(timeout=5)
        super().tearDown()

    def request(self, method, route, body=None, headers=None, raw_path=None):
        url = raw_path or (self.board.url.rstrip("/") + route)
        data = None
        merged = dict(headers or {})
        if body is not None:
            data = json.dumps(body).encode()
            merged.setdefault("Content-Type", "application/json")
        request = urllib.request.Request(url, data=data, method=method, headers=merged)
        try:
            with self.opener.open(request, timeout=10) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read()

    def test_page_needs_the_token(self):
        status, _h, _b = self.request("GET", "", raw_path=self.board.origin + "/status")
        self.assertEqual(status, 404)
        status, headers, body = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn(b"Connect channelwright", body)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertEqual(headers["Referrer-Policy"], "no-referrer")

    def test_foreign_host_is_refused(self):
        status, _h, _b = self.request("GET", "/status", headers={"Host": "evil.example"})
        self.assertEqual(status, 403)

    def test_changes_need_json_and_the_same_origin(self):
        url = self.board.url.rstrip("/") + "/key"
        form = urllib.request.Request(url, data=b"provider=openai&key=x", method="POST")
        try:
            status = self.opener.open(form, timeout=10).status
        except urllib.error.HTTPError as exc:
            status = exc.code
        self.assertEqual(status, 400)
        status, _h, _b = self.request(
            "POST", "/key", {"provider": "openai", "key": "x"}, {"Origin": "https://evil.example"}
        )
        self.assertEqual(status, 400)
        self.assertFalse((self.home / "keys.json").exists())

    def test_a_good_key_is_checked_saved_and_never_echoed(self):
        status, _h, body = self.request(
            "POST", "/key", {"provider": "openai", "key": "good-openai"}
        )
        self.assertEqual(status, 200)
        self.assertNotIn(b"good-openai", body)
        self.assertTrue(json.loads(body)["keys"]["openai"]["set"])
        self.assertIn("good-openai", (self.home / "keys.json").read_text())

    def test_a_bad_key_is_refused_and_not_saved(self):
        status, _h, body = self.request("POST", "/key", {"provider": "elevenlabs", "key": "nope"})
        self.assertEqual(status, 400)
        self.assertIn(b"did not accept", body)
        self.assertFalse((self.home / "keys.json").exists())

    def test_youtube_client_upload_then_google_sign_in(self):
        client = json.dumps({"installed": {"client_id": "cid", "client_secret": "csecret"}})
        status, _h, body = self.request("POST", "/youtube/client", {"text": client})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["youtube"]["client_file"])

        status, headers, _b = self.request("GET", "/youtube/start")
        self.assertEqual(status, 303)
        consent = urlparse(headers["Location"])
        query = {key: values[0] for key, values in parse_qs(consent.query).items()}
        self.assertEqual(query["redirect_uri"], self.board.origin + "/")
        self.assertEqual(query["code_challenge_method"], "S256")

        callback = f"{self.board.origin}/?code=good-code&state={query['state']}"
        status, headers, _b = self.request("GET", "", raw_path=callback)
        self.assertEqual(status, 303)
        self.assertTrue(headers["Location"].startswith(self.board.url))
        self.assertTrue((self.home / "token.json").is_file())

        self.request("POST", "/done", {})
        self.thread.join(timeout=5)
        self.assertEqual(self.result["finished"], "done")
        self.assertTrue(self.result["youtube"]["signed_in"])
        self.assertIn("YouTube signed in", self.result["changes"])

    def test_a_forged_callback_does_not_sign_in(self):
        self.write_client()
        self.request("GET", "/youtube/start")
        status, _h, body = self.request(
            "GET", "", raw_path=f"{self.board.origin}/?code=good-code&state=forged"
        )
        self.assertEqual(status, 400)
        self.assertIn(b"did not match", body)
        self.assertFalse((self.home / "token.json").exists())
