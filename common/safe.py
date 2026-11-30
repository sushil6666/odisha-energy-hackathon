"""Paths and safety. Default is made-up data; real data is refused inside an AI session."""
import functools, os, sys, traceback
from pathlib import Path

REAL = Path.home() / "odisha-energy-data"
SYNTH = Path.home() / "odisha-energy-synthetic"
REPO = Path(__file__).resolve().parents[1]
AI_ENV = ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT", "CURSOR_TRACE_ID", "CODEX_SANDBOX", "GEMINI_CLI")


class Refused(RuntimeError):
    """Our own message, safe to print: it never holds data."""


def data_dir() -> Path:
    d = Path(os.environ.get("OEH_DATA", SYNTH)).expanduser().resolve()
    if d == REPO or REPO in d.parents:
        raise Refused("Data folder must be outside the repository.")
    synthetic = d == SYNTH.resolve()  # exact folder only, so real data cannot pass as made-up
    # Sushil allowed Claude on real data (30 Nov 2026). Still an explicit opt-in, and output stays aggregates only.
    if not synthetic and any(os.environ.get(k) for k in AI_ENV) and os.environ.get("OEH_AI_OK") != "1":
        raise Refused("Real data is blocked inside an AI session unless OEH_AI_OK=1.")
    return d


def raw(name: str) -> str:
    return str(data_dir() / "raw" / f"{name}.parquet")


def db_path() -> str:
    return str(data_dir() / "oeh.duckdb")


def safe_main(fn):
    """Print error type and code position only, because messages can contain data values."""
    @functools.wraps(fn)
    def run(*a, **k):
        try:
            return fn(*a, **k)
        except Refused as e:
            print(f"REFUSED: {e}")
        except Exception as e:
            ours = [f for f in traceback.extract_tb(e.__traceback__) if str(REPO) in f.filename]
            f = ours[-1] if ours else traceback.extract_tb(e.__traceback__)[-1]
            print(f"FAILED: {type(e).__name__} at {Path(f.filename).name}:{f.lineno} (details hidden on purpose)")
        sys.exit(1)
    return run


def report(title: str, rows: dict):
    """Aggregates only. Groups below 10 are hidden so no single record can show."""
    print(f"\n{title}")
    for k, v in rows.items():
        print(f"  {k:<44} {v}")


def group_score(score, n, digits=3):
    return f"{score:.{digits}f} (n={n})" if n >= 10 else "hidden (n<10)"
