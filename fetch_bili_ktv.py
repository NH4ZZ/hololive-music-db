#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
自动从 B 站抓取 Hololive 相关 KTV / ニコカラ / 歌词字幕视频，并生成 assets/ktv_videos.js 与 assets/ktv_coverage.js。

核心防风控与防覆盖保护：
  1. 强制直连 B 站（绕过系统外网代理），支持本地 cookies.txt（绝不输出任何 Cookie）。
  2. 历史数据只增不减、字段只富不贫：任何 UID 风控/超时/空返回/半残数据绝不覆盖已有正常条目。
  3. 严格新条目质量验收：必须包含非空标题、HTTPS 封面、YYYY-MM-DD 日期与真实 UP 主名字；
     若列表返回残缺则调单条公开 API 补齐，仍残缺则丢弃。
  4. Hololive 相关性强过滤：杜绝非 Hololive（邦邦/音游/杂项）视频混入。
  5. 扩展全站 KTV 发现（--discover-top）：突破固定 UID，从 B 站全站 KTV/ニコカラ 标签与
     Hololive 高播放排行榜缺口曲定向检索，完整记录每条视频来源 UP 主名字与 UID。
  6. 写盘四重熔断 + 无实质变更跳过 + </ 安全转义 + .tmp 原子替换。
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import html
import http.cookiejar
import json
import random
import re
import subprocess
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from ktv_singers import classify as classify_ktv_singer
from scripts import ktv_audit

ROOT_DIR = Path(__file__).resolve().parent

TARGET_UPLOADERS = [
    {"uid": "399214913", "isOwner": True},
    {"uid": "353057263", "isOwner": False},
    {"uid": "241845365", "isOwner": False},
    {"uid": "623035", "isOwner": False},
    {"uid": "510429025", "isOwner": False},
]

COOKIE_CANDIDATES = [
    "www.bilibili.com_cookies.txt",
    "bilibili.com_cookies.txt",
    "cookies.txt",
]

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

WBI_MIXIN_KEY_ENC_TAB = [
    46, 47, 18, 2, 53, 8, 23, 32, 15, 50, 10, 31, 58, 3, 45, 35,
    27, 43, 5, 49, 33, 9, 42, 19, 29, 28, 14, 39, 12, 38, 41, 13,
    37, 48, 7, 16, 24, 55, 40, 61, 26, 17, 0, 1, 60, 51, 30, 4,
    22, 25, 54, 21, 56, 59, 6, 63, 57, 62, 11, 36, 20, 34, 44, 52,
]

# 明确属于 KTV / ニコカラ / 练歌字幕的特征词
KTV_POSITIVE_RE = re.compile(
    r"ktv|ニコカラ|カラオケ|卡拉ok|卡拉ＯＫ|纯k|純k|练歌|練歌|跟唱|伴奏|off\s*vocal|on\s*vocal|"
    r"罗马音|羅馬音|假名|平假名|注音|中日双语|中日雙語|中日歌词|中日歌詞|中日字幕|动态歌词|動態歌詞|"
    r"特效字幕|歌词字幕|歌詞字幕|歌词版|歌詞版|纯享|純享|字幕版|双语字幕|雙語字幕|合集.*字幕|vocal\s*ver",
    flags=re.I,
)

# 明确排除的非 KTV / 杂项 / 翻唱 / AI / 鬼畜 / 切片 / 直播
KTV_EXCLUDE_RE = re.compile(
    r"reaction|反应|反應|切片|熟肉|剪辑|剪輯|盘点|盤點|杂谈|雜談|鬼畜|ai翻唱|ai\s*cover|diff-svc|rvc|"
    r"翻唱教学|教学|教學|教程|钢琴|鋼琴|吉他|guitar|piano|drum|架子鼓|贝斯|bass|八音盒|music\s*box|"
    r"歌枠|歌回|直播录像|直播錄像|录播|錄播|演唱会全场|live\s*archive|mmd|手书|手書|"
    r"音游|谱面|譜面|arcana|arcaea|phigros|osu!|pjsk|プロセカ|プロジェクトセカイ|"
    r"bang\s*dream|バンドリ|mygo|ave\s*mujica|丸山彩|lovelive|ラブライブ|idolmaster|偶像大师|"
    r"彩虹社|にじさんじ|nijisanji|vspo|ぶいすぽ|原神|崩坏|星穹铁道|明日方舟|碧蓝档案|蔚蓝档案|"
    r"翻唱\s*by|covered\s*by\s*(?!holo|星街|宝鐘|宝钟|白上|湊|凑|兎田|兔田|さくら|樱|常闇|常暗|角巻|角卷|天音|沙花叉|森|gawr|mori|kobo|moona|azki|ときの|猫又|戌神|大神|百鬼|紫咲|大空|尾丸|雪花|桃鈴|獅白|鷹嶺|博衣|風真|ラプラス|音乃瀬|一条|儒烏風亭|轟|火威|響咲|虎金妃|水宮|輪堂|綺々羅々|irys|baelz|kronii|mumei|fauna|kiara|ina|amelia|nerissa|fuwamoco|bijou|shiori|elizabeth|gigi|cecilia|raora)|"
    r"原曲|本家|官方mv|official\s*mv|official\s*music\s*video|声真似|仿声|人力vocaloid|踩点|混剪|高燃|amv|mad",
    flags=re.I,
)

# 明确排除非 Hololive 作品（即便来自已知 UP 主空间）
NON_HOLO_RE = re.compile(
    r"bang\s*dream|バンドリ|mygo|ave\s*mujica|丸山彩|pastel\*palettes|roselia|poppin'party|afterglow|"
    r"morfonica|raise\s*a\s*suilen|プロセカ|プロジェクトセカイ|lovelive|ラブライブ|虹ヶ咲|liella|aqours|"
    r"ぼっち・ざ・ろっく|孤独摇滚|結束バンド|girls\s*band\s*cry|トゲナシトゲアリ|アイドルマスター|偶像大师|"
    r"ウマ娘|赛马娘|にじさんじ|彩虹社|nijisanji|初音ミク(?!.*(?:hololive|ホロライブ|星街|宝鐘|白上|湊|兎田|さくら|常闇|角巻|天音|沙花叉|猫又|戌神|大神|百鬼|紫咲|大空|尾丸|雪花|桃鈴|獅白|鷹嶺|博衣|風真|ラプラス|音乃瀬|AZKi|ときのそら))",
    flags=re.I,
)

HOLO_BROAD_RE = re.compile(
    r"hololive|ホロライブ|holo[x\s]|holoen|holoid|regloss|flow\s*glow|blue\s*journey|umisea|micomet|startend|soraz|hoshimatic",
    flags=re.I,
)

HOLO_COLLECTION_RE = re.compile(
    r"hololive|ホロライブ|\bholo\b|木口|regloss|flow\s*glow|blue\s*journey|holox",
    flags=re.I,
)

DIRECT_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def strip_html_tags(text: str) -> str:
    if not text:
        return ""
    s = re.sub(r"<[^>]+>", "", str(text))
    return html.unescape(s).strip()


def normalize_cover_url(url: str) -> str:
    u = str(url or "").strip()
    if not u:
        return ""
    if u.startswith("//"):
        u = "https:" + u
    elif u.startswith("http://"):
        u = "https://" + u[7:]
    return u


def normalize_publish_date(raw: Any, timestamp: Any = None) -> str:
    if isinstance(raw, (int, float)) and raw > 1_000_000_000:
        try:
            return datetime.datetime.fromtimestamp(int(raw)).strftime("%Y-%m-%d")
        except Exception:
            return ""
    s = str(raw or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        return s
    if re.fullmatch(r"\d{8}", s):
        return f"{s[:4]}-{s[4:6]}-{s[6:8]}"
    if re.fullmatch(r"\d{10,13}", s):
        try:
            val = int(s)
            if val > 10_000_000_000:
                val //= 1000
            return datetime.datetime.fromtimestamp(val).strftime("%Y-%m-%d")
        except Exception:
            pass
    if timestamp:
        try:
            return datetime.datetime.fromtimestamp(int(timestamp)).strftime("%Y-%m-%d")
        except Exception:
            pass
    return ""


def parse_duration_any(val: Any) -> int:
    if isinstance(val, (int, float)):
        return max(0, int(val))
    s = str(val or "").strip()
    if not s:
        return 0
    if s.isdigit():
        return int(s)
    parts = s.split(":")
    if all(p.isdigit() for p in parts):
        sec = 0
        for p in parts:
            sec = sec * 60 + int(p)
        return sec
    return 0


def is_valid_uploader_name(name: Any) -> bool:
    s = str(name or "").strip()
    return bool(s) and not re.fullmatch(r"UID\s*\d+", s, flags=re.I)


def load_bili_cookie_header(cookie_path: str | None) -> str:
    if not cookie_path:
        return ""
    p = Path(cookie_path)
    if not p.exists():
        return ""
    cj = http.cookiejar.MozillaCookieJar()
    try:
        cj.load(str(p), ignore_discard=True, ignore_expires=True)
        pairs = [f"{c.name}={c.value}" for c in cj if "bilibili.com" in c.domain]
        if not pairs:
            print(f"  [警告] Cookie 文件 {p.name} 中未解析到有效 bilibili.com 字段，将以降级匿名模式运行。", flush=True)
        return "; ".join(pairs)
    except Exception as exc:
        print(f"  [警告] 解析 Cookie 文件 {p.name} 失败（{type(exc).__name__}），已回退匿名模式。", flush=True)
        return ""


class BiliClient:
    """直连 B 站 API 客户端（支持 Wbi 签名与温和限速）。"""

    def __init__(self, cookie_header: str = ""):
        self.cookie_header = cookie_header
        self.mixin_key: str = ""
        self._buvid_checked: bool = False
        self._last_req_ts: float = 0.0

    def _headers(self, extra_headers: dict[str, str] | None = None) -> dict[str, str]:
        h = {
            "User-Agent": USER_AGENT,
            "Referer": "https://www.bilibili.com/",
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }
        if self.cookie_header:
            h["Cookie"] = self.cookie_header
        if extra_headers:
            h.update(extra_headers)
        return h

    def _throttle(self, min_gap: float = 0.55) -> None:
        now = time.time()
        wait = min_gap - (now - self._last_req_ts)
        if wait > 0:
            time.sleep(wait)
        self._last_req_ts = time.time()

    def get_json(
        self,
        url: str,
        timeout: int = 12,
        min_gap: float = 0.55,
        extra_headers: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        self._throttle(min_gap)
        req = urllib.request.Request(url, headers=self._headers(extra_headers))
        with DIRECT_OPENER.open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8", errors="ignore"))

    def ensure_buvid(self) -> None:
        """匿名模式缺少 buvid3 时预热 finger/spi，降低 Wbi 空间接口风控概率。"""
        if self._buvid_checked:
            return
        self._buvid_checked = True
        if "buvid3=" in self.cookie_header:
            return
        try:
            spi = self.get_json("https://api.bilibili.com/x/frontend/finger/spi", min_gap=0.25)
            d = spi.get("data") or {}
            b3 = str(d.get("b_3") or "").strip()
            b4 = str(d.get("b_4") or "").strip()
            parts = [p for p in (self.cookie_header.strip(), f"buvid3={b3}" if b3 else "", f"buvid4={b4}" if b4 else "") if p]
            if parts:
                self.cookie_header = "; ".join(parts)
        except Exception:
            pass

    def ensure_wbi_key(self, force_refresh: bool = False) -> bool:
        if self.mixin_key and not force_refresh:
            return True
        self.ensure_buvid()
        try:
            nav = self.get_json("https://api.bilibili.com/x/web-interface/nav", min_gap=0.2)
            wbi_img = (nav.get("data") or {}).get("wbi_img") or {}
            img_key = str(wbi_img.get("img_url") or "").rsplit("/", 1)[-1].split(".")[0]
            sub_key = str(wbi_img.get("sub_url") or "").rsplit("/", 1)[-1].split(".")[0]
            raw = img_key + sub_key
            if len(raw) >= 32:
                self.mixin_key = "".join(raw[i] for i in WBI_MIXIN_KEY_ENC_TAB if i < len(raw))[:32]
                return True
        except Exception:
            pass
        return False

    def sign_wbi(self, params: dict[str, Any]) -> str:
        clean: dict[str, str] = {}
        for k, v in params.items():
            s = re.sub(r"[!'()*]", "", str(v))
            clean[str(k)] = s
        clean["wts"] = str(int(time.time()))
        qs = urllib.parse.urlencode(sorted(clean.items()))
        w_rid = hashlib.md5((qs + self.mixin_key).encode("utf-8")).hexdigest()
        return f"{qs}&w_rid={w_rid}"

    def search_videos(self, keyword: str, page: int = 1, page_size: int = 20, order: str = "totalrank") -> tuple[int, list[dict[str, Any]]]:
        if not self.ensure_wbi_key():
            return -1, []
        qs = self.sign_wbi({
            "search_type": "video",
            "keyword": keyword,
            "page": page,
            "page_size": page_size,
            "order": order,
        })
        url = f"https://api.bilibili.com/x/web-interface/wbi/search/type?{qs}"
        try:
            data = self.get_json(url, min_gap=0.75)
            code = int(data.get("code", -1))
        except Exception:
            return -1, []
        if code != 0:
            return code, []
        payload = data.get("data")
        res = payload.get("result") if isinstance(payload, dict) else None
        if not isinstance(res, list):
            return -1, []
        videos = [v for v in res if isinstance(v, dict) and v.get("bvid") and v.get("title")]
        # 正常空页算成功，非空却没有视频字段的响应不能证明搜索成功。
        if res and not videos:
            return -1, []
        return 0, videos

    def fetch_space_video_count(self, uid: str) -> int | None:
        """获取 UP 主空间公开投稿总数（轻量免 Wbi，用于完整度对账）。"""
        try:
            data = self.get_json(f"https://api.bilibili.com/x/space/navnum?mid={urllib.parse.quote(str(uid))}", min_gap=0.35)
            if int(data.get("code", -1)) == 0:
                val = (data.get("data") or {}).get("video")
                if isinstance(val, int) and val >= 0:
                    return val
        except Exception:
            pass
        return None

    def fetch_space_videos(self, uid: str, limit: int = 0) -> tuple[bool, bool, str, list[dict[str, Any]], int | None]:
        """使用 Wbi 空间投稿接口拉取 UP 主公开视频。
        返回 (ok, is_complete, up_name, items, expected_total)。
        分页中途风控或异常时保留已抓到的页面并标记 is_complete=False，绝不谎报全量成功。
        """
        if not self.ensure_wbi_key():
            return False, False, f"UID {uid}", [], None
        items: list[dict[str, Any]] = []
        seen_bvids: set[str] = set()
        up_name = f"UID {uid}"
        ps = 30
        max_pages = min(200, max(1, (limit + ps - 1) // ps)) if limit > 0 else 200
        expected_total: int | None = None
        is_complete = False
        space_headers = {
            "Referer": f"https://space.bilibili.com/{uid}/video",
            "Origin": "https://space.bilibili.com",
        }
        for pn in range(1, max_pages + 1):
            page_data: dict[str, Any] | None = None
            last_code = -1
            for attempt in range(3):
                qs = self.sign_wbi({
                    "mid": uid,
                    "ps": ps,
                    "pn": pn,
                    "order": "pubdate",
                    "platform": "web",
                    "web_location": "1550101",
                })
                url = f"https://api.bilibili.com/x/space/wbi/arc/search?{qs}"
                try:
                    gap = random.uniform(1.1, 1.8) if pn > 1 else 0.75
                    data = self.get_json(url, min_gap=gap, extra_headers=space_headers)
                    last_code = int(data.get("code", -1))
                    if last_code == 0:
                        page_data = data
                        break
                    if last_code == -352 and attempt == 0:
                        self.ensure_wbi_key(force_refresh=True)
                except Exception:
                    last_code = -1
                if attempt < 2:
                    time.sleep(2.2 * (attempt + 1))

            if page_data is None:
                # 中途风控/异常：保留前面已取得的页面，显式标记不完整以便后续通道补漏
                break

            payload = page_data.get("data")
            page_meta = payload.get("page") if isinstance(payload, dict) else None
            if isinstance(page_meta, dict) and isinstance(page_meta.get("count"), int):
                expected_total = int(page_meta["count"])
            listing = payload.get("list") if isinstance(payload, dict) else None
            vlist = listing.get("vlist") if isinstance(listing, dict) else None
            if not isinstance(vlist, list) or not vlist:
                is_complete = True
                break
            for v in vlist:
                if not isinstance(v, dict):
                    continue
                bvid = str(v.get("bvid") or "").strip()
                title = strip_html_tags(v.get("title") or "")
                author = str(v.get("author") or "").strip()
                v_mid = str(v.get("mid") or uid).strip()
                if is_valid_uploader_name(author) and v_mid == str(uid):
                    up_name = author
                cover = normalize_cover_url(v.get("pic") or "")
                pub_date = normalize_publish_date(None, v.get("created"))
                dur = parse_duration_any(v.get("length"))
                views = int(v.get("play") or 0) if str(v.get("play") or "").isdigit() else 0
                if not bvid or not title or bvid in seen_bvids:
                    continue
                seen_bvids.add(bvid)
                singer_ids, group_ids = classify_ktv_singer(title, bvid)
                item_author = author if is_valid_uploader_name(author) else up_name
                items.append({
                    "bvid": bvid,
                    "uid": v_mid or str(uid),
                    "uploader": item_author,
                    "title": title,
                    "cover": cover,
                    "url": f"https://www.bilibili.com/video/{bvid}/",
                    "views": views,
                    "duration": dur,
                    "publishDate": pub_date,
                    "singerIds": singer_ids,
                    "groupIds": group_ids,
                })
            target_total = min(expected_total, limit) if (expected_total is not None and limit > 0) else (limit if limit > 0 else expected_total)
            if len(vlist) < ps or (target_total is not None and len(items) >= target_total):
                is_complete = True
                break
        if not items:
            return False, False, up_name, [], expected_total
        out = items[:limit] if limit > 0 else items
        if limit > 0 and len(out) >= limit:
            is_complete = True
        return True, is_complete, up_name, out, expected_total

    def fetch_space_collections(
        self, uid: str, fallback_uploader: str = ""
    ) -> tuple[bool, int, str, list[dict[str, Any]]]:
        """低风控补充通道：拉取 UP 主空间全部合集（seasons）与视频系列（series）投稿。
        返回 (ok, collection_count, resolved_uploader, items)。
        """
        seasons: list[tuple[int, str]] = []
        series: list[tuple[int, str]] = []
        got_list = False
        for pn in range(1, 11):
            url = (
                f"https://api.bilibili.com/x/polymer/web-space/seasons_series_list"
                f"?mid={urllib.parse.quote(str(uid))}&page_num={pn}&page_size=20"
            )
            try:
                data = self.get_json(url, min_gap=0.35)
                if int(data.get("code", -1)) != 0:
                    break
                got_list = True
            except Exception:
                break
            il = ((data.get("data") or {}).get("items_lists") or {})
            ss = il.get("seasons_list") or []
            sr = il.get("series_list") or []
            for s in ss:
                meta = s.get("meta") or {}
                sid = meta.get("season_id")
                if sid:
                    seasons.append((int(sid), strip_html_tags(meta.get("name") or "")))
            for s in sr:
                meta = s.get("meta") or {}
                sid = meta.get("series_id")
                if sid:
                    series.append((int(sid), strip_html_tags(meta.get("name") or "")))
            if len(ss) < 20 and len(sr) < 20:
                break

        col_count = len(seasons) + len(series)
        if not got_list or col_count == 0:
            return got_list, col_count, fallback_uploader, []

        resolved_name = fallback_uploader if is_valid_uploader_name(fallback_uploader) else ""
        by_bvid: dict[str, dict[str, Any]] = {}

        def _ingest_archives(archives: list[dict[str, Any]], col_name: str) -> None:
            nonlocal resolved_name
            for a in archives:
                if not isinstance(a, dict):
                    continue
                bvid = str(a.get("bvid") or "").strip()
                title = strip_html_tags(a.get("title") or "")
                if not bvid or not title:
                    continue
                if not resolved_name:
                    detail = self.fetch_video_detail(bvid)
                    if detail and is_valid_uploader_name(detail.get("uploader")):
                        resolved_name = str(detail["uploader"]).strip()
                cover = normalize_cover_url(a.get("pic") or "")
                pub_date = normalize_publish_date(None, a.get("pubdate"))
                dur = parse_duration_any(a.get("duration"))
                stat = a.get("stat") if isinstance(a.get("stat"), dict) else {}
                views = int(stat.get("view") or 0) if str(stat.get("view") or "").isdigit() else 0
                singer_ids, group_ids = classify_ktv_singer(title, bvid, context_text=col_name)
                rec = {
                    "bvid": bvid,
                    "uid": str(uid),
                    "uploader": resolved_name or f"UID {uid}",
                    "title": title,
                    "cover": cover,
                    "url": f"https://www.bilibili.com/video/{bvid}/",
                    "views": views,
                    "duration": dur,
                    "publishDate": pub_date,
                    "singerIds": singer_ids,
                    "groupIds": group_ids,
                    "_collection": col_name,
                }
                prev = by_bvid.get(bvid)
                if prev:
                    # 同一视频可能同时出现在多个合集中：保留字段更全与已有归属
                    merged = merge_record(prev, rec)
                    if not merged.get("singerIds") and not merged.get("groupIds") and (singer_ids or group_ids):
                        merged["singerIds"] = singer_ids
                        merged["groupIds"] = group_ids
                    cols = [c for c in (prev.get("_collection"), col_name) if c]
                    merged["_collection"] = " / ".join(dict.fromkeys(cols))
                    by_bvid[bvid] = merged
                else:
                    by_bvid[bvid] = rec

        for sid, sname in seasons:
            for pn in range(1, 21):
                url = (
                    f"https://api.bilibili.com/x/polymer/web-space/seasons_archives_list"
                    f"?mid={urllib.parse.quote(str(uid))}&season_id={sid}&sort_reverse=false&page_num={pn}&page_size=100"
                )
                try:
                    r = self.get_json(url, min_gap=0.25)
                    if int(r.get("code", -1)) != 0:
                        break
                    archs = (r.get("data") or {}).get("archives") or []
                except Exception:
                    break
                if not archs:
                    break
                _ingest_archives(archs, sname)
                if len(archs) < 100:
                    break

        for sid, sname in series:
            for pn in range(1, 41):
                url = (
                    f"https://api.bilibili.com/x/series/archives"
                    f"?mid={urllib.parse.quote(str(uid))}&series_id={sid}&only_normal=true&sort=desc&pn={pn}&ps=50"
                )
                try:
                    r = self.get_json(url, min_gap=0.25)
                    if int(r.get("code", -1)) != 0:
                        break
                    archs = (r.get("data") or {}).get("archives") or []
                except Exception:
                    break
                if not archs:
                    break
                _ingest_archives(archs, sname)
                if len(archs) < 50:
                    break

        if resolved_name:
            for rec in by_bvid.values():
                if not is_valid_uploader_name(rec.get("uploader")):
                    rec["uploader"] = resolved_name
        return True, col_count, resolved_name or fallback_uploader, list(by_bvid.values())

    def fetch_video_detail(self, bvid: str) -> dict[str, Any] | None:
        try:
            data = self.get_json(f"https://api.bilibili.com/x/web-interface/view?bvid={urllib.parse.quote(bvid)}", min_gap=0.45)
        except Exception:
            return None
        if int(data.get("code", -1)) != 0:
            return None
        d = data.get("data") or {}
        owner = d.get("owner") or {}
        stat = d.get("stat") or {}
        return {
            "bvid": str(d.get("bvid") or bvid),
            "uid": str(owner.get("mid") or ""),
            "uploader": str(owner.get("name") or "").strip(),
            "title": strip_html_tags(d.get("title") or ""),
            "cover": normalize_cover_url(d.get("pic") or ""),
            "views": int(stat.get("view") or 0),
            "duration": int(d.get("duration") or 0),
            "publishDate": normalize_publish_date(None, d.get("pubdate")),
        }


def load_existing_ktv_data(out_path: Path) -> tuple[str, dict[str, str], list[dict[str, Any]]]:
    if not out_path.exists():
        return "", {}, []
    obj = ktv_audit.read_video_data(out_path)

    old_updated = str(obj.get("updatedAt") or "")
    old_names = {
        str(u.get("uid")): str(u.get("name") or "").strip()
        for u in (obj.get("uploaders") or [])
        if u.get("uid") and is_valid_uploader_name(u.get("name"))
    }
    old_videos: list[dict[str, Any]] = []
    for v in (obj.get("videos") or []):
        if not isinstance(v, dict):
            raise ValueError(f"历史 KTV 视频格式错误：{out_path}")
        title = strip_html_tags(v.get("title") or "")
        bvid = str(v.get("bvid") or "").strip()
        if not title or not bvid:
            raise ValueError(f"历史 KTV 视频缺少标题或 BV 号：{out_path}")
        uid = str(v.get("uid") or "").strip()
        uploader = str(v.get("uploader") or "").strip()
        if not is_valid_uploader_name(uploader) and uid in old_names:
            uploader = old_names[uid]
        pub_date = normalize_publish_date(v.get("publishDate"))
        cover = normalize_cover_url(v.get("cover") or "")
        singer_ids, group_ids = classify_ktv_singer(title, bvid)
        if not singer_ids and not group_ids:
            singer_ids = list(v.get("singerIds") or [])
            group_ids = list(v.get("groupIds") or [])
        old_videos.append({
            "bvid": bvid,
            "uid": uid,
            "uploader": uploader,
            "title": title,
            "cover": cover,
            "url": str(v.get("url") or f"https://www.bilibili.com/video/{bvid}/"),
            "views": int(v.get("views") or 0),
            "duration": parse_duration_any(v.get("duration")),
            "publishDate": pub_date,
            "singerIds": singer_ids,
            "groupIds": group_ids,
        })
    return old_updated, old_names, old_videos


def is_complete_item(item: dict[str, Any]) -> bool:
    return bool(
        str(item.get("bvid") or "").startswith("BV")
        and str(item.get("title") or "").strip()
        and str(item.get("cover") or "").startswith("https://")
        and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(item.get("publishDate") or ""))
        and is_valid_uploader_name(item.get("uploader"))
    )


COVERED_BY_RE = re.compile(
    r"(?P<open>[\(（\[【])?\s*(?<![a-z0-9])(?:covered|cover|翻唱)\s*by(?![a-z0-9])(?:\s*[:：])?\s*(?P<rest>.+)$",
    flags=re.I,
)
_OPEN_TO_CLOSE = {"(": ")", "（": "）", "[": "]", "【": "】"}
_CLOSERS = set(_OPEN_TO_CLOSE.values())
_META_PAREN_RE = re.compile(
    r"[\(（][^\)）]*(?:原曲|原唱|本家|original|hololive|ホロライブ|cover|翻唱|歌ってみた|神椿|off\s*vocal|on\s*vocal|remix|ver\.?)[^\)）]*[\)）]",
    flags=re.I,
)
_ORIG_SUFFIX_RE = re.compile(
    r"(?:\s*[-‐–—/|／｜]\s*|\s+)(?:原曲|原唱|本家|original)\s*[:：]?\s*.*$",
    flags=re.I,
)
_ORIG_TRAILING_RE = re.compile(
    r"\s+[-‐–—]\s+[^\s].*?(?:原曲|原唱|本家)\s*$",
    flags=re.I,
)


def _truncate_unmatched_closer(text: str, initial_open: str | None = None) -> str:
    stack: list[str] = [_OPEN_TO_CLOSE[initial_open]] if initial_open else []
    for idx, ch in enumerate(text):
        if ch in _OPEN_TO_CLOSE:
            stack.append(_OPEN_TO_CLOSE[ch])
        elif ch in _CLOSERS:
            if not stack:
                return text[:idx]
            if stack[-1] == ch:
                stack.pop()
                if initial_open and not stack:
                    return text[:idx]
            else:
                return text[:idx]
    return text


def _extract_coverer_text(title: str) -> str | None:
    m = COVERED_BY_RE.search(title or "")
    if not m:
        return None
    rest = _truncate_unmatched_closer(m.group("rest"), m.group("open"))
    return rest.strip()


def _is_holo_coverer(coverer_text: str) -> bool:
    cleaned = _ORIG_SUFFIX_RE.sub("", coverer_text)
    cleaned = _ORIG_TRAILING_RE.sub("", cleaned)
    cleaned = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", cleaned)
    cleaned = _META_PAREN_RE.sub(" ", cleaned).strip()
    target = cleaned or coverer_text
    singers, groups = classify_ktv_singer(target)
    if singers or groups:
        return True
    return bool(HOLO_BROAD_RE.search(target))


def is_holo_relevant_for_space(item: dict[str, Any], require_ktv: bool = False) -> bool:
    title = item.get("title") or ""
    if NON_HOLO_RE.search(title):
        return False
    if require_ktv:
        if ktv_audit.HARD_ARCHIVE_EXCLUDE_RE.search(title):
            return False
        if not (ktv_audit.STRONG_KTV_RE.search(title) or KTV_POSITIVE_RE.search(title)):
            return False
    coverer = _extract_coverer_text(title)
    if coverer is not None:
        return _is_holo_coverer(coverer)
    if item.get("singerIds") or item.get("groupIds"):
        return True
    if HOLO_BROAD_RE.search(title):
        return True
    col_name = str(item.get("_collection") or "")
    return bool(col_name and HOLO_COLLECTION_RE.search(col_name))


def build_space_targets(root_dir: Path = ROOT_DIR) -> list[dict[str, Any]]:
    """合并固定 UP 主与 data/ktv_overrides.json 中的 trusted_uploaders（保持原序去重）。"""
    targets: list[dict[str, Any]] = []
    seen: set[str] = set()
    for entry in TARGET_UPLOADERS:
        uid = str(entry.get("uid") or "").strip()
        if uid and uid not in seen:
            seen.add(uid)
            targets.append({"uid": uid, "isOwner": bool(entry.get("isOwner")), "requireKtv": False})
    ov = ktv_audit.load_overrides(root_dir)
    raw_trusted = (ov.get("raw") or {}).get("trusted_uploaders") or []
    for entry in raw_trusted:
        uid = str(entry.get("uid") if isinstance(entry, dict) else entry).strip()
        if uid and uid not in seen:
            seen.add(uid)
            targets.append({"uid": uid, "isOwner": False, "requireKtv": True})
    return targets


def fetch_uid_via_ytdlp(uid: str, cookies_file: str | None = None, browser: str | None = None, limit: int = 0, timeout: int = 180) -> tuple[bool, str, list[dict[str, Any]]]:
    url = f"https://space.bilibili.com/{uid}/video"
    cmd = [
        sys.executable, "-m", "yt_dlp",
        "--flat-playlist", "--dump-json", "--no-warnings",
    ]
    if limit > 0:
        cmd.extend(["--playlist-end", str(limit)])
    if cookies_file:
        cmd.extend(["--cookies", cookies_file])
    elif browser:
        cmd.extend(["--cookies-from-browser", browser])
    cmd.append(url)

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        print(f"  [警告] UID {uid} yt-dlp 抓取超时（{timeout}s），保留旧数据", flush=True)
        return False, f"UID {uid}", []

    if proc.returncode != 0 and not proc.stdout.strip():
        print(f"  [警告] UID {uid} yt-dlp 抓取失败：{proc.stderr.strip()[:160]}", flush=True)
        return False, f"UID {uid}", []

    uploader_name = f"UID {uid}"
    items: list[dict[str, Any]] = []
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError:
            continue
        for k in ("uploader", "channel"):
            if is_valid_uploader_name(obj.get(k)):
                uploader_name = str(obj[k]).strip()
                break
        vid = str(obj.get("id") or "").strip()
        bvid = vid if vid.startswith("BV") else ""
        webpage_url = str(obj.get("url") or obj.get("webpage_url") or "")
        if not bvid and webpage_url:
            m = re.search(r"(BV[0-9A-Za-z]+)", webpage_url)
            if m:
                bvid = m.group(1)
        if not bvid:
            continue
        title = strip_html_tags(obj.get("title") or "")
        if not title:
            continue
        thumb = obj.get("thumbnail") or ""
        if not thumb and isinstance(obj.get("thumbnails"), list) and obj["thumbnails"]:
            thumb = obj["thumbnails"][-1].get("url", "")
        thumb = normalize_cover_url(thumb)
        pub_date = normalize_publish_date(obj.get("upload_date"), obj.get("timestamp"))
        singer_ids, group_ids = classify_ktv_singer(title, bvid)
        items.append({
            "bvid": bvid,
            "uid": str(uid),
            "uploader": uploader_name,
            "title": title,
            "cover": thumb,
            "url": f"https://www.bilibili.com/video/{bvid}/",
            "views": int(obj.get("view_count") or 0),
            "duration": parse_duration_any(obj.get("duration")),
            "publishDate": pub_date,
            "singerIds": singer_ids,
            "groupIds": group_ids,
        })
    if not items:
        return False, uploader_name, []
    return True, uploader_name, items


def merge_record(prev: dict[str, Any] | None, new: dict[str, Any]) -> dict[str, Any]:
    """字段只富不贫合并：严禁跨 bvid 覆盖字段，绝不用残缺/风控字段覆盖已有正常值。"""
    if not prev:
        return {k: v for k, v in new.items() if not str(k).startswith("_")}
    prev_bvid = str(prev.get("bvid") or "").strip()
    new_bvid = str(new.get("bvid") or "").strip()
    if prev_bvid and new_bvid and prev_bvid != new_bvid:
        return {k: v for k, v in prev.items() if not str(k).startswith("_")}
    col_ctx = str(new.get("_collection") or prev.get("_collection") or "")
    merged = {k: v for k, v in prev.items() if not str(k).startswith("_")}
    for field, val in new.items():
        if str(field).startswith("_") or val in ("", None, 0, []):
            continue
        if field == "uploader" and not is_valid_uploader_name(val) and is_valid_uploader_name(prev.get("uploader")):
            continue
        if field == "cover" and not str(val).startswith("https://") and str(prev.get("cover") or "").startswith("https://"):
            continue
        if field == "publishDate" and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(val)):
            continue
        merged[field] = val
    # 始终用最新规则重算歌手标注（必要时用合集名兜底）
    singer_ids, group_ids = classify_ktv_singer(merged.get("title", ""), merged.get("bvid", ""), context_text=col_ctx)
    if not singer_ids and not group_ids:
        singer_ids = list(prev.get("singerIds") or new.get("singerIds") or [])
        group_ids = list(prev.get("groupIds") or new.get("groupIds") or [])
    merged["singerIds"] = singer_ids
    merged["groupIds"] = group_ids
    return merged


def extract_clean_song_query_title(song: dict[str, Any]) -> str:
    """从 YouTube 标题提取干净的核心曲名，供 B 站精准检索。"""
    raw = str(song.get("ytTitle") or "").strip()
    if raw and len(raw) >= 2 and not raw.startswith("http"):
        base = raw
    else:
        base = str(song.get("title") or "").strip()
    # 去掉常见方括号装饰标签
    base = re.sub(r"【[^】]*】|\[[^\]]*\]", " ", base)
    # 去掉圆括号里的 official/mv/cover/ver 等
    base = re.sub(r"[（(][^）)]*(?:official|mv|cover|original|ver\.?|short|anime|music\s*video|歌ってみた|ホロライブ|hololive|prod\.?)[^）)]*[）)]", " ", base, flags=re.I)
    # 去掉 " / 歌手名" 或 " - 歌手名" 尾部
    parts = [p.strip() for p in re.split(r"\s*[/／|｜]\s*", base) if p.strip()]
    if len(parts) >= 2:
        # 优先选不含明显歌手/hololive字样的那段
        non_singer = [p for p in parts if not re.search(r"hololive|ホロライブ|suisei|星街|marine|宝鐘|gura|calliope|mori|pekora|miko|さくら|fubuki|白上|aqua|湊|towa|常闇|watame|角巻|kanata|天音|chloe|沙花叉|kobo|moona|baelz|kanade|音乃瀬|okayu|猫又|korone|戌神|azki|sora|ときの", p, flags=re.I)]
        base = non_singer[0] if non_singer else parts[0]
    base = re.sub(r"\s*-\s*(?:Mori Calliope|Gawr Gura|Hoshimachi Suisei|Houshou Marine|Takanashi Kiara|Hakos Baelz|Kobo Kanaeru|Moona Hoshinova|Sakura Miko|Usada Pekora|hololive.*|Official.*)$", "", base, flags=re.I)
    base = re.sub(r"^['\"「『“]+|['\"」』”]+$", "", base.strip())
    base = re.sub(r"\s+", " ", base).strip()
    return base[:40]


def member_search_alias(member_id: str, members_by_id: dict[str, dict[str, Any]]) -> str:
    """为成员选取 B 站最常用的检索艺名。"""
    prefer = {
        "Hoshimachi Suisei": "星街すいせい",
        "Houshou Marine": "宝鐘マリン",
        "Sakura Miko": "さくらみこ",
        "Shirakami Fubuki": "白上フブキ",
        "Minato Aqua": "湊あくあ",
        "Usada Pekora": "兎田ぺこら",
        "Tokoyami Towa": "常闇トワ",
        "Tsunomaki Watame": "角巻わため",
        "Amane Kanata": "天音かなた",
        "Nekomata Okayu": "猫又おかゆ",
        "Inugami Korone": "戌神ころね",
        "Ookami Mio": "大神ミオ",
        "Oozora Subaru": "大空スバル",
        "Nakiri Ayame": "百鬼あやめ",
        "Murasaki Shion": "紫咲シオン",
        "Sakamata Chloe": "沙花叉クロヱ",
        "Takane Lui": "鷹嶺ルイ",
        "La+ Darknesss": "ラプラス",
        "Hakui Koyori": "博衣こより",
        "Kazama Iroha": "風真いろは",
        "Tokino Sora": "ときのそら",
        "Otonose Kanade": "音乃瀬奏",
        "Todoroki Hajime": "轟はじめ",
        "Mori Calliope": "Mori Calliope",
        "Gawr Gura": "Gawr Gura",
        "Takanashi Kiara": "Takanashi Kiara",
        "Hakos Baelz": "Hakos Baelz",
        "Kobo Kanaeru": "Kobo Kanaeru",
        "Moona Hoshinova": "Moona Hoshinova",
        "IRyS": "IRyS",
        "AZKi": "AZKi",
        "FUWAMOCO": "FUWAMOCO",
        "Nerissa Ravencroft": "Nerissa",
        "Nanashi Mumei": "Mumei",
    }
    if member_id in prefer:
        return prefer[member_id]
    m = members_by_id.get(member_id) or {}
    return str(m.get("zhName") or m.get("name") or member_id)


def normalize_match_str(text: str) -> str:
    s = unicodedata.normalize("NFKC", text or "").lower()
    return re.sub(r"[\s\-_/／・♡♥☆!！?？「」『』()（）\[\]【】\"'.,:~～|]+", "", s)


def candidate_from_search_item(raw: dict[str, Any]) -> dict[str, Any] | None:
    bvid = str(raw.get("bvid") or "").strip()
    if not bvid.startswith("BV"):
        return None
    title = strip_html_tags(raw.get("title") or "")
    tag_text = strip_html_tags(raw.get("tag") or "")
    author = str(raw.get("author") or "").strip()
    uid = str(raw.get("mid") or "").strip()
    cover = normalize_cover_url(raw.get("pic") or "")
    pub_date = normalize_publish_date(None, raw.get("pubdate"))
    dur = parse_duration_any(raw.get("duration"))
    views = int(raw.get("play") or 0) if str(raw.get("play") or "").isdigit() else 0

    if not title or not is_valid_uploader_name(author) or not uid or not cover or not pub_date:
        return None
    if dur and (dur < 45 or dur > 900):
        return None

    combined = f"{title} {tag_text}"
    if not KTV_POSITIVE_RE.search(combined):
        return None
    if KTV_EXCLUDE_RE.search(title):
        return None
    if NON_HOLO_RE.search(title):
        return None

    singer_ids, group_ids = classify_ktv_singer(title, bvid)
    return {
        "bvid": bvid,
        "uid": uid,
        "uploader": author,
        "title": title,
        "cover": cover,
        "url": f"https://www.bilibili.com/video/{bvid}/",
        "views": views,
        "duration": dur,
        "publishDate": pub_date,
        "singerIds": singer_ids,
        "groupIds": group_ids,
        "_tag": tag_text,
    }


def discover_broad_ktv_videos(
    client: BiliClient,
    existing_by_bvid: dict[str, dict[str, Any]],
    gap_min_views: int = 5_000_000,
    gap_limit: int = 120,
    tag_pages: int = 2,
) -> tuple[bool, list[dict[str, Any]]]:
    """返回是否取得有效搜索页和新增视频。正常的空结果也算一次成功。
    扩大范围在 B 站全站搜索 Hololive KTV / ニコカラ / 字幕视频：
    1. 按 KTV / ニコカラ / 练歌 标签宽泛搜 Hololive；
    2. 针对排行榜高播放缺口曲（views >= gap_min_views 且尚无同版 KTV）逐首精准检索。
    """
    search_ok = False
    discovered: dict[str, dict[str, Any]] = {}

    # 通道 A：KTV / ニコカラ / 字幕 标签宽泛检索
    tag_queries = [
        "hololive ニコカラ",
        "hololive KTV",
        "ホロライブ ニコカラ",
        "ホロライブ KTV",
        "hololive 卡拉OK",
        "hololive 纯K",
        "hololive 练歌 字幕",
        "hololive 罗马音 字幕",
        "結城さくな カラオケ",
        "雨海ルカ KTV",
    ]
    print(f"\n[全站扩展 1/2] 正在检索 B 站 KTV / ニコカラ 标签（{len(tag_queries)} 组关键词）...", flush=True)
    tag_rate_limited = 0
    for q in tag_queries:
        for page in range(1, tag_pages + 1):
            code, res = client.search_videos(q, page=page, page_size=25, order="totalrank")
            if code != 0:
                tag_rate_limited += 1
                if tag_rate_limited >= 3:
                    print("  [警告] 通道 A（标签检索）疑似触发风控限流，结束通道 A 并继续通道 B。", flush=True)
                    break
                time.sleep(2.5)
                continue
            search_ok = True
            for raw in res:
                cand = candidate_from_search_item(raw)
                if not cand:
                    continue
                # 宽泛搜必须明确命中至少 1 位 Hololive 成员或组合
                if not cand["singerIds"] and not cand["groupIds"]:
                    continue
                bvid = cand["bvid"]
                if bvid not in existing_by_bvid and bvid not in discovered:
                    cand.pop("_tag", None)
                    discovered[bvid] = cand
        if tag_rate_limited >= 3:
            break
    print(f"  -> 标签检索新发现合格 Hololive KTV 视频：{len(discovered)} 条", flush=True)

    # 通道 B：针对排行榜高播放缺口曲定向检索（独立风控计数器，不受通道 A 影响）
    songs_path = ROOT_DIR / "data" / "songs.json"
    if not songs_path.exists():
        return search_ok, list(discovered.values())

    scripts_dir = str(ROOT_DIR / "scripts")
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import build_ktv_coverage  # noqa: E402

    songs_data = json.loads(songs_path.read_text(encoding="utf-8"))
    members_by_id = {m["id"]: m for m in songs_data.get("members", [])}
    cov_payload, _ = build_ktv_coverage.build_coverage(ROOT_DIR)
    by_song = cov_payload.get("bySong") or {}

    gap_songs = []
    for s in songs_data.get("songs", []):
        if int(s.get("views") or 0) < gap_min_views:
            continue
        info = by_song.get(s["id"])
        if info and info.get("exact"):
            continue
        gap_songs.append(s)
    gap_songs.sort(key=lambda x: -int(x.get("views") or 0))
    gap_songs = gap_songs[:gap_limit]

    print(
        f"[全站扩展 2/2] 正在为排行榜高播放缺口曲（>= {gap_min_views:,}，前 {len(gap_songs)} 首）精准搜索 B 站 KTV 字幕...",
        flush=True,
    )
    matched_songs = 0
    added_for_gaps = 0
    gap_rate_limited = 0
    for idx, song in enumerate(gap_songs, 1):
        core_title = extract_clean_song_query_title(song)
        if len(core_title) < 2:
            continue
        norm_core = normalize_match_str(core_title)
        if len(norm_core) < 2:
            continue
        song_members = song.get("members") or []
        lead_mid = song.get("soloMember") or (song_members[0] if song_members else "")
        lead_alias = member_search_alias(lead_mid, members_by_id) if lead_mid else "hololive"

        queries = [
            f"{lead_alias} {core_title} ニコカラ",
            f"{lead_alias} {core_title} KTV",
        ]
        # 高播放 10M+ 额外多试一次“字幕/纯K”
        if int(song.get("views") or 0) >= 10_000_000:
            queries.append(f"{core_title} {lead_alias} 字幕")

        best_cands: list[tuple[int, dict[str, Any]]] = []
        seen_q_bvids: set[str] = set()
        for q in queries:
            code, res = client.search_videos(q, page=1, page_size=12, order="totalrank")
            if code != 0:
                gap_rate_limited += 1
                if gap_rate_limited >= 5:
                    print("  [警告] 通道 B（缺口曲检索）触发频控，提前结束定向检索，保留已抓成果。", flush=True)
                    return search_ok, list(discovered.values())
                time.sleep(2.5)
                continue
            search_ok = True
            for raw in res:
                cand = candidate_from_search_item(raw)
                if not cand or cand["bvid"] in seen_q_bvids:
                    continue
                seen_q_bvids.add(cand["bvid"])
                norm_cand_title = normalize_match_str(cand["title"])
                # 1. 核心歌名必须匹配（或至少匹配 4+ 字符前缀/子串）
                title_ok = norm_core in norm_cand_title or (len(norm_core) >= 6 and norm_core[:6] in norm_cand_title)
                if not title_ok:
                    continue
                # 2. 演唱者必须匹配该 Hololive 成员/组合（防止收到原唱/其他歌手版本冒充同版）
                song_member_set = set(song_members)
                cand_singer_set = set(cand["singerIds"])
                if song_member_set:
                    if not (song_member_set & cand_singer_set):
                        # 若标题含 hololive 且是团体曲允许放宽，否则必须命中至少一位演唱者
                        if not (song.get("isCollab") and (cand["groupIds"] or HOLO_BROAD_RE.search(cand["title"]))):
                            continue
                else:
                    if not cand["groupIds"] and not HOLO_BROAD_RE.search(cand["title"]):
                        continue

                # 评分：优先 ニコカラ/KTV/纯K/on vocal/off vocal + 播放量高
                score = min(cand["views"], 500_000) // 1000
                tl = cand["title"].lower()
                if "ニコカラ" in tl or "ktv" in tl or "纯k" in tl or "卡拉ok" in tl:
                    score += 300
                if "on vocal" in tl or "off vocal" in tl or "伴奏" in tl:
                    score += 180
                if "罗马音" in tl or "假名" in tl or "中日" in tl:
                    score += 120
                best_cands.append((score, cand))

        if best_cands:
            best_cands.sort(key=lambda x: (-x[0], -x[1]["views"]))
            picked = 0
            for _sc, cand in best_cands[:2]:
                bvid = cand["bvid"]
                if bvid not in existing_by_bvid and bvid not in discovered:
                    cand.pop("_tag", None)
                    discovered[bvid] = cand
                    added_for_gaps += 1
                    picked += 1
            if picked:
                matched_songs += 1
        if idx % 20 == 0 or idx == len(gap_songs):
            print(
                f"  -> 缺口检索进度 {idx}/{len(gap_songs)} | 已补齐曲目 {matched_songs} 首 | 新入库视频 {added_for_gaps} 条",
                flush=True,
            )

    return search_ok, list(discovered.values())


def validate_payload_or_raise(videos_out: list[dict[str, Any]], old_count: int, allow_shrink: bool = False) -> None:
    if not allow_shrink and len(videos_out) < old_count:
        raise RuntimeError(f"熔断中止：新视频数 {len(videos_out)} 低于历史基线 {old_count}！")
    bad_title = sum(1 for v in videos_out if not str(v.get("title") or "").strip())
    bad_date = sum(1 for v in videos_out if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(v.get("publishDate") or "")))
    http_cover = sum(1 for v in videos_out if str(v.get("cover") or "").startswith("http://"))
    no_cover = sum(1 for v in videos_out if not str(v.get("cover") or "").startswith("https://"))
    bad_up = sum(1 for v in videos_out if not is_valid_uploader_name(v.get("uploader")))
    if any((bad_title, bad_date, http_cover, no_cover, bad_up)):
        raise RuntimeError(
            f"熔断中止：数据质量校验未通过 (bad_title={bad_title}, bad_date={bad_date}, "
            f"http_cover={http_cover}, no_cover={no_cover}, bad_uploader={bad_up})"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="安全抓取 B 站 Hololive KTV 字幕视频（防风控防覆盖 + 全站扩展发现）")
    parser.add_argument("--all", action="store_true", help="向后兼容旧版参数（已默认启用安全过滤，不再收录非 Hololive 杂项）")
    parser.add_argument("--cookies", default=None, help="指定 Netscape 格式 cookies.txt 路径")
    parser.add_argument("--cookies-from-browser", default=None, help="yt-dlp 回退时读取浏览器 Cookie")
    parser.add_argument("--limit", type=int, default=0, help="单个空间最多抓取条数（0 表示不限，全量抓取）")
    parser.add_argument("--timeout", type=int, default=180, help="yt-dlp 单 UP 回退超时秒数（默认 180）")
    parser.add_argument("--skip-spaces", action="store_true", help="跳过固定/信任 UP 主空间抓取（仅跑全站扩展或校验重算）")
    parser.add_argument("--discover-top", action="store_true", help="启用 B 站全站 KTV 标签 + 高播放排行榜缺口曲扩展搜索")
    parser.add_argument("--gap-min-views", type=int, default=5_000_000, help="定向检索缺口曲的最低 YouTube 播放量阈值（默认 5,000,000）")
    parser.add_argument("--gap-limit", type=int, default=120, help="最多定向检索前 N 首高播放缺口曲（默认 120）")
    parser.add_argument("--tag-pages", type=int, default=2, help="每组 KTV 标签关键词抓取页数（默认 2）")
    parser.add_argument("--allow-shrink", action="store_true", help="显式允许条数减少（默认禁止缩水熔断）")
    args = parser.parse_args()

    out_path = ROOT_DIR / "assets" / "ktv_videos.js"
    old_updated, old_names, old_videos = load_existing_ktv_data(out_path)
    print(f"已加载历史 KTV 基线：{len(old_videos)} 条有效视频（原时间戳 {old_updated or '无'}）", flush=True)

    space_targets = build_space_targets(ROOT_DIR)
    offline = args.skip_spaces and not args.discover_top
    if offline:
        if not old_videos:
            raise ValueError("离线重算需要已有 assets/ktv_videos.js")
    else:
        cookies_file = args.cookies
        if not cookies_file and not args.cookies_from_browser:
            for cand in COOKIE_CANDIDATES:
                p = ROOT_DIR / cand
                if p.exists():
                    cookies_file = str(p)
                    print(f"已检测到本地 Cookie 文件：{p.name}", flush=True)
                    break
        client = BiliClient(cookie_header=load_bili_cookie_header(cookies_file))

    merged_by_bvid: dict[str, dict[str, Any]] = {}
    for v in old_videos:
        merged_by_bvid[v["bvid"]] = v

    space_ok = False
    space_audit_rows: list[dict[str, Any]] = []
    if not args.skip_spaces:
        for idx, entry in enumerate(space_targets):
            if idx > 0:
                time.sleep(1.2)
            uid = entry["uid"]
            known_name = old_names.get(uid, "")
            nav_total = client.fetch_space_video_count(uid)
            print(
                f"正在安全扫描空间 UID {uid}（{known_name or '未知'}，B站总投稿 {nav_total if nav_total is not None else '?'}）...",
                flush=True,
            )

            # 通道 1：Wbi 空间分页接口（支持退避重试与完整度判定）
            wbi_ok, wbi_complete, wbi_name, wbi_items, page_total = client.fetch_space_videos(uid, limit=args.limit)
            up_name = wbi_name if is_valid_uploader_name(wbi_name) else (known_name or f"UID {uid}")
            expected_total = nav_total if nav_total is not None else page_total

            # 通道 2：低风控空间合集 / 视频系列通道（零 Wbi / 零 412，与通道 1 按 bvid 交叉补漏）
            col_ok, col_cnt, col_name, col_items = client.fetch_space_collections(uid, fallback_uploader=up_name)
            if is_valid_uploader_name(col_name) and not is_valid_uploader_name(up_name):
                up_name = col_name

            combined_map: dict[str, dict[str, Any]] = {}
            for rec in (*wbi_items, *col_items):
                bv = rec["bvid"]
                if bv in combined_map:
                    prev_col = combined_map[bv].get("_collection") or rec.get("_collection") or ""
                    merged_rec = merge_record(combined_map[bv], rec)
                    if prev_col:
                        merged_rec["_collection"] = prev_col
                    combined_map[bv] = merged_rec
                else:
                    combined_map[bv] = dict(rec)

            # 通道 3：当 Wbi 未完整拉完且合并条数仍低于总投稿数时，使用 yt-dlp 回退补漏
            yt_ok = False
            yt_items: list[dict[str, Any]] = []
            need_ytdlp = (not wbi_ok or not wbi_complete) and (
                not col_ok or expected_total is None or len(combined_map) < expected_total
            )
            if need_ytdlp:
                print(
                    f"  Wbi 空间接口受限或未翻完（wbi={len(wbi_items)}, col={len(col_items)}, total={expected_total or '?'}），尝试 yt-dlp 回退...",
                    flush=True,
                )
                yt_ok, yt_name, yt_items = fetch_uid_via_ytdlp(
                    uid, cookies_file, args.cookies_from_browser, args.limit, args.timeout
                )
                if is_valid_uploader_name(yt_name) and not is_valid_uploader_name(up_name):
                    up_name = yt_name
                for rec in yt_items:
                    bv = rec["bvid"]
                    if bv in combined_map:
                        prev_col = combined_map[bv].get("_collection") or ""
                        merged_rec = merge_record(combined_map[bv], rec)
                        if prev_col:
                            merged_rec["_collection"] = prev_col
                        combined_map[bv] = merged_rec
                    else:
                        combined_map[bv] = dict(rec)

            items = list(combined_map.values())
            if not items:
                print(f"  [保护生效] UID {uid} 三通道均未获取到有效列表，已完整保留历史数据。", flush=True)
                space_audit_rows.append({
                    "uid": uid,
                    "name": up_name,
                    "nav_total": expected_total,
                    "wbi": len(wbi_items),
                    "col": len(col_items),
                    "merged": 0,
                    "in_db": sum(1 for v in merged_by_bvid.values() if str(v.get("uid")) == uid),
                    "status": "FAILED_KEEP_OLD",
                })
                continue

            space_ok = True
            if not is_valid_uploader_name(up_name) and uid in old_names:
                up_name = old_names[uid]
            added_cnt = 0
            enriched_cnt = 0
            skipped_incomplete = 0
            skipped_non_holo = 0

            for item in items:
                if not is_valid_uploader_name(item.get("uploader")) and is_valid_uploader_name(up_name):
                    item["uploader"] = up_name
                bvid = item["bvid"]
                prev = merged_by_bvid.get(bvid)
                if prev:
                    merged = merge_record(prev, item)
                    core_fields = ("title", "cover", "publishDate", "uploader", "views", "duration", "singerIds", "groupIds")
                    if any(merged.get(f) != prev.get(f) for f in core_fields):
                        merged_by_bvid[bvid] = merged
                        enriched_cnt += 1
                    continue

                if not is_holo_relevant_for_space(item, require_ktv=bool(entry.get("requireKtv"))):
                    skipped_non_holo += 1
                    continue

                clean_item = {k: v for k, v in item.items() if not str(k).startswith("_")}
                if not is_complete_item(clean_item):
                    detail = client.fetch_video_detail(bvid)
                    if detail:
                        clean_item = merge_record(item, detail)
                if not is_complete_item(clean_item):
                    skipped_incomplete += 1
                    continue

                merged_by_bvid[bvid] = clean_item
                added_cnt += 1

            status = (
                "FULL"
                if (wbi_complete or (expected_total is not None and len(items) >= expected_total))
                else ("COLLECTIONS_ONLY" if (col_items and not wbi_items and not yt_items) else "PARTIAL")
            )
            in_db_cnt = sum(1 for v in merged_by_bvid.values() if str(v.get("uid")) == uid)
            space_audit_rows.append({
                "uid": uid,
                "name": up_name,
                "nav_total": expected_total,
                "wbi": len(wbi_items),
                "col": len(col_items),
                "merged": len(items),
                "in_db": in_db_cnt,
                "status": status,
            })
            print(
                f"  -> {up_name} [{status}]: Wbi={len(wbi_items)} / 合集({col_cnt})={len(col_items)} / "
                f"yt-dlp={len(yt_items)} / 去重={len(items)} | 新增 {added_cnt} | 更新 {enriched_cnt} | "
                f"过滤非Holo {skipped_non_holo} | 丢弃半残 {skipped_incomplete}",
                flush=True,
            )

        if space_audit_rows:
            print("\n[空间抓取完整度对账]", flush=True)
            for row in space_audit_rows:
                tot_s = str(row["nav_total"]) if row["nav_total"] is not None else "?"
                print(
                    f"  UID {row['uid']:<10} {row['name']:<14} | 总投稿={tot_s:<4} | "
                    f"Wbi={row['wbi']:<3} 合集={row['col']:<3} 合并={row['merged']:<3} | "
                    f"入库={row['in_db']:<3} | 状态={row['status']}",
                    flush=True,
                )

    search_ok = False
    if args.discover_top:
        search_ok, extra_items = discover_broad_ktv_videos(
            client=client,
            existing_by_bvid=merged_by_bvid,
            gap_min_views=args.gap_min_views,
            gap_limit=args.gap_limit,
            tag_pages=args.tag_pages,
        )
        added_extra = 0
        for item in extra_items:
            bvid = item["bvid"]
            if bvid in merged_by_bvid:
                continue
            if not is_complete_item(item):
                detail = client.fetch_video_detail(bvid)
                if detail:
                    item = merge_record(item, detail)
            if not is_complete_item(item):
                continue
            merged_by_bvid[bvid] = item
            added_extra += 1
        print(f"[全站扩展完成] 本次通过全站 KTV / 热门缺口新增：{added_extra} 条（均已附上真实 UP 主来源）", flush=True)

    if not offline and not (space_ok or search_ok):
        raise SystemExit("B 站同步失败，未取得有效投稿或搜索列表。历史文件未改动，请稍后重试。")

    # 汇总所有视频并按规范排序（全部转为 str 比较，彻底杜绝 TypeError）
    videos_out = sorted(
        merged_by_bvid.values(),
        key=lambda x: (str(x.get("publishDate") or ""), int(x.get("views") or 0), str(x.get("bvid") or "")),
        reverse=True,
    )

    # 汇总所有来源 UP 主列表（固定 5 位置顶，其余按贡献视频数降序）
    up_counts: dict[str, int] = {}
    up_name_map: dict[str, str] = dict(old_names)
    for v in videos_out:
        uid = str(v.get("uid") or "").strip()
        if not uid:
            continue
        up_counts[uid] = up_counts.get(uid, 0) + 1
        if is_valid_uploader_name(v.get("uploader")):
            up_name_map[uid] = str(v["uploader"]).strip()

    pinned_uids = {e["uid"] for e in space_targets}
    uploaders_out: list[dict[str, Any]] = []
    for e in space_targets:
        uid = e["uid"]
        uploaders_out.append({
            "uid": uid,
            "name": up_name_map.get(uid) or f"UID {uid}",
            "isOwner": bool(e["isOwner"]),
            "spaceUrl": f"https://space.bilibili.com/{uid}",
        })
    extra_uids = sorted(
        [uid for uid in up_counts if uid not in pinned_uids],
        key=lambda u: (-up_counts[u], u),
    )
    for uid in extra_uids:
        uploaders_out.append({
            "uid": uid,
            "name": up_name_map.get(uid) or f"UID {uid}",
            "isOwner": False,
            "spaceUrl": f"https://space.bilibili.com/{uid}",
        })

    # 写盘前四重熔断校验（原始记录严禁缩水）
    if not videos_out:
        raise ValueError("本次未获取到有效 KTV 视频")
    validate_payload_or_raise(videos_out, len(old_videos), allow_shrink=args.allow_shrink)

    result = ktv_audit.run_full_audit(
        ROOT_DIR, fetched={"uploaders": uploaders_out, "videos": videos_out}, include_candidates=False
    )
    if not result["changed_files"]:
        print(f"内容无实质变更（维持 {len(videos_out)} 条，正式展示 {result['published']} 条），已跳过写盘。", flush=True)
        return

    stats = result["coverage_summary"]["tiers"]["all"]
    qs = result["queue_summary"]
    print(
        f"已更新 {', '.join(result['changed_files'])}。原始保留 {len(videos_out)} 条 | "
        f"正式展示 {result['published']} 条 | 待审 {result['pending']} 条 | 已剔除 {result['rejected']} 条。"
        f"同版命中 {stats['exact']}/{stats['total']}，填补空白 {qs['missing_gap_pending']} 条，"
        f"{qs['uploader_groups']} 个 UP 分组。",
        flush=True,
    )


if __name__ == "__main__":
    main()
