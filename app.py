# -*- coding: utf-8 -*-
"""C盘垃圾清理工具 v4.0 · 主窗口（CleanerApp）。

v4.0 界面重构（设计系统驱动）
  - 颜色 / 字号 / 圆角 / 间距 / 高度 / 动效全部来自 theme.py 令牌，
    页面不再出现魔法数字，整体换肤只需改令牌。
  - 三级面板明度分层（BG → SURFACE → SURFACE_2 → SURFACE_3）替代重边框。
  - 头部：大标题 + 版本胶囊 + 图标按钮组（工具条式）。
  - 侧边栏：胶囊搜索框 + 分组导航（选中态 = 淡强调底 + 左侧竖条）。
  - 工具栏：主操作区 + 分隔线 + 编辑区 + 右侧统计指标卡。
  - 卡片：图标胶囊 + 标题 + 大小 + 描述 + 底行徽章/操作，
    选中态 = 1px 强调描边 + 左侧 3px 竖条（全部 canvas 内绘制）。
  - 状态栏：自绘进度条（<0.05ms/次）+ 状态点 + 百分比 + 已选统计。
  - 键盘：Enter 扫描 / Ctrl+A 全选 / Ctrl+Shift+A 全不选 / F5 重扫。
"""
import os
import sys
import time
import queue
import threading
import tkinter as tk
import tkinter.messagebox as mb
from concurrent.futures import ThreadPoolExecutor
import customtkinter as ctk

import config
import theme as T
from config import (APP_NAME, AUTHOR, VERSION, load_config, save_config,
                    apply_theme, _logger, detect_system_theme)
from widgets import (make_glass_card, make_card, draw_card_shell, bind_hover,
                     bind_border_hover,
                     fnt, mono_fnt, num_fnt, _mix_color, _is_dark, rounded_poly,
                     fmt_size, rule_visual, _set_hand_cursor,
                     GlassButton, glass_btn, ui_icon, rule_icon_photo,
                     make_badge, Tooltip, NavItem, StatCard, Metric,
                     SegmentedControl, SectionTitle, EmptyState, ProgressBar,
                     Toggle, Dropdown, ghost_icon_btn, style_popup,
                     animate_card_entrance, make_skeleton_cards,
                     start_skeleton_shimmer, set_anim_busy, CARD_H,
                     HeroStatusCard, set_ui_scale, image_from_png,
                     make_icon_plate, plate_photo_for_png, RuleCard)
from engine import (scan_rule, scan_rules_parallel, clean_files,
                    filter_files_by_selection, open_in_explorer)
from rules import build_rules
from icons import get_app_icon, resource_dir
from glass import apply_window_backdrop, style_titlebar
from dialogs import FolderDetailDialog, PackageDetailDialog, SettingsDialog

# 侧边栏分类元信息：cat -> (图标 key, 显示名, 默认强调色)
CAT_META = {
    "system": ("nav_system", "系统垃圾", "#7e9cff"),
    "browser": ("nav_browser", "浏览器", "#4fd1b0"),
    "app": ("nav_app", "应用缓存", "#e8b86a"),
    "dev": ("nav_dev", "开发工具", "#6ec1ea"),
    "game": ("nav_game", "游戏平台", "#b9a0ff"),
    "media": ("nav_media", "媒体工具", "#f0a6c8"),
    "cloud": ("nav_cloud", "云盘", "#7fdce6"),
    "driver": ("nav_driver", "驱动显卡", "#9aa7bd"),
    "deep": ("nav_deep", "深度扫描", "#b9a0ff"),
    "update": ("nav_update", "更新安装包", "#6ec1ea"),
}


def _cat_accent(cat):
    """分类强调色按当前主题实时取色。

    CAT_META 在模块导入时求值（此时是深色色板），主题切换后若继续用
    其中保存的色值，浅色主题下分类图标/选中条会沿用深色高亮色，对比度
    和观感都不对。这里复用 rule_visual 的主题感知色板。
    """
    try:
        if cat in ("deep", "update"):
            return rule_visual({"type": cat})[0]
        return rule_visual({"cat": cat})[0]
    except Exception:
        return config.C_PRIMARY


# 清理项 -> 线性图标（v4.4：卡片统一用中性线框图标，真实应用图标仍会
# 异步覆盖；只在找不到可用品牌图标时才显示这里的通用图标）
RULE_ICON = {
    "win_temp": "clean", "user_temp": "clean", "recycle": "trash",
    "prefetch": "clock", "wsus": "pkg", "delivery": "refresh",
    "thumb": "file", "wer": "cancel", "winlogs": "file",
    "crashdumps": "safe", "deep_apps": "nav_deep",
    "update_packages": "nav_update",
    "chrome_cache": "nav_browser", "edge_cache": "nav_browser",
    "firefox_cache": "nav_browser", "brave_cache": "nav_browser",
    "opera_cache": "nav_browser",
    "adobe_logs": "nav_media", "adobe_mediacache": "nav_media",
    "npm_cache": "nav_dev", "pip_cache": "nav_dev",
    "jetbrains": "nav_dev", "vscode": "nav_dev",
    "android_studio": "nav_dev",
    "steam": "nav_game", "epic": "nav_game", "battlenet": "nav_game",
    "ea_origin": "nav_game", "ubisoft": "nav_game", "gog": "nav_game",
    "spotify": "nav_media", "discord": "nav_media", "obs": "nav_media",
    "slack": "nav_media", "teams": "nav_media",
    "dropbox": "nav_cloud", "onedrive_logs": "nav_cloud",
    "baidu": "nav_cloud",
    "nvidia": "nav_driver", "amd": "nav_driver", "intel": "nav_driver",
    "wechat": "nav_app",
}


# SidebarItem：v4.0 起由 widgets.NavItem 实现，此处保留旧名以兼容历史引用。
SidebarItem = NavItem

# 卡片网格间距：_add_row 与 _relayout_cards 必须共用同一值，
# 否则扫描建卡（10,10）与排序/改列数重排后间隙会跳动。
CARD_GAP_X = 14
CARD_GAP_Y = 14


class CleanerApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        # v4.3.0：标题栏更干净（作者/版本移到界面内展示）；设置任务栏/标题图标
        self.title(f"{APP_NAME} {VERSION}")
        try:
            _base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
            _ico = os.path.join(_base, "app_icon.ico")
            if os.path.isfile(_ico):
                self.iconbitmap(_ico)
        except Exception:
            pass
        self._init_window_geometry()
        self.cfg = load_config()
        self.theme_pref = self.cfg.get("theme", "dark")   # 用户偏好：light/dark/auto
        self.glass_mode = bool(self.cfg.get("glass_mode", True))
        self.theme_name = (detect_system_theme() if self.theme_pref == "auto"
                           else self.theme_pref)
        apply_theme(self.theme_name)
        ctk.set_appearance_mode(self.theme_name)
        ctk.set_default_color_theme("blue")
        self.configure(fg_color=config.C_BG)
        # v4.4：毛玻璃是否真正生效（由 apply_backdrop 写入）；决定四周是否留缝
        self.glass_active = False
        self._gutter = 0
        self._brand_photo = None
        self._aurora_photo = None

        self.rules = build_rules()
        self.row_widgets = []
        self._card_cache = {}
        self._empty_widget = None
        self.scanning = False
        self.cleaning = False
        self.has_scanned = False
        self._closing = False
        self._cancel_requested = False
        self._cancel_event = threading.Event()
        self._settings_dlg = None
        self._open_dialogs = {}
        # 侧边栏分类过滤 / 搜索 / 勾选状态（跨过滤与主题切换保留）
        self._current_cat = None          # None=全部
        self._search_text = ""            # 小写、去空白（过滤用）
        self._search_raw = ""             # 原始输入（主题重建后回填搜索框）
        self._visible_rules = list(self.rules)
        self._visible_keys = {r.get("key") for r in self.rules}
        self._sel_state = {}              # {rule_key: bool}
        self._side_items = {}             # cat -> NavItem
        # 响应式网格：根据列表区宽度自动决定每行卡片数（1-4 列）
        self._cols = 2
        self._max_cols_cfg = 2
        self._col_width = 480
        # v4.2 流畅度：图标加载共享线程池（原来每张卡一个线程，40+ 线程争抢），
        # 待建卡队列 + 分批刷新（每帧最多 6 张，主线程不被建卡淹没），
        # 骨架屏占位（点击扫描瞬间即有反馈，不再“冻住”）。
        self._icon_executor = ThreadPoolExecutor(
            max_workers=2, thread_name_prefix="icon")
        self._pending_cards = []      # 已扫完待建卡的 rule（仅主线程触碰）
        self._flush_job = None        # 分批建卡的 after 句柄
        self._scan_done = 0
        self._scan_total = 0
        self._skeleton_host = None
        self._skeleton_stop = None
        # v4.2 线程安全：后台线程绝不直接碰 Tk（after 跨线程会
        # RuntimeError/死锁），只往 queue 里放结果，主线程定时来取。
        self._scan_queue = None
        self._scan_gen = 0            # 扫描代际（防止旧轮询串台）
        self._clean_queue = None
        self._clean_gen = 0

        self._build_shell()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Return>", self._on_return)
        self.bind("<Control-a>", self._on_select_all)
        self.bind("<Control-A>", self._on_select_all)
        self.bind("<Control-Shift-a>", self._on_select_none)
        self.bind("<Control-Shift-A>", self._on_select_none)
        self.bind("<F5>", lambda _e: self.start_scan())
        self.report_callback_exception = self._on_callback_exception

    @staticmethod
    def _on_callback_exception(exc_type, exc_value, exc_tb):
        import traceback
        if "invalid command name" in str(exc_value):
            return  # 已销毁控件的迟发回调，安全忽略
        traceback.print_exception(exc_type, exc_value, exc_tb)

    def _focus_entry(self):
        """焦点所在的文本输入框（搜索框等）；不在输入框内返回 None。

        全局快捷键必须先问这一句：Tk 会把键盘事件按 bindtags 依次交给
        输入框和窗口级绑定，窗口级不判断就会「在搜索框里按 Ctrl+A 变成
        全选清理项」。
        """
        try:
            fw = self.focus_get()
        except Exception:
            return None
        return fw if isinstance(fw, (ctk.CTkEntry, tk.Entry)) else None

    def _on_return(self, _e=None):
        """全局回车 = 开始扫描，但焦点在输入框时除外。

        否则在侧栏搜索框里敲回车也会触发扫描（用户本意只是确认搜索）。
        """
        if self._focus_entry() is not None:
            return
        self.start_scan()

    def _on_select_all(self, _e=None):
        """Ctrl+A：焦点在搜索框时全选框内文本，否则全选清理项。

        Windows 上 Tk 未给 Entry 绑定 Ctrl+A，这里补上文本全选，
        避免「按了没反应、清理项却被全部勾上」。
        """
        entry = self._focus_entry()
        if entry is not None:
            try:
                entry.select_range(0, "end")
                entry.icursor("end")
            except Exception:
                pass
            return "break"
        if self.cleaning:
            return
        self._set_all(True)

    def _on_select_none(self, _e=None):
        """Ctrl+Shift+A：全不选（输入框内不响应）。"""
        if self._focus_entry() is not None:
            return "break"
        if self.cleaning:
            return
        self._set_all(False)

    # ---------- 窗口几何 ----------
    def _init_window_geometry(self):
        """按屏幕实际可用尺寸自适应初始窗口，并居中。

        高 DPI / 小屏（如 1536×864 @125%）上固定 1280×840 会超出屏幕，
        故取「屏幕的 88%」为基准，并夹在 [1080×700, 1440×920] 区间内。
        """
        try:
            sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        except Exception:
            sw, sh = 1920, 1080
        w = max(1080, min(1440, int(sw * 0.88)))
        h = max(700, min(920, int(sh * 0.90)))
        x = max(0, (sw - w) // 2)
        y = max(0, (sh - h) // 2 - 12)
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.minsize(1000, 660)

    # ---------- 窗口背景 ----------
    def _apply_backdrop(self):
        """窗口背景：内容铺满整个客户区，不再留透明缝隙/外框描边。

        v4.6：FlClash 桌面端是内容贴边的全幅布局；v4.4/v4.5 四周 12px 的
        透明玻璃缝隙会在桌面上形成一圈「莫名阴影/边框」。现在 content
        直接铺满窗口，毛玻璃开关只影响标题栏/系统背景着色（若有），
        视觉上的液态玻璃由卡片自绘边光、光斑与高光动画承担。
        """
        active = False
        try:
            active = bool(apply_window_backdrop(self, config.C_BG,
                                                self.glass_mode))
        except Exception:
            active = False
        self.glass_active = active
        self._gutter = 0
        try:
            self.configure(fg_color=config.C_BG)
        except Exception:
            pass
        # 标题栏与内容同色（Win11 22H2+；不支持时静默跳过）
        try:
            style_titlebar(self, self.theme_name, bg=config.C_BG,
                           text=config.C_TEXT_2, border=config.C_BG)
            # 窗口映射完成后再补一次：部分 Windows 版本会丢弃映射前的
            # DWM 属性，导致标题栏停留在系统默认灰。
            self.after(160, lambda: style_titlebar(
                self, self.theme_name, bg=config.C_BG,
                text=config.C_TEXT_2, border=config.C_BG))
        except Exception:
            pass

    # ================= 布局 =================
    def _build_shell(self):
        """按当前主题构建主界面；主题切换时复用。

        v4.6 布局（FlClash Dashboard · Liquid Glass）：
          ┌──────────┬────────────────────────────────────┐
          │ 侧栏 224 │ 页头 58（标题 + 圆图标按钮）        │
          │ 品牌     │ ┌ 状态 Hero ─┐ ┌指标卡┐┌指标卡┐  │
          │ 搜索     │ │ 徽章/标题/  │ │文件数││可释放│  │  164
          │ 分类导航 │ │ 双信息+圆钮 │ │面积图││面积图│  │
          │ …        │ └────────────┘ └─────┘└─────┘  │
          │ 安全卡   │ ┌ 操作条（扫描/清理/取消/全选…）┐  │  64
          │          │ └──────────────────────────────┘  │
          │          │ 清理项目卡片网格（3 列 × 32 圆角）  │
          │          │ 状态栏 + 底部 2px 贯通进度线        │
          └──────────┴────────────────────────────────────┘
        """
        self._apply_backdrop()
        set_ui_scale(self)
        self.content = ctk.CTkFrame(self, fg_color=config.C_BG,
                                    corner_radius=0)
        self.content.pack(fill="both", expand=True)
        self.content.lift()

        body = ctk.CTkFrame(self.content, fg_color="transparent")
        body.pack(fill="both", expand=True)
        self._build_sidebar(body)
        main = ctk.CTkFrame(body, fg_color="transparent")
        main.pack(side="left", fill="both", expand=True,
                  padx=(T.SP.LG, T.SP.XL), pady=(0, 0))
        self._build_page_header(main)
        self._build_hero_row(main)
        self._build_toolbar(main)
        # 先 pack 底部状态栏（side=bottom 优先拿到高度），再让列表区占满剩余，
        # 否则列表区 expand 会把状态栏挤到窗口外（底部文字被裁切）
        self._build_status_bar(main)
        self._build_list_area(main)
        self._sync_hero()

    def _toggle_theme(self):
        """循环切换主题：light → dark → auto → light。"""
        order = ["light", "dark", "auto"]
        cur = self.theme_pref if self.theme_pref in order else "dark"
        self.apply_theme_pref(order[(order.index(cur) + 1) % len(order)])

    def apply_theme_pref(self, pref):
        """按指定偏好应用主题并重建界面（头部按钮与设置对话框共用）。

        auto 模式根据系统主题动态应用（darkdetect），重启自动跟随系统变化。
        扫描/清理中拒绝切换，返回 False。
        """
        if self.scanning or self.cleaning:
            return False
        # 先关闭所有已打开的详情对话框
        for dlg in list(self._open_dialogs.values()):
            try:
                dlg._on_close()
            except Exception:
                pass
        self._open_dialogs.clear()
        self.theme_pref = pref
        self.theme_name = (detect_system_theme() if pref == "auto" else pref)
        self.cfg["theme"] = pref
        save_config(self.cfg)
        apply_theme(self.theme_name)
        ctk.set_appearance_mode(self.theme_name)
        self._rebuild_ui()
        return True

    def _rebuild_ui(self):
        """主题切换后整体重建界面，并恢复状态（扫描结果 / 计数 / 进度）。"""
        self.content.destroy()
        self.row_widgets = []
        self._card_cache = {}
        self._empty_widget = None
        self._cols = 2
        self._max_cols_cfg = 2
        self._col_width = 480
        self._last_wrap = None
        self._build_shell()
        self._sync_sidebar_counts()
        if self.has_scanned:
            self._apply_visible_rules()
            total_count = sum(r.get("_count", 0) for r in self.rules)
            total_size = sum(r.get("_size", 0) for r in self.rules)
            self.card_count.set_value(f"{total_count:,}", config.C_TEXT)
            self.card_space.set_value(fmt_size(total_size), config.C_SUCCESS)
            ncat = len({r.get("cat") for r in self.rules if r.get("cat")})
            self.card_count.set_sub(f"{ncat} 类清理项")
            self.card_space.set_sub(
                f"已选 {sum(1 for it in self.row_widgets if it['variable'].get() == 'on')} 项")
            self._sync_hero()
            self._set_status("主题已切换；可继续选择或清理扫描结果。")
            self._set_progress(1)
        else:
            self._sync_hero()

    # ---------- 主区页头 ----------
    def _build_page_header(self, parent):
        """主区页头：当前分类标题 + 副标题（左），窗口工具（右）。

        v4.5（FlClash）：24pt 粗体页面标题直接落在页面底上，右侧三个
        primaryContainer 圆形图标按钮（主题 / 设置 / 退出）。
        """
        hdr = ctk.CTkFrame(parent, fg_color="transparent",
                           height=T.H.HEADER)
        hdr.pack(fill="x", pady=(4, 0))
        hdr.pack_propagate(False)

        left = ctk.CTkFrame(hdr, fg_color="transparent")
        left.pack(side="left", fill="y")
        self.page_title = ctk.CTkLabel(
            left, text="全部项目", font=fnt(T.FS.H1, "bold"),
            text_color=config.C_TEXT, anchor="w")
        self.page_title.pack(anchor="w", pady=(8, 0))
        self.page_sub = ctk.CTkLabel(
            left, text="", font=fnt(T.FS.CAPTION),
            text_color=config.C_TEXT_3, anchor="w")
        self.page_sub.pack(anchor="w", pady=(1, 0))

        right = ctk.CTkFrame(hdr, fg_color="transparent")
        right.pack(side="right", fill="y", pady=(11, 0))
        theme_icon = {"light": "sun", "dark": "moon", "auto": "sun_moon"}.get(
            self.theme_pref, "moon")
        for icon, cmd, tip in (
            (theme_icon, self._toggle_theme, "切换主题（浅色 / 深色 / 跟随系统）"),
            ("settings", self._open_settings, "打开设置"),
            ("power", self._on_close, "退出程序"),
        ):
            b = glass_btn(right, "", cmd, kind="icon", variant="tonal",
                          accent=config.C_PRIMARY, width=36, height=36,
                          parent_bg=config.C_BG, icon=icon, icon_size=20)
            b.pack(side="left", padx=(T.SP.SM, 0))
            Tooltip(b, tip)
        self.btn_theme = right.winfo_children()[0]
        self.btn_settings = right.winfo_children()[1]
        self.btn_exit = right.winfo_children()[2]
        self._sync_page_header()

    def _sync_page_header(self):
        """页头标题/副标题跟随分类、搜索与扫描结果实时更新。"""
        try:
            if not getattr(self, "page_title", None):
                return
            if self._current_cat is None:
                title = "全部项目"
            else:
                title = CAT_META.get(self._current_cat,
                                     ("", self._current_cat, ""))[1]
            if self._search_text:
                title = f"搜索结果 · {title}"
            self.page_title.configure(text=title)
            rules = self._visible_rules if self.has_scanned else self.rules
            ncat = len({r.get("cat") for r in rules if r.get("cat")})
            if self.has_scanned:
                count = sum(r.get("_count", 0) for r in rules)
                size = sum(r.get("_size", 0) for r in rules)
                sub = f"{ncat} 类 · {count:,} 个文件 · {fmt_size(size)}"
            else:
                sub = f"{ncat} 类清理项 · 点击「开始扫描」分析 C 盘垃圾"
            if self._search_text:
                sub = f"{len(rules)} 项匹配 · {sub}"
            self.page_sub.configure(text=sub)
        except Exception:
            pass

    # ---------- 侧边栏 ----------
    def _build_sidebar(self, parent):
        """左侧导航：品牌 + 搜索 + 分类 + 安全提示。

        v4.5（FlClash）：侧栏 chrome 面板（比主区略亮），导航项 40px 高，
        选中为 8% onSurface 底 + 3px 主色竖条；搜索框胶囊聚焦描边。
        """
        self._side_items = {}
        wrap = ctk.CTkFrame(parent, fg_color=config.C_SIDEBAR, width=224,
                            corner_radius=0)
        wrap.pack(side="left", fill="y")
        wrap.pack_propagate(False)

        # ---- 品牌行 ----
        brand = ctk.CTkFrame(wrap, fg_color="transparent")
        brand.pack(fill="x", padx=T.SP.LG, pady=(T.SP.LG, T.SP.MD))
        logo = ctk.CTkLabel(brand, text="", width=36, height=36,
                            fg_color=config.C_SIDEBAR)
        photo = self._load_photo("brand_40.png", 36)
        if photo is not None:
            logo.configure(image=photo)
        else:
            icon = ui_icon("empty", 24)
            if icon is not None:
                logo.configure(image=icon)
        logo.pack(side="left", padx=(0, T.SP.MD))
        col = ctk.CTkFrame(brand, fg_color="transparent")
        col.pack(side="left", fill="y")
        ctk.CTkLabel(col, text="C 盘清理", font=fnt(T.FS.H2, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(anchor="w")
        ctk.CTkLabel(col, text=f"{VERSION} · 安全清理", font=fnt(T.FS.MICRO),
                     text_color=config.C_TEXT_3, anchor="w").pack(anchor="w")

        # ---- 搜索（胶囊，聚焦时描边提亮）----
        sbox = ctk.CTkFrame(wrap, fg_color=config.C_INPUT,
                            corner_radius=T.H.INPUT // 2,
                            height=T.H.INPUT, border_width=1,
                            border_color=config.C_INPUT)
        sbox.pack(fill="x", padx=T.SP.MD, pady=(0, T.SP.MD))
        sbox.pack_propagate(False)
        s_icon = ui_icon("search", 20)
        if s_icon is not None:
            ctk.CTkLabel(sbox, text="", image=s_icon, width=20).pack(
                side="left", padx=(T.SP.MD, 2))
        else:
            ctk.CTkLabel(sbox, text="⌕", font=fnt(T.FS.H3),
                         text_color=config.C_TEXT_4, width=16).pack(
                side="left", padx=(T.SP.MD, 2))
        self.search_var = ctk.StringVar(value=getattr(self, "_search_raw", ""))
        self.search_var.trace_add("write", lambda *_: self._on_search_change())
        # 注意：不给 CTkEntry 传 textvariable —— customtkinter 的占位符逻辑
        # 只认「textvariable 为 None 或空字符串」，传 StringVar 会导致
        # placeholder 永不激活（搜索框看起来是空的）。这里手动做双向同步。
        self.search_entry = ctk.CTkEntry(
            sbox,
            placeholder_text="搜索清理项", font=fnt(T.FS.BODY_S),
            height=T.H.INPUT - 6, fg_color="transparent", border_width=0,
            text_color=config.C_TEXT, corner_radius=0)
        _raw0 = getattr(self, "_search_raw", "")
        if _raw0:
            # 先撤掉 CTk 的占位符（占位符是真实插入的文本，不清掉会变成
            # “关键词 + 搜索清理项”），再回填上次的搜索词。
            try:
                self.search_entry._deactivate_placeholder()
            except Exception:
                pass
            self.search_entry.insert(0, _raw0)
        self.search_entry.bind(
            "<KeyRelease>",
            lambda _e: self.search_var.set(self.search_entry.get()), add="+")
        self.search_entry.pack(side="left", fill="both", expand=True,
                               padx=(2, T.SP.MD))

        def _focus_in(_e=None):
            try:
                sbox.configure(border_color=config.C_PRIMARY)
            except Exception:
                pass

        def _focus_out(_e=None):
            try:
                sbox.configure(border_color=config.C_INPUT)
            except Exception:
                pass

        for w in (self.search_entry,):
            w.bind("<FocusIn>", _focus_in, add="+")
            w.bind("<FocusOut>", _focus_out, add="+")

        # ---- 底部安全卡（先 pack，保证不被导航区挤掉）----
        foot = ctk.CTkFrame(wrap, fg_color="transparent")
        foot.pack(side="bottom", fill="x", padx=T.SP.MD, pady=(T.SP.SM, T.SP.MD))
        safe = make_card(foot, fg=config.C_CARD, radius=T.R.LG,
                         border=None, hl=False, shadow=False)
        safe.pack(fill="x")
        srow = ctk.CTkFrame(safe, fg_color="transparent")
        srow.pack(fill="x", padx=T.SP.MD, pady=T.SP.MD)
        shield = ui_icon("safe", 20)
        if shield is not None:
            ctk.CTkLabel(srow, text="", image=shield).pack(
                side="left", padx=(0, T.SP.SM))
        scol = ctk.CTkFrame(srow, fg_color="transparent")
        scol.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(scol, text="安全清理", font=fnt(T.FS.BODY_S, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(anchor="w")
        ctk.CTkLabel(scol, text="只清缓存 · 不碰个人文件",
                     font=fnt(T.FS.MICRO), text_color=config.C_TEXT_3,
                     anchor="w").pack(anchor="w")
        ctk.CTkLabel(foot, text=f"{VERSION} · by {AUTHOR}",
                     font=fnt(T.FS.MICRO), text_color=config.C_TEXT_4,
                     anchor="w").pack(fill="x", padx=T.SP.XS, pady=(T.SP.XS, 0))

        # ---- 导航滚动区 ----
        nav_scroll = ctk.CTkScrollableFrame(
            wrap, fg_color="transparent", corner_radius=0,
            scrollbar_button_color=config.C_SIDEBAR,
            scrollbar_button_hover_color=config.C_RIM)
        nav_scroll.pack(fill="both", expand=True, padx=(T.SP.SM, 2))

        ctk.CTkLabel(nav_scroll, text="总览", font=fnt(T.FS.MICRO, "bold"),
                     text_color=config.C_TEXT_3, anchor="w").pack(
            fill="x", padx=T.SP.SM, pady=(T.SP.XS, 2))
        self._all_item = NavItem(
            nav_scroll, "nav_all", "全部项目",
            lambda: self._select_cat(None), active=(self._current_cat is None),
            accent=config.C_PRIMARY)
        self._side_items[None] = self._all_item

        seen = []
        for r in self.rules:
            c = r.get("cat")
            if c and c not in seen:
                seen.append(c)
        if seen:
            ctk.CTkLabel(nav_scroll, text="分类", font=fnt(T.FS.MICRO, "bold"),
                         text_color=config.C_TEXT_3, anchor="w").pack(
                fill="x", padx=T.SP.SM, pady=(T.SP.MD, 2))
        for cat in seen:
            icon, name, _static_color = CAT_META.get(
                cat, ("nav_app", cat, config.C_PRIMARY))
            self._side_items[cat] = NavItem(
                nav_scroll, icon, name, lambda c=cat: self._select_cat(c),
                active=(cat == self._current_cat),
                accent=_cat_accent(cat))

    def _load_photo(self, name, size=None):
        """从 icons/ui 加载静态 PNG（品牌图/柔光图），按 DPI 物理像素缩放。"""
        try:
            p = os.path.join(resource_dir(), "ui", name)
            if not os.path.isfile(p):
                return None
            if size:
                with open(p, "rb") as f:
                    photo = image_from_png(f.read(), size)
            else:
                photo = tk.PhotoImage(file=p)
            if name.startswith("aurora"):
                self._aurora_photo = photo
            else:
                self._brand_photo = photo
            return photo
        except Exception:
            return None

    def _on_search_change(self, *_):
        """搜索防抖：连续输入时只在停顿 200ms 后重建一次卡片。"""
        try:
            if getattr(self, "_search_job", None) is not None:
                self.after_cancel(self._search_job)
        except Exception:
            pass
        try:
            self._search_job = self.after(200, self._do_search_change)
        except Exception:
            self._do_search_change()

    def _do_search_change(self):
        self._search_job = None
        try:
            if self._closing or not self.winfo_exists():
                return
            # v4.3.0：扫描/清理中不重建列表（搜索框此时已禁用，此为兜底）
            if self.scanning or self.cleaning:
                return
            self._search_raw = self.search_var.get()
            self._search_text = self._search_raw.strip().lower()
            self._apply_visible_rules()
            self._refresh_sel_buttons()
            self._sync_page_header()
        except Exception:
            pass

    def _select_cat(self, cat):
        """切换分类过滤。

        扫描/清理中拒绝：期间重建列表会丢掉已建卡片、且后续结果仍按旧
        过滤集合添加，最终列表不完整。此处给出提示而非静默无响应。
        """
        if self.scanning or self.cleaning:
            self._toast("扫描 / 清理进行中，暂不能切换分类",
                        config.C_WARN, icon="cancel", duration=1800)
            return
        if cat == self._current_cat:
            return
        self._current_cat = cat
        for key, item in self._side_items.items():
            item.set_active(key == cat)
        self._apply_visible_rules()
        self._refresh_sel_buttons()
        self._sync_page_header()

    def _sync_sidebar_counts(self):
        """扫描结果汇总到侧边栏（未扫描显示 —）。"""
        try:
            has = self.has_scanned
            # 全部项目：显示总数/总体积
            if has:
                total = sum(r.get("_count", 0) for r in self.rules)
                size = sum(r.get("_size", 0) for r in self.rules)
                self._all_item.set_count(f"{fmt_size(size)}" if total else "0")
            else:
                self._all_item.set_count("—")
            for cat, item in self._side_items.items():
                if cat is None:
                    continue
                rs = [r for r in self.rules if r.get("cat") == cat]
                if has:
                    n = sum(r.get("_count", 0) for r in rs)
                    s = sum(r.get("_size", 0) for r in rs)
                    item.set_count(fmt_size(s) if n else "0")
                else:
                    item.set_count("—")
        except Exception:
            pass
        self._sync_page_header()

    # ---------- 仪表盘顶部：状态 Hero + 两张指标卡 ----------
    def _build_hero_row(self, parent):
        """FlClash Dashboard 顶行：状态大卡（2 份宽）+ 已发现文件 + 预计可释放。"""
        row = ctk.CTkFrame(parent, fg_color="transparent", height=T.H.HERO)
        row.pack(fill="x", pady=(0, T.SP.MD))
        row.pack_propagate(False)
        row.grid_columnconfigure(0, weight=2, uniform="hero")
        row.grid_columnconfigure(1, weight=1, uniform="hero")
        row.grid_columnconfigure(2, weight=1, uniform="hero")
        row.grid_rowconfigure(0, weight=1)

        self.hero = HeroStatusCard(row, command=self._hero_action,
                                   accent=config.C_PRIMARY)
        self.hero.grid(row=0, column=0, sticky="nsew", padx=(0, T.SP.MD))

        self.card_count = Metric(row, "已发现文件", icon="file",
                                 accent=config.C_PRIMARY)
        self.card_count.grid(row=0, column=1, sticky="nsew",
                             padx=(0, T.SP.MD))
        self.card_count.set_sub("等待扫描")

        self.card_space = Metric(row, "预计可释放", icon="drive",
                                 accent=config.C_SUCCESS)
        self.card_space.grid(row=0, column=2, sticky="nsew")
        self.card_space.set_sub("等待扫描")

        # 兼容旧引用（清理/扫描状态更新这两个标签）
        self.summary_label = self.card_count.value
        self.metric_label = self.card_space.value

    def _hero_action(self):
        """大圆形主按钮：按当前状态切换 扫描 / 清理 / 取消。"""
        if self.scanning or self.cleaning:
            self._request_cancel()
        elif self.has_scanned:
            self.start_clean()
        else:
            self.start_scan()

    def _sync_hero(self):
        """同步顶部状态卡（徽章 / 标题 / 圆按钮 / C 盘容量）与状态。"""
        try:
            hero = getattr(self, "hero", None)
            if hero is None or not hero.winfo_exists():
                return
            try:
                import shutil as _shutil
                _total, _used, _free = _shutil.disk_usage("C:\\")
                ratio = (_used / _total) if _total else 0.0
                info_a = ("C 盘已用", f"{ratio * 100:.0f}%")
                info_b = ("可用空间", fmt_size(_free))
            except Exception:
                info_a = ("C 盘已用", "—")
                info_b = ("可用空间", "—")
            if self.cleaning:
                hero.update_content(
                    title="正在清理…",
                    subtitle="仅删除已勾选的缓存 / 日志 / 临时文件",
                    badge="清理中", tone="warn",
                    info_a=info_a, info_b=info_b,
                    action_icon="cancel", action_state="normal", busy=True)
            elif self.scanning:
                hero.update_content(
                    title="正在分析 C 盘…",
                    subtitle="系统缓存 · 临时文件 · 日志 · 更新安装包",
                    badge="扫描中", tone="primary",
                    info_a=info_a, info_b=info_b,
                    action_icon="cancel", action_state="normal", busy=True)
            elif self.has_scanned:
                rules = (self._visible_rules if self._visible_rules
                         else self.rules)
                total_count = sum(r.get("_count", 0) for r in rules)
                total_size = sum(r.get("_size", 0) for r in rules)
                if total_count > 0:
                    hero.update_content(
                        title=f"发现 {fmt_size(total_size)} 可释放",
                        subtitle=f"{len(rules)} 类项目 · {total_count:,} 个文件待清理",
                        badge="扫描完成", tone="ok",
                        info_a=info_a, info_b=info_b,
                        action_icon="clean", action_state="normal",
                        busy=False)
                else:
                    hero.update_content(
                        title="C 盘很干净",
                        subtitle="未发现可清理的缓存与临时文件",
                        badge="无需清理", tone="ok",
                        info_a=info_a, info_b=info_b,
                        action_icon="check", action_state="normal",
                        busy=False)
            else:
                hero.update_content(
                    title="安全清理 C 盘垃圾",
                    subtitle="系统缓存 · 临时文件 · 日志 · 更新安装包",
                    badge="就绪", tone="idle",
                    info_a=info_a, info_b=info_b,
                    action_icon="scan", action_state="normal", busy=False)
        except Exception:
            pass

    # ---------- 控制行（FlClash OutboundModeBar 风格：操作卡 + 两个开关磁贴） ----------
    def _build_toolbar(self, parent):
        """控制行：宽操作卡（连接按钮组）+ 两个开关磁贴，对齐 FlClash 控制行。"""
        row = ctk.CTkFrame(parent, fg_color="transparent", height=T.H.CONTROL)
        row.pack(fill="x", pady=(0, T.SP.MD))
        row.pack_propagate(False)
        row.grid_columnconfigure(0, weight=2, uniform="ctrl")
        row.grid_columnconfigure(1, weight=1, uniform="ctrl")
        row.grid_columnconfigure(2, weight=1, uniform="ctrl")
        row.grid_rowconfigure(0, weight=1)

        ops = make_card(row, fg=config.C_CARD, radius=T.R.XXL,
                        border=config.C_CARD)
        ops.grid(row=0, column=0, sticky="nsew", padx=(0, T.SP.MD))
        inner = ctk.CTkFrame(ops, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=14, pady=10)

        lead = ctk.CTkFrame(inner, fg_color="transparent")
        lead.pack(side="left", padx=(0, 12))
        tile = ctk.CTkLabel(lead, text="", width=30, height=30,
                            corner_radius=T.R.MD,
                            fg_color=_mix_color(config.C_CARD,
                                                config.C_PRIMARY, 0.16))
        tile.pack(side="left", padx=(0, 9))
        img = ui_icon("nav_all", 16, tint="accent")
        if img is not None:
            tile.configure(image=img)
        ctk.CTkLabel(lead, text="操作", font=fnt(T.FS.BODY_S, "bold"),
                     text_color=config.C_TEXT_2, anchor="w").pack(side="left")

        # v4.6.8：去掉按钮组背后的灰色轨道（用户反馈像一块奇怪阴影），
        # 按钮直接落在白色操作卡上；ghost 按钮以卡片底色为基色。
        track = ctk.CTkFrame(inner, fg_color="transparent")
        track.pack(side="left", fill="y")
        core = ctk.CTkFrame(track, fg_color="transparent")
        core.pack(fill="both", expand=True, padx=0, pady=0)

        self.toolbar_inner = inner
        self.toolbar_core = core
        self.toolbar_edit = core
        self.toolbar_stats = ctk.CTkFrame(inner, fg_color="transparent")
        self.toolbar_hint = ctk.CTkFrame(inner, fg_color="transparent")
        self._toolbar_stats_mode = None
        self._toolbar_w = None

        self.btn_scan = glass_btn(core, "扫描", self.start_scan,
                                  accent=config.C_PRIMARY, kind="md",
                                  variant="solid", parent_bg=config.C_CARD,
                                  width=72, height=36, corner_radius=12, icon="scan",
                                  icon_size=18)
        self.btn_scan.pack(side="left", padx=(0, 2))
        Tooltip(self.btn_scan, "开始扫描 C 盘垃圾")

        self.btn_clean = glass_btn(core, "清理", self.start_clean,
                                   accent=config.C_PRIMARY, kind="md",
                                   variant="ghost", parent_bg=config.C_CARD,
                                   width=62, height=36, corner_radius=12, icon="clean",
                                   icon_size=18)
        self.btn_clean.pack(side="left", padx=(0, 2))
        Tooltip(self.btn_clean, "清理已勾选项目")

        self.btn_cancel = glass_btn(core, "取消", self._request_cancel,
                                    accent=config.C_DANGER, kind="md",
                                    variant="ghost", parent_bg=config.C_CARD,
                                    width=58, height=36, corner_radius=12, icon="cancel",
                                    icon_size=18, state="disabled")
        self.btn_cancel.pack(side="left", padx=(0, 2))

        self.btn_all = glass_btn(core, "全选", lambda: self._set_all(True),
                                 accent=config.C_PRIMARY, kind="md",
                                 variant="ghost", parent_bg=config.C_CARD,
                                 width=64, height=36, corner_radius=12, icon="sel_all_off",
                                 icon_size=18)
        self.btn_all.pack(side="left", padx=(0, 2))

        self.btn_none = glass_btn(core, "全不选", lambda: self._set_all(False),
                                  accent=config.C_TEXT_4, kind="md",
                                  variant="ghost", parent_bg=config.C_CARD,
                                  width=78, height=36, corner_radius=12, icon="sel_none_off",
                                  icon_size=18)
        self.btn_none.pack(side="left")

        # 两个 FlClash 风格开关磁贴（对应 System proxy / TUN 位）
        self._recycle_tile, self.toggle_recycle, self._recycle_sub = \
            self._make_toggle_tile(
                row, icon="trash", title="到回收站",
                subtitle="可从回收站恢复" if self.cfg.get("recycle_mode")
                else "直接永久删除",
                value=bool(self.cfg.get("recycle_mode", False)),
                command=self._quick_toggle_recycle)
        self._recycle_tile.grid(row=0, column=1, sticky="nsew",
                                padx=(0, T.SP.MD))

        self._glass_tile, self.toggle_glass, self._glass_sub = \
            self._make_toggle_tile(
                row, icon="half_circle", title="窗口毛玻璃",
                subtitle="已开启" if self.cfg.get("glass_mode", True)
                else "已关闭",
                value=bool(self.cfg.get("glass_mode", True)),
                command=self._quick_toggle_glass)
        self._glass_tile.grid(row=0, column=2, sticky="nsew")

    def _make_toggle_tile(self, parent, *, icon, title, subtitle, value,
                          command):
        """FlClash 开关磁贴：图标 + 标题/副标题 + Toggle。"""
        card = make_card(parent, fg=config.C_CARD, radius=T.R.XXL,
                         border=config.C_CARD)
        inner = ctk.CTkFrame(card, fg_color="transparent")
        inner.pack(fill="both", expand=True, padx=16, pady=10)
        tile = ctk.CTkLabel(
            inner, text="", width=32, height=32, corner_radius=T.R.MD,
            fg_color=_mix_color(config.C_CARD, config.C_PRIMARY, 0.16))
        tile.pack(side="left", padx=(0, 10))
        img = ui_icon(icon, 17, tint="accent")
        if img is not None:
            tile.configure(image=img)
        col = ctk.CTkFrame(inner, fg_color="transparent")
        col.pack(side="left", fill="both", expand=True)
        ctk.CTkLabel(col, text=title, font=fnt(T.FS.BODY_S, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(anchor="w")
        sub_lbl = ctk.CTkLabel(col, text=subtitle, font=fnt(T.FS.MICRO),
                               text_color=config.C_TEXT_3, anchor="w")
        sub_lbl.pack(anchor="w")
        sw = Toggle(inner, value=value, bg=config.C_CARD, command=command)
        sw.pack(side="right", padx=(8, 0))
        return card, sw, sub_lbl

    def _quick_toggle_recycle(self, val):
        if self.scanning or self.cleaning:
            try:
                self.toggle_recycle.set(not bool(val))
            except Exception:
                pass
            return
        self.cfg["recycle_mode"] = bool(val)
        save_config(self.cfg)
        try:
            self._recycle_sub.configure(
                text="可从回收站恢复" if val else "直接永久删除")
        except Exception:
            pass
        self._set_status("删除方式：到回收站" if val else "删除方式：直接永久删除",
                         config.C_PRIMARY)

    def _quick_toggle_glass(self, val):
        if self.scanning or self.cleaning:
            try:
                self.toggle_glass.set(not bool(val))
            except Exception:
                pass
            return
        self.cfg["glass_mode"] = bool(val)
        self.glass_mode = bool(val)
        save_config(self.cfg)
        try:
            self.after(10, self._rebuild_ui)
        except Exception:
            pass

    def _on_toolbar_configure(self, event):
        """兼容保留（控制行已改为 grid 响应式，不再需要手动隐藏提示）。"""
        return

    # ---------- 列表区 ----------
    def _build_list_area(self, parent):
        """卡片网格滚动区 + 欢迎页叠层。

        v4.5（FlClash）：滚动区直接落在页面底上，去掉了操作行下的硬分隔线；
        清理项卡片与操作卡同为大圆角（32）CARD 面板，用 16px 间距分列。
        """
        # 外层容器：承载「滚动区」与「欢迎页叠层」两个兄弟组件
        self.list_area = ctk.CTkFrame(parent, fg_color="transparent")
        self.list_area.pack(fill="both", expand=True, pady=(0, 0))

        self.scroll = ctk.CTkScrollableFrame(
            self.list_area, fg_color="transparent", corner_radius=0,
            scrollbar_button_color=config.C_BG,
            scrollbar_button_hover_color=config.C_RIM)
        self.scroll.pack(fill="both", expand=True)
        self._install_light_scrollbar()

        self.list_container = ctk.CTkFrame(self.scroll, fg_color="transparent")
        self.list_container.pack(fill="both", expand=True)
        self.list_container.bind("<Configure>", self._on_list_configure)
        self._configure_columns(self._cols)
        self._install_smooth_wheel()

        # 欢迎页叠层（初始隐藏，未扫描时显示）
        self.welcome_layer = ctk.CTkFrame(
            self.list_area, fg_color=config.C_BG, corner_radius=0)
        self._welcome_inner = None

        if not self.has_scanned:
            self._show_empty_hint()

    def _list_visible_width(self):
        """列表可视宽度（无需 update_idletasks 强制刷几何）。"""
        try:
            la = self.list_area.winfo_width()
            if la > 80:
                sbw = getattr(self, "_sb_w", None)
                if sbw is None:
                    try:
                        sc = float(ctk.ScalingTracker.get_window_scaling(self))
                    except Exception:
                        sc = 1.0
                    sbw = int(round(16 * sc)) + 1
                return max(60, la - int(sbw))
        except Exception:
            pass
        try:
            return int(self.scroll._parent_canvas.winfo_width())
        except Exception:
            return 0

    def _scaling_factor(self):
        """当前窗口的 DPI 缩放系数（物理像素 / CTk 逻辑单位）。"""
        try:
            return max(0.7, min(2.5, ctk.ScalingTracker.get_window_scaling(self)))
        except Exception:
            return 1.0

    def _install_smooth_wheel(self):
        """v3.0.5：接管鼠标滚轮，做「高频小步 + 合并重绘」的平滑滚动。

        背景：CTkScrollableFrame 对每个滚轮事件都调用
        ``canvas.yview("scroll", -delta/6, "units")``，一次滚动一格。
        滚动区内有 ~677 个控件，Tk 每移动一次都要重算几何 —— 实测
        6.05ms/次（静止时仅 0.32ms）。高刷屏上高频滚动会迅速堆满主线程，
        表现为「页面卡顿不丝滑」。

        本实现改为：
          - 累积滚轮 delta → 换算成目标位置（粗调，削减事件数量）
          - 用 ``yview_moveto`` 直接定位（避免 units 换算的额外开销）
          - 同一帧内的多次滚轮事件合并为一次重绘（after_idle 去抖）
        """
        self._wheel_accum = 0.0
        self._wheel_job = None
        # 归属判定：bind_all 是应用级全局捕获，必须确认事件落在右侧列表子树内
        # 才处理；否则放行（返回 None 不 break），交给侧栏/对话框各自的滚动框。
        # 否则在左侧滚轮会"左右一起动"，在详情对话框里滚还会带动背后的主列表。
        def _inside_list(widget):
            try:
                roots = (self.scroll, self.list_container, self.list_area)
                w = widget
                while w is not None:
                    if w in roots:
                        return True
                    w = getattr(w, "master", None)
                return False
            except Exception:
                return False

        def on_wheel(event):
            try:
                if not _inside_list(getattr(event, "widget", None)):
                    return None
                if not self.has_scanned and not self.row_widgets:
                    return
                delta = event.delta
                if delta == 0:
                    return
                cv = self.scroll._parent_canvas
                first, last = cv.yview()
                view_frac = last - first
                if view_frac >= 1.0:
                    return                      # 内容不足一屏，无需滚动
                # delta 单位是 120 的倍数（Windows）；转为视口比例步进。
                # 0.28 让一格滚轮约滚动 1/3 屏，手感接近系统原生。
                step = (-delta / 120.0) * view_frac * 0.28
                self._wheel_accum += step
                if self._wheel_job is None:
                    self._wheel_job = self.after_idle(self._flush_wheel)
                return "break"
            except Exception:
                return None

        for w in (self.scroll, self.list_container,
                  self.scroll._parent_canvas):
            try:
                w.bind("<MouseWheel>", on_wheel, add="+")
            except Exception:
                pass
        # 卡片等子控件吃掉事件到不了滚动框自身，加全局捕获兜底；
        # 用 add="+" 追加并在回调里 break，避免覆盖 CTk 内部处理。
        # 归属由 on_wheel 开头的 _inside_list 判定，非列表区事件直接放行。
        #
        # 只在首次构建时注册：主题切换会重建 _build_shell，若每次都 bind_all，
        # 全局绑定会随切换次数累积（闭包互相叠加、事件脚本越来越长）。
        # 首次注册的闭包通过 self.scroll / self.list_container 动态取当前控件，
        # 重建后依然指向新列表，无需重新绑定。
        if not getattr(self, "_wheel_all_bound", False):
            try:
                self.bind_all("<MouseWheel>", on_wheel, add="+")
                self._wheel_all_bound = True
            except Exception:
                pass

    def _flush_wheel(self):
        """把累积的滚轮位移一次性应用（合并同帧内的多次滚轮事件）。

        v3.0.5：直接移动 canvas 后**手动同步滚动条**，绕开
        CTkScrollableFrame 内部 ``scrollbar.set()`` 的完整重绘路径。
        CTkScrollbar.set() → _draw() 每次都要重算缩放后的圆角路径并调
        draw_rounded_scrollbar（实测 5.4ms/次），是滚动卡顿的第二大来源。
        这里直接用 canvas 坐标更新滑块，成本 <0.1ms，视觉结果一致。
        """
        self._wheel_job = None
        try:
            accum = self._wheel_accum
            self._wheel_accum = 0.0
            if accum == 0.0:
                return
            cv = self.scroll._parent_canvas
            first, last = cv.yview()
            view_frac = last - first
            if view_frac >= 1.0:
                return
            target = first + accum
            target = max(0.0, min(1.0 - view_frac, target))
            cv.yview_moveto(target)
            self._fast_scrollbar_sync(target, view_frac)
        except Exception:
            pass

    def _fast_scrollbar_sync(self, start, view_frac):
        """轻量同步滚动条滑块（自绘细滚动条，<0.2ms）。"""
        try:
            if getattr(self, "_sb_canvas", None) is not None:
                self._sb_draw(start, view_frac)
        except Exception:
            pass

    # ---------- 自绘细滚动条（替代 CTkScrollbar 的重量级 _draw + 嵌套 update） ----------
    def _install_light_scrollbar(self):
        try:
            scroll = self.scroll
            sb = getattr(scroll, "_scrollbar", None)
            if sb is None:
                return
            master = sb.master
            try:
                info = sb.grid_info()
            except Exception:
                info = {}
            try:
                sb.grid_forget()
                sb.destroy()
            except Exception:
                pass
            s = self._scaling_factor()
            w = max(5, int(round(7 * s)))
            self._sb_w = w
            cv = tk.Canvas(master, width=w, bg=config.C_BG,
                           highlightthickness=0, bd=0, cursor="arrow")
            self._sb_canvas = cv
            try:
                grid_kw = dict(row=int(info.get("row", 1)),
                               column=int(info.get("column", 1)),
                               sticky="ns")
                if info.get("padx") is not None:
                    grid_kw["padx"] = info.get("padx")
                if info.get("pady") is not None:
                    grid_kw["pady"] = info.get("pady")
                cv.grid(**grid_kw)
            except Exception:
                cv.pack(side="right", fill="y")
            self._sb_first = 0.0
            self._sb_last = 1.0
            self._sb_drag = None
            self._sb_scale = s

            def _on_scroll(first, last):
                try:
                    self._sb_first = float(first)
                    self._sb_last = float(last)
                except Exception:
                    return
                self._sb_draw()

            try:
                scroll._parent_canvas.configure(yscrollcommand=_on_scroll)
            except Exception:
                pass
            scroll._scrollbar = None   # 避免 customtkinter 再调用重绘/update_idletasks
            cv.bind("<Configure>", lambda _e: self._sb_draw(), add="+")
            cv.bind("<Button-1>", self._sb_press, add="+")
            cv.bind("<B1-Motion>", self._sb_move, add="+")
            cv.bind("<ButtonRelease-1>",
                    lambda _e: setattr(self, "_sb_drag", None), add="+")
        except Exception:
            self._sb_canvas = None

    def _sb_draw(self, start=None, view_frac=None):
        try:
            cv = getattr(self, "_sb_canvas", None)
            if cv is None or not cv.winfo_exists():
                return
            if start is None:
                start = self._sb_first
                frac = self._sb_last - self._sb_first
            else:
                frac = view_frac or 0.1
            cv.delete("all")
            w, h = cv.winfo_width(), cv.winfo_height()
            if w <= 2 or h <= 12:
                return
            if frac >= 0.999:
                return
            s = getattr(self, "_sb_scale", 1.0)
            pad = 2.0 * s
            y0 = start * h + pad
            y1 = (start + frac) * h - pad
            if y1 - y0 < 20 * s:
                y1 = min(h - pad, y0 + 20 * s)
            x0, x1 = pad, max(pad + 2, w - pad)
            r = (x1 - x0) / 2.0
            cv.create_polygon(rounded_poly(x0, y0, x1, y1, r), smooth=True,
                              fill=config.C_RIM, outline="")
        except Exception:
            pass

    def _sb_press(self, e):
        try:
            cv = self._sb_canvas
            h = max(1, cv.winfo_height())
            frac = max(0.0, min(1.0, e.y / float(h)))
            first, last = self._sb_first, self._sb_last
            if first <= frac <= last:
                self._sb_drag = frac - (first + last) / 2.0
            else:
                self._sb_drag = 0.0
                self._sb_move(e)
        except Exception:
            pass

    def _sb_move(self, e):
        try:
            cv = self._sb_canvas
            h = max(1, cv.winfo_height())
            frac = max(0.0, min(1.0, e.y / float(h)))
            frac -= (self._sb_drag or 0.0)
            half = (self._sb_last - self._sb_first) / 2.0
            target = max(0.0, min(1.0 - 2 * half, frac - half))
            self.scroll._parent_canvas.yview_moveto(target)
        except Exception:
            pass

    def _on_list_configure(self, event):
        """容器尺寸变化时，根据宽度重新计算列数并重排卡片。

        注意不能按 has_scanned 早退：欢迎页/扫描期间也要跟随宽度更新
        _cols，否则首扫建卡用旧列数、扫描中拉宽窗口不重排（布局乱）。
        row_widgets 为空时重排是空操作，开销可忽略。
        """
        self._sync_cols(event.width)
        self._update_desc_wraplength()

    def _sync_cols(self, width):
        """按容器宽度（物理像素）重算列数；列数变化时重排已建卡片。

        两道前置判断，都是为了让「窗口宽度 → 列数」只按真实可视宽度决定：
          - 窗口尚未映射（启动阶段）：容器宽度是布局中间态（实测 250/528），
            按它算会把列数锁死成 1~2，映射后首次扫描就用错列数。
          - 宽度退化（< 单列卡片所需）：欢迎页把滚动区移出布局时会出现，
            出现即为未完成布局，不是真实尺寸。
        """
        try:
            if not self.winfo_ismapped():
                return
        except Exception:
            pass
        factor = self._scaling_factor()
        if width < 300 * factor:
            return
        new_cols = max(1, min(4, int(width // (300 * factor))))
        self._col_width = max(160, (width / new_cols) / factor)
        if new_cols != self._cols:
            self._cols = new_cols
            self._configure_columns(new_cols)
            if self.row_widgets:
                self._relayout_cards()

    def _desc_wraplength(self):
        """描述文本换行宽度（逻辑单位）。

        量化到 24px 步进：拖拽改宽时避免逐像素重排导致的文本抖动。
        向下取整但不下穿 180（描述文本的最小可读宽度）。
        """
        base = max(180, int(self._col_width) - 56)
        return max(180, base - (base % 24))

    @staticmethod
    def _ellipsize(text, wrap):
        """按换行宽度粗略截断为单行（v4.4：卡片更矮，描述只留一行）。

        中文字宽约 11px、西文约 6.5px（11pt），取 10.5px 的平均值估算；
        这不是精确排版，只是保证卡片高度稳定、不出现第二行被裁切。
        """
        try:
            limit = max(16, int(wrap / 10.5))
            text = str(text or "")
            if len(text) <= limit:
                return text
            return text[:max(1, limit - 1)].rstrip() + "…"
        except Exception:
            return text

    @staticmethod
    def _ellipsize_px(text, px, cjk=13.0, latin=7.5):
        """按逻辑像素预算截断标题（FlClash 卡片标题单行省略）。

        Tk Label 不会自动省略长标题，超出可用宽度会被直接裁掉半个字；
        这里按中文/西文字宽估算，预留 1 个省略号宽度，超长时回退为 `…`。
        """
        try:
            text = str(text or "")
            budget = float(px)
            if budget <= 0:
                return text
            width = 0.0
            out = []
            for ch in text:
                if ch == " ":
                    cw = 4.0
                elif ord(ch) > 127:
                    cw = cjk
                else:
                    cw = latin
                if width + cw > budget - cjk:
                    return "".join(out).rstrip() + "…"
                out.append(ch)
                width += cw
            return text
        except Exception:
            return text

    def _update_desc_wraplength(self):
        """按当前列宽更新所有卡片描述/标题的换行宽度（值变化才重配）。"""
        wrap = self._desc_wraplength()
        if wrap == getattr(self, "_last_wrap", None):
            return
        self._last_wrap = wrap
        name_px = max(60, int(self._col_width) - 140)
        for item in self.row_widgets:
            desc = item.get("desc_label")
            if desc is not None:
                try:
                    desc.configure(
                        wraplength=wrap,
                        text=self._ellipsize(item.get("desc_full", ""), wrap))
                except Exception:
                    pass
            name_lbl = item.get("name_label")
            if name_lbl is not None:
                try:
                    name_lbl.configure(text=self._ellipsize_px(
                        item.get("name_full", ""), name_px))
                except Exception:
                    pass

    def _configure_columns(self, cols):
        """设置前 cols 列等宽；多余列 weight=0 且**必须清除 uniform**。

        uniform 只置空 weight 不够：残留的 uniform 组会让空列继续参与
        等宽分配，实测缩列后空列仍抢走整列宽度，可见卡片被挤窄、
        右侧留一大块空白（宽度变化后排布乱的主因）。
        """
        max_cfg = max(self._max_cols_cfg, cols)
        for c in range(max_cfg):
            if c < cols:
                self.list_container.columnconfigure(c, weight=1, uniform="col")
            else:
                self.list_container.columnconfigure(c, weight=0, uniform="")
        self._max_cols_cfg = max_cfg

    def _relayout_cards(self):
        """按当前列数重新 grid 所有已存在的卡片。"""
        cols = self._cols
        for idx, item in enumerate(self.row_widgets):
            card = item["card"]
            try:
                card.grid_forget()
            except Exception:
                pass
            card.grid(row=idx // cols, column=idx % cols,
                      sticky="ew", padx=CARD_GAP_X, pady=CARD_GAP_Y)
        self._update_desc_wraplength()

    # ---------- 空状态 ----------
    def _hide_empty_hint(self):
        """收起欢迎叠层，恢复滚动区。"""
        try:
            self.welcome_layer.pack_forget()
        except Exception:
            pass
        try:
            self.scroll.pack(fill="both", expand=True)
        except Exception:
            pass
        self._welcome_inner = None

    def _show_empty_hint(self):
        """未扫描欢迎区：FlClash 仪表盘式卡片预览网格（3 列，点击任意卡开始扫描）。"""
        try:
            self.scroll.pack_forget()
        except Exception:
            pass
        self.welcome_layer.pack(fill="both", expand=True)
        for w in self.welcome_layer.winfo_children():
            w.destroy()

        scroll = ctk.CTkScrollableFrame(
            self.welcome_layer, fg_color="transparent", corner_radius=0,
            scrollbar_button_color=config.C_BG,
            scrollbar_button_hover_color=config.C_RIM)
        scroll.pack(fill="both", expand=True)
        grid = ctk.CTkFrame(scroll, fg_color="transparent")
        grid.pack(fill="both", expand=True)
        for c in range(3):
            grid.grid_columnconfigure(c, weight=1, uniform="prev")
        self._welcome_inner = grid

        for idx, rule in enumerate(self.rules):
            rtype = rule.get("type")
            cat = rule.get("cat")
            if rtype == "deep":
                icon_name, catname = "nav_deep", "深度扫描"
            elif rtype == "update":
                icon_name, catname = "nav_update", "更新安装包"
            else:
                icon_name, catname, _ = CAT_META.get(
                    cat, ("nav_app", "清理项", ""))
            accent, _cat = rule_visual(rule)

            card = make_card(grid, fg=config.C_CARD, radius=T.R.XXL,
                             height=CARD_H, border=config.C_CARD)
            card.grid(row=idx // 3, column=idx % 3, sticky="ew",
                      padx=CARD_GAP_X, pady=CARD_GAP_Y)
            card.grid_propagate(False)
            bind_border_hover(card)

            inner = tk.Frame(card, bg=config.C_CARD, bd=0, highlightthickness=0)
            inner.pack(fill="both", expand=True, padx=16, pady=12)
            top = tk.Frame(inner, bg=config.C_CARD, bd=0, highlightthickness=0)
            top.pack(fill="x")
            tile = make_icon_plate(top, icon_name, accent, size=32,
                                   icon_size=18, bg=config.C_CARD)
            tile.pack(side="left", padx=(0, 10))
            name = tk.Label(
                top, text=rule.get("name", ""), font=fnt(T.FS.BODY_S, "bold"),
                bg=config.C_CARD, fg=config.C_TEXT, anchor="w",
                padx=0, pady=0, bd=0, highlightthickness=0)
            name.pack(side="left", fill="x", expand=True)
            chip = ctk.CTkLabel(
                top, text="待扫描", font=fnt(T.FS.MICRO, "bold"),
                height=22, corner_radius=11, padx=8,
                fg_color=config.C_INPUT, text_color=config.C_TEXT_3)
            chip.pack(side="right")
            desc = tk.Label(
                inner, text=self._ellipsize(rule.get("desc", ""), 260),
                font=fnt(T.FS.CAPTION), bg=config.C_CARD, fg=config.C_TEXT_3,
                anchor="w", padx=0, pady=0, bd=0, highlightthickness=0)
            desc.pack(fill="x", pady=(8, 0))
            foot = tk.Frame(inner, bg=config.C_CARD, bd=0, highlightthickness=0)
            foot.pack(fill="x", side="bottom")
            cat_lbl = tk.Label(
                foot, text=catname, font=fnt(T.FS.MICRO),
                bg=config.C_CARD, fg=config.C_TEXT_4, anchor="w",
                padx=0, pady=0, bd=0, highlightthickness=0)
            cat_lbl.pack(side="left")
            go_lbl = tk.Label(
                foot, text="点击扫描  ›", font=fnt(T.FS.MICRO, "bold"),
                bg=config.C_CARD, fg=config.C_PRIMARY, anchor="e",
                padx=0, pady=0, bd=0, highlightthickness=0)
            go_lbl.pack(side="right")

            def _go(_e=None):
                self.start_scan()

            for w in (card, inner, top, tile, name, chip, desc, foot,
                      cat_lbl, go_lbl):
                w.bind("<Button-1>", _go)
                _set_hand_cursor(w)

    # ---------- 状态栏 ----------
    def _build_status_bar(self, parent):
        """底部状态栏：状态点 + 文案 + 已选统计 + 百分比，底部 2px 进度线。"""
        sb = ctk.CTkFrame(parent, fg_color="transparent", height=T.H.STATUS)
        sb.pack(side="bottom", fill="x")
        sb.pack_propagate(False)

        ctk.CTkFrame(sb, fg_color=config.C_HAIRLINE, height=1).pack(fill="x")
        self.progress = ProgressBar(sb, height=2, color=config.C_PRIMARY,
                                    bg=config.C_BG)
        self.progress.pack(side="bottom", fill="x")
        self._set_progress(0)

        status_row = ctk.CTkFrame(sb, fg_color="transparent")
        status_row.pack(fill="both", expand=True, padx=T.SP.XS)

        self.status_dot = ctk.CTkLabel(
            status_row, text="●", font=fnt(T.FS.MICRO),
            text_color=config.C_SUCCESS, width=14)
        self.status_dot.pack(side="left")
        self.status = ctk.CTkLabel(
            status_row, text="就绪 · 点击「开始扫描」分析 C 盘垃圾",
            font=fnt(T.FS.BODY_S), text_color=config.C_TEXT_3, anchor="w")
        self.status.pack(side="left", padx=(T.SP.XS, 0), fill="x", expand=True)
        self.sel_label = ctk.CTkLabel(
            status_row, text="", font=fnt(T.FS.BODY_S),
            text_color=config.C_TEXT_4, anchor="e")
        self.sel_label.pack(side="right", padx=(T.SP.SM, 0))
        self.progress_pct = ctk.CTkLabel(
            status_row, text="0%", font=num_fnt(T.FS.BODY_S, "bold"),
            text_color=config.C_TEXT_3, anchor="e", width=42)
        self.progress_pct.pack(side="right")

    def _set_progress(self, value):
        """更新进度条（确定模式）并同步百分比文字。"""
        try:
            self._stop_progress_flow()
            self.progress.set(value)
            self.progress_pct.configure(text=f"{int(value * 100)}%")
        except Exception:
            pass

    def _start_progress_flow(self):
        """扫描/清理中用**自绘定时器**驱动进度条（不确定态的流动感）。

        不用 CTkProgressBar.start()：它以 50ms 固定间隔永久重绘 canvas，
        与主线程其他 after 回调抢占，高刷屏上表现为持续掉帧。
        改为 120ms 步进（视觉依然连续），完成时 _stop_progress_flow() 彻底取消。
        """
        self._stop_progress_flow()
        try:
            self.progress.set(0.0)
            self.progress_pct.configure(text="…")
        except Exception:
            pass
        self._prog_phase = 0.0

        def tick():
            try:
                if not self.scanning and not self.cleaning:
                    self._prog_job = None
                    return
                # 反复往返填充，营造"进行中"的流动感
                self._prog_phase += 0.08
                if self._prog_phase > 1.0:
                    self._prog_phase = 0.0
                v = self._prog_phase if self._prog_phase < 0.5 else 1.0 - self._prog_phase
                self.progress.set(min(0.96, 0.15 + v * 1.4))
                self._prog_job = self.after(120, tick)
            except Exception:
                self._prog_job = None

        try:
            self._prog_job = self.after(120, tick)
        except Exception:
            self._prog_job = None

    def _stop_progress_flow(self):
        """取消自绘进度流动定时器（自绘 ProgressBar 无内部动画，无需 stop）。"""
        job = getattr(self, "_prog_job", None)
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass
            self._prog_job = None
        try:
            self.progress.stop()
        except Exception:
            pass

    def _set_status(self, text, color=None):
        """统一设置状态栏文本与指示灯颜色。"""
        color = config.C_TEXT_3 if color is None else color
        try:
            self.status.configure(text=text, text_color=color)
            self.status_dot.configure(text_color=color)
        except Exception:
            pass

    # ---------- Toast 轻量通知 ----------
    def _toast(self, text, color=None, icon="check", duration=2800):
        """右上角浮出通知气泡（v4.6.5 轻量 Canvas 版）。

        原实现用 CTkFrame/CTkLabel 搭 toast，每次扫描完成都要新建 4+ 个
        CTk 控件并 update_idletasks 刷整页布局（实测 ~150ms 卡顿）。
        改为单张 tk.Canvas 自绘圆角卡 + 图标 + 两行文字，创建 <3ms。
        """
        try:
            color = config.C_SUCCESS if color is None else color
            tip = getattr(self, "_toast_win", None)
            if tip is not None:
                try:
                    tip.destroy()
                except Exception:
                    pass
            tip = tk.Toplevel(self)
            self._toast_win = tip
            tip.wm_overrideredirect(True)
            tip.attributes("-topmost", True)
            style_popup(tip)

            # ---- 文本拆分 ----
            title, sub, sub_color = text, None, config.C_TEXT_3
            if "\n" in text:
                title, sub = text.split("\n", 1)
            elif " · " in text:
                title, sub = text.split(" · ", 1)
                sub_color = color
            title = title.strip()
            sub = sub.strip() if sub else ""
            tf = fnt(T.FS.BODY, "bold")
            sf = fnt(T.FS.CAPTION, "bold" if sub and sub_color == color else "normal")
            s = self._scaling_factor()
            try:
                tw = tf.measure(title) * s
                sw = sf.measure(sub) * s if sub else 0
            except Exception:
                tw = len(title) * 14 * s
                sw = len(sub) * 12 * s
            pad = 16 * s
            box = 38 * s
            gap = 12 * s
            W = int(max(120, pad * 2 + box + gap + max(tw, sw)) + 8)
            H = int(round((64 if sub else 52) * s))
            cv = tk.Canvas(tip, width=W, height=H, bg="#000001",
                           highlightthickness=0, bd=0)
            cv.pack()
            rad = int(round(T.R.LG * s))
            cv.create_polygon(rounded_poly(1, 1, W - 1, H - 1, rad),
                              smooth=True, fill=config.C_CARD,
                              outline=_mix_color(config.C_CARD, color, 0.35),
                              width=1)
            ix = pad
            iy = (H - box) / 2.0
            cv.create_polygon(rounded_poly(ix, iy, ix + box, iy + box,
                                           int(round(T.R.MD * s))),
                              smooth=True,
                              fill=_mix_color(config.C_CARD, color, 0.18),
                              outline="")
            img = ui_icon(icon, 20)
            if img is not None:
                tip._toast_img = img
                cv.create_image(ix + box / 2.0, H / 2.0, image=img)
            else:
                cv.create_text(ix + box / 2.0, H / 2.0, text="✓",
                               fill=color, font=fnt(T.FS.H2, "bold"))
            tx = ix + box + gap
            if sub:
                cv.create_text(tx, H / 2.0 - 2 * s, text=title, anchor="sw",
                               font=tf, fill=config.C_TEXT)
                cv.create_text(tx, H / 2.0 + 3 * s, text=sub, anchor="nw",
                               font=sf, fill=sub_color)
            else:
                cv.create_text(tx, H / 2.0, text=title, anchor="w",
                               font=tf, fill=config.C_TEXT)
            x = self.winfo_rootx() + self.winfo_width() - W - T.SP.XXL
            y = self.winfo_rooty() + T.SP.XXL
            tip.wm_geometry(f"+{x}+{y}")
            tip.attributes("-alpha", 0.0)
            self._toast_fade(tip, 0.0, 1.0, 130)
            tip.after(duration, lambda t=tip: self._toast_fade(t, 1.0, 0.0, 170, destroy=True))
        except Exception:
            pass

    def _toast_fade(self, tip, frm, to, steps_ms, destroy=False):
        def _tick(i=0, frm=frm, to=to):
            try:
                if not tip.winfo_exists():
                    return
                t = frm + (to - frm) * min(1.0, i / 6.0)
                tip.attributes("-alpha", t)
                if i < 6:
                    tip.after(steps_ms // 6, lambda: _tick(i + 1))
                elif destroy:
                    tip.destroy()
            except Exception:
                pass
        _tick()

    # ---------- 选择逻辑 ----------
    def _set_all(self, checked):
        """全选 / 全不选（清理进行中忽略：计划已固定，改动只会让界面与实际不符）。"""
        if self.cleaning:
            return
        # 注意：checkbox.select/deselect 只改 variable 与自身绘制，
        # 不触发 command 回调 —— 必须手动同步卡片描边与 _sel_state，
        # 否则全选后卡片边框不变、切换分类后勾选状态恢复错误。
        for item in self.row_widgets:
            if checked:
                item["checkbox"].select()
            else:
                item["checkbox"].deselect()
            try:
                self._refresh_card_state(item["card"], item["checkbox"],
                                         item["variable"], item["accent"],
                                         item["rule"])
            except Exception:
                pass
        self._refresh_sel_buttons()

    def _refresh_sel_buttons(self):
        """全选/全不选按钮图标随全局选中状态联动，并更新已选统计。

        v3.0.5：合并调度 —— 扫描时每添加一张卡片都会调用本方法，原先每次都
        触发 2 次 CTkButton.configure + 标签更新（O(n²) 总量）。现改为把所有
        调用合并到一帧内的单次执行（after_idle），扫描结束只重算一次。
        """
        if getattr(self, "_sel_btn_job", None) is not None:
            return
        try:
            self._sel_btn_job = self.after_idle(self._do_refresh_sel_buttons)
        except Exception:
            self._do_refresh_sel_buttons()

    def _do_refresh_sel_buttons(self):
        self._sel_btn_job = None
        try:
            items = self.row_widgets
            if not items:
                self.btn_all.configure(text="全选", image=ui_icon("sel_all_off", 17))
                self.btn_none.configure(text="全不选", image=ui_icon("sel_none_off", 17))
                self.sel_label.configure(text="")
                return
            on = 0
            sel_size = 0
            for it in items:
                if it["variable"].get() == "on":
                    on += 1
                    sel_size += it["rule"].get("_size", 0)
            all_sel = on == len(items)
            # 仅在图标状态真正变化时才 configure 按钮（每次点击都重设 image 会
            # 触发 CTkButton 重绘，点选卡片时掉帧）
            btn_state = (id(self.btn_all), all_sel, on == 0)
            if getattr(self, "_sel_btn_state", None) != btn_state:
                self._sel_btn_state = btn_state
                self.btn_all.configure(
                    text="全选",
                    image=ui_icon("sel_all_on" if all_sel else "sel_all_off", 17))
                self.btn_none.configure(
                    text="全不选",
                    image=ui_icon("sel_none_off" if on == 0 else "sel_none_on", 17))
            if on:
                self.sel_label.configure(
                    text=f"已选 {on}/{len(items)} · {fmt_size(sel_size)}",
                    text_color=config.C_SUCCESS)
                try:
                    self.card_space.set_sub(
                        f"已选 {on} 项 · {fmt_size(sel_size)}")
                except Exception:
                    pass
            else:
                self.sel_label.configure(text="", text_color=config.C_TEXT_4)
                try:
                    self.card_space.set_sub("未勾选清理项")
                except Exception:
                    pass
        except Exception:
            pass

    # ---------- 扫描（v4.2：多核并行 + 骨架屏 + 分批建卡 + 确定性进度） ----------
    def start_scan(self):
        if self.scanning or self.cleaning:
            return
        self.scanning = True
        self._cancel_requested = False   # v2.6：重置取消标志
        self._cancel_event.clear()
        self._set_controls(False)
        set_anim_busy(True)  # v4.2：忙时 hover/按钮动画降级，主线程让给建卡+滚动
        self.has_scanned = False
        self._sync_sidebar_counts()      # 上一轮结果显示为「—」，避免扫描中展示旧数据
        # v4.4：指标在扫描过程中实时累加（不再显示生硬的「扫描中…」大字）
        self._scan_live_count = 0
        self._scan_live_size = 0
        self.card_count.set_value("0", config.C_TEXT_4)
        self.card_space.set_value("0 B", config.C_TEXT_4)
        self.card_count.set_sub("正在扫描…")
        self.card_space.set_sub("正在扫描…")
        self._sync_hero()
        for w in self.list_container.winfo_children():
            w.destroy()
        self._hide_empty_hint()
        self.list_container.rowconfigure(0, weight=0)
        self.row_widgets.clear()
        self._card_cache = {}
        self._empty_widget = None
        # 欢迎页期间滚动区是隐藏的，列数可能停留在启动值；用列表区实际宽度
        # 重算列数（不强制 update_idletasks —— 那会同步刷新整页布局 ~120ms，
        # 点击扫描瞬间卡一下）。
        try:
            self._sync_cols(self._list_visible_width())
        except Exception:
            pass
        self._sel_state.clear()
        self._pending_cards = []
        self._scan_done = 0
        self._scan_total = len(self.rules)
        # v4.2.1：记录规则原始顺序。并行扫描完成顺序随机（谁先扫完谁先建卡），
        # 收尾时按此顺序重排卡片，保证每次扫描结果排序一致。
        self._rule_order = {id(r): i for i, r in enumerate(self.rules)}
        self._cancel_flush_job()
        self._refresh_sel_buttons()
        self._set_status("正在扫描 C 盘垃圾文件（含第三方应用）…", config.C_PRIMARY)
        # 确定性进度（0 → 按完成规则数推进），比纯“流动条”更可感知、更不焦虑；
        # 流动动画只在首个结果回来前做极短过渡，首卡即切确定性。
        self._stop_progress_flow()
        self._set_progress(0)
        # 骨架屏：点击瞬间即有 6 张占位呼吸，界面不再“冻住”
        self._show_scan_skeleton()
        # 捕获当前可见规则集合，扫描过程中按过滤添加卡片
        # （include_empty=True：上一轮 0 结果的项本轮仍要建卡）
        self._visible_keys = {r.get("key") for r in
                              self._filtered_rules(include_empty=True)}
        self._scan_queue = queue.Queue()
        self._scan_gen += 1
        threading.Thread(target=self._scan_worker, daemon=True).start()
        self._poll_scan_queue(self._scan_gen)

    def _scan_worker(self):
        """后台线程：多核并行扫描，结果只进 queue（绝不碰 Tk）。"""
        q = self._scan_queue

        def _on_done(rule, _count, _size):
            try:
                q.put(("rule", rule))
            except Exception:
                pass

        try:
            all_count, all_size, cancelled = scan_rules_parallel(
                self.rules, cancel_check=self._cancel_event.is_set,
                on_rule_done=_on_done)
        except Exception as e:
            _logger.warning("并行扫描失败: %s", e)
            all_count, all_size, cancelled = 0, 0, False
        if self._closing:
            return
        _logger.info("扫描结束: %d 个文件 / %s（取消=%s）",
                     all_count, fmt_size(all_size), cancelled)
        try:
            q.put(("done", all_count, all_size, cancelled))
        except Exception:
            pass

    def _poll_scan_queue(self, gen):
        """主线程轮询：把后台结果取出来刷新 UI（60ms 一轮，单次最多 40 条）。"""
        try:
            if self._closing or gen != self._scan_gen:
                return
            q = self._scan_queue
            drained = 0
            while drained < 40 and q is not None:
                try:
                    item = q.get_nowait()
                except queue.Empty:
                    break
                drained += 1
                if item[0] == "rule":
                    self._on_rule_scanned(item[1])
                elif item[0] == "done":
                    _, all_count, all_size, cancelled = item
                    self._finish_scan_drain(all_count, all_size, cancelled)
                    return  # 收尾链接管，不再轮询
            if self.scanning and gen == self._scan_gen:
                try:
                    self.after(60, lambda: self._poll_scan_queue(gen))
                except Exception:
                    pass
        except Exception:
            try:
                if self.scanning and gen == self._scan_gen and not self._closing:
                    self.after(120, lambda: self._poll_scan_queue(gen))
            except Exception:
                pass

    def _on_rule_scanned(self, rule):
        """主线程：单个规则扫描完成 → 进度推进 + 排队建卡。"""
        try:
            if self._closing:
                return
            self._scan_done += 1
            total = max(1, self._scan_total)
            # 实时累计指标（v4.4）：数字随扫描推进跳动，比静态文案更有反馈
            try:
                self._scan_live_count += int(rule.get("_count", 0) or 0)
                self._scan_live_size += int(rule.get("_size", 0) or 0)
                self.card_count.set_value(f"{self._scan_live_count:,}",
                                          config.C_WARN)
                self.card_space.set_value(fmt_size(self._scan_live_size),
                                          config.C_WARN)
                self.card_count.set_sub(
                    f"已扫描 {self._scan_done}/{self._scan_total} 项")
                try:
                    self.hero.update_content(
                        title=f"正在扫描 · {self._scan_live_count:,} 个文件",
                        subtitle=f"已发现 {fmt_size(self._scan_live_size)} · "
                                 f"进度 {self._scan_done}/{self._scan_total}")
                except Exception:
                    pass
            except Exception:
                pass
            # 确定性进度：留 5% 给收尾建卡，避免 100% 后还在建卡的割裂感
            self._set_progress_determinate(
                min(0.95, self._scan_done / total * 0.95))
            self._set_status(
                f"正在扫描 ({self._scan_done}/{self._scan_total})：{rule.get('name', '')}",
                config.C_PRIMARY)
            if rule.get("key") in self._visible_keys:
                self._pending_cards.append(rule)
                self._schedule_flush()
        except Exception:
            pass

    def _schedule_flush(self):
        """有待建卡且无待处理任务时，约一帧后批量建卡（合并高频完成回调）。"""
        if self._flush_job is not None:
            return
        try:
            self._flush_job = self.after(50, self._flush_pending_cards)
        except Exception:
            self._flush_pending_cards()

    def _cancel_flush_job(self):
        job = self._flush_job
        self._flush_job = None
        if job is not None:
            try:
                self.after_cancel(job)
            except Exception:
                pass

    def _flush_pending_cards(self):
        """按帧时间预算建卡：每帧最多 ~12ms（至少 1 张），避免扫描动画卡顿。

        v4.6.4：新卡片含 20+ 子控件，单卡约 13ms；原来每批 4 张 + 同步
        update_idletasks 会占用 ~55ms，直接让进度条/骨架屏动画掉帧。
        现在逐张建卡直到超过预算再让出主线程（16ms 后继续）。
        """
        self._flush_job = None
        try:
            if self._closing or not self.winfo_exists():
                self._pending_cards = []
                return
            if not self._pending_cards:
                return
            self._hide_scan_skeleton()
            t0 = time.perf_counter()
            built = 0
            while self._pending_cards and built < 1:
                rule = self._pending_cards.pop(0)
                try:
                    self._add_row(rule)
                except Exception:
                    pass
                built += 1
                if time.perf_counter() - t0 >= 0.012:
                    break
            if self._pending_cards:
                try:
                    self._flush_job = self.after(16, self._flush_pending_cards)
                except Exception:
                    pass
        except Exception:
            pass

    def _finish_scan_drain(self, all_count, all_size, cancelled):
        """扫描线程已结束：等排队卡片建完再收尾，避免“100% 后还在蹦卡片”。"""
        try:
            if self._closing:
                return
            if self._pending_cards:
                self._flush_pending_cards()
                # 若还有剩余，下一轮继续等（复用同一 flush 节奏）
                if self._pending_cards:
                    self.after(24, lambda: self._finish_scan_drain(
                        all_count, all_size, cancelled))
                    return
            self._finish_scan(all_count, all_size, cancelled)
        except Exception:
            try:
                self._finish_scan(all_count, all_size, cancelled)
            except Exception:
                pass

    # ---------- 骨架屏 ----------
    def _show_scan_skeleton(self):
        """在列表区首行铺骨架占位（grid 宿主 + 内部 pack，无 pack/grid 混用冲突）。"""
        self._hide_scan_skeleton()
        try:
            host = ctk.CTkFrame(self.list_container, fg_color="transparent")
            host.grid(row=0, column=0, columnspan=10, sticky="ew")
            _cards, bars = make_skeleton_cards(host, count=6, cols=self._cols)
            self._skeleton_host = host
            self._skeleton_stop = start_skeleton_shimmer(self, bars)
        except Exception:
            self._skeleton_host = None
            self._skeleton_stop = None

    def _hide_scan_skeleton(self):
        try:
            stop = getattr(self, "_skeleton_stop", None)
            if stop is not None:
                try:
                    stop()
                except Exception:
                    pass
                self._skeleton_stop = None
        except Exception:
            pass
        try:
            host = getattr(self, "_skeleton_host", None)
            if host is not None:
                try:
                    host.destroy()
                except Exception:
                    pass
                self._skeleton_host = None
        except Exception:
            pass

    def _set_progress_determinate(self, value):
        """确定性进度设置（先停掉流动定时器，避免两者打架）。"""
        try:
            self._stop_progress_flow()
        except Exception:
            pass
        self._set_progress(value)

    def _add_row(self, rule, selected=None):
        """构建单张清理项卡片（v4.6.4 · 轻量单 Canvas 卡片）。

        RuleCard 把图标牌/名称/大号体积/文件数/描述/徽章/按钮全部画进一张
        Pillow 抗锯齿底图；选中/悬停只改 canvas 的 card_border 描边，因此
        22 张卡的列表滚动、点击、分类切换都不再触发 CTk 重绘级联。
        """
        idx = len(self.row_widgets)
        cols = self._cols
        key = rule.get("key")
        if selected is None:
            selected = rule.get("default_on", True)
        if key in self._sel_state:
            selected = self._sel_state[key]
        var = ctk.StringVar(value="on" if selected else "off")

        accent_color, category = rule_visual(rule)
        icon_name = RULE_ICON.get(key) if key else None
        if not icon_name:
            icon_name = CAT_META.get(rule.get("cat"), ("nav_app", "", ""))[0]

        rtype = rule.get("type")
        detail_text = ("归属" if rtype == "deep"
                       else ("安装包" if rtype == "update" else None))
        if rtype == "deep":
            on_detail = lambda r=rule: self._show_deep_folder_details(r)
        elif rtype == "update":
            on_detail = lambda r=rule: self._show_update_packages(r)
        else:
            on_detail = None
        open_path = self._get_rule_open_path(rule)

        try:
            init_w = max(120, int(round(self._col_width * self._scaling_factor()
                                        - 2 * CARD_GAP_X)))
        except Exception:
            init_w = None
        card = RuleCard(
            self.list_container, rule=rule, accent=accent_color,
            category=category, icon_name=icon_name, var=var,
            detail_text=detail_text, init_width=init_w,
            on_open=lambda p=open_path: open_in_explorer(p),
            on_detail=on_detail,
            on_toggle=lambda c, v=var, ac=accent_color:
                self._refresh_card_state(c, c.checkbox, v, ac, rule))
        card.grid(row=idx // cols, column=idx % cols, sticky="ew",
                  padx=CARD_GAP_X, pady=CARD_GAP_Y)
        bind_border_hover(card)

        # 真实应用图标异步加载（提取完成后合成到圆角淡彩底上）
        use_brand_icon = (rule.get("cat") != "system"
                          and rtype not in ("deep", "update"))
        if key and use_brand_icon:
            def _load_icon_async(k=key, c=card):
                try:
                    png = get_app_icon(k)
                    if not png:
                        return

                    def _apply_icon(png=png):
                        try:
                            if not c.winfo_exists():
                                return
                            c.set_app_icon(png)
                        except Exception:
                            pass
                    try:
                        self.after(0, _apply_icon)
                    except Exception:
                        pass
                except Exception:
                    pass
            try:
                self._icon_executor.submit(_load_icon_async)
            except Exception:
                pass

        card.set_selected(var.get() == "on")
        item = {"variable": var, "checkbox": card.checkbox, "rule": rule,
                "card": card, "desc_label": None,
                "desc_full": rule.get("desc", ""),
                "name_label": None, "name_full": rule.get("name", ""),
                "accent": accent_color}
        self.row_widgets.append(item)
        try:
            if key is not None:
                self._card_cache[key] = item
        except Exception:
            pass
        try:
            animate_card_entrance(
                card, config.C_PRIMARY, selected=(var.get() == "on"),
                delay=(idx % 8) * 28)
        except Exception:
            pass
        self._refresh_sel_buttons()

    def _refresh_card_state(self, card, cb, var, accent_color, rule=None):
        """根据勾选状态刷新卡片（描边 + 复选框）与选择记录。"""
        try:
            on = var.get() == "on"
            if hasattr(card, "set_selected"):
                # RuleCard：内部改 card_border 与复选框小图（<0.2ms）
                card.set_selected(on)
            else:
                try:
                    canvas = card._canvas
                    canvas.delete("sel_bar")
                    ec = config.C_PRIMARY if on else config.C_CARD
                    bw = 2 if on else 1
                    try:
                        card._current_border = ec
                        card._current_border_width = bw
                    except Exception:
                        pass
                    try:
                        canvas.itemconfig("card_border", outline=ec, width=bw)
                    except Exception:
                        pass
                except Exception:
                    pass
            if rule is None:
                rule = next((it["rule"] for it in self.row_widgets
                             if it["card"] is card), None)
            if rule is not None and rule.get("key") is not None:
                self._sel_state[rule["key"]] = on
        except Exception:
            pass
        self._refresh_sel_buttons()

    def _get_rule_open_path(self, rule):
        """取清理项用于「在资源管理器打开」的代表路径。"""
        if rule.get("paths"):
            return rule["paths"][0]
        if rule.get("roots"):
            return rule["roots"][0]
        return ""

    # ---------- 可见规则过滤（分类 + 搜索） ----------
    def _filtered_rules(self, include_empty=False):
        """按当前分类 + 搜索词过滤规则。

        include_empty=True 时保留 0 结果的规则（扫描开始时用于确定
        「哪些规则允许建卡」，避免上一轮把 0 项过滤掉后重扫漏卡）。
        """
        cat = self._current_cat
        kw = self._search_text
        out = []
        for r in self.rules:
            if cat and r.get("cat") != cat:
                continue
            if kw and (kw not in r["name"].lower()
                       and kw not in r.get("desc", "").lower()):
                continue
            if (not include_empty and self.has_scanned and not self.scanning
                    and r.get("_count", 0) <= 0):
                continue
            out.append(r)
        return out

    def _drop_empty_cards(self):
        """扫描完成后移除 0 结果的卡片（界面只保留真正有垃圾的项）。"""
        keep = []
        changed = False
        for item in self.row_widgets:
            rule = item["rule"]
            if rule.get("_count", 0) <= 0:
                changed = True
                try:
                    self._card_cache.pop(rule.get("key"), None)
                except Exception:
                    pass
                try:
                    item["card"].destroy()
                except Exception:
                    pass
            else:
                keep.append(item)
        # 未显示但在缓存里的 0 结果卡片一并清理（避免切分类时又出现）
        try:
            for k, it in list(self._card_cache.items()):
                if it.get("rule", {}).get("_count", 0) <= 0:
                    try:
                        it["card"].destroy()
                    except Exception:
                        pass
                    self._card_cache.pop(k, None)
        except Exception:
            pass
        if changed:
            self.row_widgets = keep
            self._visible_rules = [r for r in self._visible_rules
                                   if r.get("_count", 0) > 0]
            if not keep:
                self._apply_visible_rules()
                return
            self._relayout_cards()
            self._refresh_sel_buttons()

    def _apply_visible_rules(self):
        """按当前分类与搜索词切换列表卡片（复用已建卡片，保留勾选状态）。

        v4.6.4：原实现每次切换分类/搜索都销毁全部卡片再重建（14 张卡约
        500ms 卡顿）。现在卡片按 rule.key 缓存，过滤时只做 grid_remove /
        重排，切分类与搜索从 ~500ms 降到 <20ms。
        """
        cat = self._current_cat
        kw = self._search_text
        rules = self._filtered_rules()
        self._visible_rules = rules
        self._visible_keys = {r.get("key") for r in rules}
        self._sync_page_header()
        if not self.has_scanned:
            self.row_widgets.clear()
            self._show_empty_hint()
            return
        self._hide_empty_hint()
        self.list_container.rowconfigure(0, weight=0)
        # 先隐藏所有已建卡片（之后按新顺序重新 grid）
        try:
            for it in self._card_cache.values():
                try:
                    it["card"].grid_remove()
                except Exception:
                    pass
        except Exception:
            pass
        # 清掉旧空状态
        empty = getattr(self, "_empty_widget", None)
        if empty is not None:
            try:
                empty.destroy()
            except Exception:
                pass
            self._empty_widget = None
        self.row_widgets.clear()
        # 用当前真实可视宽度刷新列宽，供新卡片按准确宽度预渲染底图
        try:
            if self.winfo_ismapped():
                self._sync_cols(self._list_visible_width())
        except Exception:
            pass
        if not rules:
            clean = not cat and not kw
            self._empty_widget = EmptyState(
                self.list_container, icon="empty",
                title=("C 盘很干净" if clean else "没有匹配的清理项"),
                desc=("本次扫描没有发现可清理的垃圾文件" if clean
                      else "换个分类，或清除搜索关键词试试"))
            self._empty_widget.grid(row=0, column=0, columnspan=10, pady=90)
            self._refresh_sel_buttons()
            return
        cache = getattr(self, "_card_cache", None)
        if cache is None:
            cache = self._card_cache = {}
        for rule in rules:
            if "_files" not in rule:
                continue
            key = rule.get("key")
            item = cache.get(key)
            if item is not None:
                try:
                    if not item["card"].winfo_exists():
                        item = None
                except Exception:
                    item = None
            if item is not None:
                self.row_widgets.append(item)
            else:
                self._add_row(rule)
        self._relayout_cards()
        self._refresh_sel_buttons()

    # ---------- 详情对话框 ----------
    def _show_deep_folder_details(self, rule):
        self._open_detail_dialog(rule, FolderDetailDialog)

    def _show_update_packages(self, rule):
        self._open_detail_dialog(rule, PackageDetailDialog)

    def _open_detail_dialog(self, rule, dialog_cls):
        """打开详情对话框；相同清理项的对话框已打开时置顶聚焦而非重复创建。"""
        key = rule.get("key", id(rule))
        existing = self._open_dialogs.get(key)
        if existing is not None:
            try:
                if existing.winfo_exists():
                    existing.deiconify()
                    existing.lift()
                    existing.focus_force()
                    return
            except Exception:
                pass
        dlg = dialog_cls(self, rule)
        self._open_dialogs[key] = dlg
        # 对话框关闭时自动注销
        dlg._on_closed_callback = lambda k=key: self._open_dialogs.pop(k, None)
        # 二级选择变化回调：详情关闭后同步主菜单勾选状态（v2.4.1 修复）
        dlg._on_selection_changed = lambda r=rule, d=dlg: self._sync_main_selection(r, d)

    def _sync_main_selection(self, rule, dialog):
        """
        二级详情对话框关闭后，同步主菜单对应清理项的勾选状态（v2.4.1 修复）。

        双向同步（v2.4.2 修正）：
          - 二级选择「全部取消」 -> 主菜单该项取消勾选
          - 二级选择「有选中项」 -> 主菜单该项恢复勾选
        仅当对话框确实加载了数据时才联动（无数据保持主菜单原状）。
        """
        try:
            if getattr(self, "_closing", False):
                return
            t = rule.get("type")
            if t == "deep":
                sel = rule.get("_selected_folders")
            elif t == "update":
                sel = rule.get("_selected_packages")
            else:
                return
            if sel is None:
                return
            if dialog is not None and not getattr(dialog, "all_items", []):
                return
            has_sel = bool(sel)
            key = rule.get("key")
            if key is not None:
                self._sel_state[key] = has_sel
            for item in self.row_widgets:
                if item["rule"].get("key") == key:
                    var = item["variable"]
                    cur = var.get() == "on"
                    if cur != has_sel:
                        if has_sel:
                            item["checkbox"].select()
                        else:
                            item["checkbox"].deselect()
                        try:
                            _ac, _ = rule_visual(item["rule"])
                            self._refresh_card_state(item["card"], item["checkbox"], var, _ac)
                        except Exception:
                            pass
                    break
        except Exception:
            pass

    def _on_close(self):
        """主窗口关闭：先关闭详情对话框，再销毁窗口。"""
        self._closing = True
        self._cancel_requested = True
        try:
            self._cancel_event.set()
        except Exception:
            pass
        try:
            self._cancel_flush_job()
        except Exception:
            pass
        try:
            self._hide_scan_skeleton()
        except Exception:
            pass
        try:
            set_anim_busy(False)
        except Exception:
            pass
        for dlg in list(self._open_dialogs.values()):
            try:
                dlg._on_close()
            except Exception:
                pass
        self._open_dialogs.clear()
        try:
            self._icon_executor.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass
        cb = getattr(self, "_on_closed_callback", None)
        if cb is not None:
            try:
                cb()
            except Exception:
                pass
        self.destroy()

    def _sort_cards_by_rule_order(self):
        """按 rules 原始顺序重排卡片（v4.2.1：排序稳定化）。

        并行扫描是谁先完成谁先建卡，顺序每次随机；收尾时按规则定义顺序
        重排一次（复用 _relayout_cards 做 grid 重排），最终呈现永远一致。
        扫描中仍渐进展示（快），结束时一次性归位（稳）。
        """
        try:
            if not self.row_widgets:
                return
            order = getattr(self, "_rule_order", None) or {}
            self.row_widgets.sort(
                key=lambda it: order.get(id(it["rule"]), 10 ** 9))
            self._relayout_cards()
        except Exception:
            pass

    def _finish_scan(self, all_count, all_size, cancelled=False):
        if self._closing:   # 窗口已关闭：不再操作控件（v2.5.3 修复）
            return
        self.scanning = False
        self._cancel_flush_job()
        self._hide_scan_skeleton()
        try:
            set_anim_busy(False)  # 恢复完整 hover 动效
        except Exception:
            pass
        self.has_scanned = True
        self._set_controls(True)
        # v4.2.1：先按规则原始顺序重排卡片（取消/完成两条路径都稳定），再同步计数
        self._sort_cards_by_rule_order()
        # v4.4：扫描完成后隐藏 0 结果的卡片（界面只留有垃圾的项）
        if not cancelled:
            self._drop_empty_cards()
        self._sync_sidebar_counts()
        if cancelled:
            # v2.6：取消时保留部分结果，进度条回零，不覆盖已有卡片
            self._set_progress(0)
            self.card_count.set_value(f"{all_count:,}", config.C_WARN)
            self.card_space.set_value(fmt_size(all_size), config.C_WARN)
            ncat = len({r.get("cat") for r in self.rules if r.get("cat")})
            self.card_count.set_sub(f"{ncat} 类清理项 · 已取消")
            self.card_space.set_sub("扫描已取消")
            self._set_status(
                f"扫描已取消：已发现 {all_count:,} 个文件，约 {fmt_size(all_size)} 可释放。",
                config.C_WARN)
            self._sync_hero()
            return
        self._set_progress(1)
        self.card_count.set_value(f"{all_count:,}", config.C_TEXT)
        self.card_space.set_value(fmt_size(all_size), config.C_SUCCESS)
        ncat = len({r.get("cat") for r in self.rules if r.get("cat")})
        self.card_count.set_sub(f"{ncat} 类清理项 · {len(self.row_widgets)} 张卡片")
        on = sum(1 for it in self.row_widgets
                 if it["variable"].get() == "on")
        self.card_space.set_sub(f"已选 {on} 项 · 可释放 {fmt_size(all_size)}"
                                if on else "未勾选清理项")
        self._sync_hero()
        if all_count == 0:
            self._set_status("未发现可清理的垃圾文件，C 盘很干净", config.C_SUCCESS)
        else:
            # 扫描完成由 Hero 卡（发现 X 可释放 / 扫描完成徽章）与底部状态栏呈现，
            # 不再弹出独立的右上角提示（用户反馈太突兀）。
            self._set_status(
                f"扫描完成：共 {all_count:,} 个文件，约 {fmt_size(all_size)} 可释放。勾选要清理的项，点击「清理选中」。",
                config.C_SUCCESS)

    # ---------- 清理 ----------
    def start_clean(self):
        if self.scanning or self.cleaning:
            return
        selected = [(item["variable"], item["rule"]) for item in self.row_widgets
                    if item["variable"].get() == "on"]
        if not selected:
            self._toast("请先勾选要清理的项目", config.C_WARN, icon="cancel")
            return
        # 按二级选择过滤出真正要清理的文件列表（v2.3.2）
        clean_plan = []  # [(rule, filtered_files), ...]
        total_count = 0
        total_size = 0
        for _, rule in selected:
            files = filter_files_by_selection(rule, rule["_files"])
            if not files:
                continue
            clean_plan.append((rule, files))
            total_count += len(files)
            total_size += sum(sz for _, sz in files)
        if not clean_plan:
            self._toast("所选项目下没有可清理的文件\n（若进入了二级详情，请确认已勾选具体清理项）",
                        config.C_WARN, icon="cancel")
            return
        # v2.6：确认框按回收站模式给出不同的风险提示
        recycle = bool(self.cfg.get("recycle_mode"))
        mode_note = ("删除将进入回收站，误删可从回收站恢复；\n"
                     "但空间需清空回收站后才真正释放。" if recycle
                     else "将永久删除、直接释放空间（文件不可恢复）。")
        # 需确认项：把勾选的风险项后果逐条列出，避免用户稀里糊涂删掉
        warn_lines = []
        for _, rule in selected:
            w = rule.get("warn")
            if w:
                warn_lines.append(f"· {rule['name']}：{w}")
        msg = (f"即将清理 {len(clean_plan)} 类项目，共 {total_count:,} 个文件，"
               f"约 {fmt_size(total_size)}。\n")
        if warn_lines:
            msg += "\n⚠ 以下项目清理后有影响，请确认：\n" + "\n".join(warn_lines) + "\n"
        msg += (f"\n{mode_note}\n"
                "被清理的缓存/日志/临时文件通常可自动重建；\n"
                "少数文件可能因权限不足被跳过（建议以管理员身份运行）。")
        ok = mb.askyesno("确认清理", msg)
        if not ok:
            return
        self.cleaning = True
        self._cancel_requested = False   # v2.6：重置取消标志
        self._cancel_event.clear()
        self._set_controls(False)
        self._sync_hero()
        try:
            set_anim_busy(True)
        except Exception:
            pass
        self._set_status("正在清理…", config.C_WARN)
        self._stop_progress_flow()
        self._set_progress(0)
        self._clean_queue = queue.Queue()
        self._clean_gen += 1
        threading.Thread(target=self._clean_worker,
                         args=(clean_plan, total_count), daemon=True).start()
        self._poll_clean_queue(self._clean_gen)

    def _clean_worker(self, clean_plan, total_count):
        recycle = bool(self.cfg.get("recycle_mode"))   # v2.6
        q = self._clean_queue
        freed = 0
        deleted = 0
        skipped = 0
        done = 0
        total_rules = len(clean_plan)
        cancelled = False
        for ri, (rule, files) in enumerate(clean_plan, 1):
            # 窗口已关闭：直接退出（v2.5.3 修复）
            if self._closing:
                return
            # v2.6：用户取消 → 停止后续清理，保留已删除结果
            if self._cancel_requested:
                cancelled = True
                break
            # 进度只进 queue（v4.2 线程安全），主线程轮询刷新
            try:
                q.put(("progress", rule.get("name", ""), ri, total_rules))
            except Exception:
                pass
            f, d, s = clean_files(files, to_recycle=recycle,
                                  cancel_check=self._cancel_event.is_set)
            freed += f
            deleted += d
            skipped += s
            done += len(files)
        _logger.info("清理结束: freed=%s deleted=%d skipped=%d cancelled=%s",
                     fmt_size(freed), deleted, skipped, cancelled)
        if self._closing:
            return
        try:
            q.put(("done", freed, deleted, skipped, total_count, cancelled))
        except Exception:
            pass

    def _poll_clean_queue(self, gen):
        """主线程轮询清理进度（v4.2 线程安全）。"""
        try:
            if self._closing or gen != self._clean_gen:
                return
            q = self._clean_queue
            drained = 0
            while drained < 40 and q is not None:
                try:
                    item = q.get_nowait()
                except queue.Empty:
                    break
                drained += 1
                if item[0] == "progress":
                    _, name, v, t = item
                    self._on_clean_progress(name, v, t)
                elif item[0] == "done":
                    _, freed, deleted, skipped, total_count, cancelled = item
                    self._finish_clean(freed, deleted, skipped,
                                       total_count, cancelled)
                    return
            if self.cleaning and gen == self._clean_gen:
                try:
                    self.after(60, lambda: self._poll_clean_queue(gen))
                except Exception:
                    pass
        except Exception:
            try:
                if self.cleaning and gen == self._clean_gen and not self._closing:
                    self.after(120, lambda: self._poll_clean_queue(gen))
            except Exception:
                pass

    def _on_clean_progress(self, name, v, t):
        """主线程：清理进度回调（状态文本 + 确定性进度条，v4.2）。"""
        try:
            self._set_status(f"正在清理 ({v}/{t})：{name}", config.C_WARN)
            self._set_progress_determinate(min(0.99, (v - 1) / max(1, t)))
        except Exception:
            pass

    def _finish_clean(self, freed, deleted, skipped, total_count, cancelled=False):
        if self._closing:   # 窗口已关闭：不再操作控件（v2.5.3 修复）
            return
        self.cleaning = False
        try:
            set_anim_busy(False)
        except Exception:
            pass
        self._set_controls(True)
        self._set_progress(1)
        if cancelled:
            # v2.6：取消清理 → 展示已释放部分，不自动重扫（避免再次全量扫描）
            msg = f"清理已取消：本次已释放 {fmt_size(freed)}（删除 {deleted} 个文件）。"
            if skipped:
                msg += f"  {skipped} 个文件未能删除。"
            self._set_status(msg, config.C_WARN)
            self.card_count.set_value("已取消", config.C_WARN)
            self.card_space.set_value(fmt_size(freed), config.C_WARN)
            self.card_space.set_sub("清理已取消 · 已释放部分空间")
            self._sync_hero()
            return
        msg = f"清理完成！已释放 {fmt_size(freed)}（删除 {deleted} 个文件）。"
        if skipped:
            msg += f"  {skipped} 个文件因权限不足被跳过（建议以管理员身份运行）。"
        self._set_status(msg, config.C_SUCCESS)
        self.card_count.set_value("已清理", config.C_SUCCESS)
        self.card_space.set_value(fmt_size(freed), config.C_SUCCESS)
        self.card_space.set_sub(f"已清理 {deleted} 个文件 · 释放 {fmt_size(freed)}")
        self._sync_hero()
        self.start_scan()

    def _set_controls(self, enabled):
        state = "normal" if enabled else "disabled"
        for b in (self.btn_scan, self.btn_clean, self.btn_all, self.btn_none,
                  self.btn_theme, self.btn_exit, self.btn_settings):
            b.configure(state=state)
        # v4.3.0：忙时一并禁用搜索框。否则扫描中输入会触发 _apply_visible_rules，
        # 把欢迎层盖到骨架屏/卡片上，扫完后列表还藏在欢迎层后面（必现 bug）。
        try:
            self.search_entry.configure(state=state)
        except Exception:
            pass
        # v2.6：取消按钮逻辑相反 —— 扫描/清理进行中可用，空闲时禁用
        try:
            self.btn_cancel.configure(state="normal" if not enabled else "disabled")
        except Exception:
            pass

    def _request_cancel(self):
        """v2.6：请求取消当前扫描/清理（协作式，最快在下一个检查点生效）。"""
        if not (self.scanning or self.cleaning):
            return
        if self._cancel_requested:
            return
        self._cancel_requested = True
        self._cancel_event.set()
        try:
            self.btn_cancel.configure(state="disabled")
        except Exception:
            pass
        self._set_status("正在取消，请稍候…", config.C_WARN)

    def _open_settings(self):
        """打开设置对话框；已打开则置顶聚焦。"""
        dlg = self._settings_dlg
        if dlg is not None:
            try:
                if dlg.winfo_exists():
                    dlg.deiconify()
                    dlg.lift()
                    dlg.focus_force()
                    return
            except Exception:
                pass
        self._settings_dlg = SettingsDialog(self, self.cfg)
