"""Every number quoted in the post comes from here. Writes results/validation.json and results/damping_vs_wind.png.
Run from the repo root after `make`:  python3 experiments/validate.py"""
import csv, io, json, subprocess
import numpy as np
from scipy.special import hankel2
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
MPH = 0.44704
def run(*a): return subprocess.run(["build/tacoma", *a], check=True, capture_output=True, text=True).stdout
def table(txt): return {k: np.array([float(r[k]) for r in rows]) for rows in [list(csv.DictReader(io.StringIO(txt)))] for k in rows[0]}
def load(path): return table("".join(l for l in open(path) if l[0] != "#"))
def peaks(t, a):
    i = np.where((a[1:-1] > a[:-2]) & (a[1:-1] >= a[2:]))[0] + 1        # parabola through each maximum
    d = 0.5 * (a[i - 1] - a[i + 1]) / (a[i - 1] - 2 * a[i] + a[i + 1]); h = t[1] - t[0]
    return t[i] + d * h, a[i] - 0.25 * (a[i - 1] - a[i + 1]) * d
out = {}
# 1. No wind, no damping: rings at the measured frequency and keeps its energy.  2. No wind, damping on: decays at zeta.
for name, damp in (("ring", "0"), ("decay", "1")):
    f = f"build/{name}.csv"; j = json.loads(run("span", "U=0", "twist0=5", "wave_n=0", "t_end=600", f"damping={damp}", f"out={f}"))
    d = load(f); tp, ap = peaks(d["t"], d["a02"]); rate = -np.polyfit(tp, np.log(ap), 1)[0]; fr = (len(tp) - 1) / (tp[-1] - tp[0])
    out[name] = {"f_Hz": round(fr, 5), "zeta_measured": round(rate / (2 * np.pi * fr), 6), "energy_end_over_start": round(d["E"][-1] / d["E"][0], 6), "energy_balance_error": j["energy_balance_error"]}
# 3. Vertical modes from cable sag + girder, compared with what was seen in 1940 (AAPT guide: 2 nodes 12/min, 8-9 segments 36/min).
m = [l.split(",") for l in run("modes").split()[1:]]; cpm = {int(r[1]): float(r[3]) for r in m if r[0] == "vertical"}
out["vertical_modes_cycles_per_min"] = {"three_segments_model": cpm[3], "three_segments_1940": 12, "eight_segments_model": cpm[8], "nine_segments_model": cpm[9], "eight_to_nine_segments_1940": 36,
    "note": "Not fitted. One-segment mode is not modelled (it stretches the cable)."}
# 4. Critical wind speed, and how far the published inputs move it.
crit = []
for a2 in ("starossek2021", "tc"):
    for ft in ("0.2", "0.233"):
        for z in ("0.0054", "0.0115"): crit.append({"a2": a2, "zeta": float(z), **json.loads(run("critical", f"a2={a2}", f"f_t={ft}", f"zeta={z}"))})
c = [x["U_coupled_mph"] for x in crit]
out["critical_speed"] = {"main_mph": crit[0]["U_coupled_mph"], "main_ms": crit[0]["U_coupled_ms"], "range_mph": [min(c), max(c)], "wind_1940_mph": 42, "cases": crit,
    "literature_check": {"what": "Starossek 2021 gives 12.8 m/s, twist only, 0.233 Hz", "model_ms": crit[2]["U_twist_only_ms"]}}
# 5. Growth at 42 mph: time run against the eigenvalue.
j = json.loads(run("span", "stop=45", "out=results/span_run.csv")); d = load("results/span_run.csv"); tp, ap = peaks(d["t"], d["a02"]); k = tp > 40
rate = np.polyfit(tp[k], np.log(ap[k]), 1)[0]; fr = (k.sum() - 1) / (tp[k][-1] - tp[k][0]); sw = table(run("sweep")); U = sw["U"]
out["growth_at_42mph"] = {"f_Hz": round(fr, 4), "zeta_time_run": round(-rate / np.hypot(rate, 2 * np.pi * fr), 5), "zeta_eigenvalue": round(float(np.interp(18.8, U, sw["zeta_twist"])), 5),
    "zeta_twist_only": round(float(np.interp(18.8, U, sw["zeta_twist_1dof"])), 5), "doubling_time_s": round(np.log(2) / rate, 1), "half_to_35deg_s": round(float(d["t"][np.argmax(np.abs(np.degrees(d["a02"])) >= 35)]), 1),
    "final_deg": j["peak_twist_deg"], "energy_balance_error": j["energy_balance_error"]}
# 6. Pure vortex resonance: a push at the shedding frequency that ignores the motion.
v = json.loads(run("vortex", "cm=0.2")); w = json.loads(run("vortex", "cm=0.2", "U=4.436"))
out["vortex_only"] = {"note": "cm is the sine amplitude, assumed 0.2; the still-deck 2D flow gives about 0.16 (rms 0.11). Twist is proportional to cm", "at_42mph": v, "at_resonance_10mph": w}
# 7. Step-size check, and sign/scale convention of the printed derivative table against Theodorsen's flat plate (streamlined section S, amca2010 Table 3, k = 0.9347).
a = load("results/span_run.csv")["a02"]; run("span", "stop=45", f"dt={1/480}", "out=build/half.csv"); b = load("build/half.csv")["a02"]; n = min(len(a), len(b))
out["halving_time_step_changes_twist_by_deg"] = float(np.degrees(np.abs(a[:n] - b[:n]).max()))
kk = 0.9347; h0, h1 = hankel2(0, kk), hankel2(1, kk); C = h1 / (h1 + 1j * h0); F, G = C.real, C.imag; K = 2 * kk
out["convention_check_flat_plate"] = {"theodorsen": {"H1": round(-np.pi * F / K, 3), "H3": round(-np.pi / K**2 * (F - G * K / 4), 3), "A1": round(np.pi * F / (4 * K), 3), "A2": round(-np.pi / (4 * K**2) * (K / 4 - G - K * F / 4), 3)},
    "printed_streamlined_S_section_after_our_sign_rule": {"H1": -0.780, "H3": -0.452, "A1": 0.259, "A2": -0.061}}
json.dump(out, open("results/validation.json", "w"), indent=1); print(json.dumps({k: v for k, v in out.items() if k != "critical_speed"}, indent=1)); print(out["critical_speed"]["main_mph"], out["critical_speed"]["range_mph"])
# Figure for the docs and first comment (not the video).
fig, ax = plt.subplots(figsize=(7, 4.4), dpi=160); x = U / MPH
ax.axhline(0, color="#444", lw=1); ax.fill_between(x, -7, 0, color="#d9534f", alpha=0.08); ax.plot(x, 100 * sw["zeta_twist"], color="#c0392b", lw=2.4, label="Twist")
ax.plot(x, 100 * sw["zeta_heave"], color="#2c6e9b", lw=2.4, label="Vertical bounce, same span shape"); ax.axvline(42, color="#888", ls="--", lw=1.2); ax.text(42.5, 8.4, "wind in 1940", color="#555")
ax.plot([out["critical_speed"]["main_mph"]], [0], "o", color="#c0392b"); ax.text(out["critical_speed"]["main_mph"] - 0.5, -1.4, "twist starts to grow", ha="right", color="#c0392b")
ax.set(xlabel="Wind speed (mph)", ylabel="Total damping (% of critical)", xlim=(0, 53), ylim=(-7, 12), title="Wind damps the bounce but feeds the twist"); ax.legend(frameon=False, loc="upper left"); ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig("results/damping_vs_wind.png")
