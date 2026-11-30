"""Black-Box Specification-Based Tests for MatchingApprovalEngine."""

import unittest
from src.matching_engine import MatchingApprovalEngine


class TestMatchingBlackBoxSpec(unittest.TestCase):
    """Category Partition, Equivalence Partitioning, and BVA tests."""

    def setUp(self):
        self.engine = MatchingApprovalEngine()
        self.students = [
            {
                "student_id": "S001",
                "name": "Alice",
                "degree": "Computer Science",
                "year": 3,
                "gpa": 3.7,
                "skills": ["Python", "SQL", "Git"],
                "preferred_locations": ["London", "Leicester"],
                "min_salary": 22000,
                "placed": False,
            },
            {
                "student_id": "S002",
                "name": "Bob",
                "degree": "Software Engineering",
                "year": 2,
                "gpa": 3.1,
                "skills": ["Python"],
                "preferred_locations": ["Remote"],
                "min_salary": 20000,
                "placed": False,
            },
        ]
        self.placements = [
            {
                "placement_id": "P001",
                "company": "TechCorp",
                "role": "Backend Intern",
                "location": "London",
                "salary": 26000,
                "required_skills": ["Python", "SQL"],
                "min_gpa": 3.0,
                "deadline": "2026-12-31",
                "slots": 1,
                "filled_slots": 0,
                "status": "open",
            },
            {
                "placement_id": "P002",
                "company": "DataLabs",
                "role": "QA Analyst Intern",
                "location": "Remote",
                "salary": 21000,
                "required_skills": ["Python"],
                "min_gpa": 2.8,
                "deadline": "2026-12-31",
                "slots": 2,
                "filled_slots": 0,
                "status": "open",
            },
        ]

    def test_ms01_eligibility_valid_and_invalid_boundaries(self):
        ok, reasons = self.engine.check_student_eligibility(
            self.students[0], self.placements[0], "2026-12-10"
        )
        self.assertTrue(ok)
        self.assertEqual(reasons, [])

        # Past deadline boundary
        ok_late, late_reasons = self.engine.check_student_eligibility(
            self.students[0], self.placements[0], "2027-01-01"
        )
        self.assertFalse(ok_late)
        self.assertIn("Application deadline has passed.", late_reasons)

    def test_ms02_score_match_ordering(self):
        s_alice = self.engine.score_placement_match(
            self.students[0], self.placements[0]
        )
        s_bob = self.engine.score_placement_match(
            self.students[1], self.placements[0]
        )
        self.assertGreater(s_alice, s_bob)
        self.assertEqual(self.engine.score_placement_match(None, {}), 0.0)

    def test_ms03_recommend_placements_top_n(self):
        recs = self.engine.recommend_placements_for_student(
            self.students[0], self.placements, top_n=1
        )
        self.assertEqual(len(recs), 1)
        self.assertEqual(recs[0]["placement_id"], "P001")

    def test_ms04_shortlist_candidates(self):
        apps = [
            {
                "application_id": "A001",
                "student_id": "S001",
                "placement_id": "P001",
                "status": "submitted",
                "submitted_date": "2026-12-02",
                "tutor_approved": False,
                "employer_approved": False,
            },
            {
                "application_id": "A002",
                "student_id": "S002",
                "placement_id": "P001",
                "status": "submitted",
                "submitted_date": "2026-12-01",
                "tutor_approved": False,
                "employer_approved": False,
            },
        ]
        short = self.engine.shortlist_candidates(
            self.placements[0], self.students, apps, max_shortlist=1, min_score=30.0
        )
        self.assertEqual(len(short), 1)
        self.assertEqual(short[0]["student_id"], "S001")
        self.assertEqual(apps[0]["status"], "shortlisted")

    def test_ms05_dual_approval_and_rejection(self):
        app = {
            "application_id": "A001",
            "student_id": "S001",
            "placement_id": "P001",
            "status": "shortlisted",
            "tutor_approved": False,
            "employer_approved": False,
        }
        # Employer cannot approve before tutor
        ok, _ = self.engine.process_approval_decision(app, "employer", True)
        self.assertFalse(ok)

        ok_t, _ = self.engine.process_approval_decision(app, "tutor", True)
        self.assertTrue(ok_t)
        ok_e, _ = self.engine.process_approval_decision(app, "employer", True)
        self.assertTrue(ok_e)
        self.assertEqual(app["status"], "approved")

    def test_ms06_ms07_ms08_offer_conflict_and_waitlist(self):
        apps = [
            {
                "application_id": "A001",
                "student_id": "S001",
                "placement_id": "P001",
                "status": "approved",
                "submitted_date": "2026-12-01",
                "tutor_approved": True,
                "employer_approved": True,
            },
            {
                "application_id": "A002",
                "student_id": "S002",
                "placement_id": "P001",
                "status": "approved",
                "submitted_date": "2026-12-02",
                "tutor_approved": True,
                "employer_approved": True,
            },
            {
                "application_id": "A003",
                "student_id": "S001",
                "placement_id": "P002",
                "status": "submitted",
                "submitted_date": "2026-12-03",
                "tutor_approved": False,
                "employer_approved": False,
            },
        ]
        alloc = self.engine.allocate_placement_offers(
            self.placements[0], apps, self.students
        )
        self.assertEqual(alloc["offers_sent"], ["A001"])
        self.assertEqual(alloc["waitlisted"], ["A002"])

        # S001 declines -> promote S002 from waitlist
        ok_dec, _ = self.engine.handle_offer_response(
            "A001", False, self.students, self.placements, apps
        )
        self.assertTrue(ok_dec)
        promoted = self.engine.promote_from_waitlist(
            self.placements[0], self.students, apps
        )
        self.assertEqual(promoted, "A002")

        # S002 accepts -> placement closes
        ok_acc, _ = self.engine.handle_offer_response(
            "A002", True, self.students, self.placements, apps
        )
        self.assertTrue(ok_acc)
        self.assertEqual(self.placements[0]["status"], "closed")

    def test_ms09_audit_pipeline(self):
        apps = [
            {
                "application_id": "A001",
                "student_id": "S001",
                "placement_id": "P001",
                "status": "submitted",
                "tutor_approved": False,
                "employer_approved": False,
            }
        ]
        report = self.engine.audit_matching_pipeline(
            self.students, self.placements, apps
        )
        self.assertEqual(report["total_students"], 2)
        self.assertEqual(report["pending_tutor_approvals"], 1)
        self.assertEqual(report["placement_rate"], 0.0)


if __name__ == "__main__":
    unittest.main()