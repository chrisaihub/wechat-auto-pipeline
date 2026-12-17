"""最小 Markdown 解析：只支持公众号需要的子集。

支持：一级标题(跳过，作文章标题)、二级/三级标题、无序/有序列表、引用、分隔线、段落、
**加粗**、`行内代码`、[文字](链接)。
"""
from __future__ import annotations

import html
import re
from typing import List

_INLINE_BOLD = re.compile(r"\*\*(.+?)\*\*")
_INLINE_CODE = re.compile(r"`([^`]+)`")
_INLINE_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")
_ORDERED = re.compile(r"^(\d+)[.、)]\s+(.*)$")
_UNORDERED = re.compile(r"^[-*+]\s+(.*)$")


def _inline(text: str) -> str:
    s = html.escape(text, quote=False)
    s = _INLINE_LINK.sub(r'<a href="\2">\1</a>', s)
    s = _INLINE_BOLD.sub(r"<strong>\1</strong>", s)
    s = _INLINE_CODE.sub(r"<code style=\"background:#f4f4f4;padding:1px 4px;"
                         r"border-radius:3px;font-size:92%;\">\1</code>", s)
    return s


def parse(markdown: str) -> List[dict]:
    """返回块列表：[{type, ...}]"""
    blocks: List[dict] = []
    buf: List[str] = []
    list_buf: List[str] = []
    list_kind: str | None = None
    quote_buf: List[str] = []

    def flush_para() -> None:
        nonlocal buf
        if buf:
            blocks.append({"type": "p", "text": " ".join(buf).strip()})
            buf = []

    def flush_list() -> None:
        nonlocal list_buf, list_kind
        if list_buf:
            blocks.append({"type": list_kind or "ul", "items": list_buf})
            list_buf, list_kind = [], None

    def flush_quote() -> None:
        nonlocal quote_buf
        if quote_buf:
            blocks.append({"type": "quote", "text": " ".join(quote_buf).strip()})
            quote_buf = []

    for raw in markdown.splitlines():
        line = raw.rstrip()
        stripped = line.strip()

        if not stripped:
            flush_para(); flush_list(); flush_quote()
            continue

        if stripped.startswith("# "):
            flush_para(); flush_list(); flush_quote()
            blocks.append({"type": "h1", "text": stripped[2:].strip()})
            continue

        if stripped.startswith("## "):
            flush_para(); flush_list(); flush_quote()
            blocks.append({"type": "h2", "text": stripped[3:].strip()})
            continue

        if stripped.startswith("### "):
            flush_para(); flush_list(); flush_quote()
            blocks.append({"type": "h3", "text": stripped[4:].strip()})
            continue

        if re.fullmatch(r"(-{3,}|\*{3,}|_{3,})", stripped):
            flush_para(); flush_list(); flush_quote()
            blocks.append({"type": "hr"})
            continue

        if stripped.startswith(">"):
            flush_para(); flush_list()
            quote_buf.append(stripped.lstrip(">").strip())
            continue

        m_ol = _ORDERED.match(stripped)
        if m_ol:
            flush_para(); flush_quote()
            if list_kind not in (None, "ol"):
                flush_list()
            list_kind = "ol"
            list_buf.append(m_ol.group(2).strip())
            continue

        m_ul = _UNORDERED.match(stripped)
        if m_ul:
            flush_para(); flush_quote()
            if list_kind not in (None, "ul"):
                flush_list()
            list_kind = "ul"
            list_buf.append(m_ul.group(1).strip())
            continue

        flush_list(); flush_quote()
        buf.append(stripped)

    flush_para(); flush_list(); flush_quote()
    return blocks


def blocks_to_html(blocks: List[dict], style: dict) -> str:
    p_s, h2_s, h3_s = style["p"], style["h2"], style["h3"]
    li_s, quote_s, hr_s, fig_s = style["li"], style["quote"], style["hr"], style["figure"]

    out: List[str] = []
    for b in blocks:
        t = b["type"]
        if t == "p":
            out.append(f'<p style="{p_s}">{_inline(b["text"])}</p>')
        elif t == "h1":
            # 一级标题交给公众号标题字段，正文不再重复出现
            continue
        elif t == "h2":
            out.append(f'<h2 style="{h2_s}">{_inline(b["text"])}</h2>')
        elif t == "h3":
            out.append(f'<h3 style="{h3_s}">{_inline(b["text"])}</h3>')
        elif t == "ul":
            items = "".join(f'<li style="{li_s}">{_inline(i)}</li>' for i in b["items"])
            out.append(f'<ul style="margin:0 0 18px 0;padding-left:22px;">{items}</ul>')
        elif t == "ol":
            items = "".join(f'<li style="{li_s}">{_inline(i)}</li>' for i in b["items"])
            out.append(f'<ol style="margin:0 0 18px 0;padding-left:22px;">{items}</ol>')
        elif t == "quote":
            out.append(f'<blockquote style="{quote_s}">{_inline(b["text"])}</blockquote>')
        elif t == "hr":
            out.append(f'<p style="{hr_s}"></p>')
        elif t == "figure":
            out.append(
                f'<p style="margin:22px 0;text-align:center;">'
                f'<img src="{b["src"]}" style="max-width:100%;border-radius:6px;" />'
                f'</p>'
                + (f'<p style="{fig_s}">{b["caption"]}</p>' if b.get("caption") else "")
            )
    return "\n".join(out)
