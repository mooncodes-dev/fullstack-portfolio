"use strict";
(() => {
  // 1. 상수·상태
  const TABS = ["overview", "health", "cohort", "signals", "playbook", "import", "audit"];
  const GRADE_LABELS = { HEALTHY: "건강", WATCH: "관찰", AT_RISK: "위험", CRITICAL: "심각" };
  const STATUS_LABELS = { open: "대기", in_progress: "진행 중", waiting: "보류", done: "완료", dismissed: "해제" };
  const RFM_SEGMENT_LABELS = { champions: "챔피언", loyal: "충성 고객", potential: "잠재 성장", new: "신규", at_risk: "이탈 위험", hibernating: "휴면", needs_attention: "관심 필요" };
  const SIGNAL_LABELS = { USAGE_DROP: "사용 급감", PAYMENT_FAILED: "결제 실패", CHAMPION_LEFT: "챔피언 이탈", ONBOARDING_STALL: "온보딩 정체", SEAT_CONTRACTION: "좌석 축소", TICKET_SPIKE: "지원 이슈 급증", RENEWAL_APPROACHING: "갱신 임박", LOW_ENGAGEMENT: "저활용", CSAT_LOW: "낮은 만족도" };
  const INVOICE_STATUS_LABELS = { paid: "정상", open: "미납", failed: "실패", void: "무효" };
  const state = {
    meta: null, overview: null, health: null,
    healthFilters: { grade: "", segment: "", plan: "", q: "", sort: "health_asc" },
    cohorts: null, cohortKind: "monthly", signals: null, risk: null, signalsSeverity: "",
    playbooks: [], runs: null, runsStatus: "", runDetail: null,
    selectedAccount: null, detail: null, audit: [], activeTab: "overview",
  };

  // 2. 공통 헬퍼
  async function api(path, options = {}) {
    const headers = Object.assign({}, options.headers || {});
    let body = options.body;
    if (body !== undefined && body !== null && !(body instanceof ArrayBuffer) && !(body instanceof Uint8Array) && typeof body === "object") {
      body = JSON.stringify(body);
      if (!headers["Content-Type"]) headers["Content-Type"] = "application/json";
    }
    const res = await fetch(path, { method: options.method || "GET", headers, body, cache: "no-store" });
    if (!res.ok) {
      let message = `HTTP ${res.status}`;
      try {
        const data = await res.json();
        if (data && data.message) message = data.message;
      } catch (e) { /* 무시 */ }
      throw new Error(message);
    }
    try {
      const data = await res.json();
      return data === null || data === undefined ? {} : data;
    } catch (e) {
      return {};
    }
  }

  let toastTimer = null;
  function toast(message, kind = "info") {
    const node = document.getElementById("toast");
    if (!node) return;
    node.textContent = String(message || "");
    node.classList.toggle("is-error", kind === "error");
    node.hidden = false;
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { node.hidden = true; }, 3200);
  }

  function confirmDialog(message) {
    return new Promise((resolve) => {
      const modal = document.getElementById("confirm-modal");
      const msg = document.getElementById("confirm-message");
      const okBtn = document.getElementById("btn-confirm-ok");
      const cancelBtn = document.getElementById("btn-confirm-cancel");
      msg.textContent = String(message || "");
      modal.hidden = false;
      const done = (value) => {
        modal.hidden = true;
        okBtn.removeEventListener("click", onOk);
        cancelBtn.removeEventListener("click", onCancel);
        document.removeEventListener("keydown", onKey);
        resolve(value);
      };
      const onOk = () => done(true);
      const onCancel = () => done(false);
      const onKey = (e) => { if (e.key === "Escape") done(false); };
      okBtn.addEventListener("click", onOk, { once: true });
      cancelBtn.addEventListener("click", onCancel, { once: true });
      document.addEventListener("keydown", onKey);
    });
  }

  function fmtKRW(n) {
    if (n === null || n === undefined || !Number.isFinite(Number(n))) return "-";
    return Math.round(Number(n)).toLocaleString("ko-KR") + "원";
  }
  function fmtNum(n, digits = 0) {
    if (n === null || n === undefined || !Number.isFinite(Number(n))) return "-";
    return Number(n).toLocaleString("ko-KR", { minimumFractionDigits: digits, maximumFractionDigits: digits });
  }
  function fmtPct(v, digits = 1) {
    if (v === null || v === undefined || !Number.isFinite(Number(v))) return "-";
    return `${Number(v).toFixed(digits)}%`;
  }
  function fmtScore(v) { return fmtNum(v, 1); }
  function fmtDate(s) { return s ? String(s).slice(0, 10) : "-"; }
  function fmtDateTime(s) { return s ? String(s).replace("T", " ").slice(0, 19) : "-"; }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }
  function clear(node) {
    if (!node) return;
    while (node.firstChild) node.removeChild(node.firstChild);
  }
  function svgEl(tag, attrs = {}) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.keys(attrs).forEach((k) => node.setAttribute(k, String(attrs[k])));
    return node;
  }
  function chip(text, cls = "") {
    return el("span", ("chip " + (cls || "")).trim(), text);
  }
  function gradeBadge(grade) {
    const g = String(grade || "");
    return el("span", "badge badge-" + g.toLowerCase().replace("_", "-"), GRADE_LABELS[g] || g);
  }
  function severityBadge(sev) {
    const s = String(sev || "");
    return el("span", "badge badge-severity-" + s.toLowerCase(), s);
  }
  function tierBadge(tier) {
    const t = String(tier || "");
    return el("span", "badge badge-tier-" + t.toLowerCase(), t);
  }
  function statusBadge(status) {
    const s = String(status || "");
    return el("span", "badge badge-status-" + s, STATUS_LABELS[s] || s);
  }
  function codeToSignalLabel(code) {
    const key = String(code || "");
    if (state.signals && state.signals.signal_labels && state.signals.signal_labels[key]) {
      return state.signals.signal_labels[key];
    }
    return SIGNAL_LABELS[key] || key;
  }
  function errToast(err) {
    toast((err && err.message) || "요청을 처리하지 못했습니다.", "error");
  }

  // 3. 테마
  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    const btn = document.getElementById("theme-toggle");
    if (btn) btn.textContent = theme === "dark" ? "라이트 모드" : "다크 모드";
  }
  function initialTheme() {
    try {
      return localStorage.getItem("churnguard_theme") === "light" ? "light" : "dark";
    } catch (e) {
      return "dark";
    }
  }

  // 4. 탭 전환
  function showTab(tab) {
    TABS.forEach((t) => {
      const panel = document.getElementById("tab-" + t);
      if (panel) panel.hidden = t !== tab;
    });
    document.querySelectorAll("#nav-tabs button[data-tab]").forEach((btn) => {
      const active = btn.dataset.tab === tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    state.activeTab = tab;
    const loaders = {
      overview: loadOverview,
      health: loadHealth,
      cohort: () => loadCohort(),
      signals: () => loadSignalsTab(),
      playbook: () => loadPlaybookTab(),
      audit: () => loadAudit(),
    };
    const loader = loaders[tab];
    if (loader) {
      Promise.resolve()
        .then(loader)
        .catch((err) => toast((err && err.message) || "데이터를 불러오지 못했습니다.", "error"));
    }
  }

  // 5. 초기화
  function enterApp() {
    document.getElementById("empty-state").hidden = true;
    document.getElementById("view").hidden = false;
    showTab("overview");
  }
  async function refreshMeta() {
    state.meta = await api("/api/meta");
    document.getElementById("today-label").textContent = `기준일 ${state.meta.today}`;
    document.getElementById("app-version").textContent = `v${state.meta.version}`;
    return state.meta;
  }

  function bindCommonEvents() {
    document.getElementById("theme-toggle").addEventListener("click", () => {
      const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
      applyTheme(next);
      try { localStorage.setItem("churnguard_theme", next); } catch (e) { /* 무시 */ }
    });
    document.getElementById("nav-tabs").addEventListener("click", (e) => {
      const btn = e.target.closest("button[data-tab]");
      if (btn) showTab(btn.dataset.tab);
    });
    document.getElementById("btn-open-report").addEventListener("click", () => {
      window.open("/api/export/report.html", "_blank", "noopener");
    });
    document.getElementById("btn-download-workbook").addEventListener("click", () => {
      window.location.assign("/api/export/workbook.xlsx");
    });
    document.getElementById("btn-overview-refresh").addEventListener("click", async () => {
      try {
        await loadOverview();
        toast("개요를 새로고침했습니다.");
      } catch (err) { errToast(err); }
    });

    const loadSampleBtn = document.getElementById("btn-empty-load-sample");
    loadSampleBtn.addEventListener("click", async () => {
      loadSampleBtn.disabled = true;
      try {
        await api("/api/sample/seed", { method: "POST", body: {} });
        toast("샘플 데이터를 불러왔습니다.");
        await refreshMeta();
        enterApp();
      } catch (err) { errToast(err); } finally { loadSampleBtn.disabled = false; }
    });

    const resetSample = async () => {
      try {
        const ok = await confirmDialog("샘플 데이터를 새로 생성할까요? 기존 데이터는 초기화됩니다.");
        if (!ok) return;
        await api("/api/sample/reset", { method: "POST", body: {} });
        toast("샘플 데이터를 새로 생성했습니다.");
        await refreshMeta();
        enterApp();
      } catch (err) { errToast(err); }
    };
    document.getElementById("btn-empty-reset-sample").addEventListener("click", resetSample);
    document.getElementById("btn-reset-sample").addEventListener("click", resetSample);

    document.getElementById("detail-close").addEventListener("click", () => {
      document.getElementById("account-detail").hidden = true;
      state.selectedAccount = null;
      state.detail = null;
      markSelectedRow();
    });

    let searchTimer = null;
    document.getElementById("health-search").addEventListener("input", (e) => {
      state.healthFilters.q = e.target.value.trim();
      if (searchTimer) clearTimeout(searchTimer);
      searchTimer = setTimeout(() => { loadHealth().catch(errToast); }, 250);
    });
    const bindFilter = (id, key) => {
      document.getElementById(id).addEventListener("change", (e) => {
        state.healthFilters[key] = e.target.value;
        loadHealth().catch(errToast);
      });
    };
    bindFilter("filter-grade", "grade");
    bindFilter("filter-segment", "segment");
    bindFilter("filter-plan", "plan");
    bindFilter("health-sort", "sort");

    const tbody = document.getElementById("health-tbody");
    tbody.addEventListener("click", (e) => {
      const tr = e.target.closest("tr[data-account-id]");
      if (tr) selectAccount(Number(tr.dataset.accountId)).catch(errToast);
    });
    tbody.addEventListener("keydown", (e) => {
      if (e.key !== "Enter") return;
      const tr = e.target.closest("tr[data-account-id]");
      if (tr) selectAccount(Number(tr.dataset.accountId)).catch(errToast);
    });
  }

  async function init() {
    try {
      applyTheme(initialTheme());
      bindCommonEvents();
      if (typeof bindPart2Events === "function") bindPart2Events();
      const meta = await refreshMeta();
      if (!meta.counts || meta.counts.accounts === 0) {
        document.getElementById("empty-state").hidden = false;
        document.getElementById("view").hidden = true;
      } else {
        enterApp();
      }
    } catch (err) {
      toast("서버와 통신하지 못했습니다.", "error");
      const empty = document.getElementById("empty-state");
      const view = document.getElementById("view");
      if (empty) empty.hidden = false;
      if (view) view.hidden = true;
    }
  }

  // 6. 개요
  async function loadOverview() {
    const data = await api("/api/overview");
    state.overview = data;
    renderOverview();
  }

  function setKpi(id, value, sub) {
    const card = document.getElementById(id);
    if (!card) return;
    const v = card.querySelector(".kpi-value");
    const s = card.querySelector(".kpi-sub");
    if (v) v.textContent = String(value);
    if (s) s.textContent = String(sub);
  }

  function renderOverview() {
    const o = state.overview;
    if (!o || !o.summary) return;
    const s = o.summary;
    setKpi("kpi-accounts", `${s.account_count}개`, `이탈(churn) ${s.churned_count}개`);
    setKpi("kpi-mrr", fmtKRW(s.total_mrr), "활성 고객 월 반복 매출");
    setKpi("kpi-avg-health", fmtScore(s.avg_health), "0~100 가중 점수");
    setKpi("kpi-risk-mrr", fmtKRW(s.at_risk_mrr), "위험 등급 MRR");
    setKpi("kpi-signals", `${s.open_signals}건`, `심각(CRITICAL) ${s.critical_signals}건`);
    setKpi("kpi-runs", `${s.active_runs}건`, `지연 ${s.overdue_runs}건 · 갱신 임박 ${s.renewal_due_count}개`);

    const distNode = document.getElementById("health-distribution");
    clear(distNode);
    const distribution = o.distribution || {};
    const grades = ["HEALTHY", "WATCH", "AT_RISK", "CRITICAL"];
    const total = grades.reduce((sum, g) => sum + (Number(distribution[g]) || 0), 0);
    grades.forEach((g) => {
      const count = Number(distribution[g]) || 0;
      const pct = total ? Math.round((count / total) * 1000) / 10 : 0;
      const row = el("div", "dist-row");
      row.appendChild(el("div", "dist-label", `${GRADE_LABELS[g]} (${g})`));
      const track = el("div", "dist-track");
      const fill = el("div", "dist-fill");
      fill.style.width = `${pct}%`;
      track.appendChild(fill);
      row.appendChild(track);
      row.appendChild(el("div", "dist-value", `${count}개 · ${pct}%`));
      distNode.appendChild(row);
    });

    renderOverviewCohortChart(o.cohort_averages || []);

    const riskBody = document.getElementById("overview-risk-tbody");
    clear(riskBody);
    const risks = o.top_risks || [];
    if (!risks.length) {
      const tr = el("tr");
      const td = el("td", "muted", "표시할 위험 고객이 없습니다.");
      td.colSpan = 7;
      tr.appendChild(td);
      riskBody.appendChild(tr);
    } else {
      risks.forEach((r) => {
        const tr = el("tr");
        const nameTd = el("td");
        nameTd.appendChild(el("div", "cell-main", r.name || "-"));
        nameTd.appendChild(el("div", "cell-sub", r.account_code || "-"));
        tr.appendChild(nameTd);
        const tierTd = el("td");
        tierTd.appendChild(tierBadge(r.risk_tier || "-"));
        tr.appendChild(tierTd);
        tr.appendChild(el("td", "num", fmtScore(r.risk_score)));
        tr.appendChild(el("td", "num", fmtScore(r.health_score)));
        const sigTd = el("td", "cell-codes");
        sigTd.appendChild(el("div", "cell-main", `${r.signal_count || 0}건`));
        sigTd.appendChild(el("div", "cell-sub", (r.signal_codes || []).map(codeToSignalLabel).join(", ")));
        tr.appendChild(sigTd);
        tr.appendChild(el("td", "num", fmtKRW(r.mrr)));
        tr.appendChild(el("td", "", fmtDate(r.renewal_date)));
        riskBody.appendChild(tr);
      });
    }

    const sigList = document.getElementById("overview-signals-list");
    clear(sigList);
    const topSignals = o.top_signals || [];
    if (!topSignals.length) {
      sigList.appendChild(el("li", "signal-item muted", "표시할 시그널이 없습니다."));
    } else {
      topSignals.forEach((sig) => {
        const li = el("li", "signal-item");
        li.appendChild(severityBadge(sig.severity || "-"));
        const body = el("div", "signal-body");
        body.appendChild(el("div", "signal-title", `${sig.title || codeToSignalLabel(sig.signal_code || "")} · ${sig.account_name || "-"}`));
        body.appendChild(el("div", "signal-detail", sig.detail || ""));
        body.appendChild(el("div", "signal-meta", `${sig.account_code || "-"} · 위험점수 ${fmtScore(sig.risk_score)}`));
        li.appendChild(body);
        sigList.appendChild(li);
      });
    }

    const runsNode = document.getElementById("overview-runs-summary");
    clear(runsNode);
    const rs = o.runs_summary || {};
    const byStatus = rs.by_status || {};
    ["open", "in_progress", "waiting", "done", "dismissed"].forEach((k) => {
      runsNode.appendChild(chip(`${STATUS_LABELS[k]} ${byStatus[k] || 0}건`));
    });
    runsNode.appendChild(chip(`전체 ${rs.total || 0}건`));
    runsNode.appendChild(chip(`완료율 ${fmtPct(rs.completion_rate)}`));
    runsNode.appendChild(chip(`지연 ${rs.overdue || 0}건`));
  }

  function renderOverviewCohortChart(values) {
    const svg = document.getElementById("overview-cohort-chart");
    if (!svg) return;
    clear(svg);
    const vals = Array.isArray(values) ? values : [];
    const hasData = vals.some((v) => v !== null && v !== undefined && Number.isFinite(Number(v)));
    if (!hasData) {
      const text = svgEl("text", { x: 320, y: 110, "text-anchor": "middle" });
      text.textContent = "데이터 없음";
      svg.appendChild(text);
      return;
    }
    const x0 = 36, x1 = 628, y0 = 14, y1 = 190;
    [0, 50, 100].forEach((v) => {
      const y = y1 - (v / 100) * (y1 - y0);
      svg.appendChild(svgEl("line", {
        x1: x0, x2: x1, y1: y, y2: y, class: "grid-line",
        "stroke-dasharray": v === 100 ? "4 4" : "none",
      }));
      const label = svgEl("text", { x: x0 - 6, y: y + 4, "text-anchor": "end", class: "axis-label" });
      label.textContent = String(v);
      svg.appendChild(label);
    });
    const n = vals.length || 12;
    const slot = (x1 - x0) / n;
    const barW = slot * 0.62;
    vals.forEach((v, i) => {
      const cx = x0 + i * slot + slot / 2;
      const xLabel = svgEl("text", { x: cx, y: y1 + 18, "text-anchor": "middle", class: "axis-label" });
      xLabel.textContent = `P${i}`;
      svg.appendChild(xLabel);
      if (v === null || v === undefined || !Number.isFinite(Number(v))) return;
      const num = Math.max(0, Math.min(100, Number(v)));
      const height = (num / 100) * (y1 - y0);
      svg.appendChild(svgEl("rect", {
        x: x0 + i * slot + (slot - barW) / 2,
        y: y1 - height,
        width: barW,
        height,
        class: "bar",
      }));
      if (num > 50) {
        const vt = svgEl("text", { x: cx, y: y1 - height - 5, "text-anchor": "middle", class: "value-label" });
        vt.textContent = fmtNum(num, 1);
        svg.appendChild(vt);
      }
    });
  }

  // 7. 고객 헬스스코어
  let healthReqSeq = 0;
  async function loadHealth() {
    const seq = ++healthReqSeq;
    const params = new URLSearchParams();
    ["grade", "segment", "plan", "q", "sort"].forEach((key) => {
      const value = state.healthFilters[key];
      if (value) params.set(key, value);
    });
    const qs = params.toString();
    const data = await api("/api/accounts" + (qs ? `?${qs}` : ""));
    if (seq !== healthReqSeq) return;
    state.health = data;
    renderHealth();
  }

  function markSelectedRow() {
    document.querySelectorAll("#health-tbody tr[data-account-id]").forEach((tr) => {
      tr.classList.toggle("is-selected", Number(tr.dataset.accountId) === state.selectedAccount);
    });
  }

  let detailReqSeq = 0;
  async function selectAccount(id) {
    const seq = ++detailReqSeq;
    state.selectedAccount = id;
    try {
      const detail = await api("/api/accounts/" + id);
      if (seq !== detailReqSeq || state.selectedAccount !== id) return;
      state.detail = detail;
      renderAccountDetail(detail);
      markSelectedRow();
      const panel = document.getElementById("account-detail");
      panel.hidden = false;
      if (panel.scrollIntoView) panel.scrollIntoView({ behavior: "smooth", block: "start" });
    } catch (err) {
      errToast(err);
    }
  }

  function renderHealth() {
    const h = state.health;
    if (!h || !h.summary) return;
    const s = h.summary;
    const d = h.distribution || {};
    const summaryNode = document.getElementById("health-summary");
    clear(summaryNode);
    [
      `총 ${h.total || 0}개`,
      `평균 헬스 ${fmtScore(s.avg_health)}`,
      `건강 ${d.HEALTHY || 0}`,
      `관찰 ${d.WATCH || 0}`,
      `위험 ${d.AT_RISK || 0}`,
      `심각 ${d.CRITICAL || 0}`,
      `위험 MRR ${fmtKRW(s.at_risk_mrr)}`,
    ].forEach((text) => summaryNode.appendChild(chip(text)));

    const tbody = document.getElementById("health-tbody");
    clear(tbody);
    const items = h.items || [];
    if (!items.length) {
      const tr = el("tr");
      const td = el("td", "muted", "표시할 고객이 없습니다.");
      td.colSpan = 12;
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      items.forEach((item) => {
        const tr = el("tr", "row-clickable");
        tr.dataset.accountId = String(item.account_id);
        tr.tabIndex = 0;
        const nameTd = el("td");
        nameTd.appendChild(el("div", "cell-main", item.name || "-"));
        nameTd.appendChild(el("div", "cell-sub", item.account_code || "-"));
        tr.appendChild(nameTd);
        tr.appendChild(el("td", "", `${item.segment || "-"} · ${item.plan || "-"}`));
        tr.appendChild(el("td", "num", fmtKRW(item.mrr)));
        tr.appendChild(el("td", "num", fmtScore(item.health_score)));
        const gradeTd = el("td");
        gradeTd.appendChild(gradeBadge(item.health_grade || "-"));
        tr.appendChild(gradeTd);
        tr.appendChild(el("td", "num", fmtScore(item.usage_score)));
        tr.appendChild(el("td", "num", fmtScore(item.seats_score)));
        tr.appendChild(el("td", "num", fmtScore(item.payment_score)));
        tr.appendChild(el("td", "num", fmtScore(item.tickets_score)));
        tr.appendChild(el("td", "num", fmtScore(item.onboarding_score)));
        tr.appendChild(el("td", "", `${item.rfm || "-"} · ${RFM_SEGMENT_LABELS[item.rfm_segment] || item.rfm_segment || "-"}`));
        tr.appendChild(el("td", "", fmtDate(item.renewal_date)));
        tbody.appendChild(tr);
      });
    }
    markSelectedRow();
  }

  function renderAccountDetail(detail) {
    if (!detail || !detail.item || !detail.health) return;
    const it = detail.item;
    const h = detail.health;
    const c = h.components || {};
    const rfm = h.rfm || {};

    document.getElementById("detail-title").textContent = `${it.account_code || "-"} · ${it.name || "-"}`;
    document.getElementById("detail-meta").textContent =
      `${it.segment || "-"} · ${it.plan || "-"} · MRR ${fmtKRW(it.mrr)} · 계약좌석 ${it.seats_licensed} · 담당 ${it.csm_owner || "-"} · 가입 ${fmtDate(it.signup_date)} · 갱신 ${fmtDate(it.renewal_date)} · 헬스 ${fmtScore(h.health_score)} (${h.health_grade || "-"}) · 상태 ${it.status || "-"}`;
    document.getElementById("detail-report-link").href = `/api/export/accounts/${it.id}/report.html`;

    const compNode = document.getElementById("detail-components");
    clear(compNode);
    [["사용률", c.usage], ["좌석", c.seats], ["결제", c.payment], ["티켓", c.tickets], ["온보딩", c.onboarding]]
      .forEach(([label, score]) => {
        const row = el("div", "comp-row");
        row.appendChild(el("div", "comp-label", label));
        const track = el("div", "comp-track");
        const fill = el("div", "comp-fill");
        fill.style.width = `${Math.max(2, Math.min(100, Number(score) || 0))}%`;
        track.appendChild(fill);
        row.appendChild(track);
        row.appendChild(el("div", "comp-value", fmtScore(score)));
        compNode.appendChild(row);
      });

    const rfmNode = document.getElementById("detail-rfm");
    clear(rfmNode);
    rfmNode.appendChild(el("div", "rfm-line", `R ${rfm.recency} · F ${rfm.frequency} · M ${rfm.monetary} (RFM ${rfm.rfm})`));
    rfmNode.appendChild(el("div", "rfm-line", `RFM 점수 ${fmtScore(rfm.rfm_score)}`));
    rfmNode.appendChild(el("div", "rfm-line", `세그먼트 ${RFM_SEGMENT_LABELS[rfm.segment] || rfm.segment || "-"}`));

    renderUsageChart(detail.usage_series || []);

    const sigList = document.getElementById("detail-signals");
    clear(sigList);
    const signals = detail.signals || [];
    if (!signals.length) {
      sigList.appendChild(el("li", "signal-item muted", "감지된 시그널이 없습니다."));
    } else {
      signals.forEach((sig) => {
        const li = el("li", "signal-item");
        li.appendChild(severityBadge(sig.severity || "-"));
        const body = el("div", "signal-body");
        body.appendChild(el("div", "signal-title", sig.title || codeToSignalLabel(sig.signal_code || "")));
        body.appendChild(el("div", "signal-detail", sig.detail || ""));
        body.appendChild(el("div", "signal-meta", `${sig.signal_code || "-"} · 값 ${fmtNum(sig.value, 1)} / 임계 ${fmtNum(sig.threshold, 1)}`));
        li.appendChild(body);
        sigList.appendChild(li);
      });
    }

    const msList = document.getElementById("detail-milestones");
    clear(msList);
    const milestones = detail.milestones || [];
    if (!milestones.length) {
      msList.appendChild(el("li", "milestone-item muted", "온보딩 마일스톤이 없습니다."));
    } else {
      milestones.forEach((m) => {
        msList.appendChild(el(
          "li",
          "milestone-item " + (m.completed_at ? "is-done" : "is-pending"),
          `${m.sequence}. ${m.milestone_name} (${m.milestone_code}) · 목표 ${m.target_day}일 · ${m.completed_at ? "완료 " + fmtDate(m.completed_at) : "미완료"}`
        ));
      });
    }

    const invBody = document.getElementById("detail-invoices");
    clear(invBody);
    const invoices = [...(detail.invoices || [])]
      .sort((a, b) => String(b.invoice_date).localeCompare(String(a.invoice_date)))
      .slice(0, 12);
    if (!invoices.length) {
      const tr = el("tr");
      const td = el("td", "muted", "송장이 없습니다.");
      td.colSpan = 5;
      tr.appendChild(td);
      invBody.appendChild(tr);
    } else {
      invoices.forEach((inv) => {
        const tr = el("tr");
        tr.appendChild(el("td", "", inv.invoice_number || "-"));
        tr.appendChild(el("td", "", fmtDate(inv.invoice_date)));
        tr.appendChild(el("td", "", fmtDate(inv.due_date)));
        tr.appendChild(el("td", "num", fmtKRW(inv.amount)));
        tr.appendChild(el("td", "", INVOICE_STATUS_LABELS[inv.status] || inv.status || "-"));
        invBody.appendChild(tr);
      });
    }

    const ticketBody = document.getElementById("detail-tickets");
    clear(ticketBody);
    const tickets = [...(detail.tickets || [])]
      .sort((a, b) => String(b.opened_at).localeCompare(String(a.opened_at)))
      .slice(0, 12);
    if (!tickets.length) {
      const tr = el("tr");
      const td = el("td", "muted", "지원 티켓이 없습니다.");
      td.colSpan = 5;
      tr.appendChild(td);
      ticketBody.appendChild(tr);
    } else {
      tickets.forEach((t) => {
        const tr = el("tr");
        tr.appendChild(el("td", "", t.ticket_number || "-"));
        tr.appendChild(el("td", "", t.subject || "-"));
        tr.appendChild(el("td", "", t.priority || "-"));
        tr.appendChild(el("td", "", t.status || "-"));
        tr.appendChild(el("td", "num", t.csat || "-"));
        ticketBody.appendChild(tr);
      });
    }

    const runsList = document.getElementById("detail-runs");
    clear(runsList);
    const runs = detail.runs || [];
    if (!runs.length) {
      runsList.appendChild(el("li", "run-item muted", "플레이북 실행이 없습니다."));
    } else {
      runs.forEach((run) => {
        runsList.appendChild(el(
          "li", "run-item",
          `${run.run_code || "-"} · ${run.playbook_name || "-"} · ${STATUS_LABELS[run.status] || run.status || "-"} · 기한 ${fmtDate(run.due_date)} · 담당 ${run.assigned_to || "-"}`
        ));
      });
    }
  }

  function renderUsageChart(series) {
    const svg = document.getElementById("detail-usage-chart");
    if (!svg) return;
    clear(svg);
    const rows = Array.isArray(series) ? series : [];
    if (!rows.length) {
      const text = svgEl("text", { x: 320, y: 100, "text-anchor": "middle" });
      text.textContent = "데이터 없음";
      svg.appendChild(text);
      return;
    }
    const x0 = 30, x1 = 632, y0 = 12, y1 = 176;
    const maxVal = Math.max(1, ...rows.map((r) => Number(r.active_seats) || 0));
    svg.appendChild(svgEl("line", { x1: x0, x2: x1, y1, y2: y1, class: "grid-line" }));
    const zeroLabel = svgEl("text", { x: x0 - 5, y: y1 + 4, "text-anchor": "end", class: "axis-label" });
    zeroLabel.textContent = "0";
    svg.appendChild(zeroLabel);
    const maxLabel = svgEl("text", { x: x0 - 5, y: y0 + 4, "text-anchor": "end", class: "axis-label" });
    maxLabel.textContent = String(maxVal);
    svg.appendChild(maxLabel);

    const slot = (x1 - x0) / rows.length;
    rows.forEach((row, i) => {
      const v = Number(row.active_seats) || 0;
      if (v <= 0) return;
      const height = (v / maxVal) * (y1 - y0);
      svg.appendChild(svgEl("rect", {
        x: x0 + i * slot,
        y: y1 - height,
        width: Math.max(1, slot * 0.8),
        height,
        class: "bar",
      }));
    });

    const indexes = [0, Math.floor((rows.length - 1) / 2), rows.length - 1];
    indexes.forEach((idx, pos) => {
      const row = rows[idx];
      if (!row) return;
      const anchor = pos === 0 ? "start" : pos === 2 ? "end" : "middle";
      const x = pos === 0 ? x0 : pos === 2 ? x1 : x0 + idx * slot;
      const label = svgEl("text", { x, y: y1 + 18, "text-anchor": anchor, class: "axis-label" });
      label.textContent = fmtDate(row.usage_date);
      svg.appendChild(label);
    });
  }

  // 8. 코호트 리텐션
  async function loadCohort() {
    const data = await api("/api/cohorts?periods=12");
    state.cohorts = data;
    renderCohort();
  }

  function renderCohort() {
    if (!state.cohorts) return;
    const c = state.cohorts[state.cohortKind];
    if (!c) return;
    const monthlyBtn = document.getElementById("cohort-kind-monthly");
    const weeklyBtn = document.getElementById("cohort-kind-weekly");
    if (monthlyBtn) monthlyBtn.classList.toggle("active", state.cohortKind === "monthly");
    if (weeklyBtn) weeklyBtn.classList.toggle("active", state.cohortKind === "weekly");
    const exportLink = document.getElementById("btn-cohort-export");
    if (exportLink) exportLink.href = `/api/export/cohorts_${state.cohortKind}.csv`;

    const summaryNode = document.getElementById("cohort-summary");
    clear(summaryNode);
    [
      `${state.cohortKind === "monthly" ? "월별" : "주별"} 코호트 ${c.summary.cohort_count}개`,
      `대상 고객 ${c.summary.account_count}`,
      `P1 평균 ${fmtPct(c.summary.avg_p1)}`,
      `P3 평균 ${fmtPct(c.summary.avg_p3)}`,
      `P6 평균 ${fmtPct(c.summary.avg_p6)}`,
      `최신 코호트 ${c.summary.latest_cohort || "-"} (${fmtNum(c.summary.latest_cohort_size)}개)`,
    ].forEach((text) => summaryNode.appendChild(chip(text)));

    const prefix = state.cohortKind === "monthly" ? "P" : "W";
    document.querySelectorAll("#cohort-table thead th.period-col").forEach((th, i) => {
      th.textContent = `${prefix}${i}`;
    });

    const tbody = document.getElementById("cohort-tbody");
    clear(tbody);
    const cohorts = c.cohorts || [];
    if (!cohorts.length) {
      const tr = el("tr");
      const td = el("td", "muted", "표시할 코호트가 없습니다.");
      td.colSpan = 14;
      tr.appendChild(td);
      tbody.appendChild(tr);
    } else {
      cohorts.forEach((cohort) => {
        const tr = el("tr");
        tr.appendChild(el("td", "", cohort.cohort || "-"));
        tr.appendChild(el("td", "num", fmtNum(cohort.size)));
        const pcts = cohort.pcts || [];
        for (let i = 0; i < 12; i += 1) {
          const pct = pcts[i];
          if (pct === null || pct === undefined || !Number.isFinite(Number(pct))) {
            tr.appendChild(el("td", "heat-none num", "-"));
          } else {
            const num = Number(pct);
            const bucket = num >= 90 ? 5 : num >= 75 ? 4 : num >= 60 ? 3 : num >= 40 ? 2 : num >= 20 ? 1 : 0;
            const td = el("td", `heat-${bucket} num`, `${num.toFixed(1)}%`);
            if (cohort.active_counts && cohort.active_counts[i] !== null && cohort.active_counts[i] !== undefined) {
              td.title = `${cohort.active_counts[i]}개 활성`;
            }
            tr.appendChild(td);
          }
        }
        tbody.appendChild(tr);
      });
    }

    const avgRow = document.getElementById("cohort-averages");
    clear(avgRow);
    avgRow.appendChild(el("td", "", "평균"));
    avgRow.appendChild(el("td", "num", "-"));
    const averages = c.averages || [];
    for (let i = 0; i < 12; i += 1) {
      const v = averages[i];
      if (v === null || v === undefined || !Number.isFinite(Number(v))) {
        avgRow.appendChild(el("td", "num muted", "-"));
      } else {
        avgRow.appendChild(el("td", "num", `${Number(v).toFixed(1)}%`));
      }
    }

    renderCohortChart(averages, prefix);
  }

  function renderCohortChart(averages, prefix) {
    const svg = document.getElementById("cohort-chart");
    if (!svg) return;
    clear(svg);
    const vals = Array.isArray(averages) ? averages : [];
    const hasData = vals.some((v) => v !== null && v !== undefined && Number.isFinite(Number(v)));
    if (!hasData) {
      const text = svgEl("text", { x: 320, y: 120, "text-anchor": "middle" });
      text.textContent = "데이터 없음";
      svg.appendChild(text);
      return;
    }
    const x0 = 40, x1 = 624, y0 = 18, y1 = 198;
    const yFor = (v) => y1 - (Math.max(0, Math.min(100, v)) / 100) * (y1 - y0);
    const xFor = (i) => x0 + (vals.length > 1 ? (i / (vals.length - 1)) * (x1 - x0) : (x1 - x0) / 2);
    [0, 50, 100].forEach((v) => {
      const y = yFor(v);
      svg.appendChild(svgEl("line", { x1: x0, x2: x1, y1: y, y2: y, class: "grid" }));
      const label = svgEl("text", { x: x0 - 6, y: y + 4, "text-anchor": "end", class: "axis-label" });
      label.textContent = String(v);
      svg.appendChild(label);
    });
    vals.forEach((v, i) => {
      const label = svgEl("text", { x: xFor(i), y: y1 + 18, "text-anchor": "middle", class: "axis-label" });
      label.textContent = `${prefix}${i}`;
      svg.appendChild(label);
    });
    let segment = [];
    const flush = () => {
      if (segment.length > 1) {
        svg.appendChild(svgEl("polyline", {
          points: segment.map((p) => `${p.x},${p.y}`).join(" "),
          class: "line",
          fill: "none",
        }));
      }
      segment.forEach((p) => {
        svg.appendChild(svgEl("circle", { cx: p.x, cy: p.y, r: 3, class: "dot" }));
      });
      segment = [];
    };
    vals.forEach((v, i) => {
      if (v === null || v === undefined || !Number.isFinite(Number(v))) {
        flush();
      } else {
        segment.push({ x: xFor(i), y: yFor(Number(v)) });
      }
    });
    flush();
  }

  // 9. 이탈 시그널·위험군
  const SEV_KO = { CRITICAL: "심각", HIGH: "높음", MEDIUM: "보통", LOW: "낮음" };

  async function loadSignalsTab() {
    const qs = state.signalsSeverity ? "?severity=" + encodeURIComponent(state.signalsSeverity) : "";
    const [risk, sigs] = await Promise.all([api("/api/risk"), api("/api/signals" + qs)]);
    state.risk = risk;
    state.signals = sigs;
    renderSignals();
  }

  function renderSignals() {
    const sig = state.signals;
    const risk = state.risk;
    if (!sig || !risk) return;
    const sum = sig.summary || risk.summary || {};
    const counts = sum.severity_counts || {};

    const summaryNode = document.getElementById("signals-summary");
    clear(summaryNode);
    ["CRITICAL", "HIGH", "MEDIUM", "LOW"].forEach((sev) => {
      const tile = el("div", "sev-tile");
      tile.appendChild(el("div", "sev-label", `${SEV_KO[sev]} (${sev})`));
      tile.appendChild(el("div", "sev-value", `${counts[sev] || 0}건`));
      tile.appendChild(el("div", "sev-sub", `시그널 가중치 ${(sig.severity_points && sig.severity_points[sev]) || 0}점`));
      summaryNode.appendChild(tile);
    });

    const filter = document.getElementById("signals-filter-severity");
    if (filter) filter.value = state.signalsSeverity;

    const riskBody = document.getElementById("risk-tbody");
    clear(riskBody);
    const riskItems = (risk.items || []).filter((item) => item.risk_tier !== "HEALTHY");
    if (!riskItems.length) {
      const tr = el("tr");
      const td = el("td", "muted", "위험군 계정이 없습니다.");
      td.colSpan = 7;
      tr.appendChild(td);
      riskBody.appendChild(tr);
    } else {
      riskItems.forEach((item) => {
        const tr = el("tr");
        const nameTd = el("td");
        nameTd.appendChild(el("div", "cell-main", item.name || "-"));
        nameTd.appendChild(el("div", "cell-sub", item.account_code || "-"));
        tr.appendChild(nameTd);
        const tierTd = el("td");
        tierTd.appendChild(tierBadge(item.risk_tier || "-"));
        tr.appendChild(tierTd);
        tr.appendChild(el("td", "num", fmtScore(item.risk_score)));
        tr.appendChild(el("td", "num", fmtScore(item.health_score)));
        const sigTd = el("td", "cell-codes");
        sigTd.appendChild(el("div", "cell-main", `${item.signal_count || 0}건`));
        sigTd.appendChild(el("div", "cell-sub", (item.signal_codes || []).map(codeToSignalLabel).join(", ")));
        tr.appendChild(sigTd);
        tr.appendChild(el("td", "num", fmtKRW(item.mrr)));
        tr.appendChild(el("td", "", fmtDate(item.renewal_date)));
        riskBody.appendChild(tr);
      });
    }

    const sigBody = document.getElementById("signals-tbody");
    clear(sigBody);
    const sigItems = sig.items || [];
    if (!sigItems.length) {
      const tr = el("tr");
      const td = el("td", "muted", "표시할 시그널이 없습니다.");
      td.colSpan = 7;
      tr.appendChild(td);
      sigBody.appendChild(tr);
    } else {
      sigItems.forEach((item) => {
        const tr = el("tr");
        const sigTd = el("td");
        sigTd.appendChild(el("div", "cell-main", item.title || codeToSignalLabel(item.signal_code || "")));
        sigTd.appendChild(el("div", "cell-sub", item.signal_code || "-"));
        tr.appendChild(sigTd);
        const sevTd = el("td");
        sevTd.appendChild(severityBadge(item.severity || "-"));
        tr.appendChild(sevTd);
        const custTd = el("td");
        custTd.appendChild(el("div", "cell-main", item.account_name || "-"));
        custTd.appendChild(el("div", "cell-sub", item.account_code || "-"));
        tr.appendChild(custTd);
        tr.appendChild(el("td", "", item.detail || ""));
        tr.appendChild(el("td", "num", `${fmtNum(item.value, 1)} / ${fmtNum(item.threshold, 1)}`));
        tr.appendChild(el("td", "", fmtDateTime(item.detected_at || sig.generated_at)));
        const ackTd = el("td");
        if (item.acknowledged) {
          ackTd.textContent = "확인됨";
        } else if (item.id === null || item.id === undefined) {
          ackTd.textContent = "미저장";
        } else {
          const btn = el("button", "btn btn-ghost btn-sm btn-ack", "확인");
          btn.type = "button";
          btn.dataset.signalId = String(item.id);
          ackTd.appendChild(btn);
        }
        tr.appendChild(ackTd);
        sigBody.appendChild(tr);
      });
    }
  }

  // 10. 리텐션 플레이북
  async function loadPlaybookTab() {
    const qs = state.runsStatus ? "?status=" + encodeURIComponent(state.runsStatus) : "";
    const [pbs, runs] = await Promise.all([api("/api/playbooks"), api("/api/playbooks/runs" + qs)]);
    state.playbooks = pbs.items || [];
    state.runs = runs;
    renderPlaybooks();
  }

  function renderPlaybooks() {
    const templatesNode = document.getElementById("playbook-templates");
    clear(templatesNode);
    if (!state.playbooks.length) {
      templatesNode.appendChild(el("div", "muted", "표시할 플레이북 템플릿이 없습니다."));
    } else {
      state.playbooks.forEach((pb) => {
        const card = el("div", "pb-card");
        const head = el("div", "pb-head");
        head.appendChild(el("code", "", pb.code || "-"));
        head.appendChild(chip(pb.active ? "활성" : "비활성"));
        card.appendChild(head);
        card.appendChild(el("h3", "", pb.name || "-"));
        card.appendChild(el("p", "pb-desc", pb.description || ""));
        card.appendChild(el("div", "pb-meta",
          `트리거 ${pb.signal_label || pb.trigger_signal || "-"} · 담당 ${pb.owner_role || "-"} · SLA ${pb.sla_days}일 · 우선순위 ${pb.priority}`));
        const steps = el("ol", "pb-steps");
        (pb.steps || []).forEach((step) => {
          steps.appendChild(el("li", "", step));
        });
        card.appendChild(steps);
        templatesNode.appendChild(card);
      });
    }

    const filter = document.getElementById("runs-filter-status");
    if (filter) filter.value = state.runsStatus;

    const runs = state.runs || {};
    const rs = runs.summary || {};
    const byStatus = rs.by_status || {};
    const summaryNode = document.getElementById("runs-summary");
    clear(summaryNode);
    summaryNode.appendChild(chip(`전체 ${rs.total || 0}`));
    ["open", "in_progress", "waiting", "done", "dismissed"].forEach((k) => {
      summaryNode.appendChild(chip(`${STATUS_LABELS[k]} ${byStatus[k] || 0}`));
    });
    summaryNode.appendChild(chip(`지연 ${rs.overdue || 0}`));
    summaryNode.appendChild(chip(`완료율 ${fmtPct(rs.completion_rate)}`));

    const listNode = document.getElementById("runs-list");
    clear(listNode);
    const items = runs.items || [];
    if (!items.length) {
      listNode.appendChild(el("div", "muted", "표시할 플레이북 실행이 없습니다."));
    } else {
      items.forEach((run) => {
        const card = el("div", "run-card");
        const head = el("div", "run-head");
        head.appendChild(el("span", "", run.run_code || "-"));
        head.appendChild(statusBadge(run.status || "-"));
        if (run.is_overdue) head.appendChild(chip("지연", "chip-danger"));
        card.appendChild(head);
        card.appendChild(el("div", "run-title", run.playbook_name || "-"));
        const body = el("div", "run-body");
        body.appendChild(el("div", "run-line", `${run.account_name || "-"} (${run.account_code || "-"})`));
        body.appendChild(el("div", "run-line", `담당 ${run.assigned_to || "-"}`));
        body.appendChild(el("div", "run-line",
          `기한 ${fmtDate(run.due_date)}${run.days_to_due != null ? ` (D${run.days_to_due >= 0 ? "-" : "+"}${Math.abs(run.days_to_due)})` : ""}`));
        body.appendChild(el("div", "run-line", `MRR ${fmtKRW(run.mrr)} · ${run.plan || "-"}`));
        card.appendChild(body);
        card.appendChild(el("p", "run-note", run.note || ""));
        const actions = el("div", "run-actions");
        const viewBtn = el("button", "btn btn-ghost btn-sm btn-run-view", "상세");
        viewBtn.type = "button";
        viewBtn.dataset.runId = String(run.id);
        actions.appendChild(viewBtn);
        const trs = (runs.transitions && runs.transitions[run.status]) || [];
        trs.forEach((to) => {
          const btn = el("button", "btn btn-sm btn-run-action", STATUS_LABELS[to] || to);
          btn.type = "button";
          btn.dataset.runId = String(run.id);
          btn.dataset.status = to;
          actions.appendChild(btn);
        });
        card.appendChild(actions);
        listNode.appendChild(card);
      });
    }
  }

  async function openRunDetail(id) {
    const det = await api("/api/playbooks/runs/" + id);
    state.runDetail = det;
    const it = det.item;
    document.getElementById("run-detail-title").textContent = `${it.run_code} · ${it.playbook_name}`;
    document.getElementById("run-detail-meta").textContent =
      `${it.account_name} (${it.account_code}) · ${STATUS_LABELS[it.status] || it.status} · 담당 ${it.assigned_to || "-"} · 기한 ${fmtDate(it.due_date)} · 시그널 ${it.signal_label || it.signal_code}`;
    document.getElementById("run-detail-note").textContent = it.note || "메모 없음";
    const list = document.getElementById("run-activity-list");
    clear(list);
    (det.activity || []).forEach((a) => {
      list.appendChild(el("li", "",
        `${fmtDateTime(a.created_at)} · ${(STATUS_LABELS[a.from_status] || a.from_status || "생성")} → ${STATUS_LABELS[a.to_status] || a.to_status} · ${a.actor}${a.note ? " · " + a.note : ""}`));
    });
    document.getElementById("run-detail").hidden = false;
  }

  // 11. 데이터 업로드
  const IMPORT_KINDS = [
    { kind: "accounts", label: "고객 계정", file: "file-accounts", btn: "btn-upload-accounts" },
    { kind: "usage", label: "사용량", file: "file-usage", btn: "btn-upload-usage" },
    { kind: "invoices", label: "송장", file: "file-invoices", btn: "btn-upload-invoices" },
    { kind: "tickets", label: "지원 티켓", file: "file-tickets", btn: "btn-upload-tickets" },
    { kind: "milestones", label: "온보딩 마일스톤", file: "file-milestones", btn: "btn-upload-milestones" },
    { kind: "users", label: "사용자", file: "file-users", btn: "btn-upload-users" },
  ];

  function renderImportResult(label, res) {
    const node = document.getElementById("import-result");
    clear(node);
    node.appendChild(el("h3", "", `${label} 업로드 결과`));
    const errors = res.errors || [];
    node.appendChild(el("p", "import-line",
      `인코딩 ${res.encoding} · 전체 ${fmtNum(res.total_rows)}행 · 신규 ${fmtNum(res.inserted)} · 갱신 ${fmtNum(res.updated)} · 오류 ${fmtNum(errors.length)}건`));
    if (res.created_accounts && res.created_accounts.length) {
      node.appendChild(el("p", "import-line", `생성된 계정: ${res.created_accounts.join(", ")}`));
    }
    if (res.header_map && Object.keys(res.header_map).length) {
      node.appendChild(el("p", "import-mapping",
        `매핑된 헤더: ${Object.entries(res.header_map).map(([k, v]) => `${k}←${v}`).join(", ")}`));
    }
    if (errors.length) {
      const list = el("ul", "import-errors");
      errors.slice(0, 50).forEach((e) => {
        list.appendChild(el("li", "", `행 ${fmtNum(e.row)} · ${e.field} · ${e.message}`));
      });
      if (errors.length > 50) {
        list.appendChild(el("li", "", `외 ${errors.length - 50}건`));
      }
      node.appendChild(list);
    } else {
      node.appendChild(el("p", "muted", "문제 없이 처리되었습니다."));
    }
  }

  // 12. 감사 로그
  async function loadAudit() {
    const limit = document.getElementById("audit-limit").value || "100";
    const data = await api("/api/audit?limit=" + encodeURIComponent(limit));
    state.audit = data.items || [];
    renderAudit();
  }

  function renderAudit() {
    const tbody = document.getElementById("audit-tbody");
    clear(tbody);
    if (!state.audit.length) {
      const tr = el("tr");
      const td = el("td", "muted", "표시할 감사 로그가 없습니다.");
      td.colSpan = 6;
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }
    state.audit.forEach((item) => {
      const tr = el("tr");
      tr.appendChild(el("td", "", fmtDateTime(item.created_at)));
      tr.appendChild(el("td", "", item.actor || "-"));
      const actionTd = el("td");
      actionTd.appendChild(el("span", "badge badge-action", item.action || "-"));
      tr.appendChild(actionTd);
      tr.appendChild(el("td", "", item.entity || "-"));
      tr.appendChild(el("td", "", item.entity_id === null || item.entity_id === undefined ? "-" : String(item.entity_id)));
      tr.appendChild(el("td", "", item.detail || ""));
      tbody.appendChild(tr);
    });
  }

  // 13. 2부 이벤트 바인딩
  function bindPart2Events() {
    document.getElementById("cohort-kind-monthly").addEventListener("click", () => {
      state.cohortKind = "monthly";
      if (state.cohorts) renderCohort();
      else loadCohort().catch(errToast);
    });
    document.getElementById("cohort-kind-weekly").addEventListener("click", () => {
      state.cohortKind = "weekly";
      if (state.cohorts) renderCohort();
      else loadCohort().catch(errToast);
    });

    document.getElementById("signals-filter-severity").addEventListener("change", (e) => {
      state.signalsSeverity = e.target.value;
      loadSignalsTab().catch(errToast);
    });

    document.getElementById("btn-run-signals").addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      btn.textContent = "분석 중...";
      try {
        const res = await api("/api/signals/run", { method: "POST", body: {} });
        toast(`시그널 분석을 완료했습니다. (${res.saved}건)`);
        await loadSignalsTab();
      } catch (err) {
        errToast(err);
      } finally {
        btn.disabled = false;
        btn.textContent = "시그널 분석 실행";
      }
    });

    document.getElementById("signals-tbody").addEventListener("click", async (e) => {
      const btn = e.target.closest(".btn-ack");
      if (!btn) return;
      const id = btn.dataset.signalId;
      btn.disabled = true;
      try {
        await api("/api/signals/" + id + "/ack", { method: "POST", body: { acknowledged: 1 } });
        toast("시그널을 확인 처리했습니다.");
        await loadSignalsTab();
      } catch (err) {
        errToast(err);
        btn.disabled = false;
      }
    });

    document.getElementById("runs-filter-status").addEventListener("change", (e) => {
      state.runsStatus = e.target.value;
      loadPlaybookTab().catch(errToast);
    });

    document.getElementById("btn-auto-assign").addEventListener("click", async (e) => {
      const btn = e.currentTarget;
      btn.disabled = true;
      try {
        const res = await api("/api/playbooks/auto-assign", { method: "POST", body: {} });
        toast(`플레이북 ${res.created}건을 배정했습니다. (이미 진행 중 ${res.skipped}건 제외)`);
        await loadPlaybookTab();
      } catch (err) {
        errToast(err);
      } finally {
        btn.disabled = false;
      }
    });

    document.getElementById("runs-list").addEventListener("click", async (e) => {
      const viewBtn = e.target.closest(".btn-run-view");
      if (viewBtn) {
        openRunDetail(Number(viewBtn.dataset.runId)).catch(errToast);
        return;
      }
      const btn = e.target.closest(".btn-run-action");
      if (!btn) return;
      const id = btn.dataset.runId;
      const to = btn.dataset.status;
      btn.disabled = true;
      try {
        await api("/api/playbooks/runs/" + id, { method: "PATCH", body: { status: to } });
        toast(`상태를 ${STATUS_LABELS[to] || to}(으)로 변경했습니다.`);
        await loadPlaybookTab();
        if (state.runDetail && state.runDetail.item && String(state.runDetail.item.id) === String(id)) {
          await openRunDetail(Number(id));
        }
      } catch (err) {
        errToast(err);
        btn.disabled = false;
      }
    });

    document.getElementById("btn-run-close").addEventListener("click", () => {
      document.getElementById("run-detail").hidden = true;
      state.runDetail = null;
    });

    IMPORT_KINDS.forEach(({ kind, label, file, btn }) => {
      document.getElementById(btn).addEventListener("click", async (e) => {
        const button = e.currentTarget;
        const input = document.getElementById(file);
        const selected = input && input.files && input.files[0];
        if (!selected) {
          toast("CSV 파일을 선택하세요.", "error");
          return;
        }
        if (selected.size > 5000000) {
          toast("파일이 5MB를 초과합니다. 나눠서 업로드하세요.", "error");
          return;
        }
        button.disabled = true;
        try {
          const buf = await selected.arrayBuffer();
          const res = await api("/api/import/" + kind, {
            method: "POST",
            body: buf,
            headers: { "Content-Type": "text/csv" },
          });
          renderImportResult(label, res);
          toast(`${label} 데이터를 가져왔습니다. (신규 ${res.inserted} · 갱신 ${res.updated})`);
          try { await refreshMeta(); } catch (err) { /* 무시 */ }
          state.overview = null;
          state.health = null;
          state.cohorts = null;
          state.signals = null;
          state.risk = null;
          state.runs = null;
          document.getElementById("empty-state").hidden = true;
          document.getElementById("view").hidden = false;
        } catch (err) {
          errToast(err);
        } finally {
          button.disabled = false;
        }
      });
    });

    document.getElementById("btn-audit-refresh").addEventListener("click", () => {
      loadAudit()
        .then(() => toast("감사 로그를 새로고침했습니다."))
        .catch(errToast);
    });
    document.getElementById("audit-limit").addEventListener("change", () => {
      loadAudit().catch(errToast);
    });
  }

  // 로드 시 시작
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => { init().catch(() => {}); });
  } else {
    init().catch(() => {});
  }
})();
