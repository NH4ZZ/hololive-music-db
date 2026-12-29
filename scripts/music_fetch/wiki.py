"""解析 hololive.wiki 的成员、原创曲列表和个人页，按视频 ID 合并署名。"""
from __future__ import annotations

import re
from typing import Any

from . import wiki_markup as markup, wiki_songs as songs
from .members import ZH_NAME_MAP


_EXCLUDED_GEN_KEYS = ("holostars", "uproar", "tempus", "armis", "china", "hololive cn")


def classify_branch_and_gen(gen_text: str) -> tuple[str, str] | None:
    """
    根据 Generation 字段归类分部与期数。
    仅保留 Hololive 全部女生组（JP / DEV_IS / ID / EN，含已毕业），排除 Holostars 与 Hololive CN。
    """
    g = markup.clean_wiki_text(gen_text)
    gl = g.lower()
    if not g:
        return None
    if any(key in gl for key in _EXCLUDED_GEN_KEYS):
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
    english = ("english", "hololive en", "project: hope", "myth", "council", "promise", "advent", "justice")
    if any(key in gl for key in english):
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
    if ("asobi" in gl and "mawari" in gl) or "asobitai" in gl or "アソビ★まわり隊" in g or "アソビまわり隊" in g:
        return ("JP", "ASOBI★MAWARI-TAI!")
    if "hololive" in gl or "generation" in gl or "inona" in gl:
        m = re.search(r"(0th|1st|2nd|3rd|4th|5th|6th|gen\s*0|generation\s*0)", gl)
        if m:
            number = "0" if "0" in m[1] else m[1][0]
            suffix = " (holoX)" if number == "6" else ""
            return ("JP", f"JP {number}期生{suffix}")
        if "holox" in gl:
            return ("JP", "JP 6期生 (holoX)")
        return ("JP", g)
    return None


def parse_members(members_wikitext: str) -> dict[str, dict[str, Any]]:
    """从 hololive.wiki 的 Members 页面解析全部 Hololive 女生组成员（含已毕业）。"""
    members: dict[str, dict[str, Any]] = {}

    body = members_wikitext.partition("== Hololive Related ==")[0]
    active, _, former = body.partition("=== Former Members ===")
    # 毕业表多两列毕业日期和活动时长，期数从第 4 列移到第 6 列。
    for status, sec, gen_column in (("active", active, 3), ("graduated", former, 5)):
        for row in markup.table_rows(sec):
            raw_cells = markup.table_cells(row)
            if len(raw_cells) <= gen_column:
                continue
            bg = classify_branch_and_gen(raw_cells[gen_column])
            if not bg:
                gen_clean = markup.clean_wiki_text(raw_cells[gen_column])
                gen_low = gen_clean.lower()
                if gen_clean and not any(key in gen_low for key in _EXCLUDED_GEN_KEYS):
                    who = markup.clean_wiki_text(raw_cells[1])
                    print(f"      [WARN] Wiki Members 表发现未识别的分部/组合，已跳过：{who} ({gen_clean})", flush=True)
                continue
            branch, gen_label = bg

            emoji_cell = raw_cells[0]
            if "|" in emoji_cell and "style=" in emoji_cell:
                emoji_cell = emoji_cell.split("|", 1)[1]
            emoji = markup.clean_wiki_text(emoji_cell).strip()

            name_cell = raw_cells[1]
            link_m = re.search(r"\[\[([^|\]]+)(?:\|([^\]]+))?\]\]", name_cell)
            if not link_m:
                continue
            wiki_title = link_m.group(1).strip()
            display_name = (link_m.group(2) or wiki_title).strip()

            effective_status = status
            if status == "active" and len(raw_cells) > 4:
                if re.search(r"\baffiliate\b|graduat|alumna|retired|terminated", raw_cells[4], flags=re.I):
                    effective_status = "graduated"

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
                "debut": markup.clean_wiki_text(raw_cells[2]),
                "wikiTitle": canonical,
            }

    return members


def parse_original_songs_list(
    wikitext: str,
    members: dict[str, dict[str, Any]],
    lookup: dict[str, str],
) -> list[dict[str, Any]]:
    """按二级标题分配全社原创曲表，独唱区单独跟踪跨行署名。"""
    records: list[dict[str, Any]] = []
    if not wikitext:
        return records

    sections = re.split(r"\n(==[^=][^=\n]*==)\n", "\n" + wikitext)
    for heading, body in zip(sections[1::2], sections[2::2]):
        heading = heading.strip("= ").strip()
        lower = heading.lower()
        if "solo" in lower and "collab" not in lower and "group" not in lower:
            records.extend(songs.solo_records(body, members, lookup))
        elif not any(key in lower for key in ("trivia", "reference", "note")):
            records.extend(songs.group_records(body, heading, lookup))
    return records


def parse_member_page(
    member_id: str,
    wikitext: str,
    lookup: dict[str, str],
) -> list[dict[str, Any]]:
    """个人页依次收录翻唱、专辑 MV 和嵌入的原创曲。没有翻唱标题时从整页找翻唱模板。"""
    if not wikitext:
        return []
    sections = markup.member_sections(wikitext)
    covers = [body for title, body in sections if "cover song" in title or "covers" in title]
    records: list[dict[str, Any]] = []
    for body in covers or [wikitext]:
        records.extend(songs.cover_records(body, member_id, lookup))
    for title, body in sections:
        if "discography" in title:
            records.extend(songs.album_records(body, member_id, lookup))
    for title, body in sections:
        if "original song" in title:
            records.extend(songs.embedded_records(body, member_id, lookup))
    return records


def merge_song_records(
    raw_records: list[dict[str, Any]],
    members: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """
    按 11 位 YouTube videoId 合并去重：
    - 同一个视频出现在 >=2 位成员页上，自动判定为合作作品 isCollab=True 并汇总成员列表。
    - 任一权威来源标为 isCollab=True，则最终保留 isCollab=True。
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
