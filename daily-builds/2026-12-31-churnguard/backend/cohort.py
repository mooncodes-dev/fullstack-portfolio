from __future__ import annotations

# 월별·주별 코호트 리텐션 계산 모듈이다.
import calendar
from datetime import date, timedelta

try:
    from . import db
except ImportError:  # 패키지 밖에서 직접 실행하는 경우
    import db


def week_monday(date_str: str) -> str:
    # 해당 날짜가 속한 주의 월요일을 반환한다.
    d = date.fromisoformat(date_str)
    return (d - timedelta(days=d.weekday())).isoformat()


def cohort_key(date_str: str, kind: str = "monthly") -> str:
    # 가입일 기준 코호트 키를 반환한다.
    if kind == "monthly":
        return date_str[:7]
    if kind == "weekly":
        return week_monday(date_str)
    raise ValueError("invalid_kind")


def _shift_period(key: str, k: int, kind: str) -> str:
    # 코호트 키를 k기간만큼 이동한다.
    if kind == "monthly":
        year = int(key[:4])
        month = int(key[5:7])
        total = year * 12 + (month - 1) + k
        y = total // 12
        m = total % 12 + 1
        return f"{y:04d}-{m:02d}"
    if kind == "weekly":
        return (date.fromisoformat(key) + timedelta(days=7 * k)).isoformat()
    raise ValueError("invalid_kind")


def _period_range(key: str, kind: str) -> tuple[str, str]:
    # 기간 키의 시작일과 종료일을 반환한다.
    if kind == "monthly":
        year = int(key[:4])
        month = int(key[5:7])
        last_day = calendar.monthrange(year, month)[1]
        return f"{key}-01", f"{key}-{last_day:02d}"
    if kind == "weekly":
        start = date.fromisoformat(key)
        return key, (start + timedelta(days=6)).isoformat()
    raise ValueError("invalid_kind")


def build_cohort(conn, kind="monthly", periods=12, today=None) -> dict:
    # 월별 또는 주별 코호트 리텐션 표를 구축한다.
    if kind not in ("monthly", "weekly"):
        raise ValueError("invalid_kind")
    periods = max(2, min(18, int(periods)))
    today = today or db.today_kst()

    accounts = db.list_accounts(conn, include_churned=True)
    usage = db.list_usage_daily(conn)

    # 계정별 활성 사용 날짜 집합을 만든다.
    active_dates: dict = {}
    for row in usage:
        try:
            active_seats = row.get("active_seats") or 0
        except AttributeError:
            continue
        if active_seats > 0:
            account_id = row.get("account_id")
            usage_date = row.get("usage_date")
            if account_id is None or not usage_date:
                continue
            active_dates.setdefault(account_id, set()).add(usage_date)

    # 가입일 기준으로 계정을 코호트에 배정한다.
    grouped: dict[str, list[dict]] = {}
    for account in accounts:
        signup_date = account.get("signup_date")
        if not signup_date:
            continue
        key = cohort_key(signup_date, kind)
        start, _end = _period_range(key, kind)
        if start > today:
            continue
        grouped.setdefault(key, []).append(account)

    # 가장 최근 periods개 코호트만 오름차순으로 남긴다.
    keys = sorted(grouped.keys())[-periods:]

    cohorts = []
    for key in keys:
        members = grouped[key]
        size = len(members)
        initial_mrr = round(sum(float(a.get("mrr") or 0) for a in members), 2)

        pcts: list = []
        mrr_pcts: list = []
        active_counts: list = []

        for p in range(periods):
            pkey = _shift_period(key, p, kind)
            start, end = _period_range(pkey, kind)
            if start > today:
                # 미래 기간은 아직 관측할 수 없다.
                pcts.append(None)
                mrr_pcts.append(None)
                active_counts.append(None)
                continue

            active_count = 0
            active_mrr = 0.0
            for account in members:
                dates = active_dates.get(account.get("id"), set())
                # 기간 안에 활성 사용일이 하나라도 있으면 유지로 본다.
                if any(start <= d <= end for d in dates):
                    active_count += 1
                    active_mrr += float(account.get("mrr") or 0)

            pct = round(100 * active_count / size, 1) if size else 0.0
            mrr_pct = (
                round(100 * active_mrr / initial_mrr, 1)
                if initial_mrr > 0
                else 0.0
            )
            pcts.append(pct)
            mrr_pcts.append(mrr_pct)
            active_counts.append(active_count)

        cohorts.append(
            {
                "cohort": key,
                "size": size,
                "initial_mrr": initial_mrr,
                "pcts": pcts,
                "mrr_pcts": mrr_pcts,
                "active_counts": active_counts,
            }
        )

    # 기간별 평균은 미래 기간(None)을 제외하고 계산한다.
    averages: list = []
    mrr_averages: list = []
    for p in range(periods):
        values = [c["pcts"][p] for c in cohorts if c["pcts"][p] is not None]
        averages.append(round(sum(values) / len(values), 1) if values else None)
        mrr_values = [
            c["mrr_pcts"][p] for c in cohorts if c["mrr_pcts"][p] is not None
        ]
        mrr_averages.append(
            round(sum(mrr_values) / len(mrr_values), 1) if mrr_values else None
        )

    latest = cohorts[-1] if cohorts else None
    summary = {
        "cohort_count": len(cohorts),
        "account_count": sum(c["size"] for c in cohorts),
        "avg_p1": averages[1] if len(averages) > 1 else None,
        "avg_p3": averages[3] if len(averages) > 3 else None,
        "avg_p6": averages[6] if len(averages) > 6 else None,
        "mrr_avg_p1": mrr_averages[1] if len(mrr_averages) > 1 else None,
        "latest_cohort": latest["cohort"] if latest else "",
        "latest_cohort_size": latest["size"] if latest else 0,
        "latest_p1": (
            latest["pcts"][1]
            if latest and len(latest["pcts"]) > 1
            else None
        ),
    }

    return {
        "kind": kind,
        "periods": periods,
        "today": today,
        "cohorts": cohorts,
        "averages": averages,
        "mrr_averages": mrr_averages,
        "summary": summary,
    }


def cohort_analysis(conn, periods=12, today=None) -> dict:
    # 월별·주별 코호트 분석을 함께 반환한다.
    resolved_today = today or db.today_kst()
    return {
        "monthly": build_cohort(conn, "monthly", periods, today),
        "weekly": build_cohort(conn, "weekly", periods, today),
        "today": resolved_today,
        "generated_at": db.now_kst(),
    }
