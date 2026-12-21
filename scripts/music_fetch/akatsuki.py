"""晓组织独立榜，只和主库共用视频缓存和频道读取。"""
from __future__ import annotations

import re
import time
from typing import Any

from . import channels, metadata
from .cache import VideoCache

AKATSUKI_MEMBERS: list[dict[str, str]] = [
    {"id": "sakuna", "name": "結城さくな", "zhName": "结城昨奈 (Sakuna)", "emoji": "🎀", "handle": "@結城さくな", "channelId": "UCrV1Hf5r8P148idjoSfrGEQ"},
    {"id": "ruka", "name": "雨海ルカ", "zhName": "雨海露卡 (Amagai Ruka)", "emoji": "🐬", "handle": "@RukaCh.雨海ルカ", "channelId": "UClS3cnIUM9yzsBPQzeyX_8Q"},
    {"id": "roa", "name": "海月雲ろあ", "zhName": "海月云露娅 (Kurageu Roa)", "emoji": "🪼", "handle": "@KurageuRoa", "channelId": "UCLIpj4TmXviSTNE_U5WG_Ug"},
    {"id": "rica", "name": "花宮莉歌", "zhName": "花宫莉歌 (Rica)", "emoji": "🌟", "handle": "@HanamiyaRica", "channelId": "UCz4jhqrCfthF8NnldZeK_rw"},
    {"id": "mikeneko", "name": "みけねこ", "zhName": "三毛猫 (Mikeneko)", "emoji": "🐱", "handle": "@mikenekoko", "channelId": "UC54JqsuIbMw_d1Ieb4hjKoQ"},
    {"id": "kson", "name": "kson", "zhName": "kson ONAIR", "emoji": "🐉", "handle": "@ksonONAIR", "channelId": "UC9ruVYPv7yJmV0Rh0NKA-Lw"},
    {"id": "saba", "name": "sameko saba", "zhName": "sameko saba", "emoji": "🐟", "handle": "@SamekoSaba", "channelId": "UCxsZ6NCzjU_t4YSxQLBcM5A"},
    {"id": "nimi", "name": "Nimi Nightmare", "zhName": "Nimi Nightmare", "emoji": "🌿", "handle": "@niminightmare", "channelId": "UCIfAvpeIWGHb0duCkMkmm2Q"},
    {"id": "dooby", "name": "dooby", "zhName": "dooby3d", "emoji": "🔎", "handle": "@dooby3d", "channelId": "UC6T7TJZbW6nO-qsc5coo8Pg"},
    {"id": "delutaya", "name": "DELUTAYA Δ.", "zhName": "DELUTAYA Δ.", "emoji": "🎧", "handle": "@delutaya", "channelId": ""},
]


def classify_akatsuki_music(title: str, duration: int) -> str | None:
    """
    判断晓组织独立频道视频是否为音乐作品（原创/翻唱），排除公告、杂谈、直播、ASMR 与超短预告。
    返回 "original" | "cover" | None。
    """
    if not title or (duration and (duration < 55 or duration > 660)):
        return None
    t = title.strip()
    tl = t.lower()

    # 仅硬性排除明确的预告/切片/非音乐视频（不误杀歌名如「カウントダウンラブ」）
    hard_exclude = (
        "teaser", "trailer", "preview", "short ver", "クロスフェード", "crossfade",
        "digest", "ダイジェスト", "お知らせ", "告知", "お披露目", "初配信", "debut",
        "asmr", "切り抜き", "clip", "making", "メイキング", "unboxing", "vlog",
        "歌枠", "karaoke", "stream", "live archive", "reaction", "解説", "紹介",
        "グッズ", "merch", "ラジオ", "radio", "ゲーム", "gameplay", "雑談", "talk",
        "q&a", "質問", "お悩み",
    )
    if any(k in tl for k in hard_exclude):
        return None

    is_cover_kw = any(
        k in tl
        for k in (
            "歌ってみた", "歌ってみ", "うたってみた", "歌って踊ってみた",
            "cover", "covered", "翻唱", "合唱", "1chorus", "【ver.",
        )
    )
    is_orig_kw = any(
        k in tl
        for k in (
            "オリジナル曲", "オリジナルソング", "オリジナル", "original song", "original mv",
            "original", "1st single", "2nd single", "3rd single", "theme song", "official music video",
            "official mv", "music video", "【mv】", "[mv]", "(mv)", " mv", "mv】", "mv/",
            "【official】", "[official]", "(official)", "（official）",
            "full ver", "テーマソング", "イメージソング", "主題歌", "saba / saba",
        )
    )
    has_mv_bracket = bool(re.search(r"[\[【\(]\s*(?:mv|music video|song|オリジナル|歌ってみた|cover|official)\s*[\]】\)]", tl))

    if is_cover_kw:
        return "cover"
    if is_orig_kw or has_mv_bracket:
        return "original"
    return None


def fetch_akatsuki_dataset(
    cache: VideoCache,
    workers: int,
    limits: channels.PageLimits,
) -> dict[str, Any]:
    """独立抓取晓组织成员公开频道的音乐作品（严格不混入 Hololive 总榜）。"""
    print("\n[晓组织] 正在扫描独立频道公开音乐作品...", flush=True)
    member_vids: list[tuple[dict[str, str], list[str]]] = []
    all_vids_set: set[str] = set()
    all_vids_order: list[str] = []

    ak_hints: dict[str, dict[str, Any]] = {}
    for m in AKATSUKI_MEMBERS:
        bid, vids = channels.fetch_channel_video_ids(m["handle"], m["channelId"], max_pages=limits.channel, hints_out=ak_hints)
        # 同步扫描晓组织频道官方音乐 Playlists（收集其参与发在别人频道的翻唱/原创曲）
        pl_extra = 0
        if bid:
            vset = set(vids)
            for pid, _ptitle, _hint in channels.get_channel_music_playlists(bid):
                for pv in channels.fetch_playlist_video_ids(pid, max_pages=limits.playlist, hints_out=ak_hints):
                    if pv not in vset:
                        vset.add(pv)
                        vids.append(pv)
                        pl_extra += 1
        print(f"      {m['name']} ({m['handle']}): 扫描视频 {len(vids)} 个（含歌单补充 {pl_extra} 个）", flush=True)
        member_vids.append((m, vids))
        for vid in vids:
            if vid not in all_vids_set:
                all_vids_set.add(vid)
                all_vids_order.append(vid)

    now_ts = int(time.time())
    to_fetch = []
    for vid in all_vids_order:
        h = ak_hints.get(vid, {})
        # 只拉取已有标题命中音乐特征或无标题提示的视频，加速扫描
        if h.get("title") and not classify_akatsuki_music(h["title"], h.get("duration") or 200):
            continue
        if cache.needs_refresh(vid, now_ts):
            to_fetch.append(vid)

    if to_fetch:
        gentle_w = min(workers, 6)
        print(f"      温和拉取晓组织音乐视频详情：{len(to_fetch)} 个（{gentle_w} 并发）...", flush=True)
        for vid, meta in metadata.fetch_details(to_fetch, gentle_w, ak_hints):
            cache.store_akatsuki(vid, meta, ak_hints.get(vid, {}), now_ts)

    return _rank_akatsuki(member_vids, cache)


def _rank_akatsuki(
    member_vids: list[tuple[dict[str, str], list[str]]], cache: VideoCache
) -> dict[str, Any]:
    ak_songs_map: dict[str, dict[str, Any]] = {}
    for m, vids in member_vids:
        for vid in vids:
            yt = cache.entries.get(vid)
            if not yt or not yt.get("ok") or int(yt.get("views", 0)) <= 0:
                continue
            song_type = classify_akatsuki_music(yt.get("ytTitle", ""), int(yt.get("duration", 0)))
            if not song_type:
                continue
            if vid not in ak_songs_map:
                ak_songs_map[vid] = {
                    "id": vid,
                    "title": yt.get("ytTitle", vid),
                    "ytTitle": yt.get("ytTitle", ""),
                    "type": song_type,
                    "memberId": m["id"],
                    "memberName": m["name"],
                    "views": int(yt["views"]),
                    "publishDate": yt.get("publishDate", ""),
                    "channel": yt.get("channel", ""),
                    "duration": int(yt.get("duration", 0)),
                }

    ak_songs = sorted(ak_songs_map.values(), key=lambda x: (-x["views"], x["publishDate"], x["id"]))

    ak_members_out = []
    for m in AKATSUKI_MEMBERS:
        ms = [s for s in ak_songs if s["memberId"] == m["id"]]
        ak_members_out.append(
            {
                "id": m["id"],
                "name": m["name"],
                "zhName": m["zhName"],
                "emoji": m["emoji"],
                "handle": m["handle"],
                "channelUrl": f"https://www.youtube.com/{m['handle']}",
                "songCount": len(ms),
                "originalCount": sum(1 for s in ms if s["type"] == "original"),
                "coverCount": sum(1 for s in ms if s["type"] == "cover"),
                "totalViews": sum(s["views"] for s in ms),
            }
        )
    ak_members_out.sort(key=lambda x: (-x["totalViews"], -x["songCount"], x["name"]))

    orig_c = sum(1 for s in ak_songs if s["type"] == "original")
    cov_c = sum(1 for s in ak_songs if s["type"] == "cover")
    tot_v = sum(s["views"] for s in ak_songs)
    print(
        f"[晓组织] 收录完成：{len(ak_songs)} 首音乐作品（原创 {orig_c} / 翻唱 {cov_c}），累计播放 {tot_v:,}",
        flush=True,
    )
    return {
        "stats": {
            "totalSongs": len(ak_songs),
            "originalSongs": orig_c,
            "coverSongs": cov_c,
            "totalViews": tot_v,
            "memberCount": len(ak_members_out),
        },
        "members": ak_members_out,
        "songs": ak_songs,
    }
