from __future__ import annotations

# 플레이북 템플릿, 자동 매칭, 실행 상태 전이를 제공한다.
from datetime import date

try:
    from . import db, signals
except ImportError:  # 패키지 밖에서 직접 실행하는 경우
    import db, signals


DEFAULT_PLAYBOOKS = [
    {
        "code": "PB-USAGE-DROP",
        "name": "사용 급감 회복 플레이북",
        "category": "usage",
        "trigger_signal": "USAGE_DROP",
        "description": "사용량이 급감한 계정의 원인을 확인하고 핵심 사용 흐름을 회복하는 플레이북이다. 중단된 기능과 담당자 변경 여부를 먼저 점검한다.",
        "steps": [
            "48시간 내 계정 담당자에게 회복 통화 일정 요청",
            "최근 14일 사용 로그와 중단 기능 확인",
            "담당자·챔피언 변경 여부와 내부 공지 상태 확인",
            "핵심 워크플로 1개를 다시 실행할 수 있도록 온보딩 자료와 지원 담당 안내",
            "7일 뒤 사용 세션과 활성 좌석 회복 여부 재확인",
        ],
        "owner_role": "CSM",
        "sla_days": 3,
        "priority": "urgent",
    },
    {
        "code": "PB-PAYMENT-FAIL",
        "name": "결제 실패 대응 플레이북",
        "category": "billing",
        "trigger_signal": "PAYMENT_FAILED",
        "description": "결제 실패와 연체 송장을 확인해 서비스 중단 전에 결제 수단을 복구하는 플레이북이다. 미납 금액과 실패 사유를 정확히 안내한다.",
        "steps": [
            "24시간 내 결제 담당자에게 실패 사유와 미납 금액 안내",
            "최근 60일 실패 송장과 연체 송장 내역 확인",
            "결제 수단 교체 또는 재시도 일정 확정",
            "서비스 제한 예정일과 해제 조건을 서면으로 안내",
            "결제 성공 여부와 다음 청구 일정 재확인",
        ],
        "owner_role": "Finance",
        "sla_days": 2,
        "priority": "urgent",
    },
    {
        "code": "PB-CHAMPION-LEFT",
        "name": "챔피언 재발굴 플레이북",
        "category": "relationship",
        "trigger_signal": "CHAMPION_LEFT",
        "description": "챔피언 이탈 후 새 내부 추진자를 찾고 계정 관계를 다시 연결하는 플레이북이다. 기존 사용자와 의사결정자를 분리해 접촉한다.",
        "steps": [
            "5일 내 활성 사용자와 관리자 명단 확인",
            "새 챔피언 후보 2명에게 제품 가치 리뷰 일정 제안",
            "기존 챔피언이 맡던 워크플로와 인수인계 상태 확인",
            "관리자 대상 사용 현황과 갱신 일정 공유",
            "새 챔피언 지정 여부와 다음 미팅 일정 기록",
        ],
        "owner_role": "CSM",
        "sla_days": 5,
        "priority": "high",
    },
    {
        "code": "PB-ONBOARD-STALL",
        "name": "온보딩 재시작 플레이북",
        "category": "onboarding",
        "trigger_signal": "ONBOARDING_STALL",
        "description": "지연된 온보딩 마일스톤을 다시 시작해 첫 가치 도달까지 안내하는 플레이북이다. 막힌 단계의 담당자와 완료 기한을 확정한다.",
        "steps": [
            "지연된 마일스톤과 미완료 사유 확인",
            "계정 담당자와 30분 재시작 미팅 일정 확정",
            "데이터 연동과 워크스페이스 설정 상태 점검",
            "다음 마일스톤 담당자와 완료 기한 지정",
            "7일 뒤 완료율과 첫 워크플로 실행 여부 재확인",
        ],
        "owner_role": "CSM",
        "sla_days": 7,
        "priority": "high",
    },
    {
        "code": "PB-SEAT-CONTRACT",
        "name": "좌석 축소 방어 플레이북",
        "category": "usage",
        "trigger_signal": "SEAT_CONTRACTION",
        "description": "활성 좌석 활용률이 낮은 계정의 미사용 원인을 확인하고 좌석 축소 위험을 줄이는 플레이북이다. 부서별 사용 편차를 점검한다.",
        "steps": [
            "활성 좌석과 라이선스 좌석 차이 확인",
            "미사용 부서와 초대 미수락 사용자 명단 점검",
            "담당자에게 부서별 활용 현황과 개선 방안 공유",
            "핵심 사용 사례 교육 세션 일정 제안",
            "14일 뒤 활성 좌석과 활용률 변화 재확인",
        ],
        "owner_role": "CSM",
        "sla_days": 7,
        "priority": "medium",
    },
    {
        "code": "PB-TICKET-SPIKE",
        "name": "지원 이슈 긴급 점검 플레이북",
        "category": "support",
        "trigger_signal": "TICKET_SPIKE",
        "description": "지원 티켓이 급증한 계정의 긴급 이슈를 우선 처리하고 반복 원인을 제거하는 플레이북이다. 미해결 urgent 티켓부터 확인한다.",
        "steps": [
            "24시간 내 urgent·high 티켓 담당자와 상태 확인",
            "최근 14일 티켓 유형과 반복 발생 원인 분류",
            "계정 담당자에게 처리 계획과 예상 완료일 안내",
            "제품 결함이면 내부 담당자에게 재현 정보 전달",
            "3일 뒤 미해결 티켓 수와 고객 확인 여부 점검",
        ],
        "owner_role": "Support",
        "sla_days": 3,
        "priority": "high",
    },
    {
        "code": "PB-RENEWAL-RISK",
        "name": "갱신 준비 플레이북",
        "category": "renewal",
        "trigger_signal": "RENEWAL_APPROACHING",
        "description": "갱신이 임박했지만 헬스스코어가 낮은 계정의 갱신 조건과 위험 요인을 정리하는 플레이북이다. 사용 가치와 결제 일정을 함께 확인한다.",
        "steps": [
            "갱신일, 계약 조건, 결제 담당자 확인",
            "최근 사용 성과와 미해결 이슈를 가치 리뷰 자료로 정리",
            "담당자와 갱신 조건 및 좌석 수 협의 일정 확정",
            "결제 실패와 연체 송장이 있으면 먼저 해소",
            "갱신 확정 여부와 다음 계약 시작일 기록",
        ],
        "owner_role": "CSM",
        "sla_days": 14,
        "priority": "medium",
    },
    {
        "code": "PB-LOW-ENGAGE",
        "name": "활성화 캠페인 플레이북",
        "category": "usage",
        "trigger_signal": "LOW_ENGAGEMENT",
        "description": "최근 30일 활성일이 적은 계정을 다시 활성화하는 플레이북이다. 마지막 사용일과 중단 이유를 확인해 맞춤 안내를 보낸다.",
        "steps": [
            "최근 30일 활성일과 마지막 사용일 확인",
            "계정 담당자에게 중단 이유 확인 메시지 발송",
            "핵심 기능 1개의 재시작 가이드와 교육 일정 안내",
            "챔피언과 활성 사용자에게 사용 사례 공유",
            "14일 뒤 활성일과 세션 수 회복 여부 재확인",
        ],
        "owner_role": "CSM",
        "sla_days": 10,
        "priority": "medium",
    },
    {
        "code": "PB-CSAT-LOW",
        "name": "만족도 회복 플레이북",
        "category": "support",
        "trigger_signal": "CSAT_LOW",
        "description": "낮은 CSAT의 원인을 확인하고 후속 조치로 신뢰를 회복하는 플레이북이다. 낮은 평가 티켓의 처리 과정을 먼저 점검한다.",
        "steps": [
            "최근 90일 낮은 CSAT 티켓과 평가 사유 확인",
            "담당 지원 담당자와 처리 과정 및 지연 여부 점검",
            "계정 담당자에게 사과와 후속 조치 일정 안내",
            "반복 이슈가 있으면 제품·지원 개선 항목으로 등록",
            "다음 티켓 종료 후 CSAT 변화 재확인",
        ],
        "owner_role": "Support",
        "sla_days": 7,
        "priority": "low",
    },
]

TRANSITIONS = {
    "open": ["in_progress", "dismissed"],
    "in_progress": ["waiting", "done", "dismissed"],
    "waiting": ["in_progress", "done", "dismissed"],
    "done": [],
    "dismissed": [],
}
RUN_STATUSES = ["open", "in_progress", "waiting", "done", "dismissed"]
STATUS_LABELS = {
    "open": "대기",
    "in_progress": "진행 중",
    "waiting": "보류",
    "done": "완료",
    "dismissed": "해제",
}
AUTO_ASSIGN_SEVERITIES = ("CRITICAL", "HIGH", "MEDIUM")


def seed_playbooks(conn) -> int:
    """누락된 기본 플레이북 템플릿을 삽입하고 삽입 개수를 반환한다."""
    n = db.ensure_default_playbooks(conn, DEFAULT_PLAYBOOKS)
    conn.commit()
    return n


def list_playbooks(conn, active_only: bool = False) -> list[dict]:
    """플레이북 목록에 시그널 표시명을 붙여 반환한다."""
    items = db.list_playbooks(conn, active_only)
    for pb in items:
        pb["signal_label"] = signals.SIGNAL_CODES.get(
            pb["trigger_signal"], pb["trigger_signal"]
        )
    return items


def can_transition(from_status: str, to_status: str) -> bool:
    """현재 상태에서 목표 상태로 전이할 수 있는지 반환한다."""
    if from_status == to_status:
        return False
    return to_status in TRANSITIONS.get(from_status, [])


def allowed_transitions(status: str) -> list[str]:
    """현재 상태에서 허용되는 다음 상태 목록을 반환한다."""
    return list(TRANSITIONS.get(status, []))


def auto_assign(conn, params=None, today=None, actor: str = "system") -> dict:
    """위험 시그널에 맞는 플레이북 실행을 자동 배정한다."""
    today = today or db.today_kst()
    seed_playbooks(conn)
    risk = signals.build_risk(conn, params, today)
    accounts = {a["id"]: a for a in db.list_accounts(conn)}
    targets = [s for s in risk["signals"] if s["severity"] in AUTO_ASSIGN_SEVERITIES]
    items: list[dict] = []
    skipped = 0
    unmatched = 0
    for s in targets:
        pb = db.get_playbook_by_signal(conn, s["signal_code"])
        if not pb:
            unmatched += 1
            continue
        if db.has_active_run(conn, s["account_id"], s["signal_code"]):
            skipped += 1
            continue
        acc = accounts.get(s["account_id"], {})
        assigned = (acc.get("csm_owner") or "").strip() or pb["owner_role"]
        due = db.add_days(today, int(pb["sla_days"] or 7))
        note = f"{s['title']}: {s['detail']}"[:300]
        run = db.create_run(
            conn,
            pb["id"],
            s["account_id"],
            s["signal_code"],
            assigned_to=assigned,
            due_date=due,
            note=note,
        )
        items.append(run)
    db.log_audit(
        conn,
        actor,
        "playbook_auto_assign",
        "playbook_run",
        "",
        f"created={len(items)}; skipped={skipped}; unmatched={unmatched}",
    )
    conn.commit()
    return {
        "created": len(items),
        "skipped": skipped,
        "unmatched": unmatched,
        "items": items,
        "today": today,
    }


def transition_run(
    conn,
    run_id: int,
    to_status: str,
    note: str = "",
    actor: str = "api",
    assigned_to: str | None = None,
) -> dict:
    """플레이북 실행 상태를 전이하고 활동·감사 기록을 남긴다."""
    if to_status not in RUN_STATUSES:
        raise ValueError("invalid_status")
    run = db.get_run(conn, run_id)
    if not run:
        raise KeyError("run_not_found")
    if not can_transition(run["status"], to_status):
        raise ValueError("invalid_transition")
    now = db.now_kst()
    fields = {"status": to_status, "updated_at": now}
    if to_status in ("done", "dismissed"):
        fields["completed_at"] = now
    if assigned_to is not None:
        fields["assigned_to"] = str(assigned_to).strip()
    db.update_run(conn, run_id, fields)
    db.add_run_activity(conn, run_id, run["status"], to_status, note or "", actor)
    db.log_audit(
        conn,
        actor,
        "run_transition",
        "playbook_run",
        run["run_code"],
        f"{run['status']}->{to_status}",
    )
    conn.commit()
    return {
        "item": db.get_run(conn, run_id),
        "activity": db.list_run_activity(conn, run_id),
    }


def update_run_fields(conn, run_id: int, fields: dict, actor: str = "api") -> dict:
    """상태 전이 없이 담당자·기한·메모만 갱신한다."""
    run = db.get_run(conn, run_id)
    if not run:
        raise KeyError("run_not_found")
    allowed = ("assigned_to", "due_date", "note")
    upd = {k: fields[k] for k in allowed if k in (fields or {})}
    if "due_date" in upd and upd["due_date"]:
        try:
            date.fromisoformat(str(upd["due_date"]))
        except ValueError:
            raise ValueError("invalid_date") from None
    if upd:
        db.update_run(conn, run_id, {**upd, "updated_at": db.now_kst()})
        db.log_audit(
            conn,
            actor,
            "run_update",
            "playbook_run",
            run["run_code"],
            "fields=" + ",".join(sorted(upd)),
        )
        conn.commit()
    return {"item": db.get_run(conn, run_id)}


def _with_run_flags(run: dict, today: str) -> dict:
    """실행 행에 기한 초과 여부와 시그널 표시명을 붙인다."""
    due_date = run.get("due_date") or ""
    run["is_overdue"] = bool(
        run.get("status") in ("open", "in_progress", "waiting")
        and due_date != ""
        and due_date < today
    )
    run["days_to_due"] = (
        (date.fromisoformat(due_date) - date.fromisoformat(today)).days
        if due_date
        else None
    )
    run["signal_label"] = signals.SIGNAL_CODES.get(
        run.get("signal_code", ""), run.get("signal_code", "")
    )
    return run


def runs_overview(conn, status=None, account_id=None, today=None) -> dict:
    """플레이북 실행 목록과 상태별 요약을 반환한다."""
    today = today or db.today_kst()
    runs = db.list_runs(conn, status, account_id)
    for run in runs:
        _with_run_flags(run, today)
    by_status = {s: 0 for s in RUN_STATUSES}
    by_playbook: dict[str, int] = {}
    overdue = 0
    for run in runs:
        if run.get("status") in by_status:
            by_status[run["status"]] += 1
        code = run.get("playbook_code") or ""
        if code:
            by_playbook[code] = by_playbook.get(code, 0) + 1
        if run.get("is_overdue"):
            overdue += 1
    done = by_status["done"]
    dismissed = by_status["dismissed"]
    denominator = done + dismissed
    summary = {
        "total": len(runs),
        "by_status": by_status,
        "open_total": by_status["open"] + by_status["in_progress"] + by_status["waiting"],
        "overdue": overdue,
        "completion_rate": round(100 * done / denominator, 1) if denominator else 0.0,
        "by_playbook": by_playbook,
    }
    return {
        "items": runs,
        "total": len(runs),
        "summary": summary,
        "today": today,
        "status_labels": STATUS_LABELS,
        "transitions": TRANSITIONS,
    }


def run_detail(conn, run_id: int, today=None) -> dict | None:
    """플레이북 실행 한 건과 활동 기록을 반환한다."""
    run = db.get_run(conn, run_id)
    if not run:
        return None
    today = today or db.today_kst()
    item = _with_run_flags(run, today)
    item["allowed_transitions"] = allowed_transitions(run["status"])
    return {"item": item, "activity": db.list_run_activity(conn, run_id)}
