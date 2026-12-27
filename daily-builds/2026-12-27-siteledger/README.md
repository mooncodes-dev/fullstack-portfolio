# SiteLedger v1.0.0

건설·인테리어 견적·공정·물량 산출 워크벤치 — 로컬에서 실행하는 B2B 데스크톱형 웹 앱입니다.

**버전** v1.0.0 · **무의존성** Python 3.10+ 표준 라이브러리만 사용(외부 pip 패키지 0) · **DB** SQLite(WAL) · **프론트엔드** 바닐라 JS SPA(외부 CDN·웹폰트 0) · **로컬 전용** `127.0.0.1` 루프백 바인딩

## 왜 필요한가

견적 물량, 일위대가, 공정표, 설계변경, 발주서가 엑셀 파일 여러 개로 흩어지면 금액이 서로 어긋나고 변경 이력을 추적하기 어렵습니다. SiteLedger는 물량 산출부터 단가, CPM 공정, 변경계약(VO), 리스크, 발주서 출력까지를 한 프로젝트 안에서 같은 숫자로 연결합니다. 설치 없이 로컬에서 실행되며, 데이터는 내 컴퓨터의 SQLite 파일에만 저장됩니다.

## 주요 기능

| 탭 | 기능 |
|---|---|
| 개요 | 프로젝트 KPI, 공급가액·부가세·총액, 계약 대비 마진, 공정·VO·리스크 요약 |
| 물량 산출(BOM) | 구역·공종별 품목, 5종 산출식(area/length/volume/count/manual), 할증·발주량 자동 계산, 할증 시뮬레이션, 공종/구역/단위 집계 |
| 일위대가 | 재료·노무·장비·경비 구성, 일반관리비·이윤 자동 계산, breakdown 라인 입력, 저장 전 미리보기, 공용 라이브러리 |
| 공정표(간트·CPM) | FS/SS/FF/SF 의존성과 lag, forward/backward pass, total/free float, 크리티컬 패스, 작업일 캘린더(요일·공휴일), 순환·누락 경고 |
| 변경계약·리스크 | VO 추가/삭제/변경 diff, 누적 계약 요약과 경고 9종, 리스크 스코어·tier, 결정적 시드 몬테카를로, VO 의사결정 매트릭스 |
| 발주서·내역서 | 벤더/공종 그룹핑 제안, PO 자동 채번·스냅샷, 리드타임 경고, CSV/XLSX/인쇄용 HTML/JSON 출력 |
| 데이터 | 샘플 프로젝트 3종 적재, CSV 가져오기, 프로젝트 백업·복원, 감사 로그 |

디자인은 흑백 미니멀 에디토리얼이며 순흑 다크(`#0A0A0A`)가 기본이고 화이트 라이트 테마로 전환할 수 있습니다.

## 빠른 시작

```bash
# macOS / Linux
./run.sh

# Windows
run.bat

# 직접 실행
python3 backend/server.py --port 8795 --db siteledger.db

# Docker
docker build -t siteledger .
docker run --rm --network host -v siteledger-data:/data siteledger
# 서버가 루프백(127.0.0.1)에만 바인딩하므로 --network host로 호스트에만 노출합니다.
```

브라우저에서 `http://127.0.0.1:8795`를 엽니다. 옵션은 `--host`(루프백만 허용), `--port`, `--db`이며 환경변수 `SITELEDGER_HOST`, `SITELEDGER_PORT`, `SITELEDGER_DB`로도 지정할 수 있습니다. 서버는 루프백 전용으로 바인딩되므로 외부 네트워크에 노출되지 않습니다.

## 화면 미리보기

![데스크톱 다크](shots/desktop-dark-1440.png)

![데스크톱 라이트](shots/desktop-light-1440.png)

![모바일 다크](shots/mobile-dark-375.png)

## 샘플 프로젝트

세 샘플 모두 가상 데이터입니다(실제 회사·개인·연락처 없음).

| 샘플 | BOM | 공급가액 | 기간 | VO 승인 누적 | 리스크 노출 |
|---|---|---|---|---|---|
| `cafe_interior` 카페 ○○ 1호점 인테리어 | 36품목·15공종·6구역 | 54,454,825원 | 29일(2027-01-05~02-09) | 1,446,900원(+2.65%) | 5,480,000원 MEDIUM |
| `apartment_remodel` A아파트 34평 리모델링 | 36품목·14공종·7구역 | 46,696,241원 | 24일(2027-01-12~02-10) | 774,648원(+1.66%) | 2,211,700원 LOW |
| `neighborhood_building` ○○근린생활시설 신축 | 38품목·15공종·6구역 | 265,167,106원 | 104일(2027-02-01~06-04) | 1,991,952원(+0.75%) | 21,750,000원 HIGH |

## CSV 가져오기

BOM 헤더 예시:

```csv
구역,공종,품목코드,품명,규격,단위,산출식,가로,세로,높이,개수,수동수량,할증률,단가,비고
홀,타일공사,TIL-001,바닥 타일,600x600,m²,면적,9500,6200,,1,,5%,38000,
```

일위대가 헤더 예시:

```csv
코드,품명,공종,단위,재료비,노무비,장비비,경비,일반관리비율,이윤율,비고
UP-01,벽 타일 붙임,타일공사,m²,28000,32000,1000,2000,6%,5%,
```

- 샘플 파일: `samples/bom_import_sample.csv`, `samples/unit_prices_import_sample.csv`
- 할증률·요율은 `"5%"`와 `"0.05"` 표기를 모두 허용합니다.
- 인코딩은 UTF-8(BOM 포함), CP949, EUC-KR 등을 자동 감지하고, 구분자(`,` `;` 탭)도 감지합니다.
- 오류 행은 `{row, field, message}`로 수집해 보여주며 유효한 행만 적재합니다. 상한은 5MB, 5,000행, 셀 500자입니다.

## 계산 규칙 요약

| 영역 | 규칙 |
|---|---|
| 반올림 | `Decimal` + ROUND_HALF_UP, 음수는 절대값 기준 후 부호 적용(대칭) |
| BOM 산출식 | area=`length_mm×width_mm/1e6×count`(m²), length=`length_mm/1000×count`(m), volume=`length_mm×width_mm×height_mm/1e9×count`(m³), count, manual. `net_qty`는 소수 3자리 HALF_UP |
| 발주량 | `order_qty = net_qty×(1+waste_rate)`. 단위가 개/EA/개소/set/식/대/인이면 정수 올림, 그 외 소수 3자리 올림. `amount = round_half_up(order_qty×unit_price)` |
| 일위대가 | 직접비=재료+노무+장비+경비, 일반관리비=직접비×6%(기본), 이윤=(직접비+일반관리비)×5%(기본), 단가=합계(VAT 별도). breakdown 라인이 있으면 카테고리 합계가 입력 비용을 덮어씀 |
| 프로젝트 롤업 | BOM 합계 → 일반관리비 → 이윤 → 예비비(기본 3%) → 공급가액 → 부가세(기본 10%) → 총액. 계약 차액과 마진율 표시 |
| CPM | FS/SS/FF/SF + lag 제약식, ES≥0, total_float=LS−ES, 크리티컬은 float≤1e-9, 동률 시 code 사전순으로 대표 경로 결정. 작업일은 요일(1=월…7=일, 기본 월~토)과 공휴일 반영 |
| VO | add는 +, delete는 −, modify는 차이. 직접 증감 → 일반관리비 → 이윤 → 공급가액 → 부가세 → 합계. 누적 경고 9종(VO-CUM-10/20, VO-SINGLE-30 등) |
| 리스크 | 기대비용=p×비용영향, 노출액=기대비용+기대지연×500,000원/일, 스코어 0~100, tier는 노출액 기준 LOW/MEDIUM/HIGH/CRITICAL |
| 몬테카를로 | 삼각분포, 결정적 시드(기본 42), 기본 2,000회(100~20,000), 12버킷 히스토그램, 우발비 권장액=cost P80 |
| 의사결정 매트릭스 | 비용·일정·리스크·긴급도 가중합(0.40/0.25/0.25/0.10), 75점 이상 승인 권장 |

## REST API 한눈에 보기

총 49개 라우트입니다.

| 영역 | 엔드포인트 |
|---|---|
| 헬스·샘플 | `GET /api/health`, `GET /api/samples`, `POST /api/samples/{key}/load` |
| 프로젝트 | `GET/POST /api/projects`, `GET/PUT/DELETE /api/projects/{id}` |
| BOM | `GET/POST /api/projects/{id}/bom`, `PUT/DELETE /api/bom/{id}`, `POST .../bom/recalc`, `POST .../bom/simulate` |
| 일위대가 | `GET/POST /api/projects/{id}/unit-prices`, `PUT/DELETE /api/unit-prices/{id}`, `POST /api/unit-prices/preview` |
| 공정표 | `GET /api/projects/{id}/schedule`, `POST .../schedule/tasks`, `PUT/DELETE /api/schedule/tasks/{id}`, `POST .../schedule/deps`, `DELETE /api/schedule/deps/{id}` |
| 변경계약·리스크 | `GET/POST /api/projects/{id}/change-orders`, `POST /api/change-orders/{id}/decide`, `GET/POST /api/projects/{id}/risks`, `GET /api/projects/{id}/risk-report` |
| 벤더·발주서 | `GET/POST /api/projects/{id}/vendors`, `GET/POST /api/projects/{id}/purchase-orders`, `POST /api/purchase-orders/{id}/issue` |
| 출력·데이터 | `GET /api/projects/{id}/export?type=&format=`, `POST /api/projects/{id}/import`, `GET /api/projects/{id}/backup`, `POST /api/projects/import-backup`, `GET /api/audit-logs` |

오류 응답 형식은 `{"error": {"code", "message", "details"}}`이며 상태 코드는 400/403/404/405/409/413/500을 사용합니다.

## 프로젝트 구조

```
backend/
├── db.py            SQLite WAL 스키마·CRUD·감사 로그·meta
├── estimator.py     BOM 물량 산출·일위대가·롤업·할증 시뮬레이션·집계
├── scheduler.py     CPM·간트·작업일 캘린더·순환 탐지·진행률 롤업
├── change_order.py  VO diff·누적 경고·리스크 스코어·몬테카를로·의사결정
├── procurement.py   PO 채번·리드타임 경고·CSV/HTML/XLSX/JSON 출력
├── parsers.py       안전 CSV 파서(인코딩·구분자·헤더 매핑·행별 오류)
├── sample_data.py   samples/*.json 로더
└── server.py        ThreadingHTTPServer REST API·보안 헤더·정적 화이트리스트
frontend/
├── index.html       7탭 SPA 마크업
├── styles.css       흑백 미니멀 에디토리얼, 다크/라이트 테마
├── app.js           바닐라 JS 상태관리·탭별 렌더·간트·히스토그램
└── favicon.svg
samples/             샘플 프로젝트 JSON 3종, CSV 가져오기 예시 2종
tests/               단위·API 통합·Playwright E2E 테스트
run.sh · run.bat · Dockerfile
```

## 테스트 실행

```bash
python3 -m unittest discover -s tests -p "test_unit.py"   # 119 tests OK
python3 -m unittest discover -s tests -p "test_api.py"    # 67 tests OK
python3 tests/e2e_playwright.py                           # 131 checks PASS
```

E2E는 `pip install playwright` 후 브라우저 설치가 필요합니다. 단위 테스트는 도메인 계산(CPM 예제, VO 감액, 몬테카를로 결정성 등)을, API 테스트는 실제 HTTP 서버를 기동해 CRUD·오류 코드·보안 헤더·Export·동시성을 검증합니다. E2E는 1440×900과 375×812에서 전 탭 가로 넘침 0, 콘솔 오류 0, 외부 요청 0을 확인했습니다.

## 보안·개인정보

- 서버는 `127.0.0.1` 루프백 전용으로 바인딩되며 인증·멀티테넌시는 없습니다. 인터넷 노출용이 아닙니다.
- 외부 요청이 없습니다. CDN, 웹폰트, 분석 스크립트를 불러오지 않습니다.
- CSV 출력은 수식 인젝션(`=`, `+`, `-`, `@` 등 시작 셀)에 `'`를 접두해 방어하고, 인쇄용 HTML은 모든 사용자 데이터를 이스케이프합니다.
- 보안 헤더(CSP, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`)와 Host/Origin/Content-Type 가드를 적용합니다.
- 요청 본문 상한은 5MB이며 정적 파일은 화이트리스트 경로만 제공합니다.

## 알려진 한계 및 면책

- 로컬 단일 사용자 도구입니다. 인터넷 노출용 SaaS가 아닙니다.
- 실제 표준 품셈·고시 단가 데이터베이스는 내장되어 있지 않습니다. 단가는 사용자가 입력하거나 가져와야 하며, 샘플 수치와 단가는 모두 가상 예시입니다.
- 세금계산서 발행, 전자조달/ERP 연동, 도면(CAD/BIM) 자동 물량 산출, 모바일 네이티브 앱, 다국어 UI는 포함되지 않습니다.
- PDF 직접 출력 대신 인쇄 최적화 HTML을 제공하며 브라우저에서 PDF로 저장할 수 있습니다.
- Windows 실기에서 `run.bat` 실행은 검증되지 않았습니다(Linux에서 로직 검증).
- 법적 효력이 있는 계약서·견적서 양식이 아니며, 최종 금액과 계약 판단의 책임은 사용자 및 발주처에 있습니다.
- 판매·수익 등 성과를 보장하지 않습니다.

## 라이선스·사용 안내

소스 제공 패키지입니다. 상업 이용 전에는 별도 협의가 필요합니다.