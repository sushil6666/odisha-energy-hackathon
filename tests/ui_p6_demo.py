"""End-to-end check of the P6 complaint desk on MADE-UP complaints, in a real headless browser, with a screenshot per step.
  --local          starts the desk itself on this computer with the synthetic folder (never the real data) and tests it
  --url URL        tests a public deployment (streamlit.app only)
Writes report.html and report.md with every check. Not part of pytest. Needs playwright (see tests/ui_public_demo.py)."""
import argparse, html, os, socket, subprocess, sys, time
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright
sys.path.insert(0, str(Path(__file__).resolve().parent)); sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ui_public_demo import Run
from common.safe import SYNTH

REPO = Path(__file__).resolve().parents[1]


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def start_local():
    env = {k: v for k, v in os.environ.items() if k not in ("OEH_DATA", "OEH_AI_OK")}; env["OEH_DATA"] = str(SYNTH)   # made-up data only
    env["PYTHONPATH"] = str(REPO); port = free_port()
    py = Path.home() / "venvs" / "oeh" / "bin" / "streamlit"
    proc = subprocess.Popen([str(py), "run", "p6_app.py", "--server.port", str(port), "--server.headless", "true"], cwd=REPO / "dashboard", env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return proc, f"http://127.0.0.1:{port}/"


def main():
    a = argparse.ArgumentParser(); g = a.add_mutually_exclusive_group(required=True)
    g.add_argument("--local", action="store_true"); g.add_argument("--url"); a.add_argument("--out", default=str(Path.home() / "gridsathi_ui_check_p6"))
    args = a.parse_args()
    if args.url and "streamlit.app" not in args.url: sys.exit("Only a public demo (streamlit.app) or --local made-up data may be tested.")
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.png"): f.unlink()
    proc, url = start_local() if args.local else (None, args.url)
    t0 = time.time()
    try:
        with sync_playwright() as pw:
            b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1400, "height": 2200}); r = Run(page, out)
            for _ in range(60):
                try: page.goto(url, wait_until="domcontentloaded", timeout=60000); break
                except Exception: time.sleep(2)
            if "streamlit.app" in url: page.goto(url.rstrip("/") + "/~/+/", wait_until="domcontentloaded", timeout=180000)
            page.get_by_role("heading", name="Complaint desk").wait_for(timeout=400000); r.settle(3000)

            s = r.shot("replay_day"); body = r.text()
            r.check("Open", "desk opens", True, f"{time.time() - t0:.0f} s", s)
            r.check("Open", "made-up complaints banner shown", "Demo on made-up complaints" in body, shot=s)
            vals = page.locator("[data-testid='stMetricValue']").all_inner_texts()
            r.check("Open", "five headline numbers filled", len(vals) >= 5 and all(v.strip() for v in vals[:5]), " | ".join(vals[:5]), s)
            r.check("Open", "7 tabs present", all(page.get_by_role("tab", name=t).count() for t in
                    ["Emergency watch list", "Needs an officer", "Filed automatically", "Outage bursts", "Decisions log", "How good is it", "Rules"]), shot=s)
            r.no_error("Open", s)
            divs = r.options("Division")
            r.check("Privacy", "divisions are made-up names", all(d == "All" or d.startswith("Division ") for d in divs), ", ".join(divs), s)

            # select the first complaint on the watch list and save a decision
            grid = page.locator("[data-testid='stDataFrame']").first; bb = grid.bounding_box()
            page.mouse.click(bb["x"] + 18, bb["y"] + 54); r.settle(2500)
            s = r.shot("complaint_card"); body = r.text()
            r.check("Card", "complaint card opens on row click", "Complaint SYN6" in body, shot=s)
            r.check("Card", "card shows prediction, reasons and the true answer (replay)", all(x in body for x in ("Why:", "Actual:")), shot=s)
            r.check("Privacy", "complaint ids are made-up (SYN6…)", "Complaint SYN6" in body, shot=s)
            btn = page.get_by_role("button", name="Save decision (confirm or override)")
            if btn.count(): btn.first.click(); r.settle(2000)
            s = r.shot("decision_saved")
            r.check("Card", "decision saved", "Saved:" in r.text(), shot=s); r.no_error("Card", s)

            for t, phrase in (("Needs an officer", "Not confident enough"), ("Filed automatically", "Filed without a person"),
                              ("Outage bursts", "Sections with 3 or more"), ("Decisions log", "Decisions saved"), ("How good is it", "Type macro-F1")):
                r.tab(t); s = r.shot(t.lower().replace(" ", "_"))
                r.check(t, f"lane shows '{phrase}'", phrase in r.text(), shot=s); r.no_error(t, s)

            r.tab("Rules"); r.select("Example questions", "Time limit to restore a normal fuse-off in a rural area"); r.settle(2000)
            page.get_by_text("Guaranteed standards 2022-23, page 1").first.wait_for(timeout=180000); s = r.shot("rules_answer")
            r.check("Rules", "time-limit question answered with the cited OERC page", "Guaranteed standards 2022-23, page 1" in r.text(), shot=s); r.no_error("Rules", s)

            n0 = vals[0]; r.select("Division", divs[1]); s = r.shot("division_filter")
            n1 = page.locator("[data-testid='stMetricValue']").first.inner_text()
            r.check("Filters", f"division filter changes the queue ({divs[1]})", n1 != n0, f"{n0} -> {n1} complaints", s); r.no_error("Filters", s)
            page.get_by_text("Live: February-March 2026").first.click(); r.settle(2500); s = r.shot("live_queue")
            r.check("Live", "live queue opens without true answers", "answers not known" in r.text(), shot=s); r.no_error("Live", s)
            b.close()
    finally:
        if proc: proc.terminate()
        if args.local:   # the test's own decision must not stay in the demo log
            log = SYNTH / "officer" / "decisions.csv"
            if log.exists(): log.unlink()

    passed = sum(x[2] for x in r.rows); stamp = datetime.now().strftime("%Y-%m-%d %H:%M"); where = "local made-up data" if args.local else url
    md = [f"# P6 desk check {stamp}", where, f"**{passed} of {len(r.rows)} checks passed**", "", "| Step | Check | Result | Detail | Screenshot |", "|---|---|---|---|---|"]
    md += [f"| {st} | {w} | {'PASS' if ok else 'FAIL'} | {d} | {sh or ''} |" for st, w, ok, d, sh in r.rows]
    (out / "report.md").write_text("\n".join(md), encoding="utf-8")
    rows = "".join(f"<tr><td>{html.escape(st)}</td><td>{html.escape(w)}</td><td style='color:{'#0a7d2c' if ok else '#c0262d'};font-weight:600'>"
                   f"{'PASS' if ok else 'FAIL'}</td><td>{html.escape(d)}</td><td>{sh or ''}</td></tr>" for st, w, ok, d, sh in r.rows)
    shots = "".join(f"<h3>{html.escape(f.stem)}</h3><img src='{f.name}' style='max-width:100%;border:1px solid #ccc'>" for f in sorted(out.glob('*.png')))
    (out / "report.html").write_text(f"<!doctype html><meta charset='utf-8'><title>P6 desk check</title><body style='font-family:Segoe UI,Arial;margin:24px'>"
        f"<h1>P6 desk check · {stamp}</h1><p>{html.escape(where)}</p><p><b>{passed} of {len(r.rows)} checks passed</b></p>"
        f"<table border=1 cellpadding=4 style='border-collapse:collapse'><tr><th>Step</th><th>Check</th><th>Result</th><th>Detail</th><th>Screenshot</th></tr>{rows}</table>"
        f"<h2>Screenshots</h2>{shots}</body>", encoding="utf-8")
    print(f"\n{passed} of {len(r.rows)} checks passed. Report: {out / 'report.html'}"); sys.exit(0 if passed == len(r.rows) else 1)


if __name__ == "__main__": main()
