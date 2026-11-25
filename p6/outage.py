"""Joins repeat complaints to logged outages (reference file: outage_id, section, start_at, end_at).
Danger alerts are never merged. An unclear complaint is only linked: it keeps its own ticket and any alert, with the outage shown beside it."""
import os
import pandas as pd
from common.safe import raw
from p6.text import clusters

EARLY = pd.Timedelta(minutes=15)   # the log often starts after the first call
LATE = pd.Timedelta(hours=24)      # an outage with no end yet is treated as open for a day

UNCLEAR = .5


def log():
    return pd.read_parquet(raw("p6_outage_log")) if os.path.exists(raw("p6_outage_log")) else None


def match(d, outages):
    """Outage id per complaint, or blank. Two open outages in one section: the one that started last."""
    out = pd.Series("", index=d.index); o = outages.sort_values("start_at")
    for sec, g in d.groupby("section"):
        x = o[o.section == sec]
        for r in x.itertuples():
            end = r.end_at if pd.notna(r.end_at) else r.start_at + LATE
            out[g.index[(g.created_at >= r.start_at - EARLY) & (g.created_at <= end)]] = str(r.outage_id)
    return out


def group(d, s, outages=None):
    """Cluster id per complaint_id. With a log, power-related complaints inside a logged outage share its id; others keep the two-hour rule."""
    safe = (s.lane != "danger").values; sure = (s.category == "interruption").values & safe
    cl = clusters(d.assign(is_outage=sure))
    if outages is None or not len(outages): return cl, pd.Series("", index=d.index)
    likely = safe & (sure | ((s.lane == "unsure") & (s.p_outage >= .25)).values)   # unclear text counts only during a logged outage
    poss = ((s.alert_level != "strong") & (s.confidence < UNCLEAR)).values   # too unclear to place: linked, never merged
    m = match(d[likely | poss], outages).reindex(d.index, fill_value="")
    hit = m[likely & (m != "")]; ids = d.complaint_id[hit.index]
    # A two-hour group with a logged call joins that outage whole, so calls just before the log starts are not split off.
    home = pd.Series(("O" + hit).values, index=cl.loc[ids].values, dtype=object)
    home = home.groupby(level=0).agg(lambda x: x.value_counts().index[0]) if len(home) else home
    new = cl.map(home).fillna(cl) if len(home) else cl.copy(); new.loc[ids] = ("O" + hit).values
    return new, m


def linked(d, cl, m):
    """Same groups plus linked alerts, for measuring only."""
    x = cl.copy(); k = (m != "").values; x.loc[d.complaint_id[k]] = ("O" + m[k]).values; return x
