#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Hololive 音乐资料库数据清洗、去重与待翻译曲目提取脚本
用法：
  1. 试运行（仅生成报告，不修改原数据）：
     python clean_and_audit.py --dry-run
  2. 正式清洗（自动备份原文件为 .bak，并更新 data/songs.json 和 data/songs.js）：
     python clean_and_audit.py

仅使用 Python 标准库，无需安装任何第三方依赖。
"""

import argparse
import csv
import json
import re
import shutil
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
}


def clean_debut(raw: str) -> str:
    if not raw:
        return ""
    m = re.search(r"\d{4}-\d{2}-\d{2}", str(raw))
    return m.group(0) if m else str(raw).strip()


def clean_wiki_markup(text: str) -> str:
    if not text:
        return ""
    # 清洗 [[Page|Display]] 或 [[Page]] 语法
    cleaned = re.sub(r"\[\[[^|\]]+\|([^\]]+)\]\]", r"\1", text)
    cleaned = re.sub(r"\[\[([^\]]+)\]\]", r"\1", cleaned)
    return cleaned.strip()


def normalize_title_for_dedup(title: str) -> str:
    """提取曲名核心字符，用于识别同成员的 MV 版与 Topic 音频版重复条目"""
    t = title.lower()
    # 去掉常见括号标签
    t = re.sub(r"【[^】]*】", " ", t)
    t = re.sub(r"\[[^\]]*\]", " ", t)
    t = re.sub(r"\([^)]*(official|mv|cover|original|ver\.?|short|topic)[^)]*\)", " ", t)
    # 去掉标点与空白
    t = re.sub(r"[\s\-_/／・♡☆!！?？「」『』\"'.,:~～|]+", "", t)
    return t


def detect_unit_roster(song: dict) -> list | None:
    title = song.get("title", "")
    title_l = title.lower()
    channel_l = (song.get("channel") or "").lower()

    if any(kw in title_l for kw in SOLO_OVERRIDE_KEYWORDS):
        return None

    # ReGLOSS 团体曲
    if (
        "covered by regloss" in title_l
        or re.search(r"^regloss\s*['\-]", title_l)
        or (channel_l == "hololive regloss" and "＆" not in title and "&" not in title and "/" not in title and "ソロ" not in title)
    ):
        return UNIT_ROSTERS["regloss"]

    # FLOW GLOW 团体曲
    if re.search(r"^flow glow\s*/", title_l) or "flow glow(cover)" in title_l or "flow glow (cover)" in title_l:
        return UNIT_ROSTERS["flow_glow"]

    # EN -Advent-
    if "hololive english -advent-" in title_l:
        return UNIT_ROSTERS["advent"]

    # EN -Justice-
    if "hololive english -justice-" in title_l or "hololive -justice-" in title_l:
        return UNIT_ROSTERS["justice"]

    # EN -Myth-
    if "hololive english -myth-" in title_l:
        return UNIT_ROSTERS["myth"]

    # EN -Promise-
    if "hololive english -promise-" in title_l:
        return UNIT_ROSTERS["promise"]

    # miComet
    if "micomet" in title_l:
        return UNIT_ROSTERS["micomet"]

    # いろはにほへっと あやふぶみ
    if "あやふぶみ" in title or "ayafubumi" in title_l:
        return UNIT_ROSTERS["ayafubumi"]

    # 秘密結社holoX
    if "秘密結社holox" in title_l or "/ holox" in title_l:
        return UNIT_ROSTERS["holox"]

    # ホロライブ1期生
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


def is_suspicious_fallback(song: dict) -> bool:
    """判断是否为抓取降级产生的近似日期与整十万播放量"""
    pub = song.get("publishDate") or ""
    views = int(song.get("views") or 0)
    is_batch_date = pub.endswith("-12-18") or pub.endswith("-12-19") or pub.endswith("-12-20")
    is_round_views = views >= 1_000_000 and (views % 100_000 == 0)
    return is_batch_date and is_round_views


def main():
    parser = argparse.ArgumentParser(description="Hololive 音乐资料库数据清洗与审计脚本")
    parser.add_argument("--root", default=".", help="项目根目录路径（默认当前目录）")
    parser.add_argument("--dry-run", action="store_true", help="试运行：仅输出报告，不修改 data/songs.json 和 data/songs.js")
    parser.add_argument("--dedup", action="store_true", help="启用自动去重（移除同成员同曲名的 Topic 重复音频条目）")
    parser.add_argument("--top-untranslated", type=int, default=300, help="导出前 N 首高播放未翻译曲目（默认 300）")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    songs_json_path = root / "data" / "songs.json"
    songs_js_path = root / "data" / "songs.js"
    trans_js_path = root / "assets" / "song_translations.js"

    if not songs_json_path.exists():
        raise FileNotFoundError(f"未找到 {songs_json_path}，请在项目根目录运行本脚本，或使用 --root 指定路径。")

    data = json.loads(songs_json_path.read_text(encoding="utf-8"))
    members = data.get("members", [])
    songs = data.get("songs", [])
    valid_member_ids = {m["id"] for m in members}

    report = {
        "debut_fixed": [],
        "unit_fixed": [],
        "manual_fixed": [],
        "wiki_markup_cleaned": 0,
        "duplicates_found": [],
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

    # 2. 清洗歌曲归属、类型与 Wiki 语法
    for s in songs:
        sid = s.get("id", "")

        # 2a. Wiki 语法清洗
        old_yt = s.get("ytTitle", "")
        new_yt = clean_wiki_markup(old_yt)
        if old_yt != new_yt:
            s["ytTitle"] = new_yt
            report["wiki_markup_cleaned"] += 1

        # 2b. 手动精准修复优先
        if sid in MANUAL_SONG_FIXES:
            fix = MANUAL_SONG_FIXES[sid]
            for k, v in fix.items():
                s[k] = list(v) if isinstance(v, list) else v
            report["manual_fixed"].append((sid, s.get("title", "")))
        else:
            # 2c. 自动识别被误判为单人曲的团体曲或空成员团体曲
            roster = detect_unit_roster(s)
            if roster:
                cur_members = s.get("members") or []
                if len(cur_members) <= 1 or not s.get("isCollab"):
                    s["members"] = [mid for mid in roster if mid in valid_member_ids]
                    s["isCollab"] = True
                    report["unit_fixed"].append((sid, s.get("title", ""), len(cur_members), len(s["members"])))

        # 2d. 规范化 isCollab / soloMember / collabNote 一致性
        cur_members = s.get("members") or []
        if len(cur_members) > 1:
            s["isCollab"] = True
        if s.get("isCollab"):
            s["soloMember"] = None
            s["collabNote"] = "合作原创" if s.get("type") == "original" else "合作翻唱"
        else:
            s["soloMember"] = cur_members[0] if len(cur_members) == 1 else s.get("soloMember")
            s["collabNote"] = ""

    # 3. 检测（并按需移除）Topic 重复音频条目
    # 分组键：(soloMember 或 排序后的 members, 规范化曲名)
    seen_map = {}
    ids_to_remove = set()
    # 按播放量降序先遍历，优先保留高播放 / 非 Topic 的正式 MV
    songs_sorted_for_dedup = sorted(
        songs,
        key=lambda x: (0 if "- topic" not in (x.get("channel") or "").lower() else 1, -(x.get("views") or 0)),
    )
    for s in songs_sorted_for_dedup:
        norm = normalize_title_for_dedup(s.get("title", ""))
        if len(norm) < 3:
            continue
        m_key = tuple(sorted(s.get("members") or []))
        if not m_key:
            continue
        dedup_key = (m_key, norm)
        if dedup_key in seen_map:
            kept = seen_map[dedup_key]
            # 仅在其中一个是 Topic 频道，或两者标题几乎一致时判定为重复
            is_topic_dup = "- topic" in (s.get("channel") or "").lower() or "- topic" in (kept.get("channel") or "").lower()
            if is_topic_dup or s.get("title", "").strip().lower() == kept.get("title", "").strip().lower():
                report["duplicates_found"].append({
                    "removed_id": s["id"],
                    "removed_title": s.get("title", ""),
                    "removed_channel": s.get("channel", ""),
                    "removed_views": s.get("views", 0),
                    "kept_id": kept["id"],
                    "kept_title": kept.get("title", ""),
                    "kept_views": kept.get("views", 0),
                })
                if args.dedup:
                    ids_to_remove.add(s["id"])
        else:
            seen_map[dedup_key] = s

    if ids_to_remove:
        songs = [s for s in songs if s["id"] not in ids_to_remove]

    # 4. 按播放量降序重排歌曲
    songs.sort(key=lambda x: -(x.get("views") or 0))
    data["songs"] = songs

    # 5. 收集需要重抓的异常条目
    for s in songs:
        if (s.get("duration") or 0) <= 0:
            report["duration_zero_ids"].append(s["id"])
        if is_suspicious_fallback(s):
            report["suspicious_date_ids"].append(s["id"])
        if not (s.get("members") or []):
            report["empty_member_ids"].append((s["id"], s.get("title", "")))

    # 6. 重新计算每位成员与全局统计数据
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

    # 7. 导出待重抓 Video ID 列表（供 yt-dlp 或爬虫补抓 duration 和精准日期）
    refetch_ids = sorted(set(report["duration_zero_ids"]) | set(report["suspicious_date_ids"]))
    refetch_path = root / "audit_refetch_ids.txt"
    refetch_path.write_text("\n".join(refetch_ids) + ("\n" if refetch_ids else ""), encoding="utf-8")

    # 8. 导出未翻译高播放曲目 CSV（UTF-8-SIG，Excel 可直接打开无乱码）
    by_id_keys, by_base_keys = load_existing_translations(trans_js_path)
    untranslated = []
    for s in songs:
        if s["id"] in by_id_keys:
            continue
        hay = f"{s.get('title', '')} {s.get('ytTitle', '')}"
        if any(k in hay for k in by_base_keys):
            continue
        untranslated.append(s)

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

    # 9. 打印审计摘要
    print("=" * 60)
    print(f"模式：{'试运行 (DRY-RUN，未写入修改)' if args.dry_run else '正式清洗并写回文件'}")
    print(f"成员 debut 脏数据修复：{len(report['debut_fixed'])} 项")
    print(f"团体曲误判修复：{len(report['unit_fixed'])} 首")
    print(f"手动规则修复：{len(report['manual_fixed'])} 首")
    print(f"Wiki 语法清洗：{report['wiki_markup_cleaned']} 处")
    print(f"检测到 Topic/重复条目：{len(report['duplicates_found'])} 对（{'已自动移除' if args.dedup else '未移除，可加 --dedup 启用'}）")
    print(f"待补抓时长(duration=0)：{len(report['duration_zero_ids'])} 首")
    print(f"待补抓疑似降级日期：{len(report['suspicious_date_ids'])} 首")
    print(f"仍为空成员列表的歌曲：{len(report['empty_member_ids'])} 首")
    print(f"未匹配中文译名曲目：共 {len(untranslated)} 首（已导出前 {min(len(untranslated), args.top_untranslated)} 首至 todo_translations.csv）")
    print(f"待重抓 Video ID 列表已导出至：{refetch_path.name}（共 {len(refetch_ids)} 个）")
    print("=" * 60)

    if not args.dry_run:
        # 自动备份
        shutil.copy2(songs_json_path, root / "data" / "songs.json.bak")
        if songs_js_path.exists():
            shutil.copy2(songs_js_path, root / "data" / "songs.js.bak")

        compact_json = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
        songs_json_path.write_text(compact_json, encoding="utf-8")
        songs_js_path.write_text(f"window.__HOLO_MUSIC_DATA__={compact_json};", encoding="utf-8")
        print("已成功更新 data/songs.json 与 data/songs.js（原文件已备份为 .bak）。")


if __name__ == "__main__":
    main()
