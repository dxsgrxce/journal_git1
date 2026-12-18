from flask import Flask, render_template, request, redirect, url_for, session, abort
import werkzeug.security
import os
from functools import wraps
from datetime import date
import psycopg2

add = Flask(__name__)
add.secret_key = os.environ.get("SECRET_KEY", "testkey")

MONTHS_RU = (
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
)

def today_ru():
    t = date.today()
    return f"{t.day} {MONTHS_RU[t.month - 1]}"

def get_connection():
    return psycopg2.connect(
        dbname=os.environ.get("PGDATABASE", "journal"),
        user=os.environ.get("PGUSER", "postgres"),
        password=os.environ.get("PGPASSWORD", "admin"),
        host=os.environ.get("PGHOST", "localhost"),
        port=os.environ.get("PGPORT", "5432"),
    )

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def teacher_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "teacher":
            abort(403, description="Доступно только учителю")
        return view(*args, **kwargs)
    return wrapped

def homeroom_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("role") != "homeroom":
            abort(403, description="Доступно только классному руководителю")
        return view(*args, **kwargs)
    return wrapped

@add.route("/")
@login_required
def index():
    con = get_connection()
    cur = con.cursor()
    cur.execute(
        "SELECT id, last_name, first_name FROM students ORDER BY last_name"
    )
    students = cur.fetchall()
    con.close()
    return render_template("index.html", students=students, today=today_ru())

@add.route("/classes")
@login_required
def classes():
    con = get_connection()
    cur = con.cursor()
    cur.execute("SELECT name FROM classes ORDER BY name")
    classes = cur.fetchall()
    cur.execute("SELECT name FROM subjects ORDER BY name")
    subjects = cur.fetchall()
    con.close()
    return render_template("spravka.html", classes=classes, subjects=subjects)

@add.route("/grades/<int:student_id>")
@login_required
def grades_of(student_id):
    con = get_connection()
    cur = con.cursor()
    cur.execute("""
        SELECT lessons.lesson_date, subjects.name, grades.value
        FROM grades
        JOIN lessons ON grades.lesson_id = lessons.id
        JOIN subjects ON lessons.subject_id = subjects.id
        WHERE grades.student_id = %s
        ORDER BY lessons.lesson_date
    """, (student_id,))
    rows = cur.fetchall()
    con.close()
    return render_template("grades.html", rows=rows)

@add.route("/lessons")
@login_required
def lessons():
    con = get_connection()
    cur = con.cursor()
    cur.execute("""
        SELECT lessons.id, classes.name, subjects.name, lessons.lesson_date
        FROM lessons
        JOIN classes ON lessons.class_id = classes.id
        JOIN subjects ON lessons.subject_id = subjects.id
        ORDER BY lessons.lesson_date
    """)
    rows = cur.fetchall()
    con.close()
    return render_template("lessons.html", rows=rows)

@add.route('/lessons/<int:lesson_id>', methods=["GET", "POST"])
@teacher_required
def lesson(lesson_id):
    con = get_connection()
    cur = con.cursor()

    if request.method == "POST":
        student_id = request.form["student_id"]
        value = request.form["grade"].strip()
        if value == "":
            cur.execute("DELETE FROM grades WHERE lesson_id = %s AND student_id = %s",
                        (lesson_id, student_id))
            con.commit()
            con.close()
            return redirect(url_for("lesson", lesson_id=lesson_id))
        elif not value.isdigit() or int(value) < 2 or int(value) > 5:
            con.close()
            return redirect(url_for("lesson", lesson_id=lesson_id, error=1))
        else:
            v = int(value)
            cur.execute(
                "SELECT id FROM grades WHERE lesson_id = %s AND student_id = %s",
                (lesson_id, student_id))
            existing = cur.fetchone()
            if existing:
                cur.execute("UPDATE grades SET value = %s WHERE id = %s",
                            (value, existing[0]))
            else:
                cur.execute(
                    "INSERT INTO grades (lesson_id, student_id, value) VALUES (%s, %s, %s)",
                    (lesson_id, student_id, v))
            con.commit()
            con.close()
            return redirect(url_for("lesson", lesson_id=lesson_id))

    cur.execute(
        "SELECT lesson_date, class_id, subject_id FROM lessons WHERE id = %s",
        (lesson_id,))
    lesson = cur.fetchone()
    if lesson is None:
        con.close()
        abort(404, description="Урок не найден")

    cur.execute("SELECT name FROM classes WHERE id = %s", (lesson[1],))
    class_name = cur.fetchone()[0]
    cur.execute("SELECT name FROM subjects WHERE id = %s", (lesson[2],))
    subject_name = cur.fetchone()[0]

    cur.execute(
        "SELECT id, last_name, first_name FROM students "
        "WHERE class_id = %s ORDER BY last_name", (lesson[1],))
    students = cur.fetchall()
    cur.execute(
        "SELECT student_id, value FROM grades WHERE lesson_id = %s",
        (lesson_id,))
    existing = cur.fetchall()
    grades = dict(existing)

    rows = [(s[0], s[1], s[2], grades.get(s[0], "")) for s in students]
    con.close()
    return render_template("lesson.html", rows=rows, class_name=class_name,
                           subject_name=subject_name, lesson_date=lesson[0],
                           error=request.args.get("error"))

@add.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        login_name = request.form["login"]
        password = request.form["password"]
        con = get_connection()
        cur = con.cursor()
        cur.execute(
            "SELECT id, password_hash, role, student_id FROM users WHERE login = %s",
            (login_name,))
        user = cur.fetchone()
        con.close()
        if user and werkzeug.security.check_password_hash(user[1], password):
            session["user_id"] = user[0]
            session["role"] = user[2]
            session["student_id"] = user[3]
            return redirect(url_for("index"))
        return render_template("login.html", error="Неверный логин или пароль")
    return render_template("login.html", error=None)

@add.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))

@add.route("/my_class")
@homeroom_required
def my_class():
    con = get_connection()
    cur = con.cursor()
    cur.execute("""
        SELECT students.last_name, students.first_name,
                ROUND(AVG(grades.value), 2) AS avg_grade
        FROM students
        LEFT JOIN grades ON grades.student_id = students.id
        WHERE students.class_id = (
            SELECT homeroom_class_id FROM users WHERE id = %s
        )
        GROUP BY students.id, students.last_name, students.first_name
        ORDER BY students.last_name
    """, (session["user_id"],))
    rows = cur.fetchall()
    con.close()
    return render_template("my_class.html", rows=rows)

@add.errorhandler(403)
def forbidden(error):
    return render_template(
        "error.html",
        code=403,
        title="Доступ запрещён",
        message=error.description or "У вас нет прав для просмотра этой страницы.",
    ), 403

@add.errorhandler(404)
def not_found(error):
    message = error.description
    if not message or message.startswith("The requested URL"):
        message = "Страница не найдена."
    return render_template(
        "error.html",
        code=404,
        title="Не найдено",
        message=message,
    ), 404

if __name__ == '__main__':
    add.run(debug=True)
