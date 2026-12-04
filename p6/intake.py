"""P6 on the organisers' data: complaint type and office from intake fields only (no complaint text exists).
Office follows from type in the utility's own records, so we predict type and map it.
Default: train on train, tune class offsets on Dec, report on Jan (never seen by either step).
--submit: retrain on train+val, keep the offsets, write the Stage 2 file beside the data (never in the repo).
--ahead MIN: also count complaints up to MIN minutes after arrival (a desk that waits MIN minutes before routing)."""
import sys
import duckdb, numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import f1_score
from common.safe import Refused, data_dir, group_score, report, safe_main

OFFICE = {"Meter Management": "Meter Management Group", "Billing Matters": "Billing Group", "Meter Reading": "Billing Group"}
TYPES = ["No Power Supply-Individual", "No Power Supply-Area", "Supply Issues", "Meter Management", "Billing Matters", "Emergency", "Meter Reading"]
OFFICES = ["Section Office", "Meter Management Group", "Billing Group"]
CATS = ["source", "circle_name", "division_name", "sub_division_name", "section_name", "segment_rural_urban", "category"]
TEAM = "5DH9-J64H"   # application ref, used as TeamID in file names (organisers have not defined TeamID; assumption)


def office(t): return np.array([OFFICE.get(x, "Section Office") for x in t], object)


def windows(ahead):
    """Counts of complaints near this one in time. Past windows are what a live desk knows at arrival."""
    w = []
    for lvl, by in (("sec", "section_name"), ("sub", "sub_division_name"), ("div", "division_name")):
        for m in (15, 60, 180, 1440):
            w.append(f"count(*) over (partition by {by} order by ts range between interval {m} minutes preceding and current row) - 1 as {lvl}_p{m}")
        if ahead:
            w.append(f"count(*) over (partition by {by} order by ts range between current row and interval {ahead} minutes following) - 1 as {lvl}_n{ahead}")
    for m in (60, 1440):
        w.append(f"count(*) over (partition by section_name, source order by ts range between interval {m} minutes preceding and current row) - 1 as secsrc_p{m}")
    w.append("count(*) over (partition by section_name order by ts range between interval 30 days preceding and current row) / 720.0 as sec_rate30")
    w.append("epoch(ts - lag(ts) over (partition by section_name order by ts)) / 60.0 as sec_gap_min")
    w.append("count(*) over (order by ts range between interval 60 minutes preceding and current row) as all_p60")
    return ",\n".join(w)


def load(ahead=0):
    """Features are cached beside the data (never in the repo); delete the tmp file to rebuild."""
    cache = data_dir() / "tmp" / f"p6_intake_features_a{ahead}.parquet"
    if cache.exists():
        d = pd.read_parquet(cache)
        for col in CATS: d[col] = d[col].astype("category")
        return d
    d = _build(ahead); cache.parent.mkdir(exist_ok=True); d.to_parquet(cache, index=False); return d


def _build(ahead):
    root = data_dir() / "s6" / "statement_6"
    if not root.exists(): raise Refused("Problem 6 data not found under the data folder (s6/statement_6).")
    c = duckdb.connect()
    parts = [f"select *, '{s}' as part from '{root}/{s}/complaints.parquet'" for s in ("train", "val", "test")]
    c.sql("create table a as select *, cast(complaint_date as date) + cast(complaint_time as time) as ts from (" + " union all by name ".join(parts) + ")")
    d = c.sql(f"""select complaint_id, part, ts, complaint_type, cast(completion_by_date as date) + cast(completion_time as time) as done_at,
        {', '.join(CATS)}, hour(ts) + minute(ts)/60.0 as hod, isodow(ts) as dow, day(ts) as dom,
        {windows(ahead)} from a order by ts, complaint_id""").df()
    for k in ("sec", "sub", "div"):
        d[f"{k}_burst"] = d[f"{k}_p60"] / (d["sec_rate30"] + .05) if k == "sec" else d[f"{k}_p60"]
    for col in CATS: d[col] = d[col].astype("category")
    d["hours"] = (d.done_at - d.ts).dt.total_seconds() / 3600
    return d


def features(d): return [c for c in d.columns if c not in ("complaint_id", "part", "ts", "complaint_type", "complaint_sub_type", "done_at", "hours", "month")]


def add_subtype(d):
    """Sub-type is a target, read by id from the raw files (kept out of the feature cache)."""
    root = data_dir() / "s6" / "statement_6"
    s = duckdb.sql(f"select complaint_id, complaint_sub_type from read_parquet(['{root}/train/complaints.parquet', '{root}/val/complaints.parquet'])").df()
    return d.merge(s, on="complaint_id", how="left")


def fit(tr, power=.5, target="complaint_type"):
    """Class weights soften the 52% majority without letting 621 Meter Reading rows dominate."""
    y = tr[target]; n = y.value_counts(); w = y.map((n.max() / n) ** power).to_numpy(float)
    m = HistGradientBoostingClassifier(max_iter=400, learning_rate=.08, max_leaf_nodes=63, min_samples_leaf=40,
                                       categorical_features="from_dtype", early_stopping=True, validation_fraction=.1, random_state=7)
    return m.fit(tr[features(tr)], y, sample_weight=w)


def tune_offsets(P, y, classes, rounds=3):
    """Per-class log offsets that raise macro-F1 on a tuning month. Coordinate search, small grid."""
    L = np.log(P + 1e-9); b = np.zeros(len(classes)); best = f1_score(y, classes[(L + b).argmax(1)], average="macro")
    for _ in range(rounds):
        for j in range(len(classes)):
            for s in np.linspace(-3, 3, 25):
                bb = b.copy(); bb[j] = s; f = f1_score(y, classes[(L + bb).argmax(1)], average="macro")
                if f > best + 1e-5: best, b = f, bb
    return b


def predict(m, d, b): return m.classes_[(np.log(m.predict_proba(d[features(d)]) + 1e-9) + b).argmax(1)]


def baseline(tr, ev):
    top = tr.groupby("source", observed=True).complaint_type.agg(lambda s: s.value_counts().index[0])
    return ev.source.astype(str).map(top.astype(str).to_dict()).fillna(tr.complaint_type.mode()[0]).to_numpy(object)


def scores(y, p):
    em = y == "Emergency"
    return {"type macro-F1": f"{f1_score(y, p, average='macro'):.3f}",
            "office macro-F1": f"{f1_score(office(y), office(p), average='macro'):.3f}",
            "office accuracy": f"{(office(y) == office(p)).mean():.3f}",
            "Emergency recall": group_score((p[em] == 'Emergency').mean(), int(em.sum()))}


def hours_table(tr):
    """Median hours to resolve by type and sub-division: a plain, explainable estimate."""
    t = tr[tr.hours.between(0, 24 * 60)]
    return t.groupby(["complaint_type", "sub_division_name"], observed=True).hours.median(), t.groupby("complaint_type").hours.median()


def est_hours(tab, typ, sub):
    a, b = tab
    return np.array([a.get((t, s), b.get(t, float(b.median()))) for t, s in zip(typ, sub.astype(str))], float)


@safe_main
def main():
    ahead = int(sys.argv[sys.argv.index("--ahead") + 1]) if "--ahead" in sys.argv else 0
    d = load(ahead); tr = d[d.part == "train"]; va = d[d.part == "val"]
    tune, hold = va[va.ts < "2026-01-01"], va[va.ts >= "2026-01-01"]
    m = fit(tr); b = tune_offsets(m.predict_proba(tune[features(tune)]), tune.complaint_type.to_numpy(object), m.classes_)
    y = hold.complaint_type.to_numpy(object); p = predict(m, hold, b); p0 = m.classes_[m.predict_proba(hold[features(hold)]).argmax(1)]
    report(f"P6 INTAKE MODEL, scored on Jan 2026 (n={len(hold)}), {'past only' if not ahead else f'waits {ahead} min'}", {})
    report("simple rule: top type per channel", scores(y, baseline(tr, hold)))
    report("model, no offsets", scores(y, p0))
    report("model, offsets tuned on Dec", scores(y, p))
    report("per-type F1", {t: f"{f:.3f}" for t, f in zip(TYPES, f1_score(y, p, labels=TYPES, average=None))})
    tab = hours_table(tr); h = est_hours(tab, p, hold.sub_division_name); ok = hold.hours.notna().to_numpy()
    report("resolution hours (median by predicted type and sub-division)", {"MAE hours": f"{np.abs(h[ok] - hold.hours.to_numpy()[ok]).mean():.2f}"})
    if "--submit" in sys.argv:
        tv = d[d.part != "test"]; te = d[d.part == "test"]; mf = fit(tv); pt = predict(mf, te, b)
        out = pd.DataFrame({"complaint_id": te.complaint_id.values, "pred_complaint_type": pt, "pred_office": office(pt),
                            "pred_resolution_hours": est_hours(hours_table(tv), pt, te.sub_division_name).round(2)})
        if out.complaint_id.duplicated().any() or len(out) != 122466 or out.isna().any().any(): raise Refused("Submission check failed.")
        f = data_dir() / "predictions" / f"{TEAM}_S6_predictions.csv"; f.parent.mkdir(exist_ok=True); out.to_csv(f, index=False)
        report("SUBMISSION FILE", {"rows": len(out), "saved": str(f.relative_to(data_dir())),
                                   "type shares": ", ".join(f"{t.split('-')[-1][:10]} {v:.1%}" for t, v in out.pred_complaint_type.value_counts(normalize=True).items())})


if __name__ == "__main__": main()
