#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Hololive 音乐资料库播放量历史快照与近期热度趋势预计算脚本。

职责：
1. 维护后端滚动快照仓 `data/view_snapshots.json`（保留最近 40 天，前端不下载）；
2. 预计算前端轻量消费的 `data/view_trends.json`（近 1 日 / 近 7 日 / 近 30 日）；
3. 内置脏数据熔断保护：发现播放量异常缺失或总播放量暴跌时，拒绝覆写当天快照并保留上一版产物。
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_SONGS_PATH = ROOT_DIR / "data" / "songs.json"
DEFAULT_SNAPSHOTS_PATH = ROOT_DIR / "data" / "view_snapshots.json"
DEFAULT_TRENDS_PATH = ROOT_DIR / "data" / "view_trends.json"

BJ_TZ = dt.timezone(dt.timedelta(hours=8))
MAX_RETENTION_DAYS = 40

# 脏数据熔断门禁
MIN_VALID_VIEWS_RATIO = 0.95
MIN_SONG_COUNT_RATIO = 0.90
MIN_COMMON_VIEWS_RATIO = 0.95

# 增长率榜单底数保护（前端也会同步校验）
MIN_PCT_PREV_VIEWS = 10_000
MIN_PCT_DELTA = 5_000

# Git 历史冷启动节点：(commit_sha, snapshot_date_utc8)
DEFAULT_BOOTSTRAP_COMMITS: list[tuple[str, str]] = [
    ("72259c1", "2026-12-18"),
    ("834c519", "2026-12-20"),
]

# 时间窗选取规格：(target_days, min_days, max_days)
WINDOW_SPECS: dict[str, tuple[int, int, int]] = {
    "1d": (1, 1, 2),
    "7d": (7, 3, 14),
    "30d": (30, 15, 45),
}


def now_bj() -> dt.datetime:
    return dt.datetime.now(BJ_TZ)


def parse_iso_date(date_str: str) -> dt.date:
    return dt.date.fromisoformat(date_str)


def get_head_short_sha(root: Path = ROOT_DIR) -> str:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=root,
            encoding="utf-8",
            stderr=subprocess.DEVNULL,
        ).strip()
    except Exception:
        return ""


def extract_views_map(songs_payload: dict[str, Any]) -> tuple[dict[str, int], int, int]:
    """从 songs.json 结构提取 {id: views}，返回 (views_map, total_songs, valid_positive_count)。"""
    songs = songs_payload.get("songs")
    if not isinstance(songs, list):
        return {}, 0, 0
    views_map: dict[str, int] = {}
    valid_count = 0
    for item in songs:
        if not isinstance(item, dict):
            continue
        sid = str(item.get("id") or "").strip()
        if not sid:
            continue
        raw_v = item.get("views")
        try:
            v = int(raw_v)
        except (TypeError, ValueError):
            v = 0
        if v < 0:
            v = 0
        views_map[sid] = v
        if v > 0:
            valid_count += 1
    return views_map, len(songs), valid_count


def load_snapshots_store(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {"schemaVersion": 1, "snapshots": []}
    raw = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or not isinstance(raw.get("snapshots"), list):
        return {"schemaVersion": 1, "snapshots": []}
    return raw


def validate_snapshot_candidate(
    views_map: dict[str, int],
    total_songs: int,
    valid_count: int,
    existing_snapshots: list[dict[str, Any]],
    target_date: str,
) -> tuple[bool, str]:
    """脏数据熔断保护：校验通过返回 (True, '')，否则返回 (False, 原因)。"""
    if total_songs <= 0 or not views_map:
        return False, "当前 songs.json 为空或缺少有效曲目列表"

    valid_ratio = valid_count / total_songs
    if valid_ratio < MIN_VALID_VIEWS_RATIO:
        return (
            False,
            f"有效播放量曲目占比过低（{valid_count}/{total_songs} = {valid_ratio:.1%} < {MIN_VALID_VIEWS_RATIO:.0%}）",
        )

    # 寻找早于 target_date 的最近一份历史快照进行环比熔断校验
    prev_candidates = [
        s for s in existing_snapshots if isinstance(s, dict) and str(s.get("date") or "") < target_date
    ]
    if prev_candidates:
        prev = sorted(prev_candidates, key=lambda x: str(x.get("date") or ""))[-1]
        prev_views = prev.get("views") or {}
        if isinstance(prev_views, dict) and prev_views:
            if len(views_map) < len(prev_views) * MIN_SONG_COUNT_RATIO:
                return (
                    False,
                    f"曲目总数相对基线 {prev.get('date')} 异常骤降（{len(views_map)} vs {len(prev_views)}）",
                )
            common_ids = views_map.keys() & prev_views.keys()
            if common_ids:
                cur_sum = sum(int(views_map[k]) for k in common_ids)
                prev_sum = sum(int(prev_views[k]) for k in common_ids)
                if prev_sum > 0 and cur_sum < prev_sum * MIN_COMMON_VIEWS_RATIO:
                    return (
                        False,
                        f"共同曲目总播放量相对基线 {prev.get('date')} 异常暴跌（{cur_sum:,} vs {prev_sum:,}）",
                    )

    return True, ""


def upsert_snapshot(
    store: dict[str, Any],
    *,
    date_str: str,
    captured_at: str,
    source_commit: str,
    views_map: dict[str, int],
    retention_days: int = MAX_RETENTION_DAYS,
) -> dict[str, Any]:
    """同日幂等覆写并按日期升序排序、滚动清理超过 retention_days 天的旧节点。"""
    snapshots: list[dict[str, Any]] = [
        s
        for s in (store.get("snapshots") or [])
        if isinstance(s, dict) and str(s.get("date") or "") != date_str
    ]
    snapshots.append(
        {
            "date": date_str,
            "capturedAt": captured_at,
            "sourceCommit": source_commit,
            "songCount": len(views_map),
            "totalViews": sum(views_map.values()),
            "views": views_map,
        }
    )
    snapshots.sort(key=lambda x: str(x.get("date") or ""))

    if snapshots and retention_days > 0:
        latest_d = parse_iso_date(str(snapshots[-1]["date"]))
        cutoff = latest_d - dt.timedelta(days=retention_days)
        snapshots = [s for s in snapshots if parse_iso_date(str(s["date"])) >= cutoff]

    return {
        "schemaVersion": 1,
        "updatedAt": now_bj().isoformat(timespec="seconds"),
        "retentionDays": retention_days,
        "snapshots": snapshots,
    }


def select_baseline_snapshot(
    snapshots: list[dict[str, Any]],
    latest_date: dt.date,
    target_days: int,
    min_days: int,
    max_days: int,
) -> tuple[dict[str, Any] | None, int, str]:
    """按 `<= targetDate` 优先选取最近可用快照，无则按容差回落并如实汇报原因。"""
    if len(snapshots) < 2:
        return None, 0, "暂无足够历史快照对比"

    older: list[tuple[int, dict[str, Any]]] = []
    for snap in snapshots[:-1]:
        d = parse_iso_date(str(snap["date"]))
        diff = (latest_date - d).days
        if diff > 0:
            older.append((diff, snap))

    if not older:
        return None, 0, "暂无更早日期的历史快照"

    # 1. 优先在 date <= targetDate (即 diff >= target_days) 且 diff <= max_days 中选最接近 target_days 的
    le_target = [(diff, s) for diff, s in older if target_days <= diff <= max_days]
    if le_target:
        diff, snap = min(le_target, key=lambda x: (x[0] - target_days, x[0]))
        return snap, diff, ""

    # 2. 若尚无早于 targetDate 的快照，则在 [min_days, target_days) 容差内取最早一份（更接近目标跨度）
    within_min = [(diff, s) for diff, s in older if min_days <= diff < target_days]
    if within_min:
        diff, snap = max(within_min, key=lambda x: x[0])
        return snap, diff, ""

    max_avail = max(d for d, _ in older)
    min_avail = min(d for d, _ in older)
    if max_avail < min_days:
        return None, max_avail, f"需积累至少 {min_days} 天历史快照（当前最长 {max_avail} 天）"
    return None, min_avail, f"最近两次快照间隔 {min_avail} 天，待下次日更后解锁"


def build_window_trends(
    *,
    current_songs: list[dict[str, Any]],
    latest_snap: dict[str, Any],
    base_snap: dict[str, Any] | None,
    actual_days: int,
    target_days: int,
    unavailable_reason: str,
) -> dict[str, Any]:
    to_date = str(latest_snap["date"])
    if base_snap is None or actual_days <= 0:
        return {
            "available": False,
            "targetDays": target_days,
            "actualDays": actual_days,
            "fromDate": None,
            "toDate": to_date,
            "reason": unavailable_reason or "暂无可用区间快照",
            "eligibleCount": 0,
            "newSongCount": 0,
            "newSongIds": [],
            "bySong": {},
        }

    from_date = str(base_snap["date"])
    base_views: dict[str, int] = base_snap.get("views") or {}
    cur_views: dict[str, int] = latest_snap.get("views") or {}

    # 仅针对当前仍存在于主曲库 songs.json 中的曲目计算趋势
    active_ids = [str(s["id"]) for s in current_songs if isinstance(s, dict) and s.get("id")]
    active_set = set(active_ids)

    by_song: dict[str, dict[str, Any]] = {}
    new_songs_with_views: list[tuple[int, str]] = []

    for sid in active_ids:
        cur_v = int(cur_views.get(sid, 0))
        if sid not in base_views:
            if cur_v > 0:
                new_songs_with_views.append((cur_v, sid))
            continue

        prev_v = int(base_views.get(sid, 0))
        delta = cur_v - prev_v
        # 负增量或零增量不进入默认飙升榜
        if delta <= 0:
            continue

        # 增长率除零保护，并保留 2 位小数
        pct: float | None = round((delta / prev_v) * 100.0, 2) if prev_v > 0 else None
        daily_avg = round(delta / actual_days)
        by_song[sid] = {
            "delta": delta,
            "pct": pct,
            "prevViews": prev_v,
            "dailyAvg": daily_avg,
        }

    # 按当前播放量降序排列新入库曲目
    new_songs_with_views.sort(key=lambda x: (-x[0], x[1]))
    new_song_ids = [sid for _, sid in new_songs_with_views if sid in active_set]

    return {
        "available": True,
        "targetDays": target_days,
        "actualDays": actual_days,
        "fromDate": from_date,
        "toDate": to_date,
        "reason": "",
        "eligibleCount": len(by_song),
        "newSongCount": len(new_song_ids),
        "newSongIds": new_song_ids,
        "bySong": by_song,
    }


def compute_trends_payload(
    store: dict[str, Any],
    current_songs: list[dict[str, Any]],
) -> dict[str, Any]:
    snapshots = sorted(
        [s for s in (store.get("snapshots") or []) if isinstance(s, dict) and s.get("date")],
        key=lambda x: str(x["date"]),
    )
    if not snapshots:
        empty_windows = {
            key: {
                "available": False,
                "targetDays": spec[0],
                "actualDays": 0,
                "fromDate": None,
                "toDate": None,
                "reason": "尚未采集播放量快照",
                "eligibleCount": 0,
                "newSongCount": 0,
                "newSongIds": [],
                "bySong": {},
            }
            for key, spec in WINDOW_SPECS.items()
        }
        return {
            "schemaVersion": 1,
            "generatedAt": now_bj().isoformat(timespec="seconds"),
            "snapshotDates": [],
            "defaultWindow": "7d",
            "minPctPrevViews": MIN_PCT_PREV_VIEWS,
            "minPctDelta": MIN_PCT_DELTA,
            "windows": empty_windows,
        }

    latest_snap = snapshots[-1]
    latest_date = parse_iso_date(str(latest_snap["date"]))
    windows: dict[str, Any] = {}
    for key, (target_days, min_days, max_days) in WINDOW_SPECS.items():
        base_snap, actual_days, reason = select_baseline_snapshot(
            snapshots, latest_date, target_days, min_days, max_days
        )
        windows[key] = build_window_trends(
            current_songs=current_songs,
            latest_snap=latest_snap,
            base_snap=base_snap,
            actual_days=actual_days,
            target_days=target_days,
            unavailable_reason=reason,
        )

    default_window = "7d"
    if not windows["7d"]["available"]:
        for fallback in ("1d", "30d"):
            if windows[fallback]["available"]:
                default_window = fallback
                break

    return {
        "schemaVersion": 1,
        "generatedAt": now_bj().isoformat(timespec="seconds"),
        "snapshotDates": [str(s["date"]) for s in snapshots],
        "defaultWindow": default_window,
        "minPctPrevViews": MIN_PCT_PREV_VIEWS,
        "minPctDelta": MIN_PCT_DELTA,
        "windows": windows,
    }


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    content = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)


def bootstrap_from_git(
    store: dict[str, Any],
    commits: list[tuple[str, str]],
    root: Path = ROOT_DIR,
) -> dict[str, Any]:
    existing_dates = {str(s.get("date") or "") for s in (store.get("snapshots") or [])}
    for rev, date_str in commits:
        if date_str in existing_dates:
            print(f"[bootstrap] 快照 {date_str} ({rev}) 已存在，跳过。")
            continue
        try:
            raw = subprocess.check_output(
                ["git", "show", f"{rev}:data/songs.json"],
                cwd=root,
                encoding="utf-8",
                stderr=subprocess.PIPE,
            )
        except Exception as exc:
            print(f"[WARNING] 无法从 Git 历史 {rev} 读取 data/songs.json：{exc}", file=sys.stderr)
            continue
        payload = json.loads(raw)
        views_map, total_songs, valid_count = extract_views_map(payload)
        if total_songs <= 0 or valid_count / total_songs < MIN_VALID_VIEWS_RATIO:
            print(f"[WARNING] Git 历史 {rev} 数据不完整，已跳过。", file=sys.stderr)
            continue
        captured_at = str(payload.get("updatedAt") or f"{date_str}T00:00:00+08:00")
        store = upsert_snapshot(
            store,
            date_str=date_str,
            captured_at=captured_at,
            source_commit=rev,
            views_map=views_map,
        )
        print(f"[bootstrap] 已回填历史快照 {date_str} (commit={rev}, {len(views_map)} 首)")
    return store


def record_current_snapshot(
    store: dict[str, Any],
    songs_payload: dict[str, Any],
    *,
    date_str: str | None = None,
    source_commit: str | None = None,
    root: Path = ROOT_DIR,
) -> tuple[dict[str, Any], bool, str]:
    target_date = date_str or now_bj().date().isoformat()
    views_map, total_songs, valid_count = extract_views_map(songs_payload)
    ok, reason = validate_snapshot_candidate(
        views_map,
        total_songs,
        valid_count,
        store.get("snapshots") or [],
        target_date,
    )
    if not ok:
        return store, False, reason

    commit_sha = source_commit if source_commit is not None else get_head_short_sha(root)
    updated_store = upsert_snapshot(
        store,
        date_str=target_date,
        captured_at=now_bj().isoformat(timespec="seconds"),
        source_commit=commit_sha,
        views_map=views_map,
    )
    return updated_store, True, ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="构建播放量历史快照与近期热度趋势索引")
    parser.add_argument("--songs", type=Path, default=DEFAULT_SONGS_PATH, help="主曲库 songs.json 路径")
    parser.add_argument("--snapshots", type=Path, default=DEFAULT_SNAPSHOTS_PATH, help="历史快照文件路径")
    parser.add_argument("--output", type=Path, default=DEFAULT_TRENDS_PATH, help="前端热度索引输出路径")
    parser.add_argument("--bootstrap-git", action="store_true", help="从 Git 历史回填初始基线快照")
    parser.add_argument("--record-snapshot", action="store_true", help="将当前 songs.json 记录为今日快照")
    parser.add_argument("--date", type=str, default=None, help="指定快照日期 YYYY-MM-DD（默认当前北京时间日期）")
    args = parser.parse_args(argv)

    if not args.songs.exists():
        print(f"[WARNING] 未找到曲库文件：{args.songs}，保留现有趋势产物。", file=sys.stderr)
        return 1

    songs_payload = json.loads(args.songs.read_text(encoding="utf-8"))
    current_songs = songs_payload.get("songs") or []
    store = load_snapshots_store(args.snapshots)
    mutated = False

    if args.bootstrap_git:
        store = bootstrap_from_git(store, DEFAULT_BOOTSTRAP_COMMITS, root=ROOT_DIR)
        mutated = True

    if args.record_snapshot or (args.bootstrap_git and not args.record_snapshot):
        new_store, ok, reason = record_current_snapshot(
            store, songs_payload, date_str=args.date, root=ROOT_DIR
        )
        if not ok:
            print(f"[WARNING] 脏数据熔断生效，拒绝覆写今日快照：{reason}", file=sys.stderr)
            return 1
        store = new_store
        mutated = True
        latest = store["snapshots"][-1]
        print(
            f"[snapshot] 已记录快照 {latest['date']}（{latest['songCount']} 首，总播放 {latest['totalViews']:,}）"
        )

    if mutated:
        write_json_atomic(args.snapshots, store)

    trends_payload = compute_trends_payload(store, current_songs)
    write_json_atomic(args.output, trends_payload)

    size_kb = args.output.stat().st_size / 1024.0
    print(f"[trends] 已生成 {args.output.name}（{size_kb:.1f} KB），快照日期：{trends_payload['snapshotDates']}")
    for key, win in trends_payload["windows"].items():
        if win["available"]:
            print(
                f"  - {key}: {win['fromDate']} -> {win['toDate']} ({win['actualDays']}天) | "
                f"上涨 {win['eligibleCount']} 首 | 新曲 {win['newSongCount']} 首"
            )
        else:
            print(f"  - {key}: 暂不可用（{win['reason']}）")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
