// EdgeTrafficSim Web Portal Client (Auth + Overview + Traffic Micro-Simulation)

let currentLang = localStorage.getItem("edgetrafficsim_lang") || "en";
let i18nDict = {};
let activeTabId = "overview";
let currentUser = "admin";
let simPollTimer = null;
let simChartBenchmark = null;
let simChartDynamics = null;
let currentSimRunId = null;
let activeSimMetric = "travel_time";

const simUiState = {
  signalPolicy: "rl_heterognn",
  routingMode: "rl_dynamic",
  rlObjective: "max_efficiency",
  incidentNode: "none",
  compMode: "history",
  dynMode: "speed",
  historyList: [],
  compareBaseId: "",
  lastMetrics: null,
  sampledDynamics: [],
  activeVideoSeriesIdx: -1,
  lastCompletedAt: 0,
  lastLoadedMetricsRunId: ""
};

const SIM_PROFILE_META_UI = {
  baseline: { cat: "cav", cav: 100, demand: 1.0, en: "Standard Full CAV: 100% CAV penetration + 1.0x nominal demand", zh: "标准满网联协同：CAV 100% 渗透 + 1.0x 基准车流" },
  "cav_0.0": { cat: "cav", cav: 0, demand: 1.0, en: "All Human-Driven Baseline: 0% CAV (no dynamic rerouting)", zh: "传统全人工对照：CAV 0% 渗透（无网联编队与动态重路由）" },
  "cav_0.2": { cat: "cav", cav: 20, demand: 1.0, en: "Low Mixed Flow: 20% CAV penetration, partial detouring", zh: "低网联混合流：CAV 20% 渗透，局部形成协同车队与绕行" },
  "cav_0.4": { cat: "cav", cav: 40, demand: 1.0, en: "Platoon Phase Transition: 40% CAV cooperative threshold", zh: "编队相变临界态：CAV 40% 渗透，多车协同规模化形成" },
  "cav_0.6": { cat: "cav", cav: 60, demand: 1.0, en: "Moderate Connected Flow: 60% CAV green-wave coordination", zh: "中度网联混合流：CAV 60% 渗透，主干道绿波稳定性增强" },
  "cav_0.8": { cat: "cav", cav: 80, demand: 1.0, en: "High Cooperative Flow: 80% CAV delay & fuel reduction", zh: "高网联协同车流：CAV 80% 渗透，延误与能耗同步压降" },
  "cav_1.0": { cat: "cav", cav: 100, demand: 1.0, en: "Full Autonomous Platoon: 100% CAV capacity maximization", zh: "全自主协同编队：CAV 100% 渗透，最大化释放路网容量" },
  "demand_0.2": { cat: "demand", cav: 100, demand: 0.2, en: "Demand 0.2x (Off-Peak Night): free-flow responsiveness check", zh: "需求 0.2x (夜间超低流量)：自由流运行检验信号响应" },
  "demand_0.4": { cat: "demand", cav: 100, demand: 0.4, en: "Demand 0.4x (Light Flow): generous headways & high speed", zh: "需求 0.4x (低峰平稳通行)：车头时距充裕高均速状态" },
  "demand_0.6": { cat: "demand", cav: 100, demand: 0.6, en: "Demand 0.6x (Daytime Normal): balanced arterial load", zh: "需求 0.6x (日间平峰常态)：常规城市干道负荷均衡放行" },
  "demand_0.8": { cat: "demand", cav: 100, demand: 0.8, en: "Demand 0.8x (Shoulder Peak): moderate queue coordination", zh: "需求 0.8x (次高峰车流)：进口道出现排队，协同控灯显效" },
  "demand_1.0": { cat: "demand", cav: 100, demand: 1.0, en: "Demand 1.0x (Nominal Capacity): near-saturation benchmark", zh: "需求 1.0x (基准饱和负荷)：逼近设计饱和度综合考验" },
  "demand_1.2": { cat: "demand", cav: 100, demand: 1.2, en: "Demand 1.2x (Peak Oversaturation): verifies detour & anti-spillback", zh: "需求 1.2x (高峰轻度过饱和)：高负荷排队，验证自主避堵与防溢流" },
  "demand_1.4": { cat: "demand", cav: 100, demand: 1.4, en: "Demand 1.4x (Extreme Overload): anti-gridlock stress test", zh: "需求 1.4x (超饱和极端压测)：极端高峰压力，全面激活协同防死锁" }
};

const SIM_OBJECTIVE_META_UI = {
  max_efficiency: {
    en: "📐 Reward: <code>R = -1.0·Queue - 1.2·Wait + 0.8·Flow</code> · Clears bottleneck queues & triggers proactive CAV detours.",
    zh: "📐 目标函数：<code>R = -1.0·Queue - 1.2·Wait + 0.8·Flow</code> · 优先清空瓶颈高排队方向，高频触发 CAV 动态避堵重规划。"
  },
  balanced: {
    en: "📐 Reward: <code>R = -0.8·Queue - 0.8·Wait - 0.5·Fuel</code> · Balanced HeteroGNN-MARL policy across delay and energy.",
    zh: "📐 目标函数：<code>R = -0.8·Queue - 0.8·Wait - 0.5·Fuel</code> · 原生 HeteroGNN-MARL 均衡策略，兼顾效率与油耗控制。"
  },
  eco_platoon: {
    en: "📐 Reward: <code>R = -0.5·Queue - 1.4·Fuel + 0.7·Platoon</code> · Smooths cruise trajectories & stabilizes eco-platoons.",
    zh: "📐 目标函数：<code>R = -0.5·Queue - 1.4·Fuel + 0.7·Platoon</code> · 强化 CAV 平稳巡航与车队编队率，降低启停能耗。"
  }
};

const SIM_PRESET_TEMPLATES = {
  rl_optimal: { signalPolicy: "rl_heterognn", routingMode: "rl_dynamic", rlObjective: "max_efficiency", profile: "baseline", incidentNode: "none" },
  fixed_baseline: { signalPolicy: "fixed_time", routingMode: "static_route", rlObjective: "balanced", profile: "baseline", incidentNode: "none" },
  incident_rl: { signalPolicy: "rl_heterognn", routingMode: "rl_dynamic", rlObjective: "max_efficiency", profile: "demand_1.2", incidentNode: "nt2" },
  incident_fixed: { signalPolicy: "fixed_time", routingMode: "static_route", rlObjective: "balanced", profile: "demand_1.2", incidentNode: "nt2" }
};

const SIM_SVG_NODE_POS = {
  nt1: { x: 115, y: 46 },
  nt2: { x: 230, y: 46 },
  nt3: { x: 345, y: 46 },
  nt4: { x: 115, y: 108 },
  nt5: { x: 230, y: 108 },
  nt6: { x: 345, y: 108 }
};

function isZh() {
  return currentLang.startsWith("zh");
}

function t(key, fallback, vars = {}) {
  let txt = i18nDict[key] || fallback || key;
  for (const [k, v] of Object.entries(vars)) {
    txt = txt.replaceAll(`{${k}}`, String(v));
  }
  return txt;
}

function applyTheme(theme) {
  if (theme === "light" || theme === "dark") {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("edgetrafficsim_theme", theme);
  }
  const isLight = isLightThemeActive();
  const btn = document.getElementById("theme-toggle-btn");
  if (btn) {
    btn.innerText = isLight ? t("theme_toggle_dark", "🌙 Dark") : t("theme_toggle_light", "☀️ Light");
  }
  if (simUiState.lastMetrics) {
    renderSimBenchmarkChart(simUiState.lastMetrics);
    renderSimDynamicsChart(simUiState.lastMetrics);
  }
}

function isLightThemeActive() {
  const attr = document.documentElement.getAttribute("data-theme");
  if (attr === "light") return true;
  if (attr === "dark") return false;
  return window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches;
}

function chartPalette() {
  const light = isLightThemeActive();
  return {
    tick: light ? "#334155" : "#cbd5e1",
    muted: light ? "#475569" : "#94a3b8",
    grid: light ? "#cbd5e1" : "#1e293b",
    barSecondary: light ? "#64748b" : "#475569",
    barTertiary: light ? "#94a3b8" : "#334155"
  };
}

async function setLanguage(lang) {
  currentLang = lang;
  localStorage.setItem("edgetrafficsim_lang", lang);
  document.documentElement.lang = lang === "zh-CN" ? "zh-CN" : "en";
  try {
    const res = await fetch(`/static/i18n/${lang}.json?t=${Date.now()}`);
    if (res.ok) i18nDict = await res.json();
  } catch (_) {}

  document.querySelectorAll("[data-i18n]").forEach(el => {
    const k = el.getAttribute("data-i18n");
    if (i18nDict[k]) el.innerText = i18nDict[k];
  });
  document.title = t("app_title", document.title);
  document.getElementById("user-display").innerText = t("user_prefix", `Admin: ${currentUser}`, { user: currentUser });
  updateTabTitle();
  applyTheme(localStorage.getItem("edgetrafficsim_theme"));

  const profileSel = document.getElementById("sim-profile");
  const curVal = profileSel ? profileSel.value : "baseline";
  const cat = (SIM_PROFILE_META_UI[curVal] || SIM_PROFILE_META_UI.baseline).cat;
  if (window._updateProfilesFn) window._updateProfilesFn(cat, curVal);

  if (currentSimRunId) {
    await loadSimHistory(false);
    await loadSimMetricsAndCharts(currentSimRunId);
  }
}

function updateTabTitle() {
  const el = document.getElementById("current-tab-title");
  if (!el) return;
  el.innerText = activeTabId === "simulation"
    ? t("topbar_title_simulation", "Traffic Micro-Simulation Control")
    : t("topbar_title_overview", "Platform Overview & Status");
}

document.addEventListener("DOMContentLoaded", async () => {
  const savedTheme = localStorage.getItem("edgetrafficsim_theme");
  if (savedTheme) applyTheme(savedTheme);

  await setLanguage(currentLang);
  await initMetaBanner();
  await initAuth();
  initTabs();
  initSystemMonitor();
  initSimulationModule();

  document.getElementById("lang-toggle-btn")?.addEventListener("click", () => {
    setLanguage(currentLang === "en" ? "zh-CN" : "en");
  });
  document.getElementById("theme-toggle-btn")?.addEventListener("click", () => {
    applyTheme(isLightThemeActive() ? "dark" : "light");
  });
});

async function initMetaBanner() {
  try {
    const res = await fetch("/api/meta");
    if (!res.ok) return;
    const meta = await res.json();
    const banner = document.getElementById("demo-mode-banner");
    if (banner && (meta.demo_mode || meta.sim_backend === "demo_sandbox")) {
      banner.style.display = "inline-flex";
    }
    const nodeLbl = document.getElementById("sidebar-node-label");
    if (nodeLbl && meta.node_label) {
      nodeLbl.innerText = `Node: ${meta.node_label}`;
    }
  } catch (_) {}
}

async function initAuth() {
  try {
    const res = await fetch("/api/auth/me");
    if (!res.ok) {
      window.location.href = "/login";
      return;
    }
    const data = await res.json();
    currentUser = data.username || "admin";
    document.getElementById("user-display").innerText = t("user_prefix", `Admin: ${currentUser}`, { user: currentUser });
  } catch (_) {
    window.location.href = "/login";
  }

  document.getElementById("logout-btn")?.addEventListener("click", async () => {
    try {
      await fetch("/api/auth/logout", { method: "POST" });
    } finally {
      window.location.href = "/login";
    }
  });
}

function initTabs() {
  function switchTab(tabId) {
    activeTabId = tabId;
    document.querySelectorAll(".nav-link").forEach(link => {
      link.classList.toggle("active", link.dataset.tab === tabId);
    });
    document.querySelectorAll(".tab-content").forEach(sec => {
      sec.classList.toggle("active", sec.id === `tab-${tabId}`);
    });
    updateTabTitle();
    if (tabId === "simulation") {
      checkSimStatus();
    }
  }

  document.querySelectorAll(".nav-link").forEach(link => {
    link.addEventListener("click", (e) => {
      e.preventDefault();
      switchTab(link.dataset.tab);
    });
  });
  document.querySelectorAll(".quick-nav-btn").forEach(btn => {
    btn.addEventListener("click", () => switchTab(btn.dataset.target));
  });
}

function initSystemMonitor() {
  async function refresh() {
    try {
      const res = await fetch("/api/system/status");
      if (!res.ok) return;
      const d = await res.json();
      const engEl = document.getElementById("stat-engine");
      if (engEl) {
        engEl.innerText = d.sim_backend === "docker_sumo"
          ? t("ov_engine_docker", "Docker SUMO")
          : t("ov_engine_demo", "Sandbox Mode");
      }
      const cpuEl = document.getElementById("stat-cpu");
      if (cpuEl) cpuEl.innerText = `${d.os} · ${d.arch} (${d.cpu_cores}C)`;
      const loadEl = document.getElementById("stat-load");
      if (loadEl) {
        loadEl.innerText = t("ov_cpu_load", `Load Avg: ${d.cpu_load["1m"]} / ${d.cpu_load["5m"]} / ${d.cpu_load["15m"]}`, {
          l1: d.cpu_load["1m"],
          l5: d.cpu_load["5m"],
          l15: d.cpu_load["15m"]
        });
      }
      document.getElementById("stat-mem").innerText = `${d.memory.percent}%`;
      document.getElementById("stat-mem-desc").innerText = t("ov_ram_desc", `${d.memory.used_gb} GB / ${d.memory.total_gb} GB`, {
        used: d.memory.used_gb,
        total: d.memory.total_gb
      });
      document.getElementById("stat-disk").innerText = `${d.disk.percent}%`;
      document.getElementById("stat-disk-desc").innerText = t("ov_disk_desc", `${d.disk.free_gb} GB available`, {
        free: d.disk.free_gb
      });
    } catch (_) {}
  }
  refresh();
  setInterval(refresh, 5000);
}

function showVideoToast(containerId, message) {
  const toast = document.getElementById(containerId);
  if (!toast) return;
  toast.innerText = message;
  toast.classList.add("show");
  if (toast._timer) clearTimeout(toast._timer);
  toast._timer = setTimeout(() => toast.classList.remove("show"), 2600);
}

function updateSimStepper(stage) {
  const s1 = document.getElementById("sim-step-1");
  const s2 = document.getElementById("sim-step-2");
  const s3 = document.getElementById("sim-step-3");
  if (!s1 || !s2 || !s3) return;
  [s1, s2, s3].forEach(el => el.classList.remove("active", "done"));
  if (stage === 1) s1.classList.add("active");
  else if (stage === 2) { s1.classList.add("done"); s2.classList.add("active"); }
  else if (stage === 3) { s1.classList.add("done"); s2.classList.add("done"); s3.classList.add("active"); }
  else if (stage === 4) { s1.classList.add("done"); s2.classList.add("done"); s3.classList.add("done"); }
}

function getSimFormConfig() {
  return {
    profile: document.getElementById("sim-profile")?.value || "baseline",
    signal_policy: simUiState.signalPolicy,
    routing_mode: simUiState.routingMode,
    rl_objective: simUiState.rlObjective,
    incident_node: simUiState.incidentNode,
    episodes: parseInt(document.getElementById("sim-episodes")?.value || "1", 10),
    fps: parseInt(document.getElementById("sim-fps")?.value || "10", 10),
    seed: parseInt(document.getElementById("sim-seed")?.value || "1000", 10)
  };
}

function renderSimSvgOverlay() {
  const overlay = document.getElementById("sim-svg-dynamic-overlay");
  const incChip = document.getElementById("sim-topo-incident-chip");
  const clearBtn = document.getElementById("btn-clear-sim-incident");
  const inc = simUiState.incidentNode;
  const isDyn = simUiState.routingMode === "rl_dynamic";

  document.querySelectorAll(".sim-svg-node").forEach(g => {
    g.classList.toggle("incident-active", g.dataset.node === inc);
  });

  if (incChip) {
    if (inc !== "none") {
      incChip.innerText = t("sim_incident_active", `⚠️ Incident: ${inc} (2.5 m/s)`, { node: inc });
      incChip.style.color = "var(--danger)";
      incChip.style.borderColor = "var(--danger)";
    } else {
      incChip.innerText = t("sim_no_incident", "No Bottleneck");
      incChip.style.color = "var(--success)";
      incChip.style.borderColor = "var(--success)";
    }
  }
  if (clearBtn) clearBtn.style.display = inc !== "none" ? "inline-block" : "none";
  if (!overlay) return;

  let svgHtml = "";
  if (inc !== "none" && SIM_SVG_NODE_POS[inc]) {
    const p = SIM_SVG_NODE_POS[inc];
    const lbl = isZh() ? `⚠️ ${inc} 限速瓶颈` : `⚠️ ${inc} Bottleneck`;
    svgHtml += `<rect x="${p.x - 42}" y="${p.y < 80 ? p.y - 34 : p.y + 18}" width="84" height="16" rx="4" fill="#7f1d1d" stroke="#ef4444" stroke-width="1" />`;
    svgHtml += `<text x="${p.x}" y="${p.y < 80 ? p.y - 23 : p.y + 29}" text-anchor="middle" font-size="9" fill="#fecaca" font-weight="700">${lbl}</text>`;

    if (isDyn) {
      let dPath = "";
      if (inc === "nt2") dPath = "M 32 46 L 115 46 L 115 108 L 345 108 L 345 46 L 426 46";
      else if (inc === "nt5") dPath = "M 32 108 L 115 108 L 115 46 L 345 46 L 345 108 L 426 108";
      else if (inc === "nt1" || inc === "nt6") dPath = "M 32 108 L 230 108 L 230 46 L 426 46";
      else dPath = "M 32 46 L 230 46 L 230 108 L 426 108";
      const bannerTxt = isZh() ? `🛰️ CAV 感知 ${inc} 拥堵 ➔ 动态绕行` : `🛰️ CAV avoids ${inc} -> Dynamic Detour`;
      svgHtml += `<path d="${dPath}" fill="none" stroke="#10b981" stroke-width="3.2" stroke-dasharray="7,4" marker-end="url(#sim-arrow-green)" opacity="0.92" />`;
      svgHtml += `<rect x="130" y="70" width="200" height="17" rx="4" fill="rgba(6, 78, 59, 0.92)" stroke="#10b981" stroke-width="1" />`;
      svgHtml += `<text x="230" y="81.5" text-anchor="middle" font-size="9" fill="#6ee7b7" font-weight="600">${bannerTxt}</text>`;
    } else {
      const jamTxt = isZh() ? "🛑 静态路径无绕行 · 预计瓶颈排队" : "🛑 Static Route · Bottleneck Queue Jam";
      svgHtml += `<line x1="${Math.max(22, p.x - 86)}" y1="${p.y}" x2="${p.x - 14}" y2="${p.y}" stroke="#ef4444" stroke-width="6" stroke-linecap="round" opacity="0.82" />`;
      svgHtml += `<line x1="${p.x + 14}" y1="${p.y}" x2="${Math.min(438, p.x + 86)}" y2="${p.y}" stroke="#ef4444" stroke-width="6" stroke-linecap="round" opacity="0.82" />`;
      svgHtml += `<rect x="132" y="70" width="196" height="17" rx="4" fill="rgba(127, 29, 29, 0.92)" stroke="#f87171" stroke-width="1" />`;
      svgHtml += `<text x="230" y="81.5" text-anchor="middle" font-size="9" fill="#fecaca" font-weight="600">${jamTxt}</text>`;
    }
  } else if (isDyn) {
    svgHtml += `<line x1="28" y1="46" x2="430" y2="46" stroke="#10b981" stroke-width="2" stroke-dasharray="6,6" opacity="0.55" marker-end="url(#sim-arrow-green)" />`;
    svgHtml += `<line x1="28" y1="108" x2="430" y2="108" stroke="#38bdf8" stroke-width="2" stroke-dasharray="6,6" opacity="0.45" />`;
  }
  overlay.innerHTML = svgHtml;
}

function updateSimConfigDirtyBanner() {
  const banner = document.getElementById("sim-config-dirty-banner");
  const cur = getSimFormConfig();
  const loaded = simUiState.lastMetrics?.decision_config;
  if (!banner) return;
  if (!loaded) {
    banner.style.display = "none";
    return;
  }

  const diffs = [];
  if (cur.signal_policy !== loaded.signal_policy) diffs.push(`${loaded.signal_policy} -> ${cur.signal_policy}`);
  if (cur.routing_mode !== loaded.routing_mode) diffs.push(`${loaded.routing_mode} -> ${cur.routing_mode}`);
  if (cur.rl_objective !== loaded.rl_objective) diffs.push(`${loaded.rl_objective} -> ${cur.rl_objective}`);
  if (cur.incident_node !== loaded.incident_node) diffs.push(`${loaded.incident_node} -> ${cur.incident_node}`);
  if (cur.profile !== loaded.profile) diffs.push(`${loaded.profile} -> ${cur.profile}`);

  if (diffs.length > 0) {
    banner.style.display = "block";
    banner.innerHTML = isZh()
      ? `⚡ <strong>检测到 ${diffs.length} 项配置与当前结果不同</strong> (${diffs.join(" · ")})。点击下方按钮运行并生成 A/B 对照！`
      : `⚡ <strong>${diffs.length} pending parameter change(s)</strong> (${diffs.join(" · ")}). Launch simulation below to generate fresh A/B metrics!`;
  } else {
    banner.style.display = "none";
  }
  renderSimConfigFingerprint(loaded, diffs.length);
}

function renderSimConfigFingerprint(cfg, dirtyCount = 0) {
  const el = document.getElementById("sim-config-fingerprint");
  if (!el) return;
  if (!cfg) {
    el.innerHTML = `<span style="color:var(--text-sub);">${t("sim_fp_loading", "Active run config fingerprint: loading...")}</span>`;
    return;
  }
  const incTxt = cfg.incident_node && cfg.incident_node !== "none"
    ? `⚠️ ${cfg.incident_node}`
    : t("sim_no_incident", "No Bottleneck");
  const dirtyBadge = dirtyCount > 0
    ? `<span class="meta-chip" style="margin-left:auto; color:var(--warning); border-color:var(--warning);">⚡ ${dirtyCount} ${isZh() ? "项待运行" : "pending"}</span>`
    : `<span class="meta-chip" style="margin-left:auto; color:var(--success); border-color:var(--success);">✓ ${isZh() ? "配置已同步" : "Synced"}</span>`;

  el.innerHTML = `
    <span style="color:var(--text-sub); font-weight:700;">📌 ${isZh() ? "输入指纹:" : "Fingerprint:"}</span>
    <span class="meta-chip" style="color:var(--primary-text);">🧠 ${cfg.signal_policy_short || cfg.signal_policy}</span>
    <span class="meta-chip" style="color:var(--success);">🧭 ${cfg.routing_mode_short || cfg.routing_mode}</span>
    <span class="meta-chip" style="color:var(--purple);">🎯 ${cfg.rl_objective_short || cfg.rl_objective}</span>
    <span class="meta-chip" style="color:${cfg.incident_node !== "none" ? "var(--danger)" : "var(--text-sub)"};">🚨 ${incTxt}</span>
    <span class="meta-chip" style="color:var(--warning);">🚗 ${cfg.profile}</span>
    ${dirtyBadge}
  `;
}

function updateSimTopoBadges(profileKey) {
  const meta = SIM_PROFILE_META_UI[profileKey] || SIM_PROFILE_META_UI.baseline;
  const cavEl = document.getElementById("sim-topo-cav");
  const demEl = document.getElementById("sim-topo-demand");
  const badgeEl = document.getElementById("sim-profile-badge");
  if (cavEl) cavEl.innerText = `CAV ${meta.cav}%`;
  if (demEl) demEl.innerText = `${meta.demand.toFixed(1)}x`;
  if (badgeEl) badgeEl.innerText = isZh() ? meta.zh : meta.en;
  renderSimSvgOverlay();
  updateSimConfigDirtyBanner();
}

function syncSimAlgorithmControlsUI() {
  document.querySelectorAll("#sim-signal-policy-group .sim-seg-btn").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.signalPolicy === simUiState.signalPolicy);
  });
  document.querySelectorAll("#sim-routing-mode-group .sim-seg-btn").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.routingMode === simUiState.routingMode);
  });
  document.querySelectorAll("#sim-rl-objective-group .sim-seg-btn").forEach(btn => {
    btn.classList.toggle("active", btn.dataset.rlObjective === simUiState.rlObjective);
  });
  const formulaEl = document.getElementById("sim-objective-formula");
  if (formulaEl) {
    const m = SIM_OBJECTIVE_META_UI[simUiState.rlObjective] || SIM_OBJECTIVE_META_UI.max_efficiency;
    formulaEl.innerHTML = isZh() ? m.zh : m.en;
  }

  const curProfile = document.getElementById("sim-profile")?.value || "baseline";
  document.querySelectorAll(".sim-preset-btn").forEach(btn => {
    const tpl = SIM_PRESET_TEMPLATES[btn.dataset.simPreset];
    const matched = tpl &&
      tpl.signalPolicy === simUiState.signalPolicy &&
      tpl.routingMode === simUiState.routingMode &&
      tpl.rlObjective === simUiState.rlObjective &&
      tpl.profile === curProfile &&
      tpl.incidentNode === simUiState.incidentNode;
    btn.classList.toggle("active", !!matched);
  });

  renderSimSvgOverlay();
  updateSimConfigDirtyBanner();
}

function seekSimVideoByRatio(ratio, message) {
  const player = document.getElementById("sim-video-player");
  if (player && player.style.display !== "none" && player.src) {
    const doSeek = () => {
      const dur = isFinite(player.duration) && player.duration > 0 ? player.duration : 10;
      const targetSec = Math.max(0, Math.min(dur - 0.05, ratio * dur));
      player.currentTime = targetSec;
      player.play().catch(() => {});
      syncSimDynamicsCursor(targetSec, dur);
    };
    if (player.readyState >= 1) doSeek();
    else {
      player.addEventListener("loadedmetadata", doSeek, { once: true });
      player.load();
    }
    if (message) showVideoToast("sim-video-toast", message);
  }
}

function updateSimLiveDecisionPanel(stepItem) {
  const matrixEl = document.getElementById("sim-junction-matrix");
  const feedEl = document.getElementById("sim-decision-feed");
  const stepBadge = document.getElementById("sim-live-step-badge");
  const rrStat = document.getElementById("sim-live-reroute-stat");
  const metrics = simUiState.lastMetrics;
  if (!matrixEl || !feedEl || !metrics) return;

  const pt = stepItem || (simUiState.sampledDynamics.length ? simUiState.sampledDynamics[simUiState.sampledDynamics.length - 1] : null);
  const cfg = metrics.decision_config || {};
  const incNode = cfg.incident_node || "none";
  const curT = pt ? Number(pt.sim_time || 200) : 200;
  const incActive = incNode !== "none" && curT >= 280 && curT <= 680;

  if (stepBadge && pt) {
    stepBadge.innerText = `Ep${pt.episode || 1} · Step ${pt.step} (T=${pt.sim_time}s)`;
  }
  if (rrStat && pt) {
    const predTxt = pt.path_predictability ? ` · ${pt.path_predictability}%` : "";
    rrStat.innerText = isZh()
      ? `绕行 ${pt.rerouted_cum || 0} 车次${predTxt}`
      : `${pt.rerouted_cum || 0} reroutes${predTxt}`;
  }

  const phaseLabels = isZh()
    ? [
        { txt: "🔵 南北放行", color: "var(--primary-text)" },
        { txt: "🟡 东西左转", color: "var(--warning)" },
        { txt: "🟢 东西直右", color: "var(--success)" }
      ]
    : [
        { txt: "🔵 N/S Thru", color: "var(--primary-text)" },
        { txt: "🟡 E/W Left", color: "var(--warning)" },
        { txt: "🟢 E/W Thru", color: "var(--success)" }
      ];

  const phases = pt?.node_phases;
  const queues = pt?.node_queues;
  if (phases && queues) {
    matrixEl.innerHTML = ["nt1", "nt2", "nt3", "nt4", "nt5", "nt6"].map(nid => {
      const pIdx = Number(phases[nid] ?? 0);
      const qVal = Number(queues[nid] ?? 0);
      const pInfo = phaseLabels[pIdx] || phaseLabels[0];
      const isInc = incActive && nid === incNode;
      const qColor = qVal >= 12 ? "var(--danger)" : (qVal >= 6 ? "var(--warning)" : "var(--text-sub)");
      return `
        <div class="sim-junc-card ${isInc ? "is-incident" : ""}">
          <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:2px;">
            <strong style="font-family:monospace;">${nid}${isInc ? " ⚠️" : ""}</strong>
            <span style="color:${qColor}; font-weight:700;">Q=${qVal}</span>
          </div>
          <div style="color:${pInfo.color}; font-size:10px; white-space:nowrap;">${pInfo.txt}</div>
        </div>
      `;
    }).join("");
  }

  const allEvents = metrics.decision_events || [];
  if (!allEvents.length) {
    feedEl.innerHTML = `<div style="color:var(--warning);">${isZh() ? "传统静态路径无自主绕行事件 (0 车次)。" : "Static routing baseline: 0 autonomous CAV detour events."}</div>`;
    return;
  }
  const visible = allEvents.filter(ev => Number(ev.sim_time || 0) <= curT + 0.1).slice(-8).reverse();
  if (!visible.length) {
    feedEl.innerHTML = `<div style="color:var(--text-sub);">T=${curT}s warm-up phase...</div>`;
    return;
  }
  feedEl.innerHTML = visible.map(ev => {
    const isRr = ev.type === "reroute";
    const tag = isRr
      ? `<span style="color:var(--success); font-weight:700;">[Reroute]</span>`
      : `<span style="color:var(--primary-text); font-weight:700;">[Signal]</span>`;
    return `<div class="sim-feed-item"><span style="color:var(--text-sub);">T=${ev.sim_time}s</span> ${tag} ${ev.detail}</div>`;
  }).join("");
}

function syncSimDynamicsCursor(currentSec, duration) {
  const sampled = simUiState.sampledDynamics || [];
  if (!sampled.length || !isFinite(duration) || duration <= 0) return;
  const ratio = Math.max(0, Math.min(1, currentSec / duration));
  let bestIdx = 0;
  let bestDiff = Infinity;
  for (let i = 0; i < sampled.length; i++) {
    const r = Number(sampled[i].progress_ratio ?? (i / Math.max(1, sampled.length - 1)));
    const d = Math.abs(r - ratio);
    if (d < bestDiff) { bestDiff = d; bestIdx = i; }
  }
  const syncEl = document.getElementById("sim-chart-sync-time");
  const pt = sampled[bestIdx];
  if (syncEl && pt) {
    syncEl.innerText = `▶ Ep${pt.episode || 1} Step ${pt.step} (T=${pt.sim_time}s) · ${pt.speed} m/s · Wait ${pt.wait_time}s · Reroutes ${pt.rerouted_cum || 0}`;
    syncEl.style.color = "var(--warning)";
  }
  if (simUiState.activeVideoSeriesIdx !== bestIdx) {
    simUiState.activeVideoSeriesIdx = bestIdx;
    if (simChartDynamics) simChartDynamics.update("none");
    updateSimLiveDecisionPanel(pt);
  }
}

function initSimulationModule() {
  const profileSelect = document.getElementById("sim-profile");
  const radioButtons = document.querySelectorAll("input[name='sim-category']");

  function updateProfiles(cat, selectedVal = null) {
    if (!profileSelect) return;
    const keys = Object.keys(SIM_PROFILE_META_UI).filter(k => SIM_PROFILE_META_UI[k].cat === cat);
    profileSelect.innerHTML = "";
    keys.forEach(k => {
      const opt = document.createElement("option");
      opt.value = k;
      opt.innerText = isZh() ? SIM_PROFILE_META_UI[k].zh : SIM_PROFILE_META_UI[k].en;
      profileSelect.appendChild(opt);
    });
    const targetVal = selectedVal && keys.includes(selectedVal) ? selectedVal : keys[0];
    profileSelect.value = targetVal;
    updateSimTopoBadges(targetVal);
    syncSimAlgorithmControlsUI();
  }
  window._updateProfilesFn = updateProfiles;

  function applySimPresetTemplate(presetKey) {
    const tpl = SIM_PRESET_TEMPLATES[presetKey];
    if (!tpl) return;
    simUiState.signalPolicy = tpl.signalPolicy;
    simUiState.routingMode = tpl.routingMode;
    simUiState.rlObjective = tpl.rlObjective;
    simUiState.incidentNode = tpl.incidentNode;
    const pMeta = SIM_PROFILE_META_UI[tpl.profile] || SIM_PROFILE_META_UI.baseline;
    radioButtons.forEach(r => { r.checked = (r.value === pMeta.cat); });
    updateProfiles(pMeta.cat, tpl.profile);
    syncSimAlgorithmControlsUI();
  }

  radioButtons.forEach(r => r.addEventListener("change", (e) => updateProfiles(e.target.value)));
  profileSelect?.addEventListener("change", (e) => {
    updateSimTopoBadges(e.target.value);
    syncSimAlgorithmControlsUI();
  });

  document.querySelectorAll(".sim-preset-btn").forEach(btn => {
    btn.addEventListener("click", () => applySimPresetTemplate(btn.dataset.simPreset));
  });
  document.querySelectorAll("#sim-signal-policy-group .sim-seg-btn").forEach(btn => {
    btn.addEventListener("click", () => { simUiState.signalPolicy = btn.dataset.signalPolicy; syncSimAlgorithmControlsUI(); });
  });
  document.querySelectorAll("#sim-routing-mode-group .sim-seg-btn").forEach(btn => {
    btn.addEventListener("click", () => { simUiState.routingMode = btn.dataset.routingMode; syncSimAlgorithmControlsUI(); });
  });
  document.querySelectorAll("#sim-rl-objective-group .sim-seg-btn").forEach(btn => {
    btn.addEventListener("click", () => { simUiState.rlObjective = btn.dataset.rlObjective; syncSimAlgorithmControlsUI(); });
  });
  document.querySelectorAll(".sim-svg-node").forEach(nodeG => {
    nodeG.addEventListener("click", () => {
      const nid = nodeG.dataset.node;
      simUiState.incidentNode = (simUiState.incidentNode === nid) ? "none" : nid;
      syncSimAlgorithmControlsUI();
    });
  });
  document.getElementById("btn-clear-sim-incident")?.addEventListener("click", () => {
    simUiState.incidentNode = "none";
    syncSimAlgorithmControlsUI();
  });

  const btnQuickContrast = document.getElementById("btn-sim-quick-contrast");
  btnQuickContrast?.addEventListener("click", () => {
    const isFixed = simUiState.signalPolicy === "fixed_time" && simUiState.routingMode === "static_route";
    if (isFixed) {
      simUiState.signalPolicy = "rl_heterognn";
      simUiState.routingMode = "rl_dynamic";
      simUiState.rlObjective = "max_efficiency";
      btnQuickContrast.innerText = t("sim_quick_contrast_to_fixed");
    } else {
      simUiState.signalPolicy = "fixed_time";
      simUiState.routingMode = "static_route";
      simUiState.rlObjective = "balanced";
      btnQuickContrast.innerText = t("sim_quick_contrast_to_rl");
    }
    syncSimAlgorithmControlsUI();
  });

  updateProfiles("cav", "baseline");
  syncSimAlgorithmControlsUI();

  document.getElementById("btn-toggle-sim-advanced")?.addEventListener("click", () => {
    const p = document.getElementById("sim-advanced-panel");
    const icon = document.getElementById("sim-adv-toggle-icon");
    const hidden = p.style.display === "none";
    p.style.display = hidden ? "block" : "none";
    if (icon) icon.innerText = hidden ? "▲" : "▼";
  });
  document.getElementById("btn-toggle-sim-log")?.addEventListener("click", () => {
    const b = document.getElementById("sim-terminal");
    const icon = document.getElementById("sim-log-toggle-icon");
    const hidden = b.style.display === "none";
    b.style.display = hidden ? "block" : "none";
    if (icon) icon.innerText = hidden ? "▲" : "▼";
  });

  document.getElementById("sim-compare-base-select")?.addEventListener("change", async (e) => {
    simUiState.compareBaseId = e.target.value;
    if (!currentSimRunId || !e.target.value) return;
    const res = await fetch(`/api/simulation/compare?current=${encodeURIComponent(currentSimRunId)}&baseline=${encodeURIComponent(e.target.value)}&lang=${encodeURIComponent(currentLang)}`);
    if (res.ok) {
      const d = await res.json();
      renderSimAbComparison(d.comparison);
    }
  });

  document.querySelectorAll("#sim-metric-pills .sim-metric-pill").forEach(pill => {
    pill.addEventListener("click", () => {
      document.querySelectorAll("#sim-metric-pills .sim-metric-pill").forEach(p => p.classList.remove("active"));
      pill.classList.add("active");
      activeSimMetric = pill.dataset.metric;
      if (simUiState.lastMetrics) renderSimBenchmarkChart(simUiState.lastMetrics);
    });
  });

  const btnCompAlgo = document.getElementById("btn-sim-comp-algo");
  const btnCompHist = document.getElementById("btn-sim-comp-history");
  btnCompAlgo?.addEventListener("click", () => {
    simUiState.compMode = "algo";
    btnCompAlgo.classList.add("active");
    btnCompHist.classList.remove("active");
    if (simUiState.lastMetrics) renderSimBenchmarkChart(simUiState.lastMetrics);
  });
  btnCompHist?.addEventListener("click", () => {
    simUiState.compMode = "history";
    btnCompHist.classList.add("active");
    btnCompAlgo.classList.remove("active");
    if (simUiState.lastMetrics) renderSimBenchmarkChart(simUiState.lastMetrics);
  });

  const dynBtns = [
    { el: document.getElementById("btn-sim-dyn-speed"), mode: "speed" },
    { el: document.getElementById("btn-sim-dyn-platoon"), mode: "platoon" },
    { el: document.getElementById("btn-sim-dyn-rl"), mode: "rl" }
  ];
  dynBtns.forEach(({ el, mode }) => {
    el?.addEventListener("click", () => {
      simUiState.dynMode = mode;
      dynBtns.forEach(b => b.el && b.el.classList.toggle("active", b.mode === mode));
      if (simUiState.lastMetrics) renderSimDynamicsChart(simUiState.lastMetrics);
    });
  });

  document.getElementById("card-sim-peak-wait")?.addEventListener("click", () => {
    const sm = simUiState.lastMetrics?.summary;
    if (sm && sm.has_real_step_metrics) {
      seekSimVideoByRatio(sm.peak_wait_ratio || 0, `🛑 Peak wait Step ${sm.peak_wait_step} (T=${sm.peak_wait_sim_time}s)`);
    }
  });

  document.getElementById("sim-history-select")?.addEventListener("change", (e) => {
    if (e.target.value) loadSpecificSimRun(e.target.value);
  });

  document.getElementById("btn-delete-sim-run")?.addEventListener("click", async () => {
    if (!currentSimRunId) return;
    const res = await fetch(`/api/simulation/run/${encodeURIComponent(currentSimRunId)}`, { method: "DELETE" });
    if (res.ok) {
      currentSimRunId = null;
      simUiState.lastLoadedMetricsRunId = "";
      await loadSimHistory(true);
    }
  });

  document.getElementById("select-sim-speed")?.addEventListener("change", (e) => {
    const p = document.getElementById("sim-video-player");
    if (p) p.playbackRate = parseFloat(e.target.value) || 1.0;
  });

  document.getElementById("btn-snapshot-sim")?.addEventListener("click", () => {
    const player = document.getElementById("sim-video-player");
    if (!player || player.style.display === "none" || !player.videoWidth) {
      showVideoToast("sim-video-toast", "Load a simulation video first");
      return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = player.videoWidth || 1280;
    canvas.height = player.videoHeight || 720;
    canvas.getContext("2d").drawImage(player, 0, 0, canvas.width, canvas.height);
    const a = document.createElement("a");
    a.href = canvas.toDataURL("image/png");
    a.download = `sim_snapshot_${currentSimRunId || Date.now()}.png`;
    a.click();
    showVideoToast("sim-video-toast", "📸 Snapshot saved");
  });

  document.getElementById("sim-video-player")?.addEventListener("timeupdate", (e) => {
    syncSimDynamicsCursor(e.target.currentTime || 0, e.target.duration || 0);
  });

  document.getElementById("btn-download-sim-video")?.addEventListener("click", () => {
    if (currentSimRunId) window.location.href = `/api/simulation/download/video/${currentSimRunId}`;
  });
  document.getElementById("btn-download-sim-metrics")?.addEventListener("click", () => {
    if (!currentSimRunId) return;
    const q = simUiState.lastMetrics?.has_real_step_metrics ? "?type=steps" : "";
    window.location.href = `/api/simulation/download/metrics/${currentSimRunId}${q}`;
  });
  document.getElementById("btn-download-sim-log")?.addEventListener("click", () => {
    if (currentSimRunId) window.location.href = `/api/simulation/download/logs/${currentSimRunId}`;
  });

  const runBtn = document.getElementById("btn-run-sim");
  runBtn?.addEventListener("click", async () => {
    const payload = getSimFormConfig();
    runBtn.disabled = true;
    runBtn.innerText = t("sim_run_btn_busy", "⏳ Running closed-loop RL simulation...");
    updateSimStepper(3);

    const progressBox = document.getElementById("sim-progress-box");
    const loadingOverlay = document.getElementById("sim-video-loading");
    if (progressBox) progressBox.style.display = "block";
    if (loadingOverlay) loadingOverlay.style.display = "flex";

    try {
      const res = await fetch("/api/simulation/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      if (!res.ok) {
        const d = await res.json().catch(() => ({}));
        alert(d.detail || "Simulation failed to start");
        runBtn.disabled = false;
        runBtn.innerText = t("sim_run_btn");
        if (loadingOverlay) loadingOverlay.style.display = "none";
        if (progressBox) progressBox.style.display = "none";
        updateSimStepper(2);
        return;
      }
      startSimPolling();
    } catch (_) {
      runBtn.disabled = false;
      runBtn.innerText = t("sim_run_btn");
      if (loadingOverlay) loadingOverlay.style.display = "none";
    }
  });

  checkSimStatus();
  loadSimHistory(true);
}

function populateSimCompareSelect(currentRunId, selectedBaseId) {
  const sel = document.getElementById("sim-compare-base-select");
  if (!sel) return;
  const others = (simUiState.historyList || []).filter(h => h.run_id !== currentRunId);
  sel.innerHTML = "";
  others.forEach(h => {
    const opt = document.createElement("option");
    opt.value = h.run_id;
    opt.innerText = `${h.strategy_tag} · ${h.profile} [${h.throughput_veh} veh]`;
    sel.appendChild(opt);
  });
  if (selectedBaseId && others.some(h => h.run_id === selectedBaseId)) sel.value = selectedBaseId;
  else if (others.length > 0) sel.value = others[0].run_id;
}

function renderSimAbComparison(comp) {
  const card = document.getElementById("sim-ab-compare-card");
  const tagsEl = document.getElementById("sim-ab-diff-tags");
  const gridEl = document.getElementById("sim-ab-metrics-grid");
  if (!card || !tagsEl || !gridEl) return;
  if (!comp) { card.style.display = "none"; return; }

  card.style.display = "block";
  populateSimCompareSelect(comp.current_run_id, comp.baseline_run_id);

  tagsEl.innerHTML = (comp.config_diffs || []).map(d =>
    `<span class="meta-chip" style="color:var(--primary-text);">${d}</span>`
  ).join("");

  const fmtDelta = (val, pct, unit, higherIsBetter) => {
    const num = Number(val || 0);
    const p = Number(pct || 0);
    const good = higherIsBetter ? num >= 0 : num <= 0;
    const sign = num > 0 ? "+" : "";
    const pSign = p > 0 ? "+" : "";
    const col = num === 0 ? "var(--text-sub)" : (good ? "var(--success)" : "var(--danger)");
    return { main: `${sign}${num}${unit}`, sub: `${pSign}${p}%`, color: col };
  };

  const dFlow = fmtDelta(comp.throughput_delta, comp.throughput_pct, isZh() ? " 辆" : " veh", true);
  const dTravel = fmtDelta(comp.travel_time_delta, comp.travel_time_pct, " s", false);
  const dWait = fmtDelta(comp.wait_time_delta, comp.wait_time_pct, " s", false);
  const rrCur = comp.rerouted_cur || 0;
  const predTxt = comp.predictability_cur != null ? `${comp.predictability_cur}%` : "--";

  gridEl.innerHTML = `
    <div class="sim-ab-box">
      <div style="font-size:10.5px; color:var(--text-sub);">🚀 ${isZh() ? "通行吞吐增益" : "Throughput"}</div>
      <div style="font-size:15px; font-weight:800; color:${dFlow.color};">${dFlow.main}</div>
      <div style="font-size:10.5px; color:${dFlow.color};">${dFlow.sub}</div>
    </div>
    <div class="sim-ab-box">
      <div style="font-size:10.5px; color:var(--text-sub);">⏱️ ${isZh() ? "行程时间" : "Travel Time"}</div>
      <div style="font-size:15px; font-weight:800; color:${dTravel.color};">${dTravel.main}</div>
      <div style="font-size:10.5px; color:${dTravel.color};">${dTravel.sub}</div>
    </div>
    <div class="sim-ab-box">
      <div style="font-size:10.5px; color:var(--text-sub);">🛑 ${isZh() ? "等待延误" : "Queue Delay"}</div>
      <div style="font-size:15px; font-weight:800; color:${dWait.color};">${dWait.main}</div>
      <div style="font-size:10.5px; color:${dWait.color};">${dWait.sub}</div>
    </div>
    <div class="sim-ab-box">
      <div style="font-size:10.5px; color:var(--text-sub);">🛰️ ${isZh() ? "自主避堵" : "CAV Reroutes"}</div>
      <div style="font-size:15px; font-weight:800; color:${rrCur > 0 ? "var(--success)" : "var(--text-sub)"};">${rrCur}</div>
      <div style="font-size:10.5px; color:var(--primary-text);">Pred. ${predTxt}</div>
    </div>
  `;
}

async function loadSimHistory(autoSelectFirst = false) {
  try {
    const res = await fetch(`/api/simulation/history?lang=${encodeURIComponent(currentLang)}&t=${Date.now()}`);
    if (!res.ok) return;
    const data = await res.json();
    const select = document.getElementById("sim-history-select");
    if (!select || !data.history) return;

    simUiState.historyList = data.history;
    select.innerHTML = "";
    data.history.forEach((h, idx) => {
      const opt = document.createElement("option");
      opt.value = h.run_id;
      opt.innerText = `${idx + 1}. ${h.strategy_tag} · ${h.profile}`;
      select.appendChild(opt);
    });

    if (currentSimRunId && data.history.some(h => h.run_id === currentSimRunId)) {
      select.value = currentSimRunId;
      populateSimCompareSelect(currentSimRunId, simUiState.compareBaseId);
    } else if ((autoSelectFirst || !currentSimRunId) && data.history.length > 0) {
      const best = data.history.find(h => h.signal_policy === "rl_heterognn") || data.history[0];
      select.value = best.run_id;
      loadSpecificSimRun(best.run_id);
    }
  } catch (_) {}
}

function loadSpecificSimRun(runId) {
  currentSimRunId = runId;
  const player = document.getElementById("sim-video-player");
  const placeholder = document.getElementById("sim-video-placeholder");
  const loadingOverlay = document.getElementById("sim-video-loading");
  if (loadingOverlay) loadingOverlay.style.display = "none";
  if (placeholder) placeholder.style.display = "none";

  if (player) {
    player.src = `/api/simulation/video/${runId}?t=${Date.now()}`;
    player.load();
    player.style.display = "block";
    player.dataset.loadedRunId = runId;
  }
  const curIdEl = document.getElementById("sim-current-id");
  if (curIdEl) curIdEl.innerText = runId;
  loadSimMetricsAndCharts(runId);
}

async function loadSimMetricsAndCharts(runId) {
  try {
    const res = await fetch(`/api/simulation/metrics/${runId}?lang=${encodeURIComponent(currentLang)}&t=${Date.now()}`);
    if (!res.ok) return;
    const data = await res.json();
    simUiState.lastMetrics = data;
    simUiState.lastLoadedMetricsRunId = runId;

    const sm = data.summary || {};
    const setTxt = (id, v) => { const el = document.getElementById(id); if (el) el.innerText = v; };
    updateSimConfigDirtyBanner();

    const metaBadge = document.getElementById("sim-result-meta-badge");
    if (metaBadge) metaBadge.innerText = sm.strategy_tag || "H.264 Telemetry";

    setTxt("sim-hero-throughput", sm.throughput_veh ? String(sm.throughput_veh) : "--");
    const badge = document.getElementById("sim-improvement-badge");
    if (badge && data.ab_comparison) {
      const dp = data.ab_comparison.throughput_pct;
      badge.innerText = dp >= 0 ? `+${dp}% vs baseline` : `${dp}% vs baseline`;
      badge.style.color = dp >= 0 ? "var(--success)" : "var(--danger)";
    }

    const pillsEl = document.getElementById("sim-hero-pills");
    if (pillsEl) {
      pillsEl.innerHTML = "";
      const pills = [
        { dot: "#38bdf8", label: "CAV", val: `${Math.round((sm.cav_rate ?? 1) * 100)}%` },
        { dot: "#f59e0b", label: isZh() ? "需求" : "Demand", val: `${Number(sm.demand_multiplier ?? 1).toFixed(1)}x` },
        { dot: "#10b981", label: isZh() ? "自主绕行" : "Reroutes", val: `${sm.rerouted_total || 0}` }
      ];
      if (sm.path_predictability_pct != null) {
        pills.push({ dot: "#a855f7", label: isZh() ? "可预测率" : "Predictability", val: `${sm.path_predictability_pct}%` });
      }
      pills.forEach(p => {
        const sp = document.createElement("span");
        sp.className = "region-total-pill";
        sp.innerHTML = `<span style="width:7px;height:7px;border-radius:50%;background:${p.dot};display:inline-block;"></span><span>${p.label}</span><strong>${p.val}</strong>`;
        pillsEl.appendChild(sp);
      });
    }

    setTxt("sim-kpi-speed", `${sm.speed_mps || 0} m/s`);
    setTxt("sim-kpi-speed-kmh", `${sm.speed_kmh || 0} km/h`);
    setTxt("sim-kpi-travel", `${sm.travel_time_s || 0} s`);
    setTxt("sim-kpi-dist-sub", `${sm.total_distance_km || 0} km`);
    setTxt("sim-kpi-wait", `${sm.wait_time_s || 0} s`);
    setTxt("sim-kpi-wait-sub", sm.peak_wait_step != null ? `Peak Step ${sm.peak_wait_step}` : "Mean Wait");
    setTxt("sim-kpi-fuel", `${sm.fuel_consumption_g || 0} g`);
    setTxt("sim-kpi-eff-sub", `${sm.energy_efficiency || 0} m/g`);

    renderSimAbComparison(data.ab_comparison);
    renderSimBenchmarkChart(data);
    renderSimDynamicsChart(data);

    const midIdx = simUiState.sampledDynamics.length
      ? Math.min(simUiState.sampledDynamics.length - 1, Math.floor(simUiState.sampledDynamics.length * 0.55))
      : -1;
    updateSimLiveDecisionPanel(midIdx >= 0 ? simUiState.sampledDynamics[midIdx] : null);
  } catch (_) {}
}

function renderSimBenchmarkChart(data) {
  const canvas = document.getElementById("chart-sim-benchmark");
  if (!canvas || !window.Chart || !data) return;
  const ctx = canvas.getContext("2d");
  if (simChartBenchmark) simChartBenchmark.destroy();

  const pal = chartPalette();
  const isHist = simUiState.compMode === "history";
  const src = isHist ? (data.history_comparison || {}) : (data.benchmarks || {});
  const labels = isHist ? (src.labels || []) : (src.algorithms || []);

  const cfgMap = {
    travel_time: { label: isZh() ? "平均行程时间 (s)" : "Avg Travel Time (s)", data: src.travel_time || [], accent: "#0284c7" },
    wait_time: { label: isZh() ? "平均排队延误 (s)" : "Avg Queue Delay (s)", data: src.wait_time || [], accent: "#d97706" },
    fuel: { label: isZh() ? "单车平均能耗 (g)" : "Avg Fuel / Veh (g)", data: src.fuel_consumption || [], accent: "#059669" },
    capacity: { label: isZh() ? "通行吞吐量 (辆)" : "Throughput (veh)", data: src.throughput || [], accent: "#7c3aed" }
  };
  const cur = cfgMap[activeSimMetric] || cfgMap.travel_time;
  const colors = labels.map((_, idx) => idx === 0 ? cur.accent : (idx === 1 ? pal.barSecondary : pal.barTertiary));

  simChartBenchmark = new Chart(ctx, {
    type: "bar",
    data: { labels, datasets: [{ label: cur.label, data: cur.data, backgroundColor: colors, borderRadius: 4 }] },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      plugins: { legend: { labels: { color: pal.muted, font: { size: 10.5 } } } },
      scales: {
        x: { ticks: { color: pal.tick, font: { size: 10 } }, grid: { color: pal.grid } },
        y: { beginAtZero: true, ticks: { color: pal.muted, font: { size: 10 } }, grid: { color: pal.grid } }
      }
    }
  });
}

const simVerticalCursorPlugin = {
  id: "simVerticalCursor",
  afterDatasetsDraw(chart) {
    const idx = simUiState.activeVideoSeriesIdx;
    if (idx < 0) return;
    const meta = chart.getDatasetMeta(0);
    if (!meta || !meta.data || !meta.data[idx]) return;
    const x = meta.data[idx].x;
    const { top, bottom } = chart.chartArea;
    const ctx = chart.ctx;
    ctx.save();
    ctx.beginPath();
    ctx.moveTo(x, top);
    ctx.lineTo(x, bottom);
    ctx.lineWidth = 1.8;
    ctx.strokeStyle = "#f59e0b";
    ctx.setLineDash([4, 3]);
    ctx.stroke();
    ctx.restore();
  }
};

function renderSimDynamicsChart(data) {
  const canvas = document.getElementById("chart-sim-dynamics");
  if (!canvas || !window.Chart || !data) return;
  const ctx = canvas.getContext("2d");
  if (simChartDynamics) { simChartDynamics.destroy(); simChartDynamics = null; }

  const dynamics = data.dynamics || [];
  if (!data.has_real_step_metrics || !dynamics.length) return;

  const pal = chartPalette();
  const stride = Math.max(1, Math.floor(dynamics.length / 80));
  const sampled = dynamics.filter((_, idx) => idx % stride === 0 || idx === dynamics.length - 1);
  simUiState.sampledDynamics = sampled;
  simUiState.activeVideoSeriesIdx = -1;

  const labels = sampled.map(d => `${Math.round(d.sim_time)}s`);
  const mode = simUiState.dynMode;
  let datasets = [];

  if (mode === "platoon") {
    datasets = [
      { label: "Platoon Ratio (%)", data: sampled.map(d => d.platoon_ratio), borderColor: "#d97706", tension: 0.25, pointRadius: 1.5, yAxisID: "y" },
      { label: "CAV Reroutes", data: sampled.map(d => d.rerouted_cum || 0), borderColor: "#059669", tension: 0.25, pointRadius: 1.5, yAxisID: "y1" }
    ];
  } else if (mode === "rl") {
    datasets = [
      { label: "Path Predictability (%)", data: sampled.map(d => d.path_predictability || 0), borderColor: "#7c3aed", tension: 0.25, pointRadius: 1.5, yAxisID: "y" },
      { label: "RL Signal Reward", data: sampled.map(d => d.rl_signal_reward || 0), borderColor: "#0284c7", tension: 0.25, pointRadius: 1.5, yAxisID: "y1" }
    ];
  } else {
    datasets = [
      { label: "Avg Speed (m/s)", data: sampled.map(d => d.speed), borderColor: "#0284c7", tension: 0.25, pointRadius: 1.5, yAxisID: "y" },
      { label: "Avg Wait Delay (s)", data: sampled.map(d => d.wait_time), borderColor: "#d97706", tension: 0.25, pointRadius: 1.5, yAxisID: "y1" }
    ];
  }

  simChartDynamics = new Chart(ctx, {
    type: "line",
    data: { labels, datasets },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: { legend: { labels: { color: pal.muted, font: { size: 10 }, boxWidth: 10 } } },
      scales: {
        x: { ticks: { color: pal.muted, font: { size: 9.5 }, maxTicksLimit: 10 }, grid: { color: pal.grid } },
        y: { beginAtZero: mode !== "rl", position: "left", ticks: { color: pal.tick, font: { size: 9.5 } }, grid: { color: pal.grid } },
        y1: { beginAtZero: mode !== "rl", position: "right", ticks: { color: pal.muted, font: { size: 9.5 } }, grid: { drawOnChartArea: false } }
      }
    },
    plugins: [simVerticalCursorPlugin]
  });

  canvas.onclick = (evt) => {
    const pts = simChartDynamics.getElementsAtEventForMode(evt, "nearest", { intersect: false }, true);
    if (!pts.length) return;
    const idx = pts[0].index;
    const stepItem = sampled[idx];
    if (stepItem) {
      seekSimVideoByRatio(Number(stepItem.progress_ratio ?? (idx / Math.max(1, sampled.length - 1))), `Step ${stepItem.step} (T=${stepItem.sim_time}s)`);
    }
  };
}

async function checkSimStatus() {
  try {
    const res = await fetch("/api/simulation/status");
    if (!res.ok) return;
    const data = await res.json();
    const badge = document.getElementById("sim-status-badge");
    const terminal = document.getElementById("sim-terminal");
    const runBtn = document.getElementById("btn-run-sim");
    const progressBox = document.getElementById("sim-progress-box");
    const progressLabel = document.getElementById("sim-progress-label");
    const progressBar = document.getElementById("sim-progress-bar");
    const progressText = document.getElementById("sim-progress-text");
    const loadingOverlay = document.getElementById("sim-video-loading");

    if (badge) {
      badge.innerText = data.status === "running"
        ? t("sim_status_running", "Running")
        : (data.status === "completed" ? t("sim_status_completed", "Completed") : t("sim_status_ready", "Ready"));
    }
    if (terminal && data.logs && data.logs.length) {
      terminal.innerText = data.logs.join("\n");
      terminal.scrollTop = terminal.scrollHeight;
    }

    if (data.status === "running") {
      if (runBtn) { runBtn.disabled = true; runBtn.innerText = t("sim_run_btn_busy"); }
      updateSimStepper(3);
      if (progressBox) progressBox.style.display = "block";
      if (progressLabel) progressLabel.innerText = data.stage || "Running...";
      if (progressBar) progressBar.style.width = `${data.progress_pct || 0}%`;
      if (progressText) progressText.innerText = `${data.progress_pct || 0}%`;
      if (loadingOverlay) loadingOverlay.style.display = "flex";
      startSimPolling();
    } else {
      if (runBtn) { runBtn.disabled = false; runBtn.innerText = t("sim_run_btn"); }
      if (loadingOverlay) loadingOverlay.style.display = "none";
      stopSimPolling();

      const completedAt = Number(data.completed_at || 0);
      const justFinished = completedAt > 0 && completedAt !== simUiState.lastCompletedAt;
      if (data.status === "completed") {
        updateSimStepper(4);
        if (progressBox) progressBox.style.display = "block";
        if (progressLabel) progressLabel.innerText = `✅ ${data.stage}`;
        if (progressBar) progressBar.style.width = "100%";
        if (progressText) progressText.innerText = "100%";
      } else {
        updateSimStepper(2);
      }

      const runId = data.run_id || data.recent_run_id;
      if (runId && justFinished) {
        simUiState.lastCompletedAt = completedAt;
        await loadSimHistory(false);
        loadSpecificSimRun(runId);
      }
    }
  } catch (_) {}
}

function startSimPolling() {
  if (!simPollTimer) simPollTimer = setInterval(checkSimStatus, 1000);
}
function stopSimPolling() {
  if (simPollTimer) { clearInterval(simPollTimer); simPollTimer = null; }
}
