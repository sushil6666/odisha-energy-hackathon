import numpy as np, pandas as pd, pytest
from common import assumptions as A
from p2.actions import build
from p6.replay import officer_finish, ours


def test_danger_jumps_the_queue():  # all wait behind case 0; danger case 2 goes before older case 1
    f = officer_finish(np.array([0., 1, 2]), np.array([False, False, True]), 1, 10); assert list(f) == [10, 30, 20]

def test_two_officers_and_idle_time(): assert list(officer_finish(np.array([0., 0, 100]), np.zeros(3, bool), 2, 5)) == [5, 5, 105]

def test_every_case_served_after_it_arrives():
    r = np.random.default_rng(1); a = np.sort(r.uniform(0, 500, 300)); f = officer_finish(a, r.random(300) < .2, 2, 3); assert (f >= a + 3 - 1e-9).all()

def test_wrong_office_costs_full_recorded_time():
    u = ours([0, 10], ["auto", "auto"], np.array([True, False]), np.array([50., 50]), 1, 3); assert list(u) == [A.MACHINE_MINUTES, A.MACHINE_MINUTES + 50]

def meters(n, tod, kwh=20.): return pd.DataFrame(dict(segment="Steady load", tod_applicable=tod, peak_kwh_day=kwh), index=range(n))

def test_action_arithmetic():
    r = build(meters(20, True, 100.)).iloc[0]; kwh = 20 * 100 * .0025 * 365
    assert r.mwh_expected == pytest.approx(kwh / 1000) and r.kw_expected == pytest.approx(kwh / 365 / 6) and r.rupees_expected == pytest.approx(kwh * 1.8 - 50 * 20)
    assert r.rupees_low < r.rupees_expected < r.rupees_high

def test_no_money_without_time_of_day_rates(): assert pd.isna(build(meters(20, False)).iloc[0].rupees_expected)
def test_small_groups_hidden():
    assert len(build(meters(9, True))) == 0
    r = build(meters(20, [True] * 9 + [False] * 11)).iloc[0]; assert pd.isna(r.rupees_expected) and pd.isna(r.eligible)
def test_loss_is_said_plainly(): assert build(meters(20, True, 1.)).iloc[0].status == "not counted: too few use enough to pay for contact" and build(meters(20, True, 1.)).iloc[0].all_expected < 0
