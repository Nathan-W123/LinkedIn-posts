"""Geometry, kinematics and gas model of the film's petrol inline-four.

Units: mm and degrees, unless a name says otherwise (bar, K, Nm, kg).
Axes: X along the crank (front/belt at -X), Y across, Z up; origin on the crank
axis midway between cylinders 2 and 3.
theta is the CYCLE angle in crank degrees, any float or array, period 720:
0 = cylinder 1 at top dead centre, start of its power stroke.
cyl is an index 0..3 (0 = cylinder 1, at the front); arrays broadcast.
Every rotation is about +X, right-handed (clockwise seen from the front):
a point starting straight up at radius r goes to (y, z) = (-r sin a, r cos a).
Importing does no heavy work; tables are built on first use and cached.
"""
from functools import lru_cache
import numpy as np

# ------------------------------------------------------------------ dimensions
N_CYL = 4
BORE = 86.0
STROKE = 86.0
CRANK_R = STROKE / 2
ROD_L = 145.0
BORE_SPACING = 96.0                       # 1.116 x bore: 10 mm between bores
CYL_X = (np.arange(4) - 1.5) * BORE_SPACING
COMPRESSION_RATIO = 10.0

PISTON_COMP_H = 32.0                      # pin axis to crown
PISTON_D = BORE - 0.1
PISTON_SKIRT_BELOW_PIN = 22.0
PISTON_H = PISTON_COMP_H + PISTON_SKIRT_BELOW_PIN
PISTON_PIN_D = 21.0
PISTON_PIN_L = 66.0
RING_Z_FROM_CROWN = (6.0, 12.0, 18.5)     # ring centres, below the crown
RING_H = (1.5, 1.5, 3.0)

CRANK_PIN_D, CRANK_PIN_W = 48.0, 26.0
MAIN_D, MAIN_W = 56.0, 30.0
CRANK_CHEEK_W = 20.0                      # 13 + 20 + 15 = half the bore spacing
CRANK_CHEEK_R = 36.0                      # rounded end around the crank pin
COUNTERWEIGHT_R = 70.0                    # measured from the crank axis
MAIN_X = (np.arange(5) - 2.0) * BORE_SPACING
ROD_BIG_END_R = 36.0
ROD_SMALL_END_R = 16.0
ROD_W = 24.0                              # width along X at the big end
ROD_SHANK_HALF = 11.0                     # half width across Y

DECK_Z = CRANK_R + ROD_L + PISTON_COMP_H  # = 220, crown flush with it at TDC
CHAMBER_H = STROKE / (COMPRESSION_RATIO - 1)   # flat full-bore disc chamber
ROOF_Z = DECK_Z + CHAMBER_H               # flat chamber roof
BORE_BOTTOM_Z = 88.0
BLOCK_HALF_Y = 62.0
BLOCK_X = (CYL_X[0] - 57.0, CYL_X[3] + 57.0)
CYL_WALL = 5.0                            # so neighbouring walls just join
WATER_JACKET_Y = (BORE / 2 + CYL_WALL, BORE / 2 + CYL_WALL + 9.0)
WATER_JACKET_Z = (118.0, DECK_Z - 8.0)

# valves: vertical, in line along X. Closed valve face is flush with the roof.
VALVE_SEAT_Z = ROOF_Z
INTAKE_D, EXHAUST_D = 39.0, 33.0
INTAKE_DX, EXHAUST_DX = -19.5, 22.5       # from the cylinder axis, along X
VALVE_STEM_D = 6.0
VALVE_L = 105.0                           # head face to stem tip
BUCKET_D, BUCKET_H = 34.0, 26.0
BUCKET_CROWN = 3.0                        # stem tip to bucket top
CAM_BASE_R = 17.0
CAM_LOBE_W = 14.0
CAM_SHAFT_R = 13.0
CAM_Z = VALVE_SEAT_Z + VALVE_L + BUCKET_CROWN + CAM_BASE_R
HEAD_TOP_Z = VALVE_SEAT_Z + VALVE_L - BUCKET_H + BUCKET_CROWN + 14.0  # bucket guides end here
SPARK_PLUG_X = 2.75                       # from the cylinder axis: gap between valves
SPARK_PLUG_Y = 26.0                       # beside the valves, thread M10
SPARK_PLUG_D = 10.0

FLYWHEEL_D, FLYWHEEL_W = 270.0, 28.0
FLYWHEEL_X = BLOCK_X[1] + 12.0 + FLYWHEEL_W / 2

# toothed belt (8 mm round-tooth type)
BELT_PITCH = 8.0
BELT_W = 22.0
BELT_X = BLOCK_X[0] - 24.0
BELT_PLD = 0.686                          # pitch line above the pulley tooth tips
BELT_BACK = 2.2                           # pitch line to the smooth back
BELT_TOOTH_H = 3.4
CRANK_TEETH, CAM_TEETH = 22, 44
CRANK_PULLEY_R = CRANK_TEETH * BELT_PITCH / (2 * np.pi)   # pitch radii
CAM_PULLEY_R = CAM_TEETH * BELT_PITCH / (2 * np.pi)
TENSIONER_R = 24.0                        # smooth roller on the belt's back
TENSIONER_Z = 165.0                       # its y comes from belt_geometry()

# ----------------------------------------------------------------- cycle timing
FIRING_ORDER = (1, 3, 4, 2)
FIRE_OFFSET = np.array([0.0, 540.0, 180.0, 360.0])   # deg, by cylinder index
STROKE_NAMES = ("power", "exhaust", "intake", "compression")
# local cycle angles: 0 firing TDC, 180 BDC, 360 gas-exchange TDC, 540 BDC
EVO, EVC = 130.0, 375.0                   # 50 before BDC, 15 after TDC
IVO, IVC = 345.0, 590.0                   # 15 before TDC, 50 after BDC
INTAKE_LIFT, EXHAUST_LIFT = 9.0, 8.5
SPARK = -20.0                             # 20 deg before firing TDC
BURN_START, BURN_DURATION = -18.0, 52.0


def _offset(cyl):
    return FIRE_OFFSET[np.asarray(cyl, dtype=int)]


def local_angle(theta, cyl=0):
    """This cylinder's own cycle angle, 0..720 (0 = its firing TDC)."""
    return np.mod(np.asarray(theta, float) - _offset(cyl), 720.0)


def stroke_index(theta, cyl=0):
    """0 power, 1 exhaust, 2 intake, 3 compression (index into STROKE_NAMES)."""
    return np.minimum((local_angle(theta, cyl) // 180).astype(int), 3)


def power_cylinder(theta):
    """Index 0..3 of the cylinder that is on its power stroke."""
    slot = np.floor(np.mod(theta, 720.0) / 180.0).astype(int) % 4
    return (np.array(FIRING_ORDER) - 1)[slot]


# -------------------------------------------------------------- crank mechanism
def crank_angle(theta, cyl=0):
    """Angle of this crank throw from straight up (deg). cyl 0 = crank rotation."""
    return np.asarray(theta, float) - _offset(cyl)


def crank_pin(theta, cyl=0):
    """(y, z) of the crank pin centre."""
    a = np.radians(crank_angle(theta, cyl))
    return -CRANK_R * np.sin(a), CRANK_R * np.cos(a)


def piston_pin_z(theta, cyl=0):
    a = np.radians(crank_angle(theta, cyl))
    return CRANK_R * np.cos(a) + np.sqrt(ROD_L**2 - (CRANK_R * np.sin(a))**2)


def piston_crown_z(theta, cyl=0):
    return piston_pin_z(theta, cyl) + PISTON_COMP_H


def rod_angle(theta, cyl=0):
    """Rotation about +X (deg) of a rod modelled upright, big end at its origin."""
    a = np.radians(crank_angle(theta, cyl))
    return -np.degrees(np.arcsin(CRANK_R * np.sin(a) / ROD_L))


def dz_dphi(theta, cyl=0):
    """Piston travel per radian of crank (mm/rad)."""
    a = np.radians(crank_angle(theta, cyl))
    s, c = np.sin(a), np.cos(a)
    return -CRANK_R * s - CRANK_R**2 * s * c / np.sqrt(ROD_L**2 - (CRANK_R * s)**2)


def d2z_dphi2(theta, cyl=0):
    a = np.radians(crank_angle(theta, cyl))
    s, c = np.sin(a), np.cos(a)
    q = np.sqrt(ROD_L**2 - (CRANK_R * s)**2)
    return (-CRANK_R * c - CRANK_R**2 * (c * c - s * s) / q
            - CRANK_R**4 * (s * c)**2 / q**3)


def volume_cc(theta, cyl=0):
    return np.pi / 4 * BORE**2 * (ROOF_Z - piston_crown_z(theta, cyl)) / 1000.0


# ---------------------------------------------------------------- cams & valves
# lift(x) = 1 - K x^2 + sum c_i x^e_i, x = -1..1 over the open period. The c_i
# make lift, velocity and acceleration all zero at the ends (dwell on base circle).
_K = 1.35
_E = np.array([4.0, 14.0, 24.0])
_C = np.linalg.solve([_E**0, _E, _E * (_E - 1)], [_K - 1, 2 * _K, 2 * _K])
VALVES = {
    "intake": dict(open=IVO, close=IVC, lift=INTAKE_LIFT, dx=INTAKE_DX, d=INTAKE_D),
    "exhaust": dict(open=EVO, close=EVC, lift=EXHAUST_LIFT, dx=EXHAUST_DX, d=EXHAUST_D),
}


def _shape(x):
    """Unit lift and its first two derivatives in x."""
    x = np.clip(np.abs(x), 0, 1)[..., None]
    L = 1 - _K * x[..., 0]**2 + (_C * x**_E).sum(-1)
    d1 = -2 * _K * x[..., 0] + (_C * _E * x**(_E - 1)).sum(-1)
    d2 = -2 * _K + (_C * _E * (_E - 1) * x**(_E - 2)).sum(-1)
    return np.maximum(L, 0), d1, d2


def valve_lift(theta, cyl=0, which="intake"):
    """Downward valve (and bucket) travel in mm, 0 when closed."""
    v = VALVES[which]
    mid, half = (v["open"] + v["close"]) / 2, (v["close"] - v["open"]) / 2
    d = np.mod(np.asarray(theta, float) - _offset(cyl) - mid + 360, 720) - 360
    return v["lift"] * _shape(d / half)[0]


def valve_x(cyl, which):
    return CYL_X[np.asarray(cyl, dtype=int)] + VALVES[which]["dx"]


def bucket_top_z(theta, cyl=0, which="intake"):
    return CAM_Z - CAM_BASE_R - valve_lift(theta, cyl, which)


def cam_angle(theta):
    """Camshaft (and cam pulley) rotation about +X, deg: half crank speed."""
    return np.asarray(theta, float) / 2


def _support(beta_deg, which):
    """Support function H and derivatives of the lobe, nose at beta = 0."""
    v = VALVES[which]
    half = (v["close"] - v["open"]) / 4                 # in cam degrees
    b = np.mod(np.asarray(beta_deg, float) + 180, 360) - 180
    L, d1, d2 = _shape(b / half)
    inside = np.abs(b) < half
    w = np.radians(half)
    return (CAM_BASE_R + v["lift"] * L,
            np.where(inside, np.sign(b) * v["lift"] * d1 / w, 0.0),
            np.where(inside, v["lift"] * d2 / w**2, 0.0))


def lobe_outline(which="intake", n=360):
    """(n, 2) closed outline (y, z) of the lobe, nose at +Z, counter-clockwise in (y, z).

    It is the envelope of the flat bucket face, so turning it by
    lobe_rotation() keeps it exactly touching the bucket.
    """
    b = np.arange(n) * 360.0 / n
    H, H1, _ = _support(b, which)
    s, c = np.sin(np.radians(b)), np.cos(np.radians(b))
    return np.stack([-H * s - H1 * c, H * c - H1 * s], axis=1)


def lobe_curvature_radius(which="intake", n=3600):
    H, _, H2 = _support(np.arange(n) * 360.0 / n, which)
    return H + H2


def lobe_phase(cyl=0, which="intake"):
    """Fixed angle (deg about +X) of a lobe's nose on the camshaft at theta = 0."""
    v = VALVES[which]
    peak = (v["open"] + v["close"]) / 2 + _offset(cyl)
    return np.mod(180.0 - peak / 2, 360.0)


def lobe_rotation(theta, cyl=0, which="intake"):
    """World rotation about +X (deg) of the nose-up outline."""
    return cam_angle(theta) + lobe_phase(cyl, which)


def lobe_contact(theta, cyl=0, which="intake"):
    """(y, z) of the point where the lobe touches the bucket."""
    _, H1, _ = _support(180.0 - lobe_rotation(theta, cyl, which), which)
    return H1, bucket_top_z(theta, cyl, which)


def valve_piston_clearance(theta, cyl=0, which="intake"):
    """Gap (mm) between the valve face and the flat piston crown."""
    return VALVE_SEAT_Z - valve_lift(theta, cyl, which) - piston_crown_z(theta, cyl)


# --------------------------------------------------------------------- the gas
# Single zone, full load, heat loss evaluated at MODEL_RPM.
MODEL_RPM = 3000.0
P_ATM = 1.013                             # bar
R_GAS = 287.0                             # J/kg/K
GAMMA_FRESH, GAMMA_BURNT = 1.35, 1.27
T_START = 345.0                           # K, trapped charge at intake closing
T_WALL = 450.0                            # K, mean inner surface
Q_CHARGE = 2.15e6                         # J per kg of trapped mix. 44 MJ/kg fuel at 14.7:1 less
#   leftovers is about 2.5; cut to stand in for dissociation and rising heat capacity,
#   which a constant-gamma model leaves out and which would overstate temperature.
H_WALL = 900.0                            # W/m2/K, mean gas-to-wall coefficient
RESIDUAL = 0.06                           # burnt share left in the fresh charge
GLOW_WIDTH = 30.0                         # crank deg a freshly burnt parcel counts as "burning"


def _wiebe(local):
    x = np.clip((np.asarray(local, float) - BURN_START) / BURN_DURATION, 0, 1)
    return (1 - np.exp(-5 * x**3)) / (1 - np.exp(-5.0))


@lru_cache(maxsize=16)
def cycle(evo=EVO, spark=True):
    """One cylinder's cycle table on local angles -180..540 (deg).

    Returns dict of arrays: a, p (bar), T (K), V (cc). evo can be moved to see
    what an exhaust valve opened too early costs; spark=False gives motoring.
    """
    a = np.arange(-180.0, 540.01, 0.25)
    V = volume_cc(a) * 1e-6
    x = _wiebe(a) if spark else np.zeros_like(a)
    area = np.pi / 4 * (BORE / 1e3)**2 * 2 + np.pi * BORE / 1e3 * V / (np.pi / 4 * (BORE / 1e3)**2)
    dt = 0.25 / (6 * MODEL_RPM)
    p, T = np.empty_like(a), np.empty_like(a)
    i0 = int(round((IVC - 720 + 180) / 0.25))
    p[:i0 + 1] = np.linspace(0.93, 1.02, i0 + 1) * 1e5
    T[:i0 + 1] = T_START
    m = p[i0] * V[i0] / (R_GAS * T_START)
    i1 = int(round((evo + 180) / 0.25))
    for i in range(i0, i1):               # closed: first law, dU = dQ - dQw - p dV
        g = GAMMA_FRESH + (GAMMA_BURNT - GAMMA_FRESH) * x[i]
        dQ = m * Q_CHARGE * (x[i + 1] - x[i]) - H_WALL * area[i] * (T[i] - T_WALL) * dt
        pm = p[i] * (V[i] / V[i + 1])**g
        p[i + 1] = pm + (g - 1) * dQ / V[i + 1]
        T[i + 1] = p[i + 1] * V[i + 1] / (m * R_GAS)
    for i in range(i1, len(a) - 1):       # open: pressure relaxes to the port pressure
        ang = a[i]
        g = GAMMA_FRESH + (GAMMA_BURNT - GAMMA_FRESH) * x[i]
        if ang < 360:
            target, tau = 1.06e5, 8.0
            flow = 1.0 if ang > evo + 100 else min(1.0, float(
                valve_lift(ang - evo + EVO, 0, "exhaust")) / 4)
        else:
            target, tau, flow = 0.93e5, 5.0, 1.0
        # volume change and any late burning, then flow through the open valve
        p1 = p[i] * (V[i] / V[i + 1])**g
        here = p[i] * V[i] / (R_GAS * T[i])                  # kg still in the cylinder
        p1 += (g - 1) * min(here, m) * Q_CHARGE * (x[i + 1] - x[i]) / V[i + 1]
        T1 = T[i] * p1 * V[i + 1] / (p[i] * V[i])
        p[i + 1] = p1 + (target - p1) * (1 - np.exp(-flow * 0.25 / tau))
        if ang < 360:                     # what stays behind expands
            T[i + 1] = T1 * (p[i + 1] / p1)**((g - 1) / g)
        else:                             # fresh mix dilutes the leftovers
            T[i + 1] = T_START + (T[i] - T_START) * (V[i] / V[i + 1])**1.6 if ang < 540 else T[i]
    p[:i0 + 1] = np.linspace(p[-1], p[i0], i0 + 1)
    return dict(a=a, p=p / 1e5, T=T, V=V * 1e6, mass_kg=m)


def _lookup(theta, cyl, key):
    a = local_angle(theta, cyl)
    a = np.where(a >= 540, a - 720, a)
    c = cycle()
    return np.interp(a, c["a"], c[key])


def burnt_mass_fraction(theta, cyl=0):
    """Wiebe share of this cycle's charge that has burnt; 0 before, 1 until the next intake ends."""
    a = local_angle(theta, cyl)
    return np.where(a >= 540, _wiebe(a - 720), np.where(a < 360, _wiebe(a), 0.0))


def pressure(theta, cyl=0):
    """Absolute cylinder pressure, bar."""
    return _lookup(theta, cyl, "p")


def temperature(theta, cyl=0):
    """Mean gas temperature, K."""
    return _lookup(theta, cyl, "T")


def gas_state(theta, cyl=0):
    """Dict for drawing the gas: fresh, burning, burnt (shares, sum 1), glow 0..1,
    x_burnt, p (bar), T (K), kind (0 fresh, 1 burning, 2 burnt).

    "burning" is what burnt within the last GLOW_WIDTH degrees; glow follows
    gas temperature and lasts longer through the power stroke.
    """
    a = local_angle(theta, cyl)
    s = np.where(a >= 540, a - 720, a)
    x = _wiebe(s)
    burning = (x - _wiebe(s - GLOW_WIDTH)) * (1 - RESIDUAL)
    fresh_c = (1 - x) * (1 - RESIDUAL)
    # intake: leftovers fill the clearance volume at first, then cool and shrink
    u = np.clip((a - 360) / 180, 0, 1)
    old = np.clip(volume_cc(360.0) / volume_cc(a), 0, 1)
    old = old * (1 - u) + RESIDUAL * u
    intake = (a >= 360) & (a < 540)
    fresh = np.where(intake, 1 - old, np.where(s < 360, fresh_c, 0.0))
    burning = np.where(intake, 0.0, burning)
    burnt = 1 - fresh - burning
    T = temperature(theta, cyl)
    lit = np.where(intake | (s < BURN_START), 0.0, 1.0)
    return dict(fresh=fresh, burning=burning, burnt=burnt, x_burnt=np.where(intake, 0.0, x),
                p=pressure(theta, cyl), T=T, glow=lit * np.clip((T - 1300) / 1200, 0, 1),
                kind=np.argmax(np.stack([fresh, burning, burnt]), axis=0))


# --------------------------------------------------------------------- torque
M_RECIP = 0.55                            # kg, piston + pin + rings + rod's upper third
PISTON_AREA_M2 = np.pi / 4 * (BORE / 1e3)**2


def gas_torque(theta, cyl=0):
    """Nm on the crank from gas pressure of one cylinder."""
    F = (pressure(theta, cyl) - P_ATM) * 1e5 * PISTON_AREA_M2
    return -F * dz_dphi(theta, cyl) / 1e3


def inertia_torque(theta, cyl=0, rpm=MODEL_RPM):
    """Nm on the crank from accelerating one piston, at steady speed."""
    w = rpm * 2 * np.pi / 60
    return -M_RECIP * w**2 * d2z_dphi2(theta, cyl) * dz_dphi(theta, cyl) / 1e6


def torque(theta, cyl=0, rpm=MODEL_RPM):
    return gas_torque(theta, cyl) + inertia_torque(theta, cyl, rpm)


def total_torque(theta, rpm=MODEL_RPM):
    """Nm, all four cylinders, before friction."""
    return sum(torque(theta, c, rpm) for c in range(N_CYL))


# ------------------------------------------------------------------------ belt
def _belt_segments(ty):
    """Pitch-line pieces around crank, tensioner (on the back) and cam, in (y, z)."""
    C = np.array([[0.0, 0.0], [ty, TENSIONER_Z], [0.0, CAM_Z]])
    r = np.array([CRANK_PULLEY_R, -(TENSIONER_R + BELT_BACK), CAM_PULLEY_R])
    ang = []
    for i in range(3):
        D = C[(i + 1) % 3] - C[i]
        ang.append(np.arctan2(D[1], D[0]) + np.arcsin((r[i] - r[(i + 1) % 3]) / np.hypot(*D)))
    segs = []
    for i in range(3):                    # arc on wheel i, then the straight run to i+1
        a0, a1 = ang[i - 1], ang[i]
        turn = np.mod(a1 - a0, 2 * np.pi) if r[i] > 0 else -np.mod(a0 - a1, 2 * np.pi)
        segs.append(("arc", C[i], r[i], a0, turn))
        n0, n1 = (np.array([np.sin(ang[i]), -np.cos(ang[i])]) for _ in range(2))
        segs.append(("line", C[i] + r[i] * n0, C[(i + 1) % 3] + r[(i + 1) % 3] * n1))
    lengths = [abs(s[2] * s[4]) if s[0] == "arc" else float(np.hypot(*(s[2] - s[1]))) for s in segs]
    return segs, np.array(lengths)


@lru_cache(maxsize=1)
def belt_geometry():
    """Tensioner position that gives the belt a whole number of teeth.

    Returns dict: tensioner (y, z), teeth, length, segs, lengths,
    crank_wrap / cam_wrap (deg).
    """
    ys = np.linspace(56.0, 24.0, 321)     # roller pushed inwards
    Ls = np.array([_belt_segments(y)[1].sum() for y in ys]) / BELT_PITCH
    teeth = int(np.ceil(Ls[np.argmin(np.abs(ys - 50.0))]))
    f = Ls - teeth
    k = np.flatnonzero(np.sign(f[:-1]) != np.sign(f[1:]))[0]
    lo, hi = ys[k], ys[k + 1]
    flo = f[k]
    for _ in range(60):
        mid = (lo + hi) / 2
        fm = _belt_segments(mid)[1].sum() / BELT_PITCH - teeth
        if np.sign(fm) == np.sign(flo):
            lo = mid
        else:
            hi = mid
    segs, lengths = _belt_segments(lo)
    return dict(tensioner=(lo, TENSIONER_Z), teeth=teeth, length=teeth * BELT_PITCH,
                segs=segs, lengths=lengths,
                crank_wrap=np.degrees(segs[0][4]), cam_wrap=np.degrees(segs[4][4]))


def belt_point(s):
    """Pitch-line point at arc length s (mm): (y, z, ty, tz), with unit travel direction."""
    g = belt_geometry()
    s = np.mod(np.asarray(s, float), g["length"])
    out = np.zeros(s.shape + (4,))
    start = 0.0
    for i, (seg, L) in enumerate(zip(g["segs"], g["lengths"])):
        m = (s >= start - 1e-9) & ((s < start + L) | (i == 5))
        u = s[m] - start
        if seg[0] == "arc":
            _, C, r, a0, _ = seg
            t = a0 + u / r
            out[m] = np.stack([C[0] + r * np.sin(t), C[1] - r * np.cos(t), np.cos(t), np.sin(t)], -1)
        else:
            d = (seg[2] - seg[1]) / L
            out[m] = np.concatenate([seg[1] + u[:, None] * d, np.broadcast_to(d, (len(u), 2))], -1)
        start += L
    return out


def belt_path(n=600):
    """(n, 2) closed polyline (y, z) of the belt pitch line, evenly spaced."""
    return belt_point(np.arange(n) * belt_geometry()["length"] / n)[:, :2]


def belt_travel(theta):
    """Belt movement (mm) along the path for crank angle theta."""
    return np.radians(np.asarray(theta, float)) * CRANK_PULLEY_R


def belt_teeth(theta):
    """(teeth, 4): (y, z, ty, tz) of each belt tooth. Teeth point to the LEFT of travel
    (-tz, ty), i.e. inwards."""
    g = belt_geometry()
    return belt_point(np.arange(g["teeth"]) * BELT_PITCH + belt_travel(theta))


def pulley_groove_angle(which="crank"):
    """Angle (deg about +X from straight up) of one pulley groove at theta = 0.
    The others follow every 360/teeth; add crank or cam rotation."""
    g = belt_geometry()
    i, n = (0, CRANK_TEETH) if which == "crank" else (4, CAM_TEETH)
    seg, start = g["segs"][i], g["lengths"][:i].sum()
    s = np.ceil(start / BELT_PITCH) * BELT_PITCH      # first tooth on this pulley
    pos = np.degrees(seg[3] + (s - start) / seg[2]) - 90   # polar angle in (y, z)
    return np.mod(pos - 90, 360.0 / n)
