"""Reference physics for the checks (G = c = M = 1). Written from the metric and from
the cited papers, not from src/. Used by tests/ and experiments/validate.py."""
import cmath
import math
import numpy as np
from scipy.integrate import quad, solve_ivp
from scipy.optimize import brentq
from scipy.spatial import cKDTree


# ---------- shadow edge -------------------------------------------------------

def photon_orbit(a, sign):
    """Equatorial photon orbit radius; sign +1 prograde, -1 retrograde.
    Bardeen, Press & Teukolsky 1972, ApJ 178, 347, eq. 2.18."""
    return 2 * (1 + math.cos(2 / 3 * math.acos(-sign * a)))


def critical_curve(a, theta, n=200000):
    """Upper half (beta >= 0) of the Kerr shadow edge, from spherical photon orbits.
    Bardeen 1973, in Black Holes (Les Houches), pp. 215-239. Needs a > 0."""
    u = np.linspace(0, np.pi, n)
    r1, r2 = photon_orbit(a, 1), photon_orbit(a, -1)

    def lam_beta2(r):
        lam = -(r**3 - 3 * r**2 + a * a * r + a * a) / (a * (r - 1))
        eta = r**3 * (4 * a * a - r * (r - 3)**2) / (a * a * (r - 1)**2)
        return lam, eta + (a * math.cos(theta))**2 - (lam / math.tan(theta))**2

    # Only part of [r1, r2] reaches an off-equator camera: find beta = 0 at both ends.
    r = r1 + (r2 - r1) * (1 - np.cos(u)) / 2
    ok = np.flatnonzero(lam_beta2(r)[1] > 0)
    f = lambda x: lam_beta2(x)[1]
    lo = brentq(f, r[ok[0] - 1], r[ok[0]], xtol=1e-15) if ok[0] > 0 else r1
    hi = brentq(f, r[ok[-1]], r[ok[-1] + 1], xtol=1e-15) if ok[-1] < n - 1 else r2
    r = lo + (hi - lo) * (1 - np.cos(u)) / 2
    lam, b2 = lam_beta2(r)
    return np.column_stack([-lam / math.sin(theta), np.sqrt(np.maximum(b2, 0))])


def distance_to_curve(pts, curve):
    """Shortest distance from each point to a polyline."""
    out = np.full(len(pts), np.inf)
    _, near = cKDTree(curve).query(pts)
    for s in (-1, 0):
        i = np.clip(near + s, 0, len(curve) - 2)
        p, d = curve[i], curve[i + 1] - curve[i]
        t = np.clip(((pts - p) * d).sum(1) / np.maximum((d * d).sum(1), 1e-300), 0, 1)
        out = np.minimum(out, np.hypot(*(pts - p - t[:, None] * d).T))
    return out


def shadow_edge(trace_rays, a, rcam, theta, psi, tol, iters=60):
    """Bisect captured/escaped along screen angles psi. Returns alpha, beta (from the
    edge ray's lam, eta) and the screen position sx, sy."""
    x0 = 2 * a * math.sin(theta) / rcam          # start inside the displaced shadow
    c, s = np.cos(psi), np.sin(psi)
    lo, hi = np.zeros_like(psi), np.full_like(psi, 12 / rcam)
    ends = [trace_rays(a, rcam, theta, x0 + q * c, q * s, tol)["status"] for q in (lo, hi)]
    assert (ends[0] == 0).all() and (ends[1] == 1).all(), "bad bisection bracket"
    for _ in range(iters):
        mid = (lo + hi) / 2
        st = trace_rays(a, rcam, theta, x0 + mid * c, mid * s, tol)["status"]
        assert np.isin(st, (0, 1)).all(), "unresolved ray at the shadow edge"
        lo, hi = np.where(st == 0, mid, lo), np.where(st == 0, hi, mid)
    q = (lo + hi) / 2
    sx, sy = x0 + q * c, q * s
    o = trace_rays(a, rcam, theta, sx, sy, tol)
    b2 = o["eta"] + (a * math.cos(theta))**2 - (o["lam"] / math.tan(theta))**2
    return dict(alpha=-o["lam"] / math.sin(theta), beta=np.sign(sy) * np.sqrt(np.maximum(b2, 0)),
                sx=sx, sy=sy, lam=o["lam"], eta=o["eta"])


# ---------- independent ray integrator ----------------------------------------
# Kerr-Schild form g = eta + f l l (Kerr 1963; Visser arXiv:0706.0622), signature -+++.
# Rays are followed into the past, so they meet the past horizon. The outgoing form is
# regular there: l = (1, -(r x - a y)/(r^2+a^2), -(r y + a x)/(r^2+a^2), -z/r),
# x + i y = (r - i a) sin(theta) exp(i phi_ks), phi_ks = phi_BL - int a/Delta dr.

def ks_f_l(x, y, z, a):
    """f and the spatial part of l; works for complex input (for derivatives)."""
    b = x * x + y * y + z * z - a * a
    r = cmath.sqrt((b + cmath.sqrt(b * b + 4 * a * a * z * z)) / 2)
    d = r * r + a * a
    return 2 * r**3 / (r**4 + a * a * z * z), -(r * x - a * y) / d, -(r * y + a * x) / d, -z / r


def ks_radius(x, y, z, a):
    b = x * x + y * y + z * z - a * a
    return math.sqrt((b + math.sqrt(b * b + 4 * a * a * z * z)) / 2)


def ks_rhs(_, s, a):
    """Hamilton's equations for H = (eta^mn p_m p_n - f (l^m p_m)^2)/2, state x,y,z,px,py,pz,pt.
    Position derivatives use the complex step, so no hand-derived formula can be wrong."""
    x, y, z, px, py, pz, pt = (float(v) for v in s)
    f, lx, ly, lz = (v.real for v in ks_f_l(x, y, z, a))
    u = -pt + lx * px + ly * py + lz * pz        # l^m p_m, with l^t = -l_t = -1
    e = 1e-30
    g = []
    for dx, dy, dz in ((e, 0, 0), (0, e, 0), (0, 0, e)):
        F, LX, LY, LZ = ks_f_l(x + 1j * dx, y + 1j * dy, z + 1j * dz, a)
        U = -pt + LX * px + LY * py + LZ * pz
        g.append((F * U * U).imag / e / 2)       # dp_i/ds = -dH/dx^i
    return [px - f * u * lx, py - f * u * ly, pz - f * u * lz, *g, 0.0]


def bl_metric(r, th, a):
    """Boyer-Lindquist g_tt, g_tphi, g_phiphi, g_rr, g_thth."""
    s2 = math.sin(th)**2
    S, D = r * r + (a * math.cos(th))**2, r * r - 2 * r + a * a
    return (-(1 - 2 * r / S), -2 * a * r * s2 / S,
            (r * r + a * a + 2 * a * a * r * s2 / S) * s2, S / D, S)


def phi_shift(r, a):
    """int_inf^r a/Delta dr, for a < 1."""
    q = math.sqrt(1 - a * a)
    return a / (2 * q) * math.log((r - 1 - q) / (r - 1 + q))


def ks_trace(a, rcam, th, sx, sy, rtol=1e-12, rfar=1e6):
    """Trace one ray from a zero-angular-momentum camera at phi_BL = 0."""
    gtt, gtp, gpp, grr, gthth = bl_metric(rcam, th, a)
    om = -gtp / gpp
    N = math.sqrt(-(gtt + om * gtp))
    q = 1 / math.sqrt(1 + sx * sx + sy * sy)
    # past-directed vector k = -u + d: d points at the hole, +phi is screen right, -theta is up
    kt = -1 / N
    kr, kth, kph = -q / math.sqrt(grr), -sy * q / math.sqrt(gthth), -om / N + sx * q / math.sqrt(gpp)
    D = rcam**2 - 2 * rcam + a * a
    kT, kP = kt - 2 * rcam / D * kr, kph - a / D * kr
    st, ct, P = math.sin(th), math.cos(th), -phi_shift(rcam, a)
    e = (rcam - 1j * a) * cmath.exp(1j * P)
    pos = [(st * e).real, (st * e).imag, rcam * ct]
    v = kr * st * cmath.exp(1j * P) + kth * ct * e + 1j * kP * st * e
    k = [v.real, v.imag, kr * ct - rcam * st * kth]
    f, *l = (w.real for w in ks_f_l(*pos, a))
    ldotk = kT + sum(i * j for i, j in zip(l, k))
    p = [k[i] + f * ldotk * l[i] for i in range(3)]
    pt = -kT + f * ldotk
    y0 = [*pos, *p, pt]

    rh = 1 + math.sqrt(1 - a * a)
    hor = lambda _, s: ks_radius(*s[:3], a) - rh
    far = lambda _, s: ks_radius(*s[:3], a) - rfar
    eq = lambda _, s: s[2]
    hor.terminal = far.terminal = True
    sol = solve_ivp(lambda t, s: ks_rhs(t, s, a), (0, 1e9), y0, method="DOP853", rtol=rtol,
                    atol=1e-13, events=(hor, far, eq))

    def constants(s):
        x, y, z, px, py, pz, pt = s
        r = ks_radius(x, y, z, a)
        ct = z / r
        st = math.sqrt(max(1 - ct * ct, 1e-300))
        L = (x * py - y * px) / -pt
        pth = (ct / st * (x * px + y * py) - r * st * pz) / pt
        return L, pth**2 + ct * ct * (L * L / st**2 - a * a)   # Carter 1968, null, E = 1

    lam, eta = constants(sol.y[:, 0])
    c = np.array([constants(s) for s in sol.y.T])
    scale = 1 + math.sqrt(abs(eta) + lam * lam)
    out = dict(status=0 if len(sol.t_events[0]) else 1 if len(sol.t_events[1]) else 2,
               lam=lam, eta=eta, gcam=1 / abs(pt),
               dlam=np.abs(c[:, 0] - lam).max() / scale, deta=np.abs(c[:, 1] - eta).max() / scale**2,
               nhit=len(sol.t_events[2]), r1=0.0, phi1=0.0, sky=np.zeros(3))
    if out["nhit"]:
        s = sol.y_events[2][0]
        r = ks_radius(*s[:3], a)
        out["r1"] = r
        out["phi1"] = cmath.phase(complex(s[0], s[1]) / (r - 1j * a)) + (phi_shift(r, a) if r > rh else 0)
    if out["status"] == 1:                       # photon came from here: direction of motion of k
        d = np.array(ks_rhs(0, sol.y[:, -1], a)[:3])
        out["sky"] = d / np.linalg.norm(d)
    return out


# ---------- equatorial circular orbits, from the metric alone ------------------

def eq_metric(r, a):
    """g_tt, g_tphi, g_phiphi at the equator (Boyer-Lindquist)."""
    return -(1 - 2 / r), -2 * a / r, r * r + a * a + 2 * a * a / r


def d_dr(fun, r):
    """Complex-step derivative of a tuple of functions."""
    return [v.imag / 1e-30 for v in fun(r + 1e-30j)]


def orbit(r, a):
    """Prograde circular geodesic: (omega, ut, E, L). omega solves the radial geodesic
    equation g_tt,r + 2 w g_tphi,r + w^2 g_phiphi,r = 0; ut follows from u.u = -1."""
    dt, dtp, dp = d_dr(lambda x: eq_metric(x, a), r)
    om = (-dtp + math.sqrt(dtp**2 - dt * dp)) / dp
    gtt, gtp, gpp = eq_metric(r, a)
    ut = 1 / math.sqrt(-(gtt + 2 * om * gtp + om * om * gpp))
    return om, ut, -ut * (gtt + om * gtp), ut * (gtp + om * gpp)


def isco_formula(a):
    """Bardeen, Press & Teukolsky 1972, eq. 2.21 (prograde)."""
    z1 = 1 + (1 - a * a)**(1 / 3) * ((1 + a)**(1 / 3) + (1 - a)**(1 / 3))
    z2 = math.sqrt(3 * a * a + z1 * z1)
    return 3 + z2 - math.sqrt((3 - z1) * (3 + z1 + 2 * z2))


def isco_numeric(a):
    """Where the second r-derivative of the radial potential vanishes on circular orbits.
    -g_rr rdot^2 = 1 + (E^2 g_phiphi + 2 E L g_tphi + L^2 g_tt)/(g_tt g_phiphi - g_tphi^2)."""
    import mpmath as mp
    with mp.workdps(40):
        a_ = mp.mpf(a)

        def second(r):
            r = mp.mpf(r)
            d = [mp.diff(lambda x, i=i: eq_metric(x, a_)[i], r) for i in range(3)]
            om = (-d[1] + mp.sqrt(d[1]**2 - d[0] * d[2])) / d[2]
            gtt, gtp, gpp = eq_metric(r, a_)
            ut = 1 / mp.sqrt(-(gtt + 2 * om * gtp + om**2 * gpp))
            E, L = -ut * (gtt + om * gtp), ut * (gtp + om * gpp)

            def V(x):
                t, m, p = eq_metric(x, a_)
                return (E * E * p + 2 * E * L * m + L * L * t) / (t * p - m * m)
            return mp.diff(V, r, 2)
        # scan outward from just outside the prograde photon orbit for the sign change
        lo = mp.mpf(photon_orbit(a, 1)) + mp.mpf("1e-3") * (1 - a_)**mp.mpf("0.5")
        xs = [lo * (mp.mpf(9) / lo)**(mp.mpf(i) / 60) for i in range(61)]
        v = [second(x) for x in xs]
        i = max(j for j in range(60) if v[j] * v[j + 1] < 0)
        return float(mp.findroot(second, (xs[i], xs[i + 1]), solver="anderson", tol=1e-25))


def page_thorne(r, a):
    """Flux per unit area for Mdot = 1: Page & Thorne 1974, ApJ 191, 499, eqs. 11b, 12,
    F = -omega' / (4 pi r (E - omega L)^2) * int_isco^r (E - omega L) L' dr."""
    ri = isco_formula(a)

    def slopes(x):
        h = 1e-4 * x
        p = [orbit(x + k * h, a) for k in (-2, -1, 1, 2)]
        return [(p[0][i] - 8 * p[1][i] + 8 * p[2][i] - p[3][i]) / (12 * h) for i in (0, 3)]

    def integrand(x):
        om, _, E, L = orbit(x, a)
        return (E - om * L) * slopes(x)[1]
    I = quad(integrand, ri, r, epsabs=1e-13, epsrel=1e-10, limit=200)[0]
    om, _, E, L = orbit(r, a)
    return -slopes(r)[0] / (4 * math.pi * r * (E - om * L)**2) * I


def redshift_contraction(r, a, lam, gcam):
    """g = (u.p)_camera / (u.p)_disk with p_t = -1, p_phi = lam; gcam = camera energy / E."""
    om, ut, _, _ = orbit(r, a)
    return gcam / -(ut * -1.0 + ut * om * lam)
