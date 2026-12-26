"""离线核对网站实际读取的曲库、KTV 审核结果和衍生文件。只读，不抓取。"""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import ktv_audit
from song_overrides import MANUAL_SONG_FIXES

ROOT = Path(__file__).resolve().parents[1]


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_text(path, *, head=False):
    if head:
        return subprocess.check_output(["git", "show", f"HEAD:{path}"], cwd=ROOT, encoding="utf-8")
    return (ROOT / path).read_text(encoding="utf-8")


def read_js(path, variable, *, head=False):
    text = read_text(path, head=head)
    match = re.search(rf"window\.{re.escape(variable)}\s*=\s*(\{{.*\}})\s*;?\s*$", text, re.S)
    require(match, f"{path} 缺少 window.{variable} 数据")
    return json.loads(match[1])


def unique_ids(rows, field):
    ids = [row[field] for row in rows]
    require(ids and all(isinstance(i, str) and i.strip() for i in ids), f"{field} 为空")
    require(len(set(ids)) == len(ids), f"{field} 有重复项")
    return set(ids)


def validate_refresh(previous, current):
    require(len(current) >= 0.95 * len(previous), "曲库缩减超过 5%")
    dropped = {s["id"] for s in previous} - {s["id"] for s in current}
    missing = dropped.intersection(MANUAL_SONG_FIXES)
    require(not missing, f"人工核实过的歌曲在刷新后消失，请复核来源和修正表：{sorted(missing)}")


def validate_music(music, mirror):
    require(music == mirror, "data/songs.json 与 data/songs.js 内容不一致")
    songs, members = music["songs"], music["members"]
    unique_ids(songs, "id")
    member_ids = unique_ids(members, "id")
    require(len(member_ids) >= 77, "成员数低于原有下限 77")
    primaries, collabs_by_member = Counter(), Counter()
    solos = {mid: [] for mid in member_ids}
    group_credits = {}
    for song in songs:
        sid, singers = song["id"], song["members"]
        require(set(singers) <= member_ids, f"{sid} 引用了未知成员")
        require(len(singers) == len(set(singers)), f"{sid} 成员署名重复")
        for field, expected in MANUAL_SONG_FIXES.get(sid, {}).items():
            require(song.get(field) == expected, f"{sid} 的 {field} 与人工修正不一致")
        if song["isCollab"]:
            require(song["soloMember"] is None, f"{sid} 合作曲不能计入单人榜")
            collabs_by_member.update(singers)
        else:
            require(singers == [song["soloMember"]], f"{sid} 单人榜成员不一致")
            solos[song["soloMember"]].append(song)
        require(song["type"] in ("original", "cover"), f"{sid} 曲目类别无效")
        require(isinstance(song.get("isPrimaryVersion"), bool), f"{sid} 缺少版本信息，请先运行 clean_and_audit.py")
        group = song["versionGroup"]
        if group:
            credits = (song["isCollab"], frozenset(singers))
            require(group_credits.setdefault(group, credits) == credits, f"{group} 组内合作标记或成员不一致")
            primaries[group] += song["isPrimaryVersion"]
        else:
            require(song["isPrimaryVersion"], f"{sid} 没有版本组也不是主版本")
    for member in members:
        mid = member["id"]
        rows = solos[mid]
        originals = sum(s["type"] == "original" for s in rows)
        totals = {
            "collabCount": collabs_by_member[mid],
            "soloCount": len(rows),
            "soloViews": sum(s["views"] for s in rows),
            "soloOriginalCount": originals,
            "soloCoverCount": len(rows) - originals,
        }
        for key, value in totals.items():
            require(member[key] == value, f"{mid} 的 {key} 与曲库不符，应为 {value}")
    for group, count in primaries.items():
        require(count == 1, f"{group} 需要恰好一个主版本，实际 {count} 个")

    originals = sum(s["type"] == "original" for s in songs)
    collabs = sum(s["isCollab"] for s in songs)
    expected = dict(totalSongs=len(songs), memberCount=len(members),
                    originalSongs=originals, coverSongs=len(songs) - originals,
                    collabSongs=collabs, soloSongs=len(songs) - collabs,
                    totalViews=sum(s["views"] for s in songs))
    for key, value in expected.items():
        require(music["stats"][key] == value, f"曲库统计 {key} 不符，应为 {value}")


def validate_ktv(ktv, coverage, queue):
    videos = ktv["videos"]
    unique_ids(videos, "bvid")
    for video in videos:
        bv = video["bvid"]
        require(video["title"].strip(), f"{bv} 标题为空")
        require(re.fullmatch(r"\d{4}-\d{2}-\d{2}", video["publishDate"]), f"{bv} 日期无效")
        require(video["cover"].startswith("https://"), f"{bv} 缺少 HTTPS 封面")
        uploader = video["uploader"].strip()
        require(uploader and not uploader.startswith("UID "), f"{bv} UP 主无效")

    audit = ktv_audit.run_full_audit(ROOT, write_files=False, include_candidates=False)
    stale = audit["changed_files"]
    require(not stale, f"{sorted(stale)} 已过期，请执行 python fetch_bili_ktv.py --skip-spaces")
    require(coverage["bySong"] and isinstance(coverage["bySong"], dict), "KTV 覆盖表为空")
    require(isinstance(coverage["summary"]["tiers"]["all"], dict), "缺少全库覆盖统计")
    published = {v["bvid"] for v in videos if v["reviewStatus"] == "published"}
    for sid, links in coverage["bySong"].items():
        require(set(links["exact"] + links["other"]) <= published, f"{sid} 关联了未发布的视频")
    pending = Counter(v["bvid"] for v in videos if v["reviewStatus"] == "pending")
    queued = Counter(i["bvid"] for group in queue["groups"] for i in group["items"])
    require(pending == queued, "待审队列与视频审核标记不一致")


MAX_TRENDS_BYTES = 1_500_000


def warn_validate_view_trends():
    """分级只读校验 data/view_trends.json：结构或体积异常仅输出显眼 Warning，不阻断整站发布。"""
    trends_path = ROOT / "data" / "view_trends.json"
    if not trends_path.exists():
        print("[WARNING][trends] 缺少 data/view_trends.json（近期热度 Tab 将自动降级为空态，不影响主站）", file=sys.stderr)
        return
    try:
        size = trends_path.stat().st_size
        if size > MAX_TRENDS_BYTES:
            print(
                f"[WARNING][trends] data/view_trends.json 体积偏大（{size / 1024:.1f} KB > {MAX_TRENDS_BYTES / 1024:.0f} KB）",
                file=sys.stderr,
            )
        payload = json.loads(trends_path.read_text(encoding="utf-8"))
        if not isinstance(payload, dict) or not isinstance(payload.get("windows"), dict):
            print("[WARNING][trends] data/view_trends.json 缺少顶层 windows 字段", file=sys.stderr)
            return
        for key in ("1d", "7d", "30d"):
            win = payload["windows"].get(key)
            if not isinstance(win, dict) or "available" not in win or not isinstance(win.get("bySong"), dict):
                print(f"[WARNING][trends] data/view_trends.json 窗口 {key} 结构不完整", file=sys.stderr)
    except Exception as exc:
        print(f"[WARNING][trends] data/view_trends.json 校验异常（不阻断主站）：{exc}", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--against-head", action="store_true", help="自动刷新时额外核对数量底线和人工覆写")
    args = parser.parse_args()
    music = json.loads(read_text("data/songs.json"))
    ktv = read_js("assets/ktv_videos.js", "__HOLO_KTV_DATA__")
    if args.against_head:
        old_music = json.loads(read_text("data/songs.json", head=True))
        old_ktv = read_js("assets/ktv_videos.js", "__HOLO_KTV_DATA__", head=True)
        validate_refresh(old_music["songs"], music["songs"])
        require(len(ktv["videos"]) >= len(old_ktv["videos"]), "KTV 视频数量减少")
        subprocess.run(["git", "diff", "--exit-code", "--quiet", "HEAD", "--", "data/ktv_overrides.json"],
                       cwd=ROOT, check=True)
    validate_music(music, read_js("data/songs.js", "__HOLO_MUSIC_DATA__"))
    validate_ktv(ktv, read_js("assets/ktv_coverage.js", "__HOLO_KTV_COVERAGE__"),
                 json.loads(read_text("scripts/ktv_review_queue.json")))
    warn_validate_view_trends()
    print(f"校验通过，{len(music['songs'])} 首歌，{len(music['members'])} 位成员，{len(ktv['videos'])} 条 KTV")


if __name__ == "__main__":
    main()
