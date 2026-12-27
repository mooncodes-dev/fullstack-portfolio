"""SiteLedger v1.0.0 변경계약(VO)·리스크 비교 엔진.

순수 함수만 제공한다. DB/IO 없음.
금액은 KRW 정수, 반올림은 대칭 HALF_UP(음수는 절댓값 기준 후 부호 복원).
"""
from __future__ import annotations

import math
import random
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

VO_STATUSES = ("draft", "submitted", "approved", "rejected", "deferred")
RISK_CATEGORIES = ("cost", "schedule", "quality", "contract", "supply")
RISK_STATUSES = ("open", "mitigating", "closed")
ITEM_KINDS = ("add", "delete", "modify")

_DEFAULT_WEIGHTS = {"cost": 0.40, "schedule": 0.25, "risk": 0.25, "urgency": 0.10}
_LEVEL_ORDER = {"high": 0, "warn": 1, "info": 2}


def round_half_up_int(value: Any) -> int:
    """대칭 HALF_UP으로 원 단위 정수를 반환한다."""
    d = Decimal(str(value))
    sign = -1 if d < 0 else 1
    return sign * int(abs(d).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _dec(value: Any) -> Decimal:
    return Decimal(str(value))


def _rate(project: dict | None, key: str, default: float) -> Decimal:
    if project and project.get(key) is not None:
        return _dec(project[key])
    return _dec(default)


def _is_int_like(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _parse_date(v: Any) -> date | None:
    if v is None or v == "":
        return None
    if isinstance(v, date) and not isinstance(v, datetime):
        return v
    if isinstance(v, datetime):
        return v.date()
    return date.fromisoformat(str(v)[:10])


def _clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def compute_vo_item(item: dict) -> dict:
    """VO 항목 금액을 kind별로 계산한다(§2.2)."""
    kind = item.get("kind")
    if kind not in ITEM_KINDS:
        raise ValueError(f"kind는 {ITEM_KINDS} 중 하나여야 합니다: {kind!r}")
    qty = item.get("qty", 0)
    unit_price = item.get("unit_price", 0)
    for name, v in (("qty", qty), ("unit_price", unit_price)):
        if v is None or _dec(v) < 0:
            raise ValueError(f"{name}는 0 이상이어야 합니다.")
    result = dict(item)
    amount = round_half_up_int(_dec(qty) * _dec(unit_price))
    if kind == "add":
        result["amount"] = amount
    elif kind == "delete":
        result["amount"] = -amount
    else:  # modify
        bq = item.get("baseline_qty", 0) or 0
        bp = item.get("baseline_unit_price", 0) or 0
        for name, v in (("baseline_qty", bq), ("baseline_unit_price", bp)):
            if _dec(v) < 0:
                raise ValueError(f"{name}는 0 이상이어야 합니다.")
        result["amount"] = amount - round_half_up_int(_dec(bq) * _dec(bp))
    return result


def compute_vo(vo: dict, project: dict) -> dict:
    """VO 항목 계산 및 롤업(§2.3)을 반환한다."""
    project = project or {}
    items = [compute_vo_item(it) for it in (vo.get("items") or [])]
    direct_delta = sum(it["amount"] for it in items)
    overhead_rate = _rate(project, "overhead_rate", 0.06)
    profit_rate = _rate(project, "profit_rate", 0.05)
    vat_rate = _rate(project, "vat_rate", 0.1)
    overhead_cost = round_half_up_int(_dec(direct_delta) * overhead_rate)
    profit_cost = round_half_up_int(_dec(direct_delta + overhead_cost) * profit_rate)
    subtotal = direct_delta + overhead_cost + profit_cost
    vat = round_half_up_int(_dec(subtotal) * vat_rate)
    result = dict(vo)
    result.update({
        "items": items,
        "direct_delta": int(direct_delta),
        "overhead_cost": int(overhead_cost),
        "profit_cost": int(profit_cost),
        "subtotal": int(subtotal),
        "vat": int(vat),
        "total_amount": int(subtotal + vat),
    })
    return result


def validate_vo(vo: dict, project: dict | None = None) -> list[str]:
    """VO 입력값을 검증해 오류 메시지 목록을 반환한다."""
    errors: list[str] = []
    if not str(vo.get("title") or "").strip():
        errors.append("title은 필수입니다.")
    if not str(vo.get("vo_no") or "").strip():
        errors.append("vo_no는 필수입니다.")
    status = vo.get("status", "draft")
    if status not in VO_STATUSES:
        errors.append(f"status는 {VO_STATUSES} 중 하나여야 합니다.")
    days = vo.get("schedule_impact_days", 0)
    if days is not None and not _is_int_like(days):
        # float 정수값 허용 여부: 정수가 아니면 오류
        if not (isinstance(days, float) and days.is_integer()):
            errors.append("schedule_impact_days는 정수여야 합니다.")
    submitted = decided = None
    for key in ("submitted_date", "decided_date"):
        v = vo.get(key)
        if v:
            try:
                parsed = _parse_date(v)
                if isinstance(v, str) and len(v) != 10:
                    raise ValueError
            except (ValueError, TypeError):
                errors.append(f"{key}는 YYYY-MM-DD 형식이어야 합니다.")
                parsed = None
            if key == "submitted_date":
                submitted = parsed
            else:
                decided = parsed
    if submitted and decided and decided < submitted:
        errors.append("decided_date는 submitted_date 이후여야 합니다.")
    items = vo.get("items", [])
    if items is None:
        items = []
    if not isinstance(items, list):
        errors.append("items는 리스트여야 합니다.")
    else:
        for i, it in enumerate(items):
            if not isinstance(it, dict):
                errors.append(f"items[{i}]는 객체여야 합니다.")
                continue
            if it.get("kind") not in ITEM_KINDS:
                errors.append(f"items[{i}].kind는 {ITEM_KINDS} 중 하나여야 합니다.")
            for key in ("qty", "unit_price", "baseline_qty", "baseline_unit_price"):
                v = it.get(key)
                if v is not None:
                    try:
                        if _dec(v) < 0:
                            errors.append(f"items[{i}].{key}는 0 이상이어야 합니다.")
                    except Exception:
                        errors.append(f"items[{i}].{key}는 숫자여야 합니다.")
    if project:
        for key in ("overhead_rate", "profit_rate", "vat_rate"):
            v = project.get(key)
            if v is not None and not (0 <= float(v) <= 1):
                errors.append(f"{key}는 0~1 범위여야 합니다.")
    return errors


def _baseline_supply(project: dict) -> int:
    if project.get("baseline_supply") is not None:
        return int(project["baseline_supply"])
    return int(project.get("contract_amount") or 0)


def summarize_vos(project: dict, vos: list[dict]) -> dict:
    """누적 계약 요약과 경고를 반환한다(§3·§4)."""
    project = project or {}
    baseline = _baseline_supply(project)
    vat_rate = _rate(project, "vat_rate", 0.1)
    computed: list[dict] = []
    for vo in vos or []:
        computed.append(vo if "subtotal" in vo and "items" in vo else compute_vo(vo, project))
        # subtotal이 있어도 items amount 미계산이면 재계산
        if "subtotal" in vo and vo.get("items") and any("amount" not in it for it in vo["items"] if isinstance(it, dict)):
            computed[-1] = compute_vo(vo, project)

    def _sum(statuses: tuple[str, ...]) -> int:
        return sum(int(v.get("subtotal") or 0) for v in computed if v.get("status", "draft") in statuses)

    approved = _sum(("approved",))
    pending = _sum(("submitted", "deferred"))
    rejected = _sum(("rejected",))

    def _sum_field(statuses: tuple[str, ...], field: str) -> int:
        return sum(int(v.get(field) or 0) for v in computed
                   if v.get("status", "draft") in statuses)

    approved_direct = _sum_field(("approved",), "direct_delta")
    approved_profit = _sum_field(("approved",), "profit_cost")
    margin_impact_pct = round(approved_profit / baseline * 100, 2) if baseline else None
    revised_supply = baseline + approved
    revised_vat = round_half_up_int(_dec(revised_supply) * vat_rate)
    delta_pct = round(approved / baseline * 100, 2) if baseline else None
    pending_delta_pct = round(pending / baseline * 100, 2) if baseline else None
    schedule_delta = sum(int(v.get("schedule_impact_days") or 0) for v in computed if v.get("status") == "approved")
    status_counts = {s: 0 for s in VO_STATUSES}
    for v in computed:
        if v.get("status", "draft") in status_counts:
            status_counts[v.get("status", "draft")] += 1

    alerts: list[dict] = []

    def add(code: str, level: str, vo_no: Any, message: str) -> None:
        alerts.append({"code": code, "level": level, "vo_no": vo_no, "message": message})

    if delta_pct is not None and delta_pct > 20:
        add("VO-CUM-20", "high", None, "누적 승인 변경액이 기준 계약의 20%를 초과했습니다. 계약 변경 절차를 확인하세요.")
    if delta_pct is not None and delta_pct > 10:
        add("VO-CUM-10", "warn", None, f"누적 승인 변경액이 기준 계약의 10.00%를 초과했습니다(현재 {delta_pct:.2f}%).")
    if revised_supply <= 0 and computed:
        # baseline 자체가 0이고 VO가 없으면 발화하지 않음; 승인으로 0 이하가 된 경우 포함
        if baseline > 0 or approved != 0:
            add("VO-REVISED-ZERO", "high", None, "변경 후 계약금액이 0원 이하입니다. 항목을 확인하세요.")
    elif revised_supply <= 0 and baseline <= 0 and approved < 0:
        add("VO-REVISED-ZERO", "high", None, "변경 후 계약금액이 0원 이하입니다. 항목을 확인하세요.")

    for v in computed:
        vo_no = v.get("vo_no")
        subtotal = int(v.get("subtotal") or 0)
        status = v.get("status", "draft")
        days = int(v.get("schedule_impact_days") or 0)
        if baseline == 0:
            if subtotal != 0:
                add("VO-SINGLE-30", "high", vo_no, f"{vo_no} 금액이 기준 계약의 30%를 초과합니다.")
        elif abs(subtotal) > baseline * 0.30:
            add("VO-SINGLE-30", "high", vo_no, f"{vo_no} 금액이 기준 계약의 30%를 초과합니다.")
        if subtotal < 0:
            add("VO-NEGATIVE", "info", vo_no, f"{vo_no}는 감액 변경입니다({subtotal:,}원).")
        if status == "approved" and not v.get("decided_date"):
            add("VO-NO-DECIDED", "warn", vo_no, f"{vo_no} 승인됐으나 결정일이 없습니다.")
        if status == "approved" and days != 0:
            add("VO-SCHEDULE", "info", vo_no, f"{vo_no} 승인으로 공기가 {days}일 변동됩니다.")
        if status not in ("approved", "rejected") and v.get("decided_date"):
            add("VO-DECIDED-EARLY", "warn", vo_no, f"{vo_no}는 미결정 상태인데 결정일이 입력됐습니다.")
        if not v.get("items"):
            add("VO-EMPTY", "warn", vo_no, f"{vo_no}에 항목이 없습니다.")

    alerts.sort(key=lambda a: (_LEVEL_ORDER[a["level"]], a["code"], str(a["vo_no"] or "")))
    return {
        "baseline_supply": int(baseline),
        "approved_subtotal": int(approved),
        "pending_subtotal": int(pending),
        "rejected_subtotal": int(rejected),
        "revised_supply": int(revised_supply),
        "revised_vat": int(revised_vat),
        "revised_total": int(revised_supply + revised_vat),
        "delta_pct": delta_pct,
        "pending_delta_pct": pending_delta_pct,
        "schedule_delta_days": int(schedule_delta),
        "approved_direct_delta": int(approved_direct),
        "approved_profit": int(approved_profit),
        "margin_impact_pct": margin_impact_pct,
        "threshold_pct": 10.0,
        "alerts": alerts,
        "status_counts": status_counts,
        "items": computed,
    }


def _tier(exposure: float) -> str:
    if exposure < 3_000_000:
        return "LOW"
    if exposure < 10_000_000:
        return "MEDIUM"
    if exposure < 30_000_000:
        return "HIGH"
    return "CRITICAL"


def summarize_risk(risk: dict, delay_cost_per_day: int = 500000) -> dict:
    """리스크 기대값·노출액·점수·등급을 계산한다(§5.2)."""
    p = float(risk.get("probability") or 0)
    cost = int(risk.get("cost_impact") or 0)
    days = int(risk.get("schedule_impact_days") or 0)
    expected_cost = round_half_up_int(_dec(str(p)) * _dec(cost))
    expected_delay = round(p * days, 2)
    exposure = round_half_up_int(_dec(expected_cost) + _dec(str(p * days)) * _dec(delay_cost_per_day))
    # 명세: exposure = expected_cost + expected_delay_days × delay_cost_per_day (반올림 전 기대지연 사용)
    score = int(round(100 * (0.4 * p + 0.3 * min(cost / 100_000_000, 1) + 0.3 * min(days / 30, 1))))
    score = max(0, min(100, score))
    result = dict(risk)
    result.update({
        "expected_cost": int(expected_cost),
        "expected_delay_days": float(expected_delay),
        "exposure": int(exposure),
        "score": score,
        "tier": _tier(exposure),
        "risk_level": "LOW" if score < 40 else ("MEDIUM" if score < 70 else "HIGH"),
    })
    return result


def validate_risk(risk: dict, vo_nos: set[str] | None = None) -> list[str]:
    """리스크 입력값을 검증해 오류 메시지 목록을 반환한다."""
    errors: list[str] = []
    if not str(risk.get("name") or "").strip():
        errors.append("name은 필수입니다.")
    if risk.get("category", "cost") not in RISK_CATEGORIES:
        errors.append(f"category는 {RISK_CATEGORIES} 중 하나여야 합니다.")
    if risk.get("status", "open") not in RISK_STATUSES:
        errors.append(f"status는 {RISK_STATUSES} 중 하나여야 합니다.")
    p = risk.get("probability", 0)
    try:
        if not (0 <= float(p) <= 1):
            errors.append("probability는 0~1 범위여야 합니다.")
    except (TypeError, ValueError):
        errors.append("probability는 숫자여야 합니다.")
    for key in ("cost_impact", "schedule_impact_days"):
        v = risk.get(key, 0)
        if not _is_int_like(v):
            if not (isinstance(v, float) and v.is_integer()):
                errors.append(f"{key}는 정수여야 합니다.")
                continue
        if int(v) < 0:
            errors.append(f"{key}는 0 이상이어야 합니다.")
    vo_no = risk.get("vo_no")
    if vo_no and vo_nos is not None and vo_no not in vo_nos:
        errors.append(f"vo_no {vo_no!r}에 해당하는 VO가 없습니다.")
    return errors


def _quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return float(sorted_vals[0])
    idx = q * (len(sorted_vals) - 1)
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return float(sorted_vals[int(idx)])
    return float(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (idx - lo))


def _histogram(vals: list[float], as_int: bool) -> list[dict]:
    if not vals:
        return []
    lo_v, hi_v = min(vals), max(vals)
    if lo_v == hi_v:
        x0 = int(round(lo_v)) if as_int else round(float(lo_v), 1)
        return [{"x0": x0, "x1": x0, "count": len(vals)}] + [
            {"x0": x0, "x1": x0, "count": 0} for _ in range(11)
        ] if False else [{"x0": x0, "x1": x0, "count": len(vals)}]
    width = (hi_v - lo_v) / 12
    buckets = []
    for i in range(12):
        b_lo = lo_v + width * i
        b_hi = lo_v + width * (i + 1)
        if i < 11:
            count = sum(1 for v in vals if b_lo <= v < b_hi)
        else:
            count = sum(1 for v in vals if b_lo <= v <= b_hi)
        buckets.append({
            "x0": int(round(b_lo)) if as_int else round(float(b_lo), 1),
            "x1": int(round(b_hi)) if as_int else round(float(b_hi), 1),
            "count": count,
        })
    return buckets


def monte_carlo(risks: list[dict], iterations: int = 2000, seed: int = 42,
                delay_cost_per_day: int = 500000) -> dict:
    """결정적 시드 몬테카를로 시뮬레이션을 수행한다(§6)."""
    iterations = max(100, min(20000, int(iterations)))
    active = [r for r in (risks or []) if r.get("status", "open") != "closed"]
    if not active:
        zero_cost = {"p10": 0, "p50": 0, "p80": 0, "p90": 0, "mean": 0, "histogram": []}
        zero_days = {"p10": 0.0, "p50": 0.0, "p80": 0.0, "p90": 0.0, "mean": 0.0, "histogram": []}
        return {
            "iterations": iterations, "seed": seed,
            "cost": zero_cost, "days": zero_days,
            "contingency_recommendation": {"cost_p80": 0, "delay_p80_days": 0.0, "note": "활성 리스크가 없습니다."},
            "risk_count": 0,
        }
    rng = random.Random(seed)
    cost_totals: list[float] = []
    delay_totals: list[float] = []
    for _ in range(iterations):
        c_sum = d_sum = 0.0
        for r in active:
            p = float(r.get("probability") or 0)
            cost = float(r.get("cost_impact") or 0)
            days = float(r.get("schedule_impact_days") or 0)
            c_min, c_mode, c_max = 0.2 * cost, max(p * cost, 0.2 * cost), cost
            d_min, d_mode, d_max = 0.2 * days, max(p * days, 0.2 * days), days
            c_sum += rng.triangular(c_min, c_max, c_mode) if c_max > c_min else c_max
            d_sum += rng.triangular(d_min, d_max, d_mode) if d_max > d_min else d_max
        cost_totals.append(c_sum)
        delay_totals.append(d_sum)
    cs, ds = sorted(cost_totals), sorted(delay_totals)
    cost_out = {
        "p10": round_half_up_int(_quantile(cs, 0.10)),
        "p50": round_half_up_int(_quantile(cs, 0.50)),
        "p80": round_half_up_int(_quantile(cs, 0.80)),
        "p90": round_half_up_int(_quantile(cs, 0.90)),
        "mean": round_half_up_int(sum(cs) / len(cs)),
        "histogram": _histogram(cost_totals, True),
    }
    days_out = {
        "p10": round(_quantile(ds, 0.10), 1),
        "p50": round(_quantile(ds, 0.50), 1),
        "p80": round(_quantile(ds, 0.80), 1),
        "p90": round(_quantile(ds, 0.90), 1),
        "mean": round(sum(ds) / len(ds), 1),
        "histogram": _histogram(delay_totals, False),
    }
    return {
        "iterations": iterations, "seed": seed,
        "cost": cost_out, "days": days_out,
        "contingency_recommendation": {
            "cost_p80": cost_out["p80"],
            "delay_p80_days": days_out["p80"],
            "note": "P80 기준 우발비 충당을 권장합니다.",
        },
        "risk_count": len(active),
    }


def _normalize_weights(weights: dict | None) -> dict:
    w = dict(_DEFAULT_WEIGHTS)
    if weights:
        for k in w:
            if weights.get(k) is not None:
                w[k] = float(weights[k])
    total = sum(w.values())
    if total <= 0:
        return dict(_DEFAULT_WEIGHTS)
    return {k: v / total for k, v in w.items()}


def vo_decision_matrix(project_or_baseline: Any, vos: list[dict], risks: list[dict],
                       weights: dict | None = None, today: date | str | None = None) -> list[dict]:
    """VO 의사결정 매트릭스를 계산한다(§7)."""
    if isinstance(project_or_baseline, dict):
        project = project_or_baseline
        baseline = _baseline_supply(project)
    else:
        project = {}
        baseline = int(project_or_baseline or 0)
    w = _normalize_weights(weights)
    if today is None:
        today_d = datetime.now(timezone(timedelta(hours=9))).date()
    else:
        today_d = _parse_date(today) or datetime.now(timezone(timedelta(hours=9))).date()

    # vo_no -> 연결 리스크 최고 score
    best_score: dict[str, int] = {}
    for r in risks or []:
        vo_no = r.get("vo_no")
        if vo_no:
            s = summarize_risk(r)["score"]
            best_score[vo_no] = max(best_score.get(vo_no, 0), s)

    urgency_base = {"submitted": 70, "deferred": 40, "draft": 30, "approved": 0, "rejected": 0}
    results: list[dict] = []
    for vo in vos or []:
        computed = vo if "subtotal" in vo else compute_vo(vo, project)
        subtotal = int(computed.get("subtotal") or 0)
        days = int(computed.get("schedule_impact_days") or 0)
        status = computed.get("status", "draft")
        ratio = abs(subtotal) / baseline if baseline else 1.0
        cost_score = _clamp(100 - ratio * 200, 0, 100)
        # 명세 §7 예시(+4일 → 80점)와 일치하도록: 지연일은 −5/일, 단축일(−)은 +2/일 보정
        schedule_score = _clamp(100 - max(days, 0) * 5 + max(-days, 0) * 2, 0, 100)
        risk_score = _clamp(100 - best_score.get(computed.get("vo_no"), 0), 0, 100)
        urgency = float(urgency_base.get(status, 0))
        submitted = _parse_date(computed.get("submitted_date")) if computed.get("submitted_date") else None
        if submitted and (today_d - submitted).days >= 14:
            urgency += 20
        urgency_score = _clamp(urgency, 0, 100)
        total = (w["cost"] * cost_score + w["schedule"] * schedule_score
                 + w["risk"] * risk_score + w["urgency"] * urgency_score)
        total_r = round(total, 2)
        if total_r >= 75:
            rec = "승인 권장"
        elif total_r >= 55:
            rec = "조건부 승인"
        elif total_r >= 40:
            rec = "보류·검토"
        else:
            rec = "반대·재협의"
        results.append({
            "vo_id": computed.get("id"),
            "vo_no": computed.get("vo_no"),
            "title": computed.get("title"),
            "status": status,
            "subtotal": subtotal,
            "schedule_impact_days": days,
            "criteria": {
                "cost": float(cost_score),
                "schedule": float(schedule_score),
                "risk": float(risk_score),
                "urgency": float(urgency_score),
            },
            "weighted_sum": total_r,
            "weighted_score": total_r,
            "recommendation": rec,
        })
    return results


def build_risk_report(project: dict, vos: list[dict], risks: list[dict],
                      iterations: int = 2000, seed: int = 42, weights: dict | None = None,
                      delay_cost_per_day: int = 500000, today: Any = None) -> dict:
    """API /risk-report 응답 본문을 구성한다."""
    project = project or {}
    summarized = [summarize_risk(r, delay_cost_per_day) for r in (risks or [])]
    active = [r for r in summarized if r.get("status", "open") != "closed"]
    portfolio_exposure = sum(r["exposure"] for r in active)
    return {
        "monte_carlo": monte_carlo(risks or [], iterations, seed, delay_cost_per_day),
        "risks": summarized,
        "vo_decisions": vo_decision_matrix(project, vos or [], risks or [], weights, today),
        "weights": _normalize_weights(weights),
        "portfolio_exposure": int(portfolio_exposure),
        "portfolio_tier": _tier(portfolio_exposure),
        "total_expected_cost": int(sum(r["expected_cost"] for r in active)),
        "total_expected_delay_days": round(sum(r["expected_delay_days"] for r in active), 2),
        "delay_cost_per_day": int(delay_cost_per_day),
        "vo_summary": summarize_vos(project, vos or []),
    }
