"""Summaries only. Opens the database read-only."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb, plotly.express as px, streamlit as st
from common.safe import SYNTH, data_dir, db_path
from p6.text import clean, danger_word, rule
st.set_page_config(page_title="Odisha energy", layout="wide")
if data_dir() == SYNTH.resolve(): st.warning("Made-up data. Not real results.")
q = lambda s: duckdb.connect(db_path(), read_only=True).sql(s).df()
a, b = st.tabs(["Evening peak (P2)", "Complaint desk (P6)"])
with a:
    d = q("select * from p2_segments"); t = d.drop_duplicates("segment").sort_values("peak_kw", ascending=False)
    st.metric("Main peak driver", t.segment.iloc[0], f"{t.peak_kw.iloc[0] / t.peak_kw.sum():.0%} of peak", delta_color="off")
    st.plotly_chart(px.bar(t, x="peak_kw", y="segment", orientation="h", labels={"peak_kw": "kW at feeder peaks", "segment": ""}), width="stretch")
    st.plotly_chart(px.line(d, x="hr", y="share", color="segment", labels={"hr": "Hour", "share": "Share of daily energy"}), width="stretch")
with b:
    s = clean(st.text_input("Try a made-up complaint", "sparking from pole near school"))
    c, w = rule(s)
    (st.error if danger_word(s) else st.info)(f"{'DANGER: a person must confirm. ' if danger_word(s) else ''}Category: {c}. Reason: {'matched ' + repr(w) if w else 'no keyword matched, send to a person'}")
    st.caption("Keyword baseline only; the trained model is added later.")
    st.dataframe(q("select * from p6_response_summary where complaints >= 10"))
