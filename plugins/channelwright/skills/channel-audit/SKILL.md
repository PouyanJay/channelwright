---
name: channel-audit
description: Audits the user's YouTube channel against reference channels they choose and returns a ranked list of fixes. Use when the user asks to "audit my channel", "compare my channel to top channels", "make my channel look professional", "what are the best channels doing that I am not", "benchmark my channel", or "channel strategy review". Reads public data for every channel plus the user's own analytics, scores a rubric with evidence, and writes a 30-day plan.
---

# Channel audit

Find the gap between this channel and the ones its owner admires, then turn the gap into a short list of changes ordered by effect for effort. The aim is to learn the patterns behind strong channels, not to imitate their surface.

`cw` means `python3 "${CLAUDE_SKILL_DIR}/../cli/scripts/cw.py"` (see the `cli` skill).

## 1. Scope

- **The channel**: the signed-in one. Any sign-in works for the public parts; analytics access adds retention and traffic.
- **Reference channels**: three to five, from the profile or asked for now. Push for at least one that is only a step or two ahead (same niche, a few times the size) alongside the famous ones: its methods are the ones that transfer. If the owner has none in mind, propose candidates from what you know of the niche and let them choose; do not audit against channels they did not pick.
- **Question**: what the owner most wants to know. Default: "what should I change in the next 30 days".

Not signed in? The audit can still run on what the owner pastes or attaches, and the channel pages they describe. Say that the numbers will be thinner.

## 2. Collect

For the owner's channel and each reference channel:

call `get_channel` and `list_videos` (with `max` 50) using the channel's `handle`; leave out the handle for the owner's own. For the owner only, when available, call `analytics_report` three times with `days` 90: reports `channel`, `videos` and `traffic`.

These are channelwright tools. Without them, the `cli` skill has the command-line fallback.

Fifty videos per channel costs about three quota units, so five channels is well within a day's allowance.

Look at thumbnails, not just numbers: open the `thumbnail` URLs of each channel's ten most-viewed and ten most recent videos to see the visual system. View them for analysis only; do not download, republish, or reuse them.

Derive per channel: uploads per month and how regular they are; median views per video; the outliers (videos at three or more times the channel's median) and what they have in common; typical length; title patterns; how consistent the thumbnails are.

## 3. Score

Use `references/rubric.md`: seven dimensions, each scored 1 to 5 for the owner's channel with the evidence stated, and one line on what the strongest reference channel does on that dimension. Where evidence is missing, write "not assessed" instead of guessing.

## 4. Report

Create a document the owner will keep, as a file in the workspace or a shareable document when the session offers one. Structure:

1. **The headline**: the one or two gaps that matter most, in three sentences
2. **Scorecard**: the seven dimensions, score, evidence, what the best reference does
3. **What the references have in common**: the patterns, each with two or three examples
4. **What this channel already does well**: keep doing it
5. **Fix list**: each fix with why, the evidence, effort (minutes, hours, days), and who does it (channelwright, or the owner in Studio). Ordered by effect for effort
6. **30-day plan**: week by week, sized to the cadence in the profile
7. **What was not assessed** and what would be needed to assess it

Lead with numbers drawn from the data and show the comparison plainly. Charts help when there are enough videos to plot: views per video over time against the channel median, and upload cadence per channel.

## 5. Act

Offer to start on the top fixes, each through the skill that owns it and each with its own approval:

- Titles and thumbnails of specific videos: `packaging` and `thumbnail`, applied with `publish`
- Playlists and series: `create_playlist` and `add_to_playlist`
- A written look for the channel: update the profile's Look section
- Channel page items (banner, featured video, sections, About text): draft the text and specification here; the owner applies them in Studio

Save the scorecard to `<workspace>/channelwright/audits/<date>.md` so the next audit can show movement.

## Rules

- Borrow structure, never content. No copying a reference channel's titles, thumbnail layouts, branding, catchphrases or series names. Describe the pattern, then build the owner's own version.
- Size differences explain a lot. A large channel's view counts reflect years of audience; compare ratios and habits, not totals.
- Be straight about uncertainty: public data shows what a channel publishes and roughly how it is received, not its click-through or retention.
- No promises. An audit shows where the odds improve; it does not guarantee growth.
