#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
全量扫描 data/songs.json 中的疑似「非 hololive 曲目误入」条目，并导出 scripts/suspect_non_holo_songs.json。

本脚本默认严格只读 data/songs.json（绝不暴力删库），输出待人工复核的疑似清单：
  1. 频道 / UP 主不在已知 hololive 官方与成员频道白名单（含已知成员 Topic 频道）；
  2. 命中典型外部音源特征（THE FIRST TAKE、VEVO、Official Audio、动漫 OP/ED 频道、外部主流歌手本尊频道等）
     且标题/频道中缺乏明确 hololive 成员全名或 hololive 官方演唱标识；
  3. 播放量异常偏高（>= 10,000,000）且未在已知高播 hololive 曲目核验清单中（或来自非成员频道）。
"""

from __future__ import annotations

import argparse
import datetime
import json
import re
from pathlib import Path
from typing import Any

if __package__:
    from .music_fetch.members import extract_strict_holo_members
else:
    from music_fetch.members import extract_strict_holo_members

ROOT_DIR = Path(__file__).resolve().parent.parent

# 已知 hololive 官方企划 / 组合 / 分部频道名白名单（精确小写或标准化匹配）
KNOWN_HOLO_OFFICIAL_CHANNELS = {
    "hololive ホロライブ - vtuber group",
    "hololive english",
    "hololive indonesia",
    "hololive dev_is",
    "hololive dev_is regloss",
    "hololive dev_is flow glow",
    "hololive music",
    "hololive idol project",
    "hololive idol project - topic",
    "hololive records",
    "hololive official",
    "blue journey",
    "blue journey - topic",
    "midnight grand orchestra",
    "midnight grand orchestra - topic",
    "regloss",
    "regloss - topic",
    "flow glow",
    "flow glow - topic",
    "soraz",
    "soraz - topic",
    "hololive x honeyworks",
    "holo*27",
    "umisea",
    "umisea - topic",
    "shiraken",
    "shiranui construction",
    "hololive fantasy",
    "hololive gamers",
    "hololive production",
    "hololive production official",
    "holoearth",
    "hololive alternative",
    "cover corp.",
}

# 典型外部音源 / 大厂 / 动漫 / 主流歌手特征
EXTERNAL_SOURCE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("THE FIRST TAKE 外部频道", re.compile(r"the\s*first\s*take", re.I)),
    ("VEVO 外部主流音乐频道", re.compile(r"vevo\b", re.I)),
    ("外部 Official Audio / 唱片大厂频道", re.compile(r"official\s*audio|sony\s*music|universal\s*music|warner\s*music|avex|victor\s*entertainment|pony\s*canyon|king\s*records|lantis|aniplex|toho\s*animation|kadokawa|bushiroad|toy'?s\s*factory|bandai\s*namco|square\s*enix|capcom|sega|nexon|hoyoverse|mihoyo", re.I)),
    ("外部知名歌手/P主/乐队本尊频道", re.compile(r"\byoasobi\b|\bado\b|\byonezu\b|\byorushika\b|\bzutomayo\b|\bkenshi\b|\baimyon\b|\bofficial\s*hige|\bking\s*gnu\b|\bvaundy\b|\bmrs\.\s*green|\blisa\b|\baimer\b|\breona\b|\bdeco\*?27\b|\bhoneyworks\b|\bpinocchiop\b|\bピノキオピー\b|\bkanaria\b|\bkira\b|\bmafumafu\b|\bまふまふ\b|\bうらたぬき\b|\bそらる\b|\b米津玄師\b|\b藤井風\b|\b緑黄色社会\b|\bano\b|\bcreepy\s*nuts\b|\bive\b|\bnewjeans\b|\baespa\b|\bblackpink\b|\btakeuchi\b", re.I)),
    ("疑似动漫 OP/ED/OST 外部频道", re.compile(r"\banime\b|\bop\b|\bed\b|\bost\b|soundtrack|crunchyroll|ani-one|muse\s*asia", re.I)),
]

# 仅限高置信度全名/日文全名/hololive 官方标识（绝不使用 Suisei/Sora/Aqua/Marine 等弱单名！）
HOLO_IDENTITY_KEYWORDS = (
    "hololive",
    "ホロライブ",
    "holo*27",
    "holoen",
    "holoid",
    "holojp",
    "holox",
    "dev_is",
    "regloss",
    "flow glow",
    "blue journey",
    "midnight grand orchestra",
    "umisea",
    "soraz",
    "micomet",
    "startend",
    "hoshimatic",
)

# 已人工核验的高播放 (>=10M) hololive 曲目 ID 白名单（不含误入的外部曲目）
VERIFIED_HIGH_VIEW_HOLO_IDS = {
    "8ZP5eqm4JqM",  # 星街すいせい - ビビデバ (BIBBIDIBA)
    "Q73g24wS5gU",  # 宝鐘マリン - 美少女無罪♡パイレーツ
    "e7VK3pne8N4",  # 宝鐘マリン - I'm Your Treasure Box
    "lUDPjyfmJrs",  # 宝鐘マリン & こぼ・かなえる - III
    "a51VH9BYzZA",  # 星街すいせい - Stellar Stellar
    "AAsRtnbDs-0",  # 星街すいせい - Stellar Stellar / THE FIRST TAKE
    "zLak0dxBKpM",  # 星街すいせい - GHOST
    "68KV7JnrvDo",  # 星街すいせい - フォニイ (Phony cover)
    "N-I-a5400y4",  # Gawr Gura & Mori Calliope - Q
    "5y3xh8gs24c",  # Mori Calliope - 失礼しますが、RIP♡
    "6ydgEipkUEU",  # Gawr Gura - REFLECT
    "9ehwhQJ50gs",  # hololive - おちゃめ機能 (Ochame Kinou)
    "c2r83-z8C64",  # 星街すいせい & Mori Calliope - GETCHA!
    "vQHVGXdcqEQ",  # 星街すいせい - 3時12分 (TAKU INOUE)
    "3DrYQMK4hJE",  # 星街すいせい - ソワレ
    "3T3ofoKfEoY",  # 星街すいせい - みちづれ / THE FIRST TAKE
    "4muYzftomAE",  # 宝鐘マリン - Ahoy!! 我ら宝鐘海賊団☆
    "K_xTet06SUo",  # 宝鐘マリン - マリン出航！！
    "W_i0mR18F6w",  # 宝鐘マリン - 幽霊船戦
    "w2k8y39-W-0",  # 宝鐘マリン - パイパイ仮面でどうかしらん？
    "N_c8p96-m8U",  # 宝鐘マリン - Dead Ma'am's Chest
    "h_mS2-Y0g64",  # 宝鐘マリン - スキスキDieスキ超Ayeシテル
    "tV8-mG_T84c",  # 星街すいせい - もうどうなってもいいや
    "oA0CpI0vCK4",  # Nanashi Mumei - mumei
    "U_pS_Y-xX-M",  # Kobo Kanaeru - Mantra Hujan
    "u9_uY8t_47A",  # Kobo Kanaeru - HELP!!
    "M8_u-a2rK-E",  # Mori Calliope - end of a life
    "V6kY_aP_5-E",  # 星街すいせい - ムーンライト
    "U-C5-Y-X5-Q",  # 湊あくあ - #あくあ色ぱれっと
}


KNOWN_MEMBER_CHANNELS = {
    "suisei channel",
    "miko ch.",
    "pekora ch.",
    "marine ch.",
    "aqua ch.",
    "fubuki ch.",
    "okayu ch.",
    "korone ch.",
    "mio ch.",
    "subaru ch.",
    "shion ch.",
    "ayame ch.",
    "choco ch.",
    "matsuri ch.",
    "haachama ch",
    "haachama ch.",
    "roboco ch.",
    "mel ch.",
    "aki rosenthal ch.",
    "rushia ch.",
    "flare ch.",
    "noel ch.",
    "kanata ch.",
    "coco ch.",
    "watame ch.",
    "towa ch.",
    "luna ch.",
    "lamy ch.",
    "nene ch.",
    "botan ch.",
    "polka ch.",
    "aloe ch.",
    "laplus ch.",
    "lui ch.",
    "koyori ch.",
    "chloe ch.",
    "iroha ch.",
    "calliope ch.",
    "kiara ch.",
    "ina'nis ch.",
    "gura ch.",
    "amelia ch.",
    "sana ch.",
    "fauna ch.",
    "kronii ch.",
    "mumei ch.",
    "baelz ch.",
    "shiori ch.",
    "bijou ch.",
    "nerissa ch.",
    "fuwamoco ch.",
    "elizabeth ch.",
    "gigi ch.",
    "cecilia ch.",
    "raora ch.",
    "moona ch.",
    "risu ch.",
    "iofi ch.",
    "ollie ch.",
    "anya ch.",
    "reine ch.",
    "zeta ch.",
    "kaela ch.",
    "kobo ch.",
    "ao ch.",
    "kanade ch.",
    "ririka ch.",
    "raden ch.",
    "hajime ch.",
    "riona ch.",
    "niko ch.",
    "su ch.",
    "chihaya ch.",
    "vivi ch.",
}


def is_known_holo_channel(channel: str, known_channels: set[str], members: dict[str, dict[str, Any]]) -> bool:
    name = channel.strip().lower()
    if name in known_channels:
        return True
    if any(key in name for key in (
        "hololive", "ホロライブ", "dev_is", "regloss", "flow glow", "blue journey",
        "midnight grand orchestra", "umisea", "soraz",
    )):
        return True
    return bool(extract_strict_holo_members(name, members))


def scan_songs_for_suspects(root_dir: Path = ROOT_DIR) -> dict[str, Any]:
    songs_path = root_dir / "data" / "songs.json"
    data = json.loads(songs_path.read_text(encoding="utf-8"))
    members = {m["id"]: m for m in data.get("members") or []}
    songs = data.get("songs") or []

    known_channels = KNOWN_HOLO_OFFICIAL_CHANNELS | KNOWN_MEMBER_CHANNELS
    for mid, member in members.items():
        name = (member.get("name") or mid).strip().lower()
        known_channels.update((name, f"{name} - topic", f"{name} ch."))

    suspects: list[dict[str, Any]] = []

    for s in songs:
        sid = str(s.get("id") or "")
        title = str(s.get("title") or "")
        yt_title = str(s.get("ytTitle") or "")
        channel = str(s.get("channel") or "").strip()
        views = int(s.get("views") or 0)
        assigned = list(s.get("members") or [])
        url = str(s.get("url") or f"https://www.youtube.com/watch?v={sid}")
        combined_title = f"{title} {yt_title}".strip()

        in_whitelist = is_known_holo_channel(channel, known_channels, members)
        title_lower = combined_title.lower()
        strict_id_in_title = any(k in title_lower for k in HOLO_IDENTITY_KEYWORDS) or bool(
            extract_strict_holo_members(title_lower, members)
        )
        ext_hits = [label for label, pat in EXTERNAL_SOURCE_PATTERNS if pat.search(channel) or pat.search(combined_title)]

        reasons: list[str] = []
        severity = 0

        if not in_whitelist:
            reasons.append("频道不在已知 hololive 官方与成员白名单")
            severity += 2 if not strict_id_in_title else 1

        if (not in_whitelist) and ext_hits and (not strict_id_in_title):
            reasons.append("命中外部音源特征且无明确 hololive 全名/官方演唱标识：" + "、".join(ext_hits))
            severity += 4

        if views >= 10_000_000 and not in_whitelist:
            if sid not in VERIFIED_HIGH_VIEW_HOLO_IDS:
                reasons.append(f"播放量异常偏高({views:,})且非成员白名单频道/未在高播核验清单中")
                severity += 3

        # 若既不在白名单又无严格 hololive 身份标识，标注极高误入风险
        if not in_whitelist and not strict_id_in_title:
            reasons.append("标题与频道均无明确 hololive 成员全名或官方标识（疑似弱子串撞车）")
            severity += 3

        if reasons:
            suspects.append({
                "id": sid,
                "url": url,
                "title": yt_title or title,
                "clean_title": title,
                "channel": channel,
                "views": views,
                "type": s.get("type") or "",
                "isCollab": bool(s.get("isCollab")),
                "publishDate": s.get("publishDate") or "",
                "assigned_member": assigned,
                "in_holo_channel_whitelist": in_whitelist,
                "has_strict_holo_identity": strict_id_in_title,
                "severity": severity,
                "reasons": reasons,
            })

    # 按高风险 + 播放量降序（同时导出按播放量降序清单方便核对）
    suspects_by_views = sorted(suspects, key=lambda x: (-x["views"], -x["severity"], x["id"]))
    high_risk = [x for x in suspects_by_views if not x["has_strict_holo_identity"] and not x["in_holo_channel_whitelist"]]

    return {
        "generatedAt": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "summary": {
            "total_songs_scanned": len(songs),
            "total_suspects": len(suspects_by_views),
            "high_risk_no_identity": len(high_risk),
            "suspects_10m_plus": sum(1 for x in suspects_by_views if x["views"] >= 10_000_000),
            "suspects_1m_plus": sum(1 for x in suspects_by_views if x["views"] >= 1_000_000),
        },
        "high_risk_items": high_risk,
        "suspects": suspects_by_views,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="全量扫描 data/songs.json 疑似非 hololive 曲目（只读不删库）")
    parser.add_argument("--out", default=str(ROOT_DIR / "scripts" / "suspect_non_holo_songs.json"))
    args = parser.parse_args()

    result = scan_songs_for_suspects(ROOT_DIR)
    out_path = Path(args.out)
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(out_path)

    sm = result["summary"]
    print("=" * 72)
    print(
        f"全库扫描完成：{sm['total_songs_scanned']} 首 | 疑似非 hololive 总计：{sm['total_suspects']} 条 | "
        f"其中高风险(非白名单且无明确holo全名标识)：{sm['high_risk_no_identity']} 条 | "
        f"10M+ 疑似：{sm['suspects_10m_plus']} 条"
    )
    print(f"已导出：{out_path}")
    print("\n--- 按播放量降序 Top 25 疑似条目 ---")
    for idx, item in enumerate(result["suspects"][:25], 1):
        flag = "[高危]" if (not item["has_strict_holo_identity"] and not item["in_holo_channel_whitelist"]) else "[外频]"
        print(
            f"{idx:2d}. {flag} {item['views']:>11,} | {item['id']} | 频道: {item['channel']} | "
            f"归属: {','.join(item['assigned_member']) or '无'} | {item['title']}"
        )
        print(f"    原因: {' ; '.join(item['reasons'])}")
    print("=" * 72)


if __name__ == "__main__":
    main()
