"""LLM 客户端：OpenAI 兼容协议，DeepSeek 主 / Qwen 备用。"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List

import requests

from ..config import Config, ConfigError
from ..log import get

log = get("llm")


class LlmError(RuntimeError):
    pass


@dataclass
class ChatResult:
    text: str
    provider: str
    model: str
    usage: Dict[str, Any]


class LlmClient:
    def __init__(self, config: Config):
        self.config = config

    def _call(self, provider: str, messages: List[Dict[str, str]],
              temperature: float, max_tokens: int) -> ChatResult:
        cred = self.config.llm_credential(provider)
        if not cred.api_key:
            raise LlmError(f"{provider} 缺少 API Key")

        url = cred.base_url.rstrip("/") + "/chat/completions"
        payload = {
            "model": cred.model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False,
        }
        headers = {
            "Authorization": f"Bearer {cred.api_key}",
            "Content-Type": "application/json",
        }
        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=180)
        except requests.RequestException as exc:
            raise LlmError(f"{provider} 请求异常: {exc}") from exc

        if resp.status_code >= 400:
            body = resp.text[:400]
            raise LlmError(f"{provider} 返回 {resp.status_code}: {body}")

        try:
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError) as exc:
            raise LlmError(f"{provider} 返回结构异常: {resp.text[:300]}") from exc

        return ChatResult(
            text=text.strip(),
            provider=provider,
            model=cred.model,
            usage=data.get("usage", {}),
        )

    def chat(self, messages: List[Dict[str, str]],
             temperature: float | None = None,
             max_tokens: int | None = None) -> ChatResult:
        primary = str(self.config.get("writer.provider", "deepseek"))
        fallback = str(self.config.get("writer.fallback_provider", "") or "")
        temp = float(self.config.get("writer.temperature", 0.85)
                     if temperature is None else temperature)
        mt = int(self.config.get("writer.max_tokens", 4000)
                 if max_tokens is None else max_tokens)

        chain = [primary] + ([fallback] if fallback and fallback != primary else [])
        last_err: Exception | None = None
        for provider in chain:
            try:
                result = self._call(provider, messages, temp, mt)
                log.info("模型调用成功 provider=%s model=%s tokens=%s",
                         result.provider, result.model, result.usage.get("total_tokens"))
                return result
            except (LlmError, ConfigError) as exc:
                last_err = exc
                log.warning("provider=%s 调用失败: %s", provider, exc)
        raise LlmError(f"全部模型均失败: {last_err}")
