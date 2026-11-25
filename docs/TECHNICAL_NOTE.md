# Technical note (draft)

Solo entry. Problems 6 and 2. **No result on challenge data is reported yet.** Result tables are filled only from runs on real data.

## Problem 6: Consumer Grievance Intelligence System

| Step | What happens |
|---|---|
| Clean | Unicode form, Odia digits, phone, e-mail, long number and cued-name removal |
| Classify | Word and character TF-IDF with logistic regression, balanced by category. Hand-checked labels count three times; labels the model finds very unlikely count a fifth |
| Danger | Safety keywords (one letter wrong allowed) OR a separate model. Unclear cases offer a safety question to ask. Aim: 97% recall on training folds; floor 95%, target 99% |
| Alert | Goes at once to the section's usual danger office, marked strong or possible. A person confirms or withdraws it |
| Route | Category probabilities times the share of past cases each office finally handled in that section |
| Automate | Only when both category and office are sure: each threshold keeps 95% accuracy in training (category on randomly picked, hand-checked rows) |
| Urgency | Danger, then the category's time limit from the reference file |
| Repeats | Logged outage in the section, otherwise within two hours of the next call. Unclear complaints are linked, never merged; danger alerts are never merged |
| Explain | Words with the largest share of the score; safety word matched |
| Learn | Officer decisions retrain the live model only. Locked rows are never used |

## Problem 2: Smart Meter Data Analytics

Gaps stay gaps. Meters that look faulty (stopped, stuck, over load, silent) are listed for a person and left out when groups are learned; a bill mismatch is listed only. No group may be under 3% of meters. Each meter's average day is scaled to sum to 1, so shape is kept apart from size. KMeans groups; the number of groups is the largest that stays stable on random halves. Peak share uses each feeder's ten highest days. Billing-only consumers get a group from a boosted-tree classifier. Actions are costed only for consumers already on time-of-day rates whose evening use pays for the contact. They are chosen on the earlier half of the training months and counted on the later half.

## How leakage is prevented

Time split with a one-day embargo; one P2 feeder locked; inputs limited to what is known on arrival; thresholds from cross-fitted training predictions; `--final` opens locked data once. dbt tests enforce the first three. Each was checked by breaking it on purpose.

## Privacy and security

Data stays outside the repository. AI sessions are refused. Errors show type and line only. Groups under 10 are hidden. Dashboards and the scoring service listen on this computer only; the service keeps no log and never repeats what it received. Real data needs a sign-in: salted scrypt passwords, two roles, a lock after five wrong tries and a 30-minute idle limit. The service needs a key. Officer logs are append-only and hold no free text from complaints.

## Known limits

- Name removal works only after cues such as "my name is". It will miss others; the utility's masking is the main protection.
- The sign-in is local to one computer. A utility should connect its own staff sign-in. Made-up demo data opens without one until an account exists.
- A complaint whose words say nothing about danger cannot be caught by any model without many false alarms.
- The Odia safety question has not been checked by a fluent reader.
- Alerts are shown on screen only. No crew system is connected.
- One decision on a merged ticket is logged and learned for the lead complaint only.
- The published fields hold no urgency label, so danger labels come from sub-categories and hand checks.
- Meter-fault rules are tested only on planted faults. A faulty meter's readings still count in the feeder peak until someone checks it.
- Outage matching is tested only on a made-up log and assumes the log names the section.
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
