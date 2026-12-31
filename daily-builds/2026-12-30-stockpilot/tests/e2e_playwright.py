from pathlib import Path
import re
import sys
import tempfile
import threading

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend import server
from backend import sample_data
from playwright.sync_api import sync_playwright


# 모든 단계의 검사 결과와 브라우저 오류를 누적한다.
RESULTS = []
CONSOLE_ERRORS = []
PAGE_ERRORS = []
EXTERNAL_REQUESTS = []
BASE = ""

TABS = ["overview", "forecast", "optimize", "abcxyz", "po", "import", "audit"]

KPI_IDS = [
    "kpi-skus",
    "kpi-stockout",
    "kpi-inventory-value",
    "kpi-overstock",
    "kpi-order-value",
    "kpi-avg-mape",
]

TIMEOUT = 15_000


def check(name, cond, detail=""):
    """검사 결과를 기록하고 실패하더라도 다음 검사를 진행한다."""
    passed = bool(cond)
    RESULTS.append((name, passed, str(detail)))
    status = "PASS" if passed else "FAIL"
    suffix = f" | {detail}" if detail and not passed else ""
    print(f"[{status}] {name}{suffix}", flush=True)
    return passed


def attach_listeners(page):
    """페이지 이동 전부터 콘솔 오류, 실행 오류, 외부 요청을 감시한다."""
    def on_console(message):
        if message.type == "error":
            CONSOLE_ERRORS.append(message.text)

    def on_page_error(error):
        PAGE_ERRORS.append(str(error))

    def on_request(request):
        url = request.url
        if url == BASE or url.startswith((BASE + "/", "data:", "blob:")):
            return
        EXTERNAL_REQUESTS.append(url)

    page.on("console", on_console)
    page.on("pageerror", on_page_error)
    page.on("request", on_request)


def assert_no_errors(phase):
    """현재 단계까지 누적된 오류와 외부 요청을 검사한다."""
    check(
        f"{phase} 콘솔 오류 없음",
        not CONSOLE_ERRORS,
        f"오류 {len(CONSOLE_ERRORS)}건",
    )
    check(
        f"{phase} 페이지 실행 오류 없음",
        not PAGE_ERRORS,
        f"오류 {len(PAGE_ERRORS)}건",
    )
    check(
        f"{phase} 외부 요청 없음",
        not EXTERNAL_REQUESTS,
        f"외부 요청 {len(EXTERNAL_REQUESTS)}건",
    )


def text_of(page, selector):
    """첫 번째 일치 요소의 앞뒤 공백을 제거한 텍스트를 반환한다."""
    return (page.locator(selector).first.text_content() or "").strip()


def count_of(page, selector):
    return page.locator(selector).count()


def is_visible(page, selector):
    return page.locator(selector).first.is_visible()


def is_hidden(page, selector):
    return page.locator(selector).first.is_hidden()


def no_overflow(page, width=None):
    """표 내부 스크롤과 문서 전체의 가로 넘침을 구분한다."""
    return page.evaluate(
        """width => {
            const limit = width || window.innerWidth;
            return document.documentElement.scrollWidth <= limit
                && document.body.scrollWidth <= limit;
        }""",
        width,
    )


def overflow_detail(page):
    sizes = page.evaluate(
        """() => [
            window.innerWidth,
            document.documentElement.scrollWidth,
            document.body.scrollWidth
        ]"""
    )
    return f"화면 {sizes[0]}px, 문서 {sizes[1]}px, 본문 {sizes[2]}px"


def click_tab(page, tab):
    """탭 활성화와 패널 표시가 모두 완료될 때까지 기다린다."""
    page.locator(f'#nav-tabs button[data-tab="{tab}"]').click()
    page.locator(f"#tab-{tab}:not([hidden])").wait_for(
        state="visible", timeout=TIMEOUT
    )


def wait_text(page, selector, needle):
    page.wait_for_function(
        """([selector, needle]) => {
            const element = document.querySelector(selector);
            return element !== null && element.textContent.includes(needle);
        }""",
        arg=[selector, needle],
        timeout=TIMEOUT,
    )


def wait_count(page, selector, n):
    """목록 추가뿐 아니라 삭제 후 정확한 개수도 검사할 수 있게 한다."""
    page.wait_for_function(
        """([selector, n]) => document.querySelectorAll(selector).length === n""",
        arg=[selector, n],
        timeout=TIMEOUT,
    )


def wait_min_count(page, selector, n=1):
    page.wait_for_function(
        """([selector, n]) => document.querySelectorAll(selector).length >= n""",
        arg=[selector, n],
        timeout=TIMEOUT,
    )


def confirm_ok(page):
    page.locator("#confirm-modal:not([hidden])").wait_for(
        state="visible", timeout=TIMEOUT
    )
    page.locator("#btn-confirm-ok").click()


def theme_of(page):
    return page.evaluate("() => document.documentElement.dataset.theme")


def wait_theme(page, theme):
    page.wait_for_function(
        "theme => document.documentElement.dataset.theme === theme",
        arg=theme,
        timeout=TIMEOUT,
    )


def wait_layout(page):
    """화면 갱신과 레이아웃 계산이 끝난 뒤 폭과 스크린샷을 검사한다."""
    page.evaluate(
        """() => new Promise(resolve => {
            requestAnimationFrame(() => requestAnimationFrame(() => resolve()));
        })"""
    )


def wait_tab_data(page, tab):
    """지연 로드되는 표가 채워진 상태에서 가로 넘침을 검사한다."""
    selectors = {
        "overview": "#overview-risk-tbody tr",
        "forecast": "#forecast-tbody tr",
        "optimize": "#optimize-tbody tr",
        "abcxyz": "#abcxyz-tbody tr",
        "audit": "#audit-tbody tr",
    }
    if tab in selectors:
        wait_min_count(page, selectors[tab])
    elif tab == "po":
        page.wait_for_function(
            """() => {
                const empty = document.querySelector('#po-empty');
                return document.querySelector('#po-list .po-card') !== null
                    || (empty !== null && !empty.hidden);
            }""",
            timeout=TIMEOUT,
        )
    page.wait_for_load_state("networkidle", timeout=TIMEOUT)
    wait_layout(page)


def api_response(page, path, method="POST"):
    """기존 화면의 텍스트가 남아 있어도 새 요청 완료를 구분한다."""
    return page.expect_response(
        lambda response: (
            response.url.split("?", 1)[0] == BASE + path
            and response.request.method == method
        ),
        timeout=TIMEOUT,
    )


def finish_response(event):
    response = event.value
    response.finished()
    if not response.ok:
        raise AssertionError(f"API 응답 상태 {response.status}")
    return response


def phase_a(page):
    print("\n[A] 빈 상태와 샘플 데이터 로드", flush=True)
    page.goto(BASE, wait_until="networkidle")
    check("A01 빈 상태 표시", is_visible(page, "#empty-state"))
    check("A02 데이터 화면 숨김", is_hidden(page, "#view"))

    page.locator("#btn-empty-load-sample").click()
    page.locator("#view:not([hidden])").wait_for(
        state="visible", timeout=15_000
    )
    check("A03 샘플 로드 후 빈 상태 숨김", is_hidden(page, "#empty-state"))

    wait_text(page, "#kpi-skus .kpi-value", "60")
    wait_min_count(page, "#overview-risk-tbody tr")
    wait_min_count(page, "#overview-alerts li")
    wait_count(page, "#overview-abc-bars .bar-row", 3)

    for index, kpi_id in enumerate(KPI_IDS, start=4):
        value = text_of(page, f"#{kpi_id} .kpi-value")
        check(
            f"A{index:02d} {kpi_id} 값 표시",
            value not in ("", "-"),
            f"표시값: {value!r}",
        )

    check("A10 등록 SKU 60개", "60" in text_of(page, "#kpi-skus .kpi-value"))
    check("A11 위험 SKU 표 표시", count_of(page, "#overview-risk-tbody tr") >= 1)
    check("A12 재고 경보 표시", count_of(page, "#overview-alerts li") >= 1)
    check("A13 ABC 분포 막대 3개", count_of(page, "#overview-abc-bars .bar-row") == 3)
    check("A14 기준일 표시", "기준일" in text_of(page, "#today-label"))
    assert_no_errors("A")


def phase_b(page, shots):
    print("\n[B] 데스크톱 탭 전환과 테마 저장", flush=True)
    check("B01 내비게이션 탭 7개", count_of(page, "#nav-tabs button[data-tab]") == 7)

    for tab in TABS:
        click_tab(page, tab)
        wait_tab_data(page, tab)
        others = [other for other in TABS if other != tab]
        hidden = all(
            count_of(page, f"#tab-{other}[hidden]") == 1
            and is_hidden(page, f"#tab-{other}")
            for other in others
        )
        active = page.locator(f'#nav-tabs button[data-tab="{tab}"]')
        check(
            f"B {tab} 패널만 활성화",
            is_visible(page, f"#tab-{tab}")
            and hidden
            and active.get_attribute("aria-selected") == "true",
        )
        check(f"B {tab} 1440px 가로 넘침 없음", no_overflow(page, 1440), overflow_detail(page))

    click_tab(page, "overview")
    wait_tab_data(page, "overview")
    check("B02 기본 다크 테마", theme_of(page) == "dark")
    page.wait_for_function(
        "() => { const t = document.querySelector('#toast'); return !t || t.hidden; }",
        timeout=6000,
    )
    check("B03 라이트 모드 전환 문구", "라이트 모드" in text_of(page, "#theme-toggle"))
    page.screenshot(path=shots / "desktop-dark-1440.png", full_page=True)

    page.locator("#theme-toggle").click()
    wait_theme(page, "light")
    wait_layout(page)
    check(
        "B04 라이트 테마와 다크 전환 문구",
        theme_of(page) == "light" and "다크" in text_of(page, "#theme-toggle"),
    )
    page.screenshot(path=shots / "desktop-light-1440.png", full_page=True)

    page.locator("#theme-toggle").click()
    wait_theme(page, "dark")
    check(
        "B05 다크 테마 로컬 저장",
        page.evaluate("() => localStorage.getItem('stockpilot_theme')") == "dark",
    )
    page.reload(wait_until="networkidle")
    page.locator("#view:not([hidden])").wait_for(state="visible")
    check("B06 새로고침 후 다크 테마 유지", theme_of(page) == "dark")
    check("B07 새로고침 후 시드 유지", is_visible(page, "#view"))
    assert_no_errors("B")


def phase_c(page):
    print("\n[C] 수요예측과 상세 차트", flush=True)
    click_tab(page, "forecast")
    wait_count(page, "#forecast-tbody tr", 60)
    check("C01 수요예측 자동 로드 60행", count_of(page, "#forecast-tbody tr") == 60)
    check("C02 예측 요약 칩 표시", count_of(page, "#forecast-summary .chip") >= 2)

    row = page.locator("#forecast-tbody tr").first
    detail = row.locator(".btn-forecast-detail")
    if detail.count():
        detail.first.click()
    else:
        row.click()

    wait_min_count(page, "#forecast-chart > *", 5)
    title = text_of(page, "#forecast-detail-title")
    check(
        "C03 상세 예측 SVG 차트 렌더링",
        is_visible(page, "svg#forecast-chart") and count_of(page, "#forecast-chart > *") >= 5,
    )
    check("C04 선택 상품 상세 제목", bool(title) and title != "SKU를 선택하세요", title)
    check("C05 예측 방식 상세 설명", "방식" in text_of(page, "#forecast-detail-meta"))

    page.locator("#select-horizon").select_option("30")
    page.locator("#select-method").select_option("ses")
    with api_response(page, "/api/forecast/run") as event:
        page.locator("#btn-run-forecast").click()
    response = finish_response(event)
    params = response.json()["params"]
    wait_text(page, "#forecast-summary", "SES")
    page.wait_for_load_state("networkidle")
    wait_count(page, "#forecast-tbody tr", 60)
    check(
        "C06 30일 SES 예측 실행",
        params["horizon_days"] == 30 and params["method"].lower() == "ses"
        and "SES" in text_of(page, "#forecast-summary"),
    )
    check("C07 예측 재실행 후 60행 유지", count_of(page, "#forecast-tbody tr") == 60)
    href = page.locator("#btn-export-forecast").get_attribute("href") or ""
    check("C08 예측 CSV 링크", "/api/export/forecast.csv" in href)
    assert_no_errors("C")


def phase_d(page):
    print("\n[D] 발주 최적화와 경보 확인", flush=True)
    click_tab(page, "optimize")
    wait_count(page, "#optimize-tbody tr", 60)
    check("D01 최적화 자동 로드 60행", count_of(page, "#optimize-tbody tr") == 60)

    defaults = {
        "input-service-level": 0.95,
        "input-review-period": 7,
        "input-horizon-days": 14,
        "input-target-days": 60,
        "input-holding-rate": 0.20,
        "input-order-cost": 50000,
    }
    values = {key: page.locator(f"#{key}").input_value() for key in defaults}
    check(
        "D02 최적화 입력 기본값 6개",
        values["input-service-level"] == "0.95"
        and all(value and float(value) == defaults[key] for key, value in values.items()),
        values,
    )

    page.locator("#input-service-level").fill("0.98")
    with api_response(page, "/api/optimize/run") as event:
        page.locator("#btn-run-optimize").click()
    result = finish_response(event).json()
    wait_text(page, "#optimize-summary", "CRITICAL")
    page.wait_for_load_state("networkidle")
    wait_count(page, "#optimize-tbody tr", 60)
    check(
        "D03 서비스 수준 변경 및 최적화 실행",
        result["params"]["service_level"] == 0.98
        and result["alerts_saved"] > 0
        and "CRITICAL" in text_of(page, "#optimize-summary"),
    )
    check("D04 최적화 결과 60행", count_of(page, "#optimize-tbody tr") == 60)

    page.locator("#filter-risk").select_option("CRITICAL")
    page.wait_for_function(
        """() => {
            const rows = [...document.querySelectorAll('#optimize-tbody tr')]
                .filter(row => row.getClientRects().length > 0);
            return rows.length > 0 && rows.every(row => row.textContent.includes('CRITICAL'));
        }""",
        timeout=TIMEOUT,
    )
    rows = page.locator("#optimize-tbody tr:visible").all_text_contents()
    check(
        "D05 CRITICAL 필터 결과",
        len(rows) >= 1 and all("CRITICAL" in row for row in rows),
        f"표시 행 {len(rows)}개",
    )
    page.locator("#filter-risk").select_option("ALL")
    page.locator("#optimize-tbody tr:visible").nth(59).wait_for(state="visible")
    check("D06 전체 필터 복원", count_of(page, "#optimize-tbody tr:visible") == 60)

    wait_min_count(page, "#alert-list li")
    check("D07 저장된 경보 목록 표시", count_of(page, "#alert-list li") >= 1)
    button = page.locator("#alert-list .btn-ack").first
    alert_id = button.get_attribute("data-alert-id")
    if not alert_id or not alert_id.isdigit():
        raise AssertionError("경보 확인 버튼의 식별자가 없습니다.")

    with api_response(page, f"/api/alerts/{alert_id}/ack") as event:
        button.click()
    finish_response(event)
    page.wait_for_timeout(1_500)
    # 확인 처리 후 정렬 순서가 달라져도 같은 경보를 추적한다.
    item = page.locator(f'#alert-list .alert-item[data-alert-id="{alert_id}"]')
    acknowledged = item.count() == 1 and (
        "is-acked" in (item.get_attribute("class") or "").split()
        or item.locator("button").filter(has_text="확인됨").count() > 0
    )
    check("D08 선택 경보 확인 처리 반영", acknowledged)

    with api_response(page, "/api/purchase-orders/generate") as event:
        page.locator("#btn-generate-po").click()
    generated = finish_response(event).json()
    wait_text(page, "#toast", "발주서")
    check(
        "D09 발주서 초안 생성 및 토스트 표시",
        generated["created"] >= 1 and "발주서" in text_of(page, "#toast"),
        f"생성 {generated['created']}건",
    )
    assert_no_errors("D")


def phase_e(page):
    print("\n[E] ABC·XYZ 분류와 매트릭스", flush=True)
    click_tab(page, "abcxyz")
    wait_count(page, "#abc-matrix .matrix-cell", 9)
    wait_count(page, "#abcxyz-tbody tr", 60)
    check("E01 매트릭스 9개 셀", count_of(page, "#abc-matrix .matrix-cell") == 9)
    check(
        "E02 AX부터 CZ까지 셀 식별자 존재",
        all(count_of(page, f"#matrix-{a}{x}") == 1 for a in "ABC" for x in "XYZ"),
    )
    counts = page.locator("#abc-matrix .matrix-count").all_text_contents()
    check("E03 모든 매트릭스 수량이 숫자", len(counts) == 9 and all(v.strip().isdigit() for v in counts))
    check("E04 ABC·XYZ 분류표 60행", count_of(page, "#abcxyz-tbody tr") == 60)
    check("E05 분류 요약 칩 4개 이상", count_of(page, "#abcxyz-summary .chip") >= 4)
    total = page.evaluate(
        """() => [...document.querySelectorAll('#abc-matrix .matrix-count')]
            .reduce((sum, cell) => sum + Number(cell.textContent.trim()), 0)"""
    )
    check("E06 매트릭스 수량 합계 60개", total == 60, f"합계 {total}")
    assert_no_errors("E")


def phase_f(page):
    print("\n[F] 발주서 상세와 상태 전이 및 삭제", flush=True)
    click_tab(page, "po")
    selector = "#po-list .po-card"
    wait_min_count(page, selector)
    page.wait_for_load_state("networkidle")
    cards = page.locator(selector)
    check("F01 생성된 발주서 목록", cards.count() >= 1 and is_hidden(page, "#po-empty"))

    po_id = cards.first.get_attribute("data-po-id")
    if not po_id or not po_id.isdigit():
        raise AssertionError("발주서 카드 식별자가 없습니다.")
    card_selector = f'{selector}[data-po-id="{po_id}"]'
    card = page.locator(card_selector)
    number = (card.locator(".po-number").text_content() or "").strip()
    check("F02 발주번호 형식", number.startswith("PO-"))
    check("F03 최초 발주 상태 초안", text_of(page, card_selector + " .po-status") == "초안")

    card.locator(".btn-po-view").click()
    page.locator("#po-detail:not([hidden])").wait_for(state="visible")
    wait_min_count(page, "#po-detail-items tr")
    check("F04 발주서 상세와 번호 표시", is_visible(page, "#po-detail") and number in text_of(page, "#po-detail-title"))
    check("F05 발주서 품목 표시", count_of(page, "#po-detail-items tr") >= 1)
    check("F06 발주서 합계 표시", "합계" in text_of(page, "#po-detail-total"))

    for extension in ("html", "xlsx", "csv"):
        href = card.locator(f".btn-po-{extension}").get_attribute("href") or ""
        check(f"F 발주서 {extension.upper()} 링크", f"/export.{extension}" in href)

    transitions = [
        ("issue", "발행"),
        ("confirm", "확정"),
        ("receive", "입고완료"),
    ]
    for action, label in transitions:
        with api_response(page, f"/api/purchase-orders/{po_id}", "PATCH") as event:
            card.locator(f".btn-po-{action}").click()
        finish_response(event)
        wait_text(page, card_selector + " .po-status", label)
        check(f"F 발주 상태 {label}", text_of(page, card_selector + " .po-status") == label)

    check("F07 입고완료 후 취소 버튼 없음", card.locator(".btn-po-cancel").count() == 0)
    before = cards.count()
    check("F08 삭제할 두 번째 초안 존재", before >= 2, f"발주서 {before}건")
    if before >= 2:
        draft = cards.nth(1)
        draft_id = draft.get_attribute("data-po-id")
        check("F09 두 번째 발주서 초안 상태", draft.locator(".po-status").inner_text().strip() == "초안")
        draft.locator(".btn-po-delete").click()
        page.locator("#confirm-modal:not([hidden])").wait_for(state="visible")
        check("F10 발주서 삭제 확인창 표시", is_visible(page, "#confirm-modal"))
        with api_response(page, f"/api/purchase-orders/{draft_id}", "DELETE") as event:
            confirm_ok(page)
        finish_response(event)
        wait_count(page, selector, before - 1)
        check("F11 삭제 후 카드 1개 감소", cards.count() == before - 1)

    remaining = cards.count()
    with api_response(page, "/api/purchase-orders", "GET") as event:
        page.locator("#btn-refresh-po").click()
    refreshed = finish_response(event).json()
    page.wait_for_load_state("networkidle")
    check("F12 새로고침 후 발주서 수 유지", cards.count() == remaining == refreshed["total"])
    assert_no_errors("F")


def phase_g(page):
    print("\n[G] 판매 및 재고 CSV 업로드", flush=True)
    click_tab(page, "import")
    samples = [
        ("sales", "판매", sample_data.sample_sales_csv_bytes),
        ("inventory", "재고", sample_data.sample_inventory_csv_bytes),
    ]
    with tempfile.TemporaryDirectory() as directory:
        for kind, label, generate in samples:
            path = Path(directory) / f"{kind}.csv"
            path.write_bytes(generate())
            page.locator(f"#import-{kind}-file").set_input_files(path)
            with api_response(page, f"/api/import/{kind}") as event:
                page.locator(f"#btn-import-{kind}").click()
            result = finish_response(event).json()
            selector = f"#import-{kind}-result"
            wait_text(page, selector, "총")
            message = text_of(page, selector)
            check(
                f"G {label} CSV 업로드 결과 표시",
                "총" in message and result["total_rows"] > 0,
            )
            check(
                f"G {label} CSV 오류 0건",
                "오류 0" in message and not result["errors"],
                f"오류 {len(result['errors'])}건",
            )
            href = page.locator(f"#link-sample-{kind}").get_attribute("href")
            check(f"G {label} 샘플 다운로드 링크", href == f"/api/samples/{kind}.csv")

    check("G 업로드 안내 필수 헤더", "상품코드" in text_of(page, "#import-guide"))
    assert_no_errors("G")


def phase_h(page):
    print("\n[H] 감사 로그와 샘플 상태 확인", flush=True)
    click_tab(page, "audit")
    wait_min_count(page, "#audit-tbody tr")
    check("H01 감사 로그 표시", count_of(page, "#audit-tbody tr") >= 1)
    logs = text_of(page, "#audit-table")
    actions = ("optimize_run", "po_generate", "import_sales")
    check("H02 주요 작업의 감사 기록 존재", any(action in logs for action in actions))

    with api_response(page, "/api/audit", "GET") as event:
        page.locator("#btn-refresh-audit").click()
    finish_response(event)
    page.wait_for_load_state("networkidle")
    wait_min_count(page, "#audit-tbody tr")
    check("H03 새로고침 후 감사 로그 유지", count_of(page, "#audit-tbody tr") >= 1)

    # 독립 판매 샘플이 신규 SKU를 생성한 경우에만 모바일 검사 기준을 복원한다.
    # 감사 로그 검사가 모두 끝난 뒤 임시 DB에서 실제 초기화 화면을 사용한다.
    click_tab(page, "overview")
    wait_tab_data(page, "overview")
    sku_value = text_of(page, "#kpi-skus .kpi-value")
    sku_digits = "".join(char for char in sku_value if char.isdigit())
    if sku_digits and int(sku_digits) > 60:
        click_tab(page, "import")
        page.locator("#btn-reset-sample").click()
        with api_response(page, "/api/sample/reset") as event:
            confirm_ok(page)
        reset = finish_response(event).json()
        page.wait_for_load_state("networkidle")
        check("H04 업로드 후 샘플 60개 복원", reset["seeded"] and reset["skus"] == 60)

    assert_no_errors("H")


def phase_i(browser, shots):
    print("\n[I] 모바일 375×812 레이아웃", flush=True)
    context = browser.new_context(viewport={"width": 375, "height": 812})
    try:
        page = context.new_page()
        page.set_default_timeout(TIMEOUT)
        attach_listeners(page)
        page.goto(BASE, wait_until="networkidle")
        page.locator("#view:not([hidden])").wait_for(state="visible")
        check("I01 모바일에서 기존 데이터 표시", is_visible(page, "#view"))
        bounds = page.locator("#nav-tabs").bounding_box()
        check(
            "I02 모바일 내비게이션 폭 375px 이하",
            bounds is not None and bounds["width"] <= 375,
            f"폭 {bounds['width']}px" if bounds else "내비게이션 없음",
        )

        for tab in TABS:
            click_tab(page, tab)
            wait_tab_data(page, tab)
            check(
                f"I {tab} 375px 가로 넘침 없음",
                no_overflow(page, 375),
                overflow_detail(page),
            )

        click_tab(page, "overview")
        wait_tab_data(page, "overview")
        value = text_of(page, "#kpi-skus .kpi-value")
        check("I03 모바일 등록 SKU 60개 이상", int(re.sub(r"[^0-9]", "", value) or 0) >= 60, value)
        check("I04 새 컨텍스트 기본 다크 테마", theme_of(page) == "dark")
        page.screenshot(path=shots / "mobile-dark-375.png", full_page=True)
    finally:
        context.close()
    assert_no_errors("I")


def phase_j():
    print("\n[J] 최종 검사 결과", flush=True)
    assert_no_errors("J")
    total = len(RESULTS)
    passed = sum(1 for _, success, _ in RESULTS if success)
    print(
        f"E2E: {passed}/{total} PASS | console_errors={len(CONSOLE_ERRORS)}"
        f" | page_errors={len(PAGE_ERRORS)} | external_requests={len(EXTERNAL_REQUESTS)}",
        flush=True,
    )
    failures = [(name, detail) for name, success, detail in RESULTS if not success]
    if failures:
        print("\n실패 목록:", flush=True)
        for name, detail in failures:
            suffix = f" | {detail}" if detail else ""
            print(f"- {name}{suffix}", flush=True)
        sys.exit(1)


def main():
    global BASE
    RESULTS.clear()
    CONSOLE_ERRORS.clear()
    PAGE_ERRORS.clear()
    EXTERNAL_REQUESTS.clear()

    shots = PROJECT_ROOT / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    tmp = tempfile.TemporaryDirectory()
    srv = None
    thread = None
    phase = "초기화"
    try:
        db_path = str(Path(tmp.name) / "stockpilot.db")
        srv = server.make_server("127.0.0.1", 0, db_path)
        port = srv.server_address[1]
        BASE = f"http://127.0.0.1:{port}"
        thread = threading.Thread(target=srv.serve_forever, daemon=True)
        thread.start()

        with sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox"])
            try:
                context = browser.new_context(viewport={"width": 1440, "height": 900})
                try:
                    page = context.new_page()
                    page.set_default_timeout(TIMEOUT)
                    attach_listeners(page)
                    phases = [
                        ("A", phase_a, (page,)),
                        ("B", phase_b, (page, shots)),
                        ("C", phase_c, (page,)),
                        ("D", phase_d, (page,)),
                        ("E", phase_e, (page,)),
                        ("F", phase_f, (page,)),
                        ("G", phase_g, (page,)),
                        ("H", phase_h, (page,)),
                    ]
                    for phase, execute, args in phases:
                        execute(*args)
                finally:
                    context.close()

                phase = "I"
                phase_i(browser, shots)
            finally:
                browser.close()
    except Exception as error:
        # 예외 원문에 포함될 수 있는 로컬 경로와 입력 데이터는 출력하지 않는다.
        detail = type(error).__name__
        if isinstance(error, AssertionError):
            detail = f"{detail}: {error}"
        check(f"{phase} 단계 실행 중단", False, detail)
    finally:
        try:
            if srv is not None:
                try:
                    if thread is not None and thread.is_alive():
                        srv.shutdown()
                        thread.join(timeout=5)
                finally:
                    srv.server_close()
        finally:
            tmp.cleanup()

    phase_j()


if __name__ == "__main__":
    main()
