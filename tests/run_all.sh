#!/usr/bin/env bash
# Runs every check and exits 1 if any fails, naming them. About 1 minute on one core.
# usage: tests/run_all.sh RUN_DIR       RUN_DIR: a run_impact.sh folder that has reached the impact stage
set -u
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1
RUN=$(cd .. && realpath "${1:?usage: tests/run_all.sh RUN_DIR (for example runs/run_200000)}")
[ -f "$RUN/start.chk" ] || { echo "no start.chk in $RUN: run experiments/run_impact.sh first"; exit 2; }
bad=""
for t in eos "gravity $RUN/start.chk" sedov rock_shock "planet $RUN"; do
  set -- $t; name=$1; shift
  nice python3 "test_$name.py" "$@" || bad="$bad $name"
done
[ -z "$bad" ] && echo "all checks passed" || { echo "FAILED checks:$bad (known misses are listed in tests/context.md)"; exit 1; }
