#!/usr/bin/env python3
"""REST API tests for LedgerGuard (stdlib unittest + urllib).

Starts the real HTTP server on an ephemeral port with a temp SQLite DB.

Run:
    python3 tests/test_api.py -v
"""
from __future__ import annotations

import base64
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import server  # noqa: E402


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.db_path = os.path.join(cls.tmp, "api.db")
        cls.httpd = server.make_server("127.0.0.1", 0, cls.db_path)
        cls.port = cls.httpd.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        status, _, body = cls._req("POST", "/api/demo/load", {})
        assert status == 200, body
        data = json.loads(body)
        cls.ws_id = data["workspace"]["id"]

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    @classmethod
    def _req(cls, method, path, body=None, headers=None):
        url = cls.base + path
        data = None
        hdrs = dict(headers or {})
        if body is not None:
            if isinstance(body, (bytes, bytearray)):
                data = bytes(body)
            else:
                data = json.dumps(body).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(url, data=data, method=method, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.status, dict(resp.headers), resp.read()
        except urllib.error.HTTPError as exc:
            return exc.code, dict(exc.headers), exc.read()

    def _json(self, method, path, body=None):
        status, headers, raw = self._req(method, path, body)
        return status, json.loads(raw.decode("utf-8"))

    # ------------------------------------------------------------------
    def test_audit_log_endpoint(self):
        status, data = self._json("GET", f"/api/workspaces/{self.ws_id}/audit-log")
        self.assertEqual(status, 200)
        actions = [row["action"] for row in data["log"]]
        self.assertIn("demo.load", actions)
        self.assertIn("ingest", actions)

    def test_checklist_patch_and_persist(self):
        status, comp = self._json("GET", f"/api/workspaces/{self.ws_id}/compliance")
        self.assertEqual(status, 200)
        self.assertEqual(len(comp["checklist"]), 10)
        status, res = self._json("PATCH", f"/api/workspaces/{self.ws_id}/checklist/C01",
                                 {"status": "완료", "memo": "건수 확인 완료"})
        self.assertEqual(status, 200)
        self.assertEqual(res["item"]["status"], "완료")
        status, bad = self._json("PATCH", f"/api/workspaces/{self.ws_id}/checklist/C01", {"status": "이상함"})
        self.assertEqual(status, 400)
        status, bad2 = self._json("PATCH", f"/api/workspaces/{self.ws_id}/checklist/ZZZ", {"status": "완료"})
        self.assertEqual(status, 404)
        status, comp2 = self._json("GET", f"/api/workspaces/{self.ws_id}/compliance")
        item = next(c for c in comp2["checklist"] if c["code"] == "C01")
        self.assertEqual(item["status"], "완료")
        self.assertEqual(item["memo"], "건수 확인 완료")

    def test_compliance_endpoint(self):
        status, comp = self._json("GET", f"/api/workspaces/{self.ws_id}/compliance")
        self.assertEqual(status, 200)
        self.assertEqual(len(comp["vat_candidates"]), 60)
        self.assertEqual(len(comp["withholding_candidates"]), 2)
        self.assertEqual(comp["summary"]["vat_non_deduct_count"], 8)
        self.assertAlmostEqual(comp["summary"]["withholding_estimated_tax"], 106700)
        self.assertIn("세무사", comp["disclaimer"])
        kinds = {w["income_type"] for w in comp["withholding_candidates"]}
        self.assertEqual(kinds, {"사업소득", "기타소득"})

    def test_demo_load_idempotent(self):
        status, data = self._json("POST", "/api/demo/load", {})
        self.assertEqual(status, 200)
        self.assertFalse(data["created"])
        self.assertEqual(data["workspace"]["id"], self.ws_id)
        self.assertEqual(data["workspace"]["is_demo"], 1)

    def test_export_endpoints(self):
        base = f"/api/workspaces/{self.ws_id}/export"
        status, headers, raw = self._req("GET", f"{base}?format=html")
        self.assertEqual(status, 200)
        html_text = raw.decode("utf-8")
        self.assertIn("<!DOCTYPE html>", html_text)
        self.assertIn("@media print", html_text)
        self.assertIn("세무사", html_text)
        self.assertIn("샘플(가상) 데이터", html_text)

        status, headers, raw = self._req("GET", f"{base}?format=xlsx")
        self.assertEqual(status, 200)
        self.assertEqual(raw[:2], b"PK")
        self.assertIn("spreadsheetml", headers.get("Content-Type", ""))

        for kind in ("journal", "findings", "reconciliation", "checklist", "vat", "withholding"):
            status, headers, raw = self._req("GET", f"{base}?format=csv&kind={kind}")
            self.assertEqual(status, 200, kind)
            self.assertTrue(raw.startswith(b"\xef\xbb\xbf"), kind)
            self.assertIn("text/csv", headers.get("Content-Type", ""))

        status, data = self._json("GET", f"{base}?format=pdf")
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_findings_filter_and_patch(self):
        status, data = self._json("GET", f"/api/workspaces/{self.ws_id}/findings?severity=HIGH")
        self.assertEqual(status, 200)
        self.assertEqual(data["count"], 8)
        self.assertTrue(all(f["severity"] == "HIGH" for f in data["findings"]))
        fid = data["findings"][0]["id"]
        status, _ = self._json("PATCH", f"/api/workspaces/{self.ws_id}/findings/{fid}", {"status": "이상함"})
        self.assertEqual(status, 400)
        status, _ = self._json("PATCH", f"/api/workspaces/{self.ws_id}/findings/F-NOPE", {"status": "확인완료"})
        self.assertEqual(status, 404)
        _, summary_before = self._json("GET", f"/api/workspaces/{self.ws_id}/summary")
        status, res = self._json("PATCH", f"/api/workspaces/{self.ws_id}/findings/{fid}",
                                 {"status": "제외", "memo": "테스트 제외"})
        self.assertEqual(status, 200)
        self.assertEqual(res["finding"]["status"], "제외")
        self.assertEqual(res["finding"]["memo"], "테스트 제외")
        self.assertLess(res["summary"]["risk_index"], summary_before["summary"]["risk_index"])
        # restore
        self._json("PATCH", f"/api/workspaces/{self.ws_id}/findings/{fid}", {"status": "미검토", "memo": ""})

    def test_health_and_meta(self):
        status, data = self._json("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(data["status"], "ok")
        self.assertEqual(data["version"], "1.0.0")
        status, meta = self._json("GET", "/api/meta")
        self.assertEqual(status, 200)
        self.assertGreaterEqual(len(meta["accounts"]), 20)
        self.assertEqual(meta["review_statuses"], ["미검토", "확인완료", "보완요청", "제외"])
        self.assertEqual(meta["checklist_statuses"], ["대기", "완료", "해당없음"])
        self.assertIn("세무사", meta["disclaimer"])

    def test_llm_draft_template_fallback(self):
        _, data = self._json("GET", f"/api/workspaces/{self.ws_id}/findings?severity=HIGH")
        fid = data["findings"][0]["id"]
        status, res = self._json("POST", f"/api/workspaces/{self.ws_id}/llm/draft", {"finding_id": fid})
        self.assertEqual(status, 200)
        self.assertEqual(res["mode"], "template")  # no LLM configured in tests
        self.assertIn("소명", res["draft"])
        status, _ = self._json("POST", f"/api/workspaces/{self.ws_id}/llm/draft", {})
        self.assertEqual(status, 400)
        status, res2 = self._json("POST", f"/api/workspaces/{self.ws_id}/llm/draft",
                                  {"txn_id": "T-NOPE"})
        self.assertEqual(status, 404)

    def test_new_workspace_and_error_routes(self):
        status, data = self._json("POST", "/api/workspaces", {})
        self.assertEqual(status, 400)
        status, data = self._json("POST", "/api/workspaces", {"name": "테스트 워크스페이스"})
        self.assertEqual(status, 201)
        ws_id = data["workspace"]["id"]
        self.assertEqual(data["workspace"]["name"], "테스트 워크스페이스")
        status, summary = self._json("GET", f"/api/workspaces/{ws_id}/summary")
        self.assertEqual(status, 200)
        self.assertEqual(summary["summary"]["txn_count"], 0)
        status, _ = self._json("GET", "/api/workspaces/ws_does_not_exist/summary")
        self.assertEqual(status, 404)
        status, _ = self._json("GET", "/api/unknown-route")
        self.assertEqual(status, 404)
        status, _ = self._json("POST", "/api/workspaces", None)
        self.assertEqual(status, 400)

    def test_overrides_flow(self):
        q = urllib.parse.quote("교보문고")
        _, txns = self._json("GET", f"/api/workspaces/{self.ws_id}/transactions?q={q}")
        txn = txns["transactions"][0]
        status, res = self._json("PATCH", f"/api/workspaces/{self.ws_id}/transactions/{txn['id']}",
                                 {"account_code": "830", "review_status": "확인완료", "review_memo": "오버라이드 테스트"})
        self.assertEqual(status, 200)
        self.assertEqual(res["transaction"]["account_code"], "830")
        status, ov = self._json("GET", f"/api/workspaces/{self.ws_id}/overrides")
        self.assertEqual(status, 200)
        keys = [o["merchant_key"] for o in ov["overrides"]]
        self.assertIn(txn["merchant_key"], keys)
        status, _ = self._json("DELETE", f"/api/workspaces/{self.ws_id}/overrides/{urllib.parse.quote(txn['merchant_key'])}")
        self.assertEqual(status, 200)
        status, res2 = self._json("GET", f"/api/workspaces/{self.ws_id}/transactions?q={q}")
        self.assertEqual(res2["transactions"][0]["account_code"], "818")  # restored to default rule
        status, _ = self._json("DELETE", f"/api/workspaces/{self.ws_id}/overrides/notexists")
        self.assertEqual(status, 404)

    def test_reclassify_endpoint(self):
        status, res = self._json("POST", f"/api/workspaces/{self.ws_id}/reclassify", {})
        self.assertEqual(status, 200)
        self.assertGreaterEqual(res["reclassified"], 79)
        self.assertIn("summary", res)

    def test_reconciliations_endpoint(self):
        status, data = self._json("GET", f"/api/workspaces/{self.ws_id}/reconciliations")
        self.assertEqual(status, 200)
        statuses = {}
        for r in data["reconciliations"]:
            statuses[r["status"]] = statuses.get(r["status"], 0) + 1
        for st in ("MATCHED", "AMT_DIFF", "DATE_DIFF", "UNPAID", "NO_PROOF", "CARD_ONLY"):
            self.assertIn(st, statuses)
        self.assertEqual(statuses["AMT_DIFF"], 1)
        self.assertEqual(statuses["DATE_DIFF"], 1)
        self.assertEqual(statuses["UNPAID"], 3)
        self.assertTrue(any(r["match_type"] == "card_settlement" and r["status"] == "MATCHED"
                            for r in data["reconciliations"]))

    def test_rules_crud(self):
        status, data = self._json("GET", "/api/rules")
        self.assertEqual(status, 200)
        initial_count = len(data["rules"])
        self.assertGreaterEqual(initial_count, 22)

        status, _ = self._json("POST", "/api/rules", {"account_code": "999", "keywords": "테스트"})
        self.assertEqual(status, 400)
        status, _ = self._json("POST", "/api/rules", {"account_code": "830", "keywords": ""})
        self.assertEqual(status, 400)
        status, res = self._json("POST", "/api/rules", {
            "account_code": "830", "keywords": "테스트상호, 샘플상점", "excludes": "제외상호", "priority": 77,
        })
        self.assertEqual(status, 201)
        rule = res["rule"]
        self.assertEqual(rule["source"], "user")
        self.assertEqual(rule["keywords"], ["테스트상호", "샘플상점"])
        self.assertEqual(rule["account_name"], "소모품비")

        status, res = self._json("PATCH", f"/api/rules/{rule['id']}", {"active": False})
        self.assertEqual(status, 200)
        self.assertEqual(res["rule"]["active"], 0)
        status, _ = self._json("PATCH", f"/api/rules/{rule['id']}", {"keywords": ""})
        self.assertEqual(status, 400)

        status, _ = self._json("DELETE", "/api/rules/R-811")
        self.assertEqual(status, 400)  # default rules cannot be deleted
        status, _ = self._json("DELETE", f"/api/rules/{rule['id']}")
        self.assertEqual(status, 200)
        status, data2 = self._json("GET", "/api/rules")
        self.assertEqual(len(data2["rules"]), initial_count)

    def test_static_files_security_headers_and_traversal(self):
        status, headers, raw = self._req("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers.get("Content-Type", ""))
        csp = headers.get("Content-Security-Policy", "")
        self.assertIn("default-src 'self'", csp)
        self.assertIn("script-src 'self'", csp)
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertIn(b"LEDGERGUARD", raw)
        for path, ctype in (("/styles.css", "text/css"), ("/app.js", "application/javascript"), ("/favicon.svg", "image/svg+xml")):
            status, headers, _ = self._req("GET", path)
            self.assertEqual(status, 200, path)
            self.assertIn(ctype, headers.get("Content-Type", ""), path)
        status, _, _ = self._req("GET", "/../backend/db.py")
        self.assertEqual(status, 404)
        status, _, _ = self._req("GET", "/%2e%2e/backend/db.py")
        self.assertEqual(status, 404)
        status, _, _ = self._req("GET", "/api/../backend/db.py")
        self.assertEqual(status, 404)
        status, _, _ = self._req("POST", "/")
        self.assertEqual(status, 405)

    def test_summary_numbers(self):
        status, data = self._json("GET", f"/api/workspaces/{self.ws_id}/summary")
        self.assertEqual(status, 200)
        s = data["summary"]
        ws = data["workspace"]
        self.assertEqual(ws["is_demo"], 1)
        self.assertEqual(s["txn_count"], 79)
        self.assertEqual(s["card_count"], 49)
        self.assertEqual(s["bank_count"], 15)
        self.assertEqual(s["invoice_count"], 15)
        self.assertEqual(s["finding_count"], 30)
        self.assertEqual(s["severity_counts"], {"HIGH": 8, "MEDIUM": 15, "LOW": 7})
        self.assertEqual(s["recon_issue_count"], 8)
        self.assertEqual(s["unclassified_count"], 0)
        self.assertEqual(s["card_total"], 13615200)
        self.assertGreater(s["risk_index"], 0)
        self.assertTrue(s["account_breakdown"])
        self.assertTrue(s["top_vendors"])

    def test_transaction_patch_validation_and_learn_rule(self):
        _, txns = self._json("GET", f"/api/workspaces/{self.ws_id}/transactions?q={urllib.parse.quote('스타벅스')}")
        txn = txns["transactions"][0]
        status, _ = self._json("PATCH", f"/api/workspaces/{self.ws_id}/transactions/{txn['id']}",
                               {"review_status": "존재하지않음"})
        self.assertEqual(status, 400)
        status, _ = self._json("PATCH", f"/api/workspaces/{self.ws_id}/transactions/{txn['id']}",
                               {"account_code": "000"})
        self.assertEqual(status, 400)
        status, _ = self._json("PATCH", f"/api/workspaces/{self.ws_id}/transactions/T-NOPE",
                               {"review_status": "확인완료"})
        self.assertEqual(status, 404)
        status, res = self._json("PATCH", f"/api/workspaces/{self.ws_id}/transactions/{txn['id']}",
                                 {"review_status": "확인완료", "review_memo": "광고성 경비로 지정",
                                  "account_code": "833", "learn_rule": True})
        self.assertEqual(status, 200)
        self.assertEqual(res["transaction"]["account_code"], "833")
        self.assertEqual(res["transaction"]["review_status"], "확인완료")
        _, rules = self._json("GET", "/api/rules")
        learned = [r for r in rules["rules"] if r["source"] == "user" and "스타벅스 역삼점" in r["keywords"]]
        self.assertTrue(learned)
        for r in learned:
            self._json("DELETE", f"/api/rules/{r['id']}")
        # reset override
        self._json("DELETE", f"/api/workspaces/{self.ws_id}/overrides/{urllib.parse.quote(txn['merchant_key'])}")

    def test_transactions_filters(self):
        status, data = self._json("GET", f"/api/workspaces/{self.ws_id}/transactions?source=card")
        self.assertEqual(status, 200)
        self.assertEqual(data["count"], 49)
        status, data = self._json("GET", f"/api/workspaces/{self.ws_id}/transactions?q=%EC%8A%A4%ED%83%80%EB%B2%85%EC%8A%A4")
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["transactions"][0]["account_code"], "811")
        status, data = self._json("GET", f"/api/workspaces/{self.ws_id}/transactions?source=bank&account=253")
        self.assertEqual(data["count"], 1)
        status, data = self._json("GET", f"/api/workspaces/{self.ws_id}/transactions?severity=HIGH")
        self.assertGreater(data["count"], 0)
        high_ids = set()
        _, fdata = self._json("GET", f"/api/workspaces/{self.ws_id}/findings?severity=HIGH")
        for f in fdata["findings"]:
            high_ids.update(f["transaction_ids"])
        returned_ids = {t["id"] for t in data["transactions"]}
        self.assertTrue(returned_ids.issubset(high_ids))

    def test_upload_cp949_and_duplicate_detection(self):
        status, data = self._json("POST", "/api/workspaces", {"name": "업로드 테스트"})
        self.assertEqual(status, 201)
        ws = data["workspace"]["id"]
        csv_text = (
            "승인일자,가맹점명,승인금액,승인번호,이용내역\n"
            "2026-12-01,가상 테스트상호,\"12,000\",Z001,업로드 검증\n"
        )
        encoded = csv_text.encode("cp949")
        payload = {"source": "card", "filename": "upload.csv", "content_base64": base64.b64encode(encoded).decode()}
        status, res = self._json("POST", f"/api/workspaces/{ws}/upload", payload)
        self.assertEqual(status, 200)
        self.assertEqual(res["inserted"], 1)
        self.assertEqual(res["duplicates"], 0)
        self.assertEqual(res["report"]["encoding"], "cp949")
        status, res2 = self._json("POST", f"/api/workspaces/{ws}/upload", payload)
        self.assertEqual(status, 200)
        self.assertEqual(res2["inserted"], 0)
        self.assertEqual(res2["duplicates"], 1)

        status, _ = self._json("POST", f"/api/workspaces/{ws}/upload", {"source": "nope", "content_text": "a,b\n1,2\n"})
        self.assertEqual(status, 400)
        status, _ = self._json("POST", f"/api/workspaces/{ws}/upload", {"source": "card", "filename": "bad.csv",
                                                                        "content_text": "이름,나이\n홍길동,30\n"})
        self.assertEqual(status, 400)
        status, _ = self._json("POST", f"/api/workspaces/{ws}/upload", {"source": "card", "filename": "empty.csv"})
        self.assertEqual(status, 400)
        _, summary = self._json("GET", f"/api/workspaces/{ws}/summary")
        self.assertEqual(summary["summary"]["txn_count"], 1)
        self.assertEqual(summary["summary"]["period_start"] if "period_start" in summary["summary"] else summary["workspace"]["period_start"], "2026-12-01")


if __name__ == "__main__":
    unittest.main(verbosity=2)
