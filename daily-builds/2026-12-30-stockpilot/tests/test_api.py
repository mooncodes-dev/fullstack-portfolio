import http.client
import io
import json
import re
import sys
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend import sample_data, server


class ApiTestCase(unittest.TestCase):
    """StockPilot API 및 보안 통합 테스트."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = str(Path(self.tmp.name) / "stockpilot-test.db")
        self.srv = server.make_server("127.0.0.1", 0, self.db_path)
        self.thread = threading.Thread(
            target=self.srv.serve_forever,
            daemon=True,
        )
        self.thread.start()
        self.port = self.srv.server_address[1]
        self.base = f"http://127.0.0.1:{self.port}"

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        self.thread.join(timeout=2)
        self.tmp.cleanup()

    def request(self, method, path, body=None, headers=None, raw_body=None):
        request_headers = dict(headers or {})
        data = raw_body
        if data is None and body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            request_headers.setdefault("Content-Type", "application/json")
        req = Request(
            self.base + path,
            data=data,
            headers=request_headers,
            method=method,
        )
        try:
            with urlopen(req, timeout=30) as response:
                raw = response.read()
                response_headers = dict(response.headers.items())
                status = response.status
        except HTTPError as exc:
            raw = exc.read()
            response_headers = dict(exc.headers.items())
            status = exc.code
        content_type = response_headers.get("Content-Type", "")
        if "json" in content_type.lower():
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload = raw
        else:
            payload = raw
        return status, payload, response_headers

    def seed(self):
        status, payload, _ = self.request("POST", "/api/sample/seed", body={})
        self.assertEqual(status, 200)
        self.assertTrue(payload["seeded"])
        return payload

    def json_request(self, method, path, body=None, headers=None):
        status, payload, response_headers = self.request(
            method, path, body=body, headers=headers
        )
        self.assertIsInstance(payload, dict)
        return status, payload, response_headers

    def seeded_sku(self):
        self.seed()
        status, payload, _ = self.request("GET", "/api/skus")
        self.assertEqual(status, 200)
        self.assertTrue(payload["items"])
        return payload["items"][0]

    def generated_po(self):
        self.seed()
        status, payload, _ = self.request(
            "POST", "/api/purchase-orders/generate", body={}
        )
        self.assertIn(status, (200, 201))
        self.assertGreaterEqual(payload["created"], 1)
        return payload["items"][0]

    def direct_request(self, method, path, headers=None, body=None):
        """Host 헤더를 포함한 저수준 HTTP 요청을 보낸다."""
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.putrequest(method, path, skip_host=True)
        for key, value in (headers or {}).items():
            conn.putheader(key, value)
        if body is not None:
            if isinstance(body, str):
                body = body.encode("utf-8")
            if not any(k.lower() == "content-length" for k in (headers or {})):
                conn.putheader("Content-Length", str(len(body)))
        conn.endheaders(body)
        response = conn.getresponse()
        raw = response.read()
        result_headers = dict(response.getheaders())
        status = response.status
        conn.close()
        content_type = result_headers.get("Content-Type", "")
        if "json" in content_type.lower():
            try:
                payload = json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                payload = raw
        else:
            payload = raw
        return status, payload, result_headers


class TestHealthAndSeed(ApiTestCase):
    def test_01_health_status_and_version(self):
        status, payload, _ = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["version"], "1.0.0")

    def test_02_empty_meta_counts(self):
        status, payload, _ = self.request("GET", "/api/meta")
        self.assertEqual(status, 200)
        self.assertFalse(payload["seeded"])
        self.assertTrue(all(value == 0 for value in payload["counts"].values()))

    def test_03_empty_meta_has_six_parameters(self):
        _, payload, _ = self.request("GET", "/api/meta")
        params = payload["params"]
        self.assertEqual(
            set(params),
            {
                "service_level",
                "review_period_days",
                "horizon_days",
                "target_days",
                "holding_rate",
                "order_cost",
            },
        )

    def test_04_empty_overview(self):
        status, payload, _ = self.request("GET", "/api/overview")
        self.assertEqual(status, 200)
        self.assertEqual(payload["summary"]["sku_count"], 0)
        self.assertEqual(payload["top_rows"], [])

    def test_05_seed_creates_sample(self):
        payload = self.seed()
        self.assertEqual(payload["skus"], 60)
        self.assertGreaterEqual(payload["critical"], 1)

    def test_06_seed_is_idempotent(self):
        self.seed()
        status, payload, _ = self.request("POST", "/api/sample/seed", body={})
        self.assertEqual(status, 200)
        self.assertFalse(payload["seeded"])
        self.assertEqual(payload["reason"], "already_seeded")

    def test_07_reset_reseeds_data(self):
        status, payload, _ = self.request("POST", "/api/sample/reset", body={})
        self.assertEqual(status, 200)
        self.assertTrue(payload["seeded"])
        _, meta, _ = self.request("GET", "/api/meta")
        self.assertEqual(meta["counts"]["skus"], 60)

    def test_08_seeded_meta_counts_keys(self):
        self.seed()
        _, payload, _ = self.request("GET", "/api/meta")
        self.assertTrue(payload["seeded"])
        self.assertEqual(
            set(payload["counts"]),
            {
                "skus",
                "suppliers",
                "channels",
                "warehouses",
                "sales_rows",
                "purchase_orders",
                "alerts",
            },
        )

    def test_09_seeded_sku_list_shape(self):
        self.seed()
        status, payload, _ = self.request("GET", "/api/skus")
        self.assertEqual(status, 200)
        self.assertEqual(payload["total"], 60)
        for key in ("supplier_name", "channel_name", "on_hand"):
            self.assertIn(key, payload["items"][0])


class TestSkuCrud(ApiTestCase):
    def test_10_create_sku_and_fetch_detail(self):
        self.seed()
        status, created, _ = self.request(
            "POST",
            "/api/skus",
            body={"sku_code": "API-NEW-1", "name": "API 테스트 상품"},
        )
        self.assertEqual(status, 201)
        sku = created["item"]
        self.assertEqual(sku["sku_code"], "API-NEW-1")
        status, detail, _ = self.request("GET", f"/api/skus/{sku['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(len(detail["series"]), 90)
        self.assertIsInstance(detail["inventory"], list)
        self.assertTrue(
            detail["analysis"] is None or isinstance(detail["analysis"], dict)
        )

    def test_11_create_sku_requires_fields(self):
        status, payload, _ = self.request("POST", "/api/skus", body={"name": "누락"})
        self.assertEqual(status, 422)
        self.assertEqual(payload["error"], "validation_error")

    def test_12_duplicate_sku_code_rejected(self):
        self.seed()
        status, listing, _ = self.request("GET", "/api/skus")
        self.assertEqual(status, 200)
        sku = listing["items"][0]
        status, payload, _ = self.request(
            "POST",
            "/api/skus",
            body={"sku_code": sku["sku_code"], "name": "중복 상품"},
        )
        self.assertEqual(status, 422)

    def test_13_update_sku_partial(self):
        self.seed()
        _, listing, _ = self.request("GET", "/api/skus")
        sku = listing["items"][0]
        status, payload, _ = self.request(
            "PUT",
            f"/api/skus/{sku['id']}",
            body={"name": "수정된 상품명"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["item"]["name"], "수정된 상품명")

    def test_14_update_missing_sku(self):
        status, payload, _ = self.request(
            "PUT", "/api/skus/99999999", body={"name": "없는 상품"}
        )
        self.assertEqual(status, 404)

    def test_15_delete_sku_soft_delete(self):
        self.seed()
        _, listing, _ = self.request("GET", "/api/skus")
        sku = listing["items"][0]
        status, payload, _ = self.request("DELETE", f"/api/skus/{sku['id']}")
        self.assertEqual(status, 200)
        self.assertTrue(payload["ok"])
        self.assertEqual(payload["deleted"], sku["id"])
        _, after, _ = self.request("GET", "/api/skus")
        self.assertEqual(after["total"], listing["total"] - 1)

    def test_16_missing_sku_get_put_delete(self):
        for method, body in (
            ("GET", None),
            ("PUT", {"name": "없음"}),
            ("DELETE", None),
        ):
            status, _, _ = self.request(method, "/api/skus/99999999", body=body)
            self.assertEqual(status, 404)


class TestReferenceCrud(ApiTestCase):
    def test_17_supplier_list_seed_count(self):
        self.seed()
        status, payload, _ = self.request("GET", "/api/suppliers")
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["items"]), 6)

    def test_18_supplier_create_update_delete(self):
        status, created, _ = self.request(
            "POST",
            "/api/suppliers",
            body={"name": "API 공급사", "lead_time_days": 9},
        )
        self.assertEqual(status, 201)
        supplier_id = created["item"]["id"]
        status, updated, _ = self.request(
            "PUT",
            f"/api/suppliers/{supplier_id}",
            body={"name": "수정 공급사"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["item"]["name"], "수정 공급사")
        status, deleted, _ = self.request(
            "DELETE", f"/api/suppliers/{supplier_id}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(deleted["deleted"], supplier_id)

    def test_19_referenced_supplier_cannot_be_deleted(self):
        self.seed()
        _, suppliers, _ = self.request("GET", "/api/suppliers")
        status, payload, _ = self.request(
            "DELETE", f"/api/suppliers/{suppliers['items'][0]['id']}"
        )
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"], "supplier_in_use")

    def test_20_channel_and_warehouse_counts(self):
        self.seed()
        status, channels, _ = self.request("GET", "/api/channels")
        self.assertEqual(status, 200)
        self.assertEqual(len(channels["items"]), 3)
        status, warehouses, _ = self.request("GET", "/api/warehouses")
        self.assertEqual(status, 200)
        self.assertEqual(len(warehouses["items"]), 2)


class TestForecastAndOptimization(ApiTestCase):
    def test_21_forecast_default_horizon(self):
        self.seed()
        status, payload, _ = self.request("GET", "/api/forecast?horizon=14")
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["items"]), 60)
        for item in payload["items"]:
            self.assertEqual(len(item["forecast"]), 14)
            self.assertEqual(len(item["ci_lower"]), 14)
            self.assertEqual(len(item["ci_upper"]), 14)
            for lower, point, upper in zip(
                item["ci_lower"], item["forecast"], item["ci_upper"]
            ):
                self.assertLessEqual(lower, point)
                self.assertLessEqual(point, upper)
        self.assertIn("method_counts", payload["summary"])

    def test_22_forecast_ses_seven_days(self):
        self.seed()
        status, payload, _ = self.request(
            "GET", "/api/forecast?horizon=7&method=ses"
        )
        self.assertEqual(status, 200)
        self.assertTrue(all(len(item["forecast"]) == 7 for item in payload["items"]))
        self.assertTrue(
            all(item["method"] in ("SES", "ZERO") for item in payload["items"])
        )

    def test_23_forecast_invalid_horizon(self):
        status, payload, _ = self.request("GET", "/api/forecast?horizon=5")
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "bad_request")

    def test_24_forecast_invalid_method(self):
        status, payload, _ = self.request(
            "GET", "/api/forecast?method=bogus"
        )
        self.assertEqual(status, 400)

    def test_25_forecast_run_post(self):
        self.seed()
        status, payload, _ = self.request(
            "POST", "/api/forecast/run", body={}
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["items"]), 60)

    def test_26_optimize_get_structure_and_order(self):
        self.seed()
        status, payload, _ = self.request("GET", "/api/optimize")
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["rows"]), 60)
        self.assertIn("summary", payload)
        self.assertIn("alerts", payload)
        self.assertEqual(payload["alerts_saved"], 0)
        severity_order = {
            "CRITICAL": 0,
            "HIGH": 1,
            "MEDIUM": 2,
            "OVERSTOCK": 3,
            "LOW": 4,
            "OK": 5,
        }
        ranks = [severity_order[row["risk"]] for row in payload["rows"]]
        self.assertEqual(ranks, sorted(ranks))

    def test_27_optimize_run_saves_alerts(self):
        self.seed()
        status, payload, _ = self.request(
            "POST",
            "/api/optimize/run",
            body={"service_level": 0.98},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["alerts_saved"], len(payload["alerts"]))
        self.assertGreater(payload["alerts_saved"], 0)
        self.assertEqual(payload["params"]["service_level"], 0.98)
        _, alerts, _ = self.request("GET", "/api/alerts")
        self.assertGreater(alerts["total"], 0)

    def test_28_optimize_query_parameter_override(self):
        self.seed()
        status, payload, _ = self.request(
            "GET", "/api/optimize?service_level=0.8"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["params"]["service_level"], 0.8)

    def test_29_optimize_bad_numeric_query(self):
        self.seed()
        status, payload, _ = self.request(
            "GET", "/api/optimize?service_level=abc"
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "bad_request")

    def test_30_abcxyz_counts_and_matrix(self):
        self.seed()
        status, payload, _ = self.request("GET", "/api/abcxyz")
        self.assertEqual(status, 200)
        self.assertEqual(len(payload["items"]), 60)
        self.assertEqual(sum(payload["abc_counts"].values()), 60)
        self.assertEqual(sum(payload["xyz_counts"].values()), 60)
        self.assertEqual(set(payload["matrix"]), {
            "AX", "AY", "AZ", "BX", "BY", "BZ", "CX", "CY", "CZ"
        })
        self.assertEqual(sum(payload["matrix"].values()), 60)
        self.assertTrue(
            all(item["abc_class"] in ("A", "B", "C") for item in payload["items"])
        )
        self.assertTrue(
            all(item["xyz_class"] in ("X", "Y", "Z") for item in payload["items"])
        )

    def test_31_alert_list_and_severity_filter(self):
        self.seed()
        self.request("POST", "/api/optimize/run", body={})
        status, all_alerts, _ = self.request("GET", "/api/alerts")
        self.assertEqual(status, 200)
        self.assertGreater(all_alerts["total"], 0)
        status, critical, _ = self.request(
            "GET", "/api/alerts?severity=CRITICAL"
        )
        self.assertEqual(status, 200)
        self.assertTrue(
            all(item["severity"] == "CRITICAL" for item in critical["items"])
        )
        status, unacked, _ = self.request(
            "GET", "/api/alerts?acknowledged=0"
        )
        self.assertEqual(status, 200)
        self.assertTrue(all(item["acknowledged"] == 0 for item in unacked["items"]))

    def test_32_ack_alert_and_filter_acknowledged(self):
        self.seed()
        self.request("POST", "/api/optimize/run", body={})
        _, alerts, _ = self.request("GET", "/api/alerts")
        alert_id = alerts["items"][0]["id"]
        status, payload, _ = self.request(
            "POST", f"/api/alerts/{alert_id}/ack", body={}
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["item"]["acknowledged"], 1)
        status, filtered, _ = self.request(
            "GET", "/api/alerts?acknowledged=1"
        )
        self.assertEqual(status, 200)
        self.assertTrue(
            any(item["id"] == alert_id for item in filtered["items"])
        )

    def test_33_ack_missing_alert(self):
        status, _, _ = self.request(
            "POST", "/api/alerts/99999999/ack", body={}
        )
        self.assertEqual(status, 404)


class TestPurchaseOrders(ApiTestCase):
    def test_34_create_purchase_order(self):
        sku = self.seeded_sku()
        _, suppliers, _ = self.request("GET", "/api/suppliers")
        status, payload, _ = self.request(
            "POST",
            "/api/purchase-orders",
            body={
                "supplier_id": suppliers["items"][0]["id"],
                "items": [
                    {
                        "sku_id": sku["id"],
                        "qty": 7,
                        "unit_cost": 12.5,
                        "reason": "통합 테스트",
                    }
                ],
            },
        )
        self.assertEqual(status, 201)
        po = payload["item"]
        self.assertEqual(po["status"], "draft")
        self.assertEqual(po["total_qty"], 7)
        self.assertAlmostEqual(po["total_cost"], 87.5)
        self.assertRegex(po["po_number"], r"^PO-\d{8}-001$")

    def test_35_purchase_order_invalid_supplier(self):
        sku = self.seeded_sku()
        status, _, _ = self.request(
            "POST",
            "/api/purchase-orders",
            body={
                "supplier_id": 99999999,
                "items": [{"sku_id": sku["id"], "qty": 1}],
            },
        )
        self.assertEqual(status, 422)

    def test_36_purchase_order_empty_items(self):
        self.seed()
        _, suppliers, _ = self.request("GET", "/api/suppliers")
        status, _, _ = self.request(
            "POST",
            "/api/purchase-orders",
            body={"supplier_id": suppliers["items"][0]["id"], "items": []},
        )
        self.assertEqual(status, 422)

    def test_37_purchase_order_zero_quantity(self):
        sku = self.seeded_sku()
        _, suppliers, _ = self.request("GET", "/api/suppliers")
        status, _, _ = self.request(
            "POST",
            "/api/purchase-orders",
            body={
                "supplier_id": suppliers["items"][0]["id"],
                "items": [{"sku_id": sku["id"], "qty": 0}],
            },
        )
        self.assertEqual(status, 422)

    def test_38_generate_purchase_orders(self):
        self.seed()
        status, payload, _ = self.request(
            "POST", "/api/purchase-orders/generate", body={}
        )
        self.assertEqual(status, 201)
        self.assertGreaterEqual(payload["created"], 1)
        self.assertTrue(all(po["status"] == "draft" for po in payload["items"]))

    def test_39_generate_purchase_orders_increments_number(self):
        self.seed()
        _, first, _ = self.request(
            "POST", "/api/purchase-orders/generate", body={}
        )
        _, second, _ = self.request(
            "POST", "/api/purchase-orders/generate", body={}
        )
        self.assertTrue(first["items"])
        self.assertTrue(second["items"])
        first_number = first["items"][0]["po_number"]
        second_number = second["items"][0]["po_number"]
        self.assertNotEqual(first_number, second_number)

    def test_40_purchase_order_list_and_detail(self):
        po = self.generated_po()
        status, listing, _ = self.request("GET", "/api/purchase-orders")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(listing["total"], 1)
        listed = next(item for item in listing["items"] if item["id"] == po["id"])
        self.assertIn("item_count", listed)
        status, detail, _ = self.request(
            "GET", f"/api/purchase-orders/{po['id']}"
        )
        self.assertEqual(status, 200)
        self.assertTrue(detail["item"]["items"])
        for key in ("sku_code", "sku_name", "qty", "line_total", "reason"):
            self.assertIn(key, detail["item"]["items"][0])

    def test_41_purchase_order_status_transitions(self):
        po = self.generated_po()
        for new_status in ("issued", "confirmed", "received"):
            status, payload, _ = self.request(
                "PATCH",
                f"/api/purchase-orders/{po['id']}",
                body={"status": new_status},
            )
            self.assertEqual(status, 200)
            self.assertEqual(payload["item"]["status"], new_status)
        status, payload, _ = self.request(
            "PATCH",
            f"/api/purchase-orders/{po['id']}",
            body={"status": "issued"},
        )
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"], "invalid_transition")

    def test_42_invalid_purchase_order_transitions(self):
        po = self.generated_po()
        self.request(
            "PATCH",
            f"/api/purchase-orders/{po['id']}",
            body={"status": "issued"},
        )
        status, payload, _ = self.request(
            "PATCH",
            f"/api/purchase-orders/{po['id']}",
            body={"status": "draft"},
        )
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"], "invalid_transition")

    def test_43_missing_purchase_order_patch(self):
        status, _, _ = self.request(
            "PATCH",
            "/api/purchase-orders/99999999",
            body={"status": "issued"},
        )
        self.assertEqual(status, 404)

    def test_44_unknown_purchase_order_status(self):
        po = self.generated_po()
        status, _, _ = self.request(
            "PATCH",
            f"/api/purchase-orders/{po['id']}",
            body={"status": "unknown"},
        )
        self.assertEqual(status, 422)

    def test_45_draft_purchase_order_delete(self):
        po = self.generated_po()
        status, payload, _ = self.request(
            "DELETE", f"/api/purchase-orders/{po['id']}"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["deleted"], po["id"])

    def test_46_issued_purchase_order_cannot_delete(self):
        po = self.generated_po()
        self.request(
            "PATCH",
            f"/api/purchase-orders/{po['id']}",
            body={"status": "issued"},
        )
        status, payload, _ = self.request(
            "DELETE", f"/api/purchase-orders/{po['id']}"
        )
        self.assertEqual(status, 409)
        self.assertEqual(payload["error"], "not_draft")


class TestExports(ApiTestCase):
    def test_47_forecast_csv_headers_and_bom(self):
        self.seed()
        status, payload, headers = self.request(
            "GET", "/api/export/forecast.csv"
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload.startswith(b"\xef\xbb\xbf"))
        self.assertIn("text/csv", headers["Content-Type"])
        self.assertIn("attachment", headers["Content-Disposition"])

    def test_48_other_csv_exports(self):
        self.seed()
        self.request("POST", "/api/optimize/run", body={})
        for endpoint in (
            "/api/export/orders.csv",
            "/api/export/alerts.csv",
            "/api/export/inventory.csv",
        ):
            with self.subTest(endpoint=endpoint):
                status, payload, _ = self.request("GET", endpoint)
                self.assertEqual(status, 200)
                self.assertTrue(payload.startswith(b"\xef\xbb\xbf"))
                self.assertGreater(len(payload), 3)

    def test_49_workbook_xlsx_valid_and_six_sheets(self):
        self.seed()
        status, payload, _ = self.request(
            "GET", "/api/export/workbook.xlsx"
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload[:2], b"PK")
        archive = zipfile.ZipFile(io.BytesIO(payload))
        self.assertIsNone(archive.testzip())
        workbook = archive.read("xl/workbook.xml").decode("utf-8")
        self.assertEqual(workbook.count("<sheet "), 6)

    def test_50_purchase_order_html_export(self):
        po = self.generated_po()
        status, payload, headers = self.request(
            "GET", f"/api/purchase-orders/{po['id']}/export.html"
        )
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        document = payload.decode("utf-8")
        self.assertIn("<!doctype html>", document.lower())
        self.assertIn(po["po_number"], document)
        self.assertNotIn("<script", document.lower())

    def test_51_purchase_order_xlsx_export(self):
        po = self.generated_po()
        status, payload, _ = self.request(
            "GET", f"/api/purchase-orders/{po['id']}/export.xlsx"
        )
        self.assertEqual(status, 200)
        archive = zipfile.ZipFile(io.BytesIO(payload))
        self.assertIsNone(archive.testzip())

    def test_52_purchase_order_csv_export(self):
        po = self.generated_po()
        status, payload, _ = self.request(
            "GET", f"/api/purchase-orders/{po['id']}/export.csv"
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload.startswith(b"\xef\xbb\xbf"))
        self.assertIn(po["po_number"].encode("utf-8"), payload)

    def test_53_missing_purchase_order_export(self):
        for extension in ("html", "xlsx", "csv"):
            with self.subTest(extension=extension):
                status, _, _ = self.request(
                    "GET",
                    f"/api/purchase-orders/99999999/export.{extension}",
                )
                self.assertEqual(status, 404)


class TestImportsSamplesAndAudit(ApiTestCase):
    def test_54_sales_import_creates_sku_and_channel(self):
        self.seed()
        _, listing, _ = self.request("GET", "/api/skus")
        existing_code = listing["items"][0]["sku_code"]
        csv_text = (
            "\ufeff상품코드,판매일,채널,수량,매출액,상품명\r\n"
            f"API-IMPORT-1,2026-01-01,신규채널,2,300,신규 업로드 상품\r\n"
            f"{existing_code},2026-01-01,스마트스토어,3,450,기존 상품\r\n"
        )
        status, payload, _ = self.request(
            "POST",
            "/api/import/sales",
            raw_body=csv_text.encode("utf-8"),
            headers={"Content-Type": "text/csv"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["total_rows"], 2)
        self.assertEqual(payload["inserted"] + payload["updated"], 2)
        self.assertGreaterEqual(payload["inserted"], 1)
        self.assertIn("API-IMPORT-1", payload["created_skus"])
        self.assertIn("신규채널", payload["created_channels"])

        # 같은 CSV를 다시 업로드하면 두 행 모두 기존 판매 이력의 갱신이어야 한다(upsert 검증).
        status, payload, _ = self.request(
            "POST",
            "/api/import/sales",
            raw_body=csv_text.encode("utf-8"),
            headers={"Content-Type": "text/csv"},
        )
        self.assertEqual(status, 200)
        self.assertEqual(payload["total_rows"], 2)
        self.assertEqual(payload["inserted"], 0)
        self.assertEqual(payload["updated"], 2)

        _, after, _ = self.request("GET", "/api/skus")
        self.assertEqual(after["total"], 61)
    def test_55_sales_import_reports_bad_rows(self):
        csv_text = (
            "상품코드,판매일,수량\r\n"
            "BAD-1,2026-01-01,-2\r\n"
            "BAD-2,날짜오류,1\r\n"
        )
        status, payload, _ = self.request(
            "POST",
            "/api/import/sales",
            raw_body=csv_text.encode("utf-8"),
            headers={"Content-Type": "text/csv"},
        )
        self.assertEqual(status, 200)
        self.assertGreater(len(payload["errors"]), 0)

    def test_56_empty_sales_import_rejected(self):
        status, _, _ = self.request(
            "POST",
            "/api/import/sales",
            raw_body=b"",
            headers={"Content-Type": "text/csv"},
        )
        self.assertEqual(status, 422)

    def test_57_inventory_import_unknown_sku_error(self):
        sku = self.seeded_sku()
        csv_text = (
            "\ufeff상품코드,창고,재고수량,입고예정,기준일\r\n"
            f"{sku['sku_code']},API 창고,12,2,2026-01-01\r\n"
            "UNKNOWN-API-SKU,API 창고,4,0,2026-01-01\r\n"
        )
        status, payload, _ = self.request(
            "POST",
            "/api/import/inventory",
            raw_body=csv_text.encode("utf-8"),
            headers={"Content-Type": "text/csv"},
        )
        self.assertEqual(status, 200)
        self.assertGreaterEqual(payload["inserted"], 1)
        self.assertTrue(payload["errors"])

    def test_58_inventory_import_rejects_json_type(self):
        status, payload, _ = self.request(
            "POST",
            "/api/import/inventory",
            body={},
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"], "unsupported_media_type")

    def test_59_seed_again_after_sample_data(self):
        self.seed()
        status, payload, _ = self.request("POST", "/api/sample/seed", body={})
        self.assertEqual(status, 200)
        self.assertFalse(payload["seeded"])

    def test_60_sample_downloads(self):
        status, sales, _ = self.request("GET", "/api/samples/sales.csv")
        self.assertEqual(status, 200)
        self.assertTrue(sales.startswith(b"\xef\xbb\xbf"))
        self.assertIn("상품코드".encode("utf-8"), sales)
        status, inventory, _ = self.request(
            "GET", "/api/samples/inventory.csv"
        )
        self.assertEqual(status, 200)
        self.assertTrue(inventory.startswith(b"\xef\xbb\xbf"))

    def test_61_audit_log_and_limit(self):
        self.seed()
        self.request("POST", "/api/optimize/run", body={})
        self.request("POST", "/api/purchase-orders/generate", body={})
        status, payload, _ = self.request("GET", "/api/audit")
        self.assertEqual(status, 200)
        self.assertTrue(payload["items"])
        status, limited, _ = self.request("GET", "/api/audit?limit=1")
        self.assertEqual(status, 200)
        self.assertLessEqual(len(limited["items"]), 1)


class TestSecurityAndRouting(ApiTestCase):
    def test_62_security_headers(self):
        status, _, headers = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        normalized = {key.lower(): value for key, value in headers.items()}
        self.assertIn("content-security-policy", normalized)
        self.assertIn("x-content-type-options", normalized)
        self.assertIn("x-frame-options", normalized)
        self.assertIn("referrer-policy", normalized)
        self.assertIn("permissions-policy", normalized)
        self.assertIn("default-src 'self'", normalized["content-security-policy"])
        self.assertIn("script-src 'self'", normalized["content-security-policy"])
        self.assertEqual(normalized["x-content-type-options"], "nosniff")
        self.assertEqual(normalized["x-frame-options"], "DENY")
        self.assertEqual(normalized["referrer-policy"], "no-referrer")

    def test_63_host_spoof_is_forbidden(self):
        status, payload, _ = self.direct_request(
            "GET",
            "/api/health",
            headers={"Host": "evil.example"},
        )
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"], "forbidden_host")

    def test_64_origin_mismatch_is_forbidden(self):
        status, payload, _ = self.request(
            "POST",
            "/api/sample/seed",
            body={},
            headers={"Origin": "http://evil.example"},
        )
        self.assertEqual(status, 403)
        self.assertEqual(payload["error"], "forbidden_origin")

    def test_65_same_origin_write_is_allowed(self):
        status, payload, _ = self.request(
            "POST",
            "/api/sample/seed",
            body={},
            headers={"Origin": self.base},
        )
        self.assertEqual(status, 200)
        self.assertTrue(payload["seeded"])

    def test_66_json_endpoint_rejects_text_plain(self):
        status, payload, _ = self.request(
            "POST",
            "/api/skus",
            raw_body=b'{"sku_code":"X","name":"X"}',
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"], "unsupported_media_type")

    def test_67_oversized_declared_body_rejected(self):
        status, payload, _ = self.direct_request(
            "POST",
            "/api/sample/seed",
            headers={
                "Host": f"127.0.0.1:{self.port}",
                "Content-Type": "application/json",
                "Content-Length": "6000000",
            },
            body=b"{}",
        )
        self.assertEqual(status, 413)
        self.assertEqual(payload["error"], "body_too_large")

    def test_68_path_traversal_and_unlisted_files(self):
        for path in (
            "/../backend/db.py",
            "/%2e%2e/backend/server.py",
            "/frontend/app.js",
        ):
            with self.subTest(path=path):
                status, _, _ = self.request("GET", path)
                self.assertEqual(status, 404)

    def test_69_unknown_route_and_method_mismatch(self):
        status, payload, _ = self.request("GET", "/api/nope")
        self.assertEqual(status, 404)
        status, payload, _ = self.request("DELETE", "/api/health")
        self.assertEqual(status, 405)
        status, payload, _ = self.request("POST", "/api/overview", body={})
        self.assertEqual(status, 405)

    def test_70_invalid_json_body(self):
        status, payload, _ = self.request(
            "PUT",
            "/api/skus/1",
            raw_body=b"{invalid",
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(status, 400)
        self.assertEqual(payload["error"], "invalid_json")
    def test_71_put_wrong_content_type(self):
        status, payload, _ = self.request(
            "PUT",
            "/api/skus/1",
            raw_body=b"name=invalid",
            headers={"Content-Type": "text/plain"},
        )
        self.assertEqual(status, 415)
        self.assertEqual(payload["error"], "unsupported_media_type")

    def test_72_static_file_allowlist(self):
        expected_types = {
            "/": "text/html",
            "/styles.css": "text/css",
            "/app.js": "javascript",
            "/favicon.svg": "svg",
        }
        for path, marker in expected_types.items():
            with self.subTest(path=path):
                status, _, headers = self.request("GET", path)
                self.assertEqual(status, 200)
                self.assertIn(marker, headers["Content-Type"].lower())

    def test_73_error_response_does_not_expose_stack_or_paths(self):
        status, payload, _ = self.request("GET", "/api/nope")
        self.assertEqual(status, 404)
        self.assertTrue(set(payload).issubset({"error", "message", "details"}))
        serialized = json.dumps(payload, ensure_ascii=False).lower()
        self.assertNotIn("traceback", serialized)
        self.assertNotIn("backend/", serialized)
        self.assertNotIn("site-packages", serialized)


if __name__ == "__main__":
    unittest.main(verbosity=2)
