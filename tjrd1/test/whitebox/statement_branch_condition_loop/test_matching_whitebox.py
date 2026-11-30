"""White-Box Statement, Branch, Condition, and Loop Tests."""

import unittest
from src.matching_engine import MatchingApprovalEngine


class TestMatchingWhiteBox(unittest.TestCase):
    """Covers edge branches, compound conditions, and loop sizes."""

    def setUp(self):
        self.engine = MatchingApprovalEngine()

    def test_eligibility_all_failure_branches(self):
        self.assertFalse(self.engine.check_student_eligibility(None, {})[0])
        bad_student = {"placed": True, "year": 1, "gpa": 5.0, "skills": []}
        bad_placement = {
            "status": "closed",
            "slots": 0,
            "filled_slots": 0,
            "required_skills": ["Java"],
        }
        ok, reasons = self.engine.check_student_eligibility(
            bad_student, bad_placement
        )
        self.assertFalse(ok)
        self.assertGreaterEqual(len(reasons), 5)

        full_placement = {
            "status": "open",
            "slots": 1,
            "filled_slots": 1,
            "min_gpa": 3.5,
            "required_skills": ["Python"],
        }
        low_gpa_student = {"placed": False, "year": 3, "gpa": 2.0, "skills": ["C"]}
        ok2, reasons2 = self.engine.check_student_eligibility(
            low_gpa_student, full_placement
        )
        self.assertFalse(ok2)
        self.assertIn("Student GPA below placement minimum.", reasons2)
        self.assertIn("Placement has no remaining slots.", reasons2)

    def test_score_all_salary_gpa_location_branches(self):
        # No required skills + remote + high margin + high salary
        stu = {
            "gpa": 3.9,
            "skills": [],
            "preferred_locations": [],
            "min_salary": 20000,
        }
        plc = {
            "required_skills": [],
            "min_gpa": 3.0,
            "location": "Remote",
            "salary": 25000,
        }
        self.assertGreater(self.engine.score_placement_match(stu, plc), 50.0)

        # Negative GPA margin + low salary penalty
        stu2 = {
            "gpa": 2.0,
            "skills": ["Python"],
            "preferred_locations": ["Manchester"],
            "min_salary": 30000,
        }
        plc2 = {
            "required_skills": ["Java"],
            "min_gpa": 3.5,
            "location": "Bristol",
            "salary": 18000,
        }
        self.assertEqual(self.engine.score_placement_match(stu2, plc2), 0.0)

    def test_approval_error_and_rejection_branches(self):
        app = {"status": "submitted", "tutor_approved": False}
        self.assertFalse(
            self.engine.process_approval_decision(app, "admin", True)[0]
        )
        self.assertFalse(
            self.engine.process_approval_decision(app, "tutor", False, "")[0]
        )
        ok, _ = self.engine.process_approval_decision(
            app, "tutor", False, "Missing CV"
        )
        self.assertTrue(ok)
        self.assertEqual(app["status"], "rejected")
        # Cannot re-review rejected app
        self.assertFalse(
            self.engine.process_approval_decision(app, "tutor", True)[0]
        )

    def test_offer_acceptance_withdraws_conflicts(self):
        students = [{"student_id": "S1", "placed": False}]
        placements = [
            {"placement_id": "P1", "slots": 1, "filled_slots": 0, "status": "open"},
            {"placement_id": "P2", "slots": 1, "filled_slots": 0, "status": "open"},
        ]
        apps = [
            {"application_id": "A1", "student_id": "S1", "placement_id": "P1", "status": "offer_sent"},
            {"application_id": "A2", "student_id": "S1", "placement_id": "P2", "status": "submitted"},
        ]
        ok, msg = self.engine.handle_offer_response(
            "A1", True, students, placements, apps
        )
        self.assertTrue(ok)
        self.assertIn("withdrew 1", msg)
        self.assertEqual(apps[1]["status"], "withdrawn")


if __name__ == "__main__":
    unittest.main()