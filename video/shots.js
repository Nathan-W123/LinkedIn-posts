// What is on screen at time T. Every time is a beat start or a spoken word from beats.json; every pose comes from motion.json.
import {ss,out,cl,lerp,pchip,rng} from './util.js';
import {HERO,XA,XB,YS,P,strLen,bodies} from './model.js';
import * as TH from 'three';
export function makeShots(M,BE,CUE){
  const at0=id=>{if(!CUE[id])throw Error('no cue '+id);return CUE[id].frame/BE.fps}; // the picture's contact sits exactly on the sound's frame
  const b=BE.beats,fr=t=>Math.round(t*BE.fps)/BE.fps-1e-4,cut=n=>n===1?0:n>18?BE.duration:fr(b[n-1].start), // cuts sit between frames, or motion blur mixes two shots
    END=BE.duration;
  const say=(n,word)=>{const hi=n<18?b[n].start:END;for(const c of BE.captions)if(c.start>=b[n-1].start-.05&&c.start<hi-.02){const i=c.text.toLowerCase().indexOf(word);if(i>=0)return c.start+(c.end-c.start)*i/c.text.length}throw Error('no word '+word+' in beat '+n)};
  // ---- mechanism data ----
  const sc={};for(const[k,s]of Object.entries(M.scenarios)){const a=s.channels.string_amp,w=Math.round(.004/s.dt),e=a.map((_,i)=>{let m=0;for(let j=Math.max(0,i-w);j<=Math.min(a.length-1,i+w);j++)m=Math.max(m,a[j]);return m});const f=[];let acc=0;for(let i=0;i<e.length;i++){acc+=e[i];if(i>=w)acc-=e[i-w];f[i]=acc/Math.min(i+1,w)}sc[k]={...s,ch:{...s.channels,env:f}}}
  const at=(n,t)=>{const s=sc[n],q={},x=cl(t/s.dt,0,s.ch.key_dip.length-1.001),i=Math.floor(x),f=x-i;for(const k in s.ch)q[k]=s.ch[k][i]*(1-f)+s.ch[k][i+1]*f;return q};
  const K=.9; // one blow's amplitude, mm
  const cam=ks=>{const F={};const g=(k,f)=>pchip(ks.map(([t,c])=>[t,f(c)]));F.x=g('x',c=>c.t[0]);F.y=g('y',c=>c.t[1]);F.z=g('z',c=>c.t[2]);F.w=g('w',c=>Math.log(c.w));for(const[k,d]of[['yaw',0],['pitch',0],['sy',.42],['ap',null],['fov',24],['roll',0],['focus',1]])F[k]=g(k,c=>c[k]??(k==='ap'?c.w*.006:d));
    return T=>({t:[F.x(T),F.y(T),F.z(T)],w:Math.exp(F.w(T)),yaw:F.yaw(T),pitch:F.pitch(T),sy:F.sy(T),ap:F.ap(T),fov:F.fov(T),roll:F.roll(T),focus:F.focus(T)})};
  // string pushed up where the felt touches it
  const press=(q,hamX,sink)=>{const v=new TH.Vector3(M.contacts.felt_tip[0],M.contacts.felt_tip[1],0).applyMatrix4(bodies(M,q,hamX).hammer);return Math.max(0,v.y+.6-sink-YS)};
  const bend=(q,hamX=0,sink=.35)=>kink(M.constants.strike_x,press(q,hamX,sink));
  // light in the gap between felt and string, and between jack and knuckle
  const tip=(q,k)=>{const v=new TH.Vector3(M.contacts.felt_tip[0],M.contacts.felt_tip[1],0).applyMatrix4(bodies(M,q).hammer),g=Math.max(0,YS-v.y);return[v.x-1,YS-g*.5-.8,-15,22,5.5,k*ss(.05,.6,q.hammer_gap)*(1-ss(2.4,5,q.hammer_gap))]};
  const jackGap=(q,k)=>{const B=bodies(M,q),a=new TH.Vector3(293.4,92.4,0).applyMatrix4(B.jack),n=new TH.Vector3(296.1,96.9,0).applyMatrix4(B.hammer);return[(a.x+n.x)/2,(a.y+n.y)/2-3,-12,13,9,k]};
  const kink=(x0,y)=>x=>x<=XA||x>=XB?0:y*(x<x0?(x-XA)/(x0-XA):Math.pow(1-(x-x0)/(XB-x0),2.2));
  // ---- air dots ----
  const D={pos:new Float32Array(27000),sa:new Float32Array(18000),n:0},put=(x,y,z,s,a)=>{if(a<.012||D.n>=9000)return;const i=D.n++;D.pos[3*i]=x;D.pos[3*i+1]=y;D.pos[3*i+2]=z;D.sa[2*i]=s;D.sa[2*i+1]=a};
  // rings leave the bare string and fade: 'planes' = flat rings round it, otherwise tubes of dots (seen from the side: rows moving away)
  const ringsString=(t,o)=>{D.n=0;const{v=80,lam=20,reach=70,a=.9,s=1.5,life=2,planes=null,x0=XA+8,x1=XB-8,dx=5,na=2}=o;const xs=planes||Array.from({length:Math.floor((x1-x0)/dx)+1},(_,i)=>x0+i*dx);
    for(let k=0;k<40;k++){const tk=k*lam/v,r=v*(t-tk);if(r<=0)break;const f=a*Math.exp(-Math.pow(r/reach,2))*Math.exp(-tk/life)*ss(1,9,r);if(f<.012)continue;const n=planes?40:na;
      xs.forEach((x,j)=>{const m=planes?1:.5+.5*Math.exp(-Math.pow((x-420)/60,2));for(let i=0;i<n;i++){const u=(i+(j+k&1)*.5)/n*2*Math.PI*(planes?1:0)+(planes?0:Math.PI*(i-.5));put(x,YS+Math.sin(u)*r,Math.cos(u)*r,s,f*m)}})}return D};
  // half spheres of dots leave the soundboard
  const ringsBoard=(t,o)=>{D.n=0;const{c=[1010,128,-60],v=560,lam=190,rad=1500,a=1,s=13,life=3,gap=62,ages=null}=o;const ts=ages||Array.from({length:40},(_,k)=>t-k*lam/v);
    ts.forEach((tt,k)=>{const r=v*tt;if(r<=0||r>rad)return;const f=a*Math.pow(1-r/rad,.8)*Math.exp(-(ages?0:k*lam/v)/life)*ss(.01*rad,.06*rad,r);for(let l=0;l<7;l++){const h=(4+l*13.5)*Math.PI/180,q=Math.cos(h)*r,n=Math.max(1,Math.min(150,Math.round(2*Math.PI*Math.max(q,rad*.02)/Math.max(gap,r*.1))));for(let i=0;i<n;i++){const u=(i+(l&1)*.5)/n*6.28319;put(c[0]+Math.cos(u)*q,c[1]+Math.sin(h)*r*.95,c[2]+Math.sin(u)*q,s,f)}}});return D};
  // rings that face the camera, centred on the string behind the hammer
  const ringsFace=(cm,ages,o={})=>{D.n=0;const{c=[413,YS,0],v=48,reach=58,s=1.25,a=.9,gap=3.4,back=16}=o,y=cm.yaw*Math.PI/180,p=cm.pitch*Math.PI/180,f=[Math.sin(y)*Math.cos(p),-Math.sin(p),-Math.cos(y)*Math.cos(p)],R=[Math.cos(y),0,Math.sin(y)],U=[Math.sin(y)*Math.sin(p),Math.cos(p),-Math.cos(y)*Math.sin(p)];
    for(const t of ages){const r=v*t;if(r<=0||r>reach*2.2)continue;const k=a*Math.exp(-Math.pow(r/reach,2))*ss(2,9,r);if(k<.012)continue;const n=Math.round(2*Math.PI*r/Math.max(gap,r*.09));for(let i=0;i<n;i++){const u=i/n*6.28319,x=Math.cos(u)*r,z=Math.sin(u)*r;put(c[0]+R[0]*x+U[0]*z+f[0]*back,c[1]+U[1]*z+f[1]*back,c[2]+R[2]*x+U[2]*z+f[2]*back,s,k)}}return D};
  const ages=(t,every=.36,n=9)=>Array.from({length:n},(_,k)=>t-k*every).filter(x=>x>0);
  // board bending under the bridge, waves running outward; exaggerated
  const flex=(t,A,om=17,life=2.2)=>(x,z)=>{if(t<=0)return 0;const r=Math.hypot(x-XB,(z)*1.15),d=t-r/2600;return d<0?0:A*Math.sin(om*d)*Math.exp(-d/life)*Math.exp(-r*r/(620*620))*ss(490,640,x)};
  // ---- the row: a wave of playing keys that repeats every 60 s exactly ----
  const wv=pchip([[0,.05],[.22,.082],[.32,.0935],[.36,.0985],[.42,.112],[.66,.555],[.76,.622],[.88,.70],[1,.94]]);
  const all={show:0};
  // ---------------------------------------------------------------- shots
  const S={};
  const stroke=pchip([[-.2,.05],[-.06,.083],[0,.09375],[.03,.0985],[.07,.112],[.24,.553],[.36,.622],[.46,.69],[.55,.80],[.6,.94]]),rest={...at('full',.94),key_angle:0};
  const player=ev=>(j,T)=>{let u=null;for(const[t]of ev[j])if(T>=t-.2)u=T-t;if(u===null)return null;const q=at('full',stroke(u));q.key_angle*=1.5;q.damper_y*=1.5;return q};
  // ---- an everyday hammer: on a block of wood, on one string, on a string over the soundboard ----
  const HIT=[640,YS,0];
  // swing angle: wind-up, falling faster and faster, contact exactly at t=0, a real little bounce, then lifted away
  const swing=(t,{up=.62,fall=.62,bounce=.1,away=.9,lift=.7})=>t<-fall?up:t<0?up*(1-Math.pow(1+t/fall,2)):bounce*Math.abs(Math.sin(Math.min(t,.55)*Math.PI/.275))*Math.exp(-t*3.4)*(t<.55?1:0)+lift*ss(away,away+.75,t);
  { const e=cut(2),k=at0('knock');
    const cm=cam([[0,{t:[674,YS+118,0],w:220,yaw:15,pitch:7,sy:.42,ap:.9,fov:30}],[.5,{t:[674,YS+106,0],w:216,yaw:16.5,pitch:7.6,sy:.42,ap:.9,fov:30}],[k,{t:[672,YS+56,0],w:206,yaw:19,pitch:9,sy:.42,ap:.9,fov:30}],[k+.3,{t:[668,YS+54,0],w:214,yaw:20,pitch:9.5,sy:.42,ap:.9,fov:30}],[e,{t:[656,YS+54,0],w:262,yaw:26,pitch:12,sy:.42,ap:1.1,fov:30}]]);
    S[1]=T=>{const t=T-k,C=cm(T),q=t<0?0:Math.exp(-t/.09);return{cam:C,tool:{at:HIT,turn:2.72,swing:swing(t,{up:.40,fall:.98,bounce:.13,away:1.2,lift:.62})},anvil:{at:HIT,dy:-1.6*q*Math.abs(Math.cos(t*48)),tilt:.006*q*Math.sin(t*60)},pins:{a:0},
      dots:t>0?ringsFace(C,ages(t,.21,9),{c:HIT,v:200,reach:190,s:5.6,gap:13,a:1.1,back:75}):null,bg:[.52,.60,.42,1.15+.35*q],L:{size:380,r:1.5,at:[650,YS+20,0]}}} }
  { const c=cut(2),e=cut(3),k=at0('tap_string');
    const cm=cam([[c,{t:[612,YS+24,0],w:432,yaw:61,pitch:13,sy:.43,ap:1.6,fov:34}],[k,{t:[618,YS+18,0],w:408,yaw:60,pitch:13.5,sy:.43,ap:1.5,fov:34}],[k+.9,{t:[635,YS+6,0],w:335,yaw:57,pitch:15,sy:.43,ap:1.3,fov:34}],[e,{t:[640,YS,0],w:285,yaw:54,pitch:16,sy:.43,ap:1.2,fov:34}]]);
    S[2]=T=>{const t=T-k,C=cm(T);return{cam:C,tool:{at:[HIT[0],HIT[1]+.7,0],turn:1.95,swing:swing(t,{up:.50,fall:.86,bounce:.05,away:.12,lift:.95}),fade:1-ss(.75,1.15,t)},str:{amp:t<0?0:5*Math.exp(-t/2.4),y:t>-.02&&t<.06?kink(640,-1.8*Math.sin((t+.02)/.08*Math.PI)):null,r:.7,fat:1.25},pins:{b:1},
      dots:t>0?ringsFace(C,ages(t,.3,4),{c:HIT,v:34,reach:27,s:1.9,gap:5,a:.62,back:3}):null,bg:[.5,.60,.45,.55],L:{size:430,r:1.5}}} }
  { const c=cut(3),e=cut(4),k=at0('tap_string'),sl=fr(say(3,'it slices')),bk=fr(say(3,'and hardly'));
    const cA=cam([[c,{t:[640,YS,0],w:120,yaw:58,pitch:14,sy:.42,ap:.8,fov:30}],[sl,{t:[640,YS,0],w:30,yaw:72,pitch:9,sy:.42,ap:.22,fov:16}]]),cC=cam([[bk,{t:[610,155,0],w:270,yaw:42,pitch:16,sy:.42,ap:1.2}],[e,{t:[625,155,0],w:400,yaw:35,pitch:21,sy:.42,ap:1.2}]]);
    const cB=cam([[sl,{t:[640,YS,0],w:12.5,yaw:80,pitch:5,sy:.42,ap:.03,fov:5}],[bk,{t:[640,YS,0],w:7.6,yaw:73,pitch:8,sy:.42,ap:.03,fov:5}]]);
    const R3=rng(9),lat=[];for(let i=-17;i<=17;i++)for(let j=-26;j<=26;j++)lat.push([(i+(j&1)*.5)*.42+(R3()-.5)*.1,j*.37+(R3()-.5)*.1]);const ra=.62;
    const flow=Y=>{D.n=0;const n=Math.max(4,Math.ceil(Math.abs(Y)/.04)),h=Y/n;for(const p of lat){let x=p[0],y=p[1],Yc=0;const l0=Math.hypot(x,y);if(l0<ra*1.06)continue;const v=(x,y,Yc)=>{const dy=y-Yc,r2=Math.max(ra*ra,x*x+dy*dy),k=ra*ra/(r2*r2);return[2*x*dy*k,(dy*dy-x*x)*k]};for(let i=0;i<n;i++){const a=v(x,y,Yc),m=v(x+a[0]*h/2,y+a[1]*h/2,Yc+h/2);x+=m[0]*h;y+=m[1]*h;Yc+=h}
        const d=Math.hypot(x,y-Yc),f=Math.exp(-Math.pow(Math.hypot(p[0],p[1])/4.6,4));put(639.6,YS+y,x,.17,(.35+.65*Math.exp(-Math.pow((d-ra)/.7,2)))*f)}return D};
    S[3]=T=>{if(T>=sl&&T<bk){const Y=1.5*Math.sin((T-sl)*2*Math.PI*1.9);return{cam:cB(T),str:{amp:0,y:()=>Y,xa:640,xb:900,r:ra,noblur:1,dim:.3},pins:{a:0},dots:flow(Y),bg:[.5,.58,.35,.55],L:{size:12,at:[642,YS,0],k:.32,r:.35,d:.4,e:.6}}}
      const far=T>=bk,t=T-k;return{cam:(far?cC:cA)(T),str:{amp:far?4.2*Math.exp(-(T-bk)/2.2):lerp(2.1,.12,ss(c,sl-.05,T)),r:far?.8:.62},pins:{b:1},dots:far?ringsString(T-bk+1.2,{s:1.9,reach:20,v:26,lam:13,life:1.6,a:.6,planes:[440,540,640,740,840]}):null,bg:[.5,.62,.45,.4],L:{size:far?420:330}}} }
  { const c=cut(4),e=cut(5),tp=at0('tap_board'),land=Math.min(say(4,'the soundboard'),tp-.3);
    const cm=cam([[c,{t:[760,140,-20],w:760,yaw:34,pitch:23,sy:.42,ap:3}],[land,{t:[1130,120,-60],w:1500,yaw:36,pitch:31,sy:.40,ap:4}],[e,{t:[1190,170,-60],w:1720,yaw:31,pitch:27,sy:.44,ap:4}]]);
    S[4]=T=>{const u=out(c+.15,land,T),t=T-tp;return{cam:cm(T),str:{amp:t>0?22*Math.exp(-t/2.5):0,r:4.4,dim:1.5,xb:985,y:t>0?(x=>flex(t,62,13)(XB,0)*ss(XA,XB,x)):null},pins:{b:u<.02?1:0},board:{off:[0,-(1-u)*620,0],field:t>0?flex(t,62,13):null,st:{or:1-ss(land+.5,e+.3,T)}},tool:t>-1&&t<.95?{at:[600,YS+4.5,0],turn:.95,size:2.1,swing:swing(t,{up:.55,fall:.6,bounce:.05,away:.1,lift:.75}),fade:ss(-1,-.7,t)}:null,dots:t>.02?ringsBoard(t,{}):null,hot:['soundboard'],bg:[.5,.66,.5,.45],L:{size:1500,at:[1200,120,0]}}} }
  { const c=cut(5),e=cut(6),slow=say(5,'slow'),thud=say(5,'thud');const cm=cam([[c,{t:[640,166,0],w:120,yaw:30,pitch:7,sy:.47,ap:1}],[thud,{t:[640,155,0],w:92,yaw:36,pitch:10,sy:.47,ap:.8}],[e,{t:[640,153,0],w:86,yaw:39,pitch:11,sy:.47,ap:.8}]]);
    const t1=c+.8,up=t1+1.0,py=pchip([[c,40],[c+.35,15],[t1,0],[t1+.5,-13.5],[t1+.72,-14],[up,0],[up+.13,6],[thud-.12,0],[thud+.12,-8.5],[thud+.5,-9],[e,-3]]),puff=(T,t,A)=>T<t?0:A*Math.exp(-(T-t)/.09); // press, let go: one tiny blur; try again: a dull thud
    S[5]=T=>{const y=py(T),t=T-thud;return{cam:cm(T),str:{amp:puff(T,up,2.2)+puff(T,thud,1.3),y:kink(640,Math.min(0,y)),r:.75},pins:{},pad:[640,YS+y+.6,0],board:{field:t>0?flex(t,1.2,24,.25):null,st:{dim:.75}},bg:[.5,.62,.4,.45],L:{size:230}}} }
  // ---- key, hammer ----
  const base6={all,key:{show:1},capstan:{show:1},whippen:{show:1},post:{show:1},hammer:{show:1},hflange:{show:1}};
  { const c=cut(6),e=cut(7),see=say(6,'a seesaw'),thr=say(6,'throwing'),five=say(6,'five'),fas=say(6,'faster'),fin=say(6,'finger');
    const hamIn=thr+.02,go=say(6,'hammer')+.1;
    const rock=pchip([[c,.05],[see+.05,.05],[see+.42,.0875],[thr-.02,.05]]),tm=pchip([[thr,.05],[go,.052],[five,.076],[fas+.12,.0885],[fin,.0900],[e,.0925]]);
    const cm=cam([[c,{t:[236,-6,0],w:436,yaw:-22,pitch:12,sy:.42,fov:50}],[thr-.1,{t:[276,30,0],w:338,yaw:-37,pitch:12,sy:.45,fov:58}],[go,{t:[298,48,0],w:312,yaw:-42,pitch:9,sy:.455,fov:60}],[fas+.1,{t:[302,56,0],w:300,yaw:-41,pitch:7,sy:.455,fov:60}],[fin+.05,{t:[384,120,0],w:178,yaw:-14,pitch:3,sy:.43,fov:34}],[e,{t:[392,128,0],w:150,yaw:4,pitch:2,sy:.43,fov:28}]]);
    const path=(pt,body,t1,z,w,a)=>{const pts=[];for(let i=0;i<=40;i++){const t=lerp(.052,t1,i/40),v=new TH.Vector3(pt[0],pt[1],0).applyMatrix4(bodies(M,at('stuck',t))[body]);pts.push([v.x,v.y])}return{pts,z,w,a}};
    S[6]=T=>{const kin=out(c-.12,c+.42,T),h=ss(thr-.45,hamIn+.3,T),wh=ss(thr-.85,thr-.4,T),t1=T<thr?rock(T):tm(T),q=at('stuck',t1);const ok=1-ss(thr-.2,thr+.3,T),oh=1-ss(e-.5,e-.1,T);const a=T>go?ss(.055,.066,t1)*.85:0;
      return{cam:cm(T),q,hero:{all,key:{show:1,or:ok},front_rail:{or:0},balance_rail:{or:0},back_rail:{or:0},front_rail_felt:{or:0},back_rail_felt:{or:0},balance_felt:{or:0},key:{show:1,or:ok*.9,off:[0,(1-kin)*190,0],rot:0},
          capstan:{show:wh>0,fade:wh},whippen:{show:wh>0,fade:wh},post:{show:wh>0,fade:wh},hflange:{show:wh>0,fade:wh},hammer:{show:h>0,off:[(1-h)*210,(1-h)*16,0],or:oh}},
        str:{amp:0,r:.75,dim:ss(thr,go,T)*.9+.1},pins:{dim:.6},
        pad:T>thr-.3?[13-(1-out(thr-.3,go-.02,T))*90,-q.key_dip+.2+(1-out(thr-.3,go-.02,T))*110,0,5]:null,hot:['key','hammer'],bg:[.5,.6,.45,.5],L:{size:420,at:[230,40,0]},floor:null}} }
  { const c=cut(7),e=cut(8),sh=say(7,'shoving'),jam=at0('choke'),ch=say(7,'chokes');const tm=pchip([[c,.0885],[sh,.0915],[jam,.09375],[jam+.1,.0945],[ch,.145],[e,.45]]);
    const cm=cam([[c,{t:[400,140,0],w:150,yaw:38,pitch:-7,sy:.45,ap:.9}],[jam,{t:[412,155,0],w:74,yaw:30,pitch:-3,sy:.45,ap:.5}],[e,{t:[413,156,0],w:58,yaw:20,pitch:1,sy:.45,ap:.45}]]);
    S[7]=T=>{const q=at('stuck',tm(T)),j=ss(jam,jam+.35,T),a=ss(jam-.01,jam+.05,T)*(1-ss(ch-.15,ch+.35,T));return{cam:cm(T),q,hero:{...base6,post:{show:1,glow:.35*ss(sh-.2,sh+.2,T)}},hamX:j*.018,str:{amp:3.4*a,env:x=>Math.sqrt(Math.max(0,Math.sin(Math.PI*(x-XA)/(XB-XA))))*(1-.93*j*Math.exp(-Math.pow((x-413)/26,2))),y:bend(q,j*.018,.35+.5*j),r:.62},pins:{dim:.7},bg:[.52,.62,.36,1],L:{size:190}}} }
  // ---- jack and let-off ----
  { const c=cut(8),e=cut(9),L=say(8,'an l'),jk=say(8,'the jack');const tm=pchip([[c,.02],[jk+.05,.05],[e,.071]]);
    const cm=cam([[c,{t:[290,74,0],w:185,yaw:30,pitch:-8,sy:.42}],[jk,{t:[284,72,0],w:150,yaw:24,pitch:-5,sy:.42}],[e,{t:[282,74,0],w:140,yaw:18,pitch:-2,sy:.42}]]);
    S[8]=T=>{const q=at('letoff_nolever',tm(T)),o=ss(c-.05,c+.5,T),u=ss(c+.25,jk+.02,T);return{cam:cm(T),q,hero:{...base6,all:{show:0,dim:.72},post:{show:o<1,off:[0,-o*40,o*170]},jack:{show:u>0,or:1,off:[-(1-u)*120,(1-u)*4,0]}},str:{amp:0,dim:.85},pins:{dim:.6},hot:['jack'],bg:[.45,.6,.42,.6],L:{size:260}}} }
  const base9={...base6,post:{show:0},jack:{show:1},button:{show:1}};
  { const c=cut(9),e=cut(10),hit=say(9,'hits'),sl=say(9,'slips');const tm=pchip([[c,.079],[hit+.1,.0896],[sl-.02,.0908],[sl+.36,.1034],[e,.1042]]);
    const cm=cam([[c,{t:[273,79,0],w:79,yaw:7,pitch:3,sy:.40,ap:.4}],[e,{t:[273.5,79.5,0],w:76,yaw:5.5,pitch:3,sy:.40,ap:.4}]]); // locked, so that only the parts move
    S[9]=T=>{const q=at('letoff_nolever',tm(T)),u=out(c-.1,c+.5,T);return{cam:cm(T),q,hero:{...base9,all:{show:0,dim:.8},letoff_rail:{or:0},letoff_screw:{or:0},jack:{show:1,or:.72,dim:1.25},button:{show:1,or:1-.55*ss(sl,sl+.4,T),off:[0,(1-u)*70,0]},hammer_knuckle:{show:1,dim:1.5}},lamps:[jackGap(q,2.4*ss(sl+.12,sl+.45,T))],str:{amp:0,dim:.6},pins:{dim:.6},bg:[.45,.62,.4,.8],L:{size:170}}} }
  { const c=cut(10),e=cut(11),al=say(10,'alone'),hit=at0('ring');const tm=pchip([[c,.0930],[al-.1,.09345],[hit,.0940],[hit+.35,.0965],[e,.113]]);
    const cm=cam([[c,{t:[352,126,0],w:150,yaw:44,pitch:-3,sy:.45,ap:.5}],[c+.9,{t:[356,130,0],w:140,yaw:42,pitch:-2,sy:.45,ap:.5}],[al,{t:[410,158,0],w:52,yaw:24,pitch:0,sy:.45,ap:.3}],[hit+.2,{t:[412,158,0],w:50,yaw:20,pitch:0,sy:.45,ap:.3}],[e,{t:[430,154,0],w:120,yaw:16,pitch:4,sy:.42,ap:.6}]]);
    S[10]=T=>{const q=at('letoff_nolever',tm(T)),r=ss(hit,hit+.12,T);return{cam:cm(T),q,hero:{...base9,hammer:{show:1,glow:.22*(1-ss(hit,hit+.4,T))}},str:{amp:3.6*r*Math.exp(-Math.max(0,T-hit)/6),r:.6,y:bend(q)},pins:{dim:.7},lamps:[tip(q,3.2*(1-r)),[...jackGap(q,2.6*(1-ss(al-.3,al,T)))]],dots:r>0?ringsFace(cm(T),ages(T-hit,.3),{s:1.15,v:44,reach:52}):null,bg:[.52,.6,.34,1.15],L:{size:180}}} }
  { // finger presses again; same moment at the hammer end; same moment at the jack
    const c=cut(11),e=cut(12),cm2=fr(c+.9),cu=fr(say(11,'the jack'));const n='no_repeat_nocheck_early';
    const tm=pchip([[c,.152],[c+.08,.156],[c+.42,.200],[c+.50,.300],[c+.72,.342],[cm2,.352]]),tb=pchip([[cm2,.170],[cm2+.16,.200],[cm2+.24,.304],[cm2+.46,.342],[cu,.356]]),ta=pchip([[cu,.303],[cu+.5,.341],[cu+.62,.352]]),tz=pchip([[cu+.62,.150],[cu+.95,.202],[cu+1.05,.300],[cu+1.45,.3405],[e,.346]]),t2=T=>T<cu+.62?ta(T):tz(T); // two presses, .352 and .150 are the same held key
    const cF=cam([[c,{t:[54,2,0],w:128,yaw:12,pitch:7,sy:.41,ap:.9,fov:30}],[cm2,{t:[56,2,0],w:120,yaw:9,pitch:6,sy:.41,ap:.9,fov:30}]]),cA=cam([[cm2,{t:[366,90,0],w:226,yaw:-10,pitch:4,sy:.41}],[cu,{t:[367,91,0],w:214,yaw:-7,pitch:3,sy:.41}]]),cB=cam([[cu,{t:[290.5,90,0],w:62,yaw:6,pitch:4,sy:.41,ap:.35}],[e,{t:[290.5,90.5,0],w:58,yaw:4,pitch:4,sy:.41,ap:.3}]]);
    S[11]=T=>{const f=T>=cu,k=T<cm2,q=at(n,f?t2(T):k?tm(T):tb(T));return{cam:(f?cB:k?cF:cA)(T),q,hero:{...base9,all:{show:0,dim:f?.26:1},jack:{show:1,glow:f?.35:0,dim:1},hammer:{show:1,dim:f?.26:1},hammer_knuckle:{show:1,dim:1.5},hflange:{show:1,dim:f?.26:1}},str:{amp:0,r:.8,fat:f?1:1.4},pins:{dim:.7},pad:k?[13,-q.key_dip+.2,0,5]:null,lamps:f?[[291,99,-14,26,17,.5]]:null,name:null,hot:['jack'],bg:[.5,.6,.42,f?.9:.55],L:{size:f?150:k?200:320}}} }
  { // one unbroken take: lever in, jack back, the wanted second note, then the spring throws the hammer up again
    const cp0=fr(BE.captions.find(x=>x.start>=b[11].start-.05&&x.text.toLowerCase().includes('lever')).start)-.1,c=cut(12),e=cut(14),hold=say(12,'holds'),slip=say(12,'slips'),un=say(12,'under'),ok=at0('repeat_ok'),s2=at0('second_hit'),kick=say(13,'can kick'),up=say(13,'hammer back');
    const tm=pchip([[c,.145],[hold-.15,.150],[slip-.5,.176],[slip-.04,.181],[slip+.34,.2235],[un,.240],[ok-.32,.300],[ok,.33375],[ok+.1,.337],[kick,.405],[kick+.25,.425],[up+.3,.465],[s2-.45,.525],[s2,.55475],[e,.590]]);
    const cm=cam([[c,{t:[345,90,0],w:212,yaw:-37,pitch:16,sy:.42}],[slip-.72,{t:[346,94,0],w:202,yaw:-32,pitch:13,sy:.42}],[slip-.3,{t:[295,92.5,0],w:62,yaw:-14,pitch:7,sy:.41,ap:.3}],[slip+.36,{t:[295,92.7,0],w:61,yaw:-14,pitch:7,sy:.41,ap:.3}],[un-.02,{t:[302,94,0],w:90,yaw:-17,pitch:7,sy:.42,ap:.5}],[ok-.08,{t:[388,138,0],w:128,yaw:-15,pitch:3,sy:.42,ap:.7}],[ok+.35,{t:[388,136,0],w:132,yaw:-12,pitch:1,sy:.42,ap:.8}],[kick+.3,{t:[352,110,0],w:182,yaw:-6,pitch:-4,sy:.42}],[up+.4,{t:[356,114,0],w:172,yaw:4,pitch:-6,sy:.42}],[s2-.15,{t:[398,146,0],w:96,yaw:13,pitch:-4,sy:.43,ap:.6}],[e,{t:[399,146,0],w:90,yaw:16,pitch:-3,sy:.43,ap:.6}]]);
    S[12]=S[13]=T=>{const q=at('repeat_nocheck',tm(T)),u=ss(c-.12,hold-.2,T),o=1-ss(un,ok-.05,T),g=ss(kick,kick+.25,T)*(1-ss(s2,s2+.3,T)),J=ss(slip-.75,slip-.4,T)*(1-ss(un,ok-.05,T)),A=T<ok?0:(T<s2?3.2*Math.exp(-(T-ok)/2.2):3.9*Math.exp(-(T-s2)/3));
      return{cam:cm(T),q,hero:{...base9,all:{show:0,dim:.8},lever:{show:1,or:o*(1-.75*J),glow:.4*g,off:u<1?[0,(1-u)*22,-(1-u)*190]:null},spring:{glow:1.2*g,or:o*(1-.75*J)},drop_screw:{or:0,glow:0,off:u<1?[0,(1-u)*60,0]:null},jack:{show:1,dim:1+.35*J,or:.95*J},hammer_knuckle:{show:1,dim:1+.4*J}},str:{amp:A,y:bend(q)},pins:{dim:.65},name:['repetition lever',T<cp0?1:0],hot:['lever','jack'],
        dots:T>=ok?ringsFace(cm(T),[...ages(T-ok,.34,4),...ages(T-s2,.3,6)],{s:1.5,v:62,reach:66}):null,lamps:[tip(q,2.2*(T>s2-.5&&T<s2?1:0)),jackGap(q,2.6*ss(slip-.45,slip-.2,T)*(1-ss(slip+.1,slip+.34,T)))],bg:[.5,.61,.42,.75],L:{size:230,key:[lerp(.35,-.55,ss(ok,kick+.5,T)),1,.75]}}} }
  const full={all:{show:1},post:{show:0},damper:{show:0}};
  { const c=cut(14),e=cut(15),blk=say(14,'block'),cat=say(14,'catches');const hit=at0('catch_strike'),ck=hit+.13;const tm=pchip([[c,.080],[hit-.35,.0895],[hit,.0938],[ck,.1035],[ck+.2,.113],[e,.3]]);
    const cm=cam([[c,{t:[418,82,0],w:130,yaw:-46,pitch:12,sy:.42}],[cat,{t:[417,84,0],w:116,yaw:-36,pitch:7,sy:.50,ap:.6}],[hit+.22,{t:[416.5,84.5,0],w:114,yaw:-34,pitch:6.6,sy:.505,ap:.6}],[e,{t:[412,77,0],w:82,yaw:-29,pitch:5,sy:.45,ap:.4}]]);
    S[14]=T=>{const q=at('caught',tm(T)),u=out(c-.15,blk+.05,T);return{cam:cm(T),q,hero:{...full,all:{show:1,dim:.8},check:{or:1-ss(e-.3,e,T),off:[(1-u)*110,(1-u)*30,0]},back_check_leather:{or:0},hammer:{dim:1}},str:{amp:1.6*ss(hit,hit+.1,T)},pins:{dim:.6},hot:['back','check'],bg:[.45,.6,.42,.75],L:{size:200,key:[.45,1,.75]}}} }
  { const c=cut(15),e=cut(16);const tm=pchip([[c,.556],[c+.12,.566],[c+.62,.645],[c+1.0,.72],[e,.94]]); // finger up, key up, then along to the string that goes on ringing
    const cm=cam([[c,{t:[52,2,0],w:138,yaw:46,pitch:13,sy:.43,ap:1,fov:30}],[c+.5,{t:[62,6,0],w:150,yaw:46,pitch:13,sy:.43,ap:1,fov:30}],[c+1.25,{t:[462,108,0],w:290,yaw:50,pitch:12,sy:.38,ap:1.6,fov:30}],[e,{t:[500,120,0],w:314,yaw:44,pitch:14,sy:.37,ap:1.6,fov:30}]]);
    S[15]=T=>{const q=at('full',tm(T)),t=T-c+1.5,l=ss(c+.1,c+.85,T);return{cam:cm(T),q,hero:{...full,all:{show:1,dim:.85}},pad:l<1?[13-l*40,-q.key_dip+.2+l*95,-l*.25,5]:null,str:{amp:10*Math.exp(-(T-c)/9),r:1,dim:1.3,env:x=>Math.pow(Math.max(0,Math.sin(Math.PI*(x-XA)/(XB-XA))),.7)},pins:{dim:.8},board:{field:flex(T-c+.4,2.4,19,60),st:{dim:.24}},dots:ringsString(t,{planes:[430,560,690,820],reach:105,v:62,lam:27,s:2.4,a:.95,life:60}),bg:[.5,.66,.45,.5],L:{size:420,r:.35,e:.6}}} }
  { const c=cut(16),e=cut(17),land=at0('damper');const dy=pchip([[c,120],[c+.45,30],[land-.28,19],[land,0]]); // same state as the end of the shot before; only the damper is new
    const cm=cam([[c,{t:[448,163,0],w:122,yaw:32,pitch:-4,sy:.42,ap:.9}],[land,{t:[453,161,0],w:92,yaw:27,pitch:-3,sy:.43,ap:.7}],[e,{t:[455,161,0],w:78,yaw:20,pitch:-2,sy:.43,ap:.6}]]);
    S[16]=T=>{const q=at('full',.94),a=1-ss(land-.01,land+.3,T);return{cam:cm(T),q,hero:{all:{show:1,dim:.75},post:{show:0},damper:{show:1,or:1-ss(e-.35,e,T),off:[0,dy(T),0]}},str:{amp:4.6*a,r:.62,env:x=>Math.sqrt(Math.max(0,Math.sin(Math.PI*(x-XA)/(XB-XA))))},pins:{dim:.7},board:{st:{dim:.16}},dots:T<land+.5?ringsFace(cm(T),ages(T-c+1.5,.4),{s:1.3,v:44,reach:62,a:.85*a,back:26,c:[455,YS,0]}):null,hot:['damper'],bg:[.5,.58,.4,1],L:{size:190,r:.6}}} }
  { // one clean stroke; its 87 brothers fan out beside it, the piano fades in around them and plays; cut back to the first picture
    const c=cut(17),r=b[16].end-.04,e=END,th=say(17,'throw'),lt=say(17,'let go'),ca=say(17,'catch'),rs=say(17,'reset'),hu=say(17,'hush'),pay=[1,2,3,4,5,6,7].map(i=>at0('payoff_'+i));
    const tm=pchip([[c,.062],[th,.083],[lt,.0928],[lt+.16,.094],[ca+.05,.1035],[ca+.2,.12],[rs-.14,.556],[rs+.06,.606],[hu+.0,.6219],[hu+.13,.663],[hu+.28,.700],[hu+.48,.80],[hu+.66,.94]]);
    const g=(a,x,T)=>ss(a-.08,a+.08,T)*(1-ss(x,x+.3,T));
    // who plays when: each note of the figure starts a wave that runs outward from its key; afterwards one long wave up and down
    const ev=Array.from({length:88},()=>[]),t7=pay[6]+.55; // single keys and small chords; every other key stays exactly level
    [[29,17],[33],[38,26],[41,57],[45,21],[50,62],[53,29,65]].forEach((l,n)=>l.forEach(j=>ev[j].push([pay[n]])));
    [[38,50],[33,57],[29,45,69],[41,62,17],[38,53],[33,26],[45,57,21],[50,29],[41,65],[38,17,53],[33,45],[57,24]].forEach((l,n)=>l.forEach(j=>ev[j].push([pay[6]+.34+n*.33]))); // runs on past 60 s: the first shot is the same take
    for(let j=22;j<HERO;j++){const t=pay[0]+(HERO-j)*.026;if(ev[j].every(x=>Math.abs(x[0]-t)>.62)){ev[j].push([t]);ev[j].sort((a,b)=>a[0]-b[0])}} // the light passes along the row as a ripple
    const play=player(ev);
    const start={t:[352,95,0],w:222,yaw:24,pitch:7,sy:.43,ap:.8,fov:28},W=(w,yaw,pitch,x={})=>({t:[930,130,40],w,yaw,pitch,sy:.435,ap:3,fov:30,...x});
    const cm=cam([[c,start],[r,{...start,w:204,yaw:29,t:[358,98,0]}],[r+.72,{t:[392,104,-70],w:372,yaw:35,pitch:13,sy:.44,ap:1.3,fov:30}],[r+1.02,{t:[350,60,-235],w:900,yaw:35,pitch:23,sy:.46,ap:2,fov:30}],[r+1.34,{t:[690,100,-60],w:1800,yaw:35,pitch:26,sy:.45,ap:3,fov:30}],[r+1.62,W(2430,36,25,{t:[868,130,40]})],[pay[6]+.2,W(2330,42,26,{t:[800,130,40]})],[END-1.2,W(2190,47,24.5,{t:[705,130,-30],sy:.505})],[END,W(2100,49,22.5,{t:[655,130,-70],sy:.56})],[END+.33,W(2060,49.6,22.5,{t:[645,130,-70],sy:.56})],[END+.85,{t:[430,140,20],w:560,yaw:50,pitch:24,sy:.5,ap:2,fov:30}]]);
    S[17]=S[18]=T=>{
      const op=(a,d)=>ss(r+a,r+a+d,T),q=(T>r+.3&&play(HERO,T))||at('full',tm(T)),em=pay.concat([t7-.1,t7+.25,t7+.6,t7+.95,t7+1.3,t7+1.65,t7+2,t7+2.35,t7+2.7,t7+3.05]).map(t=>T-t);
      // brothers appear in their places: first those behind, in a wave away from the front one; those before it once the camera is out of their way
      const vis=i=>{const d=Math.abs(i-HERO);const f=i<HERO?op(-.04+d*.0125,.24):op(.86+d*.0055,.22);return{show:f>0,fade:f}},wide=op(1.12,.3);
      return{shutter:.16,cam:cm(T),q,hero:{all:{show:1},...(wide>.5?Object.fromEntries(['front_rail','front_rail_felt','balance_rail','balance_felt','back_rail','back_rail_felt','whippen_rail','hammer_rail','letoff_rail','hammer_rest'].map(k=>[k,{show:0}])):{}),post:{show:0},hammer:{glow:.8*g(th,lt,T)},jack:{glow:g(lt,ca-.05,T)},check:{glow:g(ca,rs-.05,T)},lever:{glow:g(rs,hu-.02,T)},damper:{glow:g(hu,hu+.2,T)}},
        str:{amp:T<r?3*ss(lt+.14,lt+.2,T)*(1-ss(hu,hu+.3,T)):0,r:.6,y:T<r?bend(q):null},pins:{a:wide>.5?0:1},
        row:T>r?{pose:i=>play(i,T)||rest,vis,sr:lerp(.5,1.3,op(.75,.6))}:null,
        board:{fade:op(.80,.35),st:{}},case:{fade:{plate:op(.86,.35),low:op(.88,.38),top:op(.96,.36),lid:op(1.08,.42)},lid:.70},
        dots:T>pay[0]?ringsBoard(0,{ages:em,v:900,rad:1500,s:12,a:.85*op(1.1,.3),c:[1100,170,-100],gap:78}):null,floor:op(.98,.45)>0?[950,-658,40,2700,op(.98,.45)]:null,
        bg:[.5,.62,lerp(.45,.58,wide),lerp(.6,1.25,wide)],L:{r:lerp(1,2,wide),size:lerp(300,2100,op(.7,.5)),at:T>r?[lerp(358,930,op(.4,.8)),100,lerp(0,40,op(.8,.4))]:undefined}}} }
  return T=>{let n=1;while(n<18&&T>=cut(n+1))n++;return S[n](T)}}
