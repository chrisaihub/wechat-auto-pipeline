"""HTML 模板：封面图与正文解释图。

全部使用内联样式，避免外部资源依赖；字体走系统 Noto Sans CJK。
"""
from __future__ import annotations

COVER_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  @page {{ margin:0; }}
  html,body {{ margin:0; padding:0; }}
  body {{
    width:{w}px; height:{h}px; overflow:hidden;
    font-family:{font};
    background:{bg};
    position:relative;
    display:flex; flex-direction:column; justify-content:center;
    box-sizing:border-box; padding:0 64px;
  }}
  .bar {{ position:absolute; left:0; top:0; width:14px; height:100%; background:{accent}; }}
  .kicker {{
    font-size:20px; color:{accent}; letter-spacing:4px;
    text-transform:uppercase; margin-bottom:22px; font-weight:600;
  }}
  .title {{
    font-size:{title_size}px; line-height:1.32; font-weight:800;
    color:{fg}; letter-spacing:0.5px;
  }}
  .foot {{
    position:absolute; right:64px; bottom:34px;
    font-size:18px; color:{muted}; letter-spacing:2px;
  }}
  .dot {{
    position:absolute; right:56px; top:-40px; width:220px; height:220px;
    border-radius:50%; background:{accent}; opacity:0.06;
  }}
</style></head>
<body>
  <div class="bar"></div>
  <div class="dot"></div>
  <div class="kicker">{kicker}</div>
  <div class="title">{title}</div>
  <div class="foot">{account}</div>
</body></html>
"""

INLINE_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8">
<style>
  html,body {{ margin:0; padding:0; }}
  body {{
    width:{w}px; height:{h}px; overflow:hidden;
    font-family:{font}; background:{bg};
    box-sizing:border-box; padding:52px 60px;
    display:flex; flex-direction:column; justify-content:center;
  }}
  .label {{
    font-size:17px; letter-spacing:3px; color:{accent};
    font-weight:700; margin-bottom:20px;
  }}
  .headline {{
    font-size:30px; font-weight:800; color:{fg}; line-height:1.4;
    margin-bottom:26px;
  }}
  .rule {{ width:64px; height:4px; background:{accent}; margin-bottom:26px; }}
  .items {{ display:flex; flex-direction:column; gap:14px; }}
  .item {{
    font-size:21px; color:#4a4a4a; line-height:1.55;
    padding-left:26px; position:relative;
  }}
  .item:before {{
    content:""; position:absolute; left:0; top:11px;
    width:9px; height:9px; border-radius:2px; background:{accent};
  }}
  .mark {{ position:absolute; right:-30px; bottom:-60px; width:260px; height:260px;
           border-radius:50%; background:{accent}; opacity:0.05; }}
</style></head>
<body>
  <div class="mark"></div>
  <div class="label">{label}</div>
  <div class="headline">{headline}</div>
  <div class="rule"></div>
  <div class="items">{items}</div>
</body></html>
"""


def cover_html(title: str, account: str, kicker: str, w: int, h: int,
               theme: dict) -> str:
    title = _esc(title)
    size = 56 if len(title) <= 12 else 46 if len(title) <= 18 else 38
    return COVER_TEMPLATE.format(
        w=w, h=h, font=theme["font_family"], bg=theme["bg"], fg=theme["fg"],
        accent=theme["accent"], muted=theme["muted"], title_size=size,
        kicker=_esc(kicker), title=title, account=_esc(account),
    )


def inline_html(label: str, headline: str, items: list[str],
                w: int, h: int, theme: dict) -> str:
    lis = "".join(f'<div class="item">{_esc(i)}</div>' for i in items[:4])
    return INLINE_TEMPLATE.format(
        w=w, h=h, font=theme["font_family"], bg=theme["bg"], fg=theme["fg"],
        accent=theme["accent"], label=_esc(label), headline=_esc(headline),
        items=lis,
    )


def _esc(text: str) -> str:
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
