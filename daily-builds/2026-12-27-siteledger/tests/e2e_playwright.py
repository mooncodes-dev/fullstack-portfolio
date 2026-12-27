"""SiteLedger v1.0.0 Playwright E2E 검증.

실제 로컬 서버를 임시 DB로 띄우고 Chromium headless로
7개 탭·주요 CRUD·테마·모바일 레이아웃을 검증한다.
"""
from __future__ import annotations

import sys
import tempfile
import threading
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

from backend import server  # noqa: E402

RESULTS: list[tuple[str, bool, str]] = []
CONSOLE_ERRORS: list[str] = []
PAGE_ERRORS: list[str] = []
EXTERNAL_REQUESTS: list[str] = []
BASE = ""


def check(name: str, cond: bool, detail: str = "") -> bool:
    """검사 결과를 PASS/FAIL로 출력·기록한다."""
    ok = bool(cond)
    RESULTS.append((name, ok, detail))
    suffix = f" | {detail}" if detail and not ok else ""
    print(f"{'PASS' if ok else 'FAIL'} {name}{suffix}")
    return ok


def attach_listeners(page) -> None:
    """콘솔 오류·페이지 오류·외부 요청을 수집한다."""

    def on_console(msg) -> None:
        if msg.type == "error":
            CONSOLE_ERRORS.append(msg.text)

    def on_pageerror(err) -> None:
        PAGE_ERRORS.append(str(err))

    def on_request(req) -> None:
        url = req.url
        if url.startswith(BASE) or url.startswith(("data:", "blob:")):
            return
        EXTERNAL_REQUESTS.append(url)

    page.on("console", on_console)
    page.on("pageerror", on_pageerror)
    page.on("request", on_request)


def assert_no_errors(phase: str) -> None:
    """phase 종료 시점까지 오류가 없었는지 확인한다."""
    check(f"{phase}: console_errors 없음", not CONSOLE_ERRORS,
          "; ".join(CONSOLE_ERRORS[:3]))
    check(f"{phase}: page_errors 없음", not PAGE_ERRORS,
          "; ".join(PAGE_ERRORS[:3]))
    check(f"{phase}: external_requests 없음", not EXTERNAL_REQUESTS,
          "; ".join(EXTERNAL_REQUESTS[:3]))


def text_of(page, selector: str) -> str:
    """요소 텍스트를 안전하게 반환한다."""
    loc = page.locator(selector).first
    if loc.count() == 0:
        return ""
    return (loc.inner_text() or "").strip()


def count_of(page, selector: str) -> int:
    return page.locator(selector).count()


def is_visible(page, selector: str) -> bool:
    loc = page.locator(selector).first
    return loc.count() > 0 and loc.is_visible()


def is_hidden(page, selector: str) -> bool:
    loc = page.locator(selector).first
    if loc.count() == 0:
        return True
    return not loc.is_visible()


def no_overflow(page, width: int | None = None) -> bool:
    return bool(page.evaluate(
        """(w) => {
            const limit = w || window.innerWidth;
            return document.documentElement.scrollWidth <= limit
                && document.body.scrollWidth <= limit;
        }""",
        width,
    ))


def click_tab(page, tab: str) -> None:
    page.locator(f'#nav-tabs button[data-tab="{tab}"]').click()
    page.wait_for_selector(f"#tab-{tab}:not([hidden])", timeout=10000)
    page.wait_for_timeout(150)


def confirm_ok(page) -> None:
    page.wait_for_selector("#confirm-modal:not([hidden])", timeout=10000)
    page.locator("#btn-confirm-ok").click()
    page.wait_for_function(
        "() => document.querySelector('#confirm-modal').hidden",
        timeout=10000,
    )


def wait_text(page, selector: str, needle: str, timeout: int = 15000) -> bool:
    try:
        page.wait_for_function(
            """([sel, needle]) => {
                const el = document.querySelector(sel);
                return !!el && el.textContent.includes(needle);
            }""",
            arg=[selector, needle],
            timeout=timeout,
        )
        return True
    except Exception:
        return False


def wait_count(page, selector: str, expected: int, timeout: int = 15000) -> bool:
    try:
        page.wait_for_function(
            """([sel, n]) => document.querySelectorAll(sel).length === n""",
            arg=[selector, expected],
            timeout=timeout,
        )
        return True
    except Exception:
        return False


def fill(page, selector: str, value: str) -> None:
    loc = page.locator(selector)
    loc.fill(value)
    loc.dispatch_event("input")
    loc.dispatch_event("change")


def select(page, selector: str, value: str) -> None:
    page.locator(selector).select_option(value)
    page.locator(selector).dispatch_event("change")


TABS = ["overview", "bom", "unitprice", "schedule", "vo", "exports", "data"]


def phase_a(page) -> None:
    """A. 초기 빈 상태 및 샘플 로드."""
    page.goto(BASE, wait_until="networkidle")
    check("A1 empty-state 표시", is_visible(page, "#empty-state"))
    check("A2 view hidden", is_hidden(page, "#view"))

    page.locator("#btn-empty-load-sample").click()
    try:
        page.wait_for_function(
            "() => document.querySelectorAll('#project-select option').length >= 1",
            timeout=15000,
        )
        loaded = True
    except Exception:
        loaded = False
    check("A3 샘플 로드 후 프로젝트 옵션 존재", loaded)
    check("A3 KPI 계약금액에 원 포함",
          wait_text(page, "#kpi-contract .kpi-value", "원"))

    for kpi in ("kpi-contract", "kpi-revised", "kpi-bom-total", "kpi-schedule",
                "kpi-critical", "kpi-vo-pending", "kpi-risk-exposure"):
        value = text_of(page, f"#{kpi} .kpi-value")
        check(f"A4 {kpi} 값 표시", bool(value) and value != "-", value)
    check("A4 공종별 바 존재", count_of(page, "#overview-trade-bars .bar-row") >= 1)
    check("A4 프로젝트 메타 발주처",
          "발주처" in text_of(page, "#overview-meta"))
    check("A4 승인 대기 VO 목록 비어있지 않음",
          bool(text_of(page, "#overview-vo-list")))
    check("A4 상위 리스크 목록 비어있지 않음",
          bool(text_of(page, "#overview-risk-list")))
    assert_no_errors("A")


def phase_b(page, shots: Path) -> None:
    """B. 탭 전환·넘침·테마·스크린샷."""
    for tab in TABS:
        click_tab(page, tab)
        check(f"B5 탭 {tab} 표시", is_visible(page, f"#tab-{tab}"))
        others_hidden = all(
            is_hidden(page, f"#tab-{other}") for other in TABS if other != tab)
        check(f"B5 탭 {tab} 외 패널 hidden", others_hidden)
        check(f"B5 탭 {tab} 가로 넘침 0", no_overflow(page))

    click_tab(page, "overview")
    theme = page.evaluate("() => document.documentElement.dataset.theme")
    check("B6 기본 다크 테마", theme == "dark", str(theme))
    page.screenshot(path=str(shots / "desktop-dark-1440.png"), full_page=True)

    page.locator("#theme-toggle").click()
    page.wait_for_function(
        "() => document.documentElement.dataset.theme === 'light'", timeout=5000)
    check("B7 라이트 테마 전환", True)
    check("B7 토글 버튼 텍스트 다크",
          "다크" in text_of(page, "#theme-toggle"),
          text_of(page, "#theme-toggle"))
    page.wait_for_timeout(300)  # 120ms 색 전환 완료 후 캡처
    page.screenshot(path=str(shots / "desktop-light-1440.png"), full_page=True)

    page.locator("#theme-toggle").click()
    page.wait_for_function(
        "() => document.documentElement.dataset.theme === 'dark'", timeout=5000)
    check("B7 다크 복귀", True)
    page.wait_for_timeout(250)

    page.reload(wait_until="networkidle")
    page.wait_for_selector("#kpi-contract .kpi-value", timeout=15000)
    theme = page.evaluate("() => document.documentElement.dataset.theme")
    check("B8 새로고침 후 다크 유지", theme == "dark", str(theme))
    assert_no_errors("B")


def phase_c(page) -> None:
    """C. 물량 산출(BOM) CRUD·검색·재계산·시뮬레이션."""
    click_tab(page, "bom")
    check("C9 BOM 행 36개", wait_count(page, "#bom-tbody tr[data-id]", 36),
          str(count_of(page, "#bom-tbody tr[data-id]")))

    page.locator("#btn-bom-add").click()
    page.wait_for_selector("#drawer:not([hidden])", timeout=10000)
    check("C10 드로어 표시", is_visible(page, "#drawer"))
    fill(page, "#f-zone", "테스트구역")
    fill(page, "#f-trade", "타일공사")
    fill(page, "#f-code", "E2E-001")
    fill(page, "#f-name", "E2E 타일")
    fill(page, "#f-unit", "m²")
    select(page, "#f-calc-type", "area")
    fill(page, "#f-length", "1000")
    fill(page, "#f-width", "2000")
    fill(page, "#f-count", "2")
    fill(page, "#f-waste", "5")
    fill(page, "#f-unit-price", "10000")
    preview_ok = wait_text(page, "#bom-drawer-preview", "42,000", timeout=5000)
    check("C10 미리보기 42,000", preview_ok,
          text_of(page, "#bom-drawer-preview"))

    page.locator("#btn-save-bom").click()
    page.wait_for_function(
        "() => document.querySelector('#drawer').hidden", timeout=10000)
    check("C11 저장 후 행 37개", wait_count(page, "#bom-tbody tr[data-id]", 37))
    row_text = page.evaluate(
        """() => {
            const rows = [...document.querySelectorAll('#bom-tbody tr[data-id]')];
            const row = rows.find(r => r.textContent.includes('E2E 타일'));
            return row ? row.textContent : '';
        }""")
    check("C11 행에 E2E 타일·42,000원",
          "E2E 타일" in row_text and "42,000원" in row_text, row_text)

    page.locator("#bom-tbody tr[data-id]", has_text="E2E 타일").first.click()
    page.wait_for_selector("#drawer:not([hidden])", timeout=10000)
    fill(page, "#f-count", "3")
    page.locator("#btn-save-bom").click()
    page.wait_for_function(
        "() => document.querySelector('#drawer').hidden", timeout=10000)
    check("C12 수정 후 63,000원",
          wait_text(page, "#bom-tbody", "63,000원"))

    page.locator("#bom-tbody tr[data-id]", has_text="E2E 타일").first.click()
    page.wait_for_selector("#drawer:not([hidden])", timeout=10000)
    page.locator("#btn-delete-bom").click()
    confirm_ok(page)
    check("C13 삭제 후 행 36개 복귀",
          wait_count(page, "#bom-tbody tr[data-id]", 36))

    fill(page, "#bom-search", "타일")
    page.wait_for_timeout(400)
    filtered = count_of(page, "#bom-tbody tr[data-id]")
    check("C14 검색 필터링", 0 < filtered < 36, str(filtered))
    fill(page, "#bom-search", "")
    check("C14 검색 해제 후 36개",
          wait_count(page, "#bom-tbody tr[data-id]", 36))

    page.locator("#btn-bom-recalc").click()
    check("C15 재계산 토스트", wait_text(page, "#toast", "재계산"))

    fill(page, "#sim-extra-waste", "2")
    fill(page, "#sim-multiplier", "1")
    page.locator("#btn-bom-simulate").click()
    check("C16 시뮬레이션 결과",
          wait_text(page, "#bom-sim-result", "시뮬레이션"))

    summary = text_of(page, "#bom-summary")
    check("C17 BOM 합계 표시",
          "BOM 합계" in summary or bool(summary), summary[:80])
    assert_no_errors("C")


def phase_d(page) -> None:
    """D. 일위대가 조회·추가·JSON 검증."""
    click_tab(page, "unitprice")
    before = count_of(page, "#unitprice-list .up-row[data-id]")
    check("D18 일위대가 행 존재", before >= 1, str(before))

    page.locator("#unitprice-list .up-row[data-id]").first.click()
    page.wait_for_timeout(300)
    check("D18 상세에 단가 포함",
          "단가" in text_of(page, "#unitprice-detail"))
    check("D18 코드 채워짐",
          bool(page.locator("#u-code").input_value()))

    page.locator("#btn-up-add").click()
    page.wait_for_timeout(200)
    check("D19 추가 시 코드 초기화",
          page.locator("#u-code").input_value() == "")
    fill(page, "#u-code", "E2E-UP")
    fill(page, "#u-name", "E2E 단가")
    fill(page, "#u-trade", "타일공사")
    fill(page, "#u-unit", "m²")
    fill(page, "#u-material", "1000")
    fill(page, "#u-labor", "2000")
    fill(page, "#u-overhead", "6")
    fill(page, "#u-profit", "5")
    page.wait_for_timeout(600)
    check("D19 미리보기에 단가 포함",
          "단가" in text_of(page, "#u-preview"), text_of(page, "#u-preview"))

    fill(page, "#u-breakdown", "not-json")
    page.wait_for_timeout(600)
    check("D20 JSON 오류 표시",
          bool(text_of(page, "#u-breakdown-error")))
    fill(page, "#u-breakdown",
         '{"labor":[],"material":[],"equipment":[],"expense":[]}')
    page.wait_for_timeout(600)
    check("D20 JSON 복원 후 오류 해제",
          not text_of(page, "#u-breakdown-error"),
          text_of(page, "#u-breakdown-error"))

    page.locator("#btn-up-save").click()
    check("D21 저장 후 행 1 증가",
          wait_count(page, "#unitprice-list .up-row[data-id]", before + 1),
          str(count_of(page, "#unitprice-list .up-row[data-id]")))
    check("D21 토스트 표시", bool(text_of(page, "#toast")))
    assert_no_errors("D")


def phase_e(page) -> None:
    """E. 공정표 간트/CPM·작업·의존성 추가."""
    click_tab(page, "schedule")
    page.wait_for_selector("#schedule-tbody tr[data-task-id]", timeout=15000)
    gantt_rows = count_of(page, "#gantt .gantt-row[data-code]")
    task_rows = count_of(page, "#schedule-tbody tr[data-task-id]")
    check("E22 간트 행 == 표 행(20)", gantt_rows == task_rows == 20,
          f"gantt={gantt_rows} table={task_rows}")
    check("E22 크리티컬 바 존재",
          count_of(page, "#gantt .gantt-bar.is-critical") >= 1)

    page.locator("#btn-task-add").click()
    page.wait_for_selector("#task-form-wrap:not([hidden])", timeout=10000)
    fill(page, "#t-code", "E2E-T")
    fill(page, "#t-name", "E2E 작업")
    fill(page, "#t-trade", "청소·준공정리")
    fill(page, "#t-duration", "2")
    fill(page, "#t-progress", "0")
    select(page, "#t-status", "planned")
    page.locator("#btn-task-save").click()
    check("E23 작업 추가 후 21개",
          wait_count(page, "#schedule-tbody tr[data-task-id]", 21))
    check("E23 행에 E2E-T", "E2E-T" in text_of(page, "#schedule-tbody"))

    deps_before = count_of(page, "#dep-list .dep-row")
    page.locator("#btn-dep-add").click()
    page.wait_for_selector("#dep-form-wrap:not([hidden])", timeout=10000)
    select(page, "#d-pred", "T20")
    select(page, "#d-succ", "E2E-T")
    select(page, "#d-type", "FS")
    page.locator("#btn-dep-save").click()
    check("E24 의존성 1 증가",
          wait_count(page, "#dep-list .dep-row", deps_before + 1),
          f"{deps_before} -> {count_of(page, '#dep-list .dep-row')}")

    check("E25 경고 영역 존재", count_of(page, "#schedule-warnings") == 1)
    assert_no_errors("E")


def phase_f(page) -> None:
    """F. 변경계약 승인·리스크 추가·분석 패널."""
    click_tab(page, "vo")
    page.wait_for_selector("#vo-list .vo-item[data-vo-id]", timeout=15000)
    check("F26 VO 요약 메트릭 ≥ 4",
          count_of(page, "#vo-summary .vo-metric") >= 4)
    check("F26 VO 항목 4개",
          count_of(page, "#vo-list .vo-item[data-vo-id]") == 4,
          str(count_of(page, "#vo-list .vo-item[data-vo-id]")))

    submitted = page.locator(
        "#vo-list .vo-item", has_text="submitted").first
    check("F27 submitted VO 존재", submitted.count() > 0)
    if submitted.count() > 0:
        submitted.locator(
            '.btn-decide[data-decision="approved"]').first.click()
        confirm_ok(page)
        try:
            page.wait_for_function(
                """() => ![...document.querySelectorAll('#vo-list .vo-item')]
                    .some(el => el.textContent.includes('submitted'))""",
                timeout=15000,
            )
            decided = True
        except Exception:
            decided = "approved" in text_of(page, "#vo-list")
        check("F27 VO 승인 반영", decided)

    check("F28 VO 경고 영역 존재", count_of(page, "#vo-alerts") == 1)
    matrix_rows = count_of(page, "#decision-matrix tbody tr")
    check("F28 결정 매트릭스 행 존재",
          count_of(page, "#decision-matrix table") >= 1 or matrix_rows >= 1,
          str(matrix_rows))
    check("F28 몬테카를로 결과 존재", bool(text_of(page, "#mc-result")))
    check("F28 히스토그램 12버킷",
          count_of(page, "#mc-histogram .hist-col") == 12,
          str(count_of(page, "#mc-histogram .hist-col")))

    page.locator("#btn-risk-add").click()
    page.wait_for_selector("#risk-form-wrap:not([hidden])", timeout=10000)
    fill(page, "#r-name", "E2E 리스크")
    select(page, "#r-category", "cost")
    fill(page, "#r-probability", "0.4")
    fill(page, "#r-cost-impact", "5000000")
    fill(page, "#r-schedule-impact", "3")
    page.locator("#btn-risk-save").click()
    check("F29 리스크 추가 후 7개",
          wait_count(page, "#risk-tbody tr[data-risk-id]", 7),
          str(count_of(page, "#risk-tbody tr[data-risk-id]")))
    assert_no_errors("F")


def phase_g(page) -> None:
    """G. 발주서 생성·발행·내보내기 링크."""
    click_tab(page, "exports")
    links = page.evaluate(
        """() => [...document.querySelectorAll('#export-links a')]
            .map(a => a.getAttribute('href') || '')""")
    check("G30 내보내기 링크 ≥ 9", len(links) >= 9, str(len(links)))
    check("G30 링크 href 형식",
          all(h.startswith("/api/projects/") and "export?type=" in h
              for h in links),
          "; ".join(links[:3]))

    fill(page, "#p-vendor", "한빛타일")
    fill(page, "#p-trade", "타일공사")
    fill(page, "#p-due", "2027-01-15")
    page.wait_for_timeout(400)
    check("G31 발주 미리보기에 대상 포함",
          "대상" in text_of(page, "#po-form-preview"),
          text_of(page, "#po-form-preview"))
    page.locator("#btn-po-create").click()
    try:
        page.wait_for_function(
            "() => document.querySelectorAll('#po-tbody tr[data-po-id]').length >= 1",
            timeout=15000,
        )
        created = True
    except Exception:
        created = False
    check("G31 발주서 생성", created)
    check("G31 PO-001 포함", "PO-001" in text_of(page, "#po-tbody"))

    issue_btn = page.locator("#po-tbody .btn-issue-po").first
    if issue_btn.count() > 0:
        issue_btn.click()
        if is_visible(page, "#confirm-modal"):
            confirm_ok(page)
        check("G32 발행 후 issued 표시",
              wait_text(page, "#po-tbody", "issued"))
    else:
        check("G32 발행 버튼 존재", False)

    check("G33 발주 제안 존재",
          count_of(page, "#po-suggestions .po-item") >= 1)
    assert_no_errors("G")


def phase_h(page) -> None:
    """H. 데이터·CSV 가져오기·감사 로그·두 번째 샘플·백업."""
    click_tab(page, "data")
    check("H34 샘플 카드 3개",
          count_of(page, "#sample-cards .sample-card") == 3,
          str(count_of(page, "#sample-cards .sample-card")))

    select(page, "#import-kind", "bom")
    csv_text = (
        "구역,공종,품목코드,품명,단위,산출식,가로,세로,수량,할증률,단가\n"
        "테스트,타일공사,IMP-E2E,수입 타일,m²,면적,1000,2000,1,5%,25000"
    )
    fill(page, "#import-text", csv_text)
    page.locator("#btn-import").click()
    check("H35 CSV 가져오기 성공 1건",
          wait_text(page, "#import-result", "성공 1건"),
          text_of(page, "#import-result"))

    check("H36 감사 로그 존재",
          count_of(page, "#audit-list .audit-row") >= 1)

    click_tab(page, "overview")
    before_value = page.locator("#project-select").input_value()
    before_total = text_of(page, "#kpi-bom-total .kpi-value")
    click_tab(page, "data")
    page.locator(
        '.btn-load-sample[data-sample="apartment_remodel"]').click()
    try:
        page.wait_for_function(
            """([prevId, prevTotal]) => {
                const sel = document.querySelector('#project-select');
                const total = document.querySelector('#kpi-bom-total .kpi-value');
                return sel && sel.value !== prevId
                    && total && total.textContent.trim() !== prevTotal;
            }""",
            arg=[before_value, before_total],
            timeout=15000,
        )
        switched = True
    except Exception:
        switched = page.locator("#project-select").input_value() != before_value
    check("H37 두 번째 샘플로 전환", switched)

    click_tab(page, "data")
    try:
        with page.expect_download(timeout=10000) as dl_info:
            page.locator("#btn-backup").click()
        download = dl_info.value
        check("H38 백업 다운로드", bool(download.suggested_filename))
    except Exception as exc:  # 선택 시나리오: 실패해도 사유 기록
        check("H38 백업 다운로드", False, str(exc)[:120])
    assert_no_errors("H")


def phase_i(browser, shots: Path) -> None:
    """I. 모바일 375×812 레이아웃."""
    context = browser.new_context(viewport={"width": 375, "height": 812})
    page = context.new_page()
    attach_listeners(page)
    try:
        page.goto(BASE, wait_until="networkidle")
        page.wait_for_selector("#kpi-contract .kpi-value", timeout=15000)
        for tab in TABS:
            click_tab(page, tab)
            check(f"I40 모바일 탭 {tab} 가로 넘침 0",
                  no_overflow(page, 375))
        # 테스트 조작으로 변형되지 않은 깨끗한 샘플을 하나 새로 불러와 스크린샷 상태 준비
        click_tab(page, "data")
        before_value = page.locator("#project-select").input_value()
        page.locator('.btn-load-sample[data-sample="cafe_interior"]').click()
        page.wait_for_function(
            "(prev) => document.querySelector('#project-select').value !== prev",
            arg=before_value, timeout=15000)
        page.wait_for_function(
            "() => { const el = document.querySelector('#kpi-bom-total .kpi-value');"
            " return el && el.textContent.includes('47,501,134'); }", timeout=15000)
        click_tab(page, "overview")
        page.wait_for_timeout(300)
        check("I40 모바일 클린 샘플 상태",
              "47,501,134" in text_of(page, "#kpi-bom-total .kpi-value"))
        check("I40 모바일 overview 넘침 0", no_overflow(page, 375))
        page.screenshot(path=str(shots / "mobile-dark-375.png"), full_page=True)
        nav_width = page.evaluate(
            "() => document.querySelector('#nav-tabs')"
            ".getBoundingClientRect().width")
        check("I41 nav-tabs 폭 ≤ 375", nav_width <= 375, str(nav_width))
        check("I41 KPI 값 표시",
              bool(text_of(page, "#kpi-contract .kpi-value")))
        theme = page.evaluate("() => document.documentElement.dataset.theme")
        check("I39 모바일 기본 다크", theme == "dark", str(theme))
    finally:
        context.close()
    assert_no_errors("I")


def main() -> None:
    """서버·브라우저를 띄워 전체 시나리오를 실행한다."""
    global BASE
    shots = PROJECT_ROOT / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.TemporaryDirectory()
    db_path = str(Path(tmp.name) / "e2e.db")
    srv = server.make_server("127.0.0.1", 0, db_path)
    port = srv.server_address[1]
    BASE = f"http://127.0.0.1:{port}"
    thread = threading.Thread(target=srv.serve_forever, daemon=True)
    thread.start()
    browser = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            context = browser.new_context(
                viewport={"width": 1440, "height": 900})
            page = context.new_page()
            attach_listeners(page)
            try:
                phase_a(page)
                phase_b(page, shots)
                phase_c(page)
                phase_d(page)
                phase_e(page)
                phase_f(page)
                phase_g(page)
                phase_h(page)
            finally:
                context.close()
            phase_i(browser, shots)
            browser.close()
            browser = None
    finally:
        if browser is not None:
            try:
                browser.close()
            except Exception:
                pass
        srv.shutdown()
        srv.server_close()
        tmp.cleanup()

    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    check("J42 console_errors == 0", not CONSOLE_ERRORS)
    check("J42 page_errors == 0", not PAGE_ERRORS)
    check("J42 external_requests == 0", not EXTERNAL_REQUESTS)
    passed = sum(1 for _, ok, _ in RESULTS if ok)
    total = len(RESULTS)
    print(
        f"E2E: {passed}/{total} PASS | "
        f"console_errors={len(CONSOLE_ERRORS)} | "
        f"page_errors={len(PAGE_ERRORS)} | "
        f"external_requests={len(EXTERNAL_REQUESTS)}"
    )
    if passed != total:
        for name, ok, detail in RESULTS:
            if not ok:
                print(f"  FAILED: {name} {detail}")
        sys.exit(1)


if __name__ == "__main__":
    main()
