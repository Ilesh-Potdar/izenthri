"""
export_scenarios_pdf.py: writes docs/test-scenarios.pdf, a detailed record of the 5 test scenarios.

For every scenario user (emails ending in @scenario.izenthri) it lists:
  - the story and what result we expect
  - profile, free time, hobbies and goals
  - the Before / After report (same numbers as the website, using app.report_data)
  - a chart of the daily Happiness Index
  - EVERY planned session (date, practice step, done / missed)
  - EVERY daily check-in (every answer, the scores, the honesty check result)
  - EVERY 2-week check-up (every answer, the scores)

Run (after python seed_demo.py):
    python export_scenarios_pdf.py
"""

import json
import os
from datetime import date

from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.graphics.widgets.markers import makeMarker
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

import questions as Q
import scoring
from app import app, report_data
from database import connect
from seed_demo import SCENARIOS

OUTPUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs", "test-scenarios.pdf")

# Colours of the website
RED = colors.HexColor("#9b2c1f")
GOLD = colors.HexColor("#b88a3e")
INK = colors.HexColor("#2a1d15")
INK2 = colors.HexColor("#5a4a3c")
MUTED = colors.HexColor("#8b7a66")
PAPER = colors.HexColor("#faf5e9")
PAPER3 = colors.HexColor("#ece0c6")
LINE = colors.HexColor("#d4c29c")
GOOD = colors.HexColor("#4f7a32")
BAD = colors.HexColor("#a8321f")
WARN = colors.HexColor("#9a6a12")

# ----------------------------------------------------------------------------
# Text styles
# ----------------------------------------------------------------------------
base = getSampleStyleSheet()
H1 = ParagraphStyle("H1", parent=base["Title"], fontName="Times-Bold", fontSize=26, leading=30, textColor=INK, alignment=0, spaceAfter=6)
H2 = ParagraphStyle("H2", parent=base["Heading2"], fontName="Times-Bold", fontSize=16, leading=20, textColor=INK, spaceBefore=12, spaceAfter=6)
H3 = ParagraphStyle("H3", parent=base["Heading3"], fontName="Helvetica-Bold", fontSize=8.5, leading=11, textColor=RED, spaceBefore=10, spaceAfter=4)
BODY = ParagraphStyle("Body", parent=base["Normal"], fontName="Helvetica", fontSize=9.5, leading=13.5, textColor=INK2)
SMALL = ParagraphStyle("Small", parent=BODY, fontSize=7.4, leading=9.2)
CELL = ParagraphStyle("Cell", parent=BODY, fontSize=7.6, leading=9.4, textColor=INK)
CELLB = ParagraphStyle("CellB", parent=CELL, fontName="Helvetica-Bold")
QUOTE = ParagraphStyle("Quote", parent=BODY, fontName="Times-Italic", fontSize=11.5, leading=16, textColor=INK)
CENTER = ParagraphStyle("Center", parent=BODY, alignment=TA_CENTER)


def p(text, style=CELL):
    return Paragraph(str(text), style)


def table(rows, widths, header=True, zebra=True, extra=None):
    """A table in the website's style. rows = list of lists (strings or Paragraphs)."""
    t = Table([[c if not isinstance(c, str) else p(c, CELLB if header and i == 0 else CELL) for c in r]
               for i, r in enumerate(rows)], colWidths=widths, repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("TOPPADDING", (0, 0), (-1, -1), 3.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), PAPER3), ("LINEBELOW", (0, 0), (-1, 0), 1, GOLD)]
    if zebra:
        for i in range(1 if header else 0, len(rows)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), PAPER))
    t.setStyle(TableStyle(style + (extra or [])))
    return t


def label_of(scale, value):
    return dict(scale).get(int(value), str(value)) if value is not None else "-"


def nice(day_text, fmt="%a %d %b"):
    return date.fromisoformat(day_text).strftime(fmt)


def r0(x):
    return "-" if x is None else str(int(round(x)))


def verdict_colour(text):
    return GOOD if "improvement" in text else BAD if "decrease" in text else INK2


# ----------------------------------------------------------------------------
# Chart of the daily index (with the 2-week check-ups as big dots)
# ----------------------------------------------------------------------------

def index_chart(checkins, checkups, start, width=760, height=150):
    d = Drawing(width, height + 20)
    plot = LinePlot()
    plot.x, plot.y, plot.width, plot.height = 34, 18, width - 50, height - 10
    day_no = lambda t: (date.fromisoformat(t) - start).days
    reliable = [(day_no(c["checkin_date"]), c["happiness_index"]) for c in checkins if c["validity_score"] >= scoring.MIN_VALIDITY]
    flagged = [(day_no(c["checkin_date"]), c["happiness_index"]) for c in checkins if c["validity_score"] < scoring.MIN_VALIDITY]
    ups = [(day_no(c["taken_on"]), c["happiness_index"]) for c in checkups]
    data = [reliable or [(0, 0)], ups or [(0, 0)], flagged or [(-5, -5)]]
    plot.data = data
    plot.lines[0].strokeColor = RED
    plot.lines[0].strokeWidth = 1.6
    plot.lines[0].symbol = makeMarker("FilledCircle", size=3, fillColor=RED, strokeColor=RED)
    plot.lines[1].strokeColor = GOLD
    plot.lines[1].strokeWidth = 1
    plot.lines[1].strokeDashArray = [3, 3]
    plot.lines[1].symbol = makeMarker("Circle", size=8, fillColor=colors.white, strokeColor=GOLD, strokeWidth=2)
    plot.lines[2].strokeColor = colors.transparent
    plot.lines[2].symbol = makeMarker("Cross", size=6, fillColor=MUTED, strokeColor=MUTED)
    plot.xValueAxis.valueMin, plot.xValueAxis.valueMax = 0, max([x for x, _ in ups] + [28])
    plot.xValueAxis.valueSteps = list(range(0, int(plot.xValueAxis.valueMax) + 1, 7))
    plot.xValueAxis.labelTextFormat = lambda v: f"Day {int(v)}"
    plot.yValueAxis.valueMin, plot.yValueAxis.valueMax, plot.yValueAxis.valueStep = 0, 100, 25
    for axis in (plot.xValueAxis, plot.yValueAxis):
        axis.labels.fontName, axis.labels.fontSize, axis.labels.fillColor = "Helvetica", 7, MUTED
        axis.strokeColor = LINE
    plot.yValueAxis.visibleGrid, plot.yValueAxis.gridStrokeColor = True, PAPER3
    d.add(plot)
    d.add(String(36, height + 10, "Red line: daily Happiness Index (counted days)   Gold circles: 2-week check-ups   "
                                  "x: days that failed the honesty checks (not counted)",
                 fontName="Helvetica", fontSize=7, fillColor=MUTED))
    return d


# ----------------------------------------------------------------------------
# One scenario
# ----------------------------------------------------------------------------

def scenario_section(db, scenario):
    story = []
    user = db.execute("SELECT * FROM users WHERE email = ?", (scenario["email"],)).fetchone()
    uid = user["id"]
    hobbies = db.execute("SELECT * FROM hobbies WHERE user_id = ? ORDER BY id", (uid,)).fetchall()
    hobby_name = {h["id"]: h["name"] for h in hobbies}
    checkups = db.execute("SELECT * FROM checkups WHERE user_id = ? ORDER BY taken_on, id", (uid,)).fetchall()
    checkins = db.execute("SELECT * FROM checkins WHERE user_id = ? ORDER BY checkin_date", (uid,)).fetchall()
    sessions = db.execute("""SELECT sessions.*, hobbies.name AS hobby FROM sessions JOIN hobbies ON hobbies.id = sessions.hobby_id
                             WHERE sessions.user_id = ? ORDER BY session_date, start_time""", (uid,)).fetchall()
    report = db.execute("SELECT * FROM reports WHERE user_id = ? ORDER BY id DESC LIMIT 1", (uid,)).fetchone()
    slots = db.execute("SELECT * FROM free_slots WHERE user_id = ? ORDER BY weekday, start_time", (uid,)).fetchall()
    start = date.fromisoformat(hobbies[0]["start_date"])

    # --- Title and story ---
    story.append(Paragraph(scenario["title"], ParagraphStyle("T", parent=H3, fontSize=10, spaceBefore=0)))
    story.append(Paragraph(user["name"], H1))
    story.append(Paragraph(scenario["story"], BODY))
    story.append(Spacer(1, 6))
    story.append(table([
        ["Login email", "Password", "Age group", "Occupation", "Plan", "Check-ins", "Check-ups"],
        [user["email"], "DEMO_PASSWORD in .env", user["age_group"], user["occupation"],
         f"{nice(hobbies[0]['start_date'], '%d %b')} to {nice(hobbies[0]['end_date'], '%d %b %Y')} (4 weeks)",
         f"{len(checkins)} daily", f"{len(checkups)} (Before, week 2, After)"],
    ], [120, 105, 60, 60, 160, 70, 145], zebra=False))

    # --- Report (identical numbers to the website) ---
    with app.app_context():
        n = report_data(uid, checkups[0], checkups[-1])
    story.append(Paragraph("Before and After report", H2))
    dims = [["", "Before", "Week 2", "After", "Change", "Verdict"]]
    mid = checkups[1] if len(checkups) > 2 else None
    for d in n["dimensions"]:
        dims.append([p(d["label"], CELLB), r0(d["before"]), r0(mid[d["key"]]) if mid else "-", r0(d["after"]),
                     p(f"<font color='{verdict_colour(d['verdict']).hexval()}'><b>{'+' if d['change'] > 0 else ''}{d['change']}</b></font>"),
                     p(f"<font color='{verdict_colour(d['verdict']).hexval()}'>{d['verdict']}</font>")])
    story.append(table(dims, [130, 70, 70, 70, 80, 160]))
    story.append(Spacer(1, 8))
    tips = json.loads(report["tips"]) if report else []
    summary_block = [Paragraph("Summary (written by the AI from the numbers)", H3), Paragraph(report["summary"] if report else "-", QUOTE),
                     Paragraph("Tips shown to the user", H3)] + [Paragraph(f"{i}. {t}", BODY) for i, t in enumerate(tips, 1)]
    story.append(KeepTogether(summary_block))

    hrows = [["Hobby", "Goal", "Sessions done", "Enjoyment (daily avg)", "Day rating on hobby days vs other days",
              "Happy with progress (Before to After)", "Motivation (Before to After)"]]
    for h in n["hobbies"]:
        hrows.append([p(h["name"], CELLB), h["goal"], f"{h['done']} of {h['planned']} ({h['follow']}%)", r0(h["enjoyment"]),
                      ("-" if h["lift"] is None else f"{'+' if h['lift'] > 0 else ''}{h['lift']} points"),
                      f"{r0(h['progress_before'])} to {r0(h['progress_after'])}",
                      f"{r0(h['motivation_before'])} to {r0(h['motivation_after'])}"])
    story.append(KeepTogether([Paragraph("Each hobby", H3), table(hrows, [70, 150, 85, 80, 120, 130, 105])]))

    story.append(KeepTogether([Paragraph("Patterns", H3), table([
        ["Best weekday", "First week avg", "Last week avg", "Best day", "Hardest day", "Consistency", "Longest streak", "Honesty checks"],
        [n["best_weekday"] or "-", r0(n["first_week"]), r0(n["last_week"]),
         f"{nice(n['best']['checkin_date'], '%d %b')} ({r0(n['best']['happiness_index'])})" if n["best"] else "-",
         f"{nice(n['worst']['checkin_date'], '%d %b')} ({r0(n['worst']['happiness_index'])})" if n["worst"] else "-",
         f"{n['consistency']}% of days", f"{n['longest_streak']} days", f"{n['reliable']} of {n['checkins']} passed"],
    ], [80, 75, 75, 90, 90, 90, 80, 160], zebra=False)]))
    story.append(Spacer(1, 10))
    story.append(KeepTogether([Paragraph("Daily Happiness Index", H3), index_chart(checkins, checkups, start)]))

    # --- Setup ---
    story.append(PageBreak())
    story.append(Paragraph(f"{user['name']}: setup", H2))
    days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    free = {}
    for s in slots:
        free.setdefault(days[s["weekday"]], []).append(f"{s['start_time']}-{s['end_time']}")
    story.append(Paragraph("Free time chosen in step 3: " + "; ".join(f"<b>{d}</b> {', '.join(t)}" for d, t in free.items()), BODY))
    story.append(Spacer(1, 6))
    story.append(table([["Hobby", "Level", "Goal", "Minutes", "Per week", "Words used in questions"]] +
                       [[p(h["name"], CELLB), h["level"], h["goal"], str(h["minutes_per_session"]), str(h["sessions_per_week"]),
                         f"activity: \"{h['activity_phrase']}\"; progress: \"{h['progress_phrase']}\""] for h in hobbies],
                       [80, 70, 190, 50, 50, 320]))

    # --- Sessions ---
    story.append(Paragraph(f"Every planned session ({len(sessions)})", H2))
    status_text = {"done": "<font color='#4f7a32'><b>Done</b></font>", "missed": "<font color='#a8321f'><b>Missed</b></font>",
                   "skipped": "<font color='#9a6a12'>Skipped (no free slot)</font>", "planned": "Planned"}
    srows = [["Date", "Time", "Hobby", "Practice step", "Status"]]
    for s in sessions:
        moved = " (rescheduled)" if s["rescheduled_from"] else ""
        srows.append([nice(s["session_date"]), f"{s['start_time']}-{s['end_time']}", p(s["hobby"], CELLB), s["plan_text"],
                      p(status_text[s["status"]] + moved)])
    story.append(table(srows, [65, 60, 70, 470, 95]))

    # --- Daily check-ins ---
    story.append(PageBreak())
    story.append(Paragraph(f"{user['name']}: every daily check-in ({len(checkins)})", H2))
    story.append(Paragraph("Answers are shown as the user chose them. H / S / M = Happiness, Satisfaction, Motivation; "
                           "Index = their average. Honesty = validity score out of 100 (below 40 = not counted).", SMALL))
    story.append(Spacer(1, 4))
    drows = [["Date", "Overall day", "Stressed / down", "Satisfied with day", "Hobby sessions today",
              "Looking forward to next", "H", "S", "M", "Index", "Honesty"]]
    for c in checkins:
        ans = {}
        for a in db.execute("SELECT * FROM answers WHERE source_type = 'checkin' AND source_id = ?", (c["id"],)):
            ans[(a["question_code"], a["hobby_id"])] = a["value"]
        sess = []
        for hid in [k[1] for k in ans if k[0] == "T-DONE"]:
            did = label_of(Q.DONE3, ans[("T-DONE", hid)])
            line = f"<b>{hobby_name[hid]}</b>: {did}"
            if ("T-ENJ", hid) in ans:
                line += f"; enjoyed: {label_of(Q.AMOUNT5, ans[('T-ENJ', hid)])}; progress: {label_of(Q.SATISFIED5, ans[('T-PROG', hid)])}"
            sess.append(line)
        nxt = [f"{hobby_name[k[1]]}: {label_of(Q.AMOUNT5, v)}" for k, v in ans.items() if k[0] == "T-NEXT"]
        attention = [k for k in ans if k[0] == "AC"]
        flags = [scoring.VALIDITY_LABELS[f] for f in c["validity_notes"].split(",") if f]
        valid_colour = "#4f7a32" if c["validity_score"] >= scoring.RELIABLE else "#9a6a12" if c["validity_score"] >= scoring.MIN_VALIDITY else "#a8321f"
        honesty = f"<font color='{valid_colour}'><b>{c['validity_score']}</b></font>"
        if flags:
            honesty += "<br/>" + "; ".join(flags)
        if attention:
            honesty += "<br/><font color='#8b7a66'>(attention check asked)</font>"
        honesty += f"<br/><font color='#8b7a66'>{int(c['total_seconds'])} s total</font>"
        drows.append([nice(c["checkin_date"]), label_of(Q.FACES5, ans.get(("D-MOOD", None))),
                      label_of(Q.AMOUNT5, ans.get(("D-LOW", None))), label_of(Q.SATISFIED5, ans.get(("D-SAT", None))),
                      p("<br/>".join(sess) or "<font color='#8b7a66'>No session planned</font>"),
                      p("<br/>".join(nxt) or "-"), r0(c["happiness"]), r0(c["satisfaction"]), r0(c["motivation"]),
                      p(f"<b>{r0(c['happiness_index'])}</b>"), p(honesty)])
    story.append(table(drows, [58, 52, 58, 62, 200, 92, 24, 24, 24, 34, 132]))

    # --- 2-week check-ups ---
    story.append(PageBreak())
    story.append(Paragraph(f"{user['name']}: every 2-week check-up ({len(checkups)})", H2))
    story.append(Paragraph("The same questions every time: WHO-5 well-being (about the last two weeks), the Cantril life "
                           "ladder, 3 statements per hobby, one attention check and one 'too good to be true' statement.", SMALL))
    story.append(Spacer(1, 4))
    names = ["Before", "Week 2", "After"][:len(checkups)] if len(checkups) <= 3 else [f"Check-up {i + 1}" for i in range(len(checkups))]
    qs = Q.build_checkup([dict(h) for h in hobbies])
    answers_by = []
    for cu in checkups:
        answers_by.append({(a["question_code"], a["hobby_id"]): a["value"] for a in
                           db.execute("SELECT * FROM answers WHERE source_type = 'checkup' AND source_id = ?", (cu["id"],))})
    crow = [["Question"] + [f"{nm}<br/>{nice(cu['taken_on'], '%d %b')}" for nm, cu in zip(names, checkups)]]
    crow[0] = [p(x, CELLB) for x in crow[0]]
    for q in qs:
        text = q["text"] if q["code"] != "AC" else "Attention check: " + q["text"]
        crow.append([p(text + (" <font color='#8b7a66'>(reversed)</font>" if q["reverse"] else ""))] +
                    [label_of(q["options"], a.get((q["code"], q["hobby_id"]))) if q["code"] != "LADDER"
                     else r0(a.get(("LADDER", None))) for a in answers_by])
    for key, title in [("who5_score", "WHO-5 score (0-100)"), ("ladder_score", "Ladder score (0-100)"), ("happiness", "Happiness"),
                       ("satisfaction", "Satisfaction"), ("motivation", "Motivation"), ("happiness_index", "HAPPINESS INDEX"),
                       ("validity_score", "Honesty (validity score)")]:
        crow.append([p(f"<b>{title}</b>")] + [p(f"<b>{r0(cu[key])}</b>") for cu in checkups])
    w = 760 - 330
    story.append(table(crow, [330] + [w / len(checkups)] * len(checkups),
                       extra=[("BACKGROUND", (0, len(crow) - 7), (-1, -1), PAPER3)]))
    return story


# ----------------------------------------------------------------------------
# Cover page and explanation
# ----------------------------------------------------------------------------

def cover(db):
    story = [Spacer(1, 30), Paragraph("IZENTHRI · TEST SCENARIOS", ParagraphStyle("k", parent=H3, fontSize=10)),
             Paragraph("Five complete users, from setup to the final Before/After report", H1),
             Paragraph(f"Generated on {date.today().strftime('%d %B %Y')} from the demo database (python seed_demo.py). "
                       "Every entry below was produced by the website's own question builder, scoring code, honesty "
                       "checks, scheduler and report code, so the numbers match what you see after logging in.", BODY),
             Spacer(1, 14)]
    rows = [["Scenario", "User / login email", "Hobbies", "Before", "Week 2", "After", "Result", "Check-ins counted"]]
    for sc in SCENARIOS:
        u = db.execute("SELECT * FROM users WHERE email = ?", (sc["email"],)).fetchone()
        cu = db.execute("SELECT * FROM checkups WHERE user_id = ? ORDER BY taken_on", (u["id"],)).fetchall()
        hs = ", ".join(h["name"] for h in db.execute("SELECT name FROM hobbies WHERE user_id = ?", (u["id"],)))
        ck = db.execute("SELECT COUNT(*), SUM(validity_score >= ?) FROM checkins WHERE user_id = ?", (scoring.MIN_VALIDITY, u["id"])).fetchone()
        verdict = scoring.change_label(cu[0]["happiness_index"], cu[-1]["happiness_index"])
        rows.append([p(sc["title"][3:], CELLB), p(f"{u['name']}<br/><font color='#8b7a66'>{u['email']}</font>"), hs,
                     r0(cu[0]["happiness_index"]), r0(cu[1]["happiness_index"]) if len(cu) > 2 else "-", r0(cu[-1]["happiness_index"]),
                     p(f"<font color='{verdict_colour(verdict).hexval()}'><b>{verdict}</b></font>"), f"{ck[1]} of {ck[0]}"])
    story.append(table(rows, [120, 150, 140, 50, 50, 50, 120, 80]))
    story.append(Spacer(1, 14))
    story.append(Paragraph("All scenario users share one password: the value of DEMO_PASSWORD in the .env file "
                           "(run <b>grep DEMO_PASSWORD .env</b> in the project folder). It is not printed here on purpose.", BODY))

    story.append(Paragraph("How to read this document", H2))
    how = [
        "<b>Daily check-in</b> (every day, 4-7 taps): overall day (Very bad ... Great), stressed or down (Not at all ... Extremely, "
        "reversed), satisfied with the day; for each session planned that day: did you do it, how much you enjoyed it, how happy "
        "you are with your progress; and how much you look forward to your next session.",
        "<b>2-week check-up</b> (day 0 = Before, day 14, day 28 = After): WHO-5 Well-Being Index, Cantril ladder (0-10), "
        "3 statements per hobby, an attention check and a 'too good to be true' statement.",
        "<b>Scores</b> are 0-100. Happiness Index = average of Happiness, Satisfaction and Motivation. A change of 10 points "
        "or more between Before and After is a <b>meaningful</b> change (WHO-5 convention).",
        "<b>Honesty checks</b>: the validity score starts at 100 and loses points for a wrong attention check (-40), "
        "contradicting answers (-20), too-good-to-be-true answers (-15), the same answer everywhere (-25), answering faster "
        "than 1 second per question (-40), saying 'done' when the app shows 'missed' (-20) and a check-up that does not match "
        "the daily answers (-15). 70+ = reliable, 40-69 = use with caution, below 40 = not counted.",
        "<b>'Day rating on hobby days'</b> compares only the 3 general questions (mood, stress, satisfaction) on days the "
        "hobby was done versus days it was not, so the hobby questions themselves don't inflate it.",
    ]
    for line in how:
        story.append(Paragraph("&bull; " + line, BODY))
        story.append(Spacer(1, 3))
    return story


def on_page(canvas, doc):
    canvas.saveState()
    w, h = landscape(A4)
    canvas.setFillColor(colors.HexColor("#f6efdf"))
    canvas.rect(0, 0, w, h, stroke=0, fill=1)
    canvas.setFillColor(RED)
    canvas.roundRect(14 * mm, h - 13 * mm, 5 * mm, 5 * mm, 1.2 * mm, stroke=0, fill=1)
    canvas.setFont("Times-Bold", 10)
    canvas.setFillColor(INK)
    canvas.drawString(21 * mm, h - 12 * mm, "Izenthri")
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawRightString(w - 14 * mm, h - 12 * mm, "Test scenarios · EDI Group 13 · VIT Pune")
    canvas.drawRightString(w - 14 * mm, 9 * mm, f"Page {doc.page}")
    canvas.setStrokeColor(LINE)
    canvas.line(14 * mm, h - 15 * mm, w - 14 * mm, h - 15 * mm)
    canvas.restoreState()


def main():
    db = connect()
    story = cover(db)
    for sc in SCENARIOS:
        story.append(PageBreak())
        story += scenario_section(db, sc)
    os.makedirs(os.path.dirname(OUTPUT), exist_ok=True)
    doc = SimpleDocTemplate(OUTPUT, pagesize=landscape(A4), leftMargin=14 * mm, rightMargin=14 * mm,
                            topMargin=20 * mm, bottomMargin=15 * mm, title="Izenthri test scenarios",
                            author="EDI Group 13")
    doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
    print("Written:", OUTPUT)


if __name__ == "__main__":
    main()
