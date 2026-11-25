"""Speed test: copies the made-up meters many times and times the real dbt cleaning SQL."""
import sys, time, resource
import duckdb
from common.safe import REPO, SYNTH, Refused, data_dir, raw, report, safe_main


@safe_main
def main():
    if data_dir() != SYNTH.resolve(): raise Refused("Speed test uses made-up data only.")
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    big = data_dir() / "tmp" / "volume.parquet"; c = duckdb.connect(); c.execute("set memory_limit='8GB'; set threads=4"); c.execute(f"set temp_directory='{data_dir()}/tmp'")
    c.execute(f"copy (select meter_id || '_' || i as meter_id, read_at, kwh from read_parquet('{raw('p2_readings')}'), range({n}) t(i)) to '{big}' (format parquet)")
    rows = c.execute(f"select count(*) from read_parquet('{big}')").fetchone()[0]
    sql = (REPO / "dbt/models/p2/p2_hourly.sql").read_text().replace("{{ raw('p2_readings') }}", f"read_parquet('{big}')").strip()
    t = time.perf_counter(); c.execute(f"create table h as {sql}"); s = time.perf_counter() - t; mb = big.stat().st_size / 1e6; big.unlink()
    report("SPEED, cleaning step, made-up data", {"readings": f"{rows:,}", "file (MB)": f"{mb:.0f}", "seconds": f"{s:.1f}", "readings per second": f"{rows/s:,.0f}", "memory peak (MB)": f"{resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024:.0f}"})
if __name__ == "__main__": main()
