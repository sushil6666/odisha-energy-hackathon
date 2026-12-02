"""Made-up Problem 2 data in the organisers' published schema (README and DATA_DICTIONARY), for the public demo app.
Nothing here is taken or fitted from challenge records: every daily shape, level, share and name below is written by hand.
Writes <synthetic folder>/s2/statement_2/{train,val}/{meter_load_survey,meter_registers}/YYYY-MM.parquet and
reference/consumer_details.parquet. Only to the synthetic folder."""
import numpy as np, pandas as pd
from common.safe import SYNTH, Refused, data_dir, safe_main

HRS = np.arange(24)
def bump(c, w): return np.exp(-.5 * ((HRS - c) / w) ** 2)
def window(a, b): return 1 / (1 + np.exp(-(HRS - a) * 2)) * 1 / (1 + np.exp((HRS - b) * 2))

# group: (count with 15-minute data, extra register-only meters, daily shape, winter kWh/day, summer/winter, Sunday factor, tariffs)
GROUPS = {
    "evening": (70, 700, 1 + .35 * bump(20, 2.5) + .1 * bump(10, 3), 40, 1.05, 1.0, {"GENERAL": .6, "DOMESTIC": .4}),
    "daytime": (50, 450, .35 + bump(12, 3), 22, 1.8, .95, {"GENERAL": .5, "DOMESTIC": .5}),
    "cooling": (25, 220, .6 + .6 * bump(14, 4) + .3 * bump(22, 2), 6, 4.0, 1.0, {"DOMESTIC": .8, "GENERAL": .2}),
    "sunday": (25, 220, .15 + 1.2 * window(10, 17), 14, 2.5, .3, {"GENERAL": .9, "SMALL_IND": .1}),
    "pumping": (20, 250, .2 + 3 * bump(7, 1), 14, 1.1, 1.0, {"WATER_WORKS": .6, "SMALL_IND": .4}),
    "winter": (10, 80, .4 + bump(11, 3), 25, .1, 1.0, {"AGRI_PUMP": .7, "GENERAL": .3}),
    "idle": (10, 80, np.ones(24), .05, 1.0, 1.0, {"DOMESTIC": .5, "GENERAL": .5}),
}
SUMMER_WEIGHT = {1: 0, 2: .2, 3: .6, 4: 1, 5: 1, 6: 1, 7: .6, 8: .5, 9: .5, 10: .35, 11: .1, 12: 0}
DIVISIONS = ["Division North", "Division South", "Division East"]
START, END = pd.Timestamp("2025-09-01"), pd.Timestamp("2026-10-01")


def meters(r):
    rows = []
    for g, (n15, nreg, *_rest) in GROUPS.items():
        tariffs = _rest[-1]
        for i in range(n15 + nreg):
            rows.append({"group": g, "has15": i < n15, "tariff": r.choice(list(tariffs), p=list(tariffs.values())),
                         "scale": float(np.exp(r.normal(0, .45))), "hshift": 0 if g == "pumping" else int(r.integers(-1, 2))})
    m = pd.DataFrame(rows).sample(frac=1, random_state=7).reset_index(drop=True)
    m["meter_code"] = [f"SYN{i:05d}" for i in range(len(m))]
    m["solar"] = r.random(len(m)) < .06
    m["dt"] = [f"DT-{i // 8:03d}" for i in range(len(m))]
    m["division"] = [DIVISIONS[(i // 8) % 3] for i in range(len(m))]
    dts = m.dt.unique(); vbase = dict(zip(dts, np.where(r.random(len(dts)) < .1, 256, np.where(r.random(len(dts)) < .06, 205, r.normal(238, 4, len(dts))))))
    m["vbase"] = m.dt.map(vbase)
    m["stop_day"] = np.where(r.random(len(m)) < .05, r.integers(30, 330, len(m)), -1)   # a spell of 10-20 days with no use
    m["gap_day"] = np.where(r.random(len(m)) < .03, r.integers(30, 330, len(m)), -1)    # 6-10 days with no readings
    m["undersized"] = r.random(len(m)) < .15
    return m


def hourly(m, r, days):
    """kWh per meter, day and hour: shape x level x season x weekday x noise, with outages and no-use spells."""
    H = np.zeros((len(m), len(days), 24), np.float32)
    for j, row in m.iterrows():
        n15, nreg, shape, lvl, su, sun, _t = GROUPS[row.group]
        sh = np.roll(shape, row.hshift); sh = sh / sh.sum()
        season = np.array([1 + (su - 1) * SUMMER_WEIGHT[d.month] for d in days])
        wk = np.where(days.dayofweek == 6, sun, 1.0)
        daily = lvl * row.scale * season * wk * np.exp(r.normal(0, .2, len(days)))
        x = daily[:, None] * sh[None, :] * np.exp(r.normal(0, .25, (len(days), 24)))
        out = r.random(len(days)) < .04
        for di in np.flatnonzero(out):
            h0 = r.integers(0, 22); x[di, h0:h0 + r.integers(1, 4)] = 0
        if row.stop_day >= 0: x[row.stop_day:row.stop_day + r.integers(10, 21)] = 0
        if row.solar: x = np.clip(x - 2.5 * bump(12, 2)[None, :] / bump(12, 2).sum() * 4, 0, None)
        H[j] = x
    return H


def write(folder, name, df):
    folder.mkdir(parents=True, exist_ok=True); df.to_parquet(folder / f"{name}.parquet", index=False)


@safe_main
def main():
    d = data_dir()
    if d != SYNTH.resolve(): raise Refused("The synthetic generator writes only to the synthetic folder.")
    r = np.random.default_rng(11); root = d / "s2" / "statement_2"; m = meters(r)
    write(root / "reference", "consumer_details", pd.DataFrame({
        "contract_account_code": [f"CA{c[3:]}" for c in m.meter_code], "tariff_category": m.tariff, "meter_code": m.meter_code,
        "installation_date": pd.Timestamp("2024-06-01"), "contract_load": 0.0, "section_code_description": m.division + " section",
        "sub_division_description": m.division + " sub-division", "division_description": m.division, "dt_name": m.dt,
        "feeder_name": [f"Feeder {int(x[3:]) // 4:02d}" for x in m.dt]})[m.has15.to_numpy()])
    days = pd.date_range(START, END - pd.Timedelta(days=1)); H = hourly(m, r, days)
    pk = H.max(axis=(1, 2)) * 1.3                           # contract load (kW): above the peak, except undersized ones
    cl = np.round(np.where(m.undersized, pk / 3, pk) + .5, 0)
    det = pd.read_parquet(root / "reference" / "consumer_details.parquet"); det["contract_load"] = cl[m.has15.to_numpy()]
    write(root / "reference", "consumer_details", det)
    cum = np.cumsum(H.sum(2), 1); cumz = [np.cumsum(H[:, :, a:b].sum(2), 1) for a, b in ((0, 8), (8, 16), (16, 18), (18, 24))]
    exp_day = np.where(m.solar, 3.0, 0.0)
    for mo in pd.period_range(START, END - pd.Timedelta(days=1), freq="M"):
        split = "train" if mo < pd.Period("2026-08") else "val"; di = np.flatnonzero(days.to_period("M") == mo)
        # 15-minute rows for meters that have them
        rows = []
        for j in np.flatnonzero(m.has15):
            row = m.iloc[j]; keep = [i for i in di if not (0 <= i - row.gap_day < 8)]
            if not keep: continue
            q = np.repeat(H[j, keep], 4, axis=1) / 4 * np.exp(r.normal(0, .15, (len(keep), 96)))
            t = (days[keep].values[:, None] + (np.arange(1, 97) * np.timedelta64(15, "m"))[None, :]).ravel()
            v = row.vbase + r.normal(0, 4, q.size) - 3 * q.ravel() / max(cl[j], 1)
            e = np.zeros(q.size) if not row.solar else np.tile(np.repeat(bump(12, 2) / bump(12, 2).sum() * exp_day[j], 4) / 4, len(keep))
            single = j % 4 != 0
            rows.append(pd.DataFrame({"METER_CODE": row.meter_code, "INTERVAL_END_TIME": t, "Int-kWh-I": q.ravel().round(3), "Int-kWh-E": e.round(3),
                                      "Vavg": v if single else np.nan, "VR": np.nan if single else v}))
        write(root / split / "meter_load_survey", str(mo), pd.concat(rows, ignore_index=True))
        # daily register snapshots at 00:00 for every meter (reading at the end of the previous day)
        reg = pd.DataFrame({"METER_CODE": np.repeat(m.meter_code.to_numpy(), len(di)),
                            "END_TIME": np.tile(days[di] + pd.Timedelta(days=1), len(m)),
                            "CKWH": (1000 + cum[:, di]).ravel().round(2), "CKWH_E": (np.cumsum(np.tile(exp_day[:, None], (1, len(days))), 1)[:, di]).ravel(),
                            **{f"CKWH_TOD{k + 1}": (250 + cumz[k][:, di]).ravel().round(2) for k in range(4)}})
        reg["CKWH"] = reg[[f"CKWH_TOD{k}" for k in range(1, 5)]].sum(axis=1).round(2)
        md = pd.Series(H[:, di].max(2).ravel()).groupby(np.repeat(np.arange(len(m)), len(di))).cummax().to_numpy()
        reg["KWH_MD"] = md.round(3)
        write(root / split / "meter_registers", str(mo), reg)
    print(f"Synthetic P2 data written: {m.has15.sum()} meters with 15-minute data, {len(m)} register meters, {len(days)} days.")


if __name__ == "__main__": main()
