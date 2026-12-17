# -*- coding: utf-8 -*-
"""发布并捕获全部瞬时提示：注入 MutationObserver 记录 toast/浮层文本。"""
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

TAB = sys.argv[1] if len(sys.argv) > 1 else "3E4DD7AB"

OBS = r"""
(() => {
  window.__logs = [];
  const seen = new Set();
  const grab = (txt) => {
    txt = (txt || '').replace(/\s+/g, ' ').trim();
    if (txt && txt.length < 300 && !seen.has(txt)) { seen.add(txt); window.__logs.push([Date.now(), txt]); }
  };
  const scan = () => {
    document.querySelectorAll('.weui-desktop-toast, .weui-desktop-tips, .weui-desktop-tips__inner, [class*=toast], [class*=Toast], .weui-desktop-msg_box, .weui-desktop-popover__inner, .weui-desktop-dialog__wrp').forEach(e => {
      const r = e.getBoundingClientRect();
      const cs = getComputedStyle(e);
      if (r.width > 30 && r.height > 10 && cs.display !== 'none' && cs.visibility !== 'hidden' && cs.opacity !== '0') grab(e.innerText);
    });
  };
  new MutationObserver(scan).observe(document.body, {childList: true, subtree: true, characterData: true});
  window.__scanLogs = scan;
  scan();
  return 'ok';
})()
"""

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

hz = Humanizer()
targets = {t["id"][:8]: t for t in cdp2.tabs() if t.get("type") == "page"}
print("edit tabs:", [k for k, v in targets.items() if "appmsg_edit" in (v.get("url") or "")])
px = CdpInput(targets[TAB]["webSocketDebuggerUrl"])


def shot(name):
    try:
        r = px.cdp.call("Page.captureScreenshot", {"format": "jpeg", "quality": 55})
        data = r.get("result", r).get("data")
        p = TEMP + "\\p_" + name + ".jpg"
        open(p, "wb").write(base64.b64decode(data))
        print("   [shot]", p)
    except Exception as e:
        print("   [shot err]", repr(e)[:60])


def click_bb(bb, label=""):
    if not bb:
        print("   [click] none", label)
        return False
    cx = bb["x"] + bb["w"] * 0.45
    cy = bb["y"] + bb["h"] * 0.5
    hit = px.js("(()=>{const e=document.elementFromPoint(%f,%f);return e?e.tagName+'.'+String(e.className).slice(0,40):null})()" % (cx, cy))
    print("   [hit]", label, "->", hit)
    px.play_trail(hz.move_to((cx, cy)))
    time.sleep(hz.delay())
    px.click_plan(hz.click_plan((bb["x"], bb["y"], bb["w"], bb["h"])))
    return True


try:
    px.cdp.call("Page.bringToFront", {})
    time.sleep(0.6)
    print("[url]", px.js("location.href")[:80])
    print("[obs]", px.js(OBS))
    time.sleep(0.4)

    mass = px.js("(()=>{const b=document.querySelector('button.mass_send');if(!b)return null;const r=b.getBoundingClientRect();return {x:r.x,y:r.y,w:r.width,h:r.height}})()")
    print("[1] mass_send:", mass)
    if mass:
        click_bb(mass, "发表")
        time.sleep(2.8)

    d = px.js(DIALOG_JS)
    print("[2] popup:", json.dumps(d, ensure_ascii=False)[:260] if d else None)
    if d and d["sws"] and d["sws"][0]["checked"]:
        click_bb(d["sws"][0], "关群发")
        time.sleep(1.6)
        d = px.js(DIALOG_JS)
        print("[3] 群发 ->", d["sws"][0]["checked"] if d and d["sws"] else "?")
    else:
        print("[3] 群发 off")

    if d and "发表" in (d.get("btns") or {}):
        click_bb(d["btns"]["发表"], "发表确认")
        time.sleep(2.2)
        d2 = px.js(DIALOG_JS)
        print("[4] layer3:", (d2.get("text") or "")[:100] if d2 else None)
        shot("layer3")
        if d2 and "继续发表" in (d2.get("btns") or {}):
            click_bb(d2["btns"]["继续发表"], "继续发表")
        else:
            print("   no 继续发表")

    for i in range(14):
        time.sleep(1.0)
        try:
            px.js("window.__scanLogs && window.__scanLogs()")
        except Exception:
            pass
        logs = px.js("window.__logs ? window.__logs.map(x => x[1]).slice(-6) : []")
        dd = px.js(DIALOG_JS)
        print(f"  [{i}] dlg={'Y' if dd else 'N'} logs={json.dumps(logs, ensure_ascii=False)[:220]}")
    shot("final")
    print("[final url]", px.js("location.href")[:100])
    print("[all logs]", json.dumps(px.js("window.__logs ? window.__logs.map(x => x[1]).slice(0, 20) : []"), ensure_ascii=False)[:900])
finally:
    px.close()