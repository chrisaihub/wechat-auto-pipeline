"""扫码频率记录器。

用途：摸清"什么时候必须扫码"，而不是猜。
只记录本机时间与备注，不联网、不读页面、不识别任何隐私内容。

用法：
    python tools/scan_probe.py init   --file D:\\logs\\scan.jsonl
    python tools/scan_probe.py mark   --file D:\\logs\\scan.jsonl --note "群发前置扫码"
    python tools/scan_probe.py report --file D:\\logs\\scan.jsonl
    python tools/scan_probe.py reset  --file D:\\logs\\scan.jsonl
"""
import argparse
import json
import statistics
import sys
from datetime import datetime
from pathlib import Path
from typing import Dict, List


def _parse(s: str) -> datetime:
    return datetime.fromisoformat(s)


def _load(path: Path) -> List[Dict]:
    if not path.exists():
        return []
    rows = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return rows


def cmd_init(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        print("已存在，未覆盖：%s" % path)
        return
    path.touch()
    print("已初始化：%s" % path)


def cmd_mark(path: Path, note: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    now = datetime.now()
    rec = {"ts": now.isoformat(timespec="seconds"), "note": note}
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    print("已记录：%s  %s" % (rec["ts"], note or "(无备注)"))


def cmd_reset(path: Path) -> None:
    if path.exists():
        path.unlink()
    print("已清空：%s" % path)


def _pct(vals: List[float], q: float) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = min(len(s) - 1, max(0, int(round(q * (len(s) - 1)))))
    return s[idx]


def cmd_report(path: Path, include_today: bool) -> None:
    rows = _load(path)
    if not rows:
        print("暂无记录：%s" % path)
        return

    stamps = sorted(_parse(r["ts"]) for r in rows)
    now = datetime.now()

    print("=" * 56)
    print("扫码事件总数：%d" % len(stamps))
    print("最早：%s" % stamps[0].strftime("%Y-%m-%d %H:%M"))
    print("最近：%s" % stamps[-1].strftime("%Y-%m-%d %H:%M"))
    span = (stamps[-1] - stamps[0]).total_seconds() / 86400.0
    print("覆盖天数：%.1f 天" % span)

    gaps = [
        (b - a).total_seconds() / 3600.0
        for a, b in zip(stamps, stamps[1:])
    ]
    if gaps:
        print("-" * 56)
        print("间隔统计（小时）")
        print("  次数    %d" % len(gaps))
        print("  均值    %.2f" % statistics.fmean(gaps))
        print("  中位数  %.2f" % statistics.median(gaps))
        print("  最小    %.2f" % min(gaps))
        print("  最大    %.2f" % max(gaps))
        print("  p10     %.2f" % _pct(gaps, 0.10))
        print("  p50     %.2f" % _pct(gaps, 0.50))
        print("  p90     %.2f" % _pct(gaps, 0.90))
        print("  最近 10 次间隔：" + ", ".join("%.1f" % g for g in gaps[-10:]))
    else:
        print("（只有 1 条记录，还无法算间隔）")

    print("-" * 56)
    print("按小时分布")
    buckets: Dict[int, int] = {}
    for t in stamps:
        buckets[t.hour] = buckets.get(t.hour, 0) + 1
    peak = max(buckets.values()) if buckets else 1
    for h in range(24):
        c = buckets.get(h, 0)
        if c == 0:
            continue
        if not include_today and h > now.hour and stamps[-1].date() == now.date():
            continue
        bar = "#" * int(round(c / peak * 28))
        print("  %02d:00  %-28s %d" % (h, bar, c))

    notes: Dict[str, int] = {}
    for r in rows:
        n = (r.get("note") or "").strip()
        if n:
            notes[n] = notes.get(n, 0) + 1
    if notes:
        print("-" * 56)
        print("备注分布")
        for k, v in sorted(notes.items(), key=lambda kv: -kv[1]):
            print("  %-24s %d" % (k, v))

    print("=" * 56)
    if len(stamps) < 20:
        print("样本不足 20 次，结论不可靠，建议继续记录。")


def main() -> None:
    ap = argparse.ArgumentParser(description="扫码频率记录器")
    ap.add_argument("action", choices=["init", "mark", "report", "reset"])
    ap.add_argument("--file", default="scan_probe.jsonl", help="JSONL 日志路径")
    ap.add_argument("--note", default="", help="本次事件的备注")
    ap.add_argument("--include-today", action="store_true", help="小时分布含当天不完整数据")
    args = ap.parse_args()

    path = Path(args.file).expanduser()
    if args.action == "init":
        cmd_init(path)
    elif args.action == "mark":
        cmd_mark(path, args.note)
    elif args.action == "reset":
        cmd_reset(path)
    else:
        cmd_report(path, args.include_today)


if __name__ == "__main__":
    main()