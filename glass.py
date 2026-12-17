# -*- coding: utf-8 -*-
"""C盘垃圾清理工具 · Windows Acrylic/Mica 毛玻璃背景（iOS 风格半透明）。

给 Tk 窗口应用系统级毛玻璃：模糊窗口背后的内容并叠加色调，
配合窗口抠图透明色，实现「透过窗口看到背后应用」的 iOS 质感。

兼容性：
- Win11 22H2+：DwmSetWindowAttribute(DWMWA_SYSTEMBACKDROP_TYPE=3)（transient
  window，acrylic 风格），普通窗口生效
- 其余系统：SetWindowCompositionAttribute(ACCENT_ENABLE_ACRYLICBLURBEHIND)
- 两者都失败时返回 False，调用方回退纯色背景
"""
import ctypes
import sys
from ctypes import wintypes

from config import _logger

# Tk 窗口抠图透明键色（-transparentcolor）：选一个与任何主题色都不同的极端色，
# 避免误伤控件；窗口背景像素为该色时完全透明，露出系统毛玻璃层
TRANSPARENT_KEY = "#FF00FE"

_ACCENT_ENABLE_ACRYLICBLURBEHIND = 4
_WCA_ACCENT_POLICY = 19
_DWMWA_SYSTEMBACKDROP_TYPE = 38
_DWMSBT_TRANSIENTWINDOW = 3
_DWMWA_USE_IMMERSIVE_DARK_MODE = 20
_DWMWA_WINDOW_CORNER_PREFERENCE = 33
_DWMWA_BORDER_COLOR = 34
_DWMWA_CAPTION_COLOR = 35
_DWMWA_TEXT_COLOR = 36
_DWMWCP_ROUND = 2
_LWA_COLORKEY = 0x1


class _ACCENT_POLICY(ctypes.Structure):
    _fields_ = [("AccentState", ctypes.c_int),
                ("AccentFlags", ctypes.c_int),
                ("GradientColor", ctypes.c_uint),
                ("AnimationId", ctypes.c_int)]


class _WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [("Attribute", ctypes.c_int),
                ("Data", ctypes.c_void_p),
                ("SizeOfData", ctypes.c_size_t)]


def _top_hwnd(tk_window):
    """取 Tk 窗口真正的顶层 HWND。

    注意：Tk 的 winfo_id() 返回的是内部子窗口句柄，DWM/WCA 等系统 API
    需要顶层窗口句柄（GetAncestor GA_ROOT）。
    """
    try:
        h = int(tk_window.winfo_id())
        if not h:
            return 0
        user32 = ctypes.windll.user32
        user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
        user32.GetAncestor.restype = wintypes.HWND
        top = user32.GetAncestor(h, 2)   # GA_ROOT = 2
        return top or h
    except Exception:
        return 0


def apply_acrylic(tk_window, tint_rgb, alpha=0x9C):
    """
    给窗口应用毛玻璃效果。

    参数：
      tk_window  Tk/CTk 窗口对象
      tint_rgb  着色底色（如 "#161b2b"），会与模糊后的背景混合
      alpha     着色不透明度 0-255（0x9C≈61%：背后内容更明显）

    返回 True 表示系统级毛玻璃已应用；False 表示当前系统不支持。

    v4.4：优先走 SetWindowCompositionAttribute（可指定深色 tint），
    让深色界面在浅色系统主题下也得到深色玻璃；DWM backdrop 只作兜底。
    """
    hwnd = _top_hwnd(tk_window)
    if not hwnd or sys.platform != "win32":
        return False
    # 1) SetWindowCompositionAttribute：可自定义 tint（深浅两套主题一致）
    try:
        h = tint_rgb.lstrip("#")
        r, g, b = (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        accent = _ACCENT_POLICY()
        accent.AccentState = _ACCENT_ENABLE_ACRYLICBLURBEHIND
        accent.AccentFlags = 2
        accent.GradientColor = ((int(alpha) & 0xFF) << 24) | (b << 16) | (g << 8) | r
        data = _WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = _WCA_ACCENT_POLICY
        data.Data = ctypes.addressof(accent)
        data.SizeOfData = ctypes.sizeof(accent)
        user32 = ctypes.windll.user32
        user32.SetWindowCompositionAttribute.argtypes = [wintypes.HWND, ctypes.c_void_p]
        ok = bool(user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data)))
        if ok:
            _logger.info("毛玻璃: WCA acrylic 已应用 (hwnd=%s)", hwnd)
            return True
    except Exception:
        pass
    # 2) Win11 22H2+：DWM transient window backdrop（acrylic 风格）
    try:
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                              ctypes.c_void_p, wintypes.DWORD]
        backdrop = ctypes.c_int(_DWMSBT_TRANSIENTWINDOW)
        if dwm.DwmSetWindowAttribute(hwnd, _DWMWA_SYSTEMBACKDROP_TYPE,
                                     ctypes.byref(backdrop),
                                     ctypes.sizeof(backdrop)) == 0:
            _logger.info("毛玻璃: Win11 DWM backdrop 已应用 (hwnd=%s)", hwnd)
            return True
    except Exception:
        pass
    return False


def disable_acrylic(tk_window):
    """关闭窗口的系统级毛玻璃（WCA Acrylic / DWM backdrop 复位）。

    之前关掉毛玻璃只清除了 Tk -transparentcolor，但此前通过
    SetWindowCompositionAttribute / DWM 施加的 Acrylic 合成仍在窗口上，
    整页会被系统再叠一层模糊+白色着色（用户截图里「毛玻璃关掉后整页
    发白、文字变淡」的根因）。这里把 AccentState 复位为 DISABLED，并把
    DWM backdrop 设回 NONE。
    """
    if sys.platform != "win32":
        return
    hwnd = _top_hwnd(tk_window)
    if not hwnd:
        return
    # 1) SetWindowCompositionAttribute: ACCENT_DISABLED = 0
    try:
        accent = _ACCENT_POLICY()
        accent.AccentState = 0
        accent.AccentFlags = 0
        accent.GradientColor = 0
        data = _WINDOWCOMPOSITIONATTRIBDATA()
        data.Attribute = _WCA_ACCENT_POLICY
        data.Data = ctypes.addressof(accent)
        data.SizeOfData = ctypes.sizeof(accent)
        user32 = ctypes.windll.user32
        user32.SetWindowCompositionAttribute.argtypes = [wintypes.HWND, ctypes.c_void_p]
        user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data))
    except Exception:
        pass
    # 2) DWM backdrop: DWMSBT_NONE = 1
    try:
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                              ctypes.c_void_p, wintypes.DWORD]
        none = ctypes.c_int(1)
        dwm.DwmSetWindowAttribute(hwnd, _DWMWA_SYSTEMBACKDROP_TYPE,
                                  ctypes.byref(none), ctypes.sizeof(none))
    except Exception:
        pass


def _near_key(hexcolor):
    """生成与界面底色几乎同色的透明键（只偏移 1 个色阶）。

    为什么不用品红（#FF00FE）：
      Tk 的 ``-transparentcolor`` 是**精确匹配**抠图。圆角面板的边缘会与
      键色做亚像素混色，混出来的颜色不再是键色 → 变成一圈可见的品红/
      紫色描边（历史「彩色边缘」问题的真正来源）。
      改用与 BG 只差 1 个色阶的近色后，混色结果依旧近似 BG，边缘只剩
      1px 几乎不可见的暗线，而大片键色区域照常透明、透出 Acrylic。
    """
    h = hexcolor.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    nb = b + 1 if b < 255 else b - 1
    return "#%02x%02x%02x" % (r, g, nb)


def make_window_transparent(tk_window, key=None):
    """把窗口背景设为抠图透明键色（配合 apply_acrylic 露出毛玻璃）。

    兼容 CTk（fg_color）与原生 tk（bg）两种窗口。key 默认取近 BG 色。
    """
    key = key or TRANSPARENT_KEY
    try:
        try:
            tk_window.configure(fg_color=key)   # customtkinter
        except Exception:
            tk_window.configure(bg=key)         # 原生 tk
        tk_window.attributes("-transparentcolor", key)
        return True
    except Exception:
        return False


def clear_window_transparent(tk_window):
    """取消窗口透明（回退纯色背景）。"""
    try:
        tk_window.attributes("-transparentcolor", "")
    except Exception:
        pass


def apply_window_backdrop(tk_window, tint_rgb, glass_mode=True):
    """
    窗口级毛玻璃应用入口。

    优先级：
      1. 系统级毛玻璃（DWM/Win10 acrylic）+ 窗口背景透明 → 真毛玻璃，模糊背后内容
      2. 系统不支持 → 回退不透明纯色背景（不再使用 -alpha 整体半透明兜底：
         整体半透明会让所有控件（含文字）一起变淡，可读性下降且在高刷屏上
         合成开销更大，v3.0.5 移除）
      3. glass_mode 关闭 → 恢复不透明纯色背景

    返回 True 表示窗口已具备半透明效果。

    v3.0.5 关键修复（紫色边缘）：
      之前 ``apply_acrylic`` 在 Win11 上会返回 True（DWM backdrop 调用成功），
      但 Tk 的 ``-transparentcolor`` 抠图对 Web layered 窗口并不总能生效，
      结果窗口内出现一圈未抠净的合成色 —— 深色主题下正是偏紫的灰蓝，
      与卡片圆角外溢叠加后就是用户看到的「紫色边缘」。
      现在：只有**确认** transparentcolor 生效时才保留毛玻璃；
      否则立即回退纯色，保证边缘干净。
    """
    if not glass_mode:
        disable_acrylic(tk_window)
        clear_window_transparent(tk_window)
        try:
            tk_window.attributes("-alpha", 1.0)
            tk_window.configure(fg_color=tint_rgb)
        except Exception:
            pass
        return False

    applied = False
    try:
        applied = apply_acrylic(tk_window, tint_rgb)
    except Exception:
        applied = False

    if applied:
        key = _near_key(tint_rgb)
        if make_window_transparent(tk_window, key):
            # 透明度键已设置：向 Win32 校验分层 color-key 是否真的生效
            if _verify_transparent_key(tk_window, key):
                return True
        # 毛玻璃已应用但抠图不可靠 → 回退纯色，避免合成色边缘
        _logger.info("毛玻璃: transparentcolor 未生效，回退不透明纯色")
        disable_acrylic(tk_window)
        clear_window_transparent(tk_window)

    try:
        tk_window.attributes("-alpha", 1.0)
        tk_window.configure(fg_color=tint_rgb)
    except Exception:
        pass
    return False


def _verify_transparent_key(tk_window, key=None):
    """校验 -transparentcolor 是否真的生效。

    v4.4：不再只读回 Tk 属性（DWM 合成下属性存在但可能不生效），
    改为向 Win32 查询窗口的分层属性：必须带 LWA_COLORKEY 且 color-key
    与期望键色一致，才认为透明缝隙真的存在。读不到时保守返回 False →
    回退纯色，绝不会把键色缝隙暴露给用户。
    """
    key = key or TRANSPARENT_KEY
    try:
        hwnd = _top_hwnd(tk_window)
        if not hwnd:
            return False
        user32 = ctypes.windll.user32
        cur = wintypes.DWORD(0)
        alpha = wintypes.BYTE(0)
        flags = wintypes.DWORD(0)
        ok = user32.GetLayeredWindowAttributes(
            wintypes.HWND(hwnd), ctypes.byref(cur),
            ctypes.byref(alpha), ctypes.byref(flags))
        if not ok:
            return False
        if not (flags.value & _LWA_COLORKEY):
            return False
        return int(cur.value) == int(_colorref(key))
    except Exception:
        try:
            cur = tk_window.attributes("-transparentcolor")
            return bool(cur) and str(cur).lower() == str(key).lower()
        except Exception:
            return False


def _colorref(hexcolor):
    """#RRGGBB → Win32 COLORREF（0x00BBGGRR）。"""
    h = hexcolor.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def style_titlebar(tk_window, theme_name="dark", bg=None, text=None,
                   border=None, rounded=True):
    """把系统标题栏染成与界面同色（Win11 22H2+）。

    效果：标题栏与窗口内容连成一体，接近无边框的沉浸观感，同时保留
    系统的最小化/最大化/关闭、拖拽与边缘缩放。任何一步不支持都静默跳过。
    """
    hwnd = _top_hwnd(tk_window)
    if not hwnd or sys.platform != "win32":
        return False
    try:
        dwm = ctypes.windll.dwmapi
        dwm.DwmSetWindowAttribute.argtypes = [wintypes.HWND, wintypes.DWORD,
                                              ctypes.c_void_p, wintypes.DWORD]
        dark = 1 if theme_name == "dark" else 0
        dwm.DwmSetWindowAttribute(hwnd, _DWMWA_USE_IMMERSIVE_DARK_MODE,
                                  ctypes.byref(ctypes.c_int(dark)),
                                  ctypes.sizeof(ctypes.c_int))
        if rounded:
            pref = ctypes.c_int(_DWMWCP_ROUND)
            dwm.DwmSetWindowAttribute(hwnd, _DWMWA_WINDOW_CORNER_PREFERENCE,
                                      ctypes.byref(pref),
                                      ctypes.sizeof(pref))
        for attr, color in ((_DWMWA_CAPTION_COLOR, bg),
                            (_DWMWA_TEXT_COLOR, text),
                            (_DWMWA_BORDER_COLOR, border)):
            if not color:
                continue
            val = ctypes.c_uint(_colorref(color))
            dwm.DwmSetWindowAttribute(hwnd, attr, ctypes.byref(val),
                                      ctypes.sizeof(val))
        return True
    except Exception:
        return False
