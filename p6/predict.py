"""Scores a file of unseen complaints, for a hidden test. Writes IDs and answers only, never text.
Usage: ./run.sh predict NAME   reads NAME.parquet or NAME.csv in the data folder, writes predictions/NAME_predictions.csv"""
import sys
import pandas as pd
from common.safe import Refused, data_dir, report, safe_main
from p6 import engine, urgency
from p6.text import clean

OUT = ["complaint_id", "category", "urgency", "office", "danger", "danger_score", "confidence", "automated"]


def predict(e, d, lim):
    need = {"complaint_id", "complaint_text"} - set(d)
    if need: raise Refused("Missing columns: " + ", ".join(sorted(need)))
    d = d.reset_index(drop=True); x = pd.DataFrame(dict(complaint_id=d.complaint_id, text=d.complaint_text.map(clean)))
    x["section"] = d.section if "section" in d else ""; x["urban_rural"] = d.urban_rural if "urban_rural" in d else "any"
    x["created_at"] = pd.to_datetime(d.created_at) if "created_at" in d else pd.NaT
    o = urgency.add(x.join(engine.score(e, x)), lim); o["danger"] = o.lane == "danger"; o["automated"] = o.lane == "auto"
    return o[OUT].round(4)


@safe_main
def main():
    if len(sys.argv) < 2: raise Refused("Give a file name.")
    e = engine.read(); n = sys.argv[1]; root = data_dir().resolve()
    if e is None: raise Refused("Run ./run.sh desk first.")
    f = next((p for p in (root / f"{n}.parquet", root / f"{n}.csv") if p.resolve().is_relative_to(root) and p.exists()), None)
    if f is None: raise Refused("File not found inside the data folder.")
    o = predict(e, pd.read_parquet(f) if f.suffix == ".parquet" else pd.read_csv(f), urgency.limits())
    (root / "predictions").mkdir(exist_ok=True); o.to_csv(root / "predictions" / f"{f.stem}_predictions.csv", index=False)
    report("PREDICTIONS", {"complaints": len(o), "danger": int(o.danger.sum()), "automated": int(o.automated.sum()), "saved in": "predictions folder beside the data"})
if __name__ == "__main__": main()
