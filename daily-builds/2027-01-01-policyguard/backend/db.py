from __future__ import annotations

# PolicyGuard 데이터베이스 계층: 스키마, CRUD, 감사 로그를 담당한다.
import re
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

VERSION = "1.0.0"
DEFAULT_DB = "policyguard.db"
TABLES = [
    "documents",
    "clauses",
    "document_facts",
    "findings",
    "amendments",
    "amendment_events",
    "checklist_items",
    "evidence",
    "audit_log",
    "settings",
    "exports",
]
KST = timezone(timedelta(hours=9))

_DDL = """
CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  doc_code TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  doc_type TEXT NOT NULL DEFAULT 'other',
  version TEXT NOT NULL DEFAULT '1.0',
  effective_date TEXT NOT NULL DEFAULT '',
  revision_date TEXT NOT NULL DEFAULT '',
  owner_dept TEXT NOT NULL DEFAULT '',
  contact TEXT NOT NULL DEFAULT '',
  raw_text TEXT NOT NULL DEFAULT '',
  char_count INTEGER NOT NULL DEFAULT 0,
  clause_count INTEGER NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'active',
  source_filename TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS clauses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  clause_key TEXT NOT NULL,
  clause_no TEXT NOT NULL DEFAULT '',
  article_no INTEGER NOT NULL DEFAULT 0,
  heading TEXT NOT NULL DEFAULT '',
  body TEXT NOT NULL DEFAULT '',
  order_index INTEGER NOT NULL DEFAULT 0,
  category TEXT NOT NULL DEFAULT 'other',
  word_count INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS document_facts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  fact_type TEXT NOT NULL,
  value TEXT NOT NULL DEFAULT '',
  clause_key TEXT NOT NULL DEFAULT '',
  snippet TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS findings (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  finding_code TEXT NOT NULL UNIQUE,
  rule_code TEXT NOT NULL,
  severity TEXT NOT NULL,
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  doc_a_id INTEGER,
  doc_b_id INTEGER,
  clause_a_id INTEGER,
  clause_b_id INTEGER,
  evidence_a TEXT NOT NULL DEFAULT '',
  evidence_b TEXT NOT NULL DEFAULT '',
  recommendation TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'open',
  source TEXT NOT NULL DEFAULT 'engine',
  detected_at TEXT NOT NULL,
  resolved_at TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS amendments (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  amendment_code TEXT NOT NULL UNIQUE,
  finding_id INTEGER,
  document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
  clause_id INTEGER,
  target_section TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL,
  rationale TEXT NOT NULL DEFAULT '',
  original_text TEXT NOT NULL DEFAULT '',
  proposed_text TEXT NOT NULL DEFAULT '',
  diff_json TEXT NOT NULL DEFAULT '{}',
  severity TEXT NOT NULL DEFAULT 'MEDIUM',
  status TEXT NOT NULL DEFAULT 'draft',
  created_by TEXT NOT NULL DEFAULT 'local',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  decided_at TEXT NOT NULL DEFAULT '',
  decision_note TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS amendment_events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  amendment_id INTEGER NOT NULL REFERENCES amendments(id) ON DELETE CASCADE,
  from_status TEXT NOT NULL DEFAULT '',
  to_status TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  actor TEXT NOT NULL DEFAULT 'local',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS checklist_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  item_code TEXT NOT NULL UNIQUE,
  article TEXT NOT NULL DEFAULT '',
  title TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT 'other',
  weight REAL NOT NULL DEFAULT 5.0,
  severity_if_missing TEXT NOT NULL DEFAULT 'HIGH',
  status TEXT NOT NULL DEFAULT 'not_assessed',
  result_reason TEXT NOT NULL DEFAULT '',
  evidence_note TEXT NOT NULL DEFAULT '',
  linked_clause_id INTEGER,
  linked_doc_id INTEGER,
  manual_override INTEGER NOT NULL DEFAULT 0,
  evaluated_at TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  evidence_code TEXT NOT NULL UNIQUE,
  title TEXT NOT NULL,
  evidence_type TEXT NOT NULL DEFAULT 'other',
  related_item_code TEXT NOT NULL DEFAULT '',
  document_id INTEGER,
  file_name TEXT NOT NULL DEFAULT '',
  file_path TEXT NOT NULL DEFAULT '',
  sha256 TEXT NOT NULL DEFAULT '',
  byte_size INTEGER NOT NULL DEFAULT 0,
  owner_dept TEXT NOT NULL DEFAULT '',
  collected_date TEXT NOT NULL DEFAULT '',
  expiry_date TEXT NOT NULL DEFAULT '',
  status TEXT NOT NULL DEFAULT 'valid',
  note TEXT NOT NULL DEFAULT '',
  uploaded_at TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'local',
  action TEXT NOT NULL,
  entity TEXT NOT NULL DEFAULT '',
  entity_id TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS exports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  kind TEXT NOT NULL,
  filename TEXT NOT NULL,
  row_count INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_clauses_document_id ON clauses(document_id);
CREATE INDEX IF NOT EXISTS idx_document_facts_document_id ON document_facts(document_id);
CREATE INDEX IF NOT EXISTS idx_findings_rule_code ON findings(rule_code);
CREATE INDEX IF NOT EXISTS idx_findings_status ON findings(status);
CREATE INDEX IF NOT EXISTS idx_amendments_document_id ON amendments(document_id);
CREATE INDEX IF NOT EXISTS idx_audit_log_ts ON audit_log(ts);
"""

_SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
_DOCUMENT_FIELDS = (
    "doc_code", "title", "doc_type", "version", "effective_date", "revision_date",
    "owner_dept", "contact", "raw_text", "char_count", "clause_count", "status",
    "source_filename",
)
_AMENDMENT_STATUSES = {"draft", "proposed", "approved", "rejected", "applied"}
_CHECKLIST_STATUSES = {"pass", "partial", "fail", "na", "not_assessed"}
_EVIDENCE_STATUSES = {"valid", "expiring", "expired", "missing"}


def now_kst() -> str:
    """현재 KST 시각을 ISO 형식으로 반환한다."""
    return datetime.now(KST).strftime("%Y-%m-%dT%H:%M:%S+09:00")


def today_kst() -> str:
    """현재 KST 날짜를 반환한다."""
    return datetime.now(KST).strftime("%Y-%m-%d")


def connect(db_path: str) -> sqlite3.Connection:
    """SQLite 연결을 열고 필수 PRAGMA를 적용한다."""
    if str(db_path) != ":memory:":
        parent = Path(str(db_path)).expanduser().parent
        if str(parent):
            parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db(db_path: str) -> None:
    """스키마를 멱등하게 초기화한다."""
    conn = connect(db_path)
    try:
        conn.executescript(_DDL)
        conn.commit()
    finally:
        close(conn)


def close(conn) -> None:
    """연결을 닫되 이미 닫힌 경우 예외를 전파하지 않는다."""
    try:
        conn.close()
    except Exception:
        pass


def row_dict(row) -> dict | None:
    """행을 딕셔너리로 변환한다."""
    if row is None:
        return None
    return dict(row)


def rows_dict(rows) -> list[dict]:
    """행 목록을 딕셔너리 목록으로 변환한다."""
    return [dict(row) for row in rows]


def audit(conn, action: str, entity: str = "", entity_id="", detail: str = "", actor: str = "local") -> None:
    """감사 로그를 기록하고 커밋한다."""
    conn.execute(
        "INSERT INTO audit_log (ts, actor, action, entity, entity_id, detail) VALUES (?, ?, ?, ?, ?, ?)",
        (now_kst(), str(actor or "local"), str(action), str(entity or ""),
         "" if entity_id is None else str(entity_id), str(detail or "")),
    )
    conn.commit()


def get_setting(conn, key: str, default: str = "") -> str:
    """설정값을 조회한다."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return default if row is None else str(row["value"])


def set_setting(conn, key: str, value: str) -> None:
    """설정값을 upsert한다."""
    conn.execute(
        """INSERT INTO settings (key, value, updated_at) VALUES (?, ?, ?)
           ON CONFLICT(key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
        (key, str(value), now_kst()),
    )
    conn.commit()


def all_settings(conn) -> dict[str, str]:
    """전체 설정을 딕셔너리로 반환한다."""
    return {str(r["key"]): str(r["value"]) for r in conn.execute("SELECT key, value FROM settings")}


def log_export(conn, kind: str, filename: str, row_count: int) -> None:
    """내보내기 이력을 기록한다."""
    conn.execute(
        "INSERT INTO exports (ts, kind, filename, row_count) VALUES (?, ?, ?, ?)",
        (now_kst(), str(kind), str(filename), int(row_count)),
    )
    conn.commit()


def list_exports(conn, limit: int = 30) -> list[dict]:
    """내보내기 이력을 최신순으로 반환한다."""
    limit = max(1, min(1000, int(limit)))
    return rows_dict(conn.execute(
        "SELECT id, ts, kind, filename, row_count FROM exports ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall())


def count_rows(conn, table: str) -> int:
    """허용 테이블의 행 수를 반환한다."""
    if table not in TABLES:
        raise ValueError(f"허용되지 않은 테이블: {table}")
    return int(conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0])


def wipe_all(conn, keep_settings: bool = True) -> None:
    """데이터 테이블을 비우고 채번을 초기화한다."""
    targets = [
        "amendment_events", "amendments", "clauses", "document_facts", "findings",
        "checklist_items", "evidence", "documents", "audit_log", "exports",
    ]
    if not keep_settings:
        targets.append("settings")
    try:
        for table in targets:
            conn.execute(f"DELETE FROM {table}")
        exists = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
        ).fetchone()
        if exists:
            if keep_settings:
                placeholders = ",".join("?" for _ in targets)
                conn.execute(f"DELETE FROM sqlite_sequence WHERE name IN ({placeholders})", targets)
            else:
                conn.execute("DELETE FROM sqlite_sequence")
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def _next_code(conn, table: str, column: str, prefix: str) -> str:
    """접두사 코드의 다음 번호를 채번한다."""
    allowed = {
        ("documents", "doc_code"), ("findings", "finding_code"),
        ("amendments", "amendment_code"), ("evidence", "evidence_code"),
    }
    if (table, column) not in allowed:
        raise ValueError("허용되지 않은 채번 대상")
    pattern = re.compile(rf"^{re.escape(prefix)}-(\d+)$")
    maximum = 0
    for row in conn.execute(f"SELECT {column} FROM {table}"):
        match = pattern.match(str(row[0] or ""))
        if match:
            maximum = max(maximum, int(match.group(1)))
    return f"{prefix}-{maximum + 1:03d}"


def _check_unique(conn, table: str, column: str, value: str) -> None:
    """명시 코드 중복을 ValueError로 변환한다."""
    if conn.execute(f"SELECT 1 FROM {table} WHERE {column} = ?", (value,)).fetchone():
        raise ValueError(f"중복 코드: {value}")


def _text(data: dict, key: str, default: str = "") -> str:
    value = data.get(key, default)
    return default if value is None else str(value)


def _int_or_none(value: Any) -> int | None:
    return None if value is None or value == "" else int(value)


# 문서
def create_document(conn, data: dict) -> int:
    """문서를 생성하고 새 id를 반환한다."""
    data = dict(data or {})
    title = _text(data, "title").strip()
    if not title:
        raise ValueError("title은 필수입니다")
    doc_code = _text(data, "doc_code").strip()
    if doc_code:
        _check_unique(conn, "documents", "doc_code", doc_code)
    else:
        doc_code = _next_code(conn, "documents", "doc_code", "DOC")
    raw_text = _text(data, "raw_text")
    now = now_kst()
    values = {
        "doc_code": doc_code,
        "title": title,
        "doc_type": _text(data, "doc_type", "other") or "other",
        "version": _text(data, "version", "1.0") or "1.0",
        "effective_date": _text(data, "effective_date"),
        "revision_date": _text(data, "revision_date"),
        "owner_dept": _text(data, "owner_dept"),
        "contact": _text(data, "contact"),
        "raw_text": raw_text,
        "char_count": int(data["char_count"]) if data.get("char_count") is not None else len(raw_text),
        "clause_count": int(data["clause_count"]) if data.get("clause_count") is not None else 0,
        "status": _text(data, "status", "active") or "active",
        "source_filename": _text(data, "source_filename"),
        "created_at": now,
        "updated_at": now,
    }
    cols = list(values)
    try:
        cur = conn.execute(
            f"INSERT INTO documents ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
            [values[c] for c in cols],
        )
        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ValueError(str(exc)) from exc
    doc_id = int(cur.lastrowid)
    audit(conn, "document.create", "document", doc_id, doc_code)
    return doc_id


def get_document(conn, doc_id: int) -> dict | None:
    """문서와 실제 조항 수를 반환한다."""
    row = conn.execute(
        """SELECT d.*, (SELECT COUNT(*) FROM clauses c WHERE c.document_id = d.id) AS clause_count,
                  (SELECT COUNT(*) FROM document_facts f WHERE f.document_id = d.id) AS fact_count
           FROM documents d WHERE d.id = ?""", (doc_id,)
    ).fetchone()
    return row_dict(row)


def get_document_by_code(conn, doc_code: str) -> dict | None:
    """문서 코드로 문서를 조회한다."""
    row = conn.execute("SELECT id FROM documents WHERE doc_code = ?", (doc_code,)).fetchone()
    return None if row is None else get_document(conn, int(row["id"]))


def list_documents(conn, doc_type: str | None = None, status: str | None = None) -> list[dict]:
    """문서 목록을 조항·사실 수와 함께 반환한다."""
    clauses, params = [], []
    if doc_type is not None:
        clauses.append("d.doc_type = ?"); params.append(doc_type)
    if status is not None:
        clauses.append("d.status = ?"); params.append(status)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return rows_dict(conn.execute(
        f"""SELECT d.*,
                   (SELECT COUNT(*) FROM clauses c WHERE c.document_id = d.id) AS clause_count,
                   (SELECT COUNT(*) FROM document_facts f WHERE f.document_id = d.id) AS fact_count
            FROM documents d {where}
            ORDER BY d.effective_date DESC, d.id ASC""", params
    ).fetchall())


def update_document(conn, doc_id: int, data: dict) -> dict | None:
    """허용 컬럼만 문서에 반영한다."""
    if get_document(conn, doc_id) is None:
        return None
    data = dict(data or {})
    updates = {k: data[k] for k in _DOCUMENT_FIELDS if k in data}
    if "raw_text" in updates and "char_count" not in updates:
        updates["char_count"] = len(str(updates["raw_text"] or ""))
    if "doc_code" in updates:
        code = str(updates["doc_code"] or "").strip()
        if not code:
            raise ValueError("doc_code는 비울 수 없습니다")
        row = conn.execute(
            "SELECT id FROM documents WHERE doc_code = ? AND id <> ?", (code, doc_id)
        ).fetchone()
        if row:
            raise ValueError(f"중복 코드: {code}")
        updates["doc_code"] = code
    updates["updated_at"] = now_kst()
    assignments = ", ".join(f"{k} = ?" for k in updates)
    try:
        conn.execute(f"UPDATE documents SET {assignments} WHERE id = ?", [*updates.values(), doc_id])
        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ValueError(str(exc)) from exc
    audit(conn, "document.update", "document", doc_id)
    return get_document(conn, doc_id)


def delete_document(conn, doc_id: int) -> bool:
    """문서를 삭제한다."""
    cur = conn.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
    conn.commit()
    if cur.rowcount == 0:
        return False
    audit(conn, "document.delete", "document", doc_id)
    return True


# 조항·사실
def replace_clauses(conn, doc_id: int, clauses: list[dict]) -> int:
    """문서 조항 전체를 교체한다."""
    now = now_kst()
    try:
        conn.execute("DELETE FROM clauses WHERE document_id = ?", (doc_id,))
        count = 0
        for index, item in enumerate(clauses or []):
            item = dict(item or {})
            body = _text(item, "body")
            clause_no = _text(item, "clause_no")
            clause_key = _text(item, "clause_key") or clause_no or f"문단 {index + 1}"
            conn.execute(
                """INSERT INTO clauses
                   (document_id, clause_key, clause_no, article_no, heading, body,
                    order_index, category, word_count, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    doc_id, clause_key, clause_no,
                    int(item["article_no"]) if item.get("article_no") is not None else 0,
                    _text(item, "heading"), body,
                    int(item["order_index"]) if item.get("order_index") is not None else index,
                    _text(item, "category", "other") or "other",
                    int(item["word_count"]) if item.get("word_count") is not None else len(body.split()),
                    now,
                ),
            )
            count += 1
        conn.execute(
            "UPDATE documents SET clause_count = ?, updated_at = ? WHERE id = ?",
            (count, now_kst(), doc_id),
        )
        conn.commit()
        return count
    except Exception:
        conn.rollback()
        raise


def list_clauses(conn, document_id: int | None = None, category: str | None = None,
                 q: str | None = None) -> list[dict]:
    """조항 목록을 문서 정보와 함께 반환한다."""
    clauses, params = [], []
    if document_id is not None:
        clauses.append("c.document_id = ?"); params.append(document_id)
    if category is not None:
        clauses.append("c.category = ?"); params.append(category)
    if q:
        # LIKE 와일드카드 문자를 이스케이프해 검색어 주입을 막는다.
        q_esc = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        clauses.append(
            "(LOWER(c.heading) LIKE LOWER(?) ESCAPE '\\' OR LOWER(c.body) LIKE LOWER(?) ESCAPE '\\' "
            "OR LOWER(c.clause_key) LIKE LOWER(?) ESCAPE '\\' OR LOWER(c.clause_no) LIKE LOWER(?) ESCAPE '\\')"
        )
        params.extend([f"%{q_esc}%"] * 4)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return rows_dict(conn.execute(
        f"""SELECT c.*, d.title AS document_title, d.doc_type AS doc_type
            FROM clauses c JOIN documents d ON d.id = c.document_id {where}
            ORDER BY c.document_id ASC, c.order_index ASC, c.id ASC""", params
    ).fetchall())


def get_clause(conn, clause_id: int) -> dict | None:
    """조항 단건을 문서 정보와 함께 반환한다."""
    row = conn.execute(
        """SELECT c.*, d.title AS document_title, d.doc_type AS doc_type
           FROM clauses c JOIN documents d ON d.id = c.document_id WHERE c.id = ?""",
        (clause_id,),
    ).fetchone()
    return row_dict(row)


def update_clause_text(conn, clause_id: int, body: str) -> dict | None:
    """조항 본문과 단어 수를 갱신한다."""
    clause = get_clause(conn, clause_id)
    if clause is None:
        return None
    body = str(body or "")
    conn.execute(
        "UPDATE clauses SET body = ?, word_count = ? WHERE id = ?",
        (body, len(body.split()), clause_id),
    )
    conn.execute(
        "UPDATE documents SET updated_at = ? WHERE id = ?",
        (now_kst(), clause["document_id"]),
    )
    conn.commit()
    return get_clause(conn, clause_id)


def replace_facts(conn, doc_id: int, facts: list[dict]) -> int:
    """문서 사실 전체를 교체한다."""
    now = now_kst()
    try:
        conn.execute("DELETE FROM document_facts WHERE document_id = ?", (doc_id,))
        count = 0
        for item in facts or []:
            item = dict(item or {})
            conn.execute(
                """INSERT INTO document_facts
                   (document_id, fact_type, value, clause_key, snippet, created_at)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (doc_id, _text(item, "fact_type"), _text(item, "value"),
                 _text(item, "clause_key"), _text(item, "snippet"), now),
            )
            count += 1
        conn.commit()
        return count
    except Exception:
        conn.rollback()
        raise


def list_facts(conn, document_id: int | None = None, fact_type: str | None = None) -> list[dict]:
    """사실 목록을 문서 제목과 함께 반환한다."""
    clauses, params = [], []
    if document_id is not None:
        clauses.append("f.document_id = ?"); params.append(document_id)
    if fact_type is not None:
        clauses.append("f.fact_type = ?"); params.append(fact_type)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return rows_dict(conn.execute(
        f"""SELECT f.*, d.title AS document_title
            FROM document_facts f JOIN documents d ON d.id = f.document_id {where}
            ORDER BY f.id ASC""", params
    ).fetchall())


# 충돌
def replace_auto_findings(conn, findings: list[dict]) -> int:
    """엔진 충돌을 정렬·재채번하여 교체한다."""
    ordered = sorted(
        [dict(f or {}) for f in (findings or [])],
        key=lambda f: (
            _SEVERITY_ORDER.get(str(f.get("severity") or ""), 99),
            str(f.get("rule_code") or ""), str(f.get("title") or ""),
        ),
    )
    try:
        conn.execute("DELETE FROM findings WHERE source = 'engine'")
        next_number = int(_next_code(conn, "findings", "finding_code", "CNF").split("-")[1])
        now = now_kst()
        for offset, item in enumerate(ordered):
            conn.execute(
                """INSERT INTO findings
                   (finding_code, rule_code, severity, title, description, doc_a_id, doc_b_id,
                    clause_a_id, clause_b_id, evidence_a, evidence_b, recommendation,
                    status, source, detected_at, resolved_at, note)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'open', 'engine', ?, '', '')""",
                (
                    f"CNF-{next_number + offset:03d}",
                    _text(item, "rule_code"), _text(item, "severity", "MEDIUM") or "MEDIUM",
                    _text(item, "title"), _text(item, "description"),
                    _int_or_none(item.get("doc_a_id")), _int_or_none(item.get("doc_b_id")),
                    _int_or_none(item.get("clause_a_id")), _int_or_none(item.get("clause_b_id")),
                    _text(item, "evidence_a"), _text(item, "evidence_b"),
                    _text(item, "recommendation"), now,
                ),
            )
        conn.commit()
        return len(ordered)
    except Exception:
        conn.rollback()
        raise


def list_findings(conn, severity=None, status=None, rule_code=None, document_id=None) -> list[dict]:
    """충돌 목록을 문서 제목과 함께 반환한다."""
    clauses, params = [], []
    if severity is not None:
        clauses.append("f.severity = ?"); params.append(severity)
    if status is not None:
        clauses.append("f.status = ?"); params.append(status)
    if rule_code is not None:
        clauses.append("f.rule_code = ?"); params.append(rule_code)
    if document_id is not None:
        clauses.append("(f.doc_a_id = ? OR f.doc_b_id = ?)"); params.extend([document_id, document_id])
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return rows_dict(conn.execute(
        f"""SELECT f.*, da.title AS doc_a_title, db.title AS doc_b_title
            FROM findings f
            LEFT JOIN documents da ON da.id = f.doc_a_id
            LEFT JOIN documents db ON db.id = f.doc_b_id {where}
            ORDER BY CASE f.severity WHEN 'CRITICAL' THEN 0 WHEN 'HIGH' THEN 1
                     WHEN 'MEDIUM' THEN 2 WHEN 'LOW' THEN 3 ELSE 4 END,
                     f.rule_code ASC, f.id ASC""", params
    ).fetchall())


def get_finding(conn, finding_id: int) -> dict | None:
    """충돌 단건을 반환한다."""
    row = conn.execute(
        """SELECT f.*, da.title AS doc_a_title, db.title AS doc_b_title
           FROM findings f
           LEFT JOIN documents da ON da.id = f.doc_a_id
           LEFT JOIN documents db ON db.id = f.doc_b_id WHERE f.id = ?""",
        (finding_id,),
    ).fetchone()
    return row_dict(row)


def update_finding_status(conn, finding_id: int, status: str, note: str = "") -> dict | None:
    """충돌 상태를 변경한다."""
    if status not in {"open", "resolved", "ignored"}:
        raise ValueError(f"허용되지 않은 상태: {status}")
    if get_finding(conn, finding_id) is None:
        return None
    resolved_at = now_kst() if status in {"resolved", "ignored"} else ""
    if note:
        conn.execute(
            "UPDATE findings SET status = ?, resolved_at = ?, note = ? WHERE id = ?",
            (status, resolved_at, str(note), finding_id),
        )
    else:
        conn.execute(
            "UPDATE findings SET status = ?, resolved_at = ? WHERE id = ?",
            (status, resolved_at, finding_id),
        )
    conn.commit()
    audit(conn, "finding.status", "finding", finding_id, status)
    return get_finding(conn, finding_id)


def finding_counts(conn) -> dict:
    """충돌 집계를 반환한다."""
    by_severity = {key: 0 for key in ("CRITICAL", "HIGH", "MEDIUM", "LOW")}
    for row in conn.execute("SELECT severity, COUNT(*) AS n FROM findings GROUP BY severity"):
        if row["severity"] in by_severity:
            by_severity[row["severity"]] = int(row["n"])
    by_status = {key: 0 for key in ("open", "resolved", "ignored")}
    for row in conn.execute("SELECT status, COUNT(*) AS n FROM findings GROUP BY status"):
        if row["status"] in by_status:
            by_status[row["status"]] = int(row["n"])
    by_rule = [
        {"rule_code": str(r["rule_code"]), "count": int(r["n"])}
        for r in conn.execute(
            "SELECT rule_code, COUNT(*) AS n FROM findings GROUP BY rule_code ORDER BY rule_code ASC"
        )
    ]
    total = int(conn.execute("SELECT COUNT(*) FROM findings").fetchone()[0])
    return {
        "by_severity": by_severity,
        "by_status": by_status,
        "by_rule": by_rule,
        "open": by_status["open"],
        "total": total,
    }


# 개정안
def create_amendment(conn, data: dict) -> int:
    """개정안을 생성하고 새 id를 반환한다."""
    data = dict(data or {})
    if data.get("document_id") is None or data.get("document_id") == "":
        raise ValueError("document_id는 필수입니다")
    title = _text(data, "title").strip()
    if not title:
        raise ValueError("title은 필수입니다")
    status = _text(data, "status", "draft") or "draft"
    if status not in _AMENDMENT_STATUSES:
        raise ValueError(f"허용되지 않은 상태: {status}")
    code = _text(data, "amendment_code").strip()
    if code:
        _check_unique(conn, "amendments", "amendment_code", code)
    else:
        code = _next_code(conn, "amendments", "amendment_code", "AMD")
    now = now_kst()
    values = {
        "amendment_code": code,
        "finding_id": _int_or_none(data.get("finding_id")),
        "document_id": int(data["document_id"]),
        "clause_id": _int_or_none(data.get("clause_id")),
        "target_section": _text(data, "target_section"),
        "title": title,
        "rationale": _text(data, "rationale"),
        "original_text": _text(data, "original_text"),
        "proposed_text": _text(data, "proposed_text"),
        "diff_json": _text(data, "diff_json", "{}") or "{}",
        "severity": _text(data, "severity", "MEDIUM") or "MEDIUM",
        "status": status,
        "created_by": _text(data, "created_by", "local") or "local",
        "created_at": now,
        "updated_at": now,
        "decided_at": _text(data, "decided_at"),
        "decision_note": _text(data, "decision_note"),
    }
    cols = list(values)
    try:
        cur = conn.execute(
            f"INSERT INTO amendments ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
            [values[c] for c in cols],
        )
        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ValueError(str(exc)) from exc
    amendment_id = int(cur.lastrowid)
    audit(conn, "amendment.create", "amendment", amendment_id, code)
    return amendment_id


def get_amendment(conn, amendment_id: int) -> dict | None:
    """개정안 단건을 반환한다."""
    row = conn.execute(
        """SELECT a.*, d.title AS document_title
           FROM amendments a JOIN documents d ON d.id = a.document_id WHERE a.id = ?""",
        (amendment_id,),
    ).fetchone()
    return row_dict(row)


def list_amendments(conn, status=None, document_id=None) -> list[dict]:
    """개정안 목록을 반환한다."""
    clauses, params = [], []
    if status is not None:
        clauses.append("a.status = ?"); params.append(status)
    if document_id is not None:
        clauses.append("a.document_id = ?"); params.append(document_id)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return rows_dict(conn.execute(
        f"""SELECT a.*, d.title AS document_title
            FROM amendments a JOIN documents d ON d.id = a.document_id {where}
            ORDER BY a.id ASC""", params
    ).fetchall())


def update_amendment(conn, amendment_id: int, data: dict) -> dict | None:
    """허용 필드만 개정안에 반영한다."""
    if get_amendment(conn, amendment_id) is None:
        return None
    data = dict(data or {})
    allowed = (
        "title", "target_section", "rationale", "original_text", "proposed_text",
        "diff_json", "severity", "status", "clause_id", "decided_at", "decision_note",
        "finding_id", "document_id", "created_by",
    )
    updates = {k: data[k] for k in allowed if k in data}
    if "status" in updates and updates["status"] not in _AMENDMENT_STATUSES:
        raise ValueError(f"허용되지 않은 상태: {updates['status']}")
    updates["updated_at"] = now_kst()
    assignments = ", ".join(f"{k} = ?" for k in updates)
    try:
        conn.execute(f"UPDATE amendments SET {assignments} WHERE id = ?", [*updates.values(), amendment_id])
        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ValueError(str(exc)) from exc
    audit(conn, "amendment.update", "amendment", amendment_id)
    return get_amendment(conn, amendment_id)


def delete_amendment(conn, amendment_id: int) -> bool:
    """개정안을 삭제한다."""
    cur = conn.execute("DELETE FROM amendments WHERE id = ?", (amendment_id,))
    conn.commit()
    if cur.rowcount == 0:
        return False
    audit(conn, "amendment.delete", "amendment", amendment_id)
    return True


def set_amendment_status(conn, amendment_id: int, status: str, note: str = "",
                         decided: bool = False) -> bool:
    """개정안 상태를 저장한다."""
    if status not in _AMENDMENT_STATUSES:
        raise ValueError(f"허용되지 않은 상태: {status}")
    if get_amendment(conn, amendment_id) is None:
        return False
    updates: dict[str, Any] = {"status": status, "updated_at": now_kst()}
    if note:
        updates["decision_note"] = str(note)
    if decided:
        updates["decided_at"] = now_kst()
    assignments = ", ".join(f"{k} = ?" for k in updates)
    conn.execute(f"UPDATE amendments SET {assignments} WHERE id = ?", [*updates.values(), amendment_id])
    conn.commit()
    audit(conn, "amendment.transition", "amendment", amendment_id, status)
    return True


def add_amendment_event(conn, amendment_id: int, from_status: str, to_status: str,
                        note: str = "", actor: str = "local") -> int:
    """개정안 이벤트를 기록한다."""
    cur = conn.execute(
        """INSERT INTO amendment_events
           (amendment_id, from_status, to_status, note, actor, created_at)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (amendment_id, str(from_status or ""), str(to_status), str(note or ""),
         str(actor or "local"), now_kst()),
    )
    conn.commit()
    return int(cur.lastrowid)


def list_amendment_events(conn, amendment_id: int) -> list[dict]:
    """개정안 이벤트 목록을 반환한다."""
    return rows_dict(conn.execute(
        "SELECT * FROM amendment_events WHERE amendment_id = ? ORDER BY id ASC", (amendment_id,)
    ).fetchall())


# 체크리스트
def seed_checklist(conn, items: list[dict]) -> int:
    """누락된 체크리스트 항목만 삽입한다."""
    inserted = 0
    now = now_kst()
    try:
        for item in items or []:
            item = dict(item or {})
            item_code = _text(item, "item_code").strip()
            title = _text(item, "title").strip()
            if not item_code or not title:
                raise ValueError("item_code와 title은 필수입니다")
            if conn.execute(
                "SELECT 1 FROM checklist_items WHERE item_code = ?", (item_code,)
            ).fetchone():
                continue
            conn.execute(
                """INSERT INTO checklist_items
                   (item_code, article, title, description, category, weight,
                    severity_if_missing, status, result_reason, evidence_note,
                    linked_clause_id, linked_doc_id, manual_override, evaluated_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    item_code, _text(item, "article"), title, _text(item, "description"),
                    _text(item, "category", "other") or "other",
                    float(item["weight"]) if item.get("weight") is not None else 5.0,
                    _text(item, "severity_if_missing", "HIGH") or "HIGH",
                    _text(item, "status", "not_assessed") or "not_assessed",
                    _text(item, "result_reason"), _text(item, "evidence_note"),
                    _int_or_none(item.get("linked_clause_id")),
                    _int_or_none(item.get("linked_doc_id")),
                    int(item["manual_override"]) if item.get("manual_override") is not None else 0,
                    _text(item, "evaluated_at"), now,
                ),
            )
            inserted += 1
        conn.commit()
        return inserted
    except Exception:
        conn.rollback()
        raise


def list_checklist(conn) -> list[dict]:
    """체크리스트 전체를 반환한다."""
    return rows_dict(conn.execute(
        "SELECT * FROM checklist_items ORDER BY item_code ASC"
    ).fetchall())


def get_checklist_item(conn, item_code: str) -> dict | None:
    """체크리스트 항목 단건을 반환한다."""
    return row_dict(conn.execute(
        "SELECT * FROM checklist_items WHERE item_code = ?", (item_code,)
    ).fetchone())


def update_checklist_item(conn, item_code: str, data: dict) -> dict | None:
    """체크리스트 항목을 갱신한다."""
    if get_checklist_item(conn, item_code) is None:
        return None
    data = dict(data or {})
    allowed = (
        "article", "title", "description", "category", "weight", "severity_if_missing",
        "status", "result_reason", "evidence_note", "linked_clause_id", "linked_doc_id",
        "manual_override", "evaluated_at",
    )
    updates = {k: data[k] for k in allowed if k in data}
    if "status" in updates and updates["status"] not in _CHECKLIST_STATUSES:
        raise ValueError(f"허용되지 않은 상태: {updates['status']}")
    updates["updated_at"] = now_kst()
    assignments = ", ".join(f"{k} = ?" for k in updates)
    conn.execute(
        f"UPDATE checklist_items SET {assignments} WHERE item_code = ?",
        [*updates.values(), item_code],
    )
    conn.commit()
    return get_checklist_item(conn, item_code)


# 증빙
def create_evidence(conn, data: dict) -> int:
    """증빙을 생성하고 새 id를 반환한다."""
    data = dict(data or {})
    title = _text(data, "title").strip()
    if not title:
        raise ValueError("title은 필수입니다")
    # 파일 메타데이터는 body에서 받지 않고 전용 업로드 경로로만 설정한다.
    status = _text(data, "status", "valid") or "valid"
    if status not in _EVIDENCE_STATUSES:
        raise ValueError("허용되지 않은 증빙 상태입니다")
    code = _text(data, "evidence_code").strip()
    if code:
        _check_unique(conn, "evidence", "evidence_code", code)
    else:
        code = _next_code(conn, "evidence", "evidence_code", "EV")
    now = now_kst()
    values = {
        "evidence_code": code,
        "title": title,
        "evidence_type": _text(data, "evidence_type", "other") or "other",
        "related_item_code": _text(data, "related_item_code"),
        "document_id": _int_or_none(data.get("document_id")),
        "file_name": _text(data, "file_name"),
        "file_path": "",
        "sha256": "",
        "byte_size": 0,
        "owner_dept": _text(data, "owner_dept"),
        "collected_date": _text(data, "collected_date"),
        "expiry_date": _text(data, "expiry_date"),
        "status": status,
        "note": _text(data, "note"),
        "uploaded_at": now,
        "updated_at": now,
    }
    cols = list(values)
    try:
        cur = conn.execute(
            f"INSERT INTO evidence ({','.join(cols)}) VALUES ({','.join('?' for _ in cols)})",
            [values[c] for c in cols],
        )
        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ValueError(str(exc)) from exc
    evidence_id = int(cur.lastrowid)
    audit(conn, "evidence.create", "evidence", evidence_id, code)
    return evidence_id


def get_evidence(conn, evidence_id: int) -> dict | None:
    """증빙 단건을 반환한다."""
    return row_dict(conn.execute(
        "SELECT * FROM evidence WHERE id = ?", (evidence_id,)
    ).fetchone())


def list_evidence(conn, status=None, evidence_type=None) -> list[dict]:
    """증빙 목록을 반환한다."""
    clauses, params = [], []
    if status is not None:
        clauses.append("status = ?"); params.append(status)
    if evidence_type is not None:
        clauses.append("evidence_type = ?"); params.append(evidence_type)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    return rows_dict(conn.execute(
        f"SELECT * FROM evidence {where} ORDER BY id ASC", params
    ).fetchall())


def update_evidence(conn, evidence_id: int, data: dict) -> dict | None:
    """증빙을 갱신한다."""
    if get_evidence(conn, evidence_id) is None:
        return None
    data = dict(data or {})
    # 파일 메타데이터와 채번 코드는 화이트리스트에서 제외해 무시한다.
    allowed = (
        "title", "evidence_type", "related_item_code", "document_id", "file_name",
        "owner_dept", "collected_date", "expiry_date", "status", "note",
    )
    updates = {k: data[k] for k in allowed if k in data}
    if "status" in updates and updates["status"] not in _EVIDENCE_STATUSES:
        raise ValueError("허용되지 않은 증빙 상태입니다")
    updates["updated_at"] = now_kst()
    assignments = ", ".join(f"{k} = ?" for k in updates)
    try:
        conn.execute(f"UPDATE evidence SET {assignments} WHERE id = ?", [*updates.values(), evidence_id])
        conn.commit()
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        raise ValueError(str(exc)) from exc
    audit(conn, "evidence.update", "evidence", evidence_id)
    return get_evidence(conn, evidence_id)


def delete_evidence(conn, evidence_id: int) -> bool:
    """증빙 행을 삭제한다."""
    cur = conn.execute("DELETE FROM evidence WHERE id = ?", (evidence_id,))
    conn.commit()
    if cur.rowcount == 0:
        return False
    audit(conn, "evidence.delete", "evidence", evidence_id)
    return True


def update_evidence_file(conn, evidence_id: int, file_name: str, file_path: str,
                         sha256: str, byte_size: int) -> dict | None:
    """증빙 파일 메타데이터를 갱신한다."""
    if get_evidence(conn, evidence_id) is None:
        return None
    now = now_kst()
    conn.execute(
        """UPDATE evidence SET file_name = ?, file_path = ?, sha256 = ?, byte_size = ?,
           uploaded_at = ?, updated_at = ? WHERE id = ?""",
        (str(file_name), str(file_path), str(sha256), int(byte_size), now, now, evidence_id),
    )
    conn.commit()
    audit(conn, "evidence.file", "evidence", evidence_id, str(file_name))
    return get_evidence(conn, evidence_id)


# 감사 로그
def list_audit(conn, limit: int = 100, action: str | None = None,
               entity: str | None = None) -> list[dict]:
    """감사 로그를 최신순으로 반환한다."""
    limit = max(1, min(1000, int(limit)))
    clauses, params = [], []
    if action is not None:
        clauses.append("action = ?"); params.append(action)
    if entity is not None:
        clauses.append("entity = ?"); params.append(entity)
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    params.append(limit)
    return rows_dict(conn.execute(
        f"""SELECT id, ts, actor, action, entity, entity_id, detail
            FROM audit_log {where} ORDER BY ts DESC, id DESC LIMIT ?""", params
    ).fetchall())
