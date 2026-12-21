"""从全社原创表和个人页的各类区块读取歌曲，保留视频与来源的顺序。"""
from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any

from . import wiki_markup as markup
from .members import extract_mentioned_members

_GROUP_NAMES = (
    "hololive idol project", "hololive all", "all hololive", "hololive 0th", "hololive 1st",
    "hololive 2nd", "hololive 3rd", "hololive 4th", "hololive 5th", "hololive 6th", "holox",
    "hololive gamers", "hololive english", "hololive myth", "hololive council", "hololive promise",
    "hololive advent", "hololive justice", "hololive indonesia", "regloss", "flow glow",
    "blue journey", "holo*27", "umisea", "shiranui kensetsu", "negi☆u", "soraz",
    "micomet", "startend", "babydon", "hololive summer",
)
_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def _records(
    videos: list[str],
    title: str,
    members: list[str],
    *,
    source: str,
    collab: bool,
    kind: str = "original",
    date: str = "",
    note: str = "",
) -> Iterator[dict[str, Any]]:
    if collab and not note:
        note = "合作原创" if kind == "original" else "合作翻唱"
    for vid in videos:
        yield {
            "videoId": vid,
            "title": title,
            "type": kind,
            "isCollab": collab,
            "members": members,
            "collabNote": note,
            "releaseDate": date,
            "source": source,
        }


def _date(text: str) -> str:
    match = _DATE.search(text)
    return match[0] if match else ""


def solo_records(
    body: str, members: dict[str, dict[str, Any]], lookup: dict[str, str]
) -> Iterator[dict[str, Any]]:
    """独唱表中的成员列会跨行。遇到不收录的分部或未知跨行成员时，清除上一行署名。"""
    owner = None
    excluded = False
    for row in markup.table_rows(body):
        if "colspan" in row.lower():
            banner = markup.clean_wiki_text(row).lower()
            if any(key in banner for key in ("holostars", "uproar", "tempus", "armis", "china")):
                excluded = True
                owner = None
            elif any(key in banner for key in ("hololive", "regloss", "flow glow", "dev_is")):
                excluded = False
            continue

        if excluded:
            continue
        cells = markup.table_cells(row)
        if not cells:
            continue
        has_owner = False
        spans_rows = "rowspan" in cells[0].lower()
        if spans_rows or (len(cells) >= 5 and re.search(r"\[\[[^\]]+\]\]", cells[0])):
            credited = extract_mentioned_members(cells[0], lookup, is_credit=True)
            if credited:
                owner = credited[0]
                has_owner = True
            elif spans_rows:
                owner = None
        if not owner or owner not in members:
            continue

        title = cells[1] if has_owner and len(cells) > 1 else cells[0]
        mv = cells[2] if has_owner and len(cells) > 2 else (cells[1] if len(cells) > 1 else "")
        videos = markup.extract_youtube_ids(mv)
        if not videos:
            # 有些链接在标题或后续列。整行回查时跳过纯 YouTube Music 链接。
            if "music.youtube.com" in row and "youtu.be" not in row and "www.youtube.com" not in row:
                continue
            videos = markup.extract_youtube_ids(row)
            if not videos:
                continue

        guests = [name for name in extract_mentioned_members(title, lookup) if name != owner]
        yield from _records(
            videos, markup.clean_wiki_text(title), [owner, *guests],
            source="orig_list_solo", collab=bool(guests), date=_date(mv),
        )


def _group_title(cells: list[str], lookup: dict[str, str]) -> str:
    for cell in cells[:3]:
        text = markup.clean_wiki_text(cell)
        if not text or _DATE.fullmatch(text) or "youtu" in cell.lower():
            continue
        if len(cells) >= 3 and extract_mentioned_members(cell, lookup):
            continue
        return text
    return markup.clean_wiki_text(cells[0]) if cells else ""


def group_records(body: str, heading: str, lookup: dict[str, str]) -> Iterator[dict[str, Any]]:
    for row in markup.table_rows(body):
        if "colspan" in row.lower():
            continue
        videos = markup.extract_youtube_ids(row)
        if not videos:
            continue
        members = extract_mentioned_members(row, lookup)
        lower = row.lower()
        if not members and not any(name in lower for name in _GROUP_NAMES):
            continue
        yield from _records(
            videos, _group_title(markup.table_cells(row), lookup), members,
            source="orig_list_group", collab=True, date=_date(row), note=heading,
        )


def _markers(body: str, pattern: str) -> list[tuple[int, str]]:
    return [(m.start(), m[0].lower()) for m in re.finditer(pattern, body, flags=re.I)]


def _is_collab_at(
    markers: list[tuple[int, str]],
    pos: int,
    group_terms: tuple[str, ...],
    solo_terms: tuple[str, ...] = ("solo",),
) -> bool:
    """取曲目前最近的有效分类，跳过 Other 等没有说明演唱方式的表头。"""
    for start, label in reversed(markers):
        if start >= pos:
            continue
        if any(term in label for term in group_terms):
            return True
        if any(term in label for term in solo_terms):
            return False
    return False


_NEXT_CREDIT = re.compile(r"[,、/;；](?=\s*[a-z一-龠ぁ-んァ-ヶ .]+[:：])", re.I)
_VOCAL_ROLE = re.compile(
    r"\b(?:vocals?|vocalists?|singers?|singing|performers?|sung by|feat(?:uring)?|lead|chorus|rap|voices?)\b"
    r"|^vo\b\.?|^with\b|歌唱|ボーカル|演唱|主唱", re.I,
)
_PRODUCTION = re.compile(
    r"\b(?:mix(?:ed|ing)?|mastering|edit(?:or|ing)?|tuning|guitar|bass|piano|drums?|lyrics?|"
    r"arrangement|composer|producer|production|illustrat(?:ion|or)|art|video|movie|animation|direction|director)\b"
    r"|ミックス|イラスト|編集|作詞|作曲|編曲|混音|绘画|絵師", re.I,
)
_LANGUAGE = re.compile(
    r"(?:jp|ja|en|eng|id|zh|kr|es|japanese|english|indonesian|chinese|korean|spanish|日本語|英語|中文)"
    r"(?:\s+ver(?:sion)?\.?)?", re.I,
)


def _credit_lines(text: str) -> Iterator[str]:
    for line in re.split(r"<br\s*/?>|\n", text, flags=re.I):
        start = 0
        for separator in _NEXT_CREDIT.finditer(line):
            part = line[start:separator.start()].strip()
            # “Vocals / Mix: A” 共用署名，“Vocals: A / Mix: B” 则分开处理。
            if _VOCAL_ROLE.fullmatch(part):
                continue
            yield part
            start = separator.end()
        yield line[start:].strip()


def _singing_parts(text: str) -> Iterator[str]:
    # “A and B on mixing” 只排除 B。括号内的制作署名也不带入演唱名单。
    def omit_credit(match: re.Match[str]) -> str:
        role = match[1].strip()
        if _PRODUCTION.search(role) and not _PRODUCTION.fullmatch(role):
            return ""
        return match[0]

    text = re.sub(r"[（(]([^()（）]+)[）)]", omit_credit, text)
    for part in re.split(r"\s+(?:and|/)\s+|[,、&＆]", text, flags=re.I):
        if not _PRODUCTION.search(part):
            yield part


def _vocal_lines(params: dict[str, str], lookup: dict[str, str]) -> Iterator[str]:
    for key in ("sung by", "vocals", "singers", "performers", "featuring", "with", "credits", "notes"):
        dedicated = key not in ("credits", "notes")
        singing = dedicated
        for line in _credit_lines(params.get(key, "")):
            if not line:
                continue
            label = re.match(r"^([^\[\]:：]+)[:：](?!//)", line)
            if label:
                role = label[1].strip(" \t'*")
                # 分语种续行沿用上一项的职责。Vocals & Mix 是兼任，Vocal Mix 则只负责混音。
                if not _LANGUAGE.fullmatch(role):
                    singing = any(
                        _VOCAL_ROLE.search(part) and not _PRODUCTION.search(part)
                        for part in re.split(r"\s*(?:[&＆/、,]|\band\b)\s*", role, flags=re.I)
                    )
                line = line[label.end():]
            elif _VOCAL_ROLE.match(line):
                singing = not _PRODUCTION.search(line) or bool(re.search(r"\band\b|[,、&＆]", line, re.I))
            elif _PRODUCTION.match(line):
                singing = False
            elif not dedicated:
                # 综合署名只能接续明确的人名、链接或连接词，遇到新的说明即结束。
                continuation = line.lower() in lookup or re.match(r"^(?:and\b|[&＆+・,]|\[\[|@)", line, re.I)
                singing = singing and bool(continuation)
            if singing:
                yield from _singing_parts(line)


def cover_records(body: str, member: str, lookup: dict[str, str]) -> Iterator[dict[str, Any]]:
    markers = _markers(
        body,
        r"'''[^'\n]*(?:solo|collab|group|duet|unit|other|featured)[^'\n]*'''|"
        r"\b(?:solo|collab|collaboration|group)\s*=",
    )
    for pos, _, params in markup.iter_templates(body, ("Cover box",)):
        link = params.get("main link") or params.get("link") or ""
        originals = set(markup.extract_youtube_ids(params.get("original by", "")))
        videos = [v for v in markup.extract_youtube_ids(link) if v not in originals]
        if not videos:
            continue

        sung_by = markup.clean_wiki_text(params.get("sung by", ""))
        vocals = "\n".join(_vocal_lines(params, lookup))
        singers = extract_mentioned_members(vocals, lookup, is_credit=True)
        collab = _is_collab_at(markers, pos, ("collab", "group", "duet", "unit", "featured"))
        collab = collab or bool(re.search(r"[,&×/]| and ", sung_by, flags=re.I))
        title = params.get("title", "")
        if collab:
            singers.extend(extract_mentioned_members(title, lookup))
        members = list(dict.fromkeys([member, *singers]))
        yield from _records(
            videos, markup.clean_wiki_text(title), members,
            source="member_cover_box", collab=collab or len(members) > 1, kind="cover",
            date=markup.clean_wiki_text(params.get("release date", "")),
        )


def album_records(body: str, member: str, lookup: dict[str, str]) -> Iterator[dict[str, Any]]:
    markers = _markers(body, r"'''[^'\n]*(?:single|album|ep|collab|group|unit|featured|other|solo)[^'\n]*'''")
    for pos, _, params in markup.iter_templates(body, ("Music Album Box",)):
        link = params.get("link music video") or params.get("music video") or ""
        videos = markup.extract_youtube_ids(link)
        if not videos:
            continue
        collab = _is_collab_at(
            markers, pos, ("collab", "group", "unit", "featured"), ("solo", "single", "album", "ep")
        )
        title = params.get("title", "")
        credits = title + " " + params.get("track list", "")
        guests = extract_mentioned_members(credits, lookup) if collab else []
        title = markup.clean_wiki_text(title)
        yield from _records(
            videos, title, list(dict.fromkeys([member, *guests])),
            source="member_discography", collab=collab, kind="cover" if "cover" in title.lower() else "original",
            date=markup.clean_wiki_text(params.get("release date", "")),
        )


def embedded_records(body: str, member: str, lookup: dict[str, str]) -> Iterator[dict[str, Any]]:
    markers = _markers(
        body, r"(?:solo|collab|collaboration|group|unit)\s*=|'''[^'\n]*(?:solo|collab|group|unit)[^'\n]*'''"
    )
    for table in re.finditer(r"\{\|.*?\|\}", body, flags=re.S):
        chunk = table[0]
        videos = markup.extract_youtube_ids(chunk)
        if not videos:
            continue
        collab = _is_collab_at(markers, table.start(), ("collab", "group", "unit"))
        title = re.search(r"'''(.*?)'''", chunk, flags=re.S)
        guests = extract_mentioned_members(chunk, lookup) if collab else []
        yield from _records(
            videos, markup.clean_wiki_text(title[1]) if title else "", list(dict.fromkeys([member, *guests])),
            source="member_orig_embed", collab=collab,
        )
