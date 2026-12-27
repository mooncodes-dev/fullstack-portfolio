"""SiteLedger v1.0.0 로컬 HTTP 서버.

표준 라이브러리만으로 REST API와 frontend 정적 파일을 제공한다.
실행: python3 backend/server.py --host 127.0.0.1 --port 8795 --db siteledger.db
테스트에서는 make_server()로 서버를 만들어 별도 스레드에서 serve_forever() 한다.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import sys
import traceback
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlparse

try:
    from . import change_order, db, estimator, parsers, procurement, sample_data, scheduler
except ImportError:  # python3 backend/server.py 직접 실행 시
    import change_order  # type: ignore
    import db  # type: ignore
    import estimator  # type: ignore
    import parsers  # type: ignore
    import procurement  # type: ignore
    import sample_data  # type: ignore
    import scheduler  # type: ignore

VERSION = "1.0.0"
MAX_BODY = 5_000_000
LOOPBACK_HOSTS = {"127.0.0.1", "::1", "localhost"}
CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data:; font-src 'self'; connect-src 'self'; object-src 'none'; "
    "base-uri 'none'; frame-ancestors 'none'; form-action 'self'"
)
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


class ApiError(Exception):
    """HTTP 상태와 오류 코드를 함께 전달하는 예외."""

    def __init__(self, status: int, code: str, message: str, details: list[dict] | None = None):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message
        self.details = details or []


def _validation(message: str, field: str = "body") -> ApiError:
    """검증 오류 예외를 만든다."""
    return ApiError(400, "VALIDATION_ERROR", message, [{"field": field, "message": message}])


def _not_found(message: str = "찾을 수 없습니다") -> ApiError:
    """404 예외를 만든다."""
    return ApiError(404, "NOT_FOUND", message)


def _errors_to_api(errors: list[str]) -> ApiError:
    """모듈 검증 메시지 목록을 API 오류로 변환한다."""
    details = [{"field": "body", "message": str(e)} for e in errors]
    return ApiError(400, "VALIDATION_ERROR", "검증 실패", details)


def _require_project(conn: sqlite3.Connection, pid: int) -> dict:
    """프로젝트가 없으면 404를 던진다."""
    project = db.get_project(conn, pid)
    if not project:
        raise _not_found("프로젝트를 찾을 수 없습니다")
    return project


def _require_item(item: dict | None, label: str) -> dict:
    """단건 조회 결과가 없으면 404를 던진다."""
    if not item:
        raise _not_found(f"{label}을(를) 찾을 수 없습니다")
    return item


def _tier(exposure: float) -> str:
    """노출액 기준 리스크 등급을 반환한다."""
    if exposure < 3_000_000:
        return "LOW"
    if exposure < 10_000_000:
        return "MEDIUM"
    if exposure < 30_000_000:
        return "HIGH"
    return "CRITICAL"


def compute_kpi(conn: sqlite3.Connection, project: dict) -> dict:
    """프로젝트 KPI를 코어 모듈 계산 결과로 구성한다."""
    pid = project["id"]
    bom = db.list_bom(conn, pid)
    tasks, deps = db.list_tasks(conn, pid), db.list_deps(conn, pid)
    vos, risks = db.list_vos(conn, pid), db.list_risks(conn, pid)
    rollup = estimator.project_rollup(project, bom)
    vo_summary = change_order.summarize_vos(
        {**project, "baseline_supply": project.get("contract_amount", 0)}, vos
    )
    schedule = scheduler.compute_schedule(
        tasks, deps, start_date=project.get("start_date"),
        work_weekdays=project.get("work_weekdays"), holidays=project.get("holidays"),
    )
    summarized = [change_order.summarize_risk(r) for r in risks]
    active = [r for r in summarized if r.get("status") != "closed"]
    exposure = int(sum(r.get("exposure", 0) for r in active))
    contract = int(project.get("contract_amount") or 0)
    total = int(rollup.get("total_amount", rollup.get("total", 0)) or 0)
    delta = total - contract
    return {
        "bom_total": int(rollup.get("bom_total", rollup.get("direct_cost", 0)) or 0),
        "bom_item_count": len(bom),
        "overhead_cost": int(rollup.get("overhead_cost", 0) or 0),
        "profit_cost": int(rollup.get("profit_cost", 0) or 0),
        "contingency_cost": int(rollup.get("contingency_cost", 0) or 0),
        "supply_amount": int(rollup.get("supply_amount", rollup.get("subtotal", 0)) or 0),
        "vat": int(rollup.get("vat", rollup.get("vat_amount", 0)) or 0),
        "total_amount": total,
        "contract_amount": contract,
        "contract_delta": delta,
        "contract_delta_pct": round(delta / contract * 100, 2) if contract else 0.0,
        "approved_subtotal": int(vo_summary.get("approved_subtotal", 0) or 0),
        "pending_subtotal": int(vo_summary.get("pending_subtotal", 0) or 0),
        "revised_supply": int(vo_summary.get("revised_supply", 0) or 0),
        "revised_total": int(vo_summary.get("revised_total", 0) or 0),
        "delta_pct": vo_summary.get("delta_pct"),
        "vo_pending_count": sum(1 for v in vos if v.get("status") in ("submitted", "deferred")),
        "vo_alerts_count": sum(
            1 for a in vo_summary.get("alerts", []) if str(a.get("level", "")).lower() in ("warn", "high")
        ),
        "schedule_duration_days": int(schedule.get("duration_days", 0) or 0),
        "schedule_finish_date": schedule.get("finish_date"),
        "schedule_start_date": schedule.get("start_date"),
        "critical_count": len(schedule.get("critical_tasks") or schedule.get("critical_path") or []),
        "schedule_progress_pct": float((schedule.get("progress") or {}).get("weighted_progress", 0) or 0),
        "risk_exposure": exposure,
        "risk_count": len(active),
        "risk_high_count": sum(1 for r in active if r.get("tier") in ("HIGH", "CRITICAL")),
        "risk_tier": _tier(exposure),
    }


def _unique_code(conn: sqlite3.Connection, code: str, suffix_style: str = "-{}") -> str:
    """기존 프로젝트 코드와 충돌하지 않는 코드를 만든다."""
    existing = {p.get("code") for p in db.list_projects(conn)}
    if code not in existing:
        return code
    n = 2
    while suffix_style.format(n) and f"{code}{suffix_style.format(n)}" in existing:
        n += 1
    return f"{code}{suffix_style.format(n)}"


def _validate_project(data: dict, partial: bool = False) -> None:
    """프로젝트 입력값을 검증한다."""
    if not partial and not str(data.get("name") or "").strip():
        raise _validation("name은 필수입니다", "name")
    if "contract_amount" in data and data["contract_amount"] is not None:
        try:
            if int(data["contract_amount"]) < 0:
                raise ValueError
        except (TypeError, ValueError):
            raise _validation("contract_amount는 0 이상 정수여야 합니다", "contract_amount") from None
    for field in ("vat_rate", "overhead_rate", "profit_rate", "contingency_rate"):
        if field in data and data[field] is not None:
            try:
                value = float(data[field])
            except (TypeError, ValueError):
                raise _validation(f"{field}는 숫자여야 합니다", field) from None
            if not 0 <= value <= 1:
                raise _validation(f"{field}는 0..1 범위여야 합니다", field)
    if "start_date" in data and data["start_date"]:
        _validate_date(str(data["start_date"]), "start_date")
    if "work_weekdays" in data and data["work_weekdays"] is not None:
        days = data["work_weekdays"]
        if not isinstance(days, list) or any(not isinstance(d, int) or not 0 <= d <= 7 for d in days):
            raise _validation("work_weekdays는 0..7 정수 배열이어야 합니다", "work_weekdays")
    if "holidays" in data and data["holidays"] is not None:
        if not isinstance(data["holidays"], list):
            raise _validation("holidays는 날짜 배열이어야 합니다", "holidays")
        for holiday in data["holidays"]:
            _validate_date(str(holiday), "holidays")


def _validate_date(value: str, field: str) -> str:
    """YYYY-MM-DD 날짜 형식을 검증한다."""
    try:
        datetime.strptime(value, "%Y-%m-%d")
    except ValueError:
        raise _validation(f"{field}는 YYYY-MM-DD 형식이어야 합니다", field) from None
    return value


def _load_sample(conn: sqlite3.Connection, key: str) -> tuple[int, dict]:
    """샘플 프로젝트와 하위 데이터를 순서대로 적재한다."""
    try:
        sample = sample_data.load_sample(key)
    except KeyError:
        raise _not_found("샘플을 찾을 수 없습니다") from None
    project_data = dict(sample.get("project") or {})
    if project_data.get("code"):
        project_data["code"] = _unique_code(conn, str(project_data["code"]))
    project = db.create_project(conn, project_data)
    pid = project["id"]
    for item in sample.get("unit_prices", []):
        computed = estimator.compute_unit_price(dict(item))
        target = None if item.get("project_id") is None and item.get("library") else pid
        db.create_unit_price(conn, target, {**item, **computed})
    for item in sample.get("bom_items", []):
        db.create_bom(conn, pid, estimator.compute_bom_item(dict(item)))
    for task in sample.get("schedule_tasks", []):
        db.create_task(conn, pid, dict(task))
    for dep in sample.get("schedule_deps", []):
        db.create_dep(conn, pid, dict(dep))
    for vo in sample.get("change_orders", []):
        db.create_vo(conn, pid, change_order.compute_vo(dict(vo), project))
    for risk in sample.get("risks", []):
        db.create_risk(conn, pid, dict(risk))
    for vendor in sample.get("vendors", []):
        db.create_vendor(conn, pid, dict(vendor))
    db.audit(conn, pid, "sample.load", "project", pid, {"key": key})
    conn.commit()
    return pid, _require_project(conn, pid)


def _decorate_unit_price(item: dict) -> dict:
    """저장된 일위대가 행에 계산된 직접공사비·일반관리비·이윤·단가를 덧붙인다."""
    try:
        computed = estimator.compute_unit_price(item)
    except Exception:
        return item
    return {**item, **computed}


def _full_data(conn: sqlite3.Connection, project: dict) -> dict:
    """내보내기·백업용 프로젝트 전체 데이터를 모은다."""
    pid = project["id"]
    bom = db.list_bom(conn, pid)
    unit_items, library = db.list_unit_prices(conn, pid)
    unit_items = [_decorate_unit_price(x) for x in unit_items]
    library = [_decorate_unit_price(x) for x in library]
    tasks, deps = db.list_tasks(conn, pid), db.list_deps(conn, pid)
    vos, risks, pos = db.list_vos(conn, pid), db.list_risks(conn, pid), db.list_pos(conn, pid)
    vo_summary = change_order.summarize_vos(
        {**project, "baseline_supply": project.get("contract_amount", 0)}, vos
    )
    return {
        "bom": bom, "bom_items": bom,
        "unit_prices": unit_items, "library": library,
        "schedule": scheduler.compute_schedule(
            tasks, deps, start_date=project.get("start_date"),
            work_weekdays=project.get("work_weekdays"), holidays=project.get("holidays"),
        ),
        "schedule_tasks": tasks, "schedule_deps": deps,
        "change_orders": vo_summary.get("items", vos), "vo_summary": vo_summary,
        "risks": risks, "vendors": db.list_vendors(conn, pid),
        "purchase_orders": pos,
        "report": change_order.build_risk_report(project, vos, risks),
        "rollup": estimator.project_rollup(project, bom),
    }


class Handler(BaseHTTPRequestHandler):
    """SiteLedger HTTP 요청 핸들러."""

    server_version = "SiteLedger/1.0.0"

    def log_message(self, format: str, *args: Any) -> None:
        """기본 액세스 로그를 끈다."""

    # ---------- 응답 헬퍼 ----------
    def _security_headers(self) -> None:
        """모든 응답에 보안 헤더를 붙인다."""
        self.send_header("Content-Security-Policy", CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")

    def send_bytes(self, status: int, data: bytes, content_type: str,
                   headers: dict[str, str] | None = None) -> None:
        """바이트 응답을 보안 헤더와 정확한 Content-Length로 보낸다."""
        try:
            self.send_response(status)
            self._security_headers()
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            for name, value in (headers or {}).items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def send_json(self, status: int, payload: Any) -> None:
        """JSON 응답을 보낸다."""
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_bytes(status, body, "application/json; charset=utf-8",
                        {"Cache-Control": "no-store"})

    def send_error_json(self, status: int, code: str, message: str,
                        details: list[dict] | None = None,
                        extra_headers: dict[str, str] | None = None) -> None:
        """표준 오류 JSON을 보낸다."""
        body = json.dumps(
            {"error": {"code": code, "message": message, "details": details or []}},
            ensure_ascii=False,
        ).encode("utf-8")
        headers = {"Cache-Control": "no-store", **(extra_headers or {})}
        self.send_bytes(status, body, "application/json; charset=utf-8", headers)

    # ---------- 요청 헬퍼 ----------
    def _read_body(self) -> Any:
        """요청 본문을 읽어 JSON으로 파싱한다. 빈 본문은 {}다."""
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            return {}
        try:
            length = int(raw_length)
        except ValueError:
            raise _validation("Content-Length가 올바르지 않습니다") from None
        if length < 0:
            raise _validation("Content-Length가 올바르지 않습니다")
        if length > MAX_BODY:
            raise ApiError(413, "PAYLOAD_TOO_LARGE", "요청 본문은 5MB를 초과할 수 없습니다")
        raw = self.rfile.read(length) if length else b""
        if not raw.strip():
            return {}
        try:
            parsed = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise _validation("JSON 본문을 파싱할 수 없습니다") from None
        if not isinstance(parsed, (dict, list)):
            raise _validation("JSON 본문은 객체 또는 배열이어야 합니다")
        return parsed

    def _body_dict(self) -> dict:
        """dict 본문을 요구한다."""
        body = self._read_body()
        if not isinstance(body, dict):
            raise _validation("JSON 본문은 객체여야 합니다")
        return body

    @property
    def _db_path(self) -> str:
        """서버에 보관된 DB 경로를 반환한다."""
        return getattr(self.server, "db_path", "siteledger.db")

    # ---------- 진입점 ----------
    def do_GET(self) -> None:
        """GET 요청을 처리한다."""
        self._dispatch("GET")

    def do_POST(self) -> None:
        """POST 요청을 처리한다."""
        self._dispatch("POST")

    def do_PUT(self) -> None:
        """PUT 요청을 처리한다."""
        self._dispatch("PUT")

    def do_DELETE(self) -> None:
        """DELETE 요청을 처리한다."""
        self._dispatch("DELETE")

    def do_PATCH(self) -> None:
        """PATCH는 지원하지 않는다."""
        self._method_not_allowed()

    def do_HEAD(self) -> None:
        """HEAD는 지원하지 않는다."""
        self._method_not_allowed()

    def do_OPTIONS(self) -> None:
        """OPTIONS는 지원하지 않는다."""
        self._method_not_allowed()

    def _method_not_allowed(self) -> None:
        """405 응답을 보낸다."""
        self.send_error_json(405, "METHOD_NOT_ALLOWED", "지원하지 않는 메서드입니다",
                             extra_headers={"Allow": "GET, POST, PUT, DELETE"})

    def _check_request_guard(self, method: str) -> None:
        """Host·Origin·Content-Type을 검사해 교차 출처(DNS 리바인딩·CSRF) 요청을 차단한다."""
        host_header = (self.headers.get("Host") or "").strip()
        host = host_header
        if host.startswith("["):
            host = host[1:host.find("]")] if "]" in host else host
        elif ":" in host:
            host = host.rsplit(":", 1)[0]
        if host and host.lower() not in LOOPBACK_HOSTS:
            raise ApiError(403, "FORBIDDEN", "허용되지 않은 호스트입니다")
        if method in ("POST", "PUT", "DELETE"):
            origin = self.headers.get("Origin")
            if origin:
                o_host = (urlparse(origin).hostname or "").lower()
                if o_host not in LOOPBACK_HOSTS:
                    raise ApiError(403, "FORBIDDEN", "교차 출처 요청은 허용되지 않습니다")
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype and ctype != "application/json":
                raise _validation("Content-Type은 application/json이어야 합니다")
        if self.headers.get("Transfer-Encoding"):
            raise _validation("Transfer-Encoding은 지원하지 않습니다")

    def _dispatch(self, method: str) -> None:
        """라우팅 표를 조회해 핸들러를 실행하고 예외를 JSON 오류로 매핑한다."""
        parsed = urlparse(self.path)
        path = unquote(parsed.path)
        query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
        try:
            self._check_request_guard(method)
            if method == "GET" and path in STATIC_FILES:
                self._serve_static(path)
                return
            allowed: list[str] = []
            for route_method, pattern, name in ROUTES:
                match = pattern.match(path)
                if not match:
                    continue
                if route_method != method:
                    allowed.append(route_method)
                    continue
                handler: Callable[..., None] = getattr(self, name)
                handler(query, *[int(g) if g.isdigit() else g for g in match.groups()])
                return
            if allowed:
                self.send_error_json(
                    405, "METHOD_NOT_ALLOWED", "지원하지 않는 메서드입니다",
                    extra_headers={"Allow": ", ".join(sorted(set(allowed)))},
                )
                return
            raise _not_found()
        except ApiError as exc:
            self.send_error_json(exc.status, exc.code, exc.message, exc.details)
        except LookupError:
            self.send_error_json(404, "NOT_FOUND", "찾을 수 없습니다")
        except KeyError:
            self.send_error_json(404, "NOT_FOUND", "찾을 수 없습니다")
        except sqlite3.IntegrityError as exc:
            self.send_error_json(409, "CONFLICT", str(exc) or "충돌이 발생했습니다")
        except ValueError as exc:
            self.send_error_json(400, "VALIDATION_ERROR", str(exc),
                                 [{"field": "body", "message": str(exc)}])
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc(file=sys.stderr)
            self.send_error_json(500, "INTERNAL_ERROR", "서버 내부 오류가 발생했습니다")

    def _serve_static(self, path: str) -> None:
        """화이트리스트 정적 파일만 서빙한다."""
        filename, content_type = STATIC_FILES[path]
        file_path = (FRONTEND_DIR / filename).resolve()
        if FRONTEND_DIR.resolve() not in file_path.parents or not file_path.is_file():
            raise _not_found("파일을 찾을 수 없습니다")
        self.send_bytes(200, file_path.read_bytes(), content_type,
                        {"Cache-Control": "no-cache"})

    def _with_conn(self, fn: Callable[[sqlite3.Connection], Any]) -> Any:
        """요청마다 새 DB 연결을 열고 닫는다."""
        conn = db.connect(self._db_path)
        try:
            return fn(conn)
        finally:
            conn.close()

    # ---------- 헬스·샘플 ----------
    def health(self, query: dict) -> None:
        """헬스 체크를 반환한다."""
        self._with_conn(lambda conn: conn.execute("SELECT 1").fetchone())
        self.send_json(200, {"status": "ok", "version": VERSION, "db": "ok"})

    def samples(self, query: dict) -> None:
        """샘플 목록을 반환한다."""
        self.send_json(200, {"samples": sample_data.list_samples()})

    def load_sample(self, query: dict, key: str) -> None:
        """샘플 프로젝트를 적재한다."""
        self._body_dict()

        def work(conn: sqlite3.Connection) -> tuple[int, dict, dict]:
            pid, project = _load_sample(conn, unquote(key))
            return pid, project, compute_kpi(conn, project)

        pid, project, kpi = self._with_conn(work)
        self.send_json(201, {"project_id": pid, "summary": kpi, "project": project})

    # ---------- 프로젝트 ----------
    def list_projects(self, query: dict) -> None:
        """프로젝트 목록과 KPI를 반환한다."""
        def work(conn: sqlite3.Connection) -> list[dict]:
            return [{**p, "kpi": compute_kpi(conn, p)} for p in db.list_projects(conn)]
        self.send_json(200, {"items": self._with_conn(work)})

    def create_project(self, query: dict) -> None:
        """프로젝트를 생성한다."""
        data = self._body_dict()
        _validate_project(data)

        def work(conn: sqlite3.Connection) -> dict:
            payload = dict(data)
            if not str(payload.get("code") or "").strip():
                base = f"P-{date.today():%Y%m%d}"
                payload["code"] = _unique_code(conn, f"{base}-1")
            project = db.create_project(conn, payload)
            db.audit(conn, project["id"], "project.create", "project", project["id"], {})
            conn.commit()
            return project

        self.send_json(201, {"project": self._with_conn(work)})

    def get_project(self, query: dict, pid: int) -> None:
        """프로젝트 상세와 KPI를 반환한다."""
        def work(conn: sqlite3.Connection) -> dict:
            project = _require_project(conn, pid)
            return {"project": project, "kpi": compute_kpi(conn, project)}
        self.send_json(200, self._with_conn(work))

    def update_project(self, query: dict, pid: int) -> None:
        """프로젝트를 부분 수정한다."""
        data = self._body_dict()
        _validate_project(data, partial=True)

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            project = db.update_project(conn, pid, data)
            db.audit(conn, pid, "project.update", "project", pid, {})
            conn.commit()
            return {"project": project, "kpi": compute_kpi(conn, project)}

        self.send_json(200, self._with_conn(work))

    def delete_project(self, query: dict, pid: int) -> None:
        """프로젝트를 삭제한다."""
        def work(conn: sqlite3.Connection) -> bool:
            _require_project(conn, pid)
            deleted = db.delete_project(conn, pid)
            conn.commit()
            return deleted
        if not self._with_conn(work):
            raise _not_found("프로젝트를 찾을 수 없습니다")
        self.send_json(200, {"deleted": True})

    # ---------- BOM ----------
    def list_bom(self, query: dict, pid: int) -> None:
        """필터링된 BOM 목록과 요약을 반환한다."""
        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            items = db.list_bom(conn, pid)
            all_total = estimator.summarize_bom(items).get("total_amount", 0)
            trade, zone, q = query.get("trade"), query.get("zone"), (query.get("q") or "").lower()
            if trade:
                items = [i for i in items if i.get("trade") == trade]
            if zone:
                items = [i for i in items if i.get("zone") == zone]
            if q:
                items = [i for i in items if q in " ".join(
                    str(i.get(f) or "") for f in ("code", "item_name", "name", "spec", "note")
                ).lower()]
            summary = estimator.summarize_bom(items)
            summary["all_total_amount"] = all_total
            return {"items": items, "summary": summary}
        self.send_json(200, self._with_conn(work))

    def create_bom(self, query: dict, pid: int) -> None:
        """BOM 항목을 생성한다."""
        data = self._body_dict()
        errors = estimator.validate_bom_item(data)
        if errors:
            raise _errors_to_api(errors)

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            item = db.create_bom(conn, pid, estimator.compute_bom_item(data))
            db.audit(conn, pid, "bom.create", "bom", item["id"], {})
            conn.commit()
            return item

        self.send_json(201, {"item": self._with_conn(work)})

    def update_bom(self, query: dict, item_id: int) -> None:
        """BOM 항목을 수정한다."""
        data = self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            existing = _require_item(db.get_bom(conn, item_id), "BOM 항목")
            merged = {**existing, **data}
            errors = estimator.validate_bom_item(merged)
            if errors:
                raise _errors_to_api(errors)
            item = db.update_bom(conn, item_id, estimator.compute_bom_item(merged))
            db.audit(conn, existing["project_id"], "bom.update", "bom", item_id, {})
            conn.commit()
            return item

        self.send_json(200, {"item": self._with_conn(work)})

    def delete_bom(self, query: dict, item_id: int) -> None:
        """BOM 항목을 삭제한다."""
        self._delete_simple(db.get_bom, db.delete_bom, item_id, "bom.delete", "bom", "BOM 항목")

    def recalc_bom(self, query: dict, pid: int) -> None:
        """BOM 전체를 재계산한다."""
        self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            updated = 0
            for item in db.list_bom(conn, pid):
                computed = estimator.compute_bom_item(item)
                if any(computed.get(k) != item.get(k) for k in ("net_qty", "order_qty", "amount")):
                    db.update_bom(conn, item["id"], computed)
                    updated += 1
            items = db.list_bom(conn, pid)
            db.audit(conn, pid, "bom.recalc", "bom", None, {"updated": updated})
            conn.commit()
            return {"updated": updated, "summary": estimator.summarize_bom(items)}

        self.send_json(200, self._with_conn(work))

    def simulate_bom(self, query: dict, pid: int) -> None:
        """할증 시뮬레이션 결과를 저장 없이 반환한다."""
        data = self._body_dict()
        extra = float(data.get("extra_waste") or 0)
        multiplier = float(data.get("multiplier", 1.0))
        if extra < 0 or multiplier < 0:
            raise _validation("extra_waste와 multiplier는 음수일 수 없습니다")

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            return estimator.simulate_waste(
                db.list_bom(conn, pid), extra_waste=extra,
                multiplier=multiplier, trade=data.get("trade"),
            )

        self.send_json(200, self._with_conn(work))

    # ---------- 일위대가 ----------
    def list_unit_prices(self, query: dict, pid: int) -> None:
        """프로젝트·공용 일위대가를 반환한다."""
        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            items, library = db.list_unit_prices(conn, pid)
            items = [_decorate_unit_price(x) for x in items]
            library = [_decorate_unit_price(x) for x in library]
            return {"items": items, "library": library}
        self.send_json(200, self._with_conn(work))

    def create_unit_price(self, query: dict, pid: int) -> None:
        """일위대가를 생성한다."""
        data = self._body_dict()
        errors = estimator.validate_unit_price(data)
        if errors:
            raise _errors_to_api(errors)

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            computed = {**data, **estimator.compute_unit_price(data)}
            item = db.create_unit_price(conn, pid, computed)
            if data.get("save_to_library"):
                try:
                    db.create_unit_price(conn, None, computed)
                except ValueError:
                    pass
            db.audit(conn, pid, "unit_price.create", "unit_price", item["id"], {})
            conn.commit()
            return _decorate_unit_price(item)

        self.send_json(201, {"item": self._with_conn(work)})

    def update_unit_price(self, query: dict, item_id: int) -> None:
        """일위대가를 수정한다."""
        data = self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            existing = _require_item(db.get_unit_price(conn, item_id), "일위대가")
            merged = {**existing, **data}
            errors = estimator.validate_unit_price(merged)
            if errors:
                raise _errors_to_api(errors)
            item = db.update_unit_price(
                conn, item_id, {**merged, **estimator.compute_unit_price(merged)})
            db.audit(conn, existing.get("project_id"), "unit_price.update", "unit_price", item_id, {})
            conn.commit()
            return _decorate_unit_price(item)

        self.send_json(200, {"item": self._with_conn(work)})

    def delete_unit_price(self, query: dict, item_id: int) -> None:
        """일위대가를 삭제한다."""
        self._delete_simple(db.get_unit_price, db.delete_unit_price, item_id,
                            "unit_price.delete", "unit_price", "일위대가")

    def preview_unit_price(self, query: dict) -> None:
        """일위대가 계산 미리보기를 반환한다."""
        data = self._body_dict()
        errors = estimator.validate_unit_price(data)
        if errors:
            raise _errors_to_api(errors)
        self.send_json(200, estimator.compute_unit_price(data))

    # ---------- 공정표 ----------
    def get_schedule(self, query: dict, pid: int) -> None:
        """CPM 공정표를 반환한다."""
        def work(conn: sqlite3.Connection) -> dict:
            project = _require_project(conn, pid)
            return scheduler.compute_schedule(
                db.list_tasks(conn, pid), db.list_deps(conn, pid),
                project.get("start_date"), project.get("work_weekdays"), project.get("holidays"),
            )
        self.send_json(200, self._with_conn(work))

    def create_task(self, query: dict, pid: int) -> None:
        """공정 작업을 생성한다."""
        data = self._body_dict()
        errors = scheduler.validate_task(data)
        if errors:
            raise _errors_to_api(errors)

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            item = db.create_task(conn, pid, data)
            db.audit(conn, pid, "task.create", "task", item["id"], {})
            conn.commit()
            return item

        self.send_json(201, {"item": self._with_conn(work)})

    def update_task(self, query: dict, task_id: int) -> None:
        """공정 작업을 수정한다."""
        data = self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            existing = _require_item(db.get_task(conn, task_id), "작업")
            merged = {**existing, **data}
            errors = scheduler.validate_task(merged)
            if errors:
                raise _errors_to_api(errors)
            item = db.update_task(conn, task_id, merged)
            db.audit(conn, existing["project_id"], "task.update", "task", task_id, {})
            conn.commit()
            return item

        self.send_json(200, {"item": self._with_conn(work)})

    def delete_task(self, query: dict, task_id: int) -> None:
        """공정 작업을 삭제한다."""
        self._delete_simple(db.get_task, db.delete_task, task_id, "task.delete", "task", "작업")

    def create_dep(self, query: dict, pid: int) -> None:
        """공정 의존성을 생성한다."""
        data = self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            codes = {t["code"] for t in db.list_tasks(conn, pid)}
            errors = scheduler.validate_dep(data, codes)
            if errors:
                raise _errors_to_api(errors)
            item = db.create_dep(conn, pid, data)
            db.audit(conn, pid, "dep.create", "dep", item["id"], {})
            conn.commit()
            return item

        self.send_json(201, {"item": self._with_conn(work)})

    def delete_dep(self, query: dict, dep_id: int) -> None:
        """공정 의존성을 삭제한다."""
        self._delete_simple(db.get_dep, db.delete_dep, dep_id, "dep.delete", "dep", "의존성")

    # ---------- 변경계약 ----------
    def list_change_orders(self, query: dict, pid: int) -> None:
        """VO 목록과 누적 요약을 반환한다."""
        def work(conn: sqlite3.Connection) -> dict:
            project = _require_project(conn, pid)
            summary = change_order.summarize_vos(
                {**project, "baseline_supply": project.get("contract_amount", 0)},
                db.list_vos(conn, pid),
            )
            items = summary.pop("items", [])
            return {"items": items, "summary": summary}
        self.send_json(200, self._with_conn(work))

    def create_change_order(self, query: dict, pid: int) -> None:
        """VO를 생성한다. vo_no가 없으면 자동 채번한다."""
        data = self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            project = _require_project(conn, pid)
            payload = dict(data)
            if not str(payload.get("vo_no") or "").strip():
                numbers = [int(m.group(1)) for v in db.list_vos(conn, pid)
                           if (m := re.match(r"VO-(\d+)$", str(v.get("vo_no") or "")))]
                payload["vo_no"] = f"VO-{max(numbers, default=0) + 1:03d}"
            errors = change_order.validate_vo(payload, project)
            if errors:
                raise _errors_to_api(errors)
            item = db.create_vo(conn, pid, change_order.compute_vo(payload, project))
            db.audit(conn, pid, "vo.create", "change_order", item["id"], {})
            conn.commit()
            return item

        self.send_json(201, {"item": self._with_conn(work)})

    def update_change_order(self, query: dict, vo_id: int) -> None:
        """VO를 수정한다."""
        data = self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            existing = _require_item(db.get_vo(conn, vo_id), "변경계약")
            project = _require_project(conn, existing["project_id"])
            merged = {**existing, **data}
            errors = change_order.validate_vo(merged, project)
            if errors:
                raise _errors_to_api(errors)
            item = db.update_vo(conn, vo_id, change_order.compute_vo(merged, project))
            db.audit(conn, existing["project_id"], "vo.update", "change_order", vo_id, {})
            conn.commit()
            return item

        self.send_json(200, {"item": self._with_conn(work)})

    def delete_change_order(self, query: dict, vo_id: int) -> None:
        """VO를 삭제한다."""
        self._delete_simple(db.get_vo, db.delete_vo, vo_id, "vo.delete", "change_order", "변경계약")

    def decide_change_order(self, query: dict, vo_id: int) -> None:
        """VO 상태를 결정한다."""
        data = self._body_dict()
        decision = data.get("decision")
        if decision not in ("approved", "rejected", "deferred", "submitted"):
            raise _validation("decision이 올바르지 않습니다", "decision")
        if data.get("decided_date"):
            _validate_date(str(data["decided_date"]), "decided_date")

        def work(conn: sqlite3.Connection) -> dict:
            existing = _require_item(db.get_vo(conn, vo_id), "변경계약")
            project = _require_project(conn, existing["project_id"])
            merged = {**existing, "status": decision}
            if decision in ("approved", "rejected"):
                merged["decided_date"] = data.get("decided_date") or db.today_kst()
            elif decision == "submitted":
                merged["decided_date"] = None
            elif data.get("decided_date"):
                merged["decided_date"] = data["decided_date"]
            computed = change_order.compute_vo(merged, project)
            item = db.update_vo(conn, vo_id, computed)
            db.audit(conn, existing["project_id"], "vo.decide", "change_order", vo_id,
                     {"decision": decision})
            conn.commit()
            summary = change_order.summarize_vos(
                {**project, "baseline_supply": project.get("contract_amount", 0)},
                db.list_vos(conn, existing["project_id"]),
            )
            summary.pop("items", None)
            return {"item": item, "summary": summary}

        self.send_json(200, self._with_conn(work))

    # ---------- 리스크 ----------
    def list_risks(self, query: dict, pid: int) -> None:
        """리스크 목록을 요약 계산과 함께 반환한다."""
        def work(conn: sqlite3.Connection) -> list[dict]:
            _require_project(conn, pid)
            return [change_order.summarize_risk(r) for r in db.list_risks(conn, pid)]
        self.send_json(200, {"items": self._with_conn(work)})

    def create_risk(self, query: dict, pid: int) -> None:
        """리스크를 생성한다."""
        data = self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            vo_nos = {v["vo_no"] for v in db.list_vos(conn, pid)}
            errors = change_order.validate_risk(data, vo_nos)
            if errors:
                raise _errors_to_api(errors)
            item = db.create_risk(conn, pid, data)
            db.audit(conn, pid, "risk.create", "risk", item["id"], {})
            conn.commit()
            return change_order.summarize_risk(item)

        self.send_json(201, {"item": self._with_conn(work)})

    def update_risk(self, query: dict, risk_id: int) -> None:
        """리스크를 수정한다."""
        data = self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            existing = _require_item(db.get_risk(conn, risk_id), "리스크")
            merged = {**existing, **data}
            vo_nos = {v["vo_no"] for v in db.list_vos(conn, existing["project_id"])}
            errors = change_order.validate_risk(merged, vo_nos)
            if errors:
                raise _errors_to_api(errors)
            item = db.update_risk(conn, risk_id, merged)
            db.audit(conn, existing["project_id"], "risk.update", "risk", risk_id, {})
            conn.commit()
            return change_order.summarize_risk(item)

        self.send_json(200, {"item": self._with_conn(work)})

    def delete_risk(self, query: dict, risk_id: int) -> None:
        """리스크를 삭제한다."""
        self._delete_simple(db.get_risk, db.delete_risk, risk_id, "risk.delete", "risk", "리스크")

    def risk_report(self, query: dict, pid: int) -> None:
        """몬테카를로·의사결정 리포트를 반환한다."""
        def parse_int(name: str, default: int) -> int:
            try:
                return int(query[name]) if query.get(name) else default
            except ValueError:
                raise _validation(f"{name}는 정수여야 합니다", name) from None

        iterations = parse_int("iterations", 2000)
        if not 100 <= iterations <= 20000:
            raise _validation("iterations는 100..20000 범위여야 합니다", "iterations")
        seed = parse_int("seed", 42)
        delay_cost = parse_int("delay_cost_per_day", 500000)

        def work(conn: sqlite3.Connection) -> dict:
            project = _require_project(conn, pid)
            return change_order.build_risk_report(
                project, db.list_vos(conn, pid), db.list_risks(conn, pid),
                iterations=iterations, seed=seed, delay_cost_per_day=delay_cost,
            )

        self.send_json(200, self._with_conn(work))

    # ---------- 벤더·발주서 ----------
    def list_vendors(self, query: dict, pid: int) -> None:
        """벤더 목록을 반환한다."""
        def work(conn: sqlite3.Connection) -> list[dict]:
            _require_project(conn, pid)
            return db.list_vendors(conn, pid)
        self.send_json(200, {"items": self._with_conn(work)})

    def _validate_vendor(self, data: dict, partial: bool = False) -> None:
        """벤더 입력값을 검증한다."""
        if not partial and not str(data.get("name") or "").strip():
            raise _validation("name은 필수입니다", "name")
        if "lead_time_days" in data and data["lead_time_days"] is not None:
            try:
                days = int(data["lead_time_days"])
            except (TypeError, ValueError):
                raise _validation("lead_time_days는 정수여야 합니다", "lead_time_days") from None
            if not 0 <= days <= 365:
                raise _validation("lead_time_days는 0..365 범위여야 합니다", "lead_time_days")

    def create_vendor(self, query: dict, pid: int) -> None:
        """벤더를 생성한다."""
        data = self._body_dict()
        self._validate_vendor(data)

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            item = db.create_vendor(conn, pid, data)
            db.audit(conn, pid, "vendor.create", "vendor", item["id"], {})
            conn.commit()
            return item

        self.send_json(201, {"item": self._with_conn(work)})

    def update_vendor(self, query: dict, vendor_id: int) -> None:
        """벤더를 수정한다."""
        data = self._body_dict()
        self._validate_vendor(data, partial=True)

        def work(conn: sqlite3.Connection) -> dict:
            existing = _require_item(db.get_vendor(conn, vendor_id), "벤더")
            item = db.update_vendor(conn, vendor_id, {**existing, **data})
            db.audit(conn, existing.get("project_id"), "vendor.update", "vendor", vendor_id, {})
            conn.commit()
            return item

        self.send_json(200, {"item": self._with_conn(work)})

    def delete_vendor(self, query: dict, vendor_id: int) -> None:
        """벤더를 삭제한다."""
        self._delete_simple(db.get_vendor, db.delete_vendor, vendor_id,
                            "vendor.delete", "vendor", "벤더")

    def list_purchase_orders(self, query: dict, pid: int) -> None:
        """발주서·제안·리드타임 경고를 반환한다."""
        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            pos, bom, vendors = db.list_pos(conn, pid), db.list_bom(conn, pid), db.list_vendors(conn, pid)
            return {
                "items": pos,
                "suggestions": procurement.po_suggestions(bom, pos, vendors),
                "lead_time_warnings": procurement.lead_time_warnings(pos, vendors),
            }
        self.send_json(200, self._with_conn(work))

    def create_purchase_order(self, query: dict, pid: int) -> None:
        """BOM 스냅샷으로 발주서를 생성한다."""
        data = self._body_dict()
        if not str(data.get("vendor") or "").strip():
            raise _validation("vendor는 필수입니다", "vendor")
        if not data.get("due_date"):
            raise _validation("due_date는 필수입니다", "due_date")
        _validate_date(str(data["due_date"]), "due_date")

        def work(conn: sqlite3.Connection) -> dict:
            project = _require_project(conn, pid)
            bom, pos = db.list_bom(conn, pid), db.list_pos(conn, pid)
            items = procurement.build_po_items(bom, data.get("item_ids"), data.get("trade"))
            if not items:
                raise _validation("발주 대상 품목이 없습니다", "item_ids")
            totals = procurement.compute_po_totals(items, project.get("vat_rate", 0.1))
            po = db.create_po(conn, pid, {
                "po_no": procurement.next_po_no([p["po_no"] for p in pos]),
                "vendor": data["vendor"], "trade": data.get("trade") or "",
                "issue_date": None, "due_date": data["due_date"], "status": "draft",
                "items": items, "note": data.get("note") or "", **totals,
            })
            db.audit(conn, pid, "po.create", "purchase_order", po["id"], {})
            conn.commit()
            return po

        self.send_json(201, {"item": self._with_conn(work)})

    def issue_purchase_order(self, query: dict, po_id: int) -> None:
        """발주서를 발행한다."""
        self._body_dict()

        def work(conn: sqlite3.Connection) -> dict:
            existing = _require_item(db.get_po(conn, po_id), "발주서")
            if existing.get("status") in ("issued", "received", "cancelled"):
                raise ApiError(409, "CONFLICT", "이미 발행되었거나 종료된 발주서입니다")
            item = db.update_po(conn, po_id, {"status": "issued", "issue_date": db.today_kst()})
            db.audit(conn, existing["project_id"], "po.issue", "purchase_order", po_id, {})
            conn.commit()
            return item

        self.send_json(200, {"item": self._with_conn(work)})

    def delete_purchase_order(self, query: dict, po_id: int) -> None:
        """발주서를 삭제한다."""
        self._delete_simple(db.get_po, db.delete_po, po_id, "po.delete", "purchase_order", "발주서")

    def _delete_simple(self, getter: Callable, deleter: Callable, item_id: int,
                       action: str, entity: str, label: str) -> None:
        """단건 삭제와 감사 기록을 공통 처리한다."""
        def work(conn: sqlite3.Connection) -> bool:
            existing = _require_item(getter(conn, item_id), label)
            deleted = deleter(conn, item_id)
            db.audit(conn, existing.get("project_id"), action, entity, item_id, {})
            conn.commit()
            return deleted
        if not self._with_conn(work):
            raise _not_found(f"{label}을(를) 찾을 수 없습니다")
        self.send_json(200, {"deleted": True})

    # ---------- 내보내기 ----------
    def export_project(self, query: dict, pid: int) -> None:
        """유형·형식 조합에 따라 파일을 내보낸다."""
        export_type, fmt = query.get("type", ""), query.get("format", "")

        def work(conn: sqlite3.Connection) -> tuple[bytes, str, str]:
            project = _require_project(conn, pid)
            data = _full_data(conn, project)
            bom, summary = data["bom"], estimator.summarize_bom(data["bom"])
            content: str | bytes
            if fmt == "json":
                content, ext, ctype = procurement.export_project_json(project, data), "json", "application/json; charset=utf-8"
            elif fmt == "xlsx" and export_type in ("bom", "unit_price", "schedule", "estimate", "workbook"):
                content = procurement.build_workbook_xlsx(project, data)
                ext, ctype = "xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            elif export_type == "bom" and fmt == "csv":
                content, ext, ctype = procurement.export_bom_csv(project, bom), "csv", "text/csv; charset=utf-8"
            elif export_type == "bom" and fmt == "html":
                content, ext, ctype = procurement.export_bom_html(project, bom, summary), "html", "text/html; charset=utf-8"
            elif export_type == "unit_price" and fmt == "csv":
                content, ext, ctype = procurement.export_unit_prices_csv(project, data["unit_prices"]), "csv", "text/csv; charset=utf-8"
            elif export_type == "unit_price" and fmt == "html":
                content, ext, ctype = procurement.export_unit_prices_html(project, data["unit_prices"]), "html", "text/html; charset=utf-8"
            elif export_type == "schedule" and fmt == "csv":
                content, ext, ctype = procurement.export_schedule_csv(project, data["schedule"]), "csv", "text/csv; charset=utf-8"
            elif export_type == "schedule" and fmt == "html":
                content, ext, ctype = procurement.export_schedule_html(project, data["schedule"]), "html", "text/html; charset=utf-8"
            elif export_type == "estimate" and fmt == "html":
                content, ext, ctype = procurement.export_estimate_html(project, bom, data["rollup"]), "html", "text/html; charset=utf-8"
            elif export_type == "change_orders" and fmt == "csv":
                content, ext, ctype = procurement.export_change_orders_csv(project, data["change_orders"]), "csv", "text/csv; charset=utf-8"
            elif export_type == "change_orders" and fmt == "html":
                content, ext, ctype = procurement.export_change_orders_html(
                    project, data["change_orders"], data["vo_summary"]), "html", "text/html; charset=utf-8"
            elif export_type == "purchase_order" and fmt == "html":
                if not query.get("po_id"):
                    raise _validation("po_id가 필요합니다", "po_id")
                try:
                    po_id = int(query["po_id"])
                except ValueError:
                    raise _not_found("발주서를 찾을 수 없습니다") from None
                po = _require_item(db.get_po(conn, po_id), "발주서")
                content, ext, ctype = procurement.export_po_html(project, po), "html", "text/html; charset=utf-8"
            elif export_type == "risk_report" and fmt == "html":
                content, ext, ctype = procurement.export_risk_report_html(project, data["report"]), "html", "text/html; charset=utf-8"
            else:
                raise _validation("지원하지 않는 내보내기 조합입니다", "type")
            code = re.sub(r"[^A-Za-z0-9_-]", "", str(project.get("code") or "")) or f"p{pid}"
            filename = f"siteledger-{code}-{export_type or 'project'}.{ext}"
            body = content if isinstance(content, bytes) else content.encode("utf-8")
            return body, ctype, filename

        body, content_type, filename = self._with_conn(work)
        self.send_bytes(200, body, content_type,
                        {"Content-Disposition": f'attachment; filename="{filename}"',
                         "Cache-Control": "no-store"})

    # ---------- 가져오기·백업·감사 ----------
    def import_data(self, query: dict, pid: int) -> None:
        """CSV/JSON BOM·일위대가를 가져온다."""
        data = self._body_dict()
        kind, fmt, content = data.get("kind"), data.get("format", "csv"), data.get("content", "")
        if kind not in ("bom", "unit_prices"):
            raise _validation("지원하지 않는 가져오기 유형입니다", "kind")
        if fmt not in ("csv", "json"):
            raise _validation("format은 csv 또는 json이어야 합니다", "format")
        rows: list[dict] = []
        errors: list[dict] = []
        warnings: list[str] = []
        encoding: str | None = None
        total_rows = 0
        if fmt == "csv":
            result = parsers.parse_csv(content if isinstance(content, str) else "", kind)
            rows, errors = result["rows"], list(result["errors"])
            warnings, encoding, total_rows = result["warnings"], result["encoding"], result["total_rows"]
        else:
            parsed = content
            if isinstance(content, str):
                try:
                    parsed = json.loads(content)
                except json.JSONDecodeError:
                    raise _validation("JSON content를 파싱할 수 없습니다", "content") from None
            if not isinstance(parsed, list):
                raise _validation("JSON content는 배열이어야 합니다", "content")
            rows, total_rows = parsed, len(parsed)

        def work(conn: sqlite3.Connection) -> dict:
            _require_project(conn, pid)
            inserted, skipped = 0, total_rows - len(rows) if fmt == "csv" else 0
            for index, row in enumerate(rows):
                try:
                    if kind == "bom":
                        payload = dict(row)
                        if "item_name" not in payload and payload.get("name"):
                            payload["item_name"] = payload["name"]
                        validation = estimator.validate_bom_item(payload)
                        if validation:
                            raise ValueError("; ".join(validation))
                        db.create_bom(conn, pid, estimator.compute_bom_item(payload))
                    else:
                        validation = estimator.validate_unit_price(row)
                        if validation:
                            raise ValueError("; ".join(validation))
                        db.create_unit_price(conn, pid, {**row, **estimator.compute_unit_price(row)})
                    inserted += 1
                except Exception as exc:  # 행 단위 부분 성공
                    skipped += 1
                    errors.append({"row": index + 2, "field": None, "message": str(exc)})
            db.audit(conn, pid, f"{kind}.import" if kind == "bom" else "unit_price.import",
                     kind, None, {"inserted": inserted, "skipped": skipped})
            conn.commit()
            return {"inserted": inserted, "skipped": skipped, "errors": errors,
                    "warnings": warnings, "encoding": encoding, "total_rows": total_rows}

        self.send_json(200, self._with_conn(work))

    def backup_project(self, query: dict, pid: int) -> None:
        """프로젝트 백업 JSON을 반환한다."""
        def work(conn: sqlite3.Connection) -> dict:
            project = _require_project(conn, pid)
            data = _full_data(conn, project)
            return {
                "version": VERSION, "exported_at": db.now_iso(), "project": project,
                "bom_items": data["bom_items"], "unit_prices": data["unit_prices"],
                "schedule_tasks": data["schedule_tasks"], "schedule_deps": data["schedule_deps"],
                "change_orders": data["change_orders"], "risks": data["risks"],
                "vendors": data["vendors"], "purchase_orders": data["purchase_orders"],
            }
        self.send_json(200, self._with_conn(work))

    def import_backup(self, query: dict) -> None:
        """백업 payload로 새 프로젝트를 복원한다."""
        data = self._body_dict()
        payload = data.get("payload") or data
        if not isinstance(payload, dict) or not isinstance(payload.get("project"), dict):
            raise _validation("payload.project가 필요합니다", "payload")

        def work(conn: sqlite3.Connection) -> dict:
            project_data = dict(payload["project"])
            project_data.pop("id", None)
            if project_data.get("code"):
                project_data["code"] = _unique_code(conn, str(project_data["code"]), "-R{}")
            project = db.create_project(conn, project_data)
            pid = project["id"]
            for item in payload.get("unit_prices", []):
                db.create_unit_price(conn, pid, {**item, **estimator.compute_unit_price(dict(item))})
            for item in payload.get("bom_items", payload.get("bom", [])):
                db.create_bom(conn, pid, estimator.compute_bom_item(dict(item)))
            for task in payload.get("schedule_tasks", payload.get("tasks", [])):
                db.create_task(conn, pid, dict(task))
            for dep in payload.get("schedule_deps", payload.get("deps", [])):
                db.create_dep(conn, pid, dict(dep))
            for vo in payload.get("change_orders", []):
                db.create_vo(conn, pid, change_order.compute_vo(dict(vo), project))
            for risk in payload.get("risks", []):
                db.create_risk(conn, pid, dict(risk))
            for vendor in payload.get("vendors", []):
                db.create_vendor(conn, pid, dict(vendor))
            for po in payload.get("purchase_orders", []):
                db.create_po(conn, pid, dict(po))
            db.audit(conn, pid, "backup.import", "project", pid, {})
            conn.commit()
            return {"project_id": pid, "project": _require_project(conn, pid)}

        self.send_json(201, self._with_conn(work))

    def audit_logs(self, query: dict) -> None:
        """감사 로그를 반환한다."""
        try:
            limit = int(query.get("limit") or 50)
            project_id = int(query["project_id"]) if query.get("project_id") else None
        except ValueError:
            raise _validation("project_id와 limit는 정수여야 합니다") from None
        limit = max(1, min(500, limit))
        items = self._with_conn(lambda conn: db.list_audit(conn, project_id, limit))
        self.send_json(200, {"items": items})


ROUTES: list[tuple[str, re.Pattern[str], str]] = [
    ("GET", re.compile(r"^/api/health$"), "health"),
    ("GET", re.compile(r"^/api/samples$"), "samples"),
    ("POST", re.compile(r"^/api/samples/([^/]+)/load$"), "load_sample"),
    ("GET", re.compile(r"^/api/projects$"), "list_projects"),
    ("POST", re.compile(r"^/api/projects$"), "create_project"),
    ("POST", re.compile(r"^/api/projects/import-backup$"), "import_backup"),
    ("GET", re.compile(r"^/api/projects/(\d+)$"), "get_project"),
    ("PUT", re.compile(r"^/api/projects/(\d+)$"), "update_project"),
    ("DELETE", re.compile(r"^/api/projects/(\d+)$"), "delete_project"),
    ("GET", re.compile(r"^/api/projects/(\d+)/bom$"), "list_bom"),
    ("POST", re.compile(r"^/api/projects/(\d+)/bom$"), "create_bom"),
    ("POST", re.compile(r"^/api/projects/(\d+)/bom/recalc$"), "recalc_bom"),
    ("POST", re.compile(r"^/api/projects/(\d+)/bom/simulate$"), "simulate_bom"),
    ("PUT", re.compile(r"^/api/bom/(\d+)$"), "update_bom"),
    ("DELETE", re.compile(r"^/api/bom/(\d+)$"), "delete_bom"),
    ("GET", re.compile(r"^/api/projects/(\d+)/unit-prices$"), "list_unit_prices"),
    ("POST", re.compile(r"^/api/projects/(\d+)/unit-prices$"), "create_unit_price"),
    ("POST", re.compile(r"^/api/unit-prices/preview$"), "preview_unit_price"),
    ("PUT", re.compile(r"^/api/unit-prices/(\d+)$"), "update_unit_price"),
    ("DELETE", re.compile(r"^/api/unit-prices/(\d+)$"), "delete_unit_price"),
    ("GET", re.compile(r"^/api/projects/(\d+)/schedule$"), "get_schedule"),
    ("POST", re.compile(r"^/api/projects/(\d+)/schedule/tasks$"), "create_task"),
    ("PUT", re.compile(r"^/api/schedule/tasks/(\d+)$"), "update_task"),
    ("DELETE", re.compile(r"^/api/schedule/tasks/(\d+)$"), "delete_task"),
    ("POST", re.compile(r"^/api/projects/(\d+)/schedule/deps$"), "create_dep"),
    ("DELETE", re.compile(r"^/api/schedule/deps/(\d+)$"), "delete_dep"),
    ("GET", re.compile(r"^/api/projects/(\d+)/change-orders$"), "list_change_orders"),
    ("POST", re.compile(r"^/api/projects/(\d+)/change-orders$"), "create_change_order"),
    ("PUT", re.compile(r"^/api/change-orders/(\d+)$"), "update_change_order"),
    ("DELETE", re.compile(r"^/api/change-orders/(\d+)$"), "delete_change_order"),
    ("POST", re.compile(r"^/api/change-orders/(\d+)/decide$"), "decide_change_order"),
    ("GET", re.compile(r"^/api/projects/(\d+)/risks$"), "list_risks"),
    ("POST", re.compile(r"^/api/projects/(\d+)/risks$"), "create_risk"),
    ("PUT", re.compile(r"^/api/risks/(\d+)$"), "update_risk"),
    ("DELETE", re.compile(r"^/api/risks/(\d+)$"), "delete_risk"),
    ("GET", re.compile(r"^/api/projects/(\d+)/risk-report$"), "risk_report"),
    ("GET", re.compile(r"^/api/projects/(\d+)/vendors$"), "list_vendors"),
    ("POST", re.compile(r"^/api/projects/(\d+)/vendors$"), "create_vendor"),
    ("PUT", re.compile(r"^/api/vendors/(\d+)$"), "update_vendor"),
    ("DELETE", re.compile(r"^/api/vendors/(\d+)$"), "delete_vendor"),
    ("GET", re.compile(r"^/api/projects/(\d+)/purchase-orders$"), "list_purchase_orders"),
    ("POST", re.compile(r"^/api/projects/(\d+)/purchase-orders$"), "create_purchase_order"),
    ("POST", re.compile(r"^/api/purchase-orders/(\d+)/issue$"), "issue_purchase_order"),
    ("DELETE", re.compile(r"^/api/purchase-orders/(\d+)$"), "delete_purchase_order"),
    ("GET", re.compile(r"^/api/projects/(\d+)/export$"), "export_project"),
    ("POST", re.compile(r"^/api/projects/(\d+)/import$"), "import_data"),
    ("GET", re.compile(r"^/api/projects/(\d+)/backup$"), "backup_project"),
    ("GET", re.compile(r"^/api/audit-logs$"), "audit_logs"),
]


class _Server(ThreadingHTTPServer):
    """데몬 스레드와 주소 재사용을 사용하는 서버."""

    daemon_threads = True
    allow_reuse_address = True
    db_path: str


def make_server(host: str = "127.0.0.1", port: int = 8795,
                db_path: str = "siteledger.db") -> ThreadingHTTPServer:
    """DB를 초기화하고 루프백 전용 HTTP 서버를 만든다."""
    if host not in LOOPBACK_HOSTS:
        raise ValueError("127.0.0.1 등 루프백 주소만 바인딩할 수 있습니다")
    db.init_db(db_path)
    server = _Server((host, port), Handler)
    server.db_path = db_path
    return server


def main(argv: list[str] | None = None) -> int:
    """CLI 인자와 환경변수로 서버를 실행한다."""
    parser = argparse.ArgumentParser(description="SiteLedger v1.0.0")
    parser.add_argument("--host", default=os.environ.get("SITELEDGER_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int,
                        default=int(os.environ.get("SITELEDGER_PORT", "8795")))
    parser.add_argument("--db", default=os.environ.get("SITELEDGER_DB", "siteledger.db"))
    args = parser.parse_args(argv)
    server = make_server(args.host, args.port, args.db)
    print(f"SiteLedger v1.0.0 — http://{args.host}:{args.port}  (db: {args.db})", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
