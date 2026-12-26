"""After a locked rerun of the kit: keep the old word times of unchanged lines (video/shots.py uses them) and take the
new ones only for changed lines.  python3 audio/merge_beats.py OUT/beats.json"""
import json, os, sys
H = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'beats.json')
old, new = json.load(open(H)), json.load(open(sys.argv[1]))
assert old['frames'] == new['frames'] and [b['start'] for b in old['beats']] == [b['start'] for b in new['beats']]
def words(d, b, n):
    return [c for c in d['captions'] if b['start'] - .05 <= c['start'] < n]
caps, ends = [], [b['start'] - .05 for b in old['beats'][1:]] + [1e9]
for a, b, n in zip(old['beats'], new['beats'], ends):
    caps += words(old, a, n) if a['line'] == b['line'] else words(new, b, n)
new['captions'] = caps
for p in (H, sys.argv[1]):
    json.dump(new, open(p, 'w'), indent=1)
print(len(caps), 'captions, last:', caps[-3:])
