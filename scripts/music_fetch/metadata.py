"""并发获取视频详情，主线程按原有间隔保存进度。"""
from __future__ import annotations

import concurrent.futures
import re
import time
from collections.abc import Iterator
from typing import Any

from . import client
from .cache import Entries, VideoCache


def fetch_details(
    video_ids: list[str], workers: int, hints: Entries
) -> Iterator[tuple[str, dict[str, Any]]]:
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as pool:
        pending = {
            pool.submit(client.fetch_youtube_video_meta, vid, int(hints.get(vid, {}).get("duration") or 0)): vid
            for vid in video_ids
        }
        for future in concurrent.futures.as_completed(pending):
            yield pending[future], future.result()


def refresh_wiki(video_ids: list[str], cache: VideoCache, workers: int) -> tuple[int, int]:
    now = int(time.time())
    to_fetch = [vid for vid in video_ids if cache.needs_refresh(vid, now)]
    print(
        f"[4/4] 开始抓取 YouTube 播放量：总计 {len(video_ids)}，命中缓存 {len(video_ids) - len(to_fetch)}，本次需拉取 {len(to_fetch)}（{workers} 并发）...",
        flush=True,
    )
    if to_fetch:
        return _update(to_fetch, cache, workers, {}, interval=150, label="进度")
    return 0, 0


def refresh_channel(video_ids: list[str], cache: VideoCache, workers: int, hints: Entries) -> tuple[int, int]:
    workers = min(workers, 6)
    print(f"      对剩余 {len(video_ids)} 首无列表播放量的歌单曲目温和拉取精准播放量（{workers} 并发，防 403）...", flush=True)
    return _update(video_ids, cache, workers, hints, interval=50, label="歌单补全进度")


def _update(
    video_ids: list[str], cache: VideoCache, workers: int, hints: Entries, *, interval: int, label: str
) -> tuple[int, int]:
    total = len(video_ids)
    successes = 0
    started = time.time()
    for done, (vid, meta) in enumerate(fetch_details(video_ids, workers, hints), 1):
        cache.store_metadata(vid, meta)
        if meta.get("ok"):
            successes += 1
        if done % interval == 0 or done == total:
            rate = done / max(time.time() - started, 0.1)
            print(f"      {label} {done}/{total} ({done*100/total:.1f}%) | 成功 {successes} | 速度 {rate:.1f}/s", flush=True)
            cache.save()
    return total, successes


def refine_approximate_views(video_ids: list[str], cache: VideoCache, workers: int) -> None:
    approx_vids: list[str] = []
    for vid in video_ids:
        yt = cache.entries.get(vid)
        if not yt or not yt.get("ok"):
            continue
        v_num = int(yt.get("views") or 0)
        pub = str(yt.get("publishDate") or "")
        is_approx_views = bool(yt.get("fromBrowse")) or (v_num >= 100_000 and v_num % 10_000 == 0)
        is_missing_date = not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pub)
        if is_approx_views or is_missing_date:
            approx_vids.append(vid)
    if not approx_vids:
        return

    workers = min(workers, 6)
    print(f"[3.8a] 正在精准刷新 {len(approx_vids)} 首粗略播放量/近似日期曲目（{workers} 并发，保留已有时长）...", flush=True)
    successes = 0
    started = time.time()
    total = len(approx_vids)
    for done, (vid, meta) in enumerate(fetch_details(approx_vids, workers, cache.entries), 1):
        if cache.refine(vid, meta):
            successes += 1
        if done % 100 == 0 or done == total:
            rate = done / max(time.time() - started, 0.1)
            print(f"      精准播放量进度 {done}/{total} ({done*100/total:.1f}%) | 成功 {successes} | 速度 {rate:.1f}/s", flush=True)
            cache.save()


def fill_missing_durations(video_ids: list[str], cache: VideoCache, workers: int) -> None:
    missing = [
        vid for vid in video_ids
        if cache.entries.get(vid, {}).get("ok") and int(cache.entries[vid].get("duration") or 0) <= 0
    ]
    if not missing:
        return

    workers = min(workers, 6)
    print(f"[3.8b] 正在为 {len(missing)} 首缺失时长曲目补全精确 duration（{workers} 并发）...", flush=True)
    successes = 0
    started = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=workers) as ex:
        pending = {ex.submit(client.fetch_video_duration_via_search, vid): vid for vid in missing}
        for done, fut in enumerate(concurrent.futures.as_completed(pending), 1):
            vid = pending[fut]
            duration, exact_views = fut.result()
            cache.fill_duration(vid, duration, exact_views)
            if duration > 0:
                successes += 1
            if done % 60 == 0 or done == len(pending):
                rate = done / max(time.time() - started, 0.1)
                print(
                    f"      时长补全进度 {done}/{len(pending)} ({done*100/len(pending):.1f}%) | 成功 {successes} | 速度 {rate:.1f}/s",
                    flush=True,
                )
                cache.save()
