"""解析 YouTube 的列表和详情响应。"""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

from .aliases import extract_description_aliases


def parse_duration_text(text: str) -> int:
    """将 '3:45' 或 '1:02:10' 转为秒数。"""
    if not text:
        return 0
    parts = [p.strip() for p in text.strip().split(":")]
    if not all(p.isdigit() for p in parts):
        return 0
    sec = 0
    for p in parts:
        sec = sec * 60 + int(p)
    return sec


def parse_english_date(text: str) -> str:
    """将中/英/日 YouTube 日期文本（如 '2024/03/22に公開済み' / '2024年3月22日' / 'Aug 15, 2026'）转为 'YYYY-MM-DD'。"""
    if not text:
        return ""
    # 1. 日文/ISO 斜杠或连字符格式：2024/03/22、2024/3/5、2024-03-22
    m_ymd = re.search(r"(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})", text)
    if m_ymd:
        return f"{int(m_ymd.group(1)):04d}-{int(m_ymd.group(2)):02d}-{int(m_ymd.group(3)):02d}"
    # 2. 日文/中文年月日格式：2024年3月22日
    m_jp = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if m_jp:
        return f"{int(m_jp.group(1)):04d}-{int(m_jp.group(2)):02d}-{int(m_jp.group(3)):02d}"
    # 3. 英文月份格式：Premiered Aug 11, 2026 / Aug 15, 2026
    m = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2}),\s*(\d{4})", text)
    if not m:
        return ""
    months = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }
    return f"{int(m.group(3)):04d}-{months[m.group(1)]:02d}-{int(m.group(2)):02d}"


def parse_compact_views(text: str) -> int:
    """将 YouTube 列表卡片的中/英/日播放量（'8.1M views' / '1098万回視聴' / '1.8億回視聴' / '12,345 回視聴'）解析为整数。"""
    if not text:
        return 0
    t = text.strip().replace(",", "")
    # 日文格式：1.8億回視聴 / 1098万回視聴 / 12345回視聴
    m_ja = re.search(r"([\d.]+)\s*(億|万)?\s*回視聴", t)
    if m_ja:
        val = float(m_ja.group(1))
        unit = m_ja.group(2) or ""
        mult = {"万": 10_000, "億": 100_000_000}.get(unit, 1)
        return int(round(val * mult))
    m = re.search(r"([\d.]+)\s*([KMB])?\s*views?", t, flags=re.I)
    if not m:
        return 0
    val = float(m.group(1))
    unit = (m.group(2) or "").upper()
    mult = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}.get(unit, 1)
    return int(round(val * mult))


def parse_relative_date(text: str) -> str:
    """将 '4 months ago' / '2 年前' / '3 か月前' / '5 日前' 粗略换算为 YYYY-MM-DD 供无精确日期时保底展示。"""
    if not text:
        return ""
    m_ja = re.search(r"(\d+)\s*(年|か月|ヶ月|週間|日|時間)\s*前", text)
    if m_ja:
        n = int(m_ja.group(1))
        unit = m_ja.group(2)
        days_map = {"年": 365, "か月": 30, "ヶ月": 30, "週間": 7, "日": 1, "時間": 0}
        days = n * days_map.get(unit, 1)
        dt = datetime.fromtimestamp(time.time() - days * 86400, tz=timezone.utc)
        return dt.strftime("%Y-%m-%d")
    m = re.search(r"(\d+)\s*(year|month|week|day|hour)", text, flags=re.I)
    if not m:
        return ""
    n = int(m.group(1))
    unit = m.group(2).lower()
    days = n * {"year": 365, "month": 30, "week": 7, "day": 1, "hour": 0}[unit]
    dt = datetime.fromtimestamp(time.time() - days * 86400, tz=timezone.utc)
    return dt.strftime("%Y-%m-%d")


def _objects(obj: Any, *, stop_at: str | None = None) -> Iterator[dict[str, Any]]:
    """按响应顺序遍历对象。找到指定字段后跳过本对象的下级内容。"""
    if isinstance(obj, dict):
        yield obj
        if stop_at and stop_at in obj:
            return
        children = obj.values()
    elif isinstance(obj, list):
        children = obj
    else:
        return
    for child in children:
        yield from _objects(child, stop_at=stop_at)


def _text_runs(field: dict[str, Any]) -> str:
    return "".join(run.get("text", "") for run in field.get("runs", []))


def merge_video_hint(hints: dict[str, dict[str, Any]], vid: str, incoming: dict[str, Any]) -> None:
    """不同列表可能包含同一视频。保留各字段首个非空值，任意来源的音乐徽章均有效。"""
    current = hints.setdefault(vid, {
        "title": "", "duration": 0, "isMusic": False, "views": 0, "channel": "", "publishDate": "",
    })
    for key in ("title", "duration", "views", "channel", "publishDate"):
        if incoming.get(key) and not current[key]:
            current[key] = incoming[key]
    if incoming.get("isMusic"):
        current["isMusic"] = True


def _lockup_hint(card: dict[str, Any]) -> dict[str, Any]:
    lmeta = card.get("metadata", {}).get("lockupMetadataViewModel", {})
    title = lmeta.get("title", {}).get("content", "")
    views = 0
    pub_date = ""
    ch_name = ""
    rows = lmeta.get("metadata", {}).get("contentMetadataViewModel", {}).get("metadataRows", [])
    for r_idx, row in enumerate(rows):
        for part in row.get("metadataParts", []):
            ptxt = part.get("text", {}).get("content", "").strip()
            if not ptxt:
                continue
            if "view" in ptxt.lower() or "回視聴" in ptxt:
                v = parse_compact_views(ptxt)
                if v > 0:
                    views = v
            elif "ago" in ptxt.lower() or "前" in ptxt:
                pub_date = parse_relative_date(ptxt)
            elif r_idx == 0 and not ch_name:
                ch_name = ptxt

    dur_sec = 0
    is_music_badge = False
    overlays = card.get("contentImage", {}).get("thumbnailViewModel", {}).get("overlays", [])
    for ov in overlays:
        badges = ov.get("thumbnailBottomOverlayViewModel", {}).get("badges", [])
        for b in badges:
            tb = b.get("thumbnailBadgeViewModel", {})
            txt = tb.get("text", "")
            if txt and ":" in txt:
                dur_sec = parse_duration_text(txt)
            for src in tb.get("icon", {}).get("sources", []):
                if src.get("clientResource", {}).get("imageName") == "MUSIC":
                    is_music_badge = True
    return {
        "title": title, "duration": dur_sec, "isMusic": is_music_badge,
        "views": views, "channel": ch_name, "publishDate": pub_date,
    }


def _renderer_hint(card: dict[str, Any]) -> dict[str, Any]:
    title_field = card.get("title", {})
    title = _text_runs(title_field) or title_field.get("simpleText", "")
    duration = int(card.get("lengthSeconds") or 0)
    if not duration:
        duration = parse_duration_text(card.get("lengthText", {}).get("simpleText", ""))
    if not duration:
        for overlay in card.get("thumbnailOverlays", []):
            label = overlay.get("thumbnailOverlayTimeStatusRenderer", {}).get("text", {}).get("simpleText", "")
            if label:
                duration = parse_duration_text(label)
                break
    views = card.get("viewCountText", {}).get("simpleText", "") or card.get("shortViewCountText", {}).get("simpleText", "")
    return {
        "title": title,
        "duration": duration,
        "views": parse_compact_views(views),
        "channel": _text_runs(card.get("shortBylineText", {})),
        "publishDate": parse_relative_date(card.get("publishedTimeText", {}).get("simpleText", "")),
    }


def extract_browse_video_hints(obj: Any, hints: dict[str, dict[str, Any]]) -> None:
    """兼容频道视频和播放列表的新旧卡片格式。"""
    for item in _objects(obj):
        lockup = item.get("lockupViewModel")
        if isinstance(lockup, dict):
            vid = lockup.get("contentId", "")
            if isinstance(vid, str) and len(vid) == 11 and not vid.startswith("PL"):
                merge_video_hint(hints, vid, _lockup_hint(lockup))

        for key in ("videoRenderer", "playlistVideoRenderer", "gridVideoRenderer"):
            card = item.get(key)
            if isinstance(card, dict) and card.get("videoId"):
                merge_video_hint(hints, card["videoId"], _renderer_hint(card))


def extract_continuation_tokens(obj: Any) -> list[str]:
    tokens: list[str] = []
    for item in _objects(obj):
        if "continuationItemRenderer" in item:
            raw = json.dumps(item["continuationItemRenderer"], separators=(",", ":"))
            tokens.extend(re.findall(r'"token":"([^"]+)"', raw))
    return tokens


def _secondary_description(secondary: dict[str, Any]) -> str:
    return (secondary.get("attributedDescription") or {}).get("content") or _text_runs(secondary.get("description") or {})


def _extract_next_description(data: Any) -> str:
    for item in _objects(data):
        secondary = item.get("videoSecondaryInfoRenderer")
        if isinstance(secondary, dict):
            text = _secondary_description(secondary)
            if text:
                return text
        expandable = item.get("expandableVideoDescriptionBodyRenderer")
        if isinstance(expandable, dict):
            text = (expandable.get("attributedDescriptionBodyText") or {}).get("content", "")
            if text:
                return text
        attributed = item.get("attributedDescription")
        if isinstance(attributed, dict) and attributed.get("content"):
            return attributed["content"]
    return ""


def parse_description(
    data: Any, title_ja: str, title_en: str, *, include_title: bool
) -> tuple[bool, str, list[str]]:
    description = _extract_next_description(data)
    found_title = ""
    if include_title:
        for item in _objects(data, stop_at="videoPrimaryInfoRenderer"):
            primary = item.get("videoPrimaryInfoRenderer")
            if primary is not None:
                if primary:
                    found_title = _text_runs(primary.get("title", {})).strip()
                break
    aliases = extract_description_aliases(description, title_ja=found_title or title_ja, title_en=title_en)
    return True, found_title, aliases


def _video_views(counts: dict[str, Any]) -> int:
    """详情页优先采用精确数值，列表缩写只作兜底。"""
    original = int(re.sub(r"[^\d]", "", str(counts.get("originalViewCount") or "")) or 0)
    if original:
        return original

    text = str(counts.get("viewCount", {}).get("simpleText", "") or "").strip()
    if text:
        if re.search(r"[万億KMB]", text, flags=re.I):
            views = parse_compact_views(text)
        else:
            views = int(re.sub(r"[^\d]", "", text) or 0)
        if views:
            return views

    for key in ("shortViewCount", "extraShortViewCount"):
        text = str(counts.get(key, {}).get("simpleText", "") or "").strip()
        views = parse_compact_views(text)
        if views:
            return views
    return 0


def parse_video_metadata(data: Any, vid: str, hint_duration: int = 0) -> dict[str, Any]:
    # 推荐视频也可能带播放状态。仅信本次请求顶层的明确信号。
    playback = data.get("playabilityStatus") if isinstance(data, dict) else None
    status = playback.get("status") if isinstance(playback, dict) else None
    if status == "UNPLAYABLE":
        return {"videoId": vid, "ok": False, "reason": "playback_unavailable", "fetchedAt": int(time.time())}
    if status == "ERROR":
        return {"videoId": vid, "ok": False, "reason": "playback_error"}

    primary = secondary = None
    for item in _objects(data):
        if primary is None:
            primary = item.get("videoPrimaryInfoRenderer")
        if secondary is None:
            secondary = item.get("videoSecondaryInfoRenderer")
        if primary is not None and secondary is not None:
            break
    field = primary.get("title") if isinstance(primary, dict) else None
    title = (_text_runs(field) or field.get("simpleText") or "").strip() if isinstance(field, dict) else ""
    if not title:
        return {"videoId": vid, "ok": False, "reason": "incomplete_metadata"}

    views = _video_views(primary.get("viewCount", {}).get("videoViewCountRenderer", {}))
    if views <= 0:
        return {"videoId": vid, "ok": False, "reason": "no_views_in_next"}
    pub_date = parse_english_date(primary.get("dateText", {}).get("simpleText", ""))

    author = ""
    description = ""
    if secondary:
        owner = secondary.get("owner", {}).get("videoOwnerRenderer", {})
        author = _text_runs(owner.get("title", {}))
        description = _secondary_description(secondary)

    aliases = extract_description_aliases(description, title_ja=title)
    now_ts = int(time.time())
    return {
        "videoId": vid,
        "ok": True,
        "views": views,
        "ytTitle": title,
        "titleJa": title,
        "descAliases": aliases,
        "descFetchedAt": now_ts,
        "channel": author,
        "publishDate": pub_date,
        "duration": int(hint_duration or 0),
        "fetchedAt": now_ts,
        "jaFetchedAt": now_ts,
    }
