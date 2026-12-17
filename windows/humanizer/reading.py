"""R5 阅读时长模型。

要点：停留时长必须与内容长度挂钩。

如果每次停留都是"随机 2 秒"，那么无论随机数多么自然，
在"停留时长 vs 内容字数"的相关性上都是零——而真人这个相关系数很高。
这是随机化里最容易被忽略、也最容易被统计识别的一环。
"""
import random

from .config import ReadingParams


def _clamp(v: float, lo: float, hi: float) -> float:
    return min(max(v, lo), hi)


def reading_time_s(
    char_count: int,
    rng: random.Random,
    p: ReadingParams,
    images: int = 0,
    code_blocks: int = 0,
) -> float:
    """估算一次"阅读"行为的停留时长（秒）。"""
    rate = _clamp(
        rng.gauss(p.rate_mean_cpm, p.rate_sd_cpm), p.rate_min_cpm, p.rate_max_cpm
    )
    base = max(char_count, 0) / rate * 60.0

    for _ in range(max(images, 0)):
        base += max(
            p.per_image_min_s, rng.gauss(p.per_image_mean_s, p.per_image_sd_s)
        )
    for _ in range(max(code_blocks, 0)):
        base += max(p.per_code_min_s, rng.gauss(p.per_code_mean_s, p.per_code_sd_s))

    # 再叠一层整体抖动（注意力集中度不同）
    base *= 1.0 + rng.gauss(0.0, p.global_sd_ratio)
    return max(base, 0.5)