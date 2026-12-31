# StockPilot v1.0.0

Multi-channel e-commerce inventory forecasting, safety stock, and purchase order optimization console.

## Overview

StockPilot is a local web application that helps store operators decide what to reorder, how much, and by when. It combines daily sales history and inventory snapshots to forecast demand, calculate safety stock and reorder points, flag stockout and overstock risk, and generate supplier-grouped draft purchase orders.

The application runs entirely on your own machine. It is built with the Python 3.10+ standard library only (zero external packages), stores data in SQLite (WAL mode), and serves a vanilla JavaScript single-page app with no CDN and no web fonts. The server binds to the loopback address `127.0.0.1` only, on port `8796` by default, with `stockpilot.db` as the default database file.

On first run, an empty-state screen offers a **Load sample data** button. The sample dataset seeds 3 channels, 60 SKUs, 90 days of sales, 2 warehouses, 6 suppliers, and 70 inventory snapshots. An example result shows 4 CRITICAL, 5 HIGH, 6 OVERSTOCK, and 45 OK SKUs, with 9 order suggestions totaling 48,941,500 KRW, an inventory value of 120,906,800 KRW, an overstock value of 16,087,200 KRW, and an average MAPE of 37.65%.

The interface uses a monochrome minimal design, dark by default (`#0A0A0A`) with a light theme toggle, and pure SVG charts rendered without any charting library.

## Features

- **Demand forecasting**: moving average, simple exponential smoothing (SES), Holt linear trend, seasonal SES with a 7-day period, and Croston for intermittent demand. Automatic method selection compares candidates by in-sample error, and every forecast includes confidence intervals.
- **Inventory optimization**: safety stock from demand and lead-time variability at a configurable service level, reorder point (ROP), economic order quantity (EOQ), and MOQ/pack-size rounding for suggested order quantities.
- **Risk detection**: stockout D-day estimates, overstock locked-capital calculations, and severity-ranked alerts (CRITICAL, HIGH, MEDIUM, OVERSTOCK, LOW, OK) with acknowledgement.
- **ABC/XYZ classification**: revenue-share ABC classes combined with demand-variability XYZ classes in a 3×3 matrix.
- **Purchase orders**: supplier-grouped draft POs generated from order suggestions, with status transitions from draft to issued, confirmed, and received (or cancelled).
- **CSV import**: sales and inventory uploads with UTF-8/CP949 detection, Korean and English header mapping, per-row error reporting, and a 20,000-row limit per file.
- **Exports**: four CSV types (forecast, orders, alerts, inventory), a multi-sheet XLSX workbook built directly with `zipfile` and XML, printable PO HTML, and per-PO XLSX/CSV downloads.
- **Audit log**: state-changing actions such as optimization runs, imports, and PO generation are recorded for review.

## Requirements

- Python 3.10 or later. No third-party packages are required at runtime.
- A modern web browser.
- Playwright is optional and only needed to run the end-to-end tests.

## Quick Start

Run the server with the provided script:

```bash
./run.sh
```

On Windows, use:

```bat
run.bat
```

Or start it directly:

```bash
python3 backend/server.py --host 127.0.0.1 --port 8796 --db stockpilot.db
```

Then open `http://127.0.0.1:8796` in your browser. On first run, click **Load sample data** to explore the console with the built-in dataset, or import your own CSV files.

Configuration is available through environment variables:

| Variable | Default | Purpose |
| --- | --- | --- |
| `STOCKPILOT_HOST` | `127.0.0.1` | Bind address (loopback only) |
| `STOCKPILOT_PORT` | `8796` | HTTP port |
| `STOCKPILOT_DB` | `stockpilot.db` | SQLite database file path |

### Docker

A `Dockerfile` is included. Build and run it with host networking so the loopback-only server remains reachable from your browser:

```bash
docker build -t stockpilot .
docker run --rm --network host -v stockpilot-data:/data stockpilot
```

The container stores its database at `/data/stockpilot.db` and listens on port `8796`. Because the server intentionally binds to `127.0.0.1` only, publishing the port with `-p` will not expose it; use host networking or run the server directly.

## Usage

The console has seven tabs:

1. **Overview** — KPI cards (SKU count, stockout-risk SKUs, inventory value, overstock value, suggested order value, average MAPE), the top risk SKUs, recent alerts, and ABC distribution bars.
2. **Forecast** — choose a horizon (7/14/30/60 days) and method, run the forecast, and click a SKU row to see its history, forecast line, and confidence interval band in an SVG chart. Results can be exported as CSV.
3. **Order Optimization** — adjust service level, review period, horizon, target days, holding rate, and order cost, then run the optimization. The table shows safety stock, ROP, EOQ, suggested quantity and cost, stockout D-day, and risk reason per SKU. Alerts can be acknowledged here, and draft purchase orders can be generated in one click.
4. **ABC·XYZ** — class counts, the 3×3 matrix, and a per-SKU table with coefficient of variation, estimated annual value, value share, cumulative share, and days of supply.
5. **Purchase Orders (PO)** — list and inspect POs, advance their status (issue, confirm, receive, cancel, delete draft), and download printable HTML, XLSX, or CSV documents.
6. **Data Import** — upload sales and inventory CSV files, download sample CSV templates, view import results and row errors, or reset the database and regenerate sample data.
7. **Audit Log** — review recorded actions with timestamp, actor, action, entity, and detail.

## CSV Import Format

Both importers accept UTF-8 (with or without BOM) and CP949 files, map Korean and English headers automatically, report errors per row without aborting the whole file, and process up to 20,000 data rows.

### Sales CSV

| Header (Korean) | Header (English) | Required | Notes |
| --- | --- | --- | --- |
| 상품코드 | `sku_code` | Yes | Unknown codes create a new SKU automatically |
| 판매일 | `sale_date` | Yes | `YYYY-MM-DD` (also `YYYY.M.D`, `YYYY/M/D`, `YYYYMMDD`) |
| 수량 | `qty` | Yes | Non-negative integer |
| 채널 | `channel` | No | Created automatically if new |
| 매출액 | `revenue` | No | Defaults to 0 |
| 상품명 | `sku_name` | No | Used when a SKU is auto-created |

### Inventory CSV

| Header (Korean) | Header (English) | Required | Notes |
| --- | --- | --- | --- |
| 상품코드 | `sku_code` | Yes | Must already exist; unknown codes are reported as row errors |
| 재고수량 | `on_hand` | Yes | Non-negative integer |
| 창고 | `warehouse` | No | Defaults to the default warehouse; created if new |
| 입고예정 | `on_order` | No | Defaults to 0 |
| 기준일 | `snapshot_date` | No | Defaults to today |

Sample files are provided at `samples/sales_import_sample.csv` and `samples/inventory_import_sample.csv`, and can also be downloaded from the Data Import tab.

## Data Model Summary

Data is stored in a single SQLite database (WAL mode, foreign keys enabled). The main tables are:

- `channels` — sales channels with commission rates.
- `warehouses` — stock locations.
- `suppliers` — lead time, lead-time variability, MOQ, order multiple, and contact details.
- `skus` — products with category, brand, channel, supplier, unit cost/price, MOQ, and pack size.
- `daily_sales` — quantity and revenue per SKU, channel, and date.
- `inventory_snapshots` — on-hand, on-order, and allocated quantities per SKU, warehouse, and date.
- `purchase_orders` and `purchase_order_items` — PO headers and lines with status, totals, and reasons.
- `alerts` — generated risk alerts with severity and acknowledgement state.
- `audit_log` — recorded actions.
- `settings` — key/value store, including the last optimization parameters.

## Project Structure

```text
backend/
  db.py            SQLite schema and data access
  forecaster.py    Demand forecasting (pure functions)
  optimizer.py     Safety stock, ROP, EOQ, ABC/XYZ, alerts, draft POs
  exporter.py      CSV/XLSX export and printable PO HTML
  parsers.py       CSV parsing, encoding and header mapping
  sample_data.py   Deterministic sample dataset and sample CSVs
  server.py        Loopback HTTP server and REST API
frontend/
  index.html       Single-page app shell (7 tabs)
  styles.css       Monochrome dark/light theme
  app.js           Vanilla JS UI logic and SVG charts
  favicon.svg
tests/
  test_unit.py         Unit tests
  test_unit_data.py    Unit tests (data layer)
  test_api.py          API and security tests
  e2e_playwright.py    Browser end-to-end checks (optional)
samples/           Sample import CSV files
run.sh / run.bat   Launch scripts
Dockerfile
requirements.txt   No runtime dependencies
```

## Tests

```bash
python3 -m unittest tests.test_unit tests.test_unit_data   # 113 unit tests
python3 -m unittest tests.test_api                          # 73 API tests
python3 tests/e2e_playwright.py                             # 127 E2E checks (Playwright optional)
```

Current results: 113/113 unit tests OK, 73/73 API tests OK, and 127/127 E2E checks PASS, with 0 console errors, 0 external requests, and 0 horizontal overflow at 1440px and 375px viewport widths. The E2E run saves three screenshots under `shots/`.

## Security & Privacy

- **Loopback only**: the server refuses to bind to non-loopback addresses, and every request's `Host` header is validated.
- **Origin checks**: state-changing requests with a mismatched `Origin` header are rejected.
- **Security headers**: a restrictive Content-Security-Policy, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and a `Permissions-Policy` disabling geolocation, camera, and microphone are sent on every response.
- **Request limits**: request bodies are capped at 5 MB, JSON and CSV endpoints validate `Content-Type`, and static files are served from a fixed whitelist so path traversal is not possible.
- **CSV safety**: exported cells that begin with `=`, `+`, `-`, `@`, tab, or carriage return are escaped with a leading apostrophe to prevent spreadsheet formula injection.
- **XSS-safe rendering**: the frontend builds DOM nodes with `textContent` only and never injects server or user data through `innerHTML`.
- **No external requests**: no CDN, web fonts, analytics, or telemetry. All data stays in the local SQLite file.

## Disclaimer

Forecasts and order suggestions are statistical estimates based on the input data provided. They do not guarantee future sales, availability, or profit, and actual demand may differ due to promotions, seasonality, supplier delays, and other factors outside the model. Review quantities, costs, and supplier terms before issuing real purchase orders. StockPilot is not tax, accounting, or legal advice.