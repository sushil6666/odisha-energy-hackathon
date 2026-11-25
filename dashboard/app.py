"""Officer desk and peak view. The complaint database is opened read-only; decisions go to separate append-only logs."""
import sys, time; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import duckdb, pandas as pd, plotly.express as px, streamlit as st
from common import auth
from common.safe import SYNTH, data_dir, db_path
from p2 import review
from p6 import engine, feedback, timing
from p6.text import SAFETY_QUESTION, clean

st.set_page_config(page_title="Odisha complaint desk", layout="wide")
st.markdown("<style>[data-testid=stText],[data-testid=stText] *{font-family:'Source Sans Pro','Nirmala UI','Noto Sans Oriya','Kalinga',sans-serif}"
            ".block-container{padding-top:2rem;max-width:1250px}[data-testid=stMetric]{background:#f3f6fa;border-radius:10px;padding:12px 16px}</style>", unsafe_allow_html=True)
SYN = data_dir() == SYNTH.resolve()
NAVY, ORANGE, PALE, RAMP = "#223065", "#DB5E31", "#9db4d3", ["#223065", "#DB5E31", "#2a9d8f", "#8d6cab", "#b08900", "#6b7280", "#9db4d3"]
nice = lambda s: str(s).replace("_", " ").capitalize()


def q(s):
    with duckdb.connect(db_path(), read_only=True) as c: return c.sql(s).df()
def has(t): return len(q(f"select 1 from information_schema.tables where table_name='{t}'")) > 0
def show(f, h=340):
    f.update_layout(height=h, margin=dict(l=10, r=10, t=30, b=10), legend_title_text="", font=dict(size=13)); st.plotly_chart(f, width="stretch")


def sign_in():
    """Real data always needs a sign-in. Made-up data needs one once an account exists."""
    if SYN and not auth.any_users():
        officer = st.sidebar.selectbox("Working as (demo, no sign-in)", ["Officer 1", "Officer 2", "Supervisor"]); return officer, "supervisor" if officer == "Supervisor" else "officer"
    u = st.session_state.get("user"); now = time.time()
    if u and now - u["seen"] < auth.IDLE_SECONDS:
        u["seen"] = now
        st.sidebar.caption(f"Signed in as {u['name']} ({u['role']})")
        if st.sidebar.button("Sign out"): st.session_state.clear(); st.rerun()
        return u["name"], u["role"]
    st.session_state.pop("user", None); st.title("Sign in")
    if not auth.any_users(): st.info("No accounts yet. In your own terminal: `./run.sh user NAME supervisor`"); st.stop()
    with st.form("signin"):
        n, p = st.text_input("Name"), st.text_input("Password", type="password")
        if st.form_submit_button("Sign in", type="primary"):
            role, msg = auth.check(n, p)
            if role: st.session_state.user = dict(name=n, role=role, seen=now); st.rerun()
            st.error(msg)
    st.stop()


officer, role = sign_in(); boss = role == "supervisor"
with st.sidebar:
    st.header("Settings")
    hide = st.checkbox("Hide record details", value=not SYN, help="Keep on for any recording or demo of real data (Terms 8.8).")
    st.caption("Runs on this computer only. Danger alerts go out at once; a person confirms each one. In this prototype, alerts are shown here only.")
st.title("Odisha electricity desk")
if SYN: st.warning("Made-up data. Not real results.")
else: st.error("REAL DATA: do not record, screenshot or share this screen.")
desk, trial, view, proof, peak = st.tabs(["Complaint desk", "Timed trial", "Management view", "Time and cost", "Feeder peak"])
LANES = [("danger", "Danger"), ("unsure", "Needs a person"), ("auto", "Auto-routed")]
RED = {"strong": "Strong alert", "possible": "Possible danger"}


def ticket(r, e):
    with st.container(border=True):
        a, b = st.columns([3, 2], gap="large")
        with a:
            st.markdown("**Ticket**" if hide else f"**{r.complaint_id}** · {r.section} · {r.urban_rural} · {nice(r.channel)} · {r.created_at:%d %b %H:%M}" + (f" · **{r.repeats} repeats merged**" if r.repeats > 1 else ""))
            st.text("(hidden)" if hide else r.text)
            if r.lane == "danger":
                m = f"**{RED[r.alert_level]}, sent at once**" + ("" if hide else f" to {r.alert_office}. Why: {r.danger_why}")
                (st.error if r.alert_level == "strong" else st.warning)(m)
            st.caption(f"Why {nice(r.category).lower()}: {'(hidden)' if hide else r.why} · confidence {r.confidence:.0%}" + ("" if hide or pd.isna(r.due_at) else f" · due {r.due_at:%d %b %H:%M}"))
            if not hide and r.outage_id: st.caption(f"Inside logged outage {r.outage_id}." + (" Kept as its own ticket." if r.lane == "danger" or r.repeats == 1 else ""))
            if r.lane == "unsure" or r.alert_level == "possible":
                with st.expander("Safety question to ask"): st.text(f"{SAFETY_QUESTION[0]}\n{SAFETY_QUESTION[1]}")
        with b, st.form(f"f_{r.complaint_id}", border=False):
            x, y = st.columns(2)
            cat = x.selectbox("Category", e["categories"], e["categories"].index(r.category), format_func=nice, key=f"c_{r.complaint_id}")
            off = y.selectbox("Office", e["offices"], e["offices"].index(r.office) if r.office in e["offices"] else 0, key=f"o_{r.complaint_id}")
            dan = st.checkbox("Danger confirmed (untick to withdraw the alert)" if r.lane == "danger" else "Danger", value=r.lane == "danger", key=f"d_{r.complaint_id}")
            if st.form_submit_button("Save decision", type="primary", width="stretch"):
                feedback.add(complaint_id=r.complaint_id, officer=officer, ai_category=r.category, category=cat, ai_office=r.office, office=off, ai_danger=r.lane == "danger", danger=dan)
                st.rerun()


with desk:
    e = engine.read()
    if e is None or not has("p6_queue"): st.info("Run `./run.sh desk` first.")
    else:
        d = q("select * from p6_queue"); done = feedback.latest(); lead = d[d.is_lead]; todo = lead[~lead.complaint_id.isin(done.index)]
        m = st.columns(5)
        m[0].metric("Danger alerts", int((todo.lane == "danger").sum())); m[1].metric("Strong alerts", int((todo.alert_level == "strong").sum()))
        m[2].metric("Needs a person", int((todo.lane == "unsure").sum())); m[3].metric("Auto-routed", f"{(d.lane == 'auto').mean():.0%}"); m[4].metric("Merged repeats", len(d) - len(lead))
        st.caption(f"Automation threshold: {'none reaches 95%' if e['auto_t'] is None else format(e['auto_t'], '.2f')} (from {e['auto_from']}). Danger tickets are never closed or re-routed without a person.")
        for t, (k, nm) in zip(st.tabs([n for _, n in LANES] + ["Try one", "Audit log"]), LANES + [("try", ""), ("log", "")]):
            with t:
                if k == "try":
                    x, y = st.columns([3, 1]); s = clean(x.text_input("Type a made-up complaint", "sparking from pole near school", key="try_text")); sec = y.selectbox("Section", sorted(d.section.unique()))
                    r = engine.score(e, pd.DataFrame({"text": [s], "section": [sec]})).iloc[0]; z = st.columns(4)
                    z[0].metric("Decision", dict(LANES)[r.lane]); z[1].metric("Category", nice(r.category)); z[2].metric("Office", r.alert_office or r.office); z[3].metric("Confidence", f"{r.confidence:.0%}")
                    (st.error if r.lane == "danger" else st.info)("Why: " + (r.danger_why or r.why))
                elif k == "log":
                    f = feedback.summary(); z = st.columns(5); z[0].metric("Decisions", f["decided"])
                    if f["decided"]:
                        z[1].metric("Category kept", f"{f['category kept']:.0%}"); z[2].metric("Office kept", f"{f['office kept']:.0%}"); z[3].metric("Alerts withdrawn", f["danger alarms dismissed"]); z[4].metric("Danger added", f["danger added by officer"])
                        if not hide and boss: st.dataframe(done.reset_index()[feedback.COLS], hide_index=True)
                    else: st.info("No decisions yet. Save one in the Danger tab.")
                    st.caption("Decisions cannot be edited or deleted; a newer one replaces an older one. `./run.sh desk --learn` retrains with them.")
                else:
                    z = todo[todo.lane == k]
                    z = z.sort_values("danger_score", ascending=False) if k == "danger" else z.sort_values(["due_at", "confidence"], na_position="last") if k == "unsure" else z.sort_values("confidence")
                    st.caption(f"{len(z)} waiting. " + {"danger": "Most likely danger first.", "unsure": "Earliest deadline first.", "auto": "Already sent; spot-check the least sure."}[k])
                    for r in z.head(8).itertuples(): ticket(r, e)

with trial:
    st.markdown("#### Does our suggestion save time?"); st.caption("Tickets alternate: no suggestion, then suggestion. The first four per person are practice. Measures reading and deciding only. Danger tickets are left out.")
    e = engine.read()
    if e is None or not has("p6_queue"): st.info("Run `./run.sh desk` first.")
    elif hide and not SYN: st.info("Turn off Hide record details to run the trial. Never record this screen.")
    else:
        sm = timing.summary(); z = st.columns(2)
        for c, (k, nm) in zip(z, (("without", "Without suggestion"), ("with", "With suggestion"))): c.metric(nm, f"{sm[k]['minutes']:.1f} min, {sm[k]['office_right']:.0%} right office" if k in sm else f"needs {timing.MIN_N} tickets")
        t = st.session_state.get("trial")
        if t is None:
            if st.button("Next ticket", type="primary"):
                r, mode = timing.next_ticket(q("select * from p6_queue"), officer)
                if r is None: st.success("No tickets left.")
                else: st.session_state.trial = dict(r=r.to_dict(), mode=mode, t0=time.time()); st.rerun()
        else:
            r, aid = t["r"], t["mode"] == "with"
            with st.container(border=True): st.text("(hidden)" if hide else r["text"]); st.caption(("" if hide else f"{r['section']} · {r['urban_rural']} · ") + ("with suggestion" if aid else "without suggestion"))
            with st.form("trial_form_" + r["complaint_id"], border=False):
                x, y = st.columns(2); cat = x.selectbox("Category", e["categories"], e["categories"].index(r["category"]) if aid else None, format_func=nice); off = y.selectbox("Office", e["offices"], e["offices"].index(r["office"]) if aid else None)
                if st.form_submit_button("Save", type="primary"):
                    if cat is None or off is None: st.error("Choose both first.")
                    else: timing.add(officer, r["complaint_id"], t["mode"], time.time() - t["t0"], cat, off); st.session_state.trial = None; st.rerun()

with view:
    if not boss: st.info("For supervisors.")
    elif not has("p6_by_section"): st.info("Run `./run.sh desk` first.")
    else:
        a, b = st.columns(2, gap="large"); s = q("select * from p6_by_section"); s["label_category"] = s.label_category.map(nice); mo = q("select * from p6_by_month"); mo["label_category"] = mo.label_category.map(nice)
        with a:
            st.markdown("#### " + "Where complaints come from"); g = s.pivot(index="section", columns="label_category", values="n")
            show(px.imshow(g, color_continuous_scale=["#f3f6fa", NAVY], aspect="auto", labels=dict(x="", y="", color="Complaints")), 420)
        with b:
            st.markdown("#### " + "How they change by month"); show(px.line(mo, x="month", y="n", color="label_category", markers=True, color_discrete_sequence=RAMP, labels={"n": "Complaints", "month": ""}).update_layout(legend=dict(orientation="h", y=-.15)), 420)
        st.caption("Utility's own categories. Groups under 10 and the locked test months are left out.")
        st.markdown("#### " + "Possible single outages"); o = q("select * from p6_outages")
        if hide: st.info(f"{len(o)} groups of three or more outage complaints (details hidden).")
        elif len(o): st.dataframe(o.rename(columns=nice), hide_index=True)
        else: st.info("None found.")
        st.caption("Outage complaints from one section, each within two hours of the next. Groups are matched to the outage log when one is given.")

with proof:
    if not boss: st.info("For supervisors.")
    elif not has("p6_replay"): st.info("Run `./run.sh replay` first.")
    else:
        r = q("select * from p6_replay"); case = st.radio("Staffing assumption", list(r.case.unique()), 1, horizontal=True, format_func=nice); x = r[r.case == case]; w = x[x.complaints_in == "all"].iloc[0]; k2 = q("select * from p6_cost")
        z = st.columns(4); z[0].metric("Average before", f"{w.recorded_mean:.0f} min"); z[1].metric("Average with us", f"{w.ours_mean:.0f} min"); z[2].metric("Slower than before", f"{w.share_slower:.0%}"); z[3].metric("Cost per 1,000", f"₹{k2.rupees.sum():,.0f}")
        st.caption(f"{x.officers.iloc[0]} officer(s) on duty all day, {x.minutes.iloc[0]:.0f} minutes a case (assumed). A wrong office waits the full recorded time. Danger alerts leave at once.")
        g = x.melt("complaints_in", ["recorded_mean", "ours_mean"], "time", "mins"); g["time"] = g.time.map({"recorded_mean": "Recorded", "ours_mean": "Ours"}); g["complaints_in"] = g.complaints_in.map(nice)
        show(px.bar(g, x="mins", y="complaints_in", color="time", barmode="group", orientation="h", color_discrete_map={"Recorded": PALE, "Ours": NAVY}, labels={"mins": "Average minutes to the right office", "complaints_in": ""}), 380)
        t = x[["complaints_in", "n", "recorded_median", "ours_median", "recorded_p90", "ours_p90", "share_slower"]].copy(); t["complaints_in"] = t.complaints_in.map(nice); t["share_slower"] = t.share_slower.map("{:.0%}".format)
        t.columns = ["Complaints", "Count", "Before: typical (min)", "Ours: typical (min)", "Before: slowest tenth", "Ours: slowest tenth", "Slower"]; st.dataframe(t.round(0), hide_index=True)
        k2["rupees"] = k2.rupees.map("₹{:,.2f}".format); k2.columns = ["Cost per 1,000 (assumed rates)", "Rupees"]; st.dataframe(k2, hide_index=True)

with peak:
    if not has("p2_segments"): st.info("Run `./run.sh p2` first.")
    else:
        rv = review.latest(); new = rv.new_name.to_dict(); d = q("select * from p2_segments"); d["segment_id"] = d.segment; d["segment"] = d.segment.map(lambda s: new.get(s) or s)
        t = d.drop_duplicates("segment_id").sort_values("peak_kw", ascending=False); cm = dict(zip(sorted(d.segment.unique()), RAMP))
        if st.session_state.get("t0") is None:
            z = st.columns([2, 1, 1]); z[0].metric("Main peak driver", t.segment.iloc[0]); z[1].metric("Its share of the peak", f"{t.peak_kw.iloc[0] / t.peak_kw.sum():.0%}"); z[2].metric("Meters grouped", int(t.meters.sum()))
        a, b = st.columns(2, gap="large")
        with a: st.markdown("#### " + "Who is on at the feeder peak"); show(px.bar(t[::-1], x="peak_kw", y="segment", orientation="h", color="segment", color_discrete_map=cm, labels={"peak_kw": "kW, ten highest days", "segment": ""}).update_layout(showlegend=False))
        with b:
            st.markdown("#### " + "When each group uses power"); f = px.line(d, x="hr", y="share", color="segment", color_discrete_map=cm, labels={"hr": "Hour of day", "share": "Share of the day's energy"})
            f.add_vrect(18, 23, fillcolor=ORANGE, opacity=.1, line_width=0, annotation_text="Peak", annotation_position="top left"); f.add_vrect(8, 16, fillcolor="#b08900", opacity=.08, line_width=0, annotation_text="Solar", annotation_position="top left"); f.update_yaxes(tickformat=".0%"); f.update_layout(legend=dict(orientation="h", y=-.25)); show(f)
        if has("p2_actions"):
            st.markdown("#### " + "One costed action per group"); st.caption("Sample meters only, one year, after outreach cost. Low / expected / high use the assumed rates. Consumers not on time-of-day rates are never counted.")
            x = q("select * from p2_actions"); tri = lambda p, k=1, u="": [" / ".join(("−" if v < 0 else "") + f"{u}{abs(v*k):,.0f}" for v in (i, j, l)) if pd.notna(j) else "not counted" for i, j, l in zip(x[p + "_low"], x[p + "_expected"], x[p + "_high"])]
            st.dataframe(pd.DataFrame({"Group": x.segment.map(lambda s: new.get(s) or s), "Action": x.action, "Meters": x.meters, "On time-of-day rates": x.eligible.map(lambda v: "under 10" if pd.isna(v) else f"{v:.0f}"), "Worth contacting": x.contacted.map(lambda v: "under 10" if pd.isna(v) else f"{v:.0f}"), "Contact must cost under": x.reach_limit.map(lambda v: "not shown" if pd.isna(v) else f"₹{v:.0f} a year"), "Watts cut": tri("kw", 1000), "Rupees": tri("rupees", 1, "₹"), "Status": x.status.map(nice), "Officer": x.segment.map(lambda s: nice(rv.decision[s]) if s in rv.index else "Not reviewed")}), hide_index=True)
            with st.expander("Officer review: rename a group, approve or reject its action"), st.form("rv"):
                c = st.columns(3); s = c[0].selectbox("Group", sorted(d.segment_id.unique())); n = c[1].text_input("Better name (optional)", max_chars=40); v = c[2].radio("Action", ["approve", "reject"], horizontal=True, format_func=nice)
                if st.form_submit_button("Save review"): review.decide(officer, s, n.strip() or new.get(s) or s, v); st.rerun()
        if has("p2_oddities"):
            with st.expander("Meters to check: possible faults and data gaps"):
                od = q("select * from p2_oddities"); st.caption("Plain rules, not proof. A person checks each meter. Masked IDs only.")
                k = od.groupby(["problem", "why"]).meter_id.nunique().reset_index(); k["meter_id"] = k.meter_id.map(lambda n: str(n) if n >= 10 or (boss and not hide) else "under 10"); st.dataframe(k.rename(columns={"problem": "Problem", "why": "Rule", "meter_id": "Meters"}), hide_index=True)
                if boss and not hide: st.dataframe(od[["meter_id", "problem"]].rename(columns={"meter_id": "Meter", "problem": "Problem"}), hide_index=True, height=240)
                elif not boss: st.caption("Supervisors see the list.")
        with st.expander("Two-minute test: can a new user find the main peak driver?"):
            h = review.tests()
            if len(h): st.caption(f"{len(h)} tests so far: {(h.correct == 1).mean():.0%} correct, typical time {h.seconds.median():.0f} seconds.")
            if st.session_state.get("t0") is None:
                if st.button("Start the clock"): st.session_state.t0 = time.time(); st.rerun()
            else:
                ans = st.radio("Which group drives the peak?", sorted(t.segment), index=None)
                if st.button("Answer", disabled=ans is None):
                    review.timed(officer, time.time() - st.session_state.t0, ans == t.segment.iloc[0]); st.session_state.t0 = None; st.rerun()
