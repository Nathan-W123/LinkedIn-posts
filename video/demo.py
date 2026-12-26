"""Smallest working shots file: python3 video/render.py --shots demo --frames 0:180 --scale .5 --sub 4 --out demo.mp4
Copy the pattern into shots.py (render.py loads shots.py by default and calls at(t))."""
import look
import model
from anim import K, path, spin
from flow import Fire
from scene import Scene, Timeline


def a():
    """compressor row 1 arrives in amber, settles to metal, then the tube turns to glass"""
    hp = spin(K((0, 0.), (2.5, 3.)))
    return Scene(model.build(), parts=look.only('b')+[('tube', dict(ghost=K((2.6, 0), (3.2, 1)))), ('hpc.r1*', dict(visible=K((.4, 0), (.7, 1)), offset=K((.4, (-.5, 0, 0)), (1.3, (0, 0, 0))), accent=K((1.6, 1), (2.4, 0)))), ('shaft.hp.front', dict(visible=K((.4, 0), (.7, 1))))],
                 spin=dict(hp=hp), dim=K((.3, 0), (.6, 1), (1.6, 1), (2.4, 0)), roll=56, fov=30, eye=path((0, (-1.2, .8, 4.1)), (3, (-1.8, 1.0, 3.4)), (6, (-1.0, 1.1, 3.2))), target=(1.25, 0, 0), shadow_center=(1.3, 0, 0), shadow_radius=1.1, ao=.12)


T = Timeline([(0, a), (3.6, look.hero), (4.8, look.film)], captions=[(.5, 1.2, 'Spinning'), (1.2, 2., 'blades'), (2., 3.4, 'push air in')], names=[(1., 3.4, 'compressor')], headlines=[(3.6, 6, "Why don\'t jet engines melt?")])
at = T.at
