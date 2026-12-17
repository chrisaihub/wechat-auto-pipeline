"""配置加载：YAML 配置 + 环境变量。

约定：
- config.yaml 保存非敏感的流程配置；
- .env 保存凭据（AppSecret / API Key），只读环境变量，不落日志。
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict

import yaml


class ConfigError(RuntimeError):
    """配置缺失或非法。"""


def _env(key: str, default: str = "") -> str:
    return (os.environ.get(key) or default).strip()


@dataclass
class WechatCredential:
    appid: str
    appsecret: str

    @classmethod
    def from_env(cls) -> "WechatCredential":
        appid = _env("WECHAT_APPID")
        secret = _env("WECHAT_APPSECRET")
        if not appid or not secret:
            raise ConfigError("缺少 WECHAT_APPID / WECHAT_APPSECRET 环境变量")
        return cls(appid=appid, appsecret=secret)


@dataclass
class LlmCredential:
    provider: str
    api_key: str
    base_url: str
    model: str


@dataclass
class Config:
    raw: Dict[str, Any]
    path: Path
    env: Dict[str, str] = field(default_factory=dict)

    # ---- 便捷访问 ----
    def get(self, dotted: str, default: Any = None) -> Any:
        node: Any = self.raw
        for part in dotted.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    @property
    def timezone(self) -> str:
        return str(self.get("timezone", "Asia/Shanghai"))

    def wechat_credential(self) -> WechatCredential:
        return WechatCredential.from_env()

    def llm_credential(self, provider: str) -> LlmCredential:
        p = provider.lower()
        if p == "deepseek":
            return LlmCredential(
                provider="deepseek",
                api_key=_env("DEEPSEEK_API_KEY"),
                base_url=_env("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
                model=_env("DEEPSEEK_MODEL", "deepseek-chat"),
            )
        if p == "qwen":
            return LlmCredential(
                provider="qwen",
                api_key=_env("QWEN_API_KEY"),
                base_url=_env(
                    "QWEN_BASE_URL",
                    "https://dashscope.aliyuncs.com/compatible-mode/v1",
                ),
                model=_env("QWEN_MODEL", "qwen-plus"),
            )
        raise ConfigError(f"不支持的 provider: {provider}")

    def storage_path(self, key: str, default: str) -> Path:
        p = Path(str(self.get(f"storage.{key}", default)))
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


def load_config(path: str | None = None) -> Config:
    cfg_path = Path(path or os.environ.get("WECHAT_CONFIG", "config/config.yaml"))
    if not cfg_path.exists():
        raise ConfigError(f"配置文件不存在: {cfg_path}")
    with cfg_path.open("r", encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return Config(raw=raw, path=cfg_path)
