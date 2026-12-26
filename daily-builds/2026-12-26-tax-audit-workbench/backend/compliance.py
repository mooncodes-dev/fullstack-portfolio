"""VAT / withholding candidate detection and closing checklist.

All outputs are *review candidates* for a VAT/withholding closing review.
They do not constitute tax advice; the final filing decision belongs to
the tax accountant / finance owner.
"""
from __future__ import annotations

from collections import defaultdict

from .classifier import ACCOUNTS, VAT_LABELS

DISCLAIMER = (
    "본 결과는 세무·회계 검토를 보조하는 후보 목록입니다. 부가세 공제·불공제, 원천세 과세 여부, "
    "손금 귀속 등 최종 판단은 거래 사실관계와 최신 법령을 확인한 세무사 또는 회계담당자가 결정해야 합니다. "
    "의제매입세액 공제·간이과세·면세사업 관련 특례는 업종·사업자 유형에 따라 달라지므로 본 도구가 판정하지 않으며, "
    "해당 여부는 세무사 확인이 필요합니다."
)

INCOME_TAX_RATES = {"사업소득": 0.033, "기타소득": 0.088}


def _effective_vat(t: dict) -> tuple[int, int]:
    """Return (supply, vat) for a transaction, deriving from gross when absent."""
    amount = int(t.get("amount") or 0)
    supply = t.get("supply_amount")
    vat = t.get("vat_amount")
    if supply is not None and vat is not None and int(supply) + int(vat) == amount:
        return int(supply), int(vat)
    if supply is not None and vat is not None:
        return int(supply), int(vat)
    v = (abs(amount) * 10 + 55) // 110
    v = -v if amount < 0 else v
    return amount - v, v


def vat_candidates(txns: list[dict], unpaid_invoice_ids: set | None = None) -> list[dict]:
    """VAT review candidates from payment rows (card/bank) plus unpaid invoices.

    Invoice rows already linked to a card/bank payment are skipped to avoid
    double counting the same purchase.
    """
    out = []
    for t in txns:
        if t.get("direction") != "out":
            continue
        if t.get("source") == "invoice":
            if unpaid_invoice_ids is None or t["id"] not in unpaid_invoice_ids:
                continue
        elif t.get("source") not in ("card", "bank"):
            continue
        code = t.get("account_code")
        if not code or code not in ACCOUNTS:
            continue
        meta = ACCOUNTS[code]
        if meta["vat"] == "NONE":
            continue
        supply, vat = _effective_vat(t)
        treatment = meta["vat"]
        notes = {
            "DEDUCT": "매입세액 공제 후보 — 적격증빙·과세사업 관련성 확인",
            "NON_DEDUCT": "기업업무추진비 등 — 매입세액 불공제 후보(관련 비용에 포함)",
            "REVIEW": "차량유지비/미분류 — 비영업용 승용차·업무 관련성에 따라 공제 여부 검토",
        }[treatment]
        if t.get("evidence_type") and "면세" in t["evidence_type"]:
            treatment = "NONE"
            notes = "면세 증빙 — 매입세액 없음"
        out.append({
            "transaction_id": t["id"],
            "txn_date": t["txn_date"],
            "merchant": t["merchant"],
            "account_code": code,
            "account_name": meta["name"],
            "amount": int(t["amount"]),
            "supply_amount": supply,
            "vat_amount": vat,
            "treatment": treatment,
            "treatment_label": VAT_LABELS[treatment],
            "note": notes,
        })
    return out


def withholding_candidates(txns: list[dict]) -> list[dict]:
    out = []
    for t in txns:
        if t.get("direction") != "out" or int(t.get("amount") or 0) <= 0:
            continue
        if t.get("source") not in ("card", "bank"):
            continue
        code = t.get("account_code") or ""
        merchant = t.get("merchant", "")
        text = f"{merchant} {t.get('memo', '')} {t.get('evidence_type', '')}"
        amount = int(t["amount"])
        income_type = None
        rate = None
        note = ""
        if any(tok in text for tok in ("강연", "원고료", "경품", "심사료")):
            income_type, rate = "기타소득", INCOME_TAX_RATES["기타소득"]
            note = "일시적 강연·원고 등 — 필요경비 60% 반영 8.8%(지방소득세 포함) 기준, 과세최저한·실비 확인"
        elif "(개인)" in merchant or "프리랜서" in text:
            income_type, rate = "사업소득", INCOME_TAX_RATES["사업소득"]
            note = "인적용역 사업소득 — 3.3%(지방소득세 포함) 기준, 계속·반복적 용역 여부 확인"
        elif code == "802" or any(tok in text for tok in ("일용", "일당", "아르바이트")):
            income_type, rate = "일용근로", None
            note = "일용근로 — 일급 15만원 공제·6% 세율·55% 세액공제·소액부징수 확인"
        if not income_type:
            continue
        estimated = int(round(amount * rate)) if rate else None
        out.append({
            "transaction_id": t["id"],
            "txn_date": t["txn_date"],
            "merchant": merchant,
            "account_code": code,
            "account_name": t.get("account_name", ""),
            "income_type": income_type,
            "rate": rate,
            "rate_label": f"{rate * 100:.1f}%" if rate else "일용근로 간이세액",
            "base_amount": amount,
            "estimated_tax": estimated,
            "note": note,
        })
    return out


def build_checklist(txns: list[dict], findings: list[dict], reconciliations: list[dict]) -> list[dict]:
    """Build the 10-item closing checklist with data-derived detail text."""
    cards = [t for t in txns if t["source"] == "card"]
    banks = [t for t in txns if t["source"] == "bank"]
    invoices = [t for t in txns if t["source"] == "invoice"]
    dates = sorted(t["txn_date"] for t in txns if t.get("txn_date"))
    period = f"{dates[0]} ~ {dates[-1]}" if dates else "-"

    card_total = sum(t["amount"] for t in cards if t["direction"] == "out" and t["amount"] > 0)
    settle_rec = next((r for r in reconciliations if r["match_type"] == "card_settlement"), None)
    settle_text = settle_rec["detail"] if settle_rec else "카드대금 출금 내역 없음"

    unclassified = [t for t in txns if t.get("account_code") == "839" or (t.get("confidence", 0) and t["confidence"] <= 0.35 and t.get("account_code"))]
    unpaid = [r for r in reconciliations if r["status"] == "UNPAID"]
    no_proof = [r for r in reconciliations if r["status"] == "NO_PROOF"]
    dup_findings = [f for f in findings if f["code"] in ("A06_DUPLICATE_PAYMENT", "A11_DUPLICATE_EVIDENCE")]

    vat = vat_candidates(txns, {r["invoice_txn_id"] for r in reconciliations if r["status"] == "UNPAID" and r.get("invoice_txn_id")})
    wht = withholding_candidates(txns)
    deduct = [v for v in vat if v["treatment"] == "DEDUCT"]
    non_deduct = [v for v in vat if v["treatment"] == "NON_DEDUCT"]
    review = [v for v in vat if v["treatment"] == "REVIEW"]

    negatives = [t for t in txns if t["amount"] < 0]
    asset_txns = [t for t in txns if t.get("account_code") in ("212",) or (t.get("account_code") in ACCOUNTS and ACCOUNTS[t["account_code"]]["category"] == "asset" and t["account_code"] != "135")]
    boundary = [t for t in txns if t["txn_date"] in (dates[0], dates[-1])] if dates else []

    high = [f for f in findings if f["severity"] == "HIGH"]
    high_done = [f for f in high if f.get("status") == "확인완료"]

    def tax_sum(rows):
        return sum(r["estimated_tax"] or 0 for r in rows)

    by_type: dict[str, list] = defaultdict(list)
    for w in wht:
        by_type[w["income_type"]].append(w)
    wht_parts = []
    for k in ("사업소득", "기타소득", "일용근로"):
        if by_type.get(k):
            part = f"{k} {len(by_type[k])}건"
            if tax_sum(by_type[k]):
                part += f"(예상 {tax_sum(by_type[k]):,}원)"
            wht_parts.append(part)
    wht_text = ", ".join(wht_parts) if wht_parts else "감지된 원천세 후보 없음"

    items = [
        ("C01", "자료", "카드·통장·증빙 수집 기간 및 건수 확인",
         f"분석 기간 {period} · 카드 {len(cards)}건 / 통장 {len(banks)}건 / 증빙 {len(invoices)}건 수집."),
        ("C02", "대사", "통장 기초·기말 잔액과 장부 대사",
         f"통장 입금 {sum(t['amount'] for t in banks if t['direction']=='in'):,}원 · 출금 "
         f"{sum(t['amount'] for t in banks if t['direction']=='out'):,}원 — 기초·기말 잔액과 대사하세요."),
        ("C03", "대사", "카드 청구액과 미지급금 잔액 대사",
         settle_text),
        ("C04", "대사", "미분류·미매칭·중복 거래 해소",
         f"미분류 {len(unclassified)}건 · 미결제 증빙 {len(unpaid)}건 · 증빙 미연결 통장지출 {len(no_proof)}건 · "
         f"중복 의심 {len(dup_findings)}건."),
        ("C05", "자료", "취소·환불·수정세금계산서 반영",
         f"음수(취소·환불) 거래 {len(negatives)}건" + (f" — 합계 {sum(t['amount'] for t in negatives):,}원." if negatives else " — 해당 없음.")),
        ("C06", "증빙", "적격증빙 누락 및 예외 근거 확인",
         f"증빙 미수취·미연결 후보 {len([f for f in findings if f['code'] in ('A01_ENTERTAINMENT_PROOF','A08_CASH_NO_RECEIPT','A14_BANK_NO_PROOF')])}건 — "
         "거래별 사유와 예외 근거(소액·비과세 등)를 기록하세요."),
        ("C07", "부가세", "부가세 공제·불공제·공통매입 검토",
         f"공제 후보 {len(deduct)}건(세액 {sum(v['vat_amount'] for v in deduct):,}원) · 불공제 후보 {len(non_deduct)}건"
         f"(세액 {sum(v['vat_amount'] for v in non_deduct):,}원) · 검토 필요 {len(review)}건."),
        ("C08", "원천세", "원천세 및 지급명세서 대상 확인",
         wht_text + "."),
        ("C09", "마감", "자산·선급비용·기간귀속 조정",
         f"자산 계상 후보 {len(asset_txns)}건 · 기간 경계일(첫·마지막 날) 거래 {len(boundary)}건 — 귀속 시기를 확인하세요."),
        ("C10", "마감", "HIGH 처리 사유 기록 및 담당자 승인·마감 잠금",
         f"HIGH 이슈 {len(high)}건 중 확인완료 {len(high_done)}건 / 미처리 {len(high) - len(high_done)}건."),
    ]
    return [
        {"code": c, "category": cat, "title": title, "detail": detail, "sort_order": i + 1}
        for i, (c, cat, title, detail) in enumerate(items)
    ]


def compliance_summary(txns: list[dict], unpaid_invoice_ids: set | None = None) -> dict:
    vat = vat_candidates(txns, unpaid_invoice_ids)
    wht = withholding_candidates(txns)
    return {
        "vat_total_count": len(vat),
        "vat_deduct_count": sum(1 for v in vat if v["treatment"] == "DEDUCT"),
        "vat_deduct_amount": sum(v["vat_amount"] for v in vat if v["treatment"] == "DEDUCT"),
        "vat_non_deduct_count": sum(1 for v in vat if v["treatment"] == "NON_DEDUCT"),
        "vat_non_deduct_amount": sum(v["vat_amount"] for v in vat if v["treatment"] == "NON_DEDUCT"),
        "vat_review_count": sum(1 for v in vat if v["treatment"] == "REVIEW"),
        "withholding_count": len(wht),
        "withholding_estimated_tax": sum(w["estimated_tax"] or 0 for w in wht),
        "withholding_by_type": {
            k: sum(1 for w in wht if w["income_type"] == k) for k in ("사업소득", "기타소득", "일용근로")
        },
    }
