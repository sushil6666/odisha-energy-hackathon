# Odisha Energy Innovation Hackathon 2027: Problems 6 and 2

Consumer Grievance Intelligence System (6) and Smart Meter Data Analytics (2). Solo entry.

**Code only. No challenge data here.** Never commit the data, extracts, samples, trained models, error output or notebook output. Keep the data outside this folder. `.gitignore` blocks every file that is not named in it.

- `GridSathi_Stage1_P6.pptx`, `GridSathi_Stage1_P2.pptx`: Stage 1 deck drafts
- `build_stage1.py`, `build_stage1_p2.py`: rebuild the P6 and P2 decks from the official template, which is kept locally in `official/` (needs `python-pptx`): `python build_stage1.py out.pptx`

AI tools: Claude Code was used to draft the decks and write the code. No challenge data was given to it.

Deadlines (IST): Stage 1, 15 Dec 2026 23:59. Stage 2, 3 Jan 2027 23:59.

Read [docs/TECHNICAL_NOTE.md](docs/TECHNICAL_NOTE.md) for the method, limits and result tables.

## Run it

```bash
python3 -m venv ~/venvs/oeh && ~/venvs/oeh/bin/pip install -r requirements.txt
./run.sh all          # made-up data, dbt, both baselines, tests
./run.sh desk         # train the engine and build the officer queue; --learn adds officer decisions
./run.sh label        # check 500 training labels by hand; answers stay in the data folder
./run.sh predict NAME # score an unseen file from the data folder; IDs and answers only
./run.sh service      # scoring service on this computer, for complaint software
./run.sh replay       # time to the right office, run time, cost per 1,000
./run.sh volume 20    # P2 speed test on copied made-up readings
./run.sh dashboard    # opens on this computer only
```

Made-up data goes to `~/odisha-energy-synthetic`. Scores on it are **not results**; they only show the code works.

Real data: put Parquet files in `~/odisha-energy-data/raw/` and run `OEH_DATA=~/odisha-energy-data ./run.sh dbt` in an ordinary terminal. AI sessions are refused. Full logs stay in the data folder. `--final` opens the locked test months or feeder: use it once.

| Folder | What |
|---|---|
| `dbt/` | cleaning, time split, leakage tests (DuckDB) |
| `p6/` | keyword baseline, TF-IDF model, danger recall, safe automation, routing, repeats |
| `p2/` | tariff baseline, load-shape groups, peak drivers, billing-only classifier |
| `common/`, `tests/` | safety guards, metrics, tests |
| `dashboard/` | Streamlit, read-only, summaries only |

Third-party licences (from package metadata): dbt-core, dbt-duckdb, pyarrow, streamlit: Apache-2.0. duckdb, plotly, pytest: MIT. pandas, scikit-learn: BSD-3-Clause. numpy: BSD-3-Clause and others.

Officer screen: danger queue, unsure queue, auto-routed spot checks, reasons, override and an append-only log (kept in the data folder). Danger alerts go out at once and a person confirms each; unsure cases wait for a person. No alert leaves the computer in this prototype. `p6_handcheck.parquet` (complaint_id, category, danger) holds your hand-checked labels; it must be a random sample; with 200 or more random rows, checked labels set the automation threshold.

Every assumed rate is in `common/assumptions.py`. The replay assumes an officer only accepts our office, so a wrong one waits the full recorded time.

## Sign-in, outage log and timed trial

- `./run.sh user NAME officer|supervisor` adds an account (type the password in your own terminal). Real data will not open without one.
- The scoring service needs the header `X-Key`, taken from `service.key` in the data folder.
- Optional file `raw/p6_outage_log.parquet`: outage_id, section, start_at, end_at (blank if still open).
- Timed trial tab: measures decision time with and without suggestions. After 20 counted tickets each, `./run.sh replay` adds a "measured" case.
- `docs/DISCOM_QUESTIONS.md`: what to ask a DISCOM person and which assumption each answer replaces.
- `./run.sh meters` lists possible faulty meters and data gaps (rules in `p2/oddities.py`).
