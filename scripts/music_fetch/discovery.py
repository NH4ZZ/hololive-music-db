"""从上传列表、歌单、发行专辑和合作频道发现歌曲。已有视频只补署名。"""
from __future__ import annotations

import concurrent.futures
import json
import re
import time
import urllib.parse
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, NamedTuple

from . import channels, classification, client, members as names, metadata, youtube_parse
from .cache import Entries, VideoCache

MEMBER_CHANNELS_PATH = Path(__file__).resolve().parents[2] / "data" / "member_channels.json"

OFFICIAL_GROUP_HANDLES: list[tuple[str, str]] = [
    ("@hololive", "UCJFZiqLMntJufDCHc6bQixg"),
    ("@hololiveEnglish", "UCotXwY6s8pWmuWd_snKYjhg"),
    ("@hololiveIndonesia", "UCfrWoRGlawPQDQxxeIDRP0Q"),
    ("@hololiveDEV_IS", ""),
    ("@hololiveDEV_IS_ReGLOSS", ""),
    ("@hololiveDEV_IS_FLOWGLOW", ""),
    ("@hololive_asobimawaritai", ""),
    ("@BlueJourney_hololive", ""),
    ("@MidnightGrandOrchestra", ""),
]

EXTERNAL_LABEL_SEARCH_TARGETS: list[tuple[str, list[str]]] = [
    ("@The_FirstTake", ["hololive", "Hoshimachi Suisei", "星街すいせい", "Mori Calliope", "Tokino Sora", "AZKi"]),
    ("@DECO27", ["holo*27", "ホロライブ", "hololive"]),
    ("@HoneyWorksOfficial", ["ホロライブ", "hololive", "ホロハニ"]),
    ("@toysfactoryjp", ["星街すいせい", "Midnight Grand Orchestra", "hololive", "ホロライブ"]),
    ("@VictorMusicChannel", ["ときのそら", "AZKi", "hololive", "ホロライブ"]),
    ("@universalmusicjapan", ["Mori Calliope", "Blue Journey", "hololive", "ホロライブ"]),
    ("@hololiverecords", ["hololive", "ホロライブ"]),
]

# 极少数 Wiki Infobox 模板写法特殊的成员兜底 Channel ID
FALLBACK_MEMBER_CHANNELS: dict[str, str] = {
    "Hoshimachi Suisei": "UC5CwaMl1eIgY8h02uZw7u8A",
    "Nakiri Ayame": "UC7fk0CB07ly8oSl0aqKkqFg",
    "Watson Amelia": "UCyl1z3jo3XHR1riLFKG5UAg",
    "Achichi Mela": "UC8eitCE9Z6EwUCs-VUi1blg",
    "Sorashina Sopia": "UCROQtXcp2loQEmvpe5rhJzQ",
    "Suzuna Tsuzuri": "UCy9mgxB8pn2C4aNK_MPthDQ",
    "Hyakuto Kyoko": "UCSjQDxud2HkAO2DVD3lwxmw",
}


def _is_manual_channel_entry(entry: dict[str, Any]) -> bool:
    return bool(entry.get("manual")) or str(entry.get("source") or "").strip().lower() == "manual"


def load_member_channels(path: Path = MEMBER_CHANNELS_PATH) -> dict[str, dict[str, Any]]:
    """读取持久化的成员 YouTube 频道映射表（不存在或损坏时返回空字典）。"""
    if not path.exists():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    members_map = raw.get("members") if isinstance(raw, dict) else None
    if not isinstance(members_map, dict):
        return {}
    result: dict[str, dict[str, Any]] = {}
    for mid, item in members_map.items():
        if isinstance(mid, str) and mid.strip() and isinstance(item, dict):
            result[mid.strip()] = dict(item)
    return result


def merge_member_channels(
    existing: dict[str, dict[str, Any]],
    discovered: dict[str, tuple[str, str]],
) -> tuple[dict[str, dict[str, Any]], bool]:
    """
    增量合并成员频道映射：
    1. 只增不删：保留所有已有条目；
    2. 不覆盖手动补录条目（manual=true 或 source='manual'）；
    3. 自动条目仅补齐缺失的 handle / channelId，不覆盖已有非空值。
    """
    merged: dict[str, dict[str, Any]] = {mid: dict(item) for mid, item in existing.items()}
    changed = False

    for mid, (raw_handle, raw_cid) in discovered.items():
        handle = (raw_handle or "").strip()
        cid = (raw_cid or "").strip()
        if not handle and not cid:
            continue

        current = merged.get(mid)
        if current is None:
            merged[mid] = {
                "handle": handle,
                "channelId": cid,
                "source": "wiki",
            }
            changed = True
            continue

        if _is_manual_channel_entry(current):
            continue

        cur_handle = str(current.get("handle") or "").strip()
        cur_cid = str(current.get("channelId") or "").strip()
        updated = dict(current)
        if not cur_handle and handle:
            updated["handle"] = handle
            changed = True
        if not cur_cid and cid:
            updated["channelId"] = cid
            changed = True
        if "source" not in updated:
            updated["source"] = "wiki"
            changed = True
        merged[mid] = updated

    return merged, changed


def save_member_channels(entries: dict[str, dict[str, Any]], path: Path = MEMBER_CHANNELS_PATH) -> None:
    """原子写入排序后的 data/member_channels.json。"""
    payload = {
        "version": 1,
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "members": {mid: entries[mid] for mid in sorted(entries)},
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


class ChannelChanges(NamedTuple):
    credited_songs: dict[str, dict[str, Any]]
    new_records: list[dict[str, Any]]
    channels_attempted: int = 0
    channels_succeeded: int = 0
    videos_seen: int = 0


@dataclass
class _Candidate:
    owners: list[str | None] = field(default_factory=list)
    playlist_hints: set[str] = field(default_factory=set)

    def source(self, hint: dict[str, Any]) -> classification.ChannelSource:
        return classification.ChannelSource(
            playlist_hints=self.playlist_hints,
            music_badge=bool(hint.get("isMusic")),
            official_group=None in self.owners,
        )

    def add_owner(self, member_id: str | None) -> None:
        if member_id not in self.owners:
            self.owners.append(member_id)


@dataclass
class _Scan:
    candidates: dict[str, _Candidate] = field(default_factory=dict)
    hints: Entries = field(default_factory=dict)
    releases: list[tuple[str, str]] = field(default_factory=list)
    credited_songs: dict[str, dict[str, Any]] = field(default_factory=dict)
    videos_seen: int = 0
    playlist_entries: int = 0
    releases_seen: int = 0
    channels_attempted: int = 0
    channels_succeeded: int = 0

    def credit(self, vid: str, song: dict[str, Any], mid: str, *, from_playlist: bool) -> None:
        current = self.credited_songs.get(vid, song)
        if mid in current["members"]:
            return
        revised = {**current, "members": [*current["members"], mid]}
        if from_playlist and len(revised["members"]) >= 2:
            revised["isCollab"] = True
        self.credited_songs[vid] = revised


def scan_holo_youtube_channels(
    members: dict[str, dict[str, Any]],
    member_pages: dict[str, str],
    existing_songs: dict[str, dict[str, Any]],
    cache: VideoCache,
    workers: int,
    limits: channels.PageLimits,
    scan_releases: bool = True,
    dump_playlists_path: str = "",
) -> ChannelChanges:
    print(
        f"[3.5/4] 启动全量多引擎复核：并发直扫全部 {len(members)} 位成员 + 官方总频道（Videos + Playlists + Releases）+ 外部唱片企划...",
        flush=True,
    )
    scan = _scan_official(members, member_pages, existing_songs, limits, scan_releases, dump_playlists_path)
    _scan_labels(scan, members, existing_songs)
    _include_releases(scan, existing_songs, cache)
    candidates = _filter_candidates(scan)
    print(
        f"      频道复核共扫出 Videos {scan.videos_seen} 条 + 官方音乐歌单 {scan.playlist_entries} 条 + "
        f"Releases {scan.releases_seen} 条（成功频道 {scan.channels_succeeded}/{scan.channels_attempted}），预筛真音乐候选：{len(candidates)} 个",
        flush=True,
    )
    _fetch_candidates(candidates, scan.hints, members, cache, workers)
    records = _new_records(candidates, scan.hints, members, cache)
    return ChannelChanges(
        scan.credited_songs,
        records,
        channels_attempted=scan.channels_attempted,
        channels_succeeded=scan.channels_succeeded,
        videos_seen=scan.videos_seen,
    )


def extract_member_youtube_channel(member_id: str, wikitext: str) -> tuple[str, str]:
    """从成员 Wiki 页面顶部 Infobox 提取其精确的官方 YouTube (handle, channelId)。"""
    fallback_cid = FALLBACK_MEMBER_CHANNELS.get(member_id, "")
    head = wikitext[:5000]
    m_field = re.search(r"\|\s*youtube\s*=\s*([^\n]+)", head, flags=re.I)
    search_zone = m_field.group(1) if m_field else head
    h_m = re.search(r"youtube\.com/(@[A-Za-z0-9_.\-%]+)", search_zone)
    handle = urllib.parse.unquote(h_m.group(1)) if h_m else ""
    cid_m = re.search(r"(UC[A-Za-z0-9_-]{22})", search_zone)
    if cid_m:
        return (handle, cid_m.group(1))
    cid_m2 = re.search(r"youtube\.com/channel/(UC[A-Za-z0-9_-]{22})", head)
    if cid_m2:
        return (handle, cid_m2.group(1))
    if fallback_cid:
        return (handle, fallback_cid)
    if handle:
        return (handle, "")
    return ("", "")


@dataclass
class _ChannelListing:
    member: str | None
    handle: str
    resolved_channel_id: str = ""
    videos: list[str] = field(default_factory=list)
    playlists: list[tuple[str, str]] = field(default_factory=list)
    releases: list[str] = field(default_factory=list)
    hints: Entries = field(default_factory=dict)
    unmatched: list[tuple[str, str]] = field(default_factory=list)


def _scan_official(
    members: dict[str, dict[str, Any]],
    member_pages: dict[str, str],
    existing_songs: dict[str, dict[str, Any]],
    limits: channels.PageLimits,
    scan_releases: bool,
    dump_playlists_path: str,
) -> _Scan:
    scan = _Scan()
    persisted = load_member_channels()
    discovered_channels: dict[str, tuple[str, str]] = {}
    targets: list[tuple[str | None, str, str]] = []  # (member_id_or_None, handle, channelId)

    for mid, m in members.items():
        saved = persisted.get(mid) or {}
        saved_h = str(saved.get("handle") or "").strip()
        saved_cid = str(saved.get("channelId") or "").strip()
        wiki_h, wiki_cid = extract_member_youtube_channel(mid, member_pages.get(m["wikiTitle"], ""))

        if _is_manual_channel_entry(saved):
            h = saved_h or wiki_h
            cid = saved_cid or wiki_cid
        else:
            h = wiki_h or saved_h
            cid = wiki_cid or saved_cid
            if h or cid:
                discovered_channels[mid] = (h, cid)

        if h or cid:
            targets.append((mid, h, cid))
    for h, cid in OFFICIAL_GROUP_HANDLES:
        targets.append((None, h, cid))
    scan.channels_attempted = len(targets)
    unmatched_playlists_all: list[dict[str, str]] = []

    def scan_one(item: tuple[str | None, str, str]) -> _ChannelListing:
        mid, handle, cid = item
        result = _ChannelListing(mid, handle)
        resolved, result.videos = channels.fetch_channel_video_ids(
            handle, cid, max_pages=limits.channel, hints_out=result.hints
        )
        if not resolved:
            return result
        result.resolved_channel_id = resolved
        for pid, _, hint in channels.get_channel_music_playlists(resolved, unmatched_out=result.unmatched):
            videos = channels.fetch_playlist_video_ids(pid, max_pages=limits.playlist, hints_out=result.hints)
            result.playlists.extend((vid, hint) for vid in videos)
        if scan_releases and mid is not None:
            result.releases = channels.fetch_channel_releases_video_ids(resolved, max_releases=35, hints_out=result.hints)
        return result

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for result in ex.map(scan_one, targets):
            mid = result.member
            if result.resolved_channel_id and (result.videos or result.playlists or result.releases):
                scan.channels_succeeded += 1
            if mid and result.resolved_channel_id and not _is_manual_channel_entry(persisted.get(mid) or {}):
                prev_h, prev_cid = discovered_channels.get(mid, (result.handle, ""))
                discovered_channels[mid] = (prev_h or result.handle, prev_cid or result.resolved_channel_id)
            for pid, title in result.unmatched:
                unmatched_playlists_all.append({"member": mid or result.handle, "playlistId": pid, "title": title})
            for vid, hint in result.hints.items():
                youtube_parse.merge_video_hint(scan.hints, vid, hint)
            scan.videos_seen += len(result.videos)
            scan.playlist_entries += len(result.playlists)
            scan.releases_seen += len(result.releases)
            for vid in result.videos:
                if vid not in existing_songs:
                    scan.candidates.setdefault(vid, _Candidate()).add_owner(mid)
            for vid, hint in result.playlists:
                if vid in existing_songs:
                    if mid and mid in members:
                        scan.credit(vid, existing_songs[vid], mid, from_playlist=True)
                else:
                    info = scan.candidates.setdefault(vid, _Candidate())
                    info.add_owner(mid)
                    info.playlist_hints.add(hint)
            if mid:
                for rv in result.releases:
                    if rv not in existing_songs and rv not in scan.candidates:
                        scan.releases.append((mid, rv))

    merged_channels, channels_changed = merge_member_channels(persisted, discovered_channels)
    if channels_changed or not MEMBER_CHANNELS_PATH.exists():
        save_member_channels(merged_channels)
        print(f"      已增量更新成员频道映射：{MEMBER_CHANNELS_PATH.name}（共 {len(merged_channels)} 位成员）", flush=True)

    if dump_playlists_path and unmatched_playlists_all:
        Path(dump_playlists_path).write_text(
            json.dumps(unmatched_playlists_all, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"      已导出未命中规则的播放列表 {len(unmatched_playlists_all)} 个至 {dump_playlists_path}", flush=True)
    return scan


def _scan_labels(
    scan: _Scan, members: dict[str, dict[str, Any]], existing_songs: dict[str, dict[str, Any]]
) -> None:
    ctx = client.YT_CLIENT_CTX
    found: dict[str, _Candidate] = {}
    for handle, queries in EXTERNAL_LABEL_SEARCH_TARGETS:
        bid = channels.resolve_channel(handle)
        if not bid:
            continue
        for q in queries:
            try:
                sres = client.yt_innertube_post(
                    "browse",
                    {"browseId": bid, "params": "EgZzZWFyY2jyBgQKAloA", "query": q, "context": ctx},
                )
            except Exception:
                continue
            local_hints: dict[str, dict[str, Any]] = {}
            youtube_parse.extract_browse_video_hints(sres, local_hints)
            for vid, h in local_hints.items():
                mentioned = classification.label_credits(vid, (h.get("title") or "").strip(), members)
                if mentioned is None:
                    continue
                youtube_parse.merge_video_hint(scan.hints, vid, h)
                if vid in existing_songs:
                    for mid in mentioned:
                        if mid in members:
                            scan.credit(vid, existing_songs[vid], mid, from_playlist=False)
                    continue
                info = found.setdefault(vid, _Candidate(playlist_hints={"original"}))
                for mid in mentioned:
                    info.add_owner(mid)
                if not info.owners:
                    info.add_owner(None)
            time.sleep(0.15)
    if found:
        print(f"      外部唱片/企划频道检索新增候选：{len(found)} 首", flush=True)
        for vid, info in found.items():
            scan.candidates.setdefault(vid, info)


def normalize_title_for_release_dedup(title: str) -> str:
    """规范化曲名用于 Releases 纯音频与正式 MV 的去重（防止同曲双收）。"""
    t = (title or "").lower()
    t = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", t)
    t = re.sub(r"[（(][^）)]*(?:official|mv|cover|original|ver\.?|short|topic|music\s*video|anime|full|live|3d|4k|prod\.?)[^）)]*[）)]", " ", t)
    # 去掉 " / 成员名" 尾部
    t = re.split(r"\s*[/／|｜]\s*", t)[0]
    t = re.sub(r"[\s\-_/／・♡♥☆!！?？「」『』\"'.,:~～|]+", "", t)
    return t


def _include_releases(scan: _Scan, existing_songs: dict[str, dict[str, Any]], cache: VideoCache) -> None:
    if not scan.releases:
        return
    existing_norm_by_member: dict[str, set[str]] = {}
    for vid, s in existing_songs.items():
        yt_c = cache.entries.get(vid) or {}
        t_set = {
            normalize_title_for_release_dedup(s.get("title", "")),
            normalize_title_for_release_dedup(yt_c.get("ytTitle", "")),
        }
        for mm in scan.credited_songs.get(vid, s).get("members") or []:
            existing_norm_by_member.setdefault(mm, set()).update(x for x in t_set if len(x) >= 3)
    for vid, info in scan.candidates.items():
        ht = normalize_title_for_release_dedup(scan.hints.get(vid, {}).get("title", ""))
        if len(ht) >= 3:
            for mm in info.owners:
                if mm:
                    existing_norm_by_member.setdefault(mm, set()).add(ht)

    rel_added = 0
    for mid, rv in scan.releases:
        if rv in scan.candidates:
            continue
        h = scan.hints.get(rv, {})
        htitle = (h.get("title") or "").strip()
        hdur = int(h.get("duration") or 0)
        if not classification.is_release_track(htitle, hdur):
            continue
        norm_t = normalize_title_for_release_dedup(htitle)
        if len(norm_t) < 3:
            continue
        member_known = existing_norm_by_member.get(mid, set())
        if norm_t in member_known or any((norm_t in kt or kt in norm_t) for kt in member_known if len(kt) >= 4):
            continue
        member_known.add(norm_t)
        scan.candidates[rv] = _Candidate([mid], {"original"})
        rel_added += 1
    print(f"      Releases 音频去重补缺（无 MV 发行单曲/专辑曲）：+{rel_added} 首（已过滤伴奏与已有 MV 重复项）", flush=True)


def _filter_candidates(scan: _Scan) -> dict[str, _Candidate]:
    filtered_candidates: dict[str, _Candidate] = {}
    for vid, info in scan.candidates.items():
        h = scan.hints.get(vid, {})
        htitle = h.get("title", "")
        hdur = int(h.get("duration") or 0)
        if info.source(h).accepts_listing(vid, htitle, hdur):
            filtered_candidates[vid] = info
    return filtered_candidates


def _fetch_candidates(
    filtered_candidates: dict[str, _Candidate],
    browse_hints: Entries,
    members: dict[str, dict[str, Any]],
    cache: VideoCache,
    workers: int,
) -> None:
    now_ts = int(time.time())
    to_fetch = []
    instant_filled = 0
    for vid in filtered_candidates:
        if not cache.needs_channel_refresh(vid, now_ts):
            continue
        h = browse_hints.get(vid, {})
        if cache.can_use_channel_hint(vid) and int(h.get("views") or 0) > 0 and h.get("title"):
            owners = filtered_candidates[vid].owners
            ch_fallback = h.get("channel") or (members[owners[0]]["name"] if owners and owners[0] in members else "")
            cache.store_channel_hint(vid, h, ch_fallback, now_ts)
            instant_filled += 1
        else:
            to_fetch.append(vid)

    if instant_filled:
        print(f"      从频道列表直接零延迟秒收音乐视频：{instant_filled} 首！", flush=True)

    if to_fetch:
        metadata.refresh_channel(to_fetch, cache, workers, browse_hints)


def _new_records(
    filtered_candidates: dict[str, _Candidate],
    browse_hints: Entries,
    members: dict[str, dict[str, Any]],
    cache: VideoCache,
) -> list[dict[str, Any]]:
    added_records: list[dict[str, Any]] = []
    for vid, info in filtered_candidates.items():
        yt = cache.entries.get(vid)
        if not yt or not yt.get("ok") or int(yt.get("views", 0)) <= 0:
            continue
        h = browse_hints.get(vid, {})
        yt_title = yt.get("ytTitle", "") or h.get("title", "")
        dur = int(yt.get("duration") or h.get("duration") or 0)
        if dur and not yt.get("duration"):
            cache.fill_duration(vid, dur, 0)
        song_type = info.source(h).song_type(vid, yt_title, dur)
        if not song_type:
            continue

        song_members = [o for o in info.owners if o and o in members]
        for mm in names.extract_strict_holo_members(yt_title, members):
            if mm not in song_members:
                song_members.append(mm)

        is_collab = len(song_members) != 1
        added_records.append(
            {
                "videoId": vid,
                "title": yt_title,
                "type": song_type,
                "isCollab": is_collab,
                "members": song_members,
                "collabNote": ("合作原创" if song_type == "original" else "合作翻唱") if is_collab else "",
                "releaseDate": yt.get("publishDate", ""),
                "source": "yt_playlist_scan" if info.playlist_hints else "yt_channel_scan",
            }
        )

    print(f"      三引擎复核成功新增音乐作品：{len(added_records)} 首！", flush=True)
    return added_records
