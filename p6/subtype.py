"""P6 sub-types (11) and the safe-automation threshold, on the organisers' data.
Two routes compared: (a) the type model, then a sub-type model inside the type; (b) one sub-type model, type read from it.
Offsets and the automation threshold are set on December; January only reports."""
import numpy as np
from sklearn.metrics import f1_score, recall_score
from common.metrics import safe_automation
from common.safe import group_score, report, safe_main
from p6.intake import add_subtype, features, fit, load, office, tune_offsets

AUTO_FLOOR = .95


def offs_predict(m, d, b): P = m.predict_proba(d[features(d)]); L = np.log(P + 1e-9) + b; return m.classes_[L.argmax(1)], P


@safe_main
def main():
    d = add_subtype(load()); tr = d[d.part == "train"]; va = d[d.part == "val"]
    tune, hold = va[va.ts < "2026-01-01"], va[va.ts >= "2026-01-01"]
    parent = tr.groupby("complaint_sub_type").complaint_type.agg(lambda s: s.mode()[0]).to_dict()
    ys, yt = hold.complaint_sub_type.to_numpy(object), hold.complaint_type.to_numpy(object)

    # (b) one sub-type model
    ms = fit(tr, target="complaint_sub_type")
    bs = tune_offsets(ms.predict_proba(tune[features(tune)]), tune.complaint_sub_type.to_numpy(object), ms.classes_, rounds=2)
    ps, Ps = offs_predict(ms, hold, bs); pt_b = np.array([parent[x] for x in ps], object)

    # (a) type model, then the most likely sub-type inside the predicted type from the sub-type model's probabilities
    mt = fit(tr); bt = tune_offsets(mt.predict_proba(tune[features(tune)]), tune.complaint_type.to_numpy(object), mt.classes_)
    pt_a, Pt = offs_predict(mt, hold, bt)
    L = np.log(Ps + 1e-9) + bs; kids = np.array([parent[c] for c in ms.classes_], object)
    ps_a = np.array([ms.classes_[np.where(kids == t, l, -np.inf).argmax()] for t, l in zip(pt_a, L)], object)

    report(f"P6 SUB-TYPES, scored on Jan 2026 (n={len(hold)})", {})
    for nm, pt, pss in (("(a) type model, then sub-type", pt_a, ps_a), ("(b) sub-type model, type from it", pt_b, ps)):
        report(nm, {"type macro-F1 (scored)": f"{f1_score(yt, pt, average='macro'):.3f}",
                    "type average recall (guide's 'average accuracy')": f"{recall_score(yt, pt, average='macro'):.3f}",
                    "sub-type macro-F1": f"{f1_score(ys, pss, average='macro'):.3f}",
                    "sub-type average recall": f"{recall_score(ys, pss, average='macro'):.3f}",
                    "office macro-F1": f"{f1_score(office(yt), office(pt), average='macro'):.3f}"})
    report("per sub-type F1, route (a)", {s: f"{f:.3f}" for s, f in zip(ms.classes_, f1_score(ys, ps_a, labels=ms.classes_, average=None))})

    # Safe automation: confidence = type model's top probability. Emergency-looking cases are never automated.
    ct, cj = Pt.max(1), mt.predict_proba(tune[features(tune)])
    pj = mt.classes_[(np.log(cj + 1e-9) + bt).argmax(1)]; tt = tune.complaint_type.to_numpy(object)
    rows = {}
    for what, ok_t, ok_h in (("type right", pj == tt, pt_a == yt),
                             ("type and sub-type right", None, (pt_a == yt) & (ps_a == ys))):
        if ok_t is None:  # threshold for the stricter check also set on December
            psj = np.array([ms.classes_[np.where(kids == t, l, -np.inf).argmax()] for t, l in zip(pj, np.log(ms.predict_proba(tune[features(tune)]) + 1e-9) + bs)], object)
            ok_t = (pj == tt) & (psj == tune.complaint_sub_type.to_numpy(object))
        t = safe_automation(cj.max(1)[pj != "Emergency"], ok_t[pj != "Emergency"], AUTO_FLOOR)
        if t is None: rows[what] = "no threshold reaches 95% on December"; continue
        a = (ct >= t) & (pt_a != "Emergency")
        rows[what] = f"threshold {t:.3f}; Jan share automated {a.mean():.1%}; Jan accuracy on automated {group_score(ok_h[a].mean(), int(a.sum()))}"
    report(f"SAFE AUTOMATION (floor {AUTO_FLOOR:.0%}, threshold set on Dec)", rows)


if __name__ == "__main__": main()
