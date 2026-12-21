"""Black-box random-based tests for PlacementMonitoringEngine.

Technique: random testing. Inputs are generated from a fixed seed so every
run is repeatable, and each result is checked against properties from the
specification (an oracle) rather than hard-coded expected values.
"""

import random
import unittest
from datetime import datetime, timedelta
from src.placement_monitoring import PlacementMonitoringEngine

SEED = 3095
RUNS = 300
TODAY = "2026-12-01"
STATUSES = ["accepted", "submitted", "rejected", "withdrawn", "", None]
TYPES = ["initial", "midpoint", "final", "INITIAL", "other", "", None]


def random_date(rng):
    """Random date string, sometimes malformed."""
    if rng.random() < 0.1:
        return rng.choice(["", "2026/12/10", "2026-02-30", None, "abc"])
    day = datetime(2026, 11, 1) + timedelta(days=rng.randint(0, 420))
    return day.strftime("%Y-%m-%d")


class TestScheduleVisitRandom(unittest.TestCase):
    """VM01 schedule_visit - random-based testing."""

    def test_random_schedule_properties(self):
        rng = random.Random(SEED)
        e = PlacementMonitoringEngine()
        for _ in range(RUNS):
            visits = []
            app = {"application_id": "A001", "student_id": "S001",
                   "placement_id": "P001", "status": rng.choice(STATUSES)}
            day = random_date(rng)
            v_type = rng.choice(TYPES)
            ok, msg = e.schedule_visit(visits, app, day, v_type, TODAY)
            self.assertIsInstance(msg, str)
            # Oracle: an empty history can only ever accept an initial visit
            # for an accepted application on a valid future weekday.
            if ok:
                self.assertEqual(app["status"], "accepted")
                self.assertEqual(visits[0]["visit_type"], "initial")
                self.assertGreaterEqual(visits[0]["visit_date"], TODAY)
                self.assertLess(datetime.strptime(day, "%Y-%m-%d").weekday(), 5)
                self.assertEqual(len(visits), 1)
            else:
                self.assertEqual(visits, [])


class TestRecordOutcomeRandom(unittest.TestCase):
    """VM02 record_visit_outcome - random-based testing."""

    def test_random_outcome_properties(self):
        rng = random.Random(SEED + 2)
        e = PlacementMonitoringEngine()
        for _ in range(RUNS):
            visits = [{"visit_id": "V001", "visit_date": "2026-12-10", "status": "scheduled"}]
            outcome = rng.choice(["completed", "missed", "MISSED", "done", None])
            notes = rng.choice(["", "  ", "ill", "x" * 501, 5])
            today = random_date(rng)
            ok, _ = e.record_visit_outcome(visits, "V001", outcome, notes, today)
            # Oracle: success only when the status really changed, the visit
            # date has been reached, and missed visits carry a reason.
            if ok:
                self.assertIn(visits[0]["status"], ("completed", "missed"))
                self.assertGreaterEqual(today, "2026-12-10")
                if visits[0]["status"] == "missed":
                    self.assertNotEqual(visits[0]["notes"], "")
            else:
                self.assertEqual(visits[0]["status"], "scheduled")


class TestVisitHistoryRandom(unittest.TestCase):
    """VM03 get_visit_history - random-based testing."""

    def test_random_history_properties(self):
        rng = random.Random(SEED + 3)
        e = PlacementMonitoringEngine()
        statuses = list(PlacementMonitoringEngine.VISIT_STATUSES)
        for _ in range(RUNS // 3):
            visits = []
            for n in range(rng.randint(0, 8)):
                visits.append({"visit_id": "V{:03d}".format(n + 1),
                               "student_id": rng.choice(["S001", "S002"]),
                               "status": rng.choice(statuses),
                               "visit_type": rng.choice(["initial", "midpoint", "final"]),
                               "visit_date": random_date(rng) or "2026-12-01"})
            student = rng.choice([None, "S001", "S002"])
            status = rng.choice([None] + statuses)
            result = e.get_visit_history(visits, student_id=student, status=status)
            # Oracle: result is a sorted subset matching every filter.
            self.assertLessEqual(len(result), len(visits))
            for v in result:
                self.assertIn(v, visits)
                if student is not None:
                    self.assertEqual(v["student_id"], student)
                if status is not None:
                    self.assertEqual(v["status"], status)
            keys = [(str(v["visit_date"]), v["visit_id"]) for v in result]
            self.assertEqual(keys, sorted(keys))


class TestRecordFeedbackRandom(unittest.TestCase):
    """VM04 record_feedback - random-based testing."""

    def test_random_feedback_properties(self):
        rng = random.Random(SEED + 4)
        e = PlacementMonitoringEngine()
        for _ in range(RUNS):
            visits = [{"visit_id": "V001", "status": rng.choice(["completed", "scheduled"]),
                       "tutor_feedback": None, "employer_feedback": None}]
            role = rng.choice(["tutor", "employer", "student", None])
            rating = rng.choice([-1, 0, 1, 2, 3, 4, 5, 6, 2.5, True, "4"])
            comment = rng.choice(["", "ok", "x" * 501])
            ok, _ = e.record_feedback(visits, "V001", role, rating, comment)
            # Oracle: stored rating is a whole number from 1 to 5 on a
            # completed visit, with a comment when the rating is low.
            if ok:
                saved = visits[0][role + "_feedback"]
                self.assertEqual(visits[0]["status"], "completed")
                self.assertIn(saved["rating"], (1, 2, 3, 4, 5))
                if saved["rating"] <= 2:
                    self.assertNotEqual(saved["comment"], "")
            else:
                self.assertIsNone(visits[0]["tutor_feedback"])
                self.assertIsNone(visits[0]["employer_feedback"])


class TestUpdateScheduleRandom(unittest.TestCase):
    """VM05 update_visit_schedule - random-based testing."""

    def test_random_update_properties(self):
        rng = random.Random(SEED + 5)
        e = PlacementMonitoringEngine()
        for _ in range(RUNS):
            visit = {"visit_id": "V001", "application_id": "A001", "status": "scheduled",
                     "visit_date": "2026-12-10", "reschedule_count": rng.randint(0, 3)}
            visits = [visit]
            action = rng.choice(["reschedule", "cancel", "move", None])
            new_date = random_date(rng)
            reason = rng.choice(["", "clash"])
            before = visit["reschedule_count"]
            ok, _ = e.update_visit_schedule(visits, "V001", action, new_date, reason, TODAY)
            # Oracle: cancels need a reason; reschedules stay under the limit,
            # land on a future weekday and bump the counter by exactly one.
            if ok and visit["status"] == "cancelled":
                self.assertEqual(reason, "clash")
            elif ok:
                self.assertLess(before, PlacementMonitoringEngine.MAX_RESCHEDULES)
                self.assertEqual(visit["visit_date"], new_date)
                self.assertGreater(new_date, TODAY)
                self.assertEqual(visit["reschedule_count"], before + 1)
            else:
                self.assertEqual(visit["status"], "scheduled")
                self.assertEqual(visit["visit_date"], "2026-12-10")


class TestFlagAtRiskRandom(unittest.TestCase):
    """VM06 flag_at_risk_students - random-based testing."""

    def test_random_risk_properties(self):
        rng = random.Random(SEED + 6)
        e = PlacementMonitoringEngine()
        statuses = list(PlacementMonitoringEngine.VISIT_STATUSES)
        for _ in range(RUNS // 3):
            visits = []
            for n in range(rng.randint(0, 10)):
                rating = rng.choice([None, 1, 2, 3, 4, 5])
                visits.append({"visit_id": "V{:03d}".format(n + 1),
                               "student_id": rng.choice(["S001", "S002", "S003"]),
                               "status": rng.choice(statuses),
                               "visit_date": random_date(rng) or "2026-12-01",
                               "tutor_feedback": None if rating is None else {"rating": rating}})
            result = e.flag_at_risk_students(visits, TODAY)
            flagged = {r["student_id"] for r in result}
            # Oracle: risk level matches the number of reasons, the at_risk
            # flag on every visit agrees with the result, and output is ordered.
            for r in result:
                expected = "high" if len(r["reasons"]) >= 3 else "medium" if len(r["reasons"]) == 2 else "low"
                self.assertEqual(r["risk_level"], expected)
            for v in visits:
                self.assertEqual(v["at_risk"], v["student_id"] in flagged)
            rank = {"high": 0, "medium": 1, "low": 2}
            keys = [(rank[r["risk_level"]], r["student_id"]) for r in result]
            self.assertEqual(keys, sorted(keys))


class TestRecordAssessmentRandom(unittest.TestCase):
    """VM07 record_assessment_component - random-based testing."""

    def test_random_assessment_properties(self):
        rng = random.Random(SEED + 7)
        e = PlacementMonitoringEngine()
        app = {"application_id": "A001", "student_id": "S001", "status": "accepted"}
        visits = [{"visit_id": "V001", "application_id": "A001", "status": "completed"}]
        for _ in range(RUNS // 10):
            assessments = []
            for _ in range(rng.randint(1, 8)):
                comp = rng.choice(list(PlacementMonitoringEngine.COMPONENTS) + ["essay"])
                score = rng.choice([rng.uniform(-10, 110), rng.randint(0, 100), "x"])
                weight = rng.choice([rng.randint(-5, 110), 25, 2.5])
                e.record_assessment_component(assessments, visits, app, comp, score, weight)
                # Oracle: stored weights never exceed 100 and every stored
                # score and weight is inside its valid range.
                for record in assessments:
                    parts = record["components"].values()
                    self.assertLessEqual(sum(p["weight"] for p in parts), 100)
                    for p in parts:
                        self.assertTrue(0 <= p["score"] <= 100)
                        self.assertTrue(1 <= p["weight"] <= 100)


class TestFinalMarkRandom(unittest.TestCase):
    """VM08 calculate_final_mark - random-based testing."""

    def test_random_final_mark_properties(self):
        rng = random.Random(SEED + 8)
        e = PlacementMonitoringEngine()
        boundaries = PlacementMonitoringEngine.GRADE_BOUNDARIES
        for _ in range(RUNS):
            w1 = rng.randint(1, 99)
            comps = {"report": {"score": rng.uniform(0, 100), "weight": w1},
                     "logbook": {"score": rng.uniform(0, 100), "weight": rng.choice([100 - w1, 100 - w1, 5])}}
            data = [{"application_id": "A001", "components": comps, "final_mark": None}]
            visits = [{"application_id": "A001", "status": "missed"} for _ in range(rng.randint(0, 4))]
            ok, _ = e.calculate_final_mark(data, visits, "A001")
            # Oracle: mark in 0..100, grade agrees with boundaries, and a
            # component below 30 never leaves a passing mark above 39.
            if not ok:
                self.assertIsNone(data[0]["final_mark"])
                continue
            mark = data[0]["final_mark"]
            self.assertTrue(0 <= mark <= 100)
            expected = next((label for b, label in boundaries if mark >= b), "Fail")
            self.assertEqual(data[0]["grade"], expected)
            if min(p["score"] for p in comps.values()) < 30:
                self.assertLessEqual(mark, 39)


class TestMonitoringReportRandom(unittest.TestCase):
    """VM09 generate_monitoring_report - random-based testing."""

    def test_random_report_properties(self):
        rng = random.Random(SEED + 9)
        e = PlacementMonitoringEngine()
        statuses = list(PlacementMonitoringEngine.VISIT_STATUSES)
        for _ in range(RUNS // 3):
            visits = [{"visit_id": "V{:03d}".format(n), "student_id": rng.choice(["S001", "S002", "S003"]),
                       "status": rng.choice(statuses), "visit_date": random_date(rng),
                       "at_risk": rng.random() < 0.3} for n in range(rng.randint(0, 10))]
            r = e.generate_monitoring_report(visits, [], TODAY)
            # Oracle: counts add up, the rate is a percentage and per-student
            # visit totals match the overall total.
            self.assertEqual(r["total_visits"], len(visits))
            self.assertEqual(sum(r["status_counts"].values()), len(visits))
            self.assertTrue(0 <= r["completion_rate"] <= 100)
            self.assertEqual(sum(s["visits"] for s in r["students"]), len(visits))
            self.assertEqual(r["upcoming_visits"], sorted(r["upcoming_visits"]))


class TestTypeFuzzRandom(unittest.TestCase):
    """All functions - random-based type fuzzing. Random values of random
    types are passed to every parameter. Oracle: no exception is ever raised
    and every function returns its documented result type."""

    def junk(self, rng):
        return rng.choice([None, 0, -1, 3, 2.5, True, "", " ", "x", "accepted", "V001", "A001", "S001",
                           "2026-12-10", "2026-12-12", "report", "tutor", "completed", "missed", "cancel",
                           "reschedule", "initial", "midpoint", [], {}, ["x"], {"a": 1}])

    def record(self, rng):
        return {"visit_id": rng.choice(["V001", "V002", None]), "application_id": rng.choice(["A001", None]),
                "student_id": rng.choice(["S001", "S002", None]), "visit_type": rng.choice(["initial", "midpoint", "x"]),
                "visit_date": random_date(rng), "status": rng.choice(list(PlacementMonitoringEngine.VISIT_STATUSES) + ["x"]),
                "reschedule_count": rng.randint(0, 3), "at_risk": rng.random() < 0.3,
                "tutor_feedback": rng.choice([None, {"rating": rng.randint(1, 5)}]), "employer_feedback": None}

    def test_random_type_fuzz(self):
        rng = random.Random(SEED + 10)
        e = PlacementMonitoringEngine()
        for _ in range(RUNS):
            visits = rng.choice([self.junk(rng), [self.record(rng) for _ in range(rng.randint(0, 5))]])
            app = rng.choice([self.junk(rng), {"application_id": rng.choice(["A001", "", None]),
                                               "status": rng.choice(STATUSES), "student_id": "S001"}])
            assessments = rng.choice([self.junk(rng), [], [{"application_id": "A001", "student_id": "S001",
                                       "components": {"report": {"score": rng.randint(0, 100), "weight": rng.choice([50, 100])}},
                                       "final_mark": rng.choice([None, 55.0])}]])
            j = lambda: self.junk(rng)
            results = [
                e.schedule_visit(visits, app, random_date(rng), j(), TODAY),
                e.record_visit_outcome(visits, j(), j(), j(), random_date(rng)),
                e.record_feedback(visits, j(), j(), j(), j()),
                e.update_visit_schedule(visits, j(), j(), random_date(rng), j(), TODAY),
                e.record_assessment_component(assessments, visits, app, j(), j(), j()),
                e.calculate_final_mark(assessments, visits, j()),
            ]
            for result in results:
                self.assertIsInstance(result, tuple)
                self.assertIsInstance(result[0], bool)
                self.assertIsInstance(result[1], str)
            self.assertIsInstance(e.get_visit_history(visits, status=rng.choice([None, "completed", "x"]),
                                                      visit_type=rng.choice([None, "initial", "x"]),
                                                      date_from=rng.choice([None, "2026-12-01", "x"]),
                                                      date_to=rng.choice([None, "2027-01-01", "x"])), list)
            self.assertIsInstance(e.flag_at_risk_students(visits, rng.choice([TODAY, "x"]),
                                                          rng.choice([2.5, 0, "x"]), rng.choice([60, 0])), list)
            self.assertIsInstance(e.generate_monitoring_report(visits, assessments, rng.choice([TODAY, "x"]),
                                                               rng.choice([None, "S001", " "])), dict)

    def test_random_persistence_round_trip(self):
        import os
        import tempfile
        rng = random.Random(SEED + 11)
        e = PlacementMonitoringEngine()
        folder = tempfile.mkdtemp()
        for n in range(20):
            path = os.path.join(folder, rng.choice(["", "sub"]), "f{}.json".format(n))
            data = [self.record(rng) for _ in range(rng.randint(0, 4))]
            # Oracle: whatever list is saved is loaded back unchanged
            self.assertTrue(e.save_visits(data, path))
            self.assertEqual(e.load_visits(path), data)
            self.assertTrue(e.save_assessments(data, path))
            self.assertEqual(e.load_assessments(path), data)
        self.assertEqual(e.load_visits(os.path.join(folder, "missing.json")), [])
        self.assertFalse(e.save_visits("x", os.path.join(folder, "bad.json")))
        with open(os.path.join(folder, "bad.json"), "w") as handle:
            handle.write(rng.choice(["{", "{}", "1"]))
        self.assertEqual(e.load_visits(os.path.join(folder, "bad.json")), [])


if __name__ == "__main__":
    unittest.main()
