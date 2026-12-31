import os
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))
from backend import db, scoring, cohort, signals, playbooks

import json

TODAY = "2026-12-31"


def d(offset, base=TODAY):
    return (date.fromisoformat(base) + timedelta(days=offset)).isoformat()


def make_account(**kw):
    account = {
        "id": 1, "account_code": "ACC-001", "name": "테스트계정", "industry": "IT서비스",
        "segment": "SMB", "plan": "Growth", "mrr": 500000, "seats_licensed": 20,
        "csm_owner": "테스터", "status": "active", "signup_date": "2026-10-01",
        "renewal_date": "2027-03-01", "churned_at": None,
    }
    account.update(kw)
    return account


def make_usage(today=TODAY, days=60, active_seats_fn=None, sessions_fn=None, key_actions_fn=None):
    rows = []
    for i in range(days):
        offset = i - (days - 1)
        rows.append({
            "usage_date": d(offset, today),
            "active_seats": active_seats_fn(offset) if active_seats_fn else 15,
            "sessions": sessions_fn(offset) if sessions_fn else 10,
            "key_actions": key_actions_fn(offset) if key_actions_fn else 5,
            "api_calls": 0,
        })
    return rows


def invoice(offset=-10, status="paid", due_offset=None, amount=500000):
    return {"invoice_date": d(offset), "due_date": d(offset + 14 if due_offset is None else due_offset),
            "amount": amount, "status": status}


def ticket(offset=-5, status="closed", priority="low", csat=None):
    row = {"opened_at": d(offset), "closed_at": d(offset + 1) if status == "closed" else None,
           "status": status, "priority": priority, "subject": "문의", "category": "기능문의",
           "csat": csat, "csat_score": csat}
    return row


def milestones(completed=6, total=6, overdue=False):
    rows = []
    for i in range(total):
        rows.append({
            "milestone_code": f"M{i + 1}", "milestone_name": f"단계{i + 1}", "sequence": i + 1,
            "target_day": (i + 1) * 7, "due_date": d(-10) if overdue and i >= completed else d(30),
            "completed_at": d(-20) if i < completed else None,
            "status": "completed" if i < completed else "pending",
        })
    return rows


def user(champion=1, left_offset=None):
    return {"name": "홍길동", "role": "admin", "is_champion": champion,
            "joined_at": "2026-10-01", "left_at": d(left_offset) if left_offset is not None else None,
            "status": "left" if left_offset is not None else "active"}


class DbCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.conn = db.init_db(str(Path(self.tmp.name) / "test.db"))

    def tearDown(self):
        self.conn.close()
        self.tmp.cleanup()

    def add_account(self, code="ACC-001", **kw):
        data = {"account_code": code, "name": kw.pop("name", "테스트계정"), "industry": "IT서비스",
                "segment": "SMB", "plan": "Growth", "mrr": 500000, "seats_licensed": 20,
                "csm_owner": "테스터", "status": "active", "signup_date": "2026-10-01",
                "renewal_date": "2027-03-01"}
        data.update(kw)
        account = db.create_account(self.conn, data)
        self.conn.commit()
        return account

    def add_usage(self, account_id, days=60, active=15, sessions=10, start_offset=None):
        start = -(days - 1) if start_offset is None else start_offset
        for i in range(days):
            db.upsert_usage_daily(self.conn, account_id, d(start + i), active, sessions, 5, 0)
        self.conn.commit()

    def add_healthy_parts(self, account_id):
        for offset in (-50, -20, -5):
            db.create_invoice(self.conn, account_id,
                              {"invoice_date": d(offset), "due_date": d(offset + 14),
                               "amount": 500000, "status": "paid"})
        for i in range(6):
            db.upsert_milestone(self.conn, account_id,
                                {"milestone_code": f"M{i + 1}", "milestone_name": f"단계{i + 1}",
                                 "sequence": i + 1, "target_day": (i + 1) * 7,
                                 "completed_at": d(-20)})
        db.create_user(self.conn, account_id,
                       {"name": "홍길동", "role": "admin", "is_champion": 1,
                        "joined_at": "2026-10-01"})
        self.conn.commit()


class TestNormalizeParams(unittest.TestCase):
    def test_defaults(self):
        p = scoring.normalize_params(None)
        self.assertEqual(p["risk_critical"], 65)
        self.assertEqual(p["risk_high"], 45)
        self.assertEqual(p["risk_medium"], 25)
        self.assertEqual(p["usage_window_days"], 30)
        self.assertEqual(p["usage_drop_threshold"], 0.40)
        self.assertEqual(p["seat_low_ratio"], 0.50)
        self.assertEqual(p["renewal_window_days"], 45)
        self.assertEqual(p["champion_lookback_days"], 60)
        self.assertEqual(p["onboarding_stall_days"], 30)
        self.assertEqual(p["low_engagement_days"], 6)
        self.assertEqual(p["ticket_spike_min"], 3)

    def test_default_weights(self):
        p = scoring.normalize_params(None)
        self.assertEqual((p["w_usage"], p["w_seats"], p["w_payment"], p["w_tickets"], p["w_onboarding"]),
                         (0.25, 0.20, 0.20, 0.15, 0.20))
        self.assertAlmostEqual(sum(p[k] for k in
                                   ("w_usage", "w_seats", "w_payment", "w_tickets", "w_onboarding")),
                               1.0, places=3)

    def test_string_numbers(self):
        p = scoring.normalize_params({"usage_window_days": "45", "w_usage": "0.5"})
        self.assertEqual(p["usage_window_days"], 45)
        self.assertIsInstance(p["usage_window_days"], int)
        self.assertIsInstance(p["w_usage"], float)
        self.assertAlmostEqual(sum(p[k] for k in
                                   ("w_usage", "w_seats", "w_payment", "w_tickets", "w_onboarding")),
                               1.0, places=3)

    def test_clamps(self):
        self.assertEqual(scoring.normalize_params({"usage_window_days": 1})["usage_window_days"], 7)
        self.assertEqual(scoring.normalize_params({"usage_window_days": 999})["usage_window_days"], 90)
        self.assertEqual(scoring.normalize_params({"low_engagement_days": 0})["low_engagement_days"], 1)
        self.assertEqual(scoring.normalize_params({"low_engagement_days": 99})["low_engagement_days"], 30)
        self.assertEqual(scoring.normalize_params({"usage_drop_threshold": 5})["usage_drop_threshold"], 0.9)
        self.assertEqual(scoring.normalize_params({"usage_drop_threshold": -1})["usage_drop_threshold"], 0.1)
        self.assertEqual(scoring.normalize_params({"renewal_window_days": 500})["renewal_window_days"], 120)

    def test_non_dict(self):
        self.assertEqual(scoring.normalize_params("x"), scoring.normalize_params(None))
        self.assertEqual(scoring.normalize_params([1, 2]), scoring.normalize_params(None))

    def test_zero_weights_restored(self):
        p = scoring.normalize_params({"w_usage": 0, "w_seats": 0, "w_payment": 0,
                                      "w_tickets": 0, "w_onboarding": 0})
        self.assertEqual(p["w_usage"], 0.25)
        self.assertAlmostEqual(sum(p[k] for k in
                                   ("w_usage", "w_seats", "w_payment", "w_tickets", "w_onboarding")),
                               1.0, places=3)

    def test_risk_order(self):
        p = scoring.normalize_params({"risk_critical": 40, "risk_high": 90, "risk_medium": 80})
        self.assertEqual(p["risk_critical"], 45)
        self.assertEqual(p["risk_high"], 40)
        self.assertEqual(p["risk_medium"], 35)

class TestRfmScores(unittest.TestCase):
    def test_recency_boundaries(self):
        for value, expected in [(None, 1), (0, 5), (2, 5), (3, 4), (7, 4), (8, 3),
                                (14, 3), (15, 2), (30, 2), (31, 1)]:
            self.assertEqual(scoring.rfm_scores(value, 20, 2000000)["recency"], expected)

    def test_frequency_boundaries(self):
        for value, expected in [(20, 5), (14, 4), (8, 3), (3, 2), (2, 1)]:
            self.assertEqual(scoring.rfm_scores(1, value, 2000000)["frequency"], expected)

    def test_monetary_boundaries(self):
        for value, expected in [(2000000, 5), (800000, 4), (300000, 3),
                                (100000, 2), (50000, 1), (0, 0)]:
            self.assertEqual(scoring.rfm_scores(1, 20, value)["monetary"], expected)

    def test_champions(self):
        r = scoring.rfm_scores(2, 20, 2000000)
        self.assertEqual((r["rfm"], r["rfm_score"], r["segment"]), ("555", 100.0, "champions"))

    def test_hibernating(self):
        r = scoring.rfm_scores(20, 2, 0)
        self.assertEqual((r["rfm"], r["rfm_score"], r["segment"]), ("210", 20.0, "hibernating"))
        self.assertEqual(scoring.rfm_scores(1, 1, 50000)["rfm"], "511")
        r2 = scoring.rfm_scores(31, 2, 0)
        self.assertEqual((r2["rfm"], r2["rfm_score"], r2["segment"]), ("110", 13.3, "hibernating"))

    def test_at_risk(self):
        r = scoring.rfm_scores(20, 8, 300000)
        self.assertEqual((r["recency"], r["frequency"], r["monetary"], r["rfm"], r["segment"]),
                         (2, 3, 3, "233", "at_risk"))

    def test_potential_new_needs_attention(self):
        self.assertEqual(scoring.rfm_scores(5, 3, 50000)["segment"], "potential")
        self.assertEqual(scoring.rfm_scores(5, 3, 50000)["rfm"], "421")
        self.assertEqual(scoring.rfm_scores(1, 1, 50000)["segment"], "new")
        self.assertEqual(scoring.rfm_scores(10, 3, 50000)["segment"], "needs_attention")

    def test_keys(self):
        self.assertEqual(set(scoring.rfm_scores(1, 1, 1)),
                         {"recency", "frequency", "monetary", "rfm", "rfm_score", "segment"})


class TestComponentScores(unittest.TestCase):
    def healthy(self):
        return scoring.component_scores(make_account(), make_usage(),
                                        [invoice(-50), invoice(-20), invoice(-5)],
                                        [user()], milestones(6), [], TODAY)

    def test_healthy_components(self):
        r = self.healthy()
        self.assertEqual(r["usage_score"], 100.0)
        self.assertEqual(r["seats_score"], 75.0)
        self.assertEqual(r["payment_score"], 100.0)
        self.assertEqual(r["tickets_score"], 100.0)
        self.assertEqual(r["onboarding_score"], 100.0)

    def test_healthy_total(self):
        r = scoring.compute_health(make_account(), make_usage(),
                                   [invoice(-50), invoice(-20), invoice(-5)],
                                   [user()], milestones(6), [], TODAY)
        self.assertEqual(r["health_score"], 95.0)
        self.assertEqual(r["health_grade"], "HEALTHY")
        self.assertAlmostEqual(sum(r["weights"].values()), 1.0, places=3)

    def test_usage_drop(self):
        usage = make_usage(active_seats_fn=lambda o: 15 if o < -29 else (5 if o >= -19 else 0),
                           sessions_fn=lambda o: 10 if o < -29 else 0)
        r = scoring.component_scores(make_account(), usage, [invoice()], [user()], milestones(), [], TODAY)
        self.assertLess(r["metrics"]["trend_ratio"], 1)
        self.assertLess(r["usage_score"], 55)
        self.assertEqual(r["metrics"]["recent_active_days"], 20)

    def test_seat_utilization(self):
        usage = make_usage(active_seats_fn=lambda o: 4)
        r = scoring.component_scores(make_account(), usage, [], [], [], [], TODAY)
        self.assertEqual(r["metrics"]["seat_utilization"], 0.2)
        self.assertEqual(r["seats_score"], 20.0)

    def test_seat_zero_recent(self):
        usage = make_usage(active_seats_fn=lambda o: 18 if o < -29 else 0)
        r = scoring.component_scores(make_account(), usage, [], [], [], [], TODAY)
        self.assertEqual(r["metrics"]["latest_active_seats"], 0)
        self.assertEqual(r["seats_score"], 0.0)

    def test_seat_over_licensed(self):
        usage = make_usage(active_seats_fn=lambda o: 25)
        r = scoring.component_scores(make_account(), usage, [], [], [], [], TODAY)
        self.assertEqual(r["metrics"]["seat_utilization"], 1.0)
        self.assertEqual(r["seats_score"], 100.0)

    def test_payment_none(self):
        r = scoring.component_scores(make_account(), make_usage(), [], [], [], [], TODAY)
        self.assertEqual(r["payment_score"], 60.0)

    def test_payment_recent_failed(self):
        r = scoring.component_scores(make_account(), make_usage(),
                                     [invoice(-10, "failed")], [], [], [], TODAY)
        self.assertEqual(r["payment_score"], 40.0)

    def test_payment_old_failed(self):
        r = scoring.component_scores(make_account(), make_usage(),
                                     [invoice(-45, "failed")], [], [], [], TODAY)
        self.assertEqual(r["payment_score"], 55.0)

    def test_payment_overdue_and_open(self):
        overdue = scoring.component_scores(make_account(), make_usage(),
                                           [invoice(-20, "open", -5)], [], [], [], TODAY)
        opened = scoring.component_scores(make_account(), make_usage(),
                                          [invoice(-20, "open", 5)], [], [], [], TODAY)
        self.assertEqual(overdue["payment_score"], 70.0)
        self.assertEqual(opened["payment_score"], 90.0)

    def test_payment_two_failed_and_void(self):
        two = scoring.component_scores(make_account(), make_usage(),
                                       [invoice(-10, "failed"), invoice(-20, "failed")],
                                       [], [], [], TODAY)
        void = scoring.component_scores(make_account(), make_usage(),
                                        [invoice(-10, "void")], [], [], [], TODAY)
        self.assertEqual(two["payment_score"], 40.0)
        self.assertEqual(void["payment_score"], 100.0)

    def test_ticket_urgent_and_high(self):
        urgent = scoring.component_scores(make_account(), make_usage(), [], [], [],
                                          [ticket(-2, "open", "urgent")], TODAY)
        high = scoring.component_scores(make_account(), make_usage(), [], [], [],
                                        [ticket(-2, "open", "high"), ticket(-3, "open", "high")], TODAY)
        self.assertEqual(urgent["tickets_score"], 65.0)
        self.assertEqual(high["tickets_score"], 60.0)

    def test_ticket_old_open_and_volume(self):
        old = scoring.component_scores(make_account(), make_usage(), [], [], [],
                                       [ticket(-20, "open", "low")], TODAY)
        many = scoring.component_scores(make_account(), make_usage(), [], [], [],
                                        [ticket(-i, "closed", "low") for i in (1, 2, 3, 4)], TODAY)
        self.assertEqual(old["tickets_score"], 85.0)
        self.assertEqual(many["tickets_score"], 85.0)

    def test_ticket_csat(self):
        good = scoring.component_scores(make_account(), make_usage(), [], [], [],
                                        [ticket(-5, csat=5), ticket(-6, csat=5)], TODAY)
        bad = scoring.component_scores(make_account(), make_usage(), [], [], [],
                                       [ticket(-5, csat=2), ticket(-6, csat=2)], TODAY)
        self.assertEqual(good["metrics"]["csat_avg"], 5.0)
        self.assertEqual(good["tickets_score"], 100.0)
        self.assertEqual(bad["metrics"]["csat_avg"], 2.0)
        self.assertEqual(bad["tickets_score"], 70.0)

    def test_onboarding(self):
        for completed, total, expected in [(3, 6, 50.0), (0, 0, 50.0), (6, 6, 100.0)]:
            r = scoring.component_scores(make_account(), make_usage(), [], [],
                                         milestones(completed, total), [], TODAY)
            self.assertEqual(r["onboarding_score"], expected)

    def test_grades(self):
        healthy = scoring.compute_health(make_account(), make_usage(), [invoice()], [user()],
                                         milestones(), [], TODAY)
        poor_usage = make_usage(active_seats_fn=lambda o: 0, sessions_fn=lambda o: 0,
                                key_actions_fn=lambda o: 0)
        critical = scoring.compute_health(
            make_account(), poor_usage, [invoice(-5, "failed")], [], milestones(0),
            [ticket(-1, "open", "urgent")], TODAY)
        self.assertEqual(healthy["health_grade"], "HEALTHY")
        self.assertIn(critical["health_grade"], ("AT_RISK", "CRITICAL"))
        self.assertEqual(scoring.GRADE_LABELS[healthy["health_grade"]], "건강")

    def test_metrics_keys(self):
        expected = {"recent_sessions", "prior_sessions", "trend_ratio", "recent_active_days",
                    "prior_active_days", "last_active_date", "days_since_active", "active_days_30",
                    "latest_active_seats", "seat_utilization", "failed_invoices_60d",
                    "failed_invoices_30d", "overdue_invoices", "open_invoices", "open_tickets",
                    "urgent_open_tickets", "csat_avg", "completed_milestones", "total_milestones",
                    "completion_pct", "days_since_signup", "days_to_renewal",
                    "recent_tickets_14d", "prior_tickets_14d"}
        self.assertTrue(expected.issubset(self.healthy()["metrics"]))


class TestHealthReport(DbCase):
    def seed_three(self):
        healthy = self.add_account("ACC-001")
        self.add_usage(healthy["id"])
        self.add_healthy_parts(healthy["id"])
        risky = self.add_account("ACC-002", name="위험계정")
        self.add_usage(risky["id"], active=0, sessions=0)
        new = self.add_account("ACC-003", name="신규계정", signup_date="2026-12-20")
        self.add_usage(new["id"], days=10, active=10, sessions=5)
        return healthy, risky, new

    def test_report_rows_and_sort(self):
        self.seed_three()
        report = scoring.build_health_report(self.conn, today=TODAY)
        self.assertEqual(len(report["rows"]), 3)
        scores = [r["health_score"] for r in report["rows"]]
        self.assertEqual(scores, sorted(scores))

    def test_report_row_keys(self):
        self.seed_three()
        row = scoring.build_health_report(self.conn, today=TODAY)["rows"][0]
        expected = {"account_id", "account_code", "name", "segment", "plan", "mrr",
                    "seats_licensed", "csm_owner", "signup_date", "renewal_date", "status",
                    "churned_at", "health_score", "health_grade", "usage_score", "seats_score",
                    "payment_score", "tickets_score", "onboarding_score", "r_score", "f_score",
                    "m_score", "rfm", "rfm_score", "rfm_segment", "latest_active_seats",
                    "seat_utilization", "active_days_30", "days_since_active", "trend_ratio",
                    "completion_pct", "open_ticket_count", "failed_invoice_count", "days_to_renewal"}
        self.assertTrue(expected.issubset(row))

    def test_report_summary(self):
        self.seed_three()
        report = scoring.build_health_report(self.conn, today=TODAY)
        s = report["summary"]
        d = report["distribution"]
        self.assertEqual(s["account_count"], 3)
        self.assertEqual(s["total_mrr"], 1500000)
        self.assertEqual(s["healthy_count"] + s["watch_count"] + s["at_risk_count"] +
                         s["critical_count"], 3)
        self.assertEqual(sum(d.values()), 3)
        self.assertEqual(len(d), 4)
        self.assertEqual(len(s["rfm_segment_counts"]), 7)
        self.assertIn("avg_health", s)
        self.assertIn("renewal_due_count", s)

    def test_include_churned(self):
        self.seed_three()
        self.add_account("ACC-004", status="churned", churned_at="2026-12-01")
        self.assertEqual(len(scoring.build_health_report(self.conn, today=TODAY)["rows"]), 3)
        report = scoring.build_health_report(self.conn, today=TODAY, include_churned=True)
        self.assertEqual(len(report["rows"]), 4)

    def test_saved_params(self):
        self.assertEqual(scoring.saved_params(self.conn)["usage_window_days"], 30)
        db.set_setting(self.conn, "last_params", json.dumps({"usage_window_days": 45}))
        self.conn.commit()
        self.assertEqual(scoring.saved_params(self.conn)["usage_window_days"], 45)


class TestCohort(DbCase):
    def test_week_monday(self):
        self.assertEqual(cohort.week_monday("2026-12-31"), "2026-12-28")
        self.assertEqual(cohort.week_monday("2026-12-28"), "2026-12-28")
        self.assertEqual(cohort.week_monday("2026-01-01"), "2025-12-29")

    def test_cohort_key(self):
        self.assertEqual(cohort.cohort_key("2026-12-31", "monthly"), "2026-12")
        self.assertEqual(cohort.cohort_key("2026-12-31", "weekly"), "2026-12-28")
        with self.assertRaises(ValueError):
            cohort.cohort_key("2026-12-31", "daily")

    def test_shift_period(self):
        self.assertEqual(cohort._shift_period("2026-12", 1, "monthly"), "2027-01")
        self.assertEqual(cohort._shift_period("2026-01", -1, "monthly"), "2025-12")
        self.assertEqual(cohort._shift_period("2026-12-28", 1, "weekly"), "2027-01-04")

    def seed(self):
        a = self.add_account("ACC-A", signup_date="2026-11-10", mrr=300000)
        b = self.add_account("ACC-B", signup_date="2026-11-20", mrr=100000)
        c = self.add_account("ACC-C", signup_date="2026-12-05", mrr=200000)
        for offset in range(-49, 1):
            db.upsert_usage_daily(self.conn, a["id"], d(offset), 5, 10, 5, 0)
        for offset in range(-40, -30):
            db.upsert_usage_daily(self.conn, b["id"], d(offset), 3, 10, 5, 0)
        for offset in range(-25, 1):
            db.upsert_usage_daily(self.conn, c["id"], d(offset), 2, 10, 5, 0)
        self.conn.commit()

    def test_monthly_cohort(self):
        self.seed()
        result = cohort.build_cohort(self.conn, "monthly", 12, TODAY)
        rows = {r["cohort"]: r for r in result["cohorts"]}
        self.assertEqual(list(rows), ["2026-11", "2026-12"])
        self.assertEqual(rows["2026-11"]["size"], 2)
        self.assertEqual(rows["2026-11"]["pcts"][:3], [100.0, 50.0, None])
        self.assertEqual(rows["2026-12"]["size"], 1)
        self.assertEqual(rows["2026-12"]["pcts"][:2], [100.0, None])

    def test_cohort_averages_mrr_summary(self):
        self.seed()
        result = cohort.build_cohort(self.conn, "monthly", 12, TODAY)
        self.assertEqual(result["averages"][:3], [100.0, 50.0, None])
        self.assertEqual(result["mrr_averages"][0], 100.0)
        self.assertIsNotNone(result["cohorts"][0]["mrr_pcts"][1])
        s = result["summary"]
        self.assertEqual((s["cohort_count"], s["account_count"], s["latest_cohort"],
                          s["latest_cohort_size"], s["avg_p1"]),
                         (2, 3, "2026-12", 1, 50.0))

    def test_cohort_analysis(self):
        self.seed()
        result = cohort.cohort_analysis(self.conn, 12, TODAY)
        self.assertTrue({"monthly", "weekly", "today", "generated_at"}.issubset(result))
        self.assertEqual(result["weekly"]["kind"], "weekly")
        self.assertEqual(result["today"], TODAY)


class TestSignals(DbCase):
    def detect(self, account=None, usage=None, invoices=None, users=None,
               milestone_rows=None, tickets=None, params=None):
        return signals.detect_signals(
            account or make_account(), usage if usage is not None else make_usage(),
            invoices if invoices is not None else [invoice()],
            users if users is not None else [user()],
            milestone_rows if milestone_rows is not None else milestones(),
            tickets or [], TODAY, params)

    def by_code(self, rows, code):
        return next((r for r in rows if r["signal_code"] == code), None)

    def test_constants(self):
        self.assertEqual(len(signals.SIGNAL_CODES), 9)
        self.assertEqual(signals.SEVERITY_POINTS,
                         {"CRITICAL": 30, "HIGH": 20, "MEDIUM": 10, "LOW": 5})

    def test_risk_tier(self):
        for score, expected in [(65, "CRITICAL"), (64.9, "HIGH"), (45, "HIGH"),
                                (44.9, "MEDIUM"), (25, "MEDIUM"), (24.9, "LOW"),
                                (15, "LOW"), (14.9, "HEALTHY")]:
            self.assertEqual(signals.risk_tier(score), expected)

    def test_risk_tier_custom(self):
        params = {"risk_critical": 80, "risk_high": 60, "risk_medium": 40}
        self.assertEqual(signals.risk_tier(79, params), "HIGH")
        self.assertEqual(signals.risk_tier(39, params), "LOW")

    def usage_drop_rows(self, recent_total):
        # 직전 14일 합계 30, 최근 14일 합계 recent_total
        def sessions(offset):
            if -27 <= offset <= -14:
                return 3 if offset < -17 else 0
            if offset >= -13:
                return recent_total if offset == -13 else 0
            return 10
        return make_usage(sessions_fn=sessions)

    def test_usage_drop_critical(self):
        row = self.by_code(self.detect(usage=self.usage_drop_rows(5)), "USAGE_DROP")
        self.assertIsNotNone(row)
        self.assertAlmostEqual(row["value"], 83.3, places=1)
        self.assertEqual(row["severity"], "CRITICAL")

    def test_usage_drop_high_and_none(self):
        high = self.by_code(self.detect(usage=self.usage_drop_rows(12)), "USAGE_DROP")
        none = self.by_code(self.detect(usage=self.usage_drop_rows(20)), "USAGE_DROP")
        self.assertEqual(high["severity"], "HIGH")
        self.assertIsNone(none)

    def test_payment_failed_severities(self):
        high = self.by_code(self.detect(invoices=[invoice(-20, "failed")]), "PAYMENT_FAILED")
        medium = self.by_code(self.detect(invoices=[invoice(-45, "failed"),
                                                    invoice(-10, "open", 5)]), "PAYMENT_FAILED")
        critical = self.by_code(self.detect(invoices=[invoice(-10, "failed"),
                                                      invoice(-20, "failed")]), "PAYMENT_FAILED")
        overdue = self.by_code(self.detect(invoices=[invoice(-30, "open", -20)]), "PAYMENT_FAILED")
        self.assertEqual(high["severity"], "HIGH")
        self.assertEqual(medium["severity"], "MEDIUM")
        self.assertEqual(critical["severity"], "CRITICAL")
        self.assertEqual(overdue["severity"], "HIGH")
        self.assertIsNone(self.by_code(self.detect(), "PAYMENT_FAILED"))

    def test_champion_left(self):
        left = self.by_code(self.detect(users=[user(1, -10)]), "CHAMPION_LEFT")
        absent = self.by_code(self.detect(account=make_account(signup_date=d(-40)),
                                          users=[user(0)]), "CHAMPION_LEFT")
        self.assertEqual((left["severity"], left["value"]), ("HIGH", 10))
        self.assertEqual(absent["severity"], "MEDIUM")
        self.assertIsNone(self.by_code(self.detect(), "CHAMPION_LEFT"))

    def test_onboarding_stall(self):
        account = make_account(signup_date=d(-50))
        high = self.by_code(self.detect(account=account,
                                        milestone_rows=milestones(1, 6, overdue=True)),
                            "ONBOARDING_STALL")
        medium = self.by_code(self.detect(account=account,
                                          milestone_rows=milestones(4, 6, overdue=True)),
                              "ONBOARDING_STALL")
        low = self.by_code(self.detect(account=account,
                                       milestone_rows=milestones(5, 6, overdue=True)),
                           "ONBOARDING_STALL")
        self.assertEqual(high["severity"], "HIGH")
        self.assertEqual(medium["severity"], "MEDIUM")
        self.assertEqual(low["severity"], "LOW")
        self.assertIsNone(self.by_code(self.detect(account=account), "ONBOARDING_STALL"))

    def test_seat_contraction(self):
        medium = self.by_code(self.detect(usage=make_usage(active_seats_fn=lambda o: 8)),
                              "SEAT_CONTRACTION")
        high = self.by_code(self.detect(usage=make_usage(active_seats_fn=lambda o: 2)),
                            "SEAT_CONTRACTION")
        small = self.by_code(self.detect(account=make_account(seats_licensed=2),
                                         usage=make_usage(active_seats_fn=lambda o: 0)),
                             "SEAT_CONTRACTION")
        self.assertEqual(medium["severity"], "MEDIUM")
        self.assertEqual(high["severity"], "HIGH")
        self.assertIsNone(small)

    def test_ticket_spike(self):
        urgent = self.by_code(self.detect(tickets=[ticket(-1, "open", "urgent")]), "TICKET_SPIKE")
        spike = self.by_code(self.detect(tickets=[ticket(-1), ticket(-2), ticket(-3)]),
                             "TICKET_SPIKE")
        none = self.by_code(self.detect(tickets=[ticket(-1), ticket(-2)]), "TICKET_SPIKE")
        self.assertEqual(urgent["severity"], "HIGH")
        self.assertEqual(spike["severity"], "MEDIUM")
        self.assertIsNone(none)

    def test_renewal_approaching(self):
        poor = make_usage(active_seats_fn=lambda o: 0, sessions_fn=lambda o: 0,
                          key_actions_fn=lambda o: 0)
        row = self.by_code(self.detect(account=make_account(renewal_date=d(10)), usage=poor,
                                       invoices=[invoice(-5, "failed")], users=[],
                                       milestone_rows=milestones(0),
                                       tickets=[ticket(-1, "open", "urgent")]),
                           "RENEWAL_APPROACHING")
        self.assertIsNotNone(row)
        self.assertIn(row["severity"], ("MEDIUM", "HIGH"))
        self.assertEqual(row["value"], 10)
        healthy = self.by_code(self.detect(account=make_account(renewal_date=d(10))),
                               "RENEWAL_APPROACHING")
        self.assertIsNone(healthy)

    def test_low_engagement(self):
        account = make_account(signup_date=d(-40))
        none_active = make_usage(active_seats_fn=lambda o: 0, sessions_fn=lambda o: 0)
        three = make_usage(active_seats_fn=lambda o: 5 if o >= -2 else 0,
                           sessions_fn=lambda o: 5 if o >= -2 else 0)
        twenty = make_usage(active_seats_fn=lambda o: 5 if o >= -19 else 0,
                            sessions_fn=lambda o: 5 if o >= -19 else 0)
        self.assertEqual(self.by_code(self.detect(account=account, usage=none_active),
                                      "LOW_ENGAGEMENT")["severity"], "HIGH")
        self.assertEqual(self.by_code(self.detect(account=account, usage=three),
                                      "LOW_ENGAGEMENT")["severity"], "MEDIUM")
        self.assertIsNone(self.by_code(self.detect(account=account, usage=twenty),
                                       "LOW_ENGAGEMENT"))

    def test_csat_low(self):
        medium = self.by_code(self.detect(tickets=[ticket(-5, csat=1), ticket(-6, csat=2)]),
                              "CSAT_LOW")
        low = self.by_code(self.detect(tickets=[ticket(-5, csat=2), ticket(-6, csat=3)]),
                           "CSAT_LOW")
        none = self.by_code(self.detect(tickets=[ticket(-5, csat=4), ticket(-6, csat=5)]),
                            "CSAT_LOW")
        self.assertEqual(medium["severity"], "MEDIUM")
        self.assertEqual(low["severity"], "LOW")
        self.assertIsNone(none)

    def test_signal_sorting(self):
        rows = self.detect(usage=self.usage_drop_rows(5),
                           invoices=[invoice(-10, "failed"), invoice(-20, "failed")],
                           tickets=[ticket(-1, "open", "urgent")])
        keys = [(signals.SEVERITY_ORDER[r["severity"]], r["signal_code"]) for r in rows]
        self.assertEqual(keys, sorted(keys))

    def seed_risky(self):
        account = self.add_account()
        for offset in range(-59, 1):
            sessions = 3 if -27 <= offset <= -18 else (5 if offset == -13 else 10 if offset < -27 else 0)
            db.upsert_usage_daily(self.conn, account["id"], d(offset), 15, sessions, 5, 0)
        self.add_healthy_parts(account["id"])
        self.conn.commit()
        return account

    def test_run_risk_analysis(self):
        self.seed_risky()
        result = signals.run_risk_analysis(self.conn, today=TODAY, actor="test")
        self.assertGreaterEqual(result["saved"], 1)
        self.assertEqual(result["saved"], len(result["signals"]))
        self.assertEqual(db.count_rows(self.conn, "signals"), result["saved"])
        self.assertEqual(len(db.list_signals(self.conn)), result["saved"])

    def test_risk_summary_and_audit(self):
        self.seed_risky()
        result = signals.run_risk_analysis(self.conn, today=TODAY, actor="test")
        s = result["summary"]
        self.assertEqual(len(s["tier_counts"]), 5)
        self.assertEqual(len(s["signal_counts"]), 9)
        self.assertEqual(len(s["severity_counts"]), 4)
        for key in ("signals_total", "mrr_at_risk", "risky_account_count"):
            self.assertIn(key, s)
        tiers = [signals.TIER_ORDER.index(r["risk_tier"]) for r in result["rows"]]
        self.assertEqual(tiers, sorted(tiers))
        self.assertTrue(any(a["action"] == "risk_run" for a in db.list_audit(self.conn)))


class TestPlaybooks(DbCase):
    def test_default_playbooks(self):
        rows = playbooks.DEFAULT_PLAYBOOKS
        self.assertEqual(len(rows), 9)
        self.assertEqual(len({r["code"] for r in rows}), 9)
        self.assertEqual({r["trigger_signal"] for r in rows}, set(signals.SIGNAL_CODES))
        for row in rows:
            self.assertTrue({"code", "name", "category", "trigger_signal", "description",
                             "steps", "owner_role", "sla_days", "priority"}.issubset(row))
            self.assertGreaterEqual(len(row["steps"]), 4)

    def test_transitions(self):
        self.assertEqual(playbooks.TRANSITIONS["open"], ["in_progress", "dismissed"])
        self.assertFalse(playbooks.can_transition("open", "done"))
        self.assertFalse(playbooks.can_transition("open", "open"))
        self.assertTrue(playbooks.can_transition("in_progress", "done"))
        self.assertTrue(playbooks.can_transition("in_progress", "waiting"))
        self.assertEqual(playbooks.allowed_transitions("done"), [])
        self.assertEqual(playbooks.allowed_transitions("dismissed"), [])
        self.assertEqual(playbooks.allowed_transitions("open"), ["in_progress", "dismissed"])

    def test_seed_and_list(self):
        self.assertEqual(playbooks.seed_playbooks(self.conn), 9)
        self.assertEqual(playbooks.seed_playbooks(self.conn), 0)
        rows = playbooks.list_playbooks(self.conn)
        self.assertEqual(len(rows), 9)
        for row in rows:
            self.assertIsInstance(row["steps"], list)
            self.assertIn("signal_label", row)

    def seed_risky(self, csm_owner="테스터"):
        account = self.add_account(csm_owner=csm_owner)
        for offset in range(-59, 1):
            sessions = 3 if -27 <= offset <= -18 else (5 if offset == -13 else 10 if offset < -27 else 0)
            db.upsert_usage_daily(self.conn, account["id"], d(offset), 15, sessions, 5, 0)
        for offset in (-50, -20, -5):
            db.create_invoice(self.conn, account["id"],
                              {"invoice_date": d(offset), "due_date": d(offset + 14),
                               "amount": 500000, "status": "paid"})
        for i in range(6):
            db.upsert_milestone(self.conn, account["id"],
                                {"milestone_code": f"M{i + 1}", "milestone_name": f"단계{i + 1}",
                                 "sequence": i + 1, "target_day": (i + 1) * 7,
                                 "completed_at": d(-20)})
        db.create_user(self.conn, account["id"],
                       {"name": "홍길동", "role": "admin", "is_champion": 1,
                        "joined_at": "2026-10-01"})
        self.conn.commit()
        playbooks.seed_playbooks(self.conn)
        signals.run_risk_analysis(self.conn, today=TODAY, actor="test")
        return account

    def test_auto_assign(self):
        self.seed_risky()
        result = playbooks.auto_assign(self.conn, today=TODAY, actor="test")
        self.assertGreaterEqual(result["created"], 1)
        runs = db.list_runs(self.conn)
        self.assertTrue(runs)
        for run in runs:
            self.assertEqual(run["status"], "open")
            self.assertEqual(run["assigned_to"], "테스터")
            self.assertEqual(len(db.list_run_activity(self.conn, run["id"])), 1)
        playbook = db.get_playbook(self.conn, runs[0]["playbook_id"])
        self.assertEqual(runs[0]["due_date"], d(playbook["sla_days"]))

    def test_auto_assign_dedup(self):
        self.seed_risky()
        playbooks.auto_assign(self.conn, today=TODAY, actor="test")
        before = db.count_rows(self.conn, "playbook_runs")
        result = playbooks.auto_assign(self.conn, today=TODAY, actor="test")
        self.assertEqual(result["created"], 0)
        self.assertGreaterEqual(result["skipped"], 1)
        self.assertEqual(db.count_rows(self.conn, "playbook_runs"), before)

    def make_run(self):
        self.seed_risky()
        playbooks.auto_assign(self.conn, today=TODAY, actor="test")
        return db.list_runs(self.conn)[0]

    def test_transition_run(self):
        run = self.make_run()
        moved = playbooks.transition_run(self.conn, run["id"], "in_progress", actor="test")
        self.assertEqual(moved["item"]["status"], "in_progress")
        self.assertEqual(len(moved["activity"]), 2)
        done = playbooks.transition_run(self.conn, run["id"], "done", actor="test")
        self.assertEqual(done["item"]["status"], "done")
        self.assertTrue(done["item"]["completed_at"])
        self.assertTrue(any(a["action"] == "run_transition" for a in db.list_audit(self.conn)))

    def test_transition_errors(self):
        run = self.make_run()
        playbooks.transition_run(self.conn, run["id"], "in_progress", actor="test")
        playbooks.transition_run(self.conn, run["id"], "done", actor="test")
        with self.assertRaisesRegex(ValueError, "invalid_transition"):
            playbooks.transition_run(self.conn, run["id"], "open", actor="test")
        with self.assertRaisesRegex(ValueError, "invalid_status"):
            playbooks.transition_run(self.conn, run["id"], "unknown", actor="test")
        with self.assertRaises(KeyError):
            playbooks.transition_run(self.conn, 999999, "in_progress", actor="test")

    def test_update_run_fields(self):
        run = self.make_run()
        updated = playbooks.update_run_fields(
            self.conn, run["id"], {"assigned_to": "김서연", "note": "확인 중"}, actor="test")
        self.assertEqual(updated["item"]["assigned_to"], "김서연")
        self.assertEqual(updated["item"]["note"], "확인 중")
        with self.assertRaises(KeyError):
            playbooks.update_run_fields(self.conn, 999999, {"note": "x"}, actor="test")
        with self.assertRaises(ValueError):
            playbooks.update_run_fields(self.conn, run["id"], {"due_date": "2026-99-99"},
                                        actor="test")

    def test_runs_overview_overdue_and_filters(self):
        run = self.make_run()
        playbooks.update_run_fields(self.conn, run["id"], {"due_date": d(-2)}, actor="test")
        overview = playbooks.runs_overview(self.conn, today=TODAY)
        row = next(r for r in overview["items"] if r["id"] == run["id"])
        self.assertTrue(row["is_overdue"])
        self.assertLess(row["days_to_due"], 0)
        self.assertGreaterEqual(overview["summary"]["overdue"], 1)
        self.assertEqual(len(overview["summary"]["by_status"]), 5)
        self.assertTrue(all(r["status"] == "open" for r in
                            playbooks.runs_overview(self.conn, status="open", today=TODAY)["items"]))
        self.assertTrue(all(r["account_id"] == run["account_id"] for r in
                            playbooks.runs_overview(self.conn, account_id=run["account_id"],
                                                    today=TODAY)["items"]))

    def test_completion_rate(self):
        run = self.make_run()
        playbooks.transition_run(self.conn, run["id"], "in_progress", actor="test")
        playbooks.transition_run(self.conn, run["id"], "done", actor="test")
        overview = playbooks.runs_overview(self.conn, today=TODAY)
        self.assertEqual(overview["summary"]["completion_rate"], 100.0)

    def test_run_detail(self):
        run = self.make_run()
        detail = playbooks.run_detail(self.conn, run["id"], today=TODAY)
        self.assertEqual(detail["item"]["id"], run["id"])
        self.assertEqual(len(detail["activity"]), 1)
        self.assertEqual(detail["item"]["allowed_transitions"], ["in_progress", "dismissed"])
        self.assertIsNone(playbooks.run_detail(self.conn, 999999, today=TODAY))

if __name__ == "__main__":
    unittest.main()
