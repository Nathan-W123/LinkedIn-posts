"""Scene = model parts + per-part state + camera + flows + fires, all as constants or functions of time."""
import fnmatch, math
import numpy as np
from anim import val

DEFAULT = dict(eye=(0, 0, 8.), target=(0, 0, 0), roll=50., fov=34., up=(0., 1., 0.), near=.05, far=60., focus=0., lens=.0, shutter=.5,
               key_dir=(-.35, 1., .65), key_color=(1., .97, .92), key=3.0, key_size=.22, env=1.0, ao=.22, nao=6, nssr=7,
               shadow_center=(1.2, 0, 0), shadow_radius=2.9, dim=0., lights=[], light_reach=.55, bg=((.010, .012, .016), (.085, .100, .125)), bg_center=(.5, .53),
               exposure=1.0, bloom=.07, saturation=1.18, contrast=1.25, vignette=.55, grain=.018, clean=.85)
STATE = dict(visible=1., offset=(0, 0, 0), accent=0., ghost=0., glow=0., glow_dir=(.3, .25, .3), film=0., grow=1., shadow=True, firelit=1., drill=1., edge=0., flare=(0., 0., 1.), turn=0., bend=(0., 0., 7.64, 8.43))


class Scene:
    def __init__(s, model, parts=None, spin=None, flows=(), fires=(), tilt=None, **g):
        """parts: [(pattern, {attr: value or f(t)}), ...], later entries win. spin: {'lp': f(t), 'hp': f(t)} radians."""
        s.model, s.rules, s.spin, s.fl, s.fi, s.g = model, list(parts or []), spin or {}, list(flows), list(fires), {**DEFAULT, **g}
        a = -math.radians(tilt if tilt is not None else val(s.g['roll'], 0)); c, q = math.cos(a), math.sin(a)
        s.studio = np.array([[c, -q, 0], [q, c, 0], [0, 0, 1.]])
        for pat, _ in s.rules:
            if not any(fnmatch.fnmatch(p['name'], pat) or pat in p['tags'] for p in model): raise ValueError(f'no part matches {pat!r}')

    def globals(s, t): return {k: val(v, t) for k, v in s.g.items()}

    def parts(s, t):
        out = []
        for p in s.model:
            st = dict(STATE, visible=0. if 'duct' in p['tags'] else 1.)
            for pat, d in s.rules:
                if fnmatch.fnmatch(p['name'], pat) or pat in p['tags']: st.update(d)
            st = {k: val(v, t) for k, v in st.items()}; st['fade'] = st.pop('visible')
            if st['fade'] <= .001: continue
            st['offset'] = tuple(np.add(st['offset'], p['offset'])); sp = p['spool']
            out.append({**p, **st, 'spin': (val(s.spin.get(sp, 0.), t) if sp else 0.)+st['turn']})
        return out

    def flows(s, t): return [f(t) for f in s.fl]
    def fires(s, t): return [f(t) for f in s.fi]


_id = 0


def part(name, mesh, mat, n=1, angle=0., span=2*np.pi, spool=None, tags=(), offset=(0, 0, 0)):
    """n copies spread over span (full circle or an arc) starting at angle."""
    global _id; _id += 1
    da = span/n if span > 2*np.pi-1e-6 else (span/(n-1) if n > 1 else 0)
    return dict(name=name, mesh=mesh, mesh_id=_id, mat=mat, n=n, angle=angle, da=da, spool=spool, tags=set(tags), offset=offset)


class Timeline:
    """Shots by start time, all on one clock (t = seconds in the Reel, also inside every shot's keyframes).
    shots: [(t_start, scene or function returning one), ...]; captions, names, headlines: [(t0, t1, text), ...];
    amber: [(t0, t1, word)] colours that word of the caption while it is spoken;
    equations: [(t0, t1, y, text)] with (1/2) for a stacked fraction and ^2 for a square."""

    def __init__(s, shots, captions=(), names=(), headlines=(), equations=(), amber=(), fade=.18):
        s.shots, s.cap, s.nam, s.head, s.eqs, s.amb, s.fade, s.made = sorted(shots, key=lambda q: q[0]), captions, names, headlines, equations, amber, fade, {}

    def _pick(s, L, t, soft):
        for a, b, w in L:
            if a <= t < b: return (w, min(1, (t-a)/s.fade if a > 0 else 1, (b-t)/s.fade)) if soft else w

    def at(s, t):
        i = max([k for k, q in enumerate(s.shots) if q[0] <= t+1e-6] or [0]); sc = s.made.get(i)
        if sc is None: sc = s.shots[i][1]; sc = s.made[i] = sc() if callable(sc) else sc
        return sc, t, dict(headline=s._pick(s.head, t, 1), name=s._pick(s.nam, t, 1), caption=s._pick(s.cap, t, 0), amber=tuple(w for a, b, w in s.amb if a <= t < b),
                              equations=[(w[0], w[1], y) for a, b, y, q in s.eqs if (w := s._pick([(a, b, (q, 1.))], t, 0))])
