"""The Rules tab shared by both dashboards: finds the passage in public OERC documents that answers a question and cites it."""
import re
import streamlit as st


@st.cache_resource(show_spinner="First use: downloading the public OERC documents and building the search index (about a minute)...")
def rules_index():
    from rules import assistant
    return assistant, assistant.load()


def render(examples, placeholder="e.g. time allowed for a transformer failure in rural areas"):
    from rules.assistant import SOURCES
    st.caption("Finds the passage in public OERC documents that answers your question and cites it. "
               "It shows the regulator's own words; nothing is generated. Always read the linked page before acting.")
    pick = st.selectbox("Example questions", ["(type your own below)"] + examples)
    q = st.text_input("Your question", value="" if pick.startswith("(") else pick, placeholder=placeholder)
    if q.strip():
        try:
            A_, idx = rules_index()
            res = A_.ask(q, 3, idx)
        except Exception:
            st.error("The public documents could not be downloaded right now. Try again later."); res = []
        if not res: st.info("No matching passage found. Try other words.")
        else:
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
                where = f"{r['source']}, page {r['page']}" + (f", para {r['para']}" if r["para"] else "")
                st.markdown(f"**[{where}]({r['link']})**" + ("  \n*Older order: the FY 2026-27 order prevails where they differ.*" if r["source"] in A_.OLDER else ""))
                st.markdown(f"> …{focus(r['text'])}…")
    st.caption("Sources: " + "; ".join(f"[{n}]({u})" for n, (_t, u) in SOURCES.items()) +
               ". Tested on 15 questions with known answers: the right page is in the top 3 for all 15.")
