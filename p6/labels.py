"""Private label checking. Picks training complaints only; answers are append-only and stay beside the data."""
import sqlite3, datetime as dt
import numpy as np, pandas as pd
from common.safe import data_dir, report, safe_main

N = {"random": 250, "likely wrong": 150, "possible danger": 100}; REPEATS = 20
def sample_path(): return data_dir() / "label_sample.parquet"


def db():
    c = sqlite3.connect(data_dir() / "labels.sqlite", timeout=10)
    c.execute("create table if not exists label (id integer primary key, complaint_id text not null, at text not null, round int not null, category text, danger int, unclear int not null)")
    for op in ("update", "delete"): c.execute(f"create trigger if not exists no_{op} before {op} on label begin select raise(abort,'append only'); end")
    return c


def add(complaint_id, round, category=None, danger=None, unclear=False):
    c = db()
    with c: c.execute("insert into label (complaint_id,at,round,category,danger,unclear) values (?,?,?,?,?,?)",
                      [complaint_id, dt.datetime.now().isoformat(timespec="seconds"), int(round), category, None if danger is None else int(danger), int(unclear)])
    c.close()


def answers():
    """Newest answer per complaint and round."""
    c = db(); d = pd.read_sql("select * from label where id in (select max(id) from label group by complaint_id, round)", c); c.close(); return d


def usable():
    """First-round answers that were clear, with the reason each was picked."""
    if not sample_path().exists(): return pd.DataFrame(columns=["category", "danger", "picked"])
    a = answers(); s = pd.read_parquet(sample_path()); s = s[s["round"] == 1].set_index("complaint_id")
    a = a[(a["round"] == 1) & (a.unclear == 0) & a.complaint_id.isin(s.index)].set_index("complaint_id")
    return a[["category", "danger"]].join(s.picked)


def pick(tr, label_prob, danger_prob, keyword, seed=0):
    r = np.random.default_rng(seed); left = pd.Series(True, index=tr.index); out = []
    def take(ix, why):
        left[ix] = False; out.append(pd.DataFrame(dict(complaint_id=tr.complaint_id[ix].values, picked=why, round=1)))
    ix = r.choice(tr.index, min(N["random"], len(tr)), replace=False); take(ix, "random")
    s = pd.Series(danger_prob, tr.index)[left & ~tr.is_danger]; s = s + pd.Series(keyword, tr.index).reindex(s.index).astype(float)
    take(s.sort_values(ascending=False).index[:N["possible danger"]], "possible danger")
    take(pd.Series(label_prob, tr.index)[left].sort_values().index[:N["likely wrong"]], "likely wrong")
    o = pd.concat(out); o = o.iloc[r.permutation(len(o))]
    rep = o[o.picked == "random"].head(REPEATS).assign(round=2)   # seen again at the end, to measure your own consistency
    return pd.concat([o, rep], ignore_index=True)


def progress():
    s = pd.read_parquet(sample_path()); a = answers(); m = s.merge(a, on=["complaint_id", "round"], how="left"); done = m[m.id.notna()]
    w = done.pivot_table(index="complaint_id", columns="round", values=["category", "danger"], aggfunc="first")
    both = w.dropna() if 2 in done["round"].values else w.iloc[:0]
    agree = float(((both["category"][1] == both["category"][2]) & (both["danger"][1] == both["danger"][2])).mean()) if len(both) >= 10 else None
    return {"done": len(done), "total": len(s), "unclear": int(done.unclear.sum()), "usable random": int(((done.picked == "random") & (done["round"] == 1) & (done.unclear == 0)).sum()), "your consistency": agree}


@safe_main
def main():
    from sklearn.model_selection import cross_val_predict
    from p6 import engine
    if sample_path().exists():
        report("LABEL SAMPLE (already made, kept as it is)", progress()); return
    d = engine.load(); tr = d[d.split == "train"].reset_index(drop=True)
    P = cross_val_predict(engine.model(), tr.text, tr.label_category, cv=4, method="predict_proba"); cl = np.unique(tr.label_category)
    lp = P[np.arange(len(tr)), np.searchsorted(cl, tr.label_category)]
    dp = cross_val_predict(engine.model(), tr.text, tr.is_danger, cv=4, method="predict_proba")[:, 1]
    s = pick(tr, lp, dp, tr.text.map(engine.danger_keyword).ne("").values)
    s = s.merge(tr[["complaint_id", "text", "script"]], on="complaint_id"); s["category_list"] = "|".join(cl)
    s.sort_values("round", kind="stable").to_parquet(sample_path(), index=False)
    report("LABEL SAMPLE (training complaints only)", {**s[s["round"] == 1].picked.value_counts().to_dict(), "shown twice": int((s["round"] == 2).sum())})
if __name__ == "__main__": main()
