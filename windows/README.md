# Windows 分支

Windows 侧的完整实现，包含桌面 RPA 与 API 草稿推送两条路径。
**研究性质，不作为长期生产路径。** 原因见 [`../docs/rpa-explained.md`](../docs/rpa-explained.md)。

## 结构

```
humanizer/          拟人化引擎（纯计算，无 IO）
├── pointer.py      贝塞尔轨迹
├── timing.py       时长分布
├── scroll.py       惯性滚动
├── reading.py      阅读节奏
├── text_input.py   打字节奏
├── fsm.py          状态机基类
├── session.py      会话状态机
├── schedule.py     会话调度
├── config.py       参数配置
└── tests/          单元测试

rpa/                浏览器交互
├── cdp_client.py   CDP 连接
├── cdp_input.py    鼠标 / 键盘事件
├── publish_flow.py 发布流程编排
├── publish_observer.py 流程观察
└── warmth_browse.py  单账号暖场浏览

scripts/            API 路径脚本
├── draft_push.py   Markdown → HTML → 上传封面 → draft/add
└── upload_cover.py 单独上传封面

tools/              审计与探针
```

## 运行前提

- Windows 10 / 11
- Edge 或 Chrome，且已用用户数据目录登录公众号后台
- Python 3.10+
- `pip install -r requirements.txt`

## API 路径（推荐）

```powershell
python scripts/draft_push.py --md article.md --cover cover.png
```

与 Linux 分支的发布层同源，只是不常驻、不调度。
适合在 Windows 上手工挑文章、确认内容后推草稿。

## RPA 路径（研究）

```powershell
# 需先以调试端口启动浏览器，复用登录态
python rpa/publish_flow.py --headless false
```

会：打开后台 → 新建图文 → 填标题 → 粘贴正文 → 上传封面 → 保存草稿 → 截图。
全程模拟键鼠，不调用任何自动化框架的 click。

## 数据

Humanizer 实测指标见 [`../docs/rpa-explained.md`](../docs/rpa-explained.md)。
