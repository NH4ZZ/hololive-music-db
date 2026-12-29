#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hololive 全女生组（JP / EN / ID / DEV_IS，含已毕业成员）YouTube 音乐作品免 Key 自动抓取脚本。

数据源：
1. hololive.wiki 公开 MediaWiki API：提取成员列表、全社原创曲列表及各成员页原创/翻唱与合作标注。
2. YouTube 视频公开页面：并发提取精确实时播放量（viewCount）、官方标题、发布日期、频道名与时长。

输出：
- data/songs.json    供纯静态网页直接加载的完整音乐数据库（按播放量降序）
- data/yt_cache.json YouTube 元数据本地增量缓存（支持断点续抓与快速刷新）
"""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, NamedTuple

if __package__:
    from .music_fetch import (
        akatsuki as akatsuki_catalog,
        aliases as song_aliases,
        channels,
        classification,
        client,
        discovery,
        members as names,
        metadata,
        wiki as wiki_parser,
    )
    from .music_fetch.cache import Entries, VideoCache
    from .song_overrides import MANUAL_SONG_FIXES
else:
    from music_fetch import (
        akatsuki as akatsuki_catalog,
        aliases as song_aliases,
        channels,
        classification,
        client,
        discovery,
        members as names,
        metadata,
        wiki as wiki_parser,
    )
    from music_fetch.cache import Entries, VideoCache
    from song_overrides import MANUAL_SONG_FIXES

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
CACHE_PATH = DATA_DIR / "yt_cache.json"
OUTPUT_PATH = DATA_DIR / "songs.json"

def _open_cache(args: argparse.Namespace) -> VideoCache:
    return VideoCache(CACHE_PATH, refresh_views=args.refresh_views, ttl_sec=args.cache_ttl_hours * 3600)


def _write_catalog(payload: dict[str, Any], *, atomic: bool = True) -> None:
    json_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    safe_js = json_text.replace("</", "<\\/")
    for path, text in (
        (OUTPUT_PATH, json_text),
        (DATA_DIR / "songs.js", f"window.__HOLO_MUSIC_DATA__={safe_js};\n"),
    ):
        if atomic:
            tmp = path.with_suffix(path.suffix + ".tmp")
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(path)
        else:
            path.write_text(text, encoding="utf-8")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="抓取 Hololive 女生组全部音乐作品及 YouTube 实时播放量")
    parser.add_argument("--workers", type=int, default=20, help="YouTube 并发抓取线程数（默认 20）")
    parser.add_argument("--refresh-views", action="store_true", help="忽略已有缓存，重新拉取全部视频最新播放量")
    parser.add_argument("--cache-ttl-hours", type=float, default=24.0, help="缓存有效期（小时，默认 24）")
    parser.add_argument("--limit", type=int, default=0, help="仅测试抓取前 N 个视频（0 表示全量）")
    parser.add_argument("--akatsuki-only", action="store_true", help="仅刷新晓组织模块，复用已有 songs.json 主榜单")
    parser.add_argument("--max-pages", type=int, default=12, help="每个频道 Videos 标签最大翻页数（默认 12，0 表示翻到底）")
    parser.add_argument("--refine-approx", action="store_true", help="对所有 fromBrowse 粗略播放量/近似日期与 duration=0 条目温和精准刷新")
    parser.add_argument("--no-releases", action="store_true", help="跳过频道 Releases 标签页音频补全")
    parser.add_argument("--dump-playlists", default="", help="将全部未命中音乐规则的播放列表导出至指定 JSON 供人工审阅")
    parser.add_argument(
        "--backfill-ja",
        action="store_true",
        help="无损回填现有 data/songs.json：先用 oEmbed(ja) 全量高速补全 title_ja，再用温和并发 InnerTube next(hl=ja/gl=JP) 提取简介双语 aliases，不删改任何原始记录",
    )
    parser.add_argument("--force-backfill-ja", action="store_true", help="配合 --backfill-ja 强制重新拉取已有缓存的曲目")
    parser.add_argument("--reclean-desc", action="store_true", help="配合 --backfill-ja 仅重新拉取并高精度清洗已含 descAliases 的曲目简介")
    parser.add_argument("--desc-limit", type=int, default=0, help="配合 --backfill-ja 限制简介抓取条数（0 表示全量）")
    parser.add_argument("--desc-workers", type=int, default=5, help="配合 --backfill-ja 简介 InnerTube 并发数（默认 5，防 403）")
    return parser.parse_args()


def _backfill_titles(
    target_songs: list[dict[str, Any]], cache: VideoCache, args: argparse.Namespace, total: int
) -> None:
    to_fetch_titles: list[str] = []
    for s in target_songs:
        vid = str(s.get("id") or "")
        if not vid:
            continue
        ce = cache.entries.get(vid) or {}
        if args.force_backfill_ja or not ce.get("jaFetchedAt") or not ce.get("titleJa"):
            to_fetch_titles.append(vid)

    title_workers = max(4, min(args.workers, 16))
    print(
        f"[Backfill-JA Phase 1/2] 主曲库共 {total} 首（本次范围 {len(target_songs)} 首），"
        f"命中 title_ja 缓存 {len(target_songs) - len(to_fetch_titles)} 首，待 oEmbed(ja) 拉取 {len(to_fetch_titles)} 首（{title_workers} 并发）...",
        flush=True,
    )
    if not to_fetch_titles:
        return

    successes = 0
    started = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=title_workers) as ex:
        pending = {ex.submit(client.fetch_youtube_title_ja_oembed, vid): vid for vid in to_fetch_titles}
        for done, fut in enumerate(concurrent.futures.as_completed(pending), 1):
            vid = pending[fut]
            ok, title_ja, author_or_error = fut.result()
            cache.store_title(vid, ok, title_ja, author_or_error)
            if ok and title_ja:
                successes += 1
            if done % 250 == 0 or done == len(pending):
                rate = done / max(time.time() - started, 0.1)
                print(
                    f"      [Phase 1 title_ja] 进度 {done}/{len(pending)} ({done*100/len(pending):.1f}%) | "
                    f"成功 {successes} | 速度 {rate:.1f}/s",
                    flush=True,
                )
                cache.save()


def _backfill_descriptions(
    target_songs: list[dict[str, Any]], cache: VideoCache, args: argparse.Namespace
) -> None:
    def _desc_priority(s: dict[str, Any]) -> tuple[int, int, int]:
        vid = str(s.get("id") or "")
        ce = cache.entries.get(vid) or {}
        old_t = (s.get("title") or "").strip()
        new_ja = (ce.get("titleJa") or "").strip()
        changed = 1 if (new_ja and new_ja != old_t) else 0
        ascii_old = 1 if (old_t and old_t.isascii()) else 0
        return (-changed, -ascii_old, -int(s.get("views") or 0))

    desc_candidates = sorted(target_songs, key=_desc_priority)
    to_fetch_desc: list[tuple[str, str, str]] = []
    for s in desc_candidates:
        vid = str(s.get("id") or "")
        if not vid:
            continue
        ce = cache.entries.get(vid) or {}
        need_desc = False
        if args.reclean_desc:
            need_desc = bool(ce.get("descAliases")) and bool(ce.get("descLastError"))
        elif args.force_backfill_ja or not ce.get("descFetchedAt"):
            need_desc = True
        if need_desc:
            t_ja = (ce.get("titleJa") or s.get("title_ja") or s.get("title") or "").strip()
            t_en = (s.get("title_en") or s.get("title") or "").strip()
            to_fetch_desc.append((vid, t_ja, t_en))

    if args.desc_limit > 0:
        to_fetch_desc = to_fetch_desc[: args.desc_limit]

    desc_workers = max(1, min(args.desc_workers, 8))
    print(
        f"[Backfill-JA Phase 2/2] 简介双语别名提取：待拉取 {len(to_fetch_desc)} 首（{desc_workers} 并发，WEB/MWEB 双栈防 403）...",
        flush=True,
    )
    if not to_fetch_desc:
        return

    def _fetch_desc_paced(item: tuple[str, str, str]) -> tuple[str, bool, str, list[str]]:
        vid, t_ja, t_en = item
        time.sleep(0.08)
        ok, found_title, als = client.fetch_youtube_desc_aliases_via_next(vid, title_ja=t_ja, title_en=t_en)
        return vid, ok, found_title, als

    successes = alias_hits = 0
    started = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=desc_workers) as ex:
        pending = [ex.submit(_fetch_desc_paced, item) for item in to_fetch_desc]
        for done, fut in enumerate(concurrent.futures.as_completed(pending), 1):
            vid, ok, found_title, aliases = fut.result()
            cache.store_description(vid, ok, found_title, aliases)
            if ok:
                successes += 1
                if aliases:
                    alias_hits += 1
            if done % 50 == 0 or done == len(pending):
                rate = done / max(time.time() - started, 0.1)
                print(
                    f"      [Phase 2 aliases] 进度 {done}/{len(pending)} ({done*100/len(pending):.1f}%) | "
                    f"成功 {successes} | 含简介别名 {alias_hits} | 速度 {rate:.1f}/s",
                    flush=True,
                )
                cache.save()


def _backfill_ja(args: argparse.Namespace) -> None:
    if not OUTPUT_PATH.exists():
        raise FileNotFoundError(f"未找到 {OUTPUT_PATH}，请先运行全量抓取。")
    payload = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
    songs_list: list[dict[str, Any]] = payload.get("songs") or []
    cache = _open_cache(args)

    target_songs = songs_list[: args.limit] if args.limit > 0 else songs_list
    _backfill_titles(target_songs, cache, args, len(songs_list))
    _backfill_descriptions(target_songs, cache, args)

    # limit 只限制请求范围，所有曲目都要应用已缓存的标题和别名。
    member_titles = song_aliases.index_member_titles(songs_list, cache.entries)
    populated_ja = changed_primary_title = 0
    populated_aliases = desc_alias_songs = enriched_aliases_total = 0
    for song in songs_list:
        cached = cache.entries.get(str(song.get("id") or "")) or {}
        old_title = (song.get("title") or "").strip()
        old_title_en = (song.get("title_en") or "").strip()
        fetched_ja = (cached.get("titleJa") or "").strip()
        title_ja = fetched_ja or (song.get("title_ja") or old_title).strip()
        title_en = old_title_en or (old_title if old_title != title_ja else "")
        if not title_en:
            title_en = (cached.get("titleEn") or "").strip() or old_title

        aliases, from_description = song_aliases.backfill_aliases(song, cached, title_ja, title_en, member_titles)
        song["title"] = title_ja or old_title
        song["title_ja"] = title_ja
        song["title_en"] = title_en
        song["aliases"] = aliases

        populated_ja += bool(fetched_ja)
        changed_primary_title += bool(title_ja and title_ja != old_title)
        desc_alias_songs += from_description
        populated_aliases += bool(aliases)
        enriched_aliases_total += len(aliases)

    payload["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    _write_catalog(payload)
    cache.save()

    print(
        f"[Backfill-JA] 完成！总曲目保持 {len(songs_list)} 首（0 删改）；\n"
        f"  - 成功获取原生 title_ja：{populated_ja} 首（其中主标题由英文/本地化修正为日文原生：{changed_primary_title} 首）\n"
        f"  - 简介提取出双语别名曲目：{desc_alias_songs} 首\n"
        f"  - 合并后具备 aliases 曲目：{populated_aliases} 首（累计别名 {enriched_aliases_total} 条）",
        flush=True,
    )


def _report_pending(cache: VideoCache, *sections: dict[str, Any]) -> None:
    pending = {
        song["id"] for section in sections for song in section["songs"]
        if cache.entries.get(song["id"], {}).get("retryPending")
    }
    if pending:
        sample = ", ".join(sorted(pending)[:5])
        print(f"{len(pending)} 个视频暂用已有数据，下次遇到时重试。待重试 ID（最多 5 个） {sample}", flush=True)


def _refresh_akatsuki(args: argparse.Namespace, limits: channels.PageLimits) -> None:
    cache = _open_cache(args)
    payload = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
    cache.remember_catalog(payload)
    payload["akatsuki"] = akatsuki_catalog.fetch_akatsuki_dataset(cache, args.workers, limits)
    payload["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    cache.save()
    _write_catalog(payload, atomic=False)
    _report_pending(cache, payload["akatsuki"])
    print(f"完成！已仅更新晓组织模块并写入 {OUTPUT_PATH} & songs.js", flush=True)
    for idx, s in enumerate(payload["akatsuki"]["songs"][:15], 1):
        kind = "原创" if s["type"] == "original" else "翻唱"
        print(f"   {idx:2d}. {s['views']:>11,} | {kind} | {s['memberName']} | {s['title'][:45]}")


class _WikiCatalog(NamedTuple):
    members: dict[str, dict[str, Any]]
    member_pages: dict[str, str]
    songs: dict[str, dict[str, Any]]
    degraded: bool = False
    degrade_reason: str = ""


def _build_fallback_wiki_catalog(existing_catalog: dict[str, Any] | None, reason: str) -> _WikiCatalog:
    """hololive.wiki 返回 403/不可达时，降级复用本地 data/songs.json 与 data/member_channels.json。"""
    if not existing_catalog or not existing_catalog.get("members") or not existing_catalog.get("songs"):
        raise RuntimeError(f"hololive.wiki 不可访问（{reason}），且缺少有效的本地 {OUTPUT_PATH} 可供降级，已中止。")

    members: dict[str, dict[str, Any]] = {}
    for m in existing_catalog.get("members") or []:
        if not isinstance(m, dict):
            continue
        mid = str(m.get("id") or "").strip()
        if not mid:
            continue
        members[mid] = {
            "id": mid,
            "name": str(m.get("name") or mid).strip(),
            "zhName": str(m.get("zhName") or names.ZH_NAME_MAP.get(mid) or "").strip(),
            "emoji": str(m.get("emoji") or "🎵").strip() or "🎵",
            "branch": str(m.get("branch") or "JP").strip(),
            "gen": str(m.get("gen") or "").strip(),
            "status": str(m.get("status") or "active").strip(),
            "debut": str(m.get("debut") or "").strip(),
            "wikiTitle": str(m.get("wikiTitle") or mid).strip(),
        }

    # 支持在 data/member_channels.json 手动补录尚未写入 songs.json 的新成员档案（可选 member 字段）
    persisted_channels = discovery.load_member_channels()
    for mid, entry in persisted_channels.items():
        if mid in members:
            continue
        extra_member = entry.get("member")
        if isinstance(extra_member, dict):
            members[mid] = {
                "id": mid,
                "name": str(extra_member.get("name") or mid).strip(),
                "zhName": str(extra_member.get("zhName") or names.ZH_NAME_MAP.get(mid) or "").strip(),
                "emoji": str(extra_member.get("emoji") or "🎵").strip() or "🎵",
                "branch": str(extra_member.get("branch") or "JP").strip(),
                "gen": str(extra_member.get("gen") or "").strip(),
                "status": str(extra_member.get("status") or "active").strip(),
                "debut": str(extra_member.get("debut") or "").strip(),
                "wikiTitle": str(extra_member.get("wikiTitle") or mid).strip(),
            }

    songs_map: dict[str, dict[str, Any]] = {}
    _carry_forward_existing_songs(existing_catalog, songs_map, members)
    if not members or not songs_map:
        raise RuntimeError(f"hololive.wiki 不可访问（{reason}），且本地降级目录为空，已中止。")

    notice = (
        f"[Wiki 降级] {reason}，已自动降级复用本地 {OUTPUT_PATH.name}"
        f"（{len(members)} 位成员 / {len(songs_map)} 首曲目）与 {discovery.MEMBER_CHANNELS_PATH.name}，"
        f"继续执行 YouTube 播放量刷新与频道新歌扫描。"
    )
    print(f"::warning::{notice}", flush=True)
    print(f"      {notice}", flush=True)
    return _WikiCatalog(members, {}, songs_map, degraded=True, degrade_reason=reason)


def _fetch_wiki_catalog(existing_catalog: dict[str, Any] | None = None) -> _WikiCatalog:
    print("[2/4] 正在从 hololive.wiki 拉取全成员名单与原创曲总表...", flush=True)
    try:
        base_pages = client.fetch_wiki_pages(["Members", "List of Hololive Original Songs"])
        members = wiki_parser.parse_members(base_pages.get("Members", ""))
        if not members:
            raise client.WikiUnavailableError("Members 页面未解析到有效成员（可能被拦截或页面结构异常）")
        lookup = names.build_member_lookup(members)
        print(f"      已识别 Hololive 女生组成员：{len(members)} 位（JP/DEV_IS/ID/EN，含已毕业）", flush=True)

        raw_records = wiki_parser.parse_original_songs_list(
            base_pages.get("List of Hololive Original Songs", ""), members, lookup
        )
        print(f"      从原创总表提取原始条目：{len(raw_records)} 条", flush=True)

        member_titles = [m["wikiTitle"] for m in members.values()]
        print(f"[3/4] 正在批量拉取 {len(member_titles)} 位成员的 Wiki 音乐档案...", flush=True)
        member_pages = client.fetch_wiki_pages(member_titles)
    except client.WikiUnavailableError as exc:
        return _build_fallback_wiki_catalog(existing_catalog, str(exc))

    member_rec_count = 0
    for mid, m in members.items():
        wtxt = member_pages.get(m["wikiTitle"], "")
        recs = wiki_parser.parse_member_page(mid, wtxt, lookup)
        raw_records.extend(recs)
        member_rec_count += len(recs)
    print(f"      从成员个人页提取条目：{member_rec_count} 条", flush=True)

    songs_map = wiki_parser.merge_song_records(raw_records, members)
    print(f"      去重后共有独立 YouTube 音乐视频：{len(songs_map)} 个", flush=True)
    return _WikiCatalog(members, member_pages, songs_map, degraded=False)


def _build_song(vid: str, song: dict[str, Any], yt: dict[str, Any]) -> dict[str, Any]:
    # 应用人工精确兜底表（优先于自动猜测）
    fix = MANUAL_SONG_FIXES.get(vid, {})
    if fix:
        for fk, fv in fix.items():
            song[fk] = list(fv) if isinstance(fv, list) else fv
        song["collabNote"] = ("合作原创" if song["type"] == "original" else "合作翻唱") if song["isCollab"] else ""

    # 如果合作曲归属成员列表为空但有明确单人归属且不是官方合集，保留；单人曲必须有唯一成员
    solo_member = song["members"][0] if (not song["isCollab"] and len(song["members"]) == 1) else None
    if not song["isCollab"] and not solo_member:
        song["isCollab"] = True

    wiki_title = (song["title"] or "").strip().lstrip("/").strip()
    title_ja = (yt.get("titleJa") or yt.get("ytTitle") or "").strip() or wiki_title or vid
    title_en = (yt.get("titleEn") or "").strip() or wiki_title or title_ja
    subtitle = wiki_title if wiki_title.lower() not in title_ja.lower() else ""
    aliases = song_aliases.merge_title_aliases(title_ja, yt.get("descAliases") or [], [subtitle] if subtitle else [])
    return {
        "id": vid,
        "title": title_ja,
        "title_ja": title_ja,
        "title_en": title_en,
        "aliases": aliases,
        "ytTitle": subtitle,
        "type": song["type"],
        "isCollab": bool(song["isCollab"]),
        "soloMember": solo_member,
        "members": song["members"],
        "collabNote": song["collabNote"] if song["isCollab"] else "",
        "views": int(yt["views"]),
        "publishDate": fix.get("publishDate") or yt.get("publishDate") or song.get("releaseDate") or "",
        "channel": yt.get("channel", ""),
        "duration": int(yt.get("duration", 0)),
    }


_MislinkedVideo = tuple[str, str, str, int]


def _rank_songs(
    wiki: _WikiCatalog, video_ids: list[str], cache: Entries
) -> tuple[list[dict[str, Any]], int, list[_MislinkedVideo]]:
    known_holo_channels = classification.recurring_channels(video_ids, cache)

    final_songs: list[dict[str, Any]] = []
    skipped_unavailable = 0
    skipped_mislinked: list[_MislinkedVideo] = []

    for vid in video_ids:
        song = wiki.songs[vid]
        yt = cache.get(vid)
        if not yt or not yt.get("ok") or int(yt.get("views", 0)) <= 0:
            skipped_unavailable += 1
            continue

        yt_t = (yt.get("ytTitle") or song.get("title") or "").strip()
        if classification.exclude_from_ranking(vid, yt_t):
            continue

        if vid not in MANUAL_SONG_FIXES and classification.is_likely_mislinked_original_mv(song, yt, known_holo_channels, wiki.members):
            skipped_mislinked.append((vid, yt.get("channel", ""), yt.get("ytTitle", ""), int(yt["views"])))
            continue

        classification.refine_collab_by_yt_meta(song, yt, wiki.members)
        final_songs.append(_build_song(vid, song, yt))

    final_songs.sort(key=lambda x: (-x["views"], x["publishDate"], x["id"]))
    return final_songs, skipped_unavailable, skipped_mislinked


def _rank_members(
    members: dict[str, dict[str, Any]], final_songs: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    member_stats: dict[str, dict[str, int]] = {
        mid: {"soloCount": 0, "soloOriginalCount": 0, "soloCoverCount": 0, "soloViews": 0, "collabCount": 0}
        for mid in members
    }
    for s in final_songs:
        if s["soloMember"] and s["soloMember"] in member_stats:
            st = member_stats[s["soloMember"]]
            st["soloCount"] += 1
            st["soloViews"] += s["views"]
            if s["type"] == "original":
                st["soloOriginalCount"] += 1
            else:
                st["soloCoverCount"] += 1
        elif s["isCollab"]:
            for m in s["members"]:
                if m in member_stats:
                    member_stats[m]["collabCount"] += 1

    members_list = [{**member, **member_stats[mid]} for mid, member in members.items()]
    branch_order = {"JP": 0, "DEV_IS": 1, "ID": 2, "EN": 3}
    members_list.sort(key=lambda m: (branch_order.get(m["branch"], 9), m["gen"], -m["soloViews"], m["name"]))
    return members_list


def _catalog_stats(
    final_songs: list[dict[str, Any]], member_count: int, skipped_unavailable: int
) -> dict[str, int]:
    collab_count = sum(1 for song in final_songs if song["isCollab"])
    return {
        "totalSongs": len(final_songs),
        "originalSongs": sum(1 for song in final_songs if song["type"] == "original"),
        "coverSongs": sum(1 for song in final_songs if song["type"] == "cover"),
        "collabSongs": collab_count,
        "soloSongs": len(final_songs) - collab_count,
        "totalViews": sum(song["views"] for song in final_songs),
        "memberCount": member_count,
        "skippedUnavailable": skipped_unavailable,
    }


def _print_catalog_summary(payload: dict[str, Any], skipped_mislinked: list[_MislinkedVideo]) -> None:
    stats = payload["stats"]
    if skipped_mislinked:
        print(f"  已自动过滤 Wiki 误贴原曲 MV：{len(skipped_mislinked)} 条", flush=True)
        for vid, ch, tit, vw in sorted(skipped_mislinked, key=lambda x: -x[3])[:8]:
            print(f"    - 剔除 {vw:>11,} | {ch} | {tit[:45]} ({vid})", flush=True)
    print(
        f"\n完成！已写入 {OUTPUT_PATH}\n"
        f"  收录有效曲目：{stats['totalSongs']} 首（原创 {stats['originalSongs']} / 翻唱 {stats['coverSongs']} / 其中合作作品 {stats['collabSongs']}）\n"
        f"  覆盖成员：{stats['memberCount']} 位，缺少可用数据跳过 {stats['skippedUnavailable']} 个视频\n"
        f"  全库累计播放量：{stats['totalViews']:,}",
        flush=True,
    )
    print("  Top 10 预览：")
    for idx, s in enumerate(payload["songs"][:10], 1):
        tag = "[合作]" if s["isCollab"] else "[单人]"
        kind = "原创" if s["type"] == "original" else "翻唱"
        who = ", ".join(s["members"][:3]) if s["members"] else s["channel"]
        print(f"   {idx:2d}. {s['views']:>12,} | {tag}{kind} | {s['title'][:40]} — {who}")


def _carry_forward_existing_songs(
    existing_catalog: dict[str, Any],
    wiki_songs: dict[str, dict[str, Any]],
    valid_members: dict[str, dict[str, Any]],
) -> list[str]:
    """保留既有 songs.json 中本次 Wiki/频道扫描偶发漏扫的正版曲目（如 Releases 发行音频与人工核实曲目），避免定时刷新丢歌导致校验失败。"""
    carried: list[str] = []
    for item in existing_catalog.get("songs") or []:
        if not isinstance(item, dict):
            continue
        vid = str(item.get("id") or "").strip()
        if not vid or vid in wiki_songs:
            continue
        if vid in classification.CONFIRMED_NON_HOLO_VIDEO_IDS:
            continue
        title = str(item.get("title") or "").strip()
        if classification.exclude_from_ranking(vid, title):
            continue
        wiki_sub = str(item.get("ytTitle") or "").strip()
        members = [m for m in (item.get("members") or []) if m in valid_members]
        wiki_songs[vid] = {
            "videoId": vid,
            "title": wiki_sub or title,
            "type": item.get("type") if item.get("type") in ("original", "cover") else "original",
            "isCollab": bool(item.get("isCollab")),
            "members": members,
            "collabNote": str(item.get("collabNote") or ""),
            "releaseDate": str(item.get("publishDate") or ""),
        }
        carried.append(vid)
    return carried


MIN_YT_REFRESH_SUCCESS_RATIO = 0.50


def _assert_refresh_healthy(
    *,
    wiki: _WikiCatalog,
    existing_catalog: dict[str, Any] | None,
    songs: list[dict[str, Any]],
    members: list[dict[str, Any]],
    yt_attempted: int,
    yt_succeeded: int,
    changes: discovery.ChannelChanges,
    is_limited: bool,
) -> None:
    """
    写盘前熔断门禁：防止 YouTube 抓取失败/空数据或残缺结果写回 songs.json，
    避免后续 build_view_trends.py 把失效数据写入 view_snapshots.json。
    """
    if not members or not songs:
        raise SystemExit(
            f"[ERROR] 刷新结果为空（成员 {len(members)} / 曲目 {len(songs)}），已中止写入以保护 data/songs.json 与快照。"
        )

    if yt_attempted > 0:
        ratio = yt_succeeded / yt_attempted
        if yt_succeeded == 0:
            raise SystemExit(
                f"[ERROR] YouTube 视频元数据抓取全部失败（0/{yt_attempted}），已中止写入以保护 data/songs.json 与 view_snapshots.json。"
            )
        if ratio < MIN_YT_REFRESH_SUCCESS_RATIO:
            raise SystemExit(
                f"[ERROR] YouTube 视频元数据抓取成功率过低（{yt_succeeded}/{yt_attempted} = {ratio:.1%} < {MIN_YT_REFRESH_SUCCESS_RATIO:.0%}），"
                f"已中止写入以避免写入残缺数据。"
            )

    if wiki.degraded and changes.channels_attempted > 0 and (changes.videos_seen == 0 or changes.channels_succeeded == 0):
        raise SystemExit(
            f"[ERROR] Wiki 降级模式下 YouTube 频道扫描失败或返回空数据"
            f"（成功频道 {changes.channels_succeeded}/{changes.channels_attempted}，扫描视频 {changes.videos_seen} 条），"
            f"已中止写入以保护 data/songs.json 与 view_snapshots.json。"
        )

    if existing_catalog and not is_limited:
        prev_songs = len(existing_catalog.get("songs") or [])
        prev_members = len(existing_catalog.get("members") or [])
        if prev_members > 0 and len(members) < prev_members:
            raise SystemExit(
                f"[ERROR] 成员数异常减少（{prev_members} -> {len(members)}），已中止写入以保护 data/songs.json。"
            )
        if prev_songs > 0 and len(songs) < int(prev_songs * 0.95):
            raise SystemExit(
                f"[ERROR] 曲目数异常缩减超过 5%（{prev_songs} -> {len(songs)}），已中止写入以保护 data/songs.json。"
            )


def _refresh_catalog(args: argparse.Namespace, limits: channels.PageLimits) -> None:
    existing_catalog: dict[str, Any] | None = None
    if OUTPUT_PATH.exists():
        existing_catalog = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))

    wiki = _fetch_wiki_catalog(existing_catalog)
    video_ids = list(wiki.songs)
    if args.limit > 0:
        video_ids = video_ids[: args.limit]
        print(f"      [测试模式] 仅抓取前 {len(video_ids)} 个视频", flush=True)

    cache = _open_cache(args)
    if existing_catalog:
        cache.remember_catalog(existing_catalog)
    yt_attempted, yt_succeeded = metadata.refresh_wiki(video_ids, cache, args.workers)

    changes = discovery.scan_holo_youtube_channels(
        members=wiki.members,
        member_pages=wiki.member_pages,
        existing_songs=wiki.songs,
        cache=cache,
        workers=args.workers,
        limits=limits,
        scan_releases=not args.no_releases,
        dump_playlists_path=args.dump_playlists,
    )
    wiki.songs.update(changes.credited_songs)
    if changes.new_records:
        wiki.songs.update(wiki_parser.merge_song_records(changes.new_records, wiki.members))
        video_ids = list(wiki.songs)
        cache.save()

    if existing_catalog and args.limit <= 0:
        carried = _carry_forward_existing_songs(existing_catalog, wiki.songs, wiki.members)
        if carried:
            print(f"      [无损兜底] 保留并继续追踪 {len(carried)} 首本次扫描未返回但已入库的正版曲目", flush=True)
            c_att, c_ok = metadata.refresh_wiki(carried, cache, args.workers)
            yt_attempted += c_att
            yt_succeeded += c_ok
            video_ids = list(wiki.songs)
            cache.save()

    if args.refine_approx:
        metadata.refine_approximate_views(video_ids, cache, args.workers)
        metadata.fill_missing_durations(video_ids, cache, args.workers)

    songs, unavailable, mislinked = _rank_songs(wiki, video_ids, cache.entries)
    members = _rank_members(wiki.members, songs)
    _assert_refresh_healthy(
        wiki=wiki,
        existing_catalog=existing_catalog,
        songs=songs,
        members=members,
        yt_attempted=yt_attempted,
        yt_succeeded=yt_succeeded,
        changes=changes,
        is_limited=args.limit > 0,
    )
    stats = _catalog_stats(songs, len(members), unavailable)
    akatsuki = akatsuki_catalog.fetch_akatsuki_dataset(cache, args.workers, limits)
    prev_akatsuki = (existing_catalog or {}).get("akatsuki")
    if (
        isinstance(prev_akatsuki, dict)
        and prev_akatsuki.get("songs")
        and len(akatsuki.get("songs") or []) < int(len(prev_akatsuki["songs"]) * 0.7)
    ):
        print(
            f"      [WARN] 晓组织抓取结果异常偏少（{len(akatsuki.get('songs') or [])} < {len(prev_akatsuki['songs'])}），"
            f"已保留既有晓组织榜单以避免写入残缺数据。",
            flush=True,
        )
        akatsuki = prev_akatsuki
    cache.save()

    payload = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": stats,
        "members": members,
        "songs": songs,
        "akatsuki": akatsuki,
    }
    _write_catalog(payload)
    _print_catalog_summary(payload, mislinked)
    _report_pending(cache, payload, akatsuki)


def main() -> None:
    args = _parse_args()
    limits = channels.PageLimits.from_cli(args.max_pages)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[1/4] 初始化完成，代理设置：{client.PROXY_URL or '直连'}", flush=True)

    if args.backfill_ja:
        _backfill_ja(args)
    elif args.akatsuki_only and OUTPUT_PATH.exists():
        _refresh_akatsuki(args, limits)
    else:
        _refresh_catalog(args, limits)


if __name__ == "__main__":
    main()
