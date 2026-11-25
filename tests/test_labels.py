import sqlite3
from pathlib import Path
import numpy as np, pandas as pd, pytest
from common import assumptions as A
from p6 import labels
from p6.replay import ours


@pytest.fixture
def tmp(monkeypatch, tmp_path): monkeypatch.setattr(labels, "data_dir", lambda: tmp_path); return tmp_path

def frame(n=800): return pd.DataFrame(dict(complaint_id=[f"C{i}" for i in range(n)], is_danger=[i % 20 == 0 for i in range(n)], text="t", script="latin"))

def test_pick_sizes_no_overlap_and_repeats():
    d = frame(); r = np.random.default_rng(0); s = labels.pick(d, r.random(800), r.random(800), r.random(800) < .1); a = s[s["round"] == 1]
    assert a.picked.value_counts().to_dict() == labels.N and a.complaint_id.is_unique and (s["round"] == 2).sum() == 20
    assert not d.set_index("complaint_id").is_danger[a[a.picked == "possible danger"].complaint_id].any()

def test_likely_wrong_takes_lowest_label_probability():
    d = frame(); p = np.linspace(0, 1, 800); s = labels.pick(d, p, np.zeros(800), np.zeros(800, bool))
    assert p[[int(c[1:]) for c in s[s.picked == "likely wrong"].complaint_id]].max() < .5

def test_unclear_not_used_second_round_not_used_and_latest_wins(tmp):
    pd.DataFrame(dict(complaint_id=["a", "b", "a"], round=[1, 1, 2], picked="random", text="t", script="latin")).to_parquet(labels.sample_path())
    labels.add("a", 1, "billing", False); labels.add("a", 1, "voltage", True); labels.add("a", 2, "metering", False); labels.add("b", 1, unclear=True)
    u = labels.usable(); assert list(u.index) == ["a"] and u.category["a"] == "voltage" and u.danger["a"] == 1
    with pytest.raises(sqlite3.DatabaseError): labels.db().execute("delete from label")

def test_alert_at_once_helps_only_at_right_office():
    f = lambda ok: list(ours([0.], ["danger"], np.array([True]), np.array([50.]), 1, 3, np.array([ok]))); assert f(True) == [A.MACHINE_MINUTES] and f(False) == [3]

def test_label_screen_hides_other_opinions():
    t = (Path(__file__).resolve().parents[1] / "dashboard" / "label.py").read_text(); assert not any(w in t for w in ("label_category", "picked", "engine", "confidence"))
