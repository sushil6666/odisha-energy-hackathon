"""P6 baselines and trained engine. Default scores the validation month; --final opens the locked test months."""
import os, sys
import numpy as np, pandas as pd
from common.metrics import wilson
from common.safe import Refused, group_score, raw, report, safe_main
from p6.engine import INPUTS, fit, load, score, training_rows
from p6 import outage
from p6.text import danger_near, danger_word, pair_scores, rule


def macro_recall(y, p):
    y, p = np.asarray(y), np.asarray(p)
    return float(np.mean([(p[y == c] == c).mean() for c in np.unique(y)]))


@safe_main
def main():
    final = "--final" in sys.argv
    d = load(); tr = training_rows(d); ev = d[d.split == ("test" if final else "valid")]
    if len(ev) == 0: raise Refused("No rows to score.")
    e = fit(tr); s = score(e, ev)
    truth = pd.read_parquet(raw("p6_truth")).set_index("complaint_id") if os.path.exists(raw("p6_truth")) else None
    if truth is not None:
        x = truth.loc[ev.complaint_id]; y, yd = x.true_category.values, x.true_danger.values; kind = "against made-up truth"
    else:
        y, yd = ev.label_category.values, ev.is_danger.values; kind = "against the utility's noisy labels"
    base = np.array([rule(s)[0] for s in ev.text]); pred = s.category.values
    report(f"CATEGORY, {'FINAL TEST' if final else 'validation'}, n={len(ev)}, {kind}", {
        "category-average accuracy: keyword rules": f"{macro_recall(y, base):.3f}", "category-average accuracy: TF-IDF": f"{macro_recall(y, pred):.3f}"})
    report("By language (accuracy: rules | TF-IDF)", {z: group_score((base[k] == y[k]).mean(), k.sum()) + " | " + group_score((pred[k] == y[k]).mean(), k.sum())
           for z in sorted(ev.script.unique()) for k in [(ev.script == z).values]})
    report("By channel (accuracy: rules | TF-IDF)", {z: group_score((base[k] == y[k]).mean(), k.sum()) + " | " + group_score((pred[k] == y[k]).mean(), k.sum())
           for z in sorted(ev.channel.unique()) for k in [(ev.channel == z).values]})
    w = ev.text.map(danger_word).values; pr, thr = s.danger_score.values, e["danger_t"]
    rows = {}
    for nm, f in {"keyword rules": w, "keyword rules, one letter wrong allowed": w | ev.text.map(danger_near).ne("").values, "model only": pr >= thr, "all alerts (model OR keywords)": (s.lane == "danger").values, "strong alerts only": (s.alert_level == "strong").values}.items():
        h, n, fp = int((f & yd).sum()), int(yd.sum()), int((f & ~yd).sum()); lo, hi = wilson(h, n)
        rows[nm] = "hidden (n<10 danger cases)" if n < 10 else f"recall {h/max(n,1):.3f} [{lo:.2f}-{hi:.2f}] (n={n}); false alarms {1000*fp/len(ev):.0f} per 1,000"
    report("DANGER (floor 0.95, target 0.99)", rows)
    ok = (s.lane == "auto").values
    k = [(f"alert when score is above {q:.0%} of all", pr >= np.quantile(pr, q)) for q in (.95, .9, .85, .8)]
    if yd.sum() >= 10: report("DANGER TRADE-OFF (model score only; not used to choose the threshold)", {nm: f"recall {(f & yd).sum()/yd.sum():.2f}; false alarms {1000*(f & ~yd).sum()/len(ev):.0f} per 1,000" for nm, f in k})
    report(f"SAFE AUTOMATION (threshold from {e['auto_from']} in training; danger never automated)", {
        "threshold": "none reaches 95%" if e["auto_t"] is None else f"{e['auto_t']:.3f}", "share automated": f"{ok.mean():.3f}",
        "accuracy on automated": group_score((pred[ok] == y[ok]).mean() if ok.any() else 0, int(ok.sum()))})
    fo = x.true_office.values if truth is not None else ev.final_office.values
    report("ROUTING to final office", {"today's first office": f"{(ev.first_office == fo).mean():.3f}", "our routing, every case": f"{(s.office == fo).mean():.3f}",
        "our routing when automated, today's office otherwise": f"{np.where(ok, s.office.values == fo, ev.first_office.values == fo).mean():.3f}",
        "our routing on automated": group_score((s.office.values[ok] == fo[ok]).mean() if ok.any() else 0, int(ok.sum()))})
    if truth is not None:
        for nm, lg in (("two-hour rule only", None), ("with outage log", outage.log())):
            cl, m = outage.group(ev, s, lg); rows = {}
            for what, c in (("merged into one ticket", cl), ("merged or linked", outage.linked(ev, cl, m))):
                p, r = pair_scores(c.loc[ev.complaint_id], x.true_fault); rows[what] = f"precision {p:.3f}; recall {r:.3f}"
            report(f"REPEATS (pairs), {nm}", rows)
if __name__ == "__main__": main()
