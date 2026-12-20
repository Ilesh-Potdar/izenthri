# Izenthri – Happiness Index: Research & Design (Draft v1, 2 Dec 2026)

Status: **proposal for guide approval**. Everything here can be cited in the report
(Literature Review, Methodology, Design chapters).

---

## 1. What the research says (summary table)

| # | Source | What it gives us | How Izenthri uses it |
|---|--------|------------------|----------------------|
| 1 | Diener, Emmons, Larsen & Griffin (1985). *The Satisfaction With Life Scale.* J. Personality Assessment 49(1). | 5 items, 1–7 agree scale, total 5–35. Free to use with citation. | **Satisfaction** (global part). |
| 2 | Pavot & Diener (1993). *Review of the SWLS.* Psychological Assessment 5(2). | SWLS is sensitive to change over time. | Justifies using SWLS for **before/after**. |
| 3 | Diener et al. (2010). *New well-being measures: Short scales to assess flourishing and positive and negative feelings (SPANE).* Social Indicators Research 97. | 12 feeling words (6 positive, 6 negative), 1–5 frequency scale. Balance score SPANE-B = P − N, range −24…+24. Alphas ≈ .87 / .81 / .89. Free with citation. | **Happiness** (general part). Negative items also act as built-in reverse items. |
| 4 | Topp, Østergaard, Søndergaard & Bech (2015). *The WHO-5 Well-Being Index: A systematic review.* Psychother. Psychosom. 84. | Converts raw score to 0–100; a change of about 10 points is treated as meaningful. | Our **0–100 scaling** and the **10-point "real change" threshold**. |
| 5 | Lyubomirsky & Lepper (1999). *A Measure of Subjective Happiness.* Social Indicators Research 46. | 4 items, one reverse-coded; shows reverse-coding is standard practice. | Design pattern for reverse items. |
| 6 | Beard & Ragheb (1980). *Measuring leisure satisfaction.* J. Leisure Research 12; short form validated by Kim & Cho (2022), BMC Psychology. | Leisure satisfaction has facets: psychological, social, relaxation, educational, physiological, aesthetic. 1–5 agree scale, mean per facet. | Template for **hobby-specific satisfaction** items. |
| 7 | Ryan & Deci – Intrinsic Motivation Inventory (Center for Self-Determination Theory). | Interest/enjoyment and perceived-competence subscales; includes reverse-worded items. Academic use permitted. | Template for **hobby-specific motivation** items (our own wording). |
| 8 | Kuykendall, Tay & Ng (2015). *Leisure engagement and subjective well-being: A meta-analysis.* Psychological Bulletin 141(2). | Leisure engagement ↔ well-being r = .26, effect passes **through leisure satisfaction**; interventions d = 1.02; *frequency/variety* of leisure predicts well-being better than raw time. | **Core justification** for a hobby-based happiness index and for measuring *how often* not just *how long*. |
| 9 | Locke & Latham (2002). *Building a practically useful theory of goal setting.* American Psychologist 57(9). | Specific goals + feedback improve follow-through. | Weekly plan + weekly feedback loop. |
| 10 | Meade & Craig (2012). *Identifying careless responses in survey data.* Psychological Methods 17(3). | ~10–12% of online responses are careless. Detection: instructed-response items, consistency (synonym/antonym) pairs, longstring, response time. | Our **Validity Score** ("anti-lying" layer). |
| 11 | Reynolds (1982). *Short forms of the Marlowe-Crowne Social Desirability Scale.* J. Clinical Psychology 38(1). | "Too-good-to-be-true" statements detect people presenting themselves unrealistically well. | Idea for our **over-claiming items** (own wording). |
| 12 | Jacobson & Truax (1991). *Clinical significance: a statistical approach to defining meaningful change.* J. Consult. Clin. Psychol. 59(1). | Reliable Change Index: is a before/after change bigger than measurement error? | Basis for "meaningful change" in the **Before/After report**. |
| 13 | Jörke et al. (2025) GPTCoach, CHI'25; Jörke et al. (2026) Bloom, CHI'26; Meywirth et al. (2025) HICSS-58. | LLMs can personalise plans/questions; users worry about trust & privacy. | AI personalises wording only; **scoring stays rule-based and transparent**. |

Key honest statement for the viva: *No questionnaire can make lying impossible. Research
methods can make careless or dishonest answers **harder** and **detectable**. Izenthri
does both and reports a confidence (validity) level with every score.*

---

## 2. Two questionnaires: Full Assessment + Daily Check-in

Decision (2 Dec 2026): questions are asked **daily**, report at the **end of the month or
end of the hobby plan**. Asking SWLS or the full SPANE every day would be wrong (SWLS
measures *overall life* and changes slowly; long daily forms cause fatigue and careless
answers). So Izenthri uses:

| Questionnaire | When | Length | Purpose |
|---------------|------|--------|---------|
| **Full Assessment** (section 2.2) | Day 0 (**Before**) and last day (**After**) | 28–44 items, 5–7 min | Before/After comparison |
| **Daily Check-in** (section 2.1) | Every day | 12–17 items, ~2 min | Daily index, trend chart, follow-through |

### 2.1 Daily Check-in (every evening)

Extra source: Cheung & Lucas (2014), *Assessing the validity of single-item life
satisfaction measures*, Quality of Life Research 23 — a single satisfaction item is a
valid short measure, which lets us ask satisfaction daily.

| Code | Dimension | Item ("today") | Scale | Keying |
|------|-----------|----------------|-------|--------|
| D-P1..P3 | Happiness | How much did you feel **happy / joyful / contented** today? | 1–5 | + |
| D-N1..N3 | Happiness | How much did you feel **sad / angry / afraid** today? | 1–5 | − |
| D-S1 | Satisfaction | Overall, how satisfied are you with today? | 0–10 | + |
| **Per hobby task scheduled today:** | | | | |
| T-DONE | Behaviour | Did you do today's {activity} session? | Yes / Partly / No | checked against task status in app |
| T-MIN | Behaviour | About how many minutes did you spend {activity}? | number | consistency with T-DONE |
| T-H1 | Happiness | I enjoyed {activity} today. | 1–5 | + |
| T-H2 | Happiness | {Activity} felt like a chore today. | 1–5 | − (antonym of T-H1) |
| T-S1 | Satisfaction | I am happy with the progress I made in {hobby} today. | 1–5 | + |
| T-M1 | Motivation | I am looking forward to my next {hobby} session. | 1–5 | + |
| AC (every 3rd day, random position) | Validity | Please select "{random option}" for this question. | — | — |

(If a hobby had no session today, only T-M1 is asked for it.)

**Daily scores**
- `SPANE6_day = (sum(P) − sum(N) + 12) / 24 × 100`
- `H_day = 0.5 × SPANE6_day + 0.5 × mean(norm(T-H1), 100 − norm(T-H2))`
- `S_day = 0.5 × (D-S1 × 10) + 0.5 × norm(T-S1)`
- `FollowThrough_day = Yes 100 / Partly 50 / No 0` (averaged over today's tasks)
- `M_day = 0.5 × norm(T-M1) + 0.5 × FollowThrough_day`
- `HI_day = (H_day + S_day + M_day) / 3` (hobby parts weighted by planned minutes, as in §3)

**Daily validity checks:** attention item, T-H1/T-H2 antonym pair, speeding, same-answer
pattern, and behaviour mismatch (T-DONE = Yes but task not ticked / T-MIN = 0, or
T-DONE = No but T-MIN > 15). Same 100-point penalty scale as §4.

Limitation to state: SPANE-6 "today" is an *adaptation* of SPANE (Diener's scale is
validated for the past 4 weeks; daily-diary studies commonly shorten it this way).

### 2.2 Full Assessment (Before / After)

The user answers **one questionnaire** made of four blocks. Order of items is shuffled
(except numeric questions) and the dimension of each item is never shown.

### Block A – General happiness (SPANE, 12 items, every check-in)
"Think about what you have been doing and experiencing during the **past 7 days**.
How often did you feel…" 1 = Very rarely/never … 5 = Very often/always

Positive: positive, good, pleasant, happy, joyful, contented
Negative: negative, bad, unpleasant, sad, afraid, angry

### Block B – Life satisfaction (SWLS, 5 items, every check-in)
1 = Strongly disagree … 7 = Strongly agree
1. In most ways my life is close to my ideal.
2. The conditions of my life are excellent.
3. I am satisfied with my life.
4. So far I have gotten the important things I want in life.
5. If I could live my life over, I would change almost nothing.

### Block C – Hobby block (AI-personalised, repeated for each hobby, max 3 hobbies)
The **templates are fixed** (so scoring is fixed). The AI only rewrites `{hobby}` /
`{activity}` into natural wording, e.g. hobby "guitar" → activity "practising guitar".
Generated wording is **saved at the baseline** and reused in every later check-in so
Before and After use identical questions.

| Code | Dimension | Template | Scale | Keying |
|------|-----------|----------|-------|--------|
| HH1 | Happiness | In the past 7 days, how often did you feel genuinely happy while {activity}? | 1–5 freq | + |
| HH2 | Happiness | In the past 7 days, how often did {activity} feel like a chore you wanted to avoid? | 1–5 freq | − (antonym of HH1) |
| HM1 | Motivation | I spend time on {hobby} because I enjoy it, not because I feel I have to. | 1–5 agree | + |
| HM2 | Motivation | This week I had to force myself to start {activity}. | 1–5 agree | − (antonym of HM1) |
| HS1 | Satisfaction | I am satisfied with the progress I made in {hobby} this week. | 1–5 agree | + |
| HS2 | Satisfaction | The time I spent on {hobby} this week felt wasted. | 1–5 agree | − (antonym of HS1) |
| HB1 | Behaviour | On how many of the past 7 days did you do at least 15 minutes of {hobby}? | 0–7 | numeric |
| HB2 | Behaviour | About how many minutes in total did you spend on {hobby} in the past 7 days? | number | numeric |

### Block D – Validity items (shown once, mixed in among the others)
| Code | Item | Flag if |
|------|------|---------|
| AC1 | To show you are reading carefully, please select "Rarely" for this question. | answer ≠ Rarely |
| OC1 | I have never felt even slightly bored or frustrated during any hobby. | answer ≥ 4 (agree) |
| OC2 | Every single day this week I felt completely happy, with no bad moments at all. | answer ≥ 4 (agree) |

Length: 12 + 5 + 8 per hobby + 3 = **28 items for 1 hobby, 44 for 3 hobbies** (≈ 4–7 min).

---

## 3. Scoring formulas (all scores 0–100)

Normalise any item: `norm(x, lo, hi) = (x − lo) / (hi − lo) × 100`
Reverse item: `100 − norm(x, lo, hi)`

**General parts**
- SPANE_B = sum(P) − sum(N), range −24…+24 → `SPANE_score = (SPANE_B + 24) / 48 × 100`
- SWLS = sum of 5 items, range 5…35 → `SWLS_score = (SWLS − 5) / 30 × 100`

**Hobby parts (for one hobby k)**
- `Hhobby_k = mean( norm(HH1), 100 − norm(HH2) )`
- `Mattitude_k = mean( norm(HM1), 100 − norm(HM2) )`
- `FollowThrough_k = min( HB1 / sessions_per_week_k , 1 ) × 100` (sessions_per_week comes from the hobby plan)
- `Mhobby_k = 0.5 × Mattitude_k + 0.5 × FollowThrough_k`
- `Shobby_k = mean( norm(HS1), 100 − norm(HS2) )`

**Multiple hobbies** – weighted by the share of weekly time the user planned for each:
`w_k = planned_minutes_k / Σ planned_minutes`, `Hhobby = Σ w_k × Hhobby_k` (same for M and S).

**The three dimensions**
- **Happiness** `H = 0.5 × SPANE_score + 0.5 × Hhobby`
- **Satisfaction** `S = 0.5 × SWLS_score + 0.5 × Shobby`
- **Motivation** `M = Mhobby` (motivation is about the hobbies themselves)

**Izenthri Happiness Index** `HI = (H + S + M) / 3`

Why equal weights: no study gives a reason to rank one dimension above another for
hobbyists; equal weights are transparent and easy to defend (same choice as WHO-5 and
the mid-sem draft). Weights live in one settings constant so they can be changed later.

Bands (for the report page): 0–39 Low · 40–59 Moderate · 60–79 Good · 80–100 High.

---

## 4. Validity Score ("can we trust this answer set?")

Start at 100 and subtract:

| Check (source) | Rule | Penalty |
|----------------|------|---------|
| Attention check (Meade & Craig) | AC1 answered wrongly | −30 |
| Antonym pairs (Meade & Craig) | For each pair (HH1/HH2, HM1/HM2, HS1/HS2, and SPANE happy/sad): both strongly agreed or both strongly disagreed → \|norm(a) − (100 − norm(b))\| ≥ 75 | −10 each (max −30) |
| Over-claiming (Reynolds idea) | OC1 or OC2 ≥ 4 | −10 each |
| Longstring (Meade & Craig) | ≥ 80 % of scale items have the same answer | −20 |
| Speeding (Meade & Craig) | median time per item < 1.5 s (measured in browser) | −20 |
| Behaviour mismatch | HB1 = 0 but HB2 > 0, or HB2 < HB1 × 15, **or** HB1 is 3+ days more than sessions the user ticked "done" in the app that week | −15 |

Result: **≥ 70 Reliable** · **40–69 Use with caution** (shown with warning) ·
**< 40 Not reliable** (user asked to retake; excluded from trend and Before/After).

---

## 5. Before / After report

- **Before** = Full Assessment, taken right after onboarding (day 0).
- **Daily check-ins** → daily index, 7-day moving average on the trend chart.
- **After** = Full Assessment on the hobby plan's end date, or every 30 days for long
  plans (monthly report). Default plan length 30 days.
- The report also includes daily-data summaries: average daily index in week 1 vs last
  week, follow-through %, best/worst days, per-hobby comparison.
- Report shows Before, After and Δ for H, S, M and HI, plus each hobby separately.
- **Meaningful change rule:** |Δ| ≥ 10 points (WHO-5 convention, Topp et al. 2015) **and**
  both questionnaires have validity ≥ 40. Otherwise labelled "no clear change".
  The Jacobson–Truax RCI is cited as the formal statistical basis for this idea.
- AI writes a short plain-language summary of the report; **numbers always come from
  the formulas, never from the AI.**

---

## 6. Honest limitations (say these in the viva)
1. Self-report can still be faked by a careful, consistent liar; we detect careless and
   unrealistic answering, not every lie.
2. Combining SPANE, SWLS and our own hobby items into one index is **our design**; the
   combined index itself is not clinically validated.
3. The 10-point threshold is borrowed from WHO-5; a pilot with real users would be needed
   to set our own.
4. Not a medical or diagnostic tool.
