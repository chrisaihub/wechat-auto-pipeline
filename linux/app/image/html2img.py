"""HTML → PNG：调用系统 chromium 无头模式截图。

选择命令行截图而不是浏览器自动化框架，原因：
1. 只做静态 HTML 渲染，不需要交互与 DOM 定位；
2. 树莓派 aarch64 上 apt 装的 chromium 官方 arm64 构建即可，无需额外浏览器内核；
3. 依赖面最小，失败时可直接降级到 Pillow。

中间 HTML 写入独立临时目录，由容器 /tmp 周期回收，进程内不主动清理。
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
import time
from pathlib import Path

from ..log import get

log = get("html2img")


class RenderError(RuntimeError):
    pass


def chromium_path(configured: str = "") -> str:
    for cand in [configured, "/usr/bin/chromium", "/usr/bin/chromium-browser",
                 "/usr/bin/google-chrome", "/usr/bin/chrome"]:
        if cand and Path(cand).exists():
            return cand
    found = shutil.which("chromium") or shutil.which("chromium-browser")
    if found:
        return found
    raise RenderError("未找到 chromium 可执行文件")


def html_to_png(html: str, out_path: str | Path, width: int, height: int,
                chromium_bin: str = "/usr/bin/chromium",
                timeout: int = 60, scale: int = 2) -> Path:
    """把整段 HTML 渲染成固定尺寸 PNG（默认 2x 缩放，保证公众号清晰度）。"""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    exe = chromium_path(chromium_bin)

    work = Path(tempfile.mkdtemp(prefix="wmp_render_"))
    src = work / f"page_{int(time.time() * 1000)}.html"
    src.write_text(html, encoding="utf-8")

    base = [
        exe,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--disable-dev-shm-usage",
        "--hide-scrollbars",
        "--force-device-scale-factor=%d" % scale,
        "--virtual-time-budget=2500",
        f"--window-size={width},{height}",
        f"--screenshot={out_path.resolve()}",
        src.as_uri(),
    ]

    last_err = ""
    variants = [base, [("--headless" if a == "--headless=new" else a) for a in base]]
    for args in variants:
        try:
            proc = subprocess.run(args, capture_output=True, timeout=timeout, text=True)
        except subprocess.TimeoutExpired:
            last_err = "chromium 渲染超时"
            continue
        except OSError as exc:
            last_err = f"chromium 调用失败: {exc}"
            continue
        if out_path.exists() and out_path.stat().st_size > 1024:
            log.info("HTML 转图成功：%s (%dx%d @%dx)", out_path.name, width, height, scale)
            return out_path
        last_err = (proc.stderr or proc.stdout or "")[:300]

    raise RenderError(f"chromium 截图失败: {last_err}")


def probe(chromium_bin: str = "/usr/bin/chromium") -> dict:
    """容器启动自检：确认 chromium 可用。"""
    try:
        exe = chromium_path(chromium_bin)
        proc = subprocess.run([exe, "--version"], capture_output=True,
                              timeout=20, text=True)
        return {"ok": True, "path": exe, "version": (proc.stdout or "").strip()}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": str(exc)}
