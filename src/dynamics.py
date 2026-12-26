"""Dynamics of the escapement, balance and springs. Units: mm, s, rad, N, N mm, and inertia in N mm s^2 (= tonne mm^2 = 1000 kg m^2).

3 bodies (balance beta, fork phi, escape wheel psi) with penalty contact between the ACTUAL polygons from geometry.py:
tooth corners against stone faces, stone corners against the tooth head, impulse pin against the fork slot, fork
against the banking. Coulomb friction on every contact. The mainspring torque reaches the escape wheel through
the train as a constant net torque. ASSUMPTIONS are the constants just below.
"""
import numpy as np, functools
from numba import njit
from shapely.geometry import Polygon
import geometry as G

RHO = dict(brass=8.5e-9, steel=7.9e-9, ruby=4.0e-9, gold=15e-9, blued=7.9e-9)   # tonne/mm^3
MU_STONE, MU_PIN = 0.10, 0.12        # oiled steel on ruby
K_C, ZETA = 6.0, 0.35                # contact stiffness N/mm (numerical), damping ratio of impacts
PERIOD = 0.4
Q_VISC, COULOMB_FRAC = 290., 0.15    # free balance quality factor from air+oil; pivot dry friction as a share of loss at 280 deg
AMP_TARGET = 285*np.pi/180
MS_THICK_REAL, MS_HEIGHT, E_STEEL = 0.10, 1.10, 2.1e5      # mechanics uses a realistic 0.10 mm strip; the drawn one is 0.20
MU_AIR, RHO_AIR, OIL = 1.8e-11, 1.2e-12, 0.1e-6            # N s/mm^2, tonne/mm^3, N s/mm^2 (100 mPa s)
MESH_EFF = 0.95                                            # per gear mesh

def inertia(moves):
    tot = 0.
    for p in G.parts().values():
        if p['moves'] != moves: continue
        for ring, s in [(p['outline'], 1)]+[(h, -1) for h in p['holes']]:
            x, y = ring.T; X, Y = np.roll(x, -1), np.roll(y, -1); c = x*Y-X*y
            j = abs((c*(x*x+x*X+X*X+y*y+y*Y+Y*Y)).sum()/12)
            tot += s*j*(p['z1']-p['z0'])*RHO[p['material']]
    return tot
I_BAL = inertia('balance'); I_FORK = inertia('fork')
I_ESC_OWN = inertia('escape')
I_ESC = I_ESC_OWN+inertia('fourth')/10**2+inertia('third')/75**2+inertia('center')/600**2+inertia('barrel')/4200**2
OMEGA = 2*np.pi/PERIOD
K_HAIR = I_BAL*OMEGA**2              # trimmed by solve_steady so the RUNNING period is 0.4 s
_c_tot = I_BAL*OMEGA/Q_VISC
C_BAL = _c_tot*(1-COULOMB_FRAC); T_COUL = _c_tot*COULOMB_FRAC*np.pi*OMEGA*AMP_TARGET/4

PFLAT = G.PIN_FLAT
T_ = G.escape_tooth()
HEAD = np.array([[r*np.cos(a*G.D2R), r*np.sin(a*G.D2R)] for a, r in T_[[3, 4, 6, 2]]])    # A, B, back, front : CCW
S1, S2 = G.STONE_IN, G.STONE_OUT
def _ccw(q):
    x, y = q.T; return q if (x*np.roll(y, -1)-np.roll(x, -1)*y).sum() > 0 else q[::-1]
S1c, S2c, HEADc = _ccw(S1).copy(), _ccw(S2).copy(), _ccw(HEAD).copy()

@njit(cache=True)
def _pen(px, py, Q):
    """depth of a point inside a convex CCW quad and the outward normal of the nearest edge"""
    best = 1e9; bx = 0.; by = 0.
    for i in range(4):
        x0, y0 = Q[i, 0], Q[i, 1]; x1, y1 = Q[(i+1) % 4, 0], Q[(i+1) % 4, 1]
        ex, ey = x1-x0, y1-y0; L = np.sqrt(ex*ex+ey*ey); nx, ny = ey/L, -ex/L
        d = -((px-x0)*nx+(py-y0)*ny)
        if d <= 0: return 0., 0., 0.
        if d < best: best = d; bx = nx; by = ny
    return best, bx, by

@njit(cache=True)
def _force(d, vn, vt, mu, k, c):
    f = k*d-c*vn
    if f < 0: f = 0.
    return f, -mu*f*np.tanh(vt/2.0)

@njit(cache=True)
def step_forces(psi, phi, w, f, be, b, Q1, Q2, H, par):
    """contact torques (wheel, fork, balance), flags"""
    DE, DF, RP, PR, SL, SB, YM, BANK, kc, cw, cf, mus, mup, cb = par
    tw = tf = tb = 0.; fl = 0
    c, s = np.cos(phi), np.sin(phi)
    for side in range(2):
        Q = Q1 if side == 0 else Q2
        a0 = (60. if side == 0 else 120.)*np.pi/180
        k0 = np.floor((a0-psi)/(24*np.pi/180)+0.5)
        for j in range(-1, 2):
            ta = psi+(k0+j)*24*np.pi/180; ct, st = np.cos(ta), np.sin(ta)
            for v in range(2):                                    # tooth corners in the stone
                hx, hy = H[3-v, 0], H[3-v, 1]
                X = ct*hx-st*hy; Y = st*hx+ct*hy
                rx, ry = X, Y-DE; qx, qy = c*rx+s*ry, -s*rx+c*ry
                d, nx, ny = _pen(qx, qy, Q)
                if d > 0:
                    NX, NY = c*nx-s*ny, s*nx+c*ny                 # pushes the tooth out
                    vx, vy = -w*Y+f*ry, w*X-f*rx
                    fn, ft = _force(d, vx*NX+vy*NY, -vx*NY+vy*NX, mus, kc, cw)
                    FX, FY = fn*NX-ft*NY, fn*NY+ft*NX
                    tw += X*FY-Y*FX; tf -= rx*FY-ry*FX; fl |= (1 if side == 0 else 2)
            for v in range(4):                                    # stone corners in the tooth head
                rx, ry = c*Q[v, 0]-s*Q[v, 1], s*Q[v, 0]+c*Q[v, 1]; X, Y = rx, ry+DE
                qx, qy = ct*X+st*Y, -st*X+ct*Y
                d, nx, ny = _pen(qx, qy, H)
                if d > 0:
                    NX, NY = ct*nx-st*ny, st*nx+ct*ny             # pushes the stone out
                    vx, vy = -f*ry+w*Y, f*rx-w*X
                    fn, ft = _force(d, vx*NX+vy*NY, -vx*NY+vy*NX, mus, kc, cw)
                    FX, FY = fn*NX-ft*NY, fn*NY+ft*NX
                    tf += rx*FY-ry*FX; tw -= X*FY-Y*FX; fl |= (4 if side == 0 else 8)
    if phi > BANK: tf -= max(0., 20*kc*(phi-BANK)+cb*f); fl |= 16
    if phi < -BANK: tf += max(0., 20*kc*(-BANK-phi)-cb*f); fl |= 16
    bm = be-2*np.pi*np.floor(be/(2*np.pi)+0.5)
    if abs(bm) < 0.7:                                             # impulse pin in the slot
        px, py = RP*np.sin(bm), -RP*np.cos(bm); X, Y = px, py+DF
        qx, qy = c*X+s*Y, -s*X+c*Y
        ox, oy = c*np.sin(bm)-s*np.cos(bm), -s*np.sin(bm)-c*np.cos(bm)      # the pin's outward (flat) direction, fork frame
        h = np.sqrt(PR*PR-PFLAT*PFLAT)
        if qy > SB and qy < YM+PR:
            for sg in (-1., 1.):
                ex, ey = sg*PR, 0.
                if sg*PR*ox > PFLAT:                              # that side of the pin is cut away: use the edge of the flat
                    e = 1. if -oy*sg > 0 else -1.
                    ex, ey = PFLAT*ox-e*h*oy, PFLAT*oy+e*h*ox
                d = 0.; nx = 0.; ny = 0.
                if qy+ey <= YM:
                    d = sg*(qx+ex)-SL; nx = -sg
                else:                                             # horn corner inside the D?
                    rx, ry = sg*SL-qx, YM-qy; out = rx*ox+ry*oy; r = np.sqrt(rx*rx+ry*ry)
                    if out < PFLAT and r < PR:
                        if PR-r < PFLAT-out: d = PR-r; nx = -rx/r; ny = -ry/r
                        else: d = PFLAT-out; nx = -ox; ny = -oy
                if d > 0 and d < 0.1:
                    NX, NY = c*nx-s*ny, s*nx+c*ny
                    vx, vy = -b*py+f*Y, b*px-f*X
                    fn, ft = _force(d, vx*NX+vy*NY, -vx*NY+vy*NX, mup, kc, cf)
                    FX, FY = fn*NX-ft*NY, fn*NY+ft*NX
                    tb += px*FY-py*FX; tf -= X*FY-Y*FX; fl |= 32
    return tw, tf, tb, fl

@njit(cache=True)
def simulate(y, T, dt, every, Iw, If, Ib, Tw, kh, cb, tc, cwheel, Q1, Q2, H, par):
    n = int(T/dt); m = n//every
    out = np.empty((m, 8)); psi, w, phi, f, be, b = y
    Ein = 0.; Eloss = 0.
    for i in range(n):
        tw, tf, tb, fl = step_forces(psi, phi, w, f, be, b, Q1, Q2, H, par)
        if i % every == 0 and i//every < m:
            o = out[i//every]; o[0] = i*dt; o[1] = psi; o[2] = phi; o[3] = be; o[4] = fl; o[5] = b; o[6] = Ein; o[7] = Eloss
        fr = cb*b+tc*np.tanh(b/0.05)
        w += dt*(Tw-cwheel*w+tw)/Iw; f += dt*tf/If; b += dt*(-kh*be-fr+tb)/Ib
        psi += dt*w; phi += dt*f; be += dt*b
        Ein += Tw*w*dt; Eloss += fr*b*dt
    return out, np.array([psi, w, phi, f, be, b])

def _params():
    # slot mouth height as really cut
    f = G._fork(); ys = np.linspace(G.SLOT_BOTTOM, 4.4, 800)
    from shapely.geometry import Point
    ym = max(y for y in ys if f.distance(Point(G.SLOT+.004, y)) < 1e-9)
    m = I_ESC/G.R1**2; mf = I_FORK/G.D_FB**2*1.5
    return np.array([G.D_EF, G.D_FB, G.R_PIN, G.PIN_R, G.SLOT, G.SLOT_BOTTOM, ym, G.PHI_BANK, K_C,
                     2*ZETA*np.sqrt(K_C*m), 2*ZETA*np.sqrt(K_C*mf), MU_STONE, MU_PIN, 1.2*np.sqrt(20*K_C*I_FORK)])
PAR = _params()
def run(y, T, Tw, kh=None, dt=1e-6, every=20, cb=None, tc=None, cwheel=0.):
    return simulate(np.asarray(y, float), T, dt, every, I_ESC, I_FORK, I_BAL, Tw, K_HAIR if kh is None else kh,
                    C_BAL if cb is None else cb, T_COUL if tc is None else tc, cwheel, S1c, S2c, HEADc, PAR)
def start(amp=AMP_TARGET):
    return [59.5*G.D2R, 0, -G.PHI_BANK, 0, amp, 0]     # beta>0 max: pin passed to +x, fork banked at phi<0

def crossings(o, col=3, up=True):
    x = o[:, col]; i = np.where((x[:-1] < 0) & (x[1:] >= 0))[0] if up else np.where((x[:-1] > 0) & (x[1:] <= 0))[0]
    return o[i, 0]-x[i]*(o[i+1, 0]-o[i, 0])/(x[i+1]-x[i])

# ---------------------------------------------------------------- steady running
def _cycle_stats(o):
    """amplitudes and period from upward zero crossings"""
    c = crossings(o); s = o[(o[:, 0] >= c[0]) & (o[:, 0] < c[-1])]
    return c, s
def amp_drift(Tw, amp, kh, T=2.0):
    o, y = run(start(amp), T, Tw, kh, every=10)
    n = int(round(PERIOD/1e-5)); a = o[:n*2, 3].max(); b = o[-n:, 3].max()
    m = o[n*2:n*3, 3].max()
    return b-m, o
def solve_steady(amp=AMP_TARGET, verbose=False):
    """escape wheel torque that holds `amp`, and hairspring stiffness that makes the running period 0.4 s"""
    kh = K_HAIR; lo, hi = 2e-4, 1.5e-3
    for it in range(3):
        a, b = lo, hi
        for _ in range(11):
            m = (a+b)/2; d, o = amp_drift(m, amp, kh, 1.6)
            if d < 0: a = m
            else: b = m
        Tw = (a+b)/2; c = crossings(o); P = (c[-1]-c[0])/(len(c)-1)
        if verbose: print('  Tw %.4e  P %.6f' % (Tw, P))
        kh *= (P/PERIOD)**2; lo, hi = .93*Tw, 1.07*Tw
    return Tw, kh
def settle(Tw, kh, amp0, T=60.):
    y = start(amp0); A = []
    for _ in range(int(T/4)):
        o, y = run(y, 4., Tw, kh, dt=2e-6, every=25); A.append(o[-9000:, 3].max())
    c = crossings(o); return np.array(A), (c[-1]-c[0])/(len(c)-1), y

# ---------------------------------------------------------------- failure cases
def free_decay(amp=AMP_TARGET, T=120., n=2401, kh=None):
    """(c) balance + hairspring alone. Amplitude envelope: dA/dt = -A w/(2Q) - 2 Tc w/(pi k)"""
    kh = K_HAIR if kh is None else kh; w = np.sqrt(kh/I_BAL)
    g = C_BAL/(2*I_BAL); d = 2*T_COUL*w/(np.pi*kh); t = np.linspace(0, T, n)
    return t, np.maximum((amp+d/g)*np.exp(-g*t)-d/g, 0), w
@njit(cache=True)
def _osc(b0, T, dt, I, k, c, tc):
    be = b0; b = 0.; last = -1.; n = 0; first = 0.; t = 0.
    while t < T:
        b += dt*(-k*be-c*b-tc*np.tanh(b/0.05))/I; o = be; be += dt*b; t += dt
        if o < 0 <= be:
            last = t-dt*be/(be-o)
            if n == 0: first = last
            n += 1
    return (last-first)/(n-1)
def free_period(amp, kh=None): return _osc(amp, 4.3, 1e-6, I_BAL, K_HAIR if kh is None else kh, C_BAL, T_COUL)

def torque_factor(wind): return 0.75+0.3125*wind         # falls as the spring runs down; 1.0 at wind 0.8
def race(Tw, oil=1., shield=0.3, dt=2e-3, wind0=1.):
    """(b) mainspring + train, no fork. Reduced to the escape wheel. Drag: air on 15 tooth heads
    (Cd 1, times `shield` for running in each other's wake), laminar disc friction, oil shear in 2 pivots."""
    a, b = G._ms_turn_range(); tot = (b-a)*4200*2*np.pi; rp, l, cl = G.R_PIVOT['escape'], .35, .012
    area, r = 0.20*0.42, 2.30
    k2 = shield*15*.5*RHO_AIR*area*r**3; k15 = 3.87*RHO_AIR*np.sqrt(MU_AIR/RHO_AIR)*G.R1**4*.6
    k1 = oil*2*2*np.pi*OIL*rp**3*l/cl
    ang = 0.; w = 0.; t = 0.; T = [0.]; A = [0.]; W = [0.]
    from scipy.integrate import solve_ivp
    f = lambda t, y: [y[1], (Tw*torque_factor(max(wind0-y[0]/tot, 0))-k2*y[1]**2-k15*max(y[1], 0)**1.5-k1*y[1])/I_ESC]
    ev = lambda t, y: y[0]-wind0*tot
    ev.terminal = True
    s = solve_ivp(f, (0, 2000), [0, 0], method='LSODA', events=ev, rtol=1e-7, atol=1e-6, max_step=.5, dense_output=True)
    T = s.t[-1]; t = np.concatenate([np.linspace(0, .5, 200)[:-1], np.linspace(.5, T, 800)]); y = s.sol(t)
    return t, y[0], y[1]

def bare_spring(T=0.12, n=1200, zeta=0.35):
    """(a) the spring on its own, let go. One coordinate u (geometry.free_spring), Lagrangian with real strip mass and bending energy"""
    us = np.linspace(0, 1, 121); X = np.array([G.free_spring(u, 3000) for u in us]); ds = G.MS_LEN/2999
    mu = RHO['steel']*MS_THICK_REAL*MS_HEIGHT; EI = E_STEEL*MS_HEIGHT*MS_THICK_REAL**3/12
    dX = np.gradient(X, us, axis=0); M = mu*ds*(dX**2).sum((1, 2))
    th = np.unwrap(np.arctan2(np.gradient(X[:, :, 1], axis=1), np.gradient(X[:, :, 0], axis=1)), axis=1)
    kap = np.gradient(th, axis=1)/ds; U = .5*EI*ds*((kap-kap[0])[:, 5:-5]**2).sum(1)
    dM, dU = np.gradient(M, us), np.gradient(U, us)
    from scipy.integrate import solve_ivp
    K = np.polyfit(us[:20]**2, U[:20], 1)[0]*2; c = 2*zeta*np.sqrt(K*M[0])
    def f(t, y):
        u = np.clip(y[0], 0, 1); m = np.interp(u, us, M)
        return [y[1], (-np.interp(u, us, dU)-.5*np.interp(u, us, dM)*y[1]**2-c*y[1])/m]
    ev = lambda t, y: y[0]
    ev.terminal = True
    s = solve_ivp(f, (0, 5), [1, 0], events=ev, rtol=1e-8, max_step=1e-4)
    return s.t, np.maximum(s.y[0], 0), U[-1]
