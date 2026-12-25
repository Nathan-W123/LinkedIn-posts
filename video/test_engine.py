"""Quick checks of the engine: python3 test_engine.py  (about 30 s, writes nothing outside /tmp and chunks/selftest)"""
import shutil
import time

import numpy as np

from engine import *
from engine import _CDF, _polyline


def flux(P, cam, w=1.6):
    f = Frame(cam, background=(0, 0, 0))
    f.tracks(P, (1, 1, 1), 1.0, w, knee=None, smooth=False)
    return f.img[..., 0]


cam = Camera((0, 0, -1000.0), (0, 0, 0), up=(0, 1, 0), fov=40, scale=0.5)
# 1. brightness does not depend on vertex density
a, b = np.array([-150.3, -80.1, 0]), np.array([140.2, 190.7, 60])
im = [flux(a + (b - a) * np.linspace(0, 1, n)[:, None], cam) for n in (2, 50, 5000)]
print("density: max pixel difference", max(abs(i - im[0]).max() for i in im[1:]), "of", im[0].max())
assert max(abs(i - im[0]).max() for i in im[1:]) < 0.02 * im[0].max()
# 2. NaN really breaks a track
P = np.array([[-200, 0, 0], [-100, 0, 0], [np.nan] * 3, [100, 0, 0], [200, 0, 0]], float)
i = flux(P, cam)
assert i[:, cam.W // 2 - 20:cam.W // 2 + 20].max() == 0 and i.max() > 0.3
# 3. spheres hide what is behind them, not what is in front; size on screen is right
c = Camera((-80000.0, 0, 0), (0, 0, 0), fov=6, scale=1)
for x, seen in ((3000.0, False), (-3000.0, True)):
    f = Frame(c, background=(0, 0, 0))
    f.sphere(MOON.but(gain=0, ambient=(0, 0, 0)), (0, 0, 0), np.eye(3), (0, 0, 1))
    f.tracks(np.array([[x, -900, 0], [x, 900, 0]]), knee=None)
    assert (f.img.max() > 0.3) == seen
    f2 = Frame(c)
r = np.sqrt(f.cov.sum() / np.pi)
want = c.focal * np.tan(np.arcsin(R_MOON / 80000))
print(f"Moon radius on screen {r:.3f} px, geometry says {want:.3f} px")
assert abs(r - want) < 0.05
# 4. look_two puts both points where asked
c = look_two((475000, 9000, 12000), (390000, 0, 0), (0, 0, 0), (0.1, -0.5), (-0.2, 0.6))
q = c.project(np.array([[390000, 0, 0], [0, 0, 0.0]]))
s = np.stack([(q[:, 0] - c.cx), (c.cy - q[:, 1])], 1) / (c.H / 2)
assert np.allclose(s, [[0.1, -0.5], [-0.2, 0.6]], atol=1e-6)
assert np.allclose(c.R @ c.R.T, np.eye(3)) and np.linalg.det(c.R) < 0  # right, up, forward
# 5. worst-case speed, full resolution: 257 x 2000 vertices all on screen
rng = np.random.default_rng(0)
t = np.linspace(0, 1, 2000)
T = [np.stack([390000 * (1 - t), 30000 * np.sin(np.pi * t) * k[0], 30000 * np.sin(np.pi * t) * k[1]], 1)
     for k in rng.normal(size=(257, 2)) * 0.4]
cam = look_two((475000, 9000, 12000), (390000, 0, 0), (0, 0, 0), (0.1, -0.5), (-0.2, 0.6))
for _ in range(2):
    t0 = time.time()
    f = Frame(cam)
    f.stars()
    f.sphere(EARTH, (0, 0, 0), np.eye(3), (0, -1, 0.2))
    f.sphere(MOON, (390000, 0, 0), np.eye(3), (0, -1, 0.2))
    t1 = time.time()
    n = f.tracks(T, intensity=0.4, width=0.6)
    t2 = time.time()
    f.finish()
    t3 = time.time()
print(f"257x2000 tracks at 1080x1350: {t2 - t1:.2f} s ({n} segments), whole frame {t3 - t0:.2f} s")
for name, body, d in (("Moon", MOON, 1900.0), ("Earth", EARTH, 8000.0)):
    f = Frame(Camera((-d, 0, 0), (0, 0, 0), fov=60))
    t0 = time.time()
    f.sphere(body, (0, 0, 0), np.eye(3), (-1, 0.6, 0.2))
    print(f"{name} filling the frame: {time.time() - t0:.2f} s")


# 6. chunked encoder, resume
def frame(i):
    f = Frame(Camera((-80000.0, 0, 0), (0, 0, 0), fov=6 - 0.05 * i, scale=0.5))
    f.stars()
    f.sphere(MOON, (0, 0, 0), np.eye(3), (-1, 1, 0))
    return f.finish()


shutil.rmtree(HERE / "chunks" / "selftest", ignore_errors=True)
assert render_video(frame, 45, "/tmp/selftest.mp4", "selftest", chunk=15, max_seconds=0) is None
assert render_video(frame, 45, "/tmp/selftest.mp4", "selftest", chunk=15)
n = subprocess.run("ffprobe -v error -count_frames -select_streams v -show_entries stream=nb_read_frames,pix_fmt,width,height,r_frame_rate "
                   "-of csv=p=0 /tmp/selftest.mp4", shell=True, capture_output=True, text=True).stdout.strip()
print("encoded:", n)
assert n.endswith("45")
shutil.rmtree(HERE / "chunks" / "selftest")
print("all checks passed")
