#!/usr/bin/env bash
# Settle both planets, join them, and run the impact. Restartable: call again to continue.
# usage: experiments/run_impact.sh NAME N_PARTICLES HOURS [WALL_SECONDS] [ANGLE]
# Exit code 0 = finished, 3 = paused at the wall limit (call again).
set -euo pipefail
cd "$(dirname "$0")/.."
NAME=$1; N=$2; HOURS=$3; END=$(( $(date +%s) + ${4:-1000000} )); ANGLE=${5:-46}
D=runs/$NAME; mkdir -p "$D"; B=build/moonsim
MP=$(python3 -c "print(1.025/$N)")
EPS=$(python3 -c "print(round(100*(20000/$N)**(1/3),1))")      # softening shrinks with particle spacing
HMAX=$(python3 -c "print(round(1500*(200000/$N)**(1/3)))")        # largest smoothing length, for lone debris
left() { echo $(( END - $(date +%s) )); }
step() { [ "$(left)" -gt 5 ] || exit 3; "$@" wall="$(left)"; }
settle() {   # body mass index
  [ -f "$D/$1.chk" ] || $B planet mass=$2 mpart=$MP body=$3 seed=$((3 + $3)) out="$D/$1.chk" profile="$D/$1_profile.csv" | tee "$D/$1.txt"
  echo "== settling $1"
  step $B run in="$D/$1.chk" out="$D/settle_$1" hours=4 damp=2 damp_hours=2 eps_km=$EPS cfl=0.5 theta=0.7 hmax_km=$HMAX snap_s=7200
}
settle target 0.8875 0
settle impactor 0.1375 1
radius() { sed -n 's/.*R = \([0-9.]*\) km.*/\1/p' "$D/$1.txt"; }
[ -f "$D/start.chk" ] || $B impact target="$D/settle_target/state.chk" impactor="$D/settle_impactor/state.chk" \
  rt_km=$(radius target) ri_km=$(radius impactor) angle=$ANGLE before_hours=1 out="$D/start.chk" | tee "$D/start.txt"
echo "== impact"
step $B run in="$D/start.chk" out="$D/impact" hours=$HOURS eps_km=$EPS cfl=0.5 theta=0.7 hmax_km=$HMAX \
  snap_s=${SNAP:-30} snap2_s=${SNAP2:-120} snap2_after_hours=3
