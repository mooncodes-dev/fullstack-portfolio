from __future__ import annotations

# 정책 문서 파싱 전용 순수 함수 모듈

import csv
import io
import re
from datetime import datetime

CATEGORIES = [
    "collection", "use", "provision", "outsourcing", "overseas",
    "destruction", "rights", "security", "officer", "contact", "other",
]

CATEGORY_LABELS = {
    "collection": "수집",
    "use": "이용",
    "provision": "제3자 제공",
    "outsourcing": "위탁",
    "overseas": "국외이전",
    "destruction": "파기",
    "rights": "정보주체 권리",
    "security": "안전성 확보",
    "officer": "보호책임자",
    "contact": "연락처",
    "other": "기타",
}

DOC_TYPES = [
    "privacy_policy", "terms", "security_policy",
    "transfer_statement", "other",
]

DOC_TYPE_LABELS = {
    "privacy_policy": "개인정보처리방침",
    "terms": "이용약관",
    "security_policy": "내부 보안규정",
    "transfer_statement": "위탁·국외이전 명세서",
    "other": "기타",
}

TRIGGER_TERMS = [
    "상당한 기간", "일정 기간", "필요한 범위", "경우에 따라",
    "적절한 조치", "적절히", "합리적인 범위", "등 기타", "임의로 정한",
]

SECURITY_MEASURES = [
    "접근 통제", "암호화", "접속기록", "백업", "물리적 조치", "악성프로그램",
]

_CATEGORY_KEYWORDS = {
    "collection": ["수집 항목", "처리 항목", "수집 출처", "수집"],
    "use": ["처리 목적", "수집 목적", "이용 목적", "이용", "활용"],
    "provision": ["제3자 제공", "제3자에게 제공", "제3자", "제공합니다", "제공하지"],
    "outsourcing": ["위탁업체", "수탁자", "위탁", "수탁"],
    "overseas": ["국외 이전", "국외이전", "해외 이전", "해외로 이전", "국외"],
    "destruction": ["파기 절차", "파기 방법", "파기", "삭제"],
    "rights": ["정보주체의 권리", "권리 행사", "삭제 요구", "권리", "열람", "정정", "처리정지"],
    "security": ["안전성", "접근 통제", "접근권한", "암호화", "접속기록", "백업", "물리적 조치", "악성프로그램", "보안"],
    "officer": ["개인정보 보호책임자", "보호책임자", "책임자"],
    "contact": ["고충처리", "연락처", "담당부서", "문의", "고충", "민원"],
    "other": [],
}

YEAR_RE = re.compile(r"(\d+)\s*년")
MONTH_RE = re.compile(r"(\d+)\s*개월")
WEEK_RE = re.compile(r"(\d+)\s*주")
DAY_RE = re.compile(r"(\d+)\s*일")

ARTICLE_KO_RE = re.compile(
    r"^\s{0,3}#{0,6}\s*(제\s*(\d+)\s*조(?:\s*의\s*(\d+))?)\s*(?:[:(（]\s*([^)）:]+?)\s*[)）]?)?\s*$"
)
ARTICLE_EN_RE = re.compile(
    r"^\s{0,3}#{0,6}\s*(Article\s+(\d+)(?:\s*[-.]\s*(\d+))?)\s*(?:[:(（]\s*([^)）:]+?)\s*[)）]?)?\s*$",
    re.IGNORECASE,
)

RETENTION_PERIOD_RE = re.compile(
    r"(\d+\s*년(?:\s*\d+\s*개월)?|\d+\s*개월|\d+\s*주|\d+\s*일)"
)
_PERIOD_EXPR_RE = re.compile(
    r"\d+\s*(?:년|개월|일|주)(?:\s*\d+\s*(?:개월|일))?"
)
_RETENTION_CONTEXT_RE = re.compile(
    r"보유\s*기간|보존\s*기간|보관\s*기간|보유|보존|보관|탈퇴\s*후|종료\s*후"
)
_SENTENCE_RE = re.compile(r"[^.!?\n]+(?:[.!?]+|$)")

_CSV_ALIASES = {
    "doc_code": ["문서코드", "doc_code", "코드"],
    "title": ["제목", "title"],
    "doc_type": ["유형", "doc_type", "문서유형"],
    "version": ["버전", "version"],
    "effective_date": ["시행일", "effective_date"],
    "revision_date": ["개정일", "revision_date"],
    "owner_dept": ["담당부서", "owner_dept"],
    "contact": ["연락처", "contact"],
    "raw_text": ["본문", "raw_text", "content", "body"],
}


def normalize_text(text: str) -> str:
    # 줄바꿈과 행 끝 공백을 정규화한다.
    text = str(text or "").replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in text.split("\n")]
    result: list[str] = []
    blank = 0
    for line in lines:
        if line.strip():
            blank = 0
            result.append(line)
        else:
            blank += 1
            if blank <= 2:
                result.append("")
    return "\n".join(result).strip("\n")


def decode_text(data: bytes) -> str:
    # BOM·UTF-8·CP949·EUC-KR 순으로 디코딩을 시도한다.
    if isinstance(data, str):
        return normalize_text(data)
    for encoding in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            return normalize_text(data.decode(encoding))
        except (UnicodeDecodeError, LookupError):
            continue
    return normalize_text(data.decode("euc-kr", errors="replace"))


def detect_format(filename: str, text: str) -> str:
    name = str(filename or "").lower()
    if name.endswith(".csv"):
        return "csv"
    if name.endswith((".md", ".markdown")):
        return "markdown"
    aliases = [alias for values in _CSV_ALIASES.values() for alias in values]
    for line in str(text or "").splitlines():
        if line.strip():
            if "," in line and sum(1 for alias in aliases if alias in line) >= 2:
                return "csv"
            break
    if re.search(r"(?m)^#{1,6}\s+", str(text or "")):
        return "markdown"
    return "text"


def period_to_months(text: str) -> int | None:
    # 기간 표현을 개월 수로 변환한다.
    value = str(text or "")
    total = 0
    found = False
    match = YEAR_RE.search(value)
    if match:
        total += int(match.group(1)) * 12
        found = True
    match = MONTH_RE.search(value)
    if match:
        total += int(match.group(1))
        found = True
    if found:
        return total
    match = WEEK_RE.search(value)
    if match:
        return max(1, round(int(match.group(1)) * 7 / 30))
    match = DAY_RE.search(value)
    if match:
        return max(1, round(int(match.group(1)) / 30))
    return None


def classify_clause(heading: str, body: str) -> str:
    # 제목 키워드는 2점, 본문 키워드는 1점으로 계산한다.
    heading = str(heading or "")
    body = str(body or "")
    best = "other"
    best_score = 0
    for category in CATEGORIES:
        score = 0
        for keyword in _CATEGORY_KEYWORDS.get(category, []):
            if keyword in heading:
                score += 2
            elif keyword in body:
                score += 1
        if score > best_score:
            best = category
            best_score = score
    return best if best_score else "other"


def parse_article_heading(line: str) -> dict | None:
    text = str(line or "")
    match = ARTICLE_KO_RE.match(text)
    if match:
        article_no = int(match.group(2))
        sub_no = int(match.group(3) or 0)
        clause_no = f"제{article_no}조" + (f"의{sub_no}" if sub_no else "")
        return {
            "clause_no": clause_no,
            "article_no": article_no,
            "sub_no": sub_no,
            "heading": (match.group(4) or "").strip(),
        }
    match = ARTICLE_EN_RE.match(text)
    if match:
        article_no = int(match.group(2))
        sub_no = int(match.group(3) or 0)
        clause_no = f"Article {article_no}" + (f"-{sub_no}" if sub_no else "")
        return {
            "clause_no": clause_no,
            "article_no": article_no,
            "sub_no": sub_no,
            "heading": (match.group(4) or "").strip(),
        }
    return None


def _make_clause(clause_key: str, clause_no: str, article_no: int,
                 heading: str, body: str, order_index: int,
                 category: str | None = None) -> dict:
    body = normalize_text(body)
    return {
        "clause_key": clause_key,
        "clause_no": clause_no,
        "article_no": article_no,
        "heading": heading,
        "body": body,
        "order_index": order_index,
        "category": category if category is not None else classify_clause(heading, body),
        "word_count": len(body.split()),
    }


def split_clauses(text: str) -> list[dict]:
    # 조항 제목을 기준으로 본문을 분할한다.
    normalized = normalize_text(text)
    if not normalized:
        return []
    lines = normalized.split("\n")
    headings = [(i, parse_article_heading(line)) for i, line in enumerate(lines)]
    headings = [(i, item) for i, item in headings if item is not None]

    clauses: list[dict] = []
    used: dict[str, int] = {}

    def unique_key(key: str) -> str:
        count = used.get(key, 0) + 1
        used[key] = count
        return key if count == 1 else f"{key} ({count})"

    if not headings:
        paragraphs = [p.strip() for p in re.split(r"\n\s*\n", normalized) if p.strip()]
        for index, paragraph in enumerate(paragraphs):
            key = unique_key(f"문단 {index + 1}")
            clauses.append(_make_clause(key, "", 0, "", paragraph, index))
        return clauses

    first_index = headings[0][0]
    preamble = normalize_text("\n".join(lines[:first_index]))
    # 문서 제목 한 줄만 있는 전문은 별도 조항으로 만들지 않는다.
    preamble_lines = [line for line in preamble.split("\n") if line.strip()]
    if preamble and not (len(preamble_lines) == 1 and preamble_lines[0].lstrip().startswith("#")):
        clauses.append(_make_clause("전문", "전문", 0, "전문", preamble, 0, "other"))
        used["전문"] = 1

    for pos, (line_index, heading_info) in enumerate(headings):
        end = headings[pos + 1][0] if pos + 1 < len(headings) else len(lines)
        body = "\n".join(lines[line_index + 1:end])
        clause_no = heading_info["clause_no"]
        clauses.append(_make_clause(
            unique_key(clause_no), clause_no, heading_info["article_no"],
            heading_info["heading"], body, len(clauses),
        ))
    return clauses


def _sentences(text: str) -> list[str]:
    sentences = []
    for line in str(text or "").split("\n"):
        for match in _SENTENCE_RE.finditer(line):
            sentence = match.group(0).strip()
            if sentence:
                sentences.append(sentence)
    return sentences


def find_retention_terms(text: str, clauses: list[dict] | None = None) -> list[dict]:
    # 보유·보존·보관 문맥이 있는 조항에서 기간 표현을 찾는다.
    if clauses is None:
        clauses = split_clauses(text)
    results: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for clause in clauses:
        body = str(clause.get("body") or "")
        heading = str(clause.get("heading") or "")
        if not _RETENTION_CONTEXT_RE.search(heading + "\n" + body):
            continue
        for sentence in _sentences(body):
            if not _RETENTION_CONTEXT_RE.search(sentence) and not _RETENTION_CONTEXT_RE.search(heading):
                continue
            phrases = [m.group(0).strip() for m in _PERIOD_EXPR_RE.finditer(sentence)]
            if not phrases:
                phrases = [term for term in TRIGGER_TERMS if term in sentence]
            for phrase in phrases:
                months = period_to_months(phrase)
                if months is None and phrase in TRIGGER_TERMS:
                    # 모호 표현만 있는 경우는 기간 사실로 반환하지 않는다.
                    continue
                snippet = sentence[:160]
                key = (phrase, str(clause.get("clause_key") or ""), snippet)
                if key in seen:
                    continue
                seen.add(key)
                results.append({
                    "phrase": phrase,
                    "months": months,
                    "clause_key": str(clause.get("clause_key") or ""),
                    "snippet": snippet,
                })
    return results


def _destruction_value(sentence: str) -> str:
    patterns = [
        r"복구 불가능한 방법으로 즉시 파기",
        r"만료 즉시 파기",
        r"\d+\s*일\s*이내\s*파기",
        r"\d+\s*(?:년|개월|주|일)\s*(?:이내|후|경과 후)\s*파기",
        r"지체 없이 파기",
        r"즉시 파기",
        r"기간 경과 후 파기",
        r"경과 후 파기",
    ]
    for pattern in patterns:
        match = re.search(pattern, sentence)
        if match:
            return re.sub(r"\s+", " ", match.group(0)).strip()
    return ""


def _officer_value(sentence: str) -> str:
    match = re.search(
        r"보호책임자(?:는|로|를|가|의)?\s*(?:으로|로|[:：])?\s*([가-힣A-Za-z0-9]{1,12}?(?:팀장|실장|부장|과장|담당관))",
        sentence,
    )
    if match:
        return match.group(1)
    match = re.search(
        r"([가-힣A-Za-z0-9]{1,12}?(?:팀장|실장|부장|과장|담당관))\s*(?:을|를|이|으로)?\s*(?:지정|임명)",
        sentence,
    )
    if match:
        return match.group(1)
    match = re.search(r"보호책임자\s*[:：]\s*([가-힣]{2,10})", sentence)
    if match:
        return match.group(1)
    return ""


def _contact_value(sentence: str) -> str:
    number = re.search(r"1588-\d{4}|0\d{1,2}-\d{3,4}-\d{4}", sentence)
    if not number:
        return ""
    dept = re.search(r"([가-힣A-Za-z0-9]{1,10}(?:팀|실|센터))", sentence)
    if dept:
        return f"{dept.group(1)} {number.group(0)}"
    return number.group(0)


def extract_facts(text: str, clauses: list[dict] | None = None) -> list[dict]:
    # 조항 단위로 사실 항목을 추출하고 중복을 제거한다.
    if clauses is None:
        clauses = split_clauses(text)
    order = [
        "retention", "third_party", "overseas", "outsourcing", "destruction",
        "officer", "contact", "vague", "collection_source", "security",
    ]
    collected: list[tuple[int, int, dict]] = []
    seen: set[tuple[str, str, str]] = set()
    sequence = 0

    def add(fact_type: str, value: str, clause_key: str, snippet: str) -> None:
        nonlocal sequence
        value = str(value or "").strip()
        if not value:
            return
        key = (fact_type, value, clause_key)
        if key in seen:
            return
        seen.add(key)
        collected.append((order.index(fact_type), sequence, {
            "fact_type": fact_type,
            "value": value,
            "clause_key": clause_key,
            "snippet": str(snippet or "").strip()[:200],
        }))
        sequence += 1

    for item in find_retention_terms(text, clauses):
        add("retention", item["phrase"], item["clause_key"], item["snippet"])

    negative_re = re.compile(r"제3자에게\s*제공하지\s*(?:않|아니)|제3자\s*제공\s*없음|제공하지\s*아니|제공하고\s*있지\s*않")
    provided_re = re.compile(r"제3자에게\s*제공|제3자\s*제공|제휴사.*제공|제공합니다")

    for clause in clauses:
        clause_key = str(clause.get("clause_key") or "")
        body = str(clause.get("body") or "")
        heading = str(clause.get("heading") or "")
        for sentence in _sentences(body):
            if negative_re.search(sentence):
                add("third_party", "none", clause_key, sentence)
            elif provided_re.search(sentence):
                add("third_party", "provided", clause_key, sentence)
            if re.search(r"국외\s*이전|국외이전|해외\s*이전|해외로\s*이전", sentence):
                if not re.search(r"(?:국외|해외)(?:로)?\s*이전(?:을|를|은|는)?\s*(?:하지|하지\s*않|하고\s*있지\s*않)|이전하지\s*(?:않|아니)|국외\s*이전(?:은|이)?\s*없", sentence):
                    add("overseas", "present", clause_key, sentence)
            if re.search(r"위탁|수탁자", sentence):
                if not re.search(r"위탁(?:을|를|은|는)?\s*(?:하지|하지\s*않|하고\s*있지\s*않)|위탁(?:은|이)?\s*없|수탁자(?:가|는)?\s*없", sentence):
                    add("outsourcing", "present", clause_key, sentence)
            if "파기" in sentence:
                destruction = _destruction_value(sentence)
                if destruction:
                    add("destruction", destruction, clause_key, sentence)
            if "보호책임자" in sentence or "보호책임자" in heading:
                if "보호책임자" in sentence:
                    officer = _officer_value(sentence)
                    if officer:
                        add("officer", officer, clause_key, sentence)
            if re.search(r"연락처|고충처리|문의", sentence):
                contact = _contact_value(sentence)
                if contact:
                    add("contact", contact, clause_key, sentence)
            for term in TRIGGER_TERMS:
                if term in sentence:
                    add("vague", term, clause_key, sentence)
            if re.search(r"수집\s*출처|제3자로부터|제공받는", sentence):
                add("collection_source", "present", clause_key, sentence)
            for measure in SECURITY_MEASURES:
                if measure in sentence:
                    add("security", measure, clause_key, sentence)

    collected.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in collected]


def infer_doc_type(title: str, filename: str = "") -> str:
    # 제목을 우선하고, 없으면 파일명으로 문서 유형을 판정한다.
    for source in (str(title or ""), str(filename or "")):
        value = source.lower()
        if not value.strip():
            continue
        if "개인정보처리방침" in value or "privacy" in value:
            return "privacy_policy"
        if "이용약관" in value or "약관" in value or "terms" in value:
            return "terms"
        if "보안규정" in value or "보안정책" in value or "security" in value:
            return "security_policy"
        if "위탁" in value or "국외이전" in value or "이전 명세" in value or "transfer" in value:
            return "transfer_statement"
    return "other"


def _extract_date(text: str, label: str) -> str:
    match = re.search(
        rf"{label}\s*[:：]?\s*(\d{{4}})-(\d{{1,2}})-(\d{{1,2}})", text
    )
    if not match:
        match = re.search(
            rf"{label}\s*[:：]?\s*(\d{{4}})년\s*(\d{{1,2}})월\s*(\d{{1,2}})일", text
        )
    if not match:
        return ""
    try:
        return datetime(int(match.group(1)), int(match.group(2)), int(match.group(3))).strftime("%Y-%m-%d")
    except ValueError:
        return ""


def _clean_title(value: str) -> str:
    value = re.sub(r"^\s*#{1,6}\s*", "", str(value or ""))
    value = value.replace("**", "").replace("__", "").strip(" \t#")
    return value.strip()


def parse_document(filename: str, text: str, meta: dict | None = None) -> dict:
    # 메타 값을 우선해 문서·조항·사실을 구성한다.
    meta = dict(meta or {})
    raw_text = normalize_text(text)
    clauses = split_clauses(raw_text)
    facts = extract_facts(raw_text, clauses)

    title = _clean_title(str(meta.get("title") or ""))
    if not title:
        match = re.search(r"(?m)^#\s+(.+)$", raw_text)
        if match:
            title = _clean_title(match.group(1))
    if not title:
        for line in raw_text.split("\n"):
            if line.strip():
                title = _clean_title(line)
                break
    if not title and filename:
        title = re.sub(r"\.[^.]+$", "", str(filename).replace("\\", "/").split("/")[-1])
    if not title:
        title = "제목 없음"

    doc_type = str(meta.get("doc_type") or "")
    if doc_type not in DOC_TYPES:
        doc_type = infer_doc_type(title, filename)

    version = str(meta.get("version") or "").strip()
    if not version:
        match = re.search(r"(?:버전|Version|version)\s*[:：]?\s*v?(\d+\.\d+(?:\.\d+)?)", raw_text)
        if not match:
            match = re.search(r"\bv(\d+\.\d+(?:\.\d+)?)\b", raw_text, re.IGNORECASE)
        version = f"v{match.group(1)}" if match else "1.0"

    effective_date = str(meta.get("effective_date") or "") or _extract_date(raw_text, "시행일")
    revision_date = str(meta.get("revision_date") or "") or _extract_date(raw_text, "개정일")

    owner_dept = str(meta.get("owner_dept") or "").strip()
    if not owner_dept:
        match = re.search(r"담당\s*부서\s*[:：]?\s*([가-힣A-Za-z0-9]+(?:팀|실|부서|센터))", raw_text)
        owner_dept = match.group(1) if match else ""

    contact = str(meta.get("contact") or "").strip()
    if not contact:
        match = re.search(r"연락처\s*[:：]?\s*([^\n,.]+)", raw_text)
        if match:
            contact = _contact_value("연락처 " + match.group(1))
        else:
            match = re.search(r"1588-\d{4}", raw_text)
            contact = match.group(0) if match else ""

    status = str(meta.get("status") or "active")
    if status not in ("active", "draft", "archived"):
        status = "active"

    document = {
        "doc_code": str(meta.get("doc_code") or ""),
        "title": title,
        "doc_type": doc_type,
        "version": version,
        "effective_date": effective_date,
        "revision_date": revision_date,
        "owner_dept": owner_dept,
        "contact": contact,
        "raw_text": raw_text,
        "char_count": len(raw_text),
        "clause_count": len(clauses),
        "status": status,
        "source_filename": str(filename or ""),
    }
    return {"document": document, "clauses": clauses, "facts": facts}


def parse_documents_csv(text: str) -> tuple[list[dict], list[str]]:
    # 헤더 별칭을 표준 키로 매핑해 문서 행을 반환한다.
    # CSV 전체에 normalize_text를 적용하지 않는다(따옴표 셀 내부 개행·공백 보존).
    raw = str(text or "")
    if raw.startswith("\ufeff"):
        raw = raw[1:]
    if not raw.strip():
        return [], ["CSV 헤더가 없습니다."]
    try:
        dialect = csv.Sniffer().sniff(raw[:4096], delimiters=",\t;|")
    except csv.Error:
        dialect = csv.excel
    reader = csv.reader(io.StringIO(raw), dialect)
    rows = list(reader)
    if not rows:
        return [], ["CSV 헤더가 없습니다."]

    alias_to_key = {
        alias.lower(): key
        for key, aliases in _CSV_ALIASES.items()
        for alias in aliases
    }
    header_map: dict[int, str] = {}
    for index, header in enumerate(rows[0]):
        key = alias_to_key.get(str(header or "").strip().lower())
        if key:
            header_map[index] = key

    errors: list[str] = []
    if "title" not in header_map.values():
        errors.append("CSV 헤더에 제목이 없습니다.")
    if "raw_text" not in header_map.values():
        errors.append("CSV 헤더에 본문이 없습니다.")
    if errors:
        return [], errors

    result: list[dict] = []
    for row_number, row in enumerate(rows[1:], start=2):
        if not row or not any(str(cell or "").strip() for cell in row):
            continue
        item = {key: "" for key in _CSV_ALIASES}
        for index, key in header_map.items():
            if index < len(row):
                value = str(row[index] or "").strip()
                if key == "raw_text":
                    value = normalize_text(value)
                item[key] = value
        if not item["title"]:
            errors.append(f"행 {row_number}: 제목 누락")
            continue
        if not item["raw_text"]:
            errors.append(f"행 {row_number}: 본문 누락")
            continue
        result.append(item)
    return result, errors
