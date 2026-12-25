"""The exact edge curve must separate captured from escaping rays at the video's camera."""
import numpy as np
import pytest
from critical import edge
from raymap import trace_rays


@pytest.mark.parametrize("a,inc", [(0.0, 85), (0.6, 85), (0.998, 85), (0.998, 30)])
def test_edge_separates_rays(a, inc):
    x, y = edge(a, 60.0, np.radians(inc), 300)
    x0, y0 = (x.min() + x.max()) / 2, 0.0
    for k, want in ((1 - 1e-4, 0), (1 + 1e-4, 1)):      # a hair inside is caught, a hair outside escapes
        r = trace_rays(a, 60.0, np.radians(inc), (x0 + k * (x - x0)) / 60, (y0 + k * (y - y0)) / 60, 1e-8)
        assert np.all(r["status"] == want)
