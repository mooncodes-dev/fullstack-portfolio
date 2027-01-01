from __future__ import annotations

# PolicyGuard 충돌 탐지 모듈: 문서·조항·사실 목록으로 규칙별 finding을 만든다.

import re
from collections import Counter, defaultdict

try:
    from . import db, parser
except ImportError:
    import db, parser


RULES = [
    {"rule_code": "RET-001", "name": "보유기간 불일치", "severity": "HIGH", "category": "retention", "description": "문서 간 보유·보존기간이 서로 다름"},
    {"rule_code": "PROV-001", "name": "제3자 제공 누락·상충", "severity": "CRITICAL", "category": "provision", "description": "제3자 제공 없음/제공 있음이 문서 간 상충"},
    {"rule_code": "OVER-001", "name": "국외이전 미고지", "severity": "CRITICAL", "category": "overseas", "description": "국외이전 사실이 있으나 개인정보처리방침에 미고지 또는 필수 항목 누락"},
    {"rule_code": "OUT-001", "name": "처리 위탁 고지 누락", "severity": "HIGH", "category": "outsourcing", "description": "위탁 사실이 있으나 개인정보처리방침에 위탁 고지 없음"},
    {"rule_code": "DEST-001", "name": "파기 절차 충돌", "severity": "HIGH", "category": "destruction", "description": "문서 간 파기 방법·시점이 서로 다름"},
    {"rule_code": "MISS-001", "name": "필수 기재사항 누락", "severity": "HIGH", "category": "other", "description": "개인정보처리방침 필수 기재사항 누락"},
    {"rule_code": "OWN-001", "name": "담당부서·연락처 불일치", "severity": "MEDIUM", "category": "officer", "description": "문서 간 보호책임자·담당부서·연락처 불일치"},
    {"rule_code": "VAG-001", "name": "모호 표현 탐지", "severity": "LOW", "category": "other", "description": "상당한 기간·필요한 범위 등 모호 표현"},
    {"rule_code": "VER-001", "name": "버전·시행일 역전", "severity": "MEDIUM", "category": "other", "description": "개정일이 시행일보다 늦거나 버전 순서와 시행일 역전"},
    {"rule_code": "SEC-001", "name": "안전성 확보조치 미기재", "severity": "HIGH", "category": "security", "description": "안전성 확보조치 항목 미기재"},
]

REQUIRED_ITEMS = [
    {"key": "purpose", "label": "처리 목적", "article": "제30조 제1항 제1호", "patterns": ["처리 목적", "수집 목적", "이용 목적"]},
    {"key": "items", "label": "처리 항목", "article": "제30조 제1항 제2호", "patterns": ["처리 항목", "수집 항목", "수집하는 개인정보"]},
    {"key": "retention", "label": "보유기간", "article": "제30조 제1항 제3호", "patterns": ["보유기간", "보존기간", "보관기간", "보유 기간"]},
    {"key": "provision", "label": "제3자 제공", "article": "제30조 제1항 제4호", "patterns": ["제3자 제공", "제3자에게 제공"]},
    {"key": "outsourcing", "label": "처리 위탁", "article": "제26조", "patterns": ["위탁"]},
    {"key": "overseas", "label": "국외 이전", "article": "제28조의8", "patterns": ["국외 이전", "국외이전", "해외 이전"]},
    {"key": "destruction", "label": "파기 절차·방법", "article": "제21조", "patterns": ["파기"]},
    {"key": "rights", "label": "정보주체 권리", "article": "제30조 제1항 제6호", "patterns": ["정보주체의 권리", "권리 행사", "열람", "정정", "처리정지"]},
    {"key": "officer", "label": "보호책임자", "article": "제31조", "patterns": ["보호책임자"]},
    {"key": "contact", "label": "연락처·고충처리", "article": "제30조 제1항 제8호", "patterns": ["연락처", "고충처리", "문의"]},
]

_SEVERITY_ORDER = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
_OVERSEAS_ITEMS = ["국가", "시기", "방법", "수령자", "연락처"]


def get_rules() -> list[dict]:
    """규칙 상수의 복사본을 반환한다."""
    return [dict(rule) for rule in RULES]


def _clean(value, limit: int = 500) -> str:
    """개행을 공백으로 바꾸고 길이를 제한한다."""
    text = "" if value is None else str(value)
    text = re.sub(r"\s*\n\s*", " ", text).strip()
    return text[:limit]


def _finding(rule_code, severity, title, description, doc_a_id=None, doc_b_id=None,
             clause_a_id=None, clause_b_id=None, evidence_a="", evidence_b="",
             recommendation="") -> dict:
    """계약 키만 가진 finding을 만든다."""
    return {
        "rule_code": rule_code,
        "severity": severity,
        "title": _clean(title),
        "description": _clean(description),
        "doc_a_id": doc_a_id,
        "doc_b_id": doc_b_id,
        "clause_a_id": clause_a_id,
        "clause_b_id": clause_b_id,
        "evidence_a": _clean(evidence_a),
        "evidence_b": _clean(evidence_b),
        "recommendation": _clean(recommendation),
    }


def _sorted_docs(docs) -> list[dict]:
    return sorted((d for d in (docs or []) if d), key=lambda d: d.get("id") or 0)


def _facts_by_doc(facts) -> dict:
    grouped = defaultdict(list)
    for fact in facts or []:
        if fact:
            grouped[fact.get("document_id")].append(fact)
    return grouped


def _clauses_by_doc(clauses) -> dict:
    grouped = defaultdict(list)
    for clause in clauses or []:
        if clause:
            grouped[clause.get("document_id")].append(clause)
    for items in grouped.values():
        items.sort(key=lambda c: (c.get("order_index") or 0, c.get("id") or 0))
    return grouped


def _first_fact(facts_by_doc, doc_id, fact_type, value=None):
    for fact in facts_by_doc.get(doc_id, []):
        if fact.get("fact_type") == fact_type and (value is None or fact.get("value") == value):
            return fact
    return None


def _clause_id(clauses_by_doc, doc_id, clause_key):
    if not clause_key:
        return None
    for clause in clauses_by_doc.get(doc_id, []):
        if clause.get("clause_key") == clause_key:
            return clause.get("id")
    return None


def _privacy_doc(docs):
    ordered = _sorted_docs(docs)
    active = [d for d in ordered if d.get("doc_type") == "privacy_policy" and d.get("status") == "active"]
    if active:
        return max(active, key=lambda d: (str(d.get("effective_date") or ""), d.get("id") or 0))
    privacy = [d for d in ordered if d.get("doc_type") == "privacy_policy"]
    return privacy[0] if privacy else None


def _title(doc) -> str:
    return _clean(doc.get("title") or doc.get("doc_code") or "")


def _normalize_value(value) -> str:
    return re.sub(r"\s+", "", str(value or "")).strip(".")


def check_retention(docs, clauses, facts) -> list[dict]:
    """RET-001: 문서 대표 보유기간이 다르면 쌍마다 보고한다."""
    ordered, by_doc, clauses_by_doc = _sorted_docs(docs), _facts_by_doc(facts), _clauses_by_doc(clauses)
    reps = []
    for doc in ordered:
        fact = _first_fact(by_doc, doc.get("id"), "retention")
        if fact is None:
            continue
        months = parser.period_to_months(str(fact.get("value") or ""))
        if months is not None:
            reps.append((doc, fact, months))
    seen, findings = set(), []
    for i, (a, fact_a, months_a) in enumerate(reps):
        for b, fact_b, months_b in reps[i + 1:]:
            if months_a == months_b:
                continue
            # 같은 기간 값 조합은 첫 1건만 보고한다.
            key = tuple(sorted((months_a, months_b)))
            if key in seen:
                continue
            seen.add(key)
            findings.append(_finding(
                "RET-001", "HIGH",
                f"보유기간 불일치: {_title(a)}({fact_a.get('value')}) vs {_title(b)}({fact_b.get('value')})",
                "문서 간 보유·보존기간이 서로 다릅니다.",
                a.get("id"), b.get("id"),
                _clause_id(clauses_by_doc, a.get("id"), fact_a.get("clause_key")),
                _clause_id(clauses_by_doc, b.get("id"), fact_b.get("clause_key")),
                fact_a.get("snippet", ""), fact_b.get("snippet", ""),
                "보유기간을 하나의 기준으로 통일하고 각 문서에 동일하게 명시하십시오."))
    return findings


def check_third_party(docs, clauses, facts) -> list[dict]:
    """PROV-001: 제공 없음과 제공 있음 문서 쌍을 보고한다."""
    ordered, by_doc, clauses_by_doc = _sorted_docs(docs), _facts_by_doc(facts), _clauses_by_doc(clauses)
    privacy = _privacy_doc(ordered)
    # provided fact가 하나라도 있는 문서는 provided 문서로만 취급한다.
    provided_docs = [(d, _first_fact(by_doc, d.get("id"), "third_party", "provided")) for d in ordered]
    none_docs = []
    for d in ordered:
        if _first_fact(by_doc, d.get("id"), "third_party", "provided") is not None:
            continue
        none_docs.append((d, _first_fact(by_doc, d.get("id"), "third_party", "none")))
    pairs = []
    for none_doc, none_fact in none_docs:
        if none_fact is None:
            continue
        for provided_doc, provided_fact in provided_docs:
            if provided_fact is None or provided_doc.get("id") == none_doc.get("id"):
                continue
            pairs.append((none_doc, none_fact, provided_doc, provided_fact))
    # 처리방침이 none인 쌍을 먼저 둔다.
    pairs.sort(key=lambda p: (0 if privacy and p[0].get("id") == privacy.get("id") else 1,
                              p[0].get("id") or 0, p[2].get("id") or 0))
    seen, findings = set(), []
    for none_doc, none_fact, provided_doc, provided_fact in pairs:
        key = (none_doc.get("id"), provided_doc.get("id"))
        if key in seen:
            continue
        seen.add(key)
        findings.append(_finding(
            "PROV-001", "CRITICAL",
            f"제3자 제공 상충: {_title(none_doc)} vs {_title(provided_doc)}",
            "한 문서에서는 제3자 제공이 없다고 하고 다른 문서에서는 제공 사실이 확인됩니다.",
            none_doc.get("id"), provided_doc.get("id"),
            _clause_id(clauses_by_doc, none_doc.get("id"), none_fact.get("clause_key")),
            _clause_id(clauses_by_doc, provided_doc.get("id"), provided_fact.get("clause_key")),
            none_fact.get("snippet", ""), provided_fact.get("snippet", ""),
            "제3자 제공 여부와 제공 항목·목적·수령자를 전 문서에서 일치시키십시오."))
    return findings


def check_overseas(docs, clauses, facts) -> list[dict]:
    """OVER-001: 국외이전 미고지 또는 필수 항목 누락을 보고한다."""
    ordered, by_doc, clauses_by_doc = _sorted_docs(docs), _facts_by_doc(facts), _clauses_by_doc(clauses)
    privacy = _privacy_doc(ordered)
    if privacy is None:
        return []
    privacy_fact = _first_fact(by_doc, privacy.get("id"), "overseas", "present")
    if privacy_fact is None:
        for doc in ordered:
            if doc.get("id") == privacy.get("id"):
                continue
            fact = _first_fact(by_doc, doc.get("id"), "overseas", "present")
            if fact is not None:
                return [_finding(
                    "OVER-001", "CRITICAL",
                    f"국외이전 미고지: {_title(doc)}의 국외이전 사실이 처리방침에 없음",
                    "국외이전 사실이 있으나 개인정보처리방침에 미고지되어 있습니다.",
                    privacy.get("id"), doc.get("id"), None,
                    _clause_id(clauses_by_doc, doc.get("id"), fact.get("clause_key")),
                    _title(privacy), fact.get("snippet", ""),
                    "개인정보처리방침에 국외 이전 국가·시기·방법·수령자·연락처를 고지하십시오.")]
        return []
    raw = str(privacy.get("raw_text") or "")
    missing = [item for item in _OVERSEAS_ITEMS if item not in raw]
    if not missing:
        return []
    return [_finding(
        "OVER-001", "HIGH",
        f"국외이전 필수 항목 누락: {', '.join(missing)}",
        "국외 이전 고지에 필수 항목이 누락되어 있습니다.",
        privacy.get("id"), None,
        _clause_id(clauses_by_doc, privacy.get("id"), privacy_fact.get("clause_key")), None,
        privacy_fact.get("snippet", ""), "",
        "국외 이전 고지에 누락된 필수 항목을 보완하십시오.")]


def check_outsourcing(docs, clauses, facts) -> list[dict]:
    """OUT-001: 위탁 사실이 처리방침에 없으면 보고한다."""
    ordered, by_doc, clauses_by_doc = _sorted_docs(docs), _facts_by_doc(facts), _clauses_by_doc(clauses)
    privacy = _privacy_doc(ordered)
    if privacy is None or _first_fact(by_doc, privacy.get("id"), "outsourcing", "present") is not None:
        return []
    for doc in ordered:
        if doc.get("id") == privacy.get("id"):
            continue
        fact = _first_fact(by_doc, doc.get("id"), "outsourcing", "present")
        if fact is not None:
            return [_finding(
                "OUT-001", "HIGH",
                f"처리 위탁 고지 누락: {_title(doc)} 위탁 사실이 처리방침에 없음",
                "위탁 사실이 있으나 개인정보처리방침에 위탁 고지가 없습니다.",
                privacy.get("id"), doc.get("id"), None,
                _clause_id(clauses_by_doc, doc.get("id"), fact.get("clause_key")),
                _title(privacy), fact.get("snippet", ""),
                "개인정보처리방침에 수탁자와 위탁 업무 내용을 고지하십시오.")]
    return []


def check_destruction(docs, clauses, facts) -> list[dict]:
    """DEST-001: 문서 대표 파기 표현이 다르면 보고한다."""
    ordered, by_doc, clauses_by_doc = _sorted_docs(docs), _facts_by_doc(facts), _clauses_by_doc(clauses)
    reps = []
    for doc in ordered:
        fact = _first_fact(by_doc, doc.get("id"), "destruction")
        if fact is not None:
            # 부수 표현을 제거한 뒤 공백을 제거해 정규화한다.
            text = str(fact.get("value") or "")
            for phrase in ("복구 불가능한 방법으로", "복구할 수 없는 방법으로",
                           "보유기간", "만료", "원칙으로 합니다"):
                text = text.replace(phrase, "")
            reps.append((doc, fact, _normalize_value(text)))
    seen, findings = set(), []
    for i, (a, fact_a, norm_a) in enumerate(reps):
        for b, fact_b, norm_b in reps[i + 1:]:
            if norm_a == norm_b:
                continue
            # 같은 정규화 조합은 첫 1건만 보고한다.
            key = tuple(sorted((norm_a, norm_b)))
            if key in seen:
                continue
            seen.add(key)
            findings.append(_finding(
                "DEST-001", "HIGH",
                f"파기 절차 충돌: {_title(a)}({fact_a.get('value')}) vs {_title(b)}({fact_b.get('value')})",
                "문서 간 파기 방법·시점이 서로 다릅니다.",
                a.get("id"), b.get("id"),
                _clause_id(clauses_by_doc, a.get("id"), fact_a.get("clause_key")),
                _clause_id(clauses_by_doc, b.get("id"), fact_b.get("clause_key")),
                fact_a.get("snippet", ""), fact_b.get("snippet", ""),
                "파기 시점과 방법을 하나의 기준으로 통일하십시오."))
    return findings


def check_missing_items(docs, clauses, facts) -> list[dict]:
    """MISS-001: 처리방침 필수 기재사항 누락을 보고한다."""
    privacy = _privacy_doc(docs)
    if privacy is None:
        return []
    raw = str(privacy.get("raw_text") or "")
    findings = []
    for item in REQUIRED_ITEMS:
        if any(re.search(pattern, raw, re.IGNORECASE) for pattern in item["patterns"]):
            continue
        findings.append(_finding(
            "MISS-001", "HIGH",
            f"필수 기재사항 누락: {item['label']}",
            f"개인정보 보호법 {item['article']} 관련 기재사항이 확인되지 않습니다.",
            privacy.get("id"), None, None, None, _title(privacy), "",
            f"처리방침에 '{item['label']}' 관련 조항을 추가하고 구체적 내용을 명시하십시오."))
    return findings


def check_owner_contact(docs, clauses, facts) -> list[dict]:
    """OWN-001: 보호책임자·연락처 대표값 불일치를 보고한다."""
    ordered, by_doc, clauses_by_doc = _sorted_docs(docs), _facts_by_doc(facts), _clauses_by_doc(clauses)
    privacy = _privacy_doc(ordered)
    if privacy is None:
        return []
    findings = []
    for fact_type, label, distinct_only in (
            ("officer", "보호책임자 불일치", False),
            ("contact", "담당부서·연락처 불일치", True)):
        # contact는 fact가 없으면 문서 메타 contact를 대표값으로 쓴다.
        privacy_fact = _first_fact(by_doc, privacy.get("id"), fact_type)
        if privacy_fact is not None:
            privacy_value = privacy_fact.get("value")
            privacy_snippet = privacy_fact.get("snippet", "")
            privacy_clause = _clause_id(clauses_by_doc, privacy.get("id"), privacy_fact.get("clause_key"))
        elif fact_type == "contact" and str(privacy.get("contact") or "").strip():
            privacy_value = privacy.get("contact")
            privacy_snippet = privacy.get("contact")
            privacy_clause = None
        else:
            continue
        seen_values = set()
        for doc in ordered:
            if doc.get("id") == privacy.get("id"):
                continue
            fact = _first_fact(by_doc, doc.get("id"), fact_type)
            if fact is not None:
                value, snippet = fact.get("value"), fact.get("snippet", "")
                clause_id = _clause_id(clauses_by_doc, doc.get("id"), fact.get("clause_key"))
            elif fact_type == "contact" and str(doc.get("contact") or "").strip():
                value, snippet, clause_id = doc.get("contact"), doc.get("contact"), None
            else:
                continue
            if _normalize_value(value) == _normalize_value(privacy_value):
                continue
            if distinct_only:
                key = _normalize_value(value)
                if key in seen_values:
                    continue
                seen_values.add(key)
            findings.append(_finding(
                "OWN-001", "MEDIUM",
                f"{label}: {_title(privacy)}({privacy_value}) vs {_title(doc)}({value})",
                "문서 간 보호책임자·담당부서·연락처가 서로 다릅니다.",
                privacy.get("id"), doc.get("id"),
                privacy_clause, clause_id,
                privacy_snippet, snippet,
                "보호책임자, 담당부서, 연락처를 전 문서에서 동일하게 유지하십시오."))
    return findings


def check_vague(docs, clauses, facts) -> list[dict]:
    """VAG-001: 조항당 1건, 최대 25건까지 모호 표현을 보고한다."""
    ordered = _sorted_docs(docs)
    clauses_by_doc = _clauses_by_doc(clauses)
    findings = []
    for doc in ordered:
        for clause in clauses_by_doc.get(doc.get("id"), []):
            body = str(clause.get("body") or "")
            matched = [term for term in parser.TRIGGER_TERMS if term in body]
            if not matched:
                continue
            sentence = ""
            for part in re.split(r"(?<=[.!?])\s+|\n+", body):
                if any(term in part for term in matched):
                    sentence = part
                    break
            findings.append(_finding(
                "VAG-001", "MEDIUM" if len(matched) >= 2 else "LOW",
                f"모호 표현: {', '.join(matched)}",
                "상당한 기간·필요한 범위 등 모호 표현이 확인됩니다.",
                doc.get("id"), None, clause.get("id"), None,
                _clean(sentence or body, 200), "",
                "구체적 기간·범위·절차로 대체하십시오."))
            if len(findings) >= 25:
                return findings
    return findings


def _version_tuple(value) -> tuple:
    match = re.search(r"(\d+(?:\.\d+)*)", str(value or ""))
    return tuple(int(part) for part in match.group(1).split(".")) if match else ()


def check_version(docs, clauses, facts) -> list[dict]:
    """VER-001: 개정일·시행일 및 버전 순서 역전을 보고한다."""
    ordered = _sorted_docs(docs)
    findings = []
    for doc in ordered:
        revision, effective = str(doc.get("revision_date") or ""), str(doc.get("effective_date") or "")
        if revision and effective and revision > effective:
            findings.append(_finding(
                "VER-001", "MEDIUM",
                f"개정일이 시행일보다 늦음: {_title(doc)}",
                "개정일이 시행일보다 늦습니다.",
                doc.get("id"), None, None, None,
                f"시행일 {effective}", f"개정일 {revision}",
                "버전 순서와 시행일·개정일을 실제 개정 이력과 일치시키십시오."))
    by_type = defaultdict(list)
    for doc in ordered:
        if doc.get("effective_date") and _version_tuple(doc.get("version")):
            by_type[doc.get("doc_type") or ""].append(doc)
    for doc_type, group in by_type.items():
        group.sort(key=lambda d: (_version_tuple(d.get("version")), d.get("id") or 0))
        reported = False
        for i, lower in enumerate(group):
            for higher in group[i + 1:]:
                if _version_tuple(higher.get("version")) > _version_tuple(lower.get("version")) and \
                        str(higher.get("effective_date")) < str(lower.get("effective_date")):
                    findings.append(_finding(
                        "VER-001", "MEDIUM",
                        f"버전·시행일 역전: {doc_type}",
                        "버전 순서와 시행일이 역전되어 있습니다.",
                        lower.get("id"), higher.get("id"), None, None,
                        f"{_title(lower)} v{lower.get('version')} {lower.get('effective_date')}",
                        f"{_title(higher)} v{higher.get('version')} {higher.get('effective_date')}",
                        "버전 순서와 시행일·개정일을 실제 개정 이력과 일치시키십시오."))
                    reported = True
                    break
            if reported:
                break
    return findings


def check_security(docs, clauses, facts) -> list[dict]:
    """SEC-001: 전체 문서에 없는 안전성 확보조치를 한 건으로 보고한다."""
    ordered = [d for d in _sorted_docs(docs) if d.get("status") != "archived"]
    combined = "\n".join(str(d.get("raw_text") or "") for d in ordered)
    missing = [measure for measure in parser.SECURITY_MEASURES if measure not in combined]
    if not missing:
        return []
    return [_finding(
        "SEC-001", "HIGH",
        f"안전성 확보조치 미기재: {', '.join(missing)}",
        "안전성 확보조치 항목이 문서 전체에서 확인되지 않습니다.",
        None, None, None, None, "", "",
        "누락된 안전성 확보조치를 규정과 처리방침에 명시하십시오.")]


def detect_findings(conn) -> list[dict]:
    """DB를 로드해 10개 규칙을 실행하고 중복 제거·정렬한다."""
    docs = [d for d in db.list_documents(conn) if d.get("status") != "archived"]
    doc_ids = {d.get("id") for d in docs}
    clauses = [c for c in db.list_clauses(conn) if c.get("document_id") in doc_ids]
    facts = [f for f in db.list_facts(conn) if f.get("document_id") in doc_ids]
    checks = [check_retention, check_third_party, check_overseas, check_outsourcing,
              check_destruction, check_missing_items, check_owner_contact,
              check_vague, check_version, check_security]
    seen, findings = set(), []
    for check in checks:
        for finding in check(docs, clauses, facts):
            key = (finding["rule_code"], finding["doc_a_id"], finding["doc_b_id"],
                   finding["clause_a_id"], finding["clause_b_id"], finding["title"])
            if key in seen:
                continue
            seen.add(key)
            findings.append(finding)
    findings.sort(key=lambda f: (_SEVERITY_ORDER.get(f["severity"], 99), f["rule_code"], f["title"]))
    return findings


def run_detection(conn) -> dict:
    """탐지 결과를 저장하고 감사 로그와 집계를 반환한다."""
    findings = detect_findings(conn)
    db.replace_auto_findings(conn, findings)
    count = len(findings)
    db.audit(conn, "analysis.run", "findings", "", f"count={count}")
    by_severity = {severity: 0 for severity in ("CRITICAL", "HIGH", "MEDIUM", "LOW")}
    for finding in findings:
        if finding["severity"] in by_severity:
            by_severity[finding["severity"]] += 1
    return {
        "count": count,
        "by_severity": by_severity,
        "by_rule": dict(Counter(f["rule_code"] for f in findings)),
        "findings": db.list_findings(conn),
    }
