"""What every video moment looks like: pose(v) -> dict(cam, vis, ang, off, accent, dim, glow, light, main, hair, free, mblur).

v = video seconds. All mechanism motion comes from src/motion.py; a shot only maps video time to motion time.
Camera: at, az, el, roll (deg), w = mm across the frame at the target. The target sits at y 757 of 1920.
"""
import os, sys, json, math, functools
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'src'))
import geometry as G, motion as M
BEATS = json.load(open(os.path.join(HERE, '..', 'audio', 'beats.json')))
FPS, N, END = 30, BEATS['frames'], BEATS['duration']
CUTS = [0, 2.05, 4.71, 7.49, 9.80, 13.16, 16.71, 18.98, 21.55, 25.90, 29.53, 33.40, 37.09, 40.70, 42.51, 45.21, 48.57, 50.77, 54.20, 57.45, 60.53, END]
P = {k: np.array(v) for k, v in G.PIVOTS.items()}; ROT = np.degrees(G.ESC_ROT); ew = G.esc_world

# ---------------------------------------------------------------- small tools
def cl(x, a=0., b=1.): return min(max(x, a), b)
def ss(v, a, b): x = cl((v-a)/(b-a)); return x*x*(3-2*x)
def s5(v, a, b): x = cl((v-a)/(b-a)); return x**3*(x*(6*x-15)+10)
def mixc(a, b, f): return {k: (tuple(np.array(a[k])*(1-f)+np.array(b[k])*f) if k == 'at' else a[k]*(1-f)+b[k]*f) for k in a}
def cam(at, az, el, w, roll=0., lens=85., blur=0., focus=0.): return dict(at=tuple(float(x) for x in at), az=az, el=el, w=w, roll=roll, lens=lens, blur=blur, focus=focus)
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

TRAIN = ['barrel', 'center', 'third', 'fourth', 'escape']; ESC = ['fork', 'banking']; BAL = ['balance', 'pin']
BASE = ['plate', 'stage']; JW = ['tips', 'jewel_balance', 'jewels', 'bridges', 'bridge_balance']
HANDS = ['hour_hand', 'minute_hand', 'seconds_hand']; FULL = BASE+TRAIN+ESC+BAL+JW+['posts', 'motionwork', 'dial', 'case']+HANDS

# seconds hand: pressed on its post so that it stands exactly on a mark after the five ticks of shot 19
T19 = 56.5-52.493
SEC0 = M.state(T19)['angles']['seconds_hand']; SEC_FIX = -SEC0+round((SEC0+np.radians(6*52))/(np.pi/30))*(np.pi/30)-np.radians(6*52)+np.radians(6*44)

def take(st, p):
    a = dict(st['angles']); a['seconds_hand'] += SEC_FIX; p['ang'] = a; p['main'] = (st['wind'], a['arbor']); p['hair'] = st['balance_beta']
def new(vis): return dict(vis=set(vis), off={}, accent={}, dim={}, glow={}, light={}, ang={}, mblur=False)

# ---------------------------------------------------------------- balance swinging with a chosen amplitude; the escapement
# follows through the real contact table as a function of the balance angle, and stops when the swing is too small
@functools.lru_cache(None)
def _branch():
    t = np.linspace(0, .2, 4001); q = [M._run(x) for x in t]; return t, np.array([x[2] for x in q])
AMIN = math.radians(62)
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
C1 = cam((-4.7, 5.2, 4.), -100, 55, 28.6, 0, 70, .012); C1V = dict(az=1.6, w=-.75, el=.35)      # per second
def cam1(v): c = dict(C1); [c.__setitem__(k, c[k]+x*v) for k, x in C1V.items()]; return c
def shot1(v):
    p = new(FULL); take(M.state(v+10.607), p); p['cam'] = cam1(v); p['mblur'] = True; p['light'] = dict(inner=1.); return p

def shot2(v):
    p = new(['stage', 'freespring']); u = .60+.36*ss(v, 2.05, 4.75); n = turns(u)
    p['free'] = (u, 2*np.pi*(n-turns(.6))); p['ang'] = dict(free=p['free'][1])
    a = 1-ss(v, 3.3, 3.85); p['accent'] = dict(freespring=a)
    p['cam'] = move(cam((0, 0, 1.0), -112, 27, 17., 0, 70, .03), cam((0, 0, 1.0), -78, 33, 11.6, 0, 70, .03), v, 2.05, 4.71); p['light'] = dict(top=.6, key=1.2); return p
def turns(u):
    r1 = G.R_ARBOR+G.MS_T/2; Nw = (-2*r1+np.sqrt(4*r1*r1+4*G.MS_T*1.05*G.MS_LEN/np.pi))/(2*G.MS_T*1.05); return 6.0+(Nw-6.0)*u
BURST = 6.78
def shot3(v):
    p = new(['stage', 'freespring']); D = M.DUR['spring']
    x = 0. if v < BURST-.03 else D*(1-(1-cl((v-BURST+.03)/.62))**1.6); u = min(.96, M.state(x, 'spring')['free_u'])
    if v < BURST-.03: u -= .012*(1+math.sin(v*9))*ss(v, 5.6, 6.6)            # it strains just before it goes
    p['free'] = (u, 0.); p['ang'] = dict(free=0.); w = ss(v, BURST-.05, BURST+.45)
    c = move(cam((0, 0, 1), -90, 80, 15.5, 0, 70, 0), cam((0, 0, 1), -90, 80, 13, 14, 70, 0), v, 4.71, BURST)
    p['cam'] = mixc(c, cam((0, 0, 1), -90, 74-2*(v-7), 33, 14+3*(v-7), 70, 0), w); p['light'] = dict(top=1.5+.8*w, world=1.+1.4*w, key=1.+w); return p

LAND = dict(center=8.14, third=8.55, fourth=8.96, escape=9.37)
def race_t(v): return .0 if v < 9.40 else .16*(v-9.40)**2                    # the train starts to be dragged round
def shot4(v):
    p = new(BASE+TRAIN); take(M.state(race_t(v), 'race'), p)
    for g, t in LAND.items():
        h = drop(v, t-.42, t, 13.); p['off'][g] = (0, 0, h); p['accent'][g] = arrive(v, t, settle=.7)
        if v < t-.42: p['vis'].discard(g)
    p['accent']['barrel'] = 0.
    p['cam'] = move(cam((2.6, 6.6, 1), -62, 50, 18), cam((.9, 1.6, 1.5), -104, 54, 21.), v, 7.49, 9.9, .25); return p

_TE = M.DUR['race']; _R0 = pchip([9.80, 10.3, 11.3, 12.2, 12.5], [.03, 1.2, 16., _TE-1., _TE+1.6])
def RACE(v):
    """28 s of running down in 3 s of video; the last model second is stretched so that every wheel is seen to slow and stop"""
    return _R0(v) if v < 12.2 else _TE-max(0., (13.14-v)/.94)**8
def shot5(v):
    p = new(BASE+TRAIN); D = M.DUR['race']; take(M.state(min(D, RACE(v)), 'race'), p)
    # A wheel that turns more than one spoke pitch (72 deg, also a whole number of teeth) during the shutter is an even disc to a camera.
    # Two shutter keys cannot hold several turns, so the scene limits the smear to exactly that pitch (Scene.apply).
    p['mblur'] = True; p['cam'] = move(cam((-1.6, -4.2, 2.2), -128, 22, 13.0, 0, 45, .012), cam((-.6, -2.6, 2.2), -112, 29, 14.6, 0, 45, .012), v, 9.8, 13.16); return p

CATCH, FLAND = 16.20, 16.06
_st6 = M.state(0., wind0=.95); PSI6 = _st6['angles']['escape']
def lead6(v):
    """angle still to go before the catch: runs in fast, then slowly enough to see the tooth meet the stone"""
    x = max(0., CATCH-v); return np.radians(40)*x+np.radians(75)*max(0, x-.29)**1.6
def escape_only(back, wind0=.95):
    """train pose with the escape wheel `back` rad before the locked pose, all wheels in mesh"""
    q = G.train_angles(PSI6-back); st = M.state(0., wind0=wind0); a = dict(st['angles']); a.update(q); a['arbor'] = st['angles']['arbor']; return dict(st, angles=a)
def shot6(v):
    p = new(BASE+TRAIN+ESC); take(escape_only(lead6(v)), p); f = p['ang']['fork']
    x = cl((v-14.0)/(FLAND-14.0)); h = 9.*(1-x)**1.25; p['off']['fork'] = (0, 0, h); p['accent']['fork'] = arrive(v, 16.0, settle=.9); p['accent']['banking'] = 0
    p['dim'] = {'*': .25*(1-ss(v, 16.1, 16.7)), 'escape': 0., 'fork': 0}
    c = (P['escape']*.55+P['fork']*.45); p['cam'] = move(cam((c[0]-.9, c[1]+.3, 3.6), -122, 58, 13.0, -38, 85, .02), cam((c[0]-.35, c[1]+.1, 3.4), -112, 66, 7.2, -38, 85, .02), v, 13.16, 16.71, .2); p['mblur'] = v < CATCH; return p

def shot7(v):
    p = new(BASE+TRAIN+ESC); take(M.state(0., wind0=1.), p); x = (v-16.71)/(18.98-16.71)
    p['cam'] = move(cam((-.4, .6, 1.5), -74, 44, 25.5), cam((-.4, .6, 1.5), -92, 50, 25.5), v, 16.71, 18.98, .6); p['light'] = dict(az=-140+95*x, top=.75); p['dim'] = {'*': .15+.2*x}; return p

SLOT_W = ew(G.rot(np.array([0., 4.45]), -G.PHI_BANK)+np.array([0, G.D_EF]))
def shot8(v):
    p = new(BASE+TRAIN+ESC); take(M.state(0., wind0=1.), p); m = ew(np.array([0, G.D_EF+2.2]))
    p['cam'] = move(cam((*m, 3.3), -150, 40, 12, 0, 85, .03), cam((SLOT_W[0]+.55, SLOT_W[1]-.3, 3.3), -112, 50, 3.6, 0, 85, .05), v, 18.98, 21.55, .25)
    beat = max(0., math.sin((v-19.62)/.4*np.pi)) if v > 19.62 else 0.; p['glow']['fork'] = .8*beat**2*ss(v, 19.5, 19.7); p['dim'] = {'*': .45*ss(v, 19.0, 19.8), 'fork': 0., 'banking': .3}
    return p

def pend(t, amp, w0):
    from scipy.special import ellipj, ellipk
    k = math.sin(amp/2); sn = ellipj(ellipk(k*k)-w0*t, k*k)[0]; return 2*math.asin(k*sn)
def shot9(v):
    p = new(['stage', 'swings']); w0 = 2*np.pi/1.72; t = max(0., v-21.70)
    from scene_const import SW
    p['ang'] = {'swing_'+k: -pend(t, a, w0) for k, (x, a) in SW.items()}
    p['cam'] = move(cam((-.1, 0, 2.9), -99, 9, 14.8, 0, 70), cam((-.1, 0, 2.9), -84, 13, 14.2, 0, 70), v, 21.55, 25.9, .5); p['light'] = dict(top=1.4, world=1.6, key=1.5, fill=2.); return p

UB = (P['balance']-P['fork'])/np.linalg.norm(P['balance']-P['fork'])          # from the fork out to the balance
BIN = 27.75
def shot10(v):
    p = new(BASE+TRAIN+ESC+BAL); t = 0. if v < 28.0 else .22*((v-28.0)-.35*(1-math.exp(-(v-28.0)/.35))); take(M.state(t, wind0=.9), p)
    side = 6.6*(1-s5(v, 26.85, BIN)); lift = 11.*(1-ss(v, 25.6, 27.0))**1.3 if v < 27.0 else 0.
    o = (UB[0]*side, UB[1]*side, lift); p['off'] = dict(balance=o, pin=o); a = arrive(v, BIN+.3, settle=.9); p['accent'] = dict(balance=a, pin=0.)
    p['dim'] = {'*': .3*a, 'balance': 0., 'pin': 0.}; p['mblur'] = v > 28
    p['cam'] = move(cam((-12.6, -1.6, 3.2), -124, 30, 21, 0, 70, .012), cam((-9.9, -3.6, 2.3), -100, 42, 13.4, 0, 70, .015), v, 25.9, 29.53, .3); return p

# slow flick, swing back, then the 25 times slower tick that the sound follows
T11 = pchip([29.53, 30.10, 30.95, 31.4, 32.30, 32.624, 32.751, 32.940, 33.45], [-.150, -.1085, -.0885, -.040, .0812, .0942, .0942+.127/25, .0942+.316/25, .0942+.826/25])
def shot11(v):
    p = new(BASE+TRAIN+ESC+BAL); t = T11(v) if v < 32.624 else .0942+(v-32.624)/25; take(M.state(t, wind0=.9), p)
    m = ew(np.array([0., G.D_EF+1.75])); n = ew(np.array([0., G.D_EF+1.85]))
    p['cam'] = move(cam((*m, 3.2), -90, 88, 9.8, ROT-4, 85, .02), cam((*n, 3.2), -90, 88, 7.9, ROT+3, 85, .02), v, 29.53, 33.4, .5); p['dim'] = dict(balance=.0, barrel=.6, center=.6, third=.6, fourth=.55, plate=.3); return p

F12 = 1.35                                          # shown swings a second (real 2.5)
def _amp12(v): x = v-33.40; return decay_amp(80*cl(x/2.75)**1.15)*(1-ss(x, 2.2, 2.75)) if x > 0 else AMP
SW12 = Swing(_amp12, lambda v: 2*np.pi*F12*max(0, v-33.40), 33.3, 37.2)
def shot12(v):
    p = new(BASE+TRAIN+ESC+BAL); take(SW12(v, .9), p); p['mblur'] = True; x = ss(v, 34.6, 36.3)
    p['cam'] = move(cam((-9.9, -3.4, 2.3), -146, 13, 12.2, 0, 60, .02), cam((-10.2, -3.4, 2.2), -122, 18, 11.4, 0, 60, .02), v, 33.4, 37.09, .5); p['dim'] = {'*': .45*x}; p['light'] = dict(world=1-.25*x); return p

JL = 39.15
def shot13(v):
    p = new(BASE+TRAIN+ESC+BAL+['tips', 'bridge_balance', 'jewel_balance']); s = SW13(v); take(s, p); p['mblur'] = True
    h = 5.*(1-s5(v, 37.6, JL)); p['off']['jewel_balance'] = (0, 0, h); p['accent']['jewel_balance'] = arrive(v, JL, settle=.75); p['dim'] = dict(bridge_balance=.12*(1-ss(v, JL, 40)), balance=.2)
    p['cam'] = move(cam(pv('balance', 4.35), -112, 42, 4.9, 0, 85, .10), cam(pv('balance', 4.10), -74, 50, 2.75, 0, 85, .10), v, 37.09, 40.70, .3); p['light'] = dict(top=1.1); return p
SW13 = Swing(lambda v: AMP, lambda v: 2*np.pi*.5*(v-37.0), 37.0, 40.8)

REV = 42.54; F14 = 1.35
def _amp14(v):
    if v < REV: return AMP*(1-.72*ss(v, 40.55, 42.75)/ss(REV, 40.55, 42.75))
    return AMP*(.28+.72*(1-math.exp(-(v-REV)/.62))/(1-math.exp(-(45.21-REV)/.62)))
# a push happens as the balance passes the middle: put a pass exactly at the revival
SW14 = Swing(_amp14, lambda v: np.pi/2+2*np.pi*F14*(v-REV)+np.pi*6, 40.6, 45.3)
def shot14(v):
    p = new(BASE+TRAIN+ESC+BAL+JW); take(SW14(v), p); p['mblur'] = True
    p['cam'] = move(cam((-10.5, -3.5, 2.3), -90, 76, 11.8, 0, 85), cam((-10.5, -3.5, 2.3), -86, 82, 10.9, 8, 85), v, 40.7, 42.51, .6); p['dim'] = {'*': .35*ss(v, 41., 42.4), 'balance': .1*ss(v, 41., 42.4), 'pin': 0.}; return p
def shot15(v):
    p = new(BASE+TRAIN+ESC+BAL+JW); p['vis'] -= {'bridges', 'jewels'}; take(SW14(v), p); p['mblur'] = True
    k = np.pi*(((v-REV)*F14*2+.5) % 1.)-np.pi/2; g = math.exp(-(k/.42)**2)*(v > REV-.1); p['glow'] = dict(fork=.85*g, escape=.3*g, pin=.6*g)
    m = P['balance']*.62+P['fork']*.38
    p['cam'] = move(cam((*(P['balance']*.35+P['fork']*.65), 3.0), -58, 40, 8.6, 0, 70, .03), cam((*m, 2.6), -76, 48, 13.2, 0, 70, .015), v, 42.51, 45.21, .2); p['dim'] = {'*': .3*(1-ss(v, 42.5, 43.6)), 'fork': 0., 'escape': 0., 'pin': 0., 'balance': 0.}; return p

T16 = pchip([45.21, 45.45, 46.0, 46.9, 47.5, 48.0, 48.57], [.0983, .0989, .0998, .1022, .1041, .1062, .1105])
def shot16(v):
    p = new(['stage', 'plate', 'escape', 'fork', 'banking', 'balance', 'pin', 'fourth']); t = T16(v); st = M.state(t); take(st, p)
    phi = p['ang']['fork']; stone = P['fork']+G.rot(G.STONE_IN[:2].mean(0), phi); pin = P['balance']+G.rot(np.array([0, -G.R_PIN]), p['ang']['balance'])
    a = cam((*(stone*.93+P['escape']*.07), 3.38), ROT-90-28, 50, 2.9, 0, 85, .05); b = cam((*(pin*.8+SLOT_W*.2), 3.4), ROT-90-6, 56, 3.3, 0, 85, .04)
    a = dict(a, w=2.05-.12*(v-45.21), az=a['az']+4*(v-45.21)); b = dict(b, az=b['az']+4*(v-47))
    f = s5(v, 46.35, 47.35); c = mixc(a, b, f); c['w'] += 1.5*math.sin(np.pi*f); p['cam'] = c
    p['light'] = dict(scale=.6, top=.8, key=1.1); p['dim'] = dict(plate=.5, fourth=.6, balance=.15); return p

T17 = pchip([48.57, 51.6, 52.493, 53.2, 54.3], [-.56, -.20, 0., .707, 1.807])
def t17(v): return v-52.493 if v >= 52.493 else -_int17(52.493-v)
def _int17(x): r0 = .13; k = .30; return r0*x+(1-r0)*k*(1-math.exp(-x/k))              # rate .13 far back, 1 at the join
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
shot18 = shot17

DIAL = 54.59
def shot19(v):
    p = new(FULL); take(M.state(v-52.493), p); p['mblur'] = True; c = P['fourth']
    p['off'] = dict(dial=(0, 0, drop(v, 53.9, DIAL, 12.)))
    h = drop(v, 54.35, 54.98, 9.); p['off'].update({k: (0, 0, h) for k in HANDS}); p['accent'] = {'seconds_hand': arrive(v, 55.0, settle=.9)}
    p['light'] = dict(inner=.8)
    if v < 54.4: p['vis'] -= set(HANDS)
    p['cam'] = move(cam((c[0]-.6, c[1]+.2, 5.5), -118, 46, 12.5, 0, 85, .03), cam((c[0], c[1]+.55, 5.5), -98, 56, 6.6, 0, 85, .05), v, 54.2, 56.5, .1) if v < 56.5 else None
    if v >= 56.5: p['cam'] = cam((c[0], c[1]+.55, 5.5), -98+1.0*(v-56.5), 56, 6.6-.12*(v-56.5), 0, 85, .05)
    return p
def shot20(v):
    p = new(FULL); take(M.state(v-52.493), p); p['mblur'] = True; p['light'] = dict(inner=1.); c = P['fourth']
    a = cam((c[0], c[1]+.4, 5.5), -98, 52, 8.5, 0, 85, .04); b = cam((.6, -.6, 3.), -90, 66, 45.5, 0, 85, 0.)
    x = (v-57.45)/(60.53-57.45); c = mixc(a, b, .06*x+.94*s5(v, 57.35, 59.9)); c['w'] = math.exp(math.log(a['w'])*(1-(f := s5(v, 57.35, 59.9)))+math.log(b['w'])*f)-.35*(v-60); p['cam'] = c; return p
def shot21(v):
    p = new(FULL); take(M.state(v-52.493), p); p['mblur'] = True; p['light'] = dict(inner=1.); f = s5(v, 60.3, 62.9)
    a = cam((.6, -.6, 3.), -90, 66, 45.5, 0, 85, 0.); a['w'] -= .35*(v-60); c = mixc(a, cam1(v-END), f); p['cam'] = c; return p

SHOTS = [shot1, shot2, shot3, shot4, shot5, shot6, shot7, shot8, shot9, shot10, shot11, shot12, shot13, shot14, shot15, shot16, shot17, shot18, shot19, shot20, shot21]
def which(v): return int(np.clip(np.searchsorted(CUTS, v+1e-6, side='right')-1, 0, 20))
def pose(v, shot=None):
    p = SHOTS[which(v) if shot is None else shot](v); p['v'] = v
    if 'plate' in p['vis'] and 'jewels' not in p['vis']: p['vis'].add('bushes')          # plain bearings until the rubies come
    return p
