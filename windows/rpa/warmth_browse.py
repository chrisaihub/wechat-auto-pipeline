# -*- coding: utf-8 -*-
"""预热浏览：真实站点随机滚动/停留/移动，降低机械化特征。用法: warmth.py start n budget"""
import json
import random
import sys
import time

TEMP = r"C:\Users\Chris\AppData\Roaming\Tencent\Marvis\User\oAN1i2Way-uXeAZZVShmwcshguJw\workspace\conv_528a24e65caf40899b6b913937d0fed8\temp"
sys.path.insert(0, TEMP)
sys.path.insert(0, r"C:\Users\Chris\AppData\Roaming\Tencent\Marvis\User\oAN1i2Way-uXeAZZVShmwcshguJw\workspace\conv_528a24e65caf40899b6b913937d0fed8\output\wechat-pipeline")
import cdp2
from humanizer import Humanizer
from rpa_input import CdpInput

SITES = [
    "https://news.sina.com.cn/",
    "https://www.36kr.com/",
    "https://github.com/trending",
    "https://sspai.com/",
    "https://www.bing.com/search?q=%E5%85%AC%E4%BC%97%E5%8F%B7%E6%8E%92%E7%89%88%E6%8A%80%E5%B7%A7",
    "https://www.zhihu.com/explore",
    "https://www.oschina.net/news",
    "https://www.ithome.com/",
]


def pick_tab():
    """只允许复用空白标签；绝不碰任何已登录的业务标签。"""
    for t in cdp2.tabs():
        u = t.get("url") or ""
        if t.get("type") == "page" and ("newtab" in u or "about:blank" in u):
            return t
    return None


def wait_ready(px, hz):
    for _ in range(50):
        time.sleep(0.25)
        try:
            if px.js("document.readyState") == "complete":
                return True
        except Exception:
            pass
    return False


def humanize_page(px, hz, budget):
    end = time.time() + budget
    px.cdp.call("Page.bringToFront", {})
    time.sleep(0.4)
    vw = px.js("window.innerWidth") or 1000
    vh = px.js("window.innerHeight") or 800
    # 进入页面先看标题，随意移动鼠标
    for _ in range(random.randint(2, 4)):
        if time.time() > end:
            return
        pt = (random.uniform(vw * 0.15, vw * 0.85), random.uniform(vh * 0.2, vh * 0.8))
        px.play_trail(hz.move_to(pt))
        time.sleep(hz.delay())
    while time.time() < end:
        h = px.js("Math.max(document.body.scrollHeight, document.documentElement.scrollHeight)") or 1200
        span = random.uniform(400, min(max(h - vh, 500), 3800))
        steps = hz.scroll_plan(span)
        for s in steps:
            if time.time() > end:
                return
            time.sleep(min(s.delay_before_s, 1.6))
            px.wheel(random.uniform(vw * 0.3, vw * 0.7), random.uniform(vh * 0.3, vh * 0.7), s.delta_y)
        # 偶尔小回滚 / 换位置 / 关弹窗
        r = random.random()
        if r < 0.35:
            pt = (random.uniform(vw * 0.2, vw * 0.8), random.uniform(vh * 0.2, vh * 0.7))
            px.play_trail(hz.move_to(pt))
        elif r < 0.5:
            px.press_escape()
            time.sleep(0.4)
        time.sleep(random.uniform(0.8, 2.4))


def main():
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    n = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    budget = float(sys.argv[3]) if len(sys.argv) > 3 else 55.0
    want = sys.argv[4] if len(sys.argv) > 4 else None
    tab = None
    if want:
        for t in cdp2.tabs():
            if t.get("type") == "page" and (t.get("id") or "").startswith(want):
                tab = t
                break
    tab = tab or pick_tab()
    if not tab:
        print("no tab")
        return
    print("[tab]", tab["id"][:8], (tab.get("url") or "")[:60])
    px = CdpInput(tab["webSocketDebuggerUrl"])
    hz = Humanizer()
    try:
        for i in range(start, min(start + n, len(SITES))):
            url = SITES[i]
            px.cdp.call("Page.navigate", {"url": url})
            ok = wait_ready(px, hz)
            time.sleep(hz.delay())
            title = ""
            try:
                title = px.js("document.title")
            except Exception:
                pass
            print("[visit]", i, url, "ready=", ok, "|", (title or "")[:40])
            try:
                humanize_page(px, hz, budget)
            except Exception as e:
                print("  [warn]", repr(e)[:120])
            print("  [done]", i, "scrollY=", (px.js("Math.round(window.scrollY)") or 0))
    finally:
        px.close()


if __name__ == "__main__":
    main()