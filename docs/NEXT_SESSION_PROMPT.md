Continue my Odisha Energy Innovation Hackathon 2027 (PanIIT) entry. Solo, independent professional, Problems 6 (main) and 2. Repo: ~/odisha-energy-hackathon (GitHub private sushil6666/odisha-energy-hackathon, branch main). First read the memory note odisha-energy-hackathon.md, README.md, docs/TECHNICAL_NOTE.md and git log.

RULES
- Never open, print or ask for challenge data, samples or error output containing it. Do not open dataset emails, links or attachments. Use made-up data only (~/odisha-energy-synthetic). I run real data (~/odisha-energy-data) in my own terminal.
- Do not print secrets or dump ~/.claude/settings.json. Remind me to revoke GitHub tokens starting ghp_nVF8 and ghp_UAZa until I say it is done.
- Do not send any email unless I approve the exact text.
- No subagents unless I ask.
- Do not invent my experience or any results. Source or stated assumption for every rupee figure.
- Never use --final (locked test data) until I say so.
- Keep the repo private. No comma before and/or/but in paste-ready text. Short replies.

STATE (25 Nov 2026)
- Code done for P6 and P2 with dashboard, sign-in, outage matching, timed trial, meter check, predict and scoring service. 74 tests pass (./run.sh test). All scores so far are on made-up data and are not results.
- Both Stage 1 decks are FROZEN at git tag decks-frozen: TeamName_Stage1_P6.pptx and TeamName_Stage1_P2.pptx, built by build_stage1.py and build_stage1_p2.py. Change only for my details, DISCOM facts or an organiser rule change. Do not start another wording round.
- Red placeholders remain on slides 1 and 4. Experience room: about 11 words in P6 and 15 in P2. Word limits by slide: 60/80/100/90/100/100, stay under.
- P6 case: Rs 54 lakh (24-84) staff time, ROI 28%, IRR 45%, payback 26 months, break-even 78%.
- P2 case: Rs 63 lakh (-7 to 293) after outreach, four DISCOMs, 5% enrolled x 5% shift, ROI 26%, IRR 40%, payback 27 months, break-even 79%. TPCODL alone does not repay.
- Known weak: danger false alarms about 178 per 1,000 on made-up data, P2 depends on assumed shift, Odia safety question unchecked by a fluent reader, TPCODL HT count jump (2,234 to 11,720) unchecked.

TOOLS
- Project venv ~/venvs/oeh. Decks: python-pptx build scripts need the official template in official/. Validate with the pptx skill's scripts/office/validate.py --original official/Stage1-template.pptx and view in real PowerPoint. If the old scratch venv is gone make a new one with python-pptx, pymupdf and pillow.

DATES: 27 Nov data published. 15 Dec 23:59 IST Stage 1 closes. 18 Dec jury feedback. 3 Jan 23:59 IST Stage 2 closes. 4-5 Jan demos.

MY STATUS
- Registered (P2 + P6, signed NDA)? yes/no:
- Application reference:
- Team name:
- Full name, city:
- Experience (2-3 short lines):
- Mention InsideLabel? yes/no:
- Odia level (read/write/speak):
- Any TPCODL or 1912 contact? Answers to docs/DISCOM_QUESTIONS.md:
- Tokens revoked? yes/no:

NEXT
1. If my details are above: fill slides 1 and 4 in both decks, rename to <TeamName>_Stage1_P6 and _P2 (no spaces, under 5 MB), make PDFs, validate and show me before I upload.
2. From 27 Nov: I paste only file and column names from the data dictionary, never rows. Map them in dbt and the loaders, test on made-up data in the same shape, then give me exact commands to run myself.
3. After the Stage 2 guide or jury feedback arrives: compare it with what we built and list gaps.
If my details are blank, ask for them once and stop.
