"""Rule-based account classification and double-entry journal proposal.

Deterministic by design: the same input, rule set and override table
always yield the same classification. No external AI call is involved.
Every result carries the matched rule, score and a human-readable reason
so a reviewer can audit the suggestion.
"""
from __future__ import annotations

import json
import unicodedata

# ---------------------------------------------------------------------------
# Chart of accounts (product default; map to the customer's ERP chart later)
# ---------------------------------------------------------------------------
ACCOUNTS = {
    "101": {"name": "현금", "category": "asset", "vat": "NONE"},
    "103": {"name": "보통예금", "category": "asset", "vat": "NONE"},
    "135": {"name": "부가세대급금", "category": "asset", "vat": "NONE"},
    "212": {"name": "비품", "category": "asset", "vat": "DEDUCT"},
    "253": {"name": "미지급금", "category": "liability", "vat": "NONE"},
    "254": {"name": "예수금(원천세)", "category": "liability", "vat": "NONE"},
    "255": {"name": "부가세예수금", "category": "liability", "vat": "NONE"},
    "801": {"name": "급여", "category": "expense", "vat": "NONE"},
    "802": {"name": "잡급", "category": "expense", "vat": "NONE"},
    "811": {"name": "복리후생비", "category": "expense", "vat": "DEDUCT"},
    "812": {"name": "여비교통비", "category": "expense", "vat": "DEDUCT"},
    "813": {"name": "기업업무추진비", "category": "expense", "vat": "NON_DEDUCT"},
    "814": {"name": "통신비", "category": "expense", "vat": "DEDUCT"},
    "815": {"name": "수도광열비", "category": "expense", "vat": "DEDUCT"},
    "816": {"name": "세금과공과", "category": "expense", "vat": "NONE"},
    "818": {"name": "도서인쇄비", "category": "expense", "vat": "DEDUCT"},
    "819": {"name": "지급임차료", "category": "expense", "vat": "DEDUCT"},
    "820": {"name": "수선비", "category": "expense", "vat": "DEDUCT"},
    "821": {"name": "보험료", "category": "expense", "vat": "NONE"},
    "822": {"name": "차량유지비", "category": "expense", "vat": "REVIEW"},
    "824": {"name": "운반비", "category": "expense", "vat": "DEDUCT"},
    "825": {"name": "교육훈련비", "category": "expense", "vat": "DEDUCT"},
    "826": {"name": "외주용역비", "category": "expense", "vat": "DEDUCT"},
    "830": {"name": "소모품비", "category": "expense", "vat": "DEDUCT"},
    "831": {"name": "지급수수료", "category": "expense", "vat": "DEDUCT"},
    "833": {"name": "광고선전비", "category": "expense", "vat": "DEDUCT"},
    "839": {"name": "기타비용", "category": "expense", "vat": "REVIEW"},
}

VAT_LABELS = {
    "DEDUCT": "공제 후보",
    "NON_DEDUCT": "불공제 후보",
    "REVIEW": "검토 필요",
    "NONE": "부가세 없음",
}

VAT_ACCOUNT = "135"
UNCLASSIFIED_CODE = "839"
CREDIT_CARD_PAYABLE = "253"
BANK_ACCOUNT = "103"

# ---------------------------------------------------------------------------
# Built-in deterministic rules
# ---------------------------------------------------------------------------
DEFAULT_RULES = [
    {"id": "R-253", "account_code": "253", "account_name": "미지급금", "priority": 99,
     "keywords": ["카드대금", "신용카드대금", "법인카드대금", "카드청구"], "excludes": []},
    {"id": "R-254", "account_code": "254", "account_name": "예수금(원천세)", "priority": 99,
     "keywords": ["원천세", "원천징수"], "excludes": []},
    {"id": "R-801", "account_code": "801", "account_name": "급여", "priority": 98,
     "keywords": ["급여", "월급", "상여", "급여이체"], "excludes": ["일용", "일당", "알바", "아르바이트"]},
    {"id": "R-802", "account_code": "802", "account_name": "잡급", "priority": 97,
     "keywords": ["일당", "일용", "아르바이트", "알바", "현장인건비"], "excludes": []},
    {"id": "R-101", "account_code": "101", "account_name": "현금", "priority": 96,
     "keywords": ["현금인출", "현금 인출", "atm", "현금출금"], "excludes": []},
    {"id": "R-813", "account_code": "813", "account_name": "기업업무추진비", "priority": 80,
     "keywords": ["접대", "골프", "스크린골프", "룸살롱", "단란주점", "유흥", "노래방", "호프", "이자카야",
                  "바베큐", "호텔", "연회", "축의금", "조의금", "부의금", "경조사", "화환", "선물세트",
                  "상품권", "와인", "양주"], "excludes": []},
    {"id": "R-822", "account_code": "822", "account_name": "차량유지비", "priority": 72,
     "keywords": ["주유", "주유소", "s-oil", "gs칼텍스", "오일뱅크", "현대오일", "세차", "엔진오일",
                  "타이어", "정비", "블루핸즈", "스피드메이트", "주차", "자동차보험", "카워시"], "excludes": []},
    {"id": "R-811", "account_code": "811", "account_name": "복리후생비", "priority": 65,
     "keywords": ["스타벅스", "커피", "카페", "투썸", "이디야", "메가커피", "식대", "중식", "석식",
                  "구내식당", "간식", "다과", "회식", "생수", "정수기", "휴게실", "사내행사", "케이터링",
                  "도시락", "식당", "편의점", "gs25", "세븐일레븐", "cu편의점"], "excludes": ["접대"]},
    {"id": "R-821", "account_code": "821", "account_name": "보험료", "priority": 64,
     "keywords": ["화재보험", "배상책임", "손해보험", "보험료"], "excludes": ["자동차보험", "4대보험", "국민연금", "건강보험", "고용보험", "산재보험"]},
    {"id": "R-812", "account_code": "812", "account_name": "여비교통비", "priority": 60,
     "keywords": ["택시", "카카오t", "우버", "ktx", "srt", "코레일", "철도", "항공", "대한항공", "제주항공",
                  "버스", "고속버스", "렌터카", "공항", "출장", "통행료", "하이패스", "숙박", "모텔", "리조트"], "excludes": []},
    {"id": "R-814", "account_code": "814", "account_name": "통신비", "priority": 60,
     "keywords": ["skt", "kt", "lgu+", "lg유플러스", "유플러스", "통신", "휴대폰", "핸드폰", "인터넷", "브로드밴드", "알뜰폰"], "excludes": []},
    {"id": "R-815", "account_code": "815", "account_name": "수도광열비", "priority": 60,
     "keywords": ["한국전력", "한전", "전기요금", "도시가스", "가스요금", "수도요금", "상하수도", "수도광열"], "excludes": []},
    {"id": "R-819", "account_code": "819", "account_name": "지급임차료", "priority": 60,
     "keywords": ["임대료", "월세", "임차료", "사무실 임대", "임대"], "excludes": []},
    {"id": "R-212", "account_code": "212", "account_name": "비품", "priority": 60,
     "keywords": ["노트북", "모니터", "사무용의자", "책상", "사무가구", "복합기", "서버", "ups"], "excludes": []},
    {"id": "R-816", "account_code": "816", "account_name": "세금과공과", "priority": 58,
     "keywords": ["국민연금", "건강보험", "고용보험", "산재보험", "4대보험", "지방세", "재산세",
                  "자동차세", "등록면허세", "법인세", "공과금", "면허세"], "excludes": []},
    {"id": "R-818", "account_code": "818", "account_name": "도서인쇄비", "priority": 57,
     "keywords": ["도서", "서적", "교보문고", "예스24", "알라딘", "인쇄", "명함"], "excludes": ["복사용지"]},
    {"id": "R-820", "account_code": "820", "account_name": "수선비", "priority": 57,
     "keywords": ["수리", "수선", "보수", "시설", "복합기 수리", "as접수"], "excludes": []},
    {"id": "R-825", "account_code": "825", "account_name": "교육훈련비", "priority": 57,
     "keywords": ["교육", "세미나", "컨퍼런스", "강의", "연수", "학원", "웨비나", "수강료", "직무교육"], "excludes": ["강연료"]},
    {"id": "R-830", "account_code": "830", "account_name": "소모품비", "priority": 57,
     "keywords": ["문구", "다이소", "사무용품", "복사용지", "토너", "잉크", "소모품", "프린터", "필기", "바인더"], "excludes": []},
    {"id": "R-826", "account_code": "826", "account_name": "외주용역비", "priority": 56,
     "keywords": ["외주", "용역", "프리랜서", "하도급", "디자인", "개발비", "제작비", "번역", "제작대금"], "excludes": []},
    {"id": "R-833", "account_code": "833", "account_name": "광고선전비", "priority": 56,
     "keywords": ["광고", "마케팅", "검색광고", "메타", "페이스북", "인스타", "구글광고", "홍보", "전단",
                  "배너", "프로모션", "판촉"], "excludes": []},
    {"id": "R-824", "account_code": "824", "account_name": "운반비", "priority": 56,
     "keywords": ["택배", "퀵서비스", "퀵", "용달", "화물", "배송", "대한통운", "롯데택배", "한진"], "excludes": []},
    {"id": "R-831", "account_code": "831", "account_name": "지급수수료", "priority": 52,
     "keywords": ["수수료", "세무기장", "기장료", "법무", "변호사", "자문", "컨설팅", "aws", "클라우드",
                  "호스팅", "구독", "라이선스", "소프트웨어", "saas", "렌탈", "플랫폼", "강연"], "excludes": []},
]


def _norm(value: str) -> str:
    return unicodedata.normalize("NFKC", str(value or "")).lower()


def chart_of_accounts() -> list[dict]:
    return [
        {"code": code, "name": meta["name"], "category": meta["category"],
         "vat": meta["vat"], "vat_label": VAT_LABELS[meta["vat"]]}
        for code, meta in ACCOUNTS.items()
    ]


def derived_vat(amount: int) -> int:
    """VAT included in a gross amount (10/110, half-up)."""
    sign = -1 if amount < 0 else 1
    a = abs(int(amount))
    vat = (a * 10 + 55) // 110
    return sign * vat


def _match_rules(haystack: str, rules: list[dict]) -> tuple[dict | None, list[str], float]:
    best_rule = None
    best_score = -1.0
    best_keywords: list[str] = []
    for rule in rules:
        if not rule.get("active", 1):
            continue
        excludes = [str(x).lower() for x in rule.get("excludes", []) if str(x).strip()]
        if any(x in haystack for x in excludes):
            continue
        matched = [k for k in rule.get("keywords", []) if str(k).strip() and str(k).lower() in haystack]
        if not matched:
            continue
        max_len = max(len(k) for k in matched)
        score = float(rule.get("priority", 50)) + min(len(matched), 3) * 3.0 + min(max_len, 8) * 1.5
        if score > best_score:
            best_score = score
            best_rule = rule
            best_keywords = matched
    if best_rule is None:
        return None, [], 0.0
    confidence = 0.50 + 0.06 * min(len(best_keywords), 4) + min(max(len(k) for k in best_keywords), 6) * 0.05
    return best_rule, best_keywords, round(min(confidence, 0.97), 2)


def classify_transaction(txn: dict, rules: list[dict], override_code: str | None = None) -> dict:
    """Return classification for one transaction.

    Output keys: account_code, account_name, vat_treatment, confidence,
    class_reason, rule_id, matched_keywords.
    """
    if txn.get("source") == "bank" and txn.get("direction") == "in":
        return {
            "account_code": None, "account_name": "제외(입금)", "vat_treatment": "NONE",
            "confidence": 0.0, "class_reason": "통장 입금 — 지출 분류 대상 제외",
            "rule_id": None, "matched_keywords": [],
        }
    if txn.get("source") == "invoice" and txn.get("direction") == "in":
        return {
            "account_code": None, "account_name": "제외(매출)", "vat_treatment": "NONE",
            "confidence": 0.0, "class_reason": "매출 세금계산서 — 매입 분석 제외",
            "rule_id": None, "matched_keywords": [],
        }

    if override_code and override_code in ACCOUNTS:
        meta = ACCOUNTS[override_code]
        return {
            "account_code": override_code, "account_name": meta["name"], "vat_treatment": meta["vat"],
            "confidence": 0.99, "class_reason": "담당자 지정/학습 규칙 적용",
            "rule_id": "OVERRIDE", "matched_keywords": [],
        }

    haystack = _norm(f"{txn.get('merchant', '')} {txn.get('memo', '')}")
    rule, keywords, confidence = _match_rules(haystack, rules)
    if rule is None:
        meta = ACCOUNTS[UNCLASSIFIED_CODE]
        return {
            "account_code": UNCLASSIFIED_CODE, "account_name": meta["name"], "vat_treatment": meta["vat"],
            "confidence": 0.30, "class_reason": "키워드 미일치 — 담당자 확인 필요",
            "rule_id": None, "matched_keywords": [],
        }
    meta = ACCOUNTS.get(rule["account_code"], ACCOUNTS[UNCLASSIFIED_CODE])
    return {
        "account_code": rule["account_code"], "account_name": meta["name"], "vat_treatment": meta["vat"],
        "confidence": confidence,
        "class_reason": f"규칙 {rule['id']} 키워드 일치: {', '.join(keywords[:4])}",
        "rule_id": rule["id"], "matched_keywords": keywords,
    }


def build_journal(txn: dict, account_code: str | None, vat_treatment: str) -> tuple[list[dict], int | None, int | None]:
    """Build a proposed double-entry journal.

    Returns (lines, supply_amount, vat_amount).
    """
    amount = int(txn.get("amount") or 0)
    if not account_code or account_code not in ACCOUNTS:
        return [], None, None
    meta = ACCOUNTS[account_code]
    source = txn.get("source")
    description = (txn.get("merchant") or "")[:40]

    given_supply = txn.get("supply_amount")
    given_vat = txn.get("vat_amount")
    has_given_split = (
        given_supply is not None and given_vat is not None and int(given_supply) + int(given_vat) == amount
    )

    if vat_treatment == "DEDUCT":
        if has_given_split:
            vat = int(given_vat)
            supply = int(given_supply)
        else:
            vat = derived_vat(amount)
            supply = amount - vat
    elif vat_treatment in ("NON_DEDUCT", "REVIEW"):
        if has_given_split:
            vat = int(given_vat)
            supply = int(given_supply)
        else:
            vat = derived_vat(amount)
            supply = amount - vat
    else:
        supply, vat = amount, 0

    lines: list[dict] = []

    def add(side: str, code: str, line_amount: int):
        if line_amount == 0:
            return
        lines.append({
            "side": side, "account_code": code,
            "account_name": ACCOUNTS.get(code, {}).get("name", code),
            "amount": int(line_amount), "note": description,
        })

    if account_code == CREDIT_CARD_PAYABLE and source == "bank":
        # Card settlement: debit payable, credit bank.
        add("차변", CREDIT_CARD_PAYABLE, amount)
        add("대변", BANK_ACCOUNT, amount)
        return lines, None, None

    if account_code == BANK_ACCOUNT:
        # Own-account transfer: no P&L entry proposed.
        return [], None, None

    if account_code == "101":
        add("차변", "101", amount)
        add("대변", BANK_ACCOUNT if source == "bank" else CREDIT_CARD_PAYABLE, amount)
        return lines, None, None

    if account_code in ("254", "255"):
        add("차변", account_code, amount)
        add("대변", BANK_ACCOUNT if source == "bank" else CREDIT_CARD_PAYABLE, amount)
        return lines, None, None

    # Expense or asset debit.
    if vat_treatment == "DEDUCT" and vat != 0:
        add("차변", account_code, supply)
        add("차변", VAT_ACCOUNT, vat)
    else:
        add("차변", account_code, amount)
        if vat_treatment == "NON_DEDUCT" and vat != 0:
            # Non-deductible VAT stays in the expense — already in `amount`.
            pass

    credit_account = BANK_ACCOUNT if source == "bank" else CREDIT_CARD_PAYABLE
    add("대변", credit_account, amount)
    return lines, supply, vat


def apply_classification(txn: dict, rules: list[dict], override_code: str | None = None) -> dict:
    """Return a new transaction dict with classification + journal fields filled."""
    result = classify_transaction(txn, rules, override_code)
    lines, supply, vat = build_journal(txn, result["account_code"], result["vat_treatment"])
    out = dict(txn)
    out.update(result)
    out["journal"] = lines
    out["supply_amount"] = supply
    out["vat_amount"] = vat
    return out


def journal_summary(lines: list[dict]) -> str:
    if not lines:
        return "—"
    debit = [l for l in lines if l["side"] == "차변"]
    credit = [l for l in lines if l["side"] == "대변"]
    d = " + ".join(f"{l['account_name']} {l['amount']:,}" for l in debit)
    c = " + ".join(f"{l['account_name']} {l['amount']:,}" for l in credit)
    return f"차) {d} / 대) {c}"
