# -*- coding: utf-8 -*-
"""C盘清理工具 v5.0 · 纯净配置模块（无 tkinter / theme 依赖）。"""
import json
import logging
import os

APP_NAME = "C盘清理工具"
AUTHOR = "zx"
VERSION = "v5.0.0"


def env(name, default=""):
    return os.environ.get(name, default)


def detect_system_theme():
    """检测 Windows 系统深色/浅色主题，失败回退 dark。"""
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
        ) as key:
            val, _ = winreg.QueryValueEx(key, "AppsUseLightTheme")
            return "light" if int(val) == 1 else "dark"
    except Exception:
        return "dark"


LOCAL = env("LOCALAPPDATA", "")
APP = env("APPDATA", "")
PF = env("PROGRAMFILES", r"C:\Program Files")
PFX = env("PROGRAMFILES(X86)", r"C:\Program Files (x86)")
PD = env("PROGRAMDATA", r"C:\ProgramData")
HOME = env("USERPROFILE", r"C:\Users")

CONFIG_DIR = os.path.join(LOCAL, "C盘清理工具")
CONFIG_PATH = os.path.join(CONFIG_DIR, "settings.json")
DEFAULT_CONFIG = {
    "recycle_mode": False,
    "theme": "dark",
    "glass_mode": True,
    "glass_transparency": 65,
    "backdrop_type": "acrylic",
}


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    try:
        if os.path.isfile(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                cfg.update(loaded)
    except Exception:
        pass
    if cfg.get("theme") not in ("light", "dark", "auto"):
        cfg["theme"] = "dark"
    cfg["recycle_mode"] = bool(cfg.get("recycle_mode", False))
    cfg["glass_mode"] = bool(cfg.get("glass_mode", True))
    try:
        t = int(cfg.get("glass_transparency", 65))
    except (TypeError, ValueError):
        t = 65
    cfg["glass_transparency"] = max(0, min(100, t))
    if cfg.get("backdrop_type") not in ("acrylic", "mica", "none"):
        cfg["backdrop_type"] = "acrylic"
    return cfg


def save_config(cfg):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


_logger = logging.getLogger("cleaner")
_logging_ready = False


def init_logging():
    global _logging_ready
    if _logging_ready:
        return
    _logging_ready = True
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        h = logging.FileHandler(
            os.path.join(CONFIG_DIR, "cleaner.log"), encoding="utf-8"
        )
        h.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S")
        )
        _logger.addHandler(h)
        _logger.setLevel(logging.INFO)
        _logger.propagate = False
    except Exception:
        pass


init_logging()
