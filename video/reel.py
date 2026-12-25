"""Render the frames of the 9:16 story cut (Instagram Reel). Text comes later, from reel_text.py.

python3 video/reel.py runs/NAME/impact --frames 0:600       one chunk; frames already written are skipped
python3 video/reel.py runs/NAME/impact --at 4 10 --scale 0.4 --out DIR     stills at video seconds
"""
import argparse, json, os
import cv2
from render import FPS, Run, camera, draw, frame_time

HERE = os.path.dirname(os.path.abspath(__file__))
SIZE, CENTRE_Y = (1080, 1920), 0.42                         # subject sits above the captions at y 1385
BEATS = json.load(open(f"{HERE}/reel_beats.json"))
END = BEATS["duration"]

# One entry per shot: look, then keyframes. Columns as in render.py:
#    sec     t    view   x     y    trk   az   el   exp   then one extra column named in EXTRA
# Cuts fall on beats and on the sound cues (16.14 riser, 19.22 thud, 31.25 whoosh, 41.81 swoosh).
SHOTS = [
    ("glow", None, [[0.0, 1.14, 21, 3.4, 0.4, 0, -30, 34, 1.25], [2.9, 1.34, 23, 3.0, 1.4, 0, -22, 37, 1.1]]),
    ("glow", None, [[2.9, 0.02, 22, 14.5, -16.0, 0, -62, 12, 1.05], [5.6, 0.25, 23, 12.5, -12.0, 0, -68, 18, 1.05],
                    [8.0, 0.44, 31, 7.0, -7.0, 0, -82, 30, 1.05]]),
    ("cores", "cut", [[8.0, 0.44, 31, 7.0, -7.0, 0, -82, 30, 1.05, 7.0], [9.5, 0.50, 28, 6.2, -6.0, 0, -78, 60, 0.95, 0.0],
                      [13.2, 0.62, 24, 5.0, -4.2, 0, -70, 64, 0.95, 0.0]]),
    ("glow", None, [[13.2, 0.55, 26, 5.4, -4.8, 0, -62, 28, 1.05], [19.22, 0.955, 21, 3.6, -0.2, 0, -44, 32, 1.05]]),
    ("glow", None, [[19.22, 0.955, 20, 3.6, 0.0, 0, -44, 32, 1.15], [20.9, 1.10, 21, 3.2, 0.5, 0, -36, 34, 1.15]]),
    ("pressure", "cut", [[20.9, 0.97, 21, 2.2, 0.6, 0, -50, 66, 0.62, 0.0], [25.4, 1.42, 24, 1.0, 1.8, 0, -40, 66, 0.62, 0.0]]),
    ("cores", "cut", [[25.4, 1.42, 26, 0.5, 2.0, 0, -40, 64, 0.8, 0.0], [27.4, 4.0, 40, -6.0, -2.0, 0, -30, 64, 0.55, 0.0],
                      [29.2, 8.0, 26, 0.0, 0.0, 1, -10, 62, 0.45, 0.0], [31.25, 12.5, 17, 0.0, 0.0, 1, 10, 60, 0.45, 0.0]]),
    ("glow", None, [[31.25, 1.55, 32, -2.0, 3.0, 0, 5, 44, 0.9], [32.9, 2.75, 47, -7.5, 2.6, 0, 40, 44, 0.6],
                    [34.4, 4.30, 48, -4.0, 1.5, 0, 57, 42, 0.42], [36.0, 7.10, 44, 0.0, 0.0, 1, 72, 38, 0.25],
                    [37.4, 9.20, 62, 2.0, 5.0, 1, 80, 40, 0.28], [38.8, 11.0, 60, 0.0, 2.0, 1, 86, 34, 0.27]]),
    ("glow", None, [[38.8, 11.0, 60, 0.0, 2.0, 1, 86, 34, 0.27], [41.81, 12.6, 46, 0.0, 0.0, 1, 98, 24, 0.26]]),
    ("origin", "mix", [[41.81, 12.6, 46, 0.0, 0.0, 1, 98, 24, 0.27, 0.0], [42.3, 12.8, 44, 0.0, 0.0, 1, 100, 25, 0.65, 1.0],
                       [47.2, 14.8, 32, 0.0, 0.0, 1, 125, 40, 0.65, 1.0]]),
    ("origin", "mix", [[47.2, 0.30, 30, 6.6, -6.2, 0, -50, 26, 0.32, 1.0], [54.2, 0.66, 26, 6.6, -4.0, 0, -80, 34, 0.32, 1.0]]),
    ("glow", None, [[54.2, 14.8, 32, 0.0, 0.0, 1, 125, 30, 0.25], [57.9, 16.1, 90, 0.0, 0.0, 1, 150, 16, 0.32]]),
    ("glow", None, [[57.9, 0.985, 19, 3.6, 0.2, 0, -37, 32, 1.25], [END, 1.14, 21, 3.4, 0.4, 0, -30, 34, 1.25]]),
]


def view(sec):
    """Look, camera and streak time for one moment of the video."""
    look, extra, keys = next((s for s in SHOTS if sec < s[2][-1][0]), SHOTS[-1])
    shot = [k[:9] for k in keys]
    c = camera(sec, [shot])
    if extra:
        c[extra] = camera(sec, [[k[:8] + [k[9]] for k in keys]])["exp"]     # the tenth column, joined the same way
    if look == "cores" and sec > 20:
        c["mark"] = 1.0                                     # after the impact, Theia's iron is drawn whiter than Earth's
    if look == "origin" and sec < 47.2:
        c["dim"], c["spark"] = 0.93 * c["mix"], 1 + 2 * c["mix"]      # the ring is the point here, so the planet steps back
    return look, c, frame_time(sec, [shot])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--scale", type=float, default=1)
    ap.add_argument("--frames", default=":")
    ap.add_argument("--at", type=float, nargs="*")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "runs", "frames_reel"))
    o = ap.parse_args()
    os.makedirs(o.out, exist_ok=True)
    run, last = Run(o.run), round(END * FPS)
    a, _, b = o.frames.partition(":")
    frames = [round(s * FPS) for s in o.at] if o.at is not None else range(int(a or 0), min(int(b or last), last))
    for f in frames:
        path = f"{o.out}/r{f:04d}.jpg"
        if o.at is None and os.path.exists(path):
            continue
        look, c, dt = view(f / FPS)
        high = CENTRE_Y - 0.05 * (f / FPS < 2.9 or f / FPS >= 57.9)          # room for the headline under the collision
        cv2.imwrite(path + ".tmp.jpg", draw(run, c, dt, o.scale, SIZE, high, look, f)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 97])
        os.replace(path + ".tmp.jpg", path)
    print("done", len(frames))


if __name__ == "__main__":
    main()
