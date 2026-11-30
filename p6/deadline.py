"""P6 deadline-breach flags and resolution hours, on the organisers' data.
Allowed time comes from the utility's response-time rules (reference/response_time_rules), matched to sub-types below.
The match is OUR ASSUMPTION, written down so the jury can check it. Threshold set on December; January only reports."""
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.metrics import average_precision_score
from common.metrics import recall_threshold
from common.safe import report, safe_main
from p6.intake import add_subtype, est_hours, features as _features, hours_table, load


def features(d): return [c for c in _features(d) if c not in ("allowed", "breach")]

DAY = 24.0
# sub-type -> (rule heading, hours allowed in towns, hours allowed in rural areas)
RULES = {
    "No Power Supply-Individual": ("Normal fuse-off", 6, 24),
    "No Power Supply-Area": ("Line breakdown", 12, 24),           # major breakdown and transformer failure allow more; we take the stricter line rule
    "Low Voltage": ("Voltage beyond limit, no network work", 15 * DAY, 15 * DAY),
    "High Voltage": ("Voltage beyond limit, no network work", 15 * DAY, 15 * DAY),
    "Voltage Fluctuation": ("Voltage beyond limit, no network work", 15 * DAY, 15 * DAY),
    "Meter Faulty": ("Meter replacement, 30 working days", 42 * DAY, 42 * DAY),   # 30 working days taken as 42 calendar days
    "Meter Burnt": ("Meter replacement, 30 working days", 42 * DAY, 42 * DAY),
    "Bill Revision": ("Bill complaint", 30 * DAY, 30 * DAY),
    "Arrears wrong": ("Bill complaint", 30 * DAY, 30 * DAY),
    "Wrong Reading": ("Bill complaint", 30 * DAY, 30 * DAY),
    # Emergency has no rule in the table: handled by the alert lane, not here.
}
TARGETS = (.6, .7, .8, .9)


def allowed(sub, seg):
    return np.array([RULES[s][1 if g == "URBAN" else 2] if s in RULES else np.nan for s, g in zip(sub, seg.astype(str))], float)


def clf():
    return HistGradientBoostingClassifier(max_iter=300, learning_rate=.08, max_leaf_nodes=63, min_samples_leaf=40,
                                          categorical_features="from_dtype", early_stopping=False, random_state=7)


@safe_main
def main():
    d = add_subtype(load()); d = d[d.part != "test"].copy()
    d["allowed"] = allowed(d.complaint_sub_type, d.segment_rural_urban)
    d = d[d.allowed.notna() & d.hours.notna() & (d.hours >= 0)]
    d["breach"] = d.hours > d.allowed
    tr = d[d.part == "train"]; va = d[d.part == "val"]; tune, hold = va[va.ts < "2026-01-01"], va[va.ts >= "2026-01-01"]

    report("BREACH RATE BY SUB-TYPE (train, rules as matched above)",
           {f"{s} ({RULES[s][0]})": f"{g.breach.mean():.1%} of {len(g):,}" for s, g in tr.groupby("complaint_sub_type") if s in RULES})
    m = clf().fit(tr[features(tr)], tr.breach); st, sh = m.predict_proba(tune[features(tune)])[:, 1], m.predict_proba(hold[features(hold)])[:, 1]
    yt, yh = tune.breach.to_numpy(), hold.breach.to_numpy()
    rate = tr.groupby("complaint_type").breach.mean()  # simple rule: history of the TRUE type (an upper bound for a type-based rule)
    rows = {"breaches in Jan": f"{yh.mean():.1%} of {len(hold):,}", "model average precision": f"{average_precision_score(yh, sh):.3f}",
            "rule average precision (true type's past rate, optimistic)": f"{average_precision_score(yh, hold.complaint_type.map(rate).to_numpy(float)):.3f}"}
    for r in TARGETS:
        t = recall_threshold(st, yt, r); f = sh >= t
        rows[f"aim {r:.0%} caught (set on Dec)"] = f"Jan caught {(f & yh).sum()/yh.sum():.2f}; flagged {f.mean():.1%}; false flags {(f & ~yh).sum()/max(f.sum(),1):.1%} of flags"
    report(f"DEADLINE-BREACH FLAGS at intake, scored on Jan 2026", rows)

    # Resolution hours, scored on every Jan complaint with a completion time (Emergency included)
    a = add_subtype(load()); a = a[(a.part != "test") & a.hours.notna() & (a.hours >= 0)]
    atr, ah = a[a.part == "train"], a[(a.part == "val") & (a.ts >= "2026-01-01")]
    med = est_hours(hours_table(atr), ah.complaint_type.to_numpy(object), ah.sub_division_name)  # uses TRUE type: upper bound for the table method
    reg = HistGradientBoostingRegressor(loss="absolute_error", max_iter=300, learning_rate=.08, max_leaf_nodes=63, min_samples_leaf=40,
                                        categorical_features="from_dtype", random_state=7).fit(atr[features(atr)], atr.hours)
    y = ah.hours.to_numpy()
    report("RESOLUTION HOURS, Jan 2026 (MAE, lower is better)", {
        "one number for all (train median)": f"{np.abs(y - atr.hours.median()).mean():.1f} h",
        "median by TRUE type and sub-division (optimistic)": f"{np.abs(y - med).mean():.1f} h",
        "model on intake details": f"{np.abs(y - reg.predict(ah[features(ah)])).mean():.1f} h",
        "median actual hours in Jan": f"{np.median(y):.1f} h"})


if __name__ == "__main__": main()
