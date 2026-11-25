"""P6 baselines and first model. Default scores the validation month; --final opens the locked test months."""
import os, sys
import duckdb, numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import make_pipeline, make_union
from common.metrics import recall_threshold, safe_automation, wilson
from common.safe import Refused, db_path, group_score, raw, report, safe_main
from p6.text import clean, clusters, danger_word, pair_scores, rule, script

INPUTS = ["complaint_text", "channel", "section", "urban_rural", "consumer_category"]  # known at arrival
DANGER_SUBS = {"fallen_wire", "sparking", "transformer_fire", "electric_shock"}  # TODO: set from the real category list


def load():
    with duckdb.connect(db_path(), read_only=True) as c:
        d = c.sql("select c.*, t.label_category, t.label_sub_category, t.first_office, t.final_office, s.split "
                  "from p6_complaints c join p6_targets t using (complaint_id) join p6_split s using (complaint_id)").df()
    d["text"] = d.complaint_text.map(clean); d["script"] = d.text.map(script)
    d["is_danger"] = d.label_sub_category.isin(DANGER_SUBS)
    if os.path.exists(raw("p6_handcheck")):  # optional: complaint_id, category, danger, checked by you; training rows only
        h = pd.read_parquet(raw("p6_handcheck")).set_index("complaint_id"); k = d.complaint_id.isin(h.index) & (d.split == "train")
        d.loc[k, "label_category"] = d.complaint_id[k].map(h.category); d.loc[k, "is_danger"] = d.complaint_id[k].map(h.danger).astype(bool)
    return d


def model():
    return make_pipeline(make_union(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, max_features=120000, sublinear_tf=True),
                                    TfidfVectorizer(token_pattern=r"\S+", ngram_range=(1, 2), min_df=2, max_features=60000, sublinear_tf=True)),
                         LogisticRegression(C=4, max_iter=400, class_weight="balanced"))


def macro_recall(y, p):
    y, p = np.asarray(y), np.asarray(p)
    return float(np.mean([(p[y == c] == c).mean() for c in np.unique(y)]))


def route_table(tr, cat):
    t = tr.assign(c=np.asarray(cat)); top = lambda s: s.value_counts().index[0]
    return t.groupby(["c", "section"]).final_office.agg(top).to_dict(), t.groupby("section").final_office.agg(top).to_dict()


def route(tabs, cat, sec):
    return [tabs[0].get((c, s), tabs[1].get(s, "")) for c, s in zip(cat, sec)]


def fit(tr):
    """Cross-fitted danger probabilities pick the threshold, so it is not tuned on rows the model saw."""
    m = model().fit(tr.text, tr.label_category)
    dm = model().fit(tr.text, tr.is_danger)
    oof = cross_val_predict(model(), tr.text, tr.is_danger, cv=4, method="predict_proba")[:, 1]
    return m, dm, recall_threshold(oof, tr.is_danger, .97)


@safe_main
def main():
    final = "--final" in sys.argv
    d = load(); tr, va = d[d.split == "train"], d[d.split == "valid"]
    ev = d[d.split == "test"] if final else va
    if len(ev) == 0 or tr.is_danger.sum() < 20: raise Refused("Too few rows or danger examples to train safely.")
    m, dm, thr = fit(tr)
    truth = pd.read_parquet(raw("p6_truth")).set_index("complaint_id") if os.path.exists(raw("p6_truth")) else None
    if truth is not None:
        x = truth.loc[ev.complaint_id]; y, yd = x.true_category.values, x.true_danger.values; kind = "against made-up truth"
    else:
        y, yd = ev.label_category.values, ev.is_danger.values; kind = "against the utility's noisy labels"
    base = np.array([rule(s)[0] for s in ev.text]); pred = m.predict(ev.text); conf = m.predict_proba(ev.text).max(1)
    report(f"CATEGORY, {'FINAL TEST' if final else 'validation'}, n={len(ev)}, {kind}", {
        "category-average accuracy: keyword rules": f"{macro_recall(y, base):.3f}", "category-average accuracy: TF-IDF": f"{macro_recall(y, pred):.3f}"})
    report("By script (accuracy: rules | TF-IDF)", {s: group_score((base[k] == y[k]).mean(), k.sum()) + " | " + group_score((pred[k] == y[k]).mean(), k.sum())
           for s in sorted(ev.script.unique()) for k in [(ev.script == s).values]})
    w = ev.text.map(danger_word).values; pr = dm.predict_proba(ev.text)[:, 1]
    rows = {}
    for nm, f in {"keyword rules": w, "model only": pr >= thr, "model OR keywords": w | (pr >= thr)}.items():
        h, n, fp = int((f & yd).sum()), int(yd.sum()), int((f & ~yd).sum()); lo, hi = wilson(h, n)
        rows[nm] = "hidden (n<10 danger cases)" if n < 10 else f"recall {h/max(n,1):.3f} [{lo:.2f}-{hi:.2f}] (n={n}); false alarms {1000*fp/len(ev):.0f} per 1,000"
    report("DANGER (floor 0.95, target 0.99)", rows)
    vc = m.predict_proba(va.text).max(1); vok = m.predict(va.text) == va.label_category.values
    t = safe_automation(vc, vok); alarm = w | (pr >= thr)
    ok = np.zeros(len(ev), bool) if t is None else (conf >= t) & ~alarm
    report("SAFE AUTOMATION (threshold from validation labels; danger never automated)" + ("" if final else " optimistic: same month"), {
        "threshold": "none reaches 95%" if t is None else f"{t:.3f}", "share automated": f"{ok.mean():.3f}",
        "accuracy on automated": group_score((pred[ok] == y[ok]).mean() if ok.any() else 0, int(ok.sum()))})
    tabs = route_table(tr, cross_val_predict(model(), tr.text, tr.label_category, cv=4))
    report("ROUTING to final office", {"today's first office": f"{(ev.first_office == ev.final_office).mean():.3f}",
        "our routing": f"{(np.array(route(tabs, pred, ev.section)) == ev.final_office.values).mean():.3f}"})
    if truth is not None:
        g = ev.assign(is_outage=pred == "interruption"); p, r = pair_scores(clusters(g).loc[ev.complaint_id], x.true_fault)
        report("REPEATS (pairs)", {"precision": f"{p:.3f}", "recall": f"{r:.3f}"})
if __name__ == "__main__": main()
