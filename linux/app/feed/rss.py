"""RSS 采集：拉取订阅源，产出候选选题。

设计原则：
- 单源失败不影响整体（超时/解析错误只记日志并跳过）；
- 只保留时效窗口内的条目；
- 正文摘要仅做长度截断，不做臆造补全。
"""
from __future__ import annotations

import hashlib
import time
from datetime import datetime, timezone
from typing import Any, Dict, List

import feedparser

from ..log import get

log = get("feed")

_TAG_STRIP = ("<", ">")


def url_hash(url: str) -> str:
    return hashlib.sha256(url.encode("utf-8")).hexdigest()[:24]


def _clean(text: str | None, limit: int = 400) -> str:
    if not text:
        return ""
    out = []
    skip = False
    for ch in text:
        if ch == "<":
            skip = True
            continue
        if ch == ">":
            skip = False
            continue
        if not skip:
            out.append(ch)
    cleaned = " ".join("".join(out).split())
    return cleaned[:limit]


def _entry_ts(entry: Any) -> int:
    for key in ("published_parsed", "updated_parsed"):
        val = getattr(entry, key, None) or entry.get(key)
        if val:
            try:
                return int(datetime(*val[:6], tzinfo=timezone.utc).timestamp())
            except Exception:
                continue
    return int(time.time())


def fetch_source(name: str, url: str, weight: float, timeout: int,
                 max_age_hours: int) -> List[Dict[str, Any]]:
    deadline = int(time.time()) - max_age_hours * 3600
    items: List[Dict[str, Any]] = []
    try:
        parsed = feedparser.parse(
            url,
            request_headers={"User-Agent": "Mozilla/5.0 (compatible; WechatAutoPipeline/1.0)"},
        )
        entries = getattr(parsed, "entries", []) or []
    except Exception as exc:  # noqa: BLE001
        log.warning("抓取失败 [%s] %s: %s", name, url, exc)
        return items

    for e in entries:
        link = (e.get("link") or "").strip()
        title = _clean(e.get("title"), 160)
        if not link or not title:
            continue
        ts = _entry_ts(e)
        if ts < deadline:
            continue
        items.append(
            {
                "title": title,
                "url": link,
                "url_hash": url_hash(link),
                "summary": _clean(e.get("summary") or e.get("description"), 500),
                "source": name,
                "source_weight": float(weight),
                "published_ts": ts,
            }
        )
    log.info("源 %-10s 抓到 %d 条有效条目", name, len(items))
    return items


def collect(config) -> List[Dict[str, Any]]:
    """抓取全部订阅源，返回去重后的候选条目。"""
    timeout = int(config.get("feed.timeout_seconds", 20))
    max_age = int(config.get("feed.max_age_hours", 48))
    cap = int(config.get("feed.max_candidates", 120))
    sources = config.get("feed.sources", []) or []

    pool: List[Dict[str, Any]] = []
    seen: set[str] = set()
    for s in sources:
        batch = fetch_source(
            s.get("name", "unknown"), s.get("url", ""),
            float(s.get("weight", 1.0)), timeout, max_age,
        )
        for it in batch:
            if it["url_hash"] in seen:
                continue
            seen.add(it["url_hash"])
            pool.append(it)

    pool.sort(key=lambda x: x["published_ts"], reverse=True)
    log.info("候选条目合计 %d 条（上限 %d）", len(pool), cap)
    return pool[:cap]
