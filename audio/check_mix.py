"""Checks the finished soundtrack by numbers (nobody has listened to it).  python3 audio/check_mix.py <kit output folder> [<main cut's kit output folder> <kit folder>]
The last two are for a jamkit output, which holds only mix and voice: effects and music are rebuilt the way jamkit makes them."""
import json, os, re, subprocess as sp, sys
import numpy as np
from scipy.signal import butter, fftconvolve, sosfiltfilt
O = sys.argv[1]; SR = 48000; B = json.load(open(f'{O}/beats.json')); H = os.path.dirname(os.path.abspath(__file__)); S = json.load(open(f'{H}/story.json')); bad = []


def load(n): return np.frombuffer(sp.run(['ffmpeg', '-v', 'error', '-i', f'{O}/{n}.mp3', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout, 'f4').reshape(-1, 2)


def check(what, ok, text): print('ok  ' if ok else 'FAIL', what+':', text); bad.extend([] if ok else [what])


def lufs(p): return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', sp.run(['ffmpeg', '-hide_banner', '-nostats', '-i', p, '-af', 'ebur128=framelog=quiet', '-f', 'null', '-'], capture_output=True, text=True).stderr)[-1])


if len(sys.argv) > 3:
    db = lambda q: 10**(q/20); V = load('voice'); lv = lufs(f'{O}/voice.mp3'); J, O = O, sys.argv[2]; F = load('sfx')*db(lv-lufs(f'{O}/voice.mp3'))      # effects keep their level against the voice
    O = sys.argv[3]; M = load('music'); M = M*db(-15.5-lufs(f'{O}/music.mp3')); O = J; N = B['frames']*SR//B['fps']; x = SR*2; r = np.linspace(0, 1, x)[:, None]
    while len(M) < N: M = np.concatenate([M[:-x], M[-x:]*(1-r)+M[:x]*r, M[x:]])
    e = np.zeros(N)
    for b in B['beats']: e[int(max(0, b['start']-.12)*SR):int((b['end']+.15)*SR)] = 1
    w = np.hanning(int(.18*SR)); e = fftconvolve(e, w/w.sum(), 'same')[:, None]; M = M[:N]*db(-10)*(1-e*(1-db(-6)))*db(lv+15.5)
else: V, M, F = map(load, ('voice', 'music', 'sfx'))
n = min(map(len, (V, M, F))); V, M, F = V[:n], M[:n], F[:n]
sos = butter(4, (300, 3000), 'bp', fs=SR, output='sos'); W = int(.4*SR); lev = lambda x: 10*np.log10((x**2).mean()+1e-10)
talk = np.zeros(n, bool)
for b in B['beats']: talk[int(b['start']*SR):int(b['end']*SR)] = 1
check('length', 60 <= B['duration'] <= 70 and B['frames'] == round(B['duration']*30), f"{B['duration']} s, {B['frames']} frames")
r = sp.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f'{O}/mix.mp3', '-af', 'ebur128=peak=true:framelog=quiet', '-f', 'null', '-'], capture_output=True, text=True).stderr
I, P = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r)[-1]), float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', r)[-1])
check('loudness', abs(I+14) <= .5, f'{I} LUFS'); check('true peak', P < -1, f'{P} dBTP')
d = [lev(V[int(b['start']*SR):int(b['end']*SR)])-lev(M[int(b['start']*SR):int(b['end']*SR)]) for b in B['beats']]
check('voice over music', min(d) >= 10, f'{lev(V[talk])-lev(M[talk]):.1f} dB overall, worst line {min(d):.1f} dB (line {int(np.argmin(d))})')
q = sorted(c['at'] for c in B['sfx']); check('cue spacing', 5 <= len(q) <= 8 and min(np.diff(q)) >= 2, f'{len(q)} cues, closest {min(np.diff(q)):.2f} s')
k = int(.03*SR); env = np.sqrt(np.convolve((V**2).mean(1), np.ones(k)/k, 'same')); voiced = talk & (env > np.sqrt((V[talk]**2).mean())*10**(-14/20))      # sounding syllables, not the breath at a comma
vb, fb = sosfiltfilt(sos, V, axis=0), sosfiltfilt(sos, F, axis=0)
print('effects against the voice, 0.4 s windows, only while a syllable sounds (at least 0.2 s of it): voice minus effect, dB (>= 6 full band and >= 10 in 300-3000 Hz)')
for c, s in zip(B['sfx'], S['cues']):
    a, z = int(c['at']*SR), min(int((c['at']+s.get('len', 2.6))*SR), n); w = [i for i in range(a, max(a+1, z-W), W//4)]
    t = [i for i in w if voiced[i:i+W].mean() > .5]; quiet = [i for i in w if talk[i:i+W].mean() < .25]
    full, mid = [lev(V[i:i+W][voiced[i:i+W]])-lev(F[i:i+W][voiced[i:i+W]]) for i in t], [lev(vb[i:i+W][voiced[i:i+W]])-lev(fb[i:i+W][voiced[i:i+W]]) for i in t]; x = max(lev(F[i:i+W]) for i in w)
    text = f"{c['at']:6.2f} s, loudest {x:5.1f} dB"+(f', worst {min(full):.1f} full band (at {c['at']+(t[int(np.argmin(full))]-a)/SR:.1f} s), {min(mid):.1f} in the voice band' if t else ', no overlap')
    if quiet: text += f'; in the pause, effect over music {max(lev(F[i:i+W])-lev(M[i:i+W]) for i in quiet):+.1f}'
    check(c['sound'], not t or (min(full) >= 6 and min(mid) >= 10), text)
hi = butter(4, (3000, 8000), 'bp', fs=SR, output='sos'); vh, fh = sosfiltfilt(hi, V, axis=0), sosfiltfilt(hi, F, axis=0)
for c, s in zip(B['sfx'], S['cues']):               # consonants live here; shown for information
    w = np.zeros(n, bool); w[int(c['at']*SR):int((c['at']+s.get('len', 2.6))*SR)] = 1; w &= talk
    if '/' in c['sound']: print(f"     {c['sound']}: voice minus effect in 3-8 kHz over all its spoken part {lev(vh[w])-lev(fh[w]):.1f} dB")
print('all pass' if not bad else 'FAILED: '+', '.join(bad)); sys.exit(bool(bad))
