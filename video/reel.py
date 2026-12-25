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
# Cuts fall in the gaps between lines or on the sound cues (18.75 thud, 31.77 whoosh, 42.51 swoosh).
SHOTS = [
    ("glow", None, [[0.0, 1.14, 21, 3.4, 0.4, 0, -30, 34, 1.25], [2.9, 1.34, 23, 3.0, 1.4, 0, -22, 37, 1.1]]),
    # Side-on, so both planets are about equally far from the camera and their sizes compare honestly.
    ("glow", None, [[2.9, 0.18, 38, 6.6, -5.6, 0, -108, 46, 1.05], [7.0, 0.50, 31, 6.2, -4.4, 0, -92, 54, 1.05]]),
    ("cores", "cut", [[7.0, 0.50, 31, 6.2, -4.4, 0, -92, 54, 1.05, 7.0], [8.5, 0.55, 28, 6.0, -4.2, 0, -84, 60, 0.95, 0.0],
                      [11.9, 0.64, 27, 5.4, -3.4, 0, -74, 64, 0.95, 0.0]]),
    ("glow", None, [[11.9, 0.62, 27, 5.6, -4.0, 0, -88, 42, 1.05], [18.75, 0.955, 21, 3.6, -0.2, 0, -52, 34, 1.05]]),
    ("glow", None, [[18.75, 0.955, 20, 3.6, 0.0, 0, -50, 34, 1.15], [20.6, 1.10, 21, 3.2, 0.5, 0, -38, 35, 1.15]]),
    ("pressure", "cut", [[20.6, 0.97, 22, 2.2, 0.6, 0, -50, 66, 0.62, 0.0], [25.6, 1.48, 25, 1.0, 1.8, 0, -38, 66, 0.62, 0.0]]),
    ("cores", "cut", [[25.6, 1.42, 26, 0.5, 2.0, 0, -40, 64, 0.8, 0.0], [27.8, 4.0, 40, -6.0, -2.0, 0, -30, 64, 0.55, 0.0],
                      [29.7, 8.0, 26, 0.0, 0.0, 1, -10, 62, 0.45, 0.0], [31.77, 12.5, 17, 0.0, 0.0, 1, 10, 60, 0.45, 0.0]]),
    # From hour 7.4 on: most of the arm and spray seen here (about 60%) never returns to the planet.
    ("glow", None, [[31.77, 7.40, 42, 0.0, 0.0, 1, 72, 40, 0.26], [33.4, 8.60, 54, 1.5, 4.0, 1, 78, 41, 0.28],
                    [35.2, 9.70, 60, 1.0, 4.5, 1, 82, 39, 0.28], [38.4, 11.2, 58, 0.0, 1.5, 1, 88, 33, 0.27],
                    [42.51, 12.8, 46, 0.0, 0.0, 1, 100, 24, 0.26]]),
    ("origin", "mix", [[42.51, 12.8, 46, 0.0, 0.0, 1, 100, 24, 0.27, 0.0], [43.0, 13.0, 44, 0.0, 0.0, 1, 102, 25, 0.62, 1.0],
                       [47.5, 15.0, 32, 0.0, 0.0, 1, 125, 40, 0.62, 1.0]]),
    ("origin", "mix", [[47.5, 0.30, 36, 7.2, -5.4, 0, -108, 44, 0.22, 1.0], [51.55, 0.60, 27.5, 6.0, -4.0, 0, -80, 52, 0.22, 1.0]]),
    ("origin", "mix", [[51.55, 15.0, 40, 0.0, 0.0, 1, 160, 9, 0.55, 1.0], [54.2, 16.1, 30, 0.0, 0.0, 1, 178, 14, 0.55, 1.0]]),
    ("glow", None, [[54.2, 14.8, 32, 0.0, 0.0, 1, 125, 30, 0.25], [58.4, 16.1, 90, 0.0, 0.0, 1, 150, 16, 0.32]]),
    ("glow", None, [[58.4, 0.98, 20.5, 3.6, 0.6, 0, -38, 32, 1.25], [END, 1.14, 21, 3.4, 0.4, 0, -30, 34, 1.25]]),
]
LIFT = [(0, 20.6, 0.055), (20.6, 25.6, 0.085), (47.5, 51.55, 0.05), (58.4, END, 0.055)]     # shots drawn higher, clear of text and buttons
THEIA_GAIN = 1.8           # in the origin shot of the ring every Theia particle is drawn this much brighter


def view(sec):
    """Look, camera and streak time for one moment of the video."""
    look, extra, keys = next((s for s in SHOTS if sec < s[2][-1][0]), SHOTS[-1])
    shot = [k[:9] for k in keys]
    c = camera(sec, [shot])
    if extra:
        c[extra] = camera(sec, [[k[:8] + [k[9]] for k in keys]])["exp"]     # the tenth column, joined the same way
    if look == "cores" and sec > 20:
        c["mark"] = 1.0                                     # after the impact, Theia's iron is drawn whiter than Earth's
    if look == "origin" and not 47.5 <= sec < 51.55:
        c["dim"], c["spark"] = 0.93 * c["mix"], 1 + 2 * c["mix"]      # the ring is the point here, so the planet steps back
        c["amber"] = 0.5 * c["mix"]                        # faint light turns red in the film curve; this keeps Theia the same orange as in the next shot
        c["gain"] = 1 + (THEIA_GAIN - 1) * c["mix"]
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
        high = CENTRE_Y - sum(d for a0, b0, d in LIFT if a0 <= f / FPS < b0)
        cv2.imwrite(path + ".tmp.jpg", draw(run, c, dt, o.scale, SIZE, high, look, f)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 97])
        os.replace(path + ".tmp.jpg", path)
    print("done", len(frames))


if __name__ == "__main__":
    main()
