/* C盘清理工具 v5.0 · Frontend Controller (pywebview bridge) */

(() => {
  const CAT_LABELS = {
    all: "全部项目",
    system: "系统垃圾",
    browser: "浏览器",
    app: "应用缓存",
    dev: "开发工具",
    game: "游戏平台",
    media: "媒体工具",
    cloud: "云盘",
    driver: "驱动显卡",
    deep: "深度扫描",
    update: "更新安装包",
  };

  const CAT_COLORS = {
    system: "#6ea8ff",
    browser: "#4dd89f",
    app: "#f5ba5c",
    dev: "#5cc8ff",
    game: "#b197ff",
    media: "#f092c2",
    cloud: "#5ed6e0",
    driver: "#9aa8be",
    deep: "#b197ff",
    update: "#5cc8ff",
  };

  const ICONS = {
    all: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/></svg>`,
    system: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/></svg>`,
    browser: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M3.6 9h16.8M3.6 15h16.8M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/></svg>`,
    app: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>`,
    dev: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>`,
    game: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="2" y="6" width="20" height="12" rx="4"/><path d="M6 12h4M8 10v4M15 11h.01M18 13h.01"/></svg>`,
    media: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><polygon points="10 8 16 12 10 16 10 8"/></svg>`,
    cloud: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z"/></svg>`,
    driver: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/></svg>`,
    deep: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 17l10 5 10-5"/><path d="M2 12l10 5 10-5"/></svg>`,
    update: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 16V8a2 2 0 0 0-1-1.73l-7-4a2 2 0 0 0-2 0l-7 4A2 2 0 0 0 3 8v8a2 2 0 0 0 1 1.73l7 4a2 2 0 0 0 2 0l7-4A2 2 0 0 0 21 16z"/><polyline points="3.27 6.96 12 12.01 20.73 6.96"/><line x1="12" y1="22.08" x2="12" y2="12"/></svg>`,
    check: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>`,
    scan: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M21 21l-4.35-4.35"/></svg>`,
    clean: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/></svg>`,
    stop: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/></svg>`,
    moon: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/></svg>`,
    sun: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/></svg>`,
    auto: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><path d="M12 3v18a9 9 0 0 0 0-18z" fill="currentColor" fill-opacity="0.35"/></svg>`,
    folder: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/></svg>`,
  };

  // Per-rule semantic icons so system cards are instantly distinguishable
  const RULE_ICONS = {
    win_temp: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="9"/><polyline points="12 7 12 12 15.5 14"/></svg>`,
    user_temp: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="9" y1="15" x2="15" y2="15"/></svg>`,
    recycle: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 6h18M8 6V4h8v2M19 6l-1 14H6L5 6"/><line x1="10" y1="11" x2="10" y2="17"/><line x1="14" y1="11" x2="14" y2="17"/></svg>`,
    prefetch: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"/></svg>`,
    wsus: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L23 10"/></svg>`,
    delivery: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/></svg>`,
    thumb: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>`,
    wer: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`,
    winlogs: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 6h16M4 12h16M4 18h10"/></svg>`,
    crashdumps: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="6" width="8" height="12" rx="4"/><path d="M6 10H3M21 10h-3M6 14H3M21 14h-3M9 6L7 3M15 6l2-3M9 18l-2 3M15 18l2 3"/></svg>`,
  };

  function sizeTierClass(bytes) {
    const b = Number(bytes || 0);
    if (b >= 1024 * 1024 * 1024) return "rc-size-pill tier-xl";     // >= 1 GB
    if (b >= 100 * 1024 * 1024) return "rc-size-pill tier-lg";      // >= 100 MB
    if (b >= 10 * 1024 * 1024) return "rc-size-pill has-junk";      // >= 10 MB
    return "rc-size-pill tier-sm";                                   // < 10 MB
  }

  const state = {
    rules: [],
    categories: [],
    selected: {},       // key -> boolean
    icons: {},          // key -> data URI
    currentCat: "all",
    search: "",
    hasScanned: false,
    scanning: false,
    cleaning: false,
    themePref: "dark",
    resolvedTheme: "dark",
    glassMode: true,
    glassTransparency: 65,
    backdropType: "acrylic",
    recycleMode: false,
    configDir: "",
    disk: { total: 0, used: 0, free: 0 },
    sparkCount: [],
    sparkSize: [],
    detailCtx: null,    // { ruleKey, type, items, selectedSet, expandedSet }
    pendingTheme: "dark",
    pendingGlass: true,
    pendingBackdrop: "acrylic",
    pendingTransparency: 65,
    pollTimer: null,
  };

  const $ = (id) => document.getElementById(id);
  const api = () => window.pywebview && window.pywebview.api;

  function fmtSize(bytes) {
    let n = Number(bytes || 0);
    if (!Number.isFinite(n) || n <= 0) return "0 B";
    const units = ["B", "KB", "MB", "GB", "TB"];
    let i = 0;
    while (n >= 1024 && i < units.length - 1) {
      n /= 1024;
      i++;
    }
    return `${n >= 100 || i === 0 ? n.toFixed(0) : n.toFixed(1)} ${units[i]}`;
  }

  function esc(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function toast(msg, tone = "ok", ms = 2600) {
    const el = document.createElement("div");
    el.className = `toast glass ${tone}`;
    el.textContent = msg;
    $("toastContainer").appendChild(el);
    setTimeout(() => {
      el.style.transition = "opacity 0.22s, transform 0.22s";
      el.style.opacity = "0";
      el.style.transform = "translateX(14px)";
      setTimeout(() => el.remove(), 240);
    }, ms);
  }

  function setStatus(text, tone = "ok") {
    $("statusText").textContent = text;
    const dot = $("statusDot");
    dot.className = "status-dot" + (tone === "ok" ? "" : ` ${tone}`);
  }

  function setProgress(ratio) {
    const r = Math.max(0, Math.min(1, Number(ratio || 0)));
    $("progressFill").style.width = `${(r * 100).toFixed(1)}%`;
    $("progressPct").textContent = `${Math.round(r * 100)}%`;
  }

  function drawSparkline(svgId, values, color) {
    const svg = $(svgId);
    if (!svg) return;
    if (!values || values.length < 2) {
      svg.innerHTML = "";
      return;
    }
    const max = Math.max(1, ...values);
    const pts = values.map((v, i) => {
      const x = (i / (values.length - 1)) * 120;
      const y = 22 - (v / max) * 18;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    });
    const line = `M ${pts.join(" L ")}`;
    const area = `${line} L 120,24 L 0,24 Z`;
    const gid = `g_${svgId}`;
    svg.innerHTML = `
      <defs>
        <linearGradient id="${gid}" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stop-color="${color}" stop-opacity="0.32"/>
          <stop offset="100%" stop-color="${color}" stop-opacity="0"/>
        </linearGradient>
      </defs>
      <path d="${area}" fill="url(#${gid})"/>
      <path d="${line}" fill="none" stroke="${color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>`;
  }

  function applyGlassVars(transparency, themeName) {
    const clamped = Math.max(0, Math.min(100, Number.isFinite(Number(transparency)) ? Number(transparency) : 65));
    const t = clamped / 100;
    const isLight = (themeName || state.resolvedTheme) === "light";
    const root = document.documentElement.style;
    if (isLight) {
      // 分层玻璃：侧边栏真透毛玻璃，主区与卡片保持清爽高对比
      root.setProperty("--glass-body-a", (0.92 - 0.26 * t).toFixed(3));
      root.setProperty("--glass-sidebar-a", (0.88 - 0.46 * t).toFixed(3));
      root.setProperty("--glass-card-a", (0.94 - 0.18 * t).toFixed(3));
      root.setProperty("--glass-card-hov-a", (0.98 - 0.12 * t).toFixed(3));
      root.setProperty("--aurora-o", (0.62 - 0.30 * t).toFixed(3));
    } else {
      // 分层玻璃：侧边栏真透毛玻璃（最低 0.44），主区与卡片保持高实底对比（0.68 / 0.78）
      root.setProperty("--glass-body-a", (0.92 - 0.24 * t).toFixed(3));
      root.setProperty("--glass-sidebar-a", (0.86 - 0.42 * t).toFixed(3));
      root.setProperty("--glass-card-a", (0.94 - 0.16 * t).toFixed(3));
      root.setProperty("--glass-card-hov-a", (0.98 - 0.12 * t).toFixed(3));
      root.setProperty("--aurora-o", (0.58 - 0.28 * t).toFixed(3));
    }
    return clamped;
  }

  function applyGlassVisuals(enabled, backdropType, transparency, themeName) {
    const on = !!enabled;
    const bType = ["acrylic", "mica", "none"].includes(backdropType) ? backdropType : "acrylic";
    document.documentElement.setAttribute("data-glass", on ? "on" : "off");
    document.documentElement.setAttribute("data-backdrop", bType);
    applyGlassVars(transparency, themeName);
  }

  function applyTheme(pref, resolved) {
    state.themePref = pref;
    state.resolvedTheme = resolved || (pref === "auto" ? "dark" : pref);
    document.documentElement.setAttribute("data-theme", state.resolvedTheme);
    applyGlassVars(state.glassTransparency, state.resolvedTheme);
    $("themeIcon").outerHTML = ICONS[pref === "light" ? "sun" : pref === "auto" ? "auto" : "moon"]
      .replace("<svg ", `<svg id="themeIcon" `);
  }

  function applyGlass(enabled, backdropType = state.backdropType, transparency = state.glassTransparency) {
    state.glassMode = !!enabled;
    state.backdropType = ["acrylic", "mica", "none"].includes(backdropType) ? backdropType : "acrylic";
    state.glassTransparency = Math.max(0, Math.min(100, Number.isFinite(Number(transparency)) ? Math.round(Number(transparency)) : 65));
    applyGlassVisuals(state.glassMode, state.backdropType, state.glassTransparency, state.resolvedTheme);
    $("toggleGlass").classList.toggle("on", state.glassMode);
    $("toggleGlass").setAttribute("aria-checked", String(state.glassMode));
    const matLabel = state.backdropType === "mica" ? "云母" : (state.backdropType === "none" ? "纯色" : "亚克力");
    $("glassSub").textContent = state.glassMode ? `${matLabel} · ${state.glassTransparency}%` : "已关闭";
  }

  function applyRecycle(enabled) {
    state.recycleMode = !!enabled;
    $("toggleRecycle").classList.toggle("on", state.recycleMode);
    $("toggleRecycle").setAttribute("aria-checked", String(state.recycleMode));
    $("recycleSub").textContent = state.recycleMode ? "可从回收站恢复" : "直接永久删除";
  }

  function visibleRules() {
    const kw = state.search.trim().toLowerCase();
    return state.rules.filter((r) => {
      if (state.currentCat !== "all" && r.cat !== state.currentCat) return false;
      if (kw && !r.name.toLowerCase().includes(kw) && !(r.desc || "").toLowerCase().includes(kw)) return false;
      if (state.hasScanned && !state.scanning && (r.count || 0) <= 0) return false;
      return true;
    });
  }

  function renderSidebar() {
    const nav = $("sidebarNav");
    const totalSize = state.rules.reduce((s, r) => s + (r.size || 0), 0);
    const totalCount = state.rules.reduce((s, r) => s + (r.count || 0), 0);
    const allCountText = state.hasScanned && totalCount > 0 ? fmtSize(totalSize) : "";

    let html = `<div class="nav-section">总览</div>
      <button class="nav-item ${state.currentCat === "all" ? "active" : ""}" data-cat="all">
        ${ICONS.all}
        <span class="nav-label">全部项目</span>
        ${allCountText ? `<span class="nav-count">${allCountText}</span>` : ""}
      </button>`;

    if (state.categories.length) {
      html += `<div class="nav-section">分类</div>`;
      for (const cat of state.categories) {
        const rs = state.rules.filter((r) => r.cat === cat);
        const s = rs.reduce((a, r) => a + (r.size || 0), 0);
        const c = rs.reduce((a, r) => a + (r.count || 0), 0);
        const badge = state.hasScanned ? (c > 0 ? fmtSize(s) : "0") : "";
        html += `<button class="nav-item ${state.currentCat === cat ? "active" : ""}" data-cat="${esc(cat)}">
          <span style="color:${CAT_COLORS[cat] || "currentColor"}; display:inline-flex;">${ICONS[cat] || ICONS.app}</span>
          <span class="nav-label">${esc(CAT_LABELS[cat] || cat)}</span>
          ${badge ? `<span class="nav-count">${badge}</span>` : ""}
        </button>`;
      }
    }
    nav.innerHTML = html;
    nav.querySelectorAll(".nav-item").forEach((btn) => {
      btn.addEventListener("click", () => {
        if (state.scanning || state.cleaning) {
          toast("扫描 / 清理进行中，暂不能切换分类", "warn", 1800);
          return;
        }
        state.currentCat = btn.dataset.cat;
        renderAll();
      });
    });
  }

  function renderHeader() {
    const label = CAT_LABELS[state.currentCat] || state.currentCat;
    $("pageTitle").textContent = state.search.trim() ? `搜索结果 · ${label}` : label;
    const vis = visibleRules();
    const cats = new Set(vis.map((r) => r.cat)).size;
    if (state.hasScanned) {
      const c = vis.reduce((a, r) => a + (r.count || 0), 0);
      $("pageSub").textContent = `${cats} 类分类 · ${vis.length} 个项目 · ${c.toLocaleString()} 个文件`;
    } else {
      $("pageSub").textContent = `${new Set(state.rules.map((r) => r.cat)).size} 类清理项 · 点击「扫描」分析 C 盘垃圾`;
    }
  }

  function renderHero() {
    const { total, used, free } = state.disk || {};
    if (total > 0) {
      const pct = Math.round((used / total) * 100);
      $("diskUsedText").textContent = `C 盘已用 ${pct}%`;
      $("diskFreeText").textContent = `可用空间 ${fmtSize(free)}`;
      $("diskFill").style.width = `${pct}%`;
    }

    const badge = $("heroBadge");
    const badgeText = $("heroBadgeText");
    const btn = $("heroActionBtn");
    const btnIcon = $("heroActionIcon");
    const vis = visibleRules();
    const totalCount = state.rules.reduce((a, r) => a + (r.count || 0), 0);
    const totalSize = state.rules.reduce((a, r) => a + (r.size || 0), 0);

    badge.className = "status-badge";
    btn.classList.remove("is-busy");

    if (state.cleaning) {
      badge.classList.add("warn", "busy");
      badgeText.textContent = "清理中";
      $("heroTitle").textContent = "正在清理…";
      $("heroSub").textContent = "仅删除已勾选的缓存 / 日志 / 临时文件";
      btn.classList.add("is-busy");
      btn.title = "取消清理";
      btnIcon.outerHTML = ICONS.stop.replace("<svg ", `<svg id="heroActionIcon" `);
    } else if (state.scanning) {
      badge.classList.add("busy");
      badgeText.textContent = "扫描中";
      $("heroTitle").textContent = `正在分析 · ${totalCount.toLocaleString()} 个文件`;
      $("heroSub").textContent = `已发现 ${fmtSize(totalSize)} 可释放`;
      btn.classList.add("is-busy");
      btn.title = "取消扫描";
      btnIcon.outerHTML = ICONS.stop.replace("<svg ", `<svg id="heroActionIcon" `);
    } else if (state.hasScanned) {
      badge.classList.add("ok");
      badgeText.textContent = totalCount > 0 ? "扫描完成" : "无需清理";
      $("heroTitle").textContent = totalCount > 0 ? `发现 ${fmtSize(totalSize)} 可释放` : "C 盘很干净";
      $("heroSub").textContent = totalCount > 0 ? `${vis.length} 类可见项目 · ${totalCount.toLocaleString()} 个文件待清理` : "未发现可清理的缓存与临时文件";
      btn.title = "清理选中项目";
      btnIcon.outerHTML = ICONS.clean.replace("<svg ", `<svg id="heroActionIcon" `);
    } else {
      badgeText.textContent = "就绪";
      $("heroTitle").textContent = "安全清理 C 盘垃圾";
      $("heroSub").textContent = "系统缓存 · 临时文件 · 日志 · 更新安装包";
      btn.title = "开始扫描";
      btnIcon.outerHTML = ICONS.scan.replace("<svg ", `<svg id="heroActionIcon" `);
    }

    const busy = state.scanning || state.cleaning;
    $("btnScan").disabled = busy;
    $("btnClean").disabled = busy || !state.hasScanned;
    $("btnCancel").disabled = !busy;
    $("btnSelectAll").disabled = busy;
    $("btnSelectNone").disabled = busy;
    $("btnTheme").disabled = busy;
    $("btnSettings").disabled = busy;
    $("toggleRecycle").disabled = busy;
    $("toggleGlass").disabled = busy;
    $("searchInput").disabled = busy;
  }

  function renderMetrics() {
    const totalCount = state.rules.reduce((a, r) => a + (r.count || 0), 0);
    const totalSize = state.rules.reduce((a, r) => a + (r.size || 0), 0);
    const vis = visibleRules();
    const selRules = vis.filter((r) => state.selected[r.key]);
    const selSize = selRules.reduce((a, r) => a + (r.size || 0), 0);

    const mc = $("metricCount");
    const ms = $("metricSize");
    mc.textContent = totalCount.toLocaleString();
    ms.textContent = state.hasScanned ? fmtSize(selSize) : fmtSize(totalSize);
    mc.className = "metric-val" + (state.scanning ? " warn" : "");
    ms.className = "metric-val" + (state.scanning ? " warn" : " ok");

    if (state.scanning) {
      $("metricCountSub").textContent = "正在扫描…";
      $("metricSizeSub").textContent = "实时累计中…";
    } else if (state.hasScanned) {
      const pct = totalSize > 0 ? Math.round((selSize / totalSize) * 100) : 0;
      $("metricCountSub").textContent = `${vis.length} 个可见项目`;
      $("metricSizeSub").textContent = selRules.length ? `已选 ${selRules.length}/${vis.length} 项 · 占 ${pct}%` : "未勾选清理项";
    } else {
      $("metricCountSub").textContent = "等待扫描";
      $("metricSizeSub").textContent = "等待扫描";
    }

    $("selSummary").textContent = state.hasScanned && selRules.length
      ? `已选 ${selRules.length}/${vis.length} · ${fmtSize(selSize)}`
      : "";
    drawSparkline("sparkCount", state.sparkCount, state.resolvedTheme === "dark" ? "#5b9bff" : "#007aff");
    drawSparkline("sparkSize", state.sparkSize, state.resolvedTheme === "dark" ? "#4dd89f" : "#0d9466");
  }

  function _cardFooterHtml(r, detailLabel) {
    return `${state.hasScanned && detailLabel ? `<button class="link-btn" data-detail="${esc(r.key)}">${detailLabel}</button>` : ""}
            ${state.hasScanned ? `<button class="link-btn muted" data-open="${esc(r.key)}">${ICONS.folder}<span>目录</span></button>` : `<span class="link-btn">点击扫描 ›</span>`}`;
  }

  function renderCards() {
    const grid = $("cardsGrid");
    if (state.scanning && state.rules.every((r) => !r.scanned)) {
      if (!grid.querySelector(".skeleton")) {
        grid.innerHTML = Array.from({ length: 6 }).map(() => `
          <div class="rule-card glass skeleton">
            <div class="rc-top">
              <div class="skel-bar" style="width:34px;height:34px;border-radius:10px;"></div>
              <div class="skel-bar" style="flex:1;height:14px;"></div>
              <div class="skel-bar" style="width:54px;height:20px;border-radius:99px;"></div>
            </div>
            <div class="skel-bar" style="width:82%;margin:14px 0 12px;"></div>
            <div class="skel-bar" style="width:45%;height:10px;"></div>
          </div>`).join("");
      }
      return;
    }

    const vis = visibleRules();
    if (!vis.length) {
      const clean = state.currentCat === "all" && !state.search.trim();
      grid.innerHTML = "";
      grid.insertAdjacentHTML("beforeend", `
        <div class="empty-state" style="grid-column:1/-1;">
          ${ICONS.check}
          <h3>${clean ? "C 盘很干净" : "没有匹配的清理项"}</h3>
          <p>${clean ? "本次扫描没有发现可清理的垃圾文件" : "换个分类或清除搜索关键词试试"}</p>
        </div>`);
      return;
    }

    // In-place DOM patching when visible keys match: prevents hover jitter during live polling
    const existing = Array.from(grid.querySelectorAll(".rule-card:not(.skeleton)"));
    const canPatch = existing.length === vis.length && vis.every((r, i) => existing[i].dataset.key === r.key);

    if (canPatch) {
      vis.forEach((r, i) => {
        const card = existing[i];
        const checked = state.hasScanned && !!state.selected[r.key];
        card.classList.toggle("selected", checked);

        const iconBox = card.querySelector(".rc-icon");
        if (iconBox && state.icons[r.key] && !iconBox.querySelector("img")) {
          iconBox.innerHTML = `<img src="${state.icons[r.key]}" alt="" />`;
        }

        const pill = card.querySelector(".rc-size-pill");
        if (pill) {
          const nextText = state.hasScanned ? fmtSize(r.size || 0) : "待扫描";
          const nextCls = state.hasScanned ? sizeTierClass(r.size || 0) : "rc-size-pill tier-sm";
          if (pill.textContent !== nextText) pill.textContent = nextText;
          if (pill.className !== nextCls) pill.className = nextCls;
        }

        const top = card.querySelector(".rc-top");
        if (top) {
          const hasChk = !!top.querySelector(".rc-check");
          if (state.hasScanned && !hasChk) {
            top.insertAdjacentHTML("beforeend", `<span class="rc-check">${ICONS.check}</span>`);
          } else if (!state.hasScanned && hasChk) {
            top.querySelector(".rc-check").remove();
          }
        }

        const meta = card.querySelector(".rc-meta");
        if (meta) {
          const metaText = state.hasScanned
            ? `${(r.count || 0).toLocaleString()} 个文件${r.capped ? " (已达上限)" : ""}`
            : (CAT_LABELS[r.cat] || r.cat);
          if (meta.textContent !== metaText) meta.textContent = metaText;
        }

        const links = card.querySelector(".rc-links");
        const detailLabel = r.type === "deep" ? "查看归属" : (r.type === "update" ? "查看安装包" : "");
        const wantScannedState = state.hasScanned ? "1" : "0";
        if (links && links.dataset.scanned !== wantScannedState) {
          links.dataset.scanned = wantScannedState;
          links.innerHTML = _cardFooterHtml(r, detailLabel);
          links.querySelectorAll("[data-open]").forEach((btn) => {
            btn.addEventListener("click", (e) => {
              e.stopPropagation();
              api()?.open_rule_path(btn.dataset.open);
            });
          });
          links.querySelectorAll("[data-detail]").forEach((btn) => {
            btn.addEventListener("click", (e) => {
              e.stopPropagation();
              openDetailModal(btn.dataset.detail);
            });
          });
        }
      });
      return;
    }

    grid.innerHTML = vis.map((r) => {
      const checked = state.hasScanned && !!state.selected[r.key];
      const accent = CAT_COLORS[r.cat] || "#5b9bff";
      const iconHtml = state.icons[r.key]
        ? `<img src="${state.icons[r.key]}" alt="" />`
        : (RULE_ICONS[r.key] || ICONS[r.cat] || ICONS.app);
      const pillText = state.hasScanned ? fmtSize(r.size || 0) : "待扫描";
      const pillCls = state.hasScanned ? sizeTierClass(r.size || 0) : "rc-size-pill tier-sm";
      const detailLabel = r.type === "deep" ? "查看归属" : (r.type === "update" ? "查看安装包" : "");
      const warnTitle = r.warn ? ` title="${esc(r.warn)}"` : "";
      const metaText = state.hasScanned
        ? `${(r.count || 0).toLocaleString()} 个文件${r.capped ? " (已达上限)" : ""}`
        : (CAT_LABELS[r.cat] || r.cat);

      return `<div class="rule-card glass ${checked ? "selected" : ""}" data-key="${esc(r.key)}">
        <div class="rc-top">
          <div class="rc-icon" style="background:${accent}24; color:${accent}; --rc-accent:${accent};">${iconHtml}</div>
          <div class="rc-title-wrap">
            <div class="rc-name"${warnTitle}>
              <span>${esc(r.name)}</span>
              ${r.warn ? `<span class="warn-dot" title="${esc(r.warn)}">⚠</span>` : ""}
            </div>
          </div>
          <span class="${pillCls}">${pillText}</span>
          ${state.hasScanned ? `<span class="rc-check">${ICONS.check}</span>` : ""}
        </div>
        <div class="rc-desc" title="${esc(r.desc || "")}">${esc(r.desc || "")}</div>
        <div class="rc-foot">
          <span class="rc-meta">${esc(metaText)}</span>
          <div class="rc-links" data-scanned="${state.hasScanned ? "1" : "0"}">
            ${_cardFooterHtml(r, detailLabel)}
          </div>
        </div>
      </div>`;
    }).join("");

    grid.querySelectorAll(".rule-card").forEach((card) => {
      const key = card.dataset.key;
      card.addEventListener("click", (e) => {
        if (e.target.closest("[data-open]") || e.target.closest("[data-detail]")) return;
        if (!state.hasScanned) {
          startScan();
          return;
        }
        if (state.cleaning) return;
        state.selected[key] = !state.selected[key];
        card.classList.toggle("selected", !!state.selected[key]);
        renderMetrics();
      });
    });

    grid.querySelectorAll("[data-open]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        api()?.open_rule_path(btn.dataset.open);
      });
    });
    grid.querySelectorAll("[data-detail]").forEach((btn) => {
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        openDetailModal(btn.dataset.detail);
      });
    });
  }

  function renderAll() {
    renderSidebar();
    renderHeader();
    renderHero();
    renderMetrics();
    renderCards();
  }

  function dismissSplash() {
    const splash = $("splashScreen");
    document.body.classList.add("app-ready");
    if (!splash) return;
    splash.classList.add("is-hidden");
    setTimeout(() => splash.remove(), 650);
  }

  let _inited = false;
  async function init() {
    if (_inited) return;
    _inited = true;
    const t0 = performance.now();
    const data = await api().get_initial_state();
    state.rules = data.rules || [];
    state.categories = data.categories || [];
    state.disk = data.disk || {};
    state.configDir = data.config_dir || "";
    $("brandVersion").textContent = `${data.version || "v5.0.0"} · by zx`;
    if (data.brand_icon) {
      $("brandIcon").innerHTML = `<img src="${data.brand_icon}" alt="logo" />`;
      const sl = $("splashLogo");
      if (sl) sl.innerHTML = `<img src="${data.brand_icon}" alt="logo" />`;
    }
    state.rules.forEach((r) => {
      state.selected[r.key] = !!r.default_on;
    });
    applyTheme(data.theme_pref, data.theme_name);
    applyGlass(data.glass_mode, data.backdrop_type, data.glass_transparency);
    applyRecycle(data.recycle_mode);
    renderAll();

    // Smoothly reveal app after brief cool splash animation
    const elapsed = performance.now() - t0;
    const wait = Math.max(0, 920 - elapsed);
    setTimeout(dismissSplash, wait);

    // Load real app icons lazily in background
    const iconMap = await api().get_app_icons();
    if (iconMap && typeof iconMap === "object") {
      state.icons = iconMap;
      renderCards();
    }
  }

  function stopPolling() {
    if (state.pollTimer) {
      clearInterval(state.pollTimer);
      state.pollTimer = null;
    }
  }

  async function startScan() {
    if (state.scanning || state.cleaning) return;
    state.scanning = true;
    state.hasScanned = false;
    state.sparkCount = [0];
    state.sparkSize = [0];
    state.rules.forEach((r) => {
      r.count = 0;
      r.size = 0;
      r.scanned = false;
      r.capped = false;
      state.selected[r.key] = !!r.default_on;
    });
    setProgress(0);
    setStatus("正在并行扫描 C 盘垃圾文件…", "primary");
    renderAll();

    const ok = await api().start_scan();
    if (!ok) {
      state.scanning = false;
      setStatus("当前无法开始扫描，请稍后重试", "warn");
      toast("当前无法开始扫描", "warn");
      renderAll();
      return;
    }
    stopPolling();
    state.pollTimer = setInterval(pollStatus, 140);
  }

  async function pollStatus() {
    const st = await api().poll_state();
    if (!st) return;
    state.disk = st.disk || state.disk;

    if (st.mode === "scan" || state.scanning) {
      if (Array.isArray(st.rules)) {
        const byKey = new Map(st.rules.map((r) => [r.key, r]));
        state.rules.forEach((r) => {
          const u = byKey.get(r.key);
          if (u) Object.assign(r, u);
        });
      }
      const totalCount = state.rules.reduce((a, r) => a + (r.count || 0), 0);
      const totalSize = state.rules.reduce((a, r) => a + (r.size || 0), 0);
      state.sparkCount.push(totalCount);
      state.sparkSize.push(totalSize);
      if (state.sparkCount.length > 24) state.sparkCount.shift();
      if (state.sparkSize.length > 24) state.sparkSize.shift();

      setProgress(st.progress || 0);
      if (st.status_text) setStatus(st.status_text, "primary");

      if (!st.scanning) {
        stopPolling();
        state.scanning = false;
        state.hasScanned = true;
        setProgress(st.cancelled ? 0 : 1);
        if (st.cancelled) {
          setStatus(`扫描已取消：已发现 ${totalCount.toLocaleString()} 个文件，约 ${fmtSize(totalSize)}`, "warn");
          toast("扫描已取消", "warn");
        } else if (totalCount === 0) {
          setStatus("未发现可清理的垃圾文件，C 盘很干净", "ok");
        } else {
          setStatus(`扫描完成：共 ${totalCount.toLocaleString()} 个文件，约 ${fmtSize(totalSize)} 可释放`, "ok");
        }
      }
      renderAll();
    } else if (st.mode === "clean" || state.cleaning) {
      setProgress(st.progress || 0);
      if (st.status_text) setStatus(st.status_text, "warn");
      if (!st.cleaning) {
        stopPolling();
        state.cleaning = false;
        const res = st.clean_result || {};
        setProgress(res.cancelled ? 0 : 1);
        const msg = res.cancelled
          ? `清理已取消：已释放 ${fmtSize(res.freed)}（删除 ${res.deleted} 个文件）`
          : `清理完成！已释放 ${fmtSize(res.freed)}（删除 ${res.deleted} 个文件）${res.skipped ? `，${res.skipped} 个被跳过` : ""}`;
        setStatus(msg, res.cancelled ? "warn" : "ok");
        toast(msg, res.cancelled ? "warn" : "ok", 3400);
        renderAll();
        if (!res.cancelled) {
          setTimeout(startScan, 450);
        }
      }
    }
  }

  async function requestClean() {
    if (state.scanning || state.cleaning) return;
    const keys = visibleRules().filter((r) => state.selected[r.key]).map((r) => r.key);
    if (!keys.length) {
      toast("请先勾选要清理的项目", "warn");
      return;
    }
    const plan = await api().preview_clean(keys);
    if (!plan || !plan.count) {
      toast("所选项目下没有可清理的文件", "warn");
      return;
    }
    $("confirmSub").textContent = `${plan.rule_count} 类项目 · 共 ${plan.count.toLocaleString()} 个文件 · 约 ${fmtSize(plan.size)}`;
    const modeHtml = plan.recycle
      ? `<p style="margin:0; font-size:13px; color:var(--text-2); line-height:1.5;">删除将进入<strong>回收站</strong>，误删可恢复；空间需清空回收站后才会真正释放。</p>`
      : `<p style="margin:0; font-size:13px; color:var(--text-2); line-height:1.5;">文件将<strong>永久删除</strong>并立即释放空间（不可恢复）。</p>`;
    const warnHtml = plan.warnings && plan.warnings.length
      ? `<div class="warn-box"><strong>⚠ 以下项目清理后有影响：</strong><ul>${plan.warnings.map((w) => `<li>${esc(w)}</li>`).join("")}</ul></div>`
      : "";
    $("confirmBody").innerHTML = modeHtml + warnHtml;
    $("confirmModal").classList.add("open");
    $("confirmOk").onclick = async () => {
      $("confirmModal").classList.remove("open");
      state.cleaning = true;
      setProgress(0);
      setStatus("正在清理…", "warn");
      renderHero();
      const ok = await api().start_clean(keys);
      if (!ok) {
        state.cleaning = false;
        setStatus("未能启动清理，请检查当前状态或所选项目", "warn");
        toast("未能启动清理", "warn");
        renderHero();
        return;
      }
      stopPolling();
      state.pollTimer = setInterval(pollStatus, 140);
    };
  }

  async function openDetailModal(ruleKey) {
    const data = await api().get_rule_details(ruleKey);
    if (!data) return;
    const selectedSet = new Set(data.selected || []);
    state.detailCtx = {
      ruleKey,
      type: data.type,
      items: data.items || [],
      selectedSet,
      expandedSet: new Set(),
      search: "",
    };
    $("detailTitle").textContent = data.type === "deep" ? "文件夹归属详情" : "软件更新安装包";
    $("detailSub").textContent = data.type === "deep"
      ? "勾选需要清理的第三方应用目录（点击路径旁按钮可在资源管理器定位）"
      : "按软件来源分组，点击展开查看安装包文件名与版本";
    $("detailSearch").value = "";
    renderDetailBody();
    $("detailModal").classList.add("open");
  }

  function getFilteredDetailItems(ctx) {
    if (!ctx) return [];
    const kw = (ctx.search || "").trim().toLowerCase();
    return ctx.items.filter((it) => {
      if (!kw) return true;
      if (it.app.toLowerCase().includes(kw) || it.path.toLowerCase().includes(kw)) return true;
      if (it.packages && it.packages.some((p) => p.name.toLowerCase().includes(kw) || p.version.toLowerCase().includes(kw))) return true;
      return false;
    });
  }

  function renderDetailBody() {
    const ctx = state.detailCtx;
    if (!ctx) return;
    const filtered = getFilteredDetailItems(ctx);
    const limit = ctx.type === "deep" ? 120 : 100;

    const body = $("detailBody");
    if (!filtered.length) {
      body.innerHTML = `<div class="empty-state" style="padding:36px;"><h3>没有匹配项</h3><p>试试清除或更换搜索词</p></div>`;
    } else if (ctx.type === "deep") {
      body.innerHTML = filtered.slice(0, limit).map((it) => {
        const checked = ctx.selectedSet.has(it.path);
        const badges = (it.types || []).map((t) => `<span class="badge">${esc(t)}</span>`).join("");
        return `<div class="detail-card">
          <div class="detail-head">
            <input type="checkbox" class="chk" data-dpath="${esc(it.path)}" ${checked ? "checked" : ""} />
            <span class="detail-title">${esc(it.app)}</span>
            ${badges}
            <span style="margin-left:auto; font-size:12px; color:var(--text-3); font-variant-numeric:tabular-nums;">${it.count.toLocaleString()} 个 · ${fmtSize(it.size)}</span>
            <button class="link-btn muted" data-explore="${esc(it.path)}">打开</button>
          </div>
          <div class="detail-path">${esc(it.path)}</div>
        </div>`;
      }).join("");
    } else {
      body.innerHTML = filtered.slice(0, limit).map((it) => {
        const pkgs = it.packages || [];
        const allOn = pkgs.length > 0 && pkgs.every((p) => ctx.selectedSet.has(p.path));
        const expanded = ctx.expandedSet.has(it.path);
        return `<div class="detail-card">
          <div class="detail-head" style="cursor:pointer;" data-exp="${esc(it.path)}">
            <input type="checkbox" class="chk" data-src="${esc(it.path)}" ${allOn ? "checked" : ""} />
            <span class="detail-title">${esc(it.app)}</span>
            <span class="badge">${it.count} 个安装包</span>
            <span style="margin-left:auto; font-size:12px; color:var(--text-3); font-variant-numeric:tabular-nums;">${fmtSize(it.size)}</span>
            <button class="link-btn muted" data-explore="${esc(it.path)}">打开</button>
          </div>
          <div class="detail-path">${esc(it.path)}</div>
          ${expanded ? `<div class="pkg-list">${pkgs.map((p) => `
            <div class="pkg-row">
              <input type="checkbox" class="chk" data-ppath="${esc(p.path)}" ${ctx.selectedSet.has(p.path) ? "checked" : ""} />
              <span class="pkg-name" title="${esc(p.name)}">${esc(p.name)}</span>
              <span class="badge">v ${esc(p.version)}</span>
              <span class="badge" style="background:var(--glass-input); color:var(--text-3);">${esc(p.ext.replace(".", "").toUpperCase())}</span>
              <span style="font-variant-numeric:tabular-nums; color:var(--text-2); font-weight:600;">${fmtSize(p.size)}</span>
              <button class="link-btn muted" data-explore="${esc(p.path)}">定位</button>
            </div>`).join("")}</div>` : ""}
        </div>`;
      }).join("");
    }

    const totalPossible = ctx.type === "deep"
      ? ctx.items.length
      : ctx.items.reduce((a, it) => a + (it.packages ? it.packages.length : 0), 0);
    $("detailSelStat").textContent = `已选 ${ctx.selectedSet.size}/${totalPossible}`;
    const shown = Math.min(filtered.length, limit);
    $("detailFootStat").textContent = filtered.length > limit
      ? `显示前 ${shown} / 共 ${filtered.length} 条记录（请输入关键词缩小范围）`
      : `显示 ${filtered.length} 条记录`;

    body.querySelectorAll("[data-explore]").forEach((b) => {
      b.addEventListener("click", (e) => {
        e.stopPropagation();
        api()?.open_path(b.dataset.explore);
      });
    });
    body.querySelectorAll("[data-dpath]").forEach((chk) => {
      chk.addEventListener("change", () => {
        if (chk.checked) ctx.selectedSet.add(chk.dataset.dpath);
        else ctx.selectedSet.delete(chk.dataset.dpath);
        renderDetailBody();
      });
    });
    body.querySelectorAll("[data-src]").forEach((chk) => {
      chk.addEventListener("click", (e) => e.stopPropagation());
      chk.addEventListener("change", () => {
        const it = ctx.items.find((x) => x.path === chk.dataset.src);
        if (!it) return;
        (it.packages || []).forEach((p) => {
          if (chk.checked) ctx.selectedSet.add(p.path);
          else ctx.selectedSet.delete(p.path);
        });
        renderDetailBody();
      });
    });
    body.querySelectorAll("[data-ppath]").forEach((chk) => {
      chk.addEventListener("change", () => {
        if (chk.checked) ctx.selectedSet.add(chk.dataset.ppath);
        else ctx.selectedSet.delete(chk.dataset.ppath);
        renderDetailBody();
      });
    });
    body.querySelectorAll("[data-exp]").forEach((row) => {
      row.addEventListener("click", (e) => {
        if (e.target.closest("input") || e.target.closest("button")) return;
        const p = row.dataset.exp;
        if (ctx.expandedSet.has(p)) ctx.expandedSet.delete(p);
        else ctx.expandedSet.add(p);
        renderDetailBody();
      });
    });
  }

  async function closeDetailModal(save = true) {
    const ctx = state.detailCtx;
    $("detailModal").classList.remove("open");
    if (save && ctx) {
      await api().save_rule_selection(ctx.ruleKey, Array.from(ctx.selectedSet));
      state.selected[ctx.ruleKey] = ctx.selectedSet.size > 0;
      renderAll();
    }
    state.detailCtx = null;
  }

  function syncTransparencyControls() {
    const pct = Math.max(0, Math.min(100, Math.round(Number(state.pendingTransparency ?? 65))));
    $("transparencySlider").value = String(pct);
    $("transparencySlider").style.setProperty("--slider-pct", `${pct}%`);
    $("transparencyVal").textContent = `${pct}%`;
    $("backdropSeg").querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.backdrop === state.pendingBackdrop);
    });
    $("transparencyControls").classList.toggle("disabled", !state.pendingGlass);
  }

  function previewPendingGlass(callBackend = false) {
    const resolvedPreview = state.pendingTheme === "auto" ? state.resolvedTheme : state.pendingTheme;
    applyGlassVisuals(state.pendingGlass, state.pendingBackdrop, state.pendingTransparency, resolvedPreview);
    if (callBackend) {
      api()?.preview_backdrop(state.pendingTheme, state.pendingGlass, state.pendingBackdrop, state.pendingTransparency);
    }
  }

  let transPreviewTimer = null;

  function closeSettingsModal(revert = true) {
    clearTimeout(transPreviewTimer);
    $("settingsModal").classList.remove("open");
    if (revert) {
      applyGlassVisuals(state.glassMode, state.backdropType, state.glassTransparency, state.resolvedTheme);
      api()?.preview_backdrop(state.themePref, state.glassMode, state.backdropType, state.glassTransparency);
    }
  }

  function openSettings() {
    state.pendingTheme = state.themePref;
    state.pendingGlass = state.glassMode;
    state.pendingBackdrop = state.backdropType;
    state.pendingTransparency = state.glassTransparency;
    $("themeSeg").querySelectorAll(".seg-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.theme === state.pendingTheme);
    });
    $("setRecycleSwitch").classList.toggle("on", state.recycleMode);
    $("setGlassSwitch").classList.toggle("on", state.pendingGlass);
    syncTransparencyControls();
    $("configDirText").textContent = state.configDir;
    $("settingsModal").classList.add("open");
  }

  // ---------- Event Wiring ----------
  $("btnScan").addEventListener("click", startScan);
  $("btnClean").addEventListener("click", requestClean);
  $("btnCancel").addEventListener("click", () => api()?.cancel_operation());
  $("heroActionBtn").addEventListener("click", () => {
    if (state.scanning || state.cleaning) api()?.cancel_operation();
    else if (state.hasScanned) requestClean();
    else startScan();
  });

  $("btnSelectAll").addEventListener("click", () => {
    if (state.cleaning) return;
    visibleRules().forEach((r) => { state.selected[r.key] = true; });
    renderAll();
  });
  $("btnSelectNone").addEventListener("click", () => {
    if (state.cleaning) return;
    visibleRules().forEach((r) => { state.selected[r.key] = false; });
    renderAll();
  });

  $("toggleRecycle").addEventListener("click", async () => {
    if (state.scanning || state.cleaning) return;
    const next = !state.recycleMode;
    applyRecycle(next);
    await api().save_settings({ recycle_mode: next });
    setStatus(next ? "删除方式：到回收站（可恢复）" : "删除方式：直接永久删除", "primary");
  });
  $("toggleGlass").addEventListener("click", async () => {
    if (state.scanning || state.cleaning) return;
    const next = !state.glassMode;
    applyGlass(next);
    await api().save_settings({ glass_mode: next });
  });

  $("btnTheme").addEventListener("click", async () => {
    if (state.scanning || state.cleaning) return;
    const order = ["light", "auto", "dark"];
    const next = order[(order.indexOf(state.themePref) + 1) % order.length];
    const res = await api().save_settings({ theme: next });
    applyTheme(next, res.theme_name);
    renderMetrics();
  });

  $("btnSettings").addEventListener("click", openSettings);
  $("btnWinMin")?.addEventListener("click", () => api()?.window_minimize());
  $("btnWinMax")?.addEventListener("click", () => api()?.window_toggle_max());
  $("btnWinClose")?.addEventListener("click", () => api()?.window_close());
  $("settingsCloseTop").addEventListener("click", () => closeSettingsModal(true));
  $("settingsCancel").addEventListener("click", () => closeSettingsModal(true));
  $("themeSeg").querySelectorAll(".seg-btn").forEach((b) => {
    b.addEventListener("click", () => {
      state.pendingTheme = b.dataset.theme;
      $("themeSeg").querySelectorAll(".seg-btn").forEach((x) => x.classList.toggle("active", x === b));
    });
  });
  $("setRecycleSwitch").addEventListener("click", () => $("setRecycleSwitch").classList.toggle("on"));
  $("setGlassSwitch").addEventListener("click", () => {
    $("setGlassSwitch").classList.toggle("on");
    state.pendingGlass = $("setGlassSwitch").classList.contains("on");
    syncTransparencyControls();
    previewPendingGlass(true);
  });
  $("backdropSeg").querySelectorAll(".seg-btn").forEach((b) => {
    b.addEventListener("click", () => {
      state.pendingBackdrop = b.dataset.backdrop;
      syncTransparencyControls();
      previewPendingGlass(true);
    });
  });
  $("transparencySlider").addEventListener("input", (e) => {
    state.pendingTransparency = Math.max(0, Math.min(100, Math.round(Number(e.target.value))));
    syncTransparencyControls();
    previewPendingGlass(false);
    clearTimeout(transPreviewTimer);
    transPreviewTimer = setTimeout(() => {
      api()?.preview_backdrop(state.pendingTheme, state.pendingGlass, state.pendingBackdrop, state.pendingTransparency);
    }, 90);
  });
  $("btnOpenConfigDir").addEventListener("click", () => api()?.open_path(state.configDir));
  $("settingsSave").addEventListener("click", async () => {
    clearTimeout(transPreviewTimer);
    const newRec = $("setRecycleSwitch").classList.contains("on");
    const newGlass = $("setGlassSwitch").classList.contains("on");
    const res = await api().save_settings({
      theme: state.pendingTheme,
      recycle_mode: newRec,
      glass_mode: newGlass,
      backdrop_type: state.pendingBackdrop,
      glass_transparency: state.pendingTransparency,
    });
    applyTheme(state.pendingTheme, res.theme_name);
    applyRecycle(newRec);
    applyGlass(res.glass_mode, res.backdrop_type, res.glass_transparency);
    closeSettingsModal(false);
    renderMetrics();
    toast("设置已保存", "ok");
  });

  $("confirmCancel").addEventListener("click", () => $("confirmModal").classList.remove("open"));
  $("detailCloseTop").addEventListener("click", () => closeDetailModal(false));
  $("detailCloseBtn").addEventListener("click", () => closeDetailModal(true));
  $("detailSearch").addEventListener("input", (e) => {
    if (!state.detailCtx) return;
    state.detailCtx.search = e.target.value;
    renderDetailBody();
  });
  $("detailSelectAll").addEventListener("click", () => {
    const ctx = state.detailCtx;
    if (!ctx) return;
    getFilteredDetailItems(ctx).forEach((it) => {
      if (ctx.type === "deep") ctx.selectedSet.add(it.path);
      else (it.packages || []).forEach((p) => ctx.selectedSet.add(p.path));
    });
    renderDetailBody();
  });
  $("detailInvert").addEventListener("click", () => {
    const ctx = state.detailCtx;
    if (!ctx) return;
    getFilteredDetailItems(ctx).forEach((it) => {
      const toggle = (p) => ctx.selectedSet.has(p) ? ctx.selectedSet.delete(p) : ctx.selectedSet.add(p);
      if (ctx.type === "deep") toggle(it.path);
      else (it.packages || []).forEach((p) => toggle(p.path));
    });
    renderDetailBody();
  });

  let searchTimer = null;
  $("searchInput").addEventListener("input", (e) => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      state.search = e.target.value;
      renderAll();
    }, 120);
  });

  window.addEventListener("keydown", (e) => {
    const inInput = ["INPUT", "TEXTAREA"].includes(document.activeElement?.tagName);
    const anyModalOpen = !!document.querySelector(".modal-backdrop.open");
    if (e.key === "Escape") {
      if ($("confirmModal").classList.contains("open")) $("confirmModal").classList.remove("open");
      else if ($("settingsModal").classList.contains("open")) closeSettingsModal(true);
      else if ($("detailModal").classList.contains("open")) closeDetailModal(false);
      return;
    }
    if (anyModalOpen) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
      e.preventDefault();
      $("searchInput").focus();
      $("searchInput").select();
      return;
    }
    if (e.key === "F5") {
      e.preventDefault();
      startScan();
      return;
    }
    if (inInput) return;
    if (e.key === "Enter") {
      startScan();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "a") {
      e.preventDefault();
      const val = !e.shiftKey;
      visibleRules().forEach((r) => { state.selected[r.key] = val; });
      renderAll();
    }
  });

  // Liquid Glass mouse-tracking specular spotlight
  let spotRaf = 0;
  let lastMoveEvt = null;
  document.addEventListener("pointermove", (e) => {
    lastMoveEvt = e;
    if (spotRaf) return;
    spotRaf = requestAnimationFrame(() => {
      spotRaf = 0;
      const ev = lastMoveEvt;
      if (!ev) return;
      const el = ev.target && ev.target.closest ? ev.target.closest(".rule-card, .hero-card, .metric-card") : null;
      if (!el) return;
      const r = el.getBoundingClientRect();
      el.style.setProperty("--mx", `${ev.clientX - r.left}px`);
      el.style.setProperty("--my", `${ev.clientY - r.top}px`);
    });
  }, { passive: true });

  window.addEventListener("pywebviewready", init);
  if (window.pywebview) init();
})();
