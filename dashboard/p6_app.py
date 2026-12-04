"""P6 officer screen on the intake model. Runs on this computer only (Terms 8.5). Reads the queue built by p6.officer.
Replay (January 2026) shows the true answer beside each prediction; Live (February-March 2026) is the hidden test months.
Decisions go to an append-only log beside the data; it stores choices, never free text."""
import sys; from datetime import datetime; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np, pandas as pd, streamlit as st
from sklearn.metrics import f1_score
from common.safe import SYNTH, Refused, data_dir
from p6.deadline import allowed
from p6.intake import TYPES, office

st.set_page_config(page_title="GridSathi · Complaint desk", layout="wide")
F = data_dir() / "officer"
LOG = F / "decisions.csv"
MODES = {"Replay: January 2026 (answers known)": "replay", "Live: February-March 2026": "live"}


SYNTHETIC = data_dir() == SYNTH.resolve()


@st.cache_resource(show_spinner="First start: making up demo complaints and training the models (about 2 minutes)...")
def build_synthetic():
    """Public demo only: made-up complaints in the published layout, then the same pipeline as on the real data."""
    from synth import s6; from p6 import officer
    s6.main.__wrapped__(); officer.main.__wrapped__(); return True


@st.cache_data
def load():
    fresh = (F / "settings.parquet").exists() and "breach share" in set(pd.read_parquet(F / "settings.parquet").setting)
    if not ((F / "queue.parquet").exists() and fresh):
        if not SYNTHETIC: raise Refused("Run ./run.sh p6officer first.")
        build_synthetic()
    q = pd.read_parquet(F / "queue.parquet"); q["day"] = pd.to_datetime(q.ts).dt.date
    return q, pd.read_parquet(F / "settings.parquet").set_index("setting").value


def log_decision(row, officer, action, chosen_type, chosen_sub):
    rec = pd.DataFrame([{"time": datetime.now().isoformat(timespec="seconds"), "officer": officer, "complaint_id": row.complaint_id, "mode": row["mode"],
                         "action": action, "pred_type": row.pred_type, "pred_sub_type": row.pred_sub_type, "chosen_type": chosen_type,
                         "chosen_sub_type": chosen_sub, "chosen_office": office([chosen_type])[0]}])
    rec.to_csv(LOG, mode="a", header=not LOG.exists(), index=False)


try:
    Q, S = load()
except Refused as e:
    st.error(str(e)); st.stop()

with st.sidebar:
    st.header("Desk")
    officer = st.text_input("Officer", value="Section officer")
    mode = MODES[st.radio("Complaints", list(MODES))]
    M = Q[Q["mode"] == mode]
    days = sorted(M.day.unique()); day = st.selectbox("Day", days, index=0, format_func=lambda d: d.strftime("%a %d %b %Y"))
    div = st.selectbox("Division", ["All"] + sorted(M.division_name.unique()))
    secs = sorted(M[(M.division_name == div) | (div == "All")].section_name.unique())
    sec = st.selectbox("Section", ["All"] + secs)
    if SYNTHETIC:
        st.caption("Made-up complaints. The real results are shown live by the team; challenge data never leaves the team's computer.")
    else:
        st.caption("Masked utility data. Runs on this computer only.")
    st.caption("No complaint text exists in the data: predictions use channel, place, time and how many complaints arrived nearby.")

D = M[(M.day == day) & ((M.division_name == div) | (div == "All")) & ((M.section_name == sec) | (sec == "All"))].sort_values("ts")
st.title("Complaint desk")
if SYNTHETIC:
    st.info("**Demo on made-up complaints.** Every complaint here is invented, written to the utility's published data layout. "
            "The same code runs on the real masked complaints on the team's own computer.")
st.caption(f"{day:%A %d %B %Y} · {len(D):,} complaints · {'replay with known answers' if mode == 'replay' else 'new complaints, answers not known'}")
c = st.columns(5)
c[0].metric("Complaints", f"{len(D):,}")
c[1].metric("Emergency watch list", f"{int(D.watch.sum()):,}"); c[1].caption("Check first; a person decides")
c[2].metric("Needs an officer", f"{int((~D.auto & ~D.watch).sum()):,}")
c[3].metric("Filed automatically", f"{D.auto.mean():.0%}" if len(D) else "0%"); c[3].caption(f"Confidence at least {S['automation threshold']:.2f}")
c[4].metric("Likely to miss deadline", f"{int(D.breach_flag.sum()):,}")

COLS = {"ts": "Time", "complaint_id": "Complaint", "section_name": "Section", "source": "Channel", "pred_type": "Predicted type",
        "confidence": "Confidence", "pred_office": "Office", "expected_hours": "Expected hours", "allowed_hours": "Allowed hours", "breach_flag": "Deadline risk"}


def lane(df, key, sort, extra=()):
    if df.empty: st.info("Nothing here for this day and place."); return None
    df = df.sort_values(sort, ascending=False)
    show = df[[*COLS, *extra]].rename(columns={**COLS, "emergency_score": "Emergency score"})
    ev = st.dataframe(show, hide_index=True, width="stretch", height=min(38 + 35 * len(df), 360), on_select="rerun", selection_mode="single-row", key=key)
    rows = ev.selection.rows if ev and ev.selection else []
    return df.iloc[rows[0]] if rows else None


def card(r):
    st.subheader(f"Complaint {r.complaint_id}")
    a, b = st.columns([3, 2])
    with a:
        st.markdown(f"**{r.pred_type}** → {r.pred_office} · sub-type **{r.pred_sub_type}** · confidence {r.confidence:.0%}")
        st.markdown(f"Received {pd.Timestamp(r.ts):%d %b %H:%M} via {r.source}, {r.section_name} ({r.segment_rural_urban.lower()}), category {r.category}")
        st.markdown("**Why:** " + r.reasons)
        if r.watch: st.error(f"On the emergency watch list (score {r.emergency_score:.3f}). Call back or send the line crew if in doubt.")
        if not np.isnan(r.allowed_hours):
            st.markdown(f"Expected to close in about **{r.expected_hours:.0f} h**; the rule ({r.rule}) allows **{r.allowed_hours:.0f} h**."
                        + (" **Likely to miss the deadline.**" if r.breach_flag else ""))
        if r["mode"] == "replay":
            ok = r.true_type == r.pred_type
            st.markdown(f"Actual: **{r.true_type}** / {r.true_sub_type} {'✓' if ok else '✗'}"
                        + (f" · closed in {r.true_hours:.0f} h" if pd.notna(r.true_hours) else ""))
    with b:
        with st.form(f"f_{r.complaint_id}"):
            t = st.selectbox("Type", TYPES, index=TYPES.index(r.pred_type))
            subs = sorted(Q[Q.pred_type == t].pred_sub_type.unique()) or [r.pred_sub_type]
            s = st.selectbox("Sub-type", subs, index=subs.index(r.pred_sub_type) if r.pred_sub_type in subs else 0)
            go = st.form_submit_button("Save decision (confirm or override)")
        if go:
            act = "confirm" if (t == r.pred_type and s == r.pred_sub_type) else "override"
            log_decision(r, officer, act, t, s); st.success(f"Saved: {act} ({t} / {s} → {office([t])[0]})")


tabs = st.tabs(["Emergency watch list", "Needs an officer", "Filed automatically", "Outage bursts", "Decisions log", "How good is it", "Rules"])
with tabs[0]:
    st.caption(f"Ranked by emergency score. The threshold catches {S['watch recall aim']:.0%} of emergencies (set on December). "
               "Without complaint text a higher catch rate would flag a large share of all complaints.")
    r = lane(D[D.watch], "w", "emergency_score", ("emergency_score",))
    if r is not None: card(r)
with tabs[1]:
    st.caption(f"Not confident enough to file automatically. Ranked by deadline risk; the riskiest {S['breach share']:.0%} are marked as likely to miss the deadline.")
    r = lane(D[~D.auto & ~D.watch], "n", "breach_prob")
    if r is not None: card(r)
with tabs[2]:
    st.caption(f"Filed without a person: confidence at least {S['automation threshold']:.2f}, set on December to keep "
               f"{S['automation aim']:.0%} accuracy. An officer can still open and override any of them.")
    r = lane(D[D.auto], "a", "confidence")
    if r is not None: card(r)
with tabs[3]:
    st.caption("Sections with 3 or more complaints within an hour: likely one fault, not many. Send one crew; tell the callers.")
    bz = D[D.sec_p60 >= 3]
    if bz.empty: st.info("No bursts for this day and place.")
    else:
        g = bz.groupby("section_name").agg(complaints=("complaint_id", "size"), first=("ts", "min"), last=("ts", "max"),
                                           likely=("pred_type", lambda x: x.mode()[0])).sort_values("complaints", ascending=False).reset_index()
        st.dataframe(g.rename(columns={"section_name": "Section", "complaints": "Complaints in bursts", "first": "First", "last": "Last", "likely": "Most likely type"}),
                     hide_index=True, width="stretch")
with tabs[4]:
    if LOG.exists():
        L = pd.read_csv(LOG); st.metric("Decisions saved", f"{len(L):,}", f"{(L.action == 'override').mean():.0%} overrides", delta_color="off")
        st.dataframe(L.iloc[::-1], hide_index=True, width="stretch", height=300)
        st.caption("Overrides become training labels for the next model update.")
    else: st.info("No decisions yet. Confirm or override a complaint from any lane.")
with tabs[5]:
    R = Q[Q["mode"] == "replay"]
    if R.empty: st.info("No replay month in the queue.")
    else:
        ta = allowed(R.true_sub_type, R.segment_rural_urban); tb = (R.true_hours > ta) & ~np.isnan(ta)
        k = st.columns(4)
        k[0].metric("Type macro-F1", f"{f1_score(R.true_type, R.pred_type, average='macro'):.3f}"); k[0].caption("Organiser baseline about 0.29")
        k[1].metric("Filed automatically", f"{R.auto.mean():.1%}"); k[1].caption(f"{(R.pred_type == R.true_type)[R.auto].mean():.1%} of them right")
        e = R.true_type == "Emergency"
        k[2].metric("Emergencies on the watch list", f"{R.watch[e].mean():.0%}"); k[2].caption(f"{e.sum()} emergencies; {R.watch.mean() * 1000:.0f} flags per 1,000")
        k[3].metric("Deadline flags", f"{(tb & R.breach_flag).sum() / max(tb.sum(), 1):.0%} of misses caught"); k[3].caption(f"{(tb & R.breach_flag).sum() / max(R.breach_flag.sum(), 1):.0%} of flags were real misses")
        st.caption(f"January 2026, {len(R):,} complaints. Models learned on April-November 2025; every threshold set on December 2025.")
with tabs[6]:
    from rules.ui import render as rules_render
    rules_render(["Time limit to restore a normal fuse-off in a rural area", "Restoration time for a line breakdown in an urban area",
                  "Time allowed for a distribution transformer failure in rural areas", "Time to inspect and check a meter after a complaint",
                  "Voltage beyond prescribed limit with no network expansion, how many days?"])
