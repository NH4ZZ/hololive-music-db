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
import gzip
import html
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# 可通过 --max-pages 覆盖（0 表示翻到底，安全上限 500 页）
CHANNEL_MAX_PAGES: int = 12
PLAYLIST_MAX_PAGES: int = 6

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT_DIR / "data"
CACHE_PATH = DATA_DIR / "yt_cache.json"
OUTPUT_PATH = DATA_DIR / "songs.json"

WIKI_API = "https://hololive.wiki/w/api.php"
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

# 常用中文名映射（用于中文检索与双语展示；未命中则自动显示英文/日文原名）
ZH_NAME_MAP: dict[str, str] = {
    "Tokino Sora": "时乃空",
    "Roboco": "萝卜子",
    "Robocosan": "萝卜子",
    "Sakura Miko": "樱巫女",
    "Hoshimachi Suisei": "星街彗星",
    "AZKi": "AZKi",
    "Yozora Mel": "夜空梅露",
    "Shirakami Fubuki": "白上吹雪",
    "Natsuiro Matsuri": "夏色祭",
    "Aki Rosenthal": "亚绮·罗森塔尔",
    "Akai Haato": "赤井心",
    "Hitomi Chris": "人见克里斯",
    "Minato Aqua": "凑阿库娅",
    "Murasaki Shion": "紫咲诗音",
    "Nakiri Ayame": "百鬼绫目",
    "Yuzuki Choco": "愈月巧可",
    "Oozora Subaru": "大空昴",
    "Ookami Mio": "大神澪",
    "Nekomata Okayu": "猫又小粥",
    "Inugami Korone": "戌神沁音",
    "Usada Pekora": "兔田佩克拉",
    "Uruha Rushia": "润羽露西娅",
    "Shiranui Flare": "不知火芙蕾雅",
    "Shirogane Noel": "白银诺艾尔",
    "Houshou Marine": "宝钟玛琳",
    "Amane Kanata": "天音彼方",
    "Kiryu Coco": "桐生可可",
    "Tsunomaki Watame": "角卷绵芽",
    "Tokoyami Towa": "常暗永远",
    "Himemori Luna": "姬森璐娜",
    "Yukihana Lamy": "雪花菈米",
    "Momosuzu Nene": "桃铃音音",
    "Shishiro Botan": "狮白牡丹",
    "Mano Aloe": "魔乃阿萝耶",
    "Omaru Polka": "尾丸波尔卡",
    "La+ Darknesss": "拉普拉斯·达克尼斯",
    "Takane Lui": "鹰岭琉依",
    "Hakui Koyori": "博衣小夜璃",
    "Sakamata Chloe": "沙花叉克洛伊",
    "Kazama Iroha": "风真伊吕波",
    "Hiodoshi Ao": "火威青",
    "Otonose Kanade": "音乃濑奏",
    "Ichijou Ririka": "一条莉莉华",
    "Juufuutei Raden": "儒乌风亭螺钿",
    "Todoroki Hajime": "轰一",
    "Isaki Riona": "响咲莉欧娜",
    "Koganei Niko": "虎金妃笑虎",
    "Mizumiya Su": "水宫枢",
    "Rindo Chihaya": "轮堂千速",
    "Kikirara Vivi": "绮绮罗罗薇薇",
    "Ayunda Risu": "阿芸达·莉丝",
    "Moona Hoshinova": "暮娜·星之瓦",
    "Airani Iofifteen": "艾拉妮·伊欧菲芙婷",
    "Kureiji Ollie": "克蕾西·奥莉",
    "Anya Melfissa": "阿妮娅·梅尔菲莎",
    "Pavolia Reine": "帕沃莉亚·蕾内",
    "Vestia Zeta": "维斯蒂亚·泽塔",
    "Kaela Kovalskia": "卡埃拉·科瓦尔斯基亚",
    "Kobo Kanaeru": "可波·卡娜埃露",
    "Mori Calliope": "森美声",
    "Takanashi Kiara": "小鸟游琪亚拉",
    "Ninomae Ina'nis": "一伊那尔栖",
    "Gawr Gura": "噶呜·古拉",
    "Watson Amelia": "华生·阿米莉亚",
    "IRyS": "IRyS",
    "Tsukumo Sana": "九十九佐命",
    "Ceres Fauna": "塞蕾丝·法乌娜",
    "Ouro Kronii": "奥罗·克洛尼",
    "Nanashi Mumei": "七诗无名",
    "Hakos Baelz": "哈科斯·贝尔兹",
    "Shiori Novella": "诗织·诺维拉",
    "Koseki Bijou": "古石碧珠",
    "Nerissa Ravencroft": "内丽莎·雷文克罗夫特",
    "Fuwawa Abyssgard": "芙瓦瓦·阿比斯加德",
    "Mococo Abyssgard": "莫可可·阿比斯加德",
    "FUWAMOCO": "FUWAMOCO",
    "Elizabeth Rose Bloodflame": "伊丽莎白·罗丝·布拉德弗雷姆",
    "Gigi Murin": "吉吉·穆林",
    "Cecilia Immergreen": "塞西莉亚·伊默格林",
    "Raora Panthera": "拉奥拉·潘瑟拉",
}

# 常见的成员别名（含全员日文名）-> 规范页面名（用于合作曲与日文标题精准归属）
MEMBER_ALIASES: dict[str, str] = {
    "Robocosan": "Roboco",
    "Roboco-san": "Roboco",
    "Haachama": "Akai Haato",
    "Laplus Darknesss": "La+ Darknesss",
    "La+ Darkness": "La+ Darknesss",
    "Fuwawa Abyssgard": "FUWAMOCO",
    "Mococo Abyssgard": "FUWAMOCO",
    "Fuwawa": "FUWAMOCO",
    "Mococo": "FUWAMOCO",
    "Ina": "Ninomae Ina'nis",
    "Calli": "Mori Calliope",
    "Suisei": "Hoshimachi Suisei",
    "Marine": "Houshou Marine",
    "Pekora": "Usada Pekora",
    "Miko": "Sakura Miko",
    "Fubuki": "Shirakami Fubuki",
    "Aqua": "Minato Aqua",
    "Towa": "Tokoyami Towa",
    "Watame": "Tsunomaki Watame",
    "Kanata": "Amane Kanata",
    "Sora": "Tokino Sora",
    "Chloe": "Sakamata Chloe",
    "Koyori": "Hakui Koyori",
    "Iroha": "Kazama Iroha",
    "Lui": "Takane Lui",
    "Subaru": "Oozora Subaru",
    "Okayu": "Nekomata Okayu",
    "Korone": "Inugami Korone",
    "Mio": "Ookami Mio",
    "Shion": "Murasaki Shion",
    "Ayame": "Nakiri Ayame",
    "Choco": "Yuzuki Choco",
    "Flare": "Shiranui Flare",
    "Noel": "Shirogane Noel",
    "Lamy": "Yukihana Lamy",
    "Nene": "Momosuzu Nene",
    "Botan": "Shishiro Botan",
    "Polka": "Omaru Polka",
    "Matsuri": "Natsuiro Matsuri",
    "Akirose": "Aki Rosenthal",
    "Mel": "Yozora Mel",
    "Luna": "Himemori Luna",
    "Coco": "Kiryu Coco",
    "Rushia": "Uruha Rushia",
    "Gura": "Gawr Gura",
    "Kiara": "Takanashi Kiara",
    "Ame": "Watson Amelia",
    "Amelia Watson": "Watson Amelia",
    "Baelz": "Hakos Baelz",
    "Bae": "Hakos Baelz",
    "Kronii": "Ouro Kronii",
    "Fauna": "Ceres Fauna",
    "Mumei": "Nanashi Mumei",
    "Sana": "Tsukumo Sana",
    "Moona": "Moona Hoshinova",
    "Risu": "Ayunda Risu",
    "Iofi": "Airani Iofifteen",
    "Ollie": "Kureiji Ollie",
    "Anya": "Anya Melfissa",
    "Reine": "Pavolia Reine",
    "Zeta": "Vestia Zeta",
    "Kaela": "Kaela Kovalskia",
    "Kobo": "Kobo Kanaeru",
    # 日文官方名（精准识别纯日文标题的合作作品）
    "ときのそら": "Tokino Sora",
    "ロボ子さん": "Roboco",
    "さくらみこ": "Sakura Miko",
    "星街すいせい": "Hoshimachi Suisei",
    "夜空メル": "Yozora Mel",
    "白上フブキ": "Shirakami Fubuki",
    "夏色まつり": "Natsuiro Matsuri",
    "アキ・ローゼンタール": "Aki Rosenthal",
    "赤井はあと": "Akai Haato",
    "はあちゃま": "Akai Haato",
    "湊あくあ": "Minato Aqua",
    "紫咲シオン": "Murasaki Shion",
    "百鬼あやめ": "Nakiri Ayame",
    "癒月ちょこ": "Yuzuki Choco",
    "大空スバル": "Oozora Subaru",
    "大神ミオ": "Ookami Mio",
    "猫又おかゆ": "Nekomata Okayu",
    "戌神ころね": "Inugami Korone",
    "兎田ぺこら": "Usada Pekora",
    "潤羽るしあ": "Uruha Rushia",
    "不知火フレア": "Shiranui Flare",
    "白銀ノエル": "Shirogane Noel",
    "宝鐘マリン": "Houshou Marine",
    "天音かなた": "Amane Kanata",
    "桐生ココ": "Kiryu Coco",
    "角巻わため": "Tsunomaki Watame",
    "常闇トワ": "Tokoyami Towa",
    "姫森ルーナ": "Himemori Luna",
    "雪花ラミィ": "Yukihana Lamy",
    "桃鈴ねね": "Momosuzu Nene",
    "獅白ぼたん": "Shishiro Botan",
    "魔乃アロエ": "Mano Aloe",
    "尾丸ポルカ": "Omaru Polka",
    "ラプラス・ダークネス": "La+ Darknesss",
    "鷹嶺ルイ": "Takane Lui",
    "博衣こより": "Hakui Koyori",
    "沙花叉クロヱ": "Sakamata Chloe",
    "風真いろは": "Kazama Iroha",
    "火威青": "Hiodoshi Ao",
    "音乃瀬奏": "Otonose Kanade",
    "一条莉々華": "Ichijou Ririka",
    "儒烏風亭らでん": "Juufuutei Raden",
    "轟はじめ": "Todoroki Hajime",
    "響咲リオナ": "Isaki Riona",
    "虎金妃笑虎": "Koganei Niko",
    "水宮枢": "Mizumiya Su",
    "輪堂千速": "Rindo Chihaya",
    "綺々羅々ヴィヴィ": "Kikirara Vivi",
    "森カリオペ": "Mori Calliope",
    "小鳥遊キアラ": "Takanashi Kiara",
    "一伊那尓栖": "Ninomae Ina'nis",
    "がうる・ぐら": "Gawr Gura",
    "ワトソン・アメリア": "Watson Amelia",
    "こぼ・かなえる": "Kobo Kanaeru",
    "ムーナ・ホシノヴァ": "Moona Hoshinova",
    "アユンダ・リス": "Ayunda Risu",
    "アイラニ・イオフィフティーン": "Airani Iofifteen",
    "クレイジー・オリー": "Kureiji Ollie",
    "アーニャ・メルフィッサ": "Anya Melfissa",
    "パヴォリア・レイネ": "Pavolia Reine",
    "ベスティア・ゼータ": "Vestia Zeta",
    "カエラ・コヴァルスキア": "Kaela Kovalskia",
    "フワワ": "FUWAMOCO",
    "モココ": "FUWAMOCO",
    "フワモコ": "FUWAMOCO",
    "ネリッサ": "Nerissa Ravencroft",
    "古石ビジュー": "Koseki Bijou",
    "シオリ・ノヴェラ": "Shiori Novella",
    "ハコス・ベールズ": "Hakos Baelz",
    "オーロ・クロニー": "Ouro Kronii",
    "七詩ムメイ": "Nanashi Mumei",
    "セレス・ファウナ": "Ceres Fauna",
    "九十九佐命": "Tsukumo Sana",
}

OFFICIAL_GROUP_CHANNELS = {
    "hololive ホロライブ - VTuber Group",
    "hololive English",
    "hololive Indonesia",
    "hololive DEV_IS",
    "hololive DEV_IS ReGLOSS",
    "hololive DEV_IS FLOW GLOW",
    "hololive IDOL PROJECT",
    "Blue Journey",
}

# 6 大 Hololive 官方总频道（用于直扫所有团体合唱/企划原创与翻唱）
OFFICIAL_GROUP_HANDLES: list[tuple[str, str]] = [
    ("@hololive", "UCJFZiqLMntJufDCHc6bQixg"),
    ("@hololiveEnglish", "UCotXwY6s8pWmuWd_snKYjhg"),
    ("@hololiveIndonesia", "UCfrWoRGlawPQDQxxeIDRP0Q"),
    ("@hololiveDEV_IS", ""),
    ("@hololiveDEV_IS_ReGLOSS", ""),
    ("@hololiveDEV_IS_FLOWGLOW", ""),
]

# 极少数 Wiki Infobox 模板写法特殊的成员兜底 Channel ID
FALLBACK_MEMBER_CHANNELS: dict[str, str] = {
    "Hoshimachi Suisei": "UC5CwaMl1eIgY8h02uZw7u8A",
    "Nakiri Ayame": "UC7fk0CB07ly8oSl0aqKkqFg",
}

# 晓组织独立模块（独立公开 YouTube 音乐频道；严格不计入 Hololive 总榜）
AKATSUKI_MEMBERS: list[dict[str, str]] = [
    {"id": "sakuna", "name": "結城さくな", "zhName": "结城昨奈 (Sakuna)", "emoji": "🎀", "handle": "@結城さくな", "channelId": "UCrV1Hf5r8P148idjoSfrGEQ"},
    {"id": "ruka", "name": "雨海ルカ", "zhName": "雨海露卡 (Amagai Ruka)", "emoji": "🐬", "handle": "@RukaCh.雨海ルカ", "channelId": "UClS3cnIUM9yzsBPQzeyX_8Q"},
    {"id": "roa", "name": "海月雲ろあ", "zhName": "海月云露娅 (Kurageu Roa)", "emoji": "🪼", "handle": "@KurageuRoa", "channelId": "UCLIpj4TmXviSTNE_U5WG_Ug"},
    {"id": "rica", "name": "花宮莉歌", "zhName": "花宫莉歌 (Rica)", "emoji": "🌟", "handle": "@HanamiyaRica", "channelId": "UCz4jhqrCfthF8NnldZeK_rw"},
    {"id": "mikeneko", "name": "みけねこ", "zhName": "三毛猫 (Mikeneko)", "emoji": "🐱", "handle": "@mikenekoko", "channelId": "UC54JqsuIbMw_d1Ieb4hjKoQ"},
    {"id": "kson", "name": "kson", "zhName": "kson ONAIR", "emoji": "🐉", "handle": "@ksonONAIR", "channelId": "UC9ruVYPv7yJmV0Rh0NKA-Lw"},
    {"id": "saba", "name": "sameko saba", "zhName": "sameko saba", "emoji": "🐟", "handle": "@SamekoSaba", "channelId": "UCxsZ6NCzjU_t4YSxQLBcM5A"},
    {"id": "nimi", "name": "Nimi Nightmare", "zhName": "Nimi Nightmare", "emoji": "🌿", "handle": "@niminightmare", "channelId": "UCIfAvpeIWGHb0duCkMkmm2Q"},
    {"id": "dooby", "name": "dooby", "zhName": "dooby3d", "emoji": "🔎", "handle": "@dooby3d", "channelId": "UC6T7TJZbW6nO-qsc5coo8Pg"},
    {"id": "delutaya", "name": "DELUTAYA Δ.", "zhName": "DELUTAYA Δ.", "emoji": "🎧", "handle": "@delutaya", "channelId": ""},
]


def detect_windows_proxy() -> str | None:
    """在 Windows 下自动读取系统代理（若已开启），方便无配置直连 YouTube。"""
    if os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY"):
        return os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    if sys.platform != "win32":
        return None
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        )
        enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
        server, _ = winreg.QueryValueEx(key, "ProxyServer")
        winreg.CloseKey(key)
        if enabled and server:
            server = str(server).strip()
            if "=" in server:
                # 形如 http=...;https=...
                parts = dict(p.split("=", 1) for p in server.split(";") if "=" in p)
                server = parts.get("https") or parts.get("http") or ""
            if server and not server.startswith("http"):
                server = f"http://{server}"
            return server or None
    except Exception:
        return None
    return None


PROXY_URL = detect_windows_proxy()


def build_opener(use_proxy: bool = True) -> urllib.request.OpenerDirector:
    if use_proxy and PROXY_URL:
        handler = urllib.request.ProxyHandler({"http": PROXY_URL, "https": PROXY_URL})
        return urllib.request.build_opener(handler)
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


YT_OPENER = build_opener(use_proxy=True)
DIRECT_OPENER = build_opener(use_proxy=False)


def wiki_api_query(params: dict[str, str]) -> dict[str, Any]:
    """
    调用 hololive.wiki MediaWiki API。
    先尝试 urllib，若遇 WAF 403 则自动回退至 Node fetch（实测稳定 200 OK）。
    """
    full_params = {"format": "json", **params}
    url = f"{WIKI_API}?{urllib.parse.urlencode(full_params)}"
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    for opener in (DIRECT_OPENER, YT_OPENER):
        try:
            req = urllib.request.Request(url, headers=headers)
            with opener.open(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code != 403:
                raise
        except Exception:
            pass

    # 回退到 Node 内置 fetch（Node 18+ 原生支持，且不受 Python TLS 指纹拦截）
    node_code = (
        "const url = process.argv[1];"
        "fetch(url, {headers:{'User-Agent': process.argv[2], 'Accept':'application/json'}})"
        ".then(async r => { if(!r.ok) throw new Error('HTTP '+r.status); process.stdout.write(await r.text()); })"
        ".catch(e => { console.error(e.message); process.exit(1); });"
    )
    res = subprocess.run(
        ["node", "-e", node_code, url, USER_AGENT],
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=True,
    )
    return json.loads(res.stdout)


def fetch_wiki_pages(titles: list[str]) -> dict[str, str]:
    """批量拉取 Wiki 页面原始 wikitext（支持自动重定向解析，每批最多 20 页避免 URL 过长）。"""
    result: dict[str, str] = {}
    batch_size = 20
    for i in range(0, len(titles), batch_size):
        batch = titles[i : i + batch_size]
        data = wiki_api_query(
            {
                "action": "query",
                "titles": "|".join(batch),
                "redirects": "1",
                "prop": "revisions",
                "rvprop": "content",
                "rvslots": "main",
            }
        )
        redirects = {
            r["from"]: r["to"] for r in data.get("query", {}).get("redirects", [])
        }
        pages_by_title: dict[str, str] = {}
        for p in data.get("query", {}).get("pages", {}).values():
            title = p.get("title", "")
            revs = p.get("revisions")
            if revs:
                content = revs[0].get("slots", {}).get("main", {}).get("*", "")
                pages_by_title[title] = content
        for req_title in batch:
            final_title = redirects.get(req_title, req_title)
            if final_title in pages_by_title:
                result[req_title] = pages_by_title[final_title]
                result[final_title] = pages_by_title[final_title]
        time.sleep(0.15)
    return result


def clean_wiki_text(text: str) -> str:
    """将 MediaWiki 标记清理为干净可读文本。"""
    if not text:
        return ""
    s = text
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"<ref[^/>]*/>", "", s, flags=re.I)
    s = re.sub(r"<nowiki>(.*?)</nowiki>", r"\1", s, flags=re.S | re.I)
    # 处理 {{ls|Title}} 或 {{lang|ja|...}}
    s = re.sub(r"\{\{ls\|([^|}]+)(?:\|[^}]*)?\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{lang\|[^|]+\|([^}]+)\}\}", r"\1", s, flags=re.I)
    # 处理内部链接 [[Target|Label]] -> Label, [[Target]] -> Target
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    # 去掉外链保留标签 [https://... Label] -> Label
    s = re.sub(r"\[https?://[^\s\]]+\s+([^\]]+)\]", r"\1", s)
    s = re.sub(r"\[https?://[^\s\]]+\]", "", s)
    # 清理 HTML 标签（把 <br> 变空格）
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    # 去掉粗斜体
    s = s.replace("'''", "").replace("''", "")
    # 去掉残留模板与模板属性（如 {{ls|Title|style="color:;"}} 残留的 |style=...}}）
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\|style\s*=\s*\"?[^|}\n]*\"?", "", s, flags=re.I)
    s = s.replace("{{", "").replace("}}", "")
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip(" |")
    return s


def extract_youtube_ids(text: str) -> list[str]:
    """从文本/wikitext 中提取所有合法的 11 位 YouTube 视频 ID（排除 playlist ID）。"""
    if not text:
        return []
    ids: list[str] = []
    patterns = [
        r"(?:https?://)?(?:www\.|m\.)?youtu\.be/([A-Za-z0-9_-]{11})(?=[?&#\s|\]\"'<,)]|$)",
        r"(?:https?://)?(?:www\.|m\.|music\.)?youtube\.com/watch\?(?:[^ \t\n\r\f\v\"'<>\]]*&)?v=([A-Za-z0-9_-]{11})",
        r"(?:https?://)?(?:www\.|m\.)?youtube\.com/shorts/([A-Za-z0-9_-]{11})",
        r"(?:https?://)?(?:www\.|m\.)?youtube\.com/embed/([A-Za-z0-9_-]{11})",
        r"<youtube[^>]*>\s*([A-Za-z0-9_-]{11})\s*</youtube>",
        r"\{\{YouTube\|(?:[^|}]*\|)?([A-Za-z0-9_-]{11})\b",
    ]
    seen: set[str] = set()
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.I):
            vid = m.group(1)
            if vid not in seen:
                seen.add(vid)
                ids.append(vid)
    return ids


def classify_branch_and_gen(gen_text: str) -> tuple[str, str] | None:
    """
    根据 Generation 字段归类分部与期数。
    仅保留 Hololive 全部女生组（JP / DEV_IS / ID / EN，含已毕业），排除 Holostars 与 Hololive CN。
    """
    g = clean_wiki_text(gen_text)
    gl = g.lower()
    if not g:
        return None
    if "holostars" in gl or "uproar" in gl or "tempus" in gl or "armis" in gl:
        return None
    if "china" in gl or "hololive cn" in gl:
        return None
    if "dev_is" in gl or "regloss" in gl or "flow glow" in gl:
        if "regloss" in gl:
            return ("DEV_IS", "ReGLOSS")
        if "flow glow" in gl:
            return ("DEV_IS", "FLOW GLOW")
        return ("DEV_IS", g)
    if "indonesia" in gl or "hololive id" in gl:
        m = re.search(r"(1st|2nd|3rd|4th)\s*gen", gl)
        return ("ID", f"ID {m.group(1).upper()} Gen" if m else "Hololive ID")
    if "english" in gl or "hololive en" in gl or "project: hope" in gl or "myth" in gl or "council" in gl or "promise" in gl or "advent" in gl or "justice" in gl:
        for kw, label in [
            ("myth", "EN -Myth-"),
            ("hope", "EN -Promise-"),
            ("promise", "EN -Promise-"),
            ("council", "EN -Promise-"),
            ("advent", "EN -Advent-"),
            ("justice", "EN -Justice-"),
        ]:
            if kw in gl:
                return ("EN", label)
        return ("EN", g)
    if "gamers" in gl:
        return ("JP", "GAMERS")
    if "hololive" in gl or "generation" in gl or "inona" in gl:
        m = re.search(r"(0th|1st|2nd|3rd|4th|5th|6th|gen\s*0|generation\s*0)", gl)
        if m:
            tok = m.group(1).lower()
            if "0" in tok:
                return ("JP", "JP 0期生")
            if "1" in tok:
                return ("JP", "JP 1期生")
            if "2" in tok:
                return ("JP", "JP 2期生")
            if "3" in tok:
                return ("JP", "JP 3期生")
            if "4" in tok:
                return ("JP", "JP 4期生")
            if "5" in tok:
                return ("JP", "JP 5期生")
            if "6" in tok:
                return ("JP", "JP 6期生 (holoX)")
        if "holox" in gl:
            return ("JP", "JP 6期生 (holoX)")
        return ("JP", g)
    return None


def parse_members(members_wikitext: str) -> dict[str, dict[str, Any]]:
    """从 hololive.wiki 的 Members 页面解析全部 Hololive 女生组成员（含已毕业）。"""
    members: dict[str, dict[str, Any]] = {}

    # 切分在籍区块与 Former Members 区块（忽略 Hololive Related）
    related_pos = members_wikitext.find("== Hololive Related ==")
    body = members_wikitext[:related_pos] if related_pos != -1 else members_wikitext

    former_pos = body.find("=== Former Members ===")
    sections = [
        ("active", body[:former_pos] if former_pos != -1 else body),
        ("graduated", body[former_pos:] if former_pos != -1 else ""),
    ]

    for status, sec in sections:
        if not sec:
            continue
        # 按表格行 |- 拆分
        rows = re.split(r"\n\|-[^\n]*\n", sec)
        for row in rows[1:]:
            if "|}" in row:
                row = row.split("|}", 1)[0]
            # 提取每一列 | ...
            raw_cells = [
                line[1:].strip()
                for line in row.splitlines()
                if line.startswith("|") and not line.startswith("|}")
            ]
            if len(raw_cells) < 4:
                continue
            emoji_cell = raw_cells[0]
            if "|" in emoji_cell and "style=" in emoji_cell:
                emoji_cell = emoji_cell.split("|", 1)[1]
            emoji = clean_wiki_text(emoji_cell).strip()

            name_cell = raw_cells[1]
            link_m = re.search(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", name_cell)
            if not link_m:
                continue
            wiki_title = link_m.group(1).strip()
            display_name = (link_m.group(2) or wiki_title).strip()

            # 在籍表：0=emoji, 1=name, 2=debut, 3=gen, 4=notes
            # 毕业表：0=emoji, 1=name, 2=debut, 3=end, 4=duration, 5=gen, 6=notes
            gen_cell = raw_cells[3] if status == "active" else (raw_cells[5] if len(raw_cells) > 5 else "")
            notes_cell = raw_cells[4] if status == "active" and len(raw_cells) > 4 else (raw_cells[6] if len(raw_cells) > 6 else "")
            debut = clean_wiki_text(raw_cells[2])

            effective_status = status
            if effective_status == "active" and re.search(r"\baffiliate\b|graduat|alumna|retired|terminated", notes_cell, flags=re.I):
                effective_status = "graduated"

            bg = classify_branch_and_gen(gen_cell)
            if not bg:
                continue
            branch, gen_label = bg

            # FUWAMOCO 特殊处理：Wiki 的 Members 页可能分别列出 Fuwawa / Mococo 或合并为 FUWAMOCO
            canonical = wiki_title
            if canonical in ("Fuwawa Abyssgard", "Mococo Abyssgard"):
                canonical = "FUWAMOCO"
                display_name = "FUWAMOCO"
                emoji = "🐾"

            if canonical in members:
                continue

            members[canonical] = {
                "id": canonical,
                "name": display_name,
                "zhName": ZH_NAME_MAP.get(canonical) or ZH_NAME_MAP.get(display_name) or "",
                "emoji": emoji or "🎵",
                "branch": branch,
                "gen": gen_label,
                "status": effective_status,
                "debut": debut,
                "wikiTitle": wiki_title if canonical != "FUWAMOCO" else "FUWAMOCO",
            }

    # 确保 FUWAMOCO 页面（如果 Members 只列了两人但合并后需抓 FUWAMOCO 页）
    return members


def build_member_lookup(members: dict[str, dict[str, Any]]) -> dict[str, str]:
    """构建各种名字写法到规范成员 ID 的小写映射表。"""
    lookup: dict[str, str] = {}
    for mid, m in members.items():
        lookup[mid.lower()] = mid
        lookup[m["name"].lower()] = mid
        if m["zhName"]:
            lookup[m["zhName"].lower()] = mid
    for alias, target in MEMBER_ALIASES.items():
        if target in members:
            lookup[alias.lower()] = target
    return lookup


def extract_mentioned_members(text: str, lookup: dict[str, str]) -> list[str]:
    """从 wikitext 片段中识别所有提及到的 Hololive 女生组成员。"""
    found: list[str] = []
    seen: set[str] = set()
    # 1. 优先解析 [[Wiki Link]]
    for m in re.finditer(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", text):
        for cand in (m.group(1), m.group(2) or ""):
            c = cand.strip().lower()
            if c in lookup and lookup[c] not in seen:
                seen.add(lookup[c])
                found.append(lookup[c])
    # 2. 匹配英文全名与日文/中文名字（日文名无空格边界，直接子串匹配）
    low = text.lower()
    for name_low, mid in lookup.items():
        if mid in seen:
            continue
        is_cjk = any("\u3040" <= ch <= "\u9fff" for ch in name_low)
        if is_cjk and len(name_low) >= 3:
            if name_low in low:
                seen.add(mid)
                found.append(mid)
        elif not is_cjk and len(name_low) >= 5:
            if re.search(r"(?<![a-z0-9])" + re.escape(name_low) + r"(?![a-z0-9])", low):
                seen.add(mid)
                found.append(mid)
    return found


def iter_templates(wikitext: str, template_names: tuple[str, ...]) -> list[tuple[int, str, dict[str, str]]]:
    """
    解析嵌套花括号安全的 MediaWiki 模板列表，返回 [(起始索引, 模板名, 参数字典)]。
    """
    results: list[tuple[int, str, dict[str, str]]] = []
    lower_names = tuple(n.lower() for n in template_names)
    pat = re.compile(
        r"\{\{\s*(" + "|".join(re.escape(n) for n in template_names) + r")\b",
        flags=re.I,
    )
    for m in pat.finditer(wikitext):
        start = m.start()
        tname = m.group(1).strip()
        if tname.lower() not in lower_names:
            continue
        depth = 0
        i = start
        end = -1
        n = len(wikitext)
        while i < n - 1:
            two = wikitext[i : i + 2]
            if two == "{{":
                depth += 1
                i += 2
                continue
            elif two == "}}":
                depth -= 1
                i += 2
                if depth == 0:
                    end = i
                    break
                continue
            i += 1
        if end == -1:
            continue
        inner = wikitext[m.end() : end - 2]
        # 顶层按 | 拆参数（忽略嵌套 {{...}} 和 [[...]] 里的 |）
        params: dict[str, str] = {}
        parts: list[str] = []
        buf: list[str] = []
        d_brace = 0
        d_brack = 0
        j = 0
        while j < len(inner):
            two = inner[j : j + 2]
            if two == "{{":
                d_brace += 1
                buf.append(two)
                j += 2
                continue
            if two == "}}":
                d_brace = max(0, d_brace - 1)
                buf.append(two)
                j += 2
                continue
            if two == "[[":
                d_brack += 1
                buf.append(two)
                j += 2
                continue
            if two == "]]":
                d_brack = max(0, d_brack - 1)
                buf.append(two)
                j += 2
                continue
            if inner[j] == "|" and d_brace == 0 and d_brack == 0:
                parts.append("".join(buf))
                buf = []
                j += 1
                continue
            buf.append(inner[j])
            j += 1
        if buf:
            parts.append("".join(buf))
        pos_idx = 1
        for p in parts:
            if "=" in p:
                k, v = p.split("=", 1)
                params[k.strip().lower()] = v.strip()
            else:
                v = p.strip()
                if v:
                    params[str(pos_idx)] = v
                    pos_idx += 1
        results.append((start, tname, params))
    return results


def parse_original_songs_list(
    wikitext: str,
    members: dict[str, dict[str, Any]],
    lookup: dict[str, str],
) -> list[dict[str, Any]]:
    """
    解析 `List of Hololive Original Songs`（全社原创曲总表）：
    - `==Solo Songs==` 下按 rowspan 追踪单人原创曲
    - 后续区块（Group / Collab / Unit / Holo*27 等）全部标记为合作原创曲
    """
    records: list[dict[str, Any]] = []
    if not wikitext:
        return records

    # 按二级标题切分
    sec_splits = re.split(r"\n(==[^=][^=\n]*==)\n", "\n" + wikitext)
    # sec_splits: [pre, h1, body1, h2, body2, ...]
    for idx in range(1, len(sec_splits), 2):
        heading = sec_splits[idx].strip("= ").strip()
        body = sec_splits[idx + 1] if idx + 1 < len(sec_splits) else ""
        h_low = heading.lower()
        is_solo_section = "solo" in h_low and "collab" not in h_low and "group" not in h_low

        if is_solo_section:
            current_member: str | None = None
            in_excluded_gen = False
            rows = re.split(r"\n\|-[^\n]*\n", body)
            for row in rows[1:]:
                if "|}" in row:
                    row = row.split("|}", 1)[0]
                # 检查分部/期数横幅行
                if "colspan" in row.lower():
                    gen_txt = clean_wiki_text(row)
                    gl = gen_txt.lower()
                    if "holostars" in gl or "uproar" in gl or "tempus" in gl or "armis" in gl or "china" in gl:
                        in_excluded_gen = True
                        current_member = None
                    elif "hololive" in gl or "regloss" in gl or "flow glow" in gl or "dev_is" in gl:
                        in_excluded_gen = False
                    continue

                if in_excluded_gen:
                    continue

                cells = [
                    line[1:].strip()
                    for line in row.splitlines()
                    if line.startswith("|") and not line.startswith("|}")
                ]
                if not cells:
                    continue

                # 检查第一列是不是带 rowspan 或成员名的列
                first_cell = cells[0]
                has_member_col = False
                if "rowspan" in first_cell.lower() or (
                    len(cells) >= 5 and re.search(r"\[\[[^\]]+\]\]", first_cell)
                ):
                    m_found = extract_mentioned_members(first_cell, lookup)
                    if m_found:
                        current_member = m_found[0]
                        has_member_col = True
                    else:
                        # 可能是 Holostars 成员或非目标成员
                        if "rowspan" in first_cell.lower():
                            current_member = None
                            has_member_col = True

                if not current_member or current_member not in members:
                    continue

                title_cell = cells[1] if has_member_col and len(cells) > 1 else cells[0]
                mv_cell = cells[2] if has_member_col and len(cells) > 2 else (cells[1] if len(cells) > 1 else "")
                vids = extract_youtube_ids(mv_cell)
                if not vids:
                    # 有些行 MV 链接在后续列或标题里
                    vids = extract_youtube_ids(row)
                    # 排除纯 YouTube Music 音频链接（一般标着 YouTube Music 或 music.youtube.com）
                    if "music.youtube.com" in row and "youtu.be" not in row and "www.youtube.com" not in row:
                        continue
                if not vids:
                    continue

                title = clean_wiki_text(title_cell)
                # 检查 Solo 表里个别带明确外部/多人合唱标记的曲目（如 feat. 某 Hololive 成员）
                extra_members = [
                    m for m in extract_mentioned_members(title_cell, lookup) if m != current_member
                ]
                is_collab = bool(extra_members)
                song_members = [current_member] + extra_members

                # 提取表中的发布日期
                date_m = re.search(r"(\d{4}-\d{2}-\d{2})", mv_cell)
                mv_date = date_m.group(1) if date_m else ""

                for vid in vids:
                    records.append(
                        {
                            "videoId": vid,
                            "title": title,
                            "type": "original",
                            "isCollab": is_collab,
                            "members": song_members,
                            "collabNote": "" if not is_collab else "合作原创",
                            "releaseDate": mv_date,
                            "source": "orig_list_solo",
                        }
                    )
        else:
            # 合作 / 团体 / Unit 原创曲
            if "trivia" in h_low or "reference" in h_low or "note" in h_low:
                continue
            rows = re.split(r"\n\|-[^\n]*\n", body)
            for row in rows[1:]:
                if "|}" in row:
                    row = row.split("|}", 1)[0]
                if "colspan" in row.lower():
                    continue
                vids = extract_youtube_ids(row)
                if not vids:
                    continue
                # 排除仅含 Holostars 的合作曲
                row_low = row.lower()
                found_members = extract_mentioned_members(row, lookup)
                is_holo_wide = any(
                    kw in row_low
                    for kw in (
                        "hololive idol project",
                        "hololive all",
                        "all hololive",
                        "hololive 0th",
                        "hololive 1st",
                        "hololive 2nd",
                        "hololive 3rd",
                        "hololive 4th",
                        "hololive 5th",
                        "hololive 6th",
                        "holox",
                        "hololive gamers",
                        "hololive english",
                        "hololive myth",
                        "hololive council",
                        "hololive promise",
                        "hololive advent",
                        "hololive justice",
                        "hololive indonesia",
                        "regloss",
                        "flow glow",
                        "blue journey",
                        "holo*27",
                        "umisea",
                        "shiranui kensetsu",
                        "negi☆u",
                        "soraz",
                        "micomet",
                        "startend",
                        "babydon",
                        "hololive summer",
                    )
                )
                is_stars_only = (
                    not found_members
                    and not is_holo_wide
                    and any(k in row_low for k in ("holostars", "uproar", "tempus", "armis"))
                )
                if is_stars_only or (not found_members and not is_holo_wide):
                    continue

                cells = [
                    line[1:].strip()
                    for line in row.splitlines()
                    if line.startswith("|") and not line.startswith("|}")
                ]
                # 尝试找到歌名列（通常在第一或第二列，不含 youtu.be 且不是纯日期）
                title = ""
                for c in cells[:3]:
                    ct = clean_wiki_text(c)
                    if ct and not re.match(r"^\d{4}-\d{2}-\d{2}$", ct) and "youtu" not in c.lower():
                        # 如果该列全是成员名，则下一列往往是歌名
                        if len(extract_mentioned_members(c, lookup)) >= 1 and len(cells) >= 3:
                            continue
                        title = ct
                        break
                if not title and cells:
                    title = clean_wiki_text(cells[0])

                date_m = re.search(r"(\d{4}-\d{2}-\d{2})", row)
                mv_date = date_m.group(1) if date_m else ""

                for vid in vids:
                    records.append(
                        {
                            "videoId": vid,
                            "title": title,
                            "type": "original",
                            "isCollab": True,
                            "members": found_members,
                            "collabNote": heading or "合作原创",
                            "releaseDate": mv_date,
                            "source": "orig_list_group",
                        }
                    )

    return records


def parse_member_page(
    member_id: str,
    wikitext: str,
    lookup: dict[str, str],
) -> list[dict[str, Any]]:
    """
    解析单个 Hololive 成员 Wiki 页面：
    1. Cover Songs 区块的 `{{Cover box}}`（区分 Solo Covers vs Collab/Group Covers，只取 Main Link）
    2. Discography 区块的 `{{Music Album Box}}`（只取 Link Music Video，区分 Solo vs Collab）
    3. Original Songs 区块的 `<youtube>ID</youtube>` 表格（区分 Solo vs Collab）
    """
    records: list[dict[str, Any]] = []
    if not wikitext:
        return records

    # 定位各主要音乐子区块
    # 找出所有 === / ==== 标题位置
    headings = [
        (m.start(), m.end(), m.group(1).strip().lower())
        for m in re.finditer(r"^={2,5}\s*([^=\n]+?)\s*={2,5}", wikitext, flags=re.M)
    ]

    def get_section_slice(keywords: tuple[str, ...]) -> list[tuple[str, str]]:
        out: list[tuple[str, str]] = []
        for idx, (st, ed, title_low) in enumerate(headings):
            if any(k in title_low for k in keywords):
                next_st = headings[idx + 1][0] if idx + 1 < len(headings) else len(wikitext)
                out.append((title_low, wikitext[ed:next_st]))
        return out

    # 1. 解析 Cover Songs 区块（也可兜底扫描全文的 {{Cover box}}）
    cover_sections = get_section_slice(("cover song", "covers"))
    cover_text_blobs = [sec for _, sec in cover_sections] if cover_sections else [wikitext]

    for blob in cover_text_blobs:
        # 找出区块内所有表头标记 Solo Covers / Collab Covers / Group Covers
        markers = [
            (m.start(), m.group(0).lower())
            for m in re.finditer(
                r"'''[^'\n]*(?:solo|collab|group|duet|unit|other|featured)[^'\n]*'''|\b(?:solo|collab|collaboration|group)\s*=",
                blob,
                flags=re.I,
            )
        ]
        for pos, _, params in iter_templates(blob, ("Cover box",)):
            main_link = params.get("main link") or params.get("link") or ""
            orig_vids = set(extract_youtube_ids(params.get("original by", "")))
            vids = [v for v in extract_youtube_ids(main_link) if v not in orig_vids]
            if not vids:
                continue

            # 判断所属表头是否属于合作翻唱
            is_collab = False
            for mpos, mtxt in markers:
                if mpos < pos:
                    if any(k in mtxt for k in ("collab", "group", "duet", "unit", "featured")):
                        is_collab = True
                    elif "solo" in mtxt:
                        is_collab = False
                else:
                    break

            title = clean_wiki_text(params.get("title", ""))
            sung_by_raw = params.get("sung by", "")
            credits_raw = " ".join(
                params.get(k, "")
                for k in ("sung by", "credits", "vocals", "singers", "performers", "featuring", "with", "notes")
            )
            mentioned = extract_mentioned_members(credits_raw + " " + params.get("title", ""), lookup)
            vocal_members: list[str] = [member_id]
            if sung_by_raw:
                sung_m = extract_mentioned_members(sung_by_raw, lookup)
                if len(set(sung_m + [member_id])) >= 2 or re.search(r"[,&×/]| and ", sung_by_raw, flags=re.I):
                    is_collab = True
                for mm in sung_m:
                    if mm not in vocal_members:
                        vocal_members.append(mm)
            if is_collab:
                for mm in mentioned:
                    if mm not in vocal_members:
                        vocal_members.append(mm)
            else:
                # 即使在 Solo 表头下，如果 Credits 明确写了 Vocals 包含多名成员，也升级为合作
                voc_line = re.findall(r"(?:vocals?|singers?|sung by|feat\.?|with)[^\n]*", credits_raw, flags=re.I)
                if voc_line:
                    voc_m = extract_mentioned_members(" ".join(voc_line), lookup)
                    if len(set(voc_m + [member_id])) >= 2:
                        is_collab = True
                        for mm in voc_m:
                            if mm not in vocal_members:
                                vocal_members.append(mm)

            for vid in vids:
                records.append(
                    {
                        "videoId": vid,
                        "title": title,
                        "type": "cover",
                        "isCollab": is_collab,
                        "members": vocal_members,
                        "collabNote": "合作翻唱" if is_collab else "",
                        "releaseDate": clean_wiki_text(params.get("release date", "")),
                        "source": "member_cover_box",
                    }
                )

    # 2. 解析 Discography 中的 {{Music Album Box}}
    disc_sections = get_section_slice(("discography",))
    for _, blob in disc_sections:
        markers = [
            (m.start(), m.group(0).lower())
            for m in re.finditer(
                r"'''[^'\n]*(?:single|album|ep|collab|group|unit|featured|other|solo)[^'\n]*'''",
                blob,
                flags=re.I,
            )
        ]
        for pos, _, params in iter_templates(blob, ("Music Album Box",)):
            mv_link = params.get("link music video") or params.get("music video") or ""
            vids = extract_youtube_ids(mv_link)
            if not vids:
                continue

            is_collab = False
            for mpos, mtxt in markers:
                if mpos < pos:
                    if any(k in mtxt for k in ("collab", "group", "unit", "featured")):
                        is_collab = True
                    elif any(k in mtxt for k in ("solo", "single", "album", "ep")):
                        is_collab = False
                else:
                    break

            title = clean_wiki_text(params.get("title", ""))
            # 如果是翻唱合集/专辑（如 Holo*27 Covers），归类为 cover
            is_cover_album = "cover" in title.lower()
            song_type = "cover" if is_cover_album else "original"
            song_members = [member_id]
            if is_collab:
                for mm in extract_mentioned_members(params.get("title", "") + " " + params.get("track list", ""), lookup):
                    if mm not in song_members:
                        song_members.append(mm)

            for vid in vids:
                records.append(
                    {
                        "videoId": vid,
                        "title": title,
                        "type": song_type,
                        "isCollab": is_collab,
                        "members": song_members,
                        "collabNote": "合作原创" if (is_collab and song_type == "original") else ("合作翻唱" if is_collab else ""),
                        "releaseDate": clean_wiki_text(params.get("release date", "")),
                        "source": "member_discography",
                    }
                )

    # 3. 解析某些成员页上的 ==== Original Songs ==== (<youtube> 嵌入式表格)
    orig_sections = get_section_slice(("original song",))
    for _, blob in orig_sections:
        markers = [
            (m.start(), m.group(0).lower())
            for m in re.finditer(
                r"(?:solo|collab|collaboration|group|unit)\s*=|'''[^'\n]*(?:solo|collab|group|unit)[^'\n]*'''",
                blob,
                flags=re.I,
            )
        ]
        # 匹配每个含 <youtube>...</youtube> 的小表格块
        for tbl in re.finditer(r"\{\|.*?\|\}", blob, flags=re.S):
            chunk = tbl.group(0)
            vids = extract_youtube_ids(chunk)
            if not vids:
                continue
            pos = tbl.start()
            is_collab = False
            for mpos, mtxt in markers:
                if mpos < pos:
                    if any(k in mtxt for k in ("collab", "group", "unit")):
                        is_collab = True
                    elif "solo" in mtxt:
                        is_collab = False
                else:
                    break
            # 提取小表格第一行粗体标题
            tm = re.search(r"'''(.*?)'''", chunk, flags=re.S)
            title = clean_wiki_text(tm.group(1)) if tm else ""
            song_members = [member_id]
            if is_collab:
                for mm in extract_mentioned_members(chunk, lookup):
                    if mm not in song_members:
                        song_members.append(mm)
            for vid in vids:
                records.append(
                    {
                        "videoId": vid,
                        "title": title,
                        "type": "original",
                        "isCollab": is_collab,
                        "members": song_members,
                        "collabNote": "合作原创" if is_collab else "",
                        "releaseDate": "",
                        "source": "member_orig_embed",
                    }
                )

    return records


def merge_song_records(
    raw_records: list[dict[str, Any]],
    members: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    按 11 位 YouTube videoId 合并去重：
    - 同一个视频出现在 >=2 位成员页上，自动判定为合作作品 isCollab=True 并汇总成员列表。
    - 任一权威来源标为 isCollab=True，则最终保留 isCollab=True。
    - 来源优先级：orig_list_solo / orig_list_group > member_cover_box > member_discography > member_orig_embed。
    """
    merged: dict[str, dict[str, Any]] = {}
    type_priority = {
        "orig_list_solo": 4,
        "orig_list_group": 4,
        "member_cover_box": 3,
        "member_orig_embed": 2,
        "member_discography": 1,
    }

    for rec in raw_records:
        vid = rec["videoId"]
        valid_members = [m for m in rec.get("members", []) if m in members]
        if vid not in merged:
            merged[vid] = {
                "videoId": vid,
                "title": rec.get("title", "").strip(),
                "type": rec.get("type", "original"),
                "isCollab": bool(rec.get("isCollab", False)),
                "members": list(dict.fromkeys(valid_members)),
                "collabNote": rec.get("collabNote", ""),
                "releaseDate": rec.get("releaseDate", ""),
                "sources": [rec.get("source", "")],
                "_prio": type_priority.get(rec.get("source", ""), 0),
            }
        else:
            cur = merged[vid]
            for m in valid_members:
                if m not in cur["members"]:
                    cur["members"].append(m)
            if rec.get("isCollab"):
                cur["isCollab"] = True
            if rec.get("collabNote") and not cur["collabNote"]:
                cur["collabNote"] = rec["collabNote"]
            if rec.get("releaseDate") and not cur["releaseDate"]:
                cur["releaseDate"] = rec["releaseDate"]
            if rec.get("title") and (
                not cur["title"] or len(rec["title"]) > len(cur["title"])
            ):
                cur["title"] = rec["title"].strip()
            src = rec.get("source", "")
            if src not in cur["sources"]:
                cur["sources"].append(src)
            p = type_priority.get(src, 0)
            if p > cur["_prio"]:
                cur["type"] = rec.get("type", cur["type"])
                cur["_prio"] = p

    # 关键规则：关联到 >= 2 位成员的视频必然是合作作品
    for song in merged.values():
        if len(song["members"]) >= 2:
            song["isCollab"] = True
        if song["isCollab"] and not song["collabNote"]:
            song["collabNote"] = "合作原创" if song["type"] == "original" else "合作翻唱"
        song.pop("_prio", None)

    return merged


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
    """将 'Premiered Aug 11, 2026' / 'Aug 15, 2026' 等转为 'YYYY-MM-DD'。"""
    if not text:
        return ""
    m = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2}),\s*(\d{4})", text)
    if not m:
        m2 = re.search(r"(\d{4}-\d{2}-\d{2})", text)
        return m2.group(1) if m2 else ""
    months = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }
    return f"{int(m.group(3)):04d}-{months[m.group(1)]:02d}-{int(m.group(2)):02d}"


def parse_compact_views(text: str) -> int:
    """将 YouTube 列表卡片的 '8.1M views' / '542K views' / '12,345 views' 解析为整数播放量。"""
    if not text:
        return 0
    t = text.strip().replace(",", "")
    m = re.search(r"([\d.]+)\s*([KMB])?\s*views?", t, flags=re.I)
    if not m:
        return 0
    val = float(m.group(1))
    unit = (m.group(2) or "").upper()
    mult = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}.get(unit, 1)
    return int(round(val * mult))


def parse_relative_date(text: str) -> str:
    """将 '4 months ago' / '2 years ago' 粗略换算为 YYYY-MM 供无精确日期时保底展示。"""
    if not text:
        return ""
    m = re.search(r"(\d+)\s*(year|month|week|day)", text, flags=re.I)
    if not m:
        return ""
    n = int(m.group(1))
    unit = m.group(2).lower()
    days = n * {"year": 365, "month": 30, "week": 7, "day": 1}[unit]
    dt = datetime.fromtimestamp(time.time() - days * 86400, tz=timezone.utc)
    return dt.strftime("%Y-%m-%d")


def extract_browse_video_hints(obj: Any, hints: dict[str, dict[str, Any]]) -> None:
    """
    从 YouTube InnerTube browse（Videos / Playlists）响应中直接提取视频卡片的标题、时长、
    列表播放量（保底）、频道名、发布时间与官方 MUSIC 徽章。
    同时兼容 2026 版 `lockupViewModel` 与传统 `videoRenderer` / `playlistVideoRenderer`。
    """
    if isinstance(obj, dict):
        # 1. 新版 lockupViewModel（YouTube 2025/2026 频道 Videos & Playlists 主力格式）
        if "lockupViewModel" in obj and isinstance(obj["lockupViewModel"], dict):
            lv = obj["lockupViewModel"]
            vid = lv.get("contentId", "")
            if isinstance(vid, str) and len(vid) == 11 and not vid.startswith("PL"):
                lmeta = lv.get("metadata", {}).get("lockupMetadataViewModel", {})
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
                        if "view" in ptxt.lower():
                            v = parse_compact_views(ptxt)
                            if v > 0:
                                views = v
                        elif "ago" in ptxt.lower():
                            pub_date = parse_relative_date(ptxt)
                        elif r_idx == 0 and not ch_name and "view" not in ptxt.lower() and "ago" not in ptxt.lower():
                            ch_name = ptxt

                dur_sec = 0
                is_music_badge = False
                overlays = lv.get("contentImage", {}).get("thumbnailViewModel", {}).get("overlays", [])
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
                cur = hints.setdefault(vid, {"title": "", "duration": 0, "isMusic": False, "views": 0, "channel": "", "publishDate": ""})
                if title and not cur["title"]:
                    cur["title"] = title
                if dur_sec and not cur["duration"]:
                    cur["duration"] = dur_sec
                if is_music_badge:
                    cur["isMusic"] = True
                if views and not cur["views"]:
                    cur["views"] = views
                if ch_name and not cur["channel"]:
                    cur["channel"] = ch_name
                if pub_date and not cur["publishDate"]:
                    cur["publishDate"] = pub_date

        # 2. 传统 videoRenderer / playlistVideoRenderer / gridVideoRenderer
        for rk in ("videoRenderer", "playlistVideoRenderer", "gridVideoRenderer"):
            if rk in obj and isinstance(obj[rk], dict):
                vr = obj[rk]
                vid = vr.get("videoId")
                if vid:
                    title = "".join(r.get("text", "") for r in vr.get("title", {}).get("runs", [])) or vr.get("title", {}).get("simpleText", "")
                    dur_sec = int(vr.get("lengthSeconds") or 0)
                    if not dur_sec:
                        lt = vr.get("lengthText", {}).get("simpleText", "")
                        dur_sec = parse_duration_text(lt)
                    if not dur_sec:
                        for ov in vr.get("thumbnailOverlays", []):
                            ts = ov.get("thumbnailOverlayTimeStatusRenderer", {}).get("text", {}).get("simpleText", "")
                            if ts:
                                dur_sec = parse_duration_text(ts)
                                break
                    vtxt = vr.get("viewCountText", {}).get("simpleText", "") or vr.get("shortViewCountText", {}).get("simpleText", "")
                    views = parse_compact_views(vtxt)
                    ch_name = "".join(r.get("text", "") for r in vr.get("shortBylineText", {}).get("runs", []))
                    pub_date = parse_relative_date(vr.get("publishedTimeText", {}).get("simpleText", ""))
                    cur = hints.setdefault(vid, {"title": "", "duration": 0, "isMusic": False, "views": 0, "channel": "", "publishDate": ""})
                    if title and not cur["title"]:
                        cur["title"] = title
                    if dur_sec and not cur["duration"]:
                        cur["duration"] = dur_sec
                    if views and not cur["views"]:
                        cur["views"] = views
                    if ch_name and not cur["channel"]:
                        cur["channel"] = ch_name
                    if pub_date and not cur["publishDate"]:
                        cur["publishDate"] = pub_date
        for v in obj.values():
            extract_browse_video_hints(v, hints)
    elif isinstance(obj, list):
        for v in obj:
            extract_browse_video_hints(v, hints)


def fetch_youtube_meta_via_next(vid: str, hint_duration: int = 0) -> dict[str, Any]:
    """
    通过 YouTube InnerTube `next` (WEB) 接口抓取单个视频精确播放量、标题、频道名与发布日期。
    完全免疫 `player` 接口的 BotGuard / LOGIN_REQUIRED 拦截！
    """
    ctx = {"client": {"clientName": "WEB", "clientVersion": "2.20260401.01.00", "hl": "en", "gl": "US"}}
    last_err = ""
    for attempt in range(3):
        try:
            data = yt_innertube_post("next", {"videoId": vid, "context": ctx})
            prim = None
            sec = None

            def walk(o: Any) -> None:
                nonlocal prim, sec
                if isinstance(o, dict):
                    if prim is None and "videoPrimaryInfoRenderer" in o:
                        prim = o["videoPrimaryInfoRenderer"]
                    if sec is None and "videoSecondaryInfoRenderer" in o:
                        sec = o["videoSecondaryInfoRenderer"]
                    if prim is not None and sec is not None:
                        return
                    for v in o.values():
                        walk(v)
                elif isinstance(o, list):
                    for v in o:
                        walk(v)

            walk(data)
            if not prim:
                # 真正私密或已删除的视频在 next 中不含 videoPrimaryInfoRenderer
                return {"videoId": vid, "ok": False, "reason": "truly_unavailable"}

            yt_title = "".join(r.get("text", "") for r in prim.get("title", {}).get("runs", []))
            vc_obj = prim.get("viewCount", {}).get("videoViewCountRenderer", {})
            vc_str = (
                vc_obj.get("originalViewCount")
                or vc_obj.get("viewCount", {}).get("simpleText", "")
                or vc_obj.get("extraShortViewCount", {}).get("simpleText", "")
            )
            digits = re.sub(r"[^\d]", "", str(vc_str))
            views = int(digits) if digits else 0
            if views <= 0:
                # 兜底：尝试从 viewCount.simpleText 解析（当 originalViewCount 为 "0" 时）
                st_str = vc_obj.get("viewCount", {}).get("simpleText", "")
                digits2 = re.sub(r"[^\d]", "", str(st_str))
                if digits2:
                    views = int(digits2)

            if views <= 0:
                return {"videoId": vid, "ok": False, "reason": "no_views_in_next"}

            date_raw = prim.get("dateText", {}).get("simpleText", "")
            pub_date = parse_english_date(date_raw)

            author = ""
            if sec:
                own = sec.get("owner", {}).get("videoOwnerRenderer", {})
                author = "".join(r.get("text", "") for r in own.get("title", {}).get("runs", []))

            return {
                "videoId": vid,
                "ok": True,
                "views": views,
                "ytTitle": yt_title,
                "channel": author,
                "publishDate": pub_date,
                "duration": int(hint_duration or 0),
                "fetchedAt": int(time.time()),
            }
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            time.sleep(1.5 * (attempt + 1) if e.code == 429 else 0.5 * (attempt + 1))
        except Exception as e:
            last_err = str(e)
            time.sleep(0.5 * (attempt + 1))
    return {"videoId": vid, "ok": False, "reason": last_err[:120]}


def fetch_youtube_video_meta(vid: str, hint_duration: int = 0) -> dict[str, Any]:
    """
    抓取单个 YouTube 视频精确播放量、标题、频道名与发布日期：
    优先走稳定免疫 BotGuard 的 WEB `next` 接口（彻底避免 `player` 接口 LOGIN_REQUIRED 冤杀）。
    """
    return fetch_youtube_meta_via_next(vid, hint_duration=hint_duration)


def yt_innertube_post(endpoint: str, payload: dict[str, Any]) -> dict[str, Any]:
    """调用 YouTube InnerTube 公开 JSON 接口（gzip 压缩）。"""
    url = f"https://www.youtube.com/youtubei/v1/{endpoint}?prettyPrint=false"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip",
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    with YT_OPENER.open(req, timeout=14) as resp:
        raw_bytes = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip" or raw_bytes[:2] == b"\x1f\x8b":
            raw_bytes = gzip.decompress(raw_bytes)
        return json.loads(raw_bytes.decode("utf-8", errors="ignore"))


def extract_continuation_tokens(obj: Any) -> list[str]:
    """从 YouTube InnerTube browse 响应中精准提取 continuationItemRenderer 的翻页 token。"""
    tokens: list[str] = []
    if isinstance(obj, dict):
        if "continuationItemRenderer" in obj:
            raw = json.dumps(obj["continuationItemRenderer"], separators=(",", ":"))
            tokens.extend(re.findall(r'"token":"([^"]+)"', raw))
        for v in obj.values():
            tokens.extend(extract_continuation_tokens(v))
    elif isinstance(obj, list):
        for v in obj:
            tokens.extend(extract_continuation_tokens(v))
    return tokens


def fetch_channel_video_ids(
    handle: str,
    channel_id: str = "",
    max_pages: int = 12,
    hints_out: dict[str, dict[str, Any]] | None = None,
) -> tuple[str, list[str]]:
    """通过 YouTube InnerTube browse 拉取频道 Videos 标签页的全部公开上传视频 ID（含完整翻页与标题/时长提示）。"""
    ctx = {"client": {"clientName": "WEB", "clientVersion": "2.20260401.01.00", "hl": "en", "gl": "US"}}
    bid = channel_id
    if not bid and handle:
        try:
            u = "https://www.youtube.com/" + urllib.parse.quote(handle, safe="@.")
            res = yt_innertube_post("navigation/resolve_url", {"url": u, "context": ctx})
            bid = res.get("endpoint", {}).get("browseEndpoint", {}).get("browseId", "")
        except Exception:
            return ("", [])
    if not bid:
        return ("", [])

    vids: list[str] = []
    seen: set[str] = set()
    used_tokens: set[str] = set()
    continuation: str | None = None

    for page_idx in range(max_pages):
        try:
            if page_idx == 0:
                data = yt_innertube_post(
                    "browse",
                    {"browseId": bid, "params": "EgZ2aWRlb3PyBgQKAjoA", "context": ctx},
                )
            else:
                if not continuation:
                    break
                data = yt_innertube_post("browse", {"continuation": continuation, "context": ctx})
        except Exception:
            break

        if hints_out is not None:
            extract_browse_video_hints(data, hints_out)

        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        new_ids = re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', text)
        added = 0
        for vid in new_ids:
            if vid not in seen:
                seen.add(vid)
                vids.append(vid)
                added += 1

        next_tok = None
        for tok in extract_continuation_tokens(data):
            if tok not in used_tokens:
                next_tok = tok
                used_tokens.add(tok)
                break
        continuation = next_tok if (next_tok and (page_idx == 0 or added > 0)) else None
        if not continuation:
            break
        time.sleep(0.1)

    return (bid, vids)


def classify_akatsuki_music(title: str, duration: int) -> str | None:
    """
    判断晓组织独立频道视频是否为音乐作品（原创/翻唱），排除公告、杂谈、直播、ASMR 与超短预告。
    返回 "original" | "cover" | None。
    """
    if not title or (duration and (duration < 55 or duration > 660)):
        return None
    t = title.strip()
    tl = t.lower()

    # 仅硬性排除明确的预告/切片/非音乐视频（不误杀歌名如「カウントダウンラブ」）
    hard_exclude = (
        "teaser", "trailer", "preview", "short ver", "クロスフェード", "crossfade",
        "digest", "ダイジェスト", "お知らせ", "告知", "お披露目", "初配信", "debut",
        "asmr", "切り抜き", "clip", "making", "メイキング", "unboxing", "vlog",
        "歌枠", "karaoke", "stream", "live archive", "reaction", "解説", "紹介",
        "グッズ", "merch", "ラジオ", "radio", "ゲーム", "gameplay", "雑談", "talk",
        "q&a", "質問", "お悩み",
    )
    if any(k in tl for k in hard_exclude):
        return None

    is_cover_kw = any(
        k in tl
        for k in (
            "歌ってみた", "歌ってみ", "うたってみた", "歌って踊ってみた",
            "cover", "covered", "翻唱", "合唱", "1chorus", "【ver.",
        )
    )
    is_orig_kw = any(
        k in tl
        for k in (
            "オリジナル曲", "オリジナルソング", "オリジナル", "original song", "original mv",
            "original", "1st single", "2nd single", "3rd single", "theme song", "official music video",
            "official mv", "music video", "【mv】", "[mv]", "(mv)", " mv", "mv】", "mv/",
            "【official】", "[official]", "(official)", "（official）",
            "full ver", "テーマソング", "イメージソング", "主題歌", "saba / saba",
        )
    )
    has_mv_bracket = bool(re.search(r"[\[【\(]\s*(?:mv|music video|song|オリジナル|歌ってみた|cover|official)\s*[\]】\)]", tl))

    if is_cover_kw:
        return "cover"
    if is_orig_kw or has_mv_bracket:
        return "original"
    return None


def extract_member_youtube_channel(member_id: str, wikitext: str) -> tuple[str, str]:
    """从成员 Wiki 页面顶部 Infobox 提取其精确的官方 YouTube (handle, channelId)。"""
    if member_id in FALLBACK_MEMBER_CHANNELS:
        return ("", FALLBACK_MEMBER_CHANNELS[member_id])
    head = wikitext[:5000]
    m_field = re.search(r"\|\s*youtube\s*=\s*([^\n]+)", head, flags=re.I)
    search_zone = m_field.group(1) if m_field else head
    cid_m = re.search(r"(UC[A-Za-z0-9_-]{22})", search_zone)
    if cid_m:
        return ("", cid_m.group(1))
    h_m = re.search(r"youtube\.com/(@[A-Za-z0-9_.\-%]+)", search_zone)
    if h_m:
        return (urllib.parse.unquote(h_m.group(1)), "")
    cid_m2 = re.search(r"youtube\.com/channel/(UC[A-Za-z0-9_-]{22})", head)
    if cid_m2:
        return ("", cid_m2.group(1))
    return ("", "")


def classify_holo_yt_music(title: str, duration: int, is_official_group: bool = False) -> str | None:
    """
    识别从 Hololive 成员/官方 YouTube 频道 Videos 标签页直接扫出的音乐视频（补齐 Wiki 漏收录的新旧曲目）。
    返回 "original" | "cover" | None。
    """
    if not title or (duration and (duration < 55 or duration > 660)):
        return None
    t = title.strip()
    tl = t.lower()

    # 严格排除非音乐视频（HoloGra、小剧场、公告、预告、混剪、歌枠切片、游戏等）
    exclude_kws = (
        "ホロぐら", "hologra", "holo graffiti", "アニメ】", "short anime",
        "teaser", "trailer", "preview", "ティザー", "予告", "クロスフェード", "crossfade", "xfd",
        "digest", "ダイジェスト", "お知らせ", "告知", "お披露目", "初配信", "debut",
        "asmr", "切り抜き", "clip", "making", "メイキング", "behind the scenes",
        "unboxing", "vlog", "歌枠", "karaoke", "watchalong", "reaction", "解説", "紹介",
        "グッズ", "merch", "countdown", "カウントダウン", "ラジオ", "radio", "talk", "雑談",
        "gameplay", "minecraft", "apex", "valorant", "holocure", "live archive",
        "dance practice", "踊ってみた", "choreography", "shorts", "cm】", "【cm", "webcm",
        "pv】", "【pv", "プロモーション", "promotion", "interview", "インタビュー",
        "message", "メッセージ", "thank you", "ありがとう", "birthday", "anniversary",
        "tribute", "episode", "ep.", "part ", "vol.", "まとめ", "総集編", "振り返り",
    )
    # 注意：很多歌会在生日/周年纪念发，只要明确含 MV/歌ってみた/Cover/Original Song 就不因 birthday/anniversary 被误杀
    strong_music_cover = any(
        k in tl
        for k in (
            "歌ってみた", "歌ってみ", "うたってみた", "歌って踊ってみた", "covered by",
            "(cover", "（cover", "cover)", "cover）", "/cover", "／cover",
            "【cover", "[cover", " cover", "cover】", "cover/", "cover ver", "翻唱",
            "合唱", "singing cover", "english cover", "japanese cover", "indonesian cover",
            "piano ver", "acoustic cover", "rock cover", "metal cover", "1chorus",
        )
    )
    strong_music_orig = any(
        k in tl
        for k in (
            "オリジナル曲", "オリジナルソング", "オリジナル楽曲", "オリジナルmv", "original song", "original mv",
            "original anime mv", "official music video", "official mv", "【mv】", "[mv]",
            "(mv)", "】mv", "）mv", "【original", "[original", "(original)", "（original）", "music video",
            "1st single", "2nd single", "3rd single", "theme song", "テーマソング",
            "イメージソング", "主題歌", "(official)", "（official）", "【official】", "[official]",
            "【オリジナル】", "【オリジナル曲】", " full mv", "【full mv】", "[full mv]",
            "3d mv", "anime mv", "animated mv", "ライブ映像", "band live ver", "アカペラ",
        )
    )
    if not (strong_music_cover or strong_music_orig):
        # 检查次级音乐特征（如 "歌 / 成员" + 音频/曲目词）
        if is_official_group:
            return None
        if any(k in tl for k in exclude_kws):
            return None
        if any(k in tl for k in (" mv", "mv】", "mv)", "single", "song", "ソング", "メドレー", "medley", "full ver")):
            return "original"
        return None

    # 即使命中强关键词，仍排除明确预告/交叉试听/小剧场（注意不误杀「歌って踊ってみた」）
    hard_exclude = (
        "teaser", "trailer", "preview", "ティザー", "予告", "クロスフェード", "crossfade",
        "xfd", "digest", "ダイジェスト", "ホロぐら", "hologra", "short ver", "making",
        "メイキング", "behind the scenes", "dance practice", "歌枠", "karaoke",
        "reaction", "切り抜き", "clip",
    )
    if any(k in tl for k in hard_exclude):
        return None
    if "踊ってみた" in tl and "歌って踊ってみた" not in tl:
        return None

    if strong_music_cover:
        return "cover"
    return "original"


def get_channel_music_playlists(channel_id: str) -> list[tuple[str, str, str]]:
    """
    扫描频道的 Playlists 标签页，识别主播亲自整理的官方音乐歌单（原创曲 / 翻唱曲 / 参加乐曲 / 歌动画等）。
    返回 [(playlistId, playlistTitle, hintType)]，其中 hintType 为 "cover" | "original" | "mixed"。
    """
    ctx = {"client": {"clientName": "WEB", "clientVersion": "2.20250401.01.00", "hl": "en", "gl": "US"}}
    try:
        br = yt_innertube_post(
            "browse",
            {"browseId": channel_id, "params": "EglwbGF5bGlzdHPyBgQKAkIA", "context": ctx},
        )
    except Exception:
        return []

    raw_pls: list[tuple[str, str]] = []
    seen: set[str] = set()

    def walk(o: Any) -> None:
        if isinstance(o, dict):
            if "gridPlaylistRenderer" in o:
                g = o["gridPlaylistRenderer"]
                pid = g.get("playlistId", "")
                t = "".join(r.get("text", "") for r in g.get("title", {}).get("runs", [])) or g.get("title", {}).get("simpleText", "")
                if pid and pid not in seen:
                    seen.add(pid)
                    raw_pls.append((pid, t))
            if "lockupViewModel" in o:
                lv = o["lockupViewModel"]
                pid = lv.get("contentId", "")
                if pid.startswith("PL") and pid not in seen:
                    t = lv.get("metadata", {}).get("lockupMetadataViewModel", {}).get("title", {}).get("content", "")
                    seen.add(pid)
                    raw_pls.append((pid, t))
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(br)

    # 仅保留音乐类播放列表，严格排除游戏/歌枠/动画/3D整场/广播/短视频歌单
    exclude_pl = re.compile(
        r"歌枠|karaoke|singing stream|stream|3d\s*live|live\s*archive|shorts|ショート|ゲーム|game|雑談|talk|asmr|切り抜き|clip|animation|アニメ|漫画|radio|ラジオ|music\s*space|rhythm\s*game|minecraft|dance|踊って|お知らせ|告知|コラボ配信|コラボ(?!.*(?:歌|曲|cover|mv|music))",
        flags=re.I,
    )
    include_pl = re.compile(
        r"オリジナル|オリ曲|original|歌ってみた|うたってみた|カバー|cover|music\s*video|\bmv\b|song|音楽|楽曲|歌動画|うた動画|歌(?![枠い])|single|album|discography|midnight\s*grand\s*orchestra|music(?!\s*space)",
        flags=re.I,
    )

    music_pls: list[tuple[str, str, str]] = []
    for pid, title in raw_pls:
        if not title or exclude_pl.search(title):
            continue
        if not include_pl.search(title):
            continue
        tl = title.lower()
        if re.search(r"カバー|cover|歌ってみた|うたってみた", tl):
            hint = "cover"
        elif re.search(r"オリジナル|オリ曲|original|midnight\s*grand\s*orchestra", tl):
            hint = "original"
        else:
            hint = "mixed"
        music_pls.append((pid, title, hint))
    return music_pls


def fetch_playlist_video_ids(
    playlist_id: str,
    max_pages: int = 6,
    hints_out: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
    """拉取单个 YouTube 播放列表内的全部视频 ID（支持超过 100 首的分页与标题/时长提示）。"""
    ctx = {"client": {"clientName": "WEB", "clientVersion": "2.20260401.01.00", "hl": "en", "gl": "US"}}
    vids: list[str] = []
    seen: set[str] = set()
    used_tokens: set[str] = set()
    continuation: str | None = None

    for page_idx in range(max_pages):
        try:
            if page_idx == 0:
                data = yt_innertube_post("browse", {"browseId": "VL" + playlist_id, "context": ctx})
            else:
                if not continuation:
                    break
                data = yt_innertube_post("browse", {"continuation": continuation, "context": ctx})
        except Exception:
            break

        if hints_out is not None:
            extract_browse_video_hints(data, hints_out)

        text = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        added = 0
        for vid in re.findall(r'"videoId":"([A-Za-z0-9_-]{11})"', text):
            if vid not in seen:
                seen.add(vid)
                vids.append(vid)
                added += 1

        next_tok = None
        for tok in extract_continuation_tokens(data):
            if tok not in used_tokens:
                next_tok = tok
                used_tokens.add(tok)
                break
        continuation = next_tok if (next_tok and (page_idx == 0 or added > 0)) else None
        if not continuation:
            break
    return vids


def scan_holo_youtube_channels(
    members: dict[str, dict[str, Any]],
    member_pages: dict[str, str],
    existing_songs: dict[str, dict[str, Any]],
    lookup: dict[str, str],
    cache: dict[str, dict[str, Any]],
    workers: int,
    refresh_views: bool,
    ttl_sec: float,
) -> list[dict[str, Any]]:
    """
    第二引擎：直接并发扫描全部 77 位 Hololive 成员官方 YouTube 频道 + 6 大官方总频道的 Videos 标签页，
    把 Hololive Wiki 未收录或滞后的原创/翻唱 MV 全部补抓进主曲库。
    """
    print("[3.5/4] 启动三引擎复核：并发直扫全部 77 位成员 + 6 大官方 YouTube 频道（Videos + 官方音乐 Playlists）...", flush=True)
    targets: list[tuple[str | None, str, str]] = []  # (member_id_or_None, handle, channelId)
    for mid, m in members.items():
        h, cid = extract_member_youtube_channel(mid, member_pages.get(m["wikiTitle"], ""))
        if h or cid:
            targets.append((mid, h, cid))
    for h, cid in OFFICIAL_GROUP_HANDLES:
        targets.append((None, h, cid))

    # 并发扫所有频道 Videos 列表 + 官方音乐 Playlists（同步收集列表自带的标题与时长，供预过滤）
    scanned_video_count = 0
    scanned_playlist_count = 0
    new_vids_meta: dict[str, dict[str, Any]] = {}
    browse_hints: dict[str, dict[str, Any]] = {}
    hints_lock = threading.Lock()

    def scan_one(item: tuple[str | None, str, str]) -> tuple[str | None, list[str], list[tuple[str, str]]]:
        mid, h, cid = item
        local_hints: dict[str, dict[str, Any]] = {}
        resolved_cid, vids = fetch_channel_video_ids(h, cid, max_pages=CHANNEL_MAX_PAGES, hints_out=local_hints)
        pl_vids: list[tuple[str, str]] = []  # [(vid, hint)]
        if resolved_cid:
            for pid, _ptitle, hint in get_channel_music_playlists(resolved_cid):
                for pv in fetch_playlist_video_ids(pid, max_pages=PLAYLIST_MAX_PAGES, hints_out=local_hints):
                    pl_vids.append((pv, hint))
        with hints_lock:
            for k, v in local_hints.items():
                cur = browse_hints.setdefault(k, {"title": "", "duration": 0, "isMusic": False, "views": 0, "channel": "", "publishDate": ""})
                if v["title"] and not cur["title"]:
                    cur["title"] = v["title"]
                if v["duration"] and not cur["duration"]:
                    cur["duration"] = v["duration"]
                if v.get("isMusic"):
                    cur["isMusic"] = True
                if v.get("views") and not cur["views"]:
                    cur["views"] = v["views"]
                if v.get("channel") and not cur["channel"]:
                    cur["channel"] = v["channel"]
                if v.get("publishDate") and not cur["publishDate"]:
                    cur["publishDate"] = v["publishDate"]
        return (mid, vids, pl_vids)

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for mid, vids, pl_vids in ex.map(scan_one, targets):
            scanned_video_count += len(vids)
            scanned_playlist_count += len(pl_vids)
            for vid in vids:
                if vid not in existing_songs:
                    info = new_vids_meta.setdefault(vid, {"owners": [], "from_playlist": False, "pl_hints": set()})
                    if mid not in info["owners"]:
                        info["owners"].append(mid)
            for vid, hint in pl_vids:
                if vid in existing_songs:
                    # 顺便补齐已存在合作曲的参与成员归属（例如 UMISEA 曲出现在宝钟玛琳官方歌单中）
                    if mid and mid in members and mid not in existing_songs[vid]["members"]:
                        existing_songs[vid]["members"].append(mid)
                        if len(existing_songs[vid]["members"]) >= 2:
                            existing_songs[vid]["isCollab"] = True
                else:
                    info = new_vids_meta.setdefault(vid, {"owners": [], "from_playlist": False, "pl_hints": set()})
                    if mid not in info["owners"]:
                        info["owners"].append(mid)
                    info["from_playlist"] = True
                    info["pl_hints"].add(hint)

    # 先用 browse 列表自带的标题、时长与 YouTube 官方 MUSIC 徽章做精准预过滤，彻底剔除数千条杂谈/游戏/HoloGra/会员限定！
    pl_hard_exclude = (
        "teaser", "trailer", "preview", "ティザー", "予告", "クロスフェード", "crossfade",
        "xfd", "digest", "ダイジェスト", "making", "メイキング", "歌枠", "karaoke",
        "お知らせ", "告知", "short ver", "cm】", "【cm", "宝くじ", "コラボ配信",
        "ホロぐら", "hologra", "切り抜き", "clip", "asmr", "雑談", "talk",
        "メン限", "メンバー限定", "members only", "member only", "instrumental",
    )
    filtered_candidates: dict[str, dict[str, Any]] = {}
    for vid, info in new_vids_meta.items():
        h = browse_hints.get(vid, {})
        htitle = h.get("title", "")
        hdur = int(h.get("duration") or 0)
        is_music_badge = bool(h.get("isMusic"))
        is_official_group = any(o is None for o in info["owners"])
        if hdur and (hdur < 50 or hdur > 660):
            continue
        if htitle and any(k in htitle.lower() for k in pl_hard_exclude):
            continue
        if info["from_playlist"] or is_music_badge:
            filtered_candidates[vid] = info
        elif htitle:
            if classify_holo_yt_music(htitle, hdur or 200, is_official_group=is_official_group):
                filtered_candidates[vid] = info

    candidate_vids = list(filtered_candidates.keys())
    print(
        f"      频道复核共扫出 Videos {scanned_video_count} 条 + 官方音乐歌单 {scanned_playlist_count} 条，预筛真音乐候选：{len(candidate_vids)} 个",
        flush=True,
    )

    now_ts = int(time.time())
    to_fetch = []
    instant_filled = 0
    for vid in candidate_vids:
        entry = cache.get(vid)
        has_valid_cache = bool(entry and entry.get("ok") and int(entry.get("views", 0)) > 0 and (not refresh_views) and (now_ts - int(entry.get("fetchedAt", 0)) <= ttl_sec))
        if has_valid_cache:
            continue
        if entry and not entry.get("ok") and entry.get("reason") in ("truly_unavailable", "no_views_in_next"):
            continue
        # 优先零延迟使用 browse 列表直接拿到的播放量 + 标题 + 时长（永不触发 403！）；若列表无播放量才调 next 接口
        h = browse_hints.get(vid, {})
        if not refresh_views and int(h.get("views") or 0) > 0 and h.get("title"):
            owners = filtered_candidates[vid]["owners"]
            ch_fallback = h.get("channel") or (members[owners[0]]["name"] if owners and owners[0] in members else "")
            cache[vid] = {
                "videoId": vid,
                "ok": True,
                "views": int(h["views"]),
                "ytTitle": h["title"],
                "channel": ch_fallback,
                "publishDate": h.get("publishDate", ""),
                "duration": int(h.get("duration") or 0),
                "fetchedAt": now_ts,
                "fromBrowse": True,
            }
            instant_filled += 1
        else:
            to_fetch.append(vid)

    if instant_filled:
        print(f"      从频道列表直接零延迟秒收音乐视频：{instant_filled} 首！", flush=True)

    if to_fetch:
        gentle_workers = min(workers, 6)
        print(f"      对剩余 {len(to_fetch)} 首无列表播放量的歌单曲目温和拉取精准播放量（{gentle_workers} 并发，防 403）...", flush=True)
        done = 0
        ok_n = 0
        t0 = time.time()
        lock = threading.Lock()
        with concurrent.futures.ThreadPoolExecutor(max_workers=gentle_workers) as ex:
            fmap = {
                ex.submit(fetch_youtube_video_meta, vid, int(browse_hints.get(vid, {}).get("duration") or 0)): vid
                for vid in to_fetch
            }
            for fut in concurrent.futures.as_completed(fmap):
                vid = fmap[fut]
                meta = fut.result()
                with lock:
                    cache[vid] = meta
                    done += 1
                    if meta.get("ok"):
                        ok_n += 1
                    if done % 50 == 0 or done == len(to_fetch):
                        rate = done / max(time.time() - t0, 0.1)
                        print(f"      歌单补全进度 {done}/{len(to_fetch)} ({done*100/len(to_fetch):.1f}%) | 成功 {ok_n} | 速度 {rate:.1f}/s", flush=True)
                        tmp = CACHE_PATH.with_suffix(".tmp")
                        tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                        tmp.replace(CACHE_PATH)

    added_records: list[dict[str, Any]] = []
    group_kw_pat = re.compile(
        r"全員|合唱|×|\bfeat\.?|\bft\.?|\bwith\s+[A-Za-z]|hololive\s*(?:jp|en|id|dev_is|all|summer|idol)|期生|gamers|holox|regloss|flow glow|myth|council|promise|advent|justice|umisea|micomet|startend|soraz|blue journey|negi☆u|shiranui|holo\*?27|\d+人で|midnight\s*grand\s*orchestra",
        flags=re.I,
    )

    for vid, info in filtered_candidates.items():
        yt = cache.get(vid)
        if not yt or not yt.get("ok") or int(yt.get("views", 0)) <= 0:
            continue
        h = browse_hints.get(vid, {})
        yt_title = yt.get("ytTitle", "") or h.get("title", "")
        tl = yt_title.lower()
        dur = int(yt.get("duration") or h.get("duration") or 0)
        if dur and not yt.get("duration"):
            yt["duration"] = dur
        is_music_badge = bool(h.get("isMusic"))
        owners = info["owners"]
        is_official_group = any(o is None for o in owners)

        # 来自主播亲手整理的官方音乐歌单或 YouTube 官方 MUSIC 音符徽章：高置信度放行
        song_type: str | None = None
        if info["from_playlist"] or is_music_badge:
            if (dur == 0 or (50 <= dur <= 660)) and not any(k in tl for k in pl_hard_exclude):
                hints = info["pl_hints"]
                if any(k in tl for k in ("歌ってみた", "うたってみた", "cover", "covered", "カバー", "合唱")):
                    song_type = "cover"
                elif any(k in tl for k in ("オリジナル", "original", "official music video", "official mv", "(official)", "（official）")):
                    song_type = "original"
                elif "cover" in hints and "original" not in hints:
                    song_type = "cover"
                elif "original" in hints and "cover" not in hints:
                    song_type = "original"
                else:
                    song_type = classify_holo_yt_music(yt_title, dur or 200, is_official_group=False) or "original"
        else:
            song_type = classify_holo_yt_music(yt_title, dur or 200, is_official_group=is_official_group)

        if not song_type:
            continue

        song_members = [o for o in owners if o and o in members]
        for mm in extract_mentioned_members(yt_title, lookup):
            if mm not in song_members:
                song_members.append(mm)

        is_collab = len(song_members) >= 2 or (len(song_members) == 0)
        # 注意：单人曲即使被 @hololive 官方歌单收藏、或由外部制作人编曲，仍严格算个人作品！
        # 最终的合作判定统一在 Step 4 由 is_true_multi_vocal_collab 做全库一致性裁决。

        added_records.append(
            {
                "videoId": vid,
                "title": yt_title,
                "type": song_type,
                "isCollab": is_collab,
                "members": song_members,
                "collabNote": ("合作原创" if song_type == "original" else "合作翻唱") if is_collab else "",
                "releaseDate": yt.get("publishDate", ""),
                "source": "yt_playlist_scan" if info["from_playlist"] else "yt_channel_scan",
            }
        )

    print(f"      三引擎复核成功新增音乐作品：{len(added_records)} 首！", flush=True)
    return added_records


def fetch_akatsuki_dataset(
    cache: dict[str, dict[str, Any]],
    workers: int,
    refresh_views: bool,
    ttl_sec: float,
) -> dict[str, Any]:
    """独立抓取晓组织成员公开频道的音乐作品（严格不混入 Hololive 总榜）。"""
    print("\n[晓组织] 正在扫描独立频道公开音乐作品...", flush=True)
    member_vids: list[tuple[dict[str, str], list[str]]] = []
    all_vids_set: set[str] = set()
    all_vids_order: list[str] = []

    ak_hints: dict[str, dict[str, Any]] = {}
    for m in AKATSUKI_MEMBERS:
        bid, vids = fetch_channel_video_ids(m["handle"], m["channelId"], max_pages=CHANNEL_MAX_PAGES, hints_out=ak_hints)
        if bid and not m["channelId"]:
            m["channelId"] = bid
        # 同步扫描晓组织频道官方音乐 Playlists（收集其参与发在别人频道的翻唱/原创曲）
        pl_extra = 0
        if bid:
            vset = set(vids)
            for pid, _ptitle, _hint in get_channel_music_playlists(bid):
                for pv in fetch_playlist_video_ids(pid, max_pages=PLAYLIST_MAX_PAGES, hints_out=ak_hints):
                    if pv not in vset:
                        vset.add(pv)
                        vids.append(pv)
                        pl_extra += 1
        print(f"      {m['name']} ({m['handle']}): 扫描视频 {len(vids)} 个（含歌单补充 {pl_extra} 个）", flush=True)
        member_vids.append((m, vids))
        for vid in vids:
            if vid not in all_vids_set:
                all_vids_set.add(vid)
                all_vids_order.append(vid)

    now_ts = int(time.time())
    to_fetch = []
    for vid in all_vids_order:
        h = ak_hints.get(vid, {})
        # 只拉取已有标题命中音乐特征或无标题提示的视频，加速扫描
        if h.get("title") and not classify_akatsuki_music(h["title"], h.get("duration") or 200):
            continue
        entry = cache.get(vid)
        if (
            refresh_views
            or not entry
            or (entry.get("ok") and now_ts - int(entry.get("fetchedAt", 0)) > ttl_sec)
            or (not entry.get("ok") and entry.get("reason") != "truly_unavailable")
        ):
            to_fetch.append(vid)

    if to_fetch:
        gentle_w = min(workers, 6)
        print(f"      温和拉取晓组织音乐视频详情：{len(to_fetch)} 个（{gentle_w} 并发）...", flush=True)
        with concurrent.futures.ThreadPoolExecutor(max_workers=gentle_w) as ex:
            fmap = {
                ex.submit(fetch_youtube_video_meta, vid, int(ak_hints.get(vid, {}).get("duration") or 0)): vid
                for vid in to_fetch
            }
            for fut in concurrent.futures.as_completed(fmap):
                vid = fmap[fut]
                meta = fut.result()
                if not meta.get("ok") and int(ak_hints.get(vid, {}).get("views") or 0) > 0:
                    h = ak_hints[vid]
                    meta = {
                        "videoId": vid,
                        "ok": True,
                        "views": int(h["views"]),
                        "ytTitle": h.get("title", ""),
                        "channel": h.get("channel", ""),
                        "publishDate": h.get("publishDate", ""),
                        "duration": int(h.get("duration") or 0),
                        "fetchedAt": now_ts,
                        "fromBrowse": True,
                    }
                cache[vid] = meta

    ak_songs_map: dict[str, dict[str, Any]] = {}
    for m, vids in member_vids:
        for vid in vids:
            yt = cache.get(vid)
            if not yt or not yt.get("ok") or int(yt.get("views", 0)) <= 0:
                continue
            song_type = classify_akatsuki_music(yt.get("ytTitle", ""), int(yt.get("duration", 0)))
            if not song_type:
                continue
            if vid not in ak_songs_map:
                ak_songs_map[vid] = {
                    "id": vid,
                    "title": yt.get("ytTitle", vid),
                    "ytTitle": yt.get("ytTitle", ""),
                    "type": song_type,
                    "memberId": m["id"],
                    "memberName": m["name"],
                    "views": int(yt["views"]),
                    "publishDate": yt.get("publishDate", ""),
                    "channel": yt.get("channel", ""),
                    "duration": int(yt.get("duration", 0)),
                }

    ak_songs = sorted(ak_songs_map.values(), key=lambda x: (-x["views"], x["publishDate"], x["id"]))

    ak_members_out = []
    for m in AKATSUKI_MEMBERS:
        ms = [s for s in ak_songs if s["memberId"] == m["id"]]
        ak_members_out.append(
            {
                "id": m["id"],
                "name": m["name"],
                "zhName": m["zhName"],
                "emoji": m["emoji"],
                "handle": m["handle"],
                "channelUrl": f"https://www.youtube.com/{m['handle']}",
                "songCount": len(ms),
                "originalCount": sum(1 for s in ms if s["type"] == "original"),
                "coverCount": sum(1 for s in ms if s["type"] == "cover"),
                "totalViews": sum(s["views"] for s in ms),
            }
        )
    ak_members_out.sort(key=lambda x: (-x["totalViews"], -x["songCount"], x["name"]))

    orig_c = sum(1 for s in ak_songs if s["type"] == "original")
    cov_c = sum(1 for s in ak_songs if s["type"] == "cover")
    tot_v = sum(s["views"] for s in ak_songs)
    print(
        f"[晓组织] 收录完成：{len(ak_songs)} 首音乐作品（原创 {orig_c} / 翻唱 {cov_c}），累计播放 {tot_v:,}",
        flush=True,
    )
    return {
        "stats": {
            "totalSongs": len(ak_songs),
            "originalSongs": orig_c,
            "coverSongs": cov_c,
            "totalViews": tot_v,
            "memberCount": len(ak_members_out),
        },
        "members": ak_members_out,
        "songs": ak_songs,
    }


def is_true_multi_vocal_collab(
    song: dict[str, Any],
    yt_title: str,
    channel: str,
    members: dict[str, dict[str, Any]],
) -> bool:
    """
    严格按「多人演唱才是合作作品；单 Vocal（无论制作人是谁、是否被官方歌单收录）均算个人作品」规则判定：
    1. 关联到 >= 2 位 Hololive 成员 -> True（多人合作）
    2. 无单一 Hololive 成员归属（如官方大合唱、全体企划） -> True
    3. 标题明确标注多人团体/多人合唱（如 全員、X人で、合唱、UMISEA、Startend、ReGLOSS、FLOW GLOW 等） -> True
    4. 仅 1 位 Hololive 成员且非上述多人团体/多人合唱 -> False（严格归为个人作品！）
    """
    m_list = [m for m in song.get("members", []) if m in members]
    if len(m_list) >= 2:
        return True
    if len(m_list) == 0:
        return True

    # 仅剩 len(m_list) == 1 的情况：默认是单人作品！
    # 只有在明确属于“多人团体/全员大合唱/多歌手双人合唱”时，才保留为合作作品
    t = f"{song.get('title', '')} {yt_title}".strip()
    # 先剥离所有 #hashtag（如 #holoMyth、#holoX）及括号内制作人/企划/分部尾缀（如 (Prod. TeddyLoid x MATZ)、（hololive × HoneyWorks）、【ホロライブ x DECO*27】）
    t_no_tags = re.sub(r"#[^\s#【】\[\]\(\)（）]+", "", t)
    t_no_tags = re.sub(
        r"[\[【\(（]\s*(?:hololive|ホロライブ|regloss|flow\s*glow|holox|gamers|hololive\s*en|hololive\s*id|holo\*?27|prod\.?|produced\s*by)[^\]】\)）]*[\]】\)）]",
        "",
        t_no_tags,
        flags=re.I,
    )
    t_no_tags = re.sub(r"\bR\s*x\s*R\s*x\s*R\b|Gimme\s*[×x]\s*Gimme|W/X/Y|SPY\s*[×x]\s*FAMILY|HUNTER\s*[×x]\s*HUNTER", "", t_no_tags, flags=re.I)
    tl = t_no_tags.lower()

    # 1. 明确的多人团体 / 全员大合唱标识（只对去除 hashtag 与分部尾缀后的正文生效）
    multi_group_pat = re.compile(
        r"全員|(?<!\d)[2-9]\d*人で|合唱|hoshimatic\s*project|umisea|micomet|startend|soraz|"
        r"blue\s*journey|negi☆u|shiranui\s*kensetsu|しらけん|いろはにほへっと|あやふぶみ|"
        r"hololive\s*idol\s*project|hololive\s*summer|can\s*you\s*do\s*the\s*hololive|ホロライブ言えるかな|"
        r"shiny\s*smily\s*story|our\s*bright\s*parade|dreaming\s*days|prism\s*melody|おちゃめ機能|"
        r"ほろふぁいぶ|weatherplanet",
        flags=re.I,
    )
    if multi_group_pat.search(t_no_tags):
        return True

    # 2. 与外社歌手的明确双人/多人合唱翻唱（如「星街すいせい×葛葉」「戌亥とこ × 星街すいせい」「96猫＆百鬼あやめ」）
    #    严格排除纯制作人/编曲人合作及歌名自带 ×（如 Gimme×Gimme），绝不因片假名中点「・」或「/4K」误判！
    producer_kws = (
        "taku inoue", "maisondes", "deco*27", "syudou", "sasakure", "giga", "teddyloid",
        "midnight grand orchestra", "natori", "なとり", "ayase", "kanaria", "pinocchiop",
        "ピノキオピー", "ツミキ", "なきそ", "すりぃ", "じん", "jin", "kemu", "horie", "堀江晶太",
        "hachioji", "八王子p", "ナユタン星人", "キノシタ", "iosys", "まふまふ", "honeyworks",
        "夏代孝明", "camellia", "かめりあ", "ナナヲアカリ", "zutomayo", "ずっと真夜中でいいのに",
        "boogey voxx", "エンターグラム", "るるどらいおん",
    )
    ch_low = (channel or "").lower()
    if song.get("type") == "cover":
        if any(p in tl or p in ch_low for p in producer_kws):
            return False
        no_song_x = re.sub(r"gimme\s*[×x]\s*gimme|w/x/y|spy\s*[×x]\s*family", "", tl, flags=re.I)
        # 仅当标题中明确有「人名 × 人名」或「人名 ＆ 人名」（如 星街すいせい×葛葉、96猫＆百鬼あやめ）才视为跨社双人合唱
        if re.search(r"[^\s/]\s*[×＆]\s*[^\s/]", no_song_x):
            return True

    return False


def refine_collab_by_yt_meta(
    song: dict[str, Any],
    yt: dict[str, Any],
    lookup: dict[str, str],
    members: dict[str, dict[str, Any]] | None = None,
) -> None:
    """结合 YouTube 官方标题与频道名对成员归属与合作作品做精准校验（严格遵守单 Vocal 算个人作品）。"""
    yt_title = yt.get("ytTitle", "") or ""
    channel = yt.get("channel", "") or ""

    # 1. 从 YouTube 标题中补全识别所有参与的 Hololive 成员（含日文名/英文名）
    if yt_title:
        title_members = extract_mentioned_members(yt_title, lookup)
        for m in title_members:
            if m not in song["members"]:
                song["members"].append(m)

    # 2. 按严格规则重新判定 isCollab（只有多位演唱者/团体大合唱才标合作，单 Vocal 个人曲一律归个人！）
    if members is not None:
        song["isCollab"] = is_true_multi_vocal_collab(song, yt_title, channel, members)
    else:
        song["isCollab"] = len(song["members"]) != 1

    song["collabNote"] = ("合作原创" if song["type"] == "original" else "合作翻唱") if song["isCollab"] else ""


def is_likely_mislinked_original_mv(
    song: dict[str, Any],
    yt: dict[str, Any],
    known_holo_channels: set[str],
    members: dict[str, dict[str, Any]],
) -> bool:
    """
    过滤极少数 Wiki 编辑在 Cover box 的 Main Link 中误贴了“原曲作者官方 MV”的脏条目。
    仅检查翻唱曲（type == 'cover'）：若频道不属于 Hololive 体系且标题不含翻唱/Hololive/成员特征，则判定为误贴原曲。
    """
    if song["type"] != "cover":
        return False
    ch = (yt.get("channel") or "").strip()
    ch_low = ch.lower()
    yt_title = (yt.get("ytTitle") or "").strip()
    t_low = yt_title.lower()

    if ch in known_holo_channels or ch in OFFICIAL_GROUP_CHANNELS:
        return False
    if any(
        kw in ch_low
        for kw in ("hololive", "ホロライブ", "ch.", "dev_is", "regloss", "flow glow", "suisei", "azki", "irys", "fuwamoco", "calliope", "gura", "marine", "pekora", "miko", "fubuki", "aqua", "towa", "watame", "kanata", "sora", "okayu", "korone", "subaru", "mio", "ayame", "shion", "choco", "flare", "noel", "lamy", "nene", "botan", "polka", "matsuri", "laplus", "lui", "koyori", "chloe", "iroha", "kobo", "moona", "risu", "iofi", "ollie", "anya", "reine", "zeta", "kaela", "kiara", "ina", "amelia", "fauna", "kronii", "mumei", "baelz", "shiori", "bijou", "nerissa", "elizabeth", "gigi", "cecilia", "raora", "roboco", "haachama", "haato", "akirose", "aki ", "mel ", "rushia", "coco ", "luna ", "aloe", "sana ", "raden", "kanade", "ririka", "hajime", "ao ", "riona", "niko ", "su ", "chihaya", "vivi ")
    ):
        return False
    # 标题带明显翻唱 / 合唱 / hololive 标识则放行（例如发在外社合作 VTuber 频道上的合唱翻唱）
    if any(kw in t_low for kw in ("cover", "歌ってみた", "歌ってみ", "hololive", "ホロライブ", "合唱", "covered", "翻唱", "コラボ")):
        return False
    # 标题中含相关成员名字的任意词段则放行
    for mid in song.get("members", []):
        m = members.get(mid)
        if not m:
            continue
        for token in re.split(r"[\s\-']+ ", m["name"].lower()):
            if len(token) >= 4 and token in t_low:
                return False
        for token in m["name"].lower().split():
            if len(token) >= 4 and token in t_low:
                return False
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="抓取 Hololive 女生组全部音乐作品及 YouTube 实时播放量")
    parser.add_argument("--workers", type=int, default=20, help="YouTube 并发抓取线程数（默认 20）")
    parser.add_argument("--refresh-views", action="store_true", help="忽略已有缓存，重新拉取全部视频最新播放量")
    parser.add_argument("--cache-ttl-hours", type=float, default=24.0, help="缓存有效期（小时，默认 24）")
    parser.add_argument("--limit", type=int, default=0, help="仅测试抓取前 N 个视频（0 表示全量）")
    parser.add_argument("--akatsuki-only", action="store_true", help="仅刷新晓组织模块，复用已有 songs.json 主榜单")
    parser.add_argument("--max-pages", type=int, default=12, help="每个频道 Videos 标签最大翻页数（默认 12，0 表示翻到底）")
    args = parser.parse_args()

    global CHANNEL_MAX_PAGES, PLAYLIST_MAX_PAGES
    if args.max_pages == 0:
        CHANNEL_MAX_PAGES = 500
        PLAYLIST_MAX_PAGES = 100
    else:
        CHANNEL_MAX_PAGES = max(1, args.max_pages)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[1/4] 初始化完成，代理设置：{PROXY_URL or '直连'}", flush=True)

    if args.akatsuki_only and OUTPUT_PATH.exists():
        cache: dict[str, dict[str, Any]] = {}
        if CACHE_PATH.exists():
            try:
                cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            except Exception:
                cache = {}
        payload = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
        ttl_sec = args.cache_ttl_hours * 3600
        payload["akatsuki"] = fetch_akatsuki_dataset(cache, args.workers, args.refresh_views, ttl_sec)
        payload["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        tmp = CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        tmp.replace(CACHE_PATH)
        json_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        OUTPUT_PATH.write_text(json_text, encoding="utf-8")
        safe_js = json_text.replace("</", "<\\/")
        (DATA_DIR / "songs.js").write_text(f"window.__HOLO_MUSIC_DATA__={safe_js};\n", encoding="utf-8")
        print(f"完成！已仅更新晓组织模块并写入 {OUTPUT_PATH} & songs.js", flush=True)
        for idx, s in enumerate(payload["akatsuki"]["songs"][:15], 1):
            kind = "原创" if s["type"] == "original" else "翻唱"
            print(f"   {idx:2d}. {s['views']:>11,} | {kind} | {s['memberName']} | {s['title'][:45]}")
        return

    # Step 1: 拉取 Members 与 List of Hololive Original Songs
    print("[2/4] 正在从 hololive.wiki 拉取全成员名单与原创曲总表...", flush=True)
    base_pages = fetch_wiki_pages(["Members", "List of Hololive Original Songs"])
    members = parse_members(base_pages.get("Members", ""))
    lookup = build_member_lookup(members)
    print(f"      已识别 Hololive 女生组成员：{len(members)} 位（JP/DEV_IS/ID/EN，含已毕业）", flush=True)

    raw_records = parse_original_songs_list(
        base_pages.get("List of Hololive Original Songs", ""), members, lookup
    )
    print(f"      从原创总表提取原始条目：{len(raw_records)} 条", flush=True)

    # Step 2: 批量拉取所有成员个人 Wiki 页面（获取全部翻唱曲 + 补充原创曲）
    member_titles = [m["wikiTitle"] for m in members.values()]
    print(f"[3/4] 正在批量拉取 {len(member_titles)} 位成员的 Wiki 音乐档案...", flush=True)
    member_pages = fetch_wiki_pages(member_titles)
    member_rec_count = 0
    for mid, m in members.items():
        wtxt = member_pages.get(m["wikiTitle"], "")
        recs = parse_member_page(mid, wtxt, lookup)
        raw_records.extend(recs)
        member_rec_count += len(recs)
    print(f"      从成员个人页提取条目：{member_rec_count} 条", flush=True)

    songs_map = merge_song_records(raw_records, members)
    all_vids = list(songs_map.keys())
    print(f"      去重后共有独立 YouTube 音乐视频：{len(all_vids)} 个", flush=True)

    if args.limit > 0:
        all_vids = all_vids[: args.limit]
        print(f"      [测试模式] 仅抓取前 {len(all_vids)} 个视频", flush=True)

    # Step 3: 读取缓存并并发抓取 YouTube 精确播放量
    cache: dict[str, dict[str, Any]] = {}
    if CACHE_PATH.exists():
        try:
            cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    now_ts = int(time.time())
    ttl_sec = args.cache_ttl_hours * 3600
    to_fetch: list[str] = []
    # 同样对 main() 中 Wiki 候选的旧 unavailable 缓存用 next 接口重试（只跳过 truly_unavailable）
    for vid in all_vids:
        entry = cache.get(vid)
        if (
            args.refresh_views
            or not entry
            or (entry.get("ok") and now_ts - int(entry.get("fetchedAt", 0)) > ttl_sec)
            or (not entry.get("ok") and entry.get("reason") != "truly_unavailable")
        ):
            to_fetch.append(vid)

    print(
        f"[4/4] 开始抓取 YouTube 播放量：总计 {len(all_vids)}，命中缓存 {len(all_vids) - len(to_fetch)}，本次需拉取 {len(to_fetch)}（{args.workers} 并发）...",
        flush=True,
    )

    lock = threading.Lock()
    done_cnt = 0
    ok_cnt = 0
    t0 = time.time()

    def save_cache() -> None:
        tmp = CACHE_PATH.with_suffix(".tmp")
        tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
        tmp.replace(CACHE_PATH)

    if to_fetch:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            future_map = {ex.submit(fetch_youtube_video_meta, vid): vid for vid in to_fetch}
            for fut in concurrent.futures.as_completed(future_map):
                vid = future_map[fut]
                meta = fut.result()
                with lock:
                    cache[vid] = meta
                    done_cnt += 1
                    if meta.get("ok"):
                        ok_cnt += 1
                    if done_cnt % 150 == 0 or done_cnt == len(to_fetch):
                        elapsed = time.time() - t0
                        rate = done_cnt / max(elapsed, 0.1)
                        print(
                            f"      进度 {done_cnt}/{len(to_fetch)} ({done_cnt*100/len(to_fetch):.1f}%) | 成功 {ok_cnt} | 速度 {rate:.1f}/s",
                            flush=True,
                        )
                        save_cache()

    # Step 3.5: 双引擎补漏 — 直接扫描全员 77 官方 YouTube 频道 + 6 大官方总频道，补齐 Wiki 漏收录曲目
    yt_extra_records = scan_holo_youtube_channels(
        members=members,
        member_pages=member_pages,
        existing_songs=songs_map,
        lookup=lookup,
        cache=cache,
        workers=args.workers,
        refresh_views=args.refresh_views,
        ttl_sec=ttl_sec,
    )
    if yt_extra_records:
        raw_records.extend(yt_extra_records)
        songs_map = merge_song_records(raw_records, members)
        all_vids = list(songs_map.keys())
        save_cache()

    # Step 4: 组装最终排序后的 songs.json
    # 先根据所有单人曲统计出已知的 Hololive 成员频道白名单（出现 >=2 次即视为成员官方频道）
    channel_counts: dict[str, int] = {}
    for vid in all_vids:
        yt = cache.get(vid)
        if yt and yt.get("ok") and yt.get("channel"):
            ch = yt["channel"].strip()
            channel_counts[ch] = channel_counts.get(ch, 0) + 1
    known_holo_channels = {ch for ch, cnt in channel_counts.items() if cnt >= 2} | OFFICIAL_GROUP_CHANNELS

    final_songs: list[dict[str, Any]] = []
    skipped_unavailable = 0
    skipped_mislinked: list[tuple[str, str, str, int]] = []

    # 明确的“非音乐视频”黑名单（防止 YouTube 因背景 BGM 挂 MUSIC 音符徽章把服装披露/预告/总集篇/游戏集锦误收进来）
    strong_music_guard = re.compile(
        r"\bmv\b|【mv|\[mv|\(mv|music video|lyric video|performance video|歌ってみた|うたってみた|歌ってみ|"
        r"cover|カバー|オリジナル曲|オリジナルソング|オリジナル楽曲|original song|original mv|original anime|"
        r"1st single|2nd single|3rd single|theme song|テーマソング|主題歌|\(official\)|（official）|"
        r"【official】|\[official\]|\(original\)|（original）|【オリジナル|\[original|full mv|full ver|"
        r"合唱|アカペラ|1chorus|band live|ライブ映像|歌って(?:mmdで)?踊ってみた|cooking song|ソング|song♪|acoustic version",
        flags=re.I,
    )
    non_music_blacklist = re.compile(
        r"costume|衣装|お披露目|新衣装|初配信|debut\s*pv|unit\s*debut|告知|お知らせ|予告|ティザー|teaser|trailer|"
        r"クロスフェード|crossfade|\bxfd\b|digest|ダイジェスト|切り抜き|\bclip\b|\bclips\b|asmr|雑談|\btalk\b|"
        r"ラジオ|radio|実況|playthrough|gameplay|minecraft|apex|valorant|holocure|mario|pokemon|ポケモン|"
        r"まとめ|総集編|振り返り|企画|チャレンジ|検証|対決|unboxing|開封|グッズ|merch|"
        r"making|メイキング|behind the scenes|interview|インタビュー|ご報告|報告|謝罪|i'm so sorry|"
        r"質問|q&a|マシュマロ|スパチャ|誕生日配信|生誕祭|ホロぐら|hologra|漫画動画|vlog|旅行|凸待ち|"
        r"歌枠|karaoke|watchalong|reaction|解説|紹介|cm】|【cm|webcm|踊ってみた|dance practice|fubukidance|"
        r"dance ver|ショート|#shorts|キター|やってみた(?!.*歌)|飲んでみた|食べてみた|描いてみた(?!.*歌)|"
        r"はあちゃまは変|乳首の話|ノンクレジット|推しカメラ|montage",
        flags=re.I,
    )

    for vid in all_vids:
        song = songs_map[vid]
        yt = cache.get(vid)
        if not yt or not yt.get("ok") or int(yt.get("views", 0)) <= 0:
            skipped_unavailable += 1
            continue

        yt_t = (yt.get("ytTitle") or song.get("title") or "").strip()
        if non_music_blacklist.search(yt_t) and not strong_music_guard.search(yt_t):
            continue

        if is_likely_mislinked_original_mv(song, yt, known_holo_channels, members):
            skipped_mislinked.append((vid, yt.get("channel", ""), yt.get("ytTitle", ""), int(yt["views"])))
            continue

        refine_collab_by_yt_meta(song, yt, lookup, members=members)

        # 如果合作曲归属成员列表为空但有明确单人归属且不是官方合集，保留；单人曲必须有唯一成员
        solo_member = song["members"][0] if (not song["isCollab"] and len(song["members"]) == 1) else None
        if not song["isCollab"] and not solo_member:
            song["isCollab"] = True

        # 主标题严格使用 YouTube 官方原标题（100% 与视频一致，杜绝 Wiki 错名或模板吞日文）
        # 干净的 Wiki 曲名放在 ytTitle 副标题字段供中英双语检索与参考
        yt_official_title = (yt.get("ytTitle") or "").strip()
        wiki_clean = (song["title"] or "").strip().lstrip("/").strip()
        display_title = yt_official_title or wiki_clean or vid
        sub_title = wiki_clean if (wiki_clean and wiki_clean != display_title and wiki_clean.lower() not in display_title.lower()) else ""
        # 优先使用 YouTube 官方发布日期
        pub_date = yt.get("publishDate") or song.get("releaseDate") or ""

        final_songs.append(
            {
                "id": vid,
                "title": display_title,
                "ytTitle": sub_title,
                "type": song["type"],  # "original" | "cover"
                "isCollab": bool(song["isCollab"]),
                "soloMember": solo_member,  # 仅单人曲非空，严格用于单人榜
                "members": song["members"],  # 参与的所有 Hololive 女生组成员
                "collabNote": song["collabNote"] if song["isCollab"] else "",
                "views": int(yt["views"]),
                "publishDate": pub_date,
                "channel": yt.get("channel", ""),
                "duration": int(yt.get("duration", 0)),
            }
        )

    # 核心排序：严格按 YouTube 播放量降序
    final_songs.sort(key=lambda x: (-x["views"], x["publishDate"], x["id"]))

    # 计算每位成员的统计摘要（单人榜曲目数、单人总播放量、参与合作曲数）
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

    members_list = []
    for mid, m in members.items():
        st = member_stats[mid]
        members_list.append({**m, **st})

    # 按分部与单人总播放量整理成员顺序
    branch_order = {"JP": 0, "DEV_IS": 1, "ID": 2, "EN": 3}
    members_list.sort(key=lambda m: (branch_order.get(m["branch"], 9), m["gen"], -m["soloViews"], m["name"]))

    orig_count = sum(1 for s in final_songs if s["type"] == "original")
    cover_count = sum(1 for s in final_songs if s["type"] == "cover")
    collab_count = sum(1 for s in final_songs if s["isCollab"])
    total_views = sum(s["views"] for s in final_songs)

    akatsuki_data = fetch_akatsuki_dataset(cache, args.workers, args.refresh_views, ttl_sec)
    save_cache()

    payload = {
        "updatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "stats": {
            "totalSongs": len(final_songs),
            "originalSongs": orig_count,
            "coverSongs": cover_count,
            "collabSongs": collab_count,
            "soloSongs": len(final_songs) - collab_count,
            "totalViews": total_views,
            "memberCount": len(members_list),
            "skippedUnavailable": skipped_unavailable,
        },
        "members": members_list,
        "songs": final_songs,
        "akatsuki": akatsuki_data,
    }

    json_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    OUTPUT_PATH.write_text(json_text, encoding="utf-8")
    safe_js = json_text.replace("</", "<\\/")
    (DATA_DIR / "songs.js").write_text(f"window.__HOLO_MUSIC_DATA__={safe_js};\n", encoding="utf-8")
    if skipped_mislinked:
        print(f"  已自动过滤 Wiki 误贴原曲 MV：{len(skipped_mislinked)} 条", flush=True)
        for vid, ch, tit, vw in sorted(skipped_mislinked, key=lambda x: -x[3])[:8]:
            print(f"    - 剔除 {vw:>11,} | {ch} | {tit[:45]} ({vid})", flush=True)
    print(
        f"\n完成！已写入 {OUTPUT_PATH}\n"
        f"  收录有效曲目：{len(final_songs)} 首（原创 {orig_count} / 翻唱 {cover_count} / 其中合作作品 {collab_count}）\n"
        f"  覆盖成员：{len(members_list)} 位 | 跳过私密或失效链接：{skipped_unavailable} 个\n"
        f"  全库累计播放量：{total_views:,}",
        flush=True,
    )
    print("  Top 10 预览：")
    for idx, s in enumerate(final_songs[:10], 1):
        tag = "[合作]" if s["isCollab"] else "[单人]"
        kind = "原创" if s["type"] == "original" else "翻唱"
        who = ", ".join(s["members"][:3]) if s["members"] else s["channel"]
        print(f"   {idx:2d}. {s['views']:>12,} | {tag}{kind} | {s['title'][:40]} — {who}")


if __name__ == "__main__":
    main()
