---
name: new-video
description: Runs a YouTube video from idea to published, step by step. Use when the user says "make a video about", "new video", "start a video", "produce my next video", "video idea", or gives a topic and wants the whole pipeline (brief, script, narration, production, thumbnail, title and description, upload, promotion). Extracts what the prompt already says, asks only the missing decisions as clickable questions, then hands off to the session's video-making tool.
---

# New video, end to end

Take the user's inputs and carry one video through every stage, stopping at the gates where a human decision is cheap and a wrong guess is expensive.

```
prompt → intake ▸ brief ▸ script ▸ narration → production → thumbnail → packaging → cold review ▸ publish ▸ promotion
                        ▸ = the user approves before the next stage starts
```

Every action goes through the channelwright tools from the plugin's MCP server, named in backticks below, such as `status` or `upload_video`. If those tools are not available in this session, use the command-line fallback in the `cli` skill, which maps each tool to a `cw` command.

## Before starting

1. Call `status`. If `onboarded` is false, run the `setup` skill first unless the user declines, then come back here with their request intact. If they decline, carry on: stages that need a missing service say so when they get there.
2. Find the workspace with `settings` (key `workspace`). Read `channelwright/profile.md` there. Without a profile, intake asks about the viewer and tone as well.
3. Create `videos/<YYYY-MM-DD>-<slug>/` and keep a `status.md` in it: one line per stage with done, waiting on the user, or not started, plus the decisions made. Update it at every gate. If a folder for this video already exists, read `status.md` and resume from the first unfinished stage instead of starting over.

## Stage 1: Intake ▸

Follow `references/intake.md`:

1. **Extract** every field the prompt, attachments, links, repository and profile already answer. Read the source material now, so questions are about choices and never about facts you could look up.
2. **Ask** the missing decisions with the question tool: at most two calls of up to four questions, recommended option first, options specific to this video.
3. **Confirm** with one production card (`references/production-criteria.md` gives its rows), every row marked with where its value came from, and one final question: start production or change something.

Save the agreed card as `criteria.md`.

## Stage 2: Brief ▸

Write a one-page brief from `references/brief-template.md`. The brief is the contract for everything after it. Gate: the user approves or edits it.

## Stage 3: Script ▸

1. Offer three different openings (the first 15 seconds for long-form, the first 2 seconds for a Short). Each must state or show the payoff, not introduce the channel.
2. Write the script to the agreed length. Mark sections with target timestamps, on-screen visuals per beat, and any claim that needs a source. Check facts against the source material; flag what could not be verified instead of smoothing it over.
3. Estimate the runtime from the word count and the agreed narration pace, and say so.

Gate: the user approves the script. This is the cheapest place to change the video, so invite changes plainly.

## Stage 4: Narration

Skip when the card says no narration. Otherwise:

- **AI voice** and `ready.ai_narration` is true: write the narration text from the approved script (spoken words only, no stage directions or timestamps) to `narration.txt`, say how many characters it is (ElevenLabs bills per character), then call `generate_narration` with that text and `out` set to `narration.mp3` in the video folder, adding `voice_id` when the card names a voice other than the saved one. Report the length it produced against the target runtime.
- **AI voice** but no ElevenLabs key: offer to connect it now (`connect_services`) or continue with `narration.txt` for the user to voice elsewhere.
- **User's own voice**: deliver `narration.txt` formatted for reading aloud, one paragraph per section with the target time, and continue when they bring the recording back.

## Stage 5: Production

Choose the engine in this order and tell the user which one is in use:

1. **A video-making skill or tool available in this session** (the default). Load it and follow its instructions, giving it the brief, the criteria card, the approved script, the narration audio when there is one, and the profile's look. Its own rules win over this skill's wherever they conflict.
2. **A production tool the profile names** (the user's own pipeline), run the way the profile describes.
3. **No engine available**: produce a production package instead: final script, shot or slide list with timings, the narration audio or text, on-screen text, and an asset list. Say clearly that no video file was made, and continue from the finished file when the user brings it back.

When a file exists, check it against the criteria: duration, resolution, aspect ratio, audio present (use `ffprobe` when available). Record the real timeline of sections, because chapters are written from it. Deliver whatever the criteria list under deliverables, such as a source bundle.

## Stage 6: Thumbnail

Run the `thumbnail` skill with the brief's promise and the approved title direction.

## Stage 7: Packaging

Run the `packaging` skill: title options, description, chapters from the real timeline, tags, pinned comment, and `packaging.json`.

## Stage 8: Cold review ▸

Follow the cold review in the `packaging` skill: a reviewer that has seen only the titles and thumbnails picks the strongest pair. Gate: the user chooses the final title and thumbnail. Their choice wins over the reviewer's.

## Stage 9: Publish ▸

Run the `publish` skill. It uploads as private, sets every setting, and makes the video public or scheduled only after the user approves the exact publish card.

## Stage 10: Promotion

Run the launch plan in the `promote` skill and save it to the video folder. Tell the user when the first review of this video's numbers is worth doing (48 hours, then 7 days).

## Rules

- One gate, one question. Do not stack approvals for later stages into an earlier one.
- If the user says to proceed without stopping, still stop before anything goes public and before posting any comment.
- Never claim a stage is done when its output does not exist. `status.md` records what is real.
- Promise only what the video delivers. A stronger title is never a reason to change what the video claims.
