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


if __name__ == "__main__":
    unittest.main()
