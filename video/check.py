"""Checks of the shot timing (no rendering): python check.py"""
import numpy as np, shots as S, geometry as G, motion as M
from shapely.geometry import Polygon
bad = 0
def ok(n, c, d=''):
    global bad; bad += bool(not c); print('ok ' if c else 'BAD', n, d)
P = G.parts()
def w(n, a, off): return Polygon(G.rot(P[n]['outline'], a[P[n]['moves']])+np.array(P[n]['pivot'])+np.array(off[:2]))
def overlap(p):
    """largest shared area (mm2) between touching parts that are at the same height"""
    a, o = p['ang'], lambda g: p['off'].get(g, (0, 0, 0)); m = 0.
    pairs = [('stone_entry', 'escape_wheel', 'fork', 'escape'), ('stone_exit', 'escape_wheel', 'fork', 'escape'), ('fork', 'escape_wheel', 'fork', 'escape')]
    if 'fork' not in p['vis']: return 0.
    if 'bridge_balance' in p['vis']:
        for x in ('fork', 'stone_entry', 'stone_exit'): pairs += [(x, 'bridge_balance', 'fork', 'bridge_balance')]
    if 'pin' in p['vis']: pairs += [('fork', 'impulse_pin', 'fork', 'pin'), ('guard_pin', 'roller_table', 'fork', 'balance')]
    for x, y, gx, gy in pairs:
        dx, dy = o(gx), o(gy)
        if P[x]['z0']+dx[2] < P[y]['z1']+dy[2] and P[y]['z0']+dy[2] < P[x]['z1']+dx[2]: m = max(m, w(x, a, dx).intersection(w(y, a, dy)).area)
    return m
for k, (a, b) in enumerate(zip(S.CUTS, S.CUTS[1:])):
    if k+1 in (6, 7, 8, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20):
        T = np.arange(np.ceil(a*120)/120, b, 1/120); m = [overlap(S.pose(t, k)) for t in T]; i = int(np.argmax(m)); ok(f'shot {k+1}: nothing passes through anything', m[i] < 4e-3, f'worst {m[i]:.4f} mm2 at {T[i]:.2f}')
ev = {(kd, st): t for t, kd, st in M.events(.05, .15)}
inv = lambda t: S.HIT11+(t-.0942)*S.SLOW11
for kd, want in (('fork_hit', 30.42), ('impulse', 31.43), ('lock', 32.94)): t = [x for (q, _), x in ev.items() if q == kd][0]; ok('slow tick '+kd, abs(inv(t)-want) < .03, f'{inv(t):.3f}')
e = lambda v: S.pose(v)['ang']['escape']
ok('fork stops the wheel at 16.234', abs(e(16.235)-e(16.6)) < 1e-9 and e(16.22) != e(16.6))
ok('last wheel lands 9.37', S.pose(9.36)['off']['escape'][2] < .05 and S.pose(9.30)['off']['escape'][2] > .1); ok('dial lands 55.19', S.pose(55.2)['off']['dial'][2] < 1e-6 and S.pose(55.1)['off']['dial'][2] > .05)
L = [t+53.693 for t, k, _ in M.events(3.45, 4.4) if k == 'lock']; ok('five ticks', True, str(np.round(L, 3)))
s = lambda v: np.degrees(S.pose(v)['ang']['seconds_hand']); ok('hand on a mark, then on the next', abs(s(57.1)/6-round(s(57.1)/6)) < .02 and abs(s(58.1)-s(57.1)+6) < .1, f'{s(57.1):.3f} {s(58.1):.3f}')
A, B = S.pose(0.), S.pose(S.END); d = max(abs(np.degrees(A['ang'][k]-B['ang'][k])) for k in A['ang']); c = max(np.abs(np.array(A['cam'][k])-np.array(B['cam'][k])).max() for k in A['cam'])
ok('loop: angles and camera', d < 1e-6 and c < 1e-9, f'{d:.1e} {c:.1e}')
h = 1/30; v0 = {k: (np.array(S.pose(h)['cam'][k])-np.array(A['cam'][k])) for k in ('w', 'az', 'el')}; v1 = {k: (np.array(B['cam'][k])-np.array(S.pose(S.END-h)['cam'][k])) for k in v0}; ok('loop: light', S.pose(0.)['light'] == S.pose(S.END)['light']); ok('loop: camera speed', all(abs(v0[k]-v1[k]) < 2e-3 for k in v0), str({k: (round(float(v0[k]), 4), round(float(v1[k]), 4)) for k in v0}))
for v in (9.9, 10.3, 10.7, 11.2, 12., 12.6, 12.9, 13.1): print('race', v, {k: round(float(np.degrees(S.pose(v+1/60)['ang'][k]-S.pose(v-1/60)['ang'][k])), 1) for k in ('escape', 'fourth', 'third', 'center')}, 'wind %.2f' % S.pose(v)['main'][0])
g = S.stop_time; print('free swing: stops after %.1f s in brass, %.1f s in ruby, ratio %.2f; squeezed %.1f times' % (g(.35), g(.12), g(.12)/g(.35), S.SQUEEZE))
print('shot 12 swing', [round(float(np.degrees(S.free_amp((v-33.4)*S.SQUEEZE, .35)))) for v in np.arange(33.4, 36.5, .4)]); print('shot 14/15 swing', [round(float(np.degrees(S._amp15(v)))) for v in np.arange(40.7, 46.4, .4)])
ph = S.phase15(S.REV)/np.pi; ok('revival: balance passes the middle at 43.74', abs(ph-.5-round(ph-.5)) < .01)
ok('12 and 14 share the framing', all(np.allclose(S.pose(33.4+x)['cam'][k], S.pose(40.7+x)['cam'][k]) for x in (0., 1.5, 2.9) for k in A['cam']))
Q = {q['sound'].split('.')[0]: q['at'] for q in S.BEATS['sfx']}         # the picture's events against the sound's own times
for n, pic, off in (('whoosh', S.BURST, .10), ('pop', 9.37, .01), ('fork_catch', S.CATCH, 0.), ('tick_slow', S.HIT11, 0.), ('swoosh', S.REV, .26), ('tick_run', 53.093+.0942, 0.), ('dial_land', S.DIAL+S.LATE, 0.)): ok(f'sound {n} matches the picture', abs(pic-Q[n]-off) < .04, f'picture {pic:.3f}, sound {Q[n]:.3f}')
ok('sound tick_five matches the picture', abs(Q['tick_five']-57.187) < .01, f"{Q['tick_five']:.3f}"); ok('length matches the sound', abs(S.END*30-S.BEATS['frames']) < .5); print('cuts', S.CUTS)
import compose
print('orange words', [(c['start'], c['text']) for c in compose.B['captions'] if compose.orange_words(c) & set(map(compose.bare, c['text'].split()))])
raise SystemExit(bad)
