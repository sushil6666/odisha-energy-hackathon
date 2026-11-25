# Technical note (draft)

Solo entry. Problems 6 and 2. **No result on challenge data is reported yet.** Result tables are filled only from runs on real data.

## Problem 6: Consumer Grievance Intelligence System

| Step | What happens |
|---|---|
| Clean | Unicode form, Odia digits, phone, e-mail, long number and cued-name removal |
| Classify | Word and character TF-IDF with logistic regression, balanced by category |
| Danger | Safety keywords OR a separate model. Aim: 97% recall on training folds; floor 95%, target 99% |
| Alert | Goes at once to the section's usual danger office, marked strong or possible. A person confirms or withdraws it |
| Route | Most common final office for the predicted category and section |
| Automate | Only above a confidence threshold that keeps 95% accuracy on randomly picked, hand-checked training rows |
| Urgency | Danger, then the category's time limit from the reference file |
| Repeats | Outage complaints in one section, each within two hours of the next |
| Explain | Words with the largest share of the score; safety word matched |
| Learn | Officer decisions retrain the live model only. Locked rows are never used |

## Problem 2: Smart Meter Data Analytics

Gaps stay gaps. Each meter's average day is scaled to sum to 1, so shape is kept apart from size. KMeans groups; the number of groups is the largest that stays stable on random halves. Peak share uses each feeder's ten highest days. Billing-only consumers get a group from a boosted-tree classifier. Actions are costed only for consumers already on time-of-day rates.

## How leakage is prevented

Time split with a one-day embargo; one P2 feeder locked; inputs limited to what is known on arrival; thresholds from cross-fitted training predictions; `--final` opens locked data once. dbt tests enforce the first three. Each was checked by breaking it on purpose.

## Privacy and security

Data stays outside the repository. AI sessions are refused. Errors show type and line only. Groups under 10 are hidden. Dashboards and the scoring service listen on this computer only; the service keeps no log and never repeats what it received. Officer logs are append-only and hold no free text from complaints.

## Known limits

- Name removal works only after cues such as "my name is". It will miss others; the utility's masking is the main protection.
- "Working as" is a list, not a secure login. A utility needs its own sign-in.
- Alerts are shown on screen only. No crew system is connected.
- One decision on a merged ticket is logged and learned for the lead complaint only.
- The published fields hold no urgency label, so danger labels come from sub-categories and hand checks.
- Repeats are not yet matched to feeder trips.
- All money, staffing and shift rates are assumptions, listed in `common/assumptions.py`.

## Results on real data (to fill)

| Measure | Baseline | Ours | Count |
|---|---|---|---|
| P6 category-average accuracy | | | |
| P6 danger recall, with range; false alarms per 1,000 | | | |
| P6 correct office | | | |
| P6 share automated at 95% accuracy | | | |
| P6 minutes to the right office | | | |
| P2 energy in wrong hour, unseen month and feeder | | | |
| P2 billing-only group correct | | | |

## AI tools and licences

Claude Code was used to draft the decks, code and this note. No challenge data was given to it. Licences are listed in the README.
