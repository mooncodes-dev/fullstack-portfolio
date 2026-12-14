"""ReserveFlow AI — end-to-end verification with Playwright.

Checks every core screen at desktop (1440x900) and mobile (390x844), exercises
the public booking flow end to end, and fails if any console error or page
exception occurs.

Usage:
  python3 e2e/verify.py --base http://localhost:3100 --out ../../downloads/reserveflow_shots
"""

import argparse
import os
import re
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright, expect

ERRORS: list[str] = []
SHOTS: list[Path] = []


def attach(page: Page, label: str) -> None:
    page.on("console", lambda msg: ERRORS.append(f"[{label}] console.{msg.type}: {msg.text}") if msg.type == "error" else None)
    page.on("pageerror", lambda exc: ERRORS.append(f"[{label}] pageerror: {exc}"))


def shot(page: Page, out: Path, name: str) -> None:
    out.mkdir(parents=True, exist_ok=True)
    path = out / name
    page.screenshot(path=str(path), full_page=False)
    SHOTS.append(path)
    print(f"  📸 {path}")


def login(page: Page, base: str) -> None:
    page.goto(f"{base}/login", wait_until="networkidle")
    page.fill("#email", "demo@reserveflow.ai")
    page.fill("#password", "demo1234")
    page.click("button[type=submit]")
    page.wait_for_url("**/app/dashboard**", timeout=20000)
    page.wait_for_load_state("networkidle")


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

        print("1) 랜딩 페이지")
        page.goto(base, wait_until="networkidle")
        expect(page.locator("h1")).to_contain_text("한 화면에서")
        shot(page, out, "01-landing-desktop.png")

        print("2) 로그인 → 대시보드")
        login(page, base)
        expect(page.get_by_text("오늘의 예약").first).to_be_visible()
        shot(page, out, "02-dashboard-desktop.png")

        print("3) 캘린더 (일간)")
        page.goto(f"{base}/app/calendar", wait_until="networkidle")
        expect(page.get_by_text("스마트 캘린더")).to_be_visible()
        shot(page, out, "03-calendar-day.png")
        page.goto(f"{base}/app/calendar?view=week", wait_until="networkidle")
        shot(page, out, "04-calendar-week.png")
        page.goto(f"{base}/app/calendar?view=month", wait_until="networkidle")
        shot(page, out, "05-calendar-month.png")

        print("4) 예약 관리 / 고객 / CRM")
        page.goto(f"{base}/app/bookings", wait_until="networkidle")
        expect(page.get_by_text("예약 관리").first).to_be_visible()
        page.goto(f"{base}/app/crm", wait_until="networkidle")
        expect(page.get_by_text("CRM 파이프라인").first).to_be_visible()
        shot(page, out, "06-crm-kanban.png")

        page.goto(f"{base}/app/customers", wait_until="networkidle")
        first_customer = page.locator("table tbody tr a").first
        first_customer.click()
        page.wait_for_load_state("networkidle")
        expect(page.get_by_text("누적 방문")).to_be_visible()
        shot(page, out, "07-customer-360.png")

        print("5) AI 상담 콘솔 · 지식베이스 · 테스트")
        page.goto(f"{base}/app/assistant", wait_until="networkidle")
        expect(page.get_by_text("AI 고객응대").first).to_be_visible()
        shot(page, out, "08-assistant-console.png")
        page.goto(f"{base}/app/assistant?tab=knowledge", wait_until="networkidle")
        shot(page, out, "09-knowledge-base.png")
        page.goto(f"{base}/app/assistant?tab=test", wait_until="networkidle")
        page.locator("form input").last.fill("주차 되나요?")
        page.get_by_role("button", name=re.compile("전송")).click()
        expect(page.get_by_text(re.compile("지하 주차장")).last).to_be_visible(timeout=20000)
        page.wait_for_timeout(400)
        shot(page, out, "10-assistant-simulator.png")

        print("6) 알림 · 서비스 · 팀 · 분석 · 설정")
        page.goto(f"{base}/app/messages", wait_until="networkidle")
        expect(page.get_by_text("자동 발송 규칙")).to_be_visible()
        page.goto(f"{base}/app/services", wait_until="networkidle")
        expect(page.get_by_text("서비스 메뉴")).to_be_visible()
        page.goto(f"{base}/app/team", wait_until="networkidle")
        expect(page.get_by_text("계정 초대").first).to_be_visible()
        shot(page, out, "11-team.png")
        page.goto(f"{base}/app/analytics", wait_until="networkidle")
        expect(page.get_by_text("운영 인사이트")).to_be_visible()
        shot(page, out, "12-analytics.png")
        page.goto(f"{base}/app/settings?tab=widget", wait_until="networkidle")
        expect(page.get_by_text("임베드 코드").first).to_be_visible()
        shot(page, out, "13-settings-widget.png")

        print("7) 고객 예약 포털")
        page.goto(f"{base}/book/salon-muse", wait_until="networkidle")
        expect(page.get_by_text("예약 요약")).to_be_visible()
        shot(page, out, "14-booking-portal.png")

        print("8) AI 상담 위젯")
        page.get_by_role("button", name=re.compile("AI 상담")).click()
        page.wait_for_timeout(400)
        page.locator("input[placeholder='궁금한 점을 물어보세요']").fill("주차 되나요?")
        page.locator("form button[aria-label=전송]").click()
        expect(page.get_by_text(re.compile("주차장|주차")).last).to_be_visible(timeout=15000)
        page.wait_for_timeout(400)
        shot(page, out, "15-chat-widget.png")

        print("9) 예약 플로우 (서비스→담당자→시간→정보→결제→완료)")
        page.locator("button", has_text="시그니처 컷").first.click()
        page.get_by_role("button", name=re.compile("^다음")).click()
        page.locator("button", has_text="빠른 예약").click()
        page.get_by_role("button", name=re.compile("^다음")).click()
        page.wait_for_selector("button[data-day]", timeout=20000)
        page.wait_for_timeout(600)
        # pick a day a few days out so cancel/reschedule (24h policy) is testable
        days = page.locator("button[data-day]:not([disabled])")
        days.nth(min(4, days.count() - 1)).click()
        page.wait_for_timeout(1200)
        slots = page.locator("button[data-slot]")
        if slots.count() == 0:
            raise AssertionError("예약 가능한 시간 슬롯이 없습니다")
        slots.first.click()
        page.get_by_role("button", name=re.compile("^다음")).click()
        page.fill("#book-name", "테스트고객")
        page.fill("#book-phone", "010-9911-8877")
        page.fill("#book-note", "E2E 자동 검증 예약입니다")
        page.get_by_role("button", name=re.compile("^다음")).click()
        shot(page, out, "16-booking-checkout.png")
        expect(page.get_by_text("예약 내용")).to_be_visible()
        if page.locator("#card-number").count() > 0:
            page.fill("#card-number", "4242 4242 4242 4242")
            page.fill("#card-expiry", "12/29")
            page.fill("#card-cvc", "123")
            page.fill("#card-holder", "HONGGILDONG")
        page.get_by_role("button", name=re.compile("결제하고 예약|예약 확정")).click()
        page.wait_for_url("**/complete/**", timeout=25000)
        page.wait_for_load_state("networkidle")
        expect(page.get_by_text("예약이 확정되었습니다")).to_be_visible()
        shot(page, out, "17-booking-complete.png")
        code_match = re.search(r"/complete/([A-Z0-9-]+)", page.url)
        booking_code = code_match.group(1) if code_match else ""
        print(f"  예약번호: {booking_code}")

        print("10) 예약 조회 · 변경 · 취소")
        page.goto(f"{base}/book/lookup?tenant=salon-muse", wait_until="networkidle")
        page.fill("#lookup-phone", "010-9911-8877")
        page.get_by_role("button", name=re.compile("예약 찾기")).click()
        expect(page.get_by_text(booking_code)).to_be_visible(timeout=15000)
        shot(page, out, "18-lookup.png")
        page.once("dialog", lambda dialog: dialog.accept())
        page.get_by_role("button", name=re.compile("^취소$")).first.click()
        expect(page.get_by_text(re.compile("예약을 취소했습니다"))).to_be_visible(timeout=15000)
        shot(page, out, "18b-lookup-cancelled.png")

        print("11) 임베드 위젯 / 미리보기")
        page.goto(f"{base}/book/salon-muse?embed=1", wait_until="networkidle")
        shot(page, out, "19-widget-embed.png")

        print("12) 다른 업종 매장 전환")
        page.goto(f"{base}/app/dashboard", wait_until="load")
        page.wait_for_timeout(800)
        page.locator("aside button").first.click()
        page.wait_for_timeout(300)
        with page.expect_navigation(wait_until="load"):
            page.get_by_text("바른치과의원").first.click()
        page.wait_for_timeout(1200)
        expect(page.get_by_text("바른치과의원").first).to_be_visible()
        page.goto(f"{base}/book/barun-dental", wait_until="load")
        shot(page, out, "20-clinic-portal.png")

        print("13) 모바일 (390x844)")
        mobile = browser.new_context(viewport={"width": 390, "height": 844}, locale="ko-KR", timezone_id="Asia/Seoul", is_mobile=True, has_touch=True)
        mpage = mobile.new_page()
        attach(mpage, "mobile")
        mpage.goto(f"{base}/book/salon-muse", wait_until="networkidle")
        shot(mpage, "out" if False else out, "21-portal-mobile.png")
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

    print("")
    if ERRORS:
        print(f"❌ 콘솔/페이지 오류 {len(ERRORS)}건")
        for error in ERRORS[:30]:
            print("   -", error)
        return 1
    print(f"✅ 오류 0건 · 스크린샷 {len(SHOTS)}장 저장")
    return 0


if __name__ == "__main__":
    sys.exit(main())
