from __future__ import annotations

import csv
import datetime
import io
import re


# 한 번의 업로드에서 처리할 최대 데이터 행 수
MAX_ROWS = 20000

# 판매 데이터의 표준 필드명과 허용 헤더 별칭
SALES_HEADER_ALIASES = {
    "sku_code": [
        "sku_code",
        "sku",
        "skucode",
        "상품코드",
        "품번",
        "옵션id",
        "옵션코드",
        "sku코드",
        "품목코드",
    ],
    "sale_date": [
        "sale_date",
        "date",
        "판매일",
        "날짜",
        "일자",
        "판매일자",
        "거래일",
    ],
    "channel": [
        "channel",
        "채널",
        "판매처",
        "스토어",
        "쇼핑몰",
        "판매채널",
    ],
    "qty": [
        "qty",
        "quantity",
        "수량",
        "판매수량",
        "판매량",
    ],
    "revenue": [
        "revenue",
        "sales",
        "매출",
        "매출액",
        "금액",
        "판매금액",
    ],
    "sku_name": [
        "sku_name",
        "product_name",
        "상품명",
        "품목명",
        "제품명",
    ],
}

# 재고 데이터의 표준 필드명과 허용 헤더 별칭
INVENTORY_HEADER_ALIASES = {
    "sku_code": SALES_HEADER_ALIASES["sku_code"].copy(),
    "warehouse": [
        "warehouse",
        "창고",
        "창고명",
        "물류센터",
        "보관처",
    ],
    "on_hand": [
        "on_hand",
        "재고",
        "재고수량",
        "가용재고",
        "현재고",
        "실재고",
    ],
    "on_order": [
        "on_order",
        "입고예정",
        "입고예정수량",
        "발주중",
        "미착재고",
    ],
    "snapshot_date": [
        "snapshot_date",
        "기준일",
        "기준일자",
        "날짜",
        "일자",
        "재고일",
    ],
}


def detect_encoding(data: bytes) -> str:
    """바이트 순서 표시와 디코딩 성공 여부로 문자 인코딩을 판별한다."""
    # UTF-8 바이트 순서 표시의 실제 바이트 값
    if data.startswith(b"\xef\xbb\xbf"):
        return "utf-8-sig"

    for encoding in ("utf-8", "cp949"):
        try:
            data.decode(encoding)
        except UnicodeDecodeError:
            continue
        return encoding

    return "latin-1"


def decode_csv(data: bytes) -> tuple[str, str]:
    """CSV 바이트를 디코딩하고 실제 사용한 인코딩을 함께 반환한다."""
    encoding = detect_encoding(data)

    try:
        return data.decode(encoding), encoding
    except UnicodeDecodeError:
        # 바이트 순서 표시와 실제 본문 인코딩이 다른 경우에도 처리한다.
        return data.decode("latin-1"), "latin-1"


def normalize_header(name: str) -> str:
    """헤더 비교를 위해 대소문자와 공백, 구분 기호 차이를 제거한다."""
    text = str(name).replace("\ufeff", "").strip().lower()
    return re.sub(r"[\s_-]+", "", text)


def map_headers(headers: list[str], aliases: dict) -> dict:
    """표준 필드별로 정규화된 별칭과 일치하는 첫 원본 헤더를 찾는다."""
    normalized_headers = [
        (header, normalize_header(header))
        for header in headers
    ]
    header_map = {}

    for canonical, names in aliases.items():
        normalized_aliases = {
            normalize_header(name)
            for name in names
        }

        for original, normalized in normalized_headers:
            if normalized in normalized_aliases:
                header_map[canonical] = original
                break

    return header_map


def parse_date(value: str) -> str | None:
    """허용된 날짜 표기를 검증한 뒤 연도-월-일 형식으로 반환한다."""
    if value is None:
        return None

    text = str(value).replace("\ufeff", "").strip()
    if not text:
        return None

    # 구분자가 없는 연월일은 월과 일을 각각 두 자리로 해석한다.
    match = re.fullmatch(r"(\d{4})(\d{2})(\d{2})", text)

    if match is None:
        match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text)

    if match is None:
        match = re.fullmatch(r"(\d{4})\.(\d{1,2})\.(\d{1,2})", text)

    if match is None:
        match = re.fullmatch(r"(\d{4})/(\d{1,2})/(\d{1,2})", text)

    if match is None:
        match = re.fullmatch(
            r"(\d{4})\s*년\s*(\d{1,2})\s*월\s*(\d{1,2})\s*일",
            text,
        )

    if match is None:
        return None

    try:
        year, month, day = map(int, match.groups())
        return datetime.date(year, month, day).isoformat()
    except (ValueError, OverflowError):
        return None


def parse_int(value: str) -> int | None:
    """수량 단위와 천 단위 구분자를 제거하고 정수값만 반환한다."""
    if value is None:
        return None

    text = re.sub(r"[,\s개원]", "", str(value))
    if not text:
        return None

    # 정수 문자열은 실수 변환에 따른 정밀도 손실 없이 처리한다.
    try:
        return int(text)
    except (ValueError, OverflowError):
        pass

    # 스프레드시트에서 정수가 소수점 표기로 저장된 경우를 허용한다.
    try:
        number = float(text)
        if number.is_integer():
            return int(number)
    except (ValueError, OverflowError):
        return None

    return None


def parse_float(value: str) -> float | None:
    """금액 단위와 천 단위 구분자를 제거하고 유한한 실수만 반환한다."""
    if value is None:
        return None

    text = re.sub(r"[,\s원]", "", str(value))
    if not text:
        return None

    try:
        number = float(text)
    except (ValueError, OverflowError):
        return None

    # 양의 무한대, 음의 무한대 및 숫자가 아닌 특수값을 제외한다.
    if not float("-inf") < number < float("inf"):
        return None

    return number


def _detect_delimiter(text: str) -> str:
    """본문 첫 4096자를 이용해 구분자를 판별한다."""
    try:
        dialect = csv.Sniffer().sniff(
            text[:4096],
            delimiters=",\t;|",
        )
        return dialect.delimiter
    except csv.Error:
        return ","


def _clean_cell(value: str) -> str:
    """셀의 바이트 순서 표시와 앞뒤 공백을 제거한다."""
    return value.replace("\ufeff", "").strip()


def _add_error(
    errors: list[dict],
    row: int,
    field: str,
    message: str,
) -> None:
    """행 번호와 표준 필드명을 포함한 오류를 기록한다."""
    errors.append({
        "row": row,
        "field": field,
        "message": message,
    })


def _read_csv(
    data: bytes,
    aliases: dict,
    required: tuple[str, ...],
) -> tuple[dict, list[tuple[int, dict]]]:
    """공통 CSV 구조를 읽고 실제 행 번호와 표준 필드별 셀을 반환한다."""
    text, encoding = decode_csv(data)
    delimiter = _detect_delimiter(text)

    result = {
        "encoding": encoding,
        "delimiter": delimiter,
        "total_rows": 0,
        "rows": [],
        "errors": [],
        "header_map": {},
    }
    records = []
    errors = result["errors"]

    # 줄바꿈이 포함된 인용 셀도 CSV 읽기 규칙에 따라 처리한다.
    stream = io.StringIO(text, newline="")
    reader = csv.reader(stream, delimiter=delimiter)

    headers = []

    try:
        # 파일 앞부분의 빈 행은 무시하고 첫 데이터 행을 헤더로 사용한다.
        for raw_row in reader:
            cells = [_clean_cell(cell) for cell in raw_row]
            if any(cells):
                headers = cells
                break
    except csv.Error:
        _add_error(
            errors,
            reader.line_num,
            "header",
            "CSV 헤더를 읽을 수 없습니다.",
        )
        return result, records

    header_map = map_headers(headers, aliases)
    result["header_map"] = header_map

    missing = [
        field
        for field in required
        if field not in header_map
    ]

    if missing:
        _add_error(
            errors,
            0,
            "header",
            "필수 헤더 누락: " + ", ".join(missing),
        )
        return result, records

    # 같은 이름의 헤더가 여러 개이면 가장 먼저 등장한 열을 사용한다.
    indexes = {
        canonical: headers.index(original)
        for canonical, original in header_map.items()
    }

    while True:
        # 여러 물리적 줄에 걸친 레코드도 시작 줄을 오류 위치로 사용한다.
        row_number = reader.line_num + 1

        try:
            raw_row = next(reader)
        except StopIteration:
            break
        except csv.Error:
            _add_error(
                errors,
                row_number,
                "csv",
                "CSV 행을 읽을 수 없습니다.",
            )
            break

        cells = [_clean_cell(cell) for cell in raw_row]

        if not any(cells):
            continue

        # 처리 한도를 넘긴 행은 집계하지 않고 오류를 한 번만 기록한다.
        if result["total_rows"] >= MAX_ROWS:
            _add_error(
                errors,
                row_number,
                "rows",
                f"최대 {MAX_ROWS}개 데이터 행을 초과했습니다. 초과 행은 무시됩니다.",
            )
            break

        result["total_rows"] += 1

        # 헤더보다 셀이 적은 행은 누락된 셀을 빈 문자열로 간주한다.
        values = {
            canonical: cells[index] if index < len(cells) else ""
            for canonical, index in indexes.items()
        }
        records.append((row_number, values))

    return result, records


def parse_sales_csv(data: bytes) -> dict:
    """판매 CSV를 검증하고 정상 행과 필드별 오류를 분리해 반환한다."""
    result, records = _read_csv(
        data,
        SALES_HEADER_ALIASES,
        ("sku_code", "sale_date", "qty"),
    )

    errors = result["errors"]
    rows = result["rows"]

    for row_number, values in records:
        error_count = len(errors)

        sku_code = values["sku_code"]
        sale_date = parse_date(values["sale_date"])
        qty = parse_int(values["qty"])
        channel = values.get("channel", "")
        sku_name = values.get("sku_name", "")
        revenue_text = values.get("revenue", "")

        if not sku_code:
            _add_error(
                errors,
                row_number,
                "sku_code",
                "상품코드는 필수입니다.",
            )

        if sale_date is None:
            _add_error(
                errors,
                row_number,
                "sale_date",
                "유효한 판매일을 입력하세요.",
            )

        if qty is None or qty < 0:
            _add_error(
                errors,
                row_number,
                "qty",
                "판매수량은 0 이상의 정수여야 합니다.",
            )

        # 매출액 열이 없거나 셀이 비어 있으면 기본값을 적용한다.
        revenue = parse_float(revenue_text) if revenue_text else 0.0

        if revenue is None or revenue < 0:
            _add_error(
                errors,
                row_number,
                "revenue",
                "매출액은 0 이상의 숫자여야 합니다.",
            )

        # 같은 행의 오류를 모두 수집한 뒤 정상 행만 결과에 포함한다.
        if len(errors) != error_count:
            continue

        rows.append({
            "sku_code": sku_code,
            "sale_date": sale_date,
            "channel": channel,
            "qty": qty,
            "revenue": revenue,
            "sku_name": sku_name,
        })

    errors.sort(key=lambda error: error["row"])
    return result


def parse_inventory_csv(data: bytes) -> dict:
    """재고 CSV를 검증하고 창고명과 기준일의 기본값을 적용한다."""
    result, records = _read_csv(
        data,
        INVENTORY_HEADER_ALIASES,
        ("sku_code", "on_hand"),
    )

    errors = result["errors"]
    rows = result["rows"]

    # 서버의 현지 시간대와 무관하게 한국 표준시 기준일을 사용한다.
    kst = datetime.timezone(datetime.timedelta(hours=9))
    today = datetime.datetime.now(kst).date().isoformat()

    for row_number, values in records:
        error_count = len(errors)

        sku_code = values["sku_code"]
        warehouse = values.get("warehouse", "") or "기본창고"
        on_hand = parse_int(values["on_hand"])
        on_order_text = values.get("on_order", "")
        snapshot_date_text = values.get("snapshot_date", "")

        if not sku_code:
            _add_error(
                errors,
                row_number,
                "sku_code",
                "상품코드는 필수입니다.",
            )

        if on_hand is None or on_hand < 0:
            _add_error(
                errors,
                row_number,
                "on_hand",
                "재고수량은 0 이상의 정수여야 합니다.",
            )

        # 입고예정 수량이 제공되지 않았을 때만 0으로 처리한다.
        on_order = parse_int(on_order_text) if on_order_text else 0

        if on_order is None or on_order < 0:
            _add_error(
                errors,
                row_number,
                "on_order",
                "입고예정 수량은 0 이상의 정수여야 합니다.",
            )

        # 명시적으로 입력된 잘못된 날짜는 기본값으로 대체하지 않는다.
        snapshot_date = (
            parse_date(snapshot_date_text)
            if snapshot_date_text
            else today
        )

        if snapshot_date is None:
            _add_error(
                errors,
                row_number,
                "snapshot_date",
                "유효한 재고 기준일을 입력하세요.",
            )

        if len(errors) != error_count:
            continue

        rows.append({
            "sku_code": sku_code,
            "warehouse": warehouse,
            "on_hand": on_hand,
            "on_order": on_order,
            "snapshot_date": snapshot_date,
        })

    errors.sort(key=lambda error: error["row"])
    return result
