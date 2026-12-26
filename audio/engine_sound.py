"""The engine's own three sounds, computed from src/engine.json (speeds, blade counts, coast-down and spool-up curves).

  python3 audio/engine_sound.py [out_dir]      default audio/gen (gitignored); story.json points there

coastdown.wav  compressor with nothing driving it          (line 5)
flameout.wav   fire rumble swallowed by a rush of air, cut  (line 8)
spoolup.wav    fan, compressor and jet up to full speed     (from the fan locking, line 16, to the payoff)
Pitches are scaled (PITCH) and times stretched; blade-count ratios, shaft ratio and curve shapes are the model's.
300-3000 Hz is held down while the narrator speaks. Seeded, so every run is identical.
"""
import json, os, sys
import numpy as np, soundfile as sf
H = os.path.dirname(os.path.abspath(__file__)); SR = 48000
E = json.load(open(f'{H}/../src/engine.json')); TR = E['transients']
HP, LP = (E['spools'][k]['rpm']/60 for k in ('HP', 'LP')); COUNT = {r['name']: r['count'] for r in E['rows']}
PITCH = dict(hp=.62, fan=.45)           # compressor 6.7-11.3 kHz -> 4.2-7.0 kHz, fan 1.4 kHz -> 630 Hz
rng = np.random.default_rng(7)
db = lambda x: 10**(x/20)
ramp = lambda t, a, b: .5-.5*np.cos(np.pi*np.clip((t-a)/(b-a), 0, 1))


def band(x, lo, hi, w=.25):
    """keep lo..hi Hz with soft shoulders, w in octaves"""
    f = np.log2(np.maximum(np.fft.rfftfreq(x.shape[-1], 1/SR), 1.)); s = lambda c: 1/(1+np.exp(-(f-np.log2(c))/(w/4)))
    return np.fft.irfft(np.fft.rfft(x)*s(lo)*(1-s(hi)), x.shape[-1])


def noise(n, lo, hi, w=.25):
    x = band(rng.standard_normal((2, n+SR)), lo, hi, w)[:, :n]; return x/x.std()          # two channels, unit RMS


def slow(n, hz):
    """slow random wander, unit RMS"""
    k = int(n/SR*hz*2)+6; return np.interp(np.arange(n)/SR*hz*2, np.arange(k), rng.standard_normal(k)*1.22)


def tone(speed, hz, wobble=22., steady=.45):
    """blade-passing tone that follows `speed`: the pitch wanders a little and the level breathes, so it is never a clean sine"""
    n = len(speed); ph = 2*np.pi*np.cumsum(speed*hz*(1+.0025*slow(n, 5)))/SR
    env = lambda: steady+.6*(slow(n, wobble)+1j*slow(n, wobble))
    both, side = env(), [env(), env()]
    return np.stack([np.real((.75*both+.45*s)*np.exp(1j*ph)) for s in side])


def compressor(v, p=1.5):
    """whine of the seven compressor rows, their second harmonics, and the shaft's own hum; v = speed fraction"""
    y = sum(tone(v, COUNT[f'HPC rotor {i}']*HP*PITCH['hp'])*a for i, a in zip(range(1, 8), (1., .5, .3, .55, .2, .15, .3)))
    y += .22*tone(v, 2*COUNT['HPC rotor 1']*HP*PITCH['hp'])
    hum = sum(tone(v, k*HP*PITCH['hp'], 8)*a for k, a in ((1, .8), (2, .35)))
    return y*v**p, hum*v**1.1


def finish(name, y, mid, tail=.0, fade=(.03, .12)):
    """hold 300-3000 Hz at mid(t), fade the ends, set the peak, add silence, save"""
    n = y.shape[1]; t = np.arange(n)/SR; v = band(np.pad(y, ((0, 0), (0, SR//2))), 270, 3300, .3)[:, :n]
    y = band(np.pad(y-v+v*mid, ((0, 0), (0, SR//2))), 45, 13000)[:, :n]
    y = y*ramp(t, 0, fade[0])*(1-ramp(t, n/SR-fade[1], n/SR)); y = y/np.abs(y).max()*.8
    if tail: y = np.pad(y, ((0, 0), (0, int(tail*SR))))
    sf.write(f'{OUT}/{name}.wav', y.T, SR, subtype='PCM_24')
    skip = np.argmax(np.abs(y).max(0) > .01)/SR          # the kit drops everything before the first sample over 0.01
    print(f'{name}: {y.shape[1]/SR:.2f} s, peak {np.abs(y).max():.2f}, RMS {20*np.log10(y.std()):.1f} dB, kit trims {skip*1000:.0f} ms off the front')


def coastdown(T=2.6, hold=.45, stretch=1.7):
    """model time runs `stretch` times slower on screen"""
    n = int(T*SR); t = np.arange(n)/SR; c = TR['spool_down']; v = np.interp(np.maximum(t-hold, 0)/stretch, c['t'], c['hp_speed_fraction'])
    v = np.convolve(np.pad(v, 2400, 'edge'), np.hanning(4801)/2400, 'valid')[:n]
    whine, hum = compressor(v); air = noise(n, 3000, 9000, .8)*v**2.5+.5*noise(n, 80, 300, .5)*v**1.5
    finish('coastdown', .6*whine+.9*hum+.4*air, db(-8), fade=(.12, .5))


def flameout(T=1.98):
    n = int(T*SR); t = np.arange(n)/SR; g = ramp(t, .15, 1.75)
    flutter = np.clip(1+.35*slow(n, 9)+.2*slow(n, 24), .2, 2.2); fire = noise(n, 45, 260, .6)*flutter
    crackle = np.zeros(n); at = rng.integers(0, int(1.3*SR), 26); crackle[at] = rng.uniform(.3, 1, 26)*rng.choice([-1, 1], 26)
    k = np.exp(-np.arange(500)/70)*rng.standard_normal(500); crackle = np.convolve(crackle, k)[:n]
    gust = np.clip(1+.16*slow(n, 6)+.10*slow(n, 19), .4, 1.7); lo, hi = noise(n, 150, 2500, 1.), noise(n, 2500, 8500, .9)
    rush = (lo*(1-.35*g)+hi*(.08+.42*g))*gust*(.10+1.25*g**1.4)         # louder and brighter as the air speeds up
    y = .55*fire*(1-ramp(t, .5, 1.5))+.5*crackle*(1-g)+rush
    finish('flameout', y, db(-7), tail=.5, fade=(.15, .06))             # torn off in 60 ms, then nothing


def spoolup(T=7.15, gap=(5.2, 5.55), full=3.6):
    """rises on the model's curve (its seconds 4 to 12.5) in `full` s; the voice band opens only in the wordless gap"""
    n = int(T*SR); t = np.arange(n)/SR; c = TR['spool_up']; m = 4+8.5*np.minimum(t/full, 1.17)
    vh, vl = (np.interp(m, c['t'], c[k]) for k in ('hp_speed_fraction', 'lp_speed_fraction'))
    whine, hum = compressor(vh, 1.2); f = LP*PITCH['fan']; B = COUNT['fan']
    fan = sum(tone(vl, k*B*f, 14)*a for k, a in ((1, 1.), (2, .5), (3, .28), (4, .15)))
    buzz = sum(tone(vl, k*f, 10)*a for k, a in zip(range(2, 46), rng.uniform(.03, .2, 44)))     # shaft-order growl of a fan with supersonic tips
    gust = np.clip(1+.12*slow(n, 3)+.08*slow(n, 11), .5, 1.6)
    jet = (noise(n, 60, 420, .8)*1.1+noise(n, 300, 2600, 1.2)*.8+noise(n, 2600, 9000, 1.2)*.24)*gust*(.16+.84*vl**1.6)
    o = ramp(t, *gap); y = .4*whine+.5*hum+(.55*fan+.6*buzz)*vl**2+.9*jet
    level = (.72+.28*o)*(1-.9*ramp(t, 6.35, T))                           # low under the words, full in the gap, away before the last line
    finish('spoolup', y*level, db(-16)+(1-db(-16))*o, fade=(.25, .25))


if __name__ == '__main__':
    OUT = sys.argv[1] if len(sys.argv) > 1 else f'{H}/gen'; os.makedirs(OUT, exist_ok=True)
    coastdown(); flameout(); spoolup()
