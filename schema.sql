-- schema.sql: the design of every table in izenthri.db
-- Running this file DELETES all old data and creates empty tables.

DROP TABLE IF EXISTS google_tokens;
DROP TABLE IF EXISTS reports;
DROP TABLE IF EXISTS hobby_scores;
DROP TABLE IF EXISTS answers;
DROP TABLE IF EXISTS checkups;
DROP TABLE IF EXISTS assessments;   -- old name, removed
DROP TABLE IF EXISTS checkins;
DROP TABLE IF EXISTS sessions;
DROP TABLE IF EXISTS hobbies;
DROP TABLE IF EXISTS free_slots;
DROP TABLE IF EXISTS users;

-- People who can log in. role is 'user' or 'admin'.
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT    NOT NULL,
    email         TEXT    NOT NULL UNIQUE,
    password_hash TEXT    NOT NULL,
    role          TEXT    NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'admin')),
    age_group     TEXT,                              -- optional, for anonymous statistics
    occupation    TEXT,                              -- optional
    created_at    TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- When a user is free each week. weekday: 0 = Monday ... 6 = Sunday. Times are 'HH:MM'.
-- The website offers 4 time blocks per day (morning, afternoon, evening, night).
CREATE TABLE free_slots (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    weekday    INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    start_time TEXT    NOT NULL,
    end_time   TEXT    NOT NULL
);

-- One row per hobby plan.
CREATE TABLE hobbies (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id             INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name                TEXT    NOT NULL,
    category            TEXT    NOT NULL DEFAULT 'other',   -- from hobby_library.py
    activity_phrase     TEXT    NOT NULL,     -- used in questions, e.g. "playing guitar"
    progress_phrase     TEXT    NOT NULL,     -- used in questions, e.g. "your chord changes"
    level               TEXT    NOT NULL,     -- Beginner / Intermediate / Advanced
    goal                TEXT    NOT NULL,
    minutes_per_session INTEGER NOT NULL,
    sessions_per_week   INTEGER NOT NULL,
    start_date          TEXT    NOT NULL,     -- 'YYYY-MM-DD'
    end_date            TEXT    NOT NULL,
    status              TEXT    NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'active', 'ended')),
    created_at          TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Each planned hobby session (the "tasks").
CREATE TABLE sessions (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    hobby_id          INTEGER NOT NULL REFERENCES hobbies(id) ON DELETE CASCADE,
    user_id           INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_date      TEXT    NOT NULL,
    start_time        TEXT    NOT NULL,
    end_time          TEXT    NOT NULL,
    plan_text         TEXT    NOT NULL,
    status            TEXT    NOT NULL DEFAULT 'planned'
                      CHECK (status IN ('planned', 'done', 'missed', 'skipped')),
    rescheduled_from  INTEGER REFERENCES sessions(id) ON DELETE SET NULL,
    calendar_event_id TEXT
);

-- One daily check-in per user per day. Scores are 0-100.
CREATE TABLE checkins (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    checkin_date    TEXT    NOT NULL,
    happiness       REAL    NOT NULL,
    satisfaction    REAL    NOT NULL,
    motivation      REAL    NOT NULL,
    happiness_index REAL    NOT NULL,
    validity_score  INTEGER NOT NULL,
    validity_notes  TEXT    NOT NULL DEFAULT '',
    total_seconds   REAL    NOT NULL DEFAULT 0,
    attempt         INTEGER NOT NULL DEFAULT 1,    -- 2 = the user retook an unreliable check-in
    day_score       REAL    NOT NULL DEFAULT 0,    -- general questions only (for hobby-day comparison)
    coach_note      TEXT    NOT NULL DEFAULT '',   -- short AI (or rule-based) note
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
    UNIQUE (user_id, checkin_date)
);

-- 2-week check-ups. The first one is the BEFORE score, later ones are compared with it.
CREATE TABLE checkups (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id         INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    taken_on        TEXT    NOT NULL,
    happiness       REAL    NOT NULL,
    satisfaction    REAL    NOT NULL,
    motivation      REAL    NOT NULL,
    happiness_index REAL    NOT NULL,
    who5_score      REAL    NOT NULL,              -- WHO-5 well-being, 0-100
    ladder_score    REAL    NOT NULL,              -- Cantril ladder, 0-100
    validity_score  INTEGER NOT NULL,
    validity_notes  TEXT    NOT NULL DEFAULT '',
    total_seconds   REAL    NOT NULL DEFAULT 0,
    created_at      TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Every single answer. source_type says whether it belongs to a check-in or a check-up.
CREATE TABLE answers (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id       INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source_type   TEXT    NOT NULL CHECK (source_type IN ('checkin', 'checkup')),
    source_id     INTEGER NOT NULL,
    hobby_id      INTEGER REFERENCES hobbies(id) ON DELETE CASCADE,
    question_code TEXT    NOT NULL,
    value         REAL    NOT NULL,
    seconds       REAL    NOT NULL DEFAULT 0
);

-- Score of each hobby inside one check-in or check-up.
CREATE TABLE hobby_scores (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    source_type  TEXT    NOT NULL CHECK (source_type IN ('checkin', 'checkup')),
    source_id    INTEGER NOT NULL,
    hobby_id     INTEGER NOT NULL REFERENCES hobbies(id) ON DELETE CASCADE,
    happiness    REAL,
    satisfaction REAL,
    motivation   REAL
);

-- Monthly / end-of-hobby report: first check-up (Before) vs last check-up (After).
CREATE TABLE reports (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    before_id    INTEGER NOT NULL REFERENCES checkups(id) ON DELETE CASCADE,
    after_id     INTEGER NOT NULL REFERENCES checkups(id) ON DELETE CASCADE,
    period_start TEXT    NOT NULL,
    period_end   TEXT    NOT NULL,
    summary      TEXT    NOT NULL,               -- written by AI (or rules)
    tips         TEXT    NOT NULL DEFAULT '[]',  -- JSON list of 3 tips
    created_at   TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Google Calendar connection (secret, never shown to anyone).
CREATE TABLE google_tokens (
    user_id      INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    token_json   TEXT    NOT NULL,
    connected_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
);

-- Indexes make the most common searches fast.
CREATE INDEX idx_sessions_user_date ON sessions (user_id, session_date);
CREATE INDEX idx_answers_source     ON answers (source_type, source_id);
CREATE INDEX idx_checkins_user_date ON checkins (user_id, checkin_date);
CREATE INDEX idx_checkups_user_date ON checkups (user_id, taken_on);
