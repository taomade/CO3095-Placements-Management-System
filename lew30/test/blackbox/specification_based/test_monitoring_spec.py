"""Black-box specification-based tests for PlacementMonitoringEngine.

Techniques: equivalence partitioning (EP), boundary value analysis (BVA)
and category partition (see schedule_visit.tsl).
"""

import unittest
from src.placement_monitoring import PlacementMonitoringEngine

ACCEPTED = {
    "application_id": "A001",
    "student_id": "S001",
    "placement_id": "P001",
    "status": "accepted",
}
TODAY = "2026-12-01"  # Tuesday


def completed_visit(visit_id="V001", student_id="S001", day="2026-12-03"):
    return {
        "visit_id": visit_id, "application_id": "A001", "student_id": student_id,
        "placement_id": "P001", "visit_date": day, "visit_type": "initial",
        "status": "completed", "notes": "", "reschedule_count": 0,
        "tutor_feedback": None, "employer_feedback": None, "at_risk": False,
    }


class TestScheduleVisitSpec(unittest.TestCase):
    """VM01 schedule_visit - EP, BVA and category partition."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.visits = []

    # EP: valid class - accepted application, weekday, valid type
    def test_ep_valid_initial_visit(self):
        ok, msg = self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-10", "initial", TODAY)
        self.assertTrue(ok)
        self.assertEqual(msg, "Visit V001 scheduled.")
        self.assertEqual(self.visits[0]["status"], "scheduled")

    # EP: invalid classes for application status
    def test_ep_status_not_accepted(self):
        for status in ("submitted", "offer_sent", "withdrawn", ""):
            app = dict(ACCEPTED, status=status)
            self.assertFalse(self.e.schedule_visit(self.visits, app, "2026-12-10", "initial", TODAY)[0])

    # EP: invalid record types and missing application_id
    def test_ep_invalid_inputs(self):
        self.assertFalse(self.e.schedule_visit(None, ACCEPTED, "2026-12-10", "initial", TODAY)[0])
        self.assertFalse(self.e.schedule_visit([], "A001", "2026-12-10", "initial", TODAY)[0])
        no_id = dict(ACCEPTED, application_id="  ")
        self.assertFalse(self.e.schedule_visit([], no_id, "2026-12-10", "initial", TODAY)[0])

    # EP: visit type valid (any case) / invalid
    def test_ep_visit_type(self):
        self.assertTrue(self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-10", " INITIAL ", TODAY)[0])
        self.assertFalse(self.e.schedule_visit([], ACCEPTED, "2026-12-10", "random", TODAY)[0])
        self.assertFalse(self.e.schedule_visit([], ACCEPTED, "2026-12-10", 3, TODAY)[0])

    # EP: date format classes
    def test_ep_date_format(self):
        for bad in ("10-12-2026", "2026-13-01", "2026-02-30", "", None):
            self.assertFalse(self.e.schedule_visit([], ACCEPTED, bad, "initial", TODAY)[0])

    # BVA: days ahead = -1 / 0 / 365 / 366
    def test_bva_days_ahead(self):
        self.assertFalse(self.e.schedule_visit([], ACCEPTED, "2026-11-30", "initial", TODAY)[0])
        self.assertTrue(self.e.schedule_visit([], ACCEPTED, "2026-12-01", "initial", TODAY)[0])
        self.assertTrue(self.e.schedule_visit([], ACCEPTED, "2027-12-01", "initial", TODAY)[0])
        self.assertFalse(self.e.schedule_visit([], ACCEPTED, "2027-12-02", "initial", TODAY)[0])

    # BVA: Friday (valid) vs Saturday / Sunday (invalid)
    def test_bva_weekend(self):
        self.assertTrue(self.e.schedule_visit([], ACCEPTED, "2026-12-11", "initial", TODAY)[0])
        self.assertFalse(self.e.schedule_visit([], ACCEPTED, "2026-12-12", "initial", TODAY)[0])
        self.assertFalse(self.e.schedule_visit([], ACCEPTED, "2026-12-13", "initial", TODAY)[0])

    # Category partition: visit ordering and duplicates
    def test_cp_order_and_duplicates(self):
        self.assertFalse(self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-10", "midpoint", TODAY)[0])
        self.assertTrue(self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-10", "initial", TODAY)[0])
        self.assertFalse(self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-11", "initial", TODAY)[0])
        self.assertFalse(self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-10", "midpoint", TODAY)[0])
        self.assertFalse(self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-09", "midpoint", TODAY)[0])
        ok, msg = self.e.schedule_visit(self.visits, ACCEPTED, "2027-01-14", "midpoint", TODAY)
        self.assertTrue(ok)
        self.assertEqual(msg, "Visit V002 scheduled.")
        self.assertFalse(self.e.schedule_visit(self.visits, ACCEPTED, "2027-01-14", "final", TODAY)[0])
        self.assertTrue(self.e.schedule_visit(self.visits, ACCEPTED, "2027-03-04", "final", TODAY)[0])

    # EP: a cancelled visit does not block rebooking the same type
    def test_ep_cancelled_visit_ignored(self):
        self.visits.append(dict(completed_visit(), status="cancelled", visit_date="2026-12-10"))
        ok, msg = self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-10", "initial", TODAY)
        self.assertTrue(ok)
        self.assertEqual(msg, "Visit V002 scheduled.")


class TestRecordOutcomeSpec(unittest.TestCase):
    """VM02 record_visit_outcome - EP and BVA."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.visits = []
        self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-10", "initial", TODAY)

    # EP: valid completed outcome on the visit day
    def test_ep_completed(self):
        ok, _ = self.e.record_visit_outcome(self.visits, "V001", "Completed", " Good ", "2026-12-10")
        self.assertTrue(ok)
        self.assertEqual(self.visits[0]["status"], "completed")
        self.assertEqual(self.visits[0]["notes"], "Good")

    # EP: missed needs a reason
    def test_ep_missed_reason(self):
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V001", "missed", "  ", "2026-12-10")[0])
        self.assertTrue(self.e.record_visit_outcome(self.visits, "V001", "missed", "Student ill", "2026-12-10")[0])

    # EP: invalid outcome values and inputs
    def test_ep_invalid(self):
        self.assertFalse(self.e.record_visit_outcome(None, "V001", "completed")[0])
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V001", "done", "", "2026-12-10")[0])
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V001", None, "", "2026-12-10")[0])
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V999", "completed", "", "2026-12-10")[0])
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V001", "completed", 5, "2026-12-10")[0])
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V001", "completed", "", "bad")[0])

    # BVA: current date one day before / on visit date
    def test_bva_visit_date(self):
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V001", "completed", "", "2026-12-09")[0])
        self.assertTrue(self.e.record_visit_outcome(self.visits, "V001", "completed", "", "2026-12-10")[0])

    # BVA: notes length 500 (valid) / 501 (invalid)
    def test_bva_notes_length(self):
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V001", "completed", "x" * 501, "2026-12-10")[0])
        self.assertTrue(self.e.record_visit_outcome(self.visits, "V001", "completed", "x" * 500, "2026-12-10")[0])

    # EP: a finished visit cannot be changed again
    def test_ep_already_recorded(self):
        self.e.record_visit_outcome(self.visits, "V001", "completed", "", "2026-12-10")
        self.assertFalse(self.e.record_visit_outcome(self.visits, "V001", "missed", "late", "2026-12-10")[0])


class TestVisitHistorySpec(unittest.TestCase):
    """VM03 get_visit_history - EP and BVA on filters."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.visits = [
            completed_visit("V001", "S001", "2026-12-03"),
            dict(completed_visit("V002", "S001", "2027-01-14"), status="scheduled", visit_type="midpoint"),
            completed_visit("V003", "S002", "2026-12-04"),
        ]

    # EP: no filters returns everything sorted by date
    def test_ep_all(self):
        ids = [v["visit_id"] for v in self.e.get_visit_history(self.visits)]
        self.assertEqual(ids, ["V001", "V003", "V002"])

    # EP: each filter on its own and combined
    def test_ep_filters(self):
        self.assertEqual(len(self.e.get_visit_history(self.visits, student_id="S001")), 2)
        self.assertEqual(len(self.e.get_visit_history(self.visits, status="completed")), 2)
        self.assertEqual(len(self.e.get_visit_history(self.visits, visit_type="midpoint")), 1)
        self.assertEqual(len(self.e.get_visit_history(self.visits, student_id="S001", status="completed")), 1)
        self.assertEqual(self.e.get_visit_history(self.visits, student_id="S999"), [])

    # EP: invalid filters return []
    def test_ep_invalid_filters(self):
        self.assertEqual(self.e.get_visit_history(None), [])
        self.assertEqual(self.e.get_visit_history(self.visits, status="done"), [])
        self.assertEqual(self.e.get_visit_history(self.visits, visit_type="extra"), [])
        self.assertEqual(self.e.get_visit_history(self.visits, date_from="12/01/2026"), [])
        self.assertEqual(self.e.get_visit_history(self.visits, date_to="bad"), [])

    # BVA: date range edges are inclusive; from > to is invalid
    def test_bva_date_range(self):
        self.assertEqual(len(self.e.get_visit_history(self.visits, date_from="2026-12-03", date_to="2026-12-04")), 2)
        self.assertEqual(len(self.e.get_visit_history(self.visits, date_from="2026-12-04")), 2)
        self.assertEqual(len(self.e.get_visit_history(self.visits, date_to="2026-12-02")), 0)
        self.assertEqual(self.e.get_visit_history(self.visits, date_from="2026-12-05", date_to="2026-12-04"), [])

    # EP: newest_first reverses the order
    def test_ep_newest_first(self):
        ids = [v["visit_id"] for v in self.e.get_visit_history(self.visits, newest_first=True)]
        self.assertEqual(ids, ["V002", "V003", "V001"])


class TestRecordFeedbackSpec(unittest.TestCase):
    """VM04 record_feedback - EP and BVA."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.visits = [completed_visit()]

    # EP: valid tutor then employer feedback, average calculated
    def test_ep_both_roles(self):
        ok, msg = self.e.record_feedback(self.visits, "V001", "Tutor", 4, "Good")
        self.assertTrue(ok)
        self.assertEqual(msg, "Tutor feedback saved.")
        ok, msg = self.e.record_feedback(self.visits, "V001", "employer", 3)
        self.assertTrue(ok)
        self.assertEqual(self.visits[0]["average_rating"], 3.5)

    # BVA: rating 0 / 1 / 5 / 6
    def test_bva_rating(self):
        self.assertFalse(self.e.record_feedback(self.visits, "V001", "tutor", 0, "x")[0])
        self.assertTrue(self.e.record_feedback(self.visits, "V001", "tutor", 1, "Poor")[0])
        self.assertTrue(self.e.record_feedback(self.visits, "V001", "employer", 5)[0])
        self.assertFalse(self.e.record_feedback([completed_visit()], "V001", "tutor", 6)[0])

    # BVA: rating 2 needs a comment, rating 3 does not
    def test_bva_low_rating_comment(self):
        self.assertFalse(self.e.record_feedback(self.visits, "V001", "tutor", 2, " ")[0])
        self.assertTrue(self.e.record_feedback(self.visits, "V001", "tutor", 3)[0])

    # EP: invalid role, rating type, comment type and length
    def test_ep_invalid(self):
        self.assertFalse(self.e.record_feedback(None, "V001", "tutor", 4)[0])
        self.assertFalse(self.e.record_feedback(self.visits, "V001", "student", 4)[0])
        self.assertFalse(self.e.record_feedback(self.visits, "V001", "tutor", 4.5)[0])
        self.assertFalse(self.e.record_feedback(self.visits, "V001", "tutor", True)[0])
        self.assertFalse(self.e.record_feedback(self.visits, "V001", "tutor", 4, 99)[0])
        self.assertFalse(self.e.record_feedback(self.visits, "V001", "tutor", 4, "x" * 501)[0])

    # EP: unknown visit, visit not completed, duplicate feedback
    def test_ep_visit_state(self):
        self.assertFalse(self.e.record_feedback(self.visits, "V999", "tutor", 4)[0])
        scheduled = [dict(completed_visit(), status="scheduled")]
        self.assertFalse(self.e.record_feedback(scheduled, "V001", "tutor", 4)[0])
        self.e.record_feedback(self.visits, "V001", "tutor", 4)
        self.assertFalse(self.e.record_feedback(self.visits, "V001", "tutor", 5)[0])


class TestUpdateScheduleSpec(unittest.TestCase):
    """VM05 update_visit_schedule - EP and BVA."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.visits = []
        self.e.schedule_visit(self.visits, ACCEPTED, "2026-12-10", "initial", TODAY)

    # EP: valid reschedule
    def test_ep_reschedule(self):
        ok, msg = self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-15", "Clash", TODAY)
        self.assertTrue(ok)
        self.assertEqual(self.visits[0]["visit_date"], "2026-12-15")
        self.assertEqual(self.visits[0]["reschedule_count"], 1)

    # EP: cancel with / without reason
    def test_ep_cancel(self):
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "cancel", reason=" ")[0])
        self.assertTrue(self.e.update_visit_schedule(self.visits, "V001", "CANCEL", reason="Ill")[0])
        self.assertEqual(self.visits[0]["status"], "cancelled")

    # EP: invalid action, visit, reason and dates
    def test_ep_invalid(self):
        self.assertFalse(self.e.update_visit_schedule(None, "V001", "cancel", reason="x")[0])
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "delete")[0])
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V999", "cancel", reason="x")[0])
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "cancel", reason=7)[0])
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "15-12-2026")[0])

    # BVA: notice of 1 day (invalid) / 2 days (valid)
    def test_bva_notice(self):
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-15", "", "2026-12-09")[0])
        self.assertTrue(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-15", "", "2026-12-08")[0])

    # BVA: new date today (invalid) / tomorrow (valid); weekend and same date
    def test_bva_new_date(self):
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "reschedule", TODAY, "", TODAY)[0])
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-10", "", TODAY)[0])
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-12", "", TODAY)[0])
        self.assertTrue(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-02", "", TODAY)[0])

    # BVA: 2 reschedules allowed, the 3rd is rejected
    def test_bva_reschedule_limit(self):
        self.assertTrue(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-14")[0])
        self.assertTrue(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-15")[0])
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-16")[0])

    # EP: clash with another visit; non-scheduled visit
    def test_ep_clash_and_state(self):
        self.visits.append(dict(completed_visit("V002", day="2026-12-17"), status="scheduled", visit_type="midpoint"))
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "reschedule", "2026-12-17")[0])
        self.e.update_visit_schedule(self.visits, "V001", "cancel", reason="x")
        self.assertFalse(self.e.update_visit_schedule(self.visits, "V001", "cancel", reason="x")[0])


class TestFlagAtRiskSpec(unittest.TestCase):
    """VM06 flag_at_risk_students - EP and BVA."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    # EP: healthy student is not flagged
    def test_ep_not_at_risk(self):
        visits = [completed_visit(day="2026-11-20")]
        self.assertEqual(self.e.flag_at_risk_students(visits, TODAY), [])
        self.assertFalse(visits[0]["at_risk"])

    # EP: each rule on its own gives a low risk
    def test_ep_single_rules(self):
        missed = [dict(completed_visit(), status="missed")]
        self.assertEqual(self.e.flag_at_risk_students(missed, TODAY)[0]["risk_level"], "low")
        overdue = [dict(completed_visit(day="2026-11-25"), status="scheduled")]
        self.assertEqual(len(self.e.flag_at_risk_students(overdue, TODAY)), 1)
        low = [dict(completed_visit(day="2026-11-25"), tutor_feedback={"rating": 2, "comment": "x"})]
        self.assertEqual(len(self.e.flag_at_risk_students(low, TODAY)), 1)
        self.assertTrue(low[0]["at_risk"])

    # BVA: 1 cancellation (no flag) / 2 cancellations (flag)
    def test_bva_cancellations(self):
        one = [dict(completed_visit("V001"), status="cancelled")]
        self.assertEqual(self.e.flag_at_risk_students(one, TODAY), [])
        two = one + [dict(completed_visit("V002"), status="cancelled")]
        self.assertEqual(len(self.e.flag_at_risk_students(two, TODAY)), 1)

    # BVA: 60 days since last visit (no flag) / 61 days (flag)
    def test_bva_inactivity(self):
        self.assertEqual(self.e.flag_at_risk_students([completed_visit(day="2026-10-02")], TODAY), [])
        self.assertEqual(len(self.e.flag_at_risk_students([completed_visit(day="2026-10-01")], TODAY)), 1)

    # BVA: average rating 2.5 (no flag) vs below 2.5 (flag)
    def test_bva_rating_threshold(self):
        v = dict(completed_visit(day="2026-11-25"),
                 tutor_feedback={"rating": 2, "comment": "x"}, employer_feedback={"rating": 3, "comment": ""})
        self.assertEqual(self.e.flag_at_risk_students([v], TODAY), [])
        self.assertEqual(len(self.e.flag_at_risk_students([v], TODAY, rating_threshold=2.6)), 1)

    # EP: levels and ordering (high before medium before low)
    def test_ep_levels_and_order(self):
        visits = [
            dict(completed_visit("V001", "S003"), status="missed"),
            dict(completed_visit("V002", "S001"), status="missed"),
            dict(completed_visit("V003", "S001", "2026-11-20"), status="scheduled"),
            dict(completed_visit("V004", "S002"), status="missed"),
            dict(completed_visit("V005", "S002", "2026-11-20"), status="scheduled"),
            dict(completed_visit("V006", "S002"), status="cancelled"),
            dict(completed_visit("V007", "S002"), status="cancelled"),
        ]
        result = self.e.flag_at_risk_students(visits, TODAY)
        self.assertEqual([r["student_id"] for r in result], ["S002", "S001", "S003"])
        self.assertEqual([r["risk_level"] for r in result], ["high", "medium", "low"])

    # EP: invalid parameters return []
    def test_ep_invalid(self):
        self.assertEqual(self.e.flag_at_risk_students(None, TODAY), [])
        self.assertEqual(self.e.flag_at_risk_students([], "bad"), [])
        self.assertEqual(self.e.flag_at_risk_students([], TODAY, rating_threshold="3"), [])
        self.assertEqual(self.e.flag_at_risk_students([], TODAY, rating_threshold=True), [])
        self.assertEqual(self.e.flag_at_risk_students([], TODAY, rating_threshold=0.5), [])
        self.assertEqual(self.e.flag_at_risk_students([], TODAY, inactivity_days=0), [])
        self.assertEqual(self.e.flag_at_risk_students(["x", {"status": "missed"}], TODAY), [])


class TestRecordAssessmentSpec(unittest.TestCase):
    """VM07 record_assessment_component - EP and BVA."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.assessments = []
        self.visits = [completed_visit()]

    def add(self, component="report", score=60, weight=40, app=ACCEPTED):
        return self.e.record_assessment_component(self.assessments, self.visits, app, component, score, weight)

    # EP: valid new component, then valid update of the same component
    def test_ep_record_and_update(self):
        self.assertEqual(self.add(), (True, "Component report recorded; total weight 40."))
        self.assertEqual(self.add(score=70, weight=50), (True, "Component report updated; total weight 50."))
        self.assertEqual(self.assessments[0]["components"]["report"], {"score": 70.0, "weight": 50})

    # EP: invalid application, component and input types
    def test_ep_invalid(self):
        self.assertFalse(self.e.record_assessment_component(None, [], ACCEPTED, "report", 60, 40)[0])
        self.assertFalse(self.add(app="A001")[0])
        self.assertFalse(self.add(app=dict(ACCEPTED, status="offer_sent"))[0])
        self.assertFalse(self.add(app=dict(ACCEPTED, application_id=""))[0])
        self.assertFalse(self.add(component="essay")[0])
        self.assertFalse(self.add(score="60")[0])
        self.assertFalse(self.add(score=True)[0])
        self.assertFalse(self.add(weight=40.0)[0])

    # BVA: score -0.01 / 0 / 100 / 100.01
    def test_bva_score(self):
        self.assertFalse(self.add(score=-0.01)[0])
        self.assertTrue(self.add(component="report", score=0, weight=10)[0])
        self.assertTrue(self.add(component="logbook", score=100, weight=10)[0])
        self.assertFalse(self.add(component="presentation", score=100.01, weight=10)[0])

    # BVA: weight 0 / 1 / 100 / 101 and total weight 100 / 101
    def test_bva_weight(self):
        self.assertFalse(self.add(weight=0)[0])
        self.assertFalse(self.add(weight=101)[0])
        self.assertTrue(self.add(component="report", weight=1)[0])
        self.assertTrue(self.add(component="report", weight=100)[0])
        self.assertTrue(self.add(component="report", weight=60)[0])
        self.assertTrue(self.add(component="logbook", weight=40)[0])
        self.assertFalse(self.add(component="presentation", weight=1)[0])

    # EP: no completed visit yet; finalised assessment is locked
    def test_ep_visit_and_lock(self):
        self.visits[0]["status"] = "scheduled"
        self.assertFalse(self.add()[0])
        self.visits[0]["status"] = "completed"
        self.add()
        self.assessments[0]["final_mark"] = 65.0
        self.assertFalse(self.add(component="logbook")[0])


class TestFinalMarkSpec(unittest.TestCase):
    """VM08 calculate_final_mark - EP and BVA on grade boundaries."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def record(self, *parts):
        comps = {name: {"score": score, "weight": weight} for name, score, weight in parts}
        return [{"application_id": "A001", "student_id": "S001", "components": comps,
                 "final_mark": None, "grade": None}]

    def mark(self, score, visits=None):
        data = self.record(("report", score, 100))
        ok, msg = self.e.calculate_final_mark(data, visits or [], "A001")
        return ok, data[0]["final_mark"], data[0]["grade"]

    # EP: weighted average of two components
    def test_ep_weighted(self):
        data = self.record(("report", 80, 60), ("logbook", 50, 40))
        self.assertEqual(self.e.calculate_final_mark(data, [], "A001"), (True, "Final mark 68.0 (2:1)."))

    # BVA: each grade boundary and the value just below it
    def test_bva_grades(self):
        cases = [(70, "First"), (69.99, "2:1"), (60, "2:1"), (59.99, "2:2"),
                 (50, "2:2"), (49.99, "Third"), (40, "Third"), (39.99, "Fail"), (100, "First"), (30, "Fail")]
        for score, grade in cases:
            self.assertEqual(self.mark(score)[2], grade, score)

    # BVA: component score 29.99 caps the mark at 39; 30 does not
    def test_bva_component_fail_cap(self):
        data = self.record(("report", 100, 80), ("logbook", 29.99, 20))
        self.e.calculate_final_mark(data, [], "A001")
        self.assertEqual((data[0]["final_mark"], data[0]["grade"]), (39.0, "Fail"))
        data = self.record(("report", 100, 80), ("logbook", 30, 20))
        self.e.calculate_final_mark(data, [], "A001")
        self.assertEqual(data[0]["final_mark"], 86.0)

    # BVA: missed visit penalty 0 / 1 / 3 / 4 visits (capped at 15)
    def test_bva_penalty(self):
        def missed(n):
            return [dict(completed_visit("V%03d" % i), status="missed") for i in range(n)]
        self.assertEqual(self.mark(80, missed(1))[1], 75.0)
        self.assertEqual(self.mark(80, missed(3))[1], 65.0)
        self.assertEqual(self.mark(80, missed(4))[1], 65.0)
        self.assertEqual(self.mark(10, missed(3))[1], 0.0)

    # EP: invalid inputs, missing record, weights not 100, already final
    def test_ep_invalid(self):
        e = self.e
        self.assertFalse(e.calculate_final_mark(None, [], "A001")[0])
        self.assertFalse(e.calculate_final_mark([], [], " ")[0])
        self.assertFalse(e.calculate_final_mark(self.record(("report", 80, 100)), [], "A999")[0])
        self.assertFalse(e.calculate_final_mark(self.record(("report", 80, 90)), [], "A001")[0])
        self.assertFalse(e.calculate_final_mark(self.record(), [], "A001")[0])
        data = self.record(("report", 80, 100))
        e.calculate_final_mark(data, [], "A001")
        self.assertFalse(e.calculate_final_mark(data, [], "A001")[0])

    # EP: at-risk visit asks for moderation
    def test_ep_moderation(self):
        data = self.record(("report", 80, 100))
        ok, msg = self.e.calculate_final_mark(data, [dict(completed_visit(), at_risk=True)], "A001")
        self.assertTrue(data[0]["moderation_required"])
        self.assertIn("Moderation", msg)


class TestMonitoringReportSpec(unittest.TestCase):
    """VM09 generate_monitoring_report - EP and BVA."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.visits = [
            completed_visit("V001", "S001", "2026-11-20"),
            dict(completed_visit("V002", "S001", "2026-12-15"), status="scheduled"),
            dict(completed_visit("V003", "S002", "2026-11-25"), status="missed", at_risk=True),
            dict(completed_visit("V004", "S002", "2026-12-16"), status="scheduled", at_risk=True),
        ]
        self.assessments = [{"application_id": "A001", "student_id": "S001", "final_mark": 72.0, "grade": "First"}]

    # EP: full cohort report
    def test_ep_cohort(self):
        r = self.e.generate_monitoring_report(self.visits, self.assessments, TODAY)
        self.assertEqual(r["total_visits"], 4)
        self.assertEqual(r["status_counts"]["scheduled"], 2)
        self.assertEqual(r["completion_rate"], 50.0)
        self.assertEqual([s["student_id"] for s in r["students"]], ["S001", "S002"])
        self.assertEqual(r["grade_distribution"], {"First": 1})
        self.assertEqual(r["average_final_mark"], 72.0)
        self.assertIsNone(r["students"][1]["final_mark"])

    # EP: student filter and at-risk-only filter
    def test_ep_filters(self):
        r = self.e.generate_monitoring_report(self.visits, self.assessments, TODAY, student_id="S002")
        self.assertEqual(r["total_visits"], 2)
        r = self.e.generate_monitoring_report(self.visits, self.assessments, TODAY, at_risk_only=True)
        self.assertEqual([s["student_id"] for s in r["students"]], ["S002"])
        self.assertIsNone(r["average_final_mark"])

    # BVA: upcoming window 14 days (included) / 15 days (excluded)
    def test_bva_upcoming(self):
        self.assertEqual(self.e.generate_monitoring_report(self.visits, [], TODAY)["upcoming_visits"], ["V002"])
        self.assertEqual(self.e.generate_monitoring_report(self.visits, [], "2026-12-02")["upcoming_visits"], ["V002", "V004"])

    # EP: invalid inputs give an empty report
    def test_ep_invalid(self):
        for args in ((None, []), ([], None)):
            self.assertEqual(self.e.generate_monitoring_report(*args)["total_visits"], 0)
        self.assertEqual(self.e.generate_monitoring_report(self.visits, [], "bad")["total_visits"], 0)
        self.assertEqual(self.e.generate_monitoring_report(self.visits, [], TODAY, student_id=" ")["total_visits"], 0)

    # BVA: no completed or missed visits -> completion rate 0
    def test_bva_no_attempts(self):
        r = self.e.generate_monitoring_report([self.visits[1]], [], TODAY)
        self.assertEqual(r["completion_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()
