# Changelog

All notable changes are recorded here. Versions follow [Semantic Versioning](https://semver.org).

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
