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
import platform
import shutil
import sys
from pathlib import Path

from . import (
    __version__,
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

_QUOTA_HINT = (
    "The Google Cloud project's daily YouTube API quota is used up. "
    "It resets at midnight Pacific time."
)
_SCOPE_HINT = (
    "This sign-in does not include that permission. "
    "Run `auth login --scopes full` in the browser flow."
)
_API_HINT = "Enable 'YouTube Data API v3' and 'YouTube Analytics API' in your Google Cloud project."

_HINTS = {
    "quotaExceeded": _QUOTA_HINT,
    "dailyLimitExceeded": _QUOTA_HINT,
    "uploadLimitExceeded": (
        "YouTube's upload limit for this channel was reached. Try again in about 24 hours."
    ),
    "insufficientPermissions": _SCOPE_HINT,
    "ACCESS_TOKEN_SCOPE_INSUFFICIENT": _SCOPE_HINT,
    "accessNotConfigured": _API_HINT,
    "SERVICE_DISABLED": _API_HINT,
    "youtubeSignupRequired": (
        "This Google account has no YouTube channel yet. "
        "Create one at youtube.com, then sign in again."
    ),
    "commentsDisabled": "Comments are turned off for that video.",
    "invalid_client": (
        "Google does not recognise the OAuth client file. "
        "Download it again from Google Cloud Console."
    ),
}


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


def _existing(path: str, label: str) -> Path:
    target = Path(path).expanduser()
    if not target.is_file():
        raise youtube.ValidationError(f"{label} not found: {target}")
    return target


def _require_public_approval(meta: dict, allowed: bool) -> None:
    if youtube.goes_public(meta) and not allowed:
        raise youtube.ValidationError(
            "This would make the video public now or on a schedule. Upload or keep it private, "
            "show the channel owner exactly what will go live, and add --allow-public only "
            "after they approve it in the conversation."
        )


# --------------------------------------------------------------------------
# Commands
# --------------------------------------------------------------------------


def cmd_doctor(args) -> int:
    auth = oauth.status()
    scopes = set(auth.get("scopes", []))
    renderer = next(
        (name for name in ("rsvg-convert", "inkscape", "magick") if shutil.which(name)), None
    )
    pillow = images._pillow() is not None
    ffmpeg = bool(shutil.which("ffmpeg"))
    key_status = keys.status()
    openai_key = key_status["openai"]["set"]
    voice_key = key_status["elevenlabs"]["set"]
    settings = config.load_settings()
    manage = bool(scopes & {"youtube.force-ssl", "youtube"})
    _emit(
        {
            "version": __version__,
            "python": platform.python_version(),
            "platform": platform.system(),
            "auth": auth,
            "keys": key_status,
            "settings": settings,
            "onboarded": bool(settings.get("onboarded")),
            "tools": {
                "pillow": pillow,
                "ffmpeg": ffmpeg,
                "ffprobe": bool(shutil.which("ffprobe")),
                "svg_renderer": renderer,
                "openai_key_set": openai_key,
                "elevenlabs_key_set": voice_key,
            },
            "ready": {
                "publish": auth["signed_in"] and manage,
                "comments_and_captions": "youtube.force-ssl" in scopes,
                "analytics": "yt-analytics.readonly" in scopes,
                "read_public_channels": auth["signed_in"],
                "ai_thumbnails": openai_key,
                "ai_narration": voice_key,
                "narration_voice_chosen": bool(settings.get("voice")),
                "designed_thumbnails": bool(renderer),
                "fit_thumbnails": pillow or ffmpeg,
            },
        }
    )
    return EXIT_OK


def cmd_config(args) -> int:
    if args.action == "set":
        _emit(config.set_setting(args.key, args.value))
    else:
        settings = config.load_settings()
        _emit(settings if not args.key else {args.key: settings.get(args.key)})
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
    if args.service == "youtube":
        _emit(oauth.logout(revoke=True))
    else:
        _emit({"service": args.service, "removed": keys.remove(args.service), **keys.status()})
    return EXIT_OK


def cmd_voice(args) -> int:
    if args.action == "list":
        _emit(voice.list_voices(search=args.search, limit=args.max))
        return EXIT_OK
    text = _existing(args.text_file, "Narration file").read_text(encoding="utf-8")
    _emit(
        voice.generate(
            text,
            Path(args.out).expanduser(),
            voice_id=args.voice,
            model=args.model,
            output_format=args.format,
        )
    )
    return EXIT_OK


def cmd_channel(args) -> int:
    _emit(youtube.get_channel(handle=args.handle, channel_id=args.id))
    return EXIT_OK


def cmd_videos(args) -> int:
    if args.action == "get":
        _emit(youtube.get_videos(args.ids, full=True))
        return EXIT_OK
    channel = youtube.get_channel(handle=args.handle, channel_id=args.id)
    if not channel.get("uploadsPlaylist"):
        raise transport.ApiError(404, "That channel has no uploads playlist.", "playlistNotFound")
    videos = youtube.list_videos(channel["uploadsPlaylist"], limit=args.max)
    _emit(
        {
            "channel": {
                key: channel[key] for key in ("id", "title", "handle", "subscribers", "videoCount")
            },
            "videos": videos,
        }
    )
    return EXIT_OK


def cmd_upload(args) -> int:
    video = _existing(args.file, "Video file")
    meta = youtube.validate_meta(_read_json(args.meta), require_declarations=True)
    _require_public_approval(meta, args.allow_public)
    thumbnail = _existing(args.thumbnail, "Thumbnail") if args.thumbnail else None
    captions = _existing(args.captions, "Captions file") if args.captions else None
    if thumbnail and thumbnail.stat().st_size > youtube.MAX_THUMBNAIL_BYTES:
        raise youtube.ValidationError("The thumbnail is over 2 MB. Run `image fit` on it first.")
    if captions and not args.captions_language:
        raise youtube.ValidationError("--captions needs --captions-language, for example en.")

    plan = {
        "file": str(video),
        "bytes": video.stat().st_size,
        "resource": youtube.build_resource(meta),
        "notifySubscribers": meta.get("notifySubscribers", True),
        "then": [
            step
            for step, wanted in (
                ("thumbnail", thumbnail),
                ("captions", captions),
                ("playlist", args.playlist),
            )
            if wanted
        ],
    }
    if args.dry_run:
        _emit({"dry_run": True, "plan": plan})
        return EXIT_OK

    created = youtube.upload_video(
        video, meta, chunk_size=args.chunk_mb * 1024 * 1024, progress=youtube.print_progress
    )
    video_id = created.get("id")
    result = {
        "videoId": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "studioUrl": f"https://studio.youtube.com/video/{video_id}/edit",
        "privacyStatus": created.get("status", {}).get("privacyStatus"),
        "publishAt": created.get("status", {}).get("publishAt"),
        "followups": [],
    }
    followups = (
        ("thumbnail", thumbnail, lambda: youtube.set_thumbnail(video_id, thumbnail)),
        (
            "captions",
            captions,
            lambda: youtube.upload_captions(video_id, captions, args.captions_language),
        ),
        ("playlist", args.playlist, lambda: youtube.add_to_playlist(args.playlist, video_id)),
    )
    failed = False
    for name, wanted, action in followups:
        if not wanted:
            continue
        try:
            action()
            result["followups"].append({"step": name, "ok": True})
        except (transport.ApiError, transport.TransportError, youtube.ValidationError) as exc:
            failed = True
            entry = {"step": name, "ok": False, "error": str(exc)}
            hint = _HINTS.get(getattr(exc, "reason", ""))
            if name == "thumbnail" and getattr(exc, "status", None) == 403 and not hint:
                hint = "Custom thumbnails need a phone-verified channel: https://www.youtube.com/verify"
            if hint:
                entry["hint"] = hint
            result["followups"].append(entry)
    _emit(result)
    return EXIT_PARTIAL if failed else EXIT_OK


def cmd_update(args) -> int:
    changes = youtube.validate_meta(_read_json(args.meta), require_declarations=False)
    changes.pop("notifySubscribers", None)
    _require_public_approval(changes, args.allow_public)
    if args.dry_run:
        _emit({"dry_run": True, "videoId": args.video_id, "changes": changes})
        return EXIT_OK
    _emit(youtube.update_video(args.video_id, changes))
    return EXIT_OK


def cmd_thumbnail(args) -> int:
    _emit(youtube.set_thumbnail(args.video_id, _existing(args.file, "Thumbnail")))
    return EXIT_OK


def cmd_captions(args) -> int:
    _emit(
        youtube.upload_captions(
            args.video_id,
            _existing(args.file, "Captions file"),
            args.language,
            name=args.name,
            draft=args.draft,
        )
    )
    return EXIT_OK


def cmd_playlists(args) -> int:
    if args.action == "list":
        _emit(youtube.list_playlists(limit=args.max))
    elif args.action == "create":
        _emit(youtube.create_playlist(args.title, args.description, args.privacy))
    else:
        _emit(youtube.add_to_playlist(args.playlist_id, args.video_id))
    return EXIT_OK


def cmd_comments(args) -> int:
    if args.action == "list":
        channel_id = None if args.video else youtube.get_channel()["id"]
        _emit(
            youtube.list_comments(
                video_id=args.video, channel_id=channel_id, limit=args.max, order=args.order
            )
        )
        return EXIT_OK
    if args.text_file:
        text = _existing(args.text_file, "Reply text file").read_text(encoding="utf-8")
    else:
        text = args.text or ""
    if not args.confirm:
        raise youtube.ValidationError(
            "A reply is posted publicly as the channel. Show the channel owner the exact text "
            "and add --confirm only after they approve it in the conversation."
        )
    _emit(youtube.reply_to_comment(args.comment_id, text))
    return EXIT_OK


def cmd_analytics(args) -> int:
    if args.start and args.end:
        start, end = args.start, args.end
    else:
        start, end = analytics.window(args.days, args.end)
    if args.metrics:
        filters = args.filters or (f"video=={args.video}" if args.video else None)
        _emit(
            analytics.report(
                start, end, args.metrics, args.dimensions, filters, args.sort, args.max
            )
        )
    else:
        _emit(analytics.preset(args.preset, start, end, video_id=args.video, max_results=args.max))
    return EXIT_OK


def cmd_image(args) -> int:
    if args.action == "generate":
        prompt = _existing(args.prompt_file, "Prompt file").read_text(encoding="utf-8")
        _emit(
            images.generate(
                prompt,
                Path(args.out).expanduser(),
                count=args.count,
                model=args.model,
                size=args.size,
                quality=args.quality,
                prefix=args.prefix,
            )
        )
    elif args.action == "fit":
        _emit(images.fit(_existing(args.source, "Image"), Path(args.destination).expanduser()))
    elif args.action == "sheet":
        _emit(
            images.contact_sheet(
                [_existing(item, "Image") for item in args.sources],
                Path(args.destination).expanduser(),
            )
        )
    elif args.action == "render-svg":
        _emit(
            images.render_svg(
                _existing(args.source, "SVG file"), Path(args.destination).expanduser()
            )
        )
    else:
        _emit(
            images.frame(
                _existing(args.video, "Video file"), args.at, Path(args.destination).expanduser()
            )
        )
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
