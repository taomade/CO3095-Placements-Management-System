"""Main CLI entrypoint for the CO3095 Placements Management System."""

import json
from pathlib import Path
from src.matching_engine import MatchingApprovalEngine

DATA_DIR = Path(__file__).parent / "data"


def load_json(name):
    path = DATA_DIR / name
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def main():
    engine = MatchingApprovalEngine()
    students = load_json("students.json")
    placements = load_json("placements.json")
    applications = load_json("applications.json")

    while True:
        print("\n=== Placements Management System ===")
        print("1. View Pipeline Health Audit (MS09)")
        print("2. Recommend Placements for a Student (MS01-MS03)")
        print("3. Exit")
        choice = input("Select option: ").strip()

        if choice == "1":
            report = engine.audit_matching_pipeline(students, placements, applications)
            print(json.dumps(report, indent=2))
        elif choice == "2":
            if not students:
                print("No students found in data/students.json.")
                continue
            student = students[0]
            recs = engine.recommend_placements_for_student(student, placements)
            print(f"Recommendations for {student.get('student_id')}:")
            for r in recs:
                print(f"  - {r['placement_id']} ({r['company']} - {r['role']}): score {r['score']}")
        elif choice == "3":
            break
        else:
            print("Invalid option.")


if __name__ == "__main__":
    main()