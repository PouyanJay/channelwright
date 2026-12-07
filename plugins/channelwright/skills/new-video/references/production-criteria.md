# Production criteria

The criteria card is the list of decisions a video maker needs before making anything. Users give these in their prompt, by naming a preset, by pasting or attaching their own criteria document, or by answering intake questions (`intake.md`). When a value is missing and not worth a question, propose one with a reason; the user corrects proposals faster than they fill blanks.

## The criteria card

Show it like this. The source column says where each value came from: said, answered (an intake question), source material, preset, profile, or suggested.

```markdown
| Criterion | Value | Source |
|---|---|---|
| Format | Long-form explainer, 16:9, 1080p | profile |
| Target length | 9 to 11 minutes | suggested: enough for three sections without padding |
| Style | Narrated animation with diagrams | said |
| Narration | AI voice (ElevenLabs, "Ava"), about 155 words per minute | answered |
| Structure | Hook 15 s, three sections, recap, one call to action | suggested |
| On-screen text | Sparse: one idea per frame | profile |
| Visual look | Dark background, one accent colour, drawn icons | profile |
| Music and sound | None under narration | suggested |
| Captions | Yes, from the script | suggested: improves accessibility and search |
| Language | English | profile |
| Depth | Assumes an ML engineer; define nothing basic | said |
| Accuracy bar | Every figure traceable to the source | said |
| Deliverables | Video file plus a bundle of slides, narration and metadata | said |
| Review points | Brief, script, final cut | suggested |
| Deadline | None | said |
```

## Suggested starting points

These are defaults to propose, not rules. Niche and audience override them, and the channel's own analytics override everything once there are enough videos to read.

| Format | Length | Shape |
|---|---|---|
| Long-form explainer | 8 to 12 min | One question answered. Hook within 15 s, two to four sections, short recap. |
| Deep dive or paper walkthrough | 20 to 40 min | Chapters every few minutes, a map of the video near the start, a recap per part. |
| Tutorial or screen walkthrough | 6 to 15 min | Show the finished result first, then the steps. One task per video. |
| Short | 30 to 50 s, 9:16 | One idea. Payoff visible in the first 2 s. Captions burned in. |
| News or reaction | 4 to 8 min | The news in the first sentence, then what it changes for the viewer. |

Other defaults worth proposing:

- Narration pace 150 to 160 words per minute for explanation, slower for dense material
- A cut, a new visual, or a new idea at least every 20 to 30 seconds in long-form
- One call to action, placed after the payoff, pointing at one next video
- Length follows content: propose the shortest length that covers the brief, and say what would be cut to go shorter

## Importing a user's criteria

When the user pastes or attaches criteria, or points to a past brief:

1. Map each statement to a row of the card. Keep their wording where it is specific.
2. Put anything that does not fit a row under "Other requirements" so nothing is dropped.
3. Point out conflicts instead of resolving them silently, for example a 40-minute limit next to "keep it snappy".
4. Save the result as `<workspace>/channelwright/presets/<name>.md` and offer to make it the profile's default preset.

A preset file is the card above plus a short "Other requirements" list. Presets are plain Markdown so the user can edit them by hand.

## When to ask and when to propose

Ask only what cannot be inferred and changes the whole video; `intake.md` lists the fields and the order. Propose everything else on the card in one go and let the user strike what is wrong. Every question offers concrete options; never ask the user to fill in a blank.
