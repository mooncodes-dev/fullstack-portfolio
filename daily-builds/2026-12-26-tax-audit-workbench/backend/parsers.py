"""Multi-source CSV / XLSX parsing and normalization.

Supports three evidence sources used in Korean bookkeeping practice:
  * card    — 법인카드 승인 명세
  * bank    — 통장 입출금 내역
  * invoice — 매입 세금계산서 / 영수증 / 현금영수증

Handles UTF-8(BOM) / CP949 / EUC-KR encodings, comma/tab/semicolon
delimiters, Korean header variants, thousands separators, negative amount
notations and several date formats. Everything is deterministic and runs
locally with the Python standard library (openpyxl is optional for .xlsx).
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
import unicodedata
from datetime import date, datetime, timedelta

SOURCES = ("card", "bank", "invoice")
SOURCE_LABELS = {"card": "법인카드", "bank": "통장", "invoice": "증빙(세금계산서·영수증)"}

# Standard field -> ordered Korean header aliases per source.
FIELD_ALIASES = {
    "card": [
        ("date", ["거래일자", "승인일자", "승인일", "사용일자", "사용일", "이용일자", "이용일", "거래일", "거래일시", "승인일시", "사용일시", "일자", "날짜", "매입일자"]),
        ("time", ["승인시간", "승인시각", "사용시간", "이용시간", "거래시간", "거래시각", "시간", "시각"]),
        ("merchant", ["가맹점명", "가맹점", "이용가맹점", "사용처", "상호", "상호명", "거래처명", "거래처"]),
        ("biz_no", ["가맹점사업자번호", "사업자번호", "사업자등록번호", "가맹점사업자등록번호", "사업자no"]),
        ("amount", ["승인금액", "사용금액", "이용금액", "결제금액", "청구금액", "거래금액", "금액"]),
        ("supply", ["공급가액", "공급가", "공급금액", "과세공급가액"]),
        ("vat", ["부가세", "부가가치세", "세액", "부가세액", "vat"]),
        ("card_no", ["카드번호", "카드no", "카드"]),
        ("approval_no", ["승인번호", "승인no", "승인번호"]),
        ("evidence_no", ["증빙번호", "전표번호", "거래번호", "문서번호"]),
        ("type", ["승인구분", "취소구분", "거래구분", "구분", "유형"]),
        ("memo", ["이용내역", "내역", "비고", "메모", "적요", "품목명"]),
    ],
    "bank": [
        ("date", ["거래일자", "거래일", "거래일시", "일자", "날짜", "적용일", "기준일"]),
        ("time", ["거래시간", "거래시각", "시간", "시각"]),
        ("merchant", ["거래처명", "거래처", "입금처", "상대예금주", "예금주", "수취인", "받는분", "내용", "적요"]),
        ("memo", ["적요", "기재내용", "통장표시", "비고", "메모", "거래구분"]),
        ("withdrawal", ["출금액", "출금", "지출", "출금금액", "인출금액", "지급액"]),
        ("deposit", ["입금액", "입금", "수입", "입금금액", "입금처리"]),
        ("amount", ["거래금액", "거래액", "금액", "발생금액"]),
        ("balance", ["거래후잔액", "잔액", "잔고"]),
        ("biz_no", ["상대사업자번호", "사업자번호", "사업자등록번호", "거래처사업자번호"]),
        ("evidence_no", ["거래번호", "거래일련번호", "거래일련", "증빙번호"]),
        ("type", ["입출금구분", "거래구분", "구분", "유형", "입출금"]),
        ("card_no", []),
    ],
    "invoice": [
        ("date", ["작성일자", "작성일", "거래일자", "거래일", "발급일자", "발급일", "승인일자", "일자", "날짜"]),
        ("time", ["발급시간", "승인시간", "거래시간", "시간", "시각"]),
        ("merchant", ["공급자상호", "상호", "상호명", "공급자", "판매자", "거래처명", "거래처", "가맹점명", "가맹점"]),
        ("biz_no", ["공급자등록번호", "사업자등록번호", "사업자번호", "공급자사업자번호", "사업자번호"]),
        ("amount", ["합계금액", "총액", "합계", "거래금액", "금액", "승인금액", "결제금액"]),
        ("supply", ["공급가액", "공급가", "공급가합계", "공급금액", "과세가액"]),
        ("vat", ["세액", "부가세", "부가가치세", "부가세액", "vat"]),
        ("evidence_no", ["문서번호", "세금계산서번호", "영수증번호", "증빙번호", "계산서번호", "발급번호", "관리번호", "승인번호"]),
        ("evidence_type", ["증빙종류", "계산서종류", "증빙구분", "증빙유형", "종류"]),
        ("type", ["구분", "유형", "매입매출구분"]),
        ("memo", ["품목명", "품명", "비고", "메모", "내역", "적요", "설명"]),
    ],
}

REQUIRED_FIELDS = {
    "card": ["date", "merchant", "amount"],
    "bank": ["date", "merchant"],
    "invoice": ["date", "merchant", "amount"],
}

ENCODINGS = ("utf-8-sig", "utf-8", "cp949", "euc-kr")

# Excel serial date epoch (1900 date system).
_EXCEL_EPOCH = date(1899, 12, 30)

_HEADER_NOISE = re.compile(r"[\s_\-./()\[\]{}:]")
_BUSINESS_SUFFIX = re.compile(r"(주식회사|유한회사|㈜|\(주\)|\(유\)|주식회사)")
_DATE_RE = re.compile(r"(\d{4})\s*[-./년]\s*(\d{1,2})\s*[-./월]\s*(\d{1,2})\s*일?")
_COMPACT_DATE_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_US_DATE_RE = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})")
_TIME_IN_DATE_RE = re.compile(r"(?:T|\s)(\d{1,2}):(\d{2})(?::\d{2})?")
_TIME_RE = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?$")


class ParseError(ValueError):
    """Raised when an uploaded file cannot be parsed at all."""


def nfkc(value) -> str:
    if value is None:
        return ""
    return unicodedata.normalize("NFKC", str(value))


def clean_text(value, max_len: int = 200) -> str:
    text = nfkc(value).replace("\x00", "")
    text = re.sub(r"[\r\n\t]+", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text[:max_len]


def normalize_header(value) -> str:
    return _HEADER_NOISE.sub("", nfkc(value).strip().lower())


def detect_encoding(raw: bytes) -> str:
    """Return the first encoding that decodes the bytes without error."""
    if raw.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"
    for enc in ("utf-8", "cp949", "euc-kr"):
        try:
            text = raw.decode(enc)
        except UnicodeDecodeError:
            continue
        if "\ufffd" not in text:
            return enc
    # Fall back to latin-1 so callers get a readable error rather than a crash.
    return "latin-1"


def detect_delimiter(text: str) -> str:
    sample = "\n".join([ln for ln in text.splitlines() if ln.strip()][:5])
    try:
        dialect = csv.Sniffer().sniff(sample, delimiters=",\t;|")
        return dialect.delimiter
    except csv.Error:
        counts = {d: sample.count(d) for d in (",", "\t", ";", "|")}
        best = max(counts, key=counts.get)
        return best if counts[best] > 0 else ","


def parse_amount(value):
    """Parse a Korean amount cell to a signed int. Returns None for blanks."""
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError("금액 형식 오류")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if value != value:  # NaN
            return None
        return int(round(value))
    text = nfkc(value).strip()
    if text in ("", "-", "—", "N/A", "null"):
        return None
    negative = False
    if text.startswith("(") and text.endswith(")"):
        negative = True
        text = text[1:-1]
    if text.endswith("-"):
        negative = True
        text = text[:-1]
    text = text.replace("₩", "").replace("원", "").replace("KRW", "").replace("krw", "")
    text = text.replace(",", "").replace(" ", "")
    if text.startswith("-"):
        negative = True
        text = text[1:]
    if text.startswith("+"):
        text = text[1:]
    text = text.replace("_", "")
    if text == "":
        return None
    if not re.fullmatch(r"\d+(\.\d+)?", text):
        raise ValueError(f"금액 형식 오류: {value!r}")
    if "." in text:
        num = float(text)
        amount = int(round(num))
    else:
        amount = int(text)
    return -amount if negative else amount


def parse_time(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and 0 <= value < 1:
        total_minutes = int(round(value * 24 * 60))
        if total_minutes >= 24 * 60:
            total_minutes = 0
        return f"{total_minutes // 60:02d}:{total_minutes % 60:02d}"
    if isinstance(value, datetime):
        return value.strftime("%H:%M")
    text = nfkc(value).strip()
    if not text:
        return ""
    m = _TIME_RE.match(text)
    if m:
        hh, mm = int(m.group(1)), int(m.group(2))
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return f"{hh:02d}:{mm:02d}"
        return ""
    if re.fullmatch(r"\d{3,4}", text):
        digits = text.zfill(4)
        hh, mm = int(digits[:2]), int(digits[2:])
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            return f"{hh:02d}:{mm:02d}"
    return ""


def parse_date(value):
    """Parse common date representations.

    Returns (iso_date 'YYYY-MM-DD', 'HH:MM' or '').
    Raises ValueError when the cell is not a recognizable date.
    """
    if value is None:
        raise ValueError("빈 날짜")
    if isinstance(value, datetime):
        return value.date().isoformat(), value.strftime("%H:%M")
    if isinstance(value, date):
        return value.isoformat(), ""
    if isinstance(value, bool):
        raise ValueError("날짜 형식 오류")
    if isinstance(value, int) or isinstance(value, float):
        num = float(value)
        # Excel serial number (e.g. 46300 -> 2026-10-16)
        if 20000 <= num <= 80000:
            d = _EXCEL_EPOCH + timedelta(days=int(num))
            frac = num - int(num)
            t = ""
            if frac > 0:
                minutes = int(round(frac * 24 * 60))
                t = f"{(minutes // 60) % 24:02d}:{minutes % 60:02d}"
            return d.isoformat(), t
        raise ValueError(f"날짜 형식 오류: {value!r}")
    text = nfkc(value).strip()
    if not text:
        raise ValueError("빈 날짜")

    time_part = ""
    tm = _TIME_IN_DATE_RE.search(text)
    if tm:
        hh, mm = int(tm.group(1)), int(tm.group(2))
        if 0 <= hh <= 23 and 0 <= mm <= 59:
            time_part = f"{hh:02d}:{mm:02d}"

    m = _DATE_RE.search(text)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return date(y, mo, d).isoformat(), time_part

    compact = text.split(" ")[0]
    m = _COMPACT_DATE_RE.match(compact)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3))).isoformat(), time_part

    m = _US_DATE_RE.match(text)
    if m:
        mo, d, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        return date(y, mo, d).isoformat(), time_part

    if re.fullmatch(r"\d{5}(\.\d+)?", text):
        num = float(text)
        if 20000 <= num <= 80000:
            return parse_date(num)

    raise ValueError(f"날짜 형식 오류: {value!r}")


def normalize_biz_no(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    digits = re.sub(r"\D", "", nfkc(value))
    if len(digits) == 10:
        return f"{digits[:3]}-{digits[3:5]}-{digits[5:]}"
    return digits[:20]


def normalize_identifier(value) -> str:
    """Approval/evidence numbers — keep leading zeros as text."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    text = clean_text(value, 60)
    return text


def normalize_merchant(value) -> str:
    text = clean_text(value, 120)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" -_*")


def merchant_key(value) -> str:
    """Normalized comparison key for merchant names."""
    text = normalize_merchant(value).lower()
    text = _BUSINESS_SUFFIX.sub("", text)
    text = re.sub(r"[^0-9a-z가-힣]", "", text)
    return text


def dice_coefficient(a: str, b: str) -> float:
    """Character bigram Dice similarity in [0, 1]."""
    if not a or not b:
        return 0.0
    if a == b:
        return 1.0
    if len(a) < 2 or len(b) < 2:
        return 1.0 if a in b or b in a else 0.0
    bigrams_a = {a[i : i + 2] for i in range(len(a) - 1)}
    bigrams_b = {b[i : i + 2] for i in range(len(b) - 1)}
    inter = len(bigrams_a & bigrams_b)
    return (2.0 * inter) / (len(bigrams_a) + len(bigrams_b))


def merchant_similarity(a_key: str, b_key: str) -> float:
    if not a_key or not b_key:
        return 0.0
    if a_key == b_key:
        return 1.0
    if len(a_key) >= 3 and len(b_key) >= 3 and (a_key in b_key or b_key in a_key):
        return 0.8
    return round(dice_coefficient(a_key, b_key), 3)


def _map_headers(headers: list[str], source: str) -> tuple[dict, list[str]]:
    """Map standard fields to column indices for a source."""
    specs = FIELD_ALIASES[source]
    norm_headers = [normalize_header(h) for h in headers]
    used = set()
    mapping: dict[str, int] = {}
    for field, aliases in specs:
        for alias in aliases:
            na = normalize_header(alias)
            for idx, header in enumerate(norm_headers):
                if idx in used or not header:
                    continue
                if header == na:
                    mapping[field] = idx
                    used.add(idx)
                    break
            if field in mapping:
                break
    unmapped = [clean_text(headers[i], 60) for i in range(len(headers)) if i not in used and clean_text(headers[i], 60)]
    return mapping, unmapped


def _cell(row: list, idx) -> str:
    if idx is None or idx >= len(row):
        return ""
    value = row[idx]
    if value is None:
        return ""
    return value.strip() if isinstance(value, str) else value


def _row_to_txn(row: list, mapping: dict, source: str, file_name: str, row_no: int, package_hash: str) -> dict:
    def get(field):
        return _cell(row, mapping.get(field))

    raw_date = get("date")
    iso_date, time_from_date = parse_date(raw_date)
    txn_time = parse_time(get("time")) or time_from_date

    merchant = normalize_merchant(get("merchant"))
    if not merchant:
        raise ValueError("거래처(가맹점)명 없음")

    direction = "out"
    type_text = clean_text(get("type"), 40)
    type_is_cancel = "취소" in type_text
    type_is_deposit = any(tok in type_text for tok in ("입금", "수입", "매출"))

    supply = parse_amount(get("supply")) if "supply" in mapping else None
    vat = parse_amount(get("vat")) if "vat" in mapping else None

    if source == "bank":
        withdrawal = parse_amount(get("withdrawal")) if "withdrawal" in mapping else None
        deposit = parse_amount(get("deposit")) if "deposit" in mapping else None
        if withdrawal is not None and withdrawal != 0:
            amount = abs(withdrawal)
            direction = "out"
        elif deposit is not None and deposit != 0:
            amount = abs(deposit)
            direction = "in"
        else:
            amount = parse_amount(get("amount"))
            if amount is None:
                raise ValueError("금액 없음")
            if amount < 0 or type_is_deposit:
                direction = "in"
                amount = abs(amount)
            else:
                direction = "out"
    else:
        amount = parse_amount(get("amount"))
        if amount is None:
            raise ValueError("금액 없음")
        if type_is_cancel and amount > 0:
            amount = -amount
        if type_is_deposit and amount > 0 and source == "invoice":
            # 매출 세금계산서 rows are tracked but excluded from expense analysis.
            direction = "in"
        elif amount < 0:
            direction = "out"  # cancellation/reversal of an expense

    biz_no = normalize_biz_no(get("biz_no"))
    approval_no = normalize_identifier(get("approval_no"))
    evidence_no = normalize_identifier(get("evidence_no"))
    evidence_type = clean_text(get("evidence_type"), 30)
    card_no = clean_text(get("card_no"), 30)
    memo = clean_text(get("memo"), 200)

    raw_export = {}
    for field, idx in mapping.items():
        raw_export[field] = clean_text(_cell(row, idx), 120)

    base = "|".join(
        [source, iso_date, txn_time, merchant_key(merchant), str(amount), approval_no, evidence_no]
    )
    txn_id = "T-" + hashlib.sha1(base.encode("utf-8")).hexdigest()[:12].upper()

    return {
        "id": txn_id,
        "source": source,
        "direction": direction,
        "txn_date": iso_date,
        "txn_time": txn_time,
        "merchant": merchant,
        "merchant_key": merchant_key(merchant),
        "biz_no": biz_no,
        "amount": int(amount),
        "supply_amount": supply,
        "vat_amount": vat,
        "card_no": card_no,
        "approval_no": approval_no,
        "evidence_no": evidence_no,
        "evidence_type": evidence_type,
        "memo": memo,
        "raw": raw_export,
        "file_name": file_name,
        "file_hash": package_hash,
        "row_no": row_no,
        "base_id": txn_id,
    }


def _read_csv_rows(text: str) -> list[list]:
    delimiter = detect_delimiter(text)
    lines = [ln for ln in text.splitlines() if ln.strip() and not ln.lstrip().startswith("#")]
    reader = csv.reader(io.StringIO("\n".join(lines)), delimiter=delimiter)
    return [row for row in reader if any(str(c).strip() for c in row)]


def _read_xlsx_rows(raw: bytes) -> list[list]:
    try:
        from openpyxl import load_workbook  # type: ignore
    except Exception as exc:  # pragma: no cover
        raise ParseError("XLSX를 읽으려면 openpyxl 패키지가 필요합니다. CSV로 내보내어 업로드해 주세요.") from exc
    wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    ws = wb.active
    rows = []
    for row in ws.iter_rows(values_only=True):
        if row is None:
            continue
        values = list(row)
        if any(v is not None and str(v).strip() != "" for v in values):
            rows.append(values)
    wb.close()
    return rows


def parse_rows(rows: list[list], source: str, filename: str = "") -> dict:
    """Parse already-loaded table rows for a source."""
    if source not in SOURCES:
        raise ParseError(f"지원하지 않는 출처 유형: {source}")
    if not rows:
        raise ParseError("파일이 비어 있습니다.")
    headers = [clean_text(h, 60) for h in rows[0]]
    mapping, unmapped = _map_headers(headers, source)
    missing = [f for f in REQUIRED_FIELDS[source] if f not in mapping]
    if source == "bank" and "amount" not in mapping and "withdrawal" not in mapping and "deposit" not in mapping:
        missing.append("amount(출금액/입금액)")
    if missing:
        raise ParseError(
            "필수 열을 찾지 못했습니다: " + ", ".join(missing) + f" (인식된 헤더: {', '.join(h for h in headers if h)})"
        )

    package_hash = hashlib.sha256(
        ("\n".join(",".join(str(c) for c in r) for r in rows)).encode("utf-8", errors="ignore")
    ).hexdigest()[:12]

    transactions: list[dict] = []
    warnings: list[str] = []
    skipped = 0
    id_counts: dict[str, int] = {}
    for i, row in enumerate(rows[1:], start=2):
        try:
            txn = _row_to_txn(row, mapping, source, filename, i, package_hash)
        except (ValueError, TypeError) as exc:
            skipped += 1
            if len(warnings) < 30:
                warnings.append(f"{i}행 건너뜀: {exc}")
            continue
        base_id = txn.pop("base_id")
        id_counts[base_id] = id_counts.get(base_id, 0) + 1
        txn["id"] = base_id if id_counts[base_id] == 1 else f"{base_id}-{id_counts[base_id]}"
        transactions.append(txn)

    return {
        "transactions": transactions,
        "report": {
            "source": source,
            "file": filename,
            "total_rows": max(0, len(rows) - 1),
            "parsed": len(transactions),
            "skipped": skipped,
            "warnings": warnings,
            "detected_fields": sorted(mapping.keys()),
            "unmapped_headers": unmapped,
            "headers": headers,
        },
    }


def parse_text(text: str, source: str, filename: str = "upload.csv") -> dict:
    rows = _read_csv_rows(text)
    return parse_rows(rows, source, filename)


def parse_bytes(raw: bytes, source: str, filename: str = "upload.csv") -> dict:
    """Parse raw file bytes (CSV or XLSX) into normalized transactions."""
    if not raw:
        raise ParseError("빈 파일입니다.")
    lower = (filename or "").lower()
    if lower.endswith(".xlsx") or raw[:2] == b"PK":
        rows = _read_xlsx_rows(raw)
        result = parse_rows(rows, source, filename)
        result["report"]["encoding"] = "xlsx"
        result["report"]["delimiter"] = ""
        return result
    encoding = detect_encoding(raw)
    text = raw.decode(encoding, errors="replace")
    delimiter = detect_delimiter(text)
    rows = _read_csv_rows(text)
    result = parse_rows(rows, source, filename)
    result["report"]["encoding"] = encoding
    result["report"]["delimiter"] = delimiter
    return result
