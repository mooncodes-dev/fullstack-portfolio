# ChurnGuard v1.0.0

B2B SaaS 고객 성공팀을 위한 온보딩·고객 이탈 예측 & 리텐션 자동화 콘솔, 로컬 실행형.

ChurnGuard는 고객 계정의 사용량, 좌석, 결제, 지원 티켓, 온보딩 진행을 한곳에서 모아 헬스스코어와 코호트 리텐션을 계산하고, 이탈 시그널을 탐지해 리텐션 플레이북 실행으로 연결하는 로컬 웹 콘솔이다. Python 3.10+ 표준 라이브러리만 사용하며 외부 pip 패키지, 외부 CDN, 웹폰트가 없다. 데이터는 SQLite(WAL)에 저장되고 서버는 `127.0.0.1` 루프백에만 바인딩된다.

## 주요 기능

| 탭 | 설명 | 핵심 요소 |
|---|---|---|
| 개요 | 전체 고객 상태와 위험 현황을 요약한다 | 평균 헬스, 등급 분포, 활성 고객 총 MRR, 위험 등급, 위험 MRR, 시그널 유형 |
| 고객 헬스스코어 | 계정별 헬스스코어와 RFM을 확인하고 조정한다 | 사용률·좌석·결제·티켓·온보딩 5개 구성 점수, 등급, RFM 세그먼트, 계정 상세 리포트 |
| 코호트 리텐션 | 가입 시점별 유지율을 월별·주별로 본다 | 월별 P0~P11, 주별 W0~W11, 활성 계정 비율, MRR 유지율, 기간별 평균 |
| 이탈 시그널·위험군 | 규칙 기반 이탈 시그널과 위험 등급을 확인한다 | 시그널 9종, 심각도 CRITICAL/HIGH/MEDIUM/LOW, 위험 점수, 위험 등급, 시그널 확인 처리 |
| 리텐션 플레이북 | 시그널에 대응하는 실행 과제를 배정하고 추적한다 | 플레이북 9종, 자동 배정, 상태 전이, 담당자, SLA 기한, 활동 이력 |
| 데이터 업로드 | CSV 6종을 올려 분석 데이터를 갱신한다 | 계정·사용량·송장·티켓·마일스톤·사용자, 인코딩·구분자 자동 감지, 행별 오류 반환 |
| 감사 로그 | 주요 변경 이력을 확인한다 | 감사 로그 조회, 변경 기록 |

디자인은 순흑 다크 `#0A0A0A` 기본에 화이트 라이트 토글을 제공하며, 흑백 미니멀 에디토리얼 스타일, `tabular-nums`, 순수 SVG 차트를 사용한다.

## 요구 사항

- Python 3.10 이상
- pip 설치 0개, Python 표준 라이브러리만 사용
- 최신 브라우저: Chromium, Firefox, Safari, Edge
- 서버는 `127.0.0.1` 루프백 전용으로 바인딩된다

외부 네트워크 연결 없이 로컬에서 실행할 수 있다. 프론트엔드는 바닐라 JS SPA이며 외부 CDN과 웹폰트를 불러오지 않는다.

## 빠른 시작

macOS 또는 Linux:

```bash
./run.sh
```

Windows:

```bat
run.bat
```

직접 실행:

```bash
python3 backend/server.py --host 127.0.0.1 --port 8797 --db churnguard.db
```

Docker:

```bash
docker build -t churnguard . && docker run --rm --network host -v churnguard-data:/data churnguard
```

Docker 이미지는 `python:3.12-slim` 기반이며 포트 8797과 `/data/churnguard.db`를 사용한다. 위 명령은 호스트 네트워크로 로컬 접근을 허용한다.

브라우저에서 다음 주소를 연다.

```text
http://127.0.0.1:8797
```

첫 화면에서 "샘플 데이터 불러오기"를 선택하면 가상 데이터로 전체 기능을 바로 확인할 수 있다.

## 환경 변수

| 환경 변수 | 기본값 | 설명 |
|---|---|---|
| `CHURNGUARD_HOST` | `127.0.0.1` | 서버 바인딩 호스트 |
| `CHURNGUARD_PORT` | `8797` | 서버 포트 |
| `CHURNGUARD_DB` | `churnguard.db` | SQLite DB 파일 경로 |

실행 인자 `--host`, `--port`, `--db`로도 같은 값을 지정할 수 있다.

## 샘플 데이터

샘플 데이터는 결정론적으로 생성되며 시드는 `20261231`, 날짜는 오늘 기준 상대 날짜로 계산된다.

| 항목 | 건수 |
|---|---:|
| 가상 계정 | 80개(활성 70, churned 10) |
| 사용 로그 | 14,993행 |
| 송장 | 552건 |
| 티켓 | 173건 |
| 사용자 | 395명 |
| 온보딩 마일스톤 | 480건 |
| 시그널 | 91건 |
| 플레이북 실행 | 89건 |

샘플 기준 헬스 등급 분포는 HEALTHY 41, WATCH 24, AT_RISK 4, CRITICAL 1이며 평균 헬스는 75.7, 활성 고객 총 MRR은 103,288,000원이다. 위험 등급은 CRITICAL 3, HIGH 5, MEDIUM 13, LOW 27, HEALTHY 22이며 위험 MRR(CRITICAL+HIGH)은 12,221,000원이다.

화면의 "샘플 데이터 불러오기"는 샘플 데이터를 적재하고, "샘플 새로 생성"은 샘플을 다시 생성해 초기 상태로 되돌리는 데 사용한다.

## 헬스스코어·RFM·위험 점수

### 헬스스코어

헬스스코어는 5개 구성 점수의 가중합이며 소수 1자리로 표시한다.

| 구성 요소 | 기본 가중치 | 계산 요약 |
|---|---:|---|
| 사용률(usage) | 0.25 | 최근 30일 활성일 기반 점수에 직전 30일 대비 세션 추이를 곱한다 |
| 좌석(seats) | 0.20 | 최근 30일 중 `active_seats > 0`인 가장 최근 행의 활성 좌석 / 라이선스 좌석 × 100, 최대 100 |
| 결제(payment) | 0.20 | 기본 100, 최근 60일 실패 -45, 최근 30일 실패 추가 -15, 연체 -30, 미연체 open -10, 송장 없음 60 |
| 티켓(tickets) | 0.15 | 기본 100, 열린 urgent -35/건(최대 -70), 열린 high -20/건(최대 -40), 14일 초과 열린 티켓 -15/건(최대 -30), 최근 30일 티켓 4건 이상 -15, 최근 90일 CSAT 평균이 있으면 0.6×기본 + 0.4×CSAT 점수 |
| 온보딩(onboarding) | 0.20 | 완료 마일스톤 / 전체 마일스톤 × 100, 마일스톤 없으면 50.0 |

가중치는 0.0~1.0으로 클램프한 뒤 합이 1.0이 되도록 정규화된다.

온보딩 마일스톤은 6종이다: `M1_KICKOFF`(3일), `M2_WORKSPACE`(7일), `M3_DATA_IMPORT`(14일), `M4_FIRST_WORKFLOW`(21일), `M5_TEAM_INVITE`(30일), `M6_VALUE_REVIEW`(45일).

| 헬스스코어 | 등급 | 표시 |
|---:|---|---|
| >= 75 | `HEALTHY` | 건강 |
| >= 50 | `WATCH` | 관찰 |
| >= 30 | `AT_RISK` | 위험 |
| < 30 | `CRITICAL` | 심각 |

### RFM

| 지표 | 기준 | 점수 |
|---|---|---:|
| Recency | 마지막 활성 후 일수 <= 2 / <= 7 / <= 14 / <= 30 / 그 외, 없음 | 5 / 4 / 3 / 2 / 1, 없음 1 |
| Frequency | 최근 30일 활성일 >= 20 / >= 14 / >= 8 / >= 3 / 그 외 | 5 / 4 / 3 / 2 / 1 |
| Monetary | MRR >= 2,000,000 / >= 800,000 / >= 300,000 / >= 100,000 / > 0 / 0 | 5 / 4 / 3 / 2 / 1 / 0 |

`rfm_score = (R + F + M) / 15 * 100`이다. 세그먼트는 `champions`, `loyal`, `at_risk`, `hibernating`, `potential`, `new`, `needs_attention` 7종이다.

### 코호트 리텐션

- 월별: 가입 월(`YYYY-MM`) 코호트, 기간 P0~P11, 최근 12개 코호트
- 주별: 가입 주(월요일 시작 `YYYY-MM-DD`) 코호트, W0~W11, 최근 12개 코호트
- 활성 정의: 해당 기간에 `active_seats > 0`인 사용 행이 1건 이상
- `pct = 활성 계정 수 / 코호트 규모 * 100`
- `mrr_pct = 활성 계정 MRR 합 / 초기 MRR * 100`
- 미래 기간은 `null`이다

### 이탈 시그널 9종

심각도 가중치는 CRITICAL 30, HIGH 20, MEDIUM 10, LOW 5이다.

| 코드 | 이름 | 조건 요약 | 심각도 |
|---|---|---|---|
| `USAGE_DROP` | 사용 급감 | 직전 14일 세션 >= 20, 최근 14일 <= 직전 × (1 - 0.40) | 비율 <= 0.25 CRITICAL(최근 0이면 CRITICAL), <= 0.40 HIGH, 그 외 MEDIUM |
| `PAYMENT_FAILED` | 결제 실패 | 최근 60일 failed 또는 연체 open | 60일 내 failed 2건 이상 CRITICAL, 최근 30일 failed 또는 연체 15일 이상 HIGH, 그 외 MEDIUM |
| `CHAMPION_LEFT` | 챔피언 이탈 | 챔피언 `left_at` 60일 내 | HIGH, 활성 챔피언 없음 & 가입 30일 이상 MEDIUM |
| `ONBOARDING_STALL` | 온보딩 정체 | 가입 30일 이상, 완료율 < 100, 지연 마일스톤 | < 34% HIGH, < 67% MEDIUM, 그 외 LOW |
| `SEAT_CONTRACTION` | 좌석 축소 | `seats_licensed >= 3`, 활용률 < 50% | < 25% HIGH, 그 외 MEDIUM |
| `TICKET_SPIKE` | 지원 이슈 급증 | 열린 urgent 또는 최근 14일 티켓 >= max(3, 직전 14일 × 2) | urgent HIGH, 급증 MEDIUM |
| `RENEWAL_APPROACHING` | 갱신 임박 | 갱신 0~45일, 헬스 < 60 | 헬스 < 40 HIGH, 그 외 MEDIUM |
| `LOW_ENGAGEMENT` | 저활용 | 가입 14일 이상, 최근 30일 활성일 <= 6 | 0일 HIGH, 그 외 MEDIUM |
| `CSAT_LOW` | 낮은 만족도 | 최근 90일 평균 CSAT <= 2.5 | <= 1.5 MEDIUM, 그 외 LOW |

### 위험 점수와 등급

```text
risk_score = round(min(100, 0.5 * (100 - health_score) + 0.5 * min(100, sum(severity_points))), 1)
```

| 위험 점수 | 위험 등급 |
|---:|---|
| >= 65 | `CRITICAL` |
| >= 45 | `HIGH` |
| >= 25 | `MEDIUM` |
| >= 15 | `LOW` |
| < 15 | `HEALTHY` |

위험 등급 임계값은 파라미터로 조정할 수 있다: critical 45~95, high 25~critical-5, medium 5~high-5.

## 플레이북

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

상태 전이:

```text
open -> in_progress | dismissed
in_progress -> waiting | done | dismissed
waiting -> in_progress | done | dismissed
done, dismissed: 종료 상태
```

자동 배정 규칙:

- 심각도 CRITICAL, HIGH, MEDIUM 시그널만 자동 배정한다.
- 동일 계정과 동일 `signal_code`의 진행 중(`open`, `in_progress`, `waiting`) 실행이 있으면 건너뛴다.
- 담당은 계정 `csm_owner`를 우선하고, 없으면 플레이북 `owner_role`을 사용한다.
- `due_date = today + sla_days`이다.
- 실행 코드는 `RUN-YYYYMMDD-NNN` 형식이며 활동 이력이 기록된다.

## CSV 업로드 형식

CSV 업로드는 다음을 자동 감지한다.

- 인코딩: UTF-8 BOM(`utf-8-sig`), UTF-8, CP949, EUC-KR
- 구분자: 쉼표, 세미콜론, 탭
- 헤더 별칭: 한국어와 영어 헤더 매핑
- 최대 20,000행
- 행별 오류 목록 반환

업로드 종류는 계정, 사용량, 송장, 티켓, 마일스톤, 사용자 6종이다.

### 계정

표준 헤더 예시:

```csv
계정코드,고객명,업종,세그먼트,플랜,MRR,라이선스좌석,담당자,가입일,갱신일
```

주요 한글 별칭: 계정코드, 고객명, 회사명, 업종, 세그먼트, 플랜, MRR, 계약좌석, 라이선스좌석, 담당, CSM, 가입일, 계약시작일, 갱신일, 상태, 해지일.

### 사용량

표준 헤더 예시:

```csv
계정코드,사용일,활성좌석,세션,핵심행동,API호출
```

주요 한글 별칭: 사용일, 날짜, 활성좌석, 활성인원, 세션, 핵심행동, API호출.

### 송장

표준 헤더 예시:

```csv
계정코드,청구번호,청구일,납기일,금액,상태,결제일
```

주요 한글 별칭: 청구번호, 청구일, 발행일, 납기일, 금액, 상태, 결제일, 실패사유, 시도횟수. 상태 값은 `paid`, `open`, `failed`, `void`이다.

### 티켓

표준 헤더 예시:

```csv
계정코드,티켓번호,제목,분류,우선순위,상태,개설일,종료일,만족도
```

주요 한글 별칭: 티켓번호, 제목, 분류, 우선순위, 상태, 개설일, 종료일, 만족도. 우선순위는 `low`, `medium`, `high`, `urgent`, 상태는 `open`, `pending`, `closed`, 만족도는 0~5이다.

### 마일스톤

표준 헤더 예시:

```csv
계정코드,마일스톤코드,마일스톤명,순서,목표일,완료일
```

주요 한글 별칭: 마일스톤코드, 마일스톤명, 순서, 목표일, 완료일.

### 사용자

주요 한글 별칭: 이름, 역할, 챔피언여부, 참여일, 이탈일. 역할은 `owner`, `admin`, `member`이며 챔피언여부는 `1`, `Y`, `예` 등을 사용할 수 있다.

예시 파일은 `samples/` 폴더에 있으며, 서버 실행 중에는 `/api/samples/accounts.csv`, `/api/samples/usage.csv`, `/api/samples/invoices.csv`로 내려받을 수 있다.

## 내보내기

CSV 내보내기 5종:

- 계정 CSV
- 시그널 CSV
- 월별 코호트 CSV
- 주별 코호트 CSV
- 플레이북 실행 CSV

XLSX 내보내기:

- 7시트 워크북
- 플레이북 실행 워크북

HTML 인쇄 리포트:

- 경영 리포트
- 계정 리포트

CSV 내보내기는 수식 주입을 방어한다. 선행 공백을 포함해 `=`, `+`, `-`, `@`, 탭, 캐리지 리턴으로 시작하는 값 앞에 `'`를 붙인다. XLSX는 `inlineStr`로 기록한다.

주요 내보내기 경로는 `/api/export/accounts.csv`, `/api/export/signals.csv`, `/api/export/cohorts_monthly.csv`, `/api/export/cohorts_weekly.csv`, `/api/export/playbook_runs.csv`, `/api/export/workbook.xlsx`, `/api/export/runs.xlsx`, `/api/export/report.html`, `/api/export/accounts/<id>/report.html`이다.

## 테스트

단위 테스트:

```bash
python3 -m unittest tests.test_unit
python3 -m unittest tests.test_unit_data
```

API·보안 테스트:

```bash
python3 -m unittest tests.test_api
```

E2E 테스트:

```bash
python3 tests/e2e_playwright.py
```

E2E는 Playwright Chromium이 필요하다. `PLAYWRIGHT_BROWSERS_PATH`와 `LD_LIBRARY_PATH` 환경은 실행 환경에 맞게 설정한다.

실측 결과:

| 구분 | 결과 |
|---|---|
| 단위 | `tests/test_unit.py` 70개 + `tests/test_unit_data.py` 45개 = 115/115 OK |
| API·보안 | `tests/test_api.py` 58/58 OK |
| E2E | Playwright Chromium headless 83/83 PASS |
| 합계 | 단위·API 173개 + E2E 검사 83개 |

E2E는 1440×900과 375×812에서 7탭 전부를 검사했으며 콘솔 오류 0, 페이지 오류 0, 외부 요청 0, 가로 넘침 0이다.

## 폴더 구조

전체 10,156줄이다.

```text
.
├── backend/
│   ├── __init__.py              # 0줄
│   ├── db.py                    # 1,153줄, 12개 테이블 DDL·인덱스, CRUD, 감사 로그, 설정, 카운트
│   ├── scoring.py               # 537줄, 헬스스코어·RFM
│   ├── cohort.py                # 193줄, 코호트 리텐션
│   ├── signals.py               # 413줄, 이탈 시그널 9종·위험 점수
│   ├── playbooks.py             # 395줄, 플레이북 9종·상태 전이·자동 배정
│   ├── exporter.py              # 780줄, CSV·XLSX·HTML 내보내기
│   ├── parsers.py               # 421줄, CSV 6종 파서
│   ├── sample_data.py           # 494줄, 결정론적 샘플 데이터
│   └── server.py                # 840줄, ThreadingHTTPServer, REST API, 보안 가드
├── frontend/
│   ├── index.html               # 481줄
│   ├── styles.css               # 552줄
│   ├── app.js                   # 1,281줄, 바닐라 JS SPA
│   └── favicon.svg              # 7줄
├── tests/
│   ├── test_unit.py             # 799줄, 70 테스트
│   ├── test_unit_data.py        # 625줄, 45 테스트
│   ├── test_api.py              # 796줄, 58 테스트
│   └── e2e_playwright.py        # 389줄, 83 검사
├── samples/                     # 예시 CSV
├── README.md
├── README.en.md
├── ARCHITECTURE.md
├── KMONG_LISTING.md
├── run.sh
├── run.bat
├── Dockerfile
├── requirements.txt
├── .gitignore
└── .dockerignore
```

DB 테이블은 12개다: `accounts`, `account_users`, `usage_daily`, `invoices`, `onboarding_milestones`, `tickets`, `signals`, `playbooks`, `playbook_runs`, `playbook_activity`, `audit_log`, `settings`.

## 보안

- `127.0.0.1` 루프백 전용 바인딩
- Host 가드: `127.0.0.1`, `localhost`, `::1` 외 요청은 403
- Origin 가드: 쓰기 요청의 Origin이 Host와 일치해야 하며, 아니면 403
- 모든 응답에 CSP 적용: `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'`
- `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, Permissions-Policy 적용
- 요청 본문 5MB 상한, 초과 시 413
- JSON Content-Type 검증, 위반 시 415
- CSV 업로드 Content-Type 검증
- 정적 파일 화이트리스트: `/`, `/index.html`, `/styles.css`, `/app.js`, `/favicon.svg` 외 404, 경로 순회 불가
- 프론트엔드 `innerHTML` 금지, `textContent`, `createElement`, `createElementNS`만 사용해 XSS 방지
- CSV 내보내기 수식 주입 방어, XLSX `inlineStr` 기록
- 주요 변경을 감사 로그 `audit_log`에 기록

## 알려진 한계와 면책

- 로컬 단일 사용자 도구이며 인증과 멀티테넌시는 없다.
- 분석 결과는 입력 데이터 품질에 좌우된다.
- 헬스스코어, 시그널, 위험 점수는 규칙 기반 휴리스틱이며 통계적 예측 모델이 아니다.
- 분석 결과는 참고 지표이며 경영 판단의 최종 책임은 고객에게 있다.

## 라이선스

고객 프로젝트 납품물이며 별도 계약에 따른다.