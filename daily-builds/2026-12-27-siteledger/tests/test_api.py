"""SiteLedger HTTP API 통합 테스트."""

from __future__ import annotations

import http.client
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import server  # noqa: E402


class ApiTestCase(unittest.TestCase):
    """임시 DB와 임의 포트로 실제 HTTP 서버를 기동해 검증한다."""

    _counter = 0

    @classmethod
    def setUpClass(cls) -> None:
        cls._tmpdir = tempfile.TemporaryDirectory()
        db_path = os.path.join(cls._tmpdir.name, "test.db")
        cls.server = server.make_server("127.0.0.1", 0, db_path)
        cls.port = cls.server.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(
            target=cls.server.serve_forever, daemon=True
        )
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls._tmpdir.cleanup()

    # ---------- HTTP helpers ----------
    def request(self, method, path, body=None, raw=False, raw_body=None):
        """(status, headers(dict, lower-case keys), parsed-or-bytes) 반환."""
        data = None
        headers = {}
        if raw_body is not None:
            data = raw_body if isinstance(raw_body, bytes) else raw_body.encode()
            headers["Content-Type"] = "application/json"
        elif body is not None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(
            self.base + path, data=data, headers=headers, method=method
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                status, resp_headers, payload = resp.status, resp.headers, resp.read()
        except urllib.error.HTTPError as exc:
            status, resp_headers, payload = exc.code, exc.headers, exc.read()
        header_dict = {k.lower(): v for k, v in resp_headers.items()}
        if raw:
            return status, header_dict, payload
        try:
            parsed = json.loads(payload.decode("utf-8")) if payload else {}
        except (UnicodeDecodeError, json.JSONDecodeError):
            parsed = payload
        return status, header_dict, parsed

    def assert_security_headers(self, headers):
        self.assertIn("default-src 'self'", headers.get("content-security-policy", ""))
        self.assertEqual(headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(headers.get("x-frame-options"), "DENY")
        self.assertEqual(headers.get("referrer-policy"), "no-referrer")

    def unique_code(self, prefix="P"):
        type(self)._counter += 1
        return f"{prefix}-{type(self)._counter:04d}"

    def create_project(self, **overrides):
        payload = {
            "code": self.unique_code("TEST"),
            "name": "테스트 프로젝트",
            "client": "테스트 발주처",
            "site": "서울",
            "kind": "상업공간 인테리어",
            "contract_amount": 100_000_000,
            "start_date": "2026-01-05",
            "vat_rate": 0.1,
            "overhead_rate": 0.06,
            "profit_rate": 0.05,
            "contingency_rate": 0.03,
            "work_weekdays": [1, 2, 3, 4, 5, 6],
            "holidays": [],
            "note": "",
        }
        payload.update(overrides)
        status, _, data = self.request("POST", "/api/projects", payload)
        self.assertEqual(status, 201, data)
        return data["project"]

    def load_sample(self, key="cafe_interior"):
        status, _, data = self.request("POST", f"/api/samples/{key}/load", {})
        self.assertEqual(status, 201, data)
        return data

    def create_bom(self, project_id, **overrides):
        payload = {
            "zone": "홀", "trade": "목공사", "code": self.unique_code("BOM"),
            "name": "벽체 패널", "spec": "12T", "unit": "m²",
            "calc_type": "area", "length_mm": 1000, "width_mm": 1000,
            "height_mm": 0, "count": 2, "manual_qty": 0,
            "waste_rate": 0.05, "unit_price": 30000, "note": "",
        }
        payload.update(overrides)
        status, _, data = self.request(
            "POST", f"/api/projects/{project_id}/bom", payload
        )
        self.assertEqual(status, 201, data)
        return data["item"]

    def create_task(self, project_id, code, **overrides):
        payload = {
            "code": code, "name": f"작업 {code}", "trade": "건축",
            "duration_days": 3, "progress_pct": 0, "status": "planned",
            "assignee": "담당자", "crew_size": 2, "note": "",
        }
        payload.update(overrides)
        status, _, data = self.request(
            "POST", f"/api/projects/{project_id}/schedule/tasks", payload
        )
        self.assertEqual(status, 201, data)
        return data["item"]

    def create_vo(self, project_id, **overrides):
        payload = {
            "vo_no": self.unique_code("VO"), "title": "추가 공사",
            "reason": "발주처 요청", "requested_by": "발주처",
            "status": "submitted", "submitted_date": "2026-01-10",
            "decided_date": None, "schedule_impact_days": 2,
            "items": [{
                "kind": "add", "name": "추가 패널", "spec": "12T",
                "unit": "m²", "qty": 2, "unit_price": 1000,
                "baseline_qty": 0, "baseline_unit_price": 0,
            }],
            "note": "",
        }
        payload.update(overrides)
        status, _, data = self.request(
            "POST", f"/api/projects/{project_id}/change-orders", payload
        )
        self.assertEqual(status, 201, data)
        return data["item"]

    # ---------- health / static / errors ----------
    def test_health(self):
        status, headers, data = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["version"], "1.0.0")
        self.assertEqual(data["db"], "ok")
        self.assert_security_headers(headers)

    def test_static_files_and_content_types(self):
        cases = [
            ("/", "text/html"), ("/index.html", "text/html"),
            ("/styles.css", "text/css"), ("/app.js", "javascript"),
            ("/favicon.svg", "image/svg+xml"),
        ]
        for path, expected in cases:
            with self.subTest(path=path):
                status, headers, body = self.request("GET", path, raw=True)
                self.assertEqual(status, 200)
                self.assertIn(expected, headers.get("content-type", ""))
                self.assertGreater(len(body), 0)
                self.assert_security_headers(headers)

    def test_static_traversal_404(self):
        for path in ("/%2e%2e/backend/server.py", "/..%2fbackend%2fserver.py"):
            status, headers, data = self.request("GET", path)
            self.assertEqual(status, 404)
            self.assertEqual(data["error"]["code"], "NOT_FOUND")
            self.assert_security_headers(headers)

    def test_unknown_path_404(self):
        status, headers, data = self.request("GET", "/no-such-page")
        self.assertEqual(status, 404)
        self.assertEqual(data["error"]["code"], "NOT_FOUND")
        self.assert_security_headers(headers)

    def test_unknown_api_404(self):
        status, _, data = self.request("GET", "/api/no-such-resource")
        self.assertEqual(status, 404)
        self.assertEqual(data["error"]["code"], "NOT_FOUND")

    def test_method_not_allowed_405_with_allow(self):
        status, headers, data = self.request("DELETE", "/api/health")
        self.assertEqual(status, 405)
        self.assertIn("GET", headers.get("allow", ""))
        self.assertEqual(data["error"]["code"], "METHOD_NOT_ALLOWED")

    def test_invalid_json_400(self):
        status, _, data = self.request(
            "POST", "/api/projects", raw_body="{not-json"
        )
        self.assertEqual(status, 400)
        self.assertEqual(data["error"]["code"], "VALIDATION_ERROR")

    def test_missing_project_404(self):
        status, _, data = self.request("GET", "/api/projects/999999999")
        self.assertEqual(status, 404)
        self.assertEqual(data["error"]["code"], "NOT_FOUND")

    def test_payload_too_large_413(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.putrequest("POST", "/api/projects")
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", "5000001")
            conn.endheaders()
            resp = conn.getresponse()
            body = resp.read()
            self.assertEqual(resp.status, 413, body)
            self.assertEqual(
                json.loads(body)["error"]["code"], "PAYLOAD_TOO_LARGE"
            )
        finally:
            conn.close()

    def test_concurrent_gets(self):
        def fetch(_):
            return self.request("GET", "/api/health")[0]
        with ThreadPoolExecutor(max_workers=5) as pool:
            results = list(pool.map(fetch, range(10)))
        self.assertEqual(results, [200] * 10)

    # ---------- samples ----------
    def test_list_samples(self):
        status, _, data = self.request("GET", "/api/samples")
        self.assertEqual(status, 200)
        keys = [s["key"] for s in data["samples"]]
        self.assertEqual(
            keys,
            ["cafe_interior", "apartment_remodel", "neighborhood_building"],
        )
        for sample in data["samples"]:
            self.assertIn("counts", sample)
            for key in ("bom_items", "unit_prices", "schedule_tasks",
                        "schedule_deps", "change_orders", "risks", "vendors"):
                self.assertIn(key, sample["counts"])

    def test_load_cafe_sample_counts(self):
        data = self.load_sample()
        pid = data["project_id"]
        self.assertIn("project", data)
        self.assertIn("summary", data)
        _, _, bom = self.request("GET", f"/api/projects/{pid}/bom")
        self.assertEqual(len(bom["items"]), 36)
        _, _, schedule = self.request("GET", f"/api/projects/{pid}/schedule")
        self.assertEqual(len(schedule["tasks"]), 20)
        _, _, vos = self.request("GET", f"/api/projects/{pid}/change-orders")
        self.assertEqual(len(vos["items"]), 4)
        _, _, risks = self.request("GET", f"/api/projects/{pid}/risks")
        self.assertEqual(len(risks["items"]), 6)
        _, _, vendors = self.request("GET", f"/api/projects/{pid}/vendors")
        self.assertGreaterEqual(len(vendors["items"]), 6)

    def test_load_missing_sample_404(self):
        status, _, data = self.request("POST", "/api/samples/nope/load", {})
        self.assertEqual(status, 404)
        self.assertEqual(data["error"]["code"], "NOT_FOUND")

    # ---------- projects ----------
    def test_create_project_auto_code(self):
        status, _, data = self.request(
            "POST", "/api/projects",
            {"name": "자동 코드 프로젝트", "kind": "주거 리모델링"},
        )
        self.assertEqual(status, 201, data)
        self.assertTrue(data["project"]["code"])
        self.assertTrue(data["project"]["code"].startswith("P-"))

    def test_list_projects_includes_kpi(self):
        project = self.create_project()
        status, _, data = self.request("GET", "/api/projects")
        self.assertEqual(status, 200)
        found = [p for p in data["items"] if p["id"] == project["id"]]
        self.assertEqual(len(found), 1)
        self.assertIn("kpi", found[0])

    def test_project_detail_kpi_keys(self):
        project = self.create_project()
        status, _, data = self.request("GET", f"/api/projects/{project['id']}")
        self.assertEqual(status, 200)
        self.assertEqual(data["project"]["id"], project["id"])
        for key in ("bom_total", "bom_item_count", "overhead_cost",
                    "profit_cost", "contingency_cost", "supply_amount", "vat",
                    "total_amount", "contract_amount", "contract_delta",
                    "approved_subtotal", "pending_subtotal", "revised_supply",
                    "revised_total", "vo_pending_count",
                    "schedule_duration_days", "critical_count",
                    "schedule_progress_pct", "risk_exposure", "risk_count",
                    "risk_high_count", "risk_tier"):
            self.assertIn(key, data["kpi"])

    def test_update_project(self):
        project = self.create_project()
        status, _, data = self.request(
            "PUT", f"/api/projects/{project['id']}",
            {"name": "수정된 이름", "contract_amount": 120_000_000},
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["project"]["name"], "수정된 이름")
        self.assertEqual(data["project"]["contract_amount"], 120_000_000)

    def test_delete_project_then_404(self):
        project = self.create_project()
        status, _, data = self.request(
            "DELETE", f"/api/projects/{project['id']}"
        )
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])
        status, _, _ = self.request("GET", f"/api/projects/{project['id']}")
        self.assertEqual(status, 404)

    # ---------- BOM ----------
    def test_bom_create_calculates_amount(self):
        project = self.create_project()
        item = self.create_bom(project["id"])
        self.assertAlmostEqual(item["net_qty"], 2.0)
        self.assertAlmostEqual(item["order_qty"], 2.1)
        self.assertEqual(item["amount"], 63000)

    def test_bom_list_filters_and_summary(self):
        project = self.create_project()
        self.create_bom(project["id"], trade="목공사", zone="홀", name="패널A")
        self.create_bom(project["id"], trade="타일공사", zone="주방", name="타일B")
        pid = project["id"]
        _, _, by_trade = self.request("GET", f"/api/projects/{pid}/bom?trade=" + urllib.parse.quote("목공사"))
        self.assertEqual(len(by_trade["items"]), 1)
        _, _, by_zone = self.request("GET", f"/api/projects/{pid}/bom?zone=" + urllib.parse.quote("주방"))
        self.assertEqual(len(by_zone["items"]), 1)
        _, _, by_q = self.request("GET", f"/api/projects/{pid}/bom?q=" + urllib.parse.quote("타일b"))
        self.assertEqual(len(by_q["items"]), 1)
        summary = by_trade["summary"]
        for key in ("total_amount", "item_count", "by_trade", "by_zone",
                    "all_total_amount"):
            self.assertIn(key, summary)
        self.assertEqual(summary["all_total_amount"], 126000)

    def test_bom_update_partial(self):
        project = self.create_project()
        item = self.create_bom(project["id"])
        status, _, data = self.request(
            "PUT", f"/api/bom/{item['id']}", {"unit_price": 40000}
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["item"]["amount"], 84000)
        self.assertEqual(data["item"]["name"], item["name"])

    def test_bom_delete(self):
        project = self.create_project()
        item = self.create_bom(project["id"])
        status, _, data = self.request("DELETE", f"/api/bom/{item['id']}")
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])
        _, _, listing = self.request("GET", f"/api/projects/{project['id']}/bom")
        self.assertEqual(listing["items"], [])

    def test_bom_validation_negative_dimension(self):
        project = self.create_project()
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/bom",
            {"code": "X1", "trade": "목공사", "name": "x", "unit": "m²",
             "calc_type": "area", "length_mm": -1, "width_mm": 1000,
             "count": 1, "waste_rate": 0.05, "unit_price": 1000},
        )
        self.assertEqual(status, 400)
        self.assertEqual(data["error"]["code"], "VALIDATION_ERROR")

    def test_bom_validation_waste_over_one(self):
        project = self.create_project()
        status, _, _ = self.request(
            "POST", f"/api/projects/{project['id']}/bom",
            {"code": "X2", "trade": "목공사", "name": "x", "unit": "m²",
             "calc_type": "area", "length_mm": 1000, "width_mm": 1000,
             "count": 1, "waste_rate": 1.5, "unit_price": 1000},
        )
        self.assertEqual(status, 400)

    def test_bom_duplicate_code_rejected(self):
        project = self.create_project()
        self.create_bom(project["id"], code="DUP-001")
        status, _, _ = self.request(
            "POST", f"/api/projects/{project['id']}/bom",
            {"zone": "홀", "trade": "목공사", "code": "DUP-001",
             "name": "중복", "spec": "", "unit": "m²", "calc_type": "area",
             "length_mm": 1000, "width_mm": 1000, "height_mm": 0,
             "count": 1, "manual_qty": 0, "waste_rate": 0,
             "unit_price": 1000, "note": ""},
        )
        self.assertIn(status, (400, 409))

    def test_bom_recalc(self):
        project = self.create_project()
        self.create_bom(project["id"])
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/bom/recalc", {}
        )
        self.assertEqual(status, 200, data)
        self.assertIn("updated", data)
        self.assertEqual(data["summary"]["total_amount"], 63000)

    def test_bom_simulate_increases_total(self):
        project = self.create_project()
        self.create_bom(project["id"])
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/bom/simulate",
            {"extra_waste": 0.1, "multiplier": 1.0, "trade": None},
        )
        self.assertEqual(status, 200, data)
        self.assertGreater(data["simulated_total"], data["current_total"])

    # ---------- unit prices ----------
    def unit_price_payload(self, **overrides):
        payload = {
            "code": self.unique_code("UP"), "name": "벽체 시공",
            "trade": "목공사", "unit": "m²", "material_cost": 1000,
            "labor_cost": 2000, "equipment_cost": 0, "expense_cost": 500,
            "overhead_rate": 0.06, "profit_rate": 0.05,
            "breakdown": {}, "note": "",
        }
        payload.update(overrides)
        return payload

    def test_unit_price_preview(self):
        status, _, data = self.request(
            "POST", "/api/unit-prices/preview", self.unit_price_payload()
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["direct_cost"], 3500)
        self.assertEqual(data["overhead_cost"], 210)
        self.assertEqual(data["profit_cost"], 186)
        self.assertEqual(data["unit_price"], 3896)

    def test_unit_price_create_and_list(self):
        project = self.create_project()
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/unit-prices",
            self.unit_price_payload(),
        )
        self.assertEqual(status, 201, data)
        self.assertEqual(data["item"]["unit_price"], 3896)
        status, _, listing = self.request(
            "GET", f"/api/projects/{project['id']}/unit-prices"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["items"]), 1)
        self.assertIn("library", listing)

    def test_unit_price_update_and_delete(self):
        project = self.create_project()
        _, _, created = self.request(
            "POST", f"/api/projects/{project['id']}/unit-prices",
            self.unit_price_payload(),
        )
        item_id = created["item"]["id"]
        status, _, data = self.request(
            "PUT", f"/api/unit-prices/{item_id}", {"material_cost": 2000}
        )
        self.assertEqual(status, 200, data)
        self.assertGreater(data["item"]["unit_price"], 3896)
        status, _, data = self.request("DELETE", f"/api/unit-prices/{item_id}")
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])

    def test_unit_price_validation_negative_cost(self):
        project = self.create_project()
        status, _, _ = self.request(
            "POST", f"/api/projects/{project['id']}/unit-prices",
            self.unit_price_payload(material_cost=-1),
        )
        self.assertEqual(status, 400)

    # ---------- schedule ----------
    def test_schedule_from_sample(self):
        pid = self.load_sample()["project_id"]
        status, _, data = self.request("GET", f"/api/projects/{pid}/schedule")
        self.assertEqual(status, 200)
        self.assertEqual(len(data["tasks"]), 20)
        self.assertGreater(data["duration_days"], 0)
        self.assertTrue(data["critical_path"])
        for key in ("deps", "critical_tasks", "warnings", "has_cycle",
                    "progress", "timeline_unit"):
            self.assertIn(key, data)

    def test_task_create_update_delete(self):
        project = self.create_project()
        task = self.create_task(project["id"], "T01")
        status, _, data = self.request(
            "PUT", f"/api/schedule/tasks/{task['id']}",
            {"duration_days": 5, "progress_pct": 40, "status": "in_progress"},
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["item"]["duration_days"], 5)
        status, _, data = self.request(
            "DELETE", f"/api/schedule/tasks/{task['id']}"
        )
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])

    def test_dep_create_and_delete(self):
        project = self.create_project()
        self.create_task(project["id"], "A")
        self.create_task(project["id"], "B")
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/schedule/deps",
            {"pred_code": "A", "succ_code": "B", "dep_type": "FS", "lag_days": 0},
        )
        self.assertEqual(status, 201, data)
        dep_id = data["item"]["id"]
        status, _, data = self.request("DELETE", f"/api/schedule/deps/{dep_id}")
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])

    def test_dep_self_reference_400(self):
        project = self.create_project()
        self.create_task(project["id"], "A")
        status, _, _ = self.request(
            "POST", f"/api/projects/{project['id']}/schedule/deps",
            {"pred_code": "A", "succ_code": "A", "dep_type": "FS", "lag_days": 0},
        )
        self.assertEqual(status, 400)

    def test_dep_lag_out_of_range_400(self):
        project = self.create_project()
        self.create_task(project["id"], "A")
        self.create_task(project["id"], "B")
        status, _, _ = self.request(
            "POST", f"/api/projects/{project['id']}/schedule/deps",
            {"pred_code": "A", "succ_code": "B", "dep_type": "FS", "lag_days": 31},
        )
        self.assertEqual(status, 400)

    def test_schedule_cycle_detected(self):
        project = self.create_project()
        self.create_task(project["id"], "A")
        self.create_task(project["id"], "B")
        for pred, succ in (("A", "B"), ("B", "A")):
            status, _, data = self.request(
                "POST", f"/api/projects/{project['id']}/schedule/deps",
                {"pred_code": pred, "succ_code": succ,
                 "dep_type": "FS", "lag_days": 0},
            )
            self.assertEqual(status, 201, data)
        status, _, data = self.request(
            "GET", f"/api/projects/{project['id']}/schedule"
        )
        self.assertEqual(status, 200)
        self.assertTrue(data["has_cycle"])
        self.assertTrue(data["cycle_codes"])

    # ---------- change orders ----------
    def test_vo_list_summary(self):
        project = self.create_project()
        self.create_vo(project["id"])
        status, _, data = self.request(
            "GET", f"/api/projects/{project['id']}/change-orders"
        )
        self.assertEqual(status, 200)
        self.assertEqual(len(data["items"]), 1)
        for key in ("baseline_supply", "approved_subtotal",
                    "pending_subtotal", "revised_supply", "revised_total",
                    "delta_pct", "alerts", "status_counts"):
            self.assertIn(key, data["summary"])

    def test_vo_create_direct_delta(self):
        project = self.create_project()
        item = self.create_vo(project["id"])
        self.assertEqual(item["direct_delta"], 2000)

    def test_vo_update(self):
        project = self.create_project()
        item = self.create_vo(project["id"])
        status, _, data = self.request(
            "PUT", f"/api/change-orders/{item['id']}", {"title": "수정 제목"}
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["item"]["title"], "수정 제목")

    def test_vo_decide_approved(self):
        project = self.create_project()
        item = self.create_vo(project["id"])
        status, _, data = self.request(
            "POST", f"/api/change-orders/{item['id']}/decide",
            {"decision": "approved"},
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["item"]["status"], "approved")
        self.assertTrue(data["item"]["decided_date"])
        self.assertIn("summary", data)
        self.assertGreater(data["summary"]["approved_subtotal"], 0)

    def test_vo_delete(self):
        project = self.create_project()
        item = self.create_vo(project["id"])
        status, _, data = self.request(
            "DELETE", f"/api/change-orders/{item['id']}"
        )
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])

    def test_vo_validation_missing_title(self):
        project = self.create_project()
        status, _, _ = self.request(
            "POST", f"/api/projects/{project['id']}/change-orders",
            {"vo_no": "VO-X", "title": "", "items": []},
        )
        self.assertEqual(status, 400)

    # ---------- risks ----------
    def risk_payload(self, **overrides):
        payload = {
            "name": "자재 가격 상승", "category": "cost", "vo_no": "",
            "probability": 0.3, "cost_impact": 1_000_000,
            "schedule_impact_days": 5, "mitigation": "선구매",
            "owner": "현장소장", "status": "open", "note": "",
        }
        payload.update(overrides)
        return payload

    def test_risk_create_and_list_fields(self):
        project = self.create_project()
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/risks", self.risk_payload()
        )
        self.assertEqual(status, 201, data)
        for key in ("expected_cost", "exposure", "score", "tier"):
            self.assertIn(key, data["item"])
        _, _, listing = self.request("GET", f"/api/projects/{project['id']}/risks")
        self.assertEqual(len(listing["items"]), 1)
        self.assertIn("tier", listing["items"][0])

    def test_risk_update_and_delete(self):
        project = self.create_project()
        _, _, created = self.request(
            "POST", f"/api/projects/{project['id']}/risks", self.risk_payload()
        )
        risk_id = created["item"]["id"]
        status, _, data = self.request(
            "PUT", f"/api/risks/{risk_id}", {"probability": 0.5}
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["item"]["probability"], 0.5)
        status, _, data = self.request("DELETE", f"/api/risks/{risk_id}")
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])

    def test_risk_probability_validation(self):
        project = self.create_project()
        status, _, _ = self.request(
            "POST", f"/api/projects/{project['id']}/risks",
            self.risk_payload(probability=1.5),
        )
        self.assertEqual(status, 400)

    def test_risk_report(self):
        pid = self.load_sample()["project_id"]
        status, _, data = self.request(
            "GET",
            f"/api/projects/{pid}/risk-report?iterations=300&seed=42",
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["monte_carlo"]["iterations"], 300)
        self.assertIsInstance(data["vo_decisions"], list)
        self.assertIn("portfolio_exposure", data)

    # ---------- vendors ----------
    def test_vendor_crud(self):
        project = self.create_project()
        pid = project["id"]
        status, _, data = self.request(
            "POST", f"/api/projects/{pid}/vendors",
            {"name": "테스트상사", "trade": "목공사", "contact_name": "김담당",
             "phone": "", "email": "",
             "lead_time_days": 7, "note": ""},
        )
        self.assertEqual(status, 201, data)
        vendor_id = data["item"]["id"]
        _, _, listing = self.request("GET", f"/api/projects/{pid}/vendors")
        self.assertTrue(any(v["id"] == vendor_id for v in listing["items"]))
        status, _, data = self.request(
            "PUT", f"/api/vendors/{vendor_id}", {"lead_time_days": 10}
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["item"]["lead_time_days"], 10)
        status, _, data = self.request("DELETE", f"/api/vendors/{vendor_id}")
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])

    # ---------- purchase orders ----------
    def create_po(self, project_id, item_ids, **overrides):
        payload = {
            "vendor": "테스트상사", "due_date": "2026-02-01",
            "trade": "목공사", "item_ids": item_ids, "note": "",
        }
        payload.update(overrides)
        return self.request(
            "POST", f"/api/projects/{project_id}/purchase-orders", payload
        )

    def test_po_list_shape(self):
        project = self.create_project()
        self.create_bom(project["id"])
        status, _, data = self.request(
            "GET", f"/api/projects/{project['id']}/purchase-orders"
        )
        self.assertEqual(status, 200)
        for key in ("items", "suggestions", "lead_time_warnings"):
            self.assertIn(key, data)

    def test_po_create_totals_and_snapshot(self):
        project = self.create_project()
        bom = self.create_bom(project["id"])
        status, _, data = self.create_po(project["id"], [bom["id"]])
        self.assertEqual(status, 201, data)
        po = data["item"]
        self.assertEqual(po["po_no"], "PO-001")
        self.assertEqual(po["subtotal"], 63000)
        self.assertEqual(po["vat"], 6300)
        self.assertEqual(po["total"], 69300)
        self.assertEqual(len(po["items"]), 1)

    def test_po_number_increments(self):
        project = self.create_project()
        first = self.create_bom(project["id"])
        second = self.create_bom(project["id"])
        _, _, one = self.create_po(project["id"], [first["id"]])
        _, _, two = self.create_po(project["id"], [second["id"]])
        self.assertEqual(one["item"]["po_no"], "PO-001")
        self.assertEqual(two["item"]["po_no"], "PO-002")

    def test_po_issue_and_reissue_conflict(self):
        project = self.create_project()
        bom = self.create_bom(project["id"])
        _, _, created = self.create_po(project["id"], [bom["id"]])
        po_id = created["item"]["id"]
        status, _, data = self.request(
            "POST", f"/api/purchase-orders/{po_id}/issue", {}
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["item"]["status"], "issued")
        self.assertTrue(data["item"]["issue_date"])
        status, _, data = self.request(
            "POST", f"/api/purchase-orders/{po_id}/issue", {}
        )
        self.assertEqual(status, 409)
        self.assertEqual(data["error"]["code"], "CONFLICT")

    def test_po_missing_due_date_400(self):
        project = self.create_project()
        bom = self.create_bom(project["id"])
        status, _, _ = self.create_po(project["id"], [bom["id"]], due_date="")
        self.assertEqual(status, 400)

    def test_po_delete(self):
        project = self.create_project()
        bom = self.create_bom(project["id"])
        _, _, created = self.create_po(project["id"], [bom["id"]])
        status, _, data = self.request(
            "DELETE", f"/api/purchase-orders/{created['item']['id']}"
        )
        self.assertEqual(status, 200)
        self.assertTrue(data["deleted"])

    # ---------- export ----------
    def test_exports_all_combinations(self):
        pid = self.load_sample()["project_id"]
        _, _, pos = self.request("GET", f"/api/projects/{pid}/purchase-orders")
        if pos["items"]:
            po_id = pos["items"][0]["id"]
        else:
            _, _, bom = self.request("GET", f"/api/projects/{pid}/bom")
            status, _, created = self.create_po(pid, [bom["items"][0]["id"]])
            self.assertEqual(status, 201, created)
            po_id = created["item"]["id"]

        cases = [
            ("bom", "csv", "text/csv"), ("bom", "html", "text/html"),
            ("bom", "xlsx", "spreadsheetml"),
            ("unit_price", "csv", "text/csv"),
            ("unit_price", "html", "text/html"),
            ("schedule", "csv", "text/csv"),
            ("schedule", "html", "text/html"),
            ("estimate", "html", "text/html"),
            ("change_orders", "csv", "text/csv"),
            ("change_orders", "html", "text/html"),
            ("purchase_order", "html", "text/html"),
            ("risk_report", "html", "text/html"),
            ("workbook", "xlsx", "spreadsheetml"),
            ("json", "json", "application/json"),
        ]
        for type_, format_, expected_type in cases:
            with self.subTest(type=type_, format=format_):
                path = f"/api/projects/{pid}/export?type={type_}&format={format_}"
                if type_ == "purchase_order":
                    path += f"&po_id={po_id}"
                status, headers, body = self.request("GET", path, raw=True)
                self.assertEqual(status, 200, body[:200])
                self.assertIn(expected_type, headers.get("content-type", ""))
                disposition = headers.get("content-disposition", "")
                self.assertIn("attachment", disposition)
                self.assertIn('filename="siteledger-', disposition)
                self.assertGreater(len(body), 100)
                if format_ == "xlsx":
                    with zipfile.ZipFile(io.BytesIO(body)) as archive:
                        self.assertIsNone(archive.testzip())
                if format_ == "csv":
                    self.assertTrue(body.decode("utf-8").startswith("\ufeff"))

    def test_export_purchase_order_without_po_id_400(self):
        project = self.create_project()
        status, _, _ = self.request(
            "GET",
            f"/api/projects/{project['id']}/export"
            "?type=purchase_order&format=html",
        )
        self.assertEqual(status, 400)

    def test_export_invalid_type_400(self):
        project = self.create_project()
        status, _, _ = self.request(
            "GET",
            f"/api/projects/{project['id']}/export?type=nope&format=csv",
        )
        self.assertEqual(status, 400)

    # ---------- import ----------
    def test_import_bom_csv(self):
        project = self.create_project()
        content = (
            "code,trade,zone,name,spec,unit,calc_type,length_mm,width_mm,"
            "height_mm,count,manual_qty,waste_rate,unit_price,note\n"
            "IMP-001,목공사,홀,수입 패널,12T,m²,area,1000,1000,0,1,0,0.05,30000,\n"
        )
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/import",
            {"kind": "bom", "format": "csv", "content": content},
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["inserted"], 1)
        self.assertEqual(data["errors"], [])

    def test_import_bom_csv_row_errors(self):
        project = self.create_project()
        content = (
            "code,trade,zone,name,spec,unit,calc_type,length_mm,width_mm,"
            "height_mm,count,manual_qty,waste_rate,unit_price,note\n"
            "IMP-BAD,목공사,홀,오류 패널,12T,m²,area,숫자아님,1000,0,1,0,0.05,30000,\n"
        )
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/import",
            {"kind": "bom", "format": "csv", "content": content},
        )
        self.assertEqual(status, 200, data)
        self.assertTrue(data["errors"])
        self.assertIn("row", data["errors"][0])
        self.assertIn("field", data["errors"][0])

    def test_import_unsupported_kind_400(self):
        project = self.create_project()
        status, _, _ = self.request(
            "POST", f"/api/projects/{project['id']}/import",
            {"kind": "schedule", "format": "csv", "content": "a,b\n1,2\n"},
        )
        self.assertEqual(status, 400)

    def test_import_unit_prices_csv(self):
        project = self.create_project()
        content = (
            "code,name,trade,unit,material_cost,labor_cost,equipment_cost,"
            "expense_cost,overhead_rate,profit_rate,note\n"
            "UP-IMP,수입 일위대가,목공사,m²,1000,2000,0,500,0.06,0.05,\n"
        )
        status, _, data = self.request(
            "POST", f"/api/projects/{project['id']}/import",
            {"kind": "unit_prices", "format": "csv", "content": content},
        )
        self.assertEqual(status, 200, data)
        self.assertEqual(data["inserted"], 1)

    # ---------- backup / audit ----------
    def test_backup_and_import_backup(self):
        pid = self.load_sample()["project_id"]
        status, _, backup = self.request("GET", f"/api/projects/{pid}/backup")
        self.assertEqual(status, 200)
        for key in ("project", "bom_items", "unit_prices", "schedule_tasks",
                    "schedule_deps", "change_orders", "risks", "vendors",
                    "purchase_orders", "exported_at"):
            self.assertIn(key, backup)
        status, _, data = self.request(
            "POST", "/api/projects/import-backup", {"payload": backup}
        )
        self.assertEqual(status, 201, data)
        new_pid = data["project_id"]
        self.assertNotEqual(new_pid, pid)
        _, _, bom = self.request("GET", f"/api/projects/{new_pid}/bom")
        self.assertEqual(len(bom["items"]), len(backup["bom_items"]))

    def test_audit_logs(self):
        pid = self.load_sample()["project_id"]
        status, _, data = self.request(
            "GET", f"/api/audit-logs?project_id={pid}&limit=10"
        )
        self.assertEqual(status, 200)
        self.assertLessEqual(len(data["items"]), 10)
        self.assertTrue(data["items"])
        self.assertIn("detail", data["items"][0])



class RequestGuardTest(unittest.TestCase):
    """리뷰 라운드 2에서 추가한 Host/Origin/Content-Type 가드 테스트."""

    @classmethod
    def setUpClass(cls):
        cls._tmpdir = tempfile.TemporaryDirectory()
        cls.server = server.make_server(
            "127.0.0.1", 0, os.path.join(cls._tmpdir.name, "guard.db"))
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)
        cls._tmpdir.cleanup()

    def _raw(self, method, path, headers, body=b""):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        try:
            conn.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
            for key, value in headers.items():
                conn.putheader(key, value)
            conn.endheaders()
            if body:
                conn.send(body)
            resp = conn.getresponse()
            raw = resp.read()
            return resp.status, (json.loads(raw.decode()) if raw else {})
        finally:
            conn.close()

    def test_cross_origin_post_blocked(self):
        body = json.dumps({"name": "x", "code": "G-1"}).encode()
        status, data = self._raw("POST", "/api/projects", {
            "Host": f"127.0.0.1:{self.port}", "Origin": "http://evil.example",
            "Content-Type": "application/json", "Content-Length": str(len(body))}, body)
        self.assertEqual(status, 403, data)
        self.assertEqual(data["error"]["code"], "FORBIDDEN")

    def test_non_json_content_type_rejected(self):
        body = b'{"name": "x"}'
        status, data = self._raw("POST", "/api/projects", {
            "Host": f"127.0.0.1:{self.port}", "Content-Type": "text/plain",
            "Content-Length": str(len(body))}, body)
        self.assertEqual(status, 400, data)

    def test_bad_host_header_rejected(self):
        status, data = self._raw("GET", "/api/health", {"Host": "evil.example"})
        self.assertEqual(status, 403, data)

    def test_same_origin_json_post_allowed(self):
        body = json.dumps({"code": "G-OK", "name": "가드 테스트"}).encode()
        status, data = self._raw("POST", "/api/projects", {
            "Host": f"127.0.0.1:{self.port}",
            "Origin": f"http://127.0.0.1:{self.port}",
            "Content-Type": "application/json",
            "Content-Length": str(len(body))}, body)
        self.assertEqual(status, 201, data)


if __name__ == "__main__":
    unittest.main(verbosity=2)
