"""Builds the officer screen's queue from the organisers' P6 data (intake fields only; no complaint text exists).
Models learn on Apr-Nov 2025; every threshold is set on December 2025. Then two sets are scored:
  * January 2026 as a REPLAY: true answers are known, so the screen can show whether each prediction was right;
  * February-March 2026 as the LIVE queue (the hidden test months: no answers).
Saved beside the data (officer/queue.parquet); only counts and scores are printed."""
import numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from common.metrics import recall_threshold, safe_automation
from common.safe import data_dir, report, safe_main
from p6.alert import fit_alert, score as alert_score
from p6.deadline import RULES, allowed
from p6.hours import loss_table, mixture_hours, unweight
from p6.intake import add_subtype, features, fit, load, office, tune_offsets

AUTO_AIM = .96          # aim on December so January stays above 95% (it fell 0.4 points short when aiming at 95%)
WATCH_RECALL = .60      # emergency watch list: catch 60% of emergencies on December (about 30-40 alerts per 1,000)
BREACH_SHARE = .25      # breach flag: the riskiest 25% of complaints with a rule (cut-off set on December)
BURST = 3               # 3+ other complaints from the same section in the last hour = possible area outage


def breach_model(tr):
    t = tr.assign(allowed=allowed(tr.complaint_sub_type, tr.segment_rural_urban)); t = t[t.allowed.notna() & t.hours.notna() & (t.hours >= 0)]
    X = t[[c for c in features(t) if c not in ("allowed", "breach")]]
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=.08, max_leaf_nodes=63, min_samples_leaf=40,
                                       categorical_features="from_dtype", early_stopping=False, random_state=7)
    return m.fit(X, t.hours > t.allowed), list(X.columns)


def reasons(d, pt, tr):
    """Plain reasons from history: what this channel and this section usually bring, and any burst."""
    ch = tr.groupby("source", observed=True).complaint_type.value_counts(normalize=True)
    sec = tr.groupby("section_name", observed=True).complaint_type.value_counts(normalize=True)
    out = []
    for s, se, t, b in zip(d.source.astype(str), d.section_name.astype(str), pt, d.sec_p60.to_numpy()):
        r = [f"Via {s}: {ch.get((s, t), 0):.0%} of past complaints were {t}", f"In {se}: {sec.get((se, t), 0):.0%} were {t}"]
        if b >= BURST: r.append(f"{int(b)} other complaints from this section in the last hour: possible area outage")
        out.append(" · ".join(r))
    return out


@safe_main
def main():
    d = add_subtype(load()); tr = d[d.part == "train"]
    tune = d[(d.part == "val") & (d.ts < "2026-01-01")]; rep = d[(d.part == "val") & (d.ts >= "2026-01-01")]; live = d[d.part == "test"]

    # type, with per-type offsets tuned on December
    mt = fit(tr); Pj = mt.predict_proba(tune[features(tune)]); b = tune_offsets(Pj, tune.complaint_type.to_numpy(object), mt.classes_)
    # sub-type inside the predicted type
    ms = fit(tr, target="complaint_sub_type")
    parent = tr.groupby("complaint_sub_type").complaint_type.agg(lambda s: s.mode()[0]).to_dict(); kids = np.array([parent[c] for c in ms.classes_], object)
    # emergency watch list and breach flag
    me = fit_alert(tr); te_ = recall_threshold(alert_score(me, tune), (tune.complaint_type == "Emergency").to_numpy(), WATCH_RECALL)
    mb, bcols = breach_model(tr)
    tj = tune.assign(allowed=allowed(tune.complaint_sub_type, tune.segment_rural_urban)); tj = tj[tj.allowed.notna() & tj.hours.notna() & (tj.hours >= 0)]
    tb = float(np.quantile(mb.predict_proba(tj[bcols])[:, 1], 1 - BREACH_SHARE))
    # automation threshold on December (never for anything that looks like an emergency)
    pj = mt.classes_[(np.log(Pj + 1e-9) + b).argmax(1)]; ej = alert_score(me, tune) >= te_; okj = (pj != "Emergency") & ~ej
    ta = safe_automation(Pj.max(1)[okj], (pj == tune.complaint_type.to_numpy(object))[okj], AUTO_AIM)
    # hours: recent closure habits (Sep-Dec)
    h = d[(d.part != "test") & d.hours.notna() & (d.hours >= 0) & (d.ts >= "2025-09-01") & (d.ts < "2026-01-01")]
    E = loss_table(h, mt.classes_)

    out = []
    for name, s in (("replay", rep), ("live", live)):
        P = mt.predict_proba(s[features(s)]); pt = mt.classes_[(np.log(P + 1e-9) + b).argmax(1)]
        L = np.log(ms.predict_proba(s[features(s)]) + 1e-9); psub = np.array([ms.classes_[np.where(kids == t, l, -np.inf).argmax()] for t, l in zip(pt, L)], object)
        es = alert_score(me, s); ew = es >= te_; conf = P.max(1)
        auto = (conf >= ta) & (pt != "Emergency") & ~ew if ta is not None else np.zeros(len(s), bool)
        al = allowed(psub, s.segment_rural_urban); bp = mb.predict_proba(s[bcols])[:, 1]
        q = pd.DataFrame({"complaint_id": s.complaint_id.to_numpy(), "ts": s.ts.to_numpy(), "mode": name,
                          **{c: s[c].astype(str).to_numpy() for c in ("source", "circle_name", "division_name", "sub_division_name", "section_name", "segment_rural_urban", "category")},
                          "sec_p60": s.sec_p60.to_numpy(), "pred_type": pt, "confidence": conf.round(3), "pred_sub_type": psub, "pred_office": office(pt),
                          "emergency_score": es.round(4), "watch": ew, "auto": auto,
                          "expected_hours": mixture_hours(unweight(P, tr, mt.classes_), E).round(1), "allowed_hours": al,
                          "rule": [RULES[x][0] if x in RULES else "" for x in psub], "breach_prob": bp.round(3), "breach_flag": (bp >= tb) & ~np.isnan(al),
                          "reasons": reasons(s, pt, tr)})
        if name == "replay":
            q["true_type"] = s.complaint_type.to_numpy(object); q["true_sub_type"] = s.complaint_sub_type.to_numpy(object)
            q["true_office"] = office(q.true_type); q["true_hours"] = s.hours.to_numpy()
        out.append(q)
    Q = pd.concat(out, ignore_index=True); f = data_dir() / "officer"; f.mkdir(exist_ok=True); Q.to_parquet(f / "queue.parquet")
    pd.DataFrame({"setting": ["automation threshold", "emergency threshold", "breach threshold", "automation aim", "watch recall aim", "breach share"],
                  "value": [ta, te_, tb, AUTO_AIM, WATCH_RECALL, BREACH_SHARE]}).to_parquet(f / "settings.parquet")
    r = Q[Q["mode"] == "replay"]; a = r.auto.to_numpy()
    report("OFFICER QUEUE BUILT (thresholds set on December 2025)", {
        "replay January 2026": f"{len(r):,} complaints", "live February-March 2026": f"{(Q['mode'] == 'live').sum():,} complaints",
        "automation threshold": f"{ta:.3f}" if ta is not None else "none reaches the aim",
        "January filed automatically": f"{a.mean():.1%} at {(r.pred_type == r.true_type)[a].mean():.1%} accuracy",
        "January emergency watch list": f"{r.watch.mean() * 1000:.0f} per 1,000; catches {r.watch[r.true_type == 'Emergency'].mean():.0%} of {(r.true_type == 'Emergency').sum()} emergencies",
        "January breach flags": f"{r.breach_flag.mean():.0%} of complaints flagged"})
    ta_ = allowed(r.true_sub_type, r.segment_rural_urban); miss = (r.true_hours > ta_) & ~np.isnan(ta_); fl = r.breach_flag
    report("JANUARY DEADLINE FLAGS (true sub-type rules)", {"complaints that missed": f"{miss.mean():.0%}",
           "misses caught by a flag": f"{(fl & miss).sum() / max(miss.sum(), 1):.0%}", "flags that were real misses": f"{(fl & miss).sum() / max(fl.sum(), 1):.0%}"})


if __name__ == "__main__": main()
