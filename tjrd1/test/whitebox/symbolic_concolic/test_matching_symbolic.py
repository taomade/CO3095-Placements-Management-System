"""White-Box Symbolic Execution & Concolic Tests for MatchingApprovalEngine."""

import unittest
from src.matching_engine import MatchingApprovalEngine


class TestMatchingSymbolicConcolic(unittest.TestCase):
    """Test cases derived via symbolic path conditions and concolic negation."""

    def setUp(self):
        self.engine = MatchingApprovalEngine()

    def test_symbolic_paths_score_placement_match(self):
        # Path 1: All skills matched (+55), GPA margin >= 0.8 (+20), preferred loc (+15), salary >= 1.15x (+10) -> 100.0
        s1 = {"gpa": 3.8, "skills": ["Python", "SQL"], "preferred_locations": ["London"], "min_salary": 20000}
        p1 = {"required_skills": ["Python", "SQL"], "min_gpa": 3.0, "location": "London", "salary": 25000}
        self.assertEqual(self.engine.score_placement_match(s1, p1), 100.0)

        # Path 2: Partial skills (0.5 -> +25), GPA margin 0.4..0.8 (+14), remote fallback (+10), salary == min (+6) -> 55.0
        s2 = {"gpa": 3.5, "skills": ["Python"], "preferred_locations": ["London"], "min_salary": 20000}
        p2 = {"required_skills": ["Python", "SQL"], "min_gpa": 3.0, "location": "Remote", "salary": 20000}
        self.assertEqual(self.engine.score_placement_match(s2, p2), 55.0)

        # Path 3: GPA margin 0.0..0.4 (+8), salary 0.85x..1.0x (+2)
        s3 = {"gpa": 3.1, "skills": ["Python"], "preferred_locations": ["London"], "min_salary": 20000}
        p3 = {"required_skills": ["Python", "SQL"], "min_gpa": 3.0, "location": "Leeds", "salary": 18000}
        self.assertEqual(self.engine.score_placement_match(s3, p3), 35.0)

    def test_concolic_negated_paths_recommend_and_shortlist(self):
        # Negated guard clauses: invalid types, top_n <= 0, negative min_score
        self.assertEqual(self.engine.recommend_placements_for_student(None, []), [])
        self.assertEqual(self.engine.recommend_placements_for_student({}, [], top_n=0), [])

        student = {
            "student_id": "S1", "year": 3, "gpa": 3.5, "skills": ["Python"],
            "preferred_locations": ["London"], "min_salary": 20000, "placed": False,
        }
        placement = {
            "placement_id": "P1", "company": "Acme", "role": "Dev", "location": "London",
            "salary": 24000, "required_skills": ["Python"], "min_gpa": 3.0,
            "deadline": "2026-12-31", "slots": 1, "filled_slots": 0, "status": "open",
        }
        # Negative min_score clamped to 0.0; high min_score filters out
        self.assertEqual(
            len(self.engine.recommend_placements_for_student(student, ["bad", placement], min_score=-5)),
            1,
        )
        self.assertEqual(
            self.engine.recommend_placements_for_student(student, [placement], min_score=99.9),
            [],
        )

        # Shortlist guard clauses
        self.assertEqual(self.engine.shortlist_candidates(None, [], []), [])
        self.assertEqual(self.engine.shortlist_candidates({"placement_id": ""}, [], []), [])

    def test_concolic_negated_paths_approvals_offers_and_audit(self):
        # Approval guard clauses
        self.assertFalse(self.engine.process_approval_decision(None, "tutor", True)[0])
        self.assertFalse(self.engine.process_approval_decision({}, 123, True)[0])
        self.assertFalse(self.engine.process_approval_decision({"status": "waitlisted"}, "tutor", True)[0])

        # Offer allocation guard clauses
        self.assertEqual(self.engine.allocate_placement_offers(None, [], []), {"offers_sent": [], "waitlisted": []})
        self.assertEqual(
            self.engine.allocate_placement_offers({"status": "closed"}, [], []),
            {"offers_sent": [], "waitlisted": []},
        )
        self.assertEqual(
            self.engine.allocate_placement_offers({"status": "open", "slots": 1, "filled_slots": 1}, [], []),
            {"offers_sent": [], "waitlisted": []},
        )

        # Offer response guard clauses
        self.assertFalse(self.engine.handle_offer_response("", True, [], [], [])[0])
        self.assertFalse(self.engine.handle_offer_response("A999", True, [], [], [])[0])

        # Waitlist promotion guard clauses
        self.assertIsNone(self.engine.promote_from_waitlist(None, [], []))
        self.assertIsNone(self.engine.promote_from_waitlist({"status": "closed", "slots": 1, "filled_slots": 0}, [], []))

        # Audit guard clause
        self.assertEqual(self.engine.audit_matching_pipeline(None, [], [])["total_students"], 0)


if __name__ == "__main__":
    unittest.main()