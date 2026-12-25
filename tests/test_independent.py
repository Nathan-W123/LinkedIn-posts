"""C++ rays against a separate Cartesian Kerr-Schild integrator (tests/reference.py)."""
import math
import numpy as np
import pytest
from raymap import trace_rays
import reference as ref


def compare(a, rcam, th, sx, sy, tol):
    """Differences C++ minus reference for each ray. nan where a quantity does not apply."""
    o = trace_rays(a, rcam, th, sx, sy, tol)
    rows = []
    for i in range(len(sx)):
        k = ref.ks_trace(a, rcam, th, sx[i], sy[i])
        same = k["status"] == o["status"][i] and min(k["nhit"], 3) == o["nhit"][i]
        dr = dphi = dsky = np.nan
        if same and k["nhit"]:
            dr = abs(o["r1"][i] - k["r1"]) / k["r1"]
            dphi = abs(math.remainder(o["phi1"][i] - k["phi1"], 2 * math.pi))
        if same and k["status"] == 1:
            dsky = np.linalg.norm(k["sky"] - [o[c][i] for c in ("sx", "sy", "sz")])
        rows.append((same, dr, dphi, dsky, abs(o["lam"][i] - k["lam"]), abs(o["eta"][i] - k["eta"]),
                     abs(o["gcam"][i] / k["gcam"] - 1), k["dlam"], k["deta"]))
    names = "same dr dphi dsky dlam0 deta0 dgcam ref_dlam ref_deta".split()
    return dict(zip(names, np.array(rows, float).T))


def check(c, lim):
    assert c["same"].all()
    assert max(c["ref_dlam"].max(), c["ref_deta"].max()) < 1e-8, "reference integrator drifted"
    assert max(c["dlam0"].max(), c["deta0"].max(), c["dgcam"].max()) < 1e-9
    for q in ("dr", "dphi", "dsky"):
        if not np.isnan(c[q]).all():
            assert np.nanmax(c[q]) < lim, q


@pytest.mark.parametrize("deg", [85, 30])
def test_random_rays(deg):
    sx, sy = np.random.default_rng(deg).uniform(-0.25, 0.25, (2, 40))
    check(compare(0.998, 50.0, math.radians(deg), sx, sy, 1e-11), 1e-7)


def test_rays_grazing_the_spin_axis():
    # lam = 0 rays run through the axis, where Boyer-Lindquist azimuth is singular
    sx = np.array([0.0, 0.0, 1e-9, -1e-6, 1e-4, 0.0])
    sy = np.array([0.15, -0.2, 0.18, 0.12, -0.16, 0.03])
    check(compare(0.998, 50.0, math.radians(85), sx, sy, 1e-11), 1e-7)
    sx, sy = np.random.default_rng(3).uniform(-0.2, 0.2, (2, 10))
    check(compare(0.998, 50.0, math.radians(0.5), sx, sy, 1e-11), 1e-7)


def near_edge(a, rcam, th, offsets):
    """Rays just outside (+) and inside (-) the shadow edge, offsets in M."""
    psi = np.linspace(0.1, 6.1, len(offsets))
    e = ref.shadow_edge(trace_rays, a, rcam, th, psi, 1e-11)
    q = np.asarray(offsets) / rcam
    return e["sx"] + q * np.cos(psi), e["sy"] + q * np.sin(psi)


def test_rays_near_the_shadow_edge():
    off = np.array([1, -1] * 12) * np.repeat([1e-1, 1e-2, 1e-3, 1e-4], 6)
    sx, sy = near_edge(0.998, 50.0, math.radians(85), off)
    c = compare(0.998, 50.0, math.radians(85), sx, sy, 1e-12)
    # an offset d amplifies errors by about 1/d, hence the looser limit
    check(c, 1e-5)
