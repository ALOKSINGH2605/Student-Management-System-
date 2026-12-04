"""Unit and Flask integration tests for Student Management System."""

import tempfile
import unittest
from pathlib import Path

from app import create_app
from sms.models import Student, calculate_grade_and_gpa
from sms.storage import CSVStudentStorage


class StudentManagementTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp_dir = tempfile.TemporaryDirectory()
        self.data_dir = Path(self.tmp_dir.name)
        self.storage = CSVStudentStorage(
            students_csv=self.data_dir / "students.csv",
            attendance_csv=self.data_dir / "attendance.csv",
        )
        self.app = create_app(data_dir=self.data_dir, auto_seed=False)
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.tmp_dir.cleanup()

    def test_grade_and_gpa_calculation(self) -> None:
        self.assertEqual(calculate_grade_and_gpa(92.0), ("A+", 4.0))
        self.assertEqual(calculate_grade_and_gpa(81.5), ("A", 3.7))
        self.assertEqual(calculate_grade_and_gpa(72.0), ("B+", 3.3))
        self.assertEqual(calculate_grade_and_gpa(60.0), ("B", 3.0))
        self.assertEqual(calculate_grade_and_gpa(50.0), ("C", 2.3))
        self.assertEqual(calculate_grade_and_gpa(40.0), ("D", 2.0))
        self.assertEqual(calculate_grade_and_gpa(39.9), ("F", 0.0))

    def test_crud_and_search_filter(self) -> None:
        s1 = Student("CS101", "Aarav", "a@x.com", "123", "B.Tech", 4, 90, 90, 90, 90, 9, 10)
        s2 = Student("BCA201", "Rohan", "r@x.com", "456", "BCA", 2, 50, 50, 50, 50, 6, 10)
        self.storage.add_student(s1)
        self.storage.add_student(s2)

        with self.assertRaises(ValueError):
            self.storage.add_student(s1)

        self.assertEqual(len(self.storage.filter_students(query="aarav")), 1)
        self.assertEqual(len(self.storage.filter_students(course="BCA")), 1)
        self.assertEqual(len(self.storage.filter_students(grade="A+")), 1)
        self.assertEqual(len(self.storage.filter_students(attendance_filter="low")), 1)

        updated = Student("CS101", "Aarav Updated", "a@x.com", "123", "B.Tech", 5, 85, 85, 85, 85, 9, 10)
        self.storage.update_student("CS101", updated)
        fetched = self.storage.get_student("CS101")
        self.assertIsNotNone(fetched)
        assert fetched is not None
        self.assertEqual(fetched.name, "Aarav Updated")
        self.assertEqual(fetched.grade, "A")

        self.assertTrue(self.storage.delete_student("BCA201"))
        self.assertIsNone(self.storage.get_student("BCA201"))

    def test_attendance_update_does_not_double_count(self) -> None:
        s1 = Student("CS101", "Aarav", "", "", "B.Tech", 4, 80, 80, 80, 80, 0, 0)
        self.storage.add_student(s1)

        self.storage.record_attendance("2026-12-04", {"CS101": "Present"})
        after_first = self.storage.get_student("CS101")
        assert after_first is not None
        self.assertEqual((after_first.classes_attended, after_first.classes_total), (1, 1))

        # Re-saving same date as Absent adjusts attended without incrementing total
        self.storage.record_attendance("2026-12-04", {"CS101": "Absent"})
        after_second = self.storage.get_student("CS101")
        assert after_second is not None
        self.assertEqual((after_second.classes_attended, after_second.classes_total), (0, 1))

    def test_flask_routes_end_to_end(self) -> None:
        # Empty dashboard -> seed -> verify
        resp = self.client.get("/")
        self.assertEqual(resp.status_code, 200)

        resp = self.client.post("/students/add", data={
            "roll_no": "IT101",
            "name": "Meera Nair",
            "email": "meera@example.com",
            "phone": "9998887776",
            "course": "B.Sc IT",
            "semester": "3",
            "math": "88",
            "science": "92",
            "english": "85",
            "computer_science": "95",
            "classes_attended": "18",
            "classes_total": "20",
        }, follow_redirects=True)
        self.assertEqual(resp.status_code, 200)
        self.assertIn(b"Meera Nair", resp.data)
        self.assertIn(b"A+", resp.data)

        # Detail view
        detail = self.client.get("/students/IT101")
        self.assertEqual(detail.status_code, 200)
        self.assertIn(b"90.0%", detail.data)

        # Attendance route
        att = self.client.post("/attendance", data={
            "date": "2026-12-04",
            "status_IT101": "Present",
        }, follow_redirects=True)
        self.assertEqual(att.status_code, 200)
        self.assertIn(b"19/21", att.data)

        # Edit student route
        edit = self.client.post("/students/IT101/edit", data={
            "roll_no": "IT102",
            "name": "Meera Nair",
            "email": "meera@example.com",
            "phone": "9998887776",
            "course": "B.Sc IT",
            "semester": "4",
            "math": "88",
            "science": "92",
            "english": "85",
            "computer_science": "95",
            "classes_attended": "19",
            "classes_total": "21",
        }, follow_redirects=True)
        self.assertEqual(edit.status_code, 200)
        self.assertIn(b"IT102", edit.data)
        self.assertIn(b"2026-12-04", edit.data)

        # Export CSV route
        with self.client.get("/export/students.csv") as export:
            self.assertEqual(export.status_code, 200)
            self.assertIn(b"IT102,Meera Nair", export.data)

        # Delete route
        delete = self.client.post("/students/IT102/delete", follow_redirects=True)
        self.assertEqual(delete.status_code, 200)
        self.assertNotIn(b"Meera Nair", delete.data)


if __name__ == "__main__":
    unittest.main()
