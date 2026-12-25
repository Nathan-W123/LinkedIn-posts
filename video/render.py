"""Render the text-free frames of the Moon-forming impact video from moonsim snapshots.

python3 video/render.py runs/NAME/impact                      all frames, skipping those already written
python3 video/render.py runs/NAME/impact --frames 0:120       one chunk
python3 video/render.py runs/NAME/impact --at 0 5.5 --scale 0.5 --out /tmp/x      stills at video seconds
"""
import argparse, bisect, ctypes, glob, os, sys, time
import cv2
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, map_coordinates
from scipy.spatial import cKDTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
from moonio import HOUR, read_snapshot

W, H, FPS = 1080, 1350, 30
CENTRE_Y = 0.60          # where the camera target sits, as a fraction of frame height (text is on top)
FOV = 30                 # degrees across the frame width

# Each shot is a table of keyframes joined smoothly; between shots there is a cut.
# sec: video time | t: simulation hours | view: Mm across the frame at the target
# x, y: camera target in Mm | trk: 0 = target is relative to the centre of mass, 1 = to the planet
# az, el: camera direction in degrees (el 90 = straight down the spin axis) | exp: exposure
SHOTS = [
    #  sec    t     view   x     y    trk   az   el   exp
    [[ 0.0,  1.14,  19,   3.4,  0.4,  0,   -30,  34,  1.25],
     [ 3.5,  1.42,  22,   3.0,  1.6,  0,   -20,  38,  1.1]],
    [[ 3.5,  0.25,  32,   8.0, -7.0,  0,   -72,  32,  1.0],
     [ 7.9,  1.02,  22,   3.5,  0.3,  0,   -42,  34,  1.0],
     [10.3,  1.35,  26,  -0.3,  3.0,  0,   -18,  40,  1.0],
     [12.2,  1.95,  34,  -4.0,  3.4,  0,    20,  45,  0.8],
     [13.3,  2.75,  44,  -7.5,  2.6,  0,    40,  44,  0.6],
     [14.4,  4.30,  44,  -4.0,  1.5,  0,    57,  42,  0.42],
     [15.9,  7.30,  46,   0.0,  0.0,  1,    72,  38,  0.26],
     [17.4,  9.20,  62,   2.0,  6.0,  1,    80,  40,  0.28],
     [18.6, 10.60,  58,   0.0,  3.0,  1,    86,  36,  0.27],
     [20.6, 13.20,  44,   0.0,  0.0,  1,    92,  28,  0.25],
     [23.0, 16.00,  38,   0.0,  0.0,  1,   100,  24,  0.25]],
]
COLS = "sec t view x y trk az el exp".split()
SECONDS = SHOTS[-1][-1][0]

# Glow against specific internal energy u (MJ/kg): linear light, dull red crust to white-hot vapour.
RAMP = np.array([
    [1.5, 0.10, 0.010, 0.002], [2.2, 0.42, 0.052, 0.006], [3.0, 0.95, 0.15, 0.015], [4.5, 1.5, 0.36, 0.035],
    [7.0, 3.4, 1.15, 0.14], [12., 7.0, 3.2, 0.75], [20., 11., 7.0, 3.0], [35., 15., 12., 8.0]])

SKIN = 0.45              # depth we see into solid rock, in units of the rock's smoothing length
LIMB = 0.06              # brightness of a surface seen edge on, relative to face on
LAMP = 1500               # strength of the light shocked matter throws on the surfaces around it
NORMAL_BLUR = 1.3        # smoothing of the surface shape, in cells of 0.8 h
NEIGHBOURS = 14          # particles averaged for the glow at each point
RHO_ROCK = 0.0033        # crust density, 1e6 kg/m^3


def camera(sec, shots=SHOTS):
    shot = next((s for s in shots if sec < s[-1][0]), shots[-1])
    k = np.array(shot, float)
    return dict(zip(COLS, [sec] + [float(PchipInterpolator(k[:, 0], c)(sec)) for c in k[:, 1:].T]))


class Run:
    """Snapshots of one run, interpolated in time (cubic Hermite positions, linear log u and log h)."""

    def __init__(self, folder):
        self.files = {int(os.path.basename(f)[5:-4]): f for f in glob.glob(f"{folder}/snap_*.bin")}
        self.times, self.cache = sorted(self.files), {}
        first = self.load(self.times[0])
        self.h0 = float(np.median(first["h"][first["mat"] == 1]))      # smoothing length of undisturbed rock
        self.u0 = np.exp(first["lu"])
        self.P0 = np.maximum(first["P"], 1e-3)

    def load(self, s):
        if s not in self.cache:
            if len(self.cache) > 3:
                self.cache.pop(next(iter(self.cache)))
            d = read_snapshot(self.files[s])
            self.cache[s] = dict(x=np.stack([d["x"], d["y"], d["z"]], 1), v=np.stack([d["vx"], d["vy"], d["vz"]], 1),
                                 lu=np.log(np.maximum(d["u"], 0.1)), lh=np.log(d["h"]), h=d["h"], mat=d["mat"], body=d["body"], P=d["P"])
        return self.cache[s]

    def at(self, hours):
        s = np.clip(hours * 3600, self.times[0], self.times[-1])
        k = min(max(bisect.bisect_right(self.times, s) - 1, 0), len(self.times) - 2)
        a, b = self.load(self.times[k]), self.load(self.times[k + 1])
        dt = (self.times[k + 1] - self.times[k]) / 1000                 # km/s * 1000 s = Mm
        f = np.float32((s - self.times[k]) / (self.times[k + 1] - self.times[k]))
        x = ((1 + 2 * f) * (1 - f) ** 2 * a["x"] + f * (1 - f) ** 2 * dt * a["v"]
             + f * f * (3 - 2 * f) * b["x"] + f * f * (f - 1) * dt * b["v"])
        mix = lambda q: (1 - f) * a[q] + f * b[q]
        return x, mix("v"), np.exp(mix("lu")), np.exp(mix("lh")), a["body"], a["mat"], mix("P")


lib = ctypes.CDLL(os.path.join(HERE, "libsplat.so")) if os.path.exists(os.path.join(HERE, "libsplat.so")) else None


def splat(w, h, *arrays):
    arrays = [np.ascontiguousarray(a, "f4") for a in arrays]
    out = np.empty((h, w, 4), "f4")
    ptr = lambda a: a.ctypes.data_as(ctypes.POINTER(ctypes.c_float))
    lib.splat(w, h, len(arrays[0]), *[ptr(a) for a in arrays], ptr(out))
    return out


def smoothstep(x, lo, hi):
    x = np.clip((x - lo) / (hi - lo), 0, 1)
    return x * x * (3 - 2 * x)


def blur(img, s):
    return cv2.GaussianBlur(img, (0, 0), s) if s > 0.3 else img


def surface_normals(x, h0):
    """Outward normals -grad(rho)/|grad(rho)| from the density binned on a grid, and how surface-like each particle is."""
    cell, lo = 0.8 * h0, np.array([-26, -26, -9]) + np.median(x, 0)
    n = np.ceil(np.array([52, 52, 18]) / cell).astype(int)
    k = np.floor((x - lo) / cell).astype(int)
    ok = ((k > 1) & (k < n - 2)).all(1)
    rho = np.bincount(np.ravel_multi_index(k[ok].T, n), minlength=n.prod()).reshape(n).astype("f4")
    rho = gaussian_filter(rho, NORMAL_BLUR, truncate=3) * (h0 / cell) ** 3
    q = ((x[ok] - lo) / cell - 0.5).T
    step = np.eye(3)[:, :, None] * 0.5
    g = np.stack([map_coordinates(rho, q + d, order=1) - map_coordinates(rho, q - d, order=1) for d in step], 1)
    size = np.linalg.norm(g, axis=1)
    nrm, solid = np.zeros_like(x), np.zeros(len(x), "f4")
    nrm[ok] = -g / (size[:, None] + 1e-9)
    solid[ok] = smoothstep(size, 0.005, 0.035)
    return nrm, solid


def lamp_light(x, nrm, u, shocked, where):
    """Light that shock-heated matter throws on nearby surfaces: hot particles binned into a few dozen lamps."""
    E = np.zeros(len(x), "f4")
    if shocked.sum() < 5:
        return E
    cell = np.floor(x[shocked] / 2.0).astype(int) + 512
    _, k = np.unique(cell @ [1, 1024, 1024**2], return_inverse=True)
    w = (u[shocked] - 5) / len(x)
    power = np.bincount(k, w)
    lamps = np.stack([np.bincount(k, w * q) for q in x[shocked].T], 1) / power[:, None]
    P, N = x[where], nrm[where]
    e = np.zeros(len(P), "f4")
    for i in np.argsort(-power)[:60]:
        d = (lamps[i] - P).astype("f4")
        r2 = (d * d).sum(1) + 1.0
        e += power[i] * np.maximum((d * N).sum(1) / np.sqrt(r2) + 0.1, 0) / r2
    E[where] = e
    return E


def glow(u):
    return np.stack([np.exp(np.interp(np.log(u), np.log(RAMP[:, 0]), np.log(RAMP[:, k]))) for k in (1, 2, 3)], 1)


BLUE, ORANGE, STEEL = (np.array(q, "f4") for q in ([0.10, 0.62, 3.0], [3.0, 0.62, 0.03], [0.22, 0.42, 0.85]))


def colours(look, P0, c, u, P, mat, body, r):
    """Light per particle. glow: temperature. cores: iron in steel blue, Theia's iron whiter as `mark` rises.
    pressure: brighter where matter is squeezed harder than before the impact. origin: blue = Earth, orange = Theia."""
    rgb = glow(u)
    if look == "origin":
        k = c.get("mix", 1.0)
        tint = np.where((body == 1)[:, None], (ORANGE + np.array([0, 1, 0], "f4") * c.get("amber", 0)) * c.get("gain", 1), BLUE)
        return (1 - k) * rgb + k * tint * (1 - c.get("dim", 0) * (1 - smoothstep(r, 7.0, 9.5)))[:, None]     # dim: hush the planet, keep the ring
    if look == "cores":
        steel = STEEL * (1 + c.get("mark", 0) * ((body == 1)[:, None] * np.array([5.0, 3.0, 1.6], "f4") - (body == 0)[:, None] * 0.45))
        closed = np.clip(c.get("cut", 0) / 7, 0, 1)                      # still whole: same brightness as the glow look
        return np.where((mat == 0)[:, None], steel, (0.75 + 0.25 * closed) * np.minimum(rgb, 4 + 20 * closed))
    if look == "pressure":
        s = np.clip((P / P0 - 1) / 1.5, -0.5, 1)                    # change from the calm planet
        squeeze = np.stack([np.interp(s, [-0.3, 0, 0.1, 0.4, 1], q) for q in ([0.10, 0.30, 2.4, 5, 7], [0.01, 0.03, 0.50, 2.1, 5], [0.01, 0.01, 0.04, 0.30, 2.4])], 1)
        return np.where((P0 > 0.004)[:, None], squeeze, rgb)
    return rgb


def frame_time(sec, shots):
    """Simulated time one frame spans, for the length of the streaks. Looks back at a cut or at the end."""
    t = camera(sec, shots)["t"]
    ahead = camera(sec + 1 / FPS, shots)["t"] if sec + 1 / FPS < shots[-1][-1][0] else -1
    return abs((ahead if ahead > t else camera(sec - 1 / FPS, shots)["t"]) - t) * HOUR


def render(run, sec, scale):
    return draw(run, camera(sec), frame_time(sec, SHOTS), scale)


def draw(run, c, dt_frame, scale, size=(W, H), centre_y=CENTRE_Y, look="glow", dither=0):
    """One picture. c: camera row, optionally with cut = height above the orbit plane where the planets are sliced open."""
    w, h = (round(q * scale / 2) * 2 for q in size)
    x, v, u, hs, body, mat, P = run.at(c["t"])
    x = x.astype("f4")
    middle = np.median(x[body == 0], 0)

    # Camera basis: right, down, forward.
    az, el = np.radians([c["az"], c["el"]])
    fwd = -np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    right = np.array([-np.sin(az), np.cos(az), 0])
    basis = np.stack([right, np.cross(fwd, right), fwd], 1).astype("f4")
    target = np.array([c["x"], c["y"], 0]) + c["trk"] * middle
    dist = c["view"] / (2 * np.tan(np.radians(FOV / 2)))
    u0, P0 = run.u0, run.P0
    if "cut" in c:                                                      # slice open: drop everything above the plane
        k = x[:, 2] < c["cut"]
        x, v, u, hs, body, mat, P, u0, P0 = (q[k] for q in (x, v, u, hs, body, mat, P, u0, P0))
    p, vc = (x - target.astype("f4")) @ basis, v @ basis
    depth = p[:, 2] + dist
    px = w / c["view"] * dist / np.maximum(depth, 1)                    # pixels per Mm at each particle
    sx, sy = w / 2 + p[:, 0] * px, h * centre_y + p[:, 1] * px

    # Dense matter is a surface of kernel-sized splats. Lone particles (large h) shrink to an ember
    # stretched along their motion during the frame, plus a wide faint mist with the rest of the light.
    h0 = run.h0
    size = np.minimum(hs, 3.0 * h0)
    mass = RHO_ROCK * h0**3                                             # up to a constant shared by all
    kappa = 1 / (RHO_ROCK * SKIN * h0)
    tau = 1.1 * kappa * mass / size**2                                  # column through the splat's centre
    rgb = colours(look, P0, c, u, P, mat, body, np.linalg.norm(x - middle, axis=1)).astype("f4")
    lone = smoothstep(hs / h0, 1.25, 2.2)
    near = np.flatnonzero(lone < 1)                                     # SPH-style average: a field, not single particles
    d, j = cKDTree(x[near]).query(x[near], k=NEIGHBOURS)
    wt = np.maximum(1 - (d / (2 * hs[near, None])) ** 2, 0) ** 2
    if look in ("glow", "pressure") or c.get("cut", 0) > 6.5:
        rgb[near] = (wt[..., None] * rgb[near][j]).sum(1) / wt.sum(1)[:, None]
    nrm, solid = surface_normals(x, h0)
    mu = np.maximum(-(nrm @ fwd.astype("f4")), 0)
    crust = solid * (1 - 0.4 * smoothstep(u, 4, 12))                    # shocked vapour is brighter and has a softer edge
    rgb *= (1 + crust * (LIMB + (1.15 - LIMB) * mu**2 - 1))[:, None]   # limb darkening
    shocked = (u > 6) & (u > 1.5 * u0)                              # leaves out the cores, hot from the start
    light = lamp_light(x, nrm, u, shocked, (solid > 0.05) & (mu > 0) & (depth > 0)) * solid * (look == "glow")
    light = 3 * (1 - np.exp(-LAMP * light / 3)) * (1 - smoothstep(u, 3, 8))    # hot matter outshines it
    rgb += light[:, None] * np.array([1.0, 0.28, 0.04], "f4")
    ones, zeros = np.ones_like(sx), np.zeros_like(sx)
    away = smoothstep(depth / dist, 0.5, 0.75)                          # matter drifting past the lens fades out instead of streaking by
    body_tau = away * tau * (1 - 0.7 * lone) * (1 - 0.8 * smoothstep(hs / h0, 1.7, 3.0))
    ember = smoothstep(hs / h0, 1.7, 3.0)
    thin = 1 - (look != "origin") * lone[:, None] * np.array([0.0, 0.45, 0.6], "f4")          # thin mist is redder than solid glow
    img = splat(w, h, sx, sy, 2 * size * px, 2 * size * px, ones, zeros, body_tau, depth, rgb * thin)
    A = img[..., 3]
    e = ember > 0.02
    sv = vc[e, :2] * px[e, None] * dt_frame * 0.45
    ln = np.hypot(sv[:, 0], sv[:, 1]) + 1e-6
    r = np.maximum(0.13 * h0 * px[e], 2.0 * scale)
    a = r + np.minimum(ln, 40 * scale)
    embers = splat(w, h, sx[e], sy[e], a, r, sv[:, 0] / ln, sv[:, 1] / ln, 1.2 * away[e] * ember[e] * np.sqrt(r / a), depth[e], 1.3 * rgb[e] * c.get("spark", 1) / c["exp"] ** 0.6)
    rgb = img[..., :3] + embers[..., :3] * (1 - A[..., None]) ** 2       # lost in the glare in front of a surface

    rng = np.random.default_rng(4)                                      # faint fixed star field, background only
    stars = np.zeros((h, w), "f4")
    stars[(rng.random(420) * h).astype(int), (rng.random(420) * w).astype(int)] = rng.pareto(2.2, 420) * 0.10
    stars = np.minimum(blur(stars, 0.8 * scale + 0.25), 0.35)
    rgb += (stars * (1 - A))[..., None]

    # Bloom, exposure, filmic curve (ACES fit by Narkowicz 2015), sRGB.
    small = cv2.resize(rgb, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    bloom = sum(k * blur(small, s * scale / 4) for k, s in ((0.10, 8), (0.07, 28), (0.05, 90)))
    rgb = (rgb * 0.9 + cv2.resize(bloom, (w, h), interpolation=cv2.INTER_LINEAR)) * c["exp"]
    rgb = rgb * (2.51 * rgb + 0.03) / (rgb * (2.43 * rgb + 0.59) + 0.14)
    rgb = np.clip(rgb, 0, 1) ** (1 / 2.2)
    dither = np.random.default_rng(dither).random((h, w, 1), "f4") - 0.5
    return np.clip(rgb * 255 + dither, 0, 255).round().astype("u1")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run", help="folder with snap_*.bin")
    ap.add_argument("--scale", type=float, default=1, help="1 = 1080x1350")
    ap.add_argument("--frames", default=":", help="a:b, frame numbers")
    ap.add_argument("--at", type=float, nargs="*", help="stills at these video seconds instead")
    ap.add_argument("--out", help="default runs/frames_<run name>")
    o = ap.parse_args()
    out = o.out or os.path.join(HERE, "..", "runs", "frames_" + os.path.basename(os.path.abspath(o.run).removesuffix("/impact")))
    os.makedirs(out, exist_ok=True)
    run = Run(o.run)
    if o.at is not None:
        jobs = [(s, f"{out}/still_{s:05.2f}.png") for s in o.at]
    else:
        a, _, b = o.frames.partition(":")
        last = round(SECONDS * FPS)
        jobs = [(f / FPS, f"{out}/f{f:04d}.png") for f in range(int(a or 0), min(int(b or last), last))]
    for sec, path in jobs:
        if o.at is None and os.path.exists(path):
            continue
        t0 = time.time()
        cv2.imwrite(path + ".tmp.png", render(run, sec, o.scale)[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 3])
        os.replace(path + ".tmp.png", path)                             # a killed run never leaves half a frame
        print(f"{path}  sim {camera(sec)['t']:.2f} h  {time.time() - t0:.1f} s", flush=True)


if __name__ == "__main__":
    main()
