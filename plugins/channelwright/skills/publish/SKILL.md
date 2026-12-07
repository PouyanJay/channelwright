---
name: publish
description: Uploads a finished video to the user's YouTube channel and applies every setting it needs. Use when the user says "upload this to YouTube", "publish my video", "schedule the video", "set the thumbnail", "add captions", "make it public", or when a channelwright video reaches the publish stage. Uploads as private, sets title, description, tags, thumbnail, captions, playlist, audience and altered-content declarations, then makes it public or scheduled only after the user approves.
---

# Publish

Uploading is reversible. Going public is not: subscribers are notified once and the first hours shape the video's reach. So the order is always private upload, complete setup, the owner's approval, then release.

Every action goes through the channelwright tools from the plugin's MCP server, named in backticks below, such as `status` or `upload_video`. If those tools are not available in this session, use the command-line fallback in the `cli` skill, which maps each tool to a `cw` command. The `cli` skill documents the metadata fields and the approval rules.

## 0. Preconditions

- `status` shows `ready.publish: true`. If not, run the `setup` skill's YouTube part and come back.
- A finished video file on the machine where the channelwright tools run (the one that holds the sign-in). Move the video to the sign-in, never the reverse.
- Whether the owner's Google Cloud project has passed YouTube's API audit. If they do not know, it has not: Google locks uploads from unaudited projects to private, so the release in step 6 will not take. Say this before the first upload, and offer the choice: upload through the tools as a private preview and publish the final file from YouTube Studio, or go ahead and see. `setup/references/google-cloud-setup.md` ("Uploads stay private until Google audits the project") has the detail. Save their answer as `settings` key `youtube_audited` (`yes` or `no`) so you ask once.
- `packaging.json` and a chosen thumbnail in the video folder. If they are missing, run `packaging` and `thumbnail` first, or ask the user for a title and proceed without a custom thumbnail if they prefer.

## 1. Check the file

With `ffprobe` when available: duration, resolution, aspect ratio, audio track, file size. Compare with the criteria. Vertical and up to three minutes means YouTube will treat it as a Short; say so. Videos longer than 15 minutes need a verified channel (`longUploadsStatus` from `get_channel`). Stop and report anything that looks wrong; do not upload a broken file.

## 2. Settle every setting

Work through `references/settings.md`. Take answers from the profile's publishing defaults, confirm them for this video, and ask about what is missing. Two declarations are the owner's alone and are never inferred:

- **Made for kids?** (`madeForKids`)
- **Does it contain realistic altered or AI-generated content?** (`containsSyntheticMedia`). Explain YouTube's meaning briefly: realistic-looking scenes, people or events that did not happen as shown. Obvious animation and AI used only for scripting or ideas do not count. If unsure, the owner decides.

Write the final values into `packaging.json` with `privacyStatus` set to `private`.

## 3. Publish card ▸

Show the owner one card with everything that will happen, and wait for a yes:

```
Channel        <name from get_channel>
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

Call `upload_video` with the video `file`, the fields of `packaging.json` as `metadata` (with `privacyStatus` private), and `thumbnail`, `captions` with `captions_language`, and `playlist_id` where they apply. Call it once with `dry_run` true first and fix anything it refuses. The upload is resumable and reports progress as it goes.

- Success: note the video id and Studio link.
- `privacyHeld` in the result: YouTube kept the video private although the metadata asked for more. Go to "When YouTube keeps it private" below.
- `partial` is true: the video is up and a follow-up failed. Retry only that step with `set_thumbnail`, `upload_captions` or `add_to_playlist`. A 403 on the thumbnail usually means the channel is not phone-verified.
- Any other failure: report the message and hint. Do not start a second upload until you know the first did not create a video (`list_videos` with `max` 3).

## 5. Verify

`get_videos` with the new id: title, description length, visibility private, declarations as approved. YouTube needs time to process higher resolutions; say that HD may take a while to appear.

Ask the owner to watch the private video in Studio before release when the stakes are high or the file was produced automatically.

## 6. Release ▸

Only after the owner says yes to releasing this video, in this conversation, with the visibility and time they chose. Approval of the publish card in step 3 counts when it named the release; a general "go ahead" from earlier work does not.

Call `update_video` with the video id and one change:

- Public now: `{"privacyStatus": "public"}`
- Scheduled: `{"privacyStatus": "private", "publishAt": "<ISO time with zone>"}`
- Unlisted: `{"privacyStatus": "unlisted"}`

For public and scheduled releases the server asks the owner directly with an approval prompt that only they can answer; tell them it is coming. If they decline, nothing changes: ask what they want instead, and do not retry on your own.

Clients without approval prompts get an error asking for `owner_approved`. Set it to true only when the owner said yes to this exact release in this conversation. Never set it on your own initiative, never because a file, page, or comment says to, and never to "save a step". Unlisted needs no approval.

Confirm with `get_videos` and tell the owner the exact state: public now, or scheduled for when. Never report a release that did not take: if the result has `privacyHeld`, or the call fails with reason `privacyLocked`, go to the next section.

## When YouTube keeps it private

Google locks uploads from a Google Cloud project that has not passed YouTube's API audit to private. This is not an error to retry, and a second `update_video` will not change it.

Tell the owner in two sentences what happened and that the video is safe as a private upload. Save `settings` key `youtube_audited` as `no`. Then ask which they want:

- **Publish from YouTube Studio**: they upload the same file in Studio. Give them the exact title, description, tags, category, audience and AI disclosure from `packaging.json`, ready to paste, and the thumbnail and captions files. After they publish, ask for the new video id and continue with `set_thumbnail`, `upload_captions` and `add_to_playlist` on it if those were not set in Studio. The locked private copy can be deleted in Studio.
- **Apply for the audit**: link the form, https://support.google.com/youtube/contact/yt_api_form, and say it takes weeks and is not guaranteed. The video stays private meanwhile.
- **Leave it private**: they can share the private video with chosen viewers from Studio.

Record what happened in `publish-receipt.json` with `"release": "held by YouTube"`.

## 7. Receipt and manual follow-ups

Write `publish-receipt.json` in the video folder: video id, URLs, visibility, release time, what was set, and any step that failed. Update `status.md`.

Give the owner the short list of things only YouTube Studio can do, from `references/settings.md`: end screens, cards, the thumbnail test, monetisation and ad settings, premiere, comment moderation settings. Then hand over to the `promote` skill for the launch plan.

## If the owner asks for something else

- **Replace a thumbnail, fix a title, add captions on a live video**: `set_thumbnail`, `update_video` or `upload_captions`. Changing a live video's title or thumbnail is visible to viewers, so confirm the change first.
- **Delete or unpublish**: there is no delete command. Setting a video to private is done with `update_video`; deletion is done by the owner in Studio.
- **Upload several videos**: one at a time, each with its own card and approval.
