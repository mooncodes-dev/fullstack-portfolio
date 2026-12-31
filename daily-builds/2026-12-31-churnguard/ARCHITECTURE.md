# ChurnGuard v1.0.0 — 아키텍처

## 1. 시스템 개요

ChurnGuard v1.0.0은 B2B SaaS 온보딩·고객 이탈 예측 및 리텐션 자동화 콘솔이다. Python 3.10+ 표준 라이브러리만 사용하며 외부 pip 패키지, 외부 CDN, 외부 웹폰트에 의존하지 않는다. 서버는 `127.0.0.1` 루프백에만 바인딩되고, 프론트엔드는 바닐라 JavaScript 단일 페이지 애플리케이션(SPA)이며, 저장소는 WAL 모드 SQLite다.

```text
브라우저 SPA (frontend/index.html, styles.css, app.js)
    │  HTTP, 동일 출처, 정적 파일 5종 + /api/*
    ▼
REST 서버 (backend/server.py, ThreadingHTTPServer, 기본 127.0.0.1:8797)
    │  Host/Origin 가드 → 라우팅 → 핸들러 → 도메인 모듈
    ▼
SQLite (기본 churnguard.db, WAL, 테이블 12개)
```

기본 포트는 8797, 기본 DB 파일은 `churnguard.db`이며 `CHURNGUARD_HOST`, `CHURNGUARD_PORT`, `CHURNGUARD_DB` 환경변수로 바꿀 수 있다. 버전 상수는 `VERSION = "1.0.0"`이다. 실행 경로는 `./run.sh`, `run.bat`, `python3 backend/server.py --host 127.0.0.1 --port 8797 --db churnguard.db`, Docker(`python:3.12-slim`, 포트 8797, `/data/churnguard.db`) 네 가지다.

요청 흐름은 다음과 같다.

1. 정적 파일 요청은 화이트리스트(`/`, `/index.html`, `/styles.css`, `/app.js`, `/favicon.svg`)와 정확히 일치할 때만 해당 파일을 반환하고, 그 외 경로는 404다. 경로를 파일시스템 경로로 직접 변환하지 않으므로 경로 순회가 성립하지 않는다.
2. 모든 요청에 Host 가드를 적용한다. Host가 `127.0.0.1`, `localhost`, `::1` 중 하나가 아니면 403이다.
3. 쓰기 요청(POST·PUT·PATCH·DELETE)에는 Origin 가드를 적용한다. Origin이 존재하면 Host와 일치해야 하며, 불일치하면 403이다.
4. 본문 크기 상한 5MB(5,000,000바이트)를 검사하고, JSON 핸들러는 JSON Content-Type을, CSV 임포트 핸들러는 CSV 계열 Content-Type을 요구한다.
5. 메서드와 경로 정규식으로 구성된 라우트 표에서 핸들러를 찾는다. 경로는 있으나 메서드가 다르면 405, 경로 자체가 없으면 404다.
6. 핸들러는 도메인 모듈(`scoring`, `cohort`, `signals`, `playbooks`, `exporter`, `parsers`, `sample_data`)과 `db`를 호출하고, JSON 또는 파일(CSV·XLSX·HTML) 응답을 반환한다.
7. 모든 응답에 보안 헤더(CSP, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Permissions-Policy`)를 붙인다.

디자인은 순흑 다크 `#0A0A0A`를 기본으로 하고 화이트 라이트 테마 토글을 제공하며, 흑백 미니멀 에디토리얼 스타일, `tabular-nums`, 순수 SVG 차트를 사용한다.

## 2. 모듈 의존 구조

의존 방향은 단방향이다. `db`가 최하위이며 다른 백엔드 모듈을 import하지 않는다.

```text
db (최하위, 타 모듈 import 없음)
 ├─ scoring ── signals ── playbooks ── server
 ├─ cohort ─────────────────────────── server
 ├─ sample_data → db · signals · playbooks → server
exporter (순수 함수, 입력 dict만) ───── server
parsers  (순수 함수, 원시 바이트만) ─── server
frontend (index.html · styles.css · app.js) ── HTTP ── server
```

`scoring`은 `db`의 조회 결과를 입력으로 헬스스코어를 계산하고, `signals`는 `scoring`의 헬스 결과를 이용해 시그널과 위험 점수를 만들며, `playbooks`는 시그널 코드에 맞는 실행을 배정한다. `cohort`는 `db` 데이터로 리텐션을 계산한다. `exporter`와 `parsers`는 DB에 접근하지 않는 순수 함수 집합이라 입력 dict·바이트만으로 단위 테스트할 수 있다. `sample_data`는 결정론적 샘플을 `db`에 적재하고 `signals`·`playbooks`를 실행해 시그널과 실행까지 채운다. `server`가 모든 모듈을 조립하는 유일한 진입점이다.

| 모듈 | 줄 수 | 책임 | 주요 공개 함수 |
|---|---:|---|---|
| `backend/db.py` | 1,153 | 12개 테이블 DDL·인덱스, CRUD, 감사 로그, 설정, 카운트 | `connect`, `init_db`, `now_kst`, `today_kst`, `add_days`, `log_audit`, `list_audit`, `count_rows`, `get_setting`, `set_setting`, `reset_all_data`, `next_account_code`, `list_accounts`, `get_account`, `get_account_by_code`, `create_account`, `update_account`, `delete_account`, `list_users`, `list_all_users`, `get_user`, `create_user`, `update_user`, `delete_user`, `upsert_usage_daily`, `list_usage_daily`, `get_usage_range`, `get_usage_series`, `next_invoice_number`, `list_invoices`, `get_invoice`, `create_invoice`, `update_invoice`, `upsert_invoice`, `next_ticket_number`, `list_tickets`, `get_ticket`, `create_ticket`, `update_ticket`, `upsert_ticket`, `list_milestones`, `upsert_milestone`, `get_milestone_progress`, `replace_signals`, `list_signals`, `get_signal`, `ack_signal`, `list_playbooks`, `get_playbook`, `get_playbook_by_code`, `get_playbook_by_signal`, `create_playbook`, `update_playbook`, `ensure_default_playbooks`, `next_run_code`, `create_run`, `list_runs`, `get_run`, `update_run`, `add_run_activity`, `list_run_activity`, `has_active_run` |
| `backend/scoring.py` | 537 | 파라미터 정규화, RFM, 구성요소 점수, 헬스 리포트 | `normalize_params`, `rfm_scores`, `component_scores`, `compute_health`, `build_health_report`, `saved_params` |
| `backend/cohort.py` | 193 | 월별·주별 코호트 리텐션 | `week_monday`, `cohort_key`, `build_cohort`, `cohort_analysis` |
| `backend/signals.py` | 413 | 9종 이탈 시그널 탐지, 위험 점수·등급 | `detect_signals`, `risk_tier`, `build_risk`, `run_risk_analysis` |
| `backend/playbooks.py` | 395 | 플레이북 9종 템플릿, 자동 배정, 상태 전이 | `seed_playbooks`, `list_playbooks`, `can_transition`, `allowed_transitions`, `auto_assign`, `transition_run`, `update_run_fields`, `runs_overview`, `run_detail` |
| `backend/exporter.py` | 780 | CSV·XLSX·HTML 내보내기 생성 | `csv_safe`, `build_csv`, `accounts_csv_bytes`, `signals_csv_bytes`, `cohort_csv_bytes`, `runs_csv_bytes`, `build_xlsx`, `workbook_bytes`, `runs_workbook_bytes`, `build_report_html`, `account_report_html` |
| `backend/parsers.py` | 421 | CSV 디코딩·헤더 별칭·행 검증 | `decode_csv`, `parse_accounts_csv`, `parse_usage_csv`, `parse_invoices_csv`, `parse_tickets_csv`, `parse_milestones_csv`, `parse_users_csv` |
| `backend/sample_data.py` | 494 | 결정론적 샘플 적재, 샘플 CSV | `seed_sample_data`, `sample_accounts_csv_bytes`, `sample_usage_csv_bytes`, `sample_invoices_csv_bytes` |
| `backend/server.py` | 840 | ThreadingHTTPServer, REST API, 보안 가드, 정적 화이트리스트 | `make_server`, `main`, `Handler` |
| `frontend/index.html` | 481 | 7탭 패널 마크업 | — |
| `frontend/styles.css` | 552 | 다크·라이트 토큰, 반응형 레이아웃 | — |
| `frontend/app.js` | 1,281 | SPA 상태, API 호출, 렌더링, SVG 차트 | — |
| `frontend/favicon.svg` | 7 | 파비콘 | — |

전체 코드베이스는 약 10,156줄이며 테스트는 `tests/test_unit.py`(799줄), `tests/test_unit_data.py`(625줄), `tests/test_api.py`(796줄), `tests/e2e_playwright.py`(389줄)로 구성된다.

## 3. 데이터 모델

테이블은 12개다. 모든 시각은 KST(UTC+9) ISO 문자열로 저장한다(`now_kst`, `today_kst`). 종속 테이블은 `account_id` 외래키에 `ON DELETE CASCADE`를 적용해 계정 삭제 시 사용량·송장·마일스톤·티켓·사용자·시그널·실행이 함께 삭제된다.

| 테이블 | 핵심 컬럼 | 목적 | 주요 제약 |
|---|---|---|---|
| `accounts` | `id`, `account_code`, `name`, `industry`, `segment`, `plan`, `mrr`, `seats_licensed`, `csm_owner`, `status`, `signup_date`, `renewal_date` | 고객 계정 원본 | `account_code` UNIQUE |
| `account_users` | `id`, `account_id`, `name`, `role`, `is_champion`, `joined_at`, `left_at` | 계정 사용자·챔피언 | `account_id` FK CASCADE |
| `usage_daily` | `id`, `account_id`, `usage_date`, `active_seats`, `sessions`, `key_actions`, `api_calls` | 일별 사용량 | UNIQUE(`account_id`, `usage_date`), FK CASCADE |
| `invoices` | `id`, `account_id`, `invoice_number`, `invoice_date`, `due_date`, `amount`, `status`, `paid_date` | 청구·결제 이력 | UNIQUE `invoice_number`, FK CASCADE |
| `onboarding_milestones` | `id`, `account_id`, `milestone_code`, `milestone_name`, `sort_order`, `target_date`, `completed_date` | 온보딩 마일스톤 | UNIQUE(`account_id`, `milestone_code`), FK CASCADE |
| `tickets` | `id`, `account_id`, `ticket_number`, `subject`, `category`, `priority`, `status`, `opened_at`, `closed_at`, `csat` | 지원 티켓·만족도 | UNIQUE `ticket_number`, FK CASCADE |
| `signals` | `id`, `account_id`, `signal_code`, `severity`, `title`, `detail`, `value`, `threshold`, `detected_at`, `acknowledged` | 이탈 시그널 스냅샷 | FK CASCADE, 분석 실행 시 전체 교체 |
| `playbooks` | `id`, `code`, `name`, `category`, `trigger_signal`, `description`, `steps`, `owner_role`, `sla_days`, `priority`, `active` | 플레이북 템플릿 | UNIQUE `code` |
| `playbook_runs` | `id`, `run_code`, `playbook_id`, `account_id`, `signal_code`, `status`, `assigned_to`, `due_date`, `note`, `created_at`, `completed_at` | 플레이북 실행 | UNIQUE `run_code`, FK CASCADE |
| `playbook_activity` | `id`, `run_id`, `from_status`, `to_status`, `note`, `actor`, `created_at` | 실행 상태 이력 | `run_id` FK CASCADE |
| `audit_log` | `id`, `actor`, `action`, `entity`, `entity_id`, `detail`, `created_at` | 주요 변경 감사 | 최신순 조회, `limit` 1..500 |
| `settings` | `key`, `value` | 파라미터 등 설정 | `key` 기본키, 마지막 파라미터 저장 |

인덱스는 조회 경로를 따라 둔다. 계정 코드·상태, 사용량의 (`account_id`, `usage_date`), 송장의 (`account_id`, `status`, `due_date`), 티켓의 (`account_id`, `status`, `priority`), 마일스톤의 (`account_id`, `sort_order`), 시그널의 (`account_id`, `severity`, `signal_code`), 실행의 (`account_id`, `status`, `signal_code`), 활동의 `run_id`, 감사의 `created_at` 축이 핵심이다. `count_rows`는 화이트리스트 테이블명만 허용해 동적 테이블명 주입을 막는다.

코드 채번 규칙은 네 가지다.

| 코드 | 형식 | 채번 함수 |
|---|---|---|
| 계정 코드 | `ACC-NNNN` | `next_account_code` |
| 청구번호 | `INV-YYYYMM-NNN` | `next_invoice_number(conn, invoice_date)` |
| 티켓번호 | `TCK-NNNN` | `next_ticket_number` |
| 실행 코드 | `RUN-YYYYMMDD-NNN` | `next_run_code(conn, run_date)` |

날짜 연산은 `add_days(date_str, days)`로 통일하고, 사용량 시계열은 `get_usage_series`가 빈 날짜를 0으로 채운 연속 날짜 배열을 반환한다.

## 4. 헬스스코어

헬스스코어는 5개 구성요소의 가중합이다. 기본 가중치는 사용률 0.25, 좌석 0.20, 결제 0.20, 티켓 0.15, 온보딩 0.20이다. `normalize_params`는 허용 키만 반영하고 가중치를 0.0~1.0으로 클램프한 뒤 합이 1.0이 되도록 정규화한다. 합이 0이면 기본 가중치로 되돌린다. 정수·실수 파라미터도 허용 범위로 클램프한다(예: `usage_window_days` 7~90, `champion_lookback_days` 7~180, `renewal_window_days` 7~120, `onboarding_stall_days` 7~90, `usage_drop_threshold`·`seat_low_ratio` 0.1~0.9).

| 구성요소 | 공식 |
|---|---|
| 사용률 `usage_score` | 최근 `window`(기본 30일) 활성일 수로 `base = min(1, (recent_active_days/window)/0.67)*100`, 직전 window 대비 세션 추이 `trend_factor = min(1, 0.5+0.5*min(1, trend_ratio))`, 점수는 `base * trend_factor` (0~100) |
| 좌석 `seats_score` | `latest_active_seats`(최근 30일 중 `active_seats>0`인 가장 최근 행의 값, 없으면 0) / `seats_licensed` × 100, 최대 100 |
| 결제 `payment_score` | 기본 100. 최근 60일 `failed` −45, 최근 30일 `failed` 추가 −15, 연체(`open` & `due_date<today`) −30, 미연체 `open` −10. 송장 없음 60 |
| 티켓 `tickets_score` | 기본 100. 열린 urgent −35/건(최대 −70), 열린 high −20/건(최대 −40), 14일 초과 열린 티켓 −15/건(최대 −30), 최근 30일 티켓 4건 이상 −15. 최근 90일 CSAT 평균이 있으면 `0.6*base + 0.4*csat_score`, `csat_score=(avg-1)/4*100` |
| 온보딩 `onboarding_score` | 완료 마일스톤 / 전체 × 100. 마일스톤 없으면 50.0 |

```python
health_score = round(
    w_usage * usage_score
    + w_seats * seats_score
    + w_payment * payment_score
    + w_tickets * tickets_score
    + w_onboarding * onboarding_score,
    1,
)
```

마일스톤은 6종이다: `M1_KICKOFF`(가입 후 3일), `M2_WORKSPACE`(7일), `M3_DATA_IMPORT`(14일), `M4_FIRST_WORKFLOW`(21일), `M5_TEAM_INVITE`(30일), `M6_VALUE_REVIEW`(45일).

등급 경계는 `>=75` HEALTHY(건강), `>=50` WATCH(관찰), `>=30` AT_RISK(위험), `<30` CRITICAL(심각)이다.

RFM은 세 축을 각각 0~5점으로 환산한다.

| 축 | 입력 | 컷오프 |
|---|---|---|
| Recency | 마지막 활성 후 일수 | <=2→5, <=7→4, <=14→3, <=30→2, 그 외 1, 활성 없음→1 |
| Frequency | 최근 30일 활성일 | >=20→5, >=14→4, >=8→3, >=3→2, 그 외 1 |
| Monetary | MRR | >=2,000,000→5, >=800,000→4, >=300,000→3, >=100,000→2, >0→1, 0→0 |

`rfm_score = (R+F+M)/15*100`이다. 세그먼트 7종은 우선순위 순서로 판정한다: champions → loyal → at_risk → hibernating → potential → new → needs_attention. 앞 규칙에 먼저 걸리면 뒤 규칙은 보지 않으므로, 같은 계정이 두 세그먼트에 동시에 속하지 않는다.

`build_health_report(conn, params=None, today=None, include_churned=False)`는 전 계정(기본 활성만)에 대해 계정 정보, 5개 구성요소 점수와 지표, `health_score`, 등급, RFM 점수·세그먼트를 담은 행 목록과 등급 분포·평균 헬스·총 MRR 등 요약 집계를 반환한다. `saved_params(conn)`는 `settings`에 저장된 마지막 파라미터를 정규화해 반환하며, 파라미터를 바꾸면 헬스·시그널·위험이 같은 파라미터로 재계산된다.

## 5. 코호트 리텐션

코호트는 가입 시점 기준으로 계정을 묶고, 이후 기간마다 활성 비율을 추적한다.

- 월별: 가입 월(`YYYY-MM`) 코호트, 기간 P0~P11(최대 12개월), 최근 12개 코호트.
- 주별: 가입 주 코호트, W0~W11(최대 12주), 최근 12개 코호트. 주 시작은 월요일이며 `week_monday(date_str)`가 해당 날짜가 속한 주의 월요일을 반환하고, `cohort_key(date_str, kind='monthly')`가 월별·주별 키를 만든다.
- 기간 이동: 코호트 기준 시점에 기간 인덱스를 더해 대상 월·주를 구하고, 그 기간의 사용 행을 본다.
- 활성 정의: 해당 기간에 `active_seats>0`인 usage 행이 1건 이상 있는 계정.
- `pct = 활성 계정 수 / 코호트 규모 * 100`, `mrr_pct = 활성 계정 MRR 합 / 초기 MRR * 100`.
- 미래 기간은 아직 도래하지 않았으므로 `null`이다. 0%로 표시하지 않는다.

`build_cohort(conn, kind='monthly', periods=12, today=None)`는 코호트별 행(코호트 키, 규모, 초기 MRR, 기간별 `pct`·`mrr_pct` 배열)을 만들고, `cohort_analysis(conn, periods=12, today=None)`는 월별·주별 결과를 함께 반환한다. 반환에는 기간별 평균 `averages`와 `mrr_averages`, 그리고 `summary`(`cohort_count`, `account_count`, `avg_p1`, `avg_p3`, `avg_p6`, `mrr_avg_p1`, `latest_cohort`, `latest_cohort_size`, `latest_p1`)가 포함된다. 평균은 값이 존재하는(`null`이 아닌) 코호트만으로 계산한다.

해석 주의: 신규 코호트는 규모가 작아 한 계정의 활성 여부가 비율을 크게 흔들고, P0는 가입 기간 자체라 구조적으로 높게 나온다. 기간이 짧은 코호트의 후반 기간은 `null`이므로 평균의 분모가 기간마다 다르다. MRR 리텐션은 고액 계정 한 곳의 이탈에 민감하므로 계정 수 기준 `pct`와 함께 읽어야 한다.

## 6. 이탈 시그널과 위험 점수

시그널은 9종이며 심각도 가중치는 CRITICAL 30, HIGH 20, MEDIUM 10, LOW 5다(`SEVERITY_POINTS`). `detect_signals`는 계정 한 건의 사용량·송장·사용자·마일스톤·티켓을 받아 심각도순 시그널 목록을 반환한다. 각 시그널은 `signal_code`, `severity`, `title`, `detail`, `value`(관측값), `threshold`(판정 기준값)를 가진다. `value`와 `threshold`는 화면과 내보내기에서 근거 수치로 쓰인다.

| 코드 | 이름 | 조건 | 심각도 |
|---|---|---|---|
| `USAGE_DROP` | 사용 급감 | 직전 14일 세션>=20 & 최근 14일 <= 직전*(1-0.40) | ratio<=0.25 CRITICAL(최근 0이면 CRITICAL), <=0.40 HIGH, 그 외 MEDIUM |
| `PAYMENT_FAILED` | 결제 실패 | 최근 60일 failed 또는 연체 open | failed 60일 내 2건+ CRITICAL, 최근 30일 failed 또는 연체 15일+ HIGH, 그 외 MEDIUM |
| `CHAMPION_LEFT` | 챔피언 이탈 | 챔피언 `left_at` 60일 내 | HIGH. 활성 챔피언 없음 & 가입 30일+이면 MEDIUM |
| `ONBOARDING_STALL` | 온보딩 정체 | 가입 30일+ & 완료율<100 & 지연 마일스톤 존재 | 완료율 <34% HIGH, <67% MEDIUM, 그 외 LOW |
| `SEAT_CONTRACTION` | 좌석 축소 | `seats_licensed>=3` & 활용률<50% | 활용률 <25% HIGH, 그 외 MEDIUM |
| `TICKET_SPIKE` | 지원 이슈 급증 | 열린 urgent 존재 또는 최근 14일 티켓 >= max(3, 2*직전 14일) | urgent HIGH, 급증 MEDIUM |
| `RENEWAL_APPROACHING` | 갱신 임박 | 갱신 0~45일 & 헬스<60 | 헬스<40 HIGH, 그 외 MEDIUM |
| `LOW_ENGAGEMENT` | 저활용 | 가입 14일+ & 최근 30일 활성일<=6 | 0일 HIGH, 그 외 MEDIUM |
| `CSAT_LOW` | 낮은 만족도 | 최근 90일 평균 CSAT<=2.5 | <=1.5 MEDIUM, 그 외 LOW |

위험 점수는 헬스 하락분과 시그널 가중합을 절반씩 반영한다.

```python
risk_score = round(min(100, 0.5 * (100 - health_score)
                        + 0.5 * min(100, sum(severity_points))), 1)
```

`risk_tier` 경계는 >=65 CRITICAL, >=45 HIGH, >=25 MEDIUM, >=15 LOW, 그 외 HEALTHY다. 임계값은 `normalize_params`로 조정할 수 있다(critical 45~95, high 25~critical-5, medium 5~high-5). LOW 하한 15는 고정이다.

`build_risk(conn, params=None, today=None)`는 활성 계정 전체의 위험 행(계정, 헬스, 시그널 목록, `risk_score`, 등급), 평탄화한 시그널 목록, 등급 분포와 위험 MRR 요약을 반환한다. `run_risk_analysis(conn, params=None, today=None, actor='system')`는 분석을 실행해 `replace_signals`로 기존 시그널을 전체 교체 저장하고, 사용한 파라미터를 `settings`의 last_params에 저장하며, 감사 로그에 `risk_run`을 기록한다. 시그널 확인 상태는 `ack_signal`로 갱신한다.

## 7. 리텐션 플레이북

기본 플레이북은 시그널 9종과 1:1로 대응하는 9종이다. `seed_playbooks`와 `ensure_default_playbooks`는 없는 코드의 템플릿만 삽입하므로 기존 수정본을 덮지 않는다.

| 코드 | 이름 | 트리거 | 담당 | SLA(일) | 우선순위 |
|---|---|---|---|---:|---|
| `PB-USAGE-DROP` | 사용 급감 회복 플레이북 | `USAGE_DROP` | CSM | 3 | urgent |
| `PB-PAYMENT-FAIL` | 결제 실패 대응 플레이북 | `PAYMENT_FAILED` | Finance | 2 | urgent |
| `PB-CHAMPION-LEFT` | 챔피언 재발굴 플레이북 | `CHAMPION_LEFT` | CSM | 5 | high |
| `PB-ONBOARD-STALL` | 온보딩 재시작 플레이북 | `ONBOARDING_STALL` | CSM | 7 | high |
| `PB-SEAT-CONTRACT` | 좌석 축소 방어 플레이북 | `SEAT_CONTRACTION` | CSM | 7 | medium |
| `PB-TICKET-SPIKE` | 지원 이슈 긴급 점검 플레이북 | `TICKET_SPIKE` | Support | 3 | high |
| `PB-RENEWAL-RISK` | 갱신 준비 플레이북 | `RENEWAL_APPROACHING` | CSM | 14 | medium |
| `PB-LOW-ENGAGE` | 활성화 캠페인 플레이북 | `LOW_ENGAGEMENT` | CSM | 10 | medium |
| `PB-CSAT-LOW` | 만족도 회복 플레이북 | `CSAT_LOW` | Support | 7 | low |

자동 배정 `auto_assign(conn, params=None, today=None, actor='system')` 알고리즘은 다음과 같다.

1. 위험 분석 결과에서 심각도 CRITICAL·HIGH·MEDIUM 시그널만 대상으로 삼는다(LOW 제외).
2. 시그널 코드로 활성 플레이북을 찾는다(`get_playbook_by_signal`).
3. 동일 `account_id` + `signal_code`의 진행 중 실행(open/in_progress/waiting)이 있으면 `has_active_run`으로 확인해 건너뛴다.
4. 담당은 계정 `csm_owner`를 우선하고 없으면 플레이북 `owner_role`을 쓴다.
5. `due_date = today + sla_days`로 기한을 계산하고 실행 코드 `RUN-YYYYMMDD-NNN`을 채번해 생성한다. 생성 시 초기 활동이 `playbook_activity`에 기록된다.

상태 전이는 종료 상태를 포함해 5개 상태다.

```text
open ──► in_progress ──► waiting ──► in_progress
 │           │               │
 │           ├──► done       ├──► done
 └──► dismissed ◄────────────┘
done, dismissed: 종료(전이 없음)
```

| 현재 \ 목표 | open | in_progress | waiting | done | dismissed |
|---|---|---|---|---|---|
| open | — | 허용 | — | — | 허용 |
| in_progress | — | — | 허용 | 허용 | 허용 |
| waiting | — | 허용 | — | 허용 | 허용 |
| done | — | — | — | — | — |
| dismissed | — | — | — | — | — |

`can_transition`과 `allowed_transitions`가 이 매트릭스를 그대로 노출한다. `transition_run`은 전이와 함께 활동·감사 기록을 남기고, `update_run_fields`는 상태 전이 없이 담당자·기한·메모만 갱신한다. `runs_overview`는 목록과 상태별 요약을, `run_detail`은 실행 한 건과 활동 기록을 반환한다.

구현 예외는 HTTP 상태로 매핑된다. 알 수 없는 상태값은 `ValueError("invalid_status")`로 422, 허용되지 않은 전이는 `ValueError("invalid_transition")`으로 409, 존재하지 않는 실행은 `KeyError`로 404다.

## 8. 데이터 가져오기

가져오기 파이프라인은 원시 CSV 바이트에서 시작한다.

```text
원시 CSV 바이트
  → decode_csv: utf-8-sig → utf-8 → cp949 → euc-kr 순 디코딩
  → 구분자 자동 감지(쉼표/세미콜론/탭)
  → 헤더 별칭 매핑(한/영)
  → 행별 검증(필수 필드, 형식) → 오류 목록 수집
  → 서버 임포트 핸들러 upsert → inserted/updated/created_accounts 집계
```

파서는 6종이다: `parse_accounts_csv`(name 필수, account_code 선택), `parse_usage_csv`(account_code·usage_date 필수), `parse_invoices_csv`(account_code·invoice_date·amount 필수), `parse_tickets_csv`(account_code·opened_at 필수), `parse_milestones_csv`(account_code·milestone_code 필수), `parse_users_csv`(account_code·name 필수). 최대 20,000행이며 초과분은 오류로 보고한다. 오류 형식은 행 번호·필드·메시지를 담은 목록이고, 헤더가 없으면 `{'row': 1, 'field': 'header', 'message': 'CSV 헤더가 없습니다.'}`를 반환한다. 정상 행은 계속 처리하므로 한 행의 오류가 전체 임포트를 막지 않는다.

예시 헤더는 다음과 같다. accounts(계정코드, 고객명, 업종, 세그먼트, 플랜, MRR, 라이선스좌석, 담당자, 가입일, 갱신일), usage(계정코드, 사용일, 활성좌석, 세션, 핵심행동, API호출), invoices(계정코드, 청구번호, 청구일, 납기일, 금액, 상태, 결제일), tickets(계정코드, 티켓번호, 제목, 분류, 우선순위, 상태, 개설일, 종료일, 만족도), milestones(계정코드, 마일스톤코드, 마일스톤명, 순서, 목표일, 완료일), users(계정코드, 이름, 역할, 챔피언여부, 참여일, 이탈일).

서버 임포트 핸들러는 파싱 결과를 upsert하며 `inserted`, `updated`, `created_accounts`를 집계해 응답한다. 계정 자동 생성은 accounts 임포트에서만 일어난다. usage·invoices·tickets·milestones·users 임포트에서 존재하지 않는 계정 코드는 행 오류로 처리하고 계정을 만들지 않는다. upsert 기준은 사용량의 (account_id, usage_date), 송장의 invoice_number, 티켓의 ticket_number, 마일스톤의 (account_id, milestone_code)다.

## 9. 내보내기

CSV 내보내기는 5종이다: 고객 헬스스코어(`accounts_csv_bytes`), 이탈 시그널(`signals_csv_bytes`), 코호트 리텐션(`cohort_csv_bytes`, 월별·주별), 플레이북 실행(`runs_csv_bytes`). `build_csv`는 헤더와 행을 UTF-8 BOM CSV 바이트로 만든다. `csv_safe`는 수식 주입을 방어한다. 선행 공백을 포함해 `=`, `+`, `-`, `@`, 탭, 캐리지리턴으로 시작하는 문자열 값 앞에 `'`를 붙이고, 숫자는 그대로, `None`은 빈 문자열로 둔다. 코호트 CSV 값은 `pcts` 기준이며 미래 기간 `None`은 빈 문자열이다.

XLSX는 외부 라이브러리 없이 `zipfile`과 최소 OOXML로 생성한다. 구성 파일은 `[Content_Types].xml`, `_rels/.rels`, `xl/workbook.xml`, `xl/_rels/workbook.xml.rels`, `xl/styles.xml`, `xl/worksheets/sheetN.xml`이다. 문자열 셀은 `inlineStr`로 기록해 공유 문자열 테이블 없이도 열리며, 수식 셀로 해석되지 않는다. `build_xlsx(sheets)`는 (시트명, 헤더, 행) 목록을 받아 유효한 XLSX 바이트를 반환한다. `workbook_bytes`는 요약 포함 7시트 통합 워크북을, `runs_workbook_bytes`는 플레이북 실행 1시트 워크북을 만든다.

HTML 리포트는 2종이다. `build_report_html`은 경영진용 인쇄 최적화 리텐션 리포트, `account_report_html`은 단일 계정 헬스 리포트다. 둘 다 인쇄 CSS를 포함하고 스크립트가 0개이며, 값은 이스케이프해 삽입한다.

파일명은 엔드포인트 경로와 일치한다: `accounts.csv`, `signals.csv`, `cohorts_monthly.csv`, `cohorts_weekly.csv`, `playbook_runs.csv`, `workbook.xlsx`, `runs.xlsx`, `report.html`, 계정별 `accounts/<id>/report.html`.

## 10. REST API

| 메서드 | 경로 | 설명 | 주요 쿼리/본문 | 응답 키 요약 |
|---|---|---|---|---|
| GET | `/api/health` | 헬스 체크 | — | 상태, 버전 |
| GET | `/api/meta` | 메타 정보 | — | 버전, 카운트, 파라미터 |
| POST | `/api/sample/seed` | 샘플 적재 | — | 적재 건수 요약 |
| POST | `/api/sample/reset` | 데이터 초기화 | — | 초기화 결과 |
| GET | `/api/overview` | 개요 대시보드 | — | 등급 분포, 평균 헬스, 총 MRR, 위험 요약, 코호트 |
| GET | `/api/accounts` | 계정 목록 | `grade`, `segment`, `plan`, `rfm_segment`, `q`, `sort=health_asc\|health_desc\|mrr_desc\|mrr_asc\|name` | 계정 행 목록 |
| POST | `/api/accounts` | 계정 생성 | JSON 계정 필드 | 생성된 계정 |
| GET | `/api/accounts/<id>` | 계정 상세 | — | 계정, 헬스, 사용 추이, 관련 데이터 |
| PUT | `/api/accounts/<id>` | 계정 수정 | JSON 허용 필드 | 수정된 계정 |
| DELETE | `/api/accounts/<id>` | 계정 삭제 | — | 삭제 결과 |
| GET | `/api/cohorts` | 코호트 분석 | `periods=2..18` | 월별·주별 코호트, 평균, summary |
| GET | `/api/signals` | 시그널 목록 | `severity`, `acknowledged`, `signal_code`, `account_id` | 시그널 행 목록 |
| POST | `/api/signals/run` | 위험 분석 실행 | JSON 파라미터(선택) | 분석 요약 |
| POST | `/api/signals/<id>/ack` | 시그널 확인 | JSON 확인 여부 | 갱신된 시그널 |
| GET | `/api/risk` | 위험 목록 | `tier`, `signal_code` | 위험 행, 요약 |
| GET | `/api/playbooks` | 플레이북 목록 | — | 플레이북 행 목록 |
| PATCH | `/api/playbooks/<id>` | 플레이북 수정 | JSON 허용 필드 | 수정된 플레이북 |
| GET | `/api/playbooks/runs` | 실행 목록 | `status`, `account_id` | 실행 목록, 상태별 요약 |
| POST | `/api/playbooks/auto-assign` | 자동 배정 | JSON 파라미터(선택) | 배정·건너뜀 건수 |
| GET | `/api/playbooks/runs/<id>` | 실행 상세 | — | 실행, 활동 기록 |
| PATCH | `/api/playbooks/runs/<id>` | 실행 전이·수정 | JSON 상태·담당·기한·메모 | 갱신된 실행 |
| POST | `/api/import/accounts` | 계정 CSV 임포트 | raw CSV | inserted, updated, created_accounts, 오류 |
| POST | `/api/import/usage` | 사용량 CSV 임포트 | raw CSV | inserted, updated, 오류 |
| POST | `/api/import/invoices` | 송장 CSV 임포트 | raw CSV | inserted, updated, 오류 |
| POST | `/api/import/tickets` | 티켓 CSV 임포트 | raw CSV | inserted, updated, 오류 |
| POST | `/api/import/milestones` | 마일스톤 CSV 임포트 | raw CSV | inserted, updated, 오류 |
| POST | `/api/import/users` | 사용자 CSV 임포트 | raw CSV | inserted, updated, 오류 |
| GET | `/api/export/accounts.csv` | 헬스 CSV | — | 파일 |
| GET | `/api/export/signals.csv` | 시그널 CSV | — | 파일 |
| GET | `/api/export/cohorts_monthly.csv` | 월별 코호트 CSV | — | 파일 |
| GET | `/api/export/cohorts_weekly.csv` | 주별 코호트 CSV | — | 파일 |
| GET | `/api/export/playbook_runs.csv` | 실행 CSV | — | 파일 |
| GET | `/api/export/workbook.xlsx` | 통합 워크북 7시트 | — | 파일 |
| GET | `/api/export/runs.xlsx` | 실행 워크북 | — | 파일 |
| GET | `/api/export/report.html` | 경영 리포트 | — | HTML 파일 |
| GET | `/api/export/accounts/<id>/report.html` | 계정 리포트 | — | HTML 파일 |
| GET | `/api/audit` | 감사 로그 | `limit=1..500` | 감사 행 목록 |
| PUT | `/api/params` | 파라미터 저장 | JSON 파라미터 | 정규화된 파라미터 |
| GET | `/api/samples/accounts.csv` | 샘플 계정 CSV | — | 파일 |
| GET | `/api/samples/usage.csv` | 샘플 사용량 CSV | — | 파일 |
| GET | `/api/samples/invoices.csv` | 샘플 송장 CSV | — | 파일 |

라우트는 메서드와 경로 정규식 표로 정의되며, JSON 핸들러 집합과 CSV 핸들러 집합을 분리해 Content-Type 검증을 적용한다.

## 11. 프론트엔드

`index.html`은 7탭 패널 구조다: 개요, 고객, 코호트, 시그널·위험, 플레이북, 가져오기·내보내기, 설정·감사. 탭 전환은 패널 표시를 토글하며 서버 라우팅 없이 SPA 내부에서 처리한다.

`app.js`는 IIFE로 감싸 전역 오염을 막는다. 구조는 전역 `state`(현재 탭, 필터, 정렬, 선택 계정, 테마), `api` 헬퍼(fetch 래퍼, 오류 `code` 분기), 탭별 렌더 함수, 이벤트 위임(목록·버튼 클릭을 컨테이너에서 한 번에 처리)으로 나뉜다. 차트는 라이브러리 없이 순수 SVG로 3종을 그린다: 개요 코호트 막대, 계정 상세 사용 추이, 코호트 리텐션 곡선. SVG 요소는 `createElementNS`로 생성한다.

`styles.css`는 CSS 변수 토큰으로 테마를 분리한다. 다크 기본 배경 `#0A0A0A`, 라이트 배경 `#FFFFFF`이며 전경·경계·강조 토큰이 테마별로 바뀐다. 숫자는 `tabular-nums`로 정렬한다. 반응형 브레이크포인트는 720px, 900px, 1100px이며, 좁은 화면에서는 표를 가로 스크롤 영역으로 감싸 페이지 가로 넘침을 막는다.

XSS 방지는 `innerHTML` 금지로 달성한다. 동적 문자열은 `textContent`로만 삽입하고 요소는 `createElement`·`createElementNS`로 만든다. 테마 선택은 `localStorage` 키 `churnguard_theme`에 저장해 재방문 시 복원한다.

## 12. 보안 모델

인증이 없는 로컬 전용 도구이므로, 보안 경계는 네트워크 도달 범위와 브라우저 경계에 둔다.

| 가드 | 조건 | 실패 코드 |
|---|---|---|
| Host 가드 | Host가 `127.0.0.1`/`localhost`/`::1` 외 | 403 `forbidden_host` |
| Origin 가드 | 쓰기 요청 Origin이 Host와 불일치 | 403 `forbidden_origin` |
| 본문 크기 | 5MB 초과 | 413 `body_too_large` |
| Content-Type | JSON·CSV 핸들러의 타입 불일치 | 415 `unsupported_media_type` |
| JSON 파싱 | 본문이 유효한 JSON이 아님 | 400 `invalid_json` |
| 메서드 | 경로는 있으나 메서드 불일치 | 405 `method_not_allowed` |
| 경로 | 화이트리스트·라우트에 없음 | 404 `not_found` |

모든 응답에 다음 헤더를 붙인다: CSP(`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Permissions-Policy`.

| 위협 | 대응 |
|---|---|
| 경로 순회 | 정적 파일 화이트리스트 5종만 반환, 그 외 404. 경로를 파일시스템에 직접 결합하지 않음 |
| XSS | 프론트엔드 `innerHTML` 금지, `textContent`·`createElement`·`createElementNS` 전용, CSP `script-src 'self'` |
| CSV 수식 주입 | `csv_safe`가 `=`, `+`, `-`, `@`, 탭, 캐리지리턴 시작 값 앞에 `'` 삽입. XLSX는 `inlineStr`로 기록해 수식 해석 차단 |
| DNS 리바인딩 | `127.0.0.1` 루프백 전용 바인딩 + Host 가드로 외부 도메인 경유 접근 차단 |
| CSRF | 쓰기 요청 Origin 가드로 타 출처 폼·스크립트의 상태 변경 차단 |

주요 변경은 `audit_log`에 행위자·행위·대상·상세로 기록한다. 감사 조회 자체도 API로 제공되며 `limit`은 1..500으로 제한한다.

## 13. 샘플 데이터 설계

샘플은 시드 20261231의 결정론적 생성이다. 같은 시드와 같은 기준 날짜에서는 항상 같은 데이터가 나오며, 날짜는 오늘 기준 상대 날짜로 계산해 언제 적재해도 최근 구간에 시그널이 걸린다. 규모는 계정 80개(활성 70, churned 10), 사용 로그 14,993행, 송장 552건, 티켓 173건, 사용자 395명, 온보딩 마일스톤 480건이며, 적재 후 시그널 91건과 플레이북 실행 89건이 생성된다.

시나리오는 계정 index 구간으로 배치한다.

| index | 시나리오 |
|---|---|
| 0~2 | 복합 위기 |
| 3~7 | 사용 급감 |
| 8~9, 16~19 | 저활용 |
| 10~15 | 온보딩 정체 |
| 20~24 | 챔피언 이탈 |
| 25~27 | 챔피언 없음 |
| 28~32 | 좌석 축소 |
| 33~37 | 결제 실패 |
| 38~39 | 연체 |
| 40~43 | 티켓 급증 |
| 44~46 | 낮은 CSAT |
| 47~54 | 갱신 임박 |
| 55~62 | 휴면 |
| 63~69 | 정상 |
| 70~79 | churned |

결정론 원칙은 세 가지다. 첫째, 난수는 시드 고정 생성기만 쓰고 전역 난수·현재 시각에 의존하지 않는다. 둘째, 이름·업종·플랜·담당자는 고정 목록에서 index 기반으로 선택한다. 셋째, 시나리오별 사용량·송장·티켓 패턴을 구간마다 다르게 주입해 9종 시그널이 모두 발생하게 한다. 샘플 기준 헬스 등급 분포는 HEALTHY 41, WATCH 24, AT_RISK 4, CRITICAL 1, 평균 헬스 75.7, 활성 고객 총 MRR 103,288,000원이다. 위험 등급은 CRITICAL 3, HIGH 5, MEDIUM 13, LOW 27, HEALTHY 22이며 위험 MRR(CRITICAL+HIGH)은 12,221,000원이다. 시그널 유형별 건수는 USAGE_DROP 12, PAYMENT_FAILED 10, CHAMPION_LEFT 11, ONBOARDING_STALL 9, SEAT_CONTRACTION 19, TICKET_SPIKE 6, RENEWAL_APPROACHING 3, LOW_ENGAGEMENT 19, CSAT_LOW 2이다. 월별 코호트 평균 리텐션은 [100.0, 100.0, 100.0, 98.0, 95.0, 91.2, 93.5, 91.5, 92.2, 94.4, 72.0, 71.4]%, 주별은 [100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 100.0, 92.5, 91.7, 90.6, 96.4, 86.1]%다.

## 14. 테스트 전략

| 파일 | 개수 | 범위 |
|---|---:|---|
| `tests/test_unit.py` | 70 | 스코어링, RFM, 코호트, 시그널, 플레이북 전이 등 순수 로직 |
| `tests/test_unit_data.py` | 45 | 파서, 내보내기, 샘플 데이터, DB CRUD |
| `tests/test_api.py` | 58 | REST 엔드포인트, 보안 가드, 임포트·내보내기 응답 |
| `tests/e2e_playwright.py` | 83 | 브라우저 E2E 검사 |

합계는 단위·API 173개와 E2E 83개 검사다. 단위 테스트는 `python3 -m unittest` 계열로 실행하고, API 테스트는 임시 DB와 임시 포트에 실제 서버를 띄워 HTTP로 검증한다. E2E는 Playwright Chromium headless로 1440×900과 375×812 두 뷰포트에서 7탭 전부를 순회하며, 콘솔 오류 0, 페이지 오류 0, 외부 요청 0, 가로 넘침 0을 확인한다.

E2E 환경변수는 `BASE_URL`(대상 서버 주소), `PLAYWRIGHT_BROWSERS_PATH`(브라우저 바이너리 경로), `LD_LIBRARY_PATH`(시스템 라이브러리 경로)다. 검증 항목은 샘플 적재, 개요 지표, 계정 필터·정렬·상세, 코호트 표·곡선, 시그널 확인, 플레이북 자동 배정과 상태 전이, CSV 임포트 오류 표시, 내보내기 다운로드, 테마 토글 유지, 반응형 레이아웃이다.

## 15. 성능·확장 한계

서버는 단일 프로세스 `ThreadingHTTPServer`이며 요청마다 스레드로 처리하고, SQLite는 WAL 모드로 읽기·쓰기 경합을 줄인다. 샘플 규모(80계정, 사용 로그 약 1.5만 행)에서는 시드 적재가 0.3초 내외, 전체 테스트가 10초 내외로 끝난다. 헬스 리포트와 위험 분석은 전 계정을 메모리에서 계산하므로 계정 수와 사용 행 수에 비례해 비용이 늘어난다.

한계는 명확하다. 사용 로그가 수만~수십만 행을 넘으면 전량 로딩 방식의 집계가 느려지므로, 기간 조건을 건 집계 쿼리 최적화, 인덱스 보강, 사전 집계 테이블이나 배치 계산이 필요하다. 동시 쓰기가 많은 다중 사용자 환경, 원격 접속, 권한 분리가 필요하면 이 구조를 그대로 확장하지 말고 인증·인가와 별도 DB를 갖춘 서버로 분리해야 한다.

인증은 없다. 이 제품은 로컬 전용이며, 보안은 루프백 바인딩과 Host·Origin 가드에 의존한다. 같은 머신의 다른 프로세스와 로컬 사용자는 신뢰 경계 안에 있다고 전제하므로, 공유 머신이나 네트워크 노출 환경에 그대로 배포해서는 안 된다.