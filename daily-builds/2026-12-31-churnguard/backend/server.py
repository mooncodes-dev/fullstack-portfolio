from __future__ import annotations

import argparse
import json
import os
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

try:
    from . import cohort, db, exporter, parsers, playbooks, sample_data, scoring, signals
except ImportError:  # 스크립트로 직접 실행할 때
    import cohort, db, exporter, parsers, playbooks, sample_data, scoring, signals

VERSION = "1.0.0"
MAX_BODY = 5_000_000
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
STATIC_FILES = {
    "/": "index.html",
    "/index.html": "index.html",
    "/styles.css": "styles.css",
    "/app.js": "app.js",
    "/favicon.svg": "favicon.svg",
}
STATIC_TYPES = {
    "index.html": "text/html; charset=utf-8",
    "styles.css": "text/css; charset=utf-8",
    "app.js": "application/javascript; charset=utf-8",
    "favicon.svg": "image/svg+xml",
}
SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "geolocation=(), camera=(), microphone=()",
}
PARAM_KEYS = (
    "w_usage", "w_seats", "w_payment", "w_tickets", "w_onboarding",
    "usage_window_days", "usage_drop_threshold", "seat_low_ratio",
    "renewal_window_days", "champion_lookback_days", "onboarding_stall_days",
    "low_engagement_days", "ticket_spike_min",
    "risk_critical", "risk_high", "risk_medium",
)
CSV_TYPES = {"text/csv", "application/csv", "application/octet-stream", "text/plain"}
XLSX_TYPE = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
CSV_TYPE = "text/csv; charset=utf-8"


class ApiError(Exception):
    """HTTP 상태와 오류 코드를 함께 전달하는 예외."""

    def __init__(self, status: int, code: str, message: str, details=None, headers=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.details = details
        self.headers = headers or {}


def _route(method: str, pattern: str, name: str):
    return method, re.compile(pattern), name


_ROUTES = [
    _route("GET", r"^/api/health$", "health"),
    _route("GET", r"^/api/meta$", "meta"),
    _route("POST", r"^/api/sample/seed$", "sample_seed"),
    _route("POST", r"^/api/sample/reset$", "sample_reset"),
    _route("GET", r"^/api/overview$", "overview"),
    _route("GET", r"^/api/accounts$", "accounts_list"),
    _route("POST", r"^/api/accounts$", "accounts_create"),
    _route("GET", r"^/api/accounts/(\d+)$", "accounts_detail"),
    _route("PUT", r"^/api/accounts/(\d+)$", "accounts_update"),
    _route("DELETE", r"^/api/accounts/(\d+)$", "accounts_delete"),
    _route("GET", r"^/api/cohorts$", "cohorts"),
    _route("GET", r"^/api/signals$", "signals_list"),
    _route("POST", r"^/api/signals/run$", "signals_run"),
    _route("POST", r"^/api/signals/(\d+)/ack$", "signals_ack"),
    _route("GET", r"^/api/risk$", "risk"),
    _route("GET", r"^/api/playbooks/runs$", "playbook_runs"),
    _route("POST", r"^/api/playbooks/auto-assign$", "playbooks_auto_assign"),
    _route("GET", r"^/api/playbooks/runs/(\d+)$", "playbook_run_detail"),
    _route("PATCH", r"^/api/playbooks/runs/(\d+)$", "playbook_run_patch"),
    _route("GET", r"^/api/playbooks$", "playbooks_list"),
    _route("PATCH", r"^/api/playbooks/(\d+)$", "playbooks_patch"),
    _route("POST", r"^/api/import/accounts$", "import_accounts"),
    _route("POST", r"^/api/import/usage$", "import_usage"),
    _route("POST", r"^/api/import/invoices$", "import_invoices"),
    _route("POST", r"^/api/import/tickets$", "import_tickets"),
    _route("POST", r"^/api/import/milestones$", "import_milestones"),
    _route("POST", r"^/api/import/users$", "import_users"),
    _route("GET", r"^/api/export/accounts\.csv$", "export_accounts_csv"),
    _route("GET", r"^/api/export/signals\.csv$", "export_signals_csv"),
    _route("GET", r"^/api/export/cohorts_monthly\.csv$", "export_cohorts_monthly_csv"),
    _route("GET", r"^/api/export/cohorts_weekly\.csv$", "export_cohorts_weekly_csv"),
    _route("GET", r"^/api/export/playbook_runs\.csv$", "export_playbook_runs_csv"),
    _route("GET", r"^/api/export/workbook\.xlsx$", "export_workbook_xlsx"),
    _route("GET", r"^/api/export/runs\.xlsx$", "export_runs_xlsx"),
    _route("GET", r"^/api/export/report\.html$", "export_report_html"),
    _route("GET", r"^/api/export/accounts/(\d+)/report\.html$", "export_account_report_html"),
    _route("GET", r"^/api/samples/accounts\.csv$", "sample_accounts_csv"),
    _route("GET", r"^/api/samples/usage\.csv$", "sample_usage_csv"),
    _route("GET", r"^/api/samples/invoices\.csv$", "sample_invoices_csv"),
    _route("GET", r"^/api/audit$", "audit"),
    _route("PUT", r"^/api/params$", "params_update"),
]
_JSON_HANDLERS = {
    "accounts_create", "accounts_update", "signals_run", "signals_ack",
    "playbooks_patch", "playbooks_auto_assign", "playbook_run_patch", "params_update",
}
_CSV_HANDLERS = {
    "import_accounts", "import_usage", "import_invoices",
    "import_tickets", "import_milestones", "import_users",
}


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "ChurnGuard/1.0.0"

    def setup(self):
        super().setup()
        self.connection.settimeout(30)

    def log_message(self, format, *args):  # 기본 접근 로그 억제
        return

    # ---------- 응답 헬퍼 ----------
    def _send_bytes(self, status, data: bytes, content_type: str, extra_headers=None, no_store=True):
        self.send_response(status)
        for key, value in SECURITY_HEADERS.items():
            self.send_header(key, value)
        if no_store:
            self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        if self.command != "HEAD" and data:
            self.wfile.write(data)

    def _send_json(self, status, payload, extra_headers=None):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self._send_bytes(status, data, "application/json; charset=utf-8", extra_headers)

    def _send_error(self, status, code, message, details=None, extra_headers=None):
        payload = {"error": code, "message": message}
        if details is not None:
            payload["details"] = details
        self._send_json(status, payload, extra_headers)

    # ---------- 요청 가드와 본문 ----------
    def _host_guard(self) -> str:
        host = (self.headers.get("Host") or "").strip()
        hostname = ""
        if host.startswith("["):
            end = host.find("]")
            hostname = host[1:end] if end > 0 else ""
        elif host:
            hostname = host.rsplit(":", 1)[0] if ":" in host else host
        hostname = hostname.strip().lower()
        if hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise ApiError(403, "forbidden_host", "허용되지 않은 호스트입니다.",
                           headers={"Connection": "close"})
        return host

    def _origin_guard(self, host: str):
        if self.command not in {"POST", "PUT", "PATCH", "DELETE"}:
            return
        origin = self.headers.get("Origin")
        if origin is None:
            return
        allowed = {f"http://{host}".lower(), f"https://{host}".lower()}
        if origin.strip().lower() not in allowed:
            raise ApiError(403, "forbidden_origin", "허용되지 않은 출처입니다.")

    def _read_body(self) -> bytes:
        raw_length = self.headers.get("Content-Length")
        if raw_length is None:
            return b""
        try:
            length = int(raw_length)
        except (TypeError, ValueError):
            raise ApiError(400, "invalid_content_length", "Content-Length가 올바르지 않습니다.",
                           headers={"Connection": "close"})
        if length < 0:
            raise ApiError(400, "invalid_content_length", "Content-Length가 올바르지 않습니다.",
                           headers={"Connection": "close"})
        if length > MAX_BODY:
            raise ApiError(413, "body_too_large", "요청 본문이 5MB를 초과했습니다.",
                           headers={"Connection": "close"})
        return self.rfile.read(length) if length else b""

    def _content_type(self) -> str:
        return (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()

    def _json_body(self, raw: bytes) -> dict:
        if not raw:
            return {}
        if self._content_type() != "application/json":
            raise ApiError(415, "unsupported_media_type", "application/json 형식이 필요합니다.")
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            raise ApiError(400, "invalid_json", "JSON 본문을 해석할 수 없습니다.")
        if not isinstance(body, dict):
            raise ApiError(400, "invalid_json", "JSON 본문은 객체여야 합니다.")
        return body

    def _csv_body(self, raw: bytes) -> bytes:
        if self._content_type() not in CSV_TYPES:
            raise ApiError(415, "unsupported_media_type", "text/csv 형식이 필요합니다.")
        if not raw.strip():
            raise ApiError(422, "validation_error", "CSV 내용이 비어 있습니다.")
        return raw

    # ---------- 공통 유틸 ----------
    def _params_from(self, conn, query=None, body=None) -> dict:
        merged = dict(scoring.saved_params(conn))
        source = {}
        if query:
            source.update(query)
        if body:
            source.update(body)
        # params 키에 JSON 문자열이나 객체가 들어온 경우도 수용한다.
        nested = source.get("params")
        if isinstance(nested, str) and nested.strip():
            try:
                nested = json.loads(nested)
            except Exception:
                raise ApiError(400, "invalid_param", "파라미터 값이 올바르지 않습니다.")
        if isinstance(nested, dict):
            for key, value in nested.items():
                source.setdefault(key, value)
        for key in PARAM_KEYS:
            if key not in source or source[key] is None or source[key] == "":
                continue
            value = source[key]
            if isinstance(value, bool):
                raise ApiError(400, "invalid_param", "파라미터 값이 올바르지 않습니다.")
            try:
                merged[key] = float(value) if isinstance(value, str) and ("." in value or "e" in value.lower()) else value
                if isinstance(merged[key], str):
                    merged[key] = float(merged[key])
            except (TypeError, ValueError):
                raise ApiError(400, "invalid_param", "파라미터 값이 올바르지 않습니다.")
        try:
            return scoring.normalize_params(merged)
        except (TypeError, ValueError):
            raise ApiError(400, "invalid_param", "파라미터 값이 올바르지 않습니다.")

    @staticmethod
    def _query_dict(query_string: str) -> dict:
        parsed = parse_qs(query_string, keep_blank_values=True)
        return {key: values[0] if values else "" for key, values in parsed.items()}

    @staticmethod
    def _int_query(query: dict, name: str, default=None):
        value = query.get(name)
        if value is None or value == "":
            return default
        try:
            return int(value)
        except (TypeError, ValueError):
            raise ApiError(400, "invalid_param", "파라미터 값이 올바르지 않습니다.")

    # ---------- 진입점 ----------
    def do_GET(self): self._handle()
    def do_POST(self): self._handle()
    def do_PUT(self): self._handle()
    def do_PATCH(self): self._handle()
    def do_DELETE(self): self._handle()
    def do_HEAD(self): self._handle()
    def do_OPTIONS(self): self._handle()

    def _handle(self):
        conn = None
        try:
            host = self._host_guard()
            self._origin_guard(host)
            split = urlsplit(self.path)
            path, query = split.path, self._query_dict(split.query)
            if self.command == "GET" and path in STATIC_FILES:
                self._read_body()
                filename = STATIC_FILES[path]
                try:
                    data = (FRONTEND_DIR / filename).read_bytes()
                except OSError:
                    raise ApiError(404, "not_found", "페이지를 찾을 수 없습니다.")
                self._send_bytes(200, data, STATIC_TYPES[filename], no_store=False)
                return
            matched_methods, selected = [], None
            for method, regex, name in _ROUTES:
                match = regex.match(path)
                if not match:
                    continue
                matched_methods.append(method)
                if method == self.command and selected is None:
                    selected = (name, match)
            if selected is None:
                self._read_body()
                if matched_methods or self.command == "HEAD":
                    allow = ", ".join(dict.fromkeys(matched_methods)) or "GET"
                    raise ApiError(405, "method_not_allowed", "허용되지 않은 메서드입니다.",
                                   headers={"Allow": allow})
                raise ApiError(404, "not_found", "요청을 찾을 수 없습니다.")
            name, match = selected
            raw = self._read_body()
            body = self._json_body(raw) if name in _JSON_HANDLERS else {}
            if name in _CSV_HANDLERS:
                raw = self._csv_body(raw)
            conn = db.connect(self.server.db_path)
            handler = getattr(self, "_h_" + name)
            handler(conn, query, body, raw, match)
        except ApiError as exc:
            try:
                self._send_error(exc.status, exc.code, exc.message, exc.details, exc.headers)
            except (BrokenPipeError, ConnectionResetError):
                pass
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception:
            traceback.print_exc()
            try:
                self._send_error(500, "internal_error", "서버 내부 오류가 발생했습니다.")
            except (BrokenPipeError, ConnectionResetError):
                pass
        finally:
            if conn is not None:
                conn.close()

    # ---------- 상태·샘플·개요 ----------
    def _h_health(self, conn, query, body, raw, match):
        self._send_json(200, {"ok": True, "version": VERSION, "time": db.now_kst()})

    def _h_meta(self, conn, query, body, raw, match):
        tables = ("accounts", "account_users", "usage_daily", "invoices",
                  "onboarding_milestones", "tickets", "signals", "playbooks",
                  "playbook_runs", "playbook_activity")
        counts = {table: db.count_rows(conn, table) for table in tables}
        self._send_json(200, {"version": VERSION, "today": db.today_kst(),
                              "seeded": counts["accounts"] > 0, "counts": counts,
                              "params": scoring.saved_params(conn)})

    def _h_sample_seed(self, conn, query, body, raw, match):
        res = sample_data.seed_sample_data(conn)
        if res.get("seeded") is False:
            self._send_json(200, {"ok": True, "seeded": False, "reason": "already_seeded"})
            return
        db.log_audit(conn, "api", "sample_seed", "data", "",
                     f"accounts={res.get('accounts', 0)}; signals={res.get('signals', 0)}")
        conn.commit()
        self._send_json(200, {"ok": True, **res})

    def _h_sample_reset(self, conn, query, body, raw, match):
        res = sample_data.seed_sample_data(conn, force=True)
        db.log_audit(conn, "api", "sample_reset", "data", "",
                     f"accounts={res.get('accounts', 0)}; signals={res.get('signals', 0)}")
        conn.commit()
        self._send_json(200, {"ok": True, **res})

    def _h_overview(self, conn, query, body, raw, match):
        params = self._params_from(conn, query=query)
        health = scoring.build_health_report(conn, params)
        today = health["today"]
        risk = signals.build_risk(conn, params, today)
        cohorts = cohort.cohort_analysis(conn, 12, today)
        runs = playbooks.runs_overview(conn, None, None, today)
        churned = sum(1 for a in db.list_accounts(conn, include_churned=True)
                      if a.get("status") == "churned")
        hs = health["summary"]
        summary = {
            "account_count": hs["account_count"], "total_mrr": hs["total_mrr"],
            "avg_health": hs["avg_health"], "healthy_count": hs["healthy_count"],
            "watch_count": hs["watch_count"], "at_risk_count": hs["at_risk_count"],
            "critical_count": hs["critical_count"], "at_risk_mrr": hs["at_risk_mrr"],
            "open_signals": risk["summary"]["signals_total"],
            "critical_signals": risk["summary"]["severity_counts"]["CRITICAL"],
            "active_runs": runs["summary"]["open_total"],
            "overdue_runs": runs["summary"]["overdue"],
            "renewal_due_count": hs["renewal_due_count"], "churned_count": churned,
        }
        self._send_json(200, {
            "today": today, "generated_at": health["generated_at"], "params": params,
            "summary": summary, "distribution": health["distribution"],
            "top_risks": risk["rows"][:8], "top_signals": risk["signals"][:10],
            "risk_summary": risk["summary"],
            "cohort_averages": cohorts["monthly"]["averages"],
            "cohort_summary": cohorts["monthly"]["summary"],
            "cohorts_kinds": {"monthly": cohorts["monthly"]["summary"],
                              "weekly": cohorts["weekly"]["summary"]},
            "runs_summary": runs["summary"], "grade_labels": health["grade_labels"],
            "rfm_segment_labels": health["rfm_segment_labels"],
        })

    # ---------- 계정 ----------
    def _h_accounts_list(self, conn, query, body, raw, match):
        grade, sort = query.get("grade"), query.get("sort") or "health_asc"
        if grade and grade not in {"HEALTHY", "WATCH", "AT_RISK", "CRITICAL"}:
            raise ApiError(400, "invalid_param", "등급 값이 올바르지 않습니다.")
        if sort not in {"health_asc", "health_desc", "mrr_desc", "mrr_asc", "name"}:
            raise ApiError(400, "invalid_param", "정렬 값이 올바르지 않습니다.")
        params = self._params_from(conn, query=query)
        health = scoring.build_health_report(conn, params)
        items = list(health["rows"])
        if grade:
            items = [x for x in items if x.get("health_grade") == grade]
        for key in ("segment", "plan", "rfm_segment"):
            value = query.get(key)
            if value:
                items = [x for x in items if str(x.get(key, "")).lower() == value.lower()]
        q = (query.get("q") or "").lower()
        if q:
            items = [x for x in items if q in str(x.get("name", "")).lower()
                     or q in str(x.get("account_code", "")).lower()]
        sorters = {
            "health_asc": lambda x: (x.get("health_score", 0), -x.get("mrr", 0), x.get("account_code", "")),
            "health_desc": lambda x: (-x.get("health_score", 0), x.get("account_code", "")),
            "mrr_desc": lambda x: (-x.get("mrr", 0), x.get("account_code", "")),
            "mrr_asc": lambda x: (x.get("mrr", 0), x.get("account_code", "")),
            "name": lambda x: x.get("name", ""),
        }
        items.sort(key=sorters[sort])
        self._send_json(200, {"today": health["today"], "generated_at": health["generated_at"],
                              "params": params, "items": items, "total": len(items),
                              "summary": health["summary"], "distribution": health["distribution"],
                              "grade_labels": health["grade_labels"],
                              "rfm_segment_labels": health["rfm_segment_labels"]})

    def _h_accounts_create(self, conn, query, body, raw, match):
        if not str(body.get("name") or "").strip():
            raise ApiError(422, "validation_error", "고객명이 필요합니다.")
        try:
            acc = db.create_account(conn, body)
        except ValueError as exc:
            raise ApiError(422, "validation_error", str(exc), details=[str(exc)])
        db.log_audit(conn, "api", "account_create", "account", acc["account_code"], acc["name"])
        conn.commit()
        self._send_json(201, {"item": acc})

    def _account_detail(self, conn, account_id: int) -> dict:
        acc = db.get_account(conn, account_id)
        if acc is None:
            raise ApiError(404, "not_found", "고객 계정을 찾을 수 없습니다.")
        today = db.today_kst()
        params = scoring.saved_params(conn)
        series = db.get_usage_series(conn, account_id, 180, today)
        invoices, tickets = db.list_invoices(conn, account_id), db.list_tickets(conn, account_id)
        milestones, users = db.list_milestones(conn, account_id), db.list_users(conn, account_id)
        health = scoring.compute_health(acc, series, invoices, users, milestones, tickets, today, params)
        risk = signals.build_risk(conn, params, today)
        return {
            "item": acc, "health": health, "usage_series": series, "invoices": invoices,
            "tickets": tickets, "milestones": milestones, "users": users,
            "signals": [s for s in risk["signals"] if s["account_id"] == account_id],
            "runs": playbooks.runs_overview(conn, None, account_id, today)["items"],
            "today": today,
        }

    def _h_accounts_detail(self, conn, query, body, raw, match):
        self._send_json(200, self._account_detail(conn, int(match.group(1))))

    def _h_accounts_update(self, conn, query, body, raw, match):
        account_id = int(match.group(1))
        if db.get_account(conn, account_id) is None:
            raise ApiError(404, "not_found", "고객 계정을 찾을 수 없습니다.")
        try:
            updated = db.update_account(conn, account_id, body)
        except KeyError:
            raise ApiError(404, "not_found", "고객 계정을 찾을 수 없습니다.")
        except ValueError as exc:
            raise ApiError(422, "validation_error", str(exc), details=[str(exc)])
        db.log_audit(conn, "api", "account_update", "account", updated["account_code"], updated["name"])
        conn.commit()
        self._send_json(200, {"item": updated})

    def _h_accounts_delete(self, conn, query, body, raw, match):
        account_id = int(match.group(1))
        acc = db.get_account(conn, account_id)
        if acc is None:
            raise ApiError(404, "not_found", "고객 계정을 찾을 수 없습니다.")
        db.delete_account(conn, account_id)
        db.log_audit(conn, "api", "account_delete", "account", acc["account_code"], acc["name"])
        conn.commit()
        self._send_json(200, {"ok": True, "deleted": account_id})

    # ---------- 코호트·시그널·위험군 ----------
    def _h_cohorts(self, conn, query, body, raw, match):
        periods = self._int_query(query, "periods", 12)
        if not 2 <= periods <= 18:
            raise ApiError(400, "invalid_param", "기간 수는 2에서 18 사이여야 합니다.")
        res = cohort.cohort_analysis(conn, periods)
        self._send_json(200, {"today": res["today"], "generated_at": res["generated_at"],
                              "monthly": res["monthly"], "weekly": res["weekly"]})

    def _h_signals_list(self, conn, query, body, raw, match):
        severity, code = query.get("severity"), query.get("signal_code")
        acknowledged = self._int_query(query, "acknowledged", None)
        account_id = self._int_query(query, "account_id", None)
        if severity and severity not in {"CRITICAL", "HIGH", "MEDIUM", "LOW"}:
            raise ApiError(400, "invalid_param", "심각도 값이 올바르지 않습니다.")
        if acknowledged is not None and acknowledged not in (0, 1):
            raise ApiError(400, "invalid_param", "확인 여부 값이 올바르지 않습니다.")
        if code and code not in signals.SIGNAL_CODES:
            raise ApiError(400, "invalid_param", "시그널 코드가 올바르지 않습니다.")
        params = self._params_from(conn, query=query)
        risk = signals.build_risk(conn, params, None)
        saved = {(s["account_id"], s["signal_code"]): s for s in db.list_signals(conn)}
        items = []
        for signal in risk["signals"]:
            item = dict(signal)
            row = saved.get((item["account_id"], item["signal_code"]))
            item["id"] = row["id"] if row else None
            item["acknowledged"] = row["acknowledged"] if row else 0
            items.append(item)
        if severity:
            items = [x for x in items if x.get("severity") == severity]
        if code:
            items = [x for x in items if x.get("signal_code") == code]
        if account_id is not None:
            items = [x for x in items if x.get("account_id") == account_id]
        if acknowledged is not None:
            items = [x for x in items if x.get("acknowledged") == acknowledged]
        self._send_json(200, {"today": risk["today"], "generated_at": risk["generated_at"],
                              "items": items, "total": len(items), "summary": risk["summary"],
                              "signal_labels": signals.SIGNAL_CODES,
                              "severity_points": signals.SEVERITY_POINTS})

    def _h_signals_run(self, conn, query, body, raw, match):
        params = self._params_from(conn, body=body if body else None)
        res = signals.run_risk_analysis(conn, params, None, actor="api")
        self._send_json(200, {"saved": res["saved"], "today": res["today"],
                              "generated_at": res["generated_at"], "summary": res["summary"],
                              "rows": res["rows"], "signals": res["signals"], "params": res["params"]})

    def _h_signals_ack(self, conn, query, body, raw, match):
        signal_id = int(match.group(1))
        try:
            ack = int(body.get("acknowledged", 1))
        except (TypeError, ValueError):
            raise ApiError(400, "invalid_param", "확인 여부 값이 올바르지 않습니다.")
        if ack not in (0, 1):
            raise ApiError(400, "invalid_param", "확인 여부 값이 올바르지 않습니다.")
        try:
            db.ack_signal(conn, signal_id, ack)
        except KeyError:
            raise ApiError(404, "not_found", "시그널을 찾을 수 없습니다.")
        db.log_audit(conn, "api", "signal_ack", "signal", str(signal_id), f"acknowledged={ack}")
        conn.commit()
        self._send_json(200, {"item": db.get_signal(conn, signal_id)})

    def _h_risk(self, conn, query, body, raw, match):
        tier, code = query.get("tier"), query.get("signal_code")
        if tier and tier not in {"CRITICAL", "HIGH", "MEDIUM", "LOW", "HEALTHY"}:
            raise ApiError(400, "invalid_param", "위험 등급 값이 올바르지 않습니다.")
        if code and code not in signals.SIGNAL_CODES:
            raise ApiError(400, "invalid_param", "시그널 코드가 올바르지 않습니다.")
        params = self._params_from(conn, query=query)
        risk = signals.build_risk(conn, params, None)
        items = list(risk["rows"])
        if tier:
            items = [x for x in items if x.get("tier") == tier]
        if code:
            items = [x for x in items if code in x.get("signal_codes", [])]
        self._send_json(200, {"today": risk["today"], "generated_at": risk["generated_at"],
                              "items": items, "total": len(items), "summary": risk["summary"],
                              "params": risk["params"]})

    # ---------- 플레이북 ----------
    @staticmethod
    def _with_signal_label(item: dict) -> dict:
        item = dict(item)
        item.setdefault("signal_label",
                        signals.SIGNAL_CODES.get(item.get("trigger_signal"), item.get("trigger_signal")))
        return item

    def _h_playbooks_list(self, conn, query, body, raw, match):
        items = playbooks.list_playbooks(conn)
        if not items:
            playbooks.seed_playbooks(conn)
            conn.commit()
            items = playbooks.list_playbooks(conn)
        items = [self._with_signal_label(x) for x in items]
        self._send_json(200, {"items": items, "total": len(items)})

    def _h_playbooks_patch(self, conn, query, body, raw, match):
        playbook_id = int(match.group(1))
        if "active" not in body:
            raise ApiError(400, "invalid_param", "활성 상태가 필요합니다.")
        pb = db.get_playbook(conn, playbook_id)
        if pb is None:
            raise ApiError(404, "not_found", "플레이북을 찾을 수 없습니다.")
        active = 1 if body.get("active") else 0
        db.update_playbook(conn, playbook_id, {"active": active})
        db.log_audit(conn, "api", "playbook_update", "playbook", pb["code"], f"active={active}")
        conn.commit()
        self._send_json(200, {"item": self._with_signal_label(db.get_playbook(conn, playbook_id))})

    def _h_playbook_runs(self, conn, query, body, raw, match):
        status = query.get("status") or None
        account_id = self._int_query(query, "account_id", None)
        if status and status not in playbooks.RUN_STATUSES:
            raise ApiError(400, "invalid_param", "실행 상태 값이 올바르지 않습니다.")
        res = playbooks.runs_overview(conn, status, account_id, None)
        self._send_json(200, {"items": res["items"], "total": res["total"],
                              "summary": res["summary"], "today": res["today"],
                              "status_labels": res["status_labels"],
                              "transitions": res["transitions"]})

    def _h_playbooks_auto_assign(self, conn, query, body, raw, match):
        params = self._params_from(conn, body=body if body else None)
        res = playbooks.auto_assign(conn, params, None, actor="api")
        self._send_json(200, {"created": res["created"], "skipped": res["skipped"],
                              "unmatched": res["unmatched"], "items": res["items"],
                              "today": res["today"]})

    def _h_playbook_run_detail(self, conn, query, body, raw, match):
        det = playbooks.run_detail(conn, int(match.group(1)))
        if det is None:
            raise ApiError(404, "not_found", "플레이북 실행을 찾을 수 없습니다.")
        self._send_json(200, {"item": det["item"], "activity": det["activity"],
                              "status_labels": playbooks.STATUS_LABELS})

    def _h_playbook_run_patch(self, conn, query, body, raw, match):
        run_id = int(match.group(1))
        if db.get_run(conn, run_id) is None:
            raise ApiError(404, "not_found", "플레이북 실행을 찾을 수 없습니다.")
        status = body.get("status")
        try:
            if status:
                playbooks.transition_run(
                    conn, run_id, str(status), str(body.get("note") or ""),
                    actor="api", assigned_to=body.get("assigned_to"))
            else:
                fields = {k: body[k] for k in ("assigned_to", "due_date", "note") if k in body}
                if not fields:
                    raise ApiError(400, "invalid_param", "변경할 필드가 필요합니다.")
                playbooks.update_run_fields(conn, run_id, fields, actor="api")
        except ValueError as exc:
            text = str(exc)
            if text == "invalid_transition":
                raise ApiError(409, "invalid_transition", "현재 상태에서 허용되지 않는 전이입니다.")
            raise ApiError(422, "validation_error", "실행 변경 값이 올바르지 않습니다.")
        self._send_json(200, {"item": db.get_run(conn, run_id),
                              "activity": db.list_run_activity(conn, run_id)})

    # ---------- CSV 가져오기 ----------
    def _import(self, conn, kind: str, raw: bytes):
        parser = getattr(parsers, f"parse_{kind}_csv")
        parsed = parser(raw)
        errors, inserted, updated, created_accounts = list(parsed["errors"]), 0, 0, []
        for row in parsed["rows"]:
            try:
                if kind == "accounts":
                    code = row.get("account_code") or ""
                    existing = db.get_account_by_code(conn, code) if code else None
                    if existing:
                        values = {k: v for k, v in row.items() if v != "" and v is not None}
                        db.update_account(conn, existing["id"], values)
                        updated += 1
                    else:
                        acc = db.create_account(conn, row)
                        created_accounts.append(acc["account_code"])
                        inserted += 1
                    continue
                acc = db.get_account_by_code(conn, row["account_code"])
                if acc is None:
                    errors.append({"row": 0, "field": "account_code",
                                   "message": f"알 수 없는 계정: {row['account_code']}"})
                    continue
                if kind == "usage":
                    exists = conn.execute(
                        "SELECT 1 FROM usage_daily WHERE account_id=? AND usage_date=?",
                        (acc["id"], row["usage_date"])).fetchone()
                    db.upsert_usage_daily(conn, acc["id"], row["usage_date"], row["active_seats"],
                                          row["sessions"], row["key_actions"], row.get("api_calls", 0))
                    updated, inserted = updated + bool(exists), inserted + (not exists)
                elif kind == "invoices":
                    _, created = db.upsert_invoice(conn, acc["id"], row)
                    inserted, updated = inserted + created, updated + (not created)
                elif kind == "tickets":
                    _, created = db.upsert_ticket(conn, acc["id"], row)
                    inserted, updated = inserted + created, updated + (not created)
                elif kind == "milestones":
                    exists = conn.execute(
                        "SELECT 1 FROM onboarding_milestones WHERE account_id=? AND milestone_code=?",
                        (acc["id"], row["milestone_code"])).fetchone()
                    db.upsert_milestone(conn, acc["id"], row)
                    updated, inserted = updated + bool(exists), inserted + (not exists)
                elif kind == "users":
                    existing = [u for u in db.list_users(conn, acc["id"]) if u["name"] == row["name"]]
                    if existing:
                        db.update_user(conn, existing[0]["id"], row)
                        updated += 1
                    else:
                        db.create_user(conn, acc["id"], row)
                        inserted += 1
            except (ValueError, KeyError) as exc:
                errors.append({"row": 0, "field": "account_code", "message": str(exc)})
        db.log_audit(conn, "api", f"import_{kind}", "data", "",
                     f"rows={parsed['total_rows']}; inserted={inserted}; updated={updated}; errors={len(errors)}")
        conn.commit()
        self._send_json(200, {"ok": True, "encoding": parsed["encoding"],
                              "total_rows": parsed["total_rows"], "inserted": inserted,
                              "updated": updated, "errors": errors,
                              "header_map": parsed["header_map"],
                              "created_accounts": created_accounts})

    def _h_import_accounts(self, conn, query, body, raw, match): self._import(conn, "accounts", raw)
    def _h_import_usage(self, conn, query, body, raw, match): self._import(conn, "usage", raw)
    def _h_import_invoices(self, conn, query, body, raw, match): self._import(conn, "invoices", raw)
    def _h_import_tickets(self, conn, query, body, raw, match): self._import(conn, "tickets", raw)
    def _h_import_milestones(self, conn, query, body, raw, match): self._import(conn, "milestones", raw)
    def _h_import_users(self, conn, query, body, raw, match): self._import(conn, "users", raw)

    # ---------- 내보내기·샘플 ----------
    def _download(self, data: bytes, content_type: str, filename: str, inline=False):
        disposition = "inline" if inline else "attachment"
        self._send_bytes(200, data, content_type,
                         {"Content-Disposition": f'{disposition}; filename="{filename}"'})

    def _h_export_accounts_csv(self, conn, query, body, raw, match):
        health = scoring.build_health_report(conn, scoring.saved_params(conn))
        self._download(exporter.accounts_csv_bytes(health), CSV_TYPE, "churnguard_accounts.csv")

    def _h_export_signals_csv(self, conn, query, body, raw, match):
        risk = signals.build_risk(conn, scoring.saved_params(conn), None)
        self._download(exporter.signals_csv_bytes(risk["signals"]), CSV_TYPE, "churnguard_signals.csv")

    def _h_export_cohorts_monthly_csv(self, conn, query, body, raw, match):
        res = cohort.cohort_analysis(conn, 12)
        self._download(exporter.cohort_csv_bytes(res["monthly"]), CSV_TYPE,
                       "churnguard_cohorts_monthly.csv")

    def _h_export_cohorts_weekly_csv(self, conn, query, body, raw, match):
        res = cohort.cohort_analysis(conn, 12)
        self._download(exporter.cohort_csv_bytes(res["weekly"]), CSV_TYPE,
                       "churnguard_cohorts_weekly.csv")

    def _h_export_playbook_runs_csv(self, conn, query, body, raw, match):
        runs = playbooks.runs_overview(conn, None, None, None)
        self._download(exporter.runs_csv_bytes(runs["items"]), CSV_TYPE,
                       "churnguard_playbook_runs.csv")

    def _report_context(self, conn):
        params = scoring.saved_params(conn)
        health = scoring.build_health_report(conn, params)
        risk = signals.build_risk(conn, params, health["today"])
        cohorts = cohort.cohort_analysis(conn, 12, health["today"])
        runs = playbooks.runs_overview(conn, None, None, health["today"])
        return health, risk, cohorts, runs

    def _h_export_workbook_xlsx(self, conn, query, body, raw, match):
        health, risk, cohorts, runs = self._report_context(conn)
        data = exporter.workbook_bytes(health, risk, cohorts, runs, db.list_audit(conn, 200))
        self._download(data, XLSX_TYPE, "churnguard_workbook.xlsx")

    def _h_export_runs_xlsx(self, conn, query, body, raw, match):
        runs = playbooks.runs_overview(conn, None, None, None)
        self._download(exporter.runs_workbook_bytes(runs["items"]), XLSX_TYPE,
                       "churnguard_playbook_runs.xlsx")

    def _h_export_report_html(self, conn, query, body, raw, match):
        health, risk, cohorts, runs = self._report_context(conn)
        context = {"today": health["today"], "generated_at": health["generated_at"],
                   "health_report": health, "risk": risk, "cohorts": cohorts,
                   "runs_overview": runs, "version": VERSION}
        self._download(exporter.build_report_html(context).encode("utf-8"),
                       "text/html; charset=utf-8", "churnguard_report.html", inline=True)

    def _h_export_account_report_html(self, conn, query, body, raw, match):
        detail = self._account_detail(conn, int(match.group(1)))
        filename = f"churnguard_{detail['item']['account_code']}.html"
        self._download(exporter.account_report_html(detail).encode("utf-8"),
                       "text/html; charset=utf-8", filename, inline=True)

    def _h_sample_accounts_csv(self, conn, query, body, raw, match):
        self._download(sample_data.sample_accounts_csv_bytes(), CSV_TYPE,
                       "churnguard_sample_accounts.csv")

    def _h_sample_usage_csv(self, conn, query, body, raw, match):
        self._download(sample_data.sample_usage_csv_bytes(), CSV_TYPE,
                       "churnguard_sample_usage.csv")

    def _h_sample_invoices_csv(self, conn, query, body, raw, match):
        self._download(sample_data.sample_invoices_csv_bytes(), CSV_TYPE,
                       "churnguard_sample_invoices.csv")

    # ---------- 감사·파라미터 ----------
    def _h_audit(self, conn, query, body, raw, match):
        limit = self._int_query(query, "limit", 100)
        limit = max(1, min(500, limit))
        self._send_json(200, {"items": db.list_audit(conn, limit)})

    def _h_params_update(self, conn, query, body, raw, match):
        norm = scoring.normalize_params(body)
        db.set_setting(conn, "last_params", json.dumps(norm, ensure_ascii=False))
        db.log_audit(conn, "api", "params_update", "settings", "last_params", "")
        conn.commit()
        self._send_json(200, {"params": norm})


def make_server(host: str = "127.0.0.1", port: int = 8797,
                db_path: str = "churnguard.db") -> ThreadingHTTPServer:
    """데이터베이스를 초기화하고 루프백 서버 객체를 만든다."""
    db.init_db(db_path).close()
    server = ThreadingHTTPServer((host, port), Handler)
    server.db_path = db_path
    server.daemon_threads = True
    return server


def main(argv=None):
    parser = argparse.ArgumentParser(description="ChurnGuard 로컬 서버")
    parser.add_argument("--host", default=os.environ.get("CHURNGUARD_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int,
                        default=int(os.environ.get("CHURNGUARD_PORT", "8797")))
    parser.add_argument("--db", default=os.environ.get("CHURNGUARD_DB", "churnguard.db"))
    args = parser.parse_args(argv)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        print("루프백 주소(127.0.0.1)에서만 실행할 수 있습니다.", file=sys.stderr)
        sys.exit(2)
    server = make_server(args.host, args.port, args.db)
    print(f"ChurnGuard {VERSION}: http://{args.host}:{server.server_address[1]}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
