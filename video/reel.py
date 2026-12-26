"""Instagram Reel: 60.4 s, 1080x1920, cut to the ready-made soundtrack in video/audio/.

python3 video/reel.py --stills            contact sheet, half size
python3 video/reel.py [--only shot]       pictures only, resumable (video/work/reel/)
python3 video/reel.py --finish            text, sound, reel.mp4 and the 4:5 crop

Times come from video/audio/beats.json. A shot is a set of functions of time: spin, camera, style."""
import argparse
import json
import os
import subprocess
import sys
import time
import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.join(HERE, "..", "src"), HERE]
import add_text  # noqa: E402
import disk as D  # noqa: E402
import raymap  # noqa: E402
import shade as S  # noqa: E402
from critical import edge  # noqa: E402
from render import AZ_RATE, GAS_RATE, R_CAM  # noqa: E402

FPS, W, H = 30, 1080, 1920
A = D.A_MAX
CX, CY = 540, 800                   # where the hole sits, above the text block
BEATS = json.load(open(os.path.join(HERE, "audio", "beats.json")))
TOTAL = BEATS["duration"]
NF = round(TOTAL * FPS)
SFX = [q["at"] for q in BEATS["sfx"]]
COOL = (0.42, 0.78, 1.30)          # ARTISTIC: bluer sky, so the shadow shots do not all look alike
THUD, WHOOSH = SFX[3], SFX[4]


def ease(t, t0, t1):
    u = np.clip((t - t0) / (t1 - t0), 0, 1)
    return u * u * (3 - 2 * u)


def mix(a, b, u):
    return a + (b - a) * u


def slow_top(t, t0, t1):
    """0 to top spin, slowing near the top where the picture changes fastest."""
    u = np.clip((t - t0) / (t1 - t0), 0, 1)
    return A * (1 - (1 - u) ** 2)


# Each shot returns: spin, inclination (deg), half-width of view (M), and options.
def hero(t):
    q = t if t < 30 else t - TOTAL  # runs through the loop point without a jump
    return dict(a=A, inc=82, hw=14.6 - 0.30 * q, roll=-12, az=AZ_RATE * q, gain=3.2, ss=4)


def still(t):
    return dict(a=0.0, inc=80, hw=mix(15.5, 7.6, ease(t, 5.1, 11.4)), roll=-6, az=AZ_RATE * t, gain=5.2)


def circle(t):
    # the gas stays faintly visible, so the changing view angle shows
    return dict(a=0.0, inc=mix(86, 12, ease(t, 10.9, 16.6)), hw=11.0, az=AZ_RATE * t, gain=5.2, veil=0.5, sky="glow",
                tint=COOL)


def rising(t):
    return dict(a=mix(0, 0.9, ease(t, 16.3, 21.6)), inc=34, hw=mix(12.5, 10.5, ease(t, 16.1, 22)), az=AZ_RATE * t,
                gain=mix(4.6, 3.4, ease(t, 16.3, 21.6)))


def shift(t):
    u = ease(t, 21.8, 27.9)              # push in on the gap that opens beside the dashed ring
    return dict(a=mix(0, 0.62, ease(t, 22.0, 27.6)), inc=85, hw=mix(9.4, 5.4, u), shift=(mix(0, 3.5, u), 0.0),
                az=AZ_RATE * t, ring=1.0)


def drag(t):
    return dict(a=A, inc=55, hw=10.8, az=AZ_RATE * t, mode="sheet", gain=1.5, sheet_t=10.0 * max(0.0, t - 27.7))


def broken(t):
    u = np.clip((t - 32.5) / (THUD - 32.5), 0, 1)
    return dict(a=mix(0.62, A, u ** 1.25), inc=85, hw=9.4, az=AZ_RATE * t, ring=1.0)


def inner(t):
    return dict(a=slow_top(t, 39.0, 42.7), inc=60, hw=12.0, az=AZ_RATE * t, gain=3.2)


def bright(t):
    u = ease(t, 43.4, 48.0)
    return dict(a=A, inc=84, hw=mix(13.5, 7.0, u), shift=(mix(0, 3.4, u), 0.0), roll=-8, az=AZ_RATE * t,
                gain=3.2, ss=4)


def rays(t):
    steps = [120, 80, 60, 40, 30, 24, 20, 15, 12, 10, 8, 6, 5, 4, 3, 2, 1]
    k = int(np.clip((t - WHOOSH) / 3.0, 0, 0.9999) * len(steps))
    return dict(a=A, inc=85, hw=8.4, roll=-24, tint=COOL, az=AZ_RATE * t, block=steps[k], curve=np.clip((t - 50.6) / 1.6, 0, 1))


def flat(t):
    u = ease(t, 53.0, 57.2)
    return dict(a=A, inc=85, hw=mix(8.4, 4.6, u), roll=mix(-24, 0, u), tint=COOL, shift=(mix(0, 1.9, u), 0.0), az=AZ_RATE * t,
                curve=1.0, curve_alpha=1 - ease(t, 53.0, 53.8))


# name, function, first second, last second, cross-fade in (s; 0 = hard cut on the sound cue)
SHOTS = [("hero", hero, 0.0, 5.1, 0), ("still", still, 5.1, 10.7, 0.4), ("circle", circle, 10.7, SFX[1], 0.5),
         ("rising", rising, SFX[1], 21.5, 0), ("shift", shift, 21.5, 27.4, 0.5), ("drag", drag, 27.4, 32.2, 0.4),
         ("broken", broken, 32.2, 38.5, 0.4), ("inner", inner, 38.5, 43.6, 0.4), ("bright", bright, 43.6, WHOOSH, 0.4),
         ("rays", rays, WHOOSH, 52.9, 0), ("flat", flat, 52.9, 56.8, 0), ("hero", hero, 56.8, TOTAL, 0.5)]


class Reel:
    def __init__(self, scale=1.0):
        self.k, self.w, self.h = scale, int(W * scale), int(H * scale)
        self.dir = os.path.join(HERE, "work", "reel" if scale == 1 else f"reel{self.w}")
        os.makedirs(self.dir, exist_ok=True)
        self.sky = {}
        for name, kw in (("dark", {}), ("glow", dict(seed=5, width=1.3, glow_gain=0.30))):
            p = os.path.join(HERE, "work", f"sky_{name}.npy")
            if not os.path.exists(p):
                S.make_sky(p, **kw)
            self.sky[name] = np.load(p, mmap_mode="r")
        self.cache = (None, None)

    def picture(self, v, clock):
        """v: what a shot function returned."""
        a, k = v["a"], self.k
        mode = v.get("mode", "gas" if "gain" in v else "bare")
        px = v["hw"] / (self.w / 2)                              # M per pixel
        sx, sy = v.get("shift", (0, 0))                          # slides the hole across the frame, in M
        cx, cy = CX * k + sx / px, CY * k - sy / px
        roll = np.radians(v.get("roll", 0))
        lo, hi = {"gas": (D.isco(a), S.R_FADE[1]), "sheet": (D.horizon(a), 11.5), "bare": (1e8, 0.0)}[mode]
        key = (round(a, 7), v["inc"], v["hw"], cx, cy, roll, mode)
        if self.cache[0] != key:
            self.cache = (None, None)
            self.cache = (key, raymap.trace_map(
                a, R_CAM, np.radians(v["inc"]), self.w, self.h, cx, cy, px, roll=roll, r_lo=lo, r_keep=hi,
                ss=5 if mode == "sheet" else v.get("ss", 3), sky_px=8.0 if mode == "bare" else 5.0,
                layers=2 if mode == "sheet" or "veil" in v else 3 if "ss" in v else 1))
        img = S.shade(self.cache[1], self.w, self.h, self.sky[v.get("sky", "glow" if mode == "bare" else "dark")], a,
                      mode="sheet" if mode == "sheet" else "gas", az=v["az"], clock=clock if mode == "gas" else None,
                      sky_gain=(0.85 if mode == "bare" else 0.6 if "veil" in v else 0.35) * np.array(v.get("tint", (1, 1, 1))), gain=v.get("gain", 1.0), sheet_t=v.get("sheet_t", 0.0), veil=v.get("veil", 1.0))
        img = S.finish(img, scale=k)
        b = v.get("block", 1)
        if b > 1:                                                # show only every b-th traced ray
            b = max(1, round(b * k))
            j = np.minimum(np.arange(self.h) // b * b + b // 2, self.h - 1)
            i = np.minimum(np.arange(self.w) // b * b + b // 2, self.w - 1)
            img = img[j][:, i]
        if v.get("ring"):                                        # shadow of the same hole without spin
            img = self.line(img, edge(0.0, R_CAM, 1.0), cx, cy, px, roll, 1.0, v["ring"] * 0.85, (255, 255, 255), dash=48)
        if v.get("curve", 0) > 0:                                # exact Kerr edge, from src/critical.py
            img = self.line(img, edge(a, R_CAM, np.radians(v["inc"])), cx, cy, px, roll, v["curve"],
                            v.get("curve_alpha", 1.0), add_text.ORANGE)
        return img

    def line(self, img, xy, cx, cy, px, roll, part, alpha, color, dash=0):
        if alpha <= 0:
            return img
        cr, sr = np.cos(roll), np.sin(roll)
        x = cx + (xy[0] * cr - xy[1] * sr) / px - 0.5
        y = cy - (xy[0] * sr + xy[1] * cr) / px - 0.5
        n = max(2, int(len(x) * part))
        pts = np.round(np.stack([x, y], 1)[:n] * 16).astype(np.int32)
        m = np.zeros(img.shape[:2], np.uint8)
        th = max(1, round(5 * self.k))
        if dash:
            q = len(pts) // dash
            segs = [pts[i * q:i * q + int(q * 0.55)] for i in range(dash)]
        else:
            segs = [pts]
        cv2.polylines(m, segs, False, 255, th, cv2.LINE_AA, 4)
        a = (m / 255.0 * alpha)[..., None]
        return (img * (1 - a) + np.array(color) * a + 0.5).astype(np.uint8)

    def path(self, shot, f):
        return os.path.join(self.dir, f"{shot:02d}_{f:04d}.png")

    def shot(self, i, only=None):
        """Render shot i, plus the tail that the next cross-fade needs."""
        name, fn, t0, t1, _ = SHOTS[i]
        tail = SHOTS[i + 1][4] if i + 1 < len(SHOTS) else 0
        f0, f1 = round(t0 * FPS), min(NF, round((t1 + tail) * FPS))
        gas = "gain" in fn(t0) and fn(t0).get("mode") != "sheet"
        clock = S.GasClock(fn(t0)["a"]) if gas else None
        if i == 0:                       # the opening continues the closing shot's gas
            for _ in range(NF - round(SHOTS[-1][2] * FPS)):
                clock.advance(GAS_RATE / FPS, A)
        began = time.time()
        for f in range(f0, f1):
            if clock and f > f0:
                clock.advance(GAS_RATE / FPS, fn(f / FPS)["a"])
            p = self.path(i, f)
            if (only is not None and f not in only) or os.path.exists(p):
                continue
            cv2.imwrite(p + ".tmp.png", self.picture(fn(f / FPS), clock)[..., ::-1], [cv2.IMWRITE_PNG_COMPRESSION, 1])
            os.replace(p + ".tmp.png", p)
            if (f - f0) % 20 == 0:
                print(f"{i} {name} {f - f0}/{f1 - f0}  {time.time() - began:.0f}s", flush=True)

    def frame(self, f):
        """Finished picture (no text) for video frame f."""
        i = max(q for q, s in enumerate(SHOTS) if round(s[2] * FPS) <= f)
        img = cv2.imread(self.path(i, f))[..., ::-1]
        n = round(SHOTS[i][4] * FPS)
        k = f - round(SHOTS[i][2] * FPS)
        if k < n:
            u = (k + 1) / (n + 1)
            u = u * u * (3 - 2 * u)
            img = (cv2.imread(self.path(i - 1, f))[..., ::-1] * (1 - u) + img * u + 0.5).astype(np.uint8)
        return img


def stills(R):
    """One frame early and one late in every beat."""
    import reel_text
    T = reel_text.Text()
    cells = []
    for i, s in enumerate(SHOTS):
        for t in ((s[2] + s[4] + 0.6, s[3] - 0.7) if i else (0.0, 4.2)):
            f = round(t * FPS)
            R.shot(i, only=[f])
            im = cv2.imread(R.path(i, f))[..., ::-1]
            big = T.draw(cv2.resize(im, (W, H)), f / FPS)
            cells.append(cv2.resize(big, (360, 640), interpolation=cv2.INTER_AREA))
    rows = [np.hstack(cells[k:k + 8]) for k in range(0, len(cells), 8)]
    p = os.path.join(HERE, "..", "results", "reel_contact_sheet.jpg")
    cv2.imwrite(p, np.vstack(rows)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 88])
    print(p)


def finish(R, audio, out):
    import reel_text
    T = reel_text.Text()
    silent = os.path.join(R.dir, "silent.mp4")
    ff = subprocess.Popen(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
         "-i", "-", "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-colorspace", "bt709", "-color_primaries", "bt709",
         "-color_trc", "bt709", silent], stdin=subprocess.PIPE)
    for f in range(NF):
        ff.stdin.write(T.draw(R.frame(f), f / FPS).tobytes())
    ff.stdin.close()
    assert ff.wait() == 0
    sound = ["-i", audio, "-map", "0:v", "-map", "1:a", "-c:a", "aac", "-b:a", "256k", "-t", str(TOTAL), "-movflags", "+faststart"]
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, *sound, "-c:v", "copy", out], check=True)
    crop = out.replace(".mp4", "-4x5.mp4")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", silent, *sound, "-vf", "crop=1080:1350:0:284",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "20", "-pix_fmt", "yuv420p", crop], check=True)
    print(out, crop, NF, "frames")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stills", action="store_true")
    ap.add_argument("--only", help="shot number(s), comma separated")
    ap.add_argument("--finish", action="store_true")
    ap.add_argument("--audio", default=os.path.join(HERE, "audio", "mix.mp3"))
    ap.add_argument("--out", default=os.path.join(HERE, "spinning-black-hole-reel.mp4"))
    o = ap.parse_args()
    if o.stills:
        stills(Reel(0.5))
    elif o.finish:
        finish(Reel(), o.audio, o.out)
    else:
        R = Reel()
        for i in ([int(q) for q in o.only.split(",")] if o.only else range(len(SHOTS))):
            R.shot(i)
