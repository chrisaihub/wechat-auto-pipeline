# -*- coding: utf-8 -*-
"""执行层：把 Humanizer 算出来的计划翻译成 CDP Input 事件。

职责边界（严格遵守）：
- 本层只负责"发事件"，不做任何决策、不产生随机数。
- 所有坐标、时长、轨迹都来自 Humanizer 的 plan。
- 唯一的 sleep 按轨迹的 t_ms 时间轴排程，模拟真实人类运动节奏。
"""
import sys
import time

sys.path.insert(0, r"C:\Users\Chris\AppData\Roaming\Tencent\Marvis\User\oAN1i2Way-uXeAZZVShmwcshguJw\workspace\conv_528a24e65caf40899b6b913937d0fed8\temp")
import cdp2


class CdpInput:
    """一个页面标签的输入通道。"""

    def __init__(self, ws_url):
        self.cdp = cdp2.CDP(ws_url)

    # ---------- 底层 ----------

    def _mouse(self, etype, x, y, button="none", click_count=0, buttons=0):
        self.cdp.call("Input.dispatchMouseEvent", {
            "type": etype,
            "x": float(x),
            "y": float(y),
            "button": button,
            "clickCount": click_count,
            "buttons": buttons,
        })

    # ---------- 组合动作 ----------

    def play_trail(self, trail):
        """按轨迹的 t_ms 时间轴播放 mouseMoved。"""
        t0 = time.perf_counter()
        for s in trail:
            target = t0 + s.t_ms / 1000.0
            wait = target - time.perf_counter()
            if wait > 0:
                time.sleep(wait)
            self._mouse("mouseMoved", s.x, s.y)

    def click_plan(self, plan):
        """执行一次完整点击：轨迹 → 按下 → 保持 → 抬起 → 落定停顿。"""
        if plan.trail:
            self.play_trail(plan.trail)
        x, y = plan.point
        self._mouse("mouseMoved", x, y)
        time.sleep(0.03)
        self._mouse("mousePressed", x, y, button="left", click_count=1, buttons=1)
        time.sleep(plan.press_ms / 1000.0)
        self._mouse("mouseReleased", x, y, button="left", click_count=1, buttons=0)
        time.sleep(plan.settle_ms / 1000.0)

    def hover_to(self, x, y):
        self._mouse("mouseMoved", x, y)

    def wheel(self, x, y, delta_y, delta_x=0):
        """一次滚轮事件。delta_y 正值向下。"""
        self.cdp.call("Input.dispatchMouseEvent", {
            "type": "mouseWheel",
            "x": float(x),
            "y": float(y),
            "deltaX": float(delta_x),
            "deltaY": float(delta_y),
        })

    def key(self, key_name, code=None, key_code=None, modifiers=0, etype="keyDown"):
        p = {"type": etype, "key": key_name, "modifiers": modifiers}
        if code:
            p["code"] = code
        if key_code:
            p["windowsVirtualKeyCode"] = key_code
            p["nativeVirtualKeyCode"] = key_code
        self.cdp.call("Input.dispatchKeyEvent", p)

    def press_enter(self):
        self.key("Enter", "Enter", 13)
        time.sleep(0.05)
        self.key("Enter", "Enter", 13, etype="keyUp")

    def press_escape(self):
        self.key("Escape", "Escape", 27)
        time.sleep(0.05)
        self.key("Escape", "Escape", 27, etype="keyUp")

    # ---------- 只读 ----------

    def js(self, expr):
        return self.cdp.js(expr)

    def close(self):
        self.cdp.close()