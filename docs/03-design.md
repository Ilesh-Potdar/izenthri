# Izenthri – System Design (Phase 2)

Version 1.0 · 2 December 2026 · based on `02-SRS.md` and `01-happiness-index-research.md`.
Diagrams are written in **Mermaid**: GitHub draws them automatically, and they can be
exported as images for the report from https://mermaid.live.

---

## 1. Technology stack

| Layer | Choice | Why (simple) | Alternatives considered |
|-------|--------|--------------|-------------------------|
| Language | **Python 3** | Easiest to read; team used it in ToknBite | JavaScript (Node) – two languages for one team |
| Web framework | **Flask** | Small, no hidden "magic", whole app fits in a few files; same as ToknBite | Django (too big), Express (mid-sem idea; nothing built yet, so switching costs nothing) |
| Pages | **Jinja templates + HTML + CSS** | Server builds the page; no build tools | React (needs npm, bundler, state management) |
| Interactivity | **Plain JavaScript** (small files) | Timer for each answer, button clicks | jQuery, React |
| Charts | **Chart.js** (from a CDN link) | One `<script>` tag, line/bar charts in a few lines | Plotly, D3 (harder) |
| Database | **SQLite** | One file, nothing to install, comes with Python | PostgreSQL / MySQL (need a server), Firebase (no SQL to learn from) |
| AI | **Google Gemini API, free tier** (`google-genai` library) | Free, good at short JSON answers | OpenAI / Claude APIs (paid) |
| Calendar | **Google Calendar API** + OAuth 2.0 (`google-api-python-client`, `google-auth-oauthlib`) | Required by synopsis; free | Outlook (future work) |
| Passwords | **Werkzeug** hashing (comes with Flask) | Same as ToknBite | bcrypt library |
| Secrets | **python-dotenv** + `.env` file | Keeps keys out of GitHub | Typing env vars by hand |
| Version control | **Git + GitHub (GitHub Desktop)** | Team already uses it | — |

The Gemini model name is kept in `.env` (`GEMINI_MODEL=...`) because Google renames free
models often; we confirm the current free model in Phase 3.

---

## 2. System architecture (3 layers, client–server)

```mermaid
flowchart LR
    subgraph Client["1. Presentation layer"]
        B["Browser<br/>(HTML + CSS + JS + Chart.js)"]
    end
    subgraph Server["2. Logic layer – Flask (app.py)"]
        R["Routes<br/>(one function per URL)"]
        SC["scoring.py<br/>formulas + validity"]
        Q["questions.py<br/>question templates"]
        SH["scheduler.py<br/>place & reschedule sessions"]
        AI["ai.py<br/>Gemini calls + fallbacks"]
        GC["calendar_sync.py<br/>Google Calendar"]
    end
    subgraph Data["3. Data layer"]
        DB[("SQLite<br/>izenthri.db")]
    end
    G["Gemini API"]
    GCal["Google Calendar API"]

    B -- "HTTP request (GET/POST)" --> R
    R -- "HTML page / JSON" --> B
    R --> SC & Q & SH & AI & GC
    R -- "SQL with ? placeholders" --> DB
    AI -- "hobby name, level, goal only" --> G
    GC -- "OAuth token, events" --> GCal
```

**The one rule (same as ToknBite):** browser asks for a URL → Flask runs the matching
function → it reads/writes the database (and maybe calls a helper file) → Flask fills a
template → browser shows the page.

**Why helper files?** `scoring.py` holds *every* formula in one place, so the examiner can
check the maths in one file, and Ishaan Soni can test it without running the website.

---

## 3. Database design

### 3.1 Tables

**users** – people who can log in

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | auto |
| name | TEXT | required |
| email | TEXT UNIQUE | stored lowercase |
| password_hash | TEXT | werkzeug hash |
| role | TEXT | `'user'` or `'admin'` |
| age_group | TEXT | e.g. `'18-24'` |
| occupation | TEXT | `'student'`, `'working'`, `'other'` |
| created_at | TEXT | date-time |

**free_slots** – when the user is free each week

| id | user_id → users | weekday (0 = Mon … 6 = Sun) | start_time `'18:00'` | end_time `'20:00'` |
|---|---|---|---|---|

**hobbies** – one row per hobby plan (max 3 active per user, checked in code)

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| user_id | → users | |
| name | TEXT | "Guitar" |
| activity_phrase | TEXT | AI wording, "practising guitar" |
| level | TEXT | beginner / intermediate / advanced |
| goal | TEXT | "Play 3 songs fully" |
| minutes_per_session | INTEGER | 15–180 |
| sessions_per_week | INTEGER | 1–7 |
| start_date, end_date | TEXT | `'2026-12-05'` |
| status | TEXT | `'draft'` (added, plan not confirmed yet), `'active'`, `'ended'` |

**sessions** – each planned hobby session (the "tasks")

| Column | Type | Notes |
|--------|------|-------|
| id | INTEGER PK | |
| hobby_id | → hobbies | |
| user_id | → users | stored here too so "my sessions" is one simple query |
| session_date | TEXT | |
| start_time, end_time | TEXT | |
| plan_text | TEXT | what to do, from the AI plan |
| status | TEXT | `'planned'`, `'done'`, `'missed'`, `'skipped'` |
| rescheduled_from | INTEGER → sessions, nullable | link to the missed session |
| calendar_event_id | TEXT, nullable | Google event id |

**checkins** – one daily check-in (scores already calculated)

| Column | Notes |
|--------|-------|
| id, user_id | |
| checkin_date | UNIQUE together with user_id (one per day) |
| happiness, satisfaction, motivation, happiness_index | REAL 0–100 |
| validity_score | INTEGER 0–100 |
| validity_notes | TEXT, e.g. `"attention_failed, speeding"` |
| total_seconds | REAL |
| created_at | |

**assessments** – Before / After full assessments

| id, user_id | kind (`'before'`/`'after'`) | taken_on | happiness, satisfaction, motivation, happiness_index | spane_score, swls_score | validity_score, validity_notes | created_at |
|---|---|---|---|---|---|---|

**answers** – every single answer (raw data, needed for re-scoring and the report)

| id | user_id | source_type (`'checkin'`/`'assessment'`) | source_id | hobby_id (nullable) | question_code (e.g. `'T-H1'`) | value REAL | seconds REAL |
|---|---|---|---|---|---|---|---|

**hobby_scores** – per-hobby breakdown of each check-in / assessment

| id | source_type | source_id | hobby_id | happiness | satisfaction | motivation |
|---|---|---|---|---|---|---|

**reports** – the end-of-month / end-of-hobby report

| id | user_id | before_id → assessments | after_id → assessments | period_start | period_end | ai_summary TEXT | created_at |
|---|---|---|---|---|---|---|---|

**google_tokens** – Calendar connection (never shown, never on GitHub)

| user_id PK → users | token_json TEXT | connected_at |
|---|---|---|

Question templates are **not** a table: they live in `questions.py` as constants (like
ToknBite's `PICKUP_SLOTS`), because they never change while the app runs.

### 3.2 ER diagram

```mermaid
erDiagram
    USERS ||--o{ FREE_SLOTS : "has"
    USERS ||--o{ HOBBIES : "adds"
    USERS ||--o{ SESSIONS : "owns"
    HOBBIES ||--o{ SESSIONS : "is split into"
    SESSIONS |o--o| SESSIONS : "rescheduled from"
    USERS ||--o{ CHECKINS : "submits daily"
    USERS ||--o{ ASSESSMENTS : "takes before/after"
    USERS ||--o{ ANSWERS : "gives"
    CHECKINS ||--o{ ANSWERS : "contains"
    ASSESSMENTS ||--o{ ANSWERS : "contains"
    HOBBIES ||--o{ HOBBY_SCORES : "scored in"
    USERS ||--o{ REPORTS : "receives"
    ASSESSMENTS ||--o| REPORTS : "before/after of"
    USERS ||--o| GOOGLE_TOKENS : "connects"

    USERS {
        int id PK
        text name
        text email UK
        text password_hash
        text role
    }
    HOBBIES {
        int id PK
        int user_id FK
        text name
        text activity_phrase
        int minutes_per_session
        int sessions_per_week
        text end_date
    }
    SESSIONS {
        int id PK
        int hobby_id FK
        text session_date
        text status
    }
    CHECKINS {
        int id PK
        int user_id FK
        text checkin_date
        real happiness_index
        int validity_score
    }
    ASSESSMENTS {
        int id PK
        int user_id FK
        text kind
        real happiness_index
    }
    ANSWERS {
        int id PK
        text source_type
        int source_id
        text question_code
        real value
    }
    REPORTS {
        int id PK
        int before_id FK
        int after_id FK
        text ai_summary
    }
```

Normalisation: every table is in **3NF** – each fact is stored once (e.g. the user's name
only in `users`), and each column depends only on its table's key. The two "copies" are
deliberate and explained in the viva: `sessions.user_id` (faster, simpler queries) and the
calculated scores in `checkins` (so the dashboard doesn't re-calculate 30 days every load;
raw answers are still kept in `answers`).

---

## 4. Use-case diagram

```mermaid
flowchart LR
    U(("👤 User"))
    A(("🛡️ Admin"))
    G(["Gemini AI"])
    C(["Google Calendar"])

    subgraph Izenthri
        UC1["Sign up / Log in / Log out"]
        UC2["Set profile & free time"]
        UC3["Add hobbies"]
        UC4["Generate & review plan"]
        UC5["Take Before / After assessment"]
        UC6["Answer daily check-in"]
        UC7["Mark session done / missed"]
        UC8["Reschedule missed session"]
        UC9["View dashboard"]
        UC10["View / print report"]
        UC11["Connect & sync calendar"]
        UC12["View admin statistics"]
        UC13["Review low-validity answers"]
    end

    U --- UC1 & UC2 & UC3 & UC4 & UC5 & UC6 & UC7 & UC9 & UC10 & UC11
    A --- UC1 & UC12 & UC13
    UC7 -. "include (if missed)" .-> UC8
    UC4 --- G
    UC10 --- G
    UC11 --- C
    UC8 --- C
```

---

## 5. Data-flow diagrams

### 5.1 Level 0 (context diagram)

```mermaid
flowchart LR
    U["User"] -- "account details, hobbies, free time,<br/>answers, done/missed" --> S(("0<br/>Izenthri<br/>System"))
    S -- "plan, questions, scores,<br/>dashboard, report" --> U
    A["Admin"] -- "login" --> S
    S -- "anonymous statistics,<br/>validity list" --> A
    S -- "hobby, level, goal" --> G["Gemini AI"]
    G -- "plan text, question wording,<br/>summary text" --> S
    S -- "events" --> C["Google Calendar"]
    C -- "event ids" --> S
```

### 5.2 Level 1

```mermaid
flowchart TB
    U["User"]
    A["Admin"]
    G["Gemini AI"]
    C["Google Calendar"]

    P1(("1.0<br/>Manage<br/>account"))
    P2(("2.0<br/>Manage hobbies<br/>& plan"))
    P3(("3.0<br/>Track<br/>sessions"))
    P4(("4.0<br/>Collect<br/>answers"))
    P5(("5.0<br/>Calculate scores<br/>& validity"))
    P6(("6.0<br/>Build<br/>reports"))
    P7(("7.0<br/>Admin<br/>monitoring"))

    D1[("D1 users / free_slots")]
    D2[("D2 hobbies / sessions")]
    D3[("D3 answers / checkins /<br/>assessments / hobby_scores")]
    D4[("D4 reports")]

    U -- "sign-up, login, profile" --> P1 --> D1
    U -- "hobby details" --> P2
    D1 -- "free slots" --> P2
    P2 <-- "plan & wording" --> G
    P2 --> D2
    U -- "done / missed" --> P3
    D2 <--> P3
    P3 -- "events" --> C
    U -- "answers + time taken" --> P4
    D2 -- "today's sessions, wording" --> P4
    P4 -- "raw answers" --> P5
    D2 -- "ticked sessions (behaviour check)" --> P5
    P5 --> D3
    D3 -- "scores" --> P6
    P6 <-- "summary text" --> G
    P6 --> D4
    D4 -- "report" --> U
    D3 -- "trend" --> U
    D3 & D1 --> P7 -- "statistics" --> A
```

---

## 6. Key algorithms (plain English)

**6.1 Placing sessions (scheduler.py)**
1. For each week between start and end date, the hobby needs `sessions_per_week` sessions.
2. Pick days spread across the week (e.g. 3 sessions → Mon, Wed, Fri if free).
3. On each chosen day, take the first free slot long enough for `minutes_per_session`
   that doesn't overlap a session already placed that day (other hobbies included).
4. If a day has no room, try the next day. If the week is full, show a warning.

**6.2 Rescheduling a missed session**
Mark it `missed` → search from tomorrow to the end date using the same rule → create a new
`planned` session with `rescheduled_from` = old id → move the Calendar event if connected
→ if nothing fits, mark it `skipped`.

**6.3 Scoring** – exactly the formulas in `01-happiness-index-research.md` §2.1, §3, §4.

**6.4 AI call with fallback (ai.py)**
Ask Gemini for **JSON** (e.g. `{"activity_phrase": "...", "sessions": ["...", ...]}`) →
check the JSON is valid and short → if anything fails (no key, no internet, limit, bad
JSON) → use a built-in template. The rest of the app never knows which one was used.

---

## 7. Pages (sitemap)

```mermaid
flowchart TB
    H["/ Home"] --> R["/register"] & L["/login"]
    L --> D["/dashboard"]
    D --> O["/profile (profile + free time)"]
    D --> HB["/hobbies"] --> PR["/plan/review"] --> BA["/assessment/before"]
    D --> T["/today (sessions + check-in button)"] --> CI["/checkin"]
    D --> RP["/reports"] --> RD["/reports/&lt;id&gt;"]
    D --> AA["/assessment/after (when due)"] --> RD
    O --> CAL["Connect Google Calendar"]
    L -. "admin" .-> AD["/admin"] --> AV["/admin/validity"] & AQ["/admin/questions"]
```

| Page | Who | Purpose |
|------|-----|---------|
| Home | everyone | What Izenthri is, sign up / log in |
| Register, Login | visitor | Account |
| Profile | user | Age group, occupation, free time slots, calendar connect |
| Hobbies | user | Add (max 3) / end hobbies |
| Plan review | user | See AI plan, edit or delete sessions, confirm |
| Before / After assessment | user | Full questionnaire |
| Today | user | Today's sessions with Done / Missed, check-in button |
| Check-in | user | Daily questionnaire |
| Dashboard | user | Today's index, 3 dimensions, 30-day chart, streak, follow-through |
| Reports, Report detail | user | Before vs After, printable |
| Admin, Admin validity, Admin questions | admin | Statistics and monitoring |

---

## 8. Routes (URL list)

Flask builds pages on the server, so most "endpoints" return HTML. Only the chart data is
JSON.

| Method | URL | Function | Guard | Does |
|--------|-----|----------|-------|------|
| GET | `/` | `index()` | – | Home, or redirect logged-in users |
| GET/POST | `/register` | `register()` | – | Sign up |
| GET/POST | `/login` | `login()` | – | Log in |
| GET | `/logout` | `logout()` | – | Log out |
| GET/POST | `/profile` | `profile()` | login | Profile + free slots |
| GET/POST | `/hobbies` | `hobbies()` | login | List / add hobby |
| POST | `/hobbies/<id>/end` | `end_hobby()` | login | End early → After assessment due |
| POST | `/plan/generate` | `generate_plan()` | login | AI plan + placement |
| GET | `/plan/review` | `review_plan()` | login | Show plan |
| POST | `/sessions/<id>/delete` | `delete_session()` | login | Remove a planned session |
| POST | `/plan/confirm` | `confirm_plan()` | login | Lock plan → Before assessment |
| GET/POST | `/assessment/<kind>` | `assessment()` | login | Before / After questionnaire |
| GET | `/today` | `today()` | login | Today's sessions |
| POST | `/sessions/<id>/done` | `mark_done()` | login | Tick done |
| POST | `/sessions/<id>/missed` | `mark_missed()` | login | Missed → reschedule |
| GET/POST | `/checkin` | `checkin()` | login | Daily questionnaire |
| GET | `/dashboard` | `dashboard()` | login | Dashboard page |
| GET | `/api/trend` | `api_trend()` | login | JSON data for the chart |
| GET | `/reports` | `reports()` | login | List |
| GET | `/reports/<id>` | `report_detail()` | login | One report (own only) |
| GET | `/calendar/connect` | `calendar_connect()` | login | Start Google sign-in |
| GET | `/calendar/callback` | `calendar_callback()` | login | Google returns here |
| POST | `/calendar/sync` | `calendar_sync()` | login | Push sessions as events |
| POST | `/calendar/disconnect` | `calendar_disconnect()` | login | Forget token |
| GET | `/admin` | `admin_dashboard()` | admin | Totals + average trend |
| GET | `/admin/validity` | `admin_validity()` | admin | Low-validity list |
| GET | `/admin/questions` | `admin_questions()` | admin | Templates |

Every URL with `<id>` checks the row belongs to the logged-in user (`WHERE id = ? AND
user_id = ?`), exactly like ToknBite's `order_detail()`.

---

## 9. Team roles (5 modules, like ToknBite)

| # | Member | Module | Files they explain |
|---|--------|--------|--------------------|
| 1 | **Ilesh Potdar** (lead) | Architecture, app setup, layout, dashboard & reports, integration, GitHub, deployment | `app.py` setup + dashboard/report routes, `base.html`, `dashboard.html`, `report.html`, `charts.js` |
| 2 | **Siddhesh Indalkar** | Database, login & security, admin | `schema.sql`, `database.py`, `seed_demo.py`, auth routes, admin pages |
| 3 | **Ishaan Diwakar** | AI integration | `ai.py`, plan generation, question wording, report summary, fallbacks |
| 4 | **Ishaan Karche** | Scheduling & Google Calendar | `scheduler.py`, `calendar_sync.py`, today / done / missed / reschedule |
| 5 | **Ishaan Soni** | Questionnaire, scoring, validity, testing, docs | `questions.py`, `scoring.py`, `checkin.js`, assessment & check-in pages, test cases |

(Claude writes all code; each member learns and presents their module. A role guide like
ToknBite's will be made for each person in Phase 10.)

---

## 10. Milestones and timeline (deadline 1 Jan 2027)

| # | Dates | Milestone | Done when |
|---|-------|-----------|-----------|
| M0 | 2–3 Dec | Design approved, laptop setup, GitHub repo | Empty Flask app runs, first push |
| M1 | 4–6 Dec | Database + login/register/logout + base layout + home | Can sign up, log in, see empty dashboard |
| M2 | 7–9 Dec | Profile & free slots, hobbies, scheduler, AI plan + fallback, plan review | Plan with sessions appears in free time |
| M3 | 10–13 Dec | `questions.py`, `scoring.py`, Before assessment, daily check-in, validity | Scores and validity saved correctly |
| M4 | 14–16 Dec | Today page, done/missed, reschedule, dashboard + charts | Chart shows daily index |
| M5 | 17–19 Dec | After assessment, reports + AI summary, admin panel | Full Before/After report |
| M6 | 20–21 Dec | Google Calendar connect + sync + move events | Events appear in a test user's calendar |
| M7 | 22–23 Dec | Demo data set, validation & security pass, mobile polish | Demo users look realistic |
| M8 | 24–26 Dec | Testing (test-case table), bug fixes, deployment | Live link works |
| M9 | 27–30 Dec | README, report, slides, role guides, 100+ viva Q&A, mock viva | Team can explain everything |
| – | 31 Dec | Buffer | – |

```mermaid
gantt
    dateFormat  YYYY-MM-DD
    title Izenthri build plan
    section Build
    Setup & GitHub          :m0, 2026-12-02, 2d
    DB + Auth + Layout      :m1, 2026-12-04, 3d
    Hobbies + Scheduler + AI:m2, 2026-12-07, 3d
    Questions + Scoring     :m3, 2026-12-10, 4d
    Today + Dashboard       :m4, 2026-12-14, 3d
    Reports + Admin         :m5, 2026-12-17, 3d
    Google Calendar         :m6, 2026-12-20, 2d
    Demo data + Polish      :m7, 2026-12-22, 2d
    section Finish
    Testing + Deploy        :m8, 2026-12-24, 3d
    Docs + Viva prep        :m9, 2026-12-27, 4d
```
