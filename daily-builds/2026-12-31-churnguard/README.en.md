# ChurnGuard v1.0.0

A B2B SaaS onboarding, customer churn prediction, and retention automation console.

ChurnGuard combines health scoring, RFM segmentation, cohort retention, churn signal detection, and playbook automation in a single local web application. It is built with Python 3.10+ standard library only, SQLite in WAL mode, and a vanilla JavaScript single-page application. It uses no external pip packages, no external CDN, and no webfonts, and it binds to the loopback interface only.

## Features

The interface provides seven tabs.

| Tab | Purpose |
|---|---|
| Overview | Health distribution, average health, active MRR, risk MRR, and headline counts |
| Accounts | Account list and detail, filtering by grade, segment, plan, RFM segment, and search text, plus sorting |
| Cohorts | Monthly and weekly cohort retention, including active-account retention and MRR retention |
| Signals | Nine churn signal types, severity filtering, acknowledgement, and signal analysis runs |
| Risk | Risk score and risk tier by account, filtered by tier and signal code |
| Playbooks | Nine retention playbooks, automatic assignment, run status transitions, and activity history |
| Data | CSV import, sample data, exports, audit log, and scoring parameter settings |

Additional capabilities:

- Health score from five components: usage, seats, payment, tickets, and onboarding.
- RFM score and seven RFM segments: `champions`, `loyal`, `at_risk`, `hibernating`, `potential`, `new`, and `needs_attention`.
- Monthly cohorts `P0` to `P11` and weekly cohorts `W0` to `W11`, each showing the latest 12 cohorts.
- CSV import for six datasets with Korean and English header aliases.
- CSV, XLSX, and HTML exports, including a seven-sheet workbook and per-account HTML reports.
- Pure-black dark theme `#0A0A0A` by default, with a white light theme toggle, black-and-white minimal editorial design, tabular numbers, and pure SVG charts.

## Requirements

- Python 3.10 or later for direct execution. No external pip packages are required.
- A modern web browser.
- Docker is optional. The Docker image uses `python:3.12-slim`.
- The application is designed for local use on `127.0.0.1` only.

## Quick Start

On macOS or Linux:

```bash
./run.sh
```

On Windows:

```bat
run.bat
```

Or run the server directly:

```bash
python3 backend/server.py --host 127.0.0.1 --port 8797 --db churnguard.db
```

Or use Docker:

```bash
docker build -t churnguard .
docker run --rm -p 8797:8797 churnguard
```

The Docker configuration uses port `8797` and stores the database at `/data/churnguard.db`.

After starting the server, open:

```text
http://127.0.0.1:8797
```

To explore the product with the bundled deterministic sample dataset, use the sample data button in the application. Sample data can also be seeded or reset through `POST /api/sample/seed` and `POST /api/sample/reset`.

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `CHURNGUARD_HOST` | `127.0.0.1` | Host interface to bind. The security model is loopback-only. |
| `CHURNGUARD_PORT` | `8797` | HTTP port. |
| `CHURNGUARD_DB` | `churnguard.db` | SQLite database file path. In Docker, the database is `/data/churnguard.db`. |

The application version is `VERSION = "1.0.0"`.

## Sample Data

The sample dataset is deterministic, uses seed `20261231`, and generates dates relative to the current day.

| Dataset | Count |
|---|---:|
| Accounts | 80 total: 70 active, 10 churned |
| Usage rows | 14,993 |
| Invoices | 552 |
| Tickets | 173 |
| Users | 395 |
| Onboarding milestones | 480 |
| Signals | 91 |
| Playbook runs | 89 |

Measured sample results:

- Health grades: `HEALTHY` 41, `WATCH` 24, `AT_RISK` 4, `CRITICAL` 1.
- Average health score: 75.7.
- Active customer MRR: KRW 103,288,000.
- Risk tiers: `CRITICAL` 3, `HIGH` 5, `MEDIUM` 13, `LOW` 27, `HEALTHY` 22.
- Risk MRR for `CRITICAL` plus `HIGH`: KRW 12,221,000.
- Signal counts: `USAGE_DROP` 12, `PAYMENT_FAILED` 10, `CHAMPION_LEFT` 11, `ONBOARDING_STALL` 9, `SEAT_CONTRACTION` 19, `TICKET_SPIKE` 6, `RENEWAL_APPROACHING` 3, `LOW_ENGAGEMENT` 19, `CSAT_LOW` 2.
- Monthly cohort average retention (%): `[100.0, 100.0, 100.0, 98.0, 95.0, 91.2, 93.5, 91.5, 92.2, 94.4, 72.0, 71.4]`.
- Weekly cohort average retention (%): `[100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 92.5, 91.7, 90.6, 96.4, 86.1]`.

## Health Score, RFM and Risk Score

### Health score

The health score is the weighted sum of five component scores, rounded to one decimal place. Default weights are usage `0.25`, seats `0.20`, payment `0.20`, tickets `0.15`, and onboarding `0.20`. `normalize_params` clamps each weight to `0.0` to `1.0` and normalizes the weights so that they sum to `1.0`.

- Usage: based on active days in the recent 30-day window, adjusted by the session trend against the previous window.
- Seats: latest active seats in the recent 30 days divided by licensed seats, capped at 100.
- Payment: starts at 100, with deductions for recent failed invoices, overdue open invoices, and other open invoices. Accounts with no invoices receive 60.
- Tickets: starts at 100, with deductions for open urgent and high-priority tickets, tickets open for more than 14 days, and four or more tickets in the recent 30 days. When a 90-day CSAT average exists, the ticket score blends the base score and CSAT score.
- Onboarding: completed milestones divided by total milestones, multiplied by 100. Accounts with no milestones receive 50.0. The six milestones are `M1_KICKOFF` (3 days), `M2_WORKSPACE` (7), `M3_DATA_IMPORT` (14), `M4_FIRST_WORKFLOW` (21), `M5_TEAM_INVITE` (30), and `M6_VALUE_REVIEW` (45).

Health grades:

| Grade | Health score |
|---|---:|
| `HEALTHY` | 75 or higher |
| `WATCH` | 50 or higher |
| `AT_RISK` | 30 or higher |
| `CRITICAL` | Below 30 |

### RFM

- Recency: days since last activity. `<=2` scores 5, `<=7` scores 4, `<=14` scores 3, `<=30` scores 2, otherwise 1. No activity scores 1.
- Frequency: active days in the recent 30 days. `>=20` scores 5, `>=14` scores 4, `>=8` scores 3, `>=3` scores 2, otherwise 1.
- Monetary: MRR. `>=2,000,000` scores 5, `>=800,000` scores 4, `>=300,000` scores 3, `>=100,000` scores 2, `>0` scores 1, and `0` scores 0.
- `rfm_score = (R + F + M) / 15 * 100`.
- Segments: `champions`, `loyal`, `at_risk`, `hibernating`, `potential`, `new`, `needs_attention`.

### Churn signals

Severity points are `CRITICAL` 30, `HIGH` 20, `MEDIUM` 10, and `LOW` 5.

| Code | Name | Condition | Severity |
|---|---|---|---|
| `USAGE_DROP` | Usage drop | Previous 14-day sessions `>=20` and recent 14-day sessions `<=` previous `* (1 - 0.40)` | Ratio `<=0.25` or recent 0: `CRITICAL`; `<=0.40`: `HIGH`; otherwise `MEDIUM` |
| `PAYMENT_FAILED` | Payment failed | Failed invoice in the recent 60 days or overdue open invoice | Two or more failed in 60 days: `CRITICAL`; failed in recent 30 days or overdue 15+ days: `HIGH`; otherwise `MEDIUM` |
| `CHAMPION_LEFT` | Champion left | Champion `left_at` within 60 days | `HIGH`; no active champion and account age 30+ days: `MEDIUM` |
| `ONBOARDING_STALL` | Onboarding stall | Account age 30+ days, completion below 100%, and an overdue milestone | Below 34%: `HIGH`; below 67%: `MEDIUM`; otherwise `LOW` |
| `SEAT_CONTRACTION` | Seat contraction | `seats_licensed >= 3` and seat utilization below 50% | Below 25%: `HIGH`; otherwise `MEDIUM` |
| `TICKET_SPIKE` | Support issue spike | Open urgent ticket, or recent 14-day tickets `>= max(3, 2 * previous 14 days)` | Urgent: `HIGH`; spike: `MEDIUM` |
| `RENEWAL_APPROACHING` | Renewal approaching | Renewal in 0 to 45 days and health below 60 | Health below 40: `HIGH`; otherwise `MEDIUM` |
| `LOW_ENGAGEMENT` | Low engagement | Account age 14+ days and recent 30-day active days `<=6` | 0 days: `HIGH`; otherwise `MEDIUM` |
| `CSAT_LOW` | Low satisfaction | Recent 90-day average CSAT `<=2.5` | `<=1.5`: `MEDIUM`; otherwise `LOW` |

### Risk score

```text
risk_score = round(min(100, 0.5 * (100 - health_score) + 0.5 * min(100, sum(severity_points))), 1)
```

Risk tiers:

| Tier | Risk score |
|---|---:|
| `CRITICAL` | 65 or higher |
| `HIGH` | 45 or higher |
| `MEDIUM` | 25 or higher |
| `LOW` | 15 or higher |
| `HEALTHY` | Below 15 |

Risk thresholds can be adjusted through `normalize_params`: `critical` from 45 to 95, `high` from 25 to `critical - 5`, and `medium` from 5 to `high - 5`.

### Cohorts

Monthly cohorts use the signup month (`YYYY-MM`) and periods `P0` to `P11`. Weekly cohorts use the Monday-start signup week (`YYYY-MM-DD`) and periods `W0` to `W11`. Each view shows the latest 12 cohorts. An account is active in a period when it has at least one usage row in that period with `active_seats > 0`. Retention percentage is active accounts divided by cohort size, multiplied by 100. MRR retention is active-account MRR divided by initial MRR, multiplied by 100. Future periods are `null`.

## Playbooks

| Code | Name | Trigger | Owner role | SLA (days) | Priority |
|---|---|---|---|---:|---|
| `PB-USAGE-DROP` | Usage drop recovery playbook | `USAGE_DROP` | CSM | 3 | urgent |
| `PB-PAYMENT-FAIL` | Payment failure response playbook | `PAYMENT_FAILED` | Finance | 2 | urgent |
| `PB-CHAMPION-LEFT` | Champion rediscovery playbook | `CHAMPION_LEFT` | CSM | 5 | high |
| `PB-ONBOARD-STALL` | Onboarding restart playbook | `ONBOARDING_STALL` | CSM | 7 | high |
| `PB-SEAT-CONTRACT` | Seat contraction defense playbook | `SEAT_CONTRACTION` | CSM | 7 | medium |
| `PB-TICKET-SPIKE` | Support issue urgent review playbook | `TICKET_SPIKE` | Support | 3 | high |
| `PB-RENEWAL-RISK` | Renewal preparation playbook | `RENEWAL_APPROACHING` | CSM | 14 | medium |
| `PB-LOW-ENGAGE` | Activation campaign playbook | `LOW_ENGAGEMENT` | CSM | 10 | medium |
| `PB-CSAT-LOW` | Satisfaction recovery playbook | `CSAT_LOW` | Support | 7 | low |

Auto-assign rules:

- Only signals with severity `CRITICAL`, `HIGH`, or `MEDIUM` are auto-assigned.
- Assignment is skipped when an open, in-progress, or waiting run already exists for the same account and `signal_code`.
- The assignee is the account `csm_owner` when present; otherwise the playbook `owner_role` is used.
- `due_date` is today plus `sla_days`.
- Run codes use the format `RUN-YYYYMMDD-NNN`, and activity is recorded in `playbook_activity`.

Status transitions:

```text
open -> in_progress | dismissed
in_progress -> waiting | done | dismissed
waiting -> in_progress | done | dismissed
done, dismissed: terminal
```

## CSV Import Format

CSV import accepts raw CSV request bodies through `POST /api/import/accounts`, `POST /api/import/usage`, `POST /api/import/invoices`, `POST /api/import/tickets`, `POST /api/import/milestones`, and `POST /api/import/users`.

- Encoding is auto-detected: UTF-8 BOM (`utf-8-sig`), UTF-8, CP949, and EUC-KR.
- Delimiter is auto-detected: comma, semicolon, or tab.
- Headers support Korean and English aliases.
- The maximum import size is 20,000 rows.
- Row-level errors are returned as a list.

Canonical example headers, with Korean aliases shown as supplied in the sample format:

| Dataset | Example headers |
|---|---|
| accounts | `계정코드,고객명,업종,세그먼트,플랜,MRR,라이선스좌석,담당자,가입일,갱신일` |
| usage | `계정코드,사용일,활성좌석,세션,핵심행동,API호출` |
| invoices | `계정코드,청구번호,청구일,납기일,금액,상태,결제일` |
| tickets | `계정코드,티켓번호,제목,분류,우선순위,상태,개설일,종료일,만족도` |
| milestones | `계정코드,마일스톤코드,마일스톤명,순서,목표일,완료일` |
| users | `계정코드,이름,역할,챔피언여부,참여일,이탈일` |

English aliases are also mapped to the same fields. Sample CSV downloads are available at `GET /api/samples/accounts.csv`, `GET /api/samples/usage.csv`, and `GET /api/samples/invoices.csv`.

## Exports

Available exports:

- `GET /api/export/accounts.csv`
- `GET /api/export/signals.csv`
- `GET /api/export/cohorts_monthly.csv`
- `GET /api/export/cohorts_weekly.csv`
- `GET /api/export/playbook_runs.csv`
- `GET /api/export/workbook.xlsx` — seven-sheet XLSX workbook.
- `GET /api/export/runs.xlsx` — playbook runs workbook.
- `GET /api/export/report.html` — overall HTML report.
- `GET /api/export/accounts/<id>/report.html` — per-account HTML report.

CSV exports defend against spreadsheet formula injection. `csv_safe` prefixes a single quote to values that, after leading whitespace, begin with `=`, `+`, `-`, `@`, tab, or carriage return. XLSX cells are written as `inlineStr`.

## Tests

Run the unit and API/security tests with Python's standard test tooling against the files in `tests/`, and run the browser checks with the Playwright end-to-end script:

```bash
python3 -m unittest discover -s tests -p "test_unit*.py"
python3 -m unittest tests.test_api
python3 tests/e2e_playwright.py
```

Measured results as of 2026-12-31:

- Unit tests: `tests/test_unit.py` 70 tests plus `tests/test_unit_data.py` 45 tests, for 115/115 OK.
- API and security tests: `tests/test_api.py`, 58/58 OK.
- End-to-end tests: `tests/e2e_playwright.py`, 83/83 PASS in Playwright Chromium headless at 1440x900 and 375x812, covering all seven tabs, with zero console errors, zero page errors, zero external requests, and zero horizontal overflow.
- Total: 173 unit/API tests plus 83 E2E checks.

## Project Structure

The codebase totals 10,156 lines.

```text
backend/
  __init__.py        (0)
  db.py              (1,153) 12-table DDL and indexes, CRUD, audit log, settings, counts
  scoring.py         (537)   normalize_params, rfm_scores, component_scores,
                             compute_health, build_health_report, saved_params
  cohort.py          (193)   week_monday, cohort_key, build_cohort, cohort_analysis
  signals.py         (413)   SIGNAL_CODES (9), SEVERITY_POINTS, detect_signals,
                             risk_tier, build_risk, run_risk_analysis
  playbooks.py       (395)   DEFAULT_PLAYBOOKS (9), TRANSITIONS, seed_playbooks,
                             list_playbooks, can_transition, allowed_transitions,
                             auto_assign, transition_run, update_run_fields,
                             runs_overview, run_detail
  exporter.py        (780)   csv_safe, build_csv, CSV builders, build_xlsx,
                             workbook_bytes (7 sheets), runs_workbook_bytes,
                             build_report_html, account_report_html
  parsers.py         (421)   decode_csv and six CSV parsers
  sample_data.py     (494)   seed_sample_data and sample CSV builders
  server.py          (840)   ThreadingHTTPServer, REST API, security guards,
                             static file whitelist
frontend/
  index.html         (481)
  styles.css         (552)
  app.js             (1,281)
  favicon.svg        (7)
tests/
  test_unit.py       (799, 70 tests)
  test_unit_data.py  (625, 45 tests)
  test_api.py        (796, 58 tests)
  e2e_playwright.py  (389, 83 checks)
README.md
README.en.md
ARCHITECTURE.md
KMONG_LISTING.md
run.sh
run.bat
Dockerfile
requirements.txt
.gitignore
.dockerignore
samples/*.csv
shots/desktop-dark-1440.png
shots/desktop-light-1440.png
shots/mobile-dark-375.png
```

The 12 database tables are `accounts`, `account_users`, `usage_daily`, `invoices`, `onboarding_milestones`, `tickets`, `signals`, `playbooks`, `playbook_runs`, `playbook_activity`, `audit_log`, and `settings`.

Main REST endpoints include `GET /api/health`, `GET /api/meta`, `GET /api/overview`, account CRUD under `/api/accounts`, `GET /api/cohorts?periods=2..18`, signal and risk endpoints under `/api/signals` and `/api/risk`, playbook endpoints under `/api/playbooks`, CSV import under `/api/import/*`, exports under `/api/export/*`, `GET /api/audit?limit=1..500`, `PUT /api/params`, and sample downloads under `/api/samples/*`.

## Security

- Loopback-only binding to `127.0.0.1`. A Host guard returns 403 for hosts other than `127.0.0.1`, `localhost`, and `::1`.
- Every response includes a Content Security Policy (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and a Permissions-Policy header.
- Write requests require an Origin that matches the Host; otherwise the request returns 403.
- Request bodies are limited to 5 MB, returning 413 when exceeded. JSON and CSV Content-Type values are validated, returning 415 for invalid JSON content type.
- Static files are served from a whitelist only: `/`, `/index.html`, `/styles.css`, `/app.js`, and `/favicon.svg`. Other paths return 404, preventing path traversal.
- The frontend does not use `innerHTML`; it uses `textContent`, `createElement`, and `createElementNS` only, reducing XSS risk.
- CSV exports include formula-injection defense through `csv_safe`, and XLSX exports use `inlineStr`.
- Major changes are recorded in the `audit_log` table.
- A public security scan found zero API keys, email addresses, phone numbers, private IP addresses, workspace paths, and internal service names.

## Limitations and Disclaimer

ChurnGuard is a local decision-support console. Health scores, RFM segments, cohort retention, churn signals, risk scores, and playbook assignments are computed from the data imported into the local SQLite database and from the scoring rules described above. They do not guarantee retention, revenue, churn reduction, or any specific business outcome. Review the underlying account data and business context before acting on a signal or playbook run.

The application is designed for loopback-only local use. Do not expose it directly to untrusted networks without adding an appropriate authentication, authorization, transport-security, and deployment review layer.

## License

No license terms are stated in the measured facts for ChurnGuard v1.0.0.