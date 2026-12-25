"""Thin wrapper: run build/lapopt, return its JSON (plus the lap table when an output folder is given)."""
import json, os, subprocess
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG = json.load(open(os.path.join(ROOT, "experiments/config.json")))
CAR = json.load(open(os.path.join(ROOT, "data/car.json")))


def run(out=None, **options):
    """options use the binary's names with - as _; `set` is a list of key=value car overrides."""
    cmd = [os.path.join(ROOT, "build/lapopt")]
    for key, val in options.items():
        for v in (val if isinstance(val, (list, tuple)) else [val]):
            cmd += ["--" + key.replace("_", "-"), str(v)]
    if out:
        os.makedirs(out, exist_ok=True)
        cmd += ["--out", out]
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(" ".join(cmd) + "\n" + p.stderr)
    return json.loads(p.stdout)


def solve(out=None, **options):
    return run(out, **{**CONFIG["solver"], **options})


def table(folder):
    return np.genfromtxt(os.path.join(folder, "lap.csv"), delimiter=",", names=True)
