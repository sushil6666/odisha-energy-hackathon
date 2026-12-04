#!/usr/bin/env bash
# ./run.sh synth | dbt | p6 [--final] | desk [--learn] | label | predict NAME | service | user NAME ROLE | replay [--final] | p2 [--final] | meters | volume [copies] | test | dashboard | p2insights | p2dash | p2forecast [--submit] | p6officer | p6desk | uicheck [--out DIR] | uicheck6 [--local or --url URL] | all
# Real data: run in your own terminal, not an AI session:  OEH_DATA=~/odisha-energy-data ./run.sh dbt
set -euo pipefail
cd "$(dirname "$0")"
export OEH_DATA="${OEH_DATA:-$HOME/odisha-energy-synthetic}" DBT_SEND_ANONYMOUS_USAGE_STATS=false DO_NOT_TRACK=1 PYTHONPATH="$PWD"
PY="${OEH_PY:-$HOME/venvs/oeh/bin/python}"
guard() { "$PY" -c "from common.safe import safe_main,data_dir
safe_main(data_dir)()"; mkdir -p "$OEH_DATA/tmp"; }
dbt_build() {
  guard
  # Full dbt output can hold data values, so it goes to a private log; only counts are shown.
  if (cd dbt && "$(dirname "$PY")/dbt" --no-use-colors build --project-dir . --profiles-dir . --target-path "$OEH_DATA/dbt_target" --log-path "$OEH_DATA/dbt_logs" "$@" > "$OEH_DATA/dbt_last.txt" 2>&1); then r=passed; else r=FAILED; fi
  echo "dbt $r: $(grep -oE 'PASS=[0-9]+ WARN=[0-9]+ ERROR=[0-9]+ SKIP=[0-9]+' "$OEH_DATA/dbt_last.txt" | tail -1)"
  [ $r = passed ] || { grep -oE '(ERROR creating|FAIL [0-9]+|ERROR) [^.]*(model|test)? ?[A-Za-z0-9_.]+' "$OEH_DATA/dbt_last.txt" | grep -oE '(p2|p6)_[a-z0-9_]+' | sort -u | sed 's/^/  check: /'; return 1; }
}
case "${1:-}" in
  synth) "$PY" -m synth.make;; dbt) shift; dbt_build "$@";;
  desk) shift; guard; "$PY" -m p6.desk "$@";;
  label) guard; "$PY" -m p6.labels; cd dashboard; "$(dirname "$PY")/streamlit" run label.py 2>> "$OEH_DATA/dashboard_errors.log";;
  replay) shift; guard; "$PY" -m p6.replay "$@";;
  predict) shift; guard; "$PY" -m p6.predict "$@";;
  user) shift; guard; "$PY" -m common.auth "$@";;
  service) guard; "$PY" -m p6.service;;
  volume) shift; guard; "$PY" -m p2.volume "$@";;
  meters) guard; "$PY" -m p2.oddities;;
  p6|p2) m=$1; shift; guard; "$PY" -m "$m.run" "$@";;
  test) OEH_DATA="$HOME/odisha-energy-synthetic" "$PY" -m pytest -q tests;;
  p2insights) guard; "$PY" -m p2.insights; "$PY" -m p2.registers;;
  p6officer) guard; "$PY" -m p6.officer;;
  p6desk) guard; cd dashboard; "$(dirname "$PY")/streamlit" run p6_app.py 2>> "$OEH_DATA/dashboard_errors.log";;
  uicheck) shift; "${OEH_UI_PY:-$HOME/venvs/uitest/bin/python}" tests/ui_public_demo.py "$@";;
  uicheck6) shift; "${OEH_UI_PY:-$HOME/venvs/uitest/bin/python}" tests/ui_p6_demo.py "$@";;
  p2forecast) shift; guard; "$PY" -m p2.forecast "$@";;
  p2dash) guard; cd dashboard; "$(dirname "$PY")/streamlit" run p2_app.py 2>> "$OEH_DATA/dashboard_errors.log";;
  dashboard) guard; cd dashboard; "$(dirname "$PY")/streamlit" run app.py 2>> "$OEH_DATA/dashboard_errors.log";;
  all) "$0" synth; "$0" dbt; "$0" p6; "$0" desk; "$0" replay; "$0" p2; "$0" meters; "$0" test;;
  *) grep '^# ' "$0";;
esac
