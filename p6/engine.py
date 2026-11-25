"""Trains, scores and explains complaints. Danger alerts go out at once; a person still confirms every danger and unsure case."""
import time
import duckdb, joblib, numpy as np, pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict
from sklearn.pipeline import make_pipeline, make_union
from common.metrics import recall_threshold, safe_automation
from common.safe import Refused, data_dir, db_path, raw
from p6 import feedback, labels
from p6.text import RULES, STOP, clean, danger_near, script
import os

INPUTS = ["complaint_text", "channel", "section", "urban_rural", "consumer_category"]  # known at arrival
DANGER_SUBS = {"fallen_wire", "sparking", "transformer_fire", "electric_shock"}  # TODO: set from the real category list
DANGER_RECALL = .97      # aim on training folds; floor 0.95, target 0.99
STRONG_PRECISION = .6    # share of "strong" alerts that should be real, on training folds
AUTO_FLOOR = .95         # accuracy that automated cases must keep
CHECKED_WEIGHT, DOUBTFUL_WEIGHT, DOUBTFUL_P = 3.0, .2, .1   # hand-checked rows count more; labels the model finds very unlikely count less
MIN_CHECKED = 200        # hand-checked rows needed to set the automation threshold from clean labels


def load():
    with duckdb.connect(db_path(), read_only=True) as c:
        d = c.sql("select c.*, t.label_category, t.label_sub_category, t.first_office, t.final_office, s.split "
                  "from p6_complaints c join p6_targets t using (complaint_id) join p6_split s using (complaint_id)").df()
    d["text"] = d.complaint_text.map(clean); d["script"] = d.text.map(script)
    d["is_danger"] = d.label_sub_category.isin(DANGER_SUBS); d["checked"] = False; d["random_check"] = False
    if os.path.exists(raw("p6_handcheck")):  # complaint_id, category, danger: checked by you; training rows only
        _fix(d, pd.read_parquet(raw("p6_handcheck")).set_index("complaint_id"), d.split == "train", True)
    u = labels.usable()
    for pick, rnd in ((u[u.picked == "random"], True), (u[u.picked != "random"], False)):
        if len(pick): _fix(d, pick, d.split == "train", rnd)
    return d


def _fix(d, h, mask, random):
    k = d.complaint_id.isin(h.index) & mask; ids = d.complaint_id[k]
    d.loc[k, "label_category"] = ids.map(h.category); d.loc[k, "is_danger"] = ids.map(h.danger).astype(bool); d.loc[k, "checked"] = True; d.loc[k, "random_check"] = random
    if "office" in h: d.loc[k, "final_office"] = ids.map(h.office)


def training_rows(d, with_feedback=False):
    """Feedback may use validation-period rows, only for the live screen. Locked test rows are never used."""
    if not with_feedback: return d[d.split == "train"]
    h = feedback.latest(); d = d.copy(); _fix(d, h, d.split.eq("valid"), False)
    return d[d.split.eq("train") | (d.split.eq("valid") & d.complaint_id.isin(h.index))]


def model():
    return make_pipeline(make_union(TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, max_features=120000, sublinear_tf=True),
                                    TfidfVectorizer(token_pattern=r"\S+", ngram_range=(1, 2), min_df=2, max_features=60000, sublinear_tf=True)),
                         LogisticRegression(C=1, max_iter=400, class_weight="balanced"))


def danger_keyword(s):
    return next((w.strip() for w in RULES[0][1] if w in s), "")


def weights(p_label, checked):
    return np.where(checked, CHECKED_WEIGHT, np.where(p_label < DOUBTFUL_P, DOUBTFUL_WEIGHT, 1.0))


def route_table(P, tr, offices, k=2.0):
    """Share of cases ending in each office, for each category in each section. Thin cells lean on the whole section, then on everything."""
    Y = (tr.final_office.to_numpy(object)[:, None] == np.array(offices, object)[None, :]).astype(float); allp = (Y.sum(0) + 1) / (len(Y) + len(offices)); R = {"": np.repeat(allp[None], P.shape[1], 0)}
    for s in tr.section.unique():
        i = (tr.section == s).values; sp = (Y[i].sum(0) + k * allp) / (i.sum() + k); t = P[i].T @ Y[i]
        R[s] = (t + k * sp) / (P[i].sum(0)[:, None] + k)
    return R


def route(R, p, section):
    return p @ R.get(section, R[""])


def fit(tr):
    """Thresholds come from cross-fitted predictions, never from rows the model has seen."""
    if tr.is_danger.sum() < 20: raise Refused("Too few danger examples to train safely.")
    t0 = time.time(); W = "logisticregression__sample_weight"
    first = cross_val_predict(model(), tr.text, tr.label_category, cv=4, method="predict_proba")
    w = weights(first[np.arange(len(tr)), np.searchsorted(np.unique(tr.label_category), tr.label_category)], tr.checked.values)
    # Danger labels are never down-weighted: a doubtful danger label may be the one real case.
    m, dm = model().fit(tr.text, tr.label_category, **{W: w}), model().fit(tr.text, tr.is_danger)
    oof = cross_val_predict(model(), tr.text, tr.label_category, cv=4, method="predict_proba", params={W: w})
    oofd = cross_val_predict(model(), tr.text, tr.is_danger, cv=4, method="predict_proba")[:, 1]
    cat = m.classes_[oof.argmax(1)]; dt = recall_threshold(oofd, tr.is_danger, DANGER_RECALL)
    alarm = (oofd >= dt) | tr.text.map(lambda s: danger_keyword(s) or danger_near(s)).ne("").values
    rc = tr.random_check.sum() >= MIN_CHECKED  # only randomly picked rows: hard cases alone would mislead the threshold
    use = (tr.random_check.values if rc else np.ones(len(tr), bool)) & ~alarm
    at = safe_automation(oof.max(1)[use], (cat == tr.label_category.values)[use], AUTO_FLOOR)
    st = next((float(t) for t in np.unique(oofd[oofd >= dt]) if tr.is_danger.values[oofd >= t].mean() >= STRONG_PRECISION), 1.0)
    offices = sorted(tr.final_office.unique()); R = route_table(oof, tr, offices); oo = np.vstack([route(R, p, s) for p, s in zip(oof, tr.section)])
    ot = safe_automation(oo.max(1)[~alarm], (np.array(offices, object)[oo.argmax(1)] == tr.final_office.to_numpy(object))[~alarm], AUTO_FLOOR)
    x = tr.assign(c=cat); top = lambda s: s.value_counts().index[0]
    return dict(m=m, dm=dm, danger_t=dt, strong_t=st, auto_t=at, auto_from="hand-checked random rows" if rc else "utility labels",
                route=R, office_t=ot, doubtful=int((w < 1).sum()),
                alert=x[x.is_danger].groupby("section").final_office.agg(top).to_dict(), alert_any=top(x[x.is_danger].final_office),
                offices=offices, categories=list(m.classes_), n=len(tr), seconds=round(time.time() - t0, 1))


def words(pipe, text, cls, k=3):
    """Whole words that pushed the model to this answer: an exact share of its score, not a guess."""
    v = pipe[0].transform([text]).tocsr(); co = pipe[1].coef_; i = list(pipe.classes_).index(cls)
    w = co[0] * (1 if i else -1) if len(co) == 1 else co[i] - co.mean(0)
    nm = pipe[0].get_feature_names_out(); got = {}
    for j, x in zip(v.indices, v.data):
        n = nm[j].split("__", 1)
        if n[0].endswith("-2"): got[n[1]] = got.get(n[1], 0) + x * w[j]   # word features
        else:                                                           # character pieces count to the word holding them
            for tok in {t for t in text.split() if n[1].strip() and n[1].strip() in t}: got[tok] = got.get(tok, 0) + x * w[j] / 10
    out = []
    for n, s in sorted(((a, b) for a, b in got.items() if len(a) > 2 and not set(a.split()) <= STOP), key=lambda z: -z[1]):
        if s > 0 and not any(n in o or o in n for o in out): out.append(n)
        if len(out) == k: break
    return out


def score(e, d):
    P = e["m"].predict_proba(d.text); pd_ = e["dm"].predict_proba(d.text)[:, 1]; cat = e["m"].classes_[P.argmax(1)]; conf = P.max(1); rows = []
    cls = list(e["m"].classes_); po = P[:, cls.index("interruption")] if "interruption" in cls else np.zeros(len(d))
    for t, c, s, p, q, row, pw in zip(d.text, cat, d.section, conf, pd_, P, po):
        kw = danger_keyword(t); near = "" if kw else danger_near(t); alarm = bool(kw or near) or q >= e["danger_t"]
        r = route(e["route"], row, s); oc = float(r.max()); off = e["offices"][int(r.argmax())]
        sure = e["auto_t"] is not None and p >= e["auto_t"] and e["office_t"] is not None and oc >= e["office_t"]   # both category and office must be sure
        lane = "danger" if alarm else "auto" if sure else "unsure"
        why = words(e["m"], t, c)
        dw = f"matched safety word '{kw}'" if kw else f"looks like safety word '{near}'" if near else ("model saw: " + ", ".join(words(e["dm"], t, True)) if alarm else "")
        rows.append((c, float(p), float(q), lane, e["alert"].get(s, e["alert_any"]) if alarm else "", ("strong" if kw or q >= e["strong_t"] else "possible") if alarm else "", off, oc, float(pw), ", ".join(why) or "no clear words", dw))
    return pd.DataFrame(rows, columns=["category", "confidence", "danger_score", "lane", "alert_office", "alert_level", "office", "office_confidence", "p_outage", "why", "danger_why"], index=d.index)


def path(): return data_dir() / "models" / "p6_engine.joblib"
def save(e): path().parent.mkdir(exist_ok=True); joblib.dump(e, path())
def read(): return joblib.load(path()) if path().exists() else None
