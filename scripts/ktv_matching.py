"""按人工绑定或歌名和演唱者判定同版、他版。正式覆盖与待审队列共用。"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, NamedTuple

from ktv_text import (
    STOP_TOKENS,
    extract_compact_part,
    extract_ktv_members,
    extract_primary_song_part,
    extract_song_compacts,
    kata_to_hira,
    song_member_ids,
    title_core_tokens,
)

ROOT_DIR = Path(__file__).resolve().parent.parent
LinkOverrides = dict[str, dict[str, list[str]]]


class IndexedSong(NamedTuple):
    song: dict[str, Any]
    tokens: set[str]
    compacts: list[str]
    members: set[str]


class SongLinks(NamedTuple):
    exact: list[str]
    other: list[str]
    score: int
    manual: bool = False


# Manual overrides: bvid -> {"exact": [song_id, ...]} or {"other": [song_id, ...]}
# Only add verified mappings here when automated matching cannot resolve reliably
# (e.g., incomplete member lists on group MVs in data/songs.json, self-titled songs, or title typos).
MANUAL_LINKS: dict[str, dict[str, Any]] = {
    "BV1E4CqzaEk3": {"exact": ["Mfcj1AdnzhQ"]},  # FLOW GLOW - BOUNCE BACK!
    "BV1kKC6zkEia": {"exact": ["FLuj-J_8OrQ"]},  # hololive Promise - La Mascarade
    "BV1mQnL6LEfT": {"exact": ["iSQYbf9XFg8"]},  # nepolabo x holoX - Watcha Gatcha!
    "BV1QstT6jEiW": {"exact": ["2rSsMNrsDXE"]},  # holoX Lui x Iroha - Private EyeZ (KTV tag pulls all 5 holoX)
    "BV1WFh56tEsE": {"exact": ["mQy7pgEslwM"]},  # Hoshimatic Project - GET THE CROWN
    "BV15YgV6sE9h": {"exact": ["hpZUwzlOBOY"]},  # hololive English -Advent- - Spotlight
    "BV1jTJK6hEWR": {"exact": ["xtYdo3HteYU"]},  # Minato Aqua - キズナトキセキ with hololive JP
    "BV1BFe6z5ECK": {"exact": ["R7C5Hb4Lp8I"]},  # Ookami Mio feat. Fubuki/Subaru/Miko - ドッタバッタ珍道中!
    "BV114tWzFEcw": {"exact": ["jAOqZqQXbqM"]},  # ReGLOSS - サクラミラージュ
    "BV1EuwdzrEu7": {"exact": ["oA0CpI0vCK4"]},  # Nanashi Mumei - mumei (self-titled)
    "BV1n7gs6PE2o": {"exact": ["rZURT15BljE"]},  # Aqua x Mea - おおかみは赤ずきんに恋をした (KTV typo 赤ずさん)
    "BV1mwHK6QEqS": {"other": ["Mb2Pdf7P-a4"]},  # 晴る: Kanaken KTV vs ReGLOSS cover in songs.json
    "BV16hsH6ZETe": {"exact": ["CYsxFfqtFjk"]},  # 不知火フレア & IRyS - 青く在れ (songs.json 仅列单人)
    "BV18TWm6jEek": {"exact": ["wxnTKRkpePs"], "other": ["tgcwdmMIdL0", "Ocit7t3q0yg", "vFDysagoQw0"]},  # Bling-Bang-Bang-Born / 沙花叉クロヱ ホロメン
    "BV1Rbna6NEbH": {"exact": ["mBuHQeL-OO8"]},  # 星街すいせい - TEMPLATE
    "BV17Qnq6REDg": {"exact": ["xP9AQmjqVGc"]},  # 白上フブキ&さくらみこ&百鬼あやめ&大神ミオ - 恋文前線
    "BV14ebp6JEpe": {"exact": ["SjACQutMV3A"]},  # ホロライブ1期生 - Secret Garden
    "BV17ag46aEKZ": {"exact": ["y0yJ6HjBrOA"]},  # hololive Dreams - 夢色ワンダー
    "BV1TvEB6BEUf": {"exact": ["xtYdo3HteYU"]},  # Minato Aqua - キズナトキセキ with hololive JP
    "BV1j9W2zTEGP": {"exact": ["xtYdo3HteYU"]},  # Minato Aqua - キズナトキセキ with hololive JP
    "BV1dYEv6GEDc": {"exact": ["I097di5uoBo"]},  # Blue Journey - 僕は独りだ
    "BV19aE96dEjv": {"exact": ["v7XbruOYI8g"]},  # Blue Journey - 水たまり
    "BV1w196BpE8h": {"exact": ["UA5JjEePTwU"], "other": ["NGeumGspO2g", "xYAKosXUprA"]},  # 兎田ぺこら & 宝鐘マリン - ブライダルドリーム
    "BV1zndoBhE8V": {"exact": ["kPqmld3_lSs"]},  # Hoshimatic Project - BEEP BEEP
    "BV19PQ6BYE72": {"exact": ["-wNSFmqhQsU"]},  # 星街すいせい with ホロライブファンタジー - 佐賀事変
    "BV1fzvUBXEpo": {"exact": ["R8eEQ_eOiXI"], "other": ["lUDPjyfmJrs", "OKr0rgXI3Tg"]},  # LYRA - III Justen x Sena Remix.ver
    "BV1ziWbzREhq": {"exact": ["nrwvhoFDwzY"]},  # 魔法少女ホロウィッチ！ - 微かな夕陽
    "BV1F142117Gy": {"exact": ["lUDPjyfmJrs"], "other": ["R8eEQ_eOiXI"]},  # 宝鐘マリン & こぼ・かなえる - III
    "BV1HF8K6aEyj": {"exact": ["lUDPjyfmJrs"], "other": ["R8eEQ_eOiXI"]},  # 宝鐘マリン & Kobo Kanaeru - III
    "BV1Ps4y157JY": {"exact": ["rAO-w9stKAU"]},  # 星街すいせい・AZKi・Moona・IRyS - story time
    "BV1h64y1b7VU": {"exact": ["EjlMPu5sEgw"], "other": ["YzgPJtBuOAE", "IAyJwHN1MZE", "8ysOxw8glG8"]},  # calliope x suisei - GETCHA!
    "BV122t36mEte": {"exact": ["7b9DWZ1OxwI"], "other": ["oU7VpykoIBk"]},  # 宝鐘マリン - 真夜中のドア〜stay with me
    "BV1Uk3J6vEoP": {"exact": ["tiTnyZ5QLao"]},  # SorAZ - 刹那ティックコード
    "BV1SQ5c64EFh": {"exact": ["QcBj02A8ln4"]},  # 紫咲シオン - シオン (self-titled)
    "BV1W6jAz6Eod": {"exact": ["QcBj02A8ln4"]},  # 紫咲シオン - シオン (self-titled)
    "BV1ZebW6MEq3": {"other": ["THdwYbaWAeM"]},  # 怪獣 (サカナクション): 星街すいせい cover vs AZKi×天音かなた cover
    "BV1nP1tzVEnk": {"exact": ["Ix_uXN_ybxc"]},  # ReGLOSS - 瞬間ハートビート (KTV 标题误拼 HoLOGSS)
    "BV1bSCtzRE2s": {"other": ["zbsKHOYJ62A"]},  # 女々しくて: 宝鐘マリン生诞 live 版 vs 火威青翻唱
}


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


def _parse_override_entry(val: Any) -> dict[str, list[str]]:
    if not isinstance(val, dict):
        return {"exact": _as_id_list(val), "other": []}
    exact = _as_id_list(val.get("exact"))
    other = _as_id_list(val.get("other"))
    single_id = str(val.get("video_id") or val.get("song_id") or val.get("id") or "").strip()
    target = other if str(val.get("kind") or "").strip().lower() == "other" else exact
    if single_id and single_id not in target:
        target.append(single_id)
    return {"exact": exact, "other": other}


def load_ktv_link_overrides(root: Path = ROOT_DIR) -> LinkOverrides:
    """外部绑定优先于内置修正。同一视频优先用 bvid_to_video_id。"""
    merged = {bvid: _parse_override_entry(val) for bvid, val in MANUAL_LINKS.items()}
    ov_path = root / "data" / "ktv_overrides.json"
    if not ov_path.exists():
        return merged
    raw = json.loads(ov_path.read_text(encoding="utf-8"))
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


def _translations(root: Path) -> dict[str, list[str]]:
    trans_by_id: dict[str, list[str]] = {}
    trans_path = root / "assets" / "song_translations.js"
    if trans_path.exists():
        raw_t = trans_path.read_text(encoding="utf-8")
        by_id = re.search(r"\bbyId\s*:\s*\{", raw_t)
        if by_id:
            chunk = re.split(r"\bbyBaseTitle\s*:", raw_t[by_id.end():], 1)[0]
            for m in re.finditer(r'"([A-Za-z0-9_-]{8,15})"\s*:\s*\{\s*zh\s*:\s*"([^"]+)"(?:\s*,\s*aliases\s*:\s*\[([^\]]*)\])?', chunk):
                sid = m.group(1)
                vals = [m.group(2)]
                if m.group(3):
                    vals.extend(re.findall(r'"([^"]+)"', m.group(3)))
                trans_by_id[sid] = vals
    return trans_by_id


def build_song_index(
    root: Path = ROOT_DIR,
) -> tuple[
    dict[str, Any],
    list[dict[str, Any]],
    dict[str, dict[str, Any]],
    list[IndexedSong],
]:
    songs_data = json.loads((root / "data" / "songs.json").read_text(encoding="utf-8"))
    songs: list[dict[str, Any]] = songs_data.get("songs") or []
    if not songs:
        raise ValueError("主曲库为空，停止重算 KTV 覆盖率和待审队列")
    songs_by_id = {s["id"]: s for s in songs}

    # 预构建同成员主标题紧凑索引，拦截 Wiki 历史错行污染的 ytTitle（如 Soar 错挂 ytTitle="ZIG-ZAG"）
    primary_ids: dict[tuple[str, str], set[str]] = {}
    for s in songs:
        p_comp = extract_compact_part((s.get("title_ja") or s.get("title") or "").strip())
        if len(p_comp) >= 3:
            for mid in song_member_ids(s):
                primary_ids.setdefault((mid, p_comp), set()).add(s["id"])

    song_index: list[IndexedSong] = []
    titles_by_performer: dict[frozenset[str], set[str]] = {}
    for s in songs:
        primary_title = (s.get("title_ja") or s.get("title") or "").strip()
        member_ids = song_member_ids(s)
        yt_sub = (s.get("ytTitle") or "").strip()
        yt_sub_valid = True
        if yt_sub and yt_sub.lower() != primary_title.lower():
            ytt_head = re.split(r"\s*[\(（]", yt_sub)[0]
            ytt_c = extract_compact_part(ytt_head)
            self_c = extract_compact_part(primary_title) + " " + extract_compact_part(s.get("title_en") or "")
            if len(ytt_c) >= 3 and ytt_c not in self_c:
                yt_sub_valid = not any(
                    primary_ids.get((mid, ytt_c), set()) - {s["id"]} for mid in member_ids
                )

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
        toks = title_core_tokens(primary_title, extras)
        titles_by_performer.setdefault(frozenset(member_ids), set()).update(toks)
        compacts = extract_song_compacts(s, include_yt_title=yt_sub_valid)
        song_index.append(IndexedSong(s, toks, compacts, member_ids))

    trans_by_id = _translations(root)
    # 同一歌手的正式歌名优先，例如星街的《彗星》也是另一首《comet》的中文译名。
    for song, tokens, _, member_ids in song_index:
        translations = trans_by_id.get(song["id"])
        if translations:
            aliases = title_core_tokens(translations[0], translations[1:])
            tokens.update(aliases - titles_by_performer[frozenset(member_ids)])
    return songs_data, songs, songs_by_id, song_index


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
        if "hololive IDOL PROJECT" in ktv_groups:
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
    ktv_body_hira: str,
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
            # 单字假名歌名如「ぽ」只允许同版。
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


class _Candidate(NamedTuple):
    song: dict[str, Any]
    score: int
    bonus: int
    relation: str
    compact_match: bool


def _choose_links(exact: list[_Candidate], others: list[_Candidate]) -> SongLinks | None:
    if not exact:
        if not others:
            return None
        others.sort(key=lambda c: (-c.score, -(c.song.get("views") or 0)))
        best_score = others[0].score
        ids = [c.song["id"] for c in others[:5] if c.score >= best_score - 5]
        return SongLinks([], ids, best_score)

    exact.sort(key=lambda c: (
        -(c.score + c.bonus),
        c.song.get("versionKind") == "live" and not c.compact_match,
        -(c.song.get("views") or 0),
    ))
    best = exact[0]
    prefer_studio = best.compact_match and best.song.get("versionKind") != "live"
    ids = []
    for c in exact:
        if prefer_studio and c.song.get("versionKind") == "live" and not c.compact_match:
            continue
        if c.score >= best.score - 5:
            ids.append(c.song["id"])
            if len(ids) == 2:
                break
    other_ids = [
        c.song["id"] for c in others
        if c.relation == "other" and c.score >= 155 and c.song["id"] not in ids
    ]
    return SongLinks(ids, other_ids, best.score)


def match_video(
    video: dict[str, Any], song_index: list[IndexedSong], overrides: LinkOverrides,
) -> SongLinks | None:
    """人工绑定只要有一项仍有效就优先采用。仅有他版绑定时也禁止自动补同版。"""
    override = overrides.get(str(video.get("bvid") or ""))
    if override:
        valid = {s["id"] for s, _, _, _ in song_index}
        exact_ids = [sid for sid in override.get("exact") or [] if sid in valid]
        other_ids = [sid for sid in override.get("other") or [] if sid in valid]
        if exact_ids or other_ids:
            return SongLinks(exact_ids, other_ids, 999, manual=True)

    members, _, groups = extract_ktv_members(video)
    # 纯晓组织（无任何 Hololive 本部成员或其他组合）不参与 Hololive 主曲库覆盖率绑定。
    if not members and groups == ["晓组织"]:
        return None
    title = str(video.get("title") or "")
    tokens = title_core_tokens(title)
    core = extract_primary_song_part(title)
    hira = kata_to_hira(core)
    exact: list[_Candidate] = []
    others: list[_Candidate] = []
    for song, song_tokens, compacts, singers in song_index:
        score = _score_title_match(tokens, core, hira, song_tokens, compacts)
        if not score:
            continue
        relation, bonus = _singer_relation(members, groups, singers, song)
        # 单字假名、短标题和子串至多 125 分，只有同版能采用。完整长标题至少 145 分。
        if relation != "exact" and score < 135:
            continue
        full = bool(core and (core in compacts or hira in compacts))
        bucket = exact if relation == "exact" else others
        bucket.append(_Candidate(song, score, bonus, relation, full))
    return _choose_links(exact, others)
