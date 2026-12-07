# Channelwright

Run a YouTube channel from a conversation with Claude. Channelwright takes a video from idea to published and then helps you look after it: brief, script, AI narration, hand-off to a video maker, thumbnail, title and description, upload with every setting, promotion, analytics review, and channel audits.

## Install

In the Claude app: **Customize** (or **Plugins**) in the sidebar, **Add marketplace**, paste `https://github.com/PouyanJay/channelwright`, and install channelwright. It syncs to Claude Code on your computer through your claude.ai account. Then start a new Code tab session with the environment selector set to **Local** and a folder on your computer picked (or run `claude` in a terminal) and say "set up channelwright".

From a terminal instead: `claude plugin marketplace add PouyanJay/channelwright`, then `claude plugin install channelwright@channelwright`.

## Use it

Say "use channelwright". The first time, it opens a connect page in your browser for YouTube, OpenAI and ElevenLabs, then builds your channel profile. After that, describe the video you want.

| Say | Skill | What happens |
|---|---|---|
| "Use channelwright" | `channelwright` | Sets up on first use, then routes your request |
| "Set up channelwright" | `setup` | Connect page, narration voice, channel profile |
| "Make a video about ..." | `new-video` | Asks only what your prompt left open, then runs the pipeline with approval gates |
| "Make a thumbnail for ..." | `thumbnail` | Three concepts, produced and checked at feed size |
| "Write the title and description" | `packaging` | Titles, description, chapters, tags, cold review |
| "Upload this to YouTube" | `publish` | Private upload, all settings, release on your approval |
| "How is my channel doing?" | `promote` | Launch plans, analytics review, comment replies |
| "Audit my channel" | `channel-audit` | Benchmark against channels you choose, ranked fixes |

In Claude Code and Cowork the skills are also slash commands, for example `/channelwright:new-video`.

## What it needs

- Python 3.11 or newer on macOS, Windows or Linux, for the plugin's built-in MCP server. It finds a current Python even if the default `python3` is older, and tells you what to install if there is none. Nothing else to install.
- For publishing and analytics: a free Google Cloud project that you create. `setup` walks you through it in about ten minutes.
- For AI-generated thumbnail art: optional. An OpenAI API key, or any image tool you already use. Designed thumbnails work with no account at all.
- For AI narration: optional. An ElevenLabs API key. Without one you get narration text to record yourself.

## Data and safety

- Channelwright signs in to YouTube with an OAuth client that you own. Requests go from your machine straight to Google. There is no channelwright server.
- The sign-in is stored in a private config folder on the machine that runs the tool, never in the plugin or your project.
- API keys are entered on a local page served only to your machine and saved where only your user account can read them. They never go through the chat.
- When you use AI thumbnail art, the image prompt is sent to OpenAI under your key. When you use AI narration, the script is sent to ElevenLabs under your key.
- Videos are uploaded as private. Making a video public, scheduling it, or posting a comment reply asks for your approval every time, through a prompt from the plugin itself where Claude supports it.
- There is no delete command.

Not affiliated with or endorsed by YouTube, Google, OpenAI, ElevenLabs, or Anthropic.
