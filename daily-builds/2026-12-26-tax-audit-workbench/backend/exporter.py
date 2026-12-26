"""Report exporters: CSV (UTF-8 BOM), XLSX and printable HTML.

Security notes
--------------
* CSV cells starting with ``=``, ``+``, ``-``, ``@`` (or tab/CR after
  optional whitespace) are prefixed with an apostrophe to neutralize
  spreadsheet formula injection. Numeric cells are written as numbers.
* XLSX string cells are sanitized the same way (openpyxl would otherwise
  store a leading '=' as a live formula).
* HTML output escapes every dynamic value.
"""
from __future__ import annotations

import csv
import html
import io
import re
import zipfile
from datetime import datetime
from xml.sax.saxutils import escape as xml_escape

from .classifier import VAT_LABELS
from .compliance import DISCLAIMER

FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value):
    """Neutralize spreadsheet formula injection for text cells."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    stripped = text.lstrip(" \t\r")
    if stripped[:1] in FORMULA_PREFIXES:
        return "'" + text
    return text


def _tz_now() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------------------
# Row builders (shared by CSV / XLSX / HTML)
# ---------------------------------------------------------------------------
SOURCE_LABEL = {"card": "법인카드", "bank": "통장", "invoice": "증빙"}


def journal_columns():
    return [
        ("date", "거래일자"), ("time", "시간"), ("source", "출처"), ("merchant", "거래처"),
        ("account_code", "계정코드"), ("account_name", "계정과목"), ("amount", "금액"),
        ("supply_amount", "공급가액"), ("vat_amount", "세액"), ("vat_label", "부가세처리"),
        ("debit_account", "차변계정"), ("debit_amount", "차변금액"),
        ("credit_account", "대변계정"), ("credit_amount", "대변금액"),
        ("memo", "적요"), ("txn_id", "전표ID"), ("review_status", "검토상태"), ("review_memo", "검토메모"),
    ]


def journal_rows(txns: list[dict]) -> list[dict]:
    rows = []
    for t in txns:
        lines = t.get("journal") or []
        if not isinstance(lines, list) or not lines:
            continue
        debit = [l for l in lines if l.get("side") == "차변"]
        credit = [l for l in lines if l.get("side") == "대변"]
        rows.append({
            "date": t.get("txn_date", ""),
            "time": t.get("txn_time", ""),
            "source": SOURCE_LABEL.get(t.get("source"), t.get("source", "")),
            "merchant": t.get("merchant", ""),
            "account_code": t.get("account_code") or "",
            "account_name": t.get("account_name") or "",
            "amount": int(t.get("amount") or 0),
            "supply_amount": t.get("supply_amount") if t.get("supply_amount") is not None else "",
            "vat_amount": t.get("vat_amount") if t.get("vat_amount") is not None else "",
            "vat_label": VAT_LABELS.get(t.get("vat_treatment", "NONE"), ""),
            "debit_account": " + ".join(f"{l['account_code']} {l['account_name']}" for l in debit) or "—",
            "debit_amount": sum(int(l.get("amount", 0)) for l in debit),
            "credit_account": " + ".join(f"{l['account_code']} {l['account_name']}" for l in credit) or "—",
            "credit_amount": sum(int(l.get("amount", 0)) for l in credit),
            "memo": t.get("memo", ""),
            "txn_id": t.get("id", ""),
            "review_status": t.get("review_status", "미검토"),
            "review_memo": t.get("review_memo", ""),
        })
    return rows


def findings_columns():
    return [
        ("severity", "등급"), ("code", "코드"), ("title", "항목"), ("reason", "근거 사유"),
        ("recommendation", "권고 조치"), ("risk_points", "위험점수"), ("txn_count", "대상 거래"),
        ("status", "검토상태"), ("memo", "검토메모"), ("id", "이슈ID"),
    ]


def findings_rows(findings: list[dict]) -> list[dict]:
    rows = []
    for f in findings:
        ids = f.get("transaction_ids") or []
        if isinstance(ids, str):
            try:
                import json
                ids = json.loads(ids)
            except ValueError:
                ids = []
        rows.append({
            "severity": f.get("severity", ""),
            "code": f.get("code", ""),
            "title": f.get("title", ""),
            "reason": f.get("reason", ""),
            "recommendation": f.get("recommendation", ""),
            "risk_points": int(f.get("risk_points") or 0),
            "txn_count": len(ids),
            "status": f.get("status", "미검토"),
            "memo": f.get("memo", ""),
            "id": f.get("id", ""),
        })
    return rows


def recon_columns():
    return [
        ("type_label", "대조 유형"), ("status", "상태"), ("detail", "상세"),
        ("amount_diff", "금액차"), ("date_diff", "일자차"), ("score", "매칭점수"),
        ("card_txn_id", "카드거래ID"), ("bank_txn_id", "통장거래ID"), ("invoice_txn_id", "증빙거래ID"),
    ]


RECON_TYPE_LABEL = {
    "card_invoice": "카드 ↔ 증빙",
    "bank_invoice": "통장 ↔ 증빙",
    "unmatched_invoice": "미결제 증빙",
    "unmatched_card": "카드 단독(증빙 참고)",
    "unmatched_bank": "통장 단독(증빙 누락)",
    "card_settlement": "카드 사용 ↔ 카드대금 출금",
}


def recon_rows(recons: list[dict]) -> list[dict]:
    rows = []
    for r in recons:
        rows.append({
            "type_label": RECON_TYPE_LABEL.get(r.get("match_type"), r.get("match_type", "")),
            "status": r.get("status", ""),
            "detail": r.get("detail", ""),
            "amount_diff": int(r.get("amount_diff") or 0),
            "date_diff": int(r.get("date_diff") or 0),
            "score": int(r.get("score") or 0),
            "card_txn_id": r.get("card_txn_id") or "",
            "bank_txn_id": r.get("bank_txn_id") or "",
            "invoice_txn_id": r.get("invoice_txn_id") or "",
        })
    return rows


def checklist_columns():
    return [("code", "코드"), ("category", "분류"), ("title", "항목"), ("detail", "상세"),
            ("status", "상태"), ("memo", "메모")]


def checklist_rows(checklist: list[dict]) -> list[dict]:
    return [
        {"code": c.get("code", ""), "category": c.get("category", ""), "title": c.get("title", ""),
         "detail": c.get("detail", ""), "status": c.get("status", "대기"), "memo": c.get("memo", "")}
        for c in checklist
    ]


# ---------------------------------------------------------------------------
# CSV
# ---------------------------------------------------------------------------
def to_csv_bytes(columns: list[tuple[str, str]], rows: list[dict]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow([label for _, label in columns])
    for row in rows:
        writer.writerow([sanitize_csv_cell(row.get(key, "")) for key, _ in columns])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


# ---------------------------------------------------------------------------
# XLSX
# ---------------------------------------------------------------------------
def _col_letter(idx: int) -> str:
    """1-indexed column number -> letter."""
    out = ""
    while idx:
        idx, rem = divmod(idx - 1, 26)
        out = chr(65 + rem) + out
    return out


def _write_xlsx_stdlib(sheets: list[dict]) -> bytes:
    """Minimal dependency-free XLSX writer (inline strings)."""
    content_types = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
                     '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
                     '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
                     '<Default Extension="xml" ContentType="application/xml"/>',
                     '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
                     '<Override PartName="/xl/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>']
    for i in range(1, len(sheets) + 1):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    content_types.append("</Types>")

    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/>'
            '</Relationships>')

    wb_xml = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
              '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
              'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets>']
    wb_rels = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
               '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">']
    for i, sheet in enumerate(sheets, start=1):
        wb_xml.append(f'<sheet name="{xml_escape(sheet["name"][:31])}" sheetId="{i}" r:id="rId{i}"/>')
        wb_rels.append(f'<Relationship Id="rId{i}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet{i}.xml"/>')
    wb_xml.append("</sheets></workbook>")
    wb_rels.append(f'<Relationship Id="rId{len(sheets) + 1}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>')
    wb_rels.append("</Relationships>")

    styles = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
              '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
              '<fonts count="2"><font><sz val="10"/><name val="Malgun Gothic"/></font>'
              '<font><b/><sz val="10"/><color rgb="FFFFFFFF"/><name val="Malgun Gothic"/></font></fonts>'
              '<fills count="3"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'
              '<fill><patternFill patternType="solid"><fgColor rgb="FF1A1A1A"/><bgColor indexed="64"/></patternFill></fill></fills>'
              '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
              '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
              '<cellXfs count="2"><xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
              '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" applyFont="1" applyFill="1"/></cellXfs>'
              '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
              '</styleSheet>')

    zip_buf = io.BytesIO()
    with zipfile.ZipFile(zip_buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("_rels/.rels", rels)
        zf.writestr("[Content_Types].xml", "".join(content_types))
        zf.writestr("xl/workbook.xml", "".join(wb_xml))
        zf.writestr("xl/_rels/workbook.xml.rels", "".join(wb_rels))
        zf.writestr("xl/styles.xml", styles)
        for i, sheet in enumerate(sheets, start=1):
            parts = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
                     '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">']
            cols = sheet.get("columns", [])
            if cols:
                parts.append("<cols>")
                for ci, (_, label) in enumerate(cols, start=1):
                    width = min(max(12, len(str(label)) * 2 + 4), 60)
                    parts.append(f'<col min="{ci}" max="{ci}" width="{width}" customWidth="1"/>')
                parts.append("</cols>")
            parts.append("<sheetData>")
            header = [label for _, label in cols]
            def _row_vals(r):
                vals = []
                for k, _ in cols:
                    v = r.get(k, "")
                    if isinstance(v, bool):
                        vals.append("TRUE" if v else "FALSE")
                    elif isinstance(v, (int, float)):
                        vals.append(v)
                    else:
                        vals.append(_xlsx_str(v))
                return vals
            all_rows = [header] + [_row_vals(r) for r in sheet.get("rows", [])]
            for ri, row_vals in enumerate(all_rows, start=1):
                parts.append(f'<row r="{ri}">')
                for ci, val in enumerate(row_vals, start=1):
                    ref = f"{_col_letter(ci)}{ri}"
                    if ri == 1:
                        parts.append(f'<c r="{ref}" s="1" t="inlineStr"><is><t>{xml_escape(str(val))}</t></is></c>')
                    elif isinstance(val, bool):
                        parts.append(f'<c r="{ref}" t="b"><v>{1 if val else 0}</v></c>')
                    elif isinstance(val, int):
                        parts.append(f'<c r="{ref}"><v>{val}</v></c>')
                    elif isinstance(val, float):
                        parts.append(f'<c r="{ref}"><v>{val}</v></c>')
                    else:
                        text = "" if val is None else str(val)
                        if text == "":
                            continue
                        parts.append(f'<c r="{ref}" t="inlineStr"><is><t xml:space="preserve">{xml_escape(text)}</t></is></c>')
                parts.append("</row>")
            parts.append("</sheetData></worksheet>")
            zf.writestr(f"xl/worksheets/sheet{i}.xml", "".join(parts))
    return zip_buf.getvalue()


def _xlsx_str(value) -> str:
    if value is None:
        return ""
    text = str(value)
    stripped = text.lstrip(" \t\r")
    if stripped[:1] in FORMULA_PREFIXES:
        return "'" + text
    return text


def _write_xlsx_openpyxl(sheets: list[dict]) -> bytes:
    from openpyxl import Workbook  # type: ignore
    from openpyxl.styles import Alignment, Font, PatternFill  # type: ignore
    from openpyxl.utils import get_column_letter  # type: ignore

    wb = Workbook()
    wb.remove(wb.active)
    header_fill = PatternFill("solid", fgColor="1A1A1A")
    header_font = Font(color="FFFFFF", bold=True, size=10, name="Malgun Gothic")
    body_font = Font(size=10, name="Malgun Gothic")
    for sheet in sheets:
        ws = wb.create_sheet(title=sheet["name"][:31])
        cols = sheet["columns"]
        ws.append([label for _, label in cols])
        for cell in ws[1]:
            cell.fill = header_fill
            cell.font = header_font
            cell.alignment = Alignment(vertical="center")
        ws.row_dimensions[1].height = 20
        number_cols = set()
        for ri, row in enumerate(sheet.get("rows", []), start=2):
            for ci, (key, label) in enumerate(cols, start=1):
                value = row.get(key, "")
                if isinstance(value, bool):
                    value = "TRUE" if value else "FALSE"
                elif isinstance(value, (int, float)) and not isinstance(value, bool):
                    number_cols.add(ci)
                elif value is not None:
                    value = _xlsx_str(value)
                if value == "":
                    value = None
                cell = ws.cell(row=ri, column=ci, value=value)
                cell.font = body_font
                if isinstance(value, (int, float)) and not isinstance(value, bool):
                    cell.number_format = "#,##0"
                    cell.alignment = Alignment(horizontal="right")
                else:
                    cell.alignment = Alignment(vertical="top", wrap_text=False)
        for ci, (_, label) in enumerate(cols, start=1):
            width = max(12, min(60, max(len(str(label)) * 2 + 4, 12)))
            for row in sheet.get("rows", [])[:200]:
                v = row.get(cols[ci - 1][0], "")
                if isinstance(v, str):
                    width = max(width, min(60, len(v) * 1.4 + 4))
            ws.column_dimensions[get_column_letter(ci)].width = width
        ws.freeze_panes = "A2"
        if sheet.get("rows"):
            ws.auto_filter.ref = f"A1:{get_column_letter(len(cols))}{len(sheet['rows']) + 1}"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_workbook_sheets(workspace: dict, summary: dict, txns: list[dict], findings: list[dict],
                          recons: list[dict], checklist: list[dict]) -> list[dict]:
    summary_rows = [
        {"item": "워크스페이스", "value": workspace.get("name", "")},
        {"item": "분석 기간", "value": f"{workspace.get('period_start', '')} ~ {workspace.get('period_end', '')}"},
        {"item": "생성 시각", "value": _tz_now()},
        {"item": "데이터 구분", "value": "샘플(가상)" if workspace.get("is_demo") else "고객 업로드"},
        {"item": "총 거래 건수", "value": summary.get("txn_count", 0)},
        {"item": "총 지출액(카드+통장출금)", "value": summary.get("expense_total", 0)},
        {"item": "카드 사용 합계", "value": summary.get("card_total", 0)},
        {"item": "통장 출금 합계", "value": summary.get("bank_out_total", 0)},
        {"item": "증빙 금액 합계", "value": summary.get("invoice_total", 0)},
        {"item": "이상거래 총 건수", "value": summary.get("finding_count", 0)},
        {"item": "HIGH 이슈", "value": summary.get("severity_counts", {}).get("HIGH", 0)},
        {"item": "MEDIUM 이슈", "value": summary.get("severity_counts", {}).get("MEDIUM", 0)},
        {"item": "LOW 이슈", "value": summary.get("severity_counts", {}).get("LOW", 0)},
        {"item": "위험지수(0~100)", "value": summary.get("risk_index", 0)},
        {"item": "대조 불일치 건수", "value": summary.get("recon_issue_count", 0)},
        {"item": "", "value": ""},
        {"item": "면책", "value": DISCLAIMER},
    ]
    return [
        {"name": "요약", "columns": [("item", "항목"), ("value", "값")], "rows": summary_rows},
        {"name": "분개장", "columns": journal_columns(), "rows": journal_rows(txns)},
        {"name": "이상거래", "columns": findings_columns(), "rows": findings_rows(findings)},
        {"name": "교차대조", "columns": recon_columns(), "rows": recon_rows(recons)},
        {"name": "체크리스트", "columns": checklist_columns(), "rows": checklist_rows(checklist)},
    ]


def export_xlsx(workspace: dict, summary: dict, txns: list[dict], findings: list[dict],
                recons: list[dict], checklist: list[dict], force_stdlib: bool = False) -> bytes:
    sheets = build_workbook_sheets(workspace, summary, txns, findings, recons, checklist)
    if not force_stdlib:
        try:
            return _write_xlsx_openpyxl(sheets)
        except ImportError:
            pass
    return _write_xlsx_stdlib(sheets)


# ---------------------------------------------------------------------------
# Printable HTML report
# ---------------------------------------------------------------------------
REPORT_CSS = """
:root{--ink:#0A0A0A;--muted:#666;--line:#D4D4D4;--soft:#F5F5F5;--hi:#B42318;--mid:#8A5A00;--low:#4B5563;}
*{box-sizing:border-box;}
html,body{margin:0;padding:0;background:#FFFFFF;color:var(--ink);font-family:'Malgun Gothic','Apple SD Gothic Neo',Arial,sans-serif;font-size:11px;line-height:1.55;}
.page{max-width:1080px;margin:0 auto;padding:32px 36px 48px;}
header{border-bottom:2px solid var(--ink);padding-bottom:14px;margin-bottom:20px;display:flex;justify-content:space-between;align-items:flex-end;gap:20px;}
.wordmark{font-family:'Consolas','Courier New',monospace;font-size:13px;letter-spacing:.22em;font-weight:700;}
h1{font-size:20px;margin:6px 0 2px;letter-spacing:-.01em;}
.meta{color:var(--muted);font-size:10.5px;}
.tag{display:inline-block;border:1px solid var(--ink);padding:1px 6px;font-size:9.5px;letter-spacing:.06em;text-transform:uppercase;}
h2{font-size:13px;margin:26px 0 8px;padding-bottom:5px;border-bottom:1px solid var(--ink);letter-spacing:.02em;}
h2 .no{font-family:'Consolas','Courier New',monospace;color:var(--muted);margin-right:6px;}
.kpis{display:grid;grid-template-columns:repeat(6,1fr);border:1px solid var(--ink);}
.kpi{padding:9px 10px;border-right:1px solid var(--line);}
.kpi:last-child{border-right:none;}
.kpi .l{font-size:9.5px;color:var(--muted);letter-spacing:.03em;}
.kpi .v{font-size:15px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:2px;}
table{width:100%;border-collapse:collapse;margin:6px 0 4px;font-size:10.5px;}
th{background:var(--soft);text-align:left;font-weight:700;border-top:1px solid var(--ink);border-bottom:1px solid var(--ink);padding:5px 6px;}
td{border-bottom:1px solid var(--line);padding:5px 6px;vertical-align:top;}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap;}
code,.mono{font-family:'Consolas','Courier New',monospace;font-size:10px;}
.badge{display:inline-block;border:1px solid currentColor;padding:0 5px;font-size:9.5px;font-weight:700;letter-spacing:.04em;}
.sev-HIGH{color:var(--hi);} .sev-MEDIUM{color:var(--mid);} .sev-LOW{color:var(--low);}
.small{font-size:10px;color:var(--muted);}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:18px;}
.note{border:1px solid var(--line);padding:9px 11px;font-size:10px;color:#333;margin-top:10px;}
footer{margin-top:28px;border-top:1px solid var(--ink);padding-top:10px;font-size:9.5px;color:var(--muted);}
@page{size:A4;margin:12mm;}
@media print{
  .page{max-width:none;padding:0;}
  h2{break-after:avoid;}
  tr{break-inside:avoid;}
  thead{display:table-header-group;}
  .no-print{display:none;}
}
"""


def _e(value) -> str:
    return html.escape("" if value is None else str(value))


def _badge(sev: str) -> str:
    return f'<span class="badge sev-{_e(sev)}">{_e(sev)}</span>'


def export_html_report(workspace: dict, summary: dict, txns: list[dict], findings: list[dict],
                       recons: list[dict], checklist: list[dict], vat: list[dict] | None = None,
                       withholding: list[dict] | None = None) -> str:
    vat = vat or []
    withholding = withholding or []
    sev_counts = summary.get("severity_counts", {})
    accounts = summary.get("account_breakdown", [])
    recon_issues = [r for r in recons if r.get("status") not in ("MATCHED", "CARD_ONLY")]
    demo_badge = '<span class="tag">샘플(가상) 데이터</span>' if workspace.get("is_demo") else ""

    parts = [
        "<!DOCTYPE html><html lang=\"ko\"><head><meta charset=\"utf-8\">",
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
        f"<title>LedgerGuard 감사 검토 리포트 — {_e(workspace.get('name'))}</title>",
        f"<style>{REPORT_CSS}</style></head><body><div class=\"page\">",
        "<header><div>",
        "<div class=\"wordmark\">LEDGERGUARD</div>",
        "<h1>세무·회계 감사 검토 리포트</h1>",
        f"<div class=\"meta\">{_e(workspace.get('name'))} · 분석 기간 {_e(workspace.get('period_start'))} ~ {_e(workspace.get('period_end'))} · "
        f"생성 {_e(_tz_now())}</div></div>",
        f"<div>{demo_badge}</div></header>",
        "<h2><span class=\"no\">01</span>요약</h2>",
        "<div class=\"kpis\">",
        f"<div class=\"kpi\"><div class=\"l\">총 거래</div><div class=\"v\">{summary.get('txn_count', 0):,}</div></div>",
        f"<div class=\"kpi\"><div class=\"l\">총 지출액</div><div class=\"v\">{summary.get('expense_total', 0):,}</div></div>",
        f"<div class=\"kpi\"><div class=\"l\">HIGH 이슈</div><div class=\"v\">{sev_counts.get('HIGH', 0)}</div></div>",
        f"<div class=\"kpi\"><div class=\"l\">MEDIUM</div><div class=\"v\">{sev_counts.get('MEDIUM', 0)}</div></div>",
        f"<div class=\"kpi\"><div class=\"l\">LOW</div><div class=\"v\">{sev_counts.get('LOW', 0)}</div></div>",
        f"<div class=\"kpi\"><div class=\"l\">위험지수</div><div class=\"v\">{summary.get('risk_index', 0)}</div></div>",
        "</div>",
        "<div class=\"grid2\">",
        "<div><h2><span class=\"no\">02</span>계정과목별 지출</h2><table><thead><tr><th>계정</th><th class=\"num\">금액</th><th class=\"num\">건수</th></tr></thead><tbody>",
    ]
    for a in accounts[:20]:
        parts.append(
            f"<tr><td><span class=\"mono\">{_e(a.get('account_code'))}</span> {_e(a.get('account_name'))}</td>"
            f"<td class=\"num\">{int(a.get('amount', 0)):,}</td><td class=\"num\">{int(a.get('count', 0)):,}</td></tr>"
        )
    if not accounts:
        parts.append("<tr><td colspan=\"3\">데이터 없음</td></tr>")
    parts.append("</tbody></table></div>")

    parts.append(
        "<div><h2><span class=\"no\">03</span>교차대조 불일치</h2><table><thead><tr><th>유형</th><th>상태</th><th>상세</th></tr></thead><tbody>"
    )
    for r in recon_issues[:40]:
        parts.append(
            f"<tr><td>{_e(RECON_TYPE_LABEL.get(r.get('match_type'), r.get('match_type')))}</td>"
            f"<td class=\"mono\">{_e(r.get('status'))}</td><td>{_e(r.get('detail'))}</td></tr>"
        )
    if not recon_issues:
        parts.append("<tr><td colspan=\"3\">불일치 없음</td></tr>")
    parts.append("</tbody></table></div></div>")

    parts.append("<h2><span class=\"no\">04</span>이상거래 탐지 결과</h2>")
    parts.append("<table><thead><tr><th>등급</th><th>코드</th><th>항목</th><th>근거 사유</th><th>권고 조치</th><th>상태</th></tr></thead><tbody>")
    for f in findings:
        parts.append(
            f"<tr><td>{_badge(str(f.get('severity', '')))}</td><td class=\"mono\">{_e(f.get('code'))}</td>"
            f"<td>{_e(f.get('title'))}</td><td>{_e(f.get('reason'))}</td><td>{_e(f.get('recommendation'))}</td>"
            f"<td>{_e(f.get('status', '미검토'))}</td></tr>"
        )
    if not findings:
        parts.append("<tr><td colspan=\"6\">탐지된 이상거래 없음</td></tr>")
    parts.append("</tbody></table>")

    parts.append("<h2><span class=\"no\">05</span>분개 제안 (분개장)</h2>")
    parts.append("<table><thead><tr><th>일자</th><th>거래처</th><th>계정코드</th><th>계정과목</th><th>차변</th><th>대변</th><th class=\"num\">금액</th><th>부가세</th></tr></thead><tbody>")
    for t in txns:
        if t.get("direction") != "out" or not t.get("account_code") or not (t.get("journal") or []):
            continue
        lines = t.get("journal") or []
        debit = " + ".join(f"{l['account_code']} {l['account_name']} {int(l['amount']):,}" for l in lines if l.get("side") == "차변")
        credit = " + ".join(f"{l['account_code']} {l['account_name']} {int(l['amount']):,}" for l in lines if l.get("side") == "대변")
        parts.append(
            f"<tr><td class=\"mono\">{_e(t.get('txn_date'))}</td><td>{_e(t.get('merchant'))}</td>"
            f"<td class=\"mono\">{_e(t.get('account_code'))}</td><td>{_e(t.get('account_name'))}</td>"
            f"<td>{_e(debit)}</td><td>{_e(credit)}</td><td class=\"num\">{int(t.get('amount') or 0):,}</td>"
            f"<td>{_e(VAT_LABELS.get(t.get('vat_treatment', 'NONE'), ''))}</td></tr>"
        )
    parts.append("</tbody></table>")

    parts.append("<h2><span class=\"no\">06</span>부가세·원천세 검토 후보</h2>")
    parts.append("<div class=\"grid2\"><div><table><thead><tr><th>부가세 처리</th><th>계정</th><th class=\"num\">건수</th><th class=\"num\">세액 합계</th></tr></thead><tbody>")
    for label, key in (("공제 후보", "DEDUCT"), ("불공제 후보", "NON_DEDUCT"), ("검토 필요", "REVIEW")):
        rows = [v for v in vat if v.get("treatment") == key]
        parts.append(f"<tr><td>{label}</td><td>—</td><td class=\"num\">{len(rows)}</td><td class=\"num\">{sum(int(v.get('vat_amount') or 0) for v in rows):,}</td></tr>")
    parts.append("</tbody></table></div><div><table><thead><tr><th>원천세 유형</th><th class=\"num\">건수</th><th class=\"num\">예상 세액</th></tr></thead><tbody>")
    for label in ("사업소득", "기타소득", "일용근로"):
        rows = [w for w in withholding if w.get("income_type") == label]
        parts.append(f"<tr><td>{label}</td><td class=\"num\">{len(rows)}</td><td class=\"num\">{sum(int(w.get('estimated_tax') or 0) for w in rows):,}</td></tr>")
    parts.append("</tbody></table></div></div>")

    parts.append("<h2><span class=\"no\">07</span>마감 체크리스트</h2>")
    parts.append("<table><thead><tr><th>코드</th><th>분류</th><th>항목</th><th>상세</th><th>상태</th><th>메모</th></tr></thead><tbody>")
    for c in checklist:
        parts.append(
            f"<tr><td class=\"mono\">{_e(c.get('code'))}</td><td>{_e(c.get('category'))}</td><td>{_e(c.get('title'))}</td>"
            f"<td>{_e(c.get('detail'))}</td><td>{_e(c.get('status', '대기'))}</td><td>{_e(c.get('memo', ''))}</td></tr>"
        )
    parts.append("</tbody></table>")

    parts.append(f"<div class=\"note\"><strong>면책 안내</strong> — {_e(DISCLAIMER)} 본 리포트의 탐지 결과는 추가 확인이 필요한 후보이며, "
                 "특정 절세·환급·수익을 보장하지 않습니다. 샘플 데이터는 전부 가상입니다.</div>")
    parts.append("<footer>LedgerGuard v1.0.0 · 로컬 생성 문서 · 무단 배포 금지</footer>")
    parts.append("</div></body></html>")
    return "".join(parts)
