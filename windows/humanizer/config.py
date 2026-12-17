"""全部随机参数的单一来源。

改参数只改这里。生产环境建议把这些值落到 YAML，
每周微调时留痕到 humanizer_params 表，便于异常回溯。
"""
from dataclasses import dataclass, field


@dataclass(frozen=True)
class PointerParams:
    """鼠标参数（R1 轨迹 / R2 落点）。"""

    # --- R1 移动轨迹 ---
    fitts_a: float = 0.15                       # Fitts 定律常数项（秒）
    fitts_b: float = 0.10                       # Fitts 定律距离项系数
    duration_sigma: float = 0.08                # 时长乘性抖动（相对标准差）
    min_duration_s: float = 0.12
    max_duration_s: float = 2.20
    overshoot_prob: float = 0.115               # 出现过冲的概率
    overshoot_min_px: float = 3.0
    overshoot_max_px: float = 12.0
    tremor_px: float = 3.0                      # 手抖幅度（约 ±1px 标准差）
    sample_ms_min: float = 10.0                 # 采样间隔下限（对应 ~100Hz）
    sample_ms_max: float = 16.0                 # 采样间隔上限（对应 ~60Hz）
    curve_sigma_ratio: float = 0.15             # 贝塞尔控制点偏移（相对距离）

    # --- R2 点击落点与按压 ---
    click_inset_ratio: float = 0.15             # 落点内缩比例，防出界
    click_sigma_ratio: float = 0.18             # 落点高斯标准差（相对 min(w,h)）
    press_mean_ms: float = 90.0
    press_sd_ms: float = 25.0
    press_min_ms: float = 45.0
    press_max_ms: float = 220.0
    post_click_mean_ms: float = 320.0           # 点完之后的自然停顿
    post_click_sd_ms: float = 140.0


@dataclass(frozen=True)
class TimingParams:
    """等待与停顿（R3）。关键：对数正态，不是均匀分布。"""

    delay_median_s: float = 1.2                 # 常规操作间隔中位数
    delay_sigma: float = 0.5                    # 对数正态 sigma
    delay_min_s: float = 0.15
    delay_max_s: float = 8.0
    long_pause_prob: float = 0.05               # 触发长停顿的概率
    long_pause_mean_s: float = 45.0
    long_pause_sd_s: float = 20.0
    long_pause_min_s: float = 15.0
    long_pause_max_s: float = 180.0
    pre_action_mean_s: float = 8.0              # 关键动作前的犹豫
    pre_action_sd_s: float = 4.0


@dataclass(frozen=True)
class ScrollParams:
    """滚动（R4）。"""

    step_median_px: float = 380.0
    step_sigma: float = 0.45
    step_min_px: float = 60.0
    step_max_px: float = 900.0
    gap_mean_s: float = 1.8
    gap_sd_s: float = 0.9
    gap_min_s: float = 0.3
    gap_max_s: float = 6.0
    backtrack_prob: float = 0.15
    backtrack_mean_px: float = -180.0
    backtrack_sd_px: float = 90.0
    backtrack_min_px: float = -420.0
    backtrack_max_px: float = -40.0
    inertia_decay: float = 0.92                 # 连续同向滚动的衰减系数
    recheck_prob: float = 0.20                  # 读到末尾后小幅回看
    max_steps: int = 400                        # 死循环保护


@dataclass(frozen=True)
class ReadingParams:
    """阅读时长（R5）。与内容长度挂钩，不是随机数。"""

    rate_mean_cpm: float = 320.0                # 中文阅读速度（字/分钟）
    rate_sd_cpm: float = 80.0
    rate_min_cpm: float = 180.0
    rate_max_cpm: float = 600.0
    per_image_mean_s: float = 2.5
    per_image_sd_s: float = 1.2
    per_image_min_s: float = 0.5
    per_code_mean_s: float = 4.0
    per_code_sd_s: float = 2.0
    per_code_min_s: float = 1.0
    global_sd_ratio: float = 0.12               # 整体再叠一层相对抖动


@dataclass(frozen=True)
class TextParams:
    """输入行为（R9）。"""

    median_interval_s: float = 0.12
    sigma: float = 0.40
    min_interval_s: float = 0.045
    max_interval_s: float = 0.65
    typo_rate: float = 0.02                     # 每个字符打错的概率
    typo_alphabet: str = "abcdefghijklmnopqrstuvwxyz1234567890"


@dataclass(frozen=True)
class ScheduleParams:
    """发布时刻（R7）。"""

    beta_a: float = 2.0                         # Beta 分布参数，均值 0.4，偏前段
    beta_b: float = 3.0
    drift_minutes: float = 20.0                 # 窗口每周漂移幅度


@dataclass(frozen=True)
class SessionParams:
    """会话级拟人（R8）。"""

    leave_prob: float = 0.05                    # 中途被"叫走"
    leave_min_s: float = 600.0
    leave_max_s: float = 2400.0
    zone_out_prob: float = 0.03                 # 单次操作走神
    zone_out_min_s: float = 2.0
    zone_out_max_s: float = 8.0
    switch_prob: float = 0.08                   # 切走窗口再切回
    switch_min_s: float = 5.0
    switch_max_s: float = 20.0
    abandon_prob: float = 0.02                  # 当天彻底放弃


@dataclass(frozen=True)
class Params:
    pointer: PointerParams = field(default_factory=PointerParams)
    timing: TimingParams = field(default_factory=TimingParams)
    scroll: ScrollParams = field(default_factory=ScrollParams)
    reading: ReadingParams = field(default_factory=ReadingParams)
    text: TextParams = field(default_factory=TextParams)
    schedule: ScheduleParams = field(default_factory=ScheduleParams)
    session: SessionParams = field(default_factory=SessionParams)