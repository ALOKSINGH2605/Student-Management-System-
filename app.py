"""Flask web application for Student Management System (CSV-backed)."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Dict

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)

from sms.models import GRADE_SCALE, SUBJECT_FIELDS, validate_student_form
from sms.storage import CSVStudentStorage

BASE_DIR = Path(__file__).resolve().parent


def create_app(data_dir: Path | None = None, auto_seed: bool = False) -> Flask:
    """Create and configure the Flask application."""
    app = Flask(__name__)
    app.secret_key = "student-management-system-dev-key"

    resolved_data_dir = Path(data_dir) if data_dir else BASE_DIR / "data"
    storage = CSVStudentStorage(
        students_csv=resolved_data_dir / "students.csv",
        attendance_csv=resolved_data_dir / "attendance.csv",
    )
    if auto_seed:
        storage.seed_sample_data()

    app.config["STORAGE"] = storage

    @app.route("/")
    def index():
        query = request.args.get("q", "").strip()
        course = request.args.get("course", "").strip()
        grade = request.args.get("grade", "").strip()
        attendance_filter = request.args.get("attendance", "").strip()
        sort_by = request.args.get("sort", "roll_no").strip()

        all_students = storage.list_students()
        filtered_students = storage.filter_students(
            query=query,
            course=course,
            grade=grade,
            attendance_filter=attendance_filter,
            sort_by=sort_by,
        )
        stats = storage.compute_stats(all_students)
        courses = storage.list_courses()
        grades = [g[1] for g in GRADE_SCALE]

        return render_template(
            "index.html",
            students=filtered_students,
            stats=stats,
            courses=courses,
            grades=grades,
            filters={
                "q": query,
                "course": course,
                "grade": grade,
                "attendance": attendance_filter,
                "sort": sort_by,
            },
        )

    @app.route("/students/add", methods=["GET", "POST"])
    def add_student():
        if request.method == "POST":
            form_data: Dict[str, str] = request.form.to_dict()
            student, error = validate_student_form(form_data)
            if error or student is None:
                flash(error or "Invalid student data.", "error")
                return render_template(
                    "student_form.html",
                    mode="add",
                    form=form_data,
                    subjects=SUBJECT_FIELDS,
                )

            try:
                storage.add_student(student)
            except ValueError as exc:
                flash(str(exc), "error")
                return render_template(
                    "student_form.html",
                    mode="add",
                    form=form_data,
                    subjects=SUBJECT_FIELDS,
                )

            flash(f"Student '{student.name}' ({student.roll_no}) added successfully.", "success")
            return redirect(url_for("index"))

        return render_template(
            "student_form.html",
            mode="add",
            form={"semester": "1", "classes_attended": "0", "classes_total": "0"},
            subjects=SUBJECT_FIELDS,
        )

    @app.route("/students/<roll_no>")
    def view_student(roll_no: str):
        student = storage.get_student(roll_no)
        if not student:
            flash(f"Student '{roll_no}' not found.", "error")
            return redirect(url_for("index"))

        history = storage.get_student_attendance_history(student.roll_no)
        subject_scores = [
            (label, getattr(student, key)) for key, label in SUBJECT_FIELDS
        ]
        return render_template(
            "student_detail.html",
            student=student,
            subject_scores=subject_scores,
            history=history,
        )

    @app.route("/students/<roll_no>/edit", methods=["GET", "POST"])
    def edit_student(roll_no: str):
        student = storage.get_student(roll_no)
        if not student:
            flash(f"Student '{roll_no}' not found.", "error")
            return redirect(url_for("index"))

        if request.method == "POST":
            form_data = request.form.to_dict()
            updated, error = validate_student_form(form_data)
            if error or updated is None:
                flash(error or "Invalid student data.", "error")
                return render_template(
                    "student_form.html",
                    mode="edit",
                    original_roll_no=student.roll_no,
                    form=form_data,
                    subjects=SUBJECT_FIELDS,
                )

            try:
                storage.update_student(student.roll_no, updated)
            except (ValueError, KeyError) as exc:
                flash(str(exc), "error")
                return render_template(
                    "student_form.html",
                    mode="edit",
                    original_roll_no=student.roll_no,
                    form=form_data,
                    subjects=SUBJECT_FIELDS,
                )

            flash(f"Student '{updated.name}' updated successfully.", "success")
            return redirect(url_for("view_student", roll_no=updated.roll_no))

        return render_template(
            "student_form.html",
            mode="edit",
            original_roll_no=student.roll_no,
            form=student.to_csv_row(),
            subjects=SUBJECT_FIELDS,
        )

    @app.route("/students/<roll_no>/delete", methods=["POST"])
    def delete_student(roll_no: str):
        deleted = storage.delete_student(roll_no)
        if deleted:
            flash(f"Student '{roll_no}' deleted.", "success")
        else:
            flash(f"Student '{roll_no}' not found.", "error")
        return redirect(url_for("index"))

    @app.route("/attendance", methods=["GET", "POST"])
    def attendance():
        selected_date = request.values.get("date", "").strip() or date.today().isoformat()
        course_filter = request.values.get("course", "").strip()

        if request.method == "POST":
            statuses: Dict[str, str] = {}
            for key, value in request.form.items():
                if key.startswith("status_"):
                    roll_no = key[len("status_") :]
                    statuses[roll_no] = value

            updated = storage.record_attendance(selected_date, statuses)
            flash(
                f"Attendance saved for {selected_date} ({updated} change(s) recorded).",
                "success",
            )
            return redirect(
                url_for("attendance", date=selected_date, course=course_filter)
            )

        students = storage.filter_students(course=course_filter, sort_by="roll_no")
        existing_for_date = storage.get_attendance_for_date(selected_date)
        courses = storage.list_courses()

        return render_template(
            "attendance.html",
            students=students,
            selected_date=selected_date,
            course_filter=course_filter,
            courses=courses,
            existing_for_date=existing_for_date,
        )

    @app.route("/export/students.csv")
    def export_students_csv():
        return send_file(
            storage.students_csv,
            mimetype="text/csv",
            as_attachment=True,
            download_name="students.csv",
        )

    @app.route("/seed", methods=["POST"])
    def seed_samples():
        count = storage.seed_sample_data()
        if count:
            flash(f"Loaded {count} sample students into CSV.", "success")
        else:
            flash("Sample data only loads when the student list is empty.", "info")
        return redirect(url_for("index"))

    return app


app = create_app(auto_seed=True)

if __name__ == "__main__":
    app.run(debug=True, port=5000)
