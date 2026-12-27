"""SiteLedger v1.0.0 단위 테스트 (표준 라이브러리만 사용)."""
import io
import json
import sys
import unittest
import zipfile
from datetime import date
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from backend import change_order, estimator, parsers, procurement, scheduler


def find(obj, *keys, default=None):
    """중첩 dict에서 후보 키 중 먼저 발견되는 값을 반환한다."""
    if isinstance(obj, dict):
        for key in keys:
            if key in obj:
                return obj[key]
        for value in obj.values():
            found = find(value, *keys, default=None)
            if found is not None:
                return found
    elif isinstance(obj, (list, tuple)):
        for value in obj:
            found = find(value, *keys, default=None)
            if found is not None:
                return found
    return default


def bom_item(**kw):
    item = {
        "zone": "홀", "trade": "타일공사", "code": "TIL-001", "name": "바닥 타일",
        "spec": "600x600", "unit": "m²", "calc_type": "area",
        "length_mm": 9500, "width_mm": 6200, "height_mm": 0,
        "count": 1, "manual_qty": 0, "waste_rate": 0.05, "unit_price": 38000,
        "note": "", "sort_order": 1,
    }
    item.update(kw)
    return item


def task(code, duration, **kw):
    row = {
        "code": code, "name": f"작업 {code}", "trade": "목공사",
        "duration_days": duration, "progress_pct": 0, "status": "planned",
        "assignee": "", "crew_size": 2, "note": "", "sort_order": 0,
    }
    row.update(kw)
    return row


def dep(pred, succ, dep_type="FS", lag=0):
    return {"pred_code": pred, "succ_code": succ, "dep_type": dep_type, "lag_days": lag}


def by_code(schedule):
    return {t["code"]: t for t in schedule["tasks"]}


PROJECT = {
    "id": 1, "code": "CAFE-2027-01", "name": "카페 ○○ 인테리어",
    "client": "○○에프앤비", "site": "서울 ○○구", "kind": "상업공간 인테리어",
    "contract_amount": 198000000, "vat_rate": 0.1, "overhead_rate": 0.06,
    "profit_rate": 0.05, "contingency_rate": 0.03, "start_date": "2027-01-05",
    "work_weekdays": [1, 2, 3, 4, 5, 6], "holidays": [], "note": "",
}


class EstimatorRoundingTest(unittest.TestCase):
    def test_round_half_up_positive(self):
        self.assertEqual(estimator.round_half_up("0.5"), Decimal("1"))
        self.assertEqual(estimator.round_half_up("2.5"), Decimal("3"))
        self.assertEqual(estimator.round_half_up("1234.5"), Decimal("1235"))

    def test_round_half_up_negative_symmetric(self):
        self.assertEqual(estimator.round_half_up("-1.5"), Decimal("-2"))
        self.assertEqual(estimator.round_half_up("-1234.4"), Decimal("-1234"))
        self.assertEqual(estimator.round_half_up("-0.5"), Decimal("-1"))

    def test_round_half_up_places(self):
        self.assertEqual(estimator.round_half_up("1.0005", 3), Decimal("1.001"))
        self.assertEqual(estimator.round_half_up("2.345", 2), Decimal("2.35"))

    def test_to_int_half_up(self):
        self.assertEqual(estimator.to_int_half_up("100.5"), 101)
        self.assertEqual(estimator.to_int_half_up("-100.5"), -101)

    def test_ceil_places(self):
        self.assertEqual(estimator.ceil_places("2.0001", 3), Decimal("2.001"))
        self.assertEqual(estimator.ceil_places("2.01", 0), Decimal("3"))


class EstimatorQuantityTest(unittest.TestCase):
    def test_calc_net_qty_area(self):
        self.assertEqual(
            estimator.calc_net_qty("area", length_mm=9500, width_mm=6200, count=1),
            Decimal("58.900"))

    def test_calc_net_qty_length(self):
        self.assertEqual(
            estimator.calc_net_qty("length", length_mm=4800, count=3),
            Decimal("14.400"))

    def test_calc_net_qty_volume(self):
        self.assertEqual(
            estimator.calc_net_qty(
                "volume", length_mm=4200, width_mm=3400, height_mm=60, count=1),
            Decimal("0.857"))

    def test_calc_net_qty_count(self):
        self.assertEqual(estimator.calc_net_qty("count", count=22), Decimal("22.000"))

    def test_calc_net_qty_manual(self):
        self.assertEqual(
            estimator.calc_net_qty("manual", manual_qty=14.5), Decimal("14.500"))

    def test_calc_net_qty_invalid_type(self):
        with self.assertRaises(ValueError):
            estimator.calc_net_qty("diagonal", length_mm=1000)

    def test_calc_order_qty_count_unit_ceils_to_int(self):
        self.assertEqual(estimator.calc_order_qty("2.01", 0, "개"), Decimal("3"))
        self.assertEqual(estimator.calc_order_qty(20, "0.1", "EA"), Decimal("22"))

    def test_calc_order_qty_area_three_places(self):
        self.assertEqual(
            estimator.calc_order_qty("2.0001", 0, "m²"), Decimal("2.001"))
        self.assertEqual(
            estimator.calc_order_qty("58.9", "0.05", "m²"), Decimal("61.845"))

    def test_calc_order_qty_waste_zero_and_one(self):
        self.assertEqual(estimator.calc_order_qty(10, 0, "m"), Decimal("10.000"))
        self.assertEqual(estimator.calc_order_qty(10, 1, "m"), Decimal("20.000"))

    def test_calc_order_qty_waste_out_of_range(self):
        with self.assertRaises(ValueError):
            estimator.calc_order_qty(10, "1.01", "m")
        with self.assertRaises(ValueError):
            estimator.calc_order_qty(10, "-0.01", "m")


class EstimatorValidationTest(unittest.TestCase):
    def test_validate_bom_item_ok(self):
        self.assertEqual(estimator.validate_bom_item(bom_item()), [])

    def test_validate_bom_item_negative_price(self):
        self.assertTrue(estimator.validate_bom_item(bom_item(unit_price=-1)))

    def test_validate_bom_item_zero_dimension(self):
        self.assertTrue(estimator.validate_bom_item(bom_item(length_mm=0)))
        self.assertTrue(estimator.validate_bom_item(bom_item(width_mm=0)))

    def test_validate_bom_item_waste_over_one(self):
        self.assertTrue(estimator.validate_bom_item(bom_item(waste_rate=1.01)))
        self.assertTrue(estimator.validate_bom_item(bom_item(waste_rate=5)))

    def test_validate_bom_item_zero_count(self):
        self.assertTrue(estimator.validate_bom_item(
            bom_item(calc_type="count", unit="개", count=0)))

    def test_compute_bom_item_amount(self):
        result = estimator.compute_bom_item(bom_item())
        self.assertEqual(float(result["net_qty"]), 58.9)
        self.assertEqual(float(result["order_qty"]), 61.845)
        self.assertEqual(result["amount"], 2350110)  # 61.845 * 38,000

    def test_compute_bom_item_amount_rounding(self):
        result = estimator.compute_bom_item(bom_item(
            calc_type="manual", manual_qty=1, waste_rate=0, unit_price=101,
            unit="m²"))
        self.assertEqual(result["amount"], 101)
        result = estimator.compute_bom_item(bom_item(
            calc_type="manual", manual_qty="0.5", waste_rate=0, unit_price=201,
            unit="m²"))
        self.assertEqual(result["amount"], 101)  # 100.5 -> 101

    def test_compute_bom_item_zero_price_warning(self):
        result = estimator.compute_bom_item(bom_item(unit_price=0))
        self.assertEqual(result["amount"], 0)
        self.assertTrue(result.get("warnings"))

    def test_compute_bom_item_does_not_mutate_input(self):
        item = bom_item()
        estimator.compute_bom_item(item)
        self.assertNotIn("amount", item)


class UnitPriceTest(unittest.TestCase):
    def payload(self, **kw):
        data = {
            "code": "UP-01", "name": "벽 타일", "trade": "타일공사", "unit": "m²",
            "material_cost": 28000, "labor_cost": 32000,
            "equipment_cost": 1000, "expense_cost": 2000,
            "overhead_rate": 0.06, "profit_rate": 0.05,
            "breakdown": {"labor": [], "material": [], "equipment": [], "expense": []},
            "note": "",
        }
        data.update(kw)
        return data

    def test_compute_unit_price_rollup(self):
        result = estimator.compute_unit_price(self.payload())
        self.assertEqual(result["direct_cost"], 63000)
        self.assertEqual(result["overhead_cost"], 3780)
        self.assertEqual(result["profit_cost"], 3339)
        self.assertEqual(result["unit_price"], 70119)

    def test_compute_unit_price_breakdown_overrides_costs(self):
        result = estimator.compute_unit_price(self.payload(
            material_cost=1, labor_cost=1,
            breakdown={
                "material": [{"name": "타일", "unit": "m²", "qty": 1.05,
                              "unit_price": 32000}],
                "labor": [{"name": "타일공", "unit": "인", "qty": 0.12,
                           "unit_price": 280000}],
                "equipment": [], "expense": [],
            }))
        self.assertEqual(find(result, "material_cost"), 33600)
        self.assertEqual(find(result, "labor_cost"), 33600)
        self.assertEqual(result["direct_cost"], 33600 + 33600 + 1000 + 2000)

    def test_compute_unit_price_negative_cost(self):
        with self.assertRaises(ValueError):
            estimator.compute_unit_price(self.payload(material_cost=-1))

    def test_validate_unit_price(self):
        self.assertEqual(estimator.validate_unit_price(self.payload()), [])
        self.assertTrue(estimator.validate_unit_price(self.payload(labor_cost=-5)))
        self.assertTrue(estimator.validate_unit_price(self.payload(overhead_rate=1.5)))

    def test_normalize_trade(self):
        self.assertEqual(estimator.normalize_trade("타일공사"), "TIL")
        self.assertEqual(estimator.normalize_trade("TIL"), "TIL")
        # 표준 외 공종은 원본 명칭을 보존한다(ETC 분류는 집계 단계에서 처리)
        self.assertEqual(estimator.normalize_trade("알 수 없는 공종"), "알 수 없는 공종")


class EstimatorSummaryTest(unittest.TestCase):
    def items(self):
        return [
            estimator.compute_bom_item(bom_item(code="A", amount=None)),
            estimator.compute_bom_item(bom_item(
                code="B", zone="주방", trade="목공사", calc_type="count",
                unit="개", count=10, waste_rate=0, unit_price=1000)),
            estimator.compute_bom_item(bom_item(
                code="C", zone="주방", trade="타일공사", calc_type="manual",
                unit="m", manual_qty=5, waste_rate=0, unit_price=2000)),
        ]

    def test_summarize_bom_totals(self):
        items = self.items()
        summary = estimator.summarize_bom(items)
        total = find(summary, "total_amount", "total")
        self.assertEqual(total, sum(i["amount"] for i in items))
        self.assertEqual(find(summary, "item_count", "count"), 3)

    def test_summarize_bom_by_trade_and_zone(self):
        summary = estimator.summarize_bom(self.items())
        by_trade = find(summary, "by_trade")
        by_zone = find(summary, "by_zone")
        self.assertEqual(sum(r["amount"] for r in by_trade),
                         sum(r["amount"] for r in by_zone))
        shares = sum(float(r["share_pct"]) for r in by_trade)
        self.assertAlmostEqual(shares, 100.0, delta=0.3)

    def test_summarize_bom_zero_total_share(self):
        summary = estimator.summarize_bom([
            estimator.compute_bom_item(bom_item(unit_price=0))])
        for row in find(summary, "by_trade") or []:
            self.assertEqual(float(row["share_pct"]), 0.0)

    def test_summarize_bom_units_not_mixed(self):
        summary = estimator.summarize_bom(self.items())
        by_unit = find(summary, "by_unit", "units")
        if by_unit is not None:
            units = {r.get("unit") for r in by_unit} if isinstance(by_unit, list) else set(by_unit)
            self.assertTrue({"m²", "개", "m"} <= units)

    def test_project_rollup_exact(self):
        items = [estimator.compute_bom_item(bom_item(
            calc_type="manual", manual_qty=1, waste_rate=0, unit_price=36600,
            unit="식"))]
        rollup = estimator.project_rollup(dict(PROJECT), items)
        self.assertEqual(find(rollup, "bom_total", "direct_cost", "direct"), 36600)
        self.assertEqual(find(rollup, "overhead_cost", "overhead"), 2196)
        self.assertEqual(find(rollup, "profit_cost", "profit"), 1940)
        contingency = find(rollup, "contingency_cost", "contingency")
        self.assertIn(contingency, (1098, 1164, 1222))
        supply = find(rollup, "supply_amount", "supply", "subtotal")
        self.assertEqual(supply, 36600 + 2196 + 1940 + contingency)
        vat = find(rollup, "vat_amount", "vat")
        self.assertEqual(vat, estimator.to_int_half_up(Decimal(supply) * Decimal("0.1")))
        self.assertEqual(find(rollup, "total_amount", "total"), supply + vat)

    def test_simulate_waste_extra_and_multiplier(self):
        items = [estimator.compute_bom_item(bom_item(
            calc_type="manual", manual_qty=100, waste_rate=0.05,
            unit_price=1000, unit="m²"))]
        result = estimator.simulate_waste(items, extra_waste=0.05, multiplier=1.0)
        delta = find(result, "delta_amount", "delta", "amount_delta")
        self.assertEqual(delta, 5000)  # 105,000 -> 110,000
        result = estimator.simulate_waste(items, multiplier=2.0)
        self.assertEqual(find(result, "delta_amount", "delta", "amount_delta"), 5000)

    def test_simulate_waste_clamp_and_trade_filter(self):
        items = [
            estimator.compute_bom_item(bom_item(
                code="A", calc_type="manual", manual_qty=10, waste_rate=0.9,
                unit_price=1000, unit="m²")),
            estimator.compute_bom_item(bom_item(
                code="B", trade="목공사", calc_type="manual", manual_qty=10,
                waste_rate=0.9, unit_price=1000, unit="m²")),
        ]
        result = estimator.simulate_waste(items, extra_waste=0.5, trade="타일공사")
        # 대상 1건만 0.9 -> 1.0 clamp: 19,000 -> 20,000
        self.assertEqual(find(result, "delta_amount", "delta", "amount_delta"), 1000)


class SchedulerExampleTest(unittest.TestCase):
    def test_example1_fs(self):
        tasks = [task("A", 3), task("B", 4), task("C", 2), task("D", 3), task("E", 2)]
        deps = [dep("A", "B"), dep("A", "C"), dep("B", "D"), dep("C", "D"), dep("D", "E")]
        result = scheduler.compute_schedule(tasks, deps, start_date="2026-01-05")
        rows = by_code(result)
        expected = {
            "A": (0, 3, 0, 3, 0), "B": (3, 7, 3, 7, 0), "C": (3, 5, 5, 7, 2),
            "D": (7, 10, 7, 10, 0), "E": (10, 12, 10, 12, 0),
        }
        for code, values in expected.items():
            row = rows[code]
            self.assertEqual(
                (row["es"], row["ef"], row["ls"], row["lf"], row["total_float"]),
                values, code)
        self.assertEqual(find(result, "project_duration_days", "duration_days"), 12)
        self.assertEqual(result["critical_path"], ["A", "B", "D", "E"])
        self.assertEqual(rows["C"]["free_float"], 2)
        self.assertTrue(rows["A"]["is_critical"])
        self.assertFalse(rows["C"]["is_critical"])

    def test_example2_ss_ff_sf_negative_lag(self):
        tasks = [task("A", 5), task("B", 4), task("C", 3),
                 task("D", 2), task("E", 3), task("F", 2)]
        deps = [dep("A", "B", "SS", 2), dep("B", "C", "FF", 1),
                dep("C", "D", "FS", -1), dep("A", "E", "SF", 7),
                dep("D", "F"), dep("E", "F")]
        result = scheduler.compute_schedule(tasks, deps, start_date="2026-01-05")
        rows = by_code(result)
        expected = {
            "A": (0, 5, 0, 5, 0), "B": (2, 6, 2, 6, 0), "C": (4, 7, 4, 7, 0),
            "D": (6, 8, 6, 8, 0), "E": (4, 7, 5, 8, 1), "F": (8, 10, 8, 10, 0),
        }
        for code, values in expected.items():
            row = rows[code]
            self.assertEqual(
                (row["es"], row["ef"], row["ls"], row["lf"], row["total_float"]),
                values, code)
        self.assertEqual(find(result, "project_duration_days", "duration_days"), 10)
        self.assertEqual(result["critical_path"], ["A", "B", "C", "D", "F"])


class SchedulerCalendarTest(unittest.TestCase):
    def test_is_workday(self):
        weekdays = {1, 2, 3, 4, 5, 6}
        self.assertTrue(scheduler.is_workday(date(2027, 1, 4), weekdays, set()))   # 월
        self.assertFalse(scheduler.is_workday(date(2027, 1, 3), weekdays, set()))  # 일
        self.assertFalse(scheduler.is_workday(
            date(2027, 1, 4), weekdays, {"2027-01-04"}))

    def test_offset_to_date_skips_sunday_and_holiday(self):
        # 2027-01-02 토, 01-03 일, 01-04 월(공휴일), 01-05 화
        self.assertEqual(scheduler.offset_to_date(
            "2027-01-02", 0, [1, 2, 3, 4, 5, 6], []), "2027-01-02")
        self.assertEqual(scheduler.offset_to_date(
            "2027-01-02", 1, [1, 2, 3, 4, 5, 6], ["2027-01-04"]), "2027-01-05")

    def test_offset_to_date_sunday_start(self):
        self.assertEqual(scheduler.offset_to_date(
            "2027-01-03", 0, [1, 2, 3, 4, 5, 6], []), "2027-01-04")

    def test_date_offset_index(self):
        self.assertEqual(scheduler.date_offset_index(
            "2027-01-04", "2027-01-04", [1, 2, 3, 4, 5, 6], []), 0)
        self.assertEqual(scheduler.date_offset_index(
            "2027-01-02", "2027-01-05", [1, 2, 3, 4, 5, 6], ["2027-01-04"]), 1)

    def test_schedule_dates(self):
        result = scheduler.compute_schedule(
            [task("A", 3)], [], start_date="2027-01-03",
            work_weekdays=[1, 2, 3, 4, 5, 6], holidays=[])
        row = result["tasks"][0]
        self.assertEqual(row["start_date"], "2027-01-04")
        self.assertEqual(row["finish_date"], "2027-01-06")


class SchedulerValidationTest(unittest.TestCase):
    def test_validate_task(self):
        self.assertEqual(scheduler.validate_task(task("A", 3)), [])
        self.assertTrue(scheduler.validate_task(task("A", 0)))
        self.assertTrue(scheduler.validate_task(task("A", 3, status="paused")))
        self.assertTrue(scheduler.validate_task(task("", 3)))
        self.assertTrue(scheduler.validate_task(task("A", 3, progress_pct=101)))

    def test_validate_dep_self_reference(self):
        self.assertTrue(scheduler.validate_dep(dep("A", "A"), {"A", "B"}))

    def test_validate_dep_lag_range(self):
        self.assertTrue(scheduler.validate_dep(dep("A", "B", lag=31), {"A", "B"}))
        self.assertTrue(scheduler.validate_dep(dep("A", "B", lag=-31), {"A", "B"}))
        self.assertEqual(scheduler.validate_dep(dep("A", "B", lag=-30), {"A", "B"}), [])

    def test_validate_dep_unknown_code_and_enum(self):
        self.assertTrue(scheduler.validate_dep(dep("A", "Z"), {"A", "B"}))
        self.assertTrue(scheduler.validate_dep(dep("A", "B", "XX"), {"A", "B"}))

    def test_cycle_detection(self):
        tasks = [task("A", 2), task("B", 2), task("C", 2)]
        deps = [dep("A", "B"), dep("B", "C"), dep("C", "A")]
        result = scheduler.compute_schedule(tasks, deps, start_date="2027-01-05")
        self.assertTrue(result["has_cycle"])
        self.assertEqual(sorted(find(result, "cycle_codes") or []), ["A", "B", "C"])
        codes = [w.get("code") or w.get("type") for w in result["warnings"]]
        self.assertIn("cycle", codes)
        self.assertEqual(len(result["tasks"]), 3)  # 계산은 계속됨

    def test_missing_task_edge(self):
        result = scheduler.compute_schedule(
            [task("A", 2)], [dep("A", "Z")], start_date="2027-01-05")
        codes = [w.get("code") or w.get("type") for w in result["warnings"]]
        self.assertIn("missing_task", codes)

    def test_empty_tasks(self):
        result = scheduler.compute_schedule([], [], start_date="2027-01-05")
        self.assertEqual(find(result, "project_duration_days", "duration_days"), 0)
        self.assertEqual(result["tasks"], [])
        self.assertEqual(result["critical_path"], [])

    def test_isolated_tasks(self):
        result = scheduler.compute_schedule(
            [task("A", 5), task("B", 2)], [], start_date="2027-01-05")
        rows = by_code(result)
        self.assertEqual(rows["A"]["total_float"], 0)
        self.assertEqual(rows["B"]["total_float"], 3)

    def test_negative_lag_es_clamped(self):
        result = scheduler.compute_schedule(
            [task("A", 2), task("B", 2)], [dep("A", "B", "FS", -5)],
            start_date="2027-01-05")
        self.assertEqual(by_code(result)["B"]["es"], 0)

    def test_deadline_negative_float(self):
        tasks = [task("A", 3), task("B", 4)]
        result = scheduler.compute_schedule(
            tasks, [dep("A", "B")], start_date="2027-01-05", deadline_offset=5)
        rows = by_code(result)
        self.assertLess(rows["B"]["total_float"], 0)
        self.assertTrue(result["warnings"])

    def test_rollup_progress(self):
        result = scheduler.rollup_progress([
            task("A", 2, progress_pct=100, status="done"),
            task("B", 2, progress_pct=50, status="in_progress"),
            task("C", 6, progress_pct=0, status="planned"),
        ])
        self.assertAlmostEqual(
            float(find(result, "weighted_progress", "weighted_progress_pct",
                       "weighted_avg", "duration_weighted_pct")), 30.0, places=1)
        self.assertEqual(find(result, "done_count", "done"), 1)

    def test_timeline_unit_boundaries(self):
        for duration, expected in [(62, "day"), (63, "week"),
                                   (180, "week"), (181, "4week")]:
            result = scheduler.compute_schedule(
                [task("A", duration)], [], start_date="2027-01-05")
            unit = find(result, "timeline_unit", "unit")
            if unit is not None:
                self.assertIn(expected, str(unit).lower(), duration)


class ChangeOrderItemTest(unittest.TestCase):
    def test_add_item(self):
        result = change_order.compute_vo_item({
            "kind": "add", "name": "진열장", "spec": "", "unit": "m",
            "qty": 2.4, "unit_price": 460000})
        self.assertEqual(result["amount"], 1104000)

    def test_delete_item_negative(self):
        result = change_order.compute_vo_item({
            "kind": "delete", "name": "벽체", "spec": "", "unit": "m²",
            "qty": 3.2, "unit_price": 85000})
        self.assertEqual(result["amount"], -272000)

    def test_modify_item(self):
        result = change_order.compute_vo_item({
            "kind": "modify", "name": "후드", "spec": "", "unit": "set",
            "qty": 1, "unit_price": 1980000,
            "baseline_qty": 1, "baseline_unit_price": 1450000})
        self.assertEqual(result["amount"], 530000)

    def test_modify_item_missing_baseline_is_zero(self):
        result = change_order.compute_vo_item({
            "kind": "modify", "name": "후드", "spec": "", "unit": "set",
            "qty": 2, "unit_price": 100000})
        self.assertEqual(result["amount"], 200000)

    def test_round_half_up_int_symmetric(self):
        self.assertEqual(change_order.round_half_up_int("1234.5"), 1235)
        self.assertEqual(change_order.round_half_up_int("-1234.5"), -1235)


class ChangeOrderRollupTest(unittest.TestCase):
    def vo(self, **kw):
        row = {
            "vo_no": "VO-001", "title": "변경", "reason": "", "requested_by": "발주처",
            "status": "approved", "submitted_date": "2027-01-08",
            "decided_date": "2027-01-12", "schedule_impact_days": 0,
            "items": [{"kind": "add", "name": "품목", "spec": "", "unit": "식",
                       "qty": 1, "unit_price": 1000000}],
            "note": "",
        }
        row.update(kw)
        return row

    def test_compute_vo_negative_example(self):
        vo = self.vo(items=[{"kind": "delete", "name": "삭제", "spec": "",
                             "unit": "식", "qty": 1, "unit_price": 10000000}])
        result = change_order.compute_vo(vo, dict(PROJECT))
        self.assertEqual(result["direct_delta"], -10000000)
        self.assertEqual(result["overhead_cost"], -600000)
        self.assertEqual(result["profit_cost"], -530000)
        self.assertEqual(result["subtotal"], -11130000)
        self.assertEqual(result["vat"], -1113000)
        self.assertEqual(result["total_amount"], -12243000)

    def test_summarize_vos_accumulation(self):
        project = dict(PROJECT, contract_amount=100000000)
        vos = [
            change_order.compute_vo(self.vo(vo_no="VO-001"), project),
            change_order.compute_vo(self.vo(
                vo_no="VO-002", status="submitted", decided_date=None), project),
            change_order.compute_vo(self.vo(
                vo_no="VO-003", status="draft", decided_date=None,
                submitted_date=None), project),
        ]
        summary = change_order.summarize_vos(project, vos)
        approved = find(summary, "approved_subtotal")
        pending = find(summary, "pending_subtotal")
        self.assertEqual(approved, vos[0]["subtotal"])
        self.assertEqual(pending, vos[1]["subtotal"])
        baseline = find(summary, "baseline_supply")
        self.assertEqual(find(summary, "revised_supply"), baseline + approved)

    def alert_codes(self, project, vos):
        summary = change_order.summarize_vos(project, vos)
        alerts = find(summary, "alerts") or []
        return {a.get("code") for a in alerts}

    def test_alert_cumulative_over_10(self):
        project = dict(PROJECT, contract_amount=10000000)
        vos = [change_order.compute_vo(self.vo(items=[
            {"kind": "add", "name": "x", "spec": "", "unit": "식",
             "qty": 1, "unit_price": 2000000}]), project)]
        self.assertIn("VO-CUM-10", self.alert_codes(project, vos))

    def test_alert_single_over_30(self):
        project = dict(PROJECT, contract_amount=10000000)
        vos = [change_order.compute_vo(self.vo(items=[
            {"kind": "add", "name": "x", "spec": "", "unit": "식",
             "qty": 1, "unit_price": 4000000}]), project)]
        self.assertIn("VO-SINGLE-30", self.alert_codes(project, vos))

    def test_alert_negative(self):
        project = dict(PROJECT)
        vos = [change_order.compute_vo(self.vo(items=[
            {"kind": "delete", "name": "x", "spec": "", "unit": "식",
             "qty": 1, "unit_price": 100000}]), project)]
        self.assertIn("VO-NEGATIVE", self.alert_codes(project, vos))

    def test_alert_no_decided_date(self):
        project = dict(PROJECT)
        vos = [change_order.compute_vo(self.vo(decided_date=None), project)]
        self.assertIn("VO-NO-DECIDED", self.alert_codes(project, vos))

    def test_alert_decided_early(self):
        project = dict(PROJECT)
        vos = [change_order.compute_vo(self.vo(status="submitted"), project)]
        self.assertIn("VO-DECIDED-EARLY", self.alert_codes(project, vos))

    def test_alert_revised_zero_and_empty(self):
        project = dict(PROJECT, contract_amount=1000000)
        vos = [change_order.compute_vo(self.vo(items=[
            {"kind": "delete", "name": "x", "spec": "", "unit": "식",
             "qty": 1, "unit_price": 2000000}]), project)]
        self.assertIn("VO-REVISED-ZERO", self.alert_codes(project, vos))
        empty = [change_order.compute_vo(self.vo(items=[]), dict(PROJECT))]
        self.assertIn("VO-EMPTY", self.alert_codes(dict(PROJECT), empty))

    def test_validate_vo(self):
        self.assertEqual(change_order.validate_vo(self.vo(), dict(PROJECT)), [])
        self.assertTrue(change_order.validate_vo(self.vo(status="unknown")))
        self.assertTrue(change_order.validate_vo(self.vo(title="  ")))


class RiskTest(unittest.TestCase):
    def risk(self, **kw):
        row = {
            "name": "납기 지연", "category": "supply", "vo_no": None,
            "probability": 0.4, "cost_impact": 50000000,
            "schedule_impact_days": 10, "mitigation": "대체 견적",
            "owner": "김 반장", "status": "open", "note": "",
        }
        row.update(kw)
        return row

    def test_summarize_risk_example(self):
        result = change_order.summarize_risk(self.risk())
        self.assertEqual(float(result["expected_cost"]), 20000000)
        self.assertEqual(float(result["expected_delay_days"]), 4.0)
        self.assertEqual(float(result["exposure"]), 22000000)
        self.assertEqual(result["score"], 41)
        self.assertEqual(result["tier"], "HIGH")
        self.assertEqual(find(result, "risk_level"), "MEDIUM")

    def test_summarize_risk_low_tier(self):
        result = change_order.summarize_risk(self.risk(
            probability=0.1, cost_impact=1000000, schedule_impact_days=1))
        self.assertEqual(result["tier"], "LOW")

    def test_validate_risk(self):
        self.assertEqual(change_order.validate_risk(self.risk()), [])
        self.assertTrue(change_order.validate_risk(self.risk(probability=1.1)))
        self.assertTrue(change_order.validate_risk(self.risk(cost_impact=-1)))
        self.assertTrue(change_order.validate_risk(self.risk(category="unknown")))
        self.assertTrue(change_order.validate_risk(
            self.risk(vo_no="VO-999"), vo_nos={"VO-001"}))

    def test_monte_carlo_deterministic(self):
        risks = [self.risk(), self.risk(name="자재", probability=0.3,
                                        cost_impact=20000000,
                                        schedule_impact_days=5)]
        first = change_order.monte_carlo(risks, iterations=500, seed=42)
        second = change_order.monte_carlo(risks, iterations=500, seed=42)
        self.assertEqual(first, second)
        p50 = find(first, "cost_p50", "p50")
        p80 = find(first, "cost_p80", "p80")
        p90 = find(first, "cost_p90", "p90")
        self.assertLessEqual(p50, p80)
        self.assertLessEqual(p80, p90)

    def test_monte_carlo_no_risks(self):
        result = change_order.monte_carlo([], iterations=500, seed=42)
        self.assertEqual(find(result, "cost_p50", "p50"), 0)
        self.assertEqual(find(result, "histogram") or [], [])

    def test_monte_carlo_closed_excluded_and_clamp(self):
        result = change_order.monte_carlo(
            [self.risk(status="closed")], iterations=10, seed=42)
        self.assertEqual(find(result, "iterations"), 100)
        self.assertEqual(find(result, "cost_p80", "p80"), 0)
        result = change_order.monte_carlo([self.risk()], iterations=999999, seed=42)
        self.assertEqual(find(result, "iterations"), 20000)

    def test_monte_carlo_histogram_12_buckets(self):
        result = change_order.monte_carlo([self.risk()], iterations=1000, seed=7)
        histogram = find(result, "histogram")
        self.assertEqual(len(histogram), 12)
        self.assertEqual(sum(b["count"] for b in histogram), 1000)

    def test_vo_decision_matrix_example(self):
        project = dict(PROJECT, contract_amount=200000000)
        vo = {
            "vo_no": "VO-001", "title": "변경", "status": "submitted",
            "submitted_date": "2027-01-10", "decided_date": None,
            "schedule_impact_days": 4, "subtotal": 10000000, "items": [],
        }
        risk = self.risk(vo_no="VO-001")
        rows = change_order.vo_decision_matrix(
            project, [vo], [risk], today=date(2027, 1, 13))
        self.assertEqual(len(rows), 1)
        score = find(rows[0], "weighted_score", "total", "weighted_sum", "score")
        self.assertAlmostEqual(float(score), 77.75, delta=0.6)
        self.assertEqual(find(rows[0], "recommendation"), "승인 권장")

    def test_build_risk_report_keys(self):
        report = change_order.build_risk_report(
            dict(PROJECT), [], [self.risk()], iterations=500, seed=42)
        for key in ("monte_carlo", "risks", "vo_decisions", "weights"):
            self.assertIn(key, report)
        self.assertTrue(find(report, "portfolio_tier", "portfolio_exposure") is not None)


class ProcurementCsvTest(unittest.TestCase):
    def test_sanitize_formula_prefixes(self):
        for value in ("=cmd|'/C calc'!A0", "+2+2", "-1200", "@SUM(A1)",
                      "\t=1", "\r=1"):
            self.assertTrue(procurement.sanitize_csv_cell(value).startswith("'"), value)

    def test_sanitize_numbers_unchanged(self):
        self.assertEqual(procurement.sanitize_csv_cell(-5), -5)
        self.assertEqual(procurement.sanitize_csv_cell(3.5), 3.5)
        self.assertEqual(procurement.sanitize_csv_cell(None), "")
        self.assertEqual(procurement.sanitize_csv_cell("일반"), "일반")

    def test_to_csv_bom_crlf_quoting(self):
        text = procurement.to_csv(["품명", "금액"], [['타일, "특수"', -1200],
                                                      ["=SUM(A1)", 100]])
        self.assertTrue(text.startswith("\ufeff"))
        self.assertIn("\r\n", text)
        self.assertIn('"타일, ""특수"""', text)
        self.assertIn("'=SUM(A1)", text)
        self.assertIn("-1200", text)


class ProcurementPoTest(unittest.TestCase):
    def bom(self):
        return [
            {"id": 1, "code": "A", "name": "타일", "spec": "", "unit": "m²",
             "trade": "타일공사", "zone": "홀", "order_qty": 60,
             "unit_price": 38000, "amount": 2280000, "vendor": "한빛타일"},
            {"id": 2, "code": "B", "name": "합판", "spec": "", "unit": "장",
             "trade": "목공사", "zone": "홀", "order_qty": 20,
             "unit_price": 45000, "amount": 900000, "vendor": "정성목공"},
            {"id": 3, "code": "C", "name": "접착제", "spec": "", "unit": "통",
             "trade": "타일공사", "zone": "주방", "order_qty": 5,
             "unit_price": 30000, "amount": 150000, "vendor": "한빛타일"},
        ]

    def test_next_po_no(self):
        self.assertEqual(procurement.next_po_no(["PO-001", "PO-009"]), "PO-010")
        self.assertEqual(procurement.next_po_no([]), "PO-001")
        self.assertEqual(procurement.next_po_no(["PO-999", "PO-X"]), "PO-1000")

    def test_build_po_items_by_ids(self):
        items = procurement.build_po_items(self.bom(), item_ids=[3, 1])
        self.assertEqual([i["bom_id"] for i in items], [3, 1])
        self.assertEqual(items[0]["amount"], 150000)

    def test_build_po_items_by_trade(self):
        items = procurement.build_po_items(self.bom(), trade="타일공사")
        self.assertEqual([i["bom_id"] for i in items], [1, 3])

    def test_build_po_items_invalid(self):
        with self.assertRaises(ValueError):
            procurement.build_po_items(self.bom(), item_ids=[1, 1])
        with self.assertRaises(ValueError):
            procurement.build_po_items(self.bom(), item_ids=[999])
        with self.assertRaises(ValueError):
            procurement.build_po_items(self.bom(), trade="없는공종")

    def test_compute_po_totals(self):
        totals = procurement.compute_po_totals(
            [{"amount": 1000000}, {"amount": 500000}], vat_rate=0.1)
        self.assertEqual(totals, {"subtotal": 1500000, "vat": 150000,
                                  "total": 1650000})

    def test_po_suggestions_excludes_ordered(self):
        existing = [{"po_no": "PO-001", "status": "issued",
                     "items": [{"bom_id": 1, "amount": 2280000}]}]
        vendors = [{"name": "한빛타일", "trade": "타일공사", "lead_time_days": 7}]
        suggestions = procurement.po_suggestions(self.bom(), existing, vendors)
        pairs = {(s["vendor"], s["trade"]): s for s in suggestions}
        self.assertEqual(pairs[("한빛타일", "타일공사")]["item_count"], 1)
        self.assertEqual(pairs[("한빛타일", "타일공사")]["subtotal"], 150000)
        self.assertIn(("정성목공", "목공사"), pairs)

    def test_lead_time_warnings_levels(self):
        vendors = [{"name": "한빛타일", "lead_time_days": 7}]
        pos = [
            {"po_no": "PO-001", "vendor": "한빛타일", "status": "draft",
             "due_date": "2027-01-10"},
            {"po_no": "PO-002", "vendor": "한빛타일", "status": "draft",
             "due_date": "2027-01-17"},
            {"po_no": "PO-003", "vendor": "한빛타일", "status": "issued",
             "due_date": "2027-01-10"},
            {"po_no": "PO-004", "vendor": "한빛타일", "status": "draft",
             "due_date": "2027-02-01"},
        ]
        warnings = procurement.lead_time_warnings(
            pos, vendors, today=date(2027, 1, 8))
        by_no = {w["po_no"]: w for w in warnings}
        self.assertEqual(by_no["PO-001"]["level"], "high")
        self.assertEqual(by_no["PO-001"]["latest_order_date"], "2027-01-03")
        self.assertEqual(by_no["PO-002"]["level"], "warn")
        self.assertNotIn("PO-003", by_no)
        self.assertNotIn("PO-004", by_no)

    def test_lead_time_warning_missing_due_date(self):
        warnings = procurement.lead_time_warnings(
            [{"po_no": "PO-001", "vendor": "A", "status": "draft", "due_date": ""}],
            [], today=date(2027, 1, 8))
        self.assertEqual(len(warnings), 1)
        self.assertEqual(warnings[0]["level"], "warn")
        self.assertIsNone(warnings[0]["latest_order_date"])


class ProcurementExportTest(unittest.TestCase):
    def evil_bom(self):
        return [dict(bom_item(name="<script>alert(1)</script>"),
                     id=1, net_qty=58.9, order_qty=61.845, amount=2350110)]

    def test_csv_exporters(self):
        for text in (
                procurement.export_bom_csv(PROJECT, self.evil_bom()),
                procurement.export_unit_prices_csv(PROJECT, []),
                procurement.export_schedule_csv(PROJECT, {"tasks": []}),
                procurement.export_change_orders_csv(PROJECT, [])):
            self.assertTrue(text.startswith("\ufeff"))
            self.assertIn("\r\n", text)

    def test_html_escapes_script(self):
        html = procurement.export_bom_html(PROJECT, self.evil_bom(), None)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertIn("<!doctype html>", html.lower())

    def test_po_html_contains_po_no(self):
        po = {"po_no": "PO-007", "vendor": "한빛타일", "status": "draft",
              "issue_date": "", "due_date": "2027-01-20",
              "items": [{"code": "A", "name": "타일", "spec": "", "unit": "m²",
                         "order_qty": 60, "unit_price": 38000, "amount": 2280000}],
              "subtotal": 2280000, "vat": 228000, "total": 2508000, "note": ""}
        html = procurement.export_po_html(PROJECT, po)
        self.assertIn("PO-007", html)
        self.assertIn("2,280,000원", html)

    def test_other_html_exporters(self):
        outputs = [
            procurement.export_estimate_html(PROJECT, self.evil_bom(), None),
            procurement.export_unit_prices_html(PROJECT, []),
            procurement.export_schedule_html(PROJECT, {"tasks": []}),
            procurement.export_change_orders_html(PROJECT, [], None),
            procurement.export_risk_report_html(PROJECT, None),
        ]
        for html in outputs:
            self.assertIn("<html", html.lower())
            self.assertNotIn("<script>alert(1)</script>", html)

    def test_build_workbook_xlsx(self):
        data = {
            "bom": self.evil_bom(), "unit_prices": [],
            "schedule": {"tasks": []}, "change_orders": [], "risks": [],
            "purchase_orders": [], "vo_summary": None, "report": None,
        }
        blob = procurement.build_workbook_xlsx(PROJECT, data)
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            self.assertIsNone(archive.testzip())
            names = archive.namelist()
            sheets = [n for n in names if n.startswith("xl/worksheets/sheet")]
            self.assertEqual(len(sheets), 7)
            self.assertIn("[Content_Types].xml", names)
            joined = b"".join(archive.read(n) for n in sheets).decode("utf-8")
            self.assertNotIn("<script>alert(1)</script>", joined)
            self.assertIn("&lt;script&gt;", joined)

    def test_export_project_json(self):
        text = procurement.export_project_json(PROJECT, {
            "bom": [], "unit_prices": [], "schedule": [],
            "change_orders": [], "risks": [], "vendors": [],
            "purchase_orders": [{"po_no": "PO-001",
                                 "items_json": '[{"bom_id": 1}]'}]})
        parsed = json.loads(text)
        self.assertEqual(parsed["project"]["code"], "CAFE-2027-01")
        self.assertIn("exported_at", parsed)


class ParsersDecodeTest(unittest.TestCase):
    def test_safe_decode_utf8_sig(self):
        text, encoding, warnings = parsers.safe_decode("품명,단위\n타일,m²".encode("utf-8-sig"))
        self.assertEqual(encoding, "utf-8-sig")
        self.assertTrue(text.startswith("품명"))
        self.assertEqual(warnings, [])

    def test_safe_decode_cp949(self):
        text, encoding, _ = parsers.safe_decode("품명,단위\n타일,m2".encode("cp949"))
        self.assertEqual(encoding, "cp949")
        self.assertIn("타일", text)

    def test_safe_decode_latin1_fallback(self):
        text, encoding, warnings = parsers.safe_decode(b"caf\xe9,unit\nx,ea")
        self.assertEqual(encoding, "latin-1")
        self.assertIn("encoding_fallback_latin1", warnings)
        self.assertIn("café", text)

    def test_safe_decode_str_passthrough(self):
        text, encoding, warnings = parsers.safe_decode("품명")
        self.assertEqual((text, encoding, warnings), ("품명", "utf-8", []))

    def test_detect_delimiter(self):
        self.assertEqual(parsers.detect_delimiter("a,b,c\n1,2,3"), ",")
        self.assertEqual(parsers.detect_delimiter("a;b;c\n1;2;3"), ";")
        self.assertEqual(parsers.detect_delimiter("a\tb\tc\n1\t2\t3"), "\t")
        self.assertEqual(parsers.detect_delimiter(""), ",")


class ParsersHeaderTest(unittest.TestCase):
    def test_normalize_header(self):
        self.assertEqual(parsers.normalize_header("Unit_Price"), "unitprice")
        self.assertEqual(parsers.normalize_header("품목 코드"), "품목코드")

    def test_map_headers_korean_synonyms(self):
        mapping = parsers.map_headers(
            ["구역", "공종", "품명", "단위", "산출식", "가로", "세로", "단가"], "bom")
        self.assertEqual(mapping["zone"], "구역")
        self.assertEqual(mapping["name"], "품명")
        self.assertEqual(mapping["calc_type"], "산출식")
        self.assertEqual(mapping["unit_price"], "단가")


class ParsersValueTest(unittest.TestCase):
    def test_parse_number(self):
        self.assertEqual(parsers.parse_number("₩1,200원"), 1200)
        self.assertEqual(parsers.parse_number("1,234,000"), 1234000)
        self.assertEqual(parsers.parse_number("", default=7), 7)
        self.assertIsNone(parsers.parse_number(""))

    def test_parse_number_invalid(self):
        with self.assertRaises(ValueError):
            parsers.parse_number("숫자아님")

    def test_parse_rate_forms(self):
        self.assertEqual(parsers.parse_rate("5%"), 0.05)
        self.assertEqual(parsers.parse_rate("5"), 0.05)
        self.assertEqual(parsers.parse_rate("0.05"), 0.05)
        self.assertEqual(parsers.parse_rate("50%"), 0.5)
        self.assertEqual(parsers.parse_rate("1"), 1.0)
        self.assertEqual(parsers.parse_rate("100"), 1.0)

    def test_parse_rate_invalid(self):
        with self.assertRaises(ValueError):
            parsers.parse_rate("-5%")
        with self.assertRaises(ValueError):
            parsers.parse_rate("150%")


class ParsersCsvTest(unittest.TestCase):
    def test_parse_bom_csv_normal(self):
        raw = ("구역,공종,품명,규격,단위,산출식,가로,세로,개수,할증률,단가\n"
               "홀,목공,합판 벽체,9T,m2,면적,4200,2700,,5%,\"₩38,000\"\n"
               "홀,도장,수성페인트,,m2,면적,4200,2700,,0.05,9500\n")
        result = parsers.parse_bom_csv(raw)
        self.assertEqual(result["valid_rows"], 2)
        self.assertEqual(result["errors"], [])
        first = result["rows"][0]
        self.assertEqual(first["calc_type"], "area")  # 한글 별칭 '면적'
        self.assertEqual(first["count"], 1)
        self.assertEqual(first["waste_rate"], 0.05)
        self.assertEqual(first["unit_price"], 38000)

    def test_parse_csv_error_rows_skipped(self):
        raw = ("품명,단위,산출식,가로,세로,할증률,단가\n"
               "타일,m2,면적,3000,0,5,42000\n"
               "정상,m2,면적,3000,2000,5,42000\n"
               "조명,ea,개수,,,5,숫자아님\n")
        result = parsers.parse_csv(raw, "bom")
        self.assertEqual(result["valid_rows"], 1)
        self.assertEqual(result["rows"][0]["name"], "정상")
        self.assertEqual(result["skipped_rows"], 2)
        error_rows = {e["row"] for e in result["errors"]}
        self.assertEqual(error_rows, {2, 4})
        for error in result["errors"]:
            self.assertIn("field", error)
            self.assertTrue(error["message"])

    def test_parse_csv_missing_required_headers(self):
        result = parsers.parse_csv("품명,규격\n타일,600\n", "bom")
        self.assertEqual(result["valid_rows"], 0)
        self.assertTrue(result["missing_headers"])
        self.assertTrue(result["errors"])

    def test_parse_csv_empty_input(self):
        result = parsers.parse_csv(b"", "bom")
        self.assertEqual(result["total_rows"], 0)
        self.assertEqual(result["rows"], [])
        self.assertTrue(result["errors"])

    def test_parse_csv_too_large(self):
        result = parsers.parse_csv(b"a" * 5000001, "bom")
        self.assertEqual(result["rows"], [])
        self.assertEqual(len(result["errors"]), 1)

    def test_parse_csv_nul_rejected(self):
        result = parsers.parse_csv("품명,단위,산출식\n타일\x00,m2,면적", "bom")
        self.assertEqual(result["rows"], [])
        self.assertTrue(result["errors"])

    def test_parse_unit_price_csv(self):
        raw = ("코드,품명,공종,단위,재료비,노무비,장비비,경비,일반관리비율,이윤율\n"
               "UP-01,벽 타일,타일공사,m2,28000,32000,1000,2000,6%,5%\n")
        result = parsers.parse_unit_price_csv(raw)
        self.assertEqual(result["valid_rows"], 1)
        row = result["rows"][0]
        self.assertEqual(row["material_cost"], 28000)
        self.assertEqual(row["labor_cost"], 32000)
        self.assertEqual(row["overhead_rate"], 0.06)
        self.assertEqual(row["profit_rate"], 0.05)

    def test_parse_csv_formula_cell_kept_as_text(self):
        raw = ("품명,단위,산출식,개수,단가\n"
               "\"=HYPERLINK(\"\"http://x\"\")\",ea,개수,1,1000\n")
        result = parsers.parse_bom_csv(raw)
        self.assertEqual(result["valid_rows"], 1)
        self.assertTrue(result["rows"][0]["name"].startswith("=HYPERLINK"))



class ReviewHardeningUnitTest(unittest.TestCase):
    """보안·견고성 리뷰(라운드 2) 회귀 테스트."""

    def test_csv_formula_after_leading_space(self):
        self.assertTrue(procurement.sanitize_csv_cell(" =HYPERLINK(\"x\")").startswith("'"))
        self.assertTrue(procurement.sanitize_csv_cell(" +2+2").startswith("'"))
        self.assertEqual(procurement.sanitize_csv_cell(" 타일"), " 타일")

    def test_xlsx_non_finite_float_skipped(self):
        import io
        import zipfile
        xl = procurement.build_workbook_xlsx(
            {"code": "P1", "name": "t"},
            {"bom": [{"code": "X", "name": "n", "amount": float("nan")}]})
        z = zipfile.ZipFile(io.BytesIO(xl))
        self.assertIsNone(z.testzip())
        self.assertNotIn(b">nan<", z.read("xl/worksheets/sheet2.xml"))

    def test_parse_number_non_finite_rejected(self):
        with self.assertRaises(ValueError):
            parsers.parse_number("nan")
        with self.assertRaises(ValueError):
            parsers.parse_number(float("inf"))

    def test_build_po_items_rejects_bool_ids(self):
        with self.assertRaises(ValueError):
            procurement.build_po_items(
                [{"id": 1, "name": "a", "unit": "개", "order_qty": 1, "unit_price": 100}],
                item_ids=[True])

    def test_vo_summary_includes_margin_impact(self):
        project = {"contract_amount": 100_000_000, "vat_rate": 0.1,
                   "overhead_rate": 0.06, "profit_rate": 0.05}
        vo = {"vo_no": "VO-001", "title": "t", "status": "approved",
              "decided_date": "2027-01-02",
              "items": [{"kind": "add", "name": "x", "qty": 10, "unit_price": 100000}]}
        summary = change_order.summarize_vos(project, [vo])
        self.assertEqual(summary["approved_profit"], 53_000)
        self.assertEqual(summary["approved_direct_delta"], 1_000_000)
        self.assertAlmostEqual(summary["margin_impact_pct"], 0.05, places=2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
