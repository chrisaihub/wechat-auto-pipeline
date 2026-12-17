"""R9 输入行为。

区分两类字段：
- 短字段（标题、摘要、作者）：逐字输入，带错字修正。真人会打错、会删掉重打。
- 长正文：剪贴板粘贴。真人在公众号写长文本来就是"本地写好 → 粘贴"，
  所以粘贴反而是最自然的路径，逐字打字才是不自然的。
"""
import math
import random
from dataclasses import dataclass
from typing import List, Optional

from .config import TextParams


@dataclass(frozen=True)
class KeyEvent:
    kind: str                # "char" | "backspace"
    char: Optional[str]
    delay_s: float           # 本事件之前的等待


def _clamp(v: float, lo: float, hi: float) -> float:
    return min(max(v, lo), hi)


def _interval(rng: random.Random, p: TextParams) -> float:
    v = rng.lognormvariate(math.log(p.median_interval_s), p.sigma)
    return _clamp(v, p.min_interval_s, p.max_interval_s)


def plan_typing(
    text: str,
    rng: random.Random,
    p: TextParams,
) -> List[KeyEvent]:
    """规划一段逐字输入。返回按键事件序列。"""
    events: List[KeyEvent] = []
    alphabet = p.typo_alphabet or "abcdefghijklmnopqrstuvwxyz"

    for ch in text:
        if rng.random() < p.typo_rate:
            events.append(KeyEvent("char", rng.choice(alphabet), _interval(rng, p)))
            events.append(KeyEvent("backspace", None, _interval(rng, p)))
        events.append(KeyEvent("char", ch, _interval(rng, p)))

    return events


def typing_total_s(events: List[KeyEvent]) -> float:
    """把事件序列折算成总耗时，便于超时控制。"""
    return sum(e.delay_s for e in events)