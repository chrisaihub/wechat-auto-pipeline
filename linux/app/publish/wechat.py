"""微信公众号接口封装：access_token / 素材上传 / 草稿新增。

边界（必须严守）：
- 只调用 material/add_material 与 draft/add；
- 不调用 freepublish / mass/send，最终发表由人工在后台扫码确认。
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any, Dict

import requests

from ..config import Config
from ..log import get

log = get("wechat")

TOKEN_INVALID = {40001, 40014, 42001, 42007}


class WechatError(RuntimeError):
    def __init__(self, msg: str, code: int = -1):
        super().__init__(msg)
        self.code = code


class WechatClient:
    def __init__(self, config: Config, token_cache: Path):
        self.config = config
        self.cred = config.wechat_credential()
        self.base = str(config.get("publish.api_base", "https://api.weixin.qq.com")).rstrip("/")
        self.timeout = int(config.get("publish.request_timeout", 30))
        self.cache = Path(token_cache)
        self.cache.parent.mkdir(parents=True, exist_ok=True)

    # ---------------- token ----------------
    def _load_cached_token(self) -> str:
        if not self.cache.exists():
            return ""
        try:
            data = json.loads(self.cache.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            return ""
        if data.get("appid") != self.cred.appid:
            return ""
        if int(data.get("expires_at", 0)) - 300 > int(time.time()):
            return str(data.get("access_token", ""))
        return ""

    def _save_token(self, token: str, expires_in: int) -> None:
        payload = {
            "appid": self.cred.appid,
            "access_token": token,
            "expires_at": int(time.time()) + int(expires_in),
        }
        self.cache.write_text(json.dumps(payload), encoding="utf-8")
        try:
            self.cache.chmod(0o600)
        except OSError:
            pass

    def access_token(self, force: bool = False) -> str:
        if not force:
            cached = self._load_cached_token()
            if cached:
                return cached
        resp = requests.get(
            f"{self.base}/cgi-bin/token",
            params={
                "grant_type": "client_credential",
                "appid": self.cred.appid,
                "secret": self.cred.appsecret,
            },
            timeout=self.timeout,
        )
        data = resp.json()
        token = data.get("access_token")
        if not token:
            raise WechatError(f"获取 access_token 失败: {data}", int(data.get("errcode", -1)))
        self._save_token(token, int(data.get("expires_in", 7200)))
        log.info("access_token 获取成功，有效期 %ss", data.get("expires_in"))
        return str(token)

    # ---------------- 通用请求 ----------------
    def _request(self, method: str, path: str, retry: bool = True, **kwargs: Any) -> Dict[str, Any]:
        token = self.access_token()
        url = f"{self.base}{path}"
        params = dict(kwargs.pop("params", {}) or {})
        params["access_token"] = token

        resp = requests.request(method, url, params=params, timeout=self.timeout, **kwargs)
        try:
            data = resp.json()
        except ValueError as exc:
            raise WechatError(f"接口返回非 JSON: {resp.text[:200]}") from exc

        code = int(data.get("errcode", 0))
        if code in TOKEN_INVALID and retry:
            log.warning("token 失效(%s)，强制刷新后重试", code)
            self.access_token(force=True)
            return self._request(method, path, retry=False, params=params, **kwargs)
        if code != 0:
            raise WechatError(f"接口失败 {path}: {data}", code)
        return data

    # ---------------- 素材 ----------------
    def upload_image(self, image_path: str | Path) -> Dict[str, Any]:
        """上传图片到永久素材库，返回 {media_id, url}。"""
        p = Path(image_path)
        if not p.exists():
            raise WechatError(f"图片不存在: {p}")
        with p.open("rb") as f:
            data = self._request(
                "POST", "/cgi-bin/material/add_material",
                params={"type": "image"},
                files={"media": (p.name, f, "image/png")},
            )
        log.info("图片上传成功: %s -> media_id=%s", p.name, data.get("media_id"))
        return {"media_id": data.get("media_id", ""), "url": data.get("url", "")}

    def add_draft(self, title: str, digest: str, content_html: str,
                  thumb_media_id: str) -> str:
        """新增图文草稿，返回草稿 media_id。"""
        article = {
            "title": title,
            "author": str(self.config.get("publish.author", "")),
            "digest": digest,
            "content": content_html,
            "content_source_url": "",
            "thumb_media_id": thumb_media_id,
            "need_open_comment": int(self.config.get("publish.need_open_comment", 0)),
            "only_fans_can_comment": int(self.config.get("publish.only_fans_can_comment", 0)),
            "show_cover_pic": int(self.config.get("publish.show_cover_pic", 1)),
        }
        body = json.dumps({"articles": [article]}, ensure_ascii=False).encode("utf-8")
        data = self._request(
            "POST", "/cgi-bin/draft/add",
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
        )
        media_id = str(data.get("media_id", ""))
        log.info("草稿新增成功：《%s》 media_id=%s", title, media_id)
        return media_id

    def draft_count(self) -> int:
        data = self._request("GET", "/cgi-bin/draft/count")
        return int(data.get("total_count", 0))
