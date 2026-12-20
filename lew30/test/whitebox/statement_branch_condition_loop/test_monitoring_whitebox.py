"""White-box tests for PlacementMonitoringEngine.

Techniques: statement coverage, branch (decision) coverage, condition
coverage and loop coverage (0, 1 and many iterations). Each test names the
decisions it exercises so the coverage report can be traced back to code.
"""

import json
import os
import tempfile
import unittest
from src.placement_monitoring import PlacementMonitoringEngine

TODAY = "2026-12-01"
APP = {"application_id": "A001", "student_id": "S001", "placement_id": "P001", "status": "accepted"}


def visit(visit_id="V001", status="scheduled", day="2026-12-10", **extra):
    record = {"visit_id": visit_id, "application_id": "A001", "student_id": "S001",
              "visit_date": day, "visit_type": "initial", "status": status,
              "reschedule_count": 0, "tutor_feedback": None, "employer_feedback": None}
    record.update(extra)
    return record


class TestPersistenceAndHelpersWhiteBox(unittest.TestCase):
    """load_visits / save_visits / helpers - statement and branch coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.folder = tempfile.mkdtemp()

    # Branch: file missing -> []; valid list -> list; non-list -> []; bad JSON -> []
    def test_branch_load(self):
        path = os.path.join(self.folder, "visits.json")
        self.assertEqual(self.e.load_visits(path), [])
        self.assertTrue(self.e.save_visits([visit()], path))
        self.assertEqual(self.e.load_visits(path)[0]["visit_id"], "V001")
        with open(path, "w") as handle:
            json.dump({"not": "a list"}, handle)
        self.assertEqual(self.e.load_visits(path), [])
        with open(path, "w") as handle:
            handle.write("{broken")
        self.assertEqual(self.e.load_visits(path), [])

    # Branch: non-list rejected; nested folder created; OSError -> False
    def test_branch_save(self):
        self.assertFalse(self.e.save_visits("bad", os.path.join(self.folder, "x.json")))
        self.assertTrue(self.e.save_visits([], os.path.join(self.folder, "sub", "v.json")))
        self.assertFalse(self.e.save_visits([], self.folder))  # path is a directory

    # Loop coverage for _next_visit_id: 0, 1 and many records (with skips)
    def test_loop_next_visit_id(self):
        self.assertEqual(self.e._next_visit_id([]), "V001")
        self.assertEqual(self.e._next_visit_id([visit("V004")]), "V005")
        self.assertEqual(self.e._next_visit_id(["x", visit("Vabc"), visit("V002"), visit("V010")]), "V011")

    # Branch: _find with a non-list, a skipped item and a miss
    def test_branch_find(self):
        self.assertIsNone(self.e._find(None, "V001"))
        self.assertIsNone(self.e._find(["x", visit()], "V002"))


class TestScheduleVisitWhiteBox(unittest.TestCase):
    """VM01 schedule_visit - statement, branch, condition and loop coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    # Condition coverage for the first guard: (visits not list) OR (app not dict)
    def test_condition_guard(self):
        self.assertFalse(self.e.schedule_visit("x", APP, "2026-12-10", "initial", TODAY)[0])  # T, -
        self.assertFalse(self.e.schedule_visit([], None, "2026-12-10", "initial", TODAY)[0])  # F, T

    # Condition coverage: visit_date invalid (T,-) and current_date invalid (F,T)
    def test_condition_dates(self):
        self.assertFalse(self.e.schedule_visit([], APP, "bad", "initial", TODAY)[0])
        self.assertFalse(self.e.schedule_visit([], APP, "2026-12-10", "initial", "bad")[0])

    # Branch: each early return in order
    def test_branch_returns(self):
        e = self.e
        self.assertIn("accepted", e.schedule_visit([], dict(APP, status="x"), "2026-12-10", "initial", TODAY)[1])
        self.assertIn("application_id", e.schedule_visit([], dict(APP, application_id=""), "2026-12-10", "initial", TODAY)[1])
        self.assertIn("Visit type", e.schedule_visit([], APP, "2026-12-10", None, TODAY)[1])
        self.assertIn("past", e.schedule_visit([], APP, "2026-11-30", "initial", TODAY)[1])
        self.assertIn("year", e.schedule_visit([], APP, "2028-01-03", "initial", TODAY)[1])
        self.assertIn("weekend", e.schedule_visit([], APP, "2026-12-05", "initial", TODAY)[1])

    # Loop coverage over active visits: 0 items, 1 item, many items (with a skip)
    def test_loop_active_visits(self):
        self.assertTrue(self.e.schedule_visit([], APP, "2026-12-10", "initial", TODAY)[0])
        one = [visit()]
        self.assertIn("already booked", self.e.schedule_visit(one, APP, "2026-12-11", "initial", TODAY)[1])
        many = ["x", visit(), visit("V002", visit_type="midpoint", day="2027-01-14"),
                visit("V003", application_id="A999", visit_type="final")]
        self.assertTrue(self.e.schedule_visit(many, APP, "2027-03-04", "final", TODAY)[0])

    # Branch: previous type missing / earlier date not before / success
    def test_branch_order_rule(self):
        self.assertIn("first", self.e.schedule_visit([], APP, "2026-12-10", "final", TODAY)[1])
        self.assertIn("after", self.e.schedule_visit([visit(day="2026-12-15")], APP, "2026-12-14", "midpoint", TODAY)[1])
        self.assertIn("Another visit", self.e.schedule_visit([visit()], APP, "2026-12-10", "midpoint", TODAY)[1])


class TestRecordOutcomeWhiteBox(unittest.TestCase):
    """VM02 record_visit_outcome - statement, branch and condition coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    # Statement + branch: every return statement is reached
    def test_branch_all_returns(self):
        e = self.e
        self.assertIn("Invalid", e.record_visit_outcome("x", "V001", "completed")[1])
        self.assertIn("Outcome", e.record_visit_outcome([visit()], "V001", "cancelled")[1])
        self.assertIn("not found", e.record_visit_outcome([visit()], "V002", "completed")[1])
        self.assertIn("Only scheduled", e.record_visit_outcome([visit(status="missed")], "V001", "completed")[1])
        self.assertIn("valid", e.record_visit_outcome([visit(day="bad")], "V001", "completed", "", TODAY)[1])
        self.assertIn("before", e.record_visit_outcome([visit()], "V001", "completed", "", TODAY)[1])
        self.assertIn("text", e.record_visit_outcome([visit()], "V001", "completed", None, "2026-12-10")[1])
        self.assertIn("500", e.record_visit_outcome([visit()], "V001", "completed", "y" * 501, "2026-12-10")[1])
        self.assertIn("reason", e.record_visit_outcome([visit()], "V001", "missed", "", "2026-12-10")[1])
        self.assertIn("marked", e.record_visit_outcome([visit()], "V001", "missed", "ill", "2026-12-10")[1])

    # Condition coverage: outcome not str (T) / str but not allowed (F, T) / allowed (F, F)
    def test_condition_outcome(self):
        self.assertFalse(self.e.record_visit_outcome([visit()], "V001", 1, "", "2026-12-10")[0])
        self.assertFalse(self.e.record_visit_outcome([visit()], "V001", "late", "", "2026-12-10")[0])
        self.assertTrue(self.e.record_visit_outcome([visit()], "V001", "completed", "", "2026-12-10")[0])

    # Condition coverage: (result == missed) AND (not cleaned)
    def test_condition_missed_reason(self):
        self.assertTrue(self.e.record_visit_outcome([visit()], "V001", "completed", "", "2026-12-10")[0])  # F, T
        self.assertTrue(self.e.record_visit_outcome([visit()], "V001", "missed", "ok", "2026-12-10")[0])   # T, F
        self.assertFalse(self.e.record_visit_outcome([visit()], "V001", "missed", "", "2026-12-10")[0])    # T, T

    # Condition: stored visit date valid but current date invalid
    def test_condition_current_date(self):
        self.assertFalse(self.e.record_visit_outcome([visit()], "V001", "completed", "", "2026/12/10")[0])


class TestVisitHistoryWhiteBox(unittest.TestCase):
    """VM03 get_visit_history - branch, condition and loop coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.visits = [visit("V001", "completed", "2026-12-03"),
                       visit("V002", "scheduled", "2026-12-20", visit_type="midpoint"),
                       visit("V003", "missed", "2026-12-08", student_id="S002")]

    # Branch: every guard clause returns []
    def test_branch_guards(self):
        e = self.e
        self.assertEqual(e.get_visit_history("x"), [])
        self.assertEqual(e.get_visit_history(self.visits, status="bad"), [])
        self.assertEqual(e.get_visit_history(self.visits, visit_type="bad"), [])
        self.assertEqual(e.get_visit_history(self.visits, date_from="bad"), [])
        self.assertEqual(e.get_visit_history(self.visits, date_to="bad"), [])
        self.assertEqual(e.get_visit_history(self.visits, date_from="2026-12-10", date_to="2026-12-01"), [])

    # Loop coverage: 0 iterations, 1 iteration, many iterations
    def test_loop(self):
        self.assertEqual(self.e.get_visit_history([]), [])
        self.assertEqual(len(self.e.get_visit_history([visit()])), 1)
        self.assertEqual(len(self.e.get_visit_history(self.visits + ["skip"])), 3)

    # Branch: each 'continue' inside the loop is taken
    def test_branch_continue(self):
        e = self.e
        self.assertEqual([v["visit_id"] for v in e.get_visit_history(self.visits, student_id="S002")], ["V003"])
        self.assertEqual([v["visit_id"] for v in e.get_visit_history(self.visits, status="scheduled")], ["V002"])
        self.assertEqual([v["visit_id"] for v in e.get_visit_history(self.visits, visit_type="midpoint")], ["V002"])
        self.assertEqual([v["visit_id"] for v in e.get_visit_history(self.visits, date_from="2026-12-08")], ["V003", "V002"])
        self.assertEqual([v["visit_id"] for v in e.get_visit_history(self.visits, date_to="2026-12-08")], ["V001", "V003"])

    # Condition coverage for the range check: from only / to only / both valid
    def test_condition_range(self):
        self.assertEqual(len(self.e.get_visit_history(self.visits, date_from="2026-12-01", date_to="2026-12-31")), 3)
        self.assertEqual(self.e.get_visit_history(self.visits, newest_first=True)[0]["visit_id"], "V002")


class TestRecordFeedbackWhiteBox(unittest.TestCase):
    """VM04 record_feedback - statement, branch and condition coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    # Statement + branch: every return statement is reached
    def test_branch_all_returns(self):
        e = self.e
        done = lambda: [visit(status="completed")]
        self.assertIn("Invalid", e.record_feedback(None, "V001", "tutor", 4)[1])
        self.assertIn("Role", e.record_feedback(done(), "V001", 5, 4)[1])
        self.assertIn("whole", e.record_feedback(done(), "V001", "tutor", "4")[1])
        self.assertIn("between", e.record_feedback(done(), "V001", "tutor", 9)[1])
        self.assertIn("text", e.record_feedback(done(), "V001", "tutor", 4, [])[1])
        self.assertIn("500", e.record_feedback(done(), "V001", "tutor", 4, "z" * 501)[1])
        self.assertIn("required", e.record_feedback(done(), "V001", "tutor", 1)[1])
        self.assertIn("not found", e.record_feedback(done(), "V009", "tutor", 4)[1])
        self.assertIn("completed", e.record_feedback([visit()], "V001", "tutor", 4)[1])
        filled = [visit(status="completed", employer_feedback={"rating": 3, "comment": ""})]
        self.assertIn("already", e.record_feedback(filled, "V001", "employer", 4)[1])
        self.assertIn("both", e.record_feedback(filled, "V001", "tutor", 5)[1])
        self.assertEqual(filled[0]["average_rating"], 4.0)
        self.assertIn("Employer feedback saved", e.record_feedback(done(), "V001", "employer", 4)[1])

    # Condition coverage: (isinstance bool) OR (not int)
    def test_condition_rating_type(self):
        self.assertFalse(self.e.record_feedback([visit(status="completed")], "V001", "tutor", False)[0])  # T, -
        self.assertFalse(self.e.record_feedback([visit(status="completed")], "V001", "tutor", 3.0)[0])    # F, T
        self.assertTrue(self.e.record_feedback([visit(status="completed")], "V001", "tutor", 3)[0])       # F, F

    # Condition coverage: (rating <= 2) AND (not cleaned)
    def test_condition_low_rating(self):
        self.assertTrue(self.e.record_feedback([visit(status="completed")], "V001", "tutor", 4)[0])         # F, T
        self.assertTrue(self.e.record_feedback([visit(status="completed")], "V001", "tutor", 2, "late")[0])  # T, F
        self.assertFalse(self.e.record_feedback([visit(status="completed")], "V001", "tutor", 2)[0])         # T, T


class TestUpdateScheduleWhiteBox(unittest.TestCase):
    """VM05 update_visit_schedule - statement, branch, condition and loop coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    # Statement + branch: every return statement is reached
    def test_branch_all_returns(self):
        e = self.e
        self.assertIn("Invalid", e.update_visit_schedule(None, "V001", "cancel")[1])
        self.assertIn("Action", e.update_visit_schedule([visit()], "V001", None)[1])
        self.assertIn("not found", e.update_visit_schedule([visit()], "V002", "cancel")[1])
        self.assertIn("Only scheduled", e.update_visit_schedule([visit(status="missed")], "V001", "cancel")[1])
        self.assertIn("text", e.update_visit_schedule([visit()], "V001", "cancel", reason=None)[1])
        self.assertIn("required", e.update_visit_schedule([visit()], "V001", "cancel")[1])
        self.assertIn("cancelled", e.update_visit_schedule([visit()], "V001", "cancel", reason="ill")[1])
        self.assertIn("valid", e.update_visit_schedule([visit()], "V001", "reschedule", None)[1])
        self.assertIn("Stored", e.update_visit_schedule([visit(day="x")], "V001", "reschedule", "2026-12-14")[1])
        self.assertIn("notice", e.update_visit_schedule([visit(day="2026-12-02")], "V001", "reschedule", "2026-12-14")[1])
        self.assertIn("twice", e.update_visit_schedule([visit(reschedule_count=2)], "V001", "reschedule", "2026-12-14")[1])
        self.assertIn("future", e.update_visit_schedule([visit()], "V001", "reschedule", "2026-11-30")[1])
        self.assertIn("same", e.update_visit_schedule([visit()], "V001", "reschedule", "2026-12-10")[1])
        self.assertIn("weekend", e.update_visit_schedule([visit()], "V001", "reschedule", "2026-12-19")[1])
        self.assertIn("moved", e.update_visit_schedule([visit()], "V001", "reschedule", "2026-12-14")[1])

    # Condition: new_date invalid (T, -) / current_date invalid (F, T)
    def test_condition_dates(self):
        self.assertFalse(self.e.update_visit_schedule([visit()], "V001", "reschedule", "bad", "", TODAY)[0])
        self.assertFalse(self.e.update_visit_schedule([visit()], "V001", "reschedule", "2026-12-14", "", "bad")[0])

    # Condition coverage of the clash check: each conjunct false once, then all true
    def test_condition_clash(self):
        base = visit()
        others = [
            "x",                                                       # not a dict
            visit("V002", application_id="A999", day="2026-12-14"),   # other application
            visit("V003", status="cancelled", day="2026-12-14"),     # cancelled
            visit("V004", day="2026-12-15"),                          # different date
        ]
        self.assertTrue(self.e.update_visit_schedule([base] + others, "V001", "reschedule", "2026-12-14")[0])
        clash = [visit(), visit("V002", day="2026-12-14")]
        self.assertIn("Another", self.e.update_visit_schedule(clash, "V001", "reschedule", "2026-12-14")[1])

    # Branch: reason stored only when given; missing counter treated as 0
    def test_branch_reason_and_counter(self):
        v = visit()
        del v["reschedule_count"]
        self.assertTrue(self.e.update_visit_schedule([v], "V001", "reschedule", "2026-12-14")[0])
        self.assertNotIn("reschedule_reason", v)
        self.assertEqual(v["reschedule_count"], 1)
        self.assertTrue(self.e.update_visit_schedule([v], "V001", "reschedule", "2026-12-15", "Clash")[0])
        self.assertEqual(v["reschedule_reason"], "Clash")


class TestFlagAtRiskWhiteBox(unittest.TestCase):
    """VM06 flag_at_risk_students - branch, condition and loop coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    # Branch: each guard clause
    def test_branch_guards(self):
        e = self.e
        self.assertEqual(e.flag_at_risk_students("x", TODAY), [])
        self.assertEqual(e.flag_at_risk_students([], None), [])
        self.assertEqual(e.flag_at_risk_students([], TODAY, rating_threshold=False), [])
        self.assertEqual(e.flag_at_risk_students([], TODAY, rating_threshold=None), [])
        self.assertEqual(e.flag_at_risk_students([], TODAY, rating_threshold=6), [])
        self.assertEqual(e.flag_at_risk_students([], TODAY, inactivity_days=True), [])
        self.assertEqual(e.flag_at_risk_students([], TODAY, inactivity_days=7.5), [])
        self.assertEqual(e.flag_at_risk_students([], TODAY, inactivity_days=-1), [])

    # Loop coverage (outer): 0 students, 1 student, many students
    def test_loop_students(self):
        self.assertEqual(self.e.flag_at_risk_students([], TODAY), [])
        self.assertEqual(len(self.e.flag_at_risk_students([visit(status="missed")], TODAY)), 1)
        many = [visit("V%03d" % i, "missed", student_id="S%03d" % i) for i in range(1, 6)]
        self.assertEqual(len(self.e.flag_at_risk_students(many, TODAY)), 5)

    # Branch: every status branch inside the inner loop, plus unknown status
    def test_branch_status(self):
        records = [
            visit("V001", "completed", "2026-11-20"),
            visit("V002", "completed", "2026-11-10"),   # older completed: day > last is False
            visit("V003", "scheduled", "2026-12-15"),   # future scheduled: not overdue
            visit("V004", "scheduled", "bad-date"),     # invalid scheduled date
            visit("V005", "unknown", "2026-11-01"),     # matches no branch
        ]
        self.assertEqual(self.e.flag_at_risk_students(records, TODAY), [])

    # Condition: feedback dict with int rating counted; non-dict or non-int ignored
    def test_condition_feedback(self):
        records = [visit("V001", "completed", "2026-11-20",
                         tutor_feedback={"rating": 1}, employer_feedback="bad"),
                   visit("V002", "completed", "2026-11-21", tutor_feedback={"rating": "5"})]
        result = self.e.flag_at_risk_students(records, TODAY)
        self.assertEqual(result[0]["reasons"], ["Average rating below 2.5."])

    # Branch: all five reasons -> high; ordering by level then student_id
    def test_branch_all_reasons(self):
        records = [
            visit("V001", "missed", "2026-08-01"),
            visit("V002", "cancelled"), visit("V003", "cancelled"),
            visit("V004", "scheduled", "2026-11-01"),
            visit("V005", "completed", "2026-08-02", tutor_feedback={"rating": 1}),
        ]
        result = self.e.flag_at_risk_students(records, TODAY)
        self.assertEqual(result[0]["risk_level"], "high")
        self.assertEqual(len(result[0]["reasons"]), 5)


class TestRecordAssessmentWhiteBox(unittest.TestCase):
    """VM07 record_assessment_component - statement, branch, condition and loop coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.done = [visit(status="completed")]

    def call(self, assessments=None, visits=None, application=APP, component="report", score=60, weight=40):
        assessments = [] if assessments is None else assessments
        visits = self.done if visits is None else visits
        return self.e.record_assessment_component(assessments, visits, application, component, score, weight)

    # Statement + branch: every return statement is reached
    def test_branch_all_returns(self):
        self.assertIn("Invalid assessments", self.e.record_assessment_component([], "x", APP, "report", 1, 1)[1])
        self.assertIn("Invalid application", self.call(application=[])[1])
        self.assertIn("accepted", self.call(application=dict(APP, status="approved"))[1])
        self.assertIn("application_id", self.call(application=dict(APP, application_id=None))[1])
        self.assertIn("Component", self.call(component=None)[1])
        self.assertIn("number", self.call(score=None)[1])
        self.assertIn("between 0", self.call(score=101)[1])
        self.assertIn("whole", self.call(weight=False)[1])
        self.assertIn("between 1", self.call(weight=-1)[1])
        self.assertIn("completed visit", self.call(visits=[visit()])[1])
        self.assertIn("finalised", self.call(assessments=[{"application_id": "A001", "final_mark": 50}])[1])
        full = [{"application_id": "A001", "final_mark": None, "components": {"logbook": {"score": 1, "weight": 70}}}]
        self.assertIn("exceed", self.call(assessments=full)[1])
        self.assertIn("recorded", self.call()[1])

    # Statement coverage: assessment persistence wrappers round-trip a record
    def test_statement_assessment_files(self):
        path = os.path.join(tempfile.mkdtemp(), "assessments.json")
        self.assertEqual(self.e.load_assessments(path), [])
        self.assertTrue(self.e.save_assessments([{"application_id": "A001"}], path))
        self.assertEqual(self.e.load_assessments(path), [{"application_id": "A001"}])

    # Condition coverage: (score is bool) OR (not number)
    def test_condition_score_type(self):
        self.assertFalse(self.call(score=False)[0])  # T, -
        self.assertFalse(self.call(score=[1])[0])    # F, T
        self.assertTrue(self.call(score=55.5)[0])    # F, F

    # Loop coverage for the completed-visit filter: 0, 1, many (with skips)
    def test_loop_visits(self):
        self.assertFalse(self.call(visits=[])[0])
        self.assertTrue(self.call(visits=[visit(status="completed")])[0])
        many = ["x", visit("V002", application_id="A999", status="completed"), visit("V003"), visit("V004", status="completed")]
        self.assertTrue(self.call(visits=many)[0])

    # Loop coverage for the record search and weight sum (skipping bad items)
    def test_loop_records(self):
        existing = ["bad", {"application_id": "A999"},
                    {"application_id": "A001", "final_mark": None,
                     "components": {"logbook": {"score": 50, "weight": 30}, "junk": "x"}}]
        self.assertIn("total weight 70", self.call(assessments=existing)[1])
        self.assertEqual(len(existing), 3)


class TestFinalMarkWhiteBox(unittest.TestCase):
    """VM08 calculate_final_mark - statement, branch, condition and loop coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def data(self, comps, **extra):
        record = {"application_id": "A001", "components": comps, "final_mark": None}
        record.update(extra)
        return [record]

    # Statement + branch: every return statement is reached
    def test_branch_all_returns(self):
        e = self.e
        self.assertIn("Invalid assessments", e.calculate_final_mark([], None, "A001")[1])
        self.assertIn("application_id", e.calculate_final_mark([], [], None)[1])
        self.assertIn("No assessment found", e.calculate_final_mark(["x"], [], "A001")[1])
        self.assertIn("already", e.calculate_final_mark(self.data({}, final_mark=1), [], "A001")[1])
        self.assertIn("No assessment components", e.calculate_final_mark(self.data("x"), [], "A001")[1])
        self.assertIn("Corrupt", e.calculate_final_mark(self.data({"report": 5}), [], "A001")[1])
        self.assertIn("total 100", e.calculate_final_mark(self.data({"report": {"score": 5, "weight": 50}}), [], "A001")[1])
        self.assertIn("Final mark 75.0 (First).", e.calculate_final_mark(self.data({"report": {"score": 75, "weight": 100}}), [], "A001")[1])

    # Condition coverage: (failed_component) AND (mark > 39)
    def test_condition_cap(self):
        cases = [({"report": {"score": 90, "weight": 100}}, 90.0),                                    # F, T
                 ({"report": {"score": 20, "weight": 50}, "logbook": {"score": 50, "weight": 50}}, 35.0),  # T, F
                 ({"report": {"score": 20, "weight": 10}, "logbook": {"score": 90, "weight": 90}}, 39.0)]  # T, T
        for comps, expected in cases:
            d = self.data(comps)
            self.e.calculate_final_mark(d, [], "A001")
            self.assertEqual(d[0]["final_mark"], expected)

    # Loop coverage over visits: 0, 1, many (skip non-dict and other applications)
    def test_loop_visits(self):
        comps = {"report": {"score": 80, "weight": 100}}
        for visits, expected in (([], 80.0), ([visit(status="missed")], 75.0),
                                 (["x", visit("V2", application_id="A9", status="missed"),
                                   visit("V3", status="missed"), visit("V4", status="completed", at_risk=True)], 75.0)):
            d = self.data(dict(comps))
            self.e.calculate_final_mark(d, visits, "A001")
            self.assertEqual(d[0]["final_mark"], expected)

    # Loop coverage for the grade boundaries: 1st, 2nd, 4th iteration and fall-through
    def test_loop_grades(self):
        for score, grade in ((95, "First"), (65, "2:1"), (45, "Third"), (10, "Fail")):
            d = self.data({"report": {"score": score, "weight": 100}})
            self.e.calculate_final_mark(d, [], "A001")
            self.assertEqual(d[0]["grade"], grade)


class TestMonitoringReportWhiteBox(unittest.TestCase):
    """VM09 generate_monitoring_report - statement, branch, condition and loop coverage."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    # Branch: every guard returns the empty report
    def test_branch_guards(self):
        e = self.e
        self.assertEqual(e.generate_monitoring_report("x", [])["students"], [])
        self.assertEqual(e.generate_monitoring_report([], {})["students"], [])
        self.assertEqual(e.generate_monitoring_report([visit()], [], None)["total_visits"], 0)
        self.assertEqual(e.generate_monitoring_report([visit()], [], TODAY, student_id=5)["total_visits"], 0)

    # Loop coverage: 0 visits, 1 visit, many visits with skipped items
    def test_loop_visits(self):
        self.assertEqual(self.e.generate_monitoring_report([], [], TODAY)["total_visits"], 0)
        self.assertEqual(self.e.generate_monitoring_report([visit()], [], TODAY)["total_visits"], 1)
        many = ["x", {"status": "completed"}, visit("V1"), visit("V2", student_id="S002"), visit("V3", "unknown")]
        r = self.e.generate_monitoring_report(many, [], TODAY, student_id="S001")
        self.assertEqual(r["total_visits"], 2)
        self.assertEqual(sum(r["status_counts"].values()), 1)

    # Branch: status branches and the upcoming window (past / in window / beyond / bad date)
    def test_branch_status_and_window(self):
        visits = [visit("V1", "completed"), visit("V2", "missed"), visit("V3", "cancelled"),
                  visit("V4", "scheduled", "2026-11-30"), visit("V5", "scheduled", "2026-12-10"),
                  visit("V6", "scheduled", "2027-01-30"), visit("V7", "scheduled", "nope")]
        r = self.e.generate_monitoring_report(visits, [], TODAY)
        self.assertEqual(r["upcoming_visits"], ["V5"])
        row = r["students"][0]
        self.assertEqual((row["visits"], row["completed"], row["missed"]), (7, 1, 1))

    # Branch/condition: marks skipped for bad records; non-numeric mark not averaged
    def test_branch_marks(self):
        assessments = ["x", {"student_id": None},
                       {"student_id": "S001", "final_mark": None, "grade": None},
                       {"student_id": "S002", "final_mark": 55, "grade": "2:2"}]
        visits = [visit("V1"), visit("V2", student_id="S002", at_risk=True)]
        r = self.e.generate_monitoring_report(visits, assessments, TODAY)
        self.assertEqual(r["grade_distribution"], {"2:2": 1})
        self.assertEqual(r["average_final_mark"], 55.0)
        r = self.e.generate_monitoring_report(visits, assessments, TODAY, at_risk_only=True)
        self.assertEqual([s["student_id"] for s in r["students"]], ["S002"])


if __name__ == "__main__":
    unittest.main()
