"""Rest-pose outlines (mm, world coordinates) of one grand piano key and its action.
x: player -> back, y: up. Key top at rest is y=0. Layout follows Askenfelt & Jansson fig. 1-2
(mirrored: they draw the player on the right) and US6509517 fig. 1. See sources.md."""
import numpy as np

def rnd(pts, r=1.0, n=4):
    """Polygon with rounded corners. pts: (x,y) or (x,y,r)."""
    P=[(p[0],p[1],(p[2] if len(p)>2 else r)) for p in pts]; out=[]; N=len(P)
    for i in range(N):
        a=np.array(P[i-1][:2],float); b=np.array(P[i][:2],float); c=np.array(P[(i+1)%N][:2],float); rr=P[i][2]
        u=a-b; v=c-b; lu=np.hypot(*u); lv=np.hypot(*v); u/=lu; v/=lv
        if rr<=0: out.append(b); continue
        ang=np.arccos(np.clip(u@v,-1,1)); t=min(rr/np.tan(ang/2),0.48*lu,0.48*lv); rr=t*np.tan(ang/2)
        if ang>3.05: out.append(b); continue
        cen=b+(u+v)/np.hypot(*(u+v))*rr/np.sin(ang/2)
        p0=b+u*t-cen; p1=b+v*t-cen; a0=np.arctan2(p0[1],p0[0]); d=np.arctan2(p1[1],p1[0])-a0
        d=(d+np.pi)%(2*np.pi)-np.pi
        for k in range(n+1): out.append(cen+rr*np.array([np.cos(a0+d*k/n),np.sin(a0+d*k/n)]))
    return np.array(out)
def circ(c,r,n=28):
    a=np.linspace(0,2*np.pi,n,endpoint=False); return np.c_[c[0]+r*np.cos(a),c[1]+r*np.sin(a)]
def rot(p,a,c=(0,0)):
    c=np.asarray(c,float); q=np.atleast_2d(p)-c; C,S=np.cos(a),np.sin(a)
    return np.c_[C*q[:,0]-S*q[:,1],S*q[:,0]+C*q[:,1]]+c

# ---- pivots and regulation numbers
KP=np.array([215.,-21.])      # balance point
CAP_X=316.                    # capstan
W=np.array([373.,42.])        # whippen hinge (back)
J=np.array([277.,43.])        # jack pivot (front end of whippen)
H=np.array([283.,111.])       # hammer flange pivot
SHANK=130.; BORE=48.          # pivot->head axis, shank axis->felt tip
TH0=-0.334                    # hammer rest angle (0 = level shank = touching the string)
STRING_Y=H[1]+BORE
FINGER_X=12.; DIP=10.
KN=np.array([17.,-9.]); KNR=5.0
E1=np.array([np.cos(TH0),np.sin(TH0)]); E2=np.array([-E1[1],E1[0]])  # shank axis, normal at rest
def hl(x,y): return H+x*E1+y*E2     # hammer frame -> rest world
kc=hl(*KN)                          # knuckle centre at rest
ax=(kc-J)/np.hypot(*(kc-J)); per=np.array([ax[1],-ax[0]])   # jack axis; per points to the back
Ltip=np.hypot(*(kc-J))-KNR
JACK_GAP=0.10
def jl(p,a): return J+p*per+a*ax    # jack frame (p back, a up)
LS=E1; LN=E2                        # lever is parallel to the shank at rest
lt=kc-LN*KNR                        # lever top point under the knuckle
def ll(s,n): return lt+s*LS+n*LN    # lever frame: s to the back, n up from the top face
R=ll(34,-5.5)                       # lever pivot
BTN_Y=58.53; BTN_X=248.5             # let-off button underside
DROP_Y=106.5; DROP_X=271.5         # drop screw tip
CHECK=dict(x=421.4,y=64.9,lean=0.33)

# ---- parts (rest pose)
parts={}
def add(name,outline,body,pivot=None,z=0,thick=10,**k):
    parts[name]=dict(outline=np.asarray(outline,float),body=body,pivot=pivot,z=z,thick=thick,**k)

add('key',rnd([(0,0,1.5),(0,-22,1.5),(446,-22,1.5),(446,-8,2),(432,-8,2),(424,0,3)],2),'key',KP,thick=22)
add('capstan',rnd([(CAP_X-3,-1,0),(CAP_X-3,10,.5),(CAP_X-5.5,12,1),(CAP_X-5.5,17.0,3.4),(CAP_X-3.2,21.4,1.5),(CAP_X-1.2,22,.6),(CAP_X+1.2,22,.6),(CAP_X+3.2,21.4,1.5),(CAP_X+5.5,17.0,3.4),(CAP_X+5.5,12,1),(CAP_X+3,10,.5),(CAP_X+3,-1,0)],1),'key',KP,thick=9)
c=CHECK; f=np.array([np.sin(c['lean']),np.cos(c['lean'])]); g=np.array([f[1],-f[0]]); c0=np.array([c['x'],c['y']])
def cl(p,a): return c0+p*g+a*f      # check frame: p=0 is the leather face, a up along it
add('back_check',rnd([(*cl(0,-14),1.5),(*cl(9,-14),2),(*cl(8,4),3),(*cl(3.6,8.4),2.),(*cl(0,6.8),1.6)],2),'key',KP,thick=12)
add('back_check_leather',rnd([(*cl(0,-13),.3),(*cl(2.2,-13),.3),(*cl(2.2,6.1),.3),(*cl(0,6.5),.8)],.3),'key',KP,thick=12.4)
b0=cl(4.5,-13); b1=b0-f*(b0[1]+2)/f[1]
add('back_check_wire',np.array([b1-1.1*g,b1+1.1*g,b0+1.1*g,b0-1.1*g]),'key',KP,thick=2.2)

add('whippen',rnd([(379.5,36,5),(379.5,48,5),(366,48.5,3),(352,47,3),(333.5,47,2),(332,R[1]+5.5,4.5),(R[0]*2-332,R[1]+5.5,4.5),(R[0]*2-333.5,47.5,2),
   (295.2,47.5,1),(296.4,66,1.2),(293.2,66.4,1.2),(291.2,48.5,1),(283,49,3),(271,49.5,5),(271,37,5),(284,36,3),(299,31,4),(307,22,1.5),(327,22,1.5),(334,32,4),(352,36,4)],2),'whippen',W,thick=10)
add('jack',rnd([(*jl(-4.2,Ltip-JACK_GAP),1.0),(*jl(1.9,Ltip-JACK_GAP),0.9),(*jl(1.9,Ltip-12),2),(*jl(3.2,9),4),(J[0]+5.2,J[1]-1,3),(J[0]+2,J[1]-5.5,3),(J[0]-10,J[1]-4.0,3),
   (BTN_X-1,J[1]-.5,3),(BTN_X-4.2,J[1]+4,3.),(BTN_X-1.5,J[1]+8.4,3),(BTN_X+2.2,J[1]+7.6,3),(BTN_X+6,J[1]+3.2,3),(J[0]-7,J[1]+4.0,4),(*jl(-3.6,12),4)],1),'jack',J,z=0,thick=6)
add('jack_stop',rnd([(*jl(1.5,18.3),.3),(*jl(1.5,23.3),.3),(*jl(4.1,23.3),1.6),(*jl(4.1,18.3),1.6)],1),'jack',J,thick=6)
Lb=ll(70,-9)
add('repetition_lever',rnd([(*ll(-31,0),2),(*ll(-31,-4.5),2),(*ll(-12,-8),3),(*ll(8,-9),4),(*ll(28,-11.5),4),(*ll(41,-11.5),4),(*ll(72,-7.5),2),(*ll(72,0),2)],2),'repetition_lever',R,thick=12,
    slot=[ll(-13.5,0).tolist(),ll(6,0).tolist()])
# screw + felt button under the lever's back end, resting on the whippen
bx=ll(66,0)[0]
rb_y=48.1
add('repetition_button',rnd([(bx-4,rb_y,1.2),(bx+4,rb_y,1.2),(bx+4,rb_y+5,1),(bx+1.4,rb_y+5.4,.3),(bx+1.4,ll(66,-6)[1],0),(bx-1.4,ll(66,-6)[1],0),(bx-1.4,rb_y+5.4,.3),(bx-4,rb_y+5,1)],1),'repetition_lever',R,thick=8)

add('hammer_shank',rot(rnd([(H[0]-5.5,H[1]-4.6,4.5),(H[0]+11,H[1]-4.6,1),(H[0]+24,H[1]-4.4,2),(H[0]+31,H[1]-3.0,3),(H[0]+126,H[1]-2.8,0),(H[0]+126,H[1]+2.8,0),(H[0]+31,H[1]+3.0,3),(H[0]+24,H[1]+4.6,2),(H[0]-5.5,H[1]+4.6,4.5)],1),TH0,H),'hammer',H,thick=6)
add('hammer_knuckle',np.r_[[hl(KN[0]+KNR*np.cos(a),KN[1]+KNR*np.sin(a)) for a in np.linspace(np.pi*.90,np.pi*2.10,26)],[hl(KN[0]+3.2,-4.3),hl(KN[0]-3.2,-4.3)]],'hammer',H,thick=9)
# tail: back edge is an arc (radius TR, centre TC) = the surface the back check grips
TR=46.; TC=np.array([92.6,-10.0])
arc=[(TC[0]+TR*np.cos(a),TC[1]+TR*np.sin(a)) for a in np.linspace(np.radians(12),np.radians(-31),12)]
hd=[(133.4,36),(136.8,18),*arc,(126.6,-34.5),(124.4,-28),(124.6,0),(125.2,18),(128.6,36)]
add('hammer_head',np.array([hl(*p) for p in rnd([(x,y,.8) for x,y in hd],.8,3)]),'hammer',H,thick=11)
fl=[(131,BORE)]
for a in np.linspace(62,-8,9): fl.append((131-1+12.2*np.cos(np.radians(a))*1.0+0,30+(BORE-30)*np.sin(np.radians(a))**.9 if a>0 else 30+18*np.sin(np.radians(a))))
right=[(131+dx,y) for dx,y in [(3.2,47.5),(6.2,45.6),(8.8,42),(10.8,37),(11.8,31),(11.4,24.5),(9.9,19.5),(8.0,16.6),(5.8,15.0)]]
left=[(131-dx,y) for dx,y in [(5.8,15.0),(8.0,16.6),(9.9,19.5),(11.4,24.5),(11.8,31),(10.8,37),(8.8,42),(6.2,45.6),(3.2,47.5)]]
add('hammer_felt',np.array([hl(*p) for p in [(131,BORE)]+right+left]),'hammer',H,thick=11.4,note='felt; wraps the head core, so it overlaps hammer_head by design')

# fixed parts
add('hammer_flange',rnd([(H[0]+5.5,H[1]-3,3),(H[0]+5.5,H[1]+9,3),(H[0]-22,H[1]+15,2),(H[0]-46,H[1]+15,2),(H[0]-46,H[1]+5,2),(H[0]-6,H[1]+5,1),(H[0]-6,H[1]-3,3)],2),'fixed',thick=10)
add('hammer_rail',rnd([(H[0]-46,H[1]+4.6),(H[0]-20,H[1]+4.6),(H[0]-20,H[1]-6),(H[0]-46,H[1]-6)],1.5),'fixed',thick=40)
add('drop_screw',rnd([(DROP_X-2.4,H[1]+5,0),(DROP_X-2.4,DROP_Y+.8,1.2),(DROP_X,DROP_Y,1.5),(DROP_X+2.4,DROP_Y+.8,1.2),(DROP_X+2.4,H[1]+5,0)],1),'fixed',thick=5,z=0)
add('letoff_button',rnd([(BTN_X-5.5,BTN_Y,1),(BTN_X+5.5,BTN_Y,1),(BTN_X+5.5,BTN_Y+9,2),(BTN_X-5.5,BTN_Y+9,2)],1),'fixed',thick=9)
add('letoff_rail',rnd([(BTN_X-9,BTN_Y+17),(BTN_X+9,BTN_Y+17),(BTN_X+9,BTN_Y+30),(BTN_X-9,BTN_Y+30)],1.5),'fixed',thick=40)
add('letoff_screw',np.array([(BTN_X-1.3,BTN_Y+8),(BTN_X+1.3,BTN_Y+8),(BTN_X+1.3,BTN_Y+36),(BTN_X-1.3,BTN_Y+36)]),'fixed',thick=2.6)
RESTC=np.array([381.,0.]); s=(RESTC[0]-H[0])/E1[0]
RESTC[1]=H[1]+s*E1[1]-2.8/E1[0]-2.0-3.5     # 2 mm below the resting shank, pad radius 3.5
add('hammer_rest',rnd([(RESTC[0]-3.5,51,0),(RESTC[0]-3.5,RESTC[1]+3.5,3.4),(RESTC[0]+3.5,RESTC[1]+3.5,3.4),(RESTC[0]+3.5,51,0)],1),'fixed',thick=30)
add('whippen_flange',rnd([(W[0]-5,W[1]-4,3),(W[0]-5,22,1),(W[0]+16,22,1),(W[0]+16,51,2),(W[0]+4,51.5,2),(W[0]-5,W[1]+4,3)],2),'fixed',z=1,thick=4,note='forked: cheeks either side of the whippen')
add('whippen_rail',rnd([(W[0]-6,10),(W[0]+20,10),(W[0]+20,22.4),(W[0]-6,22.4)],1.5),'fixed',thick=40)
add('front_rail',rnd([(FINGER_X-10,-22-DIP-3),(FINGER_X+14,-22-DIP-3),(FINGER_X+14,-52),(FINGER_X-10,-52)],1),'fixed',thick=40)
add('front_rail_felt',rnd([(FINGER_X-8,-22-DIP),(FINGER_X+12,-22-DIP),(FINGER_X+12,-22-DIP-3.2),(FINGER_X-8,-22-DIP-3.2)],1),'fixed',thick=22)
add('balance_rail',rnd([(KP[0]-14,-26),(KP[0]+14,-26),(KP[0]+14,-52),(KP[0]-14,-52)],1.5),'fixed',thick=40)
add('balance_felt',rnd([(KP[0]-4,-22.1,1.8),(KP[0]+4,-22.1,1.8),(KP[0]+6,-26.2,.5),(KP[0]-6,-26.2,.5)],1),'fixed',thick=20)
add('balance_pin',rnd([(KP[0]-1.8,-26,0),(KP[0]-1.8,8,1.7),(KP[0]+1.8,8,1.7),(KP[0]+1.8,-26,0)],1),'fixed',thick=3.6)
add('back_rail',rnd([(414,-25),(444,-25),(444,-52),(414,-52)],1),'fixed',thick=40)
add('back_rail_felt',rnd([(416,-22),(442,-22),(442,-25.2),(416,-25.2)],1),'fixed',thick=22)
AGR=413.-78.                 # agraffe: strike point is 78 mm from it
add('string',np.array([(AGR,STRING_Y),(600,STRING_Y),(600,STRING_Y+1),(AGR,STRING_Y+1)]),'fixed',thick=1,note='speaking length 620 mm from the agraffe at x=335; draw it running on to the back')
# damper: pure lift
DX=455.; FOOT=-8+4.7          # foot hangs 4.7 mm above the key end at rest
add('damper_wire',rnd([(DX-1.1,8,0),(DX+1.1,8,0),(DX+1.1,STRING_Y+13,0),(DX-1.1,STRING_Y+13,0)],0),'damper',thick=2.2)
add('damper_foot',rnd([(437,FOOT,1),(459,FOOT,1),(459,FOOT+13,2),(450.5,FOOT+13,2),(448,FOOT+5,2),(437,FOOT+5,1)],1),'damper',thick=8)
add('damper_felt',rnd([(DX-17,STRING_Y+1,1),(DX+17,STRING_Y+1,1),(DX+16,STRING_Y+8,.5),(DX-16,STRING_Y+8,.5)],1),'damper',thick=10)
add('damper_head',rnd([(DX-17,STRING_Y+7.9,.5),(DX+17,STRING_Y+7.9,.5),(DX+15,STRING_Y+17,4),(DX-15,STRING_Y+17,4)],2),'damper',thick=10)

def pose(name,q):
    """q: key,whip,jack(rel),rep(rel),ham angles, damper_y"""
    p=parts[name]; b=p['body']; o=p['outline']
    if b=='key': return rot(o,q[0],KP)
    if b=='whippen': return rot(o,q[1],W)
    if b=='jack': return rot(rot(o,q[2],J),q[1],W)
    if b=='repetition_lever': return rot(rot(o,q[3],R),q[1],W)
    if b=='hammer': return rot(o,q[4],H)
    if b=='damper': return o+[0,q[5]]
    return o
