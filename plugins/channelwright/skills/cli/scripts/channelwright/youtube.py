"""YouTube Data API v3 operations used by the channelwright skills."""

from __future__ import annotations

import json
import mimetypes
import re
import sys
import uuid
from collections.abc import Callable, Iterable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlencode, urlparse

from . import config, oauth, transport


class ValidationError(Exception):
    """The request was refused locally, before anything was sent."""


PRIVACY_VALUES = ("private", "unlisted", "public")
LICENSE_VALUES = ("youtube", "creativeCommon")
MAX_THUMBNAIL_BYTES = 2 * 1024 * 1024
CHUNK_MULTIPLE = 256 * 1024

# Friendly metadata keys accepted in a meta JSON file.
SNIPPET_KEYS = (
    "title",
    "description",
    "tags",
    "categoryId",
    "defaultLanguage",
    "defaultAudioLanguage",
)
STATUS_KEYS = (
    "privacyStatus",
    "publishAt",
    "madeForKids",
    "containsSyntheticMedia",
    "embeddable",
    "license",
    "publicStatsViewable",
)
QUERY_KEYS = ("notifySubscribers",)
META_KEYS = SNIPPET_KEYS + STATUS_KEYS + QUERY_KEYS


def _api(method: str, path: str, params: dict | None = None, body=None):
    return transport.call_json(
        method,
        config.endpoint("CHANNELWRIGHT_YOUTUBE_API") + path,
        params=params,
        body=body,
        token=oauth.access_token(),
    )


def _int(value) -> int | None:
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


_DURATION = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def duration_seconds(iso: str | None) -> int | None:
    match = _DURATION.match(iso or "")
    if not match:
        return None
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


# --------------------------------------------------------------------------
# Channels and videos
# --------------------------------------------------------------------------


def get_channel(handle: str | None = None, channel_id: str | None = None) -> dict:
    params = {"part": "snippet,statistics,contentDetails,brandingSettings,status"}
    if handle:
        params["forHandle"] = handle if handle.startswith("@") else "@" + handle
    elif channel_id:
        params["id"] = channel_id
    else:
        params["mine"] = "true"
    items = _api("GET", "/channels", params).get("items") or []
    if not items:
        target = handle or channel_id or "the signed-in account"
        raise transport.ApiError(404, f"No YouTube channel found for {target}.", "channelNotFound")
    return summarize_channel(items[0])


def summarize_channel(item: dict) -> dict:
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})
    branding = item.get("brandingSettings", {})
    status = item.get("status", {})
    return {
        "id": item.get("id"),
        "title": snippet.get("title"),
        "handle": snippet.get("customUrl"),
        "description": snippet.get("description"),
        "country": snippet.get("country"),
        "publishedAt": snippet.get("publishedAt"),
        "subscribers": _int(stats.get("subscriberCount")),
        "subscribersHidden": stats.get("hiddenSubscriberCount"),
        "views": _int(stats.get("viewCount")),
        "videoCount": _int(stats.get("videoCount")),
        "uploadsPlaylist": item.get("contentDetails", {})
        .get("relatedPlaylists", {})
        .get("uploads"),
        "keywords": branding.get("channel", {}).get("keywords"),
        "trailerVideoId": branding.get("channel", {}).get("unsubscribedTrailer"),
        "hasBanner": bool(branding.get("image", {}).get("bannerExternalUrl")),
        "madeForKids": status.get("madeForKids"),
        "longUploadsStatus": status.get("longUploadsStatus"),
    }


def summarize_video(item: dict, full: bool = False) -> dict:
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})
    status = item.get("status", {})
    thumbs = snippet.get("thumbnails", {})
    thumbnail = next(
        (
            thumbs[size]["url"]
            for size in ("maxres", "standard", "high", "medium", "default")
            if size in thumbs and thumbs[size].get("url")
        ),
        None,
    )
    description = snippet.get("description") or ""
    video_id = item.get("id")
    return {
        "id": video_id,
        "url": f"https://www.youtube.com/watch?v={video_id}" if video_id else None,
        "title": snippet.get("title"),
        "publishedAt": snippet.get("publishedAt"),
        "durationSeconds": duration_seconds(item.get("contentDetails", {}).get("duration")),
        "views": _int(stats.get("viewCount")),
        "likes": _int(stats.get("likeCount")),
        "comments": _int(stats.get("commentCount")),
        "tags": snippet.get("tags") or [],
        "categoryId": snippet.get("categoryId"),
        "defaultLanguage": snippet.get("defaultLanguage"),
        "description": description if full else description[:300],
        "descriptionLength": len(description),
        "thumbnail": thumbnail,
        "privacyStatus": status.get("privacyStatus"),
        "publishAt": status.get("publishAt"),
        "uploadStatus": status.get("uploadStatus"),
        "madeForKids": status.get("madeForKids"),
        "containsSyntheticMedia": status.get("containsSyntheticMedia"),
        "embeddable": status.get("embeddable"),
        "license": status.get("license"),
    }


def get_videos(ids: Iterable[str], full: bool = False) -> list:
    ids = list(ids)
    videos = []
    for start in range(0, len(ids), 50):
        page = _api(
            "GET",
            "/videos",
            {
                "part": "snippet,statistics,contentDetails,status",
                "id": ",".join(ids[start : start + 50]),
            },
        )
        videos.extend(summarize_video(item, full=full) for item in page.get("items", []))
    return videos


def list_videos(playlist_id: str, limit: int = 50) -> list:
    """Most recent uploads first.

    Reads the uploads playlist, which costs far less quota than search.
    """
    ids: list = []
    page_token = None
    while len(ids) < limit:
        params = {
            "part": "contentDetails",
            "playlistId": playlist_id,
            "maxResults": min(50, limit - len(ids)),
            "pageToken": page_token,
        }
        page = _api("GET", "/playlistItems", params)
        ids.extend(item["contentDetails"]["videoId"] for item in page.get("items", []))
        page_token = page.get("nextPageToken")
        if not page_token:
            break
    return get_videos(ids)


# --------------------------------------------------------------------------
# Metadata
# --------------------------------------------------------------------------


def _parse_time(value: str) -> datetime:
    text = value.strip()
    if text.endswith(("Z", "z")):
        text = text[:-1] + "+00:00"
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ValidationError(
            f"publishAt '{value}' is not an ISO 8601 time such as 2026-01-15T17:00:00-06:00."
        ) from exc
    if moment.tzinfo is None:
        raise ValidationError("publishAt needs a time zone, for example 2026-01-15T17:00:00-06:00.")
    return moment.astimezone(UTC)


def tags_length(tags: Iterable[str]) -> int:
    """Approximate YouTube's 500-character tag budget (quoted when a tag has a space)."""
    tags = list(tags)
    return sum(len(tag) + (2 if " " in tag else 0) for tag in tags) + max(0, len(tags) - 1)


def validate_meta(meta: dict, *, require_declarations: bool) -> dict:
    """Check and normalise a metadata dictionary. Raises ValidationError listing every problem."""
    problems = []
    unknown = sorted(set(meta) - set(META_KEYS))
    if unknown:
        problems.append(f"unknown keys: {', '.join(unknown)} (allowed: {', '.join(META_KEYS)})")
    clean = {key: meta[key] for key in META_KEYS if key in meta and meta[key] is not None}

    title = clean.get("title")
    if title is not None:
        if not isinstance(title, str) or not title.strip():
            problems.append("title must be a non-empty string")
        elif len(title) > 100:
            problems.append(f"title is {len(title)} characters; YouTube allows 100")
        elif "<" in title or ">" in title:
            problems.append("title must not contain < or >")
    description = clean.get("description")
    if description is not None:
        if not isinstance(description, str):
            problems.append("description must be a string")
        elif len(description) > 5000:
            problems.append(f"description is {len(description)} characters; YouTube allows 5000")
        elif "<" in description or ">" in description:
            problems.append("description must not contain < or >")
    tags = clean.get("tags")
    if tags is not None:
        if not isinstance(tags, list) or not all(
            isinstance(tag, str) and tag.strip() for tag in tags
        ):
            problems.append("tags must be a list of non-empty strings")
        elif tags_length(tags) > 500:
            problems.append(f"tags use {tags_length(tags)} characters; YouTube allows 500 in total")
    if "categoryId" in clean:
        clean["categoryId"] = str(clean["categoryId"])
    privacy = clean.get("privacyStatus")
    if privacy is not None and privacy not in PRIVACY_VALUES:
        problems.append(f"privacyStatus must be one of {', '.join(PRIVACY_VALUES)}")
    if clean.get("license") is not None and clean["license"] not in LICENSE_VALUES:
        problems.append(f"license must be one of {', '.join(LICENSE_VALUES)}")
    for flag in (
        "madeForKids",
        "containsSyntheticMedia",
        "embeddable",
        "publicStatsViewable",
        "notifySubscribers",
    ):
        if flag in clean and not isinstance(clean[flag], bool):
            problems.append(f"{flag} must be true or false")
    if "publishAt" in clean:
        try:
            moment = _parse_time(str(clean["publishAt"]))
        except ValidationError as exc:
            problems.append(str(exc))
        else:
            if moment <= datetime.now(UTC):
                problems.append("publishAt must be in the future")
            if privacy not in (None, "private"):
                problems.append("a scheduled video must have privacyStatus private until publishAt")
            clean["publishAt"] = moment.strftime("%Y-%m-%dT%H:%M:%SZ")

    if require_declarations:
        if not clean.get("title"):
            problems.append("title is required")
        for flag, question in (
            ("madeForKids", "is this video made for kids?"),
            (
                "containsSyntheticMedia",
                "does it contain realistic altered or AI-generated content?",
            ),
        ):
            if flag not in clean:
                problems.append(
                    f"{flag} must be set explicitly: ask the channel owner ({question})"
                )
    if problems:
        raise ValidationError("Metadata problems:\n- " + "\n- ".join(problems))
    return clean


def goes_public(meta: dict) -> bool:
    """True when this metadata makes a video public now or on a schedule."""
    return meta.get("privacyStatus") == "public" or bool(meta.get("publishAt"))


def build_resource(meta: dict) -> dict:
    snippet = {key: meta[key] for key in SNIPPET_KEYS if key in meta}
    snippet.setdefault("categoryId", "22")
    status = {}
    for key in STATUS_KEYS:
        if key in meta:
            status["selfDeclaredMadeForKids" if key == "madeForKids" else key] = meta[key]
    status.setdefault("privacyStatus", "private")
    return {"snippet": snippet, "status": status}


# --------------------------------------------------------------------------
# Upload
# --------------------------------------------------------------------------


def _check_session_host(session_url: str, base: str) -> None:
    host = urlparse(session_url).hostname or ""
    base_host = urlparse(base).hostname or ""
    if config.is_loopback(base):
        allowed = config.is_loopback(session_url)
    else:
        allowed = host == base_host or host.endswith(".googleapis.com")
    if not allowed:
        raise transport.ApiError(
            502, "The upload session points at an unexpected host; refusing to send the video."
        )


def _received(headers) -> int:
    """Bytes the server has stored so far, from a 308 response's Range header."""
    value = headers.get("Range") if headers else None
    match = re.match(r"bytes=0-(\d+)$", value or "")
    return int(match.group(1)) + 1 if match else 0


def upload_video(
    path: Path,
    meta: dict,
    chunk_size: int = 8 * 1024 * 1024,
    progress: Callable[[int, int], None] | None = None,
    max_failures: int = 6,
) -> dict:
    """Resumable upload. Returns the created video resource."""
    size = path.stat().st_size
    if size == 0:
        raise ValidationError(f"{path} is empty.")
    if chunk_size % CHUNK_MULTIPLE:
        raise ValidationError("chunk size must be a multiple of 256 KiB")
    base = config.endpoint("CHANNELWRIGHT_UPLOAD_API")
    params = {"uploadType": "resumable", "part": "snippet,status"}
    if "notifySubscribers" in meta:
        params["notifySubscribers"] = "true" if meta["notifySubscribers"] else "false"
    content_type = mimetypes.guess_type(path.name)[0] or ""
    if not content_type.startswith("video/"):
        content_type = "video/*"

    status, headers, body = transport.raw(
        "POST",
        f"{base}/videos?{urlencode(params)}",
        headers={
            "Authorization": f"Bearer {oauth.access_token()}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(size),
            "X-Upload-Content-Type": content_type,
        },
        data=json.dumps(build_resource(meta)).encode("utf-8"),
    )
    session = headers.get("Location") if headers else None
    if status != 200 or not session:
        raise transport.parse_error(status, body)
    _check_session_host(session, base)

    sent = 0
    failures = 0
    with open(path, "rb") as handle:
        while True:
            handle.seek(sent)
            chunk = handle.read(chunk_size)
            last = sent + len(chunk) - 1
            try:
                status, headers, body = transport.raw(
                    "PUT",
                    session,
                    headers={
                        "Authorization": f"Bearer {oauth.access_token()}",
                        "Content-Length": str(len(chunk)),
                        "Content-Range": f"bytes {sent}-{last}/{size}",
                        "Content-Type": content_type,
                    },
                    data=chunk,
                    timeout=900,
                )
            except transport.TransportError:
                status, headers, body = None, None, b""

            if status in (200, 201):
                if progress:
                    progress(size, size)
                return json.loads(body.decode("utf-8"))
            if status == 308:
                stored = _received(headers)
                if stored > sent:
                    failures = 0
                else:
                    failures += 1  # The server accepted nothing new; do not spin forever.
                    if failures > max_failures:
                        raise transport.ApiError(
                            502, "The upload stopped making progress. Run it again to retry."
                        )
                sent = stored
                if progress:
                    progress(sent, size)
                continue
            if status is not None and status not in transport.RETRY_STATUSES:
                raise transport.parse_error(status, body)

            # Transient failure: wait, then ask the server how much it has.
            failures += 1
            if failures > max_failures:
                if status is None:
                    raise transport.TransportError(
                        "The upload kept losing its connection. Run it again to retry."
                    )
                raise transport.parse_error(status, body)
            transport.backoff(failures - 1)
            try:
                status, headers, body = transport.raw(
                    "PUT",
                    session,
                    headers={
                        "Authorization": f"Bearer {oauth.access_token()}",
                        "Content-Length": "0",
                        "Content-Range": f"bytes */{size}",
                    },
                    data=b"",
                    timeout=120,
                )
            except transport.TransportError:
                continue
            if status in (200, 201):
                return json.loads(body.decode("utf-8"))
            if status == 308:
                sent = _received(headers)


def print_progress(sent: int, total: int) -> None:
    percent = 100 * sent // total if total else 100
    print(f"uploaded {percent}% ({sent}/{total} bytes)", file=sys.stderr)
    sys.stderr.flush()


def update_video(video_id: str, changes: dict) -> dict:
    """Merge changes into the current snippet and status, then save."""
    page = _api("GET", "/videos", {"part": "snippet,status", "id": video_id})
    items = page.get("items") or []
    if not items:
        raise transport.ApiError(
            404, f"Video {video_id} was not found on the signed-in channel.", "videoNotFound"
        )
    current = items[0]
    parts = []
    body = {"id": video_id}
    if any(key in changes for key in SNIPPET_KEYS):
        snippet = current.get("snippet", {})
        merged = {key: snippet[key] for key in SNIPPET_KEYS if key in snippet}
        merged.update({key: changes[key] for key in SNIPPET_KEYS if key in changes})
        body["snippet"] = merged
        parts.append("snippet")
    if any(key in changes for key in STATUS_KEYS):
        status = current.get("status", {})
        merged = {
            key: status[key]
            for key in (
                "privacyStatus",
                "publishAt",
                "embeddable",
                "license",
                "publicStatsViewable",
                "selfDeclaredMadeForKids",
                "containsSyntheticMedia",
            )
            if key in status
        }
        for key in STATUS_KEYS:
            if key in changes:
                merged["selfDeclaredMadeForKids" if key == "madeForKids" else key] = changes[key]
        if changes.get("privacyStatus") in ("public", "unlisted") and "publishAt" not in changes:
            merged.pop("publishAt", None)
        body["status"] = merged
        parts.append("status")
    if not parts:
        raise ValidationError("Nothing to update: the metadata has no snippet or status fields.")
    saved = _api("PUT", "/videos", {"part": ",".join(parts)}, body)
    return get_videos([saved.get("id", video_id)], full=True)[0]


def set_thumbnail(video_id: str, path: Path) -> dict:
    data = path.read_bytes()
    if len(data) > MAX_THUMBNAIL_BYTES:
        raise ValidationError(
            f"{path.name} is {len(data)} bytes; keep thumbnails under 2 MB (run `image fit` first)."
        )
    suffix = path.suffix.lower()
    if suffix not in (".png", ".jpg", ".jpeg"):
        raise ValidationError("Thumbnails must be PNG or JPEG.")
    content_type = "image/png" if suffix == ".png" else "image/jpeg"
    base = config.endpoint("CHANNELWRIGHT_UPLOAD_API")
    status, _headers, body = transport.raw(
        "POST",
        f"{base}/thumbnails/set?{urlencode({'videoId': video_id, 'uploadType': 'media'})}",
        headers={"Authorization": f"Bearer {oauth.access_token()}", "Content-Type": content_type},
        data=data,
        timeout=300,
    )
    if not 200 <= status < 300:
        raise transport.parse_error(status, body)
    return {"videoId": video_id, "thumbnailSet": True, "bytes": len(data)}


def upload_captions(
    video_id: str, path: Path, language: str, name: str = "", draft: bool = False
) -> dict:
    boundary = "channelwright-" + uuid.uuid4().hex
    metadata = {
        "snippet": {"videoId": video_id, "language": language, "name": name, "isDraft": draft}
    }
    body = (
        (
            f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
            f"{json.dumps(metadata)}\r\n"
            f"--{boundary}\r\nContent-Type: application/octet-stream\r\n\r\n"
        ).encode()
        + path.read_bytes()
        + f"\r\n--{boundary}--\r\n".encode()
    )
    base = config.endpoint("CHANNELWRIGHT_UPLOAD_API")
    status, _headers, payload = transport.raw(
        "POST",
        f"{base}/captions?{urlencode({'uploadType': 'multipart', 'part': 'snippet'})}",
        headers={
            "Authorization": f"Bearer {oauth.access_token()}",
            "Content-Type": f"multipart/related; boundary={boundary}",
        },
        data=body,
        timeout=300,
    )
    if not 200 <= status < 300:
        raise transport.parse_error(status, payload)
    result = json.loads(payload.decode("utf-8")) if payload else {}
    return {"videoId": video_id, "captionId": result.get("id"), "language": language}


# --------------------------------------------------------------------------
# Playlists
# --------------------------------------------------------------------------


def list_playlists(limit: int = 50) -> list:
    playlists: list = []
    page_token = None
    while len(playlists) < limit:
        page = _api(
            "GET",
            "/playlists",
            {
                "part": "snippet,status,contentDetails",
                "mine": "true",
                "maxResults": min(50, limit - len(playlists)),
                "pageToken": page_token,
            },
        )
        for item in page.get("items", []):
            playlists.append(
                {
                    "id": item.get("id"),
                    "title": item.get("snippet", {}).get("title"),
                    "description": item.get("snippet", {}).get("description"),
                    "privacyStatus": item.get("status", {}).get("privacyStatus"),
                    "videoCount": item.get("contentDetails", {}).get("itemCount"),
                }
            )
        page_token = page.get("nextPageToken")
        if not page_token:
            break
    return playlists


def create_playlist(title: str, description: str = "", privacy: str = "private") -> dict:
    if privacy not in PRIVACY_VALUES:
        raise ValidationError(f"privacy must be one of {', '.join(PRIVACY_VALUES)}")
    item = _api(
        "POST",
        "/playlists",
        {"part": "snippet,status"},
        {
            "snippet": {"title": title, "description": description},
            "status": {"privacyStatus": privacy},
        },
    )
    return {"id": item.get("id"), "title": title, "privacyStatus": privacy}


def add_to_playlist(playlist_id: str, video_id: str) -> dict:
    item = _api(
        "POST",
        "/playlistItems",
        {"part": "snippet"},
        {
            "snippet": {
                "playlistId": playlist_id,
                "resourceId": {"kind": "youtube#video", "videoId": video_id},
            },
        },
    )
    return {"playlistId": playlist_id, "videoId": video_id, "playlistItemId": item.get("id")}


# --------------------------------------------------------------------------
# Comments
# --------------------------------------------------------------------------


def list_comments(
    video_id: str | None = None, channel_id: str | None = None, limit: int = 50, order: str = "time"
) -> list:
    threads: list = []
    page_token = None
    while len(threads) < limit:
        params = {
            "part": "snippet",
            "maxResults": min(100, limit - len(threads)),
            "order": order,
            "textFormat": "plainText",
            "pageToken": page_token,
        }
        if video_id:
            params["videoId"] = video_id
        else:
            params["allThreadsRelatedToChannelId"] = channel_id
        page = _api("GET", "/commentThreads", params)
        for item in page.get("items", []):
            snippet = item.get("snippet", {})
            top = snippet.get("topLevelComment", {})
            comment = top.get("snippet", {})
            threads.append(
                {
                    "threadId": item.get("id"),
                    "commentId": top.get("id"),
                    "videoId": snippet.get("videoId"),
                    "author": comment.get("authorDisplayName"),
                    "text": comment.get("textDisplay"),
                    "likes": comment.get("likeCount"),
                    "replies": snippet.get("totalReplyCount"),
                    "publishedAt": comment.get("publishedAt"),
                }
            )
        page_token = page.get("nextPageToken")
        if not page_token:
            break
    return threads


def reply_to_comment(parent_id: str, text: str) -> dict:
    text = text.strip()
    if not text:
        raise ValidationError("The reply text is empty.")
    item = _api(
        "POST",
        "/comments",
        {"part": "snippet"},
        {
            "snippet": {"parentId": parent_id, "textOriginal": text},
        },
    )
    return {"replyId": item.get("id"), "parentId": parent_id, "posted": True}
