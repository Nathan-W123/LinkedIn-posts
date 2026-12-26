"""The Reel, shot by shot (story/shots.md). All times come from audio/beats.json: re-time the voice and the picture follows.
Shots 16, 17 and 1 are one continuous scene on the clock u = t (start) or t - T (end), so the last frame runs into the first."""
import json, math, os
import numpy as np
import model
from anim import K, path, phase, val
from flow import Annulus, Fire, Lines
from look import RAD, only
from scene import Scene, Timeline

D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'audio', 'lock.json')))          # the timing the frames were rendered to
T, BEATS = D['duration'], {b['n']: (b['start'], b['end']) for b in D['beats']}
s0 = lambda n: BEATS[n][0]                         # beat start
e0 = lambda n: BEATS[n][1]                         # beat end
cut = lambda n: 0. if n == 1 else round((s0(n)-.03)*30)/30           # the picture cuts just before the voice


def cap(words, beat, end=False):
    """time at which the caption containing `words` starts (or ends), inside a beat"""
    for c in D['captions']:
        if words in c['text'] and s0(beat)-.1 <= c['start'] <= e0(beat)+.1: return c['end' if end else 'start']
    raise KeyError(words)


HOT = (1., .45, .14)
SEC = lambda out=0., soft=.12, half=102: (RAD(259), RAD(half), soft, out)
arrive = lambda a, b, dx: K((a, (dx, 0, 0)), (b, (0, 0, 0)), ease='lock')       # slides in and stops dead at b
EVENTS = {}                                        # name -> time, filled as shots are built; print with `python3 video/shots.py`


def event(name, t): EVENTS[name] = round(float(t), 3); return t


def flick(t):
    """slow irregular flicker of the fire's light, 1 on average"""
    return 1+.07*math.sin(t*11.3)+.05*math.sin(t*17.9+1)+.04*math.sin(t*29.1+2)


def lamp(spots, amount=1.):
    """fire light: [(x, y, z, strength)], amount = number or f(t)"""
    return lambda t: [((x, y, z), max(w*(amount(t) if callable(amount) else amount)*flick(t+x), 0), HOT) for x, y, z, w in spots]


TW = (.345, .665, 1.90)                            # the tube's inner wall
CAN = [(1.57, .258*math.cos(RAD(a)), .258*math.sin(RAD(a))) for a in (345, 175)]


# ---------------------------------------------------------------- shots 1, 16, 17: the whole engine
EYE0, TGT0, FOV0, ROLL0 = (-4.3, 1.75, 6.35), (1.00, -.10, 0), 39.5, 61.
VEL0, VTG0 = (.55, -.10, -.75), (.05, .05, 0)             # the push is already moving in frame 0: shots 17 and 1 share this speed


def _air(which, x1=4.2, **k):
    st, sw = model.stations(which, x1=x1); return Annulus(st, swirl=sw, **k)


def whole(t0, t1, clock, cam, up=lambda u: 1., slow=lambda u: 1., extra=(), S=(RAD(125), RAD(395)), river=1., bypass=None, x1=4.2, front=.62, light=1., rear=1., ringlamp=0., more=lambda ph: [], blue=1., core=.5, hot=.55, cutaway=True, **over):
    """the running turbofan on clock u = clock(t); up(u) = speed 0..1, slow(u) = slow motion of everything that moves"""
    u0, u1 = clock(t0)-.2, clock(t1)+.2; c = lambda f: (lambda t: f(clock(t)))
    ph = lambda rate: c(phase(lambda u: rate*up(u)*slow(u), u0, u1)); fr = front if callable(front) else (lambda t: front); li = light if callable(light) else (lambda t: light)
    by = (lambda **k: Annulus(bypass, swirl=0., wobble=0., **k)) if bypass else (lambda **k: _air('bypass', x1=x1, **k))
    flows = [by(count=int(260*river), n=int(140*river), alpha=c(lambda u: .055*blue*up(u)*slow(u)), width=.06, length=.34, travel=ph(.40), seed=8, sector=S),
             by(count=int(480*river), n=int(260*river), alpha=c(lambda u: .62*blue*up(u)*slow(u)), width=.0125, length=.22, travel=ph(.46), sector=S),
             _air('core', x1=x1, count=460, n=240, samples=240, alpha=c(lambda u: core*up(u)*slow(u)), width=.0055, length=.09, travel=ph(.42), seed=5),
             _air('core', x1=x1, count=620, n=300, samples=240, alpha=c(lambda u: hot*up(u)*slow(u)), width=.0050, length=.055, travel=ph(.46), seed=11, clip=(1.76, 99))]
    fire = Fire(model.can_fire(), source=1.5, travel=ph(.95), clock=clock, scale=4.2, density=c(lambda u: 6+12*up(u)), bright=lambda t: (.55+.75*up(clock(t)))*li(t), sector=lambda t: SEC(fr(t), .4, 108), cells=(*model.CELLS, .35, .12), steps=16)
    glow = [(*CAN[0], .42, HOT), (*CAN[1], .42, HOT), (1.60, .1, .30, .42, HOT), (1.90, .1, .42, .40, (1., .40, .12)), (2.25, .1, .66, .36, (1., .36, .10)), (2.7, .0, .5, .22, (1., .34, .10))]
    aft = lambda t, x: val(rear, t) if x > 1.8 else 1.                 # rear, ringlamp: near the first wheel the light comes from the can only
    lights = lambda t: [((x, y, z), w*aft(t, x)*(.35+.65*up(clock(t)))*flick(clock(t)), q) for x, y, z, w, q in glow[:5]]+([((1.70, .215, .194), val(ringlamp, t)*flick(clock(t)), HOT)] if val(ringlamp, t) > 0 else [((x, y, z), w*aft(t, x)*(.35+.65*up(clock(t)))*flick(clock(t)), q) for x, y, z, w, q in glow[5:]])
    parts = [('liner', dict(ghost=.75)), ('combustor.inner', dict(ghost=.8)), ('hpt.s1', dict(glow=c(lambda u: .22*up(u)))), *extra]
    return Scene(model.build(cutaway), parts=parts, spin=dict(lp=ph(1.9), hp=ph(3.1)), flows=flows, fires=[fire]+more(ph), lights=lights, tilt=ROLL0,
                 **{**dict(light_reach=.55, env=1.05, key=2.5, shadow_center=(1.2, 0, 0), shadow_radius=2.3, ao=.15, bloom=.085, shutter=.16), **over}, **cam)


RING_A = RAD(42)                                   # where on the real ring the close views look


def on_ring(p, a=RING_A):
    """a point given in the big blade's coordinates (25 x) -> the same place at the real turbine ring"""
    c, q = math.cos(a), math.sin(a); return np.array([[1, 0, 0], [0, c, -q], [0, q, c]])@np.array(p, float)/model.S+[model._row()['x_centre'], 0, 0]


UP9 = np.array([0, math.cos(RING_A), math.sin(RING_A)])
polar = lambda x, r, q: (x, r*math.cos(q), r*math.sin(q))
HOOK = dict(eye=(3.05, 11.35, 4.25), target=(-.08, 7.82, .22), roll=3., fov=43.)          # from behind the wheel, looking forward to the can: whole blades upright against its fire


def ring_gas(travel, amount, **k):
    """the can's fire seen close up: bright gas between the can and the first turbine wheel (x = 1.826), nothing behind the wheel"""
    st = [(1.56, .225, .310, 0, 1.), (1.62, .245, .320, .9, 1.05), (1.70, .280, .332, 1., 1.08), (1.77, .302, .338, 1., 1.05), (1.798, .303, .338, .35, 1.), (1.815, .304, .338, 0, .9)]
    return Fire(st, source=1.4, travel=travel, scale=11., stretch=.4, density=lambda t: 13.*val(amount, t), erode=.8, bright=.52, **{**dict(steps=26), **k})


def shot1():
    """hook: the running engine, then down to the first turbine ring: dark blades in streaming orange gas"""
    b = cut(3); f = b/4.45; k = K((2.0*f, 0.), (2.9*f, 1.)); k9 = K((1.6*f, 0.), (3.0*f, 1.))
    cam = dict(roll=K((0, ROLL0), (1.6*f, 60.), (3.0*f, HOOK['roll'])), fov=K((0, FOV0), (3.0*f, HOOK['fov'])), up=lambda t: tuple(np.array([0, 1., 0])*(1-k9(t))+UP9*k9(t)))
    tk, dr = 3.0*f, np.array([.30, -.18, -.12])/25; p1 = path((0, EYE0), (1.3*f, (-2.3, 1.45, 4.9)), (2.1*f, (.55, .80, 2.1)), (tk, on_ring(HOOK['eye'])), v0=VEL0, v1=dr); p2 = path((0, TGT0), (1.3*f, (1.25, .06, 0)), (2.1*f, (1.74, .11, .12)), (tk, on_ring(HOOK['target'])), v0=VTG0, v1=(0, 0, 0))
    cam['eye'] = lambda t: p1(min(t, tk))+dr*max(t-tk, 0); cam['target'] = lambda t: p2(min(t, tk))
    dark = [(q, dict(firelit=K((1.6*f, 1.), (2.8*f, .10)))) for q in ('hpt.r1.disc', 'hpt.hubwall', 'lpt.duct', 'shaft', 'lpt')]
    return whole(0, b, lambda t: t, cam, slow=K((1.2*f, 1.), (2.9*f, .035)), extra=[*[(q, dict(visible=K((1.6*f, 1.), (2.6*f, 0.)))) for q in ('liner', 'combustor.inner')], *dark, ('hpt.r1', dict(firelit=1., glow=0.))], rear=K((1.6*f, 1.), (2.2*f, 0.)), ringlamp=lambda t: .13*k(t),
                 front=K((1.6*f, .62), (2.6*f, 1.)), more=lambda ph: [ring_gas(phase(.42, 0, b), k)], near=.004, key=K((1.6*f, 2.5), (3.2*f, .25)), env=K((1.6*f, 1.05), (3.2*f, .16)), ao=K((1.6*f, .15), (3.2*f, .03)))


P16B = round((e0(18)+.06)*30)/30                  # the wordless gap starts


def shot16a():
    """payoff 1: close on the fan pulling in a wide blue river, then along the outside of the core with it"""
    a, b = cut(18), P16B; w = b-a
    cam = dict(eye=path((a, (-2.7, .75, 2.9)), (a+.42*w, (-1.1, 1.35, 3.3)), (b, (2.0, 1.75, 3.5)), v0=(.6, .2, .1), v1=(1.4, .1, .1)), target=path((a, (-.15, .10, 0)), (a+.42*w, (.45, .30, 0)), (b, (1.55, .42, 0)), v0=(.2, .1, 0), v1=(.3, 0, 0)),
               roll=K((a, 52.), (b, 58.)), fov=42.)
    return whole(a, b, lambda t: t-T, cam, up=K((event('spool-up start', a+.05)-T, .30), (event('spool-up full', a+.28+1.9)-T, 1.)), S=(0, 2*math.pi), river=1.7)


def shot16b():
    """payoff 2, no words: from behind, a wide cold ring round a thin, faint hot core; both run parallel to the axis"""
    a, b = P16B, cut(19); u = b-a
    cam = dict(eye=path((a, (7.3, 1.05, 2.75)), (b, (6.4, .85, 1.75)), v0=(-.2, -.05, -.3), v1=(-.6, -.15, -.6)), target=path((a, (2.75, -.35, 0)), (b, (2.55, -.32, 0)), v0=(-.1, 0, 0), v1=(-.1, 0, 0)), roll=K((a, 36.), (b, 40.)), fov=45.)
    ring = [(.30, .56, 1.0, .05, 2.), (.75, .62, 1.0, .05, 2.), (1.3, .72, 1.02, .05, 2.), (1.8, .78, 1.03, .05, 2.), (2.3, .76, 1.03, .05, 2.), (3.0, .72, 1.03, .02, 2.), (7.5, .70, 1.03, 0., 2.)]
    return whole(a, b, lambda t: t-T, cam, S=(RAD(90+30), RAD(90+360-30)), bypass=ring, river=2.4, x1=6.5, blue=1.25, core=.32, hot=0., front=1., light=.55, cutaway=False, key=1.1, env=.72, shutter=.3)


def shot17():
    """the last line: one steady push that runs straight into frame 0"""
    b, c = cut(19), T
    cam = dict(eye=path((b, (-6.6, 2.3, 7.6)), (c, EYE0), v0=(.9, -.25, -.3), v1=VEL0), target=path((b, (.95, -.18, 0)), (c, TGT0), v1=VTG0), roll=ROLL0, fov=FOV0)
    return whole(b, c, lambda t: t-T, cam)


# ---------------------------------------------------------------- shots 2 to 6: the tube
def tube_cam(eye, tgt, roll=56., fov=30., **k):
    return dict(eye=eye, target=tgt, roll=roll, fov=fov, **{**dict(shadow_center=(1.3, 0, 0), shadow_radius=1.15, ao=.10, light_reach=.6), **k})


def shot2():
    """fire lights in the middle and leaves by both mouths; the tube trembles and stays"""
    a, b = cut(3), cut(4); lit, both = event('flame lit', s0(3)+.12), event('fire out of both ends', cap('both ends', 3)); c = 1.28
    L = K((lit, .12), (lit+.45, .36), (both-.35, .58), (both+.15, 1.22), (b, 1.30)); P = K((lit-.02, 0), (lit+.12, 1.))

    def st(t):
        l = L(t); r = .33*min(1, .35+l*1.3)
        q = [(0, .97, 1, 1.08), (.24, .97, 1, .97), (.46, .98, 1, .80), (.66, 1.08, .85, .63), (.85, .95, .55, .43), (1., .55, 0, .3)]
        return [(c-l*u, 0, r*w, d, H) for u, w, d, H in q[:0:-1]]+[(c+l*u, 0, r*w, d, H) for u, w, d, H in q]
    f = Fire(st, source=c, travel=phase(lambda t: .7+.7*P(t), a, b), both=True, scale=2.4, stretch=.62, density=lambda t: 7.*P(t), bright=.42, steps=22, wall=TW)
    shake = lambda t: (.0045*P(t)*math.sin(t*61), .0035*P(t)*math.sin(t*73+1), 0)
    return Scene(model.build(), parts=only('a')+[('tube', dict(offset=shake))], fires=[f], lights=lamp([(1.28, 0, .1, .5), (.88, 0, .1, .4), (1.68, 0, .1, .4), (.45, 0, 0, .2), (2.1, 0, 0, .2)], P),
                 key=K((lit, .9), (lit+.4, 2.2)), env=K((lit, .55), (lit+.4, 1.0)), bg=((.007, .009, .012), (.050, .060, .076)), **tube_cam(path((a, (1.55, .75, 4.75)), (b, (.95, .85, 4.55))), (1.28, 0, 0)))


def tube_fire(front, back, r=.33, d=1., src=1.56, inner=0.):
    """flame from front(t) to back(t), hottest at src"""
    fn = lambda q: q if callable(q) else (lambda t: q)
    front, back, r, d = map(fn, (front, back, r, d))

    def st(t):
        R, a = r(t), d(t); g = max(src-front(t), .02); h = max(back(t)-src, .05); m = src
        return [(m-g, inner, R*.75, 0, .5), (m-g*.75, inner, R*.95, .7*a, .72), (m-g*.4, inner, R, a, .95), (m, inner, R, a, 1.08), (m+h*.25, inner*.6, R, a, 1.0), (m+h*.45, 0, R*1.02, .95*a, .84),
                (m+h*.7, 0, R*1.05, .8*a, .62), (m+h*.88, 0, R*.92, .5*a, .43), (m+h, 0, R*.6, 0, .3)]
    return st


def shot3():
    """the compressor slides in through the open front end, locks, spins up and draws air"""
    a, b = cut(4), cut(5); lock = event('compressor locks', s0(4)+1.12); go = lock+.10; lip = a+.25+(lock-a-.25)*.42; dx = arrive(a+.25, lock, -1.45); amb = K((lock+.9, 1.), (lock+1.7, 0.)); up = K((event('compressor spins up', go), .0), (go+1.3, 1.))
    fire = Fire(tube_fire(K((lip, .05), (lip+.20, .74), (lock+.25, 1.38)), 2.75), source=1.56, travel=phase(1.4, a, b), both=True, scale=2.4, stretch=.62, density=6.5, bright=.42, steps=20, wall=TW)
    air = Annulus(model.tube_air(None, 1.42, r1=.33), n=300, count=700, alpha=lambda t: .75*up(t), width=.0062, length=.17, travel=phase(lambda t: .62*up(t), a, b), seed=5, clip=(-9, 1.40), reveal=K((go-.05, .05), (go+.8, 1.05)))
    return Scene(model.build(), parts=[('step_b', dict(offset=dx, accent=amb)), ('step_c', dict(offset=dx)), ('hpc.r?', dict(accent=amb)), ('disc', dict(accent=amb))]+only('c'),
                 spin=dict(hp=phase(lambda t: 4.2*up(t), a, b)), flows=[air], fires=[fire], dim=K((a, 0), (a+.4, .85), (lock+.9, .85), (lock+1.7, 0)), lights=lamp([(1.6, 0, .1, .55), (1.9, 0, .1, .4)]),
                 **tube_cam(path((a, (.6, .8, 4.3)), (a+1.2, (-1.45, .95, 3.35)), (b, (-1.15, .75, 2.55))), path((a, (1.2, 0, 0)), (a+1.2, (1.00, .02, 0)), (b, (.98, .02, 0))), 56., 30.))


def shot4():
    """the front flame is swept back: one strong jet leaves by the back"""
    a, b = cut(5), cut(6); w = K((a+.35, 0.), (a+1.15, 1.))
    fire = Fire(tube_fire(lambda t: .86+.59*w(t), lambda t: 2.35+1.25*w(t), r=lambda t: .33-.03*w(t)), source=1.45, travel=phase(lambda t: 1.0+2.6*w(t), a, b), scale=2.4, stretch=.5, density=7., bright=.46, steps=22, wall=TW)
    air = Annulus(model.tube_air(1.50, 3.9, r1=.36, x0=-.9), n=300, count=800, alpha=K((a, .3), (a+1., .7)), width=.008, length=.17, travel=phase(lambda t: .30+.32*w(t), a, b), seed=5)
    return Scene(model.build(), parts=only('c'), spin=dict(hp=phase(4.4, a, b)), flows=[air], fires=[fire], lights=lamp([(1.6, 0, .1, .6), (2.0, 0, .1, .45), (1.1, 0, .2, .10)]),
                 **tube_cam(path((a, (.60, .80, 3.75)), (b, (1.20, .70, 3.95)), v0=(.3, 0, .1), v1=(.3, 0, .1)), path((a, (1.30, -.08, 0)), (b, (1.56, -.08, 0)), v0=(.1, 0, 0), v1=(.1, 0, 0)), 8., 45.))


def shot5():
    """failure: the rows coast down and the flame creeps forward"""
    a, b = cut(6), cut(7); v = K((event('coast-down start', s0(6)+.7), 1.), (event('compressor nearly still', s0(6)+3.1), .12), (b, .03)); creep = K((cap('and the fire', 6)-.2, 0.), (e0(6)+.2, 1.))
    fire = Fire(tube_fire(lambda t: 1.42-.47*creep(t), lambda t: 3.1-.7*creep(t), r=lambda t: .30+.035*creep(t)), source=1.56, travel=phase(lambda t: 1.6-2.3*creep(t), a, b), scale=3.0, stretch=.55, density=8., bright=.44, steps=22, wall=TW)
    air = Annulus(model.tube_air(None, 1.42, r1=.33), n=300, count=600, alpha=lambda t: .7*v(t), width=.0050, length=.13, travel=phase(lambda t: .55*v(t), a, b), seed=5, clip=(-9, 1.40))
    return Scene(model.build(), parts=only('c'), spin=dict(hp=phase(lambda t: 4.4*v(t), a, b)), flows=[air], fires=[fire], lights=lambda t: lamp([(1.6, 0, .1, .6), (1.6-.42*creep(t), .1, .30, .45*creep(t)), (1.9, 0, .1, .3)])(t),
                 **tube_cam(path((a, (.05, .78, 2.05)), (b, (.52, .72, 1.72))), path((a, (1.18, .03, 0)), (b, (1.22, .03, 0))), 50., 33., shadow_radius=.8, ao=.06, shadow_center=(1.2, 0, 0)))


def shot6():
    """from behind: the turbine moves into the jet, its shaft slides forward to the compressor"""
    a, b = cut(7), cut(8); lock = event('turbine locks', s0(7)+1.2); sh0, sh1 = lock+.66, event('shaft locks', cap('shaft', 7)-.05); tb = arrive(a+.15, lock, 1.5)
    A1, A2 = K((lock+.25, 1.), (lock+.62, 0.)), K((sh1+.12, 1.), (b-.08, 0.)); v = K((lock+.1, 0.), (b, .8)); wheel = dict(offset=tb, accent=A1)
    fire = Fire(tube_fire(lambda t: 1.36+.08*v(t), 3.0, r=.30), source=1.50, travel=phase(1.9, a, b), scale=2.6, stretch=.5, density=5.5, bright=.42, steps=22, wall=TW, sector=lambda t: SEC(K((lock+.2, 1.), (sh0+.1, .06))(t), .5, 112))
    hot = Annulus(model.tube_air(1.50, 3.4, turbine=True, r1=.40), n=260, count=560, alpha=.55, width=.0065, length=.14, travel=phase(.42, a, b), seed=5, clip=(1.5, 9))
    return Scene(model.build(), parts=[('hpt', wheel), ('hpt.hubwall', wheel), ('hpt.shroud', wheel), ('shaft.hp', dict(offset=arrive(sh0, sh1, 1.6), accent=A2, visible=K((sh0-.02, 0), (sh0+.12, 1))))]+only('d'),
                 spin=dict(hp=phase(lambda t: 3.6*v(t), a, b)), flows=[hot], fires=[fire], dim=K((a, .15), (a+.5, .7), (sh1+.12, .7), (b-.08, .05)), lights=lamp([(1.55, 0, .1, .55), (1.75, 0, .15, .4), (2.1, 0, .1, .25)]),
                 **tube_cam(path((a, (4.1, 1.05, 2.9)), (lock+.3, (3.5, 1.0, 2.7)), (sh0+.3, (2.75, 1.0, 3.25)), (b, (2.45, .95, 3.0))), path((a, (1.75, 0, 0)), (sh0, (1.62, 0, 0)), (b, (1.45, 0, 0))), 52., 31.))


def shot6b():
    """side on: turbine, shaft and compressor turn as one"""
    a, b = cut(8), cut(9)
    fire = Fire(tube_fire(1.42, 3.2, r=.30, inner=.06), source=1.50, travel=phase(2.4, a, b), scale=2.6, stretch=.45, density=6., bright=.5, steps=22, wall=TW, sector=SEC(.25, .5, 108))
    air = Annulus(model.tube_air(1.50, 3.5, turbine=True, r1=.36, x0=-.8), n=300, count=900, alpha=.7, width=.0068, length=.16, travel=phase(K((a, .40), (b, .62)), a, b), seed=5)
    return Scene(model.build(), parts=only('d')+[('hpt.r1', dict(glow=.12))], spin=dict(hp=phase(K((a, 2.8), (b, 4.2)), a, b)), flows=[air], fires=[fire],
                 lights=lamp([(1.55, 0, .3, .5), (1.8, .1, .35, .4), (2.1, 0, .2, .3)]), **tube_cam(path((a, (1.1, .55, 4.2)), (b, (1.3, .75, 3.9))), (1.33, 0, 0), 56., 30.))


# ---------------------------------------------------------------- shots 7, 8: flame out, and the can
def shot7():
    """failure: the air races, the flame stretches, tears and is gone"""
    a, b = cut(9), cut(10); blow, out = event('flame starts to tear', cap('so fast', 9)), event('flame out', cap('fire out', 9)+.35); g = K((blow-.35, 0.), (out, 1.)); rush = K((a, .45), (blow+.6, 1.55), (out, 1.35), (out+.5, .18), (b, .12)); push = K((blow-.8, 0.), (blow+.5, 1.))
    st = lambda t: tube_fire(1.42+.42*g(t), 3.0+.3*g(t), r=.325-.05*g(t), d=1-.35*g(t))(t)
    fire = Fire(st, source=1.50, travel=phase(lambda t: 1.6+4.2*push(t), a, b), scale=3.6, stretch=.42, erode=lambda t: 1.+3.0*g(t), density=lambda t: 9.*max(0, 1-g(t)**3), bright=lambda t: .46*(1-.35*g(t)), steps=24, wall=TW, sector=SEC(.30, .6, 112))
    sm = K((out-.35, 0.), (out+.1, 1.), (b, .75))
    smoke = Fire([(1.35, .05, .30, 0, .5), (1.55, .05, .32, .8, .5), (2.1, .05, .34, .9, .5), (2.8, .0, .40, .5, .5), (3.4, 0, .3, 0, .5)], source=1.5, travel=phase(.45, a, b), scale=2.8, stretch=.5, erode=1.15, density=lambda t: 6.5*sm(t), smoke=1., steps=16, wall=TW)
    air = Annulus(model.tube_air(None, 3.2, turbine=True, r1=.36), n=300, count=900, alpha=K((a, .45), (blow, .85), (out-.1, .8), (out+.30, .14), (out+.75, .06), (b, .06)), cool=K((out-.05, 1.), (out+.35, 0.)), width=.0050, length=K((a, .10), (blow+.6, .34), (b, .22)), travel=phase(lambda t: rush(t)*.62, a, b), seed=5)
    return Scene(model.build(), parts=only('d'), spin=dict(hp=phase(K((a, 4.2), (out, 4.4), (b, 1.2)), a, b)), flows=[air], fires=[smoke, fire], lights=lamp([(1.55, .05, .25, .5), (1.70, .1, .30, .35), (1.95, 0, .3, .25)], lambda q: max(0, 1-g(q)**2)),
                 key=K((blow, 2.3), (out, .9)), env=K((blow, .95), (out, .42)), bg=((.008, .010, .013), (.055, .066, .082)),
                 **tube_cam(path((a, (1.15, .55, 2.15)), (b, (1.42, .50, 1.85))), path((a, (1.50, .05, 0)), (b, (1.60, .05, 0))), 50., 30., shadow_radius=.8, ao=.06, shadow_center=(1.6, 0, 0)))


CANAIR = model.can_paths()


def shot8():
    """fast straight air in a narrow ring; the walls open and it slows and spreads; the can closes in, some air curls back, the flame relights"""
    a, b = cut(10), cut(11); w0, w1 = event('walls start to open', a+.72), event('walls open', cap('the air', 10)+.05); c0 = w1+.15; e = event('can closed', c0+.75); lit = event('flame relit', cap('flame in', 10)+.02); am = K((lit+.3, 1.), (lit+.95, 0.)); F = K((lit, 0.), (lit+.45, 1.))
    see = lambda x: K((x, 0.), (x+.4, 1.)); W = K((w0, 0.), (w1, 1.)); cold = CANAIR.copy(); cold[..., 3] = np.minimum(cold[..., 3], 1.0); P0, P1 = model.straight_paths(), model.straight_paths(wide=True)
    go_ = dict(count=900, width=.0019, segs=20, travel=phase(K((a, 1.5), (w0, 1.4), (w1, .30), (e, .24)), a, b))                 # the open passage's air fades out before the can's own air fades in: no path is ever squashed
    air = Lines(lambda t: P0*(1-W(t))+P1*W(t), alpha=K((a, .85), (w1, .8), (c0, .8), (c0+.35, 0.)), length=K((a, .30), (w0, .28), (w1, .10)), **go_)
    inside = Lines(lambda t: cold*(1-F(t))+CANAIR*F(t), alpha=K((c0+.18, 0.), (e+.05, .8)), length=.075, **go_)
    st = [(1.503, .225, .29, 0, 1.), (1.515, .212, .306, 1, 1.08), (1.57, .204, .318, 1, 1.05), (1.63, .213, .321, .9, .88), (1.70, .27, .331, .55, .7), (1.80, .306, .334, .25, .55), (1.95, .30, .35, 0, .4)]
    flash = lambda t: max(0, 1-(t-lit)/.7) if t > lit else 0
    fire = Fire(st, source=1.5, travel=phase(.30, a, b), scale=5.5, stretch=.45, density=lambda t: 26*F(t), bright=lambda t: .42+.5*F(t)*flash(t), erode=1.8, steps=24, sector=SEC(0., .06, 101), cells=(*model.CELLS, .9, .13))
    wa = K((w0-.15, 0.), (w0+.1, 1.)); gone = K((c0, 1.), (c0+.35, 0.)); can = dict(visible=see(c0), accent=am, grow=K((c0, 1.10), (e, 1.)))
    return Scene(model.build(), parts=[('duct.outer', dict(visible=gone, accent=wa, edge=1., flare=lambda t: (.068*W(t), 1.42, 1.60))), ('duct.inner', dict(visible=gone, accent=wa, edge=1., flare=lambda t: (-.052*W(t), 1.42, 1.60))), ('diffuser', dict(visible=see(c0))), ('combustor.inner', dict(visible=see(c0))),
                                       ('liner.outer', dict(can, grow=K((c0, .94), (e, 1.)))), ('liner.inner', can), ('liner.dome', dict(can, grow=1., visible=see(c0+.2))), ('injector', dict(visible=see(c0+.35), accent=am))]+only('e'),
                 spin=dict(hp=phase(2.6, a, b)), flows=[air, inside], fires=[fire], dim=K((w0-.1, 0.), (w0+.2, .55), (lit+.3, .55), (lit+.95, 0)), lights=lamp([(1.57, .25, -.05, .06), (1.62, .22, -.02, .05), (1.75, .28, .0, .03)], F), key=K((a, 1.5), (lit, 1.8), (b, 2.2)), env=K((a, .60), (lit+.6, .85)),
                 **tube_cam(path((a, (1.60, .50, 1.78)), (c0-.1, (1.57, .47, 1.70)), (e+.25, (1.12, .90, 1.36)), (b, (1.02, .95, 1.22)), v0=(-.02, -.02, -.05), v1=(-.05, 0, -.08)), path((a, (1.60, .185, 0)), (c0-.1, (1.60, .19, 0)), (e+.25, (1.575, .228, 0)), (b, (1.585, .232, 0))), K((a, 24.), (c0-.05, 26.), (e+.25, 40.)), K((a, 27.), (c0-.05, 26.), (e+.25, 20.)), light_reach=.2, shadow_radius=.7, ao=.05, shadow_center=(1.6, .1, 0)))


# ---------------------------------------------------------------- shots 9 to 13: one blade, 25 times life size
HOTBG = ((.020, .010, .008), (.26, .085, .034)); PLAIN = ((.010, .012, .016), (.070, .082, .105))
HOTP, HAZEP = model.hot_paths(x0=-3.0, x1=1.2, ks=(-4, 4), n=420), model.hot_paths(seed=9, x0=-3.0, x1=1.2, ks=(-4, 4))
PASS = model.passage_paths(); FILM, JETS = model.film_paths()
NOGLOW = [('passages', dict(glow=0.))]


def gas(t0, t1, amount=1., rate=.5, light=1., paths=None):
    """hot gas in the ring between hub and casing: thickest behind the blades, so they stand against the glow -> (fires, flows)"""
    A = amount if callable(amount) else (lambda t: amount)
    f = Fire([(-3.2, 7.66, 8.50, 0, .8), (-1.6, 7.66, 8.50, .04, .85), (-.5, 7.66, 8.50, .07, .9), (.6, 7.66, 8.50, .75, .98), (2.2, 7.66, 8.50, 1., 1.), (3.5, 7.66, 8.50, .8, .95)], source=-3., travel=phase(lambda t: 3.*val(rate, t), t0, t1), scale=1.1, stretch=.35,
             density=lambda t: 2.4*A(t), bright=lambda t: .46*val(light, t), steps=26); P1, P2 = paths or (HOTP, HAZEP)
    h = Lines(P1, count=420, alpha=lambda t: .30*A(t), width=.008, length=.22, travel=phase(lambda t: val(rate, t), t0, t1), segs=20)
    w = Lines(P2, count=220, alpha=lambda t: .10*A(t), width=.045, length=.40, travel=phase(lambda t: .9*val(rate, t), t0, t1), segs=20)
    return [f], [w, h]


def big(cam, n=9, **k): return Scene(model.cooled_blade_row(n), tilt=6, lens=.02, shadow_center=(0, 8., 0), shadow_radius=1.3, ao=.12, **{**dict(key=2.4, bg=HOTBG, near=.1), **k}, **cam)


BIG9 = dict(eye=(-1.62, 8.17, 1.72), target=(.0, 8.03, .10), roll=9., fov=37.)


def shot9a():
    """from the turbine ring in the engine in towards one of its blades; shot 9 takes over (CUT9) before it arrives"""
    a, b = cut(11), P9; fi = ring_gas(phase(.42, a, b), K((a, 1.), (b-.42, 1.), (b-.05, .10))); can_ = Fire(model.can_fire(), source=1.5, travel=phase(.95, a, b), scale=4.2, density=K((a, 14.), (b-.42, 14.), (b-.05, 2.)), bright=.9, sector=SEC(1., .4, 108), steps=16)          # it thins as the camera dips into it
    k = K((a+.12, 0.), (b, 1.)); e0_, e1_, g0, g1 = [np.array(q, float) for q in (HOOK['eye'], BIG9['eye'], HOOK['target'], BIG9['target'])]; d0, d1 = e0_-g0, e1_-g1; n0, n1 = np.linalg.norm(d0), np.linalg.norm(d1)
    tgt = lambda t: g0*(1-k(t))+g1*k(t); aim = lambda t: (lambda d: d/np.linalg.norm(d))(d0/n0*(1-k(t))+d1/n1*k(t))*n0**(1-k(t))*n1**k(t)            # even zoom: the distance shrinks by the same factor each frame
    near = [(q, dict(firelit=.10)) for q in ('hpt.r1.disc', 'shaft', 'hpt.hubwall')]; cold, warm_ = [np.array(q) for q in (PLAIN, HOTBG)]
    hot = Annulus(model.tube_air(1.52, 2.9, turbine=True, r1=.345), count=900, n=360, samples=240, alpha=K((a, .10), (b, .45)), width=.0008, length=.030, travel=phase(.20, a, b), seed=11, clip=(1.835, 2.3), wobble=0.)
    return Scene(model.build(), parts=near+[('hpt.r1', dict(turn=RING_A, glow=K((a, 0.), (b, .10))))]+only('e'), flows=[hot], fires=[fi, can_], bg=lambda t: cold*(1-k(t))+1.6*warm_*k(t), lights=lamp([(1.70, .215, .194, .13)]), light_reach=.25, tilt=50, key=.8, env=.40, near=.004, ao=.03, shadow_center=(1.8, .1, .3), shadow_radius=.3, shutter=.25,
                 eye=lambda t: on_ring(tgt(t)+aim(t)), target=lambda t: on_ring(tgt(t)), up=tuple(UP9), roll=K((a, HOOK['roll']), (b, BIG9['roll'])), fov=K((a, HOOK['fov']), (b, BIG9['fov'])))


def shot9():
    """failure: the solid blade goes red, orange, yellow-orange, and its tip leans over"""
    a, b = P9, cut(12); h = K((a, .12), (a+1.0, .56), (e0(11), .84)); bend = K((event('blade bend start', cap('than the', 11)+.2), 0.), (event('blade bend max', e0(11)+.15), 1.)); fi, fl = gas(a, b, K((a-.3, .5), (a+.8, 1.)))
    sag = lambda k: dict(glow=h, drill=0., bend=lambda t: (.13*k*bend(t), .22*k*bend(t), 7.80, 8.43))
    pe = path((a, BIG9['eye']), (b, (-1.80, 8.20, 1.92)), v0=(0, 0, 0), v1=(.05, 0, 0)); back = np.subtract(BIG9['eye'], BIG9['target'])*.6
    return big(dict(eye=lambda t: pe(t)+back*min(t-a, 0)**2, target=path((a, BIG9['target']), (b, (.08, 8.02, .24))), roll=K((a, 9.), (b, 6.)), fov=37.),
               parts=[('blade', sag(1.)), ('neighbour', sag(.55)), ('passages', dict(visible=0.)), ('channel', dict(glow=K((a, .12), (a+1.2, .34), (b, .38)))), ('overhead', dict(shadow=False))], flows=fl, fires=fi, key=K((a, 2.0), (a+1.7, .9)), env=K((a, .9), (a+1.7, .45)))


def shot10():
    """a fresh blade, seen from above: the top comes off and it is hollow"""
    a, b = cut(12), cut(13); q = event('lid off', cap('hollow', 12)-.15)+.15; off = K((q-.50, (0, 0, 0)), (q-.15, (0, .10, 0)), (q+.35, (.75, .55, .35))); vis = K((q+.05, 1.), (q+.4, 0.))
    return big(dict(eye=path((a, (-.75, 11.6, .95)), (b, (-.50, 11.15, .72)), v0=(.2, -.35, -.17), v1=(.2, -.35, -.17)), target=path((a, (.0, 8.35, .30)), (b, (.0, 8.40, .22)), v0=(0, 0, -.05), v1=(0, 0, -.05)), roll=K((a, 18.), (b, 10.), ease='linear'), fov=35.),
               parts=NOGLOW+[('neighbour', dict(visible=0.)), ('channel', dict(visible=0.)), ('blade.lid', dict(offset=off, visible=vis, accent=K((q-.7, 0), (q-.45, 1.)), drill=0.))], bg=PLAIN, key=2.8, env=1.15)


FEED = model.feed_paths()


def shot11a():
    """where the cooler air comes from: out of the last compressor row, along the shaft, up the disc to the blade roots"""
    a, b = cut(13), P11; f = K((a-.1, .62), (a+.42, 1.05), ease='linear')
    air = Lines(FEED, count=700, alpha=.8, width=.0028, length=.16, travel=phase(.9, a, b), segs=18, reveal=f)
    return Scene(model.build(), parts=only('e')+[('combustor', dict(ghost=1.)), ('shaft.hp.cone', dict(ghost=1.)), ('hpt.r1.disc', dict(ghost=1.)), ('hpt.r1', dict(ghost=1.))], spin=dict(hp=0.), flows=[air], dim=.35, tilt=46, key=2.2, env=.9,
                 **tube_cam(path((a, (1.30, .50, 1.75)), (b, (1.62, .50, 1.10)), v0=(.4, 0, -.7), v1=(.5, 0, -1.)), path((a, (1.62, .15, .0)), (b, (1.77, .22, .08))), 46., 25., light_reach=.2, shadow_radius=.8, ao=.05, shadow_center=(1.6, .1, 0)))


def shot11():
    """glass blade: air rises, snakes through the passages and leaves by the holes"""
    a, b = P11, cut(14); g = K((a-.5, 0.), (a+.25, .93)); rise = K((a-.05, .10), (cap('and leaks', 13)+.15, .80), (event('air leaves the holes', cap('through tiny', 13)+.1), 1.05), ease='linear')
    air = Lines(PASS, count=1150, alpha=.80, width=.0085, length=.10, travel=phase(.30, a, b), segs=16, reveal=rise)
    return big(dict(eye=path((a, (-1.3, 8.95, 3.7)), (b, (-2.1, 8.75, 2.9)), v0=(-.1, 0, -.5), v1=(-.2, 0, -.2)), target=path((a, (.0, 7.90, .0)), (b, (.0, 7.97, .0))), roll=4., fov=30.),
               parts=[('neighbour', dict(visible=0.)), ('channel', dict(visible=0.)), ('blade', dict(ghost=g)), ('passages', dict(ghost=g)), ('blade.lid', dict(visible=K((a-.4, 0), (a+.1, .8)), ghost=.95))], flows=[air], bg=PLAIN, key=2.6)


def shot12():
    """the jets bend flat and join into a film; the blade falls from orange to dark metal"""
    a, b = cut(14), cut(15); m1 = event('film formed', cap('blade in', 14)+.55); m = K((a+.15, 0.), (m1, 1.)); fi, fl = gas(a, b, K((a, .7), (a+.8, 1.)))
    cool = Lines(lambda t: JETS*(1-m(t))+FILM*m(t), count=560, alpha=K((a, .75), (b, .55)), width=.0080, length=.45, travel=phase(.55, a, b), segs=18)
    return big(dict(eye=path((a, (-1.60, 8.19, 1.52)), (b, (-1.34, 8.20, 1.76)), v0=(.05, 0, .05), v1=(.05, 0, .05)), target=(.0, 8.03, .06), roll=-7., fov=37.),
               parts=[('blade', dict(glow=K((a, .70), (m1+.2, .54)), film=m)), ('neighbour', dict(glow=K((a, .70), (m1+.2, .54)), film=m)), ('lid', dict(visible=0.)), ('channel', dict(glow=.36)), ('overhead', dict(shadow=False))]+NOGLOW, flows=fl+[cool], fires=fi, key=K((a, 1.0), (m1+.2, 1.3)), env=K((a, .5), (m1+.2, .62)))


def _turn(P, k):
    a = k*2*math.pi/44; c, s = math.cos(a), math.sin(a); Q = P.copy(); Q[..., 1], Q[..., 2] = P[..., 1]*c-P[..., 2]*s, P[..., 1]*s+P[..., 2]*c; return Q


def shot13():
    """along the ring, low: blade after blade, each in its film, curving away in the roaring gas"""
    a, b = cut(15), cut(16); at_ = lambda x, r, q: (x, r*math.cos(q), r*math.sin(q)); hot = [model.hot_paths(n=520, x0=-2.6, x1=1.2, ks=(-9, 6), seed=q) for q in (4, 9)]
    sg = event('gas surge', cap('than your', 15)); surge = K((sg-.28, 0.), (sg+.08, 1.), (sg+.45, .75), (b, .35)); fi, fl = gas(a, b, lambda t: 1.15+1.1*surge(t), rate=lambda t: .75+.8*surge(t), light=lambda t: 1.1+.75*surge(t), paths=hot)
    cool = Lines(np.concatenate([_turn(FILM, k) for k in range(-6, 4)]), count=2800, alpha=.5, width=.0080, length=.45, travel=phase(.55, a, b), segs=14)
    return big(dict(eye=path((a, at_(-1.02, 8.13, .372)), (b, at_(-.86, 8.15, .335)), v0=(.05, 0, -.1), v1=(.05, 0, -.1)), target=path((a, at_(.02, 8.06, .015)), (b, at_(.02, 8.06, .005)), v0=(0, 0, 0), v1=(0, 0, 0)), roll=-14., fov=48.), n=17, key=1.3, env=.62,
               parts=[('blade', dict(glow=.5, film=1.)), ('neighbour', dict(glow=.5, film=1.)), ('lid', dict(visible=0.)), ('channel', dict(glow=lambda t: .40+.22*surge(t))), ('overhead', dict(shadow=False))]+NOGLOW, flows=fl+[cool], fires=fi)


# ---------------------------------------------------------------- shots 14, 15: the thin jet, and the fan
def shot14():
    """failure: a thin jet of hot gas leaves its nozzle far too fast and tears the still air into big ragged curls; everything shakes"""
    a, b = cut(16), cut(17); fire = Fire(model.can_fire(), source=1.5, travel=phase(.95, a, b), scale=4.2, density=13., bright=.95, steps=18, sector=SEC(.7, .4, 108), cells=(*model.CELLS, .35, .12))
    s = [q for q in model.tube_air(1.52, 5.4, turbine=True, r1=.10, x0=-1.0) if q[0] <= 1.88]+[(2.2, .08, .24, 1.75, 2.6), (2.5, .01, .16, 1.7, 3.8), (3.4, .006, .145, 1.6, 4.4), (6.4, .004, .19, 1.4, 4.4)]
    jet = lambda n, count, alpha, width, length, rate, seed: Annulus(s, n=n, samples=240, count=count, alpha=alpha, width=width, length=length, travel=phase(rate, a, b), seed=seed, clip=(1.76, 99), wobble=.010)
    gas_ = [jet(420, 1100, .30, .0060, .20, 1.25, 5), jet(160, 260, .07, .040, .30, 1.10, 15)]; cold = Annulus(s, n=260, count=420, alpha=.5, width=.0085, length=.10, travel=phase(.80, a, b), seed=6, clip=(-9, 1.45))          # fine streaks, and a soft shimmer round them
    torn = lambda t, k: 1+.25*math.sin(t*31+k)+.15*math.sin(t*53+2*k)
    eddy = Lines(model.eddy_paths(), count=620, alpha=.34, width=.012, length=.42, travel=phase(.52, a, b), segs=52)
    roll = Lines(model.eddy_paths(seed=33, n=220, big=1.9, arc=180), count=300, alpha=lambda t: .20*torn(t, 0), width=.022, length=.62, travel=phase(.42, a, b), segs=64); calm = model.eddy_paths(seed=34, n=160, big=1.7, arc=180); calm[..., 3] = .02; soft = Lines(calm, count=200, alpha=lambda t: .06*torn(t, 2), width=.085, length=.60, travel=phase(.40, a, b), segs=64)
    n = lambda t, k: math.sin(t*47+k)*.55+math.sin(t*71+2.3*k)*.35+math.sin(t*29+4*k)*.4; q = lambda p: (lambda t: np.array(val(p, t))+[.012*n(t, 1), .015*n(t, 2), .010*n(t, 3)])
    eye, tgt = path((a, (5.3, 1.5, 4.1)), (b, (4.9, 1.35, 3.8)), v0=(-.1, 0, -.1), v1=(-.1, 0, -.1)), path((a, (3.0, -.62, 0)), (b, (2.9, -.62, 0)))
    return Scene(model.build(nozzle=True), parts=only('e'), spin=dict(hp=phase(4.4, a, b)), flows=[cold, *gas_, eddy, roll, soft], fires=[fire], lights=lamp([(1.57, .25, .05, .3), (1.6, .1, .3, .3), (2.3, 0, .25, .22)]), bg=((.006, .008, .011), (.045, .054, .070)), **tube_cam(q(eye), q(tgt), 26., 41., shadow_radius=1.8, key=2.4))


def shot15():
    """the thin jet dies; second turbine locks; its thin shaft runs inside the fat one, turning slower; then the whole fan; the hull closes"""
    a, b = cut(17), cut(18); off = a+.25; t1 = event('second turbine locks', cap('behind the', 17)+.02); m1 = t1+.45; sh = event('thin shaft in place', cap('first, on', 17)+.72); m2 = cap('That one', 17)+.12; f0 = m2-.05; f1 = event('fan locks', cap('a huge', 17)+.12); m3 = f1+.62
    old, new = K((t1-.04, 1.), (t1+.22, 0.)), K((t1-.05, 0.), (t1+.35, 1.)); slide = arrive(off, t1, 2.6); back = lambda t: min(3.7, 1.93+slide(t)[0])               # the exhaust runs straight aft until the arriving turbine takes it
    air = Annulus(model.tube_air(1.52, 3.9, turbine=True, r1=.34), n=300, count=560, alpha=lambda t: .6*old(t), width=.0080, length=.14, travel=phase(.62, a, b), seed=5, clip=(-9, 1.76))
    jet = Annulus(model.tube_air(1.52, 3.9, turbine=True, r1=.34), n=420, samples=240, count=1000, alpha=lambda t: .42*old(t), width=.0060, length=.13, travel=phase(.95, a, b), seed=15, clip=lambda t: (1.76, back(t)))
    inflow = Annulus(model.tube_air(None, 1.45, r1=.33), n=220, count=420, alpha=lambda t: .34*(1-old(t))*(1-K((f1-.3, 0.), (f1+.3, 1.))(t)), width=.0075, length=.15, travel=phase(.36, a, b), seed=5, clip=(-9, .72))
    fire = Fire(model.can_fire(), source=1.5, travel=phase(.95, a, b), scale=4.2, density=13., bright=1.0, sector=SEC(.62, .4, 108), cells=(*model.CELLS, .35, .12), steps=16)
    hot = _air('core', count=620, n=300, samples=240, alpha=lambda t: .55*new(t), width=.0050, length=.055, travel=phase(.46, a, b), seed=11, clip=(1.76, 99))
    core = _air('core', count=460, n=240, samples=240, alpha=lambda t: .5*new(t), width=.0060, length=.12, travel=phase(.42, a, b), seed=5, clip=lambda t: (K((f1-.1, 1.45), (f1+.5, -2.))(t), 99))
    lpt = dict(offset=slide, accent=K((t1+.1, 1.), (m1, 0.)), visible=K((off, 0.), (off+.12, 1.)))
    G = lambda hi: K((m1-.15, 0.), (m1+.25, hi), (m2+.1, hi), (m2+.55, 0.)); glass = [(q, dict(ghost=G(1.))) for q in ('tube', 'hpc', 'combustor', 'shaft.hp.cone', 'hpt.r1.disc', 'hpt.hubwall')]; fat = [('shaft.hp', dict(ghost=G(1.), visible=lambda t: 1-.72*G(1.)(t))), ('shaft.hp.front', dict(ghost=G(1.), visible=lambda t: 1-.72*G(1.)(t))), ('hpc.*', dict(visible=lambda t: 1-.90*G(1.)(t)))]
    fan = dict(offset=arrive(f0, f1, -1.5), visible=K((f0, 0), (f0+.25, 1)), accent=K((f1+.2, 1.), (m3, .0)))
    lp = phase(K((event('second turbine starts turning', t1+.1), 0.), (sh, .75), (m2+.1, .75), (f1, 1.2), (b, 1.5)), a, b); lag = lambda t0: (lambda t: -lp(min(t, t0)))                     # a part that joins later starts turning later
    event('shaft starts turning', sh); event('fan starts turning', f1)
    return Scene(model.build(), parts=[('step_g', dict(visible=K((f1+.35, 0.), (f1+.6, 1.)), ghost=K((f1+.55, 1.), (b-.05, 0.)))), *[(q, dict(ghost=0.)) for q in ('lpt', 'lpc', 'fan', 'exhaust', 'shaft.lp')], ('lpt', lpt), ('lpt.casing', lpt), ('lpt.duct', lpt), ('exhaust', dict(visible=K((m1, 0), (m1+.4, 1)))), ('lpc', dict(fan, turn=0.)), ('fan', dict(fan, turn=lag(f1))),
                                       ('lpc.r1', dict(turn=lag(f1))), ('lpc.drum', dict(turn=lag(f1))), ('shaft.lp', dict(offset=arrive(m1, sh, 2.9), visible=K((m1, 0), (m1+.1, 1)), accent=K((m2-.3, 1.), (m2+.05, 0.)), turn=lag(sh))), *glass, *fat],
                 spin=dict(hp=phase(4.4, a, b), lp=lp), flows=[air, jet, inflow, core, hot], fires=[fire], dim=K((a, .1), (off+.2, .6), (f1+.2, .6), (m3, .0)), lights=lamp([(1.57, .25, .05, .3), (1.6, .1, .3, .3), (2.0, 0, .3, .25)], lambda t: 1-.6*(G(1.)(t))), tilt=60, light_reach=.55, shutter=.2,
                 eye=path((a, (4.7, 1.3, 5.3)), (t1, (3.9, 1.3, 5.1)), (m1+.2, (1.9, 1.0, 3.7)), (m2-.15, (1.0, .95, 3.4)), (f1-.05, (-4.6, 1.8, 7.0)), (b, (-4.4, 1.75, 6.5)), v0=(-.3, 0, 0)), target=path((a, (2.0, -.05, 0)), (t1, (1.85, -.05, 0)), (m1+.2, (1.45, -.04, 0)), (m2-.15, (1.30, -.04, 0)), (f1-.05, (.95, -.12, 0)), (b, (.98, -.10, 0))),
                 roll=60., fov=K((t1, 35.), (m1+.2, 31.), (m2-.1, 26.), (f1, 39.5)), shadow_center=(1.2, 0, 0), shadow_radius=2.3, ao=.14)


P9 = round((s0(11)+.80)*30)/30                     # ring -> single blade: where the two camera paths meet
CUT9 = P9-12/30                                    # the picture cuts before that, while the can's fire is still behind the blades
P11 = round((s0(13)+.55)*30)/30                    # compressor air -> glass blade
SHOTS = [(0., shot1), (cut(3), shot2), (cut(4), shot3), (cut(5), shot4), (cut(6), shot5), (cut(7), shot6), (cut(8), shot6b), (cut(9), shot7), (cut(10), shot8), (cut(11), shot9a), (CUT9, shot9), (cut(12), shot10), (cut(13), shot11a), (P11, shot11),
         (cut(14), shot12), (cut(15), shot13), (cut(16), shot14), (cut(17), shot15), (cut(18), shot16a), (P16B, shot16b), (cut(19), shot17)]
NAMES = [(cap('flame in', 10), e0(10), 'combustor'), (cap('thin film', 14)-.25, e0(14)+.05, 'film cooling')]
AMBER = [(s0(4), e0(4)+.2, 'compressor'), (s0(7), e0(7), 'turbine'), (s0(17), e0(17), 'turbine'), (s0(17), e0(17)+.2, 'fan')]           # part names said while the part is new
EQS = [(cut(16), cut(17), 1278, 'energy = (1/2) × air × speed^2')]
TL = Timeline(SHOTS, captions=[(c['start'], c['end'], c['text']) for c in D['captions']], names=NAMES, headlines=[(0., 3.0, D['headline'])], equations=EQS, amber=AMBER)
at, FRAMES = TL.at, D['frames']

if __name__ == '__main__':
    for _, f in SHOTS: f()
    for n, t in sorted(EVENTS.items(), key=lambda q: q[1]): print(f'{t:7.2f}  {n}')
