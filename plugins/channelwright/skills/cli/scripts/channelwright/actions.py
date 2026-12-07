"""Every channelwright operation as a plain function that returns a dict.

The command-line tool and the MCP server are two front ends over this module,
so both behave the same way and share the same safety checks. Nothing here
prints to stdout: the MCP server owns stdout for its protocol.
"""

from __future__ import annotations

import platform
import shutil
from collections.abc import Callable
from pathlib import Path

from . import __version__, analytics, config, images, keys, oauth, transport, voice, youtube

QUOTA_HINT = (
    "The Google Cloud project's daily YouTube API quota is used up. "
    "It resets at midnight Pacific time."
)
SCOPE_HINT = (
    "This sign-in does not include that permission. "
    "Sign in again with the full scope set on the connect page."
)
API_HINT = "Enable 'YouTube Data API v3' and 'YouTube Analytics API' in your Google Cloud project."

HINTS = {
    "quotaExceeded": QUOTA_HINT,
    "dailyLimitExceeded": QUOTA_HINT,
    "uploadLimitExceeded": (
        "YouTube's upload limit for this channel was reached. Try again in about 24 hours."
    ),
    "insufficientPermissions": SCOPE_HINT,
    "ACCESS_TOKEN_SCOPE_INSUFFICIENT": SCOPE_HINT,
    "accessNotConfigured": API_HINT,
    "SERVICE_DISABLED": API_HINT,
    "youtubeSignupRequired": (
        "This Google account has no YouTube channel yet. "
        "Create one at youtube.com, then sign in again."
    ),
    "commentsDisabled": "Comments are turned off for that video.",
    "privacyLocked": (
        "YouTube refused to change who can see this video. Uploads from a Google Cloud project "
        "that has not passed YouTube's API compliance audit are locked to private. Publish it "
        "from YouTube Studio or apply for the audit at "
        "https://support.google.com/youtube/contact/yt_api_form."
    ),
    "invalid_client": (
        "Google does not recognise the OAuth client file. "
        "Download it again from Google Cloud Console."
    ),
}

PUBLIC_REFUSAL = (
    "This would make the video public now or on a schedule. Keep it private, show the channel "
    "owner exactly what will go live, and only release it after they approve."
)
CLOUD_SESSION_NOTE = (
    "This is a Claude Code cloud session. Channelwright belongs on the user's own computer: "
    "the connect page cannot open in their browser from here, and any sign-in or key saved in "
    "this workspace is lost when it ends. Tell the user how to switch: in the Claude desktop "
    "app, start a new session in the Code tab, set the environment selector (the first control "
    "under the message box) to Local, pick a folder on their computer, and say 'set up "
    "channelwright' there. A plugin added on the app's Plugins screen is already available in "
    "that session; if it is missing, they add it from + next to the message box, Add plugins. "
    "In a terminal, `claude` on their computer works too."
)
PRIVACY_LOCK_URL = "https://support.google.com/youtube/contact/yt_api_form"
PRIVACY_LOCK_HINT = (
    "YouTube kept this video private. Google locks videos uploaded from a Google Cloud project "
    "that has not passed YouTube's API compliance audit to private, and that includes a project "
    "made for one channel. Do not retry. Tell the channel owner and let them choose: open the "
    "video in YouTube Studio to see whether it says it is locked, upload the file directly in "
    "YouTube Studio to publish it, or apply for the audit at " + PRIVACY_LOCK_URL + "."
)
REPLY_REFUSAL = (
    "A reply is posted publicly as the channel. Show the channel owner the exact text and post "
    "it only after they approve."
)


def existing(path: str | Path, label: str) -> Path:
    target = Path(path).expanduser()
    if not target.is_file():
        raise youtube.ValidationError(f"{label} not found: {target}")
    return target


# --------------------------------------------------------------------------
# Status and settings
# --------------------------------------------------------------------------


def status() -> dict:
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
    cloud = config.cloud_session()
    return {
        "version": __version__,
        "python": platform.python_version(),
        "platform": platform.system(),
        "auth": auth,
        "keys": key_status,
        "settings": settings,
        "onboarded": bool(settings.get("onboarded")),
        "cloud_session": cloud,
        **({"warning": CLOUD_SESSION_NOTE} if cloud else {}),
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


def get_settings(key: str | None = None) -> dict:
    settings = config.load_settings()
    return settings if not key else {key: settings.get(key)}


def set_setting(key: str, value: str) -> dict:
    return config.set_setting(key, value)


def disconnect(service: str) -> dict:
    if service == "youtube":
        return oauth.logout(revoke=True)
    return {"service": service, "removed": keys.remove(service), **keys.status()}


# --------------------------------------------------------------------------
# Channel and videos
# --------------------------------------------------------------------------


def channel(handle: str | None = None, channel_id: str | None = None) -> dict:
    return youtube.get_channel(handle=handle, channel_id=channel_id)


def list_videos(handle: str | None = None, channel_id: str | None = None, limit: int = 15) -> dict:
    found = youtube.get_channel(handle=handle, channel_id=channel_id)
    if not found.get("uploadsPlaylist"):
        raise transport.ApiError(404, "That channel has no uploads playlist.", "playlistNotFound")
    return {
        "channel": {
            key: found[key] for key in ("id", "title", "handle", "subscribers", "videoCount")
        },
        "videos": youtube.list_videos(found["uploadsPlaylist"], limit=limit),
    }


def get_videos(video_ids: list) -> list:
    return youtube.get_videos(video_ids, full=True)


# --------------------------------------------------------------------------
# Publishing
# --------------------------------------------------------------------------


def check_upload(meta: dict) -> dict:
    """Validate upload metadata. Returns the cleaned metadata."""
    return youtube.validate_meta(meta, require_declarations=True)


def check_update(changes: dict) -> dict:
    cleaned = youtube.validate_meta(changes, require_declarations=False)
    cleaned.pop("notifySubscribers", None)
    return cleaned


def goes_public(meta: dict) -> bool:
    return youtube.goes_public(meta)


def privacy_held(requested: dict, result: dict) -> bool:
    """True when YouTube kept a video private although it was asked to show or schedule it.

    Marks `result` with what was asked, what YouTube kept, and what the owner can do.
    """
    wanted = requested.get("privacyStatus")
    kept = result.get("privacyStatus")
    if kept is None:
        return False
    held = (wanted in ("public", "unlisted") and kept != wanted) or (
        bool(requested.get("publishAt")) and not result.get("publishAt")
    )
    if held:
        result["privacyHeld"] = {
            "requested": "scheduled" if requested.get("publishAt") else wanted,
            "kept": kept,
        }
        result["hint"] = PRIVACY_LOCK_HINT
    return held


def upload(
    file: str | Path,
    meta: dict,
    *,
    approved: bool = False,
    thumbnail: str | Path | None = None,
    captions: str | Path | None = None,
    captions_language: str | None = None,
    playlist: str | None = None,
    dry_run: bool = False,
    chunk_mb: int = 8,
    progress: Callable[[int, int], None] | None = None,
) -> dict:
    """Upload a video and run the follow-up steps. `partial` is true when one failed."""
    video = existing(file, "Video file")
    meta = check_upload(meta)
    if youtube.goes_public(meta) and not approved:
        raise youtube.ValidationError(PUBLIC_REFUSAL)
    thumb = existing(thumbnail, "Thumbnail") if thumbnail else None
    track = existing(captions, "Captions file") if captions else None
    if thumb and thumb.stat().st_size > youtube.MAX_THUMBNAIL_BYTES:
        raise youtube.ValidationError("The thumbnail is over 2 MB. Fit it to the spec first.")
    if track and not captions_language:
        raise youtube.ValidationError("Captions need a language, for example en.")

    plan = {
        "file": str(video),
        "bytes": video.stat().st_size,
        "resource": youtube.build_resource(meta),
        "notifySubscribers": meta.get("notifySubscribers", True),
        "then": [
            step
            for step, wanted in (("thumbnail", thumb), ("captions", track), ("playlist", playlist))
            if wanted
        ],
    }
    if dry_run:
        return {"dry_run": True, "plan": plan}

    created = youtube.upload_video(
        video, meta, chunk_size=chunk_mb * 1024 * 1024, progress=progress
    )
    video_id = created.get("id")
    result = {
        "videoId": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}",
        "studioUrl": f"https://studio.youtube.com/video/{video_id}/edit",
        "privacyStatus": created.get("status", {}).get("privacyStatus"),
        "publishAt": created.get("status", {}).get("publishAt"),
        "followups": [],
        "partial": False,
    }
    privacy_held(meta, result)
    followups = (
        ("thumbnail", thumb, lambda: youtube.set_thumbnail(video_id, thumb)),
        (
            "captions",
            track,
            lambda: youtube.upload_captions(video_id, track, captions_language),
        ),
        ("playlist", playlist, lambda: youtube.add_to_playlist(playlist, video_id)),
    )
    for name, wanted, action in followups:
        if not wanted:
            continue
        try:
            action()
            result["followups"].append({"step": name, "ok": True})
        except (transport.ApiError, transport.TransportError, youtube.ValidationError) as exc:
            result["partial"] = True
            entry = {"step": name, "ok": False, "error": str(exc)}
            hint = HINTS.get(getattr(exc, "reason", ""))
            if name == "thumbnail" and getattr(exc, "status", None) == 403 and not hint:
                hint = "Custom thumbnails need a phone-verified channel: https://www.youtube.com/verify"
            if hint:
                entry["hint"] = hint
            result["followups"].append(entry)
    return result


def update(video_id: str, changes: dict, *, approved: bool = False, dry_run: bool = False) -> dict:
    changes = check_update(changes)
    if youtube.goes_public(changes) and not approved:
        raise youtube.ValidationError(PUBLIC_REFUSAL)
    if dry_run:
        return {"dry_run": True, "videoId": video_id, "changes": changes}
    showing = changes.get("privacyStatus") in ("public", "unlisted") or "publishAt" in changes
    try:
        result = youtube.update_video(video_id, changes)
    except transport.ApiError as exc:
        # A refused visibility change with no better explanation is most often the audit lock.
        if showing and exc.status == 403 and exc.reason not in HINTS:
            raise transport.ApiError(exc.status, str(exc), "privacyLocked", exc.payload) from exc
        raise
    privacy_held(changes, result)
    return result


def set_thumbnail(video_id: str, file: str | Path) -> dict:
    return youtube.set_thumbnail(video_id, existing(file, "Thumbnail"))


def upload_captions(
    video_id: str, file: str | Path, language: str, name: str = "", draft: bool = False
) -> dict:
    return youtube.upload_captions(
        video_id, existing(file, "Captions file"), language, name=name, draft=draft
    )


def list_playlists(limit: int = 50) -> list:
    return youtube.list_playlists(limit=limit)


def create_playlist(title: str, description: str = "", privacy: str = "private") -> dict:
    return youtube.create_playlist(title, description, privacy)


def add_to_playlist(playlist_id: str, video_id: str) -> dict:
    return youtube.add_to_playlist(playlist_id, video_id)


# --------------------------------------------------------------------------
# Comments and analytics
# --------------------------------------------------------------------------


def list_comments(video_id: str | None = None, limit: int = 50, order: str = "time") -> list:
    channel_id = None if video_id else youtube.get_channel()["id"]
    return youtube.list_comments(video_id=video_id, channel_id=channel_id, limit=limit, order=order)


def reply(comment_id: str, text: str, *, approved: bool = False) -> dict:
    if not approved:
        raise youtube.ValidationError(REPLY_REFUSAL)
    return youtube.reply_to_comment(comment_id, text)


def analytics_report(
    preset: str = "channel",
    days: int = 28,
    start: str | None = None,
    end: str | None = None,
    video_id: str | None = None,
    limit: int | None = None,
    metrics: str | None = None,
    dimensions: str | None = None,
    filters: str | None = None,
    sort: str | None = None,
) -> dict:
    window = (start, end) if start and end else analytics.window(days, end)
    if metrics:
        filters = filters or (f"video=={video_id}" if video_id else None)
        return analytics.report(window[0], window[1], metrics, dimensions, filters, sort, limit)
    if preset not in analytics.PRESETS:
        raise ValueError(f"Unknown report {preset!r}. Use one of: {', '.join(analytics.PRESETS)}.")
    return analytics.preset(preset, window[0], window[1], video_id=video_id, max_results=limit)


# --------------------------------------------------------------------------
# Images and voice
# --------------------------------------------------------------------------


def generate_images(prompt: str, out_dir: str | Path, **options) -> dict:
    return images.generate(prompt, Path(out_dir).expanduser(), **options)


def fit_image(source: str | Path, destination: str | Path) -> dict:
    return images.fit(existing(source, "Image"), Path(destination).expanduser())


def contact_sheet(destination: str | Path, sources: list) -> dict:
    return images.contact_sheet(
        [existing(item, "Image") for item in sources], Path(destination).expanduser()
    )


def render_svg(source: str | Path, destination: str | Path) -> dict:
    return images.render_svg(existing(source, "SVG file"), Path(destination).expanduser())


def extract_frame(video: str | Path, at: str, destination: str | Path) -> dict:
    return images.frame(existing(video, "Video file"), at, Path(destination).expanduser())


def list_voices(search: str | None = None, limit: int = 30) -> dict:
    return voice.list_voices(search=search, limit=limit)


def narrate(
    text: str,
    destination: str | Path,
    voice_id: str | None = None,
    model: str | None = None,
    output_format: str = voice.DEFAULT_FORMAT,
) -> dict:
    return voice.generate(
        text, Path(destination).expanduser(), voice_id=voice_id, model=model,
        output_format=output_format,
    )  # fmt: skip
