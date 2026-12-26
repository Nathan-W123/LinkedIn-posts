"""Watch ticks built from the model's own event times (../src/motion.py), and two landing hits.  python3 make_ticks.py -> *.wav here.

One tick = three clicks: the pin hits the fork, the tooth pushes the ruby (impulse), the next tooth is caught (lock, loudest).
Each click is a few damped metal modes at 3 to 9 kHz over a small lower body, so a phone speaker plays it.
Every wav starts exactly on the first click: the kit trims leading silence, so silence there would shift the timing.
"""
import os, sys, numpy as np, soundfile as sf
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', 'src'))
import motion
SR = 48000
SLOW = 25                  # slow tick: the real 12.6 ms becomes 0.32 s
#        level, pitch, ring (longer = heavier hit)
CLICK = {'fork_hit': (.40, 1.12, .8), 'impulse': (.50, .90, 1.0), 'lock': (1.0, 1.0, 1.25)}
MODES = [(3150, 1.0, .0060), (4420, .8, .0048), (6130, .55, .0034), (8700, .35, .0022)]    # Hz, level, decay s
BODY = [(780, .55, .0090), (1450, .5, .0070)]

def click(kind, stone, ring=1.0):
    g, p, r = CLICK[kind]; p *= 1.0 if stone == 'exit' else .955      # the two stones sound slightly different
    r *= ring; t = np.arange(int(.12*SR))/SR
    x = sum(a*np.exp(-t/(d*r))*np.cos(2*np.pi*f*p*t) for f, a, d in MODES+BODY)
    return g*x/sum(a for _, a, _ in MODES+BODY)

def hit(modes, click_level):
    """a part landing: damped low modes that a phone can still play, with one metal click on top"""
    t = np.arange(int(1.0*SR))/SR
    x = sum(a*np.exp(-t/d)*np.cos(2*np.pi*f*t) for f, a, d in modes)/sum(a for _, a, _ in modes)
    c = click_level*click('lock', 'exit', 2.0); x[:len(c)] += c
    return .8*x/np.abs(x).max()

def ticks(n, slow=1, ring=1.0):
    """n ticks starting at the first fork_hit; returns sound and the lock times counted from the start"""
    ev = [e for e in motion.events(0, .2*n) if e[1] in CLICK]; t0 = ev[0][0]
    a = np.zeros(int(((ev[-1][0]-t0)*slow+.55)*SR)); locks = []        # the kit fades the last 1/3 s: keep it silent
    for t, k, s in ev:
        i = round((t-t0)*slow*SR); c = click(k, s, ring); a[i:i+len(c)] += c
        if k == 'lock': locks.append((t-t0)*slow)
    return .8*a/np.abs(a).max(), locks

if __name__ == '__main__':
    for name, a in (('fork_catch', hit([(170, 1, .09), (410, .9, .06), (930, .6, .035), (2100, .4, .02)], .9)),
                    ('dial_land', hit([(140, 1, .12), (330, .9, .08), (690, .5, .04)], .25))):
        sf.write(os.path.join(H, name+'.wav'), a, SR)
    for name, n, slow, ring in (('tick_slow', 1, SLOW, 2.2), ('tick_run', 9, 1, 1.0), ('tick_five', 5, 1, 1.0)):
        a, locks = ticks(n, slow, ring); sf.write(os.path.join(H, name+'.wav'), a, SR)
        print(f'{name}.wav {len(a)/SR:.2f} s, locks at', [round(x, 3) for x in locks])
