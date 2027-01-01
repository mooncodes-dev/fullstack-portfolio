# PolicyGuard v1.0.0

Privacy policy and internal regulation audit studio for B2B SaaS legal and information-security teams.

PolicyGuard is a local-first console that imports five document types—privacy policy, terms of service, internal security policy, outsourcing/overseas-transfer statement, and other internal documents—splits them into clauses, detects cross-document conflicts, proposes amendments as line/word diffs, evaluates a 20-item Personal Information Protection Act (PIPA) checklist, manages evidence, records an audit log, and exports CSV, XLSX, and printable HTML audit reports.

The server binds to the loopback interface only and requires no external packages, accounts, or network access.

## Screenshots

![PolicyGuard desktop dark theme](shots/desktop-dark-1440.png)

![PolicyGuard desktop light theme](shots/desktop-light-1440.png)

![PolicyGuard mobile dark theme](shots/mobile-dark-375.png)

## Key Features

- **7-tab audit console:** Overview, Documents & Clauses, Conflict Detection, Amendment Diff, Checklist, Evidence, and Audit Log.
- **Clause splitting and classification:** Markdown, plain text, and CSV documents are split into preamble, article, and paragraph clauses and classified as collection, use, provision, outsourcing, overseas transfer, destruction, rights, security, officer, contact, or other.
- **Fact extraction:** Retention periods, third-party provision, overseas transfer, outsourcing, destruction, privacy officer, contact, vague expressions, collection source, and security measures are extracted with clause references and source snippets.
- **10 cross-document conflict rules:** Retention, third-party provision, overseas transfer, outsourcing, destruction, missing required items, owner/contact, vague language, version/date, and security-measure checks.
- **Diff-based amendments:** Line-level unified diffs, word-level diffs, change statistics, rationale, severity, approval/rejection, application to the linked clause, and a full status-event history.
- **20-item PIPA checklist:** Automatic pass/partial/fail/not-applicable evaluation with weighted score, coverage, grade, evidence notes, linked clauses/documents, and manual overrides that automatic evaluation does not overwrite.
- **Evidence management:** Evidence type, related checklist item, owner department, collection/expiry dates, status, file upload/download, SHA-256 digest, and byte size.
- **Audit log:** Every state-changing operation records timestamp, actor, action, entity, entity ID, and detail.
- **Exports:** Six CSV files, a 6-sheet XLSX workbook, and a printable HTML audit report.
- **Deterministic sample dataset:** Five fictional B2B SaaS documents with clauses, facts, findings, checklist results, evidence, and amendments for immediate evaluation.

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.10+ standard library only |
| Database | SQLite with WAL journaling and foreign keys enabled |
| Frontend | Vanilla JavaScript SPA, system font stack, pure SVG charts |
| Dependencies | Zero external pip packages; zero CDN or web-font requests |
| XLSX generation | `zipfile` and direct XML generation |
| Binding | Loopback only, default `127.0.0.1:8798` |
| Default database | `policyguard.db` |

## Folder Layout

```text
backend/__init__.py          Package marker
backend/db.py                11-table DDL, CRUD, audit log
backend/parser.py            Markdown/TXT/CSV clause splitting, categories, fact extraction
backend/conflicts.py         10 cross-document conflict rules
backend/diff_engine.py       Line/word diff and amendment state transitions
backend/compliance.py        20-item PIPA checklist evaluation and scoring
backend/exporter.py          CSV injection defense, 6-sheet XLSX, printable HTML report
backend/sample_data.py       Deterministic fictional sample documents, evidence, amendments
backend/server.py            REST API and security guards
frontend/index.html          SPA shell
frontend/styles.css          Black/white editorial theme, dark default and light toggle
frontend/app.js              7-tab vanilla JS application
frontend/favicon.svg         Favicon
tests/test_unit.py           Parser, diff, compliance, exporter, and DB unit tests
tests/test_unit_data.py      Conflict-rule and sample-integration tests
tests/test_api.py            API and security-guard tests
tests/e2e_playwright.py      Browser end-to-end tests
samples/documents_import_sample.csv
samples/evidence_import_sample.csv
README.md / README.en.md / ARCHITECTURE.md / KMONG_LISTING.md
run.sh / run.bat / Dockerfile / requirements.txt
```

## Quick Start

```bash
python3 backend/server.py
```

Or use the launcher scripts:

```bash
./run.sh
```

```bat
run.bat
```

Then open:

```text
http://127.0.0.1:8798
```

### Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `POLICYGUARD_HOST` | `127.0.0.1` | Bind host; loopback use only |
| `POLICYGUARD_PORT` | `8798` | Bind port |
| `POLICYGUARD_DB` | `policyguard.db` | SQLite database file |

Example:

```bash
POLICYGUARD_PORT=8798 POLICYGUARD_DB=policyguard.db python3 backend/server.py
```

## First-Run Walkthrough

1. Start the server and open `http://127.0.0.1:8798`.
2. Click **Load Sample** in the top bar or empty state.
3. Click **Run Analysis** to run conflict detection and checklist evaluation.
4. Review the **Overview** tab for document, clause, fact, finding, amendment, checklist, evidence, and audit counts; severity and rule distributions; checklist score; and recent audit activity.
5. Open **Documents & Clauses** to inspect document metadata, clauses, extracted facts, category filters, and clause search.
6. Open **Conflict Detection** to filter findings by severity, status, rule, or document; resolve, ignore, or reopen findings; or create an amendment draft from a finding.
7. Open **Amendment Diff** to review original/proposed text, unified and word diffs, statistics, and status history, then propose, approve, reject, apply, reopen, or delete amendments.
8. Open **Checklist** to review all 20 PIPA items, rerun evaluation, change status manually, and save evidence notes.
9. Open **Evidence** to add, edit, delete, upload, and download evidence files.
10. Open **Audit Log** to filter recorded actions by action, entity, and limit.
11. Export the audit results as CSV, XLSX, or HTML from the top bar.

## Tabs

| Tab | Purpose |
|---|---|
| Overview | Company profile, KPI counts, severity/rule/category/document-type distributions, checklist score and grade, evidence status, recent audit log, last analysis time |
| Documents & Clauses | Document list and detail, clause table, extracted facts, clause search, category filter, file import, text-paste registration, document deletion |
| Conflict Detection | Rule list, finding table with evidence and recommendations, severity/status/rule/document filters, resolve/ignore/reopen, amendment draft creation |
| Amendment Diff | Amendment list and detail, original/proposed text, unified diff, word diff, statistics, status history, lifecycle actions |
| Checklist | 20 PIPA items, article, category, weight, status, evaluation reason, evidence note, linked document/clause, manual override |
| Evidence | Evidence table, status/type filters, create/edit/delete, file upload/download |
| Audit Log | Timestamp, actor, action, entity, entity ID, detail, action/entity/limit filters |

## Conflict Rules

| Rule code | Name | Severity | Description |
|---|---|---|---|
| `RET-001` | Retention-period mismatch | HIGH | Retention or preservation periods differ across documents. |
| `PROV-001` | Third-party provision mismatch | CRITICAL | One document states that personal information is not provided to third parties while another states that it is provided. |
| `OVER-001` | Overseas-transfer disclosure gap | CRITICAL / HIGH | The privacy policy omits overseas transfer disclosed elsewhere, or omits required country, timing, method, recipient, or contact details. |
| `OUT-001` | Outsourcing disclosure gap | HIGH | The privacy policy omits outsourcing disclosed in another document. |
| `DEST-001` | Destruction-method mismatch | HIGH | Destruction method or timing differs after normalization. |
| `MISS-001` | Missing required privacy-policy item | HIGH | A required privacy-policy disclosure item is absent. |
| `OWN-001` | Privacy officer/contact mismatch | MEDIUM | The representative privacy officer or contact value differs across documents. |
| `VAG-001` | Vague expression | LOW / MEDIUM | A clause contains a vague expression; one match is LOW and two or more matches are MEDIUM, capped at 25 findings. |
| `VER-001` | Version/date inconsistency | MEDIUM | Revision date is later than the effective date, or version order and effective-date order disagree within a document type. |
| `SEC-001` | Missing security measures | HIGH | A required security measure appears in none of the active documents. |

Archived documents are excluded from detection. Duplicate findings are removed, and results are sorted by severity, rule code, and ID.

## PIPA Checklist

The checklist contains exactly 20 items, `PIPA-01` through `PIPA-20`. Each item has a statutory article reference, title, description, category, weight of `5.0`, severity if missing, status, evaluation reason, evidence note, and optional linked clause/document.

Statuses are `pass`, `partial`, `fail`, `na`, and `not_assessed`.

- Score excludes `na` and `not_assessed` items from the denominator.
- Coverage is the percentage of all 20 items that have been assessed.
- Grades are `A`, `B`, `C`, `D`, and `F`.
- Manual overrides are preserved when automatic evaluation runs again.

## Amendment Lifecycle

```text
draft -> proposed -> approved -> applied
                  -> rejected -> draft
         approved -> rejected
         applied  -> terminal
```

| From | Allowed transitions |
|---|---|
| `draft` | `proposed` |
| `proposed` | `approved`, `rejected` |
| `approved` | `applied`, `rejected` |
| `rejected` | `draft` |
| `applied` | None |

Applying an amendment updates the linked clause body with the proposed text. Applied amendments cannot be deleted. Invalid transitions return HTTP `409`.

## Export Formats

| Format | Contents |
|---|---|
| `policyguard-findings.csv` | Conflict findings |
| `policyguard-clauses.csv` | Clauses |
| `policyguard-checklist.csv` | PIPA checklist items |
| `policyguard-amendments.csv` | Amendments |
| `policyguard-evidence.csv` | Evidence records |
| `policyguard-facts.csv` | Extracted document facts |
| `policyguard-audit-report.xlsx` | 6 sheets: Summary, Documents, Conflicts, Checklist, Amendments, Evidence |
| `policyguard-audit-report.html` | Printable HTML audit report with no external references |

CSV exports use UTF-8 BOM, CRLF line endings, and formula-injection defense. XLSX sheet names are limited to 31 characters and stripped of forbidden characters. HTML output escapes special characters. Every export is recorded in the export history.

## REST API Summary

All API paths use the `/api` prefix. JSON errors use `{"error":{"code":"...","message":"..."}}`.

| Area | Endpoints |
|---|---|
| Health and summary | `GET /api/health`, `GET /api/summary` |
| Settings | `GET /api/settings`, `PUT /api/settings` |
| Sample, reset, analysis | `POST /api/sample/load`, `POST /api/reset`, `POST /api/analysis/run` |
| Documents | `GET/POST /api/documents`, `GET/PUT/DELETE /api/documents/<id>`, `POST /api/documents/import` |
| Clauses and facts | `GET /api/clauses`, `GET /api/facts` |
| Conflicts and findings | `GET /api/conflicts/rules`, `GET /api/findings`, `GET/PATCH /api/findings/<id>` |
| Amendments | `GET/POST /api/amendments`, `GET/PUT/DELETE /api/amendments/<id>`, `POST /api/amendments/<id>/transition`, `GET /api/amendments/<id>/diff`, `POST /api/amendments/from-finding/<finding_id>` |
| Checklist | `GET /api/checklist`, `POST /api/checklist/evaluate`, `PATCH /api/checklist/<item_code>`, `GET /api/checklist/summary` |
| Evidence | `GET/POST /api/evidence`, `GET/PUT/DELETE /api/evidence/<id>`, `POST/GET /api/evidence/<id>/file` |
| Audit and export history | `GET /api/audit`, `GET /api/exports/history` |
| Exports | `GET /api/export/findings.csv`, `GET /api/export/clauses.csv`, `GET /api/export/checklist.csv`, `GET /api/export/amendments.csv`, `GET /api/export/evidence.csv`, `GET /api/export/facts.csv`, `GET /api/export/report.xlsx`, `GET /api/export/report.html` |

`GET /api/health` returns exactly:

```json
{"status":"ok","version":"1.0.0"}
```

## Security Design

- **Loopback binding:** The server is designed for `127.0.0.1` local execution only.
- **Six security headers on every response:**
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Referrer-Policy: no-referrer`
  - `Permissions-Policy: camera=(), microphone=(), geolocation=()`
  - `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'`
  - `Cache-Control: no-store` for API responses and `no-cache` for static files
- **Host guard:** `Host` must be `127.0.0.1`, `127.0.0.1:<port>`, `localhost`, or `localhost:<port>`; otherwise HTTP `403`.
- **Origin guard:** When present, `Origin` must be the matching loopback HTTP origin; otherwise HTTP `403`.
- **Content-Type guard:** `POST`, `PUT`, and `PATCH` require `application/json`; otherwise HTTP `415`.
- **Body limit:** Request bodies over `5,000,000` bytes return HTTP `413`.
- **Method guard:** Only `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, and `DELETE` are allowed; otherwise HTTP `405`.
- **Static whitelist:** Only `/`, `/index.html`, `/styles.css`, `/app.js`, and `/favicon.svg` are served. Path traversal and encoded traversal attempts return HTTP `404`.
- **Safe DOM rendering:** The frontend uses `textContent`, `createElement`, and `createElementNS`; it does not use `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, or `new Function`.
- **CSV formula-injection defense:** Cells beginning with `=`, `+`, `-`, `@`, tab, carriage return, or `|`, including after leading whitespace, are prefixed with a single quote.
- **Upload filename normalization:** Directory components, parent-path markers, and control characters are removed before storage. Uploaded files are stored under an `uploads` directory beside the database with an evidence-ID prefix, SHA-256 digest, and byte size.
- **Error hygiene:** Error responses do not expose stack traces, SQL, filesystem paths, document originals, or secrets.

## Sample Dataset

Loading the deterministic sample produces:

| Item | Count / result |
|---|---:|
| Documents | 5 |
| Clauses | 43 |
| Extracted facts | 45 |
| Findings | 25 |
| Checklist items | 20 |
| Evidence records | 14 |
| Amendments | 5 |
| Checklist score | 81.2 |
| Checklist grade | B |
| Checklist coverage | 100.0% |

Finding severity distribution: `CRITICAL` 3, `HIGH` 10, `MEDIUM` 4, `LOW` 8. All 10 conflict rules produce at least one finding in the sample.

Checklist result distribution: `pass` 13, `partial` 0, `fail` 3, `na` 4, `not_assessed` 0.

Evidence status distribution: `valid` 8, `expiring` 2, `expired` 2, `missing` 2.

Sample amendments cover all five lifecycle states: `draft`, `proposed`, `approved`, `rejected`, and `applied`.

Reloading the sample while data exists returns HTTP `409` unless reset is requested. Reset reloads the same deterministic dataset without duplicate accumulation.

## Tests

```bash
python3 -m unittest tests.test_unit
python3 -m unittest tests.test_unit_data
python3 -m unittest tests.test_api
python3 -m unittest discover -s tests -p "test_*.py"
python3 tests/e2e_playwright.py
```

- Unit and API tests use only `unittest` and the Python standard library.
- API tests start the server on `127.0.0.1` with an ephemeral port and a temporary database.
- Playwright E2E tests verify sample loading, all 7 tabs, analysis, finding status changes, amendment transitions, checklist evaluation, theme toggling, desktop and 375px mobile layout without horizontal overflow, zero console errors, zero page errors, and zero external requests.

## Docker

```bash
docker build -t policyguard:1.0.0 .
docker run --rm -p 127.0.0.1:8798:8798 policyguard:1.0.0
```

The image uses a Python 3.12 slim base, installs no external packages, and runs with `POLICYGUARD_HOST=0.0.0.0`, `POLICYGUARD_PORT=8798`, `POLICYGUARD_DB=/data/policyguard.db`, and `POLICYGUARD_ALLOW_REMOTE=1` so published container ports work; the server requires `POLICYGUARD_ALLOW_REMOTE=1` for any non-loopback bind and otherwise forces `127.0.0.1`. Always publish the port to loopback only (`-p 127.0.0.1:8798:8798`) because the API has no authentication, and mount a volume at `/data` when persistence is required.

## Disclaimer

PolicyGuard provides automated analysis only; not a substitute for legal advice. Final decisions require review by qualified legal and information-security professionals.

## License / Contact

License: `<license placeholder>`

Contact: `<contact placeholder>`
