"""Three-way reconciliation and audit risk signal detection.

Pure functions operating on normalized transaction dicts, so the whole
engine can be unit-tested without a database. Deterministic: same input
produces the same reconciliations and findings (stable IDs).

Signals are *review candidates*, not determinations of tax violations.
"""
from __future__ import annotations

import hashlib
import statistics
from collections import defaultdict
from datetime import date

from .parsers import merchant_similarity

SEVERITY_POINTS = {"HIGH": 25, "MEDIUM": 10, "LOW": 3}
SEVERITY_ORDER = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}

# 참고용 2026년 공휴일(대체공휴일 포함 근사). 실제 마감 시 최신 고시 확인 필요.
KR_HOLIDAYS = {
    "2026-01-01": "신정",
    "2026-02-16": "설날 연휴", "2026-02-17": "설날", "2026-02-18": "설날 연휴",
    "2026-03-01": "삼일절", "2026-03-02": "삼일절 대체공휴일",
    "2026-05-05": "어린이날", "2026-05-24": "부처님오신날", "2026-05-25": "부처님오신날 대체공휴일",
    "2026-06-06": "현충일", "2026-08-15": "광복절",
    "2026-09-24": "추석 연휴", "2026-09-25": "추석", "2026-09-26": "추석 연휴",
    "2026-10-03": "개천절", "2026-10-09": "한글날", "2026-12-25": "성탄절",
}

WEEKDAY_KR = ["월", "화", "수", "목", "금", "토", "일"]

# Payroll, tax, insurance, card settlement and cash movements are not
# treated as "expense requiring vendor invoice".
NON_VENDOR_ACCOUNTS = {"253", "254", "101", "801", "802", "816", "821"}


def _fid(prefix: str, *parts) -> str:
    raw = "|".join(str(p) for p in parts)
    return prefix + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12].upper()


def day_type(iso_date: str) -> tuple[bool, str]:
    """Return (is_non_working_day, label)."""
    try:
        d = date.fromisoformat(iso_date)
    except ValueError:
        return False, ""
    if iso_date in KR_HOLIDAYS:
        return True, f"공휴일({KR_HOLIDAYS[iso_date]})"
    wd = d.weekday()
    if wd >= 5:
        return True, f"{WEEKDAY_KR[wd]}요일"
    return False, ""


def _days_between(a: str, b: str) -> int:
    try:
        return abs((date.fromisoformat(a) - date.fromisoformat(b)).days)
    except ValueError:
        return 999


def _minutes_between(a_time: str, b_time: str) -> int | None:
    if not a_time or not b_time:
        return None
    try:
        ah, am = int(a_time[:2]), int(a_time[3:5])
        bh, bm = int(b_time[:2]), int(b_time[3:5])
    except (ValueError, IndexError):
        return None
    return abs((ah * 60 + am) - (bh * 60 + bm))


# ---------------------------------------------------------------------------
# Three-way reconciliation
# ---------------------------------------------------------------------------
def _score_pair(a: dict, b: dict) -> tuple[int, dict] | None:
    """Score a candidate pair. Returns (score, info) or None if implausible."""
    amt_a, amt_b = abs(int(a["amount"])), abs(int(b["amount"]))
    diff_days = _days_between(a["txn_date"], b["txn_date"])
    if diff_days > 7:
        return None
    sim = merchant_similarity(a.get("merchant_key", ""), b.get("merchant_key", ""))
    amount_equal = amt_a == amt_b
    amount_near = abs(amt_a - amt_b) <= max(10, int(0.01 * max(amt_a, amt_b)))
    same_biz = bool(a.get("biz_no")) and a.get("biz_no") == b.get("biz_no")
    same_approval = bool(a.get("approval_no")) and a.get("approval_no") == b.get("approval_no")
    same_evidence = bool(a.get("evidence_no")) and a.get("evidence_no") == b.get("evidence_no")

    plausible = (
        (amount_equal and diff_days <= 3)
        or (sim >= 0.45 and diff_days <= 5)
        or same_approval
        or same_evidence
        or (same_biz and diff_days <= 5 and (amount_equal or amount_near))
    )
    if not plausible:
        return None

    score = 0
    if same_approval or same_evidence:
        score += 30
    if same_biz:
        score += 25
    if amount_equal:
        score += 40
    elif amount_near:
        score += 20
    else:
        score += 12
    if diff_days == 0:
        score += 20
    elif diff_days <= 2:
        score += 14
    elif diff_days <= 5:
        score += 8
    else:
        score += 3
    if sim >= 0.99:
        score += 15
    elif sim >= 0.7:
        score += 10
    elif sim >= 0.45:
        score += 5

    if not amount_equal:
        status = "AMT_DIFF"
    elif diff_days > 3:
        status = "DATE_DIFF"
    elif score >= 75:
        status = "MATCHED"
    else:
        status = "REVIEW"
    info = {
        "score": score, "amount_diff": amt_a - amt_b, "date_diff": diff_days,
        "status": status, "sim": sim,
    }
    return score, info


def match_lists(a_list: list[dict], b_list: list[dict]) -> tuple[list[dict], list[dict], list[dict]]:
    """Greedy one-to-one best-match assignment between two transaction lists."""
    candidates = []
    for i, a in enumerate(a_list):
        for j, b in enumerate(b_list):
            scored = _score_pair(a, b)
            if scored:
                score, info = scored
                candidates.append((score, i, j, info))
    candidates.sort(key=lambda x: (-x[0], x[1], x[2]))
    used_a, used_b = set(), set()
    pairs = []
    for score, i, j, info in candidates:
        if i in used_a or j in used_b:
            continue
        used_a.add(i)
        used_b.add(j)
        pairs.append({"a": a_list[i], "b": b_list[j], **info})
    unmatched_a = [a for i, a in enumerate(a_list) if i not in used_a]
    unmatched_b = [b for j, b in enumerate(b_list) if j not in used_b]
    return pairs, unmatched_a, unmatched_b


def run_reconciliation(txns: list[dict]) -> list[dict]:
    """Build all reconciliation records for a workspace."""
    records: list[dict] = []
    card_out = [t for t in txns if t["source"] == "card" and t["direction"] == "out" and t["amount"] > 0]
    bank_out = [t for t in txns if t["source"] == "bank" and t["direction"] == "out" and t["amount"] > 0]
    invoices = [t for t in txns if t["source"] == "invoice" and t["direction"] == "out" and abs(t["amount"]) > 0]

    # 1) Card <-> invoice
    pairs, unmatched_card, unmatched_invoice = match_lists(card_out, invoices)
    for p in pairs:
        records.append({
            "id": _fid("RC-", "card_invoice", p["a"]["id"], p["b"]["id"]),
            "match_type": "card_invoice", "status": p["status"],
            "card_txn_id": p["a"]["id"], "bank_txn_id": None, "invoice_txn_id": p["b"]["id"],
            "detail": _pair_detail(p["a"], p["b"], p.get("sim", 0)),
            "amount_diff": p["amount_diff"], "date_diff": p["date_diff"], "score": p["score"],
        })

    # 2) Bank <-> invoice (exclude card settlement and tax/cash rows)
    bank_for_invoice = [t for t in bank_out if t.get("account_code") not in ("253", "254", "101")]
    b_pairs, unmatched_bank, unmatched_invoice2 = match_lists(bank_for_invoice, unmatched_invoice)
    for p in b_pairs:
        records.append({
            "id": _fid("RC-", "bank_invoice", p["a"]["id"], p["b"]["id"]),
            "match_type": "bank_invoice", "status": p["status"],
            "card_txn_id": None, "bank_txn_id": p["a"]["id"], "invoice_txn_id": p["b"]["id"],
            "detail": _pair_detail(p["a"], p["b"], p.get("sim", 0)),
            "amount_diff": p["amount_diff"], "date_diff": p["date_diff"], "score": p["score"],
        })

    # 3) Unmatched invoices -> UNPAID
    for inv in unmatched_invoice2:
        records.append({
            "id": _fid("RC-", "unpaid", inv["id"]),
            "match_type": "unmatched_invoice", "status": "UNPAID",
            "card_txn_id": None, "bank_txn_id": None, "invoice_txn_id": inv["id"],
            "detail": f"증빙 {inv.get('evidence_no') or '-'} · {inv['merchant']} · {inv['txn_date']} · "
                      f"{inv['amount']:,}원 — 결제(카드/통장) 내역 미확인",
            "amount_diff": 0, "date_diff": 0, "score": 0,
        })

    # 4) Unmatched card -> card statement itself is valid evidence (review note only).
    for txn in unmatched_card:
        if txn["amount"] >= 50000 or txn.get("account_code") == "813":
            records.append({
                "id": _fid("RC-", "card_only", txn["id"]),
                "match_type": "unmatched_card", "status": "CARD_ONLY",
                "card_txn_id": txn["id"], "bank_txn_id": None, "invoice_txn_id": None,
                "detail": f"{txn['merchant']} · {txn['txn_date']} · {txn['amount']:,}원 — "
                          "별도 세금계산서 없음(법인카드전표로 적격증빙 충족, 내부 검토용)",
                "amount_diff": 0, "date_diff": 0, "score": 0,
            })

    # 5) Unmatched bank out (expense-like, significant amount) -> NO_PROOF
    for txn in unmatched_bank:
        acc = txn.get("account_code") or ""
        if acc in NON_VENDOR_ACCOUNTS or acc == "813":
            continue
        if txn["amount"] < 100000:
            continue
        records.append({
            "id": _fid("RC-", "no_proof", txn["id"]),
            "match_type": "unmatched_bank", "status": "NO_PROOF",
            "card_txn_id": None, "bank_txn_id": txn["id"], "invoice_txn_id": None,
            "detail": f"{txn['merchant']} · {txn['txn_date']} · {txn['amount']:,}원 — "
                      "연결된 세금계산서·영수증 없음",
            "amount_diff": 0, "date_diff": 0, "score": 0,
        })

    # 6) Card settlement: card total vs bank "카드대금" withdrawal
    settlements = [t for t in bank_out if t.get("account_code") == "253"]
    card_total = sum(t["amount"] for t in card_out)
    settle_total = sum(t["amount"] for t in settlements)
    if settlements or card_total:
        diff = card_total - settle_total
        if settlements:
            status = "MATCHED" if diff == 0 else "CARD_SETTLEMENT_DIFF"
        else:
            status = "UNPAID" if card_total else "MATCHED"
        records.append({
            "id": _fid("RC-", "card_settlement", settlements[0]["id"] if settlements else "none"),
            "match_type": "card_settlement", "status": status,
            "card_txn_id": None, "bank_txn_id": settlements[0]["id"] if settlements else None,
            "invoice_txn_id": None,
            "detail": f"카드 사용 합계 {card_total:,}원 · 카드대금 출금 {settle_total:,}원 · 차이 {diff:,}원",
            "amount_diff": diff, "date_diff": 0, "score": 100 if status == "MATCHED" else 40,
        })

    return records


def _pair_detail(a: dict, b: dict, sim: float) -> str:
    labels = {"card": "카드", "bank": "통장", "invoice": "증빙"}
    return (
        f"{labels.get(a['source'], a['source'])} {a['merchant']} {a['txn_date']} {a['amount']:,}원 ↔ "
        f"{labels.get(b['source'], b['source'])} {b['merchant']} {b['txn_date']} {b['amount']:,}원 "
        f"(증빙 {b.get('evidence_no') or '-'}, 유사도 {sim:.2f})"
    )


# ---------------------------------------------------------------------------
# Findings
# ---------------------------------------------------------------------------
def _finding(code: str, severity: str, title: str, reason: str, recommendation: str,
             txn_ids: list[str]) -> dict:
    return {
        "id": _fid("F-", code, *sorted(txn_ids)),
        "code": code,
        "severity": severity,
        "title": title,
        "reason": reason,
        "recommendation": recommendation,
        "risk_points": SEVERITY_POINTS[severity],
        "transaction_ids": list(dict.fromkeys(txn_ids)),
    }


def _is_expense_txn(t: dict) -> bool:
    return t["direction"] == "out" and t.get("account_code") and t["account_code"] not in ("253", "254", "255")


def detect_findings(txns: list[dict], reconciliations: list[dict]) -> list[dict]:
    findings: list[dict] = []
    by_id = {t["id"]: t for t in txns}
    # Payment-side transactions only (card / bank). Invoice rows are evidence and are
    # evaluated separately by A11, A12, A13 so they are never double-flagged.
    out_txns = [t for t in txns if t["direction"] == "out" and t["amount"] > 0 and t["source"] in ("card", "bank")]
    expense_txns = [t for t in out_txns if t.get("account_code")]

    linked_invoice_ids = {
        r["invoice_txn_id"] for r in reconciliations
        if r.get("invoice_txn_id") and r["status"] in ("MATCHED", "AMT_DIFF", "DATE_DIFF", "REVIEW")
    }
    linked_bank_ids = {
        r["bank_txn_id"] for r in reconciliations
        if r.get("bank_txn_id") and r["status"] in ("MATCHED", "AMT_DIFF", "DATE_DIFF", "REVIEW")
    }

    # A01 — 접대비 3만원 초과 + 적격증빙 미연결 (통장 지출)
    for t in expense_txns:
        if t.get("account_code") == "813" and t["amount"] > 30000 and t["source"] == "bank" and t["id"] not in linked_bank_ids:
            findings.append(_finding(
                "A01_ENTERTAINMENT_PROOF", "HIGH",
                "접대비 적격증빙 미확인 (3만원 초과)",
                f"기업업무추진비 {t['merchant']} {t['txn_date']} {t['amount']:,}원 — 3만원 초과임에도 "
                "세금계산서·영수증 등 적격증빙이 연결되지 않았습니다.",
                "법인카드 사용 또는 적격증빙(세금계산서·현금영수증) 확보. 미확보 시 손금불산입·부가세 불공제 검토.",
                [t["id"]],
            ))

    # A02 — 경조사비 20만원 초과
    condolence_tokens = ("경조사", "축의금", "조의금", "부의금", "화환")
    for t in expense_txns:
        text = f"{t['merchant']} {t.get('memo', '')}"
        if t.get("account_code") == "813" and any(tok in text for tok in condolence_tokens) and t["amount"] > 200000:
            findings.append(_finding(
                "A02_CONDOLENCE_LIMIT", "MEDIUM",
                "경조사비 20만원 초과",
                f"{t['merchant']} {t['txn_date']} {t['amount']:,}원 — 경조사비 적격증빙 면제 특례(20만원)를 "
                "초과하는 지출입니다.",
                "청첩장·부고장 등 지급 근거를 확보하고 초과분의 적격증빙·세무조정 여부를 검토하세요.",
                [t["id"]],
            ))

    # A03 — 동일 거래처 분할 결제(쪼개기) 의심
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for t in out_txns:
        if t.get("account_code") in NON_VENDOR_ACCOUNTS:
            continue
        groups[(t.get("merchant_key", ""), t["txn_date"])].append(t)
    for (mkey, day), items in groups.items():
        if len(items) < 2:
            continue
        total = sum(t["amount"] for t in items)
        max_amt = max(t["amount"] for t in items)
        same_amt = len({t["amount"] for t in items}) == 1
        times = [t["txn_time"] for t in items if t.get("txn_time")]
        span = None
        if len(times) == len(items) and len(times) >= 2:
            mins = [int(x[:2]) * 60 + int(x[3:5]) for x in times]
            span = max(mins) - min(mins)
        if same_amt and span is not None and span <= 10:
            continue  # duplicate payment case handled by A06
        split = (max_amt < 300000 and total >= 300000) or (len(items) >= 3 and span is not None and span <= 120)
        if split:
            amounts_text = ", ".join(format(t["amount"], ",") + "원" for t in items)
            findings.append(_finding(
                "A03_SPLIT_PAYMENT", "HIGH",
                "동일 거래처 분할 결제(쪼개기) 의심",
                f"'{items[0]['merchant']}' {day} {len(items)}건 ({amounts_text}) 합계 {total:,}원 — 건별 30만원 미만으로 "
                "분할 결제된 정황이 있습니다.",
                "단일 거래·행사 여부와 품의 내역을 확인하고, 분할 사유 소명 자료를 확보하세요.",
                [t["id"] for t in items],
            ))

    # A04 — 심야 결제 (23:00 ~ 05:00)
    for t in expense_txns:
        tm = t.get("txn_time") or ""
        if len(tm) < 5:
            continue
        hh = int(tm[:2])
        if hh >= 23 or hh < 5:
            sev = "HIGH" if t.get("account_code") == "813" else "MEDIUM"
            findings.append(_finding(
                "A04_LATE_NIGHT", sev,
                "심야 시간 결제" + (" (접대비)" if t.get("account_code") == "813" else ""),
                f"{t['merchant']} {t['txn_date']} {tm} {t['amount']:,}원 — 23시~05시 사이 결제입니다.",
                "업무 관련성(출장·교대근무·행사 등)과 참석자·목적을 확인하세요.",
                [t["id"]],
            ))

    # A05 — 주말·공휴일 결제 (3만원 이상, 일반 비용계정만)
    for t in expense_txns:
        if t["amount"] < 30000 or t.get("account_code") in NON_VENDOR_ACCOUNTS:
            continue
        is_off, label = day_type(t["txn_date"])
        if is_off:
            findings.append(_finding(
                "A05_WEEKEND_HOLIDAY", "LOW",
                "주말·공휴일 결제",
                f"{t['merchant']} {t['txn_date']}({label}) {t['amount']:,}원 — 비근무일 결제입니다.",
                "근무·출장 기록으로 업무 관련성을 확인하세요.",
                [t["id"]],
            ))

    # A06 — 중복 결제 (동일 가맹점·금액·근접 시간 또는 동일 승인번호)
    for source in ("card", "bank"):
        src_items = [t for t in out_txns if t["source"] == source]
        used = set()
        # 6-1) same approval number
        by_approval: dict[str, list[dict]] = defaultdict(list)
        for t in src_items:
            if t.get("approval_no"):
                by_approval[t["approval_no"]].append(t)
        for no, items in by_approval.items():
            if len(items) >= 2 and no not in used:
                used.add(no)
                findings.append(_finding(
                    "A06_DUPLICATE_PAYMENT", "HIGH",
                    "승인번호 중복 결제 의심",
                    f"승인번호 {no}가 {len(items)}건 반복: "
                    + ", ".join(f"{t['merchant']} {t['txn_date']} {t['amount']:,}원" for t in items),
                    "카드사·은행 취소/재승인 내역을 확인하고 중복분을 제거하세요.",
                    [t["id"] for t in items],
                ))
        # 6-2) same merchant + same amount within 10 minutes
        buckets: dict[tuple, list[dict]] = defaultdict(list)
        for t in src_items:
            buckets[(t.get("merchant_key", ""), t["amount"], t["txn_date"])].append(t)
        for key, items in buckets.items():
            if len(items) < 2:
                continue
            items_sorted = sorted(items, key=lambda x: x.get("txn_time") or "")
            pair_ids = []
            for i in range(len(items_sorted) - 1):
                a, b = items_sorted[i], items_sorted[i + 1]
                mins = _minutes_between(a.get("txn_time"), b.get("txn_time"))
                if mins is not None and mins <= 10:
                    pair_ids.extend([a["id"], b["id"]])
                elif a.get("approval_no") and a.get("approval_no") == b.get("approval_no"):
                    pair_ids.extend([a["id"], b["id"]])
            pair_ids = list(dict.fromkeys(pair_ids))
            if len(pair_ids) >= 2:
                f = _finding(
                    "A06_DUPLICATE_PAYMENT", "HIGH",
                    "동일 가맹점·금액 중복 결제 의심",
                    f"'{items[0]['merchant']}' {items[0]['txn_date']} {items[0]['amount']:,}원 "
                    f"결제가 10분 이내에 {len(pair_ids)}회 반복되었습니다.",
                    "카드사 취소·재승인 내역을 확인하고 중복분을 제거하세요.",
                    pair_ids,
                )
                if f["id"] not in {x["id"] for x in findings}:
                    findings.append(f)

    # A07 — 고액 지출 (100만원 이상 MEDIUM / 300만원 이상 HIGH)
    for t in expense_txns:
        if t.get("account_code") in NON_VENDOR_ACCOUNTS:
            continue
        if t["amount"] >= 1000000:
            sev = "HIGH" if t["amount"] >= 3000000 else "MEDIUM"
            findings.append(_finding(
                "A07_HIGH_AMOUNT", sev,
                "고액 지출",
                f"{t['merchant']} {t['txn_date']} {t['amount']:,}원 — 건당 100만원 이상 지출입니다.",
                "결재(품의) 내역, 계약서, 자산성(비품·선급비용) 해당 여부를 확인하세요.",
                [t["id"]],
            ))

    # A08 — 현금성 지출 증빙 미수취
    for t in out_txns:
        if t["source"] != "bank":
            continue
        text = f"{t['merchant']} {t.get('memo', '')}"
        is_cash = t.get("account_code") == "101" or "현금" in text or "atm" in text.lower()
        if is_cash and t["amount"] > 30000 and t["id"] not in linked_bank_ids:
            findings.append(_finding(
                "A08_CASH_NO_RECEIPT", "HIGH",
                "현금성 지출 증빙 미수취 위험",
                f"통장 현금 인출/지출 {t['merchant']} {t['txn_date']} {t['amount']:,}원 — 적격증빙(현금영수증·"
                "세금계산서)이 확인되지 않습니다.",
                "지출증빙용 현금영수증 발급 또는 법인카드 사용을 권장합니다. 사용처 소명 자료를 확보하세요.",
                [t["id"]],
            ))

    # A09 — 거래처 이상치 (표본 5건 이상, 중앙값의 3배 초과)
    vendor_groups: dict[str, list[dict]] = defaultdict(list)
    for t in expense_txns:
        if t.get("account_code") in NON_VENDOR_ACCOUNTS:
            continue
        vendor_groups[t.get("merchant_key", "")].append(t)
    for mkey, items in vendor_groups.items():
        if len(items) >= 5:
            amounts = [t["amount"] for t in items]
            median = statistics.median(amounts)
            if median > 0:
                for t in items:
                    if t["amount"] > median * 3:
                        findings.append(_finding(
                            "A09_VENDOR_OUTLIER", "MEDIUM",
                            "거래처 지출 급증(평소 대비 3배 초과)",
                            f"'{t['merchant']}' 평소 결제 중앙값 {int(median):,}원(표본 {len(items)}건) 대비 "
                            f"{t['amount']:,}원({t['amount'] / median:.1f}배) 지출.",
                            "계약·수량·단가 변동 근거를 확인하세요.",
                            [t["id"]],
                        ))

    # A10 — 반복 소액 결제 (1만원 이하 10건 이상)
    for mkey, items in vendor_groups.items():
        small = [t for t in items if t["amount"] <= 10000]
        if len(small) >= 10:
            total = sum(t["amount"] for t in small)
            findings.append(_finding(
                "A10_REPEATED_SMALL", "MEDIUM",
                "반복 소액 결제 누적",
                f"'{small[0]['merchant']}' 1만원 이하 결제 {len(small)}건 반복 — 합계 {total:,}원.",
                "사용 목적과 업무 관련성을 확인하고 사적 사용 여부를 점검하세요.",
                [t["id"] for t in small],
            ))

    # A11 — 동일 증빙번호 중복 계상
    ev_groups: dict[str, list[dict]] = defaultdict(list)
    for t in txns:
        if t["source"] == "invoice" and t["direction"] == "out" and t.get("evidence_no"):
            ev_groups[t["evidence_no"]].append(t)
    for ev_no, items in ev_groups.items():
        if len(items) >= 2:
            findings.append(_finding(
                "A11_DUPLICATE_EVIDENCE", "HIGH",
                "동일 증빙번호 중복 계상",
                f"증빙번호 {ev_no}가 {len(items)}건 중복: "
                + ", ".join(f"{t['merchant']} {t['txn_date']} {t['amount']:,}원" for t in items),
                "이중 계상 여부를 확인하고 중복 분개를 해제하세요.",
                [t["id"] for t in items],
            ))

    # A12 — 증빙 금액 정합성 오류 (공급가액 + 세액 ≠ 합계)
    for t in txns:
        if t["source"] != "invoice":
            continue
        s = t.get("given_supply") if t.get("given_supply") is not None else t.get("supply_amount")
        v = t.get("given_vat") if t.get("given_vat") is not None else t.get("vat_amount")
        if s is not None and v is not None and abs(t["amount"] - (int(s) + int(v))) >= 1:
            diff = abs(t["amount"] - (int(s) + int(v)))
            findings.append(_finding(
                "A12_INVOICE_FORMULA_MISMATCH", "MEDIUM",
                "증빙 금액 정합성 오류",
                f"{t['merchant']} {t['txn_date']} 증빙: 공급가액 {int(s):,}원 + 세액 {int(v):,}원 = "
                f"{int(s) + int(v):,}원 ≠ 합계 {t['amount']:,}원 (차이 {diff:,}원).",
                "원본 세금계산서·수정세금계산서를 확인하고 금액을 정정하세요.",
                [t["id"]],
            ))

    # A13 — 미결제(미지급) 증빙
    for t in txns:
        if t["source"] == "invoice" and t["direction"] == "out" and t["id"] not in linked_invoice_ids:
            findings.append(_finding(
                "A13_UNPAID_INVOICE", "MEDIUM",
                "매입 증빙 결제 미확인",
                f"증빙 {t.get('evidence_no') or '-'} · {t['merchant']} {t['txn_date']} {t['amount']:,}원 — "
                "카드·통장 결제 내역이 확인되지 않습니다.",
                "미지급금 잔액과 결제 예정일을 확인하고 누락 전표가 없는지 점검하세요.",
                [t["id"]],
            ))

    # A14 — 통장 지출 증빙 미연결
    for t in expense_txns:
        if t["source"] != "bank" or t["id"] in linked_bank_ids:
            continue
        acc = t.get("account_code") or ""
        if acc in NON_VENDOR_ACCOUNTS or acc == "813" or t["amount"] < 100000:
            continue
        findings.append(_finding(
            "A14_BANK_NO_PROOF", "MEDIUM",
            "통장 지출 증빙 미연결",
            f"통장 출금 {t['merchant']} {t['txn_date']} {t['amount']:,}원 — 세금계산서·영수증 증빙이 "
            "연결되지 않았습니다.",
            "세금계산서·간이영수증·지급명세서 등 증빙을 확보하고 원천세 대상 여부를 확인하세요.",
            [t["id"]],
        ))

    # A15 / A16 — 대조 불일치에서 파생
    for r in reconciliations:
        if r["status"] == "AMT_DIFF" and r["match_type"] in ("card_invoice", "bank_invoice"):
            a = by_id.get(r.get("card_txn_id") or r.get("bank_txn_id") or "")
            b = by_id.get(r.get("invoice_txn_id") or "")
            if not a or not b:
                continue
            findings.append(_finding(
                "A15_RECON_AMOUNT_DIFF", "HIGH",
                "결제-증빙 금액 불일치",
                f"{a['merchant']} {a['txn_date']}: 결제 {a['amount']:,}원 vs 증빙 {b['amount']:,}원 "
                f"(차이 {abs(r['amount_diff']):,}원).",
                "증빙 원본과 결제 내역을 재확인하고, 차액의 원인(할인·부분취소·입력오류)을 정리하세요.",
                [a["id"], b["id"]],
            ))
        elif r["status"] == "DATE_DIFF" and r["match_type"] in ("card_invoice", "bank_invoice"):
            a = by_id.get(r.get("card_txn_id") or r.get("bank_txn_id") or "")
            b = by_id.get(r.get("invoice_txn_id") or "")
            if not a or not b:
                continue
            findings.append(_finding(
                "A16_RECON_DATE_DIFF", "LOW",
                "결제-증빙 일자 오차",
                f"{a['merchant']}: 결제일 {a['txn_date']} vs 증빙일 {b['txn_date']} (차이 {r['date_diff']}일).",
                "귀속 시기(작성일자 vs 거래일자)와 기간 귀속을 확인하세요.",
                [a["id"], b["id"]],
            ))

    findings.sort(key=lambda f: (SEVERITY_ORDER.get(f["severity"], 9), f["code"], f["id"]))
    return findings


def risk_index(findings: list[dict], excluded_status: str = "제외") -> int:
    """0~100 risk index derived from active finding points (saturating curve)."""
    points = sum(f.get("risk_points", 0) for f in findings if f.get("status", "미검토") != excluded_status)
    if points <= 0:
        return 0
    value = 100 * (1 - 0.5 ** (points / 60))
    return int(min(100, round(value)))
