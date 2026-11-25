"""Possible faulty meters and data gaps. Plain rules with limits fixed in advance; a person checks each one. Train months only, locked feeder left out."""
import os
import duckdb, pandas as pd
from common.safe import db_path, raw, report, safe_main

SHORT_GAP = 3   # hours
STOP_DAYS, STUCK_HOURS, OVER, OVER_HOURS, GAP_DAYS, MISSING, BILL_GAP, BILL_COVER = 7, 24, 1.5, 3, 5, .3, .25, .9
WHY = {"stopped": f"no use for {STOP_DAYS}+ days after normal use (fault or empty premises)", "stuck": f"same reading {STUCK_HOURS}+ hours in a row",
       "over load": f"above {OVER:.0%} of sanctioned load in {OVER_HOURS}+ hours", "silent": f"no readings for {GAP_DAYS}+ days or over {MISSING:.0%} of hours missing",
       "bill mismatch": f"monthly bill differs from meter by over {BILL_GAP:.0%}"}


def find(h, profile, bills=None):
    """h: meter_id, hour_at, kwh. Returns one row per meter and problem."""
    out = []; h = h.sort_values(["meter_id", "hour_at"]); g = h.groupby("meter_id")
    # A run may cross a short gap, because a few readings are always lost. A longer gap ends it.
    new = (h.meter_id != h.meter_id.shift()) | (h.hour_at.diff() > pd.Timedelta(hours=SHORT_GAP)) | (h.kwh != h.kwh.shift())
    r = h.groupby(new.cumsum()).agg(meter_id=("meter_id", "first"), kwh=("kwh", "first"), n=("kwh", "size"), start=("hour_at", "first"), end=("hour_at", "last"))
    used = h[h.kwh > 0].groupby("meter_id").hour_at.min().rename("first_use"); z = r[(r.kwh == 0) & (r.end - r.start >= pd.Timedelta(days=STOP_DAYS) - pd.Timedelta(hours=1))].join(used, on="meter_id")
    add = lambda ids, p: out.extend((m, p) for m in pd.unique(ids))
    add(z[z.start > z.first_use].meter_id, "stopped"); add(r[(r.kwh > 0) & (r.n >= STUCK_HOURS)].meter_id, "stuck")
    load = h.meter_id.map(profile.set_index("meter_id").sanctioned_load_kw); n = h[(h.kwh > OVER * load)].groupby("meter_id").size(); add(n[n >= OVER_HOURS].index, "over load")
    lo, hi = h.hour_at.min(), h.hour_at.max(); total = (hi - lo) / pd.Timedelta(hours=1) + 1; s = g.hour_at.agg(["min", "max", "size"]); gap = h.assign(d=g.hour_at.diff()).groupby("meter_id").d.max()
    G = pd.Timedelta(days=GAP_DAYS); add(s.index[(s["size"] < (1 - MISSING) * total) | (gap >= G).reindex(s.index) | (s["min"] - lo >= G) | (hi - s["max"] >= G)], "silent")
    if bills is not None and len(bills):
        m = h.assign(bill_month=h.hour_at.dt.strftime("%Y-%m"), days=h.hour_at.dt.days_in_month).groupby(["meter_id", "bill_month"]).agg(kwh=("kwh", "sum"), n=("kwh", "size"), days=("days", "first")).reset_index()
        m = m[m.n >= BILL_COVER * m.days * 24].merge(bills, on=["meter_id", "bill_month"]); m["kwh"] *= m.days * 24 / m.n   # allow for the few missing hours
        add(m[(m.kwh - m.billed_kwh).abs() > BILL_GAP * m[["kwh", "billed_kwh"]].max(axis=1)].meter_id, "bill mismatch")
    return pd.DataFrame(out, columns=["meter_id", "problem"])


def load():
    with duckdb.connect(db_path(), read_only=True) as c:
        h = c.sql("select h.meter_id, h.hour_at, h.kwh from p2_hourly h join p2_profile p using (meter_id) join p2_split s on s.month = date_trunc('month', h.hour_at) and s.split = 'train' where not p.is_holdout").df()
        p = c.sql("select * from p2_profile where not is_holdout").df()
        b = c.sql(f"select b.meter_id, b.bill_month, b.billed_kwh from read_parquet('{raw('p2_billing')}') b join p2_split s on strftime(s.month,'%Y-%m') = b.bill_month and s.split = 'train'").df()
    return h, p, b


@safe_main
def main():
    h, p, b = load(); f = find(h, p, b); never = p[p.has_smart_meter.astype(bool) & ~p.meter_id.isin(h.meter_id)].meter_id if "has_smart_meter" in p else []
    f = pd.concat([f, pd.DataFrame(dict(meter_id=never, problem="silent"))], ignore_index=True); f["why"] = f.problem.map(WHY)
    with duckdb.connect(db_path()) as c: c.register("f", f); c.execute("create or replace table p2_oddities as select * from f")
    show = lambda n: n if n >= 10 else "under 10" if n else 0
    report("POSSIBLE METER PROBLEMS (a person checks each)", {"meters checked": h.meter_id.nunique(), "meters flagged": show(f.meter_id.nunique()), **{k: show(int((f.problem == k).sum())) for k in WHY}})
    if os.path.exists(raw("p2_fault_truth")):
        t = pd.read_parquet(raw("p2_fault_truth")); t = t[t.meter_id.isin(p.meter_id)]; key = lambda d: set(zip(d.meter_id, d.problem)); A, B = key(f), key(t); fm, tm = set(f.meter_id), set(t.meter_id)
        report("AGAINST MADE-UP FAULTS (same author as the rules: shows the code works, not accuracy)", {"faults planted": len(B), "found": len(A & B), "healthy meters flagged": f"{len(fm - tm)} of {h.meter_id.nunique() - len(tm)}", "extra flags on faulty meters": len({x for x in A - B if x[0] in tm})})
if __name__ == "__main__": main()
