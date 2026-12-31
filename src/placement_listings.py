
import json
import os
import re


DATA_FILE = os.path.join(
    os.path.dirname(__file__),
    "..",
    "data",
    "placements.json"
)

EMPLOYERS_FILE = os.path.join(
    os.path.dirname(__file__),
    "..",
    "data",
    "employers.json"
)


def load_placements():
    """Load placement records from the JSON file."""
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as file:
            placements = json.load(file)

        if not isinstance(placements, list):
            raise ValueError("Placement data must be a list.")

        return placements

    except FileNotFoundError:
        return []

    except json.JSONDecodeError:
        raise ValueError("The placements file contains invalid JSON.")


def save_placements(placements):
    """Save placement records to the JSON file."""
    if not isinstance(placements, list):
        raise ValueError("Placements must be provided as a list.")

    with open(DATA_FILE, "w", encoding="utf-8") as file:
        json.dump(placements, file, indent=4)


def register_employer(name, contact_name, email, phone):
    """Register a new employer."""

    if not isinstance(name, str) or not name.strip():
        raise ValueError("Organisation name is required.")

    if not isinstance(contact_name, str) or not contact_name.strip():
        raise ValueError("Contact name is required.")

    if not isinstance(email, str) or not email.strip():
        raise ValueError("Email address is required.")

    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        raise ValueError("Please enter a valid email address.")

    if not isinstance(phone, str) or not phone.strip():
        raise ValueError("Phone number is required.")

    try:
        with open(EMPLOYERS_FILE, "r", encoding="utf-8") as file:
            employers = json.load(file)

    except FileNotFoundError:
        employers = []

    except json.JSONDecodeError:
        raise ValueError("Employer file contains invalid JSON.")

    if not isinstance(employers, list):
        raise ValueError("Employer data must be a list.")

    for existing_employer in employers:
        if not isinstance(existing_employer, dict):
            raise ValueError("Invalid employer record found.")

        existing_email = existing_employer.get("email", "")

        if not isinstance(existing_email, str):
            raise ValueError("Invalid employer email record.")

        if existing_email.lower() == email.strip().lower():
            raise ValueError("An employer with this email already exists.")

    employer = {
        "employer_id": len(employers) + 1,
        "organisation_name": name.strip(),
        "contact_name": contact_name.strip(),
        "email": email.strip().lower(),
        "phone": phone.strip()
    }

    employers.append(employer)

    with open(EMPLOYERS_FILE, "w", encoding="utf-8") as file:
        json.dump(employers, file, indent=4)

    return employer

if __name__ == "__main__":
    try:
        employer = register_employer(
            "Zara Test Company",
            "Zara Nwajwi",
            "zara@testcompany.com",
            "07122646789"
        )

        print("Registration successful:", employer)

    except ValueError as error:
        print("Registration failed:", error)