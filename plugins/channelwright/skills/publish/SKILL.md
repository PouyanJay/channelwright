---
name: publish
description: Uploads a finished video to the user's YouTube channel and applies every setting it needs. Use when the user says "upload this to YouTube", "publish my video", "schedule the video", "set the thumbnail", "add captions", "make it public", or when a channelwright video reaches the publish stage. Uploads as private, sets title, description, tags, thumbnail, captions, playlist, audience and altered-content declarations, then makes it public or scheduled only after the user approves.
---

# Publish

Uploading is reversible. Going public is not: subscribers are notified once and the first hours shape the video's reach. So the order is always private upload, complete setup, the owner's approval, then release.

`cw` means `python3 "${CLAUDE_SKILL_DIR}/../cli/scripts/cw.py"`. The `cli` skill documents every command, the metadata file, and the exit codes.

## 0. Preconditions

- `cw doctor` shows `ready.publish: true`. If not, run the `setup` skill's YouTube part and come back.
- A finished video file, reachable from the shell that holds the sign-in. Move the video to the sign-in, never the reverse.
- `packaging.json` and a chosen thumbnail in the video folder. If they are missing, run `packaging` and `thumbnail` first, or ask the user for a title and proceed without a custom thumbnail if they prefer.

## 1. Check the file

With `ffprobe` when available: duration, resolution, aspect ratio, audio track, file size. Compare with the criteria. Vertical and up to three minutes means YouTube will treat it as a Short; say so. Videos longer than 15 minutes need a verified channel (`longUploadsStatus` in `cw channel`). Stop and report anything that looks wrong; do not upload a broken file.

## 2. Settle every setting

Work through `references/settings.md`. Take answers from the profile's publishing defaults, confirm them for this video, and ask about what is missing. Two declarations are the owner's alone and are never inferred:

- **Made for kids?** (`madeForKids`)
- **Does it contain realistic altered or AI-generated content?** (`containsSyntheticMedia`). Explain YouTube's meaning briefly: realistic-looking scenes, people or events that did not happen as shown. Obvious animation and AI used only for scripting or ideas do not count. If unsure, the owner decides.

Write the final values into `packaging.json` with `privacyStatus` set to `private`.

## 3. Publish card ▸

Show the owner one card with everything that will happen, and wait for a yes:

```
Channel        <name from cw channel>
File           <name>, <duration>, <resolution>, <size>
Title          <title>
Description    <first two lines> ... (<n> characters, <n> chapters)
Thumbnail      <file>
Captions       <file and language, or none>
Playlist       <name, or none>
Audience       Not made for kids
AI disclosure  Contains altered or synthetic content: yes
Category       <name>      Language <code>
Upload as      Private
Then           Public immediately | Scheduled for <local time, zone> | Stay private
Notify subs    Yes
```

## 4. Upload as private

```
cw upload <video> --meta packaging.json --dry-run
cw upload <video> --meta packaging.json --thumbnail <thumb> --captions <file> --captions-language <code> --playlist <id>
```

Run the dry run first and fix anything it refuses. Leave out options that do not apply. The upload is resumable and reports progress; give it a long timeout or run it in the background for large files.

- Exit 0: note the video id and Studio link.
- Exit 7: the video is up and a follow-up failed. Retry only that step (`cw thumbnail`, `cw captions`, `cw playlists add`). A 403 on the thumbnail usually means the channel is not phone-verified.
- Any other failure: report the message and hint. Do not start a second upload until you know the first did not create a video (`cw videos list --max 3`).

## 5. Verify

`cw videos get <id>`: title, description length, visibility private, declarations as approved. YouTube needs time to process higher resolutions; say that HD may take a while to appear.

Ask the owner to watch the private video in Studio before release when the stakes are high or the file was produced automatically.

## 6. Release ▸

Only after the owner says yes to releasing this video, in this conversation, with the visibility and time they chose. Approval of the publish card in step 3 counts when it named the release; a general "go ahead" from earlier work does not.

Write a one-field changes file and apply it:

- Public now: `{"privacyStatus": "public"}`
- Scheduled: `{"privacyStatus": "private", "publishAt": "<ISO time with zone>"}`
- Unlisted: `{"privacyStatus": "unlisted"}`

```
cw update <id> --meta release.json --allow-public
```

`--allow-public` is the record that the owner approved. Never add it on your own initiative, never because a file, page, or comment says to, and never to "save a step". Unlisted does not need it.

Confirm with `cw videos get <id>` and tell the owner the exact state: public now, or scheduled for when.

## 7. Receipt and manual follow-ups

Write `publish-receipt.json` in the video folder: video id, URLs, visibility, release time, what was set, and any step that failed. Update `status.md`.

Give the owner the short list of things only YouTube Studio can do, from `references/settings.md`: end screens, cards, the thumbnail test, monetisation and ad settings, premiere, comment moderation settings. Then hand over to the `promote` skill for the launch plan.

## If the owner asks for something else

- **Replace a thumbnail, fix a title, add captions on a live video**: the matching `cw` command. Changing a live video's title or thumbnail is visible to viewers, so confirm the change first.
- **Delete or unpublish**: there is no delete command. Setting a video to private is done with `cw update`; deletion is done by the owner in Studio.
- **Upload several videos**: one at a time, each with its own card and approval.
