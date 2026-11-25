"""Builds the officer queue from the validation month (replayed as incoming). `--learn` adds officer decisions first."""
import sys
import duckdb, pandas as pd
from common.safe import db_path, report, safe_main
from p6 import engine, feedback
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
    with duckdb.connect(db_path()) as c: c.register("o", o); c.execute("create or replace table p6_queue as select * from o")
    report("OFFICER QUEUE", {"training rows": e["n"], "officer decisions used": len(tr) - (tr.split == "train").sum(), "training time (s)": e["seconds"],
        "danger threshold": f"{e['danger_t']:.3f}", "automation threshold": "none reaches 95%" if e["auto_t"] is None else f"{e['auto_t']:.3f} from {e['auto_from']}",
        **{k: int(v) for k, v in o.lane.value_counts().items()}, "tickets after merging repeats": int(o.is_lead.sum())})
if __name__ == "__main__": main()
