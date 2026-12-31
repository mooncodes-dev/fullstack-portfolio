from __future__ import annotations

import csv
import html
import io
import math
import re
import zipfile


# 문서 버전 및 OOXML 네임스페이스
_VERSION = "StockPilot v1.0.0"
_NS_MAIN = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
_NS_REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
_NS_PACKAGE_REL = "http://schemas.openxmlformats.org/package/2006/relationships"
_NS_TYPES = "http://schemas.openxmlformats.org/package/2006/content-types"
_NS_CORE = "http://schemas.openxmlformats.org/package/2006/metadata/core-properties"
_NS_APP = "http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"
_XML_DECL = '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'

# XML 1.0에서 사용할 수 없는 제어문자와 잘못된 유니코드 코드 포인트
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")
_INVALID_SHEET = re.compile(r"[\[\]:*?/\\]")

_STATUS_LABELS = {
    "draft": "초안",
    "issued": "발행",
    "confirmed": "확정",
    "received": "입고완료",
    "cancelled": "취소",
}

# CSV와 워크북에서 공통으로 사용하는 열 정의
_FORECAST_HEADERS = [
    "SKU코드", "상품명", "카테고리", "예측방식", "일평균수요",
    "예측합계", "시그마", "MAPE", "안전재고", "재주문점", "위험",
]

_ORDER_HEADERS = [
    "SKU코드", "상품명", "공급사", "리드타임(일)", "현재고",
    "입고예정", "재고위치", "일평균수요", "안전재고", "재주문점",
    "EOQ", "제안수량", "단가", "제안금액", "위험", "사유",
]

_ORDER_FIELDS = [
    "sku_code", "name", "supplier_name", "lead_time_days", "on_hand",
    "on_order", "inventory_position", "avg_daily", "safety_stock",
    "reorder_point", "eoq", "suggested_qty", "unit_cost",
    "suggested_cost", "risk", "reason",
]

_ALERT_HEADERS = [
    "SKU코드", "상품명", "유형", "심각도", "메시지", "값", "임계값",
]

_ALERT_FIELDS = [
    "sku_code", "sku_name", "alert_type", "severity",
    "message", "value", "threshold",
]

_INVENTORY_HEADERS = [
    "SKU코드", "상품명", "카테고리", "현재고", "입고예정", "재고위치",
    "일평균수요", "재고일수", "과잉수량", "과잉금액",
    "연간매출액(추정)", "ABC", "XYZ",
]

_INVENTORY_FIELDS = [
    "sku_code", "name", "category", "on_hand", "on_order",
    "inventory_position", "avg_daily", "days_of_supply",
    "overstock_qty", "overstock_value", "annual_value",
    "abc_class", "xyz_class",
]

_PO_ITEM_HEADERS = [
    "SKU코드", "상품명", "수량", "단가", "금액", "사유",
]

_PO_ITEM_FIELDS = [
    "sku_code", "sku_name", "qty", "unit_cost", "line_total", "reason",
]


def csv_safe(value) -> str:
    """스프레드시트에서 수식으로 해석될 수 있는 CSV 셀을 보호한다."""
    if value is None:
        return ""
    s = str(value)
    if s[:1] in ("\t", "\r") or s.lstrip(" \t\r\n")[:1] in ("=", "+", "-", "@"):
        return "'" + s
    return s


def to_csv_bytes(headers: list[str], rows: list[list]) -> bytes:
    """모든 셀을 보호하고 UTF-8 BOM 및 CRLF 형식으로 출력한다."""
    buf = io.StringIO(newline="")
    writer = csv.writer(
        buf,
        quoting=csv.QUOTE_MINIMAL,
        lineterminator="\r\n",
    )
    writer.writerow([csv_safe(value) for value in headers])
    for row in rows:
        writer.writerow([csv_safe(value) for value in row])
    return buf.getvalue().encode("utf-8-sig")


def _values(record: dict, fields: list[str]) -> list:
    """열 정의 순서대로 값을 추출하되 숫자 자료형은 유지한다."""
    return [record.get(field) for field in fields]


def _forecast_values(row: dict) -> list:
    """수요예측 내보내기에 사용하는 공통 열을 구성한다."""
    sigma = row.get("sigma")
    mape = row.get("mape")
    return [
        row.get("sku_code"),
        row.get("name"),
        row.get("category"),
        row.get("forecast_method"),
        row.get("avg_daily"),
        row.get("forecast_total"),
        round(sigma, 3) if sigma is not None else "",
        mape if mape is not None else "",
        row.get("safety_stock"),
        row.get("reorder_point"),
        row.get("risk"),
    ]


def forecast_csv(analysis: dict) -> bytes:
    """전체 SKU의 수요예측 결과를 CSV로 출력한다."""
    rows = [_forecast_values(row) for row in analysis.get("rows", [])]
    return to_csv_bytes(_FORECAST_HEADERS, rows)


def orders_csv(analysis: dict) -> bytes:
    """발주가 필요한 SKU의 제안수량 및 금액을 CSV로 출력한다."""
    rows = [
        _values(row, _ORDER_FIELDS)
        for row in analysis.get("rows", [])
        if row.get("needs_order")
    ]
    return to_csv_bytes(_ORDER_HEADERS, rows)


def alerts_csv(analysis: dict) -> bytes:
    """분석 결과에 포함된 경보만 CSV로 출력한다."""
    rows = [
        _values(alert, _ALERT_FIELDS)
        for alert in analysis.get("alerts", [])
    ]
    return to_csv_bytes(_ALERT_HEADERS, rows)


def inventory_csv(analysis: dict) -> bytes:
    """재고현황과 과잉재고 및 ABC·XYZ 분류를 CSV로 출력한다."""
    rows = [
        _values(row, _INVENTORY_FIELDS)
        for row in analysis.get("rows", [])
    ]
    return to_csv_bytes(_INVENTORY_HEADERS, rows)


def _xml_escape(value) -> str:
    """XML 금지 문자를 제거하고 본문 및 속성 특수문자를 이스케이프한다."""
    if value is None:
        return ""
    text = _INVALID_XML.sub("", str(value))
    return html.escape(text, quote=True)


def _col_letter(n: int) -> str:
    """1부터 시작하는 열 번호를 엑셀 열 문자로 변환한다."""
    if n < 1:
        raise ValueError("열 번호는 1 이상이어야 합니다.")
    letters = []
    while n:
        n, remainder = divmod(n - 1, 26)
        letters.append(chr(65 + remainder))
    return "".join(reversed(letters))


def _sheet_name(name: str, used: set[str]) -> str:
    """시트명 금지 문자 및 길이 제한을 적용하고 중복을 방지한다."""
    text = _INVALID_XML.sub("", str(name or ""))
    text = _INVALID_SHEET.sub("", text)
    text = re.sub(r"[\t\r\n]", " ", text)
    text = re.sub(r"^[\s']+|[\s']+$", "", text)
    base = text[:31].rstrip(" '") or "Sheet"
    candidate = base
    number = 2

    # 엑셀은 시트명의 대소문자를 구분하지 않는다.
    while candidate.casefold() in used:
        suffix = f"_{number}"
        candidate = base[:31 - len(suffix)].rstrip(" '") + suffix
        number += 1

    used.add(candidate.casefold())
    return candidate


def _cell_xml(reference: str, value, header: bool) -> str:
    """숫자는 숫자 셀로, 그 외 값은 수식 없는 인라인 문자열로 기록한다."""
    if value is None:
        return ""

    style = ' s="1"' if header else ""
    if isinstance(value, int) and not isinstance(value, bool):
        return f'<c r="{reference}"{style}><v>{value}</v></c>'

    if isinstance(value, float) and math.isfinite(value):
        return f'<c r="{reference}"{style}><v>{value}</v></c>'

    # 불리언 및 비유한 실수는 유효하지 않은 숫자 셀이 되지 않도록 한다.
    text = _xml_escape(value)
    return (
        f'<c r="{reference}"{style} t="inlineStr">'
        f'<is><t xml:space="preserve">{text}</t></is></c>'
    )


def _worksheet_xml(rows: list[list], widths: list[int] | None) -> str:
    """열 너비, 실제 행 번호 및 헤더 스타일을 포함한 워크시트를 만든다."""
    parts = [_XML_DECL, f'<worksheet xmlns="{_NS_MAIN}">']

    if widths:
        columns = []
        for index, width in enumerate(widths, start=1):
            if width is None or isinstance(width, bool):
                continue
            try:
                numeric_width = float(width)
            except (TypeError, ValueError, OverflowError):
                continue
            if not math.isfinite(numeric_width) or numeric_width <= 0:
                continue
            numeric_width = min(numeric_width, 255.0)
            columns.append(
                f'<col min="{index}" max="{index}" '
                f'width="{numeric_width:g}" customWidth="1"/>'
            )
        if columns:
            parts.extend(["<cols>", *columns, "</cols>"])

    parts.append("<sheetData>")
    for row_number, row in enumerate(rows or [[]], start=1):
        cells = []
        for column_number, value in enumerate(row or [], start=1):
            if value is None:
                continue
            reference = f"{_col_letter(column_number)}{row_number}"
            cells.append(_cell_xml(reference, value, row_number == 1))

        if cells:
            parts.append(f'<row r="{row_number}">')
            parts.extend(cells)
            parts.append("</row>")
        else:
            parts.append(f'<row r="{row_number}"/>')

    parts.append("</sheetData></worksheet>")
    return "".join(parts)


def _content_types_xml(sheet_count: int) -> str:
    """OOXML 패키지의 기본 형식과 개별 파트 형식을 선언한다."""
    prefix = "application/vnd.openxmlformats-officedocument"
    parts = [
        _XML_DECL,
        f'<Types xmlns="{_NS_TYPES}">',
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" '
        f'ContentType="{prefix}.spreadsheetml.sheet.main+xml"/>',
    ]

    for index in range(1, sheet_count + 1):
        parts.append(
            f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
            f'ContentType="{prefix}.spreadsheetml.worksheet+xml"/>'
        )

    parts.extend([
        '<Override PartName="/xl/styles.xml" '
        f'ContentType="{prefix}.spreadsheetml.styles+xml"/>',
        '<Override PartName="/docProps/core.xml" '
        'ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
        '<Override PartName="/docProps/app.xml" '
        f'ContentType="{prefix}.extended-properties+xml"/>',
        "</Types>",
    ])
    return "".join(parts)


def _root_relationships_xml() -> str:
    """패키지 루트에서 워크북 및 문서 속성으로 연결한다."""
    return (
        _XML_DECL
        + f'<Relationships xmlns="{_NS_PACKAGE_REL}">'
        + f'<Relationship Id="rId1" Type="{_NS_REL}/officeDocument" '
        'Target="xl/workbook.xml"/>'
        + f'<Relationship Id="rId2" Type="{_NS_PACKAGE_REL}/metadata/core-properties" '
        'Target="docProps/core.xml"/>'
        + f'<Relationship Id="rId3" Type="{_NS_REL}/extended-properties" '
        'Target="docProps/app.xml"/>'
        "</Relationships>"
    )


def _workbook_xml(names: list[str]) -> str:
    """시트 순서와 관계 식별자를 일치시켜 워크북을 구성한다."""
    parts = [
        _XML_DECL,
        f'<workbook xmlns="{_NS_MAIN}" xmlns:r="{_NS_REL}">',
        "<sheets>",
    ]
    for index, name in enumerate(names, start=1):
        parts.append(
            f'<sheet name="{_xml_escape(name)}" '
            f'sheetId="{index}" r:id="rId{index}"/>'
        )
    parts.append("</sheets></workbook>")
    return "".join(parts)


def _workbook_relationships_xml(sheet_count: int) -> str:
    """워크북에서 각 워크시트와 스타일 파트로 연결한다."""
    parts = [_XML_DECL, f'<Relationships xmlns="{_NS_PACKAGE_REL}">']
    for index in range(1, sheet_count + 1):
        parts.append(
            f'<Relationship Id="rId{index}" Type="{_NS_REL}/worksheet" '
            f'Target="worksheets/sheet{index}.xml"/>'
        )
    parts.append(
        f'<Relationship Id="rId{sheet_count + 1}" '
        f'Type="{_NS_REL}/styles" Target="styles.xml"/>'
    )
    parts.append("</Relationships>")
    return "".join(parts)


def _styles_xml() -> str:
    """기본 스타일과 굵은 헤더 스타일을 정의한다."""
    return _XML_DECL + f"""<styleSheet xmlns="{_NS_MAIN}">
<fonts count="2">
<font><sz val="11"/><name val="맑은 고딕"/></font>
<font><b/><sz val="11"/><name val="맑은 고딕"/></font>
</fonts>
<fills count="2">
<fill><patternFill patternType="none"/></fill>
<fill><patternFill patternType="gray125"/></fill>
</fills>
<borders count="1">
<border><left/><right/><top/><bottom/><diagonal/></border>
</borders>
<cellStyleXfs count="1">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>
</cellStyleXfs>
<cellXfs count="2">
<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>
<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>
</cellXfs>
<cellStyles count="1">
<cellStyle name="Normal" xfId="0" builtinId="0"/>
</cellStyles>
</styleSheet>"""


def _core_properties_xml() -> str:
    """사용자 정보 없이 정적 문서 속성만 기록한다."""
    return (
        _XML_DECL
        + f'<cp:coreProperties xmlns:cp="{_NS_CORE}" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/">'
        f"<dc:title>{_VERSION}</dc:title>"
        f"<dc:creator>{_VERSION}</dc:creator>"
        "</cp:coreProperties>"
    )


def _app_properties_xml() -> str:
    """문서 생성 프로그램 정보를 기록한다."""
    return (
        _XML_DECL
        + f'<Properties xmlns="{_NS_APP}">'
        f"<Application>{_VERSION}</Application>"
        "</Properties>"
    )


def build_xlsx(sheets: list[dict]) -> bytes:
    """외부 라이브러리 없이 OOXML 워크북을 메모리에서 생성한다."""
    # 유효한 워크북에는 최소 한 개의 워크시트가 필요하다.
    sheets = sheets or [{"name": "Sheet", "rows": []}]
    used_names: set[str] = set()
    names = [_sheet_name(sheet.get("name", ""), used_names) for sheet in sheets]
    sheet_count = len(sheets)
    buf = io.BytesIO()

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        parts = {
            "[Content_Types].xml": _content_types_xml(sheet_count),
            "_rels/.rels": _root_relationships_xml(),
            "xl/workbook.xml": _workbook_xml(names),
            "xl/_rels/workbook.xml.rels": _workbook_relationships_xml(sheet_count),
            "xl/styles.xml": _styles_xml(),
            "docProps/core.xml": _core_properties_xml(),
            "docProps/app.xml": _app_properties_xml(),
        }
        for path, text in parts.items():
            archive.writestr(path, text.encode("utf-8"))

        for index, sheet in enumerate(sheets, start=1):
            text = _worksheet_xml(sheet.get("rows") or [], sheet.get("widths"))
            archive.writestr(
                f"xl/worksheets/sheet{index}.xml",
                text.encode("utf-8"),
            )

    return buf.getvalue()


def _overview_rows(analysis: dict) -> list[list]:
    """분석 조건과 핵심 재고 지표를 두 열로 정리한다."""
    summary = analysis.get("summary") or {}
    params = analysis.get("params") or {}
    abc = analysis.get("abc_counts") or {}
    xyz = analysis.get("xyz_counts") or {}

    rows = [
        ["항목", "값"],
        ["버전", _VERSION],
        ["생성시각", analysis.get("generated_at", "")],
        ["기준일", analysis.get("end_date", "")],
        ["SKU 수", summary.get("sku_count", 0)],
        ["서비스 수준", params.get("service_level")],
        ["검토주기(일)", params.get("review_period_days")],
        ["예측기간(일)", params.get("horizon_days")],
        ["목표보유일(일)", params.get("target_days")],
        ["재고자산(원)", summary.get("total_inventory_value", 0)],
        ["과잉재고(원)", summary.get("total_overstock_value", 0)],
        ["과잉 SKU 수", summary.get("overstock_sku_count", 0)],
        ["발주 제안 SKU 수", summary.get("needs_order_count", 0)],
        ["발주 제안 금액(원)", summary.get("suggested_order_value", 0)],
    ]
    for risk in ("CRITICAL", "HIGH", "MEDIUM", "OVERSTOCK", "LOW", "OK"):
        rows.append([risk, summary.get(f"{risk.lower()}_count", 0)])

    rows.append(["평균 MAPE", summary.get("avg_mape")])
    rows.extend([[f"ABC {key}", abc.get(key, 0)] for key in "ABC"])
    rows.extend([[f"XYZ {key}", xyz.get(key, 0)] for key in "XYZ"])
    return rows


def workbook_xlsx(analysis: dict) -> bytes:
    """개요, 수요예측, 발주제안, 분류, 재고경보, 발주서를 통합한다."""
    records = analysis.get("rows") or []

    forecast_rows = [[
        "SKU코드", "상품명", "카테고리", "예측방식", "일평균수요",
        "예측합계", "시그마", "MAE", "MAPE", "안전재고",
        "재주문점", "EOQ", "위험",
    ]]
    order_rows = [[*_ORDER_HEADERS[:14], "품절D-day", *_ORDER_HEADERS[14:]]]
    abc_rows = [[
        "SKU코드", "상품명", "카테고리", "ABC", "XYZ", "CV",
        "연간매출액(추정)", "비중", "누적비중", "재고일수", "위험",
    ]]

    # 분류별 비중이 없는 분석 결과도 연간매출액 기준으로 보완한다.
    ranked = sorted(
        records,
        key=lambda row: row.get("annual_value") or 0,
        reverse=True,
    )
    annual_total = sum(row.get("annual_value") or 0 for row in ranked)
    cumulative_value = 0.0

    for row in records:
        values = _forecast_values(row)
        forecast_rows.append([
            *values[:7], row.get("mae"), *values[7:10],
            row.get("eoq"), values[10],
        ])
        if row.get("needs_order"):
            values = _values(row, _ORDER_FIELDS)
            order_rows.append([
                *values[:14], row.get("stockout_day"), *values[14:],
            ])

    for row in ranked:
        annual_value = row.get("annual_value") or 0
        cumulative_value += annual_value
        share = annual_value / annual_total if annual_total > 0 else 0.0
        cumulative = cumulative_value / annual_total if annual_total > 0 else 0.0
        abc_rows.append([
            row.get("sku_code"), row.get("name"), row.get("category"),
            row.get("abc_class"), row.get("xyz_class"), row.get("cv"),
            annual_value, row.get("value_share", share),
            row.get("cumulative_share", cumulative),
            row.get("days_of_supply"), row.get("risk"),
        ])

    alert_rows = [_ALERT_HEADERS]
    alert_rows.extend(
        _values(alert, _ALERT_FIELDS)
        for alert in analysis.get("alerts") or []
    )

    po_rows = [[
        "PO번호", "공급사", "상태", "발주일", "입고예정일",
        "품목수", "합계수량", "합계금액", "비고",
    ]]
    for po in analysis.get("purchase_orders") or []:
        po_rows.append([
            po.get("po_number"), po.get("supplier_name"), po.get("status"),
            po.get("order_date"), po.get("expected_date"),
            po.get("item_count", len(po.get("items") or [])),
            po.get("total_qty"), po.get("total_cost"), po.get("note", ""),
        ])

    return build_xlsx([
        {
            "name": "개요",
            "rows": _overview_rows(analysis),
            "widths": [26, 30],
        },
        {
            "name": "수요예측",
            "rows": forecast_rows,
            "widths": [18, 32, 16, 20, 15, 15, 13, 13, 13, 14, 14, 12, 16],
        },
        {
            "name": "발주제안",
            "rows": order_rows,
            "widths": [18, 32, 24, 15, 12, 12, 12, 15, 14, 14, 12, 14, 15, 18, 14, 16, 46],
        },
        {
            "name": "ABC-XYZ",
            "rows": abc_rows,
            "widths": [18, 32, 16, 10, 10, 12, 22, 16, 16, 14, 16],
        },
        {
            "name": "재고경보",
            "rows": alert_rows,
            "widths": [18, 32, 18, 16, 52, 16, 16],
        },
        {
            "name": "발주서",
            "rows": po_rows,
            "widths": [24, 24, 16, 16, 16, 12, 14, 20, 42],
        },
    ])


def po_csv(po: dict) -> bytes:
    """발주서 공통 정보와 각 품목을 한 행으로 결합해 출력한다."""
    headers = [
        "PO번호", "공급사", "상태", "발주일", "입고예정일",
        *_PO_ITEM_HEADERS,
    ]
    common = [
        po.get("po_number"), po.get("supplier_name"), po.get("status"),
        po.get("order_date"), po.get("expected_date"),
    ]
    rows = [
        [*common, *_values(item, _PO_ITEM_FIELDS)]
        for item in po.get("items") or []
    ]
    return to_csv_bytes(headers, rows)


def po_xlsx(po: dict) -> bytes:
    """발주서 기본 정보와 발주 품목을 별도 시트로 출력한다."""
    supplier = po.get("supplier") or {}
    info_rows = [
        ["항목", "값"],
        ["PO번호", po.get("po_number", "")],
        ["공급사", po.get("supplier_name") or supplier.get("name", "")],
        ["담당자", supplier.get("contact_name") or ""],
        ["이메일", supplier.get("email") or ""],
        ["전화", supplier.get("phone") or ""],
        ["상태", po.get("status", "")],
        ["발주일", po.get("order_date", "")],
        ["입고예정일", po.get("expected_date", "")],
        ["비고", po.get("note") or ""],
        ["합계수량", po.get("total_qty", 0)],
        ["합계금액", po.get("total_cost", 0)],
    ]
    item_rows = [[*_PO_ITEM_HEADERS, "품절D-day"]]
    for item in po.get("items") or []:
        item_rows.append([
            *_values(item, _PO_ITEM_FIELDS), item.get("stockout_days"),
        ])

    return build_xlsx([
        {"name": "발주서", "rows": info_rows, "widths": [20, 48]},
        {
            "name": "품목",
            "rows": item_rows,
            "widths": [18, 34, 12, 16, 20, 48, 15],
        },
    ])


def render_po_html(po: dict) -> str:
    """외부 리소스와 스크립트가 없는 A4 인쇄용 발주서를 생성한다."""
    def esc(value) -> str:
        return html.escape("" if value is None else str(value), quote=True)

    def money(value) -> str:
        try:
            amount = float(value or 0)
            if math.isfinite(amount):
                return esc(f"{amount:,.0f}원")
        except (ValueError, TypeError, OverflowError):
            pass
        return esc(value)

    def quantity(value) -> str:
        try:
            return esc(f"{int(value or 0):,}")
        except (ValueError, TypeError, OverflowError):
            return esc(value)

    supplier = po.get("supplier") or {}
    supplier_name = po.get("supplier_name") or supplier.get("name", "")
    status = po.get("status", "")
    status_label = _STATUS_LABELS.get(status, status)
    item_rows = []

    for index, item in enumerate(po.get("items") or [], start=1):
        item_rows.append(
            "<tr>"
            f'<td class="num">{index}</td>'
            f'<td>{esc(item.get("sku_code"))}</td>'
            f'<td>{esc(item.get("sku_name"))}</td>'
            f'<td class="num">{quantity(item.get("qty"))}</td>'
            f'<td class="num">{money(item.get("unit_cost"))}</td>'
            f'<td class="num">{money(item.get("line_total"))}</td>'
            f'<td class="reason">{esc(item.get("reason"))}</td>'
            "</tr>"
        )

    if not item_rows:
        item_rows.append('<tr><td colspan="7" class="empty">발주 품목이 없습니다.</td></tr>')

    return f"""<!doctype html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>발주서 (Purchase Order) — {esc(po.get("po_number"))}</title>
<style>
@page {{ size: A4; margin: 16mm; }}
* {{ box-sizing: border-box; }}
body {{
    margin: 0; color: #111; background: #fff;
    font: 13px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI",
          "Noto Sans KR", "Malgun Gothic", Arial, sans-serif;
    font-variant-numeric: tabular-nums;
}}
main {{ max-width: 920px; margin: 0 auto; padding: 32px 24px; }}
header {{ border-bottom: 2px solid #111; padding-bottom: 18px; }}
.brand {{ font-size: 15px; font-weight: 700; letter-spacing: .4px; }}
h1 {{ font-size: 26px; margin: 16px 0 8px; letter-spacing: -.5px; }}
h2 {{ font-size: 15px; margin: 24px 0 8px; break-after: avoid; }}
.document {{ display: flex; flex-wrap: wrap; align-items: center; gap: 12px; }}
.status {{ border: 1px solid #111; padding: 2px 10px; font-weight: 600; }}
.info {{ display: grid; grid-template-columns: 1fr 1fr; gap: 24px; }}
.info section {{ min-width: 0; }}
dl {{ margin: 0; border-top: 1px solid #333; }}
dl div {{ display: grid; grid-template-columns: 84px 1fr; border-bottom: 1px solid #ddd; }}
dt, dd {{ margin: 0; padding: 7px 4px; overflow-wrap: anywhere; }}
dt {{ color: #555; font-weight: 600; }}
table {{ width: 100%; border-collapse: collapse; table-layout: fixed; font-size: 12px; }}
th, td {{ padding: 9px 5px; border-bottom: 1px solid #ccc; overflow-wrap: anywhere; }}
th {{ text-align: left; border-top: 1px solid #111; border-bottom: 1px solid #111; }}
td {{ vertical-align: top; }}
thead {{ display: table-header-group; }}
tfoot {{ display: table-row-group; font-weight: 700; }}
tfoot td {{ border-top: 1px solid #111; border-bottom: 2px solid #111; }}
tr {{ break-inside: avoid; page-break-inside: avoid; }}
.num {{ text-align: right; }}
.reason {{ font-size: 11px; white-space: pre-wrap; }}
.empty {{ text-align: center; padding: 22px; color: #555; }}
.note {{ white-space: pre-wrap; min-height: 52px; padding: 12px; border: 1px solid #ccc; overflow-wrap: anywhere; }}
.signatures {{ display: grid; grid-template-columns: 1fr 1fr; gap: 32px; margin: 36px 0; break-inside: avoid; }}
.signature {{ border-bottom: 1px solid #111; min-height: 76px; padding: 8px 0; }}
.signature span {{ float: right; margin-top: 28px; color: #555; }}
footer {{ margin-top: 30px; padding-top: 12px; border-top: 1px solid #ccc; color: #555; font-size: 11px; }}
footer p {{ margin: 4px 0; }}
@media screen and (max-width: 600px) {{
    main {{ padding: 20px 12px; }}
    .info {{ grid-template-columns: 1fr; gap: 0; }}
    table {{ font-size: 10px; }}
    th, td {{ padding: 6px 2px; }}
}}
@media print {{
    .no-print{{display:none}}
    body {{ font-size: 10pt; }}
    main {{ max-width: none; padding: 0; }}
    table {{ font-size: 8.5pt; }}
    th, td {{ padding: 6px 3px; }}
    .info, .note, footer {{ break-inside: avoid; }}
}}
</style>
</head>
<body>
<main>
<header>
<div class="brand">StockPilot Demo Co.</div>
<h1>발주서 (Purchase Order)</h1>
<div class="document">
<strong>PO번호: {esc(po.get("po_number"))}</strong>
<span class="status">{esc(status_label)}</span>
</div>
</header>
<div class="info">
<section>
<h2>공급사 정보</h2>
<dl>
<div><dt>공급사</dt><dd>{esc(supplier_name)}</dd></div>
<div><dt>담당자</dt><dd>{esc(supplier.get("contact_name"))}</dd></div>
<div><dt>이메일</dt><dd>{esc(supplier.get("email"))}</dd></div>
<div><dt>전화</dt><dd>{esc(supplier.get("phone"))}</dd></div>
</dl>
</section>
<section>
<h2>발주 정보</h2>
<dl>
<div><dt>발주일</dt><dd>{esc(po.get("order_date"))}</dd></div>
<div><dt>입고예정일</dt><dd>{esc(po.get("expected_date"))}</dd></div>
<div><dt>합계수량</dt><dd>{quantity(po.get("total_qty"))}개</dd></div>
<div><dt>합계금액</dt><dd><strong>{money(po.get("total_cost"))}</strong></dd></div>
</dl>
</section>
</div>
<section>
<h2>발주 품목</h2>
<table aria-label="발주 품목 목록">
<colgroup>
<col style="width:5%"><col style="width:15%"><col style="width:21%">
<col style="width:9%"><col style="width:13%"><col style="width:16%">
<col style="width:21%">
</colgroup>
<thead>
<tr>
<th scope="col" class="num">번호</th>
<th scope="col">SKU코드</th>
<th scope="col">상품명</th>
<th scope="col" class="num">수량</th>
<th scope="col" class="num">단가</th>
<th scope="col" class="num">금액</th>
<th scope="col">사유</th>
</tr>
</thead>
<tbody>
{"".join(item_rows)}
</tbody>
<tfoot>
<tr>
<td colspan="3">합계</td>
<td class="num">{quantity(po.get("total_qty"))}</td>
<td></td>
<td class="num">{money(po.get("total_cost"))}</td>
<td></td>
</tr>
</tfoot>
</table>
</section>
<section>
<h2>비고</h2>
<div class="note">{esc(po.get("note"))}</div>
</section>
<section class="signatures" aria-label="서명란">
<div class="signature">공급사 확인<span>(서명)</span></div>
<div class="signature">발주 담당자 확인<span>(서명)</span></div>
</section>
<footer>
<p>StockPilot v1.0.0에서 생성된 문서입니다.</p>
<p class="no-print">브라우저에서 인쇄(Ctrl+P)하여 사용하세요.</p>
</footer>
</main>
</body>
</html>"""
