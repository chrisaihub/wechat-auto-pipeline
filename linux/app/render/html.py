"""Markdown → 公众号 HTML。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List

from ..config import Config
from ..log import get
from . import markdown as md

log = get("render")

# 与 Windows 分支 push 脚本保持一致的正文样式
STYLE = {
    "p": "font-size:16px;line-height:1.85;color:#3f3f3f;margin:0 0 18px 0;letter-spacing:0.4px;",
    "h2": ("font-size:19px;font-weight:700;color:#1a1a1a;margin:32px 0 14px 0;"
           "padding-left:10px;border-left:4px solid #c0392b;line-height:1.4;"),
    "h3": "font-size:17px;font-weight:700;color:#2c2c2c;margin:24px 0 12px 0;",
    "li": "font-size:16px;line-height:1.85;color:#3f3f3f;margin:0 0 8px 0;",
    "quote": ("margin:20px 0;padding:12px 16px;background:#f7f7f7;"
              "border-left:3px solid #d0d0d0;color:#666;font-size:15px;line-height:1.8;"),
    "hr": "border:none;border-top:1px dashed #dcdcdc;margin:28px 0;",
    "figure": "font-size:13px;color:#8c8c8c;text-align:center;margin:-12px 0 22px 0;",
}


@dataclass
class Rendered:
    html: str
    plain_length: int

    def to_dict(self) -> dict[str, Any]:
        return {"html": self.html, "plain_length": self.plain_length}


class Renderer:
    def __init__(self, config: Config):
        self.config = config

    def render(self, article_markdown: str,
               figures: List[dict[str, str]] | None = None) -> Rendered:
        """article_markdown 已去掉标题行，figures 为 [{src, caption}]。"""
        blocks = md.parse(article_markdown)
        figures = figures or []

        if self.config.get("render.intro_block", True):
            head = self._intro(blocks)
            if head:
                blocks.insert(0, {"type": "quote", "text": head})

        # 配图均匀插入：第一个小节之后开始，每 n 段插一张
        if figures:
            blocks = self._inject_figures(blocks, figures)

        html = md.blocks_to_html(blocks, STYLE)
        html = f'<section style="padding:0 2px;">{html}</section>'
        plain = "".join(b.get("text", "") for b in blocks if b["type"] == "p")
        log.info("渲染完成：%d 个块，%d 张配图，正文 %d 字",
                 len(blocks), len(figures), len(plain))
        return Rendered(html=html, plain_length=len(plain))

    @staticmethod
    def _intro(blocks: List[dict]) -> str:
        for b in blocks:
            if b["type"] == "p":
                text = b["text"]
                return text[:36] + "…" if len(text) > 38 else ""
        return ""

    @staticmethod
    def _inject_figures(blocks: List[dict], figures: List[dict[str, str]]) -> List[dict]:
        body_idx = [i for i, b in enumerate(blocks) if b["type"] in ("p", "h2", "ul", "ol")]
        if not body_idx:
            return blocks
        out = list(blocks)
        step = max(1, len(out) // (len(figures) + 1))
        offset = 0
        for n, fig in enumerate(figures, start=1):
            pos = min(len(out), step * n + offset)
            out.insert(pos + offset, {"type": "figure", **fig})
            offset += 1
        return out
