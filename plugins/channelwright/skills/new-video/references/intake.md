# Intake: from a prompt to a production card

The user describes a video in their own words. Intake turns that into every decision a video maker needs, asking only for what matters and cannot be inferred.

## 1. Extract

Read the prompt, attachments, links and any repository or document it points to. Fill this table silently. For each field note the value and where it came from: **said** (the user's words), **source** (the material), **profile**, **preset**, or **inferred**.

| Field | What it decides | Ask if missing? |
|---|---|---|
| Subject | What the video is about: a product, idea, paper, event | Always (rarely missing) |
| Angle | The one claim or question the video answers | Yes, when two or more angles are plausible |
| Goal | What the video is for: explain, sell, teach, announce, entertain | Yes, unless obvious |
| Viewer | Who should click, and what they already know | Yes, unless the profile says |
| Payoff | What the viewer can do or understand afterwards | Infer from goal and viewer |
| Format | Long-form, Short, or both | Yes, unless said or the profile has one format |
| Length | Target runtime | Propose from format and depth |
| Style | Narrated animation, screen walkthrough, slides, talking head, b-roll montage | Yes |
| Narration | AI voice (which), the user's own voice, or none | Yes, unless the profile or settings decide it |
| Tone | How it sounds | From the profile; ask only without one |
| Look | Colours, type, visual signature | From the profile; propose otherwise |
| Key points | The three to five things the video must cover | Infer from the source; show for correction |
| Must avoid | Claims, competitors, words, topics to stay away from | Infer; ask only for sensitive subjects |
| Call to action | The one thing to do after watching | Yes, when the goal is to sell or grow |
| Thumbnail direction | The image idea | Propose later in the thumbnail stage |
| Release | Private draft, scheduled, or public after approval | Yes |
| Language | Spoken and caption language | From the profile |
| Deadline | When it must be live | Only if the user hinted at timing |

## 2. Ask

Pick the questions from the fields still missing, in this priority: goal, viewer, format and length, style, narration, call to action, release, angle. Ask the most important four in one call of the question tool; if any of the rest still matter, a second call with up to four more. Never more than two calls.

Each question:

- states the decision in plain words ("Who is this video for?")
- has a short header such as "Viewer", "Format", "Style", "Voice", "CTA", "Release"
- offers two to four options that are real candidates for this video, the best one first with "(Recommended)"
- gives each option a one-line description of what it means for the video

Examples for a product video about an app:

- **Goal**: "Get new users to try it (Recommended)" / "Explain how it works to existing users" / "Announce a launch or new feature"
- **Format**: "Long-form 3 to 5 min (Recommended)" / "Short, 45 s vertical" / "Both: one long video and one Short cut from it"
- **Style**: "Narrated walkthrough of the real app (Recommended)" / "Animated explainer with diagrams" / "Slides with narration"
- **Voice**: one option per suitable saved or listed voice, then "I'll record it myself", then "No narration, text on screen"
- **Release**: "Private draft I review first (Recommended)" / "Schedule it" / "Public as soon as I approve"

Use `multiSelect` only where several answers combine, such as deliverables.

## 3. Confirm once

Show the production card (the criteria card in `production-criteria.md`, plus the key points and call to action). Mark each row with its source so the user sees what was assumed. Then one last question with the question tool:

- "Start production (Recommended)": begin the brief
- "Change something": they say what, you update the card, and ask again

Save the agreed card as `criteria.md` in the video folder. If the user asked for a reusable preset, also save it to `channelwright/presets/`.

## When to skip questions

- The user says to use defaults, skip questions, or "just make it": show the card and start without asking.
- The user named a preset that covers the missing fields: use it and only confirm.
- Never skip the questions that only the owner can answer when they become due at publish time: made for kids and the altered or synthetic content declaration.
