"""Builds the officer queue from the validation month (replayed as incoming). `--learn` adds officer decisions first."""
import sys
import duckdb, pandas as pd
from common.safe import db_path, report, safe_main
from p6 import engine, feedback, urgency
from p6.text import clusters


@safe_main
def main():
    learn = "--learn" in sys.argv; d = engine.load(); tr = engine.training_rows(d, learn)
    e = engine.fit(tr); engine.save(e)
    q = d[d.split == "valid"]; s = engine.score(e, q)
    g = q.assign(is_outage=(s.category == "interruption") & (s.lane != "danger")); cl = clusters(g)
    o = pd.concat([q[["complaint_id", "created_at", "channel", "section", "urban_rural", "text", "script"]], s], axis=1)
    o["cluster"] = cl.loc[o.complaint_id].values; o["repeats"] = o.groupby("cluster").complaint_id.transform("size")
    # Lead of a group: danger first, then unsure, so a merged ticket never hides a case that needs a person.
    o["rank"] = o.lane.map({"danger": 0, "unsure": 1, "auto": 2}); o = o.sort_values(["rank", "created_at"]); o["is_lead"] = ~o.cluster.duplicated()
    o = urgency.add(o, urgency.limits())
    k = d[d.split.isin(["train", "valid"])].assign(month=lambda z: z.created_at.dt.strftime("%Y-%m"))   # management view: utility's own categories, locked months and embargo days left out
    ins = k.groupby(["section", "label_category"]).size().rename("n").reset_index(); mon = k.groupby(["month", "label_category"]).size().rename("n").reset_index()
    out = o[(o.category == "interruption") & (o.lane != "danger")].groupby("cluster").agg(section=("section", "first"), first_call=("created_at", "min"), last_call=("created_at", "max"), complaints=("complaint_id", "size")).reset_index(drop=True)
    out = out[out.complaints >= 3].sort_values("complaints", ascending=False)
    with duckdb.connect(db_path()) as c:
        for t, v in {"p6_queue": o, "p6_by_section": ins[ins.n >= 10], "p6_by_month": mon[mon.n >= 10], "p6_outages": out}.items(): c.register("v", v); c.execute(f"create or replace table {t} as select * from v"); c.unregister("v")
    report("OFFICER QUEUE", {"training rows": e["n"], "officer decisions used": len(tr) - (tr.split == "train").sum(), "training time (s)": e["seconds"],
        "danger threshold": f"{e['danger_t']:.3f}", "automation threshold": "none reaches 95%" if e["auto_t"] is None else f"{e['auto_t']:.3f} from {e['auto_from']}",
        "strong danger alerts": int((o.alert_level == "strong").sum()), "possible outages (3+ complaints)": len(out), **{k: int(v) for k, v in o.lane.value_counts().items()}, "tickets after merging repeats": int(o.is_lead.sum())})
if __name__ == "__main__": main()
