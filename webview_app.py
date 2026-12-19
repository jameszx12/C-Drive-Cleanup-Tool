# -*- coding: utf-8 -*-
"""C盘清理工具 v5.0 · 纯净 WebView2 液态玻璃后端桥接（无 Tk / CTk 依赖）。"""
import base64
import ctypes
from ctypes import wintypes
import os
import shutil
import subprocess
import sys
import threading

import webview

from config import (
    CONFIG_DIR,
    VERSION,
    _logger,
    detect_system_theme,
    load_config,
    save_config,
)
from engine import (
    _normcase,
    clean_files,
    filter_files_by_selection,
    scan_rules_parallel,
)
from icons import get_app_icon, resource_dir
from rules import RULE_CAT, build_rules

CATEGORY_ORDER = [
    "system",
    "browser",
    "app",
    "dev",
    "game",
    "media",
    "cloud",
    "driver",
    "deep",
    "update",
]


def _resolve_theme_name(theme_pref):
    if theme_pref == "auto":
        return detect_system_theme()
    return theme_pref if theme_pref in ("light", "dark") else "dark"


def _get_disk_info():
    try:
        total, used, free = shutil.disk_usage("C:\\")
        return {"total": int(total), "used": int(used), "free": int(free)}
    except Exception:
        return {"total": 0, "used": 0, "free": 0}


def _png_bytes_to_data_uri(data):
    if not data:
        return None
    return "data:image/png;base64," + base64.b64encode(data).decode("ascii")


def _load_brand_icon_uri():
    path = os.path.join(resource_dir(), "ui", "brand_40.png")
    try:
        if os.path.isfile(path):
            with open(path, "rb") as f:
                return _png_bytes_to_data_uri(f.read())
    except Exception:
        pass
    return None


def _open_path_safe(path):
    if not path:
        return False
    p = os.path.normpath(path)
    try:
        if os.path.isdir(p):
            subprocess.Popen(["explorer", p])
            return True
        if os.path.isfile(p):
            subprocess.Popen(["explorer", "/select,", p])
            return True
        parent = os.path.dirname(p)
        if parent and os.path.isdir(parent):
            subprocess.Popen(["explorer", parent])
            return True
    except Exception as exc:
        _logger.warning("open_path failed for %s: %s", p, exc)
    return False


def _fmt_size_py(n):
    val = float(n or 0)
    if val <= 0:
        return "0 B"
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if val < 1024 or unit == "TB":
            return f"{val:.0f} {unit}" if (val >= 100 or unit == "B") else f"{val:.1f} {unit}"
        val /= 1024.0
    return f"{val:.1f} TB"


class _MARGINS(ctypes.Structure):
    _fields_ = [
        ("cxLeftWidth", ctypes.c_int),
        ("cxRightWidth", ctypes.c_int),
        ("cyTopHeight", ctypes.c_int),
        ("cyBottomHeight", ctypes.c_int),
    ]


class _ACCENT_POLICY(ctypes.Structure):
    _fields_ = [
        ("AccentState", ctypes.c_int),
        ("AccentFlags", ctypes.c_int),
        ("GradientColor", ctypes.c_uint32),
        ("AnimationId", ctypes.c_int),
    ]


class _WINDOWCOMPOSITIONATTRIBDATA(ctypes.Structure):
    _fields_ = [
        ("Attribute", ctypes.c_int),
        ("Data", ctypes.c_void_p),
        ("SizeOfData", ctypes.c_size_t),
    ]


_WIN_USER32 = None
_WIN_DWMAPI = None


def _get_win_libs():
    """使用独立的 WinDLL 实例，避免修改全局 ctypes.windll.* 的 argtypes 影响 pywebview。"""
    global _WIN_USER32, _WIN_DWMAPI
    if _WIN_USER32 is None:
        u = ctypes.WinDLL("user32")
        u.FindWindowW.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR]
        u.FindWindowW.restype = wintypes.HWND
        u.SetWindowPos.argtypes = [
            wintypes.HWND,
            wintypes.HWND,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            ctypes.c_int,
            wintypes.UINT,
        ]
        u.SetWindowPos.restype = wintypes.BOOL
        u.InvalidateRect.argtypes = [wintypes.HWND, ctypes.c_void_p, wintypes.BOOL]
        u.InvalidateRect.restype = wintypes.BOOL
        try:
            u.SetWindowCompositionAttribute.argtypes = [
                wintypes.HWND,
                ctypes.POINTER(_WINDOWCOMPOSITIONATTRIBDATA),
            ]
            u.SetWindowCompositionAttribute.restype = wintypes.BOOL
        except Exception:
            pass
        _WIN_USER32 = u
    if _WIN_DWMAPI is None:
        d = ctypes.WinDLL("dwmapi")
        d.DwmSetWindowAttribute.argtypes = [
            wintypes.HWND,
            wintypes.DWORD,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        d.DwmSetWindowAttribute.restype = ctypes.c_long
        d.DwmExtendFrameIntoClientArea.argtypes = [
            wintypes.HWND,
            ctypes.POINTER(_MARGINS),
        ]
        d.DwmExtendFrameIntoClientArea.restype = ctypes.c_long
        _WIN_DWMAPI = d
    return _WIN_USER32, _WIN_DWMAPI


def _get_window_hwnd(window=None, window_title=None):
    """优先从 pywebview 原生 WinForms 窗体获取准确 HWND，避免 FindWindowW 误匹配。"""
    try:
        if window is not None:
            native = getattr(window, "native", None)
            if native is not None and not getattr(native, "IsDisposed", False):
                hwnd = int(native.Handle.ToInt64())
                if hwnd:
                    return hwnd
    except Exception:
        pass
    try:
        if window_title and sys.platform == "win32":
            user32, _ = _get_win_libs()
            hwnd = user32.FindWindowW(None, window_title)
            if hwnd:
                return int(hwnd)
    except Exception:
        pass
    return 0


def _ensure_transparent_surface(window, glass_on):
    """确认 WinForms 宿主与 WebView2 的默认背景透明属性未被重置（自动切回 UI 线程）。"""
    try:
        native = getattr(window, "native", None) if window is not None else None
        if native is None or getattr(native, "IsDisposed", False) or not glass_on:
            return

        def _apply():
            try:
                if getattr(native, "IsDisposed", False):
                    return
                browser = getattr(native, "browser", None)
                wv = getattr(browser, "webview", None) if browser is not None else None
                if wv is None or getattr(wv, "IsDisposed", False):
                    return
                from System.Drawing import Color
                if wv.DefaultBackgroundColor != Color.Transparent:
                    wv.DefaultBackgroundColor = Color.Transparent
            except Exception:
                pass

        if getattr(native, "InvokeRequired", False):
            from System import Action
            native.BeginInvoke(Action(_apply))
        else:
            _apply()
    except Exception:
        pass


def _backdrop_code(glass_on, backdrop_type):
    if not glass_on:
        return 1  # DWMSBT_NONE
    b = (backdrop_type or "acrylic").lower()
    if b == "acrylic":
        return 3  # DWMSBT_TRANSIENTWINDOW (blurs real windows behind)
    if b == "mica":
        return 2  # DWMSBT_MAINWINDOW (Win11 Mica desktop tint)
    return 1  # DWMSBT_NONE


def _acrylic_gradient_color(theme_name, glass_transparency):
    """计算 WCA_ACCENT_POLICY 的 ABGR 染色值。

    夜间模式高通透时保持轻度深色烟熏染色（最低 ~10%），把文字对比度交给前端
    卡片底色与文字阴影，避免 DWM + CSS 双层叠加导致窗口闷灰不透。
    """
    try:
        t_val = max(0, min(100, int(glass_transparency)))
    except (TypeError, ValueError):
        t_val = 65
    if theme_name == "dark":
        # t=0 -> 0xC8 (厚重磨砂), t=65 -> 0x45 (标准通透), t=100 -> 0x1A (约10%清澈烟熏)
        alpha = max(0x1A, min(0xC8, int(round(174 * ((1.0 - t_val / 100.0) ** 1.35) + 26))))
    else:
        # t=0 -> 0xC8 (厚重磨砂), t=65 -> 0x2F (标准通透), t=100 -> 0x06 (极透)
        alpha = max(0x06, min(0xC8, int(round(194 * ((1.0 - t_val / 100.0) ** 1.45) + 6))))
    # ABGR 字节序
    rgb = 0x18120B if theme_name == "dark" else 0xFCF8F5
    return (alpha << 24) | rgb


def _set_wca_accent(user32, hwnd, accent_state, accent_flags=0, gradient_color=0):
    accent = _ACCENT_POLICY()
    accent.AccentState = accent_state
    accent.AccentFlags = accent_flags
    accent.GradientColor = gradient_color
    data = _WINDOWCOMPOSITIONATTRIBDATA()
    data.Attribute = 19  # WCA_ACCENT_POLICY
    data.Data = ctypes.cast(ctypes.byref(accent), ctypes.c_void_p)
    data.SizeOfData = ctypes.sizeof(accent)
    return bool(user32.SetWindowCompositionAttribute(hwnd, ctypes.byref(data)))


def _apply_dwm_style(
    window_title,
    theme_name,
    glass_on=True,
    window=None,
    force_refresh=False,
    backdrop_type="acrylic",
    glass_transparency=65,
):
    """为 Windows 10/11 无边框窗口启用/恢复系统 Acrylic / Mica 穿透、圆角与暗/亮模式。"""
    try:
        if sys.platform != "win32":
            return False
        user32, dwmapi = _get_win_libs()

        hwnd = _get_window_hwnd(window=window, window_title=window_title)
        if not hwnd:
            return False

        b_type = (backdrop_type or "acrylic").lower()
        if b_type not in ("acrylic", "mica", "none"):
            b_type = "acrylic"
        backdrop_val = _backdrop_code(glass_on, b_type)
        use_ext_frame = backdrop_val in (2, 3)

        # Ensure WebView2 control stays transparent when a system backdrop is active
        _ensure_transparent_surface(window, use_ext_frame)

        # 1) Dark / Light immersive attribute
        dark = ctypes.c_int(1 if theme_name == "dark" else 0)
        if dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(dark), ctypes.sizeof(dark)) != 0:
            dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(dark), ctypes.sizeof(dark))

        # 2) Win11 rounded corners (DWMWA_WINDOW_CORNER_PREFERENCE = 33, DWMWCP_ROUND = 2)
        corner = ctypes.c_int(2)
        dwmapi.DwmSetWindowAttribute(hwnd, 33, ctypes.byref(corner), ctypes.sizeof(corner))

        # 3) On restore / force_refresh, reset backdrop & margins first so Win11 DWM rebuilds
        #    the composition surface instead of staying on a solid fallback fill.
        if use_ext_frame and force_refresh:
            zero_margins = _MARGINS(0, 0, 0, 0)
            dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(zero_margins))
            none_backdrop = ctypes.c_int(1)  # DWMSBT_NONE
            dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(none_backdrop), ctypes.sizeof(none_backdrop))
            _set_wca_accent(user32, hwnd, 0)

        # 4) Extend DWM glass frame across the entire client area only for translucent backdrops
        margins = _MARGINS(-1, -1, -1, -1) if use_ext_frame else _MARGINS(0, 0, 0, 0)
        dwmapi.DwmExtendFrameIntoClientArea(hwnd, ctypes.byref(margins))

        # 5) Apply backdrop material:
        #    - acrylic: Disable Win11's heavy milky DWMSBT_TRANSIENTWINDOW (3) tint and use
        #      WCA_ACCENT_POLICY (ACCENT_ENABLE_ACRYLICBLURBEHIND=4) with our controllable
        #      low-alpha GradientColor so vivid colors behind actually shine through!
        #    - mica: Use native Win11 DWMSBT_MAINWINDOW (2).
        #    - none / off: Clear both DWM backdrop and WCA accent.
        if not use_ext_frame:
            none_backdrop = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(none_backdrop), ctypes.sizeof(none_backdrop))
            _set_wca_accent(user32, hwnd, 0)
        elif b_type == "acrylic":
            # Use clean Windows ACCENT_ENABLE_BLURBEHIND (3)
            # instead of milky/laggy ACCENT_ENABLE_ACRYLICBLURBEHIND (4), so the
            # sidebar stays crisp and translucent without gray noise fog.
            none_backdrop = ctypes.c_int(1)
            dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(none_backdrop), ctypes.sizeof(none_backdrop))
            wca_ok = _set_wca_accent(user32, hwnd, 3)  # ACCENT_ENABLE_BLURBEHIND
            if not wca_ok:
                backdrop = ctypes.c_int(3)
                dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
        else:  # mica
            _set_wca_accent(user32, hwnd, 0)
            backdrop = ctypes.c_int(2)  # DWMSBT_MAINWINDOW
            hr = dwmapi.DwmSetWindowAttribute(hwnd, 38, ctypes.byref(backdrop), ctypes.sizeof(backdrop))
            if hr != 0:
                _set_wca_accent(user32, hwnd, 3)  # fallback to clean blur

        # 7) Force non-client frame and client area refresh so DWM recomposites immediately
        swp_flags = 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020  # NOSIZE|NOMOVE|NOZORDER|NOACTIVATE|FRAMECHANGED
        user32.SetWindowPos(hwnd, None, 0, 0, 0, 0, swp_flags)
        user32.InvalidateRect(hwnd, None, True)
        if force_refresh:
            native = getattr(window, "native", None) if window is not None else None
            if native is not None and not getattr(native, "IsDisposed", False):
                def _refresh_ui():
                    try:
                        if not getattr(native, "IsDisposed", False):
                            native.Refresh()
                    except Exception:
                        pass
                if getattr(native, "InvokeRequired", False):
                    from System import Action
                    native.BeginInvoke(Action(_refresh_ui))
                else:
                    _refresh_ui()
        return True
    except Exception as exc:
        _logger.debug("_apply_dwm_style failed: %s", exc)
        return False


def _web_ui_dir():
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return os.path.join(base, "web_ui")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "web_ui")


class CleanerApi:
    """暴露给前端 window.pywebview.api 的后端桥接对象。"""

    def __init__(self, window_title="C盘清理工具"):
        self._window_title = window_title
        self._window = None
        self._maximized = False
        self._lock = threading.Lock()
        self._cancel_event = threading.Event()

        self.cfg = load_config()
        self.rules = build_rules()
        self._rule_map = {}
        for r in self.rules:
            r.setdefault("cat", RULE_CAT.get(r["key"], "system"))
            r.setdefault("default_on", r["key"] not in ("deep_apps", "update_packages"))
            r.setdefault("warn", "")
            r["_count"] = 0
            r["_size"] = 0
            r["_files"] = []
            r["_scanned"] = False
            r["_capped"] = False
            r["_selected_folders"] = None
            r["_selected_packages"] = None
            self._rule_map[r["key"]] = r

        self._mode = "idle"
        self._scanning = False
        self._cleaning = False
        self._cancelled = False
        self._progress = 0.0
        self._status_text = "就绪 · 点击开始扫描"
        self._clean_result = {"freed": 0, "deleted": 0, "skipped": 0, "cancelled": False}
        self._worker = None

    def attach_window(self, window):
        self._window = window

    def reapply_dwm(self, force_refresh=False):
        theme_name = _resolve_theme_name(self.cfg.get("theme", "dark"))
        glass_on = bool(self.cfg.get("glass_mode", True))
        backdrop_type = self.cfg.get("backdrop_type", "acrylic")
        glass_transparency = self.cfg.get("glass_transparency", 65)
        return _apply_dwm_style(
            self._window_title,
            theme_name,
            glass_on,
            window=self._window,
            force_refresh=force_refresh,
            backdrop_type=backdrop_type,
            glass_transparency=glass_transparency,
        )

    def preview_backdrop(self, theme_pref=None, glass_mode=None, backdrop_type=None, glass_transparency=None):
        """设置弹窗实时预览透明材质/透明程度，不写入配置文件。"""
        t_pref = theme_pref if theme_pref in ("light", "dark", "auto") else self.cfg.get("theme", "dark")
        theme_name = _resolve_theme_name(t_pref)
        g_on = bool(self.cfg.get("glass_mode", True) if glass_mode is None else glass_mode)
        b_type = backdrop_type if backdrop_type in ("acrylic", "mica", "none") else self.cfg.get("backdrop_type", "acrylic")
        try:
            g_trans = max(0, min(100, int(self.cfg.get("glass_transparency", 65) if glass_transparency is None else glass_transparency)))
        except (TypeError, ValueError):
            g_trans = 65
        _apply_dwm_style(
            self._window_title,
            theme_name,
            g_on,
            window=self._window,
            force_refresh=True,
            backdrop_type=b_type,
            glass_transparency=g_trans,
        )
        return True

    # ---------- Frameless Window Controls ----------
    def window_minimize(self):
        try:
            if self._window:
                self._window.minimize()
        except Exception:
            pass
        return True

    def window_toggle_max(self):
        try:
            if not self._window:
                return False
            is_max = self._maximized
            try:
                native = getattr(self._window, "native", None)
                if native is not None and not getattr(native, "IsDisposed", False):
                    import System.Windows.Forms as WinForms
                    is_max = native.WindowState == WinForms.FormWindowState.Maximized
            except Exception:
                pass
            if is_max:
                self._window.restore()
                self._maximized = False
            else:
                self._window.maximize()
                self._maximized = True
        except Exception:
            pass
        return self._maximized

    def window_close(self):
        try:
            if self._window:
                self._window.destroy()
        except Exception:
            pass
        return True

    def _serialize_rule(self, r):
        return {
            "key": r["key"],
            "name": r["name"],
            "desc": r.get("desc", ""),
            "cat": r.get("cat", "system"),
            "type": r.get("type", "path"),
            "default_on": bool(r.get("default_on", True)),
            "warn": r.get("warn", "") or "",
            "count": int(r.get("_count", 0)),
            "size": int(r.get("_size", 0)),
            "scanned": bool(r.get("_scanned", False)),
            "capped": bool(r.get("_capped", False)),
        }

    def _serialize_categories(self):
        present = {r.get("cat", "system") for r in self.rules}
        out = [c for c in CATEGORY_ORDER if c in present]
        for c in sorted(present):
            if c not in out:
                out.append(c)
        return out

    def get_initial_state(self):
        theme_pref = self.cfg.get("theme", "dark")
        theme_name = _resolve_theme_name(theme_pref)
        with self._lock:
            rules = [self._serialize_rule(r) for r in self.rules]
        return {
            "version": VERSION,
            "theme_pref": theme_pref,
            "theme_name": theme_name,
            "glass_mode": bool(self.cfg.get("glass_mode", True)),
            "glass_transparency": int(self.cfg.get("glass_transparency", 65)),
            "backdrop_type": self.cfg.get("backdrop_type", "acrylic"),
            "recycle_mode": bool(self.cfg.get("recycle_mode", False)),
            "config_dir": CONFIG_DIR,
            "disk": _get_disk_info(),
            "categories": self._serialize_categories(),
            "rules": rules,
            "brand_icon": _load_brand_icon_uri(),
        }

    def get_app_icons(self):
        result = {}
        for r in self.rules:
            key = r["key"]
            if r.get("cat") == "system" or r.get("type") in ("deep", "update"):
                continue
            try:
                png = get_app_icon(key)
                if png:
                    result[key] = _png_bytes_to_data_uri(png)
            except Exception:
                continue
        return result

    def start_scan(self):
        with self._lock:
            if self._scanning or self._cleaning:
                return False
            self._cancel_event.clear()
            self._mode = "scan"
            self._scanning = True
            self._cancelled = False
            self._progress = 0.0
            self._status_text = "正在并行扫描 C 盘垃圾文件…"
            for r in self.rules:
                r["_count"] = 0
                r["_size"] = 0
                r["_files"] = []
                r["_scanned"] = False
                r["_capped"] = False
                r["_selected_folders"] = None
                r["_selected_packages"] = None
                r.pop("_deep_folders", None)
                r.pop("_update_sources", None)

        self._worker = threading.Thread(target=self._scan_worker, daemon=True)
        self._worker.start()
        return True

    def _scan_worker(self):
        total = max(1, len(self.rules))
        done_count = 0

        def _on_done(rule, count, size):
            nonlocal done_count
            with self._lock:
                done_count += 1
                rule["_count"] = int(count)
                rule["_size"] = int(size)
                rule["_scanned"] = True
                self._progress = min(1.0, done_count / total)
                self._status_text = f"正在扫描（{done_count}/{total}）：{rule['name']}"

        try:
            scan_rules_parallel(
                self.rules,
                cancel_check=self._cancel_event.is_set,
                on_rule_done=_on_done,
            )
            cancelled = self._cancel_event.is_set()
            total_files = sum(int(r.get("_count", 0)) for r in self.rules)
            total_size = sum(int(r.get("_size", 0)) for r in self.rules)
            _logger.info(
                "scan finished: files=%d size=%d cancelled=%s",
                total_files, total_size, cancelled,
            )
            with self._lock:
                self._cancelled = cancelled
                self._progress = 0.0 if cancelled else 1.0
                self._status_text = (
                    f"扫描已取消：已发现 {total_files:,} 个文件，约 {_fmt_size_py(total_size)}"
                    if cancelled
                    else f"扫描完成：共 {total_files:,} 个文件，约 {_fmt_size_py(total_size)} 可释放"
                )
        except Exception as exc:
            _logger.exception("scan_worker failed: %s", exc)
            with self._lock:
                self._status_text = f"扫描出错：{exc}"
        finally:
            with self._lock:
                self._scanning = False

    def preview_clean(self, selected_keys):
        keys = set(selected_keys or [])
        rule_count = 0
        file_count = 0
        total_size = 0
        warnings = []
        with self._lock:
            for r in self.rules:
                if r["key"] not in keys:
                    continue
                files = filter_files_by_selection(r, r.get("_files") or [])
                if not files:
                    continue
                rule_count += 1
                file_count += len(files)
                total_size += sum(int(sz) for _, sz in files)
                warn = r.get("warn")
                if warn:
                    warnings.append(f"{r['name']}：{warn}")
        return {
            "rule_count": rule_count,
            "count": file_count,
            "size": total_size,
            "recycle": bool(self.cfg.get("recycle_mode", False)),
            "warnings": warnings,
        }

    def start_clean(self, selected_keys):
        keys = set(selected_keys or [])
        with self._lock:
            if self._scanning or self._cleaning:
                return False
            plan_files = []
            for r in self.rules:
                if r["key"] not in keys:
                    continue
                files = filter_files_by_selection(r, r.get("_files") or [])
                if files:
                    plan_files.extend(files)
            if not plan_files:
                return False
            recycle = bool(self.cfg.get("recycle_mode", False))
            self._cancel_event.clear()
            self._mode = "clean"
            self._cleaning = True
            self._cancelled = False
            self._progress = 0.0
            self._status_text = f"正在清理 {len(plan_files):,} 个文件…"
            self._clean_result = {"freed": 0, "deleted": 0, "skipped": 0, "cancelled": False}

        self._worker = threading.Thread(
            target=self._clean_worker,
            args=(plan_files, recycle),
            daemon=True,
        )
        self._worker.start()
        return True

    def _clean_worker(self, files, recycle):
        try:
            freed, deleted, skipped = clean_files(
                files,
                to_recycle=recycle,
                cancel_check=self._cancel_event.is_set,
            )
            cancelled = self._cancel_event.is_set()
            _logger.info(
                "clean finished: recycle=%s freed=%d deleted=%d skipped=%d cancelled=%s",
                recycle, freed, deleted, skipped, cancelled,
            )
            with self._lock:
                self._cancelled = cancelled
                self._progress = 0.0 if cancelled else 1.0
                self._clean_result = {
                    "freed": int(freed),
                    "deleted": int(deleted),
                    "skipped": int(skipped),
                    "cancelled": cancelled,
                }
                skip_note = f"，{skipped} 个被跳过" if skipped else ""
                self._status_text = (
                    f"清理已取消：已释放 {_fmt_size_py(freed)}（删除 {deleted} 个文件）"
                    if cancelled
                    else f"清理完成！已释放 {_fmt_size_py(freed)}（删除 {deleted} 个文件{skip_note}）"
                )
        except Exception as exc:
            _logger.exception("clean_worker failed: %s", exc)
            with self._lock:
                self._status_text = f"清理出错：{exc}"
        finally:
            with self._lock:
                self._cleaning = False

    def cancel_operation(self):
        self._cancel_event.set()
        with self._lock:
            if self._scanning or self._cleaning:
                self._status_text = "正在取消…"
        return True

    def poll_state(self):
        with self._lock:
            return {
                "mode": self._mode,
                "scanning": self._scanning,
                "cleaning": self._cleaning,
                "cancelled": self._cancelled,
                "progress": float(self._progress),
                "status_text": self._status_text,
                "disk": _get_disk_info(),
                "rules": [self._serialize_rule(r) for r in self.rules],
                "clean_result": dict(self._clean_result),
            }

    def get_rule_details(self, rule_key):
        with self._lock:
            rule = self._rule_map.get(rule_key)
            if not rule:
                return None
            rtype = rule.get("type")
            if rtype == "deep":
                raw = rule.get("_deep_folders") or {}
                items = []
                for path, info in raw.items():
                    items.append({
                        "path": path,
                        "app": info.get("app", ""),
                        "count": int(info.get("count", 0)),
                        "size": int(info.get("size", 0)),
                        "types": sorted(list(info.get("types") or [])),
                    })
                items.sort(key=lambda x: x["size"], reverse=True)
                sel = rule.get("_selected_folders")
                if sel is None:
                    selected = [it["path"] for it in items]
                else:
                    sel_norm = {_normcase(p) for p in sel}
                    selected = [it["path"] for it in items if _normcase(it["path"]) in sel_norm]
                return {"type": "deep", "items": items, "selected": selected}

            if rtype == "update":
                raw = rule.get("_update_sources") or {}
                items = []
                all_pkg_paths = []
                for path, info in raw.items():
                    pkgs = []
                    for p in info.get("packages") or []:
                        pp = p.get("path", "")
                        all_pkg_paths.append(pp)
                        pkgs.append({
                            "name": p.get("name", ""),
                            "version": p.get("version", "—"),
                            "size": int(p.get("size", 0)),
                            "path": pp,
                            "ext": p.get("ext", ""),
                        })
                    pkgs.sort(key=lambda x: x["size"], reverse=True)
                    items.append({
                        "path": path,
                        "app": info.get("app", ""),
                        "count": int(info.get("count", 0)),
                        "size": int(info.get("size", 0)),
                        "packages": pkgs,
                    })
                items.sort(key=lambda x: x["size"], reverse=True)
                sel = rule.get("_selected_packages")
                if sel is None:
                    selected = all_pkg_paths
                else:
                    sel_norm = {_normcase(p) for p in sel}
                    selected = [p for p in all_pkg_paths if _normcase(p) in sel_norm]
                return {"type": "update", "items": items, "selected": selected}
        return None

    def save_rule_selection(self, rule_key, selected_paths):
        with self._lock:
            rule = self._rule_map.get(rule_key)
            if not rule:
                return False
            sel = set(selected_paths or [])
            if rule.get("type") == "deep":
                rule["_selected_folders"] = sel
            elif rule.get("type") == "update":
                rule["_selected_packages"] = sel
            else:
                return False
        return True

    def save_settings(self, patch):
        if not isinstance(patch, dict):
            return {"theme_name": _resolve_theme_name(self.cfg.get("theme", "dark"))}
        changed = False
        if "theme" in patch and patch["theme"] in ("light", "dark", "auto"):
            self.cfg["theme"] = patch["theme"]
            changed = True
        if "recycle_mode" in patch:
            self.cfg["recycle_mode"] = bool(patch["recycle_mode"])
            changed = True
        if "glass_mode" in patch:
            self.cfg["glass_mode"] = bool(patch["glass_mode"])
            changed = True
        if "glass_transparency" in patch:
            try:
                t_val = int(patch["glass_transparency"])
            except (TypeError, ValueError):
                t_val = self.cfg.get("glass_transparency", 65)
            self.cfg["glass_transparency"] = max(0, min(100, t_val))
            changed = True
        if "backdrop_type" in patch and patch["backdrop_type"] in ("acrylic", "mica", "none"):
            self.cfg["backdrop_type"] = patch["backdrop_type"]
            changed = True
        if changed:
            save_config(self.cfg)
        theme_name = _resolve_theme_name(self.cfg.get("theme", "dark"))
        glass_on = bool(self.cfg.get("glass_mode", True))
        backdrop_type = self.cfg.get("backdrop_type", "acrylic")
        glass_transparency = int(self.cfg.get("glass_transparency", 65))
        _apply_dwm_style(
            self._window_title,
            theme_name,
            glass_on,
            window=self._window,
            force_refresh=True,
            backdrop_type=backdrop_type,
            glass_transparency=glass_transparency,
        )
        return {
            "theme_pref": self.cfg.get("theme", "dark"),
            "theme_name": theme_name,
            "recycle_mode": bool(self.cfg.get("recycle_mode", False)),
            "glass_mode": glass_on,
            "glass_transparency": glass_transparency,
            "backdrop_type": backdrop_type,
        }

    def open_rule_path(self, rule_key):
        with self._lock:
            rule = self._rule_map.get(rule_key)
        if not rule:
            return False
        candidates = rule.get("paths") or rule.get("roots") or []
        for p in candidates:
            if p and os.path.exists(p):
                return _open_path_safe(p)
        if candidates:
            return _open_path_safe(candidates[0])
        return False

    def open_path(self, path):
        return _open_path_safe(path)


def main():
    title = "C盘清理工具"
    api = CleanerApi(window_title=title)
    index_path = os.path.join(_web_ui_dir(), "index.html")
    theme_name = _resolve_theme_name(api.cfg.get("theme", "dark"))
    glass_on = bool(api.cfg.get("glass_mode", True))
    bg_color = "#0b1120" if theme_name == "dark" else "#eef3fb"

    window = webview.create_window(
        title,
        url=index_path,
        js_api=api,
        width=1240,
        height=800,
        min_size=(960, 640),
        background_color=bg_color,
        transparent=True,
        frameless=True,
        easy_drag=False,
    )
    api.attach_window(window)

    dwm_hooks = {"attached": False, "was_minimized": False, "timers": [], "theme_handler": None}

    def _run_on_ui(fn):
        try:
            native = getattr(window, "native", None)
            if native is None or getattr(native, "IsDisposed", False):
                return
            if getattr(native, "InvokeRequired", False):
                from System import Action
                native.BeginInvoke(Action(fn))
            else:
                fn()
        except Exception:
            pass

    def _cancel_timers():
        for t in list(dwm_hooks["timers"]):
            try:
                t.cancel()
            except Exception:
                pass
        dwm_hooks["timers"].clear()

    def _schedule_dwm_refresh(force_refresh=True, delays=((0.08, True), (0.26, False))):
        _cancel_timers()
        # Immediate lightweight sync, then one clean reset after Win11 restore animation,
        # followed by a quiet confirmation pass without triggering a second flicker.
        _run_on_ui(lambda: api.reapply_dwm(force_refresh=False))
        if not force_refresh:
            return
        for delay, do_reset in delays:
            def _tick(fr=do_reset):
                _run_on_ui(lambda: api.reapply_dwm(force_refresh=fr))
            timer = threading.Timer(delay, _tick)
            timer.daemon = True
            dwm_hooks["timers"].append(timer)
            timer.start()

    def _attach_winforms_hooks():
        if dwm_hooks["attached"] or sys.platform != "win32":
            return
        try:
            native = getattr(window, "native", None)
            if native is None or getattr(native, "IsDisposed", False):
                return
            dwm_hooks["attached"] = True

            import System.Windows.Forms as WinForms
            from Microsoft.Win32 import SystemEvents

            # Prevent pywebview's built-in UserPreferenceChanged handler from overwriting
            # DWMWA_SYSTEMBACKDROP_TYPE (38) with Mica (2) or None (1).
            try:
                if hasattr(native, "on_system_theme_changed"):
                    SystemEvents.UserPreferenceChanged -= native.on_system_theme_changed
            except Exception:
                pass

            def _on_user_pref_changed(_sender, _args):
                _schedule_dwm_refresh(force_refresh=True)

            dwm_hooks["theme_handler"] = _on_user_pref_changed
            SystemEvents.UserPreferenceChanged += _on_user_pref_changed

            def _on_form_resize(_sender, _args):
                try:
                    ws = native.WindowState
                    if ws == WinForms.FormWindowState.Minimized:
                        dwm_hooks["was_minimized"] = True
                    elif dwm_hooks["was_minimized"]:
                        dwm_hooks["was_minimized"] = False
                        _schedule_dwm_refresh(force_refresh=True)
                except Exception:
                    pass

            def _on_form_activated(_sender, _args):
                try:
                    if native.WindowState == WinForms.FormWindowState.Minimized:
                        return
                    if dwm_hooks["was_minimized"]:
                        dwm_hooks["was_minimized"] = False
                        _schedule_dwm_refresh(force_refresh=True)
                    else:
                        api.reapply_dwm(force_refresh=False)
                except Exception:
                    pass

            def _on_form_visible(_sender, _args):
                try:
                    if native.Visible and native.WindowState != WinForms.FormWindowState.Minimized:
                        if dwm_hooks["was_minimized"]:
                            dwm_hooks["was_minimized"] = False
                            _schedule_dwm_refresh(force_refresh=True)
                        else:
                            api.reapply_dwm(force_refresh=False)
                except Exception:
                    pass

            def _on_form_closed(_sender, _args):
                _cancel_timers()
                try:
                    if dwm_hooks["theme_handler"] is not None:
                        SystemEvents.UserPreferenceChanged -= dwm_hooks["theme_handler"]
                        dwm_hooks["theme_handler"] = None
                except Exception:
                    pass

            native.Resize += _on_form_resize
            native.Activated += _on_form_activated
            native.VisibleChanged += _on_form_visible
            native.FormClosed += _on_form_closed
        except Exception as exc:
            _logger.debug("_attach_winforms_hooks failed: %s", exc)

    def _on_loaded():
        _attach_winforms_hooks()
        api.reapply_dwm(force_refresh=False)

    def _on_shown():
        _attach_winforms_hooks()
        api.reapply_dwm(force_refresh=False)

    def _on_restored():
        dwm_hooks["was_minimized"] = False
        _schedule_dwm_refresh(force_refresh=True)

    def _on_maximized():
        _schedule_dwm_refresh(force_refresh=True)

    window.events.shown += _on_shown
    window.events.loaded += _on_loaded
    window.events.restored += _on_restored
    window.events.maximized += _on_maximized
    webview.start(gui="edgechromium")


if __name__ == "__main__":
    main()
