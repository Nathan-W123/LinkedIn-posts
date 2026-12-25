"""One-off: cut April 1970 out of JPL DE421 so the repo needs no 27 MB download.
usage: python3 extract_de421.py <folder with jpl-*.npy from the PyPI package de421 2008.1>
Writes de421_april1970.npz (already committed; you do not need to run this)."""
import sys
from pathlib import Path
import numpy as np

JD0, JD1 = 2440680.5, 2440712.5      # 1970-04-02 .. 1970-05-04 (TDB)
JALPHA, JOMEGA = 2414992.5, 2524624.5  # DE421 file span (constants.npy)
src = Path(sys.argv[1]); out = dict(jd0=JD0, jd1=JD1)
for name in ("moon", "earthmoon", "sun", "librations"):
    a = np.load(src / f"jpl-{name}.npy", mmap_mode="r")
    span = (JOMEGA - JALPHA) / a.shape[0]
    i0 = int((JD0 - JALPHA) // span); i1 = int(np.ceil((JD1 - JALPHA) / span))
    out[name] = np.array(a[i0:i1]); out[name + "_start"] = JALPHA + i0 * span; out[name + "_span"] = span
np.savez(Path(__file__).with_name("de421_april1970.npz"), **out)
