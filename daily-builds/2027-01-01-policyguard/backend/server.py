from __future__ import annotations

# PolicyGuard 로컬 감사 콘솔 서버

import argparse
import base64
import hashlib
import json
import os
import re
import sys
import threading
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

try:
    from . import compliance, conflicts, db, diff_engine, exporter, parser, sample_data
except ImportError:  # 직접 실행 시
    import compliance
    import conflicts
    import db
    import diff_engine
    import exporter
    import parser
    import sample_data

VERSION = "1.0.0"
MAX_BODY = 5_000_000
MAX_CONCURRENT = 32
_active_lock = threading.Lock()
_active_requests = 0
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"
_CSP = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
_STATIC = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/styles.css": ("styles.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "application/javascript; charset=utf-8"),
    "/favicon.svg": ("favicon.svg", "image/svg+xml"),
}
_HOST_RE = re.compile(r"^(127\.0\.0\.1|localhost)(:\d+)?$", re.I)
_ORIGIN_RE = re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$", re.I)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def _err(status, code, message):
    return ApiError(status, code, message)


def _int_or_none(v):
    try:
        return int(v) if v not in (None, "") else None
    except (TypeError, ValueError):
        return None


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "PolicyGuard/1.0.0"

    def version_string(self):
        return "PolicyGuard"

    def send_error(self, code, message=None, explain=None):
        # 기본 오류 응답에도 보안 헤더와 JSON 본문을 사용한다.
        body = json.dumps(
            {"error": {"code": "HTTP_ERROR", "message": message or "요청을 처리할 수 없습니다."}},
            ensure_ascii=False,
        ).encode("utf-8")
        try:
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
            self.send_header("Content-Security-Policy", _CSP)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            if getattr(self, "command", None) != "HEAD" and body:
                self.wfile.write(body)
        except Exception:
            pass

    def setup(self):
        super().setup()
        try:
            self.connection.settimeout(30)
        except Exception:
            pass

    def log_message(self, format, *args):  # 민감 정보가 남을 수 있는 기본 로그 억제
        return

    # 메서드 진입점
    def do_GET(self): self._handle()
    def do_HEAD(self): self._handle()
    def do_POST(self): self._handle()
    def do_PUT(self): self._handle()
    def do_PATCH(self): self._handle()
    def do_DELETE(self): self._handle()
    def do_OPTIONS(self): self._handle()
    def do_TRACE(self): self._handle()
    def do_CONNECT(self): self._handle()

    def _send(self, status, body: bytes, content_type, cache="no-store", extra=None):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("Cache-Control", cache)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD" and body:
            self.wfile.write(body)

    def _json(self, status, obj):
        self._send(status, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                   "application/json; charset=utf-8")

    def _error(self, e: ApiError):
        self._json(e.status, {"error": {"code": e.code, "message": e.message}})

    def _guards_and_body(self):
        if self.headers.get("Transfer-Encoding") is not None:
            self.close_connection = True
            raise _err(400, "UNSUPPORTED_TRANSFER_ENCODING", "Content-Length 방식만 지원합니다.")
        if self.command not in {"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"}:
            raise _err(405, "METHOD_NOT_ALLOWED", "허용되지 않은 메서드입니다.")
        host = (self.headers.get("Host") or "").strip()
        if not host or not _HOST_RE.match(host):
            raise _err(403, "FORBIDDEN_HOST", "허용되지 않은 호스트입니다.")
        origin = self.headers.get("Origin")
        if origin is not None and not _ORIGIN_RE.match(origin.strip()):
            raise _err(403, "FORBIDDEN_ORIGIN", "허용되지 않은 출처입니다.")
        raw_len = self.headers.get("Content-Length")
        length = 0
        if raw_len not in (None, ""):
            try:
                length = int(raw_len)
            except ValueError:
                raise _err(400, "VALIDATION_ERROR", "요청 값이 올바르지 않습니다.")
            if length < 0:
                raise _err(400, "VALIDATION_ERROR", "요청 값이 올바르지 않습니다.")
            if length > MAX_BODY:
                raise _err(413, "PAYLOAD_TOO_LARGE", "요청 본문이 너무 큽니다.")
        body = b""
        if length:
            body = self.rfile.read(length)
            if len(body) > MAX_BODY:
                raise _err(413, "PAYLOAD_TOO_LARGE", "요청 본문이 너무 큽니다.")
        if self.command in {"POST", "PUT", "PATCH"}:
            ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
            if ctype != "application/json":
                raise _err(415, "UNSUPPORTED_MEDIA_TYPE", "JSON 형식만 지원합니다.")
            if not body:
                return {}
            try:
                obj = json.loads(body.decode("utf-8"))
            except Exception:
                raise _err(400, "INVALID_JSON", "JSON 형식이 올바르지 않습니다.")
            if not isinstance(obj, dict):
                raise _err(400, "INVALID_JSON", "JSON 객체가 필요합니다.")
            return obj
        return {}

    def _handle(self):
        global _active_requests
        with _active_lock:
            _active_requests += 1
            active = _active_requests
        try:
            if active > MAX_CONCURRENT:
                return self._json(503, {"error": {"code": "BUSY", "message": "동시 요청이 너무 많습니다."}})
            try:
                body = self._guards_and_body()
                parsed = urlparse(self.path)
                path = unquote(parsed.path)
                # 정규화 후 순회 차단
                if ".." in path.split("/") or "\\" in path:
                    raise _err(404, "NOT_FOUND", "찾을 수 없습니다.")
                query = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                if path == "/api/health" and self.command in {"GET", "HEAD"}:
                    return self._json(200, {"status": "ok", "version": VERSION})
                if path.startswith("/api/"):
                    conn = db.connect(self.server.db_path)
                    try:
                        self._route(conn, path, query, body)
                    finally:
                        try:
                            db.close(conn)
                        except Exception:
                            conn.close()
                    return
                if self.command in {"GET", "HEAD"} and path in _STATIC:
                    return self._static(path)
                raise _err(404, "NOT_FOUND", "찾을 수 없습니다.")
            except ApiError as e:
                try:
                    self._error(e)
                except Exception:
                    pass
            except BrokenPipeError:
                pass
            except Exception:
                traceback.print_exc(file=sys.stderr)
                try:
                    self._error(_err(500, "INTERNAL_ERROR", "서버 오류가 발생했습니다."))
                except Exception:
                    pass
        finally:
            with _active_lock:
                _active_requests -= 1

    def _static(self, path):
        name, ctype = _STATIC[path]
        target = (FRONTEND_DIR / name).resolve()
        if FRONTEND_DIR.resolve() not in target.parents or not target.is_file():
            raise _err(404, "NOT_FOUND", "찾을 수 없습니다.")
        self._send(200, target.read_bytes(), ctype, cache="no-cache")

    # ---------- 도우미 ----------
    def _summary(self, conn):
        settings = db.all_settings(conn)
        company = {
            "name": settings.get("company_name") or sample_data.COMPANY.get("name", ""),
            "industry": settings.get("industry") or sample_data.COMPANY.get("industry", ""),
            "dpo": settings.get("dpo") or sample_data.COMPANY.get("dpo", ""),
        }
        counts_raw = db.finding_counts(conn) or {}
        by_sev = counts_raw.get("by_severity") or counts_raw.get("severity") or {}
        by_status = counts_raw.get("by_status") or counts_raw.get("status") or counts_raw.get("finding_status") or {}
        by_rule_raw = counts_raw.get("by_rule") or {}
        if isinstance(by_rule_raw, list):
            by_rule_map = {x.get("rule_code"): x.get("count", 0) for x in by_rule_raw if isinstance(x, dict)}
        else:
            by_rule_map = by_rule_raw
        findings = db.list_findings(conn)
        if not by_sev:
            for f in findings:
                by_sev[f.get("severity")] = by_sev.get(f.get("severity"), 0) + 1
        if not by_status:
            for f in findings:
                by_status[f.get("status")] = by_status.get(f.get("status"), 0) + 1
        if not by_rule_map:
            for f in findings:
                by_rule_map[f.get("rule_code")] = by_rule_map.get(f.get("rule_code"), 0) + 1
        clauses = db.list_clauses(conn)
        docs = db.list_documents(conn)
        evidence = db.list_evidence(conn)
        ev_counts = {s: sum(1 for e in evidence if e.get("status") == s)
                     for s in ("valid", "expiring", "expired", "missing")}
        comp = compliance.summary(conn)
        return {
            "version": VERSION, "company": company,
            "counts": {
                "documents": len(docs), "clauses": len(clauses),
                "facts": len(db.list_facts(conn)),
                "findings_total": len(findings),
                "findings_open": sum(1 for f in findings if f.get("status") == "open"),
                "amendments": len(db.list_amendments(conn)),
                "checklist": len(db.list_checklist(conn)),
                "evidence": len(evidence),
                "audit": len(db.list_audit(conn, limit=1000)),
            },
            "severity": {k: int(by_sev.get(k, 0) or 0) for k in ("CRITICAL", "HIGH", "MEDIUM", "LOW")},
            "finding_status": {k: int(by_status.get(k, 0) or 0) for k in ("open", "resolved", "ignored")},
            "by_rule": [{"rule_code": r["rule_code"], "name": r.get("name", ""),
                         "count": int(by_rule_map.get(r["rule_code"], 0) or 0)} for r in conflicts.RULES],
            "compliance": {k: comp.get(k, 0) for k in
                           ("score", "coverage", "grade", "pass", "partial", "fail", "na", "not_assessed")},
            "evidence_status": ev_counts,
            "categories": [{"category": c, "label": parser.CATEGORY_LABELS.get(c, c),
                            "count": sum(1 for x in clauses if x.get("category") == c)}
                           for c in parser.CATEGORIES],
            "doc_types": [{"doc_type": t, "label": parser.DOC_TYPE_LABELS.get(t, t),
                           "count": sum(1 for d in docs if d.get("doc_type") == t)}
                          for t in parser.DOC_TYPES],
            "recent_audit": db.list_audit(conn, limit=5),
            "last_analysis": settings.get("last_analysis", "") or "",
        }

    def _save_document(self, conn, data, existing_id=None):
        title = str(data.get("title") or "").strip()
        raw = data.get("raw_text", data.get("content", ""))
        if existing_id is None and (not title or not str(raw or "").strip()):
            raise _err(400, "VALIDATION_ERROR", "제목과 본문이 필요합니다.")
        meta = {k: data[k] for k in
                ("title", "doc_type", "version", "effective_date", "revision_date",
                 "owner_dept", "contact", "doc_code", "status") if k in data}
        parsed_doc = parser.parse_document(str(data.get("filename") or ""), str(raw or ""), meta)
        doc_data = dict(parsed_doc.get("document") or parsed_doc.get("meta") or {})
        # 파서 결과 형태와 무관하게 명시 입력 우선
        for k, v in meta.items():
            if v not in (None, ""):
                doc_data[k] = v
        doc_data["title"] = title or doc_data.get("title", "")
        doc_data["raw_text"] = str(raw or "")
        if not doc_data.get("doc_type"):
            doc_data["doc_type"] = parser.infer_doc_type(doc_data["title"], str(data.get("filename") or ""))
        if existing_id is None:
            doc_id = db.create_document(conn, doc_data)
        else:
            if db.update_document(conn, existing_id, doc_data) is None:
                raise _err(404, "NOT_FOUND", "문서를 찾을 수 없습니다.")
            doc_id = existing_id
        db.replace_clauses(conn, doc_id, parsed_doc.get("clauses") or [])
        db.replace_facts(conn, doc_id, parsed_doc.get("facts") or [])
        return doc_id

    def _doc_detail(self, conn, doc_id):
        doc = db.get_document(conn, doc_id)
        if not doc:
            raise _err(404, "NOT_FOUND", "문서를 찾을 수 없습니다.")
        return {"document": doc, "clauses": db.list_clauses(conn, document_id=doc_id),
                "facts": db.list_facts(conn, document_id=doc_id)}

    def _export(self, conn, kind):
        builders = {
            "findings": exporter.build_findings_csv, "clauses": exporter.build_clauses_csv,
            "checklist": exporter.build_checklist_csv, "amendments": exporter.build_amendments_csv,
            "evidence": exporter.build_evidence_csv, "facts": exporter.build_facts_csv,
        }
        if kind in builders:
            data = builders[kind](conn)
            fname = exporter.export_filename(kind)
            text = data.decode("utf-8-sig", errors="ignore")
            rows = max(0, len([ln for ln in text.splitlines() if ln.strip()]) - 1)
            db.log_export(conn, kind, fname, rows)
            db.audit(conn, "export.csv", "export", kind, fname)
            return self._send(200, data, "text/csv; charset=utf-8",
                              extra={"Content-Disposition": f'attachment; filename="{fname}"'})
        if kind == "report.xlsx":
            data, fname = exporter.build_report_xlsx(conn), exporter.export_filename("xlsx")
            db.log_export(conn, "xlsx", fname, 0)
            db.audit(conn, "export.xlsx", "export", "xlsx", fname)
            return self._send(200, data,
                              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                              extra={"Content-Disposition": f'attachment; filename="{fname}"'})
        if kind == "report.html":
            data = exporter.build_report_html(conn).encode("utf-8")
            fname = exporter.export_filename("html")
            db.log_export(conn, "html", fname, 0)
            db.audit(conn, "export.html", "export", "html", fname)
            return self._send(200, data, "text/html; charset=utf-8")
        raise _err(404, "NOT_FOUND", "찾을 수 없습니다.")

    # ---------- 라우팅 ----------
    def _route(self, conn, path, q, body):
        m, seg = self.command, [s for s in path.split("/") if s]
        # seg[0] == "api"
        def need(cond):
            if not cond:
                raise _err(404, "NOT_FOUND", "찾을 수 없습니다.")

        if seg == ["api", "summary"] and m == "GET":
            return self._json(200, self._summary(conn))
        if seg == ["api", "settings"]:
            if m == "GET":
                return self._json(200, {"settings": db.all_settings(conn)})
            if m == "PUT":
                before = db.all_settings(conn)
                changed_keys = []
                for k, v in body.items():
                    if isinstance(k, str) and isinstance(v, str):
                        if before.get(k) != v:
                            changed_keys.append(k)
                        db.set_setting(conn, k, v)
                db.audit(conn, "settings.update", "settings", "", ",".join(sorted(changed_keys))[:200])
                return self._json(200, {"settings": db.all_settings(conn)})
        if seg == ["api", "sample", "load"] and m == "POST":
            try:
                result = sample_data.load_sample(conn, reset=bool(body.get("reset")))
            except ValueError:
                raise _err(409, "CONFLICT", "이미 데이터가 있습니다.")
            return self._json(200, {"ok": True, "loaded": result})
        if seg == ["api", "reset"] and m == "POST":
            sample_data.reset_all(conn)
            return self._json(200, {"ok": True})
        if seg == ["api", "analysis", "run"] and m == "POST":
            det = conflicts.run_detection(conn) or {}
            comp = compliance.apply_evaluation(conn)
            db.set_setting(conn, "last_analysis", db.now_kst())
            findings = db.list_findings(conn)
            by_sev, by_rule = {}, {}
            for f in findings:
                by_sev[f.get("severity")] = by_sev.get(f.get("severity"), 0) + 1
                by_rule[f.get("rule_code")] = by_rule.get(f.get("rule_code"), 0) + 1
            return self._json(200, {
                "findings": {"count": det.get("count", len(findings)),
                             "by_severity": det.get("by_severity", by_sev),
                             "by_rule": det.get("by_rule", by_rule)},
                "compliance": comp})
        if seg == ["api", "documents"]:
            if m == "GET":
                return self._json(200, {"documents": db.list_documents(conn)})
            if m == "POST":
                doc_id = self._save_document(conn, body)
                db.audit(conn, "document.create", "document", doc_id, str(body.get("title") or ""))
                return self._json(201, self._doc_detail(conn, doc_id))
        if seg == ["api", "documents", "import"] and m == "POST":
            imported, errors, ids = 0, [], []
            items = body.get("documents")
            if isinstance(items, list):
                for item in items:
                    try:
                        ids.append(self._save_document(conn, item)); imported += 1
                    except Exception as e:
                        errors.append(str(getattr(e, "message", "가져오기 실패")))
            elif body.get("filename") is not None and body.get("content") is not None:
                filename, content = str(body["filename"]), str(body["content"])
                if parser.detect_format(filename, content) == "csv":
                    docs, errs = parser.parse_documents_csv(content)
                    errors.extend(errs)
                    for item in docs:
                        try:
                            ids.append(self._save_document(conn, item)); imported += 1
                        except Exception as e:
                            errors.append(str(getattr(e, "message", "가져오기 실패")))
                else:
                    title = Path(filename).stem or "가져온 문서"
                    ids.append(self._save_document(conn, {"title": title, "filename": filename,
                                                          "raw_text": content}))
                    imported = 1
            else:
                raise _err(400, "VALIDATION_ERROR", "가져올 문서가 필요합니다.")
            db.audit(conn, "document.import", "document", "", str(imported))
            return self._json(200, {"imported": imported, "errors": errors, "documents": ids})
        if len(seg) == 3 and seg[:2] == ["api", "documents"] and seg[2].isdigit():
            doc_id = int(seg[2]); need(doc_id > 0)
            if m == "GET":
                return self._json(200, self._doc_detail(conn, doc_id))
            if m == "PUT":
                old = db.get_document(conn, doc_id)
                if not old:
                    raise _err(404, "NOT_FOUND", "문서를 찾을 수 없습니다.")
                merged = {**old, **body}
                if "raw_text" in body:
                    self._save_document(conn, merged, existing_id=doc_id)
                else:
                    db.update_document(conn, doc_id, {k: v for k, v in body.items() if k != "id"})
                db.audit(conn, "document.update", "document", doc_id, str(merged.get("title") or ""))
                return self._json(200, self._doc_detail(conn, doc_id))
            if m == "DELETE":
                if not db.get_document(conn, doc_id):
                    raise _err(404, "NOT_FOUND", "문서를 찾을 수 없습니다.")
                db.delete_document(conn, doc_id)
                db.audit(conn, "document.delete", "document", doc_id, "")
                return self._json(200, {"ok": True})
        if seg == ["api", "clauses"] and m == "GET":
            return self._json(200, {"clauses": db.list_clauses(
                conn, document_id=_int_or_none(q.get("document_id")),
                category=q.get("category") or None, q=q.get("q") or None)})
        if seg == ["api", "facts"] and m == "GET":
            return self._json(200, {"facts": db.list_facts(
                conn, document_id=_int_or_none(q.get("document_id")),
                fact_type=q.get("fact_type") or None)})
        if seg == ["api", "conflicts", "rules"] and m == "GET":
            return self._json(200, {"rules": conflicts.get_rules()})
        if seg == ["api", "findings"] and m == "GET":
            return self._json(200, {
                "findings": db.list_findings(conn, severity=q.get("severity") or None,
                                             status=q.get("status") or None,
                                             rule_code=q.get("rule_code") or None,
                                             document_id=_int_or_none(q.get("document_id"))),
                "counts": db.finding_counts(conn)})
        if len(seg) == 3 and seg[:2] == ["api", "findings"] and seg[2].isdigit():
            fid = int(seg[2])
            if m == "GET":
                f = db.get_finding(conn, fid)
                if not f: raise _err(404, "NOT_FOUND", "충돌 항목을 찾을 수 없습니다.")
                return self._json(200, f)
            if m == "PATCH":
                status = body.get("status")
                if status not in {"open", "resolved", "ignored"}:
                    raise _err(400, "VALIDATION_ERROR", "상태 값이 올바르지 않습니다.")
                if not db.get_finding(conn, fid):
                    raise _err(404, "NOT_FOUND", "충돌 항목을 찾을 수 없습니다.")
                updated = db.update_finding_status(conn, fid, status, str(body.get("note") or ""))
                db.audit(conn, "finding.status", "finding", fid, status)
                return self._json(200, updated)
        if seg == ["api", "amendments"]:
            if m == "GET":
                return self._json(200, {
                    "amendments": db.list_amendments(conn, status=q.get("status") or None,
                                                     document_id=_int_or_none(q.get("document_id"))),
                    "counts": diff_engine.status_counts(conn)})
            if m == "POST":
                for f in ("document_id", "title", "original_text", "proposed_text"):
                    if body.get(f) in (None, ""):
                        raise _err(400, "VALIDATION_ERROR", "필수 항목이 누락되었습니다.")
                if not db.get_document(conn, int(body["document_id"])):
                    raise _err(404, "NOT_FOUND", "문서를 찾을 수 없습니다.")
                try:
                    detail = diff_engine.create_amendment(conn, body)
                except ValueError:
                    raise _err(400, "VALIDATION_ERROR", "요청 값이 올바르지 않습니다.")
                return self._json(201, detail)
        if len(seg) == 4 and seg[:3] == ["api", "amendments", "from-finding"] and seg[3].isdigit() and m == "POST":
            if not db.get_finding(conn, int(seg[3])):
                raise _err(404, "NOT_FOUND", "충돌 항목을 찾을 수 없습니다.")
            return self._json(201, diff_engine.suggestion_from_finding(conn, int(seg[3])))
        if len(seg) >= 3 and seg[:2] == ["api", "amendments"] and seg[2].isdigit():
            aid = int(seg[2])
            if len(seg) == 3:
                if m == "GET":
                    d = diff_engine.get_amendment_detail(conn, aid)
                    if not d: raise _err(404, "NOT_FOUND", "개정안을 찾을 수 없습니다.")
                    return self._json(200, d)
                if m == "PUT":
                    if not db.get_amendment(conn, aid):
                        raise _err(404, "NOT_FOUND", "개정안을 찾을 수 없습니다.")
                    try:
                        return self._json(200, diff_engine.update_amendment(conn, aid, body))
                    except ValueError:
                        raise _err(409, "CONFLICT", "편집할 수 없는 상태입니다.")
                if m == "DELETE":
                    a = db.get_amendment(conn, aid)
                    if not a: raise _err(404, "NOT_FOUND", "개정안을 찾을 수 없습니다.")
                    if a.get("status") == "applied":
                        raise _err(409, "CONFLICT", "적용된 개정안은 삭제할 수 없습니다.")
                    db.delete_amendment(conn, aid)
                    db.audit(conn, "amendment.delete", "amendment", aid, "")
                    return self._json(200, {"ok": True})
            if len(seg) == 4 and seg[3] == "transition" and m == "POST":
                if not body.get("to_status"):
                    raise _err(400, "VALIDATION_ERROR", "전이 상태가 필요합니다.")
                if not db.get_amendment(conn, aid):
                    raise _err(404, "NOT_FOUND", "개정안을 찾을 수 없습니다.")
                try:
                    return self._json(200, diff_engine.transition_amendment(
                        conn, aid, str(body["to_status"]), str(body.get("note") or "")))
                except ValueError:
                    raise _err(409, "CONFLICT", "허용되지 않은 상태 전이입니다.")
            if len(seg) == 4 and seg[3] == "diff" and m == "GET":
                d = diff_engine.get_amendment_detail(conn, aid)
                if not d: raise _err(404, "NOT_FOUND", "개정안을 찾을 수 없습니다.")
                diff = d.get("diff") or diff_engine.build_diff(
                    d.get("original_text", ""), d.get("proposed_text", ""))
                return self._json(200, {"unified": diff.get("unified", ""),
                                        "ops": diff.get("ops", []), "stats": diff.get("stats", {})})
        if seg == ["api", "checklist"] and m == "GET":
            return self._json(200, {"items": db.list_checklist(conn), "summary": compliance.summary(conn)})
        if seg == ["api", "checklist", "evaluate"] and m == "POST":
            return self._json(200, compliance.apply_evaluation(conn, force=bool(body.get("force"))))
        if seg == ["api", "checklist", "summary"] and m == "GET":
            return self._json(200, compliance.summary(conn))
        if len(seg) == 3 and seg[:2] == ["api", "checklist"] and m == "PATCH":
            code = seg[2]
            if not db.get_checklist_item(conn, code):
                raise _err(404, "NOT_FOUND", "체크리스트 항목을 찾을 수 없습니다.")
            if "status" in body and body["status"] not in {"pass", "partial", "fail", "na", "not_assessed"}:
                raise _err(400, "VALIDATION_ERROR", "상태 값이 올바르지 않습니다.")
            data = {k: body[k] for k in ("status", "evidence_note", "manual_override", "result_reason")
                    if k in body}
            if "manual_override" in data:
                data["manual_override"] = 1 if data["manual_override"] else 0
            item = db.update_checklist_item(conn, code, data)
            db.audit(conn, "checklist.patch", "checklist", code, str(data.get("status") or ""))
            return self._json(200, item)
        if seg == ["api", "evidence"]:
            if m == "GET":
                all_ev = db.list_evidence(conn)
                counts = {s: sum(1 for e in all_ev if e.get("status") == s)
                          for s in ("valid", "expiring", "expired", "missing")}
                counts["total"] = len(all_ev)
                return self._json(200, {"evidence": db.list_evidence(
                    conn, status=q.get("status") or None,
                    evidence_type=q.get("evidence_type") or None), "counts": counts})
            if m == "POST":
                if not str(body.get("title") or "").strip():
                    raise _err(400, "VALIDATION_ERROR", "제목이 필요합니다.")
                allowed = ("title", "evidence_type", "related_item_code", "document_id",
                           "owner_dept", "collected_date", "expiry_date", "status", "note", "file_name")
                try:
                    eid = db.create_evidence(conn, {k: body[k] for k in allowed if k in body})
                except ValueError as e:
                    raise _err(400, "VALIDATION_ERROR", str(e))
                db.audit(conn, "evidence.create", "evidence", eid, str(body["title"]))
                return self._json(201, db.get_evidence(conn, eid))
        if len(seg) >= 3 and seg[:2] == ["api", "evidence"] and seg[2].isdigit():
            eid = int(seg[2])
            if len(seg) == 3:
                if m == "GET":
                    e = db.get_evidence(conn, eid)
                    if not e: raise _err(404, "NOT_FOUND", "증빙을 찾을 수 없습니다.")
                    return self._json(200, e)
                if m == "PUT":
                    if not db.get_evidence(conn, eid):
                        raise _err(404, "NOT_FOUND", "증빙을 찾을 수 없습니다.")
                    allowed = ("title", "evidence_type", "related_item_code", "document_id",
                               "owner_dept", "collected_date", "expiry_date", "status", "note")
                    try:
                        e = db.update_evidence(conn, eid, {k: body[k] for k in allowed if k in body})
                    except ValueError as exc:
                        raise _err(400, "VALIDATION_ERROR", str(exc))
                    db.audit(conn, "evidence.update", "evidence", eid, "")
                    return self._json(200, e)
                if m == "DELETE":
                    e = db.get_evidence(conn, eid)
                    if not e: raise _err(404, "NOT_FOUND", "증빙을 찾을 수 없습니다.")
                    if e.get("file_path"):
                        try: Path(e["file_path"]).unlink(missing_ok=True)
                        except Exception: pass
                    db.delete_evidence(conn, eid)
                    db.audit(conn, "evidence.delete", "evidence", eid, "")
                    return self._json(200, {"ok": True})
            if len(seg) == 4 and seg[3] == "file":
                e = db.get_evidence(conn, eid)
                if not e: raise _err(404, "NOT_FOUND", "증빙을 찾을 수 없습니다.")
                if m == "POST":
                    filename, encoded = body.get("filename"), body.get("content_base64")
                    if not filename or not encoded:
                        raise _err(400, "VALIDATION_ERROR", "파일명과 파일 본문이 필요합니다.")
                    try:
                        data = base64.b64decode(str(encoded), validate=True)
                    except Exception:
                        raise _err(400, "VALIDATION_ERROR", "파일 인코딩이 올바르지 않습니다.")
                    if not data:
                        raise _err(400, "VALIDATION_ERROR", "빈 파일은 첨부할 수 없습니다.")
                    if len(data) > 3_700_000:
                        raise _err(413, "PAYLOAD_TOO_LARGE", "파일이 너무 큽니다.")
                    uploads = Path(self.server.db_path).resolve().parent / "uploads"
                    uploads.mkdir(parents=True, exist_ok=True)
                    safe = re.sub(r"[^A-Za-z0-9._-]", "_", Path(str(filename)).name)[:80] or "file"
                    target = uploads / f"{eid}_{safe}"
                    target.write_bytes(data)
                    updated = db.update_evidence_file(
                        conn, eid, Path(str(filename)).name, str(target),
                        hashlib.sha256(data).hexdigest(), len(data))
                    db.audit(conn, "evidence.file", "evidence", eid, Path(str(filename)).name)
                    return self._json(200, updated)
                if m == "GET":
                    fp = e.get("file_path") or ""
                    if not fp or not Path(fp).is_file():
                        raise _err(404, "NOT_FOUND", "첨부 파일을 찾을 수 없습니다.")
                    safe = re.sub(r"[^A-Za-z0-9._-]", "_", Path(e.get("file_name") or "file").name)[:80]
                    return self._send(200, Path(fp).read_bytes(), "application/octet-stream",
                                      extra={"Content-Disposition": f'attachment; filename="{safe}"'})
        if seg == ["api", "audit"] and m == "GET":
            limit = _int_or_none(q.get("limit")) or 100
            limit = max(1, min(1000, limit))
            return self._json(200, {"audit": db.list_audit(
                conn, limit=limit, action=q.get("action") or None, entity=q.get("entity") or None)})
        if seg == ["api", "exports", "history"] and m == "GET":
            return self._json(200, {"exports": db.list_exports(conn)})
        if len(seg) == 3 and seg[:2] == ["api", "export"] and m == "GET":
            name = seg[2]
            if name.endswith(".csv"):
                return self._export(conn, name[:-4])
            return self._export(conn, name)
        raise _err(404, "NOT_FOUND", "찾을 수 없습니다.")


def make_server(host: str = "127.0.0.1", port: int = 8798,
                db_path: str = "policyguard.db") -> ThreadingHTTPServer:
    db.init_db(db_path)
    srv = ThreadingHTTPServer((host, port), Handler)
    srv.db_path = str(db_path)
    srv.daemon_threads = True
    return srv


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description="PolicyGuard")
    ap.add_argument("--host", default=os.environ.get("POLICYGUARD_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("POLICYGUARD_PORT", "8798")))
    ap.add_argument("--db", default=os.environ.get("POLICYGUARD_DB", "policyguard.db"))
    args = ap.parse_args(argv)
    if args.host not in {"127.0.0.1", "localhost", "::1"}:
        if os.environ.get("POLICYGUARD_ALLOW_REMOTE") != "1":
            print("비루프백 바인딩은 POLICYGUARD_ALLOW_REMOTE=1 설정 시에만 허용됩니다. 127.0.0.1로 바인딩합니다.", file=sys.stderr)
            args.host = "127.0.0.1"
        else:
            print("경고: 인증 없는 원격 바인딩입니다. 신뢰된 네트워크에서만 사용하십시오.", file=sys.stderr)
    srv = make_server(args.host, args.port, args.db)
    print(f"[PolicyGuard v{VERSION}] http://{args.host}:{args.port} (DB: {args.db})", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
