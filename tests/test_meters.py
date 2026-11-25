import pandas as pd
from p2.oddities import find
H = pd.date_range("2025-03-01", periods=24 * 60, freq="h"); P = pd.DataFrame(dict(meter_id=["A"], sanctioned_load_kw=[5.0]))
def meter(): return pd.DataFrame(dict(meter_id="A", hour_at=H, kwh=[.5 + .01 * (i % 37) for i in range(len(H))]))
def got(h, b=None):  # a second, healthy meter fixes the period checked
    n = meter().assign(meter_id="B"); return set(find(pd.concat([h, n]), pd.concat([P, P.assign(meter_id="B")]), b).itertuples(index=False, name=None))
def test_healthy_meter_is_not_flagged(): assert got(meter()) == set()
def test_stopped(): h = meter(); h.loc[200:400, "kwh"] = 0.; assert got(h) == {("A", "stopped")}
def test_never_used_is_not_stopped(): h = meter(); h["kwh"] = 0.; assert got(h) == set()
def test_short_absence_is_not_stopped(): h = meter(); h.loc[200:300, "kwh"] = 0.; assert got(h) == set()
def test_stuck(): h = meter(); h.loc[200:230, "kwh"] = .7; assert got(h) == {("A", "stuck")}
def test_gap_does_not_join_runs(): h = meter(); h.loc[200:240, "kwh"] = .7; assert got(h.drop(range(215, 226))) == set()
def test_over_load(): h = meter(); h.loc[[10, 50, 90], "kwh"] = 9.; assert got(h) == {("A", "over load")}
def test_silent_in_middle_and_at_end(): assert got(meter().drop(range(200, 340))) == got(meter().iloc[:-130]) == {("A", "silent")}
def test_bill():
    k = meter(); m = float(k[k.hour_at.dt.month == 3].kwh.sum()); b = lambda f: pd.DataFrame(dict(meter_id=["A"], bill_month=["2025-03"], billed_kwh=[m * f]))
    assert got(k, b(1.1)) == set() and got(k, b(.6)) == {("A", "bill mismatch")}
def test_stopped_survives_lost_readings(): h = meter(); h.loc[200:400, "kwh"] = 0.; assert got(h.drop([230, 270, 310, 350])) == {("A", "stopped")}
def test_tiny_groups_are_refused():
    import numpy as np; from p2.run import choose_k
    r = np.random.default_rng(0); X = np.vstack([r.normal(m, .01, (60, 4)) for m in (0, 1, 2)] + [r.normal(2.4, .01, (3, 4))]); assert choose_k(X, ks=(3, 4))[0] == 3
