"""
ai.py: the only file that talks to the AI (Google Gemini, free tier).

What the AI does in Izenthri (4 jobs, all WRITING, never scoring):
  1. hobby_words()   -> personal wording for the questions
                        ("How did practising chord changes feel?")
  2. session_plans() -> a practice plan made for THIS hobby, level and goal
  3. coach_note()    -> a 1-2 sentence note after each daily check-in
  4. report_story()  -> the summary and 3 tips in the monthly report

The AI NEVER calculates a score. All numbers come from scoring.py, so the
Happiness Index is the same with or without AI.

Privacy: we only send the hobby name, level, goal and numbers. Never the user's name,
email or individual answers.

Every function has a FALLBACK (hobby_library.py or simple rules). If there is no API key,
no internet, or the free limit is reached, the website still works.
"""

import json
import os
import re
import time

import requests

import hobby_library

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
TIMEOUT_SECONDS = 20


def ai_enabled():
    """True if a Gemini API key is set in .env"""
    return bool(os.environ.get("GEMINI_API_KEY"))


def ask_gemini_json(prompt):
    """Send a prompt to Gemini and return its reply as a Python dict (or None)."""
    if not ai_enabled():
        return None
    model = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        # Ask Gemini to answer in JSON so our code can read it easily
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.6},
    }
    try:
        for attempt in range(2):
            response = requests.post(
                API_URL.format(model=model),
                headers={"x-goog-api-key": os.environ["GEMINI_API_KEY"]},
                json=body,
                timeout=TIMEOUT_SECONDS,
            )
            # 429 = too many requests, 500/503 = Google busy: wait a moment and try once more
            if response.status_code in (429, 500, 503) and attempt == 0:
                time.sleep(2)
                continue
            break
        response.raise_for_status()                      # error if status is not 200
        text = response.json()["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)
    except Exception as error:                           # any problem -> use the fallback
        status = getattr(getattr(error, "response", None), "status_code", "")
        print("AI not used, fallback instead:", type(error).__name__, status)
        return None


def clean(text, max_length):
    """Remove anything that looks like HTML and cut the text to a safe length."""
    text = re.sub(r"[<>{}]", "", str(text)).strip()
    return text[:max_length]


# ----------------------------------------------------------------------------
# 1. Personal question wording
# ----------------------------------------------------------------------------

def hobby_words(name, level, goal):
    """Two phrases used inside the question templates.

    activity: what doing the hobby is called      -> "practising chord changes"
    progress: what getting better looks like       -> "your chord changes and strumming"
    """
    activity, progress = hobby_library.describe(name)          # safe built-in default
    reply = ask_gemini_json(
        "A user is tracking a hobby in a well-being app.\n"
        f"Hobby: {json.dumps(name)}. Level: {level}. Goal: {json.dumps(goal)}.\n"
        "Write two short lowercase phrases that will be inserted into fixed questions:\n"
        "1. activity: 2-5 words, starts with a verb ending in -ing, completes "
        "'How much did you enjoy ___ today?' (e.g. 'practising guitar chords').\n"
        "2. progress: 2-7 words, starts with 'your', completes "
        "'How happy are you with ___ today?' (e.g. 'your chord changes and strumming').\n"
        "Make them specific to this hobby and goal, but describe ONLY the hobby itself: never add "
        "other activities (e.g. no 'singing' for a guitar hobby). British spelling.\n"
        'Reply as JSON: {"activity": "...", "progress": "..."}'
    )
    if reply:
        a = clean(reply.get("activity", ""), 50).lower()
        p = clean(reply.get("progress", ""), 60).lower()
        # Accept only plain words, so nothing strange ends up in a question
        if re.fullmatch(r"[a-z' -]+", a) and 2 <= len(a.split()) <= 5 and a.split()[0].endswith("ing"):
            activity = a
        if re.fullmatch(r"[a-z' ()-]+", p) and p.startswith("your ") and len(p.split()) <= 7:
            progress = p
    return activity, progress


# ----------------------------------------------------------------------------
# 2. Personal practice plan
# ----------------------------------------------------------------------------

def session_plans(hobby, count):
    """A list of `count` instructions, one per session, made for this hobby and goal."""
    fallback = hobby_library.plan_steps(hobby["name"], hobby["level"], hobby["goal"], count)
    weeks = max(1, round(count / max(hobby["sessions_per_week"], 1)))
    reply = ask_gemini_json(
        "You are an expert coach writing a practice plan.\n"
        f"Hobby: {json.dumps(hobby['name'])}\n"
        f"Level: {hobby['level']}\n"
        f"Goal: {json.dumps(hobby['goal'])}\n"
        f"{count} sessions over about {weeks} weeks, {hobby['minutes_per_session']} minutes each.\n"
        "Write one instruction per session (max 22 words each). Be SPECIFIC to this hobby: name "
        "real exercises, songs/techniques/drills, numbers (reps, minutes, tempo). Build up week by "
        "week towards the goal; every 4th session is a short review. Keep it safe for the level.\n"
        "Here is the style we want (a generic example):\n"
        + json.dumps(fallback[:3]) + "\n"
        'Reply as JSON: {"sessions": ["...", "..."]}'
    )
    if reply and isinstance(reply.get("sessions"), list):
        plans = [clean(step, 180) for step in reply["sessions"] if str(step).strip()]
        if len(plans) >= count:
            return plans[:count]
        return plans + fallback[len(plans):]               # AI gave too few: fill the rest
    return fallback


# ----------------------------------------------------------------------------
# 3. Coach note after a daily check-in
# ----------------------------------------------------------------------------

def fallback_coach_note(facts):
    """Simple rules that pick the most useful thing to say."""
    today, week = facts.get("today"), facts.get("week_avg")
    lift = facts.get("best_lift")                        # {"hobby": "Running", "points": 9}
    if lift and lift["points"] >= 5:
        return (f"On days you do {lift['hobby']}, you rate your day about {lift['points']} points higher. "
                "That's worth protecting in your week.")
    if facts.get("missed_today"):
        return "Missed a session today? That's okay. We've moved it to your next free slot, so just show up for that one."
    if week is not None and today is not None and today >= week + 8:
        return "Today was better than your usual week. Notice what was different and try to repeat it."
    if week is not None and today is not None and today <= week - 8:
        return "A tougher day than usual. Keep tomorrow's session short and easy. Showing up matters more than performing."
    if facts.get("streak", 0) >= 5:
        return f"{facts['streak']} days in a row. Consistency like this is what makes the report meaningful."
    return "Thanks for checking in. A few honest answers each day is what makes your report accurate."


def coach_note(facts):
    """One or two warm sentences for the home page after today's check-in."""
    reply = ask_gemini_json(
        "You are a kind, practical hobby coach inside a well-being app. Using ONLY these facts, "
        "write 1-2 short sentences (max 35 words) for the user: notice one pattern and suggest one "
        "small action for tomorrow. No medical advice, no exclamation marks, don't invent numbers.\n"
        f"Facts: {json.dumps(facts)}\n"
        'Reply as JSON: {"note": "..."}'
    )
    if reply and reply.get("note"):
        return clean(reply["note"], 260)
    return fallback_coach_note(facts)


# ----------------------------------------------------------------------------
# 4. Report summary and tips
# ----------------------------------------------------------------------------

def fallback_story(facts):
    """Summary + 3 tips made from rules, used when the AI is not available."""
    change = facts["index_change"]
    if change >= 10:
        opening = f"Your Happiness Index rose from {facts['before']} to {facts['after']}, a meaningful improvement."
    elif change <= -10:
        opening = f"Your Happiness Index fell from {facts['before']} to {facts['after']}. This was a harder period."
    else:
        opening = f"Your Happiness Index stayed about the same ({facts['before']} → {facts['after']})."
    summary = [opening, f"You completed {facts['follow_through']}% of planned sessions across {facts['checkins']} check-ins."]
    if facts.get("best_lift"):
        summary.append(f"You rated your day about {facts['best_lift']['points']} points higher on "
                       f"{facts['best_lift']['hobby']} days than on other days.")

    tips = []
    for h in facts.get("hobbies", []):
        if h["follow"] < 50:
            tips.append(f"{h['name']}: you did {h['follow']}% of sessions. Try fewer or shorter sessions so it fits your week.")
        elif h.get("lift") is not None and h["lift"] >= 5:
            tips.append(f"{h['name']} clearly lifts your day. Keep it at least {h['per_week']} times a week.")
        elif h.get("enjoyment") is not None and h["enjoyment"] < 50:
            tips.append(f"{h['name']} felt like a chore. Change how you practise it, or swap it for something new.")
    if facts.get("best_weekday"):
        tips.append(f"{facts['best_weekday']} is your best day of the week. Plan your favourite session then.")
    tips.append("Keep checking in daily: the more honest days we have, the more accurate your next report.")
    return {"summary": " ".join(summary), "tips": tips[:3]}


def report_story(facts):
    """{"summary": "...", "tips": ["...", "...", "..."]} for the report page."""
    fallback = fallback_story(facts)
    reply = ask_gemini_json(
        "You write the summary of a personal hobby and well-being report. Use ONLY these facts, "
        "don't invent numbers, no medical advice. Write a 3-4 sentence summary in second person "
        "(warm, plain English) and exactly 3 specific, practical tips that mention the user's hobbies.\n"
        f"Facts: {json.dumps(facts)}\n"
        'Reply as JSON: {"summary": "...", "tips": ["...", "...", "..."]}'
    )
    if reply and reply.get("summary") and isinstance(reply.get("tips"), list) and reply["tips"]:
        return {"summary": clean(reply["summary"], 700), "tips": [clean(t, 220) for t in reply["tips"][:3]]}
    return fallback
