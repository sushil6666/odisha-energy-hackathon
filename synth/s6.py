"""Made-up Problem 6 complaints in the organisers' published schema, for the public demo of the officer screen.
Nothing is taken or fitted from challenge records: channels, places, categories, mixes, burst sizes and closing times are
written by hand below. Type and sub-type names are the published category labels already used in our code.
Writes <synthetic folder>/s6/statement_6/{train,val,test}/complaints.parquet (test: intake fields only)."""
import numpy as np, pandas as pd
from common.safe import SYNTH, Refused, data_dir, safe_main

SUB = {  # sub-type -> (type, office, median hours to close, share of non-burst complaints)
    "No Power Supply-Individual": ("No Power Supply-Individual", "Section Office", 4, .50),
    "No Power Supply-Area": ("No Power Supply-Area", "Section Office", 6, .04),
    "Low Voltage": ("Supply Issues", "Section Office", 90, .07),
    "High Voltage": ("Supply Issues", "Section Office", 90, .02),
    "Voltage Fluctuation": ("Supply Issues", "Section Office", 70, .04),
    "Meter Faulty": ("Meter Management", "Meter Management Group", 400, .035),
    "Meter Burnt": ("Meter Management", "Meter Management Group", 250, .012),
    "Bill Revision": ("Billing Matters", "Billing Group", 300, .02),
    "Arrears wrong": ("Billing Matters", "Billing Group", 500, .006),
    "Wrong Reading": ("Meter Reading", "Billing Group", 200, .008),
    "Fire/Accident/Hospital Electricity Issue": ("Emergency", "Section Office", 2, .004),
}
# channel -> (share of complaints, multiplier on each type's chance)
CHANNELS = {"Call Centre": (.45, {"No Power Supply-Individual": 1.4, "Billing Matters": .3, "Meter Reading": .3, "Emergency": .15}),
            "Mobile App": (.18, {"Billing Matters": 6.0, "Meter Management": 4.0, "Meter Reading": 6.0, "Emergency": .1}),
            "Website": (.10, {"Billing Matters": 10.0, "Meter Reading": 10.0, "Meter Management": 5.0, "No Power Supply-Individual": .4, "Emergency": 0}),
            "Chat Bot": (.12, {"Emergency": 14.0, "Supply Issues": 2.0}), "WhatsApp": (.08, {"Supply Issues": 4.0, "Emergency": 6.0}),
            "Walk-in": (.04, {"Billing Matters": 12.0, "Meter Management": 8.0, "No Power Supply-Individual": .3, "Emergency": 0}), "SMS": (.03, {"Emergency": .1})}
CATEGORIES = {"DOMESTIC": (.70, {}), "COMMERCIAL": (.18, {"Billing Matters": 3.0}), "INDUSTRIAL": (.04, {"Supply Issues": 4.0, "Meter Management": 3.0}),
              "AGRICULTURE": (.05, {"Supply Issues": 5.0}), "PUBLIC LIGHTING": (.03, {"No Power Supply-Area": 3.0})}
MONSOON = {6: 1.6, 7: 1.8, 8: 1.7, 9: 1.4, 5: 1.3, 10: 1.1}     # more outages in pre-monsoon storms and monsoon
START, END, PER_DAY = pd.Timestamp("2025-04-01"), pd.Timestamp("2026-03-31"), 170


def places(r):
    rows = []
    for c, circ in enumerate(["Circle A", "Circle B"]):
        for dv in range(3):
            div = f"Division {['North', 'South', 'East', 'West', 'Central', 'Coast'][c * 3 + dv]}"
            for sd in range(2):
                for s in range(4):
                    rows.append((circ, div, f"{div} sub-division {sd + 1}", f"Section {len(rows) + 1:02d}", "URBAN" if s < 2 else "RURAL"))
    return pd.DataFrame(rows, columns=["circle_name", "division_name", "sub_division_name", "section_name", "segment_rural_urban"])


def pick(r, d, n):
    k = list(d); p = np.array([d[x][0] for x in k]); return np.array(k)[r.choice(len(k), n, p=p / p.sum())]


@safe_main
def main():
    d = data_dir()
    if d != SYNTH.resolve(): raise Refused("The synthetic generator writes only to the synthetic folder.")
    r = np.random.default_rng(23); P = places(r); subs = list(SUB); base = np.array([SUB[s][3] for s in subs])
    rows = []
    for day in pd.date_range(START, END):
        m = MONSOON.get(day.month, 1.0)
        n = r.poisson(PER_DAY * (0.85 + 0.3 * r.random()) * (1 + .3 * (m - 1)))
        ch, cat = pick(r, CHANNELS, n), pick(r, CATEGORIES, n); pl = P.sample(n, replace=True, random_state=int(r.integers(1e9)))
        hour = np.clip(r.normal(14, 5, n), 0, 23.99)
        for i in range(n):
            w = base.copy()
            for j, s in enumerate(subs):
                t = SUB[s][0]; w[j] *= CHANNELS[ch[i]][1].get(t, 1) * CATEGORIES[cat[i]][1].get(t, 1)
                if t in ("No Power Supply-Individual", "No Power Supply-Area", "Supply Issues"): w[j] *= m
                if t == "Emergency" and (hour[i] >= 18 or hour[i] < 6): w[j] *= 3.0
                if pl.segment_rural_urban.iloc[i] == "RURAL" and t == "Billing Matters": w[j] *= .6
            rows.append((day + pd.Timedelta(hours=float(hour[i])), ch[i], cat[i], *pl.iloc[i].tolist(), subs[r.choice(len(subs), p=w / w.sum())]))
        # area outages: one fault, many calls from one section within about an hour
        for _ in range(r.poisson(2.2 * m)):
            pc = P.iloc[int(r.integers(len(P)))]; t0 = day + pd.Timedelta(hours=float(r.uniform(0, 23)))
            for k in range(int(r.integers(4, 18))):
                rows.append((t0 + pd.Timedelta(minutes=float(r.exponential(20))), pick(r, CHANNELS, 1)[0], pick(r, CATEGORIES, 1)[0], *pc.tolist(),
                             "No Power Supply-Area" if r.random() < .97 else "No Power Supply-Individual"))
    D = pd.DataFrame(rows, columns=["ts", "source", "category", "circle_name", "division_name", "sub_division_name", "section_name",
                                    "segment_rural_urban", "complaint_sub_type"]).sort_values("ts").reset_index(drop=True)
    D["ts"] = D.ts.dt.floor("s"); D["complaint_id"] = [f"SYN6{i:07d}" for i in range(len(D))]
    D["complaint_type"] = D.complaint_sub_type.map(lambda s: SUB[s][0]); D["office_that_resolved_it"] = D.complaint_sub_type.map(lambda s: SUB[s][1])
    med = D.complaint_sub_type.map(lambda s: SUB[s][2]).to_numpy(float)
    rural = np.where(D.segment_rural_urban == "RURAL", 1.6, 1.0)
    hrs = med * rural * np.exp(r.normal(0, .9, len(D)))
    done = D.ts + pd.to_timedelta(hrs, unit="h")
    D["complaint_date"] = D.ts.dt.normalize(); D["complaint_time"] = D.ts.dt.strftime("%H:%M:%S")
    D["complaint_status"] = np.where(r.random(len(D)) < .02, "Cancelled", "Closed")
    D["completion_by_date"] = done.dt.normalize(); D["completion_time"] = done.dt.strftime("%H:%M:%S")
    cols = ["complaint_id", "complaint_date", "complaint_time", "source", "complaint_type", "complaint_sub_type", "complaint_status",
            "completion_by_date", "completion_time", "circle_name", "division_name", "sub_division_name", "section_name", "segment_rural_urban",
            "category", "office_that_resolved_it"]
    test_cols = ["complaint_id", "complaint_date", "complaint_time", "source", "circle_name", "division_name", "sub_division_name",
                 "section_name", "segment_rural_urban", "category"]
    root = d / "s6" / "statement_6"
    for split, a, b, cs in (("train", "2025-04-01", "2025-12-01", cols), ("val", "2025-12-01", "2026-02-01", cols), ("test", "2026-02-01", "2026-04-01", test_cols)):
        part = D[(D.ts >= a) & (D.ts < b)][cs]; (root / split).mkdir(parents=True, exist_ok=True); part.to_parquet(root / split / "complaints.parquet", index=False)
    (d / "tmp").mkdir(exist_ok=True)
    for f in (d / "tmp").glob("p6_intake_features_*.parquet"): f.unlink()   # features must be rebuilt from the new complaints
    print(f"Synthetic P6 complaints written: {len(D):,} over {D.ts.dt.date.nunique()} days, {D.section_name.nunique()} sections.")


if __name__ == "__main__": main()
