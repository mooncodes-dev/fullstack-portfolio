"""StockPilot 재고 최적화, 안전재고 산정 및 공급사별 발주 제안 모듈."""

from __future__ import annotations

import json
import math
import statistics

try:
    from . import db, forecaster
except ImportError:
    import db, forecaster


# 재고 최적화 기본 정책과 위험도별 표시 우선순위
DEFAULT_PARAMS = {
    "service_level": 0.95,
    "review_period_days": 7,
    "horizon_days": 14,
    "target_days": 60,
    "holding_rate": 0.20,
    "order_cost": 50000.0,
}

SEVERITY_ORDER = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MEDIUM": 2,
    "OVERSTOCK": 3,
    "LOW": 4,
    "OK": 5,
}


def normalize_params(params: dict | None) -> dict:
    """허용된 최적화 파라미터만 선택하고 자료형과 허용 범위를 보정한다."""
    normalized = DEFAULT_PARAMS.copy()

    if not isinstance(params, dict):
        return normalized

    # 각 항목의 최솟값, 최댓값, 최종 자료형을 정의한다.
    limits = {
        "service_level": (0.80, 0.99, float),
        "review_period_days": (1, 60, int),
        "horizon_days": (7, 90, int),
        "target_days": (14, 365, int),
        "holding_rate": (0.05, 1.0, float),
        "order_cost": (0.0, 10000000.0, float),
    }

    for key, (lower, upper, converter) in limits.items():
        if key not in params:
            continue

        try:
            value = float(params[key])

            # 비정상적인 실수는 계산에 사용하지 않고 기본값을 유지한다.
            if not math.isfinite(value):
                continue

            value = max(lower, min(upper, value))
            normalized[key] = converter(value)
        except (TypeError, ValueError, OverflowError):
            continue

    return normalized


def classify_abc(
    items: list[dict],
    a_share: float = 0.80,
    b_share: float = 0.95,
) -> list[dict]:
    """추정 연간매출액의 누적 비중에 따라 상품을 A·B·C 등급으로 분류한다."""
    ordered = sorted(
        items,
        key=lambda item: (
            -float(item.get("annual_value") or 0.0),
            item["sku_id"],
        ),
    )

    # 음수 매출액은 비중 계산에서 제외하되 원본 항목은 변경하지 않는다.
    total = sum(
        max(0.0, float(item.get("annual_value") or 0.0))
        for item in ordered
    )

    result = []
    cumulative_value = 0.0

    for item in ordered:
        row = item.copy()
        value = max(0.0, float(item.get("annual_value") or 0.0))

        if total <= 0.0:
            abc_class = "C"
            value_share = 0.0
            cumulative_share = 0.0
        else:
            cumulative_value += value
            value_share = value / total
            cumulative_share = min(1.0, cumulative_value / total)

            # 등급 경계에서 부동소수점 오차로 인한 오분류를 방지한다.
            if cumulative_share <= a_share + 1e-9:
                abc_class = "A"
            elif cumulative_share <= b_share + 1e-9:
                abc_class = "B"
            else:
                abc_class = "C"

        row["abc_class"] = abc_class
        row["value_share"] = round(value_share, 4)
        row["cumulative_share"] = round(cumulative_share, 4)
        result.append(row)

    return result


def coefficient_of_variation(series: list[float]) -> float:
    """일별 판매 수량의 모집단 표준편차를 평균으로 나눈 변동계수를 반환한다."""
    if not series:
        return 0.0

    mean = statistics.mean(series)
    if mean <= 0:
        return 0.0

    return round(statistics.pstdev(series) / mean, 4)


def classify_xyz(cv: float) -> str:
    """수요 변동계수를 기준으로 상품을 X·Y·Z 등급으로 분류한다."""
    if cv <= 0.5:
        return "X"
    if cv <= 1.0:
        return "Y"
    return "Z"


def safety_stock(
    avg_daily: float,
    demand_sd: float,
    lead_time_days: float,
    lead_time_sd: float,
    service_level: float = 0.95,
) -> dict:
    """수요와 리드타임의 변동성을 함께 반영하여 안전재고를 계산한다."""
    z = forecaster.z_value(service_level)

    demand = max(0.0, avg_daily)
    demand_deviation = max(0.0, demand_sd)
    lead_time = max(0.0, lead_time_days)
    lead_time_deviation = max(0.0, lead_time_sd)

    # 리드타임 동안의 수요 분산과 리드타임 변동에 따른 분산을 합산한다.
    variance = (
        lead_time * demand_deviation ** 2
        + demand ** 2 * lead_time_deviation ** 2
    )
    raw = z * math.sqrt(variance)

    # 반환용 원시값의 반올림과 실제 안전재고의 올림을 분리한다.
    quantity = max(0, math.ceil(raw - 1e-9))

    return {
        "z": round(z, 4),
        "raw": round(raw, 3),
        "safety_stock": quantity,
    }


def reorder_point(
    avg_daily: float,
    lead_time_days: float,
    safety_stock_qty: int,
) -> int:
    """리드타임 동안의 예상 수요에 안전재고를 더해 재주문점을 계산한다."""
    demand = max(0.0, avg_daily)
    lead_time = max(0.0, lead_time_days)
    buffer = max(0, safety_stock_qty)

    return max(0, math.ceil(demand * lead_time + buffer - 1e-9))


def eoq(
    annual_demand: float,
    order_cost: float,
    unit_cost: float,
    holding_rate: float = 0.2,
) -> int:
    """연간 수요와 발주비용 및 연간 단위 보유비용으로 경제적 발주량을 산정한다."""
    if (
        annual_demand <= 0
        or order_cost <= 0
        or unit_cost <= 0
        or holding_rate <= 0
    ):
        return 0

    holding_cost = unit_cost * holding_rate
    if holding_cost <= 0:
        return 0

    quantity = math.sqrt(2 * annual_demand * order_cost / holding_cost)
    return int(round(quantity))


def round_up_to_pack(qty: float, pack_size: int) -> int:
    """발주 수량을 포장 단위의 정수 배수로 올림한다."""
    if qty <= 0:
        return 0

    if pack_size <= 1:
        return math.ceil(qty - 1e-9)

    return math.ceil(qty / pack_size) * pack_size


def suggest_order_qty(
    avg_daily: float,
    lead_time_days: float,
    safety_stock_qty: int,
    reorder_point_qty: int,
    inventory_position: float,
    eoq_qty: int,
    moq: int,
    pack_size: int,
    review_period_days: int,
) -> dict:
    """재주문점 도달 여부와 경제적 발주량·최소주문량·포장 단위로 발주량을 제안한다."""
    # 리드타임과 다음 재고 검토일까지 필요한 수요를 목표재고에 반영한다.
    target_level = max(
        0,
        math.ceil(
            avg_daily * (lead_time_days + review_period_days)
            + safety_stock_qty
        ),
    )

    needs_order = avg_daily > 0 and inventory_position <= reorder_point_qty

    if needs_order:
        raw = max(
            eoq_qty,
            target_level - inventory_position,
            moq,
            1,
        )
        order_qty = round_up_to_pack(raw, pack_size)
    else:
        raw = 0.0
        order_qty = 0

    return {
        "needs_order": needs_order,
        "order_qty": order_qty,
        "target_level": target_level,
        "raw_qty": round(raw, 2),
    }


def compute_sku_metrics(
    sku: dict,
    series: list[float],
    on_hand: int,
    on_order: int,
    params: dict,
    end_date: str | None = None,
) -> dict:
    """단일 상품의 수요예측, 재고 정책, 발주 제안 및 위험 지표를 계산한다."""
    params = normalize_params(params)
    end = end_date or db.today_kst()

    # 공급사 정보가 없는 상품에는 기본 리드타임과 표준편차를 적용한다.
    supplier_lead_time = sku.get("supplier_lead_time_days")
    supplier_lead_time_sd = sku.get("supplier_lead_time_sd")

    lead_time_days = max(
        0,
        int(supplier_lead_time if supplier_lead_time is not None else 14),
    )
    lead_time_sd = max(
        0.0,
        float(supplier_lead_time_sd if supplier_lead_time_sd is not None else 2.0),
    )

    # 상품별 주문 조건을 우선하고 미지정 시 공급사 주문 조건을 사용한다.
    moq = max(
        1,
        int(sku.get("moq") or sku.get("supplier_moq") or 1),
    )
    pack_size = max(
        1,
        int(sku.get("pack_size") or sku.get("supplier_order_multiple") or 1),
    )

    unit_cost = float(sku.get("unit_cost") or 0.0)
    unit_price = float(sku.get("unit_price") or 0.0)
    inventory_position = max(0, on_hand) + max(0, on_order)

    # 자동 선택된 예측 모형의 일평균 수요를 재고 정책의 기준으로 사용한다.
    forecast = forecaster.forecast_series(
        series,
        horizon=params["horizon_days"],
        method="auto",
        period=7,
        service_level=params["service_level"],
    )

    avg_daily = round(forecast["avg_daily"], 2)
    demand_sd = round(statistics.pstdev(series), 3) if series else 0.0
    cv = coefficient_of_variation(series)
    xyz_class = classify_xyz(cv)

    annual_demand = avg_daily * 365
    annual_value = round(annual_demand * unit_price, 2)

    # 안전재고와 재주문점을 산정한다.
    safety = safety_stock(
        avg_daily=avg_daily,
        demand_sd=demand_sd,
        lead_time_days=lead_time_days,
        lead_time_sd=lead_time_sd,
        service_level=params["service_level"],
    )
    safety_stock_qty = safety["safety_stock"]

    reorder_point_qty = reorder_point(
        avg_daily=avg_daily,
        lead_time_days=lead_time_days,
        safety_stock_qty=safety_stock_qty,
    )

    eoq_qty = eoq(
        annual_demand=annual_demand,
        order_cost=params["order_cost"],
        unit_cost=unit_cost,
        holding_rate=params["holding_rate"],
    )

    suggestion = suggest_order_qty(
        avg_daily=avg_daily,
        lead_time_days=lead_time_days,
        safety_stock_qty=safety_stock_qty,
        reorder_point_qty=reorder_point_qty,
        inventory_position=inventory_position,
        eoq_qty=eoq_qty,
        moq=moq,
        pack_size=pack_size,
        review_period_days=params["review_period_days"],
    )

    suggested_qty = suggestion["order_qty"]
    suggested_cost = round(suggested_qty * unit_cost, 2)
    needs_order = suggestion["needs_order"]

    # 현재고와 입고예정 수량을 포함한 재고위치로 예상 품절일을 산정한다.
    stockout = forecaster.expected_stockout(
        on_hand,
        on_order,
        forecast["forecast"],
        end,
    )
    stockout_day = stockout["stockout_day"]
    stockout_date = stockout["stockout_date"]
    days_of_supply = stockout["days_of_supply"]

    # 목표 보유일수를 초과하는 재고 중 정수 단위 수량만 과잉재고로 계산한다.
    overstock_qty = 0
    overstock_value = 0.0

    if (
        days_of_supply is not None
        and days_of_supply > params["target_days"]
        and avg_daily > 0
    ):
        overstock_qty = max(
            0,
            math.floor(inventory_position - avg_daily * params["target_days"]),
        )
        overstock_value = round(overstock_qty * unit_cost, 2)

    # 위험 판정은 위에서부터 최초로 충족하는 조건 하나만 적용한다.
    review_period_days = params["review_period_days"]

    if inventory_position <= 0 and avg_daily > 0:
        risk = "CRITICAL"
        reason = "재고 소진(품절)"
    elif stockout_day is not None and stockout_day <= lead_time_days:
        risk = "CRITICAL"
        reason = f"리드타임 {lead_time_days}일 내 품절 예상(D-{stockout_day})"
    elif (
        stockout_day is not None
        and stockout_day <= lead_time_days + review_period_days
    ):
        risk = "HIGH"
        reason = f"리드타임·검토주기 내 품절 예상(D-{stockout_day})"
    elif inventory_position <= reorder_point_qty:
        risk = "HIGH"
        reason = "재주문점(ROP) 이하"
    elif overstock_value > 0:
        risk = "OVERSTOCK"
        reason = "과잉재고"
    elif stockout_day is not None:
        risk = "MEDIUM"
        reason = f"예측기간 내 품절 예상(D-{stockout_day})"
    elif needs_order:
        risk = "MEDIUM"
        reason = "발주 필요"
    elif (
        days_of_supply is not None
        and days_of_supply <= max(lead_time_days * 1.25, lead_time_days + 3)
    ):
        risk = "LOW"
        reason = "리드타임 대비 재고일수 부족"
    else:
        risk = "OK"
        reason = "정상"

    return {
        "sku_id": sku["id"],
        "sku_code": sku["sku_code"],
        "name": sku["name"],
        "category": sku.get("category") or "미분류",
        "brand": sku.get("brand") or "",
        "channel_name": sku.get("channel_name") or "",
        "supplier_id": sku.get("supplier_id"),
        "supplier_name": sku.get("supplier_name") or "",
        "lead_time_days": lead_time_days,
        "lead_time_sd": lead_time_sd,
        "moq": moq,
        "pack_size": pack_size,
        "unit_cost": unit_cost,
        "unit_price": unit_price,
        "on_hand": on_hand,
        "on_order": on_order,
        "inventory_position": inventory_position,
        "avg_daily": avg_daily,
        "demand_sd": demand_sd,
        "cv": cv,
        "xyz_class": xyz_class,
        "forecast_method": forecast["method"],
        "forecast_total": forecast["total"],
        "forecast": forecast["forecast"],
        "sigma": forecast["sigma"],
        "mae": forecast["mae"],
        "mape": forecast["mape"],
        "z": safety["z"],
        "safety_stock": safety_stock_qty,
        "reorder_point": reorder_point_qty,
        "eoq": eoq_qty,
        "target_level": suggestion["target_level"],
        "suggested_qty": suggested_qty,
        "suggested_cost": suggested_cost,
        "needs_order": needs_order,
        "stockout_day": stockout_day,
        "stockout_date": stockout_date,
        "days_of_supply": days_of_supply,
        "overstock_qty": overstock_qty,
        "overstock_value": overstock_value,
        "annual_value": annual_value,
        "risk": risk,
        "reason": reason,
        "abc_class": "",
    }


def build_analysis(
    conn,
    params: dict | None = None,
    end_date: str | None = None,
) -> dict:
    """전체 활성 상품의 재고 최적화 분석과 분류·경보·요약을 저장 없이 생성한다."""
    end = end_date or db.today_kst()
    norm = normalize_params(params)
    skus = db.list_skus(conn)
    rows = []

    # 채널별 판매를 합산한 연속 90일 수요와 창고별 최신 재고를 사용한다.
    for sku in skus:
        sales = db.get_sales_series(
            conn,
            sku["id"],
            days=90,
            end_date=end,
        )
        series = [float(record["qty"]) for record in sales]
        inventory = db.get_inventory_totals(conn, sku["id"])

        row = compute_sku_metrics(
            sku=sku,
            series=series,
            on_hand=inventory["on_hand"],
            on_order=inventory["on_order"],
            params=norm,
            end_date=end,
        )
        rows.append(row)

    # 전체 상품의 추정 연간매출액을 기준으로 ABC 등급과 매출 비중을 부여한다.
    rows = classify_abc(rows)

    rows.sort(
        key=lambda row: (
            SEVERITY_ORDER[row["risk"]],
            row["stockout_day"] if row["stockout_day"] is not None else 9999,
            row["sku_code"],
        )
    )

    abc_counts = {abc: 0 for abc in "ABC"}
    xyz_counts = {xyz: 0 for xyz in "XYZ"}
    matrix = {abc + xyz: 0 for abc in "ABC" for xyz in "XYZ"}
    risk_counts = {risk: 0 for risk in SEVERITY_ORDER}
    alerts = []

    for row in rows:
        abc = row["abc_class"]
        xyz = row["xyz_class"]
        risk = row["risk"]

        abc_counts[abc] += 1
        xyz_counts[xyz] += 1
        matrix[abc + xyz] += 1
        risk_counts[risk] += 1

        if risk == "OK":
            continue

        # 경보 유형별 관측값과 임계값은 해당 위험 판단에 필요한 지표를 사용한다.
        if risk == "OVERSTOCK":
            alert_type = "OVERSTOCK"
            value = row["overstock_value"]
            threshold = norm["target_days"]
        elif row["stockout_day"] is not None:
            alert_type = "STOCKOUT"
            value = row["stockout_day"]
            threshold = row["lead_time_days"]
        elif row["needs_order"]:
            alert_type = "REORDER"
            value = row["suggested_qty"]
            threshold = row["reorder_point"]
        else:
            alert_type = "LOW_STOCK"
            value = (
                row["days_of_supply"]
                if row["days_of_supply"] is not None
                else 0
            )
            threshold = row["lead_time_days"]

        alerts.append(
            {
                "sku_id": row["sku_id"],
                "alert_type": alert_type,
                "severity": risk,
                "message": f"{row['sku_code']} {row['name']}: {row['reason']}",
                "value": value,
                "threshold": threshold,
                "sku_code": row["sku_code"],
                "sku_name": row["name"],
            }
        )

    alerts.sort(
        key=lambda alert: (
            SEVERITY_ORDER[alert["severity"]],
            alert["sku_code"],
        )
    )

    # 실측값이 없어 MAPE를 계산할 수 없는 상품은 평균에서 제외한다.
    mape_values = [row["mape"] for row in rows if row["mape"] is not None]

    summary = {
        "sku_count": len(rows),
        "total_inventory_value": round(
            sum((row["on_hand"] * row["unit_cost"] for row in rows), 0.0),
            2,
        ),
        "total_overstock_value": round(
            sum((row["overstock_value"] for row in rows), 0.0),
            2,
        ),
        "overstock_sku_count": sum(
            1 for row in rows if row["overstock_value"] > 0
        ),
        "needs_order_count": sum(1 for row in rows if row["needs_order"]),
        "suggested_order_value": round(
            sum((row["suggested_cost"] for row in rows), 0.0),
            2,
        ),
        "critical_count": risk_counts["CRITICAL"],
        "high_count": risk_counts["HIGH"],
        "medium_count": risk_counts["MEDIUM"],
        "overstock_count": risk_counts["OVERSTOCK"],
        "low_count": risk_counts["LOW"],
        "ok_count": risk_counts["OK"],
        "alert_count": len(alerts),
        "stockout_sku_count": sum(
            1 for row in rows if row["stockout_day"] is not None
        ),
        "avg_mape": (
            round(statistics.mean(mape_values), 2) if mape_values else None
        ),
    }

    return {
        "params": norm,
        "generated_at": db.now_kst(),
        "end_date": end,
        "rows": rows,
        "summary": summary,
        "abc_counts": abc_counts,
        "xyz_counts": xyz_counts,
        "matrix": matrix,
        "alerts": alerts,
    }


def run_optimization(
    conn,
    params: dict | None = None,
    end_date: str | None = None,
    actor: str = "system",
) -> dict:
    """재고 최적화를 실행하고 경보와 적용 파라미터 및 감사 로그를 저장한다."""
    analysis = build_analysis(conn, params, end_date)
    rows = analysis["rows"]

    try:
        n = db.replace_alerts(conn, analysis["alerts"])

        db.set_setting(
            conn,
            "last_params",
            json.dumps(analysis["params"], ensure_ascii=False),
        )

        db.log_audit(
            conn,
            actor,
            "optimize_run",
            "analysis",
            "",
            f"alerts={n}; rows={len(rows)}",
        )

        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return {**analysis, "alerts_saved": n}


def group_order_suggestions(analysis: dict) -> list[dict]:
    """발주가 필요한 상품을 공급사별로 묶고 수량과 금액을 집계한다."""
    groups = {}

    for row in analysis["rows"]:
        if not row["needs_order"]:
            continue

        # 공급사가 지정되지 않은 상품도 별도 그룹으로 표시한다.
        supplier_id = row.get("supplier_id") or None
        group_key = supplier_id or 0

        if group_key not in groups:
            groups[group_key] = {
                "supplier_id": supplier_id,
                "supplier_name": (
                    (row.get("supplier_name") or "") if supplier_id else ""
                ),
                "lead_time_days": int(row["lead_time_days"]),
                "item_count": 0,
                "total_qty": 0,
                "total_cost": 0.0,
                "items": [],
            }

        group = groups[group_key]
        group["items"].append(row)
        group["item_count"] += 1
        group["total_qty"] += int(row["suggested_qty"])
        group["total_cost"] += row["suggested_cost"]

    for group in groups.values():
        group["total_cost"] = round(group["total_cost"], 2)

        # 공급사 내부에서는 예상 품절일이 빠른 상품을 먼저 표시한다.
        group["items"].sort(
            key=lambda row: (
                row["stockout_day"] if row["stockout_day"] is not None else 9999,
                row["sku_code"],
            )
        )

    return sorted(groups.values(), key=lambda group: group["supplier_name"])


def create_draft_pos(
    conn,
    params: dict | None = None,
    supplier_id: int | None = None,
    end_date: str | None = None,
    actor: str = "system",
) -> list[dict]:
    """발주 제안을 공급사별 발주서 초안으로 생성하고 감사 로그를 기록한다."""
    order_date = end_date or db.today_kst()
    analysis = build_analysis(conn, params, order_date)
    groups = group_order_suggestions(analysis)
    purchase_orders = []

    try:
        for group in groups:
            # 공급사 미지정 상품은 발주서의 필수 외래 키를 충족하지 못한다.
            if group["supplier_id"] is None:
                continue

            if supplier_id is not None and group["supplier_id"] != supplier_id:
                continue

            items = [
                {
                    "sku_id": row["sku_id"],
                    "qty": row["suggested_qty"],
                    "unit_cost": row["unit_cost"],
                    "reason": f"{row['risk']}: {row['reason']}",
                    "stockout_days": row["stockout_day"],
                }
                for row in group["items"]
            ]

            expected_date = db.add_days(order_date, group["lead_time_days"])

            po = db.create_purchase_order(
                conn,
                group["supplier_id"],
                items,
                order_date=order_date,
                expected_date=expected_date,
                note="StockPilot 자동 생성 발주 초안",
            )

            db.log_audit(
                conn,
                actor,
                "po_generate",
                "purchase_order",
                po["po_number"],
                f"items={len(po['items'])}; cost={po['total_cost']}",
            )

            purchase_orders.append(po)

        conn.commit()
    except Exception:
        conn.rollback()
        raise

    return purchase_orders


def saved_params(conn) -> dict:
    """마지막으로 저장한 최적화 파라미터를 복원하고 유효 범위를 재검증한다."""
    value = db.get_setting(conn, "last_params")

    if not value:
        return normalize_params(None)

    try:
        params = json.loads(value)
    except (TypeError, ValueError, RecursionError):
        params = {}

    return normalize_params(params)
