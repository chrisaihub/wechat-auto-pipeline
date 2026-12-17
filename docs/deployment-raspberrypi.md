# 树莓派部署说明

记录实际部署到 Raspberry Pi（Debian 13 trixie / aarch64）的过程与坑。

## 环境前提

| 项 | 值 |
|----|----|
| 架构 | `aarch64` |
| 系统 | Debian GNU/Linux 13 (trixie) |
| Docker | 29.6.2 |
| 磁盘 | 57G，可用约 50G |
| 内存 | 3.8G |
| 时区 | Asia/Shanghai |

## 为什么用 Docker 而不是 venv

树莓派上已经跑了十多个容器（caddy、cloudflared、syncthing 等），
再往宿主机装一堆 Python 包和 chromium，会和现有服务抢依赖。
容器化之后 chromium、字体、Python 依赖全在镜像里，宿主机零侵入，
升级也只是 rebuild。

## 镜像内容

`python:3.12-slim-bookworm` + 三个 apt 包：

- `chromium` — Debian 官方 arm64 构建，用于 HTML 转图
- `fonts-noto-cjk` — 中文字体，没有它渲染出来的图全是方块
- `tzdata` — 时区

**没有装 playwright。** 静态 HTML 渲染不需要浏览器自动化框架，
`chromium --headless=new --screenshot=xxx.png` 一行命令就够，镜像小一半，
也不会因为 playwright 对 arm64 的支持版本差异出问题。

## 部署步骤

```bash
# 1. 目录
mkdir -p /home/chris/data/wechat-auto/{articles,images}

# 2. 拉代码
cd /home/chris/data
git clone https://github.com/chrisaihub/wechat-auto-pipeline.git
cd wechat-auto-pipeline/linux

# 3. 凭据（只写在树莓派本地）
cp .env.example .env
chmod 600 .env
vi .env            # WECHAT_APPID / WECHAT_APPSECRET / DEEPSEEK_API_KEY ...

# 4. 流程配置
cp config/config.example.yaml config/config.yaml

# 5. 构建与自检
cd deploy
make build
make probe
```

`make probe` 会依次验证：配置加载 → chromium 版本 → 微信 token → 草稿总数 → RSS 候选数量。
任何一项 FAIL 都不要继续。

```bash
# 6. 实跑一次
make once

# 7. 转常驻
make up
make logs
```

## IP 白名单（最容易卡住的一步）

微信接口要求调用方公网出口 IP 在后台白名单内。树莓派与 Windows 家用网络出口 IP 相同，
所以先前在 Windows 上调通用过的 IP，树莓派直接可用，不需要改。

换网络（宽带重播、换运营商、上 4G 备份链路）后出口 IP 会变，接口会返回
`40164 invalid ip`，重新查 IP 加白名单即可：

```bash
curl -s https://ifconfig.me; echo
```

## 常见问题

**`make probe` 里 chromium 显示 not found**
镜像没重建。`docker compose build --no-cache` 后重试。

**图片中文全变方块**
缺 `fonts-noto-cjk`。确认 Dockerfile 里字体包已安装且镜像重新构建。

**token 反复失效**
同时跑了两个实例。微信 access_token 是全局唯一，后取的会把先取的踢掉。
`docker compose down` 后只留一个容器。

**容器重启后当天任务没跑**
`schedule.catch_up: true` 时会把当天窗口内已过但未执行的点补跑；
`runs.planned_at` 保证已执行的点不会重复。

**内存吃紧**
chromium 单次渲染峰值约 200–300MB，执行完就退出。若同时跑了其他重容器，
把 `image.cover_engine` 设为 `pillow` 可完全绕开 chromium。

## 升级

```bash
cd /home/chris/data/wechat-auto-pipeline
git pull
cd linux/deploy && make build && make up
```

数据在 `/home/chris/data/wechat-auto/`，不在镜像里，重建不丢。
