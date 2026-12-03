"""P2 at scale: the daily register snapshots cover about 22,000 meters; 15-minute data covers only about 1,100.
1. Time-of-day zones: found by matching daily zone readings to 15-minute data on meters that have both
   (zone 1 = 00-08h, zones 2+3 = 08-18h with the 2/3 boundary at 14h or 16h, zone 4 = 18-24h). These are the OERC ToD periods
   (tariff order FY 2026-27, para 509: normal 00-08h, solar 08-16h, normal 16-18h, peak 18-24h).
2. Groups: the six groups learned from 15-minute data (p2.insights) are recognised from daily register features alone.
   Checked by 5-fold cross-validation on the meters that have both, then applied to every register meter.
3. Peaks and odd meters on all ~22,000 meters. Only aggregates are printed."""
import time
import duckdb, numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from common.safe import Refused, data_dir, report, safe_main
from p2.forecast import root
from p2.insights import FIT_END, LOW_USE, STOP_DAYS



def daily(c):
    r = root()
    c.sql(f"""create table rd as select * from (
        select METER_CODE m, cast(END_TIME - interval 1 day as date) d, CKWH - lag(CKWH) over w dk,
               CKWH_TOD1 - lag(CKWH_TOD1) over w z1, CKWH_TOD2 - lag(CKWH_TOD2) over w z2,
               CKWH_TOD3 - lag(CKWH_TOD3) over w z3, CKWH_TOD4 - lag(CKWH_TOD4) over w z4,
               CKWH_E - lag(CKWH_E) over w de, KWH_MD md, END_TIME - lag(END_TIME) over w gap
        from read_parquet(['{r}/train/meter_registers/*.parquet', '{r}/val/meter_registers/*.parquet'])
        where strftime(END_TIME, '%H:%M') = '00:00' window w as (partition by METER_CODE order by END_TIME))
        where gap = interval 1 day""")
    # Drop the rare days (about 0.01%) where a zone counter jumps or the zones do not add up to the total.
    c.sql("delete from rd where dk < 0 or dk >= 1e5 or least(z1, z2, z3, z4) < 0 or abs(z1 + z2 + z3 + z4 - dk) > .05 * dk + .5")


def features(c, where):
    f = c.sql(f"""select m, count(*) n_days, avg(dk) kday, sum(z1) / nullif(sum(dk), 0) s1, sum(z2) / nullif(sum(dk), 0) s2,
          sum(z3) / nullif(sum(dk), 0) s3, sum(z4) / nullif(sum(dk), 0) s4,
          avg(dk) filter (where dayofweek(d) = 0) / nullif(avg(dk) filter (where dayofweek(d) between 1 and 6), 0) sun,
          avg(dk) filter (where month(d) in (4, 5, 6)) / nullif(avg(dk) filter (where month(d) in (12, 1)), 0) summer,
          stddev(dk) / nullif(avg(dk), 0) cv, avg((dk <= 0)::int) zero_days, sum(greatest(de, 0)) export_kwh
        from rd where dk >= 0 and dk < 1e5 and {where} group by m""").df().set_index("m")
    lf = c.sql(f"""select m, median(kwh / nullif(n * 24 * md, 0)) lf from (
          select m, date_trunc('month', d) mo, sum(dk) kwh, count(*) n, max(md) md from rd where dk >= 0 and {where} group by all)
          group by m""").df().set_index("m")
    return f.join(lf)


def cols(f): return ["kday", "s1", "s2", "s3", "s4", "sun", "summer", "cv", "zero_days", "lf"]

LOG = []


def rep(title, rows):
    """Print aggregates and keep them for the dashboard (saved beside the data)."""
    report(title, rows); LOG.extend((title, str(k), str(v)) for k, v in rows.items())


@safe_main
def main():
    t0 = time.time(); c = duckdb.connect(); daily(c)
    f = features(c, f"d < date '{FIT_END}'"); f = f[f.n_days >= 60]
    seg = data_dir() / "insights" / "segments.parquet"
    if not seg.exists(): raise Refused("Run p2.insights first (it saves the groups learned from 15-minute data).")
    lab = pd.read_parquet(seg).set_index("m").segment
    lab = lab[~lab.str.startswith("Little")]; both = f.index.intersection(lab.index)
    X, y = f.loc[both, cols(f)], lab[both].to_numpy()
    m = HistGradientBoostingClassifier(max_iter=300, learning_rate=.05, max_leaf_nodes=15, min_samples_leaf=10, class_weight="balanced", random_state=7)
    p = cross_val_predict(m, X, y, cv=StratifiedKFold(5, shuffle=True, random_state=7))
    major = pd.Series(y).value_counts().index[0]
    rep("RECOGNISING THE 15-MINUTE GROUPS FROM DAILY REGISTERS ALONE (5-fold cross-validation)", {
        "meters with both": f"{len(both):,}", "accuracy": f"{(p == y).mean():.0%}", "macro-F1": f"{f1_score(y, p, average='macro'):.2f}",
        "always the biggest group (baseline) accuracy": f"{(y == major).mean():.0%}",
        **{f"found again: {g}": f"{(p[y == g] == g).mean():.0%} of {(y == g).sum()}" for g in sorted(set(y))}})

    m.fit(X, y); P = m.predict_proba(f[cols(f)]); g = pd.Series(m.classes_[P.argmax(1)], f.index)
    g[f.kday < LOW_USE] = "Little or no use (<%.1f kWh/day)" % LOW_USE; sure = P.max(1) >= .6
    tot = f.kday * f.n_days
    rows = {}
    for k in g.value_counts().index:
        i = g == k
        rows[k] = (f"{i.sum():,} meters ({i.mean():.0%}); sample {(lab.reindex(f.index) == k).sum()}; confident {sure[i.to_numpy()].mean():.0%}; "
                   f"{f.kday[i].median():.0f} kWh/day; energy share {tot[i].sum() / tot.sum():.0%}; "
                   f"share of 18-24h energy {(f.s4 * tot)[i].sum() / (f.s4 * tot).sum():.0%}")
    rep(f"GROUPS ON ALL {len(f):,} REGISTER METERS (training months)", rows)

    # peaks at scale: average kW in each part of the day, by month (energy / hours). Zones 2 and 3 are joined (08-18h) because the
    # 15-minute match suggests the 2/3 boundary is 14h on some meters and 16h on others; zones 1 and 4 matched cleanly.
    z = c.sql("select strftime(d, '%Y-%m') mo, sum(z1) a, sum(z2 + z3) b, sum(z4) e, count(distinct d) nd from rd group by 1 order by 1").df()
    rows = {r.mo: f"00-08h normal {r.a / (8 * r.nd):,.0f} kW; 08-18h solar+normal {r.b / (10 * r.nd):,.0f} kW; 18-24h OERC peak {r.e / (6 * r.nd):,.0f} kW; "
                  f"daytime / evening {(r.b / 10) / (r.e / 6):.2f}" for r in z.itertuples()}
    rep("AVERAGE LOAD BY PART OF THE DAY, ALL REGISTER METERS", rows)

    # odd meters at scale
    stuck = c.sql(f"""with r as (select m, d, dk, d - to_days(cast(row_number() over (partition by m, dk = 0 order by d) as integer)) grp from rd)
                     select count(distinct m) from (select m from r where dk = 0 group by m, grp having count(*) >= {STOP_DAYS})""").fetchall()[0][0]
    rep(f"ODD METERS AND PATTERNS ON ALL {len(f):,} REGISTER METERS (a person checks each)", {
        f"no use for {STOP_DAYS}+ days in a row": f"{stuck:,}", "exports energy (likely rooftop solar)": f"{(f.export_kwh > 10).sum():,}",
        "peaky use: monthly load factor under 10% (pattern, not a fault)": f"{(f.lf < .10).sum():,}"})
    out = data_dir() / "insights"
    pd.DataFrame({"m": g.index, "segment": g.to_numpy(), "confidence": P.max(1)}).to_parquet(out / "register_segments.parquet")
    rep(f"PROCESSING TIME (daily registers, {len(f):,} meters, Sep 2025 - Sep 2026)", {"everything": f"{time.time() - t0:.0f} s"})
    z.assign(night=z.a / (8 * z.nd), day=z.b / (10 * z.nd), evening=z.e / (6 * z.nd))[["mo", "night", "day", "evening"]].to_parquet(out / "register_dayparts.parquet")
    pd.DataFrame(LOG, columns=["section", "item", "value"]).to_parquet(out / "register_reports.parquet")


if __name__ == "__main__": main()
