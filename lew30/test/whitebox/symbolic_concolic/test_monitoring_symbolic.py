"""White-box symbolic execution and concolic tests for PlacementMonitoringEngine.

Symbolic execution: inputs are treated as symbols (e.g. S = application
status, T = visit type, D = days between today and the visit date). Each
test case below solves one path condition (PC) from the symbolic tree of
the function; the PC is written in the comment above the input.

Concolic testing: a concrete run is executed, the PC it followed is
recorded, the last branch is negated, and the solver picks new concrete
inputs for the negated PC. Each 'concolic' test shows those iterations.
"""

import unittest
from src.placement_monitoring import PlacementMonitoringEngine

TODAY = "2026-12-01"


def app(status="accepted", app_id="A001"):
    return {"application_id": app_id, "student_id": "S001", "placement_id": "P001", "status": status}


def visit(visit_id="V001", status="scheduled", day="2026-12-10", **extra):
    record = {"visit_id": visit_id, "application_id": "A001", "student_id": "S001",
              "visit_date": day, "visit_type": "initial", "status": status,
              "reschedule_count": 0, "tutor_feedback": None, "employer_feedback": None}
    record.update(extra)
    return record


class TestScheduleVisitSymbolic(unittest.TestCase):
    """VM01 schedule_visit. Symbols: S status, I app_id, T type, D days ahead,
    W weekday (0-6), K = existing active visits for the application."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def test_symbolic_paths(self):
        e = self.e
        # PC1: S != accepted                                   -> reject
        self.assertFalse(e.schedule_visit([], app("submitted"), "2026-12-10", "initial", TODAY)[0])
        # PC2: S = accepted AND I = ""                          -> reject
        self.assertFalse(e.schedule_visit([], app(app_id=""), "2026-12-10", "initial", TODAY)[0])
        # PC3: S = accepted AND I != "" AND T not in TYPES       -> reject
        self.assertFalse(e.schedule_visit([], app(), "2026-12-10", "extra", TODAY)[0])
        # PC4: ... AND T in TYPES AND D < 0                     -> reject
        self.assertFalse(e.schedule_visit([], app(), "2026-11-30", "initial", TODAY)[0])
        # PC5: ... AND D > 365                                  -> reject
        self.assertFalse(e.schedule_visit([], app(), "2027-12-02", "initial", TODAY)[0])
        # PC6: ... AND 0 <= D <= 365 AND W >= 5                 -> reject
        self.assertFalse(e.schedule_visit([], app(), "2026-12-06", "initial", TODAY)[0])
        # PC7: ... AND W < 5 AND K = {} AND T = initial         -> accept (V001)
        self.assertEqual(e.schedule_visit([], app(), "2026-12-07", "initial", TODAY), (True, "Visit V001 scheduled."))
        # PC8: ... AND T = midpoint AND no initial in K         -> reject
        self.assertFalse(e.schedule_visit([], app(), "2026-12-07", "midpoint", TODAY)[0])
        # PC9: ... AND initial in K AND initial.date >= date     -> reject
        self.assertFalse(e.schedule_visit([visit(day="2026-12-08")], app(), "2026-12-07", "midpoint", TODAY)[0])
        # PC10: ... AND initial in K AND initial.date < date     -> accept (V002)
        self.assertEqual(e.schedule_visit([visit()], app(), "2026-12-14", "midpoint", TODAY), (True, "Visit V002 scheduled."))

    def test_concolic_iterations(self):
        e = self.e
        # Run 1 (concrete): T=initial, D=9, W=3, K={}         PC: ... AND W<5 AND K={}  -> accept
        self.assertTrue(e.schedule_visit([], app(), "2026-12-10", "initial", TODAY)[0])
        # Negate 'no duplicate type in K'  -> K contains initial     -> reject
        self.assertFalse(e.schedule_visit([visit(day="2026-12-09")], app(), "2026-12-10", "initial", TODAY)[0])
        # Negate 'no same-day visit in K' -> K has a midpoint on the same day -> reject
        same_day = [visit(visit_type="midpoint", day="2026-12-10")]
        self.assertFalse(e.schedule_visit(same_day, app(), "2026-12-10", "initial", TODAY)[0])
        # Negate 'W < 5'                  -> W = 5 (Saturday)          -> reject
        self.assertFalse(e.schedule_visit([], app(), "2026-12-12", "initial", TODAY)[0])
        # Negate 'D >= 0' at its boundary  -> D = 0 is still accepted, D = -1 rejected
        self.assertTrue(e.schedule_visit([], app(), TODAY, "initial", TODAY)[0])
        self.assertFalse(e.schedule_visit([], app(), "2026-11-30", "initial", TODAY)[0])


class TestRecordOutcomeSymbolic(unittest.TestCase):
    """VM02 record_visit_outcome. Symbols: O outcome, F visit found, S status,
    G = days from today to visit date, N = len(notes)."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def test_symbolic_paths(self):
        e = self.e
        day = "2026-12-10"
        # PC1: O not in {completed, missed}                      -> reject
        self.assertFalse(e.record_visit_outcome([visit()], "V001", "late", "", day)[0])
        # PC2: O valid AND NOT F                                 -> reject
        self.assertFalse(e.record_visit_outcome([visit()], "V404", "completed", "", day)[0])
        # PC3: O valid AND F AND S != scheduled                  -> reject
        self.assertFalse(e.record_visit_outcome([visit(status="completed")], "V001", "completed", "", day)[0])
        # PC4: ... AND S = scheduled AND G > 0                   -> reject
        self.assertFalse(e.record_visit_outcome([visit()], "V001", "completed", "", "2026-12-09")[0])
        # PC5: ... AND G <= 0 AND N > 500                        -> reject
        self.assertFalse(e.record_visit_outcome([visit()], "V001", "completed", "n" * 501, day)[0])
        # PC6: ... AND N <= 500 AND O = missed AND N = 0         -> reject
        self.assertFalse(e.record_visit_outcome([visit()], "V001", "missed", "", day)[0])
        # PC7: ... AND O = missed AND N > 0                      -> accept, status missed
        v = [visit()]
        self.assertTrue(e.record_visit_outcome(v, "V001", "missed", "sick", day)[0])
        self.assertEqual(v[0]["status"], "missed")
        # PC8: ... AND O = completed                             -> accept, status completed
        v = [visit()]
        self.assertTrue(e.record_visit_outcome(v, "V001", "completed", "", day)[0])
        self.assertEqual(v[0]["outcome_date"], day)

    def test_concolic_iterations(self):
        e = self.e
        # Run 1: O=completed, G=0, N=0 -> accept
        self.assertTrue(e.record_visit_outcome([visit()], "V001", "completed", "", "2026-12-10")[0])
        # Negate 'O = completed' -> O = missed with N = 0 -> reject
        self.assertFalse(e.record_visit_outcome([visit()], "V001", "missed", "", "2026-12-10")[0])
        # Negate 'N = 0'          -> N = 1                 -> accept
        self.assertTrue(e.record_visit_outcome([visit()], "V001", "missed", "x", "2026-12-10")[0])
        # Negate 'G <= 0'         -> G = 1                 -> reject
        self.assertFalse(e.record_visit_outcome([visit()], "V001", "missed", "x", "2026-12-09")[0])


class TestVisitHistorySymbolic(unittest.TestCase):
    """VM03 get_visit_history. Symbols: s student filter, t status filter,
    a = date_from, b = date_to; per visit: vs, vt, vd."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.visits = [visit("V001", "completed", "2026-12-03"),
                       visit("V002", "scheduled", "2026-12-20", student_id="S002")]

    def test_symbolic_paths(self):
        e = self.e
        # PC1: t given AND t not in STATUSES                    -> []
        self.assertEqual(e.get_visit_history(self.visits, status="x"), [])
        # PC2: a and b valid AND a > b                           -> []
        self.assertEqual(e.get_visit_history(self.visits, date_from="2026-12-31", date_to="2026-12-01"), [])
        # PC3: all filters None                                  -> every visit, sorted
        self.assertEqual(len(e.get_visit_history(self.visits)), 2)
        # PC4: s given AND vs != s for V001, vs = s for V002     -> [V002]
        self.assertEqual(e.get_visit_history(self.visits, student_id="S002")[0]["visit_id"], "V002")
        # PC5: a given AND vd < a for V001, vd >= a for V002     -> [V002]
        self.assertEqual(len(e.get_visit_history(self.visits, date_from="2026-12-04")), 1)
        # PC6: b given AND vd > b for V002                       -> [V001]
        self.assertEqual(e.get_visit_history(self.visits, date_to="2026-12-10")[0]["visit_id"], "V001")

    def test_concolic_iterations(self):
        e = self.e
        # Run 1: t = completed -> V001 kept, V002 skipped (vt != t)
        self.assertEqual(len(e.get_visit_history(self.visits, status="completed")), 1)
        # Negate 'vt != t' for V002 -> t = scheduled -> V002 kept
        self.assertEqual(e.get_visit_history(self.visits, status="scheduled")[0]["visit_id"], "V002")
        # Negate 'a <= b' -> a > b -> []
        self.assertEqual(e.get_visit_history(self.visits, date_from="2026-12-05", date_to="2026-12-04"), [])


class TestRecordFeedbackSymbolic(unittest.TestCase):
    """VM04 record_feedback. Symbols: R role, X rating, C = len(comment),
    S visit status, P = existing feedback for R."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def test_symbolic_paths(self):
        e = self.e
        done = lambda **kw: [visit(status="completed", **kw)]
        # PC1: R not in {tutor, employer}                        -> reject
        self.assertFalse(e.record_feedback(done(), "V001", "admin", 4)[0])
        # PC2: R valid AND X not int                             -> reject
        self.assertFalse(e.record_feedback(done(), "V001", "tutor", 4.0)[0])
        # PC3: X int AND (X < 1 OR X > 5)                        -> reject
        self.assertFalse(e.record_feedback(done(), "V001", "tutor", 0)[0])
        # PC4: 1 <= X <= 2 AND C = 0                             -> reject
        self.assertFalse(e.record_feedback(done(), "V001", "tutor", 2)[0])
        # PC5: X valid AND S != completed                        -> reject
        self.assertFalse(e.record_feedback([visit()], "V001", "tutor", 4)[0])
        # PC6: S = completed AND P exists                        -> reject
        self.assertFalse(e.record_feedback(done(tutor_feedback={"rating": 3}), "V001", "tutor", 4)[0])
        # PC7: S = completed AND NOT P AND other role missing    -> accept, no average
        v = done()
        self.assertEqual(e.record_feedback(v, "V001", "tutor", 4), (True, "Tutor feedback saved."))
        self.assertNotIn("average_rating", v[0])
        # PC8: S = completed AND NOT P AND other role present    -> accept, average = (4 + 1) / 2
        v = done(tutor_feedback={"rating": 4, "comment": ""})
        self.assertTrue(e.record_feedback(v, "V001", "employer", 1, "Late")[0])
        self.assertEqual(v[0]["average_rating"], 2.5)

    def test_concolic_iterations(self):
        e = self.e
        # Run 1: X = 3, C = 0 -> accept
        self.assertTrue(e.record_feedback([visit(status="completed")], "V001", "tutor", 3)[0])
        # Negate 'X > 2' -> X = 2 with C = 0 -> reject
        self.assertFalse(e.record_feedback([visit(status="completed")], "V001", "tutor", 2)[0])
        # Negate 'C = 0' -> C = 4 -> accept
        self.assertTrue(e.record_feedback([visit(status="completed")], "V001", "tutor", 2, "Late")[0])
        # Negate 'X <= 5' -> X = 6 -> reject
        self.assertFalse(e.record_feedback([visit(status="completed")], "V001", "tutor", 6)[0])


class TestUpdateScheduleSymbolic(unittest.TestCase):
    """VM05 update_visit_schedule. Symbols: A action, S status, R = len(reason),
    G = days to current visit, C = reschedule count, H = days to new date,
    W new date weekday, Q = clash exists."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def test_symbolic_paths(self):
        e = self.e
        # PC1: A not in {reschedule, cancel}                     -> reject
        self.assertFalse(e.update_visit_schedule([visit()], "V001", "pause")[0])
        # PC2: A valid AND S != scheduled                        -> reject
        self.assertFalse(e.update_visit_schedule([visit(status="completed")], "V001", "cancel", reason="x")[0])
        # PC3: A = cancel AND R = 0                              -> reject
        self.assertFalse(e.update_visit_schedule([visit()], "V001", "cancel")[0])
        # PC4: A = cancel AND R > 0                              -> accept, cancelled
        self.assertTrue(e.update_visit_schedule([visit()], "V001", "cancel", reason="x")[0])
        # PC5: A = reschedule AND G < 2                          -> reject
        self.assertFalse(e.update_visit_schedule([visit(day="2026-12-02")], "V001", "reschedule", "2026-12-14")[0])
        # PC6: G >= 2 AND C >= 2                                 -> reject
        self.assertFalse(e.update_visit_schedule([visit(reschedule_count=2)], "V001", "reschedule", "2026-12-14")[0])
        # PC7: C < 2 AND H <= 0                                  -> reject
        self.assertFalse(e.update_visit_schedule([visit()], "V001", "reschedule", TODAY)[0])
        # PC8: H > 0 AND W >= 5                                  -> reject
        self.assertFalse(e.update_visit_schedule([visit()], "V001", "reschedule", "2026-12-13")[0])
        # PC9: W < 5 AND Q                                       -> reject
        clash = [visit(), visit("V002", day="2026-12-14")]
        self.assertFalse(e.update_visit_schedule(clash, "V001", "reschedule", "2026-12-14")[0])
        # PC10: W < 5 AND NOT Q                                  -> accept, C becomes C + 1
        v = [visit(reschedule_count=1)]
        self.assertTrue(e.update_visit_schedule(v, "V001", "reschedule", "2026-12-14")[0])
        self.assertEqual(v[0]["reschedule_count"], 2)

    def test_concolic_iterations(self):
        e = self.e
        # Run 1: G = 9, C = 0, H = 13, W = 0 -> accept
        self.assertTrue(e.update_visit_schedule([visit()], "V001", "reschedule", "2026-12-14")[0])
        # Negate 'C < 2' -> C = 2 -> reject
        self.assertFalse(e.update_visit_schedule([visit(reschedule_count=2)], "V001", "reschedule", "2026-12-14")[0])
        # Negate 'G >= 2' -> G = 1 -> reject
        self.assertFalse(e.update_visit_schedule([visit(day="2026-12-02")], "V001", "reschedule", "2026-12-14")[0])
        # Negate 'W < 5' -> W = 5 -> reject
        self.assertFalse(e.update_visit_schedule([visit()], "V001", "reschedule", "2026-12-12")[0])


class TestFlagAtRiskSymbolic(unittest.TestCase):
    """VM06 flag_at_risk_students. Symbols per student: M missed, X cancelled,
    O overdue, A average rating, L = days since last completed visit.
    Reasons r = [M>=1] + [X>=2] + [O>=1] + [A<2.5] + [L>60]."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def test_symbolic_paths(self):
        e = self.e
        # PC1: M=0 AND X<2 AND O=0 AND (no ratings) AND L<=60    -> r=0, not flagged
        self.assertEqual(e.flag_at_risk_students([visit(status="completed", day="2026-11-20")], TODAY), [])
        # PC2: M>=1 only                                         -> r=1, low
        self.assertEqual(e.flag_at_risk_students([visit(status="missed")], TODAY)[0]["risk_level"], "low")
        # PC3: M>=1 AND O>=1                                     -> r=2, medium
        both = [visit("V001", "missed"), visit("V002", "scheduled", "2026-11-20")]
        self.assertEqual(e.flag_at_risk_students(both, TODAY)[0]["risk_level"], "medium")
        # PC4: M>=1 AND O>=1 AND X>=2                            -> r=3, high
        three = both + [visit("V003", "cancelled"), visit("V004", "cancelled")]
        self.assertEqual(e.flag_at_risk_students(three, TODAY)[0]["risk_level"], "high")
        # PC5: A < 2.5 only (A = 2)                              -> r=1, low
        rated = [visit(status="completed", day="2026-11-25", tutor_feedback={"rating": 2})]
        self.assertEqual(len(e.flag_at_risk_students(rated, TODAY)), 1)
        # PC6: L > 60 only (L = 61)                              -> r=1, low
        self.assertEqual(len(e.flag_at_risk_students([visit(status="completed", day="2026-10-01")], TODAY)), 1)

    def test_concolic_iterations(self):
        e = self.e
        # Run 1: L = 60 -> r = 0 -> []
        self.assertEqual(e.flag_at_risk_students([visit(status="completed", day="2026-10-02")], TODAY), [])
        # Negate 'L <= 60' -> L = 61 -> flagged
        self.assertEqual(len(e.flag_at_risk_students([visit(status="completed", day="2026-10-01")], TODAY)), 1)
        # Run 2: X = 1 -> []; negate 'X < 2' -> X = 2 -> flagged
        self.assertEqual(e.flag_at_risk_students([visit(status="cancelled")], TODAY), [])
        two = [visit("V001", "cancelled"), visit("V002", "cancelled")]
        self.assertEqual(len(e.flag_at_risk_students(two, TODAY)), 1)


class TestRecordAssessmentSymbolic(unittest.TestCase):
    """VM07 record_assessment_component. Symbols: S status, C component,
    X score, W weight, V = completed visits, F = finalised, O = other weights."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()
        self.done = [visit(status="completed")]

    def run_with(self, assessments, visits, application, component, score, weight):
        return self.e.record_assessment_component(assessments, visits, application, component, score, weight)[0]

    def test_symbolic_paths(self):
        # PC1: S != accepted                                      -> reject
        self.assertFalse(self.run_with([], self.done, app("rejected"), "report", 60, 40))
        # PC2: S = accepted AND C not in COMPONENTS              -> reject
        self.assertFalse(self.run_with([], self.done, app(), "quiz", 60, 40))
        # PC3: ... AND (X < 0 OR X > 100)                        -> reject
        self.assertFalse(self.run_with([], self.done, app(), "report", 120, 40))
        # PC4: ... AND 0 <= X <= 100 AND (W < 1 OR W > 100)      -> reject
        self.assertFalse(self.run_with([], self.done, app(), "report", 60, 0))
        # PC5: ... AND 1 <= W <= 100 AND V = 0                   -> reject
        self.assertFalse(self.run_with([], [visit()], app(), "report", 60, 40))
        # PC6: ... AND V > 0 AND record exists AND F             -> reject
        self.assertFalse(self.run_with([{"application_id": "A001", "final_mark": 40}], self.done, app(), "report", 60, 40))
        # PC7: ... AND NOT F AND O + W > 100                     -> reject
        rec = [{"application_id": "A001", "final_mark": None, "components": {"logbook": {"score": 1, "weight": 61}}}]
        self.assertFalse(self.run_with(rec, self.done, app(), "report", 60, 40))
        # PC8: ... AND O + W <= 100                              -> accept (new record created)
        data = []
        self.assertTrue(self.run_with(data, self.done, app(), "report", 60, 40))
        self.assertEqual(data[0]["components"]["report"]["weight"], 40)

    def test_concolic_iterations(self):
        rec = [{"application_id": "A001", "final_mark": None, "components": {"logbook": {"score": 1, "weight": 60}}}]
        # Run 1: O = 60, W = 40 -> O + W = 100 -> accept
        self.assertTrue(self.run_with(rec, self.done, app(), "report", 60, 40))
        # Negate 'O + W <= 100' -> W = 41 on a different component -> reject
        self.assertFalse(self.run_with(rec, self.done, app(), "presentation", 60, 1))
        # Negate 'X <= 100' -> X = 100.5 -> reject
        self.assertFalse(self.run_with([], self.done, app(), "report", 100.5, 10))


class TestFinalMarkSymbolic(unittest.TestCase):
    """VM08 calculate_final_mark. Symbols: T total weight, M = weighted mark,
    P = 5 * missed visits (max 15), Z = some component below 30, R = at_risk.
    Computed mark = Z ? min(M - P, 39) : (M - P), clamped to 0..100."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def final(self, comps, visits=()):
        data = [{"application_id": "A001", "components": comps, "final_mark": None}]
        ok, msg = self.e.calculate_final_mark(data, list(visits), "A001")
        return ok, data[0]["final_mark"], data[0].get("grade"), msg

    def test_symbolic_paths(self):
        # PC1: T != 100                                         -> reject
        self.assertFalse(self.final({"report": {"score": 70, "weight": 99}})[0])
        # PC2: T = 100 AND NOT Z AND P = 0 AND M >= 70           -> First, M = 0.6*80 + 0.4*70 = 76
        self.assertEqual(self.final({"report": {"score": 80, "weight": 60}, "logbook": {"score": 70, "weight": 40}})[1:3], (76.0, "First"))
        # PC3: T = 100 AND NOT Z AND P = 10                      -> 76 - 10 = 66, 2:1
        missed = [visit("V1", "missed"), visit("V2", "missed")]
        self.assertEqual(self.final({"report": {"score": 76, "weight": 100}}, missed)[1:3], (66.0, "2:1"))
        # PC4: T = 100 AND Z AND M - P > 39                       -> capped at 39, Fail
        self.assertEqual(self.final({"report": {"score": 25, "weight": 10}, "logbook": {"score": 95, "weight": 90}})[1:3], (39.0, "Fail"))
        # PC5: T = 100 AND M - P < 0                              -> clamped to 0
        many = [visit("V%d" % i, "missed") for i in range(3)]
        self.assertEqual(self.final({"report": {"score": 5, "weight": 100}}, many)[1], 0.0)
        # PC6: T = 100 AND R                                       -> moderation note
        self.assertIn("Moderation", self.final({"report": {"score": 60, "weight": 100}}, [visit(at_risk=True)])[3])

    def test_concolic_iterations(self):
        # Run 1: M = 50, P = 0 -> 50.0 (2:2)
        self.assertEqual(self.final({"report": {"score": 50, "weight": 100}})[2], "2:2")
        # Negate 'M >= 50' -> M = 49.99 -> Third
        self.assertEqual(self.final({"report": {"score": 49.99, "weight": 100}})[2], "Third")
        # Negate 'NOT Z' -> one component at 29 with M > 39 -> 39.0
        self.assertEqual(self.final({"report": {"score": 29, "weight": 1}, "logbook": {"score": 60, "weight": 99}})[1], 39.0)
        # Negate 'P = 0' -> one missed visit -> 50 - 5 = 45 (Third)
        self.assertEqual(self.final({"report": {"score": 50, "weight": 100}}, [visit(status="missed")])[1:3], (45.0, "Third"))


class TestMonitoringReportSymbolic(unittest.TestCase):
    """VM09 generate_monitoring_report. Symbols: s student filter, r at_risk_only,
    per visit vs (status), g (days to visit), k (at_risk); c completed, m missed."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def test_symbolic_paths(self):
        e = self.e
        # PC1: s given AND s is blank                                -> empty report
        self.assertEqual(e.generate_monitoring_report([visit()], [], TODAY, student_id="")["total_visits"], 0)
        # PC2: vs = scheduled AND 0 <= g <= 14                       -> upcoming
        self.assertEqual(e.generate_monitoring_report([visit(day="2026-12-15")], [], TODAY)["upcoming_visits"], ["V001"])
        # PC3: vs = scheduled AND g > 14                             -> not upcoming
        self.assertEqual(e.generate_monitoring_report([visit(day="2026-12-16")], [], TODAY)["upcoming_visits"], [])
        # PC4: c + m > 0                                              -> rate = 100 * c / (c + m)
        visits = [visit("V1", "completed"), visit("V2", "completed"), visit("V3", "missed")]
        self.assertEqual(e.generate_monitoring_report(visits, [], TODAY)["completion_rate"], 66.67)
        # PC5: r AND NOT k                                           -> student excluded
        self.assertEqual(e.generate_monitoring_report([visit()], [], TODAY, at_risk_only=True)["students"], [])
        # PC6: r AND k                                               -> student included
        self.assertEqual(len(e.generate_monitoring_report([visit(at_risk=True)], [], TODAY, at_risk_only=True)["students"]), 1)

    def test_concolic_iterations(self):
        e = self.e
        # Run 1: g = 14 -> upcoming
        self.assertEqual(len(e.generate_monitoring_report([visit(day="2026-12-15")], [], TODAY)["upcoming_visits"]), 1)
        # Negate 'g >= 0' -> g = -1 -> not upcoming
        self.assertEqual(e.generate_monitoring_report([visit(day="2026-11-30")], [], TODAY)["upcoming_visits"], [])
        # Negate 'c + m > 0' -> only scheduled visits -> rate stays 0.0
        self.assertEqual(e.generate_monitoring_report([visit()], [], TODAY)["completion_rate"], 0.0)


class TestGuardPathsSymbolic(unittest.TestCase):
    """Guard-clause paths for every function. Symbol tau(x) = runtime type of x.
    Each PC below is the first decision of the function evaluated to True."""

    def setUp(self):
        self.e = PlacementMonitoringEngine()

    def test_symbolic_persistence_paths(self):
        import os
        import tempfile
        path = os.path.join(tempfile.mkdtemp(), "v.json")
        # PC: NOT exists(path)                                  -> []
        self.assertEqual(self.e.load_visits(path), [])
        # PC: tau(visits) != list                               -> False
        self.assertFalse(self.e.save_visits(None, path))
        # PC: exists AND JSON is a list                          -> list returned
        self.assertTrue(self.e.save_assessments([{"a": 1}], path))
        self.assertEqual(self.e.load_assessments(path), [{"a": 1}])
        # PC: exists AND JSON not a list                         -> []
        with open(path, "w") as handle:
            handle.write("{}")
        self.assertEqual(self.e.load_visits(path), [])
        # PC: exists AND JSON invalid                            -> []
        with open(path, "w") as handle:
            handle.write("{")
        self.assertEqual(self.e.load_visits(path), [])
        # PC: path is a directory (OSError)                      -> False
        self.assertFalse(self.e.save_visits([], os.path.dirname(path)))

    def test_symbolic_guard_paths(self):
        e = self.e
        # VM01: tau(visits) != list ; I = None ; date valid but today invalid
        self.assertFalse(e.schedule_visit(None, app(), "2026-12-10", "initial")[0])
        self.assertFalse(e.schedule_visit([], app(app_id=None), "2026-12-10", "initial")[0])
        self.assertFalse(e.schedule_visit([], app(), "2026-12-10", "initial", "bad")[0])
        # VM02: tau(visits) != list ; stored date invalid ; tau(notes) != str
        self.assertFalse(e.record_visit_outcome(None, "V001", "completed")[0])
        self.assertFalse(e.record_visit_outcome([visit(day="x")], "V001", "completed")[0])
        self.assertFalse(e.record_visit_outcome([visit()], "V001", "completed", None, "2026-12-10")[0])
        # VM03: each filter invalid -> []
        for kwargs in ({"visit_type": "x"}, {"date_from": "x"}, {"date_to": "x"}):
            self.assertEqual(e.get_visit_history([visit()], **kwargs), [])
        self.assertEqual(e.get_visit_history(None), [])
        self.assertEqual(len(e.get_visit_history(["x", visit(), visit("V2", visit_type="final")], visit_type="final")), 1)
        # VM04: tau(visits) != list ; tau(comment) != str ; len > 500 ; not found
        self.assertFalse(e.record_feedback(None, "V001", "tutor", 3)[0])
        self.assertFalse(e.record_feedback([visit(status="completed")], "V001", "tutor", 3, 1)[0])
        self.assertFalse(e.record_feedback([visit(status="completed")], "V001", "tutor", 3, "c" * 501)[0])
        self.assertFalse(e.record_feedback([visit(status="completed")], "V9", "tutor", 3)[0])
        # VM05: tau(visits) != list ; not found ; tau(reason) != str ; dates invalid
        self.assertFalse(e.update_visit_schedule(None, "V001", "cancel")[0])
        self.assertFalse(e.update_visit_schedule([visit()], "V9", "cancel", reason="x")[0])
        self.assertFalse(e.update_visit_schedule([visit()], "V001", "cancel", reason=1)[0])
        self.assertFalse(e.update_visit_schedule([visit()], "V001", "reschedule", "x")[0])
        self.assertFalse(e.update_visit_schedule([visit(day="x")], "V001", "reschedule", "2026-12-14")[0])
        # VM06: each parameter guard
        for kwargs in ({"rating_threshold": "3"}, {"rating_threshold": 0}, {"inactivity_days": 0}):
            self.assertEqual(e.flag_at_risk_students([visit()], TODAY, **kwargs), [])
        self.assertEqual(e.flag_at_risk_students(None, TODAY), [])
        self.assertEqual(e.flag_at_risk_students([], "x"), [])
        # VM07: tau guards for lists, application, id, score, weight
        done = [visit(status="completed")]
        self.assertFalse(e.record_assessment_component(None, done, app(), "report", 1, 1)[0])
        self.assertFalse(e.record_assessment_component([], done, None, "report", 1, 1)[0])
        self.assertFalse(e.record_assessment_component([], done, app(app_id=" "), "report", 1, 1)[0])
        self.assertFalse(e.record_assessment_component([], done, app(), "report", "1", 1)[0])
        self.assertFalse(e.record_assessment_component([], done, app(), "report", 1, 1.5)[0])
        self.assertFalse(e.record_assessment_component([], done, app(), "report", 1, 101)[0])
        two = [{"application_id": "A001", "final_mark": None, "components": {"report": {"score": 1, "weight": 10}}}]
        self.assertIn("updated", e.record_assessment_component(["x"] + two, ["x"] + done, app(), "report", 50, 20)[1])
        # VM08: tau guards ; no record ; already final ; empty ; corrupt part
        self.assertFalse(e.calculate_final_mark(None, [], "A001")[0])
        self.assertFalse(e.calculate_final_mark([], [], "")[0])
        self.assertFalse(e.calculate_final_mark(["x"], [], "A001")[0])
        self.assertFalse(e.calculate_final_mark([{"application_id": "A001", "final_mark": 5}], [], "A001")[0])
        self.assertFalse(e.calculate_final_mark([{"application_id": "A001", "components": {}, "final_mark": None}], [], "A001")[0])
        self.assertFalse(e.calculate_final_mark([{"application_id": "A001", "components": {"r": 1}, "final_mark": None}], [], "A001")[0])
        data = [{"application_id": "A001", "components": {"report": {"score": 60, "weight": 100}}, "final_mark": None}]
        self.assertTrue(e.calculate_final_mark(data, ["x", visit(application_id="A9")], "A001")[0])
        # VM09: tau guards ; invalid date ; non-str student ; marks attached
        self.assertEqual(e.generate_monitoring_report(None, [])["total_visits"], 0)
        self.assertEqual(e.generate_monitoring_report([], [], "x")["total_visits"], 0)
        self.assertEqual(e.generate_monitoring_report([visit()], [], TODAY, student_id=1)["total_visits"], 0)
        marks = ["x", {"student_id": "S001", "final_mark": 65.0, "grade": "2:1"}]
        rows = ["x", {"status": "completed"}, visit(), visit("V2", student_id="S9"), visit("V3", "missed"), visit("V4", "cancelled", day="bad")]
        r = e.generate_monitoring_report(rows, marks, TODAY, student_id="S001")
        self.assertEqual((r["total_visits"], r["average_final_mark"], r["grade_distribution"]), (3, 65.0, {"2:1": 1}))


if __name__ == "__main__":
    unittest.main()
