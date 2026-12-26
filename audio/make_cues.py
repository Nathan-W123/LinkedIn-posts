"""Rebuilds audio/cues/*.wav from the mechanism model, then writes the cues into story.json and the strike times into cue_times.json / .md.
  python3 audio/make_cues.py            (about half a minute; needs numba and a current audio/out/beats.json)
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
def one_blow(r,k,length):
    """the same string modes at rest, driven only by the simulated hammer force of blow k (0 = first), left to ring"""
    q=B.strikes(r)[k]; d=A.DT; F=np.zeros(int(length/d)); i=int(q['t']/d)-50; n=int(q['contact_ms']/1e3/d)+150
    w=r['FH'][i:i+n,0]; i0=int(.01/d); F[i0:i0+n]=w; y=0
    for m in range(A.NM):   # av+=d*(F*phi/M-w2*a-R*av); a+=d*av, as in action.run
        w2=A.WN[m]**2; b=[d*d*A.PHI[m]/A.MN]; a=[1,-(2-d*A.RN[m]-d*d*w2),1-d*A.RN[m]]; y=y+A.CB[m]*lfilter(b,a,F)
    x=S.notes(dict(FH=np.stack([F,y,0*F],1)))[0]; return cut(x,.01+50*d),q['v']
def cut(x,t0): return x[max(0,int(round((t0-.005)*SR))):].copy()            # blow 5 ms into the file
def env(n,pts):
    t=np.arange(n)/SR; return db(np.interp(t,[p[0] for p in pts],[p[1] for p in pts]))
def save(n,x):
    x=x/abs(x).max()*.8; wavfile.write(f'{H}/cues/{n}.wav',SR,np.stack([x,x],1).astype(np.float32))
    return .005-np.argmax(abs(x)>.01)/SR                                       # reelkit trims to the first sample over 0.01
GRID0,GRID=55.2,.32                       # the music's eighth notes near the end of the video
def main():
    os.makedirs(f'{H}/cues',exist_ok=True); D4=hz(62); string(D4); cues=[]; hits=[]
    st=json.load(open(f'{H}/story.json')); bp=f'{H}/out/beats.json'
    if not os.path.exists(bp): sys.exit('run the kit first: python3 audio/kit/reelkit.py audio/story.json audio/out (cues that are missing: empty the cues list, make_cues.py fills it)')
    beats=json.load(open(bp))['beats']; LK=json.load(open(f'{H}/'+st['lock']))['beats'] if st.get('lock') else beats   # the kit places cues from the locked line times
    at=lambda line,e,o:round((beats[line-1][e]+o)*FPS)       # nearest video frame
    def cue(n,x,line,e,gain,ln,ids):
        """ids: (id, frame, what must be seen); the first one is the blow at 5 ms into x"""
        o=save(n,x); t=ids[0][1]/FPS-o; cues.append(dict(line=line-1,at=e,offset=round(t-LK[line-1][e],4),sound=f'cues/{n}.wav',gain=gain,len=round(ln,3))); hits.extend(ids)
    P=pressed
    def damped(land):    # key let up so that the damper lands `land` seconds after the blow
        up=land-.02
        for _ in range(3):
            up=round(up/2.5e-4)*2.5e-4               # whole output steps, or action.run writes past its arrays
            r=A.simulate(B.press(.04)+[(up,10.6),(up+.12,-.3),(up+1.,-.3)],up+1.); s0=B.strikes(r)[0]['t']; d=B.events('full',r)['damper_down']-s0; up+=land-d
        print('damper lands',round(d,4),'wanted',round(land,4)); return cut(S.notes(r)[0],s0)
    held=P(4.); s0=B.strikes(held)[0]['t']; b,w=(cut(x,s0) for x in S.notes(held))
    k=slice(0,SR); print('board minus bare string, dB:',round(20*np.log10(S.rms(b[k])/S.rms(w[k])),1))
    # opening: a hammer on a block of wood. Modes of a free wooden bar (1 : 2.756 : 5.404 : 8.933), tuned to the track's D, damped like wood, plus the short click of contact
    t=np.arange(int(1.2*SR))/SR; f=hz(74); x=sum(g*np.sin(2*np.pi*f*r*t)*np.exp(-t/d) for r,g,d in ((1,1,.16),(2.756,.5,.07),(5.404,.22,.03),(8.933,.1,.015)))
    x+=.25*np.random.default_rng(3).normal(size=len(t))*np.exp(-t/.004); x=np.concatenate([np.zeros(int(.005*SR)),x*np.minimum(1,t/.0008)])
    cue('knock',x,1,'start',-10,1.1,[('knock',at(1,'start',.92),'hammer hits the block of wood')])
    cue('tap_string',w,2,'start',-24,.9,[('tap_string',at(2,'start',.9),'the same hammer taps one bare string')])
    cue('tap_board',b,4,'end',-10,1.05,[('tap_board',at(4,'end',0),'same tap, now with the soundboard')])
    r=P(1.2,force=8.,letoff=False); q=B.strikes(r); cue('choked',cut(S.notes(r)[0],q[0]['t']),7,'start',-10,.9,[('choke',at(7,'start',1.045),'hammer hits and stays on the string')])
    # gain ramps in hook, ring and ring_damped hold the ringing note up against the voice: levels are mixed, not measured
    cue('ring',b*env(len(b),[(0,0),(.25,0),(1.05,0),(1.25,8),(9,10)]),10,'end',-9,1.95,[('ring',at(10,'end',-1.145),'hammer hits, free flight')])
    # one file, two blows: the wanted repeat after line 12, the unwanted hit on the word "twice"
    a,c=at(12,'end',.25),at(13,'end',-.5); gap=(c-a)/FPS
    x,v1=one_blow(A.simulate(**B.scen()['repeat_nocheck']),1,5.); y,v2=one_blow(A.simulate(**B.scen()['letoff']),1,2.)
    e=lambda z:S.rms(z[:SR//10]); print('repeat',round(v1,2),'m/s; unwanted hit',round(v2,2),'m/s, model level dB:',round(20*np.log10(e(y)/e(x)),1))
    x=x*env(len(x),[(0,0),(.3,0),(.5,-3),(9,-3)]); i=int(round(gap*SR)); y=y[:len(x)-i]; x[i:i+len(y)]+=y*db(BOOST2)
    cue('repeat_then_double',x,12,'end',-9,gap+.95,[('repeat_ok',a,'the second, wanted note: hammer hits'),('second_hit',c,'the unwanted extra hit')])
    # one clean hit on "catches", at least 2 s after the unwanted one; the damper lands on the word "drops"
    a,b=max(at(14,'end',-1.24),c+2*FPS),at(16,'start',.99); d=(b-a)/FPS; x=damped(d)
    g=beats[14]['end']-a/FPS; g0=beats[14]['start']-a/FPS          # dipped a little under line 15
    x=x*env(len(x),[(0,0),(.4,0),(1.2,5),(2.0,13),(2.6,20),(3.4,24),(3.9,22),(5.1,29),(9,29)])*env(len(x),[(0,0),(g0-.1,0),(g0+.1,-3),(g-.12,-3),(g+.03,0),(9,0)])
    cue('ring_damped',x,14,'end',-15.2,d+.6,[('catch_strike',a,'one clean hit, hammer caught'),('damper',b,'felt damper lands, note cut')])
    # payoff: starts on the first eighth note of the music at least 0.05 s after line 17
    t0=GRID0+GRID*np.ceil((beats[16]['end']+.05-GRID0)/GRID-1e-6); fr=[round((t0+GRID*i)*FPS) for i in range(7)]
    M=[50,54,59,62,66,71,74]; N='D3 F#3 B3 D4 F#4 B4 D5'.split(); V=[1,1,1,0,0,0,-1]; y=np.zeros(4*SR)
    for f,m,nm,g in zip(fr,M,N,V):
        string(hz(m),False); r=P(3.,.075); q=B.strikes(r); x=cut(S.notes(r)[0],q[0]['t']); x=x/S.rms(x[:SR//4])*db(g); print(nm,round(hz(m),1),'Hz, hammer',round(q[0]['v'],2),'m/s, blows',len(q))
        x[-4800:]*=np.linspace(1,0,4800); i=int((f-fr[0])/FPS*SR); x=x[:len(y)-i]; y[i:i+len(x)]+=x
    cue('payoff',y,17,'end',-7,beats[17]['start']+.25-fr[0]/FPS,[(f'payoff_{i+1}',f,f'note {nm}') for i,(f,nm) in enumerate(zip(fr,N))])
    st['cues']=cues; json.dump(st,open(f'{H}/story.json','w'),indent=1,ensure_ascii=False)
    json.dump({i:dict(frame=f,time=round(f/FPS,3)) for i,f,_ in hits},open(f'{H}/cue_times.json','w'),indent=1)
    with open(f'{H}/cue_times.md','w') as g:
        g.write('# Strike times (video time; frame = time x 30, frame 0 is the first)\n\nPut the visible contact on the frame given. Written by make_cues.py together with cue_times.json (same numbers, for the graphics).\n\n| Id | What must be seen | Time (s) | Frame |\n|---|---|---|---|\n')
        for i,f,w in hits: g.write(f'| {i} | {w} | {f/FPS:.3f} | {f} |\n')
BOOST2=-1.6                                   # dB on the unwanted hit relative to the model's level (it sits under the word "twice")
if __name__=='__main__': main()
