/* LedgerGuard frontend — vanilla JS SPA (no build step, no external deps). */
(function () {
  "use strict";

  const state = {
    meta: null,
    workspaces: [],
    wsId: null,
    workspace: null,
    summary: null,
    tab: "overview",
    allFindings: [],
    highFindings: [],
    ledgerRows: [],
    ledgerFilters: { source: "", account: "", status: "", q: "" },
    findingFilters: { severity: "", status: "" },
    recons: [],
    compliance: null,
    rules: [],
    overrides: [],
    log: [],
    drawerTxn: null,
    searchTimer: null,
  };

  const SOURCE_LABEL = { card: "법인카드", bank: "통장", invoice: "증빙" };
  const RECON_LABEL = {
    card_invoice: "카드 ↔ 증빙",
    bank_invoice: "통장 ↔ 증빙",
    unmatched_invoice: "미결제 증빙",
    unmatched_card: "카드 단독(증빙 참고)",
    unmatched_bank: "통장 단독(증빙 누락)",
    card_settlement: "카드 사용 ↔ 카드대금 출금",
  };
  const RECON_BADGE = {
    MATCHED: "ok", CARD_ONLY: "neutral", REVIEW: "medium", DATE_DIFF: "medium",
    UNPAID: "medium", NO_PROOF: "high", AMT_DIFF: "high", CARD_SETTLEMENT_DIFF: "high",
  };
  const VAT_BADGE = { DEDUCT: "ok", NON_DEDUCT: "high", REVIEW: "medium", NONE: "neutral" };

  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  function esc(value) {
    return String(value === null || value === undefined ? "" : value)
      .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  }
  function won(n) {
    const num = Number(n || 0);
    return num.toLocaleString("ko-KR");
  }
  function signed(n) {
    const num = Number(n || 0);
    if (num === 0) return "—";
    return (num > 0 ? "+" : "") + num.toLocaleString("ko-KR");
  }
  function sevBadge(sev) {
    const s = String(sev || "").toLowerCase();
    return `<span class="badge ${esc(s)}">${esc(sev)}</span>`;
  }
  function statusTag(status) {
    return `<span class="status-tag status-${esc(status)}">${esc(status)}</span>`;
  }
  function delimLabel(d) {
    if (!d) return "-";
    if (d === "\t") return "TAB";
    return d;
  }

  async function api(path, options) {
    const opts = Object.assign({ headers: {} }, options || {});
    if (opts.body && typeof opts.body !== "string") {
      opts.body = JSON.stringify(opts.body);
      opts.headers["Content-Type"] = "application/json";
    }
    const res = await fetch(path, opts);
    let data = null;
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      data = await res.json().catch(() => null);
    }
    if (!res.ok) {
      const message = (data && data.error) || `요청 실패 (${res.status})`;
      throw new Error(message);
    }
    return data;
  }

  let toastTimer = null;
  function toast(message) {
    const el = $("#toast");
    el.textContent = message;
    el.classList.remove("hidden");
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2600);
  }

  /* ---------------- theme ---------------- */
  function setTheme(theme) {
    const t = theme === "light" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", t);
    localStorage.setItem("lg-theme", t);
    $("#theme-toggle").textContent = t === "dark" ? "LIGHT" : "DARK";
  }

  /* ---------------- selects ---------------- */
  function populateStaticSelects() {
    const accountOptions = state.meta.accounts
      .map(a => `<option value="${esc(a.code)}">${esc(a.code)} ${esc(a.name)}</option>`).join("");
    $("#flt-account").innerHTML = `<option value="">계정과목: 전체</option>` +
      state.meta.accounts.map(a => `<option value="${esc(a.code)}">${esc(a.code)} ${esc(a.name)}</option>`).join("");
    $("#rule-account").innerHTML = accountOptions;
    ["#flt-status", "#flt-finding-status"].forEach(sel => {
      $(sel).innerHTML = `<option value="">상태: 전체</option>` +
        state.meta.review_statuses.map(s => `<option value="${esc(s)}">${esc(s)}</option>`).join("");
    });
  }

  /* ---------------- workspaces ---------------- */
  async function refreshWorkspaces() {
    const data = await api("/api/workspaces");
    state.workspaces = data.workspaces || [];
    const sel = $("#workspace-select");
    if (!state.workspaces.length) {
      sel.innerHTML = `<option value="">워크스페이스 없음</option>`;
    } else {
      sel.innerHTML = state.workspaces.map(w =>
        `<option value="${esc(w.id)}">${esc(w.name)} (${won(w.txn_count)}건)</option>`).join("");
    }
  }

  function showEmpty() {
    state.wsId = null;
    state.summary = null;
    $("#empty-state").classList.remove("hidden");
    $$(".view").forEach(v => v.classList.add("hidden"));
    ["#link-report", "#link-xlsx"].forEach(s => { $(s).href = "#"; $(s).classList.add("disabled"); });
  }

  async function selectWorkspace(wsId) {
    if (!wsId) { showEmpty(); return; }
    state.wsId = wsId;
    localStorage.setItem("lg-ws", wsId);
    $("#workspace-select").value = wsId;
    $("#empty-state").classList.add("hidden");
    $("#link-report").href = `/api/workspaces/${encodeURIComponent(wsId)}/export?format=html`;
    $("#link-report").classList.remove("disabled");
    $("#link-xlsx").href = `/api/workspaces/${encodeURIComponent(wsId)}/export?format=xlsx`;
    $("#link-xlsx").classList.remove("disabled");
    await loadWorkspaceData();
    showTab(state.tab || "overview");
  }

  async function loadWorkspaceData() {
    const wsId = state.wsId;
    if (!wsId) return;
    const [sumResp, allFindingsResp] = await Promise.all([
      api(`/api/workspaces/${encodeURIComponent(wsId)}/summary`),
      api(`/api/workspaces/${encodeURIComponent(wsId)}/findings`),
    ]);
    if (state.wsId !== wsId) return;
    state.summary = sumResp.summary;
    state.workspace = sumResp.workspace;
    state.allFindings = allFindingsResp.findings || [];
    state.highFindings = state.allFindings.filter(f => f.severity === "HIGH");
    renderOverview();
    updateCounts();
  }

  function updateCounts() {
    const s = state.summary;
    if (!s) return;
    $("#count-findings").textContent = s.finding_count ? String(s.finding_count) : "";
    $("#count-recon").textContent = s.recon_issue_count ? String(s.recon_issue_count) : "";
  }

  async function refreshAfterMutation() {
    await loadWorkspaceData();
    await loadTab(state.tab);
  }

  /* ---------------- overview ---------------- */
  function renderOverview() {
    const s = state.summary;
    const ws = state.workspace;
    if (!s || !ws) return;
    const period = (ws.period_start && ws.period_end) ? `${ws.period_start} ~ ${ws.period_end}` : "기간 미상";
    $("#ov-title").textContent = ws.name;
    $("#ov-sub").textContent = ws.is_demo
      ? "샘플(가상) 데이터 — 실제 사업자·개인정보가 포함되지 않은 데모 세트입니다."
      : "업로드된 법인카드·통장·증빙 데이터를 기준으로 집계했습니다.";
    $("#kpi-period").textContent = period;
    $("#kpi-period-sub").textContent = ws.is_demo ? "샘플(가상) 데이터" : "고객 업로드 데이터";
    $("#kpi-expense").textContent = won(s.expense_total);
    $("#kpi-expense-sub").textContent = `카드 ${won(s.card_total)} · 통장 ${won(s.bank_out_total)}`;
    $("#kpi-txns").textContent = won(s.txn_count);
    $("#kpi-txns-sub").textContent = `카드 ${s.card_count} · 통장 ${s.bank_count} · 증빙 ${s.invoice_count}`;
    $("#kpi-high").textContent = won(s.severity_counts.HIGH || 0);
    $("#kpi-high-sub").textContent = `전체 이슈 ${s.finding_count}건 · MEDIUM ${s.severity_counts.MEDIUM || 0}`;
    $("#kpi-recon").textContent = won(s.recon_issue_count || 0);
    const rc = s.recon_counts || {};
    $("#kpi-recon-sub").textContent =
      `미결제 ${rc.UNPAID || 0} · 누락 ${rc.NO_PROOF || 0} · 금액차 ${rc.AMT_DIFF || 0} · 일자차 ${rc.DATE_DIFF || 0}`;
    $("#kpi-risk").textContent = won(s.risk_index || 0);
    $("#kpi-risk-sub").textContent = s.finding_count ? "미제외 이슈 위험점수 합산" : "탐지된 이슈 없음";
    $("#ov-disclaimer").textContent = s.disclaimer || "";

    // account breakdown
    const accBody = $("#account-table tbody");
    const maxAmount = Math.max(1, ...s.account_breakdown.map(a => a.amount));
    if (!s.account_breakdown.length) {
      accBody.innerHTML = `<tr><td colspan="4" class="empty-cell">집계할 지출 계정이 없습니다.</td></tr>`;
    } else {
      accBody.innerHTML = s.account_breakdown.slice(0, 14).map(a => `
        <tr>
          <td class="nowrap"><span class="mono muted">${esc(a.account_code)}</span> ${esc(a.account_name)}</td>
          <td class="num">${won(a.count)}</td>
          <td class="num strong">${won(a.amount)}</td>
          <td><span class="bar"><i data-pct="${Math.max(2, Math.round(a.amount / maxAmount * 100))}"></i></span></td>
        </tr>`).join("");
    }
    $$("#account-table .bar > i").forEach(el => { el.style.width = el.getAttribute("data-pct") + "%"; });

    // severity distribution
    const totalSev = Math.max(1, s.finding_count);
    $("#sev-list").innerHTML = ["HIGH", "MEDIUM", "LOW"].map(sev => {
      const count = s.severity_counts[sev] || 0;
      const pct = Math.max(2, Math.round(count / totalSev * 100));
      return `<div class="sev-row">
        ${sevBadge(sev)}
        <span class="bar"><i class="${sev.toLowerCase()}" data-pct="${pct}"></i></span>
        <span class="num">${count}</span>
      </div>`;
    }).join("");
    $$("#sev-list .bar > i").forEach(el => { el.style.width = el.getAttribute("data-pct") + "%"; });

    // vendors
    const vBody = $("#vendor-table tbody");
    if (!s.top_vendors.length) {
      vBody.innerHTML = `<tr><td colspan="3" class="empty-cell">거래처 데이터가 없습니다.</td></tr>`;
    } else {
      vBody.innerHTML = s.top_vendors.map(v => `
        <tr><td>${esc(v.merchant)}</td><td class="num">${won(v.count)}</td><td class="num strong">${won(v.amount)}</td></tr>`).join("");
    }

    // HIGH issues
    const hBody = $("#high-table tbody");
    if (!state.highFindings.length) {
      hBody.innerHTML = `<tr><td colspan="6" class="empty-cell">HIGH 등급 이슈가 없습니다.</td></tr>`;
    } else {
      hBody.innerHTML = state.highFindings.slice(0, 8).map(f => `
        <tr class="clickable" data-finding="${esc(f.id)}">
          <td>${sevBadge(f.severity)}</td>
          <td class="mono nowrap">${esc(f.code)}</td>
          <td class="nowrap strong">${esc(f.title)}</td>
          <td class="wrap">${esc(f.reason)}</td>
          <td class="num">${(f.transaction_ids || []).length}</td>
          <td>${statusTag(f.status)}</td>
        </tr>`).join("");
    }
  }

  /* ---------------- tabs ---------------- */
  function showTab(tab) {
    state.tab = tab;
    $$(".tab").forEach(b => b.classList.toggle("active", b.dataset.tab === tab));
    $$(".view").forEach(v => v.classList.add("hidden"));
    const view = $(`#view-${tab}`);
    if (view) view.classList.remove("hidden");
    if (state.wsId) loadTab(tab).catch(err => toast(err.message));
  }

  async function loadTab(tab) {
    if (!state.wsId) return;
    if (tab === "overview") { renderOverview(); return; }
    if (tab === "ledger") await loadLedger();
    else if (tab === "findings") renderFindings();
    else if (tab === "recon") await loadRecon();
    else if (tab === "compliance") await loadCompliance();
    else if (tab === "rules") await loadRules();
    else if (tab === "log") await loadLog();
  }

  /* ---------------- ledger ---------------- */
  async function loadLedger() {
    const f = state.ledgerFilters;
    const params = new URLSearchParams();
    if (f.source) params.set("source", f.source);
    if (f.account) params.set("account", f.account);
    if (f.status) params.set("status", f.status);
    if (f.q) params.set("q", f.q);
    const data = await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/transactions?${params.toString()}`);
    state.ledgerRows = data.transactions || [];
    renderLedger();
  }

  function journalText(t) {
    const lines = t.journal || [];
    if (!lines.length) return "—";
    const d = lines.filter(l => l.side === "차변").map(l => `${l.account_code} ${l.account_name} ${won(l.amount)}`).join(" + ");
    const c = lines.filter(l => l.side === "대변").map(l => `${l.account_code} ${l.account_name} ${won(l.amount)}`).join(" + ");
    return `차) ${d || "—"} / 대) ${c || "—"}`;
  }

  function renderLedger() {
    const body = $("#ledger-table tbody");
    const rows = state.ledgerRows;
    $("#ledger-count").textContent = `${rows.length}건 표시`;
    if (!rows.length) {
      body.innerHTML = `<tr><td colspan="10" class="empty-cell">조건에 해당하는 거래가 없습니다.</td></tr>`;
      return;
    }
    body.innerHTML = rows.map(t => `
      <tr class="clickable" data-txn="${esc(t.id)}">
        <td class="mono nowrap">${esc(t.txn_date)}</td>
        <td class="mono nowrap">${esc(t.txn_time || "—")}</td>
        <td class="nowrap">${esc(SOURCE_LABEL[t.source] || t.source)}${t.direction === "in" ? ' <span class="badge neutral">입금</span>' : ""}</td>
        <td class="wrap"><span class="strong">${esc(t.merchant)}</span>${t.memo ? `<br><span class="muted">${esc(t.memo)}</span>` : ""}</td>
        <td class="num strong">${won(t.amount)}</td>
        <td class="nowrap">${t.account_code ? `<span class="mono muted">${esc(t.account_code)}</span> ${esc(t.account_name)}` : `<span class="muted">${esc(t.account_name || "—")}</span>`}</td>
        <td class="wrap mono col-journal">${esc(journalText(t))}</td>
        <td class="nowrap">${esc((state.meta.vat_labels || {})[t.vat_treatment] || "—")}</td>
        <td class="num">${Number(t.confidence || 0).toFixed(2)}</td>
        <td>${statusTag(t.review_status)}</td>
      </tr>`).join("");
  }

  /* ---------------- drawer ---------------- */
  function openDrawer(txn) {
    state.drawerTxn = txn;
    $("#drawer-code").textContent = `TRANSACTION · ${txn.id}`;
    $("#drawer-title").textContent = txn.merchant;
    const accountOptions = state.meta.accounts.map(a =>
      `<option value="${esc(a.code)}" ${a.code === txn.account_code ? "selected" : ""}>${esc(a.code)} ${esc(a.name)}</option>`).join("");
    const statusOptions = state.meta.review_statuses.map(s =>
      `<option value="${esc(s)}" ${s === txn.review_status ? "selected" : ""}>${esc(s)}</option>`).join("");
    const lines = txn.journal || [];
    const journalHtml = lines.length ? `
      <table class="journal-table">
        <thead><tr><th>구분</th><th>계정</th><th class="num">금액</th></tr></thead>
        <tbody>${lines.map(l => `
          <tr><td>${esc(l.side)}</td><td><span class="mono muted">${esc(l.account_code)}</span> ${esc(l.account_name)}</td><td class="num">${won(l.amount)}</td></tr>`).join("")}
        </tbody>
      </table>` : `<p class="muted">분개 제안이 없습니다.${txn.direction === "in" ? " (입금 거래는 분석 대상에서 제외)" : ""}</p>`;

    $("#drawer-body").innerHTML = `
      <div class="drawer-section">
        <dl class="kv">
          <dt>일자·시간</dt><dd class="mono">${esc(txn.txn_date)} ${esc(txn.txn_time || "")}</dd>
          <dt>출처</dt><dd>${esc(SOURCE_LABEL[txn.source] || txn.source)}${txn.direction === "in" ? " (입금)" : ""}</dd>
          <dt>금액</dt><dd class="strong">${won(txn.amount)}원</dd>
          <dt>사업자번호</dt><dd class="mono">${esc(txn.biz_no || "—")}</dd>
          <dt>승인번호</dt><dd class="mono">${esc(txn.approval_no || "—")}</dd>
          <dt>증빙번호</dt><dd class="mono">${esc(txn.evidence_no || "—")}${txn.evidence_type ? ` (${esc(txn.evidence_type)})` : ""}</dd>
          <dt>적요</dt><dd>${esc(txn.memo || "—")}</dd>
          <dt>부가세</dt><dd>${esc((state.meta.vat_labels || {})[txn.vat_treatment] || "—")} ${txn.vat_amount ? `(세액 ${won(txn.vat_amount)})` : ""}</dd>
          <dt>분류 근거</dt><dd>${esc(txn.class_reason || "—")} <span class="muted">(신뢰도 ${Number(txn.confidence || 0).toFixed(2)})</span></dd>
          <dt>원본 파일</dt><dd class="mono">${esc(txn.file_name || "—")} · ${txn.row_no || 0}행</dd>
        </dl>
      </div>
      <div class="drawer-section">
        <h3>분개 제안</h3>
        ${journalHtml}
      </div>
      <div class="drawer-section">
        <h3>검토 · 오버라이드</h3>
        <div class="form-row"><label for="dr-account">계정과목 (지정 시 이 거래처 전체에 적용)</label>
          <select id="dr-account" class="select">${accountOptions}</select></div>
        <div class="form-row"><label for="dr-status">검토 상태</label>
          <select id="dr-status" class="select">${statusOptions}</select></div>
        <div class="form-row"><label for="dr-memo">검토 메모</label>
          <textarea id="dr-memo" maxlength="500" placeholder="확인 내용·보완 요청 사항을 기록하세요.">${esc(txn.review_memo || "")}</textarea></div>
        <label class="checkbox-row"><input type="checkbox" id="dr-learn"> 거래처명을 키워드 규칙으로 학습(전체 워크스페이스 적용)</label>
        <div class="form-actions">
          <button class="btn btn-primary" type="button" id="dr-save">저장</button>
          <button class="btn" type="button" id="dr-draft">소명 요청 초안</button>
        </div>
        <div id="dr-draft-box" class="draft-box hidden"></div>
      </div>`;
    $("#drawer").classList.remove("hidden");
  }

  function closeDrawer() {
    $("#drawer").classList.add("hidden");
    state.drawerTxn = null;
  }

  async function saveDrawer() {
    const txn = state.drawerTxn;
    if (!txn) return;
    const account = $("#dr-account").value;
    const body = {
      review_status: $("#dr-status").value,
      review_memo: $("#dr-memo").value,
      learn_rule: $("#dr-learn").checked,
    };
    if (account && account !== txn.account_code) body.account_code = account;
    try {
      await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/transactions/${encodeURIComponent(txn.id)}`,
        { method: "PATCH", body });
      closeDrawer();
      toast("검토 내용을 저장했습니다.");
      await refreshAfterMutation();
    } catch (err) {
      toast(err.message);
    }
  }

  async function requestDraft(payload, boxEl) {
    try {
      const res = await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/llm/draft`, { method: "POST", body: payload });
      const label = res.mode === "llm" ? `LLM 초안 (${res.model})` : res.mode === "template_fallback"
        ? "기본 템플릿 초안 (LLM 호출 실패로 대체)" : "기본 템플릿 초안 (LLM 미설정)";
      if (boxEl) {
        boxEl.textContent = `[${label}]\n\n${res.draft}`;
        boxEl.classList.remove("hidden");
      } else {
        openModal("소명 요청 초안", `<p class="muted modal-note">${esc(label)}</p><div class="draft-box">${esc(res.draft)}</div>`);
      }
    } catch (err) {
      toast(err.message);
    }
  }

  /* ---------------- findings ---------------- */
  function renderFindings() {
    const f = state.findingFilters;
    const rows = state.allFindings.filter(x =>
      (!f.severity || x.severity === f.severity) && (!f.status || x.status === f.status));
    $("#findings-count").textContent = `${rows.length}건 표시 / 전체 ${state.allFindings.length}건`;
    const body = $("#findings-table tbody");
    if (!rows.length) {
      body.innerHTML = `<tr><td colspan="8" class="empty-cell">조건에 해당하는 이슈가 없습니다.</td></tr>`;
      return;
    }
    body.innerHTML = rows.map(x => {
      const statusOpts = state.meta.review_statuses.map(s =>
        `<option value="${esc(s)}" ${s === x.status ? "selected" : ""}>${esc(s)}</option>`).join("");
      return `<tr data-finding-row="${esc(x.id)}">
        <td>${sevBadge(x.severity)}</td>
        <td class="mono nowrap">${esc(x.code)}</td>
        <td class="wrap strong">${esc(x.title)}<div class="muted mono finding-id">${esc(x.id)}</div></td>
        <td class="wrap">${esc(x.reason)}</td>
        <td class="wrap">${esc(x.recommendation)}</td>
        <td><select class="select f-status" data-id="${esc(x.id)}" aria-label="검토 상태">${statusOpts}</select></td>
        <td><input class="input memo-input f-memo" data-id="${esc(x.id)}" type="text" maxlength="500" value="${esc(x.memo || "")}" placeholder="메모" aria-label="검토 메모"></td>
        <td><div class="finding-actions">
          <button class="btn btn-xs f-save" type="button" data-id="${esc(x.id)}">저장</button>
          <button class="btn btn-xs f-draft" type="button" data-id="${esc(x.id)}">초안</button>
        </div></td>
      </tr>`;
    }).join("");
  }

  async function saveFinding(id) {
    const row = $(`tr[data-finding-row="${CSS.escape(id)}"]`);
    if (!row) return;
    const status = $(".f-status", row).value;
    const memo = $(".f-memo", row).value;
    try {
      const res = await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/findings/${encodeURIComponent(id)}`,
        { method: "PATCH", body: { status, memo } });
      const idx = state.allFindings.findIndex(x => x.id === id);
      if (idx >= 0) state.allFindings[idx] = res.finding;
      state.highFindings = state.allFindings.filter(x => x.severity === "HIGH");
      state.summary = res.summary;
      updateCounts();
      renderOverview();
      renderFindings();
      toast("이슈 검토 상태를 저장했습니다.");
    } catch (err) {
      toast(err.message);
    }
  }

  /* ---------------- recon ---------------- */
  async function loadRecon() {
    const data = await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/reconciliations`);
    state.recons = data.reconciliations || [];
    renderRecon();
  }

  function renderRecon() {
    const counts = {};
    state.recons.forEach(r => { counts[r.status] = (counts[r.status] || 0) + 1; });
    const order = ["MATCHED", "AMT_DIFF", "DATE_DIFF", "UNPAID", "NO_PROOF", "CARD_ONLY", "CARD_SETTLEMENT_DIFF", "REVIEW"];
    $("#recon-chips").innerHTML = order.filter(k => counts[k]).map(k =>
      `<span class="chip ${k === "AMT_DIFF" || k === "NO_PROOF" ? "chip-high" : (k === "DATE_DIFF" || k === "UNPAID" ? "chip-medium" : "")}">${esc(k)}<b>${counts[k]}</b></span>`
    ).join("") || `<span class="chip">대조 레코드 없음</span>`;
    const body = $("#recon-table tbody");
    if (!state.recons.length) {
      body.innerHTML = `<tr><td colspan="6" class="empty-cell">대조 결과가 없습니다.</td></tr>`;
      return;
    }
    body.innerHTML = state.recons.map(r => `
      <tr>
        <td class="nowrap">${esc(RECON_LABEL[r.match_type] || r.match_type)}</td>
        <td class="nowrap"><span class="badge ${RECON_BADGE[r.status] || "neutral"}">${esc(r.status)}</span></td>
        <td class="wrap">${esc(r.detail)}</td>
        <td class="num">${signed(r.amount_diff)}</td>
        <td class="num">${r.date_diff ? r.date_diff + "일" : "—"}</td>
        <td class="num">${r.score || "—"}</td>
      </tr>`).join("");
  }

  /* ---------------- compliance ---------------- */
  async function loadCompliance() {
    const data = await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/compliance`);
    state.compliance = data;
    renderCompliance();
  }

  function renderCompliance() {
    const c = state.compliance;
    if (!c) return;
    const s = c.summary;
    const checklistDone = c.checklist.filter(x => x.status === "완료").length;
    $("#cp-kpis").innerHTML = `
      <div class="kpi"><div class="kpi-l">부가세 공제 후보</div><div class="kpi-v">${won(s.vat_deduct_count)}</div><div class="kpi-s">세액 ${won(s.vat_deduct_amount)}원</div></div>
      <div class="kpi"><div class="kpi-l">부가세 불공제 후보</div><div class="kpi-v kpi-high">${won(s.vat_non_deduct_count)}</div><div class="kpi-s">세액 ${won(s.vat_non_deduct_amount)}원</div></div>
      <div class="kpi"><div class="kpi-l">원천세 대상 후보</div><div class="kpi-v">${won(s.withholding_count)}</div><div class="kpi-s">예상 세액 ${won(s.withholding_estimated_tax)}원</div></div>
      <div class="kpi"><div class="kpi-l">체크리스트 완료</div><div class="kpi-v">${checklistDone} / ${c.checklist.length}</div><div class="kpi-s">상태·메모 저장됨</div></div>`;

    const list = $("#checklist-list");
    list.innerHTML = c.checklist.map(item => {
      const opts = state.meta.checklist_statuses.map(st =>
        `<option value="${esc(st)}" ${st === item.status ? "selected" : ""}>${esc(st)}</option>`).join("");
      return `<div class="check-item" data-check="${esc(item.code)}">
        <div class="check-code">${esc(item.code)}</div>
        <div class="check-cat">${esc(item.category)}</div>
        <div class="check-main">
          <div class="check-title">${esc(item.title)}</div>
          <div class="check-detail">${esc(item.detail)}</div>
          <div class="check-controls">
            <select class="select ck-status" aria-label="체크리스트 상태">${opts}</select>
            <input class="input ck-memo" type="text" maxlength="500" value="${esc(item.memo || "")}" placeholder="검토 메모" aria-label="체크리스트 메모">
            <button class="btn btn-xs ck-save" type="button">저장</button>
          </div>
        </div>
      </div>`;
    }).join("");

    $("#vat-count").textContent = `${c.vat_candidates.length}건`;
    const vatBody = $("#vat-table tbody");
    vatBody.innerHTML = c.vat_candidates.length ? c.vat_candidates.map(v => `
      <tr>
        <td class="mono nowrap">${esc(v.txn_date)}</td>
        <td>${esc(v.merchant)}</td>
        <td class="nowrap"><span class="mono muted">${esc(v.account_code)}</span> ${esc(v.account_name)}</td>
        <td class="num">${won(v.amount)}</td>
        <td class="num">${won(v.vat_amount)}</td>
        <td class="nowrap"><span class="badge ${VAT_BADGE[v.treatment] || "neutral"}">${esc(v.treatment_label)}</span></td>
        <td class="wrap">${esc(v.note)}</td>
      </tr>`).join("") : `<tr><td colspan="7" class="empty-cell">부가세 후보가 없습니다.</td></tr>`;

    $("#wht-count").textContent = `${c.withholding_candidates.length}건`;
    const whtBody = $("#wht-table tbody");
    whtBody.innerHTML = c.withholding_candidates.length ? c.withholding_candidates.map(w => `
      <tr>
        <td class="mono nowrap">${esc(w.txn_date)}</td>
        <td>${esc(w.merchant)}</td>
        <td class="nowrap">${esc(w.income_type)}</td>
        <td class="nowrap mono">${esc(w.rate_label)}</td>
        <td class="num">${won(w.base_amount)}</td>
        <td class="num strong">${w.estimated_tax === null ? "—" : won(w.estimated_tax)}</td>
        <td class="wrap">${esc(w.note)}</td>
      </tr>`).join("") : `<tr><td colspan="7" class="empty-cell">원천세 후보가 없습니다.</td></tr>`;
    $("#cp-disclaimer").textContent = c.disclaimer || "";
  }

  async function saveChecklist(code) {
    const row = $(`.check-item[data-check="${CSS.escape(code)}"]`);
    if (!row) return;
    try {
      await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/checklist/${encodeURIComponent(code)}`,
        { method: "PATCH", body: { status: $(".ck-status", row).value, memo: $(".ck-memo", row).value } });
      toast("체크리스트 항목을 저장했습니다.");
      await loadCompliance();
    } catch (err) {
      toast(err.message);
    }
  }

  /* ---------------- rules ---------------- */
  async function loadRules() {
    const [rulesResp, ovResp] = await Promise.all([
      api("/api/rules"),
      api(`/api/workspaces/${encodeURIComponent(state.wsId)}/overrides`),
    ]);
    state.rules = rulesResp.rules || [];
    state.overrides = ovResp.overrides || [];
    renderRules();
  }

  function renderRules() {
    $("#rules-count").textContent = `${state.rules.length}개 규칙`;
    const body = $("#rules-table tbody");
    body.innerHTML = state.rules.map(r => `
      <tr data-rule-row="${esc(r.id)}">
        <td class="mono nowrap">${esc(r.id)}</td>
        <td class="nowrap"><span class="mono muted">${esc(r.account_code)}</span> ${esc(r.account_name)}</td>
        <td class="wrap">${esc((r.keywords || []).join(", "))}</td>
        <td class="wrap muted">${esc((r.excludes || []).join(", ") || "—")}</td>
        <td class="num">${r.priority}</td>
        <td class="nowrap"><span class="badge ${r.source === "user" ? "ok" : "neutral"}">${esc(r.source)}</span></td>
        <td><input type="checkbox" class="rule-active" data-id="${esc(r.id)}" ${r.active ? "checked" : ""} aria-label="규칙 활성화"></td>
        <td>${r.source === "user" ? `<button class="btn btn-xs rule-delete" type="button" data-id="${esc(r.id)}">삭제</button>` : `<span class="muted">—</span>`}</td>
      </tr>`).join("");

    const ovBody = $("#overrides-table tbody");
    if (!state.overrides.length) {
      ovBody.innerHTML = `<tr><td colspan="4" class="empty-cell">지정된 오버라이드가 없습니다. 분개장에서 계정과목을 지정하면 여기에 저장됩니다.</td></tr>`;
    } else {
      ovBody.innerHTML = state.overrides.map(o => `
        <tr>
          <td class="mono">${esc(o.merchant_key)}</td>
          <td><span class="mono muted">${esc(o.account_code)}</span> ${esc(o.account_name)}</td>
          <td class="mono nowrap">${esc(o.created_at)}</td>
          <td><button class="btn btn-xs override-delete" type="button" data-key="${esc(o.merchant_key)}">삭제</button></td>
        </tr>`).join("");
    }
  }

  async function addRule(evt) {
    evt.preventDefault();
    const body = {
      account_code: $("#rule-account").value,
      keywords: $("#rule-keywords").value,
      excludes: $("#rule-excludes").value,
      priority: Number($("#rule-priority").value || 60),
    };
    try {
      await api("/api/rules", { method: "POST", body });
      $("#rule-keywords").value = "";
      $("#rule-excludes").value = "";
      toast("규칙을 추가하고 전체 워크스페이스를 재분류했습니다.");
      await loadWorkspaceData();
      await loadRules();
    } catch (err) {
      toast(err.message);
    }
  }

  async function toggleRuleActive(id, active) {
    try {
      await api(`/api/rules/${encodeURIComponent(id)}`, { method: "PATCH", body: { active } });
      await loadWorkspaceData();
      await loadRules();
      toast("규칙 상태를 변경했습니다.");
    } catch (err) {
      toast(err.message);
    }
  }

  async function deleteRule(id) {
    if (!window.confirm("이 규칙을 삭제할까요? 전체 워크스페이스가 재분류됩니다.")) return;
    try {
      await api(`/api/rules/${encodeURIComponent(id)}`, { method: "DELETE" });
      await loadWorkspaceData();
      await loadRules();
      toast("규칙을 삭제했습니다.");
    } catch (err) {
      toast(err.message);
    }
  }

  async function deleteOverride(key) {
    try {
      await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/overrides/${encodeURIComponent(key)}`, { method: "DELETE" });
      await loadWorkspaceData();
      await loadRules();
      toast("오버라이드를 삭제하고 재분류했습니다.");
    } catch (err) {
      toast(err.message);
    }
  }

  /* ---------------- log ---------------- */
  async function loadLog() {
    const data = await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/audit-log`);
    state.log = data.log || [];
    const body = $("#log-table tbody");
    body.innerHTML = state.log.length ? state.log.map(row => `
      <tr>
        <td class="mono nowrap">${esc(row.ts)}</td>
        <td class="nowrap">${esc(row.actor)}</td>
        <td class="mono nowrap">${esc(row.action)}</td>
        <td class="wrap">${esc(row.detail)}</td>
      </tr>`).join("") : `<tr><td colspan="4" class="empty-cell">기록이 없습니다.</td></tr>`;
  }

  /* ---------------- modal ---------------- */
  function openModal(title, html) {
    $("#modal-title").textContent = title;
    $("#modal-body").innerHTML = html;
    $("#modal").classList.remove("hidden");
  }
  function closeModal() {
    $("#modal").classList.add("hidden");
    $("#modal-body").innerHTML = "";
  }

  function openUploadModal() {
    const sources = state.meta.sources || [];
    const rows = sources.map(s => `
      <div class="upload-row" data-source="${esc(s.key)}">
        <label class="strong">${esc(s.label)}</label>
        <input type="file" accept=".csv,.txt,.xlsx" data-file="${esc(s.key)}" aria-label="${esc(s.label)} 파일 선택">
        <button class="btn upload-btn" type="button" data-source="${esc(s.key)}">업로드</button>
      </div>`).join("");
    openModal("데이터 업로드", `
      <p class="muted modal-note">CSV(UTF-8/CP949, 쉼표·탭 구분)와 XLSX를 지원합니다. 한글 헤더 변형을 자동 인식하며, 같은 파일을 다시 올리면 중복은 건너뜁니다. 최대 ${state.meta.max_upload_mb}MB.</p>
      <div class="upload-grid">${rows}</div>
      <div id="upload-result" class="upload-result hidden"></div>`);
  }

  function openNewWorkspaceModal() {
    openModal("새 워크스페이스", `
      <div class="form-row"><label for="new-ws-name">워크스페이스 이름</label>
        <input id="new-ws-name" class="input" type="text" maxlength="120" placeholder="예: 2026년 11월 법인카드/통장 마감"></div>
      <div class="form-actions"><button id="new-ws-create" class="btn btn-primary" type="button">만들기</button></div>
      <p class="fineprint">빈 워크스페이스가 생성됩니다. 이어서 파일을 업로드하세요.</p>`);
  }

  async function createWorkspace() {
    const name = ($("#new-ws-name").value || "").trim();
    if (!name) { toast("워크스페이스 이름을 입력하세요."); return; }
    try {
      const res = await api("/api/workspaces", { method: "POST", body: { name } });
      await refreshWorkspaces();
      closeModal();
      await selectWorkspace(res.workspace.id);
      toast("워크스페이스를 만들었습니다. 데이터를 업로드하세요.");
      openUploadModal();
    } catch (err) {
      toast(err.message);
    }
  }

  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => {
        const result = String(reader.result || "");
        resolve(result.includes(",") ? result.split(",")[1] : result);
      };
      reader.onerror = () => reject(new Error("파일을 읽을 수 없습니다."));
      reader.readAsDataURL(file);
    });
  }

  async function uploadFile(source) {
    const input = $(`input[data-file="${source}"]`);
    const file = input && input.files && input.files[0];
    if (!file) { toast("업로드할 파일을 선택하세요."); return; }
    if (!state.wsId) { toast("먼저 워크스페이스를 만드세요."); return; }
    const btn = $(`.upload-btn[data-source="${source}"]`);
    btn.disabled = true;
    try {
      const content_base64 = await fileToBase64(file);
      const res = await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/upload`, {
        method: "POST",
        body: { source, filename: file.name, content_base64 },
      });
      const rep = res.report || {};
      const box = $("#upload-result");
      box.classList.remove("hidden");
      box.innerHTML = `<strong>${esc(file.name)}</strong> 처리 완료 — 인식 ${rep.parsed || 0}건 · 신규 ${res.inserted || 0}건 · 중복 건너뜀 ${res.duplicates || 0}건 · 오류 건너뜀 ${rep.skipped || 0}건
        <div class="muted upload-meta">인코딩 ${esc(rep.encoding || "-")} · 구분자 ${esc(delimLabel(rep.delimiter))} · 인식 열: ${esc((rep.detected_fields || []).join(", "))}</div>
        ${(rep.warnings || []).length ? `<ul>${rep.warnings.slice(0, 8).map(w => `<li>${esc(w)}</li>`).join("")}</ul>` : ""}`;
      await refreshWorkspaces();
      await loadWorkspaceData();
      toast("업로드가 완료되었습니다.");
    } catch (err) {
      toast(err.message);
    } finally {
      btn.disabled = false;
    }
  }

  async function loadDemo() {
    const btn = $("#btn-load-demo");
    btn.disabled = true;
    try {
      const res = await api("/api/demo/load", { method: "POST" });
      await refreshWorkspaces();
      await selectWorkspace(res.workspace.id);
      toast(res.created ? "샘플(가상) 데이터를 불러왔습니다." : "기존 샘플 워크스페이스를 열었습니다.");
    } catch (err) {
      toast(err.message);
    } finally {
      btn.disabled = false;
    }
  }

  async function reclassify() {
    if (!state.wsId) return;
    try {
      const res = await api(`/api/workspaces/${encodeURIComponent(state.wsId)}/reclassify`, { method: "POST" });
      toast(`${res.reclassified}건을 재분류했습니다. 이슈 ${res.findings}건 · 대조 ${res.reconciliations}건`);
      await refreshAfterMutation();
    } catch (err) {
      toast(err.message);
    }
  }

  /* ---------------- events ---------------- */
  function bindEvents() {
    $("#theme-toggle").addEventListener("click", () => {
      const cur = document.documentElement.getAttribute("data-theme");
      setTheme(cur === "dark" ? "light" : "dark");
    });
    $("#workspace-select").addEventListener("change", e => {
      selectWorkspace(e.target.value).catch(err => toast(err.message));
    });
    $("#btn-load-demo").addEventListener("click", loadDemo);
    $("#btn-empty-demo").addEventListener("click", loadDemo);
    $("#btn-empty-new").addEventListener("click", openNewWorkspaceModal);
    $("#btn-upload-open").addEventListener("click", openUploadModal);
    $("#btn-overview-upload").addEventListener("click", openUploadModal);
    $("#btn-reclassify").addEventListener("click", reclassify);
    $("#btn-goto-findings").addEventListener("click", () => showTab("findings"));

    $("#tabs").addEventListener("click", e => {
      const btn = e.target.closest(".tab");
      if (btn) showTab(btn.dataset.tab);
    });

    $("#high-table").addEventListener("click", e => {
      const tr = e.target.closest("tr[data-finding]");
      if (tr) showTab("findings");
    });

    // ledger
    $("#flt-source").addEventListener("change", e => { state.ledgerFilters.source = e.target.value; loadLedger().catch(err => toast(err.message)); });
    $("#flt-account").addEventListener("change", e => { state.ledgerFilters.account = e.target.value; loadLedger().catch(err => toast(err.message)); });
    $("#flt-status").addEventListener("change", e => { state.ledgerFilters.status = e.target.value; loadLedger().catch(err => toast(err.message)); });
    $("#flt-q").addEventListener("input", e => {
      const val = e.target.value.trim();
      if (state.searchTimer) clearTimeout(state.searchTimer);
      state.searchTimer = setTimeout(() => {
        state.ledgerFilters.q = val;
        loadLedger().catch(err => toast(err.message));
      }, 220);
    });
    $("#ledger-table").addEventListener("click", e => {
      const tr = e.target.closest("tr[data-txn]");
      if (!tr) return;
      const txn = state.ledgerRows.find(t => t.id === tr.dataset.txn);
      if (txn) openDrawer(txn);
    });

    // drawer
    $("#drawer-close").addEventListener("click", closeDrawer);
    $("#drawer-body").addEventListener("click", e => {
      if (e.target.id === "dr-save") saveDrawer();
      if (e.target.id === "dr-draft" && state.drawerTxn) {
        requestDraft({ txn_id: state.drawerTxn.id }, $("#dr-draft-box"));
      }
    });

    // findings
    $("#sev-filter").addEventListener("click", e => {
      const btn = e.target.closest(".seg-btn");
      if (!btn) return;
      state.findingFilters.severity = btn.dataset.sev;
      $$("#sev-filter .seg-btn").forEach(b => b.classList.toggle("active", b === btn));
      renderFindings();
    });
    $("#flt-finding-status").addEventListener("change", e => {
      state.findingFilters.status = e.target.value;
      renderFindings();
    });
    $("#findings-table").addEventListener("click", e => {
      const saveBtn = e.target.closest(".f-save");
      if (saveBtn) { saveFinding(saveBtn.dataset.id); return; }
      const draftBtn = e.target.closest(".f-draft");
      if (draftBtn) {
        const f = state.allFindings.find(x => x.id === draftBtn.dataset.id);
        requestDraft({ finding_id: draftBtn.dataset.id }, null).then(() => {
          if (f) { /* modal already opened by requestDraft */ }
        });
      }
    });

    // compliance checklist
    $("#checklist-list").addEventListener("click", e => {
      const btn = e.target.closest(".ck-save");
      if (!btn) return;
      const item = btn.closest(".check-item");
      if (item) saveChecklist(item.dataset.check);
    });

    // rules
    $("#rule-form").addEventListener("submit", addRule);
    $("#rules-table").addEventListener("change", e => {
      if (e.target.classList.contains("rule-active")) {
        toggleRuleActive(e.target.dataset.id, e.target.checked);
      }
    });
    $("#rules-table").addEventListener("click", e => {
      const del = e.target.closest(".rule-delete");
      if (del) deleteRule(del.dataset.id);
    });
    $("#overrides-table").addEventListener("click", e => {
      const del = e.target.closest(".override-delete");
      if (del) deleteOverride(del.dataset.key);
    });

    // modal
    $("#modal-close").addEventListener("click", closeModal);
    $("#modal").addEventListener("click", e => { if (e.target.id === "modal") closeModal(); });
    $("#modal-body").addEventListener("click", e => {
      const up = e.target.closest(".upload-btn");
      if (up) { uploadFile(up.dataset.source); return; }
      if (e.target.id === "new-ws-create") createWorkspace();
    });

    document.addEventListener("keydown", e => {
      if (e.key === "Escape") {
        if (!$("#modal").classList.contains("hidden")) closeModal();
        else if (!$("#drawer").classList.contains("hidden")) closeDrawer();
      }
    });
  }

  /* ---------------- boot ---------------- */
  async function init() {
    bindEvents();
    setTheme(localStorage.getItem("lg-theme") || "dark");
    try {
      state.meta = await api("/api/meta");
      populateStaticSelects();
      $("#ov-disclaimer").textContent = state.meta.disclaimer;
      $("#cp-disclaimer").textContent = state.meta.disclaimer;
      await refreshWorkspaces();
      const saved = localStorage.getItem("lg-ws");
      const ws = state.workspaces.find(w => w.id === saved) || state.workspaces[0];
      if (ws) await selectWorkspace(ws.id);
      else showEmpty();
    } catch (err) {
      toast("초기화 실패: " + err.message);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
