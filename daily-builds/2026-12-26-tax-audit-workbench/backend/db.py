"""SQLite persistence layer for LedgerGuard.

All state (workspaces, transactions, findings, reconciliations, rules,
checklist, audit log) lives in a single local SQLite file. No external
service is required.
"""
from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone, timedelta
from pathlib import Path

KST = timezone(timedelta(hours=9))

REVIEW_STATUSES = ("미검토", "확인완료", "보완요청", "제외")
CHECKLIST_STATUSES = ("대기", "완료", "해당없음")

SCHEMA = """
CREATE TABLE IF NOT EXISTS workspaces (
  id TEXT PRIMARY KEY,
  name TEXT NOT NULL,
  period_start TEXT DEFAULT '',
  period_end TEXT DEFAULT '',
  is_demo INTEGER DEFAULT 0,
  created_at TEXT NOT NULL,
  meta TEXT DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS transactions (
  id TEXT NOT NULL,
  workspace_id TEXT NOT NULL,
  source TEXT NOT NULL,
  direction TEXT DEFAULT 'out',
  txn_date TEXT NOT NULL,
  txn_time TEXT DEFAULT '',
  merchant TEXT NOT NULL DEFAULT '',
  merchant_key TEXT NOT NULL DEFAULT '',
  biz_no TEXT DEFAULT '',
  amount INTEGER NOT NULL DEFAULT 0,
  given_supply INTEGER,
  given_vat INTEGER,
  supply_amount INTEGER,
  vat_amount INTEGER,
  card_no TEXT DEFAULT '',
  approval_no TEXT DEFAULT '',
  evidence_no TEXT DEFAULT '',
  evidence_type TEXT DEFAULT '',
  memo TEXT DEFAULT '',
  account_code TEXT,
  account_name TEXT DEFAULT '',
  vat_treatment TEXT DEFAULT 'NONE',
  confidence REAL DEFAULT 0,
  class_reason TEXT DEFAULT '',
  journal TEXT DEFAULT '[]',
  review_status TEXT DEFAULT '미검토',
  review_memo TEXT DEFAULT '',
  raw TEXT DEFAULT '{}',
  file_name TEXT DEFAULT '',
  file_hash TEXT DEFAULT '',
  row_no INTEGER DEFAULT 0,
  created_at TEXT NOT NULL,
  PRIMARY KEY (workspace_id, id)
);
CREATE INDEX IF NOT EXISTS idx_txn_ws ON transactions(workspace_id);
CREATE INDEX IF NOT EXISTS idx_txn_ws_source ON transactions(workspace_id, source);

CREATE TABLE IF NOT EXISTS findings (
  id TEXT NOT NULL,
  workspace_id TEXT NOT NULL,
  code TEXT NOT NULL,
  severity TEXT NOT NULL,
  title TEXT NOT NULL,
  reason TEXT NOT NULL,
  recommendation TEXT NOT NULL,
  risk_points INTEGER DEFAULT 0,
  transaction_ids TEXT DEFAULT '[]',
  status TEXT DEFAULT '미검토',
  memo TEXT DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (workspace_id, id)
);
CREATE INDEX IF NOT EXISTS idx_finding_ws ON findings(workspace_id);

CREATE TABLE IF NOT EXISTS reconciliations (
  id TEXT NOT NULL,
  workspace_id TEXT NOT NULL,
  match_type TEXT NOT NULL,
  status TEXT NOT NULL,
  card_txn_id TEXT,
  bank_txn_id TEXT,
  invoice_txn_id TEXT,
  detail TEXT DEFAULT '',
  amount_diff INTEGER DEFAULT 0,
  date_diff INTEGER DEFAULT 0,
  score INTEGER DEFAULT 0,
  created_at TEXT NOT NULL,
  PRIMARY KEY (workspace_id, id)
);
CREATE INDEX IF NOT EXISTS idx_recon_ws ON reconciliations(workspace_id);

CREATE TABLE IF NOT EXISTS rules (
  id TEXT PRIMARY KEY,
  account_code TEXT NOT NULL,
  account_name TEXT NOT NULL,
  keywords TEXT NOT NULL DEFAULT '[]',
  excludes TEXT NOT NULL DEFAULT '[]',
  priority INTEGER DEFAULT 50,
  vat_deductible INTEGER,
  source TEXT DEFAULT 'default',
  active INTEGER DEFAULT 1,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS overrides (
  id TEXT NOT NULL,
  workspace_id TEXT NOT NULL,
  merchant_key TEXT NOT NULL,
  account_code TEXT NOT NULL,
  account_name TEXT NOT NULL,
  created_at TEXT NOT NULL,
  PRIMARY KEY (workspace_id, merchant_key)
);

CREATE TABLE IF NOT EXISTS checklist (
  id TEXT NOT NULL,
  workspace_id TEXT NOT NULL,
  code TEXT NOT NULL,
  category TEXT DEFAULT '',
  title TEXT NOT NULL,
  detail TEXT DEFAULT '',
  status TEXT DEFAULT '대기',
  memo TEXT DEFAULT '',
  sort_order INTEGER DEFAULT 0,
  updated_at TEXT NOT NULL,
  PRIMARY KEY (workspace_id, code)
);

CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  workspace_id TEXT,
  ts TEXT NOT NULL,
  actor TEXT DEFAULT 'system',
  action TEXT NOT NULL,
  detail TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT
);
"""

_DEFAULT_RULES_LOCK = threading.Lock()


def now_iso() -> str:
    return datetime.now(KST).strftime("%Y-%m-%d %H:%M:%S")


def new_id(prefix: str = "") -> str:
    token = uuid.uuid4().hex[:12]
    return f"{prefix}{token}" if prefix else token


def connect(db_path: str) -> sqlite3.Connection:
    path = Path(db_path)
    if path.parent and str(path.parent) not in ("", "."):
        path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.executescript(SCHEMA)
    seed_default_rules(conn)
    conn.commit()


def seed_default_rules(conn: sqlite3.Connection) -> None:
    """Insert the built-in deterministic rule set once."""
    from .classifier import DEFAULT_RULES  # local import to avoid cycles

    with _DEFAULT_RULES_LOCK:
        cur = conn.execute("SELECT COUNT(*) AS c FROM rules WHERE source='default'")
        if cur.fetchone()["c"] > 0:
            return
        ts = now_iso()
        for rule in DEFAULT_RULES:
            conn.execute(
                """INSERT OR REPLACE INTO rules
                   (id, account_code, account_name, keywords, excludes, priority,
                    vat_deductible, source, active, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    rule["id"],
                    rule["account_code"],
                    rule["account_name"],
                    json.dumps(rule["keywords"], ensure_ascii=False),
                    json.dumps(rule.get("excludes", []), ensure_ascii=False),
                    int(rule.get("priority", 50)),
                    None
                    if rule.get("vat_deductible") is None
                    else int(bool(rule["vat_deductible"])),
                    "default",
                    1,
                    ts,
                ),
            )


def log_action(conn: sqlite3.Connection, workspace_id, action: str, detail: str = "", actor: str = "system") -> None:
    conn.execute(
        "INSERT INTO audit_log (workspace_id, ts, actor, action, detail) VALUES (?,?,?,?,?)",
        (workspace_id, now_iso(), actor, action, detail[:2000]),
    )


def get_workspace(conn: sqlite3.Connection, workspace_id: str):
    row = conn.execute("SELECT * FROM workspaces WHERE id=?", (workspace_id,)).fetchone()
    return dict(row) if row else None


def list_workspaces(conn: sqlite3.Connection):
    rows = conn.execute(
        "SELECT w.*, (SELECT COUNT(*) FROM transactions t WHERE t.workspace_id=w.id) AS txn_count "
        "FROM workspaces w ORDER BY w.created_at DESC"
    ).fetchall()
    return [dict(r) for r in rows]


def create_workspace(conn: sqlite3.Connection, name: str, period_start: str = "", period_end: str = "", is_demo: bool = False) -> str:
    ws_id = new_id("ws_")
    conn.execute(
        "INSERT INTO workspaces (id, name, period_start, period_end, is_demo, created_at) VALUES (?,?,?,?,?,?)",
        (ws_id, name, period_start, period_end, int(bool(is_demo)), now_iso()),
    )
    log_action(conn, ws_id, "workspace.create", f"name={name}")
    conn.commit()
    return ws_id


def row_to_txn(row: sqlite3.Row) -> dict:
    d = dict(row)
    for key in ("journal", "raw"):
        try:
            d[key] = json.loads(d.get(key) or ("[]" if key == "journal" else "{}"))
        except (ValueError, TypeError):
            d[key] = [] if key == "journal" else {}
    return d


def list_rules(conn: sqlite3.Connection, include_inactive: bool = True):
    sql = "SELECT * FROM rules"
    if not include_inactive:
        sql += " WHERE active=1"
    sql += " ORDER BY priority DESC, id ASC"
    out = []
    for r in conn.execute(sql).fetchall():
        d = dict(r)
        d["keywords"] = json.loads(d["keywords"] or "[]")
        d["excludes"] = json.loads(d["excludes"] or "[]")
        out.append(d)
    return out


def list_overrides(conn: sqlite3.Connection, workspace_id: str):
    rows = conn.execute(
        "SELECT * FROM overrides WHERE workspace_id=? ORDER BY created_at DESC", (workspace_id,)
    ).fetchall()
    return [dict(r) for r in rows]
