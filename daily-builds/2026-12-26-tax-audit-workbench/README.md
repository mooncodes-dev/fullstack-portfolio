# LedgerGuard — 세무·회계 기장 보조 및 증빙 이상거래 탐지 워크벤치

법인카드 명세 · 통장 입출금 · 매입 증빙(세금계산서/영수증)을 한곳에 모아 **3자 교차대조**, **계정과목 자동 분류와 분개 제안**, **증빙 이상거래 탐지**, **부가세·원천세 마감 체크리스트**를 처리하는 로컬 실행형 실무 워크벤치입니다.

- 버전: **v1.0.0**
- 실행 환경: Python 3.10+ (서버·엔진·내보내기는 표준 라이브러리만으로 동작, XLSX는 `openpyxl` 권장)
- 데이터 저장: 로컬 SQLite 파일 1개 (`data/ledgerguard.db`)
- 화면: 순흑 다크 기본(`#0A0A0A` / `#111111`) + 화이트 라이트 토글, 1440px 데스크톱·375px 모바일 대응

> **면책** — LedgerGuard는 세무·회계 검토를 **보조**하는 도구입니다. 탐지 결과·분개 제안·부가세/원천세 후보는 추가 확인이 필요한 후보 목록이며, **최종 신고·회계처리 판단은 거래 사실관계와 최신 법령을 확인한 세무사 또는 회계담당자가 결정**해야 합니다. 특정 절세·환급·수익을 보장하지 않으며, 샘플 데이터는 전부 가상입니다.

---

## 1. 주요 기능

| 영역 | 구현 내용 |
|---|---|
| 멀티 소스 수집·정규화 | CSV(UTF-8 BOM / UTF-8 / CP949 / EUC-KR, 쉼표·탭·세미콜론) + XLSX, 한글 헤더 변형 자동 매핑, 금액(`1,200원`, `₩1,200`, `(1,200)`, `1,200-`)·날짜(다양한 포맷 + Excel 일련번호)·시간 정규화, 잘못된 행 경고와 건너뜀, 재업로드 중복 방지(안정 해시 ID) |
| 복식부기 분류·분개 제안 | 27개 표준 계정과목 체계, 23개 기본 키워드 규칙(우선순위·복합 키워드·제외어), 신뢰도 점수와 매칭 근거 저장, 계정과목 수동 오버라이드(거래처 단위) 및 규칙 학습, 차변/대변/부가세대급금 자동 분개(공급가액·세액 분리, 불공제 계정은 비용 합산) |
| 3자 교차대조 | 카드↔증빙, 통장↔증빙, 카드 사용↔카드대금 출금 대조. 승인번호·사업자번호·금액·일자·상호 유사도(Dice) 점수화 + 탐욕 최적 일대일 배정. 상태: `MATCHED` / `AMT_DIFF` / `DATE_DIFF` / `UNPAID` / `NO_PROOF` / `CARD_ONLY` / `CARD_SETTLEMENT_DIFF` / `REVIEW` |
| 증빙 이상거래 탐지 | 16개 결정론적 시그널(A01~A16): 접대비 3만원 초과 적격증빙 미확인, 경조사비 20만원 초과, 분할 결제(쪼개기), 심야 결제, 주말·공휴일, 중복 결제, 고액 지출, 현금 증빙 미수취, 거래처 이상치, 반복 소액, 동일 증빙번호 중복, 증빙 금액 불일치, 미결제 증빙, 통장 지출 증빙 미연결, 결제-증빙 금액/일자 불일치. 등급(HIGH/MEDIUM/LOW) + 근거·권고조치 + 위험지수(0~100) |
| 부가세·원천세 마감 | 공제/불공제/검토 후보 분류(접대비 불공제, 차량유지비 검토 등), 지급 후보 기준 원천세 후보(사업소득 3.3%, 기타소득 8.8%, 일용근로 — 예상 세액 표시), 10항목 마감 체크리스트 자동 생성·상태/메모 영속화 |
| 리포트 내보내기 | CSV(UTF-8 BOM, `= + - @` 수식 인젝션 방어), XLSX(요약/분개장/이상거래/교차대조/체크리스트 5시트, openpyxl + stdlib 폴백), HTML 인쇄용 감사 리포트(`@media print` 최적화) |
| 검토 워크벤치 UI | 개요 KPI·계정과목별 지출·위험 등급 분포·상위 거래처·HIGH 우선 검토, 분개장 필터/검색/상세 드로어, 이상거래 등급·상태 필터와 상태/메모 저장, 대조·세무 마감·규칙 CRUD·감사 로그 |
| 부가 기능 | 선택적 LLM 소명 요청 초안(호환 API 설정 시 호출, 미설정 시 결정론적 템플릿), 모든 조작 감사 로그, 로컬호스트 바인딩·CSP·보안 헤더 |

---

## 2. 빠른 시작

### 2.1 실행

```bash
# macOS / Linux
chmod +x run.sh && ./run.sh

# Windows
run.bat

# 직접 실행
python3 backend/server.py --host 127.0.0.1 --port 8765 --db data/ledgerguard.db
```

브라우저에서 `http://127.0.0.1:8765` 접속 → **「샘플 불러오기」**를 누르면 가상 샘플 워크스페이스가 생성됩니다.

- 처음 실행 시 `data/ledgerguard.db`와 기본 규칙 23개가 자동 생성됩니다.
- 설정 파일이 필요하면 `config.example.json`을 `config.json`으로 복사해 수정하세요(환경변수 `LEDGERGUARD_HOST`, `LEDGERGUARD_PORT`, `LEDGERGUARD_DB`, `LEDGERGUARD_CONFIG` 우선).
- XLSX 업로드/스타일 내보내기를 사용하려면 `pip install openpyxl` (미설치 시 XLSX 내보내기는 내장 표준 라이브러리 writer로 자동 폴백).

### 2.2 테스트

```bash
python3 tests/test_unit.py          # 단위 테스트 46개 (파서/분류/분개/대조/탐지/컴플라이언스/내보내기/보안)
python3 tests/test_api.py           # REST API 통합 테스트 18개 (실서버 + 임시 SQLite)
python3 tests/e2e_playwright.py     # Playwright E2E 53개 체크 + 스크린샷 3장 + 콘솔 오류 0 검증
```

E2E는 `pip install playwright && playwright install chromium` 후 실행합니다. 결과는 `tests/e2e_report.json`에 저장됩니다.

최근 실행 결과(요약):

| 구분 | 결과 |
|---|---|
| 단위 테스트 | **46 / 46 통과** |
| API 테스트 | **18 / 18 통과** |
| E2E (Playwright, Chromium) | **53 / 53 통과**, 콘솔 오류 0, 가로 넘침 0 (1440px·375px 전 탭) |
| 샘플 데이터 | 거래 79건(카드 49 / 통장 15 / 증빙 15), 이상거래 30건(HIGH 8 / MEDIUM 15 / LOW 7), 대조 불일치 8건, 위험지수 99 |

### 2.3 샘플 CSV 살펴보기

`samples/` 폴더에 가상 데이터 3종이 있습니다(첫 줄에 `# 가상 샘플 데이터` 주석, 파서가 자동 무시).

| 파일 | 내용 | 헤더 예시 |
|---|---|---|
| `samples/sample_card_2026-11.csv` | 법인카드 49건 | 승인일자, 승인시간, 가맹점명, 사업자번호, 승인금액, 공급가액, 부가세, 승인번호, 카드번호, 이용내역, 승인구분 |
| `samples/sample_bank_2026-11.csv` | 통장 15건(입금 2 포함) | 거래일자, 거래시간, 적요, 거래처명, 출금액, 입금액, 거래후잔액, 거래번호, 상대사업자번호 |
| `samples/sample_invoices_2026-11.csv` | 매입 증빙 15건 | 작성일자, 공급자상호, 사업자등록번호, 공급가액, 세액, 합계금액, 문서번호, 증빙종류, 품목명, 비고 |

---

## 3. 데이터 업로드 규칙

- **지원 형식**: `.csv`, `.txt`(구분자 자동 감지: `,` `\t` `;` `|`), `.xlsx`(첫 시트, 첫 행 헤더)
- **인코딩**: UTF-8(BOM) → UTF-8 → CP949 → EUC-KR 순 자동 판별
- **헤더 변형 예시** (일부)
  - 카드: `승인일자/사용일자/이용일자`, `가맹점명/가맹점/사용처`, `승인금액/이용금액`, `승인번호`, `이용내역/비고`
  - 통장: `거래일자/거래일`, `적요/기재내용`, `출금액/출금`, `입금액/입금`, `거래금액 + 입출금구분`
  - 증빙: `작성일자/발급일자`, `공급자상호/상호`, `공급가액`, `세액`, `합계금액/총액`, `문서번호/승인번호`, `증빙종류`
- **필수 열**: 카드(일자·가맹점·금액), 통장(일자·거래처/적요 + 출금/입금/금액 중 하나), 증빙(일자·상호·금액)
- **중복 방지**: 같은 파일을 다시 올리면 동일 해시 ID 행은 건너뜁니다(신규 0 · 중복 N으로 보고).
- **크기 제한**: 요청 본문 최대 10MB.
- `#`으로 시작하는 줄과 빈 줄은 주석/공백으로 건너뜁니다.

업로드 결과에는 인식 건수, 신규/중복/오류 건너뜀 건수, 판별된 인코딩·구분자, 인식된 표준 필드, 경고 메시지가 표시됩니다.

---

## 4. 화면 구성

| 탭 | 내용 |
|---|---|
| **개요** | 분석 기간, 총 지출(카드+통장), 거래 건수, HIGH 이슈, 대조 불일치, 위험지수 KPI · 계정과목별 지출 · 위험 등급 분포 · 상위 거래처 · HIGH 우선 검토 목록 · 면책 문구 |
| **분개장** | 출처/계정과목/상태 필터 + 검색. 행 클릭 → 거래 상세 드로어(분개 제안, 계정과목 오버라이드, 검토 상태·메모, 규칙 학습, 소명 초안) |
| **이상거래** | 등급(전체/HIGH/MEDIUM/LOW)·상태 필터, 이슈별 근거·권고조치, 상태/메모 저장, 소명 초안 모달 |
| **3자 대조** | 상태 칩 요약과 대조 레코드 표(유형·상태·상세·금액차·일자차·매칭점수) |
| **세무 마감** | 공제/불공제 후보·원천세 후보 KPI, 10항목 체크리스트(상태/메모 저장), 부가세 후보 표, 원천세 후보 표, 면책 문구 |
| **규칙** | 새 규칙 추가(계정·키워드·제외어·우선순위), 전체 규칙 활성/삭제, 담당자 오버라이드 목록·삭제 |
| **감사 로그** | 업로드·검토·오버라이드·규칙 변경 등 모든 조작 이력 |

상단 바의 **인쇄 리포트**(HTML) / **XLSX** 버튼으로 현재 워크스페이스의 리포트를 바로 열거나 내려받을 수 있습니다.

---

## 5. REST API 요약

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/health` | 상태 확인 |
| GET | `/api/meta` | 계정과목표·상태값·면책 문구 등 UI 메타 |
| GET / POST | `/api/workspaces` | 워크스페이스 목록 / 생성 |
| POST | `/api/demo/load` | 가상 샘플 워크스페이스 생성(이미 있으면 재사용) |
| POST | `/api/workspaces/{ws}/upload` | `{source, filename, content_base64}` 업로드·파싱·재분류·재탐지 |
| GET | `/api/workspaces/{ws}/summary` | KPI·계정별 지출·상위 거래처·컴플라이언스 요약 |
| GET | `/api/workspaces/{ws}/transactions` | `source`·`account`·`status`·`severity`·`q` 필터 |
| PATCH | `/api/workspaces/{ws}/transactions/{id}` | 검토 상태/메모, 계정과목 오버라이드(`account_code`), 규칙 학습(`learn_rule`) |
| GET | `/api/workspaces/{ws}/findings` | `severity`·`status` 필터 |
| PATCH | `/api/workspaces/{ws}/findings/{id}` | 이슈 검토 상태/메모 저장(위험지수 재계산) |
| GET | `/api/workspaces/{ws}/reconciliations` | 3자 대조 레코드 |
| GET | `/api/workspaces/{ws}/compliance` | 부가세·원천세 후보, 체크리스트, 요약, 면책 |
| PATCH | `/api/workspaces/{ws}/checklist/{code}` | 체크리스트 상태/메모 저장 |
| POST | `/api/workspaces/{ws}/reclassify` | 규칙 기준 전체 재분류 + 재대조 + 재탐지 |
| GET / POST | `/api/rules`, PATCH/DELETE `/api/rules/{id}` | 규칙 CRUD(기본 규칙은 삭제 대신 비활성화) |
| GET / DELETE | `/api/workspaces/{ws}/overrides[/{merchant_key}]` | 오버라이드 목록 / 삭제 |
| GET | `/api/workspaces/{ws}/audit-log` | 감사 로그(최신순) |
| POST | `/api/workspaces/{ws}/llm/draft` | 소명 요청 초안(`finding_id` 또는 `txn_id`; LLM 미설정 시 템플릿) |
| GET | `/api/workspaces/{ws}/export?format=csv|xlsx|html&kind=...` | `kind`: journal, findings, reconciliation, checklist, vat, withholding |

모든 API는 로컬 서버(`127.0.0.1`)에서만 동작하며 인증 없이 로컬 사용을 전제로 합니다. 외부에 노출하지 마세요.

---

## 6. 디렉터리 구조

```
2026-12-26-tax-audit-workbench/
├── backend/
│   ├── parsers.py       # CSV/XLSX 파싱·인코딩·헤더 매핑·금액/날짜 정규화
│   ├── classifier.py    # 계정과목표, 기본 규칙 23개, 분류·분개 생성
│   ├── audit.py         # 3자 대조(점수 기반 매칭) + 이상거래 시그널 A01~A16
│   ├── compliance.py    # 부가세/원천세 후보, 마감 체크리스트
│   ├── exporter.py      # CSV(수식 인젝션 방어), XLSX(2중 writer), HTML 인쇄 리포트
│   ├── sample_data.py   # 가상 샘플 데이터 생성기
│   ├── engine.py        # 수집→분류→대조→탐지→체크리스트 오케스트레이션
│   ├── db.py            # SQLite 스키마·영속화
│   └── server.py        # stdlib HTTP 서버 + REST API + 정적 파일
├── frontend/
│   ├── index.html       # SPA 셸
│   ├── styles.css       # 다크/라이트 무채색 테마, 반응형
│   ├── app.js           # 상태관리·렌더링·이벤트 (외부 의존성 0)
│   └── favicon.svg
├── samples/             # 가상 샘플 CSV 3종
├── tests/
│   ├── test_unit.py     # 단위 테스트 46개
│   ├── test_api.py      # API 테스트 18개
│   ├── e2e_playwright.py# E2E 53체크 + 스크린샷
│   └── e2e_report.json  # E2E 결과 기록
├── shots/               # 스크린샷(desktop-dark-1440 / desktop-light-1440 / mobile-dark-375)
├── .vscode/tasks.json   # VS Code 작업(서버 실행·테스트·샘플 재생성)
├── config.example.json
├── run.sh / run.bat
├── requirements.txt
├── README.md
├── ARCHITECTURE.md
└── KMONG_LISTING.md
```

---

## 7. 보안·개인정보 설계

- **로컬 처리**: 외부 서버로 데이터를 전송하지 않습니다(선택적 LLM 초안 기능을 관리자가 명시적으로 설정한 경우에만 해당 항목 1건의 요약 컨텍스트를 전송).
- **바인딩**: 기본 `127.0.0.1`. CSP(`default-src 'self'`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer` 적용, 정적 파일 화이트리스트로 경로 순회 차단.
- **출력 이스케이프**: UI 렌더링 시 HTML 이스케이프, HTML 리포트 전 항목 이스케이프.
- **수식 인젝션 방어**: CSV/XLSX 문자열 셀이 `=`, `+`, `-`, `@`, 탭/CR로 시작하면 `'` 접두사로 무력화(단, 숫자 셀은 그대로 숫자). 인라인 `<style>`/`<script>` 없이 CSP 호환.
- **비밀값**: 저장소에 API 키·비밀번호가 0건. LLM 키는 환경변수 이름(`api_key_env`, 기본 `LG_LLM_API_KEY`)만 설정 파일에 기록합니다.
- **샘플 데이터**: 실제 사업자번호·이메일·전화번호 없음. 사업자번호는 `000-00-000xx`, 파일 첫 줄에 가상 데이터 명시.

---

## 8. 알려진 한계

- 법령·공휴일 목록은 참고용 기본값(2026년 근사)이며, 마감 시 최신 고시·회사 정책으로 확인해야 합니다.
- 임계치(3만원, 20만원, 100만원, 30만원 쪼개기 등)는 조정 가능한 내부 기본값이며, 법적 판정이 아닙니다.
- 외화 거래, 할부·부분환불 상계, 수정세금계산서 음수 연결, ERP 직접 연동은 v1.0.0 범위에 포함되지 않습니다(Premium 맞춤 범위).
- 단일 서버·단일 사용자 로컬 실행을 전제로 하며, 다중 사용자 권한 관리·클라우드 동기화는 제공하지 않습니다.
