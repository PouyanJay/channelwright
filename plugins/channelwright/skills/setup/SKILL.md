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

Every action goes through the channelwright tools from the plugin's MCP server, named in backticks below, such as `status` or `upload_video`. If those tools are not available in this session, use the command-line fallback in the `cli` skill, which maps each tool to a `cw` command. The `cli` skill lists the safety rules; follow them.

Speak in plain language. Do not show paths, JSON, or command output unless the user asks. Ask questions the way the `channelwright` skill describes: the question tool, recommended option first.

## 0. Look before asking

Call `status`. If the channelwright tools are missing, or `status` says channelwright needs a newer Python, stop and help the user install one before anything else: on a Mac, `brew install python` if they have Homebrew, otherwise the installer from python.org; on Windows, the installer from python.org, which also installs the `py` launcher; on Linux, their package manager. They run the installer themselves, then restart Claude so the plugin's server starts with it, and call `status` again.

If `cloud_session` is true, stop here. Tell the user, from `warning`, that setup has to happen in a local session on their computer: a cloud workspace cannot show them the connect page, and anything saved there disappears when it ends. Tell them how, in this order: in the Claude desktop app, start a new session in the Code tab; set the environment selector (the first control under the message box) to **Local**; pick a folder on their computer, such as one for their videos; then say "set up channelwright" there. If they added channelwright on the app's Plugins screen it is already there; if not, they add it from **+** next to the message box, **Add plugins**. Do not tell them to reinstall from a terminal. Use the command-line flows below only if they insist on continuing here, and say what will be lost.

Note what is already connected, and skip what is done. If setup ran before (`onboarded` is true), ask what they want to change instead of starting over.

## 1. Connect services

Tell the user, in two sentences: a page is opening in their browser where they connect YouTube, an image service and a voice service; keys and sign-ins stay on their computer and never go through this chat. Then call `connect_services`.

It opens the page and waits for the user to press **Done**. If it returns with `finished: waiting`, the page is still open: call it again to keep waiting, without asking the user anything in between. If the user says the page did not open, give them the `url` from the result.

If the user already entered an OpenAI or ElevenLabs key when installing the plugin, `status` shows it as `plugin settings` and the page shows it as connected.

What the page does, so you can help if they ask:

- **YouTube.** Guides them through their own Google Cloud project with an Open button for each console page (create project, enable two APIs, consent screen, publish the app, create a Desktop OAuth client). They drop the downloaded JSON on the page, then press "Sign in with Google". `references/google-cloud-setup.md` has the detail behind each step and the troubleshooting table.
- **OpenAI.** An API key for AI thumbnail art. A ChatGPT subscription is not an API key; without one, thumbnails still work (designed, or a prompt they run in ChatGPT).
- **ElevenLabs.** An API key for AI narration. Without one, the script is delivered as narration text to record or voice elsewhere.

When it finishes, read the result: what is connected, the channel name, and `changes`. Say the channel name back to them and ask whether it is the right channel. If not, call `connect_services` again: the page has "Sign in with another account".

Once YouTube is connected, tell them one thing plainly so it is not a surprise later: Google keeps videos uploaded from their own new Google Cloud project private until Google audits that project. Uploads, thumbnails, captions, playlists, comments and analytics all work. Going public needs either the audit or a final upload from YouTube Studio. `references/google-cloud-setup.md` ("Uploads stay private until Google audits the project") has the options.

If the session cannot open a browser on the user's computer and the user has chosen to continue anyway, fall back to the command-line flows in `references/google-cloud-setup.md`, and tell the user to set `OPENAI_API_KEY` and `ELEVENLABS_API_KEY` in their own environment. Never ask for any key, secret or code in the chat.

## 2. Choose the narration voice

Only if ElevenLabs is connected. Call `list_voices` and pick three or four voices that suit the channel (by the descriptions and the profile's Voice section once known). Ask with the question tool: one option per voice with its name as the label and its description, plus the user's own voice as the last option ("I'll record it myself"). Mention that each voice has a preview link if they want to listen first, and give the links on request.

Save the choice with `settings` (key `voice`, the voice id). If they chose their own voice, save key `narration` as `self`.

## 3. Workspace and profile

**Workspace.** Per-channel files live in one folder the user owns:

```
<workspace>/
  channelwright/profile.md        who the channel is for and how it sounds
  channelwright/presets/*.md      saved production criteria
  channelwright/learnings.md      what the analytics taught, newest first
  videos/<date>-<slug>/           one folder per video: brief, script, audio, thumbnails, receipt
```

Pick the workspace in this order: a folder the user names; the project or connected folder of this session; this session's working directory. In the last case say once that it lasts only for this session, and send the profile file to the user so they can bring it back. Record the choice with `settings` (key `workspace`).

**Profile.** If `channelwright/profile.md` exists, show a five-line summary and ask what changed. Otherwise build it from `references/profile-template.md`:

- If YouTube is connected, first call `get_channel` and `list_videos` and draft the answers from what the channel already does.
- Then ask one round of up to four questions with the question tool, each option a concrete proposal: who the primary viewer is, the main format and length, how it should sound, and the thumbnail look. Take everything the user already said before asking.
- A second round only for publishing defaults that only the owner can decide: made for kids, and what is usually AI-generated (narration, visuals, nothing).
- Anything not asked keeps a sensible default marked "(default)".
- If they have production criteria from earlier work, import them as a preset in `channelwright/presets/`. The `new-video` skill's `references/production-criteria.md` describes the format.

Write the profile, then read back the positioning line and the audience line and ask for one correction.

## 4. Finish

Save `settings` key `onboarded` as today's date (YYYY-MM-DD), so the `channelwright` skill does not start setup again.

Give a short status, one line each: YouTube, thumbnails (AI art, designed, or hand-off), narration (voice name, own voice, or text only), profile. For anything not connected, name the one step that would connect it ("run set up channelwright again and add an OpenAI key").

If the user arrived with a video request, continue straight into the `new-video` skill with it. Otherwise ask what they want to make first.
