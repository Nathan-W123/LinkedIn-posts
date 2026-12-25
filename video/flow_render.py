#!/usr/bin/env python3
"""Render the flow visual: smoke advected by the simulated air velocity around the twisting deck section.

VISUAL ONLY: the flow run follows the twist from results/span_run.csv, it does not drive the bridge model.
Input : build/flow/<run>.bin (velocity window written by build/flow2d)
Output: video/flow_frames/%05d.png, 1080x1350, 30 fps, 4x real time.
Pale smoke enters in thin sheets with the wind; amber smoke is released at the surface of the windward girder,
so it marks the air that separates there and rolls up. Both are passive tracers, both fade slowly.
"""
import argparse, os, time
import numpy as np
from numba import njit, prange, set_num_threads
from PIL import Image

FPS, SPEED = 30, 4.0
B, D, U = 11.88, 2.44, 18.8
PITCH = 0.86                    # spacing of the pale smoke sheets, m
CO = 4                          # pixels per backtrace node
ap = argparse.ArgumentParser()
ap.add_argument('--bin', default='build/flow/final.bin')
ap.add_argument('--out', default='video/flow_frames')
ap.add_argument('--only', default='', help='comma list of frames to write (all are still computed)')
ap.add_argument('--last', type=int, default=149)
ap.add_argument('--reel', action='store_true', help='1080x1920 for the Reel: deck higher, mirrored so the wind comes from the right as in the 3D shots')
ap.add_argument('--start', type=float, default=None, help='simulated time of frame 0 (default: start of the saved window)')
a = ap.parse_args()
W, H = 1080, 1920 if a.reel else 1350
PX = 60.0 if a.reel else 55.0                       # pixels per metre: the deck spans about 60 % of the frame width
CX, CY = 0.475 * W, 720.0 if a.reel else 0.605 * H  # deck centre in the frame
FADE = (1270.0, -170.0) if a.reel else (0.235 * H, 0.12 * H)   # where the tracers fade out behind the text: edge, width in pixels
set_num_threads(2)

raw = open(a.bin, 'rb')
hd = np.fromfile(raw, 'f8', 10)
nw, nh = int(hd[0]), int(hd[1])
gx0, gy0, dx, rate, ts, t0, t1, wall = hd[2:]
rec = np.memmap(a.bin, np.uint8, 'r', offset=80)
rs = 16 + 4 * nw * nh
nrec = len(rec) // rs
gx0 *= dx; gy0 *= dx            # metres, relative to the deck centre, y up


def load(k):
    b = np.asarray(rec[k * rs:(k + 1) * rs])
    t, al = b[:16].view('f8')
    return t, al, b[16:].view('f2').reshape(nh, nw, 2).astype('f4') * U


# dye grid: one cell per output pixel, extended upstream to the edge of the saved window
ML = int((-gx0 * PX - CX)) - 6
GW = W + ML
MB = 40
GH = H + MB                     # small margin below


@njit(fastmath=True, inline='always')
def bil(v, x, y, c):
    x = min(max(x, 0.0), v.shape[1] - 1.001); y = min(max(y, 0.0), v.shape[0] - 1.001)
    i = int(x); j = int(y); fx = x - i; fy = y - j
    return (v[j, i, c] * (1 - fx) + v[j, i + 1, c] * fx) * (1 - fy) + (v[j + 1, i, c] * (1 - fx) + v[j + 1, i + 1, c] * fx) * fy


@njit(fastmath=True, inline='always')
def wts(f):
    return (-0.5 * f + f * f - 0.5 * f**3, 1 - 2.5 * f * f + 1.5 * f**3, 0.5 * f + 2 * f * f - 1.5 * f**3, -0.5 * f * f + 0.5 * f**3)


@njit(fastmath=True, inline='always')
def hbox(x, y, hb, hd, tw):
    """Signed distance to the H section in metres; also distance to the windward girder."""
    def box(px, py, ax, ay):
        qx = abs(px) - ax; qy = abs(py) - ay
        return np.sqrt(max(qx, 0.0)**2 + max(qy, 0.0)**2) + min(max(qx, qy), 0.0)
    g = box(x + hb - tw, y, tw, hd)
    return min(min(g, box(x - hb + tw, y, tw, hd)), box(x, y, hb - tw, tw)), g


@njit(fastmath=True)
def seed(y, t):
    """Smoke sheets entering with the wind. Each sheet's strength drifts slowly in time, so that
    the thicker and thinner stretches show the wind carrying it."""
    n = np.round(y / PITCH)
    s = 0.5 + 0.5 * np.cos(2 * np.pi * y / PITCH)
    ph = 2.399963 * n
    puff = 0.72 + 0.28 * np.sin(2 * np.pi * t / (1.15 + 0.25 * np.sin(1.7 * n)) + ph)
    return s**3 * puff * np.exp(-(y / 5.6)**4)


@njit(parallel=True, fastmath=True)
def backtrace(dis, v0, v1, dt, px, cx, cy, ml, gx0, gy0, dx):
    """Backward displacement in pixels on every CO-th pixel, midpoint rule."""
    for j in prange(dis.shape[0]):
        for i in range(dis.shape[1]):
            sx = ((i * CO - ml + 0.5 - cx) / px - gx0) / dx; sy = ((cy - j * CO - 0.5) / px - gy0) / dx
            u = bil(v1, sx, sy, 0); w = bil(v1, sx, sy, 1)
            hx = sx - 0.5 * dt * u / dx; hy = sy - 0.5 * dt * w / dx
            dis[j, i, 0] = 0.5 * dt * px * (bil(v0, hx, hy, 0) + bil(v1, hx, hy, 0))
            dis[j, i, 1] = 0.5 * dt * px * (bil(v0, hx, hy, 1) + bil(v1, hx, hy, 1))


@njit(parallel=True, fastmath=True)
def advect(q, qn, dis, t, dt, al, k_cool, k_warm, px, cx, cy, ml, wall):
    gh, gw, _ = q.shape
    c = np.cos(al); s = np.sin(al)
    for j in prange(gh):
        jc = j // CO; fj = (j - jc * CO) / CO
        for i in range(gw):
            ic = i // CO; fi = (i - ic * CO) / CO
            du = (dis[jc, ic, 0] * (1 - fi) + dis[jc, ic + 1, 0] * fi) * (1 - fj) + (dis[jc + 1, ic, 0] * (1 - fi) + dis[jc + 1, ic + 1, 0] * fi) * fj
            dw = (dis[jc, ic, 1] * (1 - fi) + dis[jc, ic + 1, 1] * fi) * (1 - fj) + (dis[jc + 1, ic, 1] * (1 - fi) + dis[jc + 1, ic + 1, 1] * fi) * fj
            pi = i - du; pj = j + dw
            if pi < 1.0:                            # entered through the inflow column during this step
                fr = min(max((i - 1.0) / max(du, 1e-6), 0.0), 1.0)
                q0 = seed((cy - (j + dw * fr) - 0.5) / px, t - dt * fr); q1 = 0.0
            else:
                pj = min(max(pj, 1.0), gh - 3.0); pi = min(pi, gw - 3.0)
                ii = int(pi); jj = int(pj); fx = pi - ii; fy = pj - jj; wx = wts(fx); wy = wts(fy)
                q0 = 0.0; lo0 = 1e9; hi0 = -1e9
                for m in range(4):
                    r0 = 0.0
                    for n in range(4):
                        a0 = q[jj - 1 + m, ii - 1 + n, 0]
                        r0 += wx[n] * a0
                        if 0 < m < 3 and 0 < n < 3:
                            lo0 = min(lo0, a0); hi0 = max(hi0, a0)
                    q0 += wy[m] * r0
                q0 = min(max(q0, lo0), hi0) * k_cool
                # linear interpolation: its slight smoothing turns the amber smoke into soft, solid curls
                q1 = ((q[jj, ii, 1] * (1 - fx) + q[jj, ii + 1, 1] * fx) * (1 - fy) + (q[jj + 1, ii, 1] * (1 - fx) + q[jj + 1, ii + 1, 1] * fx) * fy) * k_warm
            X = (i - ml + 0.5 - cx) / px
            if X < -2.0:                            # amber release at the windward girder surface
                Y = (cy - j - 0.5) / px
                d, g = hbox(c * X - s * Y, s * X + c * Y, B / 2, D / 2, wall / 2)
                if g < 0.16:
                    q1 = max(q1, 1.0 - max(g, 0.0) / 0.16)
            qn[j, i, 0] = q0; qn[j, i, 1] = q1


@njit(parallel=True, fastmath=True)
def expose(acc, q, v, shut, px, cx, cy, ml, gx0, gy0, dx):
    """Motion blur: average the smoke along the path the air covers while the shutter is open."""
    ns = 12                                         # samples each way along the curved path
    h = shut / (2 * ns)
    for j in prange(H):
        for i in range(ml, ml + W):
            s0 = bil(q, i, j, 0); s1 = bil(q, i, j, 1)
            for way in (-1.0, 1.0):
                x = float(i); y = float(j)
                for n in range(ns):
                    sx = ((x - ml + 0.5 - cx) / px - gx0) / dx; sy = ((cy - y - 0.5) / px - gy0) / dx
                    x += way * h * px * bil(v, sx, sy, 0); y -= way * h * px * bil(v, sx, sy, 1)
                    s0 += bil(q, x, y, 0); s1 += bil(q, x, y, 1)
            acc[j, i, 0] = s0 / (2 * ns + 1); acc[j, i, 1] = s1 / (2 * ns + 1)


@njit(parallel=True, fastmath=True)
def vort(v, dx):
    o = np.zeros(v.shape[:2], np.float32)
    for j in prange(1, v.shape[0] - 1):
        for i in range(1, v.shape[1] - 1):
            o[j, i] = (v[j, i + 1, 1] - v[j, i - 1, 1] - v[j + 1, i, 0] + v[j - 1, i, 0]) / (2 * dx)
    return o


@njit(parallel=True, fastmath=True)
def shade(img, acc, om, al, bg, px, cx, cy, ml, gx0, gy0, dx, wall):
    c = np.cos(al); s = np.sin(al)
    for j in prange(img.shape[0]):
        for i in range(img.shape[1]):
            X = (i + 0.5 - cx) / px; Y = (cy - j - 0.5) / px
            cool = acc[j, i + ml, 0]; warm = acc[j, i + ml, 1]
            sx = min(max((X - gx0) / dx, 0.0), om.shape[1] - 1.001); sy = min(max((Y - gy0) / dx, 0.0), om.shape[0] - 1.001)
            ii = int(sx); jj = int(sy); fx = sx - ii; fy = sy - jj
            o = (om[jj, ii] * (1 - fx) + om[jj, ii + 1] * fx) * (1 - fy) + (om[jj + 1, ii] * (1 - fx) + om[jj + 1, ii + 1] * fx) * fy
            # cosmetic: tracers fade out behind the text block
            tf = min(max((j - FADE[0]) / FADE[1], 0.0), 1.0); tf = tf * tf * (3 - 2 * tf)
            cool *= tf; warm *= tf
            spin = (1 - np.exp(-abs(o) / 14.0)) * tf
            r, g, b = bg[j, 0], bg[j, 1], bg[j, 2]
            # vorticity: spinning air slightly darker and colder, so the smoke stands off it
            k = 1 - 0.45 * spin
            r *= k * (1 - 0.10 * spin); g *= k; b *= k * (1 + 0.10 * spin)
            m = 0.70 * (1 - np.exp(-1.25 * cool))
            r += (0.63 - r) * m; g += (0.71 - g) * m; b += (0.78 - b) * m
            m = 1 - np.exp(-3.4 * warm)
            h = warm * warm
            r += (0.96 + 0.04 * h - r) * m; g += (0.58 + 0.22 * h - g) * m; b += (0.27 + 0.28 * h - b) * m
            # deck
            bx = c * X - s * Y; by = s * X + c * Y
            d, gd = hbox(bx, by, B / 2, D / 2, wall / 2)
            sh = 0.55 * np.exp(-max(d, 0.0) / 0.10)
            r *= 1 - sh; g *= 1 - sh; b *= 1 - sh
            cov = min(max(0.5 - d * px, 0.0), 1.0)
            lit = 0.93 + 0.05 * min(max(by / (D / 2), -1.0), 1.0)
            r += (lit * 0.985 - r) * cov; g += (lit * 0.99 - g) * cov; b += (lit - b) * cov
            img[j, i, 0] = r; img[j, i, 1] = g; img[j, i, 2] = b


yy = (np.arange(H) + 0.5) / H
top, mid, bot = np.array([0.150, 0.185, 0.225]), np.array([0.225, 0.275, 0.325]), np.array([0.115, 0.145, 0.180])
f = np.clip(yy / 0.58, 0, 1)[:, None]; g = np.clip((yy - 0.58) / 0.42, 0, 1)[:, None]
bg = (top + (mid - top) * f * f * (3 - 2 * f)) * (1 - g * g) + bot * g * g
bg = bg.astype('f4')
dither = (np.random.default_rng(1).random((H, W, 1)) - 0.5).astype('f4')   # fixed pattern: hides banding, cannot flicker

os.makedirs(a.out, exist_ok=True)
only = {int(x) for x in a.only.split(',')} if a.only else None
sub = int(round(rate * SPEED / FPS))                # velocity snapshots per video frame
dt = 1.0 / rate
q = np.zeros((GH, GW, 2), 'f4'); qn = q.copy()
q[..., 0] = seed((CY - np.arange(GH) - 0.5) / PX, ts)[:, None]
dis = np.zeros((GH // CO + 2, GW // CO + 2, 2), 'f4')
kc, kw = np.exp(-dt / 6.0), np.exp(-dt / 3.0)       # slow fading of the tracers
img = np.zeros((H, W, 3), 'f4')
n0 = int(round(((t0 if a.start is None else a.start) - ts) * rate))
_, _, v0 = load(0)
acc = np.zeros_like(q); tic = time.time()
SHUT = 0.4 * SPEED / FPS                            # shutter open for 0.4 of a frame, in simulated seconds
for k in range(1, nrec):
    t, al, v1 = load(k)
    backtrace(dis, v0, v1, dt, PX, CX, CY, ML, gx0, gy0, dx)
    advect(q, qn, dis, t, dt, al, kc, kw, PX, CX, CY, ML, wall)
    q, qn = qn, q
    v0 = v1
    fr, ph = divmod(k - n0, sub)
    if fr < 0 or ph:
        continue
    if only is None or fr in only:
        expose(acc, q, v1, SHUT, PX, CX, CY, ML, gx0, gy0, dx)
        shade(img, acc, vort(v1, dx), al, bg, PX, CX, CY, ML, gx0, gy0, dx, wall)
        Image.fromarray((np.clip(img * 255 + 0.5 + dither, 0, 255)).astype('u1')[:, ::-1 if a.reel else 1]).save(f'{a.out}/{fr:05d}.png', compress_level=3)
    if fr == a.last:
        break
print(f'done, last frame {fr}, t={t:.2f} s, {time.time() - tic:.0f} s')
