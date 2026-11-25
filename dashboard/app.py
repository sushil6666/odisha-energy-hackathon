"""Officer screen and peak view. The complaint database is opened read-only; decisions go to a separate log."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb, pandas as pd, plotly.express as px, streamlit as st
from common.safe import SYNTH, data_dir, db_path
from p6 import engine, feedback
from p6.text import clean
st.set_page_config(page_title="Odisha complaint desk", layout="wide")
SYN = data_dir() == SYNTH.resolve()
def q(s):
    with duckdb.connect(db_path(), read_only=True) as c: return c.sql(s).df()
with st.sidebar:
    st.header("Settings")
    officer = st.selectbox("Signed in as", ["Officer 1", "Officer 2", "Supervisor"])
    hide = st.checkbox("Hide record details", value=not SYN, help="Keep on for any recording or demo of real data (Terms 8.8).")
    st.caption("Runs on this computer only. A person decides every danger and unsure case.")
(st.warning("Made-up data. Not real results.") if SYN else st.error("REAL DATA: do not record, screenshot or share this screen."))
desk, peak = st.tabs(["Complaint desk (P6)", "Evening peak (P2)"])
LANES = [("danger", "Danger"), ("unsure", "Needs a person"), ("auto", "Auto-routed")]


def ticket(r, e):
    with st.container(border=True):
        a, b = st.columns([3, 2])
        with a:
            st.markdown("**Ticket**" if hide else f"**{r.complaint_id}** · {r.section} · {r.urban_rural} · {r.channel} · {r.created_at:%d %b %H:%M}" + (f" · **{r.repeats} repeats merged**" if r.repeats > 1 else ""))
            st.text("(hidden)" if hide else r.text)
            if r.lane == "danger": st.error("Why danger: " + ("(hidden)" if hide else r.danger_why))
            st.caption(f"Why {r.category}: {'(hidden)' if hide else r.why} · confidence {r.confidence:.0%}")
        with b, st.form(f"f_{r.complaint_id}", border=False):
            cat = st.selectbox("Category", e["categories"], e["categories"].index(r.category), key=f"c_{r.complaint_id}")
            off = st.selectbox("Office", e["offices"], e["offices"].index(r.office) if r.office in e["offices"] else 0, key=f"o_{r.complaint_id}")
            dan = st.checkbox("Danger confirmed", value=r.lane == "danger", key=f"d_{r.complaint_id}")
            if st.form_submit_button("Save decision"):
                feedback.add(complaint_id=r.complaint_id, officer=officer, ai_category=r.category, category=cat, ai_office=r.office, office=off, ai_danger=r.lane == "danger", danger=dan)
                st.rerun()


with desk:
    e = engine.read()
    if e is None: st.info("Run `./run.sh desk` first.")
    else:
        d = q("select * from p6_queue"); done = feedback.latest(); lead = d[d.is_lead]; todo = lead[~lead.complaint_id.isin(done.index)]
        m = st.columns(4)
        m[0].metric("Danger waiting", int((todo.lane == "danger").sum())); m[1].metric("Needs a person", int((todo.lane == "unsure").sum()))
        m[2].metric("Auto-routed", f"{(d.lane == 'auto').mean():.0%}"); m[3].metric("Complaints merged away", len(d) - len(lead))
        st.caption(f"Automation threshold: {'none reaches 95%' if e['auto_t'] is None else format(e['auto_t'], '.2f')} (from {e['auto_from']}). Danger is never automated.")
        for t, (k, nm) in zip(st.tabs([n for _, n in LANES] + ["Try one", "Audit log"]), LANES + [("try", ""), ("log", "")]):
            with t:
                if k == "try":
                    x = clean(st.text_input("Type a made-up complaint", "sparking from pole near school", key="try_text")); sec = st.selectbox("Section", sorted(d.section.unique()))
                    r = engine.score(e, pd.DataFrame({"text": [x], "section": [sec]})).iloc[0]
                    (st.error if r.lane == "danger" else st.info)(f"{dict(LANES)[r.lane]}: {r.category} → {r.office} ({r.confidence:.0%}). Why: {r.danger_why or r.why}")
                elif k == "log":
                    st.json(feedback.summary()); hide or st.dataframe(done.reset_index()[feedback.COLS] if len(done) else done, hide_index=True)
                    st.caption("Decisions cannot be edited or deleted; a newer decision replaces an older one. `./run.sh desk --learn` retrains with them.")
                else:
                    z = todo[todo.lane == k].sort_values(["danger_score" if k == "danger" else "confidence"], ascending=k != "danger")
                    st.caption(f"{len(z)} waiting. " + ("Most likely danger first." if k == "danger" else "Least sure first." if k == "unsure" else "Already sent; spot-check the least sure."))
                    for r in z.head(8).itertuples(): ticket(r, e)
with peak:
    d = q("select * from p2_segments"); t = d.drop_duplicates("segment").sort_values("peak_kw", ascending=False)
    st.metric("Main peak driver", t.segment.iloc[0], f"{t.peak_kw.iloc[0] / t.peak_kw.sum():.0%} of peak", delta_color="off")
    st.plotly_chart(px.bar(t, x="peak_kw", y="segment", orientation="h", labels={"peak_kw": "kW at feeder peaks", "segment": ""}), width="stretch")
    st.plotly_chart(px.line(d, x="hr", y="share", color="segment", labels={"hr": "Hour", "share": "Share of daily energy"}), width="stretch")
