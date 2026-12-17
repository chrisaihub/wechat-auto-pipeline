"""配图工厂：封面 + 正文解释图，HTML 优先、Pillow 兜底。"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Tuple

from ..config import Config
from ..log import get
from . import pillow_cover, templates
from .html2img import RenderError, html_to_png, probe

log = get("image")


class ImageFactory:
    def __init__(self, config: Config, image_dir):
        self.config = config
        self.dir = Path(image_dir)
        self.dir.mkdir(parents=True, exist_ok=True)

        self.theme = dict(config.get("image.theme") or {})
        self.theme.setdefault("bg", "#ffffff")
        self.theme.setdefault("fg", "#1a1a1a")
        self.theme.setdefault("accent", "#c0392b")
        self.theme.setdefault("muted", "#8c8c8c")
        self.theme.setdefault("font_family", "Noto Sans CJK SC, sans-serif")

        self.engine = str(config.get("image.cover_engine", "html")).lower()
        self.chromium_bin = str(config.get("image.chromium_bin", "/usr/bin/chromium"))
        self.timeout = int(config.get("image.chromium_timeout", 60))
        self._html_ok = None

    def html_available(self) -> bool:
        if self._html_ok is not None:
            return self._html_ok
        info = probe(self.chromium_bin)
        self._html_ok = bool(info.get("ok"))
        if self._html_ok:
            log.info("chromium 可用：%s %s", info.get("path"), info.get("version"))
        else:
            log.warning("chromium 不可用，配图降级为 Pillow：%s", info.get("error"))
        return self._html_ok

    def make_cover(self, title: str, account: str, slug: str) -> Path:
        w = int(self.config.get("image.cover_width", 900))
        h = int(self.config.get("image.cover_height", 383))
        out = self.dir / f"cover_{slug}.png"

        if self.engine == "html" and self.html_available():
            try:
                html = templates.cover_html(title, account, "AI 观察", w, h, self.theme)
                return html_to_png(html, out, w, h, self.chromium_bin, self.timeout)
            except RenderError as exc:
                log.warning("封面 HTML 渲染失败，降级 Pillow: %s", exc)
        return pillow_cover.draw_cover(title, out, w, h, account, self.theme)

    def make_inline(self, title: str,
                    blocks: List[Tuple[str, str, List[str]]], slug: str) -> List[Path]:
        w = int(self.config.get("image.inline_width", 900))
        h = int(self.config.get("image.inline_height", 500))
        out_paths: List[Path] = []
        for idx, (label, headline, items) in enumerate(blocks, start=1):
            out = self.dir / f"inline{idx}_{slug}.png"
            if self.engine == "html" and self.html_available():
                try:
                    html = templates.inline_html(label, headline, items, w, h, self.theme)
                    out_paths.append(
                        html_to_png(html, out, w, h, self.chromium_bin, self.timeout))
                    continue
                except RenderError as exc:
                    log.warning("配图 %d HTML 渲染失败，降级 Pillow: %s", idx, exc)
            out_paths.append(
                pillow_cover.draw_inline(label, headline, items, out, w, h, self.theme))
        return out_paths

    @staticmethod
    def plan_inline_blocks(markdown_body: str, title: str,
                           limit: int) -> List[Tuple[str, str, List[str]]]:
        """从二级/三级标题与列表项做结构抽取，不额外调用模型。"""
        lines = markdown_body.splitlines()
        sections: List[Tuple[str, List[str]]] = []
        cur_head, cur_items = "", []
        for line in lines:
            s = line.strip()
            if s.startswith("## ") or s.startswith("### "):
                if cur_head or cur_items:
                    sections.append((cur_head, cur_items))
                cur_head = s.lstrip("#").strip()
                cur_items = []
            elif re.match(r"^[-*+]\s+", s):
                cur_items.append(re.sub(r"^[-*+]\s+", "", s))
        if cur_head or cur_items:
            sections.append((cur_head, cur_items))

        blocks: List[Tuple[str, str, List[str]]] = []
        for head, items in sections:
            if len(items) >= 2:
                blocks.append((f"要点 {len(blocks) + 1:02d}", head or title, items))
            if len(blocks) >= limit:
                break

        if not blocks:
            plain = [t for t in (l.strip() for l in lines)
                     if t and not t.startswith(("#", ">", "-", "*", "|"))][:3]
            blocks.append(("核心", title, plain or ["见正文"]))

        return blocks[:limit]
