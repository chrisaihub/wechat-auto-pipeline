"""SQLite 存储层：去重、运行记录、文章归档。"""
from __future__ import annotations

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS topics_seen (
    url_hash      TEXT PRIMARY KEY,
    url           TEXT NOT NULL,
    title         TEXT,
    source        TEXT,
    score         REAL DEFAULT 0,
    used          INTEGER DEFAULT 0,
    first_seen    INTEGER NOT NULL,
    used_at       INTEGER
);

CREATE TABLE IF NOT EXISTS articles (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id        TEXT,
    topic_title   TEXT,
    topic_url     TEXT,
    source        TEXT,
    title         TEXT,
    digest        TEXT,
    md_path       TEXT,
    html_path     TEXT,
    cover_path    TEXT,
    media_id      TEXT,
    draft_media_id TEXT,
    status        TEXT,
    error         TEXT,
    created_at    INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    run_id        TEXT PRIMARY KEY,
    planned_at    INTEGER,
    started_at    INTEGER,
    finished_at   INTEGER,
    status        TEXT,
    detail        TEXT
);

CREATE INDEX IF NOT EXISTS idx_articles_created ON articles(created_at);
CREATE INDEX IF NOT EXISTS idx_runs_planned ON runs(planned_at);
"""


class Store:
    def __init__(self, db_path: str | Path):
        self.path = Path(db_path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def _conn(self):
        conn = sqlite3.connect(str(self.path), timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    # ---------- 选题去重 ----------
    def mark_seen(self, items: Iterable[Dict[str, Any]]) -> None:
        now = int(time.time())
        with self._conn() as c:
            c.executemany(
                """INSERT OR IGNORE INTO topics_seen
                   (url_hash, url, title, source, score, first_seen)
                   VALUES (?,?,?,?,?,?)""",
                [
                    (i["url_hash"], i["url"], i.get("title", ""),
                     i.get("source", ""), float(i.get("score", 0)), now)
                    for i in items
                ],
            )

    def filter_unused(self, items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        if not items:
            return []
        hashes = [i["url_hash"] for i in items]
        with self._conn() as c:
            rows = c.execute(
                f"SELECT url_hash FROM topics_seen WHERE used=1 AND url_hash IN ({','.join('?' * len(hashes))})",
                hashes,
            ).fetchall()
        used = {r["url_hash"] for r in rows}
        return [i for i in items if i["url_hash"] not in used]

    def mark_used(self, url_hash: str) -> None:
        with self._conn() as c:
            c.execute(
                "UPDATE topics_seen SET used=1, used_at=? WHERE url_hash=?",
                (int(time.time()), url_hash),
            )

    # ---------- 运行记录 ----------
    def start_run(self, run_id: str, planned_at: int) -> None:
        with self._conn() as c:
            c.execute(
                "INSERT OR REPLACE INTO runs (run_id, planned_at, started_at, status)"
                " VALUES (?,?,?,?)",
                (run_id, planned_at, int(time.time()), "running"),
            )

    def finish_run(self, run_id: str, status: str, detail: str = "") -> None:
        with self._conn() as c:
            c.execute(
                "UPDATE runs SET finished_at=?, status=?, detail=? WHERE run_id=?",
                (int(time.time()), status, detail, run_id),
            )

    def has_run_at(self, planned_at: int) -> bool:
        with self._conn() as c:
            row = c.execute(
                "SELECT 1 FROM runs WHERE planned_at=? LIMIT 1", (planned_at,)
            ).fetchone()
        return row is not None

    def runs_between(self, start_ts: int, end_ts: int,
                     status: Optional[str] = None) -> int:
        """统计区间内（按 planned_at）的运行次数，用于判断当日是否需要补跑。"""
        sql = "SELECT COUNT(*) n FROM runs WHERE planned_at>=? AND planned_at<?"
        params: List[Any] = [start_ts, end_ts]
        if status:
            sql += " AND status=?"
            params.append(status)
        with self._conn() as c:
            return int(c.execute(sql, params).fetchone()["n"])

    def planned_at_taken(self, planned_at: int) -> bool:
        """该计划点是否已执行过（含失败的补跑，避免同一时刻重复触发）。"""
        with self._conn() as c:
            row = c.execute(
                "SELECT 1 FROM runs WHERE planned_at=? AND status!='failed' LIMIT 1",
                (planned_at,),
            ).fetchone()
        return row is not None

    # ---------- 文章 ----------
    def save_article(self, record: Dict[str, Any]) -> int:
        record = dict(record)
        record.setdefault("created_at", int(time.time()))
        cols = ",".join(record.keys())
        marks = ",".join("?" * len(record))
        with self._conn() as c:
            cur = c.execute(
                f"INSERT INTO articles ({cols}) VALUES ({marks})",
                list(record.values()),
            )
            return int(cur.lastrowid)

    def update_article(self, article_id: int, **fields: Any) -> None:
        if not fields:
            return
        sets = ",".join(f"{k}=?" for k in fields)
        with self._conn() as c:
            c.execute(
                f"UPDATE articles SET {sets} WHERE id=?",
                list(fields.values()) + [article_id],
            )

    def recent_titles(self, limit: int = 30) -> List[str]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT title FROM articles WHERE title IS NOT NULL"
                " ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        return [r["title"] for r in rows if r["title"]]

    def stats(self) -> Dict[str, Any]:
        with self._conn() as c:
            total = c.execute("SELECT COUNT(*) n FROM articles").fetchone()["n"]
            ok = c.execute(
                "SELECT COUNT(*) n FROM articles WHERE status='draft_ok'"
            ).fetchone()["n"]
            by_status = c.execute(
                "SELECT status, COUNT(*) n FROM articles GROUP BY status"
            ).fetchall()
        return {
            "total": total,
            "draft_ok": ok,
            "by_status": {r["status"]: r["n"] for r in by_status},
        }
