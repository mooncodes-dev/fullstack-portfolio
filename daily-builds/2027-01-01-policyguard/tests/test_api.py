import sys, os, tempfile, unittest, threading, json, urllib.request, urllib.error, base64, io, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend import server, db


class ApiTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.srv = server.make_server("127.0.0.1", 0, os.path.join(cls.tmp.name, "test.db"))
        cls.port = cls.srv.server_address[1]
        cls.base = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown(); cls.srv.server_close(); cls.tmp.cleanup()

    def request(self, path, method="GET", body=None, headers=None, raw=False):
        # JSON 본문이면 Content-Type을 자동으로 붙이고, 오류 응답도 튜플로 반환한다.
        data = None
        hdrs = dict(headers or {})
        if body is not None:
            if isinstance(body, (bytes, bytearray)):
                data = bytes(body)
            elif isinstance(body, str):
                data = body.encode("utf-8")
            else:
                data = json.dumps(body).encode("utf-8")
                hdrs.setdefault("Content-Type", "application/json")
        req = urllib.request.Request(self.base + path, data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                payload = r.read(); status = r.status; resp_headers = r.headers
        except urllib.error.HTTPError as e:
            payload = e.read(); status = e.code; resp_headers = e.headers
        if raw:
            return status, payload, resp_headers
        try:
            return status, json.loads(payload.decode("utf-8")) if payload else {}, resp_headers
        except Exception:
            return status, payload, resp_headers

    def assert_security(self, headers, cache):
        self.assertEqual(headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(headers.get("X-Frame-Options"), "DENY")
        self.assertEqual(headers.get("Referrer-Policy"), "no-referrer")
        self.assertIn("camera=()", headers.get("Permissions-Policy") or "")
        self.assertIn("default-src 'self'", headers.get("Content-Security-Policy") or "")
        self.assertIn("frame-ancestors 'none'", headers.get("Content-Security-Policy") or "")
        self.assertEqual(headers.get("Cache-Control"), cache)

    # 01-05: 헬스·보안 헤더·정적 파일·가드
    def test_01_health(self):
        s, d, h = self.request("/api/health")
        self.assertEqual(s, 200); self.assertEqual(d, {"status": "ok", "version": "1.0.0"})
        self.assert_security(h, "no-store")

    def test_02_static_index(self):
        s, d, h = self.request("/", raw=True)
        self.assertEqual(s, 200); self.assertIn("text/html", h.get("Content-Type"))
        self.assertIn(b"PolicyGuard", d); self.assert_security(h, "no-cache")

    def test_03_static_assets(self):
        for path, needle in [("/styles.css", "text/css"), ("/app.js", "javascript"),
                             ("/favicon.svg", "image/svg+xml"), ("/index.html", "text/html")]:
            s, d, h = self.request(path, raw=True)
            self.assertEqual(s, 200, path); self.assertIn(needle, h.get("Content-Type") or "")
            self.assert_security(h, "no-cache")

    def test_04_static_missing_and_traversal(self):
        for path in ["/no-such.txt", "/../etc/passwd", "/%2e%2e/etc/passwd", "/api/unknown"]:
            s, d, h = self.request(path)
            self.assertIn(s, (403, 404), path)
            self.assertEqual(d["error"]["code"], "NOT_FOUND")

    def test_05_guard_host(self):
        s, d, h = self.request("/api/health", headers={"Host": "evil.example"})
        self.assertEqual(s, 403); self.assertEqual(d["error"]["code"], "FORBIDDEN_HOST")

    def test_06_guard_origin(self):
        s, d, h = self.request("/api/health", headers={"Origin": "http://evil.example"})
        self.assertEqual(s, 403); self.assertEqual(d["error"]["code"], "FORBIDDEN_ORIGIN")

    def test_07_guard_origin_ok(self):
        s, d, h = self.request("/api/health", headers={"Origin": f"http://127.0.0.1:{self.port}"})
        self.assertEqual(s, 200)

    def test_08_guard_content_type(self):
        s, d, h = self.request("/api/analysis/run", "POST", b"hello",
                               {"Content-Type": "text/plain"})
        self.assertEqual(s, 415); self.assertEqual(d["error"]["code"], "UNSUPPORTED_MEDIA_TYPE")

    def test_09_guard_method(self):
        s, d, h = self.request("/api/health", "DELETE")
        self.assertIn(s, (404, 405))
        s, d, h = self.request("/api/health", "OPTIONS")
        self.assertEqual(s, 405); self.assertEqual(d["error"]["code"], "METHOD_NOT_ALLOWED")

    def test_10_guard_payload_too_large(self):
        big = b'{"x":"' + b"a" * (server.MAX_BODY + 1) + b'"}'
        try:
            s, d, h = self.request("/api/settings", "PUT", big,
                                   {"Content-Type": "application/json"})
            self.assertEqual(s, 413); self.assertEqual(d["error"]["code"], "PAYLOAD_TOO_LARGE")
        except (urllib.error.URLError, ConnectionError, BrokenPipeError):
            self.skipTest("서버가 큰 본문 연결을 먼저 종료함")

    def test_11_invalid_json(self):
        s, d, h = self.request("/api/settings", "PUT", b"{bad",
                               {"Content-Type": "application/json"})
        self.assertEqual(s, 400); self.assertEqual(d["error"]["code"], "INVALID_JSON")
        self.assertIn("message", d["error"])

    def test_12_head(self):
        s, d, h = self.request("/api/health", "HEAD", raw=True)
        self.assertEqual(s, 200); self.assertEqual(d, b"")
        self.assertGreater(int(h.get("Content-Length")), 0)

    # 13-18: 샘플·요약·설정·분석
    def test_13_sample_load(self):
        s, d, h = self.request("/api/sample/load", "POST", {"reset": True})
        self.assertEqual(s, 200); self.assertTrue(d["ok"]); self.assertIn("loaded", d)
        self.assertEqual(d["loaded"]["documents"], 5)
        self.assertEqual(d["loaded"]["evidence"], 14)
        self.assertEqual(d["loaded"]["amendments"], 5)

    def test_14_sample_load_conflict(self):
        s, d, h = self.request("/api/sample/load", "POST", {})
        self.assertEqual(s, 409); self.assertEqual(d["error"]["code"], "CONFLICT")

    def test_15_summary_keys(self):
        s, d, h = self.request("/api/summary")
        self.assertEqual(s, 200)
        for k in ["version", "company", "counts", "severity", "finding_status", "by_rule",
                  "compliance", "evidence_status", "categories", "doc_types",
                  "recent_audit", "last_analysis"]:
            self.assertIn(k, d)
        self.assertEqual(set(d["company"]), {"name", "industry", "dpo"})
        self.assertEqual(d["counts"]["documents"], 5)
        self.assertEqual(d["counts"]["clauses"], 43)
        self.assertEqual(d["counts"]["facts"], 45)
        self.assertEqual(d["counts"]["findings_total"], 25)
        self.assertEqual(d["counts"]["evidence"], 14)
        self.assertEqual(d["counts"]["checklist"], 20)

    def test_16_summary_scores(self):
        s, d, h = self.request("/api/summary")
        self.assertEqual(d["severity"], {"CRITICAL": 3, "HIGH": 10, "MEDIUM": 4, "LOW": 8})
        self.assertEqual(d["finding_status"], {"open": 25, "resolved": 0, "ignored": 0})
        self.assertEqual(len(d["by_rule"]), 10)
        self.assertEqual(sum(x["count"] for x in d["by_rule"]), 25)
        self.assertEqual(d["compliance"]["score"], 81.2)
        self.assertEqual(d["compliance"]["grade"], "B")
        self.assertEqual(d["compliance"]["coverage"], 100.0)
        self.assertEqual(d["evidence_status"],
                         {"valid": 8, "expiring": 2, "expired": 2, "missing": 2})
        self.assertLessEqual(len(d["recent_audit"]), 5)

    def test_17_settings_roundtrip(self):
        s, d, h = self.request("/api/settings", "PUT",
                               {"company_name": "예시회사", "ignored_number": 3})
        self.assertEqual(s, 200); self.assertEqual(d["settings"]["company_name"], "예시회사")
        s, d, h = self.request("/api/settings")
        self.assertEqual(s, 200); self.assertEqual(d["settings"]["company_name"], "예시회사")

    def test_18_analysis_run(self):
        s, d, h = self.request("/api/analysis/run", "POST", {})
        self.assertEqual(s, 200); self.assertIn("findings", d); self.assertIn("compliance", d)
        self.assertEqual(d["findings"]["count"], 25)
        s, d, h = self.request("/api/summary")
        self.assertTrue(d["last_analysis"])

    # 19-27: 문서·조항·사실
    def test_19_documents_list(self):
        s, d, h = self.request("/api/documents")
        self.assertEqual(s, 200); self.assertEqual(len(d["documents"]), 5)
        self.assertTrue(all(x.get("doc_code", "").startswith("DOC-") for x in d["documents"]))
        type(self).doc_id = d["documents"][0]["id"]

    def test_20_document_detail(self):
        s, d, h = self.request(f"/api/documents/{self.doc_id}")
        self.assertEqual(s, 200)
        for k in ["document", "clauses", "facts"]:
            self.assertIn(k, d)
        self.assertTrue(d["clauses"])

    def test_21_document_create(self):
        body = {"title": "합성 보안 규정", "doc_type": "security_policy",
                "raw_text": "# 합성 보안 규정\n\n제1조 (보안)\n암호화와 접근통제를 적용한다. 보유기간은 3년이다.\n"}
        s, d, h = self.request("/api/documents", "POST", body)
        self.assertEqual(s, 201); self.assertEqual(d["document"]["title"], "합성 보안 규정")
        self.assertTrue(d["clauses"]); type(self).new_doc_id = d["document"]["id"]
        s, d, h = self.request("/api/documents")
        self.assertEqual(len(d["documents"]), 6)

    def test_22_document_create_validation(self):
        s, d, h = self.request("/api/documents", "POST", {"title": "", "raw_text": ""})
        self.assertEqual(s, 400); self.assertEqual(d["error"]["code"], "VALIDATION_ERROR")

    def test_23_document_update(self):
        s, d, h = self.request(f"/api/documents/{self.new_doc_id}", "PUT",
                               {"title": "합성 보안 규정 개정", "version": "9.9"})
        self.assertEqual(s, 200); self.assertEqual(d["document"]["title"], "합성 보안 규정 개정")
        self.assertEqual(str(d["document"]["version"]), "9.9")

    def test_24_document_missing(self):
        for method in ["GET", "DELETE"]:
            s, d, h = self.request("/api/documents/999999", method)
            self.assertEqual(s, 404)
        s, d, h = self.request("/api/documents/abc")
        self.assertEqual(s, 404)

    def test_25_document_import_md(self):
        s, d, h = self.request("/api/documents/import", "POST", {
            "filename": "synthetic.md",
            "content": "# 합성 규정\n\n제1조 (목적)\n합성 문서이다.\n"})
        self.assertEqual(s, 200); self.assertEqual(d["imported"], 1); self.assertEqual(d["errors"], [])
        type(self).imported_md_id = d["documents"][0]

    def test_26_document_import_csv(self):
        csv_text = ("문서코드,제목,유형,버전,시행일,개정일,담당부서,연락처,본문\n"
                    "DOC-900,합성 CSV 규정,other,1.0,2026-01-01,2026-01-01,보안팀,1588-XXXX,"
                    "\"제1조 (목적) 합성 문서이다.\"\n")
        s, d, h = self.request("/api/documents/import", "POST",
                               {"filename": "synthetic.csv", "content": csv_text})
        self.assertEqual(s, 200); self.assertEqual(d["imported"], 1)

    def test_27_document_delete(self):
        s, d, h = self.request(f"/api/documents/{self.new_doc_id}", "DELETE")
        self.assertEqual(s, 200); self.assertTrue(d["ok"])
        s, d, h = self.request(f"/api/documents/{self.new_doc_id}")
        self.assertEqual(s, 404)

    def test_28_clauses_filters(self):
        s, d, h = self.request("/api/clauses?category=provision")
        self.assertEqual(s, 200); self.assertTrue(d["clauses"])
        self.assertTrue(all(c["category"] == "provision" for c in d["clauses"]))
        s, d, h = self.request("/api/clauses?q=%EB%B3%B4%EC%9C%A0")
        self.assertEqual(s, 200); self.assertTrue(d["clauses"])
        s, d, h = self.request(f"/api/clauses?document_id={self.doc_id}")
        self.assertTrue(all(c["document_id"] == self.doc_id for c in d["clauses"]))

    def test_29_facts_filter(self):
        s, d, h = self.request("/api/facts?fact_type=retention")
        self.assertEqual(s, 200); self.assertTrue(d["facts"])
        self.assertTrue(all(f["fact_type"] == "retention" for f in d["facts"]))

    # 30-35: 충돌 탐지
    def test_30_conflict_rules(self):
        s, d, h = self.request("/api/conflicts/rules")
        self.assertEqual(s, 200); self.assertEqual(len(d["rules"]), 10)
        codes = {r["rule_code"] for r in d["rules"]}
        self.assertEqual(codes, {"RET-001", "PROV-001", "OVER-001", "OUT-001", "DEST-001",
                                 "MISS-001", "OWN-001", "VAG-001", "VER-001", "SEC-001"})

    def test_31_findings_list_and_filter(self):
        s, d, h = self.request("/api/findings")
        self.assertEqual(s, 200); self.assertEqual(len(d["findings"]), 25)
        self.assertIn("counts", d); type(self).finding_id = d["findings"][0]["id"]
        s, d, h = self.request("/api/findings?severity=CRITICAL")
        self.assertEqual(len(d["findings"]), 3)
        self.assertTrue(all(f["severity"] == "CRITICAL" for f in d["findings"]))
        s, d, h = self.request("/api/findings?rule_code=VAG-001")
        self.assertEqual(len(d["findings"]), 8)

    def test_32_finding_detail(self):
        s, d, h = self.request(f"/api/findings/{self.finding_id}")
        self.assertEqual(s, 200); self.assertEqual(d["id"], self.finding_id)
        s, d, h = self.request("/api/findings/999999")
        self.assertEqual(s, 404)

    def test_33_finding_patch_resolved(self):
        s, d, h = self.request(f"/api/findings/{self.finding_id}", "PATCH",
                               {"status": "resolved", "note": "합성 확인"})
        self.assertEqual(s, 200); self.assertEqual(d["status"], "resolved")
        s, d, h = self.request(f"/api/findings/{self.finding_id}", "PATCH", {"status": "open"})
        self.assertEqual(s, 200); self.assertEqual(d["status"], "open")

    def test_34_finding_patch_invalid(self):
        s, d, h = self.request(f"/api/findings/{self.finding_id}", "PATCH", {"status": "bad"})
        self.assertEqual(s, 400)
        s, d, h = self.request("/api/findings/999999", "PATCH", {"status": "resolved"})
        self.assertEqual(s, 404)

    # 36-45: 개정안
    def test_35_amendments_list(self):
        s, d, h = self.request("/api/amendments")
        self.assertEqual(s, 200); self.assertEqual(len(d["amendments"]), 5)
        self.assertIn("counts", d)
        applied = [a for a in d["amendments"] if a["status"] == "applied"]
        self.assertEqual(len(applied), 1); type(self).applied_id = applied[0]["id"]

    def test_36_amendment_create(self):
        s, d, h = self.request("/api/amendments", "POST", {
            "document_id": self.doc_id, "title": "합성 개정안",
            "original_text": "보유기간은 3년이다.", "proposed_text": "보유기간은 5년이다.",
            "rationale": "합성 근거", "severity": "HIGH"})
        self.assertEqual(s, 201); self.assertTrue(d["amendment_code"].startswith("AMD-"))
        self.assertEqual(d["status"], "draft"); type(self).amendment_id = d["id"]

    def test_37_amendment_create_validation(self):
        s, d, h = self.request("/api/amendments", "POST", {"document_id": self.doc_id})
        self.assertEqual(s, 400)
        s, d, h = self.request("/api/amendments", "POST", {
            "document_id": 999999, "title": "x", "original_text": "a", "proposed_text": "b"})
        self.assertEqual(s, 404)

    def test_38_amendment_detail(self):
        s, d, h = self.request(f"/api/amendments/{self.amendment_id}")
        self.assertEqual(s, 200)
        for k in ["diff", "events", "original_text", "proposed_text"]:
            self.assertIn(k, d)
        s, d, h = self.request("/api/amendments/999999")
        self.assertEqual(s, 404)

    def test_39_amendment_update(self):
        s, d, h = self.request(f"/api/amendments/{self.amendment_id}", "PUT",
                               {"title": "합성 개정안 수정", "target_section": "제1조"})
        self.assertEqual(s, 200); self.assertEqual(d["title"], "합성 개정안 수정")

    def test_40_amendment_diff(self):
        s, d, h = self.request(f"/api/amendments/{self.amendment_id}/diff")
        self.assertEqual(s, 200)
        for k in ["unified", "ops", "stats"]:
            self.assertIn(k, d)
        self.assertIn("similarity", d["stats"])
        self.assertTrue(all(o["op"] in {"equal", "insert", "delete", "replace"} for o in d["ops"]))

    def test_41_amendment_transition_ok(self):
        s, d, h = self.request(f"/api/amendments/{self.amendment_id}/transition", "POST",
                               {"to_status": "proposed", "note": "합성 제안"})
        self.assertEqual(s, 200); self.assertEqual(d["status"], "proposed")

    def test_42_amendment_transition_invalid(self):
        s, d, h = self.request(f"/api/amendments/{self.amendment_id}/transition", "POST",
                               {"to_status": "applied"})
        self.assertEqual(s, 409); self.assertEqual(d["error"]["code"], "CONFLICT")
        s, d, h = self.request(f"/api/amendments/{self.amendment_id}/transition", "POST", {})
        self.assertEqual(s, 400)

    def test_43_amendment_from_finding(self):
        s, d, h = self.request(f"/api/amendments/from-finding/{self.finding_id}", "POST", {})
        self.assertEqual(s, 201); self.assertIn("amendment_code", d)
        s, d, h = self.request("/api/amendments/from-finding/999999", "POST", {})
        self.assertEqual(s, 404)

    def test_44_amendment_applied_delete_conflict(self):
        s, d, h = self.request(f"/api/amendments/{self.applied_id}", "DELETE")
        self.assertEqual(s, 409)

    def test_45_amendment_draft_delete(self):
        s, d, h = self.request("/api/amendments", "POST", {
            "document_id": self.doc_id, "title": "삭제용 합성 개정안",
            "original_text": "가", "proposed_text": "나"})
        aid = d["id"]
        s, d, h = self.request(f"/api/amendments/{aid}", "DELETE")
        self.assertEqual(s, 200); self.assertTrue(d["ok"])
        s, d, h = self.request(f"/api/amendments/{aid}", "DELETE")
        self.assertEqual(s, 404)

    # 46-50: 체크리스트
    def test_46_checklist_list(self):
        s, d, h = self.request("/api/checklist")
        self.assertEqual(s, 200); self.assertEqual(len(d["items"]), 20)
        self.assertEqual([x["item_code"] for x in d["items"]],
                         [f"PIPA-{i:02d}" for i in range(1, 21)])
        self.assertIn("summary", d)

    def test_47_checklist_summary(self):
        s, d, h = self.request("/api/checklist/summary")
        self.assertEqual(s, 200); self.assertEqual(d["total"], 20)
        self.assertEqual(d["score"], 81.2); self.assertEqual(d["grade"], "B")

    def test_48_checklist_evaluate(self):
        s, d, h = self.request("/api/checklist/evaluate", "POST", {})
        self.assertEqual(s, 200); self.assertEqual(d["total"], 20); self.assertIn("score", d)

    def test_49_checklist_patch(self):
        s, d, h = self.request("/api/checklist/PIPA-01", "PATCH", {
            "status": "partial", "evidence_note": "합성 증빙 메모", "manual_override": True})
        self.assertEqual(s, 200); self.assertEqual(d["status"], "partial")
        self.assertEqual(d["evidence_note"], "합성 증빙 메모")
        self.assertTrue(d["manual_override"])
        # 수동 값이 자동 평가에 덮이지 않는지 확인한다.
        self.request("/api/checklist/evaluate", "POST", {})
        s, d, h = self.request("/api/checklist")
        item = [x for x in d["items"] if x["item_code"] == "PIPA-01"][0]
        self.assertEqual(item["status"], "partial")

    def test_50_checklist_patch_invalid(self):
        s, d, h = self.request("/api/checklist/PIPA-01", "PATCH", {"status": "bad"})
        self.assertEqual(s, 400)
        s, d, h = self.request("/api/checklist/PIPA-99", "PATCH", {"status": "pass"})
        self.assertEqual(s, 404)

    # 51-57: 증빙과 파일
    def test_51_evidence_list(self):
        s, d, h = self.request("/api/evidence")
        self.assertEqual(s, 200); self.assertEqual(len(d["evidence"]), 14)
        self.assertEqual(d["counts"]["total"], 14)
        s, d, h = self.request("/api/evidence?status=valid")
        self.assertEqual(len(d["evidence"]), 8)
        self.assertTrue(all(e["status"] == "valid" for e in d["evidence"]))

    def test_52_evidence_create(self):
        s, d, h = self.request("/api/evidence", "POST", {
            "title": "합성 증빙", "evidence_type": "policy", "related_item_code": "PIPA-01",
            "owner_dept": "보안팀", "status": "valid", "note": "합성"})
        self.assertEqual(s, 201); self.assertTrue(d["evidence_code"].startswith("EV-"))
        type(self).evidence_id = d["id"]
        s, d, h = self.request("/api/evidence", "POST", {"title": ""})
        self.assertEqual(s, 400)

    def test_53_evidence_get_update(self):
        s, d, h = self.request(f"/api/evidence/{self.evidence_id}")
        self.assertEqual(s, 200); self.assertEqual(d["title"], "합성 증빙")
        s, d, h = self.request(f"/api/evidence/{self.evidence_id}", "PUT",
                               {"title": "합성 증빙 수정", "status": "expiring"})
        self.assertEqual(s, 200); self.assertEqual(d["status"], "expiring")
        s, d, h = self.request("/api/evidence/999999")
        self.assertEqual(s, 404)

    def test_54_evidence_file_upload(self):
        payload = "합성 증빙 파일 본문".encode("utf-8")
        type(self).file_payload = payload
        s, d, h = self.request(f"/api/evidence/{self.evidence_id}/file", "POST", {
            "filename": "../synthetic-evidence.txt",
            "content_base64": base64.b64encode(payload).decode("ascii")})
        self.assertEqual(s, 200)
        values = [str(v) for v in d.values()]
        self.assertTrue(any(len(v) == 64 and all(c in "0123456789abcdef" for c in v)
                            for v in values), d)
        self.assertIn(len(payload), [v for v in d.values() if isinstance(v, int)])
        self.assertNotIn("..", str(d.get("file_name") or ""))

    def test_55_evidence_file_download(self):
        s, d, h = self.request(f"/api/evidence/{self.evidence_id}/file", raw=True)
        self.assertEqual(s, 200); self.assertEqual(d, self.file_payload)
        self.assertIn("attachment", h.get("Content-Disposition") or "")

    def test_56_evidence_file_invalid(self):
        s, d, h = self.request(f"/api/evidence/{self.evidence_id}/file", "POST",
                               {"filename": "x.txt", "content_base64": "!!!"})
        self.assertEqual(s, 400)
        s, d, h = self.request("/api/evidence/999999/file")
        self.assertEqual(s, 404)

    def test_57_evidence_delete(self):
        s, d, h = self.request(f"/api/evidence/{self.evidence_id}", "DELETE")
        self.assertEqual(s, 200); self.assertTrue(d["ok"])
        s, d, h = self.request(f"/api/evidence/{self.evidence_id}")
        self.assertEqual(s, 404)

    # 58-63: 감사·내보내기
    def test_58_audit_list(self):
        s, d, h = self.request("/api/audit?limit=5")
        self.assertEqual(s, 200); self.assertLessEqual(len(d["audit"]), 5)
        self.assertTrue(d["audit"])
        for k in ["action", "entity"]:
            self.assertIn(k, d["audit"][0])

    def test_59_audit_grows(self):
        s, before, h = self.request("/api/audit?limit=1000")
        self.request("/api/evidence", "POST", {"title": "감사 확인용 합성 증빙"})
        s, after, h = self.request("/api/audit?limit=1000")
        self.assertGreater(len(after["audit"]), len(before["audit"]))

    def test_60_exports_csv(self):
        for name in ["findings", "clauses", "checklist", "amendments", "evidence", "facts"]:
            s, d, h = self.request(f"/api/export/{name}.csv", raw=True)
            self.assertEqual(s, 200, name)
            self.assertIn("text/csv", h.get("Content-Type") or "")
            self.assertTrue(d.startswith(b"\xef\xbb\xbf"), name)
            self.assertIn("attachment", h.get("Content-Disposition") or "")
            self.assert_security(h, "no-store")

    def test_61_export_xlsx(self):
        s, d, h = self.request("/api/export/report.xlsx", raw=True)
        self.assertEqual(s, 200); self.assertTrue(d.startswith(b"PK"))
        self.assertIn("spreadsheetml", h.get("Content-Type") or "")
        self.assertIn("attachment", h.get("Content-Disposition") or "")
        with zipfile.ZipFile(io.BytesIO(d)) as z:
            sheets = [n for n in z.namelist()
                      if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")]
        self.assertEqual(len(sheets), 6)

    def test_62_export_html(self):
        s, d, h = self.request("/api/export/report.html", raw=True)
        self.assertEqual(s, 200); self.assertIn("text/html", h.get("Content-Type") or "")
        self.assertIn("본 리포트는 자동 점검 결과이며 법적 자문을 대체하지 않습니다.",
                      d.decode("utf-8"))

    def test_63_exports_history(self):
        s, d, h = self.request("/api/exports/history")
        self.assertEqual(s, 200); self.assertTrue(d["exports"])
        self.assertGreaterEqual(len(d["exports"]), 8)

    def test_64_unknown_api_error_shape(self):
        s, d, h = self.request("/api/nope")
        self.assertEqual(s, 404)
        self.assertEqual(set(d), {"error"})
        self.assertEqual(set(d["error"]), {"code", "message"})
        self.assertNotIn("Traceback", json.dumps(d))

    # 65: 초기화는 마지막에 실행한다.
    def test_99_reset(self):
        s, d, h = self.request("/api/reset", "POST", {})
        self.assertEqual(s, 200); self.assertTrue(d["ok"])
        s, d, h = self.request("/api/summary")
        self.assertEqual(d["counts"]["documents"], 0)
        self.assertEqual(d["counts"]["findings_total"], 0)
        self.assertEqual(d["counts"]["checklist"], 20)


if __name__ == "__main__":
    unittest.main()
