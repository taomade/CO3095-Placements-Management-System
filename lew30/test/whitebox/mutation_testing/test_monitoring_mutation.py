"""White-box mutation tests for PlacementMonitoringEngine.

Technique: mutation (fault-based) testing. Each test is written to fail if
one small fault (a mutant) is put into the code. The comment above a test
names the mutation operators it targets: ABS, AOR, ROR, COR, UOI or SVR.
Comments marked LIVE show faults that the other four suites did not catch.
Run mutation_score.py in this folder to measure the mutation score.
"""

import os
import tempfile
import unittest
from src.placement_monitoring import PlacementMonitoringEngine

TODAY = "2026-12-01"  # Tuesday
APP = {"application_id": "A001", "student_id": "S001", "placement_id": "P001", "status": "accepted"}


def visit(visit_id="V001", status="scheduled", day="2026-12-10", **extra):
    record = {"visit_id": visit_id, "application_id": "A001", "student_id": "S001",
              "visit_date": day, "visit_type": "initial", "status": status}
    record.update(extra)
    return record


class MutationTestCase(unittest.TestCase):
    """Shared set-up and a check for the (success, message) result."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def check(self, result, success, message):
        self.assertEqual(result, (success, message))


class TestHelpersMutation(MutationTestCase):
    """File and date helpers - mutation testing."""

    # COR: "if folder" -> "if True" (LIVE: needs a path with no folder)
    def test_kill_save_without_folder(self):
        start = os.getcwd()
        with tempfile.TemporaryDirectory() as folder:
            os.chdir(folder)
            try:
                self.assertTrue(self.e.save_visits([visit()], "visits.json"))
                self.assertEqual(self.e.load_visits("visits.json"), [visit()])
            finally:
                os.chdir(start)

    # COR, UOI: type guards in load and save
    def test_kill_file_guards(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "sub", "data.json")
            self.assertEqual(self.e.load_assessments(path), [])
            self.assertFalse(self.e.save_assessments({}, path))
            self.assertTrue(self.e.save_assessments([1], path))
            self.assertEqual(self.e.load_assessments(path), [1])
            self.assertFalse(self.e.save_visits([], folder))
            for text in ("{}", "{broken"):
                with open(path, "w", encoding="utf-8") as handle:
                    handle.write(text)
                self.assertEqual(self.e.load_visits(path), [])

    # AOR, SVR: day difference; ROR: weekday() >= 5; COR: date length check
    def test_kill_date_helpers(self):
        self.assertEqual(self.e._days_between("2026-12-01", "2026-12-04"), 3)
        self.assertEqual(self.e._days_between("2026-12-04", "2026-12-01"), -3)
        self.assertEqual([self.e._is_weekend("2026-12-" + d) for d in ("11", "12", "13", "14")],
                         [False, True, True, False])
        self.assertTrue(self.e._valid_date("2026-12-01"))
        for bad in (None, "2026-12-1", "2026-13-01"):
            self.assertFalse(self.e._valid_date(bad))

    # AOR: highest + 1; COR: startswith and isdigit
    def test_kill_next_id_and_find(self):
        rows = [5, {"visit_id": "V007"}, {"visit_id": "X050"}, {"visit_id": "Vab"}, {"visit_id": "V002"}]
        self.assertEqual(self.e._next_visit_id(rows), "V008")
        self.assertEqual(self.e._find(rows, "V002"), {"visit_id": "V002"})
        self.assertIsNone(self.e._find(rows, "V003"))
        self.assertIsNone(self.e._find(None, "V003"))


class TestScheduleVisitMutation(MutationTestCase):
    """VM01 schedule_visit - mutation testing."""

    def book(self, visits, day="2026-12-10", kind="initial", app=APP, today=TODAY):
        return self.e.schedule_visit(visits, app, day, kind, today)

    # COR, UOI: every guard returns its own message
    def test_kill_guards(self):
        bad_record = "Invalid visits or application record."
        self.check(self.book(None), False, bad_record)
        self.check(self.book([], app=None), False, bad_record)
        self.check(self.book([], app=dict(APP, status="submitted")), False,
                   "Visits can only be scheduled for accepted applications.")
        for bad_id in (None, " "):
            self.check(self.book([], app=dict(APP, application_id=bad_id)), False,
                       "Application has no application_id.")
        for kind in (None, "other"):
            self.check(self.book([], kind=kind), False, "Visit type must be initial, midpoint or final.")
        self.check(self.book([], day="bad"), False, "Dates must be valid YYYY-MM-DD strings.")
        self.check(self.book([], today="bad"), False, "Dates must be valid YYYY-MM-DD strings.")
        self.check(self.book([], day="2026-12-12"), False, "Visits cannot be booked at the weekend.")

    # ROR: days_ahead < 0 and days_ahead > 365, on and beside each limit
    def test_kill_date_limits(self):
        self.check(self.book([], day="2026-11-30"), False, "Visit date cannot be in the past.")
        self.assertTrue(self.book([], day="2026-12-01")[0])
        self.assertTrue(self.book([], day="2027-12-01")[0])
        self.check(self.book([], day="2027-12-02"), False, "Visit date is more than a year ahead.")

    # ROR, COR: duplicate checks ignore other applications and cancelled visits
    def test_kill_duplicates(self):
        self.check(self.book([visit()], day="2026-12-11"), False, "A initial visit is already booked.")
        self.check(self.book([visit()], kind="midpoint"), False, "Another visit is already booked on that date.")
        self.assertTrue(self.book([5, visit(application_id="A002"), visit(status="cancelled")])[0])

    # ROR, COR: midpoint must come after initial
    def test_kill_order(self):
        self.check(self.book([], kind="midpoint"), False, "Book the initial visit first.")
        self.check(self.book([visit()], day="2026-12-09", kind="midpoint"), False,
                   "The midpoint visit must be after the initial visit.")
        rows = [visit()]
        self.check(self.book(rows, day="2026-12-11", kind="midpoint"), True, "Visit V002 scheduled.")
        self.assertEqual(rows[1]["visit_date"], "2026-12-11")
        self.assertEqual(rows[1]["application_id"], "A001")


class TestRecordOutcomeMutation(MutationTestCase):
    """VM02 record_visit_outcome - mutation testing."""

    def record(self, rows, outcome="completed", notes="", today="2026-12-10", visit_id="V001"):
        return self.e.record_visit_outcome(rows, visit_id, outcome, notes, today)

    # COR, UOI: every guard returns its own message
    def test_kill_guards(self):
        dates = "Dates must be valid YYYY-MM-DD strings."
        self.check(self.record(None), False, "Invalid visits list.")
        for outcome in (None, "done"):
            self.check(self.record([visit()], outcome), False, "Outcome must be 'completed' or 'missed'.")
        self.check(self.record([visit()], visit_id="V009"), False, "Visit not found.")
        self.check(self.record([visit(status="missed")]), False, "Only scheduled visits can be updated.")
        self.check(self.record([visit(day="bad")]), False, dates)
        self.check(self.record([visit()], today="bad"), False, dates)
        self.check(self.record([visit()], notes=5), False, "Notes must be text.")
        self.check(self.record([visit()], "missed", " "), False,
                   "A reason is required when a visit is missed.")

    # ROR: days > 0 and len(notes) > 500, on and beside each limit
    def test_kill_limits(self):
        self.check(self.record([visit()], today="2026-12-09"), False,
                   "Cannot record an outcome before the visit date.")
        self.check(self.record([visit()], today="2026-12-10"), True, "Visit V001 marked completed.")
        self.assertTrue(self.record([visit()], notes="x" * 500)[0])
        self.check(self.record([visit()], notes="x" * 501), False, "Notes must be 500 characters or fewer.")
        rows = [visit()]
        self.check(self.record(rows, "missed", " ill "), True, "Visit V001 marked missed.")
        self.assertEqual((rows[0]["status"], rows[0]["notes"]), ("missed", "ill"))


class TestVisitHistoryMutation(MutationTestCase):
    """VM03 get_visit_history - mutation testing."""

    # COR: unknown status or type must be refused (LIVE: the stored data has
    # to contain the same unknown value, otherwise the filter hides the fault)
    def test_kill_unknown_filters(self):
        rows = [visit(status="archived", visit_type="extra")]
        self.assertEqual(self.e.get_visit_history(rows, status="archived"), [])
        self.assertEqual(self.e.get_visit_history(rows, visit_type="extra"), [])
        self.assertEqual(self.e.get_visit_history(rows), rows)

    # ROR: date_from > date_to -> >= (LIVE: needs a one-day range)
    def test_kill_date_range(self):
        rows = [visit("V001", day="2026-12-09"), visit("V002"), visit("V003", day="2026-12-11")]
        one_day = self.e.get_visit_history(rows, date_from="2026-12-10", date_to="2026-12-10")
        self.assertEqual([v["visit_id"] for v in one_day], ["V002"])
        self.assertEqual(len(self.e.get_visit_history(rows, date_from="2026-12-10")), 2)
        self.assertEqual(len(self.e.get_visit_history(rows, date_to="2026-12-10")), 2)
        self.assertEqual(self.e.get_visit_history(rows, date_from=""), [])
        self.assertEqual(self.e.get_visit_history(rows, date_to="bad"), [])

    # ROR, COR, UOI: each filter keeps matches and drops the rest
    def test_kill_filters_and_sort(self):
        rows = [5, visit("V003"), visit("V002", "missed", student_id="S002", visit_type="final"), visit("V001")]
        ids = lambda **filters: [v["visit_id"] for v in self.e.get_visit_history(rows, **filters)]
        self.assertEqual(ids(), ["V001", "V002", "V003"])
        self.assertEqual(ids(newest_first=True), ["V003", "V002", "V001"])
        self.assertEqual(ids(student_id="S002"), ["V002"])
        self.assertEqual(ids(status="missed"), ["V002"])
        self.assertEqual(ids(visit_type="final"), ["V002"])
        self.assertEqual(self.e.get_visit_history(None), [])


class TestRecordFeedbackMutation(MutationTestCase):
    """VM04 record_feedback - mutation testing."""

    def rate(self, rating=3, comment="", role="tutor", rows=None, visit_id="V001"):
        rows = [visit(status="completed")] if rows is None else rows
        return self.e.record_feedback(rows, visit_id, role, rating, comment)

    # COR, UOI: every guard returns its own message
    def test_kill_guards(self):
        self.check(self.rate(rows="x"), False, "Invalid visits list.")
        for role in (None, "student"):
            self.check(self.rate(role=role), False, "Role must be 'tutor' or 'employer'.")
        for rating in (True, 2.5):
            self.check(self.rate(rating), False, "Rating must be a whole number.")
        self.check(self.rate(comment=5), False, "Comment must be text.")
        self.check(self.rate(visit_id="V009"), False, "Visit not found.")
        self.check(self.rate(rows=[visit()]), False, "Feedback can only be given on completed visits.")

    # ROR: rating < 1, rating > 5 and rating <= 2
    def test_kill_rating_limits(self):
        for rating in (0, 6):
            self.check(self.rate(rating, "text"), False, "Rating must be between 1 and 5.")
        for rating in (1, 5):
            self.check(self.rate(rating, "text"), True, "Tutor feedback saved.")
        self.check(self.rate(2), False, "A comment is required for ratings of 2 or below.")
        self.assertTrue(self.rate(3)[0])

    # ROR: len(comment) > 500 -> >= (LIVE: needs exactly 500 characters)
    def test_kill_comment_length(self):
        self.assertTrue(self.rate(comment="x" * 500)[0])
        self.check(self.rate(comment="x" * 501), False, "Comment must be 500 characters or fewer.")

    # AOR: (tutor + employer) / 2; SVR: tutor <-> employer
    def test_kill_average(self):
        rows = [visit(status="completed")]
        self.rate(5, role="tutor", rows=rows)
        self.check(self.rate(4, role="tutor", rows=rows), False, "Tutor feedback has already been recorded.")
        self.check(self.rate(4, role="employer", rows=rows), True, "Feedback saved; both reviews now recorded.")
        self.assertEqual(rows[0]["average_rating"], 4.5)
        self.check(self.rate(4, role="employer"), True, "Employer feedback saved.")


class TestUpdateScheduleMutation(MutationTestCase):
    """VM05 update_visit_schedule - mutation testing."""

    def move(self, rows=None, new_date="2026-12-14", action="reschedule", reason="", today=TODAY, visit_id="V001"):
        rows = [visit()] if rows is None else rows
        return self.e.update_visit_schedule(rows, visit_id, action, new_date, reason, today)

    # COR, UOI: every guard returns its own message
    def test_kill_guards(self):
        dates = "Dates must be valid YYYY-MM-DD strings."
        self.check(self.move(rows="x"), False, "Invalid visits list.")
        for action in (None, "swap"):
            self.check(self.move(action=action), False, "Action must be 'reschedule' or 'cancel'.")
        self.check(self.move(visit_id="V009"), False, "Visit not found.")
        self.check(self.move([visit(status="missed")]), False, "Only scheduled visits can be changed.")
        self.check(self.move(reason=5), False, "Reason must be text.")
        self.check(self.move(new_date="bad"), False, dates)
        self.check(self.move(today="bad"), False, dates)
        self.check(self.move([visit(day="bad")]), False, "Stored visit date is invalid.")
        self.check(self.move(new_date="2026-12-10"), False, "The new date is the same as the current date.")
        self.check(self.move(new_date="2026-12-12"), False, "Visits cannot be booked at the weekend.")
        self.check(self.move(action="cancel"), False, "A reason is required to cancel a visit.")
        self.check(self.move(action="cancel", reason="ill"), True, "Visit V001 cancelled.")

    # ROR: notice < 2, reschedules >= 2 and new date <= today
    def test_kill_limits(self):
        self.check(self.move(today="2026-12-09"), False, "Visits need at least 2 days' notice to reschedule.")
        self.assertTrue(self.move(today="2026-12-08")[0])
        rows = [visit(reschedule_count=1)]
        self.assertTrue(self.move(rows)[0])
        self.assertEqual(rows[0]["reschedule_count"], 2)
        self.check(self.move([visit(reschedule_count=2)]), False,
                   "This visit has already been rescheduled twice.")
        self.check(self.move(new_date=TODAY), False, "The new date must be in the future.")
        self.assertTrue(self.move(new_date="2026-12-02")[0])

    # SVR: new_date -> current_date in the message (LIVE); AOR: count + 1
    def test_kill_success_details(self):
        rows = [visit()]
        self.check(self.move(rows, reason="clash"), True, "Visit V001 moved to 2026-12-14.")
        self.assertEqual((rows[0]["visit_date"], rows[0]["reschedule_count"], rows[0]["reschedule_reason"]),
                         ("2026-12-14", 1, "clash"))
        rows = [visit()]
        self.move(rows)
        self.assertNotIn("reschedule_reason", rows[0])

    # COR, ROR: each part of the clash condition
    def test_kill_clash(self):
        other = visit("V002", day="2026-12-14")
        self.check(self.move([visit(), other]), False, "Another visit is already booked on that date.")
        for harmless in (5, dict(other, application_id="A002"), dict(other, status="cancelled"),
                         dict(other, visit_date="2026-12-15")):
            self.assertTrue(self.move([visit(), harmless])[0])


class TestFlagAtRiskMutation(MutationTestCase):
    """VM06 flag_at_risk_students - mutation testing."""

    # ROR, COR: settings limits (LIVE: needs a student who would be flagged,
    # so that an accepted bad setting gives a different answer)
    def test_kill_setting_limits(self):
        rows = [visit(status="missed")]
        flag = lambda threshold=2.5, days=60: len(self.e.flag_at_risk_students(rows, TODAY, threshold, days))
        self.assertEqual([flag(t) for t in (0.9, 1, 5, 5.1, True, "x")], [0, 1, 1, 0, 0, 0])
        self.assertEqual([flag(days=d) for d in (0, 1, True, 2.5)], [0, 1, 0, 0])
        self.assertEqual(self.e.flag_at_risk_students(None, TODAY), [])
        self.assertEqual(self.e.flag_at_risk_students(rows, "bad"), [])

    # SVR: missed / cancelled / overdue mixed up in the messages (LIVE:
    # needs a different count for each)
    def test_kill_mixed_up_counts(self):
        rows = [visit(status="missed") for _ in range(2)]
        rows += [visit(status="cancelled") for _ in range(3)]
        rows += [visit(day="2026-11-20"), 5, {"status": "missed"}]
        self.assertEqual(self.e.flag_at_risk_students(rows, TODAY), [{
            "student_id": "S001", "risk_level": "high",
            "reasons": ["Missed 2 visit(s).", "Cancelled 3 visits.", "1 overdue visit(s) with no outcome."]}])

    # ROR: a visit due today is not overdue (LIVE); cancelled >= 2
    def test_kill_not_at_risk(self):
        twice = self.e.flag_at_risk_students([visit(status="cancelled"), visit(status="cancelled")], TODAY)
        self.assertEqual(twice[0]["reasons"], ["Cancelled 2 visits."])
        rows = [visit(day=TODAY), visit(status="cancelled")]
        self.assertEqual(self.e.flag_at_risk_students(rows, TODAY), [])
        self.assertFalse(rows[0]["at_risk"])

    # COR: "if day > last_completed" -> "if True" (LIVE: needs the newest
    # completed visit to come first); ROR: inactivity > 60 days
    def test_kill_inactivity(self):
        newest_first = [visit(status="completed", day="2026-11-20"), visit(status="completed", day="2026-09-01")]
        self.assertEqual(self.e.flag_at_risk_students(newest_first, TODAY), [])
        self.assertEqual(self.e.flag_at_risk_students([visit(status="completed", day="2026-10-02")], TODAY), [])
        result = self.e.flag_at_risk_students([visit(status="completed", day="2026-10-01")], TODAY)
        self.assertEqual(result[0]["reasons"], ["No completed visit in over 60 days."])

    # AOR: sum / count; ROR: average < threshold; ordering of risk levels
    def test_kill_ratings_and_order(self):
        rated = lambda a, b: visit(status="completed", day="2026-11-20",
                                   tutor_feedback={"rating": a}, employer_feedback={"rating": b})
        self.assertEqual(self.e.flag_at_risk_students([rated(2, 3)], TODAY), [])
        rows = [rated(2, 2), dict(rated(1, 3), student_id="S002", status="missed")]
        result = self.e.flag_at_risk_students(rows, TODAY)
        self.assertEqual([(r["student_id"], r["risk_level"]) for r in result],
                         [("S002", "medium"), ("S001", "low")])
        self.assertEqual(result[1]["reasons"], ["Average rating below 2.5."])


class TestRecordAssessmentMutation(MutationTestCase):
    """VM07 record_assessment_component - mutation testing."""

    def add(self, data=None, score=70, weight=50, name="report", app=APP, rows=None):
        data = [] if data is None else data
        rows = [visit(status="completed")] if rows is None else rows
        return self.e.record_assessment_component(data, rows, app, name, score, weight)

    # COR, UOI: every guard returns its own message
    def test_kill_guards(self):
        self.check(self.add("x"), False, "Invalid assessments or visits list.")
        self.check(self.add(rows="x"), False, "Invalid assessments or visits list.")
        self.check(self.add(app=5), False, "Invalid application record.")
        self.check(self.add(app=dict(APP, status="rejected")), False, "Only accepted placements can be assessed.")
        for bad_id in (None, " "):
            self.check(self.add(app=dict(APP, application_id=bad_id)), False, "Application has no application_id.")
        for name in (None, "essay"):
            self.check(self.add(name=name), False,
                       "Component must be report, presentation, logbook or employer_review.")
        for score in (True, "x"):
            self.check(self.add(score=score), False, "Score must be a number.")
        for weight in (True, 2.5):
            self.check(self.add(weight=weight), False, "Weight must be a whole number.")
        for rows in ([], [5], [visit()], [visit(status="completed", application_id="A002")]):
            self.check(self.add(rows=rows), False, "At least one completed visit is needed before assessment.")

    # ROR: score 0-100 and weight 1-100, on and beside each limit
    def test_kill_limits(self):
        for score, ok in ((-1, False), (0, True), (100, True), (101, False)):
            self.assertEqual(self.add(score=score)[0], ok)
        for weight, ok in ((0, False), (1, True), (100, True), (101, False)):
            self.assertEqual(self.add(weight=weight)[0], ok)

    # AOR, ROR: weight total; SVR: other_weight -> weight in message (LIVE)
    def test_kill_weight_total(self):
        data = [5, {"application_id": "A002"}]
        self.check(self.add(data, weight=60), True, "Component report recorded; total weight 60.")
        self.check(self.add(data, weight=41, name="logbook"), False,
                   "Total weight would exceed 100 (currently 60).")
        self.check(self.add(data, weight=40, name="logbook"), True,
                   "Component logbook recorded; total weight 100.")
        self.check(self.add(data, weight=50), True, "Component report updated; total weight 90.")
        self.assertEqual(len(data), 3)
        data[2]["final_mark"] = 50.0
        self.check(self.add(data), False, "Assessment is finalised and cannot be changed.")


class TestFinalMarkMutation(MutationTestCase):
    """VM08 calculate_final_mark - mutation testing."""

    def mark(self, parts, rows=()):
        data = [5, {"application_id": "A001", "components": {
            str(n): {"score": s, "weight": w} for n, (s, w) in enumerate(parts)}}]
        return self.e.calculate_final_mark(data, list(rows), "A001"), data[1]

    # COR, UOI: every guard returns its own message
    def test_kill_guards(self):
        final = self.e.calculate_final_mark
        self.check(final("x", [], "A001"), False, "Invalid assessments or visits list.")
        self.check(final([], "x", "A001"), False, "Invalid assessments or visits list.")
        for bad_id in (None, " "):
            self.check(final([], [], bad_id), False, "Invalid application_id.")
        self.check(final([{"application_id": "A002"}], [], "A001"), False,
                   "No assessment found for this application.")
        self.check(final([{"application_id": "A001", "final_mark": 1}], [], "A001"), False,
                   "Final mark has already been calculated.")
        for bad in (None, {}):
            self.check(final([{"application_id": "A001", "components": bad}], [], "A001"), False,
                       "No assessment components recorded.")
        self.check(final([{"application_id": "A001", "components": {"report": 5}}], [], "A001"), False,
                   "Corrupt assessment component.")

    # SVR: total_weight -> weighted in the message (LIVE)
    def test_kill_weight_message(self):
        self.check(self.mark([(70, 60)])[0], False, "Component weights must total 100 (currently 60).")

    # AOR: weighted sum; ROR: grade boundaries, on and below each one
    def test_kill_grades(self):
        self.check(self.mark([(80, 60), (70, 40)])[0], True, "Final mark 76.0 (First).")
        for score, grade in ((70, "First"), (69.9, "2:1"), (60, "2:1"), (59.9, "2:2"), (50, "2:2"),
                             (49.9, "Third"), (40, "Third"), (39.9, "Fail")):
            self.assertEqual(self.mark([(score, 100)])[1]["grade"], grade)

    # AOR, ROR: missed-visit penalty and the component cap at 39
    def test_kill_penalty_and_cap(self):
        missed = visit(status="missed")
        self.assertEqual(self.mark([(60, 100)], [missed] * 2)[1]["final_mark"], 50.0)
        self.assertEqual(self.mark([(60, 100)], [missed] * 4)[1]["penalty"], 15)
        self.assertEqual(self.mark([(60, 100)], [5, dict(missed, application_id="A002")])[1]["penalty"], 0)
        self.assertEqual(self.mark([(29, 10), (90, 90)])[1]["final_mark"], 39.0)
        self.assertEqual(self.mark([(30, 10), (90, 90)])[1]["final_mark"], 84.0)
        self.assertEqual(self.mark([(20, 100)])[1]["final_mark"], 20.0)
        self.assertEqual(self.mark([(5, 100)], [missed] * 3)[1]["final_mark"], 0.0)

    # COR: "if at_risk is True" -> "if True" (LIVE: needs a matching visit
    # that is not at risk)
    def test_kill_moderation(self):
        self.check(self.mark([(60, 100)], [visit(at_risk=False)])[0], True, "Final mark 60.0 (2:1).")
        self.check(self.mark([(60, 100)], [visit(at_risk=True)])[0], True,
                   "Final mark 60.0 (2:1). Moderation required.")


class TestMonitoringReportMutation(MutationTestCase):
    """VM09 generate_monitoring_report - mutation testing."""

    # COR: blank student_id is refused (LIVE: needs a stored blank ID)
    def test_kill_guards(self):
        rows = [visit(student_id=" ")]
        report = self.e.generate_monitoring_report
        self.assertEqual(report(rows, [], TODAY)["total_visits"], 1)
        for result in (report(rows, [], TODAY, " "), report(rows, [], TODAY, 5), report(rows, [], "bad"),
                       report(None, [], TODAY), report(rows, None, TODAY)):
            self.assertEqual(result["total_visits"], 0)

    # ROR: 0 <= days <= 14, on and beside each limit (LIVE)
    def test_kill_upcoming_window(self):
        days = ("2026-11-30", "2026-12-01", "2026-12-15", "2026-12-16", "bad")
        rows = [visit("V00{}".format(n), day=d) for n, d in enumerate(days)]
        self.assertEqual(self.e.generate_monitoring_report(rows, [], TODAY)["upcoming_visits"], ["V001", "V002"])

    # AOR: average = sum / count (LIVE: needs two or more marks) and rate
    def test_kill_averages_and_rows(self):
        rows = [5, visit(status="completed"), visit(status="completed"), visit(status="missed"),
                visit(student_id="S002", status="missed", at_risk=True), visit(student_id="S003", status="odd")]
        marks = [5, {"student_id": "S001", "final_mark": 60.0, "grade": "2:1"},
                 {"student_id": "S002", "final_mark": 70.0, "grade": "First"}]
        report = self.e.generate_monitoring_report(rows, marks, TODAY)
        self.assertEqual((report["total_visits"], report["completion_rate"], report["average_final_mark"]),
                         (5, 50.0, 65.0))
        self.assertEqual(report["status_counts"], {"scheduled": 0, "completed": 2, "missed": 2, "cancelled": 0})
        self.assertEqual(report["grade_distribution"], {"2:1": 1, "First": 1})
        self.assertEqual(report["students"][0], {"student_id": "S001", "visits": 3, "completed": 2, "missed": 1,
                                                 "at_risk": False, "final_mark": 60.0, "grade": "2:1"})
        self.assertIsNone(report["students"][2]["final_mark"])
        at_risk = self.e.generate_monitoring_report(rows, marks, TODAY, at_risk_only=True)
        self.assertEqual([s["student_id"] for s in at_risk["students"]], ["S002"])
        self.assertEqual(self.e.generate_monitoring_report(rows, marks, TODAY, "S001")["total_visits"], 3)

    # ROR: no finished visits must not divide by zero
    def test_kill_empty_report(self):
        report = self.e.generate_monitoring_report([], [], TODAY)
        self.assertEqual((report["completion_rate"], report["average_final_mark"]), (0.0, None))


if __name__ == "__main__":
    unittest.main()
