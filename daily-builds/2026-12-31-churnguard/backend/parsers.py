from __future__ import annotations

import math
import csv
import io
import re
from datetime import date, timedelta

# CSV 업로드 파서: 인코딩·구분자·헤더 별칭을 정규화해 canonical 행으로 변환한다.

_MAX_ROWS = 20000
_HEADER_ERROR = {"row": 1, "field": "header", "message": "CSV 헤더가 없습니다."}


def decode_csv(raw: bytes) -> tuple[str, str]:
    """바이트를 BOM 유무에 따라 utf-8-sig 또는 utf-8, cp949, euc-kr 순으로 디코딩한다."""
    if isinstance(raw, str):
        return raw.lstrip("\ufeff"), "utf-8"
    if not raw:
        return "", "utf-8"
    if raw.startswith(b"\xef\xbb\xbf"):
        try:
            text = raw.decode("utf-8-sig")
        except (UnicodeDecodeError, LookupError):
            pass
        else:
            return text.lstrip("\ufeff"), "utf-8-sig"
    for enc in ("utf-8", "cp949", "euc-kr"):
        try:
            text = raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
        return text.lstrip("\ufeff"), enc
    return raw.decode("utf-8", "replace").lstrip("\ufeff"), "utf-8"

def _detect_delimiter(text: str) -> str:
    """첫 5줄에서 쉼표·세미콜론·탭 중 빈도가 최대인 구분자를 반환한다."""
    lines = text.splitlines()[:5]
    counts = {d: sum(line.count(d) for line in lines) for d in (",", ";", "\t")}
    best = max(counts, key=lambda d: counts[d])
    return best if counts[best] > 0 else ","


def _norm_header(s: str) -> str:
    """헤더를 소문자화하고 공백·언더스코어·하이픈·BOM을 제거한다."""
    text = str(s or "").strip().lower().replace("\ufeff", "")
    return re.sub(r"[\s_\-　]+", "", text)


def _parse_number(s):
    if s is None:
        return None
    if isinstance(s, (int, float)) and not isinstance(s, bool):
        value = float(s)
        return value if math.isfinite(value) else None
    text = str(s).strip()
    if not text:
        return None
    text = text.replace(",", "").replace("₩", "").replace("원", "").replace(" ", "")
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) else None
def _parse_date(s) -> str | None:
    """여러 날짜 형식을 YYYY-MM-DD로 바꾸고, 빈 값은 '', 실패는 None이다."""
    if s is None:
        return ""
    text = str(s).strip()
    if not text:
        return ""
    patterns = (
        (r"^(\d{4})-(\d{1,2})-(\d{1,2})$", (1, 2, 3)),
        (r"^(\d{4})\.(\d{1,2})\.(\d{1,2})\.?$", (1, 2, 3)),
        (r"^(\d{4})/(\d{1,2})/(\d{1,2})$", (1, 2, 3)),
        (r"^(\d{4})(\d{2})(\d{2})$", (1, 2, 3)),
        (r"^(\d{1,2})/(\d{1,2})/(\d{4})$", (3, 1, 2)),
    )
    for pattern, (yi, mi, di) in patterns:
        m = re.match(pattern, text)
        if not m:
            continue
        try:
            d = date(int(m.group(yi)), int(m.group(mi)), int(m.group(di)))
        except ValueError:
            return None
        return d.isoformat()
    return None


def _read_rows(raw, aliases: dict, required: list) -> dict:
    """헤더 매핑을 검증하고 canonical 키 행 목록을 만든다."""
    text, encoding = decode_csv(raw)
    text = text.lstrip("\ufeff")
    if not text.strip():
        return {"encoding": encoding, "total_rows": 0, "rows": [],
                "errors": [dict(_HEADER_ERROR)], "header_map": {}}
    delim = _detect_delimiter(text)
    reader = csv.reader(io.StringIO(text), delimiter=delim)
    try:
        header = next(reader)
    except StopIteration:
        return {"encoding": "utf-8", "total_rows": 0, "rows": [],
                "errors": [dict(_HEADER_ERROR)], "header_map": {}}
    if not header or all(not str(c).strip() for c in header):
        return {"encoding": encoding, "total_rows": 0, "rows": [],
                "errors": [dict(_HEADER_ERROR)], "header_map": {}}
    normed = [_norm_header(c) for c in header]
    header_map: dict[str, str] = {}
    index_map: dict[str, int] = {}
    for canonical, names in aliases.items():
        wanted = {_norm_header(n) for n in names}
        for idx, norm in enumerate(normed):
            if norm in wanted:
                header_map[canonical] = str(header[idx]).strip()
                index_map[canonical] = idx
                break
    for field in required:
        if field not in header_map:
            return {"encoding": encoding, "total_rows": 0, "rows": [],
                    "errors": [{"row": 1, "field": field,
                                "message": f"필수 헤더가 없습니다: {field}"}],
                    "header_map": header_map}
    rows: list[dict] = []
    errors: list[dict] = []
    total = 0
    truncated = False
    for excel_row, cells in enumerate(reader, start=2):
        if not cells or all(not str(c).strip() for c in cells):
            continue
        if total >= _MAX_ROWS:
            truncated = True
            break
        total += 1
        row: dict = {"_row": excel_row}
        for canonical in aliases:
            idx = index_map.get(canonical)
            value = ""
            if idx is not None and idx < len(cells):
                value = str(cells[idx]).strip()
            row[canonical] = value
        rows.append(row)
    if truncated:
        errors.append({"row": 20001, "field": "row_limit",
                       "message": "최대 20,000행까지만 처리합니다."})
    return {"encoding": encoding, "total_rows": total, "rows": rows,
            "errors": errors, "header_map": header_map}


def _finish(base: dict, rows: list, errors: list) -> dict:
    """내부 행번호를 제거하고 계약 반환 형식으로 정리한다."""
    for row in rows:
        row.pop("_row", None)
    return {"encoding": base["encoding"], "total_rows": base["total_rows"],
            "rows": rows, "errors": base["errors"] + errors,
            "header_map": base["header_map"]}


def _err(errors: list, row: dict, field: str, message: str) -> None:
    errors.append({"row": row.get("_row", 2), "field": field, "message": message})


def _date_field(row: dict, field: str, errors: list, required: bool = False) -> str | None:
    """날짜 필드를 검증한다. 오류면 None을 반환하고 errors에 기록한다."""
    value = row.get(field, "")
    parsed = _parse_date(value)
    if parsed is None:
        _err(errors, row, field, f"{field} 날짜 형식이 올바르지 않습니다.")
        return None
    if required and not parsed:
        _err(errors, row, field, f"{field} 값이 필요합니다.")
        return None
    return parsed


def _int_value(value, default: int, minimum: int | None = None) -> int:
    num = _parse_number(value)
    if num is None:
        return default
    result = int(num)
    if minimum is not None and result < minimum:
        return default
    return result


_ACCOUNT_ALIASES = {
    "account_code": ["계정코드", "계정id", "고객코드", "code", "account_code", "accountcode"],
    "name": ["고객명", "회사명", "계정명", "고객사", "name", "company", "account", "accountname"],
    "industry": ["업종", "산업", "industry"],
    "segment": ["세그먼트", "고객규모", "규모", "segment"],
    "plan": ["플랜", "요금제", "plan"],
    "mrr": ["mrr", "월구독료", "월매출", "월구독매출"],
    "seats_licensed": ["계약좌석", "라이선스수", "좌석수", "seats", "seats_licensed", "licenses"],
    "csm_owner": ["담당", "담당자", "csm", "csm_owner", "owner"],
    "signup_date": ["가입일", "가입일자", "가입일시", "signup_date", "signup"],
    "contract_start_date": ["계약시작일", "계약일", "contract_start_date", "contract_start"],
    "renewal_date": ["갱신일", "갱신일자", "계약만료일", "renewal_date", "renewal"],
    "status": ["상태", "status"],
    "churned_at": ["해지일", "해지일자", "churn_date", "churned_at"],
}

_USAGE_ALIASES = {
    "account_code": ["계정코드", "고객코드", "account_code", "code"],
    "usage_date": ["사용일", "날짜", "일자", "usage_date", "date"],
    "active_seats": ["활성좌석", "활성인원", "활성사용자", "active_seats", "active"],
    "sessions": ["세션", "세션수", "sessions"],
    "key_actions": ["핵심행동", "주요행동", "핵심액션", "key_actions", "actions"],
    "api_calls": ["api호출", "apicalls", "api_calls"],
}

_INVOICE_ALIASES = {
    "account_code": ["계정코드", "고객코드", "account_code"],
    "invoice_number": ["청구번호", "인보이스번호", "송장번호", "invoice_number", "invoice"],
    "invoice_date": ["청구일", "발행일", "invoice_date"],
    "due_date": ["납기일", "만기일", "due_date", "due"],
    "amount": ["금액", "청구금액", "amount"],
    "status": ["상태", "status"],
    "paid_at": ["결제일", "납부일", "paid_at", "paid"],
    "failure_reason": ["실패사유", "실패이유", "failure_reason"],
    "attempt_count": ["시도횟수", "attempt_count", "attempts"],
}

_TICKET_ALIASES = {
    "account_code": ["계정코드", "고객코드", "account_code", "code"],
    "ticket_number": ["티켓번호", "ticket_number", "ticket"],
    "subject": ["제목", "제목내용", "subject", "title"],
    "category": ["분류", "카테고리", "category"],
    "priority": ["우선순위", "중요도", "priority"],
    "status": ["상태", "status"],
    "opened_at": ["개설일", "오픈일", "opened_at", "opened"],
    "closed_at": ["종료일", "닫힌일", "closed_at", "closed"],
    "csat": ["만족도", "csat", "csat점수"],
}

_MILESTONE_ALIASES = {
    "account_code": ["계정코드", "고객코드", "account_code"],
    "milestone_code": ["마일스톤코드", "단계코드", "milestone_code", "code"],
    "milestone_name": ["마일스톤명", "단계명", "milestone_name", "name"],
    "sequence": ["순서", "sequence", "seq"],
    "target_day": ["목표일", "목표일수", "target_day", "target"],
    "completed_at": ["완료일", "완료일시", "completed_at", "completed"],
}

_USER_ALIASES = {
    "account_code": ["계정코드", "고객코드", "account_code", "code"],
    "name": ["이름", "사용자명", "담당자명", "name"],
    "role": ["역할", "권한", "role"],
    "is_champion": ["챔피언", "챔피언여부", "is_champion", "champion"],
    "joined_at": ["참여일", "가입일", "joined_at", "joined"],
    "left_at": ["이탈일", "퇴사일", "left_at", "left"],
}


def parse_accounts_csv(raw) -> dict:
    """계정 CSV를 파싱한다. name이 필수이고 account_code는 선택이다."""
    base = _read_rows(raw, _ACCOUNT_ALIASES, ["name"])
    rows, errors = [], []
    for row in base["rows"]:
        before = len(errors)
        if not row["name"].strip():
            _err(errors, row, "name", "고객명이 필요합니다.")
        mrr = _parse_number(row["mrr"]) if row["mrr"] else 0.0
        if mrr is None:
            _err(errors, row, "mrr", "mrr 숫자 형식이 올바르지 않습니다.")
            mrr = 0.0
        dates = {}
        for field in ("signup_date", "contract_start_date", "renewal_date", "churned_at"):
            dates[field] = _date_field(row, field, errors)
        if len(errors) > before:
            continue
        status = row["status"].strip().lower()
        rows.append({
            "account_code": row["account_code"], "name": row["name"],
            "industry": row["industry"], "segment": row["segment"],
            "plan": row["plan"], "mrr": max(0.0, float(mrr)),
            "seats_licensed": _int_value(row["seats_licensed"], 1, minimum=1),
            "csm_owner": row["csm_owner"],
            "signup_date": dates["signup_date"] or "",
            "contract_start_date": dates["contract_start_date"] or "",
            "renewal_date": dates["renewal_date"] or "",
            "status": status if status in ("active", "churned") else "active",
            "churned_at": dates["churned_at"] or "",
        })
    return _finish(base, rows, errors)


def parse_usage_csv(raw) -> dict:
    """사용량 CSV를 파싱한다. account_code와 usage_date가 필수다."""
    base = _read_rows(raw, _USAGE_ALIASES, ["account_code", "usage_date"])
    rows, errors = [], []
    for row in base["rows"]:
        before = len(errors)
        if not row["account_code"].strip():
            _err(errors, row, "account_code", "계정코드가 필요합니다.")
        usage_date = _date_field(row, "usage_date", errors, required=True)
        if len(errors) > before:
            continue
        out = {"account_code": row["account_code"], "usage_date": usage_date}
        for field in ("active_seats", "sessions", "key_actions", "api_calls"):
            num = _parse_number(row[field])
            out[field] = max(0, int(num)) if num is not None else 0
        rows.append(out)
    return _finish(base, rows, errors)


def parse_invoices_csv(raw) -> dict:
    """청구 CSV를 파싱한다. account_code, invoice_date, amount가 필수다."""
    base = _read_rows(raw, _INVOICE_ALIASES, ["account_code", "invoice_date", "amount"])
    rows, errors = [], []
    for row in base["rows"]:
        before = len(errors)
        if not row["account_code"].strip():
            _err(errors, row, "account_code", "계정코드가 필요합니다.")
        invoice_date = _date_field(row, "invoice_date", errors, required=True)
        amount = _parse_number(row["amount"])
        if amount is None:
            _err(errors, row, "amount", "금액 숫자 형식이 올바르지 않습니다.")
        elif amount < 0:
            _err(errors, row, "amount", "금액은 음수일 수 없습니다.")
        status = row["status"].strip().lower() or "open"
        if status not in ("paid", "open", "failed", "void"):
            _err(errors, row, "status", "허용되지 않은 청구 상태입니다.")
        due_date = _date_field(row, "due_date", errors)
        paid_at = _date_field(row, "paid_at", errors)
        if len(errors) > before:
            continue
        if not due_date:
            due_date = (date.fromisoformat(invoice_date) + timedelta(days=14)).isoformat()
        rows.append({
            "account_code": row["account_code"],
            "invoice_number": row["invoice_number"],
            "invoice_date": invoice_date, "due_date": due_date,
            "amount": float(amount), "status": status,
            "paid_at": paid_at or "", "failure_reason": row["failure_reason"],
            "attempt_count": _int_value(row["attempt_count"], 0, minimum=0),
        })
    return _finish(base, rows, errors)


def parse_tickets_csv(raw) -> dict:
    """티켓 CSV를 파싱한다. account_code와 opened_at이 필수다."""
    base = _read_rows(raw, _TICKET_ALIASES, ["account_code", "opened_at"])
    rows, errors = [], []
    for row in base["rows"]:
        before = len(errors)
        if not row["account_code"].strip():
            _err(errors, row, "account_code", "계정코드가 필요합니다.")
        opened_at = _date_field(row, "opened_at", errors, required=True)
        closed_at = _date_field(row, "closed_at", errors)
        if len(errors) > before:
            continue
        category = row["category"].strip().lower()
        priority = row["priority"].strip().lower()
        status = row["status"].strip().lower()
        csat = _int_value(row["csat"], 0)
        rows.append({
            "account_code": row["account_code"],
            "ticket_number": row["ticket_number"], "subject": row["subject"],
            "category": category if category in (
                "how_to", "bug", "billing", "feature", "account", "other") else "how_to",
            "priority": priority if priority in (
                "low", "medium", "high", "urgent") else "medium",
            "status": status if status in (
                "open", "pending", "resolved", "closed") else "open",
            "opened_at": opened_at, "closed_at": closed_at or "",
            "csat": csat if 0 <= csat <= 5 else 0,
        })
    return _finish(base, rows, errors)


def parse_milestones_csv(raw) -> dict:
    """마일스톤 CSV를 파싱한다. account_code와 milestone_code가 필수다."""
    base = _read_rows(raw, _MILESTONE_ALIASES, ["account_code", "milestone_code"])
    rows, errors = [], []
    for row in base["rows"]:
        before = len(errors)
        if not row["account_code"].strip():
            _err(errors, row, "account_code", "계정코드가 필요합니다.")
        if not row["milestone_code"].strip():
            _err(errors, row, "milestone_code", "마일스톤코드가 필요합니다.")
        completed_at = _date_field(row, "completed_at", errors)
        if len(errors) > before:
            continue
        target = _parse_number(row["target_day"])
        rows.append({
            "account_code": row["account_code"],
            "milestone_code": row["milestone_code"],
            "milestone_name": row["milestone_name"] or row["milestone_code"],
            "sequence": _int_value(row["sequence"], 1, minimum=1),
            "target_day": int(target) if target is not None and target >= 0 else 7,
            "completed_at": completed_at or "",
        })
    return _finish(base, rows, errors)


def parse_users_csv(raw) -> dict:
    """사용자 CSV를 파싱한다. account_code와 name이 필수다."""
    base = _read_rows(raw, _USER_ALIASES, ["account_code", "name"])
    rows, errors = [], []
    champion_values = {"1", "y", "yes", "true", "예", "챔피언"}
    for row in base["rows"]:
        before = len(errors)
        if not row["account_code"].strip():
            _err(errors, row, "account_code", "계정코드가 필요합니다.")
        if not row["name"].strip():
            _err(errors, row, "name", "이름이 필요합니다.")
        joined_at = _date_field(row, "joined_at", errors)
        left_at = _date_field(row, "left_at", errors)
        if len(errors) > before:
            continue
        role = row["role"].strip().lower()
        rows.append({
            "account_code": row["account_code"], "name": row["name"],
            "role": role if role in ("owner", "admin", "member") else "member",
            "is_champion": 1 if row["is_champion"].strip().lower() in champion_values else 0,
            "joined_at": joined_at or "", "left_at": left_at or "",
        })
    return _finish(base, rows, errors)
