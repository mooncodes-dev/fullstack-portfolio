"""SiteLedger 공정표·CPM 계산 모듈.

작업일 인덱스(0부터 시작)를 기준으로 forward/backward pass, float,
크리티컬 패스, 작업일 캘린더 변환을 수행하는 순수 함수 모음이다.
"""

from __future__ import annotations

from collections import defaultdict, deque
from datetime import date, timedelta
from typing import Any, Iterable, Optional

DEFAULT_WORK_WEEKDAYS = [1, 2, 3, 4, 5, 6]
DEP_TYPES = ("FS", "SS", "FF", "SF")
TASK_STATUSES = ("planned", "in_progress", "done")

_EPS = 1e-9


def _is_int(value: Any) -> bool:
    """bool을 제외한 정수인지 검사한다."""
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: Any) -> bool:
    """bool을 제외한 숫자인지 검사한다."""
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _normalize_weekdays(work_weekdays: Any) -> set[int]:
    """작업 요일 입력을 유효한 집합으로 정규화한다."""
    if work_weekdays is None:
        return set(DEFAULT_WORK_WEEKDAYS)
    try:
        result = {int(v) for v in work_weekdays if _is_int(v) and 1 <= v <= 7}
    except TypeError:
        return set(DEFAULT_WORK_WEEKDAYS)
    return result or set(DEFAULT_WORK_WEEKDAYS)


def _normalize_holidays(holidays: Any) -> set[str]:
    """공휴일 입력을 문자열 집합으로 정규화한다."""
    if holidays is None:
        return set()
    try:
        return {str(v) for v in holidays}
    except TypeError:
        return set()


def _parse_date(value: Any) -> Optional[date]:
    """YYYY-MM-DD 문자열을 date로 변환한다."""
    if isinstance(value, date):
        return value
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value.strip())
    except ValueError:
        return None


def is_workday(d: date, work_weekdays: set[int], holidays: set[str]) -> bool:
    """날짜가 작업일인지 반환한다. 요일은 1=월 … 7=일이다."""
    return d.isoweekday() in work_weekdays and d.isoformat() not in holidays


def offset_to_date(
    start_date: str | None,
    offset: int,
    work_weekdays: Any = None,
    holidays: Any = None,
) -> str | None:
    """작업일 오프셋을 실제 날짜로 변환한다.

    offset 0은 start_date 이후 첫 작업일이며, start_date 자체가
    작업일이면 그 날짜다. start_date가 None이거나 offset<0이면 None이다.
    """
    if start_date is None or not _is_int(offset) or offset < 0:
        return None
    current = _parse_date(start_date)
    if current is None:
        return None
    weekdays = _normalize_weekdays(work_weekdays)
    holiday_set = _normalize_holidays(holidays)

    while not is_workday(current, weekdays, holiday_set):
        current += timedelta(days=1)
    remaining = offset
    while remaining > 0:
        current += timedelta(days=1)
        if is_workday(current, weekdays, holiday_set):
            remaining -= 1
    return current.isoformat()


def date_offset_index(
    start_date: str,
    target_date: str,
    work_weekdays: Any = None,
    holidays: Any = None,
) -> int | None:
    """target_date의 작업일 인덱스를 반환한다.

    target_date가 start_date보다 이전이면 None이다. target_date가
    비작업일이면 다음 작업일의 인덱스를 반환한다.
    """
    start = _parse_date(start_date)
    target = _parse_date(target_date)
    if start is None or target is None or target < start:
        return None
    weekdays = _normalize_weekdays(work_weekdays)
    holiday_set = _normalize_holidays(holidays)

    current = start
    while not is_workday(current, weekdays, holiday_set):
        current += timedelta(days=1)
    if target < current:
        return 0

    index = 0
    while current < target:
        current += timedelta(days=1)
        if is_workday(current, weekdays, holiday_set):
            index += 1
    return index


def validate_task(task: dict) -> list[str]:
    """작업 dict를 검증하고 오류 메시지 목록을 반환한다."""
    errors: list[str] = []
    if not isinstance(task, dict):
        return ["작업은 dict여야 합니다."]

    code = task.get("code")
    if not isinstance(code, str) or not code.strip():
        errors.append("code는 비어 있지 않은 문자열이어야 합니다.")

    duration = task.get("duration_days")
    if not _is_int(duration) or not 1 <= duration <= 3650:
        errors.append("duration_days는 1~3650 사이의 정수여야 합니다.")

    progress = task.get("progress_pct", 0)
    if not _is_number(progress) or not 0 <= float(progress) <= 100:
        errors.append("progress_pct는 0~100 사이의 숫자여야 합니다.")

    status = task.get("status", "planned")
    if status not in TASK_STATUSES:
        errors.append(f"status는 {', '.join(TASK_STATUSES)} 중 하나여야 합니다.")

    crew_size = task.get("crew_size")
    if crew_size is not None and (not _is_int(crew_size) or crew_size < 0):
        errors.append("crew_size는 0 이상의 정수여야 합니다.")

    return errors


def validate_dep(dep: dict, task_codes: set[str]) -> list[str]:
    """의존성 dict를 검증하고 오류 메시지 목록을 반환한다."""
    errors: list[str] = []
    if not isinstance(dep, dict):
        return ["의존성은 dict여야 합니다."]

    pred = dep.get("pred_code")
    succ = dep.get("succ_code")

    if not isinstance(pred, str) or not pred.strip():
        errors.append("pred_code는 비어 있지 않은 문자열이어야 합니다.")
    elif pred not in task_codes:
        errors.append(f"존재하지 않는 선행 작업 코드입니다: {pred}")

    if not isinstance(succ, str) or not succ.strip():
        errors.append("succ_code는 비어 있지 않은 문자열이어야 합니다.")
    elif succ not in task_codes:
        errors.append(f"존재하지 않는 후행 작업 코드입니다: {succ}")

    if isinstance(pred, str) and pred and pred == succ:
        errors.append("자기 참조 의존성은 허용되지 않습니다.")

    if dep.get("dep_type", "FS") not in DEP_TYPES:
        errors.append(f"dep_type은 {', '.join(DEP_TYPES)} 중 하나여야 합니다.")

    lag = dep.get("lag_days", 0)
    if not _is_int(lag) or not -30 <= lag <= 30:
        errors.append("lag_days는 -30~30 사이의 정수여야 합니다.")

    return errors


def timeline_unit(duration_days: int) -> str:
    """프로젝트 기간에 권장되는 간트 타임라인 단위를 반환한다."""
    if duration_days <= 62:
        return "day"
    if duration_days <= 180:
        return "week"
    return "4week"


def rollup_progress(tasks: list[dict]) -> dict:
    """상태별 개수와 단순·기간 가중 평균 진행률을 계산한다."""
    counts = {status: 0 for status in TASK_STATUSES}
    progress_values: list[float] = []
    weighted_sum = 0.0
    duration_sum = 0

    for task in tasks or []:
        if not isinstance(task, dict):
            continue
        status = task.get("status", "planned")
        if status in counts:
            counts[status] += 1
        progress = task.get("progress_pct", 0)
        progress = float(progress) if _is_number(progress) else 0.0
        progress_values.append(progress)
        duration = task.get("duration_days")
        if _is_int(duration) and duration > 0:
            weighted_sum += progress * duration
            duration_sum += duration

    avg = sum(progress_values) / len(progress_values) if progress_values else 0.0
    weighted = weighted_sum / duration_sum if duration_sum else 0.0
    return {
        "planned": counts["planned"],
        "in_progress": counts["in_progress"],
        "done": counts["done"],
        "avg_progress": round(float(avg), 1),
        "weighted_progress": round(float(weighted), 1),
    }


def _find_path(
    start: str,
    goal: str,
    outgoing: dict[str, list[str]],
) -> Optional[list[str]]:
    """채택된 간선만으로 start에서 goal까지의 결정적 경로를 찾는다."""
    if start == goal:
        return [start]
    queue: deque[str] = deque([start])
    parent: dict[str, Optional[str]] = {start: None}
    while queue:
        current = queue.popleft()
        for nxt in sorted(outgoing.get(current, [])):
            if nxt in parent:
                continue
            parent[nxt] = current
            if nxt == goal:
                path = [nxt]
                while parent[path[-1]] is not None:
                    path.append(parent[path[-1]])  # type: ignore[arg-type]
                return list(reversed(path))
            queue.append(nxt)
    return None


def _topological_order(
    codes: Iterable[str],
    incoming: dict[str, list[dict]],
    outgoing_deps: dict[str, list[dict]],
) -> list[str]:
    """동률 시 code 사전순인 Kahn 위상정렬 순서를 반환한다."""
    indegree = {code: len(incoming.get(code, [])) for code in codes}
    ready = sorted(code for code, degree in indegree.items() if degree == 0)
    order: list[str] = []
    while ready:
        code = ready.pop(0)
        order.append(code)
        for dep in outgoing_deps.get(code, []):
            succ = dep["succ_code"]
            indegree[succ] -= 1
            if indegree[succ] == 0:
                ready.append(succ)
        ready.sort()
    # 순환 간선은 사전에 제거되므로 normally 모든 코드가 포함된다.
    if len(order) < len(indegree):
        order.extend(sorted(set(indegree) - set(order)))
    return order


def _slack(dep: dict, pred: dict, succ: dict) -> float:
    """의존성 제약의 slack을 계산한다."""
    lag = dep.get("lag_days", 0)
    dep_type = dep.get("dep_type", "FS")
    if dep_type == "FS":
        return float(succ["es"] - lag - pred["ef"])
    if dep_type == "SS":
        return float(succ["es"] - lag - pred["es"])
    if dep_type == "FF":
        return float(succ["ef"] - lag - pred["ef"])
    return float(succ["ef"] - lag - pred["es"])  # SF


def compute_schedule(
    tasks: list[dict],
    deps: list[dict],
    start_date: str | None = None,
    work_weekdays: Any = None,
    holidays: Any = None,
    deadline_offset: int | None = None,
) -> dict:
    """CPM 일정, float, 크리티컬 패스, 날짜와 경고를 계산한다."""
    warnings: list[dict[str, str]] = []

    # 1. 작업 검증·중복 제거 (첫 항목 채택, 입력 필드 보존)
    accepted_tasks: list[dict] = []
    task_by_code: dict[str, dict] = {}
    for raw in tasks or []:
        errors = validate_task(raw)
        code = raw.get("code") if isinstance(raw, dict) else None
        if errors:
            label = f"작업 {code}: " if code else "작업: "
            warnings.append(
                {"code": "invalid_task", "message": label + "; ".join(errors)}
            )
            continue
        if code in task_by_code:
            warnings.append(
                {
                    "code": "invalid_task",
                    "message": f"작업 {code}: 중복된 code이므로 첫 항목만 채택합니다.",
                }
            )
            continue
        task = dict(raw)
        task.setdefault("name", code)
        task.setdefault("trade", "")
        task.setdefault("progress_pct", 0)
        task.setdefault("status", "planned")
        task.setdefault("assignee", "")
        task.setdefault("crew_size", 0)
        task.setdefault("note", "")
        accepted_tasks.append(task)
        task_by_code[code] = task

        progress = float(task["progress_pct"])
        if (task["status"] == "done" and progress != 100) or (
            task["status"] == "planned" and progress != 0
        ):
            warnings.append(
                {
                    "code": "status_progress_mismatch",
                    "message": f"작업 {code}: status와 progress_pct가 일치하지 않습니다.",
                }
            )

    task_codes = set(task_by_code)

    # 2. 의존성 검증·중복·누락·순환 처리 (입력 순서대로 채택)
    accepted_deps: list[dict] = []
    seen_edges: set[tuple[str, str, str]] = set()
    adjacency: dict[str, list[str]] = defaultdict(list)
    has_cycle = False
    cycle_code_set: set[str] = set()

    for raw in deps or []:
        if not isinstance(raw, dict):
            warnings.append(
                {"code": "invalid_dep", "message": "의존성은 dict여야 합니다."}
            )
            continue
        pred, succ = raw.get("pred_code"), raw.get("succ_code")
        dep_type = raw.get("dep_type", "FS")

        missing = [
            c
            for c in (pred, succ)
            if isinstance(c, str) and c.strip() and c not in task_codes
        ]
        if missing:
            warnings.append(
                {
                    "code": "missing_task",
                    "message": "존재하지 않는 작업 코드를 참조하는 간선을 제외합니다: "
                    + ", ".join(sorted(set(missing))),
                }
            )
            continue

        errors = validate_dep(raw, task_codes)
        if errors:
            warnings.append(
                {
                    "code": "invalid_dep",
                    "message": f"간선 {pred}→{succ}: " + "; ".join(errors),
                }
            )
            continue

        edge_key = (pred, succ, dep_type)
        if edge_key in seen_edges:
            warnings.append(
                {
                    "code": "invalid_dep",
                    "message": f"중복 간선 {pred}→{succ} ({dep_type})을 무시합니다.",
                }
            )
            continue

        # pred→succ 추가 시 succ에서 pred로 돌아오는 경로가 있으면 순환이다.
        cycle_path = _find_path(succ, pred, adjacency)
        if cycle_path is not None:
            has_cycle = True
            cycle_code_set.update(cycle_path)
            cycle_text = " → ".join(cycle_path + [succ])
            warnings.append(
                {
                    "code": "cycle",
                    "message": f"순환 의존성: {cycle_text} (간선 {pred}→{succ} 무시)",
                }
            )
            continue

        dep = dict(raw)
        dep.setdefault("dep_type", "FS")
        dep.setdefault("lag_days", 0)
        accepted_deps.append(dep)
        seen_edges.add(edge_key)
        adjacency[pred].append(succ)

    incoming: dict[str, list[dict]] = defaultdict(list)
    outgoing: dict[str, list[dict]] = defaultdict(list)
    for dep in accepted_deps:
        incoming[dep["succ_code"]].append(dep)
        outgoing[dep["pred_code"]].append(dep)

    order = _topological_order(task_codes, incoming, outgoing)

    # 3. Forward pass
    for code in order:
        task = task_by_code[code]
        es = 0
        for dep in incoming.get(code, []):
            pred = task_by_code[dep["pred_code"]]
            lag = dep["lag_days"]
            if dep["dep_type"] == "FS":
                bound = pred["ef"] + lag
            elif dep["dep_type"] == "SS":
                bound = pred["es"] + lag
            elif dep["dep_type"] == "FF":
                bound = pred["ef"] + lag - task["duration_days"]
            else:  # SF
                bound = pred["es"] + lag - task["duration_days"]
            es = max(es, bound)
        task["es"] = int(es)
        task["ef"] = int(es + task["duration_days"])

    duration_days = max((t["ef"] for t in accepted_tasks), default=0)

    if deadline_offset is not None and duration_days > deadline_offset:
        warnings.append(
            {
                "code": "deadline_exceeded",
                "message": (
                    f"프로젝트 기간 {duration_days}일이 마감 {deadline_offset}일을 "
                    f"{duration_days - deadline_offset}일 초과합니다"
                ),
            }
        )

    # 4. Backward pass
    initial_lf = deadline_offset if deadline_offset is not None else duration_days
    for task in accepted_tasks:
        task["lf"] = int(initial_lf)
        task["ls"] = int(initial_lf - task["duration_days"])

    for code in reversed(order):
        task = task_by_code[code]
        lf = task["lf"]
        for dep in outgoing.get(code, []):
            succ = task_by_code[dep["succ_code"]]
            lag = dep["lag_days"]
            if dep["dep_type"] == "FS":
                bound = succ["ls"] - lag
            elif dep["dep_type"] == "SS":
                bound = succ["ls"] - lag + task["duration_days"]
            elif dep["dep_type"] == "FF":
                bound = succ["lf"] - lag
            else:  # SF
                bound = succ["lf"] - lag + task["duration_days"]
            lf = min(lf, bound)
        task["lf"] = int(lf)
        task["ls"] = int(lf - task["duration_days"])

    # 5. Float·크리티컬·날짜
    for task in accepted_tasks:
        total_float = float(task["ls"] - task["es"])
        task["total_float"] = round(total_float, 6)
        task["is_critical"] = total_float <= _EPS

        if outgoing.get(task["code"]):
            free_float = min(
                _slack(dep, task, task_by_code[dep["succ_code"]])
                for dep in outgoing[task["code"]]
            )
        else:
            free_float = float(duration_days - task["ef"])
        task["free_float"] = round(max(0.0, float(free_float)), 6)

        if total_float < -_EPS:
            warnings.append(
                {
                    "code": "negative_float",
                    "message": (
                        f"작업 {task['code']}: total float가 "
                        f"{round(total_float, 6)}일로 음수입니다."
                    ),
                }
            )

        task["start_date"] = offset_to_date(
            start_date, task["es"], work_weekdays, holidays
        )
        task["finish_date"] = offset_to_date(
            start_date, task["ef"] - 1, work_weekdays, holidays
        )
        task["late_start_date"] = offset_to_date(
            start_date, task["ls"], work_weekdays, holidays
        )
        task["late_finish_date"] = offset_to_date(
            start_date, task["lf"] - 1, work_weekdays, holidays
        )

    critical_tasks = sorted(
        task["code"] for task in accepted_tasks if task["is_critical"]
    )

    # 6. 결정적 크리티컬 패스 역추적
    critical_path: list[str] = []
    endpoints = sorted(
        task["code"]
        for task in accepted_tasks
        if task["is_critical"] and task["ef"] == duration_days
    )
    if endpoints:
        current = endpoints[0]
        reversed_path = [current]
        visited = {current}
        while True:
            candidates = []
            for dep in incoming.get(current, []):
                pred = task_by_code[dep["pred_code"]]
                if not pred["is_critical"]:
                    continue
                if abs(_slack(dep, pred, task_by_code[current])) <= _EPS:
                    candidates.append(pred["code"])
            candidates = sorted(c for c in candidates if c not in visited)
            if not candidates:
                break
            current = candidates[0]
            reversed_path.append(current)
            visited.add(current)
        critical_path = list(reversed(reversed_path))

    return {
        "tasks": accepted_tasks,
        "deps": accepted_deps,
        "critical_path": critical_path,
        "critical_tasks": critical_tasks,
        "duration_days": int(duration_days),
        "start_date": offset_to_date(start_date, 0, work_weekdays, holidays)
        if accepted_tasks
        else None,
        "finish_date": offset_to_date(
            start_date, duration_days - 1, work_weekdays, holidays
        )
        if duration_days > 0
        else None,
        "has_cycle": has_cycle,
        "cycle_codes": sorted(cycle_code_set),
        "warnings": warnings,
        "progress": rollup_progress(accepted_tasks),
        "timeline_unit": timeline_unit(duration_days),
        "deadline_offset": deadline_offset,
    }
