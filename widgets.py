# -*- coding: utf-8 -*-
"""C盘垃圾清理工具 · UI 组件库（v4.0 全新设计系统）。

设计原则
  1. **单一绘制源**：所有圆角/描边/高光一律画在控件自己的 canvas 内部，
     坐标严格内缩 >= 1px —— 彻底规避 customtkinter 的 font_shapes 圆角外溢。
  2. **直接改色，不 configure**：悬停/选中只 itemconfig canvas 上的图元，
     绕开 CTk 的子控件递归 configure（实测单片单帧 12ms → 0.2ms）。
  3. **层级靠明度，不靠边框**：面板色按 SURFACE → SURFACE_2 → SURFACE_3
     逐层提亮，描边只用于强调，视觉更干净现代。
  4. **动效克制**：帧数 <= 4、帧间隔 >= 18ms，绝不与滚动抢主线程。
"""
import io
import math
import os as _os
import tkinter as tk
import tkinter.font as tkfont
import customtkinter as ctk

try:
    from PIL import Image as _PILImage
    from PIL import ImageDraw as _PILImageDraw
    from PIL import ImageChops as _PILImageChops
    from PIL import ImageFont as _PILImageFont
    _HAS_PIL = True
except Exception:
    _HAS_PIL = False

import config
import theme as T
from config import FONT_FAMILY, MONO_FAMILY, _hex_rgb
from icons import resource_dir

# =================================================================== 基础工具

# 运行时可用的字体族（首次调用 fnt 时探测一次；无 Tk 根时回退配置值）
_FAMILIES = None


def _families():
    global _FAMILIES
    if _FAMILIES is None:
        try:
            _FAMILIES = {f.lower() for f in tkfont.families()}
        except Exception:
            _FAMILIES = set()
    return _FAMILIES


def _pick_family(candidates, fallback):
    try:
        fams = _families()
        for name in candidates:
            if name.lower() in fams:
                return name
    except Exception:
        pass
    return fallback


def _ui_family():
    # MiSans / HarmonyOS Sans 是更现代的中文无衬线；没有则用系统雅黑
    return _pick_family(("MiSans", "HarmonyOS Sans SC",
                         "Microsoft YaHei UI", "Segoe UI"), FONT_FAMILY)


def _num_family():
    return _pick_family(("Segoe UI Variable Display", "MiSans",
                         "Segoe UI", "Microsoft YaHei UI"), FONT_FAMILY)


def _mono_family():
    return _pick_family(("Cascadia Mono", "Cascadia Code", "Consolas"),
                        MONO_FAMILY)


def fnt(size, weight="normal", family=None):
    """统一字体工厂（family 默认自动探测的现代中文字体）。"""
    return ctk.CTkFont(family=family or _ui_family(), size=size, weight=weight)


def num_fnt(size, weight="bold"):
    """数值专用字体：等宽数字、更强的仪表感。"""
    return ctk.CTkFont(family=_num_family(), size=size, weight=weight)


def mono_fnt(size=11):
    return ctk.CTkFont(family=_mono_family(), size=size)


def fmt_size(n):
    """人类可读的体积格式，自动选择最大合适单位并保留动态精度。"""
    try:
        n = float(n)
    except Exception:
        return "0 B"
    if n < 1024:
        return f"{int(n)} B"
    for unit, div, prec in (("TB", 1024 ** 4, 2), ("GB", 1024 ** 3, 2),
                            ("MB", 1024 ** 2, 1), ("KB", 1024, 1)):
        if n >= div:
            return f"{n / div:.{prec}f} {unit}"
    return "0 B"


def _mix_color(c1, c2, t):
    """按比例混合两色：t=0 全 c1，t=1 全 c2。用于生成淡色底/描边。"""
    try:
        r1, g1, b1 = _hex_rgb(c1)
        r2, g2, b2 = _hex_rgb(c2)
        return "#%02x%02x%02x" % (
            int(r1 + (r2 - r1) * t),
            int(g1 + (g2 - g1) * t),
            int(b1 + (b2 - b1) * t))
    except Exception:
        return c1


def _luma(hexcolor):
    """感知亮度（0-255）。用于判断「深色还是浅色面板」以选高光方向。"""
    try:
        r, g, b = _hex_rgb(hexcolor)
        return (r * 299 + g * 587 + b * 114) / 1000
    except Exception:
        return 0.0


def _is_dark(hexcolor):
    return _luma(hexcolor) < 140


def rounded_poly(x0, y0, x1, y1, r):
    """生成圆角矩形顶点（配 smooth=True）。坐标可为浮点，用于精确内缩。"""
    r = max(0.0, min(r, (x1 - x0) / 2.0, (y1 - y0) / 2.0))
    return [
        x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
        x1, y1 - r, x1, y1, x1 - r, y1,
        x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0,
    ]


def rule_visual(rule):
    """清理类别的强调色 + 分类名。

    v4.5（FlClash / Material You）：以橙色主色为中心，其余分类取色轮
    相邻色相的柔和版本；深色用 tone 80 亮色，浅色用 tone 40 深色，
    彩色只出现在图标胶囊/小徽章上，不做大面积染色。
    """
    pal = T.tokens(config.CURRENT_THEME)
    if rule.get("type") == "deep":
        return ("#b9a6ff" if config.CURRENT_THEME == "dark" else "#6d45c9"), "深度扫描"
    if rule.get("type") == "update":
        return pal["INFO"], "更新安装包"
    cat = rule.get("cat")
    if config.CURRENT_THEME == "dark":
        _COLORS = {
            "system": "#8fb5ff", "browser": "#5fd6b0", "app": "#f5ba63",
            "dev": "#7cc8ff", "game": "#b9a6ff", "media": "#f0a6d0",
            "cloud": "#72d9e6", "driver": "#aab4c8",
        }
    else:
        _COLORS = {
            "system": "#2563c9", "browser": "#157f5a", "app": "#9a6100",
            "dev": "#256f9c", "game": "#6d45c9", "media": "#b53a7c",
            "cloud": "#0a7f8c", "driver": "#5b6474",
        }
    _NAMES = {
        "system": "系统垃圾", "browser": "浏览器", "app": "应用缓存",
        "dev": "开发工具", "game": "游戏平台", "media": "媒体工具",
        "cloud": "云盘", "driver": "驱动显卡",
    }
    if cat in _COLORS:
        return _COLORS[cat], _NAMES[cat]
    return pal["WARN"], "应用缓存"

# =================================================================== 图标

_icon_cache = {}
_PIL_ICON_CACHE = {}

# 预着色图标前缀（tools/make_ui_icons.js 生成 20/24/48/64 px）：
#   i_ 实心强调按钮上的白色图标
#   p_ 深色主题强调色
#   q_ 浅色主题强调色
#   d_/l_ 深/浅主题默认线框色
_TINT_PREFIX = {"ink": "i", "accent": "p", "accent_light": "q"}

# 当前窗口 DPI 缩放（app 启动/重建时通过 set_ui_scale 更新）。
# 图标必须按「逻辑尺寸 × 缩放 = 物理像素」加载，否则 125%/150% 屏上
# CTk 控件被放大而 PhotoImage 仍是 20px，会显得又小又糊。
_UI_SCALE = 1.0


def set_ui_scale(widget):
    """记录窗口 DPI 缩放（供 ui_icon / image_from_png 计算物理像素）。"""
    global _UI_SCALE
    try:
        _UI_SCALE = max(1.0, min(3.0, float(
            ctk.ScalingTracker.get_widget_scaling(widget))))
    except Exception:
        _UI_SCALE = 1.0


def ui_icon_px(size):
    """逻辑尺寸 → 物理像素（至少 1）。"""
    return max(1, int(round(float(size) * _UI_SCALE)))


def _icon_source_path(prefix, name, prefer_variant=None):
    """找图标源文件：优先 256px 母版（由 Tabler SVG 高密度光栅化）。"""
    ui_dir = _os.path.join(resource_dir(), "ui")
    order = [256, 64, 48, 24, 20] if _HAS_PIL else [24, 20]
    for s in order:
        p = _os.path.join(ui_dir, f"{prefix}_{name}_{s}.png")
        if _os.path.isfile(p):
            return p
    if prefer_variant and prefer_variant != prefix:
        for s in order:
            p = _os.path.join(ui_dir, f"{prefer_variant}_{name}_{s}.png")
            if _os.path.isfile(p):
                return p
    return None


def _icon_pil(name, size, tint=None):
    """按 DPI 物理像素加载图标为 PIL RGBA（供图像合成使用）。"""
    if not _HAS_PIL:
        return None
    variant = "d" if config.CURRENT_THEME == "dark" else "l"
    if tint == "accent":
        prefix = "p" if config.CURRENT_THEME == "dark" else "q"
    elif tint == "accent_light":
        prefix = "q"
    elif tint == "ink":
        prefix = "i"
    else:
        prefix = variant
    p = _icon_source_path(prefix, name, prefer_variant=variant)
    if not p:
        return None
    px = ui_icon_px(size)
    ckey = (prefix, name, px)
    cached = _PIL_ICON_CACHE.get(ckey)
    if cached is not None:
        return cached
    try:
        im = _PILImage.open(p).convert("RGBA")
        if im.size != (px, px):
            im = im.resize((px, px), _PILImage.LANCZOS)
        _PIL_ICON_CACHE[ckey] = im
        return im
    except Exception:
        return None


def image_from_png(png_bytes, size):
    """把 PNG 字节（如提取的应用图标）按物理像素高质量缩放成 PhotoImage。"""
    px = ui_icon_px(size)
    if _HAS_PIL:
        try:
            im = _PILImage.open(io.BytesIO(png_bytes)).convert("RGBA")
            if im.size != (px, px):
                im = im.resize((px, px), _PILImage.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG")
            return tk.PhotoImage(data=buf.getvalue())
        except Exception:
            pass
    photo = tk.PhotoImage(data=png_bytes)
    if photo.width() > px:
        s = max(1, photo.width() // px)
        photo = photo.subsample(s, s)
    return photo


def ui_icon(name, size=20, tint=None):
    """加载线性图标并缩放到当前 DPI 的物理像素（LANCZOS，清晰无锯齿）。

    tint: None 主题原生线框；accent 主色；accent_light 浅色主色；ink 白色。
    """
    variant = "d" if config.CURRENT_THEME == "dark" else "l"
    if tint == "accent":
        prefix = "p" if config.CURRENT_THEME == "dark" else "q"
    elif tint == "accent_light":
        prefix = "q"
    elif tint == "ink":
        prefix = "i"
    else:
        prefix = variant
    px = ui_icon_px(size)
    key = f"{prefix}_{name}@{px}"
    if key in _icon_cache:
        return _icon_cache[key]
    try:
        p = _icon_source_path(prefix, name, prefer_variant=variant)
        if not p:
            return None
        if _HAS_PIL:
            im = _PILImage.open(p).convert("RGBA")
            if im.size != (px, px):
                im = im.resize((px, px), _PILImage.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, "PNG")
            img = tk.PhotoImage(data=buf.getvalue())
        else:
            img = tk.PhotoImage(file=p)
            if img.width() > px:
                s = max(1, img.width() // px)
                img = img.subsample(s, s)
        _icon_cache[key] = img
        return img
    except Exception:
        return None


_PLATE_CACHE = {}


def _plate_bg_pil(px, radius, fill_hex):
    """圆角图标牌底（4× 超采样抗锯齿后缩到物理像素）。"""
    ss = 4
    W = max(4, int(px) * ss)
    im = _PILImage.new("RGBA", (W, W), (0, 0, 0, 0))
    d = _PILImageDraw.Draw(im)
    r = max(1, int(round(float(radius) * ss)))
    d.rounded_rectangle([0, 0, W - 1, W - 1], radius=r,
                        fill=_hex_rgb(fill_hex) + (255,))
    return im.resize((int(px), int(px)), _PILImage.LANCZOS)


def icon_plate_photo(icon_name, accent, size=34, icon_size=20, tint=None):
    """Pillow 预渲染「圆角淡彩底 + 线性图标」小牌（缓存），替代 CTkLabel。

    底色 4× 超采样；图标从 256px SVG 母版直接缩到最终物理像素后合成，
    不再先放大到 2× 再整体缩小（旧做法二次重采样会发糊）。
    """
    if not _HAS_PIL:
        return None
    px = ui_icon_px(size)
    if px <= 0:
        return None
    key = (icon_name, accent, px, icon_size, tint, config.CURRENT_THEME)
    cached = _PLATE_CACHE.get(key)
    if cached is not None:
        return cached
    try:
        sc = px / float(size)
        fill = _mix_color(config.C_CARD, accent, 0.16)
        out = _plate_bg_pil(px, T.R.MD * sc, fill)
        ic = _icon_pil(icon_name, icon_size, tint=tint)
        if ic is not None:
            out.alpha_composite(ic, ((px - ic.width) // 2,
                                     (px - ic.height) // 2))
        buf = io.BytesIO()
        out.save(buf, "PNG")
        photo = tk.PhotoImage(data=buf.getvalue())
        _PLATE_CACHE[key] = photo
        return photo
    except Exception:
        return None


def plate_photo_for_png(accent, png_bytes, size=34, icon_size=24):
    """把提取到的应用图标合成到圆角淡彩底上（用于异步覆盖通用线性图标）。"""
    if not _HAS_PIL:
        return None
    try:
        px = ui_icon_px(size)
        sc = px / float(size)
        fill = _mix_color(config.C_CARD, accent, 0.14)
        out = _plate_bg_pil(px, T.R.MD * sc, fill)
        ic = _PILImage.open(io.BytesIO(png_bytes)).convert("RGBA")
        target = max(4, ui_icon_px(icon_size))
        if ic.size != (target, target):
            ic = ic.resize((target, target), _PILImage.LANCZOS)
        out.alpha_composite(ic, ((px - ic.width) // 2,
                                 (px - ic.height) // 2))
        buf = io.BytesIO()
        out.save(buf, "PNG")
        return tk.PhotoImage(data=buf.getvalue())
    except Exception:
        return None


def make_icon_plate(parent, icon_name, accent, size=34, icon_size=20,
                    bg=None, tint=None):
    """轻量图标牌：返回 tk.Label（图片由 Pillow 预渲染缓存）。"""
    bg = config.C_CARD if bg is None else bg
    photo = icon_plate_photo(icon_name, accent, size=size,
                             icon_size=icon_size, tint=tint)
    if photo is not None:
        return tk.Label(parent, image=photo, bg=bg, bd=0,
                        highlightthickness=0, padx=0, pady=0)
    img = ui_icon(icon_name, icon_size, tint=tint)
    lbl = tk.Label(parent, image=img if img is not None else "",
                   text="" if img is not None else "◆",
                   bg=bg, fg=accent, font=fnt(T.FS.BODY, "bold"),
                   bd=0, highlightthickness=0, padx=0, pady=0)
    lbl._img = img
    return lbl


def rule_icon_photo(rule_key, size=34):
    """清理项图标：从 icons/<key>.png 加载并缩放到 size。"""
    key = f"rule_{rule_key}_{size}"
    if key in _icon_cache:
        return _icon_cache[key]
    try:
        p = _os.path.join(resource_dir(), rule_key + ".png")
        if not _os.path.isfile(p):
            return None
        photo = tk.PhotoImage(file=p)
        if photo.width() > size:
            s = max(1, photo.width() // size)
            photo = photo.subsample(s, s)
        _icon_cache[key] = photo
        return photo
    except Exception:
        return None


# =================================================================== Tooltip

# 浮层窗口（Toast / Tooltip / 下拉框）魔术底色：无边框 tk.Toplevel 默认是浅色底，
# 里面圆角卡片盖不住窗口四角，会露出一圈白色方框。把窗口底设为几乎不用的近黑色
# 并设为透明色键，四角即透明，浮层真正"浮"起来（圆角外全透）。
TIP_MAGIC_BG = "#000001"


def style_popup(top):
    """无边框浮层去白边：魔术底色 + 透明色键（失败则至少保留近黑底）。"""
    try:
        top.configure(bg=TIP_MAGIC_BG)
    except Exception:
        pass
    try:
        top.attributes("-transparentcolor", TIP_MAGIC_BG)
    except Exception:
        pass


class Tooltip:
    """延迟悬浮提示气泡（描边式，非玻璃卡片，层级更轻）。

    v4.3.0：移除 _registry（只写不读，且强引用已销毁控件导致跨扫描/
    跨主题切换的内存泄漏）。Tooltip 生命周期跟随宿主控件即可。
    """

    DELAY = 420

    def __init__(self, widget, text, **kw):
        self.widget = widget
        self.text = text
        self._tip = None
        self._job = None
        for ev, fn in (("<Enter>", self._schedule), ("<Leave>", self._hide),
                       ("<ButtonPress>", self._hide)):
            try:
                widget.bind(ev, fn, add="+")
            except Exception:
                pass

    def _schedule(self, _e=None):
        self._cancel()
        try:
            self._job = self.widget.after(self.DELAY, self._show)
        except Exception:
            self._job = None

    def _show(self):
        try:
            x = self.widget.winfo_rootx() + 4
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            self._tip = tk.Toplevel(self.widget)
            self._tip.wm_overrideredirect(True)
            self._tip.attributes("-topmost", True)
            style_popup(self._tip)
            box = ctk.CTkFrame(self._tip, fg_color=config.C_SIDEBAR,
                               corner_radius=T.R.SM, border_width=1,
                               border_color=config.C_HAIRLINE_2)
            box.pack()
            ctk.CTkLabel(box, text=self.text, font=fnt(T.FS.CAPTION),
                         text_color=config.C_TEXT_2, padx=10, pady=6).pack()
            self._tip.wm_geometry(f"+{x}+{y}")
        except Exception:
            pass

    def _hide(self, _e=None):
        self._cancel()
        if self._tip is not None:
            try:
                self._tip.destroy()
            except Exception:
                pass
            self._tip = None

    def _cancel(self):
        if self._job is not None:
            try:
                self.widget.after_cancel(self._job)
            except Exception:
                pass
            self._job = None

# =================================================================== 卡片基元

def _fast_recolor(widget, color):
    """直接改 canvas 上 inner_parts 的填充色，跳过 CTk 的 configure 级联。

    CTkFrame.configure(fg_color=...) 会遍历全部子控件逐个 configure(bg_color=)，
    单张卡片（约 30 个子控件）实测 ~12ms；本函数只改一个图元，实测 ~0.2ms。
    """
    try:
        c = widget._apply_appearance_mode(color)
        cv = widget._canvas
        cv.itemconfig("inner_parts", fill=c, outline=c)
        return True
    except Exception:
        return False


def draw_card_shell(card, *, fg=None, radius=T.R.LG, border=None,
                    hl=False, hl_strength=0.09, shadow=False,
                    border_width=1):
    """卡片/面板描边：交给 CTkFrame 原生 border（与填充同一套圆角几何）。

    v4.6.7：此前在 CTkFrame 画布上再叠一条 Tk smooth 多边形描边。Tk 的
    smooth 样条与 CTk DrawEngine 的圆角半径/曲线走向不一致，且无抗锯齿，
    会在卡片四角露出亮/暗断线（用户反馈的「弧处割裂感 / 奇怪阴影」），
    选中卡片的 2px 主色描边也会出现阶梯锯齿。
    现在：
      - CTkFrame：有可见描边（border 与 fg 不同）时启用原生 border_width /
        border_color（同一圆角路径，天然对齐）；同色或 None 则保持无描边。
      - RuleCard（tk.Canvas）：不走本函数，由 `_card_border_photo` 用 Pillow
        4× 超采样绘制抗锯齿描边图。
    """
    fg = config.C_CARD if fg is None else fg
    try:
        if border and border != fg:
            card.configure(border_width=max(1, int(border_width or 1)),
                           border_color=border)
    except Exception:
        pass


def _schedule_shell_draw(card, draw):
    """布局完成后绘制；尺寸变化时防抖重绘。

    原实现只响应前 3 次 <Configure> —— 启动期用完后，窗口拉伸时
    描边/高光/阴影永远停留在旧尺寸（卡片边线断开、高光短线）。
    现改为 after_idle 防抖：同帧多次 Configure 合并一次，且尺寸
    未变时直接跳过，滚动/悬停零开销，拖拽窗口时描边始终贴合。
    """
    try:
        card.after(50, draw)
    except Exception:
        pass
    state = {"pending": False, "size": None}

    def run():
        state["pending"] = False
        try:
            size = (card.winfo_width(), card.winfo_height())
        except Exception:
            return
        if size == state["size"]:
            return
        state["size"] = size
        draw()

    def on_conf(_e=None):
        if state["pending"]:
            return
        state["pending"] = True
        try:
            card.after_idle(run)
        except Exception:
            state["pending"] = False

    try:
        card.bind("<Configure>", on_conf, add="+")
    except Exception:
        pass


def make_card(parent, *, fg=None, radius=T.R.XL, height=None, width=None,
              border=None, border_width=0, hl=False, shadow=False):
    """统一样式的面板/卡片容器（无 CTk 边框，描边自绘内缩）。

    v4.5（FlClash）：默认无描边、无高光——靠 CARD 与 BG 的明度差分层；
    需要描边的卡片显式传 border（选中态由调用方改 card_border 颜色）。
    """
    fg = config.C_CARD if fg is None else fg
    kw = dict(fg_color=fg, corner_radius=radius, border_width=border_width)
    if border_width > 0:
        kw["border_color"] = border if border is not None else config.C_HAIRLINE
    if height is not None:
        kw["height"] = height
    if width is not None:
        kw["width"] = width
    card = ctk.CTkFrame(parent, **kw)
    draw_card_shell(card, fg=fg, radius=radius, border=border,
                    hl=hl, shadow=shadow)
    return card


# 兼容旧名（页面/对话框仍在用 make_glass_card）
def make_glass_card(parent, *, fg=None, border=None, radius=T.R.XL,
                    height=None, width=None, border_width=0):
    return make_card(parent, fg=fg, radius=radius, height=height,
                     width=width, border=border, border_width=border_width)


# =================================================================== 动效总开关
# v4.2：忙时降级 —— 扫描/清理/批量建卡期间，主线程每一毫秒都很宝贵，
# hover 的 4 帧插值动画与卡片描边重绘会跟滚动/建卡抢主线程。
# App 在忙时调用 set_anim_busy(True)，hover/按钮动画降级为“瞬时变色”
# （1 次 itemconfig，无 after 链），视觉差异几乎不可察，但能省掉
# 大量主线程调度；空闲时自动恢复完整动效。
_ANIM_BUSY = False


def set_anim_busy(busy):
    """设置全局动效忙碌标志（扫描/清理中 True，结束 False）。"""
    global _ANIM_BUSY
    _ANIM_BUSY = bool(busy)


def is_anim_busy():
    return _ANIM_BUSY


def animate_card_entrance(card, accent=None, selected=True, delay=0):
    """卡片入场“呼吸描边”（v4.2 新增，廉价感知动画）。

    原理：只改 canvas 上已有的 card_border 图元 outline（单次 <0.1ms），
    全程 2 次 itemconfig + 最多 2 次 after 调度，不触发 CTk configure 级联、
    不重建任何控件。delay 按建卡顺序错开（0/30/60ms…），形成波浪式浮现，
    人眼会觉得“丝滑”，但主线程总开销icker每张卡 <0.3ms。

    参数：
      accent   强调色（None 则用当前主题 PRIMARY）
      selected 卡片最终选中态（决定结束时的描边颜色，与 _refresh_card_state 一致）
      delay    入场延迟 ms（调用方按 idx 错开，实现 stagger）
    """
    try:
        accent = accent or config.C_PRIMARY
        border = config.C_CARD
        flash = _mix_color(border, accent, 0.80)
        final = (accent if selected else border)

        def _set(color):
            try:
                if not card.winfo_exists():
                    return False
                if hasattr(card, "set_border"):
                    card.set_border(color)
                    return True
                card._current_border = color   # 尺寸重绘时保持该描边色
                card._canvas.itemconfig("card_border", outline=color)
                return True
            except Exception:
                return False

        def _final():
            # shell 可能还没画（draw 在 make_card 后 50ms），tag 不存在则稍后重试一次
            if not _set(final):
                try:
                    card.after(80, lambda: _set(final))
                except Exception:
                    pass

        def _start():
            try:
                if not card.winfo_exists():
                    return
            except Exception:
                return
            _set(flash)
            try:
                card.after(70, _final)
            except Exception:
                _final()

        if delay and delay > 0:
            try:
                card.after(int(delay), _start)
            except Exception:
                _start()
        else:
            _start()
    except Exception:
        pass


# 主列表卡片高度（逻辑单位）：骨架屏、真实卡片与未扫描预览卡共用，
# 若三者不一致，首批结果落地时整页会纵向跳动一下。
CARD_H = 112


_SKEL_PHOTO_CACHE = {}


def _skeleton_photo(w, h, pulse):
    """缓存的骨架卡底图（整卡 1 张 PNG，闪烁只换图，<0.1ms）。"""
    if not _HAS_PIL or w <= 10 or h <= 10:
        return None
    key = (w, h, bool(pulse), config.C_CARD, config.C_INPUT,
           config.C_RIM, config.C_BG, config.CURRENT_THEME)
    got = _SKEL_PHOTO_CACHE.get(key)
    if got is not None:
        return got
    try:
        ss = 4
        s = float(_UI_SCALE or 1.0)
        W, H = w * ss, h * ss
        im = _PILImage.new("RGBA", (W, H), _hex_rgb(config.C_BG) + (255,))
        d = _PILImageDraw.Draw(im)
        rad = max(2, int(round(T.R.XXL * s * ss)))
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=rad,
                            fill=_hex_rgb(config.C_CARD) + (255,))
        fill = _hex_rgb(config.C_RIM if pulse else config.C_INPUT) + (255,)
        pad = 14.0 * s * ss

        def bar(x0, x1, y0, bh):
            rr = max(2, int(round(5.0 * s * ss)))
            d.rounded_rectangle([x0, y0, x1, y0 + bh], radius=rr, fill=fill)

        y = 14.0 * s * ss
        bar(pad, W * 0.56, y, 14.0 * s * ss)
        y += 14.0 * s * ss + 14.0 * s * ss
        bar(pad, W * 0.40, y, 9.0 * s * ss)
        y += 9.0 * s * ss + 8.0 * s * ss
        bar(pad, W * 0.30, y, 9.0 * s * ss)
        y += 9.0 * s * ss + 12.0 * s * ss
        bar(pad, pad + 86.0 * s * ss, y, 16.0 * s * ss)
        out = im.resize((w, h), _PILImage.LANCZOS).convert("RGB")
        buf = io.BytesIO()
        out.save(buf, "PNG")
        photo = tk.PhotoImage(data=buf.getvalue())
        _SKEL_PHOTO_CACHE[key] = photo
        return photo
    except Exception:
        return None


def make_skeleton_cards(parent, count=6, cols=1):
    """轻量骨架卡（v4.6.5）：每张仅 1 个 tk.Canvas + 1 张缓存 PNG 底图。"""
    cards = []
    bars = []
    grid = bool(cols and cols > 1)
    try:
        h = ui_icon_px(CARD_H)
        for idx in range(count):
            cv = tk.Canvas(parent, height=h, bg=config.C_BG,
                           highlightthickness=0, bd=0)
            if grid:
                cv.grid(row=idx // cols, column=idx % cols, sticky="ew",
                        padx=5, pady=5)
            else:
                cv.pack(fill="x", padx=10, pady=10)

            def _draw(_e=None, c=cv):
                try:
                    w, hh = c.winfo_width(), c.winfo_height()
                    if w <= 10 or hh <= 10:
                        return
                    c.delete("all")
                    photo = _skeleton_photo(w, hh, False)
                    c._skel_photo = photo
                    c._skel_w = w
                    c._skel_h = hh
                    if photo is not None:
                        c.create_image(0, 0, anchor="nw", image=photo,
                                       tags=("skel_img",))
                    else:
                        c.create_polygon(rounded_poly(0, 0, w, hh, 12),
                                         smooth=True, fill=config.C_CARD,
                                         outline="")
                except Exception:
                    pass

            cv.bind("<Configure>", _draw, add="+")
            cards.append(cv)
            bars.append(cv)
        if grid:
            for c in range(cols):
                parent.columnconfigure(c, weight=1, uniform="skel")
    except Exception:
        pass
    return cards, bars


def start_skeleton_shimmer(widget, bars, interval=380):
    """骨架呼吸：单一定时器在两套缓存 PNG 间切换（itemconfig image）。"""
    state = {"on": False, "job": None}

    def _tick():
        state["job"] = None
        try:
            if not widget.winfo_exists():
                return
        except Exception:
            return
        state["on"] = not state["on"]
        on = state["on"]
        for b in list(bars):
            try:
                if not b.winfo_exists():
                    continue
                if isinstance(b, tk.Canvas):
                    w = getattr(b, "_skel_w", 0)
                    h = getattr(b, "_skel_h", 0)
                    if w > 10 and h > 10:
                        photo = _skeleton_photo(w, h, on)
                        if photo is not None:
                            b._skel_photo = photo
                            b.itemconfig("skel_img", image=photo)
                else:
                    _fast_recolor(b, config.C_RIM if on else config.C_INPUT)
            except Exception:
                pass
        try:
            state["job"] = widget.after(interval, _tick)
        except Exception:
            state["job"] = None

    try:
        state["job"] = widget.after(interval, _tick)
    except Exception:
        pass

    def stop():
        job = state.get("job")
        if job is not None:
            try:
                widget.after_cancel(job)
            except Exception:
                pass
            state["job"] = None

    return stop


def bind_hover(widget, base=None, hover=None, *, border=None, hover_border=None,
               frames=None, delay=None):
    """悬停平滑变色（走 configure 级联，保证子控件背景跟随）。

    - 必须用 ``configure(fg_color=)`` 而非直接改 canvas 图元：CTk 的透明子控件
      （desc / 名称 / 计数等 Label）在创建时快照了父级底色，只有 configure
      级联才会把新底色下发给它们。直接 itemconfig 卡片 canvas 会导致卡片变浅、
      文字周围却留下深色补丁（悬停“诡异颜色”的根因）。
    - v4.4：可选同时过渡自绘描边（card_border 图元），悬停时边框略提亮，
      不再只有底色变化。
    - 帧数少（默认 5）、间隔 >= 18ms：不与滚动抢主线程
    - 离开时校验指针是否仍在控件内，避免进入子控件被误判为离开
    """
    base = config.C_CARD if base is None else base
    hover = config.C_CARD_HOV if hover is None else hover
    frames = T.AN.HOVER_FRAMES if frames is None else frames
    delay = T.AN.HOVER_DELAY if delay is None else delay
    st = {"job": None, "t": 0.0, "leave": None}

    def _apply(t):
        col = _mix_color(base, hover, t)
        try:
            widget.configure(fg_color=col)
        except Exception:
            pass
        if border is not None:
            try:
                bc = _mix_color(border, hover_border or border, t)
                widget._current_border = bc
                widget._canvas.itemconfig("card_border", outline=bc)
            except Exception:
                pass

    def _run(target):
        # v4.2 忙时降级：批量建卡/扫描期间 hover 直接瞬时变色，不排 after 链
        if _ANIM_BUSY:
            if st["job"] is not None:
                try:
                    widget.after_cancel(st["job"])
                except Exception:
                    pass
                st["job"] = None
            st["t"] = target
            _apply(target)
            return
        if st["job"] is not None:
            try:
                widget.after_cancel(st["job"])
            except Exception:
                pass
            st["job"] = None
        step = (target - st["t"]) / frames

        def tick():
            t = st["t"] + step
            if (step > 0 and t >= target) or (step < 0 and t <= target):
                t = target
            st["t"] = t
            _apply(t)
            st["job"] = None if st["t"] == target else widget.after(delay, tick)

        tick()

    def on_enter(_e):
        if st["leave"] is not None:
            try:
                widget.after_cancel(st["leave"])
            except Exception:
                pass
            st["leave"] = None
        _run(1.0)

    def on_leave(e):
        try:
            x = widget.winfo_pointerx() - widget.winfo_rootx()
            y = widget.winfo_pointery() - widget.winfo_rooty()
            if 0 <= x <= widget.winfo_width() and 0 <= y <= widget.winfo_height():
                return
        except Exception:
            pass
        _run(0.0)

    widget.bind("<Enter>", on_enter)
    widget.bind("<Leave>", on_leave)
    return widget


def bind_border_hover(widget, *, base=None, hover=None):
    """轻量悬停：只换 card_border 图元/图片（约 0.1ms），不走 configure 级联。"""
    base = config.C_CARD if base is None else base

    def _inside(w):
        try:
            x = w.winfo_pointerx() - w.winfo_rootx()
            y = w.winfo_pointery() - w.winfo_rooty()
            return 0 <= x <= w.winfo_width() and 0 <= y <= w.winfo_height()
        except Exception:
            return False

    def _apply(color, bw):
        try:
            if hasattr(widget, "set_border"):
                widget.set_border(color, bw)
                return
            cv = getattr(widget, "_canvas", None)
            if cv is not None and cv.find_withtag("card_border"):
                cv.itemconfig("card_border", outline=color, width=bw)
        except Exception:
            pass

    def _on_enter(_e=None):
        cur = getattr(widget, "_current_border", base)
        hc = hover or _mix_color(config.C_CARD, config.C_TEXT_2, 0.26)
        if cur and cur != base:
            hc = _mix_color(cur, "#ffffff", 0.25)
        bw = getattr(widget, "_current_border_width", 1) or 1
        _apply(hc, bw)

    def _on_leave(_e=None):
        if _inside(widget):
            return
        cur = getattr(widget, "_current_border", base)
        bw = getattr(widget, "_current_border_width", 1) or 1
        _apply(cur, bw)

    try:
        widget.bind("<Enter>", _on_enter, add="+")
        widget.bind("<Leave>", _on_leave, add="+")
    except Exception:
        pass
    return widget


def _set_hand_cursor(widget):
    """给 CTk 控件设置手型光标（Frame 需设内部 canvas）。"""
    try:
        widget.configure(cursor="hand2")
        return
    except Exception:
        pass
    try:
        widget._canvas.configure(cursor="hand2")
    except Exception:
        pass


def make_badge(parent, text, color, *, radius=T.R.PILL, padx=8, pady=2,
               font_size=T.FS.MICRO, height=18, bg=None, bold=True):
    """语义徽章（淡色底 + 同色文字），统一胶囊圆角与内距。

    v4.4：底色更淡（深色 14% / 浅色 10%），文字保持纯色 —— 低饱和、
    只作为信息的弱提示，不再抢卡片主标题的注意力。
    """
    base = config.C_CARD if bg is None else bg
    tint = 0.14 if _is_dark(base) else 0.10
    text_color = color
    # 浅色底上的亮色徽章文字对比度不足：自动压深（深色底保持原亮色）
    try:
        if not _is_dark(base) and _luma(color) > 120:
            text_color = _mix_color(color, "#000000", 0.35)
    except Exception:
        text_color = color
    return ctk.CTkLabel(
        parent, text=text, font=fnt(font_size, "bold" if bold else "normal"),
        text_color=text_color,
        fg_color=_mix_color(base, color, tint),
        corner_radius=radius, padx=padx, pady=pady, height=height)

# =================================================================== 玻璃按钮

class GlassButton(ctk.CTkButton):
    """胶囊按钮（v4.5 · FlClash / Material You 扁平风格）。

    变体：
      solid  实心强调色（主操作，白字白图标，对齐 FlClash onPrimary）
      tonal  淡强调色底 + 同色系文字（次操作，Material You tonal button）
      ghost  透明底 + 次级文字（工具行 / 页头图标按钮）
      icon   ghost 的圆形图标版
      legacy 旧版「面板色混强调色」，保留给历史调用点

    v4.5 变化：
      - 去掉玻璃高光/内阴影/内描边（FlClash 按钮是纯色扁平胶囊）
      - tonal 改为 primaryContainer 底 + 同色系深/浅文字
      - 悬停插值沿用 5 帧 × 18ms
    """

    ANIM_STEPS = T.AN.HOVER_FRAMES
    ANIM_DELAY = T.AN.HOVER_DELAY
    TINT       = 0.30    # legacy 常态强调色混合比例
    TINT_HOV   = 0.46    # legacy 悬停混合比例

    def __init__(self, master, text="", command=None, accent=None,
                 parent_bg=None, solid=False, variant=None, **kw):
        self._accent = accent or config.C_PRIMARY
        self._parent_bg = config.C_CARD if parent_bg is None else parent_bg
        self._solid = bool(solid)
        if variant is None:
            variant = "solid" if solid else "legacy"
        self._variant = variant
        self._show_hl = False
        self._base_fg, self._hover_fg, self._disabled_fg = self._compute_fg(self._accent)
        self._text_color = self._compute_text_color()
        self._t = 0.0
        self._press = 0.0
        self._shine_job = None
        self._sheen_job = None
        self._hl_size = None
        kw.setdefault("font", fnt(T.FS.BODY, "bold"))
        kw.setdefault("fg_color", self._base_fg)
        kw.setdefault("hover_color", self._base_fg)   # 动画接管
        if "text_color" not in kw:
            kw["text_color"] = self._text_color
        kw.setdefault("text_color_disabled", config.C_TEXT_4)
        kw.setdefault("border_width", 0)
        # 胶囊：圆角取高度一半（调用方可覆盖）
        h = int(kw.get("height", T.H.BTN_MD) or T.H.BTN_MD)
        kw.setdefault("corner_radius", h // 2)
        super().__init__(master, text=text, command=command, **kw)
        # v4.6.8：CTkButton 内部 5×5 grid 的首尾列 minsize 取 corner_radius，
        # 会把显式 width 撑大（工具栏 5 个按钮全被撑到 97px，挤掉「全不选」）。
        # 这里把首尾列收成紧凑内边距，宽度按调用方给定值生效（圆角视觉不变）。
        try:
            _gpad = max(2, int(round(self._apply_widget_scaling(4))))
            self.grid_columnconfigure(0, minsize=_gpad)
            self.grid_columnconfigure(4, minsize=_gpad)
        except Exception:
            pass
        self._draw_hl()
        self.bind("<Enter>", self._gb_enter, add="+")
        self.bind("<Leave>", self._gb_leave, add="+")
        self.bind("<ButtonPress-1>", self._gb_press, add="+")
        self.bind("<ButtonRelease-1>", self._gb_release, add="+")
        try:
            self._canvas.bind("<Enter>", self._gb_enter, add="+")
            self._canvas.bind("<Leave>", self._gb_leave, add="+")
            self._canvas.bind("<ButtonPress-1>", self._gb_press, add="+")
            self._canvas.bind("<ButtonRelease-1>", self._gb_release, add="+")
        except Exception:
            pass
        # 尺寸变化时重画高光线（旧版固定 y=1.5 / 固定长度，拉伸后会错位）
        try:
            self.bind("<Configure>", self._on_resize, add="+")
        except Exception:
            pass
        # 无焦点环：曾用 canvas 自绘 2px 主色描边表示键盘焦点，
        # 但鼠标点击后焦点会停留在按钮上，蓝圈常驻被误认为选中态/杂边
        # （用户反馈顶部主题/设置/电源按钮及开始清理等按钮上的蓝色矩形），
        # 故去掉绘制，仅保留悬停变色作为反馈。
        self.bind("<FocusOut>", self._on_blur, add="+")

    # ---------- 视觉 ----------
    def _compute_text_color(self):
        """文字色：实心强调底配白字；tonal 用同色系亮/深字；ghost 次级文字。"""
        try:
            if self._variant == "solid":
                return "#ffffff" if _luma(self._accent) <= 170 else "#0e1524"
            if self._variant == "tonal":
                return "#cfe2ff" if _is_dark(config.C_CARD) else self._accent
            if self._variant in ("ghost", "icon"):
                return config.C_TEXT_2
            if self._solid:
                return "#ffffff" if _luma(self._accent) <= 170 else "#0e1524"
        except Exception:
            pass
        return config.C_TEXT

    def _compute_fg(self, accent):
        """按变体与面板深浅计算 常态 / 悬停 / 禁用 底色。"""
        dark = _is_dark(self._parent_bg)
        dis = (_mix_color(self._parent_bg, "#000000", 0.22) if dark
               else _mix_color(self._parent_bg, "#000000", 0.06))
        v = self._variant
        if v == "solid" or (v == "legacy" and self._solid):
            base = accent
            hover = _mix_color(accent, "#ffffff", 0.12)
            # 禁用时保留可辨认的淡强调底，扫描中主按钮不会「消失」
            dis = _mix_color(self._parent_bg, accent, 0.30)
            return base, hover, dis
        if v == "tonal":
            # Material You tonal button：primaryContainer 底 + onPrimaryContainer
            base = config.C_PRIMARY_SOFT
            hover = (_mix_color(base, "#ffffff", 0.08) if dark
                     else _mix_color(base, accent, 0.10))
            dis = _mix_color(self._parent_bg, base, 0.50)
            return base, hover, dis
        if v in ("ghost", "icon"):
            base = self._parent_bg
            hover = (_mix_color(self._parent_bg, "#ffffff", 0.08) if dark
                     else _mix_color(self._parent_bg, "#000000", 0.06))
            # 透明按钮禁用时保持透明（否则会变成一块比背景更暗的色块）
            dis = self._parent_bg
            return base, hover, dis
        # legacy
        if dark:
            base = _mix_color(self._parent_bg, accent, self.TINT)
            hover = _mix_color(self._parent_bg, accent, self.TINT_HOV)
        else:
            base = _mix_color(self._parent_bg, accent, 0.14)
            hover = _mix_color(self._parent_bg, accent, 0.24)
        return base, hover, dis

    # v4.5：纯色扁平按钮，不再绘制玻璃高光（保留方法以兼容旧调用）
    HL = 0.0
    SH = 0.0
    RIM = 0.0
    HL_INSET = 10

    def _draw_hl(self):
        """v4.5：Material You 按钮为纯色扁平胶囊，不再绘制玻璃高光。"""
        return

    def _on_resize(self, _e=None):
        try:
            w, h = self.winfo_width(), self.winfo_height()
            if self._hl_size != (w, h):
                self._draw_hl()
        except Exception:
            pass

    def _sync_hl(self):
        if not self._show_hl:
            return
        try:
            fg = self._disabled_fg if self._state == "disabled" else self._base_fg
            self._canvas.itemconfig(
                "glass_hl",
                fill=self._apply_appearance_mode(_mix_color(fg, "#ffffff", self.HL)))
            self._canvas.itemconfig(
                "glass_sh",
                fill=self._apply_appearance_mode(_mix_color(fg, "#000000", self.SH)))
            self._canvas.itemconfig(
                "glass_rim",
                outline=self._apply_appearance_mode(
                    _mix_color(fg, "#ffffff", self.RIM)))
        except Exception:
            pass

    def set_accent(self, accent):
        self._accent = accent
        self._base_fg, self._hover_fg, self._disabled_fg = self._compute_fg(accent)
        self._text_color = self._compute_text_color()
        self._t = 0.0
        try:
            self.configure(fg_color=self._base_fg, hover_color=self._base_fg,
                           text_color=self._text_color)
            self._apply_look(0.0)
        except Exception:
            pass

    def configure(self, *args, **kwargs):
        """state 切换时同步底色（CTk 默认 disabled 只暗化文字，不改底色）。"""
        if kwargs.get("state") == "disabled":
            kwargs.setdefault("fg_color", self._disabled_fg)
        elif kwargs.get("state") in ("normal", "active"):
            kwargs.setdefault("fg_color", self._base_fg)
        # 高度变化时同步胶囊圆角
        h = kwargs.get("height")
        if h:
            kw_r = max(0, int(h) // 2)
            kwargs.setdefault("corner_radius", kw_r)
            self._layout_radius = kw_r
        ret = super().configure(*args, **kwargs)
        if kwargs.get("state") in ("disabled", "normal", "active"):
            self._sync_hl()
        return ret

    # ---------- 焦点环（已移除绘制，仅清理历史残留） ----------
    def _on_focus(self, _e=None):
        return

    def _on_blur(self, _e=None):
        try:
            self._canvas.delete("focus_ring")
        except Exception:
            pass

    # ---------- 悬停 / 按压 / 液态玻璃高光 ----------
    # 注意：方法名不能叫 _on_enter/_on_leave/_on_release —— 会覆盖 CTkButton
    # 自己的同名处理器（CTkButton 在 __init__ 里把 self._on_release 绑到
    # canvas 上），导致 _mouse_inside 永远为 False、command 永远不触发，
    # 表现为「所有胶囊按钮点击没反应」。
    def _gb_enter(self, _e=None):
        super()._on_enter(_e)
        self._animate(1.0)
        self._sweep_sheen()

    def _gb_leave(self, _e=None):
        super()._on_leave(_e)
        self._animate(0.0)

    def _gb_press(self, _e=None):
        if getattr(self, "_state", "normal") == "disabled":
            return
        self._press_anim(1.0)
        if self._variant in ("solid", "legacy"):
            self._sweep_sheen()

    def _gb_release(self, _e=None):
        self._press_anim(0.0)

    def _press_anim(self, target):
        """按压缩放感：2 帧内阴影加深（不改变布局，零抖动）。"""
        if _ANIM_BUSY:
            self._press = target
            self._apply_look(self._t)
            return
        step = (target - self._press) / 2.0

        def tick():
            try:
                p = self._press + step
                if (step > 0 and p >= target) or (step < 0 and p <= target):
                    p = target
                self._press = p
                self._apply_look(self._t)
                if self._press != target:
                    self.after(14, tick)
            except Exception:
                pass

        tick()

    def _sweep_sheen(self):
        """v4.6.7：移除斜向高光扫过。

        用户反馈按钮上的斜向亮带像一块“奇怪阴影/色块”（尤其「扫描」实心
        按钮被扫过时出现半透明斜块）。FlClash 按钮本身是纯色扁平胶囊，
        这里直接不绘制；悬停变色与按压反馈保留。
        """
        return
        if _ANIM_BUSY or self._variant in ("ghost", "icon"):
            return
        if getattr(self, "_sheen_job", None) is not None:
            try:
                self.after_cancel(self._sheen_job)
            except Exception:
                pass
            self._sheen_job = None
        try:
            w, h = self.winfo_width(), self.winfo_height()
        except Exception:
            return
        if w < 64 or h < 22:
            return
        cv = self._canvas
        frames = T.AN.SHEEN_FRAMES
        delay = T.AN.SHEEN_DELAY
        band = max(14.0, w * 0.16)
        slant = h * 0.45
        x_min = h / 2.0 + band
        x_max = w - h / 2.0 - band
        if x_max <= x_min:
            return

        def draw_band(phase):
            cv.delete("glass_sheen")
            cx = x_min + (x_max - x_min) * phase
            # 高光颜色基于当前底色提亮，所有平移坐标限制在胶囊内
            fg = cv.itemcget("inner_parts", "fill") or self._base_fg
            try:
                rgb = self.winfo_rgb(fg)
                hex_fg = "#%02x%02x%02x" % (rgb[0] // 256, rgb[1] // 256, rgb[2] // 256)
            except Exception:
                hex_fg = self._base_fg
            light = (_mix_color(hex_fg, "#ffffff", 0.22)
                     if _is_dark(hex_fg) else _mix_color(hex_fg, "#ffffff", 0.42))
            y0, y1 = 4.0, h - 4.0
            pts = [
                cx, y0, cx + band, y0,
                cx + band - slant, y1, cx - slant, y1,
            ]
            cv.create_polygon(pts, fill=self._apply_appearance_mode(light),
                              outline="", tags=("glass_sheen",))
            try:
                # 放在底图之上；文字标签是独立窗口控件，天然在 canvas 之上
                cv.tag_raise("glass_sheen")
            except Exception:
                pass

        def tick(i=0):
            try:
                if not self.winfo_exists():
                    return
                if i > frames:
                    cv.delete("glass_sheen")
                    self._sheen_job = None
                    return
                # 缓出曲线：先快后慢
                raw = i / float(frames)
                phase = 1.0 - (1.0 - raw) * (1.0 - raw)
                draw_band(phase)
                self._sheen_job = self.after(delay, lambda: tick(i + 1))
            except Exception:
                self._sheen_job = None

        tick(0)

    def _animate(self, target):
        job = getattr(self, "_shine_job", None)
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
            self._shine_job = None
        # v4.2 忙时降级：直接跳到目标态，不排 after 链
        if _ANIM_BUSY:
            self._t = target
            self._apply_look(target)
            return
        step = (target - self._t) / self.ANIM_STEPS

        def tick():
            t = self._t + step
            if (step > 0 and t >= target) or (step < 0 and t <= target):
                t = target
            self._t = t
            self._apply_look(t)
            self._shine_job = (None if self._t == target
                               else self.after(self.ANIM_DELAY, tick))

        tick()

    def _apply_look(self, t):
        """整体变色：inner_parts + 文字/图标底色同步，避免文字被矩形框住。

        同时叠加按压态：在悬停混合色上再做一次轻微压暗（solid/tonal/legacy），
        ghost/icon 按压时提亮一点点，模拟 FlClash 的镜像按压反馈。
        """
        fg = _mix_color(self._base_fg, self._hover_fg, t)
        try:
            if self._press > 0.01 and getattr(self, "_state", "normal") != "disabled":
                dark = _is_dark(fg)
                if self._variant in ("ghost", "icon"):
                    fg = _mix_color(fg, "#ffffff" if dark else "#000000",
                                    0.07 * self._press)
                else:
                    fg = _mix_color(fg, "#000000" if dark else "#ffffff",
                                    0.10 * self._press)
        except Exception:
            pass
        try:
            c = self._apply_appearance_mode(fg)
            self._canvas.itemconfig("inner_parts", fill=c, outline=c)
            for attr in ("_text_label", "_image_label"):
                lbl = getattr(self, attr, None)
                if lbl is not None:
                    lbl.configure(bg=c)
        except Exception:
            pass


# 按钮规格：kind -> (高度, 圆角, 字号, 宽度)
_BTN_SPEC = {
    "lg":  dict(height=T.H.BTN_LG, corner_radius=T.H.BTN_LG // 2,
                size=T.FS.BODY, width=150),
    "md":  dict(height=T.H.BTN_MD, corner_radius=T.H.BTN_MD // 2,
                size=T.FS.BODY_S, width=96),
    "dlg": dict(height=T.H.BTN_MD, corner_radius=T.H.BTN_MD // 2,
                size=T.FS.BODY_S, width=88),
    "sm":  dict(height=28, corner_radius=14, size=T.FS.CAPTION, width=None),
    "icon": dict(height=36, corner_radius=18, size=T.FS.BODY, width=36),
}


def glass_btn(master, text, command=None, *, accent=None, kind="md",
              width=None, height=None, parent_bg=None, state=None,
              icon=None, icon_size=18, solid=False, variant=None, **kw):
    """统一按钮工厂。

    kind: lg 主操作 / md 工具栏次级 / dlg 对话框 / sm 卡片内 / icon 图标按钮
    variant: solid 实心强调 / tonal 淡强调 / ghost 透明 / icon 圆形透明
    solid: 兼容旧参数，等价于 variant="solid"
    """
    spec = dict(_BTN_SPEC.get(kind, _BTN_SPEC["md"]))
    spec["font"] = fnt(spec.pop("size"), "bold")
    w = spec.pop("width", None)
    h = spec.pop("height", None)
    if width is not None:
        w = width
    if height is not None:
        h = height
    kwargs = dict(spec)
    if w is not None:
        kwargs["width"] = w
    else:
        kwargs.pop("width", None)
    kwargs["height"] = h
    eff_variant = variant or ("solid" if solid else
                              ("icon" if kind == "icon" else "legacy"))
    if variant is None and kind == "icon":
        variant = "icon"
    if icon:
        tint = None
        if eff_variant == "solid":
            tint = "ink"          # 实心橙底 → 白色图标（i_ 资源已染白）
        elif eff_variant == "tonal":
            tint = "accent"       # primaryContainer 底 → 橙色图标
        img = ui_icon(icon, icon_size, tint=tint)
        if img is not None:
            kwargs["image"] = img
            kwargs["compound"] = "left"
    kwargs.update(kw)
    btn = GlassButton(master, text=text, command=command, accent=accent,
                      parent_bg=parent_bg, solid=solid, variant=variant,
                      **kwargs)
    if state:
        btn.configure(state=state)
    return btn

# =================================================================== 复合组件

class Metric(ctk.CTkFrame):
    """FlClash SpeedCard 风格指标卡：图标 + 标签 + 大数字 + 说明 + 迷你面积图。

    v4.6：从工具栏内联数字升级为独立 32 圆角玻璃卡片，带液态玻璃边光、
    平滑折线面积图与数值变化时的曲线绘入动效。
    `.value` 仍为 CTkLabel，兼容旧代码直接 configure(text=, text_color=)。
    """

    def __init__(self, master, label, color=None, width=None, align="w",
                 icon=None, accent=None, sub="", **kw):
        super().__init__(master, fg_color=config.C_CARD,
                         corner_radius=T.R.XXL, border_width=0, **kw)
        if width:
            self.configure(width=width)
        self._accent = accent or config.C_PRIMARY
        self._line_color = self._accent
        self._tone = color or config.C_PRIMARY
        self._unit = ""
        self._progress = 1.0
        self._chart_job = None
        self._phase = 0.0
        draw_card_shell(self, fg=config.C_CARD, radius=T.R.XXL,
                        border=config.C_CARD)

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=22, pady=(16, 0))
        if icon:
            ic = ctk.CTkLabel(head, text="", width=18, height=18,
                              fg_color="transparent")
            ic.pack(side="left", padx=(0, 7))
            img = ui_icon(icon, 16, tint="accent")
            if img is not None:
                ic.configure(image=img)
        self._label = ctk.CTkLabel(
            head, text=label, font=fnt(T.FS.BODY_S, "bold"),
            text_color=config.C_TEXT_2, anchor="w")
        self._label.pack(side="left", fill="x", expand=True)

        self.value = ctk.CTkLabel(
            self, text="—", font=num_fnt(T.FS.METRIC, "bold"),
            text_color=config.C_TEXT, anchor="w")
        self.value.pack(fill="x", padx=22, pady=(8, 0))

        self._sub = ctk.CTkLabel(
            self, text=sub, font=fnt(T.FS.CAPTION),
            text_color=config.C_TEXT_3, anchor="w")
        self._sub.pack(fill="x", padx=22, pady=(0, 0))

        _chart_h = max(42, int(round(44 * float(_UI_SCALE))))
        self._chart = tk.Canvas(self, height=_chart_h, bg=config.C_CARD,
                                highlightthickness=0, bd=0)
        self._chart.pack(fill="x", padx=16, pady=(2, 10))
        self._chart_photo = None
        self._chart.bind("<Configure>", lambda _e: self._draw_chart())
        self._draw_chart()

    def set_title(self, text):
        try:
            self._label.configure(text=text)
        except Exception:
            pass

    def set_sub(self, text):
        text = text or ""
        if getattr(self, "_last_sub", None) == text:
            return
        self._last_sub = text
        try:
            self._sub.configure(text=text)
        except Exception:
            pass

    def set_value(self, text, color=None):
        try:
            self.value.configure(text=text, text_color=color or config.C_TEXT)
            # 曲线颜色始终跟随卡片强调色，不随数值文字色（成功绿/正文白）改变
            self._line_color = self._accent
            self._pulse_chart()
        except Exception:
            pass

    def _pulse_chart(self):
        """数值变化：曲线从左向右绘入（Pillow 超采样，帧耗时约 2–3ms）。"""
        if _ANIM_BUSY:
            # 扫描/清理期间不重绘图表（每完成一项就渲染一次会拖慢主线程），
            # 等收尾的 set_value 统一绘入。
            self._progress = 1.0
            self._chart_dirty = True
            return
        if self._chart_job is not None:
            try:
                self.after_cancel(self._chart_job)
            except Exception:
                pass
            self._chart_job = None
        self._progress = 0.0
        frames = 4

        def tick(i=0):
            try:
                if not self.winfo_exists():
                    return
                self._progress = (i + 1) / float(frames)
                self._draw_chart()
                if i + 1 < frames:
                    self._chart_job = self.after(16, lambda: tick(i + 1))
                else:
                    self._progress = 1.0
                    self._chart_job = None
            except Exception:
                self._chart_job = None

        tick(0)

    @staticmethod
    def _wave_points(x0, x1, y_base, amp, phase=0.0, scale=1.0, n=64):
        """生成 64 点平滑波形（正弦叠加，无尖角），纯装饰面积图。

        Tk Canvas 不做抗锯齿，点足够密 + smooth=True 才能避免折线锯齿感。
        """
        pts = []
        for i in range(n):
            t = i / float(n - 1)
            v = (0.50
                 + 0.26 * math.sin(2 * math.pi * (0.82 * t + 0.08) + phase)
                 + 0.14 * math.sin(2 * math.pi * (1.90 * t + 0.35) + phase * 1.3)
                 + 0.06 * math.sin(2 * math.pi * (3.30 * t + 0.15) + phase * 0.7))
            v = max(0.03, min(1.0, v * scale))
            x = x0 + (x1 - x0) * t
            pts.append((x, y_base - amp * v))
        return pts

    def _draw_chart_pil(self, cv, w, h):
        """Pillow 3× 超采样绘制抗锯齿面积图（渐变填充 + 平滑双曲线）。

        Tk Canvas 原生椭圆/曲线无抗锯齿，无论 smooth 多少都会发糊/锯齿；
        这里用 Pillow 在高分辨率画布上画完再 LANCZOS 缩小，得到真正平滑的曲线。
        """
        ss = 4
        W, H = max(1, int(w * ss)), max(1, int(h * ss))
        card_rgb = _hex_rgb(config.C_CARD)
        accent = _hex_rgb(self._line_color)
        base = _PILImage.new("RGBA", (W, H), card_rgb + (255,))

        def S(pts):
            return [(x * ss, y * ss) for x, y in pts]

        sc = float(_UI_SCALE or 1.0)
        x0, x1 = 2.0, w - 2.0
        y_base = h - 2.0
        amp = h * 0.68
        prog = max(0.05, min(1.0, getattr(self, "_progress", 1.0)))

        main_pts = self._wave_points(x0, x1, y_base, amp,
                                     phase=0.0, scale=1.0, n=160)
        cut = max(2, int(len(main_pts) * prog))
        seg = main_pts[:cut]
        if len(seg) >= 2:
            # 渐变面积：顶部主色 30% → 底部 3%（用蒙版限制在曲线下方）
            poly = [(x0, y_base)] + seg + [(seg[-1][0], y_base)]
            mask = _PILImage.new("L", (W, H), 0)
            _PILImageDraw.Draw(mask).polygon(S(poly), fill=255)
            grad_col = _PILImage.new("RGBA", (1, H))
            gdata = []
            for yy in range(H):
                t = yy / float(max(1, H - 1))
                alpha = int(round((0.30 * (1.0 - t) + 0.03 * t) * 255))
                gdata.append((accent[0], accent[1], accent[2], alpha))
            grad_col.putdata(gdata)
            grad = grad_col.resize((W, H), _PILImage.NEAREST)
            grad.putalpha(_PILImageChops.multiply(grad.getchannel("A"), mask))
            base.alpha_composite(grad)

            draw = _PILImageDraw.Draw(base)
            # 第二条淡曲线（先画，在主曲线后面）
            pts2 = self._wave_points(x0, x1, y_base - 1, amp * 0.55,
                                     phase=1.1, scale=0.92, n=140)
            mix2 = _hex_rgb(_mix_color(config.C_CARD, self._line_color, 0.34))
            draw.line(S(pts2), fill=mix2 + (255,),
                      width=max(2, int(round(1.7 * sc * ss))),
                      joint="curve")
            # 主曲线（圆头 + 圆角连接；线宽按 DPI 缩放）
            lw = max(2, int(round(2.3 * sc * ss)))
            draw.line(S(seg), fill=accent + (255,), width=lw, joint="curve")
            rcap = lw / 2.0
            for px, py in (S([seg[0]])[0], S([seg[-1]])[0]):
                draw.ellipse([px - rcap, py - rcap, px + rcap, py + rcap],
                             fill=accent + (255,))
            # 末端小圆点（带卡片底色描边）
            ex, ey = S([seg[-1]])[0]
            rd = 3.6 * sc * ss
            draw.ellipse([ex - rd, ey - rd, ex + rd, ey + rd],
                         fill=accent + (255,), outline=card_rgb + (255,),
                         width=max(1, int(round(1.6 * sc * ss))))

        out = base.resize((w, h), _PILImage.LANCZOS).convert("RGB")
        buf = io.BytesIO()
        out.save(buf, "PNG")
        self._chart_photo = tk.PhotoImage(data=buf.getvalue())
        cv.delete("all")
        cv.create_image(0, 0, anchor="nw", image=self._chart_photo)

    def _draw_chart(self):
        try:
            cv = self._chart
            if not cv.winfo_exists():
                return
            w, h = cv.winfo_width(), cv.winfo_height()
            if w <= 10 or h <= 6:
                return
            if _HAS_PIL:
                self._draw_chart_pil(cv, w, h)
                return
            cv.delete("all")
            x0, x1 = 2.0, w - 2.0
            y_base = h - 2.0
            amp = h * 0.72
            prog = max(0.05, min(1.0, getattr(self, "_progress", 1.0)))
            pts2 = self._wave_points(x0, x1, y_base - 1, amp * 0.55,
                                     phase=1.1, scale=0.92, n=52)
            cv.create_line(*[c for p in pts2 for c in p],
                           fill=_mix_color(config.C_CARD, self._line_color, 0.34),
                           width=2, smooth=True, splinesteps=10,
                           capstyle="round", joinstyle="round")
            pts = self._wave_points(x0, x1, y_base, amp,
                                    phase=0.0, scale=1.0, n=64)
            cut = max(2, int(len(pts) * prog))
            seg = pts[:cut]
            if len(seg) >= 2:
                poly = [(x0, y_base)] + seg + [(seg[-1][0], y_base)]
                cv.create_polygon(
                    [c for p in poly for c in p],
                    fill=_mix_color(config.C_CARD, self._line_color, 0.16),
                    outline="")
                cv.create_line(*[c for p in seg for c in p],
                               fill=self._line_color, width=2,
                               smooth=True, splinesteps=10,
                               capstyle="round", joinstyle="round")
                ex, ey = seg[-1]
                cv.create_oval(ex - 3.5, ey - 3.5, ex + 3.5, ey + 3.5,
                               fill=self._line_color, outline=config.C_CARD,
                               width=2)
        except Exception:
            pass


class StatCard(Metric):
    """兼容旧名的指标（忽略 icon 参数）。"""

    def __init__(self, master, icon=None, label="", color=None, width=None, **kw):
        super().__init__(master, label, color=color, width=width,
                         icon=icon, **kw)


# =================================================================== 液态玻璃主操作

class HeroStatusCard(ctk.CTkFrame):
    """FlClash StatusCard 风格主卡片：状态徽章 + 大标题 + 双信息列 + 圆形主按钮。

    v4.6：右侧光斑/大圆按钮/旋转加载弧全部画在同一张原生 tk.Canvas 上，
    避免 CTk 逻辑缩放与 Canvas 物理像素混用的接缝/块状伪影；无外部投影。
    """

    TONES = {
        "idle": ("INPUT", "TEXT_2"),
        "primary": ("PRIMARY_SOFT", "PRIMARY"),
        "ok": ("SUCCESS_SOFT", "SUCCESS"),
        "warn": ("WARN_SOFT", "WARN"),
        "danger": ("DANGER_SOFT", "DANGER"),
    }

    def __init__(self, master, command=None, accent=None, **kw):
        super().__init__(master, fg_color=config.C_CARD,
                         corner_radius=T.R.XXL, border_width=0, **kw)
        self._accent = accent or config.C_PRIMARY
        self._command = command
        self._action_icon = "scan"
        self._action_state = "normal"
        self._busy = False
        self._hover = 0.0
        self._press = 0.0
        self._spin = 0.0
        self._phase = 0
        self._spin_job = None
        self._blob_job = None
        self._icon_photo = None
        self._action_photo = None
        try:
            self._scale = max(1.0, min(2.5, float(
                ctk.ScalingTracker.get_widget_scaling(master))))
        except Exception:
            self._scale = 1.0
        self._blob_color = _mix_color(config.C_CARD, self._accent, 0.15)
        draw_card_shell(self, fg=config.C_CARD, radius=T.R.XXL,
                        border=config.C_CARD)

        sc = self._scale
        self._cw = int(round(200 * sc))
        self._ch = int(round(160 * sc))
        self._cx = self._cw - int(round(88 * sc))
        self._cy = self._ch / 2.0
        self._blob_r = 68.0 * sc
        self._main_r = 36.0 * sc
        self._glow_r = 48.0 * sc

        self._action_cv = tk.Canvas(self, width=self._cw, height=self._ch,
                                    bg=config.C_CARD, highlightthickness=0,
                                    bd=0)
        self._action_cv.place(relx=1.0, x=-int(round(6 * sc)), rely=0.5,
                              anchor="e")
        self._action_cv.bind("<Motion>", self._on_motion, add="+")
        self._action_cv.bind("<Leave>", self._on_leave, add="+")
        self._action_cv.bind("<ButtonPress-1>", self._on_press, add="+")
        self._action_cv.bind("<ButtonRelease-1>", self._on_release, add="+")
        _set_hand_cursor(self._action_cv)

        left = ctk.CTkFrame(self, fg_color="transparent")
        # padx 为逻辑单位，CTkFrame.pack 会按窗口缩放；原先传 192*sc 被二次
        # 缩放，文字区右侧多占约 60px，长标题「发现 36.64 GB 可释放」被裁切。
        left.pack(side="left", fill="both", expand=True,
                  padx=(22, 172), pady=(15, 14))

        head = ctk.CTkFrame(left, fg_color="transparent")
        head.pack(fill="x")
        dot = ctk.CTkLabel(
            head, text="", width=24, height=24, corner_radius=T.R.SM,
            fg_color=_mix_color(config.C_CARD, self._accent, 0.18))
        dot.pack(side="left", padx=(0, 8))
        img = ui_icon("clock", 14, tint="accent")
        if img is not None:
            dot.configure(image=img)
        ctk.CTkLabel(head, text="状态", font=fnt(T.FS.BODY_S, "bold"),
                     text_color=config.C_TEXT_2, anchor="w").pack(side="left")
        self.badge = ctk.CTkLabel(
            head, text="就绪", font=fnt(T.FS.MICRO, "bold"),
            height=22, corner_radius=11, padx=10,
            fg_color=config.C_INPUT, text_color=config.C_TEXT_2)
        self.badge.pack(side="left", padx=(10, 0))

        self.title = ctk.CTkLabel(
            left, text="安全清理 C 盘垃圾", font=fnt(T.FS.HERO, "bold"),
            text_color=config.C_TEXT, anchor="w")
        self.title.pack(fill="x", pady=(8, 0))
        self._title_text = "安全清理 C 盘垃圾"
        self._title_fit_key = None
        self.title.bind("<Configure>", lambda _e: self._fit_title(), add="+")

        # FlClash 状态卡标签行：小圆角胶囊（US / Residential / Quality Good）
        self._chip_frame = ctk.CTkFrame(left, fg_color="transparent")
        self._chip_frame.pack(fill="x", pady=(6, 0))
        self._chips = []
        for _ in range(3):
            ch = ctk.CTkLabel(
                self._chip_frame, text="", font=fnt(T.FS.MICRO, "bold"),
                height=22, corner_radius=11, padx=8, pady=0,
                fg_color=config.C_INPUT, text_color=config.C_TEXT_2)
            self._chips.append(ch)
        self._set_chips("系统缓存 · 临时文件 · 日志")

        cols = ctk.CTkFrame(left, fg_color="transparent")
        cols.pack(fill="x", side="bottom")
        col_a = ctk.CTkFrame(cols, fg_color="transparent")
        col_a.pack(side="left", anchor="sw", padx=(0, 34))
        self.info_a_key = ctk.CTkLabel(col_a, text="C 盘已用",
                                       font=fnt(T.FS.MICRO),
                                       text_color=config.C_TEXT_3, anchor="w")
        self.info_a_key.pack(anchor="w")
        self.info_a_val = ctk.CTkLabel(col_a, text="—",
                                       font=num_fnt(T.FS.NUM, "bold"),
                                       text_color=config.C_TEXT, anchor="w")
        self.info_a_val.pack(anchor="w")
        col_b = ctk.CTkFrame(cols, fg_color="transparent")
        col_b.pack(side="left", anchor="sw")
        self.info_b_key = ctk.CTkLabel(col_b, text="可用空间",
                                       font=fnt(T.FS.MICRO),
                                       text_color=config.C_TEXT_3, anchor="w")
        self.info_b_key.pack(anchor="w")
        self.info_b_val = ctk.CTkLabel(col_b, text="—",
                                       font=num_fnt(T.FS.NUM, "bold"),
                                       text_color=config.C_TEXT, anchor="w")
        self.info_b_val.pack(anchor="w")
        self._paint_action()

    # ---------- 绘制 ----------
    def _fit_title(self, text=None):
        """标题超宽时自动缩小字号（HERO 28 → 最小 18），避免被光斑/画布裁切。"""
        try:
            if text is not None:
                self._title_text = text
                self.title.configure(text=text)
            text_now = (getattr(self, "_title_text", None)
                        or self.title.cget("text"))
            avail = self.title.winfo_width()
            if avail <= 40:
                return
            avail = max(40, avail - 2)
            key = (text_now, avail)
            if key == getattr(self, "_title_fit_key", None):
                return
            self._title_fit_key = key
            font = self.title.cget("font")
            for sz in range(T.FS.HERO, 17, -1):
                try:
                    font.configure(size=sz)
                    if font.measure(text_now) * self._scale <= avail:
                        break
                except Exception:
                    break
            else:
                try:
                    font.configure(size=18)
                except Exception:
                    pass
            try:
                self.title.configure(font=font)
            except Exception:
                pass
        except Exception:
            pass

    def _set_chips(self, text):
        """把「 · 」分隔的副标题拆成 FlClash 风格小胶囊标签。"""
        try:
            parts = [p.strip() for p in str(text or "").split("·") if p.strip()]
            for i, ch in enumerate(self._chips):
                if i < len(parts):
                    ch.configure(text=parts[i])
                    if not ch.winfo_ismapped():
                        ch.pack(side="left", padx=(0, 6))
                else:
                    ch.pack_forget()
        except Exception:
            pass

    def _main_color(self):
        c = self._accent
        if self._action_state == "disabled":
            return _mix_color(config.C_CARD, c, 0.40)
        if self._hover > 0.01:
            c = _mix_color(c, "#ffffff", 0.10 * self._hover)
        if self._press > 0.01:
            c = _mix_color(c, "#000000", 0.12 * self._press)
        return c

    def _paint_action(self):
        try:
            cv = self._action_cv
            if not cv.winfo_exists():
                return
            if _HAS_PIL:
                self._paint_action_pil(cv)
                return
            cv.delete("all")
            sc = self._scale
            cx, cy = self._cx, self._cy
            # 1) 柔光光斑（忙碌时轻微呼吸）
            br = self._blob_r + (2.5 * sc if (self._busy and self._phase) else 0)
            cv.create_oval(cx - br, cy - br, cx + br, cy + br,
                           fill=self._blob_color, outline="")
            # 2) 小气泡装饰（位于圆形按钮之外）
            bub = _mix_color(config.C_CARD, self._accent, 0.28)
            bx, by = cx + 44 * sc, cy - 53 * sc
            r1 = 4.5 * sc
            cv.create_oval(bx - r1, by - r1, bx + r1, by + r1,
                           fill=bub, outline="")
            b2x, b2y, r2 = cx - 52 * sc, cy + 50 * sc, 3.5 * sc
            cv.create_oval(b2x - r2, b2y - r2, b2x + r2, b2y + r2,
                           fill=_mix_color(config.C_CARD, self._accent, 0.22),
                           outline="")
            # 3) 按钮光晕（同心圆，非投影）
            main = self._main_color()
            r = self._main_r + self._hover * 2.0 * sc - self._press * 2.5 * sc
            for extra, alpha in ((10.0, 0.10), (6.0, 0.16)):
                rr = r + (extra + 2.0 * self._hover) * sc
                cv.create_oval(cx - rr, cy - rr, cx + rr, cy + rr,
                               fill=_mix_color(config.C_CARD, self._accent, alpha),
                               outline="")
            # 4) 主按钮圆 + 镜面高光/折射弧
            cv.create_oval(cx - r, cy - r, cx + r, cy + r,
                           fill=main, outline="")
            hr = r * 0.78
            cv.create_arc(cx - hr, cy - hr, cx + hr, cy + hr,
                          start=105, extent=70, style="arc",
                          outline=_mix_color(main, "#ffffff", 0.45), width=2)
            cv.create_arc(cx - r * 0.9, cy - r * 0.9,
                          cx + r * 0.9, cy + r * 0.9,
                          start=250, extent=55, style="arc",
                          outline=_mix_color(main, "#000000", 0.16), width=2)
            # 5) 图标
            try:
                tint = "ink" if self._action_state != "disabled" else None
                img = ui_icon(self._action_icon, 24, tint=tint)
                if img is not None:
                    self._icon_photo = img
                    cv.create_image(cx, cy, image=img)
                else:
                    cv.create_text(cx, cy, text="●", fill="#ffffff",
                                   font=("Segoe UI", int(20 * sc)))
            except Exception:
                pass
            # 6) 忙碌旋转弧
            if self._busy:
                rr = self._glow_r + 2.0 * sc
                cv.create_arc(cx - rr, cy - rr, cx + rr, cy + rr,
                              start=self._spin, extent=78, style="arc",
                              outline=self._accent, width=3)
                cv.create_arc(cx - rr, cy - rr, cx + rr, cy + rr,
                              start=self._spin + 180, extent=38, style="arc",
                              outline=_mix_color(config.C_CARD, self._accent, 0.35),
                              width=3)
        except Exception:
            pass

    def _paint_action_pil(self, cv):
        """Pillow 2× 超采样渲染 Hero cookie + 圆形按钮（缓存图标，静态图一次成型）。"""
        ss = 2
        w, h = self._cw, self._ch
        W, H = max(1, w * ss), max(1, h * ss)
        card_rgb = _hex_rgb(config.C_CARD)
        base = _PILImage.new("RGBA", (W, H), card_rgb + (255,))
        draw = _PILImageDraw.Draw(base)

        def F(v):
            return v * ss

        def rgb(hexcolor):
            return _hex_rgb(hexcolor) + (255,)

        sc = self._scale
        cx, cy = F(self._cx), F(self._cy)
        # 1) FlClash cookie 光斑（柔和 10 瓣；忙碌时染强主色，静态渲染）
        cookie_hex = _mix_color(config.C_CARD, self._accent,
                                0.25 if self._busy else 0.17)
        R = self._blob_r
        pts = []
        n = 200
        for i in range(n):
            th = 2.0 * math.pi * i / n
            rr = R * (0.925 + 0.075 * math.cos(10.0 * th))
            pts.append((F(self._cx + rr * math.cos(th)),
                        F(self._cy + rr * math.sin(th))))
        draw.polygon(pts, fill=rgb(cookie_hex))
        # 2) 小气泡装饰
        bub = rgb(_mix_color(config.C_CARD, self._accent, 0.28))
        bx, by, r1 = self._cx + 44 * sc, self._cy - 53 * sc, 4.5 * sc
        draw.ellipse([F(bx - r1), F(by - r1), F(bx + r1), F(by + r1)],
                     fill=bub)
        b2x, b2y, r2 = self._cx - 52 * sc, self._cy + 50 * sc, 3.5 * sc
        draw.ellipse([F(b2x - r2), F(b2y - r2), F(b2x + r2), F(b2y + r2)],
                     fill=rgb(_mix_color(config.C_CARD, self._accent, 0.22)))
        # 3) 按钮光晕（同心圆，非投影）
        main_hex = self._main_color()
        main_rgb = rgb(main_hex)
        r = self._main_r + self._hover * 2.0 * sc - self._press * 2.5 * sc
        for extra, alpha in ((10.0, 0.10), (6.0, 0.16)):
            rr = r + (extra + 2.0 * self._hover) * sc
            draw.ellipse([F(self._cx - rr), F(self._cy - rr),
                          F(self._cx + rr), F(self._cy + rr)],
                         fill=rgb(_mix_color(config.C_CARD, self._accent, alpha)))
        # 4) 主按钮圆
        draw.ellipse([F(self._cx - r), F(self._cy - r),
                      F(self._cx + r), F(self._cy + r)], fill=main_rgb)
        # 镜面高光弧（左上）+ 内侧折射暗弧（右下）
        lw = max(2, int(round(2.0 * sc * ss)))
        hr = r * 0.78
        draw.arc([F(self._cx - hr), F(self._cy - hr),
                  F(self._cx + hr), F(self._cy + hr)],
                 start=188, end=258,
                 fill=rgb(_mix_color(main_hex, "#ffffff", 0.45)), width=lw)
        rr2 = r * 0.90
        draw.arc([F(self._cx - rr2), F(self._cy - rr2),
                  F(self._cx + rr2), F(self._cy + rr2)],
                 start=52, end=112,
                 fill=rgb(_mix_color(main_hex, "#000000", 0.16)), width=lw)
        # 5) 图标（高分辨率预着色 PNG → LANCZOS，带缓存）
        try:
            tint = "ink" if self._action_state != "disabled" else None
            icon = _icon_pil(self._action_icon, 24 * ss, tint=tint)
            if icon is not None:
                icx = int(round(F(self._cx) - icon.width / 2.0))
                icy = int(round(F(self._cy) - icon.height / 2.0))
                base.alpha_composite(icon, (icx, icy))
            else:
                draw.text((F(self._cx), F(self._cy)), "●", fill=(255, 255, 255, 255),
                          anchor="mm")
        except Exception:
            pass
        out = base.resize((w, h), _PILImage.LANCZOS).convert("RGB")
        buf = io.BytesIO()
        out.save(buf, "PNG")
        self._action_photo = tk.PhotoImage(data=buf.getvalue())
        cv.delete("all")
        cv.create_image(0, 0, anchor="nw", image=self._action_photo)
        if self._busy:
            self._draw_spin_tk(cv)

    def _draw_spin_tk(self, cv):
        """忙碌旋转弧：矢量 canvas 局部重绘（约 0.1ms），不再整图重绘。"""
        try:
            cv.delete("spin")
            sc = self._scale
            cx, cy = self._cx, self._cy
            rr = self._glow_r + 2.0 * sc
            lw = max(2, int(round(3.0 * sc)))
            cv.create_arc(cx - rr, cy - rr, cx + rr, cy + rr,
                          start=self._spin, extent=78, style="arc",
                          outline=self._accent, width=lw, tags=("spin",))
            cv.create_arc(cx - rr, cy - rr, cx + rr, cy + rr,
                          start=self._spin + 180, extent=38, style="arc",
                          outline=_mix_color(config.C_CARD, self._accent, 0.35),
                          width=lw, tags=("spin",))
        except Exception:
            pass

    # ---------- 动效 ----------
    def _anim_float(self, attr, target):
        cur = getattr(self, attr)
        if _ANIM_BUSY:
            setattr(self, attr, target)
            self._paint_action()
            return
        step = (target - cur) / 3.0

        def tick():
            try:
                v = getattr(self, attr) + step
                if (step > 0 and v >= target) or (step < 0 and v <= target):
                    v = target
                setattr(self, attr, v)
                self._paint_action()
                if v != target:
                    self.after(16, tick)
            except Exception:
                pass

        tick()

    def _tick_spin(self):
        try:
            if not self.winfo_exists() or not self._busy:
                self._spin_job = None
                return
            self._spin = (self._spin - 26) % 360
            self._draw_spin_tk(self._action_cv)
            self._spin_job = self.after(50, self._tick_spin)
        except Exception:
            self._spin_job = None

    def _tick_blob(self):
        # 保留兼容占位：光斑不再逐帧重绘（曾导致扫描时主线程卡顿）
        self._blob_job = None

    # ---------- 鼠标 ----------
    def _in_button(self, e):
        try:
            dx = e.x - self._cx
            dy = e.y - self._cy
            return dx * dx + dy * dy <= (self._main_r + 10 * self._scale) ** 2
        except Exception:
            return False

    def _on_motion(self, e):
        if self._action_state == "disabled":
            return
        inside = self._in_button(e)
        target = 1.0 if inside else 0.0
        if target != (1.0 if self._hover > 0.5 else 0.0):
            self._anim_float("_hover", target)

    def _on_leave(self, _e=None):
        if self._hover > 0.01:
            self._anim_float("_hover", 0.0)
        if self._press > 0.01:
            self._anim_float("_press", 0.0)

    def _on_press(self, e):
        if self._action_state == "disabled" or not self._in_button(e):
            return
        self._anim_float("_press", 1.0)

    def _on_release(self, e):
        was = self._press > 0.01
        if was:
            self._anim_float("_press", 0.0)
        if (was and self._action_state != "disabled"
                and self._in_button(e) and self._command):
            try:
                self._command()
            except Exception:
                pass

    # ---------- 状态 ----------
    def _set_icon(self, name):
        if name and name != self._action_icon:
            self._action_icon = name
            self._paint_action()

    def _set_busy(self, busy):
        busy = bool(busy)
        if busy == self._busy:
            return
        self._busy = busy
        if busy:
            self._spin = 0.0
            self._tick_spin()
        else:
            for attr in ("_spin_job", "_blob_job"):
                job = getattr(self, attr)
                if job is not None:
                    try:
                        self.after_cancel(job)
                    except Exception:
                        pass
                    setattr(self, attr, None)
            self._phase = 0
        self._paint_action()
        if busy:
            self._draw_spin_tk(self._action_cv)

    def _set_state(self, state):
        state = "disabled" if state == "disabled" else "normal"
        if state != self._action_state:
            self._action_state = state
            self._paint_action()

    def update_content(self, *, title=None, subtitle=None, badge=None,
                       tone="idle", info_a=None, info_b=None,
                       action_icon=None, action_state=None, busy=None):
        try:
            if title is not None:
                self._fit_title(title)
                try:
                    self.after_idle(lambda: self._fit_title())
                except Exception:
                    pass
            if subtitle is not None:
                self._set_chips(subtitle)
            if badge is not None:
                bg_key, fg_key = self.TONES.get(tone, self.TONES["idle"])
                self.badge.configure(
                    text=badge,
                    fg_color=getattr(config, "C_" + bg_key),
                    text_color=getattr(config, "C_" + fg_key))
            if info_a is not None:
                self.info_a_key.configure(text=info_a[0])
                self.info_a_val.configure(text=info_a[1])
            if info_b is not None:
                self.info_b_key.configure(text=info_b[0])
                self.info_b_val.configure(text=info_b[1])
            changed = False
            if action_icon is not None and action_icon != self._action_icon:
                self._action_icon = action_icon
                changed = True
            if action_state is not None:
                st = "disabled" if action_state == "disabled" else "normal"
                if st != self._action_state:
                    self._action_state = st
                    changed = True
            if busy is not None:
                b = bool(busy)
                if b != self._busy:
                    self._busy = b
                    changed = True
                    if b:
                        self._spin = 0.0
                        self._tick_spin()
                    else:
                        for attr in ("_spin_job", "_blob_job"):
                            job = getattr(self, attr)
                            if job is not None:
                                try:
                                    self.after_cancel(job)
                                except Exception:
                                    pass
                                setattr(self, attr, None)
                        self._phase = 0
            if changed:
                # 合并成一次 Pillow 渲染（原先后续每个 setter 各重绘一次）
                self._paint_action()
        except Exception:
            pass


def ghost_icon_btn(parent, icon=None, command=None, *, text="", size=20,
                   width=26, height=24, hover=None, radius=T.R.SM,
                   font_size=T.FS.MICRO):
    """卡片/列表内的极简按钮：透明底，悬停才出现淡淡底色。

    与 GlassButton 的区别：fg 保持透明，卡片本身悬停变色时不会留下一块
    与卡片底色不一致的矩形补丁（CTk 透明子控件会跟随父级 configure 级联）。
    """
    img = ui_icon(icon, size) if icon else None
    kw = dict(text=text, width=width, height=height, fg_color="transparent",
              hover_color=hover or config.C_CARD_HOV, corner_radius=radius,
              border_width=0, command=command,
              font=fnt(font_size), text_color=config.C_TEXT_3)
    if img is not None:
        kw["image"] = img
        kw["compound"] = "left"
    btn = ctk.CTkButton(parent, **kw)
    _set_hand_cursor(btn)
    return btn


class NavItem:
    """侧边栏导航项：图标 + 名称 + 右侧数值。

    v4.6（FlClash / prism_ui NavigationSidebar）：
      - 选中行 = onSurface 8% 柔和底 + 左侧 3×16 主色竖条（高度滑入）+ 加粗文字
      - 选中/取消时底色与竖条 5 帧平滑过渡；悬停淡入 42% 选中底色
      - 图标选中用主色，未选中用 onSurfaceVariant 原生线框
    """

    def __init__(self, master, icon, text, command, active=False,
                 accent=None, start_pad=10, end_pad=10):
        self._command = command
        self.active = active
        self._accent = accent or config.C_PRIMARY
        self._parent_bg = config.C_SIDEBAR
        self._sel_fill = (_mix_color(self._parent_bg, "#ffffff", 0.08)
                          if _is_dark(self._parent_bg)
                          else _mix_color(self._parent_bg, "#000000", 0.07))
        self._v = 1.0 if active else 0.0
        self._hv = 0.0
        self._anim_job = None
        self.frame = ctk.CTkFrame(master, fg_color=self._parent_bg,
                                  corner_radius=10, height=T.H.NAV)
        self.frame.pack(fill="x", pady=2)
        self.frame.pack_propagate(False)

        self._icon = ctk.CTkLabel(self.frame, text="", width=20,
                                  fg_color=self._parent_bg)
        self._icon.pack(side="left", padx=(start_pad + 6, 10))
        self._icon_name = icon
        self._icon_size = 20
        self._icon_state = None
        if icon:
            self.set_icon(icon, 20)
        self._text = ctk.CTkLabel(
            self.frame, text=text, font=fnt(T.FS.BODY_S),
            text_color=config.C_TEXT if active else config.C_TEXT_3,
            anchor="w", fg_color=self._parent_bg)
        self._text.pack(side="left", fill="x", expand=True)
        self._count = ctk.CTkLabel(
            self.frame, text="", font=fnt(T.FS.MICRO),
            text_color=config.C_TEXT_4, anchor="e",
            fg_color=self._parent_bg)
        self._count.pack(side="right", padx=(4, end_pad))

        for w in (self.frame, self._icon, self._text, self._count):
            w.bind("<Enter>", self._on_enter, add="+")
            w.bind("<Leave>", self._on_leave, add="+")
            w.bind("<Button-1>", self._on_click, add="+")
            _set_hand_cursor(w)
        self._apply()

    # ---------- 交互 ----------
    def _on_click(self, _e=None):
        if self._command:
            self._command()

    def _on_enter(self, _e=None):
        if self.active:
            return
        self._animate_hover(1.0)

    def _on_leave(self, _e=None):
        self._animate_hover(0.0)

    # ---------- 动效 ----------
    def _animate_hover(self, target):
        # 悬停即时生效（CTkLabel 逐帧 configure 级联一次约 10ms，直接拖慢点击手感）
        self._hv = target
        self._apply()

    def _animate_select(self):
        # 选中态底色即时切换（去掉 5 帧 configure 级联 → 分类切换不再卡 30ms）
        self._v = 1.0 if self.active else 0.0
        self._apply()

    # ---------- 绘制 ----------
    def _apply(self):
        """底色 = 选中底/悬停底按进度混合；文字与图标状态同步。"""
        try:
            bg_t = max(self._v, 0.42 * self._hv) if not self.active else self._v
            col = _mix_color(self._parent_bg, self._sel_fill, min(1.0, bg_t))
            self.frame.configure(fg_color=col)
            for w in (self._icon, self._text, self._count):
                try:
                    w.configure(fg_color=col)
                except Exception:
                    pass
            self._text.configure(
                font=fnt(T.FS.BODY_S, "bold" if self.active else "normal"),
                text_color=config.C_TEXT if self.active else config.C_TEXT_3)
            self._count.configure(
                text_color=(self._accent if self.active else config.C_TEXT_4))
            self._apply_icon()
        except Exception:
            pass

    def set_active(self, active):
        active = bool(active)
        if active == self.active:
            return
        self.active = active
        self._apply_icon()
        self._animate_select()

    def set_count(self, text):
        try:
            self._count.configure(text=text)
        except Exception:
            pass

    def set_icon(self, name, size=20):
        self._icon_name = name
        self._icon_size = size
        self._icon_state = None
        self._apply_icon()

    def _apply_icon(self):
        """图标随选中态换色：选中用强调色，未选中用主题原生中性色。"""
        try:
            state = bool(self.active)
            if state == self._icon_state:
                return
            self._icon_state = state
            img = ui_icon(self._icon_name, self._icon_size,
                          tint=("accent" if state else None))
            if img is not None:
                self._icon.configure(image=img)
        except Exception:
            pass


class SegmentedControl(ctk.CTkFrame):
    """分段选择器（iOS 风格）：胶囊底 + 滑动选中块。

    用于设置页主题切换等二选一/三选一场景，比按钮组更紧凑明确。

    注意：形参不能叫 ``options`` —— 会遮蔽 ``tkinter.Misc._options``，
    导致 ``TypeError: 'list' object is not callable``。用 ``items``。
    """

    def __init__(self, master, items, command=None, accent=None,
                 height=34, width=None, **kw):
        self._items = list(items)              # [(value, label)]
        self._command = command
        self._accent = accent or config.C_PRIMARY
        self._value = self._items[0][0] if self._items else None
        track = config.C_INPUT
        super().__init__(master, fg_color=track, corner_radius=height // 2,
                         height=height, width=width or 60 * len(self._items),
                         **kw)
        if width is None:
            self.configure(width=60 * max(1, len(self._items)))
        self.pack_propagate(False)
        self._height = height
        self._track = track

        self._anim_job = None
        self._col_state = {}
        self._inner = ctk.CTkFrame(self, fg_color="transparent")
        self._inner.pack(fill="both", expand=True, padx=3, pady=3)
        self._btns = {}
        for val, label in self._items:
            b = ctk.CTkLabel(self._inner, text=label,
                             font=fnt(T.FS.BODY_S, "bold"),
                             text_color=config.C_TEXT_3,
                             corner_radius=(height - 6) // 2,
                             fg_color=track)
            b.pack(side="left", fill="both", expand=True, padx=1)
            b.bind("<Button-1>", lambda _e, v=val: self.set_value(v))
            _set_hand_cursor(b)
            self._btns[val] = b
            self._col_state[val] = (track, config.C_TEXT_3)

    def set_value(self, value, notify=True):
        if value not in self._btns:
            return
        self._value = value
        # FlClash ConnectedButton：选中段 = 实心主色 + 白字（Material You）
        ink = "#ffffff" if _luma(self._accent) <= 170 else "#0e1524"
        targets = {}
        for val in self._btns:
            on = val == value
            targets[val] = ((self._accent, ink) if on
                            else (self._track, config.C_TEXT_3))
        if self._anim_job is not None:
            try:
                self.after_cancel(self._anim_job)
            except Exception:
                pass
            self._anim_job = None
        starts = dict(self._col_state)
        if _ANIM_BUSY:
            self._apply_colors(targets)
        else:
            frames = 4

            def step(i=0):
                try:
                    if not self.winfo_exists():
                        return
                    p = (i + 1) / float(frames)
                    e = 1.0 - (1.0 - p) ** 2
                    state = {}
                    for val, (tbg, tfg) in targets.items():
                        sbg, sfg = starts.get(val, (self._track, config.C_TEXT_3))
                        state[val] = (_mix_color(sbg, tbg, e),
                                      _mix_color(sfg, tfg, e))
                    self._apply_colors(state)
                    if i + 1 >= frames:
                        self._col_state = targets
                        self._apply_colors(targets)
                        self._anim_job = None
                    else:
                        self._anim_job = self.after(16, lambda: step(i + 1))
                except Exception:
                    self._anim_job = None

            step(0)
        if notify and self._command:
            self._command(value)

    def _apply_colors(self, state):
        for val, b in self._btns.items():
            pair = state.get(val)
            if not pair:
                continue
            try:
                b.configure(fg_color=pair[0], text_color=pair[1])
            except Exception:
                pass
        self._col_state = dict(state)

    # 兼容别名（设置页用 set(value) 初始化选中态）
    def set(self, value, notify=False):
        self.set_value(value, notify=notify)

    def get(self):
        return self._value


class SectionTitle(ctk.CTkFrame):
    """区块小标题：左侧强调竖条 + 标题 + 右侧可选说明。"""

    def __init__(self, master, text, sub=None, color=None, **kw):
        color = color or config.C_PRIMARY
        super().__init__(master, fg_color="transparent", **kw)
        bar = ctk.CTkFrame(self, fg_color=color, width=3,
                           corner_radius=2, height=15)
        bar.pack(side="left", padx=(0, 9), pady=2)
        ctk.CTkLabel(self, text=text, font=fnt(T.FS.H3, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(side="left")
        if sub:
            ctk.CTkLabel(self, text=sub, font=fnt(T.FS.CAPTION),
                         text_color=config.C_TEXT_4).pack(side="left", padx=(10, 0))


class EmptyState(ctk.CTkFrame):
    """空状态占位：大图标 + 标题 + 说明 + 可选插槽。"""

    def __init__(self, master, icon="empty", title="", desc="", icon_size=44,
                 **kw):
        super().__init__(master, fg_color="transparent", **kw)
        ic = ctk.CTkLabel(self, text="")
        ic.pack(pady=(0, 12))
        img = ui_icon(icon, icon_size)
        if img is not None:
            ic.configure(image=img)
        if title:
            ctk.CTkLabel(self, text=title, font=fnt(T.FS.H2, "bold"),
                         text_color=config.C_TEXT).pack()
        if desc:
            ctk.CTkLabel(self, text=desc, font=fnt(T.FS.BODY_S),
                         text_color=config.C_TEXT_3,
                         justify="center").pack(pady=(6, 0))


class ProgressBar(ctk.CTkFrame):
    """自绘进度条：圆角轨道 + 圆角填充 + 顶部微光。

    不使用 CTkProgressBar —— 它每次 set() 都重建字形路径；本实现在
    canvas 上直接改 coords，成本 <0.05ms。

    v4.4：默认 2px 细线（窗口底部通栏进度），canvas 底色可跟随父级。
    """

    def __init__(self, master, height=2, color=None, bg=None, **kw):
        color = color or config.C_PRIMARY
        super().__init__(master, fg_color="transparent", height=height, **kw)
        self._h = height
        self._color = color
        self._value = 0.0
        self._bg = config.C_BG if bg is None else bg
        self._cv = tk.Canvas(self, height=height, highlightthickness=0,
                             bd=0, bg=self._bg)
        self._cv.pack(fill="x", expand=True)
        self._cv.bind("<Configure>", lambda _e: self._redraw())

    def set(self, value):
        self._value = max(0.0, min(1.0, float(value)))
        self._redraw()

    def _redraw(self):
        try:
            w = self._cv.winfo_width()
            h = self._h
            if w <= 2:
                return
            self._cv.delete("all")
            r = h / 2.0
            self._cv.create_polygon(rounded_poly(0, 0, w, h, r), smooth=True,
                                    fill=config.C_INPUT if h > 4 else config.C_HAIRLINE,
                                    outline="")
            fw = max(0.0, w * self._value)
            if fw > 1:
                r2 = min(r, fw / 2.0)
                self._cv.create_polygon(
                    rounded_poly(0, 0, fw, h, r2), smooth=True,
                    fill=self._color, outline="")
                if fw > 12 and h > 4:
                    self._cv.create_line(
                        r2, 1.5, fw - r2, 1.5, width=1,
                        fill=_mix_color(self._color, "#ffffff", 0.35))
        except Exception:
            pass


class Dropdown(ctk.CTkFrame):
    """轻量下拉选择器（替代 CTkOptionMenu 的厚重外观）。"""

    def __init__(self, master, values, command=None, width=180,
                 placeholder="请选择", **kw):
        super().__init__(master, fg_color=config.C_INPUT,
                         corner_radius=T.R.LG, height=T.H.BTN_MD,
                         width=width, border_width=0, **kw)
        self.pack_propagate(False)
        self._values = list(values)
        self._command = command
        self._value = None
        self._popup = None
        draw_card_shell(self, fg=config.C_INPUT, radius=T.R.LG,
                        border=config.C_HAIRLINE, hl=False, shadow=False)
        self._lbl = ctk.CTkLabel(self, text=placeholder,
                                 font=fnt(T.FS.BODY_S), text_color=config.C_TEXT_3,
                                 anchor="w")
        self._lbl.pack(side="left", fill="both", expand=True, padx=(12, 4))
        caret = ctk.CTkLabel(self, text="⌄", font=fnt(T.FS.BODY),
                             text_color=config.C_TEXT_3, width=20)
        caret.pack(side="right", padx=(0, 8))
        for w in (self, self._lbl, caret):
            w.bind("<Button-1>", self._toggle)
            _set_hand_cursor(w)

    def _toggle(self, _e=None):
        if self._popup is not None:
            self._close()
            return
        try:
            top = tk.Toplevel(self)
            top.wm_overrideredirect(True)
            top.attributes("-topmost", True)
            style_popup(top)
            self._popup = top
            box = ctk.CTkFrame(top, fg_color=config.C_SIDEBAR,
                               corner_radius=T.R.LG, border_width=0)
            box.pack()
            draw_card_shell(box, fg=config.C_SIDEBAR, radius=T.R.LG,
                            border=config.C_HAIRLINE_2, hl=False, shadow=False)
            for v in self._values:
                it = ctk.CTkLabel(box, text=str(v), font=fnt(T.FS.BODY_S),
                                  text_color=config.C_TEXT, anchor="w",
                                  corner_radius=T.R.SM, height=30, width=160)
                it.pack(fill="x", padx=6, pady=1)
                it.bind("<Button-1>", lambda _e, val=v: self._pick(val))
                it.bind("<Enter>", lambda _e, b=it: b.configure(
                    fg_color=config.C_CARD_HOV))
                it.bind("<Leave>", lambda _e, b=it: b.configure(
                    fg_color="transparent"))
                _set_hand_cursor(it)
            self.update_idletasks()
            x = self.winfo_rootx()
            y = self.winfo_rooty() + self.winfo_height() + 4
            top.wm_geometry(f"+{x}+{y}")
            top.bind("<FocusOut>", lambda _e: self._close())
        except Exception:
            self._close()

    def _pick(self, value):
        self._value = value
        try:
            self._lbl.configure(text=str(value), text_color=config.C_TEXT)
        except Exception:
            pass
        self._close()
        if self._command:
            self._command(value)

    def _close(self):
        if self._popup is not None:
            try:
                self._popup.destroy()
            except Exception:
                pass
            self._popup = None

    def get(self):
        return self._value

    def set(self, value):
        self._pick(value)


# =================================================================== 轻量规则卡片
# v4.6.4：整张卡 = 1 个 tk.Canvas + 1 张 Pillow 预渲染底图（文字/图标/徽章全部
# 画进位图，抗锯齿且无 CTk 圆角重绘开销）。选中态/悬停只改 canvas 的
# card_border 描边与复选框小图（<0.2ms），切换分类/点击/滚动不再掉帧。

_PIL_FONT_CACHE = {}
_CARD_CHECK_CACHE = {}


def _pil_font(kind, px):
    """加载 PIL 字体（CJK 微软雅黑 / 拉丁 Segoe UI Semibold），带缓存。"""
    px = max(6, int(round(px)))
    key = (kind, px)
    f = _PIL_FONT_CACHE.get(key)
    if f is not None:
        return f
    windir = _os.environ.get("WINDIR", r"C:\Windows")
    fonts = _os.path.join(windir, "Fonts")
    if kind == "num":
        cands = ["seguisb.ttf", "segoeuib.ttf", "msyhbd.ttc"]
    elif kind == "bold":
        cands = ["msyhbd.ttc", "msyh.ttc", "segoeuib.ttf", "arialbd.ttf"]
    else:
        cands = ["msyh.ttc", "msyhbd.ttc", "segoeui.ttf", "arial.ttf"]
    for name in cands:
        path = _os.path.join(fonts, name)
        if _os.path.isfile(path):
            try:
                f = _PILImageFont.truetype(path, px)
                _PIL_FONT_CACHE[key] = f
                return f
            except Exception:
                continue
    try:
        f = _PILImageFont.load_default()
    except Exception:
        f = None
    _PIL_FONT_CACHE[key] = f
    return f


def _ellipsize_font(text, font, max_px):
    """按像素宽度用字体实际字宽截断 + 省略号。"""
    try:
        text = str(text or "")
        if max_px <= 0 or font is None:
            return ""
        if font.getlength(text) <= max_px:
            return text
        ell = "…"
        if font.getlength(ell) > max_px:
            return ""
        lo, hi = 0, len(text)
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if font.getlength(text[:mid]) + font.getlength(ell) <= max_px:
                lo = mid
            else:
                hi = mid - 1
        return text[:lo].rstrip() + ell
    except Exception:
        return str(text or "")


def _card_checkbox_photo(selected, accent):
    """预渲染 20px 复选框（未选/选中），返回 PhotoImage（4× 超采样）。"""
    key = (bool(selected), accent, config.CURRENT_THEME, ui_icon_px(20))
    cached = _CARD_CHECK_CACHE.get(key)
    if cached is not None:
        return cached
    if not _HAS_PIL:
        return None
    try:
        px = ui_icon_px(20)
        ss = 4
        W = max(8, px * ss)
        im = _PILImage.new("RGBA", (W, W), (0, 0, 0, 0))
        d = _PILImageDraw.Draw(im)
        r = int(round(W * 0.28))
        if selected:
            d.rounded_rectangle([0, 0, W - 1, W - 1], radius=r,
                                fill=_hex_rgb(accent) + (255,))
            # 白色对勾
            lw = max(2, int(round(W * 0.10)))
            p1 = (int(W * 0.24), int(W * 0.52))
            p2 = (int(W * 0.43), int(W * 0.71))
            p3 = (int(W * 0.77), int(W * 0.31))
            d.line([p1, p2, p3], fill=(255, 255, 255, 255), width=lw,
                   joint="curve")
            rr = lw / 2.0
            for q in (p1, p3):
                d.ellipse([q[0] - rr, q[1] - rr, q[0] + rr, q[1] + rr],
                          fill=(255, 255, 255, 255))
        else:
            d.rounded_rectangle([0, 0, W - 1, W - 1], radius=r,
                                fill=_hex_rgb(config.C_CARD) + (255,),
                                outline=_hex_rgb(config.C_RIM) + (255,),
                                width=max(1, int(round(W * 0.075))))
        out = im.resize((px, px), _PILImage.LANCZOS)
        buf = io.BytesIO()
        out.save(buf, "PNG")
        photo = tk.PhotoImage(data=buf.getvalue())
        _CARD_CHECK_CACHE[key] = photo
        return photo
    except Exception:
        return None


class _CardCheckbox:
    """复选框适配器：兼容旧代码 checkbox.select()/deselect()。"""

    def __init__(self, card, var):
        self._card = card
        self._var = var

    def select(self):
        try:
            self._var.set("on")
            self._card.set_selected(True)
        except Exception:
            pass

    def deselect(self):
        try:
            self._var.set("off")
            self._card.set_selected(False)
        except Exception:
            pass


_CARD_SURFACE_CACHE = {}
_PLATE_PIL_CACHE = {}
_PILL_PIL_CACHE = {}
_CARD_BORDER_CACHE = {}


def _card_border_photo(w, h, color, line_logical=1.0):
    """抗锯齿卡片描边（Pillow 4× 超采样 RGBA，透明底仅描边）。"""
    if not _HAS_PIL or w <= 10 or h <= 10 or not color:
        return None
    s = float(_UI_SCALE or 1.0)
    try:
        lw_log = max(0.5, float(line_logical))
    except Exception:
        lw_log = 1.0
    key = (w, h, color, round(lw_log, 2), config.CURRENT_THEME)
    got = _CARD_BORDER_CACHE.get(key)
    if got is not None:
        return got
    try:
        ss = 4
        # 内缩 2px（与旧 polygon 的 INSET=2 一致）：返回 (w-4, h-4) 的描边图，
        # 由调用方放在 (2,2)；bbox 仍严格是「卡片宽度 - 4」。
        bw_img = max(4, w - 4)
        bh_img = max(4, h - 4)
        W, H = bw_img * ss, bh_img * ss
        im = _PILImage.new("RGBA", (W, H), (0, 0, 0, 0))
        d = _PILImageDraw.Draw(im)
        rad = max(2.0, (T.R.XXL * s - 2.0) * ss)
        lw = max(1, int(round(lw_log * s * ss)))
        d.rounded_rectangle([0, 0, W - 1, H - 1],
                            radius=rad, outline=color, width=lw)
        out = im.resize((bw_img, bh_img), _PILImage.LANCZOS)
        buf = io.BytesIO()
        out.save(buf, "PNG")
        photo = tk.PhotoImage(data=buf.getvalue())
        _CARD_BORDER_CACHE[key] = photo
        return photo
    except Exception:
        return None


def _card_surface_pil(w, h):
    """缓存的卡片圆角底图（BG + CARD 圆角），每个尺寸只超采样渲染一次。"""
    key = (w, h, config.C_CARD, config.C_BG, config.CURRENT_THEME)
    got = _CARD_SURFACE_CACHE.get(key)
    if got is not None:
        return got
    if not _HAS_PIL:
        return None
    try:
        ss = 4
        W, H = max(2, w * ss), max(2, h * ss)
        im = _PILImage.new("RGBA", (W, H), _hex_rgb(config.C_BG) + (255,))
        d = _PILImageDraw.Draw(im)
        rad = max(2, int(round(T.R.XXL * _UI_SCALE * ss)))
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=rad,
                            fill=_hex_rgb(config.C_CARD) + (255,))
        out = im.resize((w, h), _PILImage.LANCZOS)
        _CARD_SURFACE_CACHE[key] = out
        return out
    except Exception:
        return None


def _plate_pil(icon_name, accent, size_logical=34, icon_logical=20,
               png=None):
    """缓存的图标牌 RGBA（物理像素）：4× 底色 + 物理像素直接合成图标。"""
    s = float(_UI_SCALE or 1.0)
    px = max(8, int(round(size_logical * s)))
    ico_px = max(4, int(round(icon_logical * s)))
    key = ((hash(png), accent, px, ico_px) if png is not None
           else (icon_name, accent, px, ico_px, config.CURRENT_THEME))
    got = _PLATE_PIL_CACHE.get(key)
    if got is not None:
        return got
    if not _HAS_PIL:
        return None
    try:
        fill = _mix_color(config.C_CARD, accent,
                          0.14 if png is not None else 0.16)
        out = _plate_bg_pil(px, T.R.MD * s, fill)
        ic = None
        try:
            if png is not None:
                ic = _PILImage.open(io.BytesIO(png)).convert("RGBA")
                if ic.size != (ico_px, ico_px):
                    ic = ic.resize((ico_px, ico_px), _PILImage.LANCZOS)
            else:
                ic = _icon_pil(icon_name, icon_logical, tint=None)
        except Exception:
            ic = None
        if ic is not None:
            out.alpha_composite(ic, ((px - ic.width) // 2,
                                     (px - ic.height) // 2))
        _PLATE_PIL_CACHE[key] = out
        return out
    except Exception:
        return None


def _pill_pil(w, h, fill_hex):
    """缓存的圆角胶囊（物理像素，2× 超采样）。"""
    w = max(2, int(round(w)))
    h = max(2, int(round(h)))
    key = (w, h, fill_hex)
    got = _PILL_PIL_CACHE.get(key)
    if got is not None:
        return got
    if not _HAS_PIL:
        return None
    try:
        ss = 2
        W, H = w * ss, h * ss
        im = _PILImage.new("RGBA", (W, H), (0, 0, 0, 0))
        d = _PILImageDraw.Draw(im)
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=H // 2,
                            fill=_hex_rgb(fill_hex) + (255,))
        out = im.resize((w, h), _PILImage.LANCZOS)
        _PILL_PIL_CACHE[key] = out
        return out
    except Exception:
        return None


class RuleCard(tk.Canvas):
    """FlClash 风格清理项卡片：单 Canvas + Pillow 抗锯齿底图。

    对外兼容旧 CTk 卡片接口：`_canvas`、`_current_border`、
    `_current_border_width`、`_var`、`_checkbox`、`winfo_width/height`、
    `grid/grid_forget/pack_propagate` 等；`bbox("card_border")` 仍可用于
    布局回归测试。
    """

    CARD_H = CARD_H      # 与模块级 CARD_H 同步（112）

    def __init__(self, parent, *, rule, accent, category, icon_name, var,
                 detail_text=None, on_open=None, on_detail=None,
                 on_toggle=None, init_width=None, **kw):
        req_h = ui_icon_px(self.CARD_H)
        if init_width:
            super().__init__(parent, width=int(init_width), height=req_h,
                             bg=config.C_BG, highlightthickness=0, bd=0,
                             cursor="hand2", **kw)
        else:
            super().__init__(parent, height=req_h, bg=config.C_BG,
                             highlightthickness=0, bd=0, cursor="hand2", **kw)
        self.rule = rule
        self._accent = accent
        self._category = category
        self._icon_name = icon_name
        self._var = var
        self._detail_text = detail_text
        self._on_open = on_open
        self._on_detail = on_detail
        self._on_toggle = on_toggle
        self._app_png = None
        self._bg_photo = None
        self._border_photo = None
        self._check_photo = None
        self._size_cache = None
        self._btn_hits = []
        self._canvas = self
        self._current_border = config.C_CARD
        self._current_border_width = 1
        self._checkbox = _CardCheckbox(self, var)
        self._render_job = None
        self._init_width = int(init_width) if init_width else None
        self.bind("<Configure>", self._on_configure, add="+")
        self.bind("<Button-1>", self._on_click, add="+")
        if self._init_width:
            # 用已知列宽先渲染好底图，首次映射直接显示，不等待 Configure 抖动
            self._size_cache = (self._init_width, req_h)
            self._pre_photo_size = (self._init_width, req_h)
            try:
                self._render_base_for(self._init_width, req_h)
            except Exception:
                pass

    # 兼容 CTkFrame 接口
    def pack_propagate(self, *_a, **_k):
        return None

    def grid_propagate(self, *_a, **_k):
        return None

    @property
    def checkbox(self):
        return self._checkbox

    # ---------- 状态 ----------
    def set_border(self, color=None, width=None):
        """更新描边颜色/线宽（抗锯齿 Pillow 图元，兼容旧 itemconfig 调用方）。"""
        if color is not None:
            self._current_border = color
        if width is not None:
            self._current_border_width = width
        try:
            w, h = self.winfo_width(), self.winfo_height()
            # 卡片尚未完成布局/重排到一半时会读到 1/34px 等瞬态尺寸，必须回退到
            # 已渲染尺寸，否则会生成一张极窄的描边图（布局测试曾因此失败）。
            if w <= 80 or h <= 50:
                w, h = self._size_cache or (0, 0)
            if w <= 80 or h <= 50:
                return
            photo = _card_border_photo(
                w, h, self._current_border, self._current_border_width)
            if photo is not None:
                self._border_photo = photo
                if self.find_withtag("card_border"):
                    self.itemconfig("card_border", image=photo)
        except Exception:
            pass

    def set_selected(self, on):
        on = bool(on)
        self._current_border = config.C_PRIMARY if on else config.C_CARD
        self._current_border_width = 2.0 if on else 1.0
        self._sync_checkbox(True)
        self.set_border()

    def set_app_icon(self, png_bytes):
        self._app_png = png_bytes
        try:
            if self._size_cache is not None:
                self.after_idle(self._render_base)
        except Exception:
            pass

    def refresh(self):
        self._size_cache = None
        self._render_base()

    def _is_on(self):
        try:
            return self._var.get() == "on"
        except Exception:
            return False

    # ---------- 事件 ----------
    def _on_configure(self, _e=None):
        try:
            w, h = self.winfo_width(), self.winfo_height()
        except Exception:
            return
        if w <= 10 or h <= 10:
            return
        if self._size_cache == (w, h) and self._bg_photo is not None:
            if self._render_job is not None:
                try:
                    self.after_cancel(self._render_job)
                except Exception:
                    pass
                self._render_job = None
            return
        if self._bg_photo is None:
            # 首次映射立即渲染（截图/测试无需等防抖定时器）
            self._render_base_for(w, h)
            return
        if self._render_job is not None:
            try:
                self.after_cancel(self._render_job)
            except Exception:
                pass
            self._render_job = None
        # 仅窗口缩放时防抖重绘，_size_cache 在真正渲染完成后才更新
        try:
            self._render_job = self.after(60, self._render_now)
        except Exception:
            self._render_now()

    def _render_now(self):
        self._render_job = None
        try:
            w, h = self.winfo_width(), self.winfo_height()
        except Exception:
            return
        if (w, h) == self._size_cache and self._bg_photo is not None:
            return
        self._render_base_for(w, h)

    def _on_click(self, e):
        try:
            ex, ey = int(e.x), int(e.y)
            for (x0, y0, x1, y1, cb) in self._btn_hits:
                if x0 <= ex <= x1 and y0 <= ey <= y1:
                    if cb:
                        try:
                            cb()
                        except Exception:
                            pass
                    return
            if self._var.get() == "on":
                self._var.set("off")
                self.set_selected(False)
            else:
                self._var.set("on")
                self.set_selected(True)
            if self._on_toggle:
                try:
                    self._on_toggle(self)
                except Exception:
                    pass
        except Exception:
            pass

    # ---------- 绘制 ----------
    def _sync_checkbox(self, update_image=False):
        try:
            photo = _card_checkbox_photo(self._is_on(), config.C_PRIMARY)
            self._check_photo = photo
            if update_image and photo is not None:
                self.itemconfig("card_check", image=photo)
            elif self._check_photo is not None:
                self.itemconfig("card_check", image=photo)
        except Exception:
            pass

    def _render_base(self):
        try:
            w, h = self.winfo_width(), self.winfo_height()
        except Exception:
            return
        self._render_base_for(w, h)

    def _render_base_for(self, w, h):
        """与未扫描预览卡同形的紧凑卡片（112 逻辑高）：单次 Pillow 合成。

        布局对齐 _show_empty_hint 的预览卡：左侧 32px 图标牌 + 标题，
        右侧尺寸胶囊（未扫描时为「待扫描」胶囊，其左侧多出复选框）；
        第二行单行描述；底行左侧分类 + 文件数，右侧主色动作链接。
        """
        if not _HAS_PIL or w <= 10 or h <= 10:
            return
        try:
            s = float(_UI_SCALE or 1.0)
            base = _card_surface_pil(w, h)
            if base is None:
                return
            base = base.copy()
            d = _PILImageDraw.Draw(base)
            rule = self.rule
            muted = _hex_rgb(config.C_TEXT_3) + (255,)
            faint = _hex_rgb(config.C_TEXT_4) + (255,)
            ink = _hex_rgb(config.C_TEXT) + (255,)

            pad = 16.0 * s
            top_y = 12.0 * s
            plate = 32.0 * s
            cb_px = 20.0 * s

            # ---- 顶行右侧：尺寸胶囊（与预览卡「待扫描」胶囊同位置/同高）----
            chip_h = 22.0 * s
            chip_font = _pil_font("bold", 11.0 * s)
            size_txt = fmt_size(rule.get("_size", 0))
            try:
                size_w = chip_font.getlength(size_txt)
            except Exception:
                size_w = len(size_txt) * 6.5 * s
            chip_w = size_w + 16.0 * s
            chip_x = w - pad - chip_w
            chip_y = top_y + (plate - chip_h) / 2.0
            pill = _pill_pil(int(round(chip_w)), int(round(chip_h)),
                             _mix_color(config.C_CARD, self._accent, 0.16))
            if pill is not None:
                base.alpha_composite(pill, (int(round(chip_x)),
                                            int(round(chip_y))))
            d.text((chip_x + chip_w / 2.0, chip_y + chip_h / 2.0), size_txt,
                   font=chip_font, fill=_hex_rgb(self._accent) + (255,),
                   anchor="mm")

            # 复选框紧邻尺寸胶囊左侧，保持与预览卡同样的左对齐（图标/标题不动）
            cb_x = chip_x - 8.0 * s - cb_px
            cb_y = top_y + (plate - cb_px) / 2.0

            # ---- 图标牌（32px，与预览卡一致）----
            px0 = pad
            pl = _plate_pil(self._icon_name, self._accent, 32, 18,
                            png=self._app_png)
            if pl is not None:
                base.alpha_composite(pl, (int(round(px0)),
                                          int(round(top_y))))

            # ---- 名称（单行省略，13pt 粗体）----
            name_font = _pil_font("bold", 13.0 * s)
            name_x = px0 + plate + 10.0 * s
            name_max = max(12.0 * s, cb_x - 10.0 * s - name_x)
            name_txt = _ellipsize_font(rule.get("name", ""), name_font,
                                       name_max)
            d.text((name_x, top_y + plate / 2.0), name_txt, font=name_font,
                   fill=ink, anchor="lm")

            # ---- 描述（单行省略，与预览卡同一行位）----
            desc_font = _pil_font("regular", 12.0 * s)
            desc_y = top_y + plate + 8.0 * s
            desc_txt = _ellipsize_font(rule.get("desc", ""), desc_font,
                                       w - 2 * pad)
            d.text((pad, desc_y), desc_txt, font=desc_font, fill=muted,
                   anchor="lt")

            # ---- 底行：左侧分类 + 文件数（需确认追加），右侧主色动作链接 ----
            foot_cy = h - 12.0 * s - 7.5 * s
            foot_font = _pil_font("regular", 11.0 * s)
            foot_bold = _pil_font("bold", 11.0 * s)
            cat_txt = self._category or ""
            cnt = int(rule.get("_count", 0) or 0)
            if cat_txt:
                cat_txt = f"{cat_txt} · {cnt:,} 个文件"
            else:
                cat_txt = f"{cnt:,} 个文件"
            d.text((pad, foot_cy), cat_txt, font=foot_font, fill=faint,
                   anchor="lm")
            if rule.get("warn"):
                try:
                    cw = foot_font.getlength(cat_txt)
                except Exception:
                    cw = len(cat_txt) * 6.5 * s
                d.text((pad + cw + 8.0 * s, foot_cy), "需确认",
                       font=foot_bold, fill=_hex_rgb(config.C_WARN) + (255,),
                       anchor="lm")

            self._btn_hits = []
            act_txt = (f"{self._detail_text} ›" if self._detail_text
                       else "打开位置 ›")
            try:
                aw = foot_bold.getlength(act_txt)
            except Exception:
                aw = len(act_txt) * 6.5 * s
            ax = w - pad - aw
            d.text((ax, foot_cy), act_txt, font=foot_bold,
                   fill=_hex_rgb(self._accent) + (255,), anchor="lm")
            self._btn_hits.append((ax - 4.0 * s, foot_cy - 11.0 * s,
                                   w - pad + 2.0 * s, foot_cy + 11.0 * s,
                                   self._on_detail if self._detail_text
                                   else self._on_open))
            # 详情卡额外保留「打开文件位置」文件夹图标（动作文字左侧）
            if self._detail_text:
                f_ic = _icon_pil("folder", 16, tint=None)
                if f_ic is not None:
                    fx = int(round(ax - 8.0 * s - f_ic.width))
                    fy = int(round(foot_cy - f_ic.height / 2.0))
                    base.alpha_composite(f_ic, (fx, fy))
                    self._btn_hits.append((fx - 6.0 * s,
                                           foot_cy - 11.0 * s,
                                           ax - 2.0 * s,
                                           foot_cy + 11.0 * s,
                                           self._on_open))

            out = base.convert("RGB")
            buf = io.BytesIO()
            out.save(buf, "PNG")
            self._bg_photo = tk.PhotoImage(data=buf.getvalue())
            self.delete("all")
            self.create_image(0, 0, anchor="nw", image=self._bg_photo,
                              tags=("card_bg",))
            # 卡片描边：Pillow 4× 超采样抗锯齿图（选中/悬停只换图，不重绘底图）
            b_photo = _card_border_photo(
                w, h, self._current_border, self._current_border_width)
            self._border_photo = b_photo
            if b_photo is not None:
                self.create_image(2, 2, anchor="nw", image=b_photo,
                                  tags=("card_border",))
            # 复选框（画布物理像素坐标）
            self._sync_checkbox(update_image=False)
            if self._check_photo is not None:
                self.create_image(int(round(cb_x)), int(round(cb_y)),
                                  anchor="nw", image=self._check_photo,
                                  tags=("card_check",))
            else:
                self.create_oval(cb_x, cb_y, cb_x + cb_px, cb_y + cb_px,
                                 outline=config.C_RIM, width=2,
                                 tags=("card_check",))
            self._size_cache = (w, h)
        except Exception:
            pass


class Toggle(ctk.CTkFrame):
    """Material 3 / FlClash 风格开关（Pillow 4× 超采样，滑块平滑位移动画）。

    v4.6.7：旧版 tk.Canvas 固定 48×28 物理像素（125% 屏不随 DPI 缩放）且
    `create_polygon(smooth=True)` 无抗锯齿 → 轨道/滑块边缘发虚。现在画布按
    `ui_icon_px(48×28)` 取物理尺寸，Pillow 4× 超采样后 LANCZOS 缩小缓存，
    轨道/滑块边缘圆润清晰；配色改为浅色轨道 + 白色滑块 + 细描边。
    """

    W, H = 48, 28

    def __init__(self, master, command=None, value=False, bg=None, **kw):
        super().__init__(master, fg_color="transparent", width=self.W,
                         height=self.H, **kw)
        self.pack_propagate(False)
        self._command = command
        self._on = bool(value)
        self._t = 1.0 if self._on else 0.0
        self._job = None
        self._bg = config.C_CARD if bg is None else bg
        self._cw = ui_icon_px(self.W)
        self._ch = ui_icon_px(self.H)
        self._photo = None
        self._cv = tk.Canvas(self, width=self._cw, height=self._ch,
                             highlightthickness=0, bd=0, bg=self._bg)
        self._cv.pack()
        self._cv.bind("<Button-1>", self._toggle)
        _set_hand_cursor(self._cv)
        self._paint()

    def _toggle(self, _e=None):
        self._on = not self._on
        self._animate_to(1.0 if self._on else 0.0)
        if self._command:
            self._command(self._on)

    def _animate_to(self, target):
        if _ANIM_BUSY:
            self._t = target
            self._paint()
            return
        if self._job is not None:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
            self._job = None
        start = self._t
        frames = 5

        def step(i=0):
            try:
                if not self.winfo_exists():
                    return
                # ease-out cubic
                p = (i + 1) / float(frames)
                e = 1.0 - (1.0 - p) ** 3
                self._t = start + (target - start) * e
                if i + 1 >= frames:
                    self._t = target
                    self._job = None
                else:
                    self._job = self.after(16, lambda: step(i + 1))
                self._paint()
            except Exception:
                self._job = None

        step(0)

    def _paint(self):
        try:
            w, h = self._cw, self._ch
            if w <= 4 or h <= 4:
                return
            t = max(0.0, min(1.0, self._t))
            if _HAS_PIL:
                photo = _toggle_photo(w, h, t)
                if photo is not None:
                    self._photo = photo
                    self._cv.delete("all")
                    self._cv.create_image(0, 0, anchor="nw", image=photo)
                    return
            # 无 Pillow 兜底：按物理像素缩放坐标
            self._cv.delete("all")
            u = w / float(self.W)
            off = _mix_color(config.C_INPUT, config.C_RIM, 0.22)
            track = _mix_color(off, config.C_PRIMARY, t)
            edge = _mix_color(track, config.C_RIM, 0.32)
            self._cv.create_polygon(
                rounded_poly(1 * u, 1 * u, w - 1 * u, h - 1 * u,
                             h / 2.0 - 1 * u),
                smooth=True, fill=track, outline=edge, width=1)
            cx = (self.H / 2.0 + (self.W - self.H) * t) * u
            r = 10.0 * u
            self._cv.create_oval(cx - r, h / 2.0 - r, cx + r, h / 2.0 + r,
                                 fill="#ffffff",
                                 outline=_mix_color("#ffffff", track, 0.55),
                                 width=max(1, int(round(u))))
        except Exception:
            pass

    def get(self):
        return self._on

    def set(self, value):
        value = bool(value)
        if value == self._on:
            return
        self._on = value
        self._animate_to(1.0 if value else 0.0)


_TOGGLE_PHOTO_CACHE = {}


def _toggle_photo(w, h, t):
    """缓存开关位图（物理像素，4× 超采样）：轨道 + 白色滑块 + 细描边。"""
    key = (w, h, int(round(t * 40)), config.C_INPUT, config.C_PRIMARY,
           config.C_RIM, config.CURRENT_THEME)
    got = _TOGGLE_PHOTO_CACHE.get(key)
    if got is not None:
        return got
    try:
        tt = key[2] / 40.0
        off_track = _mix_color(config.C_INPUT, config.C_RIM, 0.22)
        track = _mix_color(off_track, config.C_PRIMARY, tt)
        edge = _mix_color(track, config.C_RIM, 0.34 if tt < 0.5 else 0.18)
        knob_edge = _mix_color("#ffffff",
                              _mix_color(config.C_RIM, config.C_PRIMARY, tt),
                              0.55)
        ss = 4
        W, H = w * ss, h * ss
        u = w / 48.0
        im = _PILImage.new("RGBA", (W, H), (0, 0, 0, 0))
        d = _PILImageDraw.Draw(im)
        lw = max(1, int(round(1.0 * u * ss)))
        d.rounded_rectangle([0, 0, W - 1, H - 1], radius=H / 2.0,
                            fill=_hex_rgb(track) + (255,),
                            outline=_hex_rgb(edge) + (255,), width=lw)
        cx = (14.0 + 20.0 * tt) * u * ss
        cy = 14.0 * u * ss
        r = 10.0 * u * ss
        kw = max(1, int(round(1.0 * u * ss)))
        d.ellipse([cx - r, cy - r, cx + r, cy + r],
                  fill=(255, 255, 255, 255),
                  outline=_hex_rgb(knob_edge) + (255,), width=kw)
        out = im.resize((w, h), _PILImage.LANCZOS)
        buf = io.BytesIO()
        out.save(buf, "PNG")
        photo = tk.PhotoImage(data=buf.getvalue())
        _TOGGLE_PHOTO_CACHE[key] = photo
        return photo
    except Exception:
        return None

