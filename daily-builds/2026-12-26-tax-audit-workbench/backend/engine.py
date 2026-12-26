"""Orchestration layer: ingest → classify → reconcile → audit → checklist."""
from __future__ import annotations

import json
from collections import Counter, defaultdict

from . import audit, classifier, compliance, db, parsers, sample_data
from .db import REVIEW_STATUSES, CHECKLIST_STATUSES, new_id, now_iso


# ---------------------------------------------------------------------------
# Reads
# ---------------------------------------------------------------------------
def list_transactions(conn, workspace_id: str, source: str = "", account: str = "",
                      status: str = "", severity: str = "", q: str = "") -> list[dict]:
    sql = "SELECT * FROM transactions WHERE workspace_id=?"
    params: list = [workspace_id]
    if source:
        sql += " AND source=?"
        params.append(source)
    if account:
        sql += " AND account_code=?"
        params.append(account)
    if status:
        sql += " AND review_status=?"
        params.append(status)
    if q:
        sql += " AND (merchant LIKE ? OR memo LIKE ? OR approval_no LIKE ? OR evidence_no LIKE ?)"
        like = f"%{q}%"
        params.extend([like, like, like, like])
    sql += " ORDER BY txn_date ASC, txn_time ASC, source ASC, merchant ASC"
    txns = [db.row_to_txn(r) for r in conn.execute(sql, params).fetchall()]
    if severity:
        ids = set()
        for f in list_findings(conn, workspace_id, severity=severity):
            ids.update(f["transaction_ids"])
        txns = [t for t in txns if t["id"] in ids]
    return txns


def list_findings(conn, workspace_id: str, severity: str = "", status: str = "") -> list[dict]:
    sql = "SELECT * FROM findings WHERE workspace_id=?"
    params: list = [workspace_id]
    if severity:
        sql += " AND severity=?"
        params.append(severity)
    if status:
        sql += " AND status=?"
        params.append(status)
    sql += " ORDER BY CASE severity WHEN 'HIGH' THEN 0 WHEN 'MEDIUM' THEN 1 ELSE 2 END, code, id"
    out = []
    for r in conn.execute(sql, params).fetchall():
        d = dict(r)
        d["transaction_ids"] = json.loads(d.get("transaction_ids") or "[]")
        out.append(d)
    return out


def list_reconciliations(conn, workspace_id: str) -> list[dict]:
    order = {"MATCHED": 9, "CARD_ONLY": 8, "CARD_SETTLEMENT_DIFF": 0, "AMT_DIFF": 1, "DATE_DIFF": 2,
             "UNPAID": 3, "NO_PROOF": 4, "REVIEW": 5}
    rows = [dict(r) for r in conn.execute("SELECT * FROM reconciliations WHERE workspace_id=?", (workspace_id,)).fetchall()]
    rows.sort(key=lambda r: (order.get(r["status"], 6), r["match_type"], r["id"]))
    return rows


def list_checklist(conn, workspace_id: str) -> list[dict]:
    rows = conn.execute("SELECT * FROM checklist WHERE workspace_id=? ORDER BY sort_order ASC, code ASC", (workspace_id,)).fetchall()
    return [dict(r) for r in rows]


def get_audit_log(conn, workspace_id: str, limit: int = 200) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM audit_log WHERE workspace_id=? ORDER BY id DESC LIMIT ?", (workspace_id, limit)
    ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Ingest
# ---------------------------------------------------------------------------
def store_transactions(conn, workspace_id: str, parsed_txns: list[dict], source: str, filename: str) -> tuple[int, int]:
    existing = {r["id"] for r in conn.execute("SELECT id FROM transactions WHERE workspace_id=?", (workspace_id,)).fetchall()}
    inserted = 0
    duplicates = 0
    ts = now_iso()
    for t in parsed_txns:
        if t["id"] in existing:
            duplicates += 1
            continue
        conn.execute(
            """INSERT INTO transactions
               (id, workspace_id, source, direction, txn_date, txn_time, merchant, merchant_key, biz_no,
                amount, given_supply, given_vat, supply_amount, vat_amount, card_no, approval_no,
                evidence_no, evidence_type, memo, account_code, account_name, vat_treatment, confidence,
                class_reason, journal, review_status, review_memo, raw, file_name, file_hash, row_no, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (
                t["id"], workspace_id, source, t.get("direction", "out"), t["txn_date"], t.get("txn_time", ""),
                t.get("merchant", ""), t.get("merchant_key", ""), t.get("biz_no", ""), int(t.get("amount") or 0),
                t.get("supply_amount"), t.get("vat_amount"), t.get("supply_amount"), t.get("vat_amount"),
                t.get("card_no", ""), t.get("approval_no", ""), t.get("evidence_no", ""), t.get("evidence_type", ""),
                t.get("memo", ""), None, "", "NONE", 0.0, "", "[]", "미검토", "",
                json.dumps(t.get("raw", {}), ensure_ascii=False), t.get("file_name", filename),
                t.get("file_hash", ""), int(t.get("row_no") or 0), ts,
            ),
        )
        existing.add(t["id"])
        inserted += 1
    return inserted, duplicates


def _refresh_period(conn, workspace_id: str) -> None:
    row = conn.execute(
        "SELECT MIN(txn_date) AS mn, MAX(txn_date) AS mx FROM transactions WHERE workspace_id=?",
        (workspace_id,),
    ).fetchone()
    if row and row["mn"]:
        conn.execute("UPDATE workspaces SET period_start=?, period_end=? WHERE id=?", (row["mn"], row["mx"], workspace_id))


def ingest_parsed(conn, workspace_id: str, parsed: dict, source: str, filename: str) -> dict:
    inserted, duplicates = store_transactions(conn, workspace_id, parsed["transactions"], source, filename)
    report = parsed["report"]
    db.log_action(
        conn, workspace_id, "ingest",
        f"{parsers.SOURCE_LABELS.get(source, source)} / {filename}: 인식 {report['parsed']}건, 신규 {inserted}건, 중복 {duplicates}건, 건너뜀 {report['skipped']}건",
        actor="user",
    )
    _refresh_period(conn, workspace_id)
    conn.commit()
    reclassify_workspace(conn, workspace_id)
    reconcile_and_audit(conn, workspace_id)
    return {"inserted": inserted, "duplicates": duplicates, "report": report}


def ingest_bytes(conn, workspace_id: str, source: str, filename: str, raw: bytes) -> dict:
    parsed = parsers.parse_bytes(raw, source, filename)
    return ingest_parsed(conn, workspace_id, parsed, source, filename)


def load_demo(conn) -> dict:
    """Create (or reuse) the virtual sample workspace."""
    existing = conn.execute(
        "SELECT id FROM workspaces WHERE is_demo=1 ORDER BY created_at DESC LIMIT 1"
    ).fetchone()
    if existing:
        ws_id = existing["id"]
        count = conn.execute("SELECT COUNT(*) AS c FROM transactions WHERE workspace_id=?", (ws_id,)).fetchone()["c"]
        if count > 0:
            return {"workspace_id": ws_id, "created": False}
    ws_id = db.create_workspace(
        conn, sample_data.SAMPLE_WORKSPACE_NAME,
        sample_data.SAMPLE_PERIOD[0], sample_data.SAMPLE_PERIOD[1], is_demo=True,
    )
    for source, filename, raw in sample_data.sample_payload():
        parsed = parsers.parse_bytes(raw, source, filename)
        ingest_parsed(conn, ws_id, parsed, source, filename)
    db.log_action(conn, ws_id, "demo.load", "가상 샘플 데이터 3종 로드 완료", actor="user")
    conn.commit()
    return {"workspace_id": ws_id, "created": True}


# ---------------------------------------------------------------------------
# Classification / audit pipeline
# ---------------------------------------------------------------------------
def reclassify_workspace(conn, workspace_id: str) -> int:
    rules = db.list_rules(conn, include_inactive=False)
    overrides = {
        r["merchant_key"]: r["account_code"]
        for r in conn.execute("SELECT merchant_key, account_code FROM overrides WHERE workspace_id=?", (workspace_id,)).fetchall()
    }
    rows = conn.execute("SELECT * FROM transactions WHERE workspace_id=?", (workspace_id,)).fetchall()
    updated = 0
    for row in rows:
        t = dict(row)
        t["supply_amount"] = row["given_supply"]
        t["vat_amount"] = row["given_vat"]
        override_code = overrides.get(t.get("merchant_key", ""))
        result = classifier.apply_classification(t, rules, override_code)
        conn.execute(
            """UPDATE transactions SET account_code=?, account_name=?, vat_treatment=?, confidence=?,
               class_reason=?, journal=?, supply_amount=?, vat_amount=? WHERE workspace_id=? AND id=?""",
            (
                result.get("account_code"), result.get("account_name", ""), result.get("vat_treatment", "NONE"),
                float(result.get("confidence", 0)), result.get("class_reason", ""),
                json.dumps(result.get("journal", []), ensure_ascii=False),
                result.get("supply_amount"), result.get("vat_amount"),
                workspace_id, t["id"],
            ),
        )
        updated += 1
    conn.commit()
    return updated


def reconcile_and_audit(conn, workspace_id: str) -> dict:
    txns = [db.row_to_txn(r) for r in conn.execute(
        "SELECT * FROM transactions WHERE workspace_id=? ORDER BY txn_date, txn_time", (workspace_id,)
    ).fetchall()]
    recons = audit.run_reconciliation(txns)
    findings = audit.detect_findings(txns, recons)

    # Preserve reviewer state by stable IDs.
    prev_findings = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM findings WHERE workspace_id=?", (workspace_id,)).fetchall()}
    conn.execute("DELETE FROM findings WHERE workspace_id=?", (workspace_id,))
    ts = now_iso()
    for f in findings:
        prev = prev_findings.get(f["id"])
        status = prev["status"] if prev else "미검토"
        memo = prev["memo"] if prev else ""
        created = prev["created_at"] if prev else ts
        conn.execute(
            """INSERT INTO findings (id, workspace_id, code, severity, title, reason, recommendation,
               risk_points, transaction_ids, status, memo, created_at, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (f["id"], workspace_id, f["code"], f["severity"], f["title"], f["reason"], f["recommendation"],
             f["risk_points"], json.dumps(f["transaction_ids"], ensure_ascii=False), status, memo, created, ts),
        )

    prev_recons = {r["id"]: dict(r) for r in conn.execute("SELECT * FROM reconciliations WHERE workspace_id=?", (workspace_id,)).fetchall()}
    conn.execute("DELETE FROM reconciliations WHERE workspace_id=?", (workspace_id,))
    for r in recons:
        created = prev_recons.get(r["id"], {}).get("created_at", ts)
        conn.execute(
            """INSERT INTO reconciliations (id, workspace_id, match_type, status, card_txn_id, bank_txn_id,
               invoice_txn_id, detail, amount_diff, date_diff, score, created_at)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
            (r["id"], workspace_id, r["match_type"], r["status"], r.get("card_txn_id"), r.get("bank_txn_id"),
             r.get("invoice_txn_id"), r.get("detail", ""), int(r.get("amount_diff") or 0),
             int(r.get("date_diff") or 0), int(r.get("score") or 0), created),
        )

    # Invoice rows that are matched to a card/bank payment are evidence only —
    # the payment row already carries the journal, so avoid double counting.
    linked_invoice_ids = {
        r["invoice_txn_id"] for r in recons
        if r.get("invoice_txn_id") and r["status"] in ("MATCHED", "AMT_DIFF", "DATE_DIFF", "REVIEW")
    }
    for inv_id in linked_invoice_ids:
        conn.execute(
            "UPDATE transactions SET journal='[]', "
            "class_reason = CASE WHEN class_reason LIKE '%결제 대조 완료%' THEN class_reason "
            "ELSE class_reason || ' · 결제 대조 완료(증빙)' END "
            "WHERE workspace_id=? AND id=?",
            (workspace_id, inv_id),
        )

    # Checklist — preserve status/memo per code.
    prev_checklist = {r["code"]: dict(r) for r in conn.execute("SELECT * FROM checklist WHERE workspace_id=?", (workspace_id,)).fetchall()}
    items = compliance.build_checklist(txns, [{**f, "status": prev_findings.get(f["id"], {}).get("status", "미검토")} for f in findings], recons)
    conn.execute("DELETE FROM checklist WHERE workspace_id=?", (workspace_id,))
    for item in items:
        prev = prev_checklist.get(item["code"], {})
        conn.execute(
            """INSERT INTO checklist (id, workspace_id, code, category, title, detail, status, memo, sort_order, updated_at)
               VALUES (?,?,?,?,?,?,?,?,?,?)""",
            (f"CK-{workspace_id}-{item['code']}", workspace_id, item["code"], item["category"], item["title"],
             item["detail"], prev.get("status", "대기"), prev.get("memo", ""), item["sort_order"], ts),
        )
    conn.commit()
    return {"findings": len(findings), "reconciliations": len(recons)}


def reclassify_all(conn) -> None:
    ws_ids = [r["id"] for r in conn.execute("SELECT id FROM workspaces").fetchall()]
    for ws_id in ws_ids:
        reclassify_workspace(conn, ws_id)
        reconcile_and_audit(conn, ws_id)


# ---------------------------------------------------------------------------
# Reviewer actions
# ---------------------------------------------------------------------------
def update_transaction(conn, workspace_id: str, txn_id: str, payload: dict) -> dict:
    row = conn.execute("SELECT * FROM transactions WHERE workspace_id=? AND id=?", (workspace_id, txn_id)).fetchone()
    if not row:
        raise KeyError("거래를 찾을 수 없습니다.")
    t = db.row_to_txn(row)
    review_status = payload.get("review_status")
    review_memo = payload.get("review_memo")
    account_code = payload.get("account_code")
    learn_rule = bool(payload.get("learn_rule"))
    changed = []

    if review_status is not None:
        if review_status not in REVIEW_STATUSES:
            raise ValueError(f"허용되지 않는 검토 상태: {review_status}")
        conn.execute("UPDATE transactions SET review_status=? WHERE workspace_id=? AND id=?",
                     (review_status, workspace_id, txn_id))
        changed.append(f"상태={review_status}")
    if review_memo is not None:
        conn.execute("UPDATE transactions SET review_memo=? WHERE workspace_id=? AND id=?",
                     (str(review_memo)[:500], workspace_id, txn_id))
        changed.append("메모 갱신")

    need_reclassify = False
    if account_code:
        if account_code not in classifier.ACCOUNTS:
            raise ValueError(f"존재하지 않는 계정코드: {account_code}")
        meta = classifier.ACCOUNTS[account_code]
        conn.execute(
            """INSERT INTO overrides (id, workspace_id, merchant_key, account_code, account_name, created_at)
               VALUES (?,?,?,?,?,?)
               ON CONFLICT(workspace_id, merchant_key) DO UPDATE SET
                 account_code=excluded.account_code, account_name=excluded.account_name, created_at=excluded.created_at""",
            (new_id("OV-"), workspace_id, t["merchant_key"], account_code, meta["name"], now_iso()),
        )
        changed.append(f"계정과목 지정={account_code} {meta['name']}")
        need_reclassify = True
        if learn_rule:
            rule_id = new_id("U-")
            conn.execute(
                """INSERT INTO rules (id, account_code, account_name, keywords, excludes, priority,
                   vat_deductible, source, active, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (rule_id, account_code, meta["name"],
                 json.dumps([t["merchant"]], ensure_ascii=False), "[]", 100, None, "user", 1, now_iso()),
            )
            changed.append(f"학습 규칙 추가({rule_id})")
    if changed:
        db.log_action(conn, workspace_id, "transaction.review", f"{txn_id} {t['merchant']}: " + "; ".join(changed), actor="user")
        conn.commit()
    if need_reclassify:
        reclassify_workspace(conn, workspace_id)
        reconcile_and_audit(conn, workspace_id)
    row = conn.execute("SELECT * FROM transactions WHERE workspace_id=? AND id=?", (workspace_id, txn_id)).fetchone()
    return db.row_to_txn(row)


def update_finding(conn, workspace_id: str, finding_id: str, payload: dict) -> dict:
    row = conn.execute("SELECT * FROM findings WHERE workspace_id=? AND id=?", (workspace_id, finding_id)).fetchone()
    if not row:
        raise KeyError("이슈를 찾을 수 없습니다.")
    status = payload.get("status", row["status"])
    memo = payload.get("memo", row["memo"])
    if status not in REVIEW_STATUSES:
        raise ValueError(f"허용되지 않는 검토 상태: {status}")
    conn.execute(
        "UPDATE findings SET status=?, memo=?, updated_at=? WHERE workspace_id=? AND id=?",
        (status, str(memo)[:500], now_iso(), workspace_id, finding_id),
    )
    db.log_action(conn, workspace_id, "finding.review", f"{finding_id} {row['code']}: 상태={status}", actor="user")
    conn.commit()
    # Keep checklist C10 detail in sync with HIGH review progress.
    _sync_checklist_completion_text(conn, workspace_id)
    out = dict(conn.execute("SELECT * FROM findings WHERE workspace_id=? AND id=?", (workspace_id, finding_id)).fetchone())
    out["transaction_ids"] = json.loads(out.get("transaction_ids") or "[]")
    return out


def _sync_checklist_completion_text(conn, workspace_id: str) -> None:
    findings = list_findings(conn, workspace_id)
    high = [f for f in findings if f["severity"] == "HIGH"]
    done = [f for f in high if f["status"] == "확인완료"]
    conn.execute(
        "UPDATE checklist SET detail=?, updated_at=? WHERE workspace_id=? AND code='C10'",
        (f"HIGH 이슈 {len(high)}건 중 확인완료 {len(done)}건 / 미처리 {len(high) - len(done)}건.", now_iso(), workspace_id),
    )
    conn.commit()


def update_checklist_item(conn, workspace_id: str, code: str, payload: dict) -> dict:
    row = conn.execute("SELECT * FROM checklist WHERE workspace_id=? AND code=?", (workspace_id, code)).fetchone()
    if not row:
        raise KeyError("체크리스트 항목을 찾을 수 없습니다.")
    status = payload.get("status", row["status"])
    memo = payload.get("memo", row["memo"])
    if status not in CHECKLIST_STATUSES:
        raise ValueError(f"허용되지 않는 상태: {status}")
    conn.execute(
        "UPDATE checklist SET status=?, memo=?, updated_at=? WHERE workspace_id=? AND code=?",
        (status, str(memo)[:500], now_iso(), workspace_id, code),
    )
    db.log_action(conn, workspace_id, "checklist.update", f"{code}: 상태={status}", actor="user")
    conn.commit()
    return dict(conn.execute("SELECT * FROM checklist WHERE workspace_id=? AND code=?", (workspace_id, code)).fetchone())


# ---------------------------------------------------------------------------
# Rules CRUD
# ---------------------------------------------------------------------------
def _parse_keywords(value) -> list[str]:
    if isinstance(value, str):
        items = [x.strip() for x in value.replace("\n", ",").split(",")]
    elif isinstance(value, list):
        items = [str(x).strip() for x in value]
    else:
        items = []
    return [x for x in dict.fromkeys(items) if x][:60]


def add_rule(conn, payload: dict) -> dict:
    code = str(payload.get("account_code", "")).strip()
    if code not in classifier.ACCOUNTS:
        raise ValueError("유효한 계정코드를 선택하세요.")
    keywords = _parse_keywords(payload.get("keywords", ""))
    if not keywords:
        raise ValueError("키워드를 1개 이상 입력하세요.")
    excludes = _parse_keywords(payload.get("excludes", ""))
    priority = int(payload.get("priority", 60) or 60)
    priority = max(0, min(200, priority))
    rule_id = new_id("U-")
    meta = classifier.ACCOUNTS[code]
    conn.execute(
        """INSERT INTO rules (id, account_code, account_name, keywords, excludes, priority, vat_deductible,
           source, active, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
        (rule_id, code, meta["name"], json.dumps(keywords, ensure_ascii=False),
         json.dumps(excludes, ensure_ascii=False), priority, None, "user", 1, now_iso()),
    )
    conn.commit()
    reclassify_all(conn)
    return get_rule(conn, rule_id)


def get_rule(conn, rule_id: str) -> dict:
    row = conn.execute("SELECT * FROM rules WHERE id=?", (rule_id,)).fetchone()
    if not row:
        raise KeyError("규칙을 찾을 수 없습니다.")
    d = dict(row)
    d["keywords"] = json.loads(d["keywords"] or "[]")
    d["excludes"] = json.loads(d["excludes"] or "[]")
    return d


def update_rule(conn, rule_id: str, payload: dict) -> dict:
    row = conn.execute("SELECT * FROM rules WHERE id=?", (rule_id,)).fetchone()
    if not row:
        raise KeyError("규칙을 찾을 수 없습니다.")
    code = payload.get("account_code", row["account_code"])
    if code not in classifier.ACCOUNTS:
        raise ValueError("유효한 계정코드를 선택하세요.")
    meta = classifier.ACCOUNTS[code]
    keywords = _parse_keywords(payload.get("keywords", json.loads(row["keywords"] or "[]")))
    excludes = _parse_keywords(payload.get("excludes", json.loads(row["excludes"] or "[]")))
    priority = int(payload.get("priority", row["priority"]) or 0)
    active = int(bool(payload.get("active", row["active"])))
    if not keywords:
        raise ValueError("키워드를 1개 이상 입력하세요.")
    conn.execute(
        "UPDATE rules SET account_code=?, account_name=?, keywords=?, excludes=?, priority=?, active=? WHERE id=?",
        (code, meta["name"], json.dumps(keywords, ensure_ascii=False), json.dumps(excludes, ensure_ascii=False),
         priority, active, rule_id),
    )
    conn.commit()
    reclassify_all(conn)
    return get_rule(conn, rule_id)


def delete_rule(conn, rule_id: str) -> None:
    row = conn.execute("SELECT * FROM rules WHERE id=?", (rule_id,)).fetchone()
    if not row:
        raise KeyError("규칙을 찾을 수 없습니다.")
    if row["source"] == "default":
        raise ValueError("기본 규칙은 삭제할 수 없습니다. 비활성화(active=false)를 사용하세요.")
    conn.execute("DELETE FROM rules WHERE id=?", (rule_id,))
    conn.commit()
    reclassify_all(conn)


def delete_override(conn, workspace_id: str, merchant_key: str) -> None:
    cur = conn.execute("DELETE FROM overrides WHERE workspace_id=? AND merchant_key=?", (workspace_id, merchant_key))
    if cur.rowcount == 0:
        raise KeyError("지정 규칙을 찾을 수 없습니다.")
    db.log_action(conn, workspace_id, "override.delete", f"merchant_key={merchant_key}", actor="user")
    conn.commit()
    reclassify_workspace(conn, workspace_id)
    reconcile_and_audit(conn, workspace_id)


# ---------------------------------------------------------------------------
# Summary / compliance
# ---------------------------------------------------------------------------
def get_summary(conn, workspace_id: str) -> dict:
    txns = [db.row_to_txn(r) for r in conn.execute("SELECT * FROM transactions WHERE workspace_id=?", (workspace_id,)).fetchall()]
    findings = list_findings(conn, workspace_id)
    recons = list_reconciliations(conn, workspace_id)

    cards = [t for t in txns if t["source"] == "card"]
    banks = [t for t in txns if t["source"] == "bank"]
    invoices = [t for t in txns if t["source"] == "invoice"]
    card_out = [t for t in cards if t["direction"] == "out" and t["amount"] > 0]
    bank_out = [t for t in banks if t["direction"] == "out" and t["amount"] > 0]
    bank_in = [t for t in banks if t["direction"] == "in"]
    inv_out = [t for t in invoices if t["direction"] == "out" and t["amount"] > 0]

    card_total = sum(t["amount"] for t in card_out)
    bank_out_total = sum(t["amount"] for t in bank_out)
    bank_in_total = sum(t["amount"] for t in bank_in)
    invoice_total = sum(t["amount"] for t in inv_out)

    severity_counts = Counter(f["severity"] for f in findings)
    status_counts = Counter(f["status"] for f in findings)

    # Account breakdown — expense accounts from card + bank outflows (avoid double count with invoices)
    acc_map: dict[str, dict] = {}
    for t in card_out + bank_out:
        code = t.get("account_code")
        if not code or code not in classifier.ACCOUNTS:
            continue
        if classifier.ACCOUNTS[code]["category"] != "expense":
            continue
        entry = acc_map.setdefault(code, {"account_code": code, "account_name": classifier.ACCOUNTS[code]["name"], "count": 0, "amount": 0})
        entry["count"] += 1
        entry["amount"] += t["amount"]
    account_breakdown = sorted(acc_map.values(), key=lambda x: -x["amount"])

    vendor_map: dict[str, dict] = {}
    for t in card_out + bank_out:
        if t.get("account_code") in ("253", "254", "101"):
            continue
        v = vendor_map.setdefault(t.get("merchant_key") or t["merchant"], {"merchant": t["merchant"], "count": 0, "amount": 0})
        v["count"] += 1
        v["amount"] += t["amount"]
    top_vendors = sorted(vendor_map.values(), key=lambda x: -x["amount"])[:8]

    recon_counts = Counter(r["status"] for r in recons)
    issue_statuses = {"AMT_DIFF", "DATE_DIFF", "UNPAID", "NO_PROOF", "CARD_SETTLEMENT_DIFF"}
    unclassified = [t for t in card_out + bank_out if t.get("account_code") == classifier.UNCLASSIFIED_CODE]
    unpaid_ids = {r["invoice_txn_id"] for r in recons if r["status"] == "UNPAID" and r.get("invoice_txn_id")}

    return {
        "workspace_id": workspace_id,
        "txn_count": len(txns),
        "card_count": len(cards),
        "bank_count": len(banks),
        "invoice_count": len(invoices),
        "card_total": card_total,
        "bank_out_total": bank_out_total,
        "bank_in_total": bank_in_total,
        "invoice_total": invoice_total,
        "expense_total": card_total + bank_out_total,
        "finding_count": len(findings),
        "severity_counts": {k: severity_counts.get(k, 0) for k in ("HIGH", "MEDIUM", "LOW")},
        "finding_status_counts": {k: status_counts.get(k, 0) for k in REVIEW_STATUSES},
        "risk_index": audit.risk_index(findings),
        "recon_counts": dict(recon_counts),
        "recon_issue_count": sum(v for k, v in recon_counts.items() if k in issue_statuses),
        "account_breakdown": account_breakdown,
        "top_vendors": top_vendors,
        "unclassified_count": len(unclassified),
        "compliance": compliance.compliance_summary(txns, unpaid_ids),
        "disclaimer": compliance.DISCLAIMER,
    }


def get_compliance(conn, workspace_id: str) -> dict:
    txns = [db.row_to_txn(r) for r in conn.execute(
        "SELECT * FROM transactions WHERE workspace_id=? ORDER BY txn_date, txn_time", (workspace_id,)
    ).fetchall()]
    recons = list_reconciliations(conn, workspace_id)
    unpaid_ids = {r["invoice_txn_id"] for r in recons if r["status"] == "UNPAID" and r.get("invoice_txn_id")}
    return {
        "vat_candidates": compliance.vat_candidates(txns, unpaid_ids),
        "withholding_candidates": compliance.withholding_candidates(txns),
        "checklist": list_checklist(conn, workspace_id),
        "summary": compliance.compliance_summary(txns, unpaid_ids),
        "disclaimer": compliance.DISCLAIMER,
    }


def get_report_data(conn, workspace_id: str) -> dict:
    workspace = db.get_workspace(conn, workspace_id)
    txns = list_transactions(conn, workspace_id)
    findings = list_findings(conn, workspace_id)
    recons = list_reconciliations(conn, workspace_id)
    checklist = list_checklist(conn, workspace_id)
    comp = compliance
    return {
        "workspace": workspace,
        "summary": get_summary(conn, workspace_id),
        "txns": txns,
        "findings": findings,
        "reconciliations": recons,
        "checklist": checklist,
        "vat": comp.vat_candidates(txns),
        "withholding": comp.withholding_candidates(txns),
    }
