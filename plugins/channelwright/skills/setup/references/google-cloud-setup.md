# Connect YouTube with your own Google Cloud project

channelwright signs in to YouTube through an OAuth client that the channel owner creates in their own Google Cloud project. Nothing is shared between users of this plugin, and no service sits between the owner and Google.

Cost: none. The YouTube Data API and the YouTube Analytics API are free within a daily quota, and no billing account is required.

The connect page (the `connect_services` tool) shows these steps with an Open button for each console page and takes the downloaded file directly, so most owners never need this document. It is the detail behind each step, the command-line fallback, and the troubleshooting table.

Google renames console pages from time to time. If a label below is missing, look for the nearest equivalent rather than stopping.

## One-time steps in Google Cloud Console

The channel owner does these at https://console.cloud.google.com, signed in to the Google account that owns the channel.

1. **Create a project.** Project picker at the top, then New project. Any name, for example "channelwright".
2. **Enable two APIs.** APIs and Services, Library. Enable "YouTube Data API v3" and "YouTube Analytics API".
3. **Configure the consent screen.** Google Auth Platform (older consoles: OAuth consent screen), Get started. App name: anything. Support email: the owner's. Audience: External. Contact email: the owner's. Finish.
4. **Publish the app.** Google Auth Platform, Audience, Publish app, so the status reads "In production".
   - Why: while an app is in "Testing", Google expires its sign-ins after seven days, and channelwright would ask to sign in again every week.
   - Verification is not needed for personal use. Google shows an "unverified app" warning during sign-in instead; see step 7.
5. **Create the OAuth client.** Google Auth Platform, Clients, Create client. Application type: **Desktop app**. Create, then Download JSON.
6. **Keep the file private.** It identifies the owner's project. Do not commit it, post it, or paste its contents anywhere.

## Sign in

7. On the connect page: drop the downloaded JSON on the YouTube card, then press "Sign in with Google". Without the connect page, run this where the owner's browser is:

   ```
   cw auth login --client-file <path to the downloaded JSON>
   ```

   A browser tab opens. The owner picks the Google account, and the channel if asked. On the "Google hasn't verified this app" page they choose Advanced, then "Go to <app name>". That warning appears because the app is their own and unverified, which is expected here. Then Allow.

   The tool copies the client file into its private config folder, so the downloaded copy can be deleted afterwards.

8. Check it: `cw channel` should name the right channel.

## What the sign-in grants

| Scope set | Google's wording on the consent screen | Used for |
|---|---|---|
| `full` (default) | See, edit, and permanently delete your YouTube videos, ratings, comments and captions; view YouTube Analytics reports | Upload, update, thumbnails, captions, playlists, comment replies, analytics |
| `publish` | Manage your YouTube account | Upload, update, thumbnails, playlists |
| `readonly` | View your YouTube account; view YouTube Analytics reports | Audits and reviews only |

Choose a narrower set with `cw auth login --scopes publish` or `--scopes readonly`. channelwright has no command that deletes anything, whichever set is granted.

## Machines without a browser (device flow)

Use this only when the shell that runs `cw` cannot open a browser, such as a cloud session that is not linked to the owner's computer.

1. In Google Cloud Console create a second client: Google Auth Platform, Clients, Create client, application type **TVs and Limited Input devices**. Download its JSON.
2. `cw auth login --device --client-file <path to that JSON>` prints an address and a short code.
3. The owner opens the address on any device, signs in, and types the code.
4. `cw auth login --device --finish` completes the sign-in.

Limits set by Google: this flow can only grant publishing or read-only access to YouTube. Comment replies, caption uploads and analytics need the browser flow. In a cloud session the sign-in also ends when that session's workspace does.

## Where the sign-in lives

In the tool's config folder (shown as `config_home` by `cw auth status`), readable only by the owner's user account. It is never written into the plugin folder or the channel workspace. `CHANNELWRIGHT_HOME` moves it.

To end access:

- `cw auth logout --revoke` deletes the saved sign-in and revokes it at Google.
- https://myaccount.google.com/permissions lists the app and can remove it.
- Deleting the OAuth client or the project in Google Cloud Console ends it for good.

## Uploads stay private until Google audits the project

Google locks every video uploaded through the API from an unaudited Google Cloud project created after 28 July 2020 to private. A project made for one channel is no exception. In practice:

- Uploads work, and the video appears in YouTube Studio as private.
- Making it public, unlisted or scheduled fails, or YouTube quietly keeps it private. `upload_video` and `update_video` then report `privacyHeld` (or the error reason `privacyLocked`) with what the owner can do.
- Expect a video that is already locked to stay locked, even after a later audit. Plan to upload it again.

The owner has three options:

1. **Publish from YouTube Studio.** Upload the finished file in Studio and copy the title, description, tags and declarations from `packaging.json`. channelwright still does everything else: the private upload works as a full preview, and thumbnails, captions, playlists, comments and analytics work through the API on any video.
2. **Apply for the audit.** Fill in Google's [YouTube API Services audit and quota extension form](https://support.google.com/youtube/contact/yt_api_form) for the project. Google reviews the project against the YouTube API Services terms. That takes weeks and is not guaranteed for a personal project. Once it passes, new uploads can go public and the release step works.
3. **Keep the video private or share the private link** with chosen viewers from Studio, if that is all they need.

Google's rule is stated on the [videos.insert reference](https://developers.google.com/youtube/v3/docs/videos/insert) and in [quota and compliance audits](https://developers.google.com/youtube/v3/guides/quota_and_compliance_audits).

## Quota

Each project gets 10,000 units a day for most calls, and a separate allowance of 100 video uploads a day. A read costs 1 unit and most changes cost 50. A normal publishing day uses a few hundred units. The quota resets at midnight Pacific time. Raising it requires Google's audit form and is not needed for one channel.

## Troubleshooting

| Message | Cause | Fix |
|---|---|---|
| `invalid_grant` after about a week | App still in Testing | Step 4, then sign in again |
| `access_denied` | Consent declined, or the account is not a test user while the app is in Testing | Publish the app (step 4) or add the account under Audience, Test users |
| `accessNotConfigured` or `SERVICE_DISABLED` | An API is not enabled | Step 2 |
| `youtubeSignupRequired` | The Google account has no channel | Create a channel at youtube.com, then sign in again |
| `privacyHeld`, `privacyLocked`, or "Locked as private" in Studio | The project has not passed YouTube's API audit | See "Uploads stay private until Google audits the project" |
| Thumbnail upload returns 403 | Channel not phone-verified | https://www.youtube.com/verify |
| Wrong channel named by `cw channel` | Signed in with another account or brand channel | `cw auth logout`, then sign in and pick the right one |
