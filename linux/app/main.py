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


def _today_remaining(plan, store):
    now = int(time.time())
    return [p for p in plan if p.ts >= now - 1800]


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


def cmd_serve(config) -> int:
    from .pipeline import Pipeline

    pipe = Pipeline(config)
    catch_up = bool(config.get("schedule.catch_up", True))
    log.info("常驻调度启动，时区 %s", config.timezone)

    day = datetime.now().date()
    plan = scheduler.build_daily_plan(config)
    queue = plan if catch_up else _today_remaining(plan, pipe.store)

    while True:
        now = datetime.now()
        if now.date() != day:
            day = now.date()
            plan = scheduler.build_daily_plan(config)
            queue = list(plan)
            pipe.store.mark_seen([])  # noop，保持连接

        pending = [p for p in queue if p.ts > int(time.time())]
        if not pending:
            # 今日已无待执行点，睡到明天窗口起点
            tomorrow = datetime.combine(day + timedelta(days=1), datetime.min.time())
            start_h = int(str(config.get("schedule.window_start", "08:00")).split(":")[0])
            wake = tomorrow.replace(hour=start_h)
            sleep_s = max(60, int((wake - datetime.now()).total_seconds()))
            log.info("今日任务已全部排完，休眠 %d 分钟", sleep_s // 60)
            time.sleep(min(sleep_s, 1800))
            continue

        nxt = min(pending, key=lambda p: p.ts)
        wait = nxt.ts - int(time.time())
        if wait > 0:
            log.info("下一次执行 %s（等待 %d 分钟）",
                     datetime.fromtimestamp(nxt.ts).strftime("%H:%M:%S"), wait // 60)
            time.sleep(min(wait, 300))
            continue

        run_id = datetime.fromtimestamp(nxt.ts).strftime("%Y%m%d-%H%M") + "-" + uuid.uuid4().hex[:6]
        log.info("触发执行 run=%s", run_id)
        try:
            pipe.run_once(run_id, nxt.ts)
        except Exception as exc:  # noqa: BLE001
            log.error("执行异常: %s", exc)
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
