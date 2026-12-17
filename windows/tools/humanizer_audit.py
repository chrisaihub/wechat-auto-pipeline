"""人味体检：跑一批模拟，量化"像不像人"。

单测保证边界正确，本脚本回答另一个问题：
这些随机量在统计形状上是否具备人类特征？四项关键指标：

1. 直线度：轨迹偏离起终点连线的程度。接近 0 = 线性插值 = 机器。
2. 落点分散：是否总是命中元素几何中心。是 = 机器。
3. 停留-长度相关性：停留时长与内容字数是否正相关。接近 0 = 假随机。
4. 路径多样性：状态机跑出的路径种类数。等于 1 = 固定 RPA。
"""
import math
import random
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from humanizer import Humanizer
from humanizer.config import Params
from humanizer.fsm import default_publish_fsm

P = Params()


def straightness(trail) -> float:
    """平均偏离起终点连线的距离（px）。"""
    p0, p1 = trail[0], trail[-1]
    dx, dy = p1.x - p0.x, p1.y - p0.y
    norm = math.hypot(dx, dy)
    if norm < 1e-9:
        return 0.0
    devs = []
    for s in trail[1:-1]:
        dev = abs((s.x - p0.x) * dy - (s.y - p0.y) * dx) / norm
        devs.append(dev)
    return sum(devs) / len(devs) if devs else 0.0


def pearson(xs, ys) -> float:
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    dx = math.sqrt(sum((x - mx) ** 2 for x in xs))
    dy = math.sqrt(sum((y - my) ** 2 for y in ys))
    return num / (dx * dy) if dx and dy else 0.0


def main() -> None:
    rng = random.Random(2026)

    # 1) 轨迹直线度
    devs = []
    for _ in range(200):
        h = Humanizer(seed=rng.randrange(2 ** 31), params=P)
        trail = h.move_to((rng.uniform(300, 900), rng.uniform(200, 700)))
        if len(trail) > 4:
            devs.append(straightness(trail))
    print("1. 轨迹平均偏离直线 %.2f px（0 = 直线，机器特征）" % statistics.fmean(devs))

    # 2) 落点分散
    bbox = (200.0, 300.0, 160.0, 44.0)
    cx, cy = bbox[0] + bbox[2] / 2, bbox[1] + bbox[3] / 2
    pts = []
    h = Humanizer(seed=7, params=P)
    for _ in range(500):
        pts.append(h.click_plan(bbox).point)
    dists = [math.hypot(x - cx, y - cy) for x, y in pts]
    center_hits = sum(1 for d in dists if d < 2.0)
    print(
        "2. 500 次点击：命中中心 2px 内 %d 次（%.1f%%），平均偏移元素中心 %.1f px"
        % (center_hits, center_hits / 5.0, statistics.fmean(dists))
    )

    # 3) 停留时长 vs 字数
    r = random.Random(31)
    pairs = []
    h = Humanizer(seed=33, params=P)
    for _ in range(400):
        chars = r.choice([300, 800, 1200, 2000, 3000, 4500])
        pairs.append((chars, h.reading_time(chars, images=r.randint(0, 4))))
    xs = [p[0] for p in pairs]
    ys = [p[1] for p in pairs]
    print(
        "3. 停留时长与字数相关系数 r = %.3f（0 = 假随机，1 = 完全线性）"
        % pearson(xs, ys)
    )

    # 4) 路径多样性
    r2 = random.Random(41)
    fsm = default_publish_fsm()
    paths = [tuple(fsm.run(r2)) for _ in range(300)]
    uniq = len(set(paths))
    print("4. 300 次会话跑出 %d 种操作路径（1 = 固定 RPA）" % uniq)

    # 5) 等待与发布时刻
    waits = [h.delay() for _ in range(2000)]
    print(
        "5. 等待：中位 %.2fs / 均值 %.2fs / 最大 %.2fs（中位<均值 说明存在长尾）"
        % (statistics.median(waits), statistics.fmean(waits), max(waits))
    )

    start = datetime(2026, 12, 16, 19, 0, 0)
    end = start + timedelta(hours=2)
    h2 = Humanizer(seed=77, params=P)
    times = [h2.publish_time(start, end) for _ in range(1000)]
    hours = [t.hour + t.minute / 60 for t in times]
    print(
        "6. 发布时刻：2 小时窗口内跨度 %.2f 小时，最早 %s，最晚 %s，落在不同分钟的比例 %.0f%%"
        % (
            max(hours) - min(hours),
            min(times).strftime("%H:%M:%S"),
            max(times).strftime("%H:%M:%S"),
            len({(t.minute, t.second) for t in times}) / 10.0,
        )
    )


if __name__ == "__main__":
    main()