"""Sewing machine sound, timed by the mechanism model.   python3 audio/stitch_sound.py  -> audio/rhythm.json, audio/stitch.wav

rhythm.json is the shaft angle against time from the start of line 17 to the end. The picture uses the same angle
(theta per frame), so every knock falls on the part that makes it. Event angles are measured from src/machine.py.
"""
import json, os, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfilt, fftconvolve
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', 'src'))
import machine as M

SR, FPS = 48000, 30
B = json.load(open(f'{H}/beats.json')); L17, L18 = B['beats'][16], B['beats'][17]
F0, F1 = int(L17['start'] * FPS), B['frames']            # shot 17 starts on this frame; end of the video
T0, T1 = F0 / FPS, F1 / FPS
SLOW, FAST, LAST = 2.0, 6.5, 1.0                        # stitches per second: start, top speed, under the last line
RAMP0, EASE = T0 + .35, 1.5                              # s: ramp starts, slowing down takes


def rate(t, fast):
    s = lambda u: (lambda v: v * v * (3 - 2 * v))(np.clip(u, 0, 1))
    up = SLOW * (fast / SLOW) ** s((t - RAMP0) / (L17['end'] - RAMP0))
    return up * (LAST / fast) ** s((t - L18['start']) / EASE)


def curve():
    """time, stitches/s, shaft angle in degrees. Top speed is trimmed so the video ends with the needle at the top."""
    t = np.linspace(T0, T1, int(round((T1 - T0) * SR)) + 1)
    turns = lambda f: np.trapezoid(rate(t, f), t)
    goal = round(turns(FAST)); a, b = FAST - 1, FAST + 1
    for _ in range(50):
        m = (a + b) / 2; a, b = (m, b) if turns(m) < goal else (a, m)
    r = rate(t, a); th = np.concatenate([[0], np.cumsum((r[1:] + r[:-1]) / 2 * np.diff(t))])
    return t, r, th * 360 * goal / th[-1], a


def events():
    """angle within one turn of the main shaft at which each part makes its noise, read off the model"""
    d = np.arange(0, 360, .1); tip = np.array([M.needle_tip(x) for x in d]); inside = np.where(tip < M.C1)[0]
    eye = np.array([np.ravel(M.takeup(x)[3])[1] for x in d])
    dog = np.array([M.feed_dog(x)[1] for x in np.arange(180, 540, .1)]); up = np.where(dog > 0)[0]
    return dict(needle_in=d[inside[0]], needle_bottom=d[tip.argmin()], needle_out=d[inside[-1]], takeup_top=d[eye.argmax()],
                hook_catch=M.CATCH, hook_second_turn=(M.CATCH + 180) % 360, loop_off=M.T_REL0, loop_off_end=M.T_REL1,
                teeth_up=(180 + up[0] * .1) % 360, teeth_down=(180 + up[-1] * .1) % 360)


rng = np.random.default_rng(301)
band = lambda x, lo, hi, n=2: sosfilt(butter(n, [lo, hi], 'bp', fs=SR, output='sos'), x)


def modes(fr, dec, amp, n):
    """struck metal: inharmonic, quickly damped partials, slightly different on every hit"""
    t = np.arange(n) / SR; y = np.zeros(n)
    for f, d, a in zip(fr, dec, amp):
        y += a * rng.uniform(.75, 1.2) * np.exp(-t / d) * np.sin(2 * np.pi * f * rng.uniform(.99, 1.01) * t + rng.uniform(0, .6))
    return y


def burst(lo, hi, dec, n, att=.0006):
    t = np.arange(n) / SR; x = band(rng.standard_normal(n + 2000), lo, hi)[2000:]
    return x / x.std() * np.exp(-t / dec) * np.minimum(1, t / att)


N = int(.12 * SR)
def thup():   return .75 * burst(140, 900, .014, N, .002) + .9 * modes([128, 205], [.022, .014], [1, .5], N) + .1 * burst(2500, 7000, .004, N)
def knock():  return .4 * burst(300, 2200, .006, N) + modes([410, 965, 1730, 2610], [.016, .011, .007, .005], [.5, .45, .3, .15], N)
def tick():   return .45 * burst(2500, 9000, .0022, N, .0002) + modes([3140, 4720, 6890, 8330], [.006, .004, .003, .002], [.3, .28, .2, .12], N)
def clack():  return .5 * burst(700, 4500, .005, N, .0003) + modes([1180, 2270, 3610, 5240], [.010, .008, .005, .003], [.45, .4, .25, .15], N)
def slip():   return .5 * burst(3000, 9000, .009, N, .004)

#        part            sound  level  (the needle in and the teeth up are the two main beats of the stitch)
HITS = [('needle_in', thup, 1.0), ('needle_bottom', knock, .55), ('hook_catch', tick, .5), ('hook_second_turn', tick, .28),
        ('loop_off', slip, .25), ('teeth_up', clack, .95), ('takeup_top', clack, .5), ('teeth_down', knock, .4)]


def synth(t, r, th, ev):
    n = len(t) - 1; y = np.zeros(n + SR); log = []
    for name, snd, lev in HITS:
        for k in range(int(th[-1] // 360) + 1):
            a = k * 360 + ev[name]
            if a >= th[-1]: break
            i = int(np.interp(a, th, np.arange(len(th)))); v = lev * (r[i] / FAST) ** .3 * rng.uniform(.88, 1.12)
            y[i:i + N] += v * snd(); log.append((round(t[i], 4), name))
    y = y[:n]; x = rng.standard_normal(n); a = np.radians(th[:n]); q = r[:n] / FAST
    g = band(x, 180, 700) + .5 * band(rng.standard_normal(n), 900, 2600)      # gears: rough noise that pulses with shaft and hook
    whirr = g / g.std() * (1 + .35 * np.cos(2 * a - .5) + .25 * np.cos(a)) * q ** .8 * .085
    u = th[:n] % 360; up, dn = ev['teeth_up'], ev['teeth_down'] + 360; w = np.where(u < up, u + 360, u)
    rub = band(rng.standard_normal(n), 1800, 6000); rub = rub / rub.std() * np.clip(np.sin(np.pi * (w - up) / (dn - up)), 0, 1) * q ** .7 * .05
    y = y + whirr + rub
    m = int(.09 * SR); ir = modes([172, 318, 545, 870], [.022, .018, .012, .008], [.5, .45, .3, .2], m); ir /= np.sqrt((ir ** 2).sum())
    y = y + .28 * fftconvolve(y, ir)[:n]                                       # cast body and table
    speech = np.zeros(n)                                                       # step back while the narrator talks
    for b in (L17, L18): speech[(t[:n] > b['start'] - .1) & (t[:n] < b['end'] + .14)] = 1
    k = np.hanning(int(.2 * SR)); speech = fftconvolve(speech, k / k.sum(), 'same')
    y = np.tanh(y / 1.6) * 10 ** (-DUCK * speech / 20); y *= .8 / abs(y).max()
    y[:24] = np.where(abs(y[:24]) < .02, .02, y[:24])                         # the kit cuts quiet starts; this keeps time zero in place
    return y.astype('f4'), sorted(log)


DUCK = 9.0      # dB
if __name__ == '__main__':
    t, r, th, top = curve(); ev = {k: round(float(v), 1) for k, v in events().items()}
    fr = np.arange(F0, F1 + 1); I = np.clip(np.round((fr / FPS - T0) * SR).astype(int), 0, len(t) - 1)
    y, log = synth(t, r, th, ev); sf.write(f'{H}/stitch.wav', y, SR, subtype='PCM_24')
    json.dump(dict(note='theta = main shaft angle (deg, 0 = needle at the top) at time frame/30; feed it to src/machine.py. Last entry is the end of the video, one past the last frame.',
                   first_frame=F0, end_frame=F1, start=round(T0, 4), end=T1, stitches=int(round(th[-1] / 360)), top_stitches_per_second=round(top, 3),
                   event_angles=ev, frames=fr.tolist(), theta=np.round(th[I], 2).tolist(), rpm=np.round(r[I] * 60, 1).tolist()), open(f'{H}/rhythm.json', 'w'))
    print(ev); print('stitches', th[-1] / 360, 'top', round(top, 3), '/s; wav', len(y) / SR, 's; hits', len(log))
    for s in (54.2, 55, 56, 56.856, 59.3, 60, 61, 61.99): print(s, 's', round(float(np.interp(s, t, r)), 2), '/s')
