# PolicyGuard v1.0.0

개인정보처리방침·내부 규정 감사 스튜디오. B2B SaaS 법무·정보보호 담당자가 개인정보처리방침, 이용약관, 내부 보안규정, 위탁·국외이전 명세서 등 문서 5종을 한곳에 올리면 조항 단위 분할·분류, 문서 간 충돌 탐지, 개정안 diff, 개인정보보호법 체크리스트 평가, 증빙 관리, 감사 로그, 감사 리포트 내보내기를 로컬 환경에서 수행할 수 있습니다.

## 주요 기능

- 문서 업로드와 조항 분할·분류: Markdown, TXT, CSV 문서를 조항 단위로 나누고 수집·이용·제3자 제공·위탁·국외이전·파기·권리·보안·보호책임자·연락처 등으로 분류합니다.
- 화면 7탭: 개요, 문서·조항, 충돌 탐지, 개정안 diff, 체크리스트, 증빙 관리, 감사 로그.
- 문서 간 충돌 10종 규칙 탐지: 보유기간, 제3자 제공, 국외이전, 위탁, 파기, 필수 기재사항, 보호책임자·연락처, 모호 표현, 버전·시행일, 안전성 확보조치를 점검합니다.
- 개정안 줄/단어 diff: 원문과 개정안을 줄 단위 unified diff와 단어 단위 diff로 비교하고 제안·승인·반려·적용 상태 전이를 관리합니다.
- 개인정보보호법 체크리스트 20항목 자동 평가: 항목별 판정 근거, 가중치, 점수, 커버리지, 등급을 제공합니다.
- 증빙 관리: 증빙 등록, 상태 관리, 파일 첨부·다운로드, SHA-256과 바이트 크기 기록을 지원합니다.
- 감사 로그: 문서, 분석, 충돌, 개정안, 체크리스트, 증빙, 샘플, 초기화, 내보내기 작업을 기록합니다.
- 내보내기: CSV 6종, XLSX 6시트, HTML 인쇄 리포트를 제공합니다.

## 스크린샷

![데스크톱 다크 화면](shots/desktop-dark-1440.png)

![데스크톱 라이트 화면](shots/desktop-light-1440.png)

![모바일 다크 화면](shots/mobile-dark-375.png)

## 기술 스택

| 구분 | 내용 |
|---|---|
| 백엔드 | Python 3.10+ 표준 라이브러리만 사용 |
| 데이터베이스 | SQLite WAL |
| 프론트엔드 | 바닐라 JS SPA, 순수 SVG 차트 |
| 외부 의존성 | 0개. CDN, 웹폰트, 외부 pip 패키지 없음 |
| XLSX 생성 | `zipfile`과 XML 직접 생성 |
| 서버 바인딩 | `127.0.0.1` 루프백 전용 |
| 기본 포트 | `8798` |
| 기본 DB 파일 | `policyguard.db` |

## 폴더 구조

```text
backend/__init__.py          (빈 파일)
backend/db.py                (11테이블 DDL·CRUD·audit)
backend/parser.py            (Markdown/TXT/CSV 조항 분할·카테고리·사실 추출)
backend/conflicts.py         (문서 간 충돌 탐지 10규칙)
backend/diff_engine.py       (줄/단어 diff·개정안 상태 전이)
backend/compliance.py        (PIPA 체크리스트 20항목 평가·점수)
backend/exporter.py          (CSV 수식 인젝션 방어·XLSX 6시트·HTML 인쇄 리포트)
backend/sample_data.py       (가상 B2B SaaS 회사 문서 5종·증빙·개정안·결정론 시드)
backend/server.py            (REST 라우트·보안 가드)
frontend/index.html
frontend/styles.css
frontend/app.js
frontend/favicon.svg
tests/test_unit.py
tests/test_unit_data.py
tests/test_api.py
tests/e2e_playwright.py
samples/documents_import_sample.csv
samples/evidence_import_sample.csv
README.md / README.en.md / ARCHITECTURE.md / KMONG_LISTING.md
run.sh / run.bat / Dockerfile / requirements.txt
```

## 설치·실행

요구사항은 Python 3.10+입니다. 외부 패키지 설치는 필요하지 않습니다.

```bash
python3 backend/server.py
```

macOS·Linux에서는 다음 스크립트로도 실행할 수 있습니다.

```bash
./run.sh
```

Windows에서는 다음 파일을 실행합니다.

```bat
run.bat
```

기본 접속 주소는 다음과 같습니다.

```text
http://127.0.0.1:8798
```

환경변수로 호스트, 포트, DB 파일을 바꿀 수 있습니다.

| 환경변수 | 기본값 | 설명 |
|---|---|---|
| `POLICYGUARD_HOST` | `127.0.0.1` | 서버 바인딩 호스트. 로컬 실행 전용 |
| `POLICYGUARD_PORT` | `8798` | 서버 포트 |
| `POLICYGUARD_DB` | `policyguard.db` | SQLite DB 파일 경로 |

예시:

```bash
POLICYGUARD_PORT=8798 POLICYGUARD_DB=policyguard.db python3 backend/server.py
```

## Docker 실행

```bash
docker build -t policyguard . && docker run --rm -p 127.0.0.1:8798:8798 policyguard
```

컨테이너는 포트 퍼블리시를 위해 `POLICYGUARD_HOST=0.0.0.0`과 `POLICYGUARD_ALLOW_REMOTE=1`로 실행되며, 호스트 포트는 반드시 `127.0.0.1`에만 바인딩하는 것을 권장합니다. 실행 후 브라우저에서 `http://127.0.0.1:8798`에 접속합니다. DB와 업로드 파일을 유지하려면 `/data`에 볼륨을 마운트하세요(예: `-v policyguard-data:/data`). 서버는 인증이 없으므로 신뢰된 네트워크 외부에 노출하지 마십시오.

## 첫 사용법

1. 서버를 실행하고 `http://127.0.0.1:8798`에 접속합니다.
2. 상단 또는 빈 상태 화면에서 **샘플 불러오기**를 눌러 가상 B2B SaaS 회사 문서 5종, 증빙 14건, 개정안 5건을 적재합니다.
3. **분석 실행**을 눌러 충돌 탐지와 체크리스트 평가를 실행합니다.
4. **개요** 탭에서 문서 수, 조항 수, 사실 수, 충돌 심각도, 규칙별 건수, 체크리스트 점수와 등급, 증빙 상태를 확인합니다.
5. **문서·조항** 탭에서 문서 상세, 조항, 추출 사실을 확인하고 검색·카테고리 필터를 사용합니다. 파일 가져오기와 텍스트 붙여넣기 등록도 이 탭에서 수행합니다.
6. **충돌 탐지** 탭에서 finding 근거와 권고안을 확인하고 해결·무시·다시 열기 또는 개정안 초안 생성을 수행합니다.
7. **개정안 diff** 탭에서 원문, 개정안, unified diff, 단어 diff, 통계, 상태 이력을 확인하고 제안·승인·반려·적용을 진행합니다.
8. **체크리스트** 탭에서 PIPA 20항목 판정 근거를 확인하고, 필요한 경우 수동 상태와 증빙 메모를 저장합니다.
9. **증빙 관리** 탭에서 증빙을 추가·수정·삭제하고 파일을 첨부·다운로드합니다.
10. **감사 로그** 탭에서 작업 이력을 확인합니다.
11. 상단 버튼으로 XLSX, HTML, CSV 리포트를 내보냅니다.

실제 문서를 사용할 때는 문서·조항 탭에서 `.md`, `.txt`, `.csv` 파일을 가져오거나 텍스트를 붙여넣어 등록한 뒤 분석을 다시 실행하세요.

## 화면 7탭

| 순서 | 탭 | `data-tab` | 주요 내용 |
|---:|---|---|---|
| 1 | 개요 | `overview` | 회사 정보, KPI, 심각도·규칙 분포, 체크리스트 점수, 증빙 상태, 최근 감사 로그 |
| 2 | 문서·조항 | `documents` | 문서 목록·상세, 조항 표, 사실 표, 검색, 카테고리 필터, 파일 가져오기, 문서 등록·삭제 |
| 3 | 충돌 탐지 | `conflicts` | 규칙 목록, finding 표, 심각도·상태·규칙·문서 필터, 상태 변경, 개정안 초안 생성 |
| 4 | 개정안 diff | `amendments` | 개정안 목록·상세, unified diff, 단어 diff, 통계, 상태 이력, 상태 전이 |
| 5 | 체크리스트 | `checklist` | PIPA 20항목, 점수·커버리지·등급, 평가 실행, 수동 상태·증빙 메모 저장 |
| 6 | 증빙 관리 | `evidence` | 증빙 표, 상태·유형 필터, 추가·수정·삭제, 파일 첨부·다운로드 |
| 7 | 감사 로그 | `audit` | 시각·행위자·동작·엔터티·상세 표, 동작·엔터티 필터, 조회 개수 제한 |

## 충돌 규칙 10종

| rule_code | 이름 | 심각도 | 설명 |
|---|---|---|---|
| `RET-001` | 보유기간 불일치 | HIGH | 문서 간 보유·보존기간이 서로 다릅니다. |
| `PROV-001` | 제3자 제공 고지 불일치 | CRITICAL | 한 문서에서는 제3자 제공이 없다고 하고 다른 문서에서는 제공 사실이 확인됩니다. |
| `OVER-001` | 국외이전 고지 누락·불완전 | CRITICAL/HIGH | 개인정보처리방침에 국외이전 고지가 없거나 국가·시기·방법·수령자·연락처 등 필수 항목이 누락됩니다. |
| `OUT-001` | 처리 위탁 고지 누락 | HIGH | 개인정보처리방침에 위탁 고지가 없고 다른 문서에 위탁 사실이 있습니다. |
| `DEST-001` | 파기 방법·시점 불일치 | HIGH | 문서 간 파기 방법 또는 파기 시점이 정규화 후에도 다릅니다. |
| `MISS-001` | 필수 기재사항 누락 | HIGH | 개인정보처리방침 필수 기재사항이 누락됩니다. |
| `OWN-001` | 보호책임자·연락처 불일치 | MEDIUM | 보호책임자 또는 연락처 대표값이 문서 간 다릅니다. |
| `VAG-001` | 모호 표현 | LOW/MEDIUM | 상당한 기간, 일정 기간, 필요한 범위 등 모호한 표현이 조항에 포함됩니다. 매치 1개는 LOW, 2개 이상은 MEDIUM이며 최대 25건까지 탐지합니다. |
| `VER-001` | 버전·시행일 불일치 | MEDIUM | 개정일이 시행일보다 늦거나 같은 문서 유형에서 버전 순서와 시행일 순서가 어긋납니다. |
| `SEC-001` | 안전성 확보조치 누락 | HIGH | 접근 통제, 암호화, 접속기록, 백업, 물리적 조치, 악성프로그램 대응 등 안전성 확보조치 항목이 전체 활성 문서 어디에도 없습니다. |

## 체크리스트 20항목 요약

체크리스트는 `PIPA-01`부터 `PIPA-20`까지 20항목이며 각 항목 가중치는 5.0입니다. 상태는 `pass`, `partial`, `fail`, `na`, `not_assessed`를 사용합니다. 점수는 `na`와 `not_assessed`를 분모에서 제외하고, 커버리지는 전체 항목 중 평가된 항목 비율입니다.

| 항목 코드 | 요약 |
|---|---|
| `PIPA-01` | 처리 목적 명시 |
| `PIPA-02` | 처리 항목 명시 |
| `PIPA-03` | 보유·이용 기간 명시 |
| `PIPA-04` | 제3자 제공 고지 |
| `PIPA-05` | 처리 위탁 고지 |
| `PIPA-06` | 국외이전 고지 |
| `PIPA-07` | 파기 절차·방법 명시 |
| `PIPA-08` | 정보주체 권리·행사 방법 명시 |
| `PIPA-09` | 안전성 확보조치 명시 |
| `PIPA-10` | 개인정보 보호책임자 명시 |
| `PIPA-11` | 해당 여부와 적용 범위 확인 |
| `PIPA-12` | 수집 출처·방법 확인 |
| `PIPA-13` | 동의·고지 문구 확인 |
| `PIPA-14` | 해당 여부와 예외 조건 확인 |
| `PIPA-15` | 해당 여부와 예외 조건 확인 |
| `PIPA-16` | 해당 여부와 예외 조건 확인 |
| `PIPA-17` | 내부 관리·교육 절차 확인 |
| `PIPA-18` | 접근 통제·기록 관리 확인 |
| `PIPA-19` | 위탁·국외이전 상세 고지 확인 |
| `PIPA-20` | 연락처·문의 창구 명시 |

샘플 데이터 기준 체크리스트 결과는 pass 13건, partial 0건, fail 3건, na 4건, not_assessed 0건, 점수 81.2, 커버리지 100.0, 등급 B입니다.

## 개정안 상태 전이

```text
draft -> proposed -> approved -> applied
                  -> rejected -> draft
         approved -> rejected
         applied  -> 전이 없음
```

| 현재 상태 | 가능한 다음 상태 |
|---|---|
| `draft` | `proposed` |
| `proposed` | `approved`, `rejected` |
| `approved` | `applied`, `rejected` |
| `rejected` | `draft` |
| `applied` | 없음 |

`applied` 상태 개정안은 삭제할 수 없습니다. 허용되지 않은 상태 전이는 API에서 409로 거부됩니다.

## 내보내기 형식

| 형식 | 내용 |
|---|---|
| CSV 6종 | 충돌, 조항, 체크리스트, 개정안, 증빙, 사실 |
| XLSX 6시트 | 요약, 문서, 충돌, 체크리스트, 개정안, 증빙 |
| HTML 리포트 | 인쇄용 감사 리포트. 외부 요청 참조 없음 |

CSV는 UTF-8 BOM과 CRLF 줄바꿈을 사용하며 모든 셀에 수식 인젝션 방어를 적용합니다. 내보내기 성공 시 이력이 기록됩니다.

## REST API 요약

API 경로는 모두 `/api` 접두사를 사용합니다. 별도 표기가 없으면 응답은 JSON이며 성공 상태코드는 200입니다.

| 메서드 | 경로 | 설명 |
|---|---|---|
| GET | `/api/health` | 상태 확인. `{"status":"ok","version":"1.0.0"}` 반환 |
| GET | `/api/summary` | 개요 요약 조회 |
| GET | `/api/settings` | 설정 조회 |
| PUT | `/api/settings` | 설정 병합 저장 |
| POST | `/api/sample/load` | 샘플 적재 |
| POST | `/api/reset` | 전체 데이터 초기화 후 체크리스트 재시드 |
| POST | `/api/analysis/run` | 충돌 탐지와 체크리스트 평가 실행 |
| GET | `/api/documents` | 문서 목록 |
| POST | `/api/documents` | 문서 생성 |
| GET | `/api/documents/<id>` | 문서 상세, 조항, 사실 조회 |
| PUT | `/api/documents/<id>` | 문서 수정 |
| DELETE | `/api/documents/<id>` | 문서 삭제 |
| POST | `/api/documents/import` | 문서 파일 또는 목록 가져오기 |
| GET | `/api/clauses` | 조항 조회. `document_id`, `category`, `q` 필터 |
| GET | `/api/facts` | 사실 조회. `document_id`, `fact_type` 필터 |
| GET | `/api/conflicts/rules` | 충돌 규칙 10종 조회 |
| GET | `/api/findings` | finding 목록과 집계 |
| GET | `/api/findings/<id>` | finding 상세 |
| PATCH | `/api/findings/<id>` | finding 상태 변경 |
| GET | `/api/amendments` | 개정안 목록과 집계 |
| POST | `/api/amendments` | 개정안 생성 |
| GET | `/api/amendments/<id>` | 개정안 상세, diff, 이벤트 |
| PUT | `/api/amendments/<id>` | 개정안 수정 |
| DELETE | `/api/amendments/<id>` | 개정안 삭제 |
| POST | `/api/amendments/<id>/transition` | 개정안 상태 전이 |
| GET | `/api/amendments/<id>/diff` | unified diff, 단어 diff 연산, 통계 |
| POST | `/api/amendments/from-finding/<finding_id>` | finding 기반 개정안 초안 생성 |
| GET | `/api/checklist` | 체크리스트 항목과 요약 |
| POST | `/api/checklist/evaluate` | 체크리스트 평가 실행 |
| PATCH | `/api/checklist/<item_code>` | 체크리스트 수동 수정 |
| GET | `/api/checklist/summary` | 체크리스트 요약 |
| GET | `/api/evidence` | 증빙 목록과 집계 |
| POST | `/api/evidence` | 증빙 생성 |
| GET | `/api/evidence/<id>` | 증빙 상세 |
| PUT | `/api/evidence/<id>` | 증빙 수정 |
| DELETE | `/api/evidence/<id>` | 증빙 삭제 |
| POST | `/api/evidence/<id>/file` | 증빙 파일 첨부·갱신 |
| GET | `/api/evidence/<id>/file` | 증빙 파일 다운로드 |
| GET | `/api/audit` | 감사 로그 조회 |
| GET | `/api/exports/history` | 내보내기 이력 조회 |
| GET | `/api/export/findings.csv` | 충돌 CSV |
| GET | `/api/export/clauses.csv` | 조항 CSV |
| GET | `/api/export/checklist.csv` | 체크리스트 CSV |
| GET | `/api/export/amendments.csv` | 개정안 CSV |
| GET | `/api/export/evidence.csv` | 증빙 CSV |
| GET | `/api/export/facts.csv` | 사실 CSV |
| GET | `/api/export/report.xlsx` | XLSX 감사 리포트 |
| GET | `/api/export/report.html` | HTML 감사 리포트 |

오류 응답은 다음 형식을 사용합니다.

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "요청 값이 올바르지 않습니다."
  }
}
```

## 보안 설계

- 루프백 바인딩: 서버는 `127.0.0.1` 전용으로 동작합니다.
- 보안 헤더 6종을 모든 응답에 포함합니다.

| 헤더 | 값 |
|---|---|
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `Referrer-Policy` | `no-referrer` |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'` |
| `Cache-Control` | API 응답은 `no-store`, 정적 파일은 `no-cache` |

- Host 가드: `127.0.0.1`, `127.0.0.1:<port>`, `localhost`, `localhost:<port>`만 허용합니다.
- Origin 가드: `Origin` 헤더가 있으면 로컬 오리진만 허용합니다.
- Content-Type 가드: `POST`, `PUT`, `PATCH`는 `application/json`이어야 합니다.
- 본문 크기 상한: `MAX_BODY = 5_000_000`바이트를 초과하면 413을 반환합니다.
- 정적 파일 화이트리스트: `/`, `/index.html`, `/styles.css`, `/app.js`, `/favicon.svg`만 허용합니다.
- 경로 순회 차단: 정규화 후 프론트엔드 디렉터리 밖을 가리키는 경로와 URL 인코딩 우회를 차단합니다.
- CSV 수식 인젝션 방어: `=`, `+`, `-`, `@`, 탭, 캐리지리턴, `|`로 시작하는 셀 앞에 작은따옴표를 붙입니다. 앞쪽 공백이 있어도 방어를 적용합니다.
- HTML 이스케이프: HTML 리포트와 화면 렌더링에서 문서 원문이 스크립트로 실행되지 않도록 처리합니다.
- 업로드 파일명 정규화: 경로 구분자, 상위 경로 표기, 제어문자를 제거한 파일명만 저장에 사용합니다.
- 로그 최소화: 시크릿, 연락처, 문서 원문, 업로드 본문을 로그에 남기지 않습니다.

실제 문서 업로드 전에는 내부 정책과 문서 반출 기준을 먼저 확인하세요. 샘플 연락처 `1588-XXXX`는 예시 표기이며 실제 연락처가 아닙니다.

## 샘플 데이터 요약

샘플은 가상 B2B SaaS 회사인 한빛클라우드 주식회사의 문서 5종을 기준으로 구성됩니다.

| 항목 | 건수 또는 결과 |
|---|---:|
| 문서 | 5종 |
| 조항 | 43 |
| 사실 | 45 |
| 충돌 finding | 25 |
| 체크리스트 항목 | 20 |
| 체크리스트 점수 | 81.2 |
| 체크리스트 등급 | B |
| 증빙 | 14 |
| 개정안 | 5 |

충돌 심각도 분포는 CRITICAL 3건, HIGH 10건, MEDIUM 4건, LOW 8건입니다. 규칙별로는 `DEST-001` 3건, `MISS-001` 2건, `OUT-001` 1건, `OVER-001` 1건, `OWN-001` 3건, `PROV-001` 2건, `RET-001` 3건, `SEC-001` 1건, `VAG-001` 8건, `VER-001` 1건입니다.

개정안 샘플은 `AMD-001` draft, `AMD-002` proposed, `AMD-003` approved, `AMD-004` rejected, `AMD-005` applied 상태를 포함합니다.

## 테스트 실행

단위·API 테스트는 외부 패키지 없이 실행됩니다.

```bash
python3 -m unittest discover -s tests -p "test_*.py"
```

개별 실행도 가능합니다.

```bash
python3 -m unittest tests.test_unit
python3 -m unittest tests.test_unit_data
python3 -m unittest tests.test_api
```

E2E 테스트는 Playwright와 Chromium 설치가 필요합니다.

```bash
python3 tests/e2e_playwright.py
```

E2E는 1440×900 다크 화면, 샘플 불러오기, 7탭 순회, 라이트 테마 토글, 분석 실행, 충돌 상태 변경, 개정안 상태 전이, 체크리스트 평가, 375×812 모바일 가로 넘침, 콘솔 오류 0건, 외부 요청 0건을 검증합니다.

## 면책

본 도구의 점검 결과는 자동 분석이며 법적 자문을 대체하지 않습니다.

최종 판단은 법무·정보보호 담당자와 자격 있는 전문가의 검토를 거쳐야 합니다.

## 라이선스/문의

라이선스: 배포 조건은 프로젝트 소유자와 협의해 확정하세요.

문의: 납품 채널 또는 프로젝트 담당자를 통해 문의하세요.
