from __future__ import annotations

# CSV · XLSX · HTML 인쇄 리포트 내보내기 모듈
# DB를 직접 열지 않고 인자로 받은 행과 리포트 dict만 사용한다.

import math
import csv
import html
import io
import re
import zipfile


# 시그널 코드 한국어 라벨 (signals 모듈과의 순환 import를 피하기 위한 자체 상수)
SIGNAL_CODE_LABELS = {
    "USAGE_DROP": "사용 급감",
    "PAYMENT_FAILED": "결제 실패",
    "CHAMPION_LEFT": "챔피언 이탈",
    "ONBOARDING_STALL": "온보딩 정체",
    "SEAT_CONTRACTION": "좌석 축소",
    "TICKET_SPIKE": "지원 이슈 급증",
    "RENEWAL_APPROACHING": "갱신 임박",
    "LOW_ENGAGEMENT": "저활용",
    "CSAT_LOW": "낮은 만족도",
}

GRADE_LABELS = {"HEALTHY": "건강", "WATCH": "관찰", "AT_RISK": "위험", "CRITICAL": "심각"}

ACCOUNT_HEADERS = [
    "계정코드", "고객명", "세그먼트", "플랜", "MRR", "헬스스코어", "등급",
    "사용률점수", "좌석점수", "결제점수", "티켓점수", "온보딩점수",
    "RFM", "RFM점수", "RFM세그먼트", "활성좌석", "좌석활용률",
    "30일활성일", "마지막사용후일수", "추이비율", "온보딩완료율",
    "열린티켓", "실패송장", "갱신까지일수",
]

SIGNAL_HEADERS = [
    "계정코드", "고객명", "시그널코드", "시그널명", "심각도",
    "제목", "상세", "값", "임계값", "감지시각", "확인여부",
]

RUN_HEADERS = [
    "실행코드", "플레이북코드", "플레이북명", "계정코드", "고객명",
    "시그널코드", "상태", "담당", "기한", "지연여부", "생성일", "완료일", "메모",
]

AUDIT_HEADERS = ["시각", "actor", "action", "entity", "entity_id", "detail"]


def csv_safe(value):
    """CSV 수식 인젝션을 막는다. 숫자는 그대로, None은 빈 문자열로 둔다."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return str(value)
    if isinstance(value, (int, float)):
        return value
    s = str(value)
    stripped = s.lstrip()
    if stripped and stripped[0] in ("=", "+", "-", "@", "\t", "\r", "|"):
        return "'" + s
    return s
def build_csv(headers: list[str], rows: list[list]) -> bytes:
    """헤더와 행을 UTF-8 BOM CSV 바이트로 만든다."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf)
    writer.writerow([csv_safe(h) for h in headers])
    for row in rows:
        writer.writerow([csv_safe(v) for v in row])
    return buf.getvalue().encode("utf-8-sig")


def _num(value, default=0):
    """숫자로 변환할 수 없으면 기본값을 반환한다."""
    try:
        if value is None or value == "":
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _account_rows(health_report: dict) -> list[list]:
    """헬스 리포트 행을 계정 CSV/XLSX 행으로 변환한다."""
    labels = (health_report or {}).get("rfm_segment_labels", {}) or {}
    rows = []
    for r in (health_report or {}).get("rows", []) or []:
        seg = r.get("rfm_segment", "")
        rows.append([
            r.get("account_code", ""),
            r.get("name", ""),
            r.get("segment", ""),
            r.get("plan", ""),
            r.get("mrr", 0),
            r.get("health_score", 0),
            r.get("health_grade", ""),
            r.get("usage_score", 0),
            r.get("seats_score", 0),
            r.get("payment_score", 0),
            r.get("tickets_score", 0),
            r.get("onboarding_score", 0),
            r.get("rfm", ""),
            r.get("rfm_score", 0),
            labels.get(seg, seg),
            r.get("latest_active_seats", 0),
            round(_num(r.get("seat_utilization")) * 100, 1),
            r.get("active_days_30", 0),
            "" if r.get("days_since_active") is None else r.get("days_since_active"),
            round(_num(r.get("trend_ratio")), 4),
            r.get("completion_pct", 0),
            r.get("open_ticket_count", 0),
            r.get("failed_invoice_count", 0),
            r.get("days_to_renewal", ""),
        ])
    return rows


def accounts_csv_bytes(health_report: dict) -> bytes:
    """고객 헬스스코어 CSV를 만든다."""
    return build_csv(ACCOUNT_HEADERS, _account_rows(health_report))


def _signal_rows(signals: list[dict]) -> list[list]:
    """시그널 목록을 CSV/XLSX 행으로 변환한다."""
    rows = []
    for s in signals or []:
        code = s.get("signal_code", "")
        rows.append([
            s.get("account_code", ""),
            s.get("account_name", s.get("name", "")),
            code,
            s.get("signal_name") or SIGNAL_CODE_LABELS.get(code, code),
            s.get("severity", ""),
            s.get("title", ""),
            s.get("detail", ""),
            s.get("value", ""),
            s.get("threshold", ""),
            s.get("detected_at", ""),
            "확인" if s.get("acknowledged") else "미확인",
        ])
    return rows


def signals_csv_bytes(signals: list[dict]) -> bytes:
    """이탈 시그널 CSV를 만든다."""
    return build_csv(SIGNAL_HEADERS, _signal_rows(signals))


def _cohort_table(cohort: dict) -> tuple[list[str], list[list]]:
    """코호트 dict를 헤더와 행으로 변환한다."""
    cohort = cohort or {}
    periods = int(cohort.get("periods") or 12)
    prefix = "M" if cohort.get("kind") == "monthly" else "W"
    headers = ["코호트", "규모", "초기MRR"] + [f"{prefix}{i}" for i in range(periods)]
    rows = []
    for c in cohort.get("cohorts", []) or []:
        pcts = list(c.get("pcts", []) or [])
        pcts = (pcts + [None] * periods)[:periods]
        rows.append(
            [c.get("cohort", ""), c.get("size", 0), c.get("initial_mrr", 0)]
            + ["" if v is None else v for v in pcts]
        )
    return headers, rows


def cohort_csv_bytes(cohort: dict) -> bytes:
    """코호트 리텐션 CSV를 만든다. 값은 pcts 기준이며 None은 빈 문자열이다."""
    headers, rows = _cohort_table(cohort)
    return build_csv(headers, rows)


def _run_items(runs) -> list[dict]:
    """runs 인자가 dict면 items를, 리스트면 그대로 반환한다."""
    if isinstance(runs, dict):
        return list(runs.get("items", []) or [])
    return list(runs or [])


def _run_rows(runs) -> list[list]:
    """플레이북 실행 목록을 CSV/XLSX 행으로 변환한다."""
    rows = []
    for item in _run_items(runs):
        if "is_overdue" in item:
            overdue = "지연" if item.get("is_overdue") else ""
        else:
            overdue = ""
        rows.append([
            item.get("run_code", item.get("code", "")),
            item.get("playbook_code", ""),
            item.get("playbook_name", ""),
            item.get("account_code", ""),
            item.get("account_name", item.get("name", "")),
            item.get("signal_code", ""),
            item.get("status", ""),
            item.get("assigned_to", item.get("assignee", "")),
            item.get("due_date", ""),
            overdue,
            item.get("created_at", ""),
            item.get("completed_at", ""),
            item.get("note", ""),
        ])
    return rows


def runs_csv_bytes(runs: list[dict]) -> bytes:
    """플레이북 실행 CSV를 만든다."""
    return build_csv(RUN_HEADERS, _run_rows(runs))


# ---------------------------------------------------------------------------
# XLSX 생성 (표준 라이브러리 zipfile + XML)
# ---------------------------------------------------------------------------

def _xml_escape(value) -> str:
    """XML 특수문자를 이스케이프하고 허용되지 않는 제어문자를 제거한다."""
    s = str(value)
    s = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", s)
    return (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&apos;")
    )


def _col_letter(idx: int) -> str:
    """0 기반 열 인덱스를 A, B, ..., Z, AA 형식으로 변환한다."""
    letters = ""
    n = idx
    while True:
        letters = chr(ord("A") + n % 26) + letters
        n = n // 26 - 1
        if n < 0:
            return letters


def _sheet_name(name, index: int) -> str:
    """시트명을 31자로 제한하고 금지 문자를 제거한다."""
    cleaned = re.sub(r"[\[\]:*?/\\]", "", str(name or ""))[:31].strip()
    return cleaned or f"Sheet{index + 1}"


def _cell_xml(ref: str, value, header: bool = False) -> str:
    """셀 하나를 XLSX XML로 만든다."""
    style = ' s="1"' if header else ""
    if value is None or value == "":
        return f'<c r="{ref}"{style}/>'
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        text = _xml_escape(str(value)[:32767])
        return (
            f'<c r="{ref}" t="inlineStr"{style}>'
            f'<is><t xml:space="preserve">{text}</t></is></c>'
        )
    if not math.isfinite(value):
        return f'<c r="{ref}"{style}/>'
    number = repr(value) if isinstance(value, float) else str(value)
    return f'<c r="{ref}"{style}><v>{number}</v></c>'
def _sheet_xml(headers: list[str], rows: list[list]) -> str:
    """워크시트 XML을 만든다."""
    col_count = max([len(headers)] + [len(r) for r in rows] + [1])
    cols = "".join(
        f'<col min="{i + 1}" max="{i + 1}" width="16" customWidth="1"/>'
        for i in range(col_count)
    )
    parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">',
        f"<cols>{cols}</cols>",
        "<sheetData>",
    ]
    all_rows = [list(headers)] + [list(r) for r in rows]
    for r_idx, row in enumerate(all_rows, start=1):
        cells = "".join(
            _cell_xml(f"{_col_letter(c_idx)}{r_idx}", value, header=(r_idx == 1))
            for c_idx, value in enumerate(row)
        )
        parts.append(f'<row r="{r_idx}">{cells}</row>')
    parts.append("</sheetData></worksheet>")
    return "".join(parts)


_STYLES_XML = (
    '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
    '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
    '<fonts count="2">'
    '<font><sz val="11"/><name val="Calibri"/></font>'
    '<font><b/><sz val="11"/><name val="Calibri"/></font>'
    "</fonts>"
    '<fills count="2">'
    '<fill><patternFill patternType="none"/></fill>'
    '<fill><patternFill patternType="gray125"/></fill>'
    "</fills>"
    '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
    '<cellStyleXfs count="1">'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="0"/>'
    "</cellStyleXfs>"
    '<cellXfs count="2">'
    '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
    '<xf numFmtId="0" fontId="1" fillId="0" borderId="0" xfId="0" applyFont="1"/>'
    "</cellXfs>"
    '<cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles>'
    "</styleSheet>"
)


def build_xlsx(sheets: list[tuple[str, list[str], list[list]]]) -> bytes:
    """(시트명, 헤더, 행) 목록으로 유효한 XLSX 바이트를 만든다."""
    sheets = list(sheets or []) or [("Sheet1", [], [])]
    names = [_sheet_name(name, i) for i, (name, _h, _r) in enumerate(sheets)]
    # 시트명 중복 시 접미사를 붙여 유일하게 만든다.
    seen: dict[str, int] = {}
    for i, name in enumerate(names):
        if name in seen:
            seen[name] += 1
            suffix = f" {seen[name]}"
            names[i] = name[: 31 - len(suffix)] + suffix
        else:
            seen[name] = 1

    content_types = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">',
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>',
        '<Default Extension="xml" ContentType="application/xml"/>',
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>',
        '<Override PartName="/xl/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>',
    ]
    for i in range(len(sheets)):
        content_types.append(
            f'<Override PartName="/xl/worksheets/sheet{i + 1}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
        )
    content_types.append("</Types>")

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/>'
        "</Relationships>"
    )

    sheet_tags = "".join(
        f'<sheet name="{_xml_escape(name)}" sheetId="{i + 1}" r:id="rId{i + 1}"/>'
        for i, name in enumerate(names)
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{sheet_tags}</sheets></workbook>"
    )

    rel_parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">',
    ]
    for i in range(len(sheets)):
        rel_parts.append(
            f'<Relationship Id="rId{i + 1}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i + 1}.xml"/>'
        )
    rel_parts.append(
        f'<Relationship Id="rId{len(sheets) + 1}" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
    )
    rel_parts.append("</Relationships>")

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", "".join(content_types))
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("xl/workbook.xml", workbook)
        zf.writestr("xl/_rels/workbook.xml.rels", "".join(rel_parts))
        zf.writestr("xl/styles.xml", _STYLES_XML)
        for i, (_name, headers, rows) in enumerate(sheets):
            zf.writestr(f"xl/worksheets/sheet{i + 1}.xml", _sheet_xml(headers, rows))
    return buf.getvalue()


def _runs_summary(runs) -> dict:
    """플레이북 실행 요약을 방어적으로 꺼낸다."""
    if isinstance(runs, dict):
        summary = runs.get("summary") or {}
        if summary:
            return summary
        items = _run_items(runs)
    else:
        items = _run_items(runs)
    open_statuses = {"pending", "in_progress", "open", "active"}
    return {
        "open_total": sum(1 for r in items if (r.get("status") or "") in open_statuses),
        "overdue": sum(1 for r in items if r.get("is_overdue")),
        "completion_rate": "",
        "total": len(items),
    }


def workbook_bytes(health_report, risk, cohorts, runs, audit) -> bytes:
    """요약 포함 7개 시트 통합 워크북을 만든다."""
    health_report = health_report or {}
    risk = risk or {}
    cohorts = cohorts or {}
    h_summary = health_report.get("summary", {}) or {}
    r_summary = risk.get("summary", {}) or {}
    distribution = health_report.get("distribution", {}) or {}
    run_summary = _runs_summary(runs)
    tier_counts = r_summary.get("tier_counts", {}) or {}

    summary_rows = [
        ["기준일", health_report.get("today", risk.get("today", ""))],
        ["생성시각", health_report.get("generated_at", risk.get("generated_at", ""))],
        ["활성 고객 수", h_summary.get("account_count", 0)],
        ["총 MRR", h_summary.get("total_mrr", 0)],
        ["평균 헬스스코어", h_summary.get("avg_health", 0)],
        ["HEALTHY 수", distribution.get("HEALTHY", h_summary.get("healthy_count", 0))],
        ["WATCH 수", distribution.get("WATCH", h_summary.get("watch_count", 0))],
        ["AT_RISK 수", distribution.get("AT_RISK", h_summary.get("at_risk_count", 0))],
        ["CRITICAL 수", distribution.get("CRITICAL", h_summary.get("critical_count", 0))],
        ["위험 고객 수", r_summary.get("risky_account_count", 0)],
        ["위험 MRR", r_summary.get("mrr_at_risk", h_summary.get("at_risk_mrr", 0))],
        ["미해결 시그널 수", r_summary.get("signals_total", len(risk.get("signals", []) or []))],
        ["플레이북 진행 중", run_summary.get("open_total", 0)],
        ["지연 플레이북", run_summary.get("overdue", 0)],
        ["플레이북 완료율", run_summary.get("completion_rate", "")],
    ]
    # 등급별 위험 계층 수도 요약에 함께 남긴다.
    for tier in ("CRITICAL", "HIGH", "MEDIUM", "LOW", "HEALTHY"):
        if tier in tier_counts:
            summary_rows.append([f"위험등급 {tier} 수", tier_counts[tier]])

    monthly_headers, monthly_rows = _cohort_table(cohorts.get("monthly", {}))
    weekly_headers, weekly_rows = _cohort_table(cohorts.get("weekly", {}))
    audit_rows = [
        [
            a.get("created_at", a.get("timestamp", "")),
            a.get("actor", ""),
            a.get("action", ""),
            a.get("entity", ""),
            a.get("entity_id", ""),
            a.get("detail", ""),
        ]
        for a in (audit or [])
    ]

    return build_xlsx([
        ("요약", ["지표", "값"], summary_rows),
        ("고객 헬스스코어", ACCOUNT_HEADERS, _account_rows(health_report)),
        ("이탈 시그널", SIGNAL_HEADERS, _signal_rows(risk.get("signals", []) or [])),
        ("월별 코호트", monthly_headers, monthly_rows),
        ("주별 코호트", weekly_headers, weekly_rows),
        ("플레이북 실행", RUN_HEADERS, _run_rows(runs)),
        ("감사 로그", AUDIT_HEADERS, audit_rows),
    ])


def runs_workbook_bytes(runs: list[dict]) -> bytes:
    """플레이북 실행 시트 1개만 담은 워크북을 만든다."""
    return build_xlsx([("플레이북 실행", RUN_HEADERS, _run_rows(runs))])


# ---------------------------------------------------------------------------
# HTML 인쇄 리포트
# ---------------------------------------------------------------------------

_REPORT_CSS = """
* { box-sizing: border-box; }
body { margin: 0; padding: 28px; color: #111; background: #fff;
  font-family: -apple-system, "Segoe UI", "Malgun Gothic", sans-serif;
  font-variant-numeric: tabular-nums; line-height: 1.5; }
h1 { font-size: 26px; margin: 0 0 6px; }
h2 { font-size: 17px; margin: 28px 0 10px; border-bottom: 2px solid #111; padding-bottom: 5px; }
.meta { color: #555; font-size: 13px; margin-bottom: 18px; }
.kpis { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.kpi { border: 1px solid #bbb; border-radius: 6px; padding: 12px 14px; }
.kpi .label { font-size: 12px; color: #555; }
.kpi .value { font-size: 22px; font-weight: 700; margin-top: 3px; }
table { width: 100%; border-collapse: collapse; font-size: 13px; }
th, td { border: 1px solid #ccc; padding: 6px 8px; text-align: left; }
th { background: #eee; }
td.num, th.num { text-align: right; }
.bar-wrap { background: #eee; height: 12px; min-width: 120px; }
.bar { background: #333; height: 12px; }
.disclaimer { margin-top: 30px; padding-top: 12px; border-top: 1px solid #bbb;
  color: #555; font-size: 12px; }
@media print {
  @page { size: A4; margin: 14mm }
  body { padding: 0; -webkit-print-color-adjust: exact; print-color-adjust: exact; }
}
"""


def _e(value) -> str:
    """동적 값을 HTML 이스케이프한다."""
    return html.escape("" if value is None else str(value), quote=True)


def _fmt_num(value) -> str:
    """숫자를 천 단위 구분으로 표시한다."""
    n = _num(value, None)
    if n is None:
        return _e(value)
    if float(n).is_integer():
        return f"{int(n):,}"
    return f"{n:,.1f}"


def _table(headers: list[str], rows: list[list], numeric_cols: set[int] | None = None) -> str:
    """이스케이프된 HTML 표를 만든다."""
    numeric_cols = numeric_cols or set()
    head = "".join(
        f'<th class="num">{_e(h)}</th>' if i in numeric_cols else f"<th>{_e(h)}</th>"
        for i, h in enumerate(headers)
    )
    body = []
    for row in rows:
        cells = "".join(
            f'<td class="num">{cell}</td>' if i in numeric_cols else f"<td>{cell}</td>"
            for i, cell in enumerate(row)
        )
        body.append(f"<tr>{cells}</tr>")
    if not body:
        body.append(f'<tr><td colspan="{len(headers)}">데이터 없음</td></tr>')
    return f"<table><thead><tr>{head}</tr></thead><tbody>{''.join(body)}</tbody></table>"


def build_report_html(context: dict) -> str:
    """경영진용 인쇄 최적화 리텐션 리포트 HTML을 만든다."""
    context = context or {}
    health = context.get("health_report", {}) or {}
    risk = context.get("risk", {}) or {}
    cohorts = context.get("cohorts", {}) or {}
    runs_overview = context.get("runs_overview", {}) or {}
    h_summary = health.get("summary", {}) or {}
    r_summary = risk.get("summary", {}) or {}
    run_summary = _runs_summary(runs_overview)
    distribution = health.get("distribution", {}) or {}
    total_accounts = int(_num(h_summary.get("account_count")))

    kpis = [
        ("활성 고객", _fmt_num(h_summary.get("account_count", 0))),
        ("총 MRR", _fmt_num(h_summary.get("total_mrr", 0))),
        ("평균 헬스스코어", _e(h_summary.get("avg_health", 0))),
        ("위험 MRR", _fmt_num(r_summary.get("mrr_at_risk", 0))),
        ("미해결 시그널", _fmt_num(r_summary.get("signals_total", 0))),
        ("진행 중 플레이북", _fmt_num(run_summary.get("open_total", 0))),
    ]
    kpi_html = "".join(
        f'<div class="kpi"><div class="label">{_e(label)}</div>'
        f'<div class="value">{value}</div></div>'
        for label, value in kpis
    )

    grade_rows = []
    for grade in ("HEALTHY", "WATCH", "AT_RISK", "CRITICAL"):
        count = int(_num(distribution.get(grade, 0)))
        pct = round(100 * count / total_accounts, 1) if total_accounts else 0.0
        bar = f'<div class="bar-wrap"><div class="bar" style="width:{pct}%"></div></div>'
        grade_rows.append([_e(f"{grade} ({GRADE_LABELS.get(grade, grade)})"),
                           _fmt_num(count), f"{pct}%", bar])

    risk_rows = []
    for r in (risk.get("rows", []) or [])[:15]:
        risk_rows.append([
            _e(r.get("name", "")),
            _e(r.get("plan", "")),
            _fmt_num(r.get("mrr", 0)),
            _e(r.get("risk_score", "")),
            _e(r.get("risk_tier", "")),
            _e(r.get("health_score", "")),
            _fmt_num(r.get("signal_count", 0)),
            _e(r.get("renewal_date", "")),
        ])

    signal_counts = r_summary.get("signal_counts", {}) or {}
    signal_rows = [
        [_e(code), _e(SIGNAL_CODE_LABELS.get(code, code)), _fmt_num(signal_counts.get(code, 0))]
        for code in SIGNAL_CODE_LABELS
    ]

    monthly = cohorts.get("monthly", {}) or {}
    averages = list(monthly.get("averages", []) or [])
    averages = (averages + [None] * 12)[:12]
    cohort_rows = [[
        _e(f"P{i}"),
        "-" if v is None else f"{_e(v)}%",
    ] for i, v in enumerate(averages)]

    status_counts = run_summary.get("status_counts", {}) or {}
    run_summary_rows = [
        [_e(status), _fmt_num(count)] for status, count in status_counts.items()
    ]
    if not run_summary_rows:
        run_summary_rows = [
            ["진행 중", _fmt_num(run_summary.get("open_total", 0))],
            ["지연", _fmt_num(run_summary.get("overdue", 0))],
            ["완료율", _e(run_summary.get("completion_rate", "-"))],
        ]
    top_run_rows = []
    for item in _run_items(runs_overview)[:10]:
        top_run_rows.append([
            _e(item.get("run_code", item.get("code", ""))),
            _e(item.get("playbook_name", item.get("playbook_code", ""))),
            _e(item.get("account_name", "")),
            _e(item.get("status", "")),
            _e(item.get("assigned_to", "")),
            _e(item.get("due_date", "")),
        ])

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>ChurnGuard 리텐션 리포트</title>
<style>{_REPORT_CSS}</style>
</head>
<body>
<h1>ChurnGuard 리텐션 리포트</h1>
<div class="meta">기준일 {_e(context.get("today", ""))} · 생성시각 {_e(context.get("generated_at", ""))} · 버전 {_e(context.get("version", ""))}</div>
<div class="kpis">{kpi_html}</div>
<h2>헬스 등급 분포</h2>
{_table(["등급", "건수", "비율", "막대"], grade_rows, {1, 2})}
<h2>상위 위험 계정</h2>
{_table(["고객", "플랜", "MRR", "위험점수", "위험등급", "헬스스코어", "시그널 수", "갱신일"], risk_rows, {2, 3, 5, 6})}
<h2>시그널 유형 요약</h2>
{_table(["코드", "이름", "건수"], signal_rows, {2})}
<h2>월별 코호트 평균 리텐션</h2>
{_table(["기간", "평균 리텐션"], cohort_rows, {1})}
<h2>플레이북 실행 요약</h2>
{_table(["상태", "건수"], run_summary_rows, {1})}
{_table(["실행코드", "플레이북", "고객", "상태", "담당", "기한"], top_run_rows)}
<div class="disclaimer">본 리포트는 입력 데이터 기반 참고 지표이며 경영 판단의 최종 책임은 고객에게 있습니다.</div>
</body>
</html>"""


def account_report_html(detail: dict) -> str:
    """단일 계정 헬스 리포트 HTML 인쇄 문서를 만든다."""
    detail = detail or {}
    item = detail.get("item", {}) or {}
    health = detail.get("health", {}) or {}
    components = health.get("components", {}) or {}
    metrics = health.get("metrics", {}) or {}
    rfm = health.get("rfm", {}) or {}
    title = f"{item.get('account_code', '')} {item.get('name', '')} 헬스 리포트".strip()

    component_labels = [
        ("usage", "사용률"), ("seats", "좌석"), ("payment", "결제"),
        ("tickets", "티켓"), ("onboarding", "온보딩"),
    ]
    component_rows = []
    for key, label in component_labels:
        score = _num(components.get(key))
        pct = max(0.0, min(100.0, score))
        bar = f'<div class="bar-wrap"><div class="bar" style="width:{pct}%"></div></div>'
        component_rows.append([_e(label), _e(round(score, 1)), bar])

    # 사용 추이 인라인 SVG 막대 (최근 최대 180개)
    series = list(detail.get("usage_series", []) or [])[-180:]
    values = [_num(r.get("active_seats")) for r in series]
    max_value = max(values) if values else 0
    width, height = 720, 120
    if values:
        bar_w = width / len(values)
        rects = []
        for i, v in enumerate(values):
            h = (v / max_value * (height - 10)) if max_value > 0 else 0
            rects.append(
                f'<rect x="{i * bar_w:.1f}" y="{height - h:.1f}" '
                f'width="{max(1.0, bar_w - 0.5):.1f}" height="{h:.1f}" fill="#333"/>'
            )
        svg = (
            f'<svg width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
            f'role="img" aria-label="활성 좌석 사용 추이">{"".join(rects)}</svg>'
        )
    else:
        svg = "<p>사용 데이터 없음</p>"

    signal_rows = []
    for s in detail.get("signals", []) or []:
        code = s.get("signal_code", "")
        signal_rows.append([
            _e(SIGNAL_CODE_LABELS.get(code, code)),
            _e(s.get("severity", "")),
            _e(s.get("title", "")),
            _e(s.get("detail", "")),
            _e(s.get("value", "")),
            _e(s.get("threshold", "")),
        ])

    milestone_rows = []
    for ms in detail.get("milestones", []) or []:
        milestone_rows.append([
            _e(ms.get("code", ms.get("milestone_code", ""))),
            _e(ms.get("milestone_name", ms.get("name", ms.get("title", "")))),
            _e(ms.get("target_day", "")),
            _e(ms.get("completed_at", "") or "-"),
        ])

    invoice_rows = []
    for inv in (detail.get("invoices", []) or [])[:12]:
        invoice_rows.append([
            _e(inv.get("invoice_number", inv.get("number", ""))),
            _e(inv.get("invoice_date", "")),
            _e(inv.get("due_date", "")),
            _fmt_num(inv.get("amount", 0)),
            _e(inv.get("status", "")),
        ])

    ticket_rows = []
    for t in (detail.get("tickets", []) or [])[:12]:
        ticket_rows.append([
            _e(t.get("ticket_number", t.get("number", ""))),
            _e(t.get("opened_at", "")),
            _e(t.get("priority", "")),
            _e(t.get("status", "")),
            _e(t.get("subject", t.get("title", ""))),
            _e(t.get("csat", "")),
        ])

    run_rows = []
    for item_run in _run_items(detail.get("runs", [])):
        run_rows.append([
            _e(item_run.get("run_code", item_run.get("code", ""))),
            _e(item_run.get("playbook_name", item_run.get("playbook_code", ""))),
            _e(item_run.get("signal_code", "")),
            _e(item_run.get("status", "")),
            _e(item_run.get("assigned_to", "")),
            _e(item_run.get("due_date", "")),
        ])

    return f"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<title>{_e(title)}</title>
<style>{_REPORT_CSS}</style>
</head>
<body>
<h1>{_e(title)}</h1>
<div class="meta">기준일 {_e(detail.get("today", ""))} · 플랜 {_e(item.get("plan", ""))} · 세그먼트 {_e(item.get("segment", ""))} · MRR {_fmt_num(item.get("mrr", 0))} · 갱신일 {_e(item.get("renewal_date", ""))}</div>
<div class="kpis">
<div class="kpi"><div class="label">헬스스코어</div><div class="value">{_e(health.get("health_score", ""))}</div></div>
<div class="kpi"><div class="label">등급</div><div class="value">{_e(health.get("health_grade", ""))}</div></div>
<div class="kpi"><div class="label">RFM</div><div class="value">{_e(rfm.get("rfm", ""))}</div></div>
</div>
<h2>점수 구성</h2>
{_table(["구성 요소", "점수", "막대"], component_rows, {1})}
<h2>RFM 요약</h2>
{_table(["항목", "값"], [
    ["최근성(R)", _e(rfm.get("recency", ""))],
    ["빈도(F)", _e(rfm.get("frequency", ""))],
    ["금액(M)", _e(rfm.get("monetary", ""))],
    ["RFM 점수", _e(rfm.get("rfm_score", ""))],
    ["세그먼트", _e(rfm.get("segment", ""))],
    ["30일 활성일", _e(metrics.get("active_days_30", ""))],
    ["마지막 사용 후 일수", _e(metrics.get("days_since_active", "-"))],
], {1})}
<h2>사용 추이 (활성 좌석)</h2>
{svg}
<h2>이탈 시그널</h2>
{_table(["시그널", "심각도", "제목", "상세", "값", "임계값"], signal_rows, {4, 5})}
<h2>온보딩 마일스톤</h2>
{_table(["코드", "이름", "목표일", "완료일"], milestone_rows, {2})}
<h2>최근 송장</h2>
{_table(["송장번호", "발행일", "기한", "금액", "상태"], invoice_rows, {3})}
<h2>최근 티켓</h2>
{_table(["티켓번호", "접수일", "우선순위", "상태", "제목", "CSAT"], ticket_rows, {5})}
<h2>플레이북 실행</h2>
{_table(["실행코드", "플레이북", "시그널", "상태", "담당", "기한"], run_rows)}
<div class="disclaimer">본 리포트는 입력 데이터 기반 참고 지표이며 경영 판단의 최종 책임은 고객에게 있습니다.</div>
</body>
</html>"""
