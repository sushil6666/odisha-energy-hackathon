"""Label checking. The utility's label and the AI's guess stay hidden, so they cannot sway you."""
import sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd, streamlit as st
from common.safe import SYNTH, data_dir
from p6 import labels
st.set_page_config(page_title="Label check", layout="centered")
if data_dir() == SYNTH.resolve(): st.warning("Made-up data.")
else: st.error("REAL DATA: do not record, screenshot, copy or share this screen.")
if not labels.sample_path().exists(): st.info("Run `./run.sh label` first."); st.stop()
s = pd.read_parquet(labels.sample_path()); a = labels.answers(); p = labels.progress()
st.progress(p["done"] / p["total"], f"{p['done']} of {p['total']} done · {p['unclear']} unclear · {p['usable random']} of 200 random needed for automation")
if p["your consistency"] is not None: st.caption(f"Same answer when shown twice: {p['your consistency']:.0%}")
done = set(zip(a.complaint_id, a["round"])); todo = s[[k not in done for k in zip(s.complaint_id, s["round"])]]
if len(todo) == 0: st.success("All done. Run `./run.sh desk` to use the labels."); st.stop()
r = todo.iloc[0]; key = f"{r.complaint_id}_{r['round']}"
st.subheader("What is this complaint about?")
with st.container(border=True): st.text(r.text)
with st.form(key, border=False):
    c = st.radio("Category", r.category_list.split("|"), index=None, horizontal=True, key="c" + key)
    d = st.radio("Is anyone in danger? (fallen wire, sparking, fire, shock)", ["No", "Yes"], index=None, horizontal=True, key="d" + key)
    x, y = st.columns(2); save = x.form_submit_button("Save", type="primary", width="stretch"); skip = y.form_submit_button("Cannot read or unclear", width="stretch")
if skip: labels.add(r.complaint_id, r["round"], unclear=True); st.rerun()
if save:
    if c is None or d is None: st.error("Choose a category and danger first, or press unclear.")
    else: labels.add(r.complaint_id, r["round"], c, d == "Yes"); st.rerun()
st.caption("Judge only the words. If danger is possible, choose Yes. Saved at once; close any time and continue later.")
