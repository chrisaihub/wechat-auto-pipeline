"""单次任务编排：选题 → 写作 → 配图 → 渲染 → 存草稿。"""
from __future__ import annotations

import hashlib
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from .config import Config
from .feed import rss
from .image.factory import ImageFactory
from .log import get
from .notify.notifier import Notifier
from .publish.wechat import WechatClient, WechatError
from .render.html import Renderer
from .store.db import Store
from .topic import selector
from .writer.article import ArticleWriter

log = get("pipeline")


class Pipeline:
    def __init__(self, config: Config):
        self.config = config
        self.store = Store(config.storage_path("db_path", "/data/wechat.db"))
        self.notifier = Notifier(config)

        self.article_dir = Path(str(config.get("storage.article_dir", "/data/articles")))
        self.article_dir.mkdir(parents=True, exist_ok=True)
        self.image_dir = Path(str(config.get("storage.image_dir", "/data/images")))
        self.image_dir.mkdir(parents=True, exist_ok=True)

        self.images = ImageFactory(config, self.image_dir)
        self.renderer = Renderer(config)

    # ---------------- 主流程 ----------------
    def run_once(self, run_id: str, planned_at: int) -> Dict[str, Any]:
        stage = "feed"
        self.store.start_run(run_id, planned_at)
        log.info("===== 开始执行 run=%s =====", run_id)
        try:
            # 1. 采集
            candidates = rss.collect(self.config)
            if not candidates:
                raise RuntimeError("全部订阅源均无有效条目")

            # 2. 选题
            stage = "topic"
            self.store.mark_seen(candidates)
            topic = selector.select(self.config, self.store, candidates)
            if not topic:
                raise RuntimeError("选题为空")

            # 3. 写作
            stage = "writer"
            writer = ArticleWriter(self.config)
            recent = self.store.recent_titles(30)
            article = writer.write(topic, recent)

            slug = hashlib.sha256(
                f"{article.title}{time.time()}".encode("utf-8")).hexdigest()[:10]

            md_rel = self.article_dir / f"{datetime.now():%Y%m%d_%H%M%S}_{slug}.md"
            md_rel.write_text(
                f"<!-- topic: {topic.get('title')} | {topic.get('url')} -->\n"
                f"{article.markdown}\n",
                encoding="utf-8",
            )

            article_id = self.store.save_article({
                "run_id": run_id,
                "topic_title": topic.get("title", ""),
                "topic_url": topic.get("url", ""),
                "source": topic.get("source", ""),
                "title": article.title,
                "digest": article.digest,
                "md_path": str(md_rel),
                "status": "written",
            })
            self.store.mark_used(topic["url_hash"])

            # 4. 配图（封面 + 正文解释图）
            stage = "image"
            account = str(self.config.get("writer.account_name", "野径自修"))
            cover = self.images.make_cover(article.title, account, slug)

            inline_limit = int(self.config.get("image.inline_count", 2))
            _, body_only = self._split_title(article.markdown)
            plans = self.images.plan_inline_blocks(body_only, article.title, inline_limit)
            inline_paths = self.images.make_inline(article.title, plans, slug)

            # 5. 上传图片拿 url，替换进正文
            stage = "upload"
            client = WechatClient(self.config, Path(
                str(self.config.get("storage.image_dir", "/data/images"))) / ".token.json")
            cover_res = client.upload_image(cover)

            figures = []
            for idx, p in enumerate(inline_paths, start=1):
                res = client.upload_image(p)
                figures.append({"src": res["url"], "caption": f"图 {idx}"})

            # 6. 渲染 HTML
            stage = "render"
            rendered = self.renderer.render(body_only, figures)
            html_rel = self.article_dir / f"{slug}.html"
            html_rel.write_text(rendered.html, encoding="utf-8")

            # 7. 存草稿
            stage = "publish"
            draft_media_id = client.add_draft(
                article.title, article.digest, rendered.html, cover_res["media_id"])

            self.store.update_article(
                article_id,
                html_path=str(html_rel),
                cover_path=str(cover),
                media_id=cover_res["media_id"],
                draft_media_id=draft_media_id,
                status="draft_ok",
            )
            self.store.finish_run(run_id, "ok", f"《{article.title}》")

            result = {
                "run_id": run_id,
                "title": article.title,
                "digest": article.digest,
                "draft_media_id": draft_media_id,
                "inline_count": len(inline_paths),
                "md_path": str(md_rel),
                "html_path": str(html_rel),
                "provider": article.provider,
            }
            log.info("===== 执行成功：%s =====", article.title)
            self.notifier.success(article.title, result)
            return result

        except (WechatError, Exception) as exc:  # noqa: BLE001
            detail = traceback.format_exc()[-1200:]
            log.error("执行失败 stage=%s: %s", stage, exc)
            self.store.finish_run(run_id, "failed", f"{stage}: {exc}")
            self.notifier.failure(stage, str(exc))
            return {"run_id": run_id, "ok": False, "stage": stage, "error": str(exc),
                    "trace": detail}

    @staticmethod
    def _split_title(markdown: str) -> tuple[str, str]:
        lines = markdown.splitlines()
        for i, line in enumerate(lines):
            if line.strip().startswith("# "):
                return line.strip()[2:].strip(), "\n".join(lines[i + 1:]).strip()
        return "", markdown.strip()

    # ---------------- 只生成不发布（调试用） ----------------
    def dry_run(self) -> Dict[str, Any]:
        candidates = rss.collect(self.config)
        self.store.mark_seen(candidates)
        topic = selector.select(self.config, self.store, candidates)
        if not topic:
            raise RuntimeError("选题为空")
        article = ArticleWriter(self.config).write(topic, self.store.recent_titles(30))
        _, body = self._split_title(article.markdown)
        slug = hashlib.sha256(article.title.encode()).hexdigest()[:10]
        cover = self.images.make_cover(
            article.title, str(self.config.get("writer.account_name", "野径自修")), slug)

        # 与正式流程一致地生成正文解释图（仅本地文件，不上传、不发布）
        inline_limit = int(self.config.get("image.inline_count", 2))
        plans = self.images.plan_inline_blocks(body, article.title, inline_limit)
        inline_paths = self.images.make_inline(article.title, plans, slug)
        figures = [{"src": p.resolve().as_uri(), "caption": f"图 {i}"}
                   for i, p in enumerate(inline_paths, start=1)]

        rendered = self.renderer.render(body, figures)
        return {
            "title": article.title,
            "digest": article.digest,
            "markdown": article.markdown,
            "html": rendered.html,
            "cover": str(cover),
            "inline_images": [str(p) for p in inline_paths],
            "plain_length": rendered.plain_length,
            "provider": article.provider,
        }
