"use strict";

(() => {
  const TABS = ["overview", "forecast", "optimize", "abcxyz", "po", "import", "audit"];
  const state = {
    meta: null,
    overview: null,
    forecast: null,
    selectedForecastSku: null,
    optimize: null,
    alerts: [],
    abcxyz: null,
    pos: [],
    poDetail: null,
    audit: [],
    activeTab: "overview",
    loaded: {}
  };

  let toastTimer = null;
  let confirmResolve = null;
  let confirmEscHandler = null;

  const DEFAULT_OPTIMIZE_PARAMS = {
    service_level: 0.95,
    review_period_days: 7,
    horizon_days: 14,
    target_days: 60,
    holding_rate: 0.2,
    order_cost: 50000
  };

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function clear(node) {
    while (node.firstChild) node.removeChild(node.firstChild);
  }

  function makeTableRow(cells, opts = {}) {
    const row = document.createElement("tr");
    if (opts.className) row.className = opts.className;
    if (opts.dataset) {
      Object.entries(opts.dataset).forEach(([key, value]) => {
        row.dataset[key] = String(value);
      });
    }
    cells.forEach((cell) => {
      const td = document.createElement("td");
      if (cell instanceof Node) {
        td.appendChild(cell);
      } else if (cell && typeof cell === "object" && !Array.isArray(cell)) {
        if (cell.className) td.className = cell.className;
        td.textContent = cell.text == null ? "" : String(cell.text);
      } else {
        td.textContent = cell == null ? "" : String(cell);
      }
      row.appendChild(td);
    });
    return row;
  }

  function badge(risk) {
    const value = risk == null ? "" : String(risk);
    const normalized = value.toLowerCase();
    const allowed = new Set(["critical", "high", "medium", "overstock", "low", "ok"]);
    const node = el("span", `badge badge-${allowed.has(normalized) ? normalized : "low"}`, value);
    return node;
  }

  function fmtKRW(value) {
    const number = Number(value);
    if (!Number.isFinite(number)) return "-";
    return `${Math.round(number).toLocaleString("ko-KR")}원`;
  }

  function fmtNum(value, digits = 0) {
    const number = Number(value);
    if (!Number.isFinite(number)) return "-";
    return number.toLocaleString("ko-KR", {
      minimumFractionDigits: digits,
      maximumFractionDigits: digits
    });
  }

  function fmtPct(value, digits = 1) {
    if (value === null || value === undefined) return "-";
    const number = Number(value);
    if (!Number.isFinite(number)) return "-";
    return `${number.toFixed(digits)}%`;
  }

  function fmtQty(value) {
    return value === null || value === undefined ? "-" : fmtNum(value);
  }

  function toast(message, kind = "info") {
    const node = document.getElementById("toast");
    if (!node) return;
    node.textContent = message == null ? "" : String(message);
    node.hidden = false;
    node.classList.toggle("is-error", kind === "error");
    if (toastTimer !== null) window.clearTimeout(toastTimer);
    toastTimer = window.setTimeout(() => {
      node.hidden = true;
      toastTimer = null;
    }, 3000);
  }

  async function api(path, options = {}) {
    const method = options.method || "GET";
    const headers = Object.assign({}, options.headers || {});
    let body = options.body;

    if (body !== undefined && body !== null) {
      const isBinary =
        body instanceof ArrayBuffer ||
        body instanceof Uint8Array ||
        (typeof ArrayBuffer !== "undefined" && ArrayBuffer.isView(body));

      if (!isBinary && typeof body !== "string") {
        body = JSON.stringify(body);
        if (!headers["Content-Type"]) headers["Content-Type"] = "application/json";
      }
    }

    const response = await fetch(path, {
      method,
      headers,
      body,
      cache: "no-store"
    });

    if (options.rawText) {
      const text = await response.text();
      if (!response.ok) {
        let message = "요청에 실패했습니다.";
        try {
          const payload = JSON.parse(text);
          if (payload && payload.message) message = payload.message;
        } catch (_) {
          message = "요청에 실패했습니다.";
        }
        throw new Error(message);
      }
      return text;
    }

    let payload;
    try {
      payload = await response.json();
    } catch (_) {
      payload = { error: "bad_response" };
    }

    if (!response.ok) {
      throw new Error(
        payload && payload.message ? String(payload.message) : "요청에 실패했습니다."
      );
    }
    return payload;
  }

  function confirmDialog(message) {
    const modal = document.getElementById("confirm-modal");
    const messageNode = document.getElementById("confirm-message");
    const okButton = document.getElementById("btn-confirm-ok");
    const cancelButton = document.getElementById("btn-confirm-cancel");

    if (!modal || !messageNode || !okButton || !cancelButton) {
      return Promise.resolve(false);
    }

    if (confirmResolve) confirmResolve(false);
    messageNode.textContent = String(message);
    modal.hidden = false;

    return new Promise((resolve) => {
      confirmResolve = resolve;

      const finish = (answer) => {
        if (!confirmResolve) return;
        const done = confirmResolve;
        confirmResolve = null;
        modal.hidden = true;
        okButton.removeEventListener("click", onOk);
        cancelButton.removeEventListener("click", onCancel);
        if (confirmEscHandler) {
          document.removeEventListener("keydown", confirmEscHandler);
          confirmEscHandler = null;
        }
        done(answer);
      };

      const onOk = () => finish(true);
      const onCancel = () => finish(false);
      confirmEscHandler = (event) => {
        if (event.key === "Escape") finish(false);
      };

      okButton.addEventListener("click", onOk);
      cancelButton.addEventListener("click", onCancel);
      document.addEventListener("keydown", confirmEscHandler);
    });
  }

  function applyTheme(theme) {
    const selected = theme === "light" ? "light" : "dark";
    document.documentElement.dataset.theme = selected;
    const button = document.getElementById("theme-toggle");
    if (button) {
      button.textContent = selected === "dark" ? "라이트 모드" : "다크 모드";
    }
  }

  function setChipList(container, labels) {
    if (!container) return;
    clear(container);
    labels.forEach((label) => {
      container.appendChild(el("span", "chip", label));
    });
  }

  function setKpi(id, value, sub) {
    const root = document.getElementById(id);
    if (!root) return;
    const valueNode = root.querySelector(".kpi-value");
    const subNode = root.querySelector(".kpi-sub");
    if (valueNode) valueNode.textContent = String(value);
    if (subNode) subNode.textContent = String(sub);
  }

  function showTab(tab) {
    if (!TABS.includes(tab)) return;
    TABS.forEach((name) => {
      const panel = document.getElementById(`tab-${name}`);
      if (panel) panel.hidden = name !== tab;
    });

    const nav = document.getElementById("nav-tabs");
    if (nav) {
      nav.querySelectorAll("button[data-tab]").forEach((button) => {
        const active = button.dataset.tab === tab;
        button.classList.toggle("active", active);
        button.setAttribute("aria-selected", active ? "true" : "false");
      });
    }

    state.activeTab = tab;
    if (tab === "overview") {
      loadOverview();
    } else if (tab === "forecast") {
      if (state.forecast) renderForecast();
      else loadForecast();
    } else if (tab === "optimize") {
      if (state.optimize) {
        renderOptimize();
        loadAlerts();
      } else {
        loadOptimize();
      }
    } else if (tab === "abcxyz") {
      loadAbcXyz();
    } else if (tab === "po") {
      loadPos();
    } else if (tab === "audit") {
      loadAudit();
    }
  }

  async function refreshMeta() {
    state.meta = await api("/api/meta");
    const today = document.getElementById("today-label");
    if (today) today.textContent = `기준일 ${state.meta.today || ""}`;
    return state.meta;
  }

  async function enterApp() {
    const empty = document.getElementById("empty-state");
    const view = document.getElementById("view");
    if (empty) empty.hidden = true;
    if (view) view.hidden = false;
    state.loaded = {};
    showTab("overview");
  }

  async function reloadMetaAndEnter() {
    await refreshMeta();
    await enterApp();
  }

  async function loadOverview() {
    if (!document.getElementById("view") || document.getElementById("view").hidden) return;
    try {
      state.overview = await api("/api/overview");
      state.loaded.overview = true;
      renderOverview();
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  function renderOverview() {
    const overview = state.overview;
    if (!overview) return;
    const summary = overview.summary || {};
    const params = overview.params || {};

    setKpi("kpi-skus", `${summary.sku_count || 0}개`, "활성 SKU");
    setKpi(
      "kpi-stockout",
      `${(summary.critical_count || 0) + (summary.high_count || 0)}개`,
      `CRITICAL ${summary.critical_count || 0} · HIGH ${summary.high_count || 0}`
    );
    setKpi(
      "kpi-inventory-value",
      fmtKRW(summary.total_inventory_value),
      `과잉 SKU ${summary.overstock_sku_count || 0}개`
    );
    setKpi(
      "kpi-overstock",
      fmtKRW(summary.total_overstock_value),
      `목표 보유일 ${params.target_days == null ? 60 : params.target_days}일 초과`
    );
    setKpi(
      "kpi-order-value",
      fmtKRW(summary.suggested_order_value),
      `발주 제안 ${summary.needs_order_count || 0}건`
    );
    setKpi("kpi-avg-mape", fmtPct(summary.avg_mape), "수요예측 90일 기준");

    const tbody = document.getElementById("overview-risk-tbody");
    if (tbody) {
      clear(tbody);
      const rows = Array.isArray(overview.top_rows) ? overview.top_rows : [];
      if (!rows.length) {
        const row = document.createElement("tr");
        const cell = el("td", "table-empty", "표시할 위험 SKU가 없습니다.");
        cell.colSpan = 7;
        row.appendChild(cell);
        tbody.appendChild(row);
      } else {
        rows.forEach((item) => {
          tbody.appendChild(
            makeTableRow([
              item.sku_code,
              item.name,
              badge(item.risk),
              fmtNum(item.on_hand),
              fmtNum(item.avg_daily, 1),
              item.stockout_day != null ? `D-${item.stockout_day}` : "-",
              item.needs_order ? fmtNum(item.suggested_qty) : "-"
            ])
          );
        });
      }
    }

    const alerts = document.getElementById("overview-alerts");
    if (alerts) {
      clear(alerts);
      const items = Array.isArray(overview.top_alerts) ? overview.top_alerts : [];
      if (!items.length) {
        alerts.appendChild(el("li", "alert-item muted", "표시할 경보가 없습니다."));
      } else {
        items.forEach((item) => {
          const li = el("li", "alert-item");
          li.appendChild(badge(item.severity));
          const main = el("div", "alert-main");
          main.appendChild(el("div", "alert-message", item.message || ""));
          main.appendChild(el("div", "alert-meta", item.sku_code || ""));
          li.appendChild(main);
          alerts.appendChild(li);
        });
      }
    }

    const bars = document.getElementById("overview-abc-bars");
    if (bars) {
      clear(bars);
      const counts = overview.abc_counts || {};
      const total = (counts.A || 0) + (counts.B || 0) + (counts.C || 0);
      ["A", "B", "C"].forEach((group) => {
        const count = Number(counts[group]) || 0;
        const share = total > 0 ? Math.round((count / total) * 100) : 0;
        const row = el("div", "bar-row");
        row.appendChild(el("span", "bar-label", `${group} 등급`));
        const track = el("div", "bar-track");
        const fill = el("div", "bar-fill");
        fill.style.width = `${count === 0 ? 0 : Math.max(4, share)}%`;
        track.appendChild(fill);
        row.appendChild(track);
        row.appendChild(el("span", "bar-value", `${count}개 · ${share}%`));
        bars.appendChild(row);
      });
    }
  }

  async function loadForecast() {
    const horizon = document.getElementById("select-horizon");
    const method = document.getElementById("select-method");
    const query = new URLSearchParams({
      horizon: horizon ? horizon.value : "14",
      method: method ? method.value : "auto"
    });

    try {
      state.forecast = await api(`/api/forecast?${query.toString()}`);
      state.loaded.forecast = true;
      renderForecast();
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  function renderForecast() {
    const data = state.forecast;
    if (!data) return;
    const summary = data.summary || {};
    const methodCounts = summary.method_counts || {};
    const chips = [
      `SKU ${summary.sku_count || 0}개`,
      `평균 MAPE ${fmtPct(summary.avg_mape)}`
    ];
    Object.entries(methodCounts).forEach(([method, count]) => {
      chips.push(`${method} ${count}`);
    });
    setChipList(document.getElementById("forecast-summary"), chips);

    const tbody = document.getElementById("forecast-tbody");
    if (!tbody) return;
    clear(tbody);

    const items = Array.isArray(data.items) ? data.items : [];
    if (!items.length) {
      const row = document.createElement("tr");
      const cell = el("td", "table-empty", "예측 데이터가 없습니다.");
      cell.colSpan = 8;
      row.appendChild(cell);
      tbody.appendChild(row);
      const title = document.getElementById("forecast-detail-title");
      const meta = document.getElementById("forecast-detail-meta");
      if (title) title.textContent = "SKU를 선택하세요";
      if (meta) meta.textContent = "";
      clear(document.getElementById("forecast-chart"));
      return;
    }

    items.forEach((item) => {
      const button = el("button", "btn btn-ghost btn-sm btn-forecast-detail", "보기");
      button.type = "button";
      button.dataset.skuId = String(item.sku_id);
      const row = makeTableRow([
        item.sku_code,
        item.name,
        item.method,
        fmtNum(item.avg_daily, 1),
        fmtNum(item.forecast_total, 1),
        fmtNum(item.sigma, 2),
        fmtPct(item.mape),
        button
      ], { dataset: { skuId: item.sku_id } });
      if (String(state.selectedForecastSku) === String(item.sku_id)) {
        row.classList.add("is-selected");
      }
      tbody.appendChild(row);
    });

    if (state.selectedForecastSku != null) {
      const selected = items.find(
        (item) => String(item.sku_id) === String(state.selectedForecastSku)
      );
      if (selected) {
        markSelectedForecastRow(selected.sku_id);
        renderForecastDetail(selected);
        return;
      }
    }
    selectForecast(items[0].sku_id);
  }

  function markSelectedForecastRow(skuId) {
    const tbody = document.getElementById("forecast-tbody");
    if (!tbody) return;
    tbody.querySelectorAll("tr[data-sku-id]").forEach((row) => {
      row.classList.toggle("is-selected", String(row.dataset.skuId) === String(skuId));
    });
  }

  function selectForecast(skuId) {
    const items = state.forecast && Array.isArray(state.forecast.items) ? state.forecast.items : [];
    const item = items.find((candidate) => String(candidate.sku_id) === String(skuId));
    if (!item) return;
    state.selectedForecastSku = skuId;
    markSelectedForecastRow(skuId);
    renderForecastDetail(item);
  }

  function svgElement(tag, attrs = {}, text = null) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.entries(attrs).forEach(([key, value]) => {
      node.setAttribute(key, String(value));
    });
    if (text !== null) node.textContent = String(text);
    return node;
  }

  function renderForecastDetail(item) {
    if (!item) return;
    const title = document.getElementById("forecast-detail-title");
    const meta = document.getElementById("forecast-detail-meta");
    if (title) title.textContent = `${item.sku_code || ""} · ${item.name || ""}`;
    if (meta) {
      const forecastLength = Array.isArray(item.forecast) ? item.forecast.length : 0;
      meta.textContent =
        `방식 ${item.method || "-"} · 일평균 ${fmtNum(item.avg_daily, 1)} · ` +
        `${forecastLength}일 합계 ${fmtNum(item.forecast_total, 1)} · ` +
        `σ ${fmtNum(item.sigma, 2)} · MAPE ${fmtPct(item.mape)} · ` +
        `현재고 ${fmtNum(item.on_hand)} · 입고예정 ${fmtNum(item.on_order)}`;
    }
    renderForecastChart(item);
  }

  function renderForecastChart(item) {
    const svg = document.getElementById("forecast-chart");
    if (!svg) return;
    clear(svg);
    svg.setAttribute("viewBox", "0 0 720 260");

    const history = Array.isArray(item.history) ? item.history.map(Number) : [];
    const forecast = Array.isArray(item.forecast) ? item.forecast.map(Number) : [];
    const upper = Array.isArray(item.ci_upper) ? item.ci_upper.map(Number) : [];
    const lower = Array.isArray(item.ci_lower) ? item.ci_lower.map(Number) : [];
    const hCount = history.length;
    const fCount = forecast.length;
    const totalCount = hCount + fCount;
    const pad = { left: 44, right: 16, top: 16, bottom: 30 };
    const width = 720;
    const height = 260;
    const plotW = width - pad.left - pad.right;
    const plotH = height - pad.top - pad.bottom;
    const allValues = history.concat(forecast, upper, lower).filter(Number.isFinite);
    const yMax = Math.max(1, ...allValues) * 1.1;

    const xAt = (index) => {
      if (totalCount <= 1) return pad.left;
      return pad.left + (index / (totalCount - 1)) * plotW;
    };
    const yAt = (value) => {
      const safe = Number.isFinite(value) ? Math.max(0, value) : 0;
      return pad.top + plotH - (safe / yMax) * plotH;
    };

    for (let i = 0; i < 4; i += 1) {
      const value = (yMax * i) / 3;
      const y = yAt(value);
      svg.appendChild(
        svgElement("line", {
          x1: pad.left,
          y1: y,
          x2: width - pad.right,
          y2: y,
          stroke: "var(--border)",
          "stroke-width": 1
        })
      );
      svg.appendChild(
        svgElement(
          "text",
          {
            x: pad.left - 8,
            y: y + 4,
            fill: "var(--muted)",
            "font-size": 11,
            "text-anchor": "end"
          },
          fmtNum(value, 0)
        )
      );
    }

    const xLabels = [];
    if (hCount > 0) {
      xLabels.push({ index: 0, text: "최근 실측" });
    }
    if (hCount > 0 && fCount > 0) {
      xLabels.push({ index: hCount - 1, text: "오늘" });
    }
    if (fCount > 0) {
      xLabels.push({ index: totalCount - 1, text: "예측 종료" });
    } else if (hCount > 1) {
      xLabels.push({ index: hCount - 1, text: "최근" });
    }
    xLabels.forEach((label) => {
      svg.appendChild(
        svgElement(
          "text",
          {
            x: xAt(label.index),
            y: height - 8,
            fill: "var(--muted)",
            "font-size": 11,
            "text-anchor": label.index === 0 ? "start" : "middle"
          },
          label.text
        )
      );
    });

    if (fCount > 0) {
      const upperPoints = [];
      const lowerPoints = [];
      for (let i = 0; i < fCount; i += 1) {
        const index = hCount + i;
        const upperValue = Number.isFinite(upper[i]) ? upper[i] : forecast[i] || 0;
        upperPoints.push(`${xAt(index)},${yAt(upperValue)}`);
      }
      for (let i = fCount - 1; i >= 0; i -= 1) {
        const index = hCount + i;
        const lowerValue = Number.isFinite(lower[i]) ? lower[i] : forecast[i] || 0;
        lowerPoints.push(`${xAt(index)},${yAt(lowerValue)}`);
      }
      svg.appendChild(
        svgElement("path", {
          d: `M ${upperPoints.join(" L ")} L ${lowerPoints.join(" L ")} Z`,
          fill: "var(--text)",
          "fill-opacity": "0.10",
          stroke: "none"
        })
      );
    }

    if (hCount > 0) {
      const points = history.map((value, index) => `${xAt(index)},${yAt(value)}`);
      svg.appendChild(
        svgElement("path", {
          d: `M ${points.join(" L ")}`,
          fill: "none",
          stroke: "var(--muted)",
          "stroke-width": 1.5
        })
      );
    }

    if (fCount > 0) {
      const points = [];
      if (hCount > 0) points.push(`${xAt(hCount - 1)},${yAt(history[hCount - 1])}`);
      forecast.forEach((value, index) => {
        points.push(`${xAt(hCount + index)},${yAt(value)}`);
      });
      svg.appendChild(
        svgElement("path", {
          d: `M ${points.join(" L ")}`,
          fill: "none",
          stroke: "var(--accent)",
          "stroke-width": 2
        })
      );
    }

    if (hCount > 0 && fCount > 0) {
      const boundaryX = (xAt(hCount - 1) + xAt(hCount)) / 2;
      svg.appendChild(
        svgElement("line", {
          x1: boundaryX,
          y1: pad.top,
          x2: boundaryX,
          y2: height - pad.bottom,
          stroke: "var(--border-strong)",
          "stroke-dasharray": "3 3"
        })
      );
    }

    svg.appendChild(
      svgElement(
        "text",
        {
          x: width - 130,
          y: 18,
          fill: "var(--muted)",
          "font-size": 11
        },
        "실측"
      )
    );
    svg.appendChild(
      svgElement("line", {
        x1: width - 157,
        y1: 14,
        x2: width - 137,
        y2: 14,
        stroke: "var(--muted)",
        "stroke-width": 1.5
      })
    );
    svg.appendChild(
      svgElement(
        "text",
        {
          x: width - 55,
          y: 18,
          fill: "var(--text)",
          "font-size": 11
        },
        "예측"
      )
    );
    svg.appendChild(
      svgElement("line", {
        x1: width - 82,
        y1: 14,
        x2: width - 62,
        y2: 14,
        stroke: "var(--accent)",
        "stroke-width": 2
      })
    );
  }

  function readOptimizeParams() {
    const fields = [
      ["input-service-level", "service_level"],
      ["input-review-period", "review_period_days"],
      ["input-horizon-days", "horizon_days"],
      ["input-target-days", "target_days"],
      ["input-holding-rate", "holding_rate"],
      ["input-order-cost", "order_cost"]
    ];
    const result = {};
    fields.forEach(([id, key]) => {
      const input = document.getElementById(id);
      const number = input ? Number(input.value) : NaN;
      result[key] = Number.isFinite(number) ? number : DEFAULT_OPTIMIZE_PARAMS[key];
    });
    return result;
  }

  function populateOptimizeParams(params) {
    const values = Object.assign({}, DEFAULT_OPTIMIZE_PARAMS, params || {});
    const mappings = [
      ["input-service-level", "service_level"],
      ["input-review-period", "review_period_days"],
      ["input-horizon-days", "horizon_days"],
      ["input-target-days", "target_days"],
      ["input-holding-rate", "holding_rate"],
      ["input-order-cost", "order_cost"]
    ];
    mappings.forEach(([id, key]) => {
      const input = document.getElementById(id);
      if (input && values[key] !== undefined && values[key] !== null) {
        input.value = String(values[key]);
      }
    });
  }

  async function loadOptimize() {
    try {
      state.optimize = await api("/api/optimize");
      state.loaded.optimize = true;
      populateOptimizeParams(state.optimize.params);
      renderOptimize();
      await loadAlerts();
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  function renderOptimize() {
    const data = state.optimize;
    if (!data) return;
    const summary = data.summary || {};
    setChipList(document.getElementById("optimize-summary"), [
      `CRITICAL ${summary.critical_count || 0}`,
      `HIGH ${summary.high_count || 0}`,
      `MEDIUM ${summary.medium_count || 0}`,
      `OVERSTOCK ${summary.overstock_count || 0}`,
      `발주 제안 ${summary.needs_order_count || 0}건 · ${fmtKRW(summary.suggested_order_value)}`,
      `재고자산 ${fmtKRW(summary.total_inventory_value)}`
    ]);

    const tbody = document.getElementById("optimize-tbody");
    if (!tbody) return;
    clear(tbody);
    const filter = document.getElementById("filter-risk");
    const selectedRisk = filter ? filter.value : "ALL";
    const rows = (Array.isArray(data.rows) ? data.rows : []).filter(
      (row) => selectedRisk === "ALL" || row.risk === selectedRisk
    );

    if (!rows.length) {
      const row = document.createElement("tr");
      const cell = el("td", "table-empty", "조건에 맞는 SKU가 없습니다.");
      cell.colSpan = 14;
      row.appendChild(cell);
      tbody.appendChild(row);
      return;
    }

    rows.forEach((item) => {
      const stockText =
        (fmtNum(item.on_hand) || "-") +
        (Number(item.on_order) > 0 ? ` (+${fmtNum(item.on_order)})` : "");
      tbody.appendChild(
        makeTableRow([
          item.sku_code,
          item.name,
          item.supplier_name || "-",
          `${fmtNum(item.lead_time_days)}일`,
          stockText,
          fmtNum(item.avg_daily, 1),
          fmtNum(item.safety_stock),
          fmtNum(item.reorder_point),
          fmtNum(item.eoq),
          item.needs_order ? fmtNum(item.suggested_qty) : "-",
          item.needs_order ? fmtKRW(item.suggested_cost) : "-",
          item.stockout_day != null ? `D-${item.stockout_day}` : "-",
          badge(item.risk),
          item.reason || "-"
        ])
      );
    });
  }

  async function loadAlerts() {
    try {
      const response = await api("/api/alerts");
      state.alerts = Array.isArray(response.items) ? response.items : [];
      renderAlerts();
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  function renderAlerts() {
    const list = document.getElementById("alert-list");
    if (!list) return;
    clear(list);
    if (!state.alerts.length) {
      list.appendChild(el("li", "alert-item muted", "재고 경보가 없습니다."));
      return;
    }

    state.alerts.forEach((item) => {
      const li = el("li", `alert-item${item.acknowledged ? " is-acked" : ""}`);
      li.dataset.alertId = String(item.id);
      const main = el("div", "alert-main");
      main.appendChild(el("div", "alert-message", item.message || ""));
      main.appendChild(
        el(
          "div",
          "alert-meta",
          `${item.sku_code || ""} · ${item.alert_type || ""} · ${item.severity || ""}`
        )
      );
      li.appendChild(main);

      const button = el(
        "button",
        "btn btn-ghost btn-sm btn-ack",
        item.acknowledged ? "확인됨" : "확인"
      );
      button.type = "button";
      button.dataset.alertId = String(item.id);
      button.disabled = Boolean(item.acknowledged);
      li.appendChild(button);
      list.appendChild(li);
    });
  }

  async function runOptimize() {
    const button = document.getElementById("btn-run-optimize");
    if (button) button.disabled = true;
    try {
      state.optimize = await api("/api/optimize/run", {
        method: "POST",
        body: readOptimizeParams()
      });
      populateOptimizeParams(state.optimize.params);
      renderOptimize();
      await loadAlerts();
      toast(`발주 최적화를 실행했습니다. (경보 ${state.optimize.alerts_saved || 0}건 저장)`);
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function generatePos() {
    const button = document.getElementById("btn-generate-po");
    if (button) button.disabled = true;
    try {
      const response = await api("/api/purchase-orders/generate", {
        method: "POST",
        body: {}
      });
      if ((response.created || 0) > 0) {
        toast(`발주서 초안 ${response.created}건을 생성했습니다.`);
        await loadPos(true);
      } else {
        toast(response.message || "발주 제안이 없습니다.");
      }
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function loadAbcXyz() {
    try {
      state.abcxyz = await api("/api/abcxyz");
      state.loaded.abcxyz = true;
      renderAbcXyz();
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  function renderAbcXyz() {
    const data = state.abcxyz;
    if (!data) return;
    const items = Array.isArray(data.items) ? data.items : [];
    const abc = data.abc_counts || {};
    const xyz = data.xyz_counts || {};
    const aShare = items
      .filter((item) => item.abc_class === "A")
      .reduce((sum, item) => sum + (Number(item.value_share) || 0), 0);

    setChipList(document.getElementById("abcxyz-summary"), [
      `A ${abc.A || 0}`,
      `B ${abc.B || 0}`,
      `C ${abc.C || 0}`,
      `X ${xyz.X || 0}`,
      `Y ${xyz.Y || 0}`,
      `Z ${xyz.Z || 0}`,
      `A등급 매출 비중 ${fmtPct(aShare * 100)}`
    ]);

    const matrix = document.getElementById("abc-matrix");
    if (matrix) {
      clear(matrix);
      const descriptions = {
        AX: "핵심·안정",
        AY: "핵심·변동",
        AZ: "핵심·불규칙",
        BX: "중요·안정",
        BY: "중요·변동",
        BZ: "중요·불규칙",
        CX: "저회전·안정",
        CY: "저회전·변동",
        CZ: "저회전·변동"
      };
      ["A", "B", "C"].forEach((a) => {
        ["X", "Y", "Z"].forEach((x) => {
          const key = `${a}${x}`;
          const cell = el("div", "matrix-cell");
          cell.id = `matrix-${key}`;
          cell.appendChild(el("span", "matrix-cell-head", `${a} · ${x}`));
          cell.appendChild(el("span", "matrix-count num", data.matrix && data.matrix[key] || 0));
          cell.appendChild(el("span", "matrix-cell-sub muted", descriptions[key]));
          matrix.appendChild(cell);
        });
      });
    }

    const tbody = document.getElementById("abcxyz-tbody");
    if (!tbody) return;
    clear(tbody);
    if (!items.length) {
      const row = document.createElement("tr");
      const cell = el("td", "table-empty", "분류 데이터가 없습니다.");
      cell.colSpan = 10;
      row.appendChild(cell);
      tbody.appendChild(row);
      return;
    }

    items.forEach((item) => {
      tbody.appendChild(
        makeTableRow([
          item.sku_code,
          item.name,
          item.abc_class,
          item.xyz_class,
          fmtNum(item.cv, 3),
          fmtKRW(item.annual_value),
          fmtPct((Number(item.value_share) || 0) * 100),
          fmtPct((Number(item.cumulative_share) || 0) * 100),
          item.days_of_supply != null ? fmtNum(item.days_of_supply, 1) : "-",
          badge(item.risk)
        ])
      );
    });
  }

  async function loadPos() {
    try {
      const response = await api("/api/purchase-orders");
      state.pos = Array.isArray(response.items) ? response.items : [];
      state.loaded.po = true;
      renderPos();
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  function statusInfo(status) {
    const map = {
      draft: ["초안", "badge-low"],
      issued: ["발행", "badge-medium"],
      confirmed: ["확정", "badge-high"],
      received: ["입고완료", "badge-ok"],
      cancelled: ["취소", "badge-low"]
    };
    return map[status] || [String(status || "-"), "badge-low"];
  }

  function makePoButton(className, label, id) {
    const button = el("button", `btn btn-ghost btn-sm ${className}`, label);
    button.type = "button";
    button.dataset.poId = String(id);
    return button;
  }

  function makePoLink(className, label, href, download) {
    const link = el("a", `btn btn-ghost btn-sm ${className}`, label);
    link.href = href;
    if (download) link.setAttribute("download", "");
    if (className.includes("btn-po-html")) {
      link.target = "_blank";
      link.rel = "noopener";
    }
    return link;
  }

  function renderPos() {
    const list = document.getElementById("po-list");
    const empty = document.getElementById("po-empty");
    if (!list || !empty) return;
    clear(list);

    if (!state.pos.length) {
      empty.hidden = false;
      return;
    }
    empty.hidden = true;

    state.pos.forEach((po) => {
      const card = el("article", "po-card");
      card.dataset.poId = String(po.id);
      const header = el("div", "po-card-header");
      const left = el("div", "po-card-heading");
      left.appendChild(el("span", "po-number", po.po_number || ""));
      const [label, statusClass] = statusInfo(po.status);
      left.appendChild(el("span", `badge po-status ${statusClass}`, label));
      header.appendChild(left);

      const meta = el("div", "po-meta");
      meta.appendChild(el("span", "", po.supplier_name || "-"));
      meta.appendChild(
        el("span", "", `${po.item_count || 0}품목 · ${fmtNum(po.total_qty)}개`)
      );
      meta.appendChild(el("span", "", fmtKRW(po.total_cost)));
      meta.appendChild(el("span", "", `발주 ${po.order_date || "-"}`));
      meta.appendChild(el("span", "", `입고예정 ${po.expected_date || "-"}`));
      header.appendChild(meta);
      card.appendChild(header);

      const actions = el("div", "po-card-actions");
      actions.appendChild(makePoButton("btn-po-view", "상세", po.id));
      if (po.status === "draft") {
        actions.appendChild(makePoButton("btn-po-issue", "발행", po.id));
        actions.appendChild(makePoButton("btn-po-cancel", "취소", po.id));
        actions.appendChild(makePoButton("btn-po-delete", "삭제", po.id));
      } else if (po.status === "issued") {
        actions.appendChild(makePoButton("btn-po-confirm", "확정", po.id));
        actions.appendChild(makePoButton("btn-po-cancel", "취소", po.id));
      } else if (po.status === "confirmed") {
        actions.appendChild(makePoButton("btn-po-receive", "입고", po.id));
        actions.appendChild(makePoButton("btn-po-cancel", "취소", po.id));
      }

      actions.appendChild(
        makePoLink(
          "btn-po-html",
          "인쇄용 HTML",
          `/api/purchase-orders/${encodeURIComponent(po.id)}/export.html`,
          false
        )
      );
      actions.appendChild(
        makePoLink(
          "btn-po-xlsx",
          "XLSX",
          `/api/purchase-orders/${encodeURIComponent(po.id)}/export.xlsx`,
          true
        )
      );
      actions.appendChild(
        makePoLink(
          "btn-po-csv",
          "CSV",
          `/api/purchase-orders/${encodeURIComponent(po.id)}/export.csv`,
          true
        )
      );
      card.appendChild(actions);
      list.appendChild(card);
    });
  }

  async function openPoDetail(id) {
    try {
      const response = await api(`/api/purchase-orders/${encodeURIComponent(id)}`);
      const po = response.item;
      if (!po) throw new Error("발주서를 찾을 수 없습니다.");
      state.poDetail = po;

      const detail = document.getElementById("po-detail");
      const title = document.getElementById("po-detail-title");
      const meta = document.getElementById("po-detail-meta");
      const tbody = document.getElementById("po-detail-items");
      const total = document.getElementById("po-detail-total");

      if (detail) detail.hidden = false;
      if (title) title.textContent = `${po.po_number || ""} · ${po.supplier_name || ""}`;
      const [statusLabel] = statusInfo(po.status);
      if (meta) {
        const lead = po.supplier && po.supplier.lead_time_days != null
          ? po.supplier.lead_time_days
          : "-";
        meta.textContent =
          `상태 ${statusLabel} · 발주일 ${po.order_date || "-"} · ` +
          `입고예정 ${po.expected_date || "-"} · ${po.supplier_name || "-"} ` +
          `(리드타임 ${lead}일)`;
      }

      if (tbody) {
        clear(tbody);
        const items = Array.isArray(po.items) ? po.items : [];
        if (!items.length) {
          const row = document.createElement("tr");
          const cell = el("td", "table-empty", "품목이 없습니다.");
          cell.colSpan = 6;
          row.appendChild(cell);
          tbody.appendChild(row);
        } else {
          items.forEach((item) => {
            tbody.appendChild(
              makeTableRow([
                item.sku_code,
                item.sku_name,
                fmtNum(item.qty),
                fmtKRW(item.unit_cost),
                fmtKRW(item.line_total),
                item.reason || "-"
              ])
            );
          });
        }
      }
      if (total) {
        total.textContent = `합계 ${fmtNum(po.total_qty)}개 · ${fmtKRW(po.total_cost)}`;
      }
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  async function changePoStatus(id, target) {
    try {
      await api(`/api/purchase-orders/${encodeURIComponent(id)}`, {
        method: "PATCH",
        body: { status: target }
      });
      toast("발주서 상태를 변경했습니다.");
      await loadPos();
      if (state.poDetail && String(state.poDetail.id) === String(id)) {
        await openPoDetail(id);
      }
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  async function deletePo(id) {
    const confirmed = await confirmDialog("이 발주서 초안을 삭제할까요?");
    if (!confirmed) return;
    try {
      await api(`/api/purchase-orders/${encodeURIComponent(id)}`, { method: "DELETE" });
      toast("발주서를 삭제했습니다.");
      const detail = document.getElementById("po-detail");
      if (detail) detail.hidden = true;
      state.poDetail = null;
      await loadPos();
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  async function loadAudit() {
    try {
      const response = await api("/api/audit?limit=100");
      state.audit = Array.isArray(response.items) ? response.items : [];
      state.loaded.audit = true;
      const tbody = document.getElementById("audit-tbody");
      if (!tbody) return;
      clear(tbody);
      if (!state.audit.length) {
        const row = document.createElement("tr");
        const cell = el("td", "table-empty", "감사 로그가 없습니다.");
        cell.colSpan = 6;
        row.appendChild(cell);
        tbody.appendChild(row);
        return;
      }
      state.audit.forEach((item) => {
        tbody.appendChild(
          makeTableRow([
            item.ts,
            item.actor,
            item.action,
            item.entity,
            item.entity_id,
            item.detail
          ])
        );
      });
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  function renderImportResult(container, response) {
    if (!container) return;
    clear(container);
    const errors = Array.isArray(response.errors) ? response.errors : [];
    container.appendChild(
      el(
        "div",
        "import-ok",
        `총 ${response.total_rows || 0}행 · 신규 ${response.inserted || 0} · ` +
          `갱신 ${response.updated || 0} · 오류 ${errors.length}`
      )
    );

    const appendNames = (label, values) => {
      if (!Array.isArray(values) || !values.length) return;
      const shown = values.slice(0, 10);
      const more = values.length > 10 ? ` 외 ${values.length - 10}건` : "";
      container.appendChild(el("div", "import-ok", `${label}: ${shown.join(", ")}${more}`));
    };
    appendNames("신규 SKU", response.created_skus);
    appendNames("신규 채널", response.created_channels);

    errors.slice(0, 10).forEach((error) => {
      container.appendChild(
        el("div", "import-err", `행 ${error.row == null ? "-" : error.row}: ${error.message || ""}`)
      );
    });
  }

  async function uploadCsv(kind) {
    const isSales = kind === "sales";
    const input = document.getElementById(isSales ? "import-sales-file" : "import-inventory-file");
    const button = document.getElementById(isSales ? "btn-import-sales" : "btn-import-inventory");
    const result = document.getElementById(
      isSales ? "import-sales-result" : "import-inventory-result"
    );
    const endpoint = isSales ? "/api/import/sales" : "/api/import/inventory";
    const file = input && input.files ? input.files[0] : null;

    if (!file) {
      toast("CSV 파일을 선택하세요.");
      return;
    }

    if (button) button.disabled = true;
    try {
      const buffer = await file.arrayBuffer();
      const response = await api(endpoint, {
        method: "POST",
        headers: { "Content-Type": "text/csv" },
        body: buffer
      });
      renderImportResult(result, response);
      toast("CSV를 업로드했습니다.");
      state.loaded = {};
      state.meta = null;
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    } finally {
      if (button) button.disabled = false;
    }
  }

  async function resetSample() {
    const confirmed = await confirmDialog("샘플 데이터를 새로 생성할까요? 기존 데이터는 초기화됩니다.");
    if (!confirmed) return;
    try {
      await api("/api/sample/reset", { method: "POST", body: {} });
      state.loaded = {};
      toast("샘플 데이터를 새로 생성했습니다.");
      await reloadMetaAndEnter();
    } catch (error) {
      toast(error.message || "요청에 실패했습니다.", "error");
    }
  }

  function bindEvents() {
    const themeToggle = document.getElementById("theme-toggle");
    if (themeToggle) {
      themeToggle.addEventListener("click", () => {
        const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
        applyTheme(next);
        try {
          localStorage.setItem("stockpilot_theme", next);
        } catch (_) {
          // 저장소 접근 제한은 테마 전환을 막지 않습니다.
        }
      });
    }

    const nav = document.getElementById("nav-tabs");
    if (nav) {
      nav.addEventListener("click", (event) => {
        const button = event.target.closest("button[data-tab]");
        if (button && nav.contains(button)) showTab(button.dataset.tab);
      });
    }

    const seedButton = document.getElementById("btn-empty-load-sample");
    if (seedButton) {
      seedButton.addEventListener("click", async () => {
        seedButton.disabled = true;
        try {
          await api("/api/sample/seed", { method: "POST", body: {} });
          toast("샘플 데이터를 불러왔습니다.");
          await reloadMetaAndEnter();
        } catch (error) {
          toast(error.message || "요청에 실패했습니다.", "error");
        } finally {
          seedButton.disabled = false;
        }
      });
    }

    const emptyReset = document.getElementById("btn-empty-reset-sample");
    if (emptyReset) {
      emptyReset.addEventListener("click", async () => {
        const confirmed = await confirmDialog(
          "샘플 데이터를 새로 생성할까요? 기존 데이터는 초기화됩니다."
        );
        if (!confirmed) return;
        try {
          await api("/api/sample/reset", { method: "POST", body: {} });
          toast("샘플 데이터를 새로 생성했습니다.");
          await reloadMetaAndEnter();
        } catch (error) {
          toast(error.message || "요청에 실패했습니다.", "error");
        }
      });
    }

    const resetButton = document.getElementById("btn-reset-sample");
    if (resetButton) resetButton.addEventListener("click", resetSample);

    const overviewRefresh = document.getElementById("btn-overview-refresh");
    if (overviewRefresh) {
      overviewRefresh.addEventListener("click", async () => {
        await loadOverview();
        toast("개요를 새로고침했습니다.");
      });
    }

    const forecastButton = document.getElementById("btn-run-forecast");
    if (forecastButton) {
      forecastButton.addEventListener("click", async () => {
        forecastButton.disabled = true;
        try {
          const horizon = parseInt(document.getElementById("select-horizon").value, 10);
          const method = document.getElementById("select-method").value;
          const previousSku = state.selectedForecastSku;

          state.forecast = await api("/api/forecast/run", {
            method: "POST",
            body: { horizon_days: horizon, method: method, service_level: 0.95 }
          });
          state.loaded.forecast = true;
          renderForecast();

          // 이전에 선택한 SKU가 결과에 있으면 선택 상태 복원
          if (previousSku && state.forecast.items.some((item) => item.sku_id === previousSku)) {
            state.selectedForecastSku = previousSku;
            selectForecast(state.selectedForecastSku);
          }

          toast("수요예측을 실행했습니다.");
        } catch (error) {
          toast(error.message || "요청에 실패했습니다.", "error");
        } finally {
          forecastButton.disabled = false;
        }
      });
    }

    const forecastTbody = document.getElementById("forecast-tbody");
    if (forecastTbody) {
      forecastTbody.addEventListener("click", (event) => {
        const row = event.target.closest("tr[data-sku-id]");
        if (row) selectForecast(row.dataset.skuId);
      });
    }

    const optimizeButton = document.getElementById("btn-run-optimize");
    if (optimizeButton) optimizeButton.addEventListener("click", runOptimize);

    const filter = document.getElementById("filter-risk");
    if (filter) filter.addEventListener("change", renderOptimize);

    const generateButton = document.getElementById("btn-generate-po");
    if (generateButton) generateButton.addEventListener("click", generatePos);

    const alertList = document.getElementById("alert-list");
    if (alertList) {
      alertList.addEventListener("click", async (event) => {
        const button = event.target.closest(".btn-ack[data-alert-id]");
        if (!button || button.disabled) return;
        button.disabled = true;
        try {
          await api(`/api/alerts/${encodeURIComponent(button.dataset.alertId)}/ack`, {
            method: "POST",
            body: { acknowledged: 1 }
          });
          await loadAlerts();
        } catch (error) {
          button.disabled = false;
          toast(error.message || "요청에 실패했습니다.", "error");
        }
      });
    }

    const poList = document.getElementById("po-list");
    if (poList) {
      poList.addEventListener("click", async (event) => {
        const target = event.target.closest("[data-po-id]");
        if (!target) return;
        const id = target.dataset.poId;

        if (target.classList.contains("btn-po-view")) {
          await openPoDetail(id);
        } else if (target.classList.contains("btn-po-issue")) {
          await changePoStatus(id, "issued");
        } else if (target.classList.contains("btn-po-confirm")) {
          await changePoStatus(id, "confirmed");
        } else if (target.classList.contains("btn-po-receive")) {
          await changePoStatus(id, "received");
        } else if (target.classList.contains("btn-po-cancel")) {
          await changePoStatus(id, "cancelled");
        } else if (target.classList.contains("btn-po-delete")) {
          await deletePo(id);
        }
      });
    }

    const refreshPo = document.getElementById("btn-refresh-po");
    if (refreshPo) refreshPo.addEventListener("click", () => loadPos());

    const salesButton = document.getElementById("btn-import-sales");
    if (salesButton) salesButton.addEventListener("click", () => uploadCsv("sales"));

    const inventoryButton = document.getElementById("btn-import-inventory");
    if (inventoryButton) inventoryButton.addEventListener("click", () => uploadCsv("inventory"));

    const auditButton = document.getElementById("btn-refresh-audit");
    if (auditButton) auditButton.addEventListener("click", () => loadAudit());
  }

  async function init() {
    let theme = "dark";
    try {
      theme = localStorage.getItem("stockpilot_theme") === "light" ? "light" : "dark";
    } catch (_) {
      theme = "dark";
    }
    applyTheme(theme);
    bindEvents();

    try {
      await refreshMeta();
      if (Number(state.meta && state.meta.counts && state.meta.counts.skus) === 0) {
        const empty = document.getElementById("empty-state");
        const view = document.getElementById("view");
        if (empty) empty.hidden = false;
        if (view) view.hidden = true;
      } else {
        await enterApp();
      }
    } catch (error) {
      toast(error.message || "초기 데이터를 불러오지 못했습니다.", "error");
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init, { once: true });
  } else {
    init();
  }
})();
