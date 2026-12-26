"""Multibody model of one grand piano key: rigid parts, unilateral felt/leather contacts, springs,
gravity, and a struck string solved by its modes. SI units inside, mm in geometry.py.
Everything that happens (let-off, free flight, catch, repeat) comes out of the contacts."""
import numpy as np
from numba import njit
import geometry as G

mm=1e-3
# ---------- contacts: circle on body A against a surface (open polyline, solid on its right) on body B
KEY,WHIP,JACK,REP,HAM,DAMP,FIX=range(7)
CN=['capstan_whippen','jack_knuckle','lever_knuckle','jack_letoff','lever_dropscrew','leverbutton_whippen',
    'jack_spoon','tail_check','shank_rest','key_damper','check_top_felt','key_front','key_back','jack_slot']
def outl(n): return G.parts[n]['outline']
jt=G.Ltip-G.JACK_GAP
def closest_run(poly,pred):
    """the part of an outline used as a contact face"""
    return np.array([p for p in poly if pred(p)])
def tophalf():
    o=[]
    for a in np.linspace(np.pi/2,0,7): o.append(G.jl(1.9-0.9+0.9*np.cos(a),jt-0.9+0.9*np.sin(a)))
    front=[G.jl(-4.2+1.0-1.0*np.cos(a),jt-1.0+1.0*np.sin(a)) for a in np.linspace(0,np.pi/2,7)]
    return np.array([G.jl(-4.2,jt-14)]+front+o+[G.jl(1.9,jt-14)])
CON=[ # name, bodyA, centre, radius, bodyB, polyline, k (N/m^1.5), hysteresis (s/m), friction
 (KEY,(G.CAP_X,17.0),5.0,WHIP,[(327,22),(307,22)],8.0e6,2.0,.15),
 (HAM,G.kc,G.KNR,JACK,tophalf(),2.6e6,1.5,.12),
 (HAM,G.kc,G.KNR,REP,[G.ll(-31,0),G.ll(72,0)],2.6e6,2.0,.15),
 (JACK,(G.BTN_X,G.J[1]+4.3),4.2,FIX,[(G.BTN_X+5.5,G.BTN_Y),(G.BTN_X-5.5,G.BTN_Y)],3.0e6,2.0,.10),
 (FIX,(G.DROP_X,G.DROP_Y+2.4),2.4,REP,[G.ll(-31,0),G.ll(72,0)],3.0e6,2.0,.1),
 (REP,(G.bx,G.rb_y+4),4.0,WHIP,[(352,G.rb_y),(370,G.rb_y)],2.0e6,3.0,.1),
 (JACK,G.jl(2.6,20.8),1.5,WHIP,None,2.0e6,3.0,.1),
 (HAM,G.hl(*G.TC),G.TR,KEY,[G.cl(0,-13),G.cl(0,6.4)],1.6e6,2.5,.55),
 (HAM,None,0.0,FIX,None,1.0e6,4.0,.3),
 (KEY,(441.,-11.5),3.5,DAMP,[(459,G.FOOT),(437,G.FOOT)],0.8e6,3.0,.1),
 (KEY,G.cl(2.4,6.1),2.1,HAM,[G.hl(131+x,y) for x,y in ((11.4,25),(9.9,19.5),(8.0,16.6),(5.8,15.0),(4,14.6))],2.0e6,4.0,.1),
]
# spoon face: line on the whippen facing the jack button, set 0.05 mm clear at rest
p=np.array(G.jl(2.6,20.8)); d=G.per; u=np.array([-d[1],d[0]])
CON[6]=(JACK,p,1.5,WHIP,[p+d*1.5-u*6,p+d*1.5+u*6][::1],2.0e6,3.0,.1)
# rest pad: circle fixed to ground against the shank's underside (solid above the face)
CON[8]=(FIX,tuple(G.RESTC),3.5,HAM,[G.hl(124,-2.8),G.hl(35,-2.8)],3.0e6,3.0,.3)

NC=len(CON); MP=20
cA=np.array([c[0] for c in CON]); cB=np.array([c[3] for c in CON])
cen=np.array([c[1] for c in CON],float)*mm; rad=np.array([c[2] for c in CON])*mm
npt=np.array([len(c[4]) for c in CON]); poly=np.zeros((NC,MP,2))
for i,c in enumerate(CON): poly[i,:npt[i]]=np.array(c[4],float)*mm
ck=np.array([c[5] for c in CON]); ch=np.array([c[6] for c in CON]); cmu=np.array([c[7] for c in CON])

# ---------- masses. order key, whippen, jack, lever, hammer ; I about own pivot
def rod_com(b,pts,ms): # point masses (mm,kg) -> m, com rel pivot, I about pivot
    P=(np.array(pts,float)-b)*mm; ms=np.array(ms); m=ms.sum(); return m,(P*ms[:,None]).sum(0)/m,(ms*(P**2).sum(1)).sum()
def ls(a,b,m,n=9): t=(np.arange(n)+.5)/n; return [(a[0]+(b[0]-a[0])*s,a[1]+(b[1]-a[1])*s) for s in t],[m/n]*n
def body(b,*segs):
    P=[];M=[]
    for a,c,m in segs: q,w=ls(a,c,m); P+=q; M+=w
    return rod_com(b,P,M)
B=[body(G.KP,((0,-11),(446,-11),.118),((405,0),(430,65),.007),((150,-11),(170,-11),.022)),   # + key lead
   body(G.W,(G.W,G.J,.016),((307,28),(327,28),.003)),
   body(G.J,(G.J,G.jl(-1,jt),.0045),(G.J,(G.BTN_X,G.J[1]+3),.0025)),
   body(G.R,(G.ll(-30,-3),G.ll(72,-4),.0075)),
   body(G.H,(G.H,G.hl(126,0),.0035),(G.hl(131,-33),G.hl(131,36),.0030),(G.hl(131,14),G.hl(131,46),.0055))]
bm=np.array([b[0] for b in B]); bc=np.array([b[1] for b in B]); bI=np.array([b[2] for b in B])
PIV=np.array([G.KP,G.W,G.J,G.R,G.H])*mm
MD=.035; # damper head+wire+underlever, effective mass, kg

# ---------- string: C4 trichord lumped into one stiff string, first modes
F1=261.63; LSTR=.620; X0=.078; MU=3*.00642; TEN=4*LSTR**2*F1**2*MU; BINH=2.9e-4; NM=32
n=np.arange(1,NM+1); FN=F1*n*np.sqrt(1+BINH*n**2); WN=2*np.pi*FN
MN=MU*LSTR/2; PHI=np.sin(n*np.pi*X0/LSTR); PHID=np.sin(n*np.pi*(X0+.042)/LSTR)
RN=2*(.45+.35*(n/4.)+ .004*n**2)      # 1/s: loses about 60 dB in several seconds
CB=TEN*n*np.pi/LSTR*(-1.)**n               # N per m of mode amplitude, at the bridge
# sound pressure at 1 m from a thin cylinder shaken sideways: power/length = pi^2 rho w^3 a^4 U^2/(4 c^2)
RHO,CAIR,ASTR=1.2,343.,.5e-3
CR=np.sqrt(9*np.pi**2*RHO*WN**3*ASTR**4/(4*CAIR**2)*(LSTR/2)*RHO*CAIR/(4*np.pi))   # Pa per (m/s); 3 strings in phase
KF=6.0e9; PF=2.5; HF=.30               # hammer felt, N/m^p, hysteresis s/m
G0=9.81

SHAPE=2.4                               # how the finger speeds up on a blow
PAD=1.3e4                              # finger pad + arm, N/m
DSTOP=7.6e-3                            # damper stop rail height above rest

@njit(cache=True)
def run(T,dt,every,fy,fk,on,Kk,Ks,q0,lev,cA,cB,cen,rad,npt,poly,ck,ch,cmu,bm,bc,bI,PIV,MD,WN,MN,PHI,PHID,RN,KF,PF,HF,G0,par,CB,CR):
    NC=len(cA); N=int(round(T/dt)); no=N//every
    Q=np.zeros((no,6)); CF=np.zeros((no,NC+4)); SA=np.zeros(no); VH=np.zeros((no,3)); FH=np.zeros((N,3))
    q=q0.copy(); v=np.zeros(6)          # absolute angles
    s=np.zeros(NC); a=np.zeros(len(WN)); av=np.zeros(len(WN)); fpk=0.0
    lev=lev
    tj,tr0,kr,by,dip,strY,xtip,ytip=par
    o=np.zeros((7,2)); Fo=np.zeros(NC+4); cs=np.zeros((7,2)); fmax=np.zeros(NC+4)
    for it in range(N):
        t=it*dt
        for b in range(5): cs[b,0]=np.cos(q[b]); cs[b,1]=np.sin(q[b])
        cs[5,0]=1;cs[6,0]=1
        o[0]=PIV[0];o[1]=PIV[1];o[4]=PIV[4]
        for b in (2,3):
            x=PIV[b,0]-PIV[1,0]; y=PIV[b,1]-PIV[1,1]
            o[b,0]=PIV[1,0]+cs[1,0]*x-cs[1,1]*y; o[b,1]=PIV[1,1]+cs[1,1]*x+cs[1,0]*y
        gq=np.zeros(6)
        # gravity
        cx=np.zeros((5,2))
        for b in range(5):
            cx[b,0]=cs[b,0]*bc[b,0]-cs[b,1]*bc[b,1]; cx[b,1]=cs[b,1]*bc[b,0]+cs[b,0]*bc[b,1]
            if b==3 and lev==0: continue
            gq[b]-=bm[b]*G0*cx[b,0]
            if b==2 or b==3: gq[1]-=bm[b]*G0*(o[b,0]-o[1,0])
        gq[5]-=MD*G0
        for i in range(NC):
            Fo[i]=0
            if on[i]==0: s[i]=0; continue
            A=cA[i];Bb=cB[i]
            # circle centre in world
            if A<5:
                x=cen[i,0]-PIV[A,0]; y=cen[i,1]-PIV[A,1]
                px=o[A,0]+cs[A,0]*x-cs[A,1]*y; py=o[A,1]+cs[A,1]*x+cs[A,0]*y
            else: px=cen[i,0]; py=cen[i,1]
            # into B's rest frame
            if Bb<5:
                x=px-o[Bb,0]; y=py-o[Bb,1]
                lx=PIV[Bb,0]+cs[Bb,0]*x+cs[Bb,1]*y; ly=PIV[Bb,1]-cs[Bb,1]*x+cs[Bb,0]*y
            elif Bb==5: lx=px; ly=py-q[5]
            else: lx=px; ly=py
            best=1e9; nx=0.;ny=1.
            sd=1e9
            for k in range(npt[i]-1):
                ax=poly[i,k,0];ay=poly[i,k,1];ex=poly[i,k+1,0]-ax;ey=poly[i,k+1,1]-ay
                L2=ex*ex+ey*ey; u=((lx-ax)*ex+(ly-ay)*ey)/L2
                u=min(1.,max(0.,u)); dx=lx-ax-u*ex; dy=ly-ay-u*ey; d2=dx*dx+dy*dy
                if d2<best-1e-16:
                    best=d2; L=np.sqrt(L2); sg=-ey*dx+ex*dy   # left of the path = outside
                    d=np.sqrt(d2)
                    if u<=0. or u>=1.:
                        if d>1e-9: nx=dx/d; ny=dy/d; sd=d if sg>=0 else -d
                        if sg<0: nx=-ey/L; ny=ex/L
                    else:
                        nx=-ey/L; ny=ex/L; sd=nx*dx+ny*dy
            pen=rad[i]-sd
            if pen<=0 or pen>3e-3: s[i]=0; continue
            if Bb<5: wnx=cs[Bb,0]*nx-cs[Bb,1]*ny; wny=cs[Bb,1]*nx+cs[Bb,0]*ny
            else: wnx=nx;wny=ny
            hx=px-wnx*(rad[i]-.5*pen); hy=py-wny*(rad[i]-.5*pen)
            # velocities at the contact point
            vA=np.zeros(2); vB=np.zeros(2)
            for (b,vv) in ((A,vA),(Bb,vB)):
                if b<5:
                    vv[0]=-v[b]*(hy-o[b,1]); vv[1]=v[b]*(hx-o[b,0])
                    if b==2 or b==3:
                        vv[0]-=v[1]*(o[b,1]-o[1,1]); vv[1]+=v[1]*(o[b,0]-o[1,0])
                elif b==5: vv[1]=v[5]
            rx=vA[0]-vB[0]; ry=vA[1]-vB[1]
            vn=-(rx*wnx+ry*wny); vt=-rx*wny+ry*wnx
            fn=ck[i]*pen**1.5*max(0.,1+ch[i]*vn)+ (4.0*vn if vn>-fpk-1e9 and pen>2e-5 else 0.)
            if fn<0: fn=0.
            kt=6e4; s[i]+=vt*dt; ft=-(kt*s[i]+3.0*vt); lim=cmu[i]*fn
            if ft>lim: ft=lim; s[i]=-lim/kt
            if ft<-lim: ft=-lim; s[i]=lim/kt
            fx=fn*wnx-ft*wny; fy_=fn*wny+ft*wnx
            Fo[i]=fn
            for (b,sg) in ((A,1.),(Bb,-1.)):
                if b<5:
                    gq[b]+=sg*((hx-o[b,0])*fy_-(hy-o[b,1])*fx)
                    if b==2 or b==3: gq[1]+=sg*((o[b,0]-o[1,0])*fy_-(o[b,1]-o[1,1])*fx)
                elif b==5: gq[5]+=sg*fy_
        # key on front and back rails (felt)
        for (j,X,Y0,h) in ((NC,.012,-.022,dip),(NC+1,.429,-.022,0.)):
            x=X-PIV[0,0]; y=Y0-PIV[0,1]
            yy=PIV[0,1]+cs[0,1]*x+cs[0,0]*y; vy=v[0]*x; pen=Y0-h-yy; f=0.
            if pen>0: f=max(0.,2e7*pen**1.5*(1-6*vy)-8*vy); gq[0]+=f*x
            Fo[j]=f
        # finger: soft pad following the commanded path, can only push down
        x=.012-PIV[0,0]; yk=cs[0,1]*x; f=0.
        cmd=fy[it]; pen=yk-cmd; vy=v[0]*x
        if fk[it]>0 and pen>0: f=max(0.,min(fk[it],PAD*pen)+ (8.*(vy-(fy[min(it+1,N-1)]-fy[it])/dt)))
        gq[0]-=f*x; Fo[NC+2]=f
        # springs: jack return (about constant torque) and repetition spring, both seated on the whippen
        tq=-tj-.004*(q[2]-q[1]); gq[2]+=tq; gq[1]-=tq
        rj=q[2]-q[1]
        if rj>.19: tq=-6.*(rj-.19)-.0015*max(0.,v[2]-v[1]); gq[2]+=tq; gq[1]-=tq
        if lev==1:
            tq=-(tr0-kr*(q[3]-q[1])*-1.0) ; gq[3]+=tq; gq[1]-=tq
        # bushing friction
        gq[0]-=2e-3*v[0]; gq[1]-=2e-5*v[1]+3e-4*np.tanh(v[1]/.05)
        w=v[2]-v[1]; tq=-6e-6*w-1e-4*np.tanh(w/.1); gq[2]+=tq; gq[1]-=tq
        w=v[3]-v[1]; tq=-4e-5*w-4e-4*np.tanh(w/.1); gq[3]+=tq; gq[1]-=tq
        gq[4]-=4e-6*v[4]+3e-4*np.tanh(v[4]/.05)
        gq[5]-=1.2*v[5]+.05*np.tanh(v[5]/.02)        # guide-rail bushing
        pen=q[5]-DSTOP                                 # felted damper stop rail
        if pen>0: gq[5]-=max(0.,2e6*pen**1.5*(1+8*v[5])+25*v[5])
        # damper on string
        pend=-q[5]; fd=0.; da=0.
        if pend>0: fd=max(0.,3e5*pend**1.5*(1-8*v[5])-4*v[5]); gq[5]+=fd; da=1.
        # hammer felt on string
        ys=0.;vs=0.
        for m in range(len(WN)): ys+=a[m]*PHI[m]; vs+=av[m]*PHI[m]
        x=xtip;y=ytip        # centre of a 12 mm radius felt tip
        tx=cs[4,0]*x-cs[4,1]*y; ty=cs[4,1]*x+cs[4,0]*y
        pen=(o[4,1]+ty+.012)-(strY+ys); f=0.
        vty=v[4]*tx
        if pen>0: f=max(0.,KF*pen**PF*(1+HF*(vty-vs))+ 1.5*(vty-vs)*min(1.,pen/2e-4)); gq[4]-=f*tx
        Fo[NC+3]=f; FH[it,0]=f
        fdv=0.
        if da>0:
            for m in range(len(WN)): fdv+=av[m]*PHID[m]
        for m in range(len(WN)):
            ac=(f*PHI[m]-(9.*fdv*PHID[m] if da>0 else 0.))/MN-WN[m]**2*a[m]-RN[m]*av[m]
            av[m]+=dt*ac; a[m]+=dt*av[m]
            FH[it,1]+=CB[m]*a[m]; FH[it,2]+=CR[m]*av[m]     # force on the bridge; sound of the bare string
        # accelerations: whippen carries jack and lever
        Jx=o[2,0]-o[1,0];Jy=o[2,1]-o[1,1];Rx=o[3,0]-o[1,0];Ry=o[3,1]-o[1,1]
        mr=bm[3]*lev
        M=np.zeros((3,3)); h=np.zeros(3)
        M[0,0]=bI[1]+bm[2]*(Jx*Jx+Jy*Jy)+mr*(Rx*Rx+Ry*Ry); M[1,1]=bI[2]; M[2,2]=bI[3]
        M[0,1]=M[1,0]=bm[2]*(Jx*cx[2,0]+Jy*cx[2,1]); M[0,2]=M[2,0]=mr*(Rx*cx[3,0]+Ry*cx[3,1])
        cj=bm[2]*(Jx*cx[2,1]-Jy*cx[2,0]); cr=mr*(Rx*cx[3,1]-Ry*cx[3,0])
        h[0]=gq[1]+cj*v[2]**2+cr*v[3]**2; h[1]=gq[2]-cj*v[1]**2; h[2]=(gq[3]-cr*v[1]**2) if lev==1 else 0.
        sol=np.linalg.solve(M,h)
        v[0]+=dt*gq[0]/bI[0]; v[1]+=dt*sol[0]; v[2]+=dt*sol[1]; v[4]+=dt*gq[4]/bI[4]; v[5]+=dt*gq[5]/MD
        if lev==1: v[3]+=dt*sol[2]
        else: v[3]=v[1]
        for b in range(6): q[b]+=dt*v[b]
        for j in range(NC+4):
            if Fo[j]>fmax[j]: fmax[j]=Fo[j]
        if it%every==0:
            i=it//every; Q[i]=q; CF[i]=fmax; fmax[:]=0; VH[i,0]=v[4]; VH[i,1]=v[0]; VH[i,2]=ys
            e=0.
            for m in range(len(WN)): e+=a[m]**2+(av[m]/WN[m])**2
            SA[i]=np.sqrt(e)
    return Q,CF,SA,VH,FH,q

TJ=.0042     # N m, jack spring (Hirschkorn 2004)
TR0=.031; KR=.05
DT=1e-5; EVERY=25   # output every 0.25 ms
xtip,ytip=(G.hl(G.SHANK+1,G.BORE-12)-G.H)*mm
def simulate(cmd,T,force=20.,letoff=True,check=True,lever=True,q0=None):
    """cmd: finger path, (t, depth mm[, 'hit']) knots joined by half-cosines; 'hit' arrives at full
    speed (quarter-cosine), so the finger is still accelerating the key when the jack lets go"""
    N=int(round(T/DT)); t=np.arange(N)*DT; fy=np.zeros(N); fk=np.full(N,force)
    ts=[c[0] for c in cmd]; ds=[c[1] for c in cmd]
    k=np.clip(np.searchsorted(ts,t,side='right')-1,0,len(ts)-2); a=np.array(ts)[k]; b=np.array(ts)[k+1]
    u=np.clip((t-a)/(b-a),0,1); d0=np.array(ds)[k]; d1=np.array(ds)[k+1]
    hit=np.array([len(c)>2 for c in cmd])[k+1]
    fy=-(d0+(d1-d0)*np.where(hit,u**SHAPE,.5-.5*np.cos(np.pi*u)))*mm
    on=np.ones(NC,np.int64)
    if not letoff: on[3]=0
    if not check: on[7]=0
    if not lever: on[2]=on[4]=on[5]=0
    # start 'th' of the hammer/jack from a settled rest: run 0.4 s untouched first
    par=np.array([TJ,TR0,KR,0,G.DIP*mm,G.STRING_Y*mm,xtip,ytip])
    args=(lever*1,cA,cB,cen,rad,npt,poly,ck,ch,cmu,bm,bc,bI,PIV,MD,WN,MN,PHI,PHID,RN,KF,PF,HF,G0,par,CB,CR)
    if q0 is None:
        z=np.zeros(6)
        Ns=int(.5/DT); q0=_run(.5,np.zeros(Ns),np.zeros(Ns),on,np.zeros(6),args)[5]
    r=_run(T,fy,fk,on,q0,args)
    p=pack(r,T); p['finger_depth']=-fy[::EVERY]/mm; return p
def _run(T,fy,fk,on,q0,args): return run(T,DT,EVERY,fy,fk,on,0.,0.,q0.copy(),*args)
def pack(r,T):
    Q,CF,SA,VH,FH,_=r; C=dict(zip(CN[:NC],CF[:,:NC].T)); C.update(key_front=CF[:,NC],key_back=CF[:,NC+1],finger=CF[:,NC+2],string_felt=CF[:,NC+3])
    q=Q.copy(); q[:,2]-=Q[:,1]; q[:,3]-=Q[:,1]; q[:,5]/=mm    # relative angles for jack and lever; damper mm
    q[:,0]+=0; n=len(q); tip=np.array([G.rot(np.array([G.hl(G.SHANK+1,G.BORE-12)]),a,G.H)[0,1]+12 for a in q[:,4]])
    return dict(dt=DT*EVERY,t=np.arange(n)*DT*EVERY,q=q,C=C,amp=SA/mm,gap=G.STRING_Y-tip,vh=VH[:,0]*.131,vk=VH[:,1]*.203,
        string_y=VH[:,2]/mm,dip=-(np.sin(q[:,0])*(G.FINGER_X-G.KP[0])),FH=FH)
