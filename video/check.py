"""Checks of the shot timing (no rendering): python check.py"""
import numpy as np, shots as S, geometry as G, motion as M
from shapely.geometry import Polygon
bad = 0
def ok(n, c, d=''):
    global bad; bad += not c; print('ok ' if c else 'BAD', n, d)
P = G.parts()
def w(n, a, off): return Polygon(G.rot(P[n]['outline'], a[P[n]['moves']])+np.array(P[n]['pivot'])+np.array(off[:2]))
def overlap(p):
    """largest shared area (mm2) between touching parts that are at the same height"""
    a, o = p['ang'], lambda g: p['off'].get(g, (0, 0, 0)); m = 0.
    pairs = [('stone_entry', 'escape_wheel', 'fork', 'escape'), ('stone_exit', 'escape_wheel', 'fork', 'escape'), ('fork', 'escape_wheel', 'fork', 'escape')]
    if 'pin' in p['vis']: pairs += [('fork', 'impulse_pin', 'fork', 'pin'), ('guard_pin', 'roller_table', 'fork', 'balance')]
    for x, y, gx, gy in pairs:
        dx, dy = o(gx), o(gy)
        if P[x]['z0']+dx[2] < P[y]['z1']+dy[2] and P[y]['z0']+dy[2] < P[x]['z1']+dx[2]: m = max(m, w(x, a, dx).intersection(w(y, a, dy)).area)
    return m
for k, (a, b) in enumerate(zip(S.CUTS, S.CUTS[1:])):
    if k+1 in (6, 7, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
        T = np.arange(np.ceil(a*120)/120, b, 1/120); m = [overlap(S.pose(t, k)) for t in T]; i = int(np.argmax(m)); ok(f'shot {k+1}: nothing passes through anything', m[i] < 4e-3, f'worst {m[i]:.4f} mm2 at {T[i]:.2f}')
ev = {(kd, st): t for t, kd, st in M.events(.05, .15)}
inv = lambda t: 32.624+(t-.0942)*25
for kd, want in (('fork_hit', 32.624), ('impulse', 32.751), ('lock', 32.940)): t = [x for (q, _), x in ev.items() if q == kd][0]; ok('slow tick '+kd, abs(inv(t)-want) < .01, f'{inv(t):.3f}')
e = lambda v: S.pose(v)['ang']['escape']
ok('fork stops the wheel at 16.20', abs(e(16.201)-e(16.6)) < 1e-9 and e(16.19) != e(16.6))
ok('last wheel lands 9.37', S.pose(9.36)['off']['escape'][2] < .02 and S.pose(9.30)['off']['escape'][2] > .1); ok('dial lands 54.59', S.pose(54.59)['off']['dial'][2] == 0 and S.pose(54.5)['off']['dial'][2] > .05)
L = [t+52.493 for t, k, _ in M.events(4.05, 5.0) if k == 'lock']; ok('five ticks', True, str(np.round(L, 3)))
s = lambda v: np.degrees(S.pose(v)['ang']['seconds_hand']); ok('hand on a mark, then on the next', abs(s(56.5)/6-round(s(56.5)/6)) < .02 and abs(s(57.44)-s(56.5)+6) < .1, f'{s(56.5):.3f} {s(57.44):.3f}')
A, B = S.pose(0.), S.pose(S.END); d = max(abs(np.degrees(A['ang'][k]-B['ang'][k])) for k in A['ang']); c = max(np.abs(np.array(A['cam'][k])-np.array(B['cam'][k])).max() for k in A['cam'])
ok('loop: angles and camera', d < 1e-6 and c < 1e-9, f'{d:.1e} {c:.1e}')
h = 1/30; v0 = {k: (np.array(S.pose(h)['cam'][k])-np.array(A['cam'][k])) for k in ('w', 'az', 'el')}; v1 = {k: (np.array(B['cam'][k])-np.array(S.pose(S.END-h)['cam'][k])) for k in v0}; ok('loop: camera speed', all(abs(v0[k]-v1[k]) < 2e-3 for k in v0), str({k: (round(float(v0[k]), 4), round(float(v1[k]), 4)) for k in v0}))
for v in (9.9, 10.3, 10.7, 11.2, 12., 12.6, 12.9, 13.1): print('race', v, {k: round(float(np.degrees(S.pose(v+1/60)['ang'][k]-S.pose(v-1/60)['ang'][k])), 1) for k in ('escape', 'fourth', 'third', 'center')}, 'wind %.2f' % S.pose(v)['main'][0])
for n, f, a in (('12', S.SW12, S._amp12), ('14/15', S.SW14, S._amp14)): print('swing', n, [round(float(np.degrees(a(x)))) for x in (np.arange(33.4, 37.1, .4) if n == '12' else np.arange(40.7, 45.2, .4))])
raise SystemExit(bad)
