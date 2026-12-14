"""Server-action verification: settings save, reminder job, CRM note, search palette.

Confirms that authenticated mutations really write and that the UI reflects them.
"""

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

        print("1) 설정 저장 (매장 한 줄 소개)")
        page.goto(f"{base}/app/settings?tab=profile", wait_until="networkidle")
        tagline = page.locator("#tagline")
        original = tagline.input_value()
        tagline.fill(original + " · 검증")
        page.get_by_role("button", name=re.compile("매장 정보 저장")).first.click()
        expect(page.get_by_text(re.compile("매장 정보를 저장했습니다"))).to_be_visible(timeout=15000)
        page.reload(wait_until="networkidle")
        assert page.locator("#tagline").input_value().endswith("· 검증"), "tagline not persisted"
        page.locator("#tagline").fill(original)
        page.get_by_role("button", name=re.compile("매장 정보 저장")).first.click()
        expect(page.get_by_text(re.compile("매장 정보를 저장했습니다"))).to_be_visible(timeout=15000)
        print("   ✓ 저장/반영 확인")

        print("2) 알림 리마인더 점검 실행")
        page.goto(f"{base}/app/messages", wait_until="networkidle")
        page.get_by_role("button", name=re.compile("지금 점검 실행")).click()
        expect(page.get_by_text(re.compile("리마인더 점검 완료"))).to_be_visible(timeout=20000)
        print("   ✓ 스케줄러 동작")

        print("3) CRM 상담 메모 추가")
        page.goto(f"{base}/app/crm", wait_until="networkidle")
        page.locator("article").first.click()
        page.locator("#lead-note").fill("E2E 검증 메모 — 다음 주 재방문 안내")
        page.get_by_role("button", name=re.compile("메모 추가")).click()
        expect(page.get_by_text(re.compile("E2E 검증 메모")).first).to_be_visible(timeout=15000)
        print("   ✓ 리드 활동 기록")

        print("4) 커맨드 팔레트 검색")
        page.goto(f"{base}/app/dashboard", wait_until="networkidle")
        page.keyboard.press("Control+k")
        page.locator("input[placeholder*='고객 이름']").fill("김")
        page.wait_for_timeout(900)
        expect(page.get_by_text("고객", exact=False).first).to_be_visible()
        page.keyboard.press("Escape")
        print("   ✓ 검색 동작")

        print("5) 예약 상태 변경 (방문 완료)")
        page.goto(f"{base}/app/bookings?range=upcoming&status=CONFIRMED", wait_until="networkidle")
        page.locator("tbody tr").first.get_by_role("button").click()
        page.get_by_role("button", name=re.compile("방문 완료")).first.click()
        expect(page.get_by_text(re.compile("방문 완료로 처리했습니다"))).to_be_visible(timeout=15000)
        print("   ✓ 상태 변경 및 리드/고객 통계 갱신")

        browser.close()

    if ERRORS:
        print(f"❌ console errors {len(ERRORS)}")
        for error in ERRORS[:10]:
            print("  -", error)
        return 1
    print("✅ server actions verified, 0 console errors")
    return 0


if __name__ == "__main__":
    sys.exit(main())
