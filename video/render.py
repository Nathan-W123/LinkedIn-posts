"""Render the text-free frames of the Moon-forming impact video from moonsim snapshots.

python3 video/render.py runs/sample20k                      all frames, skipping those already written
python3 video/render.py runs/sample20k --frames 0:120       one chunk
python3 video/render.py runs/sample20k --at 0 5.5 --scale 0.5 --out /tmp/x      stills at video seconds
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
     [ 8.5,  1.02,  22,   3.5,  0.3,  0,   -42,  34,  1.0],
     [11.0,  1.35,  26,  -0.3,  3.0,  0,   -18,  40,  1.0],
     [13.5,  1.95,  34,  -4.0,  3.4,  0,    20,  45,  0.8],
     [15.0,  2.75,  46,  -7.5,  2.6,  0,    40,  44,  0.6],
     [16.5,  4.00,  46,  -4.5,  1.5,  0,    55,  42,  0.45],
     [19.5,  8.00,  42,   0.0,  0.0,  1,    75,  34,  0.17],
     [22.0, 11.50,  38,   0.0,  0.0,  1,    85,  27,  0.17]],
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


def camera(sec):
    shot = next((s for s in SHOTS if sec < s[-1][0]), SHOTS[-1])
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

    def load(self, s):
        if s not in self.cache:
            if len(self.cache) > 3:
                self.cache.pop(next(iter(self.cache)))
            d = read_snapshot(self.files[s])
            self.cache[s] = dict(x=np.stack([d["x"], d["y"], d["z"]], 1), v=np.stack([d["vx"], d["vy"], d["vz"]], 1),
                                 lu=np.log(np.maximum(d["u"], 0.1)), lh=np.log(d["h"]), h=d["h"], mat=d["mat"], body=d["body"])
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
        return x, mix("v"), np.exp(mix("lu")), np.exp(mix("lh")), a["body"]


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


def render(run, sec, scale):
    w, h = round(W * scale / 2) * 2, round(H * scale / 2) * 2
    c = camera(sec)
    x, v, u, hs, body = run.at(c["t"])
    x = x.astype("f4")
    dt_frame = abs(camera(min(sec + 1 / FPS, SECONDS))["t"] - camera(max(sec - 1 / FPS, 0))["t"]) * HOUR / 2
    if dt_frame > 1:
        dt_frame = 0                                                    # a cut, not motion

    # Camera basis: right, down, forward.
    az, el = np.radians([c["az"], c["el"]])
    fwd = -np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])
    right = np.array([-np.sin(az), np.cos(az), 0])
    basis = np.stack([right, np.cross(fwd, right), fwd], 1).astype("f4")
    target = np.array([c["x"], c["y"], 0]) + c["trk"] * np.median(x[body == 0], 0)
    dist = c["view"] / (2 * np.tan(np.radians(FOV / 2)))
    p, vc = (x - target.astype("f4")) @ basis, v @ basis
    depth = p[:, 2] + dist
    px = w / c["view"] * dist / np.maximum(depth, 1)                    # pixels per Mm at each particle
    sx, sy = w / 2 + p[:, 0] * px, h * CENTRE_Y + p[:, 1] * px

    # Dense matter is a surface of kernel-sized splats. Lone particles (large h) shrink to an ember
    # stretched along their motion during the frame, plus a wide faint mist with the rest of the light.
    h0 = run.h0
    size = np.minimum(hs, 3.0 * h0)
    mass = RHO_ROCK * h0**3                                             # up to a constant shared by all
    kappa = 1 / (RHO_ROCK * SKIN * h0)
    tau = 1.1 * kappa * mass / size**2                                  # column through the splat's centre
    rgb = np.stack([np.exp(np.interp(np.log(u), np.log(RAMP[:, 0]), np.log(RAMP[:, k]))) for k in (1, 2, 3)], 1)
    lone = smoothstep(hs / h0, 1.25, 2.2)
    near = np.flatnonzero(lone < 1)                                     # SPH-style average: a field, not single particles
    d, j = cKDTree(x[near]).query(x[near], k=NEIGHBOURS)
    wt = np.maximum(1 - (d / (2 * hs[near, None])) ** 2, 0) ** 2
    rgb[near] = (wt[..., None] * rgb[near][j]).sum(1) / wt.sum(1)[:, None]
    nrm, solid = surface_normals(x, h0)
    mu = np.maximum(-(nrm @ fwd.astype("f4")), 0)
    crust = solid * (1 - 0.4 * smoothstep(u, 4, 12))                    # shocked vapour is brighter and has a softer edge
    rgb *= (1 + crust * (LIMB + (1.15 - LIMB) * mu**2 - 1))[:, None]   # limb darkening
    shocked = (u > 6) & (u > 1.5 * run.u0)                              # leaves out the cores, hot from the start
    light = lamp_light(x, nrm, u, shocked, (solid > 0.05) & (mu > 0) & (depth > 0)) * solid
    light = 3 * (1 - np.exp(-LAMP * light / 3)) * (1 - smoothstep(u, 3, 8))    # hot matter outshines it
    rgb += light[:, None] * np.array([1.0, 0.28, 0.04], "f4")
    ones, zeros = np.ones_like(sx), np.zeros_like(sx)
    body_tau = tau * (1 - 0.7 * lone) * (1 - 0.88 * smoothstep(hs / h0, 1.7, 3.0))
    ember = smoothstep(hs / h0, 1.7, 3.0)
    thin = 1 - lone[:, None] * np.array([0.0, 0.45, 0.6], "f4")          # thin mist is redder than solid glow
    img = splat(w, h, sx, sy, 2 * size * px, 2 * size * px, ones, zeros, body_tau, depth, rgb * thin)
    A = img[..., 3]
    e = ember > 0.02
    sv = vc[e, :2] * px[e, None] * dt_frame * 0.45
    ln = np.hypot(sv[:, 0], sv[:, 1]) + 1e-6
    r = np.maximum(0.13 * h0 * px[e], 2.4 * scale)
    a = r + np.minimum(ln, 40 * scale)
    embers = splat(w, h, sx[e], sy[e], a, r, sv[:, 0] / ln, sv[:, 1] / ln, 1.2 * ember[e] * np.sqrt(r / a), depth[e], 1.3 * rgb[e] / c["exp"] ** 0.6)
    rgb = img[..., :3] + embers[..., :3] * (1 - A[..., None]) ** 2       # lost in the glare in front of a surface

    rng = np.random.default_rng(4)                                      # faint fixed star field, background only
    stars = np.zeros((h, w), "f4")
    stars[(rng.random(420) * h).astype(int), (rng.random(420) * w).astype(int)] = rng.pareto(2.2, 420) * 0.10
    stars = np.minimum(blur(stars, 0.8 * scale + 0.25), 0.35)
    rgb += (stars * (1 - A))[..., None]

    # Bloom, exposure, filmic curve (ACES fit by Narkowicz 2015), sRGB.
    small = cv2.resize(rgb, (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    glow = sum(k * blur(small, s * scale / 4) for k, s in ((0.10, 8), (0.07, 28), (0.05, 90)))
    rgb = (rgb * 0.9 + cv2.resize(glow, (w, h), interpolation=cv2.INTER_LINEAR)) * c["exp"]
    rgb = rgb * (2.51 * rgb + 0.03) / (rgb * (2.43 * rgb + 0.59) + 0.14)
    rgb = np.clip(rgb, 0, 1) ** (1 / 2.2)
    dither = np.random.default_rng(int(sec * FPS)).random((h, w, 1), "f4") - 0.5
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
