"""One costed action per group, for consumers already on time-of-day rates. Only consumers worth contacting are contacted. Others are never counted."""
import numpy as np, pandas as pd
from common import assumptions as A

TEXT = {"Evening": "Move cooling, heating or process load to before 6 pm", "Daytime": "Keep load in solar hours; move evening tail before 6 pm",
        "Early": "Move pumping into 8 am to 4 pm", "Night": "Move late load after midnight or into 8 am to 4 pm", "Steady": "Move one batch load into 8 am to 4 pm"}
ALL = "All groups together"


def break_even(days=365):
    """kWh per evening a consumer needs before outreach pays, expected case."""
    s, net, reach = A.SHIFT["expected"]; return reach / (days * s * net)


def _row(seg, action, g, days, small):
    hrs = A.PEAK_HOURS[1] - A.PEAK_HOURS[0]; el = g[g.tod_applicable.fillna(False).astype(bool)]
    pick = el.pick_kwh_day if "pick_kwh_day" in el else el.peak_kwh_day
    t = el[(pick >= break_even(days)).values]; ok = len(t) >= small; show = lambda x: len(x) if len(x) >= small or len(x) == 0 else None
    r = dict(segment=seg, action=action, meters=len(g), eligible=show(el), contacted=show(t))
    for nm, (share, net, reach) in A.SHIFT.items():
        kwh = t.peak_kwh_day.sum() * share * days if ok else None
        r[f"kw_{nm}"] = kwh / days / hrs if ok else None; r[f"mwh_{nm}"] = kwh / 1000 if ok else None
        r[f"rupees_{nm}"] = kwh * net - reach * len(t) if ok else None
        r[f"all_{nm}"] = el.peak_kwh_day.sum() * share * days * net - reach * len(el) if len(el) >= small else None   # if everyone were contacted
    s, net, _ = A.SHIFT["expected"]; r["reach_limit"] = el.peak_kwh_day.mean() * s * net * days if len(el) >= small else None   # most that contacting one of them may cost in a year
    r["status"] = ("costed" if r["rupees_expected"] > 0 else "costed, not worth it yet") if ok else "not counted: needs a new tariff" if len(el) == 0 else "not counted: too few on time-of-day rates" if len(el) < small else "not counted: too few use enough to pay for contact"
    return r


def build(m, days=365, small=10):
    """m: one row per meter with segment, tod_applicable, peak_kwh_day, pick_kwh_day. Same meters only; nothing is scaled up."""
    out = [_row(seg, TEXT.get(seg.split()[0], "Review with officer"), g, days, small) for seg, g in m.groupby("segment") if len(g) >= small]
    if not out: return pd.DataFrame()
    d = pd.DataFrame(out).sort_values("rupees_expected", ascending=False, na_position="last", ignore_index=True)
    # The total is shown only if it cannot be subtracted to reveal one hidden small group.
    g = m[m.segment.isin(d.segment)]; e = g[g.tod_applicable.fillna(False).astype(bool)]; c = e[(e.pick_kwh_day if "pick_kwh_day" in e else e.peak_kwh_day) >= break_even(days)]
    def safe(x): n = x.segment.value_counts(); n = n[n < small]; return len(n) == 0 or (len(n) > 1 and n.sum() >= small)
    if len(d) > 1 and safe(e) and safe(c): d = pd.concat([d, pd.DataFrame([_row(ALL, "Contact only those above break-even", m[m.segment.isin(d.segment)], days, small)]).astype(object)], ignore_index=True)
    return d.assign(**{c: pd.to_numeric(d[c]) for c in d if c not in ("segment", "action", "status")})
