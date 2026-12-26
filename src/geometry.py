"""Mechanical watch geometry. Units mm, radians. +z faces the viewer (dial side). Pure numpy + shapely.

API (stable)
------------
parts() -> {name: dict}, each part a flat extrusion:
    outline   (N,2) closed CCW polygon in the part's OWN frame (first point not repeated)
    holes     list of (M,2) polygons, same frame (winding not guaranteed, orient them yourself)
    z0, z1    extrusion limits, world z
    pivot     (x, y) world position of the part's origin
    material  'brass' | 'steel' | 'blued' | 'ruby' | 'plate' | 'gold' | 'dial'
    moves     key into motion.state(t)['angles'] ('' = fixed to the plate, angle 0)
World position of a point p:  pivot + R(angle) p,  angle = state['angles'][part['moves']] (CCW +).
Parts with the same `moves` are one rigid body. Before motion.py is run, rest_angles() gives a
valid, meshed, locked pose with the same keys.

mainspring(wind, arbor_angle=0, n=1600) -> (n,2) centreline about BARREL pivot. wind 1 = wound, 0 = run down.
    Ribbon thickness MS_T, z MS_Z. First point is on the arbor, last on the drum wall. Constant length.
barrel_angle(wind, arbor_angle=0) -> drum angle that goes with that spring.
free_spring(u, n=1600) -> the same ribbon out of the barrel. u 1 = tightly coiled, 0 = relaxed.
hairspring(beta, n=1400) -> (n,2) centreline about the BALANCE pivot in WORLD orientation (do not rotate it).
    beta = balance angle from rest = state['balance_beta']. First point turns with balance, last is the stud.
    Ribbon thickness HS_T, z HS_Z.
ribbon(pts, thickness) -> closed polygon (2n,2) for any centreline.
jewels() -> list of dict(name,x,y,z0,z1,r_out,r_hole,r_cup,cup_depth,cup) cup=+1: oil cup on +z face, -1: -z face.
PIVOTS   {name: (x,y)};  world(part, angle) -> shapely polygon in world coordinates.
"""
import functools
import numpy as np
from shapely.geometry import Polygon, Point, LineString, box
from shapely.ops import unary_union
from shapely import affinity

D2R = np.pi/180
def unit(a): return np.array([np.cos(a), np.sin(a)])
def rot(p, a):
    c, s = np.cos(a), np.sin(a); p = np.asarray(p, float)
    return np.stack([c*p[..., 0]-s*p[..., 1], s*p[..., 0]+c*p[..., 1]], -1)

# ---------------------------------------------------------------- train numbers
TEETH = dict(barrel=84, center_p=12, center=80, third_p=10, third=75, fourth_p=10, fourth=70,
             escape_p=7, escape=15, cannon=10, minute=30, minute_p=8, hour=32)
M_BC, M_CT, M_TF, M_FE, M_MW = 0.18, 0.125, 0.11, 0.10, 0.13     # modules
def cd(m, a, b): return m*(TEETH[a]+TEETH[b])/2

# ---------------------------------------------------------------- escapement design (local frame:
# origin = escape axis, +y toward the balance; escape wheel turns CCW (+); fork angle phi CCW +)
R1, R2 = 2.42, 2.51            # locking corner / heel radius of the club tooth
W_TOOTH, W_STONE = 4.5, 5.9    # deg of wheel rotation given on tooth face / stone face; drop = 12 - both
D_EF = R1/np.cos(30*D2R)       # escape -> fork axis: tooth push at lock goes through the fork axis
D_FB = 5.3                     # fork -> balance axis
PHI_BANK, PHI_UNLOCK, PHI_DROP = 6.25*D2R, 4.0*D2R, 5.75*D2R
DRAW = 13*D2R
R_PIN, PIN_R, PIN_FLAT = 1.05, 0.16, 0.05   # impulse pin: orbit radius, radius, flat offset (D shape)
SLOT = PIN_R+0.008             # half width of the fork slot
SLOT_BOTTOM = 4.10
GUARD_Y, GUARD_R, ROLLER_R = 3.95, 0.07, 1.34

# ---------------------------------------------------------------- layout
def _layout():
    P = {'center': np.zeros(2)}
    P['barrel'] = cd(M_BC, 'barrel', 'center_p')*unit(70*D2R)
    P['third'] = cd(M_CT, 'center', 'third_p')*unit(-45*D2R)
    d = cd(M_TF, 'third', 'fourth_p'); x, y = P['third']
    P['fourth'] = np.array([0., y-np.sqrt(d*d-x*x)])
    B = np.array([-10.6, -3.4]); F = P['fourth']
    a, b = D_EF+D_FB, cd(M_FE, 'fourth', 'escape_p')
    L = np.hypot(*(F-B)); u = (F-B)/L; q = (L*L+a*a-b*b)/(2*L); h = np.sqrt(a*a-q*q)
    P['escape'] = B+q*u+h*np.array([u[1], -u[0]])
    P['balance'] = B
    P['fork'] = P['escape']+D_EF*(B-P['escape'])/a
    P['minute'] = cd(M_MW, 'cannon', 'minute')*unit(142*D2R)
    return P
PIVOTS = _layout()
_v = PIVOTS['balance']-PIVOTS['escape']
ESC_ROT = np.arctan2(_v[1], _v[0])-np.pi/2     # local escapement frame -> world rotation

# z layers
Z = dict(plate=(-1.0, -0.2), floor=(0, 0.15), drum=(0, 1.45), barrel_teeth=(0.9, 1.4), center_p=(0.8, 1.5),
         center=(1.70, 1.92), third_p=(1.6, 2.1), third=(2.25, 2.45), fourth_p=(2.12, 2.58),
         fourth=(2.75, 2.93), escape_p=(2.63, 3.05), escape=(3.20, 3.40), fork=(3.20, 3.40), stone=(3.10, 3.50),
         balance=(1.55, 2.10), hair=(2.30, 2.60), roller=(2.85, 3.00), pin=(2.85, 3.50), guard=(2.85, 3.20),
         bridge=(3.90, 4.25), cannon=(4.40, 4.75), minute=(4.45, 4.65), minute_p=(4.65, 5.15), hour=(4.90, 5.10),
         dial=(5.30, 5.42), sec_hand=(5.55, 5.63), hour_hand=(5.75, 5.87), min_hand=(6.05, 6.17))
MS_T, MS_Z = 0.20, (0.22, 1.32)
HS_T, HS_Z = 0.05, Z['hair']

# ---------------------------------------------------------------- polygon helpers
def _clean(a):
    a = np.asarray(a)[:, :2]
    return a[:-1] if np.allclose(a[0], a[-1]) else a
def _pt(poly):
    """shapely -> outline CCW, holes"""
    if poly.geom_type != 'Polygon': poly = max(poly.geoms, key=lambda g: g.area)
    o = _clean(poly.exterior.coords)
    if not poly.exterior.is_ccw: o = o[::-1]
    return o, [_clean(r.coords) for r in poly.interiors]
def circle(r, n=96, c=(0, 0)):
    a = np.arange(n)*2*np.pi/n
    return np.stack([c[0]+r*np.cos(a), c[1]+r*np.sin(a)], -1)
def soft(p, r):
    """round convex and concave corners"""
    return p.buffer(-r, 12).buffer(2*r, 12).buffer(-r, 12)
def ribbon(pts, th):
    t = np.gradient(pts, axis=0); t /= np.linalg.norm(t, axis=1)[:, None]
    n = np.stack([-t[:, 1], t[:, 0]], -1)*th/2
    return np.concatenate([pts+n, (pts-n)[::-1]])
def _taper(p0, r0, p1, r1):
    return unary_union([Point(p0).buffer(r0, 24), Point(p1).buffer(r1, 24)]).convex_hull

# ---------------------------------------------------------------- cycloidal gears
WHEEL_FRAC, PINION_FRAC = 0.48, 0.38     # tooth width / pitch at the pitch circle (watch practice ~1/2, 1/3)
HA_W, HF_W, HA_P, HF_P = 1.30, 1.25, 0.80, 1.65
def gear(z, m, z_mate, pinion, n=14):
    """Tooth centred on +x. Faces epicycloid of half the mate's pitch circle, flanks radial (conjugate)."""
    r = m*z/2; rg = m*z_mate/4
    frac, ha, hf = (PINION_FRAC, HA_P, HF_P) if pinion else (WHEEL_FRAC, HA_W, HF_W)
    half = frac*np.pi/z
    t = np.linspace(0, 1, 400)*min(1.2, 3.0*np.sqrt(ha*m/rg))*min(1, 2*rg/r)
    x = (r+rg)*np.cos(t)-rg*np.cos((r+rg)/rg*t); y = (r+rg)*np.sin(t)-rg*np.sin((r+rg)/rg*t)
    R, A = np.hypot(x, y), np.arctan2(y, x)
    ok = np.maximum.accumulate(R) <= R+1e-12; R, A = R[ok], A[ok]
    w = half-A
    rtip = min(r+ha*m, np.interp(0.10*half, w[::-1], R[::-1]))
    rr = r+(rtip-r)*np.linspace(0, 1, n)**2
    ang = half-np.interp(rr, R, A)
    root = r-hf*m; pitch = 2*np.pi/z
    side = np.concatenate([[[root, half+0.0*pitch]], np.stack([rr, ang], -1)])
    out = []
    for k in range(z):
        c = k*pitch
        out += [(q, c-a) for q, a in side]
        out += [(q, c+a) for q, a in side[::-1]]
        out += [(root, c+half+(pitch-2*half)*s) for s in (0.33, 0.67)]
    out = np.array(out)
    return np.stack([out[:, 0]*np.cos(out[:, 1]), out[:, 0]*np.sin(out[:, 1])], -1)

def spoked(outline, r_rim, r_hub, r_hole, n_sp, w0, w1, a0=0.):
    """cut windows, leaving n tapered spokes"""
    ring = Polygon(circle(r_rim, 240)).difference(Point(0, 0).buffer(r_hub, 48))
    sp = [Polygon(rot([[0, -w0/2], [r_rim+.1, -w1/2], [r_rim+.1, w1/2], [0, w0/2]], a0+k*2*np.pi/n_sp)) for k in range(n_sp)]
    win = ring.difference(unary_union(sp))
    p = Polygon(outline)
    for g in win.geoms: p = p.difference(soft(g, min(0.12, 0.05*r_rim)))
    if r_hole: p = p.difference(Point(0, 0).buffer(r_hole, 24))
    return _pt(p)

# ---------------------------------------------------------------- escapement outlines
def escape_tooth():
    """one club tooth, locking corner at angle 0. Points (deg, radius) from the front root round to the back root"""
    q = [(-5.4, 1.80), (-4.7, 2.00), (-3.3, 2.20), (0, R1), (-W_TOOTH, R2),
         (-6.4, 2.38), (-8.0, 2.20), (-9.6, 2.00), (-12.4, 1.82)]
    return np.array(q)
def escape_outline():
    pts = []
    T = escape_tooth()[::-1]                       # CCW: back root first
    for k in range(15):
        a = (T[:, 0]+24*k)*D2R
        pts.append(np.stack([T[:, 1]*np.cos(a), T[:, 1]*np.sin(a)], -1))
        for s in (0.33, 0.67):
            aa = (-5.4+(24-12.4+5.4)*s+24*k)*D2R
            pts.append(1.78*unit(aa)[None])
    return np.concatenate(pts)

def _stone(c_ang, side, length=0.92):
    """side=+1 entry stone (right of the fork axis), -1 exit. Corners in the FORK frame:
    [lock corner, let-off corner, back top, lock top]"""
    P = np.array([0, D_EF])
    C = rot(R1*unit(c_ang)-P, side*PHI_UNLOCK)              # corner meets the tooth corner at unlocking
    D = rot(R2*unit(c_ang+W_STONE*D2R)-P, -side*PHI_DROP)   # tooth heel leaves this corner at drop
    phi_m = -side*(PHI_BANK+PHI_UNLOCK)/2
    u = rot(unit(c_ang+DRAW), -phi_m)                       # lock face, tilted by the draw angle
    dl = np.dot(D-C, u)
    return np.array([C, D, D+u*(length-dl), C+u*length])
STONE_IN, STONE_OUT = _stone(60*D2R, 1), _stone(120*D2R, -1)

def pin_outline():
    """impulse pin in the BALANCE frame (roller frame: pin toward -y at balance beta=0)"""
    a = np.linspace(-np.pi, np.pi, 65)[:-1]
    c = np.stack([PIN_R*np.cos(a), np.maximum(PIN_R*np.sin(a), -PIN_FLAT)], -1)
    return _pt(Polygon(c+[0, -R_PIN]).buffer(0))[0]

@functools.lru_cache(None)
def _fork():
    P = np.array([0, D_EF])
    body = [Point(0, 0).buffer(0.30, 32)]
    for S in (STONE_IN, STONE_OUT):
        c, d, dt, ct = S; ax = (ct-c)/np.linalg.norm(ct-c)
        lo = max(np.dot(c-c, ax), np.dot(d-c, ax))+0.36     # stone sticks out below this
        L = np.dot(ct-c, ax); w = (dt-ct)/np.linalg.norm(dt-ct); W = abs(np.dot(d-c, w))
        q = lambda s, v: c+ax*s+w*v
        hold = Polygon([q(lo, -.11), q(lo, W+.11), q(L+.09, W+.11), q(L+.09, -.11)])
        mid = q((lo+L)/2+.05, W/2)
        body += [hold, _taper((0, 0), 0.25, mid, 0.19)]
    body.append(Polygon([(-.19, 0), (.19, 0), (.13, 3.3), (.20, 3.65), (-.20, 3.65), (-.13, 3.3)]))
    head = Polygon([(-.20, 3.55), (.20, 3.55), (.46, 3.95), (.68, 4.42), (.75, 4.70), (.61, 4.74), (-.61, 4.74), (-.75, 4.70), (-.68, 4.42), (-.46, 3.95)])
    f = unary_union(body+[head])
    # keep clear of the wheel in every fork position
    for ph in np.linspace(-PHI_BANK, PHI_BANK, 9):
        f = f.difference(Point(rot(-P, -ph)).buffer(R2+0.055, 128))
    f = soft(f, 0.035)
    # horns: cut by the pin's own sweep when the fork is banked
    for s in (1, -1):
        c = rot(np.array([0, D_FB]), -s*PHI_BANK)
        half = box(-3, 2, SLOT-1e-4, 6) if s > 0 else box(-SLOT+1e-4, 2, 3, 6)
        f = f.difference(Point(c).buffer(R_PIN+PIN_FLAT+0.045, 128).intersection(half))
    f = f.difference(box(-SLOT, SLOT_BOTTOM, SLOT, 6))
    f = max(f.geoms, key=lambda g: g.area) if f.geom_type != 'Polygon' else f
    for S in (STONE_IN, STONE_OUT): f = f.difference(Polygon(S))
    return max(f.geoms, key=lambda g: g.area) if f.geom_type != 'Polygon' else f

@functools.lru_cache(None)
def banking_pins(r=0.14, y=1.0):
    """two fixed pins (escapement local frame), one each side of the lever, that just touch it at +-PHI_BANK"""
    f = _fork(); out = []
    for s in (1, -1):                      # phi=+bank: the lever leans to -x
        g = affinity.translate(affinity.rotate(f, s*PHI_BANK, origin=(0, 0), use_radians=True), 0, D_EF)
        lo, hi = 0., 1.
        for _ in range(50):
            m = (lo+hi)/2
            if g.distance(Point(-s*m, D_EF+y)) < r: lo = m
            else: hi = m
        out.append((-s*hi, D_EF+y))
    return out

def _roller():
    g = Point(0, 0).buffer(ROLLER_R, 96)
    cut = [Point(rot(np.array([0, -D_FB])+rot([0, GUARD_Y], ph), -be)).buffer(GUARD_R+0.03, 24)
           for ph in np.linspace(-PHI_BANK, PHI_BANK, 41)
           for be in [-ph*(D_FB-R_PIN)/R_PIN*1.0+e for e in (-.10, -.05, 0, .05, .10)]]
    return soft(g.difference(unary_union(cut)), 0.02).union(Polygon(pin_outline()).buffer(0.02))

# ---------------------------------------------------------------- balance
BAL_R = 5.0
def _balance():
    rim = Point(0, 0).buffer(4.72, 160).difference(Point(0, 0).buffer(4.12, 160))
    arms = [Polygon(rot([[0, -.30], [4.3, -.21], [4.3, .21], [0, .30]], a)) for a in np.array([90, 210, 330])*D2R]
    return _pt(soft(unary_union([rim, Point(0, 0).buffer(.75, 48)]+arms), .08).difference(Point(0, 0).buffer(.14, 24)))
SCREW_ANGLES = np.array([k*30+15 for k in range(12)])*D2R

# ---------------------------------------------------------------- springs
R_ARBOR, R_DRUM_IN = 1.40, 6.90
MS_LEN = 330.0
_rg = np.linspace(R_ARBOR+MS_T/2, R_DRUM_IN-MS_T/2-0.01, 6000)
def _fermi(b, pmax=5.0):
    """coil density along the radius: 1 = packed. Solve a so the length is MS_LEN"""
    e = MS_T*1.02
    f = lambda a: e/np.minimum(e*(1+np.exp(np.clip(a+b*(_rg-4.2), -50, 50))), pmax)
    lo, hi = -60., 60.
    for _ in range(70):
        a = (lo+hi)/2
        if np.trapezoid(2*np.pi*_rg*f(a)/e, _rg) > MS_LEN: lo = a
        else: hi = a
    return f(a)/e                              # turns per mm of radius
@functools.lru_cache(None)
def _ms_table():
    b = np.sinh(np.linspace(-5, 5, 161))/np.sinh(5)*14
    D = np.array([_fermi(x) for x in b])
    U = np.concatenate([np.zeros((len(b), 1)), np.cumsum((D[:, 1:]+D[:, :-1])/2*np.diff(_rg), 1)], 1)
    return b, U
def _ms_turn_range():
    U = _ms_table()[1]; return U[0, -1], U[-1, -1]
def spring_turns(wind):
    a, b = _ms_turn_range(); return a+(b-a)*np.clip(wind, 0, 1)
MS_ANG0 = 0.0
def mainspring(wind, arbor_angle=0., n=1600):
    U = _ms_table()[1]; N = spring_turns(wind); k = np.interp(N, U[:, -1], np.arange(len(U)))
    i = min(int(k), len(U)-2); u = U[i]+(U[i+1]-U[i])*(k-i)
    s = np.concatenate([[0], np.cumsum(2*np.pi*(_rg[1:]+_rg[:-1])/2*np.diff(u))]); s += (_rg-_rg[0])*0
    si = np.linspace(0, s[-1], n); r = np.interp(si, s, _rg); t = np.interp(si, s, u)
    a = arbor_angle+MS_ANG0-2*np.pi*t          # clockwise going out, so the drum is pulled CCW
    return np.stack([r*np.cos(a), r*np.sin(a)], -1)
def barrel_angle(wind, arbor_angle=0.):
    """drum angle; the drum's own +x is where the outer end is hooked"""
    return arbor_angle+MS_ANG0-2*np.pi*spring_turns(wind)
FREE_N, FREE_RI = (6.0, 0), (3.0, R_ARBOR+MS_T/2)
def free_spring(u, n=1600):
    """u 1 tight .. 0 relaxed; constant length, inner end held at angle 0"""
    u = float(np.clip(u, 0, 1)); r1 = R_ARBOR+MS_T/2
    Nw = (-2*r1+np.sqrt(4*r1*r1+4*MS_T*1.05*MS_LEN/np.pi))/(2*MS_T*1.05)      # packed turns
    N = 6.0+(Nw-6.0)*u; ri = 3.0+(r1-3.0)*u
    x = np.linspace(0, 1, 6000); lo, hi = ri, 40.
    for _ in range(50):                        # outer radius that gives the ribbon its length; the innermost coil always starts on the arbor
        ro = (lo+hi)/2; r = ri+(ro-ri)*x-(ri-r1)*np.exp(-x*N/.45); ds = np.hypot(np.diff(r), 2*np.pi*N*np.diff(x)*(r[1:]+r[:-1])/2)
        if ds.sum() > MS_LEN: hi = ro
        else: lo = ro
    q = np.concatenate([[0], np.cumsum(ds)]); x2 = np.interp(np.linspace(0, q[-1], n), q, x); r = np.interp(x2, x, r); a = -2*np.pi*N*x2
    return np.stack([r*np.cos(a), r*np.sin(a)], -1)

HS_RI, HS_RO, HS_TURNS = 0.62, 3.15, 10.0
HS_LEN = np.pi*HS_TURNS*(HS_RI+HS_RO)
STUD_ANG = 100*D2R                             # world direction of the stud, on the far side from the fork
def hairspring(beta, n=1400):
    N = HS_TURNS+beta/(2*np.pi)                # balance CCW winds it up
    c = 6*((HS_LEN/(2*np.pi*N)-HS_RI)/(HS_RO-HS_RI)-0.5)
    x = np.linspace(0, 1, 5000); r = HS_RI+(HS_RO-HS_RI)*(x+c*x*(1-x))
    s = np.concatenate([[0], np.cumsum((r[1:]+r[:-1])/2)]); x = np.interp(np.linspace(0, s[-1], n), s, x)
    r = HS_RI+(HS_RO-HS_RI)*(x+c*x*(1-x))
    a = STUD_ANG+2*np.pi*N*(1-x)               # outer end stays at the stud
    return np.stack([r*np.cos(a), r*np.sin(a)], -1)

# ---------------------------------------------------------------- bridges
def esc_world(p): return PIVOTS['escape']+rot(p, ESC_ROT)
BRIDGES = {   # name: (list of (point, half width) from foot to pivot)
    'bridge_center':  [((-7.4, 6.2), .95), (tuple(PIVOTS['minute']), .62), ((0, 0), .78)],
    'bridge_third':   [((9.6, -10.0), .95), (tuple(PIVOTS['third']), .60)],
    'bridge_fourth':  [((2.6, -14.3), .95), (tuple(PIVOTS['fourth']), .60)],
    'bridge_escape':  [((-4.6, -14.0), .95), (tuple(PIVOTS['escape']), .56)],
    'bridge_fork':    [(tuple(esc_world([-5.3, D_EF+1.3])), .85), (tuple(esc_world([-.45, D_EF+1.0])), .24), (tuple(PIVOTS['fork']), .46), (tuple(esc_world([.45, D_EF+1.0])), .24)],
    'bridge_balance': [(tuple(PIVOTS['balance']+7.4*unit(STUD_ANG)), 1.05), (tuple(PIVOTS['balance']+HS_RO*unit(STUD_ANG)), .70), (tuple(PIVOTS['balance']), .72)],
}
R_JEWEL = {'center': .55, 'third': .45, 'fourth': .45, 'escape': .42, 'fork': .36, 'balance': .52}
R_PIVOT = {'center': .24, 'third': .12, 'fourth': .13, 'escape': .10, 'fork': .09, 'balance': .09}
def jewels():
    out = []
    for k, r in R_JEWEL.items():
        x, y = PIVOTS[k]; h = R_PIVOT[k]+.012
        out.append(dict(name=k+'_front', x=x, y=y, z0=Z['bridge'][0], z1=Z['bridge'][1]+.02, r_out=r, r_hole=h, r_cup=.62*r+.38*h, cup_depth=.14, cup=1))
        out.append(dict(name=k+'_back', x=x, y=y, z0=-.55, z1=-.18, r_out=r, r_hole=h, r_cup=.62*r+.38*h, cup_depth=.14, cup=-1))
    x, y = PIVOTS['balance']
    out.append(dict(name='balance_cap_front', x=x, y=y, z0=4.30, z1=4.50, r_out=.50, r_hole=0, r_cup=0, cup_depth=0, cup=1))
    out.append(dict(name='balance_cap_back', x=x, y=y, z0=-.80, z1=-.60, r_out=.50, r_hole=0, r_cup=0, cup_depth=0, cup=-1))
    return out

# ---------------------------------------------------------------- all parts
@functools.lru_cache(None)
def _parts():
    T, P = TEETH, {}
    def add(name, geo, z, pivot, mat, moves, holes=()):
        if hasattr(geo, 'geom_type'): o, h = _pt(geo)
        elif isinstance(geo, tuple): o, h = geo
        else: o, h = np.asarray(geo), list(holes)
        P[name] = dict(outline=o, holes=h, z0=z[0], z1=z[1], pivot=tuple(np.asarray(pivot, float)), material=mat, moves=moves)
    V = PIVOTS
    # barrel
    add('barrel_floor', circle(7.28, 200), Z['floor'], V['barrel'], 'brass', 'barrel', [circle(1.0, 48)])
    add('barrel_drum', circle(7.28, 240), Z['drum'], V['barrel'], 'brass', 'barrel', [circle(R_DRUM_IN, 240)])
    add('barrel_teeth', gear(T['barrel'], M_BC, 12, False), Z['barrel_teeth'], V['barrel'], 'brass', 'barrel', [circle(7.27, 240)])
    add('barrel_arbor', circle(R_ARBOR, 96), (.17, 1.42), V['barrel'], 'steel', 'arbor')
    add('barrel_arbor_square', soft(box(-.62, -.62, .62, .62), .08), (1.42, 1.62), V['barrel'], 'steel', 'arbor')
    add('barrel_post', circle(.9, 48), (-.2, .17), V['barrel'], 'steel', '')
    # train
    add('center_wheel', spoked(gear(T['center'], M_CT, 10, False), 4.30, .95, .30, 5, .62, .42), Z['center'], V['center'], 'brass', 'center')
    add('center_pinion', gear(T['center_p'], M_BC, 84, True), Z['center_p'], V['center'], 'steel', 'center')
    add('center_arbor', circle(.30, 48), (-.2, 3.9), V['center'], 'steel', 'center')
    add('center_post', circle(.24, 48), (3.9, 6.24), V['center'], 'steel', 'center')
    add('third_wheel', spoked(gear(T['third'], M_TF, 10, False), 3.55, .75, .22, 5, .52, .36), Z['third'], V['third'], 'brass', 'third')
    add('third_pinion', gear(T['third_p'], M_CT, 80, True), Z['third_p'], V['third'], 'steel', 'third')
    add('third_arbor', circle(.22, 40), (-.2, 3.9), V['third'], 'steel', 'third')
    add('fourth_wheel', spoked(gear(T['fourth'], M_FE, 7, False), 3.0, .65, .20, 5, .46, .32), Z['fourth'], V['fourth'], 'brass', 'fourth')
    add('fourth_pinion', gear(T['fourth_p'], M_TF, 75, True), Z['fourth_p'], V['fourth'], 'steel', 'fourth')
    add('fourth_arbor', circle(.20, 40), (-.2, 3.9), V['fourth'], 'steel', 'fourth')
    add('fourth_post', circle(.13, 32), (3.9, 5.68), V['fourth'], 'steel', 'fourth')
    # escapement
    add('escape_wheel', spoked(escape_outline(), 1.42, .46, .15, 5, .30, .22), Z['escape'], V['escape'], 'steel', 'escape')
    add('escape_pinion', gear(T['escape_p'], M_FE, 70, True), Z['escape_p'], V['escape'], 'steel', 'escape')
    add('escape_arbor', circle(.15, 32), (-.2, 3.9), V['escape'], 'steel', 'escape')
    add('fork', _fork(), Z['fork'], V['fork'], 'steel', 'fork')
    add('stone_entry', soft(Polygon(STONE_IN), .004), Z['stone'], V['fork'], 'ruby', 'fork')
    add('stone_exit', soft(Polygon(STONE_OUT), .004), Z['stone'], V['fork'], 'ruby', 'fork')
    add('fork_arbor', circle(.13, 32), (-.2, 3.9), V['fork'], 'steel', 'fork')
    add('guard_pin', circle(GUARD_R, 24, (0, GUARD_Y)), Z['guard'], V['fork'], 'brass', 'fork')
    for n, b in zip(('banking_pin_a', 'banking_pin_b'), banking_pins()):
        add(n, circle(.14, 24), (3.15, 3.9), esc_world(b), 'steel', '')
    # balance
    add('balance_wheel', _balance(), Z['balance'], V['balance'], 'brass', 'balance')
    for i, a in enumerate(SCREW_ANGLES):
        add(f'timing_screw_{i}', rot([[4.66, -.17], [4.98, -.17], [4.98, .17], [4.66, .17]], a), (1.66, 2.0), V['balance'], 'gold', 'balance')
    add('balance_staff', circle(.14, 32), (-.2, 3.9), V['balance'], 'steel', 'balance')
    add('collet', circle(HS_RI-HS_T/2, 48), (2.25, 2.65), V['balance'], 'brass', 'balance')
    add('roller_table', _roller(), Z['roller'], V['balance'], 'steel', 'balance')
    add('impulse_pin', pin_outline(), Z['pin'], V['balance'], 'ruby', 'balance')
    add('hairspring_stud', rot(np.array([[HS_RO-.05, -.16], [HS_RO+.30, -.16], [HS_RO+.30, .16], [HS_RO-.05, .16]]), STUD_ANG), (2.25, 3.9), V['balance'], 'steel', '')
    # motion work, hands
    add('cannon_pinion', gear(T['cannon'], M_MW, 30, True), Z['cannon'], V['center'], 'steel', 'cannon', [circle(.25, 40)])
    add('cannon_tube', circle(.33, 40), (4.4, 6.2), V['center'], 'steel', 'cannon', [circle(.25, 40)])
    add('minute_wheel', spoked(gear(T['minute'], M_MW, 10, False), 1.52, .72, .14, 4, .40, .34), Z['minute'], V['minute'], 'brass', 'minute')
    add('minute_pinion', gear(T['minute_p'], M_MW, 32, True), Z['minute_p'], V['minute'], 'steel', 'minute', [circle(.14, 32)])
    add('minute_post', circle(.13, 32), (4.25, 5.2), V['minute'], 'steel', '')
    add('hour_wheel', (gear(T['hour'], M_MW, 8, False), [circle(.36, 48)]), Z['hour'], V['center'], 'brass', 'hour')
    add('hour_tube', circle(.50, 48), (5.1, 5.9), V['center'], 'brass', 'hour', [circle(.36, 48)])
    def hand(L, w, tail, hub, hole):
        g = unary_union([Polygon([(-w*.35, -tail), (w*.35, -tail), (w*.5, 0), (w*.62, L*.55), (0, L), (-w*.62, L*.55), (-w*.5, 0)]), Point(0, 0).buffer(hub, 40)])
        return soft(g, .02).difference(Point(0, 0).buffer(hole, 32)) if hole else soft(g, .02)
    add('hour_hand', hand(8.0, .85, 1.6, .95, .505), Z['hour_hand'], V['center'], 'blued', 'hour_hand')
    add('minute_hand', hand(13.2, .62, 2.2, .75, .335), Z['min_hand'], V['center'], 'blued', 'minute_hand')
    add('seconds_hand', hand(2.75, .18, .9, .30, .135), Z['sec_hand'], V['fourth'], 'blued', 'seconds_hand')
    # frame
    J = {k: Point(V[k]).buffer(r, 40) for k, r in R_JEWEL.items()}
    plate = Point(0, 0).buffer(18, 256)
    for k in J: plate = plate.difference(J[k])
    add('main_plate', plate, Z['plate'], (0, 0), 'plate', '')
    for name, seq in BRIDGES.items():
        g = unary_union([_taper(a, ra, b, rb) for (a, ra), (b, rb) in zip(seq, seq[1:])])
        for k in J: g = g.difference(J[k])
        add(name, g, Z['bridge'], (0, 0), 'plate', '')
        add(name+'_foot', circle(seq[0][1], 48), (-.2, Z['bridge'][0]), seq[0][0], 'plate', '')
        add(name+'_screw', circle(.50, 40), (Z['bridge'][1], Z['bridge'][1]+.12), seq[0][0], 'blued', '')
    dial = Point(0, 0).buffer(17.6, 256).difference(Point(0, 0).buffer(.62, 48)).difference(Point(V['fourth']).buffer(.3, 32))
    ap = unary_union([Point(V['balance']).buffer(5.6, 96), Point(V['escape']).buffer(2.7, 64)]).buffer(.9, 32).buffer(-.9, 32)
    add('dial', dial.difference(ap.difference(Point(V['fourth']).buffer(3.05, 64))), Z['dial'], (0, 0), 'dial', '')
    return P
def parts(): return _parts()

def world(part, angle=0.):
    p = part; return Polygon(rot(p['outline'], angle)+p['pivot'], [rot(h, angle)+p['pivot'] for h in p['holes']])

# ---------------------------------------------------------------- meshing phases
def mesh_angle(drv, dvn, ang, z1, z2, m, sdir=0, frac=(WHEEL_FRAC, PINION_FRAC), eps=0.0015):
    """angle of gear 2 (driven) that meshes with gear 1 at angle `ang`. Tooth 0 of each is on its own +x.
    sdir = rotation sense of the driver; the flanks are then in contact (gap eps mm) on the driving side."""
    d = np.asarray(dvn)-np.asarray(drv); a = np.arctan2(d[1], d[0]); p = 2*np.pi
    f = ((a-ang)/p*z1) % 1.0                              # fraction of pitch: driver tooth to the line of centres
    a2 = a+np.pi+p/z2*(f+0.5)
    slack = (1-frac[0]-frac[1])/2*np.pi*m-eps              # half the backlash along the pitch circle
    return a2+sdir*slack/(m*z2/2)                          # driven lags -> its flank rests on the driver
def train_angles(psi, display=(10, 9.0), wind=0.8, sec0=0.):
    """every train angle from the escape wheel angle psi (world). Exact gear ratios, meshed."""
    T, V = TEETH, PIVOTS; c = _train_const(); q = {}
    r = psi-c['psi0']
    q['escape'] = psi
    q['fourth'] = c['fourth']-r*7/70; q['third'] = c['third']+r*7/70*10/75
    q['center'] = c['center']-r*7/70*10/75*10/80
    q['barrel'] = c['barrel']+r*7/70*10/75*10/80*12/84
    ce = q['center']-c['center']
    q['cannon'] = c['cannon']+ce; q['minute'] = c['minute']-ce/3; q['hour'] = c['hour']+ce/12
    h, mi = display; m0 = -2*np.pi*mi/60
    q['minute_hand'] = m0+ce; q['hour_hand'] = -2*np.pi*(h+mi/60)/12+ce/12
    q['seconds_hand'] = -2*np.pi*sec0/60+(q['fourth']-c['fourth'])
    return q
@functools.lru_cache(None)
def _train_const():
    """solve phases backwards from the escape pinion (wheel drives pinion, wheels turn -,+,-,+)"""
    V, T = PIVOTS, TEETH; psi0 = ESC_ROT
    def driver_for(name_w, name_p, zw, zp, m, ang_p, sw):
        # find the wheel angle whose driven-contact pose gives ang_p
        base = mesh_angle(V[name_w], V[name_p], 0., zw, zp, m, sw)
        d = (ang_p-base+np.pi/zp) % (2*np.pi/zp)-np.pi/zp     # pinion mismatch, turn wheel the other way
        return -d*zp/zw
    c = dict(psi0=psi0)
    c['fourth'] = driver_for('fourth', 'escape', 70, 7, M_FE, psi0, -1)
    c['third'] = driver_for('third', 'fourth', 75, 10, M_TF, c['fourth'], 1)
    c['center'] = driver_for('center', 'third', 80, 10, M_CT, c['third'], -1)
    c['barrel'] = driver_for('barrel', 'center', 84, 12, M_BC, c['center'], 1)
    c['cannon'] = 0.2
    c['minute'] = mesh_angle(V['center'], V['minute'], c['cannon'], 10, 30, M_MW, -1)
    c['hour'] = mesh_angle(V['minute'], V['center'], c['minute'], 8, 32, M_MW, 1)
    return c
def rest_angles():
    """meshed pose, tooth locked on the entry stone, balance at rest position but clear of the slot"""
    q = train_angles(ESC_ROT+(60-0.6)*D2R)
    q['arbor'] = 0.; q['fork'] = ESC_ROT-PHI_BANK; q['balance'] = ESC_ROT+1.2; q[''] = 0.
    return q
