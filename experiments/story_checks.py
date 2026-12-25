"""Check the lines of the Reel against the run. usage: story_checks.py RUN_DIR N_PARTICLES"""
import glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "src"))
from moonio import *

m = 1.025 * M_EARTH / int(sys.argv[2])
files = sorted(glob.glob(sys.argv[1] + "/impact/snap*.bin"))
hour = lambda f: int(f[-12:-4]) / 3600
at = lambda t: read_snapshot(min(files, key=lambda f: abs(hour(f) - t)))
s = at(99)
cls, info = classify(s, m, 6.366, 0.8875 * M_EARTH)
theia, iron = s["body"] == 1, s["mat"] == 0
x = np.stack([s[k] for k in "xyz"], 1).astype(float)
c = x[cls == 0].mean(0)
r = np.linalg.norm(x - c, axis=1)
core = np.percentile(r[iron & (cls == 0)], 90)
rock = lambda q: q["mat"] == 1
print(f"hour {s['t']:.1f}")
print(f"ring from Theia: {(theia & (cls == 1)).sum() / (cls == 1).sum():.1%}")
print(f"  before hour 12 it was higher: {classify(at(12), m, 6.366, .8875 * M_EARTH)[1]['disk_impactor_fraction']:.1%}")
ti = theia & iron
print(f"Theia's iron now in the planet: {(ti & (cls == 0)).sum() / ti.sum():.1%}, "
      f"inside {core * 1e3:.0f} km (holds 90% of all the planet's iron): {(ti & (r < core)).sum() / ti.sum():.1%}")
print(f"Theia's rock: planet {(theia & ~iron & (cls == 0)).sum() / (theia & ~iron).sum():.1%}, orbit {(theia & ~iron & (cls == 1)).sum() / (theia & ~iron).sum():.1%}, escaped {(theia & ~iron & (cls == 2)).sum() / (theia & ~iron).sum():.1%}")
a = at(0)
print(f"rock whose internal energy rose by more than 2 MJ/kg: {((s['u'] - a['u'])[rock(s)] > 2).mean():.0%}")
print("half-mass radius of the proto-Earth's core (km), the 'bell':")
for f in files[::10]:
    t = hour(f)
    if 0.8 < t < 5:
        q = read_snapshot(f); k = (q["body"] == 0) & (q["mat"] == 0)
        X = np.stack([q[n][k] for n in "xyz"], 1); d = np.linalg.norm(X - np.median(X, 0), axis=1)
        print(f"  {t:.2f} h {np.median(d) * 1e3:.0f}  densest rock {np.percentile(q['rho'][(q['body']==0)&rock(q)],99)*1e6:.0f}  peak P {q['P'].max()*1e3:.0f} GPa")
g = at(9)
out = classify(g, m, 6.366, 0.8875 * M_EARTH)[0] > 0
print(f"arm and spray outside the planet at hour {g['t']:.1f}: {(cls[out] > 0).mean():.0%} is still outside at hour {s['t']:.1f} "
      f"({(cls[out] == 1).mean():.0%} in orbit, {(cls[out] == 2).mean():.0%} gone for good)")
