"""Shadow edge against exact results: a circle at zero spin, Bardeen's curve with spin."""
import math
import numpy as np
import pytest
from raymap import trace_rays, trace_map
import reference as ref

PSI = (np.arange(72) + 0.5) * 2 * np.pi / 72
TOL = 1e-10


@pytest.mark.parametrize("deg", [1, 30, 60, 85, 90, 120])
def test_zero_spin_circle(deg):
    r = 50.0
    e = ref.shadow_edge(trace_rays, 0.0, r, math.radians(deg), PSI, TOL)
    b_conserved = np.sqrt(e["lam"]**2 + e["eta"])
    # static observer: sin(angle from the centre) = b sqrt(1 - 2/r) / r
    b_angle = np.sin(np.arctan(np.hypot(e["sx"], e["sy"]))) * r / math.sqrt(1 - 2 / r)
    assert abs(b_conserved - 3 * math.sqrt(3)).max() < 1e-7
    assert abs(b_angle - 3 * math.sqrt(3)).max() < 1e-7


@pytest.mark.parametrize("a", [0.5, 0.9, 0.998])
@pytest.mark.parametrize("deg", [85, 40])
def test_edge_on_bardeen_curve(a, deg):
    th = math.radians(deg)
    e = ref.shadow_edge(trace_rays, a, 50.0, th, PSI, TOL)
    pts = np.column_stack([e["alpha"], abs(e["beta"])])
    assert ref.distance_to_curve(pts, ref.critical_curve(a, th)).max() < 1e-7
    # the check must be able to fail: a slightly different spin is far off
    assert ref.distance_to_curve(pts, ref.critical_curve(a - 0.001, th)).max() > 1e-4


def test_flat_side_is_on_the_approaching_side():
    # Prograde photons (lam > 0) come from screen left with the spin axis up.
    e = ref.shadow_edge(trace_rays, 0.998, 50.0, math.radians(85), np.array([0.0, np.pi]), TOL)
    assert e["lam"][1] > 0 > e["lam"][0]
    assert abs(e["sx"][1]) < 0.35 * e["sx"][0]


def test_frame_map_matches_single_rays():
    W, H, r, m, roll = 80, 60, 50.0, 0.25, 0.3
    s = trace_map(0.9, r, 1.4, W, H, 33.0, 28.0, m, roll=roll, ss=1, tol=1e-9)
    i, j = s["pix"] % W, s["pix"] // W
    x, y = (i + 0.5 - 33) * m / r, -(j + 0.5 - 28) * m / r
    o = trace_rays(0.9, r, 1.4, x * math.cos(roll) + y * math.sin(roll),
                   -x * math.sin(roll) + y * math.cos(roll), 1e-9)
    assert (s["status"] == o["status"]).all()
    assert np.allclose(s["r"][:, 0], o["r1"], rtol=1e-6)
    assert np.allclose(s["lam"], o["lam"], atol=1e-5)


def test_supersampled_weights_cover_every_pixel_once():
    W, H = 80, 60
    s = trace_map(0.9, 50.0, 1.4, W, H, 40.0, 30.0, 0.25, ss=3)
    w = np.bincount(s["pix"], s["weight"], W * H)
    assert abs(w - 1).max() < 1e-5
