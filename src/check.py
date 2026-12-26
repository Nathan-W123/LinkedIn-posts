"""Checks geometry, meshing, contact and energy; draws preview/escapement.png and preview/layout.png.  python check.py  (~1 min)
python check.py --img  : images only"""
import sys, os
import numpy as np
from shapely.geometry import Polygon, Point, LineString
from shapely import affinity, STRtree
import geometry as G, motion as M
P = G.parts(); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'preview'); D2 = 180/np.pi
rows = []
def row(name, val, ok): rows.append((name, val, ok)); print(f"{'ok  ' if ok else 'FAIL'} {name:<46} {val}")
def W(n, q): return G.world(P[n], q[P[n]['moves']])
def depth(a, b):
    """penetration depth of two outlines: deepest boundary point of one inside the other"""
    i = a.intersection(b)
    if i.is_empty or i.area < 1e-9: return 0.
    v = [Point(p) for g in getattr(i, 'geoms', [i]) if g.area > 0 for p in g.exterior.coords]
    return max(min(max(a.boundary.distance(p), b.boundary.distance(p)), 9) for p in v) if v else 0.

def meshes():
    prs = [('barrel_teeth', 'center_pinion', 84), ('center_wheel', 'third_pinion', 80), ('third_wheel', 'fourth_pinion', 75),
           ('fourth_wheel', 'escape_pinion', 70), ('cannon_pinion', 'minute_wheel', 10), ('minute_pinion', 'hour_wheel', 8)]
    for a, b, z in prs:
        # one pitch of gear a: drive the train through the escape angle that moves it by 2 pi/z
        q0 = G.train_angles(0.); q1 = G.train_angles(1.); rate = abs(q1[P[a]['moves']]-q0[P[a]['moves']])
        mx, gmin, gmax = 0., 9, 0
        for x in np.linspace(0, 2*np.pi/z/rate, 61):
            q = G.train_angles(x); A, B = W(a, q), W(b, q); mx = max(mx, depth(A, B)); d = A.distance(B); gmin = min(gmin, d); gmax = max(gmax, d)
        row(f'mesh {a}/{b}', f'overlap {mx*1000:.2f} um, flank gap {gmin*1000:.1f}..{gmax*1000:.1f} um', mx < .001 and gmax < .02)

def cycle():
    m = dict(stone=0, pin=0, fork=0, guard=0, bank=0); gr = 9
    fine = np.concatenate([np.arange(a, b, 1e-4) for a, b in ((.092, .114), (.292, .314))]); ts = np.concatenate([np.linspace(0, .4, 81), fine])
    for t in ts:
        q = M.state(t)['angles']; e = W('escape_wheel', q); f = W('fork', q)
        for s in ('stone_entry', 'stone_exit'):
            i = Polygon(G.rot(G.STONE_IN if 'entry' in s else G.STONE_OUT, q['fork'])+G.PIVOTS['fork']).intersection(e)
            m['stone'] = max(m['stone'], 0 if i.is_empty else depth(i.buffer(0), e))
        m['pin'] = max(m['pin'], depth(W('impulse_pin', q), f)); m['fork'] = max(m['fork'], depth(f, e))
        g, r = W('guard_pin', q), W('roller_table', q); m['guard'] = max(m['guard'], depth(g, r)); gr = min(gr, g.distance(r))
        for b in 'ab': m['bank'] = max(m['bank'], depth(W('banking_pin_'+b, q), f))
    row('stones / escape teeth, max overlap', f"{m['stone']*1000:.2f} um", m['stone'] < .005)
    row('impulse pin / fork', f"{m['pin']*1000:.2f} um", m['pin'] < .005)
    row('fork body / escape wheel', f"{m['fork']*1000:.2f} um", m['fork'] == 0)
    row('guard pin / roller', f"{m['guard']*1000:.2f} um, min gap {gr*1000:.0f} um", m['guard'] == 0)
    row('banking pins / fork', f"{m['bank']*1000:.2f} um", m['bank'] < .005)

def layers():
    """every pair of parts on different bodies that share a z range must not touch, over running, a full hour of train phases and a balance swing"""
    names = list(P); bad = {}
    body = lambda n: P[n]['moves']
    mesh_ok = {frozenset(x) for x in [('barrel_teeth', 'center_pinion'), ('center_wheel', 'third_pinion'), ('third_wheel', 'fourth_pinion'), ('fourth_wheel', 'escape_pinion'),
               ('cannon_pinion', 'minute_wheel'), ('minute_pinion', 'hour_wheel'), ('escape_wheel', 'fork'), ('escape_wheel', 'stone_entry'), ('escape_wheel', 'stone_exit'),
               ('fork', 'impulse_pin'), ('guard_pin', 'roller_table'), ('banking_pin_a', 'fork'), ('banking_pin_b', 'fork')]}      # checked in motion above
    pairs = [(a, b) for i, a in enumerate(names) for b in names[i+1:] if body(a) != body(b) and frozenset((a, b)) not in mesh_ok
             and min(P[a]['z1'], P[b]['z1'])-max(P[a]['z0'], P[b]['z0']) > 1e-6]
    def swept(n):
        p = P[n]
        if not body(n): return G.world(p)
        r = np.hypot(*p['outline'].T); ro = r.max(); s = Point(p['pivot']).buffer(ro+1e-3, 128)
        ri = min((np.hypot(*h.T).min() for h in p['holes'] if Polygon(h).contains(Point(0, 0))), default=0)
        if not Polygon(p['outline']).contains(Point(0, 0)): ri = Polygon(p['outline']).distance(Point(0, 0))
        return s.difference(Point(p['pivot']).buffer(ri-1e-3, 128)) if ri > 0 else s
    q = [M.state(t)['angles'] for t in (0, .1, .2, .3)]
    for a, b in pairs:
        o = 0.
        for x in (q if 'fork' in (body(a), body(b)) else q[:1]):
            A, B = [W(n, x) if body(n) == 'fork' else swept(n) for n in (a, b)]; o = max(o, A.intersection(B).area)
        if o > 1e-5: bad[(a, b)] = o
    for k in list(bad):                              # concentric posts through hubs etc. are listed if real
        print('   touching:', k, round(bad[k], 4))
    row(f'layer check, {len(pairs)} pairs sharing z, swept', f'{len(bad)} collisions', not bad)
    # springs
    worst = 9
    for w in np.linspace(0, 1, 21):
        c = G.mainspring(w, 0, 3000); r = np.hypot(*c.T); th = np.unwrap(np.arctan2(c[:, 1], c[:, 0])); gap = np.interp(th-2*np.pi, th[::-1], r[::-1])-r
        worst = min(worst, gap[th-2*np.pi > th[-1]].min()); L = np.hypot(*np.diff(c, axis=0).T).sum()
        if abs(L/G.MS_LEN-1) > .005 or r.max()+G.MS_T/2 > G.R_DRUM_IN or r.min()-G.MS_T/2 < G.R_ARBOR-1e-6: worst = -1; print('spring', w, L, r.max(), r.min())
    row('mainspring coil spacing (strip 0.200)', f'{worst:.3f} mm min, length {G.MS_LEN:.0f} constant <0.5%', worst >= G.MS_T)
    worst, Ls = 9, []
    A = float(M._d('run')['amp'].max())
    for b in np.linspace(-A, A, 25):
        c = G.hairspring(b, 3000); r = np.hypot(*c.T); th = np.unwrap(np.arctan2(c[:, 1], c[:, 0])); gap = np.interp(th-2*np.pi, th[::-1], r[::-1])-r
        worst = min(worst, gap[th-2*np.pi > th[-1]].min()); Ls.append(np.hypot(*np.diff(c, axis=0).T).sum())
    row(f'hairspring coil spacing (strip {G.HS_T}) +-{A*D2:.0f} deg', f'{worst:.3f} mm min, length change {100*(max(Ls)/min(Ls)-1):.2f}%', worst > G.HS_T and max(Ls)/min(Ls) < 1.005)

def ratios():
    a, b = G.train_angles(0.), G.train_angles(1.); r = {k: b[k]-a[k] for k in a}
    v = r['fourth']/r['center']; row('fourth : centre', f'{v:.6f}', abs(v-60) < 1e-9)
    v = r['center']/r['hour']; row('minute : hour', f'{v:.6f}', abs(v-12) < 1e-9)
    s = lambda t: M.state(t)['angles']
    v = -(s(60.)['seconds_hand']-s(0.)['seconds_hand'])/(2*np.pi); row('seconds hand turns in 60 s of motion', f'{v:.6f} (clockwise)', abs(v-1) < 1e-9)
    v = -(s(3600.)['minute_hand']-s(0.)['minute_hand'])/(2*np.pi); row('minute hand turns in 3600 s', f'{v:.6f} (clockwise)', abs(v-1) < 1e-9)
    v = max(abs(s(.4)[k]-s(0)[k]) for k in ('balance', 'fork')); row('loop closure over 0.4 s (balance, fork)', f'{v:.1e} rad', v < 1e-9)

def energy():
    import dynamics as D
    d = M._d('run'); A = d['amp']; row('free-running period before trim', f"{float(d['period'])*1e3:.4f} ms -> {7200/float(d['period']):.1f} beats/h", abs(d['period']/.4-1) < 2e-5)
    row('amplitude', f'+{A[0]*D2:.1f} / -{A[1]*D2:.1f} deg', 270 < A.min()*D2 and A.max()*D2 < 300)
    a = A.mean(); an = np.pi*D.C_BAL*2*np.pi/.4*a*a+4*D.T_COUL*a                      # analytic loss of a cycle
    row('balance loss per cycle: model / analytic', f"{float(d['Ebal'])*1e3:.4f} / {an*1e3:.4f} uJ", abs(d['Ebal']/an-1) < .01)
    row('train work per cycle vs Tw x 24 deg', f"{float(d['Ein'])*1e3:.4f} / {float(d['Tw'])*24*G.D2R*1e3:.4f} uJ, {100*float(d['Ebal']/d['Ein']):.0f}% reaches the balance", abs(d['Ein']/(d['Tw']*24*G.D2R)-1) < 1e-3)
    e = M.events(0, .4); lift = lambda t: M.state(t)['balance_beta']*D2
    print('   events ms:', ', '.join(f'{k}/{s} {t*1e3:.2f} ({lift(t):+.0f} deg)' for t, k, s in e))
    psi = d['psi']; i = (np.arange(len(psi))*2e-5 > .09) & (np.arange(len(psi))*2e-5 < .1); print(f'   recoil at unlocking {(psi[0]-psi[i].min())*D2:.2f} deg')
    print(f"   race {M.DUR['race']:.1f} s, top {M._d('race')['w'].max()*9.549:.0f} rpm at the escape wheel; bare spring {M.DUR['spring']*1e3:.0f} ms")
    dd = M._d('decay'); am = dd['amp']; print('   decay: 1/e %.1f s, half %.1f s, stop %.0f s' % tuple(dd['t'][np.argmax(am < am[0]*x)] for x in (np.exp(-1), .5, 1e-9)))

COL = dict(brass='#d8b45a', steel='#98a3b0', blued='#27408f', ruby='#d3123c', plate='#c9c9c4', gold='#e59a1c', dial='#f3efe4')
def images():
    import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
    from matplotlib.path import Path; from matplotlib.patches import PathPatch
    from shapely.geometry.polygon import orient
    def patch(ax, poly, c, z, a=1, lw=.4):
        poly = orient(poly)
        v, cd = [], []
        for r in [poly.exterior]+list(poly.interiors): x = np.array(r.coords); v.append(x); cd += [1]+[2]*(len(x)-2)+[79]
        ax.add_patch(PathPatch(Path(np.concatenate(v), cd), fc=c, ec='#222', lw=lw, alpha=a, zorder=z))
    def draw(ax, t, skip=(), only=None, lw=.4):
        s = M.state(t); q = s['angles']
        for n, p in P.items():
            if any(k in n for k in skip) or (only and not any(k in n for k in only)): continue
            patch(ax, W(n, q), COL[p['material']], p['z1'], lw=lw)
        if not only:
            patch(ax, Polygon(G.ribbon(G.mainspring(s['wind'], q['arbor']), G.MS_T)+G.PIVOTS['barrel']), '#6f8296', G.MS_Z[1], lw=.2)
            patch(ax, Polygon(G.ribbon(G.hairspring(s['balance_beta']), G.HS_T)+G.PIVOTS['balance']), '#27408f', G.HS_Z[1], lw=.2)
            for j in G.jewels():
                if j['cup'] > 0 and '_cap' not in j['name'] and 'bridge' not in skip: patch(ax, Point(j['x'], j['y']).buffer(j['r_out']).difference(Point(j['x'], j['y']).buffer(j['r_hole'])), COL['ruby'], 4.3, lw=.2)
    fig, ax = plt.subplots(1, 3, figsize=(33, 11.4))
    for a, sk, ti in zip(ax, [('dial', '_hand', 'bridge', 'cannon', 'minute', 'hour'), ('dial', '_hand'), ()], ['works', 'with bridges and jewels', 'with dial and hands']):
        draw(a, .3, sk); a.set_aspect('equal'); a.set_xlim(-18.3, 18.3); a.set_ylim(-18.3, 18.3); a.axis('off'); a.set_title(ti, fontsize=20)
    plt.tight_layout(); plt.savefig(OUT+'/layout.png', dpi=70); plt.close()
    ev = {(k, s): t for t, k, s in M.events(0, .4)}; fig, ax = plt.subplots(2, 4, figsize=(28, 15))
    R = np.array([[np.cos(-G.ESC_ROT), -np.sin(-G.ESC_ROT)], [np.sin(-G.ESC_ROT), np.cos(-G.ESC_ROT)]])
    from matplotlib.transforms import Affine2D
    for i, (s, o) in enumerate((('entry', 'exit'), ('exit', 'entry'))):
        tl = [(ev['fork_hit', s]-.004, f'locked on {s}'), (ev['unlock', s]-.0004, f'unlocking {s}'), ((ev['impulse', s]+ev['drop', s])/2, f'impulse on {s}'), (ev['lock', o]+2e-5, f'dropped, locks on {o}')]
        for a, (t, ti) in zip(ax[i], tl):
            draw(a, t, only=('escape_wheel', 'fork', 'stone', 'guard', 'banking', 'roller', 'impulse', 'balance_staff'), skip=('bridge', 'arbor'), lw=.8)
            tr = Affine2D().translate(*-G.PIVOTS['escape']).rotate(-G.ESC_ROT)+a.transData
            for p in a.patches: p.set_transform(tr)
            a.set_xlim(-2.75, 2.75); a.set_ylim(.6, 7.4 if 0 else 8.0); a.set_aspect('equal'); a.axis('off')
            a.set_title(f'{ti}\nt={t*1e3:.2f} ms', fontsize=20)
    plt.tight_layout(); plt.savefig(OUT+'/escapement.png', dpi=62); plt.close()

if __name__ == '__main__':
    if '--img' not in sys.argv: ratios(); meshes(); cycle(); layers(); energy()
    images()
    if any(not r[2] for r in rows): sys.exit('some checks failed')
