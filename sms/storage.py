"""CSV persistence layer for Student Management System."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from sms.models import Student

STUDENT_HEADERS = [
    "roll_no",
    "name",
    "email",
    "phone",
    "course",
    "semester",
    "math",
    "science",
    "english",
    "computer_science",
    "classes_attended",
    "classes_total",
    "created_at",
]

ATTENDANCE_HEADERS = ["date", "roll_no", "status"]

VALID_ATTENDANCE_STATUSES = {"Present", "Absent"}


class CSVStudentStorage:
    """Manages student records and daily attendance logs in CSV files."""

    def __init__(self, students_csv: Path, attendance_csv: Path) -> None:
        self.students_csv = Path(students_csv)
        self.attendance_csv = Path(attendance_csv)
        self._ensure_files()

    def _ensure_files(self) -> None:
        self.students_csv.parent.mkdir(parents=True, exist_ok=True)
        self.attendance_csv.parent.mkdir(parents=True, exist_ok=True)

        if not self.students_csv.exists():
            with self.students_csv.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=STUDENT_HEADERS)
                writer.writeheader()

        if not self.attendance_csv.exists():
            with self.attendance_csv.open("w", newline="", encoding="utf-8") as f:
                writer = csv.DictWriter(f, fieldnames=ATTENDANCE_HEADERS)
                writer.writeheader()

    def list_students(self) -> List[Student]:
        """Return all students from CSV."""
        with self.students_csv.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            return [Student.from_csv_row(row) for row in reader if row.get("roll_no")]

    def _write_students(self, students: List[Student]) -> None:
        with self.students_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=STUDENT_HEADERS)
            writer.writeheader()
            for student in students:
                writer.writerow(student.to_csv_row())

    def get_student(self, roll_no: str) -> Optional[Student]:
        """Find a student by roll number (case-insensitive)."""
        target = roll_no.strip().lower()
        for student in self.list_students():
            if student.roll_no.lower() == target:
                return student
        return None

    def add_student(self, student: Student) -> None:
        """Add a new student; raises ValueError if roll number already exists."""
        students = self.list_students()
        if any(s.roll_no.lower() == student.roll_no.lower() for s in students):
            raise ValueError(f"Roll number '{student.roll_no}' already exists.")
        if not student.created_at:
            student.created_at = datetime.now().strftime("%Y-%m-%d %H:%M")
        students.append(student)
        self._write_students(students)

    def update_student(self, original_roll_no: str, updated: Student) -> None:
        """Update an existing student; handles roll number rename safely."""
        students = self.list_students()
        orig_lower = original_roll_no.strip().lower()
        new_lower = updated.roll_no.strip().lower()

        target_index = None
        for idx, s in enumerate(students):
            if s.roll_no.lower() == orig_lower:
                target_index = idx
                break

        if target_index is None:
            raise KeyError(f"Student '{original_roll_no}' not found.")

        if new_lower != orig_lower and any(
            s.roll_no.lower() == new_lower for s in students
        ):
            raise ValueError(f"Roll number '{updated.roll_no}' already exists.")

        updated.created_at = students[target_index].created_at or datetime.now().strftime(
            "%Y-%m-%d %H:%M"
        )
        students[target_index] = updated
        self._write_students(students)

        if updated.roll_no != original_roll_no:
            self._rename_attendance_roll_no(original_roll_no, updated.roll_no)

    def delete_student(self, roll_no: str) -> bool:
        """Delete a student and their attendance logs. Returns True if deleted."""
        students = self.list_students()
        target = roll_no.strip().lower()
        remaining = [s for s in students if s.roll_no.lower() != target]
        if len(remaining) == len(students):
            return False
        self._write_students(remaining)
        self._delete_attendance_for_student(roll_no)
        return True

    def filter_students(
        self,
        query: str = "",
        course: str = "",
        grade: str = "",
        attendance_filter: str = "",
        sort_by: str = "roll_no",
    ) -> List[Student]:
        """Search, filter, and sort students."""
        students = self.list_students()
        q = query.strip().lower()
        c = course.strip().lower()
        g = grade.strip().upper()

        filtered: List[Student] = []
        for s in students:
            if q and not (
                q in s.roll_no.lower()
                or q in s.name.lower()
                or q in s.course.lower()
                or q in s.email.lower()
            ):
                continue
            if c and s.course.lower() != c:
                continue
            if g and s.grade != g:
                continue
            if attendance_filter == "low" and not s.low_attendance:
                continue
            if attendance_filter == "good" and (s.classes_total == 0 or s.attendance_percentage < 75.0):
                continue
            filtered.append(s)

        if sort_by == "name":
            filtered.sort(key=lambda s: s.name.lower())
        elif sort_by == "percentage_desc":
            filtered.sort(key=lambda s: s.percentage, reverse=True)
        elif sort_by == "percentage_asc":
            filtered.sort(key=lambda s: s.percentage)
        elif sort_by == "attendance_desc":
            filtered.sort(key=lambda s: s.attendance_percentage, reverse=True)
        elif sort_by == "attendance_asc":
            filtered.sort(key=lambda s: s.attendance_percentage)
        else:
            filtered.sort(key=lambda s: s.roll_no.lower())

        return filtered

    def list_courses(self) -> List[str]:
        """Return sorted unique courses."""
        return sorted({s.course for s in self.list_students() if s.course})

    def _read_attendance_rows(self) -> List[Dict[str, str]]:
        with self.attendance_csv.open("r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            return [
                {
                    "date": row["date"].strip(),
                    "roll_no": row["roll_no"].strip(),
                    "status": row["status"].strip(),
                }
                for row in reader
                if row.get("date") and row.get("roll_no")
            ]

    def _write_attendance_rows(self, rows: List[Dict[str, str]]) -> None:
        with self.attendance_csv.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=ATTENDANCE_HEADERS)
            writer.writeheader()
            writer.writerows(rows)

    def _rename_attendance_roll_no(self, old_roll: str, new_roll: str) -> None:
        rows = self._read_attendance_rows()
        changed = False
        for row in rows:
            if row["roll_no"].lower() == old_roll.strip().lower():
                row["roll_no"] = new_roll
                changed = True
        if changed:
            self._write_attendance_rows(rows)

    def _delete_attendance_for_student(self, roll_no: str) -> None:
        target = roll_no.strip().lower()
        rows = [
            row for row in self._read_attendance_rows() if row["roll_no"].lower() != target
        ]
        self._write_attendance_rows(rows)

    def get_attendance_for_date(self, target_date: str) -> Dict[str, str]:
        """Return {roll_no: status} for a given YYYY-MM-DD date."""
        result: Dict[str, str] = {}
        for row in self._read_attendance_rows():
            if row["date"] == target_date:
                result[row["roll_no"]] = row["status"]
        return result

    def get_student_attendance_history(self, roll_no: str) -> List[Dict[str, str]]:
        """Return dated attendance logs for a student sorted newest first."""
        target = roll_no.strip().lower()
        history = [
            row for row in self._read_attendance_rows() if row["roll_no"].lower() == target
        ]
        history.sort(key=lambda r: r["date"], reverse=True)
        return history

    def record_attendance(self, target_date: str, statuses: Dict[str, str]) -> int:
        """
        Save attendance for a date and keep student totals synchronized.
        Updating an existing date adjusts attended count without double-counting total classes.
        Returns number of student records updated.
        """
        students = self.list_students()
        student_map = {s.roll_no: s for s in students}
        rows = self._read_attendance_rows()

        existing_index: Dict[str, int] = {}
        for idx, row in enumerate(rows):
            if row["date"] == target_date:
                existing_index[row["roll_no"]] = idx

        updated_count = 0
        for roll_no, status in statuses.items():
            if roll_no not in student_map or status not in VALID_ATTENDANCE_STATUSES:
                continue

            student = student_map[roll_no]
            if roll_no in existing_index:
                prev_row = rows[existing_index[roll_no]]
                prev_status = prev_row["status"]
                if prev_status != status:
                    if prev_status == "Absent" and status == "Present":
                        student.classes_attended += 1
                    elif prev_status == "Present" and status == "Absent":
                        student.classes_attended = max(0, student.classes_attended - 1)
                    prev_row["status"] = status
                    updated_count += 1
            else:
                rows.append({"date": target_date, "roll_no": roll_no, "status": status})
                student.classes_total += 1
                if status == "Present":
                    student.classes_attended += 1
                updated_count += 1

        self._write_attendance_rows(rows)
        self._write_students(students)
        return updated_count

    def compute_stats(self, students: Optional[List[Student]] = None) -> Dict[str, float | int]:
        """Compute summary metrics for the dashboard."""
        items = students if students is not None else self.list_students()
        total = len(items)
        if total == 0:
            return {
                "total_students": 0,
                "avg_percentage": 0.0,
                "avg_gpa": 0.0,
                "avg_attendance": 0.0,
                "low_attendance_count": 0,
                "top_performer_name": "-",
                "top_performer_pct": 0.0,
            }

        avg_pct = round(sum(s.percentage for s in items) / total, 1)
        avg_gpa = round(sum(s.gpa for s in items) / total, 2)
        tracked = [s for s in items if s.classes_total > 0]
        avg_att = (
            round(sum(s.attendance_percentage for s in tracked) / len(tracked), 1)
            if tracked
            else 0.0
        )
        low_att = sum(1 for s in items if s.low_attendance)
        top = max(items, key=lambda s: s.percentage)

        return {
            "total_students": total,
            "avg_percentage": avg_pct,
            "avg_gpa": avg_gpa,
            "avg_attendance": avg_att,
            "low_attendance_count": low_att,
            "top_performer_name": top.name,
            "top_performer_pct": top.percentage,
        }

    def seed_sample_data(self) -> int:
        """Populate sample students if the CSV is currently empty."""
        if self.list_students():
            return 0

        samples = [
            Student(
                roll_no="CS101",
                name="Aarav Sharma",
                email="aarav.sharma@example.com",
                phone="9876543210",
                course="B.Tech CSE",
                semester=4,
                math=92,
                science=88,
                english=85,
                computer_science=96,
                classes_attended=28,
                classes_total=30,
            ),
            Student(
                roll_no="CS102",
                name="Priya Verma",
                email="priya.verma@example.com",
                phone="9876501234",
                course="B.Tech CSE",
                semester=4,
                math=78,
                science=82,
                english=90,
                computer_science=84,
                classes_attended=24,
                classes_total=30,
            ),
            Student(
                roll_no="BCA201",
                name="Rohan Patel",
                email="rohan.patel@example.com",
                phone="9811122233",
                course="BCA",
                semester=2,
                math=65,
                science=70,
                english=68,
                computer_science=74,
                classes_attended=20,
                classes_total=30,
            ),
            Student(
                roll_no="MCA301",
                name="Sneha Iyer",
                email="sneha.iyer@example.com",
                phone="9822233344",
                course="MCA",
                semester=3,
                math=95,
                science=91,
                english=89,
                computer_science=98,
                classes_attended=29,
                classes_total=30,
            ),
            Student(
                roll_no="IT105",
                name="Kabir Khan",
                email="kabir.khan@example.com",
                phone="9833344455",
                course="B.Sc IT",
                semester=1,
                math=52,
                science=58,
                english=61,
                computer_science=64,
                classes_attended=18,
                classes_total=30,
            ),
        ]
        for s in samples:
            self.add_student(s)
        return len(samples)
