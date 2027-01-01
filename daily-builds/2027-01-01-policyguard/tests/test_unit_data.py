import sys, os, tempfile, unittest, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from backend import db, parser, conflicts, diff_engine, compliance, exporter, sample_data


# 합성 문서·사실 생성 헬퍼
def doc(doc_id, doc_type="other", status="active", raw_text="", version="1.0",
        effective_date="", revision_date="", contact=""):
    return {"id": doc_id, "title": f"문서{doc_id}", "doc_type": doc_type,
            "status": status, "raw_text": raw_text, "version": version,
            "effective_date": effective_date, "revision_date": revision_date,
            "contact": contact}


def fact(doc_id, fact_type, value, clause_key="제1조"):
    return {"document_id": doc_id, "fact_type": fact_type, "value": value,
            "clause_key": clause_key, "snippet": f"{fact_type}:{value}"}


def clause(doc_id, clause_id, body, clause_key="제1조", order_index=0):
    return {"id": clause_id, "document_id": doc_id, "clause_key": clause_key,
            "body": body, "heading": "", "order_index": order_index}


class ConflictRuleTests(unittest.TestCase):
    # 규칙 목록
    def test_get_rules_ten(self):
        rules = conflicts.get_rules()
        self.assertEqual(len(rules), 10)
        self.assertEqual([r["rule_code"] for r in rules],
                         ["RET-001", "PROV-001", "OVER-001", "OUT-001", "DEST-001",
                          "MISS-001", "OWN-001", "VAG-001", "VER-001", "SEC-001"])

    def test_retention_mismatch(self):
        docs = [doc(1), doc(2)]
        facts = [fact(1, "retention", "3년"), fact(2, "retention", "5년")]
        out = conflicts.check_retention(docs, [], facts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["rule_code"], "RET-001")
        self.assertEqual(out[0]["severity"], "HIGH")

    def test_retention_same_no_finding(self):
        docs = [doc(1), doc(2)]
        facts = [fact(1, "retention", "3년"), fact(2, "retention", "36개월")]
        self.assertEqual(conflicts.check_retention(docs, [], facts), [])

    def test_third_party_none_vs_provided(self):
        docs = [doc(1, "privacy_policy"), doc(2)]
        facts = [fact(1, "third_party", "none"), fact(2, "third_party", "provided")]
        out = conflicts.check_third_party(docs, [], facts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "CRITICAL")

    def test_third_party_both_provided_no_finding(self):
        docs = [doc(1), doc(2)]
        facts = [fact(1, "third_party", "provided"), fact(2, "third_party", "provided")]
        self.assertEqual(conflicts.check_third_party(docs, [], facts), [])

    def test_overseas_unreported_critical(self):
        docs = [doc(1, "privacy_policy", raw_text="처리방침"), doc(2)]
        facts = [fact(2, "overseas", "present")]
        out = conflicts.check_overseas(docs, [], facts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "CRITICAL")

    def test_overseas_missing_items_high(self):
        docs = [doc(1, "privacy_policy", raw_text="국외 이전 국가 일본")]
        facts = [fact(1, "overseas", "present")]
        out = conflicts.check_overseas(docs, [], facts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "HIGH")
        self.assertIn("시기", out[0]["title"])

    def test_outsourcing_missing(self):
        docs = [doc(1, "privacy_policy"), doc(2)]
        facts = [fact(2, "outsourcing", "present")]
        out = conflicts.check_outsourcing(docs, [], facts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["rule_code"], "OUT-001")

    def test_outsourcing_present_no_finding(self):
        docs = [doc(1, "privacy_policy"), doc(2)]
        facts = [fact(1, "outsourcing", "present"), fact(2, "outsourcing", "present")]
        self.assertEqual(conflicts.check_outsourcing(docs, [], facts), [])

    def test_destruction_different(self):
        docs = [doc(1), doc(2)]
        facts = [fact(1, "destruction", "30일 이내 파기"),
                 fact(2, "destruction", "만료 즉시 파기")]
        out = conflicts.check_destruction(docs, [], facts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "HIGH")

    def test_destruction_same_no_finding(self):
        docs = [doc(1), doc(2)]
        facts = [fact(1, "destruction", "30일 이내 파기"),
                 fact(2, "destruction", "30일 이내 파기")]
        self.assertEqual(conflicts.check_destruction(docs, [], facts), [])

    def test_missing_items(self):
        docs = [doc(1, "privacy_policy", raw_text="처리 목적만 기재")]
        out = conflicts.check_missing_items(docs, [], [])
        self.assertTrue(out)
        self.assertTrue(all(f["rule_code"] == "MISS-001" for f in out))
        self.assertTrue(all(f["severity"] == "HIGH" for f in out))

    def test_missing_items_no_privacy(self):
        self.assertEqual(conflicts.check_missing_items([doc(1)], [], []), [])

    def test_owner_contact_mismatch(self):
        docs = [doc(1, "privacy_policy"), doc(2)]
        facts = [fact(1, "officer", "법무팀장"), fact(2, "officer", "정보보호실장")]
        out = conflicts.check_owner_contact(docs, [], facts)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "MEDIUM")

    def test_owner_contact_same_no_finding(self):
        docs = [doc(1, "privacy_policy"), doc(2)]
        facts = [fact(1, "officer", "법무팀장"), fact(2, "officer", "법무팀장")]
        self.assertEqual(conflicts.check_owner_contact(docs, [], facts), [])

    def test_vague_low_one_per_clause(self):
        docs = [doc(1)]
        clauses = [clause(1, 11, "상당한 기간 내에 처리합니다. 상당한 기간을 둡니다.")]
        out = conflicts.check_vague(docs, clauses, [])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "LOW")

    def test_vague_two_terms_medium(self):
        docs = [doc(1)]
        clauses = [clause(1, 11, "상당한 기간 내에 필요한 범위에서 처리합니다.")]
        out = conflicts.check_vague(docs, clauses, [])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "MEDIUM")

    def test_vague_none(self):
        self.assertEqual(conflicts.check_vague([doc(1)], [clause(1, 11, "30일 이내 처리합니다.")], []), [])

    def test_version_revision_after_effective(self):
        docs = [doc(1, effective_date="2026-12-01", revision_date="2026-12-15")]
        out = conflicts.check_version(docs, [], [])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["rule_code"], "VER-001")

    def test_version_order_inversion(self):
        docs = [doc(1, "terms", version="1.0", effective_date="2026-12-01"),
                doc(2, "terms", version="2.0", effective_date="2026-11-01")]
        out = conflicts.check_version(docs, [], [])
        self.assertEqual(len(out), 1)
        self.assertIn("역전", out[0]["title"])

    def test_security_missing_measures(self):
        docs = [doc(1, raw_text="접근 통제만 시행합니다.")]
        out = conflicts.check_security(docs, [], [])
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["severity"], "HIGH")
        self.assertIn("암호화", out[0]["title"])

    def test_security_all_present_no_finding(self):
        text = " ".join(parser.SECURITY_MEASURES)
        self.assertEqual(conflicts.check_security([doc(1, raw_text=text)], [], []), [])


class SampleIntegrationTests(unittest.TestCase):
    # 테스트별 독립 임시 DB에 샘플 적재
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tmp.name, "test.db")
        db.init_db(self.db_path)
        self.conn = db.connect(self.db_path)
        self.result = sample_data.load_sample(self.conn, reset=True)

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def test_load_sample_counts(self):
        self.assertEqual(self.result, {"documents": 5, "clauses": 43, "facts": 45,
                                       "findings": 25, "checklist_items": 20,
                                       "evidence": 14, "amendments": 5})

    def test_all_ten_rules_present(self):
        counts = db.finding_counts(self.conn)
        codes = {row["rule_code"] for row in counts["by_rule"]}
        self.assertEqual(codes, {"RET-001", "PROV-001", "OVER-001", "OUT-001",
                                 "DEST-001", "MISS-001", "OWN-001", "VAG-001",
                                 "VER-001", "SEC-001"})
        self.assertTrue(all(row["count"] >= 1 for row in counts["by_rule"]))

    def test_finding_severity_counts(self):
        counts = db.finding_counts(self.conn)
        self.assertEqual(counts["by_severity"],
                         {"CRITICAL": 3, "HIGH": 10, "MEDIUM": 4, "LOW": 8})
        self.assertEqual(counts["total"], 25)
        self.assertEqual(counts["open"], 25)

    def test_load_sample_again_without_reset_raises(self):
        with self.assertRaises(ValueError):
            sample_data.load_sample(self.conn, reset=False)

    def test_load_sample_reset_reload(self):
        again = sample_data.load_sample(self.conn, reset=True)
        self.assertEqual(again, self.result)
        self.assertEqual(db.count_rows(self.conn, "documents"), 5)

    def test_run_detection_rerun_keeps_total(self):
        out = conflicts.run_detection(self.conn)
        self.assertEqual(out["count"], 25)
        self.assertEqual(db.count_rows(self.conn, "findings"), 25)

    def test_run_detection_resets_manual_status(self):
        finding = db.list_findings(self.conn)[0]
        db.update_finding_status(self.conn, finding["id"], "resolved", "처리 완료")
        self.assertEqual(db.get_finding(self.conn, finding["id"])["status"], "resolved")
        conflicts.run_detection(self.conn)
        statuses = {f["status"] for f in db.list_findings(self.conn)}
        self.assertEqual(statuses, {"open"})
        self.assertEqual(db.finding_counts(self.conn)["open"], 25)

    def test_compliance_summary(self):
        summary = compliance.summary(self.conn)
        self.assertEqual(summary["pass"], 13)
        self.assertEqual(summary["fail"], 3)
        self.assertEqual(summary["na"], 4)
        self.assertEqual(summary["partial"], 0)
        self.assertEqual(summary["score"], 81.2)
        self.assertEqual(summary["coverage"], 100.0)
        self.assertEqual(summary["grade"], "B")

    def test_compliance_fail_items(self):
        statuses = {r["item_code"]: r["status"] for r in db.list_checklist(self.conn)}
        for code in ("PIPA-05", "PIPA-06", "PIPA-19"):
            self.assertEqual(statuses[code], "fail", code)

    def test_compliance_na_items(self):
        statuses = {r["item_code"]: r["status"] for r in db.list_checklist(self.conn)}
        for code in ("PIPA-11", "PIPA-14", "PIPA-15", "PIPA-16"):
            self.assertEqual(statuses[code], "na", code)

    def test_manual_override_preserved(self):
        db.update_checklist_item(self.conn, "PIPA-05",
                                 {"status": "pass", "manual_override": 1})
        compliance.apply_evaluation(self.conn)
        item = db.get_checklist_item(self.conn, "PIPA-05")
        self.assertEqual(item["status"], "pass")

    def test_manual_override_force_overwrites(self):
        db.update_checklist_item(self.conn, "PIPA-05",
                                 {"status": "pass", "manual_override": 1})
        compliance.apply_evaluation(self.conn, force=True)
        item = db.get_checklist_item(self.conn, "PIPA-05")
        self.assertEqual(item["status"], "fail")

    def test_evidence_counts_and_filter(self):
        rows = db.list_evidence(self.conn)
        self.assertEqual(len(rows), 14)
        for status, expected in (("valid", 8), ("expiring", 2),
                                 ("expired", 2), ("missing", 2)):
            self.assertEqual(len(db.list_evidence(self.conn, status=status)), expected)

    def test_amendment_statuses(self):
        rows = sorted(db.list_amendments(self.conn),
                      key=lambda r: r["amendment_code"])
        self.assertEqual([r["status"] for r in rows],
                         ["draft", "proposed", "approved", "rejected", "applied"])

    def test_status_counts(self):
        counts = diff_engine.status_counts(self.conn)
        self.assertEqual(counts["total"], 5)
        for status in ("draft", "proposed", "approved", "rejected", "applied"):
            self.assertEqual(counts[status], 1)

    def test_suggestion_from_finding_new_and_duplicate(self):
        finding = next(f for f in db.list_findings(self.conn)
                       if f["rule_code"] == "SEC-001")
        created = diff_engine.suggestion_from_finding(self.conn, finding["id"])
        self.assertEqual(created["status"], "draft")
        self.assertEqual(created["finding_id"], finding["id"])
        again = diff_engine.suggestion_from_finding(self.conn, finding["id"])
        self.assertEqual(again["id"], created["id"])
        self.assertEqual(db.count_rows(self.conn, "amendments"), 6)

    def test_transition_error_raises(self):
        draft = next(r for r in db.list_amendments(self.conn)
                     if r["status"] == "draft")
        with self.assertRaises(ValueError):
            diff_engine.transition_amendment(self.conn, draft["id"], "applied")

    def test_applied_transition_error_raises(self):
        applied = next(r for r in db.list_amendments(self.conn)
                       if r["status"] == "applied")
        with self.assertRaises(ValueError):
            diff_engine.transition_amendment(self.conn, applied["id"], "draft")

    def test_csv_exports_bom_and_headers(self):
        builders = [
            (exporter.build_findings_csv, "finding_code"),
            (exporter.build_clauses_csv, "document"),
            (exporter.build_checklist_csv, "item_code"),
            (exporter.build_amendments_csv, "amendment_code"),
            (exporter.build_evidence_csv, "evidence_code"),
            (exporter.build_facts_csv, "document"),
        ]
        for builder, first_header in builders:
            data = builder(self.conn)
            self.assertTrue(data.startswith(b"\xef\xbb\xbf"), builder.__name__)
            first_line = data.decode("utf-8-sig").splitlines()[0]
            self.assertTrue(first_line.startswith(first_header), first_line)

    def test_report_xlsx_sheets(self):
        import io, zipfile
        data = exporter.build_report_xlsx(self.conn)
        self.assertTrue(data.startswith(b"PK"))
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            self.assertIsNone(zf.testzip())
            workbook = zf.read("xl/workbook.xml").decode("utf-8")
        for name in ("요약", "문서", "충돌", "체크리스트", "개정안", "증빙"):
            self.assertIn(f'name="{name}"', workbook)
        self.assertEqual(workbook.count("<sheet "), 6)

    def test_report_html_disclaimer_and_no_external(self):
        html_text = exporter.build_report_html(self.conn)
        self.assertIn("본 리포트는 자동 점검 결과이며 법적 자문을 대체하지 않습니다.", html_text)
        self.assertNotIn("http://", html_text)
        self.assertNotIn("https://", html_text)
        self.assertNotIn("<script", html_text.lower())

    def test_export_filename_extensions(self):
        for kind in ("findings", "clauses", "checklist", "amendments", "evidence", "facts"):
            self.assertTrue(exporter.export_filename(kind).endswith(".csv"))
        self.assertTrue(exporter.export_filename("xlsx").endswith(".xlsx"))
        self.assertTrue(exporter.export_filename("html").endswith(".html"))

    def test_sample_constants(self):
        self.assertEqual(sample_data.SEED, 20270101)
        self.assertEqual(sample_data.COMPANY["industry"], "B2B SaaS")
        self.assertTrue(sample_data.COMPANY["name"])
        self.assertTrue(sample_data.COMPANY["dpo"])


if __name__ == "__main__":
    unittest.main()
