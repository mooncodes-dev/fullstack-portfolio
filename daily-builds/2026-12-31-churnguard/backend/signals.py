from __future__ import annotations

# 이탈 시그널 탐지 · 위험 점수 모듈
# 계정별 헬스스코어와 운영 데이터를 근거로 9종 이탈 시그널을 탐지하고,
# 시그널 심각도 점수와 헬스스코어를 결합해 계정 위험 등급을 산정한다.

import json
from datetime import date, timedelta

try:
    from . import db, scoring
except ImportError:
    import db, scoring


# 시그널 코드와 한국어 제목
SIGNAL_CODES = {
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

# 심각도 정렬 순서 (낮을수록 먼저)
SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}

# 심각도별 위험 점수
SEVERITY_POINTS = {"CRITICAL": 30, "HIGH": 20, "MEDIUM": 10, "LOW": 5}

# 위험 등급 정렬 순서
TIER_ORDER = ["CRITICAL", "HIGH", "MEDIUM", "LOW", "HEALTHY"]


def _parse_date(value) -> date | None:
    """날짜 문자열을 date로 파싱하고, 실패하거나 비어 있으면 None을 반환한다."""
    if not value:
        return None
    try:
        return date.fromisoformat(str(value)[:10])
    except ValueError:
        return None


def _signal(code: str, severity: str, detail: str, value: float, threshold: float) -> dict:
    """시그널 dict를 계약 키 순서대로 만든다."""
    return {
        "signal_code": code,
        "severity": severity,
        "title": SIGNAL_CODES[code],
        "detail": detail,
        "value": float(value),
        "threshold": float(threshold),
    }


def detect_signals(account, usage_rows, invoices, users, milestones, tickets, today: str, params=None) -> list[dict]:
    """계정 한 건에 대해 9종 이탈 시그널을 탐지해 심각도순으로 반환한다."""
    norm = scoring.normalize_params(params)
    h = scoring.compute_health(account, usage_rows, invoices, users, milestones, tickets, today, norm)
    m = h["metrics"]
    hs = h["health_score"]
    d_today = date.fromisoformat(today)

    signals: list[dict] = []

    # --- USAGE_DROP: 고정 14일 창 세션 비교 ---
    recent_start = d_today - timedelta(days=13)
    prior_start = d_today - timedelta(days=27)
    prior_end = d_today - timedelta(days=14)
    recent_sessions = 0
    prior_sessions = 0
    for row in usage_rows or []:
        d = _parse_date(row.get("usage_date"))
        if d is None:
            continue
        sessions = int(row.get("sessions") or 0)
        if recent_start <= d <= d_today:
            recent_sessions += sessions
        elif prior_start <= d <= prior_end:
            prior_sessions += sessions
    if prior_sessions >= 20 and recent_sessions <= prior_sessions * (1 - norm["usage_drop_threshold"]):
        ratio = recent_sessions / prior_sessions if prior_sessions else 1.0
        if recent_sessions == 0 or ratio <= 0.25:
            severity = "CRITICAL"
        elif ratio <= 0.40:
            severity = "HIGH"
        else:
            severity = "MEDIUM"
        value = round((1 - ratio) * 100, 1)
        threshold = round(norm["usage_drop_threshold"] * 100, 1)
        detail = f"최근 14일 세션 {recent_sessions}회(직전 14일 {prior_sessions}회 대비 {value}% 감소)"
        signals.append(_signal("USAGE_DROP", severity, detail, value, threshold))

    # --- PAYMENT_FAILED: 최근 60일 결제 실패 또는 연체 ---
    failed_60 = []
    failed_30 = []
    overdue = []
    for inv in invoices or []:
        status = inv.get("status") or ""
        if status == "failed":
            d = _parse_date(inv.get("invoice_date"))
            if d is not None and d_today - timedelta(days=60) <= d <= d_today:
                failed_60.append(inv)
                if d >= d_today - timedelta(days=30):
                    failed_30.append(inv)
        elif status == "open":
            due = inv.get("due_date") or ""
            if due and due < today:
                overdue.append(inv)
    if failed_60 or overdue:
        oldest_overdue = min((inv.get("due_date") or "" for inv in overdue), default="")
        long_overdue = bool(oldest_overdue) and oldest_overdue <= (d_today - timedelta(days=15)).isoformat()
        if len(failed_60) >= 2:
            severity = "CRITICAL"
        elif failed_30 or long_overdue:
            severity = "HIGH"
        else:
            severity = "MEDIUM"
        unpaid = round(
            sum(float(inv.get("amount") or 0) for inv in overdue)
            + sum(float(inv.get("amount") or 0) for inv in failed_60),
            2,
        )
        unpaid_text = f"{int(round(unpaid)):,}원"
        if failed_60:
            if failed_30:
                detail = f"결제 실패 {len(failed_60)}건(최근 30일) · 미납 {unpaid_text}"
            else:
                detail = f"결제 실패 {len(failed_60)}건(최근 60일) · 미납 {unpaid_text}"
            if overdue:
                detail += f" · 연체 송장 {len(overdue)}건"
        else:
            detail = f"연체 송장 {len(overdue)}건 · 미납 {unpaid_text}"
        signals.append(_signal("PAYMENT_FAILED", severity, detail, unpaid, 0))

    # --- CHAMPION_LEFT: 챔피언 이탈 또는 활성 챔피언 부재 ---
    champions = [u for u in (users or []) if int(u.get("is_champion") or 0) == 1]
    departed = []
    for user in champions:
        left_at = user.get("left_at") or ""
        if not left_at:
            continue
        d = _parse_date(left_at)
        if d is None:
            continue
        elapsed = (d_today - d).days
        if 0 <= elapsed <= norm["champion_lookback_days"]:
            departed.append((elapsed, user))
    if departed:
        # 가장 최근 이탈자(경과일이 가장 작은 챔피언)를 기준으로 한다.
        elapsed, user = min(departed, key=lambda item: item[0])
        name = user.get("name") or ""
        detail = f"챔피언 {name} 이탈({elapsed}일 전)"
        signals.append(
            _signal("CHAMPION_LEFT", "HIGH", detail, elapsed, norm["champion_lookback_days"])
        )
    else:
        active_champions = [u for u in champions if not (u.get("left_at") or "")]
        if not active_champions and m["days_since_signup"] >= 30:
            signals.append(
                _signal(
                    "CHAMPION_LEFT",
                    "MEDIUM",
                    "활성 챔피언 없음",
                    0,
                    norm["champion_lookback_days"],
                )
            )

    # --- ONBOARDING_STALL: 온보딩 정체 ---
    days_since_signup = m["days_since_signup"]
    delayed = [
        x
        for x in (milestones or [])
        if not (x.get("completed_at") or "") and int(x.get("target_day") or 0) < days_since_signup
    ]
    if (
        days_since_signup >= norm["onboarding_stall_days"]
        and m["completion_pct"] < 100
        and delayed
    ):
        pct = m["completion_pct"]
        if pct < 34:
            severity = "HIGH"
        elif pct < 67:
            severity = "MEDIUM"
        else:
            severity = "LOW"
        detail = (
            f"가입 {days_since_signup}일 경과, 온보딩 "
            f"{m['completed_milestones']}/{m['total_milestones']} 완료({pct}%), "
            f"마일스톤 {len(delayed)}개 지연"
        )
        signals.append(_signal("ONBOARDING_STALL", severity, detail, pct, 100))

    # --- SEAT_CONTRACTION: 좌석 활용률 저하 ---
    seats_licensed = int(account.get("seats_licensed") or 0)
    utilization = m["seat_utilization"]
    if seats_licensed >= 3 and utilization < norm["seat_low_ratio"]:
        severity = "HIGH" if utilization < 0.25 else "MEDIUM"
        value = round(utilization * 100, 1)
        threshold = round(norm["seat_low_ratio"] * 100, 1)
        detail = f"활성 좌석 {m['latest_active_seats']}/{seats_licensed} ({value}%)"
        signals.append(_signal("SEAT_CONTRACTION", severity, detail, value, threshold))

    # --- TICKET_SPIKE: 긴급 티켓 미해결 또는 티켓 급증 ---
    urgent_open = int(m["urgent_open_tickets"])
    recent_tickets = int(m["recent_tickets_14d"])
    prior_tickets = int(m["prior_tickets_14d"])
    if urgent_open >= 1:
        detail = f"긴급(urgent) 티켓 {urgent_open}건 미해결"
        signals.append(
            _signal("TICKET_SPIKE", "HIGH", detail, urgent_open, norm["ticket_spike_min"])
        )
    else:
        threshold = max(norm["ticket_spike_min"], 2 * prior_tickets)
        if recent_tickets >= threshold:
            detail = f"최근 14일 티켓 {recent_tickets}건(직전 14일 {prior_tickets}건)"
            signals.append(_signal("TICKET_SPIKE", "MEDIUM", detail, recent_tickets, threshold))

    # --- RENEWAL_APPROACHING: 갱신 임박 + 낮은 헬스스코어 ---
    days_to_renewal = m["days_to_renewal"]
    if 0 <= days_to_renewal <= norm["renewal_window_days"] and hs < 60:
        severity = "HIGH" if hs < 40 else "MEDIUM"
        detail = f"갱신 {days_to_renewal}일 전 · 헬스스코어 {hs}"
        signals.append(
            _signal(
                "RENEWAL_APPROACHING",
                severity,
                detail,
                days_to_renewal,
                norm["renewal_window_days"],
            )
        )

    # --- LOW_ENGAGEMENT: 저활용 ---
    active_days_30 = int(m["active_days_30"])
    if days_since_signup >= 14 and active_days_30 <= norm["low_engagement_days"]:
        severity = "HIGH" if active_days_30 == 0 else "MEDIUM"
        last_active = m["last_active_date"] or "없음"
        detail = f"최근 30일 활성 {active_days_30}일 · 마지막 사용 {last_active}"
        signals.append(
            _signal(
                "LOW_ENGAGEMENT",
                severity,
                detail,
                active_days_30,
                norm["low_engagement_days"],
            )
        )

    # --- CSAT_LOW: 낮은 만족도 ---
    csat_avg = m["csat_avg"]
    if csat_avg is not None and csat_avg <= 2.5:
        severity = "MEDIUM" if csat_avg <= 1.5 else "LOW"
        value = round(csat_avg, 2)
        detail = f"최근 90일 평균 CSAT {value}"
        signals.append(_signal("CSAT_LOW", severity, detail, value, 2.5))

    signals.sort(key=lambda s: (SEVERITY_ORDER[s["severity"]], s["signal_code"]))
    return signals


def risk_tier(risk_score: float, params=None) -> str:
    """위험 점수를 등급으로 변환한다. LOW 하한 15는 고정이다."""
    p = scoring.normalize_params(params)
    if risk_score >= p["risk_critical"]:
        return "CRITICAL"
    if risk_score >= p["risk_high"]:
        return "HIGH"
    if risk_score >= p["risk_medium"]:
        return "MEDIUM"
    if risk_score >= 15:
        return "LOW"
    return "HEALTHY"


def build_risk(conn, params=None, today=None) -> dict:
    """활성 계정 전체의 위험 행, 평탄화 시그널, 요약을 만든다."""
    today = today or db.today_kst()
    norm = scoring.normalize_params(params)
    accounts = db.list_accounts(conn)

    rows: list[dict] = []
    flat_signals: list[dict] = []

    for acc in accounts:
        usage_rows = db.get_usage_series(conn, acc["id"], 180, today)
        invoices = db.list_invoices(conn, acc["id"])
        users = db.list_users(conn, acc["id"])
        milestones = db.list_milestones(conn, acc["id"])
        tickets = db.list_tickets(conn, acc["id"])

        h = scoring.compute_health(acc, usage_rows, invoices, users, milestones, tickets, today, norm)
        sigs = detect_signals(acc, usage_rows, invoices, users, milestones, tickets, today, norm)

        health_score = h["health_score"]
        signal_points = min(100.0, sum(SEVERITY_POINTS[s["severity"]] for s in sigs))
        risk_score = round(min(100.0, 0.5 * (100 - health_score) + 0.5 * signal_points), 1)
        tier = risk_tier(risk_score, norm)
        mrr = float(acc.get("mrr") or 0)

        rows.append(
            {
                "account_id": acc["id"],
                "account_code": acc.get("account_code") or "",
                "name": acc.get("name") or "",
                "segment": acc.get("segment") or "",
                "plan": acc.get("plan") or "",
                "mrr": mrr,
                "csm_owner": acc.get("csm_owner") or "",
                "renewal_date": acc.get("renewal_date") or "",
                "health_score": health_score,
                "health_grade": h["health_grade"],
                "risk_score": risk_score,
                "risk_tier": tier,
                "signal_count": len(sigs),
                "signal_codes": [s["signal_code"] for s in sigs],
                "top_severity": sigs[0]["severity"] if sigs else "",
                "rfm_segment": h["rfm"]["segment"],
                "days_to_renewal": h["metrics"]["days_to_renewal"],
            }
        )

        for sig in sigs:
            flat = dict(sig)
            flat.update(
                {
                    "account_id": acc["id"],
                    "account_code": acc.get("account_code") or "",
                    "account_name": acc.get("name") or "",
                    "mrr": mrr,
                    "plan": acc.get("plan") or "",
                    "segment": acc.get("segment") or "",
                    "health_score": health_score,
                    "risk_score": risk_score,
                    "risk_tier": tier,
                }
            )
            flat_signals.append(flat)

    rows.sort(
        key=lambda r: (
            TIER_ORDER.index(r["risk_tier"]),
            -r["risk_score"],
            -r["mrr"],
            r["account_code"],
        )
    )
    flat_signals.sort(
        key=lambda s: (
            SEVERITY_ORDER[s["severity"]],
            -s["risk_score"],
            s["account_code"],
            s["signal_code"],
        )
    )

    tier_counts = {tier: 0 for tier in TIER_ORDER}
    tier_mrr = {tier: 0.0 for tier in TIER_ORDER}
    for row in rows:
        tier_counts[row["risk_tier"]] += 1
        tier_mrr[row["risk_tier"]] += row["mrr"]
    tier_mrr = {tier: round(amount, 2) for tier, amount in tier_mrr.items()}

    signal_counts = {code: 0 for code in SIGNAL_CODES}
    severity_counts = {severity: 0 for severity in SEVERITY_ORDER}
    for sig in flat_signals:
        signal_counts[sig["signal_code"]] += 1
        severity_counts[sig["severity"]] += 1

    summary = {
        "account_count": len(rows),
        "tier_counts": tier_counts,
        "tier_mrr": tier_mrr,
        "signal_counts": signal_counts,
        "severity_counts": severity_counts,
        "signals_total": len(flat_signals),
        "mrr_at_risk": round(tier_mrr["CRITICAL"] + tier_mrr["HIGH"], 2),
        "risky_account_count": tier_counts["CRITICAL"] + tier_counts["HIGH"] + tier_counts["MEDIUM"],
    }

    return {
        "params": norm,
        "today": today,
        "generated_at": db.now_kst(),
        "rows": rows,
        "signals": flat_signals,
        "summary": summary,
    }


def run_risk_analysis(conn, params=None, today=None, actor: str = "system") -> dict:
    """위험 분석을 실행하고 시그널·파라미터·감사 로그를 저장한다."""
    result = build_risk(conn, params=params, today=today)
    n = db.replace_signals(conn, result["signals"])
    db.set_setting(conn, "last_params", json.dumps(result["params"], ensure_ascii=False))
    db.log_audit(
        conn,
        actor,
        "risk_run",
        "analysis",
        "",
        f"signals={n}; risky={result['summary']['risky_account_count']}",
    )
    conn.commit()
    result["saved"] = n
    return result
