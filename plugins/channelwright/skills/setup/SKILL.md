---
name: setup
description: First-run setup for channelwright. Use when the user says "set up channelwright", "connect my YouTube channel", "create my channel profile", "sign in to YouTube", or when another channelwright skill finds no channel profile or no YouTube sign-in. Builds the channel profile, connects YouTube through the user's own Google OAuth client, and reports which thumbnail options are available.
---

# Set up channelwright

Three parts. Each is optional, and each can be done later:

1. Workspace and channel profile (no accounts needed; every other skill reads it)
2. YouTube connection (needed to publish, read analytics, and reply to comments)
3. Thumbnail options (works with zero setup; improves with an image key)

`cw` means `python3 "${CLAUDE_SKILL_DIR}/../cli/scripts/cw.py"`. The `cli` skill says where to run it and lists its safety rules; follow them.

Speak in plain language. Do not show paths, JSON, or command output unless the user asks.

## 0. Look before asking

Run `cw doctor`. If it says channelwright needs a newer Python and the `cli` skill's "Which Python" rule finds none, stop and help the user install one before anything else: on a Mac, `brew install python` if they have Homebrew, otherwise the installer from python.org; on Windows, the installer from python.org, which also installs the `py` launcher; on Linux, their package manager. They run the installer themselves. Then run `cw doctor` again.

Note what is already ready. If the user is signed in, run `cw channel` and `cw videos list --max 15` and use the results to pre-fill the profile, then confirm instead of asking from scratch.

## 1. Workspace and profile

**Workspace.** Per-channel files live in one folder the user owns, laid out like this:

```
<workspace>/
  channelwright/profile.md        who the channel is for and how it sounds
  channelwright/presets/*.md      saved production criteria
  channelwright/learnings.md      what the analytics taught, newest first
  videos/<date>-<slug>/           one folder per video: brief, script, thumbnails, packaging, receipt
```

Pick the workspace in this order: a folder the user names; the project or connected folder of this session; this session's working directory. In the last case say once that it lasts only for this session, and send the profile file to the user so they can bring it back. Record the choice with `cw config set workspace <path>`.

**Profile.** If `channelwright/profile.md` exists, show a five-line summary and ask what changed. Otherwise interview the user using `references/profile-template.md`:

- Ask at most three or four questions at a time. Use a question tool when one is available.
- Take everything the user already said or attached before asking anything.
- Offer a default with every question. A skipped question keeps the default, marked "(default)".
- If they have production criteria from earlier work (length, voice, structure, deliverables), import them as a preset in `channelwright/presets/`. The `new-video` skill's `references/production-criteria.md` describes the format.

Write the profile, then read back the positioning line and the audience line and ask for one correction.

## 2. Connect YouTube

Tell the user what this is before starting: channelwright talks to YouTube through a Google Cloud project that they create and own. It is free, takes about ten minutes once, and no third party ever holds access to their channel.

Follow `references/google-cloud-setup.md` step by step. Rules:

- The user does the Google Cloud Console steps themselves. Give one step at a time and wait.
- The user downloads the OAuth client file and tells you where it is. Never ask them to paste its contents, a client secret, or any code into the chat.
- Run `cw auth login --client-file <path>` where their browser is. Run it in the background, or with a timeout of at least five minutes, and tell them a browser tab is opening. If no browser can open in that shell, use the device flow in the reference.
- Confirm with `cw channel` and say the channel's name back to them. If it is the wrong channel, run `cw auth logout` and sign in again choosing the right account.
- Say in one sentence what was granted. With the default scope set that is: manage videos, comments and captions, and read analytics. Mention that channelwright has no delete command even though Google's consent screen words that permission broadly.

If the user would rather not connect now, carry on. Publishing, analytics and comment steps will say they need this and everything else still works.

## 3. Thumbnail options

Read `tools` and `ready` from `cw doctor` and tell the user which of these work right now:

- **Designed thumbnail**: composed and rendered locally. No account. Available when `designed_thumbnails` is true.
- **AI art through an API key**: when `ai_thumbnails` is true. If they have an OpenAI API key and want this, they add `OPENAI_API_KEY` to their own shell profile; they never paste it into the chat.
- **Hand-off**: channelwright writes the prompt, they generate the image in any tool they already pay for (a ChatGPT subscription is enough) and bring it back. Always available.
- **Frame from the video**: when ffmpeg is present.

The `thumbnail` skill picks the best available one automatically, so nothing needs choosing here.

## Finish

Give a short status: profile, YouTube connection, thumbnails, each as ready or not yet with the one step that would make it ready. Then suggest starting a video with the `new-video` skill.
