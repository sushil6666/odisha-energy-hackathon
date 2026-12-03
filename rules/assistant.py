"""Rules assistant: finds the passage in public OERC documents that answers an officer's question and cites it.
Retrieval only: it returns the regulator's own words with document, page and paragraph. Nothing is generated, so it
cannot invent a rule, needs no AI service and sends nothing anywhere. Public documents only (no challenge data);
they are downloaded from their official links into a cache outside the repository, never committed."""
import pickle, re, sys, urllib.request
from pathlib import Path
import numpy as np
from pypdf import PdfReader
from sklearn.feature_extraction.text import TfidfVectorizer

SOURCES = {  # short name -> (title, official link)
    "OERC tariff order FY 2026-27": ("OERC retail supply tariff order for the four DISCOMs, FY 2026-27",
                                     "https://www.orierc.org/CuteSoft_Client/writereaddata/upload/DISCOM_TARIFF_ORDER_FY_2026-27.pdf"),
    "OERC tariff order FY 2025-26": ("OERC retail supply tariff order for the four DISCOMs, FY 2025-26",
                                     "https://www.orierc.org/CuteSoft_Client/writereaddata/upload/DISCOM_TARIFF_ORDER_FY_2025-26.pdf"),
    "Guaranteed standards 2022-23": ("Guaranteed standards of performance, DISCOMs 2022-23 (time limits by complaint type)",
                                     "https://www.tpcentralodisha.com/pdf/customerzone/tariff_regulations/performance/Guaranteed_Standards22_23.pdf"),
}
CACHE = Path.home() / ".cache" / "gridsathi_rules"
WORDS, STEP = 60, 30                      # passage length and overlap, in words
SAME = {r"\btod\b": "tod time of day", r"\bhrs?\b": "hours", r"\bcd\b": "cd contract demand", r"\bdt\b": "dt distribution transformer"}
PARA = re.compile(r"(?:^|\s)(\d{1,3})\.\s+(?=[A-Z(])")


def norm(t):
    """Lower case, split words glued to brackets or colons, fold plurals, expand utility short forms."""
    t = re.sub(r"[()\[\]:;,/]", " ", t.lower())
    for a, b in SAME.items(): t = re.sub(a, b, t)
    return re.sub(r"\b([a-z]{4,}?)(?:es|s)\b", lambda m: m.group(1) if not m.group(0).endswith("ss") else m.group(0), t)


def fetch(name):
    f = CACHE / (re.sub(r"\W+", "_", name) + ".pdf")
    if not f.exists():
        CACHE.mkdir(parents=True, exist_ok=True)
        req = urllib.request.Request(SOURCES[name][1], headers={"User-Agent": "rules-assistant"})
        with urllib.request.urlopen(req, timeout=120) as r: f.write_bytes(r.read())
    return f


def passages():
    out = []
    for name in SOURCES:
        para = None
        for pno, page in enumerate(PdfReader(fetch(name)).pages, 1):
            text = re.sub(r"\s+", " ", page.extract_text() or "").strip()
            marks = [(m.start(1), m.group(1)) for m in PARA.finditer(text)]
            words = text.split(" "); pos = np.cumsum([0] + [len(w) + 1 for w in words])
            for i in range(0, max(len(words) - STEP, 1), STEP):
                chunk = " ".join(words[i:i + WORDS]); here = [p for s, p in marks if s <= pos[min(i + WORDS, len(words))]]
                if here: para = here[-1]
                out.append({"source": name, "page": pno, "para": para, "text": chunk})
    return out


def build():
    P = passages(); vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, stop_words="english", min_df=1)
    X = vec.fit_transform([norm(p["text"]) for p in P])
    CACHE.mkdir(parents=True, exist_ok=True); (CACHE / "index.pkl").write_bytes(pickle.dumps((P, vec, X)))
    return P, vec, X


def load():
    f = CACHE / "index.pkl"
    return pickle.loads(f.read_bytes()) if f.exists() else build()


def ask(q, k=3, index=None):
    P, vec, X = index or load()
    s = (X @ vec.transform([norm(q)]).T).toarray().ravel(); order = np.argsort(-s); out, seen = [], set()
    for i in order:
        key = (P[i]["source"], P[i]["page"])
        if s[i] <= 0 or key in seen: continue
        seen.add(key); out.append({**P[i], "score": float(s[i]), "link": f"{SOURCES[P[i]['source']][1]}#page={P[i]['page']}"})
        if len(out) == k: break
    return out


# Questions with the page(s) that answer them, checked by hand in the documents. Used to measure the assistant.
CHECKS = [
    ("What are the solar hours?", "OERC tariff order FY 2026-27", {35, 229, 241}),
    ("Who is eligible for the ToD tariff?", "OERC tariff order FY 2026-27", {229, 241}),
    ("How much cheaper is the tariff in solar hours and how much higher in peak hours?", "OERC tariff order FY 2026-27", {229, 241}),
    ("Which four hours are peak hours for the generation tariff?", "OERC tariff order FY 2026-27", {229}),
    ("Can industries draw above contract demand during solar hours?", "OERC tariff order FY 2026-27", {35, 229, 241}),
    ("Time limit to restore a normal fuse-off in a rural area", "Guaranteed standards 2022-23", {1}),
    ("Restoration time for a line breakdown in an urban area", "Guaranteed standards 2022-23", {1}),
    ("Time allowed for a distribution transformer failure in rural areas", "Guaranteed standards 2022-23", {1}),
    ("Voltage beyond prescribed limit with no network expansion, how many days?", "Guaranteed standards 2022-23", {1}),
    ("Time to inspect and check a meter after a complaint", "Guaranteed standards 2022-23", {1}),
]


# Written after tuning the passage length on CHECKS, and run once: 5 of 5 found in the top 3.
HELD_OUT = [
    ("Major breakdown restoration time in rural areas", "Guaranteed standards 2022-23", {1}),
    ("Which consumers are excluded from the ToD tariff?", "OERC tariff order FY 2026-27", {229, 241}),
    ("Penalty for overdrawal in peak hours for consumers above 110 kVA", "OERC tariff order FY 2026-27", {229, 241}),
    ("Voltage complaint needing network enhancement up to 11 kV, days allowed", "Guaranteed standards 2022-23", {1}),
    ("Green tariff for selling renewable power to industries in solar hours", "OERC tariff order FY 2026-27", {39}),
]
LATEST = "OERC tariff order FY 2026-27"
OLDER = {"OERC tariff order FY 2025-26"}


def evaluate(index=None):
    index = index or load(); hits = []
    for q, src, pages in CHECKS + HELD_OUT:
        r = ask(q, 3, index); hits.append(any(x["source"] == src and x["page"] in pages for x in r))
    return float(np.mean(hits)), hits


if __name__ == "__main__":
    idx = build(); acc, hits = evaluate(idx)
    print(f"{len(idx[0]):,} passages from {len(SOURCES)} public documents; right page in the top 3 for {sum(hits)} of {len(hits)} test questions ({acc:.0%})")
    for (q, _, _), h in zip(CHECKS + HELD_OUT, hits): print(("  ok   " if h else "  MISS ") + q)
    for q in sys.argv[1:]:
        for r in ask(q): print(f"\n[{r['source']}, page {r['page']}, para {r['para']}] {r['text'][:300]}")
