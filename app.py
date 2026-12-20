"""
app.py: the main file of Izenthri.

Each function below with @app.route(...) is a "route": it runs when someone opens that
URL. It reads/writes the database, uses the helper files, and returns an HTML page.

How a user moves through the website:
    Sign up -> Setup (1 hobbies, 2 details, 3 free time, 4 plan)
            -> Home (today's sessions + daily check-in)  every day
            -> 2-week check-up (added to the check-in on day 0, 14, 28 ...)
            -> Report (Before vs After) after 4 weeks or when a hobby plan ends

Helper files:
    database.py      -> database connection and saving questionnaires
    questions.py     -> every question
    scoring.py       -> every formula (scores + validity)
    hobby_library.py -> built-in knowledge about hobbies (plans, wording)
    scheduler.py     -> placing sessions in free time, rescheduling
    ai.py            -> Gemini (wording, plans, coach notes, report) with fallbacks
    calendar_sync.py -> Google Calendar

Start the website with:  python app.py   then open http://127.0.0.1:8000
"""

import json
import os
import secrets
import time
from datetime import date, datetime, timedelta
from functools import wraps

from dotenv import load_dotenv

load_dotenv()  # read .env BEFORE the other files use os.environ

from flask import (Flask, abort, flash, jsonify, redirect, render_template, request,
                   session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import ai
import calendar_sync
import hobby_library
import questions as Q
import scheduler
import scoring
from database import (close_db, delete_checkin, get_db, init_db_if_missing, save_checkin,
                      save_checkup)

app = Flask(__name__)

# IZENTHRI_ENV=production in the server's .env switches on the stricter settings below.
PRODUCTION = os.environ.get("IZENTHRI_ENV") == "production"

# The secret key signs the session cookie so users cannot fake being logged in.
app.secret_key = os.environ.get("SECRET_KEY", "dev-only-secret-change-me")
if PRODUCTION and app.secret_key == "dev-only-secret-change-me":
    raise RuntimeError("Set a long random SECRET_KEY in .env before running on the internet.")

os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")
if PRODUCTION:
    # Online the site uses https: cookies are only sent over https and not readable by JavaScript
    app.config.update(SESSION_COOKIE_SECURE=True, SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE="Lax")
else:
    # Google sign-in normally requires https. On our own laptop (http://127.0.0.1) we allow http.
    os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")

app.teardown_appcontext(close_db)   # close the database after every request
init_db_if_missing()                # create izenthri.db the first time


# ----------------------------------------------------------------------------
# Settings used across the app
# ----------------------------------------------------------------------------

MAX_HOBBIES = 3
CHECKUP_EVERY_DAYS = 14         # a short check-up every 2 weeks
REPORT_AFTER_DAYS = 28          # a report every 4 weeks (or when a hobby plan ends)
WEEKDAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
LEVELS = ["Beginner", "Intermediate", "Advanced"]
MINUTE_OPTIONS = [15, 20, 30, 45, 60, 90]
WEEK_OPTIONS = [2, 4, 6, 8]
AGE_GROUPS = ["Under 18", "18-24", "25-34", "35-49", "50+"]
OCCUPATIONS = ["Student", "Working", "Other"]

# Free time is chosen with 4 simple blocks per day instead of typing times.
TIME_BLOCKS = [
    ("morning", "Morning", "07:00", "09:00"),
    ("afternoon", "Afternoon", "13:00", "15:00"),
    ("evening", "Evening", "18:00", "20:00"),
    ("night", "Night", "21:00", "23:00"),
]


# ----------------------------------------------------------------------------
# Helpers: login guards, security, small queries
# ----------------------------------------------------------------------------

def login_required(view):
    """Decorator: only logged-in users (not the admin) can open this page."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if session.get("role") != "user":
            flash("Please log in to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    """Decorator: only the admin can open this page."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Please log in as admin to continue.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapper


def csrf_token():
    """A random secret put in every form. A fake form on another website can't know it."""
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


@app.before_request
def check_csrf():
    """Every POST must carry the right token, otherwise it is refused (CSRF protection)."""
    if request.method == "POST":
        if not session.get("csrf_token") or request.form.get("csrf_token") != session["csrf_token"]:
            abort(400)


def today():
    return date.today()


def user_id():
    return session["user_id"]


def hobbies_with(uid, status):
    return get_db().execute(
        "SELECT * FROM hobbies WHERE user_id = ? AND status = ? ORDER BY id", (uid, status)).fetchall()


def active_hobbies(uid):
    return hobbies_with(uid, "active")


def own_row(table, row_id):
    """Fetch a row that must belong to the logged-in user, otherwise 404 Not Found."""
    row = get_db().execute(f"SELECT * FROM {table} WHERE id = ? AND user_id = ?",
                           (row_id, user_id())).fetchone()
    if row is None:
        abort(404)
    return row


def latest_checkup(uid):
    """The most recent check-up that passed the quality checks."""
    return get_db().execute(
        """SELECT * FROM checkups WHERE user_id = ? AND validity_score >= ?
           ORDER BY taken_on DESC, id DESC LIMIT 1""", (uid, scoring.MIN_VALIDITY)).fetchone()


def checkup_due(uid):
    """True if today's check-in should include the 2-week check-up."""
    hobbies = active_hobbies(uid)
    if not hobbies:
        return False
    last = latest_checkup(uid)
    if last is None:
        return True                                          # the first one = Before score
    if last["taken_on"] >= today().isoformat():
        return False                                         # already done today
    if last["taken_on"] < min(h["start_date"] for h in hobbies):
        return True                                          # a new plan started since
    days = (today() - date.fromisoformat(last["taken_on"])).days
    plan_ended = any(h["end_date"] <= today().isoformat() for h in hobbies)
    return days >= CHECKUP_EVERY_DAYS or plan_ended


def days_until_checkup(uid):
    last = latest_checkup(uid)
    if last is None:
        return 0
    return max(CHECKUP_EVERY_DAYS - (today() - date.fromisoformat(last["taken_on"])).days, 0)


def report_baseline(uid):
    """The Before check-up of the next report: the After of the last report, or the first check-up."""
    db = get_db()
    candidates = []
    last_report = db.execute("SELECT * FROM reports WHERE user_id = ? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
    if last_report:
        candidates.append(db.execute("SELECT * FROM checkups WHERE id = ?", (last_report["after_id"],)).fetchone())
    # If a new plan started after the last report, its first check-up is the new Before
    hobbies = active_hobbies(uid)
    since = min(h["start_date"] for h in hobbies) if hobbies else "0000-00-00"
    first = db.execute("""SELECT * FROM checkups WHERE user_id = ? AND validity_score >= ? AND taken_on >= ?
                          ORDER BY taken_on, id LIMIT 1""", (uid, scoring.MIN_VALIDITY, since)).fetchone()
    if first:
        candidates.append(first)
    return max(candidates, key=lambda c: (c["taken_on"], c["id"])) if candidates else None


def follow_through(uid, start, end, hobby_id=None):
    """(done, counted, %) of sessions between two dates. Past sessions never ticked count as not done."""
    sql = "SELECT status, session_date FROM sessions WHERE user_id = ? AND session_date BETWEEN ? AND ?"
    params = [uid, start, end]
    if hobby_id:
        sql += " AND hobby_id = ?"
        params.append(hobby_id)
    rows = get_db().execute(sql, params).fetchall()
    counted = [r for r in rows if r["status"] != "skipped" and
               (r["session_date"] < today().isoformat() or r["status"] != "planned")]
    done = sum(1 for r in counted if r["status"] == "done")
    return done, len(counted), (round(done / len(counted) * 100) if counted else 0)


def streak_of(uid):
    """Days in a row with a check-in, ending today (or yesterday if not done yet today)."""
    dates = {r["checkin_date"] for r in get_db().execute("SELECT checkin_date FROM checkins WHERE user_id = ?", (uid,))}
    streak = 0
    day = today() if today().isoformat() in dates else today() - timedelta(days=1)
    while day.isoformat() in dates:
        streak += 1
        day -= timedelta(days=1)
    return streak


def hobby_lift(uid, hobby_id, start, end):
    """How many points better the day was rated on days this hobby was done (None if too little data).

    Uses day_score (mood, stress, satisfaction with the day), NOT the full index, because the
    index itself includes the hobby questions and would always be higher on session days.
    """
    db = get_db()
    done_days = {r["session_date"] for r in db.execute(
        "SELECT session_date FROM sessions WHERE hobby_id = ? AND status = 'done' AND session_date BETWEEN ? AND ?",
        (hobby_id, start, end))}
    rows = db.execute("""SELECT checkin_date, day_score FROM checkins WHERE user_id = ?
                         AND validity_score >= ? AND checkin_date BETWEEN ? AND ?""",
                      (uid, scoring.MIN_VALIDITY, start, end)).fetchall()
    with_it = [r["day_score"] for r in rows if r["checkin_date"] in done_days]
    without = [r["day_score"] for r in rows if r["checkin_date"] not in done_days]
    if len(with_it) < 3 or len(without) < 3:
        return None
    return round(sum(with_it) / len(with_it) - sum(without) / len(without))


def todays_sessions(uid, day_text):
    return get_db().execute(
        """SELECT sessions.*, hobbies.name AS hobby_name, hobbies.category AS hobby_category FROM sessions
           JOIN hobbies ON hobbies.id = sessions.hobby_id
           WHERE sessions.user_id = ? AND session_date = ? AND hobbies.status = 'active'
             AND sessions.status != 'skipped'
           ORDER BY start_time""", (uid, day_text)).fetchall()


def next_steps_url(uid):
    """Where a user who hasn't finished setting up should go."""
    db = get_db()
    drafts = hobbies_with(uid, "draft")
    any_hobby = db.execute("SELECT 1 FROM hobbies WHERE user_id = ?", (uid,)).fetchone()
    if not any_hobby:
        return url_for("start_hobbies")
    if drafts:
        if any(d["activity_phrase"] == "" for d in drafts):
            return url_for("start_details")
        if not db.execute("SELECT 1 FROM free_slots WHERE user_id = ?", (uid,)).fetchone():
            return url_for("start_time")
        return url_for("start_plan")
    return None


@app.context_processor
def inject_globals():
    """Values every HTML template can use."""
    return {"csrf_token": csrf_token, "band": scoring.band, "reliability": scoring.reliability,
            "validity_labels": scoring.VALIDITY_LABELS, "weekdays": WEEKDAYS, "ai_on": ai.ai_enabled()}


@app.template_filter("nice_date")
def nice_date(text, style="%a, %d %b"):
    """'2026-12-09' -> 'Wed, 09 Dec' in templates: {{ day|nice_date }}"""
    return date.fromisoformat(text).strftime(style) if text else ""


# ----------------------------------------------------------------------------
# Public pages: landing, register, login, logout
# ----------------------------------------------------------------------------

@app.route("/")
def index():
    if session.get("role") == "admin":
        return redirect(url_for("admin_dashboard"))
    if session.get("role") == "user":
        return redirect(url_for("home"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        db = get_db()
        error = None
        if not name or not email or not password:
            error = "Please fill in all fields."
        elif len(name) > 60 or len(email) > 120:
            error = "Name or email is too long."
        elif "@" not in email or "." not in email.split("@")[-1]:
            error = "Please enter a valid email address."
        elif len(password) < 8:
            error = "Password must be at least 8 characters."
        elif db.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone():
            error = "This email is already registered."

        if error:
            flash(error, "error")
            return render_template("register.html", name=name, email=email)

        # role is written directly, so nobody can register as admin
        cursor = db.execute("INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'user')",
                            (name, email, generate_password_hash(password)))
        db.commit()
        # Log the new user in straight away and start the setup
        session.clear()
        session.update(user_id=cursor.lastrowid, name=name, role="user")
        return redirect(url_for("start_hobbies"))

    return render_template("register.html")


FAILED_LOGINS = {}            # {ip address: [times of wrong passwords]} (kept in memory)
MAX_FAILED, BLOCK_SECONDS = 5, 600


def too_many_attempts(ip):
    recent = [t for t in FAILED_LOGINS.get(ip, []) if time.time() - t < BLOCK_SECONDS]
    FAILED_LOGINS[ip] = recent
    return len(recent) >= MAX_FAILED


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        # Slow down password guessing: 5 wrong tries from one address -> wait 10 minutes
        ip = request.headers.get("X-Real-IP", request.remote_addr or "?")
        if too_many_attempts(ip):
            flash("Too many wrong tries. Please wait 10 minutes and try again.", "error")
            return render_template("login.html", email=email), 429

        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

        # Same message for wrong email or wrong password (stops "user enumeration")
        if user is None or not check_password_hash(user["password_hash"], password):
            FAILED_LOGINS.setdefault(ip, []).append(time.time())
            flash("Wrong email or password.", "error")
            return render_template("login.html", email=email)
        FAILED_LOGINS.pop(ip, None)

        session.clear()
        session.update(user_id=user["id"], name=user["name"], role=user["role"])
        return redirect(url_for("index"))

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))


# ----------------------------------------------------------------------------
# Setup wizard: 1 hobbies -> 2 details -> 3 free time -> 4 plan
# (also used later to add a new hobby)
# ----------------------------------------------------------------------------

@app.route("/start", methods=["GET", "POST"])
@login_required
def start_hobbies():
    """Step 1: which hobbies? Several can be typed at once ("guitar, running")."""
    db = get_db()
    uid = user_id()
    current = db.execute("SELECT * FROM hobbies WHERE user_id = ? AND status IN ('draft', 'active') ORDER BY id",
                         (uid,)).fetchall()
    room = MAX_HOBBIES - len(current)

    if request.method == "POST":
        names = hobby_library.split_hobbies(request.form.get("hobbies", ""))
        taken = {h["name"].lower() for h in current}
        names = [n for n in names if n.lower() not in taken]
        if not names:
            flash("Type at least one new hobby.", "error")
            return redirect(url_for("start_hobbies"))
        if len(names) > room:
            flash(f"You can follow up to {MAX_HOBBIES} hobbies at a time, so we kept the first {room}.", "error")
            names = names[:room]
        for name in names:
            category, _ = hobby_library.find_category(name)
            start = today()
            db.execute(
                """INSERT INTO hobbies (user_id, name, category, activity_phrase, progress_phrase, level, goal,
                                        minutes_per_session, sessions_per_week, start_date, end_date, status)
                   VALUES (?, ?, ?, '', '', 'Beginner', ?, ?, 3, ?, ?, 'draft')""",
                (uid, name, category, hobby_library.goal_suggestions(name)[0], hobby_library.default_minutes(name),
                 start.isoformat(), (start + timedelta(days=27)).isoformat()),
            )
        db.commit()
        return redirect(url_for("start_details"))

    if room <= 0 and not hobbies_with(uid, "draft"):
        flash(f"You already follow {MAX_HOBBIES} hobbies. End one in your plan to add another.", "error")
        return redirect(url_for("plan_page"))
    return render_template("start_hobbies.html", current=current, room=room, step=1,
                           ideas=["Guitar", "Running", "Drawing", "Reading", "Yoga", "Coding", "Cooking",
                                  "Chess", "Photography", "Dance", "Swimming", "Spanish"])


@app.route("/start/details", methods=["GET", "POST"])
@login_required
def start_details():
    """Step 2: level, goal and time for each new hobby (sensible defaults already filled in)."""
    db = get_db()
    uid = user_id()
    drafts = hobbies_with(uid, "draft")
    if not drafts:
        return redirect(url_for("start_hobbies"))

    if request.method == "POST":
        try:
            weeks = int(request.form.get("weeks", 4))
        except ValueError:
            weeks = 4
        if weeks not in WEEK_OPTIONS:
            weeks = 4
        updates = []
        for h in drafts:
            level = request.form.get(f"level_{h['id']}", "")
            goal = " ".join(request.form.get(f"goal_{h['id']}", "").split())
            try:
                minutes = int(request.form.get(f"minutes_{h['id']}", 0))
                per_week = int(request.form.get(f"per_week_{h['id']}", 0))
            except ValueError:
                minutes = per_week = 0
            if level not in LEVELS or minutes not in MINUTE_OPTIONS or not 1 <= per_week <= 7:
                flash(f"Please choose a level, session length and days per week for {h['name']}.", "error")
                return redirect(url_for("start_details"))
            if not 3 <= len(goal) <= 120:
                flash(f"Please write a short goal for {h['name']} (3 to 120 characters).", "error")
                return redirect(url_for("start_details"))
            updates.append((h, level, goal, minutes, per_week))

        start = today()
        end = start + timedelta(days=weeks * 7 - 1)
        for h, level, goal, minutes, per_week in updates:
            # Personal words for the questions (AI if available, otherwise the hobby library)
            activity, progress = ai.hobby_words(h["name"], level, goal)
            db.execute(
                """UPDATE hobbies SET level = ?, goal = ?, minutes_per_session = ?, sessions_per_week = ?,
                          activity_phrase = ?, progress_phrase = ?, start_date = ?, end_date = ? WHERE id = ?""",
                (level, goal, minutes, per_week, activity, progress, start.isoformat(), end.isoformat(), h["id"]))
        # A new plan is needed for these hobbies
        db.execute("DELETE FROM sessions WHERE hobby_id IN (SELECT id FROM hobbies WHERE user_id = ? AND status = 'draft')",
                   (uid,))
        db.commit()
        return redirect(url_for("start_time"))

    weeks_now = (date.fromisoformat(drafts[0]["end_date"]) - date.fromisoformat(drafts[0]["start_date"])).days // 7 + 1
    return render_template("start_details.html", drafts=drafts, levels=LEVELS, minute_options=MINUTE_OPTIONS,
                           week_options=WEEK_OPTIONS, weeks=weeks_now if weeks_now in WEEK_OPTIONS else 4,
                           suggestions={h["id"]: hobby_library.goal_suggestions(h["name"]) for h in drafts}, step=2)


def read_time_grid():
    """Read the free-time grid: checkboxes named free_<weekday>_<block>."""
    slots = []
    for day in range(7):
        for key, label, start, end in TIME_BLOCKS:
            if request.form.get(f"free_{day}_{key}"):
                slots.append((day, start, end))
    return slots


def time_grid_state(uid):
    """{(weekday, block_key): True} for the blocks the user already chose."""
    chosen = {}
    rows = get_db().execute("SELECT * FROM free_slots WHERE user_id = ?", (uid,)).fetchall()
    for r in rows:
        for key, label, start, end in TIME_BLOCKS:
            if r["start_time"] == start:
                chosen[(r["weekday"], key)] = True
    return chosen


def save_time_grid(uid, slots):
    db = get_db()
    db.execute("DELETE FROM free_slots WHERE user_id = ?", (uid,))
    db.executemany("INSERT INTO free_slots (user_id, weekday, start_time, end_time) VALUES (?, ?, ?, ?)",
                   [(uid, d, s, e) for d, s, e in slots])


@app.route("/start/time", methods=["GET", "POST"])
@login_required
def start_time():
    """Step 3: when are you usually free? Tap blocks instead of typing times."""
    uid = user_id()
    if not hobbies_with(uid, "draft"):
        return redirect(url_for("start_hobbies"))
    if request.method == "POST":
        slots = read_time_grid()
        if not slots:
            flash("Pick at least one time when you're free.", "error")
            return redirect(url_for("start_time"))
        save_time_grid(uid, slots)
        get_db().execute("DELETE FROM sessions WHERE hobby_id IN (SELECT id FROM hobbies WHERE user_id = ? AND status = 'draft')",
                         (uid,))
        get_db().commit()
        return redirect(url_for("start_plan"))
    return render_template("start_time.html", blocks=TIME_BLOCKS, chosen=time_grid_state(uid), step=3)


def generate_draft_plan(uid):
    """Place sessions for every draft hobby in the free time, with a personal practice step each."""
    db = get_db()
    free_slots = db.execute("SELECT * FROM free_slots WHERE user_id = ?", (uid,)).fetchall()
    db.execute("DELETE FROM sessions WHERE hobby_id IN (SELECT id FROM hobbies WHERE user_id = ? AND status = 'draft')",
               (uid,))
    existing = [dict(r) for r in db.execute(
        "SELECT session_date, start_time, end_time FROM sessions WHERE user_id = ? AND session_date >= ? AND status = 'planned'",
        (uid, today().isoformat())).fetchall()]
    for hobby in hobbies_with(uid, "draft"):
        placed = scheduler.plan_sessions(free_slots, hobby, existing,
                                         date.fromisoformat(hobby["start_date"]), date.fromisoformat(hobby["end_date"]))
        steps = ai.session_plans(hobby, len(placed)) if placed else []
        db.executemany(
            """INSERT INTO sessions (hobby_id, user_id, session_date, start_time, end_time, plan_text)
               VALUES (?, ?, ?, ?, ?, ?)""",
            [(hobby["id"], uid, s["session_date"], s["start_time"], s["end_time"], step) for s, step in zip(placed, steps)])
    db.commit()


@app.route("/start/plan", methods=["GET", "POST"])
@login_required
def start_plan():
    """Step 4: show the plan; the user confirms it."""
    db = get_db()
    uid = user_id()
    drafts = hobbies_with(uid, "draft")
    if not drafts:
        return redirect(url_for("home"))

    if request.method == "POST":
        if request.form.get("action") == "regenerate":
            generate_draft_plan(uid)
            return redirect(url_for("start_plan"))
        new_sessions = db.execute(
            """SELECT sessions.* FROM sessions JOIN hobbies ON hobbies.id = sessions.hobby_id
               WHERE sessions.user_id = ? AND hobbies.status = 'draft'""", (uid,)).fetchall()
        db.execute("UPDATE hobbies SET status = 'active' WHERE user_id = ? AND status = 'draft'", (uid,))
        db.commit()
        add_calendar_events(uid, new_sessions)
        if checkup_due(uid):
            flash("Your plan is ready. Let's take your first check-in: it records your starting point.", "success")
            return redirect(url_for("checkin"))
        flash("Your plan is ready.", "success")
        return redirect(url_for("home"))

    has_sessions = db.execute("""SELECT 1 FROM sessions WHERE hobby_id IN
                                 (SELECT id FROM hobbies WHERE user_id = ? AND status = 'draft')""", (uid,)).fetchone()
    if not has_sessions:
        generate_draft_plan(uid)

    rows = db.execute(
        """SELECT sessions.*, hobbies.name AS hobby_name, hobbies.category AS hobby_category, hobbies.id AS hid FROM sessions
           JOIN hobbies ON hobbies.id = sessions.hobby_id
           WHERE sessions.user_id = ? AND hobbies.status = 'draft'
           ORDER BY session_date, start_time""", (uid,)).fetchall()
    # Group sessions by week for the page, and check whether every session fitted
    weeks = {}
    for r in rows:
        week_no = (date.fromisoformat(r["session_date"]) - date.fromisoformat(drafts[0]["start_date"])).days // 7 + 1
        weeks.setdefault(week_no, []).append(r)
    short = []
    for h in drafts:
        wanted = h["sessions_per_week"] * ((date.fromisoformat(h["end_date"]) - date.fromisoformat(h["start_date"])).days + 1) // 7
        got = sum(1 for r in rows if r["hid"] == h["id"])
        if got < wanted:
            short.append({"name": h["name"], "wanted": wanted, "got": got})
    return render_template("start_plan.html", weeks=weeks, drafts=drafts, short=short, step=4)


# ----------------------------------------------------------------------------
# Home: today at a glance
# ----------------------------------------------------------------------------

@app.route("/home")
@login_required
def home():
    uid = user_id()
    setup = next_steps_url(uid)
    if setup and not active_hobbies(uid) and not get_db().execute(
            "SELECT 1 FROM hobbies WHERE user_id = ? AND status = 'ended'", (uid,)).fetchone():
        return redirect(setup)

    db = get_db()
    day = today()
    valid = scoring.MIN_VALIDITY
    today_checkin = db.execute("SELECT * FROM checkins WHERE user_id = ? AND checkin_date = ?",
                               (uid, day.isoformat())).fetchone()
    week = db.execute(
        """SELECT AVG(happiness_index) AS happiness_index, AVG(happiness) AS happiness,
                  AVG(satisfaction) AS satisfaction, AVG(motivation) AS motivation, COUNT(*) AS n
           FROM checkins WHERE user_id = ? AND validity_score >= ? AND checkin_date >= ?""",
        (uid, valid, (day - timedelta(days=6)).isoformat())).fetchone()
    note_row = db.execute("""SELECT coach_note FROM checkins WHERE user_id = ? AND coach_note != ''
                             ORDER BY checkin_date DESC LIMIT 1""", (uid,)).fetchone()
    upcoming = db.execute(
        """SELECT sessions.*, hobbies.name AS hobby_name, hobbies.category AS hobby_category FROM sessions
           JOIN hobbies ON hobbies.id = sessions.hobby_id
           WHERE sessions.user_id = ? AND session_date > ? AND sessions.status = 'planned' AND hobbies.status = 'active'
           ORDER BY session_date, start_time LIMIT 3""", (uid, day.isoformat())).fetchall()
    latest_report = db.execute("SELECT * FROM reports WHERE user_id = ? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
    baseline = report_baseline(uid)

    # The last 7 days as faces: level 1 (low) ... 5 (high) from each day's index, None = no check-in
    by_date = {r["checkin_date"]: r["happiness_index"] for r in db.execute(
        "SELECT checkin_date, happiness_index FROM checkins WHERE user_id = ? AND validity_score >= ? AND checkin_date >= ?",
        (uid, valid, (day - timedelta(days=6)).isoformat()))}
    week_days = []
    for i in range(6, -1, -1):
        d = day - timedelta(days=i)
        value = by_date.get(d.isoformat())
        week_days.append({"label": WEEKDAYS[d.weekday()][:1], "today": i == 0, "value": value,
                          "level": None if value is None else min(5, int(value // 20) + 1)})
    hour = datetime.now().hour
    time_of_day = "morning" if hour < 12 else "day" if hour < 18 else "night"
    report_in = None
    if baseline and active_hobbies(uid):
        report_in = max(REPORT_AFTER_DAYS - (day - date.fromisoformat(baseline["taken_on"])).days, 0)

    return render_template(
        "home.html", today_checkin=today_checkin, week=week, streak=streak_of(uid),
        coach_note=note_row["coach_note"] if note_row else None, sessions=todays_sessions(uid, day.isoformat()),
        upcoming=upcoming, hobbies=active_hobbies(uid), checkup_due=checkup_due(uid),
        checkup_in=days_until_checkup(uid), report_in=report_in, latest_report=latest_report,
        follow=follow_through(uid, (day - timedelta(days=29)).isoformat(), day.isoformat())[2],
        setup_url=setup, today_text=day.isoformat(), week_days=week_days, time_of_day=time_of_day)


def trend_data(rows, start, end):
    """Turn check-in rows into lists for Chart.js, one entry per day (None = no check-in)."""
    by_date = {r["checkin_date"]: r for r in rows}
    labels, index, happiness, satisfaction, motivation = [], [], [], [], []
    day = start
    while day <= end:
        r = by_date.get(day.isoformat())
        labels.append(day.strftime("%d %b"))
        index.append(r["happiness_index"] if r else None)
        happiness.append(r["happiness"] if r else None)
        satisfaction.append(r["satisfaction"] if r else None)
        motivation.append(r["motivation"] if r else None)
        day += timedelta(days=1)
    return {"labels": labels, "index": index, "average": scoring.moving_average(index),
            "happiness": happiness, "satisfaction": satisfaction, "motivation": motivation}


@app.route("/api/trend")
@login_required
def api_trend():
    """JSON data for the home chart (last 30 days, reliable check-ins only)."""
    end = today()
    start = end - timedelta(days=29)
    rows = get_db().execute(
        "SELECT * FROM checkins WHERE user_id = ? AND validity_score >= ? AND checkin_date >= ?",
        (user_id(), scoring.MIN_VALIDITY, start.isoformat())).fetchall()
    return jsonify(trend_data(rows, start, end))


# ----------------------------------------------------------------------------
# Plan: hobbies and sessions, done / missed, rescheduling
# ----------------------------------------------------------------------------

@app.route("/plan")
@login_required
def plan_page():
    uid = user_id()
    db = get_db()
    day = today()
    cards = []
    for h in active_hobbies(uid):
        total = db.execute("SELECT COUNT(*) FROM sessions WHERE hobby_id = ? AND status != 'skipped'", (h["id"],)).fetchone()[0]
        done = db.execute("SELECT COUNT(*) FROM sessions WHERE hobby_id = ? AND status = 'done'", (h["id"],)).fetchone()[0]
        cards.append({"hobby": h, "total": total, "done": done,
                      "days_left": max((date.fromisoformat(h["end_date"]) - day).days, 0)})
    # This week and next week, plus older sessions that were never ticked
    rows = db.execute(
        """SELECT sessions.*, hobbies.name AS hobby_name, hobbies.category AS hobby_category FROM sessions
           JOIN hobbies ON hobbies.id = sessions.hobby_id
           WHERE sessions.user_id = ? AND hobbies.status = 'active' AND sessions.status != 'skipped'
             AND session_date BETWEEN ? AND ?
           ORDER BY session_date, start_time""",
        (uid, (day - timedelta(days=3)).isoformat(), (day + timedelta(days=13)).isoformat())).fetchall()
    days = {}
    for r in rows:
        days.setdefault(r["session_date"], []).append(r)
    has_drafts = bool(hobbies_with(uid, "draft"))
    ended = hobbies_with(uid, "ended")
    return render_template("plan.html", cards=cards, days=days, today_text=day.isoformat(),
                           can_add=len(cards) < MAX_HOBBIES, has_drafts=has_drafts, ended=ended,
                           setup_url=next_steps_url(uid))


def back_to(default="home"):
    """Go back to the page the button was on (only our own pages are allowed)."""
    target = request.form.get("next", default)
    return redirect(url_for(target if target in ("home", "plan_page") else default))


@app.route("/sessions/<int:session_id>/done", methods=["POST"])
@login_required
def mark_done(session_id):
    row = own_row("sessions", session_id)
    if row["status"] in ("planned", "missed") and row["session_date"] <= today().isoformat():
        get_db().execute("UPDATE sessions SET status = 'done' WHERE id = ?", (session_id,))
        get_db().commit()
        flash("Session done. Nice work.", "success")
    return back_to()


@app.route("/sessions/<int:session_id>/missed", methods=["POST"])
@login_required
def mark_missed(session_id):
    row = own_row("sessions", session_id)
    if row["status"] == "planned" and row["session_date"] <= today().isoformat():
        message = miss_and_reschedule(row)
        get_db().commit()
        flash(message, "success")
    return back_to()


def miss_and_reschedule(row):
    """Mark a session missed and move it to the next free slot (and in Google Calendar)."""
    db = get_db()
    uid = row["user_id"]
    db.execute("UPDATE sessions SET status = 'missed' WHERE id = ?", (row["id"],))
    hobby = db.execute("SELECT * FROM hobbies WHERE id = ?", (row["hobby_id"],)).fetchone()
    free_slots = db.execute("SELECT * FROM free_slots WHERE user_id = ?", (uid,)).fetchall()
    existing = [dict(r) for r in db.execute(
        """SELECT session_date, start_time, end_time FROM sessions
           WHERE user_id = ? AND status = 'planned' AND session_date > ?""", (uid, row["session_date"])).fetchall()]
    hobby_dates = {r["session_date"] for r in db.execute(
        "SELECT session_date FROM sessions WHERE hobby_id = ? AND status = 'planned'", (hobby["id"],)).fetchall()}

    after_day = max(date.fromisoformat(row["session_date"]), today())
    slot = scheduler.next_free_slot(free_slots, existing, after_day, date.fromisoformat(hobby["end_date"]),
                                    hobby["minutes_per_session"], hobby_dates)
    remove_calendar_events(uid, [row])
    if slot is None:
        db.execute("UPDATE sessions SET status = 'skipped' WHERE id = ?", (row["id"],))
        return f"{hobby['name']}: no free time left before the plan ends, so this session was skipped."

    cursor = db.execute(
        """INSERT INTO sessions (hobby_id, user_id, session_date, start_time, end_time, plan_text, rescheduled_from)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (hobby["id"], uid, slot["session_date"], slot["start_time"], slot["end_time"], row["plan_text"], row["id"]))
    new_row = db.execute("SELECT * FROM sessions WHERE id = ?", (cursor.lastrowid,)).fetchone()
    add_calendar_events(uid, [new_row])
    return f"{hobby['name']} moved to {nice_date(slot['session_date'])} at {slot['start_time']}."


@app.route("/hobbies/<int:hobby_id>/delete", methods=["POST"])
@login_required
def delete_hobby(hobby_id):
    """Remove a hobby that is still being set up (draft)."""
    hobby = own_row("hobbies", hobby_id)
    if hobby["status"] == "draft":
        get_db().execute("DELETE FROM hobbies WHERE id = ?", (hobby_id,))
        get_db().commit()
    if hobbies_with(user_id(), "draft"):
        return redirect(url_for("start_details"))
    return redirect(url_for("start_hobbies"))


@app.route("/hobbies/<int:hobby_id>/end", methods=["POST"])
@login_required
def end_hobby(hobby_id):
    """End a hobby early: remove its future sessions. The next check-in includes the check-up."""
    hobby = own_row("hobbies", hobby_id)
    if hobby["status"] != "active":
        abort(400)
    db = get_db()
    day = today().isoformat()
    future = db.execute("SELECT * FROM sessions WHERE hobby_id = ? AND session_date > ? AND status = 'planned'",
                        (hobby_id, day)).fetchall()
    remove_calendar_events(user_id(), future)
    db.execute("DELETE FROM sessions WHERE hobby_id = ? AND session_date > ? AND status = 'planned'", (hobby_id, day))
    db.execute("UPDATE hobbies SET end_date = ? WHERE id = ?", (day, hobby_id))
    db.commit()
    flash(f"{hobby['name']} ended. Your next check-in includes a short check-up so we can make your report.", "success")
    return redirect(url_for("plan_page"))


# ----------------------------------------------------------------------------
# Daily check-in (+ the 2-week check-up when it is due)
# ----------------------------------------------------------------------------

def read_answers(all_questions):
    """Read answers and timings from the form and check them on the server.

    Returns (answers, seconds, error). Follow-up questions are only required if shown.
    """
    answers, seconds = {}, {}
    for q in all_questions:
        raw = request.form.get(q["key"], "").strip()
        if raw == "":
            continue
        try:
            value = int(raw)
        except ValueError:
            return answers, seconds, "Answers must be numbers."
        if value not in [v for v, _ in q["options"]]:
            return answers, seconds, "One of the answers is not a valid option."
        answers[q["key"]] = value
        try:
            seconds[q["key"]] = min(max(float(request.form.get("t__" + q["key"], 0)), 0), 600)
        except ValueError:
            seconds[q["key"]] = 0
    missing = [q for q in Q.visible(all_questions, answers) if q["key"] not in answers]
    if missing:
        return answers, seconds, "Please answer every question."
    # Throw away answers to follow-up questions that should not have been shown
    shown_keys = {q["key"] for q in Q.visible(all_questions, answers)}
    answers = {k: v for k, v in answers.items() if k in shown_keys}
    return answers, seconds, None


def coach_facts(uid, scores, sessions_today, answers):
    """Numbers (no personal details) given to the AI coach."""
    db = get_db()
    day = today()
    prev = db.execute("""SELECT AVG(happiness_index) FROM checkins WHERE user_id = ? AND validity_score >= ?
                         AND checkin_date BETWEEN ? AND ?""",
                      (uid, scoring.MIN_VALIDITY, (day - timedelta(days=7)).isoformat(),
                       (day - timedelta(days=1)).isoformat())).fetchone()[0]
    lifts = []
    for h in active_hobbies(uid):
        lift = hobby_lift(uid, h["id"], (day - timedelta(days=30)).isoformat(), day.isoformat())
        if lift is not None:
            lifts.append({"hobby": h["name"], "points": lift})
    return {
        "today": scores["happiness_index"], "week_avg": round(prev, 1) if prev else None,
        "happiness": scores["happiness"], "satisfaction": scores["satisfaction"], "motivation": scores["motivation"],
        "streak": streak_of(uid),
        "sessions_today": [{"hobby": s["hobby_name"],
                            "did_it": {2: "yes", 1: "partly", 0: "no"}.get(answers.get(f"T-DONE__{s['hobby_id']}"), "not answered")}
                           for s in sessions_today],
        "missed_today": any(answers.get(f"T-DONE__{s['hobby_id']}") == 0 for s in sessions_today),
        "best_lift": max(lifts, key=lambda x: x["points"]) if lifts else None,
    }


@app.route("/checkin", methods=["GET", "POST"])
@login_required
def checkin():
    uid = user_id()
    db = get_db()
    day = today()
    hobbies_now = active_hobbies(uid)
    if not hobbies_now:
        return redirect(next_steps_url(uid) or url_for("start_hobbies"))

    existing = db.execute("SELECT * FROM checkins WHERE user_id = ? AND checkin_date = ?",
                          (uid, day.isoformat())).fetchone()
    with_checkup = checkup_due(uid)
    # One check-in per day. A second try is allowed only if the first was not reliable.
    if existing and not with_checkup and (existing["validity_score"] >= scoring.MIN_VALIDITY or existing["attempt"] >= 2):
        flash("You've already checked in today. See you tomorrow.", "success")
        return redirect(url_for("home"))
    daily_done = existing is not None and (existing["validity_score"] >= scoring.MIN_VALIDITY or existing["attempt"] >= 2)

    sessions_today = todays_sessions(uid, day.isoformat())
    status_by_hobby = {s["hobby_id"]: s["status"] for s in sessions_today}
    next_row = db.execute(
        """SELECT hobbies.* FROM sessions JOIN hobbies ON hobbies.id = sessions.hobby_id
           WHERE sessions.user_id = ? AND session_date > ? AND sessions.status = 'planned' AND hobbies.status = 'active'
           ORDER BY session_date, start_time LIMIT 1""", (uid, day.isoformat())).fetchone()
    daily_qs = [] if daily_done else Q.build_daily(hobbies_now, set(status_by_hobby), next_row or hobbies_now[0], day.toordinal())
    checkup_qs = Q.build_checkup(hobbies_now) if with_checkup else []

    if request.method == "POST":
        answers, seconds, error = read_answers(daily_qs + checkup_qs)
        if error:
            flash(error, "error")
            return redirect(url_for("checkin"))

        messages, report_id = [], None
        # --- the daily part ---
        if daily_qs:
            d_answers = {k: v for k, v in answers.items() if k in {q["key"] for q in daily_qs}}
            scores = scoring.score_daily(d_answers, daily_qs)
            validity, problems = scoring.check_validity(d_answers, daily_qs, seconds, {"session_status": status_by_hobby})
            attempt = 1
            if existing:
                delete_checkin(db, existing["id"])
                attempt = 2
            checkin_id = save_checkin(db, uid, day.isoformat(), scores, validity, problems, daily_qs,
                                      d_answers, seconds, attempt)
            # "Did you do it?" updates sessions that were not ticked yet; "No" reschedules them
            for s in sessions_today:
                did_it = d_answers.get(f"T-DONE__{s['hobby_id']}")
                if s["status"] == "planned" and did_it is not None:
                    if did_it >= 1:
                        db.execute("UPDATE sessions SET status = 'done' WHERE id = ?", (s["id"],))
                    else:
                        messages.append(miss_and_reschedule(s))
            if validity >= scoring.MIN_VALIDITY:
                note = ai.coach_note(coach_facts(uid, scores, sessions_today, d_answers))
                db.execute("UPDATE checkins SET coach_note = ? WHERE id = ?", (note, checkin_id))
            db.commit()
            if validity < scoring.MIN_VALIDITY:
                flash("Some answers didn't pass our quality checks (" +
                      ", ".join(scoring.VALIDITY_LABELS[p].lower() for p in problems) +
                      "), so today won't be counted." + (" You can try once more, slowly." if attempt == 1 else ""),
                      "error")

        # --- the 2-week check-up part ---
        if checkup_qs:
            c_answers = {k: v for k, v in answers.items() if k in {q["key"] for q in checkup_qs}}
            c_scores = scoring.score_checkup(c_answers, checkup_qs, hobbies_now)
            daily = [r["happiness"] for r in db.execute(
                """SELECT happiness FROM checkins WHERE user_id = ? AND validity_score >= ? AND checkin_date >= ?""",
                (uid, scoring.MIN_VALIDITY, (day - timedelta(days=14)).isoformat()))]
            c_validity, c_problems = scoring.check_validity(c_answers, checkup_qs, seconds, {"daily_happiness": daily})
            baseline = report_baseline(uid)
            checkup_id = save_checkup(db, uid, day.isoformat(), c_scores, c_validity, c_problems, checkup_qs,
                                      c_answers, seconds)
            db.commit()
            if c_validity < scoring.MIN_VALIDITY:
                flash("Your check-up answers didn't pass our quality checks, so we'll ask again tomorrow.", "error")
            elif baseline is not None:
                days = (day - date.fromisoformat(baseline["taken_on"])).days
                plan_ended = any(h["end_date"] <= day.isoformat() for h in hobbies_now)
                if days >= REPORT_AFTER_DAYS or (plan_ended and days >= 7):
                    report_id = create_report(uid, baseline, checkup_id)
                db.execute("UPDATE hobbies SET status = 'ended' WHERE user_id = ? AND status = 'active' AND end_date <= ?",
                           (uid, day.isoformat()))
                db.commit()

        for m in messages:
            flash(m, "success")
        if report_id:
            flash("Your report is ready.", "success")
            return redirect(url_for("report_detail", report_id=report_id))
        retry = db.execute("SELECT validity_score, attempt FROM checkins WHERE user_id = ? AND checkin_date = ?",
                           (uid, day.isoformat())).fetchone()
        if retry and retry["validity_score"] < scoring.MIN_VALIDITY and retry["attempt"] == 1:
            return redirect(url_for("checkin"))
        return redirect(url_for("home", done=1))

    return render_template("checkin.html", questions=daily_qs + checkup_qs, with_checkup=with_checkup,
                           daily_count=len(daily_qs), checkup_count=len(checkup_qs),
                           first_checkup=latest_checkup(uid) is None)


# ----------------------------------------------------------------------------
# Reports (Before vs After)
# ----------------------------------------------------------------------------

DIMENSIONS = [("happiness_index", "Happiness Index"), ("happiness", "Happiness"),
              ("satisfaction", "Satisfaction"), ("motivation", "Motivation")]


def avg(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 1) if values else None


def report_data(uid, before, after):
    """Everything shown on a report page, calculated from the database."""
    db = get_db()
    valid = scoring.MIN_VALIDITY
    start, end = before["taken_on"], after["taken_on"]
    both_ok = before["validity_score"] >= valid and after["validity_score"] >= valid

    dimensions = [{"key": k, "label": label, "before": before[k], "after": after[k],
                   "change": round(after[k] - before[k], 1), "verdict": scoring.change_label(before[k], after[k], both_ok)}
                  for k, label in DIMENSIONS]

    # Journey: Before, the check-ups in between, After
    journey = db.execute("""SELECT taken_on, happiness_index FROM checkups WHERE user_id = ? AND validity_score >= ?
                            AND taken_on BETWEEN ? AND ? ORDER BY taken_on""", (uid, valid, start, end)).fetchall()

    checkins = db.execute("""SELECT * FROM checkins WHERE user_id = ? AND checkin_date > ? AND checkin_date <= ?
                             ORDER BY checkin_date""", (uid, start, end)).fetchall()
    reliable = [c for c in checkins if c["validity_score"] >= valid]
    days = (date.fromisoformat(end) - date.fromisoformat(start)).days

    # Per hobby
    hobbies = []
    for h in db.execute("""SELECT * FROM hobbies WHERE user_id = ? AND status != 'draft'
                           AND start_date <= ? AND end_date >= ? ORDER BY id""", (uid, end, start)).fetchall():
        b = db.execute("SELECT * FROM hobby_scores WHERE source_type = 'checkup' AND source_id = ? AND hobby_id = ?",
                       (before["id"], h["id"])).fetchone()
        a = db.execute("SELECT * FROM hobby_scores WHERE source_type = 'checkup' AND source_id = ? AND hobby_id = ?",
                       (after["id"], h["id"])).fetchone()
        enjoyment = db.execute(
            """SELECT AVG(hobby_scores.happiness) FROM hobby_scores JOIN checkins ON checkins.id = hobby_scores.source_id
               WHERE hobby_scores.source_type = 'checkin' AND hobby_scores.hobby_id = ? AND checkins.validity_score >= ?
                 AND checkins.checkin_date > ? AND checkins.checkin_date <= ?""", (h["id"], valid, start, end)).fetchone()[0]
        done, counted, pct = follow_through(uid, start, end, h["id"])
        hobbies.append({"id": h["id"], "name": h["name"], "category": h["category"], "goal": h["goal"], "per_week": h["sessions_per_week"],
                        "done": done, "planned": counted, "follow": pct,
                        "enjoyment": round(enjoyment) if enjoyment is not None else None,
                        "lift": hobby_lift(uid, h["id"], start, end),
                        "progress_before": b["satisfaction"] if b else None, "progress_after": a["satisfaction"] if a else None,
                        "motivation_before": b["motivation"] if b else None, "motivation_after": a["motivation"] if a else None})

    # Patterns: best day of the week
    by_weekday = {}
    for c in reliable:
        by_weekday.setdefault(date.fromisoformat(c["checkin_date"]).weekday(), []).append(c["happiness_index"])
    weekday_avgs = {d: avg(v) for d, v in by_weekday.items() if len(v) >= 2}
    best_weekday = max(weekday_avgs, key=weekday_avgs.get) if weekday_avgs else None

    # Longest streak in the period
    dates = sorted(date.fromisoformat(c["checkin_date"]) for c in checkins)
    longest = run = 0
    for i, d in enumerate(dates):
        run = run + 1 if i and (d - dates[i - 1]).days == 1 else 1
        longest = max(longest, run)

    done, counted, follow = follow_through(uid, start, end)
    lifts = [h for h in hobbies if h["lift"] is not None]
    best_lift = max(lifts, key=lambda h: h["lift"]) if lifts else None
    return {
        "start": start, "end": end, "days": days, "before": before, "after": after, "both_ok": both_ok,
        "dimensions": dimensions, "journey": journey, "hobbies": hobbies,
        "checkins": len(checkins), "reliable": len(reliable), "consistency": round(len(checkins) / days * 100) if days else 0,
        "longest_streak": longest, "sessions_done": done, "sessions_planned": counted, "follow": follow,
        "first_week": avg([c["happiness_index"] for c in reliable[:7]]),
        "last_week": avg([c["happiness_index"] for c in reliable[-7:]]),
        "best": max(reliable, key=lambda c: c["happiness_index"], default=None),
        "worst": min(reliable, key=lambda c: c["happiness_index"], default=None),
        "best_weekday": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"][best_weekday]
                        if best_weekday is not None else None,
        "weekday_avgs": [weekday_avgs.get(d) for d in range(7)],
        "best_lift": {"hobby": best_lift["name"], "points": best_lift["lift"]} if best_lift else None,
        "trend": trend_data(reliable, date.fromisoformat(start), date.fromisoformat(end)),
    }


def create_report(uid, before, after_id):
    """Save a new report comparing the Before check-up with the new After check-up."""
    db = get_db()
    after = db.execute("SELECT * FROM checkups WHERE id = ?", (after_id,)).fetchone()
    n = report_data(uid, before, after)
    facts = {  # only numbers and hobby names go to the AI
        "before": before["happiness_index"], "after": after["happiness_index"],
        "index_change": round(after["happiness_index"] - before["happiness_index"], 1),
        "dimensions": {d["label"]: {"before": d["before"], "after": d["after"], "verdict": d["verdict"]} for d in n["dimensions"]},
        "follow_through": n["follow"], "checkins": n["checkins"], "days": n["days"],
        "best_weekday": n["best_weekday"], "best_lift": n["best_lift"],
        "hobbies": [{"name": h["name"], "follow": h["follow"], "per_week": h["per_week"], "enjoyment": h["enjoyment"],
                     "lift": h["lift"], "progress_before": h["progress_before"], "progress_after": h["progress_after"]}
                    for h in n["hobbies"]],
    }
    story = ai.report_story(facts)
    cursor = db.execute(
        """INSERT INTO reports (user_id, before_id, after_id, period_start, period_end, summary, tips)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        (uid, before["id"], after_id, n["start"], n["end"], story["summary"], json.dumps(story["tips"])))
    return cursor.lastrowid


@app.route("/reports")
@login_required
def reports():
    rows = get_db().execute(
        """SELECT reports.*, b.happiness_index AS before_index, a.happiness_index AS after_index
           FROM reports JOIN checkups b ON b.id = reports.before_id JOIN checkups a ON a.id = reports.after_id
           WHERE reports.user_id = ? ORDER BY reports.id DESC""", (user_id(),)).fetchall()
    baseline = report_baseline(user_id())
    next_in = None
    if baseline and active_hobbies(user_id()):
        next_in = max(REPORT_AFTER_DAYS - (today() - date.fromisoformat(baseline["taken_on"])).days, 0)
    return render_template("reports.html", reports=rows, next_in=next_in)


@app.route("/reports/<int:report_id>")
@login_required
def report_detail(report_id):
    report = own_row("reports", report_id)
    db = get_db()
    before = db.execute("SELECT * FROM checkups WHERE id = ?", (report["before_id"],)).fetchone()
    after = db.execute("SELECT * FROM checkups WHERE id = ?", (report["after_id"],)).fetchone()
    return render_template("report_detail.html", report=report, tips=json.loads(report["tips"]),
                           n=report_data(user_id(), before, after))


# ----------------------------------------------------------------------------
# Settings: profile, free time, Google Calendar
# ----------------------------------------------------------------------------

@app.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    db = get_db()
    uid = user_id()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        age_group = request.form.get("age_group", "")
        occupation = request.form.get("occupation", "")
        slots = read_time_grid()
        if not 1 <= len(name) <= 60:
            flash("Please enter your name.", "error")
        elif (age_group and age_group not in AGE_GROUPS) or (occupation and occupation not in OCCUPATIONS):
            flash("Please choose from the list.", "error")
        elif not slots:
            flash("Pick at least one time when you're free.", "error")
        else:
            db.execute("UPDATE users SET name = ?, age_group = ?, occupation = ? WHERE id = ?",
                       (name, age_group or None, occupation or None, uid))
            save_time_grid(uid, slots)
            db.commit()
            session["name"] = name
            flash("Settings saved. New free time is used for new and rescheduled sessions.", "success")
        return redirect(url_for("settings"))

    user = db.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
    return render_template("settings.html", user=user, blocks=TIME_BLOCKS, chosen=time_grid_state(uid),
                           age_groups=AGE_GROUPS, occupations=OCCUPATIONS,
                           calendar_ready=calendar_sync.is_configured(),
                           calendar_connected=db.execute("SELECT 1 FROM google_tokens WHERE user_id = ?", (uid,)).fetchone())


# ----------------------------------------------------------------------------
# Google Calendar
# ----------------------------------------------------------------------------

def calendar_for(uid):
    """A Google Calendar connection for this user, or None if not connected."""
    db = get_db()
    row = db.execute("SELECT token_json FROM google_tokens WHERE user_id = ?", (uid,)).fetchone()
    if row is None or not calendar_sync.is_configured():
        return None
    service, new_token = calendar_sync.calendar_service(row["token_json"])
    if new_token != row["token_json"]:
        db.execute("UPDATE google_tokens SET token_json = ? WHERE user_id = ?", (new_token, uid))
    return service


def add_calendar_events(uid, session_rows):
    """Add sessions to Google Calendar (does nothing if the user didn't connect it)."""
    try:
        service = calendar_for(uid)
        if service is None:
            return
        db = get_db()
        for s in session_rows:
            if s["calendar_event_id"] or s["session_date"] < today().isoformat():
                continue
            hobby = db.execute("SELECT name FROM hobbies WHERE id = ?", (s["hobby_id"],)).fetchone()
            event_id = calendar_sync.create_event(service, hobby["name"], s)
            db.execute("UPDATE sessions SET calendar_event_id = ? WHERE id = ?", (event_id, s["id"]))
        db.commit()
    except Exception as error:
        print("Calendar error:", error)
        flash("Could not update Google Calendar right now. Your plan is still saved here.", "error")


def remove_calendar_events(uid, session_rows):
    """Delete events of sessions that were missed or removed."""
    try:
        service = calendar_for(uid)
        if service is None:
            return
        for s in session_rows:
            if s["calendar_event_id"]:
                calendar_sync.delete_event(service, s["calendar_event_id"])
                get_db().execute("UPDATE sessions SET calendar_event_id = NULL WHERE id = ?", (s["id"],))
    except Exception as error:
        print("Calendar error:", error)


@app.route("/calendar/connect")
@login_required
def calendar_connect():
    if not calendar_sync.is_configured():
        flash("Google Calendar is not set up yet (client_secret.json is missing). See the README.", "error")
        return redirect(url_for("settings"))
    url, state, verifier = calendar_sync.start_sign_in(url_for("calendar_callback", _external=True))
    session["oauth_state"] = state
    session["oauth_verifier"] = verifier
    return redirect(url)


@app.route("/calendar/callback")
@login_required
def calendar_callback():
    # The state must match what we sent, otherwise someone else started this sign-in
    if request.args.get("state") != session.pop("oauth_state", None) or "error" in request.args:
        flash("Google Calendar was not connected.", "error")
        return redirect(url_for("settings"))
    try:
        token = calendar_sync.finish_sign_in(url_for("calendar_callback", _external=True),
                                             request.args["state"], session.pop("oauth_verifier", None), request.url)
    except Exception as error:
        print("Calendar sign-in error:", error)
        flash("Google sign-in failed. Is your Gmail added as a test user?", "error")
        return redirect(url_for("settings"))

    db = get_db()
    db.execute("INSERT OR REPLACE INTO google_tokens (user_id, token_json) VALUES (?, ?)", (user_id(), token))
    db.commit()
    future = db.execute("""SELECT * FROM sessions WHERE user_id = ? AND status = 'planned' AND session_date >= ?
                           AND hobby_id IN (SELECT id FROM hobbies WHERE status = 'active')""",
                        (user_id(), today().isoformat())).fetchall()
    add_calendar_events(user_id(), future)
    flash(f"Google Calendar connected. {len(future)} upcoming sessions added.", "success")
    return redirect(url_for("settings"))


@app.route("/calendar/disconnect", methods=["POST"])
@login_required
def calendar_disconnect():
    db = get_db()
    db.execute("DELETE FROM google_tokens WHERE user_id = ?", (user_id(),))
    db.execute("UPDATE sessions SET calendar_event_id = NULL WHERE user_id = ?", (user_id(),))
    db.commit()
    flash("Google Calendar disconnected. Events already added stay in your calendar.", "success")
    return redirect(url_for("settings"))


# ----------------------------------------------------------------------------
# Admin panel
# ----------------------------------------------------------------------------

@app.route("/admin")
@admin_required
def admin_dashboard():
    db = get_db()
    day = today()
    start = day - timedelta(days=29)
    totals = {
        "users": db.execute("SELECT COUNT(*) FROM users WHERE role = 'user'").fetchone()[0],
        "active_hobbies": db.execute("SELECT COUNT(*) FROM hobbies WHERE status = 'active'").fetchone()[0],
        "checkins_today": db.execute("SELECT COUNT(*) FROM checkins WHERE checkin_date = ?", (day.isoformat(),)).fetchone()[0],
        "reports": db.execute("SELECT COUNT(*) FROM reports").fetchone()[0],
    }
    # Average index per day across ALL users (no names: anonymous)
    rows = db.execute(
        """SELECT checkin_date, AVG(happiness_index) AS happiness_index, AVG(happiness) AS happiness,
                  AVG(satisfaction) AS satisfaction, AVG(motivation) AS motivation
           FROM checkins WHERE validity_score >= ? AND checkin_date >= ? GROUP BY checkin_date""",
        (scoring.MIN_VALIDITY, start.isoformat())).fetchall()
    validity_counts = db.execute(
        """SELECT SUM(validity_score >= ?) AS reliable, SUM(validity_score >= ? AND validity_score < ?) AS caution,
                  SUM(validity_score < ?) AS unreliable FROM checkins""",
        (scoring.RELIABLE, scoring.MIN_VALIDITY, scoring.RELIABLE, scoring.MIN_VALIDITY)).fetchone()
    return render_template("admin.html", totals=totals, trend=trend_data(rows, start, day), validity_counts=validity_counts)


@app.route("/admin/validity")
@admin_required
def admin_validity():
    rows = get_db().execute(
        """SELECT 'Check-in' AS kind, user_id, checkin_date AS day, validity_score, validity_notes, total_seconds
           FROM checkins WHERE validity_score < ?
           UNION ALL
           SELECT 'Check-up', user_id, taken_on, validity_score, validity_notes, total_seconds
           FROM checkups WHERE validity_score < ?
           ORDER BY day DESC LIMIT 100""", (scoring.RELIABLE, scoring.RELIABLE)).fetchall()
    return render_template("admin_validity.html", rows=rows)


@app.route("/admin/questions")
@admin_required
def admin_questions():
    example = {"id": 0, "name": "Guitar", "activity_phrase": "practising chord changes",
               "progress_phrase": "your chord changes and strumming"}
    return render_template("admin_questions.html", daily=Q.build_daily([example], {0}, example, 4),
                           checkup=Q.build_checkup([example]))


# ----------------------------------------------------------------------------
# Error pages
# ----------------------------------------------------------------------------

@app.errorhandler(404)
def not_found(error):
    return render_template("error.html", code=404, message="This page does not exist."), 404


@app.errorhandler(500)
def server_error(error):
    return render_template("error.html", code=500,
                           message="Something went wrong on our side. Please try again in a moment."), 500


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400,
                           message="Something was wrong with that request. Please go back and try again."), 400


if __name__ == "__main__":
    # debug=True only on our own laptop: it shows detailed errors and reloads on code changes
    app.run(debug=True, port=8000)
