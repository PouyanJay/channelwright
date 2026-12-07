# Thumbnail sources

Five ways to get the picture. They combine: AI art for the background, a designed layer for the words, a frame of the video for proof.

`cw` means `python3 "${CLAUDE_SKILL_DIR}/../cli/scripts/cw.py"`.

## 1. An image tool already in the session

If this session lists an image-generation tool or connector, use it with the art prompt below and save the result into the video's `thumbnails/` folder. Then continue with compose and fit.

## 2. GPT Image through the OpenAI API

Available when `cw doctor` reports `ai_thumbnails: true`: an OpenAI key was saved on the connect page (`cw connect`) or `OPENAI_API_KEY` is set in the environment of the shell that runs `cw`.

```
cw image generate --prompt-file art-prompt.txt --out videos/<slug>/thumbnails/art --count 3
```

- Default model: `gpt-image-2.6-sunburst`. Override with `--model` or `CHANNELWRIGHT_IMAGE_MODEL`, for example `gpt-image-2.6-flare`.
- Default size `1536x1024`, which `cw image fit` crops to 16:9. Default quality `medium`; use `--quality high` for the final pick and `low` for quick exploration.
- Each image is billed to the user's OpenAI account. Say how many images a command will create before running it, and keep exploration batches small.
- OpenAI may require organisation verification before image models work on a new account. If the API answers with a verification error, relay it and switch to another source.

Adding the key is the user's job: they paste it on the connect page (`cw connect`), which checks it with OpenAI and saves it where only their user account can read it, or they set `OPENAI_API_KEY` themselves. Never ask for the key in chat, never write it to a file yourself, never echo it.

A ChatGPT subscription does not include an API key. Users with a subscription and no key use the hand-off below.

## 3. Designed thumbnail (no account needed)

Compose the whole thumbnail as an SVG and render it locally. Best for diagrams, bold type, abstract shapes, and any channel with a graphic house style. It costs nothing and is exactly reproducible.

```
cw image render-svg thumb-a.svg thumb-a.png
```

SVG rules that keep renders predictable:

- Root element: `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1280 720">`, with a full-size background rectangle.
- Fonts differ between machines. Use a weight of 800 or 900 and a fallback list such as `font-family="Inter, 'Helvetica Neue', Arial, sans-serif"`. For exact lettering, convert the words to paths or use a font the user supplies.
- Text at least 110 px tall for two words, 80 px for four. Add a dark stroke or a soft shadow behind light text.
- Keep everything important inside a 60 px margin, and out of the bottom-right 220x90 px.
- To place words over AI art or a video frame, embed it: `<image href="art/art-01.png" width="1280" height="720" preserveAspectRatio="xMidYMid slice"/>`, with the path relative to the SVG file.

## 4. Hand-off prompt (works with any image tool the user has)

When no generator is available here, write the prompt and let the user run it where they already have access, such as ChatGPT. Give them this, filled in:

```
Create a 16:9 landscape image for a YouTube thumbnail background.

Subject: <the focal subject, concrete and singular>
Setting and background: <simple, low detail, darker or lighter than the subject>
Composition: subject on the <left/right> third, large; leave the <opposite> half
  clean and uncluttered for text I will add later.
Style: <photographic / 3D render / flat illustration / painterly>, <lighting>,
  <two or three colours, naming the accent colour>
Mood: <one word>
Do not include any text, letters, numbers, logos, watermarks, or UI.
Do not depict real, identifiable people.
```

Then tell the user, in one short message: paste this into the image tool, download the result, and attach it here or drop it in the video's `thumbnails/` folder. When it arrives, continue with compose and fit. Do not operate the user's ChatGPT or other accounts for them to do this.

## 5. Frame from the video

For proof-style thumbnails: a real result, a real screen, a real moment.

```
cw image frame videos/<slug>/video.mp4 --at 00:03:12 videos/<slug>/thumbnails/art/frame.png
```

Pick a frame with one clear subject and little motion blur. Crop tighter than feels natural, then add words with a designed layer.

## The art prompt

Use the same structure for sources 1 and 2 as for the hand-off. What makes thumbnail art different from a nice picture:

- One subject, big, off-centre. Everything else is background.
- Empty space is a feature: it is where the words go.
- High contrast between subject and background, in brightness and in colour.
- Two or three colours. Take them from the profile's Look section when it has one.
- No text in the art. Models can render text, but the words will change after the art is approved, and a designed layer keeps them sharp and consistent across videos.

Ask for three variations that differ in composition, not three near-duplicates.

## Finishing every source

```
cw image fit <final.png> videos/<slug>/thumbnails/thumb-a.png
cw image sheet videos/<slug>/thumbnails/sheet.png thumb-a.png thumb-b.png thumb-c.png
```

`fit` crops to 16:9, resizes to 1280x720, and keeps the file under 2 MB, switching from PNG to JPEG when needed. Use the file name it reports. `sheet` needs Pillow; without it, view each thumbnail scaled down to about 170 px wide by any other means.
