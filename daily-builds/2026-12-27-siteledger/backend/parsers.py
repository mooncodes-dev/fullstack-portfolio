"""SiteLedger 안전 CSV 가져오기 파서.

표준 라이브러리만 사용하며, CSV 셀 값을 실행하거나 HTML로 변환하지 않는다.
"""

import csv
import io
import math
import re
import unicodedata
from typing import Any

MAX_BYTES = 5_000_000
MAX_ROWS = 5000
MAX_CELL_LEN = 500
ERROR_ROW_LIMIT = 25

_NUMBER_STRIP_RE = re.compile(r"[,\s₩원]")
_HEADER_STRIP_RE = re.compile(r"[\s\-_.]+")

_BOM_FIELDS = [
    "zone", "trade", "code", "name", "spec", "unit", "calc_type",
    "length_mm", "width_mm", "height_mm", "count", "manual_qty",
    "waste_rate", "unit_price", "note",
]
_UNIT_PRICE_FIELDS = [
    "code", "name", "trade", "unit", "material_cost", "labor_cost",
    "equipment_cost", "expense_cost", "overhead_rate", "profit_rate", "note",
]

_SYNONYMS: dict[str, dict[str, list[str]]] = {
    "bom": {
        "zone": ["구역", "zone"],
        "trade": ["공종", "trade"],
        "code": ["품목코드", "코드", "code"],
        "name": ["품명", "품목명", "name"],
        "spec": ["규격", "spec"],
        "unit": ["단위", "unit"],
        "calc_type": ["산출식", "계산식", "calc_type"],
        "length_mm": ["가로", "길이", "length_mm"],
        "width_mm": ["세로", "폭", "width_mm"],
        "height_mm": ["높이", "height_mm"],
        "count": ["개수", "수량", "count"],
        "manual_qty": ["수동수량", "manual_qty"],
        "waste_rate": ["할증률", "할증", "waste_rate"],
        "unit_price": ["단가", "unit_price"],
        "note": ["비고", "note"],
    },
    "unit_prices": {
        "code": ["품목코드", "코드", "code"],
        "name": ["품명", "품목명", "name"],
        "trade": ["공종", "trade"],
        "unit": ["단위", "unit"],
        "material_cost": ["재료비", "material_cost"],
        "labor_cost": ["노무비", "labor_cost"],
        "equipment_cost": ["장비비", "장비", "equipment_cost"],
        "expense_cost": ["경비", "expense_cost"],
        "overhead_rate": ["일반관리비율", "일반관리비", "overhead_rate"],
        "profit_rate": ["이윤율", "이윤", "profit_rate"],
        "note": ["비고", "note"],
    },
}

_CALC_TYPES = {
    "면적": "area", "area": "area",
    "길이": "length", "length": "length",
    "부피": "volume", "volume": "volume",
    "개수": "count", "count": "count",
    "수동": "manual", "manual": "manual",
}


def _clean_controls(text: str) -> tuple[str, list[str]]:
    """NUL과 허용 외 제어문자를 제거하고 경고를 반환한다."""
    kept: list[str] = []
    removed = 0
    for ch in text:
        if ch in ("\t", "\n", "\r"):
            kept.append(ch)
        elif unicodedata.category(ch) == "Cc":
            removed += 1
        else:
            kept.append(ch)
    warnings = [f"제어문자 {removed}개를 제거했습니다"] if removed else []
    return "".join(kept), warnings


def safe_decode(raw: bytes | str) -> tuple[str, str, list[str]]:
    """bytes 또는 str을 안전하게 디코딩해 (텍스트, 인코딩, 경고)를 반환한다."""
    if isinstance(raw, str):
        text, warnings = _clean_controls(raw.lstrip("\ufeff"))
        return text.replace("\r\n", "\n").replace("\r", "\n"), "utf-8", warnings
    if not isinstance(raw, (bytes, bytearray)):
        raise TypeError("raw는 bytes 또는 str이어야 합니다")
    data = bytes(raw)
    attempts: list[str] = []
    if data.startswith((b"\xff\xfe", b"\xfe\xff")):
        attempts.append("utf-16")
    if data.startswith(b"\xef\xbb\xbf"):
        attempts.append("utf-8-sig")
    attempts.extend(["utf-8-sig", "utf-8", "cp949", "euc-kr"])
    seen: set[str] = set()
    for encoding in attempts:
        if encoding in seen:
            continue
        seen.add(encoding)
        try:
            text = data.decode(encoding, errors="strict")
        except (UnicodeDecodeError, LookupError):
            continue
        text, warnings = _clean_controls(text.lstrip("\ufeff"))
        return text.replace("\r\n", "\n").replace("\r", "\n"), encoding, warnings
    text = data.decode("latin-1")
    text, warnings = _clean_controls(text.lstrip("\ufeff"))
    warnings.append("encoding_fallback_latin1")
    return text.replace("\r\n", "\n").replace("\r", "\n"), "latin-1", warnings


def detect_delimiter(text: str) -> str:
    """첫 5개 비어 있지 않은 줄의 열 수 일관성으로 구분자를 감지한다."""
    if not isinstance(text, str) or not text.strip():
        return ","
    lines = [line for line in text.splitlines() if line.strip()][:5]
    if not lines:
        return ","
    best = ","
    best_score: tuple[int, int, int] | None = None
    priority = {",": 3, "\t": 2, ";": 1}
    for delimiter in (",", ";", "\t"):
        try:
            counts = [len(next(csv.reader(io.StringIO(line), delimiter=delimiter))) for line in lines]
        except csv.Error:
            continue
        if max(counts) <= 1:
            continue
        mode = max(set(counts), key=counts.count)
        score = (counts.count(mode), mode, priority[delimiter])
        if best_score is None or score > best_score:
            best_score = score
            best = delimiter
    return best


def normalize_header(h: str) -> str:
    """헤더를 NFKC·소문자화하고 공백·하이픈·언더스코어·점을 제거한다."""
    return _HEADER_STRIP_RE.sub("", unicodedata.normalize("NFKC", str(h)).strip().lower())


def _synonym_map(kind: str) -> dict[str, str]:
    """정규화된 동의어에서 정규 필드로의 매핑을 만든다."""
    if kind not in _SYNONYMS:
        raise ValueError('kind는 "bom" 또는 "unit_prices"여야 합니다')
    result: dict[str, str] = {}
    for canonical, synonyms in _SYNONYMS[kind].items():
        result[normalize_header(canonical)] = canonical
        for synonym in synonyms:
            result[normalize_header(synonym)] = canonical
    return result


def map_headers(headers: list[str], kind: str) -> dict[str, str]:
    """원본 헤더 목록을 canonical -> 원본 헤더 dict로 매핑한다."""
    synonyms = _synonym_map(kind)
    mapped: dict[str, str] = {}
    for header in headers:
        canonical = synonyms.get(normalize_header(header))
        if canonical is not None and canonical not in mapped:
            mapped[canonical] = header
    return mapped


def parse_number(value: Any, default: Any = None) -> float | int | None:
    """쉼표·원화 기호·공백을 제거해 숫자로 변환한다."""
    if value is None:
        return default
    if isinstance(value, bool):
        raise ValueError("숫자로 변환할 수 없습니다")
    if isinstance(value, (int, float)):
        number = float(value)
    else:
        text = _NUMBER_STRIP_RE.sub("", str(value).strip())
        if not text:
            return default
        try:
            number = float(text)
        except ValueError:
            raise ValueError(f"숫자로 변환할 수 없습니다: {value!r}") from None
    if not math.isfinite(number):
        raise ValueError(f"숫자로 변환할 수 없습니다: {value!r}")
    return int(number) if number.is_integer() else number


def parse_rate(value: Any, default: float | None = None) -> float | None:
    """퍼센트 또는 비율 표기를 0~1 비율로 변환한다."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return default
    is_percent = isinstance(value, str) and value.strip().endswith("%")
    text = str(value).strip()[:-1] if is_percent else value
    number = parse_number(text)
    if number is None:
        return default
    rate = float(number)
    if rate < 0 or rate > 100:
        raise ValueError("비율은 0~100% 범위여야 합니다")
    if is_percent or rate > 1:
        rate /= 100
    if rate > 1:
        raise ValueError("비율은 0~100% 범위여야 합니다")
    return rate


def _result(kind: str, encoding: str, delimiter: str) -> dict[str, Any]:
    """빈 파싱 결과 골격을 만든다."""
    return {
        "kind": kind, "encoding": encoding, "delimiter": delimiter,
        "total_rows": 0, "valid_rows": 0, "skipped_rows": 0,
        "rows": [], "errors": [], "warnings": [], "headers": {},
        "missing_headers": [],
    }


def _add_error(result: dict[str, Any], row: int, field: str | None, message: str) -> None:
    """오류 상한을 적용해 오류를 누적한다."""
    if len(result["errors"]) < ERROR_ROW_LIMIT:
        result["errors"].append({"row": row, "field": field, "message": message})
    else:
        result["_omitted_errors"] = result.get("_omitted_errors", 0) + 1


def _finish(result: dict[str, Any]) -> dict[str, Any]:
    """생략 오류 경고와 행 수 집계를 확정한다."""
    omitted = result.pop("_omitted_errors", 0)
    if omitted:
        result["warnings"].append(f"추가 오류 {omitted}건 생략")
    result["valid_rows"] = len(result["rows"])
    result["skipped_rows"] = result["total_rows"] - result["valid_rows"]
    return result


def _required_missing(headers: dict[str, str], kind: str) -> list[str]:
    """필수 헤더 누락 목록을 반환한다."""
    missing: list[str] = []
    if "name" not in headers and "code" not in headers:
        missing.extend(["name", "code"])
    if "unit" not in headers:
        missing.append("unit")
    if kind == "bom" and "calc_type" not in headers:
        missing.append("calc_type")
    return missing


def _int_cost(value: str, field: str) -> int:
    """비용·단가 셀을 0 이상 정수로 변환한다."""
    number = parse_number(value, 0)
    if number is None or float(number) != int(number):
        raise ValueError(f"{field}는 정수여야 합니다")
    if number < 0:
        raise ValueError(f"{field}는 0 이상이어야 합니다")
    return int(number)


def _validate_bom(raw: dict[str, str]) -> dict[str, Any]:
    """BOM 행을 정규화·검증한다. 오류 시 (field, message) ValueError를 던진다."""
    row: dict[str, Any] = {field: "" for field in _BOM_FIELDS}
    for field in ("zone", "trade", "code", "name", "spec", "unit", "note"):
        row[field] = raw.get(field, "").strip()
    if not row["name"] and not row["code"]:
        raise _RowError("name", "품명(name) 또는 품목코드(code) 중 하나가 필요합니다")
    if not row["unit"]:
        raise _RowError("unit", "단위(unit)가 필요합니다")
    calc_raw = raw.get("calc_type", "").strip().lower()
    if calc_raw not in _CALC_TYPES:
        raise _RowError("calc_type", "산출식(calc_type) 미기재 또는 미인식")
    row["calc_type"] = _CALC_TYPES[calc_raw]
    for field in ("length_mm", "width_mm", "height_mm", "manual_qty"):
        try:
            row[field] = parse_number(raw.get(field, ""), None)
        except ValueError:
            raise _RowError(field, f"{field} 숫자로 변환할 수 없습니다") from None
        if row[field] is not None and abs(row[field]) > 1e9:
            raise _RowError(field, f"{field}는 1e9 이하여야 합니다")
    try:
        row["count"] = parse_number(raw.get("count", ""), 1)
    except ValueError:
        raise _RowError("count", "count 숫자로 변환할 수 없습니다") from None
    if row["count"] is not None and abs(row["count"]) > 1e9:
        raise _RowError("count", "count는 1e9 이하여야 합니다")
    try:
        row["waste_rate"] = parse_rate(raw.get("waste_rate", ""), 0.05)
    except ValueError:
        raise _RowError("waste_rate", "할증률은 0~100% 범위여야 함") from None
    try:
        row["unit_price"] = _int_cost(raw.get("unit_price", ""), "unit_price")
    except ValueError as exc:
        raise _RowError("unit_price", str(exc)) from None
    checks = {
        "area": [("length_mm", "가로"), ("width_mm", "세로")],
        "length": [("length_mm", "가로")],
        "volume": [("length_mm", "가로"), ("width_mm", "세로"), ("height_mm", "높이")],
        "count": [("count", "개수")],
        "manual": [("manual_qty", "수동수량")],
    }
    for field, label in checks[row["calc_type"]]:
        if row[field] is None or row[field] <= 0:
            raise _RowError(field, f"{row['calc_type']} 산출에는 {label}({field})>0 필요")
    return row


def _validate_unit_prices(raw: dict[str, str]) -> dict[str, Any]:
    """일위대가 행을 정규화·검증한다."""
    row: dict[str, Any] = {field: "" for field in _UNIT_PRICE_FIELDS}
    for field in ("code", "name", "trade", "unit", "note"):
        row[field] = raw.get(field, "").strip()
    if not row["code"] and not row["name"]:
        raise _RowError("code", "품목코드(code) 또는 품명(name) 중 하나가 필요합니다")
    if not row["unit"]:
        raise _RowError("unit", "단위(unit)가 필요합니다")
    for field in ("material_cost", "labor_cost", "equipment_cost", "expense_cost"):
        try:
            row[field] = _int_cost(raw.get(field, ""), field)
        except ValueError as exc:
            raise _RowError(field, str(exc)) from None
    for field in ("overhead_rate", "profit_rate"):
        try:
            row[field] = parse_rate(raw.get(field, ""), None)
        except ValueError:
            raise _RowError(field, f"{field}는 0~100% 범위여야 합니다") from None
    return row


class _RowError(ValueError):
    """행 오류의 필드와 메시지를 함께 전달한다."""

    def __init__(self, field: str | None, message: str) -> None:
        super().__init__(message)
        self.field = field
        self.message = message


def parse_csv(raw: bytes | str, kind: str) -> dict:
    """CSV를 안전하게 파싱해 정규화된 행·오류·경고를 반환한다."""
    if kind not in ("bom", "unit_prices"):
        raise ValueError('kind는 "bom" 또는 "unit_prices"여야 합니다')
    if not isinstance(raw, (bytes, bytearray, str)):
        raise TypeError("raw는 bytes 또는 str이어야 합니다")
    size = len(raw.encode("utf-8")) if isinstance(raw, str) else len(raw)
    if size > MAX_BYTES:
        result = _result(kind, "utf-8", ",")
        result["errors"] = [{"row": 0, "field": "file", "message": "파일이 5MB를 초과합니다"}]
        return _finish(result)

    text, encoding, warnings = safe_decode(raw)
    delimiter = detect_delimiter(text)
    result = _result(kind, encoding, delimiter)
    result["warnings"].extend(warnings)
    try:
        records = list(csv.reader(io.StringIO(text, newline=""), delimiter=delimiter))
    except csv.Error as exc:
        _add_error(result, 0, None, f"CSV 파싱 오류: {exc}")
        return _finish(result)
    if not records or not any(cell.strip() for cell in records[0]):
        result["missing_headers"] = _required_missing({}, kind)
        _add_error(result, 1, None, "헤더가 없습니다")
        return _finish(result)

    headers_raw = records[0]
    synonyms = _synonym_map(kind)
    index_by_field: dict[str, int] = {}
    extra_count = 0
    for idx, header in enumerate(headers_raw):
        canonical = synonyms.get(normalize_header(header))
        if canonical is None:
            extra_count += 1
            continue
        if canonical in index_by_field:
            result["warnings"].append(f"중복 헤더 '{header}'({canonical})는 무시했습니다")
            continue
        index_by_field[canonical] = idx
        result["headers"][canonical] = header

    data_records = records[1:]
    result["total_rows"] = len(data_records)
    result["missing_headers"] = _required_missing(result["headers"], kind)
    if result["missing_headers"]:
        _add_error(result, 1, None, "필수 헤더 누락: " + ", ".join(result["missing_headers"]))
        return _finish(result)
    if len(data_records) > MAX_ROWS:
        result["warnings"].append(f"최대 {MAX_ROWS}행을 초과한 {len(data_records) - MAX_ROWS}행을 건너뛰었습니다")

    for offset, record in enumerate(data_records[:MAX_ROWS]):
        row_no = offset + 2
        if not any(cell.strip() for cell in record):
            continue
        raw_row: dict[str, str] = {}
        too_long: str | None = None
        for field, idx in index_by_field.items():
            value = record[idx] if idx < len(record) else ""
            if len(value) > MAX_CELL_LEN:
                too_long = field
                break
            raw_row[field] = value
        if too_long is None and any(len(cell) > MAX_CELL_LEN for cell in record):
            too_long = ""
        if too_long is not None:
            _add_error(result, row_no, too_long or None, f"셀이 {MAX_CELL_LEN}자를 초과합니다")
            continue
        try:
            row = _validate_bom(raw_row) if kind == "bom" else _validate_unit_prices(raw_row)
        except _RowError as exc:
            _add_error(result, row_no, exc.field, exc.message)
            continue
        result["rows"].append(row)
    return _finish(result)


def parse_bom_csv(raw: bytes | str) -> dict:
    """BOM CSV를 파싱한다."""
    return parse_csv(raw, "bom")


def parse_unit_price_csv(raw: bytes | str) -> dict:
    """일위대가 CSV를 파싱한다."""
    return parse_csv(raw, "unit_prices")
