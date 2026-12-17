# wechat-auto-pipeline

微信公众号「自动写作 → 自动配图 → 自动进草稿箱」流水线。
一个仓库，两种部署形态：

| 目录 | 平台 | 形态 | 依赖浏览器 |
|------|------|------|-----------|
| [`linux/`](linux/) | 树莓派 / 任意 Linux | 官方 API 全自动，常驻 Docker | 不需要（仅 HTML 转图用 chromium 无头） |
| [`windows/`](windows/) | Windows 10 / 11 | Playwright + CDP + Humanizer 桌面 RPA | 需要 Edge / Chrome |

**核心边界：两条路径都只写进「草稿箱」，从不自动发表。**
发表动作永远留给人：打开公众号后台，确认内容，点发表，扫码。

---

## 它到底做了什么

```
RSS 订阅源（18 条 AI / 科技深度源）
        │
        ▼  打分：来源权重 + 时效 + 关键词命中
   选题池（前 5 名加权随机，SQLite 去重，不重复写同一个话题）
        │
        ▼  DeepSeek 主 / Qwen 备用
   文章（Markdown，1600–2400 字，事实分级 F1–F4）
        │
        ├─▶ 封面图    900×383   HTML + chromium 无头渲染转 PNG
        ├─▶ 正文解释图 900×500   同一套 HTML 转图管线，最多 2 张
        │
        ▼  Markdown → 公众号内联样式 HTML
   草稿箱（material/add_material 上传图片 → draft/add 建草稿）
        │
        ▼
   手机 / 后台人工确认 → 发表（需本人扫码）
```

调度不是固定 cron，而是**每天 08:00–23:00 之间随机取 1–2 个执行点**：
两次间隔强制 ≥ 3.5 小时，叠加 ±3–27 分钟抖动，避开整点附近 4 分钟。
服务重启后当天错过的点会补跑。

---

## 快速开始（树莓派 / Linux）

```bash
git clone https://github.com/chrisaihub/wechat-auto-pipeline.git
cd wechat-auto-pipeline/linux

# 1. 配置
cp .env.example .env                      # 填 AppID / AppSecret / API Key
cp config/config.example.yaml config/config.yaml

# 2. 关键一步：把运行机器的公网出口 IP 加入公众号后台 IP 白名单
curl -s https://ifconfig.me; echo
#   公众号后台 → 开发 → 基本配置 → IP 白名单

# 3. 起服务
cd deploy
make build
make probe        # 自检：配置 / chromium / 微信 token / RSS
make once         # 立刻跑一次，验证进草稿箱
make up           # 转常驻

make logs         # 看日志
```

数据落在 `/home/chris/data/wechat-auto/`：

```
├── wechat.db          选题去重 + 运行记录 + 文章台账（SQLite）
├── articles/          *.md 原稿与 *.html 渲染结果
└── images/            cover_*.png / inline*_*.png 与 token 缓存
```

`make probe` 通过后再 `make up`，不要跳过。

---

## 快速开始（Windows 分支）

见 [`windows/README.md`](windows/README.md)。Windows 分支是研究性质的完整 RPA 实现，
适合本地调试与行为分析，不建议作为长期生产路径——原因写在
[`docs/rpa-explained.md`](docs/rpa-explained.md)。

---

## 技术构成

| 层 | 选型 | 说明 |
|----|------|------|
| 采集 | `feedparser` | 单源失败不影响整体，48 小时时效窗 |
| 选题 | 自研打分 + `random.choices` | 加权随机而非永远取最高分，避免选题同质化 |
| 写作 | DeepSeek (`deepseek-chat`)，Qwen 兜底 | OpenAI 兼容协议，`requests` 直连，无 SDK 依赖 |
| 渲染 | 自研 Markdown 子集解析 | 只支持公众号需要的语法，输出纯内联样式 |
| 配图 | HTML 模板 + `chromium --headless` 截图 | 不使用浏览器自动化框架，命令行调用即可，失败降级 Pillow |
| 发布 | 微信官方 HTTP API | `material/add_material` + `draft/add` |
| 存储 | SQLite | 选题去重、运行状态、文章台账 |
| 部署 | Docker Compose | `restart: unless-stopped`，单实例 |

完整架构说明见 [`docs/architecture.md`](docs/architecture.md)。

---

## 为什么配图用「HTML 转图」而不是直接画

文字排版、字重、行距、色块这些视觉细节，用 Pillow 手动量坐标既慢又难改。
改一层 HTML 模板，标题自动换行、字号自适应、留白由 CSS 决定，
渲染结果和网页排版一致。所以封面与解释图都走同一条管线：

```
模板(templates.py) → 填充标题与要点 → chromium 无头截图(2x) → PNG
```

`image.cover_engine: html` 时走 chromium；容器里找不到 chromium 会自动
降级到 Pillow 绘制，流程不中断。

---

## 合规边界（写进代码里的，不是口号）

1. **不自动发表**。代码里没有 `freepublish`、没有 `mass/send`，只有 `draft/add`。
2. **不绕过验证**。后台发表触发扫码验证时，交由本人扫码。
3. **不做群控**。单账号、单实例、单条内容。
4. **不伪造事实**。写作提示词内置 F1–F4 事实分级；无原句支撑的内容不写入正文。
5. **凭据不入库**。`.env`、`config.yaml`、token 缓存、登录态截图全部在 `.gitignore` 内。

详见 [`docs/compliance.md`](docs/compliance.md)。

---

## 目录结构

```
.
├── linux/                  树莓派 / Linux 分支（官方 API，生产用）
│   ├── app/
│   │   ├── main.py         入口与调度循环
│   │   ├── scheduler.py    随机定时策略
│   │   ├── pipeline.py     单次任务编排
│   │   ├── feed/rss.py     RSS 采集
│   │   ├── topic/          选题打分与加权随机
│   │   ├── writer/         提示词 + LLM 调用 + 文章成型
│   │   ├── render/         Markdown 解析与公众号 HTML
│   │   ├── image/          HTML 模板 → chromium 转图（Pillow 兜底）
│   │   ├── publish/        微信接口封装
│   │   ├── store/          SQLite
│   │   └── notify/         告警
│   ├── config/config.example.yaml
│   └── deploy/             Dockerfile / docker-compose.yml / Makefile
│
├── windows/                Windows 分支（桌面 RPA，研究用）
│   ├── humanizer/          轨迹 / 时序 / 滚动 / 阅读节奏引擎
│   ├── rpa/                CDP 客户端、输入注入、发布流程、暖场浏览
│   ├── scripts/            草稿推送、封面上传
│   └── tools/              审计与探针脚本
│
├── docs/                   架构、部署、RPA 说明、合规
└── samples/                三篇样例文章
```

---

## 免责说明

本项目仅用于个人内容生产自动化。使用者需自行确保：
公众号主体资质、所用模型服务的合规性、引用内容的版权与出处，
以及所在平台的服务条款。仓库作者不对使用者的账号处置结果负责。

## License

MIT
