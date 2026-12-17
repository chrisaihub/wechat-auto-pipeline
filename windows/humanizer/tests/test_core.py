"""核心行为单测。

这些测试检查的不是"随机范围对不对"，而是"像不像人"的结构性特征：
轨迹是否弯曲、耗时是否随距离变化、停留是否与内容长度相关、
路径是否每次不同但必然收敛。单纯的边界值断言抓不到这些问题。
"""
import math
import random
from datetime import datetime, timedelta

import pytest

from humanizer.config import Params
from humanizer.engine import Humanizer
from humanizer.fsm import DONE, ABORT, default_publish_fsm
from humanizer.pointer import fitts_duration_s, plan_click, plan_move
from humanizer.reading import reading_time_s
from humanizer.scroll import plan_scroll
from humanizer.text_input import plan_typing
from humanizer.timing import human_delay, roll_long_pause


P = Params()


def rng(seed=42):
    return random.Random(seed)


# ---------- R1 轨迹 ----------

def test_same_seed_same_trail():
    a = plan_move((0, 0), (500, 300), rng(1), P.pointer)
    b = plan_move((0, 0), (500, 300), rng(1), P.pointer)
    assert [(round(s.x, 6), round(s.y, 6)) for s in a] == [
        (round(s.x, 6), round(s.y, 6)) for s in b
    ]


def test_trail_starts_at_origin_ends_at_target():
    trail = plan_move((10, 20), (400, 260), rng(7), P.pointer)
    assert (trail[0].x, trail[0].y) == (10, 20)
    assert math.isclose(trail[-1].x, 400, abs_tol=1e-6)
    assert math.isclose(trail[-1].y, 260, abs_tol=1e-6)


def test_trail_time_monotonic():
    trail = plan_move((0, 0), (600, 400), rng(3), P.pointer)
    ts = [s.t_ms for s in trail]
    assert all(b >= a for a, b in zip(ts, ts[1:]))


def test_trail_is_not_straight_line():
    """轨迹必须偏离起终点连线，否则就是线性插值。"""
    start, end = (0.0, 0.0), (600.0, 0.0)
    trail = plan_move(start, end, rng(11), P.pointer)
    max_dev = max(abs(s.y) for s in trail[1:-1])
    assert max_dev > 0.5, "轨迹几乎是直线，机器特征明显"


def test_longer_distance_takes_longer():
    d_near = fitts_duration_s(100, 40, P.pointer)
    d_far = fitts_duration_s(1200, 40, P.pointer)
    assert d_far > d_near


def test_bigger_target_is_faster():
    small = fitts_duration_s(500, 8, P.pointer)
    big = fitts_duration_s(500, 400, P.pointer)
    assert big < small


# ---------- R2 点击落点 ----------

def test_click_point_inside_bbox():
    bbox = (100.0, 200.0, 80.0, 30.0)
    r = rng(5)
    for _ in range(300):
        plan = plan_click((0.0, 0.0), bbox, r, P.pointer)
        x, y = plan.point
        assert bbox[0] <= x <= bbox[0] + bbox[2]
        assert bbox[1] <= y <= bbox[1] + bbox[3]


def test_click_point_not_always_center():
    bbox = (0.0, 0.0, 200.0, 100.0)
    cx, cy = bbox[2] / 2, bbox[3] / 2
    r = rng(9)
    pts = [plan_click((0.0, 0.0), bbox, r, P.pointer).point for _ in range(200)]
    exact_center = sum(
        1 for x, y in pts if math.isclose(x, cx, abs_tol=0.5) and math.isclose(y, cy, abs_tol=0.5)
    )
    assert exact_center < 20
    assert len({(round(x), round(y)) for x, y in pts}) > 50


def test_press_duration_within_range():
    r = rng(13)
    for _ in range(200):
        plan = plan_click((0.0, 0.0), (0, 0, 100, 40), r, P.pointer)
        assert P.pointer.press_min_ms <= plan.press_ms <= P.pointer.press_max_ms


# ---------- R3 等待 ----------

def test_delay_has_spread():
    r = rng(17)
    vals = [human_delay(r, P.timing) for _ in range(500)]
    assert len(set(round(v, 3) for v in vals)) > 100
    assert min(vals) >= 0.05
    assert max(vals) <= P.timing.delay_max_s


def test_delay_is_right_skewed():
    """对数正态：中位数应明显小于均值，长尾存在。"""
    r = rng(19)
    vals = sorted(human_delay(r, P.timing) for _ in range(2000))
    median = vals[len(vals) // 2]
    mean = sum(vals) / len(vals)
    assert mean > median


def test_long_pause_range():
    """0 表示本次不触发；触发时必须在配置范围。"""
    r = rng(23)
    vals = [roll_long_pause(r, P.timing) for _ in range(2000)]
    pauses = [v for v in vals if v > 0]
    assert pauses, "长停顿从未触发"
    assert all(P.timing.long_pause_min_s <= v <= P.timing.long_pause_max_s for v in pauses)
    assert any(v == 0.0 for v in vals), "长停顿变成了每次都触发"


def test_backoff_grows_with_attempt():
    from humanizer.timing import retry_backoff
    r = rng(97)
    a1 = [retry_backoff(random.Random(i), P.timing, 1) for i in range(200)]
    a4 = [retry_backoff(random.Random(i), P.timing, 4) for i in range(200)]
    assert sum(a4) / len(a4) > sum(a1) / len(a1) * 2


# ---------- R4 滚动 ----------

def test_scroll_steps_bounded():
    steps = plan_scroll(30000.0, rng(29), P.scroll)
    assert 0 < len(steps) <= P.scroll.max_steps


def test_scroll_reaches_bottom():
    total = 5000.0
    steps = plan_scroll(total, rng(31), P.scroll)
    assert sum(s.delta_y for s in steps) >= total * 0.9


def test_scroll_has_backtrack():
    r = rng(37)
    found = False
    for _ in range(50):
        steps = plan_scroll(8000.0, r, P.scroll)
        if any(s.delta_y < 0 for s in steps):
            found = True
            break
    assert found, "从未出现回退滚动，行为过于线性"


# ---------- R5 阅读 ----------

def test_reading_time_grows_with_length():
    short = [reading_time_s(300, rng(41), P.reading) for _ in range(30)]
    long = [reading_time_s(3000, rng(41), P.reading) for _ in range(30)]
    assert sum(long) / len(long) > sum(short) / len(short) * 3


def test_reading_time_positive_and_varies():
    r = rng(43)
    vals = [reading_time_s(1200, r, P.reading) for _ in range(100)]
    assert all(v > 0 for v in vals)
    assert len(set(round(v, 2) for v in vals)) > 50


# ---------- R6 状态机 ----------

def test_fsm_always_terminates():
    fsm = default_publish_fsm()
    r = rng(47)
    for _ in range(200):
        path = fsm.run(r)
        assert path[-1] in (DONE, ABORT)
        assert len(path) <= 20


def test_fsm_paths_differ():
    fsm = default_publish_fsm()
    r = rng(53)
    paths = {tuple(fsm.run(r)) for _ in range(100)}
    assert len(paths) > 1, "路径始终相同，退化成固定 RPA"


def test_fsm_respects_max_visits():
    fsm = default_publish_fsm()
    r = rng(59)
    for _ in range(200):
        path = fsm.run(r)
        assert path.count("DRAFT_OPEN") <= 3


# ---------- R7 发布时刻 ----------

def test_publish_time_inside_window():
    h = Humanizer(seed=61, params=P)
    start = datetime(2026, 12, 16, 19, 0, 0)
    end = start + timedelta(hours=2)
    r = random.Random(61)
    from humanizer.schedule import pick_publish_time
    for _ in range(200):
        t = pick_publish_time(start, end, r, P.schedule)
        assert start <= t <= end


def test_publish_time_prefers_early_part():
    from humanizer.schedule import pick_publish_time
    r = rng(67)
    start = datetime(2026, 12, 16, 19, 0, 0)
    end = start + timedelta(hours=2)
    ratios = [
        (pick_publish_time(start, end, r, P.schedule) - start).total_seconds() / 7200
        for _ in range(1000)
    ]
    assert sum(ratios) / len(ratios) < 0.5


# ---------- R9 输入 ----------

def test_typing_produces_events_per_char():
    ev = plan_typing("公众号标题测试", rng(71), P.text)
    chars = [e.char for e in ev if e.kind == "char"]
    assert "".join(c for c in chars if c is not None).startswith("公众号")


def test_typing_has_backspace_corrections():
    p = P.text
    ev = plan_typing("a" * 2000, rng(73), p) if p.typo_rate > 0 else []
    if p.typo_rate <= 0:
        pytest.skip("typo_rate 为 0")
    assert any(e.kind == "backspace" for e in ev)


def test_typing_intervals_in_range():
    ev = plan_typing("测试文字", rng(79), P.text)
    assert all(P.text.min_interval_s <= e.delay_s <= P.text.max_interval_s for e in ev)


# ---------- 门面 ----------

def test_engine_reproducible_and_logged():
    a = Humanizer(seed=999, params=P)
    b = Humanizer(seed=999, params=P)
    pa = [a.click_plan((0, 0, 120, 40)) for _ in range(5)]
    pb = [b.click_plan((0, 0, 120, 40)) for _ in range(5)]
    assert [p.point for p in pa] == [p.point for p in pb]
    assert len(a.actions) == len(b.actions) == 5
    assert all(e["name"] == "click" for e in a.actions)


def test_engine_cursor_advances():
    h = Humanizer(seed=101, params=P)
    h.click_plan((100, 100, 60, 20))
    assert h.cursor != (0.0, 0.0)