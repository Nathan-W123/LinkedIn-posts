"""python3 src/build.py  ->  simulate every scenario, write out/motion.json, sounds, checks, previews."""
import json, os, sys, numpy as np
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import geometry as G, action as A
OUT=os.path.join(os.path.dirname(os.path.abspath(__file__)),'out')
P0=.040                     # finger starts to move
def press(t,T=.064,d=13.): return [(t,0),(t+T,d,'hit')]
def scen():
    S={}
    mf=.064
    S['stuck']=dict(cmd=press(P0,mf)+[(.60,10.6)],T=.60,force=8.,letoff=False)
    S['letoff']=dict(cmd=press(P0,mf)+[(.75,10.6)],T=.75,check=False)
    S['caught']=dict(cmd=press(P0,mf)+[(.55,10.6)],T=.55)
    S['letoff_nolever']=dict(cmd=press(P0,mf)+[(.55,10.6)],T=.55,check=False,lever=False)
    S['caught_nolever']=dict(cmd=press(P0,mf)+[(.55,10.6)],T=.55,lever=False)
    part=[(.30,10.6),(.36,REL),(.42,REL),(.42+mf*.8,10.6,'hit'),(.80,10.6)]
    S['no_repeat']=dict(cmd=press(P0,mf)+part,T=.80,lever=False)
    S['no_repeat_nocheck']=dict(cmd=press(P0,mf)+part,T=.80,lever=False,check=False)
    # let up sooner than in no_repeat: held down, the uncaught hammer would hit again by itself at 231 ms
    early=[(.14,10.6),(.19,REL),(.29,REL),(.29+mf*.8,10.6,'hit'),(.62,10.6)]
    S['repeat_nocheck']=dict(cmd=press(P0,mf)+early,T=.62,check=False)
    S['no_repeat_nocheck_early']=dict(cmd=press(P0,mf)+early,T=.62,lever=False,check=False)
    fast=[]; t=.80                               # then a quick run of repeats, never letting the key right up
    for k in range(4): fast+=[(t+.050,REL),(t+.062,REL),(t+.105,10.6,'hit'),(t+.125,10.6)]; t+=.125
    fast+=[(t+.10,10.6)]
    S['repeat']=dict(cmd=press(P0,mf)+part+fast,T=t+.10)
    S['full']=dict(cmd=press(P0,mf)+[(.55,10.6),(.68,-.3),(.95,-.3)],T=.95)
    return S
REL=5.6                     # partial release: key held 5.6 mm down (about 45 % of the way back up)
def runs(names=None): return {n:A.simulate(k['cmd'],k['T'],**{a:b for a,b in k.items() if a not in('cmd','T')}) for n,k in scen().items() if not names or n in names}
def on_edges(f,dt,thr=1e-9,gap=0.004):
    """start/end times of contact episodes; episodes closer than gap are merged"""
    i=np.where(f>thr)[0]
    if not len(i): return []
    c=np.where(np.diff(i)>gap/dt)[0]; a=np.r_[i[0],i[c+1]]; b=np.r_[i[c],i[-1]]
    return [(x*dt,y*dt) for x,y in zip(a,b)]
def strikes(r):
    """list of blows: strike time, hammer speed, free flight before it (from contact forces)"""
    C=r['C']; dt=r['dt']; out=[]
    push=C['jack_knuckle']+C['lever_knuckle']+C['tail_check']+C['shank_rest']
    for a,b in on_edges(C['string_felt'],dt,1e-3,.003):
        i=int(round(a/dt)); p=np.where(push[:i]>1e-6)[0]; l=p[-1] if len(p) else 0
        pk=float(C['string_felt'][i:int(b/dt)+1].max())
        out.append(dict(t=a,contact_ms=(b-a+dt)*1e3,v=float(r['vh'][max(i-1,0)]),free_ms=(i-1-l)*dt*1e3,free_from=(l+1)*dt,gap_free=float(r['gap'][min(l+1,i)]),peak_N=pk))
    return out
def events(n,r):
    dt=r['dt']; C=r['C']; ev={}; s=strikes(r); ev['press']=float(r['t'][np.where(r['dip']>.05)[0][0]])
    if len(on_edges(C['jack_letoff'],dt)): ev['button_touch']=on_edges(C['jack_letoff'],dt)[0][0]
    if s and n!='stuck': ev['letoff']=s[0]['free_from']
    if s:
        ev['strike']=s[0]['t']
        for k,x in enumerate(s[1:],2): ev['strike%d'%k]=x['t']
    c=on_edges(C['tail_check'],dt,1e-3,.02)
    if c: ev['check']=c[0][0]
    w=on_edges(C['tail_check'],dt,1e-3,.02)
    rel=np.where((np.r_[0,np.diff(r['finger_depth'])]<-1e-4)&(r['finger_depth']<10.5)&(r['t']>ev.get('strike',0)+.05))[0]
    if len(rel): ev['release']=float(r['t'][rel[0]])
    if 'release' in ev:                                  # jack tip back under the knuckle after the key is let up
        j=np.where((r['t']>ev['release'])&(r['q'][:,2]<.01))[0]
        if len(j): ev['jack_back']=float(r['t'][j[0]])
    if c and 'release' in ev: ev['check_release']=c[0][1]
    kd=np.where(r['dip']>9.8)[0]
    if len(kd): ev['key_bottom']=float(r['t'][kd[0]])
    up=np.where(r['q'][:,5]>.05)[0]
    if len(up): ev['damper_up']=float(r['t'][up[0]])
    if n=='full': ev['damper_down']=float(r['t'][np.where(r['q'][:,5]>.02)[0][-1]])
    return {k:round(float(v),5) for k,v in ev.items()}
def summary(rs):
    for n,r in rs.items():
        print(n,events(n,r))
        for x in strikes(r): print('    blow t=%.4f v=%.2f m/s contact %.2f ms free %.2f ms (from gap %.2f mm) peak %.1f N'%(x['t'],x['v'],x['contact_ms'],x['free_ms'],x['gap_free'],x['peak_N']))
def r5(x,k=5): return [round(float(v),k) for v in x]
def export(rs):
    P={}
    for n,p in G.parts.items():
        P[n]={'outline':[[round(float(a),3),round(float(b),3)] for a,b in p['outline']],'body':p['body'],'pivot':None if p['pivot'] is None else r5(p['pivot'],3),'z':p['z'],'thick':p['thick'],
              'note':p.get('note',''),**({'slot':[r5(q,3) for q in p['slot']]} if 'slot' in p else {})}
    import check
    ct=dict(capstan_top=(G.CAP_X,22),knuckle=G.kc,jack_tip=G.jl(-1,G.Ltip-.1),jack_toe=(G.BTN_X,G.J[1]+8.5),letoff_face=(G.BTN_X,G.BTN_Y),drop_screw_tip=(G.DROP_X,G.DROP_Y),
        strike_point=(413,G.STRING_Y),felt_tip=G.hl(131,G.BORE),check_face=G.cl(0,4),tail=G.hl(138,-18),finger=(G.FINGER_X,0),damper_felt=(G.DX,G.STRING_Y+1),
        balance=G.KP,whippen_pivot=G.W,jack_pivot=G.J,lever_pivot=G.R,hammer_pivot=G.H)
    ct={k:r5(v,3) for k,v in ct.items()}
    sp={'repetition_spring':{'from':['whippen',[330.,63.]],'to':['repetition_lever',r5(G.ll(4,-9),3)]},'jack_spring':{'from':['whippen',[322.,60.]],'to':['jack',r5(G.jl(2.6,14),3)]}}
    S={}
    for n,r in rs.items():
        q=r['q']; k=['key_angle','whippen_angle','jack_angle','rep_angle','hammer_angle']
        ch={a:r5(q[:,i]) for i,a in enumerate(k)}; ch['damper_y']=r5(np.where(abs(q[:,5])<.31,np.maximum(q[:,5]-q[0,5],0),q[:,5]),3); ch['string_amp']=r5(r['amp'],4); ch['string_y']=r5(r['string_y'],3)
        ch['hammer_gap']=r5(r['gap'],3); ch['key_dip']=r5(r['dip'],3); ch['finger_depth']=r5(r['finger_depth'],3)
        S[n]={'dt':r['dt'],'duration':len(q)*r['dt'],'removed':list(check.REMOVED.get(n,())),'events':events(n,r),
              'strikes':[{k:round(v,4) for k,v in x.items()} for x in strikes(r)],
              'free_flight':[[round(x['free_from'],5),round(x['t'],5)] for x in strikes(r)] if n!='stuck' else [],'channels':ch}
    json.dump(dict(units='mm, s, rad',parts=P,contacts=ct,springs=sp,constants=dict(string_y=G.STRING_Y,strike_x=413,dip=G.DIP,blow=round(float(rs['caught']['gap'][0]),2)),z_overlaps=[list(k)+[v] for k,v in check.ZPAIRS.items() if v],scenarios=S),open(os.path.join(OUT,'motion.json'),'w'),separators=(',',':'))
    print('motion.json %.2f MB'%(os.path.getsize(os.path.join(OUT,'motion.json'))/1e6))
if __name__=='__main__':
    os.makedirs(OUT,exist_ok=True); rs=runs(); summary(rs); export(rs)
    import check; ok=check.main(rs)
    import string_note; string_note.main(rs)
    import preview; preview.main(rs)
    sys.exit(0 if ok else 1)
