import io
import json
import os
import shutil
import subprocess
import sys
import unittest

from support import SCRIPTS, TINY_PNG, CliTestCase

from channelwright import keys, server

META = {
    "title": "How retrieval really works",
    "description": "Line one.",
    "privacyStatus": "private",
    "madeForKids": False,
    "containsSyntheticMedia": True,
}


class McpTestCase(CliTestCase):
    """Drives the server in-process: queued client lines in, server lines out."""

    def exchange(self, *messages, capabilities=None, version="2025-06-18"):
        lines = [
            {
                "jsonrpc": "2.0",
                "id": "init",
                "method": "initialize",
                "params": {
                    "protocolVersion": version,
                    "capabilities": capabilities or {},
                    "clientInfo": {"name": "test", "version": "1"},
                },
            },
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            *messages,
        ]
        reader = io.BytesIO("".join(json.dumps(line) + "\n" for line in lines).encode())
        writer = io.BytesIO()
        server.Server(reader, writer).run()
        return [json.loads(line) for line in writer.getvalue().decode().splitlines()]

    def call(self, name, arguments=None, *, then=(), capabilities=None, progress=None):
        params = {"name": name, "arguments": arguments or {}}
        if progress:
            params["_meta"] = {"progressToken": progress}
        out = self.exchange(
            {"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": params},
            *then,
            capabilities=capabilities,
        )
        result = next(message for message in out if message.get("id") == 1)
        return result.get("result") or result, out


class Protocol(McpTestCase):
    def test_initialize_negotiates_and_explains(self):
        out = self.exchange()
        init = out[0]["result"]
        self.assertEqual(init["protocolVersion"], "2025-06-18")
        self.assertEqual(init["serverInfo"]["name"], "channelwright")
        self.assertIn("connect_services", init["instructions"])
        newer = self.exchange(version="2099-01-01")[0]["result"]
        self.assertEqual(newer["protocolVersion"], server.PROTOCOL_VERSIONS[0])

    def test_only_protocol_messages_reach_stdout(self):
        out = self.exchange({"jsonrpc": "2.0", "id": 9, "method": "ping"})
        self.assertTrue(all(message["jsonrpc"] == "2.0" for message in out))
        self.assertEqual(out[-1], {"jsonrpc": "2.0", "id": 9, "result": {}})

    def test_tools_are_described_for_native_use(self):
        out = self.exchange({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
        tools = {tool["name"]: tool for tool in out[-1]["result"]["tools"]}
        self.assertEqual(set(tools), set(server.TOOLS_BY_NAME))
        for name, tool in tools.items():
            with self.subTest(tool=name):
                self.assertEqual(tool["inputSchema"]["type"], "object")
                self.assertFalse(tool["inputSchema"]["additionalProperties"])
                self.assertTrue(tool["title"] and len(tool["description"]) > 30)
                for required in tool["inputSchema"]["required"]:
                    self.assertIn(required, tool["inputSchema"]["properties"])
        self.assertTrue(tools["status"]["annotations"]["readOnlyHint"])
        self.assertTrue(tools["analytics_report"]["annotations"]["readOnlyHint"])
        self.assertFalse(tools["upload_video"]["annotations"]["readOnlyHint"])
        self.assertTrue(tools["disconnect"]["annotations"]["destructiveHint"])

    def test_unknown_method_and_tool(self):
        out = self.exchange(
            {"jsonrpc": "2.0", "id": 3, "method": "resources/list"},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "nope"}},
        )
        self.assertEqual(out[-2]["error"]["code"], -32601)
        self.assertEqual(out[-1]["error"]["code"], -32602)

    def test_missing_and_unknown_arguments_are_tool_errors(self):
        result, _out = self.call("set_thumbnail", {"video_id": "v1"})
        self.assertTrue(result["isError"])
        self.assertIn("file", result["content"][0]["text"])
        result, _out = self.call("status", {"verbose": True})
        self.assertTrue(result["isError"])


class Tools(McpTestCase):
    def test_status_is_structured_and_never_shows_keys(self):
        os.environ["CHANNELWRIGHT_OPENAI_API_KEY"] = "plugin-key"
        try:
            result, _out = self.call("status")
        finally:
            os.environ.pop("CHANNELWRIGHT_OPENAI_API_KEY")
        data = result["structuredContent"]
        self.assertFalse(data["onboarded"])
        self.assertEqual(data["keys"]["openai"]["source"], "plugin settings")
        self.assertEqual(data["approvals"], "owner_approved flag")
        self.assertNotIn("plugin-key", json.dumps(result))

    def test_a_local_session_is_not_flagged(self):
        result, _out = self.call("status")
        self.assertFalse(result["structuredContent"]["cloud_session"])
        self.assertNotIn("warning", result["structuredContent"])

    def test_a_cloud_session_is_named_before_setup_starts(self):
        os.environ["CLAUDE_CODE_REMOTE"] = "true"
        result, _out = self.call("status")
        data = result["structuredContent"]
        self.assertTrue(data["cloud_session"])
        self.assertIn("local session", data["warning"])

        result, _out = self.call("connect_services", {"wait_seconds": 1})
        self.assertTrue(result["isError"])
        self.assertIn("cloud session", result["content"][0]["text"])

    def test_plugin_settings_win_over_the_environment(self):
        os.environ["OPENAI_API_KEY"] = "env-key"
        os.environ["CHANNELWRIGHT_OPENAI_API_KEY"] = ""  # an empty install-time field
        try:
            self.assertEqual(keys.get("openai"), "env-key")
            os.environ["CHANNELWRIGHT_OPENAI_API_KEY"] = "plugin-key"
            self.assertEqual(keys.get("openai"), "plugin-key")
        finally:
            os.environ.pop("CHANNELWRIGHT_OPENAI_API_KEY")

    def test_settings_read_and_write(self):
        result, _out = self.call("settings", {"key": "voice", "value": "voice-1"})
        self.assertEqual(result["structuredContent"]["voice"], "voice-1")
        result, _out = self.call("settings", {"key": "openai_key", "value": "x"})
        self.assertTrue(result["isError"])

    def test_show_image_returns_it_inline(self):
        image = self.tmp / "thumb.png"
        image.write_bytes(TINY_PNG)
        result, _out = self.call("show_image", {"file": str(image)})
        kinds = [block["type"] for block in result["content"]]
        self.assertEqual(kinds, ["text", "image"])
        self.assertEqual(result["content"][1]["mimeType"], "image/png")

    def test_narration_from_inline_text(self):
        os.environ["ELEVENLABS_API_KEY"] = "good-eleven"
        result, _out = self.call(
            "generate_narration",
            {"text": "Hello there.", "out": str(self.tmp / "n.mp3"), "voice_id": "voice-1"},
        )
        self.assertFalse(result["isError"], result)
        self.assertTrue((self.tmp / "n.mp3").is_file())

    def test_missing_service_explains_the_fix(self):
        result, _out = self.call("list_voices")
        self.assertTrue(result["isError"])
        self.assertIn("connect", result["content"][0]["text"])


class Approvals(McpTestCase):
    def setUp(self):
        super().setUp()
        self.sign_in()
        self.video = self.tmp / "video.mp4"
        self.video.write_bytes(os.urandom(4096))

    def upload(self, meta=None, **extra):
        return {"file": str(self.video), "metadata": {**META, **(meta or {})}, **extra}

    def uploads(self):
        return self.state.calls("POST", "/upload/")

    def test_private_upload_reports_progress(self):
        result, out = self.call("upload_video", self.upload(), progress="p1")
        self.assertFalse(result["isError"], result)
        self.assertTrue(result["structuredContent"]["videoId"])
        progress = [m for m in out if m.get("method") == "notifications/progress"]
        self.assertTrue(progress)
        self.assertEqual(progress[-1]["params"]["progressToken"], "p1")

    def test_public_without_prompts_needs_the_owner_flag(self):
        result, _out = self.call("upload_video", self.upload({"privacyStatus": "public"}))
        self.assertTrue(result["isError"])
        self.assertIn("owner_approved", result["content"][0]["text"])
        self.assertEqual(self.uploads(), [])
        result, _out = self.call(
            "upload_video", self.upload({"privacyStatus": "public"}, owner_approved=True)
        )
        self.assertFalse(result["isError"], result)

    def test_the_owner_is_asked_directly_when_the_client_can(self):
        answer = {
            "jsonrpc": "2.0",
            "id": "cw-1",
            "result": {"action": "accept", "content": {"approve": True}},
        }
        result, out = self.call(
            "upload_video",
            self.upload({"privacyStatus": "public"}),
            then=[answer],
            capabilities={"elicitation": {"form": {}}},
        )
        asked = next(m for m in out if m.get("method") == "elicitation/create")
        self.assertIn("How retrieval really works", asked["params"]["message"])
        self.assertEqual(asked["params"]["mode"], "form")
        self.assertFalse(result["isError"], result)
        self.assertTrue(self.uploads())

    def test_the_model_cannot_approve_when_the_owner_can_be_asked(self):
        decline = {"jsonrpc": "2.0", "id": "cw-1", "result": {"action": "decline"}}
        result, _out = self.call(
            "upload_video",
            self.upload({"privacyStatus": "public"}, owner_approved=True),
            then=[decline],
            capabilities={"elicitation": {}},
        )
        self.assertTrue(result["isError"])
        self.assertIn("did not approve", result["content"][0]["text"])
        self.assertEqual(self.uploads(), [])

    def test_a_release_youtube_holds_back_is_reported_not_assumed(self):
        self.state.privacy_lock = True
        result, _out = self.call(
            "update_video",
            {"video_id": "v1", "changes": {"privacyStatus": "public"}, "owner_approved": True},
        )
        self.assertFalse(result["isError"], result)
        held = result["structuredContent"]
        self.assertEqual(held["privacyHeld"], {"requested": "public", "kept": "private"})
        self.assertIn("Do not retry", held["hint"])

    def test_a_refused_release_names_the_audit(self):
        self.state.privacy_refuse = True
        result, _out = self.call(
            "update_video",
            {"video_id": "v1", "changes": {"privacyStatus": "public"}, "owner_approved": True},
        )
        self.assertTrue(result["isError"])
        self.assertIn("audit", json.dumps(result["content"]))

    def test_reply_shows_the_exact_text_to_the_owner(self):
        answer = {
            "jsonrpc": "2.0",
            "id": "cw-1",
            "result": {"action": "accept", "content": {"approve": True}},
        }
        result, out = self.call(
            "reply_to_comment",
            {"comment_id": "c1", "text": "Thanks for watching!"},
            then=[answer],
            capabilities={"elicitation": {}},
        )
        asked = next(m for m in out if m.get("method") == "elicitation/create")
        self.assertIn("Thanks for watching!", asked["params"]["message"])
        self.assertNotIn("mode", asked["params"])
        self.assertFalse(result["isError"], result)


class Bootstrap(unittest.TestCase):
    """The entry point must answer as an MCP server even on a Python that is too old."""

    old = "/usr/bin/python3"

    def _old_python(self):
        if not os.path.exists(self.old):
            return None
        version = subprocess.run(
            [self.old, "-c", "import sys; print(sys.version_info[:2] < (3, 11))"],
            capture_output=True,
            text=True,
        )
        return version.stdout.strip() == "True"

    def test_too_old_python_explains_instead_of_crashing(self):
        if not self._old_python():
            self.skipTest("no Python older than 3.11 at /usr/bin/python3")
        lines = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "status"}},
        ]
        done = subprocess.run(
            [self.old, str(SCRIPTS / "mcp_server.py")],
            input="".join(json.dumps(line) + "\n" for line in lines),
            capture_output=True,
            text=True,
            env={"PATH": "/nonexistent", "CHANNELWRIGHT_MCP_REEXEC": "1"},
            timeout=30,
        )
        replies = [json.loads(line) for line in done.stdout.splitlines()]
        self.assertIn("3.11", replies[0]["result"]["instructions"])
        self.assertTrue(replies[1]["result"]["isError"])

    def test_current_python_starts_the_real_server(self):
        lines = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}]
        done = subprocess.run(
            [sys.executable, str(SCRIPTS / "mcp_server.py")],
            input=json.dumps(lines[0]) + "\n",
            capture_output=True,
            text=True,
            timeout=30,
        )
        reply = json.loads(done.stdout.splitlines()[0])
        self.assertEqual(reply["result"]["serverInfo"]["name"], "channelwright")


@unittest.skipUnless(shutil.which("python3"), "python3 not on PATH")
class Manifest(unittest.TestCase):
    def test_mcp_config_points_at_the_entry_point(self):
        from support import PLUGIN

        config = json.loads((PLUGIN / ".mcp.json").read_text())
        entry = config["mcpServers"]["channelwright"]
        self.assertTrue(entry["args"][0].startswith("${CLAUDE_PLUGIN_ROOT}/"))
        target = PLUGIN / entry["args"][0].replace("${CLAUDE_PLUGIN_ROOT}/", "")
        self.assertTrue(target.is_file())
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        for option in manifest["userConfig"].values():
            self.assertTrue(option["sensitive"])
            self.assertEqual(option["default"], "")  # so hosts that cannot prompt still load it
