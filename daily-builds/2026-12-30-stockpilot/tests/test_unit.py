# StockPilot 단위 테스트(알고리즘 편): 예측·최적화·분류 규칙을 검증한다.
import math
import sys
import tempfile
import unittest
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import db, forecaster, optimizer  # noqa: E402


def make_sku(**overrides):
    # compute_sku_metrics 입력용 기본 SKU 행을 만든다.
    sku = {
        "id": 1, "sku_code": "SP-TEST", "name": "테스트 상품",
        "category": "가전", "brand": "테스트", "channel_name": "자사몰",
        "supplier_id": 1, "supplier_name": "테스트 공급사",
        "supplier_lead_time_days": 14, "supplier_lead_time_sd": 0.0,
        "supplier_moq": 1, "supplier_order_multiple": 1,
        "unit_cost": 1000.0, "unit_price": 2000.0,
        "moq": 1, "pack_size": 1,
    }
    sku.update(overrides)
    return sku


class ForecasterTest(unittest.TestCase):
    def test_z_value_known_levels(self):
        self.assertAlmostEqual(forecaster.z_value(0.95), 1.6449, places=2)
        self.assertAlmostEqual(forecaster.z_value(0.90), 1.2816, places=2)
        self.assertAlmostEqual(forecaster.z_value(0.99), 2.3263, places=2)

    def test_z_value_clamp(self):
        self.assertAlmostEqual(forecaster.z_value(0.1), forecaster.z_value(0.50), places=4)
        self.assertAlmostEqual(forecaster.z_value(2.0), forecaster.z_value(0.9999), places=4)
        self.assertLess(forecaster.z_value(0.90), forecaster.z_value(0.99))

    def test_moving_average_constant(self):
        result = forecaster.moving_average([5.0] * 20, window=7)
        self.assertEqual(len(result), 20)
        self.assertTrue(all(abs(v - 5.0) < 1e-9 for v in result))

    def test_moving_average_window_over_length(self):
        result = forecaster.moving_average([2.0, 4.0], window=30)
        self.assertEqual(len(result), 2)
        self.assertTrue(all(v >= 0 for v in result))
        self.assertEqual(forecaster.moving_average([], window=7), [])

    def test_ses_constant(self):
        fitted, nxt = forecaster.simple_exponential_smoothing([8.0] * 30)
        self.assertEqual(len(fitted), 30)
        self.assertTrue(all(abs(v - 8.0) < 1e-9 for v in fitted))
        self.assertAlmostEqual(nxt, 8.0, places=6)

    def test_ses_empty(self):
        self.assertEqual(forecaster.simple_exponential_smoothing([]), ([], 0.0))

    def test_holts_linear_trend(self):
        series = [float(i + 10) for i in range(40)]
        fitted, level, trend = forecaster.holts_linear(series)
        self.assertEqual(len(fitted), 40)
        self.assertGreater(trend, 0)
        self.assertGreater(level, 0)
        self.assertTrue(all(v >= 0 for v in fitted))

    def test_holts_negative_guard(self):
        fitted, level, trend = forecaster.holts_linear([-5.0, -1.0, 0.0, 1.0])
        self.assertEqual(len(fitted), 4)
        self.assertTrue(all(v >= 0 for v in fitted))

    def test_seasonal_factors_shape_and_mean(self):
        series = [10.0, 20.0, 30.0, 40.0, 50.0, 60.0, 70.0] * 6
        factors = forecaster.seasonal_factors(series, period=7)
        self.assertEqual(len(factors), 7)
        self.assertAlmostEqual(sum(factors) / len(factors), 1.0, places=6)
        self.assertTrue(all(v > 0 for v in factors))

    def test_seasonal_factors_short_and_zero(self):
        self.assertEqual(forecaster.seasonal_factors([1.0, 2.0], period=7), [1.0] * 7)
        self.assertEqual(forecaster.seasonal_factors([0.0] * 30, period=7), [1.0] * 7)

    def test_seasonal_ses(self):
        series = [10.0, 12.0, 14.0, 16.0, 18.0, 30.0, 25.0] * 6
        fitted, nxt = forecaster.seasonal_exponential_smoothing(series)
        self.assertEqual(len(fitted), len(series))
        self.assertGreaterEqual(nxt, 0)
        self.assertTrue(all(v >= 0 for v in fitted))

    def test_croston(self):
        self.assertEqual(forecaster.croston([0.0] * 30), 0.0)
        self.assertGreater(forecaster.croston([0, 0, 5, 0, 0, 0, 7, 0, 0, 3]), 0)

    def test_choose_alpha(self):
        alpha = forecaster.choose_alpha([10.0, 12.0, 9.0, 13.0, 11.0] * 6)
        self.assertGreaterEqual(alpha, 0.05)
        self.assertLessEqual(alpha, 0.95)
        self.assertEqual(forecaster.choose_alpha([7.0] * 30), 0.3)

    def test_fit_series_zero_and_empty(self):
        for series in ([], [0.0] * 20):
            result = forecaster.fit_series(series)
            self.assertEqual(result["method"], "ZERO")
            self.assertEqual(result["sigma"], 0)
            self.assertEqual(len(result["fitted"]), len(series))
            self.assertIsNone(result["mape"])

    def test_fit_series_short_is_ma(self):
        result = forecaster.fit_series([3.0, 4.0, 5.0, 4.0, 6.0])
        self.assertEqual(result["method"], "MA")
        self.assertEqual(len(result["fitted"]), 5)
        self.assertTrue(all(v >= 0 for v in result["fitted"]))

    def test_fit_series_positive_mape(self):
        series = [10.0 + (i % 7) for i in range(60)]
        result = forecaster.fit_series(series)
        self.assertIn(result["method"], {"MA", "SES", "HOLT", "SEASONAL_SES"})
        self.assertIsInstance(result["mape"], float)
        self.assertGreaterEqual(result["sigma"], 0)
        self.assertGreaterEqual(result["mae"], 0)

    def test_forecast_series_shape(self):
        series = [10.0 + (i % 7) for i in range(60)]
        result = forecaster.forecast_series(series, horizon=14)
        self.assertEqual(len(result["forecast"]), 14)
        self.assertTrue(all(v >= 0 for v in result["forecast"]))
        self.assertAlmostEqual(result["total"], sum(result["forecast"]), places=1)
        self.assertAlmostEqual(result["avg_daily"], result["total"] / 14, places=1)
        self.assertEqual(len(result["history_tail"]), 30)
        self.assertEqual(result["horizon"], 14)

    def test_forecast_series_confidence_interval(self):
        series = [8.0, 14.0, 9.0, 15.0, 10.0, 20.0, 12.0] * 8
        result = forecaster.forecast_series(series, horizon=10)
        for low, mid, high in zip(result["ci_lower"], result["forecast"], result["ci_upper"]):
            self.assertGreaterEqual(low, 0)
            self.assertLessEqual(low, mid)
            self.assertLessEqual(mid, high)

    def test_forecast_series_forced_methods(self):
        series = [10.0 + (i % 7) + i * 0.05 for i in range(60)]
        for method in ("ma", "ses", "holt", "seasonal"):
            result = forecaster.forecast_series(series, horizon=7, method=method)
            self.assertEqual(len(result["forecast"]), 7, method)
            self.assertTrue(all(v >= 0 for v in result["forecast"]), method)

    def test_forecast_series_zero(self):
        result = forecaster.forecast_series([0.0] * 30, horizon=14)
        self.assertEqual(result["method"], "ZERO")
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["avg_daily"], 0)
        self.assertEqual(len(result["history_tail"]), 30)

    def test_expected_stockout_enough(self):
        result = forecaster.expected_stockout(1000, 0, [10.0] * 14, "2026-12-30")
        self.assertIsNone(result["stockout_day"])
        self.assertIsNone(result["stockout_date"])
        self.assertFalse(result["within_horizon"])
        self.assertAlmostEqual(result["days_of_supply"], 100.0, places=1)

    def test_expected_stockout_short(self):
        # 누적 수요 10,20,30,40,50,60: 재고 55를 넘는 첫날은 6일차다.
        result = forecaster.expected_stockout(55, 0, [10.0] * 14, "2026-12-30")
        self.assertEqual(result["stockout_day"], 6)
        self.assertEqual(result["stockout_date"], "2027-01-04")
        self.assertTrue(result["within_horizon"])

    def test_expected_stockout_on_order(self):
        without = forecaster.expected_stockout(20, 0, [10.0] * 14, "2026-12-30")
        with_order = forecaster.expected_stockout(20, 40, [10.0] * 14, "2026-12-30")
        self.assertEqual(without["stockout_day"], 3)
        self.assertEqual(with_order["stockout_day"], 7)
        self.assertGreater(with_order["days_of_supply"], without["days_of_supply"])

    def test_expected_stockout_empty_or_zero(self):
        for forecast in ([], [0.0] * 14):
            result = forecaster.expected_stockout(10, 0, forecast, "2026-12-30")
            self.assertIsNone(result["stockout_day"])
            self.assertFalse(result["within_horizon"])
        self.assertIsNone(
            forecaster.expected_stockout(10, 0, [0.0] * 7, "2026-12-30")["days_of_supply"]
        )


class OptimizerParamsTest(unittest.TestCase):
    def test_normalize_params_defaults(self):
        params = optimizer.normalize_params(None)
        self.assertEqual(set(params), set(optimizer.DEFAULT_PARAMS))
        self.assertEqual(params["service_level"], 0.95)
        self.assertEqual(params["horizon_days"], 14)

    def test_normalize_params_clamp(self):
        params = optimizer.normalize_params({
            "service_level": 0.5, "horizon_days": 1, "target_days": 1000,
            "review_period_days": 0, "holding_rate": 5, "order_cost": -1,
        })
        self.assertEqual(params["service_level"], 0.80)
        self.assertEqual(params["horizon_days"], 7)
        self.assertEqual(params["target_days"], 365)
        self.assertEqual(params["review_period_days"], 1)
        self.assertEqual(params["holding_rate"], 1.0)
        self.assertEqual(params["order_cost"], 0)
        self.assertEqual(optimizer.normalize_params({"service_level": 1.5})["service_level"], 0.99)

    def test_normalize_params_string_numbers_and_unknown(self):
        params = optimizer.normalize_params(
            {"service_level": "0.9", "horizon_days": "30", "unknown": 123}
        )
        self.assertAlmostEqual(params["service_level"], 0.9)
        self.assertEqual(params["horizon_days"], 30)
        self.assertNotIn("unknown", params)


class OptimizerClassifyTest(unittest.TestCase):
    def test_classify_abc_boundaries(self):
        items = [
            {"sku_id": 1, "annual_value": 80.0},
            {"sku_id": 2, "annual_value": 15.0},
            {"sku_id": 3, "annual_value": 5.0},
        ]
        result = optimizer.classify_abc(items)
        self.assertEqual([row["abc_class"] for row in result], ["A", "B", "C"])
        self.assertAlmostEqual(sum(row["value_share"] for row in result), 1.0, places=6)
        self.assertAlmostEqual(result[-1]["cumulative_share"], 1.0, places=6)

    def test_classify_abc_sorted_desc(self):
        items = [
            {"sku_id": 1, "annual_value": 1.0},
            {"sku_id": 2, "annual_value": 99.0},
        ]
        result = optimizer.classify_abc(items)
        self.assertEqual(result[0]["sku_id"], 2)
        self.assertEqual(result[0]["abc_class"], "C")  # 누적 0.99 > 0.95
        self.assertEqual(result[1]["abc_class"], "C")
        self.assertAlmostEqual(result[0]["cumulative_share"], 0.99, places=4)
        # 경계 B: 누적 0.90은 0.80 초과 0.95 이하, 누적 1.0은 0.95 초과
        boundary = optimizer.classify_abc([
            {"sku_id": 1, "annual_value": 90.0},
            {"sku_id": 2, "annual_value": 10.0},
        ])
        self.assertEqual(boundary[0]["abc_class"], "B")
        self.assertEqual(boundary[1]["abc_class"], "C")
    def test_classify_abc_zero_total(self):
        result = optimizer.classify_abc(
            [{"sku_id": 1, "annual_value": 0}, {"sku_id": 2, "annual_value": 0}]
        )
        self.assertTrue(all(row["abc_class"] == "C" for row in result))
        self.assertTrue(all(row["value_share"] == 0 for row in result))

    def test_cv_and_xyz(self):
        self.assertEqual(optimizer.coefficient_of_variation([0.0] * 10), 0.0)
        self.assertEqual(optimizer.coefficient_of_variation([10.0] * 10), 0.0)
        self.assertGreater(optimizer.coefficient_of_variation([0.0, 20.0] * 5), 0)
        self.assertEqual(optimizer.classify_xyz(0.5), "X")
        self.assertEqual(optimizer.classify_xyz(0.5001), "Y")
        self.assertEqual(optimizer.classify_xyz(1.0), "Y")
        self.assertEqual(optimizer.classify_xyz(1.0001), "Z")


class OptimizerFormulaTest(unittest.TestCase):
    def test_safety_stock_formula(self):
        result = optimizer.safety_stock(10.0, 3.0, 14, 2.0, 0.95)
        expected_raw = forecaster.z_value(0.95) * math.sqrt(14 * 3.0 ** 2 + 10.0 ** 2 * 2.0 ** 2)
        self.assertEqual(set(result), {"z", "raw", "safety_stock"})
        self.assertAlmostEqual(result["raw"], expected_raw, places=1)
        self.assertEqual(result["safety_stock"], math.ceil(expected_raw))

    def test_safety_stock_service_level_monotonic(self):
        values = [
            optimizer.safety_stock(10.0, 3.0, 14, 2.0, level)["safety_stock"]
            for level in (0.80, 0.90, 0.95, 0.99)
        ]
        self.assertEqual(values, sorted(values))
        self.assertEqual(optimizer.safety_stock(-1, -1, -1, -1)["safety_stock"], 0)

    def test_reorder_point(self):
        self.assertEqual(optimizer.reorder_point(10.0, 14, 25), 165)
        self.assertEqual(optimizer.reorder_point(0.0, 14, 0), 0)
        self.assertEqual(optimizer.reorder_point(2.5, 7, 3), math.ceil(2.5 * 7 + 3))

    def test_eoq(self):
        expected = round(math.sqrt(2 * 3650 * 50000 / (1000 * 0.2)))
        self.assertEqual(optimizer.eoq(3650, 50000, 1000, 0.2), expected)
        self.assertEqual(optimizer.eoq(0, 50000, 1000), 0)
        self.assertEqual(optimizer.eoq(3650, 0, 1000), 0)
        self.assertEqual(optimizer.eoq(3650, 50000, 0), 0)

    def test_round_up_to_pack(self):
        self.assertEqual(optimizer.round_up_to_pack(10.2, 1), 11)
        self.assertEqual(optimizer.round_up_to_pack(23, 10), 30)
        self.assertEqual(optimizer.round_up_to_pack(101, 50), 150)
        self.assertEqual(optimizer.round_up_to_pack(100, 50), 100)

    def test_suggest_order_qty_not_needed(self):
        result = optimizer.suggest_order_qty(10, 14, 20, 160, 500, 100, 10, 10, 7)
        self.assertFalse(result["needs_order"])
        self.assertEqual(result["order_qty"], 0)

    def test_suggest_order_qty_needed(self):
        # target=ceil(10*(14+7)+20)=230, raw=max(100,230-100,10,1)=130, pack 10 → 130.
        result = optimizer.suggest_order_qty(10, 14, 20, 160, 100, 100, 10, 10, 7)
        self.assertTrue(result["needs_order"])
        self.assertEqual(result["target_level"], 230)
        self.assertEqual(result["order_qty"], 130)

    def test_suggest_order_qty_moq_pack_eoq(self):
        result = optimizer.suggest_order_qty(1, 7, 0, 10, 0, 5, 100, 50, 7)
        self.assertTrue(result["needs_order"])
        self.assertGreaterEqual(result["order_qty"], 100)
        self.assertEqual(result["order_qty"] % 50, 0)
        eoq_result = optimizer.suggest_order_qty(1, 7, 0, 10, 0, 500, 1, 1, 7)
        self.assertEqual(eoq_result["order_qty"], 500)


class ComputeMetricsTest(unittest.TestCase):
    def metrics(self, on_hand, series=None, sku=None, params=None, on_order=0):
        return optimizer.compute_sku_metrics(
            sku or make_sku(), series or [10.0] * 90, on_hand, on_order,
            optimizer.normalize_params(params), end_date="2026-12-30",
        )

    def test_metrics_keys(self):
        row = self.metrics(300)
        for key in (
            "sku_id", "sku_code", "avg_daily", "demand_sd", "cv", "xyz_class",
            "forecast_method", "forecast", "safety_stock", "reorder_point", "eoq",
            "suggested_qty", "needs_order", "stockout_day", "days_of_supply",
            "overstock_qty", "overstock_value", "annual_value", "risk", "reason",
            "abc_class",
        ):
            self.assertIn(key, row)
        self.assertEqual(row["abc_class"], "")

    def test_risk_critical_zero_stock(self):
        row = self.metrics(0)
        self.assertEqual(row["risk"], "CRITICAL")
        self.assertTrue(row["needs_order"])

    def test_risk_critical_within_lead_time(self):
        row = self.metrics(50)  # 일 10개 기준 리드타임 14일 내 품절
        self.assertEqual(row["risk"], "CRITICAL")
        self.assertLessEqual(row["stockout_day"], row["lead_time_days"])

    def test_risk_high_within_lead_plus_review(self):
        row = self.metrics(180, params={"horizon_days": 30})  # 품절 약 19일차, 14+7 이내
        self.assertEqual(row["risk"], "HIGH")
        self.assertGreater(row["stockout_day"], row["lead_time_days"])
        self.assertLessEqual(row["stockout_day"], row["lead_time_days"] + 7)
    def test_risk_high_at_reorder_point(self):
        row = self.metrics(140)
        self.assertLessEqual(row["inventory_position"], row["reorder_point"])
        self.assertEqual(row["risk"], "HIGH")

    def test_risk_overstock(self):
        row = self.metrics(1000)
        self.assertEqual(row["risk"], "OVERSTOCK")
        self.assertGreater(row["days_of_supply"], 60)
        self.assertGreater(row["overstock_qty"], 0)
        self.assertGreater(row["overstock_value"], 0)
        self.assertFalse(row["needs_order"])

    def test_risk_ok(self):
        row = self.metrics(300)
        self.assertEqual(row["risk"], "OK")
        self.assertFalse(row["needs_order"])
        self.assertEqual(row["suggested_qty"], 0)

    def test_risk_medium_stockout_in_horizon(self):
        sku = make_sku(supplier_lead_time_days=7)
        row = self.metrics(95, sku=sku, params={"review_period_days": 1, "horizon_days": 14})
        self.assertIn(row["risk"], {"MEDIUM", "HIGH", "LOW"})
        self.assertIsNotNone(row["stockout_day"])

    def test_metrics_no_supplier_defaults(self):
        sku = make_sku(supplier_id=None, supplier_name=None)
        for key in ("supplier_lead_time_days", "supplier_lead_time_sd",
                    "supplier_moq", "supplier_order_multiple"):
            sku.pop(key, None)
        row = self.metrics(300, sku=sku)
        self.assertEqual(row["lead_time_days"], 14)
        self.assertAlmostEqual(row["lead_time_sd"], 2.0)

    def test_metrics_moq_pack_reflected(self):
        row = self.metrics(0, sku=make_sku(moq=100, pack_size=50))
        self.assertEqual(row["moq"], 100)
        self.assertEqual(row["pack_size"], 50)
        self.assertGreaterEqual(row["suggested_qty"], 100)
        self.assertEqual(row["suggested_qty"] % 50, 0)
        self.assertAlmostEqual(row["suggested_cost"], row["suggested_qty"] * 1000.0)

    def test_metrics_annual_value(self):
        row = self.metrics(300)
        self.assertAlmostEqual(row["annual_value"], row["avg_daily"] * 365 * 2000.0, places=1)
        self.assertAlmostEqual(row["avg_daily"], 10.0, places=1)


class AnalysisDbTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "test.db")
        self.conn = db.init_db(self.db_path)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def seed(self):
        from backend import sample_data
        return sample_data.seed_sample_data(self.conn)

    def test_build_analysis_empty_db(self):
        analysis = optimizer.build_analysis(self.conn)
        self.assertEqual(analysis["summary"]["sku_count"], 0)
        self.assertEqual(analysis["rows"], [])
        self.assertEqual(analysis["alerts"], [])
        self.assertEqual(sum(analysis["matrix"].values()), 0)

    def test_build_analysis_seeded(self):
        self.seed()
        analysis = optimizer.build_analysis(self.conn)
        summary = analysis["summary"]
        self.assertEqual(len(analysis["rows"]), 60)
        self.assertEqual(summary["sku_count"], 60)
        self.assertEqual(sum(analysis["abc_counts"].values()), 60)
        self.assertEqual(sum(analysis["xyz_counts"].values()), 60)
        self.assertEqual(sum(analysis["matrix"].values()), 60)
        self.assertEqual(summary["alert_count"], len(analysis["alerts"]))
        risk_total = sum(summary[key] for key in (
            "critical_count", "high_count", "medium_count",
            "overstock_count", "low_count", "ok_count",
        ))
        self.assertEqual(risk_total, 60)

    def test_build_analysis_sorting_and_alert_keys(self):
        self.seed()
        analysis = optimizer.build_analysis(self.conn)
        orders = [optimizer.SEVERITY_ORDER[row["risk"]] for row in analysis["rows"]]
        self.assertEqual(orders, sorted(orders))
        for alert in analysis["alerts"]:
            for key in ("sku_id", "alert_type", "severity", "message",
                        "value", "threshold", "sku_code", "sku_name"):
                self.assertIn(key, alert)
            self.assertIn(alert["severity"], {"CRITICAL", "HIGH", "MEDIUM", "OVERSTOCK", "LOW"})

    def test_run_optimization_saves_alerts_params_audit(self):
        self.seed()
        analysis = optimizer.run_optimization(
            self.conn, {"service_level": 0.9}, actor="test")
        self.assertGreater(analysis["alerts_saved"], 0)
        self.assertEqual(analysis["alerts_saved"], analysis["summary"]["alert_count"])
        self.assertEqual(len(db.list_alerts(self.conn)), analysis["alerts_saved"])
        self.assertIsNotNone(db.get_setting(self.conn, "last_params"))
        actions = [row["action"] for row in db.list_audit(self.conn)]
        self.assertIn("optimize_run", actions)

    def test_saved_params(self):
        self.assertEqual(optimizer.saved_params(self.conn)["service_level"], 0.95)
        self.seed()
        optimizer.run_optimization(self.conn, {"service_level": 0.9, "target_days": 90})
        saved = optimizer.saved_params(self.conn)
        self.assertAlmostEqual(saved["service_level"], 0.9)
        self.assertEqual(saved["target_days"], 90)

    def test_group_order_suggestions(self):
        self.seed()
        analysis = optimizer.build_analysis(self.conn)
        groups = optimizer.group_order_suggestions(analysis)
        needed = [row for row in analysis["rows"] if row["needs_order"]]
        self.assertEqual(sum(g["item_count"] for g in groups), len(needed))
        self.assertEqual(
            sum(g["total_qty"] for g in groups),
            sum(row["suggested_qty"] for row in needed),
        )
        names = [g["supplier_name"] for g in groups]
        self.assertEqual(names, sorted(names))

    def test_create_draft_pos(self):
        self.seed()
        pos = optimizer.create_draft_pos(self.conn, actor="test")
        self.assertGreater(len(pos), 0)
        for po in pos:
            self.assertEqual(po["status"], "draft")
            self.assertTrue(po["po_number"].startswith("PO-"))
            self.assertGreater(po["total_qty"], 0)
            self.assertGreater(len(po["items"]), 0)
            expected = db.add_days(po["order_date"],
                                   (po.get("supplier") or {}).get("lead_time_days", 0))
            self.assertEqual(po["expected_date"], expected)

    def test_create_draft_pos_supplier_filter(self):
        self.seed()
        analysis = optimizer.build_analysis(self.conn)
        groups = optimizer.group_order_suggestions(analysis)
        self.assertGreater(len(groups), 0)
        supplier_id = groups[0]["supplier_id"]
        pos = optimizer.create_draft_pos(self.conn, supplier_id=supplier_id)
        self.assertGreater(len(pos), 0)
        self.assertTrue(all(po["supplier_id"] == supplier_id for po in pos))


if __name__ == "__main__":
    unittest.main(verbosity=2)
