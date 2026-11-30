"""Matching, shortlisting, and approval engine for Placements Management."""

from typing import Any, Dict, List, Optional, Tuple


class MatchingApprovalEngine:
    """Handles eligibility, scoring, shortlisting, approvals, and offers."""

    VALID_STATUSES = {
        "submitted",
        "shortlisted",
        "approved",
        "offer_sent",
        "accepted",
        "rejected",
        "waitlisted",
        "withdrawn",
    }

    # MS01: Verify student eligibility for a placement
    def check_student_eligibility(
        self,
        student: Dict[str, Any],
        placement: Dict[str, Any],
        current_date: str = "2026-12-01",
    ) -> Tuple[bool, List[str]]:
        """Check whether a student satisfies all placement constraints."""
        reasons: List[str] = []
        if not isinstance(student, dict) or not isinstance(placement, dict):
            return False, ["Invalid student or placement record."]

        if student.get("placed") is True:
            reasons.append("Student is already placed.")

        year = student.get("year")
        if not isinstance(year, int) or year < 2 or year > 4:
            reasons.append("Student must be in Year 2, 3, or 4.")

        gpa = student.get("gpa")
        min_gpa = placement.get("min_gpa", 0.0)
        if not isinstance(gpa, (int, float)) or gpa < 0.0 or gpa > 4.0:
            reasons.append("Invalid student GPA.")
        elif isinstance(min_gpa, (int, float)) and gpa < min_gpa:
            reasons.append("Student GPA below placement minimum.")

        if str(placement.get("status", "")).strip().lower() != "open":
            reasons.append("Placement is not open.")

        slots = placement.get("slots", 0)
        filled = placement.get("filled_slots", 0)
        if not isinstance(slots, int) or slots <= 0:
            reasons.append("Placement has invalid slot capacity.")
        elif isinstance(filled, int) and filled >= slots:
            reasons.append("Placement has no remaining slots.")

        deadline = placement.get("deadline")
        if isinstance(deadline, str) and isinstance(current_date, str):
            if deadline.strip() and current_date.strip() > deadline.strip():
                reasons.append("Application deadline has passed.")

        req_skills = placement.get("required_skills", [])
        stu_skills = student.get("skills", [])
        if isinstance(req_skills, list) and req_skills:
            stu_set = {
                str(s).strip().lower()
                for s in (stu_skills if isinstance(stu_skills, list) else [])
                if isinstance(s, str) and s.strip()
            }
            req_set = {
                str(s).strip().lower()
                for s in req_skills
                if isinstance(s, str) and s.strip()
            }
            if req_set and not (stu_set & req_set):
                reasons.append("Student matches none of the required skills.")

        return len(reasons) == 0, reasons

    # MS02: Score student-placement compatibility
    def score_placement_match(
        self,
        student: Dict[str, Any],
        placement: Dict[str, Any],
    ) -> float:
        """Compute a 0-100 compatibility score between student and placement."""
        if not isinstance(student, dict) or not isinstance(placement, dict):
            return 0.0

        score = 0.0

        # Skills match (up to 50 points)
        req_skills = placement.get("required_skills", [])
        stu_skills = student.get("skills", [])
        if isinstance(req_skills, list) and isinstance(stu_skills, list):
            req_set = {
                s.strip().lower()
                for s in req_skills
                if isinstance(s, str) and s.strip()
            }
            stu_set = {
                s.strip().lower()
                for s in stu_skills
                if isinstance(s, str) and s.strip()
            }
            if req_set:
                ratio = len(req_set & stu_set) / len(req_set)
                score += ratio * 50.0
                if ratio == 1.0:
                    score += 5.0
            else:
                score += 25.0

        # GPA margin (up to 20 points)
        gpa = student.get("gpa")
        min_gpa = placement.get("min_gpa", 0.0)
        if isinstance(gpa, (int, float)) and isinstance(min_gpa, (int, float)):
            margin = gpa - min_gpa
            if margin >= 0.8:
                score += 20.0
            elif margin >= 0.4:
                score += 14.0
            elif margin >= 0.0:
                score += 8.0
            else:
                score -= 10.0

        # Location preference (up to 15 points)
        location = str(placement.get("location", "")).strip().lower()
        pref_locs = student.get("preferred_locations", [])
        if isinstance(pref_locs, list) and pref_locs:
            pref_set = {
                loc.strip().lower()
                for loc in pref_locs
                if isinstance(loc, str) and loc.strip()
            }
            if location in pref_set:
                score += 15.0
            elif location == "remote":
                score += 10.0
        elif location == "remote":
            score += 8.0

        # Salary alignment (up to 10 points)
        salary = placement.get("salary")
        min_salary = student.get("min_salary", 0)
        if isinstance(salary, (int, float)) and isinstance(
            min_salary, (int, float)
        ):
            if min_salary <= 0 or salary >= min_salary * 1.15:
                score += 10.0
            elif salary >= min_salary:
                score += 6.0
            elif salary >= min_salary * 0.85:
                score += 2.0
            else:
                score -= 5.0

        return round(max(0.0, min(score, 100.0)), 2)

    # MS03: Recommend top-N eligible placements for a student
    def recommend_placements_for_student(
        self,
        student: Dict[str, Any],
        placements: List[Dict[str, Any]],
        current_date: str = "2026-12-01",
        top_n: int = 5,
        min_score: float = 0.0,
    ) -> List[Dict[str, Any]]:
        """Return ranked eligible placements for a student."""
        if (
            not isinstance(student, dict)
            or not isinstance(placements, list)
            or not isinstance(top_n, int)
            or top_n <= 0
        ):
            return []

        if not isinstance(min_score, (int, float)) or min_score < 0:
            min_score = 0.0

        ranked: List[Dict[str, Any]] = []
        for placement in placements:
            if not isinstance(placement, dict):
                continue
            is_ok, reasons = self.check_student_eligibility(
                student, placement, current_date
            )
            if not is_ok:
                continue

            match_score = self.score_placement_match(student, placement)
            if match_score < min_score:
                continue

            remaining = placement.get("slots", 0) - placement.get(
                "filled_slots", 0
            )
            ranked.append(
                {
                    "placement_id": placement.get("placement_id", ""),
                    "company": placement.get("company", ""),
                    "role": placement.get("role", ""),
                    "score": match_score,
                    "salary": placement.get("salary", 0),
                    "remaining_slots": remaining,
                    "placement": placement,
                    "eligibility_notes": reasons,
                }
            )

        ranked.sort(
            key=lambda item: (
                -item["score"],
                -item["salary"],
                -item["remaining_slots"],
                str(item["placement_id"]).lower(),
            )
        )
        return ranked[:top_n]

    # MS04: Shortlist applicants for a placement
    def shortlist_candidates(
        self,
        placement: Dict[str, Any],
        students: List[Dict[str, Any]],
        applications: List[Dict[str, Any]],
        max_shortlist: int = 5,
        min_score: float = 50.0,
        current_date: str = "2026-12-01",
    ) -> List[Dict[str, Any]]:
        """Score and shortlist eligible applicants for a specific placement."""
        if (
            not isinstance(placement, dict)
            or not isinstance(students, list)
            or not isinstance(applications, list)
            or not isinstance(max_shortlist, int)
            or max_shortlist <= 0
        ):
            return []

        p_id = str(placement.get("placement_id", "")).strip()
        if not p_id:
            return []

        student_map = {
            str(s.get("student_id", "")).strip(): s
            for s in students
            if isinstance(s, dict) and s.get("student_id")
        }

        shortlisted: List[Dict[str, Any]] = []
        for app in applications:
            if not isinstance(app, dict):
                continue
            if str(app.get("placement_id", "")).strip() != p_id:
                continue
            if str(app.get("status", "")).strip().lower() not in (
                "submitted",
                "shortlisted",
            ):
                continue

            s_id = str(app.get("student_id", "")).strip()
            student = student_map.get(s_id)
            if student is None:
                continue

            eligible, _ = self.check_student_eligibility(
                student, placement, current_date
            )
            if not eligible:
                continue

            score = self.score_placement_match(student, placement)
            if score < min_score:
                continue

            shortlisted.append(
                {
                    "application_id": app.get("application_id", ""),
                    "student_id": s_id,
                    "score": score,
                    "gpa": student.get("gpa", 0.0),
                    "submitted_date": str(app.get("submitted_date", "9999-12-31")),
                }
            )

        shortlisted.sort(
            key=lambda c: (
                -c["score"],
                -c["gpa"],
                c["submitted_date"],
                str(c["student_id"]).lower(),
            )
        )

        selected = shortlisted[:max_shortlist]
        selected_ids = {item["application_id"] for item in selected}
        for app in applications:
            if isinstance(app, dict) and app.get("application_id") in selected_ids:
                app["status"] = "shortlisted"

        return selected

    # MS05: Process tutor or employer approval decision
    def process_approval_decision(
        self,
        application: Dict[str, Any],
        reviewer_role: str,
        approved: bool,
        reason: str = "",
    ) -> Tuple[bool, str]:
        """Apply tutor/employer approval rules and update application status."""
        if not isinstance(application, dict) or not isinstance(approved, bool):
            return False, "Invalid application or decision."

        if not isinstance(reviewer_role, str):
            return False, "Invalid reviewer role."

        role = reviewer_role.strip().lower()
        if role not in ("tutor", "employer"):
            return False, "Reviewer role must be 'tutor' or 'employer'."

        status = str(application.get("status", "")).strip().lower()
        if status in ("accepted", "rejected", "withdrawn"):
            return False, f"Cannot review application in '{status}' state."

        if status not in ("submitted", "shortlisted", "approved"):
            return False, f"Unsupported status '{status}' for approval."

        if not approved:
            if not isinstance(reason, str) or not reason.strip():
                return False, "Rejection requires a non-empty reason."
            application["status"] = "rejected"
            application["rejection_reason"] = reason.strip()
            if role == "tutor":
                application["tutor_approved"] = False
            else:
                application["employer_approved"] = False
            return True, f"Application rejected by {role}."

        if role == "tutor":
            application["tutor_approved"] = True
        else:
            if not application.get("tutor_approved", False):
                return False, "Tutor approval is required before employer approval."
            application["employer_approved"] = True

        if application.get("tutor_approved") and application.get(
            "employer_approved"
        ):
            application["status"] = "approved"
            return True, "Application fully approved by tutor and employer."

        return True, f"Recorded {role} approval; awaiting other reviewer."

    # MS06: Issue offers up to capacity and waitlist overflow
    def allocate_placement_offers(
        self,
        placement: Dict[str, Any],
        applications: List[Dict[str, Any]],
        students: List[Dict[str, Any]],
    ) -> Dict[str, List[str]]:
        """Send offers to top approved applicants and waitlist the rest."""
        result: Dict[str, List[str]] = {"offers_sent": [], "waitlisted": []}
        if (
            not isinstance(placement, dict)
            or not isinstance(applications, list)
            or not isinstance(students, list)
        ):
            return result

        if str(placement.get("status", "")).strip().lower() != "open":
            return result

        slots = placement.get("slots", 0)
        filled = placement.get("filled_slots", 0)
        if not isinstance(slots, int) or not isinstance(filled, int):
            return result

        available = slots - filled
        if available <= 0:
            return result

        p_id = str(placement.get("placement_id", "")).strip()
        student_map = {
            str(s.get("student_id", "")).strip(): s
            for s in students
            if isinstance(s, dict) and s.get("student_id")
        }

        approved_apps: List[Tuple[float, str, Dict[str, Any]]] = []
        for app in applications:
            if not isinstance(app, dict):
                continue
            if str(app.get("placement_id", "")).strip() != p_id:
                continue
            if str(app.get("status", "")).strip().lower() != "approved":
                continue

            s_id = str(app.get("student_id", "")).strip()
            student = student_map.get(s_id)
            if student is None or student.get("placed") is True:
                continue

            score = self.score_placement_match(student, placement)
            approved_apps.append(
                (score, str(app.get("submitted_date", "9999-12-31")), app)
            )

        approved_apps.sort(
            key=lambda item: (
                -item[0],
                item[1],
                str(item[2].get("application_id", "")).lower(),
            )
        )

        for idx, (_, _, app) in enumerate(approved_apps):
            app_id = str(app.get("application_id", ""))
            if idx < available:
                app["status"] = "offer_sent"
                result["offers_sent"].append(app_id)
            else:
                app["status"] = "waitlisted"
                result["waitlisted"].append(app_id)

        return result

    # MS07: Handle student offer acceptance/decline & resolve conflicts
    def handle_offer_response(
        self,
        application_id: str,
        accept: bool,
        students: List[Dict[str, Any]],
        placements: List[Dict[str, Any]],
        applications: List[Dict[str, Any]],
    ) -> Tuple[bool, str]:
        """Process offer response, update capacity, and withdraw conflicts."""
        if (
            not isinstance(application_id, str)
            or not application_id.strip()
            or not isinstance(accept, bool)
        ):
            return False, "Invalid offer response parameters."

        target_app = None
        for app in applications:
            if isinstance(app, dict) and app.get("application_id") == application_id:
                target_app = app
                break

        if target_app is None:
            return False, "Application not found."

        if str(target_app.get("status", "")).strip().lower() != "offer_sent":
            return False, "Application does not have an active offer."

        s_id = target_app.get("student_id")
        p_id = target_app.get("placement_id")
        student = next(
            (s for s in students if isinstance(s, dict) and s.get("student_id") == s_id),
            None,
        )
        placement = next(
            (p for p in placements if isinstance(p, dict) and p.get("placement_id") == p_id),
            None,
        )

        if student is None or placement is None:
            return False, "Referenced student or placement not found."

        if not accept:
            target_app["status"] = "withdrawn"
            return True, "Offer declined by student."

        if student.get("placed") is True:
            return False, "Student is already placed elsewhere."

        slots = placement.get("slots", 0)
        filled = placement.get("filled_slots", 0)
        if filled >= slots:
            return False, "Placement is already at full capacity."

        target_app["status"] = "accepted"
        student["placed"] = True
        placement["filled_slots"] = filled + 1
        if placement["filled_slots"] >= slots:
            placement["status"] = "closed"

        withdrawn_count = 0
        for other in applications:
            if not isinstance(other, dict):
                continue
            if other.get("application_id") == application_id:
                continue
            if other.get("student_id") == s_id and other.get("status") in (
                "submitted",
                "shortlisted",
                "approved",
                "offer_sent",
                "waitlisted",
            ):
                other["status"] = "withdrawn"
                withdrawn_count += 1

        return True, f"Offer accepted; withdrew {withdrawn_count} other application(s)."

    # MS08: Promote highest-ranked waitlisted student when a slot opens
    def promote_from_waitlist(
        self,
        placement: Dict[str, Any],
        students: List[Dict[str, Any]],
        applications: List[Dict[str, Any]],
    ) -> Optional[str]:
        """Promote the top eligible waitlisted applicant to offer_sent."""
        if (
            not isinstance(placement, dict)
            or not isinstance(students, list)
            or not isinstance(applications, list)
        ):
            return None

        slots = placement.get("slots", 0)
        filled = placement.get("filled_slots", 0)
        if not isinstance(slots, int) or not isinstance(filled, int):
            return None

        if filled >= slots or str(placement.get("status", "")).lower() != "open":
            return None

        p_id = str(placement.get("placement_id", "")).strip()
        student_map = {
            str(s.get("student_id", "")).strip(): s
            for s in students
            if isinstance(s, dict) and s.get("student_id")
        }

        waitlisted: List[Tuple[float, str, Dict[str, Any]]] = []
        for app in applications:
            if not isinstance(app, dict):
                continue
            if str(app.get("placement_id", "")).strip() != p_id:
                continue
            if str(app.get("status", "")).strip().lower() != "waitlisted":
                continue

            s_id = str(app.get("student_id", "")).strip()
            student = student_map.get(s_id)
            if student is None or student.get("placed") is True:
                continue

            score = self.score_placement_match(student, placement)
            waitlisted.append(
                (score, str(app.get("submitted_date", "9999-12-31")), app)
            )

        if not waitlisted:
            return None

        waitlisted.sort(
            key=lambda item: (
                -item[0],
                item[1],
                str(item[2].get("application_id", "")).lower(),
            )
        )
        promoted_app = waitlisted[0][2]
        promoted_app["status"] = "offer_sent"
        return str(promoted_app.get("application_id", ""))

    # MS09: Audit placement matching pipeline for bottlenecks
    def audit_matching_pipeline(
        self,
        students: List[Dict[str, Any]],
        placements: List[Dict[str, Any]],
        applications: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Generate a coordinator health report of placement progress."""
        summary: Dict[str, Any] = {
            "total_students": 0,
            "placed_students": 0,
            "unplaced_students": [],
            "underfilled_placements": [],
            "pending_tutor_approvals": 0,
            "pending_employer_approvals": 0,
            "status_counts": {},
            "placement_rate": 0.0,
        }

        if (
            not isinstance(students, list)
            or not isinstance(placements, list)
            or not isinstance(applications, list)
        ):
            return summary

        for student in students:
            if not isinstance(student, dict) or not student.get("student_id"):
                continue
            summary["total_students"] += 1
            if student.get("placed") is True:
                summary["placed_students"] += 1
            else:
                summary["unplaced_students"].append(student["student_id"])

        for placement in placements:
            if not isinstance(placement, dict) or not placement.get("placement_id"):
                continue
            slots = placement.get("slots", 0)
            filled = placement.get("filled_slots", 0)
            if (
                str(placement.get("status", "")).lower() == "open"
                and isinstance(slots, int)
                and isinstance(filled, int)
                and filled < slots
            ):
                summary["underfilled_placements"].append(
                    placement["placement_id"]
                )

        for app in applications:
            if not isinstance(app, dict):
                continue
            st = str(app.get("status", "unknown")).strip().lower()
            summary["status_counts"][st] = (
                summary["status_counts"].get(st, 0) + 1
            )
            if st in ("submitted", "shortlisted"):
                if not app.get("tutor_approved", False):
                    summary["pending_tutor_approvals"] += 1
                elif not app.get("employer_approved", False):
                    summary["pending_employer_approvals"] += 1

        if summary["total_students"] > 0:
            summary["placement_rate"] = round(
                (summary["placed_students"] / summary["total_students"]) * 100.0,
                2,
            )

        return summary