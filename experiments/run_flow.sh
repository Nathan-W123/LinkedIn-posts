#!/usr/bin/env bash
# 2D flow visual, start to finish: build, twisting run, still-deck check, results/flow_check.json, frames.
# VISUAL ONLY: the twist is prescribed from results/span_run.csv; nothing here feeds the bridge model.
# Usage: experiments/run_flow.sh [all|sim|static|check|render]     about 20 min for all on 2 cores
set -euo pipefail
cd "$(dirname "$0")/.."
what=${1:-all}; export OMP_NUM_THREADS=2
heavy() { flock /tmp/heavy.lock "$@"; }
mkdir -p build/flow
g++ -std=c++17 -O3 -march=native -fopenmp -fno-math-errno -fno-trapping-math -Wall -Wextra src/flow2d.cpp -o build/flow2d

if [[ $what == all || $what == sim ]]; then      # writes about 1 GB of velocity snapshots under build/flow
  heavy build/flow2d mode=twist N=40 wall=5 Re=5000 t0=93 t1=113 runin=15 out=build/flow/final
  cp build/flow/final.csv results/flow_twist.csv
fi
if [[ $what == all || $what == static ]]; then   # same shape (wall 0.305 m), coarser grid, deck held level
  heavy build/flow2d mode=static N=32 wall=4 Re=5000 t0=45 t1=45 runin=45 snap=0 out=build/flow/static
  cp build/flow/static.csv results/flow_static.csv
fi
if [[ $what == all || $what == check ]]; then python3 - <<'PY'
import json, numpy as np
B, D, U, rho, I, zeta = 11.88, 2.44, 18.8, 1.225, 202400.0, 0.0054
out = {"note": "Visual-only flow. Twist prescribed from results/span_run.csv; the flow does not drive the bridge model."}

d = np.genfromtxt("results/flow_static.csv", delimiter=",", skip_header=2)
d = d[d[:, 0] > 12]; dt = d[1, 0] - d[0, 0]
def peak(x):
    x = x - x.mean(); n = 16 * len(x)
    P = np.abs(np.fft.rfft(x * np.hanning(len(x)), n))**2; f = np.fft.rfftfreq(n, dt) * D / U
    ok = f > 0.05                                   # leave out the slow drift, about two cycles in the record
    return round(float(f[ok][P[ok].argmax()]), 4), round(float(P[~ok].max() / P[ok].max()), 2)
st = {k: dict(zip(("St_peak", "slow_drift_power_ratio"), peak(d[:, c]))) for k, c in (("moment", 3), ("lift", 5), ("wake_probe", 6))}
out["still_deck"] = {"grid_cells_per_depth": 32, "Re_depth": 5000, "seconds_analysed": round(len(d) * dt, 1),
    "resolution_in_St": round(D / U / (len(d) * dt), 4), "strouhal_on_depth": st, "published_St": 0.11,
    "mean_CD_on_depth": round(float(d[:, 4].mean()), 2), "rms_CL_on_depth": round(float(d[:, 5].std()), 2)}

d = np.genfromtxt("results/flow_twist.csv", delimiter=",", skip_header=2)
t, al, da, M = d[:, 0], d[:, 1], d[:, 2], d[:, 3]
k = np.where((al[1:-1] > al[:-2]) & (al[1:-1] >= al[2:]))[0] + 1
cyc = []
for a, b in zip(k[:-1], k[1:]):
    if t[a] < 83: continue
    s = slice(a, b + 1); w = 2 * np.pi / (t[b] - t[a]); E = lambda x: 0.5 * I * (w * x)**2
    A = np.sqrt(al[a] * al[b])
    cyc.append({"t_start": round(t[a], 2), "t_end": round(t[b], 2), "peak_twist_deg": [round(float(np.degrees(al[j])), 1) for j in (a, b)],
        "flow_work_kJ_per_m": round(float(np.trapezoid(M[s] * da[s], t[s])) / 1e3, 2),
        "model_wind_work_kJ_per_m": round(float(E(al[b]) - E(al[a]) + 4 * np.pi * zeta * E(A)) / 1e3, 2),
        "rms_moment_coeff": round(float(M[s].std() / (0.5 * rho * U**2 * B**2)), 3)})
out["twisting_deck"] = {"grid_cells_per_depth": 40, "Re_depth": 5000, "real_Re_depth_approx": round(U * D / 1.5e-5, -5),
    "sign": "positive work = air feeds the twist", "cycles": cyc,
    "model_wind_work": "at the quarter point, from the growth of a02 plus structural damping"}
json.dump(out, open("results/flow_check.json", "w"), indent=1); print(json.dumps(out, indent=1))
PY
fi
if [[ $what == all || $what == render ]]; then heavy python3 video/flow_render.py --bin build/flow/final.bin --out video/flow_frames; fi
