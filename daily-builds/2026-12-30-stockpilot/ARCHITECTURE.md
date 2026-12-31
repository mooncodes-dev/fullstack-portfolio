# StockPilot v1.0.0 아키텍처

## 1. 개요

StockPilot은 이커머스 멀티채널 판매 데이터를 기반으로 SKU별 수요예측, 안전재고, 재주문점, 발주 제안, ABC·XYZ 분류, 재고 경보와 발주서 초안을 제공하는 로컬 도구다.

| 항목 | 설계 |
|---|---|
| 런타임 | Python 3.10 이상, 표준 라이브러리만 사용, 외부 pip 패키지 없음 |
| 데이터베이스 | SQLite, WAL 모드, 기본 파일 `stockpilot.db` |
| 프론트엔드 | 바닐라 JS SPA, CDN·웹폰트 없음 |
| 네트워크 | `127.0.0.1` 루프백 전용 |
| 기본 포트 | `8796` |
| 환경변수 | `STOCKPILOT_HOST`, `STOCKPILOT_PORT`, `STOCKPILOT_DB` |
| 화면 테마 | 순흑 다크(`#0A0A0A`) 기본, 화이트 라이트 토글 |
| 버전 | `1.0.0` |

서버는 요청마다 SQLite 연결을 새로 만들고 처리 후 커밋·종료한다. 분석 결과는 기본적으로 요청 시점에 계산하며, 최적화 실행 시에만 경보와 마지막 파라미터를 저장한다.

## 2. 컴포넌트 다이어그램

```text
┌──────────────────────────────────────────────────────────────┐
│ 브라우저 SPA (frontend/)                                     │
│ index.html · styles.css · app.js · favicon.svg               │
│ 7개 탭: 개요 / 수요예측 / 발주 최적화 / ABC·XYZ /           │
│         발주서(PO) / 데이터 업로드 / 감사 로그               │
└──────────────────────────┬───────────────────────────────────┘
                           │ HTTP, 상대경로 /api/...
                           ▼
┌──────────────────────────────────────────────────────────────┐
│ backend/server.py                                            │
│ ThreadingHTTPServer · 정규식 라우터 · 보안 가드              │
│ Host/Origin/Content-Type/본문 크기/정적 파일 화이트리스트    │
└──────┬──────────┬──────────┬──────────┬──────────┬───────────┘
       │          │          │          │          │
       ▼          ▼          ▼          ▼          ▼
   db.py     forecaster  optimizer  exporter   parsers
   SQLite    수요예측    재고 정책  CSV/XLSX   CSV 파싱
       ▲          ▲          │          HTML
       │          └──────────┘
       │             optimizer가 db와 forecaster를 사용
       │
   sample_data.py
   결정론적 샘플 시드와 업로드 예제 CSV
```

의존 방향은 단순하게 유지한다. `forecaster.py`와 `parsers.py`, `exporter.py`는 데이터베이스를 직접 조회하지 않는다. `optimizer.py`가 `db.py`와 `forecaster.py`를 조합하고, `server.py`가 HTTP 경계와 각 모듈 호출을 담당한다.

## 3. 모듈 책임

| 파일 | 책임 | 주요 공개 함수·구성 |
|---|---|---|
| `backend/db.py` | SQLite 스키마, 채널·창고·공급사·SKU·판매·재고·경보·발주서 CRUD, 감사 로그와 설정 | `connect`, `init_db`, `list_skus`, `get_sales_series`, `get_inventory_totals`, `replace_alerts`, `create_purchase_order`, `update_purchase_order_status`, `log_audit`, `reset_all_data` |
| `backend/forecaster.py` | 순수 함수 기반 수요예측, 잔차 통계, 신뢰구간, 예상 품절일 | `z_value`, `moving_average`, `simple_exponential_smoothing`, `holts_linear`, `seasonal_factors`, `seasonal_exponential_smoothing`, `croston`, `choose_alpha`, `fit_series`, `forecast_series`, `expected_stockout` |
| `backend/optimizer.py` | 안전재고·ROP·EOQ·발주량·ABC·XYZ·위험 등급·경보·발주서 초안 | `normalize_params`, `classify_abc`, `classify_xyz`, `safety_stock`, `reorder_point`, `eoq`, `suggest_order_qty`, `compute_sku_metrics`, `build_analysis`, `run_optimization`, `group_order_suggestions`, `create_draft_pos`, `saved_params` |
| `backend/exporter.py` | CSV, XLSX, 인쇄용 발주서 HTML 생성 | `csv_safe`, `to_csv_bytes`, `forecast_csv`, `orders_csv`, `alerts_csv`, `inventory_csv`, `build_xlsx`, `workbook_xlsx`, `po_csv`, `po_xlsx`, `render_po_html` |
| `backend/parsers.py` | 판매·재고 CSV 인코딩 판별, 헤더 매핑, 날짜·숫자 파싱, 행 오류 수집 | `detect_encoding`, `decode_csv`, `normalize_header`, `map_headers`, `parse_date`, `parse_int`, `parse_float`, `parse_sales_csv`, `parse_inventory_csv` |
| `backend/sample_data.py` | 결정론적 샘플 데이터와 업로드 예제 생성 | `seed_sample_data`, `sample_sales_csv_bytes`, `sample_inventory_csv_bytes` |
| `backend/server.py` | HTTP 서버, 라우팅, 입력 검증, 보안 가드, 정적 파일 제공 | `make_server`, `main`, `VERSION`, `MAX_BODY` |
| `frontend/index.html` | 상단바, 7개 탭, 빈 상태, KPI·표·차트·모달의 정적 구조 | `#nav-tabs`, `#empty-state`, `#view`, `#toast`, `#confirm-modal` |
| `frontend/styles.css` | 다크·라이트 팔레트, 반응형 레이아웃, 표·배지·버튼·SVG 차트 스타일 | CSS 변수, `.kpi-grid`, `.table-wrap`, `.badge-*` |
| `frontend/app.js` | 상태 관리, API 호출, 탭 lazy 로딩, 안전한 DOM 렌더링, SVG 차트 | `state`, 탭 전환, 테마 토글, KPI·표·경보·발주서 렌더링 |

## 4. 데이터 모델

모든 테이블은 `CREATE TABLE IF NOT EXISTS`로 생성한다. 연결마다 `PRAGMA journal_mode=WAL`, `PRAGMA foreign_keys=ON`, `PRAGMA busy_timeout=5000`을 적용하고 `row_factory=sqlite3.Row`를 사용한다.

| 테이블 | 주요 컬럼 | 관계·제약 |
|---|---|---|
| `channels` | `id`, `code`, `name`, `commission_rate`, `active`, `created_at` | `code`, `name` 고유 |
| `warehouses` | `id`, `code`, `name`, `location`, `active`, `created_at` | `code`, `name` 고유 |
| `suppliers` | `id`, `code`, `name`, `contact_name`, `email`, `phone`, `lead_time_days`, `lead_time_sd`, `min_order_qty`, `order_multiple`, `unit_cost`, `payment_terms`, `active`, `created_at` | `code` 고유, SKU와 발주서에서 참조 |
| `skus` | `id`, `sku_code`, `name`, `category`, `brand`, `channel_id`, `supplier_id`, `unit_cost`, `unit_price`, `moq`, `pack_size`, `shelf_life_days`, `active`, `created_at` | `sku_code` 고유, 채널·공급사 삭제 시 참조는 `NULL` |
| `daily_sales` | `id`, `sku_id`, `channel_id`, `sale_date`, `qty`, `revenue` | `(sku_id, channel_id, sale_date)` 고유, SKU·채널 삭제 시 연쇄 삭제 |
| `inventory_snapshots` | `id`, `sku_id`, `warehouse_id`, `snapshot_date`, `on_hand`, `on_order`, `allocated` | `(sku_id, warehouse_id, snapshot_date)` 고유, SKU·창고 삭제 시 연쇄 삭제 |
| `purchase_orders` | `id`, `po_number`, `supplier_id`, `status`, `order_date`, `expected_date`, `total_qty`, `total_cost`, `note`, `created_at` | `po_number` 고유, 공급사 필수 |
| `purchase_order_items` | `id`, `po_id`, `sku_id`, `qty`, `unit_cost`, `line_total`, `reason`, `stockout_days` | 발주서 삭제 시 품목 연쇄 삭제 |
| `alerts` | `id`, `sku_id`, `alert_type`, `severity`, `message`, `value`, `threshold`, `acknowledged`, `created_at` | SKU 삭제 시 연쇄 삭제 |
| `audit_log` | `id`, `ts`, `actor`, `action`, `entity`, `entity_id`, `detail` | 상태 변경 이력 기록 |
| `settings` | `key`, `value` | `key` 기본키, 마지막 최적화 파라미터 저장 |

인덱스는 다음 네 개다.

```sql
CREATE INDEX IF NOT EXISTS idx_daily_sales_sku_date
  ON daily_sales(sku_id, sale_date);
CREATE INDEX IF NOT EXISTS idx_inventory_sku_date
  ON inventory_snapshots(sku_id, snapshot_date);
CREATE INDEX IF NOT EXISTS idx_alerts_severity
  ON alerts(severity);
CREATE INDEX IF NOT EXISTS idx_purchase_orders_status
  ON purchase_orders(status);
```

ER 관계는 다음과 같다.

```text
channels  1 ── N skus
channels  1 ── N daily_sales
suppliers 1 ── N skus
suppliers 1 ── N purchase_orders
skus      1 ── N daily_sales
skus      1 ── N inventory_snapshots
warehouses 1 ── N inventory_snapshots
skus      1 ── N alerts
purchase_orders 1 ── N purchase_order_items
skus      1 ── N purchase_order_items
```

판매 시계열은 전체 채널 수량을 합산해 정확히 요청한 일수만큼 연속 날짜로 반환하며, 기록이 없는 날은 0으로 채운다. 재고는 창고별 최신 스냅샷을 각각 선택한 뒤 현재고와 입고예정을 합산한다.

## 5. 수요예측 알고리즘

예측 입력은 SKU별 최근 90일 일별 판매량이다. 모든 예측값은 음수가 되지 않도록 하한을 0으로 제한한다.

| 방식 | 내부 이름 | 설명 |
|---|---|---|
| 이동평균 | `MA` | 직전 최대 7일 관측값의 평균 |
| 단순지수평활 | `SES` | 수준만 평활하며 `alpha`는 오차제곱합 기준으로 선택 |
| 홀트 선형 | `HOLT` | 수준과 추세를 각각 평활 |
| 계절성 지수평활 | `SEASONAL_SES` | 7일 주기 계절지수로 탈계절화한 뒤 SES 적용, 예측 시 계절성 복원 |
| 크로스턴 | `CROSTON` | 간헐 수요의 수요 크기와 발생 간격을 분리해 기간당 수요율 추정 |
| 무수요 | `ZERO` | 빈 시계열 또는 전부 0인 경우 |

자동 선택 규칙은 다음과 같다.

1. 빈 시계열이거나 모든 값이 0이면 `ZERO`를 사용한다.
2. 길이가 14일 미만이면 이동평균을 사용한다.
3. 길이가 14일 이상이면 SES와 계절성 SES를 후보로 비교한다.
4. 길이가 28일 이상일 때만 홀트 선형을 후보에 추가한다.
5. 0인 날이 전체의 50% 이상이면 Croston을 후보에 추가한다.
6. 후보별 in-sample 1-step RMSE가 가장 작은 방식을 선택한다.

`choose_alpha`는 `0.05`부터 `0.95`까지 `0.05` 간격으로 후보를 평가해 1-step SSE가 가장 작은 값을 고른다.

잔차 통계는 적합값과 실측값의 차이로 계산한다. `sigma`는 잔차 RMSE, `mae`는 평균절대오차다. MAPE는 실측값이 0보다 큰 날만 분모에 포함하며, 해당 날짜가 없으면 `None`이다.

서비스 수준의 표준정규 분위수는 다음과 같이 계산한다.

```text
z = NormalDist().inv_cdf(clamp(service_level, 0.50, 0.9999))
```

예측 구간은 예측 지평 `h`에 대해 다음 식을 사용한다.

```text
ci_lower[h] = max(0, forecast[h] - z · sigma · sqrt(h))
ci_upper[h] = forecast[h] + z · sigma · sqrt(h)
```

## 6. 최적화·분류 공식

### 6.1 기본 파라미터

| 파라미터 | 기본값 | 허용 범위 |
|---|---:|---:|
| `service_level` | 0.95 | 0.80~0.99 |
| `review_period_days` | 7일 | 1~60일 |
| `horizon_days` | 14일 | 7~90일 |
| `target_days` | 60일 | 14~365일 |
| `holding_rate` | 0.20 | 0.05~1.0 |
| `order_cost` | 50,000원 | 0~10,000,000원 |

### 6.2 재고 정책

일평균 수요를 `d̄`, 수요 표준편차를 `σd`, 리드타임을 `L`, 리드타임 표준편차를 `σL`이라 둔다.

```text
안전재고 SS = ceil(z · sqrt(L·σd² + d̄²·σL²))
재주문점 ROP = ceil(d̄·L + SS)
EOQ = round(sqrt(2·D·S / (unit_cost·holding_rate)))
목표재고 = ceil(d̄·(L + 검토주기) + SS)
재고위치 = 현재고 + 입고예정
재고일수 = 재고위치 / d̄
```

`D`는 연간 수요, `S`는 1회 발주비용이다. 연간 수요, 단가 또는 발주비용이 0 이하이면 EOQ는 0이다.

발주는 `d̄ > 0`이고 재고위치가 ROP 이하일 때만 제안한다.

```text
원발주량 = max(EOQ, 목표재고 - 재고위치, MOQ, 1)
제안수량 = 원발주량을 포장단위 배수로 올림
```

품절 D-day는 예측기간 안에서 누적 예측수요가 재고위치를 처음 초과하는 날짜다. 예측기간 안에 초과하지 않으면 품절일은 없다.

과잉재고는 재고일수가 목표보유일보다 클 때 계산한다.

```text
과잉수량 = max(0, floor(재고위치 - d̄·목표보유일))
과잉금액 = 과잉수량 · 단위 원가
```

### 6.3 ABC·XYZ 분류

ABC 분류는 추정 연간매출액을 기준으로 한다.

```text
연간매출 추정 = 일평균 수요 · 365 · 판매단가
```

연간매출 추정 내림차순으로 정렬한 뒤 누적비중이 80% 이하이면 A, 95% 이하이면 B, 나머지는 C다. 전체 연간매출 추정이 0이면 모두 C로 분류한다.

XYZ 분류는 일별 판매량의 변동계수를 사용한다.

```text
CV = pstdev(series) / mean(series)
```

| CV | 등급 |
|---:|---|
| `CV <= 0.5` | X |
| `0.5 < CV <= 1.0` | Y |
| `CV > 1.0` | Z |

평균이 0 이하이면 CV는 0이다.

### 6.4 위험 등급과 경보

위험 등급은 아래 순서로 처음 맞는 조건을 적용한다.

| 순서 | 조건 | 위험 |
|---:|---|---|
| 1 | 재고위치 ≤ 0이고 일평균 수요 > 0 | `CRITICAL` |
| 2 | 품절 D-day ≤ 리드타임 | `CRITICAL` |
| 3 | 품절 D-day ≤ 리드타임 + 검토주기 | `HIGH` |
| 4 | 재고위치 ≤ ROP | `HIGH` |
| 5 | 과잉금액 > 0 | `OVERSTOCK` |
| 6 | 예측기간 내 품절 예상 | `MEDIUM` |
| 7 | 발주 필요 | `MEDIUM` |
| 8 | 재고일수 ≤ max(리드타임×1.25, 리드타임+3) | `LOW` |
| 9 | 위 조건 없음 | `OK` |

경보는 `CRITICAL`, `HIGH`, `MEDIUM`, `OVERSTOCK`, `LOW` 행에서 생성한다.

| 경보 유형 | 생성 조건 |
|---|---|
| `OVERSTOCK` | 위험 등급이 `OVERSTOCK` |
| `STOCKOUT` | 품절 D-day가 있음 |
| `REORDER` | 발주 제안이 있음 |
| `LOW_STOCK` | 위 조건에 해당하지 않는 낮은 재고 |

분석 행은 심각도, 품절 D-day, SKU 코드 순으로 정렬한다.

## 7. API 설계

### 7.1 공통 응답

오류 응답은 다음 형식을 사용한다.

```json
{
  "error": "validation_error",
  "message": "입력값을 확인하세요.",
  "details": []
}
```

`details`는 필요한 경우에만 포함한다. 내부 예외의 스택은 응답에 노출하지 않는다.

| 상태 코드 | 용도 |
|---:|---|
| 400 | 잘못된 쿼리 파라미터 등 잘못된 요청 |
| 403 | 허용되지 않은 Host 또는 Origin |
| 404 | 존재하지 않는 리소스 또는 경로 |
| 405 | 알려진 경로에 대한 허용되지 않은 메서드 |
| 409 | 공급사 참조 중, 발주 상태 전이 불가, 초안이 아닌 발주서 삭제 |
| 413 | 요청 본문이 5MB 초과 |
| 415 | 지원하지 않는 Content-Type |
| 422 | 필드 검증 실패 |
| 500 | 서버 내부 오류 |

### 7.2 엔드포인트

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/health` | 상태, 버전, 현재 KST 시각 |
| GET | `/api/meta` | 오늘 날짜, 시드 여부, 주요 건수, 저장된 파라미터 |
| POST | `/api/sample/seed` | 빈 데이터베이스에 샘플 시드 |
| POST | `/api/sample/reset` | 전체 초기화 후 샘플 재생성 |
| GET | `/api/overview` | KPI 요약, 상위 위험 SKU, 상위 경보, ABC·XYZ 분포 |
| GET | `/api/skus` | 활성 SKU 목록 |
| POST | `/api/skus` | SKU 생성 |
| GET | `/api/skus/<id>` | SKU, 판매 시계열, 창고별 재고, 분석 행 |
| PUT | `/api/skus/<id>` | SKU 부분 수정 |
| DELETE | `/api/skus/<id>` | SKU 비활성화 |
| GET | `/api/suppliers` | 공급사 목록 |
| POST | `/api/suppliers` | 공급사 생성 |
| PUT | `/api/suppliers/<id>` | 공급사 수정 |
| DELETE | `/api/suppliers/<id>` | 참조가 없을 때 공급사 삭제 |
| GET | `/api/channels` | 채널 목록 |
| GET | `/api/warehouses` | 창고 목록 |
| GET | `/api/forecast` | 쿼리 파라미터로 수요예측 조회 |
| POST | `/api/forecast/run` | 수요예측 실행과 감사 로그 기록 |
| GET | `/api/optimize` | 저장하지 않는 최적화 분석 조회 |
| POST | `/api/optimize/run` | 최적화 실행, 경보와 파라미터 저장 |
| GET | `/api/abcxyz` | ABC·XYZ 분류와 3×3 매트릭스 |
| GET | `/api/alerts` | 심각도와 확인 여부로 경보 조회 |
| POST | `/api/alerts/<id>/ack` | 경보 확인 상태 변경 |
| GET | `/api/purchase-orders` | 발주서 목록 |
| GET | `/api/purchase-orders/<id>` | 공급사와 품목을 포함한 발주서 상세 |
| POST | `/api/purchase-orders` | 발주서 직접 생성 |
| POST | `/api/purchase-orders/generate` | 공급사별 발주서 초안 자동 생성 |
| PATCH | `/api/purchase-orders/<id>` | 발주서 상태 전이 |
| DELETE | `/api/purchase-orders/<id>` | 초안 발주서 삭제 |
| GET | `/api/export/forecast.csv` | 수요예측 CSV |
| GET | `/api/export/orders.csv` | 발주 제안 CSV |
| GET | `/api/export/alerts.csv` | 경보 CSV |
| GET | `/api/export/inventory.csv` | 재고현황 CSV |
| GET | `/api/export/workbook.xlsx` | 개요·예측·발주·분류·경보·발주서 워크북 |
| GET | `/api/purchase-orders/<id>/export.html` | 인쇄용 발주서 HTML |
| GET | `/api/purchase-orders/<id>/export.xlsx` | 발주서 XLSX |
| GET | `/api/purchase-orders/<id>/export.csv` | 발주서 CSV |
| POST | `/api/import/sales` | 판매 CSV 업로드와 적용 |
| POST | `/api/import/inventory` | 재고 CSV 업로드와 적용 |
| GET | `/api/audit` | 감사 로그 조회 |
| GET | `/api/samples/sales.csv` | 판매 CSV 예제 다운로드 |
| GET | `/api/samples/inventory.csv` | 재고 CSV 예제 다운로드 |

발주서 상태 전이는 다음 경로만 허용한다.

```text
draft → issued → confirmed → received
  │         │           │
  └─────────┴───────────┴──→ cancelled
```

## 8. 프론트엔드 구조

프론트엔드는 단일 `state` 객체에 메타데이터, 개요, 예측, 최적화, ABC·XYZ, 발주서, 감사 로그와 현재 탭 상태를 보관한다. 초기 로드 시 `/api/meta`를 조회하고, SKU가 없으면 빈 상태를, 있으면 개요 탭을 표시한다.

탭은 처음 열 때 필요한 API만 호출하는 lazy 로딩 방식을 사용한다. 이미 불러온 데이터는 상태에 보관해 불필요한 재요청을 줄이고, 새로고침이나 실행 버튼을 누르면 해당 탭 데이터를 다시 조회한다.

DOM 렌더링 규칙은 다음과 같다.

- 서버 데이터는 `document.createElement`와 `textContent`로 삽입한다.
- 데이터 삽입에 `innerHTML`을 사용하지 않는다.
- 속성은 `setAttribute`와 `dataset`으로 설정한다.
- SVG는 `document.createElementNS`로 생성한다.
- API 호출은 상대경로 `/api/...`만 사용한다.

수요예측 차트는 순수 SVG로 구성한다. 실측 라인, 예측 라인, 신뢰구간 밴드, 가로 그리드와 축 라벨을 포함하며 외부 차트 라이브러리를 사용하지 않는다.

테마는 `document.documentElement.dataset.theme`으로 전환하고 `localStorage`의 `stockpilot_theme` 키에 저장한다. 저장값이 없으면 다크 테마를 사용한다.

반응형 전략은 표 자체를 축소하지 않고 `.table-wrap` 영역만 가로 스크롤하게 하는 것이다. KPI 그리드는 화면 폭에 따라 열 수가 줄고, 탭 내비는 모바일에서 가로 스크롤된다. 1440px 데스크톱과 375px 모바일 모두 문서 전체 가로 넘침이 없어야 한다.

## 9. 보안 가드

| 가드 | 적용 방식 |
|---|---|
| 루프백 바인딩 | 허용 호스트가 아니면 서버 시작을 거부 |
| Host 검증 | 요청 Host의 hostname이 `127.0.0.1`, `localhost`, `::1` 중 하나가 아니면 403 |
| Origin 검증 | 쓰기 요청에 Origin이 있고 요청 Host와 다르면 403 |
| Content-Type 검증 | JSON 엔드포인트는 `application/json`, CSV 업로드는 허용된 CSV 계열 타입만 허용 |
| 본문 크기 | `Content-Length`와 실제 읽은 본문이 5,000,000바이트를 넘으면 413 |
| 정적 파일 | `/`, `/index.html`, `/styles.css`, `/app.js`, `/favicon.svg`만 제공 |
| CSP | `script-src 'self'`를 포함해 외부 스크립트와 객체 삽입 차단 |
| 보안 헤더 | CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy` 적용 |
| API 캐시 | API 응답에 `Cache-Control: no-store` 적용 |
| CSV 수식 인젝션 | 셀 첫 문자가 `=`, `+`, `-`, `@`, 탭, 캐리지 리턴이면 앞에 `'` 추가 |
| XLSX 이스케이프 | XML 특수문자와 제어문자를 제거·이스케이프하고 시트명을 정제 |
| 소켓 타임아웃 | 연결 소켓에 30초 타임아웃 적용 |
| SQLite 연결 | 요청마다 새 연결을 사용해 스레드 간 연결 공유 방지 |

CSV는 UTF-8 BOM을 포함해 내보낸다. XLSX는 외부 라이브러리 없이 ZIP 컨테이너와 OOXML 파트를 직접 생성하며, 문자열 셀은 `inlineStr`, 숫자 셀은 숫자 타입으로 기록한다.

## 10. 데이터 흐름

### 10.1 분석과 발주

```text
샘플 시드 또는 CSV 임포트
        │
        ▼
SKU별 최근 90일 판매 시계열 + 창고별 최신 재고
        │
        ▼
build_analysis()
  수요예측 → 안전재고·ROP·EOQ → 발주 제안
  → ABC·XYZ → 위험 등급 → 경보 후보 → 요약
        │
        ├─ GET 조회: 저장하지 않고 반환
        │
        ▼
run_optimization()
  경보 교체 저장 + 마지막 파라미터 저장 + 감사 로그
        │
        ▼
create_draft_pos()
  공급사별 그룹핑 → 발주서 초안 생성 → 감사 로그
        │
        ▼
상태 전이: draft → issued → confirmed → received
        │
        ▼
CSV / XLSX / 인쇄용 HTML 내보내기
```

개요와 내보내기는 저장된 마지막 파라미터로 `build_analysis`를 다시 계산한다. 최적화 실행은 분석 결과를 경보 테이블에 반영하고, 이후 경보 확인 상태는 별도로 변경할 수 있다.

### 10.2 CSV 임포트

```text
CSV 바이트
  → 인코딩 판별(UTF-8 BOM, UTF-8, CP949, Latin-1)
  → 구분자와 헤더 매핑
  → 행별 날짜·수량·금액 검증
  → 정상 행과 오류 행 분리
  → SKU·채널·창고 매핑
  → 판매 또는 재고 upsert
  → 삽입·갱신 건수, 생성 항목, 오류 리포트 반환
```

판매 CSV에서는 알 수 없는 SKU 코드와 채널명을 자동 생성한다. 재고 CSV에서는 알 수 없는 SKU 코드를 오류 행으로 보고하고 자동 생성하지 않으며, 알 수 없는 창고명은 생성한다. 같은 판매 키나 재고 키가 다시 들어오면 기존 값을 덮어쓴다.

샘플 데이터는 고정 시드 기반 난수로 결정론적으로 생성한다. 채널 3개, 창고 2개, 공급사 6개, SKU 60개와 90일 판매 이력을 만들며, 품절 위험·ROP 이하·과잉재고·정상 재고와 ABC·XYZ 분포가 함께 나타나도록 재고 시나리오를 배치한다.

## 11. 테스트 전략

| 구분 | 파일 | 범위 | 결과 |
|---|---|---|---:|
| 단위·데이터 | `tests/test_unit.py`, `tests/test_unit_data.py` | 예측, 최적화, 분류, 내보내기, 파서, DB, 샘플 데이터 | 113개 |
| API·보안 | `tests/test_api.py` | REST 엔드포인트, 상태 전이, 임포트, 내보내기, 보안 헤더와 거부 응답 | 73개 |
| 브라우저 E2E | `tests/e2e_playwright.py` | 7개 탭, 테마, 차트, 경보 확인, 발주서 상태 전이, 업로드, 감사 로그, 375px 넘침 | 127개 체크 |

단위 테스트는 임시 SQLite 데이터베이스를 사용해 실제 스키마와 upsert, 발주번호 증가, 상태 전이, 경보 교체, 감사 로그를 검증한다. API 테스트는 임의 포트로 서버를 띄우고 HTTP 요청으로 응답 본문과 상태 코드를 확인한다.

E2E 테스트는 빈 상태에서 샘플 로드, KPI와 위험 표 표시, 7개 탭 순회, 다크·라이트 전환과 새로고침 후 테마 유지, 예측 차트 SVG, 최적화 실행과 필터, 경보 확인, 발주서 생성·상세·상태 전이·삭제, CSV 업로드, 감사 로그, 모바일 넘침을 확인한다. 콘솔 오류, 페이지 오류, 외부 요청이 없어야 한다.

## 12. 알려진 한계

- 신상품은 90일 조회 창 안에서 출고 전 기간이 0으로 채워질 수 있어 일평균 수요와 CV가 실제 판매 속도보다 낮게 추정될 수 있다.
- ABC 경계는 누적비중이 80% 또는 95% 이하인 항목을 포함하는 `≤` 규칙을 사용하므로, 경계 SKU의 등급은 이 규칙에 따라 결정된다.
- 수요예측, 안전재고, 품절일은 과거 데이터에 기반한 통계적 추정이며 실제 판매나 입고 결과를 보장하지 않는다.
- 로컬 단일 사용자 도구를 전제로 하며 세션 인증, 다중 사용자 권한, 원격 접속 보호는 제공하지 않는다.
- CSV 임포트는 데이터 행 20,000개까지 처리하며 초과분은 오류로 보고하고 무시한다.
- 공급사 리드타임과 변동성은 입력값을 그대로 사용하므로, 실제 공급 조건이 바뀌면 공급사 정보를 갱신해야 한다.
- 재고 스냅샷은 창고별 최신 날짜를 기준으로 합산하므로, 창고마다 기준일이 다르면 합계가 같은 시점의 재고와 다를 수 있다.