"""Инициализация базы данных PostgreSQL для электронного журнала.

Скрипт создаёт базу данных (если её нет), пересоздаёт таблицы и заполняет их
начальными данными. Параметры подключения можно переопределить переменными
окружения PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD.
"""
import os

import psycopg2
from psycopg2 import sql
import werkzeug.security


def get_conn_params():
    return {
        "dbname": os.environ.get("PGDATABASE", "journal"),
        "user": os.environ.get("PGUSER", "postgres"),
        "password": os.environ.get("PGPASSWORD", "admin"),
        "host": os.environ.get("PGHOST", "localhost"),
        "port": os.environ.get("PGPORT", "5432"),
    }


def ensure_database(params):
    admin = psycopg2.connect(**{**params, "dbname": "postgres"})
    admin.autocommit = True
    try:
        with admin.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM pg_database WHERE datname = %s",
                (params["dbname"],),
            )
            if cur.fetchone() is None:
                cur.execute(
                    sql.SQL("CREATE DATABASE {}").format(
                        sql.Identifier(params["dbname"])
                    )
                )
    finally:
        admin.close()


SCHEMA_SQL = """
DROP TABLE IF EXISTS users, grades, lessons, students, subjects, classes CASCADE;

CREATE TABLE classes (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE students (
    id SERIAL PRIMARY KEY,
    last_name TEXT NOT NULL,
    first_name TEXT NOT NULL,
    class_id INTEGER REFERENCES classes(id)
);

CREATE TABLE subjects (
    id SERIAL PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE lessons (
    id SERIAL PRIMARY KEY,
    class_id INTEGER REFERENCES classes(id),
    subject_id INTEGER REFERENCES subjects(id),
    lesson_date DATE NOT NULL,
    teacher_id INTEGER
);

CREATE TABLE grades (
    id SERIAL PRIMARY KEY,
    lesson_id INTEGER REFERENCES lessons(id),
    student_id INTEGER REFERENCES students(id),
    value INTEGER CHECK (value BETWEEN 2 AND 5)
);

CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    login TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('teacher', 'student', 'homeroom')),
    student_id INTEGER REFERENCES students(id),
    homeroom_class_id INTEGER REFERENCES classes(id)
);
"""


def seed(cur):
    cur.executemany(
        "INSERT INTO classes (name) VALUES (%s)",
        [("9А",)],
    )
    cur.executemany(
        "INSERT INTO students (last_name, first_name, class_id) VALUES (%s, %s, %s)",
        [
            ("Иванов", "Пётр", 1),
            ("Смирнова", "Анна", 1),
            ("Кузнецов", "Олег", 1),
            ("Соколова", "Мария", 1),
            ("Морозов", "Дмитрий", 1),
        ],
    )
    cur.executemany(
        "INSERT INTO subjects (name) VALUES (%s)",
        [("Математика",), ("Русский язык",), ("Физика",)],
    )
    cur.executemany(
        "INSERT INTO lessons (class_id, subject_id, lesson_date, teacher_id) "
        "VALUES (%s, %s, %s, %s)",
        [
            (1, 1, "2026-12-07", None),
            (1, 3, "2026-12-08", None),
        ],
    )
    cur.executemany(
        "INSERT INTO grades (lesson_id, student_id, value) VALUES (%s, %s, %s)",
        [
            (1, 1, 4),
            (1, 2, 5),
            (1, 3, 3),
            (1, 4, 5),
            (2, 1, 5),
            (2, 4, 4),
            (2, 2, 4),
            (2, 5, 3),
        ],
    )

    users = [
        ("teacher", "teacher123", "teacher", None, None),
        ("ivanov", "student123", "student", 1, None),
        ("klassruk", "homeroom123", "homeroom", None, 1),
    ]
    for login, password, role, student_id, homeroom_class_id in users:
        cur.execute(
            "INSERT INTO users (login, password_hash, role, student_id, homeroom_class_id) "
            "VALUES (%s, %s, %s, %s, %s)",
            (
                login,
                werkzeug.security.generate_password_hash(password),
                role,
                student_id,
                homeroom_class_id,
            ),
        )


def main():
    params = get_conn_params()
    ensure_database(params)

    con = psycopg2.connect(**params)
    try:
        with con:
            with con.cursor() as cur:
                cur.execute(SCHEMA_SQL)
                seed(cur)
    finally:
        con.close()
    print("БД PostgreSQL '%s' готова." % params["dbname"])


if __name__ == "__main__":
    main()
