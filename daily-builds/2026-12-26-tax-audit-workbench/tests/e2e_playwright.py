#!/usr/bin/env python3
"""End-to-end browser verification for LedgerGuard v1.0.0.

Starts the real local server on an ephemeral port with a temp SQLite DB,
drives the UI with Playwright/Chromium, verifies core flows and persistence,
checks horizontal overflow at 1440px and 375px, and writes 3 screenshots.

Run (from the project root):
  PLAYWRIGHT_BROWSERS_PATH=<browsers dir> python3 tests/e2e_playwright.py

Requires: pip install playwright && playwright install chromium
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
from pathlib import Path

# Optional: set PLAYWRIGHT_BROWSERS_PATH in your environment if Chromium is installed
# in a custom location. No machine-specific path is hardcoded here.
from playwright.sync_api import sync_playwright  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import server  # noqa: E402

SHOTS = ROOT / "shots"
SHOTS.mkdir(exist_ok=True)
REPORT_PATH = ROOT / "tests" / "e2e_report.json"


class Report:
    def __init__(self):
        self.rows = []
        self.failures = []
        self.metrics = {}

    def check(self, name, cond, detail=""):
        self.rows.append({"name": name, "pass": bool(cond), "detail": str(detail)[:400]})
        print(("  PASS  " if cond else "  FAIL  ") + name + ("" if cond else "  -> " + str(detail)[:400]))
        if not cond:
            self.failures.append(name)

    def summary(self):
        return {
            "total": len(self.rows),
            "passed": sum(1 for r in self.rows if r["pass"]),
            "failed": len(self.failures),
            "checks": self.rows,
            "metrics": self.metrics,
        }


def overflow_metrics(page):
    return page.evaluate("""() => {
      const vw = window.innerWidth;
      const doc = document.documentElement;
      let worst = null, maxRight = 0;
      for (const el of document.querySelectorAll('body *')) {
        const cs = getComputedStyle(el);
        if (cs.display === 'none' || cs.visibility === 'hidden' || cs.position === 'fixed') continue;
        if (el.closest('.table-wrap') && el.closest('.table-wrap') !== el) continue;
        if (el.closest('.tabs') && el.closest('.tabs') !== el) continue;
        if (el.closest('#toast')) continue;
        const r = el.getBoundingClientRect();
        if (r.width === 0 || r.height === 0) continue;
        if (r.right > maxRight) { maxRight = r.right; worst = el.tagName + '.' + (el.className || '').toString().slice(0, 60); }
      }
      return {vw, scrollWidth: doc.scrollWidth, bodyScrollWidth: document.body.scrollWidth,
              maxRight: Math.round(maxRight), worst};
    }""")


def http_json(url):
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.status, json.loads(r.read().decode("utf-8"))

def wait_until(predicate, timeout=15.0, interval=0.15, label=""):
    """Poll a Python predicate (avoids page eval, which strict CSP blocks)."""
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            last = predicate()
            if last:
                return last
        except Exception as exc:  # noqa: BLE001
            last = exc
        time.sleep(interval)
    raise AssertionError(f"timeout waiting for {label}: last={last!r}")


def main():
    rep = Report()
    tmp = tempfile.mkdtemp()
    httpd = server.make_server("127.0.0.1", 0, os.path.join(tmp, "e2e.db"))
    port = httpd.server_address[1]
    base = f"http://127.0.0.1:{port}"
    threading.Thread(target=httpd.serve_forever, daemon=True).start()

    console_errors = []

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--no-sandbox"])
        ctx = browser.new_context(viewport={"width": 1440, "height": 1000}, locale="ko-KR")
        page = ctx.new_page()
        page.on("console", lambda m: console_errors.append(f"{m.type}: {m.text}") if m.type == "error" else None)
        page.on("pageerror", lambda e: console_errors.append(f"pageerror: {e}"))

        # ---- 1. empty state -> load demo ----
        page.goto(base, wait_until="networkidle")
        rep.check("empty state visible before data load", page.is_visible("#empty-state"))
        rep.check("theme defaults to dark", page.get_attribute("html", "data-theme") == "dark")

        page.click("#btn-empty-demo")
        wait_until(lambda: page.inner_text("#kpi-expense").strip() != "", label="kpi-expense")
        page.wait_for_timeout(400)

        rep.check("KPI 총 지출 37,404,700", page.inner_text("#kpi-expense").strip() == "37,404,700",
                  page.inner_text("#kpi-expense"))
        rep.check("KPI 거래 건수 79", page.inner_text("#kpi-txns").strip() == "79", page.inner_text("#kpi-txns"))
        rep.check("KPI HIGH 8", page.inner_text("#kpi-high").strip() == "8", page.inner_text("#kpi-high"))
        rep.check("KPI 대조 불일치 8", page.inner_text("#kpi-recon").strip() == "8", page.inner_text("#kpi-recon"))
        rep.check("KPI 기간", page.inner_text("#kpi-period").strip() == "2026-11-01 ~ 2026-11-30",
                  page.inner_text("#kpi-period"))
        rep.check("account breakdown rendered", page.locator("#account-table tbody tr").count() >= 10,
                  page.locator("#account-table tbody tr").count())
        rep.check("top vendors rendered (8)", page.locator("#vendor-table tbody tr").count() == 8)
        rep.check("HIGH issues table rendered (8)", page.locator("#high-table tbody tr").count() == 8)
        rep.check("overview disclaimer visible", "세무사" in page.inner_text("#ov-disclaimer"))
        rep.check("workspace select has demo option", "가상 주식회사 한빛테크" in page.inner_text("#workspace-select"))

        # ---- 2. desktop dark screenshot ----
        page.mouse.move(10, 500)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(3200)  # let the load toast fade out
        page.screenshot(path=str(SHOTS / "desktop-dark-1440.png"))
        rep.check("screenshot desktop-dark-1440.png saved", (SHOTS / "desktop-dark-1440.png").is_file())

        ov1440 = overflow_metrics(page)
        rep.metrics["overflow_1440_overview"] = ov1440
        rep.check("no horizontal overflow at 1440 (overview)",
                  ov1440["scrollWidth"] <= 1440 and ov1440["maxRight"] <= 1441, ov1440)

        # ---- 3. light theme toggle + screenshot ----
        page.click("#theme-toggle")
        page.wait_for_timeout(200)
        rep.check("theme toggles to light", page.get_attribute("html", "data-theme") == "light")
        bg = page.evaluate("getComputedStyle(document.body).backgroundColor")
        rep.check("light theme background is white", bg in ("rgb(255, 255, 255)", "rgb(250, 250, 250)"), bg)
        page.screenshot(path=str(SHOTS / "desktop-light-1440.png"))
        rep.check("screenshot desktop-light-1440.png saved", (SHOTS / "desktop-light-1440.png").is_file())
        page.click("#theme-toggle")
        page.wait_for_timeout(100)
        rep.check("theme back to dark", page.get_attribute("html", "data-theme") == "dark")

        # ---- 4. ledger tab: filters, drawer, override + learn ----
        page.click("#nav-ledger")
        page.wait_for_selector("#ledger-table tbody tr[data-txn]")
        rep.check("ledger lists 79 rows", page.locator("#ledger-table tbody tr[data-txn]").count() == 79,
                  page.locator("#ledger-table tbody tr[data-txn]").count())

        page.select_option("#flt-source", "bank")
        wait_until(lambda: page.locator("#ledger-table tbody tr[data-txn]").count() == 15, label="bank filter 15")
        rep.check("ledger source filter bank -> 15 rows",
                  page.locator("#ledger-table tbody tr[data-txn]").count() == 15)
        page.select_option("#flt-source", "")

        page.fill("#flt-q", "스타벅스")
        wait_until(lambda: page.locator("#ledger-table tbody tr[data-txn]").count() == 1, label="search 1")
        rep.check("ledger search '스타벅스' -> 1 row",
                  page.locator("#ledger-table tbody tr[data-txn]").count() == 1)

        page.click("#ledger-table tbody tr[data-txn]")
        page.wait_for_selector("#drawer:not(.hidden)")
        rep.check("drawer opens with journal table", page.locator("#drawer .journal-table tbody tr").count() >= 2)
        rep.check("drawer shows classification reason", "키워드 일치" in page.inner_text("#drawer-body"))

        # draft (deterministic template — no external LLM configured)
        page.click("#dr-draft")
        page.wait_for_selector("#dr-draft-box:not(.hidden)")
        rep.check("소명 초안 template generated", "소명" in page.inner_text("#dr-draft-box"))

        # override + review status + learn rule
        page.select_option("#dr-account", "830")
        page.select_option("#dr-status", "확인완료")
        page.fill("#dr-memo", "E2E 오버라이드 검증")
        page.check("#dr-learn")
        page.click("#dr-save")
        page.wait_for_selector("#drawer.hidden", state="attached")
        wait_until(lambda: "830" in page.inner_text("#ledger-table tbody tr[data-txn]"), label="ledger row 830")
        row_text = page.inner_text("#ledger-table tbody tr[data-txn]")
        rep.check("override persisted on ledger row (830 소모품비)", "830" in row_text and "소모품비" in row_text, row_text[:120])
        rep.check("review status persisted on ledger row", "확인완료" in row_text, row_text[:120])

        # override & learned rule visible on rules tab
        page.click("#nav-rules")
        page.wait_for_selector("#rules-table tbody tr")
        rep.check("override listed in rules tab", page.locator("#overrides-table tbody tr .override-delete").count() >= 1)
        rep.check("learned user rule listed", "user" in page.inner_text("#rules-table"))

        # delete learned rules & override through API to restore demo state
        _, ws_list = http_json(base + "/api/workspaces")
        ws_id = ws_list["workspaces"][0]["id"]
        _, rules = http_json(base + "/api/rules")
        for r in rules["rules"]:
            if r["source"] == "user":
                req = urllib.request.Request(f"{base}/api/rules/{urllib.parse.quote(r['id'])}", method="DELETE")
                urllib.request.urlopen(req, timeout=15).read()
        _, ovs = http_json(base + f"/api/workspaces/{ws_id}/overrides")
        for o in ovs["overrides"]:
            req = urllib.request.Request(
                f"{base}/api/workspaces/{ws_id}/overrides/{urllib.parse.quote(o['merchant_key'])}", method="DELETE")
            urllib.request.urlopen(req, timeout=15).read()

        # reset search filter
        page.click("#nav-ledger")
        page.fill("#flt-q", "")
        wait_until(lambda: page.locator("#ledger-table tbody tr[data-txn]").count() == 79, label="reset search 79")

        # ---- 5. findings tab: filter + status/memo persistence ----
        page.click("#nav-findings")
        page.wait_for_selector("#findings-table tbody tr[data-finding-row]")
        rep.check("findings lists 30 rows", page.locator("#findings-table tbody tr[data-finding-row]").count() == 30,
                  page.locator("#findings-table tbody tr[data-finding-row]").count())
        page.click('#sev-filter [data-sev="MEDIUM"]')
        rep.check("severity filter MEDIUM -> 15 rows",
                  page.locator("#findings-table tbody tr[data-finding-row]").count() == 15,
                  page.locator("#findings-table tbody tr[data-finding-row]").count())
        page.click('#sev-filter [data-sev="HIGH"]')
        rep.check("severity filter HIGH -> 8 rows",
                  page.locator("#findings-table tbody tr[data-finding-row]").count() == 8)
        page.click('#sev-filter [data-sev=""]')

        first_row = page.locator("#findings-table tbody tr[data-finding-row]").first
        fid = first_row.get_attribute("data-finding-row")
        first_row.locator(".f-status").select_option("보완요청")
        first_row.locator(".f-memo").fill("증빙 보완 요청 발송")
        first_row.locator(".f-save").click()
        page.wait_for_timeout(600)
        rep.check("finding status saved via UI", "보완요청" in page.inner_text("#findings-table tbody tr:first-child"))

        # draft modal from findings
        page.locator("#findings-table tbody tr[data-finding-row] .f-draft").first.click()
        page.wait_for_selector("#modal:not(.hidden)")
        rep.check("finding draft modal opens", "소명" in page.inner_text("#modal-body"))
        page.click("#modal-close")

        # reload page -> workspace restored from localStorage, finding status persisted
        page.reload(wait_until="networkidle")
        wait_until(lambda: page.inner_text("#kpi-expense").strip() != "", label="kpi-expense")
        page.click("#nav-findings")
        page.wait_for_selector("#findings-table tbody tr[data-finding-row]")
        rep.check("finding status persisted after reload",
                  "보완요청" in page.inner_text("#findings-table tbody tr:first-child"))
        # restore
        req = urllib.request.Request(
            f"{base}/api/workspaces/{ws_id}/findings/{fid}", method="PATCH",
            data=json.dumps({"status": "미검토", "memo": ""}).encode(), headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=15).read()

        # ---- 6. recon tab ----
        page.click("#nav-recon")
        page.wait_for_selector("#recon-table tbody tr")
        chips = page.inner_text("#recon-chips")
        rep.check("recon chips include AMT_DIFF/UNPAID/NO_PROOF", all(k in chips for k in ("AMT_DIFF", "UNPAID", "NO_PROOF")), chips)
        rep.check("recon table has >= 40 rows", page.locator("#recon-table tbody tr").count() >= 40,
                  page.locator("#recon-table tbody tr").count())

        # ---- 7. compliance tab ----
        page.click("#nav-compliance")
        page.wait_for_selector(".check-item")
        rep.check("checklist has 10 items", page.locator(".check-item").count() == 10)
        rep.check("VAT candidates table 60 rows", page.locator("#vat-table tbody tr").count() == 60,
                  page.locator("#vat-table tbody tr").count())
        rep.check("withholding candidates 2 rows", page.locator("#wht-table tbody tr").count() == 2)
        rep.check("compliance disclaimer visible", "세무사" in page.inner_text("#cp-disclaimer"))

        item = page.locator('.check-item[data-check="C01"]')
        item.locator(".ck-status").select_option("완료")
        item.locator(".ck-memo").fill("E2E 체크 완료")
        item.locator(".ck-save").click()
        page.wait_for_timeout(600)
        rep.check("checklist saved", "1 / 10" in page.inner_text("#cp-kpis"), page.inner_text("#cp-kpis"))
        page.click("#nav-overview")
        page.click("#nav-compliance")
        page.wait_for_selector(".check-item")
        c01 = page.locator('.check-item[data-check="C01"]')
        rep.check("checklist persisted after tab switch",
                  c01.locator(".ck-status").input_value() == "완료" and c01.locator(".ck-memo").input_value() == "E2E 체크 완료")

        # ---- 8. rules tab: add + delete user rule ----
        page.click("#nav-rules")
        page.wait_for_selector("#rules-table tbody tr")
        rule_rows_before = page.locator("#rules-table tbody tr").count()
        page.select_option("#rule-account", "830")
        page.fill("#rule-keywords", "E2E테스트상호")
        page.fill("#rule-excludes", "")
        page.fill("#rule-priority", "70")
        page.click('#rule-form button[type="submit"]')
        wait_until(lambda: page.locator("#rules-table tbody tr").count() == rule_rows_before + 1, label="rule added")
        rep.check("user rule added via UI", "E2E테스트상호" in page.inner_text("#rules-table"))
        page.once("dialog", lambda d: d.accept())
        page.locator("#rules-table tbody tr", has_text="E2E테스트상호").locator(".rule-delete").click()
        wait_until(lambda: page.locator("#rules-table tbody tr").count() == rule_rows_before, label="rule deleted")
        rep.check("user rule deleted via UI", "E2E테스트상호" not in page.inner_text("#rules-table"))

        # ---- 9. audit log ----
        page.click("#nav-log")
        page.wait_for_selector("#log-table tbody tr")
        log_text = page.inner_text("#log-table")
        rep.check("audit log records review actions", "transaction.review" in log_text and "finding.review" in log_text)

        # ---- 10. report export links respond ----
        status, _, raw = None, None, None
        with urllib.request.urlopen(f"{base}/api/workspaces/{ws_id}/export?format=html", timeout=30) as r:
            html_raw = r.read().decode("utf-8")
            status = r.status
        rep.check("HTML report export 200 with print CSS", status == 200 and "@media print" in html_raw)
        with urllib.request.urlopen(f"{base}/api/workspaces/{ws_id}/export?format=xlsx", timeout=30) as r:
            xlsx_raw = r.read()
        rep.check("XLSX export returns zip workbook", xlsx_raw[:2] == b"PK" and len(xlsx_raw) > 10000, len(xlsx_raw))

        # ---- 12. mobile 375px ----
        mctx = browser.new_context(viewport={"width": 375, "height": 812}, locale="ko-KR", is_mobile=True)
        mpage = mctx.new_page()
        mpage.on("console", lambda m: console_errors.append(f"mobile {m.type}: {m.text}") if m.type == "error" else None)
        mpage.on("pageerror", lambda e: console_errors.append(f"mobile pageerror: {e}"))
        mpage.goto(base, wait_until="networkidle")
        wait_until(lambda: mpage.inner_text("#kpi-expense").strip() != "", label="mobile kpi")
        mpage.wait_for_timeout(400)
        rep.check("mobile loads workspace overview", mpage.is_visible("#kpi-grid"))

        overflow_by_tab = {}
        for tab in ("overview", "ledger", "findings", "recon", "compliance", "rules", "log"):
            mpage.click(f".tab[data-tab='{tab}']")
            mpage.wait_for_timeout(450)
            m = overflow_metrics(mpage)
            overflow_by_tab[tab] = m
        rep.metrics["overflow_375"] = overflow_by_tab
        worst_tab = max(overflow_by_tab.items(), key=lambda kv: kv[1]["scrollWidth"])
        rep.check("no horizontal overflow at 375 across all tabs",
                  all(v["scrollWidth"] <= 376 and v["maxRight"] <= 377 for v in overflow_by_tab.values()),
                  worst_tab)

        # mobile dark screenshot: overview
        mpage.click(".tab[data-tab='overview']")
        mpage.wait_for_timeout(400)
        mpage.evaluate("window.scrollTo(0, 0)")
        mpage.screenshot(path=str(SHOTS / "mobile-dark-375.png"))
        rep.check("screenshot mobile-dark-375.png saved", (SHOTS / "mobile-dark-375.png").is_file())

        # mobile drawer check
        mpage.click(".tab[data-tab='ledger']")
        mpage.wait_for_selector("#ledger-table tbody tr[data-txn]")
        mpage.locator("#ledger-table tbody tr[data-txn]").first.click()
        mpage.wait_for_selector("#drawer:not(.hidden)")
        drawer_box = mpage.locator("#drawer").bounding_box()
        rep.check("mobile drawer fits viewport width", drawer_box and drawer_box["width"] <= 375, drawer_box)
        mctx.close()

        # ---- 12. upload modal flow (CSV upload into demo workspace at the end) ----
        up_csv = Path(tmp) / "e2e_upload_card.csv"
        up_csv.write_text(
            "승인일자,가맹점명,승인금액,승인번호,이용내역\n2026-12-02,E2E업로드상호,\"9,900\",E2E-1,업로드 검증\n",
            encoding="utf-8",
        )
        page.click("#btn-upload-open")
        page.wait_for_selector("#modal:not(.hidden)")
        page.set_input_files('input[data-file="card"]', str(up_csv))
        page.click('.upload-btn[data-source="card"]')
        page.wait_for_selector("#upload-result:not(.hidden)", timeout=15000)
        res_text = page.inner_text("#upload-result")
        rep.check("CSV upload inserts 1 row", "신규 1건" in res_text, res_text[:160])
        page.click("#modal-close")

        rep.check("zero console errors during E2E", len(console_errors) == 0, console_errors[:5])
        rep.metrics["console_errors"] = len(console_errors)
        rep.metrics["shot_paths"] = [f"shots/{n}" for n in ("desktop-dark-1440.png", "desktop-light-1440.png", "mobile-dark-375.png")]
        browser.close()

    httpd.shutdown()
    httpd.server_close()

    summary = rep.summary()
    REPORT_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nE2E: {summary['passed']}/{summary['total']} passed, {summary['failed']} failed")
    print("report:", REPORT_PATH)
    return 0 if summary["failed"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
