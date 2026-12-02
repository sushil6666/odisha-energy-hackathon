"""Writes the Stage 2 file for Problem 6 beside the data (never in the repo) and checks it against the Data Guide's rules.
Steps: class offsets tuned on December with a train-only model (as validated); final model retrained on train+val;
office from type; hours by the mixture median over Oct-Jan hours. Only counts and shares are printed."""
import math
import numpy as np, pandas as pd
from common.safe import Refused, data_dir, report, safe_main
from p6.hours import loss_table, mixture_hours, unweight
from p6.intake import OFFICES, TEAM, TYPES, features, fit, load, office, tune_offsets

COLS = ["complaint_id", "pred_complaint_type", "pred_office", "pred_resolution_hours"]


def check(f, test_ids):
    """The guide's rules: exact columns, one row per test key, labels spelt exactly, values present and finite."""
    s = pd.read_csv(f, dtype={"complaint_id": str}); bad = []
    if list(s.columns) != COLS: bad.append("columns")
    if len(s) != len(test_ids) or s.complaint_id.duplicated().any(): bad.append("row count or duplicate keys")
    if set(s.complaint_id) != set(test_ids): bad.append("keys differ from test")
    if not s.pred_complaint_type.isin(TYPES).all(): bad.append("unknown type label")
    if not s.pred_office.isin(OFFICES).all(): bad.append("unknown office label")
    if s.isna().any().any() or not np.isfinite(s.pred_resolution_hours).all() or (s.pred_resolution_hours < 0).any(): bad.append("empty, infinite or negative value")
    if (s.pred_office.to_numpy(object) != office(s.pred_complaint_type)).any(): bad.append("office not matching type")
    return bad, s


@safe_main
def main():
    d = load(); tr, va, te = d[d.part == "train"], d[d.part == "val"], d[d.part == "test"]
    tune = va[va.ts < "2026-01-01"]
    m0 = fit(tr); b = tune_offsets(m0.predict_proba(tune[features(tune)]), tune.complaint_type.to_numpy(object), m0.classes_)
    tv = d[d.part != "test"]; m = fit(tv)
    if list(m.classes_) != list(m0.classes_): raise Refused("Class order changed between models.")
    P = m.predict_proba(te[features(te)]); pt = m.classes_[(np.log(P + 1e-9) + b).argmax(1)]
    h = tv[tv.hours.notna() & (tv.hours >= 0)]; recent = h[h.ts >= "2025-10-01"]
    hrs = mixture_hours(unweight(P, tv, m.classes_), loss_table(recent, m.classes_))
    out = pd.DataFrame({"complaint_id": te.complaint_id.to_numpy(), "pred_complaint_type": pt, "pred_office": office(pt),
                        "pred_resolution_hours": np.round(hrs, 2)})
    f = data_dir() / "predictions" / f"{TEAM}_S6_predictions.csv"; f.parent.mkdir(exist_ok=True); out.to_csv(f, index=False)
    bad, s = check(f, te.complaint_id)
    if bad: raise Refused("File check failed: " + "; ".join(bad))
    share = lambda col: ", ".join(f"{k}: {v:.1%}" for k, v in s[col].value_counts(normalize=True).items())
    report("P6 SUBMISSION FILE", {"file": str(f.relative_to(data_dir())), "size": f"{f.stat().st_size/1e6:.1f} MB", "rows": f"{len(s):,} (test keys {len(te):,})",
                                  "checks": "all passed (columns, keys, labels, values, office matches type)",
                                  "predicted Emergency": f"{(s.pred_complaint_type == 'Emergency').sum():,}",
                                  "hours: median / mean": f"{s.pred_resolution_hours.median():.1f} / {s.pred_resolution_hours.mean():.1f}"})
    report("predicted type shares", {k: f"{v:.1%}" for k, v in s.pred_complaint_type.value_counts(normalize=True).items()})
    report("predicted office shares", {k: f"{v:.1%}" for k, v in s.pred_office.value_counts(normalize=True).items()})
    report("offsets kept from December tuning", {c: f"{x:+.2f}" for c, x in zip(m.classes_, b)})


if __name__ == "__main__": main()
