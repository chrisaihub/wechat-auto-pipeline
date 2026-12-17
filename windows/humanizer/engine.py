"""统一门面。

上层（发布脚本 / 调度器）只跟 Humanizer 打交道，不直接摸 random、不直接 sleep。
这样做的好处：
- 所有随机性可复现（固定 seed）
- 所有参数可审计（一个 Params 对象）
- 所有动作可记录（actions 日志进 publish_log）
"""
import random
from datetime import datetime
from typing import Any, Dict, List, Optional, Sequence, Tuple

from .config import Params
from .fsm import ProbabilisticFSM, default_publish_fsm
from .pointer import BBox, ClickPlan, Point, Sample, plan_click, plan_move
from .reading import reading_time_s
from .schedule import drift_window, pick_publish_time
from .scroll import ScrollStep, plan_scroll
from .session import SessionBehavior
from .text_input import KeyEvent, plan_typing, typing_total_s
from .timing import human_delay, pre_action_hesitation, retry_backoff, roll_long_pause


class Humanizer:
    """一次发布会话对应一个 Humanizer 实例。"""

    def __init__(self, seed: Optional[int] = None, params: Optional[Params] = None) -> None:
        self.seed = seed if seed is not None else random.SystemRandom().randrange(2 ** 32)
        self.rng = random.Random(self.seed)
        self.params = params or Params()
        self.actions: List[Dict[str, Any]] = []
        self.cursor: Point = (0.0, 0.0)
        self.session = SessionBehavior(self.rng, self.params.session)

    # ---------- 内部记录 ----------

    def _record(self, name: str, payload: Dict[str, Any]) -> None:
        entry = {"name": name, "seed": self.seed}
        entry.update(payload)
        self.actions.append(entry)

    # ---------- 鼠标 ----------

    def click_plan(self, bbox: BBox, move_first: bool = True) -> ClickPlan:
        plan = plan_click(self.cursor, bbox, self.rng, self.params.pointer, do_move=move_first)
        self.cursor = plan.point
        self._record(
            "click",
            {
                "point": [round(plan.point[0], 2), round(plan.point[1], 2)],
                "trail_len": len(plan.trail),
                "press_ms": round(plan.press_ms, 1),
                "settle_ms": round(plan.settle_ms, 1),
            },
        )
        return plan

    def move_to(self, point: Point) -> Sequence[Sample]:
        trail = plan_move(self.cursor, point, self.rng, self.params.pointer)
        self.cursor = point
        self._record("move", {"to": [round(point[0], 2), round(point[1], 2)]})
        return trail

    # ---------- 等待 ----------

    def delay(self) -> float:
        v = human_delay(self.rng, self.params.timing)
        self._record("delay", {"seconds": round(v, 3)})
        return v

    def long_pause(self) -> float:
        v = roll_long_pause(self.rng, self.params.timing)
        self._record("long_pause", {"seconds": round(v, 3)})
        return v

    def hesitation(self) -> float:
        v = pre_action_hesitation(self.rng, self.params.timing)
        self._record("hesitation", {"seconds": round(v, 3)})
        return v

    def backoff(self, attempt: int) -> float:
        v = retry_backoff(self.rng, self.params.timing, attempt)
        self._record("backoff", {"attempt": attempt, "seconds": round(v, 3)})
        return v

    # ---------- 滚动 ----------

    def scroll_plan(self, total_height: float) -> List[ScrollStep]:
        steps = plan_scroll(total_height, self.rng, self.params.scroll)
        self._record("scroll", {"steps": len(steps)})
        return steps

    # ---------- 阅读 ----------

    def reading_time(self, chars: int, images: int = 0, code_blocks: int = 0) -> float:
        v = reading_time_s(chars, self.rng, self.params.reading, images, code_blocks)
        self._record("read", {"chars": chars, "seconds": round(v, 3)})
        return v

    # ---------- 输入 ----------

    def typing(self, text: str) -> List[KeyEvent]:
        ev = plan_typing(text, self.rng, self.params.text)
        self._record("type", {"chars": len(text), "events": len(ev),
                              "total_s": round(typing_total_s(ev), 3)})
        return ev

    # ---------- 排期 ----------

    def publish_time(self, window_start: datetime, window_end: datetime) -> datetime:
        t = pick_publish_time(window_start, window_end, self.rng, self.params.schedule)
        self._record("schedule", {"at": t.isoformat()})
        return t

    def weekly_window(
        self, window_start: datetime, window_end: datetime
    ) -> Tuple[datetime, datetime]:
        return drift_window(window_start, window_end, self.rng, self.params.schedule)

    # ---------- 会话 ----------

    def session_tick(self) -> Dict[str, Any]:
        """在步骤之间调用，返回本步应叠加的等待与状态。"""
        out: Dict[str, Any] = {"extra_s": 0.0, "abandon": False}
        d = self.session.maybe_distract()
        if d:
            out["extra_s"] += d
            out["distract_s"] = d
        s = self.session.maybe_switch()
        if s:
            out["extra_s"] += s
            out["switch_s"] = s
        if self.session.maybe_abandon():
            out["abandon"] = True
        self._record("session_tick", out)
        return out

    def run_fsm(self) -> List[str]:
        fsm: ProbabilisticFSM = default_publish_fsm()
        path = fsm.run(self.rng)
        self._record("fsm", {"path": path})
        return path