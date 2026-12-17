# Windows RPA 分支到底用了什么

这份文档解释 `windows/` 目录的实现方式，以及**为什么它没有成为生产路径**。

## 一句话

Playwright 只负责「看」，Humanizer 只负责「算」，CDP 只负责「发」，Scheduler 只负责「等」。

四者解耦，任何一个环节都能单独替换。

## 为什么不用 `page.click()`

Playwright 自带的 `click()` 会生成轨迹几乎为直线的鼠标移动、固定间隔的按压、
以及带 `cdp` 痕迹的事件序列。这类动作在行为分析里非常显眼。

所以要拆开：用 Playwright 找元素、拿坐标、读 DOM 状态——这些是「看」，
不产生输入事件，没有痕迹问题；但输入事件全部改由自己通过 CDP 发。

## 四层职责

### 1. Playwright：看

```python
element = page.query_selector("button.editor-btn")
box = element.bounding_box()          # {x, y, width, height}
state = page.evaluate("...")          # DOM 状态、滚动高度、元素可见性
page.screenshot(path="state.png")     # 视觉留证
```

产出：目标元素的 bbox（点击落点范围）、页面状态、截图。
**不产生任何输入事件。**

### 2. Humanizer：算

纯数学模块，输入坐标与参数，输出一串拟人化的动作序列。

| 模块 | 作用 |
|------|------|
| `pointer.py` | 贝塞尔轨迹生成：起点到终点之间插入控制点，输出中间采样点 |
| `timing.py` | 停留时长、按键间隔：按字数与随机分布拟合 |
| `scroll.py` | 分段滚动：惯性衰减曲线，不是一次性滚到底 |
| `reading.py` | 阅读节奏：按段落长度估算停留时间 |
| `text_input.py` | 打字节奏：字符间随机延迟，偶发停顿 |
| `session.py` | 会话状态机：操作路径不走固定序列 |

实测数据（`tools/` 下脚本产出）：

| 指标 | 结果 |
|------|------|
| 轨迹平均偏离直线距离 | 30.08 px |
| 500 次点击命中中心 2px 内 | 15 次（3.0%） |
| 停留时长与字数相关系数 | r = 0.897 |
| 300 次会话中出现过的操作路径 | 6 种 |
| 等待时长 | 中位 1.19s / 均值 1.34s / 最大 5.85s |

也就是说：点击落点不是精确瞄准中心，而是像人一样落在按钮内随机位置；
打字慢的地方确实是长文本；等待不是固定 sleep。

### 3. CDP：发

通过 Chrome DevTools Protocol 直接发送低级事件：

```
Input.dispatchMouseEvent   type=mouseMoved / mousePressed / mouseReleased
Input.dispatchKeyEvent     type=keyDown / keyUp / char
Input.insertText           整段文本插入
```

按 Humanizer 算出的轨迹逐点发送 `mouseMoved`，在终点发 `mousePressed` + `mouseReleased`，
按住时长同样由 `timing.py` 决定。

### 4. Scheduler：等

决定「什么时候开始这次会话」。不是定时任务，而是按日常活跃时段随机。

## 完整发布流程

```
publish_flow.py
  ├─ 打开公众号后台（复用已登录的 Edge 用户数据目录）
  ├─ 新建图文 → 填标题 → 粘贴正文 HTML
  ├─ 上传封面（CDP 的 DOM.setFileInputFiles）
  ├─ 保存草稿
  └─ 截图留证 + 写审计日志
```

`publish_observer.py` 在旁边并行观察页面状态（网络请求、DOM 变化、按钮文案），
用来判断每一步是否真的成功，而不是只看有没有抛异常。

## 为什么最终没有把它当作生产路径

这是这个仓库里最值得写下来的部分。

在另一个项目（小红书内容发布）上做过完整验证：用这套模拟键鼠方案发布内容，
账号被判为「AI 托管」，禁发 7 天。

复盘结论：

1. **动作节奏不是决定因素**。把动作放慢、抖动加大之后，行为特征确实更接近人类，
   但账号还是被判了。说明检测点不在动作层。
2. **真正的检测在账号画像与内容指纹**。发布频率、内容相似度、设备指纹、
   行为-内容关联性——这些是 RPA 层改不了的。
3. **绕不过去的东西不该硬绕**。对抗检测是一个无底洞，且违反平台条款。

所以最终的架构选择是：

- **Windows 分支**：保留为研究实现。可以跑，可以观察，可以用来理解浏览器交互，
  不作为长期生产路径。
- **Linux 分支**：剥离全部 RPA，走官方 API。只调两个接口，不碰浏览器，
  不做任何伪装。合规、稳定、可维护。

## 这个转向的意义

不是「RPA 做不出来」，而是「做出来了也不该用在这个场景」。

官方 API 能给的东西（稳定、合法、不封号）远大于 RPA 能给的东西（能操作没有 API 的界面）。
在有 API 的地方用 API，在没有 API 的地方——先想清楚这事该不该自动化。

## 目录对应

| 文件 | 职责 |
|------|------|
| `rpa/cdp_client.py` | CDP 连接与事件发送 |
| `rpa/cdp_input.py` | 鼠标/键盘事件封装 |
| `rpa/publish_flow.py` | 完整发布流程编排 |
| `rpa/publish_observer.py` | 流程状态观察 |
| `rpa/warmth_browse.py` | 单账号暖场浏览 |
| `humanizer/pointer.py` | 轨迹生成 |
| `humanizer/timing.py` | 时长分布 |
| `humanizer/scroll.py` | 滚动曲线 |
| `humanizer/reading.py` | 阅读节奏 |
| `humanizer/text_input.py` | 打字节奏 |
| `humanizer/session.py` | 会话状态机 |
| `humanizer/fsm.py` | 状态机基类 |
| `humanizer/schedule.py` | 会话调度 |
| `humanizer/config.py` | 参数集中配置 |
| `scripts/draft_push.py` | Markdown → HTML → 草稿（API 版，与 Linux 分支同源） |
