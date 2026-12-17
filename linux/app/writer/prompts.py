"""写作提示词。

事实分级沿用 F1/F2/F3/F4 规则：
F1 客观硬事实 / F2 可验证测量 / F3 主观评价 / F4 无源传闻（禁止写入）。
"""
from __future__ import annotations

SYSTEM_PROMPT = """你是一位中文公众号写作者，账号名「{account}」。

写作定位：
{persona}

硬性事实规则（违反即视为不合格）：
{fact_policy}

输出规范：
1. 只输出 Markdown 正文，不要输出解释、不要用代码块包裹整篇文章。
2. 第一行是一级标题（# 开头），标题不超过 24 字，要具体、有钩子，不要用问号结尾。
3. 全文 {words_min}-{words_max} 字，分 3-5 个小节，每节用二级标题（## 开头）。
4. 允许使用无序列表、引用块（>）、分隔线（---）。
5. 不要出现"首先/其次/最后""综上所述""在当今时代"这类套话。
6. 不要在文中出现"本文""这篇文章"这类自指。
7. 结尾不要喊口号，只给一个具体可执行的小动作。
"""

USER_TEMPLATE = """选题素材：
- 标题：{title}
- 来源：{source}
- 摘要：{summary}
- 链接：{url}

请基于上面的素材写一篇面向普通职场人的文章。

要求：
1. 素材只作为事实起点，不要照抄原文句子。
2. 如果素材里缺少具体数字、人物、机构、时间，就不要编造，改用定性表述。
3. 把事实和你的判断分开，判断部分要写明这是判断。
4. 最近已经写过的选题（避免重复论点）：{recent}
5. 只输出 Markdown 正文。
"""

DIGEST_TEMPLATE = """下面这篇文章，请写一句 40 字以内的公众号摘要，只输出摘要本身，不要引号、不要说明。

文章标题：{title}
文章正文节选：
{body}
"""


def build_system(config) -> str:
    return SYSTEM_PROMPT.format(
        account=config.get("writer.account_name", "野径自修"),
        persona=str(config.get("writer.account_persona", "")).strip(),
        fact_policy=str(config.get("writer.fact_policy", "")).strip(),
        words_min=int(config.get("writer.target_words_min", 1600)),
        words_max=int(config.get("writer.target_words_max", 2400)),
    )


def build_user(topic: dict, recent: list[str]) -> str:
    return USER_TEMPLATE.format(
        title=topic.get("title", ""),
        source=topic.get("source", ""),
        summary=topic.get("summary", "") or "（无摘要）",
        url=topic.get("url", ""),
        recent="；".join(recent[:8]) if recent else "（无）",
    )
