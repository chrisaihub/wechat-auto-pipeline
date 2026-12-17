# 架构说明

## 一句话概括

Linux 分支把「写什么、怎么写、怎么配图、怎么进草稿箱」拆成四个可独立替换的环节，
用 SQLite 串起来，用随机调度器决定什么时候跑；Windows 分支额外用桌面 RPA 接管
浏览器交互，模拟人在后台点「保存草稿」。

## 分层

```
┌──────────────────────────────────────────────────────────┐
│ 调度层  scheduler.py                                     │
│ 日窗口随机取点 / 最小间隔 / 抖动 / 避开整点 / 补跑        │
└────────────────────────┬─────────────────────────────────┘
                         ▼
┌──────────────────────────────────────────────────────────┐
│ 流水线层  pipeline.py                                    │
│ 采集 → 选题 → 写作 → 配图 → 渲染 → 发布 → 记账 → 告警   │
└───┬──────────┬──────────┬──────────┬──────────┬──────────┘
    ▼          ▼          ▼          ▼          ▼
 feed/      topic/     writer/    image/     publish/
 RSS 采集   打分选题   LLM 写作    HTML 转图  微信 API
              │                      │
              └────── store/ ────────┘
                     SQLite
```

## 各层职责与关键决策

### 调度层

不写死 cron。理由是固定时刻发文会让账号行为高度规律，且不利于内容质量——
有时候当天没有值得写的选题，硬凑一篇反而伤号。

策略参数全部在 `config.yaml` 的 `schedule` 段（窗口、次数、最小间隔、抖动、避整点、补跑）。
`build_daily_plan()` 每天生成一次计划，`cmd_serve()` 轮询执行。

### 采集层

`feedparser` 抓 18 条订阅源，只保留 48 小时内条目，单源异常只打 warning 不中断。
摘要做 HTML 标签剥离后截断 500 字，不做任何「补全」——写不出来就是没有。

### 选题层

打分公式：

```
score = 来源权重 × w_source
      + max(0, 2 - 小时龄/24) × w_freshness
      + min(关键词命中数, 4) × w_keyword
      - 负面词惩罚（招聘/招标/广告/抽奖…）
```

取前 5 名，用 `random.choices(weights=score)` 加权随机取 1 条，不是永远拿第一名。
理由：纯粹取最高分会持续选择同类型热点，导致文章论点重复（这是上一批稿子的实际问题）。

`topics_seen` 表记录所有见过的话题，已使用的直接过滤，避免重复。

### 写作层

提示词内置三项约束：

1. 账号定位（`writer.account_persona`）
2. 事实分级策略（`writer.fact_policy`，F1–F4）
3. 最近写过的标题列表（避免重复论点）

模型调用走 OpenAI 兼容协议，主 provider 失败自动切备用。
摘要单独一次调用生成（低温度、短 max_tokens），失败则用正文首段截断兜底。

### 渲染层

不引入 `markdown` 库。原因：第三方库产出的 HTML 带 class 不带内联样式，
公众号编辑器会全部丢弃，必须在外面再包一层清洗。自写下标子集解析器反而更直接——
只支持标题、列表、引用、分隔线、段落、加粗、行内代码、链接，直接输出内联 style。

一级标题被丢弃（标题走草稿的 `title` 字段，正文重复出现会很难看）。

### 配图层

见 README 的「为什么配图用 HTML 转图」。

正文解释图的内容**不调用模型生成**，而是从文章结构里抽取：
遍历二级/三级标题下的列表项，取至少有 2 条列表项的小节，做成要点卡片。

### 发布层

```
GET  /cgi-bin/token                       取 access_token（缓存，提前 5 分钟续期）
POST /cgi-bin/material/add_material       上传封面与正文图，拿 media_id / url
POST /cgi-bin/draft/add                   建草稿
```

错误码 40001 / 40014 / 42001 / 42007 视为 token 失效，强制刷新后重试一次。
其余错误直接抛出，由 pipeline 记录并告警。

**没有 freepublish，没有 mass/send。**

## 数据模型

```sql
topics_seen(url_hash PK, url, title, source, score, used, first_seen, used_at)
articles(id PK, run_id, topic_title, topic_url, source, title, digest,
         md_path, html_path, cover_path, media_id, draft_media_id,
         status, error, created_at)
runs(run_id PK, planned_at, started_at, finished_at, status, detail)
```

`runs.planned_at` 保证同一个计划点不会被执行两次（重启后补跑也安全）。

## 失败处理

| 阶段 | 失败后果 | 处理 |
|------|---------|------|
| feed | 全源为空 | 本轮失败，不写稿，告警 |
| topic | 池为空 | 放行历史候选重新打分 |
| writer | 主模型失败 | 切备用模型；均失败则本轮失败 |
| image | chromium 不可用 | 降级 Pillow，流程继续 |
| upload | 图片上传失败 | 本轮失败，草稿不生成（避免无封面草稿） |
| publish | 建草稿失败 | 记录错误与 trace，告警 |
