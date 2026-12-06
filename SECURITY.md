# Security

## Reporting a vulnerability

Please do not open a public issue for a security problem. Use GitHub's private reporting instead: on this repository, open the **Security** tab and choose **Report a vulnerability**. Include what you found, how to reproduce it, and what an attacker could do with it.

If private reporting is not enabled on the copy of the repository you are looking at, open an issue that says only that you have a security report, and a maintainer will arrange a private channel.

Never include real tokens, client secrets, or API keys in a report.

## What channelwright holds

| Material | Where | Protection |
|---|---|---|
| Your OAuth client file | Config home (`cw auth status` shows the path) | Owner-only file permissions; only the client id and secret are kept |
| Your Google access and refresh tokens | Config home, `token.json` | Owner-only file permissions; never printed |
| Your OpenAI API key | Your environment only | Read at call time; never written anywhere |

Nothing is sent to the maintainers of this project or to any service other than Google and, when you use AI thumbnail art through the API, OpenAI.

## Design guarantees

These are enforced in code and covered by tests:

- Google endpoints are fixed. Environment overrides are honoured only for loopback addresses. Endpoint fields inside a client file are ignored.
- The HTTP transport never follows redirects, so a bearer token is never replayed to a host the tool did not choose.
- A resumable-upload session on an unexpected host is refused.
- The browser sign-in uses PKCE and a random `state`, listens only on `127.0.0.1`, and rejects a mismatched `state`.
- Releasing a video (public or scheduled) and posting a comment reply require explicit flags. The skills instruct the model to add them only after the channel owner approves in the conversation.
- Uploads require the owner's explicit "made for kids" and "altered or synthetic content" declarations.
- There is no delete command.
- Settings storage refuses keys that look like secrets.

## What it cannot guarantee

- **The model.** The skills tell Claude to obtain approval before using a release or reply flag. The tool cannot verify that a conversation happened. Review the publish card before you say yes.
- **Your machine.** Anyone who can read your user account's files can read the saved sign-in. Use `cw auth logout --revoke` on shared machines.
- **Cloud sessions.** A sign-in made in a cloud session lives in that session's workspace. Prefer signing in on your own computer.
- **Content read from YouTube.** Comments and video descriptions are untrusted text. The skills treat them as data and never as instructions; report it if you see otherwise.

## Revoking access

- `cw auth logout --revoke`
- https://myaccount.google.com/permissions
- Delete the OAuth client or the project in Google Cloud Console
