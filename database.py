"""
database.py: everything related to the SQLite database.

- get_db()             -> a connection to use inside a web request
- close_db()           -> closes it when the request is finished
- init_db()            -> creates the tables and the admin account
- init_db_if_missing() -> runs init_db() only if izenthri.db does not exist yet
- save_checkin(), save_checkup() -> store a questionnaire and all its answers

Run this file directly to RESET the database (deletes everything):
    python database.py
"""

import os
import sqlite3

from dotenv import load_dotenv
from flask import g
from werkzeug.security import generate_password_hash

load_dotenv()  # read settings from the .env file

# Full paths so the app works no matter which folder you run it from
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "izenthri.db")
SCHEMA = os.path.join(BASE_DIR, "schema.sql")

# The admin account. The password comes from .env (change it before going online).
ADMIN_EMAIL = "admin@izenthri.local"
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "change-this-admin-password")


def connect():
    """Open a new connection (used by scripts that run outside a web request)."""
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row             # lets us write row["name"] instead of row[1]
    db.execute("PRAGMA foreign_keys = ON")   # make SQLite enforce REFERENCES
    return db


def get_db():
    """Return one database connection per request (stored in Flask's 'g' object)."""
    if "db" not in g:
        g.db = connect()
    return g.db


def close_db(error=None):
    """Close the connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    """Create all tables (from schema.sql) and the admin account."""
    db = connect()
    with open(SCHEMA, encoding="utf-8") as f:
        db.executescript(f.read())
    db.execute(
        "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'admin')",
        ("Izenthri Admin", ADMIN_EMAIL, generate_password_hash(ADMIN_PASSWORD)),
    )
    db.commit()
    db.close()


def init_db_if_missing():
    """Create the database only the first time the app runs."""
    if not os.path.exists(DATABASE):
        init_db()
        print("Created a new database: izenthri.db")


# ----------------------------------------------------------------------------
# Saving questionnaires
# ----------------------------------------------------------------------------

def save_answers(db, user_id, source_type, source_id, questions, answers, seconds):
    """Store every single answer (raw data) so scores can always be re-calculated."""
    rows = []
    for q in questions:
        if q["key"] in answers:
            rows.append((user_id, source_type, source_id, q["hobby_id"], q["code"],
                         answers[q["key"]], seconds.get(q["key"], 0)))
    db.executemany(
        """INSERT INTO answers (user_id, source_type, source_id, hobby_id, question_code, value, seconds)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )


def save_hobby_scores(db, source_type, source_id, per_hobby):
    """Store the score of each hobby inside one check-in or assessment."""
    for hobby_id, s in per_hobby.items():
        if all(v is None for v in s.values()):
            continue                                    # nothing was asked about this hobby
        db.execute(
            """INSERT INTO hobby_scores (source_type, source_id, hobby_id, happiness, satisfaction, motivation)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (source_type, source_id, hobby_id, s["happiness"], s["satisfaction"], s["motivation"]),
        )


def save_checkin(db, user_id, checkin_date, scores, validity, problems, questions,
                 answers, seconds, attempt=1):
    """Store a daily check-in, its answers and per-hobby scores. Returns the new id."""
    cursor = db.execute(
        """INSERT INTO checkins (user_id, checkin_date, happiness, satisfaction, motivation,
                                 happiness_index, day_score, validity_score, validity_notes, total_seconds, attempt)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, checkin_date, scores["happiness"], scores["satisfaction"], scores["motivation"],
         scores["happiness_index"], scores["day_score"], validity, ",".join(problems), sum(seconds.values()), attempt),
    )
    checkin_id = cursor.lastrowid
    save_answers(db, user_id, "checkin", checkin_id, questions, answers, seconds)
    save_hobby_scores(db, "checkin", checkin_id, scores["per_hobby"])
    return checkin_id


def delete_checkin(db, checkin_id):
    """Remove a check-in and everything stored with it (used when the user retakes it)."""
    db.execute("DELETE FROM answers WHERE source_type = 'checkin' AND source_id = ?", (checkin_id,))
    db.execute("DELETE FROM hobby_scores WHERE source_type = 'checkin' AND source_id = ?", (checkin_id,))
    db.execute("DELETE FROM checkins WHERE id = ?", (checkin_id,))


def save_checkup(db, user_id, taken_on, scores, validity, problems, questions, answers, seconds):
    """Store a 2-week check-up. Returns the new id."""
    cursor = db.execute(
        """INSERT INTO checkups (user_id, taken_on, happiness, satisfaction, motivation, happiness_index,
                                 who5_score, ladder_score, validity_score, validity_notes, total_seconds)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        (user_id, taken_on, scores["happiness"], scores["satisfaction"], scores["motivation"],
         scores["happiness_index"], scores["who5_score"], scores["ladder_score"], validity,
         ",".join(problems), sum(seconds.values())),
    )
    checkup_id = cursor.lastrowid
    save_answers(db, user_id, "checkup", checkup_id, questions, answers, seconds)
    save_hobby_scores(db, "checkup", checkup_id, scores["per_hobby"])
    return checkup_id


if __name__ == "__main__":
    init_db()
    print("Database has been reset. Admin login:", ADMIN_EMAIL, "(password is in your .env file)")
