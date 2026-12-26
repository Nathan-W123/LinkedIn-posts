"""Rebuilds audio/cues/*.wav from the mechanism model, then writes the cues into story.json and cue_times.md.
  python3 audio/make_cues.py            (about a minute; needs numba)
Every sound is the simulated hammer hitting the simulated string (src/action.py), heard through the
soundboard of src/string_note.py. Only the string is retuned: the music track sits 48.5 cents under
concert pitch in B minor / D major, so the C4 string of the model (261.6 Hz) is tightened to the track's
own D4 (285.5 Hz) and simulated again. Re-simulating (not pitch shifting src/out/*.wav) keeps the hammer times."""
import os,sys,json
H=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,os.path.join(H,'..','src')); sys.dont_write_bytecode=True
import numpy as np
from scipy.signal import resample_poly,fftconvolve,lfilter
from scipy.io import wavfile
import action as A, build as B, string_note as S
SR=48000; FPS=30; CENTS=-48.5; f0=A.F1; L0=A.LSTR; T0=A.TEN; IR=S.board_ir()
hz=lambda midi:440*2**((midi-69+CENTS/100)/12)
db=lambda x:10**(x/20)
def string(f,same_length=True):
    """retune: same_length = more tension (the single note); otherwise same wire and tension, other length (the figure)"""
    n=A.n; A.LSTR=L0 if same_length else L0*f0/f; A.TEN=4*A.LSTR**2*f**2*A.MU; b=A.BINH0*(T0/A.TEN)*(L0/A.LSTR)**2
    A.WN=2*np.pi*f*n*np.sqrt(1+b*n**2); A.MN=A.MU*A.LSTR/2; A.CB=A.TEN*n*np.pi/A.LSTR*(-1.)**n
    A.CR=np.sqrt(9*np.pi**2*A.RHO*A.WN**3*A.ASTR**4/(4*A.CAIR**2)*(A.LSTR/2)*A.RHO*A.CAIR/(4*np.pi))
A.BINH0=A.BINH
def pressed(length,blow=.064,**k): return A.simulate(B.press(.04,blow)+[(length,10.6)],length,**k)
def sound(r,bare=False):
    x=S.notes(r)[1 if bare else 0]; t=B.strikes(r); return x,t
def two_blows(r,keep):
    """same modes, driven by the simulated hammer force up to the end of blow number `keep`, then left to ring"""
    F=r['FH'][:,0].copy(); st=B.strikes(r)[keep-1]; F[int((st['t']+st['contact_ms']/1e3+.002)/A.DT):]=0; y=0; d=A.DT
    for m in range(A.NM):   # av+=d*(F*phi/M-w2*a-R*av); a+=d*av, as in action.run
        w2=A.WN[m]**2; b=[d*d*A.PHI[m]/A.MN]; a=[1,-(2-d*A.RN[m]-d*d*w2),1-d*A.RN[m]]; y=y+A.CB[m]*lfilter(b,a,F)
    return y
def cut(x,t0): return x[max(0,int(round((t0-.005)*SR))):].copy()            # blow 5 ms into the file
def env(n,pts):
    t=np.arange(n)/SR; return db(np.interp(t,[p[0] for p in pts],[p[1] for p in pts]))
def save(n,x):
    x=x/abs(x).max()*.8; wavfile.write(f'{H}/cues/{n}.wav',SR,np.stack([x,x],1).astype(np.float32))
    return .005-np.argmax(abs(x)>.01)/SR                                       # reelkit trims to the first sample over 0.01
def main():
    os.makedirs(f'{H}/cues',exist_ok=True); off={}; D4=hz(62); string(D4); cues=[]; rows=[]
    st=json.load(open(f'{H}/story.json')); bp=f'{H}/out/beats.json'; beats=json.load(open(bp))['beats'] if os.path.exists(bp) else None
    def cue(n,x,line,frame,gain,ln,what,extra=()):
        o=save(n,x)
        if beats is None: return                   # fresh checkout: wavs only, story.json already holds the cues
        t=frame/FPS; at=t-o; b=beats[line-1]; e='end' if abs(at-b['end'])<abs(at-b['start']) else 'start'
        cues.append(dict(line=line-1,at=e,offset=round(at-b[e],4),sound=f'cues/{n}.wav',gain=gain,len=ln))
        rows.append((line,n,what,t)); rows.extend((line,n,w,t+d) for w,d in extra)
    P=pressed
    def damped(land):    # key let up so that the damper lands `land` seconds after the blow
        up=land-.02
        for _ in range(2):
            up=round(up/2.5e-4)*2.5e-4               # whole output steps, or action.run writes past its arrays
            r=A.simulate(B.press(.04)+[(up,10.6),(up+.12,-.3),(up+1.,-.3)],up+1.); s0=B.strikes(r)[0]['t']; d=B.events('full',r)['damper_down']-s0; up+=land-d
        return r,s0,d
    r,s0,d=damped(1.834); x=cut(S.notes(r)[0],s0)
    cue('hook',x*env(len(x),[(0,0),(.4,0),(1.7,10.5),(9,10.5)]),1,101,-11,2.4,'hammer hits the string',[('string stops dead (felt lands)',d)])
    held=P(4.); s0=B.strikes(held)[0]['t']; b,w=(cut(x,s0) for x in S.notes(held))
    k=slice(0,SR); print('board minus bare string, dB:',round(20*np.log10(S.rms(b[k])/S.rms(w[k])),1))
    cue('tap_string',w,3,214,-25,.9,'tap on the bare string')
    cue('tap_board',b,4,376,-10,1.05,'same tap, now with the soundboard')
    r=P(1.2,force=8.,letoff=False); s=B.strikes(r); cue('choked',cut(S.notes(r)[0],s[0]['t']),7,653,-10,.9,'hammer hits and stays on the string')
    cue('ring',b*env(len(b),[(0,0),(.25,0),(1.05,0),(1.25,8),(9,10)]),10,972,-9,1.95,'hammer hits, free flight')
    r=P(1.5,check=False); s=B.strikes(r); print('uncaught hammer hits at',[round(q['t']-s[0]['t'],3) for q in s])
    r['FH'][:,1]=two_blows(r,2); cue('double',cut(S.notes(r)[0],s[0]['t']),13,1338,-10,.95,'first hit',[('second hit',s[1]['t']-s[0]['t'])])
    r,s0,d=damped(118/FPS); x=cut(S.notes(r)[0],s0)
    # gain ramps in hook, ring and here hold the ringing note up against the voice: levels are mixed, not measured
    e=env(len(x),[(0,0),(.4,0),(3.9,24),(9,24)])*env(len(x),[(0,0),(.5,0),(.7,-3),(2.25,-3),(2.4,0),(9,0)])
    cue('ring_damped',x*e,14,1421,-11,d+.6,'one clean hit, hammer caught',[('felt damper lands, note cut',d)])
    F=[0,10,19,29,38,48,58]; M=[50,54,59,62,66,71,74]; N='D3 F#3 B3 D4 F#4 B4 D5'.split(); V=[1,1,1,0,0,0,-1]; y=np.zeros(4*SR); ex=[]
    for f,m,nm,g in zip(F,M,N,V):
        string(hz(m),False); r=P(3.,.075); q=B.strikes(r); x=cut(S.notes(r)[0],q[0]['t']); x=x/S.rms(x[:SR//4])*db(g); print(nm,round(hz(m),1),'Hz, hammer',round(q[0]['v'],2),'m/s, blows',len(q))
        x[-4800:]*=np.linspace(1,0,4800); i=int(f/FPS*SR); x=x[:len(y)-i]; y[i:i+len(x)]+=x; ex.append((f'note {nm}',f/FPS))
    cue('payoff',y,17,1656,-7,2.95,'note D3',ex[1:])
    if beats is None: return
    st['cues']=cues; json.dump(st,open(f'{H}/story.json','w'),indent=1,ensure_ascii=False)
    with open(f'{H}/cue_times.md','w') as g:
        g.write('# Strike times (video time; frame = time x 30, frame 0 is the first)\n\nPut the visible contact on the frame given. Written by make_cues.py.\n\n| Line | Sound | What must be seen | Time (s) | Frame |\n|---|---|---|---|---|\n')
        for l,n,w,t in rows: g.write(f'| {l} | {n} | {w} | {t:.3f} | {round(t*FPS)} |\n')
if __name__=='__main__': main()
