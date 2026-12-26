#!/usr/bin/env python3
"""Generic two-spool high-bypass turbofan: 1D cycle -> velocity triangles -> geometry.
Run: python3 src/engine.py   -> writes src/engine.json (every key is explained in its "docs" block).
Import: load(), blade_mesh(row, n_chord, n_span), place(verts, row, k, angle), sample(path, key, x).

FRAME. x = engine axis, inlet to exhaust. y = r cos(th), z = r sin(th). +th is right-handed about +x,
which is CLOCKWISE when you stand in front of the engine and look into the intake.
Every blade angle is measured from the axis, positive when it leans toward +th going aft.
BOTH spools turn toward +th (clockwise from the front).
"""
import json, math, os
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.optimize import brentq

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "engine.json")
R = 287.0
D2R = math.pi / 180

# ---------------------------------------------------------------- design choices
T0, P0 = 288.15, 101325.0          # sea level, standing still, take-off power
M_FAN, BPR = 550.0, 10.0           # kg/s through the fan; bypass ratio
FPR, OPR, T4 = 1.50, 40.0, 1900.0  # bypass fan pressure ratio; overall pressure ratio; burner exit K
E_FAN, E_C, E_T = 0.91, 0.90, 0.90 # polytropic efficiencies
W_LP, W_HP = 440.0, 1620.0         # rad/s
COOL_V, COOL_B = 0.08, 0.06        # share of core air cooling the first turbine vane / rotor
BURN_DP, LHV, ETA_B, ETA_M = 0.04, 43.1e6, 0.995, 0.995
TUBE_R, TUBE_T = 0.345, 0.006      # core tube: inner radius, wall thickness
N_HPC = 7

# ---------------------------------------------------------------- gas properties
def cp_air(T):
    T = np.minimum(T, 1200.0)
    return R*(3.653 - 1.337e-3*T + 3.294e-6*T**2 - 1.913e-9*T**3 + 0.2763e-12*T**4)
def cp_gas(T): return 1120 + 0.158*(T - 900)
_TT = np.linspace(200, 2400, 4401)
def _tab(cp):
    c = cp(_TT); d = _TT[1]-_TT[0]
    h = np.concatenate([[0], np.cumsum((c[1:]+c[:-1])/2*d)])
    s = np.concatenate([[0], np.cumsum((c[1:]/_TT[1:]+c[:-1]/_TT[:-1])/2*d)])
    return h - np.interp(298.15, _TT, h), s
HA, SA = _tab(cp_air); HG, SG = _tab(cp_gas)
def h_(T, g=0): return float(np.interp(T, _TT, HG if g else HA))
def Th(h, g=0): return float(np.interp(h, HG if g else HA, _TT))
def s_(T, g=0): return float(np.interp(T, _TT, SG if g else SA))
def Ts(s, g=0): return float(np.interp(s, SG if g else SA, _TT))
def compress_PR(Ta, Tb, e): return math.exp(e*(s_(Tb)-s_(Ta))/R)
def compress_T(Ta, pr, e): return Ts(s_(Ta)+R*math.log(pr)/e)
def expand_PR(Ta, Tb, e): return math.exp((s_(Tb, 1)-s_(Ta, 1))/(e*R))   # p_out/p_in
def static(Tt, pt, V, g=0):
    T = Th(h_(Tt, g) - V*V/2, g)
    p = pt*math.exp((s_(T, g)-s_(Tt, g))/R)
    return T, p, p/(R*T)
def sound(T, g=0):
    c = float((cp_gas if g else cp_air)(T)); return math.sqrt(c/(c-R)*R*T)

# ---------------------------------------------------------------- cycle
mcore = M_FAN/(1+BPR); mbyp = M_FAN - mcore
dh_fan_byp = h_(compress_T(T0, FPR, E_FAN)) - h_(T0)
DH_FAN_CORE, DH_BOOST = 21e3, 15e3
T13 = Th(h_(T0)+dh_fan_byp)
T21 = Th(h_(T0)+DH_FAN_CORE); p21 = P0*compress_PR(T0, T21, E_FAN)
T25 = Th(h_(T21)+DH_BOOST);   p25 = p21*compress_PR(T21, T25, E_C)
p3 = OPR*P0; T3 = compress_T(T25, p3/p25, E_C)
DH_HPC = h_(T3)-h_(T25)
mb = mcore*(1-COOL_V-COOL_B)
f_ = (h_(T4, 1)-h_(T3))/(ETA_B*LHV-h_(T4, 1)); mf = f_*mb
m4 = mb+mf; p4 = p3*(1-BURN_DP)
m41 = m4+COOL_V*mcore; T41 = Th((m4*h_(T4, 1)+COOL_V*mcore*h_(T3))/m41, 1)
P_HPC = mcore*DH_HPC
dh_hpt = P_HPC/ETA_M/m41
T44 = Th(h_(T41, 1)-dh_hpt, 1); p45 = p4*0.985*expand_PR(T41, T44, E_T)
m45 = m41+COOL_B*mcore; T45 = Th((m41*h_(T44, 1)+COOL_B*mcore*h_(T3))/m45, 1)
P_FAN = mbyp*dh_fan_byp + mcore*DH_FAN_CORE; P_BOOST = mcore*DH_BOOST
dh_lpt = (P_FAN+P_BOOST)/ETA_M/m45
T5 = Th(h_(T45, 1)-dh_lpt, 1); p5 = p45*0.99*expand_PR(T45, T5, E_T)
def nozzle(Tt, pt, m, g):
    pt = pt*0.99
    T = Ts(s_(Tt, g)+R*math.log(P0/pt), g); V = math.sqrt(2*(h_(Tt, g)-h_(T, g)))
    assert V < sound(T, g), "nozzle would choke"
    rho = P0/(R*T); return V, T, m/(rho*V)
V9, T9, A9 = nozzle(T5, p5, m45, 1)
V19, T19, A19 = nozzle(T13, P0*FPR*0.985, mbyp, 0)
F_core, F_byp = m45*V9, mbyp*V19

# ---------------------------------------------------------------- rows: stations then triangles
def psi_split(psi, last=False):
    return (psi-0.25, -0.25) if last else ((psi+1)/2, -(psi-1)/2)
ROWS = []
def row(name, spool, kind, count, **k):
    ROWS.append(dict(name=name, spool=spool, kind=kind, count=count, **k))
# station: (Tt, pt, m, gas, Cx target, radius spec) ; radius spec = ('t',tip) or ('m',mean)
sta = {}
def solve_r(st, rcth):
    Tt, pt, m, g, Cx, (kind, rv) = st
    def area(rm): return m/(static(Tt, pt, math.hypot(Cx, rcth/rm), g)[2]*Cx)
    if kind == 'm':
        A = area(rv); h = A/(2*math.pi*rv); return rv-h/2, rv+h/2
    rh = rv*0.8
    for _ in range(60): rh = math.sqrt(rv*rv-area((rh+rv)/2)/math.pi)
    return rh, rv
def add(name, spool, kind, count, s1, s2, K1, K2, chord=None, sol=None, ax=None, tc=0.06, gap=None, **k):
    """s1,s2 = LE/TE stations; K1,K2 = r*c_theta (free vortex) at LE/TE."""
    r1, r2 = solve_r(s1, K1), solve_r(s2, K2)
    row(name, spool, kind, count, s1=s1, s2=s2, K1=K1, K2=K2, r1=r1, r2=r2, chord=chord, sol=sol, ax=ax,
        tc=tc, gap=gap, **k)
OM = dict(LP=W_LP, HP=W_HP, static=0.0)

pf = P0*compress_PR(T0, Th(h_(T0)+DH_FAN_CORE), E_FAN)
# core side after the fan: swirl at the core streamlines (r_mean 0.375)
KF = DH_FAN_CORE/W_LP
S0a = (T21, p21, mcore, 0, 165, ('m', 0.385)); S0b = (T21, p21*.995, mcore, 0, 168, ('m', 0.395))
add("core inlet stator", "static", "LPC stator", 40, S0a, S0b, KF, 0, sol=1.3, tc=.07)
B1 = S0b; B2 = (T25, p25, mcore, 0, 165, ('m', 0.400))
add("booster rotor", "LP", "LPC rotor", 38, (T21, p21, mcore, 0, 168, ('m', 0.398)), B2, 0, DH_BOOST/W_LP, sol=1.3, tc=.06)
add("booster stator", "static", "LPC stator", 44, B2, (T25, p25, mcore, 0, 160, ('m', 0.396)), DH_BOOST/W_LP, 0, sol=1.3, tc=.07)
# HPC: equal work coefficient at the local mean radius
tips = [0.3435, 0.3385] + list(np.linspace(0.3300, 0.2515, 2*N_HPC-1))   # wall radius: R1in,R1out,S1out,R2out...
cxs = np.linspace(180, 118, 2*N_HPC+1); shape = np.linspace(.74, 1.26, N_HPC)   # front rows, where the metal moves fastest, are loaded less
hpc_n = [(26, 34), (30, 38), (34, 42), (36, 44), (40, 46), (42, 48), (44, 50)]
psi = 0.42
for _ in range(40):                      # iterate psi so that the stage works add up to DH_HPC
    T, p = T25, p25; recs = []; tot = 0
    for i in range(N_HPC):
        a = (T, p, mcore, 0, cxs[2*i], ('t', tips[2*i]))
        rh, rt = solve_r(a, 0); rm = (rh+rt)/2
        dh = psi*shape[i]*(W_HP*rm)**2; tot += dh
        T2 = Th(h_(T)+dh); p2 = p*compress_PR(T, T2, E_C)
        b = (T2, p2, mcore, 0, cxs[2*i+1], ('t', tips[2*i+1]))
        c = (T2, p2, mcore, 0, cxs[2*i+2], ('t', tips[2*i+2]))
        recs.append((a, b, c, dh, p2/p)); T, p = T2, p2
    psi *= DH_HPC/tot
PSI_HPC = psi
# smooth the drum: fit one gentle curve through the hub radii, then let the axial speed follow from continuity
def with_hub(st, K, rh):
    rt = st[5][1]; A = math.pi*(rt*rt-rh*rh); ct = K/((rh+rt)/2)
    cx = brentq(lambda c: static(st[0], st[1], math.hypot(c, ct), 0)[2]*c*A-mcore, 40, 290); return st[:4]+(cx,)+st[5:]
seq = [(recs[0][0], 0)]
for a, b, c, dh, pr in recs: seq += [(b, dh/W_HP), (c, 0)]
raw = [solve_r(st, K)[0] for st, K in seq]; ii = np.arange(len(raw)); fit = np.polyval(np.polyfit(ii, raw, 3), ii)
seq = [with_hub(st, K, rh) for (st, K), rh in zip(seq, fit)]
recs = [(seq[2*i], seq[2*i+1], seq[2*i+2], recs[i][3], recs[i][4]) for i in range(N_HPC)]
for i, (a, b, c, dh, pr) in enumerate(recs):
    add(f"HPC rotor {i+1}", "HP", "HPC rotor", hpc_n[i][0], a, b, 0, dh/W_HP, sol=1.25, tc=.055, stage_pr=pr, work=dh)
    add(f"HPC stator {i+1}", "static", "HPC stator", hpc_n[i][1], b, c, dh/W_HP, 0, sol=1.25, tc=.07)
# HPT
RMT = 0.3215; U = W_HP*RMT; psi_t = dh_hpt/U**2; a_, b_ = psi_split(psi_t); K2, K3 = a_*U*RMT, b_*U*RMT
HV1 = (T4, p4, m4, 1, 150, ('m', RMT)); HV2 = (T41, p4*.985, m41, 1, 300, ('m', RMT)); HR2 = (T44, p45, m41, 1, 330, ('m', RMT))
add("HPT nozzle vane", "static", "HPT nozzle vane", 26, HV1, HV2, 0, K2, ax=.044, tc=.16, gap=.004)
add("HPT rotor", "HP", "HPT rotor", 44, (T41, p4*.985, m41, 1, 300, ('m', RMT)), HR2, K2, K3, ax=.038, tc=.17, gap=.010, work=dh_hpt)
# LPT
rms = [0.500, 0.555, 0.600]; su = sum(r*r for r in rms); psi_l = dh_lpt/(W_LP**2*su); K = K3; Tt, pt = T45, p45*.99
for i, rm in enumerate(rms):
    U = W_LP*rm; a_, b_ = psi_split(psi_l, i == 2); Ka, Kb = a_*U*rm, b_*U*rm; dh = psi_l*U*U
    T2 = Th(h_(Tt, 1)-dh, 1); p2 = pt*expand_PR(Tt, T2, E_T); cx = 205+12*i; r0 = rm-.022
    add(f"LPT nozzle vane {i+1}", "static", "LPT nozzle vane", [44, 46, 48][i], (Tt, pt, m45, 1, cx-15, ('m', r0)),
        (Tt, pt, m45, 1, cx, ('m', rm-.006)), K, Ka, ax=.062+.003*i, tc=.11, gap=None if i else 0)
    add(f"LPT rotor {i+1}", "LP", "LPT rotor", [50, 52, 54][i], (Tt, pt, m45, 1, cx, ('m', rm-.003)),
        (T2, p2, m45, 1, cx+6, ('m', rm+.008)), Ka, Kb, ax=.054+.004*i, tc=.10, work=dh)
    K, Tt, pt = Kb, T2, p2
add("turbine exit strut", "static", "LPT outlet vane", 14, (Tt, pt, m45, 1, 230, ('m', .606)), (Tt, pt, m45, 1, 235, ('m', .596)),
    K, 0, ax=.085, tc=.12, gap=.018)

SPAN = [0, .25, .5, .75, 1]; SNAME = ["hub", "q1", "mid", "q3", "tip"]
CLR = 0.0015
def camber(k1, k2, p, n=81):
    s = np.linspace(0, 1, n); k = (k1+(k2-k1)*s**p)*D2R; sm = (k[1:]+k[:-1])/2; ds = 1/(n-1)
    return np.r_[0, np.cumsum(np.cos(sm))*ds], np.r_[0, np.cumsum(np.sin(sm))*ds], k
def make_sections(rw):
    turb = "PT" in rw["kind"]; w = OM[rw["spool"]]; pexp = 0.85 if turb else 1.0
    g1 = rw["s1"][3]; secs = []
    for sp in SPAN:
        ra = rw["r1"][0]+sp*(rw["r1"][1]-rw["r1"][0]); rb = rw["r2"][0]+sp*(rw["r2"][1]-rw["r2"][0])
        k1 = math.degrees(math.atan2(rw["K1"]/ra-w*ra, rw["s1"][4])); k2 = math.degrees(math.atan2(rw["K2"]/rb-w*rb, rw["s2"][4]))
        cx, ct, _ = camber(k1, k2, pexp); L = math.hypot(cx[-1], ct[-1]); rm = (ra+rb)/2
        stag = math.degrees(math.atan2(ct[-1], cx[-1]))
        if rw["ax"]: ch = rw["ax"]/math.cos(stag*D2R)
        else: ch = rw["sol"]*2*math.pi*(rw["r1"][0]+rw["r1"][1])/2/rw["count"]
        tc = rw["tc"]*(1.25-.5*sp)
        secs.append(dict(span=sp, r_le=ra, r_te=rb, chord=ch, stagger=stag, metal_in=k1, metal_out=k2, camber=k2-k1,
                         t_c=tc, axial_chord=ch*math.cos(stag*D2R), solidity=ch*rw["count"]/(2*math.pi*rm)))
    return secs
for rw in ROWS: rw["sections"] = make_sections(rw); rw["pexp"] = .85 if "PT" in rw["kind"] else 1.0

# Fan and bypass outlet vanes (not free vortex: hub does less work)
FAN_TIP_WALL, FAN_CLR = 1.0, 0.004
R_SPLIT = 0.452
def fan_dh(r):    # work vs radius: limited near the hub, constant outboard
    lo = min(0.92*(W_LP*r)**2, DH_FAN_CORE*1.12)
    s = min(max((r-0.40)/0.16, 0), 1); s = s*s*(3-2*s); return lo+(dh_fan_byp*1.004-lo)*s
def special(name, spool, kind, count, r1, r2, fk1, fk2, chord, tc, gap):
    secs = []
    for i, sp in enumerate(SPAN):
        ra = r1[0]+sp*(r1[1]-r1[0]); rb = r2[0]+sp*(r2[1]-r2[0]); k1, k2 = fk1(ra), fk2(rb)
        cx, ct, _ = camber(k1, k2, 1.0); stag = math.degrees(math.atan2(ct[-1], cx[-1])); ch = chord[0]+(chord[1]-chord[0])*sp**.7
        secs.append(dict(span=sp, r_le=ra, r_te=rb, chord=ch, stagger=stag, metal_in=k1, metal_out=k2, camber=k2-k1, t_c=tc[0]+(tc[1]-tc[0])*sp,
                         axial_chord=ch*math.cos(stag*D2R), solidity=ch*count/(math.pi*(ra+rb))))
    return dict(name=name, spool=spool, kind=kind, count=count, r1=r1, r2=r2, sections=secs, pexp=1.0, gap=gap)
CXF1, CXF2, CXO = 180., 148., 144.
at = lambda y, x: math.degrees(math.atan2(y, x))
FAN = special("fan", "LP", "fan", 20, (.300, 1.0), (.338, 1.0), lambda r: at(-W_LP*r, CXF1),
              lambda r: at(fan_dh(r)/(W_LP*r)-W_LP*r, CXF2), (.20, .33), (.10, .025), None)
OGV = special("fan outlet guide vane", "static", "OGV", 36, (.500, 1.012), (.520, 1.018),
              lambda r: at(fan_dh(r)/(W_LP*r), CXO), lambda r: 0.0, (.13, .15), (.09, .07), None)

def axial_half(rw): return max(s["axial_chord"] for s in rw["sections"])/2
FAN["x"] = 0.0; OGV["x"] = 0.56
x = 0.225                                     # core splitter lip region
HPC_X0, LPT_X0 = 0.745, None
for rw in ROWS:
    hw = axial_half(rw)
    if rw["name"] == "HPC rotor 1": x = HPC_X0
    if rw["name"] == "HPT nozzle vane": X_HPC_END = x_te; x = X_HPC_END+0.355
    if rw["name"] == "LPT nozzle vane 1": x = x_te+0.135
    g = rw["gap"] if rw["gap"] is not None else max(.008, .22*hw*2)
    first = rw["name"] in ("core inlet stator", "HPC rotor 1", "HPT nozzle vane", "LPT nozzle vane 1")
    rw["x"] = x+(0 if first else g)+hw; x = rw["x"]+hw; x_te = x
ORDER = [FAN, OGV]+ROWS
bn = {r["name"]: r for r in ORDER}

# ---------------------------------------------------------------- core flow path (hub/tip vs x)
px, ph, pt_ = [], [], []
def pt(x, h, t): px.append(x); ph.append(h); pt_.append(t)
fx = axial_half(FAN)
pt(-fx, .300, .418); pt(fx, .338, .436)
for rw in ROWS:
    if rw["name"] == "HPT nozzle vane":           # combustor in between: prediffuser + liner
        xe = X_HPC_END; he, te = ph[-1], pt_[-1]; rm = (he+te)/2
        XD0, XD1 = xe+.008, xe+.075; ge = te-he
        pt(XD1, rm-.0205, rm+.0215)
        XB0, XB1 = XD1+.028, rw["x"]-axial_half(rw)-.004     # dome x, liner exit x
    hw = axial_half(rw)
    for q in (0, .08, .25, .5, .75, .92, 1):      # keep the walls straight along a blade
        pt(rw["x"]-hw+2*hw*q, *[rw["r1"][i]+q*(rw["r2"][i]-rw["r1"][i]) for i in (0, 1)])
tx = bn["turbine exit strut"]["x"]+axial_half(bn["turbine exit strut"])
XN = tx+.36                                       # core nozzle exit
rn_t = .500; rn_h = math.sqrt(rn_t**2-A9/math.pi); pt(XN, rn_h, rn_t)
o = np.argsort(px); px, ph, pt_ = [np.array(v)[o] for v in (px, ph, pt_)]
_hub, _tip = PchipInterpolator(px, ph), PchipInterpolator(px, pt_)
# liner (flame tube) walls: narrow dome -> full height -> converge on the turbine vane
v1 = bn["HPT nozzle vane"]["r1"]; LB = XB1-XB0
lu = np.array([0, .10, .28, .55, .80, 1.0])
_lo = PchipInterpolator(XB0+LB*lu, [.292, .314, .323, .325, .3345, v1[1]])
_li = PchipInterpolator(XB0+LB*lu, [.224, .206, .200, .2110, .264, v1[0]])
def core_hub(x): return np.where((x > XB0) & (x < XB1), _li(np.clip(x, XB0, XB1)), np.where((x > XD1) & (x <= XB0), ph[np.searchsorted(px, XD1-1e-6)], _hub(x)))
def core_tip(x): return np.where((x > XB0) & (x < XB1), _lo(np.clip(x, XB0, XB1)), np.where((x > XD1) & (x <= XB0), pt_[np.searchsorted(px, XD1-1e-6)], _tip(x)))

# bypass duct / nacelle / cowl
XBN = 1.80; cowl_n = .765; byp_n = math.sqrt(cowl_n**2+A19/math.pi)
SPL = .185
_bi = PchipInterpolator([SPL, .30, bn["fan outlet guide vane"]["x"]-.065, bn["fan outlet guide vane"]["x"]+.065, 1.0, 1.4, XBN], [R_SPLIT, .474, .500, .520, .640, .735, cowl_n])
_bo = PchipInterpolator([-.60, -.597, -.585, -.55, -.49, -.42, -.20, -.12, .12, .30, .495, .625, 1.0, 1.4, XBN], [1.0, .990, .976, .958, .947, .945, .985, FAN_TIP_WALL, FAN_TIP_WALL, 1.006, 1.012, 1.018, 1.05, 1.065, byp_n])
_no = PchipInterpolator([-.60, -.597, -.585, -.55, -.49, -.38, -.20, .25, .80, 1.30, XBN], [1.0, 1.012, 1.030, 1.060, 1.094, 1.136, 1.175, 1.205, 1.195, 1.140, byp_n+.006])
_cow = PchipInterpolator([XBN, 2.08, 2.38, 2.65, XN], [cowl_n, .757, .717, .622, rn_t+.005])
_sp = PchipInterpolator([-.44, -.40, -.32, -.20, -fx], [0, .075, .155, .238, .300])
XCONE = XN+.42; _cone = PchipInterpolator([XN, XN+.12, XN+.27, XCONE-.03, XCONE], [rn_h, rn_h*.80, rn_h*.45, .045, .0])

# ---------------------------------------------------------------- 1D flow fields
def flow_core(xs):
    """march through stations; total T/p and r*c_theta change linearly across each row"""
    kx, kT, kp, kK, km, kg = [-.6, -fx], [T0, T0], [P0, P0], [0, 0], [mcore]*2, [0, 0]
    def kn(x, T, p, K, m, g): kx.append(x); kT.append(T); kp.append(p); kK.append(K); km.append(m); kg.append(g)
    kn(fx, T21, p21, KF, mcore, 0)
    for rw in ROWS:
        if rw["name"] == "HPT nozzle vane":
            kn(XD0, T3, p3, 0, mcore, 0); kn(XB0-.002, T3, p3*.985, 0, mb, 0)
            for u, sh, Tz in [(.02, .20, 1500), (.18, .22, 2250), (.35, .45, 2230), (.62, .70, 2050), (.85, 1., 1930), (1, 1., T4)]:
                kn(XB0+u*LB, Tz, p3*(.985-.02*sh) if u < 1 else p4, 0, sh*mb+mf, 1)
        hw = axial_half(rw)
        kn(rw["x"]-hw, rw["s1"][0], rw["s1"][1], rw["K1"], rw["s1"][2], rw["s1"][3]); kn(rw["x"]+hw, rw["s2"][0], rw["s2"][1], rw["K2"], rw["s2"][2], rw["s2"][3])
    kn(XN, T5, p5*.99, 0, m45, 1)
    kx = np.array(kx); I = lambda k: np.interp(xs, kx, k)
    Tt, p, K, m = I(kT), I(kp), I(kK), I(km); g = xs >= XB0
    hub, tip = core_hub(xs), core_tip(xs)
    fr = xs < -fx; 
    rs = np.where(xs < -.44, 0, _sp(np.clip(xs, -.44, -fx))); hub = np.where(fr, rs, hub)      # streamtube that ends up in the core
    tip = np.where(fr, np.sqrt(rs**2+(_bo(np.clip(xs, -.6, XBN))**2-rs**2)/(1+BPR)), tip)
    A = math.pi*(tip**2-hub**2); rm = (hub+tip)/2; ct = K/np.maximum(rm, .15)
    return pack(xs, Tt, p, m, g, hub, tip, A, rm, ct)
def pack(xs, Tt, p, m, g, hub, tip, A, rm, ct):
    vx, Ts_, ps, ro = [], [], [], []
    for i in range(len(xs)):
        gg = int(g[i])
        def fn(v): return static(Tt[i], p[i], math.hypot(v, ct[i]), gg)[2]*v*A[i]-m[i]
        vs = np.linspace(1, 600, 120); F = np.array([fn(v) for v in vs]); j = np.argmax(F)
        v = brentq(fn, 1e-3, vs[j]) if F[j] > 0 else vs[j]
        T, q, r = static(Tt[i], p[i], math.hypot(v, ct[i]), gg); vx.append(v); Ts_.append(T); ps.append(q); ro.append(r)
    return dict(x=xs, r_hub=hub, r_tip=tip, area=A, m_dot=m, v_axial=np.array(vx), v_theta=ct, T_total=Tt, T_static=np.array(Ts_),
                p_total=p, p_static=np.array(ps), rho=np.array(ro))
def flow_byp(xs):
    ox = OGV["x"]; hw = axial_half(OGV); r75 = .74; Kb = dh_fan_byp/W_LP
    kx = [-.6, -fx, fx, ox-hw, ox+hw, XBN]
    I = lambda k: np.interp(xs, kx, k)
    hub = np.where(xs < SPL, np.where(xs < -.44, 0, np.where(xs < -fx, _sp(np.clip(xs, -.44, -fx)), np.interp(xs, [-fx, fx, SPL], [.300, .338, .3385]))), _bi(np.clip(xs, SPL, XBN)))
    tip = _bo(xs); m = np.where(xs < SPL, M_FAN, mbyp); A = math.pi*(tip**2-hub**2)
    ct = I([0, 0, Kb, Kb, 0, 0])/r75
    return pack(xs, I([T0, T0, T13, T13, T13, T13]), P0*I([1, 1, FPR, FPR, FPR*.985, FPR*.985*.99]), m, np.zeros(len(xs)), hub, tip, A, (hub+tip)/2, ct)

# ---------------------------------------------------------------- blade solid
def thickness(s, tc, turbine):
    """half thickness / chord; round nose, thin tail with a small blunt end"""
    a = 5*tc*(.2969*np.sqrt(s)-.1260*s-.3516*s**2+.2843*s**3-.1015*s**4)
    return np.maximum(a*(1 if turbine else 1), 0)+.004*s
def section_curve(sec, pexp, n_chord, turbine):
    """closed loop in the unwrapped (x,t) plane, about mid axial chord. order: LE -> +normal side -> TE -> back"""
    u = (1-np.cos(np.linspace(0, math.pi, n_chord)))/2
    cx, ct, k = camber(sec["metal_in"], sec["metal_out"], pexp, 201); L = math.hypot(cx[-1], ct[-1]); s0 = np.linspace(0, 1, 201)
    X, T, Kk = np.interp(u, s0, cx)/L, np.interp(u, s0, ct)/L, np.interp(u, s0, k)
    h = thickness(u, sec["t_c"], turbine)
    a = np.c_[X-h*np.sin(Kk), T+h*np.cos(Kk)]; b = np.c_[X+h*np.sin(Kk), T-h*np.cos(Kk)]
    P = np.r_[a, b[-2:0:-1]]; P -= np.array([X[-1]/2, T[-1]/2]); return P*sec["chord"]
def blade_mesh(row, n_chord=17, n_span=9):
    """-> (V [n,3], F [m,4]) for ONE blade standing at theta = 0 (radial direction = +y), x relative to row['x_centre'].
    Loop = 2*n_chord-2 points per span ring; rings run hub->tip. Caps are quads joining the two faces.
    Outward normals. To place blade k of a row turned by angle a: use place()."""
    S = row["sections"]; keys = ["r_le", "r_te", "chord", "metal_in", "metal_out", "t_c"]
    sp = np.array([s["span"] for s in S]); turb = "PT" in row["kind"]; V = []
    q = np.linspace(0, 1, n_span); it = {k: PchipInterpolator(sp, [s[k] for s in S]) for k in keys}
    for j, z in enumerate(q):
        sec = {k: float(it[k](z)) for k in keys}; P = section_curve(sec, row["camber_exp"], n_chord, turb)
        w = P[:, 0]/row["axial_chord"]+.5; r = sec["r_le"]+(sec["r_te"]-sec["r_le"])*w
        r = r+row["root_offset"]*(1-z)+row["tip_offset"]*z      # sink into its own wall, stand clear of the other
        th = P[:, 1]/r; V.append(np.c_[P[:, 0], r*np.cos(th), r*np.sin(th)])
    n = 2*n_chord-2; F = []
    for j in range(n_span-1):
        for i in range(n): F.append([j*n+i, j*n+(i+1) % n, (j+1)*n+(i+1) % n, (j+1)*n+i])
    for base, flip in ((0, 0), ((n_span-1)*n, 1)):
        for i in range(n_chord-1):
            f = [base+i, base+(n-i) % n, base+(n-i-1) % n if i < n_chord-2 else base+n_chord-1, base+i+1]
            F.append(f[::-1] if flip else f)
    F = np.array(F)
    return np.concatenate(V), F
def place(V, row, k=0, angle=0.0):
    """blade k (0..count-1) with the spool turned by `angle` rad (+ = clockwise from the front) in engine axes"""
    a = 2*math.pi*k/row["count"]+angle; c, s = math.cos(a), math.sin(a)
    return np.c_[V[:, 0]+row["x_centre"], V[:, 1]*c-V[:, 2]*s, V[:, 1]*s+V[:, 2]*c]
def load(path=OUT):
    with open(path) as f: return json.load(f)
def sample(path, key, x): return np.interp(x, path["x"], path[key])

def row_json(rw):
    rot = rw["spool"] != "static"; both = rw["name"] in ("core inlet stator", "fan outlet guide vane", "HPT nozzle vane", "turbine exit strut")
    fan = rw["name"] == "fan"
    d = dict(name=rw["name"], spool=rw["spool"], kind=rw["kind"], x_centre=rw["x"], count=rw["count"], axial_chord=2*axial_half(rw),
             r_hub=(rw["r1"][0]+rw["r2"][0])/2, r_tip=(rw["r1"][1]+rw["r2"][1])/2, r_hub_le=rw["r1"][0], r_hub_te=rw["r2"][0], r_tip_le=rw["r1"][1], r_tip_te=rw["r2"][1],
             root_offset=-.003 if rot or both else CLR, tip_offset=-(FAN_CLR if fan else CLR) if rot else .003, camber_exp=rw["pexp"],
             sections=[dict(name=n, **s) for n, s in zip(SNAME, rw["sections"])])
    if "s1" in rw:
        rm1, rm2 = sum(rw["r1"])/2, sum(rw["r2"])/2; w = OM[rw["spool"]]
        d["triangle_mid"] = dict(U=w*(rm1+rm2)/2, cx_in=rw["s1"][4], ctheta_in=rw["K1"]/rm1, cx_out=rw["s2"][4], ctheta_out=rw["K2"]/rm2, rcth_in=rw["K1"], rcth_out=rw["K2"], m_dot=rw["s2"][2])
        if "work" in rw: d["work_J_per_kg"] = rw["work"]
        if "stage_pr" in rw: d["stage_pressure_ratio"] = rw["stage_pr"]
    elif fan:
        r = .74; d["triangle_mid"] = dict(U=W_LP*r, cx_in=CXF1, ctheta_in=0, cx_out=CXF2, ctheta_out=dh_fan_byp/(W_LP*r), rcth_in=0, rcth_out=dh_fan_byp/W_LP, m_dot=mbyp)
    return d

# ---------------------------------------------------------------- combustor
def combustor(core):
    N = 18; ring = lambda x, wall, n, d, ph=0., share=0: dict(x=x, wall=wall, r=float((_lo if wall == "outer" else _li)(x)), count=n, diameter=d, phase=ph, air_share=share)
    X = lambda u: XB0+u*LB; lx = np.linspace(XB0, XB1, 40)
    rc = (float(_lo(XB0))+float(_li(XB0)))/2; dp = math.pi/N
    holes = [dict(zone="primary", **ring(X(.24), w, 2*N, .011, 0, .10)) for w in ("outer", "inner")]
    holes += [dict(zone="secondary", **ring(X(.44), w, 2*N, .012, dp/2, .09)) for w in ("outer", "inner")]
    holes += [dict(zone="dilution", **ring(X(.68), w, 2*N, .015, 0, .13)) for w in ("outer", "inner")]
    cool = [dict(x=X(u), wall=w, r=float((_lo if w == "outer" else _li)(X(u))), slot_height=.0015) for u in (.12, .32, .55, .80) for w in ("outer", "inner")]
    return dict(x_dome=XB0, x_exit=XB1, liner_x=lx, liner_r_outer=_lo(lx), liner_r_inner=_li(lx), liner_thickness=.0018,
        casing_r_outer=TUBE_R, inner_casing_x=[XD1, XD1+.05, XB1-.10, XB1-.01], inner_casing_r=[.216, .168, .168, .262],
        dome=dict(x=XB0, r_inner=float(_li(XB0)), r_outer=float(_lo(XB0)), cowl_nose_x=XB0-.016),
        injectors=dict(count=N, x_tip=XB0+.004, r=rc, nozzle_diameter=.012, stem="from the casing at x=%.3f, r=%.3f down to r=%.3f" % (XB0-.012, TUBE_R, rc),
                       swirler_r_inner=.008, swirler_r_outer=.021, swirler_vanes=10, swirler_vane_angle_deg=45, swirl_sign=+1, air_share=.20),
        holes=holes, cooling_slots=cool,
        air_shares_of_liner_flow=dict(swirler_dome=.20, primary_holes=.20, secondary_holes=.18, dilution_holes=.26, liner_wall_cooling=.16),
        flame=dict(x_start=X(.03), x_end=X(.55), r_mean=.262, recirculation=dict(x_centre=X(.14), r_centre=rc+.002, length=.26*LB, radius=.026, reverse_speed=-12.0,
                   note="one torus-like bubble behind each injector: aft on the outside of the bubble, FORWARD on its centre line")),
        diffuser=dict(x_in=XD0, x_out=XD1, r_in=[float(core_hub(XD0)), float(core_tip(XD0))], r_out=[float(_hub(XD1)), float(_tip(XD1))]))

def flame_speeds(core):
    Tx, px_ = T3, p3; SL = .40*(Tx/298)**1.8*(px_/101325)**-.25; up = 5.0
    A = lambda a, b: math.pi*(b*b-a*a); rho3 = p3/(R*T3)
    v_c = float(np.interp(XD0-.002, core["x"], core["v_axial"])); Ad = A(float(_hub(XD1)), float(_tip(XD1)))
    xp = XB0+.18*LB; Al = A(float(_li(xp)), float(_lo(xp)))
    v_d = mcore/(rho3*Ad); v_ref = mb/(rho3*Al); v_pc = .30*mb/(rho3*Al); hot = float(np.interp(xp, core["x"], core["v_axial"]))
    return dict(compressor_exit=v_c, diffuser_exit=v_d, liner_reference_cold_all_air=v_ref, primary_zone_cold=v_pc, primary_zone_hot=hot, recirculation_centre=-12.0,
        laminar_flame_speed=SL, turbulence_velocity=up, turbulent_flame_speed=SL+up,
        why="Unsheltered at compressor exit the wind is far above the turbulent flame speed, so the flame is carried away. Inside the liner's primary zone the mean speed is about the flame speed and part of the flow runs backward, so the flame stays.",
        model="S_L = 0.40 m/s*(T/298)^1.8*(p/1atm)^-0.25 (textbook-type correlation for near ideal kerosene-air, rough at this pressure); S_T = S_L + u' (Damkohler), u' = 5 m/s assumed. Recirculation speed is assumed, not solved.")

# ---------------------------------------------------------------- cooled HPT blade
def cooled_blade(rw):
    n = 41; out = {}; S = rw["sections"]; wall = .0011; ribs = [.0, .13, .30, .47, .64, .97]; pas = {}
    def frame(sec, s):       # camber point, tangent, half thickness in metres; origin = mid axial chord
        cx, ct, k = camber(sec["metal_in"], sec["metal_out"], rw["pexp"], 201); L = math.hypot(cx[-1], ct[-1]); s0 = np.linspace(0, 1, 201); c = sec["chord"]
        X, T, K = [np.interp(s, s0, v) for v in (cx/L, ct/L, k)]
        return (X-cx[-1]/L/2)*c, (T-ct[-1]/L/2)*c, K, thickness(np.asarray(s, float), sec["t_c"], True)*c
    names = ["leading edge feed", "serpentine pass 1", "serpentine pass 2", "serpentine pass 3", "trailing edge feed"]
    loops, pl = [], []
    for sec, nm in zip(S, SNAME):
        loops.append(dict(span=sec["span"], r=(sec["r_le"]+sec["r_te"])/2, loop_x_t=section_curve(sec, rw["pexp"], n, True)))
        pp = []
        for j in range(5):
            a = ribs[j]+(.035 if j == 0 else .0); b = ribs[j+1]; hr = .0009/2/sec["chord"]
            s = np.linspace(a+hr, (.90 if j == 4 else b)-hr, 9); X, T, K, h = frame(sec, s); h = np.maximum(h-wall, .00025)
            up = np.c_[X-h*np.sin(K), T+h*np.cos(K)]; lo = np.c_[X+h*np.sin(K), T-h*np.cos(K)]; pp.append(np.r_[up, lo[::-1]])
        pl.append(pp)
    for j in range(5): pas[names[j]] = dict(direction=["root to tip", "root to tip", "tip to root", "root to tip", "root to tip"][j], loops_x_t=[p[j] for p in pl])
    # suction side of a +th-turning turbine blade is its +normal (leading, convex) face
    holes = []
    sec_at = lambda z: {k: float(np.interp(z, SPAN, [s[k] for s in S])) for k in ("metal_in", "metal_out", "chord", "t_c", "r_le", "r_te")}
    def hole(row_, side, s, z, d, lean, radial=0.):
        sec = sec_at(z); X, T, K, h = [float(v) for v in frame(sec, s)]; sg = 1 if side == "suction" else -1
        nrm = np.array([-math.sin(K)*sg, math.cos(K)*sg]); tan = np.array([math.cos(K), math.sin(K)])
        pos = np.array([X, T])+nrm*h; a = lean*D2R; dv = nrm*math.sin(a)+tan*math.cos(a)
        r = sec["r_le"]+(sec["r_te"]-sec["r_le"])*(X/(sec["chord"]*math.cos((sec["metal_in"]+sec["metal_out"])/2*D2R))+.5)
        cr = math.cos(radial*D2R); holes.append(dict(row=row_, side=side, span=z, x=pos[0], r=r, t=pos[1], dir_x=dv[0]*cr, dir_r=math.sin(radial*D2R), dir_t=dv[1]*cr, diameter=d))
    zs = lambda n, off=0: [(i+.5+off)/n*.86+.07 for i in range(n)]
    for nm, sd, s in [("showerhead 1", "pressure", .030), ("showerhead 2", "pressure", .006), ("showerhead 3", "suction", .006), ("showerhead 4", "suction", .030)]:
        for z in zs(11, .25 if nm[-1] in "24" else -.25): hole(nm, sd, s, z, .0007, 90, 30)
    for nm, sd, s, le in [("suction film 1", "suction", .15, 35), ("suction film 2", "suction", .36, 30), ("pressure film 1", "pressure", .20, 35), ("pressure film 2", "pressure", .52, 30)]:
        for z in zs(11): hole(nm, sd, s, z, .0008, le)
    slots = []
    for z in zs(12):
        sec = sec_at(z); X, T, K, h = [float(v) for v in frame(sec, 1.0)]
        slots.append(dict(span=z, x=X, r=sec["r_te"], t=T, dir_x=math.cos(K), dir_r=0., dir_t=math.sin(K), width_radial=.0018, height=.0005))
    # ---- metal temperature
    U_ = W_HP*RMT; c2 = K2/RMT
    T0r = T41-(c2*U_-.5*U_*U_)/float(cp_gas(T41))                       # mean gas temperature felt by the moving blade
    zv = np.linspace(0, 1, 13); sv = np.linspace(0, 1, 21)
    prof = 1+.10*np.exp(-((zv-.55)/.33)**2)-.03                         # hot streak: hottest near mid height
    Kc = 0.75                                                         # internal / external heat transfer ratio
    res = {}
    for side, rows_ in (("suction", [(.0, .34), (.15, .36), (.36, .36)]), ("pressure", [(.0, .34), (.20, .30), (.52, .32)])):
        un, co, fl = [], [], []
        for z, pf_ in zip(zv, prof):
            Tg = T0r*pf_; left = np.ones_like(sv)
            for s0, e0 in rows_:
                d = (sv-s0)*S[2]["chord"]/.0008; left = left*(1-np.where(d >= 0, e0/(1+.018*np.maximum(d, 0)), 0))
            eta = (1-left)*(1-.12*(2*z-1)**2); Tc = T3+40*z; Taw = Tg-eta*(Tg-Tc)
            kk = Kc*(1-.10*np.cos(2*math.pi*sv)); un.append(Tg*np.ones_like(sv)); co.append((Taw+kk*Tc)/(1+kk)); fl.append(eta)
        res[side] = dict(uncooled=np.array(un), cooled=np.array(co), film_effectiveness=np.array(fl))
    al = np.concatenate([res["suction"]["cooled"].ravel(), res["pressure"]["cooled"].ravel()])
    temps = dict(units="K", span=zv, chord=sv, table_order="[span index][chord index]", **res, melting_range=[1473, 1673], melting_range_C=[1200, 1400],
        gas_entering_turbine=T4, gas_after_vane_cooling=T41, gas_felt_by_moving_blade_mean=T0r, gas_felt_by_moving_blade_peak=float(T0r*prof.max()), cooling_air=T3,
        cooled_mean=float(al.mean()), cooled_max=float(al.max()), uncooled_mean=float(np.mean(res["suction"]["uncooled"])), uncooled_max=float(np.max(res["suction"]["uncooled"])),
        overall_effectiveness=float((T0r*prof.mean()-al.mean())/(T0r*prof.mean()-T3)),
        model="No conduction, no ceramic coat. Film: eta = e0/(1+0.018 x/d) per hole row, rows combined as 1-prod(1-eta). Wall balance h_g(Taw-Tw)=h_c(Tw-Tc) with h_c/h_g about 0.75 (assumed). Uncooled wall = local gas temperature felt by the moving blade, with an assumed +7% hot streak near mid height.")
    return dict(row="HPT rotor", frame="x_t loops are in the unwrapped plane about mid axial chord, same as blade_mesh: y=r cos(t/r), z=r sin(t/r), add x_centre", wall_thickness=wall, rib_thickness=.0009,
        rib_chord_fractions=ribs, pressure_side="-normal side (concave, faces the incoming swirl, trailing side in rotation)", suction_side="+normal side (convex, leading side in rotation)",
        outer_loops=loops, passages=pas, holes=holes, trailing_edge_slots=slots,
        feed=dict(r_root=float(S[0]["r_le"]-.030), note="three root inlets in the fir-tree foot: leading edge, serpentine pass 1, trailing edge. Air arrives from the compressor through the disc."),
        flow_paths=[dict(name="leading edge", legs=["root to tip in 'leading edge feed'", "out of the showerhead"]),
                    dict(name="serpentine", legs=["up pass 1", "turn under the tip cap", "down pass 2", "turn above the root", "up pass 3", "out of the film holes"], supplies="suction film 1 and pressure film 1 from pass 1, suction film 2 from pass 3, pressure film 2 from pass 3"),
                    dict(name="trailing edge", legs=["root to tip in 'trailing edge feed'", "out of the trailing edge slots"])], temperature=temps)

# ---------------------------------------------------------------- transients and the early engine
def transients():
    I = 0.5*150*.24**2*1.15; P = P_HPC; tau = I*W_HP**2/P; t = np.linspace(0, 4, 81)
    down = 1/(1+t/tau)
    n, L, N, l = .02, 0.0, [], []; dt = .01; T = np.arange(0, 14.001, dt); lp = .0
    for tt in T:
        start = 2.2e5*max(0, 1-n/.62)                                  # starter torque x speed, fades out at 62 %
        fuel = np.clip((tt-2.5)/7.0, 0, 1) if n > .18 else 0
        surplus = P*n**2*(.16*fuel*(1-n)/(.12+(1-n)))                 # turbine power above what the compressor needs
        n = min(1, max(n+dt*(start*1.0/(I*W_HP**2*max(n, .05))+surplus/(I*W_HP**2*max(n, .05))), .02)); lp += dt*(max(0, (n-.25)/.75)**1.3-lp)/.9; N.append(n); l.append(lp)
    N, l = np.array(N), np.array(l)
    return dict(spool_down=dict(t=t, hp_speed_fraction=down, tau=tau, inertia=I, flow_fraction=down, pressure_rise_fraction=down**2,
                model="No turbine: compressor drag power ~ speed^3 eats the rotor's stored energy, so speed = 1/(1+t/tau), tau = I w^2/P. Rotor taken as about 150 kg. Half speed after tau seconds: it dies almost at once. Stretch time on screen."),
                spool_up=dict(t=T[::10], hp_speed_fraction=N[::10], lp_speed_fraction=l[::10],
                model="Shape only: starter to about 60 %, fuel on from 2.5 s, turbine surplus tapering to zero at full speed; fan shaft follows with a 0.9 s lag. Inertia as above. Real starts are slower."))
def open_tube():
    x0, x1 = TUBE_X; xc = (x0+x1)/2; Q = 5e6; A = math.pi*TUBE_R**2; vdot = .4/1.4*Q/P0; v = vdot/2/A; x = np.linspace(x0, x1, 61); w = .12
    s = np.clip((x-xc)/w, -1, 1); vx = v*s*(1.5-.5*s*s)
    T = 320+1500*np.exp(-((x-xc)/.18)**2); rho = P0/(R*(320+1500*math.exp(-((x1-xc)/.18)**2)))
    F = rho*A*v*v
    return dict(x=x, v_axial=vx, T=T, fire_x=xc, heat_W=Q, exit_speed=v, thrust_front_end=-F, thrust_rear_end=F, net_thrust=0.0+(F-F),
                model="Ambient pressure at both ends, burning makes volume at rate 0.286 Q/p (constant pressure). Tube and fire are symmetric, so half leaves by each end: equal and opposite push. Forward push from the rear jet is positive.")
def one_rotor():
    r = bn["HPC rotor 1"]; rm = sum(r["r2"])/2; ct = r["K2"]/rm
    return dict(pressure_ratio=r["stage_pr"], v_axial=r["s2"][4], v_theta=ct, swirl_angle_deg=at(ct, r["s2"][4]), note="At full design speed, right behind the single row and with nothing to straighten it. Swirl is toward +theta, the way the blades turn.")

def R5(o):
    if isinstance(o, dict): return {k: R5(v) for k, v in o.items()}
    if isinstance(o, (list, tuple, np.ndarray)): return [R5(v) for v in o]
    if isinstance(o, (float, np.floating)): return float(f"{float(o):.5g}")
    if isinstance(o, np.integer): return int(o)
    return o

TUBE_X = (HPC_X0-.045, bn["HPT rotor"]["x"]+axial_half(bn["HPT rotor"])+.020)

def build():
    xc = np.unique(np.r_[np.linspace(-.6, XN, 330), XB0-.001, XB0+.001, [r["x"]+q*axial_half(r) for r in ORDER if r["kind"] != "OGV" for q in (-1, -.5, 0, .5, 1)]]); core = flow_core(xc)
    xb = np.linspace(-.6, XBN, 200); byp = flow_byp(xb); core["T"] = core["T_static"]; byp["T"] = byp["T_static"]
    rows = [row_json(r) for r in ORDER]
    r1x = bn["HPC rotor 1"]; xs0 = r1x["x"]+axial_half(r1x)+.003
    shx = np.linspace(xs0, XD1, 40); shi = np.where(shx < XD1, _tip(shx), _tip(XD1))
    g = lambda f, a, b, n: dict(x=np.linspace(a, b, n), r=f(np.linspace(a, b, n)))
    lipg = lambda f, b, n: dict(x=-.6+(b+.6)*np.linspace(0, 1, n)**2, r=f(-.6+(b+.6)*np.linspace(0, 1, n)**2))   # denser at the lip
    hpt, lr3 = bn["HPT rotor"], bn["LPT rotor 3"]; xl0 = bn["LPT nozzle vane 1"]["x"]-axial_half(bn["LPT nozzle vane 1"])
    lx = np.linspace(TUBE_X[1], tx, 24)
    geom = dict(
        core_gas_path=dict(x=core["x"][core["x"] >= -fx], r_hub=core["r_hub"][core["x"] >= -fx], r_tip=core["r_tip"][core["x"] >= -fx]),
        bypass_path=dict(x_start=SPL, x=xb[xb >= SPL], r_inner=_bi(xb[xb >= SPL]), r_outer=_bo(xb[xb >= SPL])),
        intake=lipg(_bo, SPL, 48), nacelle_outer=lipg(_no, XBN, 70), core_cowl=g(_cow, XBN, XN, 30), spinner=g(_sp, -.44, -fx, 24), exhaust_cone=g(_cone, XN, XCONE, 24),
        splitter=dict(x_lip=SPL, r_lip=R_SPLIT, note="core air passes under it, bypass air over it. Core side = core_gas_path r_tip, bypass side = bypass_path r_inner."),
        core_tube=dict(x=list(TUBE_X), r_inner=TUBE_R, thickness=TUBE_T, note="plain cylinder. THE bare tube of step a, and the finished engine's core casing."),
        compressor_shroud=dict(x=shx, r_inner=shi, r_outer=np.minimum(shi+.007, TUBE_R-.0005), note="tapered ring inside the tube that carries the still blades from HPC stator 1 aft; arrives in step c"),
        lpt_casing=dict(x=lx, r_inner=_tip(lx), thickness=.006, note="joins the rear of the tube"),
        thickness=dict(core_tube=TUBE_T, liner=.0018, lpt_casing=.006, cowl=.005, nacelle_te=.006),
        lp_shaft=dict(x=[-.10, lr3["x"]+.03], r_outer=.060, r_inner=.040),
        hp_shaft=dict(x=[r1x["x"]-.02, hpt["x"]+.02], r_outer=.092, r_inner=.076, note="hollow; the LP shaft runs inside it"),
        hp_drum=dict(x=np.linspace(HPC_X0-.004, XD0-.004, 30), r_outer=_hub(np.linspace(HPC_X0-.004, XD0-.004, 30))-.0005, thickness=.009, note="turning wall under the HPC rotors; discs join it to the HP shaft"),
        turbine_shroud=dict(x=np.linspace(XB1, TUBE_X[1], 16), r_inner=_tip(np.linspace(XB1, TUBE_X[1], 16)), r_outer=TUBE_R, note="ring between the HPT gas path and the tube; arrives in step d"),
        discs=[dict(row=r["name"], spool=r["spool"], x=r["x"], r_bore=(.092 if r["spool"] == "HP" else .060), r_rim=min(r["r1"][0], r["r2"][0])-.002,
                    web_thickness=max(.008, min(.05, axial_half(r)*.6)), rim_width=2*axial_half(r)) for r in ORDER if r["spool"] != "static"])
    fs = flame_speeds(core)
    sh = lambda P, w: P/w
    steps = dict(a=dict(title="bare tube + fire", parts=["core_tube", "fire"], flow="open_tube"),
        b=dict(title="one spinning row", parts=["core_tube", "fire", "HPC rotor 1", "hp_shaft (front piece)"], flow="one_rotor"),
        c=dict(title="full compressor", adds=["HPC rotor 2-7", "HPC stator 1-7", "compressor_shroud", "hp_drum"], flow="core flow x 0.68 to diffuser"),
        d=dict(title="turbine and shaft", adds=["HPT nozzle vane", "HPT rotor (solid blades)", "turbine_shroud", "hp_shaft (full)"], before="transients.spool_down", flow="core flow to HPT"),
        e=dict(title="combustor liner", adds=["liner", "dome", "injectors", "diffuser", "inner casing"], numbers="flame_holding"),
        f=dict(title="cooled blades", adds=["cooled_hpt_blade replaces the solid HPT rotor blades, same outer shape"], numbers="cooled_hpt_blade.temperature"),
        g=dict(title="the turbofan", adds=["LPT nozzle vane 1-3", "LPT rotor 1-3", "turbine exit strut", "lpt_casing", "lp_shaft", "core inlet stator", "booster rotor", "booster stator", "fan", "fan outlet guide vane", "spinner", "splitter", "nacelle", "core_cowl", "exhaust_cone"], flow="core flow and bypass flow in full"),
        note="Each step keeps everything before it. Nothing moves or is resized: every part already has its final position and size. In b and c the flow numbers are those of the finished engine, used as an illustration. In a the fire is at the tube's middle (flow.open_tube.fire_x); from c on it burns further aft, where the liner will be (combustor.flame).")
    st = lambda T, p, m, n: dict(T_total=T, p_total=p, m_dot=m, what=n)
    cyc = dict(condition="sea level, standing still, take-off power, standard day", bypass_ratio=BPR, overall_pressure_ratio=OPR, fan_pressure_ratio=FPR, hpc_pressure_ratio=p3/p25,
        m_dot_total=M_FAN, m_dot_core=mcore, m_dot_bypass=mbyp, fuel_flow=mf, cooling_air_share_of_core=COOL_V+COOL_B, stations={
        "2": st(T0, P0, M_FAN, "fan face"), "13": st(T13, P0*FPR, mbyp, "behind fan, bypass"), "21": st(T21, p21, mcore, "behind fan, core"), "25": st(T25, p25, mcore, "HPC inlet"),
        "3": st(T3, p3, mcore, "HPC exit"), "4": st(T4, p4, m4, "burner exit = gas entering the turbine"), "41": st(T41, p4*.985, m41, "HPT rotor inlet, after vane cooling air mixes in"),
        "45": st(T45, p45, m45, "HPT exit, blade cooling air mixed in"), "5": st(T5, p5, m45, "LPT exit")},
        power_W=dict(hp_compressor=P_HPC, hp_turbine=m41*dh_hpt, fan=P_FAN, booster=P_BOOST, lp_turbine=m45*dh_lpt, shaft_efficiency=ETA_M),
        thrust_N=dict(core=F_core, bypass=F_byp, total=F_core+F_byp, bypass_share=F_byp/(F_core+F_byp)), jet_speed=dict(core=V9, bypass=V19),
        turbojet_compare=None, stage_loading=dict(hpc=PSI_HPC, hpt=psi_t, lpt=psi_l), sfc_g_per_kNs=mf/(F_core+F_byp)*1e6)
    # same core with no second turbine: all pressure left after the HPT goes to one thin jet
    pn = p45*.98; Ti = Ts(s_(T45, 1)+R*math.log(P0/pn), 1); Vj = math.sqrt(2*(h_(T45, 1)-h_(Ti, 1))*.98)
    cyc["turbojet_compare"] = dict(jet_speed=Vj, thrust_N=m45*Vj, thrust_ratio_turbofan_to_turbojet=(F_core+F_byp)/(m45*Vj), note="Same core, same fuel, no fan: fully expanded ideal jet, i.e. flattering to the turbojet.")
    rpm = lambda w: w*30/math.pi
    return dict(
        docs=dict(units="SI: m, kg/s, K, Pa, m/s, W, N, s; angles in degrees unless named rad", axes="x aft along the axis, y = r cos th, z = r sin th",
            sign="+theta = clockwise seen from the front. Blade angles from the axis, positive toward +theta going aft.",
            rows="In order from the front (fan outlet vane sits in the bypass duct). x_centre = mid axial chord. r_hub/r_tip mean of leading (_le) and trailing (_te) edge. sections: hub,q1,mid,q3,tip: chord, stagger, metal_in, metal_out, camber (=out-in), t_c, axial_chord, solidity, radii. root_offset/tip_offset: blade_mesh adds these so blades sink into their own wall and clear the other. triangle_mid: U blade speed, cx axial, ctheta swirl in the still frame, rcth = radius x swirl, all at mid radius.",
            geometry="Profiles are x and r arrays (revolve about x). core_gas_path passes INSIDE the liner between combustor.x_dome and x_exit.",
            flow="flow.core and flow.bypass: arrays over x. v_axial, v_theta (still frame, + = with the rotation), T (static), T_total, p_*, rho, area, m_dot at mid radius. For x < bypass_path.x_start flow.bypass is the WHOLE intake flow. flow.core before the fan is the streamtube that will enter the core. Marker angle: dtheta/dt = v_theta/r. Swirl off mid radius: v_theta(r) = v_theta*r_mid/r.",
            combustor="hole phase in rad, count around the ring; air_share is the share of liner air through that ring", cooled_hpt_blade="x,t unwrapped coordinates in m, r radius; dir_* unit exit direction (axial, radial, tangential); temperature tables by side",
            transients="speed as a fraction of design speed against seconds", steps="which parts are present"),
        spools=dict(LP=dict(omega=W_LP, rpm=rpm(W_LP), sign=+1, seen_from_front="clockwise", carries=["fan", "booster", "LPT"], fan_tip_speed=W_LP*1.0),
                    HP=dict(omega=W_HP, rpm=rpm(W_HP), sign=+1, seen_from_front="clockwise", carries=["HPC", "HPT"])), spool_speed_ratio=W_HP/W_LP,
        geometry=geom, rows=rows, combustor=combustor(core), cooled_hpt_blade=cooled_blade(hpt), cycle=cyc,
        flow=dict(core=core, bypass=byp, open_tube=open_tube(), one_rotor=one_rotor()), flame_holding=fs, transients=transients(), steps=steps,
        simplifications=["Fewer rows and fewer, larger blades than a real engine: 7 HPC stages where a real one has about 10, 1 booster, 1 HPT, 3 LPT. So each stage works harder than a real designer would allow.",
            "Metal angles equal flow angles: no incidence or deviation. Blade shapes are simple arcs with standard thickness.",
            "1D mean-line flow at a single running condition; swirl is free vortex. Compressor stators remove all swirl; real middle stages keep some.",
            "Cooling holes about twice real size so they can be seen. Film and flame numbers come from simple stated models.",
            "No bearings, seals, bleed pipes, gearbox, variable vanes or accessory drive are modelled.", "Not based on any product."])

if __name__ == "__main__":
    d = R5(build())
    with open(OUT, "w") as fh: json.dump(d, fh, separators=(",", ":"))
    print("wrote", OUT, os.path.getsize(OUT)//1000, "KB")
