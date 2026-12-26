"""Second cut: Nathan's Denzel recording on the main cut's timeline, through the shared jamkit.py (not in this repo).
python3 audio/make_jam.py KIT_DIR TAKE.mp3 MAIN_OUT/ JAM_OUT/     cuts and phrase times come from jam_phrases.json"""
import json, os, re, shutil, sys, tempfile
H = os.path.dirname(os.path.abspath(__file__))
kit, take, ref, out = sys.argv[1:5]
sys.path.insert(0, kit)
import jamkit as j  # noqa: E402

P = json.load(open(f'{H}/jam_phrases.json'))
story = json.load(open(f'{H}/story-jam.json'))
SR = j.SR


def pieces(path, lines):
    x = j.load(path).mean(1)
    return [x[int(max(0, p[0][0] - .04) * SR):int((p[-1][1] + .06) * SR)].copy() for p in P['phrases']]


j.pieces = pieces
tmp = tempfile.mkdtemp()
b = json.load(open(f'{ref}/beats.json'))
for n, t in P['start'].items():
    b['beats'][int(n) - 1]['start'] = t
json.dump(b, open(f'{tmp}/beats.json', 'w'))
for f in ('voice.mp3', 'sfx.mp3'):
    shutil.copy(f'{ref}/{f}', tmp)
j.main(f'{H}/story-jam.json', take, tmp, out)

# captions from the real phrase times instead of word length over the whole line
R = json.load(open(f'{out}/beats.json'))
caps = []
for l, ph, bt in zip(story['lines'], P['phrases'], R['beats']):
    parts = re.findall(r'[^.,!?:]+[.,!?:]*', l['say'])
    assert len(parts) == len(ph), l['say']
    a, z = max(0, ph[0][0] - .04), ph[-1][1] + .06
    k = (bt['end'] - bt['start']) / (z - a)
    for q, (t0, t1) in zip(parts, ph):
        w, G = q.split(), []
        c = [0]
        for x in w:
            c.append(c[-1] + len(x) + 1)
        at = lambda i: bt['start'] + k * (t0 + (t1 - t0) * c[i] / c[-1] - a)
        i = 0
        while i < len(w):
            n = i + 1
            while n < len(w) and n - i < 3 and len(' '.join(w[i:n + 1])) <= 16:
                n += 1
            G.append([at(i), at(n), ' '.join(w[i:n])])
            i = n
        i = 1
        while i < len(G):                                   # nothing shorter than a quarter second
            if G[i][1] - G[i][0] < .25:
                G[i - 1:i + 1] = [[G[i - 1][0], G[i][1], G[i - 1][2] + ' ' + G[i][2]]]
            else:
                i += 1
        caps += G
for i, c in enumerate(caps):                                # hold through short breaths, never over the next caption
    nxt = caps[i + 1][0] if i + 1 < len(caps) else 1e9
    c[1] = nxt if nxt - c[1] < .16 else c[1] + .05
i = 1
while i < len(caps):                                        # a very short word joins the one before it
    if caps[i][1] - caps[i][0] < .22 and caps[i][0] - caps[i - 1][1] < .05:
        caps[i - 1:i + 1] = [[caps[i - 1][0], caps[i][1], caps[i - 1][2] + ' ' + caps[i][2]]]
    else:
        i += 1
R['captions'] = [dict(start=round(a, 2), end=round(z, 2), text=t) for a, z, t in caps]
for p in (f'{out}/beats.json', f'{H}/beats-jam.json'):
    json.dump(R, open(p, 'w'), indent=1, ensure_ascii=False)
print(len(caps), 'captions')
