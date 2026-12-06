---
name: new-video
description: Runs a YouTube video from idea to published, step by step. Use when the user says "make a video about", "new video", "start a video", "produce my next video", "video idea", or gives a topic and wants the whole pipeline (brief, script, production, thumbnail, title and description, upload, promotion). Collects production criteria in chat, proposes defaults when none are given, and hands off to the session's video-making tool.
---

# New video, end to end

Take the user's inputs and carry one video through every stage, stopping at the gates where a human decision is cheap and a wrong guess is expensive.

```
idea → criteria → brief ▸ script ▸ production → thumbnail → packaging → cold review ▸ publish ▸ promotion
                        ▸ = the user approves before the next stage starts
```

`cw` means `python3 "${CLAUDE_SKILL_DIR}/../cli/scripts/cw.py"` (see the `cli` skill).

## Before starting

1. Find the workspace: `cw config get workspace`. Read `channelwright/profile.md` there. If there is no profile, do not block: ask the two questions that matter (who is the viewer, what is the channel's promise), note the answers, and offer the `setup` skill afterwards.
2. Create `videos/<YYYY-MM-DD>-<slug>/` and keep a `status.md` in it: one line per stage with done, waiting on the user, or not started, plus the decisions made. Update it at every gate. If a folder for this video already exists, read `status.md` and resume from the first unfinished stage instead of starting over.

## Stage 1: Intake and criteria

Collect three things about the idea. Take them from what the user already wrote before asking:

- **Topic and angle**: what the video claims or shows, in one sentence
- **Viewer and payoff**: who clicks, and what they can do or understand afterwards
- **Source material**: links, files, notes, a paper, a repo, a product

Then settle the **production criteria** using `references/production-criteria.md`. Resolve each criterion in this order and say which source each value came from:

1. What the user said in this conversation
2. A preset they name, or a criteria document they paste or attach (save it as a preset for next time)
3. The profile's default preset
4. A suggested default, with a one-line reason

Show the result as a compact criteria card and ask for corrections. Never ask the user to fill in a blank form: propose, then adjust. Save the agreed card as `criteria.md`.

## Stage 2: Brief ▸

Write a one-page brief from `references/brief-template.md`. The brief is the contract for everything after it. Gate: the user approves or edits it.

## Stage 3: Script ▸

1. Offer three different openings (the first 15 seconds for long-form, the first 2 seconds for a Short). Each must state or show the payoff, not introduce the channel.
2. Write the script to the agreed length. Mark sections with target timestamps, on-screen visuals per beat, and any claim that needs a source. Check facts against the source material; flag what could not be verified instead of smoothing it over.
3. Estimate the runtime from the word count and the agreed narration pace, and say so.

Gate: the user approves the script. This is the cheapest place to change the video, so invite changes plainly.

## Stage 4: Production

Choose the engine in this order and tell the user which one is in use:

1. **A video-making skill or tool available in this session** (the default). Load it and follow its instructions, giving it the brief, the criteria card, the approved script, and the profile's look. Its own rules win over this skill's wherever they conflict.
2. **A production tool the profile names** (the user's own pipeline), run the way the profile describes.
3. **No engine available**: produce a production package instead: final script, shot or slide list with timings, narration text ready for recording or a voice tool, on-screen text, and an asset list. Say clearly that no video file was made, and continue from the finished file when the user brings it back.

When a file exists, check it against the criteria: duration, resolution, aspect ratio, audio present (use `ffprobe` when available). Record the real timeline of sections, because chapters are written from it. Deliver whatever the criteria list under deliverables, such as a source bundle.

## Stage 5: Thumbnail

Run the `thumbnail` skill with the brief's promise and the approved title direction.

## Stage 6: Packaging

Run the `packaging` skill: title options, description, chapters from the real timeline, tags, pinned comment, and `packaging.json`.

## Stage 7: Cold review ▸

Follow the cold review in the `packaging` skill: a reviewer that has seen only the titles and thumbnails picks the strongest pair. Gate: the user chooses the final title and thumbnail. Their choice wins over the reviewer's.

## Stage 8: Publish ▸

Run the `publish` skill. It uploads as private, sets every setting, and makes the video public or scheduled only after the user approves the exact publish card.

## Stage 9: Promotion

Run the launch plan in the `promote` skill and save it to the video folder. Tell the user when the first review of this video's numbers is worth doing (48 hours, then 7 days).

## Rules

- One gate, one question. Do not stack approvals for later stages into an earlier one.
- If the user says to proceed without stopping, still stop before anything goes public and before posting any comment.
- Never claim a stage is done when its output does not exist. `status.md` records what is real.
- Promise only what the video delivers. A stronger title is never a reason to change what the video claims.
