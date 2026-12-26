"""Computed engine sounds for the kit, one thump for each fire SEEN in the film (written outside the repo).
python3 audio/make_engine_sounds.py OUT/own        prints the time of the first fire of each, for make_story.py"""
import os
import sys
import numpy as np
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
sys.path[:0] = [R, os.path.join(R, 'video')]
from src import sound as s  # noqa: E402
import shots  # noqa: E402

SR = s.SR


def thump(speed=5400.0, seconds=.7):
    """One cylinder's burn and exhaust pulse from the model, with a little drive so small speakers carry it."""
    th = np.minimum(-60 + speed * np.arange(int(seconds * SR)) / SR, 640)
    x = s._filter(np.gradient(s._pulse(th, 0)))
    return np.tanh(2.2 * x / np.abs(x).max())


def fires(names, step):
    """Film times at which the crank passes a firing point (every `step` degrees of the cycle)."""
    out, last = [], None
    for f in range(shots.FRAMES):
        if shots.shot_of(f) in names:
            th = shots.state(f)['theta']
            if last is not None and 0 < th - last < 180 and np.floor(th / step) > np.floor(last / step):
                out.append(f / shots.FPS)
            last = th
    return out


def track(times, gains):
    x = np.zeros(int((times[-1] - times[0] + .7) * SR) + 10)
    t = thump()
    for a, g in zip(times, gains):
        i = int((a - times[0]) * SR)
        x[i:i + len(t)] += g * t
    return .8 * x / np.abs(x).max()


out = sys.argv[1]
os.makedirs(out, exist_ok=True)
hero = fires(('hero',), 180)
one = fires(('lurch', 'lurch2'), 720)
end = [t for t in fires(('finale',), 180) if t > 56.6]
s.write_wav(f'{out}/four.wav', track(hero, [1] * len(hero)))
s.write_wav(f'{out}/one.wav', track(one, [1] * len(one)))
s.write_wav(f'{out}/payoff.wav', track(end, [1 if t < 59.4 else .35 for t in end]))    # softer under the last line
s.write_wav(f'{out}/shot.wav', s.synth('shot', 1.2))
print('first fires', hero[0], one[0], end[0], '| all', hero, one, end)
