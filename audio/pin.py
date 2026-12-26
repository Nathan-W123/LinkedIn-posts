"""Lines 4 to 17 are already filmed. The speech check moves their word times by a frame now and then, so this puts the
filmed ends and captions (lock.json) back into beats.json, and the finished frames stay exactly right.  python3 audio/pin.py"""
import json,os
H=os.path.dirname(os.path.abspath(__file__)); K=json.load(open(f'{H}/lock.json')); B=json.load(open(f'{H}/out/beats.json'))
a,z=K['beats'][3]['start']-.01,K['beats'][16]['end']+.2
for k,b in zip(K['beats'],B['beats']):
    if 4<=b['n']<=17:
        assert k['line']==b['line'],b['line']; b['end']=k['end']
i=lambda c:a<=c['start']<z
B['captions']=sorted([c for c in B['captions'] if not i(c)]+[c for c in K['captions'] if i(c)],key=lambda c:c['start'])
json.dump(B,open(f'{H}/out/beats.json','w'),indent=1)
