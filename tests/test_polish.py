import json, sqlite3, threading, urllib.request
from http.server import ThreadingHTTPServer
import pandas as pd, pytest
from p6 import engine, predict, service, urgency
from p2 import review
from p6.text import clean
from tests.test_desk import rows

LIM = {("interruption", "urban"): 6.0, ("interruption", "rural"): 24.0, ("billing", "any"): 720.0}

@pytest.fixture(scope="module")
def e(): return engine.fit(rows())

def test_due_time_and_urgency():
    o = pd.DataFrame(dict(category=["interruption", "billing", "voltage", "billing"], urban_rural=["urban", "rural", "rural", "rural"], lane=["unsure", "auto", "auto", "danger"], created_at=pd.Timestamp("2025-01-01")))
    u = urgency.add(o, LIM); assert list(u.urgency) == ["Due in a day", "Normal", "No limit given", "Danger"] and u.due_at[0] == pd.Timestamp("2025-01-01 06:00") and pd.isna(u.due_at[2])

def test_predictions_hold_no_text(e):
    o = predict.predict(e, pd.DataFrame(dict(complaint_id=["x"], complaint_text=["live wire fallen"])), LIM); assert list(o) == predict.OUT and o.danger[0] and not o.automated[0] and "wire" not in o.to_csv()

def test_service_answers_and_never_echoes(e):
    s, a = service.handle(e, LIM, json.dumps({"complaints": [{"complaint_id": "1", "complaint_text": "sparking"}]})); assert s == 200 and a["results"][0]["danger"]
    for b in ("SECRET", '{"complaints": "SECRET"}', '{"complaints": [{"complaint_text": "SECRET"}]}', '{"complaints": []}', '{"complaints": ["SECRET"]}'):
        s, a = service.handle(e, LIM, b); assert s in (400, 500) and "SECRET" not in json.dumps(a)

def test_service_over_http_blocks_web_pages(e):
    h = ThreadingHTTPServer(("127.0.0.1", 0), service.handler(e, LIM, 'k')); threading.Thread(target=h.serve_forever, daemon=True).start(); u = f"http://127.0.0.1:{h.server_port}"
    b = json.dumps({"complaints": [{"complaint_id": "1", "complaint_text": "bill too high"}]}).encode()
    assert json.load(urllib.request.urlopen(urllib.request.Request(u + "/score", b, {"X-Key": "k"})))["results"][0]["category"] == "billing"
    for head in ({}, {"X-Key": "wrong"}, {"X-Key": "k", "Origin": "http://evil.example"}, {"X-Key": "k", "Host": "evil.example"}):
        with pytest.raises(urllib.error.HTTPError): urllib.request.urlopen(urllib.request.Request(u + "/score", b, head))
    h.shutdown()

def test_management_view_leaves_out_locked_months():
    from pathlib import Path
    t = (Path(__file__).resolve().parents[1] / "p6" / "desk.py").read_text(); assert 'isin(["train", "valid"])' in t

def test_strong_alert_for_keyword(e): assert engine.score(e, pd.DataFrame({"text": ["sparking"], "section": ["S1"]})).alert_level[0] == "strong"
def test_reasons_skip_filler(e): assert not {"please", "near", "in"} & set(engine.words(e["m"], "bill too high please check", "billing"))

PII = {"my name is ramesh sahu bill high": "ramesh", "call 9876543210": "9876543210", "ph 98765-43210 now": "43210", "+91 9876543210": "98765", "consumer no 102030405060": "102030", "mail a.b@c.in": "a.b@c", "ମୋ ନମ୍ବର ୯୮୭୬୫୪୩୨୧୦": "9876", "i am sita das no power": "sita"}
def test_personal_details_removed_on_made_up_sample(): assert [k for k, v in PII.items() if v in clean(k)] == []
def test_name_rule_keeps_the_complaint():
    for s in ("this is a fallen wire", "i am facing sparking", "this is not a live wire joke"): assert "<name>" not in clean(s)

def test_review_log_append_only(monkeypatch, tmp_path):
    monkeypatch.setattr(review, "data_dir", lambda: tmp_path); review.decide("o", "A", "B", "approve"); review.decide("o", "A", "C", "reject"); review.timed("o", 40, True)
    assert review.latest().new_name["A"] == "C" and len(review.tests()) == 1
    with pytest.raises(sqlite3.DatabaseError): review.db().execute("delete from review")
