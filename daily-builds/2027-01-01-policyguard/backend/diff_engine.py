from __future__ import annotations

# 개정안 diff 계산과 상태 전이를 담당하는 모듈

import difflib
import json
import re

try:
    from . import db, parser
except ImportError:
    import db, parser


TRANSITIONS = {
    "draft": ["proposed"],
    "proposed": ["approved", "rejected"],
    "approved": ["applied", "rejected"],
    "rejected": ["draft"],
    "applied": [],
}

STATUS_LABELS = {
    "draft": "초안",
    "proposed": "제안됨",
    "approved": "승인됨",
    "rejected": "반려됨",
    "applied": "적용됨",
}

_EDITABLE_FIELDS = (
    "title", "target_section", "rationale",
    "original_text", "proposed_text", "severity",
)


def unified_diff(old: str, new: str, context: int = 2,
                 fromfile: str = "원문", tofile: str = "개정안") -> str:
    # 줄 단위 unified diff를 생성한다.
    old = str(old or "")
    new = str(new or "")
    if old == new:
        return ""
    lines = difflib.unified_diff(
        old.splitlines(),
        new.splitlines(),
        fromfile=fromfile,
        tofile=tofile,
        n=context,
        lineterm="",
    )
    return "\n".join(lines)


def _tokens(text: str) -> list[str]:
    if not text:
        return []
    return [token for token in re.split(r"(\s+)", text) if token != ""]


def word_diff(old: str, new: str) -> list[dict]:
    # 공백 구분자를 보존하면서 단어 단위 차이를 계산한다.
    old_tokens = _tokens(str(old or ""))
    new_tokens = _tokens(str(new or ""))
    matcher = difflib.SequenceMatcher(None, old_tokens, new_tokens)
    result: list[dict] = []
    for op, i1, i2, j1, j2 in matcher.get_opcodes():
        item = {
            "op": op,
            "old": "".join(old_tokens[i1:i2]),
            "new": "".join(new_tokens[j1:j2]),
        }
        if result and result[-1]["op"] == op:
            result[-1]["old"] += item["old"]
            result[-1]["new"] += item["new"]
        else:
            result.append(item)
    return result


def diff_stats(old: str, new: str) -> dict:
    # 줄·글자 증감과 유사도를 계산한다.
    old = str(old or "")
    new = str(new or "")
    unified = unified_diff(old, new)
    added_lines = 0
    removed_lines = 0
    for line in unified.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            added_lines += 1
        elif line.startswith("-") and not line.startswith("---"):
            removed_lines += 1
    ops = word_diff(old, new)
    added_chars = sum(
        len(item["new"]) for item in ops if item["op"] in ("insert", "replace")
    )
    removed_chars = sum(
        len(item["old"]) for item in ops if item["op"] in ("delete", "replace")
    )
    if old == "" and new == "":
        similarity = 100.0
    else:
        similarity = round(
            difflib.SequenceMatcher(None, old, new).ratio() * 100, 1
        )
    return {
        "added_lines": added_lines,
        "removed_lines": removed_lines,
        "added_chars": added_chars,
        "removed_chars": removed_chars,
        "similarity": similarity,
    }


def build_diff(old: str, new: str) -> dict:
    return {
        "unified": unified_diff(old, new),
        "ops": word_diff(old, new),
        "stats": diff_stats(old, new),
    }


def create_amendment(conn, data: dict) -> dict:
    # 필수값과 참조 대상을 확인한 뒤 초안 개정안을 생성한다.
    data = dict(data or {})
    for key in ("document_id", "title", "original_text", "proposed_text"):
        if data.get(key) is None or (key == "title" and not str(data.get(key)).strip()):
            raise ValueError(f"{key}가 필요합니다.")
    document = db.get_document(conn, data["document_id"])
    if document is None:
        raise ValueError("문서를 찾을 수 없습니다.")
    clause_id = data.get("clause_id")
    if clause_id is not None and db.get_clause(conn, clause_id) is None:
        raise ValueError("조항을 찾을 수 없습니다.")
    if data.get("status") not in (None, "", "draft"):
        raise ValueError("개정안은 초안(draft) 상태로만 생성할 수 있습니다.")
    status = "draft"

    original_text = str(data.get("original_text") or "")
    proposed_text = str(data.get("proposed_text") or "")
    payload = {
        "document_id": data["document_id"],
        "clause_id": clause_id,
        "finding_id": data.get("finding_id"),
        "title": str(data.get("title") or ""),
        "target_section": str(data.get("target_section") or ""),
        "rationale": str(data.get("rationale") or ""),
        "original_text": original_text,
        "proposed_text": proposed_text,
        "diff_json": json.dumps(
            build_diff(original_text, proposed_text), ensure_ascii=False
        ),
        "severity": str(data.get("severity") or "MEDIUM"),
        "status": status,
    }
    # 계약 외 선택 필드가 있으면 DB 계층이 선별할 수 있도록 함께 전달한다.
    for key in ("amendment_code",):
        if data.get(key):
            payload[key] = data[key]

    amendment_id = db.create_amendment(conn, payload)
    actor = str(data.get("actor") or "local")
    db.add_amendment_event(
        conn, amendment_id, "", status, "개정안 생성", actor
    )
    db.audit(
        conn, "amendment.create", "amendment",
        amendment_id, payload["title"],
    )
    return get_amendment_detail(conn, amendment_id)


def update_amendment(conn, amendment_id: int, data: dict) -> dict:
    # 초안·제안 상태에서만 허용 필드를 수정한다.
    current = db.get_amendment(conn, amendment_id)
    if current is None:
        return None
    if current.get("status") not in ("draft", "proposed"):
        raise ValueError("편집할 수 없는 상태입니다.")
    data = dict(data or {})
    updates = {
        key: data[key] for key in _EDITABLE_FIELDS if key in data
    }
    if "original_text" in updates or "proposed_text" in updates:
        original_text = str(
            updates.get("original_text", current.get("original_text") or "")
        )
        proposed_text = str(
            updates.get("proposed_text", current.get("proposed_text") or "")
        )
        updates["original_text"] = original_text
        updates["proposed_text"] = proposed_text
        updates["diff_json"] = json.dumps(
            build_diff(original_text, proposed_text), ensure_ascii=False
        )
    if updates:
        db.update_amendment(conn, amendment_id, updates)
    db.audit(
        conn, "amendment.update", "amendment",
        amendment_id, str(updates.get("title") or current.get("title") or ""),
    )
    return get_amendment_detail(conn, amendment_id)


def get_amendment_detail(conn, amendment_id: int) -> dict | None:
    # 개정안에 문서 제목, diff, 이벤트 이력을 결합한다.
    amendment = db.get_amendment(conn, amendment_id)
    if amendment is None:
        return None
    detail = dict(amendment)
    document = None
    if detail.get("document_id") is not None:
        document = db.get_document(conn, detail["document_id"])
    detail["document_title"] = str(document.get("title") or "") if document else ""

    diff = None
    raw_diff = detail.get("diff_json")
    if raw_diff:
        try:
            parsed = json.loads(raw_diff) if isinstance(raw_diff, str) else raw_diff
            if isinstance(parsed, dict) and {"unified", "ops", "stats"} <= set(parsed):
                diff = parsed
        except (TypeError, ValueError, json.JSONDecodeError):
            diff = None
    if diff is None:
        diff = build_diff(
            str(detail.get("original_text") or ""),
            str(detail.get("proposed_text") or ""),
        )
    detail["diff"] = diff
    detail["events"] = db.list_amendment_events(conn, amendment_id)
    return detail


def _rebuild_document(conn, document_id) -> None:
    # 전체 조항으로 문서 원문을 재구성하고 사실을 재추출한다.
    clauses = db.list_clauses(conn, document_id)
    parts = []
    for clause in clauses:
        body = str(clause.get("body") or "")
        if clause.get("clause_key") == "전문":
            parts.append(body)
        else:
            clause_no = str(clause.get("clause_no") or "")
            heading = str(clause.get("heading") or "")
            if heading:
                parts.append(f"## {clause_no} ({heading})\n{body}")
            else:
                parts.append(f"## {clause_no}\n{body}")
    new_raw = "\n\n".join(parts)
    db.update_document(conn, document_id, {
        "raw_text": new_raw,
        "char_count": len(new_raw),
        "clause_count": len(clauses),
    })
    facts = parser.extract_facts(new_raw, clauses)
    db.replace_facts(conn, document_id, facts)


def transition_amendment(conn, amendment_id: int, to_status: str,
                         note: str = "", actor: str = "local") -> dict:
    # 허용된 상태 전이만 수행하고 적용 시 조항 본문을 갱신한다.
    current = db.get_amendment(conn, amendment_id)
    if current is None:
        return None
    from_status = str(current.get("status") or "")
    if to_status not in TRANSITIONS.get(from_status, []):
        raise ValueError(f"invalid transition: {from_status} -> {to_status}")

    decided = to_status in ("approved", "rejected", "applied")
    if to_status == "applied":
        document_id = current.get("document_id")
        proposed_text = str(current.get("proposed_text") or "")
        if current.get("clause_id"):
            db.update_clause_text(conn, current["clause_id"], proposed_text)
        elif document_id is not None:
            # 신설 조항 개정안이면 문서 끝에 새 조항을 추가한다.
            clauses = db.list_clauses(conn, document_id)
            article_nos = [
                clause.get("article_no") for clause in clauses
                if isinstance(clause.get("article_no"), int)
            ]
            n = max(article_nos) + 1 if article_nos else 1
            new_no = f"제{n}조"
            heading = str(
                current.get("target_section")
                or current.get("title")
                or "개정 조항"
            )[:80]
            body = proposed_text
            category = parser.classify_clause(heading, body)
            word_count = len(body.split())
            order_indexes = [
                clause.get("order_index") for clause in clauses
                if isinstance(clause.get("order_index"), int)
            ]
            next_order = max(order_indexes) + 1 if order_indexes else 0
            cursor = conn.execute(
                "INSERT INTO clauses (document_id, clause_key, clause_no, article_no, heading, body, order_index, category, word_count, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (document_id, new_no, new_no, n, heading, body,
                 next_order, category, word_count, db.now_kst()),
            )
            conn.commit()
            new_clause_id = cursor.lastrowid
            db.update_amendment(conn, amendment_id, {"clause_id": new_clause_id})
        if document_id is not None:
            _rebuild_document(conn, document_id)

    db.set_amendment_status(
        conn, amendment_id, to_status, note, decided=decided
    )
    db.add_amendment_event(
        conn, amendment_id, from_status, to_status, note, actor
    )
    db.audit(
        conn, "amendment.transition", "amendment",
        amendment_id, f"{from_status}->{to_status}",
    )
    return get_amendment_detail(conn, amendment_id)


def suggestion_from_finding(conn, finding_id: int) -> dict:
    # 충돌 finding을 근거로 중복 없는 개정안 초안을 만든다.
    finding = db.get_finding(conn, finding_id)
    if finding is None:
        return None

    for amendment in db.list_amendments(conn):
        if amendment.get("finding_id") == finding_id:
            return get_amendment_detail(conn, amendment["id"])

    clause = None
    if finding.get("clause_a_id"):
        clause = db.get_clause(conn, finding["clause_a_id"])

    document_id = None
    if clause is not None:
        document_id = clause.get("document_id")
    if document_id is None:
        document_id = finding.get("doc_a_id")
    if document_id is None:
        # 연결 문서가 없으면 대체 문서를 순서대로 찾는다.
        document_id = finding.get("doc_b_id")
    if document_id is None:
        row = conn.execute("SELECT id FROM documents WHERE doc_type = 'privacy_policy' AND status = 'active' ORDER BY effective_date DESC, id DESC LIMIT 1").fetchone()
        if row is not None:
            document_id = row[0]
    if document_id is None:
        row = conn.execute("SELECT id FROM documents ORDER BY id LIMIT 1").fetchone()
        if row is not None:
            document_id = row[0]
    if document_id is None:
        raise ValueError("연결된 문서를 찾을 수 없습니다.")

    original_text = ""
    if clause is not None:
        original_text = str(clause.get("body") or "")
    if not original_text:
        original_text = str(finding.get("evidence_a") or "")
    if not original_text:
        clauses = db.list_clauses(conn, document_id)
        if clauses:
            original_text = str(clauses[0].get("body") or "")

    recommendation = str(finding.get("recommendation") or "")
    if not original_text:
        proposed_text = recommendation
    elif recommendation and recommendation in original_text:
        proposed_text = recommendation
    elif recommendation:
        proposed_text = original_text.rstrip() + "\n\n" + recommendation
    else:
        proposed_text = original_text

    if clause is not None:
        target_section = " ".join(
            part for part in (
                str(clause.get("clause_no") or "").strip(),
                str(clause.get("heading") or "").strip(),
            ) if part
        ) or str(finding.get("title") or "")
    else:
        target_section = str(finding.get("title") or "")

    title = f"[{finding.get('rule_code') or ''}] {finding.get('title') or ''}"[:200]
    return create_amendment(conn, {
        "document_id": document_id,
        "clause_id": clause.get("id") if clause is not None else None,
        "finding_id": finding_id,
        "title": title,
        "target_section": target_section,
        "rationale": str(finding.get("description") or ""),
        "original_text": original_text,
        "proposed_text": proposed_text,
        "severity": str(finding.get("severity") or "MEDIUM"),
        "status": "draft",
    })


def status_counts(conn) -> dict:
    # 상태별 개정안 수와 전체 수를 반환한다.
    counts = {status: 0 for status in TRANSITIONS}
    amendments = db.list_amendments(conn)
    for amendment in amendments:
        status = amendment.get("status")
        if status in counts:
            counts[status] += 1
    counts["total"] = len(amendments)
    return counts
