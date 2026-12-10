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


if __name__ == "__main__":
    unittest.main()
