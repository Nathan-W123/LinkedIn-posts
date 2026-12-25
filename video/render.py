"""Renders the whole video.   python3 video/render.py [--scale 0.5] [--stills] [--only drag]

Finished pictures are kept in video/work/, so an interrupted run picks up where it stopped.
Delete video/work/ (or `make clean`) after changing anything that affects the pictures."""
import argparse
import os
import subprocess
import sys
import time
import numpy as np
import cv2

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "src"), HERE]
import add_text  # noqa: E402
import disk as D  # noqa: E402
import raymap  # noqa: E402
import shade as S  # noqa: E402

FPS, W, H = 30, 1080, 1350
R_CAM = 60.0                # camera distance, in units of the hole's mass
FADE = 18                   # frames of cross-fade between scenes
A = D.A_MAX

# length s | view: inclination deg, half-width M, hole height on screen, roll deg | display gains
SCENES = {
    "opener": dict(sec=4.2, inc=82, hw=14.5, cy=0.64, roll=-12, gain=3.2, sky=0.35),
    "drag":   dict(sec=5.6, inc=55, hw=10.0, cy=0.67, roll=0, gain=1.5, sky=0.35),
    "shadow": dict(sec=6.0, inc=85, hw=8.0, cy=0.65, roll=0, gain=1.0, sky=0.85),
    "inner":  dict(sec=5.6, inc=60, hw=11.5, cy=0.65, roll=0, gain=3.2, sky=0.35),
    "end":    dict(sec=2.6, inc=82, hw=14.5, cy=0.64, roll=-12, gain=3.2, sky=0.35),
}
GAS_RATE = 13.0             # simulated time per second of video, in M (gas scenes)
DRAG_RATE = 10.0            # same, for the dust spokes
AZ_RATE = np.radians(2.2)   # slow camera orbit around the spin axis, per second


def ramp(t, t0, dur):
    """Spin from 0 to A, slowing down near the top where the changes are largest."""
    u = np.clip((t - t0) / dur, 0, 1)
    return A * (1 - (1 - u) ** 2)


def spin_at(name, t):
    return {"shadow": lambda: ramp(t, 0.7, 4.3), "inner": lambda: ramp(t, 0.5, 4.0)}.get(name, lambda: A)()


def ghost_ring(img, sc, k):
    """Outline of the zero-spin shadow (impact parameter sqrt(27) M) for the same camera."""
    s = np.sqrt(27) * np.sqrt(1 - 2 / R_CAM) / R_CAM
    rad = s / np.sqrt(1 - s * s) * R_CAM / (sc["hw"] / (W / 2)) * k
    h, w = img.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
    x -= w / 2; y -= sc["cy"] * h
    q = np.clip(1.6 * k + 0.5 - np.abs(np.hypot(x, y) - rad), 0, 1)
    dash = np.clip(0.5 + 6 * np.cos(np.arctan2(y, x) * 48), 0, 1)
    a = (0.8 * q * dash)[..., None]
    return (img * (1 - a) + np.array([255, 255, 255]) * a + 0.5).astype(np.uint8)


class Renderer:
    def __init__(self, scale):
        self.k, self.w, self.h = scale, int(W * scale), int(H * scale)
        self.dir = os.path.join(HERE, "work", f"s{self.w}")
        os.makedirs(self.dir, exist_ok=True)
        self.sky = {}
        for name, kw in (("dark", {}), ("glow", dict(seed=5, width=1.3, glow_gain=0.30))):
            p = os.path.join(HERE, "work", f"sky_{name}.npy")
            if not os.path.exists(p):
                S.make_sky(p, **kw)
            self.sky[name] = np.load(p, mmap_mode="r")
        self.cache = (None, None)

    def raymap(self, name, a):
        """Ray maps depend only on camera and spin, so a steady scene traces its rays once."""
        sc = SCENES[name]
        key = (round(a, 7), sc["inc"], sc["hw"], sc["cy"], sc["roll"], name)
        if self.cache[0] != key:
            lo, hi = {"drag": (D.horizon(a), 11.5), "shadow": (1e8, 0.0)}.get(name, (D.isco(a), S.R_FADE[1]))
            self.cache = (None, None)
            self.cache = (key, raymap.trace_map(
                a, R_CAM, np.radians(sc["inc"]), self.w, self.h, self.w / 2, sc["cy"] * self.h,
                sc["hw"] / (self.w / 2), roll=np.radians(sc["roll"]), r_lo=lo, r_keep=hi, ss=5 if name == "drag" else 3,
                sky_px=5.0, layers=2 if name == "drag" else 1))
        return self.cache[1]

    def picture(self, name, i, clock):
        sc, t = SCENES[name], i / FPS
        a = spin_at(name, t)
        m = self.raymap(name, a)
        img = S.shade(m, self.w, self.h, self.sky["glow" if name == "shadow" else "dark"], a,
                      mode="sheet" if name == "drag" else "gas", az=AZ_RATE * t, clock=clock,
                      sky_gain=sc["sky"], gain=sc["gain"], sheet_t=DRAG_RATE * max(0.0, t - 0.5))
        img = S.finish(img, scale=self.k)
        return ghost_ring(img, sc, self.k) if name == "shadow" else img

    def scene(self, name, only=None):
        """Render a scene's pictures to disk (skipping finished ones)."""
        n = round(SCENES[name]["sec"] * FPS) + (0 if name == "end" else FADE)
        clock = S.GasClock(spin_at(name, 0)) if name in ("opener", "inner", "end") else None
        t0 = time.time()
        for i in range(n):
            if clock and i:
                clock.advance(GAS_RATE / FPS, spin_at(name, i / FPS))
            p = self.path(name, i)
            if (only is not None and i not in only) or os.path.exists(p):
                continue
            cv2.imwrite(p + ".tmp.png", self.picture(name, i, clock)[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1])
            os.replace(p + ".tmp.png", p)
            if i % 20 == 0:
                print(f"{name} {i}/{n}  {time.time() - t0:.0f}s", flush=True)
        return n

    def path(self, name, i):
        return os.path.join(self.dir, f"{name}_{i:04d}.png")

    def load(self, name, i):
        return cv2.imread(self.path(name, i))[..., ::-1]


def timeline():
    """(scene, frame, previous scene, its frame, cross-fade weight) for every video frame."""
    names = list(SCENES)
    for q, name in enumerate(names):
        n = round(SCENES[name]["sec"] * FPS)
        for i in range(n):
            if q and i < FADE:
                u = (i + 1) / (FADE + 1)
                yield name, i, names[q - 1], round(SCENES[names[q - 1]]["sec"] * FPS) + i, u * u * (3 - 2 * u)
            else:
                yield name, i, None, 0, 1.0


def assemble(R, out):
    lay = add_text.build()
    if R.k != 1:
        lay = {k: cv2.resize(v, (R.w, R.h), interpolation=cv2.INTER_AREA) for k, v in lay.items()}
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{R.w}x{R.h}",
         "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", "-movflags", "+faststart", out], stdin=subprocess.PIPE)
    n = 0
    for name, i, prev, j, u in timeline():
        f = R.load(name, i).astype(np.float32)
        if prev:    # pictures cross-fade; the old text leaves before the new text arrives
            f = R.load(prev, j).astype(np.float32) * (1 - u) + f * u
            f = add_text.overlay(f, lay[prev], max(0.0, 1 - 2.2 * u)).astype(np.float32)
        f = add_text.overlay(f, lay[name], max(0.0, 2.2 * u - 1.2))
        ff.stdin.write(f.tobytes())
        n += 1
    ff.stdin.close()
    assert ff.wait() == 0
    print(f"{out}: {n} frames, {n / FPS:.1f} s")


def stills(R, path):
    """Contact sheet: first frame, start and end of each beat, last frame."""
    lay = add_text.build()
    picks = [("opener", 0), ("drag", 20), ("drag", 160), ("shadow", 15), ("shadow", 165),
             ("inner", 10), ("inner", 160), ("end", 60)]
    cells = []
    for name, i in picks:
        R.scene(name, only=[i])
        L = cv2.resize(lay[name], (R.w, R.h), interpolation=cv2.INTER_AREA)
        cells.append(add_text.overlay(R.load(name, i).astype(np.float32), L))
    rows = [np.hstack(cells[k:k + 4]) for k in (0, 4)]
    cv2.imwrite(path, np.vstack(rows)[..., ::-1])
    print(path)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", type=float, default=1.0)
    ap.add_argument("--stills", action="store_true", help="write results/contact_sheet.jpg and stop (ignores --out)")
    ap.add_argument("--only", help="render one scene's pictures and stop")
    ap.add_argument("--out", default=os.path.join(HERE, "spinning-black-hole.mp4"))
    o = ap.parse_args()
    R = Renderer(o.scale)
    if o.stills:
        stills(R, os.path.join(HERE, "..", "results", "contact_sheet.jpg"))
    elif o.only:
        R.scene(o.only)
    else:
        for s in SCENES:
            R.scene(s)
        assemble(R, o.out)
