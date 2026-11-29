/* T3 仿真 Web 控制平台 —— 纯原生 JS 前端。所有数据均来自 API / SSE，无假数据。 */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const STATUS_TEXT = {
    pending: "等待启动",
    running: "运行中",
    completed: "已完成",
    failed: "失败",
    cancelled: "已取消",
  };

  let currentRunId = null;   // 当前展示的 run id
  let es = null;             // 当前 EventSource
  let logLines = [];         // 当前展示 run 的日志行
  let watchingRunId = null;  // 正在实时 SSE 监听的 run id
  let logPollTimer = null;   // 原始运行日志的兜底轮询（防止内网 SSE 断流）

  const el = {
    healthDot: $("health-dot"), healthText: $("health-text"),
    form: $("run-form"), episodes: $("episodes"), seed: $("seed"), profile: $("profile"),
    startBtn: $("start-btn"), cancelBtn: $("cancel-btn"), history: $("history"),
    video: $("video"), videoSrc: $("video-src"), videoState: $("video-state"),
    placeholder: $("video-placeholder"),
    status: $("status"), progress: $("progress"), progressText: $("progress-text"),
    metrics: $("metrics"), lastLog: $("last-log"), summary: $("run-summary"),
  };

  // ---------- 关键元素缺失检查：避免因旧版 HTML 混用而静默崩溃 ----------
  const MISSING = Object.keys(el).filter(function (k) { return !el[k]; });
  if (MISSING.length > 0) {
    var msg = "页面关键元素缺失（" + MISSING.join(", ") + "）。" +
      "可能是浏览器缓存了旧版页面，请强制刷新（Ctrl+F5 / Cmd+Shift+R）后重试。";
    if (el.summary) el.summary.textContent = msg;
    if (el.startBtn) el.startBtn.disabled = true;
    if (el.cancelBtn) el.cancelBtn.disabled = true;
    if (el.lastLog) el.lastLog.textContent = msg;
    throw new Error(msg);
  }

  // ---------- 健康检查 ----------
  async function checkHealth() {
    try {
      const res = await fetch("/api/health");
      if (!res.ok) throw new Error(res.status);
      const data = await res.json();
      setHealth(true, data.active_run ? "边缘节点在线 · 正在执行仿真" : "边缘节点在线 · 当前空闲");
    } catch (e) {
      setHealth(false, "服务不可用");
    }
  }
  function setHealth(ok, text) {
    el.healthDot.className = "dot " + (ok ? "ok" : "bad");
    el.healthText.textContent = text;
  }

  // ---------- 状态 / 进度 / 指标渲染 ----------
  function renderRun(run) {
    el.status.textContent = STATUS_TEXT[run.status] || run.status;
    el.status.className = "status-value " + run.status;
    el.progress.style.width = (run.progress || 0) + "%";
    el.progressText.textContent = (run.progress || 0) + "%";
    renderMetrics(run.metrics || {});
    renderVideo(run);
    renderSummary(run);
    // 取消按钮状态
    el.cancelBtn.disabled = !(run.status === "pending" || run.status === "running");
    el.startBtn.disabled = (run.status === "pending" || run.status === "running");
  }

  function renderSummary(run) {
    const status = STATUS_TEXT[run.status] || run.status;
    const base = "任务 " + run.id.slice(0, 8) + " · " + run.episodes + " 回合 · seed " + run.seed + " · " + (run.profile_label || run.profile || "基准场景");
    if (run.status === "running" || run.status === "pending") {
      el.summary.className = "run-summary active";
      el.summary.textContent = "正在执行：" + base + "。真实推理与视频生成通常约需 3 分钟。";
    } else if (run.status === "completed") {
      el.summary.className = "run-summary done";
      el.summary.textContent = "已完成：" + base + "。视频和指标均可查看。";
    } else {
      el.summary.className = "run-summary";
      el.summary.textContent = status + "：" + base + "。";
    }
  }

  function renderMetrics(m) {
    const cards = [
      { label: "平均速度 (m/s)", key: "avg_speed", unit: " m/s" },
      { label: "平均等待 (s)", key: "avg_wait_time", unit: " s" },
      { label: "旅行时间 (s)", key: "avg_travel_time", unit: " s" },
      { label: "平均油耗 (L)", key: "avg_fuel_consumption", unit: " L" },
      { label: "驶离车辆数 (600 s)", key: "throughput", unit: " 辆" },
      { label: "回合步数", key: "steps", unit: "" },
      { label: "交通需求倍率", key: "traffic_demand_multiplier", unit: "×" },
      { label: "CAV 渗透率", key: "cav_penetration_rate", unit: "" },
    ];
    if (!m || Object.keys(m).length === 0) {
      el.metrics.innerHTML = '<div class="metric"><div class="m-value" style="font-size:14px">等待运行完成…</div></div>';
      return;
    }
    el.metrics.innerHTML = cards.map((c) => {
      let v = m[c.key] !== undefined && m[c.key] !== "N/A" ? m[c.key] : "—";
      if (c.key === "cav_penetration_rate" && v !== "—") v = String(Number(v) * 100) + "%";
      return '<div class="metric"><div class="m-label">' + c.label + '</div>' +
        '<div class="m-value">' + v + c.unit + "</div></div>";
    }).join("");
  }

  function renderVideo(run) {
    const isDone = run.status === "completed";
    if (isDone && run.artifacts && run.artifacts.includes("edge_demo.mp4")) {
      el.videoState.textContent = "可播放";
      el.videoState.className = "tag ready";
      el.placeholder.style.display = "none";
      el.video.style.display = "block";
      const url = "/api/runs/" + run.id + "/artifacts/edge_demo.mp4";
      if (el.videoSrc.getAttribute("src") !== url) {
        el.videoSrc.setAttribute("src", url);
        el.video.load();
        el.video.play().catch(function () { /* 自动播放被拦截则忽略 */ });
      }
    } else {
      el.videoState.textContent = run.status === "running" ? "渲染中…" : "未就绪";
      el.videoState.className = "tag";
      el.video.style.display = "none";
      el.placeholder.style.display = "grid";
    }
  }

  function appendLog(line) {
    logLines.push(line);
    if (logLines.length > 400) logLines.shift();
    el.lastLog.textContent = logLines.join("\n");
    el.lastLog.scrollTop = el.lastLog.scrollHeight;
  }

  function replaceLogs(lines) {
    logLines = lines.slice(-400);
    el.lastLog.textContent = logLines.join("\n");
    el.lastLog.scrollTop = el.lastLog.scrollHeight;
  }

  // SSE 用于及时更新状态；实际仿真日志另从已挂载的产物文件读取。
  // 这样在部分内网设备会中断长连接时，展示仍会持续显示真实步骤。
  async function refreshRuntimeLog(runId) {
    try {
      const response = await fetch("/api/runs/" + runId + "/artifacts/demo_runtime.log", { cache: "no-store" });
      if (!response.ok) return; // 容器刚启动时日志文件尚未创建，下一轮再读
      const text = await response.text();
      const lines = text.split(/\r?\n/).filter(function (line) { return line.trim(); });
      if (lines.length) replaceLogs(lines);
    } catch (e) { /* 短暂网络波动不影响 SSE，下一轮继续 */ }
  }

  function stopLogPolling() {
    if (logPollTimer) {
      clearInterval(logPollTimer);
      logPollTimer = null;
    }
  }

  // ---------- SSE ----------
  function connectSSE(runId) {
    if (es) es.close();
    stopLogPolling();
    watchingRunId = runId;
    logLines = [];
    el.lastLog.textContent = "";
    refreshRuntimeLog(runId);
    logPollTimer = setInterval(function () { refreshRuntimeLog(runId); }, 1500);
    es = new EventSource("/api/runs/" + runId + "/events");
    es.onmessage = function (ev) {
      let msg;
      try { msg = JSON.parse(ev.data); } catch (e) { return; }
      if (msg.run) {
        currentRunId = msg.run.id;
        renderRun(msg.run);
      }
      if (msg.log && msg.type !== "snapshot") appendLog(msg.log);
      if (msg.type === "run_end") {
        es.close(); es = null; watchingRunId = null; stopLogPolling();
        refreshRuntimeLog(runId);
        refreshHistory();
      }
    };
    es.onerror = function () {
      // 短暂错误由 EventSource 自动重连；完成态则关闭
      if (es && watchingRunId && $("status").classList.contains("completed")) {
        es.close(); es = null; watchingRunId = null;
        stopLogPolling();
        refreshHistory();
      }
    };
  }

  // ---------- 历史列表 ----------
  async function refreshHistory() {
    try {
      const res = await fetch("/api/runs");
      const data = await res.json();
      const runs = data.runs || [];
      if (runs.length === 0) {
        el.history.innerHTML = '<li class="empty">暂无运行记录</li>';
        return;
      }
      el.history.innerHTML = runs.map(function (r) {
        const active = r.id === currentRunId ? " active" : "";
        const current = r.status === "pending" || r.status === "running";
        const itemClass = current ? " current" : "";
        return '<li class="h-item' + active + itemClass + '" data-id="' + r.id + '">' +
          '<div class="h-top"><span class="h-id">' + r.id.slice(0, 10) + "…</span>" +
          '<span class="h-badge ' + r.status + '">' + (current ? "当前任务 · " : "") + (STATUS_TEXT[r.status] || r.status) + "</span></div>" +
          '<div class="h-meta"><span>episodes=' + r.episodes + "</span>" +
          "<span>seed=" + r.seed + "</span><span>" + (r.profile_label || r.profile || "基准") + "</span><span>" + r.created_at + "</span></div>" +
          "</li>";
      }).join("");
      // 点击历史项回放
      el.history.querySelectorAll(".h-item").forEach(function (li) {
        li.addEventListener("click", function () {
          selectRun(li.dataset.id);
        });
      });
    } catch (e) { /* 忽略 */ }
  }

  function selectRun(runId) {
    fetch("/api/runs/" + runId)
      .then(function (r) { return r.ok ? r.json() : Promise.reject(); })
      .then(function (run) {
        // 若正在实时监听其它 run，则先断开
        if (watchingRunId && watchingRunId !== runId) { es && es.close(); es = null; }
        watchingRunId = null;
        // 展示静态快照
        renderRun(run);
        logLines = [];
        // 若任务仍活动则监听实时事件，否则只取静态日志
        if (run.status === "pending" || run.status === "running") {
          connectSSE(runId);
        } else {
          el.lastLog.textContent = "正在读取该任务的真实运行日志…";
          refreshRuntimeLog(runId);
        }
        refreshHistory();
      })
      .catch(function () { });
  }

  // ---------- 提交 / 取消 ----------
  el.form.addEventListener("submit", function (ev) {
    ev.preventDefault();
    const episodes = parseInt(el.episodes.value, 10);
    const seed = parseInt(el.seed.value, 10);
    const profile = el.profile.value;
    if (episodes < 1 || episodes > 4 || isNaN(episodes)) { alert("评估回合数需在 1~4 之间"); return; }
    if (seed < 0 || seed > 2147483647 || isNaN(seed)) { alert("seed 需在 0~2147483647 之间"); return; }
    fetch("/api/runs", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ episodes: episodes, seed: seed, profile: profile }),
    })
      .then(function (r) {
        if (r.status === 409) { alert("已有运行在执行，请先完成或取消。"); return null; }
        if (!r.ok) { alert("启动失败：" + r.status); return null; }
        return r.json();
      })
      .then(function (run) {
        if (run) { connectSSE(run.id); refreshHistory(); }
      });
  });

  el.cancelBtn.addEventListener("click", function () {
    if (!currentRunId) return;
    fetch("/api/runs/" + currentRunId + "/cancel", { method: "POST" })
      .then(function (r) {
        if (!r.ok) { alert("取消失败：" + r.status); return null; }
        return r.json();
      })
      .then(function (run) { if (run) renderRun(run); });
  });

  // ---------- 初始化 ----------
  setInterval(checkHealth, 10000);
  checkHealth();
  refreshHistory();
})();
