"""随机定时调度：每天在窗口内随机生成 1~2 个执行点。

约束：
- 窗口内随机取点；
- 多个执行点之间强制间隔 >= min_gap_minutes；
- 每个点叠加随机抖动，并避开整点附近；
- 服务重启时，当天已过但仍未执行的点可补跑（catch_up）。
"""
from __future__ import annotations

import random
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List

from .log import get

log = get("scheduler")


@dataclass
class Plan:
    ts: int
    label: str


def _parse_hhmm(text: str, default: str) -> tuple[int, int]:
    try:
        h, m = str(text).split(":")
        return int(h), int(m)
    except Exception:  # noqa: BLE001
        h, m = default.split(":")
        return int(h), int(m)


def build_daily_plan(config, day: datetime | None = None) -> List[Plan]:
    day = day or datetime.now()
    start_h, start_m = _parse_hhmm(config.get("schedule.window_start", "08:00"), "08:00")
    end_h, end_m = _parse_hhmm(config.get("schedule.window_end", "23:00"), "23:00")
    lo = day.replace(hour=start_h, minute=start_m, second=0, microsecond=0)
    hi = day.replace(hour=end_h, minute=end_m, second=0, microsecond=0)
    if hi <= lo:
        hi = lo + timedelta(hours=1)

    rmin = int(config.get("schedule.runs_per_day_min", 1))
    rmax = int(config.get("schedule.runs_per_day_max", 2))
    runs = random.randint(max(1, rmin), max(rmin, rmax))

    gap = int(config.get("schedule.min_gap_minutes", 210)) * 60
    jmin = int(config.get("schedule.jitter_min_minutes", 3)) * 60
    jmax = int(config.get("schedule.jitter_max_minutes", 27)) * 60
    avoid = int(config.get("schedule.avoid_whole_hour_minutes", 4)) * 60

    lo_ts, hi_ts = int(lo.timestamp()), int(hi.timestamp())

    # 当天生成计划时，窗口起点不早于“当前时间 + 缓冲”，避免重启后计划点全落在过去
    now_ts = int(time.time())
    if day.date() == datetime.now().date():
        lo_ts = max(lo_ts, now_ts + 120)
    if lo_ts >= hi_ts:
        log.info("今日窗口剩余时间不足，计划为空（等下一个窗口）")
        return []

    span = hi_ts - lo_ts

    points: List[int] = []
    for _ in range(runs):
        for attempt in range(60):
            cand = lo_ts + random.randint(0, max(0, span))
            jitter = random.randint(jmin, jmax) * random.choice((-1, 1))
            cand = min(max(lo_ts, cand + jitter), hi_ts)
            hour_edge = abs((cand % 3600))
            if hour_edge < avoid or hour_edge > 3600 - avoid:
                continue
            if any(abs(cand - p) < gap for p in points):
                continue
            points.append(cand)
            break

    points.sort()
    plan = [
        Plan(ts=p, label=datetime.fromtimestamp(p).strftime("%H:%M:%S"))
        for p in points
    ]
    log.info("今日计划 %d 次：%s", len(plan), " / ".join(p.label for p in plan))
    return plan


def seconds_until(target_ts: int, now: int | None = None) -> int:
    now = now or int(time.time())
    return max(0, target_ts - now)
