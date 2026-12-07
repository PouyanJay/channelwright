# User guide

Everything about running channelwright that does not fit on the front page: install variants, requirements, how the YouTube connection works, where thumbnails come from, where the plugin runs, what it costs, and its limits.

## Install

**Recommended: the Claude app's Plugins screen.** Open **Customize** (or **Plugins**) in the sidebar, choose **Add marketplace**, paste `https://github.com/PouyanJay/channelwright`, and install channelwright. It is saved to your claude.ai account and syncs to Claude Code sessions signed in with that account: terminal sessions (Claude Code 2.1.273 or later) pick it up the next time they start, and cloud sessions and Cowork download it when they start. Nothing to type.

**From the desktop app's Code tab.** In a local session, click **+** next to the prompt box, then **Add plugins** (or **Plugins**, **Browse plugins**), and add the marketplace `PouyanJay/channelwright`. This installs it on your computer only.

**From a terminal.** In Claude Code, `/plugin install channelwright --marketplace PouyanJay/channelwright`. In a plain shell, or on Claude Code older than 2.1.275:

```
claude plugin marketplace add PouyanJay/channelwright
claude plugin install channelwright@channelwright
```

The terminal install says two options are not yet set: those are the optional OpenAI and ElevenLabs keys, which the connect page also asks for. Avoid installing by typing these commands into a chat: Claude runs them in its own shell, which in a cloud session is not your computer.

**Then** start a new session in the desktop app's Code tab with the environment selector (the first control under the message box) set to **Local** and a folder on your computer picked, or run `claude` in a terminal, and say "set up channelwright". The skills are also slash commands, for example `/channelwright:setup` or `/channelwright:new-video`.

**Use a local session.** A cloud session (Claude Code on the web, or a session the app runs in the cloud) works in a temporary workspace: the connect page cannot reach your browser, and a sign-in saved there is lost when it ends. Channelwright notices and asks you to switch. You can still use it there for writing work such as briefs, scripts and packaging.

**Archive.** *Upload plugin* on the Plugins screen also takes `channelwright.zip` from the [Releases page](https://github.com/PouyanJay/channelwright/releases).

## Requirements

- **Python 3.11 or newer** on the machine where Claude runs commands, on macOS, Linux or Windows. No packages to install.
  - The Python built into macOS is 3.9, which is too old. `brew install python` or the [python.org installer](https://www.python.org/downloads/) gives you a current one.
  - On Windows, use the python.org installer. Channelwright finds it through the `py` launcher.
  - The `setup` skill checks this first and helps if Python is missing.
- **Optional tools** that improve the image helpers: [Pillow](https://python-pillow.org) for the feed-size preview sheet, `ffmpeg` for video frames, and an SVG renderer (`rsvg-convert`, Inkscape or ImageMagick) for designed thumbnails. `cw doctor` reports what is present.
- **A Google account that owns a YouTube channel**, for publishing and analytics.

## Connecting YouTube

Channelwright does not ship a shared Google app. You create a free Google Cloud project, enable two APIs, and download an OAuth client file. The connect page that setup opens has an Open button for each Google Cloud page, takes the downloaded file, and runs the Google sign-in. It takes about ten minutes, once. The detail behind each step is in [google-cloud-setup.md](../plugins/channelwright/skills/setup/references/google-cloud-setup.md).

Why this way:

- **No third party holds your channel.** Requests go from your machine to Google and nowhere else.
- **Nothing breaks for everyone at once.** There is no shared quota, shared app review, or hosted service to maintain.
- **You can revoke it yourself** at any time from your Google account.

The sign-in belongs on a machine with a browser, ideally your own computer. For shells without a browser there is a device sign-in, which Google limits to publishing and read-only access.

## Thumbnail sources

The `thumbnail` skill uses the first of these that is available, so the default is always the one that needs the least from you.

| Source | Needs | Cost |
|---|---|---|
| An image tool already in your Claude session | Nothing more | Whatever that tool costs |
| GPT Image through the OpenAI API (`gpt-image-2.6-sunburst` by default) | An OpenAI key, added on the connect page or as `OPENAI_API_KEY` | Billed per image by OpenAI |
| Designed thumbnail, rendered locally from SVG | An SVG renderer | Free |
| Hand-off prompt you run in ChatGPT or any image tool | A subscription or tool you already have | Covered by that subscription |
| Frame from your video | `ffmpeg` | Free |

A ChatGPT subscription does not include an API key, which is why the hand-off path exists.

## Narration

With an ElevenLabs key (added on the connect page, or as `ELEVENLABS_API_KEY`), channelwright voices the approved script as an MP3 in the voice you picked during setup. Long scripts are split at sentence boundaries and joined. The default model is `eleven_multilingual_v2`; set `CHANNELWRIGHT_VOICE_MODEL` to use another. Without a key, you get the narration text formatted for reading aloud.

OpenAI's text-to-speech endpoint is not used: OpenAI has deprecated it and it shuts down on 6 January 2027.

## Where it runs

| Surface | Skills | Cold reviewer | Notes |
|---|---|---|---|
| Claude Code on your computer (terminal, or the desktop app's Code tab) | Yes | As a sub-agent | The recommended place. The MCP server runs on your machine; the connect page opens in your browser |
| Claude Code cloud sessions (on the web, or run in the cloud by the app) | Writing work only | As a sub-agent | Not supported for YouTube, images or voice: the connect page cannot reach your browser and sign-ins are lost with the workspace. `status` reports `cloud_session` and the skills ask you to switch to a local session |
| Cowork tasks in the Claude desktop app | Yes | As a sub-agent | Not yet verified with the MCP server; the skills fall back to the command line if its tools are missing |
| Chat in the Claude app | Yes | Falls back to an inline cold pass | Chat does not load plugin agents or local servers; the command-line fallback needs a shell |

The MCP server is started by Claude as `python3 mcp_server.py`. If your `python3` is older than 3.11, it finds a newer one by itself (Homebrew and python.org locations included). If there is none, its `status` tool says what to install. On Windows, `python3` must exist on the PATH for the server to start; otherwise the skills use the command line through the `py` launcher.

## What it costs

| Item | Cost |
|---|---|
| This plugin | Free, MIT licence |
| YouTube Data API and Analytics API | Free within Google's daily quota (10,000 units and 100 uploads a day per project), with no billing account |
| Google Cloud project used only for the OAuth client | Free |
| AI thumbnail art through the OpenAI API | Optional; billed per image to your own OpenAI account |
| AI narration through ElevenLabs | Optional; billed per character to your own ElevenLabs account |
| Claude | Uses your own Claude plan like any other conversation |

Sharing this repository costs its maintainers nothing per user: there is no hosted component, and nobody's usage is billed to anyone else.

## Limits, stated plainly

- Channelwright improves the odds; it does not promise views or subscribers.
- Google locks videos uploaded from an unaudited Google Cloud project to private, and the project you create for channelwright starts unaudited. Uploads work as private previews and every other feature works, but releasing a video needs Google's [API audit](https://support.google.com/youtube/contact/yt_api_form) or a final upload from YouTube Studio. The tools say so when it happens. [Details and options](../plugins/channelwright/skills/setup/references/google-cloud-setup.md#uploads-stay-private-until-google-audits-the-project).
- Settings that YouTube exposes only in Studio are left to you, with a checklist after every upload: end screens, cards, the thumbnail test, monetisation, premieres.
- Thumbnail click-through rate and impressions are shown in Studio and may not be available through the API; the review asks you for them when they matter.
- The video itself is made by whatever video tool your Claude session has. Without one, channelwright produces a production package (script, shot list, narration) instead of a video file.
- The MCP server and command-line tool are covered by an automated suite that runs against a local stand-in for the APIs. The [changelog](../CHANGELOG.md) lists what has been exercised against the live services.
