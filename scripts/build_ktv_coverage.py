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
    s = re.sub(r"[\s_\-–—―−·•・!！?？,，。.、:：;；'\"“”‘’/／\\|~～♡♥☆★♪♫♬＆&×*#＋+`]+", "", s)
    return s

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
for _extra in ["hololive", "ホロライブ", "holoen", "holoid", "coveredby", "歌ってみた", "こぼかなえる", "森カリオペ", "宝鐘マリン", "星街すいせい", "白上フブキ", "湊あくあ", "百鬼あやめ", "兔田佩克拉", "兎田ぺこら", "常闇トワ", "天音かなた", "博衣こより", "沙花叉クロヱ", "ラプラスダークネス", "風真いろは", "鷹嶺ルイ", "轟はじめ", "音乃瀬奏", "輪堂千速", "一条莉々華", "儒烏風亭らでん", "火威青", "水宮枢", "虎金妃笑虎", "響咲リオナ", "綺々羅々ヴィヴィ", "戌神ころね", "猫又おかゆ", "大神ミオ", "大空スバル", "さくらみこ", "ときのそら", "ロボ子さん", "夏色まつり", "赤井はあと", "白銀ノエル", "不知火フレア", "角巻わため", "姫森ルーナ", "桃鈴ねね", "尾丸ポルカ", "雪花ラミィ", "獅白ぼたん", "癒月ちょこ", "紫咲シオン", "夜空メル", "桐生ココ", "潤羽るしあ", "アキローゼンタール"]:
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
_PAREN_RE = re.compile(r"\(([^)]*)\)|（([^）]*)）")
_NOISE_TAG_RE = re.compile(
    r"(?:ktv|纯k|純k|自用|カラオケ|ニコカラ|字幕|歌词|歌詞|逐字|双语|中日|罗马音|假名|平假名|注音|"
    r"跟唱|练歌|纯享|特效|卡拉ok|歌ってみた|踊ってみた|弾き語り|生誕|生诞|高音质|高画质|オリジナル|カバー|"
    r"(?<![a-z])(?:karaoke|official|music\s*video|anime\s*mv|original\s*anime\s*mv|original\s*song|"
    r"original\s*rap|original|covered\s*by|cover|3d\s*live|sololive|live|ver\.?|version|mv|pv|"
    r"off\s*vocal|inst|hololive|full\.?\s*ver|full|short|shorts|youtube|nico|niconico|"
    r"feat\.?|prod\.?|4k|1080p|60fps|hdr|english|promise|advent|justice|myth|regloss|"
    r"flow\s*glow|blue\s*journey|idol\s*project|april\s*fool'?s|hi-res|hires)(?![a-z])|"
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
    "hatsune", "miku", "hatsunemiku", "roselia", "deco27", "kanaria", "ayase", "eve", "yoasobi",
    "fhana", "radwimps", "zutomayo", "reol", "ado", "sakanaction", "サカナクション",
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
        # Split on typical title/artist separators
        for p in re.split(r"[/／|｜]|[\s]+[-–—―_]+[\s]+|\|\||　{2,}", chunk):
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
        if re.search(r"[^\s]-[^\s]", p):
            sub_candidates.extend(x.strip() for x in p.split("-") if x.strip())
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
            tokens.update(_extract_song_segments(et))
    return tokens


def _song_singers(song: dict[str, Any]) -> set[str]:
    ms = set(song.get("members") or [])
    if song.get("soloMember"):
        ms.add(song["soloMember"])
    return ms


def _singer_relation(ktv_singers_set: set[str], ktv_groups: list[str], song: dict[str, Any]) -> tuple[str, int]:
    """Return ('exact'|'other'|'unknown', bonus_score)."""
    song_ms = _song_singers(song)
    is_collab = bool(song.get("isCollab"))

    # Special case: hololive IDOL PROJECT / full-branch ensemble tags where ktv_singers has empty singerIds
    if not ktv_singers_set and ktv_groups:
        gset = set(ktv_groups)
        if "hololive IDOL PROJECT" in gset:
            if len(song_ms) >= 5 or "hololive" in (song.get("channel") or "").lower():
                return "exact", 40
            return "other", 0
        return "unknown", 0

    if not ktv_singers_set:
        return "unknown", 0

    if ktv_singers_set == song_ms:
        return "exact", 100

    # Large ensemble (e.g. Ochame Kinou 24/25 members, Blue Journey 23 members, Hoshimatic 9 members)
    overlap = len(ktv_singers_set & song_ms)
    if overlap > 0:
        min_len = min(len(ktv_singers_set), len(song_ms))
        max_len = max(len(ktv_singers_set), len(song_ms))
        # Exact match for solo vs solo already returned above.
        # If one side is a large collab (>= 6) and the smaller side covers >= 60% of the intersection, treat carefully:
        if max_len >= 6 and overlap / min_len >= 0.8 and overlap >= 4:
            return "exact", 60
        # Collab vs solo: e.g. Bibbidiba Kanaken (3 members) vs Suisei (1 member) -> OTHER version!
        if not is_collab and len(ktv_singers_set) >= 2:
            return "other", 0
        if is_collab and len(ktv_singers_set) == 1:
            return "other", 0
        # Two different multi-member collabs sharing a member (e.g. III LYRA vs III Marine&Kobo) -> OTHER!
        if overlap / max_len < 0.6:
            return "other", 0
        return "exact", 45

    return "other", 0


def _score_title_match(ktv_tokens: set[str], ktv_body_compact: str, song_tokens: set[str], song_title_compact: str) -> int:
    """Compute title match score (0 means no confident match)."""
    best = 0
    # 1. Exact token match (strongest!)
    common = ktv_tokens & song_tokens
    for tok in common:
        if tok in STOP_TOKENS:
            continue
        if len(tok) >= 4:
            best = max(best, 160 + min(len(tok), 25))
        elif len(tok) == 3:
            # 3-char Latin/ASCII tokens like "rip", "iii" are fine if exact token match
            best = max(best, 145)
        elif len(tok) == 2 and any(ord(ch) > 127 for ch in tok):
            # 2-char CJK titles like "恋", "花", "嘘", "桜", "心", "愛" -> require exact token match
            best = max(best, 120)

    if best >= 145:
        return best

    # 2. Substring match for longer distinctive titles (>= 5 chars, or >= 4 CJK chars)
    for st in song_tokens:
        if st in STOP_TOKENS:
            continue
        is_cjk = any(ord(ch) > 127 for ch in st)
        min_sub = 4 if is_cjk else 6
        if len(st) >= min_sub and st in ktv_body_compact:
            best = max(best, 100 + min(len(st), 20))
    for kt in ktv_tokens:
        if kt in STOP_TOKENS:
            continue
        is_cjk = any(ord(ch) > 127 for ch in kt)
        min_sub = 4 if is_cjk else 6
        if len(kt) >= min_sub and kt in song_title_compact:
            best = max(best, 95 + min(len(kt), 20))
    return best


def _extract_primary_song_part(ktv_title: str) -> str:
    """Quick clean of KTV title for substring safety checks (strips tags and singers)."""
    s = _basic_norm(ktv_title)
    s = _BRACKET_RE.sub(" ", s)
    s = _PAREN_RE.sub(" ", s)
    s = re.sub(r"\bcovered\s+by\b.*$", " ", s, flags=re.I)
    s = _NOISE_TAG_RE.sub(" ", s)
    c = _compact(s)
    for pat in _SINGER_STRIP_PATTERNS:
        if pat in c:
            c = c.replace(pat, "")
    return c


def _extract_primary_yt_part(song: dict[str, Any]) -> str:
    base_title = song.get("title") or song.get("ytTitle") or ""
    s = _basic_norm(base_title)
    s = _BRACKET_RE.sub(lambda m: " " + (m.group(1) or m.group(2) or m.group(3) or m.group(4) or "") + " ", s)
    s = _PAREN_RE.sub(" ", s)
    s = _NOISE_TAG_RE.sub(" ", s)
    c = _compact(s)
    for pat in _SINGER_STRIP_PATTERNS:
        if pat in c:
            c = c.replace(pat, "")
    return c


def _classify_unmatched_reason(video: dict[str, Any]) -> str:
    t = video.get("title") or ""
    if re.search(r"(live\s*ver|生誕|生诞|周年|concert|fes|1st\s*live|2nd\s*live|3rd\s*live|4th\s*live|5th\s*live|6th\s*live|歌枠|karaoke\s*stream|弹唱|弾き語り)", t, re.I):
        return "live_or_stream"
    if not video.get("singerIds") and not video.get("groupIds"):
        return "no_singer_tag"
    if re.search(r"(cover|歌ってみた|covered)", t, re.I):
        return "likely_missing_cover_or_alias"
    return "likely_missing_song_or_alias"


def build_coverage(root: Path = ROOT_DIR) -> tuple[dict[str, Any], dict[str, Any]]:
    songs_data = json.loads((root / "data" / "songs.json").read_text(encoding="utf-8"))
    songs: list[dict[str, Any]] = songs_data.get("songs") or []
    songs_by_id = {s["id"]: s for s in songs}

    ktv_data = _load_js_object(root / "assets" / "ktv_videos.js", "__HOLO_KTV_DATA__")
    videos: list[dict[str, Any]] = ktv_data.get("videos") or []

    # Load optional song translations/aliases
    trans_by_id: dict[str, list[str]] = {}
    trans_path = root / "assets" / "song_translations.js"
    if trans_path.exists():
        raw_t = trans_path.read_text(encoding="utf-8", errors="ignore")
        # Extract byId entries loosely via regex (since JS object keys may be unquoted)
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

    # Pre-index songs (use canonical title + curated translations; avoid polluting tokens with
    # multi-track ytTitle strings like "TEMPLATE / Wicked" when title is already populated).
    song_index: list[tuple[dict[str, Any], set[str], str]] = []
    for s in songs:
        extras: list[str] = []
        if not (s.get("title") or "").strip():
            extras.append(s.get("ytTitle") or "")
        if s["id"] in trans_by_id:
            extras.extend(trans_by_id[s["id"]])
        toks = _title_core_tokens(s.get("title") or "", extras)
        body_compact = _extract_primary_yt_part(s)
        song_index.append((s, toks, body_compact))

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
        # Always fall back to ktv_singers.classify if singerIds/groupIds missing (e.g., after sync script change)
        singer_ids = list(v.get("singerIds") or [])
        group_ids = list(v.get("groupIds") or [])
        if not singer_ids and not group_ids:
            singer_ids, group_ids = ktv_singers.classify(title, bvid)

        video_meta[bvid] = {
            "bvid": bvid,
            "title": title,
            "url": v.get("url") or f"https://www.bilibili.com/video/{bvid}/",
            "views": int(v.get("views") or 0),
            "publishDate": v.get("publishDate") or "",
            "duration": int(v.get("duration") or 0),
            "uploader": v.get("uploader") or "",
            "singerIds": singer_ids,
            "groupIds": group_ids,
        }

        if bvid in MANUAL_IGNORE:
            ignored.append({"bvid": bvid, "title": title, "reason": MANUAL_IGNORE[bvid]})
            continue

        if bvid in MANUAL_LINKS:
            ov = MANUAL_LINKS[bvid]
            for sid in ov.get("exact") or []:
                if sid in songs_by_id:
                    _add_link(sid, bvid, "exact")
            for sid in ov.get("other") or []:
                if sid in songs_by_id:
                    _add_link(sid, bvid, "other")
            if ov.get("exact"):
                matched_exact_bvids.append(bvid)
            elif ov.get("other"):
                matched_other_bvids.append(bvid)
            continue

        ktv_tokens = _title_core_tokens(title)
        ktv_compact = _extract_primary_song_part(title)
        singer_set = set(singer_ids)

        candidates: list[tuple[int, int, str, dict[str, Any]]] = []
        for s, s_toks, s_compact in song_index:
            tscore = _score_title_match(ktv_tokens, ktv_compact, s_toks, s_compact)
            if tscore <= 0:
                continue
            rel, sbonus = _singer_relation(singer_set, group_ids, s)
            # For weak substring matches (< 130), require exact or strong singer overlap to avoid noise
            if tscore < 130 and rel != "exact":
                continue
            candidates.append((tscore, sbonus, rel, s))

        if not candidates:
            unmatched.append({
                "bvid": bvid,
                "title": title,
                "url": video_meta[bvid]["url"],
                "views": video_meta[bvid]["views"],
                "publishDate": video_meta[bvid]["publishDate"],
                "singerIds": singer_ids,
                "groupIds": group_ids,
                "reason": _classify_unmatched_reason({"title": title, "singerIds": singer_ids, "groupIds": group_ids}),
            })
            continue

        # Partition exact singer matches vs other-version matches
        exact_cands = [c for c in candidates if c[2] == "exact"]
        other_cands = [c for c in candidates if c[2] in ("other", "unknown")]

        if exact_cands:
            exact_cands.sort(key=lambda x: (-(x[0] + x[1]), -(x[3].get("views") or 0)))
            best_score = exact_cands[0][0]
            # Link the top exact song (and any near-tied official release / duplicate song entry with same title)
            linked_ids = []
            for ts, sb, rel, s in exact_cands:
                if ts >= best_score - 5 and len(linked_ids) < 2:
                    _add_link(s["id"], bvid, "exact")
                    linked_ids.append(s["id"])
            # Also mark high-confidence same-title songs by different singers as "other"
            for ts, sb, rel, s in other_cands:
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
            other_cands.sort(key=lambda x: (-x[0], -(x[3].get("views") or 0)))
            best_score = other_cands[0][0]
            # Only attach as "other" version if title match is high-confidence
            if best_score >= 135:
                linked_ids = []
                for ts, sb, rel, s in other_cands:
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
                    "groupIds": group_ids,
                    "reason": _classify_unmatched_reason({"title": title, "singerIds": singer_ids, "groupIds": group_ids}),
                    "nearMiss": other_cands[0][3].get("title", ""),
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

    audit = {
        "summary": payload["summary"],
        "unmatched": unmatched,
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
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    out_path.write_text(content, encoding="utf-8")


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
    parser.add_argument("--report-md", default=None)
    parser.add_argument("--report-json", default=None)
    args = parser.parse_args()

    payload, audit = build_coverage(ROOT_DIR)
    write_js(payload, Path(args.out))
    sm = payload["summary"]
    t_all = sm["tiers"]["all"]
    t_10m = sm["tiers"]["10m"]
    print(
        f"KTV coverage written to {args.out}: "
        f"exact={sm['matchedExactKtv']}, other={sm['matchedOtherKtv']}, unmatched={sm['unmatchedKtv']} / {sm['totalKtv']} KTV; "
        f"songs exact={t_all['exact']}/{t_all['total']} ({t_all['exact']/t_all['total']*100:.1f}%), "
        f"10M+ exact={t_10m['exact']}/{t_10m['total']} ({t_10m['exact']/t_10m['total']*100:.1f}%)"
    )
    if args.report_md:
        write_markdown_report(audit, Path(args.report_md))
        print(f"Markdown report written to {args.report_md}")
    if args.report_json:
        Path(args.report_json).write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"JSON audit written to {args.report_json}")


if __name__ == "__main__":
    main()
