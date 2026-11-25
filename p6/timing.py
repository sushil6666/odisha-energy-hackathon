"""Timed trial: the same person decides tickets with and without our suggestion. Append-only. Measures reading and deciding, not phone calls."""
import sqlite3, datetime as dt
import duckdb, pandas as pd
from common.safe import data_dir, db_path

MIN_N = 20   # per mode before a time is used anywhere
MAX_SECONDS = 600  # longer means the person walked away


def db():
    c = sqlite3.connect(data_dir() / "timing.sqlite", timeout=10)
    c.execute("create table if not exists trial (id integer primary key, at text, officer text, complaint_id text, mode text, seconds real, category text, office text, learning int)")
    for op in ("update", "delete"): c.execute(f"create trigger if not exists no_{op} before {op} on trial begin select raise(abort,'append only'); end")
    return c


def rows():
    c = db(); d = pd.read_sql("select * from trial", c); c.close(); return d


def add(officer, complaint_id, mode, seconds, category, office):
    c = db(); learning = c.execute("select count(*) from trial where officer=?", [officer]).fetchone()[0] < 4   # first four only teach the screen
    with c: c.execute("insert into trial (at,officer,complaint_id,mode,seconds,category,office,learning) values (?,?,?,?,?,?,?,?)",
                      [dt.datetime.now().isoformat(timespec="seconds"), officer, complaint_id, mode, float(seconds), category, office, int(learning)])
    c.close()


def next_ticket(q, officer):
    """Alternates modes, one ticket per person once. Order is fixed by a hash of the id, so nobody can choose easy ones."""
    r = rows(); mine = r[r.officer == officer]; left = q[(q.lane != "danger") & ~q.complaint_id.isin(mine.complaint_id)]
    if not len(left): return None, None
    k = pd.util.hash_pandas_object(left.complaint_id, index=False).values.argmin()
    return left.iloc[int(k)], ("without", "with")[len(mine) % 2]


def summary(truth=None):
    r = rows(); r = r[(r.learning == 0) & (r.seconds <= MAX_SECONDS)]; out = {}
    if truth is None:
        with duckdb.connect(db_path(), read_only=True) as c: truth = c.sql("select complaint_id, final_office from p6_targets").df()
    r = r.merge(truth, on="complaint_id", how="left")
    for m, g in r.groupby("mode"):
        if len(g) >= MIN_N: out[m] = dict(n=len(g), minutes=float(g.seconds.mean() / 60), median_minutes=float(g.seconds.median() / 60), office_right=float((g.office == g.final_office).mean()))
    return out
