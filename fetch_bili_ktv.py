#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动从指定 B 站 UP 主空间抓取 Hololive 相关 KTV 字幕视频，并生成 assets/ktv_videos.js
特性：
  - 直接通过当前 Python 的 yt_dlp 模块运行，无需配置系统 PATH
  - 自动检测同目录下的 www.bilibili.com_cookies.txt / bilibili.com_cookies.txt / cookies.txt
  - 增量合并保护：如果某个 UID 本次抓失败或超时，会自动保留上次已抓取成功的视频，不会清空
  - 单 UID 抓取超时保护（默认 60 秒），防止在 GitHub Actions 里无限挂起
  - 抓取不同 UID 之间自动间隔 2 秒，降低触发 B 站风控的概率

用法：
  1. 导入这 4 个 UP 主的全部视频（推荐）：
     python fetch_bili_ktv.py --all
  2. 仅导入包含 Hololive/KTV 关键词的视频：
     python fetch_bili_ktv.py
"""

import argparse
import datetime
import json
import re
import subprocess
import sys
import time
from pathlib import Path


TARGET_UPLOADERS = [
    {"uid": "399214913", "isOwner": True},
    {"uid": "353057263", "isOwner": False},
    {"uid": "241845365", "isOwner": False},
    {"uid": "623035", "isOwner": False},
]

COOKIE_CANDIDATES = [
    "www.bilibili.com_cookies.txt",
    "bilibili.com_cookies.txt",
    "cookies.txt",
]

KTV_KEYWORDS = [
    "ktv", "卡拉ok", "karaoke", "字幕", "歌词", "中日", "罗马音", "假名",
    "平假名", "注音", "跟唱", "练歌", "纯享", "特效字幕", "动态歌词",
]

HOLO_KEYWORDS = [
    "hololive", "ホロライブ", "holox", "regloss", "flow glow", "gamers", "umisea", "startend", "micomet", "soraz",
    "星街", "すいせい", "suisei", "时乃空", "ときのそら", "萝卜子", "ロボ子", "樱巫女", "さくらみこ", "miko", "azki",
    "夜空梅露", "夜空メル", "白上吹雪", "白上フブキ", "夏色祭", "夏色まつり", "赤井心", "赤井はあと", "亚绮", "アキロゼ",
    "凑阿库娅", "湊あくあ", "阿夸", "紫咲诗音", "紫咲シオン", "百鬼绫目", "百鬼あやめ", "大空昴", "大空スバル", "愈月巧可", "癒月ちょこ",
    "大神澪", "大神ミオ", "猫又小粥", "猫又おかゆ", "戌神沁音", "戌神ころね",
    "宝钟玛琳", "宝鐘マリン", "船长", "兔田佩克拉", "兎田ぺこら", "不知火芙蕾雅", "不知火フレア", "白银诺艾尔", "白銀ノエル", "润羽露西娅", "潤羽るしあ", "粽子",
    "天音彼方", "天音かなた", "常暗永远", "常闇トワ", "towa", "角卷绵芽", "角巻わため", "桐生可可", "桐生ココ", "姬森璐娜", "姫森ルーナ",
    "雪花菈米", "雪花ラミィ", "桃铃音音", "桃鈴ねね", "狮白牡丹", "獅白ぼたん", "尾丸波尔卡", "尾丸ポルカ", "魔乃阿萝耶", "魔乃アロエ",
    "拉普拉斯", "ラプラス", "鹰岭琉依", "鷹嶺ルイ", "博衣小夜璃", "博衣こより", "沙花叉", "虎鲸", "クロヱ", "chloe", "风真伊吕波", "風真いろは",
    "音乃濑奏", "音乃瀬奏", "火威青", "一条莉莉华", "一条莉々華", "儒乌风亭螺钿", "儒烏風亭らでん", "轰一", "轟はじめ",
    "响咲莉欧娜", "響咲リオナ", "虎金妃笑虎", "水宫枢", "水宮枢", "轮堂千速", "輪堂千速", "绮绮罗罗薇薇", "綺々羅々ヴィヴィ",
    "森美声", "calliope", "古拉", "gura", "琪亚拉", "kiara", "ina", "阿米莉亚", "irys", "kronii", "baelz", "mumei", "fauna", "sana",
    "nerissa", "fuwamoco", "bijou", "shiori", "elizabeth", "gigi", "cecilia", "raora",
    "kobo", "moona", "risu", "iofi", "ollie", "anya", "reine", "zeta", "kaela",
]


def is_holo_ktv(title: str, desc: str) -> bool:
    text = f"{title} {desc}".lower()
    has_holo = any(k in text for k in HOLO_KEYWORDS)
    has_ktv = any(k in text for k in KTV_KEYWORDS)
    return has_holo and (has_ktv or "cover" in text or "翻唱" in text or "原创" in text or "歌ってみた" in text)


def format_date(raw_date: str | None, timestamp: int | None) -> str:
    if raw_date and len(str(raw_date)) == 8 and str(raw_date).isdigit():
        s = str(raw_date)
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    if timestamp:
        try:
            return datetime.datetime.fromtimestamp(int(timestamp)).strftime("%Y-%m-%d")
        except Exception:
            pass
    return ""


def load_existing_ktv_data(out_path: Path) -> tuple[dict[str, str], dict[str, list[dict]]]:
    """读取已有的 ktv_videos.js，用于增量保留上次抓取成功的 UID 数据"""
    if not out_path.exists():
        return {}, {}
    raw = out_path.read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"window\.__HOLO_KTV_DATA__\s*=\s*(\{.*\})\s*;?\s*$", raw, re.S)
    if not m:
        return {}, {}
    try:
        obj = json.loads(m.group(1))
    except Exception:
        return {}, {}

    old_names = {str(u.get("uid")): u.get("name", "") for u in obj.get("uploaders", []) if u.get("uid")}
    old_by_uid: dict[str, list[dict]] = {}
    for v in obj.get("videos", []):
        uid = str(v.get("uid") or "")
        if uid:
            old_by_uid.setdefault(uid, []).append(v)
    return old_names, old_by_uid


def fetch_uid_videos(
    uid: str,
    cookies_file: str | None = None,
    browser: str | None = None,
    limit: int = 200,
    timeout: int = 60,
) -> tuple[bool, str, list[dict]]:
    url = f"https://space.bilibili.com/{uid}/video"
    cmd = [
        sys.executable,
        "-m",
        "yt_dlp",
        "--flat-playlist",
        "--dump-json",
        "--no-warnings",
        "--playlist-end",
        str(limit),
    ]
    if cookies_file:
        cmd.extend(["--cookies", cookies_file])
    elif browser:
        cmd.extend(["--cookies-from-browser", browser])
    cmd.append(url)

    print(f"正在抓取 UID {uid} 的公开视频列表...", flush=True)
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        print(f"  [警告] UID {uid} 抓取超时（{timeout}s），已跳过", flush=True)
        return False, f"UID {uid}", []

    if proc.returncode != 0 and not proc.stdout.strip():
        print(f"  [警告] UID {uid} 抓取失败：{proc.stderr.strip()[:240]}", flush=True)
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

        items.append({
            "bvid": bvid or vid,
            "uid": uid,
            "uploader": uploader_name,
            "title": obj.get("title") or "",
            "desc": obj.get("description") or "",
            "cover": thumb,
            "url": f"https://www.bilibili.com/video/{bvid}/" if bvid else webpage_url,
            "views": int(obj.get("view_count") or 0),
            "duration": int(obj.get("duration") or 0),
            "publishDate": format_date(obj.get("upload_date"), obj.get("timestamp")),
        })

    print(f"  -> {uploader_name} 共获取 {len(items)} 条视频", flush=True)
    return True, uploader_name, items


def main():
    parser = argparse.ArgumentParser(description="抓取指定 B 站 UP 主的 Hololive KTV 字幕视频")
    parser.add_argument("--all", action="store_true", help="导入这 4 个 UID 的全部视频，不做 Hololive 关键词过滤")
    parser.add_argument("--cookies", default=None, help="指定 Cookie 文件路径（不填则自动检测同目录 Cookie 文件）")
    parser.add_argument("--cookies-from-browser", default=None, help="可选：从浏览器读取 B 站 Cookie（如 edge / chrome）")
    parser.add_argument("--limit", type=int, default=200, help="每个 UP 主最多抓取最近多少条视频（默认 200）")
    parser.add_argument("--timeout", type=int, default=60, help="每个 UP 主抓取超时秒数（默认 60）")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    out_path = base_dir / "assets" / "ktv_videos.js"
    old_names, old_by_uid = load_existing_ktv_data(out_path)

    cookies_file = args.cookies
    if not cookies_file and not args.cookies_from_browser:
        for cand in COOKIE_CANDIDATES:
            p = base_dir / cand
            if p.exists():
                cookies_file = str(p)
                print(f"已自动检测到本地 Cookie 文件：{p.name}", flush=True)
                break

    uploaders_out = []
    videos_out = []

    for idx, entry in enumerate(TARGET_UPLOADERS):
        if idx > 0:
            time.sleep(2)
        uid = entry["uid"]
        ok, up_name, items = fetch_uid_videos(
            uid,
            cookies_file=cookies_file,
            browser=args.cookies_from_browser,
            limit=args.limit,
            timeout=args.timeout,
        )
        if not ok and uid in old_by_uid:
            kept = old_by_uid[uid]
            up_name = old_names.get(uid) or f"UID {uid}"
            print(f"  -> 本次失败，已自动保留上次抓取的 {len(kept)} 条视频（{up_name}）", flush=True)
            videos_out.extend(kept)
        else:
            for v in items:
                if args.all or is_holo_ktv(v["title"], v["desc"]):
                    v.pop("desc", None)
                    videos_out.append(v)

        uploaders_out.append({
            "uid": uid,
            "name": up_name,
            "isOwner": entry["isOwner"],
            "spaceUrl": f"https://space.bilibili.com/{uid}",
        })

    videos_out.sort(key=lambda x: (x.get("publishDate") or "", x.get("views") or 0), reverse=True)

    payload = {
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "uploaders": uploaders_out,
        "videos": videos_out,
    }

    js_content = (
        "/* 自动生成：由 fetch_bili_ktv.py 抓取自 Bilibili */\n"
        "window.__HOLO_KTV_DATA__="
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    out_path.write_text(js_content, encoding="utf-8")
    print("=" * 60, flush=True)
    print(f"完成！共收录 {len(videos_out)} 个 Hololive KTV 字幕视频，已写入：{out_path}", flush=True)
    print("现在刷新 index.html 即可在「🎤 KTV 字幕」专区看到全部视频！", flush=True)


if __name__ == "__main__":
    main()
