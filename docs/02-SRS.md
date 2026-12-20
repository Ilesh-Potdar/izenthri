# Software Requirements Specification (SRS)
## Izenthri: AI-Powered Goal Planning and Happiness Index

| | |
|---|---|
| Project | EDI 1, Semester 1, Academic Year 2026–27 |
| Group | 13, Division IT-B, VIT Pune |
| Guide | Prof. Dr. Ashutosh Kulkarni |
| Version | 1.0 (draft for approval), 2 December 2026 |
| Deadline | 1 January 2027 |

---

## 1. Introduction

### 1.1 Purpose
This document lists what the Izenthri website must do (functional requirements), how
well it must do it (non-functional requirements), and the limits we work within. It is the
reference for design, coding, testing and the final report.

### 1.2 Problem statement
People start hobbies and personal goals, but they rarely check whether doing them actually
makes them happier, more satisfied or more motivated. Goal and calendar apps track tasks,
not feelings; well-being questionnaires track feelings, not hobbies.

### 1.3 Scope
Izenthri is a website where a user:
1. enters their hobbies and free time,
2. receives an AI-assisted plan of hobby sessions (optionally added to Google Calendar),
3. answers a short **daily check-in** about their mood, satisfaction, motivation and the
   session they did,
4. receives a **Before/After report** at the end of the month or end of the hobby plan,
   showing the **Happiness Index** and its three parts: **Happiness, Satisfaction,
   Motivation**.

Main focus (as directed by the guide): **the Happiness Index and its report.**
Planning and Google Calendar are supporting features.

### 1.4 Definitions
| Term | Meaning |
|------|---------|
| Hobby plan | One hobby with its goal, session length, days per week, start and end date |
| Session / task | One scheduled time slot for a hobby (e.g. Guitar, Tue 6:00–6:30 PM) |
| Full Assessment | Long questionnaire taken on day 0 (**Before**) and on the last day (**After**) |
| Daily Check-in | Short questionnaire answered once per day |
| Happiness Index (HI) | Score 0–100 = average of Happiness, Satisfaction and Motivation |
| Validity Score | 0–100 confidence that a set of answers was given carefully and honestly |
| SPANE, SWLS | Published well-being scales used inside our questionnaires (see research doc) |

### 1.5 References
- Approved synopsis (FF 180) and mid-sem review deck
- `docs/01-happiness-index-research.md` (questionnaire, formulas, sources)
- ToknBite project (login/admin pattern)

---

## 2. Overall description

### 2.1 User roles
| Role | Who | Can do |
|------|-----|--------|
| **Visitor** | Not logged in | See home page, sign up, log in |
| **User** | A registered person | Everything in section 3 except admin |
| **Admin** | Created by the setup script only (like ToknBite staff) | Admin dashboard (FR-12) |

### 2.2 Main user journey
Sign up → Profile & free time → Add hobbies (1–3) → AI creates plan + personalised
question wording → **Before** assessment → (optional) Sync to Google Calendar →
every day: do sessions, tick done/missed, answer Daily Check-in → missed session is
rescheduled → last day: **After** assessment → **Report**.

### 2.3 Operating environment
- Any modern browser (Chrome, Edge, Safari, Firefox) on laptop or phone.
- Server: Python 3 + Flask; database: SQLite (single file).
- Runs locally on `http://127.0.0.1:8000`; hosting decided later (free tier).

---

## 3. Functional requirements

### FR-1 Account (sign up, login, logout) — same pattern as ToknBite
- FR-1.1 Sign up with name, **email** and password (min 8 characters) + confirm password.
- FR-1.2 Email stored in lowercase and must be unique.
- FR-1.3 Passwords stored only as salted hashes (werkzeug).
- FR-1.4 Login with email + password; same error message for wrong email or wrong password.
- FR-1.5 Logout clears the session.
- FR-1.6 Pages are protected: user pages need login (`@login_required`), admin pages need
  the admin role (`@admin_required`). Nobody can sign up as admin.

### FR-2 Profile and free time (onboarding)
- FR-2.1 User enters age group, occupation (student / working / other).
- FR-2.2 User marks free time slots for each weekday (e.g. Mon 6–8 PM).
- FR-2.3 User can edit profile and free time later.

### FR-3 Hobbies
- FR-3.1 User adds **1 to 3 hobbies**. For each: name, current level (beginner /
  intermediate / advanced), goal (free text, e.g. "play 3 songs"), minutes per session,
  sessions per week, end date (default 30 days from start).
- FR-3.2 User can pause or end a hobby early (this triggers the After assessment).

### FR-4 AI plan (task assignment)
- FR-4.1 On saving hobbies, the system asks the AI (Gemini, free tier) for a session-by-
  session plan: what to do in each session, matched to the user's level and goal.
- FR-4.2 Sessions are placed into the user's free slots by our own code (not by the AI),
  without overlaps.
- FR-4.3 User can review, edit or delete sessions before confirming the plan.
- FR-4.4 **Fallback:** if the AI is unavailable or the free limit is reached, a simple
  built-in template plan is used so the site never breaks.

### FR-5 Personalised questions (AI)
- FR-5.1 The AI fills the fixed question templates with natural wording for each hobby
  (e.g. "{activity}" → "practising guitar").
- FR-5.2 Generated wording is saved once per hobby and reused every day, so answers stay
  comparable. Fallback: the plain hobby name is used.
- FR-5.3 With multiple hobbies, the hobby questions are repeated per hobby, and each
  hobby's score is weighted by its planned minutes.

### FR-6 Full Assessment (Before / After)
- FR-6.1 Before assessment is required once the plan is confirmed, before day 1.
- FR-6.2 After assessment opens on the plan's end date (or every 30 days for long plans,
  or when the user ends a hobby early).
- FR-6.3 Content and scoring as in research doc §2.2 and §3.

### FR-7 Daily Check-in
- FR-7.1 Available once per day, any time of the day, for today only (a missed day stays empty; it is not filled in later). Best done in the evening.
- FR-7.2 Content and scoring as in research doc §2.1.
- FR-7.3 Questions shown in shuffled order; dimension names are hidden; score shown only
  after submitting.
- FR-7.4 Time spent on each answer is recorded by the browser (for the speeding check).
- FR-7.5 One check-in per user per day (database rule).

### FR-8 Validity (anti-lying) checks
- FR-8.1 Every submission (daily and full) gets a Validity Score using: attention check,
  antonym pairs, over-claiming items (full only), same-answer pattern, speeding and
  behaviour mismatch with the user's ticked sessions.
- FR-8.2 Below 40 = "Not reliable": user is asked to retake (once per day); the result is
  excluded from the trend and the report. 40–69 shown with a caution label.

### FR-9 Sessions: done, missed, reschedule
- FR-9.1 Today's page lists today's sessions with **Done / Missed** buttons.
- FR-9.2 Missed session → moved automatically to the next free slot before the plan's end
  date; if none exists, it is marked "skipped".
- FR-9.3 If the user connected Google Calendar, the event is moved there too.

### FR-10 Google Calendar (optional)
- FR-10.1 "Connect Google Calendar" button using Google sign-in (OAuth 2.0).
- FR-10.2 Confirmed sessions are added as events; rescheduled sessions update the event.
- FR-10.3 Only test users added in the Google Cloud project can connect (no Google app
  verification for now).

### FR-11 Dashboard and report
- FR-11.1 Dashboard: today's index, the three dimension scores, a 30-day trend chart
  (7-day moving average), follow-through %, current streak.
- FR-11.2 **Report** (end of month / end of hobby): Before vs After for HI, Happiness,
  Satisfaction, Motivation and each hobby; change Δ with "meaningful change" (≥ 10 points,
  both sides reliable) or "no clear change"; daily trend; week 1 vs last week; best and
  worst days; validity summary.
- FR-11.3 Short plain-language summary written by the AI from the computed numbers
  (numbers themselves never come from the AI). Fallback: template sentences.
- FR-11.4 Report printable / save as PDF via the browser.

### FR-12 Admin panel (like ToknBite staff)
- FR-12.1 Totals: users, active hobby plans, check-ins today.
- FR-12.2 Average Happiness Index trend across all users (no names shown).
- FR-12.3 List of low-validity submissions (user id, date, score, which checks failed).
- FR-12.4 View the question templates.

### FR-13 Demo data
- FR-13.1 A seed script creates demo users with 30–35 days of realistic data:
  one improving user (2 hobbies), one flat/declining user (1 hobby), and one user with
  several low-validity days, plus completed Before/After reports.
- FR-13.2 Demo login details are printed by the script and kept out of GitHub.

---

## 4. Non-functional requirements

| ID | Type | Requirement |
|----|------|-------------|
| NFR-1 | Usability | Daily check-in finishes in about 2 minutes; full assessment in under 7 minutes. Clear labels, one question per row, large tap targets. |
| NFR-2 | Responsive | Works on phone screens (360 px wide) and laptops. |
| NFR-3 | Security | Password hashing; parameterised SQL (`?`); Jinja auto-escaping (XSS); server-side validation of every input; role checks on the server; secret key and API keys only in `.env`, never on GitHub. |
| NFR-4 | Privacy | Users see only their own data; admin sees only anonymous averages and ids; a notice says answers are private and the tool is not medical advice. |
| NFR-5 | Reliability | Site keeps working if Gemini or Google Calendar fail (fallbacks, friendly error message). |
| NFR-6 | Performance | Pages load in under 2 s locally; AI calls show a "generating…" message. |
| NFR-7 | Maintainability | Beginner-readable code: one `app.py` in commented sections, `database.py`, `schema.sql`, `scoring.py` (all formulas in one file), `ai.py`; comments on every function. |
| NFR-8 | Transparency | Every score can be traced to the formula in the research doc. |
| NFR-9 | Cost | ₹0: free tiers only (Gemini free tier, Google Calendar API, free hosting later). |

---

## 5. Constraints
1. Deadline 1 January 2027 (about 4 weeks of build time).
2. Budget ₹0.
3. Code must be understandable by first-year students (Flask, SQLite, HTML/CSS, plain
   JavaScript, Chart.js from a CDN; no React, no build tools).
4. Gemini free tier has rate limits, and Google may use free-tier prompts to improve its
   products, so **no names or emails are sent to the AI**, only hobby names, levels and goals.
5. Google Calendar only for added test users.

## 6. Assumptions
1. Users answer in English.
2. One user uses one account; the site is not shared by several people.
3. Users have regular free time each week.
4. Demo/report results come from the generated demo data set; this is stated clearly in
   the report.

## 7. Out of scope (future work)
Mobile app, push/email reminders, other calendars (Outlook), more than 3 hobbies,
clinical/medical use, password reset by email, languages other than English,
validating our combined index with a large real-user study.

## 8. Approval
Requirements approved by the group leader on 2 December 2026. No open items.
