---
name: packaging
description: Writes the title, description, chapters, tags, and pinned comment for a YouTube video, and runs a cold review of title and thumbnail pairs. Use when the user asks to "write the title and description", "YouTube title ideas", "write the description", "add chapters", "tags for my video", "improve this title", or when a channelwright video reaches the packaging stage.
---

# Packaging: title, description, chapters, tags

Packaging decides whether the video gets watched at all. Write it from the video that exists, not the one that was planned.

`cw` means `python3 "${CLAUDE_SKILL_DIR}/../cli/scripts/cw.py"` (see the `cli` skill).

## Inputs

- The brief's promise and "why they click" line
- The final script or, better, the finished video's real section timeline
- The profile: voice, words to avoid, standard links, publishing defaults
- The chosen thumbnail direction, if one exists

If the video is already on YouTube and the user wants it improved, read it first with `get_videos` and, when signed in with analytics access, `analytics_report` (report `videos`, with its `video_id`). These are channelwright tools; the `cli` skill has the fallback when they are not available.

## 1. Titles

Write six to eight candidates across at least four of the patterns in `references/patterns.md`. For each, give the character count. Rules:

- The first 50 characters carry the meaning. Longer titles are cut off on phones; 100 is YouTube's hard limit.
- Put the words a viewer would search for near the front, in natural order.
- Specific beats grand: a number, a named thing, a concrete outcome.
- The title and the thumbnail words must not repeat each other.
- In the channel's voice, without any word the profile bans.
- Every claim in the title is delivered by the video, early.

Mark a recommended title and say why in one line.

## 2. Description

Build it from `references/patterns.md`:

- **First two lines** (about 150 characters): the payoff restated with the main search phrase. This is all most viewers see.
- **Body**: two to four sentences on what the video covers and for whom.
- **Chapters**: from the real timeline. First timestamp `00:00`, at least three chapters, each at least 10 seconds long, in ascending order. Chapter names say what the viewer gets, not "Part 2".
- **Links**: the profile's standard links and anything cited in the video. Label each.
- **Credits and disclosures**: sources, music, sponsorship, and a plain note when visuals or voice are AI-generated.
- **Hashtags**: zero to three at the very end.

No angle brackets anywhere; YouTube rejects them. Stay under 5000 characters.

## 3. Tags, category, language

- Five to fifteen tags: the exact topic, close variants, the series name, common misspellings of a named thing. Total under 500 characters. Tags matter little; do not agonise.
- Category and languages from the profile's publishing defaults.

## 4. Pinned comment

Draft one comment that starts a conversation: a specific question about the viewer's own experience, or the one link they are most likely to want. Not a repeat of the description. It is posted by the owner, or through the `promote` skill with their approval.

## 5. Save

Write two files into the video folder:

- `packaging.md`: everything above, readable, with the alternatives kept.
- `packaging.json`: the chosen values in the metadata format the `cli` skill documents, with `privacyStatus` set to `private`. Leave `madeForKids` and `containsSyntheticMedia` out unless the user has answered them; the `publish` skill asks.

## 6. Cold review

Judge titles and thumbnails together, by someone who has not seen the video.

1. Prepare only this: the candidate titles, the thumbnail image paths, and one line naming the audience. Nothing from the brief or script.
2. Give it to a fresh reviewer:
   - If the `packaging-critic` agent from this plugin is available, delegate to it.
   - Otherwise, if this session can start a sub-agent, start one with `references/critic-brief.md` as its instructions.
   - Otherwise do the review yourself as a separate pass, following `references/critic-brief.md` strictly and using only the prepared material.
3. Show the user the reviewer's ranking next to your own recommendation, including where they disagree.

The user chooses. Update `packaging.json` with the chosen title and note the chosen thumbnail in `status.md`.

## Not done here

End screens, cards and the Studio thumbnail test are set in YouTube Studio by the owner. List them as manual follow-ups; the `publish` skill carries that list.
