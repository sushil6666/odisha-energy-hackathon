"""P2 baseline and segments. Segments are learned on train months without the locked feeder."""
import sys, time, resource
import duckdb, numpy as np, pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from sklearn.ensemble import HistGradientBoostingClassifier
from p2 import oddities
from p2.actions import break_even, build
from common.safe import Refused, db_path, group_score, raw, report, safe_main


def load():
    with duckdb.connect(db_path(), read_only=True) as c:
        s = c.sql("select meter_id, split, hr, share from p2_shape").df()
        p = c.sql("select * from p2_profile").df().set_index("meter_id").sort_index()
        pk = c.sql("select p.meter_id, p.feeder_id, avg(h.kwh) as kwh from p2_feeder_peak f join p2_profile p using (feeder_id) "
                   "join p2_hourly h on h.meter_id=p.meter_id and h.hour_at=f.peak_at group by 1, 2").df()
        pe = c.sql("select * from p2_peak_energy").df().set_index("meter_id")
        # Billing features come from train months only.
        b = c.sql(f"select meter_id, avg(billed_kwh) as kwh, coalesce(stddev(billed_kwh),0) as sd from read_parquet('{raw('p2_billing')}') b "
                  "join p2_split s on strftime(s.month,'%Y-%m')=b.bill_month and s.split='train' group by 1").df().set_index("meter_id")
    f = lambda k: s[s.split == k].pivot(index="meter_id", columns="hr", values="share").dropna()
    return f("train"), f("test"), p.join(pe), pk, b


def gap_test(km, nm_index, shares=(.1, .2, .4)):
    """Same group after random hours, or whole days, go missing?"""
    out = {}
    with duckdb.connect(db_path(), read_only=True) as c:
        for kind, key in (("hours", "h.hour_at::varchar || h.meter_id"), ("whole days", "h.hour_at::date::varchar || h.meter_id")):
            for s in shares:
                d = c.sql(f"select h.meter_id, extract(hour from h.hour_at)::int hr, avg(h.kwh) kwh from p2_hourly h join p2_split s on s.month=date_trunc('month',h.hour_at) and s.split='train' "
                          f"where hash({key}) % 1000 >= {int(s*1000)} group by 1,2").df().pivot(index="meter_id", columns="hr", values="kwh")
                d = d.reindex(nm_index.index).dropna(); z = d.div(d.sum(axis=1), axis=0)
                out[f"{s:.0%} of {kind} missing"] = group_score((km.predict(z.values) == nm_index[z.index].values).mean(), len(z))
    return out


def choose_k(X, ks=range(3, 8), runs=6, floor=.9, small=.03):
    """Most groups that stay stable when refitted on random samples, with no group too small to act on."""
    r = np.random.default_rng(0); out = {}
    for k in ks:
        L = [KMeans(k, n_init=10, random_state=i).fit(X[r.choice(len(X), max(k, int(len(X) * .6)), False)]).predict(X) for i in range(runs)]
        out[k] = float(np.mean([adjusted_rand_score(L[i], L[j]) for i in range(runs) for j in range(i)]))
    big = lambda k: np.bincount(KMeans(k, n_init=10, random_state=0).fit_predict(X)).min() >= max(10, small * len(X))
    good = [k for k in out if out[k] >= floor and big(k)]
    fit = [k for k in out if big(k)] or list(out)
    return (max(good) if good else max(fit, key=out.get)), out


def names(C):
    n = []
    for c in C:
        h = int(np.argmax(c)); pr = c.max() / c.mean()
        n.append("Steady load" if pr < 1.4 else f"{'Night' if h<4 else 'Early morning' if h<8 else 'Daytime' if h<17 else 'Evening peak'} users ({h:02d}:00)")
    return [x if n.count(x) == 1 else f"{x} #{n[:i].count(x)+1}" for i, x in enumerate(n)]


@safe_main
def main():
    t0 = time.perf_counter(); A, B, p, pk, bill = load(); hold = p.is_holdout
    tr = A[~hold.reindex(A.index).values]
    if len(tr) < 50: raise Refused("Too few smart meters with complete days.")
    # Groups are learned without meters that look faulty; those meters are still placed in a group afterwards.
    odd = set(oddities.find(*oddities.load()).query("problem != 'bill mismatch'").meter_id); ok_m = ~tr.index.isin(odd); L = tr[ok_m]
    if len(L) < 50: raise Refused("Too few healthy smart meters.")
    k, st = choose_k(L.values); km = KMeans(k, n_init=20, random_state=0).fit(L.values); nm = names(km.cluster_centers_)
    report("GROUPS", {"meters used": len(tr), "left out of learning, look faulty": int((~ok_m).sum()) if (~ok_m).sum() >= 10 else "under 10", "stability by k": {a: round(b, 2) for a, b in st.items()}, "chosen k": k})
    report("PEAK-TO-AVERAGE RATIO OF EACH GROUP (average day)", {nm[i]: f"{c.max()/c.mean():.1f}" for i, c in enumerate(km.cluster_centers_) if (km.labels_ == i).sum() >= 10})
    both = tr.index.intersection(B.index); s1, s2 = km.predict(tr.loc[both].values), km.predict(B.loc[both].values)
    cat1 = tr.groupby(p.consumer_category.reindex(tr.index).values).mean(); overall = tr.mean()
    def err(ix):  # predict unseen-month shape from train-month information
        pc = np.array([cat1.loc[c] if c in cat1.index else overall for c in p.consumer_category.reindex(ix)])
        ps = km.cluster_centers_[km.predict(A.loc[ix].values)]; y = B.loc[ix].values
        return np.abs(y - pc).sum(1).mean() / 2, np.abs(y - ps).sum(1).mean() / 2
    e = err(both); report("UNSEEN MONTH", {"same group as before": group_score((s1 == s2).mean(), len(both)),
        "share of daily energy misplaced: tariff baseline": f"{e[0]:.3f}", "share of daily energy misplaced: our groups": f"{e[1]:.3f}"})
    hb = A.index[hold.reindex(A.index).values].intersection(B.index)
    if "--final" in sys.argv and len(hb) >= 10:
        e = err(hb); report("FINAL: LOCKED FEEDER", {"n": len(hb), "tariff baseline": f"{e[0]:.3f}", "our groups": f"{e[1]:.3f}"})
    seg = pd.Series(km.predict(tr.values), index=tr.index); q = pk[pk.meter_id.isin(seg.index)].copy(); q["seg"] = q.meter_id.map(seg)
    report("MISSING READINGS: meters keeping their group", gap_test(km, seg))
    z = q.groupby("seg").kwh.agg(["sum", "size"]); z["share"] = z["sum"] / z["sum"].sum()
    report("WHO DRIVES FEEDER PEAK (ten highest days; locked feeder excluded)", {nm[i]: f"{r['sum']:.1f} kW, {r['share']:.0%} (n={int(r['size'])})" if r["size"] >= 10 else "hidden (n<10)" for i, r in z.iterrows()})
    X = p[["sanctioned_load_kw", "consumer_category", "urban_rural"] if "urban_rural" in p else ["sanctioned_load_kw", "consumer_category"]].join(bill)
    X = pd.get_dummies(X).astype(float); i = np.array(seg.index); r = np.random.default_rng(1).permutation(len(i)); cut = int(.75 * len(i)); a, v = i[r[:cut]], i[r[cut:]]
    g = HistGradientBoostingClassifier(max_depth=3, random_state=0).fit(X.loc[a], seg[a]); P = g.predict_proba(X.loc[v]); ok = g.classes_[P.argmax(1)] == seg[v].values
    maj = seg[a].groupby(p.consumer_category.reindex(a).values).agg(lambda s: s.value_counts().index[0])
    bs = np.array([maj.get(c, seg[a].mode()[0]) for c in p.consumer_category.reindex(v)]) == seg[v].values; hi = P.max(1) >= .8
    report("BILLING-ONLY CONSUMERS (tested on hidden smart meters)", {"tariff baseline": group_score(bs.mean(), len(v)), "classifier": group_score(ok.mean(), len(v)),
        "classifier when confident (0.8+)": group_score(ok[hi].mean() if hi.any() else 0, int(hi.sum()))})
    con_rows = [dict(segment=nm[i], hr=h, share=float(km.cluster_centers_[i][h]), meters=int((seg == i).sum()), peak_kw=float(z["sum"].get(i, 0))) for i in range(k) for h in range(24) if (seg == i).sum() >= 10]
    out = pd.DataFrame(con_rows); c = duckdb.connect(db_path()); c.register("out", out); c.execute("create or replace table p2_segments as select * from out")
    ac = build(p.loc[seg.index].assign(segment=seg.map(lambda i: nm[i])).dropna(subset=["peak_kwh_day"])); c.execute("drop table if exists p2_actions")
    if len(ac): c.register("ac", ac); c.execute("create table p2_actions as select * from ac")
    c.close()
    report("COSTED ACTIONS, a year, sample meters only (low / expected / high, assumed rates)", {f"{r.segment}: {r.action}": (f"kW {r.kw_low:.2f}/{r.kw_expected:.2f}/{r.kw_high:.2f}; rupees {r.rupees_low:,.0f}/{r.rupees_expected:,.0f}/{r.rupees_high:,.0f}; contacted {int(r.contacted)} of {int(r.eligible)} (all: {r.all_expected:,.0f}); " if pd.notna(r.rupees_expected) else "") + r.status + (f"; contact pays only under Rs {r.reach_limit:.0f} each a year" if pd.notna(r.reach_limit) else "") for r in ac.itertuples()})
    report("BREAK-EVEN", {"evening use a consumer needs (kWh), expected": f"{break_even():.0f}"})
    report("RUN TIME (measured here)", {"groups, tests and actions (s)": f"{time.perf_counter()-t0:.1f}", "peak memory (MB)": f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f}"})
if __name__ == "__main__": main()
