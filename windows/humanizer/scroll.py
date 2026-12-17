"""R4 滚动行为。

人滚页面不是匀速直线：
- 每次滚动距离不一，右偏长尾
- 连续滚动会因惯性减弱而幅度递减
- 会往回滚（看到没看清的地方）
- 读完还会小幅回看
"""
import math
import random
from dataclasses import dataclass
from typing import List

from .config import ScrollParams


@dataclass(frozen=True)
class ScrollStep:
    delta_y: float          # 正数向下，负数向上
    delay_before_s: float
    is_backtrack: bool


def _clamp(v: float, lo: float, hi: float) -> float:
    return min(max(v, lo), hi)


def plan_scroll(
    total_height: float,
    rng: random.Random,
    p: ScrollParams,
) -> List[ScrollStep]:
    """规划滚动到指定总高度的一串步骤。"""
    total_height = max(total_height, 0.0)
    steps: List[ScrollStep] = []
    covered = 0.0
    streak = 0
    guard = 0

    def gap() -> float:
        return _clamp(rng.gauss(p.gap_mean_s, p.gap_sd_s), p.gap_min_s, p.gap_max_s)

    while covered < total_height and guard < p.max_steps:
        guard += 1
        delta = rng.lognormvariate(math.log(p.step_median_px), p.step_sigma)
        if streak > 0:
            delta *= p.inertia_decay ** streak
        delta = _clamp(delta, p.step_min_px, p.step_max_px)

        steps.append(ScrollStep(delta, gap(), False))
        covered += delta
        streak += 1

        if rng.random() < p.backtrack_prob and covered > 200.0:
            back = _clamp(
                rng.gauss(p.backtrack_mean_px, p.backtrack_sd_px),
                p.backtrack_min_px,
                p.backtrack_max_px,
            )
            steps.append(ScrollStep(back, gap(), True))
            covered += back
            streak = 0

    # 读到末尾后的小幅回看
    if steps and rng.random() < p.recheck_prob:
        steps.append(ScrollStep(-_clamp(rng.gauss(160.0, 70.0), 60.0, 320.0), gap(), True))
        steps.append(ScrollStep(_clamp(rng.gauss(200.0, 80.0), 80.0, 400.0), gap(), False))

    return steps