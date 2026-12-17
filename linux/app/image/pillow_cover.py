"""Pillow 兜底绘图：chromium 不可用时仍能出封面。"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from ..log import get

log = get("pillow")

_FONT_CANDIDATES = [
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def _font(size: int):
    for p in _FONT_CANDIDATES:
        if Path(p).exists():
            try:
                return ImageFont.truetype(p, size)
            except Exception:  # noqa: BLE001
                continue
    return ImageFont.load_default()


def _wrap(draw, text: str, font, max_w: int) -> list[str]:
    lines, cur = [], ""
    for ch in text:
        trial = cur + ch
        if draw.textlength(trial, font=font) <= max_w:
            cur = trial
        else:
            lines.append(cur)
            cur = ch
    if cur:
        lines.append(cur)
    return lines


def draw_cover(title: str, out_path, width: int, height: int,
               account: str, theme: dict):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (width, height), theme.get("bg", "#ffffff"))
    d = ImageDraw.Draw(img)

    d.rectangle([0, 0, 14, height], fill=theme.get("accent", "#c0392b"))

    t_size = 56 if len(title) <= 12 else 46 if len(title) <= 18 else 38
    f_title = _font(t_size)
    f_foot = _font(18)

    lines = _wrap(d, title, f_title, width - 128)[:4]
    line_h = int(t_size * 1.34)
    y = (height - line_h * len(lines)) // 2

    d.text((64, y - 46), "AI 观察", font=_font(20),
           fill=theme.get("accent", "#c0392b"))

    for line in lines:
        d.text((64, y), line, font=f_title, fill=theme.get("fg", "#1a1a1a"))
        y += line_h

    fw = d.textlength(account, font=f_foot)
    d.text((width - 64 - fw, height - 56), account, font=f_foot,
           fill=theme.get("muted", "#8c8c8c"))

    img.save(out_path, "PNG")
    log.info("Pillow 兜底封面已生成：%s", out_path.name)
    return out_path


def draw_inline(label: str, headline: str, items: list[str],
                out_path, width: int, height: int, theme: dict):
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGB", (width, height), theme.get("bg", "#ffffff"))
    d = ImageDraw.Draw(img)
    accent = theme.get("accent", "#c0392b")

    f_label, f_head, f_item = _font(17), _font(30), _font(21)
    y = 56

    d.text((60, y), label, font=f_label, fill=accent)
    y += 46

    for line in _wrap(d, headline, f_head, width - 120)[:2]:
        d.text((60, y), line, font=f_head, fill=theme.get("fg", "#1a1a1a"))
        y += 44

    y += 10
    d.rectangle([60, y, 124, y + 4], fill=accent)
    y += 30

    for item in items[:4]:
        d.rectangle([60, y + 10, 69, y + 19], fill=accent)
        for line in _wrap(d, item, f_item, width - 160)[:2]:
            d.text((86, y), line, font=f_item, fill="#4a4a4a")
            y += 30
        y += 16

    img.save(out_path, "PNG")
    return out_path
