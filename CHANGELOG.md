# Changelog

All notable changes are recorded here. Versions follow [Semantic Versioning](https://semver.org).

## Unreleased

### Changed

- Install instructions lead with the Claude app's Plugins screen, which saves the plugin to the claude.ai account and syncs it to Claude Code with nothing to type. The desktop app's **+** menu and the terminal follow as alternatives, and the docs warn against installing by typing commands into a chat.
- In a cloud session, channelwright now tells the user to start a Code tab session with the environment selector set to Local and a folder on their computer, instead of reinstalling from a terminal. The install docs name the same steps.

### Fixed

- The connect page reads a request's body before refusing it. On Windows, replying to a refused request with its body unread reset the connection and the reply was lost.

## 0.3.1

### Added

- Cloud sessions are recognised. In a Claude Code cloud session (`CLAUDE_CODE_REMOTE=true`), `status` reports `cloud_session` with a plain warning, the front-door and setup skills ask the user to switch to a local session before setup, and `connect_services` and `cw connect` explain why instead of opening a page the user's browser cannot reach.

### Changed

- The install instructions in the README, the user guide and the plugin README lead with a local session on your own computer, give the `!` form for the desktop app's message box, and say to start a new session afterwards. "Where it runs" now has a row for cloud sessions.

### Fixed

- Releases that YouTube does not apply are now reported, not assumed. Google locks videos uploaded from an unaudited Google Cloud project to private, which includes the project each owner creates for channelwright. `upload_video` and `update_video` compare the visibility YouTube kept with the one requested and return `privacyHeld` with the owner's options. A refused visibility change returns the reason `privacyLocked`.
- The setup guide, the setup and publish skills and the user guide explain the audit lock and the two ways to release: Google's API audit, or a final upload from YouTube Studio.

## 0.3.0

Channelwright now runs as native Claude tools.

### Added

- A built-in MCP server (standard library only) that Claude starts from the plugin. It exposes 25 named tools, such as `status`, `connect_services`, `upload_video`, `generate_narration` and `preview_sheet`, with typed arguments and read-only or destructive hints.
- Approval from the owner: releasing a video and replying to a comment ask the channel owner directly through an MCP approval prompt when the client supports it, so the model cannot approve on their behalf.
- Inline previews: fitted thumbnails, rendered designs, feed-size sheets and video frames appear in the conversation. `show_image` displays any local image.
- Upload progress as MCP progress notifications.
- Optional OpenAI and ElevenLabs keys asked for at install (stored by Claude as sensitive settings).
- A launcher that runs on any Python 3: it finds Python 3.11 or newer, including Homebrew and python.org locations missing from an app's PATH, or answers with a `status` tool that explains what to install.
- Declared network hosts in the plugin manifest.

### Changed

- Every skill uses the MCP tools. The `cw` command line runs the same code (`actions.py`) and is the documented fallback.
- The `cli` skill is now the tool reference, with each tool mapped to its command.

## 0.2.0

Channelwright now behaves like a product: it sets itself up on first use and asks before it generates.

### Added

- `channelwright` skill, the front door. On first use it runs setup; afterwards it routes a request to the right skill.
- `cw connect`: a local connect page in the browser for YouTube, OpenAI and ElevenLabs. It guides the Google Cloud setup with a button for each console page, takes the downloaded OAuth client file, runs the Google sign-in, and checks each API key with its service before saving it. Keys never pass through the chat.
- `cw disconnect youtube|openai|elevenlabs`.
- Narration through ElevenLabs: `cw voice list` and `cw voice generate`, with long scripts split at sentence boundaries and joined into one MP3.
- Question-based intake in `new-video`: details are extracted from the prompt, and only the missing decisions are asked as clickable questions, followed by one confirmation card.
- `cw doctor` reports `onboarded`, saved keys (never their values) and narration readiness.

### Changed

- API keys can be saved on the connect page (owner-only file in the config home) as well as read from the environment. The environment wins when both exist.
- Setup chooses a narration voice and builds the profile with clickable questions.
- Local servers skip Python's reverse DNS lookup, which could stall sign-in for half a minute on some networks.

## 0.1.0

First release.

### Added

- Skills: `setup`, `new-video`, `thumbnail`, `packaging`, `publish`, `promote`, `channel-audit`, `cli`
- Agent: `packaging-critic`, a cold reviewer for title and thumbnail pairs
- Command-line tool `cw.py` (Python standard library only):
  - Google sign-in with the user's own OAuth client: browser flow with PKCE, and device flow for shells without a browser
  - Resumable video upload, metadata updates, thumbnails, captions, playlists
  - Comment listing and approved replies
  - Analytics presets (`channel`, `daily`, `videos`, `traffic`, `retention`) and custom reports
  - Image helpers: OpenAI image generation, fit to 1280x720 under 2 MB, feed-size preview sheet, SVG render, video frame
- Safety gates: private by default, `--allow-public` for release, `--confirm` for replies, mandatory owner declarations, no delete command, pinned endpoints
- Marketplace manifest so the repository can be added as a plugin source

### Requirements

- Python 3.11 or newer, the oldest version that still receives security fixes. Tested in CI on 3.11 and 3.15.
- macOS, Linux and Windows. On Windows the skills find Python through the `py` launcher, and CI runs the suite there too.

### Verification status

- Automated: the full suite runs the real CLI against a local stand-in for the Google and OpenAI endpoints, covering sign-in flows, token renewal, resumable upload with a mid-upload failure, follow-up steps, safety gates, analytics mapping, and image helpers.
- Live, without credentials: the transport reaches the YouTube Data API, YouTube Analytics API, Google OAuth and OpenAI endpoints and parses their error responses.
- Not yet exercised against a real channel in this release: a complete browser sign-in, a real upload, thumbnail and caption uploads, comment replies, analytics reports, and image generation with a real key. Request shapes follow the providers' documentation as of December 2026. Reports from first real-world use are very welcome.
