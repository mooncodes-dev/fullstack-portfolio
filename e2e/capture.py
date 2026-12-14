"""Clean screenshot pass — seeds a fresh demo DB, then captures the marketing
screens without generating chat/test bookings so the shots look pristine.

Usage: python3 e2e/capture.py --base http://localhost:3100 --out ../../downloads/reserveflow_shots
"""

import argparse
from pathlib import Path

from playwright.sync_api import Page, sync_playwright, expect

ERRORS: list[str] = []


def attach(page: Page, label: str) -> None:
    page.on("console", lambda msg: ERRORS.append(f"[{label}] {msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda exc: ERRORS.append(f"[{label}] pageerror: {exc}"))


def shot(page: Page, out: Path, name: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    page.screenshot(path=str(out / name))
    print(f"  📸 {name}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:3100")
    parser.add_argument("--out", default="../../downloads/reserveflow_shots")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    out = Path(args.out).resolve()

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(viewport={"width": 1440, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul")
        page = context.new_page()
        attach(page, "desktop")

        page.goto(base, wait_until="networkidle")
        shot(page, out, "01-landing-desktop.png")
        page.evaluate("window.scrollTo(0, 760)")
        page.wait_for_timeout(500)
        shot(page, out, "01b-landing-gallery.png")
        page.evaluate("window.scrollTo(0, 0)")

        page.goto(f"{base}/login", wait_until="networkidle")
        page.fill("#email", "demo@reserveflow.ai")
        page.fill("#password", "demo1234")
        page.click("button[type=submit]")
        page.wait_for_url("**/app/dashboard**", timeout=20000)
        page.wait_for_load_state("networkidle")
        shot(page, out, "02-dashboard-desktop.png")

        page.goto(f"{base}/app/calendar", wait_until="networkidle")
        shot(page, out, "03-calendar-day.png")
        page.goto(f"{base}/app/calendar?view=week", wait_until="networkidle")
        shot(page, out, "04-calendar-week.png")
        page.goto(f"{base}/app/calendar?view=month", wait_until="networkidle")
        shot(page, out, "05-calendar-month.png")

        page.goto(f"{base}/app/bookings", wait_until="networkidle")
        shot(page, out, "05b-bookings.png")
        page.goto(f"{base}/app/crm", wait_until="networkidle")
        shot(page, out, "06-crm-kanban.png")
        page.goto(f"{base}/app/customers", wait_until="networkidle")
        page.locator("table tbody tr a").first.click()
        page.wait_for_load_state("networkidle")
        shot(page, out, "07-customer-360.png")

        page.goto(f"{base}/app/assistant", wait_until="networkidle")
        shot(page, out, "08-assistant-console.png")
        page.goto(f"{base}/app/assistant?tab=knowledge", wait_until="networkidle")
        shot(page, out, "09-knowledge-base.png")

        page.goto(f"{base}/app/messages", wait_until="networkidle")
        shot(page, out, "10-messages.png")
        page.goto(f"{base}/app/services", wait_until="networkidle")
        shot(page, out, "10b-services.png")
        page.goto(f"{base}/app/team", wait_until="networkidle")
        shot(page, out, "11-team.png")
        page.goto(f"{base}/app/analytics", wait_until="networkidle")
        shot(page, out, "12-analytics.png")
        page.goto(f"{base}/app/settings?tab=widget", wait_until="networkidle")
        page.wait_for_timeout(1200)
        shot(page, out, "13-settings-widget.png")

        page.goto(f"{base}/book/salon-muse", wait_until="networkidle")
        shot(page, out, "14-booking-portal.png")
        page.goto(f"{base}/book/salon-muse?embed=1", wait_until="networkidle")
        shot(page, out, "19-widget-embed.png")
        page.goto(f"{base}/book/barun-dental", wait_until="networkidle")
        shot(page, out, "20-clinic-portal.png")

        # Dark mode dashboard
        page.goto(f"{base}/app/dashboard", wait_until="networkidle")
        page.evaluate("localStorage.setItem('rf-theme','dark'); document.documentElement.classList.add('dark')")
        page.wait_for_timeout(400)
        shot(page, out, "24-dashboard-dark.png")
        page.evaluate("localStorage.setItem('rf-theme','light'); document.documentElement.classList.remove('dark')")

        mobile = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
        mpage = mobile.new_page()
        attach(mpage, "mobile")
        mpage.goto(f"{base}/book/salon-muse", wait_until="networkidle")
        shot(mpage, out, "21-portal-mobile.png")
        mpage.goto(f"{base}/login", wait_until="networkidle")
        mpage.fill("#email", "demo@reserveflow.ai")
        mpage.fill("#password", "demo1234")
        mpage.click("button[type=submit]")
        mpage.wait_for_url("**/app/dashboard**", timeout=20000)
        mpage.wait_for_load_state("networkidle")
        shot(mpage, out, "22-dashboard-mobile.png")
        mpage.goto(f"{base}/app/crm", wait_until="networkidle")
        shot(mpage, out, "23-crm-mobile.png")

        browser.close()

    if ERRORS:
        print(f"❌ {len(ERRORS)} console errors")
        for error in ERRORS[:20]:
            print("  -", error)
        return 1
    print("✅ clean shots captured, 0 console errors")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
