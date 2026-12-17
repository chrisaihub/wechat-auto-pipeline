"""Humanizer —— 人类化操作节奏引擎。

设计原则：
1. 所有随机参数集中在 config.Params，禁止业务代码写魔法数字。
2. 所有随机数来自可注入的 random.Random，保证可复现。
3. 本包不依赖 Playwright / pyautogui，纯计算，可独立单元测试。
4. 每个随机行为都必须能回答"人类为什么会这样"，而不是为了随机而随机。

层级：
    config      参数
    pointer     鼠标轨迹与点击落点（R1、R2）
    timing      等待与停顿（R3、R10）
    scroll      滚动（R4）
    reading     阅读时长（R5）
    fsm         操作顺序状态机（R6）
    schedule    发布时刻（R7）
    text_input  输入行为（R9）
    session     会话级拟人（R8）
    engine      统一门面 + 动作日志 + 周参数扰动
"""

from .config import (  # noqa: F401
    Params,
    PointerParams,
    TimingParams,
    ScrollParams,
    ReadingParams,
    TextParams,
    ScheduleParams,
    SessionParams,
)
from .engine import Humanizer  # noqa: F401
from .pointer import ClickPlan, Sample, click_point, fitts_duration_s, plan_click, plan_move  # noqa: F401
from .timing import human_delay, pre_action_hesitation, retry_backoff, roll_long_pause  # noqa: F401
from .scroll import ScrollStep, plan_scroll  # noqa: F401
from .reading import reading_time_s  # noqa: F401
from .fsm import ProbabilisticFSM, Transition, default_publish_fsm  # noqa: F401
from .schedule import drift_window, pick_publish_time  # noqa: F401
from .text_input import KeyEvent, plan_typing  # noqa: F401
from .session import SessionBehavior  # noqa: F401

__version__ = "1.0.0"