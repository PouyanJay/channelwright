<div align="center">

<img src="docs/icon.svg" width="88" height="88" alt="Channelwright" />

# Channelwright

**Run a YouTube channel from a conversation with Claude.**

A Claude plugin that takes a video from idea to published, then helps you look after it: brief,
script, thumbnail, title and description, upload with every setting, promotion, analytics, and
channel audits. You stay the editor. It does the legwork and stops for your decision wherever a
wrong guess would be expensive.

[![CI](https://img.shields.io/github/actions/workflow/status/PouyanJay/channelwright/ci.yml?branch=main&style=flat-square&label=CI)](https://github.com/PouyanJay/channelwright/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-e8a33d?style=flat-square)](LICENSE)
[![Claude plugin](https://img.shields.io/badge/Claude-plugin-D97757?style=flat-square&logo=anthropic&logoColor=white)](plugins/channelwright)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)](pyproject.toml)
[![Dependencies: none](https://img.shields.io/badge/dependencies-none-56a585?style=flat-square)](docs/architecture.md#decisions-and-their-reasons)
[![macOS · Linux · Windows](https://img.shields.io/badge/runs_on-macOS_·_Linux_·_Windows-8b94a6?style=flat-square)](docs/guide.md#requirements)

[Why it exists](#why-it-exists) ·
[What you can do](#what-you-can-do) ·
[How it works](#how-it-works) ·
[Quick start](#quick-start) ·
[Safety](#safety) ·
[Docs](#documentation)

</div>

---

> [!NOTE]
> **Version 0.3.** The MCP server and command-line tool are covered by a test suite that runs
> against a local stand-in for the Google, OpenAI and ElevenLabs APIs. A full sign-in, upload and analytics run against a real
> channel has not been done yet. The [changelog](CHANGELOG.md) tracks what has been verified live,
> and reports from first real-world use are very welcome.

## Why it exists

Running a channel is a dozen small jobs, and most of them are mechanical: filling in upload
settings, sizing thumbnails, writing chapters, pulling analytics. Channelwright hands those to
Claude while keeping the decisions that shape your channel with you.

| Principle | What it means |
|---|---|
| **Your own Google sign-in** | You connect YouTube through a Google Cloud project you own. Requests go from your machine to Google; no third party ever holds access to your channel. |
| **You stay the editor** | The pipeline stops for your approval at the brief, the script, the final title and thumbnail, and the release. |
| **Private first** | Every upload starts private. Going public, scheduling and replying to comments each need your approval, asked by the plugin itself so Claude cannot answer for you. |
| **Native tools, nothing to install** | A built-in MCP server gives Claude named channelwright tools, written against the Python standard library only. |
| **Nothing hosted** | No server and no account of its own, so there is nothing to shut down and nobody's usage is billed to anyone else. |

## What you can do

| Say | Skill | What you get |
|---|---|---|
| "Use channelwright" | `channelwright` | The front door: sets everything up on first use, then routes your request to the right step |
| "Set up channelwright" | `setup` | A local connect page for YouTube, OpenAI (thumbnail art) and ElevenLabs (narration), a narration voice, and a channel profile every stage reads |
| "Make a video about ..." | `new-video` | Reads what your prompt already says, asks only the missing decisions as clickable questions, then runs the pipeline with approval gates |
| "Make a thumbnail for ..." | `thumbnail` | Three concepts from the lowest-friction image source available, checked at feed size |
| "Write the title and description" | `packaging` | Titles, description, chapters, tags, a pinned comment, and a cold review of title and thumbnail pairs |
| "Upload this to YouTube" | `publish` | A private upload with every setting applied, released only when you approve |
| "How is my channel doing?" | `promote` | Launch plans, analytics reviews that end in at most three actions, and comment replies you approve |
| "Audit my channel" | `channel-audit` | A scored comparison with channels you choose and a ranked 30-day fix list |

## How it works

Skills hold the judgement: what to ask, what to propose, when to stop. A small MCP server that
Claude starts automatically holds the mechanics as named tools: the connect page, sign-in,
resumable upload, narration, validation and image fitting, with thumbnails previewed inline. The
same code is also a `cw` command line, used as a fallback. A separate cold reviewer judges titles
and thumbnails without seeing the script, the way a viewer would.

```mermaid
flowchart LR
    U["You"] --> S["Skills<br/>channelwright · setup · new-video · thumbnail<br/>packaging · publish · promote · audit"]
    U -->|"keys and sign-in"| P["Connect page<br/>127.0.0.1 only"]
    P --> C
    S -->|"calls tools"| C["MCP server<br/>Python standard library"]
    S -->|"delegates"| R["Cold reviewer<br/>sees titles + thumbnails only"]
    C --> D["YouTube Data API"]
    C --> A["YouTube Analytics API"]
    C -.->|"optional"| O["OpenAI Images API"]
    C -.->|"optional"| E["ElevenLabs text to speech"]
```

The design decisions and their reasons are in [docs/architecture.md](docs/architecture.md).

## Quick start

You need Python 3.11 or newer and a Google account that owns a YouTube channel. Install it where
Claude runs **on your own computer**: a local session in the Claude desktop app's Code tab, or
`claude` in a terminal. Not a cloud session: its workspace is temporary and cannot show you the
connect page.

**1. Install.** In Claude Code in a terminal:

```
/plugin install channelwright --marketplace PouyanJay/channelwright
```

In the desktop app's Code tab, type each of these in the message box with `!` in front, so they
run on your computer:

```
claude plugin marketplace add PouyanJay/channelwright
claude plugin install channelwright@channelwright
```

Claude Code asks for an OpenAI and an ElevenLabs key during install. Both are optional; leave
them empty and add them later on the connect page if you prefer.

**2. Start a new session** so the plugin's tools load.

**3. Say "set up channelwright".** A connect page opens in your browser: connect YouTube (about
ten minutes once), and optionally an OpenAI key for thumbnail art and an ElevenLabs key for
narration. A few clickable questions build your channel profile.

**4. Describe the video you want.** Channelwright asks only what your prompt left open. Other
install options, and where it does and does not run, are in the [user guide](docs/guide.md).

## Safety

- **Private first.** Uploads are private. Releasing or scheduling a video shows you an approval prompt from the plugin itself, so Claude cannot approve on your behalf. Where prompts are not supported, the release needs an explicit flag that the skills add only after you approve in the conversation.
- **Replies are approved one by one**, under the same rule, with the exact text in front of you.
- **Two declarations are always yours.** "Made for kids" and "contains altered or synthetic content" must be set explicitly; the tool refuses to upload without them.
- **There is no delete command.**
- **Secrets stay out of the conversation.** Keys go into a local page served only to your own machine, are checked with the service, and are saved where only your user account can read them. They are never requested in chat, printed, or shown again.
- **Endpoints are pinned**, so neither an environment variable nor a tampered client file can send a token or a video anywhere but Google.

Found a vulnerability? Please report it privately, as described in the [security policy](SECURITY.md).

## Documentation

| Doc | Read it for |
|---|---|
| [User guide](docs/guide.md) | Install options, requirements, thumbnail sources, where it runs, costs, and limits |
| [Connecting YouTube](plugins/channelwright/skills/setup/references/google-cloud-setup.md) | The Google Cloud setup, step by step |
| [Architecture](docs/architecture.md) | How the pieces fit, the decisions behind them, and how to extend it |
| [Security policy](SECURITY.md) | What channelwright holds, its guarantees, and how to revoke access |
| [Changelog](CHANGELOG.md) | Release history and what has been verified against the live services |

## Development

There is nothing to install for the tests. Linting uses [ruff](https://docs.astral.sh/ruff/)
through [uv](https://docs.astral.sh/uv/).

```sh
make test       # the full suite, no network or credentials needed
make lint       # ruff lint and format check
make validate   # validate the plugin manifests (needs Claude Code)
make package    # build channelwright.zip for "Upload plugin"
```

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for the ground rules and the
[Code of Conduct](CODE_OF_CONDUCT.md).

## License

[MIT](LICENSE) © Pouyan Jahangiri. Channelwright is an independent project, not affiliated with or endorsed by YouTube,
Google, OpenAI or Anthropic. YouTube is a trademark of Google LLC. Use of the YouTube API is subject
to the [YouTube API Services Terms of Service](https://developers.google.com/youtube/terms/api-services-terms-of-service),
which each user accepts through their own Google Cloud project.
