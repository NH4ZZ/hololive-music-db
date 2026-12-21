"""未匹配视频的人工复核候选。此处的分数不参与正式曲目绑定。"""

from __future__ import annotations

import datetime
import difflib
import re
import unicodedata
from typing import Any, NamedTuple

from ktv_matching import IndexedSong
from ktv_text import compact, extract_compact_part, extract_ktv_members, extract_primary_song_part, kata_to_hira

try:
    import pykakasi as _pykakasi  # type: ignore
    _KAKASI = _pykakasi.kakasi()
    ROMAJI_ENGINE = "pykakasi"
except Exception:
    _KAKASI = None
    ROMAJI_ENGINE = "local_kana_romaji"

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
    hira = kata_to_hira(s.lower())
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


def _fuzzy_romaji(r: str) -> str:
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


def _bigram_jaccard(a: str, b: str) -> float:
    sa = {a[i:i + 2] for i in range(len(a) - 1)}
    sb = {b[i:i + 2] for i in range(len(b) - 1)}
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


class _Reading(NamedTuple):
    hira: str
    romaji: str
    fuzzy: str
    reliable: bool


def _reading(text: str) -> _Reading:
    romaji = compact(kana_to_romaji(text))
    return _Reading(kata_to_hira(text), romaji, _fuzzy_romaji(romaji), _romaji_ascii_reliable(text, romaji))


def _similarity(video: _Reading, song: _Reading) -> tuple[float, str]:
    if len(video.romaji) >= 3 and video.romaji == song.romaji:
        return 0.96, f"romaji_exact ({video.romaji})"

    score, reason = 0.0, ""
    a, b = video.fuzzy, song.fuzzy
    shorter = min(len(a), len(b))
    if video.reliable and song.reliable and shorter >= 4:
        if a == b:
            return 0.92, f"fuzzy_romaji_exact ({a})"
        if shorter >= 5 and (a in b or b in a):
            ratio = shorter / max(len(a), len(b))
            if ratio >= 0.45:
                score = 0.68 + 0.24 * ratio
                reason = f"fuzzy_romaji_substr ({a} ~ {b})"
        similarity = difflib.SequenceMatcher(None, a, b).ratio()
        if similarity > score:
            score, reason = similarity, f"fuzzy_romaji_sim ({a} vs {b})"

    # 原文保留未转写的汉字。同分时沿用前一条规则给出的理由。
    a, b = video.hira, song.hira
    if min(len(a), len(b)) >= 2:
        similarity = max(difflib.SequenceMatcher(None, a, b).ratio(), _bigram_jaccard(a, b))
        if similarity > score:
            return similarity, f"kana_cjk_sim ({a} vs {b})"
    return score, reason


def _score_candidate(
    bvid: str, video: _Reading, ktv_mids: set[str], entry: IndexedSong, min_score: float,
) -> tuple[float, dict[str, Any]] | None:
    s, _, compacts, s_mids = entry
    titles = [s.get("title_ja"), s.get("title_en"), s.get("title"), *(s.get("aliases") or [])]
    texts = [extract_compact_part(str(title)) for title in titles if title]
    texts.extend(compacts)
    best_sim, best_reason, best_matched_text = 0.0, "", ""
    for text in dict.fromkeys(texts):
        if text:
            sim, reason = _similarity(video, _reading(text))
            if sim > best_sim:
                best_sim, best_reason, best_matched_text = sim, reason, text
    if best_sim <= 0:
        return None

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
    if final_score < min_score:
        return None

    conf = "high" if final_score >= 0.80 else ("medium" if final_score >= 0.60 else "low")
    return final_score, {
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
    }


def build_unlinked_candidates(
    unmatched: list[dict[str, Any]],
    song_index: list[IndexedSong],
    max_candidates: int = 3,
    min_score: float = 0.50,
) -> dict[str, Any]:
    """只在同成员曲目中挑选候选。企划没有成员命中时再查大型合唱。"""
    by_member_id: dict[str, list[IndexedSong]] = {}
    group_pool: list[IndexedSong] = []
    for entry in song_index:
        for mid in entry.members:
            by_member_id.setdefault(mid, []).append(entry)
        if len(entry.members) >= 5 or "hololive" in (entry.song.get("channel") or "").lower():
            group_pool.append(entry)

    items: list[dict[str, Any]] = []
    for u in unmatched:
        bvid = str(u.get("bvid") or "")
        ktv_title = str(u.get("title") or "")
        ktv_mids = set(u.get("memberIds") or [])
        if not ktv_mids:
            ktv_mids, _, _ = extract_ktv_members(u)
        group_ids = list(u.get("groupIds") or [])

        ktv_core = extract_primary_song_part(ktv_title)
        reading = _reading(ktv_core)
        pool = {e.song["id"]: e for mid in ktv_mids for e in by_member_id.get(mid, [])}
        if not pool and "hololive IDOL PROJECT" in group_ids:
            pool = {e.song["id"]: e for e in group_pool}

        scored = []
        for entry in pool.values():
            result = _score_candidate(bvid, reading, ktv_mids, entry, min_score)
            if result is not None:
                scored.append(result)
        scored.sort(key=lambda x: (-x[0], -x[1]["views"]))
        top_cands = [c for _, c in scored[:max_candidates]]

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
            "ktvRomaji": reading.romaji,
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
    confidences = [it["candidates"][0]["confidence"] for it in items if it["candidates"]]
    return {
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "note": "仅供人工一键确认后写入 data/ktv_overrides.json 的 bvid_to_video_id，绝不自动强绑",
        "romajiEngine": ROMAJI_ENGINE,
        "summary": {
            "totalUnmatched": len(unmatched),
            "withCandidates": len(confidences),
            "highConfidence": confidences.count("high"),
            "mediumConfidence": confidences.count("medium"),
        },
        "items": items,
    }
