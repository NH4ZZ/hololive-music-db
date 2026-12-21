"""从视频简介和曲库标题提取别名，回填时排除同一成员的其他作品。"""

from __future__ import annotations

import html
import re
from collections.abc import Iterable, Iterator
from itertools import islice
from typing import Any

from .members import MEMBER_ALIASES, ZH_NAME_MAP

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
    r"キービジュアル|ボイス(?:です|作品|より|販売)|"
    r"映画『|アニメ『|テレビアニメ|cmソング|タイアップ|配信リンク|配信開始|リリース|発売|購入はこちら",
    flags=re.I,
)
_DESC_EXPLICIT_LABEL_RE = re.compile(
    r"^\s*(?:[♪♫♬★☆♦❖◆●•・\s]*)(?:title|song\s*title|song|track|曲名|楽曲名?|タイトル|original\s*song|(?P<source>original|原曲|本家様?))"
    r"\s*[:：]\s*(?P<title>.+?)\s*$",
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
_DESC_CREDITS_RE = re.compile(
    # ft 和 feat 是署名标记时才截断，保留 Left、Shift 和 Afterglow。
    r"(?<![a-z0-9])(?:feat|ft)(?![a-z0-9])|covered\s+by|official\s+music\s+video|music\s+video|\bmv\b",
    re.I,
)
_ALIAS_EDGE = r"[\s\-–—―~～♪♫♬★☆♡♥✨•・◆◇■□●○▶▷▼▽⇩⬇➡→＜＞<>【】\[\]「」『』\"'“”‘’/／:：\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]"
_PAIR_SEPARATOR = re.compile(r"\s+[/／|｜]\s+")
_MEMBER_KEY_SEPARATORS = re.compile(r"[\s・･·\-_./／]+")
_DESC_MEMBER_NAME_KEYS = {
    _MEMBER_KEY_SEPARATORS.sub("", name).lower()
    for name in (*ZH_NAME_MAP, *ZH_NAME_MAP.values(), *MEMBER_ALIASES)
    if name
}


def _clean_alias_candidate(raw: str) -> str:
    text = html.unescape(str(raw or "")).replace("\u200b", "").replace("\u200c", "").replace("\ufeff", "")
    text = re.sub(rf"^{_ALIAS_EDGE}+|{_ALIAS_EDGE}+$", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _has_cjk(text: str) -> bool:
    return any(("\u3040" <= ch <= "\u30ff") or ("\u4e00" <= ch <= "\u9fff") for ch in text)


def _has_latin(text: str) -> bool:
    return any(("a" <= ch <= "z") or ("A" <= ch <= "Z") for ch in text)


def _compact_cmp(text: str) -> str:
    return re.sub(r"[\s\-–—―_./／|｜・･·!！?？,，。.、:：;；'\"“”‘’()（）\[\]【】「」『』~～♡♥☆★♪♫♬＆&×*#＋+]+", "", text or "").lower()


def _is_valid_alias_candidate(cand: str) -> bool:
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
    return _MEMBER_KEY_SEPARATORS.sub("", cand).lower() not in _DESC_MEMBER_NAME_KEYS


def _validated_aliases(candidates: Iterable[str], titles: tuple[str, ...]) -> Iterator[str]:
    """简介和缓存共用去重与校验，限制条数只在读取新简介时生效。"""
    seen = {_clean_alias_candidate(title).lower() for title in titles}
    for raw in candidates:
        candidate = _clean_alias_candidate(raw)
        key = candidate.lower()
        if key not in seen and _is_valid_alias_candidate(candidate):
            seen.add(key)
            yield candidate


def _quoted_titles(text: str) -> Iterator[str]:
    for groups in _DESC_QUOTED_RE.findall(text):
        title = "".join(groups).strip()
        if title:
            yield title


def _is_author(text: str) -> bool:
    return text.endswith(("様", "さん")) or _compact_cmp(text) in _DESC_MEMBER_NAME_KEYS


def _pair_candidates(text: str, bases: tuple[str, ...], *, explicit: bool) -> Iterator[str]:
    """先看括号，再按斜杠或竖线拆分。没有明确标签的单个标题不采纳。"""
    text = _clean_alias_candidate(text)
    if not text or "..." in text or "…" in text:
        return

    pair = re.fullmatch(r"(.+?)\s*[(（]([^()（）]{2,50})[)）]", text)
    if pair:
        # 成员介绍等附带脚注的行不构成双语歌名。
        if not explicit and pair[2].lstrip().startswith("※"):
            return
        left, right = map(_clean_alias_candidate, pair.groups())
        if left:
            yield left
        if right and not re.search(r"official|mv|cover|original|ver\.?|remix|live|short|full|prod\.?|feat\.?|release|\d{4}", right, re.I):
            if _has_cjk(left) != _has_cjk(right) or any(_compact_cmp(left) in base for base in bases):
                yield right
        return

    parts = [p for p in map(_clean_alias_candidate, _PAIR_SEPARATOR.split(text)) if p]
    if len(parts) != 2:
        if explicit:
            yield text
        return

    left, right = parts
    left_author, right_author = _is_author(left), _is_author(right)
    if left_author != right_author:
        yield from _pair_candidates(right if left_author else left, bases, explicit=True)
        return

    bilingual = (_has_cjk(left) and not _has_cjk(right) and _has_latin(right)) or (
        _has_cjk(right) and not _has_cjk(left) and _has_latin(left)
    )
    matches_title = any(len(key) >= 2 and key in base for key in map(_compact_cmp, parts) for base in bases)
    if bilingual and (explicit or matches_title):
        for part in parts:
            yield from _pair_candidates(part, bases, explicit=True)
    elif explicit:
        # 同文种的“曲名 / 原唱”只保留左侧。
        yield from _pair_candidates(left, bases, explicit=True)


def _description_candidates(description: str, titles: tuple[str, ...]) -> Iterator[str]:
    bases = tuple(filter(None, (_compact_cmp(_clean_alias_candidate(title)) for title in titles)))
    has_cjk = any(_has_cjk(t) for t in titles if t)
    has_latin = any(_has_latin(t) for t in titles if t)

    # 前八行的序号要保留，社媒和嵌入卡片也占用行数。
    lines = (
        line for line in description[:700].split("\n")
        if line.strip() and not re.fullmatch(r"[\-=~_*・•\s]{3,}", line.strip())
    )
    for idx, raw in enumerate(islice(lines, 8)):
        if "\xa0" in raw and ("•" in raw or "/" in raw):
            continue
        line = raw.strip()
        if line.startswith(("•", "・twitter", "twitter", "x.com", "https://", "http://")):
            continue
        line = re.sub(r"https?://\S+", " ", line).strip()

        label = _DESC_EXPLICIT_LABEL_RE.match(line)
        if label:
            value = label["title"].strip()
            if not re.search(r"https?://|@|\.{3}|…", value):
                # “原曲：歌手『曲名』”优先取引号中的歌名。
                quoted = list(_quoted_titles(value))
                if label["source"] and not quoted and not value.startswith(("「", "『", "“", '"')):
                    # 无引号的“原曲：曲名 / 原唱”允许站外歌手，不能仅凭文种差异推断译名。
                    parts = re.split(r"\s+[/／]\s+", value)
                    if len(parts) == 2:
                        left, right = parts
                        value = right if _is_author(_clean_alias_candidate(left)) else left
                for title in quoted or [value]:
                    yield from _pair_candidates(title, bases, explicit=True)
            continue
        if idx >= 4 or _DESC_SKIP_LINE_RE.search(line):
            continue

        for inner in _quoted_titles(line):
            key = _compact_cmp(inner)
            if not key or "..." in inner or "…" in inner:
                continue
            if re.search(r"[(（][^()（）]{2,40}[)）]|\s+[/／]\s+", inner):
                yield from _pair_candidates(inner, bases, explicit=True)
            elif any(key in base for base in bases) or (
                has_latin and not has_cjk and _has_cjk(inner)
            ) or (
                has_cjk and not has_latin and _has_latin(inner) and not _has_cjk(inner)
            ):
                yield inner

        if idx < 3 and len(line) <= 90 and (
            _PAIR_SEPARATOR.search(line) or re.fullmatch(r".{2,40}\s*[(（][^()（）]{2,40}[)）]", line)
        ):
            yield from _pair_candidates(line, bases, explicit=False)


def extract_description_aliases(description: str, title_ja: str = "", title_en: str = "") -> list[str]:
    """从简介开头提取最多五个双语歌名或原曲别名。"""
    if not description:
        return []
    description = str(description).replace("\r\n", "\n").replace("\r", "\n")
    if description.lstrip().lower().startswith("provided to youtube by"):
        return []

    titles = (title_ja, title_en)
    candidates = _description_candidates(description, titles)
    # 简介里的制作人员和版本标记不属于歌名。已缓存的别名无需再截断。
    names = (_DESC_CREDITS_RE.split(text, maxsplit=1)[0].strip() for text in candidates)
    return list(islice(_validated_aliases(names, titles), 5))


def merge_title_aliases(title_ja: str, *sources: list[str] | str) -> list[str]:
    """按来源顺序合并别名，排除主标题和仅有大小写或空格差异的重复项。"""
    seen = {re.sub(r"\s+", " ", title_ja).strip().lower()}
    aliases = []
    for source in sources:
        if not source:
            continue
        items = [source] if isinstance(source, str) else source
        for raw in items:
            candidate = _clean_alias_candidate(raw)
            if candidate and len(candidate) <= 80 and candidate.lower() not in seen:
                aliases.append(candidate)
                seen.add(candidate.lower())
    return aliases


def index_member_titles(
    songs: list[dict[str, Any]], cache: dict[str, dict[str, Any]]
) -> dict[tuple[str, str], set[str]]:
    """同成员、同标题的所有视频 ID，用于排除误指其他歌曲的 Wiki 别名。"""
    index: dict[tuple[str, str], set[str]] = {}
    for song in songs:
        vid = str(song.get("id") or "")
        cached = cache.get(vid) or {}
        title = (cached.get("titleJa") or song.get("title_ja") or song.get("title") or "").strip()
        base = re.sub(r"【[^】]*】|\[[^\]]*\]|\([^)]*\)|（[^）]*）", " ", title)
        compact = _compact_cmp(re.split(r"\s*[/／|｜]\s*", base)[0])
        if len(compact) >= 3:
            for member in song.get("members") or []:
                index.setdefault((member, compact), set()).add(vid)
    return index


def backfill_aliases(
    song: dict[str, Any],
    cached: dict[str, Any],
    title_ja: str,
    title_en: str,
    member_titles: dict[tuple[str, str], set[str]],
) -> tuple[list[str], bool]:
    """返回最终别名及是否有通过校验的简介别名。"""
    aliases = list(_validated_aliases(cached.get("descAliases") or [], (title_ja, title_en)))
    has_description_alias = bool(aliases)

    subtitle = (song.get("ytTitle") or "").strip()
    if subtitle and subtitle.lower() != title_ja.lower():
        key = _compact_cmp(re.split(r"\s*[\(（]", subtitle)[0])
        current = _compact_cmp(title_ja) + " " + _compact_cmp(title_en)
        vid = str(song.get("id") or "")
        conflicts = len(key) >= 3 and key not in current and any(
            other != vid
            for member in song.get("members") or []
            for other in member_titles.get((member, key), ())
        )
        if not conflicts:
            aliases.append(subtitle)
    return merge_title_aliases(title_ja, aliases), has_description_alias
