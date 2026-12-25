#!/usr/bin/env bash
# Runs every check and exits 1 if any fails. About 1 minute on one core.
# usage: tests/run_all.sh [RUN_DIR]    RUN_DIR: settled planets to check (default runs/sample20k_settled)
cd "$(dirname "$0")"
export OMP_NUM_THREADS=1
bad=""
for t in eos gravity sedov rock_shock planet; do
  arg=""; [ $t = planet ] && [ -n "${1:-}" ] && arg=$(cd .. && realpath "$1")
  nice python3 test_$t.py $arg || bad="$bad $t"
done
[ -z "$bad" ] && echo "all checks passed" || { echo "FAILED:$bad"; exit 1; }
