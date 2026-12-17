# 更新历史

## 未发布 · 界面重做（FlClash Liquid Glass，设计系统 v4.6）

> 应用版本号仍为 v4.3.2；本节记录尚未发版的界面改动，打包前可按需决定是否升版本号。

### 修复（v4.6.8 · 毛玻璃关闭/工具栏/结束提示）
- **关闭窗口毛玻璃后整页发白**：`apply_window_backdrop(glass_mode=False)` 之前只清除 Tk `-transparentcolor`，但此前通过 WCA Acrylic / DWM 施加的系统合成效果仍在窗口上，整页被再叠一层白雾；新增 `disable_acrylic()`（`AccentState=0` + DWM backdrop NONE），关闭时彻底复位。回退纯色路径同样调用。
- **工具栏按钮组仍像一块阴影**：去掉按钮背后灰色圆角轨道（按钮直接落在白色操作卡上，ghost 按钮基色改卡片底色）；同时覆盖 CTkButton 内部 5×5 grid 首尾列的 `corner_radius` 最小宽（此前 5 个按钮全被撑到 97px，挤掉「全不选」），现在按给定宽度排布、完整显示无重叠。
- **扫描/清理完成不再弹独立提示**：移除右上角 Toast 的扫描完成 / 无结果 / 取消 / 清理完成提示（主页面 Hero 卡与底部状态栏已经展示），仅保留需要用户处理的操作警告。
- `RuleCard` 描边图改为内缩 2px 的 `(w-4, h-4)` 抗锯齿图（与旧 polygon 的 INSET=2 及测试 bbox 约定一致），并避免在布局瞬态尺寸下生成错误描边。

### 修复（v4.6.7 · 圆角/描边/开关/按钮/窗口图标）
- **卡片圆角处的割裂感与怪阴影**：移除 `draw_card_shell` 在 CTkFrame 上叠加的 Tk smooth 多边形描边（其曲线与 CTk 圆角不一致且无抗锯齿，会在四角露出一圈亮/暗断线）；需要可见描边的控件（下拉框/弹层）改用 CTkFrame 原生 border（与填充同一圆角路径）。`RuleCard` 选中/悬停描边改为 Pillow 4× 超采样描边图（`_card_border_photo`，`set_border` 换图），不再用 Tk polygon；卡片底图/骨架屏底图也改 4× 超采样。
- **按钮上奇怪的阴影**：移除 `GlassButton._sweep_sheen` 斜向高光扫过（用户反馈像按钮上的半透明斜色块/阴影），保留悬停变色与按压反馈。
- **开关模糊不精致**：`Toggle` 画布改为按 DPI 物理像素尺寸（60×35 @125%），Pillow 4× 超采样渲染轨道 + 白色滑块 + 细描边并缓存（`_toggle_photo`），旧的固定 48×28 物理画布 + Tk 无抗锯齿多边形已废弃。
- **窗口/标题栏图标未应用**：`app_icon.ico` 未打进 exe 资源（spec 只含 `icons` 目录），onefile 解包后 `iconbitmap` 找不到文件而退回 Tk 默认图标；`build.bat` / spec 增加 `--add-data "app_icon.ico;."`。

### 调整（v4.6.6 · 标题适配与清晰度）
- **Hero 标题被裁切**：修正左侧文字区右留白被 CTk 二次缩放的问题（`192*sc` → 逻辑 `172`），并让标题按可用宽度自动缩小字号（28→18pt）；「发现 36.64 GB 可释放」不再被右侧光斑/图标遮住。
- **图标清晰度**：`tools/make_ui_icons.js` 以 1200 DPI 从 Tabler SVG 重新光栅化并新增 256px 母版（共 1050 个 PNG，0 失败）；`_icon_source_path` 优先 256px 源并一次 LANCZOS 缩到物理像素。图标牌改为 4× 超采样底色 + 图标按物理像素直接合成（去掉二次重采样）；Hero 圆按钮图标补乘 `ss`（此前只画了一半大小）。
- **曲线清晰度**：指标卡面积图超采样 2×→4×，线宽与端点按 DPI 缩放（1.7 / 2.3pt），曲线更平滑清晰。

### 调整（v4.6.5 · 卡片统一）
- **扫描结果卡与未扫描预览卡同形**：`RuleCard` 高度 150→112，布局对齐欢迎区预览卡（32px 图标牌 + 13pt 标题 + 右上胶囊 + 单行描述 + 底行左侧分类/右侧主色动作链接）；体积显示在右上胶囊（与「待扫描」同位），复选框紧邻其左侧；底行显示「分类 · 文件数」，详情卡保留文件夹图标；骨架屏同步 112。未扫描预览卡共用 `CARD_H` 与相同网格间距。

### 性能（v4.6.4 · 扫描与交互流畅度）
- **清理项卡片改为单 Canvas 渲染**：`RuleCard` 用 Pillow 把图标牌/名称/24pt 体积/文件数/描述/徽章/按钮画进一张抗锯齿底图（物理像素缓存底图、图标牌、胶囊、复选框小图），整张卡只有 1 个 Tk Canvas + 一圈描边图元；选中/悬停只改 canvas 描边与复选框小图，点击耗时从 ~10–17ms 降到 ~3–4ms。
- **分类/搜索复用卡片**：`_apply_visible_rules` 按 `rule.key` 缓存卡片，过滤时只做 `grid_remove` + 重排；切分类/搜索不再销毁重建全部卡片（14 张卡从 ~500ms 降到 ~20–30ms）。按已知列宽预渲染底图，避免首次映射时按中间宽度重复渲染。
- **扫描流程去卡顿**：`_flush_pending_cards` 每帧最多建 1 张卡（按 12ms 时间预算）；`start_scan` 去掉 `update_idletasks` 强制刷整页（点击扫描调用从 ~320ms 降到 ~25ms）；骨架屏改为单 Canvas + 缓存 PNG 闪烁；Hero `update_content` 合并为一次 Pillow 重绘；扫描中跳过图表重绘；`_toast` 改为单 Canvas 自绘（去掉 CTk 控件创建 + update_idletasks，完成收尾从 ~150ms 降到 <10ms）；主列表改用自绘细滚动条，移除 CTkScrollbar 的 `_draw` + 嵌套 `update_idletasks`；侧栏选中/悬停即时生效（去掉逐帧 CTk configure 级联）。
- **结果**：扫描期间卡片逐张出现不再出现 >40–70ms 的连续卡顿；扫描完成后点击卡片 p95 约 3.5ms；分类切换仅重排可见卡片；`selftest` 等全部测试通过。

### 调整（v4.6.3 · 更贴近 FlClash 仪表盘）
- **Hero 状态卡**：右侧光斑改为 FlClash 标志性的 10 瓣圆润 cookie 形状（扫描/清理时旋转并加深主色）；副标题改为三枚小胶囊标签（系统缓存 / 临时文件 / 日志），页头/信息列/大圆按钮保留。
- **控制行重构**：从单一长条改为 FlClash 的「宽操作卡 + 两个开关磁贴」四列栅格：操作卡内是内嵌轨道连接按钮组（扫描实心主色 + 清理 / 取消 / 全选 / 全不选 透明段），右侧两个磁贴为「到回收站」「窗口毛玻璃」开关（即时生效并保存）。
- **未扫描欢迎区**：由两张稀疏大卡改为 3 列规则预览卡片网格（图标 + 名称 + 待扫描胶囊 + 描述 + 分类 + 点击扫描），整个初始页与 FlClash 仪表盘一样铺满卡片。
- **清理项卡片**：改为 FlClash 卡片层次——顶行复选框/图标/名称，中部 24pt 大号体积 + 文件数，下方描述与徽章/操作行；卡片高度 126→150。
- **指标卡**：头部改为 FlClash SpeedCard 式的内联小图标 + 标签（去掉图标底块），大数字与抗锯齿面积图保持。

### 修复（v4.6.2）
- **图标与曲线模糊/锯齿**：打包重新保留 Pillow；所有界面曲线（指标卡面积图）与 Hero 大圆/光斑改为 3× 超采样绘制后 LANCZOS 缩小，真正抗锯齿、带渐变填充。
- **图标高清化**：`tools/make_ui_icons.js` 生成 5 色变体 × 20/24/48/64px 共 840 个图标；`ui_icon()` 按 `逻辑尺寸 × DPI 缩放` 取 64px 源用 LANCZOS 缩放到物理像素（修复 125%/150% 屏上图标发小发糊）；提取的应用图标与品牌 logo 同样按物理像素高质量缩放。
- **去掉选项前的蓝色小竖线**：侧栏 `NavItem` 移除 3×16 主色指示条，仅保留选中柔和底色 + 主色图标 + 加粗文字。
- 重新打包 `C盘清理工具.exe`（现已内置 Pillow；`build.bat` / `.spec` / `verify_exe.py` 同步更新）。

### 修复（v4.6.1）
- **胶囊按钮点击无响应**：`GlassButton` 自绘的按压/悬停方法原来命名为 `_on_enter / _on_leave / _on_press / _on_release`，覆盖了 `CTkButton` 自己的同名处理器（CTkButton 在初始化时把 `self._on_release` 绑定到 canvas），导致 `_mouse_inside` 恒为 False、`command` 永不触发。现改名为 `_gb_enter / _gb_leave / _gb_press / _gb_release`，所有开始扫描 / 清理选中 / 取消 / 全选 / 设置等按钮恢复点击响应。
- **卡片边框错位 / 断线**：`draw_card_shell` 自绘描边的圆角半径未乘 DPI 缩放（CTkFrame 按逻辑单位×缩放绘制），且顶部/侧边装饰线内缩小于圆角半径，四角会露出奇怪缺口。现按 `ScalingTracker.get_widget_scaling` 同步圆角并移除装饰断线，只保留与卡片圆角严格对齐的选中态描边。
- **指标曲线不够平滑**：面积图由 28 点改为 64 点正弦叠加采样 + `smooth=True` 绘制，去掉折线感与尖角，并加粗双曲线层次。
- 重新打包 `C盘清理工具.exe`（含以上修复）。

### 设计（对照 concord-net/FlClash · prism_ui）
- **主色改蓝**：放弃橙色，改用 FlClash 内置 iOS 蓝 `#007AFF`（深色主题 vivid 提亮为 `#5B9BFF`）；表面改为微蓝调中性深色（page `#0e1015` / card `#1b1f2a` / block `#262c3a`）与浅色（page `#f2f5fb` / card `#ffffff`）；预着色图标同步换色。
- **FlClash 仪表盘布局**：主区改为「状态 Hero 卡（2 份宽）+ 已发现文件 + 预计可释放（各 1 份）」顶行、64px 操作控制条、清理项卡片网格；侧栏改为 224px 全高 chrome 面板（无圆角外框）。欢迎区改为与 FlClash 底部行同构的「清理范围 / 三步完成清理」双卡并排布局。
- **液态玻璃**：卡片自绘顶部 1px 镜面边光 + 左右柔光包边，去掉所有外部投影/底部阴影带；Hero 卡右侧主色光斑 + 大圆形主操作按钮（同心柔光晕、镜面高光弧、内折射暗弧、状态图标 scan/clean/cancel/check）；指标卡带双曲线面积图；操作条/按钮/分段/开关/徽章统一胶囊与大圆角语言。
- **动态效果**：按钮悬停斜向高光扫过（6 帧缓出）、按压回弹变色；Hero 大圆按钮悬停放大/按压内缩、扫描/清理时外圈旋转加载弧 + 光斑呼吸；指标数值变化时曲线从左向右绘入；侧栏导航选中/取消时底色与 3×16 主色指示条平滑过渡；Material 3 开关滑块位移动画；分段控件选中态颜色渐变；既有卡片入场动效与骨架屏保留。
- **去除「莫名其妙的阴影/外框」**：窗口内容铺满客户区，删除四周 12px 透明缝隙、窗口圆角描边与所有卡片投影绘制（`shadow` 参数保留仅兼容）；Hero/光斑/圆形按钮改为同一张原生 Canvas 绘制，消除 CTk 缩放与 Canvas 像素混用产生的块状接缝。
- **对话框**：详情页/设置页同步改为全幅 chrome（无外框描边），列表行卡片 24 圆角，图标磁贴用 primaryContainer；设置页开关/分段/主题切换动画沿用新组件。

### 兼容
- 保留全部旧设计令牌名（`C_GLASS*` 等）与组件 API；扫描/清理逻辑、安全边界、打包参数均未改动。

### 验证
- `selftest` / `test_regress` / `smoke_gui_test` / `test_layout_resize` / `test_v432_fixes` / `test_perf_features` 全部通过。
- 深/浅两套主题 × 欢迎页 / 扫描结果 / 文件夹详情 / 设置页截图核对；另外执行了悬停、按压、导航切换、分段控件动画的交互冒烟脚本。

## 未发布 · 界面重做（FlClash / Material You，设计系统 v4.5）

> 应用版本号仍为 v4.3.2；本节记录尚未发版的界面改动，打包前可按需决定是否升版本号。

### 设计（对照 concord-net/FlClash 的 prism_ui 主题）
- **FlClash 色板**：默认主色改用 FlClash 的橙 `#F04D13`（深色主题按 vivid 方案提亮为 `#FF5C2E`）；表面改为中性暖黑分层（page 6 / card 15 / block 21 / inset 27）与浅色暖白分层（page 94 / card 98），去掉旧蓝紫冷色与玻璃高光。
- **圆角与字号**：卡片 32px、面板 20–24px、按钮/分段/徽章胶囊；页面标题 24pt、卡片标题 13–15pt、正文 14pt、指标数字 22pt 粗体，整体对齐 FlClash 的大圆角 + 大数字层级。
- **侧边栏**：导航项 40px 高、圆角 10，选中态 = onSurface 8% 柔和底 + 左侧 3×16 主色竖条 + 加粗文字；图标未选中为中性线框、选中用主色；搜索框胶囊聚焦主色描边。
- **主区**：操作行收进一张 32 圆角 CARD 大卡片（实心橙「开始扫描」+ tonal「清理选中」+ ghost 编辑动作 + 右侧内联大数字指标），去掉操作行下的硬分隔线；清理项卡片 32 圆角、36px 分类图标块、选中 2px 主色描边 + 主色复选框，标题按可用宽度省略（避免长名称被裁切）。
- **欢迎页**：改为居中 32 圆角大卡片（品牌 + 容量仪表 + 320/主色 CTA），去掉旧蓝色柔光图。
- **组件**：按钮去掉玻璃高光/内描边改为纯色扁平胶囊；tonal 改为 primaryContainer 底 + 同色系文字；分段控件选中段实心主色白字；开关改为 Material 3 轨道 + 圆形滑块（48×28）；徽章胶囊化；Toast 卡片化。
- **图标资源**：预着色线性图标随新色板重新着色（`i_*` 白色用于实心按钮、`p_*` 深色主色、`q_*` 浅色主色、`d_*/l_*` 中性暖灰）。
- **对话框**：详情页 / 设置页统一 FlClash chrome：24pt 标题 + primaryContainer 图标磁贴、大圆角行卡片、内嵌包列表用 block 色块；设置卡片加图标磁贴并统一下拉/分段/开关样式。

### 兼容
- 保留全部旧设计令牌名（`C_GLASS*` 等）与组件 API；扫描/清理逻辑、安全边界、打包参数均未改动。

### 验证
- `selftest` / `test_regress` / `smoke_gui_test` / `test_layout_resize` / `test_v432_fixes` / `test_perf_features` 全部通过。
- 深/浅两套主题 × 欢迎页 / 卡片网格 / 文件夹详情 / 设置页截图核对；长标题省略号生效，控件无裁切、无彩边。

## 未发布 · 界面重做（macOS 玻璃 · 柔和，设计系统 v4.4）

> 应用版本号仍为 v4.3.2；本节记录尚未发版的界面改动，打包前可按需决定是否升版本号。

### 设计
- **全新视觉语言**：近黑冷墨底（深色）/ 冷白（浅色）+ 悬浮玻璃层 + 1px 发丝线，去掉「每个区域一张带描边卡片」的后台面板感；全界面只保留一个柔和蓝紫强调色，彩色只出现在图标与小徽章上。
- **布局重排**：品牌移入侧栏；新增主区页头（当前分类 + 轻量统计）；操作行改为实心胶囊主操作 + 淡强调次操作 + ghost 编辑动作，右侧指标改为无盒子的内联数字；状态栏去卡片化，进度改为窗口底部 2px 贯通细线；欢迎页改为柔光 + 品牌磁贴 + 单一主操作的极简 hero。
- **组件**：新增胶囊按钮变体（solid / tonal / ghost / icon）、内联指标 `Metric`、透明图标按钮；导航项选中改为柔和强调底（去掉左侧竖条）；卡片高度 156→118、圆角 16、体积数字改中性色；徽章透明度降低并自动适配浅色对比度；分段控件/开关/下拉/进度条全部跟随新令牌。
- **字体**：运行时探测 MiSans → HarmonyOS Sans SC → 微软雅黑 UI；数字使用 Segoe UI Variable Display，路径使用 Cascadia Mono（全部带兜底）。
- **玻璃**：默认开启系统 Acrylic，窗口四周留 12px 玻璃缝隙（tint 调到 0x9C，透出更多背景模糊）；透明键改为「近 BG 色」并严格校验分层属性，彻底消除历史遗留的圆角品红/紫色描边；系统标题栏用 DWM 染色与内容同色。
- **按钮玻璃质感**：实心/次操作按钮都加了 1px 内亮边 + 顶部高光 + 底部内阴影；次操作改成中性「磨砂玻璃片」+ 强调色文字，不再是一块深色实心块。
- **去竖线**：删除工具栏、指标区、安装包操作栏之间的所有竖分隔线，改用留白分组；列表/设置滚动条改为悬停时才显示，界面不再被一根根竖杠切碎。
- **对话框**：设置页与详情页统一 chrome（玻璃缝隙 + 同色标题栏 + 无卡片头 + 极简页脚），设置页补回「窗口毛玻璃」开关并改用 iOS 开关；行卡片改用统一徽章与线性图标。

### 兼容
- 保留全部旧设计令牌名（`C_GLASS*` 等）与组件 API；扫描/清理逻辑、安全边界、打包参数均未改动。
- 新增静态资源：`icons/brand_*.png`、`icons/ui/aurora_dark.png`、预着色线性图标 `i_*/p_*/q_*`（运行时不依赖 PIL）。

### 验证
- `selftest` / `test_regress` / `smoke_gui_test` / `test_layout_resize` / `test_perf_features` / `test_v432_fixes` 全部通过。
- 深/浅两套主题 × 欢迎页/扫描结果 × 1000/1200/1440 宽度截图核对；毛玻璃开/关均无彩边与透明孔洞。

## v4.3.2（2026-10-19）递归安全 + 界面状态修复

### 修复
- **深度扫描 / 更新包扫描会进入 Windows 目录联接（junction）**：`AppData\Local\Application Data`、`ProgramData\Application Data` 等历史兼容 junction 指回父目录，而 `DirEntry.is_dir(follow_symlinks=False)` 对 junction 仍返回 True → 递归沿回环无限套娃，同一批文件被反复计数（实测路径可增长到数百字符、计数虚高）。现在三个递归遍历（普通路径 / 深度扫描 / 更新安装包）都会识别 `FILE_ATTRIBUTE_REPARSE_POINT` 并跳过整棵子树。
- **垃圾目录判定误用绝对路径段**：深度/更新规则原来按绝对路径判断 `temp/cache/logs/update`，扫描根本身位于这些目录下时会把整棵树误判为垃圾。改为只使用相对扫描根的路径段。
- **主题切换后筛选状态错乱**：主题重建界面时搜索框被清空、侧边栏选中态复位为「全部项目」，列表却仍按旧分类/关键字过滤，界面与实际内容不一致。现在恢复搜索框文本与分类高亮。
- **安装包详情点击标题无反应**：CTk 6 的 `CTkFrame.bind` 已代理到内部 canvas，代码又显式绑定了一次 `_canvas`，一次点击触发两次（展开后立刻收起）。现在只绑定一次，并让软件名 / 安装包数量 / 大小等标题文字区域也能点击展开与收起。
- **浅色主题下侧边栏分类颜色沿用深色色板**：`CAT_META` 在模块导入时求值，主题切换后色值不会更新；改为运行时按当前主题取色。
- **全局滚轮绑定随主题切换累积**：`_install_smooth_wheel` 每次重建界面都 `bind_all` 一次，切换次数越多事件脚本越长；改为仅首次注册（闭包动态读取当前滚动控件）。
- **非法主题配置导致启动崩溃**：settings.json 中 `theme` 为 `system` 等旧值或手改值时 `apply_theme` 抛 `ValueError`；`load_config` 现在校验 theme 并规范化布尔字段。
- **图标提取 GDI 句柄泄漏**：`GetIconInfo` 返回的 `hbmColor` / `hbmMask` 未释放，改为 `try/finally` 中 `DeleteObject`。
- 扫描开始时侧边栏统计重置为「—」，避免扫描期间继续展示上一轮结果。

### 验证
- 新增 `tests/test_v432_fixes.py`：junction 回环不重复计数、主题切换保留分类/搜索、安装包标题单击只展开一次、非法配置回退。
- `selftest` / `test_regress` / `smoke_gui_test` / `test_layout_resize` / `test_perf_features` / `test_v432_fixes` 全部通过。

## v4.3.1（2026-09-13）响应式布局修复

### 用户反馈
"改变横宽占比后排布会乱"

### 根因（四处叠加，逐条实测确认）
- **grid 列 `uniform` 残留（主因）**：`_configure_columns` 缩列时只把多余列 `weight=0`，没清 `uniform`。残留的 uniform 组仍让空列参与等宽分配 —— 容器 912px 下第 2 列停用后仍占 **357px**，两张可见卡被挤到 277px，右侧空出一整列
- **卡片高度随内容漂移**：`_add_row` 用 `grid_propagate(False)`，但卡片子控件是 pack 布局，该调用对 pack 子控件无效 → 卡片高度由描述换行数决定，同一行卡片高矮参差。应为 `pack_propagate(False)`
- **扫描全程不重排列数**：`_on_list_configure` 开头 `if not self.has_scanned: return`，而 `has_scanned` 在整个扫描期间都是 False → 扫描中改变窗口宽度完全不响应、不重排；首扫建卡也用不上当前的真实宽度
- **卡片描边停留在旧尺寸**：`_schedule_shell_draw` 只响应前 3 次 `<Configure>`，启动期用完后，拉伸窗口时描边/高光/阴影永远停在旧尺寸（卡片边线断开、高光短线）

### 修复
- `_configure_columns`：缩列时同时 `uniform=""`，空列彻底不占宽
- `_add_row`：改 `pack_propagate(False)`；卡片高度与骨架屏统一为 `widgets.CARD_H`（骨架→真实卡片不再纵向跳动）
- 移除 `has_scanned` 早退，抽出 `_sync_cols()`；加两道前置判断（窗口未映射 / 宽度退化到单列以下）避免被布局中间态（实测 250、528）污染列数
- `_schedule_shell_draw`：改为 `after_idle` 防抖 + 尺寸未变直接跳过，拖拽窗口时描边始终贴合
- 卡片间距 `_add_row`(4,4) 与 `_relayout_cards`(6,5) 不一致 → 统一为 `CARD_GAP_X/Y`
- 描述换行宽度按 24px 量化 + 值未变跳过，减少拖拽时的文本重排抖动

### 同时修复（审计发现）
- **工具栏指标卡溢出**：宽度不足时 pack 会把统计卡压扁或挤出边界（1024px 下第一张被压到 64px、第二张越界裁切）→ 按剩余宽度三级降级（两张 / 一张 / 隐藏），1000–1650px 实测均不越界
- **搜索框内 Ctrl+A 误全选清理项**：Tk 在 Windows 上未给 Entry 绑 Ctrl+A，窗口级绑定接管 → 在搜索框按 Ctrl+A 会把所有清理项勾上，而框内文本毫无反应。现在输入框内改为全选文本
- **清理中快捷键仍能改勾选**：`_set_all` 缺 `cleaning` 守卫（`toggle_sel` 有，不一致）
- **选中描边在尺寸变化后被重置**：shell 重绘用默认描边色覆盖选中态 → 记录 `_current_border` 后重绘沿用
- 扫描 / 清理中切换分类由静默无响应改为 toast 提示
- 侧边栏选中竖条的首次绘制早于控件映射导致不显示；空列表时「全选」按钮图标尺寸与常态不一致（20 vs 17）
- 主题切换重建界面时复位 `_toolbar_w` / `_toolbar_stats_mode` / `_last_wrap`，否则同尺寸窗口下工具栏降级判断被跳过、窄窗口下统计卡溢出

### 验证
- 新增 `tests/test_layout_resize.py`：真实映射窗口 + 宽度变化，断言「停用列不占宽 / 同行卡片等高 / 描边贴合当前尺寸 / 选中描边保持 / 未扫描时列数也跟随宽度」
- 真实扫描 15,510 个文件 / 23 张卡，在 1024 / 1180 / 1300 / 1500 / 1650px、深色 + 浅色、以及反复切换主题后复核：列数随宽度在 3 列与 2 列间正确切换、停用列占宽 0、同行行高一致、工具栏不越界、扫描结束后按钮恢复实心色
- `selftest` / `test_regress` / `test_perf_features` / `smoke_gui_test` / `test_layout_resize` 全部通过

## v4.3.0（2026-09-12）Bug 猎杀 + 精致化

### Bug 修复（实测/审计发现）
- **particles 性能测试模块已崩**：`config` v4.0 换肤后缺 `C_BG_TOP/C_BG_MID/C_BG_BOT`，任何实例化 `AnimatedBackground`（含 `tests/test_perf_features.py`）必 `AttributeError` → 补渐变三段别名
- **扫描中输入搜索会吞掉列表（必现）**：`_apply_visible_rules` 把欢迎层盖到骨架屏/卡片上，扫完后列表仍藏在后面 → 忙时禁用搜索框 + `_do_search_change` 兜底直接返回
- **Tooltip 注册表泄漏**：只写不读的 `_registry` 强引用已销毁控件，跨扫描/跨主题切换越积越多 → 移除，生命周期跟随宿主
- **标题栏**：去掉标题里的作者后缀（更干净），源码运行也能显示任务栏/标题图标（`iconbitmap`，exe 本就有）；去掉状态栏 `🙂` 表情（跨设备渲染不一致显廉价）

### 精致化（截屏逐帧验收，深/浅双主题）
- **实心主按钮**（变化最大）：`GlassButton` 新增 `solid` 模式——近实心强调色 + 按亮度自动文字色（蓝底白字/琥珀底深字），终结原来 30% 混合在深色底上发灰、琥珀混成"橄榄泥"的廉价感；工具栏扫描/清理、欢迎页 CTA、对话框关闭/保存已切换
- **对比度系统性拉起**：图标胶囊底（头部/统计卡/步骤卡/清理卡）加深一档；详情对话框类型/版本徽章改白字+加深底；风险项"需确认"由纯色文字改为语义徽章
- README 版本号同步到 v4.3.0（之前停留在 v4.1.0）

### 验证
- 深/浅色欢迎页、扫描列表、文件夹详情对话框截屏验收
- `selftest` / `test_regress` / `smoke_gui_test` 全部通过

## v4.2.1（2026-09-12）扫描结果排序稳定化

### 用户反馈
"怎么每次扫描后的待清理项的排序都不同"

### 根因
- v4.2 改为多核并行扫描后，卡片按"谁先扫完谁先建卡"的完成顺序展示，而完成顺序每次随机 → 每次扫描卡片排序都不同
- v4.2 之前是串行扫描，天然按 `rules` 定义顺序建卡，所以排序稳定

### 修复
- `start_scan()` 记录规则原始顺序 `_rule_order`；`_finish_scan()` 收尾时（完成/取消两条路径都）调用新增 `_sort_cards_by_rule_order()` 按原始顺序重排一次（复用 `_relayout_cards` 做 grid 重排）
- 扫描中仍渐进展示（快），结束时一次性归位（稳）；`_apply_visible_rules`（分类/搜索过滤）本来就按 `rules` 顺序，不受影响

### 验证
- 打乱 `row_widgets` 后调用重排，顺序恢复为规则顺序
- 同一规则集连续两次真实 GUI 扫描，终态卡片顺序完全一致且等于规则顺序
- `selftest` / `test_regress` / `smoke_gui_test` 全部通过

## v4.2.0（2026-09-12）多核并行 + 感知流畅度（卡顿优化）

### 用户反馈
"总感觉用起来很卡不丝滑，能否通过增加动画变得不卡，或者多调用系统核心"

### 澄清
- **加动画不会让软件变快**——动画本身也要占用主线程，做多了反而更卡。
- 真正的"丝滑" = 后台多核干活 + 主线程减负 + 廉价感知反馈。本版按此组合优化。

### 真快（多核 + 少 syscall）
- **并行扫描**：`engine.scan_rules_parallel()`，path 类规则全并行（workers = min(16, CPU数)，本机 16 线程），SSD 上 30+ 条规则提速数倍；小规则不再被 deep/update 大遍历阻塞
- **快速遍历**：`os.walk + getsize` 改为栈式 `os.scandir`，`DirEntry` 一次拿到类型+大小，syscall 减半；deep/update 剪枝改为"不入栈"（整棵子树直接跳过）
- **并行删除**：永久删除模式大批量（≥500 文件）分块多线程删（workers ≤ 8），小批量沿用串行（避免线程池开销）；回收站模式保持串行（SHFileOperation 按目录批量的语义要求）
- **线程安全重构**：后台线程绝不直接碰 Tk（原来 `after` 跨线程在非 mainloop 下会 `RuntimeError` 卡死），一律 `queue.Queue` + 主线程 60ms 轮询；新老扫描/清理各有代际计数防串台

### 看着丝滑（廉价感知动画，主线程单卡 <0.3ms）
- **骨架屏**：点扫描瞬间即出 6 张占位 + 单一定时器呼吸（380ms 一 tick），不再"点击后冻住"
- **确定性进度**：扫描/清理进度按完成数推进（留 5% 给收尾建卡），替代纯"流动条"，等待不再焦虑
- **分批建卡**：完成回调合并为每帧最多 6 张（~50ms 一帧），40+ 张卡不再一次性淹没主线程，进度动画与滚动始终有时间片
- **入场呼吸描边**：新卡按序错开 0/28/56ms… 做 2 次描边闪光（纯 `itemconfig`，无 configure 级联），波浪式浮现
- **忙时降级**：扫描/清理/建卡期间 hover 与按钮动画降级为瞬时变色（无 after 链），结束自动恢复；图标加载由"每卡一线程"收敛为 2 线程共享池

### 验证
- `selftest` / `test_regress` / `smoke_gui_test` 全部通过
- GUI 实测：10 规则 × 30 文件扫描完成建卡 10 张、进度到顶、骨架撤除；取消路径保留部分结果正常结束

## v4.1.0（2026-09-11）去重 + 默认选中分级 + 风险提示

### 用户反馈
"英伟达着色器缓存计算了两次，在第三方深度清理里还计算了一次。默认不要全选，默认选上不重要的选项。如果用户要选上重要的选项告诉他会发生什么事情"

### 根因
- `deep_apps` 全量遍历 AppData/ProgramData 下的 cache/temp/logs，而 nvidia/amd 等专项规则的目录正好落在该范围内 → 同一文件被两个规则各计一次，总量虚高
- `_add_row(rule, selected=True)` 默认全选，回收站/着色器缓存等需确认项也被默默勾选

### 修复
- **去重**：`build_rules()` 收集全部专项 path 规则目录存入 deep 规则的 `exclude_prefixes`；`scan_deep_rule()` 整棵子树跳过已覆盖目录（专项与 deep 零重叠已验证）
- **默认选中分级**：`rules.CAREFUL_WARN` 定义 13 项需确认项（回收站/预读取/缩略图/三家着色器缓存/Steam 下载/EA 登录态/OBS 配置/Adobe 日志与媒体缓存/深度清理/更新安装包），`default_on=False`；其余安全项默认勾选
- **风险告知**：风险卡片底行显示 `⚠ 需确认`（悬停 Tooltip 看后果）；清理确认框逐条列出已勾选风险项的后果（如"着色器缓存删除后游戏首次运行需重新编译，会卡顿、加载变慢"）

### 验证
- 合成目录验证：无排除时 2 文件 → 有排除后仅未知应用文件被计入；真实规则 deep 自带 32 条排除前缀
- GUI 验证：安全卡默认 on、风险卡默认 off、`⚠ 需确认`标识存在、显式 selected 参数仍优先
- `smoke_gui_test` / `test_regress` / `selftest` 全部通过

## v3.0.4（2026-08-05）毛玻璃四周透出恢复

### 用户反馈
"毛玻璃半透明效果只有最上面还有，其他地方的毛玻璃半透明效果消失了"

### 根因（v3.0.2 改坏的）
- v3.0.2 把 `_build_shell` 的 `self.content` 从 transparent 改成 `fg_color=C_BG`
- content 用 `pack(fill="both", expand=True)` **铺满整个窗口客户区**
- 结果：毛玻璃仅在窗口外框 0px（被 content 完全覆盖）+ 系统标题栏（DWM 自己的 acrylic）
  → 用户看到"只有最上面还有效果，其他地方都消失了"
- v3.0.2 的错误推理：「content 不透明后毛玻璃仅在最外层边距（padx=16）透出」
  ——但 content fill=both expand 已经占满整个窗口，没有"最外层边距"裸露

### 正确修复
- **content 恢复 transparent**（v3.0.0 原状）
- 防伪影依靠 `_build_list_area` 的 scroll `fg_color=C_BG`（v3.0.2 已正确实施）：
  卡片圆角外区域 = list_container (transparent) → scroll (C_BG) → 不透明，零伪影
- 边距毛玻璃区域：header 上 16px / body 左右 16px / status 下 16px / main 与 sidebar 之间 12px
  全部由 content (transparent) → 窗口键色 → DWM acrylic 透出
- 对话框 content 本来就是 transparent（v3.0.1 起），list_frame 也已 C_BG（v3.0.2），无需改动

### 验证
- PIL ImageGrab 截图：开启毛玻璃时窗口四周（上下左右）全部透出桌面背景+任务栏；
  卡片/面板边缘干净无紫边；统计卡小字完整显示；关闭时纯色外观不变

## v3.0.3（2026-08-05）统计卡副标题完整显示

### 用户反馈
"统计卡副标题清晰可读下面的小字还是看不见，因为这个表头太矮了，没显示完全"

### 根因
- 工具栏固定 height=72，inner pady=12 → 内容区仅 48px
- 统计卡原始布局：icon width=22 pady=10（≈42px）+ col_c pady=8 + 14pt bold（≈19px）+ 10pt（≈14px）= ≈49px
- 49px > 48px → 副标题（第二行）被工具栏底部裁剪；DPI 缩放 125%/150% 时溢出更严重

### 修复
- icon：width 22→18，pady 10→8，image 20px→18px（≈34px）
- col_c：pady 8→3，padx 14→12（≈39px）
- 统计卡总高 39px，比 inner 内容区 48px 留 9px 余量；DPI 缩放下仍完整可见
- 主值保持 14pt 粗体（醒目），副标题保持 10pt + C_TEXT_DIM（对比度足够）

### 验证
- 编译通过
- PIL ImageGrab 放大截图统计卡区域：两行「10,747 / 已发现文件」「9.14 GB / 预计可释放」均完整可见

## v3.0.2（2026-08-05）修复毛玻璃紫边/设置滚动/统计卡小字

### 用户反馈后修的
- **「卡片边缘有紫色，不好看」**：v3.0.1 开启毛玻璃时 CTk 圆角控件（卡片/行）在
  透明窗口上有边缘伪影（圆角外透出背景色 → 紫边），与「平滑过渡、正常边缘」
  相悖。v3.0.2 修复：
  - 毛玻璃**默认关闭**（DEFAULT glass_mode False）
  - 即使开启毛玻璃，列表/对话框的滚动区固定 `C_BG` 不透明 → 圆角控件
    圆角外区域显示 C_BG（不透明），毛玻璃仅在最外层窗口边距（padx=16）
    透出 DWM 模糊背景；既保留「缝隙毛玻璃」效果又无任何圆角伪影
  - 关闭毛玻璃时正确清除 `-transparentcolor` 残留
- **「设置没有滑动按键，看不到下面的内容」**：v3.0.1 设置窗口 520x540
  内容（主题+回收站+毛玻璃+日志+按钮）总高 ≈ 600+ 超出窗口高度，固定
  resizable=False 且无滚动 → 日志卡片和保存/取消按钮被裁剪看不到。
  v3.0.2 重构：选项卡片放入 `CTkScrollableFrame`，窗口改为 520x560，
  滚动条右侧可见，无论内容多少都能查看全部。
- **「最上面清理多少项目、多少内存下面的小字看不见」**：v3.0.0/v3.0.1
  统计卡副标题「已发现文件」「预计可释放」用 `C_TEXT_FAINT` (#64748b)
  在 `C_PANEL` (#111827) 上对比度太低，几乎不可见。v3.0.2 提升为
  `C_TEXT_DIM` (#94a3b8)，字号 9→10，清晰可读。

### 涉及文件
- config.py（VERSION v3.0.2，glass_mode 默认 False）
- app.py（_build_list_area 滚动区 fg→C_BG；统计卡副标题 C_TEXT_DIM + 字号 10）
- dialogs.py（SettingsDialog 重构为「固定 header + scroll + 固定 footer」三段式；
  _BaseDetailDialog._build_list 滚动区 fg→C_BG；毛玻璃开关提示文字更新）

### 验证
- py_compile + selftest / test_regress / smoke_gui_test 全绿
- PIL ImageGrab 截图：默认毛玻璃关闭时所有面板边缘干净无紫边；毛玻璃开启时
  桌面背景透过但卡片边缘依然干净；设置对话框可滚动看到所有卡片与底部按钮；
  统计卡小字清晰可见

### 核心改动
- **窗口缝隙毛玻璃**（用户要求「缝隙处增加半透明毛玻璃」）：
  - `glass.py` 的 `apply_acrylic`（DWM DWMWA_SYSTEMBACKDROP_TYPE / Win10 acrylic blur）应用到主窗口与所有对话框
  - 窗口背景真半透明 + 内容面板（头部/侧边栏/工具栏/状态栏/卡片）保持不透明 → **边距与卡片间隙透出系统级 Acrylic 模糊背景**，内容区域清晰可读
  - 设置项「窗口毛玻璃（缝隙半透明效果）」可开关，默认开；旧系统/不支持自动回退纯色
  - 关闭时正确清除 `-transparentcolor` 残留（避免颜色诡异）
- **卡片选中强调条**：选中卡片左侧 3px 圆角 accent 竖条，比仅边框变化更直观
- **进度条流动动画**：扫描/清理时 `CTkProgressBar.mode="indeterminate"`，条纹流动；结束自动回 determinate 显示百分比
- **清理残留 emoji**：卡片文件数前的 📄 替换为 file 线性图标
- **设置对话框主题分段选中态实时刷新**：v3.0.0 实现时 `_select_theme` 只设 StringVar 视觉不变；v3.0.1 给 GlassButton 加 `set_accent()` 重算配色，点击「浅色/跟随系统/深色」即时切换高亮
- **GlassButton 配色逻辑抽出 `_compute_fg(accent)` + `set_accent(accent)`**：便于运行时切换主题色（不影响现有 init 行为）

### 验证
- py_compile + selftest / test_regress / smoke_gui_test 全绿
- PIL ImageGrab 截图（沙箱桌面背景透出紫红色发光边，证明 DWM 真毛玻璃生效）：
  - 主窗口边距、卡片间隙透出模糊背景
  - 选中卡片左侧强调条（vs 未选中无）
  - 文件数图标：file 线性图标替代 📄
  - 设置对话框：主题分段选中态（深色高亮）+ 新增毛玻璃开关 + 每卡片边缘的紫色发光边

### 涉及文件
- config.py（VERSION v3.0.1 / glass_mode 默认 True）
- widgets.py（GlassButton._compute_fg + set_accent）
- app.py（_apply_backdrop 毛玻璃版 / 卡片选中强调条 / 文件数图标 / _start_progress_flow / 扫描清理 worker 去掉 per-rule set_progress）
- dialogs.py（_BaseDetailDialog / SettingsDialog 毛玻璃版 / 新增 _build_glass_card / _select_theme 刷新分段按钮）

### 核心改动
- **统一线性图标系统**：用 `@tabler/icons` 矢量源 + sharp 栅格化生成 PNG，替换全程序 emoji（🧹📄💾🔍🗑☐☑⚙⏻）与字符符号（▣◎◇）。明暗双变体（#a5b3cb 暗主题 / #53617a 亮主题）+ 多尺寸（18/20/22/24px），全程序视觉一致
  - 工具：tools/make_ui_icons.js（148 个 UI 图标）、tools/make_svg_icons.js（42 个规则图标，按分类着色：system #60a5fa / browser #22d3a0 / dev #38bdf8 / game #a855f7 / media #f472b6 / cloud #06b6d4 / driver #94a3b8 / deep #a78bfa）
  - 品牌图标：Chrome / Edge / Firefox / Opera / Discord / Slack / VS Code / npm / Python / Steam / Spotify / Adobe / AMD / Dropbox / 百度网盘 / 微信等均用 tabler 品牌线框图
  - widgets.py 新增 `ui_icon(name, size)` / `rule_icon_photo(key, size)`（PhotoImage 缓存 + 智能回退最近源尺寸）+ `Tooltip`（玻璃气泡悬浮提示）

### 布局重构
- **紧凑头部**（84px）：应用图标 + 标题 + 版本徽章 + 副标题；右上角三个 44×44 图标按钮（主题/设置/退出）+ Tooltip 提示
- **左侧分类导航侧边栏**（216px）：搜索框 + 全部项目 + 系统垃圾/浏览器/应用缓存/开发工具/游戏平台/媒体工具/云盘/驱动显卡/深度扫描/更新安装包；每项实时显示文件数 / 体积；点击过滤卡片列表
- **搜索**：侧边栏搜索框按名称/描述实时过滤卡片（与分类过滤组合）
- **工具栏**：核心（扫描/清理/取消）| 编辑（全选/全不选）+ 统计卡（已发现文件数 / 预计释放空间），设置/退出已上移头部，工具栏更聚焦主操作
- **卡片**：slim 150px 高；checkbox + 线性图标 + 名称 + 体积 + 描述 + 分类徽章 + 文件数 + 📂 打开按钮（带 Tooltip）；深/更新类型额外显示「查看归属/查看安装包」按钮

### 交互优化
- **键盘快捷**：Enter / F5 启动扫描；Ctrl+A / Ctrl+Shift+A 全选 / 全不选
- **焦点环**：GlassButton 按 Tab 导航时显示 2px 圆角描边（C_PRIMARY_GLOW 暗主题 / C_PRIMARY 亮主题）
- **Toast 轻量通知**：扫描完成 / 清理完成 / 未发现垃圾 / 取消等非阻塞反馈替换原 mb.showinfo；右上角玻璃气泡 + alpha 渐变动画；安全确认（清理）仍用原生对话框
- **主题三态**：浅色 / 深色 / 跟随系统（darkdetect），点击主题图标循环切换；设置对话框新增主题分段控件
- **勾选状态跨过滤/主题保留**：新增 `self._sel_state` 字典；切换分类或主题后卡片复选框状态保持

### 代码质量
- **dialogs.py 提取 `_BaseDetailDialog`**：消除 FolderDetail 与 PackageDetail 两对话框 ~400 行布局代码重复
- **SettingsDialog 重做**：玻璃分组卡片 + 主题分段控件（浅色/跟随系统/深色）+ 回收站模式 + 日志路径
- **widgets.py**：`make_badge` 统一徽章工厂；GlassButton 支持键盘焦点环
- **icons.py**：暴露 `resource_dir()` 公共函数（之前内部别名）
- **rules.py**：每条规则新增 `cat` 字段（10 个分类）供侧边栏导航
- **config.py**：VERSION v3.0.0；`CURRENT_THEME` 全局；`detect_system_theme()` 函数（darkdetect）

### 验证
- py_compile + selftest / test_regress / smoke_gui_test 全绿
- PIL ImageGrab 截图确认：暗色/亮色主题均渲染完美（侧边栏分类+卡片+统计卡+工具栏图标全部正常）

- **拉大卡片与背景色差**：dark 主题 C_GLASS #161b2b→#1d2438、C_GLASS_2 #1a2033→#232b42、C_GLASS_BORDER #2f3a55→#3d4d75（卡片与背景亮度差 39→68，明显浮起）；light 主题 C_GLASS_BORDER #d7e1f2→#c3d1e9（边框加深可见）
- **卡片加玻璃厚度质感**（make_glass_card）：after(60) 在卡片内部 canvas 画两条柔和明暗带 —— 顶部高光（dark 混白 0.06 / light 混边框色 0.45 ≈ 淡蓝反光线）、底部微暗（混黑 0.025~0.045），模拟磨砂玻璃片的厚度与反光，纯色背景上半透明质感可见
- **light 按钮加强淡彩**：accent 0.14+白 0.05 → 0.18+白 0.03（与白面板差 50→66），hover 变深 0.07 保留
- 验证：py_compile + selftest / test_regress / smoke_gui_test 全绿；PIL 截图确认 dark 卡片明显亮于面板、light 卡片有淡蓝高光与加深边框

## v2.7.9（2026-08-05）按钮去边框锐化 + 全选/全不选图标状态联动 + light 淡彩玻璃

- **修按钮边框锐化**：v2.7.8 加的 1px 高光边框在浅色背景与卡片内仍显锐，去掉（border_width=0），改为玻璃片底色 + 顶部柔和高光条（canvas 画 3px 矩形，mix 白 0.10，x 内缩 6px 避开圆角弧），营造磨砂玻璃顶部反光，全深色主题都能看清
- **修全选/全不选按钮勾勾没变化**：原本 ☑/☐ 是静态装饰，点击后无反馈。新增 `_refresh_sel_buttons()`，按钮图标随全局选中状态联动：
  - 全选按钮：全部选中 → `☑ 全选`（实勾，已是全选态）；否则 → `☐ 全选`
  - 全不选按钮：全部未选 → `☐ 全不选`（已清空）；否则 → `☒ 全不选`（叉框，点击清空）
  - 在 `_set_all` / `_refresh_card_state` / `_add_row` / `start_scan` 清空行时调用
- **light 主题按钮半透明看不出来**：之前按钮 base = mix(面板, accent, 0.08) + 白 0.15 → 几乎纯白（与白面板差 13 亮度），看不出玻璃层次。改为 mix(面板, accent, 0.14) + 白 0.05 → 淡彩玻璃（与白面板差 50+ 亮度），hover 变深（macOS 浅色行为保留）
- **顶部高光条同步**：hover 时随底色提亮自动变亮，disabled 时同步变暗（configure 拦截 state → `_sync_hl`）
- 验证：py_compile + selftest / test_regress / smoke_gui_test 全绿；PIL 截图确认：dark 下按钮明显亮于面板（层差 160+），light 下按钮为可辨识的淡彩玻璃；全选/全不选图标点击后明显切换

## v2.7.8（2026-08-05）修 glass 残留 bug + iOS/macOS 玻璃按钮重做

- **修复 `subprocess is not defined`**：engine.open_in_explorer 用 subprocess 但文件头部漏 import；点击卡片📂后真正调用到此函数立刻 NameError 被弹窗"打开失败"——上轮只补了 app.py 的 import，engine.py 漏补，已加 `import subprocess`
- **背景改为固定不透明**（用户要求后半透明只做在按钮上）：主窗口 + FolderDetail / PackageDetail / SettingsDialog 三个对话框的 `_apply_backdrop` 全部改为纯色背景；彻底移除 `apply_window_backdrop` 调用与 `from glass import ...`（glass.py 保留供将来）
- **GlassButton 视觉重做（iOS 26 / macOS 风格）**：
  - 去掉横贯按钮的顶部反光条 tk.Frame（用户反馈"鼠标放在按键上矩形框住文字"）
  - 真正的根因：CTkButton._on_enter 把文字标签 bg 设成 hover_color，但动画只改 inner_parts，两者不同步 → 文字被一层底色矩形框住。`_apply_look` 现在同步更新 `_text_label` / `_image_label` 的 bg
  - 配色按主题分支：dark 面板下玻璃片向白提亮（比面板明显亮一档，半透明浮起感）；light 面板下玻璃片接近白（accent 0.08 + 白 0.15），hover 变深（macOS 浅色真实行为）
  - 加 1px 细高光边（mix 面板与 C_GLASS_BORDER 0.5），磨砂玻璃边缘
- **卡片网格过渡**：选中边框 `accent × 0.45` 改为 `mix(C_GLASS_BORDER, accent, 0.35)` 柔和化（用户反馈"网格边缘彩色的线条"太花）；`bind_hover` fg_color 加 8 帧平滑过渡动画，不再瞬间跳变
- 验证：py_compile 全过；selftest / test_regress / smoke_gui_test 全绿；PIL ImageGrab 截图确认 dark/light 主题背景不透明、按钮玻璃感、无矩形框住文字

## v2.7.7（2026-08-05）统一按钮规范 + 功能分层 + 修复资源管理器打开无效

- **修复「点击卡片在文件管理器中展开无效」**：主界面卡片「📂」按钮调用 `open_in_explorer`，但 v2.7.0 模块化拆分时 app.py **漏了该导入**，点击即抛 NameError 被静默吞掉、全部无效 —— 已补导入（engine 层函数本身正常）
- **毛玻璃按钮全覆盖**：新增统一玻璃按钮工厂 `glass_btn`（widgets.py），主界面头部「亮色/暗色」、卡片内「📂/📁 查看归属/📦 查看安装包」、全部对话框按钮（清除/全选/反选/全部展开/全部收起/上一页/下一页/关闭/保存/取消）从普通描边 CTkButton 全部换成 GlassButton 玻璃质感
- **统一按钮规范，消灭"拼接感"**：一套规范 4 档 —— 主操作（lg：高 44 圆角 12 14pt 粗体 宽 168）/ 工具栏次级（md：高 44 与主操作完全齐平）/ 对话框（dlg：高 36 圆角 10）/ 卡片内（sm：高 28 圆角 9 自适应宽）；图标+文字一律前置组合，纯文字按钮补齐图标（全选 ☑、全不选 ☐、退出 ⏻）
- **工具栏功能分层**：核心操作（扫描/清理/取消）| 编辑操作（全选/全不选）| 系统操作（设置/退出）三组独立容器；组内间距 8-10px 固定、核心↔编辑组间距 28px 固定、系统组贴右弹性分隔 —— 不再挤成一团或左右甩开
- **GlassButton 增强**：`parent_bg` 参数（卡片内按钮与卡片同底色融合）；disabled 状态同步变暗底色（CTkButton 默认只变暗文字）
- 验证：py_compile 全过；selftest / test_regress 全绿

## v2.7.6（2026-08-05）iOS 玻璃质感全面统一

- **GlassButton 强化**：去掉白色边框（v2.7.5 在浅色背景上变成线框按钮），混合比例 TINT 0.20→0.45、hover_fg 0.55→0.65 → 真正像"面板上浮起的实心玻璃片"
- **工具栏所有按钮统一 GlassButton 玻璃风格**（按用户要求"按键……都是毛玻璃效果"）：扫描（蓝）/清理（橙）/取消（红）/全选（蓝）/全不选（灰）/设置（灰）/退出（红）——全部实心玻璃质感，无线框
- **去掉设置中的"毛玻璃背景"开关**（按用户要求"不要设置毛玻璃选项，直接就是毛玻璃"）：iOS 玻璃质感由 GlassButton 与 make_glass_card 默认承载，不再做窗口级透明
- 验证：截图确认 dark/light 主题下所有按钮都是实心玻璃色块；test_regress/smoke 全绿

## v2.7.5（2026-08-05）修复点击响应 + 设置对话框 + 玻璃按钮可见度

- **修复「多点几次才有反应」**：GlassButton 重写 `_on_enter/_on_leave` 时未调 `super()`，导致 CTkButton 的 `_mouse_inside` 状态得不到维护，`_on_release` 判定为 False 不触发 command——现改为先调 `super()._on_enter(_e)/_on_leave(_e)` 再启动动画，单击 100% 命中、连击每次都生效
- **修复「设置空白页」**：v2.7.1 给 FolderDetail/PackageDetail 加了 `_apply_backdrop` 方法，但 **SettingsDialog 漏了**，且之前一次错误的 Edit 还把它定义错位吞掉了 UI 构建代码——现内联毛玻璃调用、UI 代码回到 `__init__`；截图验证设置对话框完整渲染（回收站/毛玻璃/日志三个卡片 + 保存/取消）
- **修复「半透明效果不明显」**：GlassButton 的 `_base_fg` 改为基于按钮所在面板色 `C_GLASS_2` 混合（而非窗口 `C_BG`，否则与工具栏面板色不匹配看不出层次），混合比例 TINT 提升到 0.35，并加 0.18 透白色的微边框 → 真正像"面板上浮起的玻璃片"
- 验证：Enter 后 `_mouse_inside=True` ✓；单次点击 hits=1、连击 3 次 hits=3 ✓；test_regress/smoke 全绿
- 版本 → v2.7.5

## v2.7.4（2026-08-05）修复玻璃按钮点击无反应

- **修复「点击开始扫描没反应」**：GlassButton 顶部反光条原是 CTkLabel，其内部 canvas 会吞掉鼠标点击（按钮上部约 16px 区域点了没反应）——改用原生 `tk.Frame` + `bindtags` 穿透（点击事件传播到按钮 canvas 触发 command），并让反光条绑定 CTkButton 的 Enter/Leave（维持 `_mouse_inside` 状态，否则 `_on_release` 不会触发命令）
- **修复悬停亮化不生效**：CTkButton 的 hover 变色通过 canvas `inner_parts` item 实现（非 `fg_color` 属性），动画改为直接更新 `inner_parts`，悬停时按钮背景真实变亮
- 验证：真实鼠标事件（win32）点击反光条区域 0→1 次命中；event_generate 完整点击流命中；test_regress / smoke_gui_test 全绿
- 版本 → v2.7.4

## v2.7.3（2026-08-04）玻璃按钮 + 背景恢复不透明

- **新增 iOS 风格玻璃按钮（GlassButton）**：半透明底色（以窗口背景为主混入强调色）+ 悬停顶部反光动画（背景平滑变亮 + 白色高光条逐渐显现，约 110ms 过渡，Enter/Leave 双向平滑）——「开始扫描」「清理选中」两个主按钮已启用
- **窗口背景恢复不透明**：按用户需求「背景不变」，`glass_mode` 默认改为关闭（设置里仍可手动开启窗口级毛玻璃）；同步重置了本机 settings.json 中的旧值
- 技术：`GlassButton` 位于 widgets.py（CTkButton 子类，禁用默认 hover 突变由动画接管；反光条用白色混合色模拟高光，兼容明暗主题）
- 版本 → v2.7.3；测试全绿（test_regress / smoke_gui_test），反光动画进度验证 _t=1.0

## v2.7.2（2026-08-04）毛玻璃可见性修复

- **两个根因 bug**（导致 v2.7.1 用户看到"没什么变化"）：
  1. Tk `winfo_id()` 返回内部子窗口句柄，DWM/WCA 需要顶层 HWND——新增 `_top_hwnd()` 用 `GetAncestor(winfo_id(), GA_ROOT)` 取真正顶层；验证 DwmSetWindowAttribute 之前返回 E_HANDLE（0x80070006），现在返回 0（成功）
  2. `make_window_transparent` 用 `configure(fg_color=)` 仅 customtkinter 支持，原生 tk Toplevel 抛 TclError 被吞导致透明色没设上——改为先试 `fg_color` 再 fallback `bg`
- 用 PIL ImageGrab + 鲜艳色块画布做可视化验证：确认窗口背景**真的半透明**（能看到背后应用/桌面），满足"看到软件后面应用的背景颜色"需求
- 版本 → v2.7.2；测试全绿（selftest / test_regress / smoke_gui_test），exe 13.84MB 重新打包覆盖

## v2.7.1（2026-08-04）毛玻璃重构 + 图标修复 + 移除粒子

- **修复真实应用图标消失**：v2.7.0 拆分时 app.py 漏 `import tkinter as tk`，图标线程中 `tk.PhotoImage` 抛 NameError 被吞，导致卡片永远只显示字符图标 —— 已修复，应用图标恢复显示
- **移除粒子特效**：主窗口与全部对话框不再创建粒子背景（滚动节流路由、按钮爆发、完成庆祝一并移除）；`particles.py` 保留供性能测试（`tests/test_perf_features.py` 仍 ALL_PASS）
- **真毛玻璃（iOS 风格半透明）**：新增 `glass.py`，用系统级 Acrylic/Mica 实现——窗口背景设为透明键色 + `DwmSetWindowAttribute(DWMWA_SYSTEMBACKDROP_TYPE)`（Win11）/ `SetWindowCompositionAttribute`（Win10）模糊窗口背后的应用，配合色调叠加，可隐约看到背后内容（类 iOS 毛玻璃）
  - 主窗口与文件夹归属 / 安装包 / 设置对话框全部应用
  - 设置新增「毛玻璃背景」开关（`glass_mode`，默认开，持久化到 settings.json）；系统不支持或关闭时自动回退纯色背景
  - 主题切换时按当前主题色调重新应用
- 版本迁至 `config.py` VERSION = "v2.7.1"；测试全绿（selftest / test_regress / smoke_gui_test / test_perf_features）

## v2.7.0（2026-08-04）模块化重构 + 目录整理

- **模块化拆分**：3646 行单文件 `main.py` 按职责拆为 8 个模块 + 薄入口：
  - `config.py`（常量/主题/路径/用户设置/日志）、`rules.py`（垃圾分类/规则构建）、`engine.py`（扫描/清理引擎，无 GUI 依赖可独立测试）、`icons.py`（图标提取）、`particles.py`（动画内核）、`widgets.py`（通用 UI 部件）、`dialogs.py`（详情/设置对话框）、`app.py`（主窗口）
  - 颜色常量改为动态 `config.C_*` 访问：主题切换时 `apply_theme` 更新 config 全局，所有模块即时生效（配合重建 UI）
  - `main.py` 保留为启动入口 + 测试兼容导出（`python main.py` 与既有测试脚本无需改动）
- **目录整理**：测试脚本统一移入 `tests/`（selftest/回归/性能/冒烟，均已加项目根 sys.path 引导）；图标生成脚本移入 `tools/`；README 目录结构与「自定义与迭代」同步更新
- **验证**：py_compile 全过；selftest / test_regress / test_perf_features（ALL_PASS）/ smoke_gui_test（含明暗主题切换）全绿；PyInstaller 打包验证 8 模块全部进入 PYZ
- 版本号迁至 `config.py`（VERSION = "v2.7.0"）

## v2.6.0（2026-08-04）安全 + 体验增强

- 删除到回收站（可恢复）模式：设置中可开关（默认永久删除），开启后清理经 `SHFileOperationW(FOF_ALLOWUNDO)` 删除进回收站、误删可恢复（按父目录分组批量调用摊薄开销）；清理确认框按模式给出不同风险提示
- 扫描/清理可中途取消：工具栏新增「✕ 取消」按钮（运行中启用），协作式取消（`threading.Event`），最快在下一个检查点生效；取消扫描保留已扫结果，取消清理展示已释放部分且不自动重扫
- 日志：记录扫描/清理结果与每个删除失败文件的路径（`%LocalAppData%\C盘清理工具\cleaner.log`），便于排查与报 bug
- 设置持久化：回收站模式与主题偏好保存到 `settings.json`，重启不丢；工具栏新增「⚙ 设置」入口（回收站开关 + 日志路径说明）
- 技术：`scan_*` 扫描函数与 `clean_files` 新增可选 `cancel_check` 参数（默认 None，向后兼容 selftest）；`_set_controls` 对取消按钮反向管理

## v2.5.3（2026-08-04）代码审查 bug 修复

- 修复「缩略图缓存」等非递归规则永远扫不到文件：`scan_path_rule` 的 pattern 匹配原为 `startswith(pat.replace("*",""))`，对 `thumbcache_*.db` 会退化成前缀 `thumbcache_.db`，真实文件名 `thumbcache_256.db` 不匹配 → 改用标准 `fnmatch` 通配符匹配
- 删除重复的 `_detect_refresh_rate` 定义（旧版依赖 Python 3.13 已移除的 `ctypes.wintypes.DEVMODEW`，属死代码，被新版静默覆盖）
- 修复真实应用图标「异步加载」名不副实：原实现线程只做 `after(0,...)` 调度，真正的图标提取（LoadLibrary + GetDIBits + zlib 编码）仍在主线程执行，首次扫描会卡 UI —— 改为 worker 线程完成提取，主线程仅创建 PhotoImage 并更新徽章
- 补齐关闭守卫：`_scan_worker` / `_clean_worker` 循环与 `_finish_scan` / `_finish_clean` 在窗口关闭后不再操作已销毁控件（与 `_sync_main_selection` 行为一致）

## v2.5.2（2026-08-03）图标清晰度 + 滚动体验再优化

- 系统类内置图标全面改用矢量 SVG 源：从 npm @tabler/icons 下载并以 sharp 栅格化为 64px 透明 PNG，统一强调色 #60a5fa 描边，零锯齿（消除 cleanmgr 32px 源上采样的「图标模糊」问题）。语义映射：win_temp/user_temp → brush（清扫刷）、prefetch → gauge（仪表）、wsus → download、delivery → package、wer → alert-triangle、winlogs → file-text、crashdumps → bug、recycle → recycle、thumb → photo；SVG 源文件保存在 `icons/svg/` 便于日后换色/换风格
- 滚动割裂感彻底修复：滚动期间完全停止背景粒子渲染（之前是每 4 帧渲染一次），调度间隔降到 33ms（~30fps tick，仅统计不渲染），把主循环全部让给滚动事件
- 删除过时的 make_system_icons.py（已被 SVG 路径取代）

## v2.5.1（2026-08-03）日常体验打磨

- 修复显示器刷新率探测：原实现依赖 `ctypes.wintypes.DEVMODEW`（Python 3.13 已移除）静默失败，导致 165Hz 显示器永远被识别为 60Hz —— 改为手工定义结构体，立即返回真实刷新率
- 默认主题切换为日间模式（按用户偏好）
- 解决快速上下滑动割裂感：全局鼠标滚轮路由到当前窗口背景动画，滚动期（250ms）内背景仅每 4 帧渲染一次（165Hz→41fps），把主循环让出给滚动
- 系统类内置图标重生：从 cleanmgr.exe（32px 资源）以 LANCZOS 重缩到 64px；recycle/thumb 改用 shell32/imageres 256 PNG 矢量 → 64 LANCZOS
- 运行时图标提取升级：`extract_app_icon_png` 默认 64，优先 LoadLibrary+LoadImage 取指定尺寸原生资源，缩放改双线性（消除最近邻的锯齿与块感），保留 ExtractIconExW 回退
- `--perf` 叠加层配色改为跟随主题

## v2.5.0（2026-08-03）165Hz 高性能渲染优化

- 移除 30fps 固定上限：自动探测显示器刷新率并以之为目标帧率（上限 165Hz），perf_counter 精确帧节拍 + 绝对相位自修正，无累积漂移
- 帧率无关物理：粒子/爆发速度改为 px/s 时间基准，任意帧率下动画速度恒定
- 渲染内核重写：平行数组 + sin 查找表 + 量化脏重绘（仅像素级变化才更新 canvas，高帧率下 Tk 脏区缩小 90%+），爆发粒子对象池复用（消除每帧 create/delete）
- 自适应画质看门狗：帧耗时持续超预算自动降粒子（46→12 下限）、有裕量自动恢复，低配机器不掉帧；窗口最小化/不可见时自动降到 5fps 省 CPU
- Windows 定时器精度提升（timeBeginPeriod(1)），after() 可稳定到 6.06ms
- 内置 FPS 表 + `--perf` 叠加层；`--fps N` 手动覆盖目标帧率

## v2.4.4（2026-08-03）代码审查修复

- Bug 修复：二级选择过滤按路径匹配时未做大小写归一化，Windows 下盘符/目录大小写不一致（C:\App vs c:\app）会导致选中文件夹的文件被漏清 —— 新增 `_normcase` 统一比较
- 健壮性：主窗口关闭时标记 `_closing`，避免关闭流程中二次联动操作已清空的控件；图标异步加载前检查控件是否仍存在（winfo_exists），消除主题切换竞态噪音

## v2.4.3（2026-08-03）图标内置打包，跨机器可用

- 图标不再依赖本机安装路径：28 类应用/系统图标（Chrome/Edge/微信/Steam/NVIDIA/回收站等）已下载并打包进 exe，任何电脑运行都显示真实图标（之前按本机 exe 路径提取，换机失效）
- 图标来源：simple-icons 官方品牌 SVG（sharp 转换 64x64 透明 PNG）+ DuckDuckGo favicon + Adobe 官网 favicon + Windows shell32.dll/cleanmgr.exe 系统图标
- 加载策略：优先读 exe 内置 icons/ 资源（sys._MEIPASS），未内置才回退本机提取
- 打包：build.bat 已加 `--add-data "icons;icons"`
- 聚合类（深度扫描 / 安装包）仍保留类别字符图标

## v2.4.2（2026-08-03）图标覆盖补全 + 双向联动修正

- Bug 修复：二级详情「取消全选」后主菜单取消勾选，但「再次全选」时主菜单未恢复 —— 改为双向同步：全取消取消勾选 / 有选中恢复勾选
- 图标补全：系统类清理项（临时文件/回收站/更新缓存/错误报告等）使用 Windows 自带工具图标（cleanmgr.exe / shell32.dll 索引），NVIDIA/AMD/Intel 着色器缓存使用显卡控制软件图标；dll 图标索引候选支持「路径:索引」语法
- 真实应用图标仍仅对已安装应用生效，未安装的应用保留原类别字符图标

## v2.4.1（2026-08-03）二级选择联动 + 真实应用图标

- Bug 修复：二级详情（文件夹归属 / 软件更新安装包）中取消全选后，主菜单对应清理项的勾选状态联动取消，避免「主菜单仍勾选但实际无文件可清理」的状态不一致
- 新功能：主菜单清理项卡片显示真实应用图标（从已安装应用 exe 提取，如 Chrome/Edge/微信/Steam 等；未安装的应用保留原类别字符图标）。纯标准库实现（Shell32 + GetDIBits + PNG 自编码），不引入 PIL，打包体积不变
- 图标异步加载：后台线程提取编码，主线程更新 UI，扫描不卡顿

## v2.4.0（2026-08-03）GUI 视觉重构

- 清理项卡片全面重做：更大圆角 + 图标徽章淡色底 + 分类胶囊徽章 + 选中态高亮边框（勾选后卡片边框随类别强调色点亮）
- 头部重做：应用图标徽章 + 版本徽章 + 双统计卡（已发现垃圾文件 / 预计可释放）
- 工具栏：毛玻璃面板化 + 主操作按钮放大圆润 + 分隔线区分主/辅操作
- 状态栏：进度百分比实时显示 + 更精的进度条与状态文案
- 空状态指引卡与详情对话框（文件夹归属 / 安装包）同步美化，风格全应用统一
- 技术：新增 `_mix_color` 颜色混合工具（生成淡色底徽章）、`_refresh_card_state` 选中态同步、`_set_progress` 统一进度更新入口

## v2.3.4（2026-08-03）GUI 体验优化

- Bug 修复：响应式列数统一为 340px 目标列宽 / 1-4 列自适应（原注释与实现不一致）；详情对话框标题区改为左标题+副标题两行布局，修复窄窗错位；路径/描述文本 wraplength 随窗口与列宽动态更新，修复溢出；主窗口关闭协议（停止粒子循环）；扫描/清理中禁用退出；相同详情对话框不再重复打开（已打开则置顶）；主题切换自动关闭旧配色对话框
- 美化：状态栏毛玻璃面板 + 状态指示灯；空状态垂直居中 + 三步指引卡片；清理项卡片图标圆形徽章 + 加大详情按钮点击区；对话框搜索区拆两行
- 交互：清理项卡片整体点击切换勾选（hand2 光标）；扫描/清理实时显示当前项进度 (i/n)；对话框搜索框自动聚焦 + ESC 关闭；主窗口 Enter 快捷扫描

## v2.3.2（2026-07-25）二级目录选择 + 资源管理器打开

- 二级目录选择：在「第三方应用深度清理」和「软件更新安装包」详情对话框中，每个文件夹/安装包均可勾选/取消，与一级目录选择行为一致（含全选/反选、默认全选、清理时仅清理选中项）
- 资源管理器打开：每个清理项（一级与二级）操作区新增「📂 打开」按钮，点击后在文件资源管理器中定位并打开对应文件/文件夹路径（文件夹直接打开目录，文件用 `explorer /select,` 定位）
- 清理确认与统计按二级选择精确计算文件数与可释放空间

## v2.3.1（2026-07-25）新增软件更新安装包清理

- 新增「软件更新安装包」扫描模块：识别各软件在 AppData/ProgramData 中下载的更新安装包（.exe / .msi / .msu / .cab / .msp），排除 <1MB 的小文件避免误报
- 按软件来源分组，提供可展开/收起的详情对话框，查看每个安装包的：软件来源名 / 安装包文件名 / 版本号 / 大小 / 路径
- 版本号从文件名自动解析（正则匹配 x.y.z 形式）
- 交互方式与「第三方应用深度清理」完全一致：主界面卡片 + 「📦 查看安装包」按钮 + 毛玻璃对话框；复用分页 + 搜索 + 异步渲染 + 轻量粒子背景

## v2.3.0（2026-07-23）UI 视觉重做

- 全新视觉系统：深邃渐变背景 + 毛玻璃风格卡片 + 现代化字体层级与配色
- 新增动画粒子背景层（Canvas 实现，~46 个发光粒子缓慢上浮 + 闪烁）
- 新增交互反馈粒子爆发：点击「扫描垃圾」/「清理选中」时从按钮位置迸射粒子
- 卡片采用毛玻璃质感（柔和边框 + 悬停高亮 + 大圆角），整体更现代精致
- 性能保障：粒子数量上限 + coords 原地更新（非 delete/recreate），30fps 单循环，扫描/清理仍在子线程，UI 不卡顿

## v2.2.2（2026-07-23）

- 压缩主界面清理项卡片高度：改 grid sticky 为 ew，缩小内边距，告别卡片下方空白

## v2.2.1（2026-07-23）

- 主界面清理项改为一行两个的网格布局，节省纵向空间
- 新增应用图标：蓝白 C 配绿色闪光徽章（见 app_icon.svg / app_icon.ico）

## v2.2.0（2026-07-19）

- 重做 UI 视觉与排版：微软雅黑 UI 字体、卡片化布局、统一配色与间距
- 移除原「系统+第三方应用 激进清理」说明文字，头部更简洁
- 「查看文件夹归属」对话框改为分页 + 搜索 + 异步渲染，解决文件夹过多时的卡顿
- 文件夹归属新增垃圾类型分类徽章（缓存 / 临时 / 日志 / 崩溃转储 / Service Worker 等）
