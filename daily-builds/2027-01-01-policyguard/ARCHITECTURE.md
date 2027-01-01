# PolicyGuard v1.0.0 아키텍처

## 1. 시스템 개요

PolicyGuard v1.0.0은 법무·컴플라이언스 담당자를 위한 로컬 실행형 개인정보처리방침·내부 규정 감사 스튜디오다. 개인정보처리방침, 이용약관, 내부 보안규정, 위탁·국외이전 명세서 등 문서 5종을 업로드하면 조항 단위로 분할·분류하고, 문서 간 충돌 10종 규칙을 탐지하며, 개정안을 줄/단어 단위 diff로 제안·승인·반려하고, 개인정보보호법 체크리스트 20항목을 자동 평가하며, 증빙과 감사 로그를 관리하고 CSV/XLSX/HTML 감사 리포트로 내보낸다.

- 스택: Python 3.10+ 표준 라이브러리만 사용, 외부 pip 의존성 0개
- 데이터베이스: SQLite WAL 모드, 기본 파일 `policyguard.db`
- 프론트엔드: 바닐라 JS SPA, CDN·웹폰트 없음, 순수 SVG 차트
- 서버: `127.0.0.1` 루프백 전용, 기본 포트 8798
- 환경변수: `POLICYGUARD_HOST`, `POLICYGUARD_PORT`, `POLICYGUARD_DB`
- 버전 상수: `VERSION = "1.0.0"`
- 날짜 `YYYY-MM-DD`, 시각 KST ISO `YYYY-MM-DDTHH:MM:SS+09:00` (`db.today_kst()`, `db.now_kst()`)
- 모든 Python 모듈은 `from __future__ import annotations`로 시작하고, DB 의존 모듈은 `try: from . import db / except ImportError: import db` 규칙을 따른다.
- 상태 변경 함수는 `db.audit()`로 감사 로그를 남긴다.
- 디자인: 흑백 미니멀 엔터프라이즈 에디토리얼, 기본 순흑 다크 `#0A0A0A`, 라이트 화이트 토글, 숫자 `tabular-nums`, 그라데이션·글로우·네온·이모지 금지
- SPA 7탭: 개요 / 문서·조항 / 충돌 탐지 / 개정안 diff / 체크리스트 / 증빙 관리 / 감사 로그

### 1.1 데이터 흐름

```text
[브라우저 SPA]  frontend/index.html + styles.css + app.js (IIFE, 상대경로 /api/...만 호출)
      |  HTTP (127.0.0.1:8798, 보안 헤더 6종, Host/Origin 가드)
      v
[backend/server.py]  ThreadingHTTPServer, 요청마다 db.connect(), REST 46라우트
      |
      +-- 문서 업로드/가져오기 --> [backend/parser.py]
      |                              normalize/decode -> split_clauses -> classify_clause
      |                              -> extract_facts (10 fact_type) -> parse_document
      |                              -> db.create_document / replace_clauses / replace_facts
      |
      +-- 분석 실행 ------------> [backend/conflicts.py]  detect_findings -> replace_auto_findings
      |                           [backend/compliance.py] evaluate -> apply_evaluation
      |
      +-- 개정안 ---------------> [backend/diff_engine.py]
      |                              unified_diff / word_diff / diff_stats / build_diff
      |                              TRANSITIONS 상태 전이, applied 시 조항 본문 갱신
      |
      +-- 증빙 파일 업로드 -----> uploads/{evidence_id}_{safe_filename}, SHA-256, byte_size
      |
      +-- 내보내기 -------------> [backend/exporter.py]
      |                              CSV 6종(csv_safe) / XLSX 6시트(zipfile+XML) / HTML 리포트
      |                              -> db.log_export 이력 기록
      |
      v
[SQLite WAL]  policyguard.db, 11테이블, 인덱스 6개, foreign_keys=ON, busy_timeout=5000
```

업로드부터 내보내기까지의 표준 흐름은 다음과 같다.

1. 문서 업로드: 파일(Markdown/TXT/CSV) 또는 텍스트 붙여넣기를 `POST /api/documents` 또는 `POST /api/documents/import`로 전송한다.
2. 파싱: `parser.parse_document(filename, text, meta)`가 메타 추출, 조항 분할, 카테고리 분류, 사실 추출을 수행한다.
3. 저장: `db.create_document`, `db.replace_clauses`, `db.replace_facts`로 문서·조항·사실을 함께 저장하고 `document.create` 감사 로그를 남긴다.
4. 분석: `POST /api/analysis/run`이 `conflicts.run_detection(conn)`과 `compliance.apply_evaluation(conn)`을 순서대로 실행한다.
5. 충돌 확인: finding을 심각도·상태·규칙·문서 필터로 조회하고 해결/무시/다시 열기 상태를 전이한다.
6. 개정안: finding에서 초안을 만들거나 직접 생성해 diff를 확인하고 `draft -> proposed -> approved -> applied` 흐름으로 적용한다. 적용 시 연결 조항 본문이 제안문으로 갱신된다.
7. 체크리스트·증빙: PIPA 20항목 평가 결과를 확인하고, 수동 상태 변경은 `manual_override`로 보호하며, 증빙 파일은 SHA-256과 함께 저장한다.
8. 내보내기: CSV/XLSX/HTML 리포트를 내려받고 `exports` 테이블에 이력을 남긴다.

샘플 적재 후 실제 동작 사실은 다음과 같다.

```json
{"documents": 5, "clauses": 43, "facts": 45, "findings": 25, "checklist_items": 20, "evidence": 14, "amendments": 5}
```

- findings 심각도: CRITICAL 3, HIGH 10, MEDIUM 4, LOW 8, 전체 open 25
- 규칙별: DEST-001 3, MISS-001 2, OUT-001 1, OVER-001 1, OWN-001 3, PROV-001 2, RET-001 3, SEC-001 1, VAG-001 8, VER-001 1
- 체크리스트: pass 13, partial 0, fail 3, na 4, not_assessed 0, 점수 81.2, 커버리지 100.0, 등급 B
- 증빙 상태: valid 8, expiring 2, expired 2, missing 2
- XLSX 시트: 6개(요약, 문서, 충돌, 체크리스트, 개정안, 증빙)

## 2. 폴더 구조와 모듈 책임

```text
backend/__init__.py          (빈 파일)
backend/db.py                (11테이블 DDL·CRUD·audit)
backend/parser.py            (Markdown/TXT/CSV 조항 분할·카테고리·사실 추출)
backend/conflicts.py         (문서 간 충돌 탐지 10규칙)
backend/diff_engine.py       (줄/단어 diff·개정안 상태 전이)
backend/compliance.py        (PIPA 체크리스트 20항목 평가·점수)
backend/exporter.py          (CSV 수식 인젝션 방어·XLSX 6시트·HTML 인쇄 리포트)
backend/sample_data.py       (가상 B2B SaaS 회사 문서 5종·증빙·개정안·결정론 시드)
backend/server.py            (REST 46라우트·보안 가드)
frontend/index.html
frontend/styles.css
frontend/app.js
frontend/favicon.svg
tests/test_unit.py
tests/test_unit_data.py
tests/test_api.py
tests/e2e_playwright.py
README.md / README.en.md / ARCHITECTURE.md / KMONG_LISTING.md
run.sh / run.bat / Dockerfile / requirements.txt / .gitignore / .dockerignore
samples/documents_import_sample.csv / samples/evidence_import_sample.csv
```

| 모듈 | 책임 | 허용 의존 |
|---|---|---|
| `backend/db.py` | 11테이블 DDL, 인덱스 6개, CRUD, 자동 채번, 감사 로그, 설정, 내보내기 이력, 전체 삭제 | 표준 라이브러리 |
| `backend/parser.py` | 텍스트 정규화·디코딩, 형식 감지, 기간 변환, 조항 분할·분류, 사실 추출, 메타 추출, CSV 파싱 | 표준 라이브러리만, DB 직접 조회 금지 |
| `backend/conflicts.py` | 충돌 10규칙 탐지, privacy 문서 선택, 중복 제거·정렬, 자동 finding 교체 | `db`, `parser` |
| `backend/diff_engine.py` | unified/word diff, diff 통계, 개정안 생성·수정·전이, finding 기반 제안 | `db`, 표준 라이브러리 |
| `backend/compliance.py` | PIPA 20항목 시드·평가·점수·등급·커버리지, 수동 override 보호 | `db`, `parser` |
| `backend/exporter.py` | CSV 6종, XLSX 6시트, HTML 리포트, 수식 인젝션 방어 | `db`, `compliance`, 표준 라이브러리, DB 상태 변경 금지 |
| `backend/sample_data.py` | 결정론 시드, 문서 5종·증빙 14건·개정안 5건 적재·초기화 | `db`, `parser`, `conflicts`, `diff_engine`, `compliance` |
| `backend/server.py` | 루프백 서버, 보안 가드·헤더, REST 46라우트, 정적 파일, 업로드 저장 | 전체 백엔드 모듈 |
| `frontend/app.js` | 7탭 SPA 렌더러, API 호출, SVG 차트, 테마 토글, 토스트 | 상대경로 `/api/...`만 |

순환 import를 만들지 않는다. `conflicts.py`의 check 함수는 DB 연결 없이 `docs`, `clauses`, `facts`만으로 동작해야 하며, `compliance.evaluate()`는 DB를 읽기만 하고 갱신하지 않으며, 내보내기 기록은 서버 계층이 담당한다.

## 3. SQLite 스키마

연결마다 `PRAGMA foreign_keys=ON`, `PRAGMA journal_mode=WAL`, `busy_timeout=5000`을 적용하고 Row factory를 설정한다. `db.init_db(db_path)`는 11테이블 DDL과 인덱스 6개를 멱등하게 실행하며 기존 데이터를 삭제하지 않는다.

### 3.1 11테이블 목적·주요 컬럼·관계

| 테이블 | 목적 | 주요 컬럼 | 관계 |
|---|---|---|---|
| `documents` | 감사 대상 문서 원본과 메타데이터 | `id`, `doc_code` UNIQUE, `title`, `doc_type`, `version`, `effective_date`, `revision_date`, `owner_dept`, `contact`, `raw_text`, `char_count`, `clause_count`, `status`, `source_filename`, `created_at`, `updated_at` | 조항·사실·개정안의 부모 |
| `clauses` | 조항 단위 분할 결과 | `id`, `document_id` FK, `clause_key`, `clause_no`, `article_no`, `heading`, `body`, `order_index`, `category`, `word_count` | `documents(id)` ON DELETE CASCADE |
| `document_facts` | 문서에서 추출한 사실 | `id`, `document_id` FK, `fact_type`, `value`, `clause_key`, `snippet` | `documents(id)` ON DELETE CASCADE |
| `findings` | 충돌 탐지 결과 | `id`, `finding_code` UNIQUE, `rule_code`, `severity`, `title`, `description`, `doc_a_id`, `doc_b_id`, `clause_a_id`, `clause_b_id`, `evidence_a`, `evidence_b`, `recommendation`, `status`, `source`, `detected_at`, `resolved_at`, `note` | 문서·조항을 느슨하게 참조, FK 없음 |
| `amendments` | 개정안과 diff | `id`, `amendment_code` UNIQUE, `finding_id`, `document_id` FK, `clause_id`, `target_section`, `title`, `rationale`, `original_text`, `proposed_text`, `diff_json`, `severity`, `status`, `created_by`, `decided_at`, `decision_note` | `documents(id)` ON DELETE CASCADE |
| `amendment_events` | 개정안 상태 이력 | `id`, `amendment_id` FK, `from_status`, `to_status`, `note`, `actor`, `created_at` | `amendments(id)` ON DELETE CASCADE |
| `checklist_items` | PIPA 20항목 평가 상태 | `id`, `item_code` UNIQUE, `article`, `title`, `description`, `category`, `weight`, `severity_if_missing`, `status`, `result_reason`, `evidence_note`, `linked_clause_id`, `linked_doc_id`, `manual_override`, `evaluated_at` | 조항·문서를 느슨하게 참조 |
| `evidence` | 증빙 메타데이터와 파일 정보 | `id`, `evidence_code` UNIQUE, `title`, `evidence_type`, `related_item_code`, `document_id`, `file_name`, `file_path`, `sha256`, `byte_size`, `owner_dept`, `collected_date`, `expiry_date`, `status`, `note`, `uploaded_at` | `related_item_code`로 체크리스트 항목 참조 |
| `audit_log` | 상태 변경 감사 이력 | `id`, `ts`, `actor`, `action`, `entity`, `entity_id`, `detail` | 독립 테이블 |
| `settings` | 회사명 등 키-값 설정 | `key` PK, `value`, `updated_at` | 독립 테이블, `wipe_all(keep_settings=True)` 시 유지 |
| `exports` | 내보내기 이력 | `id`, `ts`, `kind`, `filename`, `row_count` | 독립 테이블 |

허용값 요약:

| 대상 | 컬럼 | 허용값 |
|---|---|---|
| 문서 | `documents.status` | `active`, `draft`, `archived` |
| 문서 | `documents.doc_type` | `privacy_policy`, `terms`, `security_policy`, `transfer_statement`, `other` |
| 조항 | `clauses.category` | `collection`, `use`, `provision`, `outsourcing`, `overseas`, `destruction`, `rights`, `security`, `officer`, `contact`, `other` |
| 사실 | `document_facts.fact_type` | `retention`, `third_party`, `overseas`, `outsourcing`, `destruction`, `officer`, `contact`, `vague`, `collection_source`, `security` |
| 충돌 | `findings.severity` | `CRITICAL`, `HIGH`, `MEDIUM`, `LOW` |
| 충돌 | `findings.status` | `open`, `resolved`, `ignored` |
| 충돌 | `findings.source` | `engine`, `manual` |
| 개정안 | `amendments.status` | `draft`, `proposed`, `approved`, `rejected`, `applied` |
| 체크리스트 | `checklist_items.status` | `pass`, `partial`, `fail`, `na`, `not_assessed` |
| 증빙 | `evidence.evidence_type` | `policy_doc`, `consent_log`, `training_record`, `contract`, `system_log`, `other` |
| 증빙 | `evidence.status` | `valid`, `expiring`, `expired`, `missing` |

### 3.2 ER 요약과 CASCADE

```text
documents 1 --- N clauses            (clauses.document_id -> documents.id, ON DELETE CASCADE)
documents 1 --- N document_facts     (document_facts.document_id -> documents.id, ON DELETE CASCADE)
documents 1 --- N amendments         (amendments.document_id -> documents.id, ON DELETE CASCADE)
amendments 1 --- N amendment_events  (amendment_events.amendment_id -> amendments.id, ON DELETE CASCADE)
findings        -- doc_a_id/doc_b_id/clause_a_id/clause_b_id 느슨한 참조 (FK 없음)
checklist_items -- linked_doc_id/linked_clause_id 느슨한 참조 (FK 없음)
evidence        -- document_id, related_item_code 느슨한 참조 (FK 없음)
audit_log / settings / exports -- 독립
```

- 문서 삭제 시 조항·사실·개정안이 CASCADE로 함께 삭제된다.
- 개정안 삭제 시 상태 이벤트가 CASCADE로 함께 삭제된다. 단, `applied` 상태 개정안 삭제 금지는 상위 계층에서 검사해 409를 반환한다.
- finding, 체크리스트 연결, 증빙 연결은 FK가 없으므로 문서 삭제 후에도 행이 남을 수 있으며, 조회 시 제목 조인은 `None` 또는 빈 값으로 일관되게 반환한다.
- `db.wipe_all(conn, keep_settings=True)`는 `documents`, `clauses`, `document_facts`, `findings`, `amendments`, `amendment_events`, `checklist_items`, `evidence`, `audit_log`, `exports`를 자식 테이블부터 삭제하고, `keep_settings=False`이면 `settings`도 삭제한다. 삭제 후 `sqlite_sequence` 항목을 제거해 AUTOINCREMENT 채번을 리셋하고 커밋한다.
- `db.count_rows(conn, table)`은 `TABLES` 허용 목록에 있는 테이블만 조회하고, 그 외에는 `ValueError`를 발생시킨다.

인덱스 6개:

```sql
CREATE INDEX IF NOT EXISTS idx_clauses_document_id ON clauses(document_id);
CREATE INDEX IF NOT EXISTS idx_document_facts_document_id ON document_facts(document_id);
CREATE INDEX IF NOT EXISTS idx_findings_rule_code ON findings(rule_code);
CREATE INDEX IF NOT EXISTS idx_findings_status ON findings(status);
CREATE INDEX IF NOT EXISTS idx_amendments_document_id ON amendments(document_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_ts ON audit_log(ts);
```

### 3.3 자동 채번과 감사 action

| 대상 | 형식 | 기준 | 시작값 |
|---|---|---|---|
| 문서 `doc_code` | `DOC-NNN` | 기존 `DOC-` 숫자 코드 최대 번호 + 1 | `DOC-001` |
| 충돌 `finding_code` | `CNF-NNN` | 자동 교체 후 남은 전체 `CNF-` 숫자 코드 최대 번호부터 순차 증가 | `CNF-001` |
| 개정안 `amendment_code` | `AMD-NNN` | 기존 `AMD-` 숫자 코드 최대 번호 + 1 | `AMD-001` |
| 증빙 `evidence_code` | `EV-NNN` | 기존 `EV-` 숫자 코드 최대 번호 + 1 | `EV-001` |

숫자는 최소 3자리 zero-padding이며 999 초과 시 자리수를 확장한다. 접두사가 다르거나 숫자 접미사가 아닌 기존 코드는 최대 번호 계산에서 제외한다. 사용자가 명시한 코드가 중복되면 임의 변경하지 않고 오류로 처리한다.

감사 action 고정 문자열: `document.create`, `document.update`, `document.delete`, `analysis.run`, `finding.status`, `amendment.create`, `amendment.update`, `amendment.transition`, `amendment.delete`, `checklist.evaluate`, `checklist.patch`, `evidence.create`, `evidence.update`, `evidence.delete`, `evidence.file`, `sample.load`, `data.reset`, `export.csv`, `export.xlsx`, `export.html`. 도메인 모듈은 분석 실행 시 `analysis.conflicts`, `analysis.compliance`, 초기화 시 `sample.reset`도 기록한다. 동일 작업에 대해 중복 기록하지 않도록 호출 책임을 한 곳으로 정한다.

## 4. `backend/parser.py` 알고리즘

상수: `CATEGORIES` 11종, `CATEGORY_LABELS`, `DOC_TYPES` 5종, `DOC_TYPE_LABELS`, `TRIGGER_TERMS` 9종(`상당한 기간`, `일정 기간`, `필요한 범위`, `경우에 따라`, `적절한 조치`, `적절히`, `합리적인 범위`, `등 기타`, `임의로 정한`), `SECURITY_MEASURES` 6종(`접근 통제`, `암호화`, `접속기록`, `백업`, `물리적 조치`, `악성프로그램`).

### 4.1 텍스트 정규화·디코딩·형식 감지

- `normalize_text(text)`: `\r\n`, `\r`을 `\n`으로 변환, 각 행 끝 공백 제거, 연속 빈 줄 3개 이상을 빈 줄 2개로 축소, 문서 앞뒤 빈 줄 제거. 본문 내부 공백과 줄바꿈은 보존한다.
- `decode_text(data)`: `utf-8-sig` -> `utf-8` -> `cp949` -> `euc-kr` 순서로 시도하고, 모두 실패하면 `euc-kr`, `errors="replace"`로 반환한다. 반환값에는 `normalize_text()`를 적용한다.
- `detect_format(filename, text)`: 확장자 `.csv`이면 `csv`, `.md`/`.markdown`이면 `markdown`, 본문 첫 비어 있지 않은 행에 쉼표가 있고 CSV 헤더 별칭 2개 이상이 포함되면 `csv`, Markdown 제목 패턴 `^#{1,6}\s+`가 있으면 `markdown`, 그 외 `text`.

### 4.2 `period_to_months`

| 입력 예 | 반환 |
|---|---:|
| `3년` | 36 |
| `6개월` | 6 |
| `30일` | 1 |
| `1년 6개월` | 18 |
| `2주` | 1 |
| `상당한 기간`, `일정 기간`, 기간 없음 | `None` |

- `N년`은 `N * 12`, `N개월`은 `N`, `N일`은 `ceil(N / 30)` 최소 1, `N주`는 `ceil(N * 7 / 30)` 최소 1로 계산한다.
- 연·월이 함께 있으면 합산한다.
- 모호 표현만 있거나 숫자 없는 `영구`, `계속`, `필요한 기간` 등은 `None`이다.
- 정규식: `YEAR_RE = (\d+)\s*년`, `MONTH_RE = (\d+)\s*개월`, `WEEK_RE = (\d+)\s*주`, `DAY_RE = (\d+)\s*일`.

### 4.3 조항 제목 정규식과 분할

```python
ARTICLE_KO_RE = re.compile(
    r"^\s{0,3}#{0,6}\s*(제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)\s*(?:[:(（]\s*([^)）:]+?)\s*[)）]?)?\s*$"
)
ARTICLE_EN_RE = re.compile(
    r"^\s{0,3}#{0,6}\s*(Article\s+(\d+)(?:\s*[-.]\s*(\d+))?)\s*(?:[:(（]\s*([^)）:]+?)\s*[)）]?)?\s*$",
    re.IGNORECASE,
)
```

`parse_article_heading(line)` 반환: `{"clause_no": "제3조", "article_no": 3, "sub_no": 0, "heading": "개인정보의 처리 목적"}`. `제3조의2`는 `clause_no="제3조의2"`, `article_no=3`, `sub_no=2`이며, `Article 3`은 `clause_no="Article 3"`이다. 제목이 없으면 `heading=""`, 매치되지 않으면 `None`이다.

`split_clauses(text)` 분할 규칙:

- 행 단위로 순회하며 `parse_article_heading()` 매치 행에서 새 조항을 시작한다.
- 첫 조항 제목 이전 본문이 비어 있지 않으면 `clause_key="전문"`, `clause_no=""`, `article_no=0`, `heading="전문"` 조항으로 만든다.
- 조항 제목이 하나도 없으면 빈 줄 2개 이상으로 문단을 나누고 `문단 1`, `문단 2` 형식의 `clause_key`를 만든다.
- `clause_key`는 `clause_no`가 있으면 그 값, 없으면 `문단 N`이다. 중복되면 뒤 항목에 ` (2)`, ` (3)` 접미사를 붙인다.
- `body`는 제목 행을 제외한 본문의 `normalize_text()` 값, `order_index`는 0부터 증가, `category`는 `classify_clause(heading, body)`, `word_count`는 공백 기준 토큰 수(빈 본문 0)다.
- 반환 항목 키: `clause_key`, `clause_no`, `article_no`, `heading`, `body`, `order_index`, `category`, `word_count`.

### 4.4 카테고리 키워드 가중치

`classify_clause(heading, body)`는 키워드 점수를 계산한다. 제목 매치는 2점, 본문 매치는 1점이며, 같은 키워드가 여러 번 나와도 카테고리당 최대 1회만 계산한다. 최고점 카테고리를 반환하고, 동점이면 `CATEGORIES` 순서가 앞선 카테고리를 반환하며, 모든 점수가 0이면 `other`다.

| category | 라벨 | 키워드 |
|---|---|---|
| `collection` | 수집 | `수집`, `수집 항목`, `처리 항목`, `수집 출처` |
| `use` | 이용 | `이용`, `처리 목적`, `수집 목적`, `이용 목적`, `활용` |
| `provision` | 제3자 제공 | `제3자`, `제3자 제공`, `제3자에게 제공`, `제공합니다`, `제공하지` |
| `outsourcing` | 위탁 | `위탁`, `수탁`, `수탁자`, `위탁업체` |
| `overseas` | 국외이전 | `국외`, `국외 이전`, `국외이전`, `해외 이전`, `해외로 이전` |
| `destruction` | 파기 | `파기`, `삭제`, `파기 절차`, `파기 방법` |
| `rights` | 정보주체 권리 | `권리`, `정보주체의 권리`, `열람`, `정정`, `삭제 요구`, `처리정지`, `권리 행사` |
| `security` | 안전성 확보 | `보안`, `안전성`, `접근 통제`, `접근권한`, `암호화`, `접속기록`, `백업`, `물리적 조치`, `악성프로그램` |
| `officer` | 보호책임자 | `보호책임자`, `개인정보 보호책임자`, `책임자` |
| `contact` | 연락처 | `연락처`, `문의`, `고충`, `고충처리`, `담당부서`, `민원` |
| `other` | 기타 | 키워드 없음 |

샘플 적재 시 조항 카테고리 분포: collection 2, use 6, provision 3, outsourcing 6, overseas 2, destruction 6, rights 2, security 6, officer 2, contact 2, other 6.

### 4.5 보유기간 탐지와 10 fact_type 추출

`find_retention_terms(text, clauses=None)`는 보유·보존·보관 문맥(`보유`, `보존`, `보관`, `보유기간`, `보존기간`, `보관기간`, `탈퇴 후`, `종료 후`)이 있는 문장만 대상으로 기간 표현 `(\d+\s*년(?:\s*\d+\s*개월)?|\d+\s*개월|\d+\s*주|\d+\s*일)`을 추출한다. 반환 항목은 `phrase`, `months`, `clause_key`, `snippet`(최대 300자)이며, 같은 `(phrase, clause_key, snippet)` 중복은 제거하고, 모호 표현만 있으면 반환하지 않는다.

`extract_facts(text, clauses=None)` 반환 항목 키는 `fact_type`, `value`, `clause_key`, `snippet`이다. 같은 `(fact_type, value, clause_key)` 중복은 제거하고, 반환 순서는 `fact_type` 고정 순서 후 본문 등장 순서다.

| fact_type | 탐지 규칙 | value |
|---|---|---|
| `retention` | `find_retention_terms()` 결과 각각 | 기간 표현 `phrase` |
| `third_party` | 부정문 우선 검사 후 제공문 검사 | `none` 또는 `provided` |
| `overseas` | `국외 이전\|국외이전\|해외 이전\|해외로 이전` | `present` |
| `outsourcing` | `위탁\|수탁자` | `present` |
| `destruction` | 파기 문맥 문장에서 방법·시점 구절 추출 | 핵심 구절 |
| `officer` | `보호책임자` 문맥의 이름·직책 구절 | 구절 |
| `contact` | `연락처\|고충처리\|문의` 문맥의 부서·번호 구절 | 구절 |
| `vague` | `TRIGGER_TERMS` 각 매치 | 매치 문구 |
| `collection_source` | `수집 출처\|제3자로부터\|제공받는` | `present` |
| `security` | `SECURITY_MEASURES` 각 매치 | 매치 문구 |

세부 규칙:

- `third_party` 부정문 패턴: `제3자에게\s*제공하지\s*(?:않|아니)|제3자\s*제공\s*없음|제공하지\s*아니합니다`
- `third_party` 제공문 패턴: `제3자에게\s*제공|제3자\s*제공|제휴사.*제공|제공합니다`
- 같은 문서에 부정문과 제공문이 모두 있으면 둘 다 fact로 남기고 충돌 판정은 `conflicts.py`가 수행한다.
- `destruction` value 우선순위: `복구 불가능한 방법으로 즉시 파기` -> `30일 이내 파기` 같은 숫자 기간 + `이내 파기` -> `즉시 파기` -> `기간 경과 후 파기` -> 파기 문장 핵심 구절.
- `officer` value는 `보호책임자` 문장에서 직책·부서 구절(예: `법무팀장`, `정보보호실장`)을 추출한다.
- `contact` value는 부서명과 `1588-XXXX` 형태 번호가 함께 있으면 `부서명 1588-XXXX` 형태로 만든다.
- `snippet`은 매치 문장 전체이며 최대 300자다.

### 4.6 문서 유형 추론, 메타 추출, CSV 파싱

`infer_doc_type(title, filename="")`는 제목과 파일명을 소문자화해 순서대로 판정한다: `개인정보처리방침`/`privacy policy`/`privacy_policy`이면 `privacy_policy`, `이용약관`/`terms`이면 `terms`, `보안규정`/`정보보안`/`security policy`/`security_policy`이면 `security_policy`, 위탁·국외이전 맥락(`위탁`, `국외이전`, `transfer`, `명세서`)이면 `transfer_statement`, 그 외 `other`.

`parse_document(filename, text, meta=None)` 반환 구조는 `{"document": {...}, "clauses": [...], "facts": [...]}`이며, `meta` 값이 본문 추출값보다 우선한다.

- `title`: 첫 Markdown 제목, 없으면 확장자 제거 파일명, 없으면 `제목 없음`
- `doc_type`: 유효한 `meta.doc_type`, 없으면 `infer_doc_type(title, filename)`
- `version`: `v2.3`, `버전 2.3`, `Version 2.3` 패턴에서 숫자만 추출, 없으면 `1.0`
- `effective_date`/`revision_date`: `시행일: 2026-12-01`, `개정일 2026년 12월 15일` 패턴을 `YYYY-MM-DD`로 변환
- `owner_dept`: `담당부서: 법무팀` 패턴, `contact`: `연락처: 법무팀 1588-4021` 또는 `1588-XXXX` 패턴
- `status`: `meta.status`가 `active|draft|archived` 중 하나면 사용, 아니면 `active`
- `raw_text`는 `normalize_text(text)`, `char_count`는 길이, `clause_count`는 조항 수, `source_filename`은 입력 파일명

`parse_documents_csv(text)`는 `(rows, errors)`를 반환한다. 헤더 별칭은 `doc_code`(문서코드/doc_code/코드), `title`(제목/title), `doc_type`(유형/doc_type/문서유형), `version`(버전/version), `effective_date`(시행일/effective_date), `revision_date`(개정일/revision_date), `owner_dept`(담당부서/owner_dept), `contact`(연락처/contact), `raw_text`(본문/raw_text/content)다. 헤더가 없으면 `([], ["CSV 헤더가 없습니다."])`, `title`·`raw_text` 미매핑이면 오류 추가, 빈 행은 건너뛰고, 제목·본문이 빈 행은 제외하며 `"{행번호}행: 제목이 비어 있습니다."` 형식 오류를 추가한다. 알 수 없는 헤더는 무시하고 반환 행은 표준 키만 포함한다.

## 5. `backend/conflicts.py` 10규칙

### 5.1 공통 입력·출력, privacy 문서 선택, 중복 제거·정렬

- 입력: `docs`는 `status != "archived"`인 문서, `clauses`와 `facts`는 해당 문서 소속 항목이며, 문서 정렬은 `id` 오름차순이다.
- privacy 문서 선택: 1) `doc_type == "privacy_policy"`이고 `status == "active"`인 문서 중 `effective_date`가 가장 늦은 문서, 2) 없으면 `privacy_policy` 문서 중 `id`가 가장 작은 문서, 3) 그래도 없으면 `None`.
- finding dict 키: `rule_code`, `severity`, `title`, `description`, `doc_a_id`, `doc_b_id`, `clause_a_id`, `clause_b_id`, `evidence_a`, `evidence_b`, `recommendation`. 없는 ID는 `None`, 없는 텍스트는 `""`이며, 한국어 텍스트 필드는 각각 500자 이하다.
- 중복 제거 키: `(rule_code, title, doc_a_id, doc_b_id, clause_a_id, clause_b_id)`.
- 정렬: severity `CRITICAL > HIGH > MEDIUM > LOW`, 그다음 `rule_code` 오름차순, 그다음 `title` 오름차순.
- `detect_findings(conn)`은 archived 제외 문서·조항·사실을 로드해 10개 check 함수를 고정 순서로 실행하고 중복 제거·정렬한다.
- `run_detection(conn)`은 `db.replace_auto_findings(conn, findings)`로 자동 finding을 교체(수동 finding 유지, `CNF-NNN` 재채번)하고 `analysis.conflicts` 감사 로그를 남기며 `{count, by_severity, by_rule, findings}`를 반환한다.

`REQUIRED_ITEMS` 10종: 처리 목적(제30조 제1항 제1호), 처리 항목(제2호), 보유기간(제3호), 제3자 제공(제4호), 처리 위탁(제26조), 국외 이전(제28조의8), 파기 절차·방법(제21조), 정보주체 권리(제6호), 보호책임자(제31조), 연락처·고충처리(제8호). 각 항목은 `key`, `label`, `article`, `patterns`를 가진다.

### 5.2 규칙 상세 표

| 규칙 | 이름 | severity | 탐지 조건 | 문서 선택·대표값 | title·권고 요지 |
|---|---|---|---|---|---|
| `RET-001` | 보유기간 불일치 | HIGH | 문서 쌍의 대표 보유기간 months가 다름 | 각 문서 첫 `retention` fact, `period_to_months`가 `None`인 문서는 제외, `a.id < b.id` 쌍 | `보유기간 불일치: {a}({값}) vs {b}({값})`, 하나의 기준으로 통일 |
| `PROV-001` | 제3자 제공 누락·상충 | CRITICAL | `third_party=none` 문서와 `provided` 문서 쌍 | privacy가 `none`인 쌍 우선 정렬, 같은 문서 쌍 1건 | `제3자 제공 상충: {none} vs {provided}`, 제공 여부·항목·목적·수령자 일치 |
| `OVER-001` | 국외이전 미고지 | CRITICAL(미고지) / HIGH(항목 누락) | A: privacy에 `overseas` fact 없고 타 문서에 `present`. B: privacy에 있으나 국가·시기·방법·수령자·연락처 누락 | A는 첫 해당 문서 1건, B는 privacy 전체 텍스트 검사 | `국외이전 미고지: ...` / `국외이전 필수 항목 누락: {항목}`, 5항목 고지 |
| `OUT-001` | 처리 위탁 고지 누락 | HIGH | privacy에 `outsourcing` fact 없고 타 문서에 `present` | 첫 해당 문서 1건 | `처리 위탁 고지 누락: ...`, 수탁자·위탁 업무 고지 |
| `DEST-001` | 파기 절차 충돌 | HIGH | 정규화 후 대표 파기 값이 문서 쌍에서 다름 | 각 문서 첫 `destruction` fact, 공백·`복구 불가능한 방법으로`·마침표 제거 후 비교 | `파기 절차 충돌: {a}({값}) vs {b}({값})`, 시점·방법 통일 |
| `MISS-001` | 필수 기재사항 누락 | HIGH | privacy `raw_text`에서 `REQUIRED_ITEMS` 패턴이 하나도 매치되지 않음 | privacy 없으면 빈 목록, 패턴 대소문자 무시 | `필수 기재사항 누락: {label}`, 조항 추가 |
| `OWN-001` | 담당부서·연락처 불일치 | MEDIUM | privacy 대표 `officer`/`contact` fact와 타 문서 대표값이 정규화 후 다름 | 각 문서 첫 fact, contact는 distinct 값마다 1건 | `보호책임자 불일치: ...` / `담당부서·연락처 불일치: ...`, 전 문서 동일 유지 |
| `VAG-001` | 모호 표현 탐지 | LOW(1개) / MEDIUM(2개 이상) | 조항 본문에서 `TRIGGER_TERMS` 매치 | 조항당 1건, 최대 25건, 문서 `id`·조항 `order_index` 순 | `모호 표현: {표현 목록}`, 구체적 기간·범위·절차로 대체 |
| `VER-001` | 버전·시행일 역전 | MEDIUM | A: `revision_date > effective_date`. B: 같은 `doc_type`에서 큰 버전의 시행일이 작은 버전보다 빠름 | 버전은 `v2.3`, `2.3`, `2` 파싱 허용 | `개정일이 시행일보다 늦음: {title}` / `버전·시행일 역전: {doc_type}`, 이력과 일치 |
| `SEC-001` | 안전성 확보조치 미기재 | HIGH | 전체 활성 문서 합본에서 `SECURITY_MEASURES` 항목이 어디에도 없음 | 누락 항목이 있으면 1건만, 모두 있으면 빈 목록 | `안전성 확보조치 미기재: {누락 목록}`, 규정·처리방침에 명시 |

각 규칙의 `evidence_a`/`evidence_b`는 대표 fact의 `snippet`을 사용하며, `VAG-001`의 evidence는 매치 문구 포함 문장 최대 200자다. `MISS-001`의 description은 `개인정보 보호법 {article} 관련 기재사항이 확인되지 않습니다.` 형식이다.

## 6. `backend/diff_engine.py`

상수:

```python
TRANSITIONS = {
    "draft": ["proposed"],
    "proposed": ["approved", "rejected"],
    "approved": ["applied", "rejected"],
    "rejected": ["draft"],
    "applied": [],
}
STATUS_LABELS = {"draft": "초안", "proposed": "제안됨", "approved": "승인됨", "rejected": "반려됨", "applied": "적용됨"}
```

### 6.1 diff 알고리즘

- `unified_diff(old, new, context=2, fromfile="원문", tofile="개정안")`: `difflib.unified_diff`에 `splitlines()`, `n=context`, `lineterm=""`를 사용하고 행을 `\n`으로 연결한다.
- `word_diff(old, new)`: 토큰 정규식 `\s+|[^\s]+`와 `difflib.SequenceMatcher` opcode로 `{"op": "equal|insert|delete|replace", "old": str, "new": str}` 목록을 반환한다.
- `diff_stats(old, new)`: `added_lines`(unified diff에서 `+` 시작, `+++` 제외), `removed_lines`(`-` 시작, `---` 제외), `added_chars`(word diff insert/replace의 `new` 길이 합), `removed_chars`(delete/replace의 `old` 길이 합), `similarity`(`round(SequenceMatcher.ratio() * 100, 1)`, 둘 다 빈 문자열이면 100.0).
- `build_diff(old, new)`: `{"unified": str, "ops": list[dict], "stats": dict}`.
- 샘플 개정안 diff 예: stats `{"added_lines": 1, "removed_lines": 1, "added_chars": 3, "removed_chars": 3, "similarity": 96.8}`.

### 6.2 개정안 생성·수정·전이·제안

- `create_amendment(conn, data)`: 필수 키 `document_id`, `title`, `original_text`, `proposed_text`, 누락 시 `ValueError`. 초기 상태 `draft`, `diff_json`에 `json.dumps(build_diff(...), ensure_ascii=False)` 저장, `db.create_amendment()` 저장, `"" -> "draft"` 이벤트 기록, audit `amendment.create`, 반환은 `db.get_amendment()` 결과.
- `update_amendment(conn, amendment_id, data)`: 현재 상태가 `draft` 또는 `proposed`일 때만 편집 가능하고 아니면 `ValueError`. 편집 가능 필드는 `title`, `target_section`, `rationale`, `original_text`, `proposed_text`, `severity`이며, 원문·제안문이 바뀌면 `diff_json`을 재계산한다. audit `amendment.update`.
- `get_amendment_detail(conn, amendment_id)`: 없으면 `None`, 있으면 amendment dict에 `diff`(build_diff 결과)와 `events`(상태 이력)를 추가한다.
- `transition_amendment(conn, amendment_id, to_status, note="", actor="local")`: 허용되지 않은 전이는 `ValueError(f"invalid transition: {from_status} -> {to_status}")`. `approved`, `rejected`, `applied` 전이는 `decided=True`로 처리해 `decided_at`을 기록한다. 이벤트 기록과 audit `amendment.transition` 후 상세 객체를 반환한다.
- `status_counts(conn)`: `{"draft": n, "proposed": n, "approved": n, "rejected": n, "applied": n, "total": n}`.

상태도:

```text
draft --제안--> proposed --승인--> approved --적용--> applied (종료)
                    |                  |
                    +--반려--> rejected <--반려--+
                                  |
                                  +--재개--> draft
```

`applied` 전이 시 `clause_id`가 있으면 `db.update_clause_text(clause_id, proposed_text)`로 연결 조항 본문을 제안문으로 갱신하고, 해당 문서의 `clause_count`를 최신 조항 수로 갱신하며, 소속 문서 `updated_at`과 조항 `word_count`를 함께 갱신한다. 저장 계층 `db.set_amendment_status`는 전이 가능 여부를 검사하지 않고, `note`가 비어 있지 않을 때만 `decision_note`를 저장하며, `decided=False`이면 기존 `decided_at`을 유지한다.

`suggestion_from_finding(conn, finding_id)` 폴백 규칙:

- 같은 `finding_id`의 개정안이 이미 있으면 그 개정안 상세를 반환해 중복 생성을 막는다.
- `original_text` 우선순위: 1) 연결 조항 `body`, 2) finding `evidence_a`, 3) 문서 첫 조항 `body`, 4) 빈 문자열.
- `proposed_text`: 원문에 recommendation이 이미 포함되어 있으면 recommendation만 사용하고, 아니면 `original_text + "\n\n" + recommendation`.
- `target_section`: 조항 `clause_no` 또는 `heading`, 없으면 finding `title`.
- `title`: `f"[{rule_code}] {finding.title}"`의 앞 200자.
- draft 개정안으로 생성한다.

## 7. `backend/compliance.py`

모든 항목의 `weight`는 5.0이다. 각 항목 dict 키는 `item_code`, `article`, `title`, `description`, `category`, `weight`, `severity_if_missing`, `keywords`, `detail_patterns`, `kind`, `scope`, `na_if_absent`다. `db.seed_checklist`는 `item_code` 기준 누락분만 삽입해 기존 평가·수동 값을 덮어쓰지 않는다.

### 7.1 체크리스트 20항목 표

| item_code | 법 조항 | 제목 | kind | scope | na_if_absent | 가중치 |
|---|---|---|---|---|---|---:|
| PIPA-01 | 개인정보 보호법 제30조 제1항 제1호 | 처리 목적 명시 | keyword | privacy | false | 5.0 |
| PIPA-02 | 제30조 제1항 제2호 | 처리 항목 명시 | keyword | privacy | false | 5.0 |
| PIPA-03 | 제30조 제1항 제3호 | 보유기간 구체 명시 | retention | privacy | false | 5.0 |
| PIPA-04 | 제17조·제30조 제1항 제4호 | 제3자 제공 고지 | keyword | privacy | false | 5.0 |
| PIPA-05 | 제26조 | 처리 위탁 고지 | keyword | privacy | false | 5.0 |
| PIPA-06 | 제28조의8 | 국외 이전 고지 | overseas | privacy | false | 5.0 |
| PIPA-07 | 제21조 | 파기 절차·방법 | keyword | privacy | false | 5.0 |
| PIPA-08 | 제30조 제1항 제6호 | 정보주체 권리 행사 방법 | keyword | privacy | false | 5.0 |
| PIPA-09 | 제31조·제30조 제1항 제7호 | 보호책임자 지정 | keyword | privacy | false | 5.0 |
| PIPA-10 | 제30조 제1항 제8호 | 고충처리 부서·연락처 | keyword | privacy | false | 5.0 |
| PIPA-11 | 제30조 제1항 제9호 | 수집 출처 명시 | keyword | privacy | true | 5.0 |
| PIPA-12 | 제29조 | 안전성 확보조치 | security | all | false | 5.0 |
| PIPA-13 | 제22조 | 중요 내용 고지·동의 | keyword | privacy | false | 5.0 |
| PIPA-14 | 제24조 | 고유식별정보 처리 | keyword | privacy | true | 5.0 |
| PIPA-15 | 제23조 | 민감정보 처리 | keyword | privacy | true | 5.0 |
| PIPA-16 | 제33조 | 개인정보 영향평가 | keyword | all | true | 5.0 |
| PIPA-17 | 시행령 제48조의2 | 접속기록 보관 | access_log | all | false | 5.0 |
| PIPA-18 | 제34조 | 유출 통지·신고 | keyword | privacy | false | 5.0 |
| PIPA-19 | 제26조 제3항 | 수탁자 관리·감독 | keyword | privacy | false | 5.0 |
| PIPA-20 | 제30조 제2항 | 처리방침 공개·개정 절차 | keyword | privacy | false | 5.0 |

### 7.2 평가 규칙

privacy 문서 선택은 `conflicts.py`와 동일하다. privacy 문서가 없으면 keyword류 항목은 `fail`이다.

- `kind="keyword"`: `scope="privacy"`이면 privacy 문서 `raw_text`, `scope="all"`이면 모든 활성 문서 합본을 대소문자 무시 정규식으로 검색한다. 매치 0건이면 `na_if_absent=True`인 경우 `na`, 아니면 `fail`. 매치 1건 이상이고 `detail_patterns` 중 하나라도 매치되면 `pass`, detail 패턴이 없으면 `partial`. `linked_clause_id`와 `linked_doc_id`는 매치가 발견된 첫 조항·문서 id다.
- `kind="retention"`: privacy 문서 retention fact 중 `period_to_months(value) is not None`인 항목이 있으면 `pass`, fact는 있으나 모두 `None`이면 `partial`, fact가 없으면 `fail`.
- `kind="overseas"`: privacy 문서에 국외 이전 키워드가 없으면 `fail`, 있으면 `국가`, `시기`, `방법`, `수령자`, `연락처` 중 4개 이상 존재 시 `pass`, 3개 이하이면 `partial`.
- `kind="security"`: 전체 활성 문서에서 `SECURITY_MEASURES` 매치 4개 이상이면 `pass`, 1~3개이면 `partial`, 0개이면 `fail`.
- `kind="access_log"`: 전체 활성 문서에서 `접속기록`과 기간 표현 `년|월|일`이 함께 있으면 `pass`, `접속기록`만 있으면 `partial`, 없으면 `fail`.

샘플 체크리스트 상태: PIPA-01~04 pass, PIPA-05 fail, PIPA-06 fail, PIPA-07~10 pass, PIPA-11 na, PIPA-12 pass, PIPA-13 pass, PIPA-14~16 na, PIPA-17 pass, PIPA-18 pass, PIPA-19 fail, PIPA-20 pass.

### 7.3 점수·등급·커버리지와 manual_override

```python
score = round(100 * sum(weight * status_score) / sum(weight_of_non_na_items), 1)
coverage = round(100 * count(status != "not_assessed") / total, 1)
```

- 상태 점수: `pass = 1.0`, `partial = 0.5`, `fail = 0.0`.
- `na`는 분모에서 제외하고, `not_assessed`는 분자와 분모에서 제외한다. 분모가 0이면 `score=0.0`이다.
- 등급: 90 이상 A, 80 이상 B, 70 이상 C, 60 이상 D, 60 미만 F. `grade_of(score)`가 이 경계를 구현한다.
- `evaluate(conn)` 반환: `{items: [{item_code, status, reason, linked_clause_id, linked_doc_id}], score, coverage, counts, grade}`이며 DB를 갱신하지 않는다.
- `apply_evaluation(conn, force=False)`: 평가 후 `force=False`이면 `manual_override=0`인 행만, `force=True`이면 모든 행을 갱신한다. 갱신 필드는 `status`, `result_reason`, `linked_clause_id`, `linked_doc_id`, `evaluated_at`, `updated_at`이며 audit action은 `analysis.compliance`다. 반환값은 `summary(conn)`이다.
- `summary(conn)` 반환: `{total, pass, partial, fail, na, not_assessed, score, coverage, grade, counts}`.
- 수동 수정(`PATCH /api/checklist/<item_code>`)은 `status`, `evidence_note`, `manual_override`를 반영하고 audit `checklist.patch`를 남긴다. 자동 평가가 수동 값을 덮어쓰지 않게 하는 것이 `manual_override`의 목적이며, 강제 재평가가 필요하면 `force=True` 경로를 사용한다.

## 8. `backend/exporter.py`

### 8.1 `csv_safe`와 수식 인젝션 방어

- `csv_safe(value)`: `None`은 `""`, 그 외는 `str(value)`로 변환한다. 앞쪽 공백을 제거한 본문 기준으로 첫 글자를 검사해 `=`, `+`, `-`, `@`, `\t`, `\r`, `|` 중 하나이면 원본 앞에 `'`를 붙인다. 예: `=SUM(A1:A2)` -> `'=SUM(A1:A2)`, `  +cmd` -> `'  +cmd`.
- `to_csv(headers, rows, bom=True)`: `csv` 모듈 사용, 모든 셀에 `csv_safe()` 적용, CRLF 줄바꿈, UTF-8 인코딩, `bom=True`이면 UTF-8 BOM `\xef\xbb\xbf`를 앞에 붙인다.
- 이 방어는 스프레드시트에서 셀 값이 수식으로 실행되는 CSV 인젝션을 막기 위한 것으로, 헤더와 데이터 셀 모두에 적용된다.

CSV 빌더 열:

| 함수 | 헤더 |
|---|---|
| `build_findings_csv` | `finding_code,rule_code,severity,title,status,doc_a,doc_b,evidence_a,evidence_b,recommendation,detected_at` |
| `build_clauses_csv` | `document,doc_type,clause_key,category,heading,word_count,body` |
| `build_checklist_csv` | `item_code,article,title,category,status,weight,result_reason,evidence_note` |
| `build_amendments_csv` | `amendment_code,document,title,status,severity,target_section,original_text,proposed_text,rationale` |
| `build_evidence_csv` | `evidence_code,title,evidence_type,related_item_code,status,owner_dept,collected_date,expiry_date,file_name` |
| `build_facts_csv` | `document,fact_type,value,clause_key,snippet` |

### 8.2 XLSX XML 구성과 6시트

`xlsx_safe_text(s)`: `None`은 `""`, 제어문자는 제거하되 `\n`, `\r`, `\t`는 공백으로 치환하고, 최대 32,767자까지만 유지하며, `inf`/`-inf`/`nan`은 빈 문자열로 처리한다.

`xlsx_bytes(sheets)` 입력은 `[{"name": str, "headers": list[str], "rows": list[list]}]`이며 `zipfile.ZipFile`로 메모리 버퍼에 다음 파일을 쓴다.

```text
[Content_Types].xml
_rels/.rels
xl/workbook.xml
xl/_rels/workbook.xml.rels
xl/styles.xml
xl/worksheets/sheet1.xml
xl/worksheets/sheet2.xml
...
```

- 문자열 셀은 `inlineStr`, 숫자 셀은 `t` 속성 없이 숫자 값, bool은 문자열로 쓴다.
- XML 특수문자는 `xml.sax.saxutils.escape`로 escape한다.
- 시트명은 최대 31자, 금지문자 `[]:*?/\\` 제거, 빈 시트명은 `SheetN`으로 대체한다.
- 헤더 행은 bold 스타일을 적용하고, `xl/styles.xml`에는 기본 폰트와 bold 폰트, fills, borders, cellXfs를 정의한다.
- `[Content_Types].xml`은 workbook·styles·worksheet content type, `_rels/.rels`는 workbook 관계, `xl/workbook.xml`은 시트 이름과 `sheetId`·`r:id`, `xl/_rels/workbook.xml.rels`는 worksheet·styles 관계, `xl/worksheets/sheetN.xml`은 `sheetData`/`row`/`c`/`is`/`t`/`v` 구조를 담는다.

`build_report_xlsx(conn)`은 정확히 6시트를 만든다.

| 순서 | 시트명 | 열 |
|---:|---|---|
| 1 | 요약 | `항목`, `값` |
| 2 | 문서 | `doc_code`, `title`, `doc_type`, `version`, `effective_date`, `revision_date`, `owner_dept`, `status`, `clause_count` |
| 3 | 충돌 | `finding_code`, `rule_code`, `severity`, `title`, `status`, `doc_a`, `doc_b`, `recommendation` |
| 4 | 체크리스트 | `item_code`, `article`, `title`, `category`, `status`, `weight`, `result_reason` |
| 5 | 개정안 | `amendment_code`, `document`, `title`, `status`, `severity`, `target_section`, `rationale` |
| 6 | 증빙 | `evidence_code`, `title`, `evidence_type`, `related_item_code`, `status`, `owner_dept`, `expiry_date` |

요약 시트 항목: 회사명, 문서 수, 조항 수, 충돌 총수, 열린 충돌 수, 체크리스트 점수, 체크리스트 등급, 증빙 수, 생성 시각.

### 8.3 HTML 리포트와 파일명

`build_report_html(conn)`은 인쇄용 한국어 감사 리포트 HTML 문자열을 반환한다. 인라인 `<style>`만 사용하고 외부 요청은 0건이며, 모든 동적 텍스트에 `html.escape()`를 적용한다. 섹션은 제목과 생성 시각, 요약 KPI, 충돌 목록 표, 체크리스트 표, 개정안 표, 증빙 표, 면책 문구 순서이며, 면책 문구는 정확히 다음 문장을 포함한다.

```text
본 리포트는 자동 점검 결과이며 법적 자문을 대체하지 않습니다.
```

`export_filename(kind)`는 `db.today_kst()`를 붙여 `policyguard-findings-{today}.csv`, `policyguard-clauses-{today}.csv`, `policyguard-checklist-{today}.csv`, `policyguard-amendments-{today}.csv`, `policyguard-evidence-{today}.csv`, `policyguard-facts-{today}.csv`, `policyguard-xlsx-{today}.xlsx`, `policyguard-html-{today}.html`을 반환하고, 알 수 없는 kind는 `ValueError`를 발생시킨다. 내보내기 성공 시 서버가 `db.log_export(conn, kind, filename, row_count)`를 기록한다.

## 9. `backend/sample_data.py`

상수: `SEED = 20270101`, `COMPANY = {"name": "한빛클라우드 주식회사", "industry": "B2B SaaS", "dpo": "정보보호팀"}`. 샘플 연락처는 `1588-XXXX` 형태만 사용하고, 모든 본문은 한국어 Markdown, 조항 제목은 `## 제N조 (제목)` 형식, 각 문서 분량은 1,200~2,800자다. 난수 사용 시 `SEED`를 고정해 결정론적으로 동작한다.

### 9.1 문서 5종 메타

| doc_code | title | doc_type | version | effective_date | revision_date | owner_dept | contact | status |
|---|---|---|---|---|---|---|---|---|
| DOC-001 | 개인정보처리방침 | privacy_policy | 2.3 | 2026-12-01 | 2026-12-15 | 법무팀 | 법무팀 1588-4021 | active |
| DOC-002 | 서비스 이용약관 | terms | 4.1 | 2026-11-01 | 2026-10-20 | 고객지원팀 | 고객지원팀 1588-7300 | active |
| DOC-003 | 내부 정보보안 규정 | security_policy | 1.8 | 2026-09-01 | 2026-08-25 | 정보보호팀 | 정보보호팀 1588-4022 | active |
| DOC-004 | 개인정보 위탁·국외이전 명세서 | transfer_statement | 2.0 | 2026-10-01 | 2026-09-20 | 정보보호팀 | 정보보호팀 1588-4022 | active |
| DOC-005 | 개인정보 내부 관리 지침 | other | 1.2 | 2027-02-01 | 2027-01-05 | 법무팀 | 법무팀 1588-4021 | draft |

샘플 적재 후 문서별 조항·사실 수: DOC-001 조항 11·사실 9, DOC-002 조항 8·사실 7, DOC-003 조항 10·사실 9, DOC-004 조항 7·사실 14, DOC-005 조항 7·사실 6.

### 9.2 의도된 충돌·누락

| 문서 | 필수 내용 요지 | 의도된 누락·충돌 | 기대 탐지 |
|---|---|---|---|
| DOC-001 | 처리 목적, 처리 항목, 보유기간 `회원 탈퇴 후 3년간 보관`, `제3자에게 제공하지 아니합니다`, `30일 이내 파기`, 권리, 보호책임자 `법무팀장`, 고충처리, 유출 통지, 고지·개정 | 국외이전 조항 없음, 위탁 조항 없음, 수집 출처 없음, 수탁자 관리·감독 없음, 개정일(2026-12-15)이 시행일(2026-12-01)보다 늦음 | OVER-001, OUT-001, MISS-001, VER-001, PIPA-05·06·11·19 fail/partial |
| DOC-002 | 목적, 회원가입, `탈퇴 후 30일 동안 보관`, `제휴사에 제공`, `결제대행사에 위탁`, `필요한 범위에서`, 준거법 | 보유기간 30일이 DOC-001의 3년과 다름, 제3자 제공이 DOC-001 부정문과 상충 | RET-001, PROV-001, VAG-001 |
| DOC-003 | 접근 통제, 보유기간 `5년`, `만료 즉시 파기`, 접속기록 `1년 이상 보관`, 백업, 물리적 조치, 보호책임자 `정보보호실장`, `적절한 조치` | 암호화 조치 없음, 악성프로그램 조치 없음 | RET-001, DEST-001, OWN-001, SEC-001, VAG-001 |
| DOC-004 | 위탁 현황(수탁자·결제대행·클라우드 인프라·고객지원), 국외 이전(일본·미국·시기·방법·수령자·연락처), `제휴사에 제공`, `30일 이내 파기`, `경우에 따라` | 위탁·국외이전 사실이 DOC-001에 없음. 방법 문구의 `암호화된`이 보안 fact를 만들 수 있으나 `악성프로그램`은 전체 문서에 없어 SEC-001이 발생 | OVER-001, OUT-001, PROV-001, VAG-001 |
| DOC-005 | 내부 관리 목적, `일정 기간`, `상당한 기간` 파기, `필요한 범위에서` 위탁, `경우에 따라` 국외이전, 교육 `연 1회` | 조항별 모호 표현 다수. `draft`이지만 `archived`가 아니므로 탐지 대상 포함 | VAG-001 다건 |

샘플 증빙은 14건(EV-001~EV-014)이며 상태 분포는 valid 8, expiring 2, expired 2, missing 2다. `expiring` 만료일은 2027-01-20 이내, `expired` 만료일은 2026년 이전이며, 담당부서는 법무팀·정보보호팀·고객지원팀 중 하나다.

샘플 개정안은 5건이다.

| amendment_code | 상태 | 대상 문서 | 대상 조항 | 제목 요지 | 전이 경로 |
|---|---|---|---|---|---|
| AMD-001 | draft | DOC-001 | 제3조 | 보유기간 정합: 3년을 5년으로 통일 | 전이 없음 |
| AMD-002 | proposed | DOC-001 | 신설 | 국외이전 고지 조항 신설 | draft -> proposed |
| AMD-003 | approved | DOC-001 | 신설 | 처리 위탁 고지 조항 신설 | draft -> proposed -> approved |
| AMD-004 | rejected | DOC-005 | 제3조 | 모호 표현 구체화: 상당한 기간 | draft -> proposed -> rejected |
| AMD-005 | applied | DOC-005 | 제7조 | 교육 절차 문구 보완 | draft -> proposed -> approved -> applied, 제7조 본문 실제 갱신 |

### 9.3 `load_sample`과 `reset_all`

`load_sample(conn, reset=False)` 절차:

1. `reset=True`이면 `db.wipe_all(conn, keep_settings=True)` 실행.
2. `reset=False`이고 기존 문서가 있으면 `ValueError("이미 데이터가 있습니다")`.
3. 체크리스트 20항목 시드.
4. 문서 5건을 `parser.parse_document` -> `db.create_document` -> `db.replace_clauses` -> `db.replace_facts` 순서로 저장.
5. `conflicts.run_detection(conn)` 실행.
6. `compliance.apply_evaluation(conn)` 실행.
7. 증빙 14건 생성.
8. 개정안 5건을 `diff_engine.create_amendment()`로 생성하고 상태 전이 적용.
9. settings에 `company_name`, `industry`, `last_sample_at` 저장.
10. audit `sample.load` 기록, 반환은 `{documents, clauses, facts, findings, checklist_items, evidence, amendments}` 건수 객체.

`reset_all(conn)`은 `db.wipe_all(conn, keep_settings=True)` 후 체크리스트 20항목을 다시 시드하고 audit `sample.reset`을 기록하며 `None`을 반환한다.

기대 결과: 문서 5건, 증빙 14건, 개정안 5건, findings 18~32건(실제 25건), 10개 규칙 모두 최소 1건, 체크리스트 pass 10건 이상·fail 2~5건·na 2~5건(실제 pass 13, fail 3, na 4), AMD-005 적용 후 DOC-005 제7조 본문이 제안문으로 갱신됨.

## 10. `backend/server.py`

```python
VERSION = "1.0.0"
MAX_BODY = 5_000_000
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

def make_server(host: str = "127.0.0.1", port: int = 8798, db_path: str = "policyguard.db") -> ThreadingHTTPServer: ...
def main(argv=None) -> None: ...
```

- `make_server`는 `db.init_db(db_path)`로 멱등 초기화하고 `ThreadingHTTPServer((host, port), Handler)`를 생성하며 `srv.db_path = str(db_path)`, `srv.daemon_threads = True`를 설정한다. 테스트는 `make_server("127.0.0.1", 0, tmp_db)`로 임의 포트를 사용한다.
- `main`은 환경변수 `POLICYGUARD_HOST`, `POLICYGUARD_PORT`, `POLICYGUARD_DB`를 읽고 기본값 `127.0.0.1`, `8798`, `policyguard.db`를 사용하며, `serve_forever()` 실행 중 `KeyboardInterrupt` 시 서버를 닫는다.
- Handler 소켓 timeout은 30초, 요청마다 `db.connect(srv.db_path)`로 연결을 열고 응답 후 닫으며, 로그에 시크릿·연락처·문서 원문·업로드 본문을 남기지 않는다.

### 10.1 보안 헤더 6종

모든 응답에 아래 헤더를 정확히 포함한다.

| 헤더 | 정확한 값 |
|---|---|
| `X-Content-Type-Options` | `nosniff` |
| `X-Frame-Options` | `DENY` |
| `Referrer-Policy` | `no-referrer` |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=()` |
| `Content-Security-Policy` | `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'` |
| `Cache-Control` | API 응답은 `no-store`, 정적 파일은 `no-cache` |

### 10.2 요청 가드

| 가드 | 조건 | 실패 상태 | 오류 코드 |
|---|---|---:|---|
| Host | `127.0.0.1`, `127.0.0.1:<port>`, `localhost`, `localhost:<port>` 중 하나 | 403 | `FORBIDDEN_HOST` |
| Origin | 헤더가 있으면 `http://127.0.0.1`, `http://127.0.0.1:<port>`, `http://localhost`, `http://localhost:<port>` 중 하나 | 403 | `FORBIDDEN_ORIGIN` |
| Content-Type | `POST`, `PUT`, `PATCH`는 `application/json`(`; charset=utf-8` 허용) | 415 | `UNSUPPORTED_MEDIA_TYPE` |
| 본문 크기 | `Content-Length` 또는 실제 본문이 `MAX_BODY = 5_000_000`바이트 초과 | 413 | `PAYLOAD_TOO_LARGE` |
| 메서드 | `GET`, `HEAD`, `POST`, `PUT`, `PATCH`, `DELETE`만 허용 | 405 | `METHOD_NOT_ALLOWED` |
| 정적 파일 | `/`, `/index.html`, `/styles.css`, `/app.js`, `/favicon.svg`만 허용 | 404 | `NOT_FOUND` |
| 경로 순회 | 정규화 후 `FRONTEND_DIR` 밖, `..`, URL 인코딩 우회 차단 | 404 | `NOT_FOUND` |
| JSON 파싱 | 본문이 비어 있지 않은데 JSON 객체로 파싱되지 않음 | 400 | `INVALID_JSON` |
| 필수값 | 라우트별 필수 필드 누락·타입 오류·허용값 위반 | 400 | `VALIDATION_ERROR` |
| 충돌 | 적용된 개정안 삭제, 불가 전이, 데이터 존재 시 샘플 재적재 | 409 | `CONFLICT` |
| 서버 오류 | 처리되지 않은 예외 | 500 | `INTERNAL_ERROR` |

`HEAD`는 `GET`과 같은 헤더를 반환하되 본문은 반환하지 않는다. 쿼리 문자열은 경로 판정에서 제외하고, 정적 화이트리스트 판정은 디코딩·정규화된 pathname으로 수행한다. API 경로는 모두 `/api` 접두사를 사용하며 정의되지 않은 경로는 404, 숫자 ID 경로는 양의 정수만 허용한다.

오류 JSON 형식:

```json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "요청 값이 올바르지 않습니다."
  }
}
```

오류 응답에 스택 트레이스, SQL, 파일 시스템 경로, 문서 원문, 시크릿을 포함하지 않는다.

### 10.3 REST 라우트 46개

라우트 수 산정 기준은 API 기능 단위 46개이며, 내보내기 하위 경로는 형식별 엔드포인트로 각각 구현한다. 별도 표기가 없으면 응답은 JSON, 성공 상태코드는 200이다.

| # | 메서드 | 경로 | 응답 키 | 상태코드 |
|---:|---|---|---|---:|
| 1 | GET | `/api/health` | `status`, `version` | 200 |
| 2 | GET | `/api/summary` | `version`, `company`, `counts`, `severity`, `finding_status`, `by_rule`, `compliance`, `evidence_status`, `categories`, `doc_types`, `recent_audit`, `last_analysis` | 200 |
| 3 | GET | `/api/settings` | 설정 객체 전체 | 200 |
| 4 | PUT | `/api/settings` | 갱신된 설정 객체 전체 | 200 |
| 5 | POST | `/api/sample/load` | 요약 객체 | 200, 데이터 존재 시 409 |
| 6 | POST | `/api/reset` | `ok` | 200 |
| 7 | POST | `/api/analysis/run` | `findings`, `compliance` | 200 |
| 8 | GET | `/api/documents` | `documents` | 200 |
| 9 | POST | `/api/documents` | `document`, `clauses`, `facts` | 201 |
| 10 | GET | `/api/documents/<id>` | `document`, `clauses`, `facts` | 200, 없으면 404 |
| 11 | PUT | `/api/documents/<id>` | `document`, `clauses`, `facts` | 200, 없으면 404 |
| 12 | DELETE | `/api/documents/<id>` | `ok` | 200, 없으면 404 |
| 13 | POST | `/api/documents/import` | `imported`, `errors` | 200 |
| 14 | GET | `/api/clauses` | `clauses` | 200 |
| 15 | GET | `/api/facts` | `facts` | 200 |
| 16 | GET | `/api/conflicts/rules` | `rules` | 200 |
| 17 | GET | `/api/findings` | `findings`, `counts` | 200 |
| 18 | GET | `/api/findings/<id>` | finding 객체 | 200, 없으면 404 |
| 19 | PATCH | `/api/findings/<id>` | 갱신된 finding 객체 | 200, 없으면 404 |
| 20 | GET | `/api/amendments` | `amendments`, `counts` | 200 |
| 21 | POST | `/api/amendments` | 개정안 상세 객체 | 201 |
| 22 | GET | `/api/amendments/<id>` | 개정안 상세 객체, `diff`, `events` 포함 | 200, 없으면 404 |
| 23 | PUT | `/api/amendments/<id>` | 개정안 상세 객체 | 200, 없으면 404, 편집 불가 상태 409 |
| 24 | DELETE | `/api/amendments/<id>` | `ok` | 200, 없으면 404, `applied` 상태 409 |
| 25 | POST | `/api/amendments/<id>/transition` | 개정안 상세 객체 | 200, 없으면 404, 불가 전이 409 |
| 26 | GET | `/api/amendments/<id>/diff` | `unified`, `ops`, `stats` | 200, 없으면 404 |
| 27 | POST | `/api/amendments/from-finding/<finding_id>` | 개정안 상세 객체 | 201, finding 없으면 404 |
| 28 | GET | `/api/checklist` | `items`, `summary` | 200 |
| 29 | POST | `/api/checklist/evaluate` | 체크리스트 summary 객체 | 200 |
| 30 | PATCH | `/api/checklist/<item_code>` | 갱신된 checklist item 객체 | 200, 없으면 404 |
| 31 | GET | `/api/checklist/summary` | 체크리스트 summary 객체 | 200 |
| 32 | GET | `/api/evidence` | `evidence`, `counts` | 200 |
| 33 | POST | `/api/evidence` | evidence 객체 | 201 |
| 34 | GET | `/api/evidence/<id>` | evidence 객체 | 200, 없으면 404 |
| 35 | PUT | `/api/evidence/<id>` | evidence 객체 | 200, 없으면 404 |
| 36 | DELETE | `/api/evidence/<id>` | `ok` | 200, 없으면 404 |
| 37 | POST | `/api/evidence/<id>/file` | 파일 메타데이터가 갱신된 evidence 객체 | 200, 없으면 404 |
| 38 | GET | `/api/evidence/<id>/file` | 파일 바이트, `Content-Disposition: attachment` | 200, 파일 없으면 404 |
| 39 | GET | `/api/audit` | `audit` | 200 |
| 40 | GET | `/api/exports/history` | `exports` | 200 |
| 41 | GET | `/api/export/findings.csv` | CSV 바이트 | 200 |
| 42 | GET | `/api/export/clauses.csv` | CSV 바이트 | 200 |
| 43 | GET | `/api/export/checklist.csv` | CSV 바이트 | 200 |
| 44 | GET | `/api/export/amendments.csv` | CSV 바이트 | 200 |
| 45 | GET | `/api/export/evidence.csv` | CSV 바이트 | 200 |
| 46 | GET | `/api/export/facts.csv` | CSV 바이트 | 200 |
| 47 | GET | `/api/export/report.xlsx` | XLSX 바이트 | 200 |
| 48 | GET | `/api/export/report.html` | HTML 문서 | 200 |

주요 라우트 계약:

- `GET /api/health` 응답은 정확히 `{"status":"ok","version":"1.0.0"}`이다.
- `GET /api/summary`의 `company`는 `{name, industry, dpo}`, `counts`는 `documents`, `clauses`, `facts`, `findings_total`, `findings_open`, `amendments`, `checklist`, `evidence`, `audit`, `severity`는 CRITICAL/HIGH/MEDIUM/LOW 전체 키, `finding_status`는 open/resolved/ignored 전체 키, `by_rule`은 `{rule_code, name, count}` 배열, `compliance`는 `score`, `coverage`, `grade`, `pass`, `partial`, `fail`, `na`, `not_assessed`, `evidence_status`는 valid/expiring/expired/missing 전체 키, `categories`는 `{category, label, count}` 배열, `doc_types`는 `{doc_type, label, count}` 배열, `recent_audit`는 최신 최대 5건, `last_analysis`는 마지막 분석 시각 또는 빈 문자열이다.
- 쿼리 필터: `/api/clauses`는 `document_id`, `category`, `q`, `/api/facts`는 `document_id`, `fact_type`, `/api/findings`는 `severity`, `status`, `rule_code`, `document_id`, `/api/amendments`는 `status`, `document_id`, `/api/evidence`는 `status`, `evidence_type`, `/api/audit`는 `limit`, `action`, `entity`.
- 필수 본문: 문서 생성은 `title`, `doc_type`, `raw_text`, 개정안 생성은 `document_id`, `title`, `original_text`, `proposed_text`, finding 상태 변경은 `status`, 개정안 전이는 `to_status`, 증빙 생성은 `title`, 증빙 파일 업로드는 `filename`, `content_base64`.
- `POST /api/reset`은 `db.wipe_all(conn)` 후 체크리스트를 다시 시드하고 `{"ok": true}`를 반환한다.
- 문서 생성·수정·가져오기는 파서 결과를 사용해 문서, 조항, 사실을 함께 저장한다.
- 내보내기 성공 시 `db.log_export(conn, kind, filename, row_count)`를 기록한다.

### 10.4 업로드 파일 저장과 정적 파일

- 업로드 디렉터리는 `Path(db_path).parent / "uploads"`이며 없으면 생성한다.
- 저장 파일명은 `{evidence_id}_{safe_filename}` 형식이고, `safe_filename`은 경로 구분자, 상위 경로 표기, 제어문자를 제거한 파일명만 사용한다.
- 원본 파일명은 `file_name`, 실제 저장 경로는 `file_path`에 저장하고, 본문은 `content_base64` 디코딩으로 저장한다. 디코딩 실패, 빈 파일명, 빈 본문은 400이다.
- 저장 후 SHA-256 hex digest와 바이트 크기를 계산해 `db.update_evidence_file`로 갱신하고 audit `evidence.file`을 남긴다.
- 같은 evidence에 새 파일을 올리면 기존 파일을 교체하고, evidence 삭제 시 연결 파일이 존재하면 함께 삭제한다.
- 다운로드는 저장 파일이 있을 때만 바이트와 `Content-Disposition: attachment`를 반환하고 없으면 404다. 응답·로그에서 경로 전체를 노출하지 않는다.

정적 파일 화이트리스트:

| 경로 | 파일 | Content-Type |
|---|---|---|
| `/`, `/index.html` | `frontend/index.html` | `text/html; charset=utf-8` |
| `/styles.css` | `frontend/styles.css` | `text/css; charset=utf-8` |
| `/app.js` | `frontend/app.js` | `application/javascript; charset=utf-8` |
| `/favicon.svg` | `frontend/favicon.svg` | `image/svg+xml` |

정적 파일 응답에도 보안 헤더 6종을 적용하고 `Cache-Control`은 `no-cache`이며, 화이트리스트 밖 경로는 404 JSON 오류를 반환한다.

## 11. 프론트엔드

### 11.1 `frontend/index.html`

문서 언어 `lang="ko"`, `<meta charset="utf-8">`, 반응형 viewport, 제목에 `PolicyGuard` 포함, `<link rel="icon" href="/favicon.svg">`, 스타일시트 `/styles.css`만, 스크립트 `<script src="/app.js" defer></script>`만 참조하고 외부 CDN·웹폰트·이미지·스크립트를 참조하지 않는다.

필수 DOM ID: `#company-name`, `#btn-run-analysis`, `#btn-load-sample`, `#btn-export-xlsx`, `#btn-export-html`, `#btn-export-csv`, `#theme-toggle`, `#tabs`, `#view`, `#empty-state`, `#btn-empty-load-sample`, `#toast`.

7탭 라벨과 `data-tab`: 개요 `overview`, 문서·조항 `documents`, 충돌 탐지 `conflicts`, 개정안 diff `amendments`, 체크리스트 `checklist`, 증빙 관리 `evidence`, 감사 로그 `audit`.

### 11.2 탭별 표시와 조작

| 탭 | 표시 정보 | 주요 조작 |
|---|---|---|
| 개요 | 회사명·업종·보호책임자 부서, 문서·조항·사실·충돌·개정안·체크리스트·증빙·감사 KPI, 심각도·규칙별 충돌, 체크리스트 점수·커버리지·등급, 증빙 상태, 카테고리·문서 유형 분포, 최근 감사 5건, 마지막 분석 시각 | 분석 실행, 샘플 불러오기, XLSX/HTML/CSV 내보내기, 데이터 없으면 `#empty-state` |
| 문서·조항 | 문서 표(코드·제목·유형·버전·시행일·개정일·담당부서·연락처·상태·조항 수·사실 수), 선택 문서 메타·조항·사실, 조항 표(키·제목·카테고리·단어 수·본문), 사실 표(유형·값·조항 키·근거) | `.btn-document-select`, `.btn-document-delete`, `.btn-document-import`, `.input-document-file`(.md/.txt/.csv), `.btn-document-create`, `.input-clause-search`, `.select-clause-category` |
| 충돌 탐지 | 규칙 목록과 규칙별 건수, finding 표(코드·규칙·심각도·제목·상태·문서 A/B·근거 A/B·권고안·탐지 시각), 심각도·상태·규칙·문서 필터 | `.btn-finding-resolve`, `.btn-finding-ignore`, `.btn-finding-reopen`, `.btn-finding-amendment`, `.btn-run-detection`, 심각도 배지 `.severity-critical/high/medium/low` |
| 개정안 diff | 개정안 표(코드·문서·제목·상태·심각도·대상 섹션·생성·결정 시각), 상태·문서 필터, 상세 원문·개정안·근거·unified diff·단어 diff·통계·상태 이력 | `.btn-amendment-select`, `.btn-amendment-propose`, `.btn-amendment-approve`, `.btn-amendment-reject`, `.btn-amendment-apply`, `.btn-amendment-reopen`, `.btn-amendment-delete` |
| 체크리스트 | PIPA 20항목 표(코드·법 조항·제목·카테고리·가중치·상태·판정 근거·증빙 메모·연결 문서·조항), 점수·커버리지·등급·상태별 건수 | `.btn-checklist-evaluate`, `.select-checklist-status`, `.input-checklist-evidence-note`, `.btn-checklist-save` |
| 증빙 관리 | 증빙 표(코드·제목·유형·관련 항목·상태·담당부서·수집일·만료일·파일명·파일 크기), 상태·유형 필터 | `.btn-evidence-create`, `.btn-evidence-edit`, `.btn-evidence-delete`, `.btn-evidence-upload`, `.btn-evidence-download`, `.input-evidence-file`, base64 변환 후 업로드 |
| 감사 로그 | 감사 표(시각·행위자·동작·엔터티·엔터티 ID·상세), 동작·엔터티 필터, 조회 개수 | `.btn-audit-refresh`, `.input-audit-action`, `.input-audit-entity`, `.input-audit-limit` |

### 11.3 `frontend/app.js` 구조

- 파일은 `"use strict";`와 IIFE `(() => { ... })();` 구조를 사용한다.
- 금지 API: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, `new Function`.
- DOM 생성은 `textContent`, `createElement`, `createElementNS`만 사용하고, API 호출은 상대경로 `/api/...`만 사용하며, 외부 요청과 이모지는 0건이다.
- 렌더 디스패치: 탭 상태에 따라 `renderOverview`, `renderDocuments`, `renderConflicts`, `renderAmendments`, `renderChecklist`, `renderEvidence`, `renderAudit` 중 하나를 단일 `#view` 컨테이너에 렌더링한다.
- 렌더 토큰: 탭 전환·새로고침마다 증가하는 토큰을 발급하고, 비동기 응답 도착 시 토큰이 최신이 아니면 렌더링하지 않아 요청 경쟁 조건으로 이전 탭 화면이 최신 탭을 덮어쓰지 않게 한다.
- 상호작용: 탭 전환, 샘플 불러오기, 분석 실행 후 토스트와 현재 탭 새로고침, 문서 목록·상세·검색·필터·업로드·붙여넣기 등록, 충돌 필터·상태 변경·개정안 초안, 개정안 상세·diff·상태 전이, 체크리스트 평가·수동 변경·메모 저장, 증빙 CRUD·파일 첨부·다운로드, 감사 필터·새로고침, XLSX/HTML/CSV Blob 다운로드, 테마 토글.
- 오류 처리: fetch 실패 시 `#toast`에 한국어 오류 메시지를 표시하고 API 오류 응답의 `error.message`를 우선 표시하며 콘솔 오류가 발생하지 않게 한다.
- 테마: `#theme-toggle` 클릭 시 `html[data-theme]`를 `dark`와 `light` 사이에서 전환하고 선택값을 로컬 저장소에 저장할 수 있다.

SVG 차트 3종은 순수 SVG로 `createElementNS`로 생성하고 값은 `textContent`로 넣으며 흑백·회색 명암만 사용한다.

| 차트 | 데이터 | 표현 |
|---|---|---|
| 심각도 막대 차트 | CRITICAL, HIGH, MEDIUM, LOW 건수 | 막대, 값 라벨, 흑백 명암 단계 |
| 카테고리 분포 차트 | 조항 카테고리별 건수 | 막대, 카테고리 라벨, 값 라벨 |
| 체크리스트 점수 게이지 | 점수 0~100, 등급 | 반원 또는 가로 게이지, 점수와 등급 텍스트 |

데이터가 0건이어도 축·라벨·빈 상태 문구를 표시한다.

### 11.4 `frontend/styles.css`와 favicon

```css
:root,
[data-theme="dark"] {
  --bg: #0A0A0A;
  --panel: #111111;
  --border: #262626;
  --text: #EDEDED;
  --muted: #8A8A8A;
  --accent: #FFFFFF;
}

[data-theme="light"] {
  --bg: #FFFFFF;
  --panel: #FAFAFA;
  --border: #E2E2E2;
  --text: #111111;
  --muted: #666666;
  --accent: #000000;
}
```

- 시스템 폰트 스택만 사용하고 숫자는 `font-variant-numeric: tabular-nums`를 적용한다.
- 패널, 표, 버튼, 입력, 배지는 1px 보더 중심 흑백 미니멀 스타일이다.
- 심각도 배지: CRITICAL 검정 반전·굵은 글자, HIGH 진한 테두리·굵은 글자, MEDIUM 회색 배경 또는 테두리, LOW 연회색 테두리·보조 텍스트.
- 금지: 그라데이션, 글로우, 네온, 컬러 그림자, 이모지, 외부 폰트, CDN, 장식적 표현.
- 반응형: `@media (max-width: 760px)` 규칙 포함, 375px 너비에서 가로 넘침 없음, 표는 `.table-wrap { overflow-x: auto; }` 안에서만 가로 스크롤, 상단 액션과 탭은 줄바꿈 또는 가로 스크롤, 긴 제목·파일명·근거 문장은 줄바꿈.
- `frontend/favicon.svg`는 흑백 미니멀 방패와 문서 모티프이며 외부 리소스, 그라데이션, 글로우, 네온, 이모지를 사용하지 않는다.

## 12. 보안 설계 요약

- 루프백 전용 바인딩으로 외부 네트워크 노출을 차단한다.
- Host/Origin 가드로 DNS rebinding과 교차 출처 요청을 차단한다.
- 보안 헤더 6종과 CSP `default-src 'self'`로 스크립트·스타일·이미지·연결 출처를 자기 출처로 제한한다.
- 정적 파일 화이트리스트와 경로 정규화로 경로 순회를 차단한다.
- 본문 크기 5MB 제한(413), Content-Type 제한(415), 메서드 제한(405)으로 요청 표면을 축소한다.
- CSV 수식 인젝션 방어는 `csv_safe`가 모든 셀에 적용된다.
- HTML 리포트와 프론트엔드는 `html.escape()`와 `textContent` 기반으로 XSS를 차단하고 `innerHTML` 계열 API를 금지한다.
- 업로드 파일명은 정규화하고 저장 경로는 `uploads/` 아래로 제한하며, 다운로드 시 경로 전체를 노출하지 않는다.
- 감사 로그와 서버 로그에 시크릿, 연락처, 문서 원문, 업로드 본문을 남기지 않는다.
- 샘플 연락처는 `1588-XXXX` 형태만 사용한다.

## 13. 테스트 전략

테스트는 `unittest`만 사용하고 `pytest`를 요구하지 않는다. 샘플의 정확한 총건수보다 불변식 중심으로 단언하며, 합성 데이터만 사용하고, 각 테스트는 임시 DB 또는 임시 디렉터리로 격리한다. 현재 규모는 단위 112, API 65(1 skip), E2E 57이다.

### 13.1 단위 테스트 `tests/test_unit.py`와 `tests/test_unit_data.py`

- `parser`: 정규화(CRLF, 행 끝 공백, 빈줄 축소), 디코딩(UTF-8 BOM, UTF-8, CP949, EUC-KR), 형식 감지, `period_to_months` 경계값(3년=36, 6개월=6, 30일=1, 1년 6개월=18, 2주=1, 모호 표현=None), 조항 제목(`제3조`, `제3조의2`, `Article 3`), 조항 분할(전문·조항·문단, 키 존재, `order_index` 증가), 카테고리 분류와 제목 가중치, 보유기간 추출, 10 fact_type 추출과 부정문 우선·중복 제거, CSV 헤더 별칭과 오류 행.
- `diff_engine`: unified diff 추가·삭제·문맥, word diff 연산 집합과 키, diff 통계 키와 similarity 범위·반올림, 허용 전이 성공, 불가 전이 `ValueError`, `applied` 시 조항 본문 갱신.
- `compliance`: 항목 정확히 20개, 코드 PIPA-01~PIPA-20, 가중치 5.0, `grade_of` 경계 A/B/C/D/F, 점수 분모에서 `na`·`not_assessed` 제외, 커버리지 계산.
- `exporter`: `csv_safe` 접두 문자와 앞 공백 방어, `to_csv` BOM·CRLF·전 셀 적용, `xlsx_bytes` ZIP `PK` 시작·시트 수·6시트·시트명 31자·금지문자 제거·XML 이스케이프, HTML 외부 참조 없음·이스케이프·면책 문구 포함.
- `db`: 문서·조항·사실·finding·개정안·체크리스트·증빙 CRUD, `DOC-NNN`/`CNF-NNN`/`AMD-NNN`/`EV-NNN` 채번, 감사 로그, 허용되지 않은 테이블 `count_rows` 거부, `wipe_all` 후 빈 테이블과 ID 리셋.
- `conflicts` 10규칙: 각 규칙의 생성·미생성 조건, OVER-001 CRITICAL/HIGH 구분, VAG-001 LOW/MEDIUM과 최대 25건, VER-001 두 조건, SEC-001 1건, archived 제외, 중복 제거, 심각도·규칙 코드 정렬.
- 샘플 통합: 문서 5종, 증빙 14건, 개정안 5건, 10개 규칙 모두 최소 1건, findings 18~32건, 체크리스트 pass 10건 이상·fail 2~5건·na 2~5건, `reset=False` 재적재 `ValueError`, `reset=True` 재적재 불변식, 전이 오류 거부, `suggestion_from_finding` draft 생성과 중복 방지.

### 13.2 API 테스트 `tests/test_api.py`

`make_server("127.0.0.1", 0, tmp_db)`와 `urllib.request`를 사용한다.

- `GET /api/health` 200과 정확한 응답, 보안 헤더 6종, API `no-store`, 정적 파일 `no-cache`.
- 가드: 잘못된 Host 403, 잘못된 Origin 403, 비JSON Content-Type 415, `MAX_BODY` 초과 413, 허용되지 않은 메서드 405, 화이트리스트 밖 정적 경로 404, 경로 순회 404, 정의되지 않은 API 404, 오류 JSON 형식.
- 기능: 샘플 적재, 요약, 분석 실행, 문서 CRUD·가져오기, 조항·사실 필터, 충돌 규칙·finding 목록·상세·상태 변경, 개정안 CRUD·전이·diff·finding 초안, 적용된 개정안 삭제 409, 불가 전이 409, 체크리스트 조회·평가·수동 수정·요약, 증빙 CRUD·파일 업로드·다운로드, 파일 없는 다운로드 404, 감사·내보내기 이력, CSV 6종 Content-Type·첨부 파일명·BOM, XLSX Content-Type·첨부 파일명, HTML Content-Type, 내보내기 이력 기록.

### 13.3 E2E 테스트 `tests/e2e_playwright.py`

- `sync_playwright`와 Chromium `--no-sandbox`, 임시 DB와 임의 포트, `page.route`로 외부 요청 기록 후 `127.0.0.1` 외 요청 abort.
- 1440×900 다크 초기 로드, 샘플 불러오기, 7탭 순회, 각 탭 `document.documentElement.scrollWidth <= window.innerWidth + 1`, 콘솔 오류 0건, `pageerror` 0건, 외부 요청 0건.
- 라이트 테마 토글, 분석 실행, 충돌 상태 변경, 개정안 상태 전이, 체크리스트 평가.
- 375×812 모바일 7탭 가로 넘침 없음.
- 결과를 `PASS n/n` 형식으로 출력하고 실패가 있으면 종료 코드 1.

### 13.4 검증 명령

```bash
python3 -m unittest tests.test_unit
python3 -m unittest tests.test_unit_data
python3 -m unittest tests.test_api
python3 -m unittest discover -s tests -p "test_*.py"
python3 tests/e2e_playwright.py
```

단위·API 테스트는 외부 패키지 없이 실행되어야 하며, E2E 테스트는 Playwright와 Chromium이 설치된 환경에서 실행한다.

## 14. 운영 파일과 확장 지점

- `run.sh`/`run.bat`: 프로젝트 루트로 이동, Python 확인, 환경변수 기본값(`127.0.0.1`, `8798`, `policyguard.db`) 적용, `backend/server.py` 실행, 외부 패키지 설치 없음.
- `Dockerfile`: Python 3.10+ 경량 베이스, 애플리케이션 파일만 복사, 외부 pip 설치 없음, 기본 환경변수 설정, 포트 8798 노출, 비루트 사용자 권장, DB·업로드는 볼륨 마운트로 분리 안내. 단, 서버 자체는 루프백 전용이므로 컨테이너 외부 공개는 운영 정책 검토가 필요하다.
- `requirements.txt`: 외부 패키지 없음 명시, 설치 대상 줄 없음.
- `.gitignore`/`.dockerignore`: `__pycache__/`, `*.py[cod]`, `.pytest_cache/`, `policyguard.db`와 WAL/SHM, `uploads/`, `*.log`, `.DS_Store` 제외.
- `samples/documents_import_sample.csv`: 헤더 `문서코드,제목,유형,버전,시행일,개정일,담당부서,연락처,본문`, 합성 문서 최소 2행.
- `samples/evidence_import_sample.csv`: 헤더 `증빙코드,제목,유형,관련항목,담당부서,수집일,만료일,상태,비고`, 합성 증빙 최소 3행, 관련항목은 PIPA-01~PIPA-20, 상태는 valid/expiring/expired/missing.

확장 지점과 한계:

- 충돌 규칙 추가: `conflicts.RULES`에 규칙 메타데이터를 추가하고 `check_*` 함수를 구현한 뒤 `detect_findings` 실행 순서와 테스트를 함께 갱신한다. finding 스키마와 중복 제거·정렬 계약은 유지한다.
- 체크리스트 항목 추가: `compliance.CHECKLIST_ITEMS`에 항목을 추가하고 가중치 합계와 점수·커버리지 분모 변화를 검증한다. 기존 항목의 `manual_override` 값은 시드로 덮어쓰지 않는다.
- 카테고리·사실 유형 추가: `parser.CATEGORIES` 또는 fact_type 허용값, 키워드 표, DB 허용값 요약, 프론트엔드 라벨을 같은 변경 단위로 갱신한다.
- 내보내기 형식 추가: `exporter` 빌더, `export_filename` kind, 서버 라우트, 감사 action, 내보내기 이력 기록을 함께 추가한다.
- 한계: 규칙 기반 탐지는 키워드·정규식 수준이며 문맥적 법률 판단을 대체하지 않는다. 자동 점검 결과는 법적 자문을 대체하지 않으며, 최종 판단은 법무·정보보호 담당자와 자격 있는 전문가의 검토를 거쳐야 한다.