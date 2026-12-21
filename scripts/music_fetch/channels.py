"""频道视频、歌单和专辑分页。第一页可能只有导航，没有条目。"""
from __future__ import annotations

import json
import re
import time
import urllib.parse
from collections.abc import Callable
from typing import Any, NamedTuple

from . import client, youtube_parse
from .cache import Entries


class PageLimits(NamedTuple):
    channel: int
    playlist: int

    @classmethod
    def from_cli(cls, max_pages: int) -> PageLimits:
        return cls(500, 100) if max_pages == 0 else cls(max(1, max_pages), 6)


def resolve_channel(handle: str) -> str:
    if not handle:
        return ""
    url = "https://www.youtube.com/" + urllib.parse.quote(handle, safe="@.")
    try:
        response = client.yt_innertube_post("navigation/resolve_url", {"url": url, "context": client.YT_CLIENT_CTX})
        return response.get("endpoint", {}).get("browseEndpoint", {}).get("browseId", "")
    except Exception:
        return ""


def _browse(
    first: dict[str, str],
    max_pages: int,
    consume: Callable[[dict[str, Any]], int],
    *,
    max_items: int | None = None,
    delay: float = 0,
) -> None:
    """consume 返回本页新增数。请求失败时保留已读取的页，解析失败仍向上报告。"""
    used: set[str] = set()
    page = first
    total = 0
    for index in range(max_pages):
        try:
            data = client.yt_innertube_post("browse", {**page, "context": client.YT_CLIENT_CTX})
        except Exception:
            break
        added = consume(data)
        total += added
        if (max_items is not None and total >= max_items) or (index and not added):
            break
        token = next((t for t in youtube_parse.extract_continuation_tokens(data) if t not in used), None)
        if not token:
            break
        used.add(token)
        page = {"continuation": token}
        if delay:
            time.sleep(delay)


def _video_ids(
    first: dict[str, str], max_pages: int, hints_out: Entries | None, *, delay: float = 0
) -> list[str]:
    videos: dict[str, None] = {}

    def collect(data: dict[str, Any]) -> int:
        if hints_out is not None:
            youtube_parse.extract_browse_video_hints(data, hints_out)
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        before = len(videos)
        for vid in re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', text):
            videos[vid] = None
        return len(videos) - before

    _browse(first, max_pages, collect, delay=delay)
    return list(videos)


def fetch_channel_video_ids(
    handle: str, channel_id: str = "", max_pages: int = 12, hints_out: Entries | None = None
) -> tuple[str, list[str]]:
    bid = channel_id or resolve_channel(handle)
    if not bid:
        return "", []
    first = {"browseId": bid, "params": "EgZ2aWRlb3PyBgQKAjoA"}
    return bid, _video_ids(first, max_pages, hints_out, delay=0.1)


def fetch_playlist_video_ids(
    playlist_id: str, max_pages: int = 6, hints_out: Entries | None = None
) -> list[str]:
    return _video_ids({"browseId": "VL" + playlist_id}, max_pages, hints_out)


def get_channel_music_playlists(
    channel_id: str,
    max_pages: int = 8,
    unmatched_out: list[tuple[str, str]] | None = None,
) -> list[tuple[str, str, str]]:
    raw_pls: list[tuple[str, str]] = []
    seen: set[str] = set()

    def walk(o: Any) -> int:
        added_here = 0
        if isinstance(o, dict):
            if "gridPlaylistRenderer" in o:
                g = o["gridPlaylistRenderer"]
                pid = g.get("playlistId", "")
                t = "".join(r.get("text", "") for r in g.get("title", {}).get("runs", [])) or g.get("title", {}).get("simpleText", "")
                if pid and pid not in seen:
                    seen.add(pid)
                    raw_pls.append((pid, t))
                    added_here += 1
            if "lockupViewModel" in o:
                lv = o["lockupViewModel"]
                pid = lv.get("contentId", "")
                if (pid.startswith("PL") or pid.startswith("OLAK5uy_")) and pid not in seen:
                    t = lv.get("metadata", {}).get("lockupMetadataViewModel", {}).get("title", {}).get("content", "")
                    seen.add(pid)
                    raw_pls.append((pid, t))
                    added_here += 1
            for v in o.values():
                added_here += walk(v)
        elif isinstance(o, list):
            for v in o:
                added_here += walk(v)
        return added_here

    first = {"browseId": channel_id, "params": "EglwbGF5bGlzdHPyBgoKCEIGCgIQaCIA"}
    _browse(first, max_pages, walk)
    exclude_pl = re.compile(
        r"歌枠|karaoke|singing\s*stream|stream|3d\s*live|live\s*archive|shorts|ショート|ゲーム|game|雑談|talk|asmr|切り抜き|clip|animation|アニメ|漫画|radio|ラジオ|music\s*space|rhythm\s*game|minecraft|dance|踊って|お知らせ|告知|コラボ配信|コラボ(?!.*(?:歌|曲|cover|mv|music))|instrumental|off\s*vocal|bgm|soundtrack|ost\b",
        flags=re.I,
    )
    include_pl = re.compile(
        r"オリジナル|オリ曲|original|歌ってみた|うたってみた|カバー|cover|music\s*video|\bmv\b|song|音楽|楽曲|歌動画|うた動画|うた(?![枠い])|歌(?![枠い])|single|album|ep\b|discography|release|midnight\s*grand\s*orchestra|mgo\b|music(?!\s*space)|参加楽曲|参加曲|タイアップ|コラボ曲|ソロ曲|テーマ曲",
        flags=re.I,
    )

    music_pls: list[tuple[str, str, str]] = []
    for pid, title in raw_pls:
        if not title or exclude_pl.search(title):
            continue
        if not include_pl.search(title):
            if unmatched_out is not None:
                unmatched_out.append((pid, title))
            continue
        tl = title.lower()
        if re.search(r"カバー|cover|歌ってみた|うたってみた", tl):
            hint = "cover"
        elif re.search(r"オリジナル|オリ曲|original|midnight\s*grand\s*orchestra|single|album|discography|release", tl):
            hint = "original"
        else:
            hint = "mixed"
        music_pls.append((pid, title, hint))
    return music_pls


def fetch_channel_releases_video_ids(
    channel_id: str, max_releases: int = 40, hints_out: Entries | None = None
) -> list[str]:
    albums: dict[str, None] = {}

    def collect(data: dict[str, Any]) -> int:
        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        before = len(albums)
        for pid in re.findall(r'"(OLAK5uy_[A-Za-z0-9_-]+)"', text):
            albums[pid] = None
        return len(albums) - before

    first = {"browseId": channel_id, "params": "EghyZWxlYXNlc_IGBQoDsgEA"}
    _browse(first, 4, collect, max_items=max_releases)
    videos: dict[str, None] = {}
    for pid in list(albums)[:max_releases]:
        for vid in fetch_playlist_video_ids(pid, max_pages=2, hints_out=hints_out):
            videos[vid] = None
    return list(videos)
