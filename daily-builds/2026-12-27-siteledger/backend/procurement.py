"""SiteLedger v1.0.0 — 발주서(PO)·리드타임 경고·출력(Export).

순수 함수만 제공하며 DB/파일 IO는 수행하지 않는다. Python 3.10+ 표준 라이브러리만 사용.
금액은 KRW 정수, 반올림은 Decimal ROUND_HALF_UP(음수 대칭)을 사용한다.
"""

from __future__ import annotations

import csv
import html
import io
import json
import math
import re
import zipfile
from collections import OrderedDict
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Any
from xml.sax.saxutils import escape as _xml_escape
from zoneinfo import ZoneInfo

__all__ = [
    "sanitize_csv_cell", "to_csv", "next_po_no", "build_po_items",
    "compute_po_totals", "po_suggestions", "lead_time_warnings",
    "export_bom_csv", "export_unit_prices_csv", "export_schedule_csv",
    "export_change_orders_csv", "export_bom_html", "export_estimate_html",
    "export_unit_prices_html", "export_schedule_html",
    "export_change_orders_html", "export_po_html", "export_risk_report_html",
    "build_workbook_xlsx", "export_project_json",
]

_KST = ZoneInfo("Asia/Seoul")


# ---------------------------------------------------------------- 공통 헬퍼
def _round_half_up_int(value: Any) -> int:
    """0.5 절대값 기준 올림(음수 대칭)으로 정수 반올림한다. 예: -2.5 → -3."""
    return int(Decimal(str(value)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _num(value: Any, default: float = 0) -> float:
    """값을 float로 안전 변환한다. 실패 시 default."""
    if isinstance(value, bool) or value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _int(value: Any, default: int = 0) -> int:
    """값을 int로 안전 변환한다(반올림). 실패 시 default."""
    if isinstance(value, bool) or value is None:
        return default
    try:
        return _round_half_up_int(value)
    except Exception:
        return default


def _qty(value: Any) -> int | float:
    """수량을 float로 변환하되 정수면 int로 정규화한다."""
    q = _num(value)
    return int(q) if q == int(q) else q


def _s(value: Any) -> str:
    """값을 문자열로 변환한다. None은 빈 문자열."""
    return "" if value is None else str(value)


def _won(value: Any) -> str:
    """금액을 '1,234원' 형식으로 포맷한다."""
    return f"{_int(value):,}원"


def _plain_num(value: Any) -> str:
    """천단위 쉼표 없는 plain 숫자 문자열로 변환한다(CSV 숫자 셀 유지)."""
    if isinstance(value, bool) or value is None:
        return ""
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return str(int(value)) if value == int(value) else repr(value)
    return _s(value)


def _parse_date(value: Any) -> date | None:
    """ISO YYYY-MM-DD 문자열을 date로 파싱한다. 실패 시 None."""
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _items_of(po: dict) -> list[dict]:
    """PO dict에서 items 목록을 꺼낸다(items 키 또는 items_json 문자열 모두 허용)."""
    items = po.get("items")
    if isinstance(items, list):
        return [i for i in items if isinstance(i, dict)]
    raw = po.get("items_json")
    if isinstance(raw, list):
        return [i for i in raw if isinstance(i, dict)]
    if isinstance(raw, str) and raw.strip():
        try:
            parsed = json.loads(raw)
        except (ValueError, TypeError):
            return []
        if isinstance(parsed, list):
            return [i for i in parsed if isinstance(i, dict)]
    return []


def _tasks_of(schedule: Any) -> list[dict]:
    """schedule dict(tasks 키) 또는 tasks 리스트를 모두 허용해 작업 목록을 반환한다."""
    if isinstance(schedule, dict):
        tasks = schedule.get("tasks", [])
    elif isinstance(schedule, list):
        tasks = schedule
    else:
        tasks = []
    return [t for t in tasks if isinstance(t, dict)] if isinstance(tasks, list) else []


def _deps_of(schedule: Any) -> list[dict]:
    """schedule dict에서 deps 목록을 반환한다(없으면 빈 목록)."""
    if isinstance(schedule, dict) and isinstance(schedule.get("deps"), list):
        return [d for d in schedule["deps"] if isinstance(d, dict)]
    return []


def _pred_map(schedule: Any, tasks: list[dict]) -> dict[str, str]:
    """작업 코드별 선행작업 문자열 맵을 만든다(deps 또는 task 내 필드 사용)."""
    preds: dict[str, list[str]] = {}
    for dep in _deps_of(schedule):
        pred, succ = _s(dep.get("pred_code")), _s(dep.get("succ_code"))
        if pred and succ:
            label = pred
            dep_type = _s(dep.get("dep_type") or "FS")
            lag = _int(dep.get("lag_days"))
            if dep_type != "FS":
                label += f"({dep_type})"
            if lag:
                label += f"{lag:+d}"
            preds.setdefault(succ, []).append(label)
    result: dict[str, str] = {}
    for task in tasks:
        code = _s(task.get("code"))
        if code in preds:
            result[code] = ", ".join(preds[code])
        else:
            raw = task.get("predecessors", task.get("pred_codes", task.get("pred_code", "")))
            if isinstance(raw, list):
                result[code] = ", ".join(_s(x) for x in raw)
            else:
                result[code] = _s(raw)
    return result


# ---------------------------------------------------------------- CSV 기초
def sanitize_csv_cell(value: Any) -> str | int | float:
    """CSV 수식 인젝션을 방어한다.

    문자열이고 첫 글자가 ``= + - @ \\t \\r`` 중 하나면 ``'``를 접두한다.
    bool은 "true"/"false", None은 ""로 처리하고, int/float는 그대로 반환한다
    (음수 숫자 허용, 문자열 "-1200"은 접두 대상).
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return value
    text = str(value)
    stripped = text.lstrip(" \t\r\n")
    if stripped and stripped[0] in ("=", "+", "-", "@"):
        return "'" + text
    if text and text[0] in ("\t", "\r"):
        return "'" + text
    return text


def to_csv(headers: list[str], rows: list[list]) -> str:
    """UTF-8 BOM + CRLF + QUOTE_MINIMAL CSV 문자열을 만든다. 전 셀 sanitize 적용."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow([sanitize_csv_cell(h) for h in headers])
    for row in rows:
        writer.writerow([sanitize_csv_cell(c) for c in row])
    return "\ufeff" + buf.getvalue()


# ---------------------------------------------------------------- PO 생성
def next_po_no(existing_po_nos: list[str]) -> str:
    """기존 PO 번호 중 ``PO-(숫자)`` 최대값+1을 ``PO-%03d``로 반환한다.

    패턴에 맞지 않는 값은 무시한다. 1000 이상은 자릿수를 확장한다.
    """
    best = 0
    for po_no in existing_po_nos or []:
        m = re.fullmatch(r"PO-(\d+)", _s(po_no).strip())
        if m:
            best = max(best, int(m.group(1)))
    return f"PO-{best + 1:03d}"


def build_po_items(
    bom_items: list[dict],
    item_ids: list[int] | None = None,
    trade: str | None = None,
) -> list[dict]:
    """BOM 항목을 발주 스냅샷 목록으로 변환한다.

    ``item_ids``가 비어 있지 않으면 해당 id만(입력 순서 유지), 아니면
    ``trade`` 필터(없으면 전체)를 적용한다. 중복 id·미존재 id·대상 0건은
    ``ValueError("VALIDATION_ERROR: …")``를 던진다.
    """
    bom_items = [b for b in (bom_items or []) if isinstance(b, dict)]
    if item_ids:
        if any(isinstance(i, bool) or not isinstance(i, int) for i in item_ids):
            raise ValueError("VALIDATION_ERROR: item_ids는 정수 목록이어야 합니다")
        if len(set(item_ids)) != len(item_ids):
            raise ValueError("VALIDATION_ERROR: item_ids에 중복된 BOM id가 있습니다")
        by_id = {b.get("id"): b for b in bom_items}
        selected = []
        for item_id in item_ids:
            if item_id not in by_id:
                raise ValueError(f"VALIDATION_ERROR: 존재하지 않는 BOM id입니다: {item_id}")
            selected.append(by_id[item_id])
    elif trade:
        selected = [b for b in bom_items if _s(b.get("trade")) == trade]
    else:
        selected = list(bom_items)
    if not selected:
        raise ValueError("VALIDATION_ERROR: 발주 대상 항목이 없습니다")

    items: list[dict] = []
    for b in selected:
        order_qty = _qty(b.get("order_qty", b.get("net_qty", 0)))
        unit_price = _int(b.get("unit_price"))
        items.append({
            "bom_id": b.get("id"),
            "code": _s(b.get("code")),
            "name": _s(b.get("name")),
            "spec": _s(b.get("spec")),
            "unit": _s(b.get("unit")),
            "trade": _s(b.get("trade")),
            "order_qty": order_qty,
            "unit_price": unit_price,
            "amount": _round_half_up_int(Decimal(str(order_qty)) * unit_price),
        })
    return items


def compute_po_totals(items: list[dict], vat_rate: float = 0.1) -> dict:
    """PO 합계를 계산한다. ``{"subtotal", "vat", "total"}`` 정수 반환.

    vat_rate가 0 미만이거나 1 초과면 ``ValueError``를 던진다.
    """
    rate = _num(vat_rate, -1)
    if rate < 0 or rate > 1:
        raise ValueError("VALIDATION_ERROR: vat_rate는 0 이상 1 이하여야 합니다")
    subtotal = sum(_int(i.get("amount")) for i in (items or []) if isinstance(i, dict))
    vat = _round_half_up_int(Decimal(subtotal) * Decimal(str(rate)))
    return {"subtotal": subtotal, "vat": vat, "total": subtotal + vat}


def po_suggestions(
    bom_items: list[dict],
    existing_pos: list[dict],
    vendors: list[dict],
) -> list[dict]:
    """미발주 BOM을 (vendor, trade)로 묶은 발주 제안을 반환한다.

    ``cancelled``를 제외한 기존 PO의 items[].bom_id는 제외한다. BOM에 vendor가
    있으면 그 값을, 없으면 vendors에서 공종(trade)이 일치하는 벤더명을,
    그래도 없으면 "미지정"을 vendor로 쓴다. subtotal 내림차순,
    동액 시 vendor/trade 오름차순 정렬.
    """
    ordered_ids: set[Any] = set()
    for po in existing_pos or []:
        if not isinstance(po, dict) or _s(po.get("status")) == "cancelled":
            continue
        for item in _items_of(po):
            if item.get("bom_id") is not None:
                ordered_ids.add(item["bom_id"])

    vendor_by_trade: dict[str, str] = {}
    for v in vendors or []:
        if isinstance(v, dict):
            trade_key, name = _s(v.get("trade")).strip(), _s(v.get("name")).strip()
            if trade_key and name and trade_key not in vendor_by_trade:
                vendor_by_trade[trade_key] = name

    groups: dict[tuple[str, str], dict] = {}
    for b in bom_items or []:
        if not isinstance(b, dict) or b.get("id") in ordered_ids:
            continue
        trade = _s(b.get("trade"))
        vendor = _s(b.get("vendor")).strip() or vendor_by_trade.get(trade.strip(), "") or "미지정"
        amount = b.get("amount")
        if amount is None:
            amount = _round_half_up_int(
                Decimal(str(_num(b.get("order_qty", b.get("net_qty", 0)))))
                * _int(b.get("unit_price"))
            )
        key = (vendor, trade)
        group = groups.setdefault(key, {
            "vendor": vendor, "trade": trade, "item_count": 0, "subtotal": 0,
        })
        group["item_count"] += 1
        group["subtotal"] += _int(amount)

    return sorted(
        groups.values(),
        key=lambda g: (-g["subtotal"], g["vendor"], g["trade"]),
    )


def lead_time_warnings(
    purchase_orders: list[dict],
    vendors: list[dict],
    today: date | None = None,
) -> list[dict]:
    """draft PO의 리드타임 경고를 반환한다(명세 §4).

    벤더명은 대소문자·공백을 무시해 매칭하고, 미등록 벤더의 리드타임은 0,
    음수는 0으로 클램프한다. ``today`` 기본값은 KST 오늘이다.
    정렬은 high → warn, 동일 level 내 days_left 오름차순(미지정 마지막).
    """
    if today is None:
        today = datetime.now(_KST).date()
    lead_by_vendor: dict[str, int] = {}
    for v in vendors or []:
        if isinstance(v, dict):
            key = re.sub(r"\s+", "", _s(v.get("name"))).lower()
            if key:
                lead_by_vendor[key] = max(0, _int(v.get("lead_time_days")))

    warnings: list[dict] = []
    for po in purchase_orders or []:
        if not isinstance(po, dict):
            continue
        if _s(po.get("status") or "draft") in ("issued", "received", "cancelled"):
            continue
        po_no, vendor = _s(po.get("po_no")), _s(po.get("vendor"))
        due_raw = po.get("due_date")
        lead = lead_by_vendor.get(re.sub(r"\s+", "", vendor).lower(), 0)
        due = _parse_date(due_raw)
        if due is None:
            warnings.append({
                "po_no": po_no, "vendor": vendor,
                "due_date": _s(due_raw) or None,
                "lead_time_days": lead, "latest_order_date": None,
                "days_left": None, "level": "warn", "message": "납기일 미지정",
            })
            continue
        latest = due - timedelta(days=lead)
        days_left = (latest - today).days
        base = (
            f"{po_no} ({vendor}) 납기 {due.isoformat()}, "
            f"리드타임 {lead}일 → {latest.isoformat()}까지 발주 필요"
        )
        if today > latest:
            level, message = "high", f"발주기한 경과: {base}"
        elif 0 <= days_left <= 3:
            level, message = "warn", f"발주 임박: {base} D-{days_left}"
        else:
            continue
        warnings.append({
            "po_no": po_no, "vendor": vendor, "due_date": due.isoformat(),
            "lead_time_days": lead, "latest_order_date": latest.isoformat(),
            "days_left": days_left, "level": level, "message": message,
        })

    level_rank = {"high": 0, "warn": 1}
    warnings.sort(key=lambda w: (
        level_rank.get(w["level"], 2),
        w["days_left"] is None,
        w["days_left"] if w["days_left"] is not None else 0,
        w["po_no"],
    ))
    return warnings


# ---------------------------------------------------------------- CSV 출력
def _calc_formula(item: dict) -> str:
    """BOM 산출식 문자열을 만든다(명시 필드 우선, 없으면 calc_type 기반)."""
    for key in ("calc_formula", "formula", "calc_expr"):
        if _s(item.get(key)):
            return _s(item[key])
    calc_type = _s(item.get("calc_type") or "manual")
    length, width, height = (_num(item.get(k)) for k in ("length_mm", "width_mm", "height_mm"))
    count = _num(item.get("count"), 1)
    if calc_type == "area":
        return f"{_plain_num(length)}×{_plain_num(width)}mm ×{_plain_num(count)}"
    if calc_type == "volume":
        return f"{_plain_num(length)}×{_plain_num(width)}×{_plain_num(height)}mm ×{_plain_num(count)}"
    if calc_type == "length":
        return f"{_plain_num(length)}mm ×{_plain_num(count)}"
    if calc_type == "count":
        return f"×{_plain_num(count)}"
    return "수동"


def export_bom_csv(project: dict, bom_items: list[dict]) -> str:
    """BOM(물량 내역) CSV를 반환한다."""
    headers = ["구역", "공종", "품목코드", "품명", "규격", "단위", "산출식",
               "산출량", "할증률", "발주량", "단가", "금액", "비고"]
    rows = []
    for b in bom_items or []:
        if not isinstance(b, dict):
            continue
        rows.append([
            _s(b.get("zone")), _s(b.get("trade")), _s(b.get("code")),
            _s(b.get("name")), _s(b.get("spec")), _s(b.get("unit")),
            _calc_formula(b),
            _plain_num(_qty(b.get("net_qty", 0))),
            _plain_num(_num(b.get("waste_rate", 0.05))),
            _plain_num(_qty(b.get("order_qty", 0))),
            _plain_num(_int(b.get("unit_price"))),
            _plain_num(_int(b.get("amount"))),
            _s(b.get("note")),
        ])
    return to_csv(headers, rows)


def _unit_price_total(up: dict) -> int:
    """일위대가 합계(재+노+경)를 반환한다. total 필드가 있으면 우선한다."""
    if up.get("total") is not None:
        return _int(up["total"])
    return (_int(up.get("material_cost")) + _int(up.get("labor_cost"))
            + _int(up.get("equipment_cost")) + _int(up.get("expense_cost")))


def export_unit_prices_csv(project: dict, unit_prices: list[dict]) -> str:
    """일위대가 CSV를 반환한다. 경비는 설비비+경비 합산."""
    headers = ["코드", "품명", "규격", "단위", "재료비", "노무비", "경비", "합계", "비고"]
    rows = []
    for up in unit_prices or []:
        if not isinstance(up, dict):
            continue
        expense = _int(up.get("equipment_cost")) + _int(up.get("expense_cost"))
        rows.append([
            _s(up.get("code")), _s(up.get("name")), _s(up.get("spec")),
            _s(up.get("unit")),
            _plain_num(_int(up.get("material_cost"))),
            _plain_num(_int(up.get("labor_cost"))),
            _plain_num(expense),
            _plain_num(_unit_price_total(up)),
            _s(up.get("note")),
        ])
    return to_csv(headers, rows)


def export_schedule_csv(project: dict, schedule: Any) -> str:
    """공정표 CSV를 반환한다. schedule은 dict 또는 tasks 리스트 모두 허용."""
    headers = ["WBS", "작업명", "공종", "시작일", "종료일", "기간(일)",
               "선행작업", "진행률(%)", "크리티컬"]
    tasks = _tasks_of(schedule)
    preds = _pred_map(schedule, tasks)
    rows = []
    for t in tasks:
        critical = t.get("is_critical", t.get("critical", False))
        rows.append([
            _s(t.get("code")), _s(t.get("name")), _s(t.get("trade")),
            _s(t.get("start_date") or t.get("early_start") or ""),
            _s(t.get("end_date") or t.get("finish_date") or t.get("early_finish") or ""),
            _plain_num(_int(t.get("duration_days"), 1)),
            preds.get(_s(t.get("code")), ""),
            _plain_num(_int(t.get("progress_pct"))),
            "●" if critical else "",
        ])
    return to_csv(headers, rows)


def export_change_orders_csv(project: dict, change_orders: list[dict]) -> str:
    """변경계약(VO) CSV를 반환한다. VO당 항목 행을 펼치고 항목이 없으면 1행."""
    headers = ["VO번호", "제목", "상태", "항목", "증감액", "일정영향(일)", "리스크"]
    rows = []
    for vo in change_orders or []:
        if not isinstance(vo, dict):
            continue
        items = _items_of(vo)
        risk = _s(vo.get("risk_level") or vo.get("risk") or "")
        if not items:
            rows.append([
                _s(vo.get("vo_no")), _s(vo.get("title")), _s(vo.get("status")),
                "", _plain_num(_int(vo.get("total_amount", vo.get("direct_delta", 0)))),
                _plain_num(_int(vo.get("schedule_impact_days"))), risk,
            ])
        for item in items:
            rows.append([
                _s(vo.get("vo_no")), _s(vo.get("title")), _s(vo.get("status")),
                _s(item.get("name") or item.get("code")),
                _plain_num(_int(item.get("amount"))),
                _plain_num(_int(vo.get("schedule_impact_days"))), risk,
            ])
    return to_csv(headers, rows)


# ---------------------------------------------------------------- HTML 출력
_CSS = (
    "*{box-sizing:border-box}"
    "body{margin:0;padding:24px;background:#fff;color:#0A0A0A;"
    "font-family:-apple-system,BlinkMacSystemFont,'Segoe UI','Malgun Gothic',"
    "'Apple SD Gothic Neo',sans-serif;font-size:13px;line-height:1.5;"
    "font-variant-numeric:tabular-nums}"
    "h1{font-size:20px;margin:0 0 4px;font-weight:700}"
    "h2{font-size:15px;margin:24px 0 8px;font-weight:700}"
    ".meta{color:#555;margin:0 0 16px}"
    "table{width:100%;border-collapse:collapse;margin:0 0 16px}"
    "th,td{border:1px solid #ccc;padding:6px 8px;text-align:left;vertical-align:top}"
    "th{background:#f2f2f2;font-weight:700}"
    "td.num,th.num{text-align:right}"
    "tr.subtotal td{background:#fafafa;font-weight:700}"
    "tr.total td{background:#f2f2f2;font-weight:700}"
    ".empty{color:#777;text-align:center}"
    ".sign{display:flex;gap:48px;margin-top:40px}"
    ".sign div{flex:1;border-top:1px solid #0A0A0A;padding-top:8px}"
    "@page{size:A4;margin:15mm}"
    "@media print{body{padding:0}thead{display:table-header-group}"
    "tr{break-inside:avoid}}"
)


def _esc(value: Any) -> str:
    """HTML 이스케이프(속성값 포함, quote=True)."""
    return html.escape(_s(value), quote=True)


def _page(title: str, project: dict, body_html: str) -> str:
    """자체 완결 HTML 인쇄 문서 골격을 만든다(외부 리소스·스크립트 0)."""
    project = project if isinstance(project, dict) else {}
    now = datetime.now(_KST).strftime("%Y-%m-%d %H:%M")
    name = _esc(project.get("name") or "")
    code = _esc(project.get("code") or "")
    meta = " · ".join(x for x in (name, code, f"생성일시 {now} KST") if x)
    return (
        "<!doctype html>\n"
        '<html lang="ko">\n<head>\n<meta charset="utf-8">\n'
        f"<title>{_esc(title)}</title>\n<style>{_CSS}</style>\n</head>\n<body>\n"
        f"<h1>{_esc(title)}</h1>\n<p class=\"meta\">{meta}</p>\n"
        f"{body_html}\n</body>\n</html>\n"
    )


def _table(headers: list[str], rows: list[list[str]], numeric_cols: set[int] | None = None,
           row_classes: list[str] | None = None) -> str:
    """이스케이프 완료된 셀 문자열들로 표 HTML을 만든다. 빈 행이면 '데이터 없음'."""
    numeric_cols = numeric_cols or set()
    head = "".join(
        f'<th class="num">{_esc(h)}</th>' if i in numeric_cols else f"<th>{_esc(h)}</th>"
        for i, h in enumerate(headers)
    )
    if not rows:
        body = f'<tr><td class="empty" colspan="{len(headers)}">데이터 없음</td></tr>'
    else:
        parts = []
        for r, row in enumerate(rows):
            cls = (row_classes or [""] * len(rows))[r]
            cells = "".join(
                f'<td class="num">{c}</td>' if i in numeric_cols else f"<td>{c}</td>"
                for i, c in enumerate(row)
            )
            parts.append(f'<tr class="{cls}">{cells}</tr>' if cls else f"<tr>{cells}</tr>")
        body = "".join(parts)
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def _group_by(items: list[dict], key: str) -> "OrderedDict[str, list[dict]]":
    """등장 순서를 유지하며 키별로 그룹핑한다."""
    groups: OrderedDict[str, list[dict]] = OrderedDict()
    for item in items:
        groups.setdefault(_s(item.get(key)) or "미지정", []).append(item)
    return groups


def export_bom_html(project: dict, bom_items: list[dict], summary: dict | None = None) -> str:
    """물량 내역 HTML을 반환한다. 구역/공종 그룹 소계와 합계를 포함한다."""
    items = [b for b in (bom_items or []) if isinstance(b, dict)]
    headers = ["구역", "공종", "품목코드", "품명", "규격", "단위",
               "산출량", "발주량", "단가", "금액"]
    rows: list[list[str]] = []
    classes: list[str] = []
    grand = 0
    for zone, zone_items in _group_by(items, "zone").items():
        for trade, trade_items in _group_by(zone_items, "trade").items():
            subtotal = 0
            for b in trade_items:
                amount = _int(b.get("amount"))
                subtotal += amount
                rows.append([
                    _esc(b.get("zone")), _esc(b.get("trade")), _esc(b.get("code")),
                    _esc(b.get("name")), _esc(b.get("spec")), _esc(b.get("unit")),
                    _esc(_plain_num(_qty(b.get("net_qty", 0)))),
                    _esc(_plain_num(_qty(b.get("order_qty", 0)))),
                    _esc(_won(b.get("unit_price"))), _esc(_won(amount)),
                ])
                classes.append("")
            grand += subtotal
            rows.append([_esc(zone), _esc(trade), "", "소계", "", "", "", "", "",
                         _esc(_won(subtotal))])
            classes.append("subtotal")
    if isinstance(summary, dict) and summary.get("total") is not None:
        grand = _int(summary["total"])
    elif isinstance(summary, dict) and summary.get("direct_cost") is not None:
        grand = _int(summary["direct_cost"])
    rows.append(["", "", "", "합계", "", "", "", "", "", _esc(_won(grand))])
    classes.append("total")
    body = _table(headers, rows, numeric_cols={6, 7, 8, 9}, row_classes=classes)
    return _page("물량 내역", project, body)


def export_estimate_html(project: dict, bom_items: list[dict], rollup: dict | None = None) -> str:
    """내역서 HTML을 반환한다. 공종별 소계 → 품목 표 → 원가 요약."""
    items = [b for b in (bom_items or []) if isinstance(b, dict)]
    rollup = rollup if isinstance(rollup, dict) else {}
    headers = ["공종", "품목코드", "품명", "규격", "단위", "발주량", "단가", "금액"]
    rows: list[list[str]] = []
    classes: list[str] = []
    for trade, trade_items in _group_by(items, "trade").items():
        subtotal = 0
        for b in trade_items:
            amount = _int(b.get("amount"))
            subtotal += amount
            rows.append([
                _esc(b.get("trade")), _esc(b.get("code")), _esc(b.get("name")),
                _esc(b.get("spec")), _esc(b.get("unit")),
                _esc(_plain_num(_qty(b.get("order_qty", 0)))),
                _esc(_won(b.get("unit_price"))), _esc(_won(amount)),
            ])
            classes.append("")
        rows.append([_esc(trade), "", "공종 소계", "", "", "", "", _esc(_won(subtotal))])
        classes.append("subtotal")

    direct = _int(rollup.get("direct_cost", sum(_int(b.get("amount")) for b in items)))
    summary_rows = [
        ("직접공사비", direct),
        ("일반관리비", _int(rollup.get("overhead_cost", rollup.get("overhead", 0)))),
        ("이윤", _int(rollup.get("profit_cost", rollup.get("profit", 0)))),
        ("예비비", _int(rollup.get("contingency_cost", rollup.get("contingency", 0)))),
        ("공급가액", _int(rollup.get("subtotal", rollup.get("supply_amount", 0)))),
        ("부가세", _int(rollup.get("vat", 0))),
        ("총액", _int(rollup.get("total", rollup.get("grand_total", 0)))),
    ]
    summary_html_rows = [[_esc(label), _esc(_won(amount))] for label, amount in summary_rows]
    summary_classes = [""] * (len(summary_rows) - 1) + ["total"]
    body = (
        _table(headers, rows, numeric_cols={5, 6, 7}, row_classes=classes)
        + "<h2>원가 요약</h2>"
        + _table(["항목", "금액"], summary_html_rows, numeric_cols={1},
                 row_classes=summary_classes)
    )
    return _page("내역서", project, body)


def export_unit_prices_html(project: dict, unit_prices: list[dict]) -> str:
    """일위대가표 HTML을 반환한다."""
    headers = ["코드", "품명", "규격", "단위", "재료비", "노무비", "경비", "합계"]
    rows = []
    for up in unit_prices or []:
        if not isinstance(up, dict):
            continue
        expense = _int(up.get("equipment_cost")) + _int(up.get("expense_cost"))
        rows.append([
            _esc(up.get("code")), _esc(up.get("name")), _esc(up.get("spec")),
            _esc(up.get("unit")), _esc(_won(up.get("material_cost"))),
            _esc(_won(up.get("labor_cost"))), _esc(_won(expense)),
            _esc(_won(_unit_price_total(up))),
        ])
    body = _table(headers, rows, numeric_cols={4, 5, 6, 7})
    return _page("일위대가표", project, body)


def export_schedule_html(project: dict, schedule: Any) -> str:
    """공정표 HTML을 반환한다. 크리티컬 작업은 ●와 굵게 표시한다."""
    tasks = _tasks_of(schedule)
    preds = _pred_map(schedule, tasks)
    headers = ["WBS", "작업명", "공종", "시작일", "종료일", "기간(일)",
               "선행작업", "진행률(%)", "크리티컬"]
    rows = []
    for t in tasks:
        critical = bool(t.get("is_critical", t.get("critical", False)))
        name = _esc(t.get("name"))
        if critical:
            name = f"<strong>{name}</strong>"
        rows.append([
            _esc(t.get("code")), name, _esc(t.get("trade")),
            _esc(t.get("start_date") or t.get("early_start") or ""),
            _esc(t.get("end_date") or t.get("finish_date") or t.get("early_finish") or ""),
            _esc(_int(t.get("duration_days"), 1)),
            _esc(preds.get(_s(t.get("code")), "")),
            _esc(_int(t.get("progress_pct"))),
            "●" if critical else "",
        ])
    body = _table(headers, rows, numeric_cols={5, 7})
    return _page("공정표", project, body)


def export_change_orders_html(
    project: dict, change_orders: list[dict], vo_summary: dict | None = None
) -> str:
    """변경계약서 HTML을 반환한다. VO별 항목·증감과 누적 요약을 포함한다."""
    vos = [v for v in (change_orders or []) if isinstance(v, dict)]
    headers = ["VO번호", "제목", "상태", "항목", "증감액", "일정영향(일)"]
    rows: list[list[str]] = []
    classes: list[str] = []
    for vo in vos:
        items = _items_of(vo)
        if not items:
            rows.append([
                _esc(vo.get("vo_no")), _esc(vo.get("title")), _esc(vo.get("status")),
                "", _esc(_won(vo.get("total_amount", vo.get("direct_delta", 0)))),
                _esc(_int(vo.get("schedule_impact_days"))),
            ])
            classes.append("")
        for item in items:
            rows.append([
                _esc(vo.get("vo_no")), _esc(vo.get("title")), _esc(vo.get("status")),
                _esc(item.get("name") or item.get("code")),
                _esc(_won(item.get("amount"))),
                _esc(_int(vo.get("schedule_impact_days"))),
            ])
            classes.append("")
        rows.append([
            _esc(vo.get("vo_no")), "", "", "VO 합계",
            _esc(_won(vo.get("total_amount", 0))), "",
        ])
        classes.append("subtotal")

    body = _table(headers, rows, numeric_cols={4, 5}, row_classes=classes)
    if isinstance(vo_summary, dict) and vo_summary:
        labels = [
            ("approved_total", "승인 누적액"), ("pending_total", "검토 중 누적액"),
            ("total_delta", "전체 증감액"), ("cumulative_total", "누적 총액"),
            ("schedule_impact_days", "누적 일정영향(일)"),
        ]
        summary_rows = [
            [_esc(label), _esc(_won(vo_summary[key]) if "days" not in key
                                else _int(vo_summary[key]))]
            for key, label in labels if vo_summary.get(key) is not None
        ]
        if summary_rows:
            body += "<h2>누적 요약</h2>" + _table(
                ["항목", "값"], summary_rows, numeric_cols={1})
    return _page("변경계약서", project, body)


def export_po_html(project: dict, po: dict) -> str:
    """발주서 HTML을 반환한다. 공급자·납기·품목표·합계·서명란 포함."""
    po = po if isinstance(po, dict) else {}
    items = _items_of(po)
    headers = ["품목코드", "품명", "규격", "단위", "수량", "단가", "금액"]
    rows = [[
        _esc(i.get("code")), _esc(i.get("name")), _esc(i.get("spec")),
        _esc(i.get("unit")), _esc(_plain_num(_qty(i.get("order_qty", 0)))),
        _esc(_won(i.get("unit_price"))), _esc(_won(i.get("amount"))),
    ] for i in items]
    totals_rows = [
        ["소계", _esc(_won(po.get("subtotal", 0)))],
        ["부가세", _esc(_won(po.get("vat", 0)))],
        ["합계", _esc(_won(po.get("total", 0)))],
    ]
    info = (
        f"<p>발주번호: {_esc(po.get('po_no'))} · 공급자: {_esc(po.get('vendor'))}"
        f" · 발주일: {_esc(po.get('issue_date'))} · 납기: {_esc(po.get('due_date'))}"
        f" · 상태: {_esc(po.get('status'))}</p>"
    )
    note = f"<p>비고: {_esc(po.get('note'))}</p>" if _s(po.get("note")) else ""
    sign = ('<div class="sign"><div>발주자 (서명)</div>'
            "<div>공급자 (서명)</div></div>")
    body = (
        info
        + _table(headers, rows, numeric_cols={4, 5, 6})
        + _table(["항목", "금액"], totals_rows, numeric_cols={1},
                 row_classes=["", "", "total"])
        + note + sign
    )
    return _page("발주서", project, body)


def export_risk_report_html(project: dict, report: dict | None = None) -> str:
    """리스크 리포트 HTML을 반환한다. 상위 리스크·몬테카를로·의사결정 매트릭스."""
    report = report if isinstance(report, dict) else {}
    risks = report.get("top_risks") or report.get("risks") or []
    risks = [r for r in risks if isinstance(r, dict)] if isinstance(risks, list) else []
    headers = ["리스크", "분류", "확률", "비용영향", "일정영향(일)", "등급", "대응방안"]
    rows = [[
        _esc(r.get("name")), _esc(r.get("category")),
        _esc(_plain_num(_num(r.get("probability")))),
        _esc(_won(r.get("cost_impact"))),
        _esc(_int(r.get("schedule_impact_days"))),
        _esc(r.get("level") or r.get("risk_level") or ""),
        _esc(r.get("mitigation")),
    ] for r in risks]
    body = "<h2>상위 리스크</h2>" + _table(headers, rows, numeric_cols={2, 3, 4})

    mc = report.get("monte_carlo") or report.get("simulation") or {}
    if isinstance(mc, dict) and mc:
        mc_rows = [
            [_esc(label), _esc(_won(mc[key]))]
            for key, label in (("p50", "P50"), ("p80", "P80"), ("p90", "P90"),
                               ("mean", "평균"), ("min", "최소"), ("max", "최대"))
            if mc.get(key) is not None
        ]
        if mc_rows:
            body += "<h2>몬테카를로 시뮬레이션</h2>" + _table(
                ["구분", "금액"], mc_rows, numeric_cols={1})

    matrix = report.get("decision_matrix") or report.get("matrix") or []
    if isinstance(matrix, list) and matrix:
        matrix_rows = []
        for entry in matrix:
            if isinstance(entry, dict):
                matrix_rows.append([
                    _esc(entry.get("option") or entry.get("name")),
                    _esc(_won(entry.get("expected_cost", entry.get("cost", 0)))),
                    _esc(entry.get("recommendation") or entry.get("decision") or ""),
                ])
        if matrix_rows:
            body += "<h2>의사결정 매트릭스</h2>" + _table(
                ["대안", "기대비용", "판단"], matrix_rows, numeric_cols={1})
    return _page("리스크 리포트", project, body)


# ---------------------------------------------------------------- XLSX 출력
_SHEET_NAMES = ["개요", "BOM", "일위대가", "공정표", "변경계약", "발주서", "리스크"]
_CTRL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_INVALID_XML_RE = re.compile(r"[\ufffe\uffff\ud800-\udfff]")


def _xml_text(value: Any) -> str:
    """XML 텍스트 이스케이프 + 제어문자·금지 문자 제거 + 32,767자 절단."""
    text = _INVALID_XML_RE.sub("", _CTRL_RE.sub("", _s(value)))[:32767]
    return _xml_escape(text, {'"': "&quot;"})


def _col_ref(col: int) -> str:
    """열 번호(1-base)를 알파벳 참조로 변환한다. 26→Z, 27→AA."""
    s = ""
    n = col
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def _sheet_xml(rows: list[list[Any]]) -> str:
    """행 목록을 워크시트 XML로 변환한다. 숫자는 숫자 셀, 그 외 inlineStr."""
    max_col = max((len(r) for r in rows), default=1) or 1
    max_row = max(len(rows), 1)
    cols = "".join(
        f'<col min="{i}" max="{i}" width="16" customWidth="1"/>'
        for i in range(1, max_col + 1)
    )
    parts = [
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
        '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">',
        f'<dimension ref="A1:{_col_ref(max_col)}{max_row}"/>',
        '<sheetViews><sheetView workbookViewId="0">'
        '<pane ySplit="1" topLeftCell="A2" activePane="bottomLeft" state="frozen"/>'
        "</sheetView></sheetViews>",
        f"<cols>{cols}</cols>",
        "<sheetData>",
    ]
    for r_idx, row in enumerate(rows, start=1):
        cells = []
        for c_idx, value in enumerate(row, start=1):
            if value is None or value == "":
                continue  # 빈 값 셀 생략
            ref = f"{_col_ref(c_idx)}{r_idx}"
            style = ' s="1"' if r_idx == 1 else ""
            if isinstance(value, bool):
                cells.append(
                    f'<c r="{ref}"{style} t="inlineStr"><is>'
                    f'<t xml:space="preserve">{"true" if value else "false"}</t></is></c>'
                )
            elif isinstance(value, (int, float)):
                if isinstance(value, float) and not math.isfinite(value):
                    continue
                num_style = ' s="2"' if r_idx > 1 else style
                cells.append(f'<c r="{ref}"{num_style}><v>{value!r}</v></c>')
            else:
                cells.append(
                    f'<c r="{ref}"{style} t="inlineStr"><is>'
                    f'<t xml:space="preserve">{_xml_text(value)}</t></is></c>'
                )
        parts.append(f'<row r="{r_idx}">{"".join(cells)}</row>')
    parts.append("</sheetData></worksheet>")
    return "".join(parts)


def _workbook_rows(project: dict, data: dict) -> list[list[list[Any]]]:
    """시트 7개의 행 데이터를 만든다. 없는 키는 빈 시트(헤더만)."""
    project = project if isinstance(project, dict) else {}
    data = data if isinstance(data, dict) else {}
    bom = [b for b in data.get("bom", []) if isinstance(b, dict)]
    unit_prices = [u for u in data.get("unit_prices", []) if isinstance(u, dict)]
    tasks = _tasks_of(data.get("schedule", []))
    preds = _pred_map(data.get("schedule", []), tasks)
    vos = [v for v in data.get("change_orders", []) if isinstance(v, dict)]
    pos = [p for p in data.get("purchase_orders", []) if isinstance(p, dict)]
    risks = [r for r in data.get("risks", []) if isinstance(r, dict)]

    overview = [["항목", "값"]]
    for key, label in (
        ("code", "프로젝트 코드"), ("name", "프로젝트명"), ("client", "발주처"),
        ("site", "현장"), ("kind", "유형"), ("contract_amount", "계약금액"),
        ("start_date", "착수일"), ("note", "비고"),
    ):
        if project.get(key) not in (None, ""):
            overview.append([label, project[key]])
    overview.append(["BOM 항목 수", len(bom)])
    overview.append(["BOM 합계", sum(_int(b.get("amount")) for b in bom)])

    bom_rows: list[list[Any]] = [[
        "구역", "공종", "품목코드", "품명", "규격", "단위",
        "산출량", "할증률", "발주량", "단가", "금액", "비고",
    ]]
    for b in bom:
        bom_rows.append([
            _s(b.get("zone")), _s(b.get("trade")), _s(b.get("code")),
            _s(b.get("name")), _s(b.get("spec")), _s(b.get("unit")),
            _qty(b.get("net_qty", 0)), _num(b.get("waste_rate", 0.05)),
            _qty(b.get("order_qty", 0)), _int(b.get("unit_price")),
            _int(b.get("amount")), _s(b.get("note")),
        ])

    up_rows: list[list[Any]] = [[
        "코드", "품명", "규격", "단위", "재료비", "노무비", "경비", "합계", "비고",
    ]]
    for up in unit_prices:
        up_rows.append([
            _s(up.get("code")), _s(up.get("name")), _s(up.get("spec")),
            _s(up.get("unit")), _int(up.get("material_cost")),
            _int(up.get("labor_cost")),
            _int(up.get("equipment_cost")) + _int(up.get("expense_cost")),
            _unit_price_total(up), _s(up.get("note")),
        ])

    schedule_rows: list[list[Any]] = [[
        "WBS", "작업명", "공종", "시작일", "종료일", "기간(일)",
        "선행작업", "진행률(%)", "크리티컬",
    ]]
    for t in tasks:
        schedule_rows.append([
            _s(t.get("code")), _s(t.get("name")), _s(t.get("trade")),
            _s(t.get("start_date") or t.get("early_start") or ""),
            _s(t.get("end_date") or t.get("finish_date") or t.get("early_finish") or ""),
            _int(t.get("duration_days"), 1),
            preds.get(_s(t.get("code")), ""),
            _int(t.get("progress_pct")),
            "●" if t.get("is_critical", t.get("critical", False)) else "",
        ])

    vo_rows: list[list[Any]] = [[
        "VO번호", "제목", "상태", "항목", "증감액", "일정영향(일)", "리스크",
    ]]
    for vo in vos:
        items = _items_of(vo)
        risk = _s(vo.get("risk_level") or vo.get("risk") or "")
        if not items:
            vo_rows.append([
                _s(vo.get("vo_no")), _s(vo.get("title")), _s(vo.get("status")),
                "", _int(vo.get("total_amount", vo.get("direct_delta", 0))),
                _int(vo.get("schedule_impact_days")), risk,
            ])
        for item in items:
            vo_rows.append([
                _s(vo.get("vo_no")), _s(vo.get("title")), _s(vo.get("status")),
                _s(item.get("name") or item.get("code")), _int(item.get("amount")),
                _int(vo.get("schedule_impact_days")), risk,
            ])

    po_rows: list[list[Any]] = [[
        "발주번호", "공급자", "발주일", "납기", "상태", "소계", "부가세", "합계", "비고",
    ]]
    for po in pos:
        po_rows.append([
            _s(po.get("po_no")), _s(po.get("vendor")), _s(po.get("issue_date")),
            _s(po.get("due_date")), _s(po.get("status")),
            _int(po.get("subtotal")), _int(po.get("vat")), _int(po.get("total")),
            _s(po.get("note")),
        ])

    risk_rows: list[list[Any]] = [[
        "리스크", "분류", "VO번호", "확률", "비용영향", "일정영향(일)",
        "상태", "담당", "대응방안",
    ]]
    for r in risks:
        risk_rows.append([
            _s(r.get("name")), _s(r.get("category")), _s(r.get("vo_no")),
            _num(r.get("probability")), _int(r.get("cost_impact")),
            _int(r.get("schedule_impact_days")), _s(r.get("status")),
            _s(r.get("owner")), _s(r.get("mitigation")),
        ])

    return [overview, bom_rows, up_rows, schedule_rows, vo_rows, po_rows, risk_rows]


def build_workbook_xlsx(project: dict, data: dict) -> bytes:
    """zipfile만으로 7시트 XLSX 바이트를 만든다(명세 §7, 결정적 출력).

    시트 순서: 개요, BOM, 일위대가, 공정표, 변경계약, 발주서, 리스크.
    수식 셀은 생성하지 않으며 ``=`` 시작 문자열도 inlineStr로 기록한다.
    """
    sheets_rows = _workbook_rows(project, data)
    n = len(_SHEET_NAMES)

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" '
        'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/xl/workbook.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
        + "".join(
            f'<Override PartName="/xl/worksheets/sheet{i}.xml" '
            'ContentType="application/vnd.openxmlformats-officedocument.'
            'spreadsheetml.worksheet+xml"/>'
            for i in range(1, n + 1)
        )
        + '<Override PartName="/xl/styles.xml" '
          'ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
          "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="xl/workbook.xml"/></Relationships>'
    )
    sheets_xml = "".join(
        f'<sheet name="{_xml_text(name[:31])}" sheetId="{i}" r:id="rId{i}"/>'
        for i, name in enumerate(_SHEET_NAMES, start=1)
    )
    workbook = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" '
        'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
        f"<sheets>{sheets_xml}</sheets></workbook>"
    )
    workbook_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(
            f'<Relationship Id="rId{i}" '
            'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" '
            f'Target="worksheets/sheet{i}.xml"/>'
            for i in range(1, n + 1)
        )
        + f'<Relationship Id="rId{n + 1}" '
          'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
          'Target="styles.xml"/></Relationships>'
    )
    styles = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<styleSheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
        '<numFmts count="1"><numFmt numFmtId="164" formatCode="#,##0"/></numFmts>'
        '<fonts count="2">'
        '<font><sz val="11"/><name val="Calibri"/></font>'
        '<font><b/><sz val="11"/><name val="Calibri"/></font>'
        "</fonts>"
        '<fills count="3">'
        '<fill><patternFill patternType="none"/></fill>'
        '<fill><patternFill patternType="gray125"/></fill>'
        '<fill><patternFill patternType="solid"><fgColor rgb="FFF2F2F2"/>'
        '<bgColor indexed="64"/></patternFill></fill>'
        "</fills>"
        '<borders count="1"><border><left/><right/><top/><bottom/><diagonal/></border></borders>'
        '<cellStyleXfs count="1"><xf numFmtId="0" fontId="0" fillId="0" borderId="0"/></cellStyleXfs>'
        '<cellXfs count="3">'
        '<xf numFmtId="0" fontId="0" fillId="0" borderId="0" xfId="0"/>'
        '<xf numFmtId="0" fontId="1" fillId="2" borderId="0" xfId="0" '
        'applyFont="1" applyFill="1"/>'
        '<xf numFmtId="164" fontId="0" fillId="0" borderId="0" xfId="0" '
        'applyNumberFormat="1"/>'
        "</cellXfs></styleSheet>"
    )

    files: list[tuple[str, str]] = [
        ("[Content_Types].xml", content_types),
        ("_rels/.rels", rels),
        ("xl/workbook.xml", workbook),
        ("xl/_rels/workbook.xml.rels", workbook_rels),
        ("xl/styles.xml", styles),
    ]
    files += [
        (f"xl/worksheets/sheet{i}.xml", _sheet_xml(rows))
        for i, rows in enumerate(sheets_rows, start=1)
    ]

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, content in files:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o600 << 16
            zf.writestr(info, content.encode("utf-8"))
    return buf.getvalue()


# ---------------------------------------------------------------- JSON 출력
def export_project_json(project: dict, data: dict) -> str:
    """프로젝트 전체 JSON 문자열을 반환한다. items_json은 파싱된 배열로 출력."""
    data = data if isinstance(data, dict) else {}

    def _list(key: str) -> list:
        value = data.get(key, [])
        return value if isinstance(value, list) else []

    def _with_items(rows: list) -> list:
        result = []
        for row in rows:
            if isinstance(row, dict):
                copied = {k: v for k, v in row.items() if k != "items_json"}
                copied["items"] = _items_of(row)
                result.append(copied)
            else:
                result.append(row)
        return result

    schedule = data.get("schedule", [])
    payload = {
        "project": project if isinstance(project, dict) else {},
        "bom": _list("bom"),
        "unit_prices": _list("unit_prices"),
        "schedule": schedule if isinstance(schedule, (list, dict)) else [],
        "change_orders": _with_items(_list("change_orders")),
        "risks": _list("risks"),
        "vendors": _list("vendors"),
        "purchase_orders": _with_items(_list("purchase_orders")),
        "exported_at": datetime.now(_KST).isoformat(timespec="seconds"),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)
