"""YouTube Analytics API v2 reports for the signed-in channel."""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

from . import config, oauth, transport

# Ready-made reports. Any other combination can be requested with explicit options.
PRESETS = {
    "channel": {
        "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                   "subscribersGained,subscribersLost,likes,comments,shares",
    },
    "daily": {
        "metrics": "views,estimatedMinutesWatched,subscribersGained,subscribersLost",
        "dimensions": "day",
        "sort": "day",
    },
    "videos": {
        "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
                   "subscribersGained,likes,comments",
        "dimensions": "video",
        "sort": "-views",
        "max_results": 25,
    },
    "traffic": {
        "metrics": "views,estimatedMinutesWatched",
        "dimensions": "insightTrafficSourceType",
        "sort": "-views",
    },
    "retention": {
        "metrics": "audienceWatchRatio,relativeRetentionPerformance",
        "dimensions": "elapsedVideoTimeRatio",
        "sort": "elapsedVideoTimeRatio",
        "needs_video": True,
    },
}


def window(days: int, end: Optional[str] = None) -> tuple:
    last = date.fromisoformat(end) if end else date.today()
    return (last - timedelta(days=days)).isoformat(), last.isoformat()


def report(start: str, end: str, metrics: str, dimensions: Optional[str] = None,
           filters: Optional[str] = None, sort: Optional[str] = None,
           max_results: Optional[int] = None) -> dict:
    payload = transport.call_json(
        "GET",
        config.endpoint("CHANNELWRIGHT_ANALYTICS_API") + "/reports",
        params={
            "ids": "channel==MINE",
            "startDate": start,
            "endDate": end,
            "metrics": metrics,
            "dimensions": dimensions,
            "filters": filters,
            "sort": sort,
            "maxResults": max_results,
        },
        token=oauth.access_token(),
    )
    columns = [header.get("name") for header in payload.get("columnHeaders", [])]
    rows = [dict(zip(columns, row)) for row in payload.get("rows") or []]
    return {"startDate": start, "endDate": end, "columns": columns, "rows": rows}


def preset(name: str, start: str, end: str, video_id: Optional[str] = None,
           max_results: Optional[int] = None) -> dict:
    spec = PRESETS[name]
    filters = None
    if spec.get("needs_video"):
        if not video_id:
            raise ValueError(f"The '{name}' report needs --video VIDEO_ID.")
        filters = f"video=={video_id}"
    elif video_id:
        filters = f"video=={video_id}"
    return report(start, end, spec["metrics"], spec.get("dimensions"), filters,
                  spec.get("sort"), max_results or spec.get("max_results"))
