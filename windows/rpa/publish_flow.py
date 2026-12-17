# -*- coding: utf-8 -*-
"""完整发布流程：草稿箱 → 发表 → 编辑页 → 发表 → 关群发 → 继续发表。"""
import base64
import json
import sys
import time

TEMP = r"C:\Users\Chris\AppData\Roaming\Tencent\Marvis\User\oAN1i2Way-uXeAZZVShmwcshguJw\workspace\conv_528a24e65caf40899b6b913937d0fed8\temp"
sys.path.insert(0, TEMP)
sys.path.insert(0, r"C:\Users\Chris\AppData\Roaming\Tencent\Marvis\User\oAN1i2Way-uXeAZZVShmwcshguJw\workspace\conv_528a24e65caf40899b6b913937d0fed8\output\wechat-pipeline")
import cdp2
from humanizer import Humanizer
from rpa_input import CdpInput

TOKEN = "1272056743"
LIST_URL = (f"https://mp.weixin.qq.com/cgi-bin/appmsg?begin=0&count=10&t=media/appmsg_list"
            f"&type=77&action=list_card&token={TOKEN}&lang=zh_CN")
TITLE = "测试勿发"

hz = Humanizer()
cur = {"px": None}


def px():
    return cur["px"]


def shot(name):
    try:
        r = px().cdp.call("Page.captureScreenshot", {"format": "jpeg", "quality": 60})
        data = r.get("result", r).get("data")
        path = TEMP + "\\shot_" + name + ".jpg"
        open(path, "wb").write(base64.b64decode(data))
        print("   [shot]", path)
    except Exception as e:
        print("   [shot err]", repr(e)[:80])


def wait_ready(timeout=15):
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(0.3)
        try:
            if px().js("document.readyState") == "complete":
                return True
        except Exception:
            pass
    return False


def probe(selector_js):
    """返回目标元素 bbox 及命中校验"""
    return px().js("""
    (() => {
      %s
    })()
    """ % selector_js)


def click_bb(bb, label=""):
    if not bb or "x" not in bb:
        print("   [click] no bbox", label)
        return False
    cx = bb["x"] + bb["w"] * 0.45
    cy = bb["y"] + bb["h"] * 0.5
    hit = px().js("(()=>{const e=document.elementFromPoint(%f,%f);return e?e.tagName+'.'+e.className:null})()" % (cx, cy))
    print("   [hit]", label, "->", hit)
    px().play_trail(hz.move_to((cx, cy)))
    time.sleep(hz.delay())
    px().click_plan(hz.click_plan((bb["x"], bb["y"], bb["w"], bb["h"])))
    return True


def attach(tab_id):
    if cur["px"]:
        try:
            cur["px"].close()
        except Exception:
            pass
    targets = {t["id"][:8]: t for t in cdp2.tabs() if t.get("type") == "page"}
    t = targets.get(tab_id)
    if not t:
        raise SystemExit("tab gone: " + tab_id)
    cur["px"] = CdpInput(t["webSocketDebuggerUrl"])
    cur["px"].cdp.call("Page.bringToFront", {})


DIALOG_JS = r"""
(() => {
  const ds = [...document.querySelectorAll('.weui-desktop-dialog')].filter(d => {
    const r = d.getBoundingClientRect(); const cs = getComputedStyle(d);
    return r.width > 200 && cs.display !== 'none' && cs.visibility !== 'hidden';
  });
  const d = ds[0];
  if (!d) return null;
  const sws = [...d.querySelectorAll('.weui-desktop-switch')].map(s => {
    const r = s.getBoundingClientRect(); const inp = s.querySelector('input');
    return {x: r.x, y: r.y, w: r.width, h: r.height, checked: inp ? inp.checked : null};
  }).filter(s => s.w > 0);
  const btns = {};
  for (const b of d.querySelectorAll('button')) {
    const t = (b.textContent || '').replace(/\s/g, '');
    const r = b.getBoundingClientRect();
    if (r.width > 0) btns[t] = {x: r.x, y: r.y, w: r.width, h: r.height};
  }
  return {sws, btns, text: (d.innerText || '').slice(0, 160).replace(/\n/g, '/')};
})()
"""

try:
    # ---------- 1. 草稿箱点「发表」 ----------
    attach("E66DD41C")
    px().cdp.call("Page.navigate", {"url": LIST_URL})
    wait_ready()
    time.sleep(hz.delay())
    print("[1] list:", px().js("document.title"), "| login:", px().js("!!document.querySelector('.login_box')"))
    for s in hz.scroll_plan(220):
        px().wheel(520, 430, s.delta_y)
        time.sleep(0.3)
    time.sleep(1.6)
    bb = px().js("""
    (() => {
      const cards = [...document.querySelectorAll('.publish_card_container')];
      const card = cards.find(c => (c.innerText || '').includes(%s));
      if (!card) return null;
      const a = card.querySelector('.weui-desktop-link_send-multi');
      if (!a) return null;
      const r = a.getBoundingClientRect();
      return {x: r.x, y: r.y, w: r.width, h: r.height};
    })()
    """ % json.dumps(TITLE, ensure_ascii=False))
    print("[2] publish btn:", bb)
    click_bb(bb, "列表-发表")
    time.sleep(4.0)

    # ---------- 2. 定位新编辑页 ----------
    ed = None
    for t in cdp2.tabs():
        if t.get("type") == "page" and "appmsg_edit" in (t.get("url") or ""):
            ed = t
    if not ed:
        raise SystemExit("no edit tab")
    eid = ed["id"][:8]
    print("[3] edit tab:", eid, (ed.get("url") or "")[:80])
    attach(eid)
    wait_ready()
    time.sleep(3.0)

    # 创作来源声明弹窗（可能再次出现）
    d0 = px().js(DIALOG_JS)
    if d0:
        print("[4] init dialog:", (d0.get("text") or "")[:100])
        btn = d0["btns"].get("无需声明并发表") or d0["btns"].get("去声明")
        if btn and "无需声明并发表" in d0["btns"]:
            click_bb(btn, "无需声明并发表")
            time.sleep(3.5)
            print("    after:", (px().js("location.href") or "")[:70])
    else:
        print("[4] no init dialog")

    # ---------- 3. 底部发表 ----------
    mass = px().js("(()=>{const b=document.querySelector('button.mass_send');if(!b)return null;const r=b.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})()")
    print("[5] mass_send:", mass)
    shot("a_edit")
    click_bb(mass, "编辑页-发表")
    time.sleep(3.0)
    d = px().js(DIALOG_JS)
    print("[6] popup:", json.dumps(d, ensure_ascii=False)[:400])
    shot("b_popup")
    if not d:
        raise SystemExit("no publish popup")

    # ---------- 4. 关群发通知 ----------
    if d["sws"] and d["sws"][0]["checked"]:
        click_bb(d["sws"][0], "群发通知开关")
        time.sleep(1.8)
        d = px().js(DIALOG_JS)
        st = d["sws"][0]["checked"] if d and d["sws"] else "?"
        print("[7] 群发通知 ->", st)
        if st is not False:
            raise SystemExit("STOP: 群发通知未关闭")
    else:
        print("[7] 群发通知 already off")

    # ---------- 5. 点发表 → 继续发表 ----------
    print("[8] click 发表:", d["btns"].get("发表"))
    click_bb(d["btns"]["发表"], "弹窗-发表")
    time.sleep(2.5)
    d2 = px().js(DIALOG_JS)
    print("[9] layer3:", json.dumps(d2, ensure_ascii=False)[:300] if d2 else None)
    shot("c_layer3")
    if d2 and "继续发表" in (d2.get("btns") or {}):
        click_bb(d2["btns"]["继续发表"], "继续发表")
    else:
        print("    no 继续发表")

    # ---------- 6. 轮询反馈 ----------
    for i in range(15):
        time.sleep(1.0)
        dd = px().js(DIALOG_JS)
        toast = (px().js("(document.querySelector('.weui-desktop-toast')||{}).innerText||'") or "").strip()
        url = px().js("location.href") or ""
        print(f"  [{i}] dlg={'Y' if dd else 'N'} toast={toast[:30]!r} tag={url.split('t=')[-1][:24] if 't=' in url else url[-30:]}")
        if dd:
            print("       text:", (dd.get("text") or "")[:120])
    shot("d_final")
    print("[10] final url:", px().js("location.href")[:100])
finally:
    if cur["px"]:
        cur["px"].close()