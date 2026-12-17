"""告警通知：Webhook 优先，未配置则只打日志。"""
from __future__ import annotations

import os
from typing import Any, Dict

import requests

from ..log import get

log = get("notify")


class Notifier:
    def __init__(self, config):
        self.enabled = bool(config.get("notify.enabled", True))
        self.webhook = (os.environ.get("WEBHOOK_URL") or "").strip()

    def send(self, title: str, lines: list[str]) -> None:
        text = title + "\n" + "\n".join(f"- {l}" for l in lines if l)
        log.info("通知: %s", text.replace("\n", " | "))
        if not self.enabled or not self.webhook:
            return
        try:
            payload: Dict[str, Any] = {
                "msgtype": "text",
                "text": {"content": text},
            }
            requests.post(self.webhook, json=payload, timeout=15)
        except Exception as exc:  # noqa: BLE001
            log.warning("Webhook 推送失败: %s", exc)

    def success(self, title: str, detail: Dict[str, Any]) -> None:
        self.send("公众号草稿已生成", [
            f"标题：{title}",
            f"草稿 media_id：{detail.get('draft_media_id', '-')}",
            f"配图：封面 1 张 / 正文 {detail.get('inline_count', 0)} 张",
            "状态：已进草稿箱，等待人工发表",
        ])

    def failure(self, stage: str, error: str) -> None:
        self.send("公众号流水线失败", [f"阶段：{stage}", f"错误：{error[:300]}"])
