"""The turbofan as a list of parts, built from src/engine.json. Wall thicknesses are drawn thicker than real (WALL)."""
import functools, json, os, sys
import numpy as np
from scipy.interpolate import PchipInterpolator
from mesh import *
from scene import part

PI = np.pi
A0, A1 = np.radians(158), np.radians(360)          # casings cover A0..A1; the rest (toward the camera) is cut away
cutface = dict(color=(.83, .82, .80), metal=.25, rough=.38)
M = dict(
    vane=dict(color=(.62, .64, .67), metal=1., rough=.30, brush=.04, brushf=60, smudge=.4),
    cowl=dict(color=(.42, .43, .45), metal=1., rough=.34, brush=.05, brushf=300, smudge=.5, firelit=0.),
    shaft_lp=dict(color=(.80, .74, .64), metal=1., rough=.20, brush=.035, brushf=420, smudge=.3),
    titanium=dict(color=(.50, .49, .475), metal=1., rough=.32, brush=.05, brushf=60, smudge=.5),
    steel=dict(color=(.66, .67, .68), metal=1., rough=.24, brush=.06, brushf=420, smudge=.4),
    dark=dict(color=(.30, .31, .33), metal=1., rough=.36, brush=.05, brushf=420, smudge=.5),
    nickel=dict(color=(.66, .56, .45), metal=1., rough=.31, brush=.05, brushf=60, smudge=.6),
    nickelcase=dict(firelit=.35, color=(.43, .385, .33), metal=1., rough=.36, brush=.08, brushf=420, smudge=.25),
    alu=dict(color=(.86, .87, .88), metal=1., rough=.16, brush=.06, brushf=420, smudge=.4),
    paint=dict(firelit=0., color=(.78, .79, .80), metal=0., rough=.30, brush=0., smudge=.25),
    liner=dict(color=(.20, .215, .235), metal=.6, rough=.42, brush=.05, brushf=300, smudge=.35),
    frame=dict(firelit=0., cut=dict(color=(.10, .11, .125), metal=.5, rough=.5), color=(.10, .11, .125), metal=.55, rough=.45, brush=.03, smudge=.4),
    composite=dict(color=(.055, .060, .068), metal=.0, rough=.26, brush=0., smudge=.5),
    spinner=dict(color=(.035, .038, .043), metal=.1, rough=.22, brush=0., smudge=.2, feat=3),
    ceramic=dict(color=(.37, .32, .26), metal=0., rough=.55, brush=.04, brushf=200, smudge=.5),
    shaft=dict(color=(.72, .72, .73), metal=1., rough=.20, brush=.035, brushf=420, smudge=.3),
    brass=dict(color=(.80, .62, .36), metal=1., rough=.26, brush=.03, smudge=.4),
)


def disk(name, x, r, w, bore, spool, mat='dark', tags=(), rim=.03, web=.35):
    """Turbine-style disk: thick bore, thin web, rim of width w."""
    h, q = w/2, w*web/2; b = min(h*1.1, w*.6)
    p = [(x-b, bore), (x+b, bore), (x+b, bore+.05), (x+q, bore+.09), (x+q, r-rim-.02), (x+h, r-rim), (x+h, r), (x-h, r), (x-h, r-rim), (x-q, r-rim-.02), (x-q, bore+.09), (x-b, bore+.05)]
    return part(name, lathe(p, seg=96, bevel=.002), M[mat], spool=spool, tags=tags)


WALL = .011                                       # drawn wall thickness, m (real ones are 2 to 6 mm)
HERE = os.path.dirname(os.path.abspath(__file__))
E = json.load(open(os.path.join(HERE, '..', 'src', 'engine.json'))); G = E['geometry']
sys.path.insert(0, os.path.join(HERE, '..', 'src'))
sys.dont_write_bytecode, _b = True, sys.dont_write_bytecode
from engine import blade_mesh                      # noqa: E402  one solid blade of a row
sys.dont_write_bytecode = _b
CUTARC = dict(a0=A0, a1=A1)
NAMES = {'fan': 'fan.blades', 'fan outlet guide vane': 'ogv', 'core inlet stator': 'lpc.s0', 'booster rotor': 'lpc.r1', 'booster stator': 'lpc.s1', 'HPT nozzle vane': 'hpt.s1',
         'HPT rotor': 'hpt.r1', 'turbine exit strut': 'lpt.strut'}


def short(n):
    if n in NAMES: return NAMES[n]
    a, *_, k = n.split(); return f"{a.lower()}.{'r' if 'rotor' in n else 's'}{k}"


def I(p, k): return lambda x: np.interp(x, p['x'], p[k])


def blade_data(row, nc, ns, scale=1.):
    """engine.py blade -> mesh with u = distance along the skin from the nose (suction side +, pressure side -), v = span."""
    V, F = blade_mesh(row, nc, ns); m = 2*nc-2; R = V.reshape(ns, m, 3)*scale
    q = F[:(ns-1)*m]; N = smooth_normals(V, np.c_[q[:, [0, 1, 2]], q[:, [0, 2, 3]]].ravel()).reshape(ns, m, 3)
    if N[ns//2, nc//2] @ (R[ns//2, nc//2]-R[ns//2].mean(0)) < 0: N = -N
    idx = np.r_[0:nc, nc-1:m, 0]; R2, N2 = R[:, idx], N[:, idx]; d = np.r_[np.zeros((1, ns)), np.linalg.norm(np.diff(R2, axis=1), axis=2).T].T; s = np.cumsum(d, 1)
    s = np.where(np.arange(m+2) < nc, s, s-s[:, -1:]); M = m+2
    W = np.zeros((ns, M, 9), np.float32); W[..., :3] = R2; W[..., 3:6] = N2; W[..., 6] = s; W[..., 7] = np.linspace(0, 1, ns)[:, None]
    a = (np.arange(ns-1)[:, None]*M+np.r_[0:nc-1, nc:M-1]).ravel(); out = [(W.reshape(-1, 9), np.stack([a, a+1, a+M+1, a, a+M+1, a+M], 1).ravel())]
    for j in (0, ns-1):
        C = np.zeros((m, 9), np.float32); C[:, :3] = R[j]; up = R[j]*[0, 1, 1]; C[:, 3:6] = up/np.linalg.norm(up, axis=1)[:, None]*(1 if j else -1); C[:, 7] = 1 if j else 0
        T = [t for i in range(nc-1) for t in (i, i+1, (m-i-1) % m, i, (m-i-1) % m, (m-i) % m)]; out.append((C, np.array(T)))
    return merge(*out)


def tidy(m, x=0.):
    V = m[0].copy(); V[:, 0] += x; return V, m[1].astype(np.uint32)


def static_arc(n, margin=.35):
    """angles of a full ring of n that survive the cutaway: (count, first angle, span)"""
    d = 2*PI/n; k = np.arange(-1, 2*n); a = k*d; a = a[(a > A0+margin*d) & (a < A1-margin*d)]
    return len(a), a[0], a[-1]-a[0]


@functools.lru_cache(4)
def build(cut=True):
    P = []; add = P.append; arc = CUTARC if cut else {}
    tag = lambda *t: ['engine', *t]
    # --- blade rows
    LOOK = {'fan': ('titanium', 15, 11), 'fan outlet guide vane': ('vane', 10, 5)}
    for r in E['rows']:
        n = r['name']; s = short(n); rot = r['spool'] != 'static'; fam = s.split('.')[0]
        hot = 'PT' in n or 'turbine' in n; mat, nc, ns = LOOK.get(n, ('nickel' if hot else ('titanium' if fam == 'lpc' or s in ('hpc.r1', 'hpc.r2', 'hpc.r3') else 'steel'), 9 if hot else 7, 3 if hot else 4))
        step = {'fan': 'g', 'ogv': 'g', 'lpc': 'g', 'lpt': 'g', 'hpt': 'd', 'hpc': 'c'}[fam]; step = 'b' if s == 'hpc.r1' else step
        tags = tag(fam, 'step_'+step, n, 'rotor' if rot else 'stator', *(['compressor'] if fam in ('hpc', 'lpc') else ['turbine'] if fam in ('hpt', 'lpt') else [] if fam == 'fan' else ['bypass']))
        mesh = tidy(blade_data(r, nc, ns), r['x_centre'])
        if rot or not cut: add(part(s, mesh, M[mat], n=r['count'], spool=r['spool'].lower() if rot else None, tags=tags))
        else: k, a, sp = static_arc(r['count']); add(part(s, mesh, M[mat], n=k, angle=a, span=sp, tags=tags))
    for d in G['discs']:
        s = short(d['row']); fam = s.split('.')[0]; step = 'b' if s == 'hpc.r1' else {'fan': 'g', 'lpc': 'g', 'lpt': 'g', 'hpt': 'd', 'hpc': 'c'}[fam]
        if s == 'fan.blades': continue
        add(disk((s if s != 'fan.blades' else 'fan')+'.disc', d['x'], d['r_rim']+(.012 if fam != 'hpc' else .010), d['rim_width']*1.05, d['r_bore'], d['spool'].lower(), {'hpt': 'nickel', 'lpt': 'dark', 'hpc': 'dark', 'lpc': 'titanium'}[fam],
                 tags=tag(fam, 'step_'+step, 'rotor', 'disc', 'turbine' if fam in ('hpt', 'lpt') else 'compressor'), rim=min(.03, d['rim_width']), web=max(.3, d['web_thickness']/d['rim_width'])))
    hub, tip = I(G['core_gas_path'], 'r_hub'), I(G['core_gas_path'], 'r_tip')
    wall = lambda name, x0, x1, f, th, mat, tags, spool=None, n=16, **k: add(part(name, shell(np.linspace(x0, x1, n), f(np.linspace(x0, x1, n)), th, bevel=.002, seg=104, **({} if spool else arc), **k), M[mat], spool=spool, tags=tag(*tags)))
    # --- fan nose, hub
    sp = G['spinner']; add(part('fan.spinner', lathe(np.r_[np.c_[sp['x'], sp['r']], [(sp['x'][-1], 0)]], bevel=0, seg=104), M['spinner'], spool='lp', tags=tag('fan', 'step_g', 'rotor')))
    x = np.linspace(-.103, .105, 12); add(part('fan.hub', lathe(np.r_[np.c_[x, np.interp(x, [-.103, .103], [.300, .345])], [(.105, .24), (.02, .06), (-.02, .06), (-.103, .22)]], seg=104), M['titanium'], spool='lp', tags=tag('fan', 'step_g', 'rotor')))
    wall('lpc.drum', .11, .395, hub, .014, 'titanium', ('lpc', 'compressor', 'step_g', 'rotor'), 'lp')
    wall('lpc.hubwall', .40, .738, hub, .010, 'steel', ('casing', 'core', 'step_g'))
    # --- nacelle: polished lip, outer skin, inner barrel, frames
    no, ni = I(G['nacelle_outer'], 'r'), I(G['intake'], 'r'); bo = I(G['bypass_path'], 'r_outer'); fi = lambda x: np.where(x < .12, ni(x), np.where(x < .196, 1.0+(x-.12)*.022, bo(x))); fo = no
    xl = -.47; x = np.linspace(-.6, xl, 26)**1.; x = -.6+.13*np.linspace(0, 1, 26)**2.2
    add(part('nacelle.lip', lathe(np.r_[np.c_[x[::-1], fi(x[::-1])], np.c_[x[1:], fo(x[1:])]], bevel=0, seg=104, **arc), M['alu'], tags=tag('nacelle', 'step_g')))
    x = np.linspace(xl, 1.795, 30); sk = np.clip((fo(x)-fi(x))*.42, .003, .020)
    add(part('nacelle', shell(x, fo(x), sk, bevel=.003, seg=104, **arc), M['paint'], tags=tag('nacelle', 'step_g')))
    add(part('nacelle.liner', shell(x, fi(x)+sk*1.2, sk*1.2, bevel=.003, seg=104, **arc), M['liner'], tags=tag('nacelle', 'step_g')))
    add(part('nacelle.frames', merge(*[lathe([(q-.009, fi(q)+.018), (q+.009, fi(q)+.018), (q+.009, fo(q)-.010), (q-.009, fo(q)-.010)], bevel=.002, seg=104, **arc) for q in (-.455, -.17, .115, .40, .685, .97, 1.22)]), M['frame'], tags=tag('nacelle', 'step_g')))
    # --- core: splitter lip, inner bypass wall, core cowl, frames
    bi, cc = I(G['bypass_path'], 'r_inner'), I(G['core_cowl'], 'r'); fc = lambda x: np.where(x < .196, .452+(x-.185)*.2, np.where(x < 1.8, bi(x), cc(x)))
    x = np.linspace(.186, 2.678, 44); add(part('cowl', shell(x, fc(x), .010, bevel=.002, seg=104, **arc), M['cowl'], tags=tag('casing', 'cowl', 'step_g')))
    wall('core.shroud', .188, .72, lambda x: tip(x)+.010, .010, 'steel', ('casing', 'core', 'step_g'))
    add(part('cowl.frames', merge(*[lathe([(q-.006, fc(q)-.045), (q+.006, fc(q)-.045), (q+.006, fc(q)-.010), (q-.006, fc(q)-.010)], bevel=.002, seg=104, **arc) for q in np.linspace(.62, 2.3, 8)]), M['frame'], tags=tag('casing', 'cowl', 'step_g')))
    # --- the tube, its flanges, the compressor's inner shroud
    t = G['core_tube']; (x0, x1), r = t['x'], t['r_inner']
    add(part('tube', lathe([(x0, r), (x1, r), (x1, r+WALL), (x0, r+WALL)], bevel=.0025, seg=104, **arc), M['steel'], tags=tag('tube', 'casing', 'core', 'step_a')))
    for i, q in enumerate((x0+.008, x1-.008)):
        add(part(f'tube.flange{i}', lathe([(q-.008, r+WALL-.002), (q+.008, r+WALL-.002), (q+.008, r+.042), (q-.008, r+.042)], bevel=.002, seg=104, **arc), M['steel'], tags=tag('tube', 'casing', 'core', 'step_a')))
        b = bolt(0, r+.028, .0068); b[0][:, 0] = b[0][:, 0]*(-1 if i else 1)+q+(-.008 if i else .008); b[0][:, 3] *= -1 if i else 1
        k, a, s = static_arc(40); add(part(f'tube.bolts{i}', b, M['dark'], n=k, angle=a, span=s, tags=tag('tube', 'casing', 'core', 'step_a')))
    for q in (1.02, 1.40): add(part(f'tube.rib{q}', lathe([(q-.005, r+WALL-.002), (q+.005, r+WALL-.002), (q+.005, r+.026), (q-.005, r+.026)], bevel=.0015, seg=104, **arc), M['steel'], tags=tag('tube', 'casing', 'core', 'step_a')))
    c = G['compressor_shroud']; x, ri = np.array(c['x']), np.array(c['r_inner']); ro = np.minimum(np.maximum(np.array(c['r_outer']), ri+.006), r)
    add(part('hpc.shroud', lathe(np.r_[np.c_[x, ri], np.c_[x, ro][::-1]], bevel=.0008, seg=104, **arc), M['steel'], tags=tag('casing', 'hpc', 'compressor', 'step_c')))
    # --- high-pressure drum and the shafts
    d = G['hp_drum']; x = np.array(d['x']); wall('hpc.drum', x[0], x[-1], I(d, 'r_outer'), d['thickness'], 'steel', ('hpc', 'compressor', 'rotor', 'step_c'), 'hp', n=34)
    s = G['hp_shaft']; a, b = s['r_inner'], s['r_outer']; cone = lambda n, x0, r0, x1, r1, st, mat='steel': add(part(n, lathe([(x0, r0-.009), (x0, r0), (x1, r1), (x1, r1-.009)], bevel=0, seg=104), M[mat], spool='hp', tags=tag('shaft', 'rotor', 'step_'+st)))
    for n, u, v, st in (('shaft.hp.front', s['x'][0], .86, 'b'), ('shaft.hp', .86, s['x'][1], 'd')): add(part(n, lathe([(u, a), (v, a), (v, b), (u, b)], bevel=0 if n == 'shaft.hp' else .002, seg=104), M['shaft'], spool='hp', tags=tag('shaft', 'rotor', 'step_'+st)))
    cone('shaft.hp.cone', 1.39, .226, 1.47, .092, 'c')
    s = G['lp_shaft']; add(part('shaft.lp', lathe([(s['x'][0], s['r_inner']), (s['x'][1], s['r_inner']), (s['x'][1], s['r_outer']), (s['x'][0], s['r_outer'])], seg=104), M['shaft_lp'], spool='lp', tags=tag('shaft', 'rotor', 'step_g')))
    # --- turbine walls and exhaust
    P.extend(combustor(arc))
    wall('hpt.hubwall', 1.748, 1.798, hub, .010, 'nickelcase', ('casing', 'turbine', 'step_d')); wall('hpt.shroud', 1.748, 1.856, lambda x: np.minimum(tip(x)+.008, r), .008, 'nickelcase', ('casing', 'turbine', 'step_d'))
    wall('lpt.duct', 1.845, 2.03, hub, .010, 'nickelcase', ('casing', 'turbine', 'step_g')); wall('lpt.drum', 2.034, 2.325, lambda x: hub(x)-.001, .012, 'nickel', ('lpt', 'turbine', 'rotor', 'step_g'), 'lp')
    c = G['lpt_casing']; add(part('lpt.casing', shell(np.array(c['x']), np.array(c['r_inner'])+.010, .010, bevel=.002, seg=104, **arc), M['nickelcase'], tags=tag('casing', 'turbine', 'lpt', 'step_g')))
    add(part('exhaust.hub', shell(np.linspace(2.33, 2.681, 20), hub(np.linspace(2.33, 2.681, 20)), .010, bevel=0, seg=104), M['nickelcase'], tags=tag('exhaust', 'step_g'))); wall('exhaust.nozzle', 2.42, 2.676, lambda x: tip(x)+.008, .008, 'nickelcase', ('exhaust', 'casing', 'step_g'))
    c = G['exhaust_cone']; add(part('exhaust.cone', lathe(np.r_[np.c_[c['x'], np.maximum(c['r'], 0)], [(c['x'][0], 0)]], bevel=0, seg=104), M['nickelcase'], tags=tag('exhaust', 'step_g')))
    return P


def combustor(arc):
    """Annular can, dome, 18 injectors, inner casing, diffuser walls."""
    C = E['combustor']; P = []; T = ['engine', 'combustor', 'step_e']; x = np.array(C['liner_x']); ro, ri = np.array(C['liner_r_outer']), np.array(C['liner_r_inner']); th = .0038
    for w, r0 in (('outer', ro+th), ('inner', ri)):
        holes = [(h['x'], h['count'], h['diameter']/2, h['phase']) for h in C['holes'] if h['wall'] == w]+[(h['x'], 120 if w == 'outer' else 80, .0021, 0.) for h in C['cooling_slots'] if h['wall'] == w]
        q = np.linspace(x[0], x[-1], 22); P.append(part('liner.'+w, shell(q, np.interp(q, x, r0), th, bevel=0, seg=104, **arc), dict(M['ceramic'], holes=holes), tags=T+['liner']))
    D = C['dome']; d, a, b = D['x'], D['r_inner'], D['r_outer']
    P.append(part('liner.dome', lathe([(d-.004, a-.003), (d+.001, a-.003), (d+.001, b+.004), (d-.004, b+.004)], bevel=.001, seg=104, **arc), M['nickel'], tags=T+['liner']))
    J = C['injectors']; m = J['r']; k, a0, span = static_arc(J['count'], .30); R1 = J['swirler_r_outer']; tg = T+['injector']
    sw = lathe([(d-.016, .008), (d+.005, .010), (d+.005, R1), (d-.003, R1+.003), (d-.016, R1-.004)], seg=20, bevel=.001); sw[0][:, 1] += m; P.append(part('injector.swirlers', sw, M['brass'], n=k, angle=a0, span=span, tags=tg))
    s = np.linspace(0, 1, 18)[:, None]; p0, p1, p2 = np.array([d-.030, .385, 0]), np.array([d-.036, m+.01, 0]), np.array([d-.010, m, 0])
    P.append(part('injector.stems', tube((1-s)**2*p0+2*s*(1-s)*p1+s*s*p2, .0048), M['brass'], n=k, angle=a0, span=span, tags=tg))
    q = lathe([(0, .0), (0, .016), (.012, .016), (.012, .0105), (.030, .0095), (.030, 0)], seg=14, bevel=.001); W = q[0].copy(); V = q[0]
    W[:, 0] = d-.030+V[:, 1]; W[:, 1] = .355+V[:, 0]; W[:, 3], W[:, 4] = V[:, 4], V[:, 3]; P.append(part('injector.bosses', (W, q[1]), M['steel'], n=k, angle=a0, span=span, tags=tg))
    f = PchipInterpolator(C['inner_casing_x'], C['inner_casing_r']); x = np.linspace(C['inner_casing_x'][0], C['inner_casing_x'][-1], 30); P.append(part('combustor.inner', shell(x, f(x), .008, bevel=.0015, seg=104, **arc), M['nickelcase'], tags=T+['casing']))
    D = C['diffuser']; x = [D['x_in'], D['x_out']]
    P.append(part('combustor.diffuser_in', shell(x, [D['r_in'][0], D['r_out'][0]], .006, bevel=.001, seg=104, **arc), M['steel'], tags=T+['diffuser'])); P.append(part('combustor.diffuser_out', shell(x, [D['r_in'][1]+.006, D['r_out'][1]+.006], .006, bevel=.001, seg=104, **arc), M['steel'], tags=T+['diffuser']))
    return P


STEPS = 'abcdefg'
def upto(step):
    """tags of everything present at a story step (a = bare tube ... g = the turbofan)"""
    return {'step_'+c for c in STEPS[:STEPS.index(step)+1]}


# --- air: colour index and drawn speed from the 1D flow
def _heat(T, burnt):
    """0 pale blue (outside air), .6 deeper blue, 1 violet (compressor exit), 1.4 orange, 2 to 3 yellow-white"""
    return np.interp(T, [780, 1000, 1300, 1900, 2120], [1.38, 1.55, 1.85, 2.7, 3.0]) if burnt else np.interp(T, [290, 330, 600, 890], [0, .12, .6, 1.])


def stations(which='core', x0=-1.4, x1=4.2, x_fire=None, swirl=True):
    """[(x, r_in, r_out, colour, drawn speed)] and swirl(x) = v_theta / v_axial, for flow.Annulus.
    x_fire: where the air burns (default: the flame in the can)."""
    f = E['flow'][which]; x = np.array(f['x']); xf = E['combustor']['flame']['x_start']+.012 if x_fire is None else x_fire; h, t = np.array(f['r_hub' if 'r_hub' in f else 'r_inner']), np.array(f['r_tip' if 'r_tip' in f else 'r_outer'])
    s = []; X = np.unique(np.r_[np.linspace(x[0], x[-1], 110), xf-.004, xf+.02])
    for q in X:
        T = np.interp(q, x, f['T']); hot = which == 'core' and q > xf; v = 1.5*(np.interp(q, x, f['v_axial'])/160)**.6; s.append((q, np.interp(q, x, h), np.interp(q, x, t), _heat(T, hot), max(v, .35)))
    a, b = s[0], s[-1]; s = [(q[0], q[1]*np.interp(q[0], [-1., -.10], [.15, 1.]) if q[0] < -.10 else q[1], *q[2:]) for q in s]; s.insert(0, (x0, s[0][1]*.5, a[2]*(1.12 if which == 'bypass' else 1.05), 0, 1.4))
    s += [(b[0]+.35, b[1]*.45, b[2]*1.0, b[3], b[4]), (x1, .03 if which == 'core' else b[1]*.72, b[2]*(1.06 if which == 'core' else 1.08), max(b[3]-.05, 1.37) if which == 'core' else 0, b[4]*.9)]
    vt, va = np.array(f['v_theta']), np.array(f['v_axial']); lim = (vt/va).clip(-1.5, 1.5)
    return s, (lambda xx, t: np.interp(xx, x, lim, left=0, right=0)) if swirl else 0.


def can_fire(dens=1.):
    """fire.Fire stations for the flame inside the finished can, thinning into hot gas through the turbine"""
    C = E['combustor']; o, i = (lambda q: float(np.interp(q, C['liner_x'], C['liner_r_outer']))), (lambda q: float(np.interp(q, C['liner_x'], C['liner_r_inner']))); hub, tip = I(G['core_gas_path'], 'r_hub'), I(G['core_gas_path'], 'r_tip')
    s = [(x, i(x)+.004, o(x)-.004, d*dens, T) for x, d, T in ((1.503, 0, 1.), (1.515, 1, 1.08), (1.57, 1, 1.05), (1.63, .95, .90), (1.70, .65, .74))]
    return s+[(x, float(hub(x)), float(tip(x)), d*dens, T) for x, d, T in ((1.78, .42, .62), (1.95, .30, .54), (2.3, .24, .47), (2.68, .22, .43))]+[(3.0, .02, .54, .16, .38), (3.35, .02, .50, 0, .3)]


CELLS = (2*PI/18, 0.)                             # one flame per injector


# --- the cooled turbine blade, 25 times life size
S = 25.


@functools.lru_cache(4)
def cooled_blade_row(n=5):
    """Hero 'blade' in the middle, 'neighbour*' beside it, on a platform. Leading edge at x = -.5, root r = 7.64, tip r = 8.43."""
    B = E['cooled_hpt_blade']; row = next(r for r in E['rows'] if r['name'] == B['row']); nc, ns = 48, 22; V, Ix = blade_data(row, nc, ns, S); M2 = 2*nc
    T = np.array(B['temperature']['suction']['uncooled']); prof = np.interp(np.linspace(0, 1, ns), B['temperature']['span'], T.mean(1)); V = V.copy()
    V[:ns*M2, 8] = -np.repeat((prof-1450)/233, M2).clip(.01, 1); keep = Ix.reshape(-1, 3); side = keep[(keep < ns*M2).all(1)]      # drop solid caps
    # film rows: distance from the nose along the skin, first hole's span, pitch, side
    L = B['outer_loops'][2]; P2 = np.array(L['loop_x_t']); k = len(P2)//2+1; rows = []; names = []
    fine = lambda A: np.stack([np.interp(np.linspace(0, len(A)-1, 1500), np.arange(len(A)), A[:, j]) for j in (0, 1)], 1)
    from itertools import groupby
    for (nm, sd), g in groupby(B['holes'], key=lambda h: (h['row'], h['side'])):
        g = list(g); h = g[len(g)//2]; cv = fine(P2[:k] if sd == 'suction' else np.r_[P2[:1], P2[k-1:][::-1]]); arc_ = np.r_[0, np.cumsum(np.hypot(*np.diff(cv, axis=0).T))]
        sp = h['span']; lo = min(int(sp*4), 3); f = sp*4-lo; loc = np.array(B['outer_loops'][lo]['loop_x_t'])*(1-f)+np.array(B['outer_loops'][lo+1]['loop_x_t'])*f
        cv = fine(loc[:k] if sd == 'suction' else np.r_[loc[:1], loc[k-1:][::-1]]); arc_ = np.r_[0, np.cumsum(np.hypot(*np.diff(cv, axis=0).T))]; j = np.argmin(np.hypot(cv[:, 0]-h['x'], cv[:, 1]-h['t']))
        rows.append(((1 if sd == 'suction' else -1)*max(arc_[j], 2e-5)*S, g[0]['span'], g[1]['span']-g[0]['span'], float(len(g))))
    r1 = row['r_tip_le']; mat = dict(color=(.62, .575, .52), metal=1., rough=.33, brush=.02, brushf=60, smudge=.30, feat=2, film_rows=rows, cools=S*(row['r_tip']-row['r_hub']), coolr=.0007*S/2*1.25, cut=dict(color=(.60, .58, .54), metal=.9, rough=.30))
    # tip cut face with the five passages open, plus the passage walls
    out = np.array(B['outer_loops'][-1]['loop_x_t']); pas = [np.array(p['loops_x_t'][-1]) for p in B['passages'].values()]; ring = V[(ns-1)*M2:ns*M2, :3]
    rt = lambda q: np.interp(q, [out[:, 0].min(), out[:, 0].max()], [row['r_tip_le'], row['r_tip_te']])+row['tip_offset']
    def lift(Q, dr=0.): r = rt(Q[:, 0])-dr; a = Q[:, 1]/r; return np.c_[Q[:, 0], r*np.cos(a), r*np.sin(a)]*S
    tri = _face_with_holes(out, pas); pts = tri.reshape(-1, 2); F = np.zeros((len(pts), 9), np.float32); F[:, :3] = lift(pts); F[:, 4] = 1; F[:, 8] = 1; W = []
    for p in pas:
        m = len(p); c = p.mean(0); e = np.roll(p, -1, 0)-np.roll(p, 1, 0); nn = np.c_[e[:, 1], -e[:, 0]]; nn /= np.linalg.norm(nn, axis=1)[:, None]+1e-12; nn *= np.sign(np.sum((c-p)*nn, 1))[:, None]
        Z = np.zeros((2, m, 9), np.float32); Z[0, :, :3] = lift(p); Z[1, :, :3] = lift(p, .014); Z[..., 3] = nn[:, 0]; Z[..., 5] = nn[:, 1]; i = np.arange(m); j = (i+1) % m; W.append((Z.reshape(-1, 9), np.stack([i, j, j+m, i, j+m, i+m], 1).ravel()))
    skin = (V[:ns*M2], side.ravel()); face = (F, np.arange(len(F))); da = 2*PI/row['count']; Pp = []
    inner = dict(color=(.20, .27, .36), metal=.4, rough=.5)
    for i in range(n):
        hero = i == n//2; nm = 'blade' if hero else f'neighbour{i}'; tg = ['blade' if hero else 'neighbour']; a = (i-n//2)*da
        Pp.append(part(nm, merge(skin, face), mat, angle=a, tags=tg)); Pp.append(part(nm+'.passages', tidy(merge(*W)), inner, angle=a, tags=tg+['passages']))
    hub = [(q*S, np.interp(q, [-.02, .02], [row['r_hub_le'], row['r_hub_te']])*S) for q in (-.055, .055)]
    Pp.append(part('platform', lathe([(hub[0][0], 7.2), (hub[1][0], 7.2), hub[1], hub[0]], a0=-.42, a1=.42, seg=900, bevel=.012), dict(M['nickel'], color=(.28, .25, .22), brush=.0, rough=.42, smudge=.15), tags=['platform']))
    return Pp


def _face_with_holes(out, holes):
    """Triangles [n,3,2] of a closed outline minus closed holes (constrained by rejecting triangles inside holes)."""
    from scipy.spatial import Delaunay
    from matplotlib.path import Path
    dens = lambda c, n: np.concatenate([np.linspace(c[i], c[(i+1) % len(c)], n, endpoint=False) for i in range(len(c))])
    H = [dens(h, 4) for h in holes]; O = dens(out, 4); T = Delaunay(np.concatenate([O, *H])); P = T.points[T.simplices]; c = P.mean(1)
    ok = Path(out).contains_points(c)
    for h in holes: ok &= ~Path(h).contains_points(c)
    return P[ok]


def _mean_line(f):
    """camber line of the big blade at span f: x, t, half thickness across t (all times S)"""
    L = E['cooled_hpt_blade']['outer_loops']; lo = min(int(f*4), 3); w = f*4-lo; P2 = (np.array(L[lo]['loop_x_t'])*(1-w)+np.array(L[lo+1]['loop_x_t'])*w)*S; k = len(P2)//2+1
    a, b = P2[:k], np.r_[P2[k-1:], P2[:1]][::-1]; i0, i1 = np.argmin(a[:, 0]), np.argmax(a[:, 0]); x = np.linspace(max(a[:, 0].min(), b[:, 0].min())+1e-4, min(a[:, 0].max(), b[:, 0].max())-1e-4, 120)
    s = lambda c: (lambda o: np.interp(x, c[o, 0], c[o, 1]))(np.argsort(c[:, 0])); u, v = s(a), s(b); return x, .5*(u+v), .5*abs(u-v)


def hot_paths(n=320, m=110, seed=4, x0=-1.5, x1=1.1, temp=(2.0, 2.9), fmax=1.12):
    """Hot gas streaming between the big blades (blades standing still in the picture)."""
    rng = np.random.default_rng(seed); x = np.linspace(x0, x1, m); P = np.zeros((n, m, 4), np.float32); da = 2*PI/44; r0, r1 = 7.64, 8.43
    for i in range(n):
        f = rng.uniform(.03, fmax); g = rng.random(); k = rng.integers(-3, 3); X, T, h = _mean_line(min(f, 1.)); r = r0+(r1-r0)*f; s0 = (T[14]-T[2])/(X[14]-X[2]); s1 = (T[-3]-T[-15])/(X[-3]-X[-15])
        tt = np.where(x < X[0], T[0]+(x-X[0])*s0, np.where(x > X[-1], T[-1]+(x-X[-1])*s1, np.interp(x, X, T))); hh = np.interp(x, X, h, left=0, right=0)*(f < 1.); p = da*r
        tt = np.convolve(np.pad(tt, 5, 'reflect', reflect_type='odd'), np.ones(11)/11, 'valid'); a = (tt+hh+.03+g*(p-2*hh-.06))/r+k*da; P[i] = np.c_[x, r*np.cos(a), r*np.sin(a), np.full(m, rng.uniform(*temp))]
    ds = np.linalg.norm(np.diff(P[..., :3], axis=1), axis=2); q = np.concatenate([np.zeros((n, 1)), np.cumsum(ds, 1)], 1)              # equal steps in time at constant speed
    for i in range(n): u = np.linspace(0, q[i, -1], m); P[i, :, :3] = np.stack([np.interp(u, q[i], P[i, :, j]) for j in range(3)], 1)
    return P


def film_paths(m=64, seed=2):
    """Cool air from every film hole, hugging the skin to the trailing edge."""
    rng = np.random.default_rng(seed); out = []
    for h in E['cooled_hpt_blade']['holes']:
        f = h['span']; L = E['cooled_hpt_blade']['outer_loops']; lo = min(int(f*4), 3); w = f*4-lo; P2 = (np.array(L[lo]['loop_x_t'])*(1-w)+np.array(L[lo+1]['loop_x_t'])*w)*S; k = len(P2)//2+1
        c = P2[:k] if h['side'] == 'suction' else np.r_[P2[k-1:], P2[:1]][::-1]; j = np.argmin(np.hypot(c[:, 0]-h['x']*S, c[:, 1]-h['t']*S)); c = c[j:]
        if len(c) < 5: continue
        for rep in range(2):
            e = np.gradient(c, axis=0); nn = np.c_[-e[:, 1], e[:, 0]]; nn /= np.linalg.norm(nn, axis=1)[:, None]; nn *= 1 if h['side'] == 'suction' else -1; q = np.r_[0, np.cumsum(np.hypot(*np.diff(c, axis=0).T))]
            Q = c+nn*(.006+.030*rng.uniform(.3, 1.3)*np.sqrt(q/q[-1]))[:, None]; tail = Q[-1]+(Q[-1]-Q[-4])/np.linalg.norm(Q[-1]-Q[-4])*np.linspace(.03, .30, 8)[:, None]; Q = np.r_[Q, tail]; q = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]
            u = np.linspace(0, q[-1], m); X, T = np.interp(u, q, Q[:, 0]), np.interp(u, q, Q[:, 1]); r = 7.64+.794*f+(.03*(1-np.exp(-u*9)) if h['dir_r'] else 0)+.010*np.sin(u*4+rng.random()*6)*u; a = T/r
            out.append(np.c_[X, r*np.cos(a), r*np.sin(a), np.full(m, .05)])
    return np.array(out, np.float32)
