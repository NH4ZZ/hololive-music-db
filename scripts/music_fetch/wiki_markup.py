"""读取 MediaWiki 文本、链接、表格和模板，不判断歌曲归属。"""
from __future__ import annotations

import html
import re
from collections.abc import Iterator


def clean_wiki_text(text: str) -> str:
    """将 MediaWiki 标记清理为干净可读文本。"""
    if not text:
        return ""
    s = text
    s = re.sub(r"<!--.*?-->", "", s, flags=re.S)
    s = re.sub(r"<ref[^>]*>.*?</ref>", "", s, flags=re.S | re.I)
    s = re.sub(r"<ref[^/>]*/>", "", s, flags=re.I)
    s = re.sub(r"<nowiki>(.*?)</nowiki>", r"\1", s, flags=re.S | re.I)
    # 处理 {{ls|Title}} 或 {{lang|ja|...}}
    s = re.sub(r"\{\{ls\|([^|}]+)(?:\|[^}]*)?\}\}", r"\1", s, flags=re.I)
    s = re.sub(r"\{\{lang\|[^|]+\|([^}]+)\}\}", r"\1", s, flags=re.I)
    # 处理内部链接 [[Target|Label]] -> Label, [[Target]] -> Target
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]+)\]\]", r"\1", s)
    # 去掉外链保留标签 [https://... Label] -> Label
    s = re.sub(r"\[https?://[^\s\]]+\s+([^\]]+)\]", r"\1", s)
    s = re.sub(r"\[https?://[^\s\]]+\]", "", s)
    # 清理 HTML 标签（把 <br> 变空格）
    s = re.sub(r"<br\s*/?>", " ", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    # 去掉粗斜体
    s = s.replace("'''", "").replace("''", "")
    # 去掉残留模板与模板属性（如 {{ls|Title|style="color:;"}} 残留的 |style=...}}）
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = re.sub(r"\|style\s*=\s*\"?[^|}\n]*\"?", "", s, flags=re.I)
    s = s.replace("{{", "").replace("}}", "")
    s = html.unescape(s)
    s = re.sub(r"\s+", " ", s).strip(" |")
    return s


def extract_youtube_ids(text: str) -> list[str]:
    """从文本/wikitext 中提取所有合法的 11 位 YouTube 视频 ID（排除 playlist ID）。"""
    if not text:
        return []
    ids: list[str] = []
    patterns = [
        r"(?:https?://)?(?:www\.|m\.)?youtu\.be/([A-Za-z0-9_-]{11})(?=[?&#\s|\]\"'<,)]|$)",
        r"(?:https?://)?(?:www\.|m\.|music\.)?youtube\.com/watch\?(?:[^ \t\n\r\f\v\"'<>\]]*&)?v=([A-Za-z0-9_-]{11})",
        r"(?:https?://)?(?:www\.|m\.)?youtube\.com/shorts/([A-Za-z0-9_-]{11})",
        r"(?:https?://)?(?:www\.|m\.)?youtube\.com/embed/([A-Za-z0-9_-]{11})",
        r"<youtube[^>]*>\s*([A-Za-z0-9_-]{11})\s*</youtube>",
        r"\{\{YouTube\|(?:[^|}]*\|)?([A-Za-z0-9_-]{11})\b",
    ]
    seen: set[str] = set()
    for pat in patterns:
        for m in re.finditer(pat, text, flags=re.I):
            vid = m.group(1)
            if vid not in seen:
                seen.add(vid)
                ids.append(vid)
    return ids


def table_rows(section: str) -> Iterator[str]:
    for row in re.split(r"\n\|-[^\n]*\n", section)[1:]:
        yield row.split("|}", 1)[0]


def table_cells(row: str) -> list[str]:
    return [line[1:].strip() for line in row.splitlines() if line.startswith("|")]


_BRACES = re.compile(r"\{\{|\}\}")


def _template_end(text: str, start: int) -> int | None:
    depth = 0
    for match in _BRACES.finditer(text, start):
        depth += 1 if match[0] == "{{" else -1
        if depth == 0:
            return match.start()
    return None


def _arguments(inner: str) -> Iterator[str]:
    """只在模板与链接之外按竖线切分，保留参数里的原始标记。"""
    braces = brackets = start = 0
    for token in re.finditer(r"\{\{|\}\}|\[\[|\]\]|\|", inner):
        if token[0] == "{{":
            braces += 1
        elif token[0] == "}}":
            braces = max(0, braces - 1)
        elif token[0] == "[[":
            brackets += 1
        elif token[0] == "]]":
            brackets = max(0, brackets - 1)
        elif not braces and not brackets:
            yield inner[start:token.start()]
            start = token.end()
    yield inner[start:]


def iter_templates(wikitext: str, template_names: tuple[str, ...]) -> list[tuple[int, str, dict[str, str]]]:
    """依次返回模板的起始位置、名称和参数。"""
    results: list[tuple[int, str, dict[str, str]]] = []
    lower_names = {n.lower() for n in template_names}
    pattern = r"\{\{\s*(" + "|".join(re.escape(n) for n in template_names) + r")\b"
    for match in re.finditer(pattern, wikitext, flags=re.I):
        name = match[1].strip()
        if name.lower() not in lower_names:
            continue
        end = _template_end(wikitext, match.start())
        if end is None:
            continue
        params: dict[str, str] = {}
        position = 1
        for arg in _arguments(wikitext[match.end():end]):
            key, separator, value = arg.partition("=")
            if separator:
                params[key.strip().lower()] = value.strip()
            elif arg.strip():
                params[str(position)] = arg.strip()
                position += 1
        results.append((match.start(), name, params))
    return results


def member_sections(text: str) -> list[tuple[str, str]]:
    """个人页的每个小节截至下一条二至五级标题。"""
    headings = list(re.finditer(r"^={2,5}\s*([^=\n]+?)\s*={2,5}", text, flags=re.M))
    sections = []
    for index, heading in enumerate(headings):
        end = headings[index + 1].start() if index + 1 < len(headings) else len(text)
        sections.append((heading[1].strip().lower(), text[heading.end():end]))
    return sections
