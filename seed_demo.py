"""
seed_demo.py: fills the database with DEMO data so the website has something to show.

!! It RESETS the database first (all old data is deleted). !!

3 made-up users:
  1. Aarav - guitar + running, 6-week plan, 30 days in, gets happier -> has a 4-week report
  2. Meera - painting, 4-week plan just finished, stays about the same -> has a report
  3. Rohan - chess, 16 days in, some careless answers               -> shows the honesty checks
  4. Riya  - THE SHOWCASE ACCOUNT: guitar + yoga + drawing, 8 weeks of daily check-ins,
             5 two-week check-ups and 2 reports; her 10-week plan is still running

Plus 5 TEST SCENARIOS (emails end in @scenario.izenthri). Each is a complete 4-week plan,
from setup to the final Before/After report (made today). They are exported, entry by entry,
to docs/test-scenarios.pdf by export_scenarios_pdf.py.

The answers come from a small "mood" model and then go through the SAME question builders,
scoring and validity code as real users, so every number is calculated exactly like real data.
Nobody has checked in TODAY, so you can try the check-in yourself during a demo.

Run:   python seed_demo.py
Log in with any demo email below. The password is DEMO_PASSWORD from your .env file.
"""

import os
import random
from datetime import date, timedelta

from werkzeug.security import generate_password_hash

import hobby_library
import questions as Q
import scoring
from app import app, create_report
from database import get_db, init_db, save_checkin, save_checkup
from scheduler import plan_sessions

DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "izenthri-demo")
rng = random.Random(13)   # fixed seed (Group 13) -> the same demo data every time

# Free-time blocks used by the demo users (same blocks as the website offers)
EVENING, MORNING, NIGHT = ("18:00", "20:00"), ("07:00", "09:00"), ("21:00", "23:00")

DEMO_USERS = [
    {
        "name": "Aarav Demo", "email": "aarav@demo.izenthri", "age_group": "18-24", "occupation": "Student",
        "slots": [(d, *EVENING) for d in range(5)] + [(5, *MORNING), (6, *MORNING), (2, *MORNING)],
        "hobbies": [("Guitar", "Beginner", "Play 3 full songs without stopping", 30, 4),
                    ("Running", "Beginner", "Run 5 km without stopping", 30, 3)],
        "days_ago": 30, "weeks": 6,
        "mood_start": 0.42, "mood_end": 0.64, "done_chance": 0.85, "careless_days": [11],
        "lift": {"Running": 0.10, "Guitar": 0.05},     # how much a done session lifts the day
    },
    {
        "name": "Meera Demo", "email": "meera@demo.izenthri", "age_group": "25-34", "occupation": "Working",
        "slots": [(1, *EVENING), (3, *EVENING), (5, *MORNING), (6, *EVENING)],
        "hobbies": [("Painting", "Intermediate", "Finish one complete artwork a week", 45, 3)],
        "days_ago": 28, "weeks": 4,
        "mood_start": 0.55, "mood_end": 0.50, "done_chance": 0.6, "careless_days": [],
        "lift": {"Painting": 0.03},
    },
    {
        "name": "Rohan Demo", "email": "rohan@demo.izenthri", "age_group": "18-24", "occupation": "Student",
        "slots": [(0, *NIGHT), (2, *NIGHT), (4, *NIGHT), (6, *MORNING)],
        "hobbies": [("Chess", "Intermediate", "Reach 1200 rating online", 40, 4)],
        "days_ago": 16, "weeks": 4,
        "mood_start": 0.50, "mood_end": 0.60, "done_chance": 0.7, "careless_days": [3, 7, 10, 13],
        "lift": {"Chess": 0.06},
    },
    {
        "name": "Riya Demo", "email": "riya@demo.izenthri", "age_group": "18-24", "occupation": "Student",
        "slots": [(d, *EVENING) for d in range(5)] + [(d, *MORNING) for d in range(7)] + [(5, *NIGHT), (6, *NIGHT)],
        "hobbies": [("Guitar", "Beginner", "Play 3 full songs without stopping", 30, 3),
                    ("Yoga", "Beginner", "Do 5 rounds of Surya Namaskar every morning", 20, 4),
                    ("Drawing", "Beginner", "Draw a realistic portrait", 40, 2)],
        "days_ago": 56, "weeks": 10,
        "mood_start": 0.36, "mood_end": 0.70, "done_chance": 0.8, "careless_days": [19, 40],
        "lift": {"Yoga": 0.09, "Guitar": 0.05, "Drawing": 0.03},
        "note": "On days you do Yoga, you rate your day about 10 points higher. A short morning flow is worth keeping.",
    },
]

# ----------------------------------------------------------------------------
# 5 complete test scenarios (4-week plan, ends with the final report today)
#   path: mood over the plan as (fraction of the plan, mood) points, e.g. a dip in the middle
# ----------------------------------------------------------------------------
SCENARIOS = [
    {
        "name": "Ananya Sharma", "email": "ananya@scenario.izenthri", "age_group": "18-24", "occupation": "Student",
        "title": "1. The steady improver",
        "story": "A student who picks two calming hobbies, follows the plan most days and gradually feels better. "
                 "Expected result: a meaningful improvement in the Happiness Index.",
        "slots": [(d, *EVENING) for d in range(5)] + [(d, *MORNING) for d in range(7)],
        "hobbies": [("Guitar", "Beginner", "Play 3 full songs without stopping", 30, 3),
                    ("Yoga", "Beginner", "Do 5 rounds of Surya Namaskar every morning", 20, 4)],
        "days_ago": 28, "weeks": 4, "path": [(0, 0.38), (0.5, 0.52), (1, 0.70)],
        "done_chance": 0.88, "careless_days": [], "lift": {"Yoga": 0.08, "Guitar": 0.05},
        "note": "On days you do Yoga, you rate your day about 9 points higher. A short morning flow is worth keeping.",
    },
    {
        "name": "Kabir Mehta", "email": "kabir@scenario.izenthri", "age_group": "25-34", "occupation": "Working",
        "title": "2. No real change",
        "story": "A working professional who reads regularly but whose well-being stays about the same. "
                 "Expected result: 'No clear change' (difference smaller than 10 points).",
        "slots": [(d, *NIGHT) for d in range(7)],
        "hobbies": [("Reading", "Intermediate", "Finish 2 books this month", 30, 4)],
        "days_ago": 28, "weeks": 4, "path": [(0, 0.54), (1, 0.55)],
        "done_chance": 0.72, "careless_days": [], "lift": {"Reading": 0.02},
    },
    {
        "name": "Sneha Kulkarni", "email": "sneha@scenario.izenthri", "age_group": "18-24", "occupation": "Student",
        "title": "3. Overcommitted and declining",
        "story": "A student who signs up for three demanding hobbies, five days a week each, with little free time. "
                 "She misses most sessions and feels worse. Expected result: a meaningful decrease in every part of the "
                 "index and low follow-through (well under half of the sessions done).",
        "slots": [(d, *EVENING) for d in range(5)] + [(5, *MORNING)],
        "hobbies": [("Running", "Beginner", "Run 5 km without stopping", 45, 5),
                    ("Coding", "Beginner", "Build one small project", 60, 5),
                    ("Painting", "Beginner", "Finish one complete artwork a week", 45, 4)],
        "days_ago": 28, "weeks": 4, "path": [(0, 0.60), (1, 0.40)],
        "done_chance": 0.26, "careless_days": [], "lift": {"Running": 0.02, "Coding": 0.0, "Painting": 0.02},
        "note": "Missed a session today? That's okay. We've moved it to your next free slot, so just show up for that one.",
    },
    {
        "name": "Vikram Rao", "email": "vikram@scenario.izenthri", "age_group": "18-24", "occupation": "Student",
        "title": "4. The careless answerer",
        "story": "A user who often rushes through the daily check-in (same answer everywhere, under a second per "
                 "question). Expected result: the honesty checks flag those days, they are left out of the chart and "
                 "report, and the admin 'Answer quality' page lists them.",
        "slots": [(0, *EVENING), (2, *EVENING), (4, *EVENING), (5, *MORNING), (6, *MORNING)],
        "hobbies": [("Gym", "Intermediate", "Do 20 push-ups in a row", 45, 4)],
        "days_ago": 28, "weeks": 4, "path": [(0, 0.48), (1, 0.60)],
        "done_chance": 0.7, "careless_days": [i for i in range(2, 28) if i % 3 == 2], "lift": {"Gym": 0.05},
    },
    {
        "name": "Priya Nair", "email": "priya@scenario.izenthri", "age_group": "25-34", "occupation": "Working",
        "title": "5. Dip, then recovery",
        "story": "A user who has a stressful middle of the month (exams/deadlines), skips sessions, then gets back "
                 "on track. Expected result: the 2-week check-up is LOWER than the start, the final one is higher, "
                 "so the journey graphic shows a valley.",
        "slots": [(d, *EVENING) for d in range(5)] + [(5, *MORNING), (6, *MORNING), (6, *EVENING)],
        "hobbies": [("Cooking", "Beginner", "Cook 10 new dishes", 45, 3),
                    ("Photography", "Beginner", "Take 10 photos I'm proud of", 40, 2)],
        "days_ago": 28, "weeks": 4, "path": [(0, 0.50), (0.45, 0.30), (0.6, 0.38), (1, 0.70)],
        "done_chance": 0.75, "careless_days": [], "lift": {"Cooking": 0.06, "Photography": 0.05},
        "dip": (0.3, 0.6),            # during this part of the plan she does far fewer sessions
    },
]


# ----------------------------------------------------------------------------
# Making up answers
# ----------------------------------------------------------------------------

def answer_for(q, mood, careless):
    """A believable answer to one question for a mood between 0 (low) and 1 (high)."""
    values = [v for v, _ in q["options"]]
    low, high = min(values), max(values)
    if q["code"] == "AC":
        return rng.choice(values) if careless else q["expected"]
    if careless:
        return values[len(values) // 2]                 # rushes: the middle answer everywhere
    if q["code"] == "OC1":
        return rng.choice([1, 2])                       # honest people disagree with "too good to be true"
    level = 1 - mood if q["reverse"] else mood
    value = round(low + (high - low) * level + rng.uniform(-0.6, 0.6) * (high - low) / 4)
    return min(max(value, low), high)


def mood_on(user, index, total, lift=0.0, daily_noise=True):
    """Mood over the plan (0 = low, 1 = high), with daily ups and downs.

    Either a straight line from mood_start to mood_end, or a "path" of points, e.g. a dip.
    """
    progress = index / max(total, 1)
    if "path" in user:
        points = user["path"]
        base = points[-1][1]
        for (x1, y1), (x2, y2) in zip(points, points[1:]):
            if x1 <= progress <= x2:
                base = y1 + (y2 - y1) * (progress - x1) / (x2 - x1)
                break
    else:
        base = user["mood_start"] + (user["mood_end"] - user["mood_start"]) * progress
    noise = rng.uniform(-0.07, 0.07) if daily_noise else 0
    return min(max(base + lift + noise, 0.05), 0.95)


def answer_all(questions, mood, careless, done_by_hobby):
    """Answer the questions in order, skipping follow-ups like a real user would."""
    answers, seconds = {}, {}
    for q in questions:
        if q["code"] == "T-DONE":
            answers[q["key"]] = 2 if done_by_hobby.get(q["hobby_id"]) else 0
        elif q["show_if"] and answers.get(q["show_if"][0], 0) < q["show_if"][1]:
            continue
        else:
            answers[q["key"]] = answer_for(q, mood, careless)
        seconds[q["key"]] = rng.uniform(0.4, 0.8) if careless else rng.uniform(2.0, 6.5)
    return answers, seconds


# ----------------------------------------------------------------------------
# One user
# ----------------------------------------------------------------------------

def seed_user(db, user):
    rng.seed(user["email"])   # each user has their own fixed random numbers (stable, independent data)
    today = date.today()
    start = today - timedelta(days=user["days_ago"])
    end = start + timedelta(days=user["weeks"] * 7 - 1)

    uid = db.execute("INSERT INTO users (name, email, password_hash, age_group, occupation) VALUES (?, ?, ?, ?, ?)",
                     (user["name"], user["email"], generate_password_hash(DEMO_PASSWORD), user["age_group"],
                      user["occupation"])).lastrowid
    db.executemany("INSERT INTO free_slots (user_id, weekday, start_time, end_time) VALUES (?, ?, ?, ?)",
                   [(uid, d, s, e) for d, s, e in user["slots"]])
    free_slots = db.execute("SELECT * FROM free_slots WHERE user_id = ?", (uid,)).fetchall()

    # Hobbies and their planned sessions (built-in plan text, no internet needed)
    hobbies, existing = [], []
    for name, level, goal, minutes, per_week in user["hobbies"]:
        category, _ = hobby_library.find_category(name)
        activity, progress = hobby_library.describe(name)
        hid = db.execute(
            """INSERT INTO hobbies (user_id, name, category, activity_phrase, progress_phrase, level, goal,
                                    minutes_per_session, sessions_per_week, start_date, end_date, status)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')""",
            (uid, name, category, activity, progress, level, goal, minutes, per_week, start.isoformat(),
             end.isoformat())).lastrowid
        hobby = db.execute("SELECT * FROM hobbies WHERE id = ?", (hid,)).fetchone()
        placed = plan_sessions(free_slots, hobby, existing, start, end)
        steps = hobby_library.plan_steps(name, level, goal, len(placed))
        db.executemany("""INSERT INTO sessions (hobby_id, user_id, session_date, start_time, end_time, plan_text)
                          VALUES (?, ?, ?, ?, ?, ?)""",
                       [(hid, uid, s["session_date"], s["start_time"], s["end_time"], step) for s, step in zip(placed, steps)])
        hobbies.append(hobby)

    total = user["days_ago"]
    baseline_id = None
    for index in range(0, total + 1):
        day = start + timedelta(days=index)
        day_text = day.isoformat()
        careless = index in user["careless_days"]

        # 1. Sessions of the day: happier people do more of them
        done_by_hobby, lift = {}, 0.0
        if day < today:
            for s in db.execute("SELECT * FROM sessions WHERE user_id = ? AND session_date = ?", (uid, day_text)).fetchall():
                mood_guess = mood_on(user, index, total)
                chance = user["done_chance"] * (0.75 + 0.5 * mood_guess)
                if "dip" in user and user["dip"][0] <= index / total <= user["dip"][1]:
                    chance *= 0.35                                     # stressful weeks: far fewer sessions
                did = rng.random() < chance
                db.execute("UPDATE sessions SET status = ? WHERE id = ?", ("done" if did else "missed", s["id"]))
                hobby_name = next(h["name"] for h in hobbies if h["id"] == s["hobby_id"])
                done_by_hobby[s["hobby_id"]] = did
                if did:
                    lift += user["lift"].get(hobby_name, 0)
        mood = mood_on(user, index, total, lift)

        # 2. Daily check-in (skip about 1 day in 9, never today, never a careless demo day)
        recent = (today - day).days <= 3          # always check in on the last 3 days (shows a streak)
        if day < today and (careless or index == 0 or recent or rng.random() > 0.11):
            next_hobby = hobbies[0]
            qs = Q.build_daily(hobbies, set(done_by_hobby), next_hobby, day.toordinal())
            answers, seconds = answer_all(qs, mood, careless, done_by_hobby)
            scores = scoring.score_daily(answers, qs)
            statuses = {hid: ("done" if d else "missed") for hid, d in done_by_hobby.items()}
            validity, problems = scoring.check_validity(answers, qs, seconds, {"session_status": {}})
            cid = save_checkin(db, uid, day_text, scores, validity, problems, qs, answers, seconds)
            if validity >= scoring.MIN_VALIDITY and index > 2:
                note = user.get("note") or (
                    "On days you do Running, you rate your day about 9 points higher. That's worth protecting in your week."
                    if user["name"].startswith("Aarav") else
                    "Thanks for checking in. A few honest answers each day is what makes your report accurate.")
                db.execute("UPDATE checkins SET coach_note = ? WHERE id = ?", (note, cid))

        # 3. 2-week check-up on day 0, 14, 28 (the one on day 28 makes the report)
        if index % 14 == 0 and day <= today:
            qs = Q.build_checkup(hobbies)
            answers, seconds = answer_all(qs, mood_on(user, index, total, daily_noise=False), False, {})
            scores = scoring.score_checkup(answers, qs, hobbies)
            daily = [r[0] for r in db.execute("""SELECT happiness FROM checkins WHERE user_id = ? AND validity_score >= ?
                                                 AND checkin_date >= ?""",
                                              (uid, scoring.MIN_VALIDITY, (day - timedelta(days=14)).isoformat()))]
            validity, problems = scoring.check_validity(answers, qs, seconds, {"daily_happiness": daily})
            checkup_id = save_checkup(db, uid, day_text, scores, validity, problems, qs, answers, seconds)
            if index == 0:
                baseline_id = checkup_id
            elif index % 28 == 0:                    # every 4 weeks: a report, and a new Before
                db.commit()
                before = db.execute("SELECT * FROM checkups WHERE id = ?", (baseline_id,)).fetchone()
                create_report(uid, before, checkup_id)
                baseline_id = checkup_id
                db.execute("UPDATE hobbies SET status = 'ended' WHERE user_id = ? AND end_date <= ?", (uid, today.isoformat()))
    db.commit()


if __name__ == "__main__":
    init_db()   # reset everything
    with app.app_context():   # create_report() uses Flask's get_db(), so we need an app context
        db = get_db()
        for demo in DEMO_USERS + SCENARIOS:
            seed_user(db, demo)
            print("Created demo user:", demo["email"])
    print("Done. Password for all demo users = DEMO_PASSWORD in your .env file.")
