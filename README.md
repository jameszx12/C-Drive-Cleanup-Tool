# C盘清理工具

**版本 v5.0.0** | 作者 zx

一个安全、高效的 Windows C 盘垃圾清理工具。v5 使用 **WebView2 + pywebview** 原生渲染界面，配合分类导航与智能扫描引擎，帮你快速释放磁盘空间。

![version](https://img.shields.io/badge/version-v5.0.0-blue)
![platform](https://img.shields.io/badge/platform-Windows-blue)
![license](https://img.shields.io/badge/license-MIT-green)

## ✨ 功能特色

- **🪟 全新 WebView2 界面**
  使用 HTML / CSS / JS 原生渲染，自绘无边框窗口与标题栏按钮，内置启动画面、背景光斑、液态玻璃面板与平滑入场动效，界面缩放清晰不糊。
- **🧭 分类导航侧边栏**
  全部项目 / 系统垃圾 / 浏览器 / 应用缓存 / 开发工具 / 游戏平台 / 媒体工具 / 云盘 / 驱动显卡 / 深度扫描 / 更新安装包，按分类快速过滤，实时显示各类文件数与体积。搜索框按名称/描述跨分类过滤。
- **🎨 外观与个性化**
  深色 / 浅色 / 跟随系统主题；窗口毛玻璃支持 Acrylic / Mica / 关闭三种模式，并可在设置中调整透明度实时预览（不支持的系统自动回退纯色）。
- **📂 二级目录精确选择**
  第三方应用深度清理、软件更新安装包支持展开二级目录，可逐项勾选/取消，支持全选、反选，清理粒度更自由。
- **📁 资源管理器一键定位**
  每个清理项（一级与二级）均提供「打开」按钮，可直接在文件资源管理器中定位并打开对应文件夹或文件，方便核查。
- **📦 软件更新安装包清理**
  自动识别 AppData / ProgramData 中各大软件下载的更新安装包（`.exe` `.msi` `.msu` `.cab` `.msp`），排除小于 1MB 的小文件，按软件来源分组，清晰展示文件名、版本号、大小与路径。
- **🖼️ 真实应用图标**
  清理项优先显示已安装应用的真实图标（Chrome / Edge / 微信 / Steam 等），无则回退到矢量线性图标（按分类着色）。
- **📊 清理统计实时准确**
  清理确认与结果显示均基于用户实际勾选的二级项目精确计算文件数和空间占用，一目了然。
- **⚡ 高性能不卡顿**
  扫描与清理在后台线程中执行，并行扫描规则，界面保持丝滑。
- **🛡️ 安全边界明确**
  仅清理系统临时目录、应用缓存、日志、崩溃转储等垃圾文件，**绝不触碰**桌面、文档、下载、图片、视频、音乐等个人文件夹。

## 📦 下载与安装

从 [Releases](../../releases) 下载安装程序 `C-Drive-Cleanup-Tool-v5.0.0-Setup.exe`，双击运行安装向导：

- 选择安装目录（默认 `C:\Program Files\C盘清理工具`）
- 可选创建桌面快捷方式；开始菜单快捷方式自动创建
- 安装完成后可直接勾选「立即运行 C盘清理工具」
- 可在 Windows「设置 → 应用」或开始菜单中运行卸载程序（`Uninstall.exe`）完整卸载

> 安装完成后主程序为单文件 `C盘清理工具.exe`（`--onefile`），不依赖 `_internal` 文件夹；也可从源码打包后单独拷走运行。首次启动会解压运行库到临时目录，稍等片刻即可。

- 系统要求：Windows 10 / 11 64 位；界面依赖 WebView2 运行时（Windows 11 已内置，Windows 10 若缺失请安装 Microsoft Edge WebView2 Runtime）。
- 程序会请求管理员权限（因为需要清理系统目录），请点击「是」。首次运行若被 Windows SmartScreen 拦截，选择「仍要运行」即可（本工具无任何恶意行为）。

### 报毒说明（误报）

部分杀软/浏览器可能把 exe 标记为病毒或阻止下载，这是**误报**，原因：
1. 程序未购买代码签名证书（个人项目），SmartScreen 会对无签名的新程序弹蓝框——点「更多信息」→「仍要运行」即可；
2. PyInstaller 打包的程序常被杀软启发式（`!ml` 后缀即机器学习误判）误伤，本项目已做针对性优化：禁用 UPX 加壳、写入完整版本元数据。

不放心可自行校验：Release 页附了附件 SHA256，本地执行 `Get-FileHash <文件> -Algorithm SHA256` 对比一致即为官方原包；也可直接用源码运行（见下节），完全透明。

## 🚀 从源码运行

需要 Python 3.10+ 与 pywebview（Windows）：

```bash
pip install pywebview
python main.py
```

建议以管理员身份运行（右键终端 → 以管理员身份运行）。

## 🔨 重新打包

修改源码后，双击 `build.bat` 即可自动打包（需要 PyInstaller + pywebview）。脚本采用 `--onefile` 模式，生成单个 `C盘清理工具.exe`。

需要生成安装程序时，先运行 `build.bat`，再运行 `build_installer.bat`（需要 [NSIS](https://nsis.sourceforge.io/) 3.x），会生成 `C盘清理工具-v5.0.0-安装程序.exe`。

## 📁 目录结构

```
.
├── main.py                 入口（python main.py 启动）
├── webview_app.py          后端桥接：pywebview / WebView2 / 毛玻璃 / API
├── config.py               配置：常量 / 路径 / 用户设置 / 日志
├── rules.py                清理规则：垃圾类型分类 / 规则构建
├── engine.py               扫描与清理引擎（无 GUI 依赖）
├── icons.py                应用图标提取与内置图标加载
├── web_ui/
│   ├── index.html          界面结构
│   ├── styles.css          样式与动效
│   └── app.js              前端交互控制
├── build.bat               一键打包脚本（onefile 单文件）
├── installer.nsi           NSIS 安装程序脚本
├── build_installer.bat     一键生成安装程序（需 NSIS）
├── version_info.txt        exe 版本资源元数据
├── icons/                  内置清理项图标与界面品牌图标
├── app_icon.ico             应用图标（多尺寸，打包时嵌入 exe）
├── LICENSE                  MIT 许可证
└── CHANGELOG.md             更新历史
```

## 🛡️ 安全边界说明

本工具**仅清理**以下类别的垃圾文件：

- 系统临时目录：`C:\Windows\Temp`、`SoftwareDistribution`、`Prefetch` 等
- 用户临时目录：`%LocalAppData%\Temp`
- 回收站：`$Recycle.Bin`
- 各类应用缓存与日志：位于 `AppData`、`ProgramData` 下的 `cache`、`temp`、`logs` 等目录
- 特定扩展名垃圾：`*.log`、`*.tmp`、`*.bak`、`*.dmp`、`*.crdownload` 等

**绝不涉及**：桌面、文档、下载、图片、视频、音乐等个人文件目录。
每次清理前均有详细列表与空间统计，确认后才会执行，请放心使用。

## 🔧 自定义与迭代

- **清理规则**：`rules.py` 的 `build_rules()` 函数，可增删清理项与扫描路径。
- **扫描/清理逻辑**：`engine.py`（无 GUI 依赖）。
- **界面信息**：`config.py` 的 `APP_NAME`、`AUTHOR`、`VERSION` 变量。
- **界面样式**：`web_ui/styles.css` 与 `web_ui/app.js`。

## 📜 许可与声明

本工具基于 [MIT](LICENSE) 协议开源（© 2026 zx），供个人学习与日常维护使用。使用时请确认清理内容，因误操作或其他原因导致的数据丢失，开发者不承担任何责任。欢迎反馈问题与建议（Issues / PR）。

完整更新历史见 [CHANGELOG.md](CHANGELOG.md)。

---

如果觉得好用，请给个 ⭐！
Made with ❤️ by zx
