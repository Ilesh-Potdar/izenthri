"""
scoring.py: every formula of Izenthri (explained in docs/01-happiness-index-research.md).

All scores are 0-100. Happiness Index = average of Happiness, Satisfaction and Motivation.

  DAILY CHECK-IN
    Happiness    = mood & stress (half) + enjoyment of today's sessions (half)
    Satisfaction = satisfaction with the day (half) + happiness with progress (half)
    Motivation   = looking forward to the next session (half) + sessions actually done (half)
    (If there was no session today, only the general questions count.)

  2-WEEK CHECK-UP  (the Before / After measurement)
    Happiness    = WHO-5 Well-Being Index (raw 0-25 x 4)
    Satisfaction = Cantril ladder x 10 (half) + satisfaction with hobby progress (half)
    Motivation   = "motivated to make time" and "starting feels like a struggle" (reversed)

  VALIDITY SCORE (can we trust the answers?) starts at 100 and loses points for
  attention check failed, contradictions, too-good-to-be-true answers, same answer
  everywhere, answering too fast, answers that don't match what was ticked in the app,
  and a check-up that doesn't match the daily check-ins.
"""

from statistics import median

from questions import ANTONYM_PAIRS, visible

# ----------------------------------------------------------------------------
# Settings
# ----------------------------------------------------------------------------

RELIABLE = 70           # 70 or more: reliable
MIN_VALIDITY = 40       # below 40: not counted in charts and reports
MEANINGFUL_CHANGE = 10  # a change of 10+ points is "meaningful" (WHO-5 convention)

PENALTY = {
    "attention_failed": 40,
    "contradiction": 20,
    "over_claiming": 15,
    "same_answers": 25,
    "speeding": 40,
    "behaviour_mismatch": 20,
    "inconsistent": 15,
}

FAST_SECONDS = 1.0          # median time per question below this = speeding
SAME_ANSWER_SHARE = 0.85    # 85% identical answers = "same answer everywhere"

VALIDITY_LABELS = {
    "attention_failed": "Attention check answered wrongly",
    "contradiction": "Answers contradict each other",
    "over_claiming": "Answers sound too good to be true",
    "same_answers": "Almost every answer was the same",
    "speeding": "Answered too fast to have read the questions",
    "behaviour_mismatch": "Answers don't match what was ticked in the app",
    "inconsistent": "Check-up doesn't match the daily check-ins",
}


# ----------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------

def norm(value, low, high):
    """Turn an answer into 0-100. Example: 4 on a 1-5 scale -> 75."""
    return (value - low) / (high - low) * 100


def item_score(question, value):
    """0-100 score of one answer, flipped for reverse questions."""
    values = [v for v, _ in question["options"]]
    score = norm(value, min(values), max(values))
    return 100 - score if question["reverse"] else score


def mean(numbers):
    """Average of the numbers that are not None (None if there are none)."""
    numbers = [n for n in numbers if n is not None]
    return sum(numbers) / len(numbers) if numbers else None


def scores_of(answers, questions, code, hobby_id="any"):
    """0-100 scores of every answered question with this code (optionally one hobby)."""
    result = []
    for q in questions:
        if q["code"] == code and (hobby_id == "any" or q["hobby_id"] == hobby_id) and q["key"] in answers:
            result.append(item_score(q, answers[q["key"]]))
    return result


def one_decimal(number):
    return None if number is None else round(number, 1)


def finish(happiness, satisfaction, motivation, per_hobby, **extra):
    """Round everything and add the overall index."""
    result = {
        "happiness": one_decimal(happiness),
        "satisfaction": one_decimal(satisfaction),
        "motivation": one_decimal(motivation),
        "happiness_index": one_decimal((happiness + satisfaction + motivation) / 3),
        "per_hobby": {hid: {k: one_decimal(v) for k, v in s.items()} for hid, s in per_hobby.items()},
    }
    result.update({k: one_decimal(v) for k, v in extra.items()})
    return result


# ----------------------------------------------------------------------------
# Daily check-in
# ----------------------------------------------------------------------------

def score_daily(answers, questions):
    shown = visible(questions, answers)

    general_h = mean(scores_of(answers, shown, "D-MOOD") + scores_of(answers, shown, "D-LOW"))
    general_s = mean(scores_of(answers, shown, "D-SAT"))
    enjoyment = mean(scores_of(answers, shown, "T-ENJ"))
    progress = mean(scores_of(answers, shown, "T-PROG"))
    looking_forward = mean(scores_of(answers, shown, "T-NEXT"))
    done = [answers[q["key"]] * 50 for q in shown if q["code"] == "T-DONE"]   # Yes 100, Partly 50, No 0

    happiness = general_h if enjoyment is None else 0.5 * general_h + 0.5 * enjoyment
    satisfaction = general_s if progress is None else 0.5 * general_s + 0.5 * progress
    motivation = looking_forward if looking_forward is not None else 50
    if done:
        motivation = 0.5 * motivation + 0.5 * mean(done)

    per_hobby = {}
    for hid in {q["hobby_id"] for q in shown if q["hobby_id"] is not None}:
        did = [answers[q["key"]] * 50 for q in shown if q["code"] == "T-DONE" and q["hobby_id"] == hid]
        wants = mean(scores_of(answers, shown, "T-NEXT", hid))
        per_hobby[hid] = {
            "happiness": mean(scores_of(answers, shown, "T-ENJ", hid)),
            "satisfaction": mean(scores_of(answers, shown, "T-PROG", hid)),
            "motivation": mean([wants, did[0]]) if did else wants,
        }
    # "Day score": only the 3 general questions. Used to compare days WITH and WITHOUT a hobby
    # session fairly (the hobby questions would otherwise push session days up by themselves).
    day_score = mean(scores_of(answers, shown, "D-MOOD") + scores_of(answers, shown, "D-LOW") +
                     scores_of(answers, shown, "D-SAT"))
    return finish(happiness, satisfaction, motivation, per_hobby, day_score=day_score)


# ----------------------------------------------------------------------------
# 2-week check-up
# ----------------------------------------------------------------------------

def score_checkup(answers, questions, hobbies):
    who5 = sum(answers[f"W{i}"] for i in range(1, 6)) * 4        # 0-25 -> 0-100
    ladder = answers["LADDER"] * 10                              # 0-10 -> 0-100

    per_hobby = {}
    for hobby in hobbies:
        hid = hobby["id"]
        per_hobby[hid] = {
            "happiness": None,
            "satisfaction": mean(scores_of(answers, questions, "C-PROG", hid)),
            "motivation": mean(scores_of(answers, questions, "C-MOT", hid) + scores_of(answers, questions, "C-FORCE", hid)),
        }
    hobby_s = mean([s["satisfaction"] for s in per_hobby.values()])
    hobby_m = mean([s["motivation"] for s in per_hobby.values()])

    happiness = who5
    satisfaction = ladder if hobby_s is None else 0.5 * ladder + 0.5 * hobby_s
    motivation = hobby_m if hobby_m is not None else 50
    return finish(happiness, satisfaction, motivation, per_hobby, who5_score=who5, ladder_score=ladder)


# ----------------------------------------------------------------------------
# Validity ("can we trust these answers?")
# ----------------------------------------------------------------------------

def check_validity(answers, questions, seconds, facts):
    """Return (validity score 0-100, list of problem codes).

    seconds: {question key: seconds spent on it} (measured in the browser)
    facts:   things we know from the database
       "session_status": {hobby_id: 'planned'/'done'/'missed'}  (daily)
       "daily_happiness": [happiness of each daily check-in in the last 14 days]  (check-up)
    """
    shown = visible(questions, answers)
    problems = []

    # 1. Attention check: the question tells the user what to tap
    for q in shown:
        if q["code"] == "AC" and answers.get(q["key"]) != q["expected"]:
            problems.append("attention_failed")

    # 2. Contradictions
    contradiction = False
    for first, second in ANTONYM_PAIRS:                      # "motivated" vs "it's a struggle"
        for q in shown:
            if q["code"] == first:
                a = scores_of(answers, shown, first, q["hobby_id"])
                b = scores_of(answers, shown, second, q["hobby_id"])   # already flipped
                if a and b and abs(a[0] - b[0]) >= 75:
                    contradiction = True
    if answers.get("D-MOOD") == 5 and answers.get("D-LOW") == 5:  # "great day" AND "extremely stressed"
        contradiction = True
    if contradiction:
        problems.append("contradiction")

    # 3. Too good to be true
    if answers.get("OC1") is not None and answers["OC1"] >= 4:
        problems.append("over_claiming")

    # 4. Same answer almost everywhere
    values = [answers[q["key"]] for q in shown
              if q["type"] in ("scale", "faces") and q["code"] not in ("AC", "LADDER")]
    if len(values) >= 5:
        most_common = max(values.count(v) for v in set(values))
        if most_common / len(values) >= SAME_ANSWER_SHARE:
            problems.append("same_answers")

    # 5. Answering too fast
    times = [seconds.get(q["key"], 0) for q in shown if seconds.get(q["key"], 0) > 0]
    if len(times) >= 4 and median(times) < FAST_SECONDS:
        problems.append("speeding")

    # 6. Does "did you do it?" match what was ticked in the app?
    statuses = facts.get("session_status", {})
    for q in shown:
        if q["code"] == "T-DONE":
            status = statuses.get(q["hobby_id"])
            if (status == "done" and answers[q["key"]] == 0) or (status == "missed" and answers[q["key"]] >= 1):
                problems.append("behaviour_mismatch")
                break

    # 7. Check-up vs the daily check-ins of the last 2 weeks
    daily = facts.get("daily_happiness", [])
    if "W1" in answers and len(daily) >= 5:
        who5 = sum(answers[f"W{i}"] for i in range(1, 6)) * 4
        if abs(who5 - mean(daily)) >= 45:
            problems.append("inconsistent")

    score = 100 - sum(PENALTY[p] for p in problems)
    return max(score, 0), problems


# ----------------------------------------------------------------------------
# Words shown next to numbers
# ----------------------------------------------------------------------------

def reliability(validity_score):
    if validity_score >= RELIABLE:
        return "Reliable"
    if validity_score >= MIN_VALIDITY:
        return "Use with caution"
    return "Not reliable"


def band(score):
    """A word for a 0-100 score."""
    if score is None:
        return "–"
    if score >= 80:
        return "Thriving"
    if score >= 60:
        return "Good"
    if score >= 40:
        return "Okay"
    return "Low"


def change_label(before, after, both_reliable=True):
    """Describe a Before -> After change."""
    if before is None or after is None:
        return "Not enough data"
    if not both_reliable:
        return "Not reliable"
    difference = after - before
    if difference >= MEANINGFUL_CHANGE:
        return "Meaningful improvement"
    if difference <= -MEANINGFUL_CHANGE:
        return "Meaningful decrease"
    return "No clear change"


def moving_average(values, window=7):
    """7-day average for the chart. Days without data (None) are skipped."""
    result = []
    for i in range(len(values)):
        recent = [v for v in values[max(0, i - window + 1): i + 1] if v is not None]
        result.append(round(sum(recent) / len(recent), 1) if recent else None)
    return result
