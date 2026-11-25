import sqlite3
import numpy as np, pandas as pd, pytest
from p6 import engine, feedback
from p6.text import SAFETY_QUESTION


@pytest.fixture
def tmp(monkeypatch, tmp_path):
    monkeypatch.setattr(feedback, "data_dir", lambda: tmp_path); return tmp_path

def rows(n=240):
    T = [("bill too high please check", "billing", False), ("no power in village", "interruption", False), ("live wire fallen near road", "safety", True), ("pole is sparking badly", "safety", True)]
    r = np.random.default_rng(0); k = r.integers(4, size=n)
    return pd.DataFrame(dict(complaint_id=[f"C{i}" for i in range(n)], text=[T[i][0] + f" w{r.integers(9)}" for i in k], label_category=[T[i][1] for i in k],
        is_danger=[T[i][2] for i in k], checked=True, random_check=True, section="S1", final_office=[("SAFE" if T[i][2] else "OPS") for i in k], split="train"))

def log(cid="C1", **k):
    feedback.add(**{**dict(complaint_id=cid, officer="Officer 1", ai_category="billing", category="metering", ai_office="A", office="B", ai_danger=False, danger=True), **k})

def test_danger_never_automated_even_when_confident():
    e = engine.fit(rows()); e["auto_t"] = 0.0
    s = engine.score(e, pd.DataFrame({"text": ["live wire fallen near road", "sparking", "bill too high please check"], "section": "S1"}))
    assert list(s.lane[:2]) == ["danger", "danger"] and s.lane[2] == "auto"

def test_nothing_automated_without_a_threshold():
    e = engine.fit(rows()); e["auto_t"] = None
    assert engine.score(e, pd.DataFrame({"text": ["bill too high please check"], "section": ["S1"]})).lane[0] == "unsure"

def test_reason_words_come_from_the_complaint():
    e = engine.fit(rows()); t = "bill too high please check"; w = engine.words(e["m"], t, "billing")
    assert w and all(x in t for x in w)

def test_removing_reason_words_lowers_the_score():
    e = engine.fit(rows()); t = "bill too high please check"; i = list(e["m"].classes_).index("billing"); u = t
    for x in engine.words(e["m"], t, "billing"): u = u.replace(x, " ")
    assert e["m"].predict_proba([u])[0][i] < e["m"].predict_proba([t])[0][i]

def test_log_is_append_only_and_latest_wins(tmp):
    log(); log(category="voltage"); assert feedback.latest().category["C1"] == "voltage"
    c = sqlite3.connect(tmp / "officer_log.sqlite")
    for s in ("update log set category='x'", "delete from log"):
        with pytest.raises(sqlite3.DatabaseError): c.execute(s)
    assert c.execute("select count(*) from log").fetchone()[0] == 2

def test_feedback_trains_live_model_only_and_never_test_rows(tmp):
    d = rows(); d.loc[200:219, "split"] = "valid"; d.loc[220:, "split"] = "test"; log("C205"); log("C230")
    live = engine.training_rows(d, True); assert "C205" in set(live.complaint_id) and "C230" not in set(live.complaint_id)
    x = live.set_index("complaint_id").loc["C205"]; assert (x.label_category, x.is_danger, x.final_office) == ("metering", True, "B")
    assert set(engine.training_rows(d).split) == {"train"}

def test_screen_hides_every_record_field():
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from common.safe import data_dir
    if not (data_dir() / "models" / "p6_engine.joblib").exists(): pytest.skip("run ./run.sh desk first")
    a = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "dashboard" / "app.py"), default_timeout=120).run()
    next(c for c in a.checkbox if c.label.startswith("Hide")).set_value(True); a.run()
    ids = [c.key[2:] for c in a.selectbox if str(c.key).startswith("c_")]
    shown = " ".join([m.value for m in a.markdown] + [x.value for x in a.text] + [x.value for x in a.caption] + [x.value for x in a.error] + [x.value for x in a.warning])
    assert not a.exception and ids and not any(i in shown for i in ids) and all(x.value == "(hidden)" or x.value == "\n".join(SAFETY_QUESTION) for x in a.text) and not any("complaint_id" in d.value.columns for d in a.dataframe)

def test_alert_goes_to_the_office_that_handles_danger():
    e = engine.fit(rows()); s = engine.score(e, pd.DataFrame({"text": ["sparking", "bill too high please check"], "section": ["S1", "S1"]}))
    assert s.alert_office[0] == "SAFE" and s.alert_office[1] == ""

def test_threshold_ignores_rows_picked_for_being_hard():
    d = rows(); d["random_check"] = False; assert engine.fit(d)["auto_from"] == "utility labels"
