from __future__ import annotations

# RFM 점수화와 가중 헬스스코어를 계산하는 모듈이다.

import json
from datetime import date, timedelta

try:
    from . import db
except ImportError:
    import db

DEFAULT_WEIGHTS = {"usage": 0.25, "seats": 0.20, "payment": 0.20, "tickets": 0.15, "onboarding": 0.20}
DEFAULT_PARAMS = {
    "w_usage": 0.25, "w_seats": 0.20, "w_payment": 0.20, "w_tickets": 0.15, "w_onboarding": 0.20,
    "usage_window_days": 30, "usage_drop_threshold": 0.40, "seat_low_ratio": 0.50,
    "renewal_window_days": 45, "champion_lookback_days": 60, "onboarding_stall_days": 30,
    "low_engagement_days": 6, "ticket_spike_min": 3,
    "risk_critical": 65, "risk_high": 45, "risk_medium": 25,
}
GRADE_ORDER = ["HEALTHY", "WATCH", "AT_RISK", "CRITICAL"]
GRADE_LABELS = {"HEALTHY": "건강", "WATCH": "관찰", "AT_RISK": "위험", "CRITICAL": "심각"}
RFM_SEGMENT_LABELS = {"champions": "챔피언", "loyal": "충성 고객", "potential": "잠재 성장", "new": "신규", "at_risk": "이탈 위험", "hibernating": "휴면", "needs_attention": "관심 필요"}

_WEIGHT_KEYS = ("w_usage", "w_seats", "w_payment", "w_tickets", "w_onboarding")
_INT_RANGES = {
    "usage_window_days": (7, 90),
    "champion_lookback_days": (7, 180),
    "renewal_window_days": (7, 120),
    "onboarding_stall_days": (7, 90),
    "low_engagement_days": (1, 30),
    "ticket_spike_min": (1, 20),
}
_FLOAT_RANGES = {
    "usage_drop_threshold": (0.1, 0.9),
    "seat_low_ratio": (0.1, 0.9),
}


def _to_float(value, default):
    # 문자열 숫자를 변환하고 실패하면 기본값을 쓴다.
    if isinstance(value, bool):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _clamp(value, low, high):
    return max(low, min(high, value))


def normalize_params(params: dict | None = None) -> dict:
    """허용 키만 반영해 파라미터를 정규화한다."""
    result = dict(DEFAULT_PARAMS)
    if isinstance(params, dict):
        for key in DEFAULT_PARAMS:
            if key in params:
                result[key] = params[key]

    # 가중치는 클램프 후 합이 1.0이 되도록 정규화한다.
    weights = []
    for key in _WEIGHT_KEYS:
        value = _to_float(result.get(key), DEFAULT_PARAMS[key])
        weights.append(_clamp(value, 0.0, 1.0))
    total = sum(weights)
    if total == 0:
        weights = [DEFAULT_PARAMS[key] for key in _WEIGHT_KEYS]
    else:
        weights = [value / total for value in weights]
    rounded = [round(value, 4) for value in weights[:4]]
    last = round(1.0 - sum(rounded), 4)
    if last < 0.0:
        # 반올림 누적으로 음수가 되면 마지막 값을 0으로 두고 앞 값을 조정한다.
        last = 0.0
        excess = round(sum(rounded) - 1.0, 4)
        for index in range(3, -1, -1):
            cut = min(rounded[index], excess)
            rounded[index] = round(rounded[index] - cut, 4)
            excess = round(excess - cut, 4)
            if excess <= 0:
                break
    elif last > 1.0:
        last = 1.0
    for key, value in zip(_WEIGHT_KEYS[:4], rounded):
        result[key] = _clamp(value, 0.0, 1.0)
    result["w_onboarding"] = _clamp(last, 0.0, 1.0)

    for key, (low, high) in _INT_RANGES.items():
        value = _to_float(result.get(key), DEFAULT_PARAMS[key])
        result[key] = int(_clamp(round(value), low, high))
    for key, (low, high) in _FLOAT_RANGES.items():
        value = _to_float(result.get(key), DEFAULT_PARAMS[key])
        result[key] = _clamp(value, low, high)

    # 위험 임계는 순서를 보장하며 클램프한다.
    critical = int(_clamp(round(_to_float(result.get("risk_critical"), DEFAULT_PARAMS["risk_critical"])), 45, 95))
    high = int(_clamp(round(_to_float(result.get("risk_high"), DEFAULT_PARAMS["risk_high"])), 25, critical - 5))
    medium = int(_clamp(round(_to_float(result.get("risk_medium"), DEFAULT_PARAMS["risk_medium"])), 5, high - 5))
    result["risk_critical"] = critical
    result["risk_high"] = high
    result["risk_medium"] = medium
    return result


def rfm_scores(days_since_active: int | None, active_days_30: int, mrr: float) -> dict:
    """최근성·빈도·금액으로 RFM 점수와 세그먼트를 구한다."""
    if days_since_active is None:
        recency = 1
    elif days_since_active <= 2:
        recency = 5
    elif days_since_active <= 7:
        recency = 4
    elif days_since_active <= 14:
        recency = 3
    elif days_since_active <= 30:
        recency = 2
    else:
        recency = 1

    active = active_days_30 or 0
    if active >= 20:
        frequency = 5
    elif active >= 14:
        frequency = 4
    elif active >= 8:
        frequency = 3
    elif active >= 3:
        frequency = 2
    else:
        frequency = 1

    amount = mrr or 0
    if amount >= 2_000_000:
        monetary = 5
    elif amount >= 800_000:
        monetary = 4
    elif amount >= 300_000:
        monetary = 3
    elif amount >= 100_000:
        monetary = 2
    elif amount > 0:
        monetary = 1
    else:
        monetary = 0

    if recency >= 4 and frequency >= 4 and monetary >= 4:
        segment = "champions"
    elif recency >= 3 and frequency >= 3 and monetary >= 3:
        segment = "loyal"
    elif recency <= 2 and frequency >= 3:
        segment = "at_risk"
    elif recency <= 2 and frequency <= 2:
        segment = "hibernating"
    elif recency >= 4 and frequency >= 2:
        segment = "potential"
    elif recency >= 4:
        segment = "new"
    else:
        segment = "needs_attention"

    return {
        "recency": recency,
        "frequency": frequency,
        "monetary": monetary,
        "rfm": f"{recency}{frequency}{monetary}",
        "rfm_score": round((recency + frequency + monetary) / 15 * 100, 1),
        "segment": segment,
    }


def _date_text(value) -> str:
    # 날짜 문자열의 앞 10자리만 사용한다.
    return str(value or "")[:10]


def _parse_date(value):
    text = _date_text(value)
    if not text:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        return None


def _num(row, key) -> float:
    try:
        return float((row or {}).get(key) or 0)
    except (TypeError, ValueError):
        return 0.0


def component_scores(account, usage_rows, invoices, users, milestones, tickets, today: str, params=None) -> dict:
    """구성 요소별 점수와 지표를 계산한다."""
    params = normalize_params(params)
    account = account or {}
    today_date = date.fromisoformat(_date_text(today))
    today_text = today_date.isoformat()
    rows = sorted(usage_rows or [], key=lambda row: _date_text((row or {}).get("usage_date")))

    window = params["usage_window_days"]
    recent_start = (today_date - timedelta(days=window - 1)).isoformat()
    prior_start = (today_date - timedelta(days=2 * window - 1)).isoformat()
    prior_end = (today_date - timedelta(days=window)).isoformat()

    recent_sessions = 0
    prior_sessions = 0
    recent_active_days = 0
    prior_active_days = 0
    last_active_date = None
    active_days_30 = 0
    latest_active_seats = 0
    start_30 = (today_date - timedelta(days=29)).isoformat()

    for row in rows:
        usage_date = _date_text((row or {}).get("usage_date"))
        if not usage_date or usage_date > today_text:
            continue
        sessions = _num(row, "sessions")
        active_seats = _num(row, "active_seats")
        if recent_start <= usage_date <= today_text:
            recent_sessions += int(sessions)
            if active_seats > 0:
                recent_active_days += 1
        if prior_start <= usage_date <= prior_end:
            prior_sessions += int(sessions)
            if active_seats > 0:
                prior_active_days += 1
        if start_30 <= usage_date <= today_text and active_seats > 0:
            active_days_30 += 1
            # 최근 30일 중 active_seats가 양수인 가장 최근 행을 사용한다.
            latest_active_seats = int(active_seats)
        if active_seats > 0 or sessions > 0:
            last_active_date = usage_date

    base = min(1.0, (recent_active_days / max(1, window)) / 0.67) * 100
    if prior_sessions == 0:
        trend_ratio = 1.0
        trend_factor = 1.0
    else:
        trend_ratio = round(recent_sessions / prior_sessions, 4)
        trend_factor = min(1.0, 0.5 + 0.5 * min(1.0, trend_ratio))
    usage_score = round(max(0.0, min(100.0, base * trend_factor)), 1)

    seats_licensed = _num(account, "seats_licensed")
    seat_utilization = round(min(1.0, latest_active_seats / max(1, seats_licensed)), 4)
    seats_score = round(seat_utilization * 100, 1)

    # 결제 점수는 실패·연체·미연체 송장 기준으로 감점한다.
    invoice_rows = invoices or []
    start_60 = (today_date - timedelta(days=60)).isoformat()
    start_30_inv = (today_date - timedelta(days=30)).isoformat()
    failed_60 = 0
    failed_30 = 0
    overdue = 0
    open_invoices = 0
    for invoice in invoice_rows:
        status = str((invoice or {}).get("status") or "")
        if status == "void":
            continue
        invoice_date = _date_text((invoice or {}).get("invoice_date"))
        if status == "failed" and start_60 <= invoice_date <= today_text:
            failed_60 += 1
            if invoice_date >= start_30_inv:
                failed_30 += 1
        if status == "open":
            open_invoices += 1
            due_date = _date_text((invoice or {}).get("due_date"))
            if due_date and due_date < today_text:
                overdue += 1
    if not invoice_rows:
        payment_score = 60.0
    else:
        penalty = 0
        if failed_60:
            penalty += 45
        if failed_30:
            penalty += 15
        if overdue:
            penalty += 30
        if open_invoices - overdue > 0:
            penalty += 10
        payment_score = round(max(0.0, 100 - penalty), 1)

    # 티켓 점수는 열린 티켓, 급증, 만족도를 반영한다.
    ticket_rows = tickets or []
    open_tickets = 0
    urgent_open = 0
    high_open = 0
    old_open = 0
    recent_30_tickets = 0
    recent_tickets_14d = 0
    prior_tickets_14d = 0
    csat_values = []
    old_threshold = (today_date - timedelta(days=14)).isoformat()
    start_30_ticket = (today_date - timedelta(days=30)).isoformat()
    start_90_ticket = (today_date - timedelta(days=90)).isoformat()
    recent_14_start = (today_date - timedelta(days=13)).isoformat()
    prior_14_start = (today_date - timedelta(days=27)).isoformat()
    prior_14_end = (today_date - timedelta(days=14)).isoformat()
    for ticket in ticket_rows:
        opened_at = _date_text((ticket or {}).get("opened_at"))
        status = str((ticket or {}).get("status") or "")
        priority = str((ticket or {}).get("priority") or "")
        if status != "closed":
            open_tickets += 1
            if priority == "urgent":
                urgent_open += 1
            elif priority == "high":
                high_open += 1
            if opened_at and opened_at < old_threshold:
                old_open += 1
        if opened_at and start_30_ticket <= opened_at <= today_text:
            recent_30_tickets += 1
        if opened_at and recent_14_start <= opened_at <= today_text:
            recent_tickets_14d += 1
        if opened_at and prior_14_start <= opened_at <= prior_14_end:
            prior_tickets_14d += 1
        if opened_at and start_90_ticket <= opened_at <= today_text:
            csat = (ticket or {}).get("csat")
            try:
                csat_value = float(csat)
            except (TypeError, ValueError):
                csat_value = None
            if csat_value is not None and 1 <= csat_value <= 5:
                csat_values.append(csat_value)
    penalty = min(70, urgent_open * 35) + min(40, high_open * 20) + min(30, old_open * 15)
    if recent_30_tickets >= 4:
        penalty += 15
    ticket_base = max(0.0, 100 - penalty)
    if csat_values:
        csat_avg = round(sum(csat_values) / len(csat_values), 2)
        csat_score = (csat_avg - 1) / 4 * 100
        tickets_score = round(0.6 * ticket_base + 0.4 * csat_score, 1)
    else:
        csat_avg = None
        tickets_score = round(ticket_base, 1)

    milestone_rows = milestones or []
    total_milestones = len(milestone_rows)
    completed_milestones = sum(1 for row in milestone_rows if str((row or {}).get("completed_at") or ""))
    onboarding_score = 50.0 if total_milestones == 0 else round(100 * completed_milestones / total_milestones, 1)

    days_since_active = None
    if last_active_date:
        parsed = _parse_date(last_active_date)
        if parsed is not None:
            days_since_active = (today_date - parsed).days
    signup = _parse_date(account.get("signup_date"))
    days_since_signup = max(0, (today_date - signup).days) if signup else 0
    renewal = _parse_date(account.get("renewal_date"))
    days_to_renewal = (renewal - today_date).days if renewal else 0

    metrics = {
        "recent_sessions": recent_sessions,
        "prior_sessions": prior_sessions,
        "trend_ratio": trend_ratio,
        "recent_active_days": recent_active_days,
        "prior_active_days": prior_active_days,
        "last_active_date": last_active_date,
        "days_since_active": days_since_active,
        "active_days_30": active_days_30,
        "latest_active_seats": latest_active_seats,
        "seat_utilization": round(seat_utilization, 4),
        "failed_invoices_60d": failed_60,
        "failed_invoices_30d": failed_30,
        "overdue_invoices": overdue,
        "open_invoices": open_invoices,
        "open_tickets": open_tickets,
        "urgent_open_tickets": urgent_open,
        "csat_avg": csat_avg,
        "completed_milestones": completed_milestones,
        "total_milestones": total_milestones,
        "completion_pct": onboarding_score,
        "days_since_signup": days_since_signup,
        "days_to_renewal": days_to_renewal,
        "recent_tickets_14d": recent_tickets_14d,
        "prior_tickets_14d": prior_tickets_14d,
    }
    return {
        "usage_score": usage_score,
        "seats_score": seats_score,
        "payment_score": payment_score,
        "tickets_score": tickets_score,
        "onboarding_score": onboarding_score,
        "metrics": metrics,
    }


def compute_health(account, usage_rows, invoices, users, milestones, tickets, today: str, params=None) -> dict:
    """가중 헬스스코어와 등급, RFM을 계산한다."""
    params = normalize_params(params)
    result = component_scores(account, usage_rows, invoices, users, milestones, tickets, today, params)
    components = {
        "usage": round(result["usage_score"], 1),
        "seats": round(result["seats_score"], 1),
        "payment": round(result["payment_score"], 1),
        "tickets": round(result["tickets_score"], 1),
        "onboarding": round(result["onboarding_score"], 1),
    }
    health_score = round(
        params["w_usage"] * components["usage"]
        + params["w_seats"] * components["seats"]
        + params["w_payment"] * components["payment"]
        + params["w_tickets"] * components["tickets"]
        + params["w_onboarding"] * components["onboarding"],
        1,
    )
    if health_score >= 75:
        grade = "HEALTHY"
    elif health_score >= 50:
        grade = "WATCH"
    elif health_score >= 30:
        grade = "AT_RISK"
    else:
        grade = "CRITICAL"
    metrics = result["metrics"]
    rfm = rfm_scores(metrics["days_since_active"], metrics["active_days_30"], _num(account or {}, "mrr"))
    return {
        "health_score": health_score,
        "health_grade": grade,
        "components": components,
        "metrics": metrics,
        "rfm": rfm,
        "weights": {
            "usage": params["w_usage"],
            "seats": params["w_seats"],
            "payment": params["w_payment"],
            "tickets": params["w_tickets"],
            "onboarding": params["w_onboarding"],
        },
        "params": params,
    }


def build_health_report(conn, params=None, today=None, include_churned=False) -> dict:
    """전 계정 헬스 리포트를 만든다."""
    today = today or db.today_kst()
    norm = normalize_params(params)
    rows = []
    for account in db.list_accounts(conn, include_churned=include_churned):
        health = compute_health(
            account,
            db.get_usage_series(conn, account["id"], days=180, end_date=today),
            db.list_invoices(conn, account["id"]),
            db.list_users(conn, account["id"]),
            db.list_milestones(conn, account["id"]),
            db.list_tickets(conn, account["id"]),
            today,
            norm,
        )
        metrics = health["metrics"]
        rfm = health["rfm"]
        rows.append({
            "account_id": account.get("id"),
            "account_code": account.get("account_code", ""),
            "name": account.get("name", ""),
            "industry": account.get("industry", ""),
            "segment": account.get("segment", ""),
            "plan": account.get("plan", ""),
            "mrr": account.get("mrr", 0),
            "seats_licensed": account.get("seats_licensed", 0),
            "csm_owner": account.get("csm_owner", ""),
            "signup_date": account.get("signup_date", ""),
            "renewal_date": account.get("renewal_date", ""),
            "status": account.get("status", ""),
            "churned_at": account.get("churned_at", ""),
            "health_score": health["health_score"],
            "health_grade": health["health_grade"],
            "usage_score": health["components"]["usage"],
            "seats_score": health["components"]["seats"],
            "payment_score": health["components"]["payment"],
            "tickets_score": health["components"]["tickets"],
            "onboarding_score": health["components"]["onboarding"],
            "r_score": rfm["recency"],
            "f_score": rfm["frequency"],
            "m_score": rfm["monetary"],
            "rfm": rfm["rfm"],
            "rfm_score": rfm["rfm_score"],
            "rfm_segment": rfm["segment"],
            "latest_active_seats": metrics["latest_active_seats"],
            "seat_utilization": metrics["seat_utilization"],
            "active_days_30": metrics["active_days_30"],
            "days_since_active": metrics["days_since_active"],
            "trend_ratio": metrics["trend_ratio"],
            "completion_pct": metrics["completion_pct"],
            "open_ticket_count": metrics["open_tickets"],
            "failed_invoice_count": metrics["failed_invoices_60d"],
            "days_to_renewal": metrics["days_to_renewal"],
        })
    rows.sort(key=lambda row: (row["health_score"], -_num(row, "mrr"), str(row.get("account_code") or "")))

    distribution = {grade: 0 for grade in GRADE_ORDER}
    segment_counts = {key: 0 for key in RFM_SEGMENT_LABELS}
    for row in rows:
        if row["health_grade"] in distribution:
            distribution[row["health_grade"]] += 1
        if row["rfm_segment"] in segment_counts:
            segment_counts[row["rfm_segment"]] += 1
    total_mrr = round(sum(_num(row, "mrr") for row in rows), 2)
    at_risk_mrr = round(sum(_num(row, "mrr") for row in rows if row["health_grade"] in ("AT_RISK", "CRITICAL")), 2)
    summary = {
        "account_count": len(rows),
        "total_mrr": total_mrr,
        "avg_health": round(sum(row["health_score"] for row in rows) / len(rows), 1) if rows else 0.0,
        "healthy_count": distribution["HEALTHY"],
        "watch_count": distribution["WATCH"],
        "at_risk_count": distribution["AT_RISK"],
        "critical_count": distribution["CRITICAL"],
        "at_risk_mrr": at_risk_mrr,
        "renewal_due_count": sum(1 for row in rows if 0 <= row["days_to_renewal"] <= 45),
        "rfm_segment_counts": segment_counts,
    }
    return {
        "params": norm,
        "today": today,
        "generated_at": db.now_kst(),
        "rows": rows,
        "summary": summary,
        "distribution": distribution,
        "grade_labels": GRADE_LABELS,
        "rfm_segment_labels": RFM_SEGMENT_LABELS,
    }


def saved_params(conn) -> dict:
    """저장된 마지막 파라미터를 정규화해 반환한다."""
    raw = db.get_setting(conn, "last_params")
    try:
        parsed = json.loads(raw) if raw else {}
    except (TypeError, ValueError):
        parsed = {}
    if not isinstance(parsed, dict):
        parsed = {}
    return normalize_params(parsed)
