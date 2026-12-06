# Publish settings

Every setting a video needs, where its value comes from, and whether channelwright sets it or the owner does in YouTube Studio.

## Set through channelwright

| Setting | Metadata key | Source of the value | Notes |
|---|---|---|---|
| Title | `title` | Packaging, chosen by the owner | 100 characters |
| Description | `description` | Packaging | 5000 characters, chapters inside it |
| Tags | `tags` | Packaging | 500 characters in total |
| Category | `categoryId` | Profile default | Common ids below |
| Video language | `defaultLanguage` | Profile | Language of title and description |
| Audio language | `defaultAudioLanguage` | Profile | Helps automatic captions |
| Visibility | `privacyStatus` | Always `private` at upload | Released in a separate, approved step |
| Schedule | `publishAt` | Owner | ISO time with zone; video stays private until then |
| Audience | `madeForKids` | **Owner declares, every time or by profile default** | Legally significant; never inferred |
| Altered or synthetic content | `containsSyntheticMedia` | **Owner declares** | See below |
| Embedding | `embeddable` | Default true | |
| Licence | `license` | Default `youtube` | `creativeCommon` lets others reuse the video |
| Public like count | `publicStatsViewable` | Default true | |
| Notify subscribers | `notifySubscribers` | Default true | Set false for back-catalogue uploads and re-uploads |
| Thumbnail | `--thumbnail` | Thumbnail skill | PNG or JPEG under 2 MB; phone-verified channel |
| Captions | `--captions`, `--captions-language` | From the script when narration matches it | `.srt` or `.vtt` |
| Playlist | `--playlist` | Profile's series | `cw playlists list` for ids; `cw playlists create` for a new one |

Common category ids: 1 Film and Animation, 10 Music, 20 Gaming, 22 People and Blogs, 24 Entertainment, 25 News and Politics, 26 Howto and Style, 27 Education, 28 Science and Technology.

## The two declarations

**Made for kids.** YouTube requires every video to be marked as made for kids or not. It changes features (comments, notifications, personalised ads are turned off on kids' content) and is a legal statement by the owner. Ask once, store the usual answer in the profile, and confirm it on the publish card.

**Altered or synthetic content.** YouTube requires disclosure when a video contains realistic content that was meaningfully altered or generated, such as a real person appearing to say or do something they did not, altered footage of a real event or place, or a realistic scene that did not happen. It does not require disclosure for clearly unrealistic content, animation, colour or beauty filters, or for using AI to help write a script or generate ideas. When the answer is yes, YouTube adds a label for viewers.

For channels that produce videos with generated narration or generated visuals, this question matters on every upload. State what in this video was generated and let the owner decide. If unsure, disclosing is the safe choice and carries no penalty.

## Captions from a script

When the narration follows the script closely, build an `.srt` from the script and the real timeline:

```
1
00:00:00,000 --> 00:00:03,200
First spoken line, at most two lines of about 42 characters.

2
00:00:03,200 --> 00:00:06,900
Next line.
```

Timings must come from the finished audio. When exact timings are not available, skip the upload and let YouTube's automatic captions run, or upload as a draft with `cw captions <id> <file> --language <code> --draft` for the owner to adjust in Studio. Badly timed captions are worse than automatic ones.

## Scheduling

- `publishAt` needs a time zone. Convert the owner's local time explicitly and show both on the publish card.
- Use the profile's usual release slot unless the owner says otherwise. With analytics available, check when the channel's viewers are active before proposing a new slot.
- A scheduled video is private until the moment it publishes. Changing it to public earlier cancels the schedule.

## Done by the owner in YouTube Studio

The YouTube API does not offer these, or they involve money or policy decisions that belong to the owner. List the relevant ones after every upload.

| Item | Why it matters |
|---|---|
| End screen | Sends the viewer to the next video in the last 5 to 20 seconds |
| Cards | Links to a related video at the moment it is mentioned |
| Thumbnail test ("Test and compare") | Lets YouTube pick the stronger of up to three thumbnails |
| Monetisation and ad placement | Revenue and suitability self-rating |
| Paid promotion declaration | Required when the video contains sponsorship or product placement |
| Premiere | A scheduled first viewing with live chat |
| Comment settings | Held for review, off, or on |
| Pinned comment and hearts | Post and pin the comment drafted in packaging |
| Subtitles for other languages, dubbing | Reach beyond the first language |
| Channel page changes | Featured video, sections, banner |

If the owner asks Claude to do one of these in their browser, that is a separate, slower path outside this plugin and each change still needs their confirmation.
