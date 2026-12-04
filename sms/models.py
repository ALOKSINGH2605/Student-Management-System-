"""Domain models, validation, and academic calculations for Student Management System."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Tuple

SUBJECT_FIELDS: Tuple[Tuple[str, str], ...] = (
    ("math", "Mathematics"),
    ("science", "Science"),
    ("english", "English"),
    ("computer_science", "Computer Science"),
)

GRADE_SCALE = (
    (90.0, "A+", 4.0),
    (80.0, "A", 3.7),
    (70.0, "B+", 3.3),
    (60.0, "B", 3.0),
    (50.0, "C", 2.3),
    (40.0, "D", 2.0),
    (0.0, "F", 0.0),
)


def calculate_grade_and_gpa(percentage: float) -> Tuple[str, float]:
    """Return (letter_grade, gpa_on_4_scale) for a given percentage."""
    for threshold, grade, gpa in GRADE_SCALE:
        if percentage >= threshold:
            return grade, gpa
    return "F", 0.0


@dataclass
class Student:
    """Represents a student record stored in CSV."""

    roll_no: str
    name: str
    email: str
    phone: str
    course: str
    semester: int
    math: float
    science: float
    english: float
    computer_science: float
    classes_attended: int = 0
    classes_total: int = 0
    created_at: str = ""

    @property
    def total_marks(self) -> float:
        return round(self.math + self.science + self.english + self.computer_science, 2)

    @property
    def percentage(self) -> float:
        return round((self.total_marks / 400.0) * 100.0, 2)

    @property
    def grade(self) -> str:
        letter, _ = calculate_grade_and_gpa(self.percentage)
        return letter

    @property
    def gpa(self) -> float:
        _, gpa_val = calculate_grade_and_gpa(self.percentage)
        return gpa_val

    @property
    def attendance_percentage(self) -> float:
        if self.classes_total <= 0:
            return 0.0
        return round((self.classes_attended / self.classes_total) * 100.0, 1)

    @property
    def low_attendance(self) -> bool:
        return self.classes_total > 0 and self.attendance_percentage < 75.0

    def to_csv_row(self) -> Dict[str, str]:
        return {
            "roll_no": self.roll_no,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "course": self.course,
            "semester": str(self.semester),
            "math": f"{self.math:g}",
            "science": f"{self.science:g}",
            "english": f"{self.english:g}",
            "computer_science": f"{self.computer_science:g}",
            "classes_attended": str(self.classes_attended),
            "classes_total": str(self.classes_total),
            "created_at": self.created_at,
        }

    @classmethod
    def from_csv_row(cls, row: Dict[str, str]) -> "Student":
        return cls(
            roll_no=row["roll_no"].strip(),
            name=row["name"].strip(),
            email=row.get("email", "").strip(),
            phone=row.get("phone", "").strip(),
            course=row["course"].strip(),
            semester=int(row.get("semester", 1) or 1),
            math=float(row.get("math", 0) or 0),
            science=float(row.get("science", 0) or 0),
            english=float(row.get("english", 0) or 0),
            computer_science=float(row.get("computer_science", 0) or 0),
            classes_attended=int(row.get("classes_attended", 0) or 0),
            classes_total=int(row.get("classes_total", 0) or 0),
            created_at=row.get("created_at", "").strip(),
        )


def validate_student_form(form_data: Dict[str, str]) -> Tuple[Student | None, str | None]:
    """Validate incoming form fields and return (Student, error_message)."""
    roll_no = form_data.get("roll_no", "").strip()
    name = form_data.get("name", "").strip()
    email = form_data.get("email", "").strip()
    phone = form_data.get("phone", "").strip()
    course = form_data.get("course", "").strip()

    if not roll_no:
        return None, "Roll Number is required."
    if not name:
        return None, "Student Name is required."
    if not course:
        return None, "Course is required."
    if email and ("@" not in email or "." not in email.split("@")[-1]):
        return None, "Please enter a valid email address."

    try:
        semester = int(form_data.get("semester", "1").strip() or "1")
        if semester < 1 or semester > 12:
            return None, "Semester must be between 1 and 12."
    except ValueError:
        return None, "Semester must be a whole number."

    marks: Dict[str, float] = {}
    for field_key, label in SUBJECT_FIELDS:
        raw_val = form_data.get(field_key, "0").strip() or "0"
        try:
            score = float(raw_val)
        except ValueError:
            return None, f"{label} marks must be a valid number."
        if score < 0 or score > 100:
            return None, f"{label} marks must be between 0 and 100."
        marks[field_key] = round(score, 2)

    try:
        attended = int(form_data.get("classes_attended", "0").strip() or "0")
        total = int(form_data.get("classes_total", "0").strip() or "0")
    except ValueError:
        return None, "Attendance counts must be whole numbers."

    if attended < 0 or total < 0:
        return None, "Attendance counts cannot be negative."
    if attended > total:
        return None, "Classes attended cannot exceed total classes."

    student = Student(
        roll_no=roll_no,
        name=name,
        email=email,
        phone=phone,
        course=course,
        semester=semester,
        math=marks["math"],
        science=marks["science"],
        english=marks["english"],
        computer_science=marks["computer_science"],
        classes_attended=attended,
        classes_total=total,
    )
    return student, None
