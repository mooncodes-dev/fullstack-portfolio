import io
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from backend import db, exporter, parsers, sample_data, scoring, signals, cohort, playbooks

import re
import shutil
import xml.etree.ElementTree as ET


def _seeded_conn(test, today="2026-12-31"):
    tmp = tempfile.mkdtemp()
    test.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
    conn = db.init_db(os.path.join(tmp, "test.db"))
    test.addCleanup(conn.close)
    result = sample_data.seed_sample_data(conn, today=today)
    return conn, result


def _first_line(data):
    return data.decode("utf-8-sig").splitlines()[0]


class TestCsvSafeAndBuildCsv(unittest.TestCase):
    def test_csv_safe_formula_prefixes(self):
        self.assertEqual(exporter.csv_safe("=1+1"), "'=1+1")
        self.assertEqual(exporter.csv_safe("+cmd|' /C calc'!A0"), "'+cmd|' /C calc'!A0")
        self.assertEqual(exporter.csv_safe("-2+3"), "'-2+3")
        self.assertEqual(exporter.csv_safe("@SUM(A1)"), "'@SUM(A1)")

    def test_csv_safe_whitespace_bypass(self):
        self.assertEqual(exporter.csv_safe(" =1"), "' =1")
        self.assertEqual(exporter.csv_safe("\t=1"), "'\t=1")
        self.assertEqual(exporter.csv_safe("  +1"), "'  +1")
        self.assertEqual(exporter.csv_safe("\r@x"), "'\r@x")

    def test_csv_safe_passthrough(self):
        self.assertEqual(exporter.csv_safe("정상 텍스트"), "정상 텍스트")
        self.assertEqual(exporter.csv_safe(123), 123)
        self.assertEqual(exporter.csv_safe(None), "")
        self.assertEqual(exporter.csv_safe(3.14), 3.14)
        self.assertEqual(exporter.csv_safe(""), "")

    def test_build_csv_bom_crlf_and_escape(self):
        data = exporter.build_csv(["a", "b"], [["=1+1", "ok"], [1, None]])
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertIn(b"\r\n", data)
        text = data.decode("utf-8-sig")
        self.assertIn("'=1+1", text)
        self.assertTrue(text.startswith("a,b\r\n"))

    def test_build_csv_quoting(self):
        data = exporter.build_csv(["a"], [['x,"y"'], ["줄1\n줄2"]])
        text = data.decode("utf-8-sig")
        self.assertIn('"x,""y"""', text)
        self.assertIn('"줄1\n줄2"', text)

    def _seeded_reports(self):
        conn, _ = _seeded_conn(self)
        health = scoring.build_health_report(conn, today="2026-12-31")
        risk = signals.build_risk(conn, today="2026-12-31")
        cohorts = cohort.cohort_analysis(conn, today="2026-12-31")
        runs = playbooks.runs_overview(conn, today="2026-12-31")
        return conn, health, risk, cohorts, runs

    def test_accounts_csv_header_and_neutralization(self):
        _, health, _, _, _ = self._seeded_reports()
        self.assertTrue(_first_line(exporter.accounts_csv_bytes(health)).startswith(
            "계정코드,고객명,세그먼트,플랜,MRR,"))
        evil = json.loads(json.dumps(health))
        items = evil.get("rows") or []
        self.assertTrue(items)
        items[0]["name"] = "=HYPERLINK(\"http://example.invalid\")"
        text = exporter.accounts_csv_bytes(evil).decode("utf-8-sig")
        self.assertIn("'=HYPERLINK", text)
        self.assertNotIn(",=HYPERLINK", text)

    def test_signals_csv_header_and_neutralization(self):
        conn, _, risk, _, _ = self._seeded_reports()
        rows = db.list_signals(conn)
        self.assertTrue(_first_line(exporter.signals_csv_bytes(rows)).startswith(
            "계정코드,고객명,시그널코드,"))
        evil = [dict(rows[0], account_name="+cmd", title="@SUM(A1)")]
        text = exporter.signals_csv_bytes(evil).decode("utf-8-sig")
        self.assertIn("'+cmd", text)
        self.assertIn("'@SUM(A1)", text)

    def test_cohort_csv_header(self):
        _, _, _, cohorts, _ = self._seeded_reports()
        monthly = cohorts.get("monthly", cohorts) if isinstance(cohorts, dict) else cohorts
        self.assertTrue(_first_line(exporter.cohort_csv_bytes(monthly)).startswith(
            "코호트,규모,초기MRR,M0,"))

    def test_runs_csv_header_and_neutralization(self):
        _, _, _, _, runs = self._seeded_reports()
        items = runs["items"]
        self.assertTrue(_first_line(exporter.runs_csv_bytes(items)).startswith(
            "실행코드,플레이북코드,"))
        evil = [dict(items[0], account_name="=HYPERLINK(1)")]
        self.assertIn("'=HYPERLINK", exporter.runs_csv_bytes(evil).decode("utf-8-sig"))


class TestXlsx(unittest.TestCase):
    def _open(self, data):
        zf = zipfile.ZipFile(io.BytesIO(data))
        self.assertIsNone(zf.testzip())
        return zf

    def test_build_xlsx_structure(self):
        data = exporter.build_xlsx([("시트1", ["이름", "값"], [["테스트", 123], ["=cmd", None]])])
        zf = self._open(data)
        for name in ("[Content_Types].xml", "_rels/.rels", "xl/workbook.xml",
                     "xl/_rels/workbook.xml.rels", "xl/styles.xml",
                     "xl/worksheets/sheet1.xml"):
            self.assertIn(name, zf.namelist())
        for name in zf.namelist():
            if name.endswith((".xml", ".rels")):
                ET.fromstring(zf.read(name))
        self.assertIn("시트1", zf.read("xl/workbook.xml").decode("utf-8"))
        sheet = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertIn("테스트", sheet)
        self.assertIn("123", sheet)

    def test_xlsx_xml_escaping(self):
        data = exporter.build_xlsx([("s", ["h"], [["<script>&\"'"]])])
        zf = self._open(data)
        sheet = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
        self.assertNotIn("<script>", sheet)
        self.assertIn("&lt;script&gt;", sheet)
        ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))

    def test_xlsx_sheet_name_sanitized(self):
        data = exporter.build_xlsx([("a/b[c]:d*?e" + "x" * 40, ["h"], [[1]])])
        workbook = self._open(data).read("xl/workbook.xml").decode("utf-8")
        root = ET.fromstring(workbook)
        names = [el.get("name") for el in root.iter() if el.tag.endswith("sheet")]
        self.assertEqual(len(names), 1)
        self.assertLessEqual(len(names[0]), 31)
        for ch in "/[]:*?\\":
            self.assertNotIn(ch, names[0])

    def test_workbook_and_runs_workbook(self):
        conn, _ = _seeded_conn(self)
        health = scoring.build_health_report(conn, today="2026-12-31")
        risk = signals.build_risk(conn, today="2026-12-31")
        cohorts = cohort.cohort_analysis(conn, today="2026-12-31")
        runs = playbooks.runs_overview(conn, today="2026-12-31")
        audit = db.list_audit(conn)
        zf = self._open(exporter.workbook_bytes(health, risk, cohorts, runs, audit))
        for i in range(1, 8):
            self.assertIn(f"xl/worksheets/sheet{i}.xml", zf.namelist())
        workbook = zf.read("xl/workbook.xml").decode("utf-8")
        for name in ("요약", "고객 헬스스코어", "이탈 시그널", "월별 코호트",
                     "주별 코호트", "플레이북 실행", "감사 로그"):
            self.assertIn(name, workbook)
        zf2 = self._open(exporter.runs_workbook_bytes(runs["items"]))
        sheets = [n for n in zf2.namelist() if n.startswith("xl/worksheets/sheet")]
        self.assertEqual(len(sheets), 1)

    def test_build_report_html(self):
        conn, _ = _seeded_conn(self)
        health = scoring.build_health_report(conn, today="2026-12-31")
        items = health.get("items") or health.get("accounts") or []
        if items:
            items[0]["name"] = "<b>x</b>"
        context = {"today": health["today"], "generated_at": health["generated_at"],
                   "health_report": health,
                   "risk": signals.build_risk(conn, today="2026-12-31"),
                   "cohorts": cohort.cohort_analysis(conn, today="2026-12-31"),
                   "runs_overview": playbooks.runs_overview(conn, today="2026-12-31"),
                   "version": "1.0.0"}
        html = exporter.build_report_html(context)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("<title>", html)
        self.assertIn("ChurnGuard 리텐션 리포트", html)
        self.assertNotIn("<script", html.lower())
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)
        self.assertNotIn("<b>x</b>", html)

    def test_account_report_html(self):
        detail = {
            "item": {"id": 1, "account_code": "ACC-0001", "name": "가상회사",
                     "industry": "IT서비스", "segment": "SMB", "plan": "Starter",
                     "mrr": 100000, "seats_licensed": 5, "csm_owner": "가상담당",
                     "signup_date": "2026-01-01", "renewal_date": "2027-01-01",
                     "status": "active"},
            "health": {"score": 80, "health_score": 80, "grade": "HEALTHY",
                       "components": {"usage": 80, "seats": 80, "payment": 80,
                                      "tickets": 80, "onboarding": 80}},
            "usage_series": [{"usage_date": "2026-12-30", "active_seats": 3,
                              "sessions": 5, "key_actions": 7, "api_calls": 9},
                             {"usage_date": "2026-12-31", "active_seats": 4,
                              "sessions": 6, "key_actions": 8, "api_calls": 10}],
            "invoices": [], "tickets": [], "milestones": [], "users": [],
            "signals": [], "runs": [], "today": "2026-12-31",
        }
        html = exporter.account_report_html(detail)
        self.assertTrue(html.startswith("<!DOCTYPE html>"))
        self.assertIn("ACC-0001", html)
        self.assertIn("가상회사", html)
        self.assertNotIn("<script", html.lower())
        self.assertIn("<svg", html)


class TestParsers(unittest.TestCase):
    def test_decode_bom_and_utf8(self):
        text, enc = parsers.decode_csv("계정코드\nACC-0001\n".encode("utf-8-sig"))
        self.assertEqual(enc, "utf-8-sig")
        self.assertNotIn("\ufeff", text)
        text, enc = parsers.decode_csv("계정코드\nACC-0001\n".encode("utf-8"))
        self.assertEqual(enc, "utf-8")
        self.assertIn("계정코드", text)

    def test_decode_cp949_and_broken(self):
        raw = "계정코드,고객명\nACC-0001,가나다\n".encode("cp949")
        text, enc = parsers.decode_csv(raw)
        self.assertIn(enc, ("cp949", "euc-kr"))
        self.assertIn("가나다", text)
        text, enc = parsers.decode_csv(b"\xff\xfe\x00\x9c\x81")
        self.assertIsInstance(text, str)
        self.assertIsInstance(enc, str)

    def test_parse_accounts_korean(self):
        raw = ("계정코드,고객명,업종,세그먼트,플랜,MRR,계약좌석,담당,가입일,갱신일,상태\n"
               "ACC-0001,가상회사,제조,SMB,Starter,\"1,200,000\",10,가상담당,2026.01.05,2027-01-05,active\n"
               "ACC-0002,가상회사2,유통,SMB,Starter,100000,5,가상담당,2026-1-5,2027-01-05,CHURNED\n")
        result = parsers.parse_accounts_csv(raw.encode("utf-8-sig"))
        self.assertEqual(result["header_map"].get("account_code"), "계정코드")
        self.assertEqual(result["header_map"].get("name"), "고객명")
        self.assertEqual(len(result["rows"]), 2)
        self.assertEqual(result["rows"][0]["mrr"], 1200000.0)
        self.assertEqual(result["rows"][0]["signup_date"], "2026-01-05")
        self.assertEqual(result["rows"][1]["signup_date"], "2026-01-05")
        self.assertEqual(result["rows"][1]["status"], "churned")

    def test_parse_accounts_english(self):
        raw = ("Account Code,Company,MRR,Seats Licensed,Signup Date\n"
               "ACC-0001,Virtual Co,100000,5,2026-01-05\n")
        result = parsers.parse_accounts_csv(raw.encode())
        self.assertEqual(len(result["rows"]), 1)
        self.assertIn("account_code", result["header_map"])
        self.assertIn("name", result["header_map"])
        self.assertEqual(result["rows"][0]["seats_licensed"], 5)

    def test_parse_accounts_errors(self):
        raw = ("계정코드,고객명,MRR,가입일\n"
               "ACC-0001,,100000,2026-01-05\n"
               "ACC-0002,가상회사,abc,2026-01-05\n"
               "ACC-0003,가상회사,100000,2026-13-40\n")
        result = parsers.parse_accounts_csv(raw.encode())
        self.assertEqual(result["rows"], [])
        self.assertTrue(any(e["row"] == 2 for e in result["errors"]))
        self.assertGreaterEqual(len(result["errors"]), 3)

    def test_parse_accounts_missing_header_and_empty(self):
        result = parsers.parse_accounts_csv("계정코드,MRR\nACC-0001,100\n".encode())
        self.assertEqual(result["rows"], [])
        self.assertTrue(any(e["row"] == 1 for e in result["errors"]))
        result = parsers.parse_accounts_csv(b"")
        self.assertTrue(any(e["row"] == 1 for e in result["errors"]))

    def test_parse_accounts_defaults(self):
        raw = "고객명\n가상회사\n"
        result = parsers.parse_accounts_csv(raw.encode())
        self.assertEqual(len(result["rows"]), 1)
        self.assertEqual(result["rows"][0]["seats_licensed"], 1)

    def test_parse_usage(self):
        raw = ("계정코드,사용일,활성좌석,세션,핵심행동,API호출\n"
               "ACC-0001,20260105,\"1,200\",-3,10,20\n")
        result = parsers.parse_usage_csv(raw.encode())
        self.assertEqual(len(result["rows"]), 1)
        row = result["rows"][0]
        self.assertEqual(row["account_code"], "ACC-0001")
        self.assertEqual(row["usage_date"], "2026-01-05")
        self.assertEqual(row["active_seats"], 1200)
        self.assertEqual(row["sessions"], 0)

    def test_parse_usage_errors(self):
        raw = "계정코드,사용일,활성좌석\nACC-0001,2026-99-99,1\n"
        result = parsers.parse_usage_csv(raw.encode())
        self.assertEqual(result["rows"], [])
        self.assertTrue(result["errors"])
        result = parsers.parse_usage_csv("고객명\n가상회사\n".encode())
        self.assertTrue(any(e["row"] == 1 for e in result["errors"]))

    def test_parse_invoices(self):
        rows = ["계정코드,청구번호,청구일,금액,상태,기한,결제일"]
        for i, status in enumerate(("paid", "open", "failed", "void", "weird"), 1):
            rows.append(f"ACC-0001,INV-{i},2026-01-01,100000,{status},,")
        rows.append("ACC-0001,INV-9,2026-01-01,-5,paid,,")
        result = parsers.parse_invoices_csv(("\n".join(rows) + "\n").encode())
        self.assertEqual([r["status"] for r in result["rows"]],
                         ["paid", "open", "failed", "void"])
        self.assertEqual(result["rows"][0]["due_date"], "2026-01-15")
        self.assertFalse(result["rows"][0].get("paid_at"))
        self.assertGreaterEqual(len(result["errors"]), 2)

    def test_parse_tickets(self):
        raw = ("계정코드,티켓번호,제목,분류,우선순위,상태,개설일,CSAT\n"
               "ACC-0001,TCK-0001,가상문의,기술지원,urgent,open,2026-01-01,9\n"
               "ACC-0001,TCK-0002,가상문의2,기타,weird,weird,2026-01-02,\n"
               "ACC-0001,TCK-0003,가상문의3,기타,low,open,not-a-date,\n")
        result = parsers.parse_tickets_csv(raw.encode())
        self.assertEqual(len(result["rows"]), 2)
        self.assertEqual(result["rows"][0]["priority"], "urgent")
        self.assertEqual(result["rows"][0]["csat"], 0)
        self.assertNotEqual(result["rows"][1]["priority"], "weird")
        self.assertNotEqual(result["rows"][1]["status"], "weird")
        self.assertTrue(result["errors"])

    def test_parse_milestones(self):
        raw = ("계정코드,마일스톤코드,마일스톤명,순서,목표일,완료일\n"
               "ACC-0001,M1_KICKOFF,,0,-5,\n")
        result = parsers.parse_milestones_csv(raw.encode())
        self.assertEqual(len(result["rows"]), 1)
        row = result["rows"][0]
        self.assertEqual(row["milestone_name"], "M1_KICKOFF")
        self.assertEqual(row["sequence"], 1)
        self.assertEqual(row["target_day"], 7)
        self.assertFalse(row.get("completed_at"))

    def test_parse_users(self):
        rows = ["계정코드,이름,역할,챔피언,퇴사일"]
        for i, champ in enumerate(("예", "Y", "true", "1", "아니오", ""), 1):
            rows.append(f"ACC-0001,가상사용자{i},superuser,{champ},")
        result = parsers.parse_users_csv(("\n".join(rows) + "\n").encode())
        self.assertEqual([r["is_champion"] for r in result["rows"]],
                         [1, 1, 1, 1, 0, 0])
        self.assertTrue(all(r["role"] == "member" for r in result["rows"]))
        self.assertTrue(all(not r.get("left_at") for r in result["rows"]))


class TestDb(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.conn = db.init_db(os.path.join(self.tmp, "test.db"))

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _account(self, **kw):
        data = {"name": "가상회사"}
        data.update(kw)
        return db.create_account(self.conn, data)

    def test_init_counts_and_dates(self):
        for table in ("accounts", "account_users", "usage_daily", "invoices",
                      "onboarding_milestones", "tickets", "signals", "playbooks",
                      "playbook_runs"):
            self.assertEqual(db.count_rows(self.conn, table), 0, table)
        self.assertRegex(db.now_kst(), r"^\d{4}-\d{2}-\d{2}")
        self.assertRegex(db.today_kst(), r"^\d{4}-\d{2}-\d{2}$")
        self.assertEqual(db.add_days("2026-12-31", 1), "2027-01-01")
        self.assertEqual(db.add_days("2026-03-01", -1), "2026-02-28")

    def test_create_account_codes_and_duplicate(self):
        a = self._account()
        b = self._account(name="가상회사2")
        self.assertEqual(a["account_code"], "ACC-0001")
        self.assertEqual(b["account_code"], "ACC-0002")
        with self.assertRaises(ValueError) as cm:
            self._account(account_code="ACC-0002")
        self.assertIn("duplicate_account_code", str(cm.exception))
        with self.assertRaises(ValueError):
            db.create_account(self.conn, {"name": "  "})

    def test_create_account_defaults_and_normalization(self):
        a = self._account(signup_date="2026-01-05", mrr=-100, seats_licensed=0,
                          status="foo")
        self.assertEqual(a["contract_start_date"], "2026-01-05")
        self.assertEqual(a["renewal_date"], "2027-01-05")
        self.assertEqual(a["status"], "active")
        self.assertEqual(a["segment"], "SMB")
        self.assertEqual(a["plan"], "Starter")
        self.assertEqual(a["mrr"], 0)
        self.assertEqual(a["seats_licensed"], 1)
        b = self._account(signup_date=db.today_kst())
        self.assertEqual(b["signup_date"], db.today_kst())
        c = self._account(status="churned")
        self.assertTrue(c["churned_at"])

    def test_update_account(self):
        a = self._account()
        updated = db.update_account(self.conn, a["id"],
                                    {"name": "가상회사변경", "mrr": 123000,
                                     "unknown_field": "x"})
        self.assertEqual(updated["name"], "가상회사변경")
        self.assertEqual(updated["mrr"], 123000)
        with self.assertRaises(KeyError):
            db.update_account(self.conn, 999999, {"name": "가상회사"})
        with self.assertRaises(ValueError):
            db.update_account(self.conn, a["id"], {"name": " "})

    def test_create_user(self):
        a = self._account()
        user = db.create_user(self.conn, a["id"],
                              {"name": "가상사용자", "role": "zzz", "is_champion": 1})
        self.assertEqual(user["role"], "member")
        self.assertEqual(user["is_champion"], 1)
        with self.assertRaises(ValueError) as cm:
            db.create_user(self.conn, 999999, {"name": "가상사용자"})
        self.assertIn("invalid_account", str(cm.exception))

    def test_usage_upsert_and_series(self):
        a = self._account()
        first = db.upsert_usage_daily(self.conn, a["id"], "2026-12-31", 3, 5, 7, 9)
        second = db.upsert_usage_daily(self.conn, a["id"], "2026-12-31", 4, 6, 8, 10)
        self.assertEqual(first, second)
        self.assertEqual(db.count_rows(self.conn, "usage_daily"), 1)
        series = db.get_usage_series(self.conn, a["id"], 5, "2026-12-31")
        self.assertEqual(len(series), 5)
        self.assertEqual(series[-1]["usage_date"], "2026-12-31")
        self.assertEqual(series[-1]["active_seats"], 4)
        self.assertEqual(series[0]["active_seats"], 0)
        with self.assertRaises(ValueError) as cm:
            db.upsert_usage_daily(self.conn, a["id"], "2026-99-99", 1, 1, 1)
        self.assertIn("invalid_date", str(cm.exception))

    def test_invoices(self):
        a = self._account()
        inv1 = db.create_invoice(self.conn, a["id"],
                                 {"invoice_date": "2026-12-01", "amount": 100000,
                                  "status": "paid"})
        inv2 = db.create_invoice(self.conn, a["id"],
                                 {"invoice_date": "2026-12-02", "amount": 100000})
        self.assertEqual(inv1["invoice_number"], "INV-202612-001")
        self.assertEqual(inv2["invoice_number"], "INV-202612-002")
        self.assertTrue(inv1["paid_at"])
        with self.assertRaises(ValueError) as cm:
            db.create_invoice(self.conn, a["id"],
                              {"invoice_date": "2026-12-03", "amount": 1,
                               "status": "weird"})
        self.assertIn("invalid_status", str(cm.exception))
        with self.assertRaises(ValueError) as cm:
            db.create_invoice(self.conn, a["id"],
                              {"invoice_date": "2026-12-03", "amount": "abc"})
        self.assertIn("invalid_amount", str(cm.exception))
        row, created = db.upsert_invoice(
            self.conn, a["id"], {"invoice_number": "INV-202612-001",
                                 "invoice_date": "2026-12-01", "amount": 200000})
        self.assertFalse(created)
        self.assertEqual(row["amount"], 200000)
        _, created = db.upsert_invoice(
            self.conn, a["id"], {"invoice_number": "INV-202612-099",
                                 "invoice_date": "2026-12-05", "amount": 1})
        self.assertTrue(created)

    def test_tickets_and_milestones(self):
        a = self._account()
        ticket = db.create_ticket(self.conn, a["id"],
                                  {"subject": "가상문의", "opened_at": "2026-12-01"})
        self.assertEqual(ticket["ticket_number"], "TCK-0001")
        _, created = db.upsert_ticket(
            self.conn, a["id"], {"ticket_number": "TCK-0099",
                                 "subject": "가상문의", "opened_at": "2026-12-01"})
        self.assertTrue(created)
        _, created = db.upsert_ticket(
            self.conn, a["id"], {"ticket_number": "TCK-0099",
                                 "subject": "가상문의수정", "opened_at": "2026-12-01"})
        self.assertFalse(created)
        db.upsert_milestone(self.conn, a["id"],
                            {"milestone_code": "M1", "milestone_name": "가상단계",
                             "sequence": 1, "target_day": 3})
        db.upsert_milestone(self.conn, a["id"],
                            {"milestone_code": "M1", "milestone_name": "가상단계2",
                             "sequence": 1, "target_day": 3,
                             "completed_at": "2026-12-02"})
        self.assertEqual(db.count_rows(self.conn, "onboarding_milestones"), 1)
        progress = db.get_milestone_progress(self.conn, a["id"])
        self.assertEqual(progress["total"], 1)
        self.assertEqual(progress["completed"], 1)
        self.assertEqual(progress["completion_pct"], 100.0)

    def test_playbooks_and_runs(self):
        inserted = db.ensure_default_playbooks(self.conn, playbooks.DEFAULT_PLAYBOOKS)
        self.assertGreater(inserted, 0)
        self.assertEqual(
            db.ensure_default_playbooks(self.conn, playbooks.DEFAULT_PLAYBOOKS), 0)
        rows = db.list_playbooks(self.conn)
        self.assertTrue(rows)
        self.assertIsInstance(rows[0]["steps"], list)
        order = {"urgent": 0, "high": 1, "medium": 2}
        keys = [order.get(r["priority"], 3) for r in rows]
        self.assertEqual(keys, sorted(keys))
        pb = db.get_playbook_by_signal(self.conn, "USAGE_DROP")
        self.assertEqual(pb["code"], "PB-USAGE-DROP")
        a = self._account()
        run = db.create_run(self.conn, pb["id"], a["id"], "USAGE_DROP",
                            due_date="2027-01-05")
        self.assertRegex(run["run_code"], r"^RUN-\d{8}-001$")
        self.assertEqual(len(db.list_run_activity(self.conn, run["id"])), 1)
        self.assertTrue(db.has_active_run(self.conn, a["id"], "USAGE_DROP"))
        db.update_run(self.conn, run["id"], {"status": "done"})
        self.assertFalse(db.has_active_run(self.conn, a["id"], "USAGE_DROP"))

    def test_count_rows_whitelist_and_audit(self):
        self.assertEqual(db.count_rows(self.conn, "sqlite_sequence"), 0)
        self.assertEqual(db.count_rows(self.conn, "unknown"), 0)
        before = db.count_rows(self.conn, "audit_log") if db.count_rows(
            self.conn, "audit_log") else len(db.list_audit(self.conn, 1000))
        for i in range(4):
            db.log_audit(self.conn, "tester", f"action{i}", "account", "1", "")
        rows = db.list_audit(self.conn, 3)
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[0]["action"], "action3")
        self.assertGreater(len(db.list_audit(self.conn, 1000)), before)

    def test_settings_roundtrip(self):
        self.assertIsNone(db.get_setting(self.conn, "missing_key"))
        self.assertEqual(db.get_setting(self.conn, "missing_key", "d"), "d")
        db.set_setting(self.conn, "k", "v1")
        db.set_setting(self.conn, "k", "v2")
        self.assertEqual(db.get_setting(self.conn, "k"), "v2")

    def test_delete_account_cascade_and_reset(self):
        a = self._account()
        db.create_user(self.conn, a["id"], {"name": "가상사용자"})
        db.upsert_usage_daily(self.conn, a["id"], "2026-12-31", 1, 1, 1)
        db.create_invoice(self.conn, a["id"],
                          {"invoice_date": "2026-12-01", "amount": 1000})
        db.create_ticket(self.conn, a["id"],
                         {"subject": "가상문의", "opened_at": "2026-12-01"})
        db.upsert_milestone(self.conn, a["id"], {"milestone_code": "M1"})
        db.replace_signals(self.conn, [{
            "account_id": a["id"], "signal_code": "USAGE_DROP",
            "severity": "HIGH", "title": "가상시그널", "detail": "",
            "value": 1, "threshold": 2, "detected_at": "2026-12-31T00:00:00+09:00",
        }])
        db.ensure_default_playbooks(self.conn, playbooks.DEFAULT_PLAYBOOKS)
        pb = db.get_playbook_by_signal(self.conn, "USAGE_DROP")
        db.create_run(self.conn, pb["id"], a["id"], "USAGE_DROP")
        db.delete_account(self.conn, a["id"])
        for table in ("accounts", "account_users", "usage_daily", "invoices",
                      "tickets", "onboarding_milestones", "signals",
                      "playbook_runs", "playbook_activity"):
            self.assertEqual(db.count_rows(self.conn, table), 0, table)
        self._account()
        db.reset_all_data(self.conn)
        self.assertEqual(db.count_rows(self.conn, "accounts"), 0)
        self.assertEqual(db.count_rows(self.conn, "playbooks"), 0)


class TestSampleData(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.conn = db.init_db(os.path.join(self.tmp, "test.db"))

    def tearDown(self):
        self.conn.close()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_seed_counts(self):
        result = sample_data.seed_sample_data(self.conn, today="2026-12-31")
        self.assertIs(result["seeded"], True)
        self.assertEqual(result["accounts"], 80)
        self.assertGreater(result["usage_rows"], 5000)
        self.assertGreater(result["invoices"], 300)
        self.assertGreater(result["tickets"], 50)
        self.assertGreater(result["users"], 100)
        self.assertEqual(result["milestones"], 480)
        self.assertGreaterEqual(result["signals"], 20)
        self.assertGreaterEqual(result["runs"], 10)

    def test_seed_idempotent_and_deterministic(self):
        first = sample_data.seed_sample_data(self.conn, today="2026-12-31")
        second = sample_data.seed_sample_data(self.conn, today="2026-12-31")
        self.assertIs(second["seeded"], False)
        self.assertEqual(second["reason"], "already_seeded")
        conn2, other = _seeded_conn(self)
        self.assertEqual(first, other)
        forced = sample_data.seed_sample_data(self.conn, force=True,
                                              today="2026-12-31")
        self.assertEqual(first, forced)

    def test_seed_account_states_and_codes(self):
        sample_data.seed_sample_data(self.conn, today="2026-12-31")
        accounts = db.list_accounts(self.conn, include_churned=True)
        self.assertEqual(len(accounts), 80)
        self.assertEqual(sum(a["status"] == "active" for a in accounts), 70)
        churned = [a for a in accounts if a["status"] == "churned"]
        self.assertEqual(len(churned), 10)
        self.assertTrue(all(a["churned_at"] for a in churned))
        codes = [a["account_code"] for a in accounts]
        self.assertEqual(len(set(codes)), 80)
        self.assertEqual(min(codes), "ACC-0001")
        self.assertEqual(max(codes), "ACC-0080")

    def test_seed_signals_runs_audit(self):
        sample_data.seed_sample_data(self.conn, today="2026-12-31")
        rows = db.list_signals(self.conn)
        self.assertTrue(rows)
        codes = {r["signal_code"] for r in rows}
        for code in ("USAGE_DROP", "PAYMENT_FAILED", "CHAMPION_LEFT",
                     "ONBOARDING_STALL", "SEAT_CONTRACTION", "TICKET_SPIKE",
                     "LOW_ENGAGEMENT"):
            self.assertIn(code, codes)
        self.assertGreater(db.count_rows(self.conn, "playbook_runs"), 0)
        actions = {r["action"] for r in db.list_audit(self.conn, 1000)}
        self.assertTrue(actions & {"sample_seed", "risk_run"})

    def test_sample_csv_bytes(self):
        cases = ((sample_data.sample_accounts_csv_bytes, "계정코드"),
                 (sample_data.sample_usage_csv_bytes, "사용일"),
                 (sample_data.sample_invoices_csv_bytes, "청구번호"))
        for func, header in cases:
            data = func()
            self.assertTrue(data.startswith(b"\xef\xbb\xbf"), func.__name__)
            lines = data.decode("utf-8-sig").splitlines()
            self.assertIn(header, lines[0])
            self.assertGreaterEqual(len(lines), 2)


if __name__ == "__main__":
    unittest.main()
