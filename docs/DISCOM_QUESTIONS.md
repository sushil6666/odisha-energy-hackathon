# Questions for one DISCOM or 1912 person (20 minutes)

Ask for rough figures, not records. Write no consumer's details. Say whether the person may be named; otherwise write "a DISCOM officer".

| # | Question | Replaces this assumption | Answer |
|---|---|---|---|
| 1 | How many minutes to read and assign one complaint, not counting the call? | 5 / 3 / 2 minutes (`OFFICER`) | |
| 2 | How many people assign complaints at one time, day and night? | 1 / 1 / 2 officers (`OFFICER`) | |
| 3 | Roughly what does an hour of that work cost? | Rs 100 (`WAGE_PER_HOUR`) | |
| 4 | Of 10 complaints, how many first go to the wrong office? | Measured from the routing trail | |
| 5 | What happens today when someone reports a fallen wire? Who is told and how fast? | Alert goes to the section's usual danger office | |
| 6 | How many false danger alerts a day would a crew accept before ignoring them? | No limit set | |
| 7 | How do you spot that ten calls are one outage? | Two-hour rule, outage log | |
| 8 | Which software holds complaints? Can it call another service? | Local scoring service | |
| 9 | Would an officer accept a suggested office they can change? | Person confirms unsure cases | |
| 10 | What does it cost to reach one consumer about peak hours: message, call, visit? | Rs 100 / 50 / 30 a year (`SHIFT`) | |

Afterwards: put the figures into `common/assumptions.py`, then run `./run.sh replay` and `./run.sh p2`.
Two people who differ are more useful than one: keep both answers as the low and high case.
