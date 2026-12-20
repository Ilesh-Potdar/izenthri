# Izenthri: AI-Powered Goal Planning and Happiness Index

Do your hobbies actually make you happier? Izenthri plans hobby sessions into your free time,
asks a 2-minute research-based questionnaire every day, and produces a **Before / After report**
of your **Happiness Index**, split into **Happiness**, **Satisfaction** and **Motivation**.

EDI-1 project · Group 13 · IT-B · VIT Pune · Guide: Prof. Dr. Ashutosh Kulkarni

**Why it exists:** people are told hobbies are good for mental health, but they rarely make time for them,
quit within weeks, and never find out whether a hobby actually helped. Izenthri plans the hobby around real free
time, keeps people going, and shows them, with validated, honesty-checked measurement, whether it made them
happier. Full problem statement, evidence and impact metrics: [docs/04-purpose-and-impact.md](docs/04-purpose-and-impact.md).

---

## Features

| Area | What it does |
|---|---|
| Setup in 4 steps | Type hobbies as tags ("guitar, running" = 2 hobbies) → goal, level, time (defaults pre-filled) → tap free-time blocks → review plan |
| Personal plans | Each session gets a real practice step for that hobby, level and goal (Gemini AI, or the built-in hobby library for 18 hobby types) |
| Missed sessions | "Missed" (or answering "No" in the check-in) moves the session to the next free slot |
| Daily check-in | 4–7 taps, one question per screen, wording personalised to each hobby |
| 2-week check-up | ~1 minute every 14 days: WHO-5 well-being index, Cantril ladder, 3 statements per hobby. Day 0 = Before score |
| Honesty checks | Validity score: attention checks, contradictions, too-good-to-be-true, same answers, rushing, app-vs-answer mismatch, check-up vs daily mismatch |
| AI coach | A short note after each check-in (e.g. "you rate your day 9 points higher on running days") |
| Report (every 4 weeks) | Before → After index, summary + 3 tips, chart with check-ups, per-hobby impact, best weekday, consistency, answer quality, PDF |
| Google Calendar | Optional: sessions added to your calendar (test users only for now) |
| Admin | Anonymous totals, all-user trend, flagged answers, question bank |

The research behind the questions and formulas is in [docs/01-happiness-index-research.md](docs/01-happiness-index-research.md).

## Tech stack

Python 3 · Flask · SQLite · Jinja templates · plain HTML/CSS/JavaScript · Chart.js ·
Gemini API (free tier, optional) · Google Calendar API (optional)

## Documents

| Document | What's inside |
|---|---|
| [01 Happiness Index research](docs/01-happiness-index-research.md) | Sources, questionnaires, formulas |
| [02 SRS](docs/02-SRS.md) | Requirements |
| [03 Design](docs/03-design.md) | Architecture, database, diagrams |
| [04 Purpose and impact](docs/04-purpose-and-impact.md) | Problem, users, outcomes, impact metrics, pitch |
| [05 Deploy to the web](docs/05-deploy-pythonanywhere.md) | Free hosting on PythonAnywhere, step by step |
| [Test scenarios (PDF)](docs/test-scenarios.pdf) | 5 complete users, every entry, Before/After reports |

## Run it on your computer

```bash
# 1. Go into the project folder
cd izenthri

# 2. Create and activate a virtual environment
python3 -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate

# 3. Install the libraries
pip install -r requirements.txt

# 4. Create your settings file and edit the values inside
cp .env.example .env              # Windows: copy .env.example .env

# 5. (Optional) Fill the database with 3 demo users and 30 days of data
python seed_demo.py

# 6. Start the website
python app.py
```

Open http://127.0.0.1:8000

- Admin login: `admin@izenthri.local`, password = `ADMIN_PASSWORD` in your `.env`
- Demo users (after step 5): `aarav@demo.izenthri`, `meera@demo.izenthri`, `rohan@demo.izenthri`,
  password = `DEMO_PASSWORD` in your `.env`
- Reset everything: `python database.py` (deletes all data)

### Run the tests

```bash
python -m unittest -v
```

### Optional: Gemini AI

Get a free key at https://aistudio.google.com/apikey and put it in `.env` as `GEMINI_API_KEY`.
Without a key the app still works and uses its built-in wording.
With a key, the AI writes personal question wording, practice plans, coach notes and the report summary.
Only the hobby name, level, goal and numbers are sent to Gemini, never names, emails or individual answers.

### Optional: Google Calendar

1. In https://console.cloud.google.com create a project and enable the **Google Calendar API**.
2. Under *OAuth consent screen*, choose **External**, keep it in **Testing**, and add your
   team's Gmail addresses as **test users**.
3. Under *Credentials* create an **OAuth client ID** of type **Web application** with the redirect URI
   `http://127.0.0.1:8000/calendar/callback`.
4. Download the JSON, save it as `client_secret.json` in this folder (it is in `.gitignore`).
5. Open the site at `http://127.0.0.1:8000` (not `localhost`), go to **Profile → Connect Google Calendar**.

## Folder structure

```
izenthri/
├── app.py              all web pages (routes), split into commented sections
├── database.py         database connection + saving questionnaires
├── schema.sql          the 10 tables
├── questions.py        every question and answer scale
├── scoring.py          Happiness Index formulas + validity checks
├── hobby_library.py    built-in knowledge of 18 hobby types (plans, question wording)
├── scheduler.py        places sessions in free time, reschedules missed ones
├── ai.py               Gemini: question wording, plans, coach notes, report story (with offline fallbacks)
├── calendar_sync.py    Google Calendar sign-in and events
├── seed_demo.py        demo data generator
├── test_scoring.py     automatic tests
├── export_scenarios_pdf.py  makes docs/test-scenarios.pdf
├── wsgi.py             entry point for web hosting
├── templates/          HTML pages (Jinja)
├── static/             CSS, JavaScript
├── docs/               research, SRS, design documents
├── requirements.txt
└── .env.example        settings template (copy to .env)
```

## Security

- Passwords hashed with Werkzeug, never stored in plain text
- Every SQL query uses `?` parameters (no SQL injection)
- CSRF token on every form
- Users can only read and change their own rows
- Secrets live in `.env` and `client_secret.json`, which are never uploaded

## Disclaimer

Izenthri is a self-reported well-being tool for a student project. It is not a medical or diagnostic tool.
