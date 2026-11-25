import ast, os, subprocess, sys
from pathlib import Path
import numpy as np, pandas as pd, pytest
from common import safe
from common.metrics import recall_threshold, safe_automation, wilson
from p6.text import clean, clusters, danger_word, pair_scores, rule, script
import p6.engine as r6

REPO = Path(__file__).resolve().parents[1]


def test_real_data_refused_in_ai_session(monkeypatch, tmp_path):
    monkeypatch.setenv("OEH_DATA", str(Path.home() / "odisha-energy-data")); monkeypatch.setenv("CLAUDECODE", "1")
    with pytest.raises(safe.Refused): safe.data_dir()

def test_data_inside_repo_refused(monkeypatch):
    monkeypatch.setenv("OEH_DATA", str(REPO / "data"))
    with pytest.raises(safe.Refused): safe.data_dir()

def test_errors_never_print_values(capsys):
    @safe.safe_main
    def bad(): raise ValueError("SECRET-ROW-VALUE")
    with pytest.raises(SystemExit): bad()
    assert "SECRET" not in capsys.readouterr().out

def test_small_groups_hidden(): assert "hidden" in safe.group_score(.5, 9)

def test_inputs_hold_nothing_known_later():
    banned = {"status", "closed_at", "resolution_remarks", "reopened", "final_office", "first_office", "label_category", "satisfaction"}
    assert not banned & set(r6.INPUTS)

def test_personal_details_removed_and_danger_kept():
    s = clean("Call 98765 43210 or a@b.com, consumer 1234567890123, live wire fallen ୯୮୭୬୫୪୩୨୧୦")
    assert not any(x in s for x in ["98765", "a@b", "123456", "9876543210"]) and danger_word(s)

def test_danger_in_three_styles():
    for s in ["sparking from pole", "tara chhindi rasta re padichi", "ଟ୍ରାନ୍ସଫର୍ମରରେ ନିଆଁ"]: assert rule(clean(s))[0] == "safety"

def test_script(): assert [script(x) for x in ("ବିଲ", "bill too high", "bill ବିଲ", "line nahi gaan re")] == ["odia", "english", "mixed script", "odia in english letters"]

def test_recall_threshold_meets_target():
    y = np.array([1] * 100 + [0] * 100, bool); p = np.r_[np.linspace(.2, 1, 100), np.zeros(100)]
    assert ((p >= recall_threshold(p, y, .97)) & y).sum() >= 97

def test_automation_keeps_floor():
    c = np.linspace(0, 1, 500); ok = c > .4; t = safe_automation(c, ok); assert ok[c >= t].mean() >= .95

def test_wilson_is_honest(): assert wilson(49, 50)[0] < .95

def test_clusters_and_pairs():
    d = pd.DataFrame(dict(complaint_id=["a", "b", "c", "d"], section="S", is_outage=[True, True, True, False],
        created_at=pd.to_datetime(["2025-01-01 10:00", "2025-01-01 10:30", "2025-01-01 20:00", "2025-01-01 10:10"])))
    k = clusters(d); assert k["a"] == k["b"] != k["c"] and k["d"] == "d"; assert pair_scores(["x", "x"], ["1", "1"]) == (1, 1)

def test_gitignore_blocks_data():
    for f in ["data.csv", "p6/x.parquet", "p2/notes.ipynb", "dbt/target/run.sql", "dbt/logs/dbt.log", "dbt/seeds/a.csv", "m.pkl", "p6/model.joblib", "oeh.duckdb", "tests/data.json", "official/NDA.pdf", "signed_NDA.pdf"]:
        assert subprocess.run(["git", "check-ignore", "-q", "--no-index", f], cwd=REPO).returncode == 0, f

def test_code_calls_no_online_service():
    banned = {"requests", "httpx", "openai", "anthropic", "urllib", "google", "huggingface_hub"}
    for f in [*REPO.glob("common/*.py"), *REPO.glob("p*/*.py"), *REPO.glob("synth/*.py"), *REPO.glob("dashboard/*.py")]:
        for n in ast.walk(ast.parse(f.read_text())):
            m = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module or ""] if isinstance(n, ast.ImportFrom) else []
            assert not banned & {x.split(".")[0] for x in m}, f
