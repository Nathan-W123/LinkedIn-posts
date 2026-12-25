#!/usr/bin/env bash
# Flow picture, then every 3D shot. Restartable: 3D frames that already exist are skipped. About 2.5 h on 2 cores.
set -euo pipefail
cd "$(dirname "$0")/.."
bash experiments/run_flow.sh sim && bash experiments/run_flow.sh check && bash experiments/run_flow.sh render
for s in A F D C B E; do flock /tmp/heavy.lock python3 video/render.py --shot $s; done
echo ALLDONE
