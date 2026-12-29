"""视频缓存的有效期、写回和失败处理。每次抓取使用独立实例。"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

Entries = dict[str, dict[str, Any]]


def _unplayable(entry: dict[str, Any]) -> bool:
    return not entry.get("ok") and entry.get("reason") == "playback_unavailable"


def _previous_english(previous: dict[str, Any], title_ja: str, *, infer: bool = True) -> str:
    english = (previous.get("titleEn") or "").strip()
    if english or not infer:
        return english
    old_title = (previous.get("ytTitle") or "").strip()
    old_ja = (previous.get("titleJa") or "").strip()
    return old_title if old_title not in (old_ja, title_ja.strip()) else ""


class VideoCache:
    def __init__(self, path: Path, *, refresh_views: bool, ttl_sec: float):
        self.path = path
        self.refresh_views = refresh_views
        self.ttl_sec = ttl_sec
        self.entries: Entries = {}
        self._published: Entries = {}
        if path.exists():
            try:
                raw = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return
            if isinstance(raw, dict):
                self.entries = {key: entry for key, entry in raw.items() if isinstance(entry, dict)}

    def remember_catalog(self, catalog: dict[str, Any]) -> None:
        """曲库提供同一视频的英文名和已知时长，详情请求失败时也可恢复上次记录。"""
        for section in (catalog, catalog.get("akatsuki") or {}):
            for song in section.get("songs", []):
                vid = song["id"]
                self._published.setdefault(vid, song)
                if vid in self.entries:
                    self._keep_known_fields(vid, self.entries[vid])

    def _keep_known_fields(self, vid: str, entry: dict[str, Any]) -> None:
        if not entry.get("ok"):
            return
        song = self._published.get(vid, {})
        english = (song.get("title_en") or "").strip()
        if english and not entry.get("titleEn") and english != (song.get("title_ja") or song.get("title")):
            entry["titleEn"] = english
        known_aliases = [str(a).strip() for a in (song.get("aliases") or []) if str(a).strip()]
        if known_aliases:
            cur_aliases = [str(a).strip() for a in (entry.get("descAliases") or []) if str(a).strip()]
            seen = {a.lower() for a in cur_aliases}
            for alias in known_aliases:
                if alias.lower() not in seen:
                    seen.add(alias.lower())
                    cur_aliases.append(alias)
            entry["descAliases"] = cur_aliases
        if int(entry.get("duration") or 0) > 0:
            return
        previous = self.entries.get(vid, {})
        seconds = int(previous.get("duration") or 0) if previous.get("ok") else 0
        if seconds <= 0:
            seconds = int(song.get("duration") or 0)
        if seconds > 0:
            entry["duration"] = seconds

    def can_use_channel_hint(self, vid: str) -> bool:
        # 列表里的播放量可能是约数。待重试的精确记录要等详情请求成功才替换。
        return not self.refresh_views and not self.entries.get(vid, {}).get("retryPending")

    def _last_good(self, vid: str, previous: dict[str, Any]) -> dict[str, Any] | None:
        if previous.get("ok") and int(previous.get("views") or 0) > 0:
            return previous
        song = self._published.get(vid)
        if not song or _unplayable(previous) or not song.get("title") or int(song.get("views") or 0) <= 0:
            return None
        # 曲库里的 ytTitle 是副标题。上一次抓到的视频标题在 title_ja 或 title 中。
        title = song.get("title_ja") or song["title"]
        return {
            "videoId": vid, "ok": True, "views": song["views"],
            "ytTitle": title, "titleJa": title,
            "descAliases": song.get("aliases") or [], "channel": song.get("channel", ""),
            "publishDate": song.get("publishDate", ""), "duration": song.get("duration", 0),
        }

    def save(self) -> None:
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.entries, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)

    def needs_refresh(self, vid: str, now: int) -> bool:
        """只有明确的播放限制才可短暂跳过。旧版 truly_unavailable 也可能只是响应不完整。"""
        entry = self.entries.get(vid)
        if self.refresh_views or not entry or entry.get("retryPending"):
            return True
        fetched = entry.get("fetchedAt")
        if type(fetched) is not int or not 0 < fetched <= now:
            return True
        if entry.get("ok"):
            return now - fetched > self.ttl_sec
        return not (_unplayable(entry) and now - fetched < self.ttl_sec)

    def needs_channel_refresh(self, vid: str, now: int) -> bool:
        if self.needs_refresh(vid, now):
            return True
        entry = self.entries[vid]
        return bool(entry.get("ok")) and int(entry.get("views") or 0) <= 0

    def store_metadata(self, vid: str, meta: dict[str, Any], *, infer_english: bool = True) -> None:
        previous = self.entries.get(vid) or {}
        if not meta.get("ok"):
            if not _unplayable(meta):
                fallback = self._last_good(vid, previous)
                if fallback:
                    meta = {**fallback, "retryPending": True}
        elif not meta.get("titleEn"):
            english = _previous_english(previous, meta.get("titleJa") or meta.get("ytTitle") or "", infer=infer_english)
            if english:
                meta["titleEn"] = english
        self._keep_known_fields(vid, meta)
        self.entries[vid] = meta

    def store_channel_hint(self, vid: str, hint: dict[str, Any], channel: str, now: int) -> None:
        self.store_metadata(vid, {
            "videoId": vid,
            "ok": True,
            "views": int(hint["views"]),
            "ytTitle": hint["title"],
            "titleJa": hint["title"],
            "channel": channel,
            "publishDate": hint.get("publishDate", ""),
            "duration": int(hint.get("duration") or 0),
            "fetchedAt": now,
            "fromBrowse": True,
        })

    def store_akatsuki(self, vid: str, meta: dict[str, Any], hint: dict[str, Any], now: int) -> None:
        self.store_metadata(vid, meta, infer_english=False)
        if self.entries[vid].get("ok") or _unplayable(meta):
            return
        if hint.get("title") and int(hint.get("views") or 0) > 0:
            self.store_channel_hint(vid, hint, hint.get("channel", ""), now)
            self.entries[vid]["retryPending"] = True

    def store_title(self, vid: str, ok: bool, title: str, error: str) -> None:
        updated = dict(self.entries.get(vid) or {})
        if ok and title:
            english = _previous_english(updated, title)
            if english:
                updated["titleEn"] = english
            updated["titleJa"] = title
            updated["jaFetchedAt"] = int(time.time())
            updated.pop("jaLastError", None)
        else:
            updated["jaLastError"] = error or "oembed_failed"
        self.entries[vid] = updated

    def store_description(self, vid: str, ok: bool, title: str, aliases: list[str]) -> None:
        updated = dict(self.entries.get(vid) or {})
        if ok:
            updated["descAliases"] = aliases
            updated["descFetchedAt"] = int(time.time())
            updated.pop("descLastError", None)
            if title and not updated.get("titleJa"):
                updated["titleJa"] = title
                updated["jaFetchedAt"] = int(time.time())
        else:
            updated["descLastError"] = "next_403_or_err"
        self.entries[vid] = updated

    def refine(self, vid: str, meta: dict[str, Any]) -> bool:
        if _unplayable(meta):
            self.entries[vid] = meta
            return False
        if not meta.get("ok") or int(meta.get("views") or 0) <= 0:
            return False
        meta.pop("fromBrowse", None)
        self.store_metadata(vid, meta, infer_english=False)
        return True

    def fill_duration(self, vid: str, duration: int, exact_views: int) -> None:
        entry = self.entries[vid]
        if duration > 0:
            entry["duration"] = duration
        if exact_views > 0 and entry.get("fromBrowse"):
            entry["views"] = exact_views
