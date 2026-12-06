# Architecture

## The shape

```
            ┌──────────────────────────── skills (Markdown) ────────────────────────────┐
user ─────▶ │ setup  new-video  thumbnail  packaging  publish  promote  channel-audit   │
            └───────────────┬──────────────────────────────────────────────┬────────────┘
                            │ run                                           │ delegate
                            ▼                                               ▼
                 skills/cli/scripts/cw.py                         agents/packaging-critic
                 (Python standard library)                        (sees titles + thumbnails only)
                            │
        ┌───────────────────┼─────────────────────┐
        ▼                   ▼                     ▼
  YouTube Data API   YouTube Analytics API   OpenAI Images API (optional)
```

Skills hold judgement: what to ask, what to propose, when to stop for approval. The command-line tool holds mechanics: sign-in, resumable upload, validation, image fitting. Nothing else is in the loop.

## Decisions and their reasons

**A command-line tool, not an MCP server.** A local MCP server runs only where the app can start a local process, and plugin executables in a top-level `bin/` folder stop the plugin from installing in the Claude app at all. A script inside a skill folder runs everywhere a skill can run a command: Claude Code, Cowork, and chat sessions with a shell. It also has no process to keep alive and can be tested as ordinary Python.

**Each user's own OAuth client.** A shared Google app would need a hosted backend, a verification review, and a quota that every user draws from. It would also put one maintainer's account between every user and their channel. With a per-user client there is nothing to host and nothing shared.

**Standard library only.** Installing packages is the most common way a tool like this fails on someone else's machine. `urllib` also honours proxy settings out of the box. Pillow and ffmpeg are optional and only improve image helpers.

**Private first, with flags as the approval record.** The tool cannot know what a user said in a conversation, so it requires an explicit flag for the two irreversible, public actions: releasing a video and posting a reply. The skills state when that flag may be added. A model that skips the conversation step still has to type a flag whose name says what it means, and a test asserts the tool refuses without it.

**Declarations cannot be defaulted.** `madeForKids` and `containsSyntheticMedia` are statements the channel owner makes to YouTube. The tool refuses an upload that omits them, so no default can make that statement for the owner.

**Pinned endpoints.** Google endpoints are constants. Overrides are honoured only for loopback addresses, which is how the tests run. The `auth_uri` and `token_uri` inside a client file are ignored, and an upload session URL on an unexpected host is refused, so neither a poisoned environment nor a tampered file can send a token or a video elsewhere.

**State lives in three places, on purpose.**

| What | Where | Why |
|---|---|---|
| Sign-in (client file, token) | Config home, owner-only permissions | Never in a folder that might be synced, shared, or committed |
| Channel profile, presets, learnings, per-video files | The user's workspace folder | Plain Markdown and JSON the user can read, edit, and version |
| Non-secret settings such as the workspace path | `config.json` in the config home | Refuses keys that look like secrets |

## The command-line tool

```
skills/cli/scripts/
  cw.py                    entry point
  channelwright/
    config.py              paths, endpoints, non-secret settings
    transport.py           urllib transport: no redirects, bounded retries, error parsing
    oauth.py               loopback (PKCE) and device sign-in, token storage and renewal
    youtube.py             channels, videos, resumable upload, thumbnails, captions, playlists, comments
    analytics.py           report presets and custom reports
    images.py              generate, fit, feed-size sheet, SVG render, frame
    cli.py                 argument parsing, safety gates, exit codes
```

Output is JSON on stdout so a model can read it without scraping. Errors are one line on stderr with an optional hint, and the exit code says what kind of problem it was.

### Resumable upload

1. `POST .../videos?uploadType=resumable` with the metadata; the response's `Location` header is the session.
2. `PUT` chunks (a multiple of 256 KiB) with `Content-Range`. `308` means "more", and its `Range` header says how much is stored.
3. On a transient failure, back off, ask the session how much it has with `Content-Range: bytes */<total>`, and continue from there.

The transport never follows redirects, which is what lets `308` be read as a status instead of an error.

## Testing

`tests/support.py` starts a local HTTP server that imitates the endpoints the tool uses, including a `308` resume, a mid-upload `503` after a partial chunk, pending device-flow polls, quota errors, and a `403` on thumbnails. The suite runs the real CLI in-process against it. It also checks the repository itself: manifests parse, every skill has valid frontmatter, every `cw` command mentioned in a skill exists, the cold-review brief is identical in the skill and the agent, and no file contains something shaped like a credential.

What the suite cannot prove is behaviour that only the live services define. Those checks are listed in the changelog as they are done.

## Adding to it

- A new YouTube operation: a function in `youtube.py`, a subcommand in `cli.py`, a route in the fake server, a test, and a row in the `cli` skill's command table.
- A new image provider: a function in `images.py` behind `image generate --provider`, with the key read from the environment only.
- A new stage: a skill folder with a `SKILL.md`. Keep the body short and put detail in `references/`.
