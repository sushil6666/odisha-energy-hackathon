"""One costed action per group, for consumers already on time-of-day rates. Others are listed but never counted."""
import pandas as pd
from common import assumptions as A

TEXT = {"Evening": "Move cooling, heating or process load to before 6 pm", "Daytime": "Keep load in solar hours; move evening tail before 6 pm",
        "Early": "Move pumping into 8 am to 4 pm", "Night": "Move late load after midnight or into 8 am to 4 pm", "Steady": "Move one batch load into 8 am to 4 pm"}


def break_even(days=365):
    """kWh per evening a consumer needs before outreach pays, expected case."""
    s, net, reach = A.SHIFT["expected"]; return reach / (days * s * net)


def build(m, days=365, small=10):
    """m: one row per meter with segment, tod_applicable, peak_kwh_day. Same meters only; nothing is scaled up."""
    hrs = A.PEAK_HOURS[1] - A.PEAK_HOURS[0]; out = []
    for seg, g in m.groupby("segment"):
        if len(g) < small: continue
        el = g[g.tod_applicable.fillna(False).astype(bool)]; r = dict(segment=seg, action=TEXT.get(seg.split()[0], "Review with officer"), meters=len(g), eligible=len(el) if len(el) >= small or len(el) == 0 else None)
        ok = len(el) >= small
        for nm, (share, net, reach) in A.SHIFT.items():
            kwh = el.peak_kwh_day.sum() * share * days if ok else None
            r[f"kw_{nm}"] = kwh / days / hrs if ok else None; r[f"mwh_{nm}"] = kwh / 1000 if ok else None
            r[f"rupees_{nm}"] = kwh * net - reach * len(el) if ok else None
        r["status"] = "costed" if ok and r["rupees_expected"] > 0 else "costed, not worth it yet" if ok else "not counted: too few on time-of-day rates" if len(el) else "not counted: needs a new tariff"
        out.append(r)
    if not out: return pd.DataFrame()
    return pd.DataFrame(out).sort_values("rupees_expected", ascending=False, na_position="last", ignore_index=True)
