import re, unicodedata
import numpy as np

NAME = re.compile(r"\b(my name is|i am|this is|mora na|mo na)\s+(?!(?:a|an|the|not|very|in|at|from|calling|facing|having|without|unable)\b)[^\W\d_]+(?:\s+(?!(?:from|and|my|is|at|in|no|calling)\b)[^\W\d_]+)?", re.I)
PHONE = re.compile(r"(?<!\d)(?:\+?91[\s-]?)?[6-9]\d(?:[\s-]?\d){8}(?!\d)")
LONGNUM = re.compile(r"(?<!\d)\d{6,}(?!\d)")
MAIL = re.compile(r"\S+@\S+\.\S+")
ODIA_DIGITS = str.maketrans("୦୧୨୩୪୫୬୭୮୯", "0123456789")


def clean(s: str) -> str:
    """Unicode form, Odia digits, personal numbers, spaces. Danger words are never removed."""
    s = unicodedata.normalize("NFC", str(s or "")).translate(ODIA_DIGITS).replace("‌", "").replace("‍", "").lower()
    s = NAME.sub(r"\1 <name>", s); s = MAIL.sub(" <mail> ", s); s = PHONE.sub(" <phone> ", s); s = LONGNUM.sub(" <num> ", s)
    return re.sub(r"\s+", " ", s).strip()


ROMAN = set("nahi re ru hela helani achi asichi heichi karichi karantu dekhantu deli pura gaan amara bahut bahuta kam kharap loka pathantu jaldi paisa".split())
STOP = ROMAN | set("the a an in on of to is my our at and for from please kindly help check very not no so it this that has have been with near since".split())


def script(s: str) -> str:
    """Rough language tag. Odia in English letters is guessed from common small words."""
    o = len(re.findall(r"[଀-୿]", s)); l = len(re.findall(r"[a-z]", s.lower()))
    return "odia" if o and not l else "mixed script" if o else "odia in english letters" if ROMAN & set(s.lower().split()) else "english"


# Order matters: the first match wins. Extend by hand from your own reading; never paste records here.
RULES = [
    ("safety", ["spark", "fire", "shock", "fallen", "live wire", "wire fell", "smoke", "burn", "got current", "electrocut", "nia ", "nian", "chhindi", "current marila",
                "ନିଆଁ", "ଛିଣ୍ଡି", "ଝୁଲ", "କରେଣ୍ଟ ମାରି"]),
    ("new_connection", ["new connection", "nua connection", "ନୂଆ ସଂଯୋଗ"]),
    ("disconnection", ["reconnect", "disconnect", "ସଂଯୋଗ ହେଲାନି"]),
    ("billing", ["bill", "ବିଲ"]),
    ("metering", ["meter", "ମିଟର"]),
    ("voltage", ["voltage", "ଭୋଲଟେଜ"]),
    ("interruption", ["no power", "no supply", "dark", "light gone", "line nahi", "current nahi", "ନାହିଁ", "ଅନ୍ଧାର"]),
]


def rule(s: str):
    """(category, matched word). The matched word is the plain reason shown to the officer."""
    for c, ws in RULES:
        for w in ws:
            if w in s:
                return c, w.strip()
    return "interruption", ""


def danger_word(s: str) -> bool:
    return any(w in s for w in RULES[0][1])


def clusters(df, gap_minutes=120):
    """Repeat complaints: same section, outage text, next one within the gap. Single records get their own id."""
    out = df[["complaint_id", "section", "created_at", "is_outage"]].sort_values(["section", "created_at"]).copy()
    o = out[out.is_outage]
    new = (o.section != o.section.shift()) | (o.created_at.diff().dt.total_seconds().div(60) > gap_minutes)
    out["cluster"] = out.complaint_id.astype(str)
    out.loc[o.index, "cluster"] = "K" + new.cumsum().astype(str)
    return out.set_index("complaint_id").cluster


def pair_scores(pred, true):
    """Pairwise precision and recall without listing pairs."""
    import pandas as pd
    c2 = lambda s: float((s * (s - 1) / 2).sum())
    d = pd.DataFrame({"p": np.asarray(pred), "t": np.asarray(true)})
    both = c2(d.groupby(["p", "t"]).size())
    return both / max(c2(d.groupby("p").size()), 1), both / max(c2(d.groupby("t").size()), 1)
