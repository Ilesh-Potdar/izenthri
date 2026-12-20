"""
test_scoring.py: automatic tests for the formulas, honesty checks, hobby library and scheduler.

Run:
    python -m unittest -v
"""

import unittest
from datetime import date

import hobby_library
import questions as Q
import scoring
from scheduler import next_free_slot, plan_sessions

GUITAR = {"id": 1, "name": "Guitar", "activity_phrase": "playing guitar", "progress_phrase": "your guitar playing",
          "minutes_per_session": 30, "sessions_per_week": 4}
RUNNING = {"id": 2, "name": "Running", "activity_phrase": "running", "progress_phrase": "your running",
           "minutes_per_session": 30, "sessions_per_week": 2}


def answer(questions, pick, done=2):
    """Answer every question: pick(q) gives the value; T-DONE gets `done`; follow-ups only if shown."""
    answers = {}
    for q in questions:
        if q["code"] == "T-DONE":
            answers[q["key"]] = done
        elif q["show_if"] and answers.get(q["show_if"][0], 0) < q["show_if"][1]:
            continue
        elif q["code"] == "AC":
            answers[q["key"]] = q["expected"]
        elif q["code"] == "OC1":
            answers[q["key"]] = 1
        else:
            answers[q["key"]] = pick(q)
    return answers


def best(q):
    values = [v for v, _ in q["options"]]
    return min(values) if q["reverse"] else max(values)


def middle(q):
    values = sorted(v for v, _ in q["options"])
    return values[len(values) // 2] if len(values) % 2 else (values[0] + values[-1]) / 2


def slow(questions):
    return {q["key"]: 4 for q in questions}


class TestHelpers(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(scoring.norm(1, 1, 5), 0)
        self.assertEqual(scoring.norm(5, 1, 5), 100)
        self.assertEqual(scoring.norm(3, 1, 5), 50)

    def test_reverse_item(self):
        q = Q.make_question("D-LOW", "x", "scale", Q.AMOUNT5, reverse=True)
        self.assertEqual(scoring.item_score(q, 5), 0)     # extremely stressed = 0 happiness
        self.assertEqual(scoring.item_score(q, 1), 100)


class TestDailyCheckin(unittest.TestCase):
    def test_short(self):
        # A day without a session: only 4 questions (5 on attention-check days)
        self.assertEqual(len(Q.build_daily([GUITAR], set(), GUITAR, day_number=1)), 4)
        self.assertEqual(len(Q.build_daily([GUITAR], set(), GUITAR, day_number=4)), 5)

    def test_personal_wording(self):
        qs = Q.build_daily([GUITAR], {1}, GUITAR, 1)
        texts = " ".join(q["text"] for q in qs)
        self.assertIn("playing guitar", texts)
        self.assertIn("your guitar playing", texts)

    def test_best_day_scores_100(self):
        qs = Q.build_daily([GUITAR], {1}, GUITAR, 1)
        s = scoring.score_daily(answer(qs, best), qs)
        self.assertEqual(s["happiness_index"], 100)

    def test_no_session_uses_general_questions(self):
        qs = Q.build_daily([GUITAR], set(), GUITAR, 1)
        s = scoring.score_daily(answer(qs, middle), qs)
        self.assertEqual(s["happiness"], 50)
        self.assertEqual(s["satisfaction"], 50)
        self.assertEqual(s["motivation"], 50)

    def test_follow_ups_skipped_when_not_done(self):
        qs = Q.build_daily([GUITAR], {1}, GUITAR, 1)
        answers = answer(qs, middle, done=0)
        self.assertNotIn("T-ENJ__1", answers)
        self.assertEqual(len(Q.visible(qs, answers)), len(qs) - 2)
        s = scoring.score_daily(answers, qs)
        self.assertEqual(s["motivation"], 25)            # 0.5 * 50 looking forward + 0.5 * 0 done


class TestCheckup(unittest.TestCase):
    def test_question_count(self):
        # 5 WHO-5 + ladder + attention + over-claim = 8, plus 3 per hobby
        self.assertEqual(len(Q.build_checkup([GUITAR])), 11)
        self.assertEqual(len(Q.build_checkup([GUITAR, RUNNING])), 14)

    def test_who5_and_ladder(self):
        qs = Q.build_checkup([GUITAR])
        answers = answer(qs, best)
        s = scoring.score_checkup(answers, qs, [GUITAR])
        self.assertEqual(s["who5_score"], 100)
        self.assertEqual(s["ladder_score"], 100)
        self.assertEqual(s["happiness_index"], 100)

    def test_middle(self):
        qs = Q.build_checkup([GUITAR])
        answers = answer(qs, middle)
        answers.update({f"W{i}": 2.5 for i in range(1, 6)})   # exactly the middle of 0-5
        s = scoring.score_checkup(answers, qs, [GUITAR])
        self.assertEqual(s["happiness"], 50)
        self.assertEqual(s["satisfaction"], 50)
        self.assertEqual(s["motivation"], 50)


class TestHonesty(unittest.TestCase):
    def test_honest_user_is_reliable(self):
        qs = Q.build_checkup([GUITAR, RUNNING])
        answers = answer(qs, lambda q: 2 if q["reverse"] else 4 if len(q["options"]) == 5 else 3)
        answers["LADDER"] = 7
        self.assertEqual(scoring.check_validity(answers, qs, slow(qs), {}), (100, []))

    def test_attention_failed(self):
        qs = Q.build_checkup([GUITAR])
        answers = answer(qs, best)
        answers["AC"] = 5
        score, problems = scoring.check_validity(answers, qs, slow(qs), {})
        self.assertIn("attention_failed", problems)

    def test_contradiction(self):
        qs = Q.build_checkup([GUITAR])
        answers = answer(qs, best)
        answers["C-MOT__1"] = 5      # "I feel motivated..."
        answers["C-FORCE__1"] = 5    # ...AND "starting it feels like a struggle"
        self.assertIn("contradiction", scoring.check_validity(answers, qs, slow(qs), {})[1])

    def test_rushing_and_same_answers_are_not_counted(self):
        qs = Q.build_daily([GUITAR], {1}, GUITAR, 1)
        answers = answer(qs, lambda q: 3)
        fast = {q["key"]: 0.5 for q in qs}
        score, problems = scoring.check_validity(answers, qs, fast, {})
        self.assertIn("speeding", problems)
        self.assertIn("same_answers", problems)
        self.assertLess(score, scoring.MIN_VALIDITY)

    def test_behaviour_mismatch(self):
        qs = Q.build_daily([GUITAR], {1}, GUITAR, 1)
        answers = answer(qs, middle, done=2)          # says "Yes, I did it"
        problems = scoring.check_validity(answers, qs, slow(qs), {"session_status": {1: "missed"}})[1]
        self.assertIn("behaviour_mismatch", problems)  # ...but ticked "Missed" in the app

    def test_checkup_inconsistent_with_daily(self):
        qs = Q.build_checkup([GUITAR])
        answers = answer(qs, best)                     # WHO-5 = 100 "all of the time cheerful"
        problems = scoring.check_validity(answers, qs, slow(qs), {"daily_happiness": [20, 25, 30, 20, 15]})[1]
        self.assertIn("inconsistent", problems)


class TestReportWords(unittest.TestCase):
    def test_change_label(self):
        self.assertEqual(scoring.change_label(50, 62), "Meaningful improvement")
        self.assertEqual(scoring.change_label(50, 55), "No clear change")
        self.assertEqual(scoring.change_label(60, 45), "Meaningful decrease")


class TestHobbyLibrary(unittest.TestCase):
    def test_split_several_hobbies(self):
        self.assertEqual(hobby_library.split_hobbies("guitar, running and Chess / guitar"),
                         ["Guitar", "Running", "Chess"])

    def test_categories(self):
        self.assertEqual(hobby_library.find_category("Electric guitar")[0], "instrument")
        self.assertEqual(hobby_library.find_category("Bread baking")[0], "cooking")   # not "reading"
        self.assertEqual(hobby_library.find_category("Bird watching")[0], "other")

    def test_plan_is_specific_and_progressive(self):
        steps = hobby_library.plan_steps("Running", "Beginner", "Run 5 km", 14)
        self.assertEqual(len(steps), 14)
        self.assertIn("jog", steps[0].lower())
        self.assertIn("Run 5 km", steps[11])
        self.assertNotEqual(steps[0], hobby_library.plan_steps("Running", "Advanced", "Run 5 km", 1)[0])


class TestScheduler(unittest.TestCase):
    def setUp(self):
        self.slots = [{"weekday": d, "start_time": "18:00", "end_time": "20:00"} for d in range(7)]

    def test_sessions_per_week_and_no_overlap(self):
        existing = []
        start, end = date(2026, 12, 7), date(2026, 12, 20)   # exactly 2 weeks
        self.assertEqual(len(plan_sessions(self.slots, GUITAR, existing, start, end)), 8)
        self.assertEqual(len(plan_sessions(self.slots, RUNNING, existing, start, end)), 4)
        for day in {s["session_date"] for s in existing}:
            times = sorted((s["start_time"], s["end_time"]) for s in existing if s["session_date"] == day)
            for (_, e1), (s2, _) in zip(times, times[1:]):
                self.assertLessEqual(e1, s2)

    def test_reschedule_skips_days_with_same_hobby(self):
        existing = [{"session_date": "2026-12-08", "start_time": "18:00", "end_time": "18:30"}]
        slot = next_free_slot(self.slots, existing, date(2026, 12, 7), date(2026, 12, 20), 30, {"2026-12-08"})
        self.assertEqual(slot["session_date"], "2026-12-09")


if __name__ == "__main__":
    unittest.main()
