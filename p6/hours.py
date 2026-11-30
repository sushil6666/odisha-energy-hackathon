"""P6 resolution hours on the organisers' data. Metric: MAE in hours.
Many long complaints (meters, voltage, bills) are closed in bulk on a few days, so their hours are hard to predict from intake.
Method: for each complaint, take the type model's probabilities, undo the class weights used in training, and choose the
hour value with the lowest expected absolute error across the types' recent hour distributions ("mixture median").
Recent months only, because closure habits change: Sep-Dec for the January check, Oct-Jan for the test file."""
import numpy as np
from common.safe import report, safe_main
from p6.intake import features, fit, load

GRID = np.concatenate([[0], np.geomspace(.1, 20000, 400)])


def loss_table(d, classes):
    """Expected absolute error of each grid value, per type."""
    out = []
    for k in classes:
        h = d.hours[d.complaint_type == k].to_numpy()
        q = np.quantile(h, np.linspace(0, 1, 401)) if len(h) else np.array([np.median(d.hours)])
        out.append(np.abs(q[None, :] - GRID[:, None]).mean(1))
    return np.vstack(out)


def unweight(P, tr, classes, power=.5):
    n = tr.complaint_type.value_counts().reindex(classes).to_numpy(float); w = (n.max() / n) ** power
    Q = P / w; return Q / Q.sum(1, keepdims=True)


def mixture_hours(P, E): return GRID[(P @ E).argmin(1)]


@safe_main
def main():
    d = load(); d = d[(d.part != "test") & d.hours.notna() & (d.hours >= 0)]
    tr, ho = d[d.part == "train"], d[(d.part == "val") & (d.ts >= "2026-01-01")]
    recent = d[(d.ts >= "2025-09-01") & (d.ts < "2026-01-01")]
    m = fit(tr); P = m.predict_proba(ho[features(ho)]); y = ho.hours.to_numpy(); E = loss_table(recent, m.classes_)
    mae = lambda p: f"{np.abs(y - p).mean():.1f} h"
    onehot = lambda t: (np.asarray(t, object)[:, None] == m.classes_[None, :]).astype(float)
    out = {"one number for all (recent median)": mae(np.full(len(y), recent.hours.median())),
           "median of predicted type (recent)": mae(mixture_hours(onehot(m.classes_[P.argmax(1)]), E)),
           "mixture median, raw probabilities": mae(mixture_hours(P, E)),
           "mixture median, weights undone": mae(p := mixture_hours(unweight(P, tr, m.classes_), E)),
           "median of TRUE type (not possible live)": mae(mixture_hours(onehot(ho.complaint_type), E))}
    report(f"RESOLUTION HOURS, Jan 2026 (n={len(y)}), MAE lower is better; median actual {np.median(y):.1f} h", out)
    report("error by true type (mixture median, weights undone)", {t: f"{np.abs(y[k] - p[k]).mean():.1f} h (n={k.sum()})"
           for t in sorted(ho.complaint_type.unique()) for k in [(ho.complaint_type == t).to_numpy()]})


if __name__ == "__main__": main()
