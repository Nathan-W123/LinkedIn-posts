"""The eight-at-a-time tracer must agree with the validated one-at-a-time tracer."""
import numpy as np
import pytest
from raymap import compare_batch


@pytest.mark.parametrize("a,inc,tol", [(0.0, 85, 1e-6), (0.6, 40, 1e-6), (0.998, 82, 1e-6), (0.998, 85, 1e-10)])
def test_batch_matches_single(a, inc, tol):
    rng = np.random.default_rng(3)
    x = rng.uniform(-0.25, 0.25, (2, 30000))
    x[:, :10000] *= 0.5                       # denser near the shadow
    bad, dr, dsky = compare_batch(a, 60.0, np.radians(inc), x[0], x[1], tol)
    print(bad, dr, dsky)
    assert bad == 0
    assert dr < 1e-6 and dsky < 1e-6
