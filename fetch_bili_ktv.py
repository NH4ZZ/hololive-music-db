#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动从指定 B 站 UP 主空间抓取 Hololive 相关 KTV 字幕视频，并生成 assets/ktv_videos.js
防删旧数据保护版：
  - 单 UID 60 秒超时保护，防止卡死
  - 空列表保护：返回 0 条视频时视作风控/拦截，自动保留旧数据
  - 去重合并：按 bvid 合并历史成功条目与新抓取条目
  - 全部失败保护：所有 UID 都未成功时直接中止写入，绝不覆盖原 ktv_videos.js
"""

import argparse
import datetime
import json
import re
import subprocess
import sys
import time
from pathlib import Path

from ktv_singers import classify as classify_ktv_singer

TARGET_UPLOADERS = [
    {"uid": "399214913", "isOwner": True},
    {"uid": "353057263", "isOwner": False},
    {"uid": "241845365", "isOwner": False},
    {"uid": "623035", "isOwner": False},
    {"uid": "510429025", "isOwner": False},
]

COOKIE_CANDIDATES = [
    "www.bilibili.com_cookies.txt",
    "bilibili.com_cookies.txt",
    "cookies.txt",
]


def format_date(raw_date, timestamp):
    if raw_date and len(str(raw_date)) == 8 and str(raw_date).isdigit():
        s = str(raw_date)
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    if timestamp:
        try:
            return datetime.datetime.fromtimestamp(int(timestamp)).strftime("%Y-%m-%d")
        except Exception:
            pass
    return ""


def load_existing_ktv_data(out_path: Path):
    if not out_path.exists():
        return "2026-12-18T00:00:00Z", {}, {}
    raw = out_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"window\.__HOLO_KTV_DATA__\s*=\s*(\{.*\})\s*;?\s*$", raw, re.S)
    if not m:
        return "2026-12-18T00:00:00Z", {}, {}
    try:
        obj = json.loads(m.group(1))
    except Exception:
        return "2026-12-18T00:00:00Z", {}, {}

    old_updated = obj.get("updatedAt") or "2026-12-18T00:00:00Z"
    old_names = {str(u.get("uid")): u.get("name", "") for u in obj.get("uploaders", []) if u.get("uid")}
    old_by_uid = {}
    for v in obj.get("videos", []):
        uid = str(v.get("uid") or "")
        if uid:
            old_by_uid.setdefault(uid, []).append(v)
    return old_updated, old_names, old_by_uid


def fetch_uid_videos(uid: str, cookies_file=None, browser=None, limit=200, timeout=60):
    url = f"https://space.bilibili.com/{uid}/video"
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--flat-playlist", "--dump-json", "--no-warnings",
        "--playlist-end", str(limit),
    ]
    if cookies_file:
        cmd.extend(["--cookies", cookies_file])
    elif browser:
        cmd.extend(["--cookies-from-browser", browser])
    cmd.append(url)

    print(f"正在抓取 UID {uid} 的公开视频列表...", flush=True)
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"  [警告] UID {uid} 抓取超时（{timeout}s），保留旧数据", flush=True)
        return False, f"UID {uid}", []

    if proc.returncode != 0 and not proc.stdout.strip():
        print(f"  [警告] UID {uid} 抓取失败：{proc.stderr.strip()[:200]}", flush=True)
        return False, f"UID {uid}", []

    uploader_name = f"UID {uid}"
    items = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        if obj.get("uploader"):
            uploader_name = obj["uploader"]
        elif obj.get("channel"):
            uploader_name = obj["channel"]

        vid = obj.get("id") or ""
        bvid = vid if str(vid).startswith("BV") else ""
        webpage_url = obj.get("url") or obj.get("webpage_url") or (f"https://www.bilibili.com/video/{bvid}/" if bvid else "")
        if not bvid and webpage_url:
            m = re.search(r"(BV[0-9A-Za-z]+)", webpage_url)
            if m:
                bvid = m.group(1)
        thumb = obj.get("thumbnail") or ""
        if not thumb and isinstance(obj.get("thumbnails"), list) and obj["thumbnails"]:
            thumb = obj["thumbnails"][-1].get("url", "")
        if thumb.startswith("//"):
            thumb = "https:" + thumb

        title = (obj.get("title") or "").strip()
        if not title:
            # Skip metadata-stripped stubs (e.g. Bilibili rate-limiting on CI IPs)
            continue

        singer_ids, group_ids = classify_ktv_singer(title, bvid or vid)
        items.append({
            "bvid": bvid or vid,
            "uid": uid,
            "uploader": uploader_name,
            "title": title,
            "cover": thumb,
            "url": f"https://www.bilibili.com/video/{bvid}/" if bvid else webpage_url,
            "views": int(obj.get("view_count") or 0),
            "duration": int(obj.get("duration") or 0),
            "publishDate": format_date(obj.get("upload_date"), obj.get("timestamp")),
            "singerIds": singer_ids,
            "groupIds": group_ids,
        })

    # 关键保护：空列表或全为空标题桩视为风控/拦截，不覆盖旧数据
    if not items:
        print(f"  [警告] UID {uid} 返回 0 条有效视频（疑似风控或元数据缺失），保留旧数据", flush=True)
        return False, uploader_name, []

    print(f"  -> {uploader_name} 共获取 {len(items)} 条视频", flush=True)
    return True, uploader_name, items


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--cookies", default=None)
    parser.add_argument("--cookies-from-browser", default=None)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--timeout", type=int, default=60)
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    out_path = base_dir / "assets" / "ktv_videos.js"
    old_updated, old_names, old_by_uid = load_existing_ktv_data(out_path)

    cookies_file = args.cookies
    if not cookies_file and not args.cookies_from_browser:
        for cand in COOKIE_CANDIDATES:
            p = base_dir / cand
            if p.exists():
                cookies_file = str(p)
                print(f"已自动检测到本地 Cookie 文件：{p.name}", flush=True)
                break

    uploaders_out = []
    merged_by_bvid = {}
    any_success = False

    for idx, entry in enumerate(TARGET_UPLOADERS):
        if idx > 0:
            time.sleep(2)
        uid = entry["uid"]
        ok, up_name, items = fetch_uid_videos(uid, cookies_file, args.cookies_from_browser, args.limit, args.timeout)
        old_list = old_by_uid.get(uid, [])
        if ok:
            any_success = True
            for v in old_list:
                key = v.get("bvid") or v.get("url") or f"{uid}_{v.get('title','')}"
                merged_by_bvid[key] = v
            for v in items:
                key = v.get("bvid") or v.get("url") or f"{uid}_{v.get('title','')}"
                prev = merged_by_bvid.get(key)
                if prev:
                    # Keep richer metadata when new flat-playlist response omits fields
                    if not v.get("title") and prev.get("title"):
                        continue
                    merged = dict(prev)
                    for field, val in v.items():
                        if val in ("", None, 0, []):
                            continue
                        if field == "uploader" and str(val).startswith("UID ") and prev.get("uploader") and not str(prev.get("uploader")).startswith("UID "):
                            continue
                        merged[field] = val
                    merged_by_bvid[key] = merged
                else:
                    merged_by_bvid[key] = v
            if str(up_name).startswith("UID ") and old_names.get(uid) and not str(old_names.get(uid)).startswith("UID "):
                up_name = old_names[uid]
        else:
            up_name = old_names.get(uid) or f"UID {uid}"
            for v in old_list:
                key = v.get("bvid") or v.get("url") or f"{uid}_{v.get('title','')}"
                merged_by_bvid[key] = v

        uploaders_out.append({
            "uid": uid,
            "name": up_name,
            "isOwner": entry["isOwner"],
            "spaceUrl": f"https://space.bilibili.com/{uid}",
        })

    if not any_success:
        print("所有 UID 均未成功抓取，已中止写入，原 ktv_videos.js 保持不变。", flush=True)
        return

    videos_out = sorted(
        merged_by_bvid.values(),
        key=lambda x: (x.get("publishDate") or "", x.get("views") or 0),
        reverse=True,
    )
    payload = {
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "uploaders": uploaders_out,
        "videos": videos_out,
    }
    js_content = "/* 自动生成：由 fetch_bili_ktv.py 抓取自 Bilibili */\nwindow.__HOLO_KTV_DATA__=" + json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + ";\n"
    out_path.write_text(js_content, encoding="utf-8")
    print(f"完成！合并后共 {len(videos_out)} 条视频（原时间戳 {old_updated} 已更新）。", flush=True)

    # Rebuild Hololive <-> KTV coverage map automatically after syncing KTV videos
    try:
        scripts_dir = str(base_dir / "scripts")
        if scripts_dir not in sys.path:
            sys.path.insert(0, scripts_dir)
        import build_ktv_coverage
        cov_payload, _ = build_ktv_coverage.build_coverage(base_dir)
        cov_out = base_dir / "assets" / "ktv_coverage.js"
        build_ktv_coverage.write_js(cov_payload, cov_out)
        print(f"已同步更新 KTV 覆盖映射：{cov_out.name}", flush=True)
    except Exception as exc:
        print(f"  [警告] 更新 ktv_coverage.js 失败：{exc}", flush=True)


if __name__ == "__main__":
    main()
