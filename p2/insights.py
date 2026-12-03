"""P2 panel insights on the organisers' data: consumer groups, peaks and drivers, odd meters. Only aggregates are printed;
per-meter results are saved beside the data (insights/) for the dashboard, never in the repo.
Groups are learned from each meter's average daily shape on the training months (Sep 2025 - Jul 2026), then checked on
each month alone and on Aug-Sep 2026, which were not used to learn them."""
import time
import duckdb, numpy as np, pandas as pd
from scipy.optimize import linear_sum_assignment
from sklearn.cluster import KMeans
from sklearn.metrics import adjusted_rand_score
from common.assumptions import P2_ENROLLED_SHIFT, PEAK_HOURS, SOLAR_HOURS, TOD_EXCLUDED, TOD_MIN_KW
from common.safe import data_dir, report, safe_main
from p2.forecast import root

LOW_USE = 0.5            # kWh/day: below this a meter is "little or no use" and is not grouped by shape
FIT_END = "2026-08-01"   # training months only for learning groups
V_LO, V_HI = 207, 253    # 230 V +-10%: assumed limit for flagging voltage (stated assumption; the sample's median is about 240 V)
STOP_DAYS, GAP_DAYS, OVER, OVER_N = 7, 5, 2.0, 3


def hourly(c):
    r = root()
    c.sql(f"""create table q as select METER_CODE m, INTERVAL_END_TIME - interval 1 minute s, "Int-kWh-I" y, "Int-kWh-E" x,
                coalesce(Vavg, VR) v from read_parquet(['{r}/train/meter_load_survey/*.parquet', '{r}/val/meter_load_survey/*.parquet'])
              where INTERVAL_END_TIME > timestamp '2025-09-01'""")
    c.sql("create table hr as select m, date_trunc('hour', s) h, sum(y) kwh, count(*) n from q group by all")
    c.sql("create table dy as select m, cast(s as date) d, sum(y) kwh, count(*) n from q group by all")
    c.sql(f"create table meta as select meter_code m, * exclude (meter_code) from '{r}/reference/consumer_details.parquet'")


def shapes(c, where):
    """Average kWh in each hour of the day, per meter, over the chosen period; plus kWh/day."""
    d = c.sql(f"select m, extract(hour from h) hr, avg(kwh) kwh from hr where {where} group by all").df()
    P = d.pivot(index="m", columns="hr", values="kwh").reindex(columns=range(24))
    return P[P.notna().sum(axis=1) == 24]


def choose_k(X, ks=range(4, 10), runs=6, floor=.9, small=.015):
    """Most groups that stay the same when refitted on random 60% samples (average adjusted Rand >= floor),
    with no group under `small` of meters."""
    r = np.random.default_rng(0); out = {}
    for k in ks:
        L = [KMeans(k, n_init=10, random_state=i).fit(X[r.choice(len(X), int(len(X) * .6), False)]).predict(X) for i in range(runs)]
        out[k] = float(np.mean([adjusted_rand_score(L[i], L[j]) for i in range(runs) for j in range(i)]))
    big = {k: np.bincount(KMeans(k, n_init=10, random_state=0).fit_predict(X)).min() >= small * len(X) for k in ks}
    good = [k for k in ks if out[k] >= floor and big[k]]
    return (max(good) if good else max([k for k in ks if big[k]] or list(ks), key=out.get)), out


def features(c, where):
    """Weekday (Mon-Sat) hourly shape, Sunday use / weekday use, summer (Apr-Jun) / winter (Dec-Jan) use, kWh/day."""
    W = c.sql(f"select m, extract(hour from h) hr, avg(kwh) kwh from hr where {where} and dayofweek(h) between 1 and 6 group by all").df()
    W = W.pivot(index="m", columns="hr", values="kwh").reindex(columns=range(24)).dropna()
    f = c.sql(f"""select m, avg(kwh) filter (where dayofweek(h) = 0) / nullif(avg(kwh) filter (where dayofweek(h) between 1 and 6), 0) sun,
                  avg(kwh) filter (where month(h) in (4, 5, 6)) / nullif(avg(kwh) filter (where month(h) in (12, 1)), 0) summer,
                  avg(kwh) * 24 kday from hr where {where} group by m""").df().set_index("m").reindex(W.index)
    return W, f


def matrix(W, f):
    lr = lambda x: np.log2(x.clip(.125, 8).fillna(1).to_numpy())[:, None]
    return np.hstack([W.div(W.mean(axis=1), axis=0).to_numpy() / np.sqrt(24), lr(f.sun), lr(f.summer)])


def name(W, f):
    """Plain-words name from fixed rules on the group's typical meter (rules written before looking at which group is which)."""
    p = W.mean(); h = int(p.idxmax()); pa = p.max() / p.mean(); sun, su = f.sun.median(), f.summer.median()
    if su < .5: return "Winter-season users"
    if sun < .6: return "Closed on Sundays"
    if pa > 2.5 and h < 10: return "Early-morning pumping"
    if su > 3: return "Summer cooling"
    if h >= 17: return "Large and steady, evening peak"
    return "Daytime use"


def align(a, b, k):
    """Share of meters given the same group by two labelings, after matching group numbers."""
    M = np.zeros((k, k)); np.add.at(M, (a, b), 1); r, cc = linear_sum_assignment(-M); return M[r, cc].sum() / len(a)

LOG = []


def rep(title, rows):
    """Print aggregates and keep them for the dashboard (saved beside the data)."""
    report(title, rows); LOG.extend((title, str(k), str(v)) for k, v in rows.items())


@safe_main
def main():
    t0 = time.time(); c = duckdb.connect(); hourly(c); t_load = time.time() - t0
    out = data_dir() / "insights"; out.mkdir(exist_ok=True)
    meta = c.sql("select * from meta").df().set_index("m")

    # ---- groups ----
    fit = f"h < timestamp '{FIT_END}'"
    S = shapes(c, fit); lvl = S.sum(axis=1)                                             # all days; kWh/day
    W, f = features(c, fit); keep = f.kday >= LOW_USE; W, f = W[keep], f[keep]; X = matrix(W, f)
    k, stab = choose_k(X); km = KMeans(k, n_init=20, random_state=0).fit(X); lab = pd.Series(km.labels_, W.index)
    nm = [name(W[lab == g], f[lab == g]) for g in range(k)]; nm = [x if nm.count(x) == 1 else f"{x} #{nm[:i].count(x)+1}" for i, x in enumerate(nm)]
    seg = pd.Series("Little or no use (<%.1f kWh/day)" % LOW_USE, S.index); seg[lab.index.intersection(S.index)] = [nm[i] for i in lab[lab.index.intersection(S.index)]]
    rep("CONSUMER GROUPS (training months; weekday shape + Sunday + summer/winter)", {
           "meters grouped": f"{len(W):,} of {len(S):,} (rest: little or no use or gaps)", "groups chosen": k,
           **{f"stability k={kk} (same group on resampling)": f"{v:.2f}" for kk, v in stab.items()}})
    rep("WHAT EACH GROUP LOOKS LIKE (typical meter)", {nm[g]: (
        f"{(lab == g).sum()} meters; peak {int(W[lab == g].mean().idxmax()):02d}:00; Sunday {f.sun[lab == g].median():.2f}x weekdays; "
        f"summer {f.summer[lab == g].median():.2f}x winter; {f.kday[lab == g].median():.0f} kWh/day; tariffs " +
        ", ".join(f"{t} {v:.0%}" for t, v in meta.tariff_category.reindex(lab.index[lab == g]).value_counts(normalize=True).head(3).items()))
        for g in range(k)})

    # month by month, and on Aug-Sep 2026 (not used to learn). Summer/winter is a yearly trait: taken from the training months.
    rows = {}
    for mo in c.sql("select distinct strftime(h, '%Y-%m') mo from hr order by 1").df().mo:
        Wm, fm = features(c, f"strftime(h, '%Y-%m') = '{mo}'"); ix = Wm.index.intersection(lab.index)
        ix = ix[(fm.kday.reindex(ix) >= LOW_USE).to_numpy()]
        if len(ix) < 50: continue
        fm = fm.loc[ix].assign(summer=f.summer.reindex(ix))
        a = km.predict(matrix(Wm.loc[ix], fm)) == lab[ix].to_numpy()
        rows[mo] = f"{a.mean():.0%} of {len(ix)} meters" + ("  (not used to learn)" if mo >= FIT_END[:7] else "")
    rep("SAME GROUP WHEN EACH MONTH IS TAKEN ALONE", rows)

    # other divisions: learn groups on one division, apply to the rest
    dv = meta.division_description.reindex(W.index); rows = {}
    for d, n in dv.value_counts().items():
        if n < 60: continue
        inn = (dv == d).to_numpy(); kd = KMeans(k, n_init=20, random_state=0).fit(X[inn])
        rows[f"learned on {d.strip()} ({n}), applied to the other {(~inn).sum()}"] = f"{align(kd.predict(X[~inn]), lab.to_numpy()[~inn], k):.0%} same group"
    rep("DO THE GROUPS HOLD IN OTHER DIVISIONS?", rows or {"note": "no division has 60+ grouped meters"})

    # ---- profile of each group, and who drives the peak ----
    a, b = PEAK_HOURS
    prof = S.groupby(seg).mean()                                     # average meter's kWh in each hour
    tot = S.groupby(seg).sum()                                      # whole sample, kW (kWh per hour)
    fleet = tot.sum()
    peak_hr = int(fleet.idxmax()); pk = list(range(a, b))
    tariff = meta.tariff_category.reindex(S.index).groupby(seg).agg(lambda s: f"{s.value_counts(normalize=True).index[0]} {s.value_counts(normalize=True).iloc[0]:.0%}")
    rows = {}
    for g in prof.index:
        p = prof.loc[g]
        rows[g] = (f"{(seg == g).sum()} meters; {p.sum():.1f} kWh/day; peak {int(p.idxmax()):02d}:00; peak/avg {p.max()/p.mean():.2f}; "
                   f"energy share {tot.loc[g].sum()/fleet.sum():.0%}; share at sample peak hour {tot.loc[g, peak_hr]/fleet[peak_hr]:.0%}; "
                   f"share of {a}:00-{b%24:02d}:00 energy {tot.loc[g, pk].sum()/fleet[pk].sum():.0%}; top tariff {tariff[g]}")
    rep(f"GROUP PROFILES (sample peak hour {peak_hr:02d}:00, peak/avg {fleet.max()/fleet.mean():.2f})", rows)
    drv = (tot[peak_hr] / fleet[peak_hr] - tot.sum(axis=1) / fleet.sum()).sort_values(ascending=False)
    rep(f"DRIVER OF THE SAMPLE'S OWN HIGHEST HOUR {peak_hr:02d}:00 (share then minus share of energy)", {g: f"{v:+.1%}" for g, v in drv.items()})
    wdrv = (tot[pk].sum(axis=1) / fleet[pk].sum() - tot.sum(axis=1) / fleet.sum()).sort_values(ascending=False)
    rep(f"DRIVER OF THE OERC PEAK WINDOW {a}:00-{b % 24:02d}:00 (share of window energy minus share of energy)", {g: f"{v:+.1%}" for g, v in wdrv.items()})
    sol = list(range(*SOLAR_HOURS))
    rep(f"WHEN THE SAMPLE USES POWER (OERC periods)", {f"solar hours {SOLAR_HOURS[0]:02d}:00-{SOLAR_HOURS[1]:02d}:00": f"{fleet[sol].sum() / fleet.sum():.0%} of energy",
        f"peak hours {a}:00-{b % 24:02d}:00": f"{fleet[pk].sum() / fleet.sum():.0%} of energy", "highest hour": f"{peak_hr:02d}:00 ({'solar' if peak_hr in sol else 'peak' if peak_hr in pk else 'normal'} hours)"})

    # peaks through the year: hour of the sample's highest load each month
    fh = c.sql("select h, sum(kwh) kw from hr group by h").df(); fh["mo"] = fh.h.dt.strftime("%Y-%m")
    pm = fh.loc[fh.groupby("mo").kw.idxmax()]
    rep("SAMPLE PEAK BY MONTH", {r.mo: f"{r.h:%d %b %H}:00, {r.kw:,.0f} kW; peak/avg {r.kw / fh[fh.mo == r.mo].kw.mean():.2f}" for r in pm.itertuples()})

    # ---- odd meters ----
    odd = {}
    dd = c.sql(f"""with r as (select m, d, kwh, d - to_days(cast(row_number() over (partition by m, kwh = 0 order by d) as integer)) grp from dy),
                   z as (select m, count(*) n from r where kwh = 0 group by m, grp having count(*) >= {STOP_DAYS})
                   select distinct m from z""").df(); odd["no use for %d+ days in a row" % STOP_DAYS] = set(dd.m)
    gp = c.sql(f"select m from (select m, d - lag(d) over (partition by m order by d) g from dy) where g > {GAP_DAYS} group by m").df()
    odd[f"no readings for {GAP_DAYS}+ days"] = set(gp.m)
    ov = c.sql(f"""select q.m from q join meta using (m) where q.y * 4 > {OVER} * meta.contract_load group by q.m having count(*) >= {OVER_N}""").df()
    odd[f"above {OVER:.0f}x contract load (taken as kW) {OVER_N}+ times"] = set(ov.m)
    vv = c.sql(f"""select m, avg(((v < {V_LO} or v > {V_HI}) and v > 0)::int) bad, avg((v > {V_HI})::int) hi, avg((v < {V_LO} and v > 0)::int) lo, avg(v) filter (where v > 0) vm from q where v is not null group by m""").df()
    ex = c.sql("select m, sum(x) e, sum(y) i from q group by m").df()
    odd["exports energy (likely rooftop solar)"] = set(ex.m[ex.e > 10])
    odd[f"voltage above {V_HI} V in over 10% of readings"] = set(vv.m[vv.hi > .1]); odd[f"voltage below {V_LO} V in over 10% of readings"] = set(vv.m[vv.lo > .1])
    rep("ODD METERS AND PATTERNS (a person checks each)", {k2: f"{len(v)} meters" for k2, v in odd.items()})
    lowv = vv[vv.bad > .1].merge(meta.reset_index()[["m", "dt_name", "division_description"]], on="m")
    rep("LOW/HIGH VOLTAGE BY TRANSFORMER", {"transformers with 2+ flagged meters": f"{(lowv.groupby('dt_name').size() >= 2).sum()}",
                                               "divisions with flagged meters": f"{lowv.division_description.nunique()}"})

    # ---- recommendations: group, action, effect in kW (from the data, plus the one stated assumption P2_ENROLLED_SHIFT) ----
    rec = []; sh = P2_ENROLLED_SHIFT
    tod = (meta.contract_load > TOD_MIN_KW) & ~meta.tariff_category.str.upper().str.contains("|".join(TOD_EXCLUDED))
    for g in wdrv.index[(wdrv > .01) & ~wdrv.index.str.startswith('Little')]:   # over-represented in the peak window by 1+ point
        ids = seg.index[seg == g]; el = tod.reindex(ids).fillna(False)
        rec.append((g, f"Move use from {a}:00-{b % 24:02d}:00 into solar hours {SOLAR_HOURS[0]:02d}:00-{SOLAR_HOURS[1]:02d}:00: show each consumer their "
                       f"peak-hour share and, if on the ToD tariff, the bill effect (10% less in solar hours, 1.1x at peak)",
                    f"{prof.loc[g, pk].mean() * 100 * sh:.0f} kW off the peak window per 100 consumers who join; {el.sum()} of {len(ids)} are ToD-eligible "
                    f"(contract load above {TOD_MIN_KW} kW, not pumping or farm)"))
    for g in wdrv.index[(wdrv < -.01) & ~wdrv.index.str.startswith('Little')]:
        rec.append((g, "No peak action: below its share in the peak window. Keep its use in solar hours; do not push it into the evening",
                    f"{-wdrv[g]:.1%} under its energy share at {a}:00-{b % 24:02d}:00; {prof.loc[g, sol].sum() / prof.loc[g].sum():.0%} of its energy in solar hours"))
    q95 = c.sql("""select q.m, quantile_cont(q.y * 4, .95) kw, any_value(meta.contract_load) cl from q join meta using (m) group by q.m""").df()
    over = q95[(q95.kw > q95.cl) & q95.m.isin(list(odd[f"above {OVER:.0f}x contract load (taken as kW) {OVER_N}+ times"]))]
    rec.append(("Meters above contract load", "Re-assess connected load and revise the contract",
                f"{(over.kw - over.cl).sum():,.0f} kW used above contract (95th percentile) on {len(over)} meters"))
    rec.append(("Meters with no use or no readings", "Field visit: faulty meter, cut supply or empty premises",
                f"{len(odd['no use for %d+ days in a row' % STOP_DAYS] | odd[f'no readings for {GAP_DAYS}+ days'])} meters to check"))
    hv = vv[vv.hi > .1].merge(meta.reset_index()[["m", "dt_name"]], on="m"); n_dt = hv.groupby("dt_name").size(); n_dt = n_dt[n_dt >= 2]
    rec.append(("High voltage at shared transformers", "Check the transformer tap setting",
                f"{len(n_dt)} transformers, {n_dt.sum()} meters above {V_HI} V more than 10% of the time"))
    exk = ex[ex.e > 10]; days = c.sql("select count(distinct cast(s as date)) from q").fetchall()[0][0]
    rec.append(("Consumers exporting energy", "Confirm net-metering records for rooftop solar",
                f"{len(exk)} meters; {exk.e.sum() / days * 365 / 1000:,.0f} MWh exported per year"))
    rep(f"RECOMMENDATIONS (assumption: a consumer who joins moves {sh:.0%} of peak-hour use into solar hours)", {f"{g}: {act}": eff for g, act, eff in rec})
    pd.DataFrame(rec, columns=["group", "action", "effect"]).to_parquet(out / "recommendations.parquet")

    pd.DataFrame({"m": seg.index, "segment": seg.to_numpy(), "kwh_day": lvl.reindex(seg.index).to_numpy()}).to_parquet(out / "segments.parquet")
    prof.to_parquet(out / "segment_profiles.parquet"); tot.to_parquet(out / "segment_totals.parquet")
    pd.DataFrame([(m, k2) for k2, v in odd.items() for m in v], columns=["m", "problem"]).to_parquet(out / "odd_meters.parquet")
    rep(f"PROCESSING TIME (15-minute data, {len(S):,} meters, Sep 2025 - Sep 2026)", {"read and hourly roll-up": f"{t_load:.0f} s", "everything": f"{time.time() - t0:.0f} s"})
    S.assign(division=meta.division_description.reindex(S.index).str.strip(), tariff=meta.tariff_category.reindex(S.index),
             dt_name=meta.dt_name.reindex(S.index), feeder=meta.feeder_name.reindex(S.index), contract_load=meta.contract_load.reindex(S.index), segment=seg).rename(columns=str).to_parquet(out / "meter_profiles.parquet")
    pm.assign(ratio=[r.kw / fh[fh.mo == r.mo].kw.mean() for r in pm.itertuples()]).to_parquet(out / "monthly_peaks.parquet")
    pd.DataFrame(LOG, columns=["section", "item", "value"]).to_parquet(out / "reports.parquet")


if __name__ == "__main__": main()
