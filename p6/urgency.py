"""Due times from the regulator's time limits (reference file: category, urban_rural, hours). Missing limits stay blank, never guessed."""
import os
import pandas as pd
from common.safe import raw

ORDER = ["Danger", "Due in a day", "Normal", "No limit given"]


def limits():
    if not os.path.exists(raw("p6_time_limits")): return {}
    d = pd.read_parquet(raw("p6_time_limits")); return {(r.category, r.urban_rural): float(r.hours) for r in d.itertuples()}


def add(o, lim):
    h = [lim.get((c, u), lim.get((c, "any"))) for c, u in zip(o.category, o.urban_rural)]
    o = o.assign(limit_hours=pd.Series(h, index=o.index, dtype="float64"))
    o["due_at"] = o.created_at + pd.to_timedelta(o.limit_hours, unit="h")
    o["urgency"] = ["Danger" if l == "danger" else "No limit given" if pd.isna(x) else "Due in a day" if x <= 24 else "Normal" for l, x in zip(o.lane, o.limit_hours)]
    return o
