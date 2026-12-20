"""
questions.py: every question Izenthri asks, in ONE place.

There are two questionnaires (research in docs/01-happiness-index-research.md):

  1. DAILY CHECK-IN (every day, about 30 seconds, 4-7 taps)
     - 3 general questions: mood, stress/sadness, satisfaction with the day
     - for each hobby session planned today: did you do it? enjoyed it? happy with progress?
     - one question: looking forward to your next session? (motivation)

  2. 2-WEEK CHECK-UP (added to the check-in on day 0 and then every 14 days, about 1 minute)
     - WHO-5 Well-Being Index (World Health Organization). It literally asks about
       "the last two weeks", so it fits our schedule.
     - Cantril ladder (life satisfaction, 0-10, used by Gallup World Poll)
     - 3 short statements per hobby (progress, motivation, struggle)
     - 1 attention check and 1 "too good to be true" statement (lie detection)

The check-up on day 0 is the BEFORE score, the one at the end of the month is the AFTER score.

Personal wording: {name}, {activity} and {progress} are filled in for each hobby
(e.g. "playing guitar", "your chord changes"). The meaning and scale of every question stay
the same for everyone, so scores can be compared.

Each question is a dictionary:
    {
        "key": "T-ENJ__3",       # form field name (code + hobby id)
        "code": "T-ENJ",         # used by scoring.py
        "hobby_id": 3,           # None for general questions
        "text": "How much did you enjoy playing guitar today?",
        "type": "faces" / "scale" / "choice",
        "options": [(1, "Not at all"), ...],
        "reverse": False,        # True = a high answer means LESS well-being
        "dimension": "happiness" / "satisfaction" / "motivation" / "behaviour" / "validity",
        "group": "Today",        # small heading shown above the question
        "show_if": None or ("T-DONE__3", 1)   # only asked if that answer is >= 1
    }
"""

# ----------------------------------------------------------------------------
# Answer scales (value, label)
# ----------------------------------------------------------------------------

FACES5 = [(1, "Very bad"), (2, "Bad"), (3, "Okay"), (4, "Good"), (5, "Great")]
AMOUNT5 = [(1, "Not at all"), (2, "A little"), (3, "Moderately"), (4, "Quite a lot"), (5, "Extremely")]
SATISFIED5 = [(1, "Not at all"), (2, "A little"), (3, "Somewhat"), (4, "Very"), (5, "Completely")]
AGREE5 = [(1, "Strongly disagree"), (2, "Disagree"), (3, "Neutral"), (4, "Agree"), (5, "Strongly agree")]
DONE3 = [(2, "Yes"), (1, "Partly"), (0, "No")]
# WHO-5 answer scale (0 = at no time ... 5 = all of the time)
WHO6 = [(0, "At no time"), (1, "Some of the time"), (2, "Less than half the time"),
        (3, "More than half the time"), (4, "Most of the time"), (5, "All of the time")]
LADDER = [(i, str(i)) for i in range(0, 11)]

# ----------------------------------------------------------------------------
# Question texts
# ----------------------------------------------------------------------------

# WHO-5 Well-Being Index (WHO, 1998). Free to use with citation.
WHO5_ITEMS = [
    "I have felt cheerful and in good spirits.",
    "I have felt calm and relaxed.",
    "I have felt active and vigorous.",
    "I woke up feeling fresh and rested.",
    "My daily life has been filled with things that interest me.",
]

LADDER_TEXT = ("Imagine a ladder from 0 (the worst possible life for you) to 10 (the best possible life). "
               "Which step are you on right now?")

# 2-week check-up, per hobby:   code, dimension, text, scale, reverse
CHECKUP_HOBBY = [
    ("C-PROG", "satisfaction", "I'm satisfied with {my_progress} right now.", AGREE5, False),
    ("C-MOT", "motivation", "I feel motivated to make time for {name}.", AGREE5, False),
    ("C-FORCE", "motivation", "Lately, getting started with {name} feels like a struggle.", AGREE5, True),
]

OVERCLAIM_TEXT = "Over the last two weeks, I never felt even slightly tired, bored or annoyed."

# Opposite statements: strongly agreeing with BOTH is a contradiction (scoring.py)
ANTONYM_PAIRS = [("C-MOT", "C-FORCE")]


# ----------------------------------------------------------------------------
# Small helpers
# ----------------------------------------------------------------------------

def fill(template, hobby):
    """Put the hobby's own words into a question."""
    progress = hobby["progress_phrase"]                       # "your guitar playing"
    my_progress = "my " + progress[5:] if progress.startswith("your ") else progress   # for "I'm..." sentences
    return template.format(name=hobby["name"], activity=hobby["activity_phrase"],
                           progress=progress, my_progress=my_progress)


def make_question(code, text, qtype, options, hobby_id=None, reverse=False, dimension="",
                  group="", show_if=None, expected=None):
    key = code if hobby_id is None else f"{code}__{hobby_id}"
    return {"key": key, "code": code, "hobby_id": hobby_id, "text": text, "type": qtype,
            "options": options, "reverse": reverse, "dimension": dimension, "group": group,
            "show_if": show_if, "expected": expected}


def attention_question(options, pick, group):
    """The question tells the user exactly what to tap. pick = position of that answer."""
    value, label = options[pick % len(options)]
    return make_question("AC", f'Quick check that you are reading: please tap "{label}".',
                         "scale", options, dimension="validity", group=group, expected=value)


# ----------------------------------------------------------------------------
# 1. Daily check-in
# ----------------------------------------------------------------------------

def build_daily(hobbies, session_hobby_ids, next_hobby, day_number):
    """Questions for today's check-in.

    hobbies:           the user's active hobbies
    session_hobby_ids: ids of hobbies with a session planned today
    next_hobby:        the hobby whose session is next (asked about when there is no session today)
    day_number:        date.toordinal() of today (decides the attention check)
    """
    qs = [
        make_question("D-MOOD", "Overall, how was your day?", "faces", FACES5,
                      dimension="happiness", group="Today"),
        make_question("D-LOW", "How much did you feel stressed or down today?", "scale", AMOUNT5,
                      reverse=True, dimension="happiness", group="Today"),
        make_question("D-SAT", "How satisfied are you with how today went?", "scale", SATISFIED5,
                      dimension="satisfaction", group="Today"),
    ]

    # Every 4th day, one attention check (a different answer each time)
    if day_number % 4 == 0:
        qs.insert(2, attention_question(AMOUNT5, day_number, "Today"))

    for hobby in hobbies:
        if hobby["id"] not in session_hobby_ids:
            continue
        hid, name = hobby["id"], hobby["name"]
        done_key = f"T-DONE__{hid}"
        qs += [
            make_question("T-DONE", f"Did you do today's {name} session?", "choice", DONE3,
                          hobby_id=hid, dimension="behaviour", group=name),
            make_question("T-ENJ", fill("How much did you enjoy {activity} today?", hobby), "scale", AMOUNT5,
                          hobby_id=hid, dimension="happiness", group=name, show_if=(done_key, 1)),
            make_question("T-PROG", fill("How happy are you with {progress} today?", hobby), "scale", SATISFIED5,
                          hobby_id=hid, dimension="satisfaction", group=name, show_if=(done_key, 1)),
        ]

    # One motivation question per day, about the hobby whose session comes next
    if next_hobby is not None:
        qs.append(make_question("T-NEXT", f"How much are you looking forward to your next {next_hobby['name']} session?",
                                "scale", AMOUNT5, hobby_id=next_hobby["id"], dimension="motivation",
                                group=next_hobby["name"]))
    return qs


# ----------------------------------------------------------------------------
# 2. Two-week check-up
# ----------------------------------------------------------------------------

def build_checkup(hobbies):
    """Questions of the 2-week check-up (also the Before and After measurement)."""
    group = "2-week check-up"
    who = [make_question(f"W{i}", "Over the last two weeks: " + text, "scale", WHO6,
                         dimension="happiness", group=group)
           for i, text in enumerate(WHO5_ITEMS, start=1)]
    qs = who[:3]
    for hobby in hobbies:
        for code, dimension, text, scale, reverse in CHECKUP_HOBBY:
            qs.append(make_question(code, fill(text, hobby), "scale", scale, hobby_id=hobby["id"],
                                    reverse=reverse, dimension=dimension, group=f"{group} · {hobby['name']}"))
    qs.append(attention_question(WHO6, 1, group))            # "Some of the time"
    qs += who[3:]
    qs.append(make_question("LADDER", LADDER_TEXT, "scale", LADDER, dimension="satisfaction", group=group))
    qs.append(make_question("OC1", OVERCLAIM_TEXT, "scale", AGREE5, dimension="validity", group=group))
    return qs


def visible(questions, answers):
    """The questions that were actually shown (follow-up questions depend on earlier answers)."""
    result = []
    for q in questions:
        if q["show_if"]:
            key, minimum = q["show_if"]
            if answers.get(key) is None or answers[key] < minimum:
                continue
        result.append(q)
    return result
