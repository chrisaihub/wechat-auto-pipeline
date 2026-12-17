"""文章生成：选题 → Markdown → 标题/摘要/正文分离。"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Dict, List

from ..config import Config
from ..log import get
from . import prompts
from .llm import LlmClient

log = get("writer")


@dataclass
class Article:
    title: str
    digest: str
    markdown: str
    provider: str
    model: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "title": self.title,
            "digest": self.digest,
            "markdown": self.markdown,
            "provider": self.provider,
            "model": self.model,
        }


_FENCE = re.compile(r"^```(?:markdown|md)?\s*|```$", re.MULTILINE)


def _strip_fence(text: str) -> str:
    text = _FENCE.sub("", text).strip()
    return text


def _extract_title(md: str) -> tuple[str, str]:
    lines = md.splitlines()
    title = ""
    start = 0
    for i, line in enumerate(lines):
        if line.strip():
            if line.lstrip().startswith("# "):
                title = line.lstrip()[2:].strip()
                start = i + 1
            else:
                title = line.strip().lstrip("#").strip()
                start = i + 1
            break
    body = "\n".join(lines[start:]).strip()
    return title, body


def _fallback_digest(body: str, limit: int = 40) -> str:
    plain = re.sub(r"[#>*`\-]", "", body)
    plain = " ".join(plain.split())
    return plain[:limit]


class ArticleWriter:
    def __init__(self, config: Config):
        self.config = config
        self.client = LlmClient(config)

    def write(self, topic: Dict[str, Any], recent: List[str]) -> Article:
        messages = [
            {"role": "system", "content": prompts.build_system(self.config)},
            {"role": "user", "content": prompts.build_user(topic, recent)},
        ]
        result = self.client.chat(messages)
        md = _strip_fence(result.text)
        title, body = _extract_title(md)

        if not title or len(body) < 200:
            raise ValueError(f"生成内容不合格: 标题={title!r} 正文长度={len(body)}")
        if len(body) < int(self.config.get("writer.target_words_min", 1600)) * 0.5:
            log.warning("正文偏短：%d 字，仍继续", len(body))

        digest = self._make_digest(title, body)
        log.info("文章生成完成：《%s》正文 %d 字", title, len(body))
        return Article(title=title, digest=digest, markdown=md,
                       provider=result.provider, model=result.model)

    def _make_digest(self, title: str, body: str) -> str:
        try:
            res = self.client.chat(
                [{"role": "user",
                  "content": prompts.DIGEST_TEMPLATE.format(title=title, body=body[:1200])}],
                temperature=0.4, max_tokens=120,
            )
            digest = " ".join(res.text.split()).strip("“”\"' ")
            if 8 <= len(digest) <= 60:
                return digest
        except Exception as exc:  # noqa: BLE001
            log.warning("摘要生成失败，改用兜底: %s", exc)
        return _fallback_digest(body)
