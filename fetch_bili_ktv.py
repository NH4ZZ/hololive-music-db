#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动从指定 B 站 UP 主空间抓取 Hololive 相关 KTV 字幕视频，并生成 assets/ktv_videos.js
特性：
  - 直接通过当前 Python 的 yt_dlp 模块运行，无需配置系统 PATH
  - 自动检测同目录下的 www.bilibili.com_cookies.txt / bilibili.com_cookies.txt / cookies.txt
  - 增量合并保护：如果某个 UID 本次抓失败，会自动保留上次已抓取成功的视频，不会清空
  - 抓取不同 UID 之间自动间隔 2 秒，降低触发 B 站风控的概率

用法：
  1. 导入这些已收录 UP 主的全部视频（推荐）：
     python fetch_bili_ktv.py --all
  2. 仅导入包含 Hololive/KTV 关键词的视频：
     python fetch_bili_ktv.py
"""

import argparse
import datetime
import http.cookiejar
import json
import re
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from ktv_singers import classify as classify_ktv_singer, song_dedupe_key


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
    "cookies.txt.txt",
]

USER_AGENT = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
BILI_VIEW_API = "https://api.bilibili.com/x/web-interface/view"

KTV_KEYWORDS = [
    "ktv", "纯k", "卡拉ok", "karaoke", "カラオケ", "ニコカラ", "字幕", "歌词", "歌詞", "逐字", "双语",
    "中日", "罗马音", "假名", "平假名", "注音", "跟唱", "练歌", "纯享",
    "特效字幕", "动态歌词",
]

# 仅收录 Hololive 旗下（含已毕业）成员、组合或官方企划的 KTV 作品。
# 拉丁字母关键词在 is_holo_ktv 中按整词匹配，避免 "miko"/"ina" 误伤其他歌手；
# 短名、常见词不单独作为关键词，优先使用完整艺名。
HOLO_KEYWORDS = [
    # 官方企划、组合与联动小分队
    "hololive", "holoen", "ホロライブ", "holox", "regloss", "flow glow", "umisea", "startend", "micomet", "soraz", "hologss",
    "ホロライブゲーマーズ", "不知火建設", "しらけん", "ねぽらぼ", "nepolabo", "あやふぶみ", "いろはにほへっと",
    "かなた建", "かなけん", "彼方建",
    # 2026 年出道的 アソビ★まわり隊！
    "まわり隊", "百灯キョーコ", "熱千めら", "鈴鳴つづり", "宙科そぴあ", "あくあマリン",
    # 0～6 期生 / Gamers / 已毕业成员
    "星街", "すいせい", "suisei", "ときのそら", "時乃空", "时乃空", "tokino sora", "ロボ子", "roboco",
    "さくらみこ", "樱巫女", "櫻巫女", "sakura miko", "azki", "夜空メル", "夜空梅露", "白上フブキ", "白上吹雪",
    "shirakami fubuki", "夏色祭", "夏色まつり", "natsuiro matsuri", "赤井心", "赤井はあと", "haachama",
    "亚绮", "アキロゼ", "aki rosenthal", "凑阿库娅", "湊あくあ", "凑あくあ", "阿夸", "minato aqua", "紫咲诗音", "紫咲シオン",
    "紫咲詩音", "murasaki shion", "百鬼绫目", "百鬼綾目", "百鬼あやめ", "nakiri ayame", "大空昴", "大空スバル",
    "oozora subaru", "愈月巧可", "癒月ちょこ", "yuzuki choco", "大神澪", "大神ミオ", "ookami mio",
    "猫又小粥", "猫又おかゆ", "nekomata okayu", "戌神沁音", "戌神ころね", "inugami korone", "宝钟玛琳", "宝鐘マリン",
    "houshou marine", "兔田佩克拉", "兎田ぺこら", "usada pekora", "不知火芙蕾雅", "不知火フレア", "shiranui flare",
    "白银诺艾尔", "白銀ノエル", "shirogane noel", "润羽露西娅", "潤羽るしあ", "uruha rushia", "天音彼方", "天音かなた",
    "amane kanata", "kanata", "常暗永远", "常闇トワ", "towa", "角卷绵芽", "角巻わため", "tsunomaki watame",
    "桐生可可", "桐生ココ", "kiryu coco", "姬森璐娜", "姫森ルーナ", "himemori luna", "雪花菈米", "雪花ラミィ",
    "yukihana lamy", "桃铃音音", "桃鈴ねね", "momosuzu nene", "狮白牡丹", "獅白ぼたん", "shishiro botan",
    "尾丸波尔卡", "尾丸ポルカ", "omaru polka", "魔乃阿萝耶", "魔乃アロエ", "mano aloe", "拉普拉斯", "ラプラス", "laplus",
    "鹰岭琉依", "鷹嶺ルイ", "takane lui", "博衣小夜璃", "博衣こより", "hakui koyori", "沙花叉", "虎鲸", "クロヱ",
    "chloe", "风真伊吕波", "風真いろは", "kazama iroha",
    # ReGLOSS / FLOW GLOW
    "音乃濑奏", "音乃瀬奏", "火威青", "一条莉莉华", "一条莉々華", "儒乌风亭螺钿", "儒烏風亭らでん", "轰一",
    "轟はじめ", "响咲莉欧娜", "響咲リオナ", "虎金妃笑虎", "koganei niko", "koganei", "水宫枢", "水宮枢", "轮堂千速", "輪堂千速",
    "绮绮罗罗薇薇", "綺々羅々ヴィヴィ",
    # hololive English -Myth- / -Council- / -Promise- / -Advent- / -Justice-
    "森美声", "mori calliope", "takanashi kiara", "kiara", "古拉", "gawr gura", "gura", "ninomae ina'nis",
    "ina'nis", "inanis", "一伊那尔栖", "一伊那尓栖", "watson amelia", "amelia watson", "阿米莉亚", "irys",
    "ouro kronii", "kronii", "hakos baelz", "baelz", "nanashi mumei", "mumei", "ceres fauna", "fauna",
    "tsukumo sana", "nerissa ravencroft", "nerissa", "fuwawa", "mococo", "fuwamoco", "koseki bijou", "bijou",
    "shiori novella", "elizabeth rose bloodflame", "bloodflame", "gigi murin", "gigi", "cecilia immergreen",
    "immergreen", "raora panthera", "raora",
    # hololive Indonesia
    "kobo kanaeru", "kobo", "moona hoshinova", "moona", "ayunda risu", "risu", "airani iofifteen", "iofi",
    "kureiji ollie", "ollie", "anya melfissa", "melfissa", "pavolia reine", "vestia zeta", "kaela kovalskia",
]


def _holo_keyword_pattern(keyword: str) -> re.Pattern:
    """拉丁字母艺名按整词匹配；日文/中文艺名按原样匹配。"""
    escaped = re.escape(keyword).replace(r"\ ", r"\s+").replace("'", "['’]")
    if re.search(r"[a-z]", keyword):
        escaped = r"(?<![a-z0-9])" + escaped + r"(?![a-z0-9])"
    return re.compile(escaped, re.IGNORECASE)


_HOLO_PATTERNS = [_holo_keyword_pattern(k) for k in HOLO_KEYWORDS]


def is_holo_ktv(title: str, desc: str = "", is_owner: bool = False, bvid: str = "") -> bool:
    """判断是否为 Hololive 成员的 KTV 作品。

    普通投稿只看标题里的演出者/企划名，避免简介中的无关字样导致误收；
    主理人自己的投稿允许结合简介识别（如 Baku..Baku..BAKU 循环视频）。
    """
    text = f"{title} {desc}".lower() if is_owner else title.lower()
    # 优先使用与界面共用的精确名单：标题里明确出现成员、组合或企划名。
    # 旧关键词仅作为补充，覆盖没有标准艺名写法的标题。
    tagged_singers, tagged_groups = classify_ktv_singer(title, bvid)
    has_holo = bool(tagged_singers or tagged_groups) or any(p.search(text) for p in _HOLO_PATTERNS)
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


def has_any_cookie(path: Path) -> bool:
    """跳过只有表头的空 Cookie 文件，避免带着空 Cookie 请求导致元数据为空。"""
    try:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            line = line.strip()
            if line and (not line.startswith("#") or line.startswith("#HttpOnly_")):
                return True
    except OSError:
        pass
    return False


def make_bili_opener(cookies_file: str | None = None):
    handlers = []
    if cookies_file and Path(cookies_file).exists():
        jar = http.cookiejar.MozillaCookieJar()
        try:
            jar.load(cookies_file, ignore_discard=True, ignore_expires=True)
            handlers.append(urllib.request.HTTPCookieProcessor(jar))
        except Exception as exc:
            print(f"  [警告] Cookie 文件读取失败，将使用匿名请求：{exc}")
    opener = urllib.request.build_opener(*handlers)
    opener.addheaders = [
        ("User-Agent", USER_AGENT),
        ("Referer", "https://www.bilibili.com/"),
    ]
    return opener


def fetch_view_metadata(opener, bvid: str, retries: int = 3) -> dict | None:
    """yt-dlp 的 --flat-playlist 对 B 站可能只返回 bvid，这里用公开详情接口补齐。"""
    if not str(bvid).startswith("BV"):
        return None
    url = BILI_VIEW_API + "?" + urllib.parse.urlencode({"bvid": bvid})
    for attempt in range(retries):
        try:
            with opener.open(url, timeout=20) as resp:
                payload = json.loads(resp.read().decode("utf-8", "replace"))
            if payload.get("code") == 0 and isinstance(payload.get("data"), dict):
                d = payload["data"]
                cover = d.get("pic") or ""
                if cover.startswith("//"):
                    cover = "https:" + cover
                elif cover.startswith("http://"):
                    cover = "https://" + cover[len("http://"):]
                pubdate = int(d.get("pubdate") or 0)
                publish_date = ""
                if pubdate:
                    tz = datetime.timezone(datetime.timedelta(hours=8))
                    publish_date = datetime.datetime.fromtimestamp(pubdate, tz).strftime("%Y-%m-%d")
                return {
                    "title": d.get("title") or "",
                    "desc": d.get("desc") or "",
                    "cover": cover,
                    "views": int((d.get("stat") or {}).get("view") or 0),
                    "duration": int(d.get("duration") or 0),
                    "publishDate": publish_date,
                }
            print(f"    [警告] 获取 {bvid} 元数据失败：code={payload.get('code')} {payload.get('message')}")
        except Exception as exc:
            print(f"    [警告] 获取 {bvid} 元数据失败：{type(exc).__name__}: {exc}")
        time.sleep(1 + attempt)
    return None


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

    print(f"正在抓取 UID {uid} 的公开视频列表...")
    proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0 and not proc.stdout.strip():
        print(f"  [警告] UID {uid} 抓取失败：{proc.stderr.strip()[:240]}")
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

    print(f"  -> {uploader_name} 共获取 {len(items)} 条视频")
    return True, uploader_name, items


def main():
    parser = argparse.ArgumentParser(description="抓取指定 B 站 UP 主的 Hololive KTV 字幕视频")
    parser.add_argument("--all", action="store_true", help="导入这些已收录 UP 主的全部视频，不做 Hololive 关键词过滤")
    parser.add_argument("--cookies", default=None, help="指定 Cookie 文件路径（不填则自动检测同目录 Cookie 文件）")
    parser.add_argument("--cookies-from-browser", default=None, help="可选：从浏览器读取 B 站 Cookie（如 edge / chrome）")
    parser.add_argument("--limit", type=int, default=1000, help="每个 UP 主最多抓取最近多少条视频（默认 1000，需覆盖 UID 241845365 的全部 394 条投稿）")
    args = parser.parse_args()

    base_dir = Path(__file__).resolve().parent
    out_path = base_dir / "assets" / "ktv_videos.js"
    old_names, old_by_uid = load_existing_ktv_data(out_path)

    cookies_file = args.cookies
    if not cookies_file and not args.cookies_from_browser:
        for cand in COOKIE_CANDIDATES:
            p = base_dir / cand
            if p.exists() and has_any_cookie(p):
                cookies_file = str(p)
                print(f"已自动检测到本地 Cookie 文件：{p.name}")
                break

    bili_opener = make_bili_opener(cookies_file)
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
        )
        if ok:
            # yt-dlp 的 --flat-playlist 对 B 站只返回 bvid，逐条用公开详情接口补齐封面/标题等元数据
            for v in items:
                # 主理人频道需要简介辅助判断，所以每期都取详情；其他频道只在元数据缺失时补全。
                if entry["isOwner"] or not v.get("title") or not v.get("cover") or not v.get("duration") or not v.get("publishDate"):
                    meta = fetch_view_metadata(bili_opener, v.get("bvid", ""))
                    if meta:
                        v.update(meta)
                    time.sleep(0.3)
        if (not ok or not items) and uid in old_by_uid:
            kept = old_by_uid[uid]
            up_name = old_names.get(uid) or f"UID {uid}"
            print(f"  -> 本次失败，已自动保留上次抓取的 {len(kept)} 条视频（{up_name}）")
            videos_out.extend(kept)
        else:
            old_by_bvid = {str(ov.get("bvid")): ov for ov in old_by_uid.get(uid, [])}
            for v in items:
                if args.all or is_holo_ktv(v["title"], v["desc"], is_owner=entry["isOwner"], bvid=v.get("bvid", "")):
                    old = old_by_bvid.get(str(v.get("bvid")))
                    if old:
                        for key in ("title", "cover", "views", "duration", "publishDate", "desc"):
                            if not v.get(key) and old.get(key):
                                v[key] = old[key]
                    if not v.get("title") or not v.get("cover"):
                        print(f"  [跳过] {v.get('bvid')} 仍缺少标题或封面，本次不写入空卡片")
                        continue
                    videos_out.append(v)

        uploaders_out.append({
            "uid": uid,
            "name": up_name,
            "isOwner": entry["isOwner"],
            "spaceUrl": f"https://space.bilibili.com/{uid}",
        })

    # 同一视频可能被不同 UP 主重复投稿；全库按 BV 号去重，保留先收录的那一条。
    deduped = []
    seen_bvids = set()
    for v in videos_out:
        bvid = str(v.get("bvid") or "")
        if bvid and bvid in seen_bvids:
            print(f"  [去重] {bvid} 已在其他收录 UP 主名下，跳过重复条目")
            continue
        if bvid:
            seen_bvids.add(bvid)
        deduped.append(v)
    videos_out = deduped

    # 每次生成都用同一份名单重新标注，供界面的“按演唱者 / 按组合”筛选使用。
    # 保留 title / desc 原文，既供搜索，也让下一轮更新可以重新识别演出者。
    for v in videos_out:
        v["singerIds"], v["groupIds"] = classify_ktv_singer(v.get("title") or "", str(v.get("bvid") or ""))

    # 不同 UP 主可能发布同一首歌、同一组演唱者的不同字幕版（BV 号不同）。
    # 归为同一作品，只保留时长更长的一版；时长相同再看播放量、发布日期。
    versions = {}
    for v in videos_out:
        key = song_dedupe_key(v.get("title") or "", v.get("singerIds") or [])
        rank = (
            int(v.get("duration") or 0),
            int(v.get("views") or 0),
            v.get("publishDate") or "",
            v.get("bvid") or "",
        )
        current = versions.get(key)
        if current is None:
            versions[key] = v
            continue
        old_rank = (
            int(current.get("duration") or 0),
            int(current.get("views") or 0),
            current.get("publishDate") or "",
            current.get("bvid") or "",
        )
        keep, drop = (v, current) if rank > old_rank else (current, v)
        versions[key] = keep
        print(
            f"  [曲目去重] {drop.get('bvid')} 与 {keep.get('bvid')} 是同一首歌，"
            f"保留时长更长的 {keep.get('bvid')}（{keep.get('duration')}秒 vs {drop.get('duration')}秒）"
        )
    videos_out = list(versions.values())

    videos_out.sort(key=lambda x: (x.get("publishDate") or "", x.get("views") or 0), reverse=True)

    old_with_meta = sum(1 for vs in old_by_uid.values() for v in vs if v.get("title") and v.get("cover"))
    new_with_meta = sum(1 for v in videos_out if v.get("title") and v.get("cover"))
    if old_with_meta and new_with_meta == 0:
        print("=" * 60)
        print("[中止] 本次没有抓到任何带标题和封面的视频，保留原有 ktv_videos.js 不变。")
        sys.exit(1)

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
    print("=" * 60)
    print(f"完成！共收录 {len(videos_out)} 个 Hololive KTV 字幕视频，已写入：{out_path}")
    print("现在刷新 index.html 即可在「🎤 KTV 字幕」专区看到全部视频！")


if __name__ == "__main__":
    main()
