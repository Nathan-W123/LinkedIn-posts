"""Extra runs for the Reel (video/reel.json). Writes small CSVs in the span_run.csv format to results/story_*.csv.
morning: vertical waves only, 42 mph.  quiet: 30 deg twist released with no wind.
resonance: the textbook idea, a push exactly at the twist frequency that ignores the motion (vortex.cpp, cm 0.2, 10 mph)."""
import json, subprocess
def run(*a): return json.loads(subprocess.run(["build/tacoma", *a], check=True, capture_output=True, text=True).stdout)
print("morning", run("span", "twist0=0", "t_end=60", "out=results/story_morning.csv"))
print("quiet", run("span", "U=0", "twist0=30", "wave_n=0", "t_end=420", "out=results/story_quiet.csv"))
U = 0.2 * 2.44 / 0.11
print("resonance", run("vortex", f"U={U}", "cm=0.2", "out=build/res.csv"))
rows = [l.split(",") for l in open("build/res.csv") if l[0] not in "#t"]
with open("results/story_resonance.csv", "w") as f:
    f.write(f"# last 60 s of 1200 s: push = sin(2 pi 0.2 t), U={U:.4f} m/s, cm=0.2; t keeps the run's clock\nt,h02,a02\n")
    f.writelines(f"{float(t):.5f},0,{float(a):.8g}\n" for t, a in rows if float(t) >= 1140)
for n in ("morning", "quiet"):                                  # keep files small: drop the energy columns
    p = f"results/story_{n}.csv"; L = open(p).read().splitlines()
    open(p, "w").write("\n".join([L[0]] + [",".join(l.split(",")[:11]) for l in L[1:]]) + "\n")
