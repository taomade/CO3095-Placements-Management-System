"""White-Box Mutation-Killing Tests for MatchingApprovalEngine."""

import unittest
from src.matching_engine import MatchingApprovalEngine


class TestMatchingMutationKilling(unittest.TestCase):
    """Targets boundary (< vs <=), arithmetic, and boolean-operator mutants."""

    def setUp(self):
        self.engine = MatchingApprovalEngine()

    def test_kill_gpa_and_year_boundary_mutants(self):
        p = {
            "placement_id": "P1", "status": "open", "slots": 1, "filled_slots": 0,
            "min_gpa": 3.0, "deadline": "2026-12-10", "required_skills": ["Python"],
        }
        # Exact boundaries: year == 2, year == 4, gpa == min_gpa, date == deadline
        for yr in (2, 4):
            s = {"placed": False, "year": yr, "gpa": 3.0, "skills": ["Python"]}
            ok, reasons = self.engine.check_student_eligibility(s, p, "2026-12-10")
            self.assertTrue(ok, reasons)

        # Just outside boundaries: year == 5, gpa == 2.99
        s_bad = {"placed": False, "year": 5, "gpa": 2.99, "skills": ["Python"]}
        ok, reasons = self.engine.check_student_eligibility(s_bad, p, "2026-12-10")
        self.assertFalse(ok)
        self.assertEqual(len(reasons), 2)

    def test_kill_capacity_and_waitlist_mutants(self):
        students = [
            {"student_id": "S1", "gpa": 3.5, "skills": ["Python"], "preferred_locations": ["London"], "min_salary": 20000, "placed": False},
            {"student_id": "S2", "gpa": 3.2, "skills": ["Python"], "preferred_locations": ["London"], "min_salary": 20000, "placed": False},
        ]
        placements = [
            {"placement_id": "P1", "location": "London", "salary": 24000, "required_skills": ["Python"], "min_gpa": 3.0, "slots": 1, "filled_slots": 0, "status": "open"}
        ]
        apps = [
            {"application_id": "A1", "student_id": "S1", "placement_id": "P1", "status": "approved", "submitted_date": "2026-12-01"},
            {"application_id": "A2", "student_id": "S2", "placement_id": "P1", "status": "approved", "submitted_date": "2026-12-02"},
        ]
        alloc = self.engine.allocate_placement_offers(placements[0], apps, students)
        self.assertEqual(alloc["offers_sent"], ["A1"])
        self.assertEqual(alloc["waitlisted"], ["A2"])

        # Accepting fills slot (0 -> 1) and closes placement; second accept must fail
        ok, _ = self.engine.handle_offer_response("A1", True, students, placements, apps)
        self.assertTrue(ok)
        self.assertEqual(placements[0]["filled_slots"], 1)
        self.assertEqual(placements[0]["status"], "closed")
        self.assertIsNone(self.engine.promote_from_waitlist(placements[0], students, apps))


if __name__ == "__main__":
    unittest.main()