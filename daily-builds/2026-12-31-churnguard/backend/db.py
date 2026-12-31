from __future__ import annotations

"""ChurnGuard SQLite 저장소 공개 API 모듈."""

import json
import sqlite3
from datetime import date, datetime, timedelta, timezone

# 한국 표준시 시간대 상수
KST = timezone(timedelta(hours=9))

# 행 수 조회 허용 테이블 화이트리스트
_COUNT_TABLES = {
    "accounts", "account_users", "usage_daily", "invoices",
    "onboarding_milestones", "tickets", "signals", "playbooks",
    "playbook_runs", "playbook_activity", "audit_log", "settings",
}

# 전체 스키마와 인덱스 정의
SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  industry TEXT NOT NULL DEFAULT '기타',
  segment TEXT NOT NULL DEFAULT 'SMB',
  plan TEXT NOT NULL DEFAULT 'Starter',
  mrr REAL NOT NULL DEFAULT 0,
  seats_licensed INTEGER NOT NULL DEFAULT 1,
  csm_owner TEXT NOT NULL DEFAULT '',
  signup_date TEXT NOT NULL,
  contract_start_date TEXT NOT NULL,
  renewal_date TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'active',
  churned_at TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS account_users (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  name TEXT NOT NULL,
  role TEXT NOT NULL DEFAULT 'member',
  is_champion INTEGER NOT NULL DEFAULT 0,
  joined_at TEXT NOT NULL DEFAULT '',
  left_at TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS usage_daily (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  usage_date TEXT NOT NULL,
  active_seats INTEGER NOT NULL DEFAULT 0,
  sessions INTEGER NOT NULL DEFAULT 0,
  key_actions INTEGER NOT NULL DEFAULT 0,
  api_calls INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL,
  UNIQUE(account_id, usage_date)
);
CREATE TABLE IF NOT EXISTS invoices (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  invoice_number TEXT NOT NULL UNIQUE,
  invoice_date TEXT NOT NULL,
  due_date TEXT NOT NULL,
  amount REAL NOT NULL DEFAULT 0,
  status TEXT NOT NULL DEFAULT 'paid',
  paid_at TEXT NOT NULL DEFAULT '',
  failure_reason TEXT NOT NULL DEFAULT '',
  attempt_count INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS onboarding_milestones (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  milestone_code TEXT NOT NULL,
  milestone_name TEXT NOT NULL,
  sequence INTEGER NOT NULL DEFAULT 1,
  target_day INTEGER NOT NULL DEFAULT 7,
  completed_at TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  UNIQUE(account_id, milestone_code)
);
CREATE TABLE IF NOT EXISTS tickets (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  ticket_number TEXT NOT NULL UNIQUE,
  subject TEXT NOT NULL DEFAULT '',
  category TEXT NOT NULL DEFAULT 'how_to',
  priority TEXT NOT NULL DEFAULT 'medium',
  status TEXT NOT NULL DEFAULT 'open',
  opened_at TEXT NOT NULL,
  closed_at TEXT NOT NULL DEFAULT '',
  csat INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS signals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  signal_code TEXT NOT NULL,
  severity TEXT NOT NULL,
  title TEXT NOT NULL,
  detail TEXT NOT NULL DEFAULT '',
  value REAL NOT NULL DEFAULT 0,
  threshold REAL NOT NULL DEFAULT 0,
  detected_at TEXT NOT NULL,
  acknowledged INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS playbooks (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT 'usage',
  trigger_signal TEXT NOT NULL,
  description TEXT NOT NULL DEFAULT '',
  steps_json TEXT NOT NULL DEFAULT '[]',
  owner_role TEXT NOT NULL DEFAULT 'CSM',
  sla_days INTEGER NOT NULL DEFAULT 7,
  priority TEXT NOT NULL DEFAULT 'medium',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS playbook_runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_code TEXT NOT NULL UNIQUE,
  playbook_id INTEGER NOT NULL REFERENCES playbooks(id) ON DELETE CASCADE,
  account_id INTEGER NOT NULL REFERENCES accounts(id) ON DELETE CASCADE,
  signal_code TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'open',
  assigned_to TEXT NOT NULL DEFAULT '',
  due_date TEXT NOT NULL DEFAULT '',
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  completed_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS playbook_activity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id INTEGER NOT NULL REFERENCES playbook_runs(id) ON DELETE CASCADE,
  from_status TEXT NOT NULL DEFAULT '',
  to_status TEXT NOT NULL,
  note TEXT NOT NULL DEFAULT '',
  actor TEXT NOT NULL DEFAULT 'system',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  actor TEXT NOT NULL,
  action TEXT NOT NULL,
  entity TEXT NOT NULL DEFAULT '',
  entity_id TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_usage_daily_account_date ON usage_daily(account_id, usage_date);
CREATE INDEX IF NOT EXISTS idx_invoices_account_status ON invoices(account_id, status);
CREATE INDEX IF NOT EXISTS idx_tickets_account_opened ON tickets(account_id, opened_at);
CREATE INDEX IF NOT EXISTS idx_signals_account_code ON signals(account_id, signal_code);
CREATE INDEX IF NOT EXISTS idx_signals_severity ON signals(severity);
CREATE INDEX IF NOT EXISTS idx_runs_account_status ON playbook_runs(account_id, status);
CREATE INDEX IF NOT EXISTS idx_runs_status ON playbook_runs(status);
CREATE INDEX IF NOT EXISTS idx_activity_run ON playbook_activity(run_id);
CREATE INDEX IF NOT EXISTS idx_audit_id_desc ON audit_log(id DESC);
"""


def _to_float(value) -> float | None:
    """숫자로 변환하고 실패하면 None을 반환한다."""
    try:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        return float(str(value).replace(",", ""))
    except (TypeError, ValueError):
        return None


def _to_int(value, default: int = 0) -> int:
    """정수로 변환하고 실패하면 기본값을 반환한다."""
    try:
        if value is None or (isinstance(value, str) and not value.strip()):
            return default
        return int(float(str(value).replace(",", "")))
    except (TypeError, ValueError):
        return default


def _validate_date(value: str) -> str:
    """날짜 형식을 검증하고 ISO 문자열을 반환한다."""
    try:
        return date.fromisoformat(str(value).strip()).isoformat()
    except (TypeError, ValueError):
        raise ValueError("invalid_date") from None


def _date_or_default(value, default: str) -> str:
    """빈 값이면 기본 날짜를, 아니면 검증한 날짜를 반환한다."""
    text = str(value or "").strip()
    return _validate_date(text) if text else default


def _optional_date(value) -> str:
    """빈 문자열을 허용하는 날짜 값을 검증한다."""
    text = str(value or "").strip()
    return _validate_date(text) if text else ""


def _truthy(value) -> int:
    """다양한 참 표기를 0 또는 1로 변환한다."""
    if isinstance(value, str):
        return 1 if value.strip().lower() in {"1", "true", "y", "yes", "예"} else 0
    return int(bool(value))


def connect(db_path: str) -> sqlite3.Connection:
    """SQLite 연결을 만들고 필요한 프라그마를 적용한다."""
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        conn.execute("PRAGMA journal_mode=WAL")
    except sqlite3.Error:
        pass
    conn.execute("PRAGMA busy_timeout=5000")
    return conn


def init_db(db_path: str) -> sqlite3.Connection:
    """전체 스키마와 인덱스를 생성한 뒤 연결을 반환한다."""
    conn = connect(db_path)
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def now_kst() -> str:
    """현재 KST 시각을 ISO 문자열로 반환한다."""
    return datetime.now(timezone(timedelta(hours=9))).isoformat(timespec="seconds")


def today_kst() -> str:
    """오늘 KST 날짜를 반환한다."""
    return datetime.now(KST).strftime("%Y-%m-%d")


def add_days(date_str: str, days: int) -> str:
    """날짜에 지정한 일수를 더한다."""
    try:
        base = date.fromisoformat(str(date_str).strip())
    except (TypeError, ValueError):
        raise ValueError("invalid_date") from None
    return (base + timedelta(days=int(days))).isoformat()


def log_audit(conn, actor: str, action: str, entity: str = "", entity_id: str = "", detail: str = "") -> None:
    """감사 로그 한 건을 삽입한다."""
    conn.execute(
        "INSERT INTO audit_log(actor, action, entity, entity_id, detail, created_at) VALUES(?,?,?,?,?,?)",
        (str(actor), str(action), str(entity or ""), str(entity_id), str(detail), now_kst()),
    )


def list_audit(conn, limit: int = 100) -> list[dict]:
    """감사 로그를 최신순으로 조회한다."""
    try:
        n = int(limit)
    except (TypeError, ValueError):
        n = 100
    n = max(1, min(500, n))
    rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (n,)).fetchall()
    return [dict(r) for r in rows]


def count_rows(conn, table: str) -> int:
    """화이트리스트 테이블의 행 수를 반환한다."""
    if table not in _COUNT_TABLES:
        return 0
    row = conn.execute(f"SELECT COUNT(*) AS c FROM {table}").fetchone()
    return int(row["c"])


def get_setting(conn, key: str, default: str | None = None) -> str | None:
    """설정값을 조회하고 없으면 기본값을 반환한다."""
    row = conn.execute("SELECT value FROM settings WHERE key=?", (str(key),)).fetchone()
    return str(row["value"]) if row else default


def set_setting(conn, key: str, value: str) -> None:
    """설정값을 저장한다."""
    conn.execute("INSERT OR REPLACE INTO settings(key, value) VALUES(?,?)", (str(key), str(value)))


def reset_all_data(conn) -> None:
    """모든 업무 데이터를 삭제하고 커밋한다."""
    for table in (
        "playbook_activity", "playbook_runs", "signals", "tickets",
        "onboarding_milestones", "invoices", "usage_daily", "account_users",
        "accounts", "playbooks", "audit_log", "settings",
    ):
        conn.execute(f"DELETE FROM {table}")
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
    ).fetchone()
    if row:
        conn.execute("DELETE FROM sqlite_sequence")
    conn.commit()


def next_account_code(conn) -> str:
    """다음 계정 코드를 채번한다."""
    rows = conn.execute(
        "SELECT account_code FROM accounts WHERE account_code LIKE 'ACC-%'"
    ).fetchall()
    best = 0
    for row in rows:
        suffix = str(row["account_code"])[4:]
        if suffix.isdigit():
            best = max(best, int(suffix))
    return f"ACC-{best + 1:04d}"


def list_accounts(conn, include_churned: bool = False) -> list[dict]:
    """계정 목록을 코드순으로 조회한다."""
    sql = "SELECT * FROM accounts"
    if not include_churned:
        sql += " WHERE status='active'"
    sql += " ORDER BY account_code ASC"
    return [dict(r) for r in conn.execute(sql).fetchall()]


def get_account(conn, account_id: int) -> dict | None:
    """계정 한 건을 조회한다."""
    row = conn.execute("SELECT * FROM accounts WHERE id=?", (int(account_id),)).fetchone()
    return dict(row) if row else None


def get_account_by_code(conn, account_code: str) -> dict | None:
    """계정 코드로 계정을 대소문자 무시 조회한다."""
    row = conn.execute(
        "SELECT * FROM accounts WHERE lower(account_code)=lower(?)",
        (str(account_code),),
    ).fetchone()
    return dict(row) if row else None


def create_account(conn, data: dict) -> dict:
    """계정을 생성하고 생성된 행을 반환한다."""
    data = data or {}
    name = str(data.get("name") or "").strip()
    if not name:
        raise ValueError("name_required")
    code = str(data.get("account_code") or "").strip() or next_account_code(conn)
    if get_account_by_code(conn, code):
        raise ValueError("duplicate_account_code")
    signup = _date_or_default(data.get("signup_date"), today_kst())
    contract = _date_or_default(data.get("contract_start_date"), signup)
    renewal = _date_or_default(data.get("renewal_date"), add_days(contract, 365))
    segment = data.get("segment") if data.get("segment") in {"SMB", "Mid-Market", "Enterprise"} else "SMB"
    plan = data.get("plan") if data.get("plan") in {"Starter", "Growth", "Scale", "Enterprise"} else "Starter"
    status = data.get("status") if data.get("status") in {"active", "churned"} else "active"
    mrr = _to_float(data.get("mrr"))
    mrr = max(0.0, mrr) if mrr is not None else 0.0
    seats = _to_int(data.get("seats_licensed"), 1)
    seats = seats if seats >= 1 else 1
    churned_at = _optional_date(data.get("churned_at"))
    if status == "churned" and not churned_at:
        churned_at = today_kst()
    cur = conn.execute(
        """INSERT INTO accounts(account_code, name, industry, segment, plan, mrr,
           seats_licensed, csm_owner, signup_date, contract_start_date, renewal_date,
           status, churned_at, created_at) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (code, name, str(data.get("industry") or "기타"), segment, plan, mrr, seats,
         str(data.get("csm_owner") or ""), signup, contract, renewal, status,
         churned_at, now_kst()),
    )
    return get_account(conn, int(cur.lastrowid))


def update_account(conn, account_id: int, data: dict) -> dict:
    """허용 필드만 반영해 계정을 수정한다."""
    existing = get_account(conn, account_id)
    if not existing:
        raise KeyError(f"account_not_found:{account_id}")
    data = data or {}
    updates: dict = {}
    if "name" in data:
        name = str(data.get("name") or "").strip()
        if not name:
            raise ValueError("name_required")
        updates["name"] = name
    if "account_code" in data:
        code = str(data.get("account_code") or "").strip()
        if code:
            other = get_account_by_code(conn, code)
            if other and int(other["id"]) != int(account_id):
                raise ValueError("duplicate_account_code")
            updates["account_code"] = code
    for field in ("industry", "csm_owner"):
        if field in data:
            updates[field] = str(data.get(field) or "")
    if "segment" in data:
        updates["segment"] = data.get("segment") if data.get("segment") in {"SMB", "Mid-Market", "Enterprise"} else "SMB"
    if "plan" in data:
        updates["plan"] = data.get("plan") if data.get("plan") in {"Starter", "Growth", "Scale", "Enterprise"} else "Starter"
    if "status" in data:
        updates["status"] = data.get("status") if data.get("status") in {"active", "churned"} else "active"
    if "mrr" in data:
        value = _to_float(data.get("mrr"))
        updates["mrr"] = max(0.0, value) if value is not None else 0.0
    if "seats_licensed" in data:
        seats = _to_int(data.get("seats_licensed"), 1)
        updates["seats_licensed"] = seats if seats >= 1 else 1
    for field in ("signup_date", "contract_start_date", "renewal_date"):
        if field in data and str(data.get(field) or "").strip():
            updates[field] = _validate_date(str(data.get(field)))
    if "churned_at" in data:
        updates["churned_at"] = _optional_date(data.get("churned_at"))
    if updates.get("status") == "churned" and not updates.get("churned_at", existing["churned_at"]):
        updates["churned_at"] = today_kst()
    if updates:
        assignments = ", ".join(f"{k}=?" for k in updates)
        conn.execute(f"UPDATE accounts SET {assignments} WHERE id=?",
                     (*updates.values(), int(account_id)))
    return get_account(conn, account_id)


def delete_account(conn, account_id: int) -> None:
    """계정과 종속 행을 모두 삭제한다."""
    if not get_account(conn, account_id):
        raise KeyError(f"account_not_found:{account_id}")
    conn.execute(
        "DELETE FROM playbook_activity WHERE run_id IN "
        "(SELECT id FROM playbook_runs WHERE account_id=?)", (int(account_id),))
    for table in ("playbook_runs", "signals", "tickets", "onboarding_milestones",
                  "invoices", "usage_daily", "account_users"):
        conn.execute(f"DELETE FROM {table} WHERE account_id=?", (int(account_id),))
    conn.execute("DELETE FROM accounts WHERE id=?", (int(account_id),))


def list_users(conn, account_id: int) -> list[dict]:
    """계정 사용자 목록을 조회한다."""
    rows = conn.execute(
        "SELECT * FROM account_users WHERE account_id=? ORDER BY is_champion DESC, id ASC",
        (int(account_id),)).fetchall()
    return [dict(r) for r in rows]


def list_all_users(conn) -> list[dict]:
    """전체 계정 사용자 목록을 조회한다."""
    rows = conn.execute(
        "SELECT * FROM account_users ORDER BY account_id ASC, is_champion DESC, id ASC"
    ).fetchall()
    return [dict(r) for r in rows]


def get_user(conn, user_id: int) -> dict | None:
    """계정 사용자 한 건을 조회한다."""
    row = conn.execute("SELECT * FROM account_users WHERE id=?", (int(user_id),)).fetchone()
    return dict(row) if row else None


def create_user(conn, account_id: int, data: dict) -> dict:
    """계정 사용자를 생성한다."""
    if not conn.execute("SELECT 1 FROM accounts WHERE id=?", (int(account_id),)).fetchone():
        raise ValueError("invalid_account")
    data = data or {}
    name = str(data.get("name") or "").strip()
    if not name:
        raise ValueError("name_required")
    role = data.get("role") if data.get("role") in {"owner", "admin", "member"} else "member"
    joined = _date_or_default(data.get("joined_at"), today_kst())
    left = _optional_date(data.get("left_at"))
    cur = conn.execute(
        """INSERT INTO account_users(account_id, name, role, is_champion, joined_at, left_at, created_at)
           VALUES(?,?,?,?,?,?,?)""",
        (int(account_id), name, role, _truthy(data.get("is_champion")), joined, left, now_kst()))
    return get_user(conn, int(cur.lastrowid))


def update_user(conn, user_id: int, data: dict) -> dict:
    """허용 필드만 반영해 계정 사용자를 수정한다."""
    if not get_user(conn, user_id):
        raise KeyError(f"user_not_found:{user_id}")
    data = data or {}
    updates: dict = {}
    if "name" in data:
        name = str(data.get("name") or "").strip()
        if not name:
            raise ValueError("name_required")
        updates["name"] = name
    if "role" in data:
        updates["role"] = data.get("role") if data.get("role") in {"owner", "admin", "member"} else "member"
    if "is_champion" in data:
        updates["is_champion"] = _truthy(data.get("is_champion"))
    if "joined_at" in data:
        updates["joined_at"] = _date_or_default(data.get("joined_at"), today_kst())
    if "left_at" in data:
        updates["left_at"] = _optional_date(data.get("left_at"))
    if updates:
        assignments = ", ".join(f"{k}=?" for k in updates)
        conn.execute(f"UPDATE account_users SET {assignments} WHERE id=?",
                     (*updates.values(), int(user_id)))
    return get_user(conn, user_id)


def delete_user(conn, user_id: int) -> None:
    """계정 사용자를 삭제한다."""
    if not get_user(conn, user_id):
        raise KeyError(f"user_not_found:{user_id}")
    conn.execute("DELETE FROM account_users WHERE id=?", (int(user_id),))


def upsert_usage_daily(conn, account_id: int, usage_date: str, active_seats: int,
                       sessions: int, key_actions: int, api_calls: int = 0) -> int:
    """일별 사용량을 삽입하거나 기존 행을 갱신한다."""
    if not conn.execute("SELECT 1 FROM accounts WHERE id=?", (int(account_id),)).fetchone():
        raise ValueError("invalid_account")
    day = _validate_date(usage_date)
    values = [max(0, _to_int(v, 0)) for v in (active_seats, sessions, key_actions, api_calls)]
    conn.execute(
        """INSERT INTO usage_daily(account_id, usage_date, active_seats, sessions,
           key_actions, api_calls, created_at) VALUES(?,?,?,?,?,?,?)
           ON CONFLICT(account_id, usage_date) DO UPDATE SET
           active_seats=excluded.active_seats, sessions=excluded.sessions,
           key_actions=excluded.key_actions, api_calls=excluded.api_calls""",
        (int(account_id), day, *values, now_kst()))
    row = conn.execute(
        "SELECT id FROM usage_daily WHERE account_id=? AND usage_date=?",
        (int(account_id), day)).fetchone()
    return int(row["id"])


def list_usage_daily(conn, start_date: str | None = None, end_date: str | None = None) -> list[dict]:
    """전체 계정 일별 사용량을 조회한다."""
    clauses, params = [], []
    if start_date:
        clauses.append("usage_date>=?"); params.append(str(start_date))
    if end_date:
        clauses.append("usage_date<=?"); params.append(str(end_date))
    sql = "SELECT * FROM usage_daily"
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += " ORDER BY account_id ASC, usage_date ASC"
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_usage_range(conn, account_id: int, start_date: str | None = None,
                    end_date: str | None = None) -> list[dict]:
    """특정 계정의 기간별 사용량을 조회한다."""
    clauses, params = ["account_id=?"], [int(account_id)]
    if start_date:
        clauses.append("usage_date>=?"); params.append(str(start_date))
    if end_date:
        clauses.append("usage_date<=?"); params.append(str(end_date))
    sql = ("SELECT * FROM usage_daily WHERE " + " AND ".join(clauses) +
           " ORDER BY usage_date ASC")
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_usage_series(conn, account_id: int, days: int = 180,
                     end_date: str | None = None) -> list[dict]:
    """연속 날짜 사용량 시계열을 반환한다."""
    days = max(1, _to_int(days, 180))
    try:
        end = date.fromisoformat(end_date or today_kst())
    except ValueError:
        raise ValueError("invalid_date") from None
    start = end - timedelta(days=days - 1)
    rows = get_usage_range(conn, account_id, start.isoformat(), end.isoformat())
    by_date = {r["usage_date"]: r for r in rows}
    result = []
    for offset in range(days):
        day = (start + timedelta(days=offset)).isoformat()
        row = by_date.get(day)
        if row:
            result.append({
                "usage_date": day,
                "active_seats": int(row["active_seats"]),
                "sessions": int(row["sessions"]),
                "key_actions": int(row["key_actions"]),
                "api_calls": int(row["api_calls"]),
            })
        else:
            result.append({"usage_date": day, "active_seats": 0, "sessions": 0,
                           "key_actions": 0, "api_calls": 0})
    return result


def next_invoice_number(conn, invoice_date: str) -> str:
    """다음 청구서 번호를 채번한다."""
    day = _validate_date(invoice_date)
    prefix = "INV-" + day[:7].replace("-", "") + "-"
    rows = conn.execute(
        "SELECT invoice_number FROM invoices WHERE invoice_number LIKE ?",
        (prefix + "%",)).fetchall()
    best = 0
    for row in rows:
        suffix = str(row["invoice_number"])[len(prefix):]
        if suffix.isdigit():
            best = max(best, int(suffix))
    return f"{prefix}{best + 1:03d}"


def list_invoices(conn, account_id: int | None = None) -> list[dict]:
    """청구서 목록을 조회한다."""
    if account_id is None:
        rows = conn.execute(
            "SELECT * FROM invoices ORDER BY invoice_date ASC, id ASC").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM invoices WHERE account_id=? ORDER BY invoice_date ASC, id ASC",
            (int(account_id),)).fetchall()
    return [dict(r) for r in rows]


def get_invoice(conn, invoice_id: int) -> dict | None:
    """청구서 한 건을 조회한다."""
    row = conn.execute("SELECT * FROM invoices WHERE id=?", (int(invoice_id),)).fetchone()
    return dict(row) if row else None


def _get_invoice_by_number(conn, number: str) -> dict | None:
    """청구서 번호로 한 건을 조회한다."""
    row = conn.execute(
        "SELECT * FROM invoices WHERE invoice_number=?", (str(number),)).fetchone()
    return dict(row) if row else None


def create_invoice(conn, account_id: int, data: dict) -> dict:
    """청구서를 생성한다."""
    if not conn.execute("SELECT 1 FROM accounts WHERE id=?", (int(account_id),)).fetchone():
        raise ValueError("invalid_account")
    data = data or {}
    invoice_date = _date_or_default(data.get("invoice_date"), today_kst())
    due_date = _date_or_default(data.get("due_date"), add_days(invoice_date, 14))
    status = str(data.get("status") or "paid")
    if status not in {"paid", "open", "failed", "void"}:
        raise ValueError("invalid_status")
    amount = _to_float(data.get("amount", 0))
    if amount is None:
        raise ValueError("invalid_amount")
    amount = max(0.0, amount)
    number = str(data.get("invoice_number") or "").strip() or next_invoice_number(conn, invoice_date)
    if _get_invoice_by_number(conn, number):
        raise ValueError("duplicate_invoice_number")
    paid_at = _optional_date(data.get("paid_at"))
    if status == "paid" and not paid_at:
        paid_at = invoice_date
    cur = conn.execute(
        """INSERT INTO invoices(account_id, invoice_number, invoice_date, due_date, amount,
           status, paid_at, failure_reason, attempt_count, created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (int(account_id), number, invoice_date, due_date, amount, status, paid_at,
         str(data.get("failure_reason") or ""),
         max(0, _to_int(data.get("attempt_count"), 0)), now_kst()))
    return get_invoice(conn, int(cur.lastrowid))


def update_invoice(conn, invoice_id: int, data: dict) -> dict:
    """허용 필드만 반영해 청구서를 수정한다."""
    if not get_invoice(conn, invoice_id):
        raise KeyError(f"invoice_not_found:{invoice_id}")
    data = data or {}
    updates: dict = {}
    for field in ("invoice_date", "due_date"):
        if field in data and str(data.get(field) or "").strip():
            updates[field] = _validate_date(str(data.get(field)))
    if "amount" in data:
        amount = _to_float(data.get("amount"))
        if amount is None:
            raise ValueError("invalid_amount")
        updates["amount"] = max(0.0, amount)
    if "status" in data:
        if data.get("status") not in {"paid", "open", "failed", "void"}:
            raise ValueError("invalid_status")
        updates["status"] = data.get("status")
    if "paid_at" in data:
        updates["paid_at"] = _optional_date(data.get("paid_at"))
    if "failure_reason" in data:
        updates["failure_reason"] = str(data.get("failure_reason") or "")
    if "attempt_count" in data:
        updates["attempt_count"] = max(0, _to_int(data.get("attempt_count"), 0))
    if updates:
        assignments = ", ".join(f"{k}=?" for k in updates)
        conn.execute(f"UPDATE invoices SET {assignments} WHERE id=?",
                     (*updates.values(), int(invoice_id)))
    return get_invoice(conn, invoice_id)


def upsert_invoice(conn, account_id: int, data: dict) -> tuple[dict, bool]:
    """청구서 번호 기준으로 생성 또는 수정한다."""
    data = data or {}
    number = str(data.get("invoice_number") or "").strip()
    if number:
        existing = _get_invoice_by_number(conn, number)
        if existing:
            if int(existing.get("account_id") or 0) != int(account_id):
                raise ValueError("invoice_number_conflict")
            return update_invoice(conn, int(existing["id"]), data), False
    return create_invoice(conn, account_id, data), True
def next_ticket_number(conn) -> str:
    """다음 티켓 번호를 채번한다."""
    rows = conn.execute(
        "SELECT ticket_number FROM tickets WHERE ticket_number LIKE 'TCK-%'").fetchall()
    best = 0
    for row in rows:
        suffix = str(row["ticket_number"])[4:]
        if suffix.isdigit():
            best = max(best, int(suffix))
    return f"TCK-{best + 1:04d}"


def list_tickets(conn, account_id: int | None = None) -> list[dict]:
    """지원 티켓 목록을 조회한다."""
    if account_id is None:
        rows = conn.execute(
            "SELECT * FROM tickets ORDER BY opened_at ASC, id ASC").fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM tickets WHERE account_id=? ORDER BY opened_at ASC, id ASC",
            (int(account_id),)).fetchall()
    return [dict(r) for r in rows]


def get_ticket(conn, ticket_id: int) -> dict | None:
    """지원 티켓 한 건을 조회한다."""
    row = conn.execute("SELECT * FROM tickets WHERE id=?", (int(ticket_id),)).fetchone()
    return dict(row) if row else None


def _get_ticket_by_number(conn, number: str) -> dict | None:
    """티켓 번호로 한 건을 조회한다."""
    row = conn.execute(
        "SELECT * FROM tickets WHERE ticket_number=?", (str(number),)).fetchone()
    return dict(row) if row else None


def _clean_csat(value) -> int:
    """CSAT 값을 0부터 5 사이 정수로 보정한다."""
    csat = _to_int(value, 0)
    return csat if 0 <= csat <= 5 else 0


def create_ticket(conn, account_id: int, data: dict) -> dict:
    """지원 티켓을 생성한다."""
    if not conn.execute("SELECT 1 FROM accounts WHERE id=?", (int(account_id),)).fetchone():
        raise ValueError("invalid_account")
    data = data or {}
    number = str(data.get("ticket_number") or "").strip() or next_ticket_number(conn)
    if _get_ticket_by_number(conn, number):
        raise ValueError("duplicate_ticket_number")
    priority = data.get("priority") if data.get("priority") in {"low", "medium", "high", "urgent"} else "medium"
    status = data.get("status") if data.get("status") in {"open", "pending", "closed"} else "open"
    category = data.get("category") if data.get("category") in {
        "bug", "billing", "how_to", "outage", "feature_request"} else "how_to"
    opened = _date_or_default(data.get("opened_at"), today_kst())
    closed = _optional_date(data.get("closed_at"))
    cur = conn.execute(
        """INSERT INTO tickets(account_id, ticket_number, subject, category, priority,
           status, opened_at, closed_at, csat, created_at) VALUES(?,?,?,?,?,?,?,?,?,?)""",
        (int(account_id), number, str(data.get("subject") or ""), category, priority,
         status, opened, closed, _clean_csat(data.get("csat")), now_kst()))
    return get_ticket(conn, int(cur.lastrowid))


def update_ticket(conn, ticket_id: int, data: dict) -> dict:
    """허용 필드만 반영해 지원 티켓을 수정한다."""
    if not get_ticket(conn, ticket_id):
        raise KeyError(f"ticket_not_found:{ticket_id}")
    data = data or {}
    updates: dict = {}
    if "subject" in data:
        updates["subject"] = str(data.get("subject") or "")
    if "category" in data:
        updates["category"] = data.get("category") if data.get("category") in {
            "bug", "billing", "how_to", "outage", "feature_request"} else "how_to"
    if "priority" in data:
        updates["priority"] = data.get("priority") if data.get("priority") in {
            "low", "medium", "high", "urgent"} else "medium"
    if "status" in data:
        updates["status"] = data.get("status") if data.get("status") in {
            "open", "pending", "closed"} else "open"
    if "opened_at" in data and str(data.get("opened_at") or "").strip():
        updates["opened_at"] = _validate_date(str(data.get("opened_at")))
    if "closed_at" in data:
        updates["closed_at"] = _optional_date(data.get("closed_at"))
    if "csat" in data:
        updates["csat"] = _clean_csat(data.get("csat"))
    if updates:
        assignments = ", ".join(f"{k}=?" for k in updates)
        conn.execute(f"UPDATE tickets SET {assignments} WHERE id=?",
                     (*updates.values(), int(ticket_id)))
    return get_ticket(conn, ticket_id)


def upsert_ticket(conn, account_id: int, data: dict) -> tuple[dict, bool]:
    """티켓 번호 기준으로 생성 또는 수정한다."""
    data = data or {}
    number = str(data.get("ticket_number") or "").strip()
    if number:
        existing = _get_ticket_by_number(conn, number)
        if existing:
            if int(existing.get("account_id") or 0) != int(account_id):
                raise ValueError("ticket_number_conflict")
            return update_ticket(conn, int(existing["id"]), data), False
    return create_ticket(conn, account_id, data), True
def list_milestones(conn, account_id: int | None = None) -> list[dict]:
    """온보딩 마일스톤 목록을 조회한다."""
    if account_id is None:
        rows = conn.execute(
            "SELECT * FROM onboarding_milestones ORDER BY sequence ASC, id ASC").fetchall()
    else:
        rows = conn.execute(
            """SELECT * FROM onboarding_milestones WHERE account_id=?
               ORDER BY sequence ASC, id ASC""", (int(account_id),)).fetchall()
    return [dict(r) for r in rows]


def upsert_milestone(conn, account_id: int, data: dict) -> dict:
    """온보딩 마일스톤을 삽입하거나 갱신한다."""
    if not conn.execute("SELECT 1 FROM accounts WHERE id=?", (int(account_id),)).fetchone():
        raise ValueError("invalid_account")
    data = data or {}
    code = str(data.get("milestone_code") or "").strip()
    if not code:
        raise ValueError("milestone_code_required")
    name = str(data.get("milestone_name") or "").strip() or code
    sequence = max(1, _to_int(data.get("sequence"), 1))
    target_day = max(0, _to_int(data.get("target_day"), 7))
    completed = _optional_date(data.get("completed_at"))
    conn.execute(
        """INSERT INTO onboarding_milestones(account_id, milestone_code, milestone_name,
           sequence, target_day, completed_at, created_at) VALUES(?,?,?,?,?,?,?)
           ON CONFLICT(account_id, milestone_code) DO UPDATE SET
           milestone_name=excluded.milestone_name, sequence=excluded.sequence,
           target_day=excluded.target_day, completed_at=excluded.completed_at""",
        (int(account_id), code, name, sequence, target_day, completed, now_kst()))
    row = conn.execute(
        "SELECT * FROM onboarding_milestones WHERE account_id=? AND milestone_code=?",
        (int(account_id), code)).fetchone()
    return dict(row)


def get_milestone_progress(conn, account_id: int) -> dict:
    """온보딩 마일스톤 진행률을 반환한다."""
    milestones = list_milestones(conn, account_id)
    total = len(milestones)
    completed = sum(1 for m in milestones if str(m.get("completed_at") or "").strip())
    pct = round(100 * completed / total, 1) if total > 0 else 0.0
    return {"total": total, "completed": completed,
            "completion_pct": pct, "milestones": milestones}


_SIGNAL_SELECT = (
    "SELECT s.*, a.account_code AS account_code, a.name AS account_name, "
    "a.mrr AS mrr, a.plan AS plan FROM signals s "
    "JOIN accounts a ON a.id = s.account_id"
)


def replace_signals(conn, signals: list[dict]) -> int:
    """기존 시그널을 모두 교체한다."""
    conn.execute("DELETE FROM signals")
    count = 0
    for item in signals or []:
        item = item or {}
        conn.execute(
            """INSERT INTO signals(account_id, signal_code, severity, title, detail,
               value, threshold, detected_at, acknowledged, created_at)
               VALUES(?,?,?,?,?,?,?,?,?,?)""",
            (int(item.get("account_id")), str(item.get("signal_code") or ""),
             str(item.get("severity") or ""), str(item.get("title") or ""),
             str(item.get("detail") or ""),
             _to_float(item.get("value")) or 0.0,
             _to_float(item.get("threshold")) or 0.0,
             str(item.get("detected_at") or now_kst()),
             _truthy(item.get("acknowledged", 0)), now_kst()))
        count += 1
    return count


def list_signals(conn, severity: str | None = None, acknowledged: int | None = None,
                 signal_code: str | None = None, account_id: int | None = None) -> list[dict]:
    """이탈 시그널 목록을 심각도순으로 조회한다."""
    clauses, params = [], []
    if severity is not None:
        clauses.append("s.severity=?"); params.append(str(severity))
    if acknowledged is not None:
        clauses.append("s.acknowledged=?"); params.append(int(acknowledged))
    if signal_code is not None:
        clauses.append("s.signal_code=?"); params.append(str(signal_code))
    if account_id is not None:
        clauses.append("s.account_id=?"); params.append(int(account_id))
    sql = _SIGNAL_SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += (" ORDER BY CASE s.severity WHEN 'CRITICAL' THEN 0 WHEN 'HIGH' THEN 1 "
            "WHEN 'MEDIUM' THEN 2 ELSE 3 END, s.id ASC")
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_signal(conn, signal_id: int) -> dict | None:
    """이탈 시그널 한 건을 계정 정보와 함께 조회한다."""
    row = conn.execute(_SIGNAL_SELECT + " WHERE s.id=?", (int(signal_id),)).fetchone()
    return dict(row) if row else None


def ack_signal(conn, signal_id: int, acknowledged: int = 1) -> dict:
    """시그널 확인 상태를 갱신한다."""
    if not get_signal(conn, signal_id):
        raise KeyError(f"signal_not_found:{signal_id}")
    conn.execute("UPDATE signals SET acknowledged=? WHERE id=?",
                 (_truthy(acknowledged), int(signal_id)))
    return get_signal(conn, signal_id)


def _parse_steps(row: dict) -> dict:
    """steps_json을 파싱해 steps 키를 추가한다."""
    result = dict(row)
    try:
        parsed = json.loads(result.get("steps_json") or "[]")
    except (TypeError, ValueError):
        parsed = []
    result["steps"] = parsed if isinstance(parsed, list) else []
    return result


_PLAYBOOK_ORDER = ("ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 "
                   "WHEN 'medium' THEN 2 ELSE 3 END, id ASC")


def list_playbooks(conn, active_only: bool = False) -> list[dict]:
    """플레이북 목록을 우선순위순으로 조회한다."""
    sql = "SELECT * FROM playbooks"
    if active_only:
        sql += " WHERE active=1"
    sql += " " + _PLAYBOOK_ORDER
    return [_parse_steps(dict(r)) for r in conn.execute(sql).fetchall()]


def get_playbook(conn, playbook_id: int) -> dict | None:
    """플레이북 한 건을 조회한다."""
    row = conn.execute("SELECT * FROM playbooks WHERE id=?", (int(playbook_id),)).fetchone()
    return _parse_steps(dict(row)) if row else None


def get_playbook_by_code(conn, code: str) -> dict | None:
    """코드로 플레이북 한 건을 조회한다."""
    row = conn.execute("SELECT * FROM playbooks WHERE code=?", (str(code),)).fetchone()
    return _parse_steps(dict(row)) if row else None


def get_playbook_by_signal(conn, signal_code: str) -> dict | None:
    """시그널에 맞는 활성 플레이북 첫 건을 조회한다."""
    row = conn.execute(
        "SELECT * FROM playbooks WHERE active=1 AND trigger_signal=? " + _PLAYBOOK_ORDER,
        (str(signal_code),)).fetchone()
    return _parse_steps(dict(row)) if row else None


def _steps_to_json(steps) -> str:
    """단계 목록을 JSON 문자열로 직렬화한다."""
    if isinstance(steps, str):
        try:
            parsed = json.loads(steps)
            steps = parsed if isinstance(parsed, list) else [steps]
        except ValueError:
            steps = [steps]
    if not isinstance(steps, list):
        steps = []
    return json.dumps(steps, ensure_ascii=False)


def create_playbook(conn, data: dict) -> dict:
    """플레이북을 생성한다."""
    data = data or {}
    code = str(data.get("code") or "").strip()
    name = str(data.get("name") or "").strip()
    trigger = str(data.get("trigger_signal") or "").strip()
    if not code or not name or not trigger:
        raise ValueError("required_field")
    if get_playbook_by_code(conn, code):
        raise ValueError("duplicate_code")
    steps_json = _steps_to_json(data.get("steps", []))
    if "steps_json" in data and "steps" not in data:
        steps_json = _steps_to_json(data.get("steps_json"))
    cur = conn.execute(
        """INSERT INTO playbooks(code, name, category, trigger_signal, description,
           steps_json, owner_role, sla_days, priority, active, created_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (code, name, str(data.get("category") or "usage"), trigger,
         str(data.get("description") or ""), steps_json,
         str(data.get("owner_role") or "CSM"),
         max(1, _to_int(data.get("sla_days"), 7)),
         str(data.get("priority") or "medium"),
         _truthy(data.get("active", 1)), now_kst()))
    return get_playbook(conn, int(cur.lastrowid))


def update_playbook(conn, playbook_id: int, data: dict) -> dict:
    """허용 필드만 반영해 플레이북을 수정한다."""
    if not get_playbook(conn, playbook_id):
        raise KeyError(f"playbook_not_found:{playbook_id}")
    data = data or {}
    updates: dict = {}
    for field in ("name", "category", "trigger_signal", "description", "owner_role", "priority"):
        if field in data:
            updates[field] = str(data.get(field) or "")
    if "steps" in data:
        updates["steps_json"] = _steps_to_json(data.get("steps"))
    if "sla_days" in data:
        updates["sla_days"] = max(1, _to_int(data.get("sla_days"), 7))
    if "active" in data:
        updates["active"] = _truthy(data.get("active"))
    if updates:
        assignments = ", ".join(f"{k}=?" for k in updates)
        conn.execute(f"UPDATE playbooks SET {assignments} WHERE id=?",
                     (*updates.values(), int(playbook_id)))
    return get_playbook(conn, playbook_id)


def ensure_default_playbooks(conn, templates: list[dict]) -> int:
    """없는 코드의 기본 플레이북만 삽입한다."""
    inserted = 0
    for template in templates or []:
        code = str((template or {}).get("code") or "").strip()
        if code and not get_playbook_by_code(conn, code):
            create_playbook(conn, template)
            inserted += 1
    return inserted


def next_run_code(conn, run_date: str) -> str:
    """다음 플레이북 실행 코드를 채번한다."""
    day = _validate_date(run_date)
    prefix = "RUN-" + day.replace("-", "") + "-"
    rows = conn.execute(
        "SELECT run_code FROM playbook_runs WHERE run_code LIKE ?",
        (prefix + "%",)).fetchall()
    best = 0
    for row in rows:
        suffix = str(row["run_code"])[len(prefix):]
        if suffix.isdigit():
            best = max(best, int(suffix))
    return f"{prefix}{best + 1:03d}"


_RUN_SELECT = (
    "SELECT r.*, p.name AS playbook_name, p.code AS playbook_code, "
    "p.category AS playbook_category, p.owner_role AS owner_role, "
    "p.sla_days AS sla_days, a.account_code AS account_code, "
    "a.name AS account_name, a.mrr AS mrr, a.plan AS plan, "
    "a.segment AS segment, a.csm_owner AS csm_owner "
    "FROM playbook_runs r JOIN playbooks p ON p.id = r.playbook_id "
    "JOIN accounts a ON a.id = r.account_id"
)


def create_run(conn, playbook_id: int, account_id: int, signal_code: str,
               assigned_to: str = "", due_date: str = "", note: str = "") -> dict:
    """플레이북 실행을 생성하고 초기 활동을 기록한다."""
    if not conn.execute("SELECT 1 FROM playbooks WHERE id=?", (int(playbook_id),)).fetchone():
        raise ValueError("invalid_reference")
    if not conn.execute("SELECT 1 FROM accounts WHERE id=?", (int(account_id),)).fetchone():
        raise ValueError("invalid_reference")
    stamp = now_kst()
    cur = conn.execute(
        """INSERT INTO playbook_runs(run_code, playbook_id, account_id, signal_code,
           status, assigned_to, due_date, note, created_at, updated_at, completed_at)
           VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
        (next_run_code(conn, today_kst()), int(playbook_id), int(account_id),
         str(signal_code), "open", str(assigned_to or ""),
         _optional_date(due_date), str(note or ""), stamp, stamp, ""))
    run_id = int(cur.lastrowid)
    conn.execute(
        """INSERT INTO playbook_activity(run_id, from_status, to_status, note, actor, created_at)
           VALUES(?,?,?,?,?,?)""",
        (run_id, "", "open", "자동 배정", "system", now_kst()))
    return get_run(conn, run_id)


def list_runs(conn, status: str | None = None, account_id: int | None = None) -> list[dict]:
    """플레이북 실행 목록을 상태순으로 조회한다."""
    clauses, params = [], []
    if status is not None:
        clauses.append("r.status=?"); params.append(str(status))
    if account_id is not None:
        clauses.append("r.account_id=?"); params.append(int(account_id))
    sql = _RUN_SELECT
    if clauses:
        sql += " WHERE " + " AND ".join(clauses)
    sql += (" ORDER BY CASE r.status WHEN 'open' THEN 0 WHEN 'in_progress' THEN 1 "
            "WHEN 'waiting' THEN 2 WHEN 'done' THEN 3 ELSE 4 END, "
            "r.due_date ASC, r.id DESC")
    return [dict(r) for r in conn.execute(sql, params).fetchall()]


def get_run(conn, run_id: int) -> dict | None:
    """플레이북 실행 한 건을 조인 정보와 함께 조회한다."""
    row = conn.execute(_RUN_SELECT + " WHERE r.id=?", (int(run_id),)).fetchone()
    return dict(row) if row else None


def update_run(conn, run_id: int, fields: dict) -> dict:
    """허용 필드만 반영해 플레이북 실행을 수정한다."""
    if not get_run(conn, run_id):
        raise KeyError(f"run_not_found:{run_id}")
    fields = fields or {}
    updates: dict = {}
    for field in ("status", "assigned_to", "note", "completed_at"):
        if field in fields:
            updates[field] = str(fields.get(field) or "")
    if "due_date" in fields:
        updates["due_date"] = _optional_date(fields.get("due_date"))
    updates["updated_at"] = str(fields.get("updated_at") or now_kst())
    assignments = ", ".join(f"{k}=?" for k in updates)
    conn.execute(f"UPDATE playbook_runs SET {assignments} WHERE id=?",
                 (*updates.values(), int(run_id)))
    return get_run(conn, run_id)


def add_run_activity(conn, run_id: int, from_status: str, to_status: str,
                     note: str = "", actor: str = "system") -> int:
    """플레이북 실행 활동 한 건을 추가한다."""
    if not conn.execute(
            "SELECT 1 FROM playbook_runs WHERE id=?", (int(run_id),)).fetchone():
        raise KeyError(f"run_not_found:{run_id}")
    cur = conn.execute(
        """INSERT INTO playbook_activity(run_id, from_status, to_status, note, actor, created_at)
           VALUES(?,?,?,?,?,?)""",
        (int(run_id), str(from_status or ""), str(to_status),
         str(note or ""), str(actor or "system"), now_kst()))
    return int(cur.lastrowid)


def list_run_activity(conn, run_id: int) -> list[dict]:
    """플레이북 실행 활동 목록을 조회한다."""
    rows = conn.execute(
        "SELECT * FROM playbook_activity WHERE run_id=? ORDER BY id ASC",
        (int(run_id),)).fetchall()
    return [dict(r) for r in rows]


def has_active_run(conn, account_id: int, signal_code: str) -> bool:
    """활성 플레이북 실행 존재 여부를 반환한다."""
    row = conn.execute(
        """SELECT 1 FROM playbook_runs WHERE account_id=? AND signal_code=?
           AND status IN ('open','in_progress','waiting') LIMIT 1""",
        (int(account_id), str(signal_code))).fetchone()
    return row is not None
