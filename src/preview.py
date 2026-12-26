"""Contact sheets of every scenario at its key moments -> out/preview_<scenario>.png"""
import os, numpy as np, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
import geometry as G, build as B, check
OUT=B.OUT
COL=dict(key='#d9c7a3',hammer_felt='#cfd3d8',damper_felt='#cfd3d8',string='#222222',hammer_shank='#c99d5e',hammer_head='#a9743c',hammer_knuckle='#7a4a2c',jack='#d9583b',jack_stop='#d9583b',
  repetition_lever='#3f8fbf',repetition_button='#3f8fbf',whippen='#8fb573',capstan='#c9a227',back_check='#8d6cab',back_check_leather='#5b3a7a',back_check_wire='#777777',letoff_button='#e0a13c',damper_head='#444444',damper_wire='#777777',damper_foot='#777777')
ORD=['key','capstan','back_check_wire','back_check','back_check_leather','whippen','jack','jack_stop','repetition_button','repetition_lever','hammer_head','hammer_felt','hammer_knuckle','hammer_shank']
def pt(b,p,q):
    p=np.atleast_2d(p)
    if b in('jack','repetition_lever'): p=G.rot(p,q[2 if b=='jack' else 3],G.J if b=='jack' else G.R)
    return G.rot(p,q[1],G.W)[0]
def draw(a,q,rm=(),box=(200,480,-55,182),sy=0,amp=0):
    for n in [n for n in G.parts if n not in ORD]+ORD:
        if n in rm: continue
        a.fill(*G.pose(n,q).T,fc=COL.get(n,'#b9b4aa'),ec='#222',lw=.6)
    s=pt('whippen',[330,63],q)
    if 'repetition_lever' not in rm: a.plot(*np.array([s,pt('repetition_lever',G.ll(4,-9),q)]).T,c='k',lw=1)
    a.set_aspect('equal'); a.set_xlim(box[0],box[1]); a.set_ylim(box[2],box[3]); a.axis('off')
def sheet(n,r,ts,box=(200,480,-55,182),name=None,cols=3):
    rows=-(-len(ts)//cols); f,ax=plt.subplots(rows,cols,figsize=(5.6*cols,4.7*rows)); ax=np.ravel(ax)
    for a in ax: a.axis('off')
    for a,(l,t) in zip(ax,ts):
        i=min(int(round(t/r['dt'])),len(r['q'])-1); draw(a,r['q'][i],check.REMOVED.get(n,()),box); a.set_title('%s  %.1f ms  key %.1f mm  gap %.1f mm'%(l,t*1e3,r['dip'][i],r['gap'][i]),fontsize=11)
    f.suptitle(n,fontsize=14); plt.tight_layout(); f.savefig(os.path.join(OUT,'preview_%s.png'%(name or n)),dpi=62); plt.close(f)
def main(rs):
    e={n:B.events(n,r) for n,r in rs.items()}
    sheet('stuck',rs['stuck'],[('rest',0),('strike',e['stuck']['strike']),('pinned',.45)])
    x=e['letoff']; sheet('letoff',rs['letoff'],[('rest',0),('let-off',x['letoff']),('strike',x['strike']),('fallen',x['strike']+.045),('rising again',x['strike2']-.03),('second strike',x['strike2'])])
    x=e['caught']; sheet('caught',rs['caught'],[('rest',0),('button touch',x['button_touch']),('let-off',x['letoff']),('strike',x['strike']),('check',x['check']),('held',.4)])
    sheet('caught',rs['caught'],[('button touch',x['button_touch']),('let-off',x['letoff']),('held',.4)],(238,345,20,130),'caught_zoom')
    for n in('no_repeat','repeat'): sheet(n,rs[n],[('held',.3),('part release',.40),('second press',.445),('second press',.4635),('after',.55),('end',.78)])
    x=e['repeat_nocheck']; sheet('repeat_nocheck',rs['repeat_nocheck'],[('first blow',x['strike']),('falling',.135),('jack back',x['jack_back']),('second press',.31),('second blow',x['strike2']),('after',.42)])
    sheet('no_repeat_nocheck',rs['no_repeat_nocheck'],[('first blow',.094),('held',.30),('part release',.40),('second press',.445),('key down',.4635),('end',.78)])
    x=e['full']; sheet('full',rs['full'],[('strike',x['strike']),('held',.4),('releasing',.61),('damper lands',x['damper_down']),('falling back',.66),('rest',.94)])
if __name__=='__main__': main(B.runs())
