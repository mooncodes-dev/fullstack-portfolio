"use strict";
(() => {
  // 1. 상수·라벨
  const SEVERITY_ORDER = ["CRITICAL", "HIGH", "MEDIUM", "LOW"];
  const SEVERITY_LABELS = { CRITICAL: "치명", HIGH: "높음", MEDIUM: "중간", LOW: "낮음" };
  const CATEGORY_LABELS = {
    preamble: "전문", collection: "수집", purpose: "이용 목적", use: "이용",
    third_party: "제3자 제공", outsourcing: "위탁", overseas: "국외이전",
    retention: "보유·파기", destruction: "파기", rights: "정보주체 권리",
    security: "안전성 확보조치", officer: "보호책임자", contact: "연락처",
    consent: "동의", cookies: "쿠키", children: "아동", cctv: "영상정보",
    general: "일반", other: "기타"
  };
  const DOC_TYPE_LABELS = {
    privacy_policy: "개인정보처리방침", internal_regulation: "내부 규정",
    security_policy: "보안 정책", retention_policy: "보존 정책",
    outsourcing_contract: "위탁 계약", terms: "이용약관", other: "기타"
  };
  const FACT_TYPE_LABELS = {
    retention: "보유기간", third_party: "제3자 제공", overseas: "국외이전",
    outsourcing: "위탁", destruction: "파기", officer: "보호책임자",
    contact: "연락처", vague: "모호 표현", collection_source: "수집 출처",
    security: "안전성 확보조치"
  };
  const STATUS_LABELS = {
    active: "활성", draft: "초안", archived: "보관", open: "열림",
    resolved: "해결", ignored: "무시", proposed: "제안", approved: "승인",
    rejected: "반려", applied: "적용", pass: "통과", partial: "부분",
    fail: "미통과", na: "해당 없음", not_assessed: "미평가",
    valid: "유효", expiring: "만료 임박", expired: "만료", missing: "누락"
  };
  const CSV_EXPORTS = [
    ["clauses.csv", "조항 CSV", "policyguard-clauses.csv"],
    ["findings.csv", "충돌 CSV", "policyguard-findings.csv"],
    ["checklist.csv", "체크리스트 CSV", "policyguard-checklist.csv"],
    ["amendments.csv", "개정안 CSV", "policyguard-amendments.csv"],
    ["evidence.csv", "증빙 CSV", "policyguard-evidence.csv"],
    ["facts.csv", "사실 CSV", "policyguard-facts.csv"]
  ];

  // 2. 상태
  const state = {
    tab: "overview", summary: null, theme: "dark", documents: [],
    activeDocId: null, docSearch: "", docCategory: "", renderSeq: 0,
    findingSeverity: "", findingStatus: "", findingRule: "", activeFindingId: null,
    amendmentStatus: "", activeAmendmentId: null, evidenceStatus: "", docCategoryFilter: ""
  };

  // 3. 유틸
  const $ = (sel, root) => (root || document).querySelector(sel);
  function el(tag, attrs, children) {
    const node = document.createElement(tag);
    if (attrs) Object.keys(attrs).forEach((k) => {
      const v = attrs[k];
      if (v === null || v === undefined || v === false) return;
      if (k === "class") node.className = v;
      else if (k === "text") node.textContent = v;
      else if (k.startsWith("on") && typeof v === "function") node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? "" : String(v));
    });
    (Array.isArray(children) ? children : children == null ? [] : [children]).forEach((c) => {
      if (c === null || c === undefined || c === false) return;
      node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
    });
    return node;
  }
  function svg(tag, attrs, children) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    if (attrs) Object.keys(attrs).forEach((k) => {
      if (attrs[k] !== null && attrs[k] !== undefined) node.setAttribute(k, String(attrs[k]));
    });
    (Array.isArray(children) ? children : children == null ? [] : [children]).forEach((c) => {
      if (c === null || c === undefined) return;
      node.appendChild(typeof c === "string" || typeof c === "number" ? document.createTextNode(String(c)) : c);
    });
    return node;
  }
  function clear(node) { while (node && node.firstChild) node.removeChild(node.firstChild); return node; }
  function textEl(tag, cls, text) { return el(tag, { class: cls || null, text: text == null ? "" : String(text) }); }
  function badge(text, cls) { return textEl("span", "badge" + (cls ? " " + cls : ""), text); }
  let toastTimer = null;
  function toast(msg, isErr) {
    const t = $("#toast"); if (!t) return;
    t.textContent = String(msg || "");
    t.className = "toast" + (isErr ? " is-error" : "");
    t.hidden = false;
    if (toastTimer) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => { t.hidden = true; }, 3200);
  }
  function fmtNum(v) {
    const n = Number(v); return Number.isFinite(n) ? n.toLocaleString("ko-KR") : "0";
  }
  function fmtDateTime(s) {
    if (!s) return "-";
    const m = String(s).match(/^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2})/);
    return m ? m[1] + " " + m[2] : String(s).slice(0, 16);
  }
  async function api(path, opts) {
    const o = opts || {};
    const init = { method: o.method || "GET", headers: { "Content-Type": "application/json" } };
    if (o.body !== undefined) init.body = JSON.stringify(o.body);
    let res;
    try { res = await fetch(path, init); }
    catch (e) { throw new Error("서버에 연결할 수 없습니다."); }
    let data = null;
    const txt = await res.text();
    if (txt) { try { data = JSON.parse(txt); } catch (e) { data = null; } }
    if (!res.ok) {
      const msg = data && data.error && data.error.message ? data.error.message : "요청을 처리하지 못했습니다. (" + res.status + ")";
      throw new Error(msg);
    }
    return data || {};
  }
  async function download(url, filename) {
    try {
      const res = await fetch(url);
      if (!res.ok) {
        let msg = "내보내기에 실패했습니다. (" + res.status + ")";
        try { const d = await res.json(); if (d && d.error && d.error.message) msg = d.error.message; } catch (e) { /* 무시 */ }
        throw new Error(msg);
      }
      const blob = await res.blob();
      const objUrl = URL.createObjectURL(blob);
      const a = el("a", { href: objUrl, download: filename || "download" });
      document.body.appendChild(a); a.click(); a.remove();
      window.setTimeout(() => URL.revokeObjectURL(objUrl), 1000);
      toast("파일을 내려받았습니다.");
    } catch (e) { toast(e.message || "내보내기에 실패했습니다.", true); }
  }

  // 4. 테마
  function applyTheme(t) {
    state.theme = t === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", state.theme);
    const label = $("#theme-label");
    if (label) label.textContent = state.theme === "dark" ? "라이트" : "다크";
    try { window.localStorage.setItem("pg-theme", state.theme); } catch (e) { /* 저장 실패 무시 */ }
  }
  function initTheme() {
    let saved = "dark";
    try { saved = window.localStorage.getItem("pg-theme") || "dark"; } catch (e) { saved = "dark"; }
    applyTheme(saved);
  }
  function toggleTheme() { applyTheme(state.theme === "dark" ? "light" : "dark"); }

  // 5. 탭·전역 바인딩
  function setBusy(disabled) {
    ["#btn-run-analysis", "#btn-load-sample", "#btn-empty-load-sample"].forEach((s) => {
      const b = $(s); if (b) b.disabled = !!disabled;
    });
  }
  function bindShell() {
    const tabs = $("#tabs");
    if (tabs) tabs.addEventListener("click", (e) => {
      const btn = e.target.closest ? e.target.closest("[data-tab]") : null;
      if (!btn) return;
      state.tab = btn.getAttribute("data-tab") || "overview";
      render();
    });
    const themeBtn = $("#theme-toggle");
    if (themeBtn) themeBtn.addEventListener("click", toggleTheme);
    const runBtn = $("#btn-run-analysis");
    if (runBtn) runBtn.addEventListener("click", () => { runAnalysis(); });
    const sampleBtn = $("#btn-load-sample");
    if (sampleBtn) sampleBtn.addEventListener("click", () => { loadSample(); });
    const emptyBtn = $("#btn-empty-load-sample");
    if (emptyBtn) emptyBtn.addEventListener("click", () => { loadSample(); });
    const csvBtn = $("#btn-export-csv");
    if (csvBtn) csvBtn.addEventListener("click", () => download("/api/export/findings.csv", "policyguard-findings.csv"));
    const xlsxBtn = $("#btn-export-xlsx");
    if (xlsxBtn) xlsxBtn.addEventListener("click", () => download("/api/export/report.xlsx", "policyguard-report.xlsx"));
    const htmlBtn = $("#btn-export-html");
    if (htmlBtn) htmlBtn.addEventListener("click", () => download("/api/export/report.html", "policyguard-report.html"));
    document.addEventListener("click", (e) => {
      const btn = e.target.closest ? e.target.closest("[data-export-csv]") : null;
      if (!btn) return;
      const name = btn.getAttribute("data-export-csv");
      const found = CSV_EXPORTS.find((x) => x[0] === name);
      if (found) download("/api/export/" + found[0], found[2]);
    });
  }

  // 6. 데이터 로드
  async function loadSummary() {
    state.summary = await api("/api/summary");
    const company = $("#company-name");
    if (company) company.textContent = state.summary.company && state.summary.company.name ? state.summary.company.name : "";
    return state.summary;
  }
  async function refreshAll() { await loadSummary(); await render(); }
  async function loadSample() {
    setBusy(true);
    try {
      await api("/api/sample/load", { method: "POST", body: { reset: true } });
      toast("샘플 데이터를 불러왔습니다.");
      state.activeDocId = null;
      await loadSummary(); await render();
    } catch (e) { toast(e.message || "샘플을 불러오지 못했습니다.", true); }
    finally { setBusy(false); }
  }
  async function runAnalysis() {
    setBusy(true);
    try {
      const r = await api("/api/analysis/run", { method: "POST", body: {} });
      const count = r.findings && r.findings.count != null ? r.findings.count : 0;
      const score = r.compliance && r.compliance.score != null ? r.compliance.score : 0;
      toast("분석 완료: 충돌 " + fmtNum(count) + "건, 컴플라이언스 " + fmtNum(score) + "점");
      await loadSummary(); await render();
    } catch (e) { toast(e.message || "분석을 실행하지 못했습니다.", true); }
    finally { setBusy(false); }
  }

  // 7. 렌더 디스패치
  async function render() {
    const seq = ++state.renderSeq;
    document.querySelectorAll("#tabs [data-tab]").forEach((b) => {
      const active = b.getAttribute("data-tab") === state.tab;
      b.classList.toggle("is-active", active);
      if (active) b.setAttribute("aria-current", "page"); else b.removeAttribute("aria-current");
    });
    try {
      if (!state.summary) await loadSummary();
      if (seq !== state.renderSeq) return;
      const hasData = !!(state.summary && state.summary.counts && state.summary.counts.documents > 0);
      const empty = $("#empty-state"), view = $("#view");
      if (empty) empty.hidden = hasData;
      if (view) view.hidden = !hasData;
      if (!hasData) { if (view) clear(view); return; }
      const renderers = {
        overview: renderOverview, documents: renderDocuments,
        conflicts: typeof renderConflicts === "function" ? renderConflicts : null,
        amendments: typeof renderAmendments === "function" ? renderAmendments : null,
        checklist: typeof renderChecklist === "function" ? renderChecklist : null,
        evidence: typeof renderEvidence === "function" ? renderEvidence : null,
        audit: typeof renderAudit === "function" ? renderAudit : null
      };
      const fn = renderers[state.tab] || renderOverview;
      if (fn) await fn(seq);
    } catch (e) {
      if (seq === state.renderSeq) toast(e.message || "화면을 불러오지 못했습니다.", true);
    }
  }

  // 8. 공용 컴포넌트 헬퍼
  function elSection(title, sub, actions) {
    const head = el("div", { class: "section-head" }, [
      el("div", null, [textEl("h1", "section-title", title), sub ? textEl("p", "section-sub", sub) : null]),
      actions ? el("div", { class: "section-actions" }, actions) : null
    ]);
    return head;
  }
  function elKpi(label, value, sub, wide) {
    return el("div", { class: "kpi" + (wide ? " kpi-wide" : "") }, [
      textEl("div", "kpi-label", label), textEl("div", "kpi-value", value),
      sub ? textEl("div", "kpi-sub", sub) : null
    ]);
  }
  function elPanel(title, bodyNode, headRight) {
    return el("section", { class: "panel" }, [
      el("div", { class: "panel-head" }, [textEl("h2", "panel-title", title), headRight || null]),
      el("div", { class: "panel-body" }, bodyNode)
    ]);
  }
  function elTable(headers, rows, opts) {
    const o = opts || {};
    const thead = el("thead", null, el("tr", null, headers.map((h) => textEl("th", null, h))));
    const tbody = el("tbody", null, rows.length ? rows : [el("tr", null, el("td", { colspan: String(headers.length), class: "cell-empty", text: o.emptyText || "데이터가 없습니다." }))]);
    return el("div", { class: "table-wrap" }, el("table", { class: "table" + (o.cls ? " " + o.cls : "") }, [thead, tbody]));
  }
  function elEmpty(msg) { return textEl("p", "empty-msg", msg || "데이터가 없습니다."); }
  function statusBadge(status) {
    const s = String(status || "");
    return badge(STATUS_LABELS[s] || s || "-", "st-" + s.replace(/_/g, "-"));
  }
  function sevBadge(sev) {
    const s = String(sev || "").toUpperCase();
    return badge((SEVERITY_LABELS[s] || s || "-") + (s ? " " + s : ""), "severity severity-" + s.toLowerCase());
  }
  function categoryLabel(cat) { return CATEGORY_LABELS[cat] || cat || "-"; }
  function docTypeLabel(t) { return DOC_TYPE_LABELS[t] || t || "-"; }
  function factTypeLabel(t) { return FACT_TYPE_LABELS[t] || t || "-"; }
  function barChart(items) {
    // items: [{label, value, cls}] 가로 막대 SVG
    const width = 640, rowH = 34, labelW = 150, valueW = 56;
    const height = Math.max(40, items.length * rowH + 12);
    const max = Math.max(1, ...items.map((i) => Number(i.value) || 0));
    const chart = svg("svg", { viewBox: "0 0 " + width + " " + height, class: "chart", role: "img", "aria-label": "막대 차트" });
    if (!items.length) {
      chart.appendChild(svg("text", { x: 8, y: 24, class: "chart-label" }, "데이터가 없습니다."));
      return chart;
    }
    items.forEach((item, idx) => {
      const y = 8 + idx * rowH;
      const v = Number(item.value) || 0;
      const barW = Math.max(v > 0 ? 2 : 0, ((width - labelW - valueW) * v) / max);
      chart.appendChild(svg("text", { x: 0, y: y + 16, class: "chart-label" }, String(item.label)));
      chart.appendChild(svg("rect", { x: labelW, y: y + 2, width: width - labelW - valueW, height: 18, class: "chart-track" }));
      chart.appendChild(svg("rect", { x: labelW, y: y + 2, width: barW, height: 18, class: "chart-bar " + (item.cls || "") }));
      chart.appendChild(svg("text", { x: labelW + (width - labelW - valueW) + 8, y: y + 16, class: "chart-value" }, fmtNum(v)));
    });
    return chart;
  }
  function gaugeChart(score, grade) {
    const s = Math.max(0, Math.min(100, Number(score) || 0));
    const r = 80, cx = 100, cy = 100;
    const angle = Math.PI * (1 - s / 100);
    const x = cx + r * Math.cos(angle), y = cy - r * Math.sin(angle);
    const large = s > 50 ? 1 : 0;
    const chart = svg("svg", { viewBox: "0 0 200 120", class: "chart gauge", role: "img", "aria-label": "컴플라이언스 점수 게이지" }, [
      svg("path", { d: "M " + (cx - r) + " " + cy + " A " + r + " " + r + " 0 0 1 " + (cx + r) + " " + cy, class: "gauge-track", fill: "none" }),
      s > 0 ? svg("path", { d: "M " + (cx - r) + " " + cy + " A " + r + " " + r + " 0 " + large + " 1 " + x.toFixed(1) + " " + y.toFixed(1), class: "gauge-value", fill: "none" }) : null,
      svg("text", { x: cx, y: cy - 18, "text-anchor": "middle", class: "gauge-score" }, fmtNum(s)),
      svg("text", { x: cx, y: cy + 4, "text-anchor": "middle", class: "chart-label" }, "등급 " + (grade || "-"))
    ]);
    return chart;
  }

  // 9. 개요
  async function renderOverview(seq) {
    const view = clear($("#view"));
    const sum = state.summary || {};
    const counts = sum.counts || {}, sev = sum.severity || {};
    const comp = sum.compliance || {}, ev = sum.evidence_status || {};
    const company = sum.company || {};
    const evTotal = SEVERITY_ORDER.length ? ["valid", "expiring", "expired", "missing"].reduce((a, k) => a + (Number(ev[k]) || 0), 0) : 0;
    const evRate = evTotal > 0 ? Math.round(((Number(ev.valid) || 0) / evTotal) * 100) : 0;
    const companyLine = [company.name, company.industry, company.dpo ? "보호책임자 " + company.dpo : ""].filter(Boolean).join(" · ");
    view.appendChild(elSection("개요", companyLine || "문서·조항·충돌·체크리스트 현황",
      [textEl("span", "muted", "마지막 분석 " + (sum.last_analysis ? fmtDateTime(sum.last_analysis) : "없음"))]));
    view.appendChild(el("div", { class: "kpi-grid" }, [
      elKpi("문서", fmtNum(counts.documents), "조항 " + fmtNum(counts.clauses) + " · 사실 " + fmtNum(counts.facts)),
      elKpi("조항", fmtNum(counts.clauses), "문서 " + fmtNum(counts.documents) + "종"),
      elKpi("미해결 충돌", fmtNum(counts.findings_open), "전체 " + fmtNum(counts.findings_total) + "건"),
      elKpi("컴플라이언스 점수", fmtNum(comp.score), "등급 " + (comp.grade || "-") + " · 커버리지 " + fmtNum(comp.coverage) + "%"),
      elKpi("개정안", fmtNum(counts.amendments), "체크리스트 " + fmtNum(counts.checklist) + "항목"),
      elKpi("증빙 유효율", fmtNum(evRate) + "%", "유효 " + fmtNum(ev.valid) + " / 전체 " + fmtNum(evTotal))
    ]));
    const sevItems = SEVERITY_ORDER.map((k) => ({ label: (SEVERITY_LABELS[k] || k) + " " + k, value: sev[k] || 0, cls: "bar-" + k.toLowerCase() }));
    const catItems = (sum.categories || []).slice().sort((a, b) => (b.count || 0) - (a.count || 0)).slice(0, 10)
      .map((c) => ({ label: c.label || categoryLabel(c.category), value: c.count || 0 }));
    view.appendChild(el("div", { class: "split-2" }, [
      elPanel("심각도별 충돌", barChart(sevItems)),
      elPanel("조항 카테고리 분포", barChart(catItems))
    ]));
    const ruleRows = (sum.by_rule || []).map((r) => el("tr", null, [
      textEl("td", "mono", r.rule_code || "-"), textEl("td", null, r.name || "-"),
      textEl("td", "num", fmtNum(r.count))
    ]));
    const gaugeBody = el("div", { class: "gauge-wrap" }, [
      gaugeChart(comp.score, comp.grade),
      el("div", { class: "gauge-meta" }, [
        textEl("p", null, "통과 " + fmtNum(comp.pass) + " · 부분 " + fmtNum(comp.partial) + " · 미통과 " + fmtNum(comp.fail)),
        textEl("p", null, "해당 없음 " + fmtNum(comp.na) + " · 미평가 " + fmtNum(comp.not_assessed) + " · 커버리지 " + fmtNum(comp.coverage) + "%")
      ])
    ]);
    view.appendChild(el("div", { class: "split-2" }, [
      elPanel("규칙별 탐지 현황", elTable(["규칙 코드", "규칙명", "건수"], ruleRows, { emptyText: "탐지된 충돌이 없습니다." })),
      elPanel("컴플라이언스", gaugeBody)
    ]));
    const docTypeRows = (sum.doc_types || []).map((d) => el("tr", null, [
      textEl("td", null, d.label || docTypeLabel(d.doc_type)), textEl("td", "num", fmtNum(d.count))
    ]));
    const auditRows = (sum.recent_audit || []).slice(0, 5).map((a) => el("tr", null, [
      textEl("td", "mono", fmtDateTime(a.ts)), textEl("td", null, a.actor || "-"),
      textEl("td", null, a.action || "-"), textEl("td", null, (a.entity || "-") + (a.entity_id != null ? " #" + a.entity_id : "")),
      textEl("td", null, a.detail || "")
    ]));
    view.appendChild(el("div", { class: "split-2" }, [
      elPanel("문서 유형 분포", elTable(["유형", "문서 수"], docTypeRows)),
      elPanel("최근 감사 로그", elTable(["시각", "행위자", "동작", "대상", "상세"], auditRows, { emptyText: "감사 로그가 없습니다." }))
    ]));
    const exportBtns = CSV_EXPORTS.map((x) => el("button", {
      type: "button", class: "btn", "data-export-csv": x[0], text: x[1]
    }));
    exportBtns.push(el("button", { type: "button", class: "btn btn-primary", text: "XLSX 리포트", onclick: () => download("/api/export/report.xlsx", "policyguard-report.xlsx") }));
    exportBtns.push(el("button", { type: "button", class: "btn", text: "HTML 리포트", onclick: () => download("/api/export/report.html", "policyguard-report.html") }));
    view.appendChild(elPanel("내보내기", el("div", { class: "btn-row" }, exportBtns)));
    if (seq !== undefined && seq !== state.renderSeq) return;
  }

  // 10. 문서·조항
  async function renderDocuments(seq) {
    const view = clear($("#view"));
    view.appendChild(elSection("문서·조항", "문서를 선택하면 메타데이터·추출 사실·조항을 확인합니다."));
    let docs = [];
    try {
      const r = await api("/api/documents");
      docs = r.documents || [];
      state.documents = docs;
    } catch (e) { toast(e.message, true); }
    if (seq !== undefined && seq !== state.renderSeq) return;
    if (!state.activeDocId && docs.length) state.activeDocId = docs[0].id;
    if (state.activeDocId && !docs.some((d) => d.id === state.activeDocId)) state.activeDocId = docs.length ? docs[0].id : null;

    const listBody = el("div", { class: "doc-list" });
    if (!docs.length) listBody.appendChild(elEmpty("등록된 문서가 없습니다."));
    docs.forEach((d) => {
      const card = el("button", {
        type: "button", class: "doc-card btn-document-select" + (d.id === state.activeDocId ? " is-active" : ""),
        onclick: () => { state.activeDocId = d.id; state.docSearch = ""; state.docCategory = ""; render(); }
      }, [
        el("div", { class: "doc-card-head" }, [textEl("span", "mono", d.doc_code || ("#" + d.id)), statusBadge(d.status)]),
        textEl("div", "doc-card-title", d.title || "-"),
        textEl("div", "muted", docTypeLabel(d.doc_type) + " · " + (d.version || "-") + " · 시행 " + (d.effective_date || "-")),
        textEl("div", "muted", "조항 " + fmtNum(d.clause_count) + " · 사실 " + fmtNum(d.fact_count))
      ]);
      listBody.appendChild(card);
    });

    const detail = el("div", { class: "doc-detail" });
    view.appendChild(el("div", { class: "split-2" }, [elPanel("문서 목록", listBody), detail]));

    // 문서 추가/업로드 패널
    const fileInput = el("input", { type: "file", class: "input-document-file", accept: ".md,.markdown,.txt,.csv" });
    fileInput.addEventListener("change", () => {
      const file = fileInput.files && fileInput.files[0];
      if (!file) return;
      if (file.size > 5 * 1024 * 1024) {
        toast("파일 크기는 5MB를 초과할 수 없습니다.", true);
        fileInput.value = "";
        return;
      }
      if (!/\.(md|markdown|txt|csv)$/i.test(file.name || "")) {
        toast("지원하지 않는 파일 형식입니다. (.md, .txt, .csv)", true);
        fileInput.value = "";
        return;
      }
      const reader = new FileReader();
      reader.onload = async () => {
        try {
          const r = await api("/api/documents/import", { method: "POST", body: { filename: file.name, content: String(reader.result || "") } });
          toast("문서 " + fmtNum(r.imported) + "건을 가져왔습니다." + (r.errors && r.errors.length ? " 오류 " + r.errors.length + "건" : ""));
          state.activeDocId = null;
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "가져오기에 실패했습니다.", true); }
      };
      reader.onerror = () => toast("파일을 읽지 못했습니다.", true);
      reader.readAsText(file);
    });
    const fTitle = el("input", { type: "text", class: "input", placeholder: "문서 제목" });
    const fType = el("select", { class: "input select" }, Object.keys(DOC_TYPE_LABELS).map((k) => el("option", { value: k, text: DOC_TYPE_LABELS[k] })));
    const fVersion = el("input", { type: "text", class: "input", placeholder: "버전 (예: v1.0)" });
    const fEffective = el("input", { type: "date", class: "input" });
    const fDept = el("input", { type: "text", class: "input", placeholder: "담당부서" });
    const fContact = el("input", { type: "text", class: "input", placeholder: "연락처" });
    const fBody = el("textarea", { class: "input textarea", rows: "8", placeholder: "문서 본문을 붙여넣으세요. 조항 제목(제1조 등)을 포함하면 조항 단위로 분할됩니다." });
    const createBtn = el("button", {
      type: "button", class: "btn btn-primary btn-document-create", text: "문서 등록",
      onclick: async () => {
        if (!fTitle.value.trim() || !fBody.value.trim()) { toast("제목과 본문은 필수입니다.", true); return; }
        createBtn.disabled = true;
        try {
          const r = await api("/api/documents", { method: "POST", body: {
            title: fTitle.value.trim(), doc_type: fType.value, version: fVersion.value.trim(),
            effective_date: fEffective.value, owner_dept: fDept.value.trim(),
            contact: fContact.value.trim(), raw_text: fBody.value
          } });
          toast("문서를 등록했습니다.");
          if (r.document && r.document.id) state.activeDocId = r.document.id;
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "문서 등록에 실패했습니다.", true); }
        finally { createBtn.disabled = false; }
      }
    });
    const form = el("div", { class: "form-grid" }, [
      el("label", { class: "field" }, [textEl("span", "field-label", "파일 가져오기 (.md/.txt/.csv)"), fileInput]),
      el("label", { class: "field" }, [textEl("span", "field-label", "제목"), fTitle]),
      el("label", { class: "field" }, [textEl("span", "field-label", "유형"), fType]),
      el("label", { class: "field" }, [textEl("span", "field-label", "버전"), fVersion]),
      el("label", { class: "field" }, [textEl("span", "field-label", "시행일"), fEffective]),
      el("label", { class: "field" }, [textEl("span", "field-label", "담당부서"), fDept]),
      el("label", { class: "field" }, [textEl("span", "field-label", "연락처"), fContact]),
      el("label", { class: "field field-wide" }, [textEl("span", "field-label", "본문"), fBody]),
      el("div", { class: "btn-row" }, [createBtn])
    ]);
    view.appendChild(elPanel("문서 추가", form));

    if (!state.activeDocId) { detail.appendChild(elPanel("문서 상세", elEmpty("선택된 문서가 없습니다."))); return; }
    let data;
    try { data = await api("/api/documents/" + state.activeDocId); }
    catch (e) { detail.appendChild(elPanel("문서 상세", elEmpty(e.message))); return; }
    if (seq !== undefined && seq !== state.renderSeq) return;
    const doc = data.document || {}, clauses = data.clauses || [], facts = data.facts || [];
    const meta = el("dl", { class: "meta-grid" }, [
      ["문서 코드", doc.doc_code || "-"], ["유형", docTypeLabel(doc.doc_type)],
      ["버전", doc.version || "-"], ["시행일", doc.effective_date || "-"],
      ["개정일", doc.revision_date || "-"], ["담당부서", doc.owner_dept || "-"],
      ["연락처", doc.contact || "-"], ["상태", STATUS_LABELS[doc.status] || doc.status || "-"],
      ["글자 수", fmtNum(doc.char_count)], ["조항·사실", fmtNum(clauses.length) + " · " + fmtNum(facts.length)]
    ].flatMap((pair) => [textEl("dt", null, pair[0]), textEl("dd", null, pair[1])]));
    const deleteBtn = el("button", {
      type: "button", class: "btn btn-danger btn-document-delete", text: "문서 삭제",
      onclick: async () => {
        if (!window.confirm("문서를 삭제하시겠습니까?")) return;
        try {
          await api("/api/documents/" + doc.id, { method: "DELETE" });
          toast("문서를 삭제했습니다.");
          state.activeDocId = null;
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "삭제에 실패했습니다.", true); }
      }
    });
    detail.appendChild(elPanel(doc.title || "문서 상세", meta, deleteBtn));

    const factGroups = {};
    facts.forEach((f) => { (factGroups[f.fact_type] = factGroups[f.fact_type] || []).push(f); });
    const factBody = el("div", { class: "fact-groups" });
    const factTypes = Object.keys(factGroups);
    if (!factTypes.length) factBody.appendChild(elEmpty("추출된 사실이 없습니다."));
    factTypes.forEach((t) => {
      factBody.appendChild(el("div", { class: "fact-group" }, [
        el("div", { class: "fact-group-head" }, [badge(factTypeLabel(t), "chip"), textEl("span", "muted", fmtNum(factGroups[t].length) + "건")]),
        el("ul", { class: "fact-list" }, factGroups[t].map((f) => el("li", null, [
          textEl("strong", null, f.value || "-"),
          f.clause_key ? textEl("span", "muted mono", " " + f.clause_key) : null,
          f.snippet ? textEl("div", "muted snippet", f.snippet) : null
        ])))
      ]));
    });
    detail.appendChild(elPanel("추출 사실 요약", factBody));

    const searchInput = el("input", { type: "search", class: "input search-input input-clause-search", placeholder: "조항 제목·본문 검색", value: state.docSearch || "" });
    const cats = Array.from(new Set(clauses.map((c) => c.category).filter(Boolean)));
    const catSelect = el("select", { class: "input select select-clause-category" }, [
      el("option", { value: "", text: "전체 카테고리" }),
      ...cats.map((c) => el("option", { value: c, text: categoryLabel(c), selected: state.docCategory === c ? true : null }))
    ]);
    catSelect.value = state.docCategory || "";
    const clauseList = el("div", { class: "clause-list" });
    function paintClauses() {
      clear(clauseList);
      const q = (state.docSearch || "").trim().toLowerCase();
      const filtered = clauses.filter((c) => {
        if (state.docCategory && c.category !== state.docCategory) return false;
        if (!q) return true;
        return ((c.heading || "") + "\n" + (c.body || "") + "\n" + (c.clause_key || "")).toLowerCase().includes(q);
      });
      if (!filtered.length) { clauseList.appendChild(elEmpty("조건에 맞는 조항이 없습니다.")); return; }
      filtered.forEach((c) => {
        clauseList.appendChild(el("article", { class: "clause" }, [
          el("div", { class: "clause-head" }, [
            textEl("h3", "clause-title", (c.clause_no || c.clause_key || "") + (c.heading ? " " + c.heading : "")),
            badge(categoryLabel(c.category), "chip"),
            textEl("span", "muted", fmtNum(c.word_count) + "단어")
          ]),
          textEl("pre", "clause-body", c.body || "")
        ]));
      });
    }
    searchInput.addEventListener("input", () => { state.docSearch = searchInput.value; paintClauses(); });
    catSelect.addEventListener("change", () => { state.docCategory = catSelect.value; state.docCategoryFilter = catSelect.value; paintClauses(); });
    paintClauses();
    detail.appendChild(elPanel("조항 목록", el("div", null, [
      el("div", { class: "filter-row" }, [searchInput, catSelect]), clauseList
    ])));
  }

  // 11. 초기화
  function init() {
    initTheme();
    bindShell();
    loadSummary().then(() => render()).catch((e) => {
      toast(e.message || "초기 데이터를 불러오지 못했습니다.", true);
      const empty = $("#empty-state"), view = $("#view");
      if (empty) empty.hidden = false;
      if (view) view.hidden = true;
    });
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
  // ===== [PART2] =====
  // 12. 충돌 탐지
  async function renderConflicts(seq) {
    const view = clear($("#view"));
    if (!state.rules) {
      try { const rr = await api("/api/conflicts/rules"); state.rules = rr.rules || []; }
      catch (e) { state.rules = []; }
    }
    if (seq !== undefined && seq !== state.renderSeq) return;
    const ruleName = {};
    (state.rules || []).forEach((r) => { ruleName[r.rule_code] = r.name || ""; });
    const qs = new URLSearchParams();
    if (state.findingSeverity) qs.set("severity", state.findingSeverity);
    if (state.findingStatus) qs.set("status", state.findingStatus);
    if (state.findingRule) qs.set("rule_code", state.findingRule);
    let data = { findings: [], counts: {} };
    try { data = await api("/api/findings" + (qs.toString() ? "?" + qs.toString() : "")); }
    catch (e) { toast(e.message || "충돌을 불러오지 못했습니다.", true); }
    if (seq !== undefined && seq !== state.renderSeq) return;
    const findings = data.findings || [], counts = data.counts || {};
    const bySev = counts.by_severity || {};
    const runBtn = el("button", { type: "button", class: "btn btn-primary btn-run-detection", text: "분석 실행", onclick: () => { runAnalysis(); } });
    view.appendChild(elSection("충돌 탐지", "문서 간 충돌 규칙 10종", [runBtn]));
    view.appendChild(el("div", { class: "summary-row" },
      SEVERITY_ORDER.map((k) => el("span", { class: "summary-chip" }, [sevBadge(k), textEl("strong", null, fmtNum(bySev[k]))]))
        .concat([textEl("span", "muted", "열림 " + fmtNum(counts.open) + " / 전체 " + fmtNum(counts.total))])
    ));
    const sevSel = el("select", { class: "input select", "aria-label": "심각도 필터" },
      [el("option", { value: "", text: "전체 심각도" })].concat(SEVERITY_ORDER.map((k) => el("option", { value: k, text: (SEVERITY_LABELS[k] || k) + " " + k }))));
    sevSel.value = state.findingSeverity || "";
    sevSel.addEventListener("change", () => { state.findingSeverity = sevSel.value; render(); });
    const statusSel = el("select", { class: "input select", "aria-label": "상태 필터" },
      [el("option", { value: "", text: "전체 상태" }),
       el("option", { value: "open", text: STATUS_LABELS.open }),
       el("option", { value: "resolved", text: STATUS_LABELS.resolved }),
       el("option", { value: "ignored", text: STATUS_LABELS.ignored })]);
    statusSel.value = state.findingStatus || "";
    statusSel.addEventListener("change", () => { state.findingStatus = statusSel.value; render(); });
    const ruleSel = el("select", { class: "input select", "aria-label": "규칙 필터" },
      [el("option", { value: "", text: "전체 규칙" })].concat((state.rules || []).map((r) =>
        el("option", { value: r.rule_code, text: r.rule_code + " — " + (r.name || "") }))));
    ruleSel.value = state.findingRule || "";
    ruleSel.addEventListener("change", () => { state.findingRule = ruleSel.value; render(); });
    view.appendChild(el("div", { class: "toolbar filter-row" }, [sevSel, statusSel, ruleSel]));

    if (!findings.length) { view.appendChild(elEmpty("조건에 맞는 충돌이 없습니다")); return; }
    const list = el("div", { class: "finding-list" });
    findings.forEach((f) => {
      const patch = async (status, btn) => {
        if (btn) btn.disabled = true;
        try {
          await api("/api/findings/" + f.id, { method: "PATCH", body: { status: status } });
          toast("충돌 상태를 변경했습니다.");
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "상태를 변경하지 못했습니다.", true); if (btn) btn.disabled = false; }
      };
      const actions = [];
      if (f.status !== "open") {
        const b = el("button", { type: "button", class: "btn btn-finding-reopen", text: "다시 열기" });
        b.addEventListener("click", () => patch("open", b)); actions.push(b);
      } else {
        const b1 = el("button", { type: "button", class: "btn btn-finding-resolve", text: "해결" });
        b1.addEventListener("click", () => patch("resolved", b1)); actions.push(b1);
        const b2 = el("button", { type: "button", class: "btn btn-finding-ignore", text: "무시" });
        b2.addEventListener("click", () => patch("ignored", b2)); actions.push(b2);
      }
      const draftBtn = el("button", { type: "button", class: "btn btn-finding-amendment", text: "개정안 초안" });
      draftBtn.addEventListener("click", async () => {
        draftBtn.disabled = true;
        try {
          const detail = await api("/api/amendments/from-finding/" + f.id, { method: "POST", body: {} });
          toast("개정안 초안을 만들었습니다.");
          state.tab = "amendments";
          state.activeAmendmentId = detail && detail.id ? detail.id : null;
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "개정안 초안을 만들지 못했습니다.", true); draftBtn.disabled = false; }
      });
      actions.push(draftBtn);
      list.appendChild(el("article", { class: "finding-item panel" }, [
        el("div", { class: "finding-head" }, [
          textEl("span", "mono", f.finding_code || ("#" + f.id)),
          sevBadge(f.severity),
          badge((f.rule_code || "-") + (ruleName[f.rule_code] ? " " + ruleName[f.rule_code] : ""), "chip"),
          statusBadge(f.status),
          textEl("h3", "finding-title", f.title || "-")
        ]),
        el("div", { class: "finding-body" }, [
          f.description ? textEl("p", "finding-desc", f.description) : null,
          el("div", { class: "finding-cols" }, [
            el("div", { class: "evidence-box" }, [
              textEl("h4", "evidence-title", f.doc_a_title || "문서 없음"),
              textEl("pre", "evidence-text", f.evidence_a || "-")
            ]),
            el("div", { class: "evidence-box" }, [
              textEl("h4", "evidence-title", f.doc_b_title || "-"),
              textEl("pre", "evidence-text", f.evidence_b || "-")
            ])
          ]),
          f.recommendation ? el("p", { class: "finding-recommendation" }, [textEl("strong", null, "권고 "), textEl("span", null, f.recommendation)]) : null,
          f.note ? textEl("p", "muted", "메모 " + f.note) : null
        ]),
        el("div", { class: "finding-meta muted" }, [
          textEl("span", null, "탐지 " + fmtDateTime(f.detected_at)),
          f.resolved_at ? textEl("span", null, " · 해결 " + fmtDateTime(f.resolved_at)) : null,
          f.source ? textEl("span", null, " · " + f.source) : null
        ]),
        el("div", { class: "btn-row finding-actions" }, actions)
      ]));
    });
    view.appendChild(list);
  }

  // 13. 개정안 diff
  async function renderAmendments(seq) {
    const view = clear($("#view"));
    const qs = new URLSearchParams();
    if (state.amendmentStatus) qs.set("status", state.amendmentStatus);
    let data = { amendments: [], counts: {} };
    try { data = await api("/api/amendments" + (qs.toString() ? "?" + qs.toString() : "")); }
    catch (e) { toast(e.message || "개정안을 불러오지 못했습니다.", true); }
    if (seq !== undefined && seq !== state.renderSeq) return;
    const amendments = data.amendments || [], counts = data.counts || {};
    view.appendChild(elSection("개정안 diff", "항목별 수정안 제안·승인·반려·적용"));
    const chipDefs = [["draft", "초안"], ["proposed", "제안됨"], ["approved", "승인됨"], ["rejected", "반려됨"], ["applied", "적용됨"]];
    view.appendChild(el("div", { class: "summary-row" },
      chipDefs.map((d) => el("span", { class: "summary-chip" }, [statusBadge(d[0]), textEl("strong", null, fmtNum(counts[d[0]]))]))
        .concat([textEl("span", "muted", "전체 " + fmtNum(counts.total != null ? counts.total : amendments.length))])
    ));
    const statusSel = el("select", { class: "input select", "aria-label": "개정안 상태 필터" },
      [el("option", { value: "", text: "전체 상태" })].concat(chipDefs.map((d) => el("option", { value: d[0], text: d[1] }))));
    statusSel.value = state.amendmentStatus || "";
    statusSel.addEventListener("change", () => { state.amendmentStatus = statusSel.value; render(); });
    view.appendChild(el("div", { class: "toolbar filter-row" }, [statusSel]));

    if (!amendments.length) { view.appendChild(elEmpty("조건에 맞는 개정안이 없습니다.")); return; }
    if (!state.activeAmendmentId || !amendments.some((a) => a.id === state.activeAmendmentId)) {
      state.activeAmendmentId = amendments[0].id;
    }
    const listBody = el("div", { class: "amendment-list" });
    amendments.forEach((a) => {
      const card = el("button", {
        type: "button",
        class: "doc-card btn-amendment-select" + (a.id === state.activeAmendmentId ? " is-active" : "")
      }, [
        el("div", { class: "doc-card-head" }, [textEl("span", "mono", a.amendment_code || ("#" + a.id)), statusBadge(a.status), sevBadge(a.severity)]),
        textEl("div", "doc-card-title", a.title || "-"),
        textEl("div", "muted", a.document_title || "-"),
        textEl("div", "muted", fmtDateTime(a.updated_at))
      ]);
      card.addEventListener("click", () => { state.activeAmendmentId = a.id; render(); });
      listBody.appendChild(card);
    });
    const detail = el("div", { class: "amendment-detail" });
    view.appendChild(el("div", { class: "split-2" }, [elPanel("개정안 목록", listBody), detail]));

    let d;
    try { d = await api("/api/amendments/" + state.activeAmendmentId); }
    catch (e) { detail.appendChild(elPanel("개정안 상세", elEmpty(e.message))); return; }
    if (seq !== undefined && seq !== state.renderSeq) return;
    const diff = d.diff || {}, stats = diff.stats || {}, ops = diff.ops || [], events = d.events || [];

    const meta = el("dl", { class: "meta-grid" }, [
      ["문서", d.document_title || "-"], ["대상 섹션", d.target_section || "-"],
      ["상태", STATUS_LABELS[d.status] || d.status || "-"], ["심각도", (SEVERITY_LABELS[d.severity] || d.severity || "-")],
      ["생성", fmtDateTime(d.created_at)], ["결정", d.decided_at ? fmtDateTime(d.decided_at) : "-"],
      ["결정 메모", d.decision_note || "-"]
    ].flatMap((p) => [textEl("dt", null, p[0]), textEl("dd", null, p[1])]));

    const transitionDefs = {
      draft: [["proposed", "제안", "btn-amendment-propose"]],
      proposed: [["approved", "승인", "btn-amendment-approve"], ["rejected", "반려", "btn-amendment-reject"]],
      approved: [["applied", "적용", "btn-amendment-apply"], ["rejected", "반려", "btn-amendment-reject"]],
      rejected: [["draft", "초안으로 재개", "btn-amendment-reopen"]],
      applied: []
    };
    const transBtns = (transitionDefs[d.status] || []).map((t) => {
      const b = el("button", { type: "button", class: "btn " + t[2], text: t[1] });
      b.addEventListener("click", async () => {
        b.disabled = true;
        try {
          await api("/api/amendments/" + d.id + "/transition", { method: "POST", body: { to_status: t[0], note: "" } });
          toast("개정안 상태를 변경했습니다.");
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "상태를 변경하지 못했습니다.", true); b.disabled = false; }
      });
      return b;
    });
    const delBtn = el("button", { type: "button", class: "btn btn-danger btn-amendment-delete", text: "삭제" });
    delBtn.addEventListener("click", async () => {
      if (!window.confirm("개정안을 삭제하시겠습니까?")) return;
      delBtn.disabled = true;
      try {
        await api("/api/amendments/" + d.id, { method: "DELETE" });
        toast("개정안을 삭제했습니다.");
        state.activeAmendmentId = null;
        await loadSummary(); await render();
      } catch (e) { toast(e.message || "삭제에 실패했습니다.", true); delBtn.disabled = false; }
    });
    transBtns.push(delBtn);

    const detailBody = el("div", null, [
      meta,
      d.status === "applied" ? textEl("p", "notice", "적용 완료 — 연결 조항 본문이 개정안으로 갱신되었습니다") : null,
      el("div", { class: "btn-row" }, transBtns),
      el("div", { class: "stat-row" }, [
        textEl("span", null, "추가 줄 " + fmtNum(stats.added_lines)),
        textEl("span", null, "삭제 줄 " + fmtNum(stats.removed_lines)),
        textEl("span", null, "추가 문자 " + fmtNum(stats.added_chars)),
        textEl("span", null, "삭제 문자 " + fmtNum(stats.removed_chars)),
        textEl("span", null, "유사도 " + fmtNum(stats.similarity) + "%")
      ]),
      el("div", { class: "finding-cols" }, [
        el("div", { class: "evidence-box" }, [textEl("h4", "evidence-title", "원문"), textEl("pre", "evidence-text", d.original_text || "-")]),
        el("div", { class: "evidence-box" }, [textEl("h4", "evidence-title", "제안문"), textEl("pre", "evidence-text", d.proposed_text || "-")])
      ])
    ]);
    if (d.rationale) detailBody.appendChild(el("p", { class: "amendment-rationale" }, [textEl("strong", null, "근거 "), textEl("span", null, d.rationale)]));

    const unified = String(diff.unified || "");
    const unifiedBox = el("div", { class: "diff-unified" });
    if (!unified) unifiedBox.appendChild(elEmpty("diff가 없습니다."));
    else unified.split("\n").forEach((line) => {
      const cls = line.startsWith("@@") ? "diff-line diff-hunk"
        : line.startsWith("+") ? "diff-line diff-add"
        : line.startsWith("-") ? "diff-line diff-del" : "diff-line";
      unifiedBox.appendChild(textEl("div", cls, line === "" ? " " : line));
    });
    detailBody.appendChild(el("h4", { class: "diff-title", text: "Unified diff" }));
    detailBody.appendChild(unifiedBox);

    const opsBox = el("div", { class: "diff-ops" });
    const shownOps = ops.slice(0, 400);
    if (!shownOps.length) opsBox.appendChild(elEmpty("단어 diff가 없습니다."));
    shownOps.forEach((o) => {
      let cls = "op-equal", txt = o.old != null ? o.old : (o.new || "");
      if (o.op === "insert") { cls = "op-insert"; txt = o.new || ""; }
      else if (o.op === "delete") { cls = "op-delete"; txt = o.old || ""; }
      else if (o.op === "replace") { cls = "op-replace"; txt = (o.old || "") + " → " + (o.new || ""); }
      opsBox.appendChild(textEl("span", cls, txt));
      opsBox.appendChild(document.createTextNode(" "));
    });
    if (ops.length > 400) opsBox.appendChild(textEl("p", "muted", "단어 diff가 많아 앞 400개만 표시합니다. (전체 " + fmtNum(ops.length) + "개)"));
    detailBody.appendChild(el("h4", { class: "diff-title", text: "단어 diff" }));
    detailBody.appendChild(opsBox);

    if (d.status === "draft" || d.status === "proposed") {
      const titleInput = el("input", { type: "text", class: "input", placeholder: "개정안 제목" });
      titleInput.value = d.title || "";
      const proposedInput = el("textarea", { class: "input textarea", rows: "8", placeholder: "제안문" });
      proposedInput.value = d.proposed_text || "";
      const rationaleInput = el("textarea", { class: "input textarea", rows: "4", placeholder: "근거" });
      rationaleInput.value = d.rationale || "";
      const saveBtn = el("button", { type: "button", class: "btn btn-primary btn-amendment-save", text: "개정안 저장" });
      saveBtn.addEventListener("click", async () => {
        if (!titleInput.value.trim()) { toast("제목은 필수입니다.", true); return; }
        saveBtn.disabled = true;
        try {
          await api("/api/amendments/" + d.id, { method: "PUT", body: {
            title: titleInput.value.trim(), rationale: rationaleInput.value, proposed_text: proposedInput.value
          } });
          toast("개정안을 저장했습니다.");
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "저장에 실패했습니다.", true); saveBtn.disabled = false; }
      });
      detailBody.appendChild(el("div", { class: "form-grid amendment-edit" }, [
        el("label", { class: "field field-wide" }, [textEl("span", "field-label", "제목"), titleInput]),
        el("label", { class: "field field-wide" }, [textEl("span", "field-label", "제안문"), proposedInput]),
        el("label", { class: "field field-wide" }, [textEl("span", "field-label", "근거"), rationaleInput]),
        el("div", { class: "btn-row" }, [saveBtn])
      ]));
    }

    const timeline = el("ol", { class: "timeline" });
    if (!events.length) timeline.appendChild(el("li", null, "상태 이력이 없습니다."));
    events.forEach((ev) => {
      timeline.appendChild(el("li", { class: "timeline-item" }, [
        textEl("span", "mono muted", fmtDateTime(ev.created_at)),
        textEl("span", null, " " + (STATUS_LABELS[ev.from_status] || ev.from_status || "-") + " → " + (STATUS_LABELS[ev.to_status] || ev.to_status || "-")),
        ev.actor ? textEl("span", "muted", " · " + ev.actor) : null,
        ev.note ? textEl("div", "muted", ev.note) : null
      ]));
    });
    detailBody.appendChild(el("h4", { class: "diff-title", text: "상태 이력" }));
    detailBody.appendChild(timeline);
    detail.appendChild(elPanel(d.title || "개정안 상세", detailBody));
  }

  // 14. 체크리스트
  async function renderChecklist(seq) {
    const view = clear($("#view"));
    let data = { items: [], summary: {} };
    try { data = await api("/api/checklist"); }
    catch (e) { toast(e.message || "체크리스트를 불러오지 못했습니다.", true); }
    if (seq !== undefined && seq !== state.renderSeq) return;
    const items = data.items || [], sum = data.summary || {};
    const evalBtn = el("button", { type: "button", class: "btn btn-primary btn-checklist-evaluate", text: "평가 실행" });
    evalBtn.addEventListener("click", async () => {
      evalBtn.disabled = true;
      try {
        const s = await api("/api/checklist/evaluate", { method: "POST", body: {} });
        toast("점수 " + fmtNum(s.score) + "점 · 등급 " + (s.grade || "-"));
        await loadSummary(); await render();
      } catch (e) { toast(e.message || "평가에 실패했습니다.", true); evalBtn.disabled = false; }
    });
    view.appendChild(elSection("체크리스트", "개인정보보호법 기준 20항목", [evalBtn]));

    const score = Math.max(0, Math.min(100, Number(sum.score) || 0));
    const r = 80, cx = 100, cy = 100, angle = Math.PI * (1 - score / 100);
    const gx = cx + r * Math.cos(angle), gy = cy - r * Math.sin(angle);
    const gauge = svg("svg", { viewBox: "0 0 200 120", class: "chart gauge", role: "img", "aria-label": "체크리스트 점수 게이지" }, [
      svg("path", { d: "M " + (cx - r) + " " + cy + " A " + r + " " + r + " 0 0 1 " + (cx + r) + " " + cy, class: "gauge-track", fill: "none" }),
      score > 0 ? svg("path", { d: "M " + (cx - r) + " " + cy + " A " + r + " " + r + " 0 " + (score > 50 ? 1 : 0) + " 1 " + gx.toFixed(1) + " " + gy.toFixed(1), class: "gauge-fill gauge-value", fill: "none" }) : null,
      svg("text", { x: cx, y: cy - 18, "text-anchor": "middle", class: "gauge-text gauge-score" }, fmtNum(score)),
      svg("text", { x: cx, y: cy + 4, "text-anchor": "middle", class: "gauge-text chart-label" }, "등급 " + (sum.grade || "-"))
    ]);
    const statusLabels = { pass: "통과", partial: "부분", fail: "미흡", na: "해당없음", not_assessed: "미평가" };
    view.appendChild(elPanel("평가 요약", el("div", { class: "gauge-wrap" }, [
      gauge,
      el("div", { class: "gauge-meta" }, [
        el("p", { class: "score-line" }, [textEl("strong", "score-value", fmtNum(score) + "점"), badge("등급 " + (sum.grade || "-"), "chip")]),
        textEl("p", null, "커버리지 " + fmtNum(sum.coverage) + "% · 전체 " + fmtNum(sum.total != null ? sum.total : items.length) + "항목"),
        el("div", { class: "summary-row" }, Object.keys(statusLabels).map((k) =>
          el("span", { class: "summary-chip" }, [badge(statusLabels[k], "st-" + k.replace(/_/g, "-")), textEl("strong", null, fmtNum(sum[k]))])))
      ])
    ])));

    const rows = items.map((it) => {
      const sel = el("select", { class: "input select select-checklist-status", "aria-label": "상태 수동 변경" },
        ["pass", "partial", "fail", "na", "not_assessed"].map((k) => el("option", { value: k, text: statusLabels[k] })));
      sel.value = ["pass", "partial", "fail", "na", "not_assessed"].includes(it.status) ? it.status : "not_assessed";
      sel.addEventListener("change", async () => {
        sel.disabled = true;
        try {
          await api("/api/checklist/" + encodeURIComponent(it.item_code), { method: "PATCH", body: { status: sel.value, manual_override: 1 } });
          toast("체크리스트 상태를 변경했습니다.");
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "상태를 변경하지 못했습니다.", true); sel.disabled = false; }
      });
      const noteInput = el("input", { type: "text", class: "input input-checklist-evidence-note", placeholder: "증빙 메모" });
      noteInput.value = it.evidence_note || "";
      noteInput.addEventListener("change", async () => {
        try {
          await api("/api/checklist/" + encodeURIComponent(it.item_code), { method: "PATCH", body: { evidence_note: noteInput.value } });
          toast("증빙 메모를 저장했습니다.");
        } catch (e) { toast(e.message || "메모를 저장하지 못했습니다.", true); }
      });
      return el("tr", null, [
        textEl("td", "mono", it.item_code || "-"),
        textEl("td", null, it.article || "-"),
        el("td", null, [textEl("div", null, it.title || "-"), it.description ? textEl("div", "muted small", it.description) : null,
          it.category ? textEl("div", "muted small", it.category) : null]),
        el("td", null, [badge(statusLabels[it.status] || it.status || "-", "st-" + String(it.status || "").replace(/_/g, "-")), sel]),
        textEl("td", "num", fmtNum(it.weight)),
        textEl("td", null, it.result_reason || "-"),
        el("td", null, noteInput),
        textEl("td", "mono", it.evaluated_at ? fmtDateTime(it.evaluated_at) : "-")
      ]);
    });
    view.appendChild(elPanel("항목 목록",
      elTable(["항목코드", "법 조항", "항목명", "상태", "가중치", "판정 사유", "증빙 메모", "평가 시각"], rows,
        { emptyText: "체크리스트 항목이 없습니다." })));
  }

  // 15. 증빙 관리
  async function renderEvidence(seq) {
    const view = clear($("#view"));
    const qs = new URLSearchParams();
    if (state.evidenceStatus) qs.set("status", state.evidenceStatus);
    let data = { evidence: [], counts: {} };
    try { data = await api("/api/evidence" + (qs.toString() ? "?" + qs.toString() : "")); }
    catch (e) { toast(e.message || "증빙을 불러오지 못했습니다.", true); }
    if (seq !== undefined && seq !== state.renderSeq) return;
    const evidence = data.evidence || [], counts = data.counts || {};
    const typeLabels = { policy_doc: "방침 문서", consent_log: "동의 기록", training_record: "교육 기록", contract: "계약서", system_log: "시스템 로그", other: "기타" };
    const statusLabels = { valid: "유효", expiring: "만료 임박", expired: "만료", missing: "누락" };

    const formPanel = el("section", { class: "panel evidence-form-panel" });
    formPanel.hidden = !state.evidenceFormOpen;
    const addBtn = el("button", { type: "button", class: "btn btn-primary btn-evidence-create", text: "증빙 추가" });
    addBtn.addEventListener("click", () => { state.evidenceFormOpen = !state.evidenceFormOpen; formPanel.hidden = !state.evidenceFormOpen; });
    view.appendChild(elSection("증빙 관리", "체크리스트 항목별 증빙·유효기간", [addBtn]));
    view.appendChild(el("div", { class: "summary-row" },
      Object.keys(statusLabels).map((k) => el("span", { class: "summary-chip" }, [badge(statusLabels[k], "st-" + k), textEl("strong", null, fmtNum(counts[k]))]))
        .concat([textEl("span", "muted", "전체 " + fmtNum(counts.total != null ? counts.total : evidence.length))])
    ));
    const statusSel = el("select", { class: "input select", "aria-label": "증빙 상태 필터" },
      [el("option", { value: "", text: "전체 상태" })].concat(Object.keys(statusLabels).map((k) => el("option", { value: k, text: statusLabels[k] }))));
    statusSel.value = state.evidenceStatus || "";
    statusSel.addEventListener("change", () => { state.evidenceStatus = statusSel.value; render(); });
    view.appendChild(el("div", { class: "toolbar filter-row" }, [statusSel]));

    const fTitle = el("input", { type: "text", class: "input", placeholder: "증빙 제목" });
    const fType = el("select", { class: "input select" }, Object.keys(typeLabels).map((k) => el("option", { value: k, text: typeLabels[k] })));
    const pipaCodes = Array.from({ length: 20 }, (_, i) => "PIPA-" + String(i + 1).padStart(2, "0"));
    const fRelated = el("select", { class: "input select" }, pipaCodes.map((c) => el("option", { value: c, text: c })));
    const fDept = el("input", { type: "text", class: "input", placeholder: "담당부서" });
    const fCollected = el("input", { type: "date", class: "input" });
    const fExpiry = el("input", { type: "date", class: "input" });
    const fStatus = el("select", { class: "input select" }, Object.keys(statusLabels).map((k) => el("option", { value: k, text: statusLabels[k] })));
    const fNote = el("input", { type: "text", class: "input", placeholder: "비고" });
    const fFile = el("input", { type: "file", class: "input-evidence-file", accept: ".pdf,.png,.jpg,.txt,.csv,.md" });
    const readBase64 = (file) => new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const s = String(reader.result || "");
        resolve(s.includes(",") ? s.slice(s.indexOf(",") + 1) : s);
      };
      reader.onerror = () => reject(new Error("파일을 읽지 못했습니다."));
      reader.readAsDataURL(file);
    });
    const submitBtn = el("button", { type: "button", class: "btn btn-primary btn-evidence-submit", text: "등록" });
    submitBtn.addEventListener("click", async () => {
      if (!fTitle.value.trim()) { toast("제목은 필수입니다.", true); return; }
      const file = fFile.files && fFile.files[0] ? fFile.files[0] : null;
      if (file && file.size > 5 * 1024 * 1024) { toast("파일 크기는 5MB를 초과할 수 없습니다.", true); return; }
      submitBtn.disabled = true;
      try {
        const created = await api("/api/evidence", { method: "POST", body: {
          title: fTitle.value.trim(), evidence_type: fType.value, related_item_code: fRelated.value,
          owner_dept: fDept.value.trim(), collected_date: fCollected.value, expiry_date: fExpiry.value,
          status: fStatus.value, note: fNote.value.trim()
        } });
        if (file && created && created.id) {
          const contentBase64 = await readBase64(file);
          await api("/api/evidence/" + created.id + "/file", { method: "POST", body: { filename: file.name, content_base64: contentBase64 } });
        }
        toast("증빙을 등록했습니다.");
        state.evidenceFormOpen = false;
        await loadSummary(); await render();
      } catch (e) { toast(e.message || "증빙 등록에 실패했습니다.", true); submitBtn.disabled = false; }
    });
    formPanel.appendChild(el("div", { class: "panel-head" }, textEl("h2", "panel-title", "증빙 추가")));
    formPanel.appendChild(el("div", { class: "panel-body" }, el("div", { class: "form-grid" }, [
      el("label", { class: "field" }, [textEl("span", "field-label", "제목"), fTitle]),
      el("label", { class: "field" }, [textEl("span", "field-label", "유형"), fType]),
      el("label", { class: "field" }, [textEl("span", "field-label", "관련 항목"), fRelated]),
      el("label", { class: "field" }, [textEl("span", "field-label", "담당부서"), fDept]),
      el("label", { class: "field" }, [textEl("span", "field-label", "수집일"), fCollected]),
      el("label", { class: "field" }, [textEl("span", "field-label", "만료일"), fExpiry]),
      el("label", { class: "field" }, [textEl("span", "field-label", "상태"), fStatus]),
      el("label", { class: "field" }, [textEl("span", "field-label", "비고"), fNote]),
      el("label", { class: "field" }, [textEl("span", "field-label", "파일 (선택)"), fFile]),
      el("div", { class: "btn-row" }, [submitBtn])
    ])));
    view.appendChild(formPanel);

    if (!evidence.length) { view.appendChild(elEmpty("증빙이 없습니다")); return; }
    const rows = evidence.map((ev) => {
      const fileCell = el("td", null);
      if (ev.file_name) {
        const dlBtn = el("button", { type: "button", class: "btn btn-evidence-download", text: "다운로드" });
        dlBtn.addEventListener("click", () => download("/api/evidence/" + ev.id + "/file", ev.file_name));
        fileCell.appendChild(textEl("div", "small", ev.file_name + (ev.byte_size != null ? " (" + fmtNum(ev.byte_size) + "B)" : "")));
        fileCell.appendChild(dlBtn);
      } else fileCell.appendChild(textEl("span", "muted", "파일 없음"));
      const attachInput = el("input", { type: "file", class: "input-evidence-file", accept: ".pdf,.png,.jpg,.txt,.csv,.md", "aria-label": "파일 첨부" });
      attachInput.addEventListener("change", async () => {
        const file = attachInput.files && attachInput.files[0];
        if (!file) return;
        if (file.size > 5 * 1024 * 1024) { toast("파일 크기는 5MB를 초과할 수 없습니다.", true); attachInput.value = ""; return; }
        try {
          const contentBase64 = await readBase64(file);
          await api("/api/evidence/" + ev.id + "/file", { method: "POST", body: { filename: file.name, content_base64: contentBase64 } });
          toast("파일을 첨부했습니다.");
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "파일 첨부에 실패했습니다.", true); }
      });
      const delBtn = el("button", { type: "button", class: "btn btn-danger btn-evidence-delete", text: "삭제" });
      delBtn.addEventListener("click", async () => {
        if (!window.confirm("증빙을 삭제하시겠습니까?")) return;
        delBtn.disabled = true;
        try {
          await api("/api/evidence/" + ev.id, { method: "DELETE" });
          toast("증빙을 삭제했습니다.");
          await loadSummary(); await render();
        } catch (e) { toast(e.message || "삭제에 실패했습니다.", true); delBtn.disabled = false; }
      });
      return el("tr", null, [
        textEl("td", "mono", ev.evidence_code || ("#" + ev.id)),
        el("td", null, [textEl("div", null, ev.title || "-"), ev.note ? textEl("div", "muted small", ev.note) : null]),
        textEl("td", null, typeLabels[ev.evidence_type] || ev.evidence_type || "-"),
        textEl("td", "mono", ev.related_item_code || "-"),
        textEl("td", null, ev.owner_dept || "-"),
        textEl("td", null, ev.collected_date || "-"),
        textEl("td", null, ev.expiry_date || "-"),
        el("td", null, badge(statusLabels[ev.status] || ev.status || "-", "st-" + String(ev.status || ""))),
        fileCell,
        el("td", null, [el("label", { class: "btn btn-evidence-upload" }, [textEl("span", null, "파일 첨부"), attachInput]), delBtn])
      ]);
    });
    view.appendChild(elPanel("증빙 목록",
      elTable(["코드", "제목", "유형", "관련 항목", "담당부서", "수집일", "만료일", "상태", "파일", "액션"], rows,
        { emptyText: "증빙이 없습니다" })));
  }

  // 16. 감사 로그
  async function renderAudit(seq) {
    const view = clear($("#view"));
    if (state.auditAction === undefined) state.auditAction = "";
    if (state.auditEntity === undefined) state.auditEntity = "";
    if (!state.auditLimit) state.auditLimit = 100;
    const qs = new URLSearchParams();
    qs.set("limit", String(state.auditLimit));
    if (state.auditAction) qs.set("action", state.auditAction);
    if (state.auditEntity) qs.set("entity", state.auditEntity);
    let data = { audit: [] };
    try { data = await api("/api/audit?" + qs.toString()); }
    catch (e) { toast(e.message || "감사 로그를 불러오지 못했습니다.", true); }
    if (seq !== undefined && seq !== state.renderSeq) return;
    const audit = data.audit || [];
    const refreshBtn = el("button", { type: "button", class: "btn btn-audit-refresh", text: "새로고침" });
    refreshBtn.addEventListener("click", () => { render(); });
    view.appendChild(elSection("감사 로그", "모든 변경·분석·내보내기 이력", [refreshBtn]));
    const actions = ["document.create", "document.update", "document.delete", "analysis.run", "finding.status",
      "amendment.create", "amendment.update", "amendment.transition", "amendment.delete", "checklist.evaluate",
      "checklist.patch", "evidence.create", "evidence.update", "evidence.delete", "evidence.file",
      "sample.load", "data.reset", "export.csv", "export.xlsx", "export.html"];
    const actionSel = el("select", { class: "input select input-audit-action", "aria-label": "동작 필터" },
      [el("option", { value: "", text: "전체 동작" })].concat(actions.map((a) => el("option", { value: a, text: a }))));
    actionSel.value = state.auditAction || "";
    actionSel.addEventListener("change", () => { state.auditAction = actionSel.value; render(); });
    const entityInput = el("input", { type: "text", class: "input input-audit-entity", placeholder: "entity (document, finding, amendment...)" });
    entityInput.value = state.auditEntity || "";
    entityInput.addEventListener("change", () => { state.auditEntity = entityInput.value.trim(); render(); });
    const limitSel = el("select", { class: "input select input-audit-limit", "aria-label": "조회 개수" },
      [50, 100, 200, 500].map((n) => el("option", { value: String(n), text: String(n) + "건" })));
    limitSel.value = String(state.auditLimit);
    limitSel.addEventListener("change", () => { state.auditLimit = Number(limitSel.value) || 100; render(); });
    view.appendChild(el("div", { class: "toolbar filter-row" }, [actionSel, entityInput, limitSel]));
    if (!audit.length) { view.appendChild(elEmpty("감사 로그가 없습니다")); return; }
    const rows = audit.map((a) => el("tr", null, [
      textEl("td", "mono", fmtDateTime(a.ts)),
      textEl("td", null, a.actor || "-"),
      textEl("td", "mono", a.action || "-"),
      textEl("td", null, a.entity || "-"),
      textEl("td", "mono", a.entity_id != null ? String(a.entity_id) : "-"),
      textEl("td", null, a.detail || "")
    ]));
    view.appendChild(elPanel("감사 로그 목록",
      elTable(["시각", "행위자", "동작", "엔터티", "엔터티 ID", "상세"], rows, { emptyText: "감사 로그가 없습니다" })));
  }
})();
