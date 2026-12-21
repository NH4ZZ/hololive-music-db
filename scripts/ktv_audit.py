#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hololive KTV 字幕审核与三路分流引擎（防迷惑标题 + 轻量 UP 主加权 + 逐条 bvid 覆写）。

设计红线：
  1. 绝不删除 assets/ktv_videos.js 或 data/songs.json 中的原始视频/歌曲记录。
  2. 只读 data/ktv_overrides.json，绝不自动覆盖或清空人工覆写文件。
  3. 严禁硬性封杀整位 UP 主（无 blocked_uploaders），所有人工放行/剔除均以单条 bvid 为准。
  4. trusted_uploaders 仅作“免审常规单曲”加权放行，仍严格受时长上限与硬录播词约束。
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
import shutil
import sys
import tempfile
from contextlib import ExitStack
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(ROOT_DIR / "scripts") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "scripts"))

# 已人工确认的核心 KTV 白名单 UID
CORE_WHITELIST_UIDS = {
    "399214913",  # 站长（铵盐之主owo）
    "353057263",  # 偶像大头官方
    "241845365",  # 核心 KTV 源
    "623035",     # 核心 KTV 源
}

# 常规单曲时长上限（秒）：>= 30 分钟视为整场/长录播风险
MAX_SINGLE_DURATION_SEC = 1800

# 强 KTV 特征词：命中时说明视频明确属于练歌/卡拉OK/伴奏/注音类，防止被 4K/Hi-Res 等附加画质词误杀
STRONG_KTV_RE = re.compile(
    r"ktv|卡拉ok|卡拉ＯＫ|カラオケ|ニコカラ|karaoke|off\s*vocal|on\s*vocal|offvocal|onvocal|"
    r"オンボーカル|オフボーカル|罗马音|羅馬音|纯k|純k|练歌|練歌|跟唱|伴奏|平假名|假名注音|注音字幕|lin-k",
    flags=re.I,
)

# 硬录播/整场排除词：即使对 trusted_uploaders 也严格生效，防止把同号直播录播/整场 LIVE 混入
HARD_ARCHIVE_EXCLUDE_RE = re.compile(
    r"全熟|激光全熟|全场熟肉|全場熟肉|整场|整場|全场录播|全場錄播|演唱会全场|演唱會全場|"
    r"live\s*archive|直播录像|直播錄像|录播|錄播|歌枠|歌回|生诞.*全程|生誕.*全程|3d\s*live.*全程",
    flags=re.I,
)

# 第 3 档明确非 KTV 特征（仅在无强 KTV 词时触发）
TIER3_NON_KTV_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    (
        "整场/LIVE录播",
        re.compile(
            r"全熟|激光全熟|3d\s*live|生诞\s*live|生誕\s*live|周年\s*live|solo\s*live|演唱会|演唱會|录播|錄播|歌枠|歌回|live\s*archive",
            flags=re.I,
        ),
    ),
    (
        "4K60帧/Hi-Res无损搬运",
        re.compile(
            r"4k\s*60|60帧|60幀|hi-?res|无损音质|無損音質|无损搬运|無損搬運|(?:^|[\s【\[/])4k(?:[\s】\]/]|$)",
            flags=re.I,
        ),
    ),
    (
        "舞台/偶像服/反应/杂谈切片",
        re.compile(
            r"偶像服|舞美|舞台|reaction|反应|反應|歌切|切片|杂谈|雜談|剪辑|剪輯|盘点|盤點|鬼畜|手书|手書|mmd|歌词分解|歌詞分解|分解学习|分解學習|日语学习|日語學習|翻唱教学|教学|教學",
            flags=re.I,
        ),
    ),
    (
        "纯中字/中日/双语熟肉搬运",
        re.compile(
            r"中文字幕|中日字幕|中日双语|中日雙語|双语字幕|雙語字幕|中文特效字幕|特效字幕|熟肉|中字版|中字歌切",
            flags=re.I,
        ),
    ),
]


def load_overrides(root_dir: Path = ROOT_DIR) -> dict[str, Any]:
    """只读加载人工覆写表 data/ktv_overrides.json，绝不修改原文件。"""
    path = root_dir / "data" / "ktv_overrides.json"
    default: dict[str, Any] = {
        "approved_bvids": set(),
        "rejected_bvids": set(),
        "trusted_uploaders": set(),
        "trusted_uploader_meta": {},
        "notes": {},
        "raw": {
            "approved_bvids": [],
            "rejected_bvids": [],
            "trusted_uploaders": [],
            "notes": {},
        },
    }
    if not path.exists():
        return default
    raw = json.loads(path.read_text(encoding="utf-8"))

    approved = {str(b).strip() for b in (raw.get("approved_bvids") or []) if str(b).strip()}
    rejected = {str(b).strip() for b in (raw.get("rejected_bvids") or []) if str(b).strip()}
    trusted: set[str] = set()
    trusted_meta: dict[str, dict[str, str]] = {}
    for entry in (raw.get("trusted_uploaders") or []):
        if isinstance(entry, dict):
            uid = str(entry.get("uid") or "").strip()
            if uid:
                trusted.add(uid)
                trusted_meta[uid] = {
                    "name": str(entry.get("name") or "").strip(),
                    "note": str(entry.get("note") or "").strip(),
                }
        else:
            uid = str(entry or "").strip()
            if uid:
                trusted.add(uid)
                trusted_meta[uid] = {"name": "", "note": ""}

    notes = raw.get("notes") if isinstance(raw.get("notes"), dict) else {}
    bvid_to_video_id = raw.get("bvid_to_video_id") if isinstance(raw.get("bvid_to_video_id"), dict) else {}
    bvid_to_song_id = raw.get("bvid_to_song_id") if isinstance(raw.get("bvid_to_song_id"), dict) else {}
    return {
        "approved_bvids": approved,
        "rejected_bvids": rejected,
        "trusted_uploaders": trusted,
        "trusted_uploader_meta": trusted_meta,
        "notes": notes,
        "bvid_to_video_id": bvid_to_video_id,
        "bvid_to_song_id": bvid_to_song_id,
        "raw": raw,
    }


def _parse_duration_sec(val: Any) -> int:
    if isinstance(val, (int, float)):
        return max(0, int(val))
    s = str(val or "").strip()
    if not s:
        return 0
    if s.isdigit():
        return int(s)
    parts = s.split(":")
    if all(p.isdigit() for p in parts):
        sec = 0
        for p in parts:
            sec = sec * 60 + int(p)
        return sec
    return 0


def format_duration_mmss(sec: int) -> str:
    sec = max(0, int(sec or 0))
    if sec <= 0:
        return ""
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h > 0:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def _match_tier3_reasons(title: str, duration: int) -> list[str]:
    reasons: list[str] = []
    if duration >= MAX_SINGLE_DURATION_SEC:
        reasons.append(f"超长场次({format_duration_mmss(duration)})")
    for label, pat in TIER3_NON_KTV_PATTERNS:
        if pat.search(title):
            reasons.append(label)
    return reasons


def classify_ktv_video(video: dict[str, Any], overrides: dict[str, Any]) -> dict[str, Any]:
    """
    三路分流审核（仅防迷惑分流，不做复杂打分）：
      - status: "published" | "pending" | "rejected"
      - tier:   "manual_approved" | "manual_rejected" | "core_whitelist" | "trusted_uploader" | "tier3_non_ktv" | "pending_review"
      - reason: 人类可读简短原因
    """
    bvid = str(video.get("bvid") or "").strip()
    uid = str(video.get("uid") or "").strip()
    title = str(video.get("title") or "").strip()
    duration = _parse_duration_sec(video.get("duration"))
    has_strong_ktv = bool(STRONG_KTV_RE.search(title))
    has_hard_archive = bool(HARD_ARCHIVE_EXCLUDE_RE.search(title))
    is_overlong = duration >= MAX_SINGLE_DURATION_SEC

    # 1. 最高优先级：人工逐条 bvid 覆写
    if bvid in overrides["rejected_bvids"]:
        note = str((overrides.get("notes") or {}).get(bvid) or "").strip()
        return {
            "status": "rejected",
            "tier": "manual_rejected",
            "reason": f"人工剔除{('：' + note) if note else ''}",
            "has_strong_ktv": has_strong_ktv,
        }
    if bvid in overrides["approved_bvids"]:
        note = str((overrides.get("notes") or {}).get(bvid) or "").strip()
        return {
            "status": "published",
            "tier": "manual_approved",
            "reason": f"人工放行{('：' + note) if note else ''}",
            "has_strong_ktv": has_strong_ktv,
        }

    # 2. 硬录播 / 超长场次拦截（即使对核心/信任 UP 主也生效，避免把同号录播混入）
    if (is_overlong or has_hard_archive) and not has_strong_ktv:
        reasons = _match_tier3_reasons(title, duration) or ["超长/硬录播排除"]
        return {
            "status": "rejected",
            "tier": "tier3_non_ktv",
            "reason": "第3档明确非KTV：" + "、".join(reasons),
            "has_strong_ktv": False,
        }
    if is_overlong and has_strong_ktv:
        return {
            "status": "pending",
            "tier": "pending_review",
            "reason": f"含KTV词但时长偏长({format_duration_mmss(duration)})，需人工复核",
            "has_strong_ktv": True,
        }

    # 3. 核心白名单直通（常规单曲，含强 KTV 词予以保留防误杀）
    if uid in CORE_WHITELIST_UIDS:
        return {
            "status": "published",
            "tier": "core_whitelist",
            "reason": "核心白名单常规单曲直通",
            "has_strong_ktv": has_strong_ktv,
        }

    # 4. trusted_uploaders 加权放行（免审常规单曲，仍受时长与硬录播词约束）
    if uid in overrides["trusted_uploaders"]:
        if has_hard_archive:
            return {
                "status": "pending",
                "tier": "pending_review",
                "reason": "信任UP主但命中录播词，转待审复核",
                "has_strong_ktv": has_strong_ktv,
            }
        if not has_strong_ktv:
            t3 = _match_tier3_reasons(title, duration)
            if t3:
                return {
                    "status": "rejected",
                    "tier": "tier3_non_ktv",
                    "reason": "第3档明确非KTV（无强KTV词）：" + "、".join(t3),
                    "has_strong_ktv": False,
                }
        return {
            "status": "published",
            "tier": "trusted_uploader",
            "reason": "信任UP主常规单曲加权直通",
            "has_strong_ktv": has_strong_ktv,
        }

    # 5. 非白名单 / 非信任外部 UP 主：先判第 3 档明确非 KTV（无强 KTV 词 + 命中迷惑特征）
    if not has_strong_ktv:
        t3 = _match_tier3_reasons(title, duration)
        if t3:
            return {
                "status": "rejected",
                "tier": "tier3_non_ktv",
                "reason": "第3档明确非KTV：" + "、".join(t3),
                "has_strong_ktv": False,
            }
        return {
            "status": "pending",
            "tier": "pending_review",
            "reason": "外部新增且无强KTV词，待人工核验",
            "has_strong_ktv": False,
        }

    # 6. 外部新增含强 KTV 词但 UP 主未审：统一进待审队列，不直接污染正式展示列表
    return {
        "status": "pending",
        "tier": "pending_review",
        "reason": "外部新UP主（含强KTV词），待审核确认后入主库",
        "has_strong_ktv": True,
    }


def apply_audit_to_videos(
    videos: list[dict[str, Any]],
    overrides: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """无损为每条视频打上 reviewStatus / reviewTier / reviewReason，不删除任何原始条目。"""
    tagged: list[dict[str, Any]] = []
    buckets: dict[str, list[dict[str, Any]]] = {
        "published": [],
        "pending": [],
        "rejected": [],
        "tier3_non_ktv": [],
    }
    for v in videos:
        item = dict(v)
        verdict = classify_ktv_video(item, overrides)
        item["reviewStatus"] = verdict["status"]
        item["reviewTier"] = verdict["tier"]
        item["reviewReason"] = verdict["reason"]
        tagged.append(item)
        buckets[verdict["status"]].append(item)
        if verdict["tier"] == "tier3_non_ktv":
            buckets["tier3_non_ktv"].append(item)
    return tagged, buckets


def build_review_queue(
    root_dir: Path,
    tagged_videos: list[dict[str, Any]],
    published_coverage: dict[str, Any],
    overrides: dict[str, Any],
) -> dict[str, Any]:
    """
    构建按 UP 主分组的待审队列 scripts/ktv_review_queue.json：
      - 标注 is_missing_gap（该曲目前在正式已发布 KTV 库中是否暂无任何 KTV 字幕）
      - 填补空白的新歌排在最前面
    """
    import build_ktv_coverage

    _songs_data, _songs, songs_by_id, song_index = build_ktv_coverage.build_song_index(root_dir)
    link_overrides = build_ktv_coverage.load_ktv_link_overrides(root_dir)
    by_song_published = published_coverage.get("bySong") or {}

    pending_items = [v for v in tagged_videos if v.get("reviewStatus") == "pending"]
    enriched_pending: list[dict[str, Any]] = []

    for v in pending_items:
        bvid = str(v.get("bvid") or "").strip()
        title = str(v.get("title") or "").strip()
        uid = str(v.get("uid") or "").strip()
        uploader = str(v.get("uploader") or f"UID {uid}").strip()
        dur_sec = _parse_duration_sec(v.get("duration"))
        url = str(v.get("url") or f"https://www.bilibili.com/video/{bvid}/").strip()
        cover = str(v.get("cover") or "").strip()
        singer_ids = list(v.get("singerIds") or [])
        group_ids = list(v.get("groupIds") or [])

        exact_matched_ids = build_ktv_coverage.match_video_exact_songs(
            v, song_index, link_overrides=link_overrides, root=root_dir
        )

        # 判断是否填补空白：匹配到的正式曲目在当前已发布库中既无 exact 也无 other（暂无任何 KTV 字幕）
        gap_song_ids = []
        for sid in exact_matched_ids:
            link = by_song_published.get(sid)
            has_any = bool(link and (link.get("exact") or link.get("other")))
            if not has_any:
                gap_song_ids.append(sid)

        is_missing_gap = len(gap_song_ids) > 0
        matched_titles = [
            f"{songs_by_id[sid].get('title', sid)} ({int(songs_by_id[sid].get('views') or 0):,})"
            for sid in (gap_song_ids or exact_matched_ids)[:3]
            if sid in songs_by_id
        ]
        max_song_views = max(
            (int(songs_by_id[sid].get("views") or 0) for sid in (gap_song_ids or exact_matched_ids) if sid in songs_by_id),
            default=0,
        )

        enriched_pending.append({
            "bvid": bvid,
            "title": title,
            "uploader": uploader,
            "uid": uid,
            "duration": dur_sec,
            "durationText": format_duration_mmss(dur_sec),
            "views": int(v.get("views") or 0),
            "publishDate": str(v.get("publishDate") or ""),
            "cover": cover,
            "url": url,
            "reason": str(v.get("reviewReason") or "外部未审新增"),
            "has_strong_ktv": bool(STRONG_KTV_RE.search(title)),
            "is_missing_gap": is_missing_gap,
            "matched_song_ids": gap_song_ids or exact_matched_ids,
            "matched_song_titles": matched_titles,
            "max_song_views": max_song_views,
            "singerIds": singer_ids,
            "groupIds": group_ids,
        })

    # 按 UP 主分组，组内填补空白的新歌排最前面（再按对应主曲播放量 & B 站播放量降序）
    groups_map: dict[str, dict[str, Any]] = {}
    for item in enriched_pending:
        uid = item["uid"] or "unknown"
        if uid not in groups_map:
            groups_map[uid] = {
                "uid": uid,
                "uploader": item["uploader"],
                "spaceUrl": f"https://space.bilibili.com/{uid}",
                "is_trusted": uid in overrides["trusted_uploaders"],
                "total_count": 0,
                "missing_gap_count": 0,
                "items": [],
            }
        g = groups_map[uid]
        g["items"].append(item)
        g["total_count"] += 1
        if item["is_missing_gap"]:
            g["missing_gap_count"] += 1

    grouped_list = list(groups_map.values())
    for g in grouped_list:
        g["items"].sort(
            key=lambda x: (
                1 if x["is_missing_gap"] else 0,
                1 if x["has_strong_ktv"] else 0,
                int(x["max_song_views"] or 0),
                int(x["views"] or 0),
            ),
            reverse=True,
        )

    grouped_list.sort(
        key=lambda g: (
            g["missing_gap_count"],
            g["total_count"],
            max((int(x["max_song_views"] or 0) for x in g["items"]), default=0),
            max((int(x["views"] or 0) for x in g["items"]), default=0),
        ),
        reverse=True,
    )

    flat_items = sorted(
        enriched_pending,
        key=lambda x: (
            1 if x["is_missing_gap"] else 0,
            1 if x["has_strong_ktv"] else 0,
            int(x["max_song_views"] or 0),
            int(x["views"] or 0),
        ),
        reverse=True,
    )

    return {
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total_pending": len(enriched_pending),
            "missing_gap_pending": sum(1 for x in enriched_pending if x["is_missing_gap"]),
            "uploader_groups": len(grouped_list),
            "published_count": sum(1 for v in tagged_videos if v.get("reviewStatus") == "published"),
            "rejected_count": sum(1 for v in tagged_videos if v.get("reviewStatus") == "rejected"),
        },
        "groups": grouped_list,
        "items": flat_items,
    }


def _read_payload(path: Path, variable: str = "") -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    if variable:
        match = re.search(rf"window\.{re.escape(variable)}\s*=\s*(\{{.*\}})\s*;?\s*$", text, re.S)
        if not match:
            raise ValueError(f"无法解析 {path}")
        text = match.group(1)
    obj = json.loads(text)
    if not isinstance(obj, dict):
        raise ValueError(f"需要对象格式：{path}")
    return obj


def read_video_data(path: Path) -> dict[str, Any]:
    data = _read_payload(path, "__HOLO_KTV_DATA__")
    videos = data.get("videos")
    if not isinstance(videos, list) or not videos:
        raise ValueError(f"缺少历史 KTV 视频：{path}")
    return data


def _changed(path: Path, payload: dict[str, Any], timestamp: str, variable: str = "") -> bool:
    try:
        old = _read_payload(path, variable)
    except (FileNotFoundError, ValueError):
        return True
    if not old.get(timestamp):
        return True
    old[timestamp] = payload[timestamp]
    return old != payload


def _replace_batch(root_dir: Path, changes: dict[Path, str]) -> None:
    """先完成全部临时文件和备份。替换中途失败时按逆序恢复。"""
    with tempfile.TemporaryDirectory(dir=root_dir) as backup_dir, ExitStack() as cleanup:
        staged = {}
        for target, text in changes.items():
            tmp = target.with_suffix(target.suffix + ".tmp")
            with tmp.open("x", encoding="utf-8") as f:
                cleanup.callback(tmp.unlink, missing_ok=True)
                f.write(text)
            backup = Path(backup_dir) / target.name
            if target.exists():
                shutil.copy2(target, backup)
            staged[target] = (tmp, backup)

        with ExitStack() as rollback:
            for target, (tmp, backup) in staged.items():
                tmp.replace(target)
                if backup.exists():
                    rollback.callback(backup.replace, target)
                else:
                    rollback.callback(target.unlink)
            rollback.pop_all()


def run_full_audit(
    root_dir: Path = ROOT_DIR,
    write_files: bool = True,
    *,
    fetched: dict[str, Any] | None = None,
    include_candidates: bool = True,
) -> dict[str, Any]:
    """抓取和离线审核共用视频、覆盖表和待审队列。独立审核还生成未关联候选报告。"""
    import build_ktv_coverage

    ktv_js_path = root_dir / "assets" / "ktv_videos.js"
    previous = read_video_data(ktv_js_path) if ktv_js_path.exists() or fetched is None else {}
    data = {**previous, **(fetched or {})}
    overrides = load_overrides(root_dir)
    tagged_videos, buckets = apply_audit_to_videos(data["videos"], overrides)
    data["videos"] = tagged_videos
    data["auditSummary"] = {
        "totalRaw": len(tagged_videos),
        "published": len(buckets["published"]),
        "pending": len(buckets["pending"]),
        "rejected": len(buckets["rejected"]),
        "tier3NonKtv": len(buckets["tier3_non_ktv"]),
    }
    videos_changed = data != previous or not data.get("updatedAt")
    if videos_changed:
        data["updatedAt"] = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 仅曲库、别名或绑定表变化时，视频可能没有变化，仍须重算两份派生数据。
    cov_payload, cov_audit = build_ktv_coverage.build_coverage(
        root_dir, override_videos=tagged_videos, ktv_updated_at=data["updatedAt"]
    )
    queue_payload = build_review_queue(root_dir, tagged_videos, cov_payload, overrides)
    changes: dict[Path, str] = {}
    cov_path = root_dir / "assets" / "ktv_coverage.js"
    queue_path = root_dir / "scripts" / "ktv_review_queue.json"
    if videos_changed:
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        changes[ktv_js_path] = f"/* 自动生成：由 fetch_bili_ktv.py 抓取自 Bilibili */\nwindow.__HOLO_KTV_DATA__={raw};\n"
    if _changed(cov_path, cov_payload, "updatedAt", "__HOLO_KTV_COVERAGE__"):
        changes[cov_path] = build_ktv_coverage.format_js(cov_payload)
    if _changed(queue_path, queue_payload, "generatedAt"):
        changes[queue_path] = json.dumps(queue_payload, ensure_ascii=False, indent=2) + "\n"
    if include_candidates:
        candidates = cov_audit["unlinkedCandidates"]
        candidates_path = root_dir / "scripts" / "unlinked_ktv_candidates.json"
        if _changed(candidates_path, candidates, "generatedAt"):
            changes[candidates_path] = json.dumps(candidates, ensure_ascii=False, indent=2) + "\n"
    if write_files and changes:
        _replace_batch(root_dir, changes)

    return {
        "changed_files": [path.name for path in changes],
        "total_raw": len(tagged_videos),
        "published": len(buckets["published"]),
        "pending": len(buckets["pending"]),
        "rejected": len(buckets["rejected"]),
        "tier3_non_ktv": buckets["tier3_non_ktv"],
        "queue_summary": queue_payload["summary"],
        "coverage_summary": cov_payload["summary"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="执行 KTV 三路分流审核、更新覆盖率并生成待审队列（绝不删除原始记录与人工覆写）")
    parser.add_argument("--dry-run", action="store_true", help="仅试运行输出统计，不写入任何文件")
    args = parser.parse_args()

    res = run_full_audit(ROOT_DIR, write_files=not args.dry_run)
    print("=" * 64)
    print(f"模式：{'DRY-RUN 试运行' if args.dry_run else '已同步写入'}")
    print(
        f"原始保留总数：{res['total_raw']} 条 | 正式展示(published)：{res['published']} 条 | "
        f"待审队列(pending)：{res['pending']} 条 | 已剔除(rejected)：{res['rejected']} 条"
    )
    print(
        f"待审队列统计：共 {res['queue_summary']['total_pending']} 条，"
        f"其中填补空白新歌 {res['queue_summary']['missing_gap_pending']} 条，"
        f"聚合为 {res['queue_summary']['uploader_groups']} 个 UP 主分组"
    )
    print(f"第 3 档明确非 KTV 假阳性：{len(res['tier3_non_ktv'])} 条")
    for v in res["tier3_non_ktv"]:
        print(f"  - [{v['bvid']}] ({v.get('uploader', '')}) {v.get('title', '')}  => {v.get('reviewReason', '')}")
    print("=" * 64)


if __name__ == "__main__":
    main()
