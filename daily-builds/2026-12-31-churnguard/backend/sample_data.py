from __future__ import annotations

import csv
import io
import random
from datetime import date, timedelta

try:
    from . import db, playbooks, signals
except ImportError:  # 패키지 밖에서 직접 실행할 때
    import db, playbooks, signals


# 가상 회사명 조합 재료
_NAME_PREFIXES = [
    "한들", "도담", "푸른", "가온", "다온", "라온", "새결", "온빛", "나린", "해솔",
    "별담", "모아", "이룸", "너울", "바른", "참좋은", "다올", "미르", "소담", "여울",
]
_NAME_SUFFIXES = ["물류", "커머스", "테크", "시스템즈"]
_INDUSTRIES = ["제조", "물류", "유통", "금융", "의료", "교육", "IT서비스", "건설"]
_CSM_OWNERS = ["김서연", "박도현", "이하린", "정우석", "최민지"]
_PLAN_MRR = {
    "Starter": (90_000, 290_000),
    "Growth": (290_000, 890_000),
    "Scale": (890_000, 2_400_000),
    "Enterprise": (2_400_000, 6_500_000),
}
_PLAN_SEATS = {
    "Starter": (3, 12),
    "Growth": (10, 30),
    "Scale": (25, 60),
    "Enterprise": (50, 120),
}
_MILESTONES = [
    ("M1_KICKOFF", "킥오프 콜", 3),
    ("M2_WORKSPACE", "워크스페이스 설정", 7),
    ("M3_DATA_IMPORT", "데이터 연동", 14),
    ("M4_FIRST_WORKFLOW", "첫 워크플로 실행", 21),
    ("M5_TEAM_INVITE", "팀원 초대", 30),
    ("M6_VALUE_REVIEW", "가치 리뷰", 45),
]
# 가상 사용자 이름 풀
_USER_NAMES = [
    "김하준", "이서아", "박지후", "최유나", "정도윤", "강민재", "조아인", "윤시우",
    "장예린", "임준혁", "한소율", "오태민", "서지안", "권현우", "황다은", "안재민",
    "송채원", "홍승현", "전유진", "고민석", "문서현", "배준호", "신아름", "노태양",
    "하은결", "유도현", "진서윤", "차민준", "표지민", "구하린", "남기현", "도예준",
    "류채민", "마준서", "방소희", "석우진", "엄지훈", "여다현", "옥민규", "우서진",
]
_TICKET_SUBJECTS = [
    "대시보드 로딩 지연", "SSO 로그인 오류", "요금제 변경 문의", "리포트 내보내기 오류",
    "알림 미수신", "권한 설정 요청", "API 응답 지연", "데이터 동기화 문의",
]
_TICKET_CATEGORIES = ["bug", "billing", "how_to", "outage", "feature_request"]


def _iso(d: date) -> str:
    return d.isoformat()


def _add_month(d: date) -> date:
    """같은 일(day)을 유지하며 한 달 뒤 날짜를 구한다."""
    year = d.year + (1 if d.month == 12 else 0)
    month = 1 if d.month == 12 else d.month + 1
    if month == 12:
        next_first = date(year + 1, 1, 1)
    else:
        next_first = date(year, month + 1, 1)
    last_day = (next_first - timedelta(days=1)).day
    return date(year, month, min(d.day, last_day))


def _signup_days_ago(index: int, rng: random.Random) -> int:
    """시나리오별 가입 경과일 조건을 만족하도록 분산한다."""
    if index in range(0, 3):
        return rng.randint(40, 90)
    if index in range(10, 16):
        return rng.randint(35, 80)
    if index in range(25, 28):
        return rng.randint(60, 200)
    if index in range(55, 63):
        return rng.randint(150, 365)
    if index in range(70, 80):
        return rng.randint(150, 365)
    if index in range(63, 70):
        return 5 + (index - 63) * 40 + rng.randint(0, 8)
    if index in range(3, 10) or index in range(16, 25) or index in range(28, 55):
        return 95 + ((index * 11) % 9) * 30 + rng.randint(0, 12)
    return rng.randint(0, 365)

def _seed_milestones(conn, index: int, account_id: int, signup: date,
                     today_d: date, rng: random.Random) -> None:
    stalled = index in range(0, 3) or index in range(10, 16)
    stall_done = rng.randint(1, 2) if stalled else 0
    for seq, (code, name, target_day) in enumerate(_MILESTONES, start=1):
        if stalled:
            completed = signup + timedelta(days=target_day + rng.randint(0, 5)) \
                if seq <= stall_done else None
        else:
            done = signup + timedelta(days=target_day + rng.randint(0, 5))
            completed = done if done <= today_d else None
            # 이탈 계정도 대부분 완료로 두되 마지막 단계는 일부 미완료 허용
            if index in range(70, 80) and seq == 6 and rng.random() < 0.4:
                completed = None
        db.upsert_milestone(conn, account_id, {
            "milestone_code": code,
            "milestone_name": name,
            "target_day": target_day,
            "sequence": seq,
            "completed_at": _iso(completed) if completed else "",
        })


def _seed_users(conn, index: int, account_id: int, plan: str, signup: date,
                today_d: date, churned_at: date | None,
                rng: random.Random) -> None:
    count = 3 + (2 if plan == "Enterprise" else 0) + rng.randint(0, 3)
    names = [_USER_NAMES[(index * 7 + i * 3) % len(_USER_NAMES)] for i in range(count)]
    if index in range(25, 28):
        champion_count = 0
    elif index in range(0, 3) or index in range(20, 25):
        champion_count = 1  # 이탈한 챔피언 1명을 명확히 만든다
    else:
        champion_count = rng.randint(1, 2)
    for i, name in enumerate(names):
        role = "owner" if i == 0 else ("admin" if i == 1 and rng.random() < 0.7 else "member")
        is_champion = 1 if i < champion_count else 0
        joined = min(today_d, signup + timedelta(days=rng.randint(0, 3)))
        left_at = ""
        if index in range(0, 3) and i == 0 and is_champion:
            left = today_d - timedelta(days=rng.randint(5, 40))
            if left <= joined:
                left = joined + timedelta(days=1)
            left_at = _iso(min(left, today_d))
        elif index in range(20, 25) and i == 0 and is_champion:
            left = today_d - timedelta(days=rng.randint(5, 55))
            if left <= joined:
                left = joined + timedelta(days=1)
            left_at = _iso(min(left, today_d))
        elif churned_at is not None and i >= count - 2 and rng.random() < 0.5:
            left_at = _iso(churned_at)
        db.create_user(conn, account_id, {
            "name": name,
            "role": role,
            "is_champion": is_champion,
            "joined_at": _iso(joined),
            "left_at": left_at,
        })


def _healthy_day(seats: int, day: date, signup: date, rng: random.Random,
                 force_active: bool = False):
    """정상 사용 하루치를 만든다. 주말은 세션을 10~30% 수준으로 낮춘다."""
    ramp = (day - signup).days < 14
    low, high = (0.30, 0.60) if ramp else (0.55, 0.95)
    active = max(1, int(seats * rng.uniform(low, high)))
    sessions = rng.randint(1, 30)
    if day.weekday() >= 5:
        sessions = max(0, int(sessions * rng.uniform(0.10, 0.30)))
        if sessions == 0 and not force_active:
            active = rng.randint(0, 1)
    if force_active:
        # 오늘은 healthy 계정에서 활성 좌석 비율이 정상으로 보이게 한다
        active = max(1, int(seats * rng.uniform(0.55, 0.95)))
        sessions = max(1, sessions)
    return active, sessions, rng.randint(1, 80) if sessions else 0, \
        rng.randint(0, 400) if sessions else 0


def _is_healthy_today(index: int) -> bool:
    """오늘 활성일로 강제할 healthy 계정인지 판정한다."""
    if index in range(0, 10) or index in range(16, 20):
        return False
    if index in range(28, 33) or index in range(47, 50):
        return False
    if index in range(55, 80):
        return False
    return True


def _seed_usage(conn, index: int, account_id: int, seats: int, signup: date,
                today_d: date, churned_at: date | None,
                rng: random.Random) -> None:
    # 가입일부터 오늘까지 전부 생성해 월별 코호트 가입 월 사용을 반영한다
    start = signup
    end = min(today_d, churned_at) if churned_at else today_d
    if index in range(55, 63):
        # 휴면: 20~70일 전부터 오늘까지 행 자체가 없다
        end = today_d - timedelta(days=rng.randint(20, 70))
    if start > end:
        return

    # 최근 30일 활성일을 시나리오별로 미리 결정한다
    low_active_days: set[date] = set()
    if index in range(0, 3):
        # 최근 14일은 0사용, 그 이전 16일 중 0~4일만 활성
        candidates = [today_d - timedelta(days=i) for i in range(14, 30)]
        low_active_days = set(rng.sample(candidates, rng.randint(0, 4)))
    elif index in range(8, 10) or index in range(16, 20):
        recent = [today_d - timedelta(days=i) for i in range(30)]
        low_active_days = set(rng.sample(recent, rng.randint(0, 5)))
    elif index in range(47, 50):
        recent = [today_d - timedelta(days=i) for i in range(30)]
        low_active_days = set(rng.sample(recent, rng.randint(2, 5)))

    # 사용 급감: 최근 14일 중 0사용일과 직전 14일 활성일을 결정한다
    drop_zero_days: set[date] = set()
    drop_prior_active: set[date] = set()
    if index in range(3, 8):
        recent14 = [today_d - timedelta(days=i) for i in range(14)]
        drop_zero_days = set(rng.sample(recent14, rng.randint(10, 14)))
        prior14 = [today_d - timedelta(days=i) for i in range(14, 28)]
        # 최근 30일 활성일이 8~16일이 되도록 직전 구간을 충분히 활성화
        drop_prior_active = set(rng.sample(prior14, rng.randint(10, 12)))
    seat_ratio = rng.uniform(0.10, 0.45) if index in range(28, 33) else None

    day = start
    while day <= end:
        age = (today_d - day).days  # 오늘로부터 며칠 전인지
        if churned_at is not None and (churned_at - day).days < 14:
            values = (0, 0, 0, 0)  # 이탈 직전 14일 무사용
        elif index in range(0, 3) and age < 30:
            if age < 14:
                values = (0, 0, 0, 0)  # 최근 14일 세션 합계 0
            elif day in low_active_days:
                values = _healthy_day(seats, day, signup, rng)
                if values[1] == 0:
                    values = (max(1, values[0]), rng.randint(1, 10),
                              rng.randint(1, 30), rng.randint(0, 150))
            else:
                values = (0, 0, 0, 0)
        elif index in range(3, 8) and age < 14:
            if day in drop_zero_days:
                values = (0, 0, 0, 0)
            else:
                values = (rng.randint(1, 2), rng.randint(1, 3),
                          rng.randint(0, 5), rng.randint(0, 20))
        elif index in range(3, 8) and age < 28:
            if day in drop_prior_active:
                # 급감 이전은 healthy 비율로 좌석 점수가 낮아지지 않게 한다
                values = _healthy_day(seats, day, signup, rng)
                if values[1] < 5:
                    values = (max(values[0], 2), rng.randint(5, 15),
                              rng.randint(5, 60), rng.randint(0, 300))
            else:
                values = (rng.randint(0, 1), rng.randint(0, 1), 0, 0)
        elif (index in range(8, 10) or index in range(16, 20)
              or index in range(47, 50)) and age < 30:
            if day in low_active_days:
                # 활성 좌석은 정상 비율로 두어 좌석 축소 시그널과 분리한다
                active = max(1, int(seats * rng.uniform(0.55, 0.85)))
                values = (active, rng.randint(1, 4),
                          rng.randint(1, 10), rng.randint(0, 30))
            else:
                values = (0, 0, 0, 0)
        elif seat_ratio is not None and age < 30:
            active = max(1, int(seats * seat_ratio))
            values = (active, rng.randint(8, 30),
                      rng.randint(1, 60), rng.randint(0, 300))
        elif index in range(55, 63) and day == end:
            # 마지막 사용일은 healthy 활성일로 남긴다
            values = _healthy_day(seats, day, signup, rng, force_active=True)
        else:
            # 정상 패턴: 최근 30일 활성일 약 18~28일이 되도록 비활성일 섞기
            if age < 30 and day != today_d and rng.random() < 0.25:
                values = (rng.randint(0, 1), rng.randint(0, 1), 0, 0)
            else:
                values = _healthy_day(
                    seats, day, signup, rng,
                    force_active=(day == today_d and _is_healthy_today(index)))
            # 급감·복합 계정 직전 14일은 세션 합 60 이상 보장
            if index in range(0, 8) and 14 <= age < 28 and values[1] < 5:
                values = (max(values[0], 2), rng.randint(5, 15),
                          rng.randint(5, 60), rng.randint(0, 300))
        db.upsert_usage_daily(conn, account_id, _iso(day), *values)
        day += timedelta(days=1)


def _seed_invoices(conn, index: int, account_id: int, mrr: int, signup: date,
                   today_d: date, churned_at: date | None,
                   rng: random.Random) -> None:
    dates = []
    current = signup
    limit = min(today_d, churned_at) if churned_at else today_d
    while current <= limit:
        dates.append(current)
        current = _add_month(current)
    if not dates:
        dates = [signup]
    # 결제 시나리오는 최근 송장 날짜를 오늘 기준으로 고정해 판정을 보장한다
    failed_date = None
    open_date = None
    if index in range(0, 3):
        failed_date = today_d - timedelta(days=rng.randint(15, 25))
        open_date = today_d - timedelta(days=rng.randint(1, 10))
    elif index in range(33, 38):
        failed_date = today_d - timedelta(days=rng.randint(30, 55))
        open_date = today_d - timedelta(days=rng.randint(1, 20))
    for pos, invoice_date in enumerate(dates):
        due = invoice_date + timedelta(days=14)
        status, paid_at, reason = "paid", due + timedelta(days=rng.randint(-2, 3)), ""
        if failed_date is not None and pos == len(dates) - 1 and len(dates) >= 2:
            invoice_date, due = open_date, open_date + timedelta(days=14)
            status, paid_at = "open", None
        elif failed_date is not None and pos == len(dates) - 2:
            invoice_date, due = failed_date, failed_date + timedelta(days=14)
            status, paid_at = "failed", None
            reason = rng.choice(["카드 한도 초과", "결제 수단 만료"])
        elif (index in range(33, 38) and pos == len(dates) - 3
              and rng.random() < 0.5):
            invoice_date = failed_date - timedelta(days=rng.randint(20, 30))
            due = invoice_date + timedelta(days=14)
            status, paid_at = "failed", None
            reason = rng.choice(["카드 한도 초과", "결제 수단 만료"])
        elif index in range(38, 40) and pos == len(dates) - 1:
            status, paid_at, due = "open", None, today_d - timedelta(days=10)
        elif churned_at is not None and pos == len(dates) - 1 and rng.random() < 0.3:
            status, paid_at, reason = "failed", None, "결제 수단 만료"
        if paid_at is not None and paid_at > today_d:
            paid_at = today_d
        db.create_invoice(conn, account_id, {
            "invoice_date": _iso(invoice_date),
            "due_date": _iso(due),
            "amount": mrr,
            "status": status,
            "paid_at": _iso(paid_at) if paid_at else "",
            "failure_reason": reason,
        })


def _seed_tickets(conn, index: int, account_id: int, signup: date,
                  today_d: date, rng: random.Random) -> None:
    def add(opened: date, priority: str, status: str, csat: int) -> None:
        closed = ""
        if status == "closed":
            closed = _iso(min(today_d, opened + timedelta(days=rng.randint(1, 5))))
        else:
            csat = 0
        db.create_ticket(conn, account_id, {
            "subject": rng.choice(_TICKET_SUBJECTS),
            "category": rng.choice(_TICKET_CATEGORIES),
            "priority": priority,
            "status": status,
            "opened_at": _iso(opened),
            "closed_at": closed,
            "csat": csat,
        })

    span = max(0, (today_d - signup).days)
    for _ in range(rng.randint(0, 4)):
        opened = signup + timedelta(days=rng.randint(0, span)) if span else signup
        status = "closed" if rng.random() < 0.7 else rng.choice(["open", "pending"])
        csat = rng.randint(3, 5) if rng.random() < 0.6 else 0
        add(opened, rng.choice(["low", "medium", "medium", "high"]), status, csat)
    if index in range(40, 44):  # 티켓 급증: urgent 1건 + high 2건
        for _ in range(2):
            add(today_d - timedelta(days=rng.randint(0, 12)), "high", "open", 0)
        add(today_d - timedelta(days=rng.randint(0, 12)), "urgent", "open", 0)
    if index in range(44, 47):  # 낮은 CSAT
        for _ in range(rng.randint(1, 2)):
            opened = today_d - timedelta(days=rng.randint(10, 80))
            add(max(signup, opened), rng.choice(["medium", "high"]),
                "closed", rng.randint(1, 2))


def seed_sample_data(conn, force=False, today=None, seed=20261231) -> dict:
    """결정론적 가상 샘플 80개 계정과 시나리오 데이터를 채운다."""
    today = today or db.today_kst()
    today_d = date.fromisoformat(today)
    if not force and db.count_rows(conn, "accounts") > 0:
        return {"seeded": False, "reason": "already_seeded"}
    if force:
        db.reset_all_data(conn)
    playbooks.seed_playbooks(conn)
    rng = random.Random(seed)

    names = [f"{p}{s}" for p in _NAME_PREFIXES for s in _NAME_SUFFIXES]
    rng.shuffle(names)
    segments = ["SMB"] * 32 + ["Mid-Market"] * 28 + ["Enterprise"] * 20
    rng.shuffle(segments)
    plans = ["Starter"] * 24 + ["Growth"] * 24 + ["Scale"] * 16 + ["Enterprise"] * 16
    rng.shuffle(plans)

    for index in range(80):
        plan = plans[index]
        low, high = _PLAN_MRR[plan]
        mrr = int(round(rng.randint(low, high) / 1000.0)) * 1000
        seat_low, seat_high = _PLAN_SEATS[plan]
        seats = rng.randint(seat_low, seat_high)
        signup = today_d - timedelta(days=_signup_days_ago(index, rng))
        renewal = signup + timedelta(days=365)
        if index in range(47, 55):  # 갱신 임박
            renewal = today_d + timedelta(days=rng.randint(5, 40))
        churned_at = None
        status = "active"
        if index in range(70, 80):
            status = "churned"
            churned_at = today_d - timedelta(days=rng.randint(15, 120))
            if churned_at <= signup:
                churned_at = signup + timedelta(days=10)
            if churned_at > today_d:
                churned_at = signup + timedelta(days=5)
        account = db.create_account(conn, {
            "account_code": f"ACC-{index + 1:04d}",
            "name": names[index],
            "industry": _INDUSTRIES[index % len(_INDUSTRIES)],
            "segment": segments[index],
            "plan": plan,
            "mrr": mrr,
            "seats_licensed": seats,
            "csm_owner": rng.choice(_CSM_OWNERS),
            "signup_date": _iso(signup),
            "contract_start_date": _iso(signup),
            "renewal_date": _iso(renewal),
            "status": status,
            "churned_at": _iso(churned_at) if churned_at else "",
        })
        account_id = account["id"]
        _seed_milestones(conn, index, account_id, signup, today_d, rng)
        _seed_users(conn, index, account_id, plan, signup, today_d, churned_at, rng)
        _seed_usage(conn, index, account_id, seats, signup, today_d, churned_at, rng)
        _seed_invoices(conn, index, account_id, mrr, signup, today_d, churned_at, rng)
        _seed_tickets(conn, index, account_id, signup, today_d, rng)

    counts = {k: db.count_rows(conn, k) for k in (
        "usage_daily", "invoices", "tickets", "account_users", "onboarding_milestones")}
    risk = signals.run_risk_analysis(conn, actor="sample")
    n_signals = risk.get("saved", len(risk.get("signals", [])))
    assigned = playbooks.auto_assign(conn, actor="sample")
    db.log_audit(conn, "sample", "sample_seed", "data", "",
                 f"accounts=80; signals={n_signals}; runs={assigned.get('created', 0)}")
    conn.commit()
    return {
        "seeded": True,
        "today": today,
        "accounts": 80,
        "usage_rows": counts["usage_daily"],
        "invoices": counts["invoices"],
        "tickets": counts["tickets"],
        "users": counts["account_users"],
        "milestones": counts["onboarding_milestones"],
        "signals": n_signals,
        "runs": assigned.get("created", 0),
    }


def _csv_bytes(headers: list[str], rows: list[list]) -> bytes:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(headers)
    writer.writerows(rows)
    return buffer.getvalue().rstrip("\n").encode("utf-8-sig")


def sample_accounts_csv_bytes() -> bytes:
    """가상 계정 3개 예시 CSV를 반환한다."""
    return _csv_bytes(
        ["계정코드", "고객명", "업종", "세그먼트", "플랜", "MRR", "라이선스좌석",
         "담당자", "가입일", "갱신일"],
        [
            ["ACC-9001", "가상에이컴퍼니", "제조", "SMB", "Starter", 190000, 8,
             "김서연", "2026-06-01", "2027-06-01"],
            ["ACC-9002", "가상비테크", "IT서비스", "Mid-Market", "Growth", 590000, 24,
             "박도현", "2026-03-15", "2027-03-15"],
            ["ACC-9003", "가상씨물류", "물류", "Enterprise", "Scale", 1500000, 45,
             "이하린", "2025-12-01", "2026-12-01"],
        ])


def sample_usage_csv_bytes() -> bytes:
    """가상 계정 2개의 3일 사용량 예시 CSV를 반환한다."""
    return _csv_bytes(
        ["계정코드", "사용일", "활성좌석", "세션", "핵심행동", "API호출"],
        [
            ["ACC-9001", "2026-12-01", 6, 14, 42, 120],
            ["ACC-9001", "2026-12-02", 7, 18, 55, 160],
            ["ACC-9001", "2026-12-03", 5, 11, 30, 90],
            ["ACC-9002", "2026-12-01", 20, 26, 70, 320],
            ["ACC-9002", "2026-12-02", 21, 29, 76, 350],
            ["ACC-9002", "2026-12-03", 19, 24, 64, 300],
        ])


def sample_invoices_csv_bytes() -> bytes:
    """가상 송장 3건 예시 CSV를 반환한다."""
    return _csv_bytes(
        ["계정코드", "청구번호", "청구일", "납기일", "금액", "상태", "결제일"],
        [
            ["ACC-9001", "INV-202612-0001", "2026-12-01", "2026-12-15", 190000,
             "paid", "2026-12-10"],
            ["ACC-9002", "INV-202612-0002", "2026-12-01", "2026-12-15", 590000,
             "open", ""],
            ["ACC-9003", "INV-202612-0003", "2026-12-01", "2026-12-15", 1500000,
             "paid", "2026-12-12"],
        ])
