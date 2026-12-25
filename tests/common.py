"""Shared helpers: build and call src/ as a library, run moonsim, record pass/fail, plot style."""
import ctypes, json, os, subprocess, sys
from pathlib import Path
import numpy as np

os.environ.setdefault("OMP_NUM_THREADS", "1")
ROOT = Path(__file__).resolve().parent.parent
WORK, RESULTS = ROOT / "runs/tests", ROOT / "results"
sys.path.insert(0, str(ROOT / "src"))
FLAGS = "-std=c++17 -O3 -march=native -ffast-math -fopenmp -mprefer-vector-width=512 -fPIC".split()  # as in Makefile
_D = np.ctypeslib.ndpointer(float, flags="C")
_lib = None


def lib():
    """Compile tests/lib.cpp with src/*.cpp (not main.cpp) into runs/tests/build when out of date."""
    global _lib
    if _lib is None:
        so = WORK / "build/libmoon.so"
        so.parent.mkdir(parents=True, exist_ok=True)
        src = [p for p in (ROOT / "src").glob("*.cpp") if p.name != "main.cpp"] + [ROOT / "tests/lib.cpp"]
        deps = src + list((ROOT / "src").glob("*.hpp"))
        if not so.exists() or so.stat().st_mtime < max(p.stat().st_mtime for p in deps):
            subprocess.run(["g++", *FLAGS, "-shared", *map(str, src), "-o", str(so)], check=True)
        _lib = ctypes.CDLL(str(so))
        _lib.c_eos.argtypes = [ctypes.c_int, ctypes.c_int, _D, _D, _D, _D]
        _lib.c_params.argtypes = [ctypes.c_int, _D]
        _lib.c_count.argtypes, _lib.c_count.restype = [ctypes.c_char_p], ctypes.c_long
        _lib.c_gravity.argtypes = [ctypes.c_char_p, ctypes.c_double, ctypes.c_double, _D, _D]
        _lib.c_state.argtypes = [ctypes.c_char_p, _D]
    return _lib


def eos(mat, rho, u):
    """P (TPa) and c^2 (km^2/s^2) from src/eos.hpp. mat: 0 iron, 1 rock."""
    rho, u = (np.ascontiguousarray(a, float).ravel() for a in np.broadcast_arrays(rho, u))
    P, c2 = np.empty(rho.size), np.empty(rho.size)
    lib().c_eos(mat, rho.size, rho, u, P, c2)
    return P, c2


def load_state(chk):
    """Checkpoint as a dict of arrays, with SPH density and pressure recomputed by src/sph.cpp."""
    b = str(chk).encode()
    a = np.empty((lib().c_count(b), 12))
    lib().c_state(b, a)
    return dict(zip("x y z vx vy vz u m h rho P mat".split(), a.T))


def write_checkpoint(path, s, t=0.0):
    """Write particles in the format of save_checkpoint() in src/state.cpp."""
    n = len(s["x"])
    with open(path, "wb") as f:
        f.write(b"MOONCHK1" + np.uint64(n).tobytes() + np.float64(t).tobytes() + np.uint64(0).tobytes())
        for k in "x y z vx vy vz u m h".split():
            f.write(np.asarray(s[k], "<f8").tobytes())
        f.write(np.asarray(s["mat"], "u1").tobytes() + np.zeros(n, "u1").tobytes() + np.arange(n, dtype="<u4").tobytes())


def moonsim(*args):
    r = subprocess.run(["nice", str(ROOT / "build/moonsim"), *map(str, args)], check=True, capture_output=True, text=True)
    return r.stdout


def fresh_run(name, hours, **block):
    """Make a test problem and run it without gravity in runs/tests/<name>. Returns (state, log)."""
    d = WORK / name
    d.mkdir(parents=True, exist_ok=True)
    for f in ("state.chk", "log.csv"):              # otherwise moonsim would resume the old run
        (d / f).unlink(missing_ok=True)
    moonsim("block", f"out={d}/start.chk", *(f"{k}={v}" for k, v in block.items()))
    moonsim("run", f"in={d}/start.chk", f"out={d}", "gravity=0", f"hours={hours}")
    return load_state(d / "state.chk"), np.genfromtxt(d / "log.csv", delimiter=",", names=True)


class Report:
    def __init__(self, test):
        self.test, self.rows = test, []

    def check(self, what, value, limit, unit=""):
        """Pass when |value| <= limit."""
        ok = bool(abs(value) <= limit)
        self.rows.append(dict(check=what, value=float(value), limit=limit, unit=unit, ok=ok))
        print(f"{'PASS' if ok else 'FAIL'}  {self.test}: {what} = {value:.4g}{unit}  (limit {limit:g}{unit})")

    def note(self, text):
        print(f"      {self.test}: {text}")

    def finish(self):
        WORK.mkdir(parents=True, exist_ok=True)
        (WORK / f"{self.test}.json").write_text(json.dumps(self.rows, indent=1))
        sys.exit(0 if all(r["ok"] for r in self.rows) else 1)


BLUE, ORANGE, AQUA, INK, MUTED = "#257de0", "#f47230", "#00b894", "#191919", "#666666"


def plotter():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                         "grid.color": "#e6e6e6", "axes.edgecolor": MUTED, "axes.labelcolor": INK, "xtick.color": MUTED,
                         "ytick.color": MUTED, "axes.axisbelow": True, "lines.linewidth": 2, "legend.frameon": False,
                         "axes.titlelocation": "left", "savefig.dpi": 160, "figure.constrained_layout.use": True})
    return plt
