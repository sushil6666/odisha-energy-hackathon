# GridSathi · Problem 2: Smart Meter Data Analytics · Technical note

Team GridSathi (solo) · application 5DH9-J64H · code: GitHub repository shared with the organisers · results are aggregates only (Terms 8.8) · public demo on made-up data: https://odisha-energy-hackathon-gridsathi.streamlit.app/

## 1. The question a DISCOM officer asks

"Who drives our peak and what should we do about it?" We answer it from 15-minute readings of 1,094 meters and daily register readings of about 22,000 meters. We use OERC's own time-of-day periods (tariff order FY 2026-27, para 509): **solar hours 08:00 to 16:00**, when Odisha has surplus power and the time-of-day (ToD) tariff is 10% lower. **Peak hours are 18:00 to 24:00**, when it is 1.1 times the normal rate. The ToD tariff applies to smart-metered consumers above 10 kW contract demand except irrigation, pumping and agriculture (para 510).

**Headline.** In this sample the busiest hour is midday (12:00), inside solar hours: that is load the state wants. The driver of the OERC peak window is one group, *large and steady users with an evening peak*: 62% of the energy but 67% of peak-hour energy, the largest gap of any group in every division. 515 of 1,093 meters are eligible for the ToD tariff and they carry 62% of peak-hour energy. The action is to move part of that group's evening use into solar hours. Groups busy at midday need no peak action.

## 2. Consumer groups

Each meter is described by its average weekday shape (24 hours, scaled to its own mean), how much it uses on Sundays and how much more in summer (April to June) than winter (December to January). K-means groups are learned on the training months (Sep 2025 to Jul 2026). The number of groups is the largest that stays the same when refitted on random 60% samples (average adjusted Rand index at least 0.9) with no group under 1.5% of meters. Names come from fixed rules on each group's typical meter, written before looking at which group is which.

| Group | Meters | Typical meter | Main tariff |
|---|---|---|---|
| Large and steady, evening peak | 443 | 57 kWh a day, highest at 19:00, same all week and year | General purpose 67% |
| Daytime use | 301 | highest at 12:00, summer 2.1 times winter | General purpose 45%, domestic 35% |
| Summer cooling | 114 | summer 4.1 times winter | Domestic 50% |
| Closed on Sundays | 105 | Sunday 0.34 times weekdays, highest at 11:00 | General purpose 88% |
| Early-morning pumping | 87 | sharp peak at 07:00 (3.7 times its daily average) | Small industry, water works |
| Winter-season users | 19 | summer 0.06 times winter | Farm pumps 32% |
| Little or no use | 24 | under 0.5 kWh a day | |

**Do the groups hold?**

* **Month by month:** 91 to 95% of meters fall in the same group when one month alone is used. The figure is 93 to 94% in August and September 2026, which were not used to learn the groups.
* **Across divisions:** groups learned on one division alone match 71 to 88% of meters in the other divisions.
* **Beyond the sample:** the six groups are recognised from daily register readings alone with 93% accuracy (macro-F1 0.89, 5-fold cross-validation, against 41% for always choosing the largest group). We then place all 20,934 register meters with at least 60 clean days: 39% large and steady, 20% daytime, 13% early-morning pumping, 10% summer cooling, 10% closed on Sundays, 3% winter-season, 5% little or no use.
* **On known answers:** on made-up meters built from six hand-written shapes, the same code recovers the planted groups exactly (70, 50, 25, 25, 20, 10, 10).

## 3. Peaks and load patterns

| Finding (1,093 meters with full daily data, Sep 2025 to Jul 2026) | Value |
|---|---|
| Energy used in solar hours / in OERC peak hours | 38% / 26% |
| Busiest hour of the average day | 12:00 (solar hours), 1.22 times the daily average |
| Peak-window driver: share of peak-hour energy minus share of all energy | large and steady +4.5 points; closed on Sundays −2.3; early-morning pumping −2.8 |
| Monthly highest hour | 11:00 to 12:00 from February to October; 17:00 to 18:00 from November to January |
| Peak to average, monthly | 1.29 (January) to 1.50 (May and September) |
| All ~21,000 register meters: average load 08:00 to 18:00 against 18:00 to 24:00 | 1.23 to 1.32 times higher in daytime, every month |

The register meters record energy in four zones. Matching them to 15-minute data on the 1,091 meters with both shows the zones are OERC's ToD periods: 00:00 to 08:00, 08:00 to 16:00, 16:00 to 18:00, 18:00 to 24:00. So every smart meter already reports its own peak-hour share.

By division the busiest hour differs (07:00 in Khurda, driven by pumping; 18:00 in BED Bhubaneswar; midday in the BCDD divisions). The peak-window driver is the same everywhere.

## 4. Unusual meters (each is a reason for a person to look, not a finding of fault)

| Flag | 15-minute meters (1,094) | All register meters (20,934) |
|---|---|---|
| No use for 7+ days in a row | 106 | 3,900 |
| No readings for 5+ days | 106 (16 also in the row above) | |
| Above twice the contract load 3+ times | 66 | |
| Exports energy (likely rooftop solar) | 30 | 310 |
| Voltage above 253 V in over 10% of readings | 263, clustered: 29 transformers have 2+ such meters | |
| Voltage below 207 V in over 10% of readings | 109 | |

## 5. Recommendations

Each names the group, the action and the effect. Effects in kW use one stated assumption: a consumer who joins moves 10% of their peak-hour use into solar hours.

| Who | Action | Expected effect |
|---|---|---|
| Large and steady, evening peak (443; 230 ToD-eligible) | Show each consumer their peak-hour share and, for ToD consumers, the bill effect of moving use into solar hours | 33 kW off the peak window per 100 consumers who join |
| Closed on Sundays; early-morning pumping | No peak action: below their share at peak. Keep their use in solar hours | Keeps their 48 to 55% solar-hour share out of the evening |
| 44 meters above contract load | Re-assess connected load and revise the contract | 223 kW used above contract (95th percentile) |
| 196 meters with no use or no readings | Field check: faulty meter, cut supply or empty premises | 196 visits |
| 29 transformers with several high-voltage meters | Check the transformer tap setting | 109 meters above 253 V more than 10% of the time |
| 30 exporting meters | Confirm net-metering records | 120 MWh exported a year |

**Rules assistant.** A Rules tab answers questions such as "who is eligible for the ToD tariff?" with the passage, page and paragraph from public OERC documents and a link to the page. It retrieves the regulator's own words and generates nothing. On 15 questions with known answers the right page is in the top 3 for all 15 (5 of them written after tuning).

**Value.** 33 kW over the 6 peak hours is 72 MWh a year per 100 consumers who join. For an eligible consumer each unit moved saves 20% of the normal rate (1.1 times at peak against 0.9 times in solar hours, para 510). For the utility our Stage 1 deck assumed ₹1.80 a unit net (an assumed ₹3 supply-cost gap less a ₹1.20 rebate, 20% of the ₹5.85 HT energy charge), which gives about ₹1.3 lakh a year per 100 consumers. GRIDCO told OERC that peak market prices frequently hover around ₹10 a unit (GRIDCO order FY 2026-27). The shift share and the supply-cost gap are assumptions to test in a pilot against a random waiting group.

## 6. Scored forecast: 15-minute kWh per meter for October 2026

One gradient-boosting model forecasts a whole month ahead. At each month start it summarises every meter's last 7, 28 and 56 days (median and mean per time slot, weekday shape, level, share of zeros). Inputs and target are divided by the meter's 28-day level. The model is trained with that level as weight, so its loss equals the absolute error in kWh that WAPE counts. Two inputs are known for October because the organisers released them: the **power-fail log** (share of each interval spent in an outage) and **meter event times** (a Low PF or current-unbalance event needs current flowing).

| September 2026, history to 31 August (3,003,761 intervals) | WAPE |
|---|---|
| Same slot 28 days earlier (the organisers' rule; about 0.40 on October) | 0.368 |
| Each meter's 28-day median for that time slot | 0.287 |
| Same, cut by the outage share of each interval | 0.268 |
| **GridSathi model** | **0.263** |

Error by week ahead: 0.24, 0.26, 0.26, 0.29, 0.26. Last October used 6% less power per day than September. We scale October by half of that drop (×0.97): on September a full ×0.94 would have cost 0.016 WAPE if no drop came, while ×0.97 costs at most 0.005. The file `5DH9-J64H_S2_predictions.parquet` has 3,001,065 rows, one per test key, all values present and non-negative. The Data Guide does not define TeamID, so we use our application ref 5DH9-J64H (assumption).

## 7. Speed, scale and data assumptions

Full 15-minute data (40 million readings): groups, peaks and flags in about 40 seconds; registers for 22,000 meters in about 75 seconds; the October forecast in about 10 minutes (laptop, 6 cores, 16 GB). DuckDB reads the monthly Parquet files directly; nothing is loaded whole.

| Issue | Our treatment |
|---|---|
| `contract_load` unit | Taken as kW, as the data dictionary says |
| Missing readings | Gaps stay gaps; averages use readings present; meters under 60 clean register days are not grouped |
| Zone counters that jump or do not add up (0.01% of days, 578 meters) | Those days dropped |
| Maximum demand resets on the 1st of each month | Used per month only |
| Test keys end at 31 October 23:45 | Predicted exactly as given |
| Three test meters with no recent history | Fleet median level, shaped by the model |
| Tariff codes excluded from ToD | Codes containing AGR, PMP or PWW (our reading of the code names) |
| Voltage limits | 230 V ±10%; the sample's median is 240 V |

## 8. Security, privacy and responsible use

Challenge data stays outside the repository on the team's computer; the repository's allow-list admits code only. Programs print only aggregates and errors show type and line only. The officer dashboard with the real data listens on this computer only. The public demo runs the same code on made-up meters and can never reach the real data. No attempt is made to re-identify anyone. Data and derived files will be deleted by 31 January 2027.

## 9. Declarations and limits

**Open-source software:** Python; DuckDB 2.0.1 (MIT); pandas 3.1.1, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.9.1 (BSD-3-Clause); PyArrow 26.0.1, Streamlit 1.67.0 (Apache-2.0); pypdf 6.1.1 (BSD-3-Clause); Plotly 7.2.0 (MIT). **AI tools:** Claude Code (Anthropic) helped write code, run analyses on the team's computer and draft documents. It received only aggregate outputs, never raw records. Model training on our sessions is switched off. The team checked and is responsible for everything submitted.

**Limits.** The 1,094 meters are mostly general-purpose consumers (53%) and domestic (21%), so their midday peak is not the whole state's. The 10% shift and the ₹1.80 net value are assumptions. No weather data was used. Transformer ratings are not in the data, so we cannot say which transformers overload at midday. Most register meters have no location, so their groups cannot be mapped by division.
