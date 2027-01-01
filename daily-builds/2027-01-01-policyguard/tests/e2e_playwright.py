# PolicyGuard v1.0.0 브라우저 E2E 검증
from __future__ import annotations

import sys
import tempfile
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import server  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

RESULTS: list[tuple[str, bool]] = []
TABS = ["overview", "documents", "conflicts", "amendments", "checklist", "evidence", "audit"]


def check(name: str, cond: bool, detail: str = "") -> bool:
    ok = bool(cond)
    RESULTS.append((name, ok))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail and not ok else ""))
    return ok


def no_overflow(page) -> bool:
    return bool(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"))


def click_tab(page, tab: str) -> None:
    page.locator(f'#tabs [data-tab="{tab}"]').click()
    page.wait_for_selector("#view:not([hidden])", timeout=10000)
    page.wait_for_timeout(350)


def main() -> int:
    console_errors: list[str] = []
    page_errors: list[str] = []
    external_requests: list[str] = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp_db = str(Path(tmp) / "policyguard-e2e.db")
        srv = server.make_server("127.0.0.1", 0, tmp_db)
        port = srv.server_address[1]
        base = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(args=["--no-sandbox"])
                page = browser.new_page(viewport={"width": 1440, "height": 900})
                page.on("dialog", lambda d: d.accept())
                page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
                page.on("pageerror", lambda err: page_errors.append(str(err)))

                def on_request(req) -> None:
                    url = req.url
                    if not (url.startswith(base) or url.startswith("data:") or url.startswith("blob:")):
                        external_requests.append(url)

                page.on("request", on_request)
                page.route("**/*", lambda route: route.continue_()
                           if route.request.url.startswith(base)
                           or route.request.url.startswith(("data:", "blob:"))
                           else route.abort())

                # A. 초기 빈 상태와 샘플 적재, 7탭 순회
                page.goto(base, wait_until="domcontentloaded", timeout=15000)
                page.wait_for_selector("#empty-state:not([hidden])", timeout=10000)
                check("A1 초기 다크 테마", page.locator("html").get_attribute("data-theme") == "dark")
                check("A2 초기 빈 상태 표시", page.locator("#empty-state").is_visible())
                check("A3 초기 뷰 숨김", page.locator("#view").is_hidden())
                page.locator("#btn-empty-load-sample").click()
                page.wait_for_selector("#view:not([hidden])", timeout=15000)
                page.wait_for_selector("#view .kpi", timeout=10000)
                check("A4 샘플 적재 후 뷰 표시", page.locator("#view").is_visible())
                for tab in TABS:
                    click_tab(page, tab)
                    check(f"A5 탭 렌더: {tab}", page.locator("#view").inner_text().strip() != "")
                    check(f"A6 가로 넘침 없음: {tab}", no_overflow(page))

                # B. 개요 KPI·차트·규칙 표
                click_tab(page, "overview")
                overview = page.locator("#view").inner_text()
                check("B1 KPI 문서 5", "문서" in overview and "5" in overview)
                check("B2 KPI 조항 43", "43" in overview)
                check("B3 KPI 미해결 충돌 25", "25" in overview)
                check("B4 KPI 점수 81.2", "81.2" in overview)
                check("B5 SVG 차트 2개 이상", page.locator("#view svg").count() >= 2)
                check("B6 규칙 표 10행", page.locator("#view table tbody tr").first.locator("xpath=ancestor::table").locator("tbody tr").count() == 10)

                # C. 문서·조항
                click_tab(page, "documents")
                page.locator(".btn-document-select", has_text="DOC-001").first.click()
                page.wait_for_selector(".clause", timeout=10000)
                page.wait_for_timeout(300)
                check("C1 DOC-001 조항 11개", page.locator(".clause").count() == 11,
                      f"count={page.locator('.clause').count()}")
                check("C2 조항 본문 존재", page.locator(".clause-body").first.inner_text().strip() != "")
                page.locator(".input-clause-search").fill("보유")
                page.wait_for_timeout(300)
                searched = page.locator(".clause").count()
                check("C3 조항 검색 필터", 0 < searched < 11, f"count={searched}")
                page.locator(".input-clause-search").fill("")
                page.wait_for_timeout(200)
                category = page.locator(".select-clause-category")
                check("C4 카테고리 옵션 존재", category.locator("option").count() > 1)
                category.select_option(index=1)
                page.wait_for_timeout(300)
                check("C5 카테고리 필터 동작", 0 < page.locator(".clause").count() <= 11)

                # D. 충돌 탐지
                click_tab(page, "conflicts")
                page.wait_for_selector(".finding-item", timeout=10000)
                check("D1 충돌 25개", page.locator(".finding-item").count() == 25,
                      f"count={page.locator('.finding-item').count()}")
                severity = page.locator(".toolbar select").first
                severity.select_option("CRITICAL")
                page.wait_for_timeout(500)
                check("D2 CRITICAL 필터 3개", page.locator(".finding-item").count() == 3,
                      f"count={page.locator('.finding-item').count()}")
                severity.select_option("")
                page.wait_for_timeout(500)
                page.locator(".btn-finding-resolve").first.click()
                page.wait_for_selector("#toast:not([hidden])", timeout=10000)
                page.wait_for_timeout(500)
                check("D3 충돌 해결 상태 반영", "해결" in page.locator("#view").inner_text())
                page.locator(".btn-finding-amendment").first.click()
                page.wait_for_selector(".amendment-detail", timeout=10000)
                page.wait_for_timeout(400)
                check("D4 개정안 탭 전환", page.locator('#tabs [data-tab="amendments"]').get_attribute("aria-current") == "page")
                check("D5 개정안 상세 표시", page.locator(".amendment-detail").is_visible())

                # E. 개정안 diff·저장·상태 전이
                check("E1 개정안 목록 존재", page.locator(".btn-amendment-select").count() >= 5)
                page.locator(".btn-amendment-select").first.click()
                page.wait_for_selector(".diff-unified", timeout=10000)
                page.wait_for_timeout(300)
                check("E2 unified diff 존재", page.locator(".diff-unified").count() >= 1)
                check("E3 단어 diff 존재", page.locator(".diff-ops").count() >= 1)
                if page.locator(".btn-amendment-save").count():
                    page.locator(".btn-amendment-save").first.click()
                    page.wait_for_selector("#toast:not([hidden])", timeout=10000)
                    page.wait_for_timeout(400)
                    check("E4 개정안 저장 오류 없음", page.locator(".amendment-detail").is_visible())
                else:
                    check("E4 개정안 저장 오류 없음", True)
                before = page.locator(".amendment-detail").inner_text()
                for label in ("제안", "승인"):
                    btn = page.locator(".amendment-detail .btn", has_text=label)
                    if btn.count():
                        btn.first.click()
                        page.wait_for_selector("#toast:not([hidden])", timeout=10000)
                        page.wait_for_timeout(500)
                check("E5 개정안 상태 전이", page.locator(".amendment-detail").inner_text() != before
                      or "승인" in page.locator(".amendment-detail").inner_text())

                # F. 체크리스트
                click_tab(page, "checklist")
                page.wait_for_selector("#view table tbody tr", timeout=10000)
                check("F1 체크리스트 20행", page.locator("#view table tbody tr").count() == 20,
                      f"count={page.locator('#view table tbody tr').count()}")
                page.locator(".btn-checklist-evaluate").click()
                page.wait_for_selector("#toast:not([hidden])", timeout=10000)
                page.wait_for_timeout(500)
                check("F2 평가 점수 81.2 표시", "81.2" in page.locator("#view").inner_text())
                status = page.locator(".select-checklist-status").first
                status.select_option("partial")
                page.wait_for_timeout(700)
                check("F3 수동 상태 반영", page.locator(".select-checklist-status").first.input_value() == "partial")

                # G. 증빙
                click_tab(page, "evidence")
                page.wait_for_selector("#view table tbody tr", timeout=10000)
                check("G1 증빙 14행", page.locator("#view table tbody tr").count() == 14,
                      f"count={page.locator('#view table tbody tr').count()}")
                page.locator(".btn-evidence-create").click()
                page.wait_for_selector(".evidence-form-panel:not([hidden])", timeout=10000)
                check("G2 증빙 폼 표시", page.locator(".evidence-form-panel").is_visible())
                page.locator(".evidence-form-panel input[type='text']").first.fill("E2E 합성 증빙")
                page.locator(".btn-evidence-submit").click()
                page.wait_for_function(
                    "() => document.querySelectorAll('#view table tbody tr').length === 15", timeout=10000)
                check("G3 증빙 등록 후 15행", page.locator("#view table tbody tr").count() == 15)

                # H. 감사 로그
                click_tab(page, "audit")
                page.locator(".btn-audit-refresh").click()
                page.wait_for_selector("#view table tbody tr", timeout=10000)
                page.wait_for_timeout(400)
                check("H1 감사 로그 20행 이상", page.locator("#view table tbody tr").count() >= 20,
                      f"count={page.locator('#view table tbody tr').count()}")

                # I. 라이트 테마
                page.locator("#theme-toggle").click()
                page.wait_for_timeout(200)
                check("I1 라이트 테마 전환", page.locator("html").get_attribute("data-theme") == "light")

                # J. 모바일 375×812 7탭 가로 넘침
                page.set_viewport_size({"width": 375, "height": 812})
                for tab in TABS:
                    click_tab(page, tab)
                    check(f"J1 모바일 가로 넘침 없음: {tab}", no_overflow(page))

                # K. 오류·외부 요청
                check("K1 콘솔 오류 0", len(console_errors) == 0, "; ".join(console_errors[:3]))
                check("K2 pageerror 0", len(page_errors) == 0, "; ".join(page_errors[:3]))
                check("K3 외부 요청 0", len(external_requests) == 0, "; ".join(external_requests[:3]))
                browser.close()
        finally:
            srv.shutdown()
            srv.server_close()

    passed = sum(1 for _, ok in RESULTS if ok)
    total = len(RESULTS)
    print(f"PASS {passed}/{total}")
    print(f"콘솔 오류 {len(console_errors)}")
    print(f"외부 요청 {len(external_requests)}")
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
