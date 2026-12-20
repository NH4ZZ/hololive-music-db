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
    "Midnight Grand Orchestra",
    "THE FIRST TAKE",
    "hololive Records",
}

# 6 大 Hololive 官方总频道（用于直扫所有团体合唱/企划原创与翻唱）
OFFICIAL_GROUP_HANDLES: list[tuple[str, str]] = [
    ("@hololive", "UCJFZiqLMntJufDCHc6bQixg"),
    ("@hololiveEnglish", "UCotXwY6s8pWmuWd_snKYjhg"),
    ("@hololiveIndonesia", "UCfrWoRGlawPQDQxxeIDRP0Q"),
    ("@hololiveDEV_IS", ""),
    ("@hololiveDEV_IS_ReGLOSS", ""),
    ("@hololiveDEV_IS_FLOWGLOW", ""),
    ("@BlueJourney_hololive", ""),
    ("@MidnightGrandOrchestra", ""),
]

# 已人工确认的非 hololive 误入视频 ID（防止外部频道检索或历史缓存再次拉入）
CONFIRMED_NON_HOLO_VIDEO_IDS: set[str] = {
    "EaA6NlH80wg",  # YOASOBI - Yasashii Suisei / THE FIRST TAKE（仅因歌名含 Suisei 子串误入）
}

# 外部频道严格准入时的无歧义独立艺名白名单（严禁加入 Suisei/Sora/Aqua/Marine/Luna/Flare/Noel 等常用单名！）
STRICT_UNIQUE_STAGE_NAMES: set[str] = {
    "azki",
    "irys",
    "fuwamoco",
    "haachama",
    "akirose",
    "roboco",
    "robocosan",
    "roboco-san",
}

# 外部唱片公司与音乐企划频道（频道内精准检索 Hololive 成员与企划曲目，0 误收外社无关视频）
EXTERNAL_LABEL_SEARCH_TARGETS: list[tuple[str, list[str]]] = [
    ("@The_FirstTake", ["hololive", "Hoshimachi Suisei", "星街すいせい", "Mori Calliope", "Tokino Sora", "AZKi"]),
    ("@DECO27", ["holo*27", "ホロライブ", "hololive"]),
    ("@HoneyWorksOfficial", ["ホロライブ", "hololive", "ホロハニ"]),
    ("@toysfactoryjp", ["星街すいせい", "Midnight Grand Orchestra", "hololive", "ホロライブ"]),
    ("@VictorMusicChannel", ["ときのそら", "AZKi", "hololive", "ホロライブ"]),
    ("@universalmusicjapan", ["Mori Calliope", "Blue Journey", "hololive", "ホロライブ"]),
    ("@BUSTER_BROS_DUMMY_NONE", []),  # 占位说明：下面为企划独立频道
    ("@hololiverecords", ["hololive", "ホロライブ"]),
]
EXTERNAL_LABEL_SEARCH_TARGETS = [x for x in EXTERNAL_LABEL_SEARCH_TARGETS if x[1]]

# 已知特殊修正表（沉淀自 clean_and_audit.py，避免全量重抓冲掉人工修正）
MANUAL_SONG_FIXES: dict[str, dict[str, Any]] = {
    "I1cdQp5uz5s": {
        "type": "cover",
        "isCollab": True,
        "members": ["Mori Calliope", "Takanashi Kiara", "Ninomae Ina'nis", "Gawr Gura", "Watson Amelia"],
    },
    "akfBMR6p0vA": {"isCollab": False, "members": ["Sakamata Chloe"]},
    "CfUIwzDo4HE": {"isCollab": False, "members": ["Hoshimachi Suisei"]},
    "ZwX8qpi54vI": {"isCollab": False, "members": ["Nekomata Okayu"]},
    "uQQunuGbvtU": {"isCollab": False, "members": ["Kazama Iroha"]},
    "twUFbqyul_M": {"isCollab": False, "members": ["Gawr Gura"]},
    "LfI8sxSFtuE": {"isCollab": False, "members": ["Pavolia Reine"]},
    "RsJY8bli86s": {"isCollab": False, "members": ["Mori Calliope"]},
    "N9cflnJYZ9c": {"isCollab": False, "members": ["Mori Calliope"]},
    "XEHbF1PsLI4": {"isCollab": False, "members": ["Mori Calliope"]},
    "41f02t3Yg40": {"isCollab": False, "members": ["Mori Calliope"]},
    "zpv1HPrSS5U": {"isCollab": False, "members": ["Houshou Marine"]},
    "q4O-JlmrdQA": {"isCollab": False, "members": ["Tsunomaki Watame"]},
}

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


def extract_strict_holo_members(text: str, members: dict[str, dict[str, Any]]) -> list[str]:
    """
    面向 YouTube 标题与外部频道的严格 Hololive 成员识别：
      - 彻底废除 Suisei / Sora / Aqua / Marine / Luna / Flare / Noel / Polka 等单名/昵称子串匹配；
      - 仅认完整英文全名（正序/倒序，带单词边界）、3 字以上日文/中文官方全名，以及极少数无歧义唯一艺名（AZKi/IRyS/FUWAMOCO/Haachama 等）。
    """
    if not text or not members:
        return []
    low = text.lower()
    found: list[str] = []
    seen: set[str] = set()

    # 1. 官方成员表中的英文全名、中文全名（>=3字）与唯一艺名
    for mid, m in members.items():
        if mid in seen:
            continue
        name = str(m.get("name") or mid).strip()
        zh = str(m.get("zhName") or "").strip()
        nlow = name.lower()
        matched = False
        if " " in nlow or nlow in STRICT_UNIQUE_STAGE_NAMES:
            if re.search(r"(?<![a-z0-9])" + re.escape(nlow) + r"(?![a-z0-9])", low):
                matched = True
            elif " " in nlow:
                parts = nlow.split()
                if len(parts) == 2:
                    rev = f"{parts[1]} {parts[0]}"
                    if re.search(r"(?<![a-z0-9])" + re.escape(rev) + r"(?![a-z0-9])", low):
                        matched = True
        if not matched and zh and len(zh) >= 3 and zh.lower() in low:
            matched = True
        if matched:
            seen.add(mid)
            found.append(mid)

    # 2. 仅限 MEMBER_ALIASES 中的 3 字以上日文全名、带空格英文全名或无歧义唯一艺名
    for alias, target in MEMBER_ALIASES.items():
        if target not in members or target in seen:
            continue
        al = alias.strip()
        if not al:
            continue
        is_cjk = any("\u3040" <= ch <= "\u9fff" for ch in al)
        if is_cjk:
            if len(al) >= 3 and al.lower() in low:
                seen.add(target)
                found.append(target)
        else:
            al_low = al.lower()
            if " " in al_low or al_low in STRICT_UNIQUE_STAGE_NAMES:
                if re.search(r"(?<![a-z0-9])" + re.escape(al_low) + r"(?![a-z0-9])", low):
                    seen.add(target)
                    found.append(target)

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


# 统一 YouTube InnerTube 客户端上下文：强制锁定日文 locale（获取原生主标题与简介，避免美区英文/罗马音本地化）
YT_CLIENT_CTX: dict[str, Any] = {
    "client": {
        "clientName": "WEB",
        "clientVersion": "2.20260401.01.00",
        "hl": "ja",
        "gl": "JP",
    }
}

_DESC_SKIP_LINE_RE = re.compile(
    r"https?://|lnk\.to|youtu\.be|twitter\.com|x\.com|instagram\.com|tiktok\.com|dropbox\.com|drive\.google\.com|"
    r"\btwitter\b|\bspotify\b|\bitunes\b|\bapple\s*music\b|\bstreaming\b|\bdownload\b|＜\s*dl|\bdl\s*[/／>＞]|"
    r"provided\s+to\s+youtube|auto-generated\s+by\s+youtube|"
    r"作詞|作曲|編曲|ミックス|マスタリング|イラスト|動画編集|映像|監督|絵コンテ|作監|原画|背景|制作進行|ロゴデザイン|作画|"
    r"クレジット|credit|lyrics\s*by|music\s*(?:by|[,/&:])|composed\s*by|arranged\s*by|arrangement|mix(?:ed|ing)?\s*by|master(?:ed|ing)?\s*by|"
    r"produced\s*by|producer|composer|art\s*by|video\s*by|animation\s*[:：]|"
    r"vocal\s*[:：/／]|guitar|bass|drum|piano|keyboard|trumpet|saxophone|strings|chorus|movie\s*[:：]|director|illustration|illust|"
    r"グッズ|merch|チケット|ticket|ライブ|concert|sololive|3d\s*live|アンコール|super\s*expo|fes\.|メンバーシップ|membership|メン限|"
    r"サブスク|ハッシュタグ|hashtag|モーション|パスワード|\bpass\b|振付|dance\s*shot|チャンネル登録|高評価|概要欄|お願い|注意|規約|"
    r"アルバム|album|\bep\b|mini\s*album|1st\s*single|2nd\s*single|3rd\s*single|the\s*first\s*take|"
    r"元動画|生配信|生誕祭|誕生祭|卒業|周年|他チャンネル|年後|前作|次回|最新|movie\s*by|special\s*thanks|"
    r"映画『|アニメ『|テレビアニメ|cmソング|タイアップ|配信リンク|配信開始|リリース|発売|購入はこちら",
    flags=re.I,
)
_DESC_EXPLICIT_LABEL_RE = re.compile(
    r"^\s*(?:[♪♫♬★☆♦❖◆●•・\s]*)(?:title|song\s*title|song|track|曲名|楽曲名?|楽曲|タイトル|original\s*song|original|原曲|本家様?)\s*[:：]\s*(.+?)\s*$",
    flags=re.I,
)
_DESC_QUOTED_RE = re.compile(r"『([^『』\n]{1,55})』|「([^「」\n]{1,55})」|\"([^\"\n]{2,55})\"|“([^“”\n]{2,55})”")
_DESC_NOISE_ALIAS_RE = re.compile(
    r"^(?:official|music\s*video|mv|pv|original|original\s*song|cover|hololive|ホロライブ|"
    r"hololive\s*(?:english|indonesia|japan|jp|en|id|dev_is|production)|"
    r"youtube|twitter|spotify|apple\s*music|itunes|remix|instrumental|off\s*vocal|on\s*vocal|short\s*ver\.?|full\s*ver\.?|"
    r"streaming|download|dl|streaming/dl|download/stream|the\s*first\s*take|video|audio|song|track|title|mix|master|vocal|vocals|lyrics|me!|"
    r"配信|リリース|購入|ダウンロード|概要欄|チャンネル登録|公式|公式sns|楽曲|音楽|音楽配信|動画|歌|music|"
    r"live|live\s*ver\.?|3d\s*live|ver\.?|english|japanese|jp|en|id|dev_is|regloss|flow\s*glow|"
    r"holox|gamers|myth|promise|advent|justice|prod\.?|feat\.?)$",
    flags=re.I,
)
_DESC_MEMBER_NAME_KEYS: set[str] = {
    re.sub(r"[\s・･·\-_./／]+", "", k).lower()
    for k in (list(ZH_NAME_MAP.keys()) + list(ZH_NAME_MAP.values()) + list(MEMBER_ALIASES.keys()))
    if k
}


def _clean_alias_candidate(raw: str) -> str:
    s = html.unescape(str(raw or "")).replace("\u200b", "").replace("\u200c", "").replace("\ufeff", "").strip()
    # 去掉首尾装饰符号、常见 emoji（U+1F000-U+1FAFF / U+2600-U+27BF）与箭头/引号
    s = re.sub(
        r"^[\s\-–—―~～♪♫♬★☆♡♥✨•・◆◇■□●○▶▷▼▽⇩⬇➡→＜＞<>【】\[\]「」『』\"'“”‘’/／:：\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]+",
        "",
        s,
    )
    s = re.sub(
        r"[\s\-–—―~～♪♫♬★☆♡♥✨•・◆◇■□●○▶▷▼▽⇩⬇➡→＜＞<>【】\[\]「」『』\"'“”‘’/／:：\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]+$",
        "",
        s,
    )
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _has_cjk(text: str) -> bool:
    return any(("\u3040" <= ch <= "\u30ff") or ("\u4e00" <= ch <= "\u9fff") for ch in text)


def _has_latin(text: str) -> bool:
    return any(("a" <= ch <= "z") or ("A" <= ch <= "Z") for ch in text)


def _compact_cmp(text: str) -> str:
    return re.sub(r"[\s\-–—―_./／|｜・･·!！?？,，。.、:：;；'\"“”‘’()（）\[\]【】「」『』~～♡♥☆★♪♫♬＆&×*#＋+]+", "", text or "").lower()


def _is_valid_alias_candidate(cand: str, existing_norms: set[str]) -> bool:
    if not cand or len(cand) > 55:
        return False
    # 拒绝截断的嵌入卡片标题或 URL/账号/媒体提示
    if "..." in cand or "…" in cand or "\xa0" in cand:
        return False
    if re.search(r"https?://|www\.|lnk\.to|youtu\.be|@|#|://|\.com\b|\.jp\b|\.net\b", cand, flags=re.I):
        return False
    if re.search(r"\b(?:twitter|spotify|itunes|streaming|download|provided\s+to\s+youtube|release|the\s*first\s*take|composed\s+by|produced\s+by|arranged\s+by|mixed\s+by|art\s+by|video\s+by|original\s+by|thumbnail\s+by|singer\s*:|vocals\s*:|lyrics\s*:|rap\s*・)\b", cand, flags=re.I):
        return False
    if re.search(r"(?:様|さん)$", cand):
        return False
    if re.fullmatch(r"[\d\s/:.,\-~～年月日祝時分秒]+", cand):
        return False
    # 过滤纯表情/符号或过短 ASCII
    non_sym = re.sub(r"[\W_]+", "", cand)
    if not non_sym:
        return False
    has_non_ascii = any(ord(ch) > 127 for ch in cand)
    if not has_non_ascii and len(non_sym) < 2:
        return False
    # 过滤明显整句文案/口号/感叹句（如英文长句或日文口语整句）
    if not has_non_ascii and len(cand.split()) >= 7:
        return False
    if has_non_ascii and len(cand) >= 14 and re.search(r"(?:ます|です|ください|ありがとう|よろしく|ぜひ|あがります|疲|染まれ|空くよ|生きたい)[！!。]?$", cand):
        return False
    if _DESC_NOISE_ALIAS_RE.fullmatch(cand):
        return False
    if re.search(r"(?:リリース|配信|発売|開催|公開|販売|購入|予約|告知|お知らせ|こちら|コチラ|ください|ありがとう|よろしく|チケット|グッズ|ライブ|生誕祭|誕生祭|周年|卒業|アルバム|歌集|チャンネル|アンコール|モーション|動画|インスト)", cand):
        return False
    compact = re.sub(r"[\s・･·\-_./／]+", "", cand).lower()
    if compact in _DESC_MEMBER_NAME_KEYS:
        return False
    norm_key = re.sub(r"\s+", " ", cand).strip().lower()
    if norm_key in existing_norms:
        return False
    return True


def extract_description_aliases(description: str, title_ja: str = "", title_en: str = "") -> list[str]:
    """
    从 YouTube 视频简介开头高精度提取「本曲双语歌名 / 原曲名」别名（严格去噪、防止他曲/专辑/制作人污染，最多返回 5 条）。
    """
    if not description:
        return []
    raw_desc = str(description).replace("\r\n", "\n").replace("\r", "\n")
    # Topic 自动生成简介（Provided to YouTube by ...）不含手工双语歌名，直接跳过
    if raw_desc.lstrip().lower().startswith("provided to youtube by"):
        return []

    head = raw_desc[:700]
    raw_lines = [ln for ln in head.split("\n") if ln.strip() and not re.fullmatch(r"[\-=~_*・•\s]{3,}", ln.strip())]
    raw_lines = raw_lines[:8]

    existing_norms: set[str] = set()
    base_compacts: list[str] = []
    for base in (title_ja, title_en):
        b = _clean_alias_candidate(base)
        if b:
            existing_norms.add(b.lower())
            bc = _compact_cmp(b)
            if bc:
                base_compacts.append(bc)

    base_has_cjk = any(_has_cjk(t) for t in (title_ja, title_en) if t)
    base_has_latin = any(_has_latin(t) for t in (title_ja, title_en) if t)

    aliases: list[str] = []

    def _add_clean(cand_raw: str) -> None:
        if len(aliases) >= 5:
            return
        p = re.sub(r"\s*(?:feat\.?|ft\.?|covered\s+by|official\s+music\s+video|music\s+video|\bmv\b).*$", "", cand_raw, flags=re.I).strip()
        p = _clean_alias_candidate(p)
        if _is_valid_alias_candidate(p, existing_norms):
            existing_norms.add(p.lower())
            aliases.append(p)

    def _extract_bilingual_pair(text: str, allow_single_left: bool = False) -> None:
        """
        从明确歌名片段提取本曲名或双语对译：
        - 优先拆 "A (B)" / "A（B）"；
        - 若含 "A / B" 或 "A , B"：只有当 A/B 呈异脚本双语对译时两边都收；否则（如 "曲名 / 原唱作者"）仅在 allow_single_left=True 时收左侧曲名，防止原唱作者名混入！
        """
        cand = _clean_alias_candidate(text)
        if not cand or "..." in cand or "…" in cand:
            return

        # 1. 括号双语形式：如 "ディスコミュ星人(Discommunication alien)" 或 "Bunny Girl (バニーガール)"
        m_par = re.match(r"^(.+?)\s*[\(（]([^()（）]{2,50})[\)）]$", cand)
        if m_par:
            p1 = _clean_alias_candidate(m_par.group(1))
            p2 = _clean_alias_candidate(m_par.group(2))
            if p1:
                _add_clean(p1)
            if p2 and not re.search(r"official|mv|cover|original|ver\.?|remix|live|short|full|prod\.?|feat\.?|release|\d{4}", p2, flags=re.I):
                # 仅在双语互补或非作者名时保留括号内别名
                if (_has_cjk(p1) != _has_cjk(p2)) or (base_compacts and any(_compact_cmp(p1) in bc for bc in base_compacts)):
                    _add_clean(p2)
            return

        # 2. 斜杠/逗号并列形式：如 "Bishoujo Muzai Pirates / 美少女無罪パイレーツ" 或 "曲名 / 原唱"
        if re.search(r"\s+[/／|｜]\s+", cand):
            parts = [_clean_alias_candidate(x) for x in re.split(r"\s+[/／|｜]\s+", cand) if _clean_alias_candidate(x)]
            if len(parts) == 2:
                left, right = parts[0], parts[1]
                # 过滤 "Artist - Song" 拆出来的右半边是成员名/作者名（含 様 或为成员名）
                right_is_author = bool(re.search(r"(?:様|さん)$", right)) or (_compact_cmp(right) in _DESC_MEMBER_NAME_KEYS)
                left_is_author = bool(re.search(r"(?:様|さん)$", left)) or (_compact_cmp(left) in _DESC_MEMBER_NAME_KEYS)
                # 如果一侧为成员名（如 "宝鐘マリン / 曲名"），只取另一侧且仅当与主标题相关或异脚本
                if left_is_author and not right_is_author:
                    _extract_bilingual_pair(right, allow_single_left=True)
                    return
                if right_is_author and not left_is_author:
                    _extract_bilingual_pair(left, allow_single_left=True)
                    return
                # 只有明确的「日文/CJK <-> 纯拉丁」双语并列且其中一侧已匹配主标题时，才两边都纳入
                is_cross_script = (_has_cjk(left) and not _has_cjk(right) and _has_latin(right)) or (
                    _has_cjk(right) and not _has_cjk(left) and _has_latin(left)
                )
                one_matches_base = any(
                    (_compact_cmp(side) and len(_compact_cmp(side)) >= 2 and any(_compact_cmp(side) in bc for bc in base_compacts))
                    for side in (left, right)
                )
                if is_cross_script and (allow_single_left or one_matches_base):
                    _extract_bilingual_pair(left, allow_single_left=True)
                    _extract_bilingual_pair(right, allow_single_left=True)
                    return
                if allow_single_left:
                    # 显式 "原曲：曲名 / 原唱" 场景：只取左侧曲名，绝不把右侧原唱歌手当成别名！
                    _extract_bilingual_pair(left, allow_single_left=True)
                return

        if allow_single_left:
            _add_clean(cand)

    for idx, raw_line in enumerate(raw_lines):
        # 过滤 YouTube 渲染的嵌入视频卡片 / 社媒短链接行（带 \xa0•\xa0 或 \xa0/\xa0）
        if "\xa0" in raw_line and ("•" in raw_line or "/" in raw_line):
            continue
        line = raw_line.strip()
        if not line or line.startswith(("•", "・twitter", "twitter", "x.com", "https://", "http://")):
            continue
        if re.search(r"https?://|lnk\.to|youtu\.be", line, flags=re.I):
            line = re.sub(r"https?://\S+", " ", line).strip()
            if not line:
                continue

        # 1. 最高置信：显式歌名标签行（Title: / Song: / 曲名： / 原曲： / 本家様：）
        m_lbl = _DESC_EXPLICIT_LABEL_RE.match(line)
        if m_lbl:
            val = m_lbl.group(1).strip()
            # 跳过纯日期/版权/制作人员值
            if re.search(r"https?://|@|\.{3}|…", val):
                continue
            # 若显式行里带书名号/引号（如 原曲：TK from 凛として時雨 『unravel』），优先只提取引号内的歌名！
            q_hits = [
                (mq.group(1) or mq.group(2) or mq.group(3) or mq.group(4) or "").strip()
                for mq in _DESC_QUOTED_RE.finditer(val)
            ]
            q_hits = [q for q in q_hits if q]
            if q_hits:
                for q in q_hits:
                    _extract_bilingual_pair(q, allow_single_left=True)
            else:
                _extract_bilingual_pair(val, allow_single_left=True)
            continue

        # 非显式标签行：严格执行跳过列表（跳过专辑、LIVE、制作人员、社媒、下载链接、前作推荐等）
        if _DESC_SKIP_LINE_RE.search(line):
            continue

        # 2. 引号内双语歌名（仅前 4 行）：
        #    - 引号内本身含双语括号（如 『ディスコミュ星人(Discommunication alien)』）
        #    - 或引号内文本是主标题纯净子串（帮主标题脱壳）或与主标题跨脚本互补（且不包含他曲推荐特征）
        if idx < 4:
            for mq in _DESC_QUOTED_RE.finditer(line):
                inner = (mq.group(1) or mq.group(2) or mq.group(3) or mq.group(4) or "").strip()
                if not inner or "..." in inner or "…" in inner:
                    continue
                ic = _compact_cmp(inner)
                if not ic:
                    continue
                is_sub_of_base = any(ic in bc for bc in base_compacts)
                has_inner_bilingual = bool(re.search(r"[\(（][^()（）]{2,40}[\)）]", inner)) or bool(re.search(r"\s+[/／]\s+", inner))
                is_complementary_script = (
                    (base_has_latin and not base_has_cjk and _has_cjk(inner))
                    or (base_has_cjk and not base_has_latin and _has_latin(inner) and not _has_cjk(inner))
                )
                if has_inner_bilingual:
                    _extract_bilingual_pair(inner, allow_single_left=True)
                elif is_sub_of_base or is_complementary_script:
                    _add_clean(inner)

        # 3. 简介最开头 3 行中的双语并列歌名行（必须满足跨脚本且一侧命中主标题，或 "成员名 / 曲名"）
        if idx < 3 and len(line) <= 90 and (
            re.search(r"\s+[/／|｜]\s+", line) or re.search(r"^.{2,40}\s*[\(（][^()（）]{2,40}[\)）]$", line)
        ):
            _extract_bilingual_pair(line, allow_single_left=False)

    return aliases


def merge_song_aliases(*sources: Any) -> list[str]:
    """合并多来源别名列表并按大小写/空白去重，保留首次出现顺序。"""
    out: list[str] = []
    seen: set[str] = set()
    for src in sources:
        if not src:
            continue
        items = [src] if isinstance(src, str) else list(src)
        for raw in items:
            s = _clean_alias_candidate(str(raw or ""))
            if not s or len(s) > 80:
                continue
            key = re.sub(r"\s+", " ", s).strip().lower()
            if key not in seen:
                seen.add(key)
                out.append(s)
    return out


def parse_english_date(text: str) -> str:
    """将中/英/日 YouTube 日期文本（如 '2024/03/22に公開済み' / '2024年3月22日' / 'Aug 15, 2026'）转为 'YYYY-MM-DD'。"""
    if not text:
        return ""
    # 1. 日文/ISO 斜杠或连字符格式：2024/03/22、2024/3/5、2024-03-22
    m_ymd = re.search(r"(\d{4})[/\-](\d{1,2})[/\-](\d{1,2})", text)
    if m_ymd:
        return f"{int(m_ymd.group(1)):04d}-{int(m_ymd.group(2)):02d}-{int(m_ymd.group(3)):02d}"
    # 2. 日文/中文年月日格式：2024年3月22日
    m_jp = re.search(r"(\d{4})\s*年\s*(\d{1,2})\s*月\s*(\d{1,2})\s*日", text)
    if m_jp:
        return f"{int(m_jp.group(1)):04d}-{int(m_jp.group(2)):02d}-{int(m_jp.group(3)):02d}"
    # 3. 英文月份格式：Premiered Aug 11, 2026 / Aug 15, 2026
    m = re.search(r"(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+(\d{1,2}),\s*(\d{4})", text)
    if not m:
        return ""
    months = {
        "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
        "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
    }
    return f"{int(m.group(3)):04d}-{months[m.group(1)]:02d}-{int(m.group(2)):02d}"


def parse_compact_views(text: str) -> int:
    """将 YouTube 列表卡片的中/英/日播放量（'8.1M views' / '1098万回視聴' / '1.8億回視聴' / '12,345 回視聴'）解析为整数。"""
    if not text:
        return 0
    t = text.strip().replace(",", "")
    # 日文格式：1.8億回視聴 / 1098万回視聴 / 12345回視聴
    m_ja = re.search(r"([\d.]+)\s*(億|万)?\s*回視聴", t)
    if m_ja:
        val = float(m_ja.group(1))
        unit = m_ja.group(2) or ""
        mult = {"万": 10_000, "億": 100_000_000}.get(unit, 1)
        return int(round(val * mult))
    m = re.search(r"([\d.]+)\s*([KMB])?\s*views?", t, flags=re.I)
    if not m:
        return 0
    val = float(m.group(1))
    unit = (m.group(2) or "").upper()
    mult = {"K": 1_000, "M": 1_000_000, "B": 1_000_000_000}.get(unit, 1)
    return int(round(val * mult))


def parse_relative_date(text: str) -> str:
    """将 '4 months ago' / '2 年前' / '3 か月前' / '5 日前' 粗略换算为 YYYY-MM-DD 供无精确日期时保底展示。"""
    if not text:
        return ""
    m_ja = re.search(r"(\d+)\s*(年|か月|ヶ月|週間|日|時間)\s*前", text)
    if m_ja:
        n = int(m_ja.group(1))
        unit = m_ja.group(2)
        days_map = {"年": 365, "か月": 30, "ヶ月": 30, "週間": 7, "日": 1, "時間": 0}
        days = n * days_map.get(unit, 1)
        dt = datetime.fromtimestamp(time.time() - days * 86400, tz=timezone.utc)
        return dt.strftime("%Y-%m-%d")
    m = re.search(r"(\d+)\s*(year|month|week|day|hour)", text, flags=re.I)
    if not m:
        return ""
    n = int(m.group(1))
    unit = m.group(2).lower()
    days = n * {"year": 365, "month": 30, "week": 7, "day": 1, "hour": 0}[unit]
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
                        if "view" in ptxt.lower() or "回視聴" in ptxt:
                            v = parse_compact_views(ptxt)
                            if v > 0:
                                views = v
                        elif "ago" in ptxt.lower() or "前" in ptxt:
                            pub_date = parse_relative_date(ptxt)
                        elif r_idx == 0 and not ch_name and "view" not in ptxt.lower() and "回視聴" not in ptxt and "ago" not in ptxt.lower() and "前" not in ptxt:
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


def fetch_youtube_title_ja_oembed(vid: str) -> tuple[bool, str, str]:
    """
    通过 YouTube 公开 oEmbed 接口 + Accept-Language: ja 获取视频日文原生标题。
    轻量且几乎不触发 InnerTube 403 限流，返回 (ok, title_ja, author_name)。
    """
    url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={urllib.parse.quote(vid)}&format=json"
    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "ja,ja-JP;q=0.9",
        "Accept-Encoding": "gzip",
    }
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers)
            with YT_OPENER.open(req, timeout=10) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                obj = json.loads(raw.decode("utf-8", errors="ignore"))
                title = str(obj.get("title") or "").strip()
                author = str(obj.get("author_name") or "").strip()
                if title:
                    return True, title, author
                return False, "", ""
        except urllib.error.HTTPError as e:
            if e.code in (401, 404):
                return False, "", f"HTTP {e.code}"
            time.sleep(0.8 * (attempt + 1))
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return False, "", "oembed_failed"


def _extract_next_description(data: Any) -> str:
    """从 InnerTube WEB 或 MWEB `next` 响应中提取视频简介正文。"""
    desc = ""

    def walk(o: Any) -> None:
        nonlocal desc
        if desc:
            return
        if isinstance(o, dict):
            if "videoSecondaryInfoRenderer" in o and isinstance(o["videoSecondaryInfoRenderer"], dict):
                sec = o["videoSecondaryInfoRenderer"]
                d = (
                    (sec.get("attributedDescription") or {}).get("content")
                    or "".join(r.get("text", "") for r in (sec.get("description") or {}).get("runs", []))
                    or ""
                )
                if d:
                    desc = d
                    return
            if "expandableVideoDescriptionBodyRenderer" in o and isinstance(o["expandableVideoDescriptionBodyRenderer"], dict):
                d = (o["expandableVideoDescriptionBodyRenderer"].get("attributedDescriptionBodyText") or {}).get("content", "")
                if d:
                    desc = d
                    return
            if "attributedDescription" in o and isinstance(o["attributedDescription"], dict):
                d = o["attributedDescription"].get("content", "")
                if d:
                    desc = d
                    return
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(data)
    return desc


def fetch_youtube_desc_aliases_via_next(vid: str, title_ja: str = "", title_en: str = "") -> tuple[bool, str, list[str]]:
    """
    温和拉取单个视频的日文简介（WEB 优先，遇到 403 自动切换 MWEB 客户端重试），
    提取简介开头双语歌名别名列表，返回 (ok, title_ja_found, aliases)。
    """
    clients = [
        (
            "MWEB",
            {"client": {"clientName": "MWEB", "clientVersion": "2.20260401.01.00", "hl": "ja", "gl": "JP"}},
            {"Origin": "https://m.youtube.com", "Referer": f"https://m.youtube.com/watch?v={vid}"},
        ),
        (
            "WEB",
            YT_CLIENT_CTX,
            {"Origin": "https://www.youtube.com", "Referer": f"https://www.youtube.com/watch?v={vid}"},
        ),
    ]
    for attempt in range(2):
        cname, ctx, extra_h = clients[attempt % len(clients)]
        try:
            data = yt_innertube_post("next", {"videoId": vid, "context": ctx}, extra_headers=extra_h)
            desc_text = _extract_next_description(data)
            found_title = ""
            if cname == "WEB":
                prim = None

                def _find_prim(o: Any) -> None:
                    nonlocal prim
                    if prim is not None:
                        return
                    if isinstance(o, dict):
                        if "videoPrimaryInfoRenderer" in o:
                            prim = o["videoPrimaryInfoRenderer"]
                            return
                        for v in o.values():
                            _find_prim(v)
                    elif isinstance(o, list):
                        for v in o:
                            _find_prim(v)

                _find_prim(data)
                if prim:
                    found_title = "".join(r.get("text", "") for r in prim.get("title", {}).get("runs", [])).strip()

            aliases = extract_description_aliases(desc_text, title_ja=found_title or title_ja, title_en=title_en)
            return True, found_title, aliases
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                time.sleep(0.8 * (attempt + 1))
            else:
                time.sleep(0.4 * (attempt + 1))
        except Exception:
            time.sleep(0.4 * (attempt + 1))
    return False, "", []


def fetch_youtube_meta_via_next(vid: str, hint_duration: int = 0) -> dict[str, Any]:
    """
    通过 YouTube InnerTube `next` (WEB, hl=ja / gl=JP) 接口抓取单个视频原生播放量、日文主标题、简介双语别名、频道名与发布日期。
    完全免疫 `player` 接口的 BotGuard / LOGIN_REQUIRED 拦截！
    """
    ctx = YT_CLIENT_CTX
    extra_h = {"Origin": "https://www.youtube.com", "Referer": f"https://www.youtube.com/watch?v={vid}"}
    last_err = ""
    for attempt in range(3):
        try:
            data = yt_innertube_post("next", {"videoId": vid, "context": ctx}, extra_headers=extra_h)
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

            yt_title_ja = "".join(r.get("text", "") for r in prim.get("title", {}).get("runs", [])).strip()
            vc_obj = prim.get("viewCount", {}).get("videoViewCountRenderer", {})
            views = 0
            # 1. 优先精确数字字段（跳过 "0" 占位）
            orig_vc = str(vc_obj.get("originalViewCount") or "").strip()
            if orig_vc and orig_vc != "0":
                d_orig = re.sub(r"[^\d]", "", orig_vc)
                if d_orig:
                    views = int(d_orig)
            # 2. 其次解析完整 viewCount.simpleText（如 "188,162,414回視聴" 或 "188,162,414 views"）
            if views <= 0:
                st_str = str(vc_obj.get("viewCount", {}).get("simpleText", "") or "").strip()
                if st_str and not re.search(r"[万億KMB]", st_str, flags=re.I):
                    d_st = re.sub(r"[^\d]", "", st_str)
                    if d_st:
                        views = int(d_st)
                elif st_str:
                    views = parse_compact_views(st_str)
            # 3. 兜底解析简写播放量（如 "1.8億回視聴" / "22万回視聴" / "1.2M views"）
            if views <= 0:
                for short_key in ("shortViewCount", "extraShortViewCount"):
                    sh_str = str(vc_obj.get(short_key, {}).get("simpleText", "") or "").strip()
                    if sh_str:
                        views = parse_compact_views(sh_str)
                        if views > 0:
                            break

            if views <= 0:
                return {"videoId": vid, "ok": False, "reason": "no_views_in_next"}

            date_raw = prim.get("dateText", {}).get("simpleText", "")
            pub_date = parse_english_date(date_raw)

            author = ""
            desc_text = ""
            if sec:
                own = sec.get("owner", {}).get("videoOwnerRenderer", {})
                author = "".join(r.get("text", "") for r in own.get("title", {}).get("runs", []))
                desc_text = (
                    (sec.get("attributedDescription") or {}).get("content")
                    or "".join(r.get("text", "") for r in (sec.get("description") or {}).get("runs", []))
                    or ""
                )

            desc_aliases = extract_description_aliases(desc_text, title_ja=yt_title_ja)
            now_ts = int(time.time())
            return {
                "videoId": vid,
                "ok": True,
                "views": views,
                "ytTitle": yt_title_ja,
                "titleJa": yt_title_ja,
                "descAliases": desc_aliases,
                "descFetchedAt": now_ts,
                "channel": author,
                "publishDate": pub_date,
                "duration": int(hint_duration or 0),
                "fetchedAt": now_ts,
                "jaFetchedAt": now_ts,
            }
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            time.sleep(1.5 * (attempt + 1) if e.code in (403, 429) else 0.5 * (attempt + 1))
        except Exception as e:
            last_err = str(e)
            time.sleep(0.5 * (attempt + 1))
    return {"videoId": vid, "ok": False, "reason": last_err[:120]}


def fetch_youtube_video_meta(vid: str, hint_duration: int = 0) -> dict[str, Any]:
    """
    抓取单个 YouTube 视频精确播放量、日文原生标题、简介双语别名、频道名与发布日期：
    优先走稳定免疫 BotGuard 的 WEB `next` 接口（hl=ja / gl=JP，彻底避免 `player` 接口 LOGIN_REQUIRED 冤杀）。
    """
    return fetch_youtube_meta_via_next(vid, hint_duration=hint_duration)


def yt_innertube_post(
    endpoint: str,
    payload: dict[str, Any],
    accept_language: str = "ja,ja-JP;q=0.9",
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """调用 YouTube InnerTube 公开 JSON 接口（gzip 压缩，默认锁定日文 Accept-Language）。"""
    url = f"https://www.youtube.com/youtubei/v1/{endpoint}?prettyPrint=false"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "Accept-Language": accept_language,
        "Accept-Encoding": "gzip",
    }
    if extra_headers:
        headers.update(extra_headers)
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
    ctx = YT_CLIENT_CTX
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


def get_channel_music_playlists(
    channel_id: str,
    max_pages: int = 8,
    unmatched_out: list[tuple[str, str]] | None = None,
) -> list[tuple[str, str, str]]:
    """
    完整分页扫描频道的 Playlists 标签页，识别主播亲自整理的官方音乐歌单（原创曲 / 翻唱曲 / 参加乐曲 / 歌动画等）。
    返回 [(playlistId, playlistTitle, hintType)]，其中 hintType 为 "cover" | "original" | "mixed"。
    """
    ctx = YT_CLIENT_CTX
    raw_pls: list[tuple[str, str]] = []
    seen: set[str] = set()
    used_tokens: set[str] = set()
    continuation: str | None = None

    def walk(o: Any) -> int:
        added_here = 0
        if isinstance(o, dict):
            if "gridPlaylistRenderer" in o:
                g = o["gridPlaylistRenderer"]
                pid = g.get("playlistId", "")
                t = "".join(r.get("text", "") for r in g.get("title", {}).get("runs", [])) or g.get("title", {}).get("simpleText", "")
                if pid and pid not in seen:
                    seen.add(pid)
                    raw_pls.append((pid, t))
                    added_here += 1
            if "lockupViewModel" in o:
                lv = o["lockupViewModel"]
                pid = lv.get("contentId", "")
                if (pid.startswith("PL") or pid.startswith("OLAK5uy_")) and pid not in seen:
                    t = lv.get("metadata", {}).get("lockupMetadataViewModel", {}).get("title", {}).get("content", "")
                    seen.add(pid)
                    raw_pls.append((pid, t))
                    added_here += 1
            for v in o.values():
                added_here += walk(v)
        elif isinstance(o, list):
            for v in o:
                added_here += walk(v)
        return added_here

    for page_idx in range(max_pages):
        try:
            if page_idx == 0:
                br = yt_innertube_post(
                    "browse",
                    {"browseId": channel_id, "params": "EglwbGF5bGlzdHPyBgoKCEIGCgIQaCIA", "context": ctx},
                )
            else:
                if not continuation:
                    break
                br = yt_innertube_post("browse", {"continuation": continuation, "context": ctx})
        except Exception:
            break
        added_n = walk(br)
        next_tok = None
        for tok in extract_continuation_tokens(br):
            if tok not in used_tokens:
                next_tok = tok
                used_tokens.add(tok)
                break
        continuation = next_tok if (next_tok and (page_idx == 0 or added_n > 0)) else None
        if not continuation:
            break

    # 仅保留音乐类播放列表，严格排除游戏/歌枠/动画/3D整场/广播/短视频歌单
    exclude_pl = re.compile(
        r"歌枠|karaoke|singing\s*stream|stream|3d\s*live|live\s*archive|shorts|ショート|ゲーム|game|雑談|talk|asmr|切り抜き|clip|animation|アニメ|漫画|radio|ラジオ|music\s*space|rhythm\s*game|minecraft|dance|踊って|お知らせ|告知|コラボ配信|コラボ(?!.*(?:歌|曲|cover|mv|music))|instrumental|off\s*vocal|bgm|soundtrack|ost\b",
        flags=re.I,
    )
    include_pl = re.compile(
        r"オリジナル|オリ曲|original|歌ってみた|うたってみた|カバー|cover|music\s*video|\bmv\b|song|音楽|楽曲|歌動画|うた動画|うた(?![枠い])|歌(?![枠い])|single|album|ep\b|discography|release|midnight\s*grand\s*orchestra|mgo\b|music(?!\s*space)|参加楽曲|参加曲|タイアップ|コラボ曲|ソロ曲|テーマ曲",
        flags=re.I,
    )

    music_pls: list[tuple[str, str, str]] = []
    for pid, title in raw_pls:
        if not title or exclude_pl.search(title):
            continue
        if not include_pl.search(title):
            if unmatched_out is not None:
                unmatched_out.append((pid, title))
            continue
        tl = title.lower()
        if re.search(r"カバー|cover|歌ってみた|うたってみた", tl):
            hint = "cover"
        elif re.search(r"オリジナル|オリ曲|original|midnight\s*grand\s*orchestra|single|album|discography|release", tl):
            hint = "original"
        else:
            hint = "mixed"
        music_pls.append((pid, title, hint))
    return music_pls


def fetch_channel_releases_video_ids(
    channel_id: str,
    max_releases: int = 40,
    hints_out: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
    """
    扫描成员频道的 Releases 标签页（官方单曲/专辑发行音频），补齐缺少正式 MV 的原创发行曲。
    """
    ctx = YT_CLIENT_CTX
    ol_ids: list[str] = []
    seen_ol: set[str] = set()
    used_tokens: set[str] = set()
    continuation: str | None = None

    for page_idx in range(4):
        try:
            if page_idx == 0:
                br = yt_innertube_post(
                    "browse",
                    {"browseId": channel_id, "params": "EghyZWxlYXNlc_IGBQoDsgEA", "context": ctx},
                )
            else:
                if not continuation:
                    break
                br = yt_innertube_post("browse", {"continuation": continuation, "context": ctx})
        except Exception:
            break
        txt = json.dumps(br, ensure_ascii=False, separators=(",", ":"))
        added = 0
        for pid in re.findall(r'"(OLAK5uy_[A-Za-z0-9_-]+)"', txt):
            if pid not in seen_ol:
                seen_ol.add(pid)
                ol_ids.append(pid)
                added += 1
        if len(ol_ids) >= max_releases:
            break
        next_tok = None
        for tok in extract_continuation_tokens(br):
            if tok not in used_tokens:
                next_tok = tok
                used_tokens.add(tok)
                break
        continuation = next_tok if (next_tok and (page_idx == 0 or added > 0)) else None
        if not continuation:
            break

    rel_vids: list[str] = []
    seen_v: set[str] = set()
    for pid in ol_ids[:max_releases]:
        for vid in fetch_playlist_video_ids(pid, max_pages=2, hints_out=hints_out):
            if vid not in seen_v:
                seen_v.add(vid)
                rel_vids.append(vid)
    return rel_vids


def normalize_title_for_release_dedup(title: str) -> str:
    """规范化曲名用于 Releases 纯音频与正式 MV 的去重（防止同曲双收）。"""
    t = (title or "").lower()
    t = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", t)
    t = re.sub(r"[（(][^）)]*(?:official|mv|cover|original|ver\.?|short|topic|music\s*video|anime|full|live|3d|4k|prod\.?)[^）)]*[）)]", " ", t)
    # 去掉 " / 成员名" 尾部
    t = re.split(r"\s*[/／|｜]\s*", t)[0]
    t = re.sub(r"[\s\-_/／・♡♥☆!！?？「」『』\"'.,:~～|]+", "", t)
    return t


def scan_external_label_channels(
    members: dict[str, dict[str, Any]],
    existing_songs: dict[str, dict[str, Any]],
    lookup: dict[str, str],
    browse_hints: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """扫描外部唱片公司与音乐企划频道（THE FIRST TAKE / DECO*27 / HoneyWorks / Victor / TOY'S FACTORY / Universal 等）。"""
    ctx = YT_CLIENT_CTX
    found: dict[str, dict[str, Any]] = {}
    resolved_cache: dict[str, str] = {}

    for handle, queries in EXTERNAL_LABEL_SEARCH_TARGETS:
        bid = resolved_cache.get(handle, "")
        if not bid:
            try:
                u = "https://www.youtube.com/" + urllib.parse.quote(handle, safe="@.")
                res = yt_innertube_post("navigation/resolve_url", {"url": u, "context": ctx})
                bid = res.get("endpoint", {}).get("browseEndpoint", {}).get("browseId", "")
                resolved_cache[handle] = bid
            except Exception:
                continue
        if not bid:
            continue
        for q in queries:
            try:
                sres = yt_innertube_post(
                    "browse",
                    {"browseId": bid, "params": "EgZzZWFyY2jyBgQKAloA", "query": q, "context": ctx},
                )
            except Exception:
                continue
            local_hints: dict[str, dict[str, Any]] = {}
            extract_browse_video_hints(sres, local_hints)
            for vid, h in local_hints.items():
                if vid in CONFIRMED_NON_HOLO_VIDEO_IDS:
                    continue
                title = (h.get("title") or "").strip()
                if not title:
                    continue
                # 严禁凭单名子串（如 Suisei/Sora/Aqua/Marine）强行归属外部频道视频！仅允许严格全名或官方 Hololive 企划标识
                mentioned = extract_strict_holo_members(title, members)
                tl = title.lower()
                is_holo = bool(mentioned) or any(
                    k in tl for k in ("hololive", "ホロライブ", "holo*27", "blue journey", "midnight grand orchestra")
                )
                if not is_holo:
                    continue
                cur_h = browse_hints.setdefault(vid, {"title": "", "duration": 0, "isMusic": False, "views": 0, "channel": "", "publishDate": ""})
                for k in ("title", "duration", "views", "channel", "publishDate"):
                    if h.get(k) and not cur_h.get(k):
                        cur_h[k] = h[k]
                if h.get("isMusic"):
                    cur_h["isMusic"] = True
                if vid in existing_songs:
                    for mm in mentioned:
                        if mm in members and mm not in existing_songs[vid]["members"]:
                            existing_songs[vid]["members"].append(mm)
                    continue
                info = found.setdefault(vid, {"owners": [], "from_playlist": True, "pl_hints": {"original"}})
                for mm in mentioned:
                    if mm not in info["owners"]:
                        info["owners"].append(mm)
                if not info["owners"]:
                    info["owners"].append(None)
            time.sleep(0.15)
    return found


def fetch_video_duration_via_search(vid: str) -> tuple[int, int]:
    """通过免 BotGuard 的 InnerTube search 接口精准补全视频时长 (duration_sec, exact_views)。"""
    ctx = YT_CLIENT_CTX
    try:
        res = yt_innertube_post("search", {"query": vid, "context": ctx})
        hints: dict[str, dict[str, Any]] = {}
        extract_browse_video_hints(res, hints)
        h = hints.get(vid) or {}
        return int(h.get("duration") or 0), int(h.get("views") or 0)
    except Exception:
        return 0, 0


def fetch_playlist_video_ids(
    playlist_id: str,
    max_pages: int = 6,
    hints_out: dict[str, dict[str, Any]] | None = None,
) -> list[str]:
    """拉取单个 YouTube 播放列表内的全部视频 ID（支持超过 100 首的分页与标题/时长提示）。"""
    ctx = YT_CLIENT_CTX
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
    scan_releases: bool = True,
    dump_playlists_path: str = "",
) -> list[dict[str, Any]]:
    """
    三引擎 + 外部唱片补漏：
    直接并发扫描全部 77 位 Hololive 成员 + 官方总频道（Videos 全分页 + 官方音乐 Playlists 全分页 + Releases 去重补缺）
    以及外部唱片公司/音乐企划频道，把 Hololive Wiki 漏收录的原创/翻唱全部补齐。
    """
    print("[3.5/4] 启动全量多引擎复核：并发直扫全部 77 位成员 + 官方总频道（Videos + Playlists + Releases）+ 外部唱片企划...", flush=True)
    targets: list[tuple[str | None, str, str]] = []  # (member_id_or_None, handle, channelId)
    for mid, m in members.items():
        h, cid = extract_member_youtube_channel(mid, member_pages.get(m["wikiTitle"], ""))
        if h or cid:
            targets.append((mid, h, cid))
    for h, cid in OFFICIAL_GROUP_HANDLES:
        targets.append((None, h, cid))

    # 并发扫所有频道 Videos 列表 + 官方音乐 Playlists + Releases（同步收集标题/时长/播放量提示）
    scanned_video_count = 0
    scanned_playlist_count = 0
    scanned_releases_count = 0
    new_vids_meta: dict[str, dict[str, Any]] = {}
    browse_hints: dict[str, dict[str, Any]] = {}
    unmatched_playlists_all: list[dict[str, str]] = []
    hints_lock = threading.Lock()

    def scan_one(item: tuple[str | None, str, str]) -> tuple[str | None, list[str], list[tuple[str, str]], list[str]]:
        mid, h, cid = item
        local_hints: dict[str, dict[str, Any]] = {}
        local_unmatched: list[tuple[str, str]] = []
        resolved_cid, vids = fetch_channel_video_ids(h, cid, max_pages=CHANNEL_MAX_PAGES, hints_out=local_hints)
        pl_vids: list[tuple[str, str]] = []  # [(vid, hint)]
        rel_vids: list[str] = []
        if resolved_cid:
            for pid, _ptitle, hint in get_channel_music_playlists(resolved_cid, unmatched_out=local_unmatched):
                for pv in fetch_playlist_video_ids(pid, max_pages=PLAYLIST_MAX_PAGES, hints_out=local_hints):
                    pl_vids.append((pv, hint))
            if scan_releases and mid is not None:
                rel_vids = fetch_channel_releases_video_ids(resolved_cid, max_releases=35, hints_out=local_hints)
        with hints_lock:
            if local_unmatched:
                for pid, ptitle in local_unmatched:
                    unmatched_playlists_all.append({"member": mid or h, "playlistId": pid, "title": ptitle})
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
        return (mid, vids, pl_vids, rel_vids)

    release_candidates: list[tuple[str, str]] = []  # [(member_id, vid)]
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        for mid, vids, pl_vids, rel_vids in ex.map(scan_one, targets):
            scanned_video_count += len(vids)
            scanned_playlist_count += len(pl_vids)
            scanned_releases_count += len(rel_vids)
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
            if mid and rel_vids:
                for rv in rel_vids:
                    if rv not in existing_songs and rv not in new_vids_meta:
                        release_candidates.append((mid, rv))

    if dump_playlists_path and unmatched_playlists_all:
        Path(dump_playlists_path).write_text(
            json.dumps(unmatched_playlists_all, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"      已导出未命中规则的播放列表 {len(unmatched_playlists_all)} 个至 {dump_playlists_path}", flush=True)

    # 外部唱片公司与音乐企划频道精准检索补漏
    ext_found = scan_external_label_channels(members, existing_songs, lookup, browse_hints)
    if ext_found:
        print(f"      外部唱片/企划频道检索新增候选：{len(ext_found)} 首", flush=True)
        for vid, info in ext_found.items():
            if vid not in existing_songs and vid not in new_vids_meta:
                new_vids_meta[vid] = info

    # Releases 音频去重补缺：先构建每个成员已有正式曲目的规范化曲名集合，避免与正式 MV 重复两遍
    if release_candidates:
        existing_norm_by_member: dict[str, set[str]] = {}
        for vid, s in existing_songs.items():
            yt_c = cache.get(vid) or {}
            t_set = {
                normalize_title_for_release_dedup(s.get("title", "")),
                normalize_title_for_release_dedup(yt_c.get("ytTitle", "")),
            }
            for mm in s.get("members") or []:
                existing_norm_by_member.setdefault(mm, set()).update(x for x in t_set if len(x) >= 3)
        for vid, info in new_vids_meta.items():
            ht = normalize_title_for_release_dedup(browse_hints.get(vid, {}).get("title", ""))
            if len(ht) >= 3:
                for mm in info["owners"]:
                    if mm:
                        existing_norm_by_member.setdefault(mm, set()).add(ht)

        rel_exclude_pat = re.compile(
            r"instrumental|off\s*vocal|オフボーカル|inst\.|カラオケ|karaoke|remix|short\s*ver|tv\s*size|sped\s*up|slowed|8bit|piano\s*ver|acoustic\s*ver|live\s*ver|commentary|トーク|ドラマ|voice\s*drama|bgm|ost\b",
            flags=re.I,
        )
        rel_added = 0
        for mid, rv in release_candidates:
            if rv in new_vids_meta:
                continue
            h = browse_hints.get(rv, {})
            htitle = (h.get("title") or "").strip()
            hdur = int(h.get("duration") or 0)
            if not htitle or rel_exclude_pat.search(htitle):
                continue
            if hdur and (hdur < 75 or hdur > 600):
                continue
            norm_t = normalize_title_for_release_dedup(htitle)
            if len(norm_t) < 3:
                continue
            member_known = existing_norm_by_member.get(mid, set())
            if norm_t in member_known or any((norm_t in kt or kt in norm_t) for kt in member_known if len(kt) >= 4):
                continue
            member_known.add(norm_t)
            new_vids_meta[rv] = {"owners": [mid], "from_playlist": True, "pl_hints": {"original"}}
            rel_added += 1
        print(f"      Releases 音频去重补缺（无 MV 发行单曲/专辑曲）：+{rel_added} 首（已过滤伴奏与已有 MV 重复项）", flush=True)

    # 先用 browse 列表自带的标题、时长与 YouTube 官方 MUSIC 徽章做精准预过滤，彻底剔除数千条杂谈/游戏/HoloGra/会员限定！
    pl_hard_exclude = (
        "teaser", "trailer", "preview", "ティザー", "予告", "クロスフェード", "crossfade",
        "xfd", "digest", "ダイジェスト", "making", "メイキング", "歌枠", "karaoke",
        "お知らせ", "告知", "short ver", "cm】", "【cm", "宝くじ", "コラボ配信",
        "ホロぐら", "hologra", "切り抜き", "clip", "asmr", "雑談", "talk",
        "メン限", "メンバー限定", "members only", "member only", "instrumental",
        "off vocal", "オフボーカル", "コール練習", "call practice", "舞台裏",
        "#holoenomen", "#holoenprelude", "#holocouncil", "デビューpv", "debut pv",
        "enreco", "enigmatic recollection", "original soundtrack", "【ost】",
        "bars & beatdowns", "30分耐久", "耐久", "celebration video",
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
        f"      频道复核共扫出 Videos {scanned_video_count} 条 + 官方音乐歌单 {scanned_playlist_count} 条 + Releases {scanned_releases_count} 条，预筛真音乐候选：{len(candidate_vids)} 个",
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
            prev_cache = cache.get(vid) or {}
            preserved_en = (prev_cache.get("titleEn") or "").strip()
            if not preserved_en and prev_cache.get("ytTitle") and prev_cache.get("ytTitle") != h["title"]:
                preserved_en = str(prev_cache.get("ytTitle")).strip()
            cache[vid] = {
                "videoId": vid,
                "ok": True,
                "views": int(h["views"]),
                "ytTitle": h["title"],
                "titleJa": h["title"],
                **({"titleEn": preserved_en} if preserved_en else {}),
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
                    prev_c = cache.get(vid) or {}
                    if meta.get("ok"):
                        if prev_c.get("titleEn") and not meta.get("titleEn"):
                            meta["titleEn"] = prev_c["titleEn"]
                        elif prev_c.get("ytTitle") and prev_c.get("ytTitle") != meta.get("titleJa") and not meta.get("titleEn"):
                            meta["titleEn"] = prev_c["ytTitle"]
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

        if vid in CONFIRMED_NON_HOLO_VIDEO_IDS:
            continue
        song_members = [o for o in owners if o and o in members]
        for mm in extract_strict_holo_members(yt_title, members):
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
    # 注意：不硬判「おちゃめ機能」「ホロライブ言えるかな」——单人翻唱/原唱归个人，多人版自然会命中 >=2 成员或「全員」「合唱」
    multi_group_pat = re.compile(
        r"全員|(?<!\d)[2-9]\d*人で|合唱|hoshimatic\s*project|umisea|micomet|startend|soraz|"
        r"blue\s*journey|negi☆u|shiranui\s*kensetsu|しらけん|いろはにほへっと|あやふぶみ|"
        r"hololive\s*idol\s*project|hololive\s*summer|can\s*you\s*do\s*the\s*hololive|"
        r"shiny\s*smily\s*story|our\s*bright\s*parade|dreaming\s*days|prism\s*melody|"
        r"ほろふぁいぶ|weatherplanet|beyond\s*the\s*stage\s*ver",
        flags=re.I,
    )
    if multi_group_pat.search(t_no_tags):
        return True

    # 2. 与外社歌手的明确双人/多人合唱（如「星街すいせい×葛葉」「戌亥とこ × 星街すいせい」「96猫＆百鬼あやめ」）
    #    严格排除纯制作人/编曲人/Remix/品牌联名及歌名自带 ×（如 Gimme×Gimme），单 Vocal 一律归个人！
    producer_kws = (
        "taku inoue", "maisondes", "deco*27", "syudou", "sasakure", "giga", "teddyloid",
        "midnight grand orchestra", "natori", "なとり", "ayase", "kanaria", "pinocchiop",
        "ピノキオピー", "ツミキ", "なきそ", "すりぃ", "じん", "jin", "kemu", "horie", "堀江晶太",
        "hachioji", "八王子p", "ナユタン星人", "キノシタ", "iosys", "まふまふ", "honeyworks",
        "夏代孝明", "camellia", "かめりあ", "ナナヲアカリ", "zutomayo", "ずっと真夜中でいいのに",
        "boogey voxx", "エンターグラム", "るるどらいおん",
        "casey edwards", "redshift", "kira", "fake type", "takuya yamanaka", "assc",
        "collaboration", "remix", "prod.", "arranged by", "feat. 初音ミク", "feat. miku",
    )
    ch_low = (channel or "").lower()
    if any(p in tl or p in ch_low for p in producer_kws):
        return False
    if song.get("type") == "cover":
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

    # 1. 从 YouTube 标题中严格补全参与的 Hololive 成员（仅限完整全名/日文全名，废除单名子串防撞车）
    if yt_title:
        title_members = (
            extract_strict_holo_members(yt_title, members)
            if members is not None
            else []
        )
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
    if song.get("id") in CONFIRMED_NON_HOLO_VIDEO_IDS:
        return True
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
        for kw in ("hololive", "ホロライブ", "dev_is", "regloss", "flow glow", "azki", "irys", "fuwamoco")
    ):
        return False
    # 频道名包含已知成员严格全名/日文全名时放行
    if extract_strict_holo_members(ch, members):
        return False
    # 标题带明显翻唱 / 合唱 / hololive 官方标识且同时出现严格成员全名或 hololive 字样才放行
    has_cover_kw = any(kw in t_low for kw in ("cover", "歌ってみた", "歌ってみ", "合唱", "covered", "翻唱", "コラボ"))
    has_holo_kw = any(kw in t_low for kw in ("hololive", "ホロライブ")) or bool(extract_strict_holo_members(yt_title, members))
    if has_holo_kw and (has_cover_kw or "hololive" in t_low or "ホロライブ" in t_low):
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
    args = parser.parse_args()

    global CHANNEL_MAX_PAGES, PLAYLIST_MAX_PAGES
    if args.max_pages == 0:
        CHANNEL_MAX_PAGES = 500
        PLAYLIST_MAX_PAGES = 100
    else:
        CHANNEL_MAX_PAGES = max(1, args.max_pages)

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[1/4] 初始化完成，代理设置：{PROXY_URL or '直连'}", flush=True)

    if args.backfill_ja:
        if not OUTPUT_PATH.exists():
            raise FileNotFoundError(f"未找到 {OUTPUT_PATH}，请先运行全量抓取。")
        payload = json.loads(OUTPUT_PATH.read_text(encoding="utf-8"))
        songs_list: list[dict[str, Any]] = payload.get("songs") or []
        cache: dict[str, dict[str, Any]] = {}
        if CACHE_PATH.exists():
            try:
                cache = json.loads(CACHE_PATH.read_text(encoding="utf-8"))
            except Exception:
                cache = {}

        target_songs = songs_list[: args.limit] if args.limit > 0 else songs_list
        lock_ja = threading.Lock()

        def save_cache_ja() -> None:
            tmp = CACHE_PATH.with_suffix(".tmp")
            tmp.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
            tmp.replace(CACHE_PATH)

        # Phase 1: oEmbed (Accept-Language: ja) 全量极速获取日文原生标题（0 限流）
        to_fetch_titles: list[str] = []
        for s in target_songs:
            vid = str(s.get("id") or "")
            if not vid:
                continue
            ce = cache.get(vid) or {}
            if args.force_backfill_ja or not ce.get("jaFetchedAt") or not ce.get("titleJa"):
                to_fetch_titles.append(vid)

        title_workers = max(4, min(args.workers, 16))
        print(
            f"[Backfill-JA Phase 1/2] 主曲库共 {len(songs_list)} 首（本次范围 {len(target_songs)} 首），"
            f"命中 title_ja 缓存 {len(target_songs) - len(to_fetch_titles)} 首，待 oEmbed(ja) 拉取 {len(to_fetch_titles)} 首（{title_workers} 并发）...",
            flush=True,
        )
        done_t = 0
        ok_t = 0
        t_t = time.time()
        if to_fetch_titles:
            with concurrent.futures.ThreadPoolExecutor(max_workers=title_workers) as ex:
                fmap = {ex.submit(fetch_youtube_title_ja_oembed, vid): vid for vid in to_fetch_titles}
                for fut in concurrent.futures.as_completed(fmap):
                    vid = fmap[fut]
                    ok, title_ja, _author = fut.result()
                    with lock_ja:
                        prev = cache.get(vid) or {}
                        if ok and title_ja:
                            old_yt = (prev.get("ytTitle") or "").strip()
                            prev_en = (prev.get("titleEn") or "").strip()
                            updated = dict(prev)
                            if not prev_en and old_yt and old_yt != title_ja:
                                updated["titleEn"] = old_yt
                            updated["titleJa"] = title_ja
                            updated["jaFetchedAt"] = int(time.time())
                            updated.pop("jaLastError", None)
                            cache[vid] = updated
                            ok_t += 1
                        else:
                            updated = dict(prev)
                            updated["jaLastError"] = _author or "oembed_failed"
                            cache[vid] = updated
                        done_t += 1
                        if done_t % 250 == 0 or done_t == len(to_fetch_titles):
                            rate = done_t / max(time.time() - t_t, 0.1)
                            print(
                                f"      [Phase 1 title_ja] 进度 {done_t}/{len(to_fetch_titles)} ({done_t*100/len(to_fetch_titles):.1f}%) | "
                                f"成功 {ok_t} | 速度 {rate:.1f}/s",
                                flush=True,
                            )
                            save_cache_ja()

        # Phase 2: 温和并发 InnerTube next (hl=ja/gl=JP, WEB+MWEB 双栈容错) 提取简介开头双语别名
        # 优先排序：本次标题发生本地化变化(title_ja != old_title) > 缺少 ytTitle/原纯ASCII > 播放量高
        def _desc_priority(s: dict[str, Any]) -> tuple[int, int, int]:
            vid = str(s.get("id") or "")
            ce = cache.get(vid) or {}
            old_t = (s.get("title") or "").strip()
            new_ja = (ce.get("titleJa") or "").strip()
            changed = 1 if (new_ja and new_ja != old_t) else 0
            ascii_old = 1 if (old_t and all(ord(c) < 128 for c in old_t)) else 0
            return (-changed, -ascii_old, -int(s.get("views") or 0))

        desc_candidates = sorted(target_songs, key=_desc_priority)
        to_fetch_desc: list[tuple[str, str, str]] = []
        for s in desc_candidates:
            vid = str(s.get("id") or "")
            if not vid:
                continue
            ce = cache.get(vid) or {}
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
        done_d = 0
        ok_d = 0
        alias_hits_d = 0
        t_d = time.time()

        def _fetch_desc_paced(item: tuple[str, str, str]) -> tuple[str, bool, str, list[str]]:
            vid, t_ja, t_en = item
            time.sleep(0.08)
            ok, found_title, als = fetch_youtube_desc_aliases_via_next(vid, title_ja=t_ja, title_en=t_en)
            return vid, ok, found_title, als

        if to_fetch_desc:
            with concurrent.futures.ThreadPoolExecutor(max_workers=desc_workers) as ex:
                fmap = {ex.submit(_fetch_desc_paced, item): item[0] for item in to_fetch_desc}
                for fut in concurrent.futures.as_completed(fmap):
                    vid, ok, found_title, als = fut.result()
                    with lock_ja:
                        prev = cache.get(vid) or {}
                        updated = dict(prev)
                        if ok:
                            updated["descAliases"] = als
                            updated["descFetchedAt"] = int(time.time())
                            updated.pop("descLastError", None)
                            if found_title and not updated.get("titleJa"):
                                updated["titleJa"] = found_title
                                updated["jaFetchedAt"] = int(time.time())
                            ok_d += 1
                            if als:
                                alias_hits_d += 1
                        else:
                            updated["descLastError"] = "next_403_or_err"
                        cache[vid] = updated
                        done_d += 1
                        if done_d % 50 == 0 or done_d == len(to_fetch_desc):
                            rate = done_d / max(time.time() - t_d, 0.1)
                            print(
                                f"      [Phase 2 aliases] 进度 {done_d}/{len(to_fetch_desc)} ({done_d*100/len(to_fetch_desc):.1f}%) | "
                                f"成功 {ok_d} | 含简介别名 {alias_hits_d} | 速度 {rate:.1f}/s",
                                flush=True,
                            )
                            save_cache_ja()

        # 预构建同成员主标题紧凑索引，防止把 Wiki 历史错行污染的 ytTitle（如 Soar 的 ytTitle="ZIG-ZAG"）混入 aliases
        member_primary_compacts: dict[str, list[tuple[str, str]]] = {}
        for s in songs_list:
            vid_i = str(s.get("id") or "")
            ce_i = cache.get(vid_i) or {}
            tja_i = (ce_i.get("titleJa") or s.get("title_ja") or s.get("title") or "").strip()
            # 去掉常见括注与 " / 成员" 尾部得到主歌名紧凑串
            base_i = re.sub(r"【[^】]*】|\[[^\]]*\]|\([^)]*\)|（[^）]*）", " ", tja_i)
            base_i = re.split(r"\s*[/／|｜]\s*", base_i)[0]
            comp_i = _compact_cmp(base_i)
            if len(comp_i) >= 3:
                for mm in (s.get("members") or []):
                    member_primary_compacts.setdefault(mm, []).append((vid_i, comp_i))

        populated_ja = 0
        changed_primary_title = 0
        populated_aliases = 0
        desc_alias_songs = 0
        enriched_aliases_total = 0

        for s in songs_list:
            vid = str(s.get("id") or "")
            ce = cache.get(vid) or {}
            old_title = (s.get("title") or "").strip()
            old_title_en = (s.get("title_en") or "").strip()
            old_yt_sub = (s.get("ytTitle") or "").strip()

            fetched_ja = (ce.get("titleJa") or "").strip()
            if fetched_ja:
                title_ja = fetched_ja
                populated_ja += 1
            else:
                title_ja = (s.get("title_ja") or old_title).strip()

            # 保留原英文/罗马音标题到 title_en
            if old_title_en:
                title_en = old_title_en
            elif old_title and old_title != title_ja:
                title_en = old_title
            elif (ce.get("titleEn") or "").strip():
                title_en = (ce.get("titleEn") or "").strip()
            else:
                title_en = old_title

            if title_ja and title_ja != old_title:
                changed_primary_title += 1

            raw_desc_aliases = ce.get("descAliases") or []
            # 二次兜底校验：确保即使旧缓存未重抓也能过滤掉噪声/非法别名（如 Provided to YouTube / MIX / Singer:）
            seen_da: set[str] = set()
            for base_t in (title_ja, title_en):
                bt = _clean_alias_candidate(base_t)
                if bt:
                    seen_da.add(bt.lower())
            desc_aliases = []
            for da in raw_desc_aliases:
                cda = _clean_alias_candidate(str(da or ""))
                if _is_valid_alias_candidate(cda, seen_da):
                    seen_da.add(cda.lower())
                    desc_aliases.append(cda)
            if desc_aliases:
                desc_alias_songs += 1

            # 校验历史 ytTitle 是否撞车同成员另一首歌的主标题（防 Wiki 历史错链污染 aliases）
            extra_sub: list[str] = []
            if old_yt_sub and old_yt_sub.lower() != title_ja.lower():
                ytt_head = re.split(r"\s*[\(（]", old_yt_sub)[0]
                ytt_c = _compact_cmp(ytt_head)
                self_c = _compact_cmp(title_ja) + " " + _compact_cmp(title_en)
                conflicts_other = False
                if len(ytt_c) >= 3 and ytt_c not in self_c:
                    for mm in (s.get("members") or []):
                        for other_vid, other_comp in member_primary_compacts.get(mm, []):
                            if other_vid != vid and other_comp == ytt_c:
                                conflicts_other = True
                                break
                        if conflicts_other:
                            break
                if not conflicts_other:
                    extra_sub.append(old_yt_sub)

            # 仅合并经过高精度校验的简介别名与无冲突副标题，彻底清除旧版本遗留的脏别名
            merged_aliases = merge_song_aliases(desc_aliases, extra_sub)
            ja_norm = re.sub(r"\s+", " ", title_ja).strip().lower()
            merged_aliases = [a for a in merged_aliases if re.sub(r"\s+", " ", a).strip().lower() != ja_norm]

            s["title"] = title_ja or old_title
            s["title_ja"] = title_ja
            s["title_en"] = title_en
            s["aliases"] = merged_aliases
            if merged_aliases:
                populated_aliases += 1
                enriched_aliases_total += len(merged_aliases)

        payload["updatedAt"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        json_text = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        tmp_json = OUTPUT_PATH.with_suffix(".json.tmp")
        tmp_json.write_text(json_text, encoding="utf-8")
        tmp_json.replace(OUTPUT_PATH)
        safe_js = json_text.replace("</", "<\\/")
        tmp_js = (DATA_DIR / "songs.js").with_suffix(".js.tmp")
        tmp_js.write_text(f"window.__HOLO_MUSIC_DATA__={safe_js};\n", encoding="utf-8")
        tmp_js.replace(DATA_DIR / "songs.js")
        save_cache_ja()

        print(
            f"[Backfill-JA] 完成！总曲目保持 {len(songs_list)} 首（0 删改）；\n"
            f"  - 成功获取原生 title_ja：{populated_ja} 首（其中主标题由英文/本地化修正为日文原生：{changed_primary_title} 首）\n"
            f"  - 简介提取出双语别名曲目：{desc_alias_songs} 首\n"
            f"  - 合并后具备 aliases 曲目：{populated_aliases} 首（累计别名 {enriched_aliases_total} 条）",
            flush=True,
        )
        return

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
                    prev_c = cache.get(vid) or {}
                    if meta.get("ok"):
                        if prev_c.get("titleEn") and not meta.get("titleEn"):
                            meta["titleEn"] = prev_c["titleEn"]
                        elif prev_c.get("ytTitle") and prev_c.get("ytTitle") != meta.get("titleJa") and not meta.get("titleEn"):
                            meta["titleEn"] = prev_c["ytTitle"]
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

    # Step 3.5: 多引擎补漏 — 全员 77 官方频道 + 官方总频道（Videos + Playlists + Releases）+ 外部唱片企划频道
    yt_extra_records = scan_holo_youtube_channels(
        members=members,
        member_pages=member_pages,
        existing_songs=songs_map,
        lookup=lookup,
        cache=cache,
        workers=args.workers,
        refresh_views=args.refresh_views,
        ttl_sec=ttl_sec,
        scan_releases=not args.no_releases,
        dump_playlists_path=args.dump_playlists,
    )
    if yt_extra_records:
        raw_records.extend(yt_extra_records)
        songs_map = merge_song_records(raw_records, members)
        all_vids = list(songs_map.keys())
        save_cache()

    # Step 3.8: 精准刷新所有 fromBrowse 粗略播放量/近似日期与缺失时长（duration=0）
    if args.refine_approx:
        approx_vids: list[str] = []
        for vid in all_vids:
            yt = cache.get(vid)
            if not yt or not yt.get("ok"):
                continue
            v_num = int(yt.get("views") or 0)
            pub = str(yt.get("publishDate") or "")
            is_approx_views = bool(yt.get("fromBrowse")) or (v_num >= 100_000 and v_num % 10_000 == 0)
            is_missing_date = not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pub)
            if is_approx_views or is_missing_date:
                approx_vids.append(vid)

        if approx_vids:
            gentle_w = min(args.workers, 6)
            print(f"[3.8a] 正在精准刷新 {len(approx_vids)} 首粗略播放量/近似日期曲目（{gentle_w} 并发，保留已有时长）...", flush=True)
            done_a = 0
            ok_a = 0
            t_a = time.time()
            with concurrent.futures.ThreadPoolExecutor(max_workers=gentle_w) as ex:
                fmap = {
                    ex.submit(fetch_youtube_video_meta, vid, int(cache.get(vid, {}).get("duration") or 0)): vid
                    for vid in approx_vids
                }
                for fut in concurrent.futures.as_completed(fmap):
                    vid = fmap[fut]
                    meta = fut.result()
                    with lock:
                        if meta.get("ok") and int(meta.get("views") or 0) > 0:
                            old_dur = int(cache.get(vid, {}).get("duration") or 0)
                            if not meta.get("duration") and old_dur:
                                meta["duration"] = old_dur
                            meta.pop("fromBrowse", None)
                            cache[vid] = meta
                            ok_a += 1
                        done_a += 1
                        if done_a % 100 == 0 or done_a == len(approx_vids):
                            rate = done_a / max(time.time() - t_a, 0.1)
                            print(f"      精准播放量进度 {done_a}/{len(approx_vids)} ({done_a*100/len(approx_vids):.1f}%) | 成功 {ok_a} | 速度 {rate:.1f}/s", flush=True)
                            save_cache()

        dur_zero_vids = [
            vid for vid in all_vids
            if cache.get(vid, {}).get("ok") and int(cache.get(vid, {}).get("duration") or 0) <= 0
        ]
        if dur_zero_vids:
            gentle_w = min(args.workers, 6)
            print(f"[3.8b] 正在为 {len(dur_zero_vids)} 首缺失时长曲目补全精确 duration（{gentle_w} 并发）...", flush=True)
            done_d = 0
            ok_d = 0
            t_d = time.time()
            with concurrent.futures.ThreadPoolExecutor(max_workers=gentle_w) as ex:
                fmap = {ex.submit(fetch_video_duration_via_search, vid): vid for vid in dur_zero_vids}
                for fut in concurrent.futures.as_completed(fmap):
                    vid = fmap[fut]
                    dur_s, exact_v = fut.result()
                    with lock:
                        if dur_s > 0:
                            cache[vid]["duration"] = dur_s
                            ok_d += 1
                        if exact_v > 0 and cache[vid].get("fromBrowse"):
                            cache[vid]["views"] = exact_v
                        done_d += 1
                        if done_d % 60 == 0 or done_d == len(dur_zero_vids):
                            rate = done_d / max(time.time() - t_d, 0.1)
                            print(f"      时长补全进度 {done_d}/{len(dur_zero_vids)} ({done_d*100/len(dur_zero_vids):.1f}%) | 成功 {ok_d} | 速度 {rate:.1f}/s", flush=True)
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

    # 绝对排除的非音乐强黑名单（即使命中 MV/Full ver 等词也不放行）
    hard_non_music_override = re.compile(
        r"コール練習|call\s*practice|デビュー\s*pv|debut\s*pv|#holoenomen|#holoenprelude|#holocouncil|"
        r"bars\s*&\s*beatdowns|original\s*soundtrack|【ost】|\[ost\]|舞台裏|30分耐久|耐久動画|"
        r"enigmatic\s*recollection|#enreco|celebration\s*video|fes\.[^\n]*pv\b|クロスフェード|crossfade|\bxfd\b|"
        r"instrumental|off\s*vocal|オフボーカル|album\s*-\s*「[^」]+」[^\n]*release\s*\(",
        flags=re.I,
    )
    # 明确的“非音乐视频”黑名单（防止 YouTube 因背景 BGM 挂 MUSIC 音符徽章把服装披露/预告/总集篇/游戏集锦误收进来）
    strong_music_guard = re.compile(
        r"\bmv\b|【mv|\[mv|\(mv|music video|lyric video|performance video|歌ってみた|うたってみた|歌ってみ|"
        r"cover|カバー|オリジナル曲|オリジナルソング|オリジナル楽曲|original song|original mv|original anime|"
        r"1st single|2nd single|3rd single|theme song|テーマソング|主題歌|\(official\)|（official）|"
        r"【official】|\[official\]|\(original\)|（original）|【オリジナル|\[original|full mv|full ver|"
        r"合唱|アカペラ|1chorus|band live|ライブ映像|歌って(?:mmdで)?踊ってみた|cooking song|ソング|song♪|acoustic version|"
        r"the\s*first\s*take",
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
        if hard_non_music_override.search(yt_t):
            continue
        if non_music_blacklist.search(yt_t) and not strong_music_guard.search(yt_t):
            continue

        if is_likely_mislinked_original_mv(song, yt, known_holo_channels, members):
            skipped_mislinked.append((vid, yt.get("channel", ""), yt.get("ytTitle", ""), int(yt["views"])))
            continue

        refine_collab_by_yt_meta(song, yt, lookup, members=members)

        # 应用人工精确兜底表（优先于自动猜测）
        if vid in MANUAL_SONG_FIXES:
            fix = MANUAL_SONG_FIXES[vid]
            for fk, fv in fix.items():
                song[fk] = list(fv) if isinstance(fv, list) else fv
            song["collabNote"] = ("合作原创" if song["type"] == "original" else "合作翻唱") if song["isCollab"] else ""

        # 如果合作曲归属成员列表为空但有明确单人归属且不是官方合集，保留；单人曲必须有唯一成员
        solo_member = song["members"][0] if (not song["isCollab"] and len(song["members"]) == 1) else None
        if not song["isCollab"] and not solo_member:
            song["isCollab"] = True

        # 主标题严格锁定 YouTube 日文原生标题（title_ja），同时保留原英文/罗马音标题（title_en）与简介双语别名（aliases）
        yt_official_title = (yt.get("titleJa") or yt.get("ytTitle") or "").strip()
        wiki_clean = (song["title"] or "").strip().lstrip("/").strip()
        display_title = yt_official_title or wiki_clean or vid
        title_ja = yt_official_title or display_title
        title_en = (yt.get("titleEn") or "").strip() or (
            wiki_clean if (wiki_clean and wiki_clean != title_ja) else title_ja
        )
        sub_title = wiki_clean if (wiki_clean and wiki_clean != display_title and wiki_clean.lower() not in display_title.lower()) else ""
        desc_aliases = yt.get("descAliases") or []
        merged_aliases = merge_song_aliases(desc_aliases, [sub_title] if sub_title else [])
        ja_norm = re.sub(r"\s+", " ", title_ja).strip().lower()
        merged_aliases = [a for a in merged_aliases if re.sub(r"\s+", " ", a).strip().lower() != ja_norm]
        # 优先使用 YouTube 官方发布日期
        pub_date = yt.get("publishDate") or song.get("releaseDate") or ""

        final_songs.append(
            {
                "id": vid,
                "title": display_title,
                "title_ja": title_ja,
                "title_en": title_en,
                "aliases": merged_aliases,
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
    tmp_json = OUTPUT_PATH.with_suffix(".json.tmp")
    tmp_json.write_text(json_text, encoding="utf-8")
    tmp_json.replace(OUTPUT_PATH)
    safe_js = json_text.replace("</", "<\\/")
    tmp_js = (DATA_DIR / "songs.js").with_suffix(".js.tmp")
    tmp_js.write_text(f"window.__HOLO_MUSIC_DATA__={safe_js};\n", encoding="utf-8")
    tmp_js.replace(DATA_DIR / "songs.js")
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
