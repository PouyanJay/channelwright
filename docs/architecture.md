# Architecture

## The shape

```
            ┌──────────────────────────── skills (Markdown) ─────────────────────────────┐
user ─────▶ │ channelwright  setup  new-video  thumbnail  packaging  publish  promote …  │
            └───────────────┬──────────────────────────────────────────────┬─────────────┘
                            │ call tools                                    │ delegate
                            ▼                                               ▼
              MCP server (stdio)  ·  cw command line           agents/packaging-critic
              both over channelwright/actions.py               (sees titles + thumbnails only)
                            │
     ┌──────────────┬───────┴────────┬──────────────────┬───────────────────┐
     ▼              ▼                ▼                  ▼                   ▼
 YouTube Data   YouTube         OpenAI Images     ElevenLabs TTS     Connect page
 API            Analytics API   (optional)        (optional)         (127.0.0.1 only)
```

Skills hold judgement: what to ask, what to propose, when to stop for approval. The tools hold mechanics: sign-in, resumable upload, validation, image fitting, narration. Nothing else is in the loop.

## Decisions and their reasons

**An MCP server, with the command line as a fallback.** The plugin's `.mcp.json` starts a local stdio server, so Claude sees named tools with typed arguments, read-only and destructive hints, inline image previews and upload progress, and the user can approve each tool on its own instead of approving shell commands. The server and the `cw` command line are thin front ends over one module, `actions.py`, so they cannot drift apart. The command line stays for tests, for debugging, and for any host that does not run plugin servers. Nothing lives in a top-level `bin/` folder, which would stop the Claude app from installing the plugin.

**A launcher that runs on any Python 3.** The server is started as `python3 mcp_server.py`, and `python3` may be 3.9 (macOS) or, in an app started from the Dock, a PATH without the user's newer Python. The entry point is written to run on any Python 3: it finds 3.11 or newer on the PATH and in the usual Homebrew and python.org locations and hands over to it. When there is none, it still answers as an MCP server with one `status` tool that explains the fix, instead of failing to start.

**Approval from the owner, not the model.** Releasing a video and posting a reply are the two public, irreversible actions. When the client supports MCP elicitation, the server asks the channel owner directly and the model cannot answer for them; tests assert that the model's own approval flag is ignored when the owner can be asked. Clients without elicitation fall back to an `owner_approved` argument (and `--allow-public` or `--confirm` on the command line) that the skills set only after the owner says yes in the conversation.

**Keys never pass through the chat.** Keys come from the plugin's install-time settings (sensitive, kept in the system's credential store, passed to the server as environment variables), from the service's usual environment variable, or from the connect page, which checks each key with its service and saves it owner-only.

**Each user's own OAuth client.** A shared Google app would need a hosted backend, a verification review, and a quota that every user draws from. It would also put one maintainer's account between every user and their channel. With a per-user client there is nothing to host and nothing shared.

**Standard library only.** Installing packages is the most common way a tool like this fails on someone else's machine. `urllib` also honours proxy settings out of the box. Pillow and ffmpeg are optional and only improve image helpers.

**Declarations cannot be defaulted.** `madeForKids` and `containsSyntheticMedia` are statements the channel owner makes to YouTube. The tool refuses an upload that omits them, so no default can make that statement for the owner.

**Pinned endpoints.** Google endpoints are constants. Overrides are honoured only for loopback addresses, which is how the tests run. The `auth_uri` and `token_uri` inside a client file are ignored, and an upload session URL on an unexpected host is refused, so neither a poisoned environment nor a tampered file can send a token or a video elsewhere.

**State lives in three places, on purpose.**

| What | Where | Why |
|---|---|---|
| Sign-in (client file, token) and saved keys | Config home, owner-only permissions | Never in a folder that might be synced, shared, or committed |
| Channel profile, presets, learnings, per-video files | The user's workspace folder | Plain Markdown and JSON the user can read, edit, and version |
| Non-secret settings such as the workspace path | `config.json` in the config home | Refuses keys that look like secrets |

## The code

```
.mcp.json                  starts the server with ${CLAUDE_PLUGIN_ROOT}
skills/cli/scripts/
  mcp_server.py            MCP entry point; finds Python 3.11+ and hands over
  cw.py                    command-line entry point
  channelwright/
    actions.py             every operation as a function returning a dict
    server.py              MCP protocol, tool definitions, approvals, inline images
    cli.py                 argument parsing, approval flags, exit codes
    connect.py, connect.html  the local connect page
    config.py              paths, endpoints, non-secret settings
    keys.py                API keys: plugin settings, environment, saved file
    transport.py           urllib transport: no redirects, bounded retries, error parsing
    oauth.py               loopback (PKCE) and device sign-in, token storage and renewal
    youtube.py             channels, videos, resumable upload, thumbnails, captions, playlists, comments
    analytics.py           report presets and custom reports
    images.py              generate, fit, feed-size sheet, SVG render, frame
    voice.py               ElevenLabs narration with long-script splitting
```

The server speaks JSON-RPC over stdio, one message per line, and writes nothing else to stdout. Tool results carry the JSON as text and as structured content; image tools add the picture inline. The command line prints JSON on stdout, one error line on stderr, and an exit code that says what kind of problem it was.

### Resumable upload

1. `POST .../videos?uploadType=resumable` with the metadata; the response's `Location` header is the session.
2. `PUT` chunks (a multiple of 256 KiB) with `Content-Range`. `308` means "more", and its `Range` header says how much is stored.
3. On a transient failure, back off, ask the session how much it has with `Content-Range: bytes */<total>`, and continue from there.

The transport never follows redirects, which is what lets `308` be read as a status instead of an error.

## Testing

`tests/support.py` starts a local HTTP server that imitates the endpoints the tool uses, including a `308` resume, a mid-upload `503` after a partial chunk, pending device-flow polls, quota errors, and a `403` on thumbnails. The suite runs the real CLI and the MCP server in-process against it, including approval prompts, progress notifications and the launcher on an old Python. It also checks the repository itself: manifests parse, every skill has valid frontmatter, every tool a skill names exists and has a documented command-line fallback, every `cw` command mentioned exists, the cold-review brief is identical in the skill and the agent, and no file contains something shaped like a credential.

What the suite cannot prove is behaviour that only the live services define. Those checks are listed in the changelog as they are done.

## Adding to it

- A new YouTube operation: a function in `youtube.py`, an entry in `actions.py`, a tool in `server.py`, a subcommand in `cli.py`, a route in the fake server, tests, and a row in the `cli` skill's tool table.
- A new image or voice provider: a module like `voice.py`, its key in `keys.py`, and a card on the connect page.
- A new stage: a skill folder with a `SKILL.md`. Keep the body short and put detail in `references/`.
