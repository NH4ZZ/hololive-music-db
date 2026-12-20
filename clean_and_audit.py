#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hololive 音乐资料库数据清洗、同曲版本打标与待翻译曲目提取脚本
用法：
  1. 试运行（仅输出报告，不修改原数据，也不写出任何辅助导出文件）：
     python clean_and_audit.py --dry-run
  2. 正式清洗（自动备份原文件为 .bak，写入版本分组标签并更新 data/songs.json 与 data/songs.js）：
     python clean_and_audit.py

说明：
- 严格保留全部歌曲版本，绝不删除任何曲目条目（--dedup 仅作向后兼容保留，不再删条）。
- 对同成员同曲多版本自动写入 versionGroup / versionKind / isPrimaryVersion，供前端折叠与切换。
仅使用 Python 标准库，无需安装任何第三方依赖。
"""

import argparse
import csv
import json
import re
import shutil
from collections import Counter
from pathlib import Path


# ===== 1. 组合 / 团体成员名单配置 =====
UNIT_ROSTERS = {
    "regloss": [
        "Otonose Kanade",
        "Ichijou Ririka",
        "Juufuutei Raden",
        "Todoroki Hajime",
        "Hiodoshi Ao",
    ],
    "flow_glow": [
        "Isaki Riona",
        "Koganei Niko",
        "Mizumiya Su",
        "Rindo Chihaya",
        "Kikirara Vivi",
    ],
    "advent": [
        "Shiori Novella",
        "Koseki Bijou",
        "Nerissa Ravencroft",
        "FUWAMOCO",
    ],
    "justice": [
        "Elizabeth Rose Bloodflame",
        "Gigi Murin",
        "Cecilia Immergreen",
        "Raora Panthera",
    ],
    "myth": [
        "Mori Calliope",
        "Takanashi Kiara",
        "Ninomae Ina'nis",
        "Gawr Gura",
        "Watson Amelia",
    ],
    "promise": [
        "IRyS",
        "Ouro Kronii",
        "Hakos Baelz",
        "Ceres Fauna",
        "Nanashi Mumei",
    ],
    "council": [
        "Ouro Kronii",
        "Hakos Baelz",
        "Tsukumo Sana",
        "Ceres Fauna",
        "Nanashi Mumei",
    ],
    "holox": [
        "La+ Darknesss",
        "Takane Lui",
        "Hakui Koyori",
        "Sakamata Chloe",
        "Kazama Iroha",
    ],
    "micomet": [
        "Sakura Miko",
        "Hoshimachi Suisei",
    ],
    "ayafubumi": [
        "Nakiri Ayame",
        "Shirakami Fubuki",
        "Ookami Mio",
    ],
    "gamers": [
        "Shirakami Fubuki",
        "Ookami Mio",
        "Nekomata Okayu",
        "Inugami Korone",
    ],
    "gen0": [
        "Tokino Sora",
        "Roboco",
        "Sakura Miko",
        "Hoshimachi Suisei",
        "AZKi",
    ],
    "gen1": [
        "Yozora Mel",
        "Shirakami Fubuki",
        "Natsuiro Matsuri",
        "Aki Rosenthal",
        "Akai Haato",
    ],
    "gen3": [
        "Usada Pekora",
        "Shiranui Flare",
        "Shirogane Noel",
        "Houshou Marine",
        "Uruha Rushia",
    ],
    "gen4": [
        "Amane Kanata",
        "Kiryu Coco",
        "Tsunomaki Watame",
        "Tokoyami Towa",
        "Himemori Luna",
    ],
    "nepolabo": [
        "Yukihana Lamy",
        "Momosuzu Nene",
        "Shishiro Botan",
        "Omaru Polka",
    ],
    "startend": [
        "Hoshimachi Suisei",
        "Minato Aqua",
        "Tokoyami Towa",
    ],
}

# 明确排除团体扩充的关键词（如单人 Live 切片、自我翻唱）
SOLO_OVERRIDE_KEYWORDS = [
    "ソロパート",
    "solo",
    "self-cover",
    "全部わため",
    "推しカメラ",
]

# 已知特殊修正表（按 videoId 精准兜底）
MANUAL_SONG_FIXES = {
    "I1cdQp5uz5s": {
        "type": "cover",
        "isCollab": True,
        "members": UNIT_ROSTERS["myth"],
    },
    "akfBMR6p0vA": {
        "isCollab": False,
        "members": ["Sakamata Chloe"],
    },
    "CfUIwzDo4HE": {
        "isCollab": False,
        "members": ["Hoshimachi Suisei"],
    },
    "ZwX8qpi54vI": {
        "isCollab": False,
        "members": ["Nekomata Okayu"],
    },
    "uQQunuGbvtU": {
        "isCollab": False,
        "members": ["Kazama Iroha"],
    },
    "twUFbqyul_M": {
        "isCollab": False,
        "members": ["Gawr Gura"],
    },
    "LfI8sxSFtuE": {
        "isCollab": False,
        "members": ["Pavolia Reine"],
    },
    "RsJY8bli86s": {
        "isCollab": False,
        "members": ["Mori Calliope"],
    },
    "N9cflnJYZ9c": {
        "isCollab": False,
        "members": ["Mori Calliope"],
    },
    "XEHbF1PsLI4": {
        "isCollab": False,
        "members": ["Mori Calliope"],
    },
    "41f02t3Yg40": {
        "isCollab": False,
        "members": ["Mori Calliope"],
    },
    "zpv1HPrSS5U": {
        "isCollab": False,
        "members": ["Houshou Marine"],
    },
    "q4O-JlmrdQA": {
        "isCollab": False,
        "members": ["Tsunomaki Watame"],
    },
}


def clean_debut(raw: str) -> str:
    if not raw:
        return ""
    m = re.search(r"\d{4}-\d{2}-\d{2}", str(raw))
    return m.group(0) if m else str(raw).strip()


def clean_wiki_markup(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", text)
    cleaned = re.sub(r"\[\[([^\]]+)\]\]", r"\1", cleaned)
    return cleaned.strip()


def normalize_title_for_version_group(title: str) -> str:
    """提取曲名核心字符，用于识别同成员/同组合的同曲不同版本（MV / Topic / Live / Short）。"""
    t = (title or "").lower()
    t = re.sub(r"【[^】]*】", " ", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(
        r"[（(][^）)]*(?:official|mv|cover|original|ver\.?|short|topic|live|3d|4k|rehearsal|acoustic|piano|remix|performance|1chorus|full|anime|music\s*video)[^）)]*[）)]",
        " ",
        t,
    )
    # 去掉斜杠后的成员/官方标注段（保留主歌名段）
    parts = [p.strip() for p in re.split(r"\s*[/／|｜]\s*", t) if p.strip()]
    if len(parts) >= 2:
        t = parts[0]
    t = re.sub(r"[\s\-_/／・♡♥☆!！?？「」『』\"'.,:~～|]+", "", t)
    return t


def detect_version_kind(song: dict) -> str:
    """判定曲目版本类型：'topic' | 'live' | 'short' | 'mv'。"""
    ch_l = (song.get("channel") or "").strip().lower()
    title = f"{song.get('title') or ''} {song.get('title_en') or ''}".strip()
    tl = title.lower()
    dur = int(song.get("duration") or 0)

    # 1. Topic / 发行纯音频频道
    if "- topic" in ch_l or ch_l.endswith(" topic") or "provided to youtube" in tl:
        return "topic"

    # 2. Short / 1Chorus / 短版
    if (
        "#shorts" in tl
        or "#short" in tl
        or "short ver" in tl
        or "1chorus" in tl
        or "1 chorus" in tl
        or "ショート" in title
        or (0 < dur <= 65)
    ):
        return "short"

    # 3. Live / 现场 / 排练 / 3D 演出
    if re.search(
        r"\b3d\s*live\b|\blive\s*ver\.?\b|\blive\s*clip\b|\blive\s*at\b|\bband\s*live\b|"
        r"\bconcert\b|\brehearsal\b|ライブ映像|ソロライブ|生誕祭|誕生祭|リハ映像|固定カメラ|定点カメラ|"
        r"\bfes\.?\b|performance\s*video|the\s*first\s*take|3d\s*showcase",
        tl,
    ):
        return "live"

    return "mv"


def detect_unit_roster(song: dict) -> list | None:
    title = f"{song.get('title', '')} {song.get('title_en', '')}".strip()
    title_l = title.lower()
    channel_l = (song.get("channel") or "").lower()

    if any(kw in title_l for kw in SOLO_OVERRIDE_KEYWORDS):
        return None

    if (
        "covered by regloss" in title_l
        or re.search(r"^regloss\s*['\-]", title_l)
        or (channel_l == "hololive regloss" and "＆" not in title and "&" not in title and "/" not in title and "ソロ" not in title)
    ):
        return UNIT_ROSTERS["regloss"]

    if re.search(r"^flow glow\s*/", title_l) or "flow glow(cover)" in title_l or "flow glow (cover)" in title_l:
        return UNIT_ROSTERS["flow_glow"]

    if "hololive english -advent-" in title_l:
        return UNIT_ROSTERS["advent"]

    if "hololive english -justice-" in title_l or "hololive -justice-" in title_l:
        return UNIT_ROSTERS["justice"]

    if "hololive english -myth-" in title_l:
        return UNIT_ROSTERS["myth"]

    if "hololive english -promise-" in title_l:
        return UNIT_ROSTERS["promise"]

    if "micomet" in title_l:
        return UNIT_ROSTERS["micomet"]

    if "あやふぶみ" in title or "ayafubumi" in title_l:
        return UNIT_ROSTERS["ayafubumi"]

    if "秘密結社holox" in title_l or "/ holox" in title_l:
        return UNIT_ROSTERS["holox"]

    if "ホロライブ1期生" in title:
        return UNIT_ROSTERS["gen1"]

    return None


def load_existing_translations(trans_js_path: Path) -> tuple[set[str], list[str]]:
    """从 assets/song_translations.js 解析已有的 byId 和 byBaseTitle 键"""
    if not trans_js_path.exists():
        return set(), []
    content = trans_js_path.read_text(encoding="utf-8")

    by_id_keys = set()
    by_base_keys = []

    by_id_match = re.search(r"byId\s*:\s*\{(.*?)\n\s*\}\s*,", content, re.S)
    if by_id_match:
        by_id_keys = set(re.findall(r'"([A-Za-z0-9_\-]{11})"\s*:', by_id_match.group(1)))

    by_base_match = re.search(r"byBaseTitle\s*:\s*\{(.*?)\n\s*\}\s*\n\};", content, re.S)
    if by_base_match:
        by_base_keys = re.findall(r'"([^"]+)"\s*:\s*\{', by_base_match.group(1))

    return by_id_keys, by_base_keys


def detect_suspicious_fallback_ids(songs: list[dict], cache: dict) -> list[str]:
    """
    通用判断抓取降级产生的近似日期与整十万播放量（不再硬编码特定日期）：
    1. cache 中显式带有 fromBrowse=True；
    2. 某 MM-DD 聚集超过 25 条且该条播放量为 >= 100万 的整十万；
    3. publishDate 不符合 YYYY-MM-DD 格式。
    """
    mmdd_counts = Counter((s.get("publishDate") or "")[5:10] for s in songs if len(s.get("publishDate") or "") >= 10)
    out = []
    for s in songs:
        sid = s.get("id", "")
        c_entry = cache.get(sid) or {}
        if c_entry.get("fromBrowse"):
            out.append(sid)
            continue
        pub = str(s.get("publishDate") or "")
        views = int(s.get("views") or 0)
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pub):
            out.append(sid)
            continue
        mmdd = pub[5:10]
        if mmdd_counts.get(mmdd, 0) > 25 and views >= 1_000_000 and (views % 100_000 == 0):
            out.append(sid)
    return out


def assign_version_tags(songs: list[dict]) -> dict[str, int]:
    """
    为全部歌曲打标 versionKind / versionGroup / isPrimaryVersion，绝不删除任何条目。
    组内主版本规则：非 Topic 优先 > 播放量降序取主版本。
    """
    groups: dict[tuple, list[dict]] = {}
    for s in songs:
        s["versionKind"] = detect_version_kind(s)
        s["versionGroup"] = ""
        s["isPrimaryVersion"] = True

        norm = normalize_title_for_version_group(s.get("title", ""))
        m_key = tuple(sorted(s.get("members") or []))
        if len(norm) >= 3 and m_key:
            groups.setdefault((m_key, norm), []).append(s)

    multi_group_count = 0
    secondary_count = 0
    kind_counts = Counter(s["versionKind"] for s in songs)

    for (m_key, norm), grp in groups.items():
        if len(grp) < 2:
            continue
        multi_group_count += 1
        # 主版本排序：非 Topic 优先 (0 vs 1)，再按播放量降序（同播放量优先 mv > live > short > topic）
        kind_rank = {"mv": 0, "live": 1, "short": 2, "topic": 3}
        grp.sort(
            key=lambda x: (
                1 if x["versionKind"] == "topic" else 0,
                -int(x.get("views") or 0),
                kind_rank.get(x["versionKind"], 9),
                x.get("id", ""),
            )
        )
        group_id = f"vg:{grp[0]['id']}"
        for idx, item in enumerate(grp):
            item["versionGroup"] = group_id
            item["isPrimaryVersion"] = idx == 0
            if idx > 0:
                secondary_count += 1

    return {
        "multi_groups": multi_group_count,
        "secondary_versions": secondary_count,
        "mv": kind_counts.get("mv", 0),
        "topic": kind_counts.get("topic", 0),
        "live": kind_counts.get("live", 0),
        "short": kind_counts.get("short", 0),
    }


def main():
    parser = argparse.ArgumentParser(description="Hololive 音乐资料库数据清洗、版本打标与审计脚本（保留全部版本）")
    parser.add_argument("--root", default=".", help="项目根目录路径（默认当前目录）")
    parser.add_argument("--dry-run", action="store_true", help="试运行：仅输出审计报告，不修改数据文件也不写出辅助导出文件")
    parser.add_argument("--dedup", action="store_true", help="向后兼容保留参数：删条去重已废除，现统一改为版本打标（保留全部版本）")
    parser.add_argument("--top-untranslated", type=int, default=300, help="导出前 N 首高播放未翻译曲目（默认 300）")
    args = parser.parse_args()

    if args.dedup:
        print("[提示] --dedup 删条去重已废除：现保留全部歌曲版本，统一通过 versionGroup/versionKind/isPrimaryVersion 在前端区分。")

    root = Path(args.root).resolve()
    songs_json_path = root / "data" / "songs.json"
    songs_js_path = root / "data" / "songs.js"
    cache_json_path = root / "data" / "yt_cache.json"
    trans_js_path = root / "assets" / "song_translations.js"

    if not songs_json_path.exists():
        raise FileNotFoundError(f"未找到 {songs_json_path}，请在项目根目录运行本脚本，或使用 --root 指定路径。")

    data = json.loads(songs_json_path.read_text(encoding="utf-8"))
    cache = {}
    if cache_json_path.exists():
        try:
            cache = json.loads(cache_json_path.read_text(encoding="utf-8"))
        except Exception:
            cache = {}

    members = data.get("members", [])
    songs = data.get("songs", [])
    valid_member_ids = {m["id"] for m in members}

    report = {
        "debut_fixed": [],
        "unit_fixed": [],
        "manual_fixed": [],
        "invalid_members_pruned": 0,
        "wiki_markup_cleaned": 0,
        "duration_zero_ids": [],
        "suspicious_date_ids": [],
        "empty_member_ids": [],
    }

    # 1. 清洗成员 debut 字段
    for m in members:
        old_debut = m.get("debut", "")
        new_debut = clean_debut(old_debut)
        if old_debut != new_debut:
            m["debut"] = new_debut
            report["debut_fixed"].append((m["id"], old_debut, new_debut))

    # 2. 清洗歌曲归属、类型与 Wiki 语法（严禁删条）
    for s in songs:
        sid = s.get("id", "")

        # 2a. Wiki 语法清洗
        old_yt = s.get("ytTitle", "")
        new_yt = clean_wiki_markup(old_yt)
        if old_yt != new_yt:
            s["ytTitle"] = new_yt
            report["wiki_markup_cleaned"] += 1

        # 2b. 过滤不在 valid_member_ids 的残留成员 ID
        orig_members = s.get("members") or []
        cleaned_members = [mid for mid in orig_members if mid in valid_member_ids]
        if len(cleaned_members) != len(orig_members):
            report["invalid_members_pruned"] += len(orig_members) - len(cleaned_members)
            s["members"] = cleaned_members

        # 2c. 手动精准修复优先
        if sid in MANUAL_SONG_FIXES:
            fix = MANUAL_SONG_FIXES[sid]
            for k, v in fix.items():
                if k == "members":
                    s[k] = [mid for mid in v if mid in valid_member_ids]
                else:
                    s[k] = list(v) if isinstance(v, list) else v
            report["manual_fixed"].append((sid, s.get("title", "")))
        else:
            # 2d. 自动识别被误判为单人曲的团体曲或空成员团体曲
            roster = detect_unit_roster(s)
            if roster:
                cur_members = s.get("members") or []
                if len(cur_members) <= 1 or not s.get("isCollab"):
                    s["members"] = [mid for mid in roster if mid in valid_member_ids]
                    s["isCollab"] = True
                    report["unit_fixed"].append((sid, s.get("title", ""), len(cur_members), len(s["members"])))

        # 2e. 规范化 isCollab / soloMember / collabNote 一致性
        cur_members = [mid for mid in (s.get("members") or []) if mid in valid_member_ids]
        s["members"] = cur_members
        if len(cur_members) > 1:
            s["isCollab"] = True
        if s.get("isCollab"):
            s["soloMember"] = None
            s["collabNote"] = "合作原创" if s.get("type") == "original" else "合作翻唱"
        else:
            sm = cur_members[0] if len(cur_members) == 1 else s.get("soloMember")
            s["soloMember"] = sm if sm in valid_member_ids else None
            if not s["soloMember"]:
                s["isCollab"] = True
                s["collabNote"] = "合作原创" if s.get("type") == "original" else "合作翻唱"
            else:
                s["collabNote"] = ""

    # 3. 按播放量降序重排歌曲，并为全部歌曲写入同曲版本分组标签（不删任何版本）
    songs.sort(key=lambda x: -(int(x.get("views") or 0)))
    ver_stats = assign_version_tags(songs)
    data["songs"] = songs

    # 4. 收集需要重抓的异常条目
    for s in songs:
        if (s.get("duration") or 0) <= 0:
            report["duration_zero_ids"].append(s["id"])
        if not (s.get("members") or []):
            report["empty_member_ids"].append((s["id"], s.get("title", "")))
    report["suspicious_date_ids"] = detect_suspicious_fallback_ids(songs, cache)

    # 5. 重新计算每位成员与全局统计数据
    member_stats = {
        m["id"]: {
            "soloCount": 0,
            "soloOriginalCount": 0,
            "soloCoverCount": 0,
            "soloViews": 0,
            "collabCount": 0,
        }
        for m in members
    }

    total_orig = 0
    total_cover = 0
    total_collab = 0
    total_solo = 0
    total_views = 0

    for s in songs:
        views = int(s.get("views") or 0)
        total_views += views
        is_orig = s.get("type") == "original"
        if is_orig:
            total_orig += 1
        else:
            total_cover += 1

        if s.get("isCollab"):
            total_collab += 1
            for mid in s.get("members") or []:
                if mid in member_stats:
                    member_stats[mid]["collabCount"] += 1
        else:
            total_solo += 1
            sm = s.get("soloMember")
            if sm in member_stats:
                member_stats[sm]["soloCount"] += 1
                member_stats[sm]["soloViews"] += views
                if is_orig:
                    member_stats[sm]["soloOriginalCount"] += 1
                else:
                    member_stats[sm]["soloCoverCount"] += 1

    for m in members:
        m.update(member_stats[m["id"]])

    stats = data.setdefault("stats", {})
    stats["totalSongs"] = len(songs)
    stats["originalSongs"] = total_orig
    stats["coverSongs"] = total_cover
    stats["collabSongs"] = total_collab
    stats["soloSongs"] = total_solo
    stats["totalViews"] = total_views
    stats["memberCount"] = len(members)

    # 6. 计算未翻译曲目与待重抓列表（dry-run 时不写盘）
    refetch_ids = sorted(set(report["duration_zero_ids"]) | set(report["suspicious_date_ids"]))
    by_id_keys, by_base_keys = load_existing_translations(trans_js_path)
    untranslated = []
    for s in songs:
        if s["id"] in by_id_keys:
            continue
        hay = f"{s.get('title', '')} {s.get('title_ja', '')} {s.get('title_en', '')} {s.get('ytTitle', '')} {' '.join(s.get('aliases') or [])}"
        if any(k in hay for k in by_base_keys):
            continue
        untranslated.append(s)

    # 7. 打印审计摘要
    print("=" * 60)
    print(f"模式：{'试运行 (DRY-RUN，不修改任何文件)' if args.dry_run else '正式清洗并写回文件'}")
    print(f"保留全部歌曲总数：{len(songs)} 首（严禁删条）")
    print(
        f"版本分布：mv={ver_stats['mv']} | topic={ver_stats['topic']} | "
        f"live={ver_stats['live']} | short={ver_stats['short']}"
    )
    print(
        f"同曲多版本分组：{ver_stats['multi_groups']} 组"
        f"（组内非主版本共 {ver_stats['secondary_versions']} 首，默认折叠、前端可展开/平铺）"
    )
    print(f"成员 debut 脏数据修复：{len(report['debut_fixed'])} 项")
    print(f"残留无效成员 ID 清理：{report['invalid_members_pruned']} 处")
    print(f"团体曲误判修复：{len(report['unit_fixed'])} 首")
    print(f"手动规则修复：{len(report['manual_fixed'])} 首")
    print(f"Wiki 语法清洗：{report['wiki_markup_cleaned']} 处")
    print(f"待补抓时长(duration=0)：{len(report['duration_zero_ids'])} 首")
    print(f"待补抓近似播放量/日期：{len(report['suspicious_date_ids'])} 首")
    print(f"仍为空成员列表的歌曲：{len(report['empty_member_ids'])} 首")
    print(f"未匹配中文译名曲目：共 {len(untranslated)} 首")
    print("=" * 60)

    if not args.dry_run:
        refetch_path = root / "audit_refetch_ids.txt"
        refetch_path.write_text("\n".join(refetch_ids) + ("\n" if refetch_ids else ""), encoding="utf-8")

        todo_csv_path = root / "todo_translations.csv"
        with todo_csv_path.open("w", encoding="utf-8-sig", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["id", "type", "views", "members", "title", "ytTitle", "zh_translation", "aliases"])
            for s in untranslated[: args.top_untranslated]:
                writer.writerow([
                    s["id"],
                    s.get("type", ""),
                    s.get("views", 0),
                    ", ".join(s.get("members") or []),
                    s.get("title", ""),
                    s.get("ytTitle", ""),
                    "",
                    "",
                ])

        shutil.copy2(songs_json_path, root / "data" / "songs.json.bak")
        if songs_js_path.exists():
            shutil.copy2(songs_js_path, root / "data" / "songs.js.bak")

        compact_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        safe_js = compact_json.replace("</", "<\\/")
        tmp_json = songs_json_path.with_suffix(".json.tmp")
        tmp_js = songs_js_path.with_suffix(".js.tmp")
        tmp_json.write_text(compact_json, encoding="utf-8")
        tmp_json.replace(songs_json_path)
        tmp_js.write_text(f"window.__HOLO_MUSIC_DATA__={safe_js};\n", encoding="utf-8")
        tmp_js.replace(songs_js_path)
        print(
            f"已成功更新 data/songs.json 与 data/songs.js（原文件已备份为 .bak），"
            f"并导出 {refetch_path.name} ({len(refetch_ids)} 个) 与 {todo_csv_path.name}。"
        )


if __name__ == "__main__":
    main()
