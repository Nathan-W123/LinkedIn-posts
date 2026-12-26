"""Pose of every part at any time, from the dynamics tables in data/*.npz.  Rebuild:  python motion.py  (~2 min)

state(t, mode='run', wind0=0.8, display=(10, 9.0)) -> dict
    angles        {moves key: rad}, use with geometry.parts()[..]['moves']  (world CCW +)
    balance_beta  balance angle from rest, give it to geometry.hairspring()
    wind          mainspring wind 0..1, give it to geometry.mainspring(wind, angles['arbor'])
    free_u        for geometry.free_spring()  (mode 'spring')
    speed         escape wheel speed rad/s (mode 'race')
modes  'run'     normal running. t=0: balance at its + extreme, everything locked. Escapement + balance repeat every 0.4 s.
       'race'    fork removed, train let go at t=0 fully wound (wind0 is ignored), runs down in DUR['race'] s
       'decay'   balance + hairspring alone, no pushes, starts at the running amplitude
       'spring'  the bare spring let go at t=0 (free_u 1 -> 0 in DUR['spring'] s)
       'wind'    arbor winds the spring from 0 to 1 in 4 s, train still
Slow motion: scale t. events(t0, t1) -> list of (time, kind, stone) with kind in
'fork_hit','unlock','impulse','drop','lock'  and stone 'entry'|'exit' ('lock' is the loudest part of a tick).
Loops: escape wheel moves exactly 1 tooth (24 deg) per 0.4 s so escapement + balance loop seamlessly; the train wheels do not
repeat in one cycle (fourth wheel turns 2.4 deg, half a tooth), so hide the cut or loop over 12 s for them.
"""
import os, functools
import numpy as np
import geometry as G
HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')
PERIOD = 0.4; TOOTH = 24*np.pi/180

@functools.lru_cache(None)
def _d(name):
    with np.load(os.path.join(HERE, name+'.npz')) as z: return {k: z[k] for k in z.files}
class _Dur(dict):
    def __missing__(self, k):
        d = _d(k); return float(d['t'][-1])
DUR = _Dur()

def _interp(t, d, k):                       # uniform grid
    x = t/d['dt']; i = int(x); f = x-i; a = d[k]; i = min(i, len(a)-2); return a[i]*(1-f)+a[i+1]*f
def _run(t):
    d = _d('run'); n = np.floor(t/PERIOD); u = t-n*PERIOD
    return _interp(u, d, 'psi')+n*TOOTH, _interp(u, d, 'phi'), _interp(u, d, 'beta')
def _wind(q, wind0, psi_ref):
    """arbor stays on its click; the drum's turning unwinds the spring"""
    a, b = G._ms_turn_range(); b0 = G.train_angles(psi_ref)['barrel']
    q['arbor'] = b0+2*np.pi*G.spring_turns(wind0)-G.MS_ANG0
    return float(np.clip(((q['arbor']-q['barrel'])/(2*np.pi)-a)/(b-a), 0, 1))
PSI_START = 60*np.pi/180

def state(t, mode='run', wind0=0.8, display=(10, 9.0)):
    R = G.ESC_ROT; free_u = 1.; speed = 0.
    psi, phi, beta = _run(t if mode == 'run' else 0.)
    if mode == 'race':
        d = _d('race'); x = float(np.interp(t, d['t'], d['ang'])); psi += x; wind0 = 1.
        speed = float(np.interp(t, d['t'], d['w']))
    elif mode == 'decay':
        d = _d('decay'); beta = float(np.interp(t, d['t'], d['amp'])*np.cos(d['w']*t))
    elif mode == 'spring':
        d = _d('spring'); free_u = float(np.interp(t, d['t'], d['u']))
    q = G.train_angles(R+psi, display)
    if mode == 'wind': wind0 = float(np.clip(t/4., 0, 1))
    w = _wind(q, wind0, R+_run(0.)[0])
    q.update({'fork': R+phi, 'balance': R+beta, '': 0.})
    return dict(angles=q, balance_beta=beta, wind=w, free_u=free_u, speed=speed)

def events(t0, t1):
    d = _d('run'); out = []
    for n in range(int(np.floor(t0/PERIOD))-1, int(np.ceil(t1/PERIOD))+1):
        for t, k, s in zip(d['ev_t'], d['ev_k'], d['ev_s']):
            if t0 <= n*PERIOD+t < t1: out.append((float(n*PERIOD+t), str(k), str(s)))
    return sorted(out)

def build():
    import dynamics as D
    Tw, kh = D.solve_steady(verbose=True)
    A, P, y = D.settle(Tw, kh, D.AMP_TARGET, 80.); print('steady amplitude', np.degrees(A[-3:]), 'period', P)
    o, _ = D.run(y, 1.0, Tw, kh, dt=1e-6, every=10)
    i = np.where((o[1:, 5] < 0) & (o[:-1, 5] >= 0))[0][0]              # + extreme
    n = int(round(PERIOD/1e-5)); s = o[i:i+n+1].copy()
    ramp = np.linspace(0, 1, n+1)
    gap = [s[-1, 1]-s[0, 1]-TOOTH, s[-1, 2]-s[0, 2], s[-1, 3]-s[0, 3]]; print('closure error (psi, phi, beta) rad', gap)
    for c, g in zip((1, 2, 3), gap): s[:, c] -= g*ramp
    k = np.floor((s[0, 1]-50*G.D2R)/TOOTH); s[:, 1] -= k*TOOTH
    F = s[:, 4].astype(int); t = np.arange(n+1)*1e-5; ev = []
    for half, (sgn, own, name) in enumerate([(1, 1, 'entry'), (-1, 2, 'exit')]):
        other = 3-own; h = (t >= half*.2) & (t < half*.2+.2); ph = sgn*s[:, 2]
        first = lambda m: t[np.where(m)[0][0]]
        t_hit = first(h & ((F & 32) > 0)); t_un = first(h & (t > t_hit) & (ph > -G.PHI_UNLOCK))
        cont = (F & (own | own*4)) > 0
        t_imp = first(h & (t > t_un+3e-4) & cont)
        t_lock = first(h & (t > t_imp) & ((F & (other | other*4)) > 0)); t_drop = t[np.where(h & (t < t_lock) & cont)[0][-1]]
        ev += [(t_hit, 'fork_hit', name), (t_un, 'unlock', name), (t_imp, 'impulse', name), (t_drop, 'drop', name),
               (t_lock, 'lock', 'exit' if name == 'entry' else 'entry')]
    e = o[i:i+n+1]; Ein = e[-1, 6]-e[0, 6]; Eb = e[-1, 7]-e[0, 7]
    amp = [s[:, 3].max(), -s[:, 3].min()]
    np.savez_compressed(HERE+'/run.npz', dt=2e-5, psi=s[::2, 1], phi=s[::2, 2].astype('f4'), beta=s[::2, 3],
        flags=F[::2].astype('u1'), ev_t=[x[0] for x in ev], ev_k=[x[1] for x in ev], ev_s=[x[2] for x in ev],
        Tw=Tw, kh=kh, period=P, amp=amp, Ein=Ein, Ebal=Eb, closure=np.abs(gap))
    print('amp', np.degrees(amp), 'energy in', Ein, 'to balance', Eb); print(ev)
    T, a, w = D.race(Tw); np.savez_compressed(HERE+'/race.npz', t=T, ang=a, w=w)
    T, a, w = D.free_decay(amp=amp[0], kh=kh); np.savez_compressed(HERE+'/decay.npz', t=T, amp=a, w=w)
    T, u, U = D.bare_spring(); np.savez_compressed(HERE+'/spring.npz', t=T[::4].tolist()+[T[-1]], u=u[::4].tolist()+[u[-1]])
if __name__ == '__main__': build()
