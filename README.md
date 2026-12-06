# Channelwright

**Run a YouTube channel from a conversation with Claude.**

Channelwright is a Claude plugin that takes a video from idea to published and then helps you look after it. You stay the editor: it does the legwork and stops for your decision wherever a wrong guess would be expensive.

```
idea → criteria → brief ▸ script ▸ production → thumbnail → packaging → cold review ▸ publish ▸ promotion
                        ▸ = you approve before the next stage starts
```

It is open source, has no server, and has no account of its own. Every user brings their own Google sign-in and, optionally, their own image key. Nothing in this repository is tied to a particular person, channel, or project.

## What it does

| Stage | Skill | What you get |
|---|---|---|
| Set up | `setup` | A channel profile every stage reads, and a YouTube connection through your own Google Cloud project |
| Make a video | `new-video` | The whole pipeline with approval gates. Production criteria come from your chat, a saved preset, or suggested defaults |
| Thumbnail | `thumbnail` | Three concepts, produced with the lowest-friction image source available and checked at feed size |
| Title and description | `packaging` | Titles, description, chapters, tags, pinned comment, and a cold review of title and thumbnail pairs |
| Upload | `publish` | Private upload, every setting applied, release only when you approve |
| Manage and promote | `promote` | Launch plans, analytics reviews that end in at most three actions, comment replies you approve |
| Improve the channel | `channel-audit` | A scored comparison with channels you choose and a ranked 30-day fix list |

Under the skills sits one small command-line tool (`cw.py`, Python standard library only) that talks to the YouTube Data API, the YouTube Analytics API and, optionally, the OpenAI Images API.

## Install

**Claude app (web or desktop).** Customize, Plugins, Add, then either:

- *Add marketplace* and paste `https://github.com/PouyanJay/channelwright`, or
- *Upload plugin* with `channelwright.zip` from this repository's Releases page.

**Claude Code.**

```
/plugin install channelwright --marketplace PouyanJay/channelwright
```

On Claude Code older than 2.1.275, use two steps instead:

```
/plugin marketplace add PouyanJay/channelwright
/plugin install channelwright@channelwright
```

Then say "set up channelwright".

## Requirements

- Python 3.11 or newer on the machine where Claude runs commands. No packages to install. The Python built into macOS is 3.9, which is too old; `brew install python` or the [python.org installer](https://www.python.org/downloads/) gives you a current one. On Windows, use the python.org installer; channelwright finds it through the `py` launcher. `setup` helps if Python is missing.
- Optional: [Pillow](https://python-pillow.org) for the feed-size preview sheet, `ffmpeg` for video frames, and an SVG renderer (`rsvg-convert`, Inkscape or ImageMagick) for designed thumbnails. `cw doctor` reports what is present.
- A Google account that owns a YouTube channel, for publishing and analytics.

## Connecting YouTube

Channelwright does not ship a shared Google app. You create a free Google Cloud project, enable two APIs, and download an OAuth client file; the `setup` skill walks through it and the full guide is in [google-cloud-setup.md](plugins/channelwright/skills/setup/references/google-cloud-setup.md). About ten minutes, once.

Why this way:

- **No third party holds your channel.** Requests go from your machine to Google and nowhere else.
- **Nothing to break for everyone at once.** There is no shared quota, shared app review, or hosted service to maintain.
- **You can revoke it yourself** at any time from your Google account.

## Thumbnail sources

The `thumbnail` skill uses the first of these that is available, so the default is always the one that needs the least from you.

| Source | Needs | Cost |
|---|---|---|
| An image tool already in your Claude session | Nothing more | Whatever that tool costs |
| GPT Image through the OpenAI API (`gpt-image-2.6-sunburst` by default) | `OPENAI_API_KEY` in your environment | Billed per image by OpenAI |
| Designed thumbnail, rendered locally from SVG | An SVG renderer | Free |
| Hand-off prompt you run in ChatGPT or any image tool | A subscription or tool you already have | Covered by that subscription |
| Frame from your video | `ffmpeg` | Free |

A ChatGPT subscription does not include an API key, which is why the hand-off path exists.

## Safety model

- **Private first.** Uploads are private. Making a video public or scheduling it requires the `--allow-public` flag, which the skills add only after you approve the exact release in the conversation.
- **Replies are approved one by one.** Posting a comment reply requires `--confirm` under the same rule.
- **Two declarations are always yours.** "Made for kids" and "contains altered or synthetic content" must be set explicitly; the tool refuses to upload without them and the skills never infer them.
- **No delete command exists.**
- **Secrets stay out of the conversation.** The tool never prints tokens or keys, and the skills never ask you to paste one. Sign-in files live in a private config folder outside the plugin and outside your project.
- **Endpoints are pinned.** Google endpoints cannot be redirected by an environment variable or by a tampered client file. An upload session that points at an unexpected host is refused.

Details and how to report a problem: [SECURITY.md](SECURITY.md).

## What it costs

| Item | Cost |
|---|---|
| This plugin | Free, MIT licence |
| YouTube Data API and Analytics API | Free within Google's daily quota (10,000 units and 100 uploads a day per project), with no billing account |
| Google Cloud project used only for the OAuth client | Free |
| AI thumbnail art through the OpenAI API | Optional; billed per image to your own OpenAI account |
| Claude | Uses your own Claude plan like any other conversation |

Maintaining or sharing this repository costs its maintainers nothing per user: there is no hosted component, and nobody's usage is billed to anyone else.

## Where it runs

| Surface | Skills | Cold reviewer | Notes |
|---|---|---|---|
| Claude Code | Yes | As a sub-agent | The tool runs on your machine |
| Cowork tasks in the Claude desktop app | Yes | As a sub-agent | |
| Chat in the Claude app | Yes | Falls back to an inline cold pass | Chat does not load plugin agents |

The sign-in belongs on a machine with a browser, ideally your own computer. For shells without a browser there is a device sign-in, which Google limits to publishing and read-only access.

## Limits, stated plainly

- Channelwright improves the odds; it does not promise views or subscribers.
- Settings that YouTube exposes only in Studio are left to you, with a checklist after every upload: end screens, cards, the thumbnail test, monetisation, premieres.
- Thumbnail click-through rate and impressions are shown in Studio and may not be available through the API; the review asks you for them when they matter.
- The video itself is made by whatever video tool your Claude session has. Without one, channelwright produces a production package (script, shot list, narration) instead of a video file.
- This is version 0.1. The command-line tool is covered by an automated test suite that runs against a local stand-in for the APIs. See the [changelog](CHANGELOG.md) for what has been exercised against the live services.

## Development

```
python3 -m unittest discover -s tests -t tests     # the whole suite, no network needed
claude plugin validate plugins/channelwright        # if you have Claude Code
```

Layout:

```
.claude-plugin/marketplace.json     marketplace manifest
plugins/channelwright/              the plugin
  .claude-plugin/plugin.json
  skills/<name>/SKILL.md            one skill per stage, with references/
  skills/cli/scripts/               the command-line tool
  agents/packaging-critic.md        the cold reviewer
tests/                              unit tests and a fake API server
docs/architecture.md                how the pieces fit and why
```

See [CONTRIBUTING.md](CONTRIBUTING.md) and [docs/architecture.md](docs/architecture.md).

## Licence and trademarks

MIT. See [LICENSE](LICENSE).

Channelwright is an independent project. It is not affiliated with, sponsored by, or endorsed by YouTube, Google, OpenAI, or Anthropic. YouTube is a trademark of Google LLC. Use of the YouTube API is subject to the [YouTube API Services Terms of Service](https://developers.google.com/youtube/terms/api-services-terms-of-service), which each user accepts through their own Google Cloud project.
