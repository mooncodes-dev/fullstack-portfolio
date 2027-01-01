from __future__ import annotations

# PolicyGuard 감사 리포트 내보내기 모듈

import csv
import html
import io
import math
import re
import zipfile
from xml.sax.saxutils import escape as _xml_escape

try:
    from . import db
except ImportError:
    import db


# ---------------------------------------------------------------------------
# 공통 유틸리티
# ---------------------------------------------------------------------------

def _get(row, key, default=""):
    if row is None:
        return default
    if isinstance(row, dict):
        value = row.get(key, default)
    else:
        value = getattr(row, key, default)
    return default if value is None else value


def _doc_titles(conn) -> dict:
    titles = {}
    for doc in db.list_documents(conn):
        titles[_get(doc, "id")] = _get(doc, "title")
    return titles


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------

def csv_safe(value) -> str:
    """CSV 수식 인젝션을 방어한다."""
    if value is None:
        return ""
    s = str(value)
    core = s.strip(" \u00a0\t\r\n\v\f")
    if core and core[0] in ("=", "+", "-", "@", "|"):
        return "'" + s.lstrip(" \u00a0\t\r\n\v\f")
    if s[:1] in ("\t", "\r"):
        return "'" + s
    return s


def to_csv(headers: list[str], rows: list[list], bom: bool = True) -> bytes:
    buffer = io.StringIO(newline="")
    writer = csv.writer(
        buffer,
        lineterminator="\r\n",
        quoting=csv.QUOTE_MINIMAL,
    )
    writer.writerow([csv_safe(header) for header in headers])
    for row in rows:
        writer.writerow([csv_safe(value) for value in row])
    data = buffer.getvalue().encode("utf-8")
    if bom:
        return b"\xef\xbb\xbf" + data
    return data


def build_findings_csv(conn) -> bytes:
    titles = _doc_titles(conn)
    headers = [
        "finding_code", "rule_code", "severity", "title", "status",
        "doc_a", "doc_b", "evidence_a", "evidence_b",
        "recommendation", "detected_at",
    ]
    rows = []
    for finding in db.list_findings(conn):
        rows.append([
            _get(finding, "finding_code"),
            _get(finding, "rule_code"),
            _get(finding, "severity"),
            _get(finding, "title"),
            _get(finding, "status"),
            titles.get(_get(finding, "doc_a_id", None), ""),
            titles.get(_get(finding, "doc_b_id", None), ""),
            _get(finding, "evidence_a"),
            _get(finding, "evidence_b"),
            _get(finding, "recommendation"),
            _get(finding, "detected_at"),
        ])
    return to_csv(headers, rows)


def build_clauses_csv(conn) -> bytes:
    titles = _doc_titles(conn)
    doc_types = {}
    for doc in db.list_documents(conn):
        doc_types[_get(doc, "id")] = _get(doc, "doc_type")
    headers = [
        "document", "doc_type", "clause_key", "category",
        "heading", "word_count", "body",
    ]
    rows = []
    for clause in db.list_clauses(conn):
        document_id = _get(clause, "document_id", None)
        rows.append([
            titles.get(document_id, ""),
            doc_types.get(document_id, ""),
            _get(clause, "clause_key"),
            _get(clause, "category"),
            _get(clause, "heading"),
            _get(clause, "word_count", 0),
            _get(clause, "body"),
        ])
    return to_csv(headers, rows)


def build_checklist_csv(conn) -> bytes:
    headers = [
        "item_code", "article", "title", "category", "status",
        "weight", "result_reason", "evidence_note",
    ]
    rows = [
        [
            _get(item, "item_code"),
            _get(item, "article"),
            _get(item, "title"),
            _get(item, "category"),
            _get(item, "status"),
            _get(item, "weight", 0),
            _get(item, "result_reason"),
            _get(item, "evidence_note"),
        ]
        for item in db.list_checklist(conn)
    ]
    return to_csv(headers, rows)


def build_amendments_csv(conn) -> bytes:
    titles = _doc_titles(conn)
    headers = [
        "amendment_code", "document", "title", "status", "severity",
        "target_section", "original_text", "proposed_text", "rationale",
    ]
    rows = []
    for amendment in db.list_amendments(conn):
        rows.append([
            _get(amendment, "amendment_code"),
            titles.get(_get(amendment, "document_id", None), ""),
            _get(amendment, "title"),
            _get(amendment, "status"),
            _get(amendment, "severity"),
            _get(amendment, "target_section"),
            _get(amendment, "original_text"),
            _get(amendment, "proposed_text"),
            _get(amendment, "rationale"),
        ])
    return to_csv(headers, rows)


def build_evidence_csv(conn) -> bytes:
    headers = [
        "evidence_code", "title", "evidence_type", "related_item_code",
        "status", "owner_dept", "collected_date", "expiry_date", "file_name",
    ]
    rows = [
        [
            _get(item, "evidence_code"),
            _get(item, "title"),
            _get(item, "evidence_type"),
            _get(item, "related_item_code"),
            _get(item, "status"),
            _get(item, "owner_dept"),
            _get(item, "collected_date"),
            _get(item, "expiry_date"),
            _get(item, "file_name"),
        ]
        for item in db.list_evidence(conn)
    ]
    return to_csv(headers, rows)


def build_facts_csv(conn) -> bytes:
    titles = _doc_titles(conn)
    headers = ["document", "fact_type", "value", "clause_key", "snippet"]
    rows = []
    for fact in db.list_facts(conn):
        rows.append([
            titles.get(_get(fact, "document_id", None), ""),
            _get(fact, "fact_type"),
            _get(fact, "value"),
            _get(fact, "clause_key"),
            _get(fact, "snippet"),
        ])
    return to_csv(headers, rows)


# ---------------------------------------------------------------------------
# XLSX
# ---------------------------------------------------------------------------

_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SHEET_BAD_RE = re.compile(r"[\[\]:*?/\\]")


def xlsx_safe_text(s) -> str:
    if s is None:
        return ""
    if isinstance(s, float) and not math.isfinite(s):
        return ""
    text = str(s)
    text = _CONTROL_RE.sub("", text)
    return text[:32767]


def _xml_attr(value) -> str:
    return _xml_escape(
        xlsx_safe_text(value),
        {'"': "&quot;", "'": "&apos;"},
    )


def _xml_text(value) -> str:
    return _xml_escape(
        xlsx_safe_text(value),
        {'"': "&quot;", "'": "&apos;"},
    )


def _column_name(index: int) -> str:
    # 1부터 시작하는 열 번호를 A, B, ..., AA 형식으로 변환한다.
    name = ""
    while index > 0:
        index, remainder = divmod(index - 1, 26)
        name = chr(65 + remainder) + name
    return name


def _sheet_names(sheets: list[dict]) -> list[str]:
    names = []
    used = set()
    for position, sheet in enumerate(sheets, start=1):
        raw = xlsx_safe_text(_get(sheet, "name", ""))
        name = _SHEET_BAD_RE.sub("", raw).strip()[:31]
        if not name:
            name = f"Sheet{position}"
        base = name
        suffix = 2
        while name.lower() in used:
            tail = f" ({suffix})"
            name = base[:31 - len(tail)] + tail
            suffix += 1
        used.add(name.lower())
        names.append(name)
    return names


def _cell_xml(row_index: int, column_index: int, value, bold: bool = False) -> str:
    ref = f"{_column_name(column_index)}{row_index}"
    style = ' s="1"' if bold else ""
    if value is None:
        return f'<c r="{ref}"{style}/>'
    if isinstance(value, bool):
        text = _xml_text(str(value))
        return (
            f'<c r="{ref}"{style} t="inlineStr">'
            f'<is><t xml:space="preserve">{text}</t></is></c>'
        )
    if isinstance(value, (int, float)):
        if isinstance(value, float) and not math.isfinite(value):
            return f'<c r="{ref}"{style}/>'
        return f'<c r="{ref}"{style}><v>{value!r}</v></c>'
    text = _xml_text(value)
    return (
        f'<c r="{ref}"{style} t="inlineStr">'
        f'<is><t xml:space="preserve">{text}</t></is></c>'
    )


def _worksheet_xml(headers: list, rows: list[list]) -> str:
    all_rows = []
    if headers:
        all_rows.append((list(headers), True))
    for row in rows:
        all_rows.append((list(row), False))

    column_count = 0
    for row, _bold in all_rows:
        column_count = max(column_count, len(row))

    widths = []
    for column_index in range(column_count):
        header = headers[column_index] if column_index < len(headers) else ""
        width = max(12, min(60, len(xlsx_safe_text(header)) * 2 + 4))
        widths.append(width)

    parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/'
        'spreadsheetml/2006/main">',
    ]
    if widths:
        parts.append("<cols>")
        for index, width in enumerate(widths, start=1):
            parts.append(
                f'<col min="{index}" max="{index}" width="{width}" '
                'customWidth="1"/>'
            )
        parts.append("</cols>")
    parts.append("<sheetData>")
    for row_index, (row, bold) in enumerate(all_rows, start=1):
        parts.append(f'<row r="{row_index}">')
        for column_index in range(1, column_count + 1):
            value = row[column_index - 1] if column_index <= len(row) else None
            parts.append(_cell_xml(row_index, column_index, value, bold))
        parts.append("</row>")
    parts.append("</sheetData></worksheet>")
    return "".join(parts)


def xlsx_bytes(sheets: list[dict]) -> bytes:
    sheets = list(sheets or [])
    if not sheets:
        sheets = [{"name": "Sheet1", "headers": [], "rows": []}]
    names = _sheet_names(sheets)

    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/'
        'content-types">',
        '<Default Extension="rels" ContentType="application/vnd.'
        'openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" ContentType="application/'
        'vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" ContentType="application/'
        'vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    for index in range(1, len(sheets) + 1):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{index}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.worksheet+xml"/>'
        )
    content_types.append("</Types>")

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/'
        '2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/'
        'officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    workbook_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<workbook xmlns="http://schemas.openxmlformats.org/'
        'spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/'
        'relationships"><sheets>',
    ]
    for index, name in enumerate(names, start=1):
        workbook_parts.append(
            f'<sheet name="{_xml_attr(name)}" sheetId="{index}" '
            f'r:id="rId{index}"/>'
        )
    workbook_parts.append("</sheets></workbook>")

    workbook_rels_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/'
        '2006/relationships">',
    ]
    for index in range(1, len(sheets) + 1):
        workbook_rels_parts.append(
            f'<Relationship Id="rId{index}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/'
            'relationships/worksheet" '
            f'Target="worksheets/sheet{index}.xml"/>'
        )
    workbook_rels_parts.append(
        f'<Relationship Id="rId{len(sheets) + 1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/'
        'relationships/styles" Target="styles.xml"/>'
    )
    workbook_rels_parts.append("</Relationships>")

    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/'
        'spreadsheetml/2006/main">'
        "<fonts count=\"2\">"
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="2"><fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill></fills>'
        '<borders count="1"><border><left/><right/><top/><bottom/>'
        "<diagonal/></border></borders>"
        '<cellStyleXfs count="1">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
        "</cellStyleXfs>"
        '<cellXfs count="2">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" '
        'applyFont="1"/>'
        "</cellXfs>"
        '<cellStyles count="1">'
        '<cellStyle name="Normal" xfId="0" builtinId="0"/>'
        "</cellStyles></styleSheet>"
    )

    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "".join(content_types))
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", "".join(workbook_parts))
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            "".join(workbook_rels_parts),
        )
        zf.writestr("xl/styles.xml", styles)
        for index, sheet in enumerate(sheets, start=1):
            headers = _get(sheet, "headers", []) or []
            rows = _get(sheet, "rows", []) or []
            zf.writestr(
                f"xl/worksheets/sheet{index}.xml",
                _worksheet_xml(list(headers), list(rows)),
            )
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# 요약 계산
# ---------------------------------------------------------------------------

def _checklist_summary(items: list[dict]) -> dict:
    counts = {
        "pass": 0,
        "partial": 0,
        "fail": 0,
        "na": 0,
        "not_assessed": 0,
    }
    weighted = 0.0
    denominator = 0.0
    for item in items:
        status = str(_get(item, "status", "not_assessed") or "not_assessed")
        if status not in counts:
            status = "not_assessed"
        counts[status] += 1
        try:
            weight = float(_get(item, "weight", 0) or 0)
        except (TypeError, ValueError):
            weight = 0.0
        if status in ("pass", "partial", "fail"):
            denominator += weight
            if status == "pass":
                weighted += weight
            elif status == "partial":
                weighted += weight * 0.5
    score = round(100 * weighted / denominator, 1) if denominator else 0.0
    total = len(items)
    assessed = total - counts["not_assessed"]
    coverage = round(100 * assessed / total, 1) if total else 0.0
    if score >= 90:
        grade = "A"
    elif score >= 80:
        grade = "B"
    elif score >= 70:
        grade = "C"
    elif score >= 60:
        grade = "D"
    else:
        grade = "F"
    return {
        "counts": counts,
        "score": score,
        "coverage": coverage,
        "grade": grade,
        "total": total,
    }


def _report_data(conn) -> dict:
    documents = db.list_documents(conn)
    clauses = db.list_clauses(conn)
    findings = db.list_findings(conn)
    checklist = db.list_checklist(conn)
    amendments = db.list_amendments(conn)
    evidence = db.list_evidence(conn)
    titles = {_get(doc, "id"): _get(doc, "title") for doc in documents}

    severity_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
    unresolved = 0
    for finding in findings:
        severity = str(_get(finding, "severity", "") or "")
        if severity in severity_counts:
            severity_counts[severity] += 1
        if str(_get(finding, "status", "") or "") not in (
            "resolved", "closed", "dismissed", "ignored",
        ):
            unresolved += 1

    evidence_counts = {
        "valid": 0,
        "expiring": 0,
        "expired": 0,
        "missing": 0,
    }
    for item in evidence:
        status = str(_get(item, "status", "") or "")
        if status in evidence_counts:
            evidence_counts[status] += 1

    try:
        company_name = db.get_setting(conn, "company_name", "")
    except Exception:
        company_name = ""

    return {
        "company_name": company_name,
        "generated_at": db.now_kst(),
        "generated_date": db.today_kst(),
        "documents": documents,
        "clauses": clauses,
        "findings": findings,
        "checklist": checklist,
        "amendments": amendments,
        "evidence": evidence,
        "titles": titles,
        "severity_counts": severity_counts,
        "unresolved": unresolved,
        "evidence_counts": evidence_counts,
        "checklist_summary": _checklist_summary(checklist),
    }


def build_report_xlsx(conn) -> bytes:
    data = _report_data(conn)
    titles = data["titles"]
    summary = data["checklist_summary"]
    counts = summary["counts"]
    severity = data["severity_counts"]
    evidence_counts = data["evidence_counts"]

    summary_rows = [
        ["회사명", data["company_name"]],
        ["생성일", data["generated_date"]],
        ["생성 시각", data["generated_at"]],
        ["문서 수", len(data["documents"])],
        ["조항 수", len(data["clauses"])],
        ["충돌 총계", len(data["findings"])],
        ["충돌 미해결", data["unresolved"]],
        ["심각도 CRITICAL", severity["CRITICAL"]],
        ["심각도 HIGH", severity["HIGH"]],
        ["심각도 MEDIUM", severity["MEDIUM"]],
        ["심각도 LOW", severity["LOW"]],
        ["컴플라이언스 점수", summary["score"]],
        ["컴플라이언스 커버리지", summary["coverage"]],
        ["컴플라이언스 등급", summary["grade"]],
        ["체크리스트 pass", counts["pass"]],
        ["체크리스트 partial", counts["partial"]],
        ["체크리스트 fail", counts["fail"]],
        ["체크리스트 na", counts["na"]],
        ["체크리스트 not_assessed", counts["not_assessed"]],
        ["증빙 총계", len(data["evidence"])],
        ["증빙 valid", evidence_counts["valid"]],
        ["증빙 expiring", evidence_counts["expiring"]],
        ["증빙 expired", evidence_counts["expired"]],
        ["증빙 missing", evidence_counts["missing"]],
    ]

    sheets = [
        {
            "name": "요약",
            "headers": ["지표", "값"],
            "rows": summary_rows,
        },
        {
            "name": "문서",
            "headers": [
                "doc_code", "title", "doc_type", "version",
                "effective_date", "revision_date", "owner_dept",
                "contact", "status", "clause_count",
            ],
            "rows": [
                [
                    _get(doc, "doc_code"),
                    _get(doc, "title"),
                    _get(doc, "doc_type"),
                    _get(doc, "version"),
                    _get(doc, "effective_date"),
                    _get(doc, "revision_date"),
                    _get(doc, "owner_dept"),
                    _get(doc, "contact"),
                    _get(doc, "status"),
                    _get(doc, "clause_count", 0),
                ]
                for doc in data["documents"]
            ],
        },
        {
            "name": "충돌",
            "headers": [
                "finding_code", "rule_code", "severity", "title",
                "status", "doc_a", "doc_b", "recommendation",
            ],
            "rows": [
                [
                    _get(finding, "finding_code"),
                    _get(finding, "rule_code"),
                    _get(finding, "severity"),
                    _get(finding, "title"),
                    _get(finding, "status"),
                    titles.get(_get(finding, "doc_a_id", None), ""),
                    titles.get(_get(finding, "doc_b_id", None), ""),
                    _get(finding, "recommendation"),
                ]
                for finding in data["findings"]
            ],
        },
        {
            "name": "체크리스트",
            "headers": [
                "item_code", "article", "title", "category", "status",
                "weight", "result_reason", "evidence_note",
            ],
            "rows": [
                [
                    _get(item, "item_code"),
                    _get(item, "article"),
                    _get(item, "title"),
                    _get(item, "category"),
                    _get(item, "status"),
                    _get(item, "weight", 0),
                    _get(item, "result_reason"),
                    _get(item, "evidence_note"),
                ]
                for item in data["checklist"]
            ],
        },
        {
            "name": "개정안",
            "headers": [
                "amendment_code", "document", "title", "status",
                "severity", "target_section", "original_text",
                "proposed_text",
            ],
            "rows": [
                [
                    _get(item, "amendment_code"),
                    titles.get(_get(item, "document_id", None), ""),
                    _get(item, "title"),
                    _get(item, "status"),
                    _get(item, "severity"),
                    _get(item, "target_section"),
                    _get(item, "original_text"),
                    _get(item, "proposed_text"),
                ]
                for item in data["amendments"]
            ],
        },
        {
            "name": "증빙",
            "headers": [
                "evidence_code", "title", "evidence_type",
                "related_item_code", "status", "owner_dept",
                "collected_date", "expiry_date", "file_name",
            ],
            "rows": [
                [
                    _get(item, "evidence_code"),
                    _get(item, "title"),
                    _get(item, "evidence_type"),
                    _get(item, "related_item_code"),
                    _get(item, "status"),
                    _get(item, "owner_dept"),
                    _get(item, "collected_date"),
                    _get(item, "expiry_date"),
                    _get(item, "file_name"),
                ]
                for item in data["evidence"]
            ],
        },
    ]
    return xlsx_bytes(sheets)


# ---------------------------------------------------------------------------
# HTML 리포트
# ---------------------------------------------------------------------------

def _esc(value) -> str:
    return html.escape("" if value is None else str(value), quote=True)


def _table(headers: list[str], rows: list[list]) -> str:
    parts = ["<table><thead><tr>"]
    for header in headers:
        parts.append(f"<th>{_esc(header)}</th>")
    parts.append("</tr></thead><tbody>")
    if rows:
        for row in rows:
            parts.append("<tr>")
            for value in row:
                parts.append(f"<td>{_esc(value)}</td>")
            parts.append("</tr>")
    else:
        parts.append(
            f'<tr><td colspan="{max(1, len(headers))}">데이터가 없습니다.</td></tr>'
        )
    parts.append("</tbody></table>")
    return "".join(parts)


def build_report_html(conn) -> str:
    data = _report_data(conn)
    titles = data["titles"]
    summary = data["checklist_summary"]
    counts = summary["counts"]
    severity = data["severity_counts"]
    try:
        audit_rows = db.list_audit(conn, limit=20)
    except Exception:
        audit_rows = []

    severity_rows = [
        [name, severity[name]]
        for name in ("CRITICAL", "HIGH", "MEDIUM", "LOW")
    ]
    finding_rows = []
    for finding in data["findings"]:
        finding_rows.append([
            _get(finding, "finding_code"),
            _get(finding, "rule_code"),
            _get(finding, "severity"),
            _get(finding, "title"),
            _get(finding, "description"),
            titles.get(_get(finding, "doc_a_id", None), ""),
            _get(finding, "evidence_a"),
            titles.get(_get(finding, "doc_b_id", None), ""),
            _get(finding, "evidence_b"),
            _get(finding, "recommendation"),
            _get(finding, "status"),
        ])

    checklist_rows = [
        [
            _get(item, "item_code"),
            _get(item, "article"),
            _get(item, "title"),
            _get(item, "category"),
            _get(item, "status"),
            _get(item, "weight", 0),
            _get(item, "result_reason"),
            _get(item, "evidence_note"),
        ]
        for item in data["checklist"]
    ]
    amendment_rows = [
        [
            _get(item, "amendment_code"),
            titles.get(_get(item, "document_id", None), ""),
            _get(item, "title"),
            _get(item, "status"),
            _get(item, "severity"),
            _get(item, "target_section"),
            _get(item, "rationale"),
        ]
        for item in data["amendments"]
    ]
    evidence_rows = [
        [
            _get(item, "evidence_code"),
            _get(item, "title"),
            _get(item, "evidence_type"),
            _get(item, "related_item_code"),
            _get(item, "status"),
            _get(item, "owner_dept"),
            _get(item, "collected_date"),
            _get(item, "expiry_date"),
            _get(item, "file_name"),
        ]
        for item in data["evidence"]
    ]
    audit_table_rows = [
        [
            _get(item, "ts", _get(item, "created_at")),
            _get(item, "actor"),
            _get(item, "action"),
            _get(item, "entity"),
            _get(item, "entity_id"),
            _get(item, "detail"),
        ]
        for item in audit_rows[:20]
    ]

    version = _esc(getattr(db, "VERSION", "1.0.0"))
    company = _esc(data["company_name"])
    generated = _esc(data["generated_at"])

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>PolicyGuard 감사 리포트</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; padding: 40px; color: #000; background: #fff;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    font-variant-numeric: tabular-nums; line-height: 1.55;
  }}
  header {{ border-bottom: 2px solid #000; padding-bottom: 20px; }}
  h1 {{ margin: 0 0 8px; font-size: 32px; letter-spacing: -0.02em; }}
  h2 {{ margin: 36px 0 12px; font-size: 20px; }}
  .meta {{ color: #333; }}
  .kpis {{
    display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
    gap: 12px; margin: 24px 0;
  }}
  .kpi {{ border: 1px solid #000; padding: 16px; }}
  .kpi .label {{ font-size: 12px; color: #444; }}
  .kpi .value {{ font-size: 28px; font-weight: 700; }}
  table {{ width: 100%; border-collapse: collapse; margin: 12px 0 24px; }}
  th, td {{
    border: 1px solid #bbb; padding: 8px; text-align: left;
    vertical-align: top; overflow-wrap: anywhere; font-size: 13px;
  }}
  th {{ background: #000; color: #fff; }}
  tr:nth-child(even) td {{ background: #f5f5f5; }}
  .badge {{
    display: inline-block; border: 1px solid #000; padding: 2px 8px;
    font-size: 12px; font-weight: 700;
  }}
  footer {{ border-top: 1px solid #000; margin-top: 40px; padding-top: 16px; }}
  @media print {{
    body {{ padding: 0; }}
    h2 {{ break-after: avoid; }}
    table {{ break-inside: auto; }}
    tr {{ break-inside: avoid; }}
  }}
</style>
</head>
<body>
<header>
  <h1>PolicyGuard 감사 리포트</h1>
  <div class="meta">회사명: {company}</div>
  <div class="meta">생성일: {generated}</div>
  <div class="meta">버전: {version}</div>
</header>

<section>
  <h2>요약 KPI</h2>
  <div class="kpis">
    <div class="kpi"><div class="label">문서 수</div>
      <div class="value">{len(data["documents"])}</div></div>
    <div class="kpi"><div class="label">조항 수</div>
      <div class="value">{len(data["clauses"])}</div></div>
    <div class="kpi"><div class="label">충돌 총계</div>
      <div class="value">{len(data["findings"])}</div></div>
    <div class="kpi"><div class="label">미해결 충돌</div>
      <div class="value">{data["unresolved"]}</div></div>
    <div class="kpi"><div class="label">컴플라이언스 점수</div>
      <div class="value">{summary["score"]}</div></div>
    <div class="kpi"><div class="label">커버리지</div>
      <div class="value">{summary["coverage"]}%</div></div>
    <div class="kpi"><div class="label">등급</div>
      <div class="value">{_esc(summary["grade"])}</div></div>
    <div class="kpi"><div class="label">증빙 수</div>
      <div class="value">{len(data["evidence"])}</div></div>
  </div>
  <p>
    <span class="badge">pass {counts["pass"]}</span>
    <span class="badge">partial {counts["partial"]}</span>
    <span class="badge">fail {counts["fail"]}</span>
    <span class="badge">na {counts["na"]}</span>
    <span class="badge">not_assessed {counts["not_assessed"]}</span>
  </p>
</section>

<section>
  <h2>심각도별 충돌</h2>
  {_table(["심각도", "건수"], severity_rows)}
</section>

<section>
  <h2>충돌 상세 목록</h2>
  {_table(
      ["코드", "규칙", "심각도", "제목", "설명", "문서 A", "증거 A",
       "문서 B", "증거 B", "권고", "상태"],
      finding_rows,
  )}
</section>

<section>
  <h2>체크리스트</h2>
  {_table(
      ["코드", "조문", "제목", "분류", "상태", "가중치", "결과 사유", "증빙 메모"],
      checklist_rows,
  )}
</section>

<section>
  <h2>개정안</h2>
  {_table(
      ["코드", "문서", "제목", "상태", "심각도", "대상 구간", "근거"],
      amendment_rows,
  )}
</section>

<section>
  <h2>증빙</h2>
  {_table(
      ["코드", "제목", "유형", "관련 항목", "상태", "담당부서",
       "수집일", "만료일", "파일명"],
      evidence_rows,
  )}
</section>

<section>
  <h2>감사 로그 최근 20건</h2>
  {_table(
      ["시각", "행위자", "작업", "대상", "대상 ID", "상세"],
      audit_table_rows,
  )}
</section>

<footer>본 리포트는 자동 점검 결과이며 법적 자문을 대체하지 않습니다.</footer>
</body>
</html>"""


# ---------------------------------------------------------------------------
# 파일명
# ---------------------------------------------------------------------------

def export_filename(kind: str) -> str:
    today = db.today_kst()
    if kind in (
        "findings", "clauses", "checklist",
        "amendments", "evidence", "facts",
    ):
        return f"policyguard-{kind}-{today}.csv"
    if kind == "xlsx":
        return f"policyguard-audit-report-{today}.xlsx"
    if kind == "html":
        return f"policyguard-audit-report-{today}.html"
    raise ValueError(f"unknown export kind: {kind}")
