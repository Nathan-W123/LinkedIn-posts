"""Exact edge of a spinning black hole's shadow, drawn on the camera's screen.

Spherical photon orbits give the constants of every ray on the edge (Bardeen 1973, in
"Black Holes", ed. DeWitt & DeWitt); the camera's own frame turns them into directions.
Nothing here uses the ray tracer, so it can be laid over a traced picture as a check."""
import numpy as np


def edge(a, rcam, theta, n=1500):
    """Closed curve (x right, y up) in tangent-plane coordinates times rcam, i.e. in units of M."""
    if a < 1e-6:
        s = np.sqrt(27) * np.sqrt(1 - 2 / rcam) / rcam
        p = np.linspace(0, 2 * np.pi, 2 * n)
        k = rcam * s / np.sqrt(1 - s * s)
        return k * np.cos(p), k * np.sin(p)
    r1 = 2 * (1 + np.cos(2 / 3 * np.arccos(-a)))
    r2 = 2 * (1 + np.cos(2 / 3 * np.arccos(a)))
    st, ct = np.sin(theta), np.cos(theta)

    def consts(r):
        lam = -(r ** 3 - 3 * r * r + a * a * r + a * a) / (a * (r - 1))
        eta = r ** 3 * (4 * a * a - r * (r - 3) ** 2) / (a * a * (r - 1) ** 2)
        return lam, eta + ct * ct * (a * a - lam * lam / (st * st))     # second one: (p_theta / E)^2

    # orbits this camera can see run between the two radii where p_theta reaches zero
    g = np.linspace(r1, r2, 4001)[1:-1]
    mid = g[np.argmax(consts(g)[1])]
    ends = []
    for out in (r1, r2):
        lo, hi = mid, out
        for _ in range(80):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if consts(m)[1] >= 0 else (lo, m)
        ends.append(lo)
    r = ends[0] + (ends[1] - ends[0]) * (1 - np.cos(np.linspace(0, np.pi, 40 * n))) / 2
    lam, Th = consts(r)
    Th = np.maximum(Th, 0)
    S = rcam ** 2 + a * a * ct * ct
    D = rcam ** 2 - 2 * rcam + a * a
    A = (rcam ** 2 + a * a) ** 2 - a * a * D * st * st
    alpha, om, varpi = np.sqrt(S * D / A), 2 * a * rcam / A, np.sqrt(A / S) * st
    E = alpha / (1 - om * lam)                                # for unit local energy
    pph, pth = lam * E / varpi, np.sqrt(Th / S) * E
    pr = np.sqrt(1 - pph ** 2 - pth ** 2)
    x, y = -pph / pr * rcam, pth / pr * rcam
    x, y = np.r_[x, x[::-1]], np.r_[y, -y[::-1]]
    # even spacing along the curve
    x, y = np.r_[x, x[0]], np.r_[y, y[0]]
    d = np.r_[0, np.cumsum(np.hypot(np.diff(x), np.diff(y)))]
    q = np.linspace(0, d[-1], 2 * n)
    return np.interp(q, d, x), np.interp(q, d, y)
