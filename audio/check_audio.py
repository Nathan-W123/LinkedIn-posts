"""python3 check_audio.py <kit output folder>  Measures the finished sound. Nobody has listened: this is numbers only."""
import sys, os, json, re, subprocess as sp, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); O = sys.argv[1]; SR = 48000; bad = []
def load(n):
    r = sp.run(['ffmpeg', '-v', 'error', '-i', f'{O}/{n}.mp3', '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(r, 'f4').reshape(-1, 2)
db = lambda x: 20*np.log10(x+1e-9)
rms = lambda a: float(db(np.sqrt((a**2).mean())))
def ok(name, good, text):
    print(('ok   ' if good else 'FAIL ')+name+': '+text)
    if not good: bad.append(name)
B = json.load(open(f'{O}/beats.json')); R = json.load(open(f'{H}/beats.json')); b = B['beats']
mix, voice, music, sfx = map(load, ('mix', 'voice', 'music', 'sfx'))
r = sp.run(['ffmpeg', '-hide_banner', '-nostats', '-i', f'{O}/mix.mp3', '-af', 'ebur128=peak=true:framelog=quiet', '-f', 'null', '-'], capture_output=True, text=True).stderr
L = float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r)[-1]); P = float(re.findall(r'Peak:\s+(-?[\d.]+) dBFS', r)[-1])
ok('loudness', abs(L+14) <= .5, f'{L} LUFS (want -14)'); ok('clipping', P < 0, f'true peak {P} dBTP, {int((np.abs(mix) >= .999).sum())} full-scale samples')
d = max(max(abs(x['start']-y['start']), abs(x['end']-y['end'])) for x, y in zip(b, R['beats']))
ok('length', B['frames'] == R['frames'] and 60 <= B['duration'] <= 70, f"{B['duration']} s, {B['frames']} frames")
ok('voice timing', len(b) == len(R['beats']) and d <= .02, f'largest shift from audio/beats.json {d:.3f} s')
cut = lambda a, s, e: a[int(s*SR):int(e*SR)]
g = [(rms(cut(voice, x['start'], x['end']))-rms(cut(music, x['start'], x['end'])), x['n']) for x in b]
ok('voice over music', min(g)[0] >= 10, f'smallest gap {min(g)[0]:.1f} dB (line {min(g)[1]})')
at = sorted((q['at'], q['sound']) for q in B['sfx']); gap = min(y[0]-x[0] for x, y in zip(at, at[1:]))
ok('effects', 5 <= len(at) <= 8 and gap >= 1.999, f'{len(at)}, closest starts {gap:.3f} s apart')
n = SR//10                                       # loudest 0.1 s of the effect against the voice line it overlaps
peak = lambda a: max(rms(a[i:i+n]) for i in range(0, max(1, len(a)-n+1), n//4)) if len(a) else -180
for i, (t, s) in enumerate(at):
    end = min(t+2.6, at[i+1][0] if i+1 < len(at) else 99); print(f'     {t:7.3f} s {s:15} loudest 0.1 s {peak(cut(sfx, t, end)):.1f} dB')
    for x in b:
        lo, hi = max(t, x['start']), min(end, x['end'])
        if hi-lo > .02 and peak(cut(sfx, lo, hi)) > -60:
            m = peak(cut(voice, x['start'], x['end']))-peak(cut(sfx, lo, hi))
            ok(f'{s} under line {x["n"]}', m >= 6, f'{m:.1f} dB below the voice, {hi-lo:.2f} s overlap')
print('word check: printed by reelkit.py when it runs'); print('ALL PASS' if not bad else f'FAILED: {bad}'); sys.exit(bool(bad))
