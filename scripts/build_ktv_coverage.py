#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build Hololive song <-> Bilibili KTV subtitle coverage mapping.

Generates:
  - assets/ktv_coverage.js (window.__HOLO_KTV_COVERAGE__) for offline-safe static site rendering.
  - Optional audit JSON/Markdown report via --report-md / --report-json.

Distinguishes strictly between:
  - exact: same song AND matching Hololive singer(s) / group
  - other: same song title, different Hololive singer(s) / cover version
  - unmatched: KTV video did not confidently match any entry in data/songs.json

Supports MANUAL_LINKS and MANUAL_IGNORE overrides (similar to ktv_singers.MANUAL).
"""

from __future__ import annotations

import argparse
import datetime
import difflib
import json
import re
import sys
import unicodedata
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import ktv_singers  # noqa: E402

try:
    import pykakasi as _pykakasi  # type: ignore
    _KAKASI = _pykakasi.kakasi()
    ROMAJI_ENGINE = "pykakasi"
except Exception:
    _KAKASI = None
    ROMAJI_ENGINE = "local_kana_romaji"

# 77 位 Hololive 成员内部统一 member_id（slug）映射表：杜绝多语种名/简称子串碰运气
MEMBER_CANONICAL_TO_ID: dict[str, str] = {
    "Nekomata Okayu": "okayu",
    "Shirakami Fubuki": "fubuki",
    "Ookami Mio": "mio",
    "Inugami Korone": "korone",
    "Hoshimachi Suisei": "suisei",
    "Tokino Sora": "sora",
    "Sakura Miko": "miko",
    "AZKi": "azki",
    "Roboco": "roboco",
    "Natsuiro Matsuri": "matsuri",
    "Akai Haato": "haato",
    "Aki Rosenthal": "aki",
    "Hitomi Chris": "chris",
    "Yozora Mel": "mel",
    "Minato Aqua": "aqua",
    "Murasaki Shion": "shion",
    "Nakiri Ayame": "ayame",
    "Oozora Subaru": "subaru",
    "Yuzuki Choco": "choco",
    "Houshou Marine": "marine",
    "Usada Pekora": "pekora",
    "Shiranui Flare": "flare",
    "Shirogane Noel": "noel",
    "Uruha Rushia": "rushia",
    "Amane Kanata": "kanata",
    "Tokoyami Towa": "towa",
    "Tsunomaki Watame": "watame",
    "Himemori Luna": "luna",
    "Kiryu Coco": "coco",
    "Omaru Polka": "polka",
    "Momosuzu Nene": "nene",
    "Shishiro Botan": "botan",
    "Yukihana Lamy": "lamy",
    "Mano Aloe": "aloe",
    "Takane Lui": "lui",
    "La+ Darknesss": "laplus",
    "Sakamata Chloe": "chloe",
    "Hakui Koyori": "koyori",
    "Kazama Iroha": "iroha",
    "Kikirara Vivi": "vivi",
    "Koganei Niko": "niko",
    "Rindo Chihaya": "chihaya",
    "Isaki Riona": "riona",
    "Mizumiya Su": "su",
    "Otonose Kanade": "kanade",
    "Todoroki Hajime": "hajime",
    "Juufuutei Raden": "raden",
    "Hiodoshi Ao": "ao",
    "Ichijou Ririka": "ririka",
    "Moona Hoshinova": "moona",
    "Ayunda Risu": "risu",
    "Airani Iofifteen": "iofi",
    "Kureiji Ollie": "ollie",
    "Pavolia Reine": "reine",
    "Anya Melfissa": "anya",
    "Kobo Kanaeru": "kobo",
    "Vestia Zeta": "zeta",
    "Kaela Kovalskia": "kaela",
    "Nerissa Ravencroft": "nerissa",
    "FUWAMOCO": "fuwamoco",
    "Koseki Bijou": "bijou",
    "Shiori Novella": "shiori",
    "Gigi Murin": "gigi",
    "Elizabeth Rose Bloodflame": "elizabeth",
    "Cecilia Immergreen": "cecilia",
    "Raora Panthera": "raora",
    "Mori Calliope": "calliope",
    "Gawr Gura": "gura",
    "Takanashi Kiara": "kiara",
    "Ninomae Ina'nis": "ina",
    "Watson Amelia": "amelia",
    "Hakos Baelz": "baelz",
    "IRyS": "irys",
    "Nanashi Mumei": "mumei",
    "Ouro Kronii": "kronii",
    "Ceres Fauna": "fauna",
    "Tsukumo Sana": "sana",
}
MEMBER_ID_TO_CANONICAL: dict[str, str] = {v: k for k, v in MEMBER_CANONICAL_TO_ID.items()}

# 额外常见别名（含中文/日文/英文简称/常见拼写变体）-> 内部 member_id
_EXTRA_MEMBER_ALIASES: dict[str, list[str]] = {
    "okayu": ["猫又おかゆ", "猫又小粥", "おかゆ", "okayu"],
    "fubuki": ["白上フブキ", "白上吹雪", "フブキ", "fubuki"],
    "mio": ["大神ミオ", "大神澪", "ミオ", "mio"],
    "korone": ["戌神ころね", "戌神沁音", "ころね", "korone"],
    "suisei": ["星街すいせい", "星街彗星", "すいせい", "suisei"],
    "sora": ["ときのそら", "时乃空", "時乃空", "そら", "sora"],
    "miko": ["さくらみこ", "樱巫女", "櫻巫女", "みこ", "miko"],
    "azki": ["azki", "あずき"],
    "roboco": ["ロボ子さん", "ロボ子", "萝卜子", "robocosan", "roboco-san", "roboco"],
    "matsuri": ["夏色まつり", "夏色祭", "まつり", "matsuri"],
    "haato": ["赤井はあと", "赤井心", "はあちゃま", "haachama", "haato"],
    "aki": ["アキ・ローゼンタール", "アキロゼ", "亚绮·罗森塔尔", "akirose", "aki"],
    "chris": ["人見クリス", "人见克里斯", "chris"],
    "mel": ["夜空メル", "夜空梅露", "メル", "mel"],
    "aqua": ["湊あくあ", "凑あくあ", "凑阿库娅", "湊阿库娅", "あくあ", "aqua"],
    "shion": ["紫咲シオン", "紫咲诗音", "シオン", "shion"],
    "ayame": ["百鬼あやめ", "百鬼绫目", "あやめ", "ayame"],
    "subaru": ["大空スバル", "大空昴", "スバル", "subaru"],
    "choco": ["癒月ちょこ", "愈月巧可", "ちょこ", "choco"],
    "marine": ["宝鐘マリン", "宝钟玛琳", "寶鐘瑪琳", "マリン", "marine"],
    "pekora": ["兎田ぺこら", "兔田佩克拉", "ぺこら", "pekora"],
    "flare": ["不知火フレア", "不知火芙蕾雅", "フレア", "flare"],
    "noel": ["白銀ノエル", "白银诺艾尔", "ノエル", "noel"],
    "rushia": ["潤羽るしあ", "润羽露西娅", "るしあ", "rushia"],
    "kanata": ["天音かなた", "天音彼方", "かなた", "kanata"],
    "towa": ["常闇トワ", "常暗永远", "常暗永遠", "トワ", "towa"],
    "watame": ["角巻わため", "角卷绵芽", "わため", "watame"],
    "luna": ["姫森ルーナ", "姬森璐娜", "ルーナ", "luna"],
    "coco": ["桐生ココ", "桐生可可", "ココ", "coco"],
    "polka": ["尾丸ポルカ", "尾丸波尔卡", "ポルカ", "polka"],
    "nene": ["桃鈴ねね", "桃铃音音", "ねね", "nene"],
    "botan": ["獅白ぼたん", "狮白牡丹", "ぼたん", "botan"],
    "lamy": ["雪花ラミィ", "雪花菈米", "ラミィ", "lamy"],
    "aloe": ["魔乃アロエ", "魔乃阿萝耶", "アロエ", "aloe"],
    "lui": ["鷹嶺ルイ", "鹰岭琉依", "ルイ", "lui"],
    "laplus": ["ラプラス・ダークネス", "ラプラス", "拉普拉斯", "拉普拉斯·达克尼斯", "laplus", "la+ darkness", "laplus darknesss"],
    "chloe": ["沙花叉クロヱ", "沙花叉克洛伊", "クロヱ", "chloe"],
    "koyori": ["博衣こより", "博衣小夜璃", "こより", "koyori"],
    "iroha": ["風真いろは", "风真伊吕波", "いろは", "iroha"],
    "vivi": ["綺々羅々ヴィヴィ", "绮绮罗罗薇薇", "ヴィヴィ", "vivi"],
    "niko": ["虎金妃笑虎", "niko"],
    "chihaya": ["輪堂千速", "轮堂千速", "chihaya"],
    "riona": ["響咲リオナ", "响咲莉欧娜", "リオナ", "riona"],
    "su": ["水宮枢", "水宫枢"],
    "kanade": ["音乃瀬奏", "音乃濑奏", "kanade"],
    "hajime": ["轟はじめ", "轰一", "hajime"],
    "raden": ["儒烏風亭らでん", "儒乌风亭螺钿", "らでん", "raden"],
    "ao": ["火威青"],
    "ririka": ["一条莉々華", "一条莉莉华", "ririka"],
    "moona": ["ムーナ・ホシノヴァ", "暮娜·星之瓦", "ムーナ", "moona"],
    "risu": ["アユンダ・リス", "阿芸达·莉丝", "risu"],
    "iofi": ["アイラニ・イオフィフティーン", "艾拉妮·伊欧菲芙婷", "iofi"],
    "ollie": ["クレイジー・オリー", "克蕾西·奥莉", "ollie"],
    "reine": ["パヴォリア・レイネ", "帕沃莉亚·蕾内", "reine"],
    "anya": ["アーニャ・メルフィッサ", "阿妮娅·梅尔菲莎", "anya"],
    "kobo": ["コボ・カナエル", "こぼ・かなえる", "可波·卡娜埃露", "kobo"],
    "zeta": ["ベスティア・ゼータ", "维斯蒂亚·泽塔", "zeta"],
    "kaela": ["カエラ・コヴァルスキア", "卡埃拉·科瓦尔斯基亚", "kaela"],
    "nerissa": ["ネリッサ・レイヴンクロフト", "ネリッサ", "内丽莎·雷文克罗夫特", "nerissa"],
    "fuwamoco": ["フワモコ", "フワワ", "モココ", "fuwawa", "mococo", "fuwawa abyssgard", "mococo abyssgard", "fuwamoco"],
    "bijou": ["古石ビジュー", "古石碧珠", "bijou", "biboo"],
    "shiori": ["シオリ・ノヴェラ", "诗织·诺维拉", "shiori"],
    "gigi": ["ジジ・ムリン", "吉吉·穆林", "gigi"],
    "elizabeth": ["エリザベス・ローズ・ブラッドフレイム", "伊丽莎白·罗丝·布拉德弗雷姆", "elizabeth"],
    "cecilia": ["セシリア・イマーグリーン", "塞西莉亚·伊默格林", "cecilia"],
    "raora": ["ラオーラ・パンテーラ", "拉奥拉·潘瑟拉", "raora"],
    "calliope": ["森カリオペ", "森美声", "calliope", "calli"],
    "gura": ["がうる・ぐら", "噶呜·古拉", "gura"],
    "kiara": ["小鳥遊キアラ", "小鸟游琪亚拉", "kiara"],
    "ina": ["一伊那尓栖", "一伊那尔栖", "ninomae ina'nis", "ninomae inanis", "ina"],
    "amelia": ["ワトソン・アメリア", "华生·阿米莉亚", "amelia watson", "watson amelia", "amelia", "ame"],
    "baelz": ["ハコス・ベールズ", "哈科斯·贝尔兹", "baelz", "bae"],
    "irys": ["irys"],
    "mumei": ["七詩ムメイ", "ナナシ・ムメイ", "七诗无名", "mumei"],
    "kronii": ["オーロ・クロニー", "奥罗·克洛尼", "kronii"],
    "fauna": ["セレス・ファウナ", "塞蕾丝·法乌娜", "fauna"],
    "sana": ["九十九佐命", "sana"],
}

# Manual overrides: bvid -> {"exact": [song_id, ...]} or {"other": [song_id, ...]}
# Only add verified mappings here when automated matching cannot resolve reliably
# (e.g., incomplete member lists on group MVs in data/songs.json, self-titled songs, or title typos).
MANUAL_LINKS: dict[str, dict[str, Any]] = {
    "BV1E4CqzaEk3": {"exact": ["Mfcj1AdnzhQ"]},  # FLOW GLOW - BOUNCE BACK! (songs.json lists 2/5 members)
    "BV1kKC6zkEia": {"exact": ["FLuj-J_8OrQ"]},  # hololive Promise - La Mascarade (songs.json lists 1/5)
    "BV1mQnL6LEfT": {"exact": ["iSQYbf9XFg8"]},  # nepolabo x holoX - Watcha Gatcha! (songs.json lists 2/9)
    "BV1QstT6jEiW": {"exact": ["2rSsMNrsDXE"]},  # holoX Lui x Iroha - Private EyeZ (KTV tag pulls all 5 holoX)
    "BV1WFh56tEsE": {"exact": ["mQy7pgEslwM"]},  # Hoshimatic Project - GET THE CROWN (songs.json lists 1/9)
    "BV15YgV6sE9h": {"exact": ["hpZUwzlOBOY"]},  # hololive English -Advent- - Spotlight (songs.json lists 2/4)
    "BV1jTJK6hEWR": {"exact": ["xtYdo3HteYU"]},  # Minato Aqua - キズナトキセキ with hololive JP
    "BV1BFe6z5ECK": {"exact": ["R7C5Hb4Lp8I"]},  # Ookami Mio feat. Fubuki/Subaru/Miko - ドッタバッタ珍道中!
    "BV114tWzFEcw": {"exact": ["jAOqZqQXbqM"]},  # ReGLOSS - サクラミラージュ (songs.json lists 2/5)
    "BV1EuwdzrEu7": {"exact": ["oA0CpI0vCK4"]},  # Nanashi Mumei - mumei (self-titled)
    "BV1n7gs6PE2o": {"exact": ["rZURT15BljE"]},  # Aqua x Mea - おおかみは赤ずきんに恋をした (KTV typo 赤ずさん)
    "BV1mwHK6QEqS": {"other": ["Mb2Pdf7P-a4"]},  # 晴る: Kanaken KTV vs ReGLOSS cover in songs.json
}

# Songs in KTV that are live clips, mashups, BGM, or non-official-MV performances (not missing songs).
# Populated after reviewing the unmatched report.
MANUAL_IGNORE: dict[str, str] = {}

# Canonical cross-script aliases for song titles (normalized lowercase ASCII/kana/kanji).
# Maps variant -> canonical token group so e.g. "bibbidiba" matches "ビビデバ".
TITLE_EQUIV_GROUPS: list[list[str]] = [
    ["ビビデバ", "bibbidiba"],
    ["フォニイ", "phony"],
    ["グッバイ宣言", "goodbyesengen", "goodbye declaration"],
    ["stellar stellar", "stellarstellar"],
    ["ソワレ", "soiree", "soirée"],
    ["美少女無罪パイレーツ", "美少女无罪海盗", "bishoujomuzaipirates"],
    ["おちゃめ機能", "ochamekinou", "ochame kinou", "吹っ切れた"],
    ["失礼しますがrip", "excusemyrudenessbutcouldyoupleaserip", "rip"],
    ["requiem", "レクイエム"],
    ["iii", "スリー"],
    ["i'myourtreasurebox", "imyourtreasurebox", "treasurebox"],
    ["あくあ色ぱれっと", "aquairopalette", "阿库娅色调色盘"],
    ["ahoy我ら宝鐘海賊団", "ahoy", "我等宝钟海贼团"],
    ["nextcolorplanet", "ncp"],
    ["天球彗星は夜を跨いで", "tenkyuusuiseihayoruwomataide"],
    ["駆けろ", "kakero"],
    ["みちづれ", "michizure"],
    ["綺麗事", "kireigoto"],
    ["灼熱にて純情", "shakunetsunitejunjou", "wiiwiiwoo"],
    ["紫咲シオン", "mageofviolet"],
    ["iii", "3"],
]

# Short generic words that must NEVER trigger a loose substring match on their own.
STOP_TOKENS = {
    "cover", "original", "official", "music", "video", "musicvideo", "mv", "pv", "ver", "version",
    "live", "歌ってみた", "踊ってみた", "弾き語り", "カラオケ", "ニコカラ", "字幕", "纯k", "自用",
    "ktv", "hololive", "ホロライブ", "shorts", "short", "full", "anime", "originalanime",
    "covered", "coveredby", "feat", "with", "karaoke", "offvocal", "inst", "instrumental",
    "中字", "中日", "双语", "罗马音", "假名", "平假名", "注音", "跟唱", "练歌", "纯享", "特效",
    "dynamic", "lyrics", "lyric", "audio", "remake", "remix", "piano", "acoustic", "band",
    "birth", "birthday", "anniversary", "生诞", "生誕", "周年", "3d", "4k", "hd", "hd1080p",
    "歌枠", "切り抜き", "ch", "channel", "by", "the", "and", "for", "you", "love", "song",
    "one", "two", "new", "day", "night", "star", "sky", "blue", "red", "white", "black",
    "out", "end", "run", "fly", "go", "me", "my", "we", "in", "on", "to", "of", "is", "it",
    "no", "be", "up", "hi", "ha", "oh", "ah", "na", "la",
}

# Build normalized alias table for stripping singer names from titles.
def _basic_norm(s: str) -> str:
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = s.replace("’", "'").replace("‘", "'").replace("`", "'")
    return s

def _compact(s: str) -> str:
    s = _basic_norm(s)
    s = re.sub(r"[\s_\-‐–—―−·•・!！?？,，。.、:：;；'\"“”‘’/／\\|~～♡♥☆★♪♫♬＆&×*#＋+`]+", "", s)
    return s


def _kata_to_hira(s: str) -> str:
    """将全角片假名（ァ-ヶ）统一转为平假名（ぁ-ゖ），消除 まじかる / マジカル 差异。"""
    out: list[str] = []
    for ch in s:
        code = ord(ch)
        if 0x30A1 <= code <= 0x30F6:
            out.append(chr(code - 0x60))
        else:
            out.append(ch)
    return "".join(out)


# 内部 member_id 归一化查找表（compact 文本 -> member_id）
MEMBER_ALIAS_TO_ID: dict[str, str] = {}
for _canon, _mid in MEMBER_CANONICAL_TO_ID.items():
    MEMBER_ALIAS_TO_ID[_compact(_canon)] = _mid
    MEMBER_ALIAS_TO_ID[_compact(_mid)] = _mid
    # 同时支持 "名 姓" 倒序英文（如 "Koyori Hakui", "Marine Houshou"）
    _parts = _canon.split()
    if len(_parts) == 2:
        MEMBER_ALIAS_TO_ID[_compact(f"{_parts[1]} {_parts[0]}")] = _mid
for _canon, _names in ktv_singers.ALIASES.items():
    _mid = MEMBER_CANONICAL_TO_ID.get(_canon)
    if not _mid:
        continue
    for _n in _names:
        _c = _compact(_n)
        if _c:
            MEMBER_ALIAS_TO_ID[_c] = _mid
for _mid, _names in _EXTRA_MEMBER_ALIASES.items():
    for _n in _names:
        _c = _compact(_n)
        if _c:
            MEMBER_ALIAS_TO_ID[_c] = _mid


def normalize_member_id(raw_name: str) -> str | None:
    """将任意中/日/英/简称成员名统一归一化为内部 member_id（如 宝鐘マリン / Houshou Marine / 宝钟玛琳 -> marine）。"""
    c = _compact(raw_name)
    if not c:
        return None
    if c in MEMBER_ALIAS_TO_ID:
        return MEMBER_ALIAS_TO_ID[c]
    # 尝试平假名统一后再查一次
    ch = _kata_to_hira(c)
    if ch in MEMBER_ALIAS_TO_ID:
        return MEMBER_ALIAS_TO_ID[ch]
    return None


def normalize_member_ids(raw_names: list[str] | set[str] | None) -> set[str]:
    """批量将成员名集合归一化为内部 member_id 集合。"""
    out: set[str] = set()
    for name in raw_names or []:
        mid = normalize_member_id(str(name))
        if mid:
            out.add(mid)
    return out


# 用于 KTV 标题成员补全的高置信长别名表（长度 >= 3 或明确无歧义全名，防止单字误触发）
_SAFE_TITLE_MEMBER_PATTERNS: list[tuple[str, str]] = sorted(
    [
        (alias_c, mid)
        for alias_c, mid in MEMBER_ALIAS_TO_ID.items()
        if len(alias_c) >= 4 or (len(alias_c) == 3 and any(ord(ch) > 127 for ch in alias_c))
    ],
    key=lambda x: -len(x[0]),
)

# 完备本地假名转罗马音表（pykakasi 不可用时的零依赖兜底）
_HIRA_DIGRAPHS: dict[str, str] = {
    "きゃ": "kya", "きゅ": "kyu", "きょ": "kyo",
    "しゃ": "sha", "しゅ": "shu", "しょ": "sho", "しぇ": "she",
    "ちゃ": "cha", "ちゅ": "chu", "ちょ": "cho", "ちぇ": "che",
    "にゃ": "nya", "にゅ": "nyu", "にょ": "nyo",
    "ひゃ": "hya", "ひゅ": "hyu", "ひょ": "hyo",
    "みゃ": "mya", "みゅ": "myu", "みょ": "myo",
    "りゃ": "rya", "りゅ": "ryu", "りょ": "ryo",
    "ぎゃ": "gya", "ぎゅ": "gyu", "ぎょ": "gyo",
    "じゃ": "ja", "じゅ": "ju", "じょ": "jo", "じぇ": "je",
    "ぢゃ": "ja", "ぢゅ": "ju", "ぢょ": "jo",
    "びゃ": "bya", "びゅ": "byu", "びょ": "byo",
    "ぴゃ": "pya", "ぴゅ": "pyu", "ぴょ": "pyo",
    "ふぁ": "fa", "ふぃ": "fi", "ふぇ": "fe", "ふぉ": "fo", "ふゅ": "fyu",
    "てぃ": "ti", "でぃ": "di", "てゅ": "tyu", "でゅ": "dyu",
    "とぅ": "tu", "どぅ": "du",
    "うぃ": "wi", "うぇ": "we", "うぉ": "wo",
    "ゔぁ": "va", "ゔぃ": "vi", "ゔぇ": "ve", "ゔぉ": "vo", "ゔゅ": "vyu",
    "つぁ": "tsa", "つぃ": "tsi", "つぇ": "tse", "つぉ": "tso",
    "ちぃ": "chi", "すぃ": "si", "ずぃ": "zi",
}
_HIRA_MONOGRAPHS: dict[str, str] = {
    "あ": "a", "い": "i", "う": "u", "え": "e", "お": "o",
    "か": "ka", "き": "ki", "く": "ku", "け": "ke", "こ": "ko",
    "さ": "sa", "し": "shi", "す": "su", "せ": "se", "そ": "so",
    "た": "ta", "ち": "chi", "つ": "tsu", "て": "te", "と": "to",
    "な": "na", "に": "ni", "ぬ": "nu", "ね": "ne", "の": "no",
    "は": "ha", "ひ": "hi", "ふ": "fu", "へ": "he", "ほ": "ho",
    "ま": "ma", "み": "mi", "む": "mu", "め": "me", "も": "mo",
    "や": "ya", "ゆ": "yu", "よ": "yo",
    "ら": "ra", "り": "ri", "る": "ru", "れ": "re", "ろ": "ro",
    "わ": "wa", "ゐ": "i", "ゑ": "e", "を": "wo", "ん": "n",
    "が": "ga", "ぎ": "gi", "ぐ": "gu", "げ": "ge", "ご": "go",
    "ざ": "za", "じ": "ji", "ず": "zu", "ぜ": "ze", "ぞ": "zo",
    "だ": "da", "ぢ": "ji", "づ": "zu", "で": "de", "ど": "do",
    "ば": "ba", "び": "bi", "ぶ": "bu", "べ": "be", "ぼ": "bo",
    "ぱ": "pa", "ぴ": "pi", "ぷ": "pu", "ぺ": "pe", "ぽ": "po",
    "ぁ": "a", "ぃ": "i", "ぅ": "u", "ぇ": "e", "ぉ": "o",
    "ゃ": "ya", "ゅ": "yu", "ょ": "yo", "ゎ": "wa", "ゔ": "vu",
}


def kana_to_romaji(text: str) -> str:
    """将日文文本中的假名（若已装 pykakasi 则含汉字）转为小写罗马音。"""
    s = unicodedata.normalize("NFKC", text or "").strip()
    if not s:
        return ""
    if _KAKASI is not None:
        try:
            parts = _KAKASI.convert(s)
            return "".join(p.get("hepburn") or p.get("orig") or "" for p in parts).lower()
        except Exception:
            pass
    hira = _kata_to_hira(s.lower())
    out: list[str] = []
    i = 0
    n = len(hira)
    while i < n:
        ch = hira[i]
        # 促音 っ：双写后继罗马音首辅音
        if ch == "っ":
            if i + 1 < n:
                nxt = _HIRA_DIGRAPHS.get(hira[i + 1:i + 3]) or _HIRA_MONOGRAPHS.get(hira[i + 1], "")
                if nxt and nxt[0] in "bcdfghjklmnpqrstvwxyz":
                    out.append(nxt[0])
            i += 1
            continue
        # 长音符号 ー：延续前一个元音
        if ch == "ー":
            if out and out[-1] and out[-1][-1] in "aeiou":
                out.append(out[-1][-1])
            i += 1
            continue
        if i + 2 <= n and hira[i:i + 2] in _HIRA_DIGRAPHS:
            out.append(_HIRA_DIGRAPHS[hira[i:i + 2]])
            i += 2
            continue
        if ch in _HIRA_MONOGRAPHS:
            out.append(_HIRA_MONOGRAPHS[ch])
            i += 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def fuzzy_romaji(text: str) -> str:
    """将文本转为宽松归一化罗马音（合并长音、平片假名、训令/赫本式差异），用于二次候选相似度计算。"""
    r = _compact(kana_to_romaji(text))
    if not r:
        return ""
    # 仅保留 ASCII 字母与数字以便跨日英罗马音直接比对
    r_ascii = re.sub(r"[^a-z0-9]+", "", r)
    if not r_ascii:
        return r
    r_ascii = (
        r_ascii.replace("shi", "si")
        .replace("chi", "ti")
        .replace("tsu", "tu")
        .replace("fu", "hu")
        .replace("ji", "zi")
        .replace("wo", "o")
        .replace("ou", "o")
        .replace("oo", "o")
        .replace("uu", "u")
        .replace("ei", "e")
        .replace("aa", "a")
        .replace("ii", "i")
        .replace("l", "r")
    )
    r_ascii = re.sub(r"([bcdfghjkmnpqrstvwxyz])\1+", r"\1", r_ascii)
    return r_ascii

_SINGER_STRIP_PATTERNS: list[str] = []
_seen_strip = set()
for _mid, _names in ktv_singers.ALIASES.items():
    for _n in _names:
        _c = _compact(_n)
        if len(_c) >= 3 and _c not in _seen_strip:
            _seen_strip.add(_c)
            _SINGER_STRIP_PATTERNS.append(_c)
for _gname, _gkeys, _ in ktv_singers.GROUPS:
    for _k in [_gname, *_gkeys]:
        _c = _compact(_k)
        if len(_c) >= 3 and _c not in _seen_strip:
            _seen_strip.add(_c)
            _SINGER_STRIP_PATTERNS.append(_c)
# Common extra Japanese/short tags that appear in KTV titles
for _extra in ["hololive", "ホロライブ", "ホロメン", "ほろめん", "いろはにほへっとあやふぶみ", "いろはにほへっと", "あやふぶみ", "holoen", "holoid", "coveredby", "歌ってみた", "こぼかなえる", "森カリオペ", "宝鐘マリン", "星街すいせい", "白上フブキ", "湊あくあ", "百鬼あやめ", "兔田佩克拉", "兎田ぺこら", "常闇トワ", "天音かなた", "博衣こより", "沙花叉クロヱ", "ラプラスダークネス", "風真いろは", "鷹嶺ルイ", "轟はじめ", "音乃瀬奏", "輪堂千速", "一条莉々華", "儒烏風亭らでん", "火威青", "水宮枢", "虎金妃笑虎", "響咲リオナ", "綺々羅々ヴィヴィ", "戌神ころね", "猫又おかゆ", "大神ミオ", "大空スバル", "さくらみこ", "ときのそら", "ロボ子さん", "夏色まつり", "赤井はあと", "白銀ノエル", "不知火フレア", "角巻わため", "姫森ルーナ", "桃鈴ねね", "尾丸ポルカ", "雪花ラミィ", "獅白ぼたん", "癒月ちょこ", "紫咲シオン", "夜空メル", "桐生ココ", "潤羽るしあ", "アキローゼンタール"]:
    _c = _compact(_extra)
    if len(_c) >= 3 and _c not in _seen_strip:
        _seen_strip.add(_c)
        _SINGER_STRIP_PATTERNS.append(_c)
_SINGER_STRIP_PATTERNS.sort(key=len, reverse=True)

_EQUIV_MAP: dict[str, set[str]] = {}
for _grp in TITLE_EQUIV_GROUPS:
    _normed = {_compact(x) for x in _grp if _compact(x)}
    for _tok in _normed:
        _EQUIV_MAP.setdefault(_tok, set()).update(_normed)

_BRACKET_RE = re.compile(r"【([^】]*)】|\[([^\]]*)\]|「([^」]*)」|『([^』]*)』")
_SQUARE_BRACKET_RE = re.compile(r"【([^】]*)】|\[([^\]]*)\]")
_QUOTE_BRACKET_RE = re.compile(r"「([^」]*)」|『([^』]*)』")
_PAREN_RE = re.compile(r"\(([^)]*)\)|（([^）]*)）")
_NOISE_TAG_RE = re.compile(
    r"(?:ktv|纯k|純k|自用|カラオケ|ニコカラ|字幕|歌词|歌詞|逐字|双语|中日|罗马音|假名|平假名|注音|"
    r"跟唱|练歌|纯享|特效|卡拉ok|歌ってみた動画|歌ってみた|踊ってみた|弾き語り|生誕|生诞|高音质|高画质|"
    r"カバーソング|オリジナルソング|オリジナル楽曲|オリジナル曲|オリジナル|カバー|ソロでライブ風|リリックビデオ|"
    r"(?<![a-z])(?:karaoke|official|music\s*video|anime\s*mv|original\s*anime\s*mv|original\s*song|"
    r"original\s*rap|original|covered\s*by|cover|3d\s*live|sololive|live|ver\.?|version|mv|pv|"
    r"off\s*vocal|inst|hololive|full\.?\s*ver|full|short|shorts|youtube|nico|niconico|"
    r"feat\.?|prod\.?|4k|1080p|60fps|hdr|english|promise|advent|justice|myth|regloss|"
    r"flow\s*glow|blue\s*journey|idol\s*project|april\s*fool'?s|hi-res|hires|the\s*first\s*take)(?![a-z])|"
    r"ホロライブ)",
    re.I,
)

# Exact set of singer/group/branch names that must NEVER serve as song title tokens.
_BANNED_TITLE_TOKENS: set[str] = set(_SINGER_STRIP_PATTERNS) | set(STOP_TOKENS) | {
    "irys", "azki", "aqua", "marine", "suisei", "miko", "sora", "roboco", "fubuki", "matsuri",
    "haato", "haachama", "aki", "mel", "shion", "ayame", "subaru", "choco", "mio", "okayu",
    "korone", "pekora", "flare", "noel", "rushia", "kanata", "towa", "watame", "coco", "luna",
    "polka", "nene", "botan", "lamy", "lui", "chloe", "koyori", "laplus", "iroha", "vivi",
    "niko", "chihaya", "riona", "su", "kanade", "hajime", "raden", "ririka", "ao", "moona",
    "risu", "iofi", "reine", "anya", "ollie", "kobo", "zeta", "kaela", "nerissa", "fuwamoco",
    "bijou", "shiori", "gigi", "elizabeth", "cecilia", "raora", "calliope", "calli", "gura",
    "kiara", "ina", "amelia", "ame", "baelz", "bae", "mumei", "kronii", "fauna", "sana",
    "holoen", "holoid", "holojp", "holox", "holomyth", "holopromise", "holoadvent", "holojustice",
    "hololiveenglish", "hololiveindonesia", "hololiveenglishpromise", "hololiveenglishadvent",
    "hololiveenglishjustice", "hololiveenglishmyth", "hololiveidolproject", "bluejourney",
    "startend", "micomet", "soraz", "hologss", "nepolabo", "kanaken", "umisea", "lyra",
    "gamers", "hololivegamers", "regloss", "flowglow", "shiraken", "ayafubumi",
    "devis", "hololivedevis", "hololiveproduction", "producedby", "mixedby", "coveredby",
    "officialmv", "musicvideo", "originalsong", "originalanimemv", "covermv", "3dmv", "2dmv",
    "1stlive", "2ndlive", "3rdlive", "4thlive", "5thlive", "6thlive", "sololive", "solo", "livever",
    "hires", "performancevideo", "試聴動画", "conceptmovie", "music", "song",
    "中字", "歌词", "歌词版", "歌单", "自用", "纯k自用", "整活向", "整活", "循环自用", "四分钟",
    "あやめ", "マリン", "あくあ", "すいせい", "みこ", "そら", "フブキ", "まつり", "はあと",
    "シオン", "スバル", "ちょこ", "ミオ", "おかゆ", "ころね", "ぺこら", "フレア", "ノエル",
    "るしあ", "かなた", "トワ", "わため", "ココ", "ルーナ", "ポルカ", "ねね", "ぼたん",
    "ラミィ", "ルイ", "クロヱ", "こより", "ラプラス", "いろは", "ヴィヴィ", "奏", "はじめ",
    "らでん", "莉々華", "青", "千速", "枢", "笑虎", "リオナ",
    "星街", "宝鐘", "宝钟", "湊", "凑", "紫咲", "百鬼", "大空", "癒月", "大神", "猫又",
    "戌神", "兎田", "兔田", "不知火", "白銀", "白银", "潤羽", "天音", "常闇", "常暗",
    "角巻", "角卷", "桐生", "姫森", "尾丸", "桃鈴", "獅白", "雪花", "鷹嶺", "沙花叉",
    "博衣", "風真", "风真", "白上", "夏色", "赤井", "夜空", "桜", "樱",
    "星街すいせい", "宝鐘マリン", "湊あくあ", "犬山たまき", "神楽めあ", "緑仙", "96猫",
    "いろはにほへっとあやふぶみ", "いろはにほへっと", "あやふぶみ", "ホロメン", "ほろめん",
    "hatsune", "miku", "hatsunemiku", "roselia", "deco27", "kanaria", "ayase", "eve", "yoasobi",
    "fhana", "radwimps", "zutomayo", "reol", "ado", "sakanaction", "サカナクション",
    "ナナヲアカリ", "ななをあかり", "jonyakitory", "ポルノグラフィティ", "ぽるのぐらふぃてぃ",
    "thefirsttake", "fromthefirsttake", "ソング", "そんぐ",
    "covered", "remix", "ver", "fullver", "tvsize", "shortver", "anime", "mv", "pv", "live",
    "日本語", "英語", "中国語", "中日", "双语", "双語", "罗马音", "假名",
}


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


_SINGLE_CHAR_BANNED = set("歌歌曲中字青奏桜恋花心愛夢星光空海風雪月雨夜朝春秋冬赤白黒金銀")


def _extract_single_kana_title(title: str) -> str | None:
    """识别极少数单字假名独立曲名（如尾丸波尔卡「ぽ」），仅当剥离标签与成员后核心恰好为 1 个假名时返回。"""
    s = _basic_norm(title)
    s = _BRACKET_RE.sub(" ", s)
    s = _PAREN_RE.sub(" ", s)
    s = re.sub(r"\bcovered\s+by\b.*$", " ", s, flags=re.I)
    s = _NOISE_TAG_RE.sub(" ", s)
    parts = [p.strip() for p in re.split(r"[/／|｜]|[\s]*[-‐–—―−_]+[\s]*|\|\||　{2,}", s) if p.strip()]
    non_singer_parts: list[str] = []
    for p in parts:
        c = _compact(p)
        if not c or c in _BANNED_TITLE_TOKENS or normalize_member_id(c):
            continue
        c_ns = c
        for pat in _SINGER_STRIP_PATTERNS:
            if pat in c_ns:
                c_ns = c_ns.replace(pat, "")
        if c_ns:
            non_singer_parts.append(c_ns)
    if len(non_singer_parts) == 1 and len(non_singer_parts[0]) == 1:
        ch = non_singer_parts[0]
        code = ord(ch)
        is_kana = (0x3041 <= code <= 0x3096) or (0x30A1 <= code <= 0x30F6)
        if is_kana and ch not in _SINGLE_CHAR_BANNED:
            return _kata_to_hira(ch)
    return None


def _extract_song_segments(title: str) -> list[str]:
    """Extract meaningful candidate title segments from a YouTube or Bilibili title."""
    s = _basic_norm(title)
    # Capture non-noise bracketed text too (many Hololive titles put the song name inside 【...】!)
    kept_brackets: list[str] = []
    def _bracket_repl(m: re.Match) -> str:
        inner = (m.group(1) or m.group(2) or m.group(3) or m.group(4) or "").strip()
        if not inner:
            return " "
        cleaned_inner = _NOISE_TAG_RE.sub(" ", inner)
        # If bracket still has substantial text after removing tags/singers, keep it
        if len(_compact(cleaned_inner)) >= 2:
            kept_brackets.append(cleaned_inner)
        return " / "
    body = _BRACKET_RE.sub(_bracket_repl, s)
    # Remove trailing noise annotations in parentheses while keeping alternate titles like (Soirée)
    kept_parens: list[str] = []
    def _paren_repl(m: re.Match) -> str:
        inner = (m.group(1) or m.group(2) or "").strip()
        if not inner:
            return " "
        if _NOISE_TAG_RE.fullmatch(inner.strip()) or any(w in inner for w in ("cover", "official", "ver", "mv", "pv", "live", "生誕", "生诞", "karaoke", "字幕", "自用", "prod.", "feat.", "歌ってみた", "原曲", "本家", "original", "revenge", "music video", "lyric", "audio", "remaster", "edit", "mix")):
            # still keep short subtitle before comma/space if needed
            return " "
        if len(_compact(inner)) >= 2:
            kept_parens.append(inner)
        return " "
    body = _PAREN_RE.sub(_paren_repl, body)
    # Remove "covered by ..." suffix
    body = re.sub(r"\bcovered\s+by\b.*$", " ", body, flags=re.I)
    body = re.sub(r"\bby\s+[a-z0-9_'\s]+$", " ", body, flags=re.I)
    # Remove noise suffixes like " - Official Music Video", " 2021生诞live ver"
    body = re.sub(r"\b\d{4}\s*(生誕|生诞|周年).*$", " ", body)
    body = _NOISE_TAG_RE.sub(" ", body)

    raw_parts = []
    for chunk in [body, *kept_brackets, *kept_parens]:
        # Split on typical title/artist separators (including U+2010 hyphen ‐ and U+2212 minus −)
        for p in re.split(r"[/／|｜]|[\s]+[-‐–—―−_]+[\s]+|[‐−]|\|\||　{2,}", chunk):
            p = p.strip()
            if p:
                raw_parts.append(p)
    # Also add full cleaned body (collapsed) for cases like "III" or single-word titles
    if body.strip():
        raw_parts.append(body.strip())

    # Clean each segment and strip ALL singer/group names — never emit raw singer-only tokens!
    out: list[str] = []
    seen = set()
    for p in raw_parts:
        # Remove trailing artist after single dash when looks like "Title-Artist"
        sub_candidates = [p]
        if re.search(r"[^\s][-‐−][^\s]", p):
            sub_candidates.extend(x.strip() for x in re.split(r"[-‐−]", p) if x.strip())
        for sc in sub_candidates:
            c = _compact(sc)
            c_no_singer = c
            for pat in _SINGER_STRIP_PATTERNS:
                if pat in c_no_singer:
                    c_no_singer = c_no_singer.replace(pat, "")
            # Also strip trailing stray artist separators / short aliases like "irys" / "azki"
            if c in _BANNED_TITLE_TOKENS or c_no_singer in _BANNED_TITLE_TOKENS:
                continue
            cand = c_no_singer
            if len(cand) >= 2 and cand not in _BANNED_TITLE_TOKENS and cand not in seen:
                if cand.isdigit() and len(cand) < 3:
                    continue
                seen.add(cand)
                out.append(cand)
                # 同时加入平假名统一版本（解决 まじかる / マジカル 差异）
                hira_cand = _kata_to_hira(cand)
                if hira_cand != cand and hira_cand not in _BANNED_TITLE_TOKENS and hira_cand not in seen:
                    seen.add(hira_cand)
                    out.append(hira_cand)

    single_kana = _extract_single_kana_title(title)
    if single_kana:
        sk_tok = f"SINGLE_KANA:{single_kana}"
        if sk_tok not in seen:
            seen.add(sk_tok)
            out.append(sk_tok)

    # Expand known equivalents
    expanded = list(out)
    for tok in out:
        if tok in _EQUIV_MAP:
            for eq in _EQUIV_MAP[tok]:
                if eq not in seen:
                    seen.add(eq)
                    expanded.append(eq)
    return expanded


def _title_core_tokens(title: str, extra_titles: list[str] | None = None) -> set[str]:
    tokens = set(_extract_song_segments(title))
    if extra_titles:
        for et in extra_titles:
            if et:
                tokens.update(_extract_song_segments(et))
    return tokens


def _song_member_ids(song: dict[str, Any]) -> set[str]:
    """将曲库歌曲的演唱者统一归一化为内部 member_id 集合（如 Houshou Marine -> marine）。"""
    raw = list(song.get("members") or [])
    if song.get("soloMember"):
        raw.append(song["soloMember"])
    return normalize_member_ids(raw)


def _extract_ktv_members(video: dict[str, Any]) -> tuple[set[str], list[str], list[str]]:
    """
    从 KTV 视频提取并统一归一化演唱者：
    返回 (normalized_member_ids, canonical_singer_ids, group_ids)。
    """
    bvid = str(video.get("bvid") or "")
    title = str(video.get("title") or "")
    singer_ids = list(video.get("singerIds") or [])
    group_ids = list(video.get("groupIds") or [])
    if not singer_ids and not group_ids:
        singer_ids, group_ids = ktv_singers.classify(title, bvid)

    member_ids = normalize_member_ids(singer_ids)

    # 若 groupIds 对应明确固定组合，同步展开归一化为 member_id
    for gname, _gkeys, gmembers in ktv_singers.GROUPS:
        if gname in group_ids:
            member_ids.update(normalize_member_ids(gmembers))

    # 兜底：若仍为空（例如旧数据未带 singerIds 且使用了 ktv_singers 之外的日/中/英别名），按长别名表安全补全
    if not member_ids and not group_ids:
        title_c = _compact(title)
        for alias_c, mid in _SAFE_TITLE_MEMBER_PATTERNS:
            if alias_c in title_c:
                member_ids.add(mid)
                canon = MEMBER_ID_TO_CANONICAL.get(mid)
                if canon and canon not in singer_ids:
                    singer_ids.append(canon)

    return member_ids, singer_ids, group_ids


def _singer_relation(
    ktv_member_ids: set[str],
    ktv_groups: list[str],
    song_member_ids: set[str],
    song: dict[str, Any],
) -> tuple[str, int]:
    """基于归一化内部 member_id 集合判定演唱者关系：('exact'|'other'|'unknown', bonus_score)。"""
    is_collab = bool(song.get("isCollab"))

    # Special case: hololive IDOL PROJECT / full-branch ensemble tags where member_ids is empty
    if not ktv_member_ids and ktv_groups:
        gset = set(ktv_groups)
        if "hololive IDOL PROJECT" in gset:
            if is_collab and (len(song_member_ids) >= 5 or "hololive" in (song.get("channel") or "").lower()):
                return "exact", 40
            return "other", 0
        return "unknown", 0

    if not ktv_member_ids:
        return "unknown", 0

    if ktv_member_ids == song_member_ids:
        return "exact", 100

    # Large ensemble (e.g. Ochame Kinou 24/25 members, Blue Journey 23 members, Hoshimatic 9 members)
    overlap = len(ktv_member_ids & song_member_ids)
    if overlap > 0:
        min_len = min(len(ktv_member_ids), len(song_member_ids))
        max_len = max(len(ktv_member_ids), len(song_member_ids))
        if max_len >= 6 and overlap / min_len >= 0.8 and overlap >= 4:
            return "exact", 60
        # Collab vs solo: e.g. Bibbidiba Kanaken (3 members) vs Suisei (1 member) -> OTHER version!
        if not is_collab and len(ktv_member_ids) >= 2:
            return "other", 0
        if is_collab and len(ktv_member_ids) == 1:
            return "other", 0
        # Two different multi-member collabs sharing a member (e.g. III LYRA vs III Marine&Kobo) -> OTHER!
        if overlap / max_len < 0.6:
            return "other", 0
        return "exact", 45

    return "other", 0


def _score_title_match(
    ktv_tokens: set[str],
    ktv_body_compact: str,
    song_tokens: set[str],
    song_compacts: list[str],
) -> int:
    """Compute title match score across title_ja / title_en / aliases (0 means no confident match)."""
    best = 0
    # 1. Exact token match (strongest!)
    common = ktv_tokens & song_tokens
    for tok in common:
        if tok in STOP_TOKENS:
            continue
        if tok.startswith("SINGLE_KANA:"):
            # 单字假名独立曲名（如 ぽ）：返回 125（<130，强制要求演唱者 exact 精确一致，零误报）
            best = max(best, 125)
            continue
        if len(tok) >= 4:
            best = max(best, 160 + min(len(tok), 25))
        elif len(tok) == 3:
            # 3-char Latin/ASCII tokens like "rip", "iii" are fine if exact token match
            best = max(best, 145)
        elif len(tok) == 2 and any(ord(ch) > 127 for ch in tok):
            # 2-char CJK titles like "恋", "花", "嘘", "桜", "心", "愛", "ビリ", "白明" -> require exact token match
            best = max(best, 120)

    if best >= 145:
        return best

    ktv_body_hira = _kata_to_hira(ktv_body_compact)

    # 2. Substring match for longer distinctive titles (>= 6 ASCII chars, or >= 4 CJK chars)
    for st in song_tokens:
        if st in STOP_TOKENS or st.startswith("SINGLE_KANA:"):
            continue
        is_cjk = any(ord(ch) > 127 for ch in st)
        min_sub = 4 if is_cjk else 6
        if len(st) >= min_sub and (st in ktv_body_compact or st in ktv_body_hira):
            best = max(best, 100 + min(len(st), 20))
    for kt in ktv_tokens:
        if kt in STOP_TOKENS or kt.startswith("SINGLE_KANA:"):
            continue
        is_cjk = any(ord(ch) > 127 for ch in kt)
        min_sub = 4 if is_cjk else 6
        if len(kt) >= min_sub:
            for sc in song_compacts:
                if kt in sc:
                    best = max(best, 95 + min(len(kt), 20))
                    break
    return best


def _extract_primary_song_part(ktv_title: str) -> str:
    """Quick clean of KTV title for substring safety checks (strips tags and singers, keeps 「...」/『...』 song names)."""
    s = _basic_norm(ktv_title)
    # 保留日文书名号「...」/『...』中的歌名正文，仅去除【...】/[...]标签壳
    s = _QUOTE_BRACKET_RE.sub(lambda m: " " + (m.group(1) or m.group(2) or "") + " ", s)
    s = _SQUARE_BRACKET_RE.sub(" ", s)
    s = _PAREN_RE.sub(" ", s)
    s = re.sub(r"\bcovered\s+by\b.*$", " ", s, flags=re.I)
    s = _NOISE_TAG_RE.sub(" ", s)
    c = _compact(s)
    for pat in _SINGER_STRIP_PATTERNS:
        if pat in c:
            c = c.replace(pat, "")
    return c


def _extract_compact_part(raw_title: str) -> str:
    s = _basic_norm(raw_title or "")
    s = _BRACKET_RE.sub(lambda m: " " + (m.group(1) or m.group(2) or m.group(3) or m.group(4) or "") + " ", s)
    s = _PAREN_RE.sub(" ", s)
    s = _NOISE_TAG_RE.sub(" ", s)
    c = _compact(s)
    for pat in _SINGER_STRIP_PATTERNS:
        if pat in c:
            c = c.replace(pat, "")
    return c


def _extract_song_compacts(song: dict[str, Any], include_yt_title: bool = True) -> list[str]:
    """汇总曲目的 title_ja / title / title_en / ytTitle / aliases 各自的主干紧凑串（含平假名版）。"""
    raw_titles = [
        song.get("title_ja") or "",
        song.get("title") or "",
        song.get("title_en") or "",
        (song.get("ytTitle") or "") if include_yt_title else "",
        *(song.get("aliases") or []),
    ]
    out: list[str] = []
    seen: set[str] = set()
    for rt in raw_titles:
        if not rt:
            continue
        c = _extract_compact_part(str(rt))
        for cand in (c, _kata_to_hira(c)):
            if cand and cand not in seen:
                seen.add(cand)
                out.append(cand)
    return out


def _as_id_list(val: Any) -> list[str]:
    """安全将单个字符串或列表转为非空 ID 列表，防止字符串被逐字符迭代拆分。"""
    if not val:
        return []
    if isinstance(val, str):
        v = val.strip()
        return [v] if v else []
    if isinstance(val, (list, tuple, set)):
        return [str(x).strip() for x in val if str(x).strip()]
    return []


def load_ktv_link_overrides(root: Path = ROOT_DIR) -> dict[str, dict[str, list[str]]]:
    """
    只读读取 data/ktv_overrides.json 中的人工曲目绑定表：
      - bvid_to_video_id
      - bvid_to_song_id
    并与代码内 MANUAL_LINKS 合并（data/ktv_overrides.json 优先级更高；绝不修改原文件）。
    """
    merged: dict[str, dict[str, list[str]]] = {}
    for bvid, val in MANUAL_LINKS.items():
        merged[bvid] = {
            "exact": _as_id_list(val.get("exact")),
            "other": _as_id_list(val.get("other")),
        }

    ov_path = root / "data" / "ktv_overrides.json"
    if not ov_path.exists():
        return merged
    try:
        raw = json.loads(ov_path.read_text(encoding="utf-8"))
    except Exception:
        return merged

    def _parse_override_entry(val: Any) -> dict[str, list[str]]:
        if isinstance(val, str):
            v = val.strip()
            return {"exact": [v] if v else [], "other": []}
        if isinstance(val, list):
            return {"exact": _as_id_list(val), "other": []}
        if isinstance(val, dict):
            exact = _as_id_list(val.get("exact"))
            other = _as_id_list(val.get("other"))
            single_id = str(val.get("video_id") or val.get("song_id") or val.get("id") or "").strip()
            if single_id:
                kind = str(val.get("kind") or "exact").strip().lower()
                if kind == "other":
                    if single_id not in other:
                        other.append(single_id)
                else:
                    if single_id not in exact:
                        exact.append(single_id)
            return {"exact": exact, "other": other}
        return {"exact": [], "other": []}

    # 支持 bvid_to_song_id 与 bvid_to_video_id（后者可覆盖前者）
    for field_name in ("bvid_to_song_id", "bvid_to_video_id"):
        mapping = raw.get(field_name)
        if not isinstance(mapping, dict):
            continue
        for bvid, val in mapping.items():
            bk = str(bvid or "").strip()
            if not bk:
                continue
            parsed = _parse_override_entry(val)
            if parsed["exact"] or parsed["other"]:
                merged[bk] = parsed

    return merged


def _classify_unmatched_reason(video: dict[str, Any]) -> str:
    t = video.get("title") or ""
    if re.search(r"(live\s*ver|生誕|生诞|周年|concert|fes|1st\s*live|2nd\s*live|3rd\s*live|4th\s*live|5th\s*live|6th\s*live|歌枠|karaoke\s*stream|弹唱|弾き語り)", t, re.I):
        return "live_or_stream"
    if not video.get("singerIds") and not video.get("groupIds"):
        return "no_singer_tag"
    if re.search(r"(cover|歌ってみた|covered)", t, re.I):
        return "likely_missing_cover_or_alias"
    return "likely_missing_song_or_alias"


def build_song_index(
    root: Path = ROOT_DIR,
) -> tuple[
    dict[str, Any],
    list[dict[str, Any]],
    dict[str, dict[str, Any]],
    list[tuple[dict[str, Any], set[str], list[str], set[str]]],
]:
    songs_data = json.loads((root / "data" / "songs.json").read_text(encoding="utf-8"))
    songs: list[dict[str, Any]] = songs_data.get("songs") or []
    songs_by_id = {s["id"]: s for s in songs}

    trans_by_id: dict[str, list[str]] = {}
    trans_path = root / "assets" / "song_translations.js"
    if trans_path.exists():
        raw_t = trans_path.read_text(encoding="utf-8", errors="ignore")
        by_id_idx = raw_t.find("byId")
        by_base_idx = raw_t.find("byBaseTitle")
        if by_id_idx >= 0:
            chunk = raw_t[by_id_idx:by_base_idx if by_base_idx > by_id_idx else len(raw_t)]
            for m in re.finditer(r'"([A-Za-z0-9_-]{8,15})"\s*:\s*\{\s*zh\s*:\s*"([^"]+)"(?:\s*,\s*aliases\s*:\s*\[([^\]]*)\])?', chunk):
                sid = m.group(1)
                vals = [m.group(2)]
                if m.group(3):
                    vals.extend(re.findall(r'"([^"]+)"', m.group(3)))
                trans_by_id[sid] = vals

    # 预构建同成员主标题紧凑索引，拦截 Wiki 历史错行污染的 ytTitle（如 Soar 错挂 ytTitle="ZIG-ZAG"）
    member_primary_compacts: dict[str, list[tuple[str, str]]] = {}
    for s in songs:
        p_comp = _extract_compact_part((s.get("title_ja") or s.get("title") or "").strip())
        if len(p_comp) >= 3:
            for mid in _song_member_ids(s):
                member_primary_compacts.setdefault(mid, []).append((s["id"], p_comp))

    song_index: list[tuple[dict[str, Any], set[str], list[str], set[str]]] = []
    for s in songs:
        primary_title = (s.get("title_ja") or s.get("title") or "").strip()
        member_ids = _song_member_ids(s)
        yt_sub = (s.get("ytTitle") or "").strip()
        yt_sub_valid = True
        if yt_sub and yt_sub.lower() != primary_title.lower():
            ytt_head = re.split(r"\s*[\(（]", yt_sub)[0]
            ytt_c = _extract_compact_part(ytt_head)
            self_c = _extract_compact_part(primary_title) + " " + _extract_compact_part(s.get("title_en") or "")
            if len(ytt_c) >= 3 and ytt_c not in self_c:
                for mid in member_ids:
                    for other_id, other_comp in member_primary_compacts.get(mid, []):
                        if other_id != s["id"] and other_comp == ytt_c:
                            yt_sub_valid = False
                            break
                    if not yt_sub_valid:
                        break

        extras: list[str] = []
        for field in ("title", "title_en"):
            val = (s.get(field) or "").strip()
            if val and val != primary_title:
                extras.append(val)
        if yt_sub_valid and yt_sub and yt_sub != primary_title:
            extras.append(yt_sub)
        for al in (s.get("aliases") or []):
            if isinstance(al, str) and al.strip():
                extras.append(al.strip())
        if s["id"] in trans_by_id:
            extras.extend(trans_by_id[s["id"]])
        toks = _title_core_tokens(primary_title, extras)
        compacts = _extract_song_compacts(s, include_yt_title=yt_sub_valid)
        song_index.append((s, toks, compacts, member_ids))
    return songs_data, songs, songs_by_id, song_index


def match_video_exact_songs(
    video: dict[str, Any],
    song_index: list[tuple[dict[str, Any], set[str], list[str], set[str]]],
    link_overrides: dict[str, dict[str, list[str]]] | None = None,
    root: Path = ROOT_DIR,
) -> list[str]:
    """返回该 KTV 视频在主曲库中精确匹配（同曲+归一化同演唱者）的 song_id 列表。"""
    bvid = str(video.get("bvid") or "")
    title = str(video.get("title") or "")
    overrides_map = link_overrides if link_overrides is not None else load_ktv_link_overrides(root)
    valid_song_ids = {s["id"] for s, _, _, _ in song_index}
    if bvid in overrides_map:
        ov = overrides_map[bvid]
        ov_exact = [sid for sid in (ov.get("exact") or []) if sid in valid_song_ids]
        ov_other = [sid for sid in (ov.get("other") or []) if sid in valid_song_ids]
        if ov_exact or ov_other:
            return ov_exact

    ktv_member_ids, _singer_ids, group_ids = _extract_ktv_members(video)
    ktv_tokens = _title_core_tokens(title)
    ktv_compact = _extract_primary_song_part(title)

    exact_cands: list[tuple[int, int, bool, dict[str, Any]]] = []
    for s, s_toks, s_compacts, s_member_ids in song_index:
        tscore = _score_title_match(ktv_tokens, ktv_compact, s_toks, s_compacts)
        if tscore <= 0:
            continue
        rel, sbonus = _singer_relation(ktv_member_ids, group_ids, s_member_ids, s)
        if rel == "exact":
            is_exact_compact = bool(ktv_compact and (ktv_compact in s_compacts or _kata_to_hira(ktv_compact) in s_compacts))
            exact_cands.append((tscore, sbonus, is_exact_compact, s))
    if not exact_cands:
        return []
    exact_cands.sort(
        key=lambda x: (
            -(x[0] + x[1]),
            1 if (x[3].get("versionKind") == "live" and not x[2]) else 0,
            -(x[3].get("views") or 0),
        )
    )
    best_score = exact_cands[0][0]
    best_is_exact_nonlive = (
        exact_cands[0][3].get("versionKind") != "live"
        and exact_cands[0][2]
    )
    out: list[str] = []
    for ts, _sb, is_ec, s in exact_cands:
        if best_is_exact_nonlive and s.get("versionKind") == "live" and not is_ec:
            continue
        if ts >= best_score - 5 and len(out) < 2:
            out.append(s["id"])
    return out


def _bigram_jaccard(a: str, b: str) -> float:
    if len(a) < 2 or len(b) < 2:
        return 0.0
    sa = {a[i:i + 2] for i in range(len(a) - 1)}
    sb = {b[i:i + 2] for i in range(len(b) - 1)}
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def _romaji_ascii_reliable(raw_compact: str, romaji_compact: str) -> bool:
    """
    判断当前文本转为罗马音后的 ASCII 覆盖率是否足够可靠（防止无 pykakasi 时丢弃全部汉字、
    仅凭残留的几个助词假名如 の/を/ない 算出虚假高相似度）。
    """
    if not raw_compact or not romaji_compact:
        return False
    unconverted_cjk = sum(1 for ch in romaji_compact if "\u4e00" <= ch <= "\u9fff")
    ascii_chars = sum(1 for ch in romaji_compact if ("a" <= ch <= "z") or ("0" <= ch <= "9"))
    if ascii_chars < 4:
        return False
    # 若存在未转换汉字，要求汉字占比低于 25% 且 ASCII 长度 >= 5（避免「夏を許せない -> osenai」「かわ世 -> kawa」）
    if unconverted_cjk > 0:
        if unconverted_cjk / max(len(raw_compact), 1) > 0.25:
            return False
        if ascii_chars < 5:
            return False
    return True


def build_unlinked_candidates(
    unmatched: list[dict[str, Any]],
    song_index: list[tuple[dict[str, Any], set[str], list[str], set[str]]],
    max_candidates: int = 3,
    min_score: float = 0.50,
) -> dict[str, Any]:
    """
    对同成员下仍未匹配上的“库外曲”，使用假名转罗马音（pykakasi 或本地规则）做二次候选配对。
    严格仅输出到 scripts/unlinked_ktv_candidates.json 供人工一键确认，绝不自动强绑！
    """
    # 按内部 member_id 建倒排索引，仅在同成员曲目中检索候选
    by_member_id: dict[str, list[tuple[dict[str, Any], list[str], set[str]]]] = {}
    group_pool: list[tuple[dict[str, Any], list[str], set[str]]] = []
    for s, _toks, s_compacts, s_mids in song_index:
        for mid in s_mids:
            by_member_id.setdefault(mid, []).append((s, s_compacts, s_mids))
        if len(s_mids) >= 5 or "hololive" in (s.get("channel") or "").lower():
            group_pool.append((s, s_compacts, s_mids))

    items: list[dict[str, Any]] = []
    with_candidates_count = 0

    for u in unmatched:
        bvid = str(u.get("bvid") or "")
        ktv_title = str(u.get("title") or "")
        ktv_mids = set(u.get("memberIds") or [])
        if not ktv_mids:
            ktv_mids, _, _ = _extract_ktv_members(u)
        group_ids = list(u.get("groupIds") or [])

        ktv_core = _extract_primary_song_part(ktv_title)
        ktv_hira = _kata_to_hira(ktv_core)
        ktv_romaji = _compact(kana_to_romaji(ktv_core))
        ktv_fuzzy = fuzzy_romaji(ktv_core)
        ktv_romaji_ok = _romaji_ascii_reliable(ktv_core, ktv_romaji)

        # 收集同成员候选曲（去重）
        pool_map: dict[str, tuple[dict[str, Any], list[str], set[str]]] = {}
        for mid in ktv_mids:
            for tup in by_member_id.get(mid, []):
                pool_map[tup[0]["id"]] = tup
        if not pool_map and "hololive IDOL PROJECT" in group_ids:
            for tup in group_pool:
                pool_map[tup[0]["id"]] = tup

        scored: list[tuple[float, dict[str, Any]]] = []
        for s, s_compacts, s_mids in pool_map.values():
            best_sim = 0.0
            best_reason = ""
            best_matched_text = ""

            # 收集歌曲全部候选字符串（title_ja, title_en, aliases, title, compacts）
            song_texts: list[str] = []
            for raw_t in (
                s.get("title_ja") or "",
                s.get("title_en") or "",
                s.get("title") or "",
                *(s.get("aliases") or []),
            ):
                if raw_t:
                    c = _extract_compact_part(str(raw_t))
                    if c:
                        song_texts.append(c)
            song_texts.extend(s_compacts)
            # 去重保持顺序
            uniq_texts = list(dict.fromkeys(t for t in song_texts if t))

            for st in uniq_texts:
                st_hira = _kata_to_hira(st)
                st_romaji = _compact(kana_to_romaji(st))
                st_fuzzy = fuzzy_romaji(st)
                st_romaji_ok = _romaji_ascii_reliable(st, st_romaji)

                sim = 0.0
                reason = ""

                # 1. 罗马音精确相等（要求无未转汉字污染或完整匹配）
                if ktv_romaji and st_romaji and len(ktv_romaji) >= 3 and ktv_romaji == st_romaji:
                    sim = 0.96
                    reason = f"romaji_exact ({ktv_romaji})"
                elif ktv_romaji_ok and st_romaji_ok and ktv_fuzzy and st_fuzzy and len(ktv_fuzzy) >= 4 and ktv_fuzzy == st_fuzzy:
                    sim = 0.92
                    reason = f"fuzzy_romaji_exact ({ktv_fuzzy})"
                else:
                    # 2. 罗马音包含匹配（仅当双侧罗马音转换完整可靠，且短串占长串比例 >= 0.45，避免短词误撞）
                    if ktv_romaji_ok and st_romaji_ok and ktv_fuzzy and st_fuzzy and min(len(ktv_fuzzy), len(st_fuzzy)) >= 5:
                        if ktv_fuzzy in st_fuzzy or st_fuzzy in ktv_fuzzy:
                            ratio = min(len(ktv_fuzzy), len(st_fuzzy)) / max(len(ktv_fuzzy), len(st_fuzzy))
                            if ratio >= 0.45:
                                sub_sim = 0.68 + 0.24 * ratio
                                if sub_sim > sim:
                                    sim = sub_sim
                                    reason = f"fuzzy_romaji_substr ({ktv_fuzzy} ~ {st_fuzzy})"
                    # 3. 模糊罗马音编辑相似度（仅当双侧罗马音转换完整可靠）
                    if ktv_romaji_ok and st_romaji_ok and ktv_fuzzy and st_fuzzy and min(len(ktv_fuzzy), len(st_fuzzy)) >= 4:
                        seq_sim = difflib.SequenceMatcher(None, ktv_fuzzy, st_fuzzy).ratio()
                        if seq_sim > sim:
                            sim = seq_sim
                            reason = f"fuzzy_romaji_sim ({ktv_fuzzy} vs {st_fuzzy})"
                    # 4. 平假名/CJK 原文编辑相似度 & bigram（保留全部汉字参与比对）
                    if ktv_hira and st_hira and min(len(ktv_hira), len(st_hira)) >= 2:
                        h_sim = difflib.SequenceMatcher(None, ktv_hira, st_hira).ratio()
                        bg_sim = _bigram_jaccard(ktv_hira, st_hira)
                        cjk_sim = max(h_sim, bg_sim)
                        if cjk_sim > sim:
                            sim = cjk_sim
                            reason = f"kana_cjk_sim ({ktv_hira} vs {st_hira})"

                if sim > best_sim:
                    best_sim = sim
                    best_reason = reason
                    best_matched_text = st

            if best_sim <= 0:
                continue

            # 同演唱者完全一致轻微加权，跨独唱/合作轻微降权
            if ktv_mids and ktv_mids == s_mids:
                final_score = min(0.99, best_sim + 0.04)
                member_match = "exact"
            elif ktv_mids and (ktv_mids & s_mids):
                is_solo_mismatch = (len(ktv_mids) == 1) != (len(s_mids) == 1)
                final_score = max(0.0, best_sim - (0.06 if is_solo_mismatch else 0.0))
                member_match = "partial"
            else:
                final_score = max(0.0, best_sim - 0.05)
                member_match = "group"

            if final_score >= min_score:
                conf = "high" if final_score >= 0.80 else ("medium" if final_score >= 0.60 else "low")
                scored.append((
                    final_score,
                    {
                        "video_id": s["id"],
                        "title_ja": s.get("title_ja") or s.get("title") or "",
                        "title_en": s.get("title_en") or "",
                        "aliases": s.get("aliases") or [],
                        "memberIds": sorted(s_mids),
                        "members": s.get("members") or [],
                        "views": int(s.get("views") or 0),
                        "youtubeUrl": f"https://youtu.be/{s['id']}",
                        "score": round(final_score, 3),
                        "confidence": conf,
                        "memberMatch": member_match,
                        "matchReason": best_reason,
                        "matchedToken": best_matched_text,
                        "overrideSnippet": {bvid: s["id"]},
                    },
                ))

        scored.sort(key=lambda x: (-x[0], -x[1]["views"]))
        top_cands = [c for _, c in scored[:max_candidates]]
        if top_cands:
            with_candidates_count += 1

        items.append({
            "bvid": bvid,
            "ktvTitle": ktv_title,
            "ktvUrl": u.get("url") or f"https://www.bilibili.com/video/{bvid}/",
            "views": int(u.get("views") or 0),
            "publishDate": u.get("publishDate") or "",
            "memberIds": sorted(ktv_mids),
            "singerIds": u.get("singerIds") or [],
            "groupIds": group_ids,
            "reason": u.get("reason") or "",
            "ktvCore": ktv_core,
            "ktvRomaji": ktv_romaji,
            "candidates": top_cands,
        })

    # 将有高置信候选的条目排在前面，方便人工一键审阅确认
    items.sort(
        key=lambda x: (
            1 if x["candidates"] else 0,
            x["candidates"][0]["score"] if x["candidates"] else 0.0,
            x["views"],
        ),
        reverse=True,
    )
    return {
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "仅供人工一键确认后写入 data/ktv_overrides.json 的 bvid_to_video_id，绝不自动强绑",
        "romajiEngine": ROMAJI_ENGINE,
        "summary": {
            "totalUnmatched": len(unmatched),
            "withCandidates": with_candidates_count,
            "highConfidence": sum(1 for it in items if it["candidates"] and it["candidates"][0]["confidence"] == "high"),
            "mediumConfidence": sum(1 for it in items if it["candidates"] and it["candidates"][0]["confidence"] == "medium"),
        },
        "items": items,
    }


def write_unlinked_candidates(payload: dict[str, Any], out_path: Path) -> None:
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out_path)


def build_coverage(
    root: Path = ROOT_DIR,
    override_videos: list[dict[str, Any]] | None = None,
    published_only: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    songs_data, songs, songs_by_id, song_index = build_song_index(root)
    link_overrides = load_ktv_link_overrides(root)

    ktv_data = _load_js_object(root / "assets" / "ktv_videos.js", "__HOLO_KTV_DATA__")
    raw_videos: list[dict[str, Any]] = override_videos if override_videos is not None else (ktv_data.get("videos") or [])

    if published_only:
        try:
            scripts_dir = str(root / "scripts")
            if scripts_dir not in sys.path:
                sys.path.insert(0, scripts_dir)
            import ktv_audit
            overrides = ktv_audit.load_overrides(root)
            videos = []
            for v in raw_videos:
                st = v.get("reviewStatus")
                if not st:
                    st = ktv_audit.classify_ktv_video(v, overrides)["status"]
                if st == "published":
                    videos.append(v)
        except Exception:
            videos = [v for v in raw_videos if v.get("reviewStatus", "published") == "published"]
    else:
        videos = raw_videos

    # Map songs -> ktv bvids
    by_song: dict[str, dict[str, list[str]]] = {}
    video_meta: dict[str, dict[str, Any]] = {}
    matched_exact_bvids: list[str] = []
    matched_other_bvids: list[str] = []
    unmatched: list[dict[str, Any]] = []
    ignored: list[dict[str, Any]] = []
    match_details: list[dict[str, Any]] = []

    def _add_link(song_id: str, bvid: str, kind: str) -> None:
        entry = by_song.setdefault(song_id, {"exact": [], "other": []})
        if bvid not in entry[kind]:
            entry[kind].append(bvid)

    for v in videos:
        bvid = v.get("bvid") or ""
        title = v.get("title") or ""
        ktv_member_ids, singer_ids, group_ids = _extract_ktv_members(v)

        video_meta[bvid] = {
            "bvid": bvid,
            "title": title,
            "url": v.get("url") or f"https://www.bilibili.com/video/{bvid}/",
            "views": int(v.get("views") or 0),
            "publishDate": v.get("publishDate") or "",
            "duration": int(v.get("duration") or 0),
            "uploader": v.get("uploader") or "",
            "singerIds": singer_ids,
            "memberIds": sorted(ktv_member_ids),
            "groupIds": group_ids,
        }

        if bvid in MANUAL_IGNORE:
            ignored.append({"bvid": bvid, "title": title, "reason": MANUAL_IGNORE[bvid]})
            continue

        if bvid in link_overrides:
            ov = link_overrides[bvid]
            exact_hits = []
            other_hits = []
            for sid in ov.get("exact") or []:
                if sid in songs_by_id:
                    _add_link(sid, bvid, "exact")
                    exact_hits.append(sid)
            for sid in ov.get("other") or []:
                if sid in songs_by_id:
                    _add_link(sid, bvid, "other")
                    other_hits.append(sid)
            if exact_hits:
                matched_exact_bvids.append(bvid)
                match_details.append({
                    "bvid": bvid,
                    "ktvTitle": title,
                    "status": "exact",
                    "songId": exact_hits[0],
                    "songTitle": songs_by_id[exact_hits[0]].get("title", ""),
                    "score": 999,
                    "via": "override",
                })
                continue
            if other_hits:
                matched_other_bvids.append(bvid)
                match_details.append({
                    "bvid": bvid,
                    "ktvTitle": title,
                    "status": "other",
                    "songId": other_hits[0],
                    "songTitle": songs_by_id[other_hits[0]].get("title", ""),
                    "score": 999,
                    "via": "override",
                })
                continue
            # 若人工覆写指向的 song_id 全部不存在于当前曲库，不静默丢弃视频，回退到正常匹配流程

        ktv_tokens = _title_core_tokens(title)
        ktv_compact = _extract_primary_song_part(title)

        candidates: list[tuple[int, int, str, bool, dict[str, Any]]] = []
        for s, s_toks, s_compacts, s_member_ids in song_index:
            tscore = _score_title_match(ktv_tokens, ktv_compact, s_toks, s_compacts)
            if tscore <= 0:
                continue
            rel, sbonus = _singer_relation(ktv_member_ids, group_ids, s_member_ids, s)
            # For weak substring / 2-char / single-kana matches (< 130), require exact normalized member match
            if tscore < 130 and rel != "exact":
                continue
            is_exact_compact = bool(ktv_compact and (ktv_compact in s_compacts or _kata_to_hira(ktv_compact) in s_compacts))
            candidates.append((tscore, sbonus, rel, is_exact_compact, s))

        if not candidates:
            unmatched.append({
                "bvid": bvid,
                "title": title,
                "url": video_meta[bvid]["url"],
                "views": video_meta[bvid]["views"],
                "publishDate": video_meta[bvid]["publishDate"],
                "singerIds": singer_ids,
                "memberIds": sorted(ktv_member_ids),
                "groupIds": group_ids,
                "reason": _classify_unmatched_reason({"title": title, "singerIds": singer_ids, "groupIds": group_ids}),
            })
            continue

        # Partition exact singer matches vs other-version matches
        exact_cands = [c for c in candidates if c[2] == "exact"]
        other_cands = [c for c in candidates if c[2] in ("other", "unknown")]

        if exact_cands:
            exact_cands.sort(
                key=lambda x: (
                    -(x[0] + x[1]),
                    1 if (x[4].get("versionKind") == "live" and not x[3]) else 0,
                    -(x[4].get("views") or 0),
                )
            )
            best_score = exact_cands[0][0]
            best_is_exact_nonlive = (
                exact_cands[0][4].get("versionKind") != "live"
                and exact_cands[0][3]
            )
            # Link the top exact song (and any near-tied official release / duplicate song entry with same title)
            linked_ids = []
            for ts, sb, rel, is_ec, s in exact_cands:
                if best_is_exact_nonlive and s.get("versionKind") == "live" and not is_ec:
                    continue
                if ts >= best_score - 5 and len(linked_ids) < 2:
                    _add_link(s["id"], bvid, "exact")
                    linked_ids.append(s["id"])
            # Also mark high-confidence same-title songs by different singers as "other"
            for ts, sb, rel, _is_ec, s in other_cands:
                if rel == "other" and ts >= 155 and s["id"] not in linked_ids:
                    _add_link(s["id"], bvid, "other")
            matched_exact_bvids.append(bvid)
            match_details.append({
                "bvid": bvid,
                "ktvTitle": title,
                "status": "exact",
                "songId": linked_ids[0],
                "songTitle": songs_by_id[linked_ids[0]].get("title", ""),
                "score": best_score,
            })
        else:
            other_cands.sort(key=lambda x: (-x[0], -(x[4].get("views") or 0)))
            best_score = other_cands[0][0]
            # Only attach as "other" version if title match is high-confidence
            if best_score >= 135:
                linked_ids = []
                for ts, sb, rel, _is_ec, s in other_cands:
                    if ts >= best_score - 5 and len(linked_ids) < 5:
                        _add_link(s["id"], bvid, "other")
                        linked_ids.append(s["id"])
                matched_other_bvids.append(bvid)
                match_details.append({
                    "bvid": bvid,
                    "ktvTitle": title,
                    "status": "other",
                    "songId": linked_ids[0],
                    "songTitle": songs_by_id[linked_ids[0]].get("title", ""),
                    "score": best_score,
                })
            else:
                unmatched.append({
                    "bvid": bvid,
                    "title": title,
                    "url": video_meta[bvid]["url"],
                    "views": video_meta[bvid]["views"],
                    "publishDate": video_meta[bvid]["publishDate"],
                    "singerIds": singer_ids,
                    "memberIds": sorted(ktv_member_ids),
                    "groupIds": group_ids,
                    "reason": _classify_unmatched_reason({"title": title, "singerIds": singer_ids, "groupIds": group_ids}),
                    "nearMiss": other_cands[0][4].get("title", ""),
                    "nearScore": best_score,
                })

    # Clean up redundant entries: if a song has exact links, keep both exact & other (sorted by views desc)
    for sid, entry in by_song.items():
        entry["exact"].sort(key=lambda b: (video_meta[b]["publishDate"], video_meta[b]["views"]), reverse=True)
        entry["other"].sort(key=lambda b: (video_meta[b]["publishDate"], video_meta[b]["views"]), reverse=True)

    # Compute tier stats
    def _tier_stats(subset: list[dict[str, Any]]) -> dict[str, int]:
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

    tiers = {
        "all": _tier_stats(songs),
        "30m": _tier_stats([s for s in songs if (s.get("views") or 0) >= 30_000_000]),
        "10m": _tier_stats([s for s in songs if (s.get("views") or 0) >= 10_000_000]),
        "5m": _tier_stats([s for s in songs if (s.get("views") or 0) >= 5_000_000]),
        "1m": _tier_stats([s for s in songs if (s.get("views") or 0) >= 1_000_000]),
    }

    payload = {
        "updatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "songUpdatedAt": songs_data.get("updatedAt") or "",
        "ktvUpdatedAt": ktv_data.get("updatedAt") or "",
        "summary": {
            "totalKtv": len(videos),
            "matchedExactKtv": len(matched_exact_bvids),
            "matchedOtherKtv": len(matched_other_bvids),
            "unmatchedKtv": len(unmatched),
            "ignoredKtv": len(ignored),
            "tiers": tiers,
        },
        "bySong": by_song,
    }

    unlinked_candidates = build_unlinked_candidates(unmatched, song_index)

    audit = {
        "summary": payload["summary"],
        "unmatched": unmatched,
        "unlinkedCandidates": unlinked_candidates,
        "ignored": ignored,
        "matchDetails": match_details,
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


def write_js(payload: dict[str, Any], out_path: Path) -> None:
    content = (
        "/* Auto-generated by scripts/build_ktv_coverage.py */\n"
        "window.__HOLO_KTV_COVERAGE__="
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        + ";\n"
    )
    tmp = out_path.with_suffix(".js.tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(out_path)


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
        pct = (t["exact"] / t["total"] * 100) if t["total"] else 0.0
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
        f"songs exact={t_all['exact']}/{t_all['total']} ({t_all['exact']/t_all['total']*100:.1f}%), "
        f"10M+ exact={t_10m['exact']}/{t_10m['total']} ({t_10m['exact']/t_10m['total']*100:.1f}%)"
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
