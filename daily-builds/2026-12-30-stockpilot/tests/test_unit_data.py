# StockPilot 데이터·내보내기 단위 테스트
import io
import re
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend import db, exporter, optimizer, parsers, sample_data  # noqa: E402


def make_row(**over):
    # 내보내기·분석 테스트용 최소 행을 만든다.
    row = {
        "sku_id": 1, "sku_code": "SP-0001", "name": "테스트 상품", "category": "생활용품",
        "brand": "브랜드", "channel_name": "자사몰", "supplier_id": 1, "supplier_name": "공급사",
        "lead_time_days": 7, "lead_time_sd": 1.0, "moq": 1, "pack_size": 1,
        "unit_cost": 1000.0, "unit_price": 2000.0, "on_hand": 5, "on_order": 2,
        "inventory_position": 7, "avg_daily": 1.5, "demand_sd": 0.5, "cv": 0.33,
        "xyz_class": "X", "forecast_method": "SES", "forecast_total": 21.0,
        "forecast": [1.5] * 14, "sigma": 0.5, "mae": 0.4, "mape": 12.5, "z": 1.6449,
        "safety_stock": 3, "reorder_point": 14, "eoq": 20, "target_level": 24,
        "suggested_qty": 20, "suggested_cost": 20000.0, "needs_order": True,
        "stockout_day": 5, "stockout_date": "2027-01-04", "days_of_supply": 4.7,
        "overstock_qty": 0, "overstock_value": 0.0, "annual_value": 1095000.0,
        "risk": "HIGH", "reason": "재주문점(ROP) 이하", "abc_class": "A",
        "value_share": 0.5, "cumulative_share": 0.5,
    }
    row.update(over)
    return row


def make_analysis(**over):
    # 발주 필요 행과 불필요 행, 경보 1개를 포함한 분석 결과를 만든다.
    rows = [
        make_row(),
        make_row(sku_id=2, sku_code="SP-0002", name="정상 상품", needs_order=False,
                 suggested_qty=0, suggested_cost=0.0, risk="OK", reason="정상",
                 stockout_day=None, stockout_date=None, days_of_supply=40.0,
                 abc_class="B", xyz_class="Y"),
    ]
    analysis = {
        "params": dict(optimizer.DEFAULT_PARAMS), "generated_at": "2026-12-30 12:00:00",
        "end_date": "2026-12-30", "rows": rows,
        "summary": {"sku_count": 2, "total_inventory_value": 14000.0,
                    "total_overstock_value": 0.0, "overstock_sku_count": 0,
                    "needs_order_count": 1, "suggested_order_value": 20000.0,
                    "critical_count": 0, "high_count": 1, "medium_count": 0,
                    "overstock_count": 0, "low_count": 0, "ok_count": 1,
                    "alert_count": 1, "stockout_sku_count": 1, "avg_mape": 12.5},
        "abc_counts": {"A": 1, "B": 1, "C": 0}, "xyz_counts": {"X": 1, "Y": 1, "Z": 0},
        "matrix": {"AX": 1, "AY": 0, "AZ": 0, "BX": 0, "BY": 1, "BZ": 0,
                   "CX": 0, "CY": 0, "CZ": 0},
        "alerts": [{"sku_id": 1, "sku_code": "SP-0001", "sku_name": "테스트 상품",
                    "alert_type": "REORDER", "severity": "HIGH",
                    "message": "재주문점 이하입니다.", "value": 20, "threshold": 14}],
    }
    analysis.update(over)
    return analysis


def make_po(**over):
    # 발주서 내보내기 테스트용 문서를 만든다.
    po = {
        "id": 1, "po_number": "PO-20261230-001", "supplier_id": 1,
        "supplier_name": "테스트 공급사", "status": "draft", "order_date": "2026-12-30",
        "expected_date": "2027-01-06", "total_qty": 20, "total_cost": 20000.0,
        "note": "긴급 발주", "created_at": "2026-12-30 12:00:00",
        "supplier": {"id": 1, "name": "테스트 공급사", "contact_name": "영업팀",
                     "email": "", "phone": ""},
        "items": [{"id": 1, "sku_id": 1, "sku_code": "SP-0001", "sku_name": "테스트 상품",
                   "qty": 20, "unit_cost": 1000.0, "line_total": 20000.0,
                   "reason": "HIGH: 재주문점 이하", "stockout_days": 5}],
    }
    po.update(over)
    return po


class DbTestCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = db.init_db(str(Path(self.tmp.name) / "test.db"))

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()


class ExporterTest(DbTestCase):
    def test_csv_safe_formula_prefixes(self):
        for value in ("=cmd", "+1", "-1", "@x", "\tcmd", "\rcmd"):
            self.assertEqual(exporter.csv_safe(value), "'" + value)

    def test_csv_safe_plain_and_none(self):
        self.assertEqual(exporter.csv_safe("상품"), "상품")
        self.assertEqual(exporter.csv_safe(None), "")
        self.assertEqual(exporter.csv_safe(123), "123")

    def test_to_csv_bytes_bom_crlf(self):
        data = exporter.to_csv_bytes(["이름", "값"], [["상품", "=cmd"], ["둘째", 2]])
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        text = data.decode("utf-8-sig")
        self.assertIn("이름,값\r\n", text)
        self.assertIn("'=cmd", text)
        self.assertEqual(text.count("\r\n"), 3)

    def test_forecast_csv(self):
        data = exporter.forecast_csv(make_analysis())
        text = data.decode("utf-8-sig")
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertIn("SKU코드", text)
        self.assertIn("SP-0001", text)
        self.assertIn("SP-0002", text)
        self.assertEqual(len(text.strip().splitlines()), 3)

    def test_orders_csv_only_needs_order(self):
        text = exporter.orders_csv(make_analysis()).decode("utf-8-sig")
        self.assertIn("제안수량", text)
        self.assertIn("SP-0001", text)
        self.assertNotIn("SP-0002", text)
        self.assertEqual(len(text.strip().splitlines()), 2)

    def test_alerts_csv(self):
        text = exporter.alerts_csv(make_analysis()).decode("utf-8-sig")
        self.assertIn("심각도", text)
        self.assertIn("HIGH", text)
        self.assertEqual(len(text.strip().splitlines()), 2)

    def test_inventory_csv(self):
        text = exporter.inventory_csv(make_analysis()).decode("utf-8-sig")
        self.assertIn("재고위치", text)
        self.assertIn("SP-0001", text)
        self.assertIn("SP-0002", text)
        self.assertEqual(len(text.strip().splitlines()), 3)

    def test_build_xlsx_valid_parts_and_xml(self):
        data = exporter.build_xlsx([{"name": "시트", "rows": [["이름", "값"], ["상품", 3]],
                                     "widths": [20, 10]}])
        self.assertTrue(data.startswith(b"PK"))
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            self.assertIsNone(zf.testzip())
            names = set(zf.namelist())
            for part in ("[Content_Types].xml", "_rels/.rels", "xl/workbook.xml",
                         "xl/_rels/workbook.xml.rels", "xl/styles.xml",
                         "xl/worksheets/sheet1.xml"):
                self.assertIn(part, names)
            sheet = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
            ElementTree.fromstring(sheet)
            self.assertIn("<v>3</v>", sheet)  # 숫자 셀은 t 속성 생략(기본 n)
            self.assertIn('t="inlineStr"', sheet)
            self.assertIn("상품", sheet)
    def test_build_xlsx_sheet_name_sanitize(self):
        long_name = "가" * 40
        data = exporter.build_xlsx([
            {"name": "a[b]:c*d?e/f\\g", "rows": [["x"]]},
            {"name": long_name, "rows": [["x"]]},
            {"name": "중복", "rows": [["x"]]},
            {"name": "중복", "rows": [["y"]]},
        ])
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            workbook = zf.read("xl/workbook.xml").decode("utf-8")
        names = re.findall(r'<sheet[^>]*name="([^"]*)"', workbook)
        self.assertEqual(len(names), 4)
        self.assertFalse(any(ch in names[0] for ch in "[]:*?/\\"))
        self.assertLessEqual(len(names[1]), 31)
        self.assertTrue(names[3].endswith("_2"))

    def test_build_xlsx_empty_rows(self):
        data = exporter.build_xlsx([{"name": "빈시트", "rows": []}])
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            self.assertIsNone(zf.testzip())
            ElementTree.fromstring(zf.read("xl/worksheets/sheet1.xml"))

    def test_workbook_xlsx_six_sheets(self):
        data = exporter.workbook_xlsx(make_analysis())
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            self.assertIsNone(zf.testzip())
            workbook = zf.read("xl/workbook.xml").decode("utf-8")
            self.assertEqual(len([n for n in zf.namelist()
                                  if n.startswith("xl/worksheets/sheet")]), 6)
        for name in ("개요", "수요예측", "발주제안", "ABC-XYZ", "재고경보", "발주서"):
            self.assertIn(name, workbook)

    def test_workbook_xlsx_with_purchase_orders(self):
        analysis = make_analysis(purchase_orders=[{
            "po_number": "PO-20261230-001", "supplier_name": "공급사", "status": "draft",
            "order_date": "2026-12-30", "expected_date": "2027-01-06",
            "total_qty": 20, "total_cost": 20000.0, "item_count": 1}])
        with zipfile.ZipFile(io.BytesIO(exporter.workbook_xlsx(analysis))) as zf:
            sheet = zf.read("xl/worksheets/sheet6.xml").decode("utf-8")
        self.assertIn("PO-20261230-001", sheet)

    def test_po_csv(self):
        data = exporter.po_csv(make_po())
        text = data.decode("utf-8-sig")
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        self.assertIn("PO번호", text)
        self.assertIn("PO-20261230-001", text)
        self.assertIn("SP-0001", text)

    def test_po_xlsx_two_sheets(self):
        with zipfile.ZipFile(io.BytesIO(exporter.po_xlsx(make_po()))) as zf:
            self.assertIsNone(zf.testzip())
            workbook = zf.read("xl/workbook.xml").decode("utf-8")
        self.assertIn("발주서", workbook)
        self.assertIn("품목", workbook)

    def test_render_po_html(self):
        po = make_po(note="<script>alert(1)</script>")
        html = exporter.render_po_html(po)
        self.assertTrue(html.lower().startswith("<!doctype html>"))
        self.assertIn("@media print", html)
        self.assertIn("PO-20261230-001", html)
        self.assertIn("테스트 공급사", html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script", html.lower())
        self.assertNotIn("http://", html)
        self.assertNotIn("https://", html)


class ParsersTest(DbTestCase):
    def test_detect_and_decode_utf8(self):
        data = "상품코드,수량\nSP-1,3\n".encode("utf-8")
        self.assertEqual(parsers.detect_encoding(data), "utf-8")
        text, encoding = parsers.decode_csv(data)
        self.assertIn("상품코드", text)
        self.assertEqual(encoding, "utf-8")

    def test_detect_and_decode_bom(self):
        data = b"\xef\xbb\xbf" + "상품코드\nSP-1\n".encode("utf-8")
        self.assertEqual(parsers.detect_encoding(data), "utf-8-sig")
        text, encoding = parsers.decode_csv(data)
        self.assertFalse(text.startswith("\ufeff"))
        self.assertEqual(encoding, "utf-8-sig")

    def test_detect_and_decode_cp949(self):
        data = "상품코드,판매일,수량\nSP-1,2026-12-30,3\n".encode("cp949")
        self.assertEqual(parsers.detect_encoding(data), "cp949")
        text, encoding = parsers.decode_csv(data)
        self.assertIn("판매일", text)
        self.assertEqual(encoding, "cp949")

    def test_normalize_and_map_headers(self):
        self.assertEqual(parsers.normalize_header(" SKU_Code "), "skucode")
        mapped = parsers.map_headers([" 상품코드 ", "판매일", "수량"],
                                     parsers.SALES_HEADER_ALIASES)
        self.assertEqual(mapped["sku_code"], " 상품코드 ")
        self.assertEqual(mapped["sale_date"], "판매일")
        self.assertEqual(mapped["qty"], "수량")

    def test_parse_date_formats(self):
        for value in ("2026-12-30", "2026.12.30", "2026/12/30", "20261230"):
            self.assertEqual(parsers.parse_date(value), "2026-12-30")

    def test_parse_date_invalid(self):
        self.assertIsNone(parsers.parse_date("2026-13-40"))
        self.assertIsNone(parsers.parse_date(""))
        self.assertIsNone(parsers.parse_date("어제"))

    def test_parse_int(self):
        self.assertEqual(parsers.parse_int("1,234개"), 1234)
        self.assertEqual(parsers.parse_int(" 3.0 "), 3)
        self.assertIsNone(parsers.parse_int("3.5"))
        self.assertIsNone(parsers.parse_int("많음"))

    def test_parse_float(self):
        self.assertEqual(parsers.parse_float("1,234.5원"), 1234.5)
        self.assertEqual(parsers.parse_float(" 2000 "), 2000.0)
        self.assertIsNone(parsers.parse_float("없음"))

    def test_parse_sales_csv_korean(self):
        data = ("상품코드,판매일,채널,수량,매출액,상품명\n"
                "SP-1,2026-12-29,자사몰,3,6000,상품1\n"
                "SP-2,2026-12-30,쿠팡,2,4000,상품2\n").encode("utf-8")
        result = parsers.parse_sales_csv(data)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["total_rows"], 2)
        self.assertEqual(result["rows"][0]["qty"], 3)
        self.assertEqual(result["rows"][1]["channel"], "쿠팡")

    def test_parse_sales_csv_english_and_bom(self):
        data = b"\xef\xbb\xbf" + b"sku_code,sale_date,qty\nSP-1,2026-12-30,4\n"
        result = parsers.parse_sales_csv(data)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["rows"][0]["revenue"], 0.0)
        self.assertEqual(result["rows"][0]["channel"], "")

    def test_parse_sales_csv_row_errors(self):
        data = ("상품코드,판매일,수량\nSP-1,2026-12-30,-1\n"
                "SP-2,2026-13-40,2\nSP-3,2026-12-30,1\n").encode("utf-8")
        result = parsers.parse_sales_csv(data)
        self.assertEqual(len(result["rows"]), 1)
        self.assertEqual(len(result["errors"]), 2)

    def test_parse_sales_csv_missing_header(self):
        result = parsers.parse_sales_csv("상품코드,수량\nSP-1,3\n".encode("utf-8"))
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["errors"][0]["field"], "header")

    def test_parse_sales_csv_blank_rows(self):
        data = "상품코드,판매일,수량\nSP-1,2026-12-30,3\n\nSP-2,2026-12-30,2\n".encode()
        result = parsers.parse_sales_csv(data)
        self.assertEqual(len(result["rows"]), 2)
        self.assertEqual(result["total_rows"], 2)

    def test_parse_inventory_csv_defaults(self):
        result = parsers.parse_inventory_csv("상품코드,재고수량\nSP-1,10\n".encode())
        self.assertEqual(result["errors"], [])
        row = result["rows"][0]
        self.assertEqual(row["warehouse"], "기본창고")
        self.assertEqual(row["on_order"], 0)
        self.assertEqual(row["snapshot_date"], db.today_kst())

    def test_parse_inventory_csv_values(self):
        data = "상품코드,창고,재고수량,입고예정,기준일\nSP-1,중앙,10,5,2026-12-30\n".encode()
        result = parsers.parse_inventory_csv(data)
        self.assertEqual(result["errors"], [])
        self.assertEqual(result["rows"][0]["on_order"], 5)
        self.assertEqual(result["rows"][0]["snapshot_date"], "2026-12-30")

    def test_parse_inventory_csv_errors_and_header(self):
        bad = parsers.parse_inventory_csv(
            "상품코드,재고수량,기준일\nSP-1,-1,2026-12-30\nSP-2,3,잘못됨\n".encode())
        self.assertEqual(bad["rows"], [])
        self.assertEqual(len(bad["errors"]), 2)
        missing = parsers.parse_inventory_csv("상품코드\nSP-1\n".encode())
        self.assertEqual(missing["errors"][0]["field"], "header")
        self.assertEqual(missing["rows"], [])


class DbTest(DbTestCase):
    def make_supplier(self, **over):
        data = {"name": "공급사", "lead_time_days": 7, "lead_time_sd": 1.0,
                "min_order_qty": 10, "order_multiple": 5, "unit_cost": 900.0}
        data.update(over)
        return db.create_supplier(self.conn, data)

    def make_sku(self, code="SP-0001", **over):
        data = {"sku_code": code, "name": "상품 " + code, "unit_cost": 1000.0,
                "unit_price": 2000.0}
        data.update(over)
        return db.create_sku(self.conn, data)

    def test_init_db_wal_and_counts(self):
        mode = self.conn.execute("PRAGMA journal_mode").fetchone()[0]
        self.assertEqual(str(mode).lower(), "wal")
        self.assertEqual(db.count_rows(self.conn, "skus"), 0)
        self.assertEqual(db.count_rows(self.conn, "channels"), 0)

    def test_channel_get_or_create_case_insensitive(self):
        first = db.get_or_create_channel(self.conn, "Store", 0.05)
        second = db.get_or_create_channel(self.conn, "store", 0.1)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len(db.list_channels(self.conn)), 1)

    def test_create_channel_auto_code(self):
        channel = db.create_channel(self.conn, {"name": "자사몰"})
        self.assertTrue(channel["code"].startswith("CH-"))
        self.assertEqual(db.get_channel(self.conn, channel["id"])["name"], "자사몰")

    def test_warehouse_get_or_create(self):
        first = db.get_or_create_warehouse(self.conn, "중앙물류센터")
        second = db.get_or_create_warehouse(self.conn, "중앙물류센터")
        self.assertEqual(first["id"], second["id"])
        self.assertTrue(first["code"].startswith("WH-"))
        self.assertEqual(len(db.list_warehouses(self.conn)), 1)

    def test_supplier_create_update(self):
        supplier = self.make_supplier()
        self.assertTrue(supplier["code"].startswith("SUP-"))
        updated = db.update_supplier(self.conn, supplier["id"], {"lead_time_days": 9})
        self.assertEqual(updated["lead_time_days"], 9)
        self.assertEqual(updated["name"], "공급사")
        with self.assertRaises(KeyError):
            db.update_supplier(self.conn, 999999, {"name": "없음"})

    def test_delete_supplier_referenced(self):
        supplier = self.make_supplier()
        self.make_sku(supplier_id=supplier["id"])
        with self.assertRaises(ValueError):
            db.delete_supplier(self.conn, supplier["id"])
        other = self.make_supplier(name="다른 공급사")
        db.delete_supplier(self.conn, other["id"])
        self.assertIsNone(db.get_supplier(self.conn, other["id"]))

    def test_create_sku_validation_and_duplicate(self):
        with self.assertRaises(ValueError):
            db.create_sku(self.conn, {"name": "코드 없음"})
        with self.assertRaises(ValueError):
            db.create_sku(self.conn, {"sku_code": "SP-X"})
        self.make_sku()
        with self.assertRaises(ValueError):
            self.make_sku()

    def test_list_skus_joined_keys(self):
        channel = db.get_or_create_channel(self.conn, "자사몰")
        supplier = self.make_supplier()
        sku = self.make_sku(channel_id=channel["id"], supplier_id=supplier["id"])
        warehouse = db.get_or_create_warehouse(self.conn, "중앙물류센터")
        db.upsert_inventory_snapshot(self.conn, sku["id"], warehouse["id"],
                                     "2026-12-30", 12, 3)
        row = db.list_skus(self.conn)[0]
        for key in ("channel_name", "supplier_name", "supplier_lead_time_days",
                    "on_hand", "on_order"):
            self.assertIn(key, row)
        self.assertEqual((row["on_hand"], row["on_order"]), (12, 3))
        self.assertEqual(db.get_sku_by_code(self.conn, "SP-0001")["id"], sku["id"])

    def test_update_and_soft_delete_sku(self):
        sku = self.make_sku()
        updated = db.update_sku(self.conn, sku["id"], {"unit_price": 2500.0})
        self.assertEqual(updated["unit_price"], 2500.0)
        db.delete_sku(self.conn, sku["id"])
        self.assertEqual(db.list_skus(self.conn), [])
        inactive = db.list_skus(self.conn, include_inactive=True)
        self.assertEqual(len(inactive), 1)
        self.assertEqual(inactive[0]["active"], 0)

    def test_upsert_daily_sales_overwrites(self):
        sku = self.make_sku()
        channel = db.get_or_create_channel(self.conn, "자사몰")
        db.upsert_daily_sales(self.conn, sku["id"], channel["id"], "2026-12-30", 3, 6000)
        db.upsert_daily_sales(self.conn, sku["id"], channel["id"], "2026-12-30", 5, 10000)
        self.assertEqual(db.count_rows(self.conn, "daily_sales"), 1)
        series = db.get_sales_series(self.conn, sku["id"], days=1, end_date="2026-12-30")
        self.assertEqual(series, [{"sale_date": "2026-12-30", "qty": 5}])

    def test_get_sales_series_fills_and_sums_channels(self):
        sku = self.make_sku()
        first = db.get_or_create_channel(self.conn, "자사몰")
        second = db.get_or_create_channel(self.conn, "쿠팡")
        db.upsert_daily_sales(self.conn, sku["id"], first["id"], "2026-12-28", 2)
        db.upsert_daily_sales(self.conn, sku["id"], second["id"], "2026-12-28", 3)
        db.upsert_daily_sales(self.conn, sku["id"], first["id"], "2026-12-30", 4)
        series = db.get_sales_series(self.conn, sku["id"], days=3, end_date="2026-12-30")
        self.assertEqual([row["qty"] for row in series], [5, 0, 4])
        self.assertEqual(db.get_sales_series(self.conn, sku["id"], days=0), [])

    def test_inventory_latest_totals(self):
        sku = self.make_sku()
        main = db.get_or_create_warehouse(self.conn, "중앙물류센터")
        busan = db.get_or_create_warehouse(self.conn, "부산제2창고")
        db.upsert_inventory_snapshot(self.conn, sku["id"], main["id"], "2026-12-29", 100, 10)
        db.upsert_inventory_snapshot(self.conn, sku["id"], main["id"], "2026-12-30", 12, 3)
        db.upsert_inventory_snapshot(self.conn, sku["id"], busan["id"], "2026-12-28", 8, 2)
        totals = db.get_inventory_totals(self.conn, sku["id"])
        self.assertEqual(totals, {"on_hand": 20, "on_order": 5,
                                  "snapshot_date": "2026-12-30"})
        latest = db.get_latest_inventory(self.conn, sku["id"])
        self.assertEqual(len(latest), 2)
        self.assertIn("warehouse_name", latest[0])

    def test_alerts_replace_list_ack(self):
        sku = self.make_sku()
        saved = db.replace_alerts(self.conn, [
            {"sku_id": sku["id"], "alert_type": "STOCKOUT", "severity": "CRITICAL",
             "message": "품절 위험", "value": 2, "threshold": 7},
            {"sku_id": sku["id"], "alert_type": "OVERSTOCK", "severity": "OVERSTOCK",
             "message": "과잉", "value": 1000, "threshold": 60},
        ])
        self.assertEqual(saved, 2)
        critical = db.list_alerts(self.conn, severity="CRITICAL")
        self.assertEqual(len(critical), 1)
        self.assertEqual(critical[0]["sku_code"], "SP-0001")
        self.assertIn("sku_name", critical[0])
        acked = db.ack_alert(self.conn, critical[0]["id"], 1)
        self.assertEqual(acked["acknowledged"], 1)
        self.assertEqual(len(db.list_alerts(self.conn, acknowledged=1)), 1)
        self.assertEqual(len(db.list_alerts(self.conn, acknowledged=0)), 1)

    def test_create_purchase_order_numbers_and_totals(self):
        supplier = self.make_supplier()
        sku = self.make_sku(supplier_id=supplier["id"])
        items = [{"sku_id": sku["id"], "qty": 10, "unit_cost": None,
                  "reason": "테스트", "stockout_days": 3}]
        first = db.create_purchase_order(self.conn, supplier["id"], items,
                                         order_date="2026-12-30")
        second = db.create_purchase_order(self.conn, supplier["id"], items,
                                          order_date="2026-12-30")
        self.assertEqual(first["po_number"], "PO-20261230-001")
        self.assertEqual(second["po_number"], "PO-20261230-002")
        self.assertEqual(first["total_qty"], 10)
        self.assertEqual(first["total_cost"], 10000.0)
        self.assertEqual(first["items"][0]["sku_code"], "SP-0001")
        self.assertEqual(first["supplier"]["name"], "공급사")

    def test_purchase_order_transitions(self):
        supplier = self.make_supplier()
        sku = self.make_sku(supplier_id=supplier["id"])
        po = db.create_purchase_order(
            self.conn, supplier["id"], [{"sku_id": sku["id"], "qty": 1}],
            order_date="2026-12-30")
        for status in ("issued", "confirmed", "received"):
            po = db.update_purchase_order_status(self.conn, po["id"], status)
            self.assertEqual(po["status"], status)
        with self.assertRaises(ValueError):
            db.update_purchase_order_status(self.conn, po["id"], "cancelled")

    def test_delete_purchase_order_draft_only(self):
        supplier = self.make_supplier()
        sku = self.make_sku(supplier_id=supplier["id"])
        draft = db.create_purchase_order(
            self.conn, supplier["id"], [{"sku_id": sku["id"], "qty": 1}],
            order_date="2026-12-30")
        issued = db.create_purchase_order(
            self.conn, supplier["id"], [{"sku_id": sku["id"], "qty": 2}],
            order_date="2026-12-30")
        db.update_purchase_order_status(self.conn, issued["id"], "issued")
        with self.assertRaises(ValueError):
            db.delete_purchase_order(self.conn, issued["id"])
        db.delete_purchase_order(self.conn, draft["id"])
        self.assertIsNone(db.get_purchase_order(self.conn, draft["id"]))
        listed = db.list_purchase_orders(self.conn)
        self.assertEqual(len(listed), 1)
        self.assertEqual(listed[0]["item_count"], 1)

    def test_audit_settings_reset_and_count_guard(self):
        audit_id = db.log_audit(self.conn, "api", "test_action", "sku", "1", "상세")
        self.assertGreater(audit_id, 0)
        self.assertEqual(db.list_audit(self.conn, limit=1)[0]["action"], "test_action")
        self.assertIsNone(db.get_setting(self.conn, "없는키"))
        self.assertEqual(db.get_setting(self.conn, "없는키", "기본"), "기본")
        db.set_setting(self.conn, "키", "값1")
        db.set_setting(self.conn, "키", "값2")
        self.assertEqual(db.get_setting(self.conn, "키"), "값2")
        self.make_sku()
        self.assertEqual(db.count_rows(self.conn, "skus; DROP TABLE skus"), 0)
        db.reset_all_data(self.conn)
        self.assertEqual(db.count_rows(self.conn, "skus"), 0)
        self.assertEqual(db.list_audit(self.conn), [])


class SampleDataTest(DbTestCase):
    def test_seed_sample_data_counts(self):
        result = sample_data.seed_sample_data(self.conn, today="2026-12-30")
        self.assertTrue(result["seeded"])
        self.assertEqual(result["skus"], 60)
        self.assertEqual(result["channels"], 3)
        self.assertEqual(result["warehouses"], 2)
        self.assertEqual(result["suppliers"], 6)
        self.assertGreater(result["sales_rows"], 0)
        self.assertGreaterEqual(result["critical"], 1)
        self.assertGreaterEqual(result["high"], 1)
        self.assertGreaterEqual(result["overstock"], 1)

    def test_seed_noop_and_force(self):
        sample_data.seed_sample_data(self.conn, today="2026-12-30")
        again = sample_data.seed_sample_data(self.conn, today="2026-12-30")
        self.assertFalse(again["seeded"])
        self.assertEqual(again["reason"], "already_seeded")
        forced = sample_data.seed_sample_data(self.conn, today="2026-12-30", force=True)
        self.assertTrue(forced["seeded"])
        self.assertEqual(db.count_rows(self.conn, "skus"), 60)

    def test_seed_deterministic(self):
        sample_data.seed_sample_data(self.conn, today="2026-12-30", seed=20261230)
        first_skus = [(row["sku_code"], row["on_hand"], row["on_order"])
                      for row in db.list_skus(self.conn)]
        first_summary = optimizer.build_analysis(self.conn, end_date="2026-12-30")["summary"]
        with tempfile.TemporaryDirectory() as tmp:
            other = db.init_db(str(Path(tmp) / "other.db"))
            try:
                sample_data.seed_sample_data(other, today="2026-12-30", seed=20261230)
                second_skus = [(row["sku_code"], row["on_hand"], row["on_order"])
                               for row in db.list_skus(other)]
                second_summary = optimizer.build_analysis(
                    other, end_date="2026-12-30")["summary"]
            finally:
                other.close()
        self.assertEqual(first_skus, second_skus)
        for key in ("sku_count", "critical_count", "high_count", "overstock_count",
                    "needs_order_count"):
            self.assertEqual(first_summary[key], second_summary[key])

    def test_seed_abc_xyz_all_present(self):
        sample_data.seed_sample_data(self.conn, today="2026-12-30")
        analysis = optimizer.build_analysis(self.conn, end_date="2026-12-30")
        for klass in ("A", "B", "C"):
            self.assertGreater(analysis["abc_counts"][klass], 0)
        for klass in ("X", "Y", "Z"):
            self.assertGreater(analysis["xyz_counts"][klass], 0)

    def test_seed_suppliers_have_no_contact_data(self):
        sample_data.seed_sample_data(self.conn, today="2026-12-30")
        for supplier in db.list_suppliers(self.conn):
            self.assertEqual(supplier["email"], "")
            self.assertEqual(supplier["phone"], "")

    def test_sample_sales_csv_bytes(self):
        data = sample_data.sample_sales_csv_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        result = parsers.parse_sales_csv(data)
        self.assertEqual(result["errors"], [])
        self.assertGreater(result["total_rows"], 0)

    def test_sample_inventory_csv_bytes(self):
        data = sample_data.sample_inventory_csv_bytes()
        self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
        result = parsers.parse_inventory_csv(data)
        self.assertEqual(result["errors"], [])
        self.assertGreater(result["total_rows"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
