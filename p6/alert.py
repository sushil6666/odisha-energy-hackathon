"""Emergency alert lane on the organisers' data. A separate yes/no model, because Emergency is 0.2% of complaints
and the type model trades it away for macro-F1. The threshold is chosen on December; January only reports.
An alert goes to the section officer at once; a person confirms it. It never closes a complaint by itself."""
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import average_precision_score, f1_score
from common.metrics import recall_threshold, wilson
from common.safe import report, safe_main
from p6.intake import features, fit, load, predict, tune_offsets

TARGETS = (.5, .7, .8, .9, .95)


def fit_alert(tr, pos_weight=30.0):
    y = (tr.complaint_type == "Emergency").to_numpy()
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=.05, max_leaf_nodes=31, min_samples_leaf=20, l2_regularization=1.0,
                                       categorical_features="from_dtype", early_stopping=False, random_state=7)
    return m.fit(tr[features(tr)], y, sample_weight=np.where(y, pos_weight, 1.0))


def score(m, d): return m.predict_proba(d[features(d)])[:, 1]


def table(s_tune, y_tune, s_hold, y_hold, p_type, y_type):
    rows = {}
    for r in TARGETS:
        t = recall_threshold(s_tune, y_tune, r); a = s_hold >= t; h, n = int((a & y_hold).sum()), int(y_hold.sum()); lo, hi = wilson(h, n)
        q = np.where(a, "Emergency", p_type)
        rows[f"aim {r:.0%} (set on Dec)"] = (f"Jan recall {h/n:.2f} [{lo:.2f}-{hi:.2f}]; alerts {1000*a.mean():.1f} per 1,000"
                                             f" ({a.sum()/31:.0f}/day); precision {h/max(a.sum(),1):.3f}; file macro-F1 if used {f1_score(y_type, q, average='macro'):.3f}")
    return rows


@safe_main
def main():
    d = load(); tr = d[d.part == "train"]; va = d[d.part == "val"]
    tune, hold = va[va.ts < "2026-01-01"], va[va.ts >= "2026-01-01"]
    yt, yh = (tune.complaint_type == "Emergency").to_numpy(), (hold.complaint_type == "Emergency").to_numpy()
    m = fit(tr); b = tune_offsets(m.predict_proba(tune[features(tune)]), tune.complaint_type.to_numpy(object), m.classes_)
    p = predict(m, hold, b); y = hold.complaint_type.to_numpy(object)
    report("EMERGENCY, base rates", {"train": f"{(tr.complaint_type == 'Emergency').sum()} of {len(tr)}", "Dec (tune)": f"{yt.sum()} of {len(tune)}", "Jan (report)": f"{yh.sum()} of {len(hold)}"})
    for w in (10.0, 30.0, 100.0):
        a = fit_alert(tr, w); st, sh = score(a, tune), score(a, hold)
        report(f"ALERT MODEL, positive weight {w:.0f}: average precision Jan {average_precision_score(yh, sh):.3f} (random {yh.mean():.3f})", table(st, yt, sh, yh, p, y))
    top = (pd.crosstab(tr.source, tr.complaint_type == "Emergency", normalize="index")[True] * 1000).sort_values(ascending=False).head(5)
    report("Emergency per 1,000 complaints, top channels (train)", {k: f"{v:.1f}" for k, v in top.items()})


if __name__ == "__main__": main()
