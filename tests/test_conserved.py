"""Conserved quantities and convergence of the C++ integrator."""
import math
import numpy as np
import pytest
from raymap import trace_rays

RNG = np.random.default_rng(5)
SX, SY = RNG.uniform(-0.3, 0.3, (2, 50000))


@pytest.mark.parametrize("a,deg", [(0.998, 85), (0.998, 5), (0.5, 40), (0.0, 80)])
@pytest.mark.parametrize("tol,limit", [(1e-6, 1e-5), (1e-10, 1e-9)])
def test_drift(a, deg, tol, limit):
    o = trace_rays(a, 50.0, math.radians(deg), SX, SY, tol)
    assert np.isin(o["status"], (0, 1)).all()
    assert max(o[k].max() for k in ("dE", "dlam", "deta")) < limit


def test_result_converges_with_tolerance():
    th = math.radians(85)
    best = trace_rays(0.998, 50.0, th, SX, SY, 1e-13)
    ok = best["status"] == 1
    med = []
    for tol in (1e-5, 1e-7, 1e-9, 1e-11):
        o = trace_rays(0.998, 50.0, th, SX, SY, tol)
        assert (o["status"] == best["status"]).mean() > 0.9999
        med.append(np.median(np.sqrt(sum((o[k] - best[k])[ok]**2 for k in ("sx", "sy", "sz")))))
    assert all(b < a / 20 for a, b in zip(med, med[1:])), med


def test_render_tolerance_disk_hits():
    # r1 on the visible disk at the render tolerance against a tight run
    th = math.radians(85)
    lo, hi = (trace_rays(0.998, 50.0, th, SX, SY, t) for t in (1e-6, 1e-12))
    on = (hi["nhit"] > 0) & (hi["r1"] < 30)
    assert (lo["nhit"] == hi["nhit"]).mean() > 0.9999
    assert abs(lo["r1"][on] / hi["r1"][on] - 1).max() < 1e-4
