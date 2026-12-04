# Demo videos: two scripts of 3 minutes each (Problem 6 and Problem 2)

Rules for both videos:
* Screens: the public demos on made-up data and the final decks only. Never record a screen with the real data (Terms 8.8: aggregates only). The real results are on the deck slides.
* About 340 spoken words each, at an easy pace. Pause briefly at each click.
* Before recording: open both public apps 5 minutes early (they sleep and the P6 demo takes about 2 minutes to build). Reboot the P6 app first so its decisions log is empty.
* Record at 1920×1080 in the browser at 100% zoom. Windows: Win+Alt+R (Game Bar) or OBS. Speak into a headset microphone.

P6 demo: https://odisha-energy-hackathon-p6-dashboard.streamlit.app/
P2 demo: https://odisha-energy-hackathon-gridsathi.streamlit.app/

## Video 1 · Problem 6: Consumer Grievance Intelligence (3:00)

| Time | Screen and action | Say |
|---|---|---|
| 0:00 | Deck P6, slide 2 | Odisha's four DISCOMs handled 18 lakh outage and billing cases in 2022-23. Electrical accidents killed 80 people in 2025-26. GridSathi is a complaint desk that helps a section officer act on the right complaint first. |
| 0:15 | Same slide, point at cards 3 and 4 | The released complaints carry no text: only time, channel, place, segment and category. So we built an intake model. The moment a complaint arrives it predicts the type, the office and the hours to close. It ranks likely emergencies and flags deadline risk. |
| 0:35 | P6 demo, Emergency watch list. Point at the banner and the five numbers | This is the desk on made-up complaints. The same code runs on the real data on my own computer. Five numbers sum up the day. The emergency watch list is ranked by score. |
| 0:50 | Click the first row. The card opens | Each complaint opens a card: the prediction, the reasons from history and the deadline. The officer confirms or overrides. |
| 1:00 | Click Save decision, then the Decisions log tab | Every decision is saved to a log. Overrides become labels for the next model. |
| 1:10 | Tabs: Needs an officer, Filed automatically, Outage bursts | Complaints the model is unsure about go to an officer, riskiest deadline first. Confident ones are filed automatically, never an emergency. Outage bursts turn many calls from one section into one fault and one crew. |
| 1:30 | Rules tab. Pick "Time limit to restore a normal fuse-off in a rural area" | Officers can ask about time limits. The answer is the regulator's own words with the page cited. Nothing is generated. |
| 1:45 | Deck P6, slide 5 | We trained on April to November, set every threshold on December and report January once. Type macro-F1 is 0.466 against 0.296 for the simple rule. 20.8% of complaints are filed automatically at 95.6% accuracy. The watch list catches 71% of emergencies at 65 flags per thousand. 72% of deadline flags are real misses. |
| 2:15 | Deck P6, slide 6 | Emergencies need the complaint's words. Catching 92% would flag 40% of all complaints. We recommend an emergency option in the phone menu and the app. |
| 2:35 | Deck P6, slide 10 | On intake fields alone the desk saves 18,754 staff hours a year. That is ₹18.8 lakh at an assumed ₹100 an hour: three-quarters of the assumed running cost. With complaint text the case pays back in about 26 months. |
| 2:52 | Deck P6, slide 11 | The data stays on the team's computer and a person stays in charge. Thank you. |

## Video 2 · Problem 2: Smart Meter Data Analytics (3:00)

| Time | Screen and action | Say |
|---|---|---|
| 0:00 | Deck P2, slide 2 | Odisha has surplus power in solar hours and a deficit in the evening. The time-of-day tariff is 10% cheaper from 8 am to 4 pm and 1.1 times from 6 pm to midnight. GridSathi answers the planner's question: who drives our peak and what should we do about it? |
| 0:20 | Deck P2, slide 4 | From 15-minute readings of 1,094 meters we describe each meter's day, its Sundays and its seasons. We keep only groups that stay the same when refitted. Fixed rules name them. A second model extends them to 20,934 register meters. |
| 0:42 | P2 demo, Peak driver tab. Point at the banner and the shaded hours | This is the dashboard on made-up meters. The same code runs on the real data on my own computer. The peak driver tab shows which group fills 6 pm to midnight. The shaded bands are OERC's solar and peak hours. |
| 1:00 | Pick a division in the sidebar, then All divisions again | Every view filters by division and tariff. |
| 1:08 | Tabs: Consumer groups, Meters to check, Actions | Each group has a name and a typical day. Meters to check lists no use, data gaps, use above contract load and high voltage: each is a reason to look, not a fault. Actions name the group, the step and the expected effect, with the rule linked. |
| 1:32 | Rules tab. Pick "Who is eligible for the ToD tariff?" | Officers can ask about a rule and get the regulator's passage with the page. Nothing is generated. |
| 1:45 | Deck P2, slide 5 | On the real sample midday is the busiest hour: load the state wants. One group, large and steady users, has 62% of the energy but 67% of the peak-window energy. That is the biggest gap in every division. 515 of 1,093 meters are eligible for the tariff and carry 62% of peak-window energy. |
| 2:10 | Deck P2, slide 6 | The groups hold. 91 to 95% of meters stay in their group month by month. Registers alone recognise the group 93% of the time. |
| 2:22 | Deck P2, slide 7 | For October we forecast every meter every 15 minutes. On September, which the model never saw, the error is 0.263 against 0.368 for the organisers' rule. |
| 2:37 | Deck P2, slide 9 | If 100 consumers move a tenth of their evening use into solar hours, that is 33 kW off the peak. Across four DISCOMs our assumed case is ₹63 lakh a year with payback in about 27 months. |
| 2:52 | Deck P2, slide 10 | The data stays on the team's computer and officers approve every action. Thank you. |

## Checks before upload

* Each video is 3:00 or less.
* No screen shows a real complaint ID, meter ID or a non-aggregate number.
* The made-up data banner is visible whenever a demo app is on screen.
