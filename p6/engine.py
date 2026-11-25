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
from p6.text import RULES, STOP, clean, script
import os

INPUTS = ["complaint_text", "channel", "section", "urban_rural", "consumer_category"]  # known at arrival
DANGER_SUBS = {"fallen_wire", "sparking", "transformer_fire", "electric_shock"}  # TODO: set from the real category list
DANGER_RECALL = .97      # aim on training folds; floor 0.95, target 0.99
STRONG_PRECISION = .6    # share of "strong" alerts that should be real, on training folds
AUTO_FLOOR = .95         # accuracy that automated cases must keep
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
                         LogisticRegression(C=4, max_iter=400, class_weight="balanced"))


def danger_keyword(s):
    return next((w.strip() for w in RULES[0][1] if w in s), "")


def fit(tr):
    """Thresholds come from cross-fitted predictions, never from rows the model has seen."""
    if tr.is_danger.sum() < 20: raise Refused("Too few danger examples to train safely.")
    t0 = time.time(); m, dm = model().fit(tr.text, tr.label_category), model().fit(tr.text, tr.is_danger)
    oof = cross_val_predict(model(), tr.text, tr.label_category, cv=4, method="predict_proba")
    oofd = cross_val_predict(model(), tr.text, tr.is_danger, cv=4, method="predict_proba")[:, 1]
    cat = m.classes_[oof.argmax(1)]; dt = recall_threshold(oofd, tr.is_danger, DANGER_RECALL)
    alarm = (oofd >= dt) | tr.text.map(danger_keyword).ne("").values
    rc = tr.random_check.sum() >= MIN_CHECKED  # only randomly picked rows: hard cases alone would mislead the threshold
    use = (tr.random_check.values if rc else np.ones(len(tr), bool)) & ~alarm
    at = safe_automation(oof.max(1)[use], (cat == tr.label_category.values)[use], AUTO_FLOOR)
    st = next((float(t) for t in np.unique(oofd[oofd >= dt]) if tr.is_danger.values[oofd >= t].mean() >= STRONG_PRECISION), 1.0)
    x = tr.assign(c=cat); top = lambda s: s.value_counts().index[0]
    return dict(m=m, dm=dm, danger_t=dt, strong_t=st, auto_t=at, auto_from="hand-checked random rows" if rc else "utility labels",
                both=x.groupby(["c", "section"]).final_office.agg(top).to_dict(), sec=x.groupby("section").final_office.agg(top).to_dict(),
                alert=x[x.is_danger].groupby("section").final_office.agg(top).to_dict(), alert_any=top(x[x.is_danger].final_office),
                offices=sorted(x.final_office.unique()), categories=list(m.classes_), n=len(tr), seconds=round(time.time() - t0, 1))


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
    for t, c, s, p, q in zip(d.text, cat, d.section, conf, pd_):
        kw = danger_keyword(t); alarm = bool(kw) or q >= e["danger_t"]
        lane = "danger" if alarm else "auto" if e["auto_t"] is not None and p >= e["auto_t"] else "unsure"
        why = words(e["m"], t, c)
        dw = f"matched safety word '{kw}'" if kw else ("model saw: " + ", ".join(words(e["dm"], t, True)) if alarm else "")
        rows.append((c, float(p), float(q), lane, e["alert"].get(s, e["alert_any"]) if alarm else "", ("strong" if kw or q >= e["strong_t"] else "possible") if alarm else "", e["both"].get((c, s), e["sec"].get(s, "")), ", ".join(why) or "no clear words", dw))
    return pd.DataFrame(rows, columns=["category", "confidence", "danger_score", "lane", "alert_office", "alert_level", "office", "why", "danger_why"], index=d.index)


def path(): return data_dir() / "models" / "p6_engine.joblib"
def save(e): path().parent.mkdir(exist_ok=True); joblib.dump(e, path())
def read(): return joblib.load(path()) if path().exists() else None
