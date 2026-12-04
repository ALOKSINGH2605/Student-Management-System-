# Student Management System (Flask + CSV)

A clean, CSV-backed Student Management System built with **Python**, **Flask**, and **HTML/CSS**.

## Features
- **CRUD Operations:** Add, view, edit, and delete student records stored in `data/students.csv`.
- **Search, Filter & Sort:** Search by roll number, name, course, or email; filter by course, grade, or attendance threshold (`<75%`); sort by roll number, name, marks, or attendance.
- **Marks, Grades & GPA:** Automatic total marks (out of 400), percentage, letter grade (`A+` to `F`), and 4.0-scale GPA calculation with live form preview.
- **Daily Attendance Register:** Mark daily `Present`/`Absent` status in `data/attendance.csv` with automatic sync to each student's attendance percentage (safe against duplicate date submissions).
- **CSV Export:** Download `students.csv` directly from the navbar.

## How to Run

1. Open terminal in the project folder:
   ```powershell
   cd C:\Users\singh\.gemini\antigravity\scratch\student_management_system
   ```
2. Run the app using the virtual environment:
   ```powershell
   .\.venv\Scripts\python.exe app.py
   ```
3. Open your browser at:
   `http://127.0.0.1:5000`

## Run Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
