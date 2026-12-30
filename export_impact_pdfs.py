"""
export_impact_pdfs.py: makes the two presentation documents in docs/:

  docs/izenthri-problem-and-impact.pdf  -> problem statement, root causes, solution, impact (A4, 5 pages)
  docs/izenthri-poster.pdf              -> the project poster (A3, one page, printable)

Run:  python export_impact_pdfs.py
(The poster's "results from testing" come from the test scenarios: run python seed_demo.py first.)
"""

import os
import sqlite3

from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.graphics import renderPDF
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A3, A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table,
                                TableStyle)

BASE = os.path.dirname(os.path.abspath(__file__))
DOCS = os.path.join(BASE, "docs")
GITHUB = "https://github.com/Ilesh-Potdar/izenthri"

# ----------------------------------------------------------------------------
# Fonts (Georgia + Arial come with macOS and Windows; fall back to built-in fonts)
# ----------------------------------------------------------------------------
SERIF, SERIF_B, SERIF_I, SANS, SANS_B, SANS_I = "Times-Roman", "Times-Bold", "Times-Italic", "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"
FONT_DIRS = ["/System/Library/Fonts/Supplemental", "/Library/Fonts", "C:/Windows/Fonts"]


def register(name, *files):
    for d in FONT_DIRS:
        for f in files:
            path = os.path.join(d, f)
            if os.path.exists(path):
                pdfmetrics.registerFont(TTFont(name, path))
                return True
    return False


if register("Georgia", "Georgia.ttf", "georgia.ttf") and register("Georgia-Bold", "Georgia Bold.ttf", "georgiab.ttf") \
        and register("Georgia-Italic", "Georgia Italic.ttf", "georgiai.ttf"):
    SERIF, SERIF_B, SERIF_I = "Georgia", "Georgia-Bold", "Georgia-Italic"
if register("Arial", "Arial.ttf", "arial.ttf") and register("Arial-Bold", "Arial Bold.ttf", "arialbd.ttf") \
        and register("Arial-Italic", "Arial Italic.ttf", "ariali.ttf"):
    SANS, SANS_B, SANS_I = "Arial", "Arial-Bold", "Arial-Italic"

from reportlab.pdfbase.pdfmetrics import registerFontFamily
if SANS == "Arial":
    registerFontFamily("Arial", normal="Arial", bold="Arial-Bold", italic="Arial-Italic", boldItalic="Arial-Bold")
if SERIF == "Georgia":
    registerFontFamily("Georgia", normal="Georgia", bold="Georgia-Bold", italic="Georgia-Italic", boldItalic="Georgia-Bold")
ARROW = "\u2192" if SANS == "Arial" else "to"

# Website colours
RED = colors.HexColor("#9b2c1f")
RED_D = colors.HexColor("#6e1a10")
GOLD = colors.HexColor("#b88a3e")
GOLD_L = colors.HexColor("#f1e3c2")
INK = colors.HexColor("#2a1d15")
INK2 = colors.HexColor("#5a4a3c")
MUTED = colors.HexColor("#8b7a66")
PAPER = colors.HexColor("#f6efdf")
PAPER2 = colors.HexColor("#fbf6ea")
PAPER3 = colors.HexColor("#ece0c6")
LINE = colors.HexColor("#d4c29c")
HAPPY = colors.HexColor("#c8902e")
SATISFY = colors.HexColor("#2f4c6e")
MOTIVATE = colors.HexColor("#5f7a3a")
CREAM = colors.HexColor("#fbf3e3")

# ----------------------------------------------------------------------------
# The facts (all sourced; see SOURCES)
# ----------------------------------------------------------------------------
PROBLEM_STATEMENT = (
    "Young adults are told that hobbies protect their mental well-being, yet they have no practical way to "
    "fit a hobby into a busy week, stay with it long enough for it to become a habit, or honestly find out "
    "whether it is making them any happier. Most hobbies are abandoned, stress goes unmanaged, and one of "
    "the simplest, free forms of prevention is wasted."
)

STATS = [
    ("1 in 20", "people in India live with depression", "National Mental Health Survey, NIMHANS 2015-16"),
    ("84.5%", "of people with a mental disorder in India were not getting treatment", "National Mental Health Survey, 2015-16"),
    ("51%", "of 18-24s in an online India survey were 'distressed or struggling'", "Sapien Labs, 2023"),
    ("66 days", "average time to form a habit, and about half still had not after 84 days", "Lally et al., 2010"),
]

HOBBY_EVIDENCE = ("A study of 93,263 people in 16 countries (Nature Medicine, 2023) linked having a hobby to fewer "
                  "depressive symptoms and higher life satisfaction. The benefit is real, but nobody shows an "
                  "individual whether it is working for them.")

CAUSES = [
    ("No time, no plan", "Hobbies lose to classes, work and screens because nobody turns 'I want to start guitar' "
     "into concrete sessions inside a real weekly timetable.",
     "Tap-to-choose free-time grid and an automatic weekly plan with a specific practice step for every session."),
    ("Motivation fades before the habit forms", "A habit takes about 66 days on average. Missed sessions pile up, "
     "people feel guilty and quit in the first weeks.",
     "Missed sessions are rescheduled automatically; a 30-second daily check-in, streaks and an AI coach note keep people going."),
    ("The benefit is invisible", "Well-being changes slowly. Without a before/after comparison, people cannot see "
     "whether the hobby helps, so it is the first thing dropped when life gets busy.",
     "A Before vs After report every 4 weeks shows the change in the Happiness Index and which hobby lifts their day the most."),
    ("Tools measure activity, not happiness", "Habit apps count streaks; mood apps track mood. Neither links what you "
     "did to how you feel, so the real question goes unanswered.",
     "Each day's mood is linked to the sessions done: 'you rate your day 9 points higher on running days'."),
    ("Self-reports are unreliable", "Careless or socially desirable answers are a well-documented problem in "
     "online questionnaires (Meade & Craig, 2012). Fake data gives fake conclusions.",
     "Validated scales (WHO-5, Cantril ladder) plus honesty checks: attention checks, contradictions, rushing and "
     "app-vs-answer mismatch. Unreliable days are excluded."),
    ("Support is reactive, not preventive", "Most help reaches people only after they are unwell, and the treatment "
     "gap is huge. Healthy young people have few free tools to build well-being early.",
     "A free, web-based self-care tool for anyone, at any time, with no app install, no cost and no stigma."),
]

SOLUTION_STEPS = [
    ("Plan", "Type your hobbies and tap when you're free. Get a week-by-week practice plan made for your hobby, level and goal."),
    ("Practise", "Sessions sit in the free time you chose. Missed one? It moves to your next free slot."),
    ("Check in", "30 seconds each evening, plus a 1-minute check-up every 2 weeks, with honesty checks built in."),
    ("See the truth", "Every 4 weeks: Before vs After Happiness Index, what changed, which hobby helps most, and 3 tips."),
]

SOURCES = [
    "Mak, H. W., Noguchi, T., Bone, J. K., ... & Fancourt, D. (2023). Hobby engagement and mental wellbeing among "
    "people aged 65 years and older in 16 countries. Nature Medicine, 29, 2233-2240. (Observational; shows association.)",
    "Lally, P., van Jaarsveld, C. H. M., Potts, H. W. W., & Wardle, J. (2010). How are habits formed: Modelling habit "
    "formation in the real world. European Journal of Social Psychology, 40(6), 998-1009.",
    "NIMHANS (2016). National Mental Health Survey of India, 2015-16. Overall treatment gap 84.5% "
    "(survey summary: mohfw.gov.in; pubmed.gov/32126902).",
    "Sapien Labs (2023), Mental State of the World / India youth findings, as reported by Deloitte India.",
    "Meade, A. W., & Craig, S. B. (2012). Identifying careless responses in survey data. Psychological Methods, 17(3), 437-455.",
    "Topp, C. W., Ostergaard, S. D., Sondergaard, S., & Bech, P. (2015). The WHO-5 Well-Being Index: a systematic "
    "review of the literature. Psychotherapy and Psychosomatics, 84(3), 167-176.",
    "United Nations. Sustainable Development Goal 3, Target 3.4 (promote mental health and well-being).",
]


def scenario_results():
    """(name, situation, before, after) for the 5 test scenarios, read from the demo database."""
    path = os.path.join(BASE, "izenthri.db")
    labels = {"ananya": "Steady improver", "kabir": "No real change", "sneha": "Overcommitted",
              "vikram": "Careless answerer", "priya": "Dip, then recovery"}
    if not os.path.exists(path):
        return []
    db = sqlite3.connect(path)
    rows = []
    for key, label in labels.items():
        u = db.execute("SELECT id FROM users WHERE email = ?", (f"{key}@scenario.izenthri",)).fetchone()
        if not u:
            continue
        c = db.execute("SELECT happiness_index FROM checkups WHERE user_id = ? ORDER BY taken_on", (u[0],)).fetchall()
        if len(c) >= 2:
            rows.append((key.capitalize(), label, round(c[0][0]), round(c[-1][0])))
    return rows


# ============================================================================
# 1. Problem, cause, solution and impact document (A4)
# ============================================================================

def styles():
    s = {}
    s["kicker"] = ParagraphStyle("k", fontName=SANS_B, fontSize=8.5, leading=11, textColor=RED, spaceAfter=4)
    s["title"] = ParagraphStyle("t", fontName=SERIF_B, fontSize=30, leading=35, textColor=INK, spaceAfter=8)
    s["h1"] = ParagraphStyle("h1", fontName=SERIF_B, fontSize=18, leading=22, textColor=INK, spaceBefore=16, spaceAfter=8)
    s["h2"] = ParagraphStyle("h2", fontName=SANS_B, fontSize=10.5, leading=14, textColor=RED, spaceBefore=8, spaceAfter=3)
    s["body"] = ParagraphStyle("b", fontName=SANS, fontSize=10, leading=14.5, textColor=INK2, spaceAfter=6)
    s["lead"] = ParagraphStyle("l", fontName=SERIF, fontSize=12.5, leading=18, textColor=INK, spaceAfter=8)
    s["quote"] = ParagraphStyle("q", fontName=SERIF_I, fontSize=13.5, leading=20, textColor=CREAM, alignment=TA_LEFT)
    s["cell"] = ParagraphStyle("c", fontName=SANS, fontSize=8.8, leading=12, textColor=INK2)
    s["cellb"] = ParagraphStyle("cb", parent=s["cell"], fontName=SANS_B, textColor=INK)
    s["small"] = ParagraphStyle("s", fontName=SANS, fontSize=7.8, leading=10.5, textColor=MUTED)
    s["big"] = ParagraphStyle("big", fontName=SERIF_B, fontSize=26, leading=28, textColor=RED, alignment=TA_CENTER)
    s["bigcap"] = ParagraphStyle("bc", fontName=SANS, fontSize=8.5, leading=11, textColor=INK2, alignment=TA_CENTER)
    return s


def box(content, bg, pad=14, border=None):
    t = Table([[content]], colWidths=[None])
    st = [("BACKGROUND", (0, 0), (-1, -1), bg), ("LEFTPADDING", (0, 0), (-1, -1), pad),
          ("RIGHTPADDING", (0, 0), (-1, -1), pad), ("TOPPADDING", (0, 0), (-1, -1), pad),
          ("BOTTOMPADDING", (0, 0), (-1, -1), pad)]
    if border:
        st.append(("BOX", (0, 0), (-1, -1), 0.8, border))
    t.setStyle(TableStyle(st))
    return t


def grid(rows, widths, header=True, extra=None):
    t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
    st = [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINE),
          ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
          ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]
    if header:
        st += [("BACKGROUND", (0, 0), (-1, 0), PAPER3), ("LINEBELOW", (0, 0), (-1, 0), 1.2, GOLD)]
    t.setStyle(TableStyle(st + (extra or [])))
    return t


def doc_page(c, d):
    w, h = A4
    c.saveState()
    c.setFillColor(PAPER)
    c.rect(0, 0, w, h, stroke=0, fill=1)
    draw_seal(c, 21 * mm, h - 13.4 * mm, 3 * mm)
    c.setFont(SERIF_B, 10)
    c.setFillColor(INK)
    c.drawString(26 * mm, h - 14.6 * mm, "Izenthri")
    c.setFont(SANS, 7.5)
    c.setFillColor(MUTED)
    c.drawRightString(w - 18 * mm, h - 14.6 * mm, "Problem, cause, solution and impact  ·  Group 13, IT-B  ·  VIT Pune")
    c.setStrokeColor(LINE)
    c.line(18 * mm, h - 18 * mm, w - 18 * mm, h - 18 * mm)
    c.drawRightString(w - 18 * mm, 10 * mm, f"{d.page}")
    c.restoreState()


def make_document(path):
    s = styles()
    W = A4[0] - 36 * mm
    story = []

    # --- Title ---
    story += [Spacer(1, 6), Paragraph("EDI PROJECT  ·  GROUP 13  ·  IT-B  ·  VIT PUNE", s["kicker"]),
              Paragraph("Izenthri: turning hobbies into measurable well-being", s["title"]),
              Paragraph("AI-powered hobby planner with an honest Happiness Index. Guide: Prof. Dr. Ashutosh Kulkarni.", s["body"]),
              Spacer(1, 8)]

    # --- Problem statement ---
    story.append(box(Paragraph(f"<font name='{SANS_B}' size='8.5' color='#f1e3c2'>PROBLEM STATEMENT</font><br/><br/>"
                               + PROBLEM_STATEMENT, s["quote"]), RED, pad=18))
    story.append(Spacer(1, 14))

    # --- The problem in numbers ---
    story.append(Paragraph("The problem in numbers", s["h1"]))
    cells = [[Paragraph(n, s["big"]) for n, _, _ in STATS],
             [Paragraph(t, s["bigcap"]) for _, t, _ in STATS],
             [Paragraph(src, ParagraphStyle("src", parent=s["small"], alignment=TA_CENTER)) for _, _, src in STATS]]
    t = Table(cells, colWidths=[W / 4] * 4)
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PAPER2), ("BOX", (0, 0), (-1, -1), 0.6, LINE),
                           ("LINEAFTER", (0, 0), (-2, -1), 0.6, LINE), ("TOPPADDING", (0, 0), (-1, 0), 12),
                           ("BOTTOMPADDING", (0, -1), (-1, -1), 10), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story.append(t)
    story.append(Spacer(1, 10))
    story.append(Paragraph(HOBBY_EVIDENCE, s["lead"]))

    story.append(Paragraph("Who is affected", s["h2"]))
    story.append(Paragraph(
        "<b>College students (18-24)</b> juggling classes, exams and placements, and <b>young professionals</b> with long "
        "working hours. They want a balanced life and often start hobbies such as music, sport, art or reading, but "
        "rarely keep them up. The cost is personal (stress, burnout, a sense of failure) and collective: colleges and "
        "companies run wellness programmes without any evidence of what actually helps.", s["body"]))

    # --- Root causes ---
    story.append(PageBreak())
    story.append(Paragraph("Why it happens: six root causes", s["h1"]))
    story.append(Paragraph("Each cause is real and documented. Izenthri was designed so that every cause has a "
                           "direct answer in the product.", s["body"]))
    rows = [[Paragraph("<b>Root cause</b>", s["cellb"]), Paragraph("<b>What happens</b>", s["cellb"]),
             Paragraph("<b>How Izenthri solves it</b>", s["cellb"])]]
    for i, (cause, what, fix) in enumerate(CAUSES, 1):
        rows.append([Paragraph(f"<font color='#9b2c1f'><b>{i}.</b></font> <b>{cause}</b>", s["cellb"]),
                     Paragraph(what, s["cell"]), Paragraph(fix, s["cell"])])
    story.append(grid(rows, [W * 0.22, W * 0.39, W * 0.39],
                      extra=[("BACKGROUND", (2, 1), (2, -1), colors.HexColor("#f3ead2"))]))

    # --- Solution ---
    story.append(Paragraph("Our solution: Izenthri", s["h1"]))
    story.append(Paragraph(
        "A free web application that plans a hobby around the user's real week, keeps them going through the "
        "difficult first weeks, and measures, honestly and with validated research scales, whether the hobby is "
        "improving their well-being.", s["lead"]))
    steps = [[Paragraph(f"<font name='{SERIF_B}' size='20' color='#9b2c1f'>{i}</font>", s["cell"]),
              Paragraph(f"<b>{name}</b><br/>{text}", s["cell"])] for i, (name, text) in enumerate(SOLUTION_STEPS, 1)]
    st = Table(steps, colWidths=[12 * mm, W - 12 * mm])
    st.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, -2), 0.5, LINE),
                            ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7)]))
    story.append(st)

    story.append(Paragraph("The Happiness Index (0-100)", s["h2"]))
    idx = [[Paragraph("<b>Happiness</b>", s["cellb"]), Paragraph("<b>Satisfaction</b>", s["cellb"]),
            Paragraph("<b>Motivation</b>", s["cellb"]), Paragraph("<b>Honesty checks</b>", s["cellb"])],
           [Paragraph("WHO-5 Well-Being Index (World Health Organization), plus daily mood and enjoyment of sessions.", s["cell"]),
            Paragraph("Cantril life ladder (Gallup) plus satisfaction with hobby progress.", s["cell"]),
            Paragraph("Wanting to make time for the hobby, minus how much of a struggle starting feels, plus sessions actually done.", s["cell"]),
            Paragraph("Validity score from attention checks, contradictions, rushing, too-good-to-be-true answers and app-vs-answer mismatch.", s["cell"])]]
    it = grid(idx, [W / 4] * 4, extra=[("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#f5e6c4")),
                                         ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#dfe6ef")),
                                         ("BACKGROUND", (2, 0), (2, 0), colors.HexColor("#e5ecd3"))])
    story.append(it)
    story.append(Paragraph("A change of 10 points or more between Before and After counts as meaningful, the convention "
                           "used for the WHO-5 (Topp et al., 2015).", s["small"]))

    # --- Impact ---
    story.append(PageBreak())
    story.append(Paragraph("The impact we create", s["h1"]))
    impact = [
        ("For each user",
         "A personal, evidence-based answer instead of guesswork: <i>'running lifts my day by 9 points; guitar doesn't'</i>. "
         "They keep what works, change what doesn't, and build a habit that fits their life. Daily reflection on mood "
         "and stress is itself a recognised well-being practice."),
        ("For colleges and companies",
         "An anonymous, aggregate view (no names, no individual answers) of which activities improve well-being, so "
         "wellness and counselling cells can run evidence-based programmes instead of guessing."),
        ("For research",
         "An honest, structured, validity-checked dataset on hobbies and well-being among Indian young adults, a group "
         "the large international studies do not cover."),
        ("For society",
         "Prevention at almost zero cost: a free tool that helps healthy young people protect their mental well-being "
         "before problems start. Supports UN Sustainable Development Goal 3, Target 3.4."),
    ]
    rows = [[Paragraph(f"<b>{k}</b>", ParagraphStyle("ik", parent=s["cellb"], fontSize=10.5, textColor=RED)),
             Paragraph(v, ParagraphStyle("iv", parent=s["cell"], fontSize=9.6, leading=13.5))] for k, v in impact]
    story.append(grid(rows, [W * 0.24, W * 0.76], header=False))

    story.append(Paragraph("What makes it different", s["h2"]))
    diff = [[Paragraph(x, s["cellb"]) for x in ["", "Habit apps", "Mood journals", "Calendars", "Izenthri"]]]
    for feature, marks in [("Plans the hobby into your free time", "--Y Y"), ("Personal practice steps for your goal", "---Y"),
                           ("Measures well-being with validated scales", "-~-Y"), ("Links mood to what you actually did", "---Y"),
                           ("Detects careless or fake answers", "---Y"), ("Before vs After report with a clear verdict", "---Y")]:
        marks = marks.replace(" ", "")
        sym = {"Y": "<font color='#4f7a32'><b>Yes</b></font>", "-": "<font color='#8b7a66'>No</font>",
               "~": "<font color='#9a6a12'>Partly</font>"}
        diff.append([Paragraph(feature, s["cell"])] + [Paragraph(sym[m], s["cell"]) for m in marks])
    story.append(grid(diff, [W * 0.40, W * 0.15, W * 0.15, W * 0.15, W * 0.15],
                      extra=[("BACKGROUND", (4, 1), (4, -1), colors.HexColor("#efe3c8"))]))

    story.append(Paragraph("How we will prove the impact", s["h2"]))
    kpi = [[Paragraph(x, s["cellb"]) for x in ["Measure", "How Izenthri records it", "Target (4-week pilot)"]]]
    for a, b, c in [("Well-being change", "Before vs After Happiness Index", "40%+ of users improve by 10+ points"),
                    ("Follow-through", "Sessions done / sessions planned", "60%+ on average"),
                    ("Engagement", "Days checked in / days in plan", "70%+"),
                    ("Honest data", "Check-ins passing the honesty checks", "90%+ reliable"),
                    ("Usefulness", "'Did the report change what you do?'", "Majority say yes")]:
        kpi.append([Paragraph(a, s["cellb"]), Paragraph(b, s["cell"]), Paragraph(c, s["cell"])])
    story.append(grid(kpi, [W * 0.25, W * 0.42, W * 0.33]))
    story.append(Paragraph(
        "<b>Pilot plan:</b> 20-30 VIT students, 4 weeks (one full Before to After cycle), informed consent, anonymous "
        "export. <b>At scale:</b> if one college of 1,000 students used Izenthri for a semester and the 40% target held, "
        "around 400 students would see a meaningful, measured improvement in well-being, at no cost to them or the college. "
        "(Illustrative target, to be confirmed by the pilot.)", s["body"]))

    # --- Status and evidence so far ---
    story.append(Paragraph("Where the project stands", s["h1"]))
    story.append(Paragraph(
        "Izenthri is <b>fully built, tested and online</b>: a Flask web application with AI personalisation (Google "
        "Gemini), an admin panel, 22 automated tests and a public GitHub repository. Five complete "
        "4-week <b>test scenarios</b> (simulated users) produced exactly the expected Before/After results, from a "
        "steady improver to an overcommitted user whose score fell and a careless answerer whose rushed days were "
        "excluded. These scenarios prove the system works; real-world impact will be measured in the pilot.", s["body"]))
    res = scenario_results()
    if res:
        rows = [[Paragraph(x, s["cellb"]) for x in ["Test scenario", "Situation", "Before", "After", "Verdict"]]]
        for name, label, b, a in res:
            d = a - b
            verdict = "Meaningful improvement" if d >= 10 else "Meaningful decrease" if d <= -10 else "No clear change"
            col = "#4f7a32" if d >= 10 else "#a8321f" if d <= -10 else "#5a4a3c"
            rows.append([Paragraph(name, s["cellb"]), Paragraph(label, s["cell"]), Paragraph(str(b), s["cell"]),
                         Paragraph(str(a), s["cell"]), Paragraph(f"<font color='{col}'><b>{verdict}</b></font>", s["cell"])])
        story.append(KeepTogether([grid(rows, [W * 0.18, W * 0.28, W * 0.12, W * 0.12, W * 0.30]),
                                   Paragraph("Simulated test users; full entries in docs/test-scenarios.pdf.", s["small"])]))

    # --- One-line answer + sources ---
    story.append(Spacer(1, 12))
    story.append(box(Paragraph(
        "<font name='%s' size='8.5' color='#9b2c1f'>IN ONE SENTENCE</font><br/>"
        "<font name='%s' size='13' color='#2a1d15'>Izenthri turns 'I should start a hobby' into 'I know this hobby makes me "
        "happier': it plans the hobby into your week, keeps you going, and proves the effect with honest, research-based "
        "measurement.</font>" % (SANS_B, SERIF), ParagraphStyle("one", parent=s["body"], leading=19)), GOLD_L, pad=16))
    story.append(PageBreak())
    story.append(Paragraph("Sources", s["h1"]))
    for src in SOURCES:
        story.append(Paragraph("&bull; " + src, s["body"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Izenthri is a self-care and well-being measurement tool built as a student project. It is "
                           "not a medical or diagnostic service and does not replace professional help.", s["small"]))

    doc = SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=24 * mm,
                            bottomMargin=16 * mm, title="Izenthri: problem, cause, solution and impact",
                            author="EDI Group 13, IT-B, VIT Pune")
    doc.build(story, onFirstPage=doc_page, onLaterPages=doc_page)


# ============================================================================
# 2. Poster (A3 portrait)
# ============================================================================

def draw_seal(c, x, y, size):
    """The Izenthri logo: red seal with an enso circle. (x, y) = centre."""
    c.saveState()
    c.setFillColor(RED)
    c.roundRect(x - size, y - size, 2 * size, 2 * size, size * 0.5, stroke=0, fill=1)
    c.setStrokeColor(CREAM)
    c.setLineWidth(size * 0.17)
    c.setLineCap(1)
    p = c.beginPath()
    p.arc(x - size * 0.5, y - size * 0.5, x + size * 0.5, y + size * 0.5, startAng=40, extent=300)
    c.drawPath(p, stroke=1, fill=0)
    c.setFillColor(GOLD)
    c.circle(x + size * 0.46, y + size * 0.2, size * 0.08, stroke=0, fill=1)
    c.restoreState()


def waves(c, x0, y0, w, h, r=10, colour=GOLD, alpha=0.35):
    """Seigaiha (Japanese wave) pattern inside a box."""
    c.saveState()
    p = c.beginPath()
    p.rect(x0, y0, w, h)
    c.clipPath(p, stroke=0, fill=0)
    c.setStrokeColor(colour)
    c.setStrokeAlpha(alpha)
    c.setLineWidth(0.8)
    row = 0
    y = y0
    while y < y0 + h + r:
        x = x0 - (r if row % 2 else 0)
        while x < x0 + w + 2 * r:
            for k in (1.0, 0.7, 0.4):
                c.arc(x - r * k, y - r * k, x + r * k, y + r * k, 0, 180)
            x += 2 * r
        y += r * 0.5
        row += 1
    c.restoreState()


def para(c, text, x, y_top, width, style):
    """Draw wrapped text with its top at y_top; returns the bottom y."""
    p = Paragraph(text, style)
    _, h = p.wrap(width, 2000)
    p.drawOn(c, x, y_top - h)
    return y_top - h


def landscape_art(c, x, y, w, h):
    """Sun, mountains and waves, the website's scene."""
    c.saveState()
    p = c.beginPath()
    p.rect(x, y, w, h)
    c.clipPath(p, stroke=0, fill=0)
    c.setFillColor(colors.HexColor("#b8402c"))
    c.circle(x + w * 0.72, y + h * 0.62, h * 0.26, stroke=0, fill=1)
    for pts, col in [([(0, .25), (.15, .62), (.25, .42), (.38, .8), (.52, .38), (.66, .62), (.82, .3), (1, .55)], "#e2d4b6"),
                     ([(0, .12), (.18, .42), (.33, .2), (.5, .48), (.68, .18), (.85, .38), (1, .22)], "#d4c29c")]:
        path = c.beginPath()
        path.moveTo(x, y)
        for px, py in pts:
            path.lineTo(x + px * w, y + py * h)
        path.lineTo(x + w, y)
        path.close()
        c.setFillColor(colors.HexColor(col))
        c.drawPath(path, stroke=0, fill=1)
    c.setStrokeColor(colors.HexColor("#5a4a3c"))
    c.setLineWidth(1.2)
    for bx, by in [(0.36, 0.82), (0.42, 0.74)]:
        bp = c.beginPath()
        bp.moveTo(x + bx * w, y + by * h)
        bp.curveTo(x + bx * w + 4, y + by * h + 5, x + bx * w + 7, y + by * h + 5, x + bx * w + 10, y + by * h)
        bp.curveTo(x + bx * w + 13, y + by * h + 5, x + bx * w + 16, y + by * h + 5, x + bx * w + 20, y + by * h)
        c.drawPath(bp, stroke=1, fill=0)
    waves(c, x, y, w, h * 0.12, r=8, alpha=0.6)
    c.restoreState()


def section_title(c, x, y, text, number=None, colour=RED):
    c.setFont(SANS_B, 9)
    c.setFillColor(colour)
    label = (f"{number:02d}   " if number else "") + text.upper()
    c.drawString(x, y, label)
    c.setStrokeColor(GOLD)
    c.setLineWidth(1)
    c.line(x, y - 6, x + 46, y - 6)


def make_poster(path):
    W, H = A3
    c = canvas.Canvas(path, pagesize=A3)
    c.setTitle("Izenthri poster  ·  EDI Group 13, IT-B, VIT Pune")
    M = 34
    CW = W - 2 * M

    # Paper background
    c.setFillColor(PAPER)
    c.rect(0, 0, W, H, stroke=0, fill=1)

    # ---------- Header (lacquer red with waves) ----------
    HH = 214
    c.setFillColor(RED)
    c.rect(0, H - HH, W, HH, stroke=0, fill=1)
    waves(c, W * 0.58, H - HH, W * 0.42, HH, r=16, colour=GOLD_L, alpha=0.18)
    landscape_art(c, W - 260, H - HH, 230, 92)
    draw_seal(c, M + 34, H - 72, 30)
    c.setStrokeColor(CREAM)
    c.setLineWidth(1.2)
    c.roundRect(M + 34 - 30, H - 72 - 30, 60, 60, 15, stroke=1, fill=0)
    c.setFillColor(GOLD_L)
    c.setFont(SANS_B, 10)
    c.drawString(M + 80, H - 60, "EDI PROJECT  ·  GROUP 13  ·  IT-B  ·  VISHWAKARMA INSTITUTE OF TECHNOLOGY, PUNE")
    c.setFillColor(CREAM)
    c.setFont(SERIF_B, 64)
    c.drawString(M + 78, H - 122, "Izenthri")
    c.setFont(SERIF_I, 25)
    c.drawString(M, H - 160, "Do your hobbies really make you happier?")
    c.setFont(SANS, 12.5)
    c.setFillColor(GOLD_L)
    c.drawString(M, H - 184, "An AI-powered hobby planner with an honest, research-based Happiness Index.")
    c.drawString(M, H - 200, "We plan it, keep you going, and prove whether it works.")

    # ---------- Problem statement ----------
    y = H - HH - 24
    section_title(c, M, y, "The problem", 1)
    ps = ParagraphStyle("ps", fontName=SERIF, fontSize=14, leading=19.5, textColor=INK)
    y = para(c, PROBLEM_STATEMENT, M, y - 14, CW, ps)

    # ---------- Stats ----------
    y -= 16
    sw = CW / 4
    for i, (num, text, src) in enumerate(STATS):
        cx = M + sw * i + sw / 2
        c.setFillColor(PAPER2)
        c.setStrokeColor(LINE)
        c.roundRect(M + sw * i + 5, y - 116, sw - 10, 116, 12, stroke=1, fill=1)
        c.setFillColor(RED)
        c.setFont(SERIF_B, 32 if len(num) < 6 else 27)
        c.drawCentredString(cx, y - 40, num)
        cap = ParagraphStyle("cap", fontName=SANS, fontSize=9.5, leading=12, textColor=INK2, alignment=TA_CENTER)
        para(c, text, M + sw * i + 14, y - 52, sw - 28, cap)
        srcs = ParagraphStyle("src", fontName=SANS_I, fontSize=7.2, leading=9, textColor=MUTED, alignment=TA_CENTER)
        para(c, src, M + sw * i + 14, y - 92, sw - 28, srcs)
    y -= 126
    ev = ParagraphStyle("ev", fontName=SANS, fontSize=10, leading=14, textColor=INK2)
    y = para(c, "<b>The benefit is real:</b> a study of <b>93,263 people in 16 countries</b> (Nature Medicine, 2023) linked "
                "hobbies to fewer depressive symptoms and higher life satisfaction. <b>The gap:</b> nobody shows an "
                "individual whether their hobby is working for them.", M, y, CW, ev)

    # ---------- Causes -> solutions ----------
    y -= 16
    section_title(c, M, y, "Why it happens, and how we solve it", 2)
    y -= 16
    col1, col2, gap = CW * 0.33, CW * 0.61, CW * 0.06
    cst = ParagraphStyle("cs", fontName=SANS, fontSize=10, leading=12.5, textColor=INK2)
    fst = ParagraphStyle("fs", fontName=SANS, fontSize=9.4, leading=12, textColor=INK)
    c.setFont(SANS_B, 8.5)
    c.setFillColor(MUTED)
    c.drawString(M, y, "ROOT CAUSE")
    c.drawString(M + col1 + gap, y, "IZENTHRI'S ANSWER")
    y -= 8
    for i, (cause, what, fix) in enumerate(CAUSES, 1):
        left = f"<font color='#9b2c1f'><b>{i}. {cause}</b></font>"
        h1 = Paragraph(left, cst).wrap(col1 - 6, 500)[1]
        h2 = Paragraph(fix, fst).wrap(col2 - 12, 500)[1]
        rh = max(h1, h2) + 8
        c.setFillColor(PAPER2 if i % 2 else PAPER)
        c.rect(M, y - rh, CW, rh, stroke=0, fill=1)
        c.setFillColor(colors.HexColor("#f3ead2"))
        c.rect(M + col1 + gap - 6, y - rh, col2 + 6, rh, stroke=0, fill=1)
        para(c, left, M + 6, y - 5, col1 - 6, cst)
        para(c, fix, M + col1 + gap, y - 5, col2 - 12, fst)
        c.setFillColor(GOLD)
        ay = y - rh / 2
        ax = M + col1 + gap / 2 - 4
        arrow = c.beginPath()
        arrow.moveTo(ax - 6, ay + 5)
        arrow.lineTo(ax + 6, ay)
        arrow.lineTo(ax - 6, ay - 5)
        arrow.close()
        c.drawPath(arrow, stroke=0, fill=1)
        y -= rh

    # ---------- How it works ----------
    y -= 22
    section_title(c, M, y, "How Izenthri works", 3)
    y -= 14
    stw = CW / 4
    step_st = ParagraphStyle("st", fontName=SANS, fontSize=9, leading=11.5, textColor=INK2, alignment=TA_CENTER)
    for i, (name, text) in enumerate(SOLUTION_STEPS):
        cx = M + stw * i + stw / 2
        c.setFillColor(RED)
        c.circle(cx, y - 24, 22, stroke=0, fill=1)
        c.setFillColor(CREAM)
        c.setFont(SERIF_B, 20)
        c.drawCentredString(cx, y - 31, str(i + 1))
        if i < 3:
            c.setStrokeColor(GOLD)
            c.setLineWidth(1.5)
            c.setDash(3, 3)
            c.line(cx + 28, y - 24, cx + stw - 28, y - 24)
            c.setDash()
        c.setFillColor(INK)
        c.setFont(SERIF_B, 14)
        c.drawCentredString(cx, y - 64, name)
        para(c, text, M + stw * i + 10, y - 70, stw - 20, step_st)
    y -= 120

    # ---------- Bottom three columns ----------
    colw = (CW - 28) / 3
    top = y
    # (a) Happiness Index
    x = M
    section_title(c, x, top, "The Happiness Index", 4)
    yy = top - 22
    for label, desc, colr, val in [("Happiness", "WHO-5 well-being index + daily mood", HAPPY, 0.72),
                                    ("Satisfaction", "Cantril life ladder + hobby progress", SATISFY, 0.64),
                                    ("Motivation", "Drive to practise + sessions done", MOTIVATE, 0.81)]:
        c.setFillColor(INK)
        c.setFont(SANS_B, 10)
        c.drawString(x, yy, label)
        c.setFont(SANS, 8.5)
        c.setFillColor(MUTED)
        c.drawString(x, yy - 12, desc)
        c.setFillColor(PAPER3)
        c.roundRect(x, yy - 24, colw, 6, 3, stroke=0, fill=1)
        c.setFillColor(colr)
        c.roundRect(x, yy - 24, colw * val, 6, 3, stroke=0, fill=1)
        yy -= 40
    low_a = para(c, "<b>Index = average of the three (0-100).</b> A change of <b>10+ points</b> is meaningful. "
            "<b>Honesty checks</b> (attention checks, contradictions, rushing) remove unreliable answers.",
         x, yy - 2, colw, ParagraphStyle("hi", fontName=SANS, fontSize=9, leading=12, textColor=INK2))

    # (b) Results from testing
    x = M + colw + 14
    section_title(c, x, top, "Tested on 5 simulated users", 5)
    res = scenario_results()
    bh = 105
    base = top - 30 - bh
    if res:
        bw = colw / len(res)
        for i, (name, label, b, a) in enumerate(res):
            bx = x + i * bw + bw * 0.18
            c.setFillColor(PAPER3)
            c.rect(bx, base, bw * 0.28, bh * b / 100, stroke=0, fill=1)
            d = a - b
            c.setFillColor(colors.HexColor("#4f7a32") if d >= 10 else RED if d <= -10 else GOLD)
            c.rect(bx + bw * 0.32, base, bw * 0.28, bh * a / 100, stroke=0, fill=1)
            c.setFont(SANS_B, 8)
            c.setFillColor(INK)
            c.drawCentredString(bx + bw * 0.3, base + bh * max(a, b) / 100 + 4, f"{b}{ARROW}{a}")
            c.setFont(SANS, 7.5)
            c.setFillColor(INK2)
            c.drawCentredString(bx + bw * 0.3, base - 11, name)
        c.setStrokeColor(LINE)
        c.line(x, base, x + colw, base)
    low_b = para(c, "Before (beige) vs After Happiness Index for 5 complete 4-week simulated users: improver, no change, "
            "overcommitted, careless answerer, dip and recovery. Every one gave the expected verdict.",
         x, base - 18, colw, ParagraphStyle("rs", fontName=SANS, fontSize=8.5, leading=11.5, textColor=MUTED))

    # (c) Impact
    x = M + 2 * (colw + 14)
    section_title(c, x, top, "Impact", 6)
    imp = ParagraphStyle("im", fontName=SANS, fontSize=9.3, leading=12.6, textColor=INK2)
    yy = top - 20
    for head, txt in [("Users", "A personal, proven answer: which hobby actually lifts their day."),
                      ("Colleges & companies", "Anonymous evidence for wellness programmes; no individual data shared."),
                      ("Research", "Honest, validity-checked data on Indian young adults."),
                      ("Society", "Free, preventive self-care at scale. Supports UN SDG 3.4: mental health and well-being.")]:
        yy = para(c, f"<font color='#9b2c1f'><b>{head}</b></font><br/>{txt}", x, yy, colw, imp) - 7
    c.setFillColor(colors.HexColor("#4c9f38"))
    c.roundRect(x, yy - 34, 34, 34, 4, stroke=0, fill=1)
    c.setFillColor(colors.white)
    c.setFont(SANS_B, 16)
    c.drawCentredString(x + 17, yy - 24, "3")
    c.setFillColor(INK2)
    c.setFont(SANS_B, 8)
    c.drawString(x + 40, yy - 14, "GOOD HEALTH AND")
    c.drawString(x + 40, yy - 25, "WELL-BEING")
    lowest = min(low_a, low_b, yy - 34)

    # ---------- Footer ----------
    FH = 106
    print(f"poster: lowest content at y={lowest:.0f}, footer top at {FH} -> {'fits' if lowest > FH + 8 else 'OVERLAPS'}")
    c.setFillColor(INK)
    c.rect(0, 0, W, FH, stroke=0, fill=1)
    c.setFillColor(GOLD_L)
    c.setFont(SANS_B, 9)
    c.drawString(M, FH - 26, "BUILT WITH")
    c.setFillColor(CREAM)
    c.setFont(SANS, 10)
    c.drawString(M, FH - 42, "Python Flask  ·  SQLite  ·  Google Gemini AI  ·  Chart.js  ·  hosted on PythonAnywhere")
    c.setFillColor(GOLD_L)
    c.setFont(SANS_B, 9)
    c.drawString(M, FH - 66, "TEAM")
    c.setFillColor(CREAM)
    c.setFont(SANS, 10)
    c.drawString(M, FH - 82, "Ilesh Potdar  ·  Siddhesh Indalkar  ·  Ishaan Diwakar  ·  Ishaan Karche  ·  Ishaan Soni")
    c.drawString(M, FH - 97, "EDI Group 13, IT-B, VIT Pune, 2026-27  ·  Guide: Prof. Dr. Ashutosh Kulkarni")
    qr = QrCodeWidget(GITHUB)
    qr.barFillColor = INK
    b = qr.getBounds()
    size = 78
    d = Drawing(size, size, transform=[size / (b[2] - b[0]), 0, 0, size / (b[3] - b[1]), 0, 0])
    d.add(qr)
    c.setFillColor(colors.white)
    c.rect(W - M - size - 6, 14, size + 6, size + 6, stroke=0, fill=1)
    renderPDF.draw(d, c, W - M - size - 3, 17)
    c.setFillColor(GOLD_L)
    c.setFont(SANS_B, 8)
    c.drawRightString(W - M - size - 14, 58, "SCAN FOR THE CODE")
    c.setFillColor(CREAM)
    c.setFont(SANS, 8)
    c.drawRightString(W - M - size - 14, 46, "github.com/Ilesh-Potdar/izenthri")
    c.setFillColor(MUTED)
    c.setFont(SANS_I, 7)
    c.drawRightString(W - M - size - 14, 30, "A well-being tool, not a medical service.")

    c.showPage()
    c.save()


if __name__ == "__main__":
    os.makedirs(DOCS, exist_ok=True)
    doc_path = os.path.join(DOCS, "izenthri-problem-and-impact.pdf")
    poster_path = os.path.join(DOCS, "izenthri-poster.pdf")
    make_document(doc_path)
    make_poster(poster_path)
    print("Written:", doc_path)
    print("Written:", poster_path)
