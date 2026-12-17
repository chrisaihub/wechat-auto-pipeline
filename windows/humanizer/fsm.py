"""R6 操作顺序状态机。

这是"不成为固定 RPA"的关键：**路径每次不同，终点相同**。

固定 RPA 的特征是 A→B→C→D 永远一样。人不会这样：
今天先看数据、明天先看留言、后天直接进草稿箱。

所以用概率转移而不是固定序列，同时用 max_visits 保证必然收敛到终点。
"""
import random
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple


@dataclass(frozen=True)
class Transition:
    target: str
    weight: float


class ProbabilisticFSM:
    """带访问次数上限的概率状态机。

    max_visits 的作用：防止在两个状态之间无限往返。
    当某目标状态已达访问上限，指向它的边会被临时禁用。
    """

    def __init__(
        self,
        transitions: Dict[str, Sequence[Transition]],
        terminal: Sequence[str],
        start: str,
        max_visits: Optional[Dict[str, int]] = None,
        max_steps: int = 40,
    ) -> None:
        self.transitions = {k: list(v) for k, v in transitions.items()}
        self.terminal = set(terminal)
        self.start = start
        self.max_visits = dict(max_visits or {})
        self.max_steps = max_steps

        for state in self.transitions:
            if state not in self.terminal and state not in self.transitions:
                raise ValueError("state %s has no transition and is not terminal" % state)

    def _choose(self, state: str, rng: random.Random, visits: Dict[str, int]) -> str:
        cands = [
            t
            for t in self.transitions[state]
            if self.max_visits.get(t.target, 10 ** 9) > visits.get(t.target, 0)
        ]
        if not cands:
            raise RuntimeError("no available transition from %s (visits=%r)" % (state, visits))

        total = sum(t.weight for t in cands)
        r = rng.random() * total
        acc = 0.0
        for t in cands:
            acc += t.weight
            if r <= acc:
                return t.target
        return cands[-1].target

    def run(self, rng: random.Random) -> List[str]:
        path = [self.start]
        visits: Dict[str, int] = {}
        steps = 0
        while path[-1] not in self.terminal:
            if steps >= self.max_steps:
                raise RuntimeError("FSM exceeded max_steps: %r" % (path,))
            nxt = self._choose(path[-1], rng, visits)
            path.append(nxt)
            visits[nxt] = visits.get(nxt, 0) + 1
            steps += 1
        return path


# 公众号后台会话的状态定义
START = "START"
DATA_PAGE = "DATA_PAGE"
HOME = "HOME"
OLD_ARTICLE = "OLD_ARTICLE"
COMMENTS = "COMMENTS"
DRAFT_LIST = "DRAFT_LIST"
DRAFT_OPEN = "DRAFT_OPEN"
PUBLISH = "PUBLISH"
DONE = "DONE"
ABORT = "ABORT"


def default_publish_fsm() -> ProbabilisticFSM:
    """默认的发布会话状态机。

    起点分布：60% 先看数据、25% 先看自己旧文、15% 先看留言。
    中途 40% 概率回列表再看一眼别的草稿。
    必然终止于 DONE 或 ABORT。
    """
    transitions: Dict[str, Sequence[Transition]] = {
        START: [
            Transition(DATA_PAGE, 0.60),
            Transition(HOME, 0.25),
            Transition(COMMENTS, 0.15),
        ],
        DATA_PAGE: [Transition(DRAFT_LIST, 1.0)],
        HOME: [Transition(OLD_ARTICLE, 1.0)],
        OLD_ARTICLE: [Transition(DRAFT_LIST, 1.0)],
        COMMENTS: [Transition(DRAFT_LIST, 1.0)],
        DRAFT_LIST: [Transition(DRAFT_OPEN, 1.0)],
        DRAFT_OPEN: [
            Transition(DRAFT_LIST, 0.40),
            Transition(PUBLISH, 0.60),
        ],
        PUBLISH: [Transition(DONE, 1.0)],
    }
    return ProbabilisticFSM(
        transitions=transitions,
        terminal=[DONE, ABORT],
        start=START,
        max_visits={DRAFT_LIST: 2, DRAFT_OPEN: 3},
        max_steps=20,
    )