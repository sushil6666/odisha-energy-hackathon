# GridSathi · Problem 6: Consumer Grievance Intelligence · Technical note

Team GridSathi (solo) · application 5DH9-J64H · code: GitHub repository shared with the organisers · results are aggregates only (Terms 8.8)

## 1. What we built and what the data allowed

The released complaints have **no complaint text**. Each test complaint gives only its time, channel (`source`), place (circle, division, sub-division, section), rural or urban segment and consumer category. We therefore built an **intake model**: from the moment a complaint arrives it predicts the complaint type, office and resolution time. It also flags likely emergencies and deadline breaches.

| Part | Data | Period | Rows |
|---|---|---|---|
| Training | all fields | Apr to Nov 2025 | 742,132 |
| Validation (our tuning and check) | all fields | Dec 2025 (tuning), Jan 2026 (check) | 91,685 |
| Hidden test | intake fields only | Feb to Mar 2026 | 122,466 |

Every number below was set on December 2025 and reported once on January 2026 (47,070 complaints), which no setting has seen.

## 2. Method

What is new: office routing reduced to a type rule found in the data; burst counts that let an intake model see area outages; and a resolution-time estimate built for the bulk closures in this data.

1. **Office follows type.** In every labelled month the office is fixed by the type: Meter Management goes to the Meter Management Group; Billing Matters and Meter Reading go to the Billing Group; all other types go to the Section Office. We predict the type and map it.
2. **Features known at intake:** channel, place, segment, category, hour, weekday, month, plus "burst" counts: complaints from the same section, sub-division and division in the previous 15, 60, 180 and 1,440 minutes, by channel. A burst in one section is the signature of an area outage.
3. **Model:** gradient-boosted trees (scikit-learn `HistGradientBoostingClassifier`, native categories). Rare types get more weight (inverse frequency, square root). Per-type log offsets are tuned on December for macro-F1.
4. **Emergency lane:** a separate yes/no model whose alarm threshold is set on December for a chosen recall.
5. **Sub-types:** predicted inside the predicted type (11 sub-types).
6. **Safe automation:** a complaint is filed automatically only when the model's confidence clears a threshold set on December to keep 95% accuracy. All others go to an officer.
7. **Deadline-breach flag:** the utility's response-time rules matched to sub-types (Section 5), then a yes/no model of breach at intake.
8. **Resolution hours:** the type probabilities (with training weights removed) mixed over each type's recent hour distribution. We choose the value with the lowest expected absolute error ("mixture median").

## 3. Results on January 2026 (unseen)

| Measure | Simple rule | GridSathi |
|---|---|---|
| Complaint type, macro-F1 (organiser baseline about 0.29) | 0.296 (type by channel) | **0.466** |
| Office, macro-F1 | 0.659 | **0.735** |
| Office, accuracy | 0.988 | 0.984 |
| Sub-type, macro-F1 | | 0.308 |
| Emergency recall in the main model (125 emergencies) | 0 | 0.27 |
| Resolution time, mean absolute error | 120.3 h (one number for all) | **113.2 h** |
| Deadline breach, average precision (48% of complaints breach) | 0.526 (past rate of the true type, optimistic) | **0.683** |
| Safe automation | | 23.1% of complaints filed automatically at 94.6% accuracy |

**Emergencies.** The emergency model ranks emergencies 55 times better than chance (average precision 0.165 against 0.003). It still cannot meet the 95 to 99% recall the organisers named as standard without flooding officers:

| Emergency recall (Jan) | Alerts per 1,000 complaints |
|---|---|
| 0.53 to 0.62 | 30 to 40 (46 to 62 a day) |
| 0.82 to 0.84 | 140 to 150 |
| 0.92 | about 400 |

Without the complaint's words no model can tell a fallen wire from a routine fuse call on the same street. Our recommendation: add an emergency option to the IVRS menu and the app or send the text to the model. Until then the lane is a ranked watch list, not a promise of recall.

**Resolution time.** Many meter, voltage and billing complaints are closed in bulk on single days (20,703 on 10 August 2025). This sets a floor on any intake model: even knowing the true type only reaches 98.9 hours. Outage complaints are predicted within about 36 hours on average; billing and meter complaints carry most of the error.

**Weak spots.** Sub-type "Arrears wrong" (F1 0.00) and "High Voltage" (0.03) are rarely told apart from their siblings at intake. The automation threshold missed 95% by 0.4 points on January; the next run aims at 96% on December.

The test file (`GridSathi_S6_predictions.csv`, 122,466 rows) passes every rule in the Data Guide: exact columns, one row per key, labels spelt exactly, values finite and office consistent with type.

## 4. How a section office would use it

Planned screen per complaint: predicted type, sub-type and office; confidence; expected hours; a breach flag; an emergency score with its reasons (channel, place, burst count); and an override. The officer screen with override, audit log and retraining from officer decisions (`dashboard/app.py`, `p6/feedback.py`) was built and tested in Stage 1 on made-up data that included complaint text. Connecting it to the intake model above is the remaining step before the live demo. Complaints the model is unsure about always go to a person. A rules search in our dashboard answers time-limit questions (for example the rural fuse-off limit) with the cited page of the OERC standards.

## 5. Data assumptions (the data are real, so we state how we treat each issue)

| Issue found | Our treatment |
|---|---|
| 91 completions before the complaint time; 133 with no completion date | Left out of resolution-time training |
| Bulk closures on single days | Kept: they are what the utility records. Hours are learned on recent months only (Sep to Dec for the check, Oct to Jan for the test file) because closure habits change |
| 4,113 cancelled complaints with completion times | Kept as recorded |
| Test-only channel `CCOB` (63) and category `ENRGY_ADT` (1) | Treated as unknown; the model falls back on the other fields |
| 924 exact duplicate intakes (125 in test) | Kept: each is a separate key to predict |
| Response-time rules use headings, not types; no rule for emergencies | Fuse-off: 6 h towns, 24 h rural (individual no-supply). Line breakdown: 12 h / 24 h (area no-supply). Voltage: 15 days. Meter replacement: 30 working days, taken as 42 calendar days. Bill complaints: 30 days. Emergencies go to the alert lane |

## 6. Value, cost and scale

Workings follow our Stage 1 deck. Every rupee figure has a source or a stated assumption.

* **Cases:** 18,03,247 outage and billing cases across the four DISCOMs in 2022-23 (OERC, DISCOM performance on affidavit, carry-overs included).
* **Measured automation:** 23.1% of complaints filed without a person, from the January check (Section 3). Our Stage 1 deck assumed 60%; the measured figure replaces it.
* **Staff time saved:** 18,03,247 × 23.1% × 3 minutes = **20,828 hours a year = ₹20.8 lakh** at an assumed ₹100 an hour. Low (2 minutes) ₹13.9 lakh; high (4 minutes) ₹27.8 lakh.
* **Cost:** assumed ₹24 lakh a year for support and hosting across four DISCOMs.

On intake fields alone the staff time saved (₹20.8 lakh) covers most of the assumed running cost (₹24 lakh). It does not repay the build. The case rests on what intake prediction adds beyond staff time: breach flags before the deadline, burst-based outage grouping and a ranked emergency list. The step change comes when complaint text is available. With text, the automation share our Stage 1 deck assumed (60%) would give ₹54 lakh (low ₹24 lakh, high ₹84 lakh).

**Speed and scale.** On a laptop (6 cores, 16 GB) features for all 956,283 complaints plus one model take about 5 minutes; the full test-file run (two models and the hours step) takes about 10. Scoring a new complaint is a table lookup plus one model call. The same code runs for any DISCOM with the same intake fields.

## 7. Security, privacy and responsible use

* Challenge data stays outside the repository on the team's computer. The repository's allow-list admits code files only.
* Programs print only counts, scores and class names. Errors show type and line, never values.
* The live demo runs on this computer only. A public demo app uses made-up data only.
* No attempt to re-identify anyone. Data and every derived file will be deleted by 31 January 2027 (Terms 8.9).
* Rule for the officer screen: a predicted emergency is never filed automatically or merged. Every automatic decision can be overridden and is logged.

## 8. Declarations (Terms 9.3 and 9.4)

**Open-source software:** Python; DuckDB 2.0.1 (MIT); pandas 3.1.1, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1 (BSD-3-Clause); PyArrow 26.0.1, Streamlit 1.67.0, dbt-core 1.12.7, dbt-duckdb 1.11.1 (Apache-2.0); pypdf 6.1.1 (BSD-3-Clause); Plotly 7.2.0, pytest 9.2.0 (MIT). All used under their licences.

**AI tools:** Claude Code (Anthropic) helped write code, run analyses on the team's computer and draft documents. It received only aggregate outputs (counts, scores, class names), never raw records. [Sushil to confirm: model training on our sessions is switched off.] The team checked and is responsible for everything submitted.

## 9. Limits

* No complaint text in the data, so emergency recall is far below 95%. Stated plainly rather than hidden behind a threshold.
* Office accuracy is 0.4 points below the simple rule while office macro-F1 is higher: we trade a little on the largest office for better routing to the billing and meter teams.
* Explanations will be intake reasons (channel, place, burst), not words from the complaint. They are not yet shown on screen.
* Outage bursts are model inputs; a map of outage clusters for officers is not yet built.
