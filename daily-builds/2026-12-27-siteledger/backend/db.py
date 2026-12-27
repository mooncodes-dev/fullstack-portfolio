"""SiteLedger v1.0.0 SQLite 데이터 계층.

표준 라이브러리만 사용. 모든 값은 ? 플레이스홀더로 바인딩하고,
테이블·컬럼명은 코드 내 화이트리스트 상수로만 조합한다.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1.0.0"
DEFAULT_DB_FILENAME = "siteledger.db"
KST = timezone(timedelta(hours=9))

JSON_COLUMNS = {
    "projects": ("work_weekdays", "holidays"),
    "unit_prices": ("breakdown_json",),
    "change_orders": ("items_json",),
    "purchase_orders": ("items_json",),
    "audit_logs": ("detail_json",),
}

_DDL = """
CREATE TABLE IF NOT EXISTS meta (
    key TEXT PRIMARY KEY, value TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    code TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
    client TEXT NOT NULL DEFAULT '', site TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT '',
    contract_amount INTEGER NOT NULL DEFAULT 0 CHECK (contract_amount >= 0),
    vat_rate REAL NOT NULL DEFAULT 0.1 CHECK (vat_rate >= 0 AND vat_rate <= 1),
    overhead_rate REAL NOT NULL DEFAULT 0.06 CHECK (overhead_rate >= 0 AND overhead_rate <= 1),
    profit_rate REAL NOT NULL DEFAULT 0.05 CHECK (profit_rate >= 0 AND profit_rate <= 1),
    contingency_rate REAL NOT NULL DEFAULT 0.03 CHECK (contingency_rate >= 0 AND contingency_rate <= 1),
    start_date TEXT NOT NULL DEFAULT '',
    work_weekdays TEXT NOT NULL DEFAULT '[1,2,3,4,5,6]',
    holidays TEXT NOT NULL DEFAULT '[]',
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS unit_prices (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    code TEXT NOT NULL, name TEXT NOT NULL DEFAULT '',
    trade TEXT NOT NULL DEFAULT '', unit TEXT NOT NULL DEFAULT '',
    material_cost INTEGER NOT NULL DEFAULT 0 CHECK (material_cost >= 0),
    labor_cost INTEGER NOT NULL DEFAULT 0 CHECK (labor_cost >= 0),
    equipment_cost INTEGER NOT NULL DEFAULT 0 CHECK (equipment_cost >= 0),
    expense_cost INTEGER NOT NULL DEFAULT 0 CHECK (expense_cost >= 0),
    overhead_rate REAL NOT NULL DEFAULT 0.06 CHECK (overhead_rate >= 0 AND overhead_rate <= 1),
    profit_rate REAL NOT NULL DEFAULT 0.05 CHECK (profit_rate >= 0 AND profit_rate <= 1),
    breakdown_json TEXT NOT NULL DEFAULT '{}',
    note TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT ''
);
CREATE UNIQUE INDEX IF NOT EXISTS ux_unit_prices_project_code
    ON unit_prices(project_id, code) WHERE project_id IS NOT NULL;
CREATE UNIQUE INDEX IF NOT EXISTS ux_unit_prices_shared_code
    ON unit_prices(code) WHERE project_id IS NULL;
CREATE TABLE IF NOT EXISTS bom_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    zone TEXT NOT NULL DEFAULT '', trade TEXT NOT NULL DEFAULT '',
    code TEXT NOT NULL DEFAULT '', name TEXT NOT NULL DEFAULT '',
    spec TEXT NOT NULL DEFAULT '', unit TEXT NOT NULL DEFAULT '',
    calc_type TEXT NOT NULL DEFAULT 'manual'
        CHECK (calc_type IN ('area','volume','length','count','manual')),
    length_mm REAL NOT NULL DEFAULT 0 CHECK (length_mm >= 0),
    width_mm REAL NOT NULL DEFAULT 0 CHECK (width_mm >= 0),
    height_mm REAL NOT NULL DEFAULT 0 CHECK (height_mm >= 0),
    count REAL NOT NULL DEFAULT 1 CHECK (count >= 0),
    manual_qty REAL NOT NULL DEFAULT 0 CHECK (manual_qty >= 0),
    waste_rate REAL NOT NULL DEFAULT 0.05 CHECK (waste_rate >= 0 AND waste_rate <= 1),
    net_qty REAL NOT NULL DEFAULT 0, order_qty REAL NOT NULL DEFAULT 0,
    unit_price INTEGER NOT NULL DEFAULT 0 CHECK (unit_price >= 0),
    amount INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '',
    sort_order INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS schedule_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    code TEXT NOT NULL, name TEXT NOT NULL DEFAULT '', trade TEXT NOT NULL DEFAULT '',
    duration_days INTEGER NOT NULL DEFAULT 1 CHECK (duration_days >= 1),
    progress_pct INTEGER NOT NULL DEFAULT 0 CHECK (progress_pct >= 0 AND progress_pct <= 100),
    status TEXT NOT NULL DEFAULT 'planned'
        CHECK (status IN ('planned','in_progress','done','on_hold')),
    assignee TEXT NOT NULL DEFAULT '',
    crew_size INTEGER NOT NULL DEFAULT 1 CHECK (crew_size >= 0),
    note TEXT NOT NULL DEFAULT '', sort_order INTEGER NOT NULL DEFAULT 0,
    UNIQUE (project_id, code)
);
CREATE TABLE IF NOT EXISTS schedule_deps (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    pred_code TEXT NOT NULL, succ_code TEXT NOT NULL,
    dep_type TEXT NOT NULL DEFAULT 'FS' CHECK (dep_type IN ('FS','SS','FF','SF')),
    lag_days INTEGER NOT NULL DEFAULT 0,
    CHECK (pred_code <> succ_code),
    UNIQUE (project_id, pred_code, succ_code, dep_type)
);
CREATE TABLE IF NOT EXISTS change_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    vo_no TEXT NOT NULL, title TEXT NOT NULL DEFAULT '',
    reason TEXT NOT NULL DEFAULT '', requested_by TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','submitted','approved','rejected','cancelled','deferred')),
    submitted_date TEXT NOT NULL DEFAULT '', decided_date TEXT NOT NULL DEFAULT '',
    schedule_impact_days INTEGER NOT NULL DEFAULT 0,
    items_json TEXT NOT NULL DEFAULT '[]',
    direct_delta INTEGER NOT NULL DEFAULT 0, overhead_cost INTEGER NOT NULL DEFAULT 0,
    profit_cost INTEGER NOT NULL DEFAULT 0, subtotal INTEGER NOT NULL DEFAULT 0,
    vat INTEGER NOT NULL DEFAULT 0, total_amount INTEGER NOT NULL DEFAULT 0,
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '',
    UNIQUE (project_id, vo_no)
);
CREATE TABLE IF NOT EXISTS risks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'other'
        CHECK (category IN ('cost','schedule','quality','safety','permit','material','other','contract','supply')),
    vo_no TEXT NOT NULL DEFAULT '',
    probability REAL NOT NULL DEFAULT 0 CHECK (probability >= 0 AND probability <= 1),
    cost_impact INTEGER NOT NULL DEFAULT 0,
    schedule_impact_days INTEGER NOT NULL DEFAULT 0,
    mitigation TEXT NOT NULL DEFAULT '', owner TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'open'
        CHECK (status IN ('open','mitigated','mitigating','closed','occurred')),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS purchase_orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    po_no TEXT NOT NULL, vendor TEXT NOT NULL DEFAULT '',
    issue_date TEXT NOT NULL DEFAULT '', due_date TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'draft'
        CHECK (status IN ('draft','issued','received','cancelled')),
    items_json TEXT NOT NULL DEFAULT '[]',
    subtotal INTEGER NOT NULL DEFAULT 0, vat INTEGER NOT NULL DEFAULT 0,
    total INTEGER NOT NULL DEFAULT 0, note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT '',
    UNIQUE (project_id, po_no)
);
CREATE TABLE IF NOT EXISTS vendors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '', trade TEXT NOT NULL DEFAULT '',
    contact_name TEXT NOT NULL DEFAULT '', phone TEXT NOT NULL DEFAULT '',
    email TEXT NOT NULL DEFAULT '',
    lead_time_days INTEGER NOT NULL DEFAULT 0 CHECK (lead_time_days >= 0),
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT '', updated_at TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER, ts TEXT NOT NULL DEFAULT '',
    actor TEXT NOT NULL DEFAULT 'local', action TEXT NOT NULL,
    entity TEXT NOT NULL DEFAULT '', entity_id INTEGER,
    detail_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS ix_unit_prices_project ON unit_prices(project_id);
CREATE INDEX IF NOT EXISTS ix_unit_prices_trade ON unit_prices(project_id, trade);
CREATE UNIQUE INDEX IF NOT EXISTS ux_bom_project_code ON bom_items(project_id, code) WHERE code <> '';
CREATE INDEX IF NOT EXISTS ix_bom_project ON bom_items(project_id);
CREATE INDEX IF NOT EXISTS ix_bom_project_trade ON bom_items(project_id, trade);
CREATE INDEX IF NOT EXISTS ix_bom_project_zone ON bom_items(project_id, zone);
CREATE INDEX IF NOT EXISTS ix_bom_project_sort ON bom_items(project_id, sort_order, id);
CREATE INDEX IF NOT EXISTS ix_tasks_project ON schedule_tasks(project_id);
CREATE INDEX IF NOT EXISTS ix_tasks_project_trade ON schedule_tasks(project_id, trade);
CREATE INDEX IF NOT EXISTS ix_deps_project ON schedule_deps(project_id);
CREATE INDEX IF NOT EXISTS ix_vo_project_status ON change_orders(project_id, status);
CREATE INDEX IF NOT EXISTS ix_risks_project ON risks(project_id);
CREATE INDEX IF NOT EXISTS ix_risks_project_status ON risks(project_id, status);
CREATE INDEX IF NOT EXISTS ix_po_project_status ON purchase_orders(project_id, status);
CREATE INDEX IF NOT EXISTS ix_vendors_project ON vendors(project_id);
CREATE INDEX IF NOT EXISTS ix_vendors_project_trade ON vendors(project_id, trade);
CREATE INDEX IF NOT EXISTS ix_audit_project_ts ON audit_logs(project_id, ts);
CREATE INDEX IF NOT EXISTS ix_audit_action ON audit_logs(action);
"""

# 테이블별 허용 컬럼 화이트리스트 (id 제외)
_COLUMNS: dict[str, tuple[str, ...]] = {
    "projects": ("code", "name", "client", "site", "kind", "contract_amount",
                 "vat_rate", "overhead_rate", "profit_rate", "contingency_rate",
                 "start_date", "work_weekdays", "holidays", "note",
                 "created_at", "updated_at"),
    "bom_items": ("project_id", "zone", "trade", "code", "name", "spec", "unit",
                  "calc_type", "length_mm", "width_mm", "height_mm", "count",
                  "manual_qty", "waste_rate", "net_qty", "order_qty", "unit_price",
                  "amount", "note", "sort_order", "created_at", "updated_at"),
    "unit_prices": ("project_id", "code", "name", "trade", "unit", "material_cost",
                    "labor_cost", "equipment_cost", "expense_cost", "overhead_rate",
                    "profit_rate", "breakdown_json", "note", "updated_at"),
    "schedule_tasks": ("project_id", "code", "name", "trade", "duration_days",
                       "progress_pct", "status", "assignee", "crew_size", "note",
                       "sort_order"),
    "schedule_deps": ("project_id", "pred_code", "succ_code", "dep_type", "lag_days"),
    "change_orders": ("project_id", "vo_no", "title", "reason", "requested_by",
                      "status", "submitted_date", "decided_date",
                      "schedule_impact_days", "items_json", "direct_delta",
                      "overhead_cost", "profit_cost", "subtotal", "vat",
                      "total_amount", "note", "created_at", "updated_at"),
    "risks": ("project_id", "name", "category", "vo_no", "probability",
              "cost_impact", "schedule_impact_days", "mitigation", "owner",
              "status", "note", "created_at", "updated_at"),
    "purchase_orders": ("project_id", "po_no", "vendor", "issue_date", "due_date",
                        "status", "items_json", "subtotal", "vat", "total", "note",
                        "created_at", "updated_at"),
    "vendors": ("project_id", "name", "trade", "contact_name", "phone", "email",
                "lead_time_days", "note", "created_at", "updated_at"),
}

_DEFAULTS: dict[str, dict[str, Any]] = {
    "projects": {"client": "", "site": "", "kind": "", "contract_amount": 0,
                 "vat_rate": 0.1, "overhead_rate": 0.06, "profit_rate": 0.05,
                 "contingency_rate": 0.03, "start_date": "",
                 "work_weekdays": [1, 2, 3, 4, 5, 6], "holidays": [], "note": ""},
    "bom_items": {"zone": "", "trade": "", "code": "", "name": "", "spec": "",
                  "unit": "", "calc_type": "manual", "length_mm": 0, "width_mm": 0,
                  "height_mm": 0, "count": 1, "manual_qty": 0, "waste_rate": 0.05,
                  "net_qty": 0, "order_qty": 0, "unit_price": 0, "amount": 0,
                  "note": "", "sort_order": 0},
    "unit_prices": {"name": "", "trade": "", "unit": "", "material_cost": 0,
                    "labor_cost": 0, "equipment_cost": 0, "expense_cost": 0,
                    "overhead_rate": 0.06, "profit_rate": 0.05,
                    "breakdown_json": "{}", "note": ""},
    "schedule_tasks": {"name": "", "trade": "", "duration_days": 1,
                       "progress_pct": 0, "status": "planned", "assignee": "",
                       "crew_size": 1, "note": "", "sort_order": 0},
    "schedule_deps": {"dep_type": "FS", "lag_days": 0},
    "change_orders": {"title": "", "reason": "", "requested_by": "",
                      "status": "draft", "submitted_date": "", "decided_date": "",
                      "schedule_impact_days": 0, "items_json": "[]",
                      "direct_delta": 0, "overhead_cost": 0, "profit_cost": 0,
                      "subtotal": 0, "vat": 0, "total_amount": 0, "note": ""},
    "risks": {"name": "", "category": "other", "vo_no": "", "probability": 0,
              "cost_impact": 0, "schedule_impact_days": 0, "mitigation": "",
              "owner": "", "status": "open", "note": ""},
    "purchase_orders": {"vendor": "", "issue_date": "", "due_date": "",
                        "status": "draft", "items_json": "[]", "subtotal": 0,
                        "vat": 0, "total": 0, "note": ""},
    "vendors": {"name": "", "trade": "", "contact_name": "", "phone": "",
                "email": "", "lead_time_days": 0, "note": ""},
}


def now_iso() -> str:
    """KST 기준 ISO8601 초 단위 타임스탬프를 반환한다."""
    return datetime.now(KST).isoformat(timespec="seconds")


def today_kst() -> str:
    """KST 오늘 날짜(YYYY-MM-DD)를 반환한다."""
    return datetime.now(KST).date().isoformat()


def connect(db_path: str) -> sqlite3.Connection:
    """WAL·FK·busy_timeout을 설정한 새 연결을 반환한다(스레드 간 공유 금지)."""
    conn = sqlite3.connect(db_path, timeout=5.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=5000")
    conn.execute("PRAGMA synchronous=NORMAL")
    conn.execute("PRAGMA temp_store=MEMORY")
    return conn


def init_db(db_path: str) -> None:
    """부모 디렉터리 생성 후 DDL·인덱스를 멱등 실행하고 schema_version을 기록한다."""
    if db_path != ":memory:":
        parent = Path(db_path).expanduser().parent
        if str(parent) not in ("", "."):
            parent.mkdir(parents=True, exist_ok=True)
    conn = connect(db_path)
    try:
        conn.executescript(_DDL)
        existing = get_meta(conn, "schema_version")
        if existing is not None and existing > SCHEMA_VERSION:
            raise RuntimeError(f"DB schema_version {existing} > {SCHEMA_VERSION}: 다운그레이드 금지")
        set_meta(conn, "schema_version", SCHEMA_VERSION)
        conn.commit()
    finally:
        conn.close()


def get_meta(conn: sqlite3.Connection, key: str) -> str | None:
    """meta 값을 반환한다. 없으면 None."""
    row = conn.execute("SELECT value FROM meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_meta(conn: sqlite3.Connection, key: str, value: str) -> None:
    """meta 값을 저장한다(커밋은 호출자 책임이되 단독 호출 시 즉시 반영되도록 커밋)."""
    conn.execute(
        "INSERT INTO meta (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        (key, str(value)),
    )
    conn.commit()


def audit(conn: sqlite3.Connection, project_id: int | None, action: str,
          entity: str = "", entity_id: str | int | None = None,
          detail: dict | None = None, actor: str = "local") -> None:
    """audit_logs에 기록한다. 자체 커밋하지 않는다(호출자 트랜잭션 내 실행)."""
    try:
        eid = int(entity_id) if entity_id is not None and not isinstance(entity_id, bool) else None
    except (TypeError, ValueError):
        eid = None
    conn.execute(
        "INSERT INTO audit_logs (project_id, ts, actor, action, entity, entity_id, detail_json) "
        "VALUES (?, ?, ?, ?, ?, ?, ?)",
        (project_id, now_iso(), actor, action, entity, eid,
         json.dumps(detail or {}, ensure_ascii=False, separators=(",", ":"))),
    )


def _loads(value: Any, default: Any) -> Any:
    if isinstance(value, (list, dict)):
        return value
    try:
        parsed = json.loads(value) if value else default
    except (TypeError, ValueError):
        return default
    return parsed if type(parsed) is type(default) else default


def _dumps(value: Any) -> str:
    if isinstance(value, str):
        return value
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def list_audit(conn: sqlite3.Connection, project_id: int | None = None,
               limit: int = 50) -> list[dict]:
    """감사 로그를 최신순으로 반환하고 detail 키를 추가한다."""
    limit = max(1, min(int(limit), 1000))
    if project_id is None:
        rows = conn.execute(
            "SELECT * FROM audit_logs ORDER BY ts DESC, id DESC LIMIT ?", (limit,)
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM audit_logs WHERE project_id = ? ORDER BY ts DESC, id DESC LIMIT ?",
            (project_id, limit),
        ).fetchall()
    out = []
    for row in rows:
        d = dict(row)
        d["detail"] = _loads(d.get("detail_json"), {})
        out.append(d)
    return out


# --- 내부 CRUD 헬퍼 -------------------------------------------------------

def _prepare(table: str, data: dict, base: dict | None = None) -> dict:
    """기본값·기존 행과 병합하고 JSON 별칭 키를 컬럼으로 변환한다."""
    merged: dict[str, Any] = dict(_DEFAULTS.get(table, {}))
    if base:
        merged.update({k: v for k, v in base.items() if k in _COLUMNS[table]})
    merged.update(data or {})
    # 별칭 → JSON 컬럼
    if table == "unit_prices" and "breakdown" in merged:
        merged["breakdown_json"] = _dumps(merged.pop("breakdown"))
    if table in ("change_orders", "purchase_orders") and "items" in merged:
        merged["items_json"] = _dumps(merged.pop("items"))
    for col in JSON_COLUMNS.get(table, ()):
        if col in merged and not col.endswith("_json"):
            merged[col] = _dumps(merged[col])
        elif col.endswith("_json") and col in merged:
            merged[col] = _dumps(merged[col])
    # NULL 값은 스키마의 NOT NULL 제약에 맞게 기본값으로 정규화한다.
    # (nullable FK 컬럼인 project_id는 _DEFAULTS에 없으므로 None을 그대로 허용)
    defaults = _DEFAULTS.get(table, {})
    for key, val in list(merged.items()):
        if val is None and key != "project_id":
            merged[key] = defaults.get(key, "")
    return {k: v for k, v in merged.items() if k in _COLUMNS[table]}


def _insert(conn: sqlite3.Connection, table: str, values: dict) -> int:
    cols = [c for c in _COLUMNS[table] if c in values]
    sql = (f"INSERT INTO {table} ({', '.join(cols)}) "
           f"VALUES ({', '.join('?' for _ in cols)})")
    cur = conn.execute(sql, [values[c] for c in cols])
    return int(cur.lastrowid)


def _update(conn: sqlite3.Connection, table: str, row_id: int, values: dict) -> None:
    cols = [c for c in _COLUMNS[table] if c in values]
    if not cols:
        return
    sql = f"UPDATE {table} SET {', '.join(c + ' = ?' for c in cols)} WHERE id = ?"
    cur = conn.execute(sql, [values[c] for c in cols] + [row_id])
    if cur.rowcount == 0:
        raise LookupError("not found")


def _get(conn: sqlite3.Connection, table: str, row_id: int) -> dict | None:
    row = conn.execute(f"SELECT * FROM {table} WHERE id = ?", (row_id,)).fetchone()
    return _decode(table, dict(row)) if row else None


def _list(conn: sqlite3.Connection, table: str, where: str = "",
          params: tuple = (), order: str = "id") -> list[dict]:
    sql = f"SELECT * FROM {table} {where} ORDER BY {order}"
    return [_decode(table, dict(r)) for r in conn.execute(sql, params).fetchall()]


def _decode(table: str, d: dict) -> dict:
    if table == "projects":
        d["work_weekdays"] = _loads(d.get("work_weekdays"), [1, 2, 3, 4, 5, 6])
        d["holidays"] = _loads(d.get("holidays"), [])
    elif table == "unit_prices":
        d["breakdown"] = _loads(d.get("breakdown_json"), {})
    elif table in ("change_orders", "purchase_orders"):
        d["items"] = _loads(d.get("items_json"), [])
    return d


def _create(conn: sqlite3.Connection, table: str, data: dict,
            getter: Any, dup_msg: str | None = None) -> dict:
    values = _prepare(table, data)
    now = now_iso()
    if "created_at" in _COLUMNS[table]:
        values.setdefault("created_at", now)
        if not values.get("created_at"):
            values["created_at"] = now
    if "updated_at" in _COLUMNS[table]:
        values["updated_at"] = now
    try:
        row_id = _insert(conn, table, values)
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        if dup_msg and "UNIQUE" in str(exc).upper():
            raise ValueError(dup_msg) from exc
        raise
    conn.commit()
    return getter(conn, row_id)


def _patch(conn: sqlite3.Connection, table: str, row_id: int, data: dict,
           getter: Any, dup_msg: str | None = None) -> dict:
    existing = _get(conn, table, row_id)
    if existing is None:
        raise LookupError("not found")
    values = _prepare(table, data, base=existing)
    values.pop("project_id", None) if "project_id" not in (data or {}) else None
    if "updated_at" in _COLUMNS[table]:
        values["updated_at"] = now_iso()
    try:
        _update(conn, table, row_id, values)
    except sqlite3.IntegrityError as exc:
        conn.rollback()
        if dup_msg and "UNIQUE" in str(exc).upper():
            raise ValueError(dup_msg) from exc
        raise
    conn.commit()
    return getter(conn, row_id)


def _delete(conn: sqlite3.Connection, table: str, row_id: int) -> bool:
    cur = conn.execute(f"DELETE FROM {table} WHERE id = ?", (row_id,))
    if cur.rowcount == 0:
        conn.rollback()
        raise LookupError("not found")
    conn.commit()
    return True


# --- 프로젝트 -------------------------------------------------------------

def list_projects(conn: sqlite3.Connection) -> list[dict]:
    """전체 프로젝트를 반환한다."""
    return _list(conn, "projects")


def get_project(conn: sqlite3.Connection, pid: int) -> dict | None:
    """프로젝트 1건을 반환한다."""
    return _get(conn, "projects", pid)


def create_project(conn: sqlite3.Connection, data: dict) -> dict:
    """프로젝트를 생성해 반환한다."""
    return _create(conn, "projects", data, get_project, "이미 존재하는 프로젝트코드입니다")


def update_project(conn: sqlite3.Connection, pid: int, data: dict) -> dict:
    """프로젝트를 부분 수정해 반환한다."""
    return _patch(conn, "projects", pid, data, get_project, "이미 존재하는 프로젝트코드입니다")


def delete_project(conn: sqlite3.Connection, pid: int) -> bool:
    """프로젝트를 삭제한다(자식 CASCADE, 감사 기록 포함)."""
    if get_project(conn, pid) is None:
        raise LookupError("not found")
    audit(conn, pid, "project.delete", "project", pid, {})
    conn.execute("DELETE FROM projects WHERE id = ?", (pid,))
    conn.commit()
    return True


# --- BOM ------------------------------------------------------------------

def list_bom(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """프로젝트 BOM 목록을 정렬순으로 반환한다."""
    return _list(conn, "bom_items", "WHERE project_id = ?", (project_id,),
                 "sort_order, id")


def get_bom(conn: sqlite3.Connection, item_id: int) -> dict | None:
    """BOM 항목 1건을 반환한다."""
    return _get(conn, "bom_items", item_id)


def _check_bom_dup(conn: sqlite3.Connection, project_id: int, code: str,
                   exclude_id: int | None = None) -> None:
    if not code:
        return
    row = conn.execute(
        "SELECT id FROM bom_items WHERE project_id = ? AND code = ?",
        (project_id, code)).fetchone()
    if row and row["id"] != exclude_id:
        raise ValueError("이미 존재하는 품목코드입니다")


def create_bom(conn: sqlite3.Connection, project_id: int, data: dict) -> dict:
    """BOM 항목을 생성한다. 같은 프로젝트 내 코드 중복 시 ValueError."""
    _check_bom_dup(conn, project_id, str((data or {}).get("code") or ""))
    return _create(conn, "bom_items", {**(data or {}), "project_id": project_id},
                   get_bom, "이미 존재하는 품목코드입니다")


def update_bom(conn: sqlite3.Connection, item_id: int, data: dict) -> dict:
    """BOM 항목을 기존 행과 병합해 부분 수정한다."""
    existing = get_bom(conn, item_id)
    if existing is None:
        raise LookupError("not found")
    _check_bom_dup(conn, existing["project_id"],
                   str((data or {}).get("code", existing.get("code") or "")), item_id)
    return _patch(conn, "bom_items", item_id, data, get_bom,
                  "이미 존재하는 품목코드입니다")


def delete_bom(conn: sqlite3.Connection, item_id: int) -> bool:
    """BOM 항목을 삭제한다."""
    return _delete(conn, "bom_items", item_id)


# --- 일위대가 -------------------------------------------------------------

def list_unit_prices(conn: sqlite3.Connection,
                     project_id: int) -> tuple[list[dict], list[dict]]:
    """(프로젝트 항목, 공용 라이브러리 항목)을 반환한다."""
    own = _list(conn, "unit_prices", "WHERE project_id = ?", (project_id,), "code, id")
    shared = _list(conn, "unit_prices", "WHERE project_id IS NULL", (), "code, id")
    return own, shared


def get_unit_price(conn: sqlite3.Connection, up_id: int) -> dict | None:
    """일위대가 1건을 반환한다(breakdown 키 포함)."""
    return _get(conn, "unit_prices", up_id)


def create_unit_price(conn: sqlite3.Connection, project_id: int | None,
                      data: dict) -> dict:
    """일위대가를 생성한다. 같은 project_id 내 code 중복 시 ValueError."""
    return _create(conn, "unit_prices", {**(data or {}), "project_id": project_id},
                   get_unit_price, "이미 존재하는 품목코드입니다")


def update_unit_price(conn: sqlite3.Connection, up_id: int, data: dict) -> dict:
    """일위대가를 부분 수정한다."""
    return _patch(conn, "unit_prices", up_id, data, get_unit_price,
                  "이미 존재하는 품목코드입니다")


def delete_unit_price(conn: sqlite3.Connection, up_id: int) -> bool:
    """일위대가를 삭제한다."""
    return _delete(conn, "unit_prices", up_id)


# --- 공정 -----------------------------------------------------------------

def list_tasks(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """공정 작업 목록을 반환한다."""
    return _list(conn, "schedule_tasks", "WHERE project_id = ?", (project_id,),
                 "sort_order, id")


def get_task(conn: sqlite3.Connection, task_id: int) -> dict | None:
    """공정 작업 1건을 반환한다."""
    return _get(conn, "schedule_tasks", task_id)


def create_task(conn: sqlite3.Connection, project_id: int, data: dict) -> dict:
    """공정 작업을 생성한다."""
    return _create(conn, "schedule_tasks", {**(data or {}), "project_id": project_id},
                   get_task, "이미 존재하는 공정코드입니다")


def update_task(conn: sqlite3.Connection, task_id: int, data: dict) -> dict:
    """공정 작업을 부분 수정한다."""
    return _patch(conn, "schedule_tasks", task_id, data, get_task,
                  "이미 존재하는 공정코드입니다")


def delete_task(conn: sqlite3.Connection, task_id: int) -> bool:
    """공정 작업을 삭제한다."""
    return _delete(conn, "schedule_tasks", task_id)


def list_deps(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """공정 의존성 목록을 반환한다."""
    return _list(conn, "schedule_deps", "WHERE project_id = ?", (project_id,))


def get_dep(conn: sqlite3.Connection, dep_id: int) -> dict | None:
    """공정 의존성 1건을 반환한다."""
    return _get(conn, "schedule_deps", dep_id)


def create_dep(conn: sqlite3.Connection, project_id: int, data: dict) -> dict:
    """공정 의존성을 생성한다."""
    return _create(conn, "schedule_deps", {**(data or {}), "project_id": project_id},
                   get_dep, "이미 존재하는 의존성입니다")


def delete_dep(conn: sqlite3.Connection, dep_id: int) -> bool:
    """공정 의존성을 삭제한다."""
    return _delete(conn, "schedule_deps", dep_id)


# --- 변경계약 -------------------------------------------------------------

def list_vos(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """변경계약 목록을 반환한다(items 키 포함)."""
    return _list(conn, "change_orders", "WHERE project_id = ?", (project_id,))


def get_vo(conn: sqlite3.Connection, vo_id: int) -> dict | None:
    """변경계약 1건을 반환한다."""
    return _get(conn, "change_orders", vo_id)


def create_vo(conn: sqlite3.Connection, project_id: int, data: dict) -> dict:
    """변경계약을 생성한다(계산 필드 포함 저장)."""
    return _create(conn, "change_orders", {**(data or {}), "project_id": project_id},
                   get_vo, "이미 존재하는 VO 번호입니다")


def update_vo(conn: sqlite3.Connection, vo_id: int, data: dict) -> dict:
    """변경계약을 부분 수정한다."""
    return _patch(conn, "change_orders", vo_id, data, get_vo,
                  "이미 존재하는 VO 번호입니다")


def delete_vo(conn: sqlite3.Connection, vo_id: int) -> bool:
    """변경계약을 삭제한다."""
    return _delete(conn, "change_orders", vo_id)


# --- 리스크 ---------------------------------------------------------------

def list_risks(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """리스크 목록을 반환한다."""
    return _list(conn, "risks", "WHERE project_id = ?", (project_id,))


def get_risk(conn: sqlite3.Connection, risk_id: int) -> dict | None:
    """리스크 1건을 반환한다."""
    return _get(conn, "risks", risk_id)


def create_risk(conn: sqlite3.Connection, project_id: int, data: dict) -> dict:
    """리스크를 생성한다."""
    return _create(conn, "risks", {**(data or {}), "project_id": project_id}, get_risk)


def update_risk(conn: sqlite3.Connection, risk_id: int, data: dict) -> dict:
    """리스크를 부분 수정한다."""
    return _patch(conn, "risks", risk_id, data, get_risk)


def delete_risk(conn: sqlite3.Connection, risk_id: int) -> bool:
    """리스크를 삭제한다."""
    return _delete(conn, "risks", risk_id)


# --- 발주서 ---------------------------------------------------------------

def list_pos(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """발주서 목록을 반환한다(items 키 포함)."""
    return _list(conn, "purchase_orders", "WHERE project_id = ?", (project_id,))


def get_po(conn: sqlite3.Connection, po_id: int) -> dict | None:
    """발주서 1건을 반환한다."""
    return _get(conn, "purchase_orders", po_id)


def create_po(conn: sqlite3.Connection, project_id: int, data: dict) -> dict:
    """발주서를 생성한다."""
    return _create(conn, "purchase_orders", {**(data or {}), "project_id": project_id},
                   get_po, "이미 존재하는 발주서 번호입니다")


def update_po(conn: sqlite3.Connection, po_id: int, data: dict) -> dict:
    """발주서를 부분 수정한다."""
    return _patch(conn, "purchase_orders", po_id, data, get_po,
                  "이미 존재하는 발주서 번호입니다")


def delete_po(conn: sqlite3.Connection, po_id: int) -> bool:
    """발주서를 삭제한다."""
    return _delete(conn, "purchase_orders", po_id)


# --- 벤더 -----------------------------------------------------------------

def list_vendors(conn: sqlite3.Connection, project_id: int) -> list[dict]:
    """프로젝트 벤더와 공용 벤더(project_id IS NULL)를 함께 반환한다."""
    return _list(conn, "vendors", "WHERE project_id = ? OR project_id IS NULL",
                 (project_id,), "name, id")


def get_vendor(conn: sqlite3.Connection, vendor_id: int) -> dict | None:
    """벤더 1건을 반환한다."""
    return _get(conn, "vendors", vendor_id)


def create_vendor(conn: sqlite3.Connection, project_id: int | None,
                  data: dict) -> dict:
    """벤더를 생성한다(project_id=None이면 공용)."""
    return _create(conn, "vendors", {**(data or {}), "project_id": project_id},
                   get_vendor)


def update_vendor(conn: sqlite3.Connection, vendor_id: int, data: dict) -> dict:
    """벤더를 부분 수정한다."""
    return _patch(conn, "vendors", vendor_id, data, get_vendor)


def delete_vendor(conn: sqlite3.Connection, vendor_id: int) -> bool:
    """벤더를 삭제한다."""
    return _delete(conn, "vendors", vendor_id)


if __name__ == "__main__":
    init_db(DEFAULT_DB_FILENAME)
    print("initialized")
