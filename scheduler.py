"""
scheduler.py: puts hobby sessions into the user's free time.

Our own code does the placing (not the AI), so sessions never overlap and always fit
inside the free slots the user gave us.

Times are handled as "minutes after midnight": "18:30" -> 1110. That makes comparing
and adding times simple integer maths.
"""

from datetime import date, timedelta


def to_minutes(text):
    """'18:30' -> 1110"""
    hours, minutes = text.split(":")
    return int(hours) * 60 + int(minutes)


def to_time(minutes):
    """1110 -> '18:30'"""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def slots_by_weekday(free_slots):
    """Rows from the free_slots table -> {weekday: [(start, end), ...]} in minutes."""
    result = {day: [] for day in range(7)}
    for slot in free_slots:
        result[slot["weekday"]].append((to_minutes(slot["start_time"]), to_minutes(slot["end_time"])))
    for day in result:
        result[day].sort()
    return result


def find_gap(day_slots, busy, length):
    """Earliest start time where `length` minutes fit inside a free slot without
    overlapping anything in `busy`. Returns None if there is no room."""
    for slot_start, slot_end in day_slots:
        # A session can start at the beginning of the slot or right after a busy block.
        possible_starts = [slot_start] + [end for start, end in busy if slot_start <= end < slot_end]
        for start in sorted(possible_starts):
            end = start + length
            if end > slot_end:
                continue
            overlaps = any(start < b_end and b_start < end for b_start, b_end in busy)
            if not overlaps:
                return start
    return None


def busy_on(day_text, existing):
    """The (start, end) minutes already taken on one day."""
    return [(to_minutes(s["start_time"]), to_minutes(s["end_time"]))
            for s in existing if s["session_date"] == day_text]


def plan_sessions(free_slots, hobby, existing, start_date, end_date):
    """Choose dates and times for every session of one hobby.

    free_slots: the user's free_slots rows
    hobby:      dict with minutes_per_session and sessions_per_week
    existing:   list of sessions already planned (dicts with session_date, start_time,
                end_time). New sessions are added to it, so the next hobby sees them.
    Returns a list of {"session_date", "start_time", "end_time"} dicts.
    """
    weekly = slots_by_weekday(free_slots)
    length = hobby["minutes_per_session"]
    per_week = hobby["sessions_per_week"]
    planned = []

    week_start = start_date
    while week_start <= end_date:
        # The (up to) 7 days of this week that are inside the plan
        days = [week_start + timedelta(days=i) for i in range(7)
                if week_start + timedelta(days=i) <= end_date]

        # Days that still have room for one session
        candidates = [d for d in days
                      if find_gap(weekly[d.weekday()], busy_on(d.isoformat(), existing), length) is not None]

        # Spread the sessions across the week (e.g. 3 sessions -> around the 1st, 3rd and 5th
        # free day), but prefer days that are still quiet, so hobbies don't all pile up on one evening.
        if len(candidates) <= per_week:
            chosen = candidates
        else:
            chosen = []
            for i in range(per_week):
                ideal = int(i * len(candidates) / per_week)
                left = [d for d in candidates if d not in chosen]
                best = min(left, key=lambda d: (len(busy_on(d.isoformat(), existing)),
                                                abs(candidates.index(d) - ideal)))
                chosen.append(best)
            chosen.sort()

        for day in chosen:
            day_text = day.isoformat()
            start = find_gap(weekly[day.weekday()], busy_on(day_text, existing), length)
            session = {"session_date": day_text, "start_time": to_time(start),
                       "end_time": to_time(start + length)}
            existing.append(session)
            planned.append(session)

        week_start += timedelta(days=7)

    return planned


def next_free_slot(free_slots, existing, after_day, end_date, length, hobby_dates):
    """For rescheduling: the first free time after `after_day` (and up to end_date)
    on a day that doesn't already have a session of the same hobby.

    Returns {"session_date", "start_time", "end_time"} or None if nothing fits.
    """
    weekly = slots_by_weekday(free_slots)
    day = after_day + timedelta(days=1)
    while day <= end_date:
        day_text = day.isoformat()
        if day_text not in hobby_dates:
            start = find_gap(weekly[day.weekday()], busy_on(day_text, existing), length)
            if start is not None:
                return {"session_date": day_text, "start_time": to_time(start),
                        "end_time": to_time(start + length)}
        day += timedelta(days=1)
    return None


def parse_date(text):
    """'2026-12-05' -> date(2026, 12, 5)"""
    return date.fromisoformat(text)
