# LedgerGuard 아키텍처

## 1. 전체 구조

```
┌──────────────────────────── 브라우저 (SPA, 외부 의존성 0) ────────────────────────────┐
│  frontend/index.html · styles.css · app.js                                            │
│  개요 | 분개장(드로어) | 이상거래 | 3자 대조 | 세무 마감 | 규칙 | 감사 로그            │
└───────────────────────────────────┬───────────────────────────────────────────────────┘
                                    │ fetch (JSON, same-origin, CSP default-src 'self')
┌───────────────────────────────────▼───────────────────────────────────────────────────┐
│  backend/server.py — Python stdlib ThreadingHTTPServer                                │
│  정적 파일 화이트리스트 · REST API 라우터 · 보안 헤더(CSP 등) · 내보내기 스트리밍        │
└───────┬───────────────────────────┬──────────────────────────────┬────────────────────┘
        │                           │                              │
┌───────▼────────┐      ┌───────────▼────────────┐     ┌───────────▼──────────────┐
│ backend/engine │      │ backend/exporter        │     │ backend/server.build_llm │
│ 오케스트레이션  │      │ CSV/XLSX/HTML 리포트     │     │ _draft (템플릿/선택 LLM)  │
└───────┬────────┘      └─────────────────────────┘     └──────────────────────────┘
        │  ingest → classify → reconcile → audit → checklist
        │
   ┌────▼──────────┬───────────────┬───────────────┬────────────────┐
   │ parsers.py    │ classifier.py │ audit.py      │ compliance.py  │
   │ 수집·정규화    │ 분류·분개      │ 대조·탐지      │ 부가세·원천세   │
   └────┬──────────┴───────┬───────┴───────────────┴────────┬───────┘
        │                  │                                │
   ┌────▼──────────────────▼────────────────────────────────▼───────┐
   │ db.py — SQLite (WAL) : workspaces / transactions / findings /  │
   │ reconciliations / rules / overrides / checklist / audit_log    │
   └────────────────────────────────────────────────────────────────┘
```

## 2. 모듈 책임

| 모듈 | 책임 | 주요 함수 |
|---|---|---|
| `parsers.py` | 인코딩·구분자 판별, 소스별 한글 헤더 매핑, 금액/날짜/시간/사업자번호 정규화, 거래 ID 해시, 오류 행 격리 | `parse_bytes`, `parse_text`, `parse_rows`, `parse_amount`, `parse_date`, `merchant_similarity` |
| `classifier.py` | 27개 계정과목표, 기본 규칙 23개, 우선순위·제외어 기반 분류, 신뢰도·근거 산출, 복식 분개 생성(부가세 분리) | `classify_transaction`, `build_journal`, `apply_classification`, `derived_vat` |
| `audit.py` | 3자 대조(점수 기반 후보 생성 + 탐욕 일대일 배정), 카드대금 정산 대조, 16개 탐지 시그널, 위험지수 | `run_reconciliation`, `match_lists`, `detect_findings`, `risk_index`, `day_type` |
| `compliance.py` | 부가세 공제/불공제/검토 후보, 원천세 후보(사업·기타·일용), 10항목 체크리스트 자동 문구 | `vat_candidates`, `withholding_candidates`, `build_checklist`, `compliance_summary` |
| `exporter.py` | CSV(UTF-8 BOM + 수식 인젝션 방어), XLSX(openpyxl 또는 stdlib 폴백), HTML 인쇄 리포트 | `to_csv_bytes`, `export_xlsx`, `export_html_report`, `sanitize_csv_cell` |
| `sample_data.py` | 모든 시그널·대조 상태를 한 번씩 자극하도록 설계된 가상 데이터 3종 | `sample_payload`, `build_card_csv`, `build_bank_csv`, `build_invoice_csv` |
| `engine.py` | 파이프라인 오케스트레이션, 검토 상태 보존(안정 ID), 오버라이드/규칙 CRUD, 요약 집계 | `ingest_bytes`, `load_demo`, `reclassify_workspace`, `reconcile_and_audit`, `update_transaction`, `update_finding` |
| `db.py` | 스키마·연결·기본 규칙 시딩·감사 로그 | `init_db`, `connect`, `log_action`, `list_rules` |
| `server.py` | 라우팅, JSON 직렬화, 업로드(base64) 처리, 내보내기, 선택 LLM 초안 | `make_server`, `LedgerHandler`, `build_llm_draft` |

## 3. 파이프라인

```
업로드(CSV/XLSX, base64)
  └─ parse_bytes() ──▶ 정규화 거래 목록 + ParseReport(인코딩/필드/경고)
       └─ store_transactions() ──▶ (workspace_id, id) PK 충돌 = 중복 건너뜀
            └─ reclassify_workspace()
                 ├─ override(merchant_key → account_code) 우선
                 ├─ 활성 규칙 스캔: 제외어 포함 시 스킵, 키워드 매칭 점수 = priority + 3×min(매칭수,3) + 1.5×min(최대키워드길이,8)
                 ├─ 신뢰도 = min(0.97, 0.50 + 0.06×min(매칭수,4) + 0.05×min(최대키워드길이,6))
                 ├─ 미매칭 → 839 기타비용 / 신뢰도 0.30 / VAT REVIEW
                 └─ build_journal(): 공제=DEDUCT(차변 비용 공급가액 + 135 부가세대급금 / 대변 253·103), 불공제·검토=총액 비용, 부가세 없음=NONE
            └─ reconcile_and_audit()
                 ├─ run_reconciliation()
                 ├─ detect_findings(txns, recons)
                 ├─ 대조 완료 증빙의 분개 제거(이중계상 방지)
                 ├─ findings/reconciliations/checklist 저장(기존 status·memo 보존)
                 └─ 체크리스트 문구를 현재 데이터 기준으로 재생성
```

### 3.1 거래 ID 안정성

`T-` + SHA1(`source|date|time|merchant_key|amount|approval_no|evidence_no`)[:12] (동일 파일 내 완전 중복 행은 `-2`, `-3` 접미사). 같은 파일 재업로드·재분류·재탐지 시 ID가 동일하므로 검토 상태가 그대로 보존됩니다.
이슈 ID는 `F-` + SHA1(`code|정렬된 거래 ID 목록`), 대조 ID는 `RC-` + SHA1(`match_type|거래 ID`), 체크리스트는 `(workspace_id, code)` 복합키입니다.

## 4. 데이터 모델 (SQLite)

| 테이블 | 주요 컬럼 | 비고 |
|---|---|---|
| `workspaces` | id, name, period_start, period_end, is_demo, created_at | 기간은 거래일 최소/최대로 자동 갱신 |
| `transactions` | (workspace_id, id) PK, source(card/bank/invoice), direction, txn_date, txn_time, merchant, merchant_key, biz_no, amount, **given_supply, given_vat**(원본 증빙 분리값), supply_amount, vat_amount(파생), approval_no, evidence_no, evidence_type, account_code, account_name, vat_treatment, confidence, class_reason, journal(JSON), review_status, review_memo, file_name, row_no | `given_*`는 A12 금액 정합성 검사에 사용 |
| `findings` | (workspace_id, id) PK, code, severity, title, reason, recommendation, risk_points, transaction_ids(JSON), status, memo | 상태: 미검토/확인완료/보완요청/제외 |
| `reconciliations` | (workspace_id, id) PK, match_type, status, card_txn_id, bank_txn_id, invoice_txn_id, detail, amount_diff, date_diff, score | match_type 6종 |
| `rules` | id, account_code, account_name, keywords(JSON), excludes(JSON), priority, source(default/user), active | 기본 규칙은 삭제 불가(비활성화만) |
| `overrides` | (workspace_id, merchant_key) PK, account_code | 담당자 지정(거래처 단위) |
| `checklist` | (workspace_id, code) PK, category, title, detail, status, memo, sort_order | 상태: 대기/완료/해당없음 |
| `audit_log` | id, workspace_id, ts, actor, action, detail | 업로드·검토·규칙 변경 등 |
| `settings` | key, value | 예약 |

## 5. 3자 대조 알고리즘

1. **대상**: 카드 지출(양수), 통장 출금(253 카드대금·254 원천세·101 현금 제외), 매입 증빙(지출).
2. **후보 조건**: `일자차 ≤ 7` 이고 아래 중 하나 — (금액 동일 & 일자차 ≤ 3) / (상호 유사도 ≥ 0.45 & 일자차 ≤ 5) / 승인번호·증빙번호 동일 / (사업자번호 동일 & 일자차 ≤ 5 & 금액 동일·±1%).
3. **점수** (최대 130):

| 항목 | 점수 |
|---|---|
| 승인번호/증빙번호 동일 | +30 |
| 사업자번호 동일 | +25 |
| 금액 동일 | +40 |
| 금액 1% 이내 | +20 |
| 금액 상이(불일치 후보) | +12 |
| 일자차 0 / ≤2 / ≤5 / ≤7 | +20 / +14 / +8 / +3 |
| 상호 유사도 ≥0.99 / ≥0.7 / ≥0.45 | +15 / +10 / +5 |

4. **배정**: 점수 내림차순 탐욕 일대일 배정(중복 배정 금지).
5. **상태 판정**: 금액 상이 → `AMT_DIFF`, 금액 동일 & 일자차 > 3 → `DATE_DIFF`, 점수 ≥ 75 → `MATCHED`, 그 외 → `REVIEW`.
6. **잔여 처리**: 미매칭 증빙 → `UNPAID`, 미매칭 카드(5만원 이상 또는 접대비) → `CARD_ONLY`(법인카드전표로 적격증빙 충족, 참고 기록), 미매칭 통장 출금(10만원 이상·비용성) → `NO_PROOF`.
7. **카드대금 정산**: 카드 양수 합계 vs 통장의 `253 미지급금` 출금 합계 → `MATCHED` 또는 `CARD_SETTLEMENT_DIFF`.
8. **이중계상 방지**: 결제와 매칭된 증빙 행은 분개 제안을 비웁니다(결제 행 분개만 유효). 미결제 증빙만 별도 분개를 유지합니다.

## 6. 탐지 시그널 (A01 ~ A16)

| 코드 | 등급 | 조건(기본 임계치) | 권고 조치 |
|---|---|---|---|
| A01_ENTERTAINMENT_PROOF | HIGH | 통장 지출 기업업무추진비 > 30,000원 & 증빙 미연결 | 적격증빙 확보, 미확보 시 손금불산입·불공제 검토 |
| A02_CONDOLENCE_LIMIT | MEDIUM | 경조사·축의금·조의금·화환 키워드 & 금액 > 200,000원 | 지급 근거 확보, 초과분 세무조정 검토 |
| A03_SPLIT_PAYMENT | HIGH | 동일 거래처·동일 일자: 건별 < 30만원·합계 ≥ 30만원 또는 120분 내 3건 이상(동일 금액 10분 내 중복은 A06로 분리) | 단일 거래 여부·소명 자료 확인 |
| A04_LATE_NIGHT | MEDIUM/HIGH | 23:00~04:59 결제(접대비는 HIGH) | 업무 관련성·참석자 확인 |
| A05_WEEKEND_HOLIDAY | LOW | 주말 또는 2026 공휴일, 30,000원 이상 비용성 계정 | 근무·출장 기록 대조 |
| A06_DUPLICATE_PAYMENT | HIGH | 동일 승인번호 반복 또는 동일 가맹점·금액 10분 내 반복 | 취소·재승인 확인 후 중복 제거 |
| A07_HIGH_AMOUNT | MEDIUM/HIGH | 건당 ≥ 100만원(MEDIUM), ≥ 300만원(HIGH) | 결재·계약·자산성 확인 |
| A08_CASH_NO_RECEIPT | HIGH | 통장 현금 인출(101 등) > 30,000원 & 증빙 미연결 | 지출증빙 현금영수증·법인카드 권장 |
| A09_VENDOR_OUTLIER | MEDIUM | 표본 ≥ 5건 거래처에서 중앙값의 3배 초과 지출 | 계약·수량·단가 변동 근거 확인 |
| A10_REPEATED_SMALL | MEDIUM | 동일 거래처 1만원 이하 결제 ≥ 10건 | 사용 목적·사적 사용 여부 점검 |
| A11_DUPLICATE_EVIDENCE | HIGH | 동일 증빙번호 2건 이상 계상 | 이중 계상 확인·중복 분개 해제 |
| A12_INVOICE_FORMULA_MISMATCH | MEDIUM | 증빙 공급가액 + 세액 ≠ 합계(≥1원) | 원본·수정세금계산서 확인 |
| A13_UNPAID_INVOICE | MEDIUM | 증빙이 카드·통장 결제와 미매칭 | 미지급금 잔액·결제 예정일 확인 |
| A14_BANK_NO_PROOF | MEDIUM | 통장 출금(10만원 이상, 비용성) & 증빙 미연결 | 세금계산서·간이영수증·지급명세서 확보 |
| A15_RECON_AMOUNT_DIFF | HIGH | 대조 상태 `AMT_DIFF` | 증빙·결제 내역 재확인, 차액 원인 정리 |
| A16_RECON_DATE_DIFF | LOW | 대조 상태 `DATE_DIFF` | 귀속 시기·기간 귀속 확인 |

**위험지수**: `round(100 × (1 − 0.5^(active_points / 60)))`, active_points = `제외`가 아닌 이슈의 위험점수 합(HIGH 25 / MEDIUM 10 / LOW 3). 이슈를 `제외` 처리하면 즉시 감소합니다.

## 7. 부가세·원천세 로직

- **부가세 후보**: 결제(카드/통장) 지출 + 미결제 증빙만 대상(결제 매칭 증빙 제외로 이중 집계 방지). 계정별 `vat` 속성으로 `DEDUCT`(공제 후보) / `NON_DEDUCT`(기업업무추진비) / `REVIEW`(차량유지비·기타비용) / `NONE`(급여·세금과공과·보험료 등) 구분. 세액은 원본 분리값이 합계와 일치하면 그 값을, 아니면 `round(금액 × 10/110)`(반올림)을 사용합니다.
- **원천세 후보**: `(개인)`·프리랜서 → 사업소득 3.3%, 강연·원고료·경품·심사료 → 기타소득 8.8%, 802 잡급·일용·일당 → 일용근로(간이세액 산식 안내). 예상 세액 = 지급액 × 세율(반올림).
- **체크리스트 C01~C10**: 수집 건수, 통장 입출금 합계, 카드 사용↔카드대금 차이, 미분류·미결제·증빙 누락·중복 수, 음수(취소) 거래, 적격증빙 미수취 후보, 부가세 후보 합계, 원천세 후보 합계, 자산 계상·기간 경계 거래, HIGH 처리 현황. 상태·메모는 코드 기준으로 보존됩니다.
- 모든 화면·리포트 하단에 면책 문구를 노출합니다.

## 8. 내보내기·보안

- **CSV**: UTF-8 BOM, CRLF, `csv.writer` 인용. 문자열 셀이 `= + - @` 또는 탭/CR로 시작(선행 공백 허용)하면 `'` 접두. 숫자 셀은 그대로 기록.
- **XLSX**: 5시트(요약/분개장/이상거래/교차대조/체크리스트), 헤더 고정·자동필터·숫자 서식 `#,##0`. `openpyxl` 미설치 시 `zipfile` 기반 최소 XLSX writer로 폴백(동일 시트·수식 인젝션 방어).
- **HTML 리포트**: 단일 파일, `@page`/`@media print` 최적화, 전 항목 HTML 이스케이프, 면책·가상 데이터 배지 포함.
- **HTTP 보안**: `Content-Security-Policy: default-src 'self'; style-src 'self'; script-src 'self'; ...`(인라인 스크립트·스타일 없음, CSSOM으로만 막대 너비 설정), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, 정적 파일 화이트리스트, JSON 본문 10MB 제한, 오류 메시지에 스택·비밀값 미노출.
- **LLM 초안(선택)**: `config.json`의 `llm.base_url`·`llm.model`과 환경변수 `api_key_env`(기본 `LG_LLM_API_KEY`)가 모두 있을 때만 OpenAI 호환 `/chat/completions`를 호출하고, 실패·미설정 시 결정론적 템플릿으로 대체합니다. 키는 저장소·DB·로그에 기록하지 않습니다.

## 9. 테스트 전략

| 계층 | 파일 | 범위 |
|---|---|---|
| 단위 | `tests/test_unit.py` (46) | 인코딩 4종·헤더 변형·금액/날짜 엣지(음수, Excel 일련번호, 잘못된 날짜)·중복 ID·XLSX 라운드트립·규칙 일관성·분개 차대 균형·오버라이드·제외어·대조 상태 6종·탐지 16종·원천세 3유형·체크리스트 10항목·CSV/XLSX/HTML 수식 인젝션·샘플 커버리지·재업로드 멱등성·검토 상태 보존 |
| API | `tests/test_api.py` (18) | 정적 파일/CSP/경로순회, 데모 로드 멱등, 요약 수치, 필터, PATCH 검증(400/404), 규칙 CRUD, 오버라이드, 체크리스트, 내보내기 8종, LLM 템플릿 폴백, CP949 업로드·중복, 감사 로그 |
| E2E | `tests/e2e_playwright.py` (53) | 빈 상태→샘플 로드, KPI·표 렌더, 다크/라이트, 분개장 필터·검색·드로어·오버라이드·학습 규칙·소명 초안, 이상거래 필터·저장·새로고침 후 영속, 대조·세무 마감·체크리스트 저장, 규칙 추가/삭제, 감사 로그, 내보내기 응답, 업로드 모달, 1440/375 가로 넘침 0, 모바일 드로어 폭, 콘솔 오류 0, 스크린샷 3장 |

## 10. 확장 포인트

1. **계정체계 매핑**: `classifier.ACCOUNTS`의 코드/명칭을 고객 ERP 코드로 치환하거나 매핑 테이블을 추가.
2. **규칙 팩**: `rules` 테이블에 JSON 규칙을 일괄 등록(industry/업종별 임계치 프리셋).
3. **임계치 설정화**: `audit.py`의 상수를 설정 테이블/환경변수로 이동.
4. **추가 소스**: `parsers.FIELD_ALIASES`에 소스 유형(예: 급여대장, 매출 세금계산서)을 추가하고 `engine` 파이프라인에 연결.
5. **ERP/회계 프로그램 연동**: 분개장 CSV/XLSX를 더존·ERP 형식으로 변환하는 어댑터 추가.
6. **LLM 기능 확장**: 소명 초안 외 분류 보조 제안 시 사람 승인 게이트를 두고 결정론 엔진과 분리 운용.
