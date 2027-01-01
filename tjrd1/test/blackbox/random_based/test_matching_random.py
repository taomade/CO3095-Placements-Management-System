"""Black-Box Random-Based Tests for MatchingApprovalEngine."""

import random
import unittest
from src.matching_engine import MatchingApprovalEngine


class TestMatchingRandom(unittest.TestCase):
    """Seeded random input fuzzing across MS01-MS09."""

    def setUp(self):
        self.engine = MatchingApprovalEngine()
        self.rng = random.Random(3095)
        self.skills_pool = ["Python", "SQL", "Git", "Docker", "Java", "AWS"]
        self.locations = ["London", "Leicester", "Manchester", "Remote"]

    def _rand_student(self, idx):
        return {
            "student_id": f"S{idx:03d}",
            "name": f"Student{idx}",
            "degree": "CS",
            "year": self.rng.choice([1, 2, 3, 4, 5]),
            "gpa": round(self.rng.uniform(1.5, 4.2), 2),
            "skills": self.rng.sample(self.skills_pool, self.rng.randint(0, 4)),
            "preferred_locations": self.rng.sample(self.locations, self.rng.randint(0, 2)),
            "min_salary": self.rng.choice([0, 18000, 22000, 26000, 32000]),
            "placed": self.rng.choice([False, False, True]),
        }

    def _rand_placement(self, idx):
        slots = self.rng.randint(0, 3)
        filled = self.rng.randint(0, max(slots, 1))
        return {
            "placement_id": f"P{idx:03d}",
            "company": f"Co{idx}",
            "role": "Intern",
            "location": self.rng.choice(self.locations),
            "salary": self.rng.choice([17000, 21000, 25000, 30000]),
            "required_skills": self.rng.sample(self.skills_pool, self.rng.randint(0, 3)),
            "min_gpa": round(self.rng.uniform(2.0, 3.8), 2),
            "deadline": self.rng.choice(["2026-11-15", "2026-12-31"]),
            "slots": slots,
            "filled_slots": filled,
            "status": self.rng.choice(["open", "open", "closed"]),
        }

    def test_random_eligibility_and_scoring_invariants(self):
        for i in range(50):
            s = self._rand_student(i)
            p = self._rand_placement(i)
            ok, reasons = self.engine.check_student_eligibility(s, p, "2026-12-10")
            self.assertIsInstance(ok, bool)
            self.assertEqual(ok, len(reasons) == 0)
            score = self.engine.score_placement_match(s, p)
            self.assertGreaterEqual(score, 0.0)
            self.assertLessEqual(score, 100.0)

    def test_random_shortlist_and_audit_invariants(self):
        students = [self._rand_student(i) for i in range(15)]
        placements = [self._rand_placement(i) for i in range(5)]
        apps = [
            {
                "application_id": f"A{i:03d}",
                "student_id": students[i % len(students)]["student_id"],
                "placement_id": placements[i % len(placements)]["placement_id"],
                "status": self.rng.choice(["submitted", "shortlisted", "approved", "rejected"]),
                "submitted_date": "2026-12-05",
                "tutor_approved": self.rng.choice([True, False]),
                "employer_approved": self.rng.choice([True, False]),
            }
            for i in range(25)
        ]
        short = self.engine.shortlist_candidates(placements[0], students, apps, max_shortlist=3, min_score=0.0)
        self.assertLessEqual(len(short), 3)
        report = self.engine.audit_matching_pipeline(students, placements, apps)
        self.assertEqual(report["total_students"], len(students))
        self.assertGreaterEqual(report["placement_rate"], 0.0)
        self.assertLessEqual(report["placement_rate"], 100.0)


if __name__ == "__main__":
    unittest.main()