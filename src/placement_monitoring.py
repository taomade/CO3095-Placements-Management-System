"""Placement monitoring, visits and assessments engine (Module 4)."""

import json
import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

DATA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "data",
    "visits.json",
)
ASSESSMENT_PATH = os.path.join(os.path.dirname(DATA_PATH), "assessments.json")


class PlacementMonitoringEngine:
    """Schedules visits, records outcomes and feedback, and flags risk."""

    VISIT_TYPES = ("initial", "midpoint", "final")
    VISIT_STATUSES = ("scheduled", "completed", "missed", "cancelled")
    PREVIOUS_TYPE = {"midpoint": "initial", "final": "midpoint"}
    MAX_DAYS_AHEAD = 365
    MAX_NOTES_LENGTH = 500
    MIN_NOTICE_DAYS = 2
    MAX_RESCHEDULES = 2
    COMPONENTS = ("report", "presentation", "logbook", "employer_review")
    COMPONENT_FAIL_MARK = 30
    MISSED_VISIT_PENALTY = 5
    MAX_PENALTY = 15
    GRADE_BOUNDARIES = ((70, "First"), (60, "2:1"), (50, "2:2"), (40, "Third"))
    UPCOMING_WINDOW_DAYS = 14

    # ------------------------------------------------------------------
    # Persistence helpers (serialised text file storage)
    # ------------------------------------------------------------------
    def load_visits(self, path: str = DATA_PATH) -> List[Dict[str, Any]]:
        """Load visit records from the JSON file, or [] if unavailable."""
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as handle:
                data = json.load(handle)
        except (ValueError, OSError):
            return []
        return data if isinstance(data, list) else []

    def save_visits(self, visits: List[Dict[str, Any]], path: str = DATA_PATH) -> bool:
        """Write visit records to the JSON file. Returns True on success."""
        if not isinstance(visits, list):
            return False
        try:
            folder = os.path.dirname(path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(path, "w", encoding="utf-8") as handle:
                json.dump(visits, handle, indent=2)
            return True
        except OSError:
            return False

    def load_assessments(self, path: str = ASSESSMENT_PATH) -> List[Dict[str, Any]]:
        """Load assessment records from the JSON file, or [] if unavailable."""
        return self.load_visits(path)

    def save_assessments(self, assessments: List[Dict[str, Any]], path: str = ASSESSMENT_PATH) -> bool:
        """Write assessment records to the JSON file. Returns True on success."""
        return self.save_visits(assessments, path)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _valid_date(value: Any) -> bool:
        """Return True if value is a real date written as YYYY-MM-DD."""
        if not isinstance(value, str) or len(value) != 10:
            return False
        try:
            datetime.strptime(value, "%Y-%m-%d")
        except ValueError:
            return False
        return True

    @staticmethod
    def _days_between(start: str, end: str) -> int:
        """Whole days from start to end (negative if end is earlier)."""
        first = datetime.strptime(start, "%Y-%m-%d")
        second = datetime.strptime(end, "%Y-%m-%d")
        return (second - first).days

    @staticmethod
    def _is_weekend(value: str) -> bool:
        """Return True if the YYYY-MM-DD date is a Saturday or Sunday."""
        return datetime.strptime(value, "%Y-%m-%d").weekday() >= 5

    @staticmethod
    def _find(visits: Any, visit_id: Any) -> Optional[Dict[str, Any]]:
        """Return the visit with the given visit_id, or None."""
        if not isinstance(visits, list):
            return None
        for visit in visits:
            if isinstance(visit, dict) and visit.get("visit_id") == visit_id:
                return visit
        return None

    @staticmethod
    def _next_visit_id(visits: List[Dict[str, Any]]) -> str:
        """Generate the next free visit ID such as V001."""
        highest = 0
        for visit in visits:
            if not isinstance(visit, dict):
                continue
            raw = str(visit.get("visit_id", ""))
            if raw.startswith("V") and raw[1:].isdigit():
                highest = max(highest, int(raw[1:]))
        return "V{:03d}".format(highest + 1)

    # VM01: Schedule a visit for an accepted placement
    def schedule_visit(
        self,
        visits: List[Dict[str, Any]],
        application: Dict[str, Any],
        visit_date: str,
        visit_type: str,
        current_date: str = "2026-12-01",
    ) -> Tuple[bool, str]:
        """Book a monitoring visit after validating status, date and order."""
        if not isinstance(visits, list) or not isinstance(application, dict):
            return False, "Invalid visits or application record."

        if str(application.get("status", "")).strip().lower() != "accepted":
            return False, "Visits can only be scheduled for accepted applications."

        raw_id = application.get("application_id")
        app_id = raw_id.strip() if isinstance(raw_id, str) else ""
        if not app_id:
            return False, "Application has no application_id."

        if not isinstance(visit_type, str) or visit_type.strip().lower() not in self.VISIT_TYPES:
            return False, "Visit type must be initial, midpoint or final."
        v_type = visit_type.strip().lower()

        if not self._valid_date(visit_date) or not self._valid_date(current_date):
            return False, "Dates must be valid YYYY-MM-DD strings."

        days_ahead = self._days_between(current_date, visit_date)
        if days_ahead < 0:
            return False, "Visit date cannot be in the past."
        if days_ahead > self.MAX_DAYS_AHEAD:
            return False, "Visit date is more than a year ahead."
        if self._is_weekend(visit_date):
            return False, "Visits cannot be booked at the weekend."

        active = [
            v for v in visits
            if isinstance(v, dict)
            and v.get("application_id") == app_id
            and v.get("status") != "cancelled"
        ]
        for visit in active:
            if visit.get("visit_type") == v_type:
                return False, "A {} visit is already booked.".format(v_type)
            if visit.get("visit_date") == visit_date:
                return False, "Another visit is already booked on that date."

        previous = self.PREVIOUS_TYPE.get(v_type)
        if previous is not None:
            earlier = [v for v in active if v.get("visit_type") == previous]
            if not earlier:
                return False, "Book the {} visit first.".format(previous)
            if str(earlier[0].get("visit_date", "")) >= visit_date:
                return False, "The {} visit must be after the {} visit.".format(v_type, previous)

        visit_id = self._next_visit_id(visits)
        visits.append(
            {
                "visit_id": visit_id,
                "application_id": app_id,
                "student_id": application.get("student_id"),
                "placement_id": application.get("placement_id"),
                "visit_date": visit_date,
                "visit_type": v_type,
                "status": "scheduled",
                "notes": "",
                "reschedule_count": 0,
                "tutor_feedback": None,
                "employer_feedback": None,
                "at_risk": False,
            }
        )
        return True, "Visit {} scheduled.".format(visit_id)

    # VM02: Record the outcome of a visit
    def record_visit_outcome(
        self,
        visits: List[Dict[str, Any]],
        visit_id: str,
        outcome: str,
        notes: str = "",
        current_date: str = "2026-12-01",
    ) -> Tuple[bool, str]:
        """Mark a scheduled visit as completed or missed."""
        if not isinstance(visits, list):
            return False, "Invalid visits list."

        if not isinstance(outcome, str) or outcome.strip().lower() not in ("completed", "missed"):
            return False, "Outcome must be 'completed' or 'missed'."
        result = outcome.strip().lower()

        visit = self._find(visits, visit_id)
        if visit is None:
            return False, "Visit not found."

        if visit.get("status") != "scheduled":
            return False, "Only scheduled visits can be updated."

        if not self._valid_date(visit.get("visit_date")) or not self._valid_date(current_date):
            return False, "Dates must be valid YYYY-MM-DD strings."

        if self._days_between(current_date, visit["visit_date"]) > 0:
            return False, "Cannot record an outcome before the visit date."

        if not isinstance(notes, str):
            return False, "Notes must be text."
        cleaned = notes.strip()
        if len(cleaned) > self.MAX_NOTES_LENGTH:
            return False, "Notes must be 500 characters or fewer."

        if result == "missed" and not cleaned:
            return False, "A reason is required when a visit is missed."

        visit["status"] = result
        visit["notes"] = cleaned
        visit["outcome_date"] = current_date
        return True, "Visit {} marked {}.".format(visit_id, result)

    # VM03: View and filter visit history
    def get_visit_history(
        self,
        visits: List[Dict[str, Any]],
        student_id: Optional[str] = None,
        status: Optional[str] = None,
        visit_type: Optional[str] = None,
        date_from: Optional[str] = None,
        date_to: Optional[str] = None,
        newest_first: bool = False,
    ) -> List[Dict[str, Any]]:
        """Return visits matching every filter given, sorted by date."""
        if not isinstance(visits, list):
            return []
        if status is not None and status not in self.VISIT_STATUSES:
            return []
        if visit_type is not None and visit_type not in self.VISIT_TYPES:
            return []
        if date_from is not None and not self._valid_date(date_from):
            return []
        if date_to is not None and not self._valid_date(date_to):
            return []
        if date_from is not None and date_to is not None and date_from > date_to:
            return []

        result: List[Dict[str, Any]] = []
        for visit in visits:
            if not isinstance(visit, dict):
                continue
            if student_id is not None and visit.get("student_id") != student_id:
                continue
            if status is not None and visit.get("status") != status:
                continue
            if visit_type is not None and visit.get("visit_type") != visit_type:
                continue
            day = str(visit.get("visit_date", ""))
            if date_from is not None and day < date_from:
                continue
            if date_to is not None and day > date_to:
                continue
            result.append(visit)

        result.sort(
            key=lambda v: (str(v.get("visit_date", "")), str(v.get("visit_id", ""))),
            reverse=bool(newest_first),
        )
        return result

    # VM04: Record tutor or employer feedback on a completed visit
    def record_feedback(
        self,
        visits: List[Dict[str, Any]],
        visit_id: str,
        role: str,
        rating: int,
        comment: str = "",
    ) -> Tuple[bool, str]:
        """Save a 1-5 rating and comment from the tutor or employer."""
        if not isinstance(visits, list):
            return False, "Invalid visits list."

        if not isinstance(role, str) or role.strip().lower() not in ("tutor", "employer"):
            return False, "Role must be 'tutor' or 'employer'."
        who = role.strip().lower()

        if isinstance(rating, bool) or not isinstance(rating, int):
            return False, "Rating must be a whole number."
        if rating < 1 or rating > 5:
            return False, "Rating must be between 1 and 5."

        if not isinstance(comment, str):
            return False, "Comment must be text."
        cleaned = comment.strip()
        if len(cleaned) > self.MAX_NOTES_LENGTH:
            return False, "Comment must be 500 characters or fewer."
        if rating <= 2 and not cleaned:
            return False, "A comment is required for ratings of 2 or below."

        visit = self._find(visits, visit_id)
        if visit is None:
            return False, "Visit not found."
        if visit.get("status") != "completed":
            return False, "Feedback can only be given on completed visits."

        key = "{}_feedback".format(who)
        if visit.get(key):
            return False, "{} feedback has already been recorded.".format(who.capitalize())

        visit[key] = {"rating": rating, "comment": cleaned}

        tutor = visit.get("tutor_feedback")
        employer = visit.get("employer_feedback")
        if isinstance(tutor, dict) and isinstance(employer, dict):
            visit["average_rating"] = round((tutor["rating"] + employer["rating"]) / 2.0, 2)
            return True, "Feedback saved; both reviews now recorded."
        return True, "{} feedback saved.".format(who.capitalize())

    # VM05: Reschedule or cancel a scheduled visit
    def update_visit_schedule(
        self,
        visits: List[Dict[str, Any]],
        visit_id: str,
        action: str,
        new_date: Optional[str] = None,
        reason: str = "",
        current_date: str = "2026-12-01",
    ) -> Tuple[bool, str]:
        """Move a visit to a new date or cancel it, enforcing the rules."""
        if not isinstance(visits, list):
            return False, "Invalid visits list."

        if not isinstance(action, str) or action.strip().lower() not in ("reschedule", "cancel"):
            return False, "Action must be 'reschedule' or 'cancel'."
        act = action.strip().lower()

        visit = self._find(visits, visit_id)
        if visit is None:
            return False, "Visit not found."
        if visit.get("status") != "scheduled":
            return False, "Only scheduled visits can be changed."

        if not isinstance(reason, str):
            return False, "Reason must be text."
        cleaned = reason.strip()

        if act == "cancel":
            if not cleaned:
                return False, "A reason is required to cancel a visit."
            visit["status"] = "cancelled"
            visit["cancel_reason"] = cleaned
            return True, "Visit {} cancelled.".format(visit_id)

        if not self._valid_date(new_date) or not self._valid_date(current_date):
            return False, "Dates must be valid YYYY-MM-DD strings."
        if not self._valid_date(visit.get("visit_date")):
            return False, "Stored visit date is invalid."

        if self._days_between(current_date, visit["visit_date"]) < self.MIN_NOTICE_DAYS:
            return False, "Visits need at least 2 days' notice to reschedule."
        if int(visit.get("reschedule_count", 0) or 0) >= self.MAX_RESCHEDULES:
            return False, "This visit has already been rescheduled twice."
        if self._days_between(current_date, new_date) <= 0:
            return False, "The new date must be in the future."
        if new_date == visit["visit_date"]:
            return False, "The new date is the same as the current date."
        if self._is_weekend(new_date):
            return False, "Visits cannot be booked at the weekend."

        for other in visits:
            if (
                isinstance(other, dict)
                and other is not visit
                and other.get("application_id") == visit.get("application_id")
                and other.get("status") != "cancelled"
                and other.get("visit_date") == new_date
            ):
                return False, "Another visit is already booked on that date."

        visit["visit_date"] = new_date
        visit["reschedule_count"] = int(visit.get("reschedule_count", 0) or 0) + 1
        if cleaned:
            visit["reschedule_reason"] = cleaned
        return True, "Visit {} moved to {}.".format(visit_id, new_date)

    # VM06: Flag students who are at risk on their placement
    def flag_at_risk_students(
        self,
        visits: List[Dict[str, Any]],
        current_date: str = "2026-12-01",
        rating_threshold: float = 2.5,
        inactivity_days: int = 60,
    ) -> List[Dict[str, Any]]:
        """Return at-risk students with reasons and a risk level."""
        if not isinstance(visits, list) or not self._valid_date(current_date):
            return []
        if isinstance(rating_threshold, bool) or not isinstance(rating_threshold, (int, float)):
            return []
        if rating_threshold < 1 or rating_threshold > 5:
            return []
        if isinstance(inactivity_days, bool) or not isinstance(inactivity_days, int) or inactivity_days <= 0:
            return []

        by_student: Dict[str, List[Dict[str, Any]]] = {}
        for visit in visits:
            if not isinstance(visit, dict) or not visit.get("student_id"):
                continue
            by_student.setdefault(str(visit["student_id"]), []).append(visit)

        flagged: List[Dict[str, Any]] = []
        for s_id, records in by_student.items():
            missed = 0
            cancelled = 0
            overdue = 0
            ratings: List[int] = []
            last_completed = ""
            for visit in records:
                status = visit.get("status")
                day = str(visit.get("visit_date", ""))
                if status == "missed":
                    missed += 1
                elif status == "cancelled":
                    cancelled += 1
                elif status == "completed":
                    if day > last_completed:
                        last_completed = day
                elif status == "scheduled" and self._valid_date(day) and day < current_date:
                    overdue += 1
                for key in ("tutor_feedback", "employer_feedback"):
                    feedback = visit.get(key)
                    if isinstance(feedback, dict) and isinstance(feedback.get("rating"), int):
                        ratings.append(feedback["rating"])

            reasons: List[str] = []
            if missed >= 1:
                reasons.append("Missed {} visit(s).".format(missed))
            if cancelled >= 2:
                reasons.append("Cancelled {} visits.".format(cancelled))
            if overdue >= 1:
                reasons.append("{} overdue visit(s) with no outcome.".format(overdue))
            if ratings and sum(ratings) / len(ratings) < rating_threshold:
                reasons.append("Average rating below {}.".format(rating_threshold))
            if self._valid_date(last_completed) and self._days_between(last_completed, current_date) > inactivity_days:
                reasons.append("No completed visit in over {} days.".format(inactivity_days))

            for visit in records:
                visit["at_risk"] = bool(reasons)
            if not reasons:
                continue

            if len(reasons) >= 3:
                level = "high"
            elif len(reasons) == 2:
                level = "medium"
            else:
                level = "low"
            flagged.append({"student_id": s_id, "risk_level": level, "reasons": reasons})

        rank = {"high": 0, "medium": 1, "low": 2}
        flagged.sort(key=lambda item: (rank[item["risk_level"]], item["student_id"]))
        return flagged

    # VM07: Record a weighted assessment component for a placement
    def record_assessment_component(
        self,
        assessments: List[Dict[str, Any]],
        visits: List[Dict[str, Any]],
        application: Dict[str, Any],
        component: str,
        score: float,
        weight: int,
    ) -> Tuple[bool, str]:
        """Add or update one assessment component, keeping weights <= 100."""
        if not isinstance(assessments, list) or not isinstance(visits, list):
            return False, "Invalid assessments or visits list."
        if not isinstance(application, dict):
            return False, "Invalid application record."
        if str(application.get("status", "")).strip().lower() != "accepted":
            return False, "Only accepted placements can be assessed."
        raw_id = application.get("application_id")
        app_id = raw_id.strip() if isinstance(raw_id, str) else ""
        if not app_id:
            return False, "Application has no application_id."

        if not isinstance(component, str) or component.strip().lower() not in self.COMPONENTS:
            return False, "Component must be report, presentation, logbook or employer_review."
        name = component.strip().lower()

        if isinstance(score, bool) or not isinstance(score, (int, float)):
            return False, "Score must be a number."
        if score < 0 or score > 100:
            return False, "Score must be between 0 and 100."
        if isinstance(weight, bool) or not isinstance(weight, int):
            return False, "Weight must be a whole number."
        if weight < 1 or weight > 100:
            return False, "Weight must be between 1 and 100."

        completed = [
            v for v in visits
            if isinstance(v, dict)
            and v.get("application_id") == app_id
            and v.get("status") == "completed"
        ]
        if not completed:
            return False, "At least one completed visit is needed before assessment."

        record = None
        for item in assessments:
            if isinstance(item, dict) and item.get("application_id") == app_id:
                record = item
                break
        if record is None:
            record = {
                "application_id": app_id,
                "student_id": application.get("student_id"),
                "components": {},
                "final_mark": None,
                "grade": None,
            }
            assessments.append(record)
        elif record.get("final_mark") is not None:
            return False, "Assessment is finalised and cannot be changed."

        components = record.setdefault("components", {})
        other_weight = sum(
            int(part.get("weight", 0))
            for key, part in components.items()
            if key != name and isinstance(part, dict)
        )
        if other_weight + weight > 100:
            return False, "Total weight would exceed 100 (currently {}).".format(other_weight)

        updated = name in components
        components[name] = {"score": round(float(score), 2), "weight": weight}
        verb = "updated" if updated else "recorded"
        return True, "Component {} {}; total weight {}.".format(name, verb, other_weight + weight)

    # VM08: Calculate the final weighted mark and grade
    def calculate_final_mark(
        self,
        assessments: List[Dict[str, Any]],
        visits: List[Dict[str, Any]],
        application_id: str,
    ) -> Tuple[bool, str]:
        """Combine components, apply penalties and caps, and award a grade."""
        if not isinstance(assessments, list) or not isinstance(visits, list):
            return False, "Invalid assessments or visits list."
        if not isinstance(application_id, str) or not application_id.strip():
            return False, "Invalid application_id."

        record = None
        for item in assessments:
            if isinstance(item, dict) and item.get("application_id") == application_id:
                record = item
                break
        if record is None:
            return False, "No assessment found for this application."
        if record.get("final_mark") is not None:
            return False, "Final mark has already been calculated."

        components = record.get("components")
        if not isinstance(components, dict) or not components:
            return False, "No assessment components recorded."

        total_weight = 0
        weighted = 0.0
        failed_component = False
        for part in components.values():
            if not isinstance(part, dict):
                return False, "Corrupt assessment component."
            total_weight += int(part.get("weight", 0))
            weighted += float(part.get("score", 0)) * int(part.get("weight", 0))
            if float(part.get("score", 0)) < self.COMPONENT_FAIL_MARK:
                failed_component = True
        if total_weight != 100:
            return False, "Component weights must total 100 (currently {}).".format(total_weight)

        mark = weighted / 100.0

        missed = 0
        moderation = False
        for visit in visits:
            if not isinstance(visit, dict) or visit.get("application_id") != application_id:
                continue
            if visit.get("status") == "missed":
                missed += 1
            if visit.get("at_risk") is True:
                moderation = True
        penalty = min(missed * self.MISSED_VISIT_PENALTY, self.MAX_PENALTY)
        mark -= penalty

        if failed_component and mark > 39:
            mark = 39.0
        mark = round(max(0.0, min(mark, 100.0)), 2)

        grade = "Fail"
        for boundary, label in self.GRADE_BOUNDARIES:
            if mark >= boundary:
                grade = label
                break

        record["final_mark"] = mark
        record["grade"] = grade
        record["penalty"] = penalty
        record["moderation_required"] = moderation
        note = " Moderation required." if moderation else ""
        return True, "Final mark {} ({}).{}".format(mark, grade, note)

    # VM09: Generate a monitoring report for coordinators
    def generate_monitoring_report(
        self,
        visits: List[Dict[str, Any]],
        assessments: List[Dict[str, Any]],
        current_date: str = "2026-12-01",
        student_id: Optional[str] = None,
        at_risk_only: bool = False,
    ) -> Dict[str, Any]:
        """Summarise visits, risk and marks across the cohort or one student."""
        report: Dict[str, Any] = {
            "total_visits": 0,
            "status_counts": {s: 0 for s in self.VISIT_STATUSES},
            "completion_rate": 0.0,
            "upcoming_visits": [],
            "students": [],
            "grade_distribution": {},
            "average_final_mark": None,
        }
        if not isinstance(visits, list) or not isinstance(assessments, list):
            return report
        if not self._valid_date(current_date):
            return report
        if student_id is not None and (not isinstance(student_id, str) or not student_id.strip()):
            return report

        marks: Dict[str, Dict[str, Any]] = {}
        for item in assessments:
            if isinstance(item, dict) and item.get("student_id"):
                marks[str(item["student_id"])] = item

        rows: Dict[str, Dict[str, Any]] = {}
        for visit in visits:
            if not isinstance(visit, dict) or not visit.get("student_id"):
                continue
            s_id = str(visit["student_id"])
            if student_id is not None and s_id != student_id:
                continue
            status = visit.get("status")
            report["total_visits"] += 1
            if status in report["status_counts"]:
                report["status_counts"][status] += 1
            row = rows.setdefault(s_id, {"student_id": s_id, "visits": 0, "completed": 0,
                                         "missed": 0, "at_risk": False})
            row["visits"] += 1
            if status == "completed":
                row["completed"] += 1
            elif status == "missed":
                row["missed"] += 1
            elif status == "scheduled" and self._valid_date(visit.get("visit_date")):
                gap = self._days_between(current_date, visit["visit_date"])
                if 0 <= gap <= self.UPCOMING_WINDOW_DAYS:
                    report["upcoming_visits"].append(visit.get("visit_id"))
            if visit.get("at_risk") is True:
                row["at_risk"] = True

        finals: List[float] = []
        for s_id in sorted(rows):
            row = rows[s_id]
            if at_risk_only and not row["at_risk"]:
                continue
            record = marks.get(s_id)
            row["final_mark"] = record.get("final_mark") if record else None
            row["grade"] = record.get("grade") if record else None
            if isinstance(row["final_mark"], (int, float)):
                finals.append(float(row["final_mark"]))
                grade = str(row["grade"])
                report["grade_distribution"][grade] = report["grade_distribution"].get(grade, 0) + 1
            report["students"].append(row)

        done = report["status_counts"]["completed"]
        attempted = done + report["status_counts"]["missed"]
        if attempted > 0:
            report["completion_rate"] = round(done / attempted * 100.0, 2)
        if finals:
            report["average_final_mark"] = round(sum(finals) / len(finals), 2)
        report["upcoming_visits"].sort()
        return report
