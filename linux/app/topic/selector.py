"""选题打分与加权随机。"""
from __future__ import annotations

import random
import time
from typing import Any, Dict, List

from ..log import get

log = get("topic")

_NEGATIVE = ("招聘", "招标", "更正", "讣告", "免责声明", "广告", "抽奖", "优惠券")


def score(item: Dict[str, Any], config, now: int | None = None) -> float:
    now = now or int(time.time())
    w_src = float(config.get("topic.weight_source", 1.0))
    w_fresh = float(config.get("topic.weight_freshness", 1.2))
    w_kw = float(config.get("topic.weight_keyword", 1.5))
    keywords = [k.lower() for k in (config.get("topic.keywords") or [])]

    s = float(item.get("source_weight", 1.0)) * w_src

    age_h = max(0.0, (now - int(item.get("published_ts", now))) / 3600.0)
    s += max(0.0, 2.0 - age_h / 24.0) * w_fresh

    text = (item.get("title", "") + " " + item.get("summary", "")).lower()
    hits = sum(1 for k in keywords if k and k in text)
    s += min(hits, 4) * w_kw

    if any(n in item.get("title", "") for n in _NEGATIVE):
        s -= 3.0
    if len(item.get("title", "")) < 8:
        s -= 1.0
    return round(s, 3)


def select(config, store, candidates: List[Dict[str, Any]]) -> Dict[str, Any] | None:
    """打分 → 去重 → 取前 N → 加权随机 1 条。"""
    if not candidates:
        log.warning("候选为空，无法选题")
        return None

    for it in candidates:
        it["score"] = score(it, config)

    fresh = store.filter_unused(candidates)
    if not fresh:
        log.warning("全部候选均已被使用过，放行历史候选重新打分")
        fresh = candidates

    pool_size = int(config.get("topic.pool_size", 5))
    pool = sorted(fresh, key=lambda x: x["score"], reverse=True)[:pool_size]

    weights = [max(0.1, it["score"]) for it in pool]
    chosen = random.choices(pool, weights=weights, k=1)[0]
    log.info(
        "选题池 %d 条，加权随机选中: %s（分数 %.2f，来源 %s）",
        len(pool), chosen["title"], chosen["score"], chosen.get("source"),
    )
    for it in pool:
        log.info("  候选 %.2f | %s | %s", it["score"], it.get("source"), it["title"])
    return chosen
