"""OSM ways + published widths -> data/processed/track.csv (smooth, evenly spaced centerline).

Columns: s,x,y,z,nx,ny,kappa,half_width   (n points to the LEFT of travel; kappa>0 turns left)
"""
import gzip, json, os
import numpy as np
from scipy.interpolate import CubicSpline, PchipInterpolator
from scipy.sparse import diags, identity
from scipy.sparse.linalg import spsolve

HERE = os.path.dirname(os.path.abspath(__file__))
LAT0, LON0, R = 43.7365, 7.4245, 6371008.8      # local tangent plane origin, mean Earth radius
OFFICIAL_LENGTH = 3337.0
DS = 2.0                                        # output spacing target [m]
MAX_DEV = 1.0                                   # smoothing may move the mapped line by at most this [m]
# OSM ways of relation 148194 in driving order from Rascasse; pit lane, pit exit and two stub ways left out.
WAYS = [1081401617, 168681959, 60767229, 4226740, 1019174508, 166399479, 1453878835, 1081401616, 157719644,
        254596486, 161775592, 1082515450, 161752645, 4229658, 4230009, 4230006, 434567309, 166399501,
        568187257, 4230007, 1148675745, 1470365906, 1470365907, 1148199871, 41929969, 4230891, 1230247123,
        160004393, 4229536, 1451501763, 348019480, 1081401613, 485746484, 503475642, 1081401614, 214636589,
        1081401615, 39839529]
# Landmarks in local metres: name, x, y, full road width [m], road height [m].
# Widths: 12 m start straight, about 8 m hairpin and Tabac, 8.9 m Portier, 9-10 m elsewhere, narrowest after the
# pool (see SOURCES.md). Heights: rounded estimates scaled to the published 42 m range. Used for the scenery and
# for one sensitivity run only.
LANDMARKS = [
    ("start_finish", -258, -195, 12.0, 5.0), ("straight_end", -250, 0, 12.0, 6.5),
    ("sainte_devote", -236, 50, 10.0, 8.0), ("beau_rivage", -40, 94, 9.5, 22.0),
    ("ostende_top", 154, 153, 9.5, 37.0), ("massenet", 265, 205, 9.5, 42.5),
    ("casino", 215, 332, 9.5, 44.5), ("casino_exit", 280, 435, 9.5, 41.0),
    ("mirabeau", 346, 513, 9.0, 34.0), ("mirabeau_exit", 372, 470, 8.5, 29.0),
    ("hairpin", 412, 412, 8.0, 21.0), ("hairpin_exit", 400, 455, 8.5, 17.0),
    ("mirabeau_bas", 387, 480, 8.9, 13.5), ("portier", 468, 505, 8.9, 8.0),
    ("tunnel_mid", 400, 240, 9.5, 5.5), ("tunnel_exit", 225, 115, 9.5, 4.0),
    ("chicane", 77, 72, 9.5, 2.8), ("quay", -60, 48, 9.5, 2.5), ("tabac", -180, 30, 8.0, 2.5),
    ("pool_in", -213, -118, 8.0, 2.5), ("pool_mid", -182, -165, 8.0, 2.5), ("pool_out", -180, -285, 8.0, 2.5),
    ("rascasse_in", -125, -405, 7.5, 2.5), ("rascasse", -82, -440, 9.0, 2.5),
    ("noghes", -160, -455, 9.5, 3.5), ("noghes_exit", -187, -404, 11.0, 4.0)]


def local(lon, lat):
    return (R * np.radians(np.asarray(lon) - LON0) * np.cos(np.radians(LAT0)), R * np.radians(np.asarray(lat) - LAT0))


def raw_centerline():
    osm = json.load(gzip.open(os.path.join(HERE, "raw/osm_monaco.json.gz"), "rt"))["elements"]
    rel = next(e for e in osm if e["id"] == 148194)
    geo = {m["ref"]: m["geometry"] for m in rel["members"] if m["type"] == "way"}
    pts = []
    for i, w in enumerate(WAYS):
        x, y = local([q["lon"] for q in geo[w]], [q["lat"] for q in geo[w]])
        p = np.c_[x, y]
        ref = pts[-1] if pts else np.array([-122.5, -457.8])
        if np.hypot(*(p[-1] - ref)) < np.hypot(*(p[0] - ref)):
            p = p[::-1]
        pts += list(p if not pts else p[1:] if np.hypot(*(p[0] - ref)) < .5 else p)
    return np.array(pts[:-1]) if np.hypot(*(pts[0] - pts[-1])) < .5 else np.array(pts)


def resample(p, n):
    q = np.vstack([p, p[:1]]); d = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
    t = np.linspace(0, d[-1], n, endpoint=False)
    return np.c_[np.interp(t, d, q[:, 0]), np.interp(t, d, q[:, 1])], d[-1]


def smooth(p, lam):
    """Periodic least squares: stay near the map, penalise the third difference (curvature change)."""
    n = len(p)
    D = diags([-1.0, 1.0, 1.0], [0, 1, -(n - 1)], shape=(n, n)).tocsc()
    D3 = D @ D @ D
    A = (identity(n) + lam * (D3.T @ D3)).tocsc()
    return np.c_[spsolve(A, p[:, 0]), spsolve(A, p[:, 1])]


def spline_track(p, n):
    for _ in range(4):                                     # iterate to even arc-length spacing
        q = np.vstack([p, p[:1]]); u = np.r_[0, np.cumsum(np.hypot(*np.diff(q, axis=0).T))]
        cs = CubicSpline(u, q, bc_type="periodic")
        f = np.linspace(0, u[-1], 40 * n + 1); g = cs(f)
        L = np.r_[0, np.cumsum(np.hypot(*np.diff(g, axis=0).T))]
        t = np.interp(np.linspace(0, L[-1], n, endpoint=False), L, f)
        p = cs(t)
    d1, d2 = cs(t, 1), cs(t, 2); sp = np.hypot(*d1.T)
    T = d1 / sp[:, None]
    return p, L[-1], np.c_[-T[:, 1], T[:, 0]], (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]) / sp**3


def build(ds=DS):
    raw = raw_centerline()
    dense, Lraw = resample(raw, 3400)
    lo, hi = 0.0, 8.0                                      # largest log10(lambda) inside the deviation limit
    for _ in range(30):
        mid = .5 * (lo + hi)
        dev = np.hypot(*(smooth(dense, 10**mid) - dense).T).max()
        lo, hi = (mid, hi) if dev < MAX_DEV else (lo, mid)
    sm = smooth(dense, 10**lo)
    sf = np.argmin(np.hypot(sm[:, 0] - LANDMARKS[0][1], sm[:, 1] - LANDMARKS[0][2]))
    sm = np.roll(sm, -sf, axis=0)
    n = int(round(Lraw / ds))
    p, L, nrm, kap = spline_track(sm, n)
    s = np.arange(n) * L / n
    ks = []
    for name, x, y, w, z in LANDMARKS:
        i = np.argmin(np.hypot(p[:, 0] - x, p[:, 1] - y)); ks.append((s[i], w, z, name))
    ks[0] = (0.0,) + ks[0][1:]
    assert all(a[0] < b[0] for a, b in zip(ks, ks[1:])), ks
    sk = np.array([k[0] for k in ks] + [L]); per = lambda j: np.array([k[j] for k in ks] + [ks[0][j]])
    w = PchipInterpolator(sk, per(1))(s); z = PchipInterpolator(sk, per(2))(s)
    return dict(s=s, p=p, z=z, n=nrm, kappa=kap, hw=w / 2, L=L, Lraw=Lraw, lam=10**lo, landmarks=ks)


if __name__ == "__main__":
    t = build()
    os.makedirs(os.path.join(HERE, "processed"), exist_ok=True)
    np.savetxt(os.path.join(HERE, "processed/track.csv"),
               np.c_[t["s"], t["p"], t["z"], t["n"], t["kappa"], t["hw"]], delimiter=",", fmt="%.6f",
               header="s,x,y,z,nx,ny,kappa,half_width", comments="")
    b = np.array(json.load(open(os.path.join(HERE, "raw/bacinger_mc-1929.geojson")))["features"][0]["geometry"]["coordinates"])
    bx = np.c_[local(b[:, 0], b[:, 1])]; Lb = np.hypot(*np.diff(bx, axis=0).T).sum()
    info = dict(length_m=t["L"], official_length_m=OFFICIAL_LENGTH, length_error_pct=100 * (t["L"] / OFFICIAL_LENGTH - 1),
                raw_osm_length_m=t["Lraw"], bacinger_length_m=Lb, points=len(t["s"]), max_smoothing_shift_m=MAX_DEV,
                min_radius_m=1 / np.abs(t["kappa"]).max(), landmarks_s={k[3]: round(float(k[0]), 1) for k in t["landmarks"]})
    json.dump(info, open(os.path.join(HERE, "processed/track_info.json"), "w"), indent=1)
    print(json.dumps(info, indent=1))
