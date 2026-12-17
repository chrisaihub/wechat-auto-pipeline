"""R8 会话级拟人行为。

单次动作再像人，如果每次会话都是"打开 → 操作 → 关闭"的整齐节奏，
整体仍然是机器。真人会：中途被叫走、切出去处理别的事、盯着一页发呆，
甚至当天干脆不发了。

注意 abandon 的语义：它不是"跳过发布"的偷懒开关，
而是让调度层有机会把发布整体顺延到窗口内的另一个时刻。
"""
import random
from typing import Optional

from .config import SessionParams


class SessionBehavior:
    """一次会话的生命周期决策器。返回值单位统一为秒。"""

    def __init__(self, rng: random.Random, p: SessionParams) -> None:
        self.rng = rng
        self.p = p

    def maybe_leave(self) -> Optional[float]:
        """中途离开（秒）。返回 None 表示不离开。"""
        if self.rng.random() < self.p.leave_prob:
            return self.rng.uniform(self.p.leave_min_s, self.p.leave_max_s)
        return None

    def maybe_distract(self) -> Optional[float]:
        """单步操作之间的走神（秒）。"""
        if self.rng.random() < self.p.zone_out_prob:
            return self.rng.uniform(self.p.zone_out_min_s, self.p.zone_out_max_s)
        return None

    def maybe_switch(self) -> Optional[float]:
        """切走窗口再切回（秒）。"""
        if self.rng.random() < self.p.switch_prob:
            return self.rng.uniform(self.p.switch_min_s, self.p.switch_max_s)
        return None

    def maybe_abandon(self) -> bool:
        """当天是否彻底放弃本次发布。"""
        return self.rng.random() < self.p.abandon_prob