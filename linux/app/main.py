"""入口：常驻调度循环。

用法：
  python -m app.main                 # 常驻，按日随机计划执行
  python -m app.main --once          # 立即执行一次完整流程
  python -m app.main --dry-run       # 只生成不发布，产物落 /data/articles
  python -m app.main --plan          # 只打印今日计划
  python -m app.main --probe         # 环境自检（配置/chromium/微信/模型）
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import uuid
from datetime import datetime, timedelta

from . import scheduler
from .config import ConfigError, load_config
from .log import get, setup

log = get("main")





def cmd_probe(config) -> int:
    from .feed import rss
    from .image.html2img import probe as chrome_probe
    from .publish.wechat import WechatClient
    from pathlib import Path

    print("== 环境自检 ==")
    print("配置:", config.path)
    print("时区:", config.timezone)

    info = chrome_probe(str(config.get("image.chromium_bin", "/usr/bin/chromium")))
    print("chromium:", info)

    try:
        cred = config.wechat_credential()
        client = WechatClient(config, Path("/data/images/.token.json"))
        token = client.access_token(force=True)
        print("微信 token: OK (len=%d)" % len(token))
        print("草稿总数:", client.draft_count())
    except Exception as exc:  # noqa: BLE001
        print("微信接口: FAIL -", exc)

    try:
        cands = rss.collect(config)
        print("RSS 候选:", len(cands), "条")
    except Exception as exc:  # noqa: BLE001
        print("RSS: FAIL -", exc)
    return 0


def cmd_plan(config) -> int:
    plan = scheduler.build_daily_plan(config)
    for p in plan:
        print(datetime.fromtimestamp(p.ts).strftime("%Y-%m-%d %H:%M:%S"))
    return 0


def cmd_once(config, dry: bool = False) -> int:
    from .pipeline import Pipeline

    pipe = Pipeline(config)
    if dry:
        res = pipe.dry_run()
        print(json.dumps({k: v for k, v in res.items() if k != "html"},
                         ensure_ascii=False, indent=2))
        print("HTML 长度:", len(res["html"]))
        return 0

    run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid.uuid4().hex[:6]
    res = pipe.run_once(run_id, int(time.time()))
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0 if res.get("draft_media_id") else 1


def _window_ts(config, day) -> tuple[int, int]:
    """返回当天执行窗口的起止时间戳。"""
    sh, sm = (int(x) for x in str(config.get("schedule.window_start", "08:00")).split(":"))
    eh, em = (int(x) for x in str(config.get("schedule.window_end", "23:00")).split(":"))
    base = datetime.combine(day, datetime.min.time())
    return (int(base.replace(hour=sh, minute=sm).timestamp()),
            int(base.replace(hour=eh, minute=em).timestamp()))


def _execute(pipe, point) -> None:
    run_id = datetime.fromtimestamp(point.ts).strftime("%Y%m%d-%H%M") + "-" + uuid.uuid4().hex[:6]
    log.info("触发执行 run=%s（计划点 %s）", run_id,
             datetime.fromtimestamp(point.ts).strftime("%m-%d %H:%M:%S"))
    try:
        pipe.run_once(run_id, point.ts)
    except Exception as exc:  # noqa: BLE001
        log.error("执行异常: %s", exc)


def cmd_serve(config) -> int:
    from .pipeline import Pipeline

    pipe = Pipeline(config)
    catch_up = bool(config.get("schedule.catch_up", True))
    need_per_day = int(config.get("schedule.runs_per_day_min", 1))

    day = datetime.now().date()
    queue = list(scheduler.build_daily_plan(config))
    log.info("常驻调度启动，时区 %s，今日 %d 个计划点", config.timezone, len(queue))
    for p in queue:
        log.info("计划点 %s", datetime.fromtimestamp(p.ts).strftime("%H:%M:%S"))

    while True:
        now = datetime.now()
        if now.date() != day:
            day = now.date()
            queue = list(scheduler.build_daily_plan(config))
            log.info("新的一天 %s，重新生成 %d 个计划点", day, len(queue))
            for p in queue:
                log.info("计划点 %s", datetime.fromtimestamp(p.ts).strftime("%H:%M:%S"))

        now_ts = int(time.time())
        start_ts, end_ts = _window_ts(config, day)

        # 今日额度已满（例如进程重启后重排计划），不再补发，避免超过每日上限
        max_per_day = int(config.get("schedule.runs_per_day_max", 2))
        if queue and pipe.store.runs_between(start_ts, end_ts, status="ok") >= max_per_day:
            log.info("今日已成功 %d 篇，达到每日上限 %d，剩余计划点不再执行",
                     max_per_day, max_per_day)
            queue = []

        pending = sorted([p for p in queue if p.ts > now_ts], key=lambda p: p.ts)
        overdue = [p for p in queue if p.ts <= now_ts]

        # 补跑：窗口内、错过计划点、且今日成功次数未达标
        if not pending and overdue and catch_up and now_ts < end_ts:
            done = pipe.store.runs_between(start_ts, end_ts, status="ok")
            target = next((p for p in sorted(overdue, key=lambda p: p.ts, reverse=True)
                           if not pipe.store.planned_at_taken(p.ts)), None)
            if done < need_per_day and target is not None:
                log.info("窗口内存在错过计划点，立即补跑（今日已成功 %d/%d）", done, need_per_day)
                _execute(pipe, target)
                queue = [p for p in queue if p is not target]
                time.sleep(30)
                continue

        if not pending:
            # 今日已无待执行点，睡到明天窗口起点
            wake = datetime.fromtimestamp(start_ts) + timedelta(days=1)
            sleep_s = max(60, int((wake - datetime.now()).total_seconds()))
            log.info("今日任务已全部排完，休眠 %d 分钟", sleep_s // 60)
            time.sleep(min(sleep_s, 1800))
            continue

        nxt = pending[0]
        wait = nxt.ts - now_ts
        if wait > 0:
            log.info("下一次执行 %s（等待 %d 分钟）",
                     datetime.fromtimestamp(nxt.ts).strftime("%H:%M:%S"), wait // 60)
            time.sleep(min(wait, 300))
            continue

        _execute(pipe, nxt)
        queue = [p for p in queue if p is not nxt]
        time.sleep(30)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="公众号自动写作-草稿流水线")
    parser.add_argument("--config", default=None)
    parser.add_argument("--once", action="store_true", help="立即执行一次")
    parser.add_argument("--dry-run", action="store_true", help="只生成不发布")
    parser.add_argument("--plan", action="store_true", help="打印今日计划")
    parser.add_argument("--probe", action="store_true", help="环境自检")
    args = parser.parse_args(argv)

    setup("INFO")
    try:
        config = load_config(args.config)
    except ConfigError as exc:
        log.error("配置加载失败: %s", exc)
        return 2

    if args.probe:
        return cmd_probe(config)
    if args.plan:
        return cmd_plan(config)
    if args.dry_run:
        return cmd_once(config, dry=True)
    if args.once:
        return cmd_once(config, dry=False)
    return cmd_serve(config)


if __name__ == "__main__":
    sys.exit(main())
