"""LedgerGuard HTTP server — stdlib only (no FastAPI/uvicorn dependency).

Serves the single-page console (frontend/) and a JSON REST API backed by
SQLite. Binds to localhost by default. Run:

    python3 backend/server.py --port 8765
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import re
import sys
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend import __version__, classifier, db, engine, exporter  # noqa: E402
from backend.compliance import DISCLAIMER  # noqa: E402

MAX_BODY = 10 * 1024 * 1024  # 10 MB
STATIC_FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
}


def default_config() -> dict:
    return {
        "host": "127.0.0.1", "port": 8765, "db_path": "data/ledgerguard.db",
        "llm": {"base_url": "", "model": "", "api_key_env": "LG_LLM_API_KEY"},
    }


def load_config(path: str | None = None) -> dict:
    cfg = default_config()
    candidates = [path] if path else [os.environ.get("LEDGERGUARD_CONFIG"), str(ROOT / "config.json")]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            try:
                loaded = json.loads(Path(candidate).read_text(encoding="utf-8"))
                for k, v in loaded.items():
                    if k == "llm" and isinstance(v, dict):
                        cfg["llm"].update(v)
                    else:
                        cfg[k] = v
            except (ValueError, OSError):
                pass
            break
    if os.environ.get("LEDGERGUARD_PORT"):
        cfg["port"] = int(os.environ["LEDGERGUARD_PORT"])
    if os.environ.get("LEDGERGUARD_HOST"):
        cfg["host"] = os.environ["LEDGERGUARD_HOST"]
    if os.environ.get("LEDGERGUARD_DB"):
        cfg["db_path"] = os.environ["LEDGERGUARD_DB"]
    return cfg


def _template_draft(finding: dict | None, txn: dict | None, workspace: dict) -> str:
    if finding:
        return (
            "[소명 요청 초안 — 자동 생성]\n"
            f"제목: {finding.get('title', '')} 관련 확인 요청\n\n"
            "안녕하세요. 회계 검토 과정에서 아래 거래가 확인되어 연락드립니다.\n\n"
            f"- 검토 항목: {finding.get('code', '')} {finding.get('title', '')}\n"
            f"- 확인 사유: {finding.get('reason', '')}\n"
            f"- 권고 조치: {finding.get('recommendation', '')}\n\n"
            "해당 거래의 업무 목적, 사용 내역(참석자·품목 등), 관련 증빙(영수증·세금계산서·품의서)을 "
            "3영업일 이내에 회신해 주시기 바랍니다.\n\n"
            "(본 문구는 내부 검토 보조를 위한 자동 초안이며 발송 전 담당자 확인이 필요합니다.)"
        )
    if txn:
        return (
            "[소명·확인 요청 초안 — 자동 생성]\n"
            f"제목: {txn.get('txn_date', '')} {txn.get('merchant', '')} {int(txn.get('amount') or 0):,}원 거래 확인 요청\n\n"
            "안녕하세요. 회계 검토 과정에서 아래 거래에 대한 확인(소명)이 필요하여 연락드립니다.\n\n"
            f"- 일자: {txn.get('txn_date', '')} {txn.get('txn_time', '')}\n"
            f"- 거래처: {txn.get('merchant', '')}\n"
            f"- 금액: {int(txn.get('amount') or 0):,}원\n"
            f"- 분류: {txn.get('account_name', '')} (신뢰도 {float(txn.get('confidence') or 0):.2f})\n"
            f"- 검토 사유: {txn.get('class_reason', '')}\n\n"
            "업무 목적과 증빙 자료를 3영업일 이내에 회신해 주시기 바랍니다.\n\n"
            "(본 문구는 내부 검토 보조를 위한 자동 초안이며 발송 전 담당자 확인이 필요합니다.)"
        )
    return "[초안] 대상 거래 또는 이슈를 지정해 주세요."


def build_llm_draft(conn, workspace_id: str, payload: dict, config: dict) -> dict:
    workspace = db.get_workspace(conn, workspace_id)
    if not workspace:
        raise KeyError("워크스페이스를 찾을 수 없습니다.")
    finding = None
    txn = None
    if payload.get("finding_id"):
        row = conn.execute("SELECT * FROM findings WHERE workspace_id=? AND id=?",
                           (workspace_id, payload["finding_id"])).fetchone()
        if not row:
            raise KeyError("이슈를 찾을 수 없습니다.")
        finding = dict(row)
    elif payload.get("txn_id"):
        row = conn.execute("SELECT * FROM transactions WHERE workspace_id=? AND id=?",
                           (workspace_id, payload["txn_id"])).fetchone()
        if not row:
            raise KeyError("거래를 찾을 수 없습니다.")
        txn = db.row_to_txn(row)
    else:
        raise ValueError("finding_id 또는 txn_id가 필요합니다.")

    template = _template_draft(finding, txn, workspace)
    llm = config.get("llm") or {}
    base_url = str(llm.get("base_url") or "").strip()
    model = str(llm.get("model") or "").strip()
    api_key = os.environ.get(str(llm.get("api_key_env") or "LG_LLM_API_KEY"), "").strip()
    if not (base_url and model and api_key):
        return {"mode": "template", "draft": template, "model": None}

    import urllib.request

    context = finding or txn or {}
    prompt = (
        "다음 회계 검토 항목에 대해 거래처/담당자에게 보낼 정중한 한국어 소명 요청 초안을 6~10줄로 작성하세요. "
        "과장·법적 단정 없이 사실 확인 중심으로.\n\n" + json.dumps(context, ensure_ascii=False)[:4000]
    )
    body = json.dumps({
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 600, "stream": False,
    }).encode("utf-8")
    req = urllib.request.Request(
        base_url.rstrip("/") + "/chat/completions", data=body,
        headers={"Authorization": "Bearer " + api_key, "Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        content = data.get("choices", [{}])[0].get("message", {}).get("content", "").strip()
        if not content:
            raise ValueError("빈 응답")
        return {"mode": "llm", "draft": content, "model": model}
    except Exception as exc:  # fall back to deterministic template
        return {"mode": "template_fallback", "draft": template, "model": model, "error": str(exc)[:200]}


class LedgerHandler(BaseHTTPRequestHandler):
    server_version = "LedgerGuard/" + __version__
    protocol_version = "HTTP/1.1"
    db_path = "data/ledgerguard.db"
    config: dict = {}

    # -- helpers ---------------------------------------------------------
    def log_message(self, fmt, *args):  # keep stdout quiet for tests
        return

    def _headers(self, content_type: str, length: int, extra: dict | None = None):
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        for k, v in SECURITY_HEADERS.items():
            self.send_header(k, v)
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)

    def _send_json(self, status: int, obj):
        data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._headers("application/json; charset=utf-8", len(data), {"Cache-Control": "no-store"})
        self.end_headers()
        self.wfile.write(data)

    def _send_bytes(self, status: int, data: bytes, content_type: str, extra: dict | None = None):
        self.send_response(status)
        self._headers(content_type, len(data), extra)
        self.end_headers()
        self.wfile.write(data)

    def _send_error_json(self, status: int, message: str):
        self._send_json(status, {"error": message})

    def _read_body(self) -> dict:
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length > MAX_BODY:
            raise ValueError("요청 본문이 너무 큽니다(최대 10MB).")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise ValueError("JSON 본문을 해석할 수 없습니다.")
        if not isinstance(data, dict):
            raise ValueError("JSON 객체가 필요합니다.")
        return data

    def _conn(self):
        conn = db.connect(self.db_path)
        return conn

    # -- routing ---------------------------------------------------------
    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PATCH(self):
        self._dispatch("PATCH")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method: str):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)
        try:
            if not path.startswith("/api/"):
                if method == "GET":
                    self._serve_static(path)
                else:
                    self._send_error_json(405, "Method Not Allowed")
                return

            parts = [unquote(p) for p in path.strip("/").split("/")]  # e.g. ["api","workspaces",id,...]

            if method == "GET" and path == "/api/health":
                self._send_json(200, {"status": "ok", "version": __version__, "time": db.now_iso()})
                return
            if method == "GET" and path == "/api/meta":
                self._send_json(200, {
                    "version": __version__,
                    "accounts": classifier.chart_of_accounts(),
                    "vat_labels": classifier.VAT_LABELS,
                    "review_statuses": list(db.REVIEW_STATUSES),
                    "checklist_statuses": list(db.CHECKLIST_STATUSES),
                    "sources": [{"key": k, "label": v} for k, v in {"card": "법인카드 명세", "bank": "통장 입출금", "invoice": "증빙(세금계산서·영수증)"}.items()],
                    "disclaimer": DISCLAIMER,
                    "max_upload_mb": MAX_BODY // (1024 * 1024),
                })
                return

            conn = self._conn()
            try:
                self._handle_api(method, parts, query, conn)
            finally:
                conn.close()
        except KeyError as exc:
            self._send_error_json(404, str(exc).strip("'"))
        except ValueError as exc:
            self._send_error_json(400, str(exc))
        except Exception:
            traceback.print_exc()
            self._send_error_json(500, "서버 내부 오류가 발생했습니다.")

    def _serve_static(self, path: str):
        entry = STATIC_FILES.get(path)
        if not entry:
            self._send_error_json(404, "Not Found")
            return
        filename, content_type = entry
        file_path = ROOT / "frontend" / filename
        if not file_path.is_file():
            self._send_error_json(404, "Frontend 파일이 없습니다.")
            return
        data = file_path.read_bytes()
        extra = {"Cache-Control": "no-cache"}
        if filename == "index.html":
            # Allow the external app.js / styles.css and favicon only.
            pass
        self._send_bytes(200, data, content_type, extra)

    def _handle_api(self, method: str, parts: list[str], query: dict, conn):
        # /api/workspaces
        if parts == ["api", "workspaces"] and method == "GET":
            self._send_json(200, {"workspaces": db.list_workspaces(conn)})
            return
        if parts == ["api", "workspaces"] and method == "POST":
            body = self._read_body()
            name = str(body.get("name", "")).strip()[:120]
            if not name:
                raise ValueError("워크스페이스 이름을 입력하세요.")
            ws_id = db.create_workspace(conn, name, str(body.get("period_start", ""))[:10], str(body.get("period_end", ""))[:10])
            self._send_json(201, {"workspace": db.get_workspace(conn, ws_id)})
            return

        if parts == ["api", "demo", "load"] and method == "POST":
            result = engine.load_demo(conn)
            ws = db.get_workspace(conn, result["workspace_id"])
            self._send_json(200, {"workspace": ws, "created": result["created"]})
            return

        if parts == ["api", "rules"]:
            if method == "GET":
                self._send_json(200, {"rules": db.list_rules(conn)})
                return
            if method == "POST":
                rule = engine.add_rule(conn, self._read_body())
                self._send_json(201, {"rule": rule})
                return
        if len(parts) == 3 and parts[:2] == ["api", "rules"]:
            rule_id = parts[2]
            if method == "PATCH":
                rule = engine.update_rule(conn, rule_id, self._read_body())
                self._send_json(200, {"rule": rule})
                return
            if method == "DELETE":
                engine.delete_rule(conn, rule_id)
                self._send_json(200, {"deleted": rule_id})
                return

        if len(parts) >= 3 and parts[1] == "workspaces":
            ws_id = parts[2]
            workspace = db.get_workspace(conn, ws_id)
            if not workspace:
                raise KeyError("워크스페이스를 찾을 수 없습니다.")
            sub = parts[3:]

            if sub == ["upload"] and method == "POST":
                body = self._read_body()
                source = str(body.get("source", "")).strip()
                filename = str(body.get("filename", "upload.csv")).strip()[:200] or "upload.csv"
                if source not in ("card", "bank", "invoice"):
                    raise ValueError("source는 card / bank / invoice 중 하나여야 합니다.")
                if body.get("content_base64"):
                    try:
                        raw = base64.b64decode(body["content_base64"].split(",")[-1])
                    except (ValueError, TypeError):
                        raise ValueError("파일 내용(base64)을 해석할 수 없습니다.")
                elif body.get("content_text") is not None:
                    raw = str(body["content_text"]).encode("utf-8")
                else:
                    raise ValueError("파일 내용이 비어 있습니다.")
                result = engine.ingest_bytes(conn, ws_id, source, filename, raw)
                self._send_json(200, {"workspace_id": ws_id, **result})
                return

            if sub == ["summary"] and method == "GET":
                self._send_json(200, {"summary": engine.get_summary(conn, ws_id), "workspace": workspace})
                return

            if sub == ["transactions"] and method == "GET":
                txns = engine.list_transactions(
                    conn, ws_id,
                    source=(query.get("source", [""])[0] or ""),
                    account=(query.get("account", [""])[0] or ""),
                    status=(query.get("status", [""])[0] or ""),
                    severity=(query.get("severity", [""])[0] or ""),
                    q=(query.get("q", [""])[0] or "").strip()[:80],
                )
                self._send_json(200, {"transactions": txns, "count": len(txns)})
                return

            if len(sub) == 2 and sub[0] == "transactions" and method == "PATCH":
                txn = engine.update_transaction(conn, ws_id, sub[1], self._read_body())
                self._send_json(200, {"transaction": txn})
                return

            if sub == ["findings"] and method == "GET":
                findings = engine.list_findings(
                    conn, ws_id,
                    severity=(query.get("severity", [""])[0] or ""),
                    status=(query.get("status", [""])[0] or ""),
                )
                self._send_json(200, {"findings": findings, "count": len(findings)})
                return

            if len(sub) == 2 and sub[0] == "findings" and method == "PATCH":
                finding = engine.update_finding(conn, ws_id, sub[1], self._read_body())
                self._send_json(200, {"finding": finding, "summary": engine.get_summary(conn, ws_id)})
                return

            if sub == ["reconciliations"] and method == "GET":
                recons = engine.list_reconciliations(conn, ws_id)
                self._send_json(200, {"reconciliations": recons, "count": len(recons)})
                return

            if sub == ["compliance"] and method == "GET":
                self._send_json(200, engine.get_compliance(conn, ws_id))
                return

            if len(sub) == 2 and sub[0] == "checklist" and method == "PATCH":
                item = engine.update_checklist_item(conn, ws_id, sub[1], self._read_body())
                self._send_json(200, {"item": item})
                return

            if sub == ["reclassify"] and method == "POST":
                count = engine.reclassify_workspace(conn, ws_id)
                stats = engine.reconcile_and_audit(conn, ws_id)
                db.log_action(conn, ws_id, "reclassify", f"{count}건 재분류", actor="user")
                conn.commit()
                self._send_json(200, {"reclassified": count, **stats, "summary": engine.get_summary(conn, ws_id)})
                return

            if sub == ["overrides"] and method == "GET":
                self._send_json(200, {"overrides": db.list_overrides(conn, ws_id)})
                return

            if len(sub) == 2 and sub[0] == "overrides" and method == "DELETE":
                engine.delete_override(conn, ws_id, sub[1])
                self._send_json(200, {"deleted": sub[1]})
                return

            if sub == ["audit-log"] and method == "GET":
                self._send_json(200, {"log": engine.get_audit_log(conn, ws_id)})
                return

            if sub == ["llm", "draft"] and method == "POST":
                self._send_json(200, build_llm_draft(conn, ws_id, self._read_body(), self.config))
                return

            if sub == ["export"] and method == "GET":
                self._handle_export(conn, ws_id, query)
                return

        self._send_error_json(404, "API 엔드포인트를 찾을 수 없습니다.")

    def _handle_export(self, conn, ws_id: str, query: dict):
        fmt = (query.get("format", ["csv"])[0] or "csv").lower()
        kind = (query.get("kind", ["journal"])[0] or "journal").lower()
        data = engine.get_report_data(conn, ws_id)
        txns = data["txns"]
        if fmt == "html":
            html_text = exporter.export_html_report(
                data["workspace"], data["summary"], txns, data["findings"],
                data["reconciliations"], data["checklist"], data["vat"], data["withholding"],
            )
            self._send_bytes(200, html_text.encode("utf-8"), "text/html; charset=utf-8",
                             {"Content-Disposition": "inline; filename=\"ledgerguard_audit_report.html\""})
            return
        if fmt == "xlsx":
            blob = exporter.export_xlsx(
                data["workspace"], data["summary"], txns, data["findings"],
                data["reconciliations"], data["checklist"],
            )
            self._send_bytes(
                200, blob,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                {"Content-Disposition": "attachment; filename=\"ledgerguard_workbook.xlsx\""},
            )
            return
        if fmt == "csv":
            if kind == "journal":
                blob = exporter.to_csv_bytes(exporter.journal_columns(), exporter.journal_rows(txns))
            elif kind == "findings":
                blob = exporter.to_csv_bytes(exporter.findings_columns(), exporter.findings_rows(data["findings"]))
            elif kind == "reconciliation":
                blob = exporter.to_csv_bytes(exporter.recon_columns(), exporter.recon_rows(data["reconciliations"]))
            elif kind == "checklist":
                blob = exporter.to_csv_bytes(exporter.checklist_columns(), exporter.checklist_rows(data["checklist"]))
            elif kind == "vat":
                cols = [("txn_date", "일자"), ("merchant", "거래처"), ("account_code", "계정코드"),
                        ("account_name", "계정과목"), ("amount", "금액"), ("vat_amount", "세액"),
                        ("treatment_label", "처리"), ("note", "비고")]
                blob = exporter.to_csv_bytes(cols, data["vat"])
            elif kind == "withholding":
                cols = [("txn_date", "일자"), ("merchant", "거래처"), ("income_type", "소득유형"),
                        ("rate_label", "세율"), ("base_amount", "지급액"), ("estimated_tax", "예상세액"),
                        ("note", "비고")]
                blob = exporter.to_csv_bytes(cols, data["withholding"])
            else:
                raise ValueError(f"지원하지 않는 CSV 종류: {kind}")
            self._send_bytes(
                200, blob, "text/csv; charset=utf-8",
                {"Content-Disposition": f"attachment; filename=\"ledgerguard_{kind}.csv\""},
            )
            return
        raise ValueError("format은 csv / xlsx / html 중 하나여야 합니다.")


def make_server(host: str, port: int, db_path: str, config: dict | None = None) -> ThreadingHTTPServer:
    cfg = config or default_config()
    conn = db.connect(db_path)
    db.init_db(conn)
    conn.close()

    handler_cls = type("BoundLedgerHandler", (LedgerHandler,), {"db_path": db_path, "config": cfg})
    ThreadingHTTPServer.allow_reuse_address = True
    httpd = ThreadingHTTPServer((host, port), handler_cls)
    httpd.daemon_threads = True
    return httpd


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="LedgerGuard local server")
    parser.add_argument("--host", default=None)
    parser.add_argument("--port", type=int, default=None)
    parser.add_argument("--db", default=None)
    parser.add_argument("--config", default=None)
    args = parser.parse_args(argv)
    cfg = load_config(args.config)
    host = args.host or cfg["host"]
    port = args.port or int(cfg["port"])
    db_path = args.db or cfg["db_path"]
    if not os.path.isabs(db_path):
        db_path = str(ROOT / db_path)
    httpd = make_server(host, port, db_path, cfg)
    print(f"LedgerGuard v{__version__} running at http://{host}:{port}  (db: {db_path})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down.")
    finally:
        httpd.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
