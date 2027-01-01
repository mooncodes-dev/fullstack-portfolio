from __future__ import annotations

# PolicyGuard 컴플라이언스 체크리스트 평가 모듈
import re

try:
    from . import db, parser
except ImportError:
    import db, parser


CHECKLIST_ITEMS = [
    {"item_code": "PIPA-01", "article": "개인정보 보호법 제30조 제1항 제1호", "title": "처리 목적 명시", "description": "개인정보처리방침에 개인정보의 처리 목적을 구체적으로 명시하여야 합니다.", "category": "collection", "weight": 5.0, "severity_if_missing": "CRITICAL", "keywords": ["처리 목적", "수집·이용 목적", "수집 및 이용 목적", "이용 목적"], "detail_patterns": [r"정보주체|회원|고객|서비스 제공|회원 관리"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-02", "article": "제30조 제1항 제2호", "title": "처리 항목 명시", "description": "처리하는 개인정보 항목을 구체적으로 명시하여야 합니다.", "category": "collection", "weight": 5.0, "severity_if_missing": "CRITICAL", "keywords": ["처리 항목", "수집 항목", "수집하는 개인정보"], "detail_patterns": [r"성명|이름|이메일|전화번호|아이디|주소|이메일 주소|휴대폰"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-03", "article": "제30조 제1항 제3호", "title": "보유기간 구체 명시", "description": "개인정보의 보유 및 이용 기간을 구체적인 기간으로 명시하여야 합니다.", "category": "retention", "weight": 5.0, "severity_if_missing": "HIGH", "keywords": [r"보유기간|보존기간|보관기간"], "detail_patterns": [], "kind": "retention", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-04", "article": "제17조·제30조 제1항 제4호", "title": "제3자 제공 고지", "description": "개인정보의 제3자 제공 여부와 관련 사항을 고지하여야 합니다.", "category": "provision", "weight": 5.0, "severity_if_missing": "HIGH", "keywords": [r"제3자 제공|제3자에게 제공"], "detail_patterns": [r"제공하지|제공합니다|제공할 수 있|제공하는 경우|항목|목적"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-05", "article": "제26조", "title": "처리 위탁 고지", "description": "개인정보 처리 위탁 시 수탁자와 위탁 업무 내용을 고지하여야 합니다.", "category": "outsourcing", "weight": 5.0, "severity_if_missing": "HIGH", "keywords": ["위탁"], "detail_patterns": [r"수탁자|업무 내용|위탁업체|위탁하는 업무"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-06", "article": "제28조의8", "title": "국외 이전 고지", "description": "개인정보 국외 이전 시 국가, 시기, 방법, 수령자, 연락처 등을 고지하여야 합니다.", "category": "overseas", "weight": 5.0, "severity_if_missing": "CRITICAL", "keywords": [r"국외 이전|국외이전|해외 이전"], "detail_patterns": [], "kind": "overseas", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-07", "article": "제21조", "title": "파기 절차·방법", "description": "개인정보의 파기 절차와 방법을 명시하여야 합니다.", "category": "destruction", "weight": 5.0, "severity_if_missing": "HIGH", "keywords": ["파기"], "detail_patterns": [r"절차|방법|즉시|이내|기간 경과|복구"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-08", "article": "제30조 제1항 제6호", "title": "정보주체 권리 행사 방법", "description": "정보주체의 권리와 그 행사 방법을 안내하여야 합니다.", "category": "rights", "weight": 5.0, "severity_if_missing": "HIGH", "keywords": [r"권리 행사|정보주체의 권리|열람|정정|처리정지"], "detail_patterns": [r"방법|절차|요청|행사할 수"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-09", "article": "제31조·제30조 제1항 제7호", "title": "보호책임자 지정", "description": "개인정보 보호책임자를 지정하고 관련 정보를 명시하여야 합니다.", "category": "officer", "weight": 5.0, "severity_if_missing": "HIGH", "keywords": ["보호책임자"], "detail_patterns": [r"팀장|실장|부서|성명|직책|연락처"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-10", "article": "제30조 제1항 제8호", "title": "고충처리 부서·연락처", "description": "개인정보 관련 고충처리 부서와 연락처를 명시하여야 합니다.", "category": "contact", "weight": 5.0, "severity_if_missing": "MEDIUM", "keywords": [r"고충처리|민원|연락처"], "detail_patterns": [r"부서|팀|실|1588|전화|이메일|내선"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-11", "article": "제30조 제1항 제9호", "title": "수집 출처 명시", "description": "제3자로부터 수집하는 경우 수집 출처를 명시하여야 합니다.", "category": "collection", "weight": 5.0, "severity_if_missing": "MEDIUM", "keywords": [r"수집 출처|제3자로부터|제공받는"], "detail_patterns": [r"제3자|제공받|출처"], "kind": "keyword", "scope": "privacy", "na_if_absent": True},
    {"item_code": "PIPA-12", "article": "제29조", "title": "안전성 확보조치", "description": "개인정보의 안전성 확보에 필요한 기술적·관리적·물리적 조치를 명시하여야 합니다.", "category": "security", "weight": 5.0, "severity_if_missing": "HIGH", "keywords": [], "detail_patterns": [], "kind": "security", "scope": "all", "na_if_absent": False},
    {"item_code": "PIPA-13", "article": "제22조", "title": "중요 내용 고지·동의", "description": "중요 내용을 고지하고 필요한 동의를 받아야 합니다.", "category": "rights", "weight": 5.0, "severity_if_missing": "MEDIUM", "keywords": [r"동의|고지"], "detail_patterns": [r"받습니다|받은 후|고지하고|동의를 받"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-14", "article": "제24조", "title": "고유식별정보 처리", "description": "고유식별정보를 처리하는 경우 그 근거와 보호 조치를 명시하여야 합니다.", "category": "collection", "weight": 5.0, "severity_if_missing": "MEDIUM", "keywords": [r"고유식별정보|주민등록번호|여권번호|운전면허"], "detail_patterns": [r"처리|수집|암호화"], "kind": "keyword", "scope": "privacy", "na_if_absent": True},
    {"item_code": "PIPA-15", "article": "제23조", "title": "민감정보 처리", "description": "민감정보를 처리하는 경우 그 근거와 별도 동의 등 보호 조치를 명시하여야 합니다.", "category": "collection", "weight": 5.0, "severity_if_missing": "MEDIUM", "keywords": [r"민감정보|생체정보|건강정보"], "detail_patterns": [r"처리|수집|별도 동의"], "kind": "keyword", "scope": "privacy", "na_if_absent": True},
    {"item_code": "PIPA-16", "article": "제33조", "title": "개인정보 영향평가", "description": "해당하는 경우 개인정보 영향평가 실시 여부를 명시하여야 합니다.", "category": "security", "weight": 5.0, "severity_if_missing": "LOW", "keywords": ["영향평가"], "detail_patterns": [r"실시|평가"], "kind": "keyword", "scope": "all", "na_if_absent": True},
    {"item_code": "PIPA-17", "article": "시행령 제48조의2", "title": "접속기록 보관", "description": "개인정보처리시스템 접속기록을 보관하고 그 기간을 명시하여야 합니다.", "category": "security", "weight": 5.0, "severity_if_missing": "MEDIUM", "keywords": ["접속기록"], "detail_patterns": [], "kind": "access_log", "scope": "all", "na_if_absent": False},
    {"item_code": "PIPA-18", "article": "제34조", "title": "유출 통지·신고", "description": "개인정보 유출 시 통지 및 신고 절차를 명시하여야 합니다.", "category": "security", "weight": 5.0, "severity_if_missing": "MEDIUM", "keywords": ["유출"], "detail_patterns": [r"통지|신고|지체 없이"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-19", "article": "제26조 제3항", "title": "수탁자 관리·감독", "description": "수탁자에 대한 관리·감독과 교육 등 필요한 조치를 명시하여야 합니다.", "category": "outsourcing", "weight": 5.0, "severity_if_missing": "MEDIUM", "keywords": [r"관리·감독|관리 및 감독|수탁자 교육|교육"], "detail_patterns": [r"정기|연 1회|실시|점검|교육"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
    {"item_code": "PIPA-20", "article": "제30조 제2항", "title": "처리방침 공개·개정 절차", "description": "개인정보처리방침의 공개 방법과 개정 절차를 명시하여야 합니다.", "category": "other", "weight": 5.0, "severity_if_missing": "LOW", "keywords": [r"공개|개정"], "detail_patterns": [r"웹사이트|홈페이지|공개합니다|개정"], "kind": "keyword", "scope": "privacy", "na_if_absent": False},
]

_STATUS_SCORE = {"pass": 1.0, "partial": 0.5, "fail": 0.0}


def seed_checklist(conn) -> int:
    return db.seed_checklist(conn, CHECKLIST_ITEMS)


def grade_of(score: float) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


def _search(pattern: str, text: str) -> bool:
    return bool(pattern) and re.search(pattern, text or "", re.IGNORECASE) is not None


def _select_privacy(docs: list[dict]) -> dict | None:
    privacy = [d for d in docs if d.get("doc_type") == "privacy_policy"]
    active = [d for d in privacy if d.get("status") == "active"]
    if active:
        return max(active, key=lambda d: ((d.get("effective_date") or ""), d.get("id") or 0))
    if privacy:
        return min(privacy, key=lambda d: d.get("id") or 0)
    return None


def _find_linked(patterns: list[str], docs: list[dict], clauses: list[dict]) -> tuple[int | None, int | None]:
    doc_ids = {d.get("id") for d in docs}
    for clause in sorted(clauses, key=lambda c: ((c.get("document_id") or 0), (c.get("order_index") or 0), (c.get("id") or 0))):
        if clause.get("document_id") not in doc_ids:
            continue
        text = f"{clause.get('heading') or ''}\n{clause.get('body') or ''}"
        if any(_search(p, text) for p in patterns):
            return clause.get("id"), clause.get("document_id")
    for doc in sorted(docs, key=lambda d: d.get("id") or 0):
        if any(_search(p, doc.get("raw_text") or "") for p in patterns):
            return None, doc.get("id")
    return None, None


def _result(item: dict, status: str, reason: str, clause_id=None, doc_id=None) -> dict:
    return {"item_code": item["item_code"], "status": status, "reason": reason,
            "linked_clause_id": clause_id, "linked_doc_id": doc_id}


def evaluate(conn) -> dict:
    docs = [d for d in db.list_documents(conn) if d.get("status") != "archived"]
    docs.sort(key=lambda d: d.get("id") or 0)
    privacy = _select_privacy(docs)
    clauses = db.list_clauses(conn)
    all_text = "\n".join(d.get("raw_text") or "" for d in docs)
    privacy_text = (privacy.get("raw_text") or "") if privacy else ""
    items: list[dict] = []

    for item in CHECKLIST_ITEMS:
        kind, scope = item["kind"], item["scope"]
        target_docs = [privacy] if scope == "privacy" and privacy else ([] if scope == "privacy" else docs)
        target_text = privacy_text if scope == "privacy" else all_text

        if kind == "retention":
            facts = []
            if privacy:
                facts = [f for f in db.list_facts(conn, document_id=privacy.get("id"))
                         if f.get("fact_type") == "retention"]
            concrete = next((f for f in facts if parser.period_to_months(f.get("value") or "") is not None), None)
            if concrete:
                clause = next((c for c in clauses
                               if c.get("document_id") == privacy.get("id")
                               and concrete.get("clause_key") and c.get("clause_key") == concrete.get("clause_key")), None)
                if clause is None:
                    cid, _ = _find_linked(item["keywords"], target_docs, clauses)
                else:
                    cid = clause.get("id")
                items.append(_result(item, "pass", "구체적인 보유기간이 명시됨", cid, privacy.get("id")))
                continue
            if privacy and _search(r"보유\s*기간|보존\s*기간|보관\s*기간", privacy_text):
                cid, _ = _find_linked([r"보유\s*기간|보존\s*기간|보관\s*기간"], target_docs, clauses)
                items.append(_result(item, "partial", "모호 표현만 있거나 기간 미명시", cid, privacy.get("id")))
            else:
                items.append(_result(item, "fail", "처리방침에 보유기간 조항 없음",
                                     None, privacy.get("id") if privacy else None))
            continue

        if kind == "overseas":
            cid, did = _find_linked(item["keywords"], target_docs, clauses)
            if not privacy or not any(_search(p, privacy_text) for p in item["keywords"]):
                items.append(_result(item, "fail", "처리방침에 국외 이전 조항 없음",
                                     None, privacy.get("id") if privacy else None))
                continue
            labels = ["국가", "시기", "방법", "수령자", "연락처"]
            present = [x for x in labels if _search(x, privacy_text)]
            missing = [x for x in labels if x not in present]
            if len(present) >= 4:
                items.append(_result(item, "pass", "국외 이전 필수 항목이 대부분 명시됨", cid, did))
            else:
                items.append(_result(item, "partial", f"국외 이전 필수 항목 누락: {', '.join(missing)}", cid, did))
            continue

        if kind == "security":
            present = [m for m in parser.SECURITY_MEASURES if _search(re.escape(m), all_text)]
            missing = [m for m in parser.SECURITY_MEASURES if m not in present]
            cid, did = _find_linked([re.escape(m) for m in present], docs, clauses) if present else (None, None)
            if len(present) >= 4:
                items.append(_result(item, "pass", f"안전성 확보조치 {len(present)}개 확인, 누락: {', '.join(missing) or '없음'}", cid, did))
            elif present:
                items.append(_result(item, "partial", f"안전성 확보조치 일부만 확인, 누락: {', '.join(missing)}", cid, did))
            else:
                items.append(_result(item, "fail", f"안전성 확보조치 미기재, 누락: {', '.join(missing)}"))
            continue

        if kind == "access_log":
            cid, did = _find_linked(item["keywords"], docs, clauses)
            # '접속기록'이 포함된 문장/행 안에서만 보관 기간 표현을 찾는다.
            segments = re.split(r"(?<=[.!?。])\s+|\n+", all_text)
            log_segments = [s for s in segments if "접속기록" in s]
            period_re = r"\d+\s*(?:년|월|일)\s*(?:이상|동안|간)?|(?:년|월|일)\s*이상"
            if not log_segments:
                items.append(_result(item, "fail", "접속기록 보관 조항 없음"))
            elif any(_search(period_re, s) for s in log_segments):
                items.append(_result(item, "pass", "접속기록과 보관 기간이 명시됨", cid, did))
            else:
                items.append(_result(item, "partial", "접속기록만 있고 보관 기간 없음", cid, did))
            continue

        # kind == "keyword"
        matched = [p for p in item["keywords"] if _search(p, target_text)]
        cid, did = _find_linked(item["keywords"], target_docs, clauses) if matched else (None, None)
        if not matched:
            if item["na_if_absent"]:
                items.append(_result(item, "na", "해당 사항이 확인되지 않아 적용 제외"))
            elif scope == "privacy" and not privacy:
                items.append(_result(item, "fail", "개인정보처리방침 문서 없음"))
            elif scope == "privacy":
                items.append(_result(item, "fail", "처리방침에 관련 조항 없음", None, privacy.get("id")))
            else:
                items.append(_result(item, "fail", "활성 문서에 관련 조항 없음"))
        elif not item["detail_patterns"] or any(_search(p, target_text) for p in item["detail_patterns"]):
            items.append(_result(item, "pass", "관련 조항과 세부 내용이 확인됨", cid, did))
        else:
            items.append(_result(item, "partial", "관련 조항은 있으나 세부 내용 부족", cid, did))

    counts = {"pass": 0, "partial": 0, "fail": 0, "na": 0, "not_assessed": 0}
    for r in items:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    weights = {i["item_code"]: float(i["weight"]) for i in CHECKLIST_ITEMS}
    denom = sum(weights[r["item_code"]] for r in items if r["status"] in _STATUS_SCORE)
    numer = sum(weights[r["item_code"]] * _STATUS_SCORE[r["status"]] for r in items if r["status"] in _STATUS_SCORE)
    score = round(100 * numer / denom, 1) if denom else 0.0
    total = len(items)
    coverage = round(100 * sum(1 for r in items if r["status"] != "not_assessed") / total, 1) if total else 0.0
    return {"items": items, "score": score, "coverage": coverage, "counts": counts, "grade": grade_of(score)}


def apply_evaluation(conn, force: bool = False) -> dict:
    result = evaluate(conn)
    existing = {r.get("item_code"): r for r in db.list_checklist(conn)}
    now = db.now_kst()
    for r in result["items"]:
        row = existing.get(r["item_code"]) or {}
        if not force and row.get("manual_override") in (1, True):
            continue
        db.update_checklist_item(conn, r["item_code"], {
            "status": r["status"],
            "result_reason": r["reason"],
            "linked_clause_id": r["linked_clause_id"],
            "linked_doc_id": r["linked_doc_id"],
            "evaluated_at": now,
            "updated_at": now,
        })
    db.audit(conn, "checklist.evaluate", "checklist", "", f"score={result['score']}")
    return summary(conn)


def summary(conn) -> dict:
    rows = db.list_checklist(conn)
    counts = {"pass": 0, "partial": 0, "fail": 0, "na": 0, "not_assessed": 0}
    for row in rows:
        status = row.get("status") or "not_assessed"
        if status not in counts:
            status = "not_assessed"
        counts[status] += 1
    denom = sum(float(r.get("weight") or 5.0) for r in rows if r.get("status") in _STATUS_SCORE)
    numer = sum(float(r.get("weight") or 5.0) * _STATUS_SCORE[r["status"]]
                for r in rows if r.get("status") in _STATUS_SCORE)
    score = round(100 * numer / denom, 1) if denom else 0.0
    total = len(rows)
    coverage = round(100 * (total - counts["not_assessed"]) / total, 1) if total else 0.0
    return {"total": total, "pass": counts["pass"], "partial": counts["partial"],
            "fail": counts["fail"], "na": counts["na"], "not_assessed": counts["not_assessed"],
            "score": score, "coverage": coverage, "grade": grade_of(score), "counts": counts}
