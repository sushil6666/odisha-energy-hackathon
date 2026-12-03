"""P2 smart-meter insights for utility staff. Runs on this computer only (Terms 8.5); reads the tables saved by
p2.insights and p2.registers beside the data. First screen answers the jury's task: who drives the peak."""
import re, sys; from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pandas as pd, plotly.express as px, plotly.graph_objects as go, streamlit as st
from common.assumptions import P2_ENROLLED_SHIFT, PEAK_HOURS, SOLAR_HOURS, TOD_EXCLUDED, TOD_MIN_KW
from common.safe import SYNTH, Refused, data_dir

st.set_page_config(page_title="GridSathi · Smart-meter insights", layout="wide")
# Colour follows the group, never its rank (fixed order from the validated reference palette; grey for little use).
COLOURS = {"Large and steady, evening peak": "#257de0", "Daytime use": "#f47230", "Summer cooling": "#00b894",
           "Closed on Sundays": "#f2a600", "Early-morning pumping": "#ee7fac", "Winter-season users": "#008a17"}
PLAIN = {"Large and steady, evening peak": "Big users that run all day and all week; highest in the evening",
         "Daytime use": "Shops, homes and offices busiest around noon, open all week",
         "Summer cooling": "Use rises about 4x in summer: air-conditioning and coolers",
         "Closed on Sundays": "Offices and shops: busy 10:00-17:00 on weekdays, low on Sundays",
         "Early-morning pumping": "Water works and small industry: sharp peak around 07:00",
         "Winter-season users": "Mostly used in winter: seasonal pumps and businesses"}
SHORT = {"Large and steady, evening peak": "Large, steady users", "Early-morning pumping": "Morning pumping"}   # fits the headline box
HOURS = [str(h) for h in range(24)]
A, B = PEAK_HOURS; SA, SB = SOLAR_HOURS
PK = [str(h) for h in range(A, B)]; SOL = [str(h) for h in range(SA, SB)]


def colour(g): return COLOURS.get(g, "#9c9c9c")


SYNTHETIC = data_dir() == SYNTH.resolve()


@st.cache_resource(show_spinner="First start: making up demo data and running the analysis (about 2 minutes)...")
def build_synthetic():
    """Public demo only: made-up data in the published schema, then the same analysis code as on the real data."""
    from synth import s2; from p2 import insights, registers
    s2.main.__wrapped__(); insights.main.__wrapped__(); registers.main.__wrapped__()
    return True


@st.cache_data
def load():
    d = data_dir() / "insights"
    need = ["meter_profiles", "monthly_peaks", "odd_meters", "recommendations", "reports"]
    if not all((d / f"{n}.parquet").exists() for n in need):
        if not SYNTHETIC: raise Refused("Run ./run.sh p2insights first.")
        build_synthetic()
    t = {n: pd.read_parquet(d / f"{n}.parquet") for n in need}
    if SYNTHETIC and "contract_load" not in t["meter_profiles"].columns:      # demo tables from an older version: rebuild once
        build_synthetic(); t = {n: pd.read_parquet(d / f"{n}.parquet") for n in need}
    t["meter_profiles"] = t["meter_profiles"].rename_axis("m").reset_index()
    for n in ("register_segments", "register_dayparts", "register_reports"):
        t[n] = pd.read_parquet(d / f"{n}.parquet") if (d / f"{n}.parquet").exists() else None
    return t


try:
    T = load()
except Refused as e:
    st.error(str(e)); st.stop()
M = T["meter_profiles"]

with st.sidebar:
    st.header("Filters")
    div = st.selectbox("Division", ["All divisions"] + sorted(M.division.dropna().unique()))
    tar = st.selectbox("Tariff", ["All tariffs"] + sorted(M.tariff.dropna().unique()))
    if SYNTHETIC:
        st.caption("Made-up data. The real results are shown live by the team; challenge data never leaves the team's computer.")
    else:
        st.caption("Masked utility data. This app runs only on this computer and is never shared by link.")
F = M[((M.division == div) | (div == "All divisions")) & ((M.tariff == tar) | (tar == "All tariffs"))]
st.title("Who uses power when")
if SYNTHETIC:
    st.info("**Demo on made-up data.** Every number on this page comes from invented meters, written to the utility's published data layout. "
            "The same code runs on the real masked data on the team's own computer.")
st.caption(f"{len(F):,} smart meters with 15-minute readings · average day, Sep 2025 to Jul 2026 · kW = average kWh per hour")
if len(F) < 10:
    st.warning("Fewer than 10 meters match these filters. Widen them to see results."); st.stop()

kw = F.groupby("segment")[HOURS].sum()                 # kW of each group in each hour (sum over meters)
fleet = kw.sum(); peak = int(fleet.idxmax())
energy = kw.sum(axis=1) / fleet.sum(); in_win = kw[PK].sum(axis=1) / fleet[PK].sum()
drv = (in_win - energy).sort_values(ascending=False); top = drv.index[0]          # driver of the OERC peak window

peak_tab, groups_tab, year_tab, check_tab, act_tab, rules_tab, how_tab = st.tabs(
    ["Peak driver", "Consumer groups", "Through the year", "Meters to check", "Actions", "Rules", "How we checked"])

with peak_tab:
    c1, c2, c3 = st.columns(3)
    when = "solar hours" if SA <= peak < SB else "OERC peak hours" if A <= peak < B else "normal hours"
    c1.metric(f"Peak driver, OERC {A}:00-24:00", SHORT.get(top, top), help=f"{top}: main driver of the OERC peak window {A}:00-24:00")
    c1.caption(f"{energy[top]:.0%} of all energy, {in_win[top]:.0%} of peak-window energy")
    el = F[(F.contract_load > TOD_MIN_KW) & ~F.tariff.str.upper().str.contains("|".join(TOD_EXCLUDED))]
    c2.metric("On the ToD tariff (eligible)", f"{len(el):,} of {len(F):,} meters")
    c2.caption(f"Contract load above {TOD_MIN_KW} kW, not pumping or farm; {el[PK].sum().sum() / F[PK].sum().sum():.0%} of peak-window energy")
    c3.metric("Highest hour of the average day", f"{peak:02d}:00 - {(peak + 1) % 24:02d}:00"); c3.caption(f"In {when}; {fleet.max() / fleet.mean():.2f}x the daily average")
    st.markdown(f"**{top}**: {PLAIN.get(top, '')}. They use **{energy[top]:.0%}** of the energy but **{in_win[top]:.0%}** of the energy in OERC peak hours "
                f"({A}:00-{B % 24:02d}:00), more than any other group. Moving part of it into solar hours ({SA:02d}:00-{SB:02d}:00), when Odisha has surplus power "
                f"and the ToD tariff is 10% lower, is the action. Groups busy at midday already use the cheap hours.")
    order = [g for g in COLOURS if g in kw.index] + [g for g in kw.index if g not in COLOURS]
    fig = go.Figure()
    for g in order:
        fig.add_trace(go.Scatter(x=list(range(24)), y=kw.loc[g, HOURS], name=g, stackgroup="one", mode="lines",
                                 line=dict(width=2, color=colour(g)), hovertemplate="%{y:,.0f} kW<extra>" + g + "</extra>"))
    fig.add_vrect(x0=A, x1=23, fillcolor="#666666", opacity=.10, line_width=0, annotation_text="OERC peak hours", annotation_position="top left")
    fig.add_vrect(x0=SA, x1=SB, fillcolor="#f2a600", opacity=.08, line_width=0, annotation_text="Solar hours (surplus, ToD -10%)", annotation_position="top left")
    fig.update_layout(height=420, hovermode="x unified", xaxis=dict(title="Hour of day", tickvals=list(range(0, 24, 2)), ticktext=[f"{h:02d}:00" for h in range(0, 24, 2)]),
                      yaxis=dict(title="kW (all meters in view)"), legend=dict(orientation="h", y=-.25), margin=dict(t=30, l=10, r=10))
    st.plotly_chart(fig, width="stretch")
    s = pd.DataFrame({"Share of all energy": energy, f"Share of peak-hour energy {A}:00-{B % 24:02d}:00": in_win}).loc[order]
    fig2 = go.Figure()
    for col, c in zip(s.columns, ("#9c9c9c", "#257de0")):
        fig2.add_trace(go.Bar(y=s.index, x=s[col], name=col, orientation="h", marker_color=c, hovertemplate="%{x:.0%}<extra>" + col + "</extra>"))
    fig2.update_layout(barmode="group", height=320, xaxis=dict(tickformat=".0%"), yaxis=dict(autorange="reversed"), legend=dict(orientation="h", y=-.2),
                       margin=dict(t=50, l=10, r=10), title=dict(text="A group drives the peak when its peak-hour bar is longer than its energy bar", font=dict(size=13)))
    st.plotly_chart(fig2, width="stretch")

with groups_tab:
    rows = []
    for g in order:
        x = F[F.segment == g]; p = x[HOURS].mean()
        rows.append({"Group": g, "What it is": PLAIN.get(g, "Under 0.5 kWh a day: empty premises or faulty meter"), "Meters": len(x),
                     "kWh per day (typical)": round(x[HOURS].sum(axis=1).median(), 1), "Busiest hour": f"{int(p.astype(float).idxmax()):02d}:00",
                     "Peak / average": round(p.max() / p.mean(), 2) if p.mean() > 0 else None,
                     "Main tariff": x.tariff.value_counts(normalize=True).pipe(lambda v: f"{v.index[0]} {v.iloc[0]:.0%}" if len(v) else "")})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
    sh = F.groupby("segment")[HOURS].mean(); sh = sh.div(sh.mean(axis=1), axis=0)
    fig = go.Figure()
    for g in order:
        if g in COLOURS:
            fig.add_trace(go.Scatter(x=list(range(24)), y=sh.loc[g], name=g, mode="lines", line=dict(width=2, color=colour(g)),
                                     hovertemplate="%{y:.2f}x average<extra>" + g + "</extra>"))
    fig.update_layout(height=380, title=dict(text="Shape of a typical day (1.0 = the group's daily average)", font=dict(size=13)), hovermode="x unified",
                      xaxis=dict(title="Hour of day", tickvals=list(range(0, 24, 2)), ticktext=[f"{h:02d}:00" for h in range(0, 24, 2)]),
                      legend=dict(orientation="h", y=-.25), margin=dict(t=40, l=10, r=10))
    st.plotly_chart(fig, width="stretch")
    if T["register_segments"] is not None:
        r = T["register_segments"].segment.value_counts()
        st.subheader(f"The same groups on all {r.sum():,} meters with daily register readings")
        st.caption("Groups recognised from daily readings alone; checked against the 15-minute groups (see How we checked). Not filtered by division: "
                   "most register meters have no location in the data.")
        fig = go.Figure(go.Bar(x=r.values, y=r.index, orientation="h", marker_color=[colour(g) for g in r.index], hovertemplate="%{x:,} meters<extra></extra>"))
        fig.update_layout(height=300, yaxis=dict(autorange="reversed"), xaxis=dict(title="Meters"), margin=dict(t=10, l=10, r=10))
        st.plotly_chart(fig, width="stretch")

with year_tab:
    p = T["monthly_peaks"]
    fig = go.Figure(go.Bar(x=p.mo, y=p.kw, marker_color="#257de0", text=[f"{h:%H}:00" for h in p.h], textposition="outside",
                           hovertemplate="%{x}: %{y:,.0f} kW at %{text}<extra></extra>"))
    fig.update_layout(height=360, title=dict(text="Highest hour of each month, 15-minute meters (label = time of the peak)", font=dict(size=13)),
                      yaxis=dict(title="kW"), margin=dict(t=40, l=10, r=10))
    st.plotly_chart(fig, width="stretch")
    st.caption("Each month's single highest hour. Midday highs fall in solar hours, when Odisha has surplus power; in winter the high moves towards the evening.")
    if T["register_dayparts"] is not None:
        z = T["register_dayparts"].melt("mo", var_name="part", value_name="kw")
        z["part"] = z.part.map({"night": "00:00-08:00 (normal)", "day": "08:00-18:00 (solar, then normal)", "evening": f"{A}:00-24:00 (OERC peak)"})
        fig = px.line(z, x="mo", y="kw", color="part", markers=True, color_discrete_sequence=["#6a4ce2", "#f47230", "#257de0"])
        fig.update_traces(line=dict(width=2), marker=dict(size=8))
        fig.update_layout(height=360, title=dict(text="Average load by part of the day, all register meters (about 21,000)", font=dict(size=13)),
                          yaxis=dict(title="kW"), xaxis=dict(title=None), legend=dict(orientation="h", y=-.2, title=None), margin=dict(t=40, l=10, r=10))
        st.plotly_chart(fig, width="stretch")

with check_tab:
    o = T["odd_meters"].merge(M[["m", "division", "dt_name", "feeder", "segment"]], on="m", how="left")
    o = o[((o.division == div) | (div == "All divisions"))]
    cnt = o.groupby("problem").m.nunique().sort_values(ascending=False)
    st.caption("Each flag is a reason for a person to look, not a finding of fault.")
    fig = go.Figure(go.Bar(x=cnt.values, y=cnt.index, orientation="h", marker_color="#666666", hovertemplate="%{x} meters<extra></extra>"))
    fig.update_layout(height=280, yaxis=dict(autorange="reversed"), xaxis=dict(title="Meters"), margin=dict(t=10, l=10, r=10))
    st.plotly_chart(fig, width="stretch")
    pick = st.selectbox("Show meters flagged for", list(cnt.index))
    st.dataframe(o[o.problem == pick][["m", "division", "dt_name", "feeder", "segment"]].rename(columns={
        "m": "Meter (masked)", "division": "Division", "dt_name": "Transformer", "feeder": "Feeder", "segment": "Group"}),
        hide_index=True, width="stretch", height=320)
    hv = o[o.problem.str.startswith("voltage above")].groupby("dt_name").m.nunique()
    if len(hv):
        st.markdown(f"**{(hv >= 2).sum()} transformers** have two or more meters with high voltage: check the tap setting there first.")

with act_tab:
    st.caption(f"Effects in kW use one stated assumption: a consumer who joins moves {P2_ENROLLED_SHIFT:.0%} of their peak-hour use into solar hours. "
               "Figures are for all meters, not the filters.")
    st.dataframe(T["recommendations"].rename(columns={"group": "Who", "action": "Action", "effect": "Expected effect"}), hide_index=True, width="stretch")
    st.markdown(f"Rule behind the time-of-day actions: [OERC tariff order FY 2026-27, para 509-510, page 229]"
                f"(https://www.orierc.org/CuteSoft_Client/writereaddata/upload/DISCOM_TARIFF_ORDER_FY_2026-27.pdf#page=229): solar hours 08:00-16:00 "
                f"at 10% less, peak hours 18:00-24:00 at 1.1 times, for smart-metered consumers above 10 kW except irrigation, pumping and agriculture.")

@st.cache_resource(show_spinner="First use: downloading the public OERC documents and building the search index (about a minute)...")
def rules_index():
    from rules import assistant
    return assistant, assistant.load()


with rules_tab:
    st.caption("Finds the passage in public OERC documents that answers your question and cites it. "
               "It shows the regulator's own words; nothing is generated. Always read the linked page before acting.")
    examples = ["Who is eligible for the ToD tariff?", "What are the solar hours?", "Time limit to restore a normal fuse-off in a rural area",
                "Restoration time for a line breakdown in an urban area", "Can industries draw above contract demand during solar hours?"]
    pick = st.selectbox("Example questions", ["(type your own below)"] + examples)
    q = st.text_input("Your question", value="" if pick.startswith("(") else pick, placeholder="e.g. time allowed for a transformer failure in rural areas")
    if q.strip():
        try:
            A_, idx = rules_index()
            res = A_.ask(q, 3, idx)
        except Exception:
            st.error("The public documents could not be downloaded right now. Try again later."); res = []
        if not res: st.info("No matching passage found. Try other words.")
        terms = {w for w in A_.norm(q).split() if len(w) > 3} if res else set()
        vec = idx[1]; idf = dict(zip(vec.get_feature_names_out(), vec.idf_)); stop = vec.get_stop_words() or set()
        toks = lambda x: [t for t in re.findall(r"\w\w+", A_.norm(x)) if t not in stop]
        qt = set(toks(q))
        def focus(t, n=55):
            """The n-word stretch covering the most distinct question words, rare words weighted more, so the answer is not lost in table headers."""
            w = t.split(); hits = [set(toks(x)) & qt for x in w]
            def score(i): got = set().union(*hits[i:i + n]) if hits[i:i + n] else set(); return sum(idf.get(k, 0) for k in got)
            best = max(range(max(len(w) - n, 0) + 1), key=score) if w else 0
            return " ".join(f"**{x}**" if h else x for x, h in zip(w[best:best + n], hits[best:best + n]))
        for r in res:
            text = focus(r["text"])
            where = f"{r['source']}, page {r['page']}" + (f", para {r['para']}" if r["para"] else "")
            st.markdown(f"**[{where}]({r['link']})**" + ("  \n*Older order: the FY 2026-27 order prevails where they differ.*" if r["source"] in A_.OLDER else ""))
            st.markdown(f"> …{text}…")
    st.caption(f"Sources: " + "; ".join(f"[{n}]({u})" for n, (_t, u) in __import__("rules.assistant", fromlist=["SOURCES"]).SOURCES.items()) +
               ". Tested on 15 questions with known answers: the right page is in the top 3 for all 15.")

with how_tab:
    rp = pd.concat([T["reports"], T["register_reports"]]) if T["register_reports"] is not None else T["reports"]
    keep = ["CONSUMER GROUPS", "SAME GROUP", "DO THE GROUPS HOLD", "RECOGNISING", "PROCESSING TIME"]
    for sec in [s for s in rp.section.unique() if any(s.startswith(k) for k in keep)]:
        st.markdown(f"**{sec.capitalize()}**")
        st.dataframe(rp[rp.section == sec][["item", "value"]].rename(columns={"item": "", "value": "Result"}), hide_index=True, width="stretch")
