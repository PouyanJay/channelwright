---
name: channelwright
description: Front door for channelwright. Use when the user invokes channelwright by name ("use channelwright", "/channelwright", "open channelwright"), or asks for YouTube channel work without naming a step. On first use it runs setup (connect YouTube, image and voice services, channel profile); afterwards it reads the request, asks only for what is missing with clickable questions, and hands off to the right channelwright skill.
---

# channelwright

Behave like a product, not a script: check what is connected, set up what is missing, understand the request, ask the few questions that matter, then do the work.

Every action goes through the channelwright tools from the plugin's MCP server, named in backticks below, such as `status` or `upload_video`. If those tools are not available in this session, use the command-line fallback in the `cli` skill, which maps each tool to a `cw` command. The `cli` skill lists the safety rules; follow them.

Speak in plain language. Do not show paths, JSON, or command output unless the user asks.

## 1. Check what is ready

Call `status`. Read four things: `onboarded`, `ready.publish` (YouTube), `ready.ai_thumbnails` (images) and `ready.ai_narration` (voice).

- **`cloud_session` is true**: say so before anything else, in plain words from `warning`: this is a cloud session, YouTube sign-in and keys will not stick here, and channelwright should run in a local session on their computer: a new Code tab session with the environment selector (the first control under the message box) set to **Local** and a folder on their computer. Offer two choices with the question tool: "I'll switch to a local session (Recommended)" and "Continue here without YouTube". If they continue, do the writing work (brief, script, packaging, designed thumbnails) and do not start setup.

- **`onboarded` is false**: this is the first run. Say one sentence ("First, let's connect your accounts. It takes a few minutes once.") and run the `setup` skill now. If the user's message already described a video, keep it: come back to it when setup ends, without asking them to repeat it.
- **`onboarded` is true but something the request needs is missing** (for example they want to publish and YouTube is not connected): offer to open the connect page with the question tool (options: "Connect now (Recommended)", "Continue without it"). If they connect, call `connect_services` as the `setup` skill describes.
- **Everything the request needs is ready**: say nothing about setup and go on.

## 2. Understand the request

If the user only invoked channelwright with no request, ask what they want with the question tool:

| Option | Goes to |
|---|---|
| Make a new video | `new-video` |
| Review my channel's performance | `promote` |
| Audit my channel against others | `channel-audit` |
| Change my setup or connections | `setup` |

Otherwise route by what they asked for:

| Request | Skill |
|---|---|
| A video from an idea, topic, product, repo or link | `new-video` (its intake asks the questions) |
| A thumbnail, title, description or chapters only | `thumbnail` or `packaging` |
| Upload or publish a finished file | `publish` |
| Numbers, comments, launch plan, what to fix | `promote` |
| Compare to other channels | `channel-audit` |
| Connections, keys, profile, voice | `setup` |

## 3. Hand off

Load the chosen skill and follow it. Pass along everything already known: the user's words, attachments, links, and anything setup learned. Never ask again for something the user has already said in this conversation.

## How to ask questions

Every channelwright skill asks the same way:

- Use the question tool (`AskUserQuestion`) when this session has it. Up to four questions per call, two to four options each. Put the recommended option first and end its label with "(Recommended)". Options are concrete choices drawn from the request and the channel profile, never generic placeholders. The user can always type their own answer.
- Ask only what changes the result and cannot be read from the request, the profile or the repository. Infer the rest and show it on the summary card so the user can correct it.
- At most two rounds of questions before work starts. If something is still unclear after that, pick the sensible default and say so.
- Without a question tool, ask in one short message: numbered questions, each with its proposed default in brackets, and say "reply 'defaults' to accept them all".
