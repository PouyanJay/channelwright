# Contributing

Thanks for helping. Issues and pull requests are welcome.

## Ground rules

1. **No shared accounts, ever.** Nothing in this repository may depend on a particular person's Google project, API key, channel, or hosted service. Every user brings their own.
2. **Standard library only** in the MCP server and command-line tool. Optional features may use Pillow or ffmpeg when present and must fail with a clear message when absent.
3. **Safety gates do not get weaker.** Uploads stay private by default; releasing a video and posting a reply stay behind explicit flags; the two owner declarations stay mandatory; there is no delete command. Changes in this area need a test and a reason.
4. **Secrets never reach stdout, stderr, logs, or files outside the config home.** Keys come from environment variables only.
5. **Skills are instructions for Claude**, written as short directives. Keep each `SKILL.md` lean and move detail into `references/`.

## Working on it

There is nothing to install for the tests. Linting uses [ruff](https://docs.astral.sh/ruff/), pinned in `pyproject.toml` and run through [uv](https://docs.astral.sh/uv/).

```
make test       # python3 -m unittest discover -s tests -t tests
make lint       # ruff lint and format check, as CI runs it
make format     # apply ruff's fixes and formatting
```

The suite needs no network and no credentials. It starts a local stand-in for the Google and OpenAI endpoints. Image tests run when Pillow is installed and skip otherwise.

If you have Claude Code:

```
make validate                                  # validate the plugin and marketplace manifests
claude --plugin-dir plugins/channelwright      # try the plugin in a session
```

## Pull requests

- One change per pull request, with a test when behaviour changes.
- If you add or rename a `cw` command, update the table in `plugins/channelwright/skills/cli/SKILL.md`. A test checks that every command mentioned in a skill exists.
- If you edit the cold-review brief, edit both copies (`skills/packaging/references/critic-brief.md` and `agents/packaging-critic.md`). A test checks they match.
- Bump `version` in `plugins/channelwright/.claude-plugin/plugin.json` and `__version__` in `channelwright/__init__.py` together, and add a line to `CHANGELOG.md`.
- Claims about how YouTube, Google or OpenAI behave should link to their documentation in the pull request description. Their rules change.

## Reporting bugs

Open an issue with what you ran, what you expected, and the one-line error from the tool. **Remove anything private first**: channel ids are fine, tokens, client secrets and API keys are not. For security problems, follow [SECURITY.md](SECURITY.md) instead of opening a public issue.

## Conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md).
