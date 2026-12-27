# SiteLedger v1.0.0

A local workbench for construction and interior fit-out estimating, quantity takeoff, scheduling, and change management.

**Stack:** v1.0.0 · zero-dependency Python 3.10+ standard library only (no pip packages; XLSX is generated directly with `zipfile` + XML) · SQLite (WAL) · vanilla JS single-page app (no framework, CDN, or web fonts) · localhost only (`127.0.0.1`).

## The problem it solves

Small contractors and remodeling firms usually split estimating across spreadsheets: quantities in one file, unit prices in another, the schedule somewhere else, and change orders tracked by memory. When a quantity or price changes, totals, margins, and dates drift apart. SiteLedger keeps BOM quantities, unit price build-ups, CPM schedule, variation orders, risk, and purchase orders in one local database so every number is recalculated from the same source — on your own machine, with no account and no data leaving the device.

## Features by tab

The UI is a black-and-white minimal editorial design (pure-black dark theme `#0A0A0A` by default, white light theme toggle, `tabular-nums`, system font stack).

1. **Overview** — Project KPI: BOM total, overhead, profit, contingency, supply amount, VAT, grand total, contract variance and margin, approved/pending VO amounts, schedule duration and progress, risk exposure and tier.
2. **Quantity Takeoff (BOM)** — Items by zone/trade with five takeoff formulas (area, length, volume, count, manual), waste rate, order quantity with unit-aware ceiling, amount, trade/zone/unit summaries, filters, recalculation, and waste-rate simulation without saving.
3. **Unit Price Build-up** — Material, labor, equipment, and expense costs with overhead (default 6%) and profit (default 5%); optional breakdown lines override category totals; live preview; project items plus a shared library (`project_id = null`).
4. **Schedule (Gantt & CPM)** — WBS tasks with FS/SS/FF/SF dependencies and lag, forward/backward pass, total/free float, deterministic critical path, working-day calendar (weekdays + holidays), cycle/missing-dependency warnings, progress roll-up, CSS Gantt.
5. **Change Orders & Risk** — VO items (`add` / `delete` / `modify` diff), cumulative contract summary with 9 alert rules, risk register with expected cost/delay, exposure, 0–100 score and tier, seeded Monte Carlo (P10/P50/P80/P90, histogram, contingency recommendation = cost P80), and a weighted VO decision matrix.
6. **Purchase Orders & Exports** — PO snapshots auto-numbered `PO-001…`, vendor/trade grouping suggestions, lead-time warnings, vendor management, and exports: CSV, print-optimized HTML (7 kinds), 7-sheet XLSX workbook, JSON.
7. **Data** — Load the 3 sample projects, CSV/JSON import with row-level errors, full project backup export/import, and an audit log of create/update/delete/decide/issue/import actions.

## Quick start

```bash
# macOS / Linux
./run.sh

# Windows
run.bat

# Direct (any OS with Python 3.10+)
python3 backend/server.py --port 8795 --db siteledger.db

# Docker
docker build -t siteledger . && docker run --rm --network host -v siteledger-data:/data siteledger
# The server binds to loopback (127.0.0.1) only, so use --network host to expose it on the host alone.
```

Then open <http://127.0.0.1:8795>.

| Option | Environment variable | Default |
|---|---|---|
| `--host` | `SITELEDGER_HOST` | `127.0.0.1` (loopback only; non-loopback is rejected) |
| `--port` | `SITELEDGER_PORT` | `8795` |
| `--db` | `SITELEDGER_DB` | `siteledger.db` |

No installation or `pip install` is required. Money is integer KRW; defaults are VAT 10%, overhead 6%, profit 5%, contingency 3% (adjustable per project).

## Screenshots

![Desktop, dark theme](shots/desktop-dark-1440.png)

![Desktop, light theme](shots/desktop-light-1440.png)

![Mobile, dark theme](shots/mobile-dark-375.png)

## Sample projects

All sample data is synthetic — no real companies, people, or contacts (vendor phone/email are empty strings).

| Sample | BOM items | Baseline contract (supply) | Schedule | VO approved / pending | Risk exposure |
|---|---:|---:|---|---|---:|
| `cafe_interior` — café fit-out | 36 items, 15 trades, 6 zones | 54,500,000 KRW (total 59,900,308) | 29 days, 20 tasks, 12 critical | 1,446,900 / 589,890 KRW (+2.65%) | 5,480,000 KRW, MEDIUM |
| `apartment_remodel` — 34-pyeong apartment | 36 items, 14 trades, 7 zones | 46,700,000 KRW (total 51,365,865) | 24 days, 20 tasks, 9 critical | 774,648 / 315,536 KRW (+1.66%) | 2,211,700 KRW, LOW |
| `neighborhood_building` — 2-story new build | 38 items, 15 trades, 6 zones | 265,200,000 KRW (total 291,683,817) | 104 days, 21 tasks, 12 critical | 1,991,952 / 825,401 KRW (+0.75%) | 21,750,000 KRW, HIGH |

Monte Carlo P80 (recommended contingency): café 5,320,359 KRW, apartment 1,603,571 KRW, building 28,558,861 KRW.

## CSV import formats

Encoding is auto-detected (`utf-8-sig → utf-8 → cp949 → euc-kr → latin-1`), as is the delimiter (`,` `;` tab). Korean and English headers are both accepted, e.g. 구역/`zone`, 공종/`trade`, 품목코드/`code`, 품명/`name`, 규격/`spec`, 단위/`unit`, 산출식/`calc_type`, 가로/`length_mm`, 세로/`width_mm`, 높이/`height_mm`, 개수·수량/`count`, 수동수량/`manual_qty`, 할증률/`waste_rate`, 단가/`unit_price`, 비고/`note`. Unit-price files use 재료비 (material), 노무비 (labor), 장비비 (equipment), 경비 (expense), 일반관리비율 (overhead rate), 이윤율 (profit rate).

```csv
구역,공종,품명,규격,단위,산출식,가로,세로,개수,할증률,단가
홀,목공,합판 벽체,9T,m2,면적,4200,2700,,5%,"₩38,000"
```

Waste rate accepts `5%`, `5`, or `0.05` (all → 0.05). Numbers may include commas, `₩`, and `원`. Limits: 5 MB, 5,000 rows, 500 chars per cell; invalid rows are skipped and reported as `{row, field, message}` while valid rows import. See `samples/bom_import_sample.csv` and `samples/unit_prices_import_sample.csv`.

## Calculation rules

Rounding is `Decimal` ROUND_HALF_UP everywhere; negatives round on absolute value, then re-apply the sign (symmetric).

| Area | Rule |
|---|---|
| Quantity | area = `length_mm×width_mm/1e6×count` (m²); length = `length_mm/1000×count` (m); volume = `length_mm×width_mm×height_mm/1e9×count` (m³); count; manual. `net_qty` to 3 decimals, HALF_UP |
| Order qty | `net_qty×(1+waste_rate)`; integer CEIL for count units (개/EA/개소/set/식/대/인), otherwise 3-decimal CEIL. `amount = round_half_up(order_qty×unit_price)` |
| Unit price | `direct = material+labor+equipment+expense`; `overhead = round(direct×6%)`; `profit = round((direct+overhead)×5%)`; `unit_price = direct+overhead+profit` (VAT excluded) |
| Roll-up | BOM total → overhead → profit → contingency (3%) → supply amount → VAT (10%) → total; contract delta and margin reported |
| CPM | FS: `ES_s ≥ EF_p+lag`; SS: `ES_s ≥ ES_p+lag`; FF: `ES_s ≥ EF_p+lag−dur_s`; SF: `ES_s ≥ ES_p+lag−dur_s`; `ES ≥ 0`; total float = `LS−ES`; critical when float ≤ 1e-9; ties broken by code order; cycle edges ignored with a warning |
| VO | add `+qty×unit_price`, delete `−qty×unit_price`, modify = new − baseline; then overhead → profit → subtotal → VAT → total. Alerts include `VO-CUM-10/20`, `VO-SINGLE-30`, `VO-NEGATIVE`, `VO-NO-DECIDED`, `VO-SCHEDULE`, `VO-DECIDED-EARLY`, `VO-REVISED-ZERO`, `VO-EMPTY` |
| Risk | `expected_cost = p×cost_impact`; `exposure = expected_cost + p×days×500,000`; `score = round(100×(0.4p + 0.3×min(cost/100M,1) + 0.3×min(days/30,1)))`; tier LOW <3M / MEDIUM <10M / HIGH <30M / CRITICAL ≥30M KRW |
| Monte Carlo | Triangular(min = 0.2×impact, mode = p×impact clamped ≥ min, max = impact), `random.Random(seed=42)`, 2,000 iterations default (clamped 100–20,000), linear-interpolation percentiles, 12-bucket histogram, contingency = cost P80 |
| VO decision | cost/schedule/risk/urgency scores 0–100, weights 0.40/0.25/0.25/0.10 → ≥75 approve, ≥55 conditional, ≥40 hold/review, <40 oppose/renegotiate |

## REST API overview

49 routes. Lists return `{"items": [...]}`; money fields are integer KRW, rates are floats (`0.10` = 10%), dates are `YYYY-MM-DD` or `null`.

| Group | Endpoints |
|---|---|
| Health/meta | `GET /api/health`, `GET /api/samples`, `POST /api/samples/{key}/load` |
| Projects | `GET/POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}` |
| BOM | `GET/POST /api/projects/{id}/bom`, `PUT/DELETE /api/bom/{id}`, `POST …/bom/recalc`, `POST …/bom/simulate` |
| Unit prices | `GET/POST /api/projects/{id}/unit-prices`, `PUT/DELETE /api/unit-prices/{id}`, `POST /api/unit-prices/preview` |
| Schedule | `GET /api/projects/{id}/schedule`, `POST …/schedule/tasks`, `PUT/DELETE /api/schedule/tasks/{id}`, `POST …/schedule/deps`, `DELETE /api/schedule/deps/{id}` |
| Change orders | `GET/POST /api/projects/{id}/change-orders`, `PUT/DELETE /api/change-orders/{id}`, `POST /api/change-orders/{id}/decide` |
| Risk | `GET/POST /api/projects/{id}/risks`, `PUT/DELETE /api/risks/{id}`, `GET /api/projects/{id}/risk-report?iterations=&seed=` |
| Vendors/PO | `GET/POST /api/projects/{id}/vendors`, `PUT/DELETE /api/vendors/{id}`, `GET/POST /api/projects/{id}/purchase-orders`, `POST /api/purchase-orders/{id}/issue`, `DELETE /api/purchase-orders/{id}` |
| Export | `GET /api/projects/{id}/export?type={bom\|unit_price\|schedule\|estimate\|change_orders\|purchase_order\|risk_report\|workbook\|json}&format={csv\|xlsx\|html\|json}` |
| Import/backup/audit | `POST /api/projects/{id}/import`, `GET /api/projects/{id}/backup`, `POST /api/projects/import-backup`, `GET /api/audit-logs?project_id=&limit=` |

Errors use one shape — `{"error": {"code": "...", "message": "...", "details": [{"field": "...", "message": "..."}]}}` — with 400 `VALIDATION_ERROR`, 403 `FORBIDDEN`, 404 `NOT_FOUND`, 405 `METHOD_NOT_ALLOWED`, 409 `CONFLICT`, 413 `PAYLOAD_TOO_LARGE`, 500 `INTERNAL_ERROR`.

## Repository layout

```
backend/
  db.py            SQLite WAL schema, CRUD, audit, meta (11 tables)
  estimator.py     Quantity takeoff, unit prices, roll-up, waste simulation
  scheduler.py     Gantt/CPM, float, critical path, working-day calendar
  change_order.py  VO diff, cumulative summary/alerts, risk, Monte Carlo, decision matrix
  procurement.py   PO snapshots, lead-time warnings, CSV/HTML/XLSX/JSON export
  parsers.py       Safe CSV parser: encoding/delimiter detection, header mapping
  sample_data.py   samples/*.json loader
  server.py        ThreadingHTTPServer REST API (49 routes), security headers, static whitelist
frontend/
  index.html       7-tab SPA markup
  styles.css       Black/white editorial theme, responsive (1024/640 breakpoints)
  app.js           Vanilla JS state, rendering, forms, CSS Gantt/histogram
  favicon.svg
samples/           3 sample projects (JSON) + 2 CSV import examples
tests/             test_unit.py, test_api.py, e2e_playwright.py
run.sh · run.bat · Dockerfile
```

## Running tests

```bash
python3 -m py_compile backend/*.py tests/*.py
python3 -m unittest discover -s tests -p "test_unit.py"   # 119 tests
python3 -m unittest tests.test_api    # 67 tests (real HTTP server)
pip install playwright && playwright install chromium
python3 tests/e2e_playwright.py       # 131 checks
```

Measured results: unit **119 tests OK**, API integration **67 tests OK**, Playwright E2E **131/131 PASS** with 0 console errors, 0 page errors, 0 external requests, and no horizontal overflow at 1440×900 or 375×812 across all tabs.

## Security & privacy

- Loopback-only binding is enforced; the server refuses non-loopback hosts. No accounts, cookies, or sessions — it is a local single-user tool.
- Zero external requests: no CDN, web fonts, analytics, or telemetry. All data stays in your local SQLite file.
- Security headers on every response: `Content-Security-Policy: default-src 'self'` (plus script/style/img/font/connect restrictions), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`.
- Host/Origin/Content-Type/Transfer-Encoding guards, 5 MB request-body limit, static-file whitelist with path-traversal blocking, per-request DB connections.
- CSV export defends against formula injection (cells starting with `=`, `+`, `-`, `@` are prefixed with `'`), uses UTF-8 BOM + CRLF; print HTML escapes all user data; XLSX output strips XML-forbidden characters and skips non-finite numbers.

## Known limitations & disclaimer

- Local single-user tool only — no authentication or multi-tenancy. It is not an internet-facing SaaS; do not expose it beyond loopback.
- No built-in standard estimating (품셈) or government unit-price database; you enter or import your own prices. All sample figures are synthetic examples.
- No tax-invoice issuance, e-procurement/ERP integration, CAD/BIM automatic takeoff, native mobile app, or multilingual UI.
- No direct PDF output; use the print-optimized HTML and save as PDF from the browser.
- `run.bat` was logic-verified on Linux, not tested on physical Windows hardware.
- Output is not a legally binding contract or quotation form; final amounts and contract decisions remain the responsibility of the user and the client.
- This package is a sample portfolio; it does not guarantee sales results or revenue.

## License note

Source package — commercial redistribution subject to separate agreement.