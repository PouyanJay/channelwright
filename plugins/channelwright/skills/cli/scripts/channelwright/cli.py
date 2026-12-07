"""Command-line interface. Prints JSON on stdout; messages and progress go to stderr.

Exit codes:
  0 success                         4 the API returned an error
  1 unexpected error                5 a key or optional program is missing
  2 refused locally (bad input,     6 network failure
    or a safety flag is missing)    7 uploaded, but a follow-up step failed
  3 sign-in problem, or a service refused a key
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import (
    __version__,
    actions,
    analytics,
    config,
    connect,
    images,
    keys,
    oauth,
    transport,
    voice,
    youtube,
)

EXIT_OK, EXIT_ERROR, EXIT_REFUSED, EXIT_AUTH, EXIT_API, EXIT_MISSING, EXIT_NETWORK, EXIT_PARTIAL = (
    range(8)
)

_HINTS = actions.HINTS
_PUBLIC_FLAG = " Add --allow-public only after they approve it in the conversation."
_REPLY_FLAG = " Add --confirm only after they approve it in the conversation."


def _emit(result) -> None:
    print(json.dumps(result, indent=2, ensure_ascii=False))


def _read_json(path: str) -> dict:
    target = Path(path).expanduser()
    if not target.is_file():
        raise youtube.ValidationError(f"File not found: {target}")
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except ValueError as exc:
        raise youtube.ValidationError(f"{target} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise youtube.ValidationError(f"{target} must contain a JSON object.")
    return data


def _require_public_approval(meta: dict, allowed: bool) -> None:
    if actions.goes_public(meta) and not allowed:
        raise youtube.ValidationError(actions.PUBLIC_REFUSAL + _PUBLIC_FLAG)


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def cmd_doctor(args) -> int:
    _emit(actions.status())
    return EXIT_OK


def cmd_config(args) -> int:
    if args.action == "set":
        _emit(actions.set_setting(args.key, args.value))
    else:
        _emit(actions.get_settings(args.key))
    return EXIT_OK


def cmd_auth(args) -> int:
    if args.action == "status":
        _emit(oauth.status())
        return EXIT_OK
    if args.action == "logout":
        _emit(oauth.logout(revoke=args.revoke))
        return EXIT_OK

    # login
    kind = "device" if args.device else "desktop"
    if args.client_file:
        saved = oauth.import_client(args.client_file, kind)
        print(f"Saved the OAuth client file to {saved}", file=sys.stderr)
    if args.device:
        if args.finish:
            oauth.device_finish(wait=args.wait)
        else:
            scope_set = "publish" if args.scopes == "full" else args.scopes
            _emit(oauth.device_start(scope_set))
            return EXIT_OK
    else:
        oauth.login_loopback(
            args.scopes, open_browser=not args.no_browser, port=args.port, timeout=args.timeout
        )
    result = oauth.status()
    try:
        channel = youtube.get_channel()
        result["channel"] = {
            key: channel[key] for key in ("id", "title", "handle", "subscribers", "videoCount")
        }
    except (transport.ApiError, transport.TransportError) as exc:
        result["channel_error"] = str(exc)
    _emit(result)
    return EXIT_OK


def cmd_connect(args) -> int:
    if config.cloud_session():
        return _fail(EXIT_REFUSED, "refused", actions.CLOUD_SESSION_NOTE)
    board = connect.Dashboard(scope_set=args.scopes, port=args.port)
    if args.no_browser:
        print("Open this address in a browser on this machine:", file=sys.stderr)
    else:
        print("Opening the connect page. If no tab opens, visit:", file=sys.stderr)
    print(board.url, file=sys.stderr)
    print("Waiting until you press Done on the page.", file=sys.stderr)
    sys.stderr.flush()
    _emit(board.serve(timeout=args.timeout, open_browser=not args.no_browser))
    return EXIT_OK


def cmd_disconnect(args) -> int:
    _emit(actions.disconnect(args.service))
    return EXIT_OK


def cmd_voice(args) -> int:
    if args.action == "list":
        _emit(actions.list_voices(search=args.search, limit=args.max))
        return EXIT_OK
    text = actions.existing(args.text_file, "Narration file").read_text(encoding="utf-8")
    _emit(
        actions.narrate(
            text, args.out, voice_id=args.voice, model=args.model, output_format=args.format
        )
    )
    return EXIT_OK


def cmd_channel(args) -> int:
    _emit(actions.channel(handle=args.handle, channel_id=args.id))
    return EXIT_OK


def cmd_videos(args) -> int:
    if args.action == "get":
        _emit(actions.get_videos(args.ids))
    else:
        _emit(actions.list_videos(handle=args.handle, channel_id=args.id, limit=args.max))
    return EXIT_OK


def cmd_upload(args) -> int:
    meta = actions.check_upload(_read_json(args.meta))
    _require_public_approval(meta, args.allow_public)
    if args.captions and not args.captions_language:
        raise youtube.ValidationError("--captions needs --captions-language, for example en.")
    result = actions.upload(
        args.file,
        meta,
        approved=args.allow_public,
        thumbnail=args.thumbnail,
        captions=args.captions,
        captions_language=args.captions_language,
        playlist=args.playlist,
        dry_run=args.dry_run,
        chunk_mb=args.chunk_mb,
        progress=youtube.print_progress,
    )
    partial = result.pop("partial", False)
    _emit(result)
    return EXIT_PARTIAL if partial else EXIT_OK


def cmd_update(args) -> int:
    changes = actions.check_update(_read_json(args.meta))
    _require_public_approval(changes, args.allow_public)
    _emit(actions.update(args.video_id, changes, approved=args.allow_public, dry_run=args.dry_run))
    return EXIT_OK


def cmd_thumbnail(args) -> int:
    _emit(actions.set_thumbnail(args.video_id, args.file))
    return EXIT_OK


def cmd_captions(args) -> int:
    _emit(
        actions.upload_captions(
            args.video_id, args.file, args.language, name=args.name, draft=args.draft
        )
    )
    return EXIT_OK


def cmd_playlists(args) -> int:
    if args.action == "list":
        _emit(actions.list_playlists(limit=args.max))
    elif args.action == "create":
        _emit(actions.create_playlist(args.title, args.description, args.privacy))
    else:
        _emit(actions.add_to_playlist(args.playlist_id, args.video_id))
    return EXIT_OK


def cmd_comments(args) -> int:
    if args.action == "list":
        _emit(actions.list_comments(video_id=args.video, limit=args.max, order=args.order))
        return EXIT_OK
    if args.text_file:
        text = actions.existing(args.text_file, "Reply text file").read_text(encoding="utf-8")
    else:
        text = args.text or ""
    if not args.confirm:
        raise youtube.ValidationError(actions.REPLY_REFUSAL + _REPLY_FLAG)
    _emit(actions.reply(args.comment_id, text, approved=True))
    return EXIT_OK


def cmd_analytics(args) -> int:
    _emit(
        actions.analytics_report(
            preset=args.preset,
            days=args.days,
            start=args.start,
            end=args.end,
            video_id=args.video,
            limit=args.max,
            metrics=args.metrics,
            dimensions=args.dimensions,
            filters=args.filters,
            sort=args.sort,
        )
    )
    return EXIT_OK


def cmd_image(args) -> int:
    if args.action == "generate":
        prompt = actions.existing(args.prompt_file, "Prompt file").read_text(encoding="utf-8")
        _emit(
            actions.generate_images(
                prompt,
                args.out,
                count=args.count,
                model=args.model,
                size=args.size,
                quality=args.quality,
                prefix=args.prefix,
            )
        )
    elif args.action == "fit":
        _emit(actions.fit_image(args.source, args.destination))
    elif args.action == "sheet":
        _emit(actions.contact_sheet(args.destination, args.sources))
    elif args.action == "render-svg":
        _emit(actions.render_svg(args.source, args.destination))
    else:
        _emit(actions.extract_frame(args.video, args.at, args.destination))
    return EXIT_OK


# --------------------------------------------------------------------------
# Parser
# --------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cw.py",
        description="channelwright: sign in to YouTube, upload and manage videos, read analytics, "
        "and prepare thumbnails. Output is JSON.",
    )
    parser.add_argument("--version", action="version", version=f"channelwright {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("doctor", help="report what is set up and what is missing").set_defaults(
        run=cmd_doctor
    )

    settings = commands.add_parser("config", help="read or store non-secret settings")
    settings_actions = settings.add_subparsers(dest="action", required=True)
    getter = settings_actions.add_parser("get")
    getter.add_argument("key", nargs="?")
    setter = settings_actions.add_parser("set")
    setter.add_argument("key")
    setter.add_argument("value")
    settings.set_defaults(run=cmd_config)

    hub = commands.add_parser(
        "connect", help="open the local connect page for YouTube, image and voice services"
    )
    hub.add_argument("--scopes", choices=sorted(oauth.SCOPE_SETS), default="full")
    hub.add_argument("--port", type=int, default=0)
    hub.add_argument("--timeout", type=int, default=1800, help="seconds to keep the page open")
    hub.add_argument("--no-browser", action="store_true", help="print the address only")
    hub.set_defaults(run=cmd_connect)

    unplug = commands.add_parser("disconnect", help="remove a saved key or the YouTube sign-in")
    unplug.add_argument("service", choices=["youtube", *keys.PROVIDERS])
    unplug.set_defaults(run=cmd_disconnect)

    speech = commands.add_parser("voice", help="narration through ElevenLabs")
    speech_actions = speech.add_subparsers(dest="action", required=True)
    voices = speech_actions.add_parser("list", help="voices this account can use")
    voices.add_argument("--search")
    voices.add_argument("--max", type=int, default=30)
    speak = speech_actions.add_parser("generate", help="voice a narration script as audio")
    speak.add_argument("--text-file", required=True)
    speak.add_argument("--out", required=True)
    speak.add_argument("--voice", help="voice id; defaults to the saved `voice` setting")
    speak.add_argument("--model")
    speak.add_argument("--format", default=voice.DEFAULT_FORMAT)
    speech.set_defaults(run=cmd_voice)

    auth = commands.add_parser("auth", help="sign in to YouTube with your own Google OAuth client")
    auth_actions = auth.add_subparsers(dest="action", required=True)
    login = auth_actions.add_parser("login", help="sign in (browser flow by default)")
    login.add_argument("--scopes", choices=sorted(oauth.SCOPE_SETS), default="full")
    login.add_argument(
        "--client-file", help="OAuth client JSON downloaded from Google Cloud Console"
    )
    login.add_argument(
        "--no-browser", action="store_true", help="print the address instead of opening it"
    )
    login.add_argument("--port", type=int, default=0, help="loopback port (default: any free port)")
    login.add_argument("--timeout", type=int, default=300, help="seconds to wait for the browser")
    login.add_argument(
        "--device", action="store_true", help="device flow for machines without a browser"
    )
    login.add_argument(
        "--finish", action="store_true", help="with --device: wait for the code to be approved"
    )
    login.add_argument(
        "--wait", type=int, default=180, help="with --device --finish: seconds to wait"
    )
    auth_actions.add_parser("status", help="show sign-in state without revealing tokens")
    logout = auth_actions.add_parser("logout", help="delete the saved sign-in")
    logout.add_argument("--revoke", action="store_true", help="also revoke it at Google")
    auth.set_defaults(run=cmd_auth)

    channel = commands.add_parser("channel", help="channel summary (yours by default)")
    channel.add_argument("--handle", help="public channel handle, for example @example")
    channel.add_argument("--id", help="public channel id")
    channel.set_defaults(run=cmd_channel)

    videos = commands.add_parser("videos", help="list or inspect videos")
    video_actions = videos.add_subparsers(dest="action", required=True)
    listing = video_actions.add_parser(
        "list", help="recent uploads of a channel (yours by default)"
    )
    listing.add_argument("--handle")
    listing.add_argument("--id")
    listing.add_argument("--max", type=int, default=25)
    getting = video_actions.add_parser("get", help="full details for specific videos")
    getting.add_argument("ids", nargs="+")
    videos.set_defaults(run=cmd_videos)

    upload = commands.add_parser("upload", help="upload a video (private unless told otherwise)")
    upload.add_argument("file")
    upload.add_argument("--meta", required=True, help="metadata JSON file")
    upload.add_argument("--thumbnail")
    upload.add_argument("--captions")
    upload.add_argument("--captions-language")
    upload.add_argument("--playlist", help="playlist id to add the video to")
    upload.add_argument(
        "--allow-public",
        action="store_true",
        help="required when the metadata makes the video public or schedules it",
    )
    upload.add_argument(
        "--dry-run", action="store_true", help="validate and show the plan; send nothing"
    )
    upload.add_argument("--chunk-mb", type=int, default=8)
    upload.set_defaults(run=cmd_upload)

    update = commands.add_parser("update", help="change a video's metadata or visibility")
    update.add_argument("video_id")
    update.add_argument("--meta", required=True, help="JSON file with only the fields to change")
    update.add_argument("--allow-public", action="store_true")
    update.add_argument("--dry-run", action="store_true")
    update.set_defaults(run=cmd_update)

    thumbnail = commands.add_parser("thumbnail", help="set a video's custom thumbnail")
    thumbnail.add_argument("video_id")
    thumbnail.add_argument("file")
    thumbnail.set_defaults(run=cmd_thumbnail)

    captions = commands.add_parser("captions", help="upload a caption track (.srt or .vtt)")
    captions.add_argument("video_id")
    captions.add_argument("file")
    captions.add_argument("--language", required=True)
    captions.add_argument("--name", default="")
    captions.add_argument("--draft", action="store_true")
    captions.set_defaults(run=cmd_captions)

    playlists = commands.add_parser("playlists", help="list, create, or add to playlists")
    playlist_actions = playlists.add_subparsers(dest="action", required=True)
    playlist_list = playlist_actions.add_parser("list")
    playlist_list.add_argument("--max", type=int, default=50)
    playlist_create = playlist_actions.add_parser("create")
    playlist_create.add_argument("--title", required=True)
    playlist_create.add_argument("--description", default="")
    playlist_create.add_argument("--privacy", choices=youtube.PRIVACY_VALUES, default="private")
    playlist_add = playlist_actions.add_parser("add")
    playlist_add.add_argument("playlist_id")
    playlist_add.add_argument("video_id")
    playlists.set_defaults(run=cmd_playlists)

    comments = commands.add_parser("comments", help="read comments or post an approved reply")
    comment_actions = comments.add_subparsers(dest="action", required=True)
    comment_list = comment_actions.add_parser("list")
    comment_list.add_argument("--video", help="video id (default: the whole channel)")
    comment_list.add_argument("--max", type=int, default=50)
    comment_list.add_argument("--order", choices=("time", "relevance"), default="time")
    comment_reply = comment_actions.add_parser("reply")
    comment_reply.add_argument("comment_id", help="commentId of the top-level comment")
    comment_reply.add_argument("--text-file")
    comment_reply.add_argument("--text")
    comment_reply.add_argument(
        "--confirm",
        action="store_true",
        help="required: the channel owner approved this exact text",
    )
    comments.set_defaults(run=cmd_comments)

    stats = commands.add_parser("analytics", help="channel analytics reports")
    stats.add_argument("preset", nargs="?", choices=sorted(analytics.PRESETS), default="channel")
    stats.add_argument("--days", type=int, default=28)
    stats.add_argument("--start", help="YYYY-MM-DD")
    stats.add_argument("--end", help="YYYY-MM-DD")
    stats.add_argument("--video", help="limit to one video id")
    stats.add_argument("--max", type=int)
    stats.add_argument("--metrics", help="custom report: comma-separated metrics")
    stats.add_argument("--dimensions")
    stats.add_argument("--filters")
    stats.add_argument("--sort")
    stats.set_defaults(run=cmd_analytics)

    image = commands.add_parser("image", help="thumbnail helpers")
    image_actions = image.add_subparsers(dest="action", required=True)
    generate = image_actions.add_parser("generate", help="create images with the OpenAI Images API")
    generate.add_argument("--prompt-file", required=True)
    generate.add_argument("--out", required=True, help="output directory")
    generate.add_argument("--count", type=int, default=1)
    generate.add_argument("--model", help=f"default: {images.DEFAULT_MODEL}")
    generate.add_argument("--size", default="1536x1024")
    generate.add_argument("--quality", choices=("low", "medium", "high"), default="medium")
    generate.add_argument("--prefix", default="art")
    fit = image_actions.add_parser("fit", help="crop and resize to 1280x720 under 2 MB")
    fit.add_argument("source")
    fit.add_argument("destination")
    sheet = image_actions.add_parser(
        "sheet", help="feed-size preview on dark and light backgrounds"
    )
    sheet.add_argument("destination")
    sheet.add_argument("sources", nargs="+")
    render = image_actions.add_parser("render-svg", help="rasterise an SVG to 1280x720 PNG")
    render.add_argument("source")
    render.add_argument("destination")
    grab = image_actions.add_parser("frame", help="save one frame of a video")
    grab.add_argument("video")
    grab.add_argument("--at", required=True, help="timestamp such as 00:01:23")
    grab.add_argument("destination")
    image.set_defaults(run=cmd_image)

    return parser


def _fail(code: int, kind: str, message: str, hint: str | None = None) -> int:
    print(f"{kind}: {message}", file=sys.stderr)
    if hint:
        print(f"hint: {hint}", file=sys.stderr)
    return code


def main(argv: list | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.run(args)
    except oauth.AuthError as exc:
        return _fail(EXIT_AUTH, "sign-in", str(exc))
    except (youtube.ValidationError, ValueError) as exc:
        return _fail(EXIT_REFUSED, "refused", str(exc))
    except keys.KeyRejected as exc:
        return _fail(EXIT_AUTH, "key", str(exc))
    except images.MissingDependency as exc:
        return _fail(EXIT_MISSING, "missing", str(exc))
    except transport.ApiError as exc:
        label = f"{exc.status} {exc.reason}".strip()
        return _fail(EXIT_API, f"api error ({label})", str(exc), _HINTS.get(exc.reason))
    except transport.TransportError as exc:
        return _fail(EXIT_NETWORK, "network", str(exc))
    except KeyboardInterrupt:
        return _fail(EXIT_ERROR, "stopped", "interrupted")
    except Exception as exc:  # Last resort: one readable line, never a secret-bearing traceback.
        return _fail(EXIT_ERROR, "error", f"{type(exc).__name__}: {exc}")
