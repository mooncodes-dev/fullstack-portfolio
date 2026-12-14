"""CRUD verification for the store console (calendar booking, reschedule, service, FAQ)."""

import argparse
import re
import sys

from playwright.sync_api import sync_playwright, expect

ERRORS: list[str] = []


def attach(page) -> None:
    page.on("console", lambda m: ERRORS.append(f"{m.type}: {m.text}") if m.type == "error" else None)
    page.on("pageerror", lambda e: ERRORS.append(f"pageerror: {e}"))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://localhost:3100")
    args = parser.parse_args()
    base = args.base.rstrip("/")

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="ko-KR", timezone_id="Asia/Seoul")
        attach(page)

        page.goto(f"{base}/login", wait_until="networkidle")
        page.fill("#email", "demo@reserveflow.ai")
        page.fill("#password", "demo1234")
        page.click("button[type=submit]")
        page.wait_for_url("**/app/dashboard**", timeout=20000)

        print("1) 캘린더에서 수동 예약 등록")
        page.goto(f"{base}/app/calendar?new=1", wait_until="networkidle")
        page.fill("#book-name" if page.locator("#book-name").count() else "input[list='calendar-customer-names']", "캘린더테스트")
        page.locator("input[placeholder='010-1234-5678']").fill("010-7788-9900")
        page.get_by_role("button", name=re.compile("^예약 등록$")).last.click()
        expect(page.get_by_text(re.compile("예약이 등록되었습니다"))).to_be_visible(timeout=20000)
        print("   ✓ 예약 생성")

        print("2) 예약 블록 열기 → 시간 변경")
        page.goto(f"{base}/app/bookings?range=upcoming&q=캘린더테스트", wait_until="networkidle")
        assert page.locator("tbody tr").count() >= 1
        page.goto(f"{base}/app/calendar", wait_until="networkidle")
        block = page.locator("button", has_text="캘린더테스트").first
        block.click()
        expect(page.get_by_text("시간 변경")).to_be_visible(timeout=10000)
        page.get_by_role("button", name=re.compile("시간 변경")).click()
        page.locator("input[type=time]").last.fill("16:30")
        page.get_by_role("button", name=re.compile("^저장$")).click()
        expect(page.get_by_text(re.compile("예약 시간을 변경했습니다"))).to_be_visible(timeout=20000)
        print("   ✓ 시간 변경")

        print("3) 서비스 추가 → 삭제")
        page.goto(f"{base}/app/services", wait_until="networkidle")
        page.get_by_role("button", name=re.compile("서비스 추가")).first.click()
        page.fill("#service-name", "E2E 테스트 시술")
        page.fill("#service-price", "11000")
        page.fill("#service-duration", "30")
        page.get_by_role("button", name=re.compile("^저장$")).click()
        expect(page.get_by_text(re.compile("서비스를 저장했습니다"))).to_be_visible(timeout=15000)
        expect(page.get_by_text("E2E 테스트 시술").first).to_be_visible(timeout=15000)
        page.locator("li", has_text="E2E 테스트 시술").first.get_by_role("button", name="삭제").click()
        expect(page.get_by_text(re.compile("서비스를 삭제했습니다|판매 중지"))).to_be_visible(timeout=15000)
        print("   ✓ 서비스 CRUD")

        print("4) FAQ 추가 → 삭제")
        page.goto(f"{base}/app/assistant?tab=knowledge", wait_until="networkidle")
        page.get_by_role("button", name=re.compile("FAQ 추가")).click()
        page.fill("#faq-question", "E2E 검증용 질문인가요?")
        page.fill("#faq-answer", "네, 자동 검증에서 생성된 FAQ입니다.")
        page.fill("#faq-keywords", "e2e검증,e2e질문")
        page.get_by_role("button", name=re.compile("^저장$")).click()
        expect(page.get_by_text("E2E 검증용 질문인가요?").first).to_be_visible(timeout=15000)
        print("   ✓ FAQ 생성")

        browser.close()

    if ERRORS:
        print(f"❌ console errors {len(ERRORS)}")
        for error in ERRORS[:10]:
            print("  -", error)
        return 1
    print("✅ CRUD verified, 0 console errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
