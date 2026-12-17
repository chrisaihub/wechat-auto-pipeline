# Linux 分支（树莓派生产用）

官方 API 全自动，Docker 常驻。只写草稿箱，不自动发表。

## 结构

```
app/
├── main.py          入口：--once / --dry-run / --plan / --probe / 常驻
├── scheduler.py     随机定时（日窗口 / 最小间隔 / 抖动 / 避整点 / 补跑）
├── pipeline.py      单次编排：采集→选题→写作→配图→渲染→发布→记账
├── config.py        配置加载 + 环境变量校验
├── log.py           日志
├── feed/rss.py      RSS 采集（feedparser，单源容错）
├── topic/selector.py 打分 + 加权随机
├── writer/          prompts / llm / article
├── render/          markdown 子集解析 → 公众号内联样式 HTML
├── image/           templates / html2img / pillow_cover / factory
├── publish/wechat.py access_token / add_material / draft_add
├── store/db.py      SQLite（topics_seen / articles / runs）
└── notify/notifier.py Webhook 告警
config/
├── config.example.yaml
└── config.yaml      （本地，不入库）
deploy/
├── Dockerfile
├── docker-compose.yml
└── Makefile
```

## 常用命令

```bash
python -m app.main --probe      # 环境自检
python -m app.main --plan       # 打印今日随机计划
python -m app.main --dry-run    # 只生成，不上传不建草稿
python -m app.main --once       # 完整跑一次
python -m app.main              # 常驻调度

# 或通过 make
cd deploy && make probe / plan / dry / once / up / logs
```

## 配图

`image.cover_engine` 支持 `html` 与 `pillow`：

- `html`：模板 → chromium 无头截图，2 倍分辨率。排版由 CSS 决定，改样式改模板即可。
- `pillow`：降级路径。chromium 不可用或内存紧张时用。

`html` 模式启动时探测 chromium，渲染失败自动降级 Pillow，流程不中断。

## 关键配置项

```yaml
schedule:
  window_start: "08:00"
  window_end: "23:00"
  runs_per_day_min: 1
  runs_per_day_max: 2
  min_gap_minutes: 210      # 两次间隔至少 3.5 小时
  jitter_min_minutes: 3
  jitter_max_minutes: 27
  avoid_whole_hour_minutes: 4
  catch_up: true            # 重启后补跑当天错过的点

image:
  cover_engine: html
  chromium_bin: /usr/bin/chromium
  cover_width: 900
  cover_height: 383
  inline_count: 2

publish:
  author: "野径自修"
  # 无 freepublish —— 只写草稿
```
