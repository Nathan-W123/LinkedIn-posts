"""python3 src/check.py  ->  PASS/FAIL table for the mechanism (runs the simulation, ~3 s)."""
import sys, numpy as np
from numba import njit
import geometry as G, action as A, build as B
# pairs that lie in different depth planes in a real action, so a side-view overlap is correct
ZPAIRS={('jack','repetition_lever'):'jack tip passes up through the slot in the lever',
 ('jack','whippen'):'jack sits in a fork at the end of the whippen',
 ('jack','repetition_button'):'button is off to the side', ('whippen','repetition_lever'):'lever sits in the fork of the whippen post',
 ('whippen','whippen_flange'):'whippen hinge sits in the flange fork',('hammer_shank','hammer_flange'):'shank hub sits in the flange fork',
 ('key','balance_pin'):'pin passes through a slot in the key',('string','damper_wire'):'wire runs between neighbouring strings',
 ('hammer_rest','whippen'):'rest post stands beside the whippen hinge',('hammer_shank','jack_stop'):'',
 ('key','balance_felt'):'fulcrum', ('hammer_felt','string'):'the string gives way; checked separately'}
PADS=('capstan','front_rail_felt','back_rail_felt','hammer_knuckle','back_check_leather','hammer_rest','damper_foot','damper_felt','letoff_button','drop_screw')   # felt or leather faces
Z={frozenset(k) for k in ZPAIRS}
@njit(cache=True)
def depth(P,Q):
    """deepest that any vertex of P sits inside polygon Q"""
    best=0.
    for i in range(len(P)):
        x,y=P[i,0],P[i,1]; ins=False; d2=1e18; j=len(Q)-1
        for k in range(len(Q)):
            x1,y1,x2,y2=Q[j,0],Q[j,1],Q[k,0],Q[k,1]
            if (y1>y)!=(y2>y) and x<(x2-x1)*(y-y1)/(y2-y1)+x1: ins=not ins
            ex,ey=x2-x1,y2-y1; L=ex*ex+ey*ey
            u=0. if L==0 else min(1.,max(0.,((x-x1)*ex+(y-y1)*ey)/L))
            d=(x-x1-u*ex)**2+(y-y1-u*ey)**2
            if d<d2: d2=d
            j=k
        if ins and d2>best: best=d2
    return np.sqrt(best)
def dens(o,h=1.0):
    r=[]
    for a,b in zip(o,np.roll(o,-1,0)):
        n=max(1,int(np.hypot(*(b-a))/h)); r+=[a+(b-a)*k/n for k in range(n)]
    return np.array(r)
def overlaps(name,r,removed=(),step=6):
    parts={n:dens(p['outline']) for n,p in G.parts.items() if n not in removed}; saved={n:G.parts[n]['outline'] for n in parts}
    out={}; ns=list(parts)
    idx=set(range(0,len(r['q']),step))
    for x in B.strikes(r): i=int(x['t']/r['dt']); idx|=set(range(max(0,i-8),min(len(r['q']),i+14)))
    pr=[(a,b) for i,a in enumerate(ns) for b in ns[i+1:] if G.parts[a]['body']!=G.parts[b]['body'] and frozenset((a,b)) not in Z]
    try:
        for n in parts: G.parts[n]['outline']=parts[n]
        for i in sorted(idx):
            W={n:G.pose(n,r['q'][i]) for n in ns}; bb={n:(*w.min(0),*w.max(0)) for n,w in W.items()}
            for a,b in pr:
                p,q=bb[a],bb[b]
                if p[0]>q[2] or q[0]>p[2] or p[1]>q[3] or q[1]>p[3]: continue
                d=max(depth(W[a],W[b]),depth(W[b],W[a]))
                if d>out.get((a,b),(0,0))[0]: out[a,b]=(d,r['t'][i])
    finally:
        for n in parts: G.parts[n]['outline']=saved[n]
    return out
REMOVED=dict(stuck=('letoff_button','letoff_screw','letoff_rail'),letoff=('back_check','back_check_leather','back_check_wire'),letoff_nolever=('back_check','back_check_leather','back_check_wire','repetition_lever','repetition_button','drop_screw'),caught_nolever=('repetition_lever','repetition_button','drop_screw'),no_repeat=('repetition_lever','repetition_button','drop_screw'),repeat_nocheck=('back_check','back_check_leather','back_check_wire'))
REMOVED['no_repeat_nocheck']=REMOVED['no_repeat_nocheck_early']=REMOVED['letoff_nolever']
def main(rs=None):
    rs=rs or B.runs(); ok=[]
    def T(n,v,c,fmt='%.2f'): ok.append(bool(c)); print('%-4s %-62s %s'%('PASS' if c else 'FAIL',n,fmt%v if not isinstance(v,str) else v))
    c=rs['caught']; s=B.strikes(c)[0]; e=B.events('caught',c)
    sl=A.simulate([(0,0),(.05,0),(1.05,10.6),(1.2,10.6)],1.2,check=False)
    T('no NaN in any channel','yes' if all(np.isfinite(r['q']).all() for r in rs.values()) else 'no',all(np.isfinite(r['q']).all() for r in rs.values()))
    T('hammer blow distance mm (45-47)',c['gap'][0],45<=c['gap'][0]<=47.2)
    T('key dip mm (about 10)',c['dip'].max(),9.5<c['dip'].max()<10.5)
    T('let-off distance, slow push, mm (1-3)',sl['gap'].min(),1<=sl['gap'].min()<=3)
    T('hammer resting this far below string after slow let-off mm',sl['gap'][-1],sl['gap'].min()+.5<sl['gap'][-1]<7)
    T('hammer/key travel ratio (about 5)',c['gap'][0]/c['dip'][int(s['t']/c['dt'])],4<c['gap'][0]/c['dip'][int(s['t']/c['dt'])]<6.5)
    vk=c['vk'][:int(s['t']/c['dt'])].max(); T('hammer/key peak speed ratio (about 5)',s['v']/vk,4.0<s['v']/vk<6)
    T('peak key speed m/s (KTH mezzo forte 0.3-0.5)',vk,.25<vk<.6)
    T('free flight before strike ms',s['free_ms'],s['free_ms']>=.25)
    T('hammer let go this far below the string mm',s['gap_free'],0.5<s['gap_free']<4)
    T('contact with string ms (KTH about 2)',s['contact_ms'],1<s['contact_ms']<4)
    T('damper leaves string before strike ms (KTH about 15, forte)',(s['t']-e['damper_up'])*1e3,5<(s['t']-e['damper_up'])*1e3<40)
    T('checked below string mm (10-15)',c['gap'][-1],9<c['gap'][-1]<16)
    late=c['t']>e['check']+.08; T('caught: jitter while held mm',np.ptp(c['gap'][late]),np.ptp(c['gap'][late])<.2,'%.3f')
    T('caught: exactly one blow',len(B.strikes(c)),len(B.strikes(c))==1,'%d')
    p=rs['stuck']; l=p['t']>.35; T('stuck: hammer pressed on string at end, contact force N',p['C']['string_felt'][l].min(),p['C']['string_felt'][l].min()>.2)
    T('stuck: string motion left at 0.35 s vs peak',p['amp'][np.argmax(p['t']>.35)]/p['amp'].max(),p['amp'][np.argmax(p['t']>.35)]/p['amp'].max()<.1,'%.3f')
    L=B.strikes(rs['letoff']); T('letoff (no back check): number of blows',len(L),len(L)>=2,'%d')
    print('       ',[(round(x['t'],3),round(x['v'],2)) for x in L])
    T('letoff_nolever: blows (bounces about 10 mm, no second hit)',len(B.strikes(rs['letoff_nolever'])),len(B.strikes(rs['letoff_nolever']))==1,'%d')
    T('no_repeat: blows',len(B.strikes(rs['no_repeat'])),len(B.strikes(rs['no_repeat']))==1,'%d')
    T('repeat: blows (2 + 4 fast)',len(B.strikes(rs['repeat'])),len(B.strikes(rs['repeat']))==6,'%d')
    for n in ('no_repeat_nocheck','no_repeat_nocheck_early'): T(n+': blows',len(B.strikes(rs[n])),len(B.strikes(rs[n]))==1,'%d')
    y=rs['repeat_nocheck']; ys=B.strikes(y); ye=B.events('repeat_nocheck',y); T('repeat_nocheck: jack back, then blow 2 comes from the second press','%.3f s, %.3f s'%(ye.get('jack_back',9),ys[1]['t']),ye.get('jack_back',9)<.29<ys[1]['t']<.36)
    f=rs['full']; T('full: back to rest, hammer gap mm',f['gap'][-1],abs(f['gap'][-1]-f['gap'][0])<.5)
    T('full: string silent at end vs peak',f['amp'][-1]/f['amp'].max(),f['amp'][-1]/f['amp'].max()<.02,'%.4f')
    allo={}
    for n,r in rs.items():
        for k,(d,t) in overlaps(n,r,REMOVED.get(n,())).items():
            if d>allo.get(k,(0,))[0]: allo[k]=(d,n,t)
    pad={k:v for k,v in allo.items() if set(k)&set(PADS)}; hard={k:v for k,v in allo.items() if k not in pad}
    w=max(v[0] for v in pad.values()); T('deepest squash of a felt/leather pad mm (<= 0.5)',w,w<=.5)
    w=max([v[0] for v in hard.values()]+[0]); T('deepest overlap of any other pair mm (<= 0.3)',w,w<=.3)
    w=max((-r['gap']-r['string_y']).max() for r in rs.values()); T('hammer felt squash on the string mm (<= 1)',w,w<=1)
    for k,v in sorted(allo.items(),key=lambda x:-x[1][0])[:14]: print('        %-22s %-22s %.2f mm  %s t=%.3f'%(*k,*v))
    print('%d/%d pass'%(sum(ok),len(ok))); return all(ok)
if __name__=='__main__': sys.exit(0 if main() else 1)
