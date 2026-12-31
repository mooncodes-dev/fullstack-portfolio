# ChurnGuard API 통합·보안 테스트
import http.client
import io
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
import zipfile
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from backend import server


class ApiTestBase(unittest.TestCase):
    # 공통 서버 기동과 HTTP 헬퍼
    seeded = False

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="churnguard-api-")
        cls.db_path = os.path.join(cls.tmp, "api_test.db")
        cls.srv = server.make_server("127.0.0.1", 0, cls.db_path)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def request(self, method, path, body=None, headers=None, raw=False):
        # 원시 HTTP 요청을 보내고 (상태, 헤더, 본문 바이트)를 반환한다
        hdrs = dict(headers or {})
        data = None
        if body is not None:
            if isinstance(body, (bytes, bytearray)):
                data = bytes(body)
            elif isinstance(body, str):
                data = body.encode("utf-8")
            else:
                data = json.dumps(body, ensure_ascii=False).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/json")
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.request(method, path, body=data, headers=hdrs)
            resp = conn.getresponse()
            payload = resp.read()
            return resp.status, {k.lower(): v for k, v in resp.getheaders()}, payload
        finally:
            conn.close()

    def json_request(self, method, path, body=None, headers=None):
        # JSON 응답을 파싱해 (상태, 딕셔너리)를 반환한다
        status, _headers, payload = self.request(method, path, body=body, headers=headers)
        try:
            parsed = json.loads(payload.decode("utf-8")) if payload else {}
        except ValueError:
            parsed = {"_raw": payload.decode("utf-8", "replace")}
        return status, parsed

    def ensure_seeded(self):
        # 샘플 데이터를 한 번만 시드한다
        if not type(self).seeded:
            status, data = self.json_request("POST", "/api/sample/seed", body={})
            self.assertEqual(status, 200, msg=str(data))
            type(self).seeded = True

    def audit_actions(self):
        # 감사 액션 목록을 반환한다
        status, data = self.json_request("GET", "/api/audit?limit=500")
        self.assertEqual(status, 200, msg=str(data))
        return [item.get("action") for item in data.get("items", [])]

    def assert_security_headers(self, headers):
        # 공통 보안 헤더를 검사한다
        self.assertIn("default-src 'self'", headers.get("content-security-policy", ""))
        self.assertEqual(headers.get("x-content-type-options"), "nosniff")
        self.assertEqual(headers.get("x-frame-options"), "DENY")
        self.assertEqual(headers.get("referrer-policy"), "no-referrer")
        self.assertIn("permissions-policy", headers)


class TestFreshServer(ApiTestBase):
    # 빈 DB에서의 시드 전후 동작
    seeded = False

    def test_01_meta_unseeded(self):
        status, data = self.json_request("GET", "/api/meta")
        self.assertEqual(status, 200, msg=str(data))
        self.assertIs(data.get("seeded"), False, msg=str(data))
        self.assertEqual(data.get("counts", {}).get("accounts"), 0)

    def test_02_seed_then_already_seeded(self):
        status, data = self.json_request("POST", "/api/sample/seed", body={})
        self.assertEqual(status, 200, msg=str(data))
        self.assertIs(data.get("ok"), True)
        self.assertIs(data.get("seeded"), True)
        self.assertEqual(data.get("accounts"), 80)
        status, data = self.json_request("POST", "/api/sample/seed", body={})
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data, {"ok": True, "seeded": False, "reason": "already_seeded"})

    def test_03_reset(self):
        status, data = self.json_request("POST", "/api/sample/reset", body={})
        self.assertEqual(status, 200, msg=str(data))
        self.assertIs(data.get("seeded"), True)
        self.assertEqual(data.get("accounts"), 80)
        self.assertIn("sample_reset", self.audit_actions())


class TestApi(ApiTestBase):
    # 시드된 서버 기준 통합 테스트 (이름 순서대로 실행)
    seeded = False

    # A. 상태·보안 헤더·가드
    def test_01_health(self):
        status, data = self.json_request("GET", "/api/health")
        self.assertEqual(status, 200, msg=str(data))
        self.assertIs(data.get("ok"), True)
        self.assertEqual(data.get("version"), "1.0.0")
        self.assertIn("time", data)

    def test_02_meta_after_seed(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/meta")
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data.get("version"), "1.0.0")
        self.assertIn("today", data)
        self.assertIs(data.get("seeded"), True)
        self.assertEqual(len(data.get("counts", {})), 10, msg=str(data.get("counts")))
        self.assertEqual(data["counts"]["accounts"], 80)
        self.assertIn("params", data)

    def test_03_security_headers_api(self):
        _s, headers, _b = self.request("GET", "/api/health")
        self.assert_security_headers(headers)

    def test_04_security_headers_static_and_404(self):
        _s, headers, _b = self.request("GET", "/")
        self.assert_security_headers(headers)
        status, headers, _b = self.request("GET", "/api/unknown")
        self.assertEqual(status, 404)
        self.assert_security_headers(headers)

    def test_05_host_guard_rejects(self):
        status, data = self.json_request("GET", "/api/health", headers={"Host": "evil.example"})
        self.assertEqual(status, 403, msg=str(data))
        self.assertEqual(data.get("error"), "forbidden_host")

    def test_06_host_guard_allows(self):
        for host in (f"127.0.0.1:{self.port}", f"localhost:{self.port}"):
            status, _d = self.json_request("GET", "/api/health", headers={"Host": host})
            self.assertEqual(status, 200, msg=host)

    def test_07_origin_guard(self):
        self.ensure_seeded()
        status, data = self.json_request(
            "POST", "/api/sample/seed", body={}, headers={"Origin": "http://evil.example"})
        self.assertEqual(status, 403, msg=str(data))
        self.assertEqual(data.get("error"), "forbidden_origin")
        status, _d = self.json_request(
            "POST", "/api/sample/seed", body={},
            headers={"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(status, 200)

    def test_08_content_type_guard(self):
        status, data = self.json_request(
            "POST", "/api/accounts", body=b'{"name":"x"}',
            headers={"Content-Type": "text/plain"})
        self.assertEqual(status, 415, msg=str(data))
        self.assertEqual(data.get("error"), "unsupported_media_type")

    def test_09_invalid_json(self):
        status, data = self.json_request(
            "POST", "/api/accounts", body=b"{bad",
            headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400, msg=str(data))
        self.assertEqual(data.get("error"), "invalid_json")

    def test_10_body_too_large(self):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        try:
            conn.putrequest("POST", "/api/accounts")
            conn.putheader("Content-Type", "application/json")
            conn.putheader("Content-Length", str(server.MAX_BODY + 1))
            conn.endheaders()
            resp = conn.getresponse()
            payload = resp.read()
            self.assertEqual(resp.status, 413, msg=payload[:200])
            self.assertEqual(json.loads(payload).get("error"), "body_too_large")
        finally:
            conn.close()

    def test_11_not_found(self):
        status, data = self.json_request("GET", "/api/unknown")
        self.assertEqual(status, 404)
        self.assertEqual(data.get("error"), "not_found")
        for path in ("/nonexistent.txt", "/../backend/db.py", "/%2e%2e/backend/db.py"):
            status, _h, _b = self.request("GET", path)
            self.assertEqual(status, 404, msg=path)

    def test_12_method_not_allowed(self):
        status, headers, payload = self.request("DELETE", "/api/health")
        self.assertEqual(status, 405)
        self.assertIn("allow", headers)
        self.assertEqual(json.loads(payload).get("error"), "method_not_allowed")

    def test_13_static_whitelist(self):
        cases = [("/", "text/html", b"ChurnGuard"), ("/styles.css", "text/css", None),
                 ("/app.js", "javascript", None), ("/favicon.svg", "image/svg+xml", None)]
        for path, ctype, needle in cases:
            status, headers, payload = self.request("GET", path)
            self.assertEqual(status, 200, msg=path)
            self.assertIn(ctype, headers.get("content-type", ""), msg=path)
            if needle:
                self.assertIn(needle, payload)

    def test_14_head_not_supported(self):
        status, _h, _b = self.request("HEAD", "/")
        self.assertIn(status, (405, 501), msg=str(status))

    # C. 개요·계정
    def test_15_overview(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/overview")
        self.assertEqual(status, 200, msg=str(data)[:300])
        for key in ("today", "generated_at", "params", "summary", "distribution", "top_risks",
                    "top_signals", "risk_summary", "cohort_averages", "cohort_summary",
                    "runs_summary", "grade_labels", "rfm_segment_labels"):
            self.assertIn(key, data, msg=key)
        summary = data["summary"]
        for key in ("account_count", "total_mrr", "avg_health", "healthy_count", "watch_count",
                    "at_risk_count", "critical_count", "at_risk_mrr", "open_signals",
                    "critical_signals", "active_runs", "overdue_runs", "renewal_due_count",
                    "churned_count"):
            self.assertIn(key, summary, msg=key)
        self.assertEqual(summary["account_count"], 70)
        self.assertEqual(summary["churned_count"], 10)
        self.assertEqual(len(data["distribution"]), 4)
        self.assertEqual(sum(data["distribution"].values()), 70)
        self.assertLessEqual(len(data["top_risks"]), 8)
        self.assertLessEqual(len(data["top_signals"]), 10)
        self.assertEqual(len(data["cohort_averages"]), 12)

    def test_16_accounts_list(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/accounts")
        self.assertEqual(status, 200, msg=str(data)[:300])
        self.assertEqual(data.get("total"), 70)
        self.assertEqual(len(data.get("items", [])), 70)
        scores = [item["health_score"] for item in data["items"]]
        self.assertEqual(scores[0], min(scores), msg="health_asc 기본 정렬")
        for key in ("account_id", "account_code", "name", "health_score", "health_grade",
                    "usage_score", "seats_score", "payment_score", "tickets_score",
                    "onboarding_score", "rfm", "rfm_segment", "mrr", "renewal_date"):
            self.assertIn(key, data["items"][0], msg=key)

    def test_17_accounts_filters(self):
        self.ensure_seeded()
        _s, overview = self.json_request("GET", "/api/overview")
        status, data = self.json_request("GET", "/api/accounts?grade=HEALTHY")
        self.assertEqual(status, 200)
        self.assertTrue(all(i["health_grade"] == "HEALTHY" for i in data["items"]))
        self.assertEqual(data["total"], overview["distribution"]["HEALTHY"])
        status, data = self.json_request("GET", "/api/accounts?segment=Enterprise")
        self.assertEqual(status, 200)
        self.assertTrue(all(i.get("segment") == "Enterprise" for i in data["items"]))
        status, data = self.json_request("GET", "/api/accounts?plan=Growth")
        self.assertEqual(status, 200)
        self.assertTrue(all(i.get("plan") == "Growth" for i in data["items"]))
        status, data = self.json_request("GET", "/api/accounts?q=ACC-0001")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(data["total"], 1)

    def test_18_accounts_sort(self):
        self.ensure_seeded()
        _s, data = self.json_request("GET", "/api/accounts?sort=mrr_desc")
        mrrs = [i["mrr"] for i in data["items"]]
        self.assertEqual(mrrs, sorted(mrrs, reverse=True))
        _s, data = self.json_request("GET", "/api/accounts?sort=health_desc")
        scores = [i["health_score"] for i in data["items"]]
        self.assertEqual(scores, sorted(scores, reverse=True))

    def test_19_accounts_bad_filter(self):
        for path in ("/api/accounts?grade=BAD", "/api/accounts?sort=weird"):
            status, _d = self.json_request("GET", path)
            self.assertEqual(status, 400, msg=path)

    def test_20_account_crud(self):
        self.ensure_seeded()
        status, data = self.json_request(
            "POST", "/api/accounts", body={"name": "테스트 고객", "mrr": 100000, "seats_licensed": 5})
        self.assertEqual(status, 201, msg=str(data))
        item = data["item"]
        self.assertEqual(item.get("account_code"), "ACC-0081", msg=str(item))
        self.assertEqual(item.get("status"), "active")
        self.assertEqual(item.get("name"), "테스트 고객")
        new_id = item["id"]
        status, _d = self.json_request("POST", "/api/accounts", body={"mrr": 1})
        self.assertEqual(status, 422)
        self.assertIn("account_create", self.audit_actions())
        # 상세
        status, detail = self.json_request("GET", f"/api/accounts/{new_id}")
        self.assertEqual(status, 200, msg=str(detail)[:300])
        self.assertEqual(detail["item"]["id"], new_id)
        health = detail["health"]
        for key in ("health_score", "health_grade", "components", "metrics", "rfm"):
            self.assertIn(key, health, msg=key)
        self.assertEqual(set(health["components"]),
                         {"usage", "seats", "payment", "tickets", "onboarding"})
        self.assertEqual(len(detail["usage_series"]), 180)
        for key in ("invoices", "tickets", "milestones", "users", "signals", "runs"):
            self.assertIsInstance(detail[key], list, msg=key)
        self.assertIn("today", detail)
        # 수정·삭제
        status, data = self.json_request(
            "PUT", f"/api/accounts/{new_id}", body={"name": "변경 고객", "mrr": 200000})
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data["item"]["name"], "변경 고객")
        self.assertEqual(data["item"]["mrr"], 200000)
        status, _d = self.json_request("PUT", "/api/accounts/999999", body={"name": "x"})
        self.assertEqual(status, 404)
        status, data = self.json_request("DELETE", f"/api/accounts/{new_id}")
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data, {"ok": True, "deleted": new_id})
        status, _d = self.json_request("GET", f"/api/accounts/{new_id}")
        self.assertEqual(status, 404)
        self.assertIn("account_delete", self.audit_actions())

    def test_21_account_detail_404(self):
        status, _d = self.json_request("GET", "/api/accounts/999999")
        self.assertEqual(status, 404)

    # D. 코호트
    def test_22_cohorts(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/cohorts")
        self.assertEqual(status, 200, msg=str(data)[:300])
        self.assertEqual(data["monthly"]["kind"], "monthly")
        self.assertEqual(data["weekly"]["kind"], "weekly")
        self.assertEqual(data["monthly"]["periods"], 12)
        self.assertLessEqual(len(data["monthly"]["cohorts"]), 12)
        if data["monthly"]["cohorts"]:
            row = data["monthly"]["cohorts"][0]
            for key in ("cohort", "size", "initial_mrr", "pcts", "mrr_pcts", "active_counts"):
                self.assertIn(key, row, msg=key)
            self.assertEqual(len(row["pcts"]), 12)
        self.assertEqual(len(data["monthly"]["averages"]), 12)
        self.assertIn("summary", data["monthly"])

    def test_23_cohorts_periods(self):
        status, data = self.json_request("GET", "/api/cohorts?periods=6")
        self.assertEqual(status, 200)
        self.assertEqual(data["monthly"]["periods"], 6)
        if data["monthly"]["cohorts"]:
            self.assertEqual(len(data["monthly"]["cohorts"][0]["pcts"]), 6)
        for path in ("/api/cohorts?periods=1", "/api/cohorts?periods=abc"):
            status, _d = self.json_request("GET", path)
            self.assertEqual(status, 400, msg=path)

    # E. 시그널·위험군
    def test_24_signals_list(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/signals")
        self.assertEqual(status, 200, msg=str(data)[:300])
        self.assertEqual(data["total"], len(data["items"]))
        self.assertGreaterEqual(data["total"], 20)
        self.assertIn("summary", data)
        self.assertEqual(len(data["signal_labels"]), 9)
        self.assertEqual(len(data["severity_points"]), 4)
        for key in ("signal_code", "severity", "title", "detail", "value", "threshold",
                    "account_id", "account_code", "account_name", "id", "acknowledged"):
            self.assertIn(key, data["items"][0], msg=key)

    def test_25_signals_filters(self):
        self.ensure_seeded()
        _s, data = self.json_request("GET", "/api/signals?severity=CRITICAL")
        self.assertTrue(all(i["severity"] == "CRITICAL" for i in data["items"]))
        _s, data = self.json_request("GET", "/api/signals?signal_code=USAGE_DROP")
        self.assertTrue(all(i["signal_code"] == "USAGE_DROP" for i in data["items"]))
        _s, data = self.json_request("GET", "/api/signals?acknowledged=0")
        self.assertTrue(all(i["acknowledged"] == 0 for i in data["items"]))
        _s, all_data = self.json_request("GET", "/api/signals")
        account_id = all_data["items"][0]["account_id"]
        _s, data = self.json_request("GET", f"/api/signals?account_id={account_id}")
        self.assertTrue(all(i["account_id"] == account_id for i in data["items"]))
        for path in ("/api/signals?acknowledged=3", "/api/signals?severity=BAD",
                     "/api/signals?account_id=abc"):
            status, _d = self.json_request("GET", path)
            self.assertEqual(status, 400, msg=path)

    def test_26_signal_ack(self):
        self.ensure_seeded()
        _s, data = self.json_request("GET", "/api/signals?acknowledged=0")
        self.assertGreaterEqual(len(data["items"]), 1)
        signal_id = data["items"][0]["id"]
        status, acked = self.json_request(
            "POST", f"/api/signals/{signal_id}/ack", body={"acknowledged": 1})
        self.assertEqual(status, 200, msg=str(acked))
        self.assertEqual(acked["item"]["acknowledged"], 1)
        _s, data = self.json_request("GET", "/api/signals?acknowledged=1")
        self.assertIn(signal_id, [i["id"] for i in data["items"]])
        status, acked = self.json_request(
            "POST", f"/api/signals/{signal_id}/ack", body={"acknowledged": 0})
        self.assertEqual(status, 200)
        self.assertEqual(acked["item"]["acknowledged"], 0)
        status, _d = self.json_request(
            "POST", "/api/signals/999999/ack", body={"acknowledged": 1})
        self.assertEqual(status, 404)
        self.assertIn("signal_ack", self.audit_actions())

    def test_27_signals_run(self):
        self.ensure_seeded()
        status, data = self.json_request("POST", "/api/signals/run", body={})
        self.assertEqual(status, 200, msg=str(data)[:300])
        for key in ("saved", "today", "generated_at", "summary", "rows", "signals", "params"):
            self.assertIn(key, data, msg=key)
        self.assertEqual(data["saved"], data["summary"]["signals_total"])
        self.assertIn("risk_run", self.audit_actions())

    def test_28_risk(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/risk")
        self.assertEqual(status, 200, msg=str(data)[:300])
        self.assertEqual(len(data["items"]), 70)
        tier_counts = data["summary"]["tier_counts"]
        self.assertEqual(len(tier_counts), 5)
        self.assertEqual(sum(tier_counts.values()), 70)
        self.assertEqual(data["items"][0]["risk_tier"], "CRITICAL")
        for key in ("account_id", "risk_tier", "risk_score", "health_score", "signal_count",
                    "signal_codes", "top_severity", "mrr"):
            self.assertIn(key, data["items"][0], msg=key)

    def test_29_risk_filters(self):
        self.ensure_seeded()
        _s, data = self.json_request("GET", "/api/risk?tier=CRITICAL")
        self.assertTrue(all(i["risk_tier"] == "CRITICAL" for i in data["items"]))
        status, _d = self.json_request("GET", "/api/risk?tier=BAD")
        self.assertEqual(status, 400)
        _s, data = self.json_request("GET", "/api/risk?signal_code=PAYMENT_FAILED")
        self.assertTrue(all("PAYMENT_FAILED" in i["signal_codes"] for i in data["items"]))

    # F. 플레이북
    def test_30_playbooks(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/playbooks")
        self.assertEqual(status, 200, msg=str(data)[:300])
        self.assertEqual(data["total"], 9)
        for item in data["items"]:
            for key in ("code", "name", "steps", "signal_label", "owner_role", "sla_days"):
                self.assertIn(key, item, msg=key)
            self.assertGreaterEqual(len(item["steps"]), 4)

    def test_31_playbook_patch(self):
        self.ensure_seeded()
        _s, data = self.json_request("GET", "/api/playbooks")
        playbook_id = data["items"][0]["id"]
        status, patched = self.json_request(
            "PATCH", f"/api/playbooks/{playbook_id}", body={"active": 0})
        self.assertEqual(status, 200, msg=str(patched))
        self.assertEqual(patched["item"]["active"], 0)
        status, patched = self.json_request(
            "PATCH", f"/api/playbooks/{playbook_id}", body={"active": 1})
        self.assertEqual(status, 200)
        self.assertEqual(patched["item"]["active"], 1)
        status, _d = self.json_request("PATCH", "/api/playbooks/999999", body={"active": 0})
        self.assertEqual(status, 404)
        self.assertIn("playbook_update", self.audit_actions())

    def test_32_runs_list(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/playbooks/runs")
        self.assertEqual(status, 200, msg=str(data)[:300])
        self.assertGreaterEqual(data["total"], 10)
        summary = data["summary"]
        for key in ("total", "by_status", "open_total", "overdue", "completion_rate", "by_playbook"):
            self.assertIn(key, summary, msg=key)
        self.assertEqual(len(summary["by_status"]), 5)
        self.assertIn("status_labels", data)
        self.assertIn("transitions", data)
        _s, filtered = self.json_request("GET", "/api/playbooks/runs?status=open")
        self.assertTrue(all(i["status"] == "open" for i in filtered["items"]))
        for path in ("/api/playbooks/runs?status=bad", "/api/playbooks/runs?account_id=abc"):
            status, _d = self.json_request("GET", path)
            self.assertEqual(status, 400, msg=path)

    def test_33_auto_assign_idempotent(self):
        self.ensure_seeded()
        status, data = self.json_request("POST", "/api/playbooks/auto-assign", body={})
        self.assertEqual(status, 200, msg=str(data)[:300])
        for key in ("created", "skipped", "unmatched", "items", "today"):
            self.assertIn(key, data, msg=key)
        self.assertGreaterEqual(data["created"], 0)
        self.assertGreaterEqual(data["skipped"], 0)
        self.assertIn("playbook_auto_assign", self.audit_actions())

    def test_34_auto_assign_new_run(self):
        self.ensure_seeded()
        _s, meta = self.json_request("GET", "/api/meta")
        today = date.fromisoformat(meta["today"])
        signup = (today - timedelta(days=90)).isoformat()
        status, created = self.json_request("POST", "/api/accounts", body={
            "name": "급감 테스트사", "mrr": 500000, "seats_licensed": 10,
            "signup_date": signup, "contract_start_date": signup,
            "renewal_date": (today + timedelta(days=275)).isoformat(),
        })
        self.assertEqual(status, 201, msg=str(created))
        code = created["item"]["account_code"]
        # 과거 28일은 활발, 최근 14일은 사용 0으로 급감 시그널을 만든다
        lines = ["계정코드,사용일,활성좌석,세션,핵심행동,API호출"]
        for offset in range(42, 14, -1):
            day = (today - timedelta(days=offset)).isoformat()
            lines.append(f"{code},{day},9,20,50,100")
        for offset in range(14, -1, -1):
            day = (today - timedelta(days=offset)).isoformat()
            lines.append(f"{code},{day},0,0,0,0")
        status, _h, payload = self.request(
            "POST", "/api/import/usage", body=("\n".join(lines) + "\n").encode("utf-8"),
            headers={"Content-Type": "text/csv"})
        self.assertEqual(status, 200, msg=payload[:300])
        status, _d = self.json_request("POST", "/api/signals/run", body={})
        self.assertEqual(status, 200)
        status, data = self.json_request("POST", "/api/playbooks/auto-assign", body={})
        self.assertEqual(status, 200, msg=str(data)[:300])
        self.assertGreaterEqual(data["created"], 1, msg=str(data)[:300])
        new_items = [i for i in data["items"] if i.get("account_code") == code] or data["items"]
        self.assertEqual(new_items[0]["status"], "open")
        self.assertTrue(new_items[0].get("due_date"))
        status, again = self.json_request("POST", "/api/playbooks/auto-assign", body={})
        self.assertEqual(status, 200)
        self.assertEqual(again["created"], 0, msg=str(again)[:300])
        self.assertGreaterEqual(again["skipped"], 1)

    def test_35_run_detail_and_transitions(self):
        self.ensure_seeded()
        _s, data = self.json_request("GET", "/api/playbooks/runs?status=open")
        self.assertGreaterEqual(len(data["items"]), 1, msg="open 실행 필요")
        run_id = data["items"][0]["id"]
        status, detail = self.json_request("GET", f"/api/playbooks/runs/{run_id}")
        self.assertEqual(status, 200, msg=str(detail)[:300])
        self.assertIsInstance(detail["item"]["allowed_transitions"], list)
        self.assertGreaterEqual(len(detail["activity"]), 1)
        self.assertIn("status_labels", detail)
        before = len(detail["activity"])
        status, patched = self.json_request(
            "PATCH", f"/api/playbooks/runs/{run_id}",
            body={"status": "in_progress", "note": "착수"})
        self.assertEqual(status, 200, msg=str(patched))
        self.assertEqual(patched["item"]["status"], "in_progress")
        self.assertGreater(len(patched["activity"]), before)
        status, patched = self.json_request(
            "PATCH", f"/api/playbooks/runs/{run_id}", body={"note": "메모 갱신"})
        self.assertEqual(status, 200, msg=str(patched))
        status, patched = self.json_request(
            "PATCH", f"/api/playbooks/runs/{run_id}", body={"assigned_to": "테스터"})
        self.assertEqual(status, 200, msg=str(patched))
        status, patched = self.json_request(
            "PATCH", f"/api/playbooks/runs/{run_id}", body={"status": "done"})
        self.assertEqual(status, 200, msg=str(patched))
        self.assertTrue(patched["item"].get("completed_at"))
        status, conflict = self.json_request(
            "PATCH", f"/api/playbooks/runs/{run_id}", body={"status": "open"})
        self.assertEqual(status, 409, msg=str(conflict))
        self.assertEqual(conflict.get("error"), "invalid_transition")
        status, _d = self.json_request(
            "PATCH", f"/api/playbooks/runs/{run_id}", body={"status": "weird"})
        self.assertEqual(status, 422)
        status, _d = self.json_request(
            "PATCH", "/api/playbooks/runs/999999", body={"status": "done"})
        self.assertEqual(status, 404)

    def test_36_run_detail_404(self):
        status, _d = self.json_request("GET", "/api/playbooks/runs/999999")
        self.assertEqual(status, 404)

    # G. CSV 가져오기
    def import_csv(self, kind, text, content_type="text/csv"):
        # CSV 본문을 업로드하고 (상태, 파싱 결과)를 반환한다
        status, _h, payload = self.request(
            "POST", f"/api/import/{kind}", body=text.encode("utf-8"),
            headers={"Content-Type": content_type})
        return status, json.loads(payload.decode("utf-8")) if payload else {}

    def test_37_import_accounts(self):
        self.ensure_seeded()
        csv_text = '계정코드,고객명,MRR,계약좌석,가입일\nACC-9001,가상신규사,"1,200,000",8,2026-12-01\n'
        status, data = self.import_csv("accounts", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertGreaterEqual(data.get("inserted", 0), 1)
        self.assertIn("ACC-9001", data.get("created_accounts", []))
        self.assertIn("encoding", data)
        _s, found = self.json_request("GET", "/api/accounts?q=ACC-9001")
        self.assertEqual(found["total"], 1)
        self.assertEqual(found["items"][0]["mrr"], 1200000)

    def test_38_import_accounts_update_and_errors(self):
        csv_text = '계정코드,고객명,MRR,계약좌석,가입일\nACC-9001,가상신규사변경,"1,300,000",8,2026-12-01\n'
        status, data = self.import_csv("accounts", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertGreaterEqual(data.get("updated", 0), 1)
        bad = "계정코드,고객명,MRR,계약좌석,가입일\nACC-9002,,abc,2026-13-40\nACC-9003,유효사,100000,3,2026-12-01\n"
        status, data = self.import_csv("accounts", bad)
        self.assertEqual(status, 200, msg=str(data))
        self.assertTrue(data.get("errors"), msg=str(data))

    def test_39_import_guards(self):
        status, _h, payload = self.request(
            "POST", "/api/import/accounts", body=b"a,b\n1,2\n",
            headers={"Content-Type": "text/html"})
        self.assertEqual(status, 415, msg=payload[:200])
        status, _h, payload = self.request(
            "POST", "/api/import/accounts", body=b"",
            headers={"Content-Type": "text/csv"})
        self.assertEqual(status, 422, msg=payload[:200])

    def test_40_import_usage(self):
        csv_text = "계정코드,사용일,활성좌석,세션,핵심행동,API호출\nACC-9001,2026-12-30,5,10,20,0\n"
        status, data = self.import_csv("usage", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertGreaterEqual(data.get("inserted", 0) + data.get("updated", 0), 1)
        missing = "계정코드,사용일,활성좌석,세션,핵심행동,API호출\nACC-0000,2026-12-30,5,10,20,0\n"
        status, data = self.import_csv("usage", missing)
        self.assertEqual(status, 200, msg=str(data))
        self.assertTrue(data.get("errors"), msg=str(data))

    def test_41_import_invoices(self):
        csv_text = ("계정코드,청구번호,청구일,납기일,금액,상태\n"
                    "ACC-9001,INV-E2E-001,2026-12-01,2026-12-15,1200000,paid\n")
        status, data = self.import_csv("invoices", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data.get("inserted"), 1, msg=str(data))
        status, data = self.import_csv("invoices", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data.get("updated"), 1, msg=str(data))
        self.assertEqual(data.get("inserted"), 0, msg=str(data))
        bad = ("계정코드,청구번호,청구일,납기일,금액,상태\n"
               "ACC-9001,INV-E2E-002,2026-12-01,2026-12-15,1200000,weird\n")
        status, data = self.import_csv("invoices", bad)
        self.assertEqual(status, 200, msg=str(data))
        self.assertTrue(data.get("errors"), msg=str(data))

    def test_42_import_tickets(self):
        csv_text = ("계정코드,티켓번호,제목,우선순위,상태,CSAT,개설일\n"
                    "ACC-9001,TCK-E2E-001,테스트 문의,high,open,0,2026-12-20\n")
        status, data = self.import_csv("tickets", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data.get("inserted"), 1, msg=str(data))
        status, data = self.import_csv("tickets", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertGreaterEqual(data.get("updated", 0), 1, msg=str(data))

    def test_43_import_milestones(self):
        csv_text = "계정코드,마일스톤코드,마일스톤명,순서,목표일,완료일\nACC-9001,M1_KICKOFF,킥오프 콜,1,3,2026-12-03\n"
        status, data = self.import_csv("milestones", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data.get("inserted"), 1, msg=str(data))
        status, data = self.import_csv("milestones", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data.get("updated"), 1, msg=str(data))
        self.assertEqual(data.get("inserted"), 0, msg=str(data))

    def test_44_import_users(self):
        csv_text = "계정코드,이름,역할,챔피언여부,최근활동일\nACC-9001,가상사용자,owner,1,2026-12-30\n"
        status, data = self.import_csv("users", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data.get("inserted"), 1, msg=str(data))
        status, data = self.import_csv("users", csv_text)
        self.assertEqual(status, 200, msg=str(data))
        self.assertGreaterEqual(data.get("updated", 0), 1, msg=str(data))
        self.assertIn("import_accounts", self.audit_actions())

    # H. 내보내기·샘플
    def assert_csv_download(self, path, filename):
        # CSV 다운로드 헤더와 BOM을 검사한다
        status, headers, payload = self.request("GET", path)
        self.assertEqual(status, 200, msg=path)
        self.assertIn("text/csv", headers.get("content-type", ""), msg=path)
        self.assertIn(filename, headers.get("content-disposition", ""), msg=path)
        self.assertTrue(payload.startswith(b"\xef\xbb\xbf"), msg=f"{path} BOM 없음")
        return payload

    def test_45_export_accounts_csv(self):
        self.ensure_seeded()
        payload = self.assert_csv_download("/api/export/accounts.csv", "churnguard_accounts.csv")
        self.assertIn("계정코드", payload.decode("utf-8-sig").splitlines()[0])

    def test_46_export_other_csv(self):
        self.ensure_seeded()
        self.assert_csv_download("/api/export/signals.csv", "churnguard_signals.csv")
        self.assert_csv_download("/api/export/cohorts_monthly.csv", "churnguard_cohorts_monthly.csv")
        self.assert_csv_download("/api/export/cohorts_weekly.csv", "churnguard_cohorts_weekly.csv")
        self.assert_csv_download("/api/export/playbook_runs.csv", "churnguard_playbook_runs.csv")

    def test_47_export_workbook(self):
        self.ensure_seeded()
        status, headers, payload = self.request("GET", "/api/export/workbook.xlsx")
        self.assertEqual(status, 200)
        self.assertIn("spreadsheetml.sheet", headers.get("content-type", ""))
        self.assertIn("churnguard_workbook.xlsx", headers.get("content-disposition", ""))
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            self.assertIn("xl/workbook.xml", zf.namelist())
            self.assertIsNone(zf.testzip())

    def test_48_export_runs_xlsx(self):
        self.ensure_seeded()
        status, headers, payload = self.request("GET", "/api/export/runs.xlsx")
        self.assertEqual(status, 200)
        self.assertIn("churnguard_playbook_runs.xlsx", headers.get("content-disposition", ""))
        with zipfile.ZipFile(io.BytesIO(payload)) as zf:
            self.assertIsNone(zf.testzip())

    def test_49_export_report(self):
        self.ensure_seeded()
        status, headers, payload = self.request("GET", "/api/export/report.html")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("content-type", ""))
        disposition = headers.get("content-disposition", "")
        self.assertIn("inline", disposition)
        self.assertIn("churnguard_report.html", disposition)
        text = payload.decode("utf-8")
        self.assertIn("ChurnGuard 리텐션 리포트", text)
        self.assertNotIn("<script", text.lower())

    def test_50_export_account_report(self):
        self.ensure_seeded()
        _s, data = self.json_request("GET", "/api/accounts?q=ACC-0001")
        self.assertGreaterEqual(data["total"], 1)
        account_id = data["items"][0]["account_id"]
        status, headers, _payload = self.request(
            "GET", f"/api/export/accounts/{account_id}/report.html")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("content-type", ""))
        disposition = headers.get("content-disposition", "")
        self.assertIn("inline", disposition)
        self.assertIn("churnguard_ACC-", disposition)
        status, _h, _b = self.request("GET", "/api/export/accounts/999999/report.html")
        self.assertEqual(status, 404)

    def test_51_samples(self):
        self.assert_csv_download("/api/samples/accounts.csv", "churnguard_sample_accounts.csv")
        self.assert_csv_download("/api/samples/usage.csv", "churnguard_sample_usage.csv")
        self.assert_csv_download("/api/samples/invoices.csv", "churnguard_sample_invoices.csv")

    # I. 감사·파라미터
    def test_52_audit(self):
        self.ensure_seeded()
        status, data = self.json_request("GET", "/api/audit")
        self.assertEqual(status, 200)
        self.assertIsInstance(data.get("items"), list)
        status, data = self.json_request("GET", "/api/audit?limit=5")
        self.assertEqual(status, 200)
        self.assertLessEqual(len(data["items"]), 5)
        status, _d = self.json_request("GET", "/api/audit?limit=abc")
        self.assertEqual(status, 400)
        status, _d = self.json_request("GET", "/api/audit?limit=9999")
        self.assertEqual(status, 200)

    def test_53_params_update(self):
        self.ensure_seeded()
        status, data = self.json_request(
            "PUT", "/api/params", body={"usage_window_days": 45, "w_usage": 0.4})
        self.assertEqual(status, 200, msg=str(data))
        self.assertEqual(data["params"]["usage_window_days"], 45)
        weights = sum(data["params"][k] for k in
                      ("w_usage", "w_seats", "w_payment", "w_tickets", "w_onboarding"))
        self.assertAlmostEqual(weights, 1.0, places=6)
        _s, meta = self.json_request("GET", "/api/meta")
        self.assertEqual(meta["params"]["usage_window_days"], 45)
        _s, overview = self.json_request("GET", "/api/overview")
        self.assertEqual(overview["params"]["usage_window_days"], 45)
        self.assertIn("params_update", self.audit_actions())
        # 기본값으로 복원해 이후 실행에 영향을 주지 않는다
        self.json_request("PUT", "/api/params", body={"usage_window_days": 30, "w_usage": 0.25})

    def test_54_overview_after_imports(self):
        # 가져오기 이후에도 개요가 일관되게 응답하는지 확인한다
        status, data = self.json_request("GET", "/api/overview")
        self.assertEqual(status, 200)
        self.assertEqual(sum(data["distribution"].values()), data["summary"]["account_count"])

    def test_55_health_still_ok(self):
        status, data = self.json_request("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertIs(data.get("ok"), True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
