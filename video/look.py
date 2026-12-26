"""Look-development shots (one still each). Good starting points for shots.py."""
import math
import numpy as np
import model
from anim import K, spin
from flow import Annulus, Fire, Lines
from scene import Scene

RAD = np.radians
CAN_LIGHT = [((1.57, .258*math.cos(a), .258*math.sin(a)), w, (1., .45, .14)) for a, w in ((RAD(345), .10), (RAD(175), .10), (RAD(260), .10))]+[((1.80, .10, .20), .10, (1., .40, .12)), ((2.1, .15, .55), .16, (1., .36, .10))]
CUT_SECTOR = (RAD(259), RAD(101), .06, .0)                 # fire only behind the cut
ALL = {'step_'+c for c in 'abcdeg'}


def only(step, *also_hide):
    """parts rules that show the engine as it stands at a story step (a..g)"""
    return [(t, dict(visible=0.)) for t in sorted(ALL-model.upto(step))]+[(t, dict(visible=0.)) for t in also_hide]


def air(which, **k):
    st, sw = model.stations(which); return Annulus(st, swirl=sw, **k)


def hero():
    cold = air('bypass', count=460, n=260, alpha=.34, width=.010, length=.20, rate=.45, sector=(RAD(125), RAD(395)))
    mist = air('bypass', count=200, n=120, alpha=.045, width=.055, length=.30, rate=.38, seed=8, sector=(RAD(125), RAD(395)))
    core = air('core', count=560, n=240, alpha=.5, width=.0055, length=.09, rate=.40, seed=5)
    fire = Fire(model.can_fire(), source=1.5, speed=.9, scale=4.2, density=11, bright=.6, sector=(RAD(259), RAD(106), .3, .12), cells=(*model.CELLS, .4, .12))
    return Scene(model.build(), spin=dict(lp=spin(1.7), hp=spin(2.6)), flows=[mist, cold, core], fires=[fire], lights=CAN_LIGHT, light_reach=.42,
                 eye=(-2.0, 1.45, 6.2), target=(1.08, .07, 0), roll=61, fov=36, env=1.2, key=2.7, shadow_center=(1., 0, 0), shadow_radius=2.2, ao=.15)


def bare_tube():
    """Fire in an open tube blows out of both ends."""
    r, c = .33, 1.28; st = [(c+s*d, 0, q*r, a, T) for s, d, q, a, T in ((-1, 1.25, .6, 0, .3), (-1, 1.05, .95, .55, .42), (-1, .80, 1.08, .85, .62), (-1, .56, .98, 1, .78), (-1, .28, .97, 1, .95), (1, 0, .97, 1, 1.08),
                                                      (1, .28, .97, 1, .95), (1, .56, .98, 1, .78), (1, .80, 1.08, .85, .62), (1, 1.05, .95, .55, .42), (1, 1.25, .6, 0, .3))]
    fire = Fire(st, source=c, speed=.95, both=True, scale=2.4, stretch=.62, density=6.5, bright=.36, steps=22)
    L = [((c+d, .0, .1), w, (1., g, .13)) for d, w, g in ((-.4, .40, .42), (0, .5, .5), (.4, .40, .42), (-.8, .22, .36), (.8, .22, .36))]
    return Scene(model.build(), parts=only('a'), fires=[fire], lights=L, light_reach=.6, eye=(-1.2, .8, 4.1), target=(1.30, 0, 0), roll=56, fov=30, key=3.2, env=1.4, shadow_center=(1.3, 0, 0), shadow_radius=1.1, ao=.12)


def compressor():
    """Rotor rows highlighted, the rest dimmed."""
    core = air('core', count=600, n=300, alpha=.5, width=.0032, length=.05, rate=.32, seed=5, clip=(-9, 1.48))
    return Scene(model.build(), parts=only('e')+[('hpc.r?', dict(accent=1.))], spin=dict(lp=spin(.5), hp=spin(.9)), flows=[core], dim=1.,
                 eye=(-.75, .62, 2.05), target=(1.10, .0, 0), roll=54, fov=29, shadow_center=(1.1, 0, 0), shadow_radius=.9, ao=.06)


def film():
    """One hollow turbine blade in the hot gas, wrapped in cool air from its own holes."""
    haze = Lines(model.hot_paths(seed=9, fmax=.9), count=260, alpha=.09, width=.05, length=.5, rate=.4, segs=20)
    hot = Lines(model.hot_paths(), count=420, alpha=.34, width=.010, length=.26, rate=.5, segs=20)
    cool = Lines(model.film_paths()[0], count=460, alpha=.5, width=.0085, length=.5, rate=.55, segs=18)
    return Scene(model.cooled_blade_row(), parts=[('blade', dict(glow=.52, film=1.)), ('neighbour', dict(glow=.52, film=0.)), ('platform', dict(glow=.22)), ('passages', dict(glow=0.))], flows=[haze, hot, cool],
                 eye=(-2.0, 9.7, 2.9), target=(.0, 7.93, .06), roll=6, fov=30, lens=.02, shadow_center=(0, 8., 0), shadow_radius=1.3, ao=.12, tilt=6, key=2.4,
                 bg=((.016, .010, .010), (.20, .070, .032)))


def can():
    """The perforated can, cut open, with a calm flame inside."""
    fire = Fire(model.can_fire(), source=1.5, speed=.32, scale=5.5, stretch=.45, density=24, bright=.36, erode=1.9, steps=24, sector=CUT_SECTOR, cells=(*model.CELLS, .75, .14))
    core = air('core', count=700, n=300, alpha=.5, width=.0022, length=.05, rate=.25, seed=5, clip=(-9, 1.50))
    return Scene(model.build(), parts=only('e'), spin=dict(lp=spin(.9), hp=spin(1.0)), flows=[core], fires=[fire], lights=[(p, w*.35, c) for p, w, c in CAN_LIGHT], light_reach=.2,
                 eye=(1.0, .95, 1.35), target=(1.615, .235, 0), roll=40, fov=18, shadow_center=(1.6, .1, 0), shadow_radius=.6, ao=.05, key=2.2, env=.85)


STILLS = dict(hero=(hero, 1.0), tube=(bare_tube, 2.0), compressor=(compressor, 1.0), film=(film, 1.3), can=(can, 1.0))


def corkscrew():
    """One spinning row in the tube: the air leaves it corkscrewing, at the angle engine.json gives (47 degrees)."""
    w = model.E['flow']['one_rotor']; k = w['v_theta']/w['v_axial']
    st = [(-.2, .03, .42, 0, 1.1), (.55, .10, .345, 0, 1.3), (.72, .235, .342, .1, 1.5), (.80, .255, .338, .45, 1.5), (1.05, .12, .338, .45, 1.4), (1.86, .06, .338, .4, 1.4), (2.6, .05, .40, .3, 1.4)]
    a = Annulus(st, n=260, count=520, alpha=.6, width=.0075, length=.24, rate=.42, swirl=lambda x, t: k*np.clip((x-.74)/.05, 0, 1))
    return Scene(model.build(), parts=only('b')+[('tube', dict(ghost=1.))], spin=dict(hp=spin(3.)), flows=[a], eye=(-1.2, .8, 4.1), target=(1.25, 0, 0), roll=56, fov=30, shadow_center=(1.3, 0, 0), shadow_radius=1.1, ao=.08)


STILLS['corkscrew'] = (corkscrew, 1.)
