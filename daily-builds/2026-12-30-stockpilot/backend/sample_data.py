"""StockPilot의 결정론적 재고·판매 시드 데이터와 CSV 업로드 예제를 생성한다."""

from __future__ import annotations

import math
import random
from datetime import date, timedelta

try:
    from . import db
except ImportError:
    import db


# 채널 코드, 채널명, 판매 수수료율
_CHANNELS = (
    ("SMARTSTORE", "스마트스토어", 0.05),
    ("COUPANG", "쿠팡", 0.10),
    ("DIRECT", "자사몰", 0.0),
)

# 창고 코드는 저장소의 자동 생성 규칙을 따른다.
_WAREHOUSES = ("중앙물류센터", "부산제2창고")

# 공급사명, 담당 부서, 리드타임, 리드타임 표준편차, 최소 발주량,
# 발주 배수, 기준 매입단가, 결제 조건
_SUPPLIERS = (
    ("온결누리유통", "영업팀", 7, 1.0, 10, 10, 8500, "월말 결제"),
    ("다솔찬물류", "공급관리팀", 10, 2.0, 50, 10, 4200, "30일"),
    ("모아뜰팩토리", "영업팀", 14, 2.0, 100, 50, 1500, "선불"),
    ("푸른결상회", "구매팀", 21, 3.0, 20, 5, 18500, "월말 결제"),
    ("라온숲트레이딩", "영업팀", 28, 4.0, 1, 1, 60000, "30일"),
    ("해온담컴퍼니", "공급관리팀", 35, 5.0, 30, 15, 27000, "45일"),
)

# 카테고리별 가상 브랜드와 상품명, 기준 매입단가.
# 앞의 네 카테고리에 8개씩, 나머지 네 카테고리에 7개씩 배정한다.
_CATALOG = (
    (
        "가전",
        "루온결",
        (
            ("저소음 탁상용 선풍기", 14500),
            ("충전식 무선 가습기", 18200),
            ("접이식 독서등", 9800),
            ("휴대용 보조배터리 10000", 16500),
            ("무선 핸디 청소기", 32500),
            ("디지털 온습도계", 7200),
            ("멀티 충전 어댑터", 12800),
            ("소형 전기포트 1리터", 21500),
        ),
    ),
    (
        "생활용품",
        "소담결",
        (
            ("극세사 주방 행주 5매", 3200),
            ("뚜껑형 수납 바구니", 5800),
            ("실리콘 냄비 받침 2개", 2600),
            ("욕실 미끄럼 방지 매트", 7500),
            ("다용도 접착 고리 10개", 1800),
            ("칸막이 서랍 정리함", 4300),
            ("대나무 손잡이 청소솔", 3500),
            ("밀폐 보관 용기 3종", 8200),
        ),
    ),
    (
        "패션잡화",
        "미엘담",
        (
            ("무지 데일리 양말 5켤레", 4100),
            ("경량 방수 크로스백", 12800),
            ("코튼 베이직 볼캡", 6800),
            ("폴딩 장우산", 8400),
            ("가죽 카드 지갑", 11500),
            ("니트 손목 장갑", 5200),
            ("캔버스 미니 토트백", 9600),
            ("스트라이프 헤어밴드", 2200),
        ),
    ),
    (
        "식품",
        "담솔찬",
        (
            ("볶은 현미차 30포", 3800),
            ("하루 견과 혼합 20봉", 11500),
            ("통밀 곡물 과자 6봉", 4600),
            ("저당 오트 그래놀라 400그램", 6300),
            ("건조 사과칩 5봉", 5500),
            ("고구마 말랭이 10봉", 7800),
            ("국산 보리차 40포", 2900),
            ("무가당 땅콩버터 300그램", 5900),
        ),
    ),
    (
        "뷰티",
        "온아림",
        (
            ("약산성 클렌징 폼", 4800),
            ("무향 보습 핸드크림", 3200),
            ("수분 진정 토너", 6900),
            ("데일리 선크림", 7200),
            ("저자극 화장솜 100매", 1800),
            ("보습 시트 팩 10매", 5400),
            ("식물성 바디워시", 8100),
        ),
    ),
    (
        "반려동물",
        "포근별",
        (
            ("반려견 산책용 리드줄", 6200),
            ("고양이 깃털 낚싯대", 2400),
            ("실리콘 사료 매트", 4500),
            ("반려동물 빗질 장갑", 3400),
            ("접이식 휴대 물그릇", 2800),
            ("고양이 원형 스크래처", 8700),
            ("반려견 노즈워크 매트", 12500),
        ),
    ),
    (
        "문구",
        "글온새",
        (
            ("도트 노트 3권", 3600),
            ("저점도 검정 펜 5자루", 2500),
            ("투명 인덱스 6색", 1500),
            ("주간 계획표 50매", 2100),
            ("모눈 메모지 4권", 1800),
            ("지퍼형 펜 파우치", 4200),
            ("접이식 책상 정리대", 7600),
        ),
    ),
    (
        "캠핑",
        "숲마루",
        (
            ("접이식 경량 캠핑 의자", 18500),
            ("스테인리스 머그컵 2개", 8500),
            ("방수 피크닉 매트", 12800),
            ("휴대용 조리도구 세트", 16200),
            ("알루미늄 미니 테이블", 27500),
            ("충전식 캠핑 랜턴", 19800),
            ("다용도 캠핑 수납 가방", 14200),
        ),
    ),
)

# 상품 인덱스는 0부터 시작한다.
# 리드타임이 짧은 공급사 상품을 과잉재고 시나리오에 배정한다.
_CRITICAL = frozenset((0, 1, 2, 3))
_HIGH = frozenset((4, 5, 9, 10, 11))
_OVERSTOCK = frozenset((6, 12, 18, 24, 30, 36))
_ON_ORDER = frozenset((2, 3, 7, 13, 17, 22, 27, 32, 37, 50))
_SPLIT = frozenset((4, 6, 8, 12, 16, 18, 24, 30, 36, 52))
_SPECIAL = frozenset(range(55, 60))


def _create_suppliers(conn) -> list[dict]:
    """연락처에 개인정보를 넣지 않고 공급사 여섯 곳을 등록한다."""
    suppliers = []
    for index, values in enumerate(_SUPPLIERS, start=1):
        name, department, lead, sd, moq, multiple, cost, terms = values
        supplier = db.create_supplier(
            conn,
            {
                "code": f"SUP-{index:03d}",
                "name": name,
                "contact_name": department,
                "email": "",
                "phone": "",
                "lead_time_days": lead,
                "lead_time_sd": sd,
                "min_order_qty": moq,
                "order_multiple": multiple,
                "unit_cost": float(cost),
                "payment_terms": terms,
                "active": 1,
            },
        )
        suppliers.append(supplier)
    return suppliers


def _create_skus(
    conn,
    rng: random.Random,
    channels: list[dict],
    suppliers: list[dict],
) -> list[dict]:
    """카테고리별 상품에 판매 채널과 공급 조건을 배정한다."""
    skus = []
    for category, brand, products in _CATALOG:
        for product_name, base_cost in products:
            index = len(skus)
            supplier = suppliers[index % len(suppliers)]
            channel = rng.choices(channels, weights=(60, 30, 10), k=1)[0]

            unit_cost = max(100, round(base_cost * rng.uniform(0.90, 1.10), -2))
            margin = rng.uniform(1.30, 2.75)
            unit_price = round(unit_cost * margin, -2)

            # 백 원 단위 반올림 이후에도 지정한 마진 범위를 유지한다.
            lower_price = math.ceil(unit_cost * 1.25 / 100) * 100
            upper_price = math.floor(unit_cost * 2.80 / 100) * 100
            unit_price = min(upper_price, max(lower_price, unit_price))

            shelf_life_days = (
                rng.randint(180, 540) if category in ("식품", "뷰티") else 0
            )
            moq = supplier["min_order_qty"] * rng.choice((1, 1, 1, 2, 3))
            sku = db.create_sku(
                conn,
                {
                    "sku_code": f"SP-{index + 1:04d}",
                    "name": f"{brand} {product_name}",
                    "category": category,
                    "brand": brand,
                    "channel_id": channel["id"],
                    "supplier_id": supplier["id"],
                    "unit_cost": float(unit_cost),
                    "unit_price": float(unit_price),
                    "moq": moq,
                    "pack_size": supplier["order_multiple"],
                    "shelf_life_days": shelf_life_days,
                    "active": 1,
                },
            )
            skus.append(sku)
    return skus


def _demand_series(
    index: int,
    dates: list[date],
    rng: random.Random,
) -> list[int]:
    """상품별 수요 패턴을 적용해 최근 90일의 일별 총판매량을 생성한다."""
    if index < 8:
        # 안정 고회전 8개
        base = rng.uniform(8.0, 23.0)
    elif index < 14:
        # 선형 성장 6개
        base = rng.uniform(4.0, 8.0)
        growth = rng.uniform(1.5, 2.2)
    elif index < 22:
        # 금요일부터 판매량이 증가하는 주말 시즌성 8개
        base = rng.uniform(2.5, 5.0)
    elif index < 34:
        # 중간 회전 12개
        base = rng.uniform(3.0, 8.0)
    elif index < 39:
        # 완만한 감소 5개
        base = rng.uniform(5.0, 9.0)
    elif index < 49:
        # 간헐 수요 10개
        base = 0.0
        zero_probability = rng.uniform(0.60, 0.75)
    elif index < 55:
        # 저회전 안정 6개
        base = rng.uniform(0.5, 2.0)
    else:
        # 신상품 5개는 출시 이전의 판매 이력을 생성하지 않는다.
        base = rng.uniform(1.5, 4.0)
        history_days = rng.randint(8, 12)

    quantities = []
    for offset, current in enumerate(dates):
        progress = offset / max(1, len(dates) - 1)
        weekend = current.weekday() >= 5

        if index < 8:
            mean = base * (1.20 if weekend else 1.0)
            qty = round(rng.gauss(mean, mean * 0.10))
        elif index < 14:
            mean = base * (1.0 + (growth - 1.0) * progress)
            mean *= 1.15 if weekend else 1.0
            qty = round(rng.gauss(mean, mean * 0.14))
        elif index < 22:
            mean = base * (2.0 if current.weekday() >= 4 else 1.0)
            qty = round(rng.gauss(mean, mean * 0.42))
        elif index < 34:
            mean = base * (1.15 if weekend else 1.0)
            noise = 0.25 + 0.08 * (index % 5)
            qty = round(rng.gauss(mean, mean * noise))
        elif index < 39:
            mean = base * (1.0 - 0.40 * progress)
            mean *= 1.20 if weekend else 1.0
            qty = round(rng.gauss(mean, mean * 0.52))
        elif index < 49:
            qty = 0 if rng.random() < zero_probability else rng.randint(2, 12)
        elif index < 55:
            # 확률적 반올림으로 소수점 단위의 일평균 수요를 유지한다.
            mean = base * (1.10 if weekend else 1.0)
            qty = math.floor(mean + rng.random())
        elif offset < len(dates) - history_days:
            qty = 0
        else:
            mean = base * (1.15 if weekend else 1.0)
            qty = max(1, round(rng.gauss(mean, mean * 0.30)))

        quantities.append(max(0, qty))

    return quantities


def _store_sales(
    conn,
    sku: dict,
    channels: list[dict],
    dates: list[date],
    quantities: list[int],
    rng: random.Random,
) -> int:
    """일별 총판매량을 보존하면서 채널별 판매 비중에 잡음을 적용한다."""
    sales_rows = 0
    for current, total in zip(dates, quantities):
        if total <= 0:
            continue

        # 판매 단위별 채널 추첨으로 소량 판매도 특정 채널에 고정되지 않게 한다.
        counts = [0, 0, 0]
        for _ in range(total):
            draw = rng.random()
            channel_index = 0 if draw < 0.60 else 1 if draw < 0.90 else 2
            counts[channel_index] += 1

        sale_date = current.isoformat()
        for channel, qty in zip(channels, counts):
            if qty <= 0:
                continue
            revenue = round(qty * sku["unit_price"] * rng.uniform(0.92, 1.0), 0)
            db.upsert_daily_sales(
                conn, sku["id"], channel["id"], sale_date, qty, revenue
            )
            sales_rows += 1

    return sales_rows


def _inventory_plan(
    index: int,
    quantities: list[int],
    lead_time: int,
    metrics: dict,
    rng: random.Random,
) -> tuple[int, int]:
    """최근 판매량을 기준으로 위험·경계·과잉·정상 재고를 구성한다."""
    d28 = sum(quantities[-28:]) / 28
    if d28 <= 0:
        d28 = sum(quantities[-7:]) / 7
    if d28 <= 0:
        d28 = 1.0

    forecast = metrics["forecast"]
    avg_daily = metrics["avg_daily"]
    reorder_point = metrics["reorder_point"]
    predicted_total = sum(forecast)

    if index in _CRITICAL:
        # 두 상품은 재고가 없고 나머지는 입고예정량을 포함해도 부족하다.
        if index < 2:
            return 0, 0
        cover_days = lead_time * rng.uniform(0.30, 0.45)
        on_hand = math.ceil(d28 * cover_days)
        on_order = max(1, math.ceil(d28 * rng.uniform(0.5, 1.0)))
        lead_demand = sum(forecast[:lead_time])
        if lead_demand > 1:
            on_hand = min(on_hand, max(0, math.ceil(lead_demand) - on_order - 1))
        return on_hand, on_order

    if index in _HIGH:
        # 장기 리드타임 상품은 예측기간 내 즉시 품절되지 않되 재주문점 이하로 둔다.
        cover_days = lead_time * rng.uniform(0.80, 1.0)
        position = math.ceil(d28 * cover_days)
        position = min(reorder_point, max(position, math.ceil(predicted_total)))
        return max(1, position), 0

    if index in _OVERSTOCK:
        cover_days = rng.randint(95, 150)
        position = math.ceil(d28 * cover_days)
        position = max(
            position,
            math.ceil(avg_daily * 95),
            math.ceil(predicted_total),
            reorder_point + 1,
        )
        return position, 0

    cover_days = lead_time + rng.randint(15, 35)
    position = math.ceil(d28 * cover_days)

    # 간헐 수요와 신상품은 최근 실측평균과 예측평균 차이가 클 수 있다.
    # 재주문점과 기본 목표 재고일수를 함께 고려해 정상 시나리오를 보정한다.
    minimum = max(1, reorder_point + 1, math.ceil(predicted_total))
    position = max(minimum, position)
    if avg_daily > 0:
        maximum = math.floor(avg_daily * 58)
        if maximum >= minimum:
            position = min(position, maximum)

    on_order = 0
    if index in _ON_ORDER:
        on_order = min(position, max(1, math.ceil(d28 * rng.randint(2, 5))))

    return position - on_order, on_order


def _store_inventory(
    conn,
    skus: list[dict],
    warehouses: list[dict],
    suppliers: list[dict],
    histories: list[list[int]],
    today: str,
    rng: random.Random,
) -> int:
    """판매 이력으로 기준 수요를 계산하고 창고별 최신 스냅샷을 저장한다."""
    # 순환 참조를 피하고 실제 최적화 기준과 시드의 시나리오를 일치시킨다.
    try:
        from . import optimizer
    except ImportError:
        import optimizer

    snapshots = 0
    params = optimizer.normalize_params(None)

    for index, (sku, quantities) in enumerate(zip(skus, histories)):
        supplier = suppliers[index % len(suppliers)]
        metrics = optimizer.compute_sku_metrics(
            sku, quantities, 0, 0, params, end_date=today
        )
        on_hand, on_order = _inventory_plan(
            index, quantities, supplier["lead_time_days"], metrics, rng
        )

        if index in _SPLIT:
            # 두 창고의 수량 합계가 상품별 현재고와 정확히 일치하도록 분할한다.
            busan_qty = round(on_hand * rng.uniform(0.20, 0.30))
            if on_hand >= 2:
                busan_qty = max(1, min(on_hand - 1, busan_qty))
            db.upsert_inventory_snapshot(
                conn, sku["id"], warehouses[1]["id"], today, busan_qty, 0, 0
            )
            snapshots += 1
            on_hand -= busan_qty

        db.upsert_inventory_snapshot(
            conn, sku["id"], warehouses[0]["id"], today, on_hand, on_order, 0
        )
        snapshots += 1

    return snapshots


def seed_sample_data(
    conn,
    today: str | None = None,
    seed: int = 20261230,
    force: bool = False,
) -> dict:
    """판매·재고·공급사 예제 데이터를 한 트랜잭션으로 생성한다."""
    today = today or db.today_kst()
    if not force and db.count_rows(conn, "skus") > 0:
        return {"seeded": False, "reason": "already_seeded"}

    rng = random.Random(seed)
    end_date = date.fromisoformat(today)
    dates = [end_date - timedelta(days=i) for i in range(89, -1, -1)]

    try:
        if not conn.in_transaction:
            conn.execute("BEGIN IMMEDIATE")

        if force:
            db.reset_all_data(conn)

        channels = [
            db.create_channel(
                conn,
                {"code": code, "name": name, "commission_rate": rate},
            )
            for code, name, rate in _CHANNELS
        ]
        warehouses = [
            db.get_or_create_warehouse(conn, name) for name in _WAREHOUSES
        ]
        suppliers = _create_suppliers(conn)
        skus = _create_skus(conn, rng, channels, suppliers)

        histories = []
        sales_rows = 0
        for index, sku in enumerate(skus):
            quantities = _demand_series(index, dates, rng)
            histories.append(quantities)
            sales_rows += _store_sales(
                conn, sku, channels, dates, quantities, rng
            )

        snapshots = _store_inventory(
            conn, skus, warehouses, suppliers, histories, today, rng
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise

    # 저장 완료 후 실제 분석 결과로 위험 등급별 상품 수를 집계한다.
    try:
        from . import optimizer
    except ImportError:
        import optimizer

    if today == db.today_kst():
        opt = optimizer.build_analysis(conn)
    else:
        opt = optimizer.build_analysis(conn, end_date=today)

    critical = sum(1 for row in opt["rows"] if row["risk"] == "CRITICAL")
    high = sum(1 for row in opt["rows"] if row["risk"] == "HIGH")
    overstock = sum(1 for row in opt["rows"] if row["risk"] == "OVERSTOCK")

    return {
        "seeded": True,
        "today": today,
        "channels": len(channels),
        "warehouses": len(warehouses),
        "suppliers": len(suppliers),
        "skus": len(skus),
        "sales_rows": sales_rows,
        "snapshots": snapshots,
        "critical": critical,
        "high": high,
        "overstock": overstock,
    }


def sample_sales_csv_bytes() -> bytes:
    """시드와 독립적인 판매 업로드 예제 20행을 UTF-8 BOM 형식으로 반환한다."""
    rows = (
        "상품코드,판매일,채널,수량,매출액,상품명",
        "SP-9001,2026-12-15,스마트스토어,5,74500,소담결 접이식 수납함",
        "SP-9002,2026-12-16,쿠팡,3,38700,담솔찬 통곡물 시리얼",
        "SP-9003,2026-12-17,자사몰,2,37800,루온결 충전식 독서등",
        "SP-9004,2026-12-18,스마트스토어,6,35400,글온새 무지 노트 세트",
        "SP-9005,2026-12-19,쿠팡,4,35600,온아림 보습 크림",
        "SP-9006,2026-12-20,스마트스토어,3,44700,포근별 산책용 가방",
        "SP-9007,2026-12-21,자사몰,2,39800,미엘담 방수 파우치",
        "SP-9008,2026-12-22,쿠팡,5,49500,숲마루 캠핑 식기 세트",
        "SP-9009,2026-12-23,스마트스토어,8,39200,소담결 다용도 세척솔",
        "SP-9010,2026-12-24,쿠팡,3,35700,담솔찬 혼합 견과 세트",
        "SP-9011,2026-12-25,스마트스토어,2,55800,루온결 미니 가습기",
        "SP-9012,2026-12-26,자사몰,4,27600,글온새 주간 기록 노트",
        "SP-9001,2026-12-26,쿠팡,3,44700,소담결 접이식 수납함",
        "SP-9002,2026-12-27,스마트스토어,7,90300,담솔찬 통곡물 시리얼",
        "SP-9003,2026-12-27,쿠팡,4,75600,루온결 충전식 독서등",
        "SP-9004,2026-12-28,자사몰,5,29500,글온새 무지 노트 세트",
        "SP-9005,2026-12-28,스마트스토어,6,53400,온아림 보습 크림",
        "SP-9006,2026-12-29,쿠팡,2,29800,포근별 산책용 가방",
        "SP-9007,2026-12-29,스마트스토어,3,59700,미엘담 방수 파우치",
        "SP-9008,2026-12-29,스마트스토어,8,79200,숲마루 캠핑 식기 세트",
    )
    return ("\ufeff" + "\r\n".join(rows) + "\r\n").encode("utf-8")


def sample_inventory_csv_bytes() -> bytes:
    """판매 예제와 상품코드가 일치하는 재고 업로드 예제 12행을 반환한다."""
    rows = (
        "상품코드,창고,재고수량,입고예정,기준일",
        "SP-9001,중앙물류센터,45,20,2026-12-29",
        "SP-9002,중앙물류센터,18,30,2026-12-29",
        "SP-9003,부산제2창고,12,0,2026-12-29",
        "SP-9004,중앙물류센터,120,50,2026-12-29",
        "SP-9005,중앙물류센터,36,0,2026-12-29",
        "SP-9006,부산제2창고,8,15,2026-12-29",
        "SP-9007,중앙물류센터,24,0,2026-12-30",
        "SP-9008,중앙물류센터,65,20,2026-12-30",
        "SP-9009,부산제2창고,150,0,2026-12-30",
        "SP-9010,중앙물류센터,0,40,2026-12-30",
        "SP-9011,중앙물류센터,14,10,2026-12-30",
        "SP-9012,부산제2창고,52,0,2026-12-30",
    )
    return ("\ufeff" + "\r\n".join(rows) + "\r\n").encode("utf-8")
