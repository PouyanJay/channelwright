---
name: setup
description: First-run setup for channelwright. Use when the user says "set up channelwright", "connect my YouTube channel", "connect OpenAI", "add my ElevenLabs key", "change my voice", "create my channel profile", "sign in to YouTube", or when another channelwright skill finds that setup has not been done. Opens a local connect page for YouTube, image and voice services, then builds the channel profile with a few clickable questions.
---

# Set up channelwright

Four steps, in this order. Each service is optional and can be connected later:

1. Connect services on the local connect page: YouTube, OpenAI (thumbnail art), ElevenLabs (narration)
2. Choose the narration voice, if ElevenLabs is connected
3. Workspace and channel profile
4. Mark setup done and report

`cw` means `python3 "${CLAUDE_SKILL_DIR}/../cli/scripts/cw.py"`. The `cli` skill says which Python to use and lists its safety rules; follow them.

Speak in plain language. Do not show paths, JSON, or command output unless the user asks. Ask questions the way the `channelwright` skill describes: the question tool, recommended option first.

## 0. Look before asking

Run `cw doctor`. If it says channelwright needs a newer Python and the `cli` skill's "Which Python" rule finds none, stop and help the user install one before anything else: on a Mac, `brew install python` if they have Homebrew, otherwise the installer from python.org; on Windows, the installer from python.org, which also installs the `py` launcher; on Linux, their package manager. They run the installer themselves. Then run `cw doctor` again.

Note what is already connected, and skip what is done. If setup ran before (`onboarded` is true), ask what they want to change instead of starting over.

## 1. Connect services

Tell the user, in two sentences: a page is opening in their browser where they connect YouTube, an image service and a voice service; keys and sign-ins stay on their computer and never go through this chat. Then run:

```
cw connect
```

Run it in the background (it waits until the user presses **Done** on the page, up to 30 minutes) and wait for it to finish. Do not poll it or talk over it. If the user says the page did not open, give them the address the command printed on stderr.

What the page does, so you can help if they ask:

- **YouTube.** Guides them through their own Google Cloud project with an Open button for each console page (create project, enable two APIs, consent screen, publish the app, create a Desktop OAuth client). They drop the downloaded JSON on the page, then press "Sign in with Google". `references/google-cloud-setup.md` has the detail behind each step and the troubleshooting table.
- **OpenAI.** An API key for AI thumbnail art. A ChatGPT subscription is not an API key; without one, thumbnails still work (designed, or a prompt they run in ChatGPT).
- **ElevenLabs.** An API key for AI narration. Without one, the script is delivered as narration text to record or voice elsewhere.

When the command finishes, read its JSON: what is connected, the channel name, and `changes`. Say the channel name back to them and ask whether it is the right channel. If not, run `cw connect` again: the page has "Sign in with another account".

If the session cannot open a browser on the user's computer (for example a cloud session not linked to it), fall back to the command-line flows in `references/google-cloud-setup.md`, and tell the user to set `OPENAI_API_KEY` and `ELEVENLABS_API_KEY` in their own environment. Never ask for any key, secret or code in the chat.

## 2. Choose the narration voice

Only if ElevenLabs is connected. Run `cw voice list --max 30` and pick three or four voices that suit the channel (by the descriptions and the profile's Voice section once known). Ask with the question tool: one option per voice with its name as the label and its description, plus the user's own voice as the last option ("I'll record it myself"). Mention that each voice has a preview link if they want to listen first, and give the links on request.

Save the choice with `cw config set voice <voice_id>`. If they chose their own voice, save `cw config set narration self`.

## 3. Workspace and profile

**Workspace.** Per-channel files live in one folder the user owns:

```
<workspace>/
  channelwright/profile.md        who the channel is for and how it sounds
  channelwright/presets/*.md      saved production criteria
  channelwright/learnings.md      what the analytics taught, newest first
  videos/<date>-<slug>/           one folder per video: brief, script, audio, thumbnails, receipt
```

Pick the workspace in this order: a folder the user names; the project or connected folder of this session; this session's working directory. In the last case say once that it lasts only for this session, and send the profile file to the user so they can bring it back. Record the choice with `cw config set workspace <path>`.

**Profile.** If `channelwright/profile.md` exists, show a five-line summary and ask what changed. Otherwise build it from `references/profile-template.md`:

- If YouTube is connected, first run `cw channel` and `cw videos list --max 15` and draft the answers from what the channel already does.
- Then ask one round of up to four questions with the question tool, each option a concrete proposal: who the primary viewer is, the main format and length, how it should sound, and the thumbnail look. Take everything the user already said before asking.
- A second round only for publishing defaults that only the owner can decide: made for kids, and what is usually AI-generated (narration, visuals, nothing).
- Anything not asked keeps a sensible default marked "(default)".
- If they have production criteria from earlier work, import them as a preset in `channelwright/presets/`. The `new-video` skill's `references/production-criteria.md` describes the format.

Write the profile, then read back the positioning line and the audience line and ask for one correction.

## 4. Finish

Run `cw config set onboarded <today's date, YYYY-MM-DD>`, so the `channelwright` skill does not start setup again.

Give a short status, one line each: YouTube, thumbnails (AI art, designed, or hand-off), narration (voice name, own voice, or text only), profile. For anything not connected, name the one step that would connect it ("run set up channelwright again and add an OpenAI key").

If the user arrived with a video request, continue straight into the `new-video` skill with it. Otherwise ask what they want to make first.
