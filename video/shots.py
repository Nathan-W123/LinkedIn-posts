"""What every video moment looks like: pose(v) -> dict(cam, vis, ang, off, accent, dim, glow, light, main, hair, free, mblur).

v = video seconds. All mechanism motion comes from src/motion.py; a shot only maps video time to motion time.
Camera: at, az, el, roll (deg), w = mm across the frame at the target. The target sits at x 540 + dx, y 757 + dy of 1080 x 1920 (dx, dy = lens shift).
"""
import os, sys, json, math, functools
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'src'))
import geometry as G, motion as M
BEATS = json.load(open(os.path.join(HERE, '..', 'audio', 'beats.json')))
FPS, N, END = 30, BEATS['frames'], BEATS['duration']
LEAD = [0, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.2, 0.4, 0.5, 0.2]      # each picture starts this long before its line
CUTS = [0]+[round(b['start']-l, 2) for b, l in zip(BEATS['beats'][1:], LEAD[1:])]+[END]
LATE = 1.2                       # shots 16 to 21 are written in the first edit's time; the new edit is this much later
END0 = END-LATE
P = {k: np.array(v) for k, v in G.PIVOTS.items()}; ROT = np.degrees(G.ESC_ROT); ew = G.esc_world

# ---------------------------------------------------------------- small tools
def cl(x, a=0., b=1.): return min(max(x, a), b)
def ss(v, a, b): x = cl((v-a)/(b-a)); return x*x*(3-2*x)
def s5(v, a, b): x = cl((v-a)/(b-a)); return x**3*(x*(6*x-15)+10)
def mixc(a, b, f): return {k: (tuple(np.array(a[k])*(1-f)+np.array(b[k])*f) if k == 'at' else a[k]*(1-f)+b[k]*f) for k in a}
def cam(at, az, el, w, roll=0., lens=85., blur=0., focus=0., dx=0., dy=0.): return dict(dx=dx, dy=dy, at=tuple(float(x) for x in at), az=az, el=el, w=w, roll=roll, lens=lens, blur=blur, focus=focus)
def move(c0, c1, v, a, b, hold=.35):
    """eased move that is never quite still: part linear, part smooth"""
    x = (v-a)/(b-a); return mixc(c0, c1, hold*x+(1-hold)*ss(x, 0, 1))
def pchip(xs, ys):
    from scipy.interpolate import PchipInterpolator
    f = PchipInterpolator(xs, ys, extrapolate=True); return lambda v: float(f(v))
def arrive(v, land, before=9., settle=.8):
    """1 while it comes in and lands, then settles to the real material"""
    return 1-ss(v, land+.05, land+.05+settle)
def drop(v, a, b, h):
    """height above the seat: falls in from a to b, touching down gently but firmly"""
    x = cl((v-a)/(b-a)); return h*(1-x)**2*(1+1.2*x)
def pv(k, z=0.): return (P[k][0], P[k][1], z)
def project(c, pts):
    """world points -> pixels of a 1080 x 1920 frame (same camera as scene.set_cam)"""
    a, e, q = np.radians([c['az'], c['el'], c['roll']]); D = np.array([np.cos(e)*np.cos(a), np.cos(e)*np.sin(a), np.sin(e)]); up = np.array([-np.sin(e)*np.cos(a), -np.sin(e)*np.sin(a), np.cos(e)])
    up = up*np.cos(q)+np.cross(D, up)*np.sin(q); x = np.cross(up, D); R = np.atleast_2d(pts)-np.array(c['at'])-D*c['lens']*c['w']/20.25; z = -(R @ D); k = c['lens']/z/20.25*1080
    return np.stack([540+c['dx']+(R @ x)*k, 757+c['dy']-(R @ up)*k], -1), x, up
def fit(pts, az, el, rect, roll=0., lens=85., blur=0.):
    """camera that puts all points inside rect = (x0, y0, x1, y1) px, as large as possible, centred"""
    pts = np.asarray(pts, float); c = cam(pts.mean(0), az, el, 20., roll, lens, blur)
    for _ in range(40):
        q, x, up = project(c, pts); lo, hi = q.min(0), q.max(0); m = (lo+hi)/2; k = c['w']/1080
        c['at'] = tuple(np.array(c['at'])+x*(m[0]-(rect[0]+rect[2])/2)*k-up*(m[1]-(rect[1]+rect[3])/2)*k); c['w'] *= max((hi[0]-lo[0])/(rect[2]-rect[0]), (hi[1]-lo[1])/(rect[3]-rect[1]))
    return c
def ringpts(k, R, z, n=24, off=(0, 0)): a = np.arange(n)*2*np.pi/n; return np.stack([P[k][0]+off[0]+R*np.cos(a), P[k][1]+off[1]+R*np.sin(a), np.full(n, z)], -1)
def forkpts(phi): f = G.parts()['fork']; q = G.rot(f['outline'], phi)+P['fork']; return np.c_[q, np.full(len(q), 3.3)]

TRAIN = ['barrel', 'center', 'third', 'fourth', 'escape']; ESC = ['fork', 'banking']; BAL = ['balance', 'pin']
BASE = ['plate', 'stage']; JW = ['tips', 'jewel_balance', 'jewels', 'bridges', 'bridge_balance']
HANDS = ['hour_hand', 'minute_hand', 'seconds_hand']; FULL = BASE+TRAIN+ESC+BAL+JW+['posts', 'motionwork', 'dial', 'case']+HANDS

# seconds hand: pressed on its post so that it stands exactly on a mark after the five ticks of shot 19
T19 = 55.9-52.493
SEC0 = M.state(T19)['angles']['seconds_hand']; SEC_FIX = -SEC0+round((SEC0+np.radians(6*52))/(np.pi/30))*(np.pi/30)-np.radians(6*52)+np.radians(6*44)

def take(st, p):
    a = dict(st['angles']); a['seconds_hand'] += SEC_FIX; p['ang'] = a; p['main'] = (st['wind'], a['arbor']); p['hair'] = st['balance_beta']
def new(vis): return dict(vis=set(vis), off={}, accent={}, dim={}, glow={}, light={}, ang={}, mblur=False)

# ---------------------------------------------------------------- balance swinging with a chosen amplitude; the escapement
# follows through the real contact table as a function of the balance angle, and stops when the swing is too small
@functools.lru_cache(None)
def _branch():
    t = np.linspace(0, .2, 4001); q = [M._run(x) for x in t]; return t, np.array([x[2] for x in q])
AMIN = math.radians(40)
class Swing:
    """amp(v), phase(v) callables; beta = amp cos(phase). kick: stays locked below AMIN if False"""
    def __init__(s, amp, phase, a, b, stop_at=None):
        s.V = np.linspace(a, b, int((b-a)*600)+1); A = np.array([amp(v) for v in s.V]); ph = np.array([phase(v) for v in s.V]); s.B = A*np.cos(ph)
        half = np.floor(ph/np.pi).astype(int); amid = np.array([amp(v) for v in s.V]); H = half.copy()
        last = None                                          # freeze the branch once the swing is too small to unlock
        for i in range(len(H)):
            if last is None and amid[i] < AMIN and abs(s.B[i]) < amid[i]: last = H[i]
            if last is not None and amid[i] < AMIN: H[i] = last
            elif amid[i] >= AMIN and last is not None: last = None if abs(s.B[i]) > AMIN else last; H[i] = H[i] if last is None else last
        s.H = H
    def __call__(s, v, wind0=.8, t0=0.):
        i = int(np.clip(np.searchsorted(s.V, v), 0, len(s.V)-1)); b, h = float(np.interp(v, s.V, s.B)), int(s.H[i])
        t, tab = _branch(); down = h % 2 == 0; bb = b if down else -b          # down pass: + to -
        x = float(np.interp(-bb, -tab, t)); tt = h*.2+x
        st = M.state(tt, wind0=wind0); st['balance_beta'] = b; st['angles']['balance'] = G.ESC_ROT+b
        return st
def decay_amp(x):
    d = M._d('decay'); return float(np.interp(x, d['t'], d['amp']))
AMP = decay_amp(0.)

# ---------------------------------------------------------------- shots
C1 = cam((-7., -4.3, 4.), -38, 49, 17.5, 0, 50, .02, dx=50, dy=105); C1V = dict(az=1.6, w=-.75, el=.3)      # per second
def cam1(v): c = dict(C1); [c.__setitem__(k, c[k]+x*v) for k, x in C1V.items()]; return c
def whole(v):
    """the whole watch, clear of headline and captions; v counts from the loop point, so the last frame runs into the first"""
    return cam((.6, -.6, 3.), -90+.8*v, 66, 50.-.6*v, 0, 85, 0., dy=165)
def shot1(v):
    p = new(FULL); take(M.state(v+10.607), p); f = s5(v, .04, 1.17); p['cam'] = mixc(whole(v), cam1(v), f); p['mblur'] = True; p['light'] = dict(inner=1.4+1.2*f, back=.6); return p

def shot2(v):
    p = new(['stage', 'freespring']); u = .04+.92*(.12*cl((v-2.05)/2.6)+.88*ss(v, 2.1, 4.3)); n = turns(u)
    p['free'] = (u, 2*np.pi*(n-turns(.96))); p['ang'] = dict(free=p['free'][1])
    a = 1-ss(v, 4.3, 4.6); p['accent'] = dict(freespring=a)
    p['cam'] = move(cam((0, 0, 1.0), -112, 34, 32., 0, 70, .0), cam((0, 0, 1.0), -80, 33, 13.0, 0, 70, .0), v, 2.05, 4.71); p['light'] = dict(top=.6, key=1.2); return p
def turns(u):
    r1 = G.R_ARBOR+G.MS_T/2; Nw = (-2*r1+np.sqrt(4*r1*r1+4*G.MS_T*1.05*G.MS_LEN/np.pi))/(2*G.MS_T*1.05); return 6.0+(Nw-6.0)*u
BURST = 5.45
def shot3(v):
    p = new(['stage', 'freespring']); D = M.DUR['spring']
    x = 0. if v < BURST-.03 else D*(1-(1-cl((v-BURST+.03)/.62))**1.6); u = min(.96, M.state(x, 'spring')['free_u'])
    if v < BURST-.03: u -= .012*(1+math.sin(v*9))*ss(v, 4.8, 5.35)            # it strains just before it goes
    p['free'] = (u, 0.); p['ang'] = dict(free=0.); w = ss(v, BURST-.05, BURST+.45)
    c = move(cam((0, 0, 1), -90, 80, 15.5, 0, 70, 0), cam((0, 0, 1), -90, 80, 13, 14, 70, 0), v, 4.71, BURST)
    p['cam'] = mixc(c, cam((0, 0, 1), -90, 74-3*(v-7), 32-3.*(v-6.2), 14+8*(v-7), 70, 0), w); p['light'] = dict(top=1.5+.8*w, world=1.+1.4*w, key=1.+w); return p

LAND = dict(center=8.14, third=8.55, fourth=8.96, escape=9.37)
def race_t(v): return .0 if v < 9.40 else .16*(v-9.40)**2                    # the train starts to be dragged round
def shot4(v):
    p = new(BASE+TRAIN); take(M.state(race_t(v), 'race'), p)
    for g, t in LAND.items():
        h = drop(v, t-.46, t, 28.); p['off'][g] = (0, 0, h); p['accent'][g] = arrive(v, t, settle=.7)
        if v < t-.46: p['vis'].discard(g)
    p['accent']['barrel'] = 0.; p['mblur'] = True
    p['cam'] = move(cam((2.6, 6.6, 1), -62, 50, 18), cam((.9, 1.6, 1.5), -104, 54, 21.), v, 7.49, 9.9, .25); return p

_TE = M.DUR['race']; _R0 = pchip([9.80, 10.3, 11.3, 12.2, 12.5], [.03, 1.2, 16., _TE-1., _TE+1.6])
def RACE(v):
    """28 s of running down in 3 s of video; the last model second is stretched so that every wheel is seen to slow and stop"""
    return _R0(v) if v < 12.2 else _TE-max(0., (12.62-v)/.42)**4
def shot5(v):
    p = new(BASE+TRAIN); D = M.DUR['race']; take(M.state(min(D, RACE(v)), 'race'), p)
    if v > 12.62:                                                  # wound up again for the next try: only the arbor turns
        w0, arb = p['main']; w = w0+(.95-w0)*ss(v, 12.62, 13.20); arb += 2*np.pi*(G.spring_turns(w)-G.spring_turns(w0)); p['main'] = (w, arb); p['ang']['arbor'] = arb
    # A wheel that turns more than one spoke pitch (72 deg, also a whole number of teeth) during the shutter is an even disc to a camera.
    # Two shutter keys cannot hold several turns, so the scene limits the smear to exactly that pitch (Scene.apply).
    p['mblur'] = True; p['cam'] = move(cam((-1.6, -4.2, 2.2), -128, 22, 13.0, 0, 45, .012), cam((-.6, -2.6, 2.2), -112, 29, 14.6, 0, 45, .012), v, 9.8, 13.16); return p

CATCH, FLAND = 16.234, 16.094
_st6 = M.state(0., wind0=.95); PSI6 = _st6['angles']['escape']
def lead6(v):
    """angle still to go before the catch: runs in fast, then slowly enough to see the tooth meet the stone"""
    x = max(0., CATCH-v); return np.radians(40)*x+np.radians(260)*max(0, x-.29)**1.6
def escape_only(back, wind0=.95):
    """train pose with the escape wheel `back` rad before the locked pose, all wheels in mesh"""
    q = G.train_angles(PSI6-back); st = M.state(0., wind0=wind0); a = dict(st['angles']); a.update(q); a['arbor'] = st['angles']['arbor']; return dict(st, angles=a)
PHI0 = M.state(0.)['angles']['fork']; _P6 = np.r_[forkpts(PHI0), ringpts('escape', 2.55, 3.3)]
C6A = fit(np.r_[_P6, forkpts(PHI0)+[0, 0, 6.]], -122, 56, (60, 330, 1000, 1200), -20, 85, .012); C6B = fit(_P6, -110, 66, (60, 330, 1010, 1230), -20, 85, .012)
def shot6(v):
    p = new(BASE+TRAIN+ESC); take(escape_only(lead6(v)), p); f = p['ang']['fork']
    x = cl((v-13.0)/(FLAND-13.0)); h = 12.*(1-x)**1.15; p['off']['fork'] = (0, 0, h); p['accent']['fork'] = arrive(v, 16.42, settle=.7); p['accent']['banking'] = 0
    p['dim'] = {'*': .25*(1-ss(v, 16.1, 16.7)), 'escape': 0., 'fork': 0}
    p['cam'] = move(C6A, C6B, v, 13.16, 16.71, .2); p['mblur'] = v < CATCH; return p

_P7 = np.r_[ringpts('barrel', 7.75, 1.2), ringpts('third', 4.25, 2.3), ringpts('escape', 2.5, 3.3), forkpts(PHI0), ringpts('fourth', 3.6, 2.8)]
C7A = fit(_P7, -70, 50, (45, 300, 1035, 1250)); C7B = fit(_P7, -92, 58, (45, 300, 1035, 1250))
def shot7(v):
    p = new(BASE+TRAIN+ESC); take(M.state(0., wind0=1.), p); x = (v-16.71)/(18.98-16.71)
    p['cam'] = move(C7A, C7B, v, 16.71, 18.98, .6); p['light'] = dict(az=-140+95*x, top=.75); p['dim'] = {'*': .15+.2*x}; return p

SLOT_W = ew(G.rot(np.array([0., 4.45]), -G.PHI_BANK)+np.array([0, G.D_EF]))
_BA = math.degrees(math.atan2(*(P['balance']-P['fork'])[::-1]))                 # direction from the fork out to the balance
def shot8(v):
    p = new(BASE+TRAIN+ESC+['ghost']); take(M.state(0., wind0=1.), p)
    beat = max(0., math.sin((v-19.62)/.4*np.pi)) if v > 19.62 else 0.; on = ss(v, 19.3, 19.8)
    p['glow']['ghost'] = on*(.35+.65*beat**2); p['dim'] = {'*': .30*on, 'fork': 0., 'banking': 0., 'escape': .1}; p['light'] = dict(world=1.2)
    p['cam'] = move(cam((-7.4, -4.0, 2.6), _BA+20, 30, 15.5, 0, 50, .012), cam((-8.8, -4.2, 2.6), _BA-4, 24, 12.0, 0, 50, .012), v, 18.98, 21.55, .3); return p

def pend(t, amp, w0):
    from scipy.special import ellipj, ellipk
    k = math.sin(amp/2); sn = ellipj(ellipk(k*k)-w0*t, k*k)[0]; return 2*math.asin(k*sn)
def _p9():
    from scene_const import SW
    q = []
    for x, a in SW.values(): q += [(x+s*(7.35*math.sin(a)+.7), 0, 7.9-7.35*math.cos(a)) for s in (-1, 1)]+[(x+s*1.6, y, -1.65) for s in (-1, 1) for y in (-1.4, 1.4)]+[(x, 0, 8.2)]
    return np.array(q)
C9A = fit(_p9(), -98, 10, (60, 300, 930, 1240), 0, 70); C9B = fit(_p9(), -84, 14, (60, 300, 930, 1240), 0, 70)
def shot9(v):
    p = new(['stage', 'swings']); w0 = 2*np.pi/1.72; t = max(0., v-21.70)
    from scene_const import SW
    p['ang'] = {'swing_'+k: -pend(t, a, w0) for k, (x, a) in SW.items()}
    p['cam'] = move(C9A, C9B, v, 21.55, 25.9, .5); p['light'] = dict(top=1.1, world=1.5, key=1.5, fill=3.2, back=.8, warm=1.); return p

UB = (P['balance']-P['fork'])/np.linalg.norm(P['balance']-P['fork'])          # from the fork out to the balance
BIN = 27.75
def shot10(v):
    p = new(BASE+TRAIN+ESC+BAL); t = 0. if v < 28.0 else .22*((v-28.0)-.35*(1-math.exp(-(v-28.0)/.35))); take(M.state(t, wind0=.9), p)
    side = 6.6*(1-s5(v, 26.85, BIN)); lift = 5.5*(1-ss(v, 25.5, 27.0))**1.2 if v < 27.0 else 0.
    o = (UB[0]*side, UB[1]*side, lift); p['off'] = dict(balance=o, pin=o); a = arrive(v, 28.85, settle=.6); p['accent'] = dict(balance=a, pin=0.)
    p['dim'] = {'*': .3*a, 'balance': 0., 'pin': 0.}; p['mblur'] = v > 28
    c = move(cam((-10.3, -3.5, 2.6), -122, 33, 15.6, 0, 70, .010), cam((-9.9, -3.6, 2.3), -100, 43, 12.6, 0, 70, .012), v, 25.9, 29.53, .3)
    c['at'] = tuple(np.array(c['at'])+np.array([o[0], o[1], o[2]*.85])*.86); p['cam'] = c; return p

# one step, 200 times slower than real, spread over the line: pin meets fork on "flicks", push on "step once", lock on "Tick"
HIT11, SLOW11 = 30.42, 200
_T11 = pchip([29.40, 29.53, 30.0, HIT11, HIT11+.2], [.052, .0585, .0800, .0942, .0942+.2/SLOW11])
def T11(v): return _T11(v) if v < HIT11 else .0942+(v-HIT11)/SLOW11+max(0., v-33.0)**2/12
_P11 = np.r_[forkpts(PHI0), forkpts(PHI0+2*G.PHI_BANK), ringpts('escape', 2.52, 3.3)]
_P11 = np.r_[forkpts(PHI0), forkpts(PHI0+2*G.PHI_BANK), [[*ew(np.array([x, 1.15])), 3.3] for x in (-1.6, 0., 1.6)]]
C11A = fit(_P11, -90, 88, (100, 330, 940, 1240), ROT-6, 85, .008); C11B = fit(_P11, -90, 88, (60, 290, 980, 1262), ROT-13, 85, .008)
def shot11(v):
    p = new(BASE+TRAIN+ESC+BAL); t = T11(v); take(M.state(t, wind0=.9), p)
    p['cam'] = move(C11A, C11B, v, 29.53, 33.4, .5); p['glow'] = dict(escape=.9*ss(v, 31.2, 31.5)*(1-ss(v, 33.0, 33.3))); p['dim'] = dict(balance=.0, barrel=.6, center=.6, third=.6, fourth=.55, plate=.3); return p

# Balance and hairspring alone, no pushes. Same model as dynamics.free_decay; dry friction scales with the coefficient of the bearing:
# steel on ruby 0.12 (the value in the model) or on brass 0.35. Both shots squeeze time by the same factor.
MU = dict(ruby=.12, brass=.35)
@functools.lru_cache(None)
def _fit_decay():
    """viscous rate g and dry term d of dA/dt = -g A - d, read back from data/decay.npz"""
    q = M._d('decay'); t, a = q['t'], q['amp']; i = [0, len(t)//5, 2*len(t)//5]; h = float(t[i[1]]-t[0]); k = (a[i[2]]-a[i[1]])/(a[i[1]]-a[0]); g = -math.log(k)/h
    return g, float((a[0]*k-a[i[1]])/(1-k)*g)
def free_amp(t, mu):
    g, d = _fit_decay(); q = d*mu/MU['ruby']/g; return max(0., (AMP+q)*math.exp(-g*t)-q)
def stop_time(mu): g, d = _fit_decay(); q = d*mu/MU['ruby']/g; return math.log(1+AMP/q)/g
STOP12 = 36.20; F12 = 1.35                                    # full stop with the metal hole; shown swings a second (real 2.5)
SQUEEZE = stop_time(MU['brass'])/(STOP12-33.40)               # model seconds in one video second
def alone(v, v0, mu):
    b = lambda x: free_amp(max(0., x-v0)*SQUEEZE, mu)*math.cos(2*np.pi*F12*max(0., x-v0)+PH0); return b(v), [b(x) for x in np.linspace(max(v0, v-.16), v, 24)]
REV, LAND15 = 43.74, None
PH0 = 0.
def face(v, v0, bearing):
    """shots 12 and 14: the same picture, only the bearing differs"""
    p = new(BASE+['balance', 'pin', 'tips', 'bridge_balance', 'trail', bearing]); be, hist = alone(v, v0, MU['brass' if bearing == 'bush_balance' else 'ruby'])
    q = M.state(0.); q['angles']['balance'] = G.ESC_ROT+be; q['balance_beta'] = be; take(q, p); p['mblur'] = True; trail(p, hist)
    x = (v-v0)/3.35; p['cam'] = move(C12A, C12B, v, v0, v0+3.35, 1.); p['light'] = dict(top=1.15, world=1.15); return p
def trail(p, hist):
    from scene_const import MARK
    h = np.array(hist); now = h[-1]; far = h[np.argmax(np.abs(h-now))]; far = now+np.clip(far-now, -np.radians(300), np.radians(300)); o = G.ESC_ROT+MARK; p['trail'] = (far+o, now+o)
_P12 = ringpts('balance', 5.5, 2.)
C12A = fit(_P12, -96, 74, (75, 300, 1005, 1240), 0, 85); C12B = fit(_P12, -86, 78, (60, 290, 1020, 1250), 0, 85)
def shot12(v):
    p = face(v, 33.40, 'bush_balance'); h = drop(v, 33.30, 33.95, 26.); p['off']['bridge_balance'] = p['off']['bush_balance'] = (0, 0, h); p['dim'] = {'*': .30*ss(v, 35.9, 36.6)}; return p

JL = 39.15
def shot13(v):
    p = new(BASE+['balance', 'pin', 'tips', 'bridge_balance', 'jewel_balance', 'bush_balance']); q = M.state(0.); be = AMP*.75*math.cos(2*np.pi*.5*(v-37.0)); q['angles']['balance'] = G.ESC_ROT+be; q['balance_beta'] = be; take(q, p); p['mblur'] = True
    h = 5.*(1-s5(v, 37.7, JL)); p['off']['jewel_balance'] = (0, 0, h); up = 6.*ss(v, 37.15, 38.0)**2; p['off']['bush_balance'] = (-1.2*up, .5*up, up)          # the metal ring leaves, the ruby takes its place
    if up > 5.9: p['vis'].discard('bush_balance')
    if v < 37.75: p['vis'].discard('jewel_balance')
    p['accent']['jewel_balance'] = arrive(v, 40.12, settle=.42); p['dim'] = dict(bridge_balance=.12*(1-ss(v, JL, 40)), balance=.2)
    p['cam'] = move(cam(pv('balance', 4.35), -112, 42, 4.9, 0, 85, .08), cam(pv('balance', 4.10), -74, 50, 2.75, 0, 85, .08), v, 37.09, 40.70, .3); p['light'] = dict(top=1.1); return p

V14 = 40.70
# the swing of shot 14 is timed so that the balance passes the middle, downwards, exactly at the revival
PH14 = (np.pi/2-2*np.pi*F12*(REV-V14)) % (2*np.pi)
A15 = free_amp((REV-V14)*SQUEEZE, MU['ruby'])
F15 = lambda v: .55+1.0*ss(v, 44.05, 45.3)                    # the first kick is shown slowly, then the swings speed up again
_V = np.linspace(REV-.2, 46.6, 1400); _PH = np.pi/2+np.concatenate([[0], np.cumsum([F15(x)*2*np.pi*(_V[1]-_V[0]) for x in _V[1:]])]); _PH -= np.interp(REV, _V, _PH)-np.pi/2
def phase15(v): return 2*np.pi*F12*(v-V14)+PH14 if v < 43.71 else float(np.interp(v, _V, _PH))+(2*np.pi*F12*(REV-V14)+PH14-np.pi/2)
def _amp15(v):
    if v < REV: return free_amp(max(0., v-V14)*SQUEEZE, MU['ruby'])
    return A15+(AMP-A15)*(1-math.exp(-(v-REV)/.95))/(1-math.exp(-(46.3-REV)/.95)) if v < 46.3 else AMP
SW15 = Swing(_amp15, phase15, 40.6, 46.5)
FORK_IN = REV-1/(4*F12)+.01                                   # the fork lands while the pin is out of its way, at the end of a swing
def shot14(v):
    p = face(v, V14, 'jewel_balance'); q = SW15(v); hist = [_amp15(x)*math.cos(phase15(x)) for x in np.linspace(max(V14, v-.16), v, 24)]; take(q, p); trail(p, hist)
    if v > FORK_IN-.70+.17:                                     # help is coming: fork and last gear drop in, orange
        p['vis'] |= {'fork', 'escape', 'banking'}; x = cl((v-FORK_IN+.70)/.70); h = 30.*(1-x)**1.35
        back = -.22*cl((h-.31)/.16); p['off']['fork'] = (UB[0]*back, UB[1]*back, h)          # passes the bridge a hair further out, then under it
        x = cl((v-FORK_IN+.75)/.55); p['off']['escape'] = p['off']['banking'] = (0, 0, 30.*(1-x)**1.35)
        p['accent'].update(fork=1., escape=1.)
    return p
def shot15(v):
    """carries straight on from shot 14: same arcs, camera eases round to the fork side while the swing grows"""
    p = new(BASE+TRAIN+ESC+BAL+['tips', 'bridge_balance', 'jewel_balance', 'trail']); take(SW15(v), p); p['mblur'] = True
    trail(p, [_amp15(x)*math.cos(phase15(x)) for x in np.linspace(max(V14, v-(.16 if v < REV else .16+.14*ss(v, REV, 44.2)*(1-ss(v, 44.6, 45.4)))), v, 24)])
    a = 1-ss(v, 44.7, 45.7); p['accent'].update(fork=a, escape=a)
    x = ss(v, 43.9, 45.9); p['light'] = dict(top=1.15-.15*x, world=1.15-.15*x)
    c0 = move(C12A, C12B, v, V14, V14+3.35, 1.); m = P['balance']*.74+P['fork']*.26; c1 = cam((*m, 2.6), -72, 60, 14.2, 0, 85)
    p['cam'] = mixc(c0, c1, ss(v, 43.71, 46.5)); return p

T16 = pchip([45.21, 45.45, 46.0, 46.9, 47.5, 48.0, 48.57], [.0983, .0989, .0998, .1022, .1041, .1062, .1105])
def shot16(v):
    p = new(['stage', 'plate', 'escape', 'fork', 'banking', 'balance', 'pin', 'fourth']); t = T16(v); st = M.state(t); take(st, p)
    phi = p['ang']['fork']; stone = P['fork']+G.rot(G.STONE_IN[:2].mean(0), phi); pin = P['balance']+G.rot(np.array([0, -G.R_PIN]), p['ang']['balance'])
    a = cam((*(stone*.93+P['escape']*.07), 3.38), ROT-90-28, 50, 2.9, 0, 85, .05); b = cam((*(pin*.8+SLOT_W*.2), 3.4), ROT-90-6, 56, 3.3, 0, 85, .04)
    a = dict(a, w=2.05-.12*(v-45.21), az=a['az']+4*(v-45.21)); b = dict(b, az=b['az']+4*(v-47))
    f = ss(v, 45.85, 47.95); c = mixc(a, b, f); c['w'] += 1.5*math.sin(np.pi*f); p['cam'] = c
    p['light'] = dict(scale=.6, top=.8, key=1.1); p['dim'] = dict(plate=.5, fourth=.6, balance=.15); return p

T17 = pchip([48.57, 51.6, 52.493, 53.2, 54.3], [-.56, -.20, 0., .707, 1.807])
JOIN = 51.893
def t17(v): return v-52.493 if v >= JOIN else JOIN-52.493-_int17(JOIN-v)
def _int17(x): r0 = .13; k = .30; return r0*x+(1-r0)*k*(1-math.exp(-x/k))              # rate .13 far back, 1 at the join
DIAL = 53.99
ORDER = ['balance', 'pin', 'fork', 'escape', 'fourth', 'third', 'center', 'barrel']
def bump(x, w): return math.exp(-(x/w)**2)
def glow17(v):
    g = {}
    if v < 50.85:
        x = np.interp(v, [48.75, 50.45], [0, 7])
        if v < 48.6: x = -3
        for i, k in enumerate(ORDER): g[k] = bump(x-i, .85) if x > i else bump(x-i, .6)
        for k in g: g[k] *= ss(v, 48.55, 48.8)
        if v > 50.45: g['barrel'] = 1.
    elif v < 52.45:
        x = np.interp(v, [50.95, 52.35], [7, 0])
        for i, k in enumerate(ORDER): g[k] = bump(x-i, .85) if x < i else bump(x-i, .6)
    else:
        x = ((v-52.35)/.8) % 1.*4; loop = ['balance', 'fork', 'escape', 'fork']; e = ss(v, 54.25, 54.0) if False else 1.
        for i, k in enumerate(loop):
            d = min(abs(x-i), 4-abs(x-i)); g[k] = max(g.get(k, 0), bump(d, .75)*e)
        g['pin'] = max(g['balance'], g['fork'])*.8
    return g
def shot17(v):
    p = new([g for g in BASE+TRAIN+ESC+BAL+JW if g not in ('bridges', 'jewels')]); take(M.state(t17(v)), p); p['mblur'] = True; p['glow'] = glow17(v); p['dim'] = {'*': .62, 'balance': .5, 'pin': 0., 'jewel_balance': .3}
    a = cam((-2.5, 2.2, 2.), -84, 60, 26.5); b = cam((-2.5, 2.2, 2.), -100, 56, 26.5); c = cam((-2.6, 1.6, 2.), -126, 50, 28.)
    p['cam'] = move(a, b, v, 48.57, 50.77, 1.) if v < 50.77 else mixc(b, c, (v-50.77)*.12+(1-.12*3.43)*ss(v, 50.77, 54.2)); return p
def shot18(v):
    p = shot17(v)
    if v > 52.4:
        W = ('dial', 'case', 'hour_hand', 'minute_hand'); p['vis'] |= set(W); lat = 62.*(1-s5(v, 52.4, 53.7)); H = drop(v, 53.52, DIAL, 13.); u = np.radians(54.)          # slides in high above the works, then drops
        p['off'].update({k: (lat*math.cos(u), lat*math.sin(u), H) for k in W})
        if H < 4.5: p['vis'] |= {'posts', 'motionwork', 'bridges', 'jewels'}                     # the rest of the frame parts, under cover of the dial
        q = 1-ss(v, 53.0, 53.4); p['glow'] = {k: g*q for k, g in p['glow'].items()}; x = ss(v, 53.4, 53.95); p['light'] = dict(inner=x, back=1-.4*x)
        p['dim'] = {k: d*(1-x) for k, d in p['dim'].items()}
    return p

HAND = 54.95                                                   # the seconds hand is pressed on, exactly on a mark
def shot19(v):
    p = new(FULL); take(M.state(v-52.493), p); p['mblur'] = True; c = P['fourth']; p['light'] = dict(inner=.8)
    if v < 55.85: p['ang']['seconds_hand'] = M.state(55.85-52.493)['angles']['seconds_hand']+SEC_FIX       # not on its post yet, or waiting for the first tick
    p['off']['seconds_hand'] = (0, 0, drop(v, 54.25, HAND, 4.)); p['accent'] = dict(seconds_hand=1.)
    p['cam'] = move(cam((c[0]-.3, c[1]+.4, 5.5), -108, 50, 9.0, 0, 85, .0), cam((c[0], c[1]+.55, 5.5), -98, 56, 6.8, 0, 85, .03), v, 54.35, 55.3, 0.) if v < 55.3 else cam((c[0], c[1]+.55, 5.5), -98+.5*(v-55.3)**2, 56, 6.8-.05*(v-55.3)**2, 0, 85, .03)
    return p
def shot20(v):
    p = new(FULL); take(M.state(v-52.493), p); p['mblur'] = True; p["light"] = dict(inner=1., back=.6); c = P['fourth']
    a = cam((c[0], c[1]+.4, 5.5), -98, 52, 8.5, 0, 85, .04); b = cam((.6, -.6, 3.), -90, 66, 45.5, 0, 85, 0.)
    x = (v-57.05)/(60.53-57.05); c = mixc(a, b, .06*x+.94*s5(v, 56.95, 59.9)); c['w'] = math.exp(math.log(a['w'])*(1-(f := s5(v, 56.95, 59.9)))+math.log(b['w'])*f)-.35*(v-60); p['cam'] = c; return p
def shot21(v):
    p = new(FULL); take(M.state(v-52.493), p); p['mblur'] = True; f = s5(v, 60.3, 62.3); p['light'] = dict(inner=1+.4*f, back=.6)
    a = cam((.6, -.6, 3.), -90, 66, 45.5, 0, 85, 0.); a['w'] -= .35*(v-60); p['cam'] = mixc(a, whole(v-END0), f); return p

SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8, shot9, shot10, shot11, shot12, shot13, shot14, shot15, shot16, shot17, shot18, shot19, shot20, shot21]
def which(v): return int(np.clip(np.searchsorted(CUTS, v+1e-6, side='right')-1, 0, 20))
def pose(v, shot=None):
    k = which(v) if shot is None else shot; p = SHOTS[k](v-LATE if k >= 15 else v); p['v'] = v
    if 'plate' in p['vis'] and 'jewels' not in p['vis']: p['vis'].add('bushes')          # plain bearings until the rubies come
    return p
