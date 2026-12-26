#!/usr/bin/env python3
"""Jamaican cut: put Nathan's Denzel recording on the main cut's timeline, then time the captions to the voice.
  KIT=dir python3 audio/jam.py take.mp3 OUT OUT_JAM      OUT = the main cut's kit output (beats.json, voice.mp3, sfx.mp3)
Three things differ from running the kit's jamkit.py alone:
- TAKE says where each line sits in the recording (seconds), because the kit put "Useless!" with the wrong line.
- The last line is longer than its space, so "BOMBOCLAAT!" comes over the wordless payoff and "Yuh mek a jet engine!" starts
  where the main cut's last line does. The picture does not change.
- The ding and the spool-up are turned down while he talks."""
import json, os, re, sys
import numpy as np
sys.path.insert(0, os.environ['KIT'])
import jamkit
from reelkit import SR, load, write

H = os.path.dirname(os.path.abspath(__file__)); take, out, jam = sys.argv[1:4]; os.makedirs(jam, exist_ok=True)
TAKE = [(0, 3.35), (3.68, 4.61), (4.93, 9.16), (9.47, 12.69), (13.02, 14.76), (15.08, 19.52), (19.90, 22.98), (23.31, 25.45), (25.78, 28.64), (28.95, 32.22), (32.55, 36.48), (36.78, 37.73),
        (38.10, 42.23), (42.64, 45.76), (46.10, 48.78), (49.08, 52.56), (52.88, 57.80), (58.18, 62.37), (62.64, 63.84), (64.02, 65.43)]
BOMB = 61.62                                       # start of the last BOMBOCLAAT, over the payoff
J = json.load(open(H+'/story-jam.json')); R = json.load(open(out+'/beats.json')); B = R['beats']; last = B[-1]
a, b = re.match(r'(BOMBOCLAAT!) (.*)', J['lines'][-1]['say']).groups(); J['lines'][-1:] = [{'say': a}, {'say': b}]
B[-1:] = [{**last, 'start': BOMB, 'end': last['start']-.12}, {**last, 'n': last['n']+1}]
ref = jam+'/ref'; os.makedirs(ref, exist_ok=True); json.dump(R, open(ref+'/beats.json', 'w')); json.dump(J, open(ref+'/story.json', 'w'))
if not os.path.lexists(ref+'/voice.mp3'): os.symlink(os.path.abspath(out+'/voice.mp3'), ref+'/voice.mp3')
f = load(out+'/sfx.mp3'); t = np.arange(len(f))/SR     # the oven ding and the spool-up are quieter under this voice, which talks through them
f = f*(10**(np.interp(t, [48.2, 48.4, 50.4, 50.6, 56.6, 57.2, 59.4, 59.9, 62.9, 63.0], [0, -4, -4, 0, 0, -6, -6, -14, -14, 0])/20))[:, None]; write(ref+'/sfx.mp3', f.astype('f4'), '320k')
x = load(take).mean(1); jamkit.pieces = lambda *_: [x[max(0, int((p-.03)*SR)):int((q+.05)*SR)].copy() for p, q in TAKE]
jamkit.main(ref+'/story.json', take, ref, jam)

# captions: phrases (between punctuation) start and end at the pauses really heard inside each line
D = json.load(open(jam+'/beats.json')); v = load(jam+'/voice.mp3').mean(1); h = SR//100; e = np.sqrt(np.convolve(v**2, np.ones(3*h)/(3*h), 'same')[::h]+1e-12); loud = e > .05*np.percentile(e[e > 1e-3], 95); C = []; moved = 0
for bt in D['beats']:
    i0, i1 = int(bt['start']*100), min(int(bt['end']*100)+1, len(loud)); on = np.where(loud[i0:i1])[0]; t0, t1 = (i0+on[0])/100, (i0+on[-1]+1)/100
    gaps = []; i = i0+on[0]
    while i < i0+on[-1]:
        j = i
        while not loud[j]: j += 1
        if j-i >= 6: gaps.append((i/100, j/100))
        i = max(j, i+1)
    P = [p.split() for p in re.findall(r'[^.,!?:]+[.,!?:]*', bt['line'])]; w = np.cumsum([len(' '.join(p))+3 for p in P]).astype(float); est = t0+w/w[-1]*(t1-t0); S, E = [t0], []
    for k in range(len(P)-1):                      # the pause nearest to where the text says this phrase ends
        g = min([q for q in gaps if q[0] > S[-1]+.15] or [(est[k], est[k])], key=lambda q: abs((q[0]+q[1])/2-est[k])-.8*(q[1]-q[0]))
        if abs(sum(g)/2-est[k]) > .6: g = (est[k], est[k])
        E.append(g[0]); S.append(g[1])
    E.append(t1)
    for p, s, z in zip(P, S, E):
        L = np.cumsum([0]+[len(q)+1 for q in p]).astype(float); T = s+L/L[-1]*(z-s); i = 0; G = []
        while i < len(p):
            j = i+1
            while j < len(p) and j-i < 3 and len(' '.join(p[i:j+1])) <= 16: j += 1
            G.append([T[i], T[j], ' '.join(p[i:j])]); i = j
        while len(G) > 1 and G[-1][1]-G[-1][0] < .27: G[-2] = [G[-2][0], G[-1][1], G[-2][2]+' '+G[-1][2]]; G.pop()
        C += G
for q, r in zip(C, C[1:]):                         # hold each caption until the next one if the gap is tiny
    if 0 < r[0]-q[1] < .12: q[1] = r[0]
D['captions'] = [dict(start=round(float(p), 2), end=round(float(q), 2), text=t) for p, q, t in C]; json.dump(D, open(jam+'/beats.json', 'w'), indent=1, ensure_ascii=False)
print(len(C), 'captions, shortest', round(min(q-p for p, q, _ in C), 2), 's')
