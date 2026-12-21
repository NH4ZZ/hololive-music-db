#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""计算已发视频的 KTV 覆盖，写出前端数据、候选清单和核对报告。

ktv_matching 负责同版和他版绑定，ktv_candidates 只给未匹配视频提出复核候选。
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path
from typing import Any, NamedTuple

ROOT_DIR = Path(__file__).resolve().parent.parent
for directory in (ROOT_DIR, ROOT_DIR / "scripts"):
    if str(directory) not in sys.path:
        sys.path.insert(0, str(directory))

from ktv_candidates import build_unlinked_candidates  # noqa: E402
from ktv_matching import (  # noqa: E402
    IndexedSong,
    LinkOverrides,
    build_song_index,
    load_ktv_link_overrides,
    match_video,
)
from ktv_text import extract_ktv_members  # noqa: E402

# Songs in KTV that are live clips, mashups, BGM, or non-official-MV performances (not missing songs).
# Populated after reviewing the unmatched report.
MANUAL_IGNORE: dict[str, str] = {}

BySong = dict[str, dict[str, list[str]]]


class _Coverage(NamedTuple):
    by_song: BySong
    details: list[dict[str, Any]]
    unmatched: list[dict[str, Any]]
    ignored: list[dict[str, Any]]


def _load_js_object(path: Path, var_name: str) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8", errors="ignore")
    idx = raw.find(var_name)
    if idx < 0:
        return {}
    start = raw.find("{", idx)
    end = raw.rfind("}")
    if start < 0 or end <= start:
        return {}
    return json.loads(raw[start:end + 1])


def match_video_exact_songs(
    video: dict[str, Any],
    song_index: list[IndexedSong],
    link_overrides: LinkOverrides | None = None,
    root: Path = ROOT_DIR,
) -> list[str]:
    """返回该 KTV 视频在主曲库中精确匹配（同曲+归一化同演唱者）的 song_id 列表。"""
    if link_overrides is None:
        link_overrides = load_ktv_link_overrides(root)
    links = match_video(video, song_index, link_overrides)
    return links.exact if links else []


def _classify_unmatched_reason(video: dict[str, Any]) -> str:
    t = video.get("title") or ""
    if re.search(r"(live\s*ver|生誕|生诞|周年|concert|fes|1st\s*live|2nd\s*live|3rd\s*live|4th\s*live|5th\s*live|6th\s*live|歌枠|karaoke\s*stream|弹唱|弾き語り)", t, re.I):
        return "live_or_stream"
    if not video.get("singerIds") and not video.get("groupIds"):
        return "no_singer_tag"
    if re.search(r"(cover|歌ってみた|covered)", t, re.I):
        return "likely_missing_cover_or_alias"
    return "likely_missing_song_or_alias"


def _unmatched_video(video: dict[str, Any]) -> dict[str, Any]:
    members, singers, groups = extract_ktv_members(video)
    bvid = video.get("bvid") or ""
    item = {
        "bvid": bvid,
        "title": video.get("title") or "",
        "url": video.get("url") or f"https://www.bilibili.com/video/{bvid}/",
        "views": int(video.get("views") or 0),
        "publishDate": video.get("publishDate") or "",
        "singerIds": singers,
        "memberIds": sorted(members),
        "groupIds": groups,
    }
    item["reason"] = _classify_unmatched_reason(item)
    return item


def _published_videos(root: Path, videos: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if any(not v.get("reviewStatus") for v in videos):
        import ktv_audit

        overrides = ktv_audit.load_overrides(root)
        videos = [
            v if v.get("reviewStatus") else {**v, "reviewStatus": ktv_audit.classify_ktv_video(v, overrides)["status"]}
            for v in videos
        ]
    return [v for v in videos if v.get("reviewStatus") == "published"]


def _group_by_song(
    videos: list[dict[str, Any]],
    songs_by_id: dict[str, dict[str, Any]],
    song_index: list[IndexedSong],
    overrides: LinkOverrides,
) -> _Coverage:
    by_song: BySong = {}
    order: dict[str, tuple[str, int]] = {}
    details = []
    unmatched = []
    ignored = []
    for video in videos:
        bvid = video.get("bvid") or ""
        title = video.get("title") or ""
        order[bvid] = (video.get("publishDate") or "", int(video.get("views") or 0))
        # 已发布视频的时长须能按秒读取，格式错误时中止本次生成。
        int(video.get("duration") or 0)
        if bvid in MANUAL_IGNORE:
            ignored.append({"bvid": bvid, "title": title, "reason": MANUAL_IGNORE[bvid]})
            continue
        links = match_video(video, song_index, overrides)
        if not links:
            unmatched.append(_unmatched_video(video))
            continue

        # 同一视频可以同时覆盖同版和他版，统计视频总数时只计一次。
        for kind, song_ids in (("exact", links.exact), ("other", links.other)):
            for song_id in song_ids:
                entry = by_song.setdefault(song_id, {"exact": [], "other": []})
                if bvid not in entry[kind]:
                    entry[kind].append(bvid)

        primary = (links.exact or links.other)[0]
        detail = {
            "bvid": bvid,
            "ktvTitle": title,
            "status": "exact" if links.exact else "other",
            "songId": primary,
            "songTitle": songs_by_id[primary].get("title", ""),
            "score": links.score,
        }
        if links.manual:
            detail["via"] = "override"
        details.append(detail)

    for entry in by_song.values():
        for ids in entry.values():
            ids.sort(key=order.__getitem__, reverse=True)
    return _Coverage(by_song, details, unmatched, ignored)


def _tier_stats(subset: list[dict[str, Any]], by_song: BySong) -> dict[str, int]:
    exact_n = 0
    other_n = 0
    for s in subset:
        link = by_song.get(s["id"])
        if link and link["exact"]:
            exact_n += 1
        elif link and link["other"]:
            other_n += 1
    return {
        "total": len(subset),
        "exact": exact_n,
        "other": other_n,
        "missing": len(subset) - exact_n - other_n,
    }


def build_coverage(
    root: Path = ROOT_DIR,
    override_videos: list[dict[str, Any]] | None = None,
    published_only: bool = True,
    *,
    ktv_updated_at: str | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    songs_data, songs, songs_by_id, song_index = build_song_index(root)
    if override_videos is None or ktv_updated_at is None:
        ktv_data = _load_js_object(root / "assets" / "ktv_videos.js", "__HOLO_KTV_DATA__")
        if override_videos is None:
            override_videos = ktv_data["videos"]
        if ktv_updated_at is None:
            ktv_updated_at = ktv_data.get("updatedAt") or ""
    videos = _published_videos(root, override_videos) if published_only else override_videos
    coverage = _group_by_song(videos, songs_by_id, song_index, load_ktv_link_overrides(root))
    by_song = coverage.by_song
    tiers = {"all": _tier_stats(songs, by_song)}
    for millions in (30, 10, 5, 1):
        subset = [s for s in songs if (s.get("views") or 0) >= millions * 1_000_000]
        tiers[f"{millions}m"] = _tier_stats(subset, by_song)

    payload = {
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "songUpdatedAt": songs_data.get("updatedAt") or "",
        "ktvUpdatedAt": ktv_updated_at,
        "summary": {
            "totalKtv": len(videos),
            "matchedExactKtv": sum(d["status"] == "exact" for d in coverage.details),
            "matchedOtherKtv": sum(d["status"] == "other" for d in coverage.details),
            "unmatchedKtv": len(coverage.unmatched),
            "ignoredKtv": len(coverage.ignored),
            "tiers": tiers,
        },
        "bySong": by_song,
    }

    audit = {
        "summary": payload["summary"],
        "unmatched": coverage.unmatched,
        "unlinkedCandidates": build_unlinked_candidates(coverage.unmatched, song_index),
        "ignored": coverage.ignored,
        "matchDetails": coverage.details,
        "topMissing10m": [
            {
                "id": s["id"],
                "title": s.get("title", ""),
                "type": s.get("type", ""),
                "isCollab": bool(s.get("isCollab")),
                "members": s.get("members") or [],
                "views": s.get("views") or 0,
                "publishDate": s.get("publishDate") or "",
                "status": "other" if (by_song.get(s["id"], {}).get("other")) else "missing",
            }
            for s in sorted(songs, key=lambda x: -(x.get("views") or 0))
            if (s.get("views") or 0) >= 10_000_000 and not (by_song.get(s["id"], {}).get("exact"))
        ],
    }
    return payload, audit


def write_unlinked_candidates(payload: dict[str, Any], out_path: Path) -> None:
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out_path)


def format_js(payload: dict[str, Any]) -> str:
    return (
        "/* Auto-generated by scripts/build_ktv_coverage.py */\n"
        "window.__HOLO_KTV_COVERAGE__="
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        + ";\n"
    )


def write_js(payload: dict[str, Any], out_path: Path) -> None:
    tmp = out_path.with_suffix(".js.tmp")
    tmp.write_text(format_js(payload), encoding="utf-8")
    tmp.replace(out_path)


def _exact_percent(tier: dict[str, int]) -> float:
    return tier["exact"] / tier["total"] * 100 if tier["total"] else 0.0


def write_markdown_report(audit: dict[str, Any], report_path: Path) -> None:
    sm = audit["summary"]
    lines = [
        "# KTV 字幕覆盖率与未匹配视频核对报告",
        "",
        f"- KTV 视频总数：{sm['totalKtv']}",
        f"- 精确命中同演唱者曲目：{sm['matchedExactKtv']}",
        f"- 匹配到同曲其他演唱版本：{sm['matchedOtherKtv']}",
        f"- 未匹配 KTV 视频：{sm['unmatchedKtv']}",
        "",
        "## 按播放量档位统计",
        "",
        "| 档位 | 曲目数 | 已有同版 KTV | 仅有其他版本 | 完全缺口 | 同版覆盖率 |",
        "| --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    labels = [("all", "全库"), ("30m", "30M+"), ("10m", "10M+"), ("5m", "5M+"), ("1m", "1M+")]
    for key, label in labels:
        t = sm["tiers"][key]
        pct = _exact_percent(t)
        lines.append(f"| {label} | {t['total']} | {t['exact']} | {t['other']} | {t['missing']} | {pct:.1f}% |")

    lines.extend([
        "",
        "## 10M+ 播放量未做同版 KTV 字幕清单（前 30 首）",
        "",
        "| 播放量 | 类型 | 状态 | 歌名 | 演唱者 | YouTube |",
        "| ---: | --- | --- | --- | --- | --- |",
    ])
    for item in audit["topMissing10m"][:30]:
        st = "仅有他版" if item["status"] == "other" else "完全缺口"
        kind = "原创" if item["type"] == "original" else "翻唱"
        if item["isCollab"]:
            kind += "合作"
        mem = ", ".join(item["members"][:3]) + (" 等" if len(item["members"]) > 3 else "")
        title = item["title"].replace("|", "\\|")
        lines.append(f"| {item['views']:,} | {kind} | {st} | {title} | {mem} | https://youtu.be/{item['id']} |")

    lines.extend([
        "",
        f"## 未匹配 KTV 视频明细（共 {len(audit['unmatched'])} 条）",
        "",
        "| BV 号 | 原因分类 | 演唱者 | 标题 | 近似候选 |",
        "| --- | --- | --- | --- | --- |",
    ])
    for u in audit["unmatched"]:
        mem = ", ".join(u["singerIds"][:3] or u["groupIds"][:2] or ["未标注"])
        title = u["title"].replace("|", "\\|")
        near = (u.get("nearMiss") or "").replace("|", "\\|")[:36]
        lines.append(f"| [{u['bvid']}]({u['url']}) | {u['reason']} | {mem} | {title} | {near} |")

    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Hololive <-> KTV subtitle coverage mapping")
    parser.add_argument("--out", default=str(ROOT_DIR / "assets" / "ktv_coverage.js"))
    parser.add_argument("--candidates-out", default=str(ROOT_DIR / "scripts" / "unlinked_ktv_candidates.json"))
    parser.add_argument("--report-md", default=None)
    parser.add_argument("--report-json", default=None)
    args = parser.parse_args()

    payload, audit = build_coverage(ROOT_DIR)
    write_js(payload, Path(args.out))
    if args.candidates_out:
        cand_path = Path(args.candidates_out)
        write_unlinked_candidates(audit["unlinkedCandidates"], cand_path)
    sm = payload["summary"]
    t_all = sm["tiers"]["all"]
    t_10m = sm["tiers"]["10m"]
    cs = audit["unlinkedCandidates"]["summary"]
    print(
        f"KTV coverage written to {args.out}: "
        f"exact={sm['matchedExactKtv']}, other={sm['matchedOtherKtv']}, unmatched={sm['unmatchedKtv']} / {sm['totalKtv']} KTV; "
        f"songs exact={t_all['exact']}/{t_all['total']} ({_exact_percent(t_all):.1f}%), "
        f"10M+ exact={t_10m['exact']}/{t_10m['total']} ({_exact_percent(t_10m):.1f}%)"
    )
    if args.candidates_out:
        print(
            f"Unlinked KTV candidates written to {args.candidates_out}: "
            f"unmatched={cs['totalUnmatched']}, withCandidates={cs['withCandidates']} "
            f"(high={cs['highConfidence']}, medium={cs['mediumConfidence']}, engine={audit['unlinkedCandidates']['romajiEngine']})"
        )
    if args.report_md:
        write_markdown_report(audit, Path(args.report_md))
        print(f"Markdown report written to {args.report_md}")
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON audit written to {args.report_json}")


if __name__ == "__main__":
    main()
