"""Append-only log of what officers decided. Kept beside the data, never in Git. No free text, so no personal details."""
import sqlite3, datetime as dt
import pandas as pd
from common.safe import data_dir

COLS = ["complaint_id", "at", "officer", "ai_category", "category", "ai_office", "office", "ai_danger", "danger"]


def db():
    c = sqlite3.connect(data_dir() / "officer_log.sqlite", timeout=10)
    c.execute("create table if not exists log (id integer primary key, complaint_id text not null, at text not null, officer text not null, ai_category text,"
              " category text not null, ai_office text, office text not null, ai_danger int, danger int not null)")
    for op in ("update", "delete"):  # past decisions cannot be rewritten
        c.execute(f"create trigger if not exists no_{op} before {op} on log begin select raise(abort,'append only'); end")
    return c


def add(**k):
    k["at"] = dt.datetime.now().isoformat(timespec="seconds")
    c = db()
    with c: c.execute(f"insert into log ({','.join(COLS)}) values ({','.join('?' * len(COLS))})", [int(k[x]) if "danger" in x else k[x] for x in COLS])
    c.close()


def latest():
    c = db(); d = pd.read_sql("select * from log where id in (select max(id) from log group by complaint_id)", c); c.close()
    return d.set_index("complaint_id")


def summary():
    d = latest(); n = len(d)
    if n == 0: return {"decided": 0}
    return {"decided": n, "category kept": float((d.category == d.ai_category).mean()), "office kept": float((d.office == d.ai_office).mean()),
            "danger alarms dismissed": int(((d.ai_danger == 1) & (d.danger == 0)).sum()), "danger added by officer": int(((d.ai_danger == 0) & (d.danger == 1)).sum())}
