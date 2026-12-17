# -*- coding: utf-8 -*-
"""设计系统 · Design Tokens（v4.6 界面重做 · FlClash Liquid Glass）。

设计语言（对照 concord-net/FlClash · prism_ui）
  - 主色：FlClash 内置强调色蓝 #007AFF（Material You vivid），深色提亮为 #5B9BFF。
  - 表面：带微蓝调的中性色按 tone 分层（深色 page 6 → card 15 → block 21，
    浅色 page 94 → card 98），卡片靠明度差与玻璃高光边缘分层，不画外阴影。
  - 液态玻璃：卡片顶部 1px 镜面高光 + 低对比玻璃包边；按钮/主卡带斜向
    高光扫过与按压缩放；圆形主操作带柔和光晕/呼吸；无任何外部投影。
  - 圆角：卡片 32、次级面板 24、控件/按钮胶囊；侧栏导航项 40px 高、圆角 10。
  - 文字：页面标题 24、指标数字 28、卡片标题 13–15、正文 14、说明 12。

命名约定
    C_*  颜色（config.py 里展开为模块级常量，兼容旧引用）
    FS.* 字号阶梯
    FW.* 字重
    R.*  圆角
    SP.* 间距
    H.*  控件高度
    AN.* 动效（帧间隔 / 帧数）
"""
# 字体族（运行时由 widgets 探测可用字体；此处仅作说明与兜底）
FONT_FAMILY = "MiSans"          # 首选；缺失时回退 HarmonyOS Sans SC → 微软雅黑 UI
MONO_FAMILY = "Cascadia Mono"   # 首选；缺失时回退 Consolas

# ---------------------------------------------------------------- 颜色
DARK = {
    # 背景层（微蓝调中性色，逐层提亮）
    "BG":            "#0e1015",   # 窗口最底 / 页面底（tone 6）
    "BG_ALT":        "#13161d",   # 列表底 / 内嵌块底
    "SIDEBAR":       "#151922",   # 侧栏 chrome（tone 10）
    "CARD":          "#1b1f2a",   # 卡片 / 一级面板（tone 15）
    "CARD_HOV":      "#232836",   # 卡片悬停（tone 18）
    "INPUT":         "#262c3a",   # 输入框 / 分段轨道 / 内嵌块（tone 21）
    "SURFACE":       "#1b1f2a",
    "SURFACE_2":     "#151922",
    "SURFACE_3":     "#262c3a",
    "SURFACE_HOV":   "#232836",

    # 发丝线（弱 → 强）
    "HAIRLINE":      "#262c39",
    "HAIRLINE_2":    "#333a4b",
    "RIM":           "#4a546a",
    "LINE":          "#262c39",
    "LINE_2":        "#333a4b",
    "LINE_3":        "#4a546a",

    # 文字（4 档，按 WCAG AA 校准）
    "TEXT":          "#f4f6fb",
    "TEXT_2":        "#cdd5e4",
    "TEXT_3":        "#99a4ba",
    "TEXT_4":        "#6d788e",

    # 语义色
    "PRIMARY":       "#5b9bff",
    "PRIMARY_HOV":   "#74adff",
    "PRIMARY_SOFT":  "#1a2b4d",   # primaryContainer（tone 30）
    "SUCCESS":       "#63d8a5",
    "SUCCESS_SOFT":  "#14352a",
    "WARN":          "#f5ba63",
    "WARN_SOFT":     "#3a2b13",
    "DANGER":        "#ff8a92",
    "DANGER_SOFT":   "#3c1a20",
    "INFO":          "#7cc8ff",

    # 图表 / 液态玻璃
    "SERIES_2":      "#6f86b8",
    "GLASS_HL":      "#ffffff",
    "GLASS_RIM":     "#3d4960",
    "GLASS_SHEEN":   "#9cc2ff",
    "HL":            "#ffffff",
    "SHADOW":        "#000000",
    "RIM_GLOW":      "#7fb2ff",
}

LIGHT = {
    "BG":            "#f2f5fb",
    "BG_ALT":        "#f7f9fe",
    "SIDEBAR":       "#edf1f8",
    "CARD":          "#ffffff",
    "CARD_HOV":      "#f3f6fd",
    "INPUT":         "#e9eef7",
    "SURFACE":       "#ffffff",
    "SURFACE_2":     "#edf1f8",
    "SURFACE_3":     "#e9eef7",
    "SURFACE_HOV":   "#f3f6fd",

    "HAIRLINE":      "#e2e8f2",
    "HAIRLINE_2":    "#d3dcea",
    "RIM":           "#b8c4d8",
    "LINE":          "#e2e8f2",
    "LINE_2":        "#d3dcea",
    "LINE_3":        "#b8c4d8",

    "TEXT":          "#111827",
    "TEXT_2":        "#39445a",
    "TEXT_3":        "#68748c",
    "TEXT_4":        "#96a1b7",

    "PRIMARY":       "#007aff",
    "PRIMARY_HOV":   "#0068db",
    "PRIMARY_SOFT":  "#d9ebff",
    "SUCCESS":       "#0f7b55",
    "SUCCESS_SOFT":  "#d3f5e7",
    "WARN":          "#965a00",
    "WARN_SOFT":     "#ffeac4",
    "DANGER":        "#c42b38",
    "DANGER_SOFT":   "#ffe0e3",
    "INFO":          "#1f6fa8",

    "SERIES_2":      "#8fb9ff",
    "GLASS_HL":      "#ffffff",
    "GLASS_RIM":     "#c4d7f5",
    "GLASS_SHEEN":   "#0a84ff",
    "HL":            "#ffffff",
    "SHADOW":        "#1f2a44",
    "RIM_GLOW":      "#007aff",
}


# ---------------------------------------------------------------- 字体阶梯
class FS:
    """字号阶梯（pt）。对齐 FlClash/iOS 的动态字体层级。"""
    DISPLAY = 32    # 欢迎页主标题
    HERO    = 28    # 状态卡 / 指标大数字
    H1      = 24    # 页面主标题
    H2      = 18    # 区块标题
    H3      = 15    # 卡片标题 / 大按钮
    BODY    = 14    # 正文
    BODY_S  = 13    # 次要正文
    CAPTION = 12    # 说明 / 徽章
    MICRO   = 11    # 极小标注
    NUM     = 16    # 卡片内数值
    NUM_LG  = 24    # 卡片大数字（FlClash 卡片主数值）
    METRIC  = 26    # 指标数值（仪表盘卡片）


class FW:
    NORMAL = "normal"
    BOLD   = "bold"


# ---------------------------------------------------------------- 圆角
class R:
    XS = 6
    SM = 10
    MD = 14
    LG = 20
    XL = 24
    XXL = 32      # FlClash 仪表盘大卡片
    PILL = 999


# ---------------------------------------------------------------- 间距
class SP:
    XXS = 2
    XS  = 4
    SM  = 8
    MD  = 12
    LG  = 16
    XL  = 22
    XXL = 30


# ---------------------------------------------------------------- 控件高度
class H:
    BTN_LG  = 44    # 主操作（扫描 / 清理）
    BTN_MD  = 36    # 工具栏次级
    BTN_SM  = 30    # 卡片内 / 对话框
    INPUT   = 40
    NAV     = 40    # 侧边栏导航项（FlClash 40）
    HEADER  = 58    # 主区页头
    HERO    = 164   # 仪表盘顶部状态行
    CONTROL = 64    # 操作条卡片
    TOOLBAR = 76    # 兼容旧令牌
    STATUS  = 40    # 状态栏


# ---------------------------------------------------------------- 动效
class AN:
    """动效参数：帧间隔越大越省 CPU，帧数越少越省。

    165Hz 屏上一帧 6.06ms，若动效帧间隔 <16ms 就会与滚动抢主线程，
    因此交互动效统一 >= 16ms，且帧数 <= 6。
    """
    HOVER_FRAMES = 5
    HOVER_DELAY  = 18
    FADE_FRAMES  = 5
    FADE_DELAY   = 20
    SHEEN_FRAMES = 6      # 液态玻璃高光扫过
    SHEEN_DELAY  = 16
    SLIDE_FRAMES = 5      # 滑块 / 指示器位移


# ---------------------------------------------------------------- 主题装载
THEMES = {"dark": DARK, "light": LIGHT}
CURRENT = "dark"


def tokens(theme_name):
    """返回指定主题的令牌字典。"""
    return THEMES.get(theme_name, DARK)
