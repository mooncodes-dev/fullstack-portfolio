#!/usr/bin/env python3
"""Unit tests for LedgerGuard — stdlib unittest (no pytest required).

Run:
    python3 tests/test_unit.py -v
"""
from __future__ import annotations

import io
import json
import os
import re
import sys
import tempfile
import unittest
import zipfile
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import audit, classifier, compliance, db, engine, exporter, parsers, sample_data  # noqa: E402


def make_txn(**kw):
    base = {
        "id": kw.get("id", "T-1"), "source": "card", "direction": "out",
        "txn_date": "2026-11-10", "txn_time": "12:00", "merchant": "테스트상호",
        "merchant_key": "테스트상호", "biz_no": "", "amount": 11000,
        "supply_amount": None, "vat_amount": None, "given_supply": None, "given_vat": None,
        "approval_no": "", "evidence_no": "", "evidence_type": "", "memo": "",
        "account_code": "811", "account_name": "복리후생비", "vat_treatment": "DEDUCT",
        "confidence": 0.8, "class_reason": "", "journal": [], "review_status": "미검토",
        "review_memo": "", "raw": {}, "file_name": "", "file_hash": "", "row_no": 1,
    }
    base.update(kw)
    return base


class ParserTests(unittest.TestCase):
    def test_detect_encoding_variants(self):
        text = "승인일자,가맹점명,승인금액\n2026-11-01,한빛식당,\"45,000\"\n"
        self.assertEqual(parsers.detect_encoding(b"\xef\xbb\xbf" + text.encode("utf-8")), "utf-8-sig")
        self.assertEqual(parsers.detect_encoding(text.encode("utf-8")), "utf-8")
        self.assertEqual(parsers.detect_encoding(text.encode("cp949")), "cp949")

    def test_card_korean_header_variants_and_formats(self):
        csv_text = (
            "# 가상 샘플\n"
            "사용일자,사용시간,가맹점,사업자등록번호,이용금액,승인번호,카드번호,내역,승인구분\n"
            "2026.11.03,1430,스타벅스 역삼점,123-45-67890,\"1,200원\",001234,\"0000-****-0001\",팀 커피,승인\n"
            "20261104,09:05,한빛식당,123-45-67891,\"₩45,000\",001235,0000-****-0001,식대,승인\n"
            "2026/11/05,,\"가상 취소처\",,\" (12,300) \",,0000-****-0001,취소 건,취소\n"
        )
        result = parsers.parse_text(csv_text, "card", "card.csv")
        rep = result["report"]
        self.assertEqual(rep["parsed"], 3)
        self.assertEqual(rep["skipped"], 0)
        t0, t1, t2 = result["transactions"]
        self.assertEqual(t0["txn_date"], "2026-11-03")
        self.assertEqual(t0["txn_time"], "14:30")
        self.assertEqual(t0["amount"], 1200)
        self.assertEqual(t0["approval_no"], "001234")  # leading zeros preserved
        self.assertEqual(t0["biz_no"], "123-45-67890")
        self.assertEqual(t1["txn_date"], "2026-11-04")
        self.assertEqual(t1["amount"], 45000)
        self.assertEqual(t2["txn_date"], "2026-11-05")
        self.assertEqual(t2["amount"], -12300)  # 취소 -> negative
        self.assertEqual(t0["merchant_key"], "스타벅스역삼점")

    def test_bank_separate_and_single_amount_columns(self):
        text = (
            "거래일자,적요,거래처명,출금액,입금액,거래후잔액,거래번호\n"
            "2026-11-05,사무실 임대료,빌딩관리,\"1,200,000\",,\"8,800,000\",B1\n"
            "2026-11-01,매출 입금,가상 거래처A,,\"5,000,000\",\"10,000,000\",B2\n"
        )
        res = parsers.parse_text(text, "bank", "bank.csv")
        out_txn, in_txn = res["transactions"]
        self.assertEqual(out_txn["direction"], "out")
        self.assertEqual(out_txn["amount"], 1200000)
        self.assertEqual(in_txn["direction"], "in")
        self.assertEqual(in_txn["amount"], 5000000)

        single = (
            "날짜,내용,금액,입출금구분\n"
            "2026-11-06,출금 테스트,\"30,000\",출금\n"
            "2026-11-07,입금 테스트,\"50,000\",입금\n"
        )
        res2 = parsers.parse_text(single, "bank", "bank2.csv")
        self.assertEqual(res2["transactions"][0]["direction"], "out")
        self.assertEqual(res2["transactions"][0]["amount"], 30000)
        self.assertEqual(res2["transactions"][1]["direction"], "in")

    def test_invoice_headers_and_excel_serial_date(self):
        # 46300 as Excel serial date
        serial = 46300
        expected = (date(1899, 12, 30)).toordinal() + serial
        expected_iso = date.fromordinal(expected).isoformat()
        text = (
            "작성일자,공급자상호,사업자등록번호,공급가액,세액,합계금액,문서번호,증빙종류,품목명\n"
            f"{serial},소프트웨어랩,111-22-33333,\"300,000\",\"30,000\",\"330,000\",T-001,세금계산서,라이선스\n"
            "2026년 11월 5일,한빛문구,111-22-33334,\"50,000\",\"5,000\",\"55,000\",T-002,세금계산서,문구\n"
        )
        res = parsers.parse_text(text, "invoice", "inv.csv")
        t0, t1 = res["transactions"]
        self.assertEqual(t0["txn_date"], expected_iso)
        self.assertEqual(t1["txn_date"], "2026-11-05")
        self.assertEqual(t0["supply_amount"], 300000)
        self.assertEqual(t0["vat_amount"], 30000)
        self.assertEqual(t0["evidence_no"], "T-001")
        self.assertEqual(t0["evidence_type"], "세금계산서")

    def test_amount_and_date_edge_formats(self):
        self.assertEqual(parsers.parse_amount("₩1,200"), 1200)
        self.assertEqual(parsers.parse_amount("1,200원"), 1200)
        self.assertEqual(parsers.parse_amount("(1,200)"), -1200)
        self.assertEqual(parsers.parse_amount("1,200-"), -1200)
        self.assertEqual(parsers.parse_amount("-3,000"), -3000)
        self.assertEqual(parsers.parse_amount("12.6"), 13)
        self.assertIsNone(parsers.parse_amount(""))
        with self.assertRaises(ValueError):
            parsers.parse_amount("abc")
        self.assertEqual(parsers.parse_date("20261103"), ("2026-11-03", ""))
        self.assertEqual(parsers.parse_date("11/03/2026"), ("2026-11-03", ""))
        self.assertEqual(parsers.parse_date("2026-11-03 14:22:10"), ("2026-11-03", "14:22"))
        iso, tm = parsers.parse_date(46300.5)
        self.assertEqual(tm, "12:00")
        with self.assertRaises(ValueError):
            parsers.parse_date("2026-02-31")
        self.assertEqual(parsers.parse_time("930"), "09:30")
        self.assertEqual(parsers.parse_time("23:59:59"), "23:59")
        self.assertEqual(parsers.parse_time(""), "")

    def test_bad_rows_skipped_with_warnings_and_required_columns(self):
        text = (
            "거래일자,가맹점명,승인금액\n"
            "2026-11-01,정상상호,\"10,000\"\n"
            "날짜아님,오류상호,\"10,000\"\n"
            "2026-11-02,금액오류,\"만원\"\n"
        )
        res = parsers.parse_text(text, "card", "bad.csv")
        self.assertEqual(res["report"]["parsed"], 1)
        self.assertEqual(res["report"]["skipped"], 2)
        self.assertEqual(len(res["report"]["warnings"]), 2)

        with self.assertRaises(parsers.ParseError):
            parsers.parse_text("이름,나이\n홍길동,30\n", "card", "x.csv")

    def test_ids_are_stable_and_duplicate_rows_get_suffix(self):
        text = (
            "거래일자,승인시간,가맹점명,승인금액,승인번호\n"
            "2026-11-16,15:00,쿠팡 광고,\"320,000\",A1\n"
            "2026-11-16,15:00,쿠팡 광고,\"320,000\",A1\n"
        )
        res1 = parsers.parse_text(text, "card", "dup.csv")
        res2 = parsers.parse_text(text, "card", "dup.csv")
        ids1 = [t["id"] for t in res1["transactions"]]
        ids2 = [t["id"] for t in res2["transactions"]]
        self.assertEqual(ids1, ids2)
        self.assertEqual(len(set(ids1)), 2)
        self.assertTrue(ids1[1].endswith("-2"))

    def test_xlsx_parse_roundtrip(self):
        try:
            from openpyxl import Workbook
        except Exception:
            self.skipTest("openpyxl not installed")
        wb = Workbook()
        ws = wb.active
        ws.append(["승인일자", "가맹점명", "승인금액", "승인번호"])
        ws.append(["2026-11-02", "스타벅스 역삼점", 12300, "A1"])
        buf = io.BytesIO()
        wb.save(buf)
        res = parsers.parse_bytes(buf.getvalue(), "card", "card.xlsx")
        self.assertEqual(res["report"]["parsed"], 1)
        self.assertEqual(res["transactions"][0]["amount"], 12300)
        self.assertEqual(res["transactions"][0]["txn_date"], "2026-11-02")

    def test_merchant_similarity(self):
        self.assertEqual(parsers.merchant_similarity("가상티켓몰항공권", "가상티켓몰"), 0.8)
        self.assertGreater(parsers.merchant_similarity("가상디자인하우스", "가상디자인하우스"), 0.99)
        self.assertLess(parsers.merchant_similarity("한빛식당", "스타벅스역삼점"), 0.45)


class ClassifierTests(unittest.TestCase):
    def setUp(self):
        self.rules = [dict(r) for r in classifier.DEFAULT_RULES]
        for r in self.rules:
            r["active"] = 1

    def test_default_rules_consistent_with_chart(self):
        ids = [r["id"] for r in classifier.DEFAULT_RULES]
        self.assertEqual(len(ids), len(set(ids)))
        for r in classifier.DEFAULT_RULES:
            self.assertIn(r["account_code"], classifier.ACCOUNTS)
            self.assertEqual(r["account_name"], classifier.ACCOUNTS[r["account_code"]]["name"])
            self.assertTrue(r["keywords"])

    def test_entertainment_is_non_deductible_and_balanced(self):
        txn = make_txn(merchant="대한호텔 연회장", merchant_key="대한호텔연회장", memo="거래처 접대 연회 1차", amount=260000)
        out = classifier.apply_classification(txn, self.rules)
        self.assertEqual(out["account_code"], "813")
        self.assertEqual(out["vat_treatment"], "NON_DEDUCT")
        lines = out["journal"]
        debit = sum(l["amount"] for l in lines if l["side"] == "차변")
        credit = sum(l["amount"] for l in lines if l["side"] == "대변")
        self.assertEqual(debit, credit)
        self.assertEqual(debit, 260000)
        self.assertFalse(any(l["account_code"] == "135" for l in lines))
        self.assertEqual(lines[-1]["account_code"], "253")

    def test_deductible_vat_split(self):
        txn = make_txn(merchant="스타벅스 역삼점", merchant_key="스타벅스역삼점", memo="팀 커피", amount=12300)
        out = classifier.apply_classification(txn, self.rules)
        self.assertEqual(out["account_code"], "811")
        self.assertEqual(out["vat_treatment"], "DEDUCT")
        self.assertEqual(out["supply_amount"], 11182)
        self.assertEqual(out["vat_amount"], 1118)
        vat_line = next(l for l in out["journal"] if l["account_code"] == "135")
        self.assertEqual(vat_line["amount"], 1118)
        debit = sum(l["amount"] for l in out["journal"] if l["side"] == "차변")
        credit = sum(l["amount"] for l in out["journal"] if l["side"] == "대변")
        self.assertEqual(debit, credit)
        self.assertEqual(debit, 12300)

    def test_bank_credit_side_is_bank_account(self):
        txn = make_txn(source="bank", merchant="사무실 임대료", merchant_key="사무실임대료", memo="사무실 임대료",
                       amount=1200000, account_code=None)
        out = classifier.apply_classification(txn, self.rules)
        self.assertEqual(out["account_code"], "819")
        credit = [l for l in out["journal"] if l["side"] == "대변"]
        self.assertEqual(credit[0]["account_code"], "103")
        self.assertEqual(credit[0]["amount"], 1200000)

    def test_override_and_unclassified(self):
        txn = make_txn(merchant="알수없는상호", merchant_key="알수없는상호", memo="", amount=5000)
        out = classifier.apply_classification(txn, self.rules)
        self.assertEqual(out["account_code"], "839")
        self.assertEqual(out["confidence"], 0.30)
        self.assertEqual(out["vat_treatment"], "REVIEW")
        out2 = classifier.apply_classification(txn, self.rules, override_code="830")
        self.assertEqual(out2["account_code"], "830")
        self.assertEqual(out2["confidence"], 0.99)
        self.assertEqual(out2["class_reason"], "담당자 지정/학습 규칙 적용")

    def test_deposit_and_sales_are_excluded(self):
        bank_in = make_txn(source="bank", direction="in", merchant="매출대금", amount=1000000)
        out = classifier.apply_classification(bank_in, self.rules)
        self.assertIsNone(out["account_code"])
        self.assertEqual(out["journal"], [])
        inv_in = make_txn(source="invoice", direction="in", merchant="매출처", amount=500000)
        self.assertIsNone(classifier.apply_classification(inv_in, self.rules)["account_code"])

    def test_exclude_keywords_and_specific_rules(self):
        # 811 excludes '접대' -> 813 wins
        out = classifier.classify_transaction(make_txn(merchant="한빛식당", merchant_key="한빛식당", memo="거래처 접대 식사"), self.rules)
        self.assertEqual(out["account_code"], "813")
        # 821 excludes 4대보험 -> 816
        out = classifier.classify_transaction(make_txn(merchant="국민연금/건강보험", merchant_key="국민연금건강보험", memo="4대보험료"), self.rules)
        self.assertEqual(out["account_code"], "816")
        # 차량유지비 is REVIEW
        out = classifier.classify_transaction(make_txn(merchant="GS칼텍스 역삼주유소", merchant_key="gs칼텍스역삼주유소", memo="주유"), self.rules)
        self.assertEqual(out["account_code"], "822")
        self.assertEqual(out["vat_treatment"], "REVIEW")

    def test_user_rule_with_high_priority_wins(self):
        rules = list(self.rules) + [{
            "id": "U-TEST", "account_code": "833", "account_name": "광고선전비",
            "keywords": ["스타벅스"], "excludes": [], "priority": 150, "active": 1,
        }]
        out = classifier.classify_transaction(make_txn(merchant="스타벅스 역삼점", merchant_key="스타벅스역삼점"), rules)
        self.assertEqual(out["account_code"], "833")
        self.assertEqual(out["rule_id"], "U-TEST")

    def test_derived_vat_and_negative_journal(self):
        self.assertEqual(classifier.derived_vat(12300), 1118)
        self.assertEqual(classifier.derived_vat(1000), 91)
        out = classifier.apply_classification(
            make_txn(merchant="스타벅스", merchant_key="스타벅스", amount=-12300), self.rules)
        debit = sum(l["amount"] for l in out["journal"] if l["side"] == "차변")
        credit = sum(l["amount"] for l in out["journal"] if l["side"] == "대변")
        self.assertEqual(debit, credit)
        self.assertEqual(debit, -12300)

    def test_invoice_supply_vat_used_when_consistent(self):
        txn = make_txn(source="invoice", merchant="한빛문구", merchant_key="한빛문구", amount=56000,
                       supply_amount=50909, vat_amount=5091)
        out = classifier.apply_classification(txn, self.rules)
        self.assertEqual(out["account_code"], "830")
        self.assertEqual(out["supply_amount"], 50909)
        self.assertEqual(out["vat_amount"], 5091)


class AuditTests(unittest.TestCase):
    def test_three_way_matching_statuses(self):
        card_ok = make_txn(id="C1", source="card", merchant="한빛문구", merchant_key="한빛문구", amount=56000, txn_date="2026-11-23")
        card_diff = make_txn(id="C2", source="card", merchant="사무용품몰", merchant_key="사무용품몰", amount=132000, txn_date="2026-11-21")
        card_date = make_txn(id="C3", source="card", merchant="티켓몰 항공권", merchant_key="티켓몰항공권", amount=310000, txn_date="2026-11-29")
        inv_ok = make_txn(id="I1", source="invoice", merchant="한빛문구", merchant_key="한빛문구", amount=56000, txn_date="2026-11-23", evidence_no="E1")
        inv_diff = make_txn(id="I2", source="invoice", merchant="사무용품몰", merchant_key="사무용품몰", amount=121000, txn_date="2026-11-21", evidence_no="E2")
        inv_date = make_txn(id="I3", source="invoice", merchant="티켓몰", merchant_key="티켓몰", amount=310000, txn_date="2026-11-24", evidence_no="E3")
        inv_unpaid = make_txn(id="I4", source="invoice", merchant="소프트웨어랩", merchant_key="소프트웨어랩", amount=330000, txn_date="2026-11-10", evidence_no="E4")
        bank_noproof = make_txn(id="B1", source="bank", merchant="홍보대행사", merchant_key="홍보대행사", amount=450000, txn_date="2026-11-19")
        recons = audit.run_reconciliation([card_ok, card_diff, card_date, inv_ok, inv_diff, inv_date, inv_unpaid, bank_noproof])
        by_inv = {}
        for r in recons:
            if r.get("invoice_txn_id"):
                by_inv.setdefault(r["invoice_txn_id"], []).append(r)
        self.assertEqual(by_inv["I1"][0]["status"], "MATCHED")
        self.assertEqual(by_inv["I2"][0]["status"], "AMT_DIFF")
        self.assertEqual(by_inv["I2"][0]["amount_diff"], 11000)
        self.assertEqual(by_inv["I3"][0]["status"], "DATE_DIFF")
        self.assertEqual(by_inv["I3"][0]["date_diff"], 5)
        self.assertEqual(by_inv["I4"][0]["status"], "UNPAID")
        noproof = [r for r in recons if r["match_type"] == "unmatched_bank"]
        self.assertEqual(len(noproof), 1)
        self.assertEqual(noproof[0]["status"], "NO_PROOF")

    def test_one_to_one_matching(self):
        c1 = make_txn(id="C1", source="card", merchant="쿠팡 광고", merchant_key="쿠팡광고", amount=320000, txn_time="15:00", approval_no="A1")
        c2 = make_txn(id="C2", source="card", merchant="쿠팡 광고", merchant_key="쿠팡광고", amount=320000, txn_time="15:04", approval_no="A2")
        inv = make_txn(id="I1", source="invoice", merchant="쿠팡 광고", merchant_key="쿠팡광고", amount=320000, evidence_no="E1")
        recons = audit.run_reconciliation([c1, c2, inv])
        matched = [r for r in recons if r["match_type"] == "card_invoice"]
        self.assertEqual(len(matched), 1)
        card_only = [r for r in recons if r["match_type"] == "unmatched_card"]
        self.assertEqual(len(card_only), 1)

    def test_duplicate_payment_and_no_false_duplicate(self):
        a = make_txn(id="A", merchant="쿠팡 광고", merchant_key="쿠팡광고", amount=320000, txn_time="15:00", account_code="833")
        b = make_txn(id="B", merchant="쿠팡 광고", merchant_key="쿠팡광고", amount=320000, txn_time="15:04", account_code="833")
        c = make_txn(id="C", merchant="동일금액상호", merchant_key="동일금액상호", amount=320000, txn_time="15:00", account_code="833")
        d = make_txn(id="D", merchant="동일금액상호", merchant_key="동일금액상호", amount=320000, txn_time="18:00", account_code="833")
        findings = audit.detect_findings([a, b, c, d], [])
        dup = [f for f in findings if f["code"] == "A06_DUPLICATE_PAYMENT"]
        self.assertEqual(len(dup), 1)
        self.assertEqual(set(dup[0]["transaction_ids"]), {"A", "B"})
        self.assertEqual(dup[0]["severity"], "HIGH")

    def test_split_payment_vs_duplicate(self):
        items = [
            make_txn(id="S1", merchant="대한호텔 연회장", merchant_key="대한호텔연회장", amount=260000, txn_time="19:20", account_code="813"),
            make_txn(id="S2", merchant="대한호텔 연회장", merchant_key="대한호텔연회장", amount=270000, txn_time="19:48", account_code="813"),
            make_txn(id="S3", merchant="대한호텔 연회장", merchant_key="대한호텔연회장", amount=250000, txn_time="20:15", account_code="813"),
        ]
        findings = audit.detect_findings(items, [])
        split = [f for f in findings if f["code"] == "A03_SPLIT_PAYMENT"]
        self.assertEqual(len(split), 1)
        self.assertEqual(len(split[0]["transaction_ids"]), 3)
        self.assertEqual(split[0]["severity"], "HIGH")

    def test_late_night_weekend_holiday(self):
        t_late = make_txn(id="L1", merchant="룸살롱", merchant_key="룸살롱", amount=480000, txn_time="23:42", account_code="813")
        t_ok = make_txn(id="L2", merchant="한빛식당", merchant_key="한빛식당", amount=45000, txn_time="12:00", account_code="811", txn_date="2026-11-10")
        t_sat = make_txn(id="W1", merchant="GS칼텍스", merchant_key="gs칼텍스", amount=88000, txn_time="10:00", account_code="822", txn_date="2026-11-07")
        t_holiday = make_txn(id="W2", merchant="한빛식당", merchant_key="한빛식당", amount=50000, txn_time="12:00", account_code="811", txn_date="2026-12-25")
        t_small_weekend = make_txn(id="W3", merchant="GS25", merchant_key="gs25", amount=5000, txn_time="10:00", account_code="811", txn_date="2026-11-07")
        findings = audit.detect_findings([t_late, t_ok, t_sat, t_holiday, t_small_weekend], [])
        late = [f for f in findings if f["code"] == "A04_LATE_NIGHT"]
        self.assertEqual(len(late), 1)
        self.assertEqual(late[0]["transaction_ids"], ["L1"])
        self.assertEqual(late[0]["severity"], "HIGH")  # 접대비
        weekend = [f for f in findings if f["code"] == "A05_WEEKEND_HOLIDAY"]
        self.assertEqual({f["transaction_ids"][0] for f in weekend}, {"W1", "W2"})
        self.assertTrue(all(f["severity"] == "LOW" for f in weekend))

    def test_cash_no_receipt_and_high_amount(self):
        cash = make_txn(id="K1", source="bank", merchant="ATM 현금인출", merchant_key="atm현금인출", amount=500000, account_code="101")
        big = make_txn(id="K2", source="card", merchant="디자인하우스", merchant_key="디자인하우스", amount=1900000, account_code="826")
        huge = make_txn(id="K3", source="card", merchant="대형계약", merchant_key="대형계약", amount=3500000, account_code="826")
        findings = audit.detect_findings([cash, big, huge], [])
        cash_f = [f for f in findings if f["code"] == "A08_CASH_NO_RECEIPT"]
        self.assertEqual(len(cash_f), 1)
        self.assertEqual(cash_f[0]["severity"], "HIGH")
        high = {f["transaction_ids"][0]: f for f in findings if f["code"] == "A07_HIGH_AMOUNT"}
        self.assertEqual(high["K2"]["severity"], "MEDIUM")
        self.assertEqual(high["K3"]["severity"], "HIGH")

    def test_invoice_formula_and_duplicate_evidence_and_unpaid(self):
        inv1 = make_txn(id="I1", source="invoice", merchant="소프트웨어랩", merchant_key="소프트웨어랩", amount=330000,
                        evidence_no="T-001", given_supply=300000, given_vat=30000, txn_date="2026-11-10")
        inv2 = make_txn(id="I2", source="invoice", merchant="소프트웨어랩", merchant_key="소프트웨어랩", amount=330000,
                        evidence_no="T-001", given_supply=300000, given_vat=30000, txn_date="2026-11-12")
        inv3 = make_txn(id="I3", source="invoice", merchant="인쇄소", merchant_key="인쇄소", amount=110000,
                        evidence_no="T-003", given_supply=90909, given_vat=9091, txn_date="2026-11-16")
        recons = audit.run_reconciliation([inv1, inv2, inv3])
        findings = audit.detect_findings([inv1, inv2, inv3], recons)
        self.assertEqual(len([f for f in findings if f["code"] == "A11_DUPLICATE_EVIDENCE"]), 1)
        self.assertEqual(len([f for f in findings if f["code"] == "A12_INVOICE_FORMULA_MISMATCH"]), 1)
        self.assertEqual(len([f for f in findings if f["code"] == "A13_UNPAID_INVOICE"]), 3)

    def test_vendor_outlier_and_repeated_small(self):
        vendor = [make_txn(id=f"V{i}", merchant="한빛디자인", merchant_key="한빛디자인", amount=a, account_code="826")
                  for i, a in enumerate([200000, 210000, 205000, 215000, 210000, 900000])]
        small = [make_txn(id=f"G{i}", merchant="GS25", merchant_key="gs25", amount=5000, account_code="811",
                          txn_date=f"2026-11-{i + 1:02d}") for i in range(10)]
        findings = audit.detect_findings(vendor + small, [])
        outlier = [f for f in findings if f["code"] == "A09_VENDOR_OUTLIER"]
        self.assertEqual(len(outlier), 1)
        self.assertEqual(outlier[0]["transaction_ids"], ["V5"])
        small_f = [f for f in findings if f["code"] == "A10_REPEATED_SMALL"]
        self.assertEqual(len(small_f), 1)
        self.assertEqual(len(small_f[0]["transaction_ids"]), 10)

    def test_recon_diff_findings_and_risk_index(self):
        card = make_txn(id="C1", source="card", merchant="사무용품몰", merchant_key="사무용품몰", amount=132000, txn_date="2026-11-21")
        inv = make_txn(id="I1", source="invoice", merchant="사무용품몰", merchant_key="사무용품몰", amount=121000, txn_date="2026-11-21", evidence_no="E1")
        recons = audit.run_reconciliation([card, inv])
        findings = audit.detect_findings([card, inv], recons)
        amt = [f for f in findings if f["code"] == "A15_RECON_AMOUNT_DIFF"]
        self.assertEqual(len(amt), 1)
        self.assertEqual(amt[0]["severity"], "HIGH")
        self.assertEqual(set(amt[0]["transaction_ids"]), {"C1", "I1"})
        base_risk = audit.risk_index(findings)
        self.assertGreater(base_risk, 0)
        excluded = [dict(f, status="제외") for f in findings]
        self.assertEqual(audit.risk_index(excluded), 0)

    def test_finding_ids_are_stable(self):
        t = make_txn(id="X1", merchant="룸살롱", merchant_key="룸살롱", amount=480000, txn_time="23:42", account_code="813")
        f1 = audit.detect_findings([t], [])
        f2 = audit.detect_findings([dict(t)], [])
        self.assertEqual([x["id"] for x in f1], [x["id"] for x in f2])


class ComplianceTests(unittest.TestCase):
    def _classified(self):
        rules = [dict(r, active=1) for r in classifier.DEFAULT_RULES]
        txns = [
            make_txn(id="T1", merchant="대한호텔 연회장", merchant_key="대한호텔연회장", memo="접대 연회", amount=260000),
            make_txn(id="T2", merchant="스타벅스 역삼점", merchant_key="스타벅스역삼점", memo="커피", amount=12300),
            make_txn(id="T3", merchant="GS칼텍스 역삼주유소", merchant_key="gs칼텍스역삼주유소", memo="주유", amount=88000),
            make_txn(id="T4", source="bank", merchant="급여이체", merchant_key="급여이체", memo="급여이체", amount=4500000),
            make_txn(id="T5", source="bank", merchant="김번역(개인)", merchant_key="김번역개인", memo="프리랜서 번역비", amount=1100000),
            make_txn(id="T6", source="bank", merchant="박강연(개인)", merchant_key="박강연개인", memo="강연료", amount=800000),
            make_txn(id="T7", source="bank", merchant="일용팀", merchant_key="일용팀", memo="일용 일당", amount=150000),
            make_txn(id="T8", merchant="디자인하우스", merchant_key="디자인하우스", memo="디자인 외주", amount=1900000),
        ]
        return [classifier.apply_classification(t, rules) for t in txns]

    def test_vat_treatments(self):
        txns = self._classified()
        vat = {v["transaction_id"]: v for v in compliance.vat_candidates(txns)}
        self.assertEqual(vat["T1"]["treatment"], "NON_DEDUCT")
        self.assertEqual(vat["T2"]["treatment"], "DEDUCT")
        self.assertEqual(vat["T3"]["treatment"], "REVIEW")
        self.assertNotIn("T4", vat)  # 급여 — 부가세 없음

    def test_withholding_candidates(self):
        txns = self._classified()
        wht = {w["transaction_id"]: w for w in compliance.withholding_candidates(txns)}
        self.assertEqual(wht["T5"]["income_type"], "사업소득")
        self.assertEqual(wht["T5"]["estimated_tax"], 36300)
        self.assertEqual(wht["T6"]["income_type"], "기타소득")
        self.assertEqual(wht["T6"]["estimated_tax"], 70400)
        self.assertEqual(wht["T7"]["income_type"], "일용근로")
        self.assertIsNone(wht["T7"]["estimated_tax"])
        self.assertNotIn("T8", wht)  # corporate vendor is not a withholding candidate

    def test_unpaid_invoice_filter_and_checklist(self):
        txns = self._classified()
        paid_inv = make_txn(id="I1", source="invoice", merchant="스타벅스", merchant_key="스타벅스", amount=12300,
                            account_code="811", vat_treatment="DEDUCT")
        unpaid_inv = make_txn(id="I2", source="invoice", merchant="소프트웨어랩", merchant_key="소프트웨어랩", amount=330000,
                              account_code="831", vat_treatment="DEDUCT")
        vat = compliance.vat_candidates(txns + [paid_inv, unpaid_inv], unpaid_invoice_ids={"I2"})
        ids = {v["transaction_id"] for v in vat}
        self.assertNotIn("I1", ids)
        self.assertIn("I2", ids)
        checklist = compliance.build_checklist(txns, [], [])
        self.assertEqual(len(checklist), 10)
        self.assertEqual([c["code"] for c in checklist], [f"C{i:02d}" for i in range(1, 11)])
        self.assertTrue(all(c["detail"] for c in checklist))

    def test_disclaimer_mentions_human_review(self):
        self.assertIn("세무사", compliance.DISCLAIMER)
        self.assertIn("최종 판단", compliance.DISCLAIMER)


class ExporterTests(unittest.TestCase):
    def test_csv_bom_and_formula_injection_escape(self):
        cols = [("a", "A"), ("b", "B")]
        rows = [
            {"a": "=1+1", "b": "정상"},
            {"a": "+cmd|' /C calc'!A0", "b": "@SUM(A1:A2)"},
            {"a": "-2+3", "b": " =1+1"},
            {"a": 123, "b": -456},
        ]
        blob = exporter.to_csv_bytes(cols, rows)
        self.assertTrue(blob.startswith(b"\xef\xbb\xbf"))
        text = blob.decode("utf-8-sig")
        self.assertIn("'=1+1", text)
        self.assertIn("'+cmd|' /C calc'!A0", text)
        self.assertIn("'@SUM(A1:A2)", text)
        self.assertIn("'-2+3", text)
        self.assertIn("' =1+1", text)
        self.assertIn("123,-456", text)  # numeric values untouched
        # No raw formula cell can begin a field (numeric negatives are fine as numbers)
        import csv as _csv
        parsed = list(_csv.reader(io.StringIO(text)))
        self.assertEqual(parsed[0], ["A", "B"])
        for row in parsed[1:]:
            for cell in row:
                if cell and cell[0] in ("=", "+", "@"):
                    self.fail(f"unescaped formula cell: {cell!r}")
        self.assertEqual(parsed[4], ["123", "-456"])

    def _demo(self):
        tmp = tempfile.mkdtemp()
        conn = db.connect(os.path.join(tmp, "unit.db"))
        db.init_db(conn)
        ws_id = engine.load_demo(conn)["workspace_id"]
        data = engine.get_report_data(conn, ws_id)
        return conn, ws_id, data

    def test_xlsx_openpyxl_and_stdlib_fallback(self):
        conn, ws_id, data = self._demo()
        for force in (False, True):
            blob = exporter.export_xlsx(data["workspace"], data["summary"], data["txns"], data["findings"],
                                        data["reconciliations"], data["checklist"], force_stdlib=force)
            self.assertTrue(blob[:2] == b"PK")
            with zipfile.ZipFile(io.BytesIO(blob)) as zf:
                names = zf.namelist()
                self.assertIn("xl/workbook.xml", names)
            try:
                from openpyxl import load_workbook
                wb = load_workbook(io.BytesIO(blob))
                self.assertEqual(wb.sheetnames, ["요약", "분개장", "이상거래", "교차대조", "체크리스트"])
                ws = wb["이상거래"]
                self.assertGreater(ws.max_row, 10)
            except ImportError:
                pass
        conn.close()

    def test_xlsx_formula_cell_sanitized(self):
        try:
            from openpyxl import load_workbook
        except ImportError:
            self.skipTest("openpyxl not installed")
        sheets = [{"name": "테스트", "columns": [("x", "값")], "rows": [{"x": "=1+1"}, {"x": "ok"}]}]
        blob = exporter._write_xlsx_openpyxl(sheets)
        wb = load_workbook(io.BytesIO(blob))
        self.assertEqual(wb["테스트"]["A2"].value, "'=1+1")
        blob2 = exporter._write_xlsx_stdlib(sheets)
        wb2 = load_workbook(io.BytesIO(blob2))
        self.assertEqual(wb2["테스트"]["A2"].value, "'=1+1")

    def test_html_report_escapes_and_print_css(self):
        conn, ws_id, data = self._demo()
        evil_src = next(t for t in data["txns"] if t.get("journal"))
        evil = dict(evil_src, merchant="<script>alert(1)</script>")
        txns = [evil if t["id"] == evil_src["id"] else t for t in data["txns"]]
        html_text = exporter.export_html_report(data["workspace"], data["summary"], txns, data["findings"],
                                                 data["reconciliations"], data["checklist"], data["vat"], data["withholding"])
        self.assertIn("<!DOCTYPE html>", html_text)
        self.assertIn("@media print", html_text)
        self.assertNotIn("<script>alert(1)</script>", html_text)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html_text)
        self.assertIn("세무사", html_text)
        self.assertIn("샘플(가상) 데이터", html_text)
        conn.close()

    def test_journal_is_balanced_on_demo(self):
        conn, ws_id, data = self._demo()
        rows = exporter.journal_rows(data["txns"])
        self.assertGreater(len(rows), 50)
        for t in data["txns"]:
            lines = t.get("journal") or []
            if lines:
                deb = sum(l["amount"] for l in lines if l["side"] == "차변")
                cre = sum(l["amount"] for l in lines if l["side"] == "대변")
                self.assertEqual(deb, cre, f"unbalanced {t['id']}")
        # Matched invoices carry no separate journal (avoid double counting)
        matched_inv = [r["invoice_txn_id"] for r in data["reconciliations"]
                       if r["status"] == "MATCHED" and r.get("invoice_txn_id")]
        by_id = {t["id"]: t for t in data["txns"]}
        for inv_id in matched_inv:
            self.assertEqual(by_id[inv_id]["journal"], [])
        conn.close()

    def test_csv_injection_end_to_end_via_upload(self):
        tmp = tempfile.mkdtemp()
        conn = db.connect(os.path.join(tmp, "inj.db"))
        db.init_db(conn)
        ws_id = db.create_workspace(conn, "injection")
        csv_text = "거래일자,가맹점명,승인금액,승인번호\n2026-11-10,=HYPERLINK(\"http://x\"),50000,A1\n"
        engine.ingest_bytes(conn, ws_id, "card", "inj.csv", csv_text.encode("utf-8"))
        data = engine.get_report_data(conn, ws_id)
        blob = exporter.to_csv_bytes(exporter.journal_columns(), exporter.journal_rows(data["txns"]))
        text = blob.decode("utf-8-sig")
        self.assertIn("'=HYPERLINK", text)
        import csv as _csv
        parsed = list(_csv.reader(io.StringIO(text)))
        for row in parsed[1:]:
            for cell in row:
                if cell and cell[0] in ("=", "+", "@"):
                    self.fail(f"unescaped formula cell: {cell!r}")
        conn.close()


class DemoDatasetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.conn = db.connect(os.path.join(cls.tmp, "demo.db"))
        db.init_db(cls.conn)
        cls.ws_id = engine.load_demo(cls.conn)["workspace_id"]

    @classmethod
    def tearDownClass(cls):
        cls.conn.close()

    def test_demo_covers_every_finding_code_and_recon_status(self):
        findings = engine.list_findings(self.conn, self.ws_id)
        codes = {f["code"] for f in findings}
        expected = {
            "A01_ENTERTAINMENT_PROOF", "A02_CONDOLENCE_LIMIT", "A03_SPLIT_PAYMENT", "A04_LATE_NIGHT",
            "A05_WEEKEND_HOLIDAY", "A06_DUPLICATE_PAYMENT", "A07_HIGH_AMOUNT", "A08_CASH_NO_RECEIPT",
            "A09_VENDOR_OUTLIER", "A10_REPEATED_SMALL", "A11_DUPLICATE_EVIDENCE",
            "A12_INVOICE_FORMULA_MISMATCH", "A13_UNPAID_INVOICE", "A14_BANK_NO_PROOF",
            "A15_RECON_AMOUNT_DIFF", "A16_RECON_DATE_DIFF",
        }
        self.assertEqual(expected, expected & codes)
        recons = engine.list_reconciliations(self.conn, self.ws_id)
        statuses = {r["status"] for r in recons}
        for st in ("MATCHED", "AMT_DIFF", "DATE_DIFF", "UNPAID", "NO_PROOF", "CARD_ONLY"):
            self.assertIn(st, statuses)
        settle = [r for r in recons if r["match_type"] == "card_settlement"]
        self.assertEqual(len(settle), 1)
        self.assertEqual(settle[0]["status"], "MATCHED")

    def test_card_settlement_diff_detected(self):
        card = make_txn(id="C1", source="card", amount=1000000, account_code="811")
        bank = make_txn(id="B1", source="bank", merchant="가상 신한카드", merchant_key="가상신한카드",
                        amount=900000, account_code="253", memo="카드대금 결제")
        recons = audit.run_reconciliation([card, bank])
        settle = [r for r in recons if r["match_type"] == "card_settlement"]
        self.assertEqual(len(settle), 1)
        self.assertEqual(settle[0]["status"], "CARD_SETTLEMENT_DIFF")
        self.assertEqual(settle[0]["amount_diff"], 100000)

    def test_demo_counts_and_no_unclassified(self):
        s = engine.get_summary(self.conn, self.ws_id)
        self.assertEqual(s["txn_count"], 79)
        self.assertEqual(s["card_count"], 49)
        self.assertEqual(s["bank_count"], 15)
        self.assertEqual(s["invoice_count"], 15)
        self.assertEqual(s["unclassified_count"], 0)
        self.assertEqual(s["finding_count"], 30)
        self.assertEqual(s["severity_counts"], {"HIGH": 8, "MEDIUM": 15, "LOW": 7})
        self.assertGreater(s["expense_total"], 0)
        self.assertEqual(s["recon_issue_count"], 8)

    def test_demo_sample_files_are_marked_virtual_and_have_no_pii(self):
        payload = sample_data.sample_payload()
        self.assertEqual(len(payload), 3)
        for source, filename, raw in payload:
            text = raw.decode("utf-8")
            self.assertIn("가상", text.splitlines()[0], "first line must mark the data as virtual")
            self.assertNotRegex(text, r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
            self.assertNotRegex(text, r"\b01[016789]-\d{3,4}-\d{4}\b")
            for biz in re.findall(r"\d{3}-\d{2}-\d{5}", text):
                self.assertTrue(biz.startswith("000-00-"), biz)

    def test_reingest_is_idempotent(self):
        tmp = tempfile.mkdtemp()
        conn = db.connect(os.path.join(tmp, "idem.db"))
        db.init_db(conn)
        ws_id = db.create_workspace(conn, "idem")
        first = engine.ingest_bytes(conn, ws_id, "card", "card.csv", sample_data.build_card_csv().encode("utf-8"))
        self.assertEqual(first["inserted"], 49)
        second = engine.ingest_bytes(conn, ws_id, "card", "card.csv", sample_data.build_card_csv().encode("utf-8"))
        self.assertEqual(second["inserted"], 0)
        self.assertEqual(second["duplicates"], 49)
        conn.close()

    def test_review_status_persists_across_reaudit(self):
        conn = db.connect(os.path.join(self.tmp, "persist.db"))
        db.init_db(conn)
        ws_id = engine.load_demo(conn)["workspace_id"]
        findings = engine.list_findings(conn, ws_id)
        high = [f for f in findings if f["severity"] == "HIGH"]
        target = high[0]
        engine.update_finding(conn, ws_id, target["id"], {"status": "확인완료", "memo": "근거 확인"})
        engine.reconcile_and_audit(conn, ws_id)
        after = {f["id"]: f for f in engine.list_findings(conn, ws_id)}
        self.assertEqual(after[target["id"]]["status"], "확인완료")
        self.assertEqual(after[target["id"]]["memo"], "근거 확인")
        before_risk = audit.risk_index(list(after.values()))
        for f in high:
            engine.update_finding(conn, ws_id, f["id"], {"status": "제외"})
        after2 = engine.list_findings(conn, ws_id)
        self.assertLess(audit.risk_index(after2), before_risk)
        conn.close()

    def test_override_and_learned_rule_flow(self):
        conn = db.connect(os.path.join(self.tmp, "override.db"))
        db.init_db(conn)
        ws_id = engine.load_demo(conn)["workspace_id"]
        txns = engine.list_transactions(conn, ws_id, q="스타벅스")
        txn = txns[0]
        self.assertEqual(txn["account_code"], "811")
        updated = engine.update_transaction(conn, ws_id, txn["id"], {
            "account_code": "833", "review_status": "확인완료", "review_memo": "광고비로 재분류", "learn_rule": True,
        })
        self.assertEqual(updated["account_code"], "833")
        self.assertEqual(updated["review_status"], "확인완료")
        rules = db.list_rules(conn)
        learned = [r for r in rules if r["source"] == "user" and "스타벅스 역삼점" in r["keywords"]]
        self.assertTrue(learned)
        # invalid values rejected
        with self.assertRaises(ValueError):
            engine.update_transaction(conn, ws_id, txn["id"], {"review_status": "아무상태"})
        with self.assertRaises(ValueError):
            engine.update_transaction(conn, ws_id, txn["id"], {"account_code": "999"})
        conn.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
