---
name: thumbnail
description: Designs and produces YouTube thumbnails. Use when the user asks to "make a thumbnail", "generate the thumbnail image", "design the video cover", "thumbnail options", or when a channelwright video reaches the thumbnail stage. Picks the lowest-friction image source available (an image tool in the session, GPT Image through an OpenAI API key, a hand-off prompt for ChatGPT or any other image tool, a designed SVG, or a frame from the video), then fits the result to YouTube's spec and checks it at feed size, with previews shown inline.
---

# Thumbnails

A thumbnail has one job: make the right viewer stop, at the size of a postage stamp, next to nine others. Decide the idea first and the pixels second.

Every action goes through the channelwright tools from the plugin's MCP server, named in backticks below, such as `status` or `upload_video`. If those tools are not available in this session, use the command-line fallback in the `cli` skill, which maps each tool to a `cw` command.

## 1. Inputs

- The video's promise and working title, from the brief or the user
- The profile's Look section, if a profile exists
- Anything the user supplied: a photo, a screenshot, a logo of their own, a rough idea

## 2. Three concepts before any image

Write three concepts that differ in idea, not in colour. Each concept is four lines:

- **Focal subject**: the one thing the eye lands on
- **Words**: zero to four, large. They complete the title; they never repeat it
- **Tension**: the question, contrast or stake the picture sets up
- **Composition**: where the subject and words sit, and what the background does

Read `references/design-rules.md` first. Show the three concepts and let the user pick or redirect with the question tool: one option per concept, your pick first with "(Recommended)", plus "Make all three". If the user is not there to ask, produce all three.

## 3. Choose the image source

Call `status` and take the first of these that is available. This order is by least effort for the user. Tell them which one is in use and that the others exist.

| Order | Source | Available when | User effort |
|---|---|---|---|
| 1 | An image-generation tool already in this session | Such a tool is listed | None |
| 2 | GPT Image through the API | `ai_thumbnails` is true | None once the key is set |
| 3 | Designed thumbnail (SVG rendered locally) | `designed_thumbnails` is true | None |
| 4 | Hand-off: a prompt the user runs in ChatGPT or any image tool | Always | One paste, one upload |
| 5 | Frame from the video | ffmpeg present and a video file exists | None |

When nothing generative is set up, do not stall: make the designed version now (3) and offer the hand-off prompt (4) alongside it for concepts that need photographic or painterly art. `references/providers.md` has the commands, the prompt templates, and how to combine sources.

If the user asks for a specific source, use it. If they ask for one that is not set up, say what it needs in one sentence, offer to open the connect page (`connect_services`) to add it, and otherwise use the nearest available one.

## 4. Produce

For each chosen concept:

1. Get the art from the source. Ask AI sources for art with **no text**; exact words are added in the next step so they stay sharp and on-brand.
2. Compose words and accents as an SVG over the art and render it with `render_svg`. Skip this when the concept has no words.
3. Fit to spec with `fit_thumbnail`: 1280x720 under 2 MB. Both tools show the result inline, so look at it.

Save into `videos/<slug>/thumbnails/` as `thumb-a.png`, `thumb-b.png`, `thumb-c.png`, keeping source art beside them.

## 5. Check at feed size

Call `preview_sheet` with the three thumbnails and look at the sheet it shows inline. For each thumbnail, at the small size, on both backgrounds:

- Can the subject be named in one second?
- Can every word be read? If not, cut words or enlarge them.
- Does it still read with the bottom-right corner covered? The duration badge sits there.
- Would it be mistaken for another channel's video? Then it is not distinctive enough.

Fix what fails and run the sheet again. Do not hand over a thumbnail that fails at the small size.

## 6. Hand over

Show the thumbnails with one line each on the idea behind it, and give a recommendation with the reason. The final pick is the user's. When packaging exists, the cold review in the `packaging` skill judges titles and thumbnails together.

Mention once, when relevant: YouTube Studio can test up to three thumbnails against each other on a published video. That is done in Studio by the owner; this plugin does not automate it.

## Boundaries

- No real person's face or likeness unless it is the user or someone who agreed. No celebrity look-alikes.
- No other company's logo, character, or branded artwork, and no copy of another channel's thumbnail.
- Nothing the video does not deliver: no fake numbers, fake reactions, or implied events. YouTube removes misleading thumbnails and viewers punish them faster.
- When AI art shows something realistic that did not happen, tell the user this bears on the altered-content declaration at publish time.
