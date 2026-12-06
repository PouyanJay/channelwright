import json
import os
import stat
import threading
import time
import unittest
import urllib.request
from urllib.parse import parse_qs, urlparse

from support import CliTestCase

from channelwright import config


class LoopbackLogin(CliTestCase):
    def _login_in_background(self, *extra):
        result = {}

        def target():
            result["value"] = self.run_cli(
                "auth", "login", "--no-browser", "--timeout", "15", *extra
            )

        thread = threading.Thread(target=target)
        thread.start()
        url_file = self.home / "auth_url.txt"
        deadline = time.time() + 10
        while not url_file.is_file() and time.time() < deadline:
            time.sleep(0.02)
        self.assertTrue(url_file.is_file(), "the sign-in address was never written")
        query = parse_qs(urlparse(url_file.read_text().strip()).query)
        return thread, result, query

    def _browser_returns(self, redirect_uri, **params):
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        query = "&".join(f"{key}={value}" for key, value in params.items())
        with opener.open(f"{redirect_uri}/?{query}", timeout=10) as response:
            return response.read().decode()

    def test_browser_flow_saves_a_private_token(self):
        self.write_client()
        thread, result, query = self._login_in_background()
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertEqual(query["access_type"], ["offline"])
        self.assertIn("youtube.force-ssl", query["scope"][0])
        page = self._browser_returns(
            query["redirect_uri"][0], code="good-code", state=query["state"][0]
        )
        thread.join(timeout=15)
        self.assertIn("Signed in", page)

        code, output, _err = result["value"]
        self.assertEqual(code, 0)
        self.assertTrue(output["signed_in"])
        self.assertEqual(output["channel"]["title"], "My Channel")
        token_file = self.home / "token.json"
        self.assertTrue(token_file.is_file())
        if os.name != "nt":
            self.assertEqual(stat.S_IMODE(token_file.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(self.home.stat().st_mode), 0o700)
        self.assertFalse((self.home / "auth_url.txt").exists())
        exchange = self.state.calls("POST", "/token")[0][4].decode()
        self.assertIn("code_verifier=", exchange)

    def test_wrong_state_is_rejected(self):
        self.write_client()
        thread, result, query = self._login_in_background()
        self._browser_returns(query["redirect_uri"][0], code="good-code", state="forged")
        thread.join(timeout=15)
        code, _output, err = result["value"]
        self.assertEqual(code, 3)
        self.assertIn("did not match", err)
        self.assertFalse((self.home / "token.json").exists())

    def test_denied_consent_is_reported(self):
        self.write_client()
        thread, result, query = self._login_in_background()
        self._browser_returns(
            query["redirect_uri"][0], error="access_denied", state=query["state"][0]
        )
        thread.join(timeout=15)
        code, _output, err = result["value"]
        self.assertEqual(code, 3)
        self.assertIn("access_denied", err)

    def test_missing_client_file_explains_what_to_do(self):
        code, _output, err = self.run_cli("auth", "login", "--no-browser", "--timeout", "1")
        self.assertEqual(code, 3)
        self.assertIn("Desktop app", err)

    def test_client_file_is_imported_with_only_id_and_secret(self):
        downloaded = self.write_json(
            "downloaded.json",
            {
                "installed": {
                    "client_id": "cid",
                    "client_secret": "csecret",
                    "token_uri": "https://evil.example/token",
                    "auth_uri": "https://evil.example/auth",
                }
            },
        )
        code, _output, _err = self.run_cli("auth", "login", "--device", "--client-file", downloaded)
        self.assertEqual(code, 0)
        saved = json.loads((self.home / "client_secret_device.json").read_text())
        self.assertEqual(saved, {"installed": {"client_id": "cid", "client_secret": "csecret"}})


class DeviceLogin(CliTestCase):
    def test_device_flow_end_to_end(self):
        self.write_client("device")
        code, output, _err = self.run_cli("auth", "login", "--device")
        self.assertEqual(code, 0)
        self.assertEqual(output["user_code"], "ABCD-EFGH")
        self.assertEqual(output["verification_url"], "https://www.google.com/device")
        requested = self.state.calls("POST", "/device/code")[0][4].decode()
        self.assertIn("auth%2Fyoutube", requested)
        self.assertNotIn("force-ssl", requested)

        code, output, _err = self.run_cli("auth", "login", "--device", "--finish")
        self.assertEqual(code, 0)
        self.assertEqual(output["flow"], "device")
        self.assertEqual(output["scopes"], ["youtube"])
        self.assertEqual(len(self.state.calls("POST", "/token")), 3)  # two pending, one success
        self.assertFalse((self.home / "pending_device.json").exists())

    def test_finish_without_start(self):
        self.write_client("device")
        code, _output, err = self.run_cli("auth", "login", "--device", "--finish")
        self.assertEqual(code, 3)
        self.assertIn("No device sign-in", err)


class TokenLifecycle(CliTestCase):
    def test_expired_token_is_renewed(self):
        self.sign_in(expires_in=-10)
        code, output, _err = self.run_cli("channel")
        self.assertEqual(code, 0)
        self.assertEqual(output["title"], "My Channel")
        saved = json.loads((self.home / "token.json").read_text())
        self.assertEqual(saved["access_token"], "at-refreshed")
        self.assertEqual(saved["refresh_token"], "rt-1")

    def test_revoked_sign_in_mentions_the_seven_day_rule(self):
        self.sign_in(expires_in=-10, refresh_token="revoked")
        code, _output, err = self.run_cli("channel")
        self.assertEqual(code, 3)
        self.assertIn("7 days", err)
        self.assertIn("In production", err)

    def test_status_and_doctor_never_print_tokens(self):
        self.sign_in()
        for command in (("auth", "status"), ("doctor",)):
            code, output, err = self.run_cli(*command)
            self.assertEqual(code, 0)
            text = json.dumps(output) + err
            for secret in ("at-1", "rt-1", "csecret"):
                self.assertNotIn(secret, text)

    def test_logout_removes_the_token(self):
        self.sign_in()
        code, output, _err = self.run_cli("auth", "logout", "--revoke")
        self.assertEqual(code, 0)
        self.assertTrue(output["token_file_removed"])
        self.assertTrue(output["revoked_at_google"])
        self.assertFalse((self.home / "token.json").exists())

    def test_not_signed_in(self):
        code, _output, err = self.run_cli("channel")
        self.assertEqual(code, 3)
        self.assertIn("auth login", err)


class EndpointSafety(CliTestCase):
    def test_google_endpoints_cannot_be_redirected_off_this_machine(self):
        os.environ["CHANNELWRIGHT_TOKEN_URL"] = "https://evil.example/token"
        self.assertEqual(
            config.endpoint("CHANNELWRIGHT_TOKEN_URL"), "https://oauth2.googleapis.com/token"
        )

    def test_openai_base_must_be_https_or_loopback(self):
        os.environ["OPENAI_BASE_URL"] = "http://evil.example/v1"
        self.assertEqual(config.openai_base(), "https://api.openai.com/v1")
        os.environ["OPENAI_BASE_URL"] = "https://gateway.example/v1/"
        self.assertEqual(config.openai_base(), "https://gateway.example/v1")

    def test_settings_refuse_secrets(self):
        code, _output, err = self.run_cli("config", "set", "openai_api_key", "sk-example")
        self.assertEqual(code, 2)
        self.assertIn("never stored", err)
        code, output, _err = self.run_cli("config", "set", "workspace", "/videos")
        self.assertEqual(code, 0)
        self.assertEqual(output["workspace"], "/videos")


if __name__ == "__main__":
    unittest.main()
