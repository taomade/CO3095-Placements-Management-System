
import json
from pathlib import Path
from datetime import date



# JSON file paths

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

STUDENTS_FILE = DATA_DIR / "students.json"
APPLICATIONS_FILE = DATA_DIR / "applications.json"
PLACEMENTS_FILE = DATA_DIR / "placements.json"


# ==========================================
# HELPER FUNCTIONS
# ==========================================

def load_data():
    pass


def save_data():
    pass


# ==========================================
# SPRINT 1: STUDENT PROFILES AND PREFERENCES
# ==========================================

# User Story 1: Create student profiles
def create_student():
    pass


# User Story 2: Update student profiles
def update_student():
    pass


# User Story 3: Search student records
def search_students():
    pass


# ==========================================
# SPRINT 2: STUDENT PLACEMENT APPLICATIONS
# ==========================================

# User Story 4: Browse available placements
def browse_placements():
    pass


# User Story 5: Submit placement applications
def submit_application():
    pass


# User Story 6: Withdraw applications
def withdraw_application():
    pass


# ==========================================
# SPRINT 3: APPLICATION TRACKING AND REPORTING
# ==========================================

# User Story 7: Track application status
def track_applications():
    pass


# User Story 8: Filter student applications
def filter_applications():
    pass


# User Story 9: Generate application statistics
def generate_statistics():
    pass
