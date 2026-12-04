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
4. **Emergency watch list:** a separate yes/no model whose threshold is set on December to catch 60% of emergencies.
5. **Sub-types:** predicted inside the predicted type (11 sub-types).
6. **Safe automation:** a complaint is filed automatically only when the model's confidence clears a threshold set on December to keep 96% accuracy, so that unseen months stay above 95%. Anything predicted or watch-listed as an emergency is never automated. All others go to an officer.
7. **Deadline-breach flag:** the utility's response-time rules matched to sub-types (Section 5), then a yes/no model of breach at intake. The riskiest 25% are flagged (cut-off set on December).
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
| Deadline flag on screen (riskiest 22% of January) | | **72% of flags are real misses**; a third of all misses caught |
| Emergency watch list on screen | | **71% of emergencies** at 65 flags per 1,000 complaints |
| Safe automation (aim 96% on December) | | **20.8% of complaints filed automatically at 95.6% accuracy** |

**Emergencies.** The emergency model ranks emergencies 55 times better than chance (average precision 0.165 against 0.003). It still cannot meet the 95 to 99% recall the organisers named as standard without flooding officers:

| Emergency recall (Jan) | Alerts per 1,000 complaints |
|---|---|
| 0.53 to 0.62 | 30 to 40 (46 to 62 a day) |
| 0.71 (the watch list on screen) | 65 |
| 0.82 to 0.84 | 140 to 150 |
| 0.92 | about 400 |

Without the complaint's words no model can tell a fallen wire from a routine fuse call on the same street. Our recommendation: add an emergency option to the IVRS menu and the app or send the text to the model. Until then the lane is a ranked watch list, not a promise of recall.

**Resolution time.** Many meter, voltage and billing complaints are closed in bulk on single days (20,703 on 10 August 2025). This sets a floor on any intake model: even knowing the true type only reaches 98.9 hours. Outage complaints are predicted within about 36 hours on average; billing and meter complaints carry most of the error.

**Weak spots.** Sub-type "Arrears wrong" (F1 0.00) and "High Voltage" (0.03) are rarely told apart from their siblings at intake. Aiming automation at 95% on December gave 94.6% on January; aiming at 96% gives 95.6%.

The test file (`5DH9-J64H_S6_predictions.csv`, 122,466 rows) passes every rule in the Data Guide: exact columns, one row per key, labels spelt exactly, values finite and office consistent with type. The Data Guide does not define TeamID, so we use our application ref 5DH9-J64H (assumption).

## 4. The officer screen

`dashboard/p6_app.py` (`./run.sh p6desk`) shows one day's queue for a division or section in four lanes: **emergency watch list** (ranked), **needs an officer** (ranked by deadline risk), **filed automatically** and **outage bursts** (sections with 3 or more complaints within an hour: one fault, one crew). Each complaint opens a card: predicted type, sub-type, office and confidence; the reasons ("Via Chat Bot: 45% of past complaints were …; 7 other complaints from this section in the last hour"); expected hours against the rule's limit; and a confirm-or-override form that writes to the decisions log. In **replay** (January) the card also shows the true answer, so officers and the jury can see where the model is right and wrong; **live** shows the test months. A rules search answers time-limit questions with the cited page of the OERC standards. A public copy runs on made-up complaints only: https://odisha-energy-hackathon-p6-dashboard.streamlit.app/.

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
* **Measured automation:** 20.8% of complaints filed without a person at 95.6% accuracy, from the January check (Section 3). Our Stage 1 deck assumed 60%; the measured figure replaces it.
* **Staff time saved:** 18,03,247 × 20.8% × 3 minutes = **18,754 hours a year = ₹18.8 lakh** at an assumed ₹100 an hour. Low (2 minutes) ₹12.5 lakh; high (4 minutes) ₹25.0 lakh.
* **Cost:** assumed ₹24 lakh a year for support and hosting across four DISCOMs.

On intake fields alone the staff time saved (₹18.8 lakh) covers about three-quarters of the assumed running cost (₹24 lakh). It does not repay the build. The case rests on what intake prediction adds beyond staff time: breach flags before the deadline, burst-based outage grouping and a ranked emergency list. The step change comes when complaint text is available. With text, the automation share our Stage 1 deck assumed (60%) would give ₹54 lakh (low ₹24 lakh, high ₹84 lakh).

**Speed and scale.** On a laptop (6 cores, 16 GB) features for all 956,283 complaints plus one model take about 5 minutes; the full test-file run (two models and the hours step) takes about 10. Scoring a new complaint is a table lookup plus one model call. The same code runs for any DISCOM with the same intake fields.

## 7. Security, privacy and responsible use

* Challenge data stays outside the repository on the team's computer. The repository's allow-list admits code files only.
* Programs print only counts, scores and class names. Errors show type and line, never values.
* The live demo runs on this computer only. A public demo app uses made-up data only.
* No attempt to re-identify anyone. Data and every derived file will be deleted by 31 January 2027 (Terms 8.9).
* A predicted or watch-listed emergency is never filed automatically. Every automatic decision can be opened and overridden; decisions go to an append-only log that stores choices, never free text.

## 8. Declarations (Terms 9.3 and 9.4)

**Open-source software:** Python; DuckDB 2.0.1 (MIT); pandas 3.1.1, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1 (BSD-3-Clause); PyArrow 26.0.1, Streamlit 1.67.0, dbt-core 1.12.7, dbt-duckdb 1.11.1 (Apache-2.0); pypdf 6.1.1 (BSD-3-Clause); Plotly 7.2.0, pytest 9.2.0 (MIT). All used under their licences.

**AI tools:** Claude Code (Anthropic) helped write code, run analyses on the team's computer and draft documents. It received only aggregate outputs (counts, scores, class names), never raw records. Model training on our sessions is switched off. The team checked and is responsible for everything submitted.

## 9. Limits

* No complaint text in the data, so emergency recall is far below 95%. Stated plainly rather than hidden behind a threshold.
* Office accuracy is 0.4 points below the simple rule while office macro-F1 is higher: we trade a little on the largest office for better routing to the billing and meter teams.
* Explanations are intake reasons (channel, place, burst), not words from the complaint.
* The deadline flag is a priority list: it is right 72% of the time but catches only a third of misses.
* Officer overrides are logged as labels; retraining from them is a manual step.
