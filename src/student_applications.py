
import json
from pathlib import Path
from datetime import date


# ==========================================
# PLACEMENTS MANAGEMENT SYSTEM
# Module: Student Profiles & Applications
# Developer: Dee
# ==========================================


# JSON FILE PATHS

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

STUDENTS_FILE = DATA_DIR / "students.json"
APPLICATIONS_FILE = DATA_DIR / "applications.json"
PLACEMENTS_FILE = DATA_DIR / "placements.json"


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def load_data(file_path):
    """Load records from a JSON file."""

    if not file_path.exists():
        return []

    with file_path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    if not isinstance(data, list):
        raise ValueError("JSON file must contain a list.")

    return data


def save_data(file_path, data):
    """Save records to a JSON file."""

    DATA_DIR.mkdir(parents=True, exist_ok=True)

    with file_path.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=4)


def validate_student(student):
    """Check that student information is valid."""

    required_fields = [
        "name",
        "degree",
        "year",
        "gpa",
        "skills",
        "preferred_locations",
        "min_salary",
        "placed"
    ]

    for field in required_fields:
        if field not in student:
            raise ValueError(f"Missing student information: {field}")

    if not isinstance(student["name"], str) or not student["name"].strip():
        raise ValueError("Student name must not be empty.")

    if not isinstance(student["degree"], str) or not student["degree"].strip():
        raise ValueError("Degree must not be empty.")

    if type(student["year"]) is not int or student["year"] < 1:
        raise ValueError("Year must be a positive integer.")

    if (
        isinstance(student["gpa"], bool)
        or not isinstance(student["gpa"], (int, float))
    ):
        raise ValueError("GPA must be a number.")

    for field in ["skills", "preferred_locations"]:
        if (
            not isinstance(student[field], list)
            or not all(isinstance(item, str) and item.strip()
                       for item in student[field])
        ):
            raise ValueError(f"{field} must be a list of non-empty strings.")

    if type(student["min_salary"]) is not int or student["min_salary"] < 0:
        raise ValueError("Minimum salary must be a non-negative integer.")

    if type(student["placed"]) is not bool:
        raise ValueError("Placed must be True or False.")


def generate_student_id(students):
    """Generate the next student ID."""

    existing_numbers = []

    for student in students:
        student_id = student.get("student_id", "")

        if student_id.startswith("S") and student_id[1:].isdigit():
            existing_numbers.append(int(student_id[1:]))

    next_number = max(existing_numbers, default=0) + 1

    return f"S{next_number:03d}"


# ==========================================
# SPRINT 1: STUDENT PROFILES AND PREFERENCES
# ==========================================


# USER STORY 1: CREATE STUDENT PROFILES

def create_student(student_details):
    """Register a new student."""

    students = load_data(STUDENTS_FILE)

    validate_student(student_details)

    new_student = {
        "student_id": generate_student_id(students),
        "name": student_details["name"].strip(),
        "degree": student_details["degree"].strip(),
        "year": student_details["year"],
        "gpa": student_details["gpa"],
        "skills": student_details["skills"],
        "preferred_locations": student_details["preferred_locations"],
        "min_salary": student_details["min_salary"],
        "placed": student_details["placed"]
    }

    students.append(new_student)

    save_data(STUDENTS_FILE, students)

    return new_student


# USER STORY 2: UPDATE STUDENT PROFILES

def update_student(student_id, updated_details):
    """Update an existing student's information."""

    students = load_data(STUDENTS_FILE)

    allowed_fields = [
        "name",
        "degree",
        "year",
        "gpa",
        "skills",
        "preferred_locations",
        "min_salary",
        "placed"
    ]

    student = next(
        (s for s in students if s["student_id"] == student_id),
        None
    )

    if student is None:
        raise ValueError("Student not found.")

    for field in updated_details:
        if field not in allowed_fields:
            raise ValueError(f"Cannot update field: {field}")

    updated_student = student.copy()
    updated_student.update(updated_details)

    validate_student(updated_student)

    student.update(updated_details)

    save_data(STUDENTS_FILE, students)

    return student


# USER STORY 3: SEARCH STUDENT RECORDS

def search_students(query):
    """Search for students by ID, name, degree, skill or location."""

    students = load_data(STUDENTS_FILE)

    query = str(query).strip().lower()

    if not query:
        return students

    results = []

    for student in students:

        searchable_information = [
            student["student_id"],
            student["name"],
            student["degree"],
            *student["skills"],
            *student["preferred_locations"]
        ]

        if any(
            query in str(item).lower()
            for item in searchable_information
        ):
            results.append(student)

    return results


# ==========================================

# ==========================================
# SPRINT 2: STUDENT PLACEMENT APPLICATIONS
# ==========================================

# USER STORY 4: BROWSE AVAILABLE PLACEMENTS

def browse_placements():
    """Display all available placement opportunities."""

    placements = load_data(PLACEMENTS_FILE)

    available_placements = [
        placement for placement in placements
        if placement.get("available") is True
    ]

    return available_placements


# USER STORY 5: SUBMIT PLACEMENT APPLICATION

def submit_application(student_id, placement_id):
    """Allow a student to apply for an available placement."""

    students = load_data(STUDENTS_FILE)
    placements = load_data(PLACEMENTS_FILE)
    applications = load_data(APPLICATIONS_FILE)

    student = next(
        (s for s in students if s.get("student_id") == student_id),
        None
    )

    if student is None:
        raise ValueError("Student not found.")

    placement = next(
        (p for p in placements if p.get("placement_id") == placement_id),
        None
    )

    if placement is None:
        raise ValueError("Placement not found.")

    if placement.get("available") is not True:
        raise ValueError("This placement is no longer available.")

    for application in applications:
        if (
            application.get("student_id") == student_id
            and application.get("placement_id") == placement_id
            and application.get("status") != "Withdrawn"
        ):
            raise ValueError("You have already applied for this placement.")

    new_application = {
        "application_id": f"A{len(applications) + 1:03d}",
        "student_id": student_id,
        "placement_id": placement_id,
        "application_date": date.today().isoformat(),
        "status": "Pending"
    }

    applications.append(new_application)

    save_data(APPLICATIONS_FILE, applications)

    return new_application


# USER STORY 6: WITHDRAW PLACEMENT APPLICATION

def withdraw_application(application_id, student_id):
    """Allow a student to withdraw their pending application."""

    applications = load_data(APPLICATIONS_FILE)

    application = next(
        (
            a for a in applications
            if a.get("application_id") == application_id
            and a.get("student_id") == student_id
        ),
        None
    )

    if application is None:
        raise ValueError("Application not found.")

    if application.get("status") != "Pending":
        raise ValueError("Only pending applications can be withdrawn.")

    application["status"] = "Withdrawn"

    save_data(APPLICATIONS_FILE, applications)

    return application



# ==========================================
# SPRINT 3: APPLICATION TRACKING AND REPORTING
# ==========================================


# ==========================================
# SPRINT 3: APPLICATION TRACKING AND REPORTING
# ==========================================

# USER STORY 7: TRACK STUDENT APPLICATIONS

def track_applications(student_id):
    """Display all applications belonging to a student."""

    applications = load_data(APPLICATIONS_FILE)

    student_applications = [
        application for application in applications
        if application.get("student_id") == student_id
    ]

    return student_applications


# USER STORY 8: FILTER APPLICATIONS

def filter_applications(student_id=None, status=None):
    """Filter applications by student ID and application status."""

    applications = load_data(APPLICATIONS_FILE)

    filtered_applications = applications

    if student_id is not None:
        filtered_applications = [
            application for application in filtered_applications
            if application.get("student_id") == student_id
        ]

    if status is not None:
        valid_statuses = ["Pending", "Accepted", "Rejected", "Withdrawn"]

        if status not in valid_statuses:
            raise ValueError("Invalid application status.")

        filtered_applications = [
            application for application in filtered_applications
            if application.get("status") == status
        ]

    return filtered_applications


# USER STORY 9: GENERATE APPLICATION STATISTICS

def generate_statistics():
    """Generate a summary of all application statuses."""

    applications = load_data(APPLICATIONS_FILE)

    statistics = {
        "total_applications": len(applications),
        "pending": 0,
        "accepted": 0,
        "rejected": 0,
        "withdrawn": 0
    }

    for application in applications:
        status = application.get("status", "").lower()

        if status == "pending":
            statistics["pending"] += 1

        elif status == "accepted":
            statistics["accepted"] += 1

        elif status == "rejected":
            statistics["rejected"] += 1

        elif status == "withdrawn":
            statistics["withdrawn"] += 1

    return statistics
