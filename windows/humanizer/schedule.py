"""R7 发布时刻随机。

两个层次：
1. 窗口内时刻：Beta(2,3) 采样，均值落在 40% 位置（偏前段）。
   人不会每次都拖到窗口最后一刻，也不会每次都在同一分钟。
2. 窗口本身：每周漂移 ±20 分钟，避免"每周都是 19:30"这种长期特征。
"""
import random
from datetime import datetime, timedelta
from typing import Tuple

from .config import ScheduleParams


def pick_publish_time(
    window_start: datetime,
    window_end: datetime,
    rng: random.Random,
    p: ScheduleParams,
) -> datetime:
    """在给定窗口内按 Beta 分布取一个发布时刻。"""
    span = (window_end - window_start).total_seconds()
    if span <= 0:
        return window_start
    x = rng.betavariate(p.beta_a, p.beta_b)
    return window_start + timedelta(seconds=span * x)


def drift_window(
    window_start: datetime,
    window_end: datetime,
    rng: random.Random,
    p: ScheduleParams,
) -> Tuple[datetime, datetime]:
    """把窗口整体平移一段随机偏移，用于每周排期。"""
    offset = timedelta(minutes=rng.uniform(-p.drift_minutes, p.drift_minutes))
    return window_start + offset, window_end + offset