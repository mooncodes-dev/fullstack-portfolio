# SiteLedger v1.0.0 아키텍처

## 1. 개요·설계 원칙

SiteLedger는 인테리어·건설 시공사, 리모델링 업체, 소형 건설사의 견적·공정·변경관리를 로컬에서 처리하는 B2B 데스크톱형 웹 워크벤치다. Python 3.10+ 표준 라이브러리만 사용하며 외부 pip 패키지, CDN, 웹폰트가 없다. XLSX도 `zipfile`과 XML 직접 생성으로 만든다. 데이터는 SQLite(WAL)에 저장하고 프론트엔드는 바닐라 JS 단일 SPA다.

- **로컬 퍼스트**: 기본 주소 `http://127.0.0.1:8795`, 루프백 바인딩 강제. 인증·멀티테넌시 없는 단일 사용자 도구이며 인터넷 노출용 SaaS가 아니다.
- **무의존성**: 백엔드·프론트엔드 모두 외부 패키지 0. 설치 없이 `./run.sh`(macOS/Linux), `run.bat`(Windows), Docker로 실행한다.
- **단일 출처 계산**: `estimator`, `scheduler`, `change_order`, `procurement`, `parsers`는 DB·파일 IO 없는 순수 함수 모듈이다. 같은 입력이면 항상 같은 결과를 내며, 반올림은 `Decimal` + `ROUND_HALF_UP`(음수는 절대값 기준 대칭)으로 통일한다.
- **DB 접근 일원화**: SQLite 접근은 `db.py`만 수행한다. 도메인 모듈은 dict를 받아 dict를 반환한다.
- **얇은 HTTP 어댑터**: `server.py`는 라우팅, 요청 가드, 입력 검증 위임, 오류 매핑, 정적 파일 제공만 담당하고 도메인 계산을 직접 하지 않는다.
- **방어 기본값**: XSS 이스케이프, CSV 수식 인젝션 방어, SQL 플레이스홀더, 본문 크기 상한을 모든 경로에 적용한다.

## 2. 시스템 구성도

```text
┌──────────────────────────────────────────────────────────────┐
│ 브라우저 (바닐라 JS SPA, 7탭)                                  │
│ frontend/index.html · styles.css · app.js · favicon.svg      │
└───────────────────────────┬──────────────────────────────────┘
                            │ HTTP (127.0.0.1:8795, JSON REST)
┌───────────────────────────▼──────────────────────────────────┐
│ backend/server.py — ThreadingHTTPServer + Router (49 라우트)  │
│ 요청 가드(Host/Origin/Content-Type) · 오류 매핑 · 정적 화이트리스트 │
└──────┬──────────────┬──────────────┬──────────────┬──────────┘
       │              │              │              │
┌──────▼─────┐ ┌──────▼─────┐ ┌──────▼──────┐ ┌─────▼───────┐
│ estimator  │ │ scheduler  │ │change_order │ │ procurement │
│ BOM·일위대가│ │ CPM·간트   │ │ VO·리스크·MC │ │ PO·CSV/HTML │
│ 롤업·할증   │ │ 캘린더     │ │ 의사결정     │ │ XLSX·JSON   │
└──────┬─────┘ └──────┬─────┘ └──────┬──────┘ └─────┬───────┘
       │        parsers (안전 CSV 가져오기)          │
┌──────▼───────────────────────────────────────────▼──────────┐
│ backend/db.py — 스키마·CRUD·audit·meta (SQLite WAL)          │
│ backend/sample_data.py — samples/*.json 로더                 │
└───────────────────────────┬──────────────────────────────────┘
                            ▼
              siteledger.db (WAL) · samples/*.json|csv
```

## 3. 데이터 모델

테이블 11개: `projects`, `unit_prices`, `bom_items`, `schedule_tasks`, `schedule_deps`, `change_orders`, `risks`, `purchase_orders`, `vendors`, `audit_logs`, `meta`.

| 테이블 | 주요 컬럼 | 관계·제약 |
|---|---|---|
| `projects` | code, name, client, site, kind, contract_amount, vat/overhead/profit/contingency_rate, start_date, work_weekdays, holidays, note | 루트 엔티티 |
| `bom_items` | project_id, zone, trade, code, name, spec, unit, calc_type, length/width/height_mm, count, manual_qty, waste_rate, net_qty, order_qty, unit_price, amount, sort_order | project CASCADE 삭제 |
| `unit_prices` | project_id(nullable), code, name, trade, unit, material/labor/equipment/expense_cost, direct_cost, overhead/profit_rate·cost, unit_price, breakdown_json | project_id NULL이면 공용 라이브러리 |
| `schedule_tasks` | project_id, code, name, trade, duration_days, progress_pct, status, assignee, crew_size, sort_order | project CASCADE |
| `schedule_deps` | project_id, pred_code, succ_code, dep_type(FS/SS/FF/SF), lag_days | 작업 코드 참조 |
| `change_orders` | project_id, vo_no, title, reason, requested_by, status, submitted/decided_date, schedule_impact_days, items_json, direct_delta, overhead/profit_cost, subtotal, vat, total_amount | project CASCADE |
| `risks` | project_id, name, category, vo_no, probability, cost_impact, schedule_impact_days, mitigation, owner, status | vo_no는 VO 번호 참조 |
| `purchase_orders` | project_id, po_no, vendor, trade, issue/due_date, status, items_json, subtotal, vat, total | items는 발주 시점 스냅샷 |
| `vendors` | project_id(nullable), name, trade, contact_name, phone, email, lead_time_days | NULL이면 공용 벤더 |
| `audit_logs` | project_id, ts, actor, action, entity, entity_id, detail_json | 변경 이력, 최신순 조회 |
| `meta` | key, value | schema_version 등 |

- **부분 UNIQUE 인덱스**: `ux_bom_project_code`는 코드가 비어 있지 않은 BOM 항목에 한해 프로젝트 내 코드 중복을 막는다. `unit_prices`도 프로젝트 항목과 공용 라이브러리 항목을 구분해 같은 범위 내 코드 유일성을 보장한다.
- **JSON 컬럼 규약**: `projects.work_weekdays`·`holidays`, `unit_prices.breakdown_json`, `change_orders.items_json`, `purchase_orders.items_json`, `audit_logs.detail_json`은 JSON 문자열로 저장하고 `db.py`가 파싱해 dict/list로 노출한다. API 응답에서는 `items`, `breakdown`, `detail` 키로 제공한다.
- 금액은 KRW 정수(부가세 별도 기준), 비율은 0~1 소수로 저장한다.

## 4. 모듈별 책임과 공개 API

### `db.py` — SQLite WAL 스키마·CRUD·audit·meta
연결마다 WAL, 외래키, busy_timeout을 설정한다. 스레드 간 연결 공유는 금지하고 요청별 연결을 쓴다.
주요 API: `connect(db_path)`, `init_db(db_path)`, `now_iso()`, `today_kst()`, `get_meta/set_meta`, `audit(...)`, `list_audit(...)`, 엔티티별 `create_/get_/list_/update_/delete_` (project, bom, unit_price, task, dep, vo, risk, vendor, po). `list_unit_prices`는 `(프로젝트 항목, 공용 라이브러리)` 튜플, `list_vendors`는 프로젝트+공용 벤더를 반환한다.

### `estimator.py` — BOM 물량 산출·일위대가·롤업·할증 시뮬레이션
`calc_net_qty(calc_type, length_mm, width_mm, height_mm, count, manual_qty) -> Decimal`, `calc_order_qty(net_qty, waste_rate, unit)`, `compute_bom_item(item) -> {net_qty, order_qty, amount, warnings}`, `validate_bom_item(item) -> list[str]`, `compute_unit_price(payload) -> {material/labor/equipment/expense_cost, direct_cost, overhead/profit_rate·cost, unit_price, breakdown}`, `project_rollup(project, bom_items) -> {bom_total, overhead/profit/contingency_cost, supply_amount, vat, total_amount, contract_delta, margin_amount, margin_rate}`, `simulate_waste(items, extra_waste, multiplier, trade)`, `summarize_bom(items) -> {total_amount, by_trade, by_zone, by_unit}`.

### `scheduler.py` — WBS 간트·CPM·작업일 캘린더
`compute_schedule(tasks, deps, start_date, work_weekdays, holidays, deadline_offset) -> {tasks(es/ef/ls/lf/float/is_critical/날짜), critical_path, duration_days, has_cycle, warnings, progress, timeline_unit}`, `validate_task`, `validate_dep`, `rollup_progress`, `offset_to_date`, `date_offset_index`, `is_workday`.

### `change_order.py` — VO diff·리스크·몬테카를로·의사결정
`compute_vo_item(item)`, `compute_vo(vo, project)`, `summarize_vos(project, vos) -> {baseline_supply, approved/pending/rejected_subtotal, revised_supply/total, delta_pct, alerts, status_counts}`, `summarize_risk(risk) -> {expected_cost, exposure, score, tier, risk_level}`, `monte_carlo(risks, iterations, seed)`, `vo_decision_matrix(...)`, `build_risk_report(...)`, `validate_vo`, `validate_risk`.

### `procurement.py` — 발주서·리드타임·출력
`next_po_no(existing)`, `build_po_items(bom_items, item_ids, trade)`, `compute_po_totals(items, vat_rate) -> {subtotal, vat, total}`, `po_suggestions(bom_items, existing_pos, vendors)`, `lead_time_warnings(pos, vendors, today)`, `sanitize_csv_cell`, `to_csv`, CSV/HTML 출력 11종, `build_workbook_xlsx(project, data) -> bytes`, `export_project_json(project, data)`.

### `parsers.py` — 안전 CSV 가져오기
`safe_decode(raw) -> (text, encoding, warnings)`, `detect_delimiter(text)`, `normalize_header`, `map_headers(headers, kind)`, `parse_number`, `parse_rate`, `parse_csv(raw, kind) -> {rows, errors, warnings, encoding, total_rows, ...}`, `parse_bom_csv`, `parse_unit_price_csv`. 상한: 5MB, 5,000행, 셀 500자.

### `sample_data.py` — 샘플 로더
`list_samples()`, `load_sample(key)`. 카페 인테리어, 아파트 34평 리모델링, 소형 근린생활시설 신축 3개 가상 프로젝트와 CSV 가져오기 예시 2종을 제공한다.

### `server.py` — HTTP 어댑터
`ThreadingHTTPServer` 기반 49개 라우트, 보안 헤더, 요청 가드, 정적 화이트리스트, 요청별 DB 연결. 옵션 `--host`(루프백만 허용), `--port`, `--db`와 환경변수 `SITELEDGER_HOST/PORT/DB`를 지원한다.

## 5. 핵심 알고리즘

### BOM·일위대가·롤업
- 산출식: area = length_mm×width_mm/1e6×count(m²), length = length_mm/1000×count(m), volume = length_mm×width_mm×height_mm/1e9×count(m³), count, manual. `net_qty`는 소수 3자리 HALF_UP.
- 발주량: `order_qty = net_qty×(1+waste_rate)`. 단위가 개/EA/개소/set/식/대/인이면 정수 CEIL, 그 외 3자리 CEIL. `amount = round_half_up(order_qty×unit_price)`. waste_rate는 0~1.
- 일위대가: direct_cost = 재료+노무+장비+경비, overhead = round(direct×6% 기본), profit = round((direct+overhead)×5% 기본), unit_price = direct+overhead+profit(VAT 별도). breakdown 라인이 있으면 해당 카테고리 합계가 입력 비용을 덮어쓴다.
- 프로젝트 롤업: bom_total → 일반관리비 → 이윤 → 예비비(기본 3%) → supply_amount → 부가세(기본 10%) → total_amount. 계약 대비 contract_delta와 마진(margin_amount/rate)을 함께 계산한다.
- 할증 시뮬레이션: 공종 필터와 extra_waste/multiplier로 sim_waste를 clamp(0~1)해 항목별·전체 delta를 반환한다. 저장 없이 미리보기만 한다.

### CPM·캘린더
- 의존성: FS는 ES_s ≥ EF_p+lag, SS는 ES_s ≥ ES_p+lag, FF는 ES_s ≥ EF_p+lag−dur_s, SF는 ES_s ≥ ES_p+lag−dur_s. ES ≥ 0, D = max(EF).
- backward pass: LF 초기값 D(deadline_offset 있으면 그 값), total_float = LS−ES, is_critical = total_float ≤ 1e-9, free_float는 후행 slack 최소값(음수는 0 절단).
- 크리티컬 패스는 결정적으로 역추적하며 동률 시 작업 code 사전순으로 고른다.
- 작업일 캘린더: work_weekdays(1=월…7=일, 기본 [1..6])와 holidays를 반영해 오프셋↔날짜를 변환한다. timeline_unit은 D≤62 day, ≤180 week, 그 외 4week.
- 순환 간선은 무시하고 계속 계산하며 warning으로 알린다. 누락된 선행 코드도 경고로 수집한다.

### VO·리스크·몬테카를로·의사결정
- VO 항목: add는 +qty×unit_price, delete는 −qty×unit_price, modify는 변경 전후 차이. direct_delta 합계에 일반관리비 6% → 이윤 5% → subtotal → 부가세 10% → total_amount를 적용하고 감액도 대칭 반올림한다.
- 알림 9종: VO-CUM-10(warn, 누적 >10%), VO-CUM-20(high, >20%), VO-SINGLE-30(high), VO-NEGATIVE(info), VO-NO-DECIDED(warn), VO-SCHEDULE(info), VO-DECIDED-EARLY(warn), VO-REVISED-ZERO(high), VO-EMPTY(warn). 정렬은 high→warn→info.
- 리스크: expected_cost = p×cost_impact, expected_delay = p×days, exposure = expected_cost + expected_delay×500,000원/일, score = round(100×(0.4p + 0.3×min(cost/1억,1) + 0.3×min(days/30,1))). tier는 exposure 기준 LOW<300만/MEDIUM<1,000만/HIGH<3,000만/CRITICAL≥3,000만, risk_level은 score <40 LOW, <70 MEDIUM, 그 외 HIGH.
- 몬테카를로: 삼각분포(min=0.2×impact, mode=p×impact를 min 이상으로 clamp, max=impact), `random.Random(seed=42)` 결정적 시드, iterations 기본 2000(100~20000 clamp), 분위수 선형 보간, 12버킷 히스토그램, 우발비 권장은 cost p80.
- 의사결정 매트릭스: cost/schedule/risk/urgency 점수를 가중치 0.40/0.25/0.25/0.10으로 합산해 ≥75 승인 권장, ≥55 조건부 승인, ≥40 보류·검토, <40 반대·재협의로 판정한다.

### 발주서·출력
- 채번: 기존 `PO-숫자` 최대값+1을 `PO-%03d`로 발급한다. items는 bom_id, code, name, spec, unit, trade, order_qty, unit_price, amount 스냅샷으로 저장해 이후 BOM 변경과 분리한다.
- 제안: 취소 PO를 제외한 기존 발주 항목을 빼고 미발주 BOM을 벤더/공종으로 그룹핑한다.
- 리드타임 경고: latest_order_date = due − lead_time_days. 오늘 > latest면 high "발주기한 경과", D-0~D-3이면 warn "발주 임박", 납기일 미지정은 warn. issued/received/cancelled는 제외한다.
- CSV: UTF-8 BOM + CRLF, 전 셀에 수식 인젝션 방어(`=`, `+`, `-`, `@`, 탭, CR로 시작하거나 선행 공백 뒤 수식인 문자열에 `'` 접두)를 적용한다. 숫자 타입 음수는 그대로 둔다.
- XLSX: OOXML 구조(`[Content_Types].xml`, `_rels/.rels`, `xl/workbook.xml`, 시트 7개, `xl/styles.xml`)를 zipfile로 직접 생성한다. 문자열은 inlineStr이라 수식 셀이 되지 않고, XML 이스케이프·금지 문자 제거·비유한 숫자 스킵·결정적 타임스탬프를 적용한다.
- HTML 인쇄 7종은 외부 리소스·스크립트 없는 자체 완결 문서로, 브라우저 PDF 저장을 전제로 한다.

### CSV 파서 파이프라인
감지(인코딩 utf-8-sig→utf-8→cp949→euc-kr→latin-1, 구분자 `,`/`;`/탭) → 헤더 매핑(한/영 동의어 정규화) → 값 정규화(쉼표·원화 기호 제거, 할증률 "5%"→0.05, "0.05"→0.05) → 행별 검증 → 오류 수집(`{row, field, message}`) 순으로 처리한다. 오류 행은 건너뛰고 유효 행만 삽입하며, 5MB/5,000행/셀 500자 상한을 강제한다.

## 6. REST API

49개 라우트를 그룹으로 요약하면 다음과 같다.

| 그룹 | 라우트 |
|---|---|
| 헬스·메타 | `GET /api/health`, `GET /api/samples`, `POST /api/samples/{key}/load` |
| 프로젝트 | `GET/POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}` |
| BOM | `GET/POST /api/projects/{id}/bom`, `PUT/DELETE /api/bom/{id}`, `POST .../bom/recalc`, `POST .../bom/simulate` |
| 일위대가 | `GET/POST /api/projects/{id}/unit-prices`, `PUT/DELETE /api/unit-prices/{id}`, `POST /api/unit-prices/preview` |
| 공정표 | `GET /api/projects/{id}/schedule`, 작업·의존성 `POST/PUT/DELETE` |
| 변경계약 | `GET/POST /api/projects/{id}/change-orders`, `PUT/DELETE /api/change-orders/{id}`, `POST /api/change-orders/{id}/decide` |
| 리스크 | `GET/POST /api/projects/{id}/risks`, `PUT/DELETE /api/risks/{id}`, `GET /api/projects/{id}/risk-report` |
| 벤더·발주서 | `GET/POST /api/projects/{id}/vendors`, `GET/POST /api/projects/{id}/purchase-orders`, `POST /api/purchase-orders/{id}/issue`, `DELETE /api/purchase-orders/{id}` |
| 출력·가져오기 | `GET /api/projects/{id}/export?type=&format=`, `POST /api/projects/{id}/import`, `GET /api/projects/{id}/backup`, `POST /api/projects/import-backup` |
| 감사 로그 | `GET /api/audit-logs?project_id=&limit=` |

요청 가드: Host·Origin·Content-Type·Transfer-Encoding을 검사하고 본문은 5MB로 제한한다. 오류는 `{"error":{"code","message","details"}}` 형식으로 통일한다.

| HTTP | 코드 | 의미 |
|---|---|---|
| 400 | VALIDATION_ERROR | 입력 검증 실패 |
| 403 | FORBIDDEN | 가드 위반 |
| 404 | NOT_FOUND | 대상 없음 |
| 405 | METHOD_NOT_ALLOWED | 메서드 불허 |
| 409 | CONFLICT | 코드 중복, 이미 발행된 PO 등 |
| 413 | PAYLOAD_TOO_LARGE | 본문 5MB 초과 |
| 500 | INTERNAL_ERROR | 내부 오류 |

## 7. 프론트엔드 아키텍처

- **상태 객체**: 현재 프로젝트, 탭, 목록 데이터, 필터, 테마를 단일 상태 객체로 관리하고 탭 전환·데이터 변경 시 해당 탭만 다시 렌더링한다.
- **`api()` 래퍼**: fetch를 감싸 JSON 파싱, 오류 형식(`error.code/message/details`) 변환, 토스트 표시를 일원화한다.
- **탭별 렌더 함수**: 개요 / 물량 산출 / 일위대가 / 공정표 / 변경계약·리스크 / 발주서·내역서 / 데이터 7탭이 각각 렌더 함수를 가진다. 폼은 드로어·모달로 열고 확인 모달과 토스트로 피드백한다.
- **이벤트 위임**: 목록 버튼·행 액션은 컨테이너 단위 위임으로 처리해 재렌더링 후에도 핸들러를 다시 붙이지 않는다.
- **테마**: 순흑 다크(#0A0A0A) 기본 + 화이트 라이트 토글, 선택은 localStorage에 저장한다. `tabular-nums`로 금액 정렬을 맞춘다.
- **시각화**: 간트와 몬테카를로 히스토그램은 SVG 없이 CSS 막대로 렌더링한다.
- **XSS 방어**: 사용자 데이터는 `esc()` 이스케이프 또는 `textContent`로만 삽입하고 `innerHTML`에 원문을 넣지 않는다.
- **반응형**: 1024px·640px 브레이크포인트, 375px에서도 가로 넘침 0을 E2E로 검증한다.

## 8. 보안 모델

- 루프백(127.0.0.1) 바인딩 전용, `--host`도 루프백만 허용한다.
- 보안 헤더: CSP, `X-Content-Type-Options: nosniff`, 프레임 차단(DENY), `Referrer-Policy: no-referrer`.
- 정적 파일은 화이트리스트만 제공하고 경로 순회(`../`)를 차단한다.
- SQL은 전부 플레이스홀더 바인딩을 사용한다.
- CSV 수식 인젝션 방어와 HTML 이스케이프(`html.escape(quote=True)`)를 모든 출력에 적용한다.
- 요청별 DB 연결로 스레드 안전을 확보하고 연결을 스레드 간 공유하지 않는다.
- 샘플 데이터는 전부 가상이며 실제 회사·개인·연락처가 없다(벤더 phone/email은 빈 문자열).

## 9. 테스트 전략

| 층위 | 파일 | 범위 | 실측 |
|---|---|---|---|
| 단위 | `tests/test_unit.py` | estimator 반올림·산출식·롤업·할증, scheduler CPM·순환·캘린더, change_order VO·알림·리스크·몬테카를로·의사결정, procurement CSV/HTML/XLSX·PO·리드타임, parsers 인코딩·헤더·검증 | 119 tests OK |
| API 통합 | `tests/test_api.py` | 실서버 기동, CRUD, 오류 코드, 보안 헤더, 정적 파일, Export 11종, Import, Backup, 감사 로그, 동시성, Host/Origin/Content-Type 가드 | 67 tests OK |
| E2E | `tests/e2e_playwright.py` | Playwright 헤드리스, 1440×900·375×812 전 탭, BOM/일위대가/공정/VO/리스크/발주서/가져오기/백업/샘플 전환/테마 | 131/131 PASS, console·page 오류 0, 외부 요청 0 |

실행: `python3 -m py_compile backend/*.py tests/*.py`, `python3 -m unittest discover -s tests`, `python3 tests/e2e_playwright.py`.

보안 리뷰 라운드(보안·procurement·코어 3건) 후 패치한 항목: Host/Origin/Content-Type/Transfer-Encoding 가드, `parse_number` 유한성 검사, `csv.Error` 처리, `sanitize_csv_cell` 선행 공백 수식 차단, XLSX 비유한 숫자 스킵과 XML 금지 문자 제거, `item_ids` bool 거부, BOM 부분 UNIQUE 인덱스, audit `entity_id` 안전 변환.

## 10. 확장 포인트 (현재 미구현)

- 표준 품셈·고시 단가 데이터베이스 연동: 현재는 사용자가 단가를 입력하거나 CSV로 가져온다.
- ERP·전자조달·세금계산서 어댑터: 발주서 스냅샷 구조를 외부 시스템 전송 포맷으로 변환하는 층이 필요하다.
- 도면(CAD/BIM)·PDF 물량 자동 산출 연동: 산출 결과를 BOM 항목으로 주입하는 가져오기 경로가 필요하다.
- 다중 사용자 인증과 SaaS 전환: 인증·권한·테넌시 분리, 루프백 전제 해제, 동시 편집 충돌 처리가 선행되어야 한다.

## 11. 한계

- 로컬 단일 사용자 도구로 인증·멀티테넌시가 없으며 인터넷 노출용 SaaS가 아니다.
- 실제 표준 품셈·고시 단가 DB가 내장되지 않았고 샘플 수치·단가는 모두 가상 예시다.
- 세금계산서 발행, 전자조달/ERP 연동, CAD/BIM 자동 물량 산출, 모바일 네이티브 앱, 다국어 UI는 포함되지 않는다.
- PDF 직접 출력 대신 인쇄 최적화 HTML(브라우저 PDF 저장)을 제공한다.
- Windows 실기에서 `run.bat` 실행은 미검증이다(Linux에서 로직 검증).
- 법적 효력 있는 계약서·견적서 양식이 아니며 최종 금액·계약 판단 책임은 사용자·발주처에 있다.
- 크몽·외주 판매는 샘플 포트폴리오이며 실제 판매 실적·수익을 보장하지 않는다.