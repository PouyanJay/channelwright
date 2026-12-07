"""Checks on the repository itself: manifests, skills, and docs that must match the code."""

import json
import re
import unittest

from support import PLUGIN, REPO

from channelwright import __version__, analytics, cli

FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TEXT_SUFFIXES = {".md", ".py", ".json", ".yml", ".yaml", ".txt", ".toml", ".cfg", ""}

CREDENTIAL_SHAPES = [
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    re.compile(r"AIza[0-9A-Za-z_-]{35}"),
    re.compile(r"ya29\.[0-9A-Za-z_-]+"),
    re.compile(r"GOCSPX-[0-9A-Za-z_-]+"),
    re.compile(r"[0-9]{6,}-[0-9a-z]{32}\.apps\.googleusercontent\.com"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
]


def frontmatter(path):
    text = path.read_text(encoding="utf-8")
    match = FRONTMATTER.match(text)
    if not match:
        raise AssertionError(f"{path} has no YAML frontmatter")
    fields = {}
    for line in match.group(1).splitlines():
        if line and not line.startswith((" ", "\t", "<")) and ":" in line:
            key, _, value = line.partition(":")
            fields[key.strip()] = value.strip()
    return fields, text[match.end() :]


def skill_dirs():
    return sorted(path for path in (PLUGIN / "skills").iterdir() if path.is_dir())


def repo_text_files():
    for path in REPO.rglob("*"):
        if not path.is_file() or ".git" in path.parts or "__pycache__" in path.parts:
            continue
        if path.suffix in TEXT_SUFFIXES:
            yield path


class Manifests(unittest.TestCase):
    def test_plugin_manifest(self):
        manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text())
        self.assertRegex(manifest["name"], NAME)
        self.assertRegex(manifest["version"], r"^\d+\.\d+\.\d+$")
        self.assertEqual(manifest["version"], __version__)
        self.assertTrue(manifest["description"])
        self.assertTrue(manifest.get("license") or (PLUGIN / "LICENSE").is_file())
        self.assertNotIn("email", manifest.get("author", {}))

    def test_marketplace_manifest_points_at_the_plugin(self):
        marketplace = json.loads((REPO / ".claude-plugin" / "marketplace.json").read_text())
        self.assertRegex(marketplace["name"], NAME)
        self.assertTrue(marketplace["owner"]["name"])
        self.assertEqual(len(marketplace["plugins"]), 1)
        entry = marketplace["plugins"][0]
        self.assertTrue(entry["source"].startswith("./"))
        target = REPO / entry["source"]
        manifest = json.loads((target / ".claude-plugin" / "plugin.json").read_text())
        self.assertEqual(entry["name"], manifest["name"])

    def test_only_the_manifest_lives_in_the_manifest_folder(self):
        self.assertEqual(
            [path.name for path in (PLUGIN / ".claude-plugin").iterdir()], ["plugin.json"]
        )

    def test_no_top_level_bin_folder(self):
        # A top-level bin/ stops the Claude app from installing a plugin at all.
        self.assertFalse((PLUGIN / "bin").exists())

    def test_plugin_readme_is_long_enough_for_a_directory_listing(self):
        text = (PLUGIN / "README.md").read_text(encoding="utf-8")
        prose = re.sub(r"```.*?```", "", text, flags=re.S)
        self.assertGreaterEqual(len(prose.split()), 40)


class Skills(unittest.TestCase):
    def test_expected_skills_exist(self):
        self.assertEqual(
            [path.name for path in skill_dirs()],
            [
                "channel-audit",
                "channelwright",
                "cli",
                "new-video",
                "packaging",
                "promote",
                "publish",
                "setup",
                "thumbnail",
            ],
        )

    def test_frontmatter(self):
        for directory in skill_dirs():
            with self.subTest(skill=directory.name):
                fields, body = frontmatter(directory / "SKILL.md")
                self.assertEqual(fields.get("name"), directory.name)
                description = fields.get("description", "")
                self.assertGreaterEqual(len(description), 60)
                self.assertLessEqual(len(description), 1024)
                self.assertNotIn("<", description)
                self.assertLess(len(body.split()), 3000, "move detail into references/")

    def test_referenced_files_exist(self):
        every_reference = {path.name for path in (PLUGIN / "skills").rglob("references/*.md")}
        for directory in skill_dirs():
            text = (directory / "SKILL.md").read_text(encoding="utf-8")
            for name in set(re.findall(r"references/([a-z0-9-]+\.md)", text)):
                with self.subTest(skill=directory.name, reference=name):
                    self.assertIn(name, every_reference)

    def test_every_reference_file_is_mentioned_by_its_skill(self):
        for directory in skill_dirs():
            text = (directory / "SKILL.md").read_text(encoding="utf-8")
            for reference in (
                (directory / "references").glob("*.md")
                if (directory / "references").is_dir()
                else []
            ):
                with self.subTest(skill=directory.name, reference=reference.name):
                    self.assertIn(f"references/{reference.name}", text)

    def test_skills_that_run_the_tool_say_where_it_is(self):
        for directory in skill_dirs():
            text = (directory / "SKILL.md").read_text(encoding="utf-8")
            if directory.name != "cli" and re.search(r"`cw [a-z]", text):
                with self.subTest(skill=directory.name):
                    self.assertIn('"${CLAUDE_SKILL_DIR}/../cli/scripts/cw.py"', text)

    def test_tool_entry_point_exists(self):
        self.assertTrue((PLUGIN / "skills" / "cli" / "scripts" / "cw.py").is_file())


class DocsMatchCode(unittest.TestCase):
    def setUp(self):
        parser = cli.build_parser()
        top = next(
            action
            for action in parser._actions
            if hasattr(action, "choices") and action.choices and action.dest == "command"
        )
        self.commands = {}
        for name, subparser in top.choices.items():
            nested = next(
                (
                    action
                    for action in subparser._actions
                    if action.dest == "action" and action.choices
                ),
                None,
            )
            self.commands[name] = set(nested.choices) if nested else None

    def test_every_cw_command_in_the_docs_exists(self):
        pattern = re.compile(r"(?:^|`)[ \t]*cw ([a-z][a-z-]*)(?:[ \t]+([a-z][a-z-]*))?", re.M)
        seen = set()
        for path in [*PLUGIN.rglob("*.md"), REPO / "README.md", REPO / "SECURITY.md"]:
            for command, second in pattern.findall(path.read_text(encoding="utf-8")):
                seen.add(command)
                with self.subTest(file=str(path.relative_to(REPO)), command=command, second=second):
                    self.assertIn(command, self.commands)
                    actions = self.commands[command]
                    if second and actions is not None:
                        self.assertIn(second, actions)
                    if second and command == "analytics":
                        self.assertIn(second, analytics.PRESETS)
        # The command table should not silently lose coverage of the tool.
        self.assertEqual(seen, set(self.commands))

    def test_cold_review_brief_is_identical_in_skill_and_agent(self):
        marker = re.compile(r"<!-- critic-brief:start -->\n(.*?)<!-- critic-brief:end -->", re.S)
        skill = marker.search((PLUGIN / "skills/packaging/references/critic-brief.md").read_text())
        agent = marker.search((PLUGIN / "agents/packaging-critic.md").read_text())
        self.assertTrue(skill and agent)
        self.assertEqual(skill.group(1), agent.group(1))

    def test_agent_frontmatter(self):
        fields, body = frontmatter(PLUGIN / "agents" / "packaging-critic.md")
        self.assertEqual(fields["name"], "packaging-critic")
        self.assertTrue(fields["description"])
        self.assertIn(fields["model"], ("inherit", "sonnet", "opus", "haiku"))
        self.assertTrue(body.strip())

    def test_safety_flags_are_documented_where_they_are_used(self):
        publish = (PLUGIN / "skills/publish/SKILL.md").read_text()
        promote = (PLUGIN / "skills/promote/SKILL.md").read_text()
        cli_skill = (PLUGIN / "skills/cli/SKILL.md").read_text()
        for text in (publish, promote, cli_skill):
            self.assertIn("owner_approved", text)
            self.assertIn("in this conversation", text)
        self.assertIn("--allow-public", cli_skill)
        self.assertIn("--confirm", cli_skill)

    def test_every_mcp_tool_is_documented_with_its_fallback(self):
        from channelwright import server

        text = (PLUGIN / "skills/cli/SKILL.md").read_text()
        rows = dict(re.findall(r"^\| `([a-z_]+)` \|.*?\| (`cw [^`]+`|\(none\)) \|$", text, re.M))
        self.assertEqual(set(rows), set(server.TOOLS_BY_NAME))
        for tool, fallback in rows.items():
            if fallback == "(none)":
                continue
            with self.subTest(tool=tool):
                command, *rest = fallback.strip("`").split()[1:]
                self.assertIn(command, self.commands)
                if rest and self.commands[command] is not None:
                    self.assertIn(rest[0], self.commands[command])

    def test_skills_name_only_real_tools(self):
        from channelwright import server

        names = set(server.TOOLS_BY_NAME)
        tool_like = re.compile(
            r"`((?:get|list|upload|update|set|create|add|reply|generate|"
            r"fit|preview|render|extract|show|connect|analytics)_[a-z_]+)`"
        )
        for path in PLUGIN.rglob("*.md"):
            for name in tool_like.findall(path.read_text(encoding="utf-8")):
                with self.subTest(file=path.name, tool=name):
                    self.assertIn(name, names)


class NoCredentials(unittest.TestCase):
    def test_nothing_shaped_like_a_credential_is_committed(self):
        for path in repo_text_files():
            text = path.read_text(encoding="utf-8", errors="replace")
            for shape in CREDENTIAL_SHAPES:
                with self.subTest(file=str(path.relative_to(REPO)), shape=shape.pattern):
                    self.assertIsNone(shape.search(text))

    def test_no_sign_in_files_are_present(self):
        for name in ("token.json", "client_secret.json", "client_secret_device.json", ".env"):
            with self.subTest(name=name):
                self.assertEqual([p for p in REPO.rglob(name) if ".git" not in p.parts], [])


if __name__ == "__main__":
    unittest.main()
