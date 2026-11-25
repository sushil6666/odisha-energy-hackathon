"""Officer reviews of groups and actions, and timed user tests. Append-only, kept beside the data."""
import sqlite3, datetime as dt
import pandas as pd
from common.safe import data_dir


def db():
    c = sqlite3.connect(data_dir() / "p2_review.sqlite", timeout=10)
    c.execute("create table if not exists review (id integer primary key, at text, officer text, segment text, new_name text, decision text)")
    c.execute("create table if not exists usertest (id integer primary key, at text, officer text, seconds real, correct int)")
    for t in ("review", "usertest"):
        for op in ("update", "delete"): c.execute(f"create trigger if not exists no_{op}_{t} before {op} on {t} begin select raise(abort,'append only'); end")
    return c


def now(): return dt.datetime.now().isoformat(timespec="seconds")
def _put(sql, v):
    c = db()
    with c: c.execute(sql, v)
    c.close()
def decide(officer, segment, new_name, decision): _put("insert into review (at,officer,segment,new_name,decision) values (?,?,?,?,?)", [now(), officer, segment, new_name, decision])
def timed(officer, seconds, correct): _put("insert into usertest (at,officer,seconds,correct) values (?,?,?,?)", [now(), officer, float(seconds), int(correct)])
def latest():
    c = db(); d = pd.read_sql("select * from review where id in (select max(id) from review group by segment)", c); c.close(); return d.set_index("segment")
def tests():
    c = db(); d = pd.read_sql("select * from usertest", c); c.close(); return d
