"""Barnes-Hut tree against the direct sum on a settled two-body particle set."""
import sys
import numpy as np
from common import Report, lib

chk = sys.argv[1]                                        # a checkpoint, normally RUN_DIR/start.chk
R = Report("gravity")
n = lib().c_count(chk.encode())
t, d = np.empty((n, 4)), np.empty((n, 4))
for theta in (0.7, 0.3):
    lib().c_gravity(chk.encode(), theta, 0.1, t, d)
    err = np.linalg.norm(t[:, :3] - d[:, :3], axis=1) / np.linalg.norm(d[:, :3], axis=1)
    pot = np.abs(t[:, 3] / d[:, 3] - 1)
    med, p99 = np.percentile(err, [50, 99])
    if theta == 0.7:
        R.check(f"median force error, N={n}, theta 0.7", med, 1e-3)
        R.check("99th percentile force error", p99, 1e-2)
        R.check("99th percentile potential error", np.percentile(pot, 99), 1e-3)
        R.check("total potential energy error", t[:, 3].sum() / d[:, 3].sum() - 1, 1e-4)
        R.check("net force / sum of |force|", np.linalg.norm(t[:, :3].sum(0)) / np.linalg.norm(d[:, :3], axis=1).sum(), 1e-4)
    else:
        R.note(f"theta 0.3: median {med:.1e}, 99th percentile {p99:.1e} (should shrink)")
R.finish()
