# 更新历史

## v5.0.0（2026-12-19）WebView2 界面重写

### 新架构
- **界面改用 WebView2 + pywebview**：`web_ui/index.html` + `styles.css` + `app.js` 原生 HTML/CSS/JS 渲染，移除 Tkinter / customtkinter / Pillow 界面绘制依赖。
- **Liquid Glass 界面**：启动画面、背景光斑、液态玻璃面板、无边框自绘标题栏与窗口控制按钮、侧边栏分类/搜索、Hero 状态区、指标卡、清理项卡片网格、详情与设置弹窗、Toast 提示。
- **新设置项**：深色 / 浅色 / 跟随系统主题；窗口毛玻璃类型（Acrylic / Mica / 关闭）与透明度实时预览；删除方式（回收站 / 永久删除）。

### 保留与改进
- 完整保留原有清理规则、扫描/清理引擎与安全边界：仅清理系统临时目录、应用缓存、日志、崩溃转储、回收站、更新安装包，不触碰个人目录。
- 分类过滤、搜索、并行扫描、深度扫描二级目录勾选、更新安装包分组详情、应用真实图标提取、资源管理器定位等能力全部保留。
- 扫描进度/状态、清理确认与结果统计由前后端桥接实时同步，后台线程执行不卡界面。

### 打包
- PyInstaller 使用 `--onefile` 单文件模式，产物为单个 `C盘清理工具.exe`，无需附带 `_internal/`。
- 新增 NSIS 安装程序（`installer.nsi` / `build_installer.bat`）：向导式安装、可选桌面快捷方式、开始菜单快捷方式、系统卸载项与 `Uninstall.exe`。
- `version_info.txt` 更新为 v5.0.0，`build.bat` 自动查找本机 PyInstaller，不再写死盘符路径。
