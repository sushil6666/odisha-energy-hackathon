"""P2 scored task: 15-minute imported kWh per meter for a whole month ahead (test = October 2026). Metric: WAPE.
Method: at each month start (cut-off) we summarise every meter's recent history (median and mean per time-of-day slot over
7/28/56 days, weekday shape, level, zero share) and forecast the following month with one gradient-boosting model.
Targets and features are divided by the meter's 28-day mean level; the model is trained with that level as weight, so the
loss equals the absolute error in kWh (what WAPE counts). The power-fail log, released in full for October, gives the share
of each interval spent in an outage. Only scores and counts are printed; data and files made from it stay outside the repo."""
import argparse
import duckdb, numpy as np, pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor
from common.safe import Refused, data_dir, report, safe_main

TEAM = "5DH9-J64H"   # application ref, used as TeamID in file names (organisers have not defined TeamID; assumption)
TRAIN_CUTS = [f"{y}-{m:02d}-01" for y, m in [(2025, 10), (2025, 11), (2025, 12)] + [(2026, k) for k in range(1, 9)]]
SAMPLE = 10          # keep 1 in SAMPLE target rows from each training month
MAX_SPAN_DAYS = 7    # an outage longer than this is taken as a missing restoration record and ignored
RATIOS = ["med28", "mean28", "q25", "q75", "med7", "mean7", "med56", "mean_dow", "lvl7", "lvl1", "lvl56", "max28"]


def root():
    r = data_dir() / "s2" / "statement_2"
    if not r.exists(): raise Refused("Problem 2 data not found under the data folder (s2/statement_2).")
    return r


def connect():
    r = root(); c = duckdb.connect()
    slot = "extract(hour from INTERVAL_END_TIME) * 4 + extract(minute from INTERVAL_END_TIME) // 15"
    dow = "dayofweek(INTERVAL_END_TIME - interval 1 minute)"
    c.sql(f"""create table ls as select METER_CODE m, INTERVAL_END_TIME t, "Int-kWh-I" y, {slot} slot, {dow} dow
              from read_parquet(['{r}/train/meter_load_survey/*.parquet', '{r}/val/meter_load_survey/*.parquet'])""")
    c.sql(f"""create table keys as select METER_CODE m, INTERVAL_END_TIME t, null::double y, {slot} slot, {dow} dow
              from read_parquet('{r}/test/meter_load_survey/*.parquet')""")
    c.sql(f"""create table spans as select m, a, b from (
                select METER_CODE m, EVENT_TIME a, EVENT_CATEGORY k,
                       lead(EVENT_TIME) over w b, lead(EVENT_CATEGORY) over w kb
                from read_parquet(['{r}/train/meter_power_fail_events/*.parquet', '{r}/val/meter_power_fail_events/*.parquet',
                                   '{r}/test/meter_power_fail_events/*.parquet'])
                window w as (partition by METER_CODE order by EVENT_TIME))
              where k = 'Occurrence' and kb = 'Restoration' and b - a <= interval {MAX_SPAN_DAYS} day""")
    c.sql(f"create table meta as select meter_code m, tariff_category, contract_load from '{r}/reference/consumer_details.parquet'")
    # Meter events (Low PF, current unbalance, CT reverse...): times are released for October too. An event usually needs current
    # flowing, so it hints that the meter was drawing power. Occurrences only; counted per 15-minute interval and per meter-day.
    c.sql(f"""create table evt as select METER_CODE m, EVENT_TIME e, MASTER_EVENT_DESCRIPTION k,
                time_bucket(interval 15 minute, EVENT_TIME - interval 1 microsecond) + interval 15 minute t
              from read_parquet(['{r}/train/meter_events/*.parquet', '{r}/val/meter_events/*.parquet', '{r}/test/meter_events/*.parquet'])
              where EVENT_CATEGORY = 'Occurrence'""")
    return c


def month(c, cut, src, sample):
    """Feature rows for the month that starts at `cut`, from history up to `cut` only."""
    end = f"timestamp '{cut}' + interval 1 month"
    keep = f"and hash(m || t::varchar) % {sample} = 0" if sample > 1 else ""
    w = lambda d: f"t > timestamp '{cut}' - interval {d} day"
    return c.sql(f"""
      with h as (select * from ls where {w(56)} and t <= timestamp '{cut}'),
      tg as (select * from {src} where t > timestamp '{cut}' and t <= {end} {keep}),
      p as (select m, slot, median(y) filter ({w(28)}) med28, avg(y) filter ({w(28)}) mean28,
                   quantile_cont(y, .25) filter ({w(28)}) q25, quantile_cont(y, .75) filter ({w(28)}) q75,
                   avg((y = 0)::int) filter ({w(28)}) zero_slot, median(y) filter ({w(7)}) med7, avg(y) filter ({w(7)}) mean7,
                   median(y) med56 from h group by all),
      pw as (select m, dow, slot, avg(y) mean_dow from h where {w(28)} group by all),
      l as (select m, avg(y) filter ({w(28)}) lvl28, avg(y) filter ({w(7)}) lvl7, avg(y) filter ({w(1)}) lvl1, avg(y) lvl56,
                   max(y) filter ({w(28)}) max28, count(*) filter ({w(28)}) n28, avg((y = 0)::int) filter ({w(28)}) zero28 from h group by m),
      o as (select tg.m, tg.t, least(sum(epoch(least(s.b, tg.t) - greatest(s.a, tg.t - interval 15 minute))) / 900.0, 1) f
            from tg join spans s on s.m = tg.m and s.a < tg.t and s.b > tg.t - interval 15 minute group by all),
      ei as (select m, t, count(*) ev_int from evt where t > timestamp '{cut}' and t <= {end} group by all),
      ed as (select m, cast(e as date) d, count(*) ev_day, count(*) filter (where k = 'Low PF') ev_lowpf_day,
                    count(*) filter (where k = 'Current Unbalance') ev_unbal_day
             from evt where e > timestamp '{cut}' and e <= {end} group by all),
      eh as (select m, count(*) / 28.0 ev_rate28 from evt where e > timestamp '{cut}' - interval 28 day and e <= timestamp '{cut}' group by m)
      select tg.m, tg.t, tg.y, tg.slot, tg.dow, epoch(tg.t - timestamp '{cut}') / 86400.0 dh, coalesce(o.f, 0) f,
             p.* exclude (m, slot), pw.mean_dow, l.* exclude (m), meta.tariff_category, meta.contract_load,
             coalesce(ei.ev_int, 0) ev_int, coalesce(ed.ev_day, 0) ev_day, coalesce(ed.ev_lowpf_day, 0) ev_lowpf_day,
             coalesce(ed.ev_unbal_day, 0) ev_unbal_day, coalesce(eh.ev_rate28, 0) ev_rate28
      from tg left join p using (m, slot) left join pw using (m, dow, slot) left join l using (m)
              left join o using (m, t) left join meta using (m) left join ei using (m, t)
              left join ed on ed.m = tg.m and ed.d = cast(tg.t - interval 1 minute as date) left join eh on eh.m = tg.m""").df()


def season_factor(c):
    """Stated assumption: October uses less power than September (post-monsoon). Our only October is 2025, so the factor is
    last year's fleet ratio: kWh per day in Oct 2025 over kWh per day in the matching history window (3-30 Sep 2025)."""
    a, b = c.sql("""select sum(y) filter (where t > timestamp '2025-10-01' and t <= timestamp '2025-11-01') / 31.0,
                           sum(y) filter (where t > timestamp '2025-09-03' and t <= timestamp '2025-10-01') / 28.0 from ls""").fetchall()[0]
    return a / b


def prepare(d, fill_level):
    d = d.copy()
    d["day_out"] = d.groupby([d.m, d.t.dt.floor("D")]).f.transform("sum")   # outage intervals on that meter-day (known from the log)
    d["s"] = d.lvl28.fillna(fill_level).clip(lower=.01)
    for k in RATIOS: d[k] = d[k] / d.s
    d["tariff_category"] = d.tariff_category.astype("category")
    return d


def cols(d): return [k for k in d.columns if k not in ("m", "t", "y", "lvl28")]


def train(c, cuts):
    parts = [month(c, k, "ls", SAMPLE) for k in cuts]; d = pd.concat(parts, ignore_index=True)
    d = d[d.y.notna()]; fill = float(d.lvl28.median()); d = prepare(d, fill)
    m = HistGradientBoostingRegressor(loss="absolute_error", max_iter=500, learning_rate=.06, max_leaf_nodes=63, min_samples_leaf=200,
                                      categorical_features="from_dtype", early_stopping=False, random_state=7)
    m.fit(d[cols(d)], d.y / d.s, sample_weight=d.s)
    return m, fill, list(d.tariff_category.cat.categories), len(d)


def predict(m, d, fill, cats):
    d = prepare(d, fill); d["tariff_category"] = pd.Categorical(d.tariff_category.astype(object), categories=cats)
    return d, np.clip(m.predict(d[cols(d)]) * d.s.to_numpy(), 0, None)


def wape(y, p): return np.abs(y - p).sum() / np.abs(y).sum()


@safe_main
def main():
    a = argparse.ArgumentParser(); a.add_argument("--submit", action="store_true"); args = a.parse_args()
    c = connect()
    if not args.submit:
        m, fill, cats, n = train(c, TRAIN_CUTS)
        ev = month(c, "2026-09-01", "ls", 1); ev, p = predict(m, ev, fill, cats); y = ev.y.to_numpy()
        lag = c.sql("""select e.m, e.t, coalesce(h.y, h2.y, 0) p from ls e left join ls h on h.m = e.m and h.t = e.t - interval 28 day
                       left join ls h2 on h2.m = e.m and h2.t = e.t - interval 56 day
                       where e.t > timestamp '2026-09-01' and e.t <= timestamp '2026-10-01'""").df()
        lag = ev[["m", "t"]].merge(lag, on=["m", "t"], how="left").p.fillna(0).to_numpy()
        med = (ev.med28 * ev.s).fillna(0).to_numpy()
        rows = {"training rows (1 in %d sampled)" % SAMPLE: f"{n:,}", "holdout rows": f"{len(ev):,}",
                "same slot 28 days earlier (organiser-style baseline)": f"{wape(y, lag):.3f}",
                "median of last 28 days per time slot": f"{wape(y, med):.3f}",
                "same x (1 - outage share)": f"{wape(y, med * (1 - ev.f.to_numpy())):.3f}",
                "model": f"{wape(y, p):.3f}", "model MAE kWh": f"{np.abs(y - p).mean():.4f}"}
        report("P2 FORECAST, Sep 2026 holdout (history to 31 Aug), WAPE lower is better", rows)
        wk = ev.dh.to_numpy() // 7
        report("model WAPE by week ahead", {f"week {int(k)+1}": f"{wape(y[wk == k], p[wk == k]):.3f}" for k in np.unique(wk)})
        report("level check: what a whole-month scaling would do on Sep", {"predicted / actual total kWh": f"{p.sum() / y.sum():.3f}",
               **{f"x {k:.2f}": f"{wape(y, p * k):.3f}" for k in (.90, .94, .97, 1.0, 1.03, 1.06)}})
        report("October factor (stated assumption, applied only with --submit)", {"Oct 2025 / 3-30 Sep 2025 kWh per day": f"{season_factor(c):.3f}"})
        return
    m, fill, cats, n = train(c, TRAIN_CUTS + ["2026-09-01"])
    # Half of last year's drop: on Sep, scaling by 0.94 cost +0.016 WAPE while 0.97 cost +0.005, and we have one October only.
    # If October really falls 6%, 0.97 is within ~0.001 of the best; if it does not fall, we lose 0.005 at most.
    te = month(c, "2026-10-01", "keys", 1); te, p = predict(m, te, fill, cats); k = 1 - .5 * (1 - season_factor(c)); p = p * k
    out = pd.DataFrame({"METER_CODE": te.m.to_numpy(), "INTERVAL_END_TIME": te.t.to_numpy(), "pred_kwh_import": p})
    keys = c.sql("select m, t from keys").df()
    bad = []
    if len(out) != len(keys) or out.duplicated(["METER_CODE", "INTERVAL_END_TIME"]).any(): bad.append("row count or duplicate keys")
    if len(out.merge(keys, left_on=["METER_CODE", "INTERVAL_END_TIME"], right_on=["m", "t"])) != len(keys): bad.append("keys differ from test")
    if not np.isfinite(out.pred_kwh_import).all() or (out.pred_kwh_import < 0).any(): bad.append("empty, infinite or negative value")
    if bad: raise Refused("File check failed: " + "; ".join(bad))
    f = data_dir() / "predictions" / f"{TEAM}_S2_predictions.parquet"; f.parent.mkdir(exist_ok=True)
    out.sort_values(["METER_CODE", "INTERVAL_END_TIME"]).to_parquet(f, index=False)
    report("P2 SUBMISSION FILE", {"file": str(f.relative_to(data_dir())), "size": f"{f.stat().st_size/1e6:.1f} MB", "rows": f"{len(out):,}",
                                  "checks": "all passed (keys, values)", "October factor applied": f"{k:.3f}", "predicted total kWh vs Sep actual": "%.3f" % (
                                      out.pred_kwh_import.sum() / c.sql("select sum(y) from ls where t > timestamp '2026-09-01'").fetchall()[0][0]),
                                  "meters with no history": f"{te.lvl28.isna().groupby(te.m).all().sum()}"})


if __name__ == "__main__": main()
