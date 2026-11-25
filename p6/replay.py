"""Replays past complaints: recorded time to the right office against ours. `--final` uses the locked test months."""
import sys, time, resource, heapq
import duckdb, numpy as np, pandas as pd
from common import assumptions as A
from common.safe import Refused, db_path, report, safe_main
from p6 import engine, timing


def officer_finish(arrive, danger, officers, minutes):
    """Finish times (minutes) when free officers always take the oldest danger case first."""
    order = np.argsort(arrive, kind="stable"); free = [0.0] * officers; wait = []; out = np.zeros(len(arrive)); i = 0; n = len(order)
    while i < n or wait:
        t = heapq.heappop(free)
        if not wait and i < n: t = max(t, arrive[order[i]])
        while i < n and arrive[order[i]] <= t:
            j = order[i]; heapq.heappush(wait, (0 if danger[j] else 1, arrive[j], j)); i += 1
        j = heapq.heappop(wait)[2]; out[j] = t + minutes; heapq.heappush(free, out[j])
    return out


def ours(arrive, lane, right, recorded, officers, minutes, alert_right=None):
    """Cautious: an officer is assumed only to accept our office, never to correct it.
    Any wrong office waits the full recorded time on top of ours."""
    arrive = np.asarray(arrive, float); lane = np.asarray(lane); t = np.full(len(arrive), A.MACHINE_MINUTES); p = lane != "auto"
    if p.any(): t[p] = officer_finish(arrive[p], lane[p] == "danger", officers, minutes) - arrive[p]
    t = t + np.where(right, 0, recorded)
    # A danger alert leaves at once. It helps only when it reaches the office that really handled the case.
    return t if alert_right is None else np.where((lane == "danger") & alert_right, A.MACHINE_MINUTES, t)


def staffing():
    """Assumed cases, plus one measured with a real person once the timed trial has enough tickets."""
    t = timing.summary().get("with"); return {**A.OFFICER, **({"measured": (1, t["minutes"])} if t else {})}


@safe_main
def main():
    d = engine.load(); ev = d[d.split == ("test" if "--final" in sys.argv else "valid")].copy()
    with duckdb.connect(db_path(), read_only=True) as c: ev = ev.merge(c.sql("select complaint_id, right_office_at from p6_targets").df(), on="complaint_id")
    ev = ev[ev.right_office_at.notna() & (ev.right_office_at >= ev.created_at)].sort_values("created_at")
    if len(ev) < 10: raise Refused("Too few complaints with a usable routing trail.")
    t0 = time.perf_counter(); e = engine.fit(engine.training_rows(d)); t1 = time.perf_counter(); s = engine.score(e, ev); t2 = time.perf_counter()
    rec = (ev.right_office_at - ev.created_at).dt.total_seconds().values / 60; arr = (ev.created_at - ev.created_at.min()).dt.total_seconds().values / 60
    al = (s.alert_office == ev.final_office).values; nd = int((s.lane == "danger").sum()); td = int(((s.lane == "danger") & ev.is_danger).sum())
    right = (s.office == ev.final_office).values; rows = []
    for nm, (o, m) in staffing().items():
        u = ours(arr, s.lane.values, right, rec, o, m, al); old = ours(arr, s.lane.values, right, rec, o, m)
        for g, k in {"all": np.ones(len(ev), bool), "danger queue": (s.lane == "danger").values, "danger queue, labelled danger": ((s.lane == "danger") & ev.is_danger).values, "needs a person": (s.lane == "unsure").values, "auto-routed": (s.lane == "auto").values}.items():
            if k.sum() >= 10:
                rows.append(dict(case=nm, officers=o, minutes=m, complaints_in=g, n=int(k.sum()), recorded_median=float(np.median(rec[k])), ours_median=float(np.median(u[k])),
                                 recorded_mean=float(rec[k].mean()), ours_mean=float(u[k].mean()), person_first_mean=float(old[k].mean()), person_first_median=float(np.median(old[k])), recorded_p90=float(np.quantile(rec[k], .9)), ours_p90=float(np.quantile(u[k], .9)), share_slower=float((u[k] > rec[k]).mean())))
    r = pd.DataFrame(rows)
    report("REPLAY, minutes to the right office (recorded -> ours)", {f"{x.case}: {x.complaints_in} (n={x.n})": f"median {x.recorded_median:.0f} -> {x.ours_median:.0f}; mean {x.recorded_mean:.0f} -> {x.ours_mean:.0f}; "
           f"slowest tenth {x.recorded_p90:.0f} -> {x.ours_p90:.0f}; slower for {x.share_slower:.0%}" for x in r.itertuples()})
    if nd >= 10 and td >= 10: report("DANGER ALERTS SENT AT ONCE", {"alerts per 1,000 complaints": f"{1000*nd/len(ev):.0f}", "labelled danger among alerts": f"{td/nd:.0%}", "unneeded alerts per labelled danger case": f"{(nd-td)/td:.1f}",
        **{f"{x.case}: mean minutes, labelled danger, person first -> at once": f"{x.person_first_mean:.1f} -> {x.ours_mean:.1f}" for x in r.itertuples() if x.complaints_in == "danger queue, labelled danger"}})
    sec = (t2 - t1) / len(ev) * 1000; person = float((s.lane != "auto").mean())
    power = sec / 3600 * A.LAPTOP_WATTS / 1000 * A.RUPEES_PER_UNIT
    off = {n: 1000 * person * m / 60 * A.WAGE_PER_HOUR for n, (_, m) in staffing().items()}; sup = A.SUPPORT_PER_YEAR / A.CASES_PER_YEAR * 1000
    report("RUN TIME (measured here)", {"train once (s)": f"{t1-t0:.1f}", "score 1,000 complaints (s)": f"{sec:.2f}", "peak memory (MB)": f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f}",
           "one year of 18.03 lakh cases (hours)": f"{sec*A.CASES_PER_YEAR/1000/3600:.1f}"})
    report("COST PER 1,000 COMPLAINTS (rupees, assumed rates)", {"electricity": f"{power:.3f}", "support and hosting (deck)": f"{sup:.0f}",
           "officer time on cases a person decides": " / ".join(f"{n} {v:.0f}" for n, v in off.items()), "total, expected": f"{power+sup+off['expected']:.0f}"})
    cost = pd.DataFrame([dict(item="Electricity", rupees=power), dict(item="Support and hosting", rupees=sup), dict(item="Officer time", rupees=off["expected"])])
    with duckdb.connect(db_path()) as c:
        for k, v in {"p6_replay": r, "p6_cost": cost}.items(): c.register("v", v); c.execute(f"create or replace table {k} as select * from v"); c.unregister("v")
if __name__ == "__main__": main()
