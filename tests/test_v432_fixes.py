# -*- coding: utf-8 -*-
"""v4.3.2 回归测试：目录联接、主题状态保持、安装包详情展开。"""
import os
import sys
import json
import shutil
import tempfile
import subprocess

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import engine
import config
import app as A


def test_junction_skipped():
    """递归扫描必须跳过 junction，否则会沿回环目录无限重复计数。"""
    tmp = tempfile.mkdtemp(prefix="v432_junction_")
    try:
        root = os.path.join(tmp, "root")
        os.makedirs(os.path.join(root, "real", "cache"))
        with open(os.path.join(root, "real", "cache", "a.tmp"), "wb") as f:
            f.write(b"x" * 100)
        link = os.path.join(root, "loop")
        r = subprocess.run(["cmd", "/c", "mklink", "/J", link, root],
                           capture_output=True, text=True)
        if r.returncode != 0:
            print("SKIP junction test (mklink failed):", r.stderr.strip())
            return
        rule = dict(type="deep", roots=[root], exclude_prefixes=[])
        count, size, files = engine.scan_deep_rule(rule)
        assert count == 1, (count, files[:5])
        assert size == 100, size
        assert max(len(p) for p, _ in files) < len(root) + 40
        os.rmdir(link)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("JUNCTION_SKIP_OK")


def _fake_rules(tmp):
    return [
        dict(key="a", name="AAA", desc="a", type="path", paths=[tmp],
             recursive=True, pattern="*", cat="system", default_on=True),
        dict(key="b", name="BBB", desc="b", type="path", paths=[tmp],
             recursive=True, pattern="*", cat="browser", default_on=True),
    ]


def test_theme_keeps_filter_state():
    """主题重建后，分类选中态与搜索关键字必须保留（否则 UI 与列表不一致）。"""
    tmp = tempfile.mkdtemp(prefix="v432_theme_")
    old_rules = A.build_rules
    A.build_rules = lambda: _fake_rules(tmp)
    try:
        w = A.CleanerApp()
        w.update()
        w.start_scan()
        for _ in range(400):
            w.update()
            if w.has_scanned and not w.scanning:
                break
        w._select_cat("system")
        w.search_var.set("AAA")
        w.update()
        w.after(300)          # 阻塞等待搜索防抖（200ms）触发
        w.update()
        assert w._current_cat == "system" and w._search_text == "aaa"
        assert w.apply_theme_pref("light")
        w.update()
        assert w._current_cat == "system"
        assert w.search_var.get() == "AAA"
        assert w._side_items["system"].active
        assert not w._side_items[None].active

        # 安装包详情：点击 header 一次只应展开一次（CTk 6 重复绑定回归）
        rule = dict(key="u", name="U", desc="d", type="update",
                    _count=1, _size=100, _files=[],
                    _update_sources={r"C:\T\update": {
                        "app": "AppX", "count": 1, "size": 100,
                        "packages": [dict(name="a.exe", version="1.0", size=100,
                                          path=r"C:\T\update\a.exe",
                                          ext=".exe")]}})
        dlg = A.PackageDetailDialog(w, rule)
        w.update()
        card = dlg.list_frame.winfo_children()[0]
        header = card.winfo_children()[0]
        path = r"C:\T\update"
        header._canvas.event_generate("<Button-1>", x=20, y=10, when="now")
        w.update()
        assert path in dlg._expanded, "header 单击应展开"
        header._canvas.event_generate("<Button-1>", x=20, y=10, when="now")
        w.update()
        assert path not in dlg._expanded, "再次单击应收起"
        dlg._on_close()
        w._on_close()
    finally:
        A.build_rules = old_rules
        shutil.rmtree(tmp, ignore_errors=True)
    print("THEME_STATE_AND_DIALOG_OK")


def test_config_sanitize():
    """非法 theme 值不能让程序启动即崩溃。"""
    d = tempfile.mkdtemp(prefix="v432_cfg_")
    old_dir, old_path = config.CONFIG_DIR, config.CONFIG_PATH
    try:
        config.CONFIG_DIR = d
        config.CONFIG_PATH = os.path.join(d, "settings.json")
        with open(config.CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump({"theme": "system", "recycle_mode": "yes"}, f)
        cfg = config.load_config()
        assert cfg["theme"] == "dark", cfg
        assert cfg["recycle_mode"] is True, cfg
    finally:
        config.CONFIG_DIR, config.CONFIG_PATH = old_dir, old_path
        shutil.rmtree(d, ignore_errors=True)
    print("CONFIG_SANITIZE_OK")


if __name__ == "__main__":
    test_junction_skipped()
    test_config_sanitize()
    test_theme_keeps_filter_state()
    print("V432_FIXES_PASS")
