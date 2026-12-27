"""SiteLedger v1.0.0 물량 산출(BOM)·단가·일위대가 계산 모듈.

순수 함수만 제공한다. DB/IO/네트워크 접근 없음.
모든 금액·수량 계산은 Decimal(str(x)) 변환 후 수행해 float 누적 오차를 방지한다.
"""

from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP, InvalidOperation
from typing import Any

__all__ = [
    "round_half_up",
    "to_int_half_up",
    "ceil_places",
    "STANDARD_TRADES",
    "TRADE_EXTRA",
    "normalize_trade",
    "COUNT_UNITS",
    "calc_net_qty",
    "calc_order_qty",
    "validate_bom_item",
    "compute_bom_item",
    "compute_unit_price",
    "validate_unit_price",
    "summarize_bom",
    "project_rollup",
    "simulate_waste",
]

_MAX = Decimal("1000000000")  # 1e9 상한
_CALC_TYPES = {"area", "length", "volume", "count", "manual"}

STANDARD_TRADES: list[dict] = [
    {"code": "DEM", "name": "철거·가설", "units": ["식", "m²"]},
    {"code": "CAR", "name": "목공사", "units": ["m²", "m"]},
    {"code": "TIL", "name": "타일공사", "units": ["m²"]},
    {"code": "PNT", "name": "도장공사", "units": ["m²"]},
    {"code": "FLR", "name": "바닥공사", "units": ["m²"]},
    {"code": "ELE", "name": "전기공사", "units": ["개소", "m"]},
    {"code": "PLB", "name": "설비(수도·위생)공사", "units": ["개소", "m"]},
    {"code": "HVA", "name": "냉난방공사", "units": ["대", "식"]},
    {"code": "WIN", "name": "창호·유리공사", "units": ["개", "m²"]},
    {"code": "MET", "name": "금속공사", "units": ["m", "kg"]},
    {"code": "FUR", "name": "가구·목공", "units": ["set", "개"]},
    {"code": "WPF", "name": "방수공사", "units": ["m²"]},
    {"code": "MAS", "name": "조적·미장공사", "units": ["m²", "m³"]},
    {"code": "FIR", "name": "소방·정보통신", "units": ["개소", "식"]},
    {"code": "CLN", "name": "청소·준공정리", "units": ["식", "m²"]},
]

TRADE_EXTRA = "ETC"

COUNT_UNITS: set[str] = {"개", "EA", "ea", "개소", "set", "식", "대", "인"}


def _dec(value: Any) -> Decimal:
    """값을 Decimal(str(value))로 정확히 변환한다. None은 0으로 본다."""
    if value is None:
        return Decimal("0")
    if isinstance(value, Decimal):
        return value
    if isinstance(value, bool):
        raise ValueError("숫자가 아닌 값입니다.")
    try:
        return Decimal(str(value).strip().replace(",", ""))
    except (InvalidOperation, ValueError, AttributeError) as exc:
        raise ValueError(f"숫자로 변환할 수 없습니다: {value!r}") from exc


def _quantum(places: int) -> Decimal:
    """소수 places자리 quantize 단위를 반환한다."""
    return Decimal("1").scaleb(-places)


def round_half_up(value: Any, places: int = 0) -> Decimal:
    """HALF_UP 반올림. 음수는 절대값 기준 반올림 후 부호를 재적용한다.

    예: round_half_up(-1234.5) == Decimal("-1235")
    """
    d = _dec(value)
    q = _quantum(places)
    if d < 0:
        return -((-d).quantize(q, rounding=ROUND_HALF_UP))
    return d.quantize(q, rounding=ROUND_HALF_UP)


def to_int_half_up(value: Any) -> int:
    """원 단위 정수 HALF_UP 반올림."""
    return int(round_half_up(value, 0))


def ceil_places(value: Any, places: int) -> Decimal:
    """소수 places자리 올림(ROUND_CEILING). 음수도 수학적 천장 방향으로 올린다."""
    return _dec(value).quantize(_quantum(places), rounding=ROUND_CEILING)


def normalize_trade(trade: str) -> str:
    """공종을 표준 코드로 정규화한다.

    표준 코드(대소문자 무관) 또는 표준 명칭과 일치하면 코드를 반환하고,
    미매칭 시 원본 명칭을 그대로 유지한다(ETC 분류·원본 보존은 호출부 몫).
    """
    if trade is None:
        return ""
    text = str(trade).strip()
    if not text:
        return text
    upper = text.upper()
    for entry in STANDARD_TRADES:
        if upper == entry["code"] or text == entry["name"]:
            return entry["code"]
    if upper == TRADE_EXTRA:
        return TRADE_EXTRA
    return text


def _is_count_unit(unit: str) -> bool:
    """단위가 개수형(정수 올림 대상)인지 판정한다. 영문 단위는 대소문자 무관."""
    if unit is None:
        return False
    text = str(unit).strip()
    if text in COUNT_UNITS:
        return True
    return text.lower() in {u.lower() for u in COUNT_UNITS}


def calc_net_qty(
    calc_type: str,
    length_mm: Any = 0,
    width_mm: Any = 0,
    height_mm: Any = 0,
    count: Any = 1,
    manual_qty: Any = 0,
) -> Decimal:
    """산출식 유형별 순물량(net_qty)을 소수 3자리 HALF_UP으로 계산한다.

    area: length_mm×width_mm/1,000,000×count (m²)
    length: length_mm/1,000×count (m)
    volume: length_mm×width_mm×height_mm/1,000,000,000×count (m³)
    count: count / manual: manual_qty
    미지원 calc_type은 ValueError.
    """
    ct = str(calc_type).strip().lower() if calc_type is not None else ""
    if ct not in _CALC_TYPES:
        raise ValueError(f"지원하지 않는 산출식 유형입니다: {calc_type!r}")
    length = _dec(length_mm)
    width = _dec(width_mm)
    height = _dec(height_mm)
    cnt = _dec(count)
    if ct == "area":
        net = length * width / Decimal("1000000") * cnt
    elif ct == "length":
        net = length / Decimal("1000") * cnt
    elif ct == "volume":
        net = length * width * height / Decimal("1000000000") * cnt
    elif ct == "count":
        net = cnt
    else:  # manual
        net = _dec(manual_qty)
    return round_half_up(net, 3)


def calc_order_qty(net_qty: Any, waste_rate: Any, unit: str) -> Decimal:
    """발주량 = net_qty × (1 + waste_rate). 개수형 단위는 정수, 그 외는 소수 3자리 올림.

    waste_rate가 0~1 범위를 벗어나면 ValueError.
    """
    waste = _dec(waste_rate)
    if waste < 0 or waste > 1:
        raise ValueError("할증률(waste_rate)은 0 이상 1 이하여야 합니다.")
    raw = _dec(net_qty) * (Decimal("1") + waste)
    if _is_count_unit(unit):
        return ceil_places(raw, 0)
    return ceil_places(raw, 3)


def _num_or_none(value: Any) -> Decimal | None:
    """숫자 변환을 시도하고 실패 시 None을 반환한다(검증용)."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    try:
        return _dec(value)
    except ValueError:
        return None


def validate_bom_item(item: dict) -> list[str]:
    """BOM 항목 검증 위반 메시지 목록(한국어)을 반환한다. 빈 리스트면 유효."""
    errors: list[str] = []
    if not isinstance(item, dict):
        return ["항목은 dict여야 합니다."]

    name = str(item.get("name") or "").strip()
    code = str(item.get("code") or "").strip()
    if not name and not code:
        errors.append("품명(name) 또는 품목코드(code)가 필요합니다.")

    unit = str(item.get("unit") or "").strip()
    if not unit:
        errors.append("단위(unit)가 필요합니다.")

    calc_type = str(item.get("calc_type") or "").strip().lower()
    if not calc_type:
        errors.append("산출식(calc_type)이 필요합니다.")
    elif calc_type not in _CALC_TYPES:
        errors.append(f"지원하지 않는 산출식 유형입니다: {item.get('calc_type')!r}")

    # 치수·수량: 해당 유형에서 필수인 것만 >0 검증, 사용하지 않는 치수는 무시
    dims = {
        "length_mm": _num_or_none(item.get("length_mm")),
        "width_mm": _num_or_none(item.get("width_mm")),
        "height_mm": _num_or_none(item.get("height_mm")),
    }
    required_dims = {
        "area": ("length_mm", "width_mm"),
        "length": ("length_mm",),
        "volume": ("length_mm", "width_mm", "height_mm"),
    }.get(calc_type, ())
    labels = {"length_mm": "가로(length_mm)", "width_mm": "세로(width_mm)", "height_mm": "높이(height_mm)"}
    for field in required_dims:
        value = dims[field]
        if value is None:
            errors.append(f"{labels[field]}가 필요합니다.")
        elif value <= 0:
            errors.append(f"{labels[field]}는 0보다 커야 합니다.")
        elif value > _MAX:
            errors.append(f"{labels[field]}는 1,000,000,000 이하여야 합니다.")

    if calc_type in ("area", "length", "volume", "count"):
        count = _num_or_none(item.get("count", 1))
        if count is None:
            errors.append("개수(count)가 숫자가 아닙니다.")
        elif count <= 0:
            errors.append("개수(count)는 0보다 커야 합니다.")
        elif count > _MAX:
            errors.append("개수(count)는 1,000,000,000 이하여야 합니다.")

    if calc_type == "manual":
        manual_qty = _num_or_none(item.get("manual_qty"))
        if manual_qty is None:
            errors.append("수동수량(manual_qty)이 필요합니다.")
        elif manual_qty <= 0:
            errors.append("수동수량(manual_qty)는 0보다 커야 합니다.")
        elif manual_qty > _MAX:
            errors.append("수동수량(manual_qty)는 1,000,000,000 이하여야 합니다.")

    waste = _num_or_none(item.get("waste_rate", 0))
    if waste is None:
        errors.append("할증률(waste_rate)이 숫자가 아닙니다.")
    elif waste < 0 or waste > 1:
        errors.append("할증률(waste_rate)은 0 이상 1 이하여야 합니다.")

    unit_price = _num_or_none(item.get("unit_price", 0))
    if unit_price is None:
        errors.append("단가(unit_price)가 숫자가 아닙니다.")
    elif unit_price < 0:
        errors.append("단가(unit_price)는 0 이상이어야 합니다.")
    elif unit_price > _MAX:
        errors.append("단가(unit_price)는 1,000,000,000 이하여야 합니다.")
    elif unit_price != unit_price.to_integral_value():
        errors.append("단가(unit_price)는 정수여야 합니다.")

    # 산출 결과 상한 (기본 검증 통과 시에만 계산)
    if not errors:
        try:
            net = calc_net_qty(
                calc_type,
                length_mm=item.get("length_mm", 0),
                width_mm=item.get("width_mm", 0),
                height_mm=item.get("height_mm", 0),
                count=item.get("count", 1),
                manual_qty=item.get("manual_qty", 0),
            )
            order = calc_order_qty(net, item.get("waste_rate", 0), unit)
            amount = Decimal(to_int_half_up(order * _dec(item.get("unit_price", 0))))
            if net > _MAX:
                errors.append("산출량(net_qty)이 상한 1,000,000,000을 초과합니다.")
            if order > _MAX:
                errors.append("발주량(order_qty)이 상한 1,000,000,000을 초과합니다.")
            if amount > _MAX:
                errors.append("금액(amount)이 상한 1,000,000,000을 초과합니다.")
        except ValueError as exc:
            errors.append(str(exc))

    return errors


def compute_bom_item(item: dict) -> dict:
    """입력 dict를 복사해 net_qty(float), order_qty(float), amount(int), warnings를 계산·추가해 반환한다.

    기존 계산 필드는 덮어쓴다. 검증 실패 시 ValueError("; ".join(errors)).
    unit_price=0이면 경고(무상·별도협의)를 warnings에 담는다.
    """
    errors = validate_bom_item(item)
    if errors:
        raise ValueError("; ".join(errors))

    result = dict(item)
    unit = str(item.get("unit") or "").strip()
    waste = item.get("waste_rate", 0)
    unit_price = int(_dec(item.get("unit_price", 0)))

    net = calc_net_qty(
        str(item.get("calc_type")).strip().lower(),
        length_mm=item.get("length_mm", 0),
        width_mm=item.get("width_mm", 0),
        height_mm=item.get("height_mm", 0),
        count=item.get("count", 1),
        manual_qty=item.get("manual_qty", 0),
    )
    order = calc_order_qty(net, waste, unit)
    amount = to_int_half_up(order * Decimal(unit_price))

    warnings: list[str] = []
    if unit_price == 0:
        warnings.append("단가가 0원입니다. 무상·별도협의 품목인지 확인하세요.")

    result["net_qty"] = float(net)
    result["order_qty"] = float(order)
    result["amount"] = amount
    result["warnings"] = warnings
    return result


_BREAKDOWN_CATEGORIES = {
    "labor": "labor_cost",
    "material": "material_cost",
    "equipment": "equipment_cost",
    "expense": "expense_cost",
}


def validate_unit_price(payload: dict) -> list[str]:
    """일위대가 입력 검증 위반 메시지 목록(한국어)을 반환한다. 빈 리스트면 유효."""
    errors: list[str] = []
    if not isinstance(payload, dict):
        return ["입력은 dict여야 합니다."]

    for field in ("material_cost", "labor_cost", "equipment_cost", "expense_cost"):
        value = _num_or_none(payload.get(field, 0))
        if value is None:
            errors.append(f"{field}가 숫자가 아닙니다.")
        elif value < 0:
            errors.append(f"{field}는 0 이상이어야 합니다.")

    for field, default in (("overhead_rate", "0.06"), ("profit_rate", "0.05")):
        raw = payload.get(field, None)
        value = _num_or_none(default if raw is None else raw)
        if value is None:
            errors.append(f"{field}가 숫자가 아닙니다.")
        elif value < 0 or value > 1:
            errors.append(f"{field}는 0 이상 1 이하여야 합니다.")

    breakdown = payload.get("breakdown") or {}
    if not isinstance(breakdown, dict):
        errors.append("breakdown은 dict여야 합니다.")
        return errors
    for category, lines in breakdown.items():
        if category not in _BREAKDOWN_CATEGORIES:
            errors.append(f"지원하지 않는 breakdown 카테고리입니다: {category!r}")
            continue
        if lines is None:
            continue
        if not isinstance(lines, list):
            errors.append(f"breakdown.{category}는 목록이어야 합니다.")
            continue
        for idx, line in enumerate(lines):
            if not isinstance(line, dict):
                errors.append(f"breakdown.{category}[{idx}]는 dict여야 합니다.")
                continue
            qty = _num_or_none(line.get("qty"))
            if qty is None or qty <= 0:
                errors.append(f"breakdown.{category}[{idx}] 수량(qty)은 0보다 커야 합니다.")
            price = _num_or_none(line.get("unit_price", 0))
            if price is None or price < 0:
                errors.append(f"breakdown.{category}[{idx}] 단가(unit_price)는 0 이상이어야 합니다.")
    return errors


def compute_unit_price(payload: dict) -> dict:
    """일위대가 단가를 계산한다.

    breakdown 카테고리에 라인이 있으면 라인 금액(qty×unit_price, HALF_UP 정수)을
    다시 계산하고 그 합계로 해당 *_cost를 덮어쓴다. 빈 breakdown은 입력 비용을 쓴다.
    일반관리비 = 직접공사비×overhead_rate, 이윤 = (직접공사비+일반관리비)×profit_rate.
    단가는 부가세 별도. 검증 실패 시 ValueError.
    """
    errors = validate_unit_price(payload)
    if errors:
        raise ValueError("; ".join(errors))

    costs = {
        field: to_int_half_up(_dec(payload.get(field, 0)))
        for field in ("material_cost", "labor_cost", "equipment_cost", "expense_cost")
    }

    raw_breakdown = payload.get("breakdown") or {}
    breakdown: dict[str, list[dict]] = {}
    for category, cost_field in _BREAKDOWN_CATEGORIES.items():
        lines = raw_breakdown.get(category) or []
        computed_lines: list[dict] = []
        for line in lines:
            new_line = dict(line)
            new_line["amount"] = to_int_half_up(_dec(line.get("qty")) * _dec(line.get("unit_price", 0)))
            computed_lines.append(new_line)
        breakdown[category] = computed_lines
        if computed_lines:
            costs[cost_field] = sum(line["amount"] for line in computed_lines)

    overhead_rate = _dec(payload.get("overhead_rate", "0.06") if payload.get("overhead_rate") is not None else "0.06")
    profit_rate = _dec(payload.get("profit_rate", "0.05") if payload.get("profit_rate") is not None else "0.05")

    direct_cost = (
        costs["material_cost"]
        + costs["labor_cost"]
        + costs["equipment_cost"]
        + costs["expense_cost"]
    )
    overhead_cost = to_int_half_up(Decimal(direct_cost) * overhead_rate)
    profit_cost = to_int_half_up(Decimal(direct_cost + overhead_cost) * profit_rate)
    unit_price = direct_cost + overhead_cost + profit_cost

    return {
        "material_cost": costs["material_cost"],
        "labor_cost": costs["labor_cost"],
        "equipment_cost": costs["equipment_cost"],
        "expense_cost": costs["expense_cost"],
        "direct_cost": direct_cost,
        "overhead_rate": float(overhead_rate),
        "profit_rate": float(profit_rate),
        "overhead_cost": overhead_cost,
        "profit_cost": profit_cost,
        "unit_price": unit_price,
        "breakdown": breakdown,
    }


def summarize_bom(items: list[dict]) -> dict:
    """BOM 항목들을 공종·구역·단위별로 집계한다.

    소계 내림차순, 동액 시 이름 오름차순. share_pct는 소수 1자리 HALF_UP,
    총액 0이면 0.0. 수량은 동일 단위끼리만 합산한다(by_unit).
    amount/order_qty가 없는 항목은 compute_bom_item으로 계산한다.
    """
    computed: list[dict] = []
    for item in items or []:
        if item.get("amount") is None or item.get("order_qty") is None:
            computed.append(compute_bom_item(item))
        else:
            computed.append(dict(item))

    total_amount = sum(int(_dec(item.get("amount", 0))) for item in computed)

    def share(amount: int) -> float:
        if total_amount == 0:
            return 0.0
        return float(round_half_up(Decimal(amount) / Decimal(total_amount) * Decimal("100"), 1))

    def group(key: str) -> list[dict]:
        buckets: dict[str, dict] = {}
        for item in computed:
            name = str(item.get(key) or "").strip()
            bucket = buckets.setdefault(name, {key: name, "count": 0, "amount": 0})
            bucket["count"] += 1
            bucket["amount"] += int(_dec(item.get("amount", 0)))
        rows = [
            {key: b[key], "count": b["count"], "amount": b["amount"], "share_pct": share(b["amount"])}
            for b in buckets.values()
        ]
        rows.sort(key=lambda r: (-r["amount"], r[key]))
        return rows

    unit_buckets: dict[str, dict] = {}
    for item in computed:
        unit = str(item.get("unit") or "").strip()
        bucket = unit_buckets.setdefault(unit, {"unit": unit, "count": 0, "qty": Decimal("0"), "amount": 0})
        bucket["count"] += 1
        bucket["qty"] += _dec(item.get("order_qty", 0))
        bucket["amount"] += int(_dec(item.get("amount", 0)))
    by_unit = [
        {
            "unit": b["unit"],
            "count": b["count"],
            "qty": float(round_half_up(b["qty"], 3)),
            "amount": b["amount"],
        }
        for b in unit_buckets.values()
    ]
    by_unit.sort(key=lambda r: (-r["amount"], r["unit"]))

    return {
        "total_amount": total_amount,
        "item_count": len(computed),
        "by_trade": group("trade"),
        "by_zone": group("zone"),
        "by_unit": by_unit,
    }


def _rate(project: dict, field: str, default: str) -> Decimal:
    """프로젝트 비율 값을 읽는다. None/누락 시 기본값."""
    raw = project.get(field)
    return _dec(default if raw is None else raw)


def project_rollup(project: dict, bom_items: list[dict]) -> dict:
    """프로젝트 총액 롤업을 계산한다.

    bom_total → 일반관리비 → 이윤 → 예비비 → 공급가액 → 부가세 → 총액 순으로 적용한다.
    contract_amount는 공급가액 기준(부가세 제외). 마진은 이윤 제외 원가 대비로 계산한다.
    비율 기본값: 일반관리비 6%, 이윤 5%, 예비비 3%, 부가세 10%.
    """
    project = project or {}
    bom_total = 0
    for item in bom_items or []:
        if item.get("amount") is None:
            item = compute_bom_item(item)
        bom_total += int(_dec(item.get("amount", 0)))

    overhead_rate = _rate(project, "overhead_rate", "0.06")
    profit_rate = _rate(project, "profit_rate", "0.05")
    contingency_rate = _rate(project, "contingency_rate", "0.03")
    vat_rate = _rate(project, "vat_rate", "0.10")
    contract_amount = to_int_half_up(_dec(project.get("contract_amount", 0)))

    overhead_cost = to_int_half_up(Decimal(bom_total) * overhead_rate)
    profit_cost = to_int_half_up(Decimal(bom_total + overhead_cost) * profit_rate)
    contingency_cost = to_int_half_up(
        Decimal(bom_total + overhead_cost + profit_cost) * contingency_rate
    )
    supply_amount = bom_total + overhead_cost + profit_cost + contingency_cost
    vat = to_int_half_up(Decimal(supply_amount) * vat_rate)
    total_amount = supply_amount + vat

    contract_delta = supply_amount - contract_amount
    if contract_amount == 0:
        contract_delta_pct = 0.0
        margin_rate = 0.0
    else:
        contract_delta_pct = float(
            round_half_up(Decimal(contract_delta) / Decimal(contract_amount) * Decimal("100"), 2)
        )
        margin_rate = float(
            round_half_up(
                Decimal(contract_amount - (bom_total + overhead_cost + contingency_cost))
                / Decimal(contract_amount)
                * Decimal("100"),
                2,
            )
        )
    margin_amount = contract_amount - (bom_total + overhead_cost + contingency_cost)

    return {
        "bom_total": bom_total,
        "overhead_rate": float(overhead_rate),
        "overhead_cost": overhead_cost,
        "profit_rate": float(profit_rate),
        "profit_cost": profit_cost,
        "contingency_rate": float(contingency_rate),
        "contingency_cost": contingency_cost,
        "supply_amount": supply_amount,
        "vat_rate": float(vat_rate),
        "vat": vat,
        "total_amount": total_amount,
        "contract_amount": contract_amount,
        "contract_delta": contract_delta,
        "contract_delta_pct": contract_delta_pct,
        "margin_amount": margin_amount,
        "margin_rate": margin_rate,
    }


def simulate_waste(
    bom_items: list[dict],
    extra_waste: float = 0.0,
    multiplier: float = 1.0,
    trade: str | None = None,
) -> dict:
    """할증률 시뮬레이션. 대상 항목의 sim_waste = clamp(waste_rate×multiplier+extra_waste, 0, 1).

    trade 지정 시 해당 공종(정규화 코드 또는 원본 명칭 일치)만 대상이며,
    비대상 항목은 변화 0으로 전체 합계에 포함된다.
    """
    extra = _dec(extra_waste)
    mult = _dec(multiplier)
    target_trade = normalize_trade(trade) if trade else None

    items_out: list[dict] = []
    current_total = 0
    simulated_total = 0

    for item in bom_items or []:
        computed = item if item.get("amount") is not None and item.get("net_qty") is not None else compute_bom_item(item)
        waste = _dec(computed.get("waste_rate", 0))
        order_qty = _dec(computed.get("order_qty", 0))
        amount = int(_dec(computed.get("amount", 0)))
        item_trade = str(computed.get("trade") or "")

        is_target = target_trade is None or normalize_trade(item_trade) == target_trade or item_trade == trade
        if is_target:
            sim_waste = waste * mult + extra
            if sim_waste > 1:
                sim_waste = Decimal("1")
            elif sim_waste < 0:
                sim_waste = Decimal("0")
            sim_order = calc_order_qty(computed.get("net_qty", 0), sim_waste, str(computed.get("unit") or ""))
            sim_amount = to_int_half_up(sim_order * _dec(computed.get("unit_price", 0)))
        else:
            sim_waste = waste
            sim_order = order_qty
            sim_amount = amount

        current_total += amount
        simulated_total += sim_amount
        items_out.append(
            {
                "id": computed.get("id"),
                "code": computed.get("code"),
                "name": computed.get("name"),
                "trade": computed.get("trade"),
                "waste_rate": float(waste),
                "sim_waste": float(sim_waste),
                "order_qty": float(order_qty),
                "sim_order_qty": float(sim_order),
                "amount": amount,
                "sim_amount": sim_amount,
                "delta": sim_amount - amount,
            }
        )

    delta = simulated_total - current_total
    delta_pct = (
        float(round_half_up(Decimal(delta) / Decimal(current_total) * Decimal("100"), 2))
        if current_total != 0
        else 0.0
    )

    return {
        "extra_waste": float(extra),
        "multiplier": float(mult),
        "trade": trade,
        "current_total": current_total,
        "simulated_total": simulated_total,
        "delta": delta,
        "delta_pct": delta_pct,
        "items": items_out,
    }
