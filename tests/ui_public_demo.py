"""End-to-end check of the PUBLIC demo app (made-up data only) in a real headless browser.
Opens every tab, uses both filters and the Rules assistant, takes a screenshot at each step and writes a report
(report.html and report.md) listing every check with pass or fail. Never point it at the local real-data app.
Run:  ~/venvs/uitest/bin/python tests/ui_public_demo.py [--url URL] [--out FOLDER]
Needs: pip install playwright==1.55.0 && python -m playwright install chromium. Not part of pytest (needs the network)."""
import argparse, html, re, sys, time
from datetime import datetime
from pathlib import Path
from playwright.sync_api import sync_playwright

URL = "https://odisha-energy-hackathon-gridsathi.streamlit.app/"
REAL_NAMES = ["BHUBANESWAR", "Khurda", "NIMAPARA", "BCDD", "CODL"]   # real divisions and meter-id prefix: must never appear
TABS = ["Peak driver", "Consumer groups", "Through the year", "Meters to check", "Actions", "Rules", "How we checked"]


class Run:
    def __init__(self, page, out):
        self.p, self.out, self.rows, self.n = page, out, [], 0

    def settle(self, extra=1500):
        """Wait until Streamlit has finished re-running the script."""
        self.p.wait_for_timeout(500)
        try: self.p.locator("[data-testid='stStatusWidget']").wait_for(state="hidden", timeout=180000)
        except Exception: pass
        self.p.wait_for_timeout(extra)

    def shot(self, name):
        self.n += 1; f = f"{self.n:02d}_{name}.png"; self.p.screenshot(path=str(self.out / f), full_page=True); return f

    def check(self, step, what, ok, detail="", shot=None):
        self.rows.append((step, what, bool(ok), detail, shot)); print(("PASS " if ok else "FAIL ") + f"[{step}] {what}" + (f" - {detail}" if detail else ""))

    def no_error(self, step, shot):
        n = self.p.locator("[data-testid='stException']").count()
        self.check(step, "no error box on the page", n == 0, f"{n} error boxes" if n else "", shot)

    def text(self): return self.p.locator("body").inner_text()

    def tab(self, name):
        self.p.get_by_role("tab", name=name).click(); self.settle()

    def open_list(self, label):
        box = self.p.get_by_role("combobox", name=label).first
        box.locator("xpath=following-sibling::button").click(); self.p.wait_for_timeout(500)

    def select(self, label, option):
        self.open_list(label); self.p.get_by_role("option", name=option, exact=True).first.click(); self.settle()

    def options(self, label):
        self.open_list(label); opts = self.p.get_by_role("option").all_inner_texts()
        self.p.keyboard.press("Escape"); self.p.wait_for_timeout(300); return opts

    def meters_caption(self):
        m = re.search(r"([\d,]+) smart meters with 15-minute readings", self.text()); return int(m.group(1).replace(",", "")) if m else None


def main():
    a = argparse.ArgumentParser(); a.add_argument("--url", default=URL)
    a.add_argument("--out", default=str(Path.home() / "gridsathi_ui_check")); args = a.parse_args()
    if "streamlit.app" not in args.url: sys.exit("Only the public demo (streamlit.app) may be tested with screenshots.")
    out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
    for f in out.glob("*.png"): f.unlink()
    t0 = time.time()
    with sync_playwright() as pw:
        b = pw.chromium.launch(); page = b.new_page(viewport={"width": 1400, "height": 2600}); r = Run(page, out)
        page.goto(args.url, wait_until="domcontentloaded", timeout=180000)          # sets Streamlit Cloud's cookie
        page.goto(args.url.rstrip("/") + "/~/+/", wait_until="domcontentloaded", timeout=180000)   # the app itself, full page
        page.get_by_role("heading", name="Who uses power when").wait_for(timeout=300000); r.settle(3000)

        # 1. First screen: the jury's question
        s = r.shot("peak_driver"); body = r.text()
        r.check("Open", "app opens without login", True, f"{time.time() - t0:.0f} s to first screen", s)
        r.check("Open", "made-up data banner shown", "Demo on made-up data" in body, shot=s)
        r.check("Open", "all 7 tabs present", all(page.get_by_role("tab", name=t).count() for t in TABS), ", ".join(TABS), s)
        r.check("Peak driver", "headline names the peak-window driver", "Peak driver, OERC 18:00-24:00" in body, shot=s)
        mtxt = page.locator("[data-testid='stMetricValue']").all_inner_texts()
        r.check("Peak driver", "three headline numbers filled", len(mtxt) == 3 and all(x.strip() for x in mtxt), " | ".join(mtxt), s)
        r.check("Peak driver", "charts drawn", page.locator(".js-plotly-plot").count() >= 2, f"{page.locator('.js-plotly-plot').count()} charts", s)
        r.no_error("Peak driver", s)

        # 2. Privacy: only made-up names
        divs = r.options("Division")
        r.check("Privacy", "divisions are the made-up ones", set(divs) >= {"Division North", "Division South", "Division East"}, ", ".join(divs), s)
        leaked = [n for n in REAL_NAMES if n.lower() in body.lower()]
        r.check("Privacy", "no real division name or real meter-id prefix in page text", not leaked, ", ".join(leaked), s)

        # 3. Filters
        total = r.meters_caption()
        r.select("Division", "Division North"); s = r.shot("filter_division_north"); n = r.meters_caption()
        r.check("Filters", "division filter narrows the meters", n is not None and total is not None and 0 < n < total, f"{total} -> {n} meters", s)
        r.no_error("Filters", s)
        r.select("Division", "All divisions"); tariffs = [t for t in r.options("Tariff") if t != "All tariffs"]
        r.select("Tariff", tariffs[0]); s = r.shot(f"filter_tariff_{tariffs[0].lower()}"); n2 = r.meters_caption()
        r.check("Filters", f"tariff filter works ({tariffs[0]})", n2 is not None and 0 < n2 < total or "Fewer than 10 meters" in r.text(), f"{total} -> {n2} meters", s)
        r.no_error("Filters", s); r.select("Tariff", "All tariffs")

        # 4. Every other tab
        expect = {"Consumer groups": "The same groups on all", "Through the year": "Each month's single highest hour",
                  "Meters to check": "Show meters flagged for", "Actions": "Rule behind the time-of-day actions", "How we checked": "Consumer groups"}
        for t, phrase in expect.items():
            r.tab(t); s = r.shot(t.lower().replace(" ", "_"))
            r.check(t, f"tab shows '{phrase}'", phrase in r.text(), shot=s); r.no_error(t, s)
        r.tab("Meters to check"); s = r.shot("meters_table")
        r.check("Meters to check", "meter table shown (IDs drawn on canvas: check SYN… in the screenshot)",
                page.locator("[data-testid='stDataFrame']").count() >= 1, shot=s)

        # 5. Rules assistant
        r.tab("Rules"); r.select("Example questions", "Time limit to restore a normal fuse-off in a rural area")
        try: page.get_by_text("Guaranteed standards 2022-23, page 1").first.wait_for(timeout=240000); found = True
        except Exception: found = False
        r.settle(); s = r.shot("rules_example")
        r.check("Rules", "example question answered with the right document and page", found, "Guaranteed standards 2022-23, page 1", s)
        r.check("Rules", "answer links to the official PDF page", page.locator("a[href*='Guaranteed_Standards22_23.pdf#page=1']").count() >= 1, shot=s)
        r.no_error("Rules", s)
        r.select("Example questions", "(type your own below)")
        box = page.locator("[data-testid='stTextInput'] input").first; box.fill("Who is eligible for the ToD tariff?"); box.press("Enter"); r.settle(3000)
        s = r.shot("rules_typed_question"); body = r.text()
        r.check("Rules", "typed question answered from the FY 2026-27 order", "OERC tariff order FY 2026-27" in body, shot=s)
        r.no_error("Rules", s)
        b.close()

    passed = sum(x[2] for x in r.rows); stamp = datetime.now().strftime("%Y-%m-%d %H:%M")
    md = [f"# Public demo check {stamp}", f"{args.url}", f"**{passed} of {len(r.rows)} checks passed** in {time.time() - t0:.0f} s", "",
          "| Step | Check | Result | Detail | Screenshot |", "|---|---|---|---|---|"]
    md += [f"| {st} | {w} | {'PASS' if ok else 'FAIL'} | {d} | {sh or ''} |" for st, w, ok, d, sh in r.rows]
    (out / "report.md").write_text("\n".join(md), encoding="utf-8")
    rows = "".join(f"<tr><td>{html.escape(st)}</td><td>{html.escape(w)}</td><td style='color:{'#0a7d2c' if ok else '#c0262d'};font-weight:600'>"
                   f"{'PASS' if ok else 'FAIL'}</td><td>{html.escape(d)}</td><td>{sh or ''}</td></tr>" for st, w, ok, d, sh in r.rows)
    shots = "".join(f"<h3>{html.escape(f.stem)}</h3><img src='{f.name}' style='max-width:100%;border:1px solid #ccc'>" for f in sorted(out.glob('*.png')))
    (out / "report.html").write_text(f"<!doctype html><meta charset='utf-8'><title>Public demo check</title><body style='font-family:Segoe UI,Arial;margin:24px'>"
        f"<h1>Public demo check · {stamp}</h1><p>{html.escape(args.url)}</p><p><b>{passed} of {len(r.rows)} checks passed</b></p>"
        f"<table border=1 cellpadding=4 style='border-collapse:collapse'><tr><th>Step</th><th>Check</th><th>Result</th><th>Detail</th><th>Screenshot</th></tr>{rows}</table>"
        f"<h2>Screenshots</h2>{shots}</body>", encoding="utf-8")
    print(f"\n{passed} of {len(r.rows)} checks passed. Report: {out / 'report.html'}")
    sys.exit(0 if passed == len(r.rows) else 1)


if __name__ == "__main__": main()
