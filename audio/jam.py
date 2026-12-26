"""Second cut: Nathan's Denzel recording on the main cut's timeline.   python3 audio/jam.py   (needs audio/kit and audio/takes/denzel2.mp3)
The kit cuts a recording at its longest pauses, but this one pauses as long inside lines as between them, so the
18 line starts are given here (read from a word-by-word speech check) and snapped to the quietest moment nearby.
Pauses inside a line are shortened to at most 0.16 s, so lines need less speeding up. Words and voice are untouched."""
import sys,os,json,shutil
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,f'{H}/kit'); sys.dont_write_bytecode=True
import numpy as np, jamkit as J
START=[0,3.63,6.6,9.3,12.25,15.85,19.5,23.95,26.55,28.85,32.15,35.6,39.25,41.6,44.2,46.5,48.52,53.05]
PAUSE={16:.05}                                    # line 17 (index 16) is a quick list: its pauses are cut shorter
EARLY={16:.42}; FASTER={16:1.2}                   # and it starts a little early, so each word stays close to its part lighting up
def pieces(take,L):
    x=J.load(take).mean(1); SR=J.SR; h=SR//200; e=np.sqrt(np.convolve(x**2,np.ones(6*h)/(6*h),'same')[::h]+1e-12); lim=.045*np.percentile(e,95)
    cut=[0]
    for s in START[1:]:
        a,b=int((s-.22)*200),int((s+.22)*200); q=e[a:b]<=max(lim*.6,e[a:b].min()*1.3); i=np.where(q)[0]
        r=np.split(i,np.where(np.diff(i)>1)[0]+1); r=max(r,key=len); cut.append((a+(r[0]+r[-1])//2)*h)      # middle of the longest quiet run
    cut.append(len(x)); out=[]; f=int(.008*SR)
    for n,(a,z) in enumerate(zip(cut,cut[1:])):
        mx=PAUSE.get(n,.16)
        p=x[a:z]; q=np.repeat(e[a//h:z//h+1]>lim,h)[:len(p)]; q=np.pad(q,(0,len(p)-len(q))); g=np.where(q)[0]; lo,hi=max(0,g[0]-int(.03*SR)),min(len(p),g[-1]+int(.05*SR)); p,q=p[lo:hi],q[lo:hi]
        d=np.where(np.diff(np.r_[1,q.astype(int),1]))[0].reshape(-1,2); keep=[]; k=0
        for u,v in d:
            if v-u>int(mx*SR): m=int(mx/2*SR); keep.append(p[k:u+m]); k=v-m
        keep.append(p[k:]); y=keep[0].copy()
        for t in keep[1:]: w=np.linspace(0,1,f); y[-f:]=y[-f:]*(1-w)+t[:f]*w; y=np.concatenate([y,t[f:]])
        if n in FASTER: y=J.fit(y,FASTER[n])
        out.append(y)
    return out
J.pieces=pieces
def captions(B,voice):
    """word times from the voice itself: letters are spread over the sounding parts of each line only, never over its pauses"""
    x=J.load(voice).mean(1); SR=J.SR; h=SR//100; C=[]
    for b in B:
        S=b['line'].split(); p=x[int(b['start']*SR):int(b['end']*SR)]; e=np.sqrt(np.convolve(p**2,np.ones(3*h)/(3*h),'same')[::h]); on=(e>.06*np.percentile(e,95)).astype(float)
        T=np.cumsum(on)/on.sum(); Z=np.cumsum([0]+[len(w.strip('.,!?:'))+.6 for w in S]); Z=Z/Z[-1]; at=lambda z:b['start']+np.searchsorted(T,min(z+1e-6,1))*.01; W=[at(z) for z in Z[:-1]]+[b['end']]; W[0]=b['start']; i=0; G=[]
        while i<len(S):
            j=i+1
            while j<len(S) and j-i<3 and not J.re.search(r'[.,?!:]$',S[j-1]) and len(' '.join(S[i:j+1]))<=16: j+=1
            G.append([W[i],W[j] if j<len(S) else b['end']+.1,' '.join(S[i:j])]); i=j
        i=0
        while i<len(G) and len(G)>1:
            if G[i][1]-G[i][0]<.27: j=i+1 if i+1<len(G) else i-1; a,z=sorted((i,j)); G[a]=[G[a][0],G[z][1],G[a][2]+' '+G[z][2]]; del G[z]; i=max(0,a-1)
            else: i+=1
        C+=[dict(start=round(float(a),2),end=round(float(z),2),text=t) for a,z,t in G]
    return C
if __name__=='__main__':
    import tempfile; ref=tempfile.mkdtemp(); R=json.load(open(f'{H}/out/beats.json'))
    for f in ('voice.mp3','sfx.mp3'): shutil.copy(f'{H}/out/{f}',ref)
    for n,s in EARLY.items(): R['beats'][n]['start']=round(R['beats'][n]['start']-s,3)
    json.dump(R,open(f'{ref}/beats.json','w')); J.main(f'{H}/story-jam.json',f'{H}/takes/denzel2.mp3',ref,f'{H}/out-jam')
    p=f'{H}/out-jam/beats.json'; D=json.load(open(p)); D['captions']=captions(D['beats'],f'{H}/out-jam/voice.mp3'); json.dump(D,open(p,'w'),indent=1,ensure_ascii=False); shutil.copy(p,f'{H}/beats-jam.json')
    print([(b['n'],b['start'],b['end'],b['speed']) for b in D['beats']])
