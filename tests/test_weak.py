import sqlite3
import numpy as np, pandas as pd, pytest
from common import auth
from common.safe import Refused
from p2.actions import ALL, build, break_even
from p6 import engine, outage, timing
from p6.text import danger_near
from tests.test_desk import rows

def test_one_letter_wrong_is_caught():
    for s in ("sprking from pole", "spaking badly", "live wre fallen", "current marla gai ku", "transformer smke"): assert danger_near(s), s
def test_ordinary_words_are_not_danger():
    for s in ("please speak to me", "spare meter needed", "stock of bulbs", "meter in wire mesh", "hire a lineman", "bill too high", "space near gate"): assert not danger_near(s), s
def test_near_word_never_automated():
    e = engine.fit(rows()); e["auto_t"] = e["office_t"] = 0.0; assert engine.score(e, pd.DataFrame({"text": ["sprking at pole"], "section": ["S1"]})).lane[0] == "danger"

def test_weights():
    assert list(engine.weights(np.array([.5, .01, .01]), np.array([False, False, True]))) == [1.0, engine.DOUBTFUL_WEIGHT, engine.CHECKED_WEIGHT]
def test_unknown_section_still_routed():
    e = engine.fit(rows()); s = engine.score(e, pd.DataFrame({"text": ["no power in village"], "section": ["NEW"]})).iloc[0]; assert s.office in e["offices"] and 0 < s.office_confidence <= 1
def test_office_must_be_sure_too():
    e = engine.fit(rows()); e["auto_t"] = 0.0; e["office_t"] = None; assert engine.score(e, pd.DataFrame({"text": ["bill too high please check"], "section": ["S1"]})).lane[0] == "unsure"

T = pd.Timestamp("2025-01-01 10:00"); m = lambda x: T + pd.Timedelta(minutes=x)
def case():
    d = pd.DataFrame(dict(complaint_id=list("abcde"), section=["S1"] * 4 + ["S2"], created_at=[m(0), m(30), m(40), m(50), m(30)]))
    s = pd.DataFrame(dict(category=["interruption", "interruption", "billing", "interruption", "interruption"], lane=["auto", "auto", "unsure", "danger", "auto"], alert_level=["", "", "", "possible", ""], confidence=[.9, .9, .3, .4, .9], p_outage=[.9, .9, .3, .6, .9]))
    return d, s, pd.DataFrame(dict(outage_id=["X"], section=["S1"], start_at=[m(20)], end_at=[pd.NaT]))
def test_outage_match_joins_group_and_keeps_danger_apart():
    d, s, o = case(); cl, hit = outage.group(d, s, o)
    assert cl["a"] == cl["b"] == cl["c"] == "OX" and cl["d"] != "OX" and cl["e"] != "OX" and hit[3] == "X"
def test_no_log_changes_nothing(): d, s, o = case(); cl, hit = outage.group(d, s, None); assert cl["a"] == cl["b"] != cl["c"] and (hit == "").all()
def test_empty_match(): d, s, o = case(); cl, hit = outage.group(d, s, o.assign(section="S9")); assert cl["a"] == cl["b"] and (hit == "").all()
def test_ended_outage_takes_no_later_call(): d, s, o = case(); assert (outage.match(d, o.assign(end_at=m(25)))[[1, 2, 3]] == "").all()

@pytest.fixture
def users(monkeypatch, tmp_path): monkeypatch.setattr(auth, "data_dir", lambda: tmp_path); auth.add("A", "officer", "a-long-password"); return tmp_path
def test_sign_in_and_lock(users):
    assert auth.check("A", "a-long-password")[0] == "officer"; assert auth.check("B", "x")[1] == auth.check("A", "x")[1]
    for _ in range(4): auth.check("A", "x"); auth.check("B", "x")
    assert auth.check("B", "x")[1].startswith("Too many")
    assert auth.check("A", "a-long-password")[0] is None and auth.check("A", "a-long-password", now=__import__("time").time() + 901)[0] == "officer"
def test_password_not_stored(users):
    assert b"a-long-password" not in (users / "users.sqlite").read_bytes() and (users / "users.sqlite").stat().st_mode & 0o77 == 0
    with pytest.raises(Refused): auth.add("C", "officer", "short")
    with pytest.raises(Refused): auth.add("C", "boss", "a-long-password")
    auth.check("A", "x")
    with pytest.raises(sqlite3.DatabaseError): auth.db().execute("delete from signin")
def test_service_key_private(users): assert auth.service_key() == auth.service_key() and (users / "service.key").stat().st_mode & 0o77 == 0

def test_trial_alternates_and_hides_early_numbers(monkeypatch, tmp_path):
    monkeypatch.setattr(timing, "data_dir", lambda: tmp_path); q = pd.DataFrame(dict(complaint_id=[f"C{i}" for i in range(60)], lane=["auto"] * 59 + ["danger"])); seen = []
    for i in range(50):
        r, mode = timing.next_ticket(q, "O"); seen.append(r.complaint_id); assert mode == ("without", "with")[i % 2] and r.lane != "danger"
        timing.add("O", r.complaint_id, mode, 60 if mode == "without" else 30, "c", "o")
        if i == 30: assert timing.summary(pd.DataFrame(dict(complaint_id=seen, final_office="o"))) == {}
    s = timing.summary(pd.DataFrame(dict(complaint_id=seen, final_office="o"))); assert len(set(seen)) == 50 and s["with"]["minutes"] == .5 and s["without"]["n"] == 23

def meters(seg, n, pick, use, tod=True): return pd.DataFrame(dict(segment=seg, tod_applicable=tod, pick_kwh_day=pick, peak_kwh_day=use), index=[f"{seg}{i}" for i in range(n)])
def test_contacts_chosen_on_one_half_and_counted_on_the_other():
    b = break_even(); r = build(pd.concat([meters("Steady load", 10, b + 1, 5.), meters("Steady load", 10, 1., 500.)])).iloc[0]
    assert r.contacted == 10 and r.rupees_expected < 0   # chosen well earlier, but used little later: the loss is shown
def test_total_hidden_when_it_would_reveal_a_small_group():
    b = break_even(); d = build(pd.concat([meters("Steady load", 20, b + 1, b + 1), meters("Daytime", 6, b + 1, b + 1), meters("Daytime", 14, 1., 1., False)])); assert ALL not in set(d.segment)
def test_total_shown_when_nothing_is_hidden():
    b = break_even(); d = build(pd.concat([meters("Steady load", 20, b + 1, b + 1), meters("Daytime", 20, b + 1, b + 1)])); assert d.iloc[-1].segment == ALL and d.iloc[-1].contacted == 40
