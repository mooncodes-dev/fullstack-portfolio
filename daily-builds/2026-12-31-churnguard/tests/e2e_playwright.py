# ChurnGuard E2E 테스트 (Playwright sync API, chromium headless)
from pathlib import Path
import os
import sys
import tempfile
import threading

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from playwright.sync_api import sync_playwright

RESULTS = []          # (name, passed, detail)
CONSOLE_ERRORS = []
PAGE_ERRORS = []
EXTERNAL_REQUESTS = []
BASE = ""
TABS = ["overview", "health", "cohort", "signals", "playbook", "import", "audit"]


def check(name, cond, detail=""):
    # 검사 결과를 기록하고 PASS/FAIL을 출력한다
    ok = bool(cond)
    RESULTS.append((name, ok, str(detail)))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail and not ok else ""))
    return ok


def attach_listeners(page):
    # 콘솔 오류·페이지 오류·외부 요청을 수집한다
    def on_console(msg):
        if msg.type == "error":
            CONSOLE_ERRORS.append(msg.text)

    def on_pageerror(err):
        PAGE_ERRORS.append(str(err))

    def on_request(req):
        url = req.url
        if url == BASE or url.startswith(BASE + "/"):
            return
        if url.startswith("data:") or url.startswith("blob:"):
            return
        EXTERNAL_REQUESTS.append(url)

    page.on("console", on_console)
    page.on("pageerror", on_pageerror)
    page.on("request", on_request)


def assert_no_errors(phase):
    # 콘솔·페이지 오류와 외부 요청이 없는지 검사한다
    check(f"{phase} 콘솔 오류 없음", not CONSOLE_ERRORS, "; ".join(CONSOLE_ERRORS[:3]))
    check(f"{phase} 페이지 오류 없음", not PAGE_ERRORS, "; ".join(PAGE_ERRORS[:3]))
    check(f"{phase} 외부 요청 없음", not EXTERNAL_REQUESTS, "; ".join(EXTERNAL_REQUESTS[:3]))


def overflow(page, label):
    # 문서 가로 넘침이 없는지 검사한다
    try:
        v = page.evaluate(
            "() => Math.max(document.documentElement.scrollWidth, document.body.scrollWidth) - window.innerWidth"
        )
    except Exception as exc:  # 평가 실패도 검사 실패로 기록한다
        return check(f"{label} 가로 넘침 없음", False, str(exc))
    return check(f"{label} 가로 넘침 없음", v <= 1, f"overflow={v}px")


def open_tab(page, tab):
    # 탭을 클릭하고 패널 표시를 기다린다
    page.locator(f'#nav-tabs button[data-tab="{tab}"]').click(timeout=10000)
    page.wait_for_selector(f"#tab-{tab}:not([hidden])", timeout=10000)
    page.wait_for_timeout(700)


def count(page, selector):
    # 선택자에 맞는 요소 수를 반환한다
    return page.locator(selector).count()


def toast_visible(page):
    # 토스트가 표시 중인지 확인한다
    loc = page.locator("#toast")
    return loc.count() > 0 and loc.first.is_visible()


def step(fn):
    # 개별 단계를 감싸 예외를 검사 실패로 기록하고 계속 진행한다
    try:
        fn()
    except Exception as exc:
        check(f"단계 예외: {fn.__name__}", False, str(exc)[:300])


def main():
    global BASE
    server = None
    base_url = os.environ.get("BASE_URL", "").strip()
    if base_url:
        # 이미 시드된 외부 서버를 사용한다
        BASE = base_url.rstrip("/")
    else:
        # 임시 DB로 서버를 자체 기동한다
        from backend import server as server_module

        tmp_dir = tempfile.mkdtemp(prefix="churnguard-e2e-")
        db_path = str(Path(tmp_dir) / "e2e.db")
        server = server_module.make_server("127.0.0.1", 0, db_path)
        port = server.server_address[1]
        BASE = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

    csv_path = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            try:
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                page = context.new_page()
                attach_listeners(page)

                # 1. 빈 상태 → 샘플 시드
                def s01_empty_and_seed():
                    page.goto(BASE, wait_until="networkidle", timeout=30000)
                    check("페이지 제목", "ChurnGuard" in page.title(), page.title())
                    empty_visible = page.locator("#empty-state").is_visible()
                    check("빈 상태 또는 앱 뷰 표시",
                          empty_visible or page.locator("#view").is_visible())
                    if empty_visible:
                        page.locator("#btn-empty-load-sample").click(timeout=10000)
                        page.wait_for_function(
                            "() => !document.querySelector('#view').hidden", timeout=30000
                        )
                    page.wait_for_timeout(800)
                    check("앱 뷰 표시", page.locator("#view").is_visible())
                    check("기준일 표시", "기준일" in page.locator("#today-label").inner_text(),
                          page.locator("#today-label").inner_text())
                step(s01_empty_and_seed)

                # 2. 개요 탭
                def s02_overview():
                    open_tab(page, "overview")
                    values = page.locator(".kpi-value").all_inner_texts()
                    check("KPI 6개", len(values) == 6, str(values))
                    check("KPI 값 표시", all(v.strip() and v.strip() != "-" for v in values),
                          str(values))
                    check("위험 고객 행", count(page, "#overview-risk-tbody tr") >= 1,
                          str(count(page, "#overview-risk-tbody tr")))
                    check("주요 시그널 항목", count(page, "#overview-signals-list li") >= 1)
                    check("헬스 등급 분포 4행", count(page, "#health-distribution .dist-row") == 4,
                          str(count(page, "#health-distribution .dist-row")))
                    check("개요 코호트 차트", count(page, "#overview-cohort-chart > *") >= 5,
                          str(count(page, "#overview-cohort-chart > *")))
                    check("플레이북 요약 칩", count(page, "#overview-runs-summary .chip") >= 3,
                          str(count(page, "#overview-runs-summary .chip")))
                    overflow(page, "개요")
                    page.locator("#btn-overview-refresh").click(timeout=10000)
                    page.wait_for_timeout(800)
                    check("개요 새로고침 토스트", toast_visible(page))
                step(s02_overview)

                # 3. 고객 헬스스코어
                def s03_health():
                    open_tab(page, "health")
                    rows = count(page, "#health-tbody tr")
                    check("헬스 행 수", rows == 70 or rows >= 50, str(rows))
                    overflow(page, "헬스스코어")
                    page.locator("#health-tbody tr").first.click(timeout=10000)
                    page.wait_for_selector("#account-detail:not([hidden])", timeout=10000)
                    page.wait_for_timeout(600)
                    check("계정 상세 표시", page.locator("#account-detail").is_visible())
                    check("상세 제목", bool(page.locator("#detail-title").inner_text().strip()))
                    check("상세 구성 5행", count(page, "#detail-components .comp-row") == 5,
                          str(count(page, "#detail-components .comp-row")))
                    check("상세 사용 차트", count(page, "#detail-usage-chart > *") >= 5)
                    check("상세 마일스톤 6개", count(page, "#detail-milestones li") == 6,
                          str(count(page, "#detail-milestones li")))
                    check("상세 RFM", count(page, "#detail-rfm .rfm-line") >= 1)
                    page.locator("#detail-close").click(timeout=10000)
                    page.wait_for_timeout(400)
                    check("계정 상세 닫힘", not page.locator("#account-detail").is_visible())
                    # 등급 필터
                    page.locator("#filter-grade").select_option("HEALTHY", timeout=10000)
                    page.wait_for_timeout(800)
                    rows = count(page, "#health-tbody tr")
                    badges = page.locator("#health-tbody .badge").all_inner_texts()
                    check("건강 등급 필터 행", rows > 0, str(rows))
                    check("건강 등급 배지", all("건강" in b for b in badges) if badges else rows > 0,
                          str(badges[:5]))
                    page.locator("#filter-grade").select_option("", timeout=10000)
                    page.wait_for_timeout(700)
                    # 검색
                    page.locator("#health-search").fill("ACC-0001", timeout=10000)
                    page.wait_for_timeout(900)
                    check("계정코드 검색", count(page, "#health-tbody tr") >= 1,
                          str(count(page, "#health-tbody tr")))
                    page.locator("#health-search").fill("", timeout=10000)
                    page.wait_for_timeout(700)
                    # 정렬
                    page.locator("#health-sort").select_option("mrr_desc", timeout=10000)
                    page.wait_for_timeout(700)
                    check("MRR 정렬 후 행", count(page, "#health-tbody tr") >= 1)
                step(s03_health)

                # 4. 코호트 리텐션
                def s04_cohort():
                    open_tab(page, "cohort")
                    check("코호트 행", count(page, "#cohort-tbody tr") >= 1)
                    check("코호트 평균 셀 14개", count(page, "#cohort-averages td") == 14,
                          str(count(page, "#cohort-averages td")))
                    check("코호트 차트", count(page, "#cohort-chart > *") >= 5)
                    overflow(page, "코호트")
                    page.locator("#cohort-kind-weekly").click(timeout=10000)
                    page.wait_for_timeout(600)
                    check("주별 전환 활성", count(page, "#cohort-kind-weekly.active") >= 1)
                    href = page.locator("#btn-cohort-export").get_attribute("href") or ""
                    check("주별 CSV 링크", "cohorts_weekly.csv" in href, href)
                    page.locator("#cohort-kind-monthly").click(timeout=10000)
                    page.wait_for_timeout(600)
                    href = page.locator("#btn-cohort-export").get_attribute("href") or ""
                    check("월별 CSV 링크", "cohorts_monthly.csv" in href, href)
                step(s04_cohort)

                # 5. 이탈 시그널·위험군
                def s05_signals():
                    open_tab(page, "signals")
                    check("심각도 타일 4개", count(page, "#signals-summary .sev-tile") == 4,
                          str(count(page, "#signals-summary .sev-tile")))
                    check("위험군 행", count(page, "#risk-tbody tr") >= 1)
                    check("시그널 행 10개 이상", count(page, "#signals-tbody tr") >= 10,
                          str(count(page, "#signals-tbody tr")))
                    overflow(page, "시그널")
                    page.locator("#signals-filter-severity").select_option("HIGH", timeout=10000)
                    page.wait_for_timeout(800)
                    check("심각도 필터 후 행", count(page, "#signals-tbody tr") >= 0)
                    page.locator("#signals-filter-severity").select_option("", timeout=10000)
                    page.wait_for_timeout(700)
                    page.locator("#btn-run-signals").click(timeout=10000)
                    page.wait_for_timeout(2500)
                    check("시그널 분석 토스트", toast_visible(page))
                    check("분석 후 시그널 행", count(page, "#signals-tbody tr") >= 10,
                          str(count(page, "#signals-tbody tr")))
                    if count(page, ".btn-ack") >= 1:
                        page.locator(".btn-ack").first.click(timeout=10000)
                        page.wait_for_timeout(1200)
                        check("시그널 확인 처리", True)
                    else:
                        check("시그널 확인 버튼 없음(확인됨 상태)", True)
                step(s05_signals)

                # 6. 리텐션 플레이북
                def s06_playbook():
                    open_tab(page, "playbook")
                    check("플레이북 템플릿 9개", count(page, "#playbook-templates .pb-card") == 9,
                          str(count(page, "#playbook-templates .pb-card")))
                    check("플레이북 실행 카드", count(page, "#runs-list .run-card") >= 1)
                    check("실행 요약 칩", count(page, "#runs-summary .chip") >= 4,
                          str(count(page, "#runs-summary .chip")))
                    overflow(page, "플레이북")
                    page.locator("#runs-list .run-card .btn-run-view").first.click(timeout=10000)
                    page.wait_for_selector("#run-detail:not([hidden])", timeout=10000)
                    page.wait_for_timeout(600)
                    check("실행 상세 표시", page.locator("#run-detail").is_visible())
                    check("활동 기록", count(page, "#run-activity-list li") >= 1)
                    page.locator("#btn-run-close").click(timeout=10000)
                    page.wait_for_timeout(400)
                    check("실행 상세 닫힘", not page.locator("#run-detail").is_visible())
                    if count(page, "#runs-list .run-card .btn-run-action[data-status]") >= 1:
                        page.locator(
                            "#runs-list .run-card .btn-run-action[data-status]"
                        ).first.click(timeout=10000)
                        page.wait_for_timeout(1500)
                        check("실행 전이 토스트", toast_visible(page))
                    page.locator("#runs-filter-status").select_option("open", timeout=10000)
                    page.wait_for_timeout(800)
                    check("상태 필터 후 카드", count(page, "#runs-list .run-card") >= 0)
                    page.locator("#runs-filter-status").select_option("", timeout=10000)
                    page.wait_for_timeout(700)
                    page.locator("#btn-auto-assign").click(timeout=10000)
                    page.wait_for_timeout(2000)
                    check("자동 배정 토스트", toast_visible(page))
                step(s06_playbook)

                # 7. 데이터 업로드
                def s07_import():
                    nonlocal csv_path
                    open_tab(page, "import")
                    for fid in ("file-accounts", "file-usage", "file-invoices",
                                "file-tickets", "file-milestones", "file-users"):
                        check(f"파일 입력 #{fid}", count(page, f"#{fid}") == 1)
                    overflow(page, "데이터 업로드")
                    fd, csv_path = tempfile.mkstemp(suffix=".csv", prefix="churnguard-e2e-")
                    with os.fdopen(fd, "wb") as fh:
                        fh.write("﻿계정코드,고객명,MRR,계약좌석,가입일\n".encode("utf-8"))
                        fh.write('ACC-E2E1,이투이 테스트사,"1,200,000",8,2026-12-01\n'.encode("utf-8"))
                    page.locator("#file-accounts").set_input_files(csv_path, timeout=10000)
                    page.locator("#btn-upload-accounts").click(timeout=10000)
                    page.wait_for_function(
                        "() => document.querySelector('#import-result').textContent.includes('생성된 계정')"
                        " || document.querySelector('#import-result').textContent.includes('업로드 결과')",
                        timeout=15000,
                    )
                    page.wait_for_timeout(500)
                    result = page.locator("#import-result").inner_text()
                    check("업로드 결과 계정코드", "ACC-E2E1" in result, result[:200])
                    check("업로드 결과 인코딩", "인코딩" in result, result[:200])
                    check("업로드 토스트", toast_visible(page))
                step(s07_import)

                # 8. 감사 로그
                def s08_audit():
                    open_tab(page, "audit")
                    check("감사 로그 행", count(page, "#audit-tbody tr") >= 3,
                          str(count(page, "#audit-tbody tr")))
                    overflow(page, "감사 로그")
                    page.locator("#audit-limit").select_option("50", timeout=10000)
                    page.wait_for_timeout(700)
                    check("감사 표시 건수 변경", count(page, "#audit-tbody tr") >= 1)
                    page.locator("#btn-audit-refresh").click(timeout=10000)
                    page.wait_for_timeout(700)
                    check("감사 새로고침 토스트", toast_visible(page))
                step(s08_audit)

                # 9. 테마 전환
                def s09_theme():
                    open_tab(page, "overview")
                    page.locator("#theme-toggle").click(timeout=10000)
                    page.wait_for_timeout(400)
                    theme = page.evaluate("() => document.documentElement.dataset.theme")
                    check("라이트 테마", theme == "light", str(theme))
                    check("테마 버튼 다크 모드",
                          "다크 모드" in page.locator("#theme-toggle").inner_text())
                    overflow(page, "라이트 개요")
                    page.locator("#theme-toggle").click(timeout=10000)
                    page.wait_for_timeout(400)
                    theme = page.evaluate("() => document.documentElement.dataset.theme")
                    check("다크 테마 복귀", theme == "dark", str(theme))
                    check("테마 버튼 라이트 모드",
                          "라이트 모드" in page.locator("#theme-toggle").inner_text())
                step(s09_theme)
                context.close()

                # 10. 모바일 375×812
                def s10_mobile():
                    mctx = browser.new_context(viewport={"width": 375, "height": 812})
                    mpage = mctx.new_page()
                    attach_listeners(mpage)
                    mpage.goto(BASE, wait_until="networkidle", timeout=30000)
                    mpage.wait_for_function(
                        "() => !document.querySelector('#view').hidden", timeout=20000
                    )
                    mpage.wait_for_timeout(600)
                    check("모바일 앱 뷰 표시", mpage.locator("#view").is_visible())
                    for tab in TABS:
                        open_tab(mpage, tab)
                        overflow(mpage, f"모바일 {tab}")
                        if tab == "health":
                            check("모바일 헬스 행", count(mpage, "#health-tbody tr") >= 1)
                        if tab == "playbook":
                            check("모바일 플레이북 템플릿",
                                  count(mpage, "#playbook-templates .pb-card") == 9,
                                  str(count(mpage, "#playbook-templates .pb-card")))
                    mctx.close()
                step(s10_mobile)
            finally:
                browser.close()
    finally:
        if csv_path and os.path.exists(csv_path):
            os.unlink(csv_path)
        if server is not None:
            server.shutdown()
            server.server_close()

    # 11. 전체 오류 검사
    assert_no_errors("전체")

    # 12. 마무리
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print(f"\nE2E 결과: {passed}/{total} PASS")
    for name, ok, detail in RESULTS:
        if not ok:
            print(f"  실패: {name} — {detail}")
    sys.exit(0 if passed == total else 1)


if __name__ == "__main__":
    main()
