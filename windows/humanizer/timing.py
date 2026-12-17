"""R3 等待与停顿 + R10 重试退避。

核心：人类操作间隔服从右偏长尾分布（对数正态），
而不是均匀分布。random.uniform(1, 3) 是最容易识别的机器特征之一。
"""
import math
import random

from .config import TimingParams


def _clamp(v: float, lo: float, hi: float) -> float:
    return min(max(v, lo), hi)


def human_delay(
    rng: random.Random,
    p: TimingParams,
    median: float = None,
    sigma: float = None,
) -> float:
    """一次人类化的等待时长（秒）。

    用对数正态：中位数可控，长尾自然。拒绝采样保证落在 [lo, hi]。
    """
    m = p.delay_median_s if median is None else median
    s = p.delay_sigma if sigma is None else sigma
    mu = math.log(max(m, 1e-6))
    lo, hi = p.delay_min_s, p.delay_max_s

    v = lo
    for _ in range(24):
        v = rng.lognormvariate(mu, s)
        if lo <= v <= hi:
            return v
    return _clamp(v, lo, hi)


def roll_long_pause(rng: random.Random, p: TimingParams) -> float:
    """返回 0.0 表示不停顿，>0 表示触发一次长停顿。

    人类会被叫走、会去接水。没有长停顿的会话，节奏统计上过于均匀。
    """
    if rng.random() >= p.long_pause_prob:
        return 0.0
    return _clamp(
        rng.gauss(p.long_pause_mean_s, p.long_pause_sd_s),
        p.long_pause_min_s,
        p.long_pause_max_s,
    )


def pre_action_hesitation(rng: random.Random, p: TimingParams) -> float:
    """关键动作（点发布）之前的犹豫。

    真人在点"群发"之前会多想几秒。零犹豫直接点，是很强的机器信号。
    """
    return max(0.5, rng.gauss(p.pre_action_mean_s, p.pre_action_sd_s))


def retry_backoff(rng: random.Random, p: TimingParams, attempt: int) -> float:
    """失败重试的退避时长，attempt 从 1 开始。"""
    base = human_delay(rng, p, median=3.0, sigma=0.4)
    return base * (1.6 ** max(0, attempt - 1))