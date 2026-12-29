"""Wiki 页面和视频元数据请求。网络重试留在这里，响应字段由解析器读取。"""
from __future__ import annotations

import gzip
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from . import youtube_parse

WIKI_API = "https://hololive.wiki/w/api.php"


class WikiUnavailableError(RuntimeError):
    """hololive.wiki 被拦截（如 Cloudflare 403）或网络不可达时抛出，供上层触发降级。"""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)
YT_CLIENT_CTX: dict[str, Any] = {
    "client": {
        "clientName": "WEB",
        "clientVersion": "2.20260401.01.00",
        "hl": "ja",
        "gl": "JP",
    }
}


def detect_windows_proxy() -> str | None:
    """在 Windows 下自动读取系统代理（若已开启），方便无配置直连 YouTube。"""
    if os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY"):
        return os.environ.get("HTTPS_PROXY") or os.environ.get("HTTP_PROXY")
    if sys.platform != "win32":
        return None
    try:
        import winreg

        key = winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Internet Settings",
        )
        enabled, _ = winreg.QueryValueEx(key, "ProxyEnable")
        server, _ = winreg.QueryValueEx(key, "ProxyServer")
        winreg.CloseKey(key)
        if enabled and server:
            server = str(server).strip()
            if "=" in server:
                # 形如 http=...;https=...
                parts = dict(p.split("=", 1) for p in server.split(";") if "=" in p)
                server = parts.get("https") or parts.get("http") or ""
            if server and not server.startswith("http"):
                server = f"http://{server}"
            return server or None
    except Exception:
        return None
    return None


PROXY_URL = detect_windows_proxy()


def build_opener(use_proxy: bool = True) -> urllib.request.OpenerDirector:
    if use_proxy and PROXY_URL:
        handler = urllib.request.ProxyHandler({"http": PROXY_URL, "https": PROXY_URL})
        return urllib.request.build_opener(handler)
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


YT_OPENER = build_opener(use_proxy=True)
DIRECT_OPENER = build_opener(use_proxy=False)


def wiki_api_query(params: dict[str, str]) -> dict[str, Any]:
    full_params = {"format": "json", **params}
    url = f"{WIKI_API}?{urllib.parse.urlencode(full_params)}"
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/json,text/plain,*/*",
        "Accept-Language": "en-US,en;q=0.9",
    }
    last_status: int | None = None
    last_err = ""
    for opener in (DIRECT_OPENER, YT_OPENER):
        try:
            req = urllib.request.Request(url, headers=headers)
            with opener.open(req, timeout=20) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            last_status = e.code
            last_err = f"HTTP {e.code}"
            if e.code not in (403, 429, 500, 502, 503, 504):
                raise WikiUnavailableError(f"hololive.wiki 请求失败（HTTP {e.code}）", status_code=e.code) from e
        except Exception as e:
            last_err = str(e)

    # 两个 opener 都失败后沿用 Node 18+ 的 fetch。
    node_code = (
        "const url = process.argv[1];"
        "fetch(url, {headers:{'User-Agent': process.argv[2], 'Accept':'application/json'}})"
        ".then(async r => { if(!r.ok) throw new Error('HTTP '+r.status); process.stdout.write(await r.text()); })"
        ".catch(e => { console.error(e.message); process.exit(1); });"
    )
    try:
        res = subprocess.run(
            ["node", "-e", node_code, url, USER_AGENT],
            capture_output=True,
            text=True,
            encoding="utf-8",
            timeout=30,
            check=True,
        )
        return json.loads(res.stdout)
    except subprocess.CalledProcessError as e:
        detail = (e.stderr or e.stdout or "").strip() or last_err or f"exit {e.returncode}"
        status = last_status
        if "HTTP 403" in detail:
            status = 403
        raise WikiUnavailableError(
            f"hololive.wiki 不可访问（{detail}）",
            status_code=status,
        ) from e
    except Exception as e:
        detail = str(e) or last_err or "unknown error"
        raise WikiUnavailableError(
            f"hololive.wiki 不可访问（{detail}）",
            status_code=last_status,
        ) from e


def fetch_wiki_pages(titles: list[str]) -> dict[str, str]:
    """批量拉取 Wiki 页面原始 wikitext（支持自动重定向解析，每批最多 20 页避免 URL 过长）。"""
    result: dict[str, str] = {}
    batch_size = 20
    for i in range(0, len(titles), batch_size):
        batch = titles[i : i + batch_size]
        data = wiki_api_query(
            {
                "action": "query",
                "titles": "|".join(batch),
                "redirects": "1",
                "prop": "revisions",
                "rvprop": "content",
                "rvslots": "main",
            }
        )
        redirects = {
            r["from"]: r["to"] for r in data.get("query", {}).get("redirects", [])
        }
        pages_by_title: dict[str, str] = {}
        for p in data.get("query", {}).get("pages", {}).values():
            title = p.get("title", "")
            revs = p.get("revisions")
            if revs:
                content = revs[0].get("slots", {}).get("main", {}).get("*", "")
                pages_by_title[title] = content
        for req_title in batch:
            final_title = redirects.get(req_title, req_title)
            if final_title in pages_by_title:
                result[req_title] = pages_by_title[final_title]
                result[final_title] = pages_by_title[final_title]
        time.sleep(0.15)
    return result


def yt_innertube_post(
    endpoint: str,
    payload: dict[str, Any],
    accept_language: str = "ja,ja-JP;q=0.9",
    extra_headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """调用 YouTube InnerTube 公开 JSON 接口（gzip 压缩，默认锁定日文 Accept-Language）。"""
    url = f"https://www.youtube.com/youtubei/v1/{endpoint}?prettyPrint=false"
    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "Accept-Language": accept_language,
        "Accept-Encoding": "gzip",
    }
    if extra_headers:
        headers.update(extra_headers)
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    with YT_OPENER.open(req, timeout=14) as resp:
        raw_bytes = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip" or raw_bytes[:2] == b"\x1f\x8b":
            raw_bytes = gzip.decompress(raw_bytes)
        return json.loads(raw_bytes.decode("utf-8", errors="ignore"))


def fetch_youtube_title_ja_oembed(vid: str) -> tuple[bool, str, str]:
    url = f"https://www.youtube.com/oembed?url=https://www.youtube.com/watch?v={urllib.parse.quote(vid)}&format=json"
    headers = {
        "User-Agent": USER_AGENT,
        "Accept-Language": "ja,ja-JP;q=0.9",
        "Accept-Encoding": "gzip",
    }
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers=headers)
            with YT_OPENER.open(req, timeout=10) as resp:
                raw = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
                    raw = gzip.decompress(raw)
                obj = json.loads(raw.decode("utf-8", errors="ignore"))
                title = str(obj.get("title") or "").strip()
                author = str(obj.get("author_name") or "").strip()
                if title:
                    return True, title, author
                return False, "", ""
        except urllib.error.HTTPError as e:
            if e.code in (401, 404):
                return False, "", f"HTTP {e.code}"
            time.sleep(0.8 * (attempt + 1))
        except Exception:
            time.sleep(0.5 * (attempt + 1))
    return False, "", "oembed_failed"


def fetch_youtube_desc_aliases_via_next(vid: str, title_ja: str = "", title_en: str = "") -> tuple[bool, str, list[str]]:
    clients = [
        (
            "MWEB",
            {"client": {"clientName": "MWEB", "clientVersion": "2.20260401.01.00", "hl": "ja", "gl": "JP"}},
            {"Origin": "https://m.youtube.com", "Referer": f"https://m.youtube.com/watch?v={vid}"},
        ),
        (
            "WEB",
            YT_CLIENT_CTX,
            {"Origin": "https://www.youtube.com", "Referer": f"https://www.youtube.com/watch?v={vid}"},
        ),
    ]
    for attempt, (cname, ctx, extra_h) in enumerate(clients):
        try:
            data = yt_innertube_post("next", {"videoId": vid, "context": ctx}, extra_headers=extra_h)
            return youtube_parse.parse_description(data, title_ja, title_en, include_title=cname == "WEB")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                time.sleep(0.8 * (attempt + 1))
            else:
                time.sleep(0.4 * (attempt + 1))
        except Exception:
            time.sleep(0.4 * (attempt + 1))
    return False, "", []


def fetch_youtube_video_meta(vid: str, hint_duration: int = 0) -> dict[str, Any]:
    ctx = YT_CLIENT_CTX
    extra_h = {"Origin": "https://www.youtube.com", "Referer": f"https://www.youtube.com/watch?v={vid}"}
    last_err = ""
    for attempt in range(3):
        try:
            data = yt_innertube_post("next", {"videoId": vid, "context": ctx}, extra_headers=extra_h)
            return youtube_parse.parse_video_metadata(data, vid, hint_duration)
        except urllib.error.HTTPError as e:
            last_err = f"HTTP {e.code}"
            time.sleep(1.5 * (attempt + 1) if e.code in (403, 429) else 0.5 * (attempt + 1))
        except Exception as e:
            last_err = str(e)
            time.sleep(0.5 * (attempt + 1))
    return {"videoId": vid, "ok": False, "reason": last_err[:120]}


def fetch_video_duration_via_search(vid: str) -> tuple[int, int]:
    ctx = YT_CLIENT_CTX
    try:
        res = yt_innertube_post("search", {"query": vid, "context": ctx})
        hints: dict[str, dict[str, Any]] = {}
        youtube_parse.extract_browse_video_hints(res, hints)
        h = hints.get(vid) or {}
        return int(h.get("duration") or 0), int(h.get("views") or 0)
    except Exception:
        return 0, 0
