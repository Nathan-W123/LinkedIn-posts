"""The Reel, shot by shot (story/shots.md). All times come from audio/beats.json: re-time the voice and the picture follows.
Shots 16, 17 and 1 are one continuous scene on the clock u = t (start) or t - T (end), so the last frame runs into the first."""
import json, math, os
import numpy as np
import model
from anim import K, path, phase
from flow import Annulus, Fire, Lines
from look import RAD, only
from scene import Scene, Timeline

D = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'audio', 'beats.json')))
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
CUES = [(c['line'], BEATS[c['line']+1][0]+c['offset']) for c in json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'audio', 'story.json')))['cues']]
cue = lambda line: next(t for n, t in CUES if n == line)         # time of a sound cue (story.json counts lines from 0)
SEC = lambda out=0., soft=.12, half=102: (RAD(259), RAD(half), soft, out)
arrive = lambda a, b, dx: K((a, (dx, 0, 0)), (b, (0, 0, 0)), ease='out')


def flick(t):
    """slow irregular flicker of the fire's light, 1 on average"""
    return 1+.07*math.sin(t*11.3)+.05*math.sin(t*17.9+1)+.04*math.sin(t*29.1+2)


def lamp(spots, amount=1.):
    """fire light: [(x, y, z, strength)], amount = number or f(t)"""
    return lambda t: [((x, y, z), max(w*(amount(t) if callable(amount) else amount)*flick(t+x), 0), HOT) for x, y, z, w in spots]


CAN = [(1.57, .258*math.cos(RAD(a)), .258*math.sin(RAD(a))) for a in (345, 175)]


# ---------------------------------------------------------------- shots 1, 16, 17: the whole engine
EYE0, TGT0, FOV0, ROLL0 = (-2.35, 1.55, 7.35), (1.00, -.19, 0), 39.5, 61.
VEL0, VTG0 = (.25, -.06, -.85), (.05, .06, 0)             # the push is already moving in frame 0: shots 17 and 1 share this speed


def _air(which, x1=4.2, **k):
    st, sw = model.stations(which, x1=x1); return Annulus(st, swirl=sw, **k)


def whole(t0, t1, clock, cam, up=lambda u: 1., slow=lambda u: 1., extra=(), S=(RAD(125), RAD(395)), river=1., x1=4.2, front=.62, light=1., more=lambda ph: [], blue=1., cutaway=True, **over):
    """the running turbofan on clock u = clock(t); up(u) = speed 0..1, slow(u) = slow motion of everything that moves"""
    u0, u1 = clock(t0)-.2, clock(t1)+.2; c = lambda f: (lambda t: f(clock(t)))
    ph = lambda rate: c(phase(lambda u: rate*up(u)*slow(u), u0, u1)); fr = front if callable(front) else (lambda t: front); li = light if callable(light) else (lambda t: light)
    flows = [_air('bypass', x1=x1, count=int(260*river), n=int(140*river), alpha=c(lambda u: .055*blue*up(u)*slow(u)), width=.06, length=.34, travel=ph(.40), seed=8, sector=S),
             _air('bypass', x1=x1, count=int(480*river), n=int(260*river), alpha=c(lambda u: .62*blue*up(u)*slow(u)), width=.0125, length=.22, travel=ph(.46), sector=S),
             _air('core', x1=x1, count=460, n=240, samples=240, alpha=c(lambda u: .5*up(u)), width=.0055, length=.09, travel=ph(.42), seed=5)]
    fire = Fire(model.can_fire(), source=1.5, travel=ph(.95), clock=clock, scale=4.2, density=c(lambda u: 6+12*up(u)), bright=lambda t: (.55+.75*up(clock(t)))*li(t), sector=lambda t: SEC(fr(t), .4, 108), cells=(*model.CELLS, .35, .12), steps=16)
    glow = [(*CAN[0], .42, HOT), (*CAN[1], .42, HOT), (1.60, .1, .30, .42, HOT), (1.90, .1, .42, .40, (1., .40, .12)), (2.25, .1, .66, .36, (1., .36, .10)), (2.7, .0, .5, .22, (1., .34, .10))]
    lights = lambda t: [((x, y, z), w*(.35+.65*up(clock(t)))*flick(clock(t)), q) for x, y, z, w, q in glow]
    parts = [('liner', dict(ghost=.75)), ('combustor.inner', dict(ghost=.8)), ('hpt.s1', dict(glow=c(lambda u: .22*up(u)))), *extra]
    return Scene(model.build(cutaway), parts=parts, spin=dict(lp=ph(1.9), hp=ph(3.1)), flows=flows, fires=[fire]+more(ph), lights=lights, tilt=ROLL0,
                 **{**dict(light_reach=.55, env=1.05, key=2.5, shadow_center=(1.2, 0, 0), shadow_radius=2.3, ao=.15, bloom=.085), **over}, **cam)


def shot1():
    """hook: the running engine, then down through the cut to the first turbine row"""
    b = cut(3); f = b/4.45
    cam = dict(eye=path((0, EYE0), (1.3*f, (-1.75, 1.40, 5.6)), (2.9*f, (.80, .82, 1.75)), (b, (1.42, .60, .70)), v0=VEL0), target=path((0, TGT0), (1.3*f, (1.30, .10, 0)), (2.9*f, (1.74, .20, .06)), (b, (1.815, .285, .05)), v0=VTG0),
               roll=K((0, ROLL0), (b, 52.)), fov=K((0, FOV0), (b, 24.)))
    return whole(0, b, lambda t: t, cam, slow=K((1.3*f, 1.), (3.1*f, .16)), extra=[*[(q, dict(visible=K((1.6*f, 1.), (2.6*f, 0.)))) for q in ('liner', 'combustor.inner')], ('hpt.r1', dict(firelit=K((1.6*f, 1.), (3.*f, 0.)))), ('hpt.r1.disc', dict(firelit=1.)),
                                                                                       *[(q, dict(glow=K((1.6*f, 0.), (3.2*f, g)))) for q, g in (('lpt.duct', .58), ('hpt.shroud', .52), ('lpt.casing', .42), ('lpt.s1', .45), ('lpt.r1', .4), ('hpt.s1', .55))]],
                 front=K((1.6*f, .62), (3.*f, .05)), light=K((1.6*f, 1.), (3.2*f, 1.9)), key=K((1.6*f, 2.5), (3.2*f, .35)), env=K((1.6*f, 1.05), (3.2*f, .20)))


P16B = round((e0(18)+.06)*30)/30                  # the wordless gap starts


def shot16a():
    """payoff 1: close on the fan pulling in a wide blue river, then along the outside of the core with it"""
    a, b = cut(18), P16B; w = b-a
    cam = dict(eye=path((a, (-2.7, .75, 2.9)), (a+.42*w, (-1.1, 1.35, 3.3)), (b, (2.0, 1.75, 3.5)), v0=(.6, .2, .1), v1=(1.4, .1, .1)), target=path((a, (-.15, .10, 0)), (a+.42*w, (.45, .30, 0)), (b, (1.55, .42, 0)), v0=(.2, .1, 0), v1=(.3, 0, 0)),
               roll=K((a, 52.), (b, 58.)), fov=42.)
    return whole(a, b, lambda t: t-T, cam, up=K((a-T-.3, .30), (cue(17)-T+2.0, 1.)), S=(0, 2*math.pi), river=1.7)


def shot16b():
    """payoff 2, no words: from behind, a wide cold ring round a thin hot core stream, both rushing past the camera"""
    a, b = P16B, cut(19)
    cam = dict(eye=path((a, (7.6, .70, 1.05)), (b, (6.3, .75, 2.1)), v0=(-.5, 0, .3), v1=(-.6, 0, .6)), target=path((a, (2.2, -.42, .10)), (b, (2.0, -.32, .05))), roll=K((a, 20.), (b, 32.)), fov=43.)
    plume = [(2.55, .44, .585, 0, .95), (2.8, .47, .56, .9, .95), (3.1, .24, .46, 1., .93), (3.5, .0, .34, 1., .90), (4.6, .0, .26, .7, .84), (6.2, .0, .22, .3, .8), (7.4, 0, .2, 0, .75)]
    jet = lambda ph: [Fire(plume, source=2.0, travel=ph(3.2), clock=lambda t: t-T, scale=2.0, stretch=.30, erode=.35, density=1.7, bright=.72, steps=24)]
    return whole(a, b, lambda t: t-T, cam, S=(0, 2*math.pi), river=2.6, x1=8.5, more=jet, blue=1.5, front=1., cutaway=False, key=1.3, env=.70)


def shot17():
    """the last line: one steady push that runs straight into frame 0"""
    b, c = cut(19), T
    cam = dict(eye=path((b, (-4.3, 2.3, 9.6)), (c, EYE0), v0=(.6, -.25, -.4), v1=VEL0), target=path((b, (.90, -.30, 0)), (c, TGT0), v1=VTG0), roll=ROLL0, fov=FOV0)
    return whole(b, c, lambda t: t-T, cam)


# ---------------------------------------------------------------- shots 2 to 6: the tube
def tube_cam(eye, tgt, roll=56., fov=30., **k):
    return dict(eye=eye, target=tgt, roll=roll, fov=fov, **{**dict(shadow_center=(1.3, 0, 0), shadow_radius=1.15, ao=.10, light_reach=.6), **k})


def shot2():
    """fire lights in the middle and leaves by both mouths; the tube trembles and stays"""
    a, b = cut(3), cut(4); lit, both = cap('fire in', 3), cap('both ends', 3); c = 1.28
    L = K((lit, .02), (lit+.5, .42), (both-.35, .52), (both+.15, 1.22), (b, 1.30)); P = K((lit-.02, 0), (lit+.12, 1.))

    def st(t):
        l = L(t); r = .33*min(1, .35+l*1.3)
        q = [(0, .97, 1, 1.08), (.24, .97, 1, .97), (.46, .98, 1, .80), (.66, 1.08, .85, .63), (.85, .95, .55, .43), (1., .55, 0, .3)]
        return [(c-l*u, 0, r*w, d, H) for u, w, d, H in q[:0:-1]]+[(c+l*u, 0, r*w, d, H) for u, w, d, H in q]
    f = Fire(st, source=c, travel=phase(lambda t: .7+.7*P(t), a, b), both=True, scale=2.4, stretch=.62, density=lambda t: 7.*P(t), bright=.42, steps=22)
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
    a, b = cut(4), cut(5); lock = cue(3); go = lock+.25; dx = arrive(a+.25, lock, -1.45); amb = K((lock+.9, 1.), (lock+1.7, 0.)); up = K((go, .0), (go+1.3, 1.))
    fire = Fire(tube_fire(K((a, .10), (lock-.5, 1.30), (lock, 1.38)), 2.75), source=1.56, travel=phase(1.4, a, b), both=True, scale=2.4, stretch=.62, density=6.5, bright=.42, steps=20)
    air = Annulus(model.tube_air(None, 1.42, r1=.33), n=300, count=700, alpha=lambda t: .75*up(t), width=.0062, length=.17, travel=phase(lambda t: .62*up(t), a, b), seed=5, clip=(-9, 1.40), reveal=K((go, .05), (go+1.0, 1.05)))
    return Scene(model.build(), parts=[('step_b', dict(offset=dx, accent=amb)), ('step_c', dict(offset=dx)), ('hpc.r?', dict(accent=amb)), ('disc', dict(accent=amb))]+only('c'),
                 spin=dict(hp=phase(lambda t: 4.2*up(t), a, b)), flows=[air], fires=[fire], dim=K((a, 0), (a+.4, .85), (lock+.9, .85), (lock+1.7, 0)), lights=lamp([(1.6, 0, .1, .55), (1.9, 0, .1, .4)]),
                 **tube_cam(path((a, (.6, .8, 4.3)), (a+1.2, (-1.45, .95, 3.35)), (b, (-1.15, .75, 2.55))), path((a, (1.2, 0, 0)), (a+1.2, (1.00, .02, 0)), (b, (.98, .02, 0))), 56., 30.))


def shot4():
    """the front flame is swept back: one strong jet leaves by the back"""
    a, b = cut(5), cut(6); w = K((a+.35, 0.), (a+1.15, 1.))
    fire = Fire(tube_fire(lambda t: .86+.59*w(t), lambda t: 2.35+1.25*w(t), r=lambda t: .33-.03*w(t)), source=1.45, travel=phase(lambda t: 1.0+2.6*w(t), a, b), scale=2.4, stretch=.5, density=7., bright=.46, steps=22)
    air = Annulus(model.tube_air(1.50, 3.9, r1=.36, x0=-.9), n=300, count=800, alpha=K((a, .3), (a+1., .7)), width=.008, length=.17, travel=phase(lambda t: .30+.32*w(t), a, b), seed=5)
    return Scene(model.build(), parts=only('c'), spin=dict(hp=phase(4.4, a, b)), flows=[air], fires=[fire], lights=lamp([(1.6, 0, .1, .6), (2.0, 0, .1, .45), (1.1, 0, .2, .10)]),
                 **tube_cam(path((a, (1.55, .85, 6.3)), (b, (1.95, .85, 6.5))), (1.62, .0, 0), 56., 31.))


def shot5():
    """failure: the rows coast down and the flame creeps forward"""
    a, b = cut(6), cut(7); v = K((cue(5), 1.), (cue(5)+2.4, .12), (b, .03)); creep = K((cap('and the fire', 6)-.2, 0.), (e0(6)+.2, 1.))
    fire = Fire(tube_fire(lambda t: 1.42-.47*creep(t), lambda t: 3.1-.7*creep(t), r=lambda t: .30+.035*creep(t)), source=1.56, travel=phase(lambda t: 1.6-2.3*creep(t), a, b), scale=3.0, stretch=.55, density=8., bright=.44, steps=22)
    air = Annulus(model.tube_air(None, 1.42, r1=.33), n=300, count=600, alpha=lambda t: .7*v(t), width=.0050, length=.13, travel=phase(lambda t: .55*v(t), a, b), seed=5, clip=(-9, 1.40))
    return Scene(model.build(), parts=only('c'), spin=dict(hp=phase(lambda t: 4.4*v(t), a, b)), flows=[air], fires=[fire], lights=lambda t: lamp([(1.6, 0, .1, .6), (1.6-.42*creep(t), .1, .30, .45*creep(t)), (1.9, 0, .1, .3)])(t),
                 **tube_cam(path((a, (.05, .78, 2.05)), (b, (.52, .72, 1.72))), path((a, (1.18, .03, 0)), (b, (1.22, .03, 0))), 50., 33., shadow_radius=.8, ao=.06, shadow_center=(1.2, 0, 0)))


def shot6():
    """from behind: the turbine moves into the jet, its shaft slides forward to the compressor"""
    a, b = cut(7), cut(8); lock = cue(6); sh0, sh1 = lock+.66, cap('shaft', 7)-.05; tb = arrive(a+.15, lock, 1.5)
    A1, A2 = K((lock+.25, 1.), (lock+.62, 0.)), K((sh1+.12, 1.), (b-.08, 0.)); v = K((lock+.1, 0.), (b, .8)); wheel = dict(offset=tb, accent=A1)
    fire = Fire(tube_fire(lambda t: 1.36+.08*v(t), 3.0, r=.30), source=1.50, travel=phase(1.9, a, b), scale=2.6, stretch=.5, density=5.5, bright=.42, steps=22, sector=lambda t: SEC(K((lock+.2, 1.), (sh0+.1, .06))(t), .5, 112))
    hot = Annulus(model.tube_air(1.50, 3.4, turbine=True, r1=.40), n=260, count=560, alpha=.55, width=.0065, length=.14, travel=phase(.42, a, b), seed=5, clip=(1.5, 9))
    return Scene(model.build(), parts=[('hpt', wheel), ('hpt.hubwall', wheel), ('hpt.shroud', wheel), ('shaft.hp', dict(offset=arrive(sh0, sh1, 1.6), accent=A2, visible=K((sh0-.02, 0), (sh0+.12, 1))))]+only('d'),
                 spin=dict(hp=phase(lambda t: 3.6*v(t), a, b)), flows=[hot], fires=[fire], dim=K((a, .15), (a+.5, .7), (sh1+.12, .7), (b-.08, .05)), lights=lamp([(1.55, 0, .1, .55), (1.75, 0, .15, .4), (2.1, 0, .1, .25)]),
                 **tube_cam(path((a, (4.1, 1.05, 2.9)), (lock+.3, (3.5, 1.0, 2.7)), (sh0+.3, (2.75, 1.0, 3.25)), (b, (2.45, .95, 3.0))), path((a, (1.75, 0, 0)), (sh0, (1.62, 0, 0)), (b, (1.45, 0, 0))), 52., 31.))


def shot6b():
    """side on: turbine, shaft and compressor turn as one"""
    a, b = cut(8), cut(9)
    fire = Fire(tube_fire(1.42, 3.2, r=.30, inner=.06), source=1.50, travel=phase(2.4, a, b), scale=2.6, stretch=.45, density=6., bright=.5, steps=22, sector=SEC(.25, .5, 108))
    air = Annulus(model.tube_air(1.50, 3.5, turbine=True, r1=.36, x0=-.8), n=300, count=900, alpha=.7, width=.0068, length=.16, travel=phase(K((a, .40), (b, .62)), a, b), seed=5)
    return Scene(model.build(), parts=only('d')+[('hpt.r1', dict(glow=.12))], spin=dict(hp=phase(K((a, 2.8), (b, 4.2)), a, b)), flows=[air], fires=[fire],
                 lights=lamp([(1.55, 0, .3, .5), (1.8, .1, .35, .4), (2.1, 0, .2, .3)]), **tube_cam(path((a, (1.1, .55, 4.2)), (b, (1.3, .75, 3.9))), (1.33, 0, 0), 56., 30.))


# ---------------------------------------------------------------- shots 7, 8: flame out, and the can
def shot7():
    """failure: the air races, the flame stretches, tears and is gone"""
    a, b = cut(9), cut(10); blow, out = cap('so fast', 9), cap('fire out', 9)+.35; g = K((blow-.35, 0.), (out, 1.)); rush = K((a, .45), (blow+.6, 1.55), (out, 1.35), (out+.5, .18), (b, .12)); push = K((blow-.8, 0.), (blow+.5, 1.))
    st = lambda t: tube_fire(1.42+.42*g(t), 3.0+.3*g(t), r=.325-.05*g(t), d=1-.35*g(t))(t)
    fire = Fire(st, source=1.50, travel=phase(lambda t: 1.6+4.2*push(t), a, b), scale=3.6, stretch=.42, erode=lambda t: 1.+3.0*g(t), density=lambda t: 9.*max(0, 1-g(t)**3), bright=lambda t: .46*(1-.35*g(t)), steps=24, sector=SEC(.30, .6, 112))
    sm = K((out-.35, 0.), (out+.1, 1.), (b, .75))
    smoke = Fire([(1.35, .05, .30, 0, .5), (1.55, .05, .32, .8, .5), (2.1, .05, .34, .9, .5), (2.8, .0, .40, .5, .5), (3.4, 0, .3, 0, .5)], source=1.5, travel=phase(.45, a, b), scale=2.8, stretch=.5, erode=1.15, density=lambda t: 6.5*sm(t), smoke=1., steps=16)
    air = Annulus(model.tube_air(None, 3.2, turbine=True, r1=.36), n=300, count=900, alpha=K((a, .45), (blow, .85), (out-.1, .8), (out+.30, .14), (out+.75, .06), (b, .06)), cool=K((out-.05, 1.), (out+.35, 0.)), width=.0050, length=K((a, .10), (blow+.6, .34), (b, .22)), travel=phase(lambda t: rush(t)*.62, a, b), seed=5)
    return Scene(model.build(), parts=only('d'), spin=dict(hp=phase(K((a, 4.2), (out, 4.4), (b, 1.2)), a, b)), flows=[air], fires=[smoke, fire], lights=lamp([(1.55, .05, .25, .5), (1.70, .1, .30, .35), (1.95, 0, .3, .25)], lambda q: max(0, 1-g(q)**2)),
                 key=K((blow, 2.3), (out, .9)), env=K((blow, .95), (out, .42)), bg=((.008, .010, .013), (.055, .066, .082)),
                 **tube_cam(path((a, (1.15, .55, 2.15)), (b, (1.42, .50, 1.85))), path((a, (1.50, .05, 0)), (b, (1.60, .05, 0))), 50., 30., shadow_radius=.8, ao=.06, shadow_center=(1.6, 0, 0)))


CANAIR = model.can_paths()


def shot8():
    """the widening passage and the can close in round the dark space; the air slows, the flame relights and holds"""
    a, b = cut(10), cut(11); d0, c0, lit = a+.15, cap('the air', 10)-.25, cap('flame in', 10)-.15; e = c0+.9; am = K((lit+.35, 1.), (lit+1.1, 0.)); see = lambda x: K((x, 0.), (x+.45, 1.)); F = K((lit, 0.), (lit+.5, 1.))
    cold = CANAIR.copy(); cold[..., 3] = np.minimum(cold[..., 3], 1.0)
    air = Lines(lambda t: cold*(1-F(t))+CANAIR*F(t), count=900, alpha=K((a, .25), (a+.8, .85)), width=.0018, length=K((a, .12), (c0+.4, .075)), travel=phase(K((a, .50), (c0+.5, .24)), a, b), segs=18)
    st = [(1.503, .225, .29, 0, 1.), (1.515, .212, .306, 1, 1.08), (1.57, .204, .318, 1, 1.05), (1.63, .213, .321, .9, .88), (1.70, .27, .331, .55, .7), (1.80, .306, .334, .25, .55), (1.95, .30, .35, 0, .4)]
    flash = lambda t: max(0, 1-(t-lit)/.7) if t > lit else 0
    fire = Fire(st, source=1.5, travel=phase(.30, a, b), scale=5.5, stretch=.45, density=lambda t: 26*F(t), bright=lambda t: .42+.5*F(t)*flash(t), erode=1.8, steps=24, sector=SEC(0., .06, 101), cells=(*model.CELLS, .9, .13))
    dif = dict(visible=see(d0), accent=am, grow=K((d0, .93), (d0+.6, 1.))); can = dict(visible=see(c0), accent=am, grow=K((c0, 1.10), (e, 1.)))
    return Scene(model.build(), parts=[('diffuser', dif), ('combustor.inner', dict(dif, visible=see(d0+.3))), ('liner.outer', dict(can, grow=K((c0, .94), (e, 1.)))), ('liner.inner', can), ('liner.dome', dict(can, grow=1., visible=see(c0+.25))), ('injector', dict(visible=see(c0+.45), accent=am))]+only('e'),
                 spin=dict(hp=phase(2.6, a, b)), flows=[air], fires=[fire], dim=K((a, .55), (lit+.35, .55), (lit+1.1, 0)), lights=lamp([(1.57, .25, -.05, .06), (1.62, .22, -.02, .05), (1.75, .28, .0, .03)], F), key=K((a, 1.4), (lit, 1.7), (b, 2.2)), env=K((a, .55), (lit+.6, .85)),
                 **tube_cam(path((a, (1.12, .92, 1.50)), (b, (1.02, .95, 1.22))), path((a, (1.555, .215, 0)), (b, (1.585, .232, 0))), 40., 20., light_reach=.2, shadow_radius=.6, ao=.05, shadow_center=(1.6, .1, 0)))


# ---------------------------------------------------------------- shots 9 to 13: one blade, 25 times life size
HOTBG = ((.020, .010, .008), (.26, .085, .034)); PLAIN = ((.010, .012, .016), (.070, .082, .105))
HOTP, HAZEP = model.hot_paths(x1=.85), model.hot_paths(seed=9, x1=.85)
PASS = model.passage_paths(); FILM, JETS = model.film_paths()
NOGLOW = [('passages', dict(glow=0.))]


def gas(t0, t1, amount=1., rate=.5, light=1., front=.11, sector=None, paths=None, top=8.62):
    """white-orange gas filling the ring the blades stand in -> (fires, flows)"""
    A = amount if callable(amount) else (lambda t: amount)
    f = Fire([(-1.7, 7.66, top, 0, .75), (-1.3, 7.66, top, .8, .8), (0, 7.66, top, .9, .86), (1.2, 7.66, top, .8, .8), (1.7, 7.66, top, 0, .7)], source=-3., travel=phase(3.*rate, t0, t1), scale=.85, stretch=.35,
             density=lambda t: 1.5*A(t), bright=.40*light, steps=22, sector=sector or (-.52, .46, .16, front)); P1, P2 = paths or (HOTP, HAZEP)
    h = Lines(P1, count=420, alpha=lambda t: .30*A(t), width=.010, length=.26, travel=phase(rate, t0, t1), segs=20)
    w = Lines(P2, count=240, alpha=lambda t: .10*A(t), width=.05, length=.45, travel=phase(rate*.9, t0, t1), segs=20)
    return [f], [w, h]


def big(cam, n=5, **k): return Scene(model.cooled_blade_row(n), tilt=6, lens=.02, shadow_center=(0, 8., 0), shadow_radius=1.3, ao=.12, **{**dict(key=2.4, bg=HOTBG), **k}, **cam)


def shot9():
    """failure: the solid blade goes red, orange, yellow-orange, and its tip bends over"""
    a, b = cut(11), cut(12); h = K((a+.1, .10), (a+1.5, .58), (e0(11), .84)); bend = K((cap('than the', 11)+.2, 0.), (e0(11)+.15, 1.)); fi, fl = gas(a, b, K((a-.2, .3), (a+1.0, 1.)))
    sag = lambda k: dict(glow=h, drill=0., bend=lambda t: (.13*k*bend(t), .22*k*bend(t), 7.80, 8.43))
    return big(dict(eye=path((a, (-3.2, 9.6, 4.3)), (b, (-2.35, 9.35, 3.35))), target=path((a, (.0, 7.95, .05)), (b, (.10, 7.98, .16))), roll=6., fov=31.),
               parts=[('blade', sag(1.)), ('neighbour', sag(.48)), ('passages', dict(visible=0.)), ('platform', dict(glow=K((a, .05), (b, .28))))], flows=fl, fires=fi, key=K((a, 2.2), (a+1.7, 1.0)), env=K((a, 1.), (a+1.7, .5)))


def shot10():
    """a fresh blade, seen from above: the top comes off and it is hollow"""
    a, b = cut(12), cut(13); q = cap('hollow', 12); off = K((q-.50, (0, 0, 0)), (q-.15, (0, .10, 0)), (q+.35, (.75, .55, .35))); vis = K((q+.05, 1.), (q+.4, 0.))
    return big(dict(eye=path((a, (-.75, 11.6, .95)), (b, (-.30, 11.2, .55))), target=path((a, (.0, 8.35, .30)), (b, (.0, 8.40, .27))), roll=14., fov=35.),
               parts=NOGLOW+[('neighbour', dict(visible=0.)), ('platform', dict(visible=0.)), ('blade.lid', dict(offset=off, visible=vis, accent=K((q-.7, 0), (q-.45, 1.)), drill=0.))], bg=PLAIN, key=2.8, env=1.15)


def shot11():
    """glass blade: air rises, snakes through the passages and leaves by the holes"""
    a, b = cut(13), cut(14); g = K((a+.1, 0.), (a+.8, .93)); rise = K((a+.55, .02), (cap('and leaks', 13)+.15, .80), (cap('through tiny', 13)+.1, 1.05), ease='linear')
    air = Lines(PASS, count=1150, alpha=.80, width=.0085, length=.10, travel=phase(.30, a, b), segs=16, reveal=rise)
    return big(dict(eye=path((a, (-1.3, 9.05, 3.6)), (b, (-2.1, 8.75, 2.9))), target=path((a, (.0, 7.93, .0)), (b, (.0, 7.97, .0))), roll=4., fov=30.),
               parts=[('neighbour', dict(visible=0.)), ('blade', dict(ghost=g)), ('passages', dict(ghost=g)), ('blade.lid', dict(visible=K((a, 0), (a+.5, .8)), ghost=.95)), ('platform', dict(visible=0.))], flows=[air], bg=PLAIN, key=2.6)


def shot12():
    """the jets bend flat and join into a film; the blade falls from orange to dark metal"""
    a, b = cut(14), cut(15); m1 = cap('blade in', 14)+.55; m = K((a+.15, 0.), (m1, 1.)); fi, fl = gas(a, b, K((a, .55), (a+.8, 1.)))
    cool = Lines(lambda t: JETS*(1-m(t))+FILM*m(t), count=560, alpha=K((a, .75), (b, .55)), width=.0095, length=.45, travel=phase(.55, a, b), segs=18)
    return big(dict(eye=path((a, (-2.7, 9.3, 2.5)), (b, (-2.0, 9.55, 3.0))), target=(.0, 7.96, .04), roll=6., fov=29.),
               parts=[('blade', dict(glow=K((a, .70), (m1+.2, .54)), film=m)), ('neighbour', dict(glow=K((a, .70), (m1+.2, .54)), film=m)), ('lid', dict(drill=0.)), ('platform', dict(glow=.2))]+NOGLOW, flows=fl+[cool], fires=fi, key=K((a, 1.1), (m1+.2, 2.3)), env=K((a, .55), (m1+.2, .95)))


def _turn(P, k):
    a = k*2*math.pi/44; c, s = math.cos(a), math.sin(a); Q = P.copy(); Q[..., 1], Q[..., 2] = P[..., 1]*c-P[..., 2]*s, P[..., 1]*s+P[..., 2]*c; return Q


def shot13():
    """a whole row of cooled blades, one behind the other, holds in the roaring gas"""
    a, b = cut(15), cut(16); hot = [model.hot_paths(n=420, x1=.85, ks=(-7, 4), seed=q) for q in (4, 9)]
    fi, fl = gas(a, b, 1.3, rate=.75, light=1.25, sector=(-.98, .70, .22, .09), paths=hot, top=9.7)
    cool = Lines(np.concatenate([_turn(FILM, k) for k in range(-5, 4)]), count=2600, alpha=.5, width=.0095, length=.45, travel=phase(.55, a, b), segs=14)
    return big(dict(eye=path((a, (-2.7, 9.2, 3.5)), (b, (-1.9, 9.25, 3.5))), target=path((a, (.34, 7.84, -.9)), (b, (.32, 7.76, -.9))), roll=5., fov=31.), n=13,
               parts=[('blade', dict(glow=.5, film=1.)), ('neighbour', dict(glow=.5, film=1.)), ('lid', dict(drill=0.)), ('platform', dict(glow=.42))]+NOGLOW, flows=fl+[cool], fires=fi)


# ---------------------------------------------------------------- shots 14, 15: the thin jet, and the fan
def core_run(a, b, speed=1., jet=1.):
    """the finished core running: flame in the can and a thin hot jet out of the back -> (fire, air)"""
    c = [q for q in model.can_fire() if q[0] < 1.72]; wob = lambda t, k: 1+.10*math.sin(t*23+k*5)+.07*math.sin(t*37+k*9); J = jet if callable(jet) else (lambda t: jet)
    st = lambda t: c+[(1.80, .306, .336, .9, .92), (1.95, .16, .325, .95*J(t), .92), (2.3, 0, .19*wob(t, 1), J(t), .88), (2.9, 0, .11*wob(t, 2), J(t), .78), (3.6, 0, .085*wob(t, 3), .9*J(t), .62), (4.3, 0, .07*wob(t, 4), .55*J(t), .45), (5.0, 0, .08, 0, .3)]
    fire = Fire(st, source=1.5, travel=phase(3.6*speed, a, b), scale=3.4, stretch=.32, density=11., bright=.75, steps=18, sector=SEC(.7, .4, 108))
    s = [q for q in model.tube_air(1.52, 5.4, turbine=True, r1=.10, x0=-1.0) if q[0] <= 1.88]+[(2.2, .04, .20, 1.75, 2.6), (3.0, .006, .10, 1.6, 3.4), (5.4, .004, .075, 1.4, 3.4)]
    return fire, Annulus(s, n=300, count=620, alpha=K((a, .75*J(a)), (b, .75*J(b))), width=.0085, length=.20, travel=phase(.80*speed, a, b), seed=5)


def shot14():
    """failure: a small core in a big dark, one thin, very fast, ragged jet"""
    a, b = cut(16), cut(17); fire, air = core_run(a, b, 1.25)
    return Scene(model.build(), parts=[('engine', dict(offset=lambda t: (0, .004*math.sin(t*71), .004*math.sin(t*83+1))))]+only('e'), spin=dict(hp=phase(4.4, a, b)), flows=[air], fires=[fire], lights=lamp([(1.57, .25, .05, .3), (1.6, .1, .3, .3), (2.0, 0, .25, .4)]),
                 bg=((.006, .008, .011), (.040, .048, .062)), **tube_cam(path((a, (.7, 1.0, 9.2)), (b, (1.2, 1.0, 10.2))), (1.70, -.80, 0), 46., 32., shadow_radius=1.6))


def shot15():
    """second turbine locks behind the first, its shaft runs forward through the first shaft, the fan opens, the hull closes"""
    a, b = cut(17), cut(18); t1 = cap('turbine', 17)+.14; q0 = t1+.38; s1 = cap('shaft', 17)+.20; f0 = s1+.34; f1 = f0+.76; fire, air = core_run(a, b, .8, jet=K((a, 1.), (t1, 1.)))
    old, new = K((t1-.25, 1.), (t1+.15, 0.)), K((t1-.1, 0.), (t1+.4, 1.)); fire.p['density'] = lambda t: 11*old(t); air.p['alpha'] = lambda t: .75*old(t)
    warm = Fire(model.can_fire(), source=1.5, travel=phase(.95, a, b), scale=4.2, density=lambda t: 13*new(t), bright=1.0, sector=SEC(.62, .4, 108), cells=(*model.CELLS, .35, .12), steps=16); core = _air('core', count=460, n=240, alpha=lambda t: .5*new(t), width=.0055, length=.09, travel=phase(.42, a, b), seed=5, clip=lambda t: (K((f1-.2, .74), (f1+.4, -2.))(t), 99))
    lpt = dict(offset=arrive(a+.1, t1, 1.9), accent=K((t1+.05, 1.), (q0, 0.)), visible=1.)
    fan = dict(offset=arrive(f0, f1, -.9), visible=K((f0, 0), (f0+.12, 1)), grow=K((f0, .35), (f1, 1.), ease='out'), accent=K((f1+.05, 1.), (f1+.45, .0)))
    return Scene(model.build(), parts=[('step_g', dict(visible=K((f1-.05, 0.), (f1+.25, 1.)), ghost=K((f1+.2, 1.), (b-.05, 0.)))), *[(q, dict(ghost=0.)) for q in ('lpt', 'lpc', 'fan', 'exhaust', 'shaft.lp')], ('lpt', lpt), ('lpt.casing', lpt), ('lpt.duct', lpt), ('exhaust', dict(visible=K((s1-.05, 0), (s1+.35, 1)))), ('lpc', dict(offset=arrive(f0, f1, -.9), visible=K((f0, 0), (f0+.12, 1)), accent=K((f1+.05, 1.), (f1+.45, 0.)))), ('fan', fan),
                                       ('shaft.lp', dict(offset=arrive(q0, s1, 2.7), visible=K((q0, 0), (q0+.1, 1)), accent=K((s1+.02, 1.), (f0-.02, 0.))))],
                 spin=dict(hp=phase(2.4, a, b), lp=phase(K((t1, 0), (f1, 1.0), (b, 1.2)), a, b)), flows=[air, core], fires=[fire, warm], dim=K((a, .1), (a+.4, .7), (f1, .7), (b, .1)), lights=lamp([(1.57, .25, .05, .3), (1.6, .1, .3, .3), (2.0, 0, .3, .25)]), tilt=60, light_reach=.55,
                 eye=path((a, (4.6, 1.3, 4.9)), (t1, (3.9, 1.3, 4.9)), (s1, (1.4, 1.3, 6.4)), (f1, (-2.6, 1.5, 7.2)), (b, (-3.1, 1.5, 7.6))), target=path((a, (1.9, 0, 0)), (t1, (1.8, 0, 0)), (s1, (1.3, .0, 0)), (b, (1.05, .08, 0))),
                 roll=60., fov=35., shadow_center=(1.2, 0, 0), shadow_radius=2.3, ao=.14)


SHOTS = [(0., shot1), (cut(3), shot2), (cut(4), shot3), (cut(5), shot4), (cut(6), shot5), (cut(7), shot6), (cut(8), shot6b), (cut(9), shot7), (cut(10), shot8), (cut(11), shot9), (cut(12), shot10), (cut(13), shot11),
         (cut(14), shot12), (cut(15), shot13), (cut(16), shot14), (cut(17), shot15), (cut(18), shot16a), (P16B, shot16b), (cut(19), shot17)]
NAMES = [(cue(3)+.1, e0(4)+.1, 'compressor'), (cap('exhaust', 7)+.1, e0(7)+.05, 'turbine'), (cap('flame in', 10)-.45, e0(10), 'combustor'), (cap('thin film', 14)-.25, e0(14)+.05, 'film cooling'), (cap('fan.', 17), cut(18), 'fan')]
EQS = [(cut(16), cut(17), 1195, 'push = air × speed'), (cut(16), cut(17), 1288, 'energy = (1/2) × air × speed^2')]
TL = Timeline(SHOTS, captions=[(c['start'], c['end'], c['text']) for c in D['captions']], names=NAMES, headlines=[(0., 3.0, D['headline'])], equations=EQS)
at, FRAMES = TL.at, D['frames']
