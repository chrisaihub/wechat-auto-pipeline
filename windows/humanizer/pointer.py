"""R1 鼠标移动轨迹 + R2 点击落点。

核心反机器特征：
1. 路径是弯曲的（三次贝塞尔），不是直线。
2. 速度先快后慢（smoothstep），不是匀速。
3. 落点偏中心但不正中，且在元素内随机散开。
4. 一定概率冲过头再回拉（人手指定位的典型特征）。
5. 全程有微小手抖。
"""
import math
import random
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from .config import PointerParams

BBox = Tuple[float, float, float, float]  # x, y, w, h
Point = Tuple[float, float]


@dataclass(frozen=True)
class Sample:
    """一个采样点。t_ms 是相对本次移动开始的时间偏移。"""

    x: float
    y: float
    t_ms: float


@dataclass(frozen=True)
class ClickPlan:
    """一次点击的完整计划。执行层照着派发 CDP 事件即可。"""

    point: Point
    trail: Sequence[Sample]
    press_ms: float
    settle_ms: float


def _clamp(v: float, lo: float, hi: float) -> float:
    return min(max(v, lo), hi)


def fitts_duration_s(distance: float, target_width: float, p: PointerParams) -> float:
    """Fitts 定律：T = a + b * log2(D / W + 1)。

    距离越远耗时越长，目标越宽耗时越短。这是人类运动控制的经典模型，
    比"距离除以固定速度"真实得多。
    """
    w = target_width if target_width > 0 else 1.0
    d = max(distance, 1.0)
    return p.fitts_a + p.fitts_b * math.log2(d / w + 1.0)


def _perp_offset_unit(start: Point, end: Point) -> Tuple[float, float, float]:
    """返回 (距离, 垂直单位向量的 x, y)。"""
    dx, dy = end[0] - start[0], end[1] - start[1]
    d = math.hypot(dx, dy)
    if d < 1e-9:
        return 0.0, 0.0, 1.0
    return d, -dy / d, dx / d


def _cubic(p0: Point, p1: Point, p2: Point, p3: Point, u: float) -> Point:
    mu = 1.0 - u
    a = mu * mu * mu
    b = 3.0 * mu * mu * u
    c = 3.0 * mu * u * u
    d = u * u * u
    return (
        a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
        a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1],
    )


def _smoothstep(t: float) -> float:
    """ease-in-out：起步加速、末端减速。线性插值是明显的机器特征。"""
    return t * t * (3.0 - 2.0 * t)


def _segment(
    start: Point,
    end: Point,
    duration_s: float,
    rng: random.Random,
    p: PointerParams,
    tremor: bool = True,
) -> List[Sample]:
    """生成 start→end 的贝塞尔轨迹，不含 start 本身，末点精确等于 end。"""
    dist, px, py = _perp_offset_unit(start, end)

    off1 = rng.gauss(0.0, dist * p.curve_sigma_ratio)
    off2 = rng.gauss(0.0, dist * p.curve_sigma_ratio)
    c1 = (
        start[0] + (end[0] - start[0]) * 0.33 + px * off1,
        start[1] + (end[1] - start[1]) * 0.33 + py * off1,
    )
    c2 = (
        start[0] + (end[0] - start[0]) * 0.66 + px * off2,
        start[1] + (end[1] - start[1]) * 0.66 + py * off2,
    )

    interval = rng.uniform(p.sample_ms_min, p.sample_ms_max)
    n = max(4, int(duration_s * 1000.0 / interval))

    out: List[Sample] = []
    tremor_sd = p.tremor_px / 3.0  # 3 sigma ≈ 满幅
    for i in range(1, n + 1):
        t = i / n
        u = _smoothstep(t)
        x, y = _cubic(start, c1, c2, end, u)
        if tremor and i < n:
            x += rng.gauss(0.0, tremor_sd)
            y += rng.gauss(0.0, tremor_sd)
        out.append(Sample(x, y, duration_s * 1000.0 * t))

    out[-1] = Sample(end[0], end[1], duration_s * 1000.0)
    return out


def plan_move(
    start: Point,
    end: Point,
    rng: random.Random,
    p: PointerParams,
    target_width: float = 20.0,
) -> List[Sample]:
    """规划一次完整的鼠标移动。返回从 start 到 end 的采样序列。"""
    dist = math.hypot(end[0] - start[0], end[1] - start[1])
    if dist < 0.5:
        return [
            Sample(start[0], start[1], 0.0),
            Sample(end[0], end[1], rng.uniform(20.0, 60.0)),
        ]

    base = fitts_duration_s(dist, target_width, p)
    dur = base * (1.0 + rng.gauss(0.0, p.duration_sigma))
    dur = _clamp(dur, p.min_duration_s, p.max_duration_s)

    ux, uy = (end[0] - start[0]) / dist, (end[1] - start[1]) / dist
    samples: List[Sample] = [Sample(start[0], start[1], 0.0)]

    if rng.random() < p.overshoot_prob:
        # 冲过头，再回拉
        os_px = rng.uniform(p.overshoot_min_px, p.overshoot_max_px)
        peak = (end[0] + ux * os_px, end[1] + uy * os_px)
        main = _segment(start, peak, dur * 0.78, rng, p)
        samples.extend(main)
        t0 = dur * 0.78 * 1000.0
        back = _segment(peak, end, dur * 0.22, rng, p, tremor=False)
        for s in back:
            samples.append(Sample(s.x, s.y, t0 + s.t_ms))
    else:
        samples.extend(_segment(start, end, dur, rng, p))

    return samples


def click_point(
    bbox: BBox,
    rng: random.Random,
    p: PointerParams,
) -> Point:
    """在元素 bbox 内取一个落点。

    禁止点几何中心——每次都精确点正中是最典型的机器特征。
    真人的落点围绕中心呈高斯分布，且靠边缘的概率显著更低。
    """
    x, y, w, h = bbox
    ix, iy = w * p.click_inset_ratio, h * p.click_inset_ratio
    lo_x, hi_x = x + ix, x + w - ix
    lo_y, hi_y = y + iy, y + h - iy
    cx, cy = x + w / 2.0, y + h / 2.0
    sigma = min(abs(w), abs(h)) * p.click_sigma_ratio
    sigma = max(sigma, 0.5)

    px = _clamp(rng.gauss(cx, sigma), lo_x, hi_x)
    py = _clamp(rng.gauss(cy, sigma), lo_y, hi_y)
    return (px, py)


def plan_click(
    start: Point,
    bbox: BBox,
    rng: random.Random,
    p: PointerParams,
    do_move: bool = True,
) -> ClickPlan:
    """规划一次点击：落点 + 轨迹 + 按压时长 + 点击后停顿。"""
    pt = click_point(bbox, rng, p)
    w, h = bbox[2], bbox[3]
    trail = plan_move(start, pt, rng, p, target_width=min(abs(w), abs(h))) if do_move else []
    press = _clamp(
        rng.gauss(p.press_mean_ms, p.press_sd_ms), p.press_min_ms, p.press_max_ms
    )
    settle = max(60.0, rng.gauss(p.post_click_mean_ms, p.post_click_sd_ms))
    return ClickPlan(point=pt, trail=trail, press_ms=press, settle_ms=settle)