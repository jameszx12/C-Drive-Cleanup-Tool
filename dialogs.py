# -*- coding: utf-8 -*-
"""C盘垃圾清理工具 v4.0 · 详情对话框（提取共享基类，消除 ~400 行重复）。

设计：
  - _BaseDetailDialog：通用面板头部 / 搜索 / 操作栏 / 滚动列表 / 分页脚
  - FolderDetailDialog：每个文件夹一行（应用名 + 类型徽章 + 大小）
  - PackageDetailDialog：每个来源可折叠卡片（含安装包列表）
  - SettingsDialog：现代分组设置（主题切换 / 回收站模式 / 日志路径）

v4.0：字号全部改走 theme.FS 令牌；卡片改用 make_card（自绘描边内缩）。
"""
import os
import tkinter as tk
import customtkinter as ctk

import config
import theme as T
from config import CONFIG_DIR, save_config
from widgets import (make_card, make_glass_card, bind_hover, bind_border_hover, fnt, mono_fnt,
                     num_fnt, _mix_color, fmt_size, glass_btn, ui_icon,
                     make_badge, ghost_icon_btn, _set_hand_cursor,
                     SegmentedControl, Toggle)
from engine import open_in_explorer
from rules import TYPE_COLORS
from glass import apply_window_backdrop, style_titlebar


def _fit_geometry(win, w, h, margin=40):
    """返回适配屏幕的居中几何串 ``WxH+X+Y``。

    CTk 的 ``geometry`` 接收的是**逻辑单位**，会按 DPI 缩放成物理像素；
    这里按缩放系数预估物理尺寸，确保对话框不会超出屏幕可用区域。
    """
    try:
        f = max(0.7, min(2.5, ctk.ScalingTracker.get_window_scaling(win)))
    except Exception:
        f = 1.0
    try:
        sw, sh = win.winfo_screenwidth(), win.winfo_screenheight()
    except Exception:
        sw, sh = 1920, 1080
    pw, ph = int(w * f), int(h * f)
    # 超出屏幕则按比例收缩（并以逻辑单位回算）
    if pw > sw - margin:
        w = int((sw - margin) / f)
    if ph > sh - margin:
        h = int((sh - margin) / f)
    x = max(0, (sw - int(w * f)) // 2)
    y = max(0, (sh - int(h * f)) // 2 - 20)
    return f"{w}x{h}+{x}+{y}"


def _apply_app_icon(win):
    """给对话框套上应用图标（否则标题栏显示 Tk 的羽毛图标）。"""
    try:
        import sys as _sys
        base = getattr(_sys, "_MEIPASS",
                       os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        ico = os.path.join(base, "app_icon.ico")
        if os.path.isfile(ico):
            win.iconbitmap(ico)
    except Exception:
        pass


class _BaseDetailDialog(ctk.CTkToplevel):
    """详情对话框通用基类：头部 + 搜索 + 操作栏 + 列表 + 分页脚。

    子类需重写：
      TITLE / SUBTITLE / ICON_KEY  —— 头部
      _load_data()                  —— 准备 all_items / filtered
      _apply_filter()               —— 搜索过滤（默认按 all/filtered 全匹配）
      _render_item(path, item)      —— 渲染单条
      _on_close_extra()             —— 关闭时额外保存（如 _selected_*）
    """

    PAGE_SIZE = 50
    BATCH = 8

    def __init__(self, parent, rule):
        super().__init__(parent)
        self.transient(parent)
        _apply_app_icon(self)

        self.rule = rule
        self.all_items = []
        self.filtered = []
        self.current_page = 0
        self._render_job = None
        # 路径换行宽度自适应
        self._wrap_labels = []
        self._search_var = tk.StringVar()
        self._filter_job = None  # 搜索防抖：每敲一字全量重建太卡，合并180ms

        self._apply_backdrop()
        self._build_shell()
        self._load_data(rule)
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.bind("<Escape>", lambda _e: self._on_close())
        self.bind("<Configure>", self._on_win_configure, add="+")
        self.after(150, self._focus_search)

    def _apply_backdrop(self):
        """对话框窗口：同主窗口的玻璃边框 + 同色标题栏。

        内容层保持不透明（C_BG），四周留 8px 玻璃缝隙；这样既保留
        Acrylic 的悬浮感，又不会让列表行圆角在透明底上产生边缘伪影。
        """
        active = False
        try:
            gm = getattr(self.master, "glass_mode", True)
            active = bool(apply_window_backdrop(self, config.C_BG, gm))
        except Exception:
            active = False
        self._glass_active = active
        self._gutter = 0
        try:
            style_titlebar(self, config.CURRENT_THEME, bg=config.C_BG,
                           text=config.C_TEXT_2, border=config.C_BG)
            self.after(160, lambda: style_titlebar(
                self, config.CURRENT_THEME, bg=config.C_BG,
                text=config.C_TEXT_2, border=config.C_BG))
        except Exception:
            pass
        if not active:
            try:
                self.configure(fg_color=config.C_BG)
            except Exception:
                pass

    def _focus_search(self):
        try:
            self.search_entry.focus_set()
        except Exception:
            pass

    def _on_win_configure(self, event):
        """窗口宽度变化时，更新所有路径标签的 wraplength。"""
        if event.widget is not self:
            return
        wrap = max(300, event.width - 130)
        for lbl in self._wrap_labels:
            try:
                lbl.configure(wraplength=wrap)
            except Exception:
                pass

    # ===== 子类需重写的常量 =====
    TITLE = "详情"
    SUBTITLE = ""
    ICON_KEY = "folder"
    SEARCH_PLACEHOLDER = "搜索…"

    def _build_shell(self):
        # 全幅内容层：无透明缝隙/外框描边（避免窗口四周的阴影感）
        self.content = ctk.CTkFrame(self, fg_color=config.C_BG,
                                    corner_radius=0)
        self.content.pack(fill="both", expand=True)
        self.content.lift()
        self._build_header()
        self._build_search_bar()
        self._build_action_bar()
        self._build_list()
        self._build_footer()

    def _build_header(self):
        """页头（FlClash 风格）：图标磁贴 + 24pt 标题/副标题（左），总量统计（右）。"""
        header = ctk.CTkFrame(self.content, fg_color="transparent", height=72)
        header.pack(fill="x", padx=T.SP.XL, pady=(T.SP.MD, 0))
        header.pack_propagate(False)

        title_box = ctk.CTkFrame(header, fg_color="transparent")
        title_box.pack(side="left", fill="y")
        tile = ctk.CTkLabel(
            title_box, text="", width=40, height=40, corner_radius=T.R.MD,
            fg_color=config.C_PRIMARY_SOFT)
        tile.pack(side="left", padx=(0, T.SP.MD), pady=(10, 0))
        img = ui_icon(self.ICON_KEY, 22, tint="accent")
        if img is not None:
            tile.configure(image=img)

        col = ctk.CTkFrame(title_box, fg_color="transparent")
        col.pack(side="left", pady=(8, 0))
        ctk.CTkLabel(col, text=self.TITLE, font=fnt(T.FS.H1, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(anchor="w")
        if self.SUBTITLE:
            ctk.CTkLabel(col, text=self.SUBTITLE, font=fnt(T.FS.CAPTION),
                         text_color=config.C_TEXT_3, anchor="w").pack(anchor="w")

        self.stat_label = ctk.CTkLabel(
            header, text="", font=num_fnt(T.FS.H3, "bold"),
            text_color=config.C_SUCCESS, anchor="e")
        self.stat_label.pack(side="right", pady=(10, 0))

    def _build_search_bar(self):
        """搜索行：胶囊输入 + 清除按钮（不再单独占一张卡片）。"""
        search_bar = ctk.CTkFrame(self.content, fg_color="transparent",
                                  height=44)
        search_bar.pack(fill="x", padx=T.SP.XL, pady=(T.SP.XS, T.SP.XXS))
        search_bar.pack_propagate(False)
        sbox = ctk.CTkFrame(search_bar, fg_color=config.C_INPUT,
                            corner_radius=T.R.PILL, height=40)
        sbox.pack(side="left", fill="x", expand=True)
        sbox.pack_propagate(False)
        s_icon = ui_icon("search", 20)
        if s_icon is not None:
            ctk.CTkLabel(sbox, text="", image=s_icon, width=20).pack(
                side="left", padx=(T.SP.MD, 2))
        self._search_var.trace_add("write", lambda *_: self._schedule_filter())
        # 不传 textvariable：CTkEntry 的占位符只在「无 textvariable」时生效
        self.search_entry = ctk.CTkEntry(
            sbox, placeholder_text=self.SEARCH_PLACEHOLDER,
            font=fnt(T.FS.BODY_S), height=38,
            fg_color="transparent", border_width=0,
            text_color=config.C_TEXT, corner_radius=0,
            placeholder_text_color=config.C_TEXT_4)
        self.search_entry.bind(
            "<KeyRelease>",
            lambda _e: self._search_var.set(self.search_entry.get()), add="+")
        self.search_entry.pack(side="left", fill="both", expand=True,
                               padx=(2, T.SP.MD))

        def _clear():
            try:
                self.search_entry.delete(0, "end")
            except Exception:
                pass
            self._search_var.set("")

        glass_btn(search_bar, "清除", command=_clear,
                  accent=config.C_TEXT_4, kind="sm", variant="ghost",
                  width=64, height=30).pack(side="left", padx=(T.SP.SM, 0))

    def _build_action_bar(self):
        """操作行：全选 / 反选 + 已选统计（ghost 小按钮）。"""
        self.action_bar = ctk.CTkFrame(self.content, fg_color="transparent",
                                       height=34)
        self.action_bar.pack(fill="x", padx=T.SP.LG, pady=(0, T.SP.XS))
        self.action_bar.pack_propagate(False)
        self.select_all_btn = glass_btn(
            self.action_bar, "全选", command=lambda: self._set_all_filtered(True),
            accent=config.C_PRIMARY, kind="sm", variant="ghost",
            width=72, height=28, icon="sel_all_off", icon_size=20)
        self.select_all_btn.pack(side="left")
        self.invert_btn = glass_btn(
            self.action_bar, "反选", command=self._invert_filtered,
            accent=config.C_TEXT_3, kind="sm", variant="ghost",
            width=72, height=28, icon="invert", icon_size=20)
        self.invert_btn.pack(side="left", padx=(T.SP.XS, 0))
        self.sel_label = ctk.CTkLabel(
            self.action_bar, text="", font=fnt(T.FS.BODY_S),
            text_color=config.C_TEXT_3, anchor="e")
        self.sel_label.pack(side="right", padx=(0, 2))

    def _build_list(self):
        """列表区固定不透明底色：行卡片圆角不会在透明窗口下出现伪影。"""
        self.list_frame = ctk.CTkScrollableFrame(
            self.content, fg_color=config.C_BG, corner_radius=0,
            scrollbar_button_color=config.C_BG,
            scrollbar_button_hover_color=config.C_RIM)
        self.list_frame.pack(fill="both", expand=True, padx=T.SP.MD,
                             pady=(T.SP.XS, 0))

    def _build_footer(self):
        """页脚：极简翻页 + 总量 + 关闭（顶部发丝线分隔）。"""
        footer = ctk.CTkFrame(self.content, fg_color="transparent", height=52)
        footer.pack(fill="x", padx=T.SP.LG, pady=(0, T.SP.SM))
        footer.pack_propagate(False)
        ctk.CTkFrame(footer, fg_color=config.C_HAIRLINE, height=1).place(
            relx=0, rely=0, relwidth=1)

        self.prev_btn = glass_btn(
            footer, "", command=self._prev_page, kind="icon", variant="ghost",
            width=32, height=32, icon="prev", icon_size=20)
        self.prev_btn.pack(side="left", padx=(0, T.SP.XS), pady=T.SP.SM)
        self.next_btn = glass_btn(
            footer, "", command=self._next_page, kind="icon", variant="ghost",
            width=32, height=32, icon="next", icon_size=20)
        self.next_btn.pack(side="left", pady=T.SP.SM)
        self.page_label = ctk.CTkLabel(
            footer, text="", font=fnt(T.FS.BODY_S), text_color=config.C_TEXT_3)
        self.page_label.pack(side="left", padx=T.SP.MD, pady=T.SP.SM)
        self.total_size_label = ctk.CTkLabel(
            footer, text="", font=fnt(T.FS.BODY_S), text_color=config.C_TEXT_3)
        self.total_size_label.pack(side="right", padx=T.SP.MD, pady=T.SP.SM)
        self.close_btn = glass_btn(
            footer, "关闭", command=self._on_close,
            accent=config.C_PRIMARY, kind="md", variant="solid",
            width=88, height=34)
        self.close_btn.pack(side="right", padx=(T.SP.SM, 0), pady=T.SP.SM)

    # ===== 数据加载/过滤/渲染（子类重写） =====
    def _load_data(self, rule):
        """子类实现：从 rule 准备 all_items。"""
        self.all_items = []
        self._apply_filter()

    def _schedule_filter(self, *_):
        """搜索防抖：连续输入时只在停顿 180ms 后过滤重建一次。"""
        try:
            if self._filter_job is not None:
                self.after_cancel(self._filter_job)
        except Exception:
            pass
        try:
            self._filter_job = self.after(180, self._do_filter)
        except Exception:
            self._do_filter()

    def _do_filter(self):
        self._filter_job = None
        try:
            if not self.winfo_exists():
                return
            self._apply_filter()
        except Exception:
            pass

    def _apply_filter(self):
        """默认实现：按关键字做大小写不敏感匹配，子类可重写。"""
        kw = self._search_var.get().strip().lower()
        if not kw:
            self.filtered = self.all_items
        else:
            self.filtered = [(p, it) for p, it in self.all_items
                             if self._match_filter(kw, p, it)]
        self.current_page = 0
        self._render_page()

    def _match_filter(self, kw, path, item):
        """默认匹配：路径 + 应用名 + 类型。"""
        return (kw in path.lower()
                or kw in item.get("app", "").lower()
                or any(kw in t.lower() for t in item.get("types", set())))

    def _render_page(self):
        if self._render_job is not None:
            try:
                self.after_cancel(self._render_job)
            except Exception:
                pass
            self._render_job = None

        for w in self.list_frame.winfo_children():
            w.destroy()
        self._wrap_labels = []

        total = len(self.filtered)
        total_pages = max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        self.current_page = max(0, min(self.current_page, total_pages - 1))

        start = self.current_page * self.PAGE_SIZE
        end = min(start + self.PAGE_SIZE, total)

        self.page_label.configure(
            text=f"第 {self.current_page + 1} / {total_pages} 页  ·  当前显示 {start + 1}-{end} / {total}"
            if total else "无数据")
        self.prev_btn.configure(state="normal" if self.current_page > 0 else "disabled")
        self.next_btn.configure(state="normal" if self.current_page < total_pages - 1 else "disabled")

        page_total_size = sum(it.get("size", 0) for _, it in self.filtered[start:end])
        self.total_size_label.configure(text=f"本页合计 {fmt_size(page_total_size)}")

        if total == 0:
            self._show_empty()
            return
        self._render_batch(self.filtered[start:end], 0)
        self._update_sel_label()

    def _show_empty(self):
        ctk.CTkLabel(self.list_frame, text=self._empty_text(),
                     font=fnt(T.FS.BODY), text_color=config.C_TEXT_DIM).pack(pady=60)
        self._update_sel_label()

    def _empty_text(self):
        return "没有匹配的项，试试更换关键字或清除筛选。"

    def _render_batch(self, items, index):
        if index >= len(items):
            self._render_job = None
            return
        end = min(index + self.BATCH, len(items))
        for i in range(index, end):
            self._render_item(*items[i])
        self._render_job = self.after(10, lambda: self._render_batch(items, end))

    def _render_item(self, path, item):
        raise NotImplementedError

    def _set_all_filtered(self, checked):
        """子类实现：对当前过滤项全选/反选。"""
        for path, _ in self.filtered:
            var = self._get_item_var(path)
            if var is not None:
                var.set(checked)
        self._update_sel_label()

    def _invert_filtered(self):
        for path, _ in self.filtered:
            var = self._get_item_var(path)
            if var is not None:
                var.set(not var.get())
        self._update_sel_label()

    def _get_item_var(self, path):
        """子类提供每个条目对应的 BooleanVar。"""
        return None

    def _update_sel_label(self):
        """子类按需重写。"""
        self.sel_label.configure(text="")

    def _prev_page(self):
        if self.current_page > 0:
            self.current_page -= 1
            self._render_page()

    def _next_page(self):
        total = len(self.filtered)
        total_pages = max(1, (total + self.PAGE_SIZE - 1) // self.PAGE_SIZE)
        if self.current_page < total_pages - 1:
            self.current_page += 1
            self._render_page()

    def _on_close_extra(self):
        """子类关闭时保存选择状态。"""

    def _on_close(self):
        self._on_close_extra()
        for attr in ("_render_job", "_filter_job"):
            if getattr(self, attr, None) is not None:
                try:
                    self.after_cancel(getattr(self, attr))
                except Exception:
                    pass
                setattr(self, attr, None)
        cb = getattr(self, "_on_selection_changed", None)
        if cb is not None:
            try:
                cb()
            except Exception:
                pass
        cb = getattr(self, "_on_closed_callback", None)
        if cb is not None:
            try:
                cb()
            except Exception:
                pass
        self.destroy()


# ---------- 文件夹归属详情 ----------
class FolderDetailDialog(_BaseDetailDialog):
    TITLE = "文件夹归属详情"
    SUBTITLE = "展示每个待清理文件夹所属的软件及垃圾类型分类，便于确认后再清理"
    ICON_KEY = "folder"
    SEARCH_PLACEHOLDER = "按软件名 / 路径 / 垃圾类型筛选（如 Chrome、cache、日志）"

    def __init__(self, parent, rule):
        self._folder_vars = {}
        super().__init__(parent, rule)
        self.geometry(_fit_geometry(self, 1120, 720))
        self.minsize(940, 640)
        self.title("第三方深度清理 · 文件夹归属")

    def _load_data(self, rule):
        folders = rule.get("_deep_folders", {})
        self.all_items = sorted(folders.items(), key=lambda p: p[1]["size"], reverse=True)
        total_count = len(self.all_items)
        total_size = sum(it["size"] for _, it in self.all_items)
        prev_sel = rule.get("_selected_folders")
        for path, _ in self.all_items:
            default = (prev_sel is None) or (path in prev_sel)
            self._folder_vars[path] = tk.BooleanVar(value=bool(default))
        if total_count == 0:
            self.stat_label.configure(text="无数据", text_color=config.C_TEXT_DIM)
            self._show_empty()
            return
        self.stat_label.configure(
            text=f"共 {total_count} 个文件夹 · 合计 {fmt_size(total_size)}",
            text_color=config.C_SUCCESS)
        self._apply_filter()

    def _empty_text(self):
        return "本次扫描没有发现可清理的第三方应用文件夹。"

    def _render_item(self, path, item):
        card = make_card(self.list_frame, fg=config.C_CARD, radius=T.R.XL,
                         border=config.C_CARD)
        card.pack(fill="x", padx=8, pady=7)
        bind_border_hover(card)

        top = ctk.CTkFrame(card, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(14, 6))

        var = self._folder_vars.get(path) or tk.BooleanVar(value=True)
        self._folder_vars[path] = var
        cb = ctk.CTkCheckBox(
            top, text="", variable=var, onvalue=True, offvalue=False,
            width=22, checkbox_width=20, checkbox_height=20,
            fg_color=config.C_PRIMARY, hover_color=config.C_PRIMARY_HOV,
            corner_radius=T.R.XS, border_width=2, border_color=config.C_RIM,
            command=lambda: self._update_sel_label())
        cb.pack(side="left", padx=(0, 12))

        ctk.CTkLabel(top, text=item["app"], font=fnt(T.FS.H3, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(
            side="left", padx=(0, 10))

        for t in sorted(item.get("types", set())):
            color = TYPE_COLORS.get(t, config.C_TEXT_3)
            make_badge(top, t, color, height=20, font_size=T.FS.MICRO,
                       padx=8, bg=config.C_CARD).pack(side="left", padx=(0, 6))

        ghost_icon_btn(top, "folder", lambda p=path: open_in_explorer(p),
                       size=20, width=26, height=24
                       ).pack(side="right", padx=(4, 0))

        ctk.CTkLabel(top, text=fmt_size(item["size"]),
                     font=num_fnt(T.FS.NUM, "bold"), text_color=config.C_TEXT,
                     anchor="e").pack(side="right", padx=(8, 0))
        ctk.CTkLabel(top, text=f"{item['count']:,} 个文件",
                     font=fnt(T.FS.CAPTION), text_color=config.C_TEXT_3,
                     anchor="e").pack(side="right", padx=10)

        path_label = ctk.CTkLabel(card, text=path, font=mono_fnt(T.FS.MICRO),
                                  text_color=config.C_TEXT_4, anchor="w",
                                  wraplength=max(300, self.winfo_width() - 130))
        path_label.pack(fill="x", padx=18, pady=(0, 12))
        self._wrap_labels.append(path_label)

    def _get_item_var(self, path):
        return self._folder_vars.get(path)

    def _update_sel_label(self):
        sel_count = sum(1 for v in self._folder_vars.values() if v.get())
        total = len(self._folder_vars)
        sel_size = sum(it["size"] for p, it in self.all_items
                       if self._folder_vars.get(p) and self._folder_vars[p].get())
        if total == 0:
            self.sel_label.configure(text="", text_color=config.C_TEXT_DIM)
            return
        self.sel_label.configure(
            text=f"已选 {sel_count}/{total} · {fmt_size(sel_size)}",
            text_color=config.C_SUCCESS if sel_count else config.C_TEXT_DIM)

    def _on_close_extra(self):
        sel = {p for p, v in self._folder_vars.items() if v.get()}
        if self.all_items:
            self.rule["_selected_folders"] = sel


# ---------- 软件更新安装包详情 ----------
class PackageDetailDialog(_BaseDetailDialog):
    TITLE = "软件更新安装包"
    SUBTITLE = "按软件来源分组，点击展开查看每个安装包的文件名 / 版本 / 大小"
    ICON_KEY = "pkg"
    SEARCH_PLACEHOLDER = "按软件名 / 文件名 / 版本筛选（如 Chrome、setup、1.2.3）"
    BATCH = 6

    def __init__(self, parent, rule):
        self._pkg_vars = {}
        self._src_vars = {}  # source_path -> header checkbox var（常驻，全选时直接同步）
        self._expanded = set()
        super().__init__(parent, rule)
        self.geometry(_fit_geometry(self, 1120, 720))
        self.minsize(940, 640)
        self.title("软件更新安装包 · 详情")

    def _build_action_bar(self):
        """PackageDetail 的操作栏：展开/收起 + 全选/反选。"""
        self.action_bar = ctk.CTkFrame(self.content, fg_color="transparent",
                                       height=34)
        self.action_bar.pack(fill="x", padx=T.SP.LG, pady=(0, T.SP.XS))
        self.action_bar.pack_propagate(False)
        self.expand_all_btn = glass_btn(
            self.action_bar, "全部展开", command=self._expand_all,
            accent=config.C_TEXT_3, kind="sm", variant="ghost",
            width=88, height=28, icon="expand", icon_size=20)
        self.expand_all_btn.pack(side="left")
        self.collapse_all_btn = glass_btn(
            self.action_bar, "全部收起", command=self._collapse_all,
            accent=config.C_TEXT_3, kind="sm", variant="ghost",
            width=88, height=28, icon="collapse", icon_size=20)
        self.collapse_all_btn.pack(side="left", padx=(T.SP.XS, 0))
        self.select_all_btn = glass_btn(
            self.action_bar, "全选", command=lambda: self._set_all_filtered(True),
            accent=config.C_PRIMARY, kind="sm", variant="ghost",
            width=68, height=28, icon="sel_all_off", icon_size=20)
        self.select_all_btn.pack(side="left", padx=(T.SP.LG, 0))
        self.invert_btn = glass_btn(
            self.action_bar, "反选", command=self._invert_filtered,
            accent=config.C_TEXT_3, kind="sm", variant="ghost",
            width=68, height=28, icon="invert", icon_size=20)
        self.invert_btn.pack(side="left", padx=(T.SP.XS, 0))
        self.sel_label = ctk.CTkLabel(
            self.action_bar, text="", font=fnt(T.FS.BODY_S),
            text_color=config.C_TEXT_3, anchor="e")
        self.sel_label.pack(side="right", padx=(0, 2))

    def _load_data(self, rule):
        sources = rule.get("_update_sources", {})
        self.all_items = sorted(sources.items(), key=lambda p: p[1]["size"], reverse=True)
        total_count = len(self.all_items)
        total_size = sum(it["size"] for _, it in self.all_items)
        total_pkgs = sum(it["count"] for _, it in self.all_items)
        prev_sel = rule.get("_selected_packages")
        for _, it in self.all_items:
            for pkg in it.get("packages", []):
                default = (prev_sel is None) or (pkg["path"] in prev_sel)
                self._pkg_vars[pkg["path"]] = tk.BooleanVar(value=bool(default))
        for path, it in self.all_items:
            pkgs = it.get("packages", [])
            default = ((prev_sel is None) or
                       (pkgs and all(p["path"] in prev_sel for p in pkgs)))
            self._src_vars[path] = tk.BooleanVar(value=bool(default))
        if total_count == 0:
            self.stat_label.configure(text="无数据", text_color=config.C_TEXT_DIM)
            self._show_empty()
            return
        self.stat_label.configure(
            text=f"{total_count} 个来源 · {total_pkgs} 个安装包 · {fmt_size(total_size)}",
            text_color=config.C_SUCCESS)
        self._apply_filter()

    def _match_filter(self, kw, path, item):
        if (kw in path.lower() or kw in item.get("app", "").lower()):
            return True
        return any(kw in p.get("name", "").lower()
                   or kw in p.get("version", "").lower()
                   for p in item.get("packages", []))

    def _empty_text(self):
        return "本次扫描没有发现软件更新安装包。"

    def _render_item(self, path, item):
        card = make_card(self.list_frame, fg=config.C_CARD, radius=T.R.XL,
                         border=config.C_CARD)
        card.pack(fill="x", padx=8, pady=7)
        bind_border_hover(card)

        header_row = ctk.CTkFrame(card, fg_color="transparent", cursor="hand2")
        header_row.pack(fill="x", padx=18, pady=(14, 6))

        # 表头复选框用常驻 var（而非每次渲染新建），全选/反选时直接同步，
        # 无需整页重建（原来 _render_page 会导致闪烁 + 滚回顶部）。
        src_var = self._src_vars.get(path)
        if src_var is None:
            src_var = tk.BooleanVar(value=self._is_source_all_selected(item))
            self._src_vars[path] = src_var
        src_cb = ctk.CTkCheckBox(
            header_row, text="", variable=src_var, onvalue=True, offvalue=False,
            width=22, checkbox_width=20, checkbox_height=20,
            fg_color=config.C_PRIMARY, hover_color=config.C_PRIMARY_HOV,
            corner_radius=T.R.XS, border_width=2, border_color=config.C_RIM,
            command=lambda it=item, v=src_var: self._toggle_source(it, v))
        src_cb.pack(side="left", padx=(0, 8))

        expanded = path in self._expanded
        toggle = ctk.CTkLabel(
            header_row, text="", width=20,
            image=ui_icon("collapse" if expanded else "expand", 20))
        toggle.pack(side="left", padx=(0, 6))
        toggled = path in self._expanded
        app_lbl = ctk.CTkLabel(header_row, text=item["app"],
                               font=fnt(T.FS.H3, "bold"),
                               text_color=config.C_TEXT, anchor="w")
        app_lbl.pack(side="left", padx=(0, 10))
        cnt_lbl = ctk.CTkLabel(header_row, text=f"{item['count']} 个安装包",
                               font=fnt(T.FS.CAPTION),
                               text_color=config.C_TEXT_3, anchor="w")
        cnt_lbl.pack(side="left", padx=(0, 10))
        ghost_icon_btn(header_row, "folder", lambda p=path: open_in_explorer(p),
                       size=20, width=26, height=24
                       ).pack(side="right", padx=(4, 0))
        size_lbl = ctk.CTkLabel(header_row, text=fmt_size(item["size"]),
                                font=num_fnt(T.FS.NUM, "bold"),
                                text_color=config.C_TEXT, anchor="e")
        size_lbl.pack(side="right")

        body = ctk.CTkFrame(card, fg_color="transparent")
        path_label = ctk.CTkLabel(card, text=path, font=mono_fnt(T.FS.MICRO),
                                  text_color=config.C_TEXT_4, anchor="w",
                                  wraplength=max(300, self.winfo_width() - 130))
        path_label.pack(fill="x", padx=18, pady=(0, 10))
        self._wrap_labels.append(path_label)

        for pkg in sorted(item.get("packages", []), key=lambda p: p["size"], reverse=True):
            row = ctk.CTkFrame(body, fg_color=config.C_INPUT,
                               corner_radius=T.R.MD, border_width=0)
            row.pack(fill="x", padx=6, pady=3)
            pvar = self._pkg_vars.get(pkg["path"]) or tk.BooleanVar(value=True)
            self._pkg_vars[pkg["path"]] = pvar
            pcb = ctk.CTkCheckBox(
                row, text="", variable=pvar, onvalue=True, offvalue=False,
                width=20, checkbox_width=18, checkbox_height=18,
                fg_color=config.C_PRIMARY, hover_color=config.C_PRIMARY_HOV,
                corner_radius=T.R.XS, border_width=2, border_color=config.C_RIM,
                command=lambda it=item, v=src_var: self._sync_source_var(it, v))
            pcb.pack(side="left", padx=(12, 8), pady=7)
            ctk.CTkLabel(row, text=pkg["name"], font=fnt(T.FS.BODY_S),
                         text_color=config.C_TEXT_2, anchor="w").pack(
                side="left", padx=(0, 8))
            ver_color = (config.C_PRIMARY if pkg["version"] != "—"
                         else config.C_TEXT_4)
            make_badge(row, f"v {pkg['version']}", ver_color, height=20,
                       font_size=T.FS.MICRO, padx=8, bg=config.C_INPUT
                       ).pack(side="left", padx=(0, 6))
            make_badge(row, pkg["ext"].lstrip(".").upper(), config.C_TEXT_3,
                       height=20, font_size=T.FS.MICRO, padx=7,
                       bg=config.C_INPUT).pack(side="left", padx=(0, 6))
            ghost_icon_btn(row, "folder",
                           lambda p=pkg["path"]: open_in_explorer(p),
                           size=20, width=26, height=22
                           ).pack(side="right", padx=(8, 4), pady=3)
            ctk.CTkLabel(row, text=fmt_size(pkg["size"]),
                         font=num_fnt(T.FS.BODY_S, "bold"),
                         text_color=config.C_TEXT_2,
                         anchor="e").pack(side="right", padx=(0, 4))

        def toggle_expand(_e=None):
            if path in self._expanded:
                self._expanded.discard(path)
                body.pack_forget()
                toggle.configure(image=ui_icon("expand", 20))
            else:
                self._expanded.add(path)
                body.pack(fill="x", padx=14, pady=(0, 10), after=path_label)
                toggle.configure(image=ui_icon("collapse", 20))

        if toggled:
            self._expanded.discard(path)
            toggle_expand()

        # CTk 6 的 CTkFrame/CTkLabel.bind 已经代理到内部 canvas，
        # 若再显式对 _canvas.bind 一次，同一次点击会执行两次
        # （展开后立刻收起，表现为「点了没反应」）。
        # 因此 header 只通过 w.bind 绑定一次；标题/数量/大小等子控件
        # 也要绑定，否则点击文字区域（占满 header 绝大部分）不会展开。
        for w in (header_row, toggle, app_lbl, cnt_lbl, size_lbl):
            w.bind("<Button-1>", toggle_expand)
            _set_hand_cursor(w)
        # 展开后的空白区域点击可收起（子行/按钮有自己的事件，不会冒泡到这里）
        try:
            body.bind("<Button-1>", toggle_expand)
        except Exception:
            pass

        if path in self._expanded:
            body.pack(fill="x", padx=14, pady=(0, 10), after=path_label)
            toggle.configure(text="▼")

    def _is_source_all_selected(self, item):
        pkgs = item.get("packages", [])
        if not pkgs:
            return False
        return all(self._pkg_vars.get(p["path"]) and self._pkg_vars[p["path"]].get()
                   for p in pkgs)

    def _toggle_source(self, item, src_var):
        val = src_var.get()
        for p in item.get("packages", []):
            v = self._pkg_vars.get(p["path"])
            if v is not None:
                v.set(val)
        self._update_sel_label()

    def _sync_source_var(self, item, src_var):
        src_var.set(self._is_source_all_selected(item))
        self._update_sel_label()

    def _set_all_filtered(self, checked):
        for path, it in self.filtered:
            for p in it.get("packages", []):
                v = self._pkg_vars.get(p["path"])
                if v is not None:
                    v.set(checked)
            sv = self._src_vars.get(path)
            if sv is not None:
                sv.set(checked)
        self._update_sel_label()

    def _invert_filtered(self):
        for path, it in self.filtered:
            for p in it.get("packages", []):
                v = self._pkg_vars.get(p["path"])
                if v is not None:
                    v.set(not v.get())
            sv = self._src_vars.get(path)
            if sv is not None:
                sv.set(self._is_source_all_selected(it))
        self._update_sel_label()

    def _update_sel_label(self):
        sel_count = sum(1 for v in self._pkg_vars.values() if v.get())
        total = len(self._pkg_vars)
        sel_size = 0
        for _, it in self.all_items:
            for p in it.get("packages", []):
                v = self._pkg_vars.get(p["path"])
                if v and v.get():
                    sel_size += p["size"]
        if total == 0:
            self.sel_label.configure(text="", text_color=config.C_TEXT_DIM)
            return
        self.sel_label.configure(
            text=f"已选 {sel_count}/{total} · {fmt_size(sel_size)}",
            text_color=config.C_SUCCESS if sel_count else config.C_TEXT_DIM)

    def _expand_all(self):
        start = self.current_page * self.PAGE_SIZE
        end = min(start + self.PAGE_SIZE, len(self.filtered))
        for path, _ in self.filtered[start:end]:
            self._expanded.add(path)
        self._render_page()

    def _collapse_all(self):
        self._expanded.clear()
        self._render_page()

    def _on_close_extra(self):
        sel = {p for p, v in self._pkg_vars.items() if v.get()}
        if self._pkg_vars:
            self.rule["_selected_packages"] = sel


# ---------- 设置对话框（v4.4 极简分组卡片） ----------
class SettingsDialog(ctk.CTkToplevel):
    """设置：界面主题 / 删除到回收站 / 窗口毛玻璃 / 日志与配置目录。

    v4.4：与详情对话框统一 chrome（玻璃缝隙 + 同色标题栏 + 无卡片头）；
    设置项改为无边框分组卡片 + iOS 开关，并补回「窗口毛玻璃」开关。
    """

    def __init__(self, parent, cfg):
        super().__init__(parent)
        self.title("设置")
        _apply_app_icon(self)
        self.geometry(_fit_geometry(self, 560, 600))
        self.resizable(False, False)
        self.transient(parent)
        self.cfg = cfg

        # 窗口背景与标题栏（跟随主窗口毛玻璃开关）
        active = False
        try:
            gm = getattr(parent, "glass_mode", True)
            active = bool(apply_window_backdrop(self, config.C_BG, gm))
        except Exception:
            active = False
        self._glass_active = active
        self._gutter = 0
        try:
            style_titlebar(self, config.CURRENT_THEME, bg=config.C_BG,
                           text=config.C_TEXT_2, border=config.C_BG)
            self.after(160, lambda: style_titlebar(
                self, config.CURRENT_THEME, bg=config.C_BG,
                text=config.C_TEXT_2, border=config.C_BG))
        except Exception:
            pass
        if not active:
            try:
                self.configure(fg_color=config.C_BG)
            except Exception:
                pass

        self.content = ctk.CTkFrame(self, fg_color=config.C_BG,
                                    corner_radius=0)
        self.content.pack(fill="both", expand=True)
        self.content.lift()

        # 页头（FlClash 风格：无卡片底 + 24pt 标题）
        header = ctk.CTkFrame(self.content, fg_color="transparent", height=72)
        header.pack(fill="x", padx=T.SP.XL, pady=(T.SP.MD, 0))
        header.pack_propagate(False)
        tile = ctk.CTkLabel(header, text="", width=40, height=40,
                            corner_radius=T.R.MD,
                            fg_color=config.C_PRIMARY_SOFT)
        tile.pack(side="left", padx=(0, T.SP.MD), pady=(10, 0))
        img = ui_icon("settings", 22, tint="accent")
        if img is not None:
            tile.configure(image=img)
        col = ctk.CTkFrame(header, fg_color="transparent")
        col.pack(side="left", pady=(8, 0))
        ctk.CTkLabel(col, text="设置", font=fnt(T.FS.H1, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(anchor="w")
        ctk.CTkLabel(col, text="外观 / 清理行为 / 日志", font=fnt(T.FS.CAPTION),
                     text_color=config.C_TEXT_3, anchor="w").pack(anchor="w")

        # 选项区（可滚动，内容多也不会被裁剪）
        self._scroll = ctk.CTkScrollableFrame(
            self.content, fg_color="transparent", corner_radius=0,
            scrollbar_button_color=config.C_BG,
            scrollbar_button_hover_color=config.C_RIM)
        self._scroll.pack(fill="both", expand=True, padx=T.SP.SM,
                          pady=(0, T.SP.XS))
        self._cards_host = ctk.CTkFrame(self._scroll, fg_color="transparent")
        self._cards_host.pack(fill="x", expand=True)

        self._build_theme_card()
        self._build_behavior_cards()
        self._build_info_card()

        # 底部按钮（固定）
        footer = ctk.CTkFrame(self.content, fg_color="transparent")
        footer.pack(fill="x", padx=T.SP.LG, pady=(T.SP.SM, T.SP.MD))
        glass_btn(footer, "保存", command=self._save,
                  accent=config.C_PRIMARY, kind="md", variant="solid",
                  width=96).pack(side="right")
        glass_btn(footer, "取消", command=self._close,
                  accent=config.C_TEXT_3, kind="md", variant="ghost",
                  width=88).pack(side="right", padx=(0, T.SP.SM))

        self.protocol("WM_DELETE_WINDOW", self._close)
        self.bind("<Escape>", lambda _e: self._close())

    # ---------- 卡片骨架 ----------
    def _card(self, icon_name, title, subtitle=None):
        """统一卡片：图标 + 标题（+ 说明），FlClash 大圆角分组。"""
        card = make_card(self._cards_host, fg=config.C_CARD, radius=T.R.XL)
        card.pack(fill="x", padx=T.SP.MD, pady=(T.SP.SM, 0))
        head = ctk.CTkFrame(card, fg_color="transparent")
        head.pack(fill="x", padx=18, pady=(15, 10))
        if icon_name:
            icon = ctk.CTkLabel(head, text="", width=32, height=32,
                                corner_radius=T.R.SM,
                                fg_color=config.C_PRIMARY_SOFT)
            icon.pack(side="left", padx=(0, T.SP.MD))
            img = ui_icon(icon_name, 20, tint="accent")
            if img is not None:
                icon.configure(image=img)
        col = ctk.CTkFrame(head, fg_color="transparent")
        col.pack(side="left", fill="x", expand=True)
        ctk.CTkLabel(col, text=title, font=fnt(T.FS.H3, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(anchor="w")
        if subtitle:
            ctk.CTkLabel(col, text=subtitle, font=fnt(T.FS.CAPTION),
                         text_color=config.C_TEXT_3, anchor="w").pack(anchor="w")
        return card

    # ---------- 主题 ----------
    def _build_theme_card(self):
        card = self._card("moon", "界面主题", "深色 / 浅色 / 跟随系统")
        cur = self.cfg.get("theme", "dark")
        self._theme_var = tk.StringVar(value=cur)
        self._theme_seg = SegmentedControl(
            card,
            [("light", "浅色"), ("auto", "跟随系统"), ("dark", "深色")],
            command=self._select_theme, accent=config.C_PRIMARY,
            height=40, width=432)
        self._theme_seg.pack(anchor="w", padx=18, pady=(0, 16))
        try:
            self._theme_seg.set(cur)
        except Exception:
            pass

    def _select_theme(self, val):
        self._theme_var.set(val)

    # ---------- 行为开关 ----------
    def _toggle_card(self, icon_name, title, subtitle, value):
        """标题 + 说明在左，Material 开关在右。返回 (card, BooleanVar)。"""
        card = make_card(self._cards_host, fg=config.C_CARD, radius=T.R.XL)
        card.pack(fill="x", padx=T.SP.MD, pady=(T.SP.SM, 0))
        row = ctk.CTkFrame(card, fg_color="transparent")
        row.pack(fill="x", padx=18, pady=15)
        col = ctk.CTkFrame(row, fg_color="transparent")
        col.pack(side="left", fill="x", expand=True)
        head = ctk.CTkFrame(col, fg_color="transparent")
        head.pack(anchor="w")
        if icon_name:
            icon = ctk.CTkLabel(head, text="", width=32, height=32,
                                corner_radius=T.R.SM,
                                fg_color=config.C_PRIMARY_SOFT)
            icon.pack(side="left", padx=(0, T.SP.MD))
            img = ui_icon(icon_name, 20, tint="accent")
            if img is not None:
                icon.configure(image=img)
        ctk.CTkLabel(head, text=title, font=fnt(T.FS.H3, "bold"),
                     text_color=config.C_TEXT, anchor="w").pack(side="left")
        ctk.CTkLabel(col, text=subtitle, font=fnt(T.FS.CAPTION),
                     text_color=config.C_TEXT_3, anchor="w",
                     justify="left", wraplength=380).pack(
            anchor="w", padx=(44 if icon_name else 0, 0), pady=(4, 0))
        var = tk.BooleanVar(value=bool(value))
        Toggle(row, value=bool(value), bg=config.C_CARD,
               command=lambda v: var.set(bool(v))).pack(side="right",
                                                        padx=(T.SP.MD, 0))
        return card, var

    def _build_behavior_cards(self):
        _, self.recycle_var = self._toggle_card(
            "trash", "删除到回收站",
            "开启后误删可从回收站恢复，但空间需清空回收站后才真正释放。",
            bool(self.cfg.get("recycle_mode")))
        _, self.glass_var = self._toggle_card(
            "half_circle", "窗口毛玻璃",
            "使用系统 Acrylic 在窗口缝隙透出模糊背景；不支持的系统会自动回退纯色。",
            bool(self.cfg.get("glass_mode", True)))

    # ---------- 日志目录 ----------
    def _build_info_card(self):
        card = self._card("safe", "日志与配置目录",
                          "清理失败的明细会记录在 cleaner.log 中，便于排查")
        ctk.CTkLabel(
            card, text=CONFIG_DIR, font=mono_fnt(T.FS.MICRO),
            text_color=config.C_TEXT_3, justify="left", anchor="w"
        ).pack(anchor="w", padx=18, pady=(0, 16))

    def _save(self):
        self.cfg["recycle_mode"] = bool(self.recycle_var.get())
        self.cfg["glass_mode"] = bool(self.glass_var.get())
        new_theme = self._theme_var.get() if hasattr(self, "_theme_var") else None
        if new_theme:
            self.cfg["theme"] = new_theme
        save_config(self.cfg)
        glass_changed = (bool(self.glass_var.get()) !=
                         bool(getattr(self.master, "glass_mode", True)))
        # 先同步到主窗口：即使同时改了主题，apply_theme_pref 重建时也要用新值
        if glass_changed:
            try:
                self.master.glass_mode = bool(self.glass_var.get())
            except Exception:
                pass
        # 主题改动即时生效（apply_theme_pref 会整体重建界面）
        if new_theme and new_theme != getattr(self.master, "theme_pref", new_theme):
            try:
                self.master.apply_theme_pref(new_theme)
            except Exception:
                pass
            self._close()
            return
        if glass_changed:
            self._close()
            try:
                self.master._rebuild_ui()
            except Exception:
                pass
            return
        self._close()

    def _close(self):
        self.destroy()
