"""Assemble the Instagram Reel (1080x1920) from rendered shots, airflow frames, cross-section views, captions and the soundtrack.
python3 video/reel.py --stills DIR   one frame per clip (uses whatever frames exist)
python3 video/reel.py                video/tacoma_reel.mp4 and the 4:5 crop video/tacoma_reel_4x5.mp4
Timing: reel_shots.json (cuts) and audio/beats.json (captions, headline). Only pulse TIMING is simulated; their look is drawn."""
import argparse, json, math, os, subprocess, sys
import cv2, numpy as np
from PIL import Image, ImageDraw, ImageFilter
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from add_text import equation, font
W, H, FPS = 1080, 1920, 30
R = json.load(open(f"{HERE}/reel_shots.json")); EDIT, SHOTS = R["edit"], R["shots"]; B = json.load(open(f"{HERE}/audio/beats.json"))
FRAMES = {"flow": "reel_flow", "still": "reel_still"}
SOFT = {"Q2", "Q3", "G2", "G3"}; XF = 6                 # time jumps inside beat 8 dissolve; everything else is a straight cut
CAP_Y, SAFE_W = 1385, 780                               # keeps text left of x = 930, clear of Instagram's buttons
EQ = [((31.12, 37.45), [r"$M_{\mathrm{wind}} = \rho B^4 (\omega A_2^{*}\,\dot{\alpha}$", r"$+\; \omega^2 A_3^{*}\,\alpha + \ldots)$"]),
      ((37.45, 41.1), [r"$I(\ddot{\alpha} + 2\zeta\omega\,\dot{\alpha} + \omega^2\alpha)$", r"$= M_{\mathrm{wind}}$"]),
      ((41.1, 44.2), [r"$\zeta_{\mathrm{total}} = \zeta - \frac{\rho B^4 A_2^{*}}{2I} < 0$"])]
PRM = {l.split()[0]: float(l.split()[1]) for l in open(f"{HERE}/../data/params.cfg") if l.strip() and l[0] != "#"}
HB = PRM["B"] / 2
RUN = {}
def twist(path, t):
    if path not in RUN:
        raw = [l.strip().split(",") for l in open(f"{HERE}/../{path}") if l[0] != "#"]; i = raw[0].index("a02")
        RUN[path] = np.array([[float(r[0]), float(r[i])] for r in raw[1:]])
    d = RUN[path]; return np.interp(t, d[:, 0], d[:, 1])
SECTION = {"S": ("results/story_resonance.csv", 1140.0 + 5.0 / 4, 4, 0.2), "P": ("results/span_run.csv", 108.9, 1, 0.11 * 18.8 / 2.44)}   # run, start, speed, pushes per second
def section(name, i):
    """Deck cross-section at the quarter point. Twist: straight from the run, true angle. Pushes: drawn arcs, one lands each time the
    model's push peaks. Behind it, a blurred frame of the 3D scene."""
    path, t0, speed, fs = SECTION[name]; t = t0 + speed * i / FPS; a = float(twist(path, t)); PX, cx, cy, gap = 46.0, 400.0, 800.0, 4.6; k = 2
    bg = cached("bg", lambda: cv2.resize(cv2.GaussianBlur(np.asarray(Image.open(f"{HERE}/reel_frames/X1/00000.png").convert("RGB"), np.float32), (0, 0), 16), (W + 120, H)))
    img = bg[:, int(i * .2) % 120:][:, :W] * .72; g = np.zeros((H, W), np.float32)
    rot = lambda q: (np.asarray(q) @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])) * PX * [1, -1] + [cx, cy]     # windward (right) edge up is positive
    edge = rot([[HB, 0]])[0]; k0 = math.floor(t * fs - .25); th = np.linspace(-.42, .42, 40)
    for q in range(k0 - 1, k0 + 5):
        u = (q + .25) - t * fs                          # pushes still to come before this one lands
        if u >= 0:
            x = edge[0] + u * gap * PX; w = min(1, max(0, (W + 60 - x) / 200)) * .9
            pts = np.column_stack([x + 620 * (1 - np.cos(th)), cy + 620 * np.sin(th)]); cv2.polylines(g, [np.round(pts * 8).astype(np.int32)], False, w, 13, cv2.LINE_AA, 3)
        else:
            f = math.exp(-(t - (q + .25) / fs) / speed / .16)
            if f > .03: cv2.line(g, *[tuple(int(v * 8) for v in rot([p])[0]) for p in ((HB, -PRM["D"] / 2), (HB, PRM["D"] / 2))], f, 46, cv2.LINE_AA, 3)
    m = np.clip(.8 * cv2.GaussianBlur(g, (0, 0), 3) + .9 * cv2.GaussianBlur(g, (0, 0), 20), 0, 1)[..., None]; img = img * (1 - .85 * m) + np.array([238, 246, 255.]) * .85 * m
    deck = np.zeros((H * k, W * k), np.uint8)
    for x0, x1, y0, y1 in ((-HB - .15, -HB + .15, -1.22, 1.22), (HB - .15, HB + .15, -1.22, 1.22), (-HB, HB, -.14, .14)):
        cv2.fillPoly(deck, [np.round(rot([[x0, y0], [x1, y0], [x1, y1], [x0, y1]]) * k * 8).astype(np.int32)], 255, cv2.LINE_AA, 3)
    d = cv2.resize(deck, (W, H), interpolation=cv2.INTER_AREA).astype(np.float32)[..., None] / 255; sh = cv2.GaussianBlur(d, (0, 0), 12)[..., None]
    img = img * (1 - .5 * sh); return (img * (1 - d) + np.array([246, 243, 234.]) * d).astype(np.float32)
def raw(name, i):
    if name in SECTION: return section(name, i) if os.path.exists(f"{HERE}/reel_frames/X1/00000.png") else None
    p = f"{HERE}/{FRAMES[name]}/{i:05d}.png" if name in FRAMES else f"{HERE}/reel_frames/{name}/{i:05d}.png"
    if not os.path.exists(p): return None
    im = Image.open(p).convert("RGB"); im = im if im.size == (W, H) else im.resize((W, H)); return np.asarray(im, np.float32)
def shadowed(im, blur=10, gain=1.4):
    a = im.getchannel("A").filter(ImageFilter.GaussianBlur(blur)).point(lambda v: min(255, int(v * gain))); z = Image.new("L", im.size, 0)
    out = Image.merge("RGBA", [z, z, z, a]); out.alpha_composite(im); return np.asarray(out, np.float32)
def text(lines, y, size, max_w, stroke=0, weight="Bold"):
    im = Image.new("RGBA", (W, H)); d = ImageDraw.Draw(im)
    while max(d.textlength(l, font=font(size, weight)) for l in lines) > max_w: size -= 2
    for l in lines: d.text((W / 2, y), l, font=font(size, weight), fill="white", anchor="mm", stroke_width=stroke, stroke_fill=(12, 16, 22)); y += round(size * 1.16)
    return im
def eq_layer(lines):
    im = Image.new("RGBA", (W, H)); es = [equation(l, 0, 1.0) for l in lines]            # one common scale for all lines
    s = min(SAFE_W / max(e.width for e in es), (128 if len(es) > 1 else 190) / max(e.height for e in es)); es = [e.resize((round(e.width * s), round(e.height * s)), Image.LANCZOS) for e in es]
    y = CAP_Y - 78 - sum(e.height + 14 for e in es); band = Image.new("L", (W, H), 0); ImageDraw.Draw(band).rectangle([0, y - 5, W, CAP_Y + 40], fill=120)
    z = Image.new("L", (W, H), 0); out = Image.merge("RGBA", [z, z, z, band.filter(ImageFilter.GaussianBlur(45))])
    for e in es: im.alpha_composite(e, ((W - e.width) // 2, y)); y += e.height + 14
    out.alpha_composite(Image.fromarray(shadowed(im).astype(np.uint8), "RGBA")); return np.asarray(out, np.float32)
CACHE = {}
def cached(key, make):
    if key not in CACHE:
        if len(CACHE) > 12: CACHE.pop(next(iter(CACHE)))
        CACHE[key] = make()
    return CACHE[key]
def over(img, lay, w=1.0): a = lay[..., 3:] / 255 * w; return img * (1 - a) + lay[..., :3] * a
def headline_lines():
    w = B["headline"].split(); k = min(range(1, len(w)), key=lambda i: abs(len(" ".join(w[:i])) - len(" ".join(w[i:])))); return [" ".join(w[:k]), " ".join(w[k:])]
def compose(n):
    e = next(i for i, (_, a, b) in enumerate(EDIT) if a <= n < b); name, a, _ = EDIT[e]; img = raw(name, n - a)
    if img is None: return None
    if name in SOFT and n - a < XF:
        pn, pa, _ = EDIT[e - 1]; p = raw(pn, n - pa); u = (n - a + 1) / (XF + 1); img = img if p is None else p * (1 - u) + img * u
    t = n / FPS; end = EDIT[-1][2] / FPS
    w = max(np.clip((3.0 - t) / .2, 0, 1), np.clip((t - end + 1.0) / .5, 0, 1))
    if w > 0: img = over(img, cached("head", lambda: shadowed(text(headline_lines(), 350, 104, 930), 12, 1.3)), w)
    for (s, f), lines in EQ:
        if s <= t < f: img = over(img, cached(lines[0], lambda: eq_layer(lines)))
    for c in B["captions"]:
        if c["start"] <= t < c["end"]: img = over(img, cached(c["text"] + str(c["start"]), lambda: shadowed(text([c["text"]], CAP_Y, 86, SAFE_W, 7), 8, 1.0)))
    return img.clip(0, 255).astype(np.uint8)
def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--stills"); ap.add_argument("--at", type=float, nargs="*"); a = ap.parse_args()
    if a.stills:
        os.makedirs(a.stills, exist_ok=True)
        for k, (nm, s, e) in enumerate(EDIT):
            for q in ([(s + e) // 2] if not a.at else [round(t * FPS) for t in a.at if s <= round(t * FPS) < e]):
                f = compose(q)
                if f is not None: Image.fromarray(f).save(f"{a.stills}/{k:02d}_{nm}_{q:04d}.png")
        return
    n = EDIT[-1][2]; miss = [(nm, i) for nm, s, e in EDIT if nm not in SECTION for i in range(e - s) if not os.path.exists(f"{HERE}/{FRAMES[nm]}/{i:05d}.png" if nm in FRAMES else f"{HERE}/reel_frames/{nm}/{i:05d}.png")]
    if miss: sys.exit(f"{len(miss)} frames missing, first {miss[0]}")
    tmp = f"{HERE}/layers/reel_silent.mp4"; os.makedirs(f"{HERE}/layers", exist_ok=True)
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", tmp], stdin=subprocess.PIPE)
    for i in range(n): p.stdin.write(compose(i).tobytes())
    p.stdin.close(); assert p.wait() == 0
    mix = f"{HERE}/audio/mix.mp3"; out = f"{HERE}/tacoma_reel.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", tmp, "-i", mix, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", out], check=True)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out, "-vf", "crop=1080:1350:0:285", "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", f"{HERE}/tacoma_reel_4x5.mp4"], check=True)
    print(n, "frames ->", out)
if __name__ == "__main__": main()
