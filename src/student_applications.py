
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
# SPRINT 2: STUDENT PLACEMENT APPLICATIONS
# ==========================================

def browse_placements():
    pass


def submit_application():
    pass


def withdraw_application():
    pass


# ==========================================
# SPRINT 3: APPLICATION TRACKING AND REPORTING
# ==========================================

def track_applications():
    pass


def filter_applications():
    pass


def generate_statistics():
    pass
