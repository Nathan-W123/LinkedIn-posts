"""Static scene for the ray tracer: Monaco terrain, buildings, road, barriers, yachts -> video/build/scene.bin.

Geometry is from OpenStreetMap and EU-DEM. Decorative and NOT data: yachts, trees, lit windows, and the heights of
buildings that carry no height or level tag. Buildings are cut away over the road so the tunnel is visible.
"""
import gzip, json, math, os, struct, sys
import cv2, numpy as np, mapbox_earcut as earcut
from scipy.ndimage import gaussian_filter, map_coordinates, distance_transform_edt
from scipy.interpolate import CubicSpline
from scipy.spatial import cKDTree
from shapely.geometry import LinearRing, Polygon, LineString, Point, box as sbox
from shapely.ops import unary_union
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, "data")); sys.path.insert(0, HERE)
import build_track as bt, car_model
GROUND, ROAD, BARRIER, WALL, ROOF, YACHT, YWIN, TREE = 0, 1, 2, 3, 4, 5, 6, 7
X0, Y0, NX, NY = -1100, -1080, 2200, 2160                 # 1 m mask raster (origin and size)
rng = np.random.default_rng(7)
T = np.genfromtxt(os.path.join(ROOT, "data/processed/track.csv"), delimiter=",", names=True)
C, N, HW, Z, S = np.c_[T["x"], T["y"]], np.c_[T["nx"], T["ny"]], T["half_width"], T["z"], T["s"]
LEN = S[-1] + S[1]
UP = 4                                                    # finer track for smooth drawing; same periodic curve
_u, _k = np.linspace(0, LEN, UP * len(S), endpoint=False), np.r_[S, LEN]
_f = lambda a: CubicSpline(_k, np.concatenate([a, a[:1]]), bc_type="periodic")(_u)
C, N, HW, Z, S = _f(C), _f(N), _f(HW), _f(Z), _u; N /= np.linalg.norm(N, axis=1, keepdims=True)
OSM = json.load(gzip.open(os.path.join(ROOT, "data/raw/osm_monaco.json.gz"), "rt"))["elements"]


def xy(geom):
    return np.c_[bt.local([q["lon"] for q in geom], [q["lat"] for q in geom])]


def dem():
    xs, ys = range(17058, 17062), range(11946, 11950)
    M = np.block([[(lambda a: a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768)(
        np.array(Image.open(f"{ROOT}/data/raw/terr_15_{x}_{y}.png").convert("RGB"), float)) for x in xs] for y in ys])
    M = gaussian_filter(M, 5)
    def f(x, y):
        la = bt.LAT0 + np.degrees(np.asarray(y) / bt.R); lo = bt.LON0 + np.degrees(np.asarray(x) / bt.R / math.cos(math.radians(bt.LAT0)))
        n = 2**15; px = ((lo + 180) / 360 * n - xs[0]) * 256 - .5
        py = ((1 - np.arcsinh(np.tan(np.radians(la))) / math.pi) / 2 * n - ys[0]) * 256 - .5
        return map_coordinates(M, [py, px], order=1, mode="nearest")
    return f


def land_mask():
    """Flood fill from the sea and the harbor, stopped by the mapped coastline."""
    img = np.zeros((NY, NX), np.uint8)
    for e in OSM:
        if e.get("tags", {}).get("natural") == "coastline":
            cv2.polylines(img, [np.round((xy(e["geometry"]) - [X0, Y0]) * 16).astype(np.int32)], False, 255, 1, cv2.LINE_8, 4)
    m = np.zeros((NY + 2, NX + 2), np.uint8)
    for sx, sy in ((900, -600), (60, -100)):
        if img[sy - Y0, sx - X0] == 0:
            cv2.floodFill(img, m, (sx - X0, sy - Y0), 128)
    land = np.where(img == 128, 0, 1).astype(np.uint8)
    piers = np.zeros_like(land); parks = np.zeros_like(land)
    for e in OSM:
        t = e.get("tags", {})
        if t.get("man_made") in ("pier", "breakwater") and "geometry" in e:
            q = np.round((xy(e["geometry"]) - [X0, Y0]) * 16).astype(np.int32)
            if len(q) > 3 and (q[0] == q[-1]).all():
                cv2.fillPoly(piers, [q], 1, cv2.LINE_8, 4)
            else:
                cv2.polylines(piers, [q], False, 1, 3, cv2.LINE_8, 4)
        if t.get("leisure") in ("park", "garden") and "geometry" in e:
            cv2.fillPoly(parks, [np.round((xy(e["geometry"]) - [X0, Y0]) * 16).astype(np.int32)], 1, cv2.LINE_8, 4)
        if t.get("leisure") == "swimming_pool" and "geometry" in e and xy(e["geometry"])[0, 0] < 0:
            cv2.fillPoly(parks, [np.round((xy(e["geometry"]) - [X0, Y0]) * 16).astype(np.int32)], 2, cv2.LINE_8, 4)
    a, b, c, d = (v - o for v, o in ((335, X0), (505, X0), (385, Y0), (540, Y0)))  # hairpin gardens: decorative planting
    parks[c:d, a:b] = np.where(land[c:d, a:b] > 0, 1, 0)
    return np.maximum(land, piers), parks


class Scene:
    def __init__(self):
        self.v, self.uv, self.n, self.f, self.m, self.a = [], [], [], [], [], []; self.c = 0

    def add(self, v, f, mat, uv=None, aux=0., n=None):
        v = np.asarray(v, np.float32); f = np.asarray(f, np.int32)
        self.v.append(v); self.uv.append(np.zeros((len(v), 2), np.float32) if uv is None else np.asarray(uv, np.float32))
        self.n.append(np.zeros_like(v) if n is None else np.asarray(n, np.float32))
        self.f.append(f + self.c); self.c += len(v)
        self.m.append(np.full(len(f), mat, np.int32) if np.isscalar(mat) else np.asarray(mat, np.int32))
        self.a.append(np.broadcast_to(np.asarray(aux, np.float32), (len(f),)).copy())

    def write(self, fh):
        v, uv, n, f, m, a = (np.concatenate(q) for q in (self.v, self.uv, self.n, self.f, self.m, self.a))
        fh.write(struct.pack("<2i", len(v), len(f)))
        for q in (v, uv, n, f, m, a):
            fh.write(np.ascontiguousarray(q).tobytes())
        return len(f)


def prism(sc, poly, z0, z1, wall, roof, aux):
    for ring in [poly.exterior, *poly.interiors]:
        p = np.array(ring.coords)[:, :2]
        if len(p) < 4: continue
        k = len(p) - 1; d = np.r_[0, np.cumsum(np.hypot(*np.diff(p, axis=0).T))]
        v, uv, f = [], [], []
        for i in range(k):
            b = len(v); v += [[*p[i], z0], [*p[i + 1], z0], [*p[i + 1], z1], [*p[i], z1]]
            uv += [[d[i], z0], [d[i + 1], z0], [d[i + 1], z1], [d[i], z1]]; f += [[b, b + 1, b + 2], [b, b + 2, b + 3]]
        sc.add(v, f, wall, uv, aux)
    rings = [np.array(r.coords)[:-1, :2] for r in [poly.exterior, *poly.interiors]]
    q = np.vstack(rings); t = np.array(earcut.triangulate_float64(q, np.cumsum([len(r) for r in rings]).astype(np.uint32))).reshape(-1, 3)
    if len(t): sc.add(np.c_[q, np.full(len(q), z1)], t, roof, None, aux)


def polys(g):
    return [] if g.is_empty else [g] if g.geom_type == "Polygon" else [p for p in getattr(g, "geoms", []) if p.geom_type == "Polygon"]


def yacht(sc, x, y, h, L):
    """A simple motor yacht: tapered hull and stepped decks with a dark window band."""
    W = L * .22; k = 14; u = np.linspace(0, 1, k); hw = W / 2 * np.minimum(1, 2.6 * (1 - u))**.62
    out = np.r_[np.c_[u * L - L / 2, hw], np.c_[u[::-1] * L - L / 2, -hw[::-1]]]; c, s = math.cos(h), math.sin(h); Rm = np.array([[c, s], [-s, c]])
    def deck(scale, x0, z0, z1, m):
        p = Polygon((out * scale + [x0, 0]) @ Rm + [x, y]).buffer(0)
        for q in polys(p): prism(sc, q, z0, z1, m, YACHT, rng.random())
    H = .075 * L
    deck((1, 1), 0, -.3, H, YACHT); z = H
    for i, (sx, sy, x0) in enumerate(((.62, .80, -.08), (.42, .62, -.09), (.22, .42, -.10))[: 1 + (L > 14) + (L > 26)]):
        d = .055 * L; deck((sx, sy), x0 * L, z, z + d * .62, YWIN); deck((sx * 1.05, sy * 1.05), x0 * L, z + d * .62, z + d, YACHT); z += d


def main():
    os.makedirs(os.path.join(HERE, "build"), exist_ok=True)
    land, parks = land_mask(); D = dem(); sc = Scene(); tree = cKDTree(C)
    lk = lambda img, x, y, o: np.where((x >= X0) & (x < X0 + NX - 1) & (y >= Y0) & (y < Y0 + NY - 1),
        img[np.clip((y - Y0).astype(int), 0, NY - 1), np.clip((x - X0).astype(int), 0, NX - 1)], o)
    sea = distance_transform_edt(land); near = cv2.dilate(land, np.ones((15, 15), np.uint8))    # ground runs on past the quay; render.cpp cuts it at the coastline

    def ground(x, y):
        x, y = np.asarray(x, float), np.asarray(y, float); d = D(x, y)
        L = lk(land, x, y, (d > 2).astype(np.uint8)); Ln = lk(near, x, y, (d > 2).astype(np.uint8)); inland = lk(sea, x, y, 200.)
        z = np.maximum(d, 2.0); z = 2.0 + (z - 2.0) * np.clip((inland - 8) / 60, 0, 1)
        dist, i = tree.query(np.c_[x.ravel(), y.ravel()], k=24)               # blend to the road height
        w = 1 / (dist + .3)**6; zt = ((Z[i] * w).sum(1) / w.sum(1)).reshape(x.shape); dn = dist[:, 0].reshape(x.shape)
        b = np.clip((dn - 10) / 70, 0, 1); b = b * b * (3 - 2 * b)
        z = (zt - .08) * (1 - b) + z * b
        return np.where(Ln > 0, z, -4.0), L

    # terrain: 3 m near the circuit, coarser far out
    def patch(x0, x1, y0, y1, h, hole=None):
        gx, gy = np.meshgrid(np.arange(x0, x1 + h, h), np.arange(y0, y1 + h, h)); z, _ = ground(gx, gy)
        k, w = gx.shape; idx = np.arange(k * w).reshape(k, w)
        a, b, c, d = idx[:-1, :-1].ravel(), idx[:-1, 1:].ravel(), idx[1:, 1:].ravel(), idx[1:, :-1].ravel()
        keep = np.ones(len(a), bool)
        if hole:
            cx, cy = gx[:-1, :-1].ravel() + h / 2, gy[:-1, :-1].ravel() + h / 2
            keep = ~((cx > hole[0]) & (cx < hole[1]) & (cy > hole[2]) & (cy < hole[3]))
        zy, zx = np.gradient(z, h); nn = np.stack([-zx, -zy, np.ones_like(z)], -1).reshape(-1, 3); nn /= np.linalg.norm(nn, axis=1, keepdims=True)
        sc.add(np.c_[gx.ravel(), gy.ravel(), z.ravel()], np.vstack([np.c_[a, b, c][keep], np.c_[a, c, d][keep]]), GROUND, None, 0, nn)
    patch(-500, 700, -700, 740, 3, (334, 520, 383, 545))
    patch(334, 520, 383, 545, 1)                          # fine around the hairpin, where two roads lie at different heights
    patch(-1400, 1700, -1500, 1620, 20, (-500, 700, -700, 740))
    sc.add([[-9000, -9000, -.05], [9000, -9000, -.05], [9000, 9000, -.05], [-9000, 9000, -.05]], [[0, 1, 2], [0, 2, 3]], GROUND)

    # road and barriers. uv on the road is (s, signed lateral offset)
    n = len(C); j = np.r_[np.arange(n), 0]; ss = np.r_[S, LEN]; cols = np.linspace(-1, 1, 9)
    P = np.stack([np.c_[C[j] + (N[j].T * HW[j] * q).T, Z[j] + .05] for q in cols], 1).reshape(-1, 3)
    uv = np.stack([np.c_[ss, HW[j] * q] for q in cols], 1).reshape(-1, 2)
    f = [t for i in range(n) for k in range(8) for t in ([9 * i + k, 9 * i + k + 9, 9 * i + k + 1], [9 * i + k + 1, 9 * i + k + 9, 9 * i + k + 10])]
    sc.add(P, f, ROAD, uv)
    for g in (1, -1):
        for a, z0, z1 in ((.12, -.3, .95), (.45, -.3, .95)):
            A = C[j] + (N[j].T * (HW[j] + a) * g).T
            v = np.stack([np.c_[A, Z[j] + z0], np.c_[A, Z[j] + z1]], 1).reshape(-1, 3); u = np.stack([np.c_[ss, 0 * ss + z0], np.c_[ss, 0 * ss + z1]], 1).reshape(-1, 2)
            sc.add(v, [t for i in range(n) for t in ([2 * i, 2 * i + 2, 2 * i + 1], [2 * i + 1, 2 * i + 2, 2 * i + 3])], BARRIER, u)
        A, B = C[j] + (N[j].T * (HW[j] + .12) * g).T, C[j] + (N[j].T * (HW[j] + .45) * g).T
        v = np.stack([np.c_[A, Z[j] + .95], np.c_[B, Z[j] + .95]], 1).reshape(-1, 3); u = np.stack([np.c_[ss, 0 * ss + .95]] * 2, 1).reshape(-1, 2)
        sc.add(v, [t for i in range(n) for t in ([2 * i, 2 * i + 2, 2 * i + 1], [2 * i + 1, 2 * i + 2, 2 * i + 3])], BARRIER, u)

    # street lamps every 32 m on alternating sides (decorative)
    for k in range(int(LEN // 32)):
        i = int(k * 32 / LEN * n) % n; g = 1 if k & 1 else -1; a = C[i] + N[i] * g * (HW[i] + .8); tt = np.array([N[i][1], -N[i][0]])
        def bx(c, hx, hy, z0, z1, m):
            q = Polygon([c + N[i] * sx * hx + tt * sy * hy for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]); prism(sc, q, z0, z1, m, m, 0)
        bx(a, .07, .07, Z[i] - .5, Z[i] + 7.4, 8); bx(a - N[i] * g * .65, .75, .05, Z[i] + 7.34, Z[i] + 7.44, 8); bx(a - N[i] * g * 1.2, .32, .13, Z[i] + 7.25, Z[i] + 7.34, 9)

    # buildings
    corridor = unary_union([LineString(C[np.arange(i, i + 81) % n]).buffer(HW[np.arange(i, i + 81) % n].max() + 3.5) for i in range(0, n, 80)])
    wide = unary_union([LineString(C[k]).buffer(16) for k in [np.flatnonzero((S > 1180) & (S < 1500))]]).union(corridor)
    count = 0; low = []
    for e in OSM:
        t = e.get("tags", {})
        if "building" not in t: continue
        rings = [(e["geometry"], "outer")] if "geometry" in e else [(m["geometry"], m["role"]) for m in e.get("members", []) if "geometry" in m]
        outer = [Polygon(xy(g)).buffer(0) for g, r in rings if r != "inner" and len(g) > 3]; inner = [Polygon(xy(g)).buffer(0) for g, r in rings if r == "inner" and len(g) > 3]
        if not outer: continue
        g = unary_union(outer).difference(unary_union(inner)) if inner else unary_union(outer)
        if g.area < 25: continue
        r = np.random.default_rng(e["id"] % 2**32)
        try: h = float(t["height"])
        except (KeyError, ValueError):
            try: h = float(t["building:levels"]) * 3.2
            except (KeyError, ValueError): h = 6 + 16 * r.random() if g.area > 150 else 4 + 6 * r.random()
        cx, cy = g.centroid.x, g.centroid.y
        if 335 < cx < 520 and 385 < cy < 545: h = 7.            # lowered so the hairpin stays in view
        for p in polys(g.difference(wide if h == 7. else corridor).simplify(.3)):
            if p.area < 25: continue
            q = np.array(p.exterior.coords); z, L = ground(q[:, 0], q[:, 1])
            if L.mean() < .3: continue
            if h == 7.: low.append(p.buffer(3))
            prism(sc, p, float(z.min()) - 1, float(z.min()) + h, WALL, ROOF, r.random()); count += 1

    # trees in the mapped parks and gardens
    ys, xs = np.nonzero(parks[::1] == 1); pick = rng.permutation(len(xs)); used = []; corr = corridor.buffer(3)
    blds = 0
    hp = [i for i in pick if 335 < xs[i] + X0 < 505 and 385 < ys[i] + Y0 < 540][:900]
    for i in [*hp, *pick[:7000]]:
        x, y = xs[i] + X0, ys[i] + Y0
        if used and np.min(np.hypot(*(np.array(used) - [x, y]).T)) < 5 or corr.contains(Point(x, y)) or any(q.contains(Point(x, y)) for q in low): continue
        used.append((x, y))
        if len(used) > 900: break
    if used:
        z, _ = ground(np.array(used)[:, 0], np.array(used)[:, 1])
        for (x, y), z0 in zip(used, z):
            r = 1.8 + 1.8 * rng.random(); h = 2.2 + 1.6 * rng.random(); k = 14; v = [[x, y, z0 + h + 1.05 * r]]; f = []
            tube = [[x + .16 * math.cos(b), y + .16 * math.sin(b), z0 + zz] for zz in (-3., h) for b in (0, 2.1, 4.2)]
            sc.add(tube, [t for b in range(3) for t in ([b, (b + 1) % 3, b + 3], [(b + 1) % 3, (b + 1) % 3 + 3, b + 3])], TREE, None, 0.)
            for a, (rr, zz) in enumerate(((.55, .85), (.9, .45), (1, 0), (.8, -.45), (.35, -.7))):
                v += [[x + r * rr * (.9 + .22 * rng.random()) * math.cos(6.283 * b / k), y + r * rr * math.sin(6.283 * b / k), z0 + h + r * zz] for b in range(k)]
            f = [[0, 1 + b, 1 + (b + 1) % k] for b in range(k)] + [q for a in range(4) for b in range(k) for q in
                ([1 + a * k + b, 1 + a * k + k + b, 1 + a * k + (b + 1) % k], [1 + a * k + (b + 1) % k, 1 + a * k + k + b, 1 + a * k + k + (b + 1) % k])]
            nn = np.array(v) - [x, y, z0 + h]; sc.add(v, f, TREE, None, rng.random(), nn / np.linalg.norm(nn, axis=1, keepdims=True))

    # yachts: moored stern-to along quays and piers inside the harbor
    hb = Polygon([(-215, 25), (430, 125), (480, -30), (300, -330), (0, -400), (-90, -400), (-160, -240), (-215, -110)])
    dist = distance_transform_edt(land == 0); gy_, gx_ = np.gradient(gaussian_filter(dist, 2)); placed = []
    cand = [(x, y) for x in range(-215, 480, 3) for y in range(-400, 125, 3)]
    rng.shuffle(cand)
    for L in [48, 44, 40, 40, 36, 36, 34, 32, 32, 30, 30, 30] + [26] * 14 + [20] * 40 + [14] * 120:
        for x, y in cand[: 9000]:
            d = dist[y - Y0, x - X0]
            if abs(d - (L / 2 + 2.5)) > 1.6 or not hb.contains(Point(x, y)): continue
            h = math.atan2(gy_[y - Y0, x - X0], gx_[y - Y0, x - X0]); u = np.array([math.cos(h), math.sin(h)])
            B = LineString([np.array([x, y]) - u * L / 2, np.array([x, y]) + u * L / 2]).buffer(L * .11 + .9, cap_style="flat")
            ok = all(dist[int(q[1]) - Y0, int(q[0]) - X0] > 0 for q in B.exterior.coords)
            if ok and not any(B.intersects(q) for q in placed):
                placed.append(B); yacht(sc, x, y, h, L); cand = [c for c in cand if abs(c[0] - x) + abs(c[1] - y) > L * .2]; break

    # lookup: nearest track position for any ground point (s, signed lateral), 1 m raster
    gx, gy = np.meshgrid(X0 + np.arange(NX) + .5, Y0 + np.arange(NY) + .5); q = np.c_[gx.ravel(), gy.ravel()]
    d, i = tree.query(q, distance_upper_bound=60); s = np.full(len(q), -1.); lat = np.full(len(q), 1e3); k = np.isfinite(d)
    r = q[k] - C[i[k]]; Tn = np.c_[N[i[k], 1], -N[i[k], 0]]; s[k] = (S[i[k]] + (r * Tn).sum(1)) % LEN; lat[k] = (r * N[i[k]]).sum(1)
    lat[k] = np.where(np.abs(lat[k]) + 1 < d[k], np.sign(lat[k]) * d[k], lat[k])
    with open(os.path.join(HERE, "build/scene.bin"), "wb") as fh:
        nt = sc.write(fh)
        fh.write(struct.pack("<4i", X0, Y0, NX, NY)); fh.write(land.tobytes()); fh.write(parks.tobytes())
        fh.write(s.astype(np.float32).tobytes()); fh.write(lat.astype(np.float32).tobytes())
        fh.write(struct.pack("<i", n)); fh.write(np.c_[C, Z, N, HW].astype(np.float32).tobytes()); fh.write(struct.pack("<f", LEN))
        P = car_model.parts(); fh.write(struct.pack("<i", len(P)))
        for (v, nn, f, m), off in P:
            c = Scene(); c.add(v, f, m, None, 0, nn); c.write(fh)
            fh.write(struct.pack("<3fi", *(off[:3] if off else (0, 0, 0)), 0 if off is None else 2 if off[3] else 1))
    print("triangles", nt, "buildings", count, "trees", len(used), "yachts", len(placed))
    cv2.imwrite(os.path.join(HERE, "build/mask.png"), (land * 120 + (parks > 0) * 100)[::-1])


if __name__ == "__main__":
    main()
