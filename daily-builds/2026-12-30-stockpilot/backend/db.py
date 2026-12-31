"""StockPilot 재고·판매·공급사·발주 데이터의 SQLite 저장소."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone


_KST = timezone(timedelta(hours=9))

# 외래 키 의존성을 고려한 삭제 순서이자 조회 가능한 테이블 목록이다.
_TABLES = (
    "purchase_order_items", "purchase_orders", "alerts",
    "inventory_snapshots", "daily_sales", "skus", "suppliers",
    "warehouses", "channels", "audit_log", "settings",
)

_SUPPLIER_FIELDS = (
    "name", "contact_name", "email", "phone", "lead_time_days",
    "lead_time_sd", "min_order_qty", "order_multiple", "unit_cost",
    "payment_terms", "active", "code",
)

_SKU_FIELDS = (
    "sku_code", "name", "category", "brand", "channel_id", "supplier_id",
    "unit_cost", "unit_price", "moq", "pack_size", "shelf_life_days", "active",
)

_PO_TRANSITIONS = {
    "draft": ("issued", "cancelled"),
    "issued": ("confirmed", "cancelled"),
    "confirmed": ("received", "cancelled"),
    "received": (),
    "cancelled": (),
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS channels (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL UNIQUE,
  commission_rate REAL NOT NULL DEFAULT 0.0,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS warehouses (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL UNIQUE,
  location TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS suppliers (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  contact_name TEXT NOT NULL DEFAULT '',
  email TEXT NOT NULL DEFAULT '',
  phone TEXT NOT NULL DEFAULT '',
  lead_time_days INTEGER NOT NULL DEFAULT 14,
  lead_time_sd REAL NOT NULL DEFAULT 2.0,
  min_order_qty INTEGER NOT NULL DEFAULT 1,
  order_multiple INTEGER NOT NULL DEFAULT 1,
  unit_cost REAL NOT NULL DEFAULT 0.0,
  payment_terms TEXT NOT NULL DEFAULT '',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS skus (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sku_code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  category TEXT NOT NULL DEFAULT '미분류',
  brand TEXT NOT NULL DEFAULT '',
  channel_id INTEGER REFERENCES channels(id) ON DELETE SET NULL,
  supplier_id INTEGER REFERENCES suppliers(id) ON DELETE SET NULL,
  unit_cost REAL NOT NULL DEFAULT 0.0,
  unit_price REAL NOT NULL DEFAULT 0.0,
  moq INTEGER NOT NULL DEFAULT 1,
  pack_size INTEGER NOT NULL DEFAULT 1,
  shelf_life_days INTEGER NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS daily_sales (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sku_id INTEGER NOT NULL REFERENCES skus(id) ON DELETE CASCADE,
  channel_id INTEGER NOT NULL REFERENCES channels(id) ON DELETE CASCADE,
  sale_date TEXT NOT NULL,
  qty INTEGER NOT NULL DEFAULT 0,
  revenue REAL NOT NULL DEFAULT 0.0,
  UNIQUE(sku_id, channel_id, sale_date)
);
CREATE TABLE IF NOT EXISTS inventory_snapshots (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sku_id INTEGER NOT NULL REFERENCES skus(id) ON DELETE CASCADE,
  warehouse_id INTEGER NOT NULL REFERENCES warehouses(id) ON DELETE CASCADE,
  snapshot_date TEXT NOT NULL,
  on_hand INTEGER NOT NULL DEFAULT 0,
  on_order INTEGER NOT NULL DEFAULT 0,
  allocated INTEGER NOT NULL DEFAULT 0,
  UNIQUE(sku_id, warehouse_id, snapshot_date)
);
CREATE TABLE IF NOT EXISTS purchase_orders (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  po_number TEXT NOT NULL UNIQUE,
  supplier_id INTEGER NOT NULL REFERENCES suppliers(id),
  status TEXT NOT NULL DEFAULT 'draft',
  order_date TEXT NOT NULL,
  expected_date TEXT NOT NULL DEFAULT '',
  total_qty INTEGER NOT NULL DEFAULT 0,
  total_cost REAL NOT NULL DEFAULT 0.0,
  note TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS purchase_order_items (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  po_id INTEGER NOT NULL REFERENCES purchase_orders(id) ON DELETE CASCADE,
  sku_id INTEGER NOT NULL REFERENCES skus(id),
  qty INTEGER NOT NULL,
  unit_cost REAL NOT NULL DEFAULT 0.0,
  line_total REAL NOT NULL DEFAULT 0.0,
  reason TEXT NOT NULL DEFAULT '',
  stockout_days REAL
);
CREATE TABLE IF NOT EXISTS alerts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  sku_id INTEGER NOT NULL REFERENCES skus(id) ON DELETE CASCADE,
  alert_type TEXT NOT NULL,
  severity TEXT NOT NULL,
  message TEXT NOT NULL,
  value REAL NOT NULL DEFAULT 0.0,
  threshold REAL NOT NULL DEFAULT 0.0,
  acknowledged INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS audit_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts TEXT NOT NULL,
  actor TEXT NOT NULL DEFAULT 'system',
  action TEXT NOT NULL,
  entity TEXT NOT NULL DEFAULT '',
  entity_id TEXT NOT NULL DEFAULT '',
  detail TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_daily_sales_sku_date
  ON daily_sales(sku_id, sale_date);
CREATE INDEX IF NOT EXISTS idx_inventory_snapshots_sku_date
  ON inventory_snapshots(sku_id, snapshot_date);
CREATE INDEX IF NOT EXISTS idx_alerts_severity
  ON alerts(severity);
CREATE INDEX IF NOT EXISTS idx_purchase_orders_status
  ON purchase_orders(status);
"""

# 창고마다 기준일이 다를 수 있으므로 상품·창고별 최신 행을 먼저 선택한다.
_LATEST_INVENTORY = """
SELECT i.*
FROM inventory_snapshots AS i
WHERE i.snapshot_date = (
    SELECT MAX(j.snapshot_date)
    FROM inventory_snapshots AS j
    WHERE j.sku_id = i.sku_id AND j.warehouse_id = i.warehouse_id
)
"""

_SKU_SELECT = f"""
WITH latest AS ({_LATEST_INVENTORY}),
inventory AS (
    SELECT sku_id, SUM(on_hand) AS on_hand, SUM(on_order) AS on_order
    FROM latest GROUP BY sku_id
)
SELECT s.*, c.name AS channel_name, p.name AS supplier_name,
       p.lead_time_days AS supplier_lead_time_days,
       p.lead_time_sd AS supplier_lead_time_sd,
       p.min_order_qty AS supplier_moq,
       p.order_multiple AS supplier_order_multiple,
       COALESCE(i.on_hand, 0) AS on_hand,
       COALESCE(i.on_order, 0) AS on_order
FROM skus AS s
LEFT JOIN channels AS c ON c.id = s.channel_id
LEFT JOIN suppliers AS p ON p.id = s.supplier_id
LEFT JOIN inventory AS i ON i.sku_id = s.id
"""

_ALERT_SELECT = """
SELECT a.*, s.sku_code, s.name AS sku_name, s.category
FROM alerts AS a
JOIN skus AS s ON s.id = a.sku_id
"""

_PO_SELECT = """
SELECT p.*, s.name AS supplier_name,
       (SELECT COUNT(*) FROM purchase_order_items AS i
        WHERE i.po_id = p.id) AS item_count
FROM purchase_orders AS p
JOIN suppliers AS s ON s.id = p.supplier_id
"""


def connect(db_path: str) -> sqlite3.Connection:
    """행 이름 조회와 외래 키 검증을 활성화한 SQLite 연결을 반환한다."""
    conn = sqlite3.connect(db_path, timeout=5.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
    except Exception:
        conn.close()
        raise
    return conn


def init_db(db_path: str) -> sqlite3.Connection:
    """전체 테이블과 인덱스를 생성하고 초기화된 연결을 반환한다."""
    conn = connect(db_path)
    try:
        conn.executescript(_SCHEMA)
        conn.commit()
    except Exception:
        conn.close()
        raise
    return conn


def now_kst() -> str:
    """한국 표준시 기준 현재 시각을 초 단위로 반환한다."""
    return datetime.now(_KST).strftime("%Y-%m-%d %H:%M:%S")


def today_kst() -> str:
    """한국 표준시 기준 오늘 날짜를 반환한다."""
    return datetime.now(_KST).date().isoformat()


def add_days(date_str: str, days: int) -> str:
    """기준 날짜에 지정한 일수를 더한 날짜를 반환한다."""
    return (date.fromisoformat(date_str) + timedelta(days=days)).isoformat()


def _one(conn, sql: str, args: tuple = ()) -> dict | None:
    """조회 결과 첫 행을 사전으로 변환한다."""
    row = conn.execute(sql, args).fetchone()
    return dict(row) if row is not None else None


def _all(conn, sql: str, args: tuple = ()) -> list[dict]:
    """조회 결과 전체를 사전 목록으로 변환한다."""
    return [dict(row) for row in conn.execute(sql, args)]


@contextmanager
def _atomic(conn):
    """호출자의 트랜잭션을 유지하면서 복합 작업의 부분 반영을 방지한다."""
    started = not conn.in_transaction
    if started:
        conn.execute("BEGIN IMMEDIATE")
    conn.execute("SAVEPOINT stockpilot_operation")
    try:
        yield
        conn.execute("RELEASE SAVEPOINT stockpilot_operation")
    except BaseException:
        if started:
            conn.rollback()
        else:
            conn.execute("ROLLBACK TO SAVEPOINT stockpilot_operation")
            conn.execute("RELEASE SAVEPOINT stockpilot_operation")
        raise


def _required_text(value, field: str) -> str:
    """필수 문자열의 앞뒤 공백을 제거하고 빈 값을 거부한다."""
    text = str(value).strip() if value is not None else ""
    if not text:
        raise ValueError(f"{field}_required")
    return text


def _next_code(conn, table: str, prefix: str) -> str:
    """기존 사용자 지정 코드와 충돌하지 않는 자동 코드를 생성한다."""
    if table not in ("channels", "warehouses", "suppliers"):
        raise ValueError("invalid_table")
    number = conn.execute(
        f"SELECT COALESCE(MAX(id), 0) + 1 FROM {table}"
    ).fetchone()[0]
    while conn.execute(
        f"SELECT 1 FROM {table} WHERE code = ?", (f"{prefix}-{number}",)
    ).fetchone():
        number += 1
    return f"{prefix}-{number}"


def _insert(conn, table: str, values: dict) -> int:
    """내부 허용 목록으로 구성한 필드만 매개변수 바인딩으로 삽입한다."""
    columns = ", ".join(values)
    placeholders = ", ".join("?" for _ in values)
    cursor = conn.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",
        tuple(values.values()),
    )
    return cursor.lastrowid


def _update(conn, table: str, row_id: int, values: dict) -> None:
    """검증된 필드만 부분 수정하고 대상이 없으면 예외를 발생시킨다."""
    if not values:
        if not conn.execute(
            f"SELECT 1 FROM {table} WHERE id = ?", (row_id,)
        ).fetchone():
            raise KeyError(row_id)
        return
    assignments = ", ".join(f"{key} = ?" for key in values)
    cursor = conn.execute(
        f"UPDATE {table} SET {assignments} WHERE id = ?",
        (*values.values(), row_id),
    )
    if cursor.rowcount == 0:
        raise KeyError(row_id)


def log_audit(conn, actor: str, action: str, entity: str = "",
              entity_id: str = "", detail: str = "") -> int:
    """감사 로그를 기록하고 생성된 식별자를 반환한다."""
    cursor = conn.execute(
        """INSERT INTO audit_log (ts, actor, action, entity, entity_id, detail)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (now_kst(), actor, action, entity, str(entity_id), detail),
    )
    return cursor.lastrowid


def list_audit(conn, limit: int = 100) -> list[dict]:
    """최근 감사 로그부터 지정한 개수만큼 조회한다."""
    return _all(conn, "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?",
                (max(0, int(limit)),))


def count_rows(conn, table: str) -> int:
    """허용된 테이블의 행 수를 반환하며 그 외 이름은 거부한다."""
    if table not in _TABLES:
        return 0
    return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def get_setting(conn, key: str, default: str | None = None) -> str | None:
    """설정값이 존재하지 않으면 지정한 기본값을 반환한다."""
    row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
    return row["value"] if row is not None else default


def set_setting(conn, key: str, value: str) -> None:
    """설정 키가 존재하면 갱신하고 없으면 추가한다."""
    conn.execute(
        """INSERT INTO settings (key, value) VALUES (?, ?)
           ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
        (key, value),
    )


def reset_all_data(conn) -> None:
    """모든 업무 데이터와 자동 증가 식별자 시퀀스를 초기화한다."""
    with _atomic(conn):
        for table in _TABLES:
            conn.execute(f"DELETE FROM {table}")
        if conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'"
        ).fetchone():
            conn.execute("DELETE FROM sqlite_sequence")


def list_channels(conn) -> list[dict]:
    """판매 채널을 등록 순서로 조회한다."""
    return _all(conn, "SELECT * FROM channels ORDER BY id")


def get_channel(conn, channel_id: int) -> dict | None:
    """식별자로 판매 채널을 조회한다."""
    return _one(conn, "SELECT * FROM channels WHERE id = ?", (channel_id,))


def create_channel(conn, data: dict) -> dict:
    """판매 채널을 생성하고 코드가 비어 있으면 자동 부여한다."""
    name = _required_text(data.get("name"), "name")
    with _atomic(conn):
        code = str(data.get("code") or "").strip() or _next_code(conn, "channels", "CH")
        channel_id = _insert(conn, "channels", {
            "code": code, "name": name,
            "commission_rate": float(data.get("commission_rate", 0.0)),
            "active": int(data.get("active", 1)), "created_at": now_kst(),
        })
        return get_channel(conn, channel_id)


def get_or_create_channel(conn, name: str, commission_rate: float = 0.0) -> dict:
    """채널명을 대소문자 구분 없이 조회하고 없으면 생성한다."""
    name = _required_text(name, "name")
    with _atomic(conn):
        row = _one(conn, "SELECT * FROM channels WHERE name = ? COLLATE NOCASE",
                   (name,))
        if row is not None:
            return row
        return create_channel(conn, {"name": name, "commission_rate": commission_rate})


def list_warehouses(conn) -> list[dict]:
    """전체 창고를 등록 순서로 조회한다."""
    return _all(conn, "SELECT * FROM warehouses ORDER BY id")


def get_or_create_warehouse(conn, name: str) -> dict:
    """창고명으로 조회하고 없으면 자동 코드와 빈 위치로 생성한다."""
    name = _required_text(name, "name")
    with _atomic(conn):
        row = _one(conn, "SELECT * FROM warehouses WHERE name = ? COLLATE NOCASE",
                   (name,))
        if row is not None:
            return row
        warehouse_id = _insert(conn, "warehouses", {
            "code": _next_code(conn, "warehouses", "WH"),
            "name": name, "location": "", "created_at": now_kst(),
        })
        return _one(conn, "SELECT * FROM warehouses WHERE id = ?", (warehouse_id,))


def list_suppliers(conn) -> list[dict]:
    """활성 공급사를 우선하고 같은 상태에서는 등록 순서로 조회한다."""
    return _all(conn, "SELECT * FROM suppliers ORDER BY active DESC, id ASC")


def get_supplier(conn, supplier_id: int) -> dict | None:
    """공급사 전체 정보를 조회한다."""
    return _one(conn, "SELECT * FROM suppliers WHERE id = ?", (supplier_id,))


def _supplier_values(data: dict) -> dict:
    """공급사 허용 필드를 추출하고 리드타임과 발주 제약을 보정한다."""
    values = {key: data[key] for key in _SUPPLIER_FIELDS if key in data}
    if "name" in values:
        values["name"] = _required_text(values["name"], "name")
    if "code" in values:
        values["code"] = _required_text(values["code"], "code")
    for key in ("contact_name", "email", "phone", "payment_terms"):
        if key in values:
            values[key] = str(values[key] or "").strip()
    if "lead_time_days" in values:
        values["lead_time_days"] = max(0, int(values["lead_time_days"]))
    for key in ("lead_time_sd", "unit_cost"):
        if key in values:
            values[key] = max(0.0, float(values[key]))
    for key in ("min_order_qty", "order_multiple"):
        if key in values:
            values[key] = max(1, int(values[key]))
    if "active" in values:
        values["active"] = int(bool(int(values["active"])))
    return values


def create_supplier(conn, data: dict) -> dict:
    """공급사를 생성하고 미지정 항목에는 스키마 기본값을 적용한다."""
    name = _required_text(data.get("name"), "name")
    with _atomic(conn):
        code = str(data.get("code") or "").strip() or _next_code(conn, "suppliers", "SUP")
        values = _supplier_values({**data, "name": name, "code": code})
        values["created_at"] = now_kst()
        supplier_id = _insert(conn, "suppliers", values)
        return get_supplier(conn, supplier_id)


def update_supplier(conn, supplier_id: int, data: dict) -> dict:
    """기존 공급사의 허용된 필드만 수정한다."""
    with _atomic(conn):
        if get_supplier(conn, supplier_id) is None:
            raise KeyError(supplier_id)
        _update(conn, "suppliers", supplier_id, _supplier_values(data))
        return get_supplier(conn, supplier_id)


def delete_supplier(conn, supplier_id: int) -> None:
    """활성 여부와 관계없이 상품이나 발주서가 참조하는 공급사는 보호한다."""
    with _atomic(conn):
        if get_supplier(conn, supplier_id) is None:
            raise KeyError(supplier_id)
        if conn.execute(
            """SELECT 1 FROM skus WHERE supplier_id = ?
               UNION ALL
               SELECT 1 FROM purchase_orders WHERE supplier_id = ?
               LIMIT 1""",
            (supplier_id, supplier_id),
        ).fetchone():
            raise ValueError("referenced")
        conn.execute("DELETE FROM suppliers WHERE id = ?", (supplier_id,))


def list_skus(conn, include_inactive: bool = False) -> list[dict]:
    """채널·공급사 정보와 창고별 최신 재고 합계를 포함한 상품 목록을 반환한다."""
    condition = "" if include_inactive else " WHERE s.active = 1"
    return _all(conn, _SKU_SELECT + condition + " ORDER BY s.id ASC")


def get_sku(conn, sku_id: int) -> dict | None:
    """비활성 상품을 포함해 식별자로 상품 상세 정보를 조회한다."""
    return _one(conn, _SKU_SELECT + " WHERE s.id = ?", (sku_id,))


def get_sku_by_code(conn, sku_code: str) -> dict | None:
    """고유 상품코드로 상품의 기본 정보를 조회한다."""
    return _one(conn, "SELECT * FROM skus WHERE sku_code = ?", (sku_code,))


def _sku_values(conn, data: dict) -> dict:
    """상품 허용 필드를 정리하고 선택적 외래 키의 유효성을 검증한다."""
    values = {key: data[key] for key in _SKU_FIELDS if key in data}
    for key in ("sku_code", "name"):
        if key in values:
            values[key] = _required_text(values[key], key)
    if "category" in values:
        values["category"] = str(values["category"] or "").strip() or "미분류"
    if "brand" in values:
        values["brand"] = str(values["brand"] or "").strip()
    for key, table in (("channel_id", "channels"), ("supplier_id", "suppliers")):
        if key not in values or values[key] is None:
            continue
        if not conn.execute(
            f"SELECT 1 FROM {table} WHERE id = ?", (values[key],)
        ).fetchone():
            raise ValueError("invalid_reference")
    for key in ("unit_cost", "unit_price"):
        if key in values:
            values[key] = max(0.0, float(values[key]))
    for key in ("moq", "pack_size"):
        if key in values:
            values[key] = max(1, int(values[key]))
    if "shelf_life_days" in values:
        values["shelf_life_days"] = max(0, int(values["shelf_life_days"]))
    if "active" in values:
        values["active"] = int(bool(int(values["active"])))
    return values


def create_sku(conn, data: dict) -> dict:
    """필수 상품코드와 상품명을 검증한 후 신규 상품을 생성한다."""
    sku_code = _required_text(data.get("sku_code"), "sku_code")
    name = _required_text(data.get("name"), "name")
    with _atomic(conn):
        if get_sku_by_code(conn, sku_code) is not None:
            raise ValueError("duplicate_sku_code")
        values = _sku_values(conn, {**data, "sku_code": sku_code, "name": name})
        values["created_at"] = now_kst()
        sku_id = _insert(conn, "skus", values)
        return get_sku(conn, sku_id)


def update_sku(conn, sku_id: int, data: dict) -> dict:
    """상품의 허용 필드만 수정하고 다른 상품과의 코드 중복을 방지한다."""
    with _atomic(conn):
        if not conn.execute("SELECT 1 FROM skus WHERE id = ?", (sku_id,)).fetchone():
            raise KeyError(sku_id)
        values = _sku_values(conn, data)
        if "sku_code" in values and conn.execute(
            "SELECT 1 FROM skus WHERE sku_code = ? AND id <> ?",
            (values["sku_code"], sku_id),
        ).fetchone():
            raise ValueError("duplicate_sku_code")
        _update(conn, "skus", sku_id, values)
        return get_sku(conn, sku_id)


def delete_sku(conn, sku_id: int) -> None:
    """판매 이력과 발주 이력을 보존하기 위해 상품을 비활성화한다."""
    _update(conn, "skus", sku_id, {"active": 0})


def upsert_daily_sales(conn, sku_id: int, channel_id: int, sale_date: str,
                       qty: int, revenue: float = 0.0) -> None:
    """상품·채널·판매일 단위로 판매 수량과 매출액을 등록하거나 덮어쓴다."""
    conn.execute(
        """INSERT INTO daily_sales (sku_id, channel_id, sale_date, qty, revenue)
           VALUES (?, ?, ?, ?, ?)
           ON CONFLICT(sku_id, channel_id, sale_date) DO UPDATE SET
             qty = excluded.qty, revenue = excluded.revenue""",
        (sku_id, channel_id, sale_date, qty, revenue),
    )


def get_sales_series(conn, sku_id: int, days: int = 90,
                     end_date: str | None = None) -> list[dict]:
    """전체 채널 판매량을 합산하고 판매 기록이 없는 날짜를 0으로 채운다."""
    if days <= 0:
        return []
    end = end_date or today_kst()
    start = add_days(end, 1 - days)
    return _all(
        conn,
        """WITH RECURSIVE calendar(sale_date) AS (
               SELECT ?
               UNION ALL
               SELECT date(sale_date, '+1 day') FROM calendar WHERE sale_date < ?
           ),
           sales AS (
               SELECT sale_date, SUM(qty) AS qty
               FROM daily_sales
               WHERE sku_id = ? AND sale_date BETWEEN ? AND ?
               GROUP BY sale_date
           )
           SELECT c.sale_date, COALESCE(s.qty, 0) AS qty
           FROM calendar AS c
           LEFT JOIN sales AS s ON s.sale_date = c.sale_date
           ORDER BY c.sale_date ASC""",
        (start, end, sku_id, start, end),
    )


def upsert_inventory_snapshot(conn, sku_id: int, warehouse_id: int,
                              snapshot_date: str, on_hand: int,
                              on_order: int = 0, allocated: int = 0) -> None:
    """상품·창고·기준일 단위로 재고 스냅샷을 등록하거나 덮어쓴다."""
    conn.execute(
        """INSERT INTO inventory_snapshots
             (sku_id, warehouse_id, snapshot_date, on_hand, on_order, allocated)
           VALUES (?, ?, ?, ?, ?, ?)
           ON CONFLICT(sku_id, warehouse_id, snapshot_date) DO UPDATE SET
             on_hand = excluded.on_hand,
             on_order = excluded.on_order,
             allocated = excluded.allocated""",
        (sku_id, warehouse_id, snapshot_date, on_hand, on_order, allocated),
    )


def get_latest_inventory(conn, sku_id: int) -> list[dict]:
    """각 창고의 최신 재고 스냅샷을 창고 식별자 순으로 반환한다."""
    return _all(
        conn,
        f"""WITH latest AS ({_LATEST_INVENTORY})
            SELECT i.warehouse_id, w.name AS warehouse_name, i.snapshot_date,
                   i.on_hand, i.on_order, i.allocated
            FROM latest AS i
            JOIN warehouses AS w ON w.id = i.warehouse_id
            WHERE i.sku_id = ?
            ORDER BY i.warehouse_id""",
        (sku_id,),
    )


def get_inventory_totals(conn, sku_id: int) -> dict:
    """창고별 최신 현재고·입고예정 합계와 가장 최근 기준일을 반환한다."""
    return _one(
        conn,
        f"""WITH latest AS ({_LATEST_INVENTORY})
            SELECT COALESCE(SUM(on_hand), 0) AS on_hand,
                   COALESCE(SUM(on_order), 0) AS on_order,
                   COALESCE(MAX(snapshot_date), '') AS snapshot_date
            FROM latest WHERE sku_id = ?""",
        (sku_id,),
    )


def replace_alerts(conn, alerts: list[dict]) -> int:
    """기존 경보 전체를 새 분석 결과로 원자적으로 교체한다."""
    with _atomic(conn):
        conn.execute("DELETE FROM alerts")
        created_at = now_kst()
        conn.executemany(
            """INSERT INTO alerts
                 (sku_id, alert_type, severity, message, value, threshold,
                  acknowledged, created_at)
               VALUES (?, ?, ?, ?, ?, ?, 0, ?)""",
            (
                (
                    alert.get("sku_id"),
                    alert.get("alert_type", "LOW_STOCK"),
                    alert.get("severity", "LOW"),
                    alert.get("message", ""),
                    alert.get("value", 0.0),
                    alert.get("threshold", 0.0),
                    created_at,
                )
                for alert in alerts
            ),
        )
        return len(alerts)


def list_alerts(conn, severity: str | None = None,
                acknowledged: int | None = None) -> list[dict]:
    """경보를 확인 여부·심각도·최신 등록 순으로 정렬해 조회한다."""
    conditions = []
    args = []
    if severity is not None:
        conditions.append("a.severity = ?")
        args.append(severity)
    if acknowledged is not None:
        conditions.append("a.acknowledged = ?")
        args.append(acknowledged)
    where = " WHERE " + " AND ".join(conditions) if conditions else ""
    order = """
        ORDER BY a.acknowledged ASC,
            CASE a.severity
                WHEN 'CRITICAL' THEN 0
                WHEN 'HIGH' THEN 1
                WHEN 'MEDIUM' THEN 2
                WHEN 'OVERSTOCK' THEN 3
                WHEN 'LOW' THEN 4
                ELSE 5
            END ASC,
            a.id DESC
    """
    return _all(conn, _ALERT_SELECT + where + order, tuple(args))


def ack_alert(conn, alert_id: int, acknowledged: int = 1) -> dict:
    """경보 확인 상태를 변경하고 상품 정보를 포함한 경보를 반환한다."""
    _update(conn, "alerts", alert_id, {"acknowledged": int(bool(acknowledged))})
    return _one(conn, _ALERT_SELECT + " WHERE a.id = ?", (alert_id,))


def next_po_number(conn, order_date: str) -> str:
    """동일 발주일의 최대 숫자 순번에 1을 더해 발주번호를 생성한다."""
    prefix = f"PO-{date.fromisoformat(order_date).strftime('%Y%m%d')}-"
    # 문자열 정렬 대신 숫자 최댓값을 사용해 999건 초과 시에도 순서를 유지한다.
    row = conn.execute(
        """SELECT COALESCE(MAX(CAST(suffix AS INTEGER)), 0) AS last_number
           FROM (
               SELECT substr(po_number, ?) AS suffix
               FROM purchase_orders WHERE po_number LIKE ?
           )
           WHERE suffix <> '' AND suffix NOT GLOB '*[^0-9]*'""",
        (len(prefix) + 1, prefix + "%"),
    ).fetchone()
    return f"{prefix}{row['last_number'] + 1:03d}"


def create_purchase_order(conn, supplier_id: int, items: list[dict],
                          order_date: str | None = None,
                          expected_date: str | None = None,
                          note: str = "") -> dict:
    """품목을 검증한 뒤 발주서 초안과 상세 품목을 하나의 트랜잭션으로 생성한다."""
    if not items:
        raise ValueError("invalid_items")
    order_date = order_date or today_kst()
    with _atomic(conn):
        if get_supplier(conn, supplier_id) is None:
            raise ValueError("invalid_reference")
        lines = []
        total_qty = 0
        total_cost = 0.0

        # 모든 품목의 수량과 상품 참조를 확인한 뒤 발주서 본문을 삽입한다.
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("invalid_items")
            raw_qty = item.get("qty")
            try:
                qty = int(raw_qty)
            except (TypeError, ValueError, OverflowError):
                raise ValueError("invalid_items") from None
            if qty <= 0 or isinstance(raw_qty, bool) or (
                isinstance(raw_qty, float) and not raw_qty.is_integer()
            ):
                raise ValueError("invalid_items")
            sku_id = item.get("sku_id")
            sku = _one(conn, "SELECT id, unit_cost FROM skus WHERE id = ?", (sku_id,))
            if sku is None:
                raise ValueError("invalid_sku")
            cost = item.get("unit_cost")
            unit_cost = float(sku["unit_cost"] if cost is None else cost)
            line_total = qty * unit_cost
            total_qty += qty
            total_cost += line_total
            lines.append((
                sku["id"], qty, unit_cost, line_total,
                item.get("reason") or "", item.get("stockout_days"),
            ))

        # 写入 잠금을 확보한 상태에서 번호를 발급해 동시 생성 충돌을 방지한다.
        po_id = _insert(conn, "purchase_orders", {
            "po_number": next_po_number(conn, order_date),
            "supplier_id": supplier_id, "status": "draft",
            "order_date": order_date, "expected_date": expected_date or "",
            "total_qty": total_qty, "total_cost": total_cost,
            "note": note or "", "created_at": now_kst(),
        })
        conn.executemany(
            """INSERT INTO purchase_order_items
                 (po_id, sku_id, qty, unit_cost, line_total, reason, stockout_days)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            ((po_id, *line) for line in lines),
        )
        return get_purchase_order(conn, po_id)


def list_purchase_orders(conn) -> list[dict]:
    """공급사명과 품목 수를 포함한 발주서 목록을 최신 등록 순으로 반환한다."""
    return _all(conn, _PO_SELECT + " ORDER BY p.id DESC")


def get_purchase_order(conn, po_id: int) -> dict | None:
    """발주서 본문에 공급사 전체 정보와 상품별 상세 품목을 결합한다."""
    po = _one(conn, _PO_SELECT + " WHERE p.id = ?", (po_id,))
    if po is None:
        return None
    po["supplier"] = get_supplier(conn, po["supplier_id"])
    po["items"] = _all(
        conn,
        """SELECT i.id, i.sku_id, s.sku_code, s.name AS sku_name,
                  i.qty, i.unit_cost, i.line_total, i.reason, i.stockout_days
           FROM purchase_order_items AS i
           JOIN skus AS s ON s.id = i.sku_id
           WHERE i.po_id = ?
           ORDER BY i.id ASC""",
        (po_id,),
    )
    return po


def update_purchase_order_status(conn, po_id: int, new_status: str) -> dict:
    """발주 상태 전이 규칙을 검증하고 허용된 상태로만 변경한다."""
    with _atomic(conn):
        po = _one(conn, "SELECT status FROM purchase_orders WHERE id = ?", (po_id,))
        if po is None:
            raise KeyError(po_id)
        if new_status not in _PO_TRANSITIONS.get(po["status"], ()):
            raise ValueError("invalid_transition")
        conn.execute("UPDATE purchase_orders SET status = ? WHERE id = ?",
                     (new_status, po_id))
        return get_purchase_order(conn, po_id)


def delete_purchase_order(conn, po_id: int) -> None:
    """초안 상태의 발주서만 삭제하며 상세 품목은 외래 키로 연쇄 삭제한다."""
    with _atomic(conn):
        po = _one(conn, "SELECT status FROM purchase_orders WHERE id = ?", (po_id,))
        if po is None:
            raise KeyError(po_id)
        if po["status"] != "draft":
            raise ValueError("not_draft")
        conn.execute("DELETE FROM purchase_orders WHERE id = ?", (po_id,))
