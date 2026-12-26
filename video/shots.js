// What is on screen at time T. Every time is a beat start or a spoken word from beats.json; every pose comes from motion.json.
import {ss,out,cl,lerp,pchip,rng} from './util.js';
import {HERO,XA,XB,YS,P,strLen,bodies} from './model.js';
import * as TH from 'three';
export function makeShots(M,BE){
  const b=BE.beats,cut=n=>n===1?0:n>18?BE.duration:b[n-1].start,END=BE.duration;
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
  const tip=(q,k)=>{const v=new TH.Vector3(M.contacts.felt_tip[0],M.contacts.felt_tip[1],0).applyMatrix4(bodies(M,q).hammer),g=Math.max(0,YS-v.y);return[v.x-1,YS-g*.5-.8,-15,22,5.5,k*ss(.05,.6,q.hammer_gap)]};
  const jackGap=(q,k)=>{const B=bodies(M,q),a=new TH.Vector3(293.4,92.4,0).applyMatrix4(B.jack),n=new TH.Vector3(296.1,96.9,0).applyMatrix4(B.hammer);return[(a.x+n.x)/2,(a.y+n.y)/2-3,-12,13,9,k]};
  const kink=(x0,y)=>x=>x<=XA||x>=XB?0:y*(x<x0?(x-XA)/(x0-XA):Math.pow(1-(x-x0)/(XB-x0),2.2));
  // ---- air dots ----
  const D={pos:new Float32Array(27000),sa:new Float32Array(18000),n:0},put=(x,y,z,s,a)=>{if(a<.012||D.n>=9000)return;const i=D.n++;D.pos[3*i]=x;D.pos[3*i+1]=y;D.pos[3*i+2]=z;D.sa[2*i]=s;D.sa[2*i+1]=a};
  // rings leave the bare string and fade: 'planes' = flat rings round it, otherwise tubes of dots (seen from the side: rows moving away)
  const ringsString=(t,o)=>{D.n=0;const{v=80,lam=20,reach=70,a=.9,s=1.5,life=2,planes=null,x0=XA+8,x1=XB-8,dx=5,na=2}=o;const xs=planes||Array.from({length:Math.floor((x1-x0)/dx)+1},(_,i)=>x0+i*dx);
    for(let k=0;k<40;k++){const tk=k*lam/v,r=v*(t-tk);if(r<=0)break;const f=a*Math.exp(-Math.pow(r/reach,2))*Math.exp(-tk/life)*ss(1,9,r);if(f<.012)continue;const n=planes?40:na;
      xs.forEach((x,j)=>{const m=planes?1:.5+.5*Math.exp(-Math.pow((x-420)/60,2));for(let i=0;i<n;i++){const u=(i+(j+k&1)*.5)/n*2*Math.PI*(planes?1:0)+(planes?0:Math.PI*(i-.5));put(x,YS+Math.sin(u)*r,Math.cos(u)*r,s,f*m)}})}return D};
  // half spheres of dots leave the soundboard
  const ringsBoard=(t,o)=>{D.n=0;const{c=[1010,128,-60],v=560,lam=190,rad=1500,a=1,s=13,life=3,n=620}=o;for(let k=0;k<40;k++){const tk=k*lam/v,r=v*(t-tk);if(r<=0)break;if(r>rad)continue;const f=a*Math.pow(1-r/rad,.9)*Math.exp(-tk/life)*ss(.01*rad,.06*rad,r);
      for(let i=0;i<n;i++){const y=(i+.5)/n,q=Math.sqrt(1-y*y),u=i*2.399963+k*.7;put(c[0]+Math.cos(u)*q*r,c[1]+y*r*.95,c[2]+Math.sin(u)*q*r,s,f)}}return D};
  // board bending under the bridge, waves running outward; exaggerated
  const flex=(t,A,om=17,life=2.2)=>(x,z)=>{if(t<=0)return 0;const r=Math.hypot(x-XB,(z)*1.15),d=t-r/2600;return d<0?0:A*Math.sin(om*d)*Math.exp(-d/life)*Math.exp(-r*r/(620*620))*ss(490,640,x)};
  // ---- the row: a wave of playing keys that repeats every 60 s exactly ----
  const wv=pchip([[0,.05],[.22,.082],[.32,.0935],[.36,.0985],[.42,.112],[.66,.555],[.76,.622],[.88,.70],[1,.94]]);
  const G=T=>T<cut(3)?.05*T+.75*.55*(1-Math.exp(-T/.55)):48+.8*(T-END); // quick, then slow motion with the hammer; seamless from the last frame to the first
  const wave=(T,len=17)=>i=>{const f=G(T)+(i-HERO)/len+.71;return at('full',wv(f-Math.floor(f)))};
  const pressDip=k=>k;
  const all={show:0};
  // ---------------------------------------------------------------- shots
  const S={};
  const hookCam={t:[399,143,0],w:128,yaw:40,pitch:3,sy:.45,ap:.8,fov:36};
  { const c=cut(1),e=cut(2),hit=3.2;const tm=pchip([[c,.0920],[.4,.09275],[2.55,.09298],[hit,.09378],[hit+.3,.0948],[e,.0985]]);
    const cm=cam([[c,hookCam],[1.1,{...hookCam,w:112,yaw:37,t:[402,147,0]}],[2.6,{t:[409,156,0],w:62,yaw:29,pitch:1.5,sy:.47,ap:.4,fov:32}],[e,{t:[411,157,0],w:58,yaw:25,pitch:1,sy:.47,ap:.4,fov:32}]]);
    S[1]=T=>{const q=at('full',tm(T)),r=ss(hit,hit+.12,T);return{cam:cm(T),q,hero:{},str:{amp:2.6*r,y:bend(q),r:.6},row:{pose:wave(T),vis:i=>({show:i<HERO&&i>HERO-30}),dim:.42},pins:{a:0},lamps:[tip(q,3.4*(1-r))],bg:[.58,.56,.34,1.5],L:{size:260}}} }
  const gone=(k)=>({show:0});
  { const c=cut(2),e=cut(3),die=say(2,'die'),hit=lerp(c,die,.55);const tm=pchip([[c,.0885],[hit,.0938],[die,.150],[e,.4]]);
    const cm=cam([[c,{t:[418,152,0],w:120,yaw:14,pitch:-5,sy:.42}],[die,{t:[424,154,0],w:104,yaw:8,pitch:-3,sy:.42}],[e,{t:[470,159,0],w:170,yaw:30,pitch:4,sy:.42}]]);
    S[2]=T=>{const q=at('stuck',tm(T)),a=1-ss(hit,die+.15,T),st={};['damper','hammer','check','lever','jack','whippen','capstan','key','hflange','button'].forEach((g,i)=>{const u=ss(die+.1+i*.03,die+.5+i*.03,T);st[g]={off:g==='damper'?[0,u*230,0]:[0,-u*260,0],show:u<1}});
      const jam=ss(hit,hit+.3,T)*(1-ss(die+.18,die+.4,T));return{cam:cm(T),q,hero:st,hamX:jam*.012,str:{amp:4.2*a,env:x=>Math.sin(Math.PI*(x-XA)/(XB-XA))**.5,y:bend(q,jam*.012,.35+.4*jam),r:.6},bg:[.5,.6,.4,.75],L:{size:200}}} }
  { const c=cut(3),e=cut(4),sl=say(3,'it slices'),bk=say(3,'so you'),tp=c+.42;
    const cA=cam([[c,{t:[600,157,0],w:250,yaw:66,pitch:17,sy:.46,ap:1.4,fov:34}],[sl,{t:[640,157,0],w:268,yaw:60,pitch:21,sy:.45,ap:1.4,fov:34}]]),cC=cam([[bk,{t:[600,155,0],w:330,yaw:38,pitch:20,sy:.42,ap:1.2}],[e,{t:[610,155,0],w:440,yaw:33,pitch:24,sy:.42,ap:1.2}]]);
    const cB=cam([[sl,{t:[640,YS,0],w:11.5,yaw:80,pitch:5,sy:.42,ap:.03,fov:5}],[bk,{t:[640,YS,0],w:8.4,yaw:74,pitch:8,sy:.42,ap:.03,fov:5}]]);
    const R3=rng(9),lat=[];for(let i=-17;i<=17;i++)for(let j=-26;j<=26;j++)lat.push([(i+(j&1)*.5)*.42+(R3()-.5)*.1,j*.37+(R3()-.5)*.1]);const ra=.62;
    const flow=Y=>{D.n=0;const n=Math.max(4,Math.ceil(Math.abs(Y)/.04)),h=Y/n;for(const p of lat){let x=p[0],y=p[1],Yc=0;const l0=Math.hypot(x,y);if(l0<ra*1.06)continue;const v=(x,y,Yc)=>{const dy=y-Yc,r2=Math.max(ra*ra,x*x+dy*dy),k=ra*ra/(r2*r2);return[2*x*dy*k,(dy*dy-x*x)*k]};for(let i=0;i<n;i++){const a=v(x,y,Yc),m=v(x+a[0]*h/2,y+a[1]*h/2,Yc+h/2);x+=m[0]*h;y+=m[1]*h;Yc+=h}
        const d=Math.hypot(x,y-Yc),f=Math.exp(-Math.pow(Math.hypot(p[0],p[1])/4.6,4));put(639.6,YS+y,x,.17,(.35+.65*Math.exp(-Math.pow((d-ra)/.7,2)))*f)}return D};
    S[3]=T=>{if(T>=sl&&T<bk){const Y=1.5*Math.sin((T-sl)*2*Math.PI*1.9);return{cam:cB(T),str:{amp:0,y:()=>Y,xa:640,xb:900,r:ra,noblur:1,dim:.3},pins:{a:0},dots:flow(Y),bg:[.5,.58,.35,.55],L:{size:12,at:[642,YS,0],k:.32,r:.35,d:.4,e:.6}}}
      const t=T-tp,A=t<0?0:5.2*Math.exp(-t/2.6),far=T>=bk,dn=t<0?ss(-.42,0,t):1-ss(0,.35,t);const y=t<0?kink(640,-ss(-.1,0,t)*2.5):null;
      return{cam:(far?cC:cA)(T),str:{amp:A,y,r:far?.8:.62},pins:{b:1},tap:t<.5&&!far?[640,YS+.4+(1-dn)*70-(t<0?ss(-.1,0,t)*2.5:0)]:null,dots:t>0?ringsString(t,{s:far?2.6:1.7,reach:far?58:55,v:62,lam:20,life:2.6,a:far?.75:.9,planes:far?[400,520,640,760,880]:[440,540,640,740,840]}):null,bg:[.5,.62,.45,.4],L:{size:far?420:330}}} }
  { const c=cut(4),e=cut(5),land=say(4,'the soundboard'),tp=land+.12;
    const cm=cam([[c,{t:[760,140,-20],w:760,yaw:34,pitch:23,sy:.42,ap:3}],[land,{t:[1130,120,-60],w:1500,yaw:36,pitch:31,sy:.40,ap:4}],[e,{t:[1190,170,-60],w:1720,yaw:31,pitch:27,sy:.44,ap:4}]]);
    S[4]=T=>{const u=out(c+.15,land,T),t=T-tp,d=t<0?ss(-.4,0,t):1-ss(0,.4,t);return{cam:cm(T),str:{amp:t>0?14*Math.exp(-t/2.5):0,r:1.7,xb:1000},pins:{b:u<.02?1:0},board:{off:[0,-(1-u)*620,0],field:t>0?flex(t,24):null,st:{or:1-ss(land+.5,e+.3,T)}},tap:Math.abs(t)<.45?[600,YS+1+(1-d)*220,3.2]:null,dots:t>.02?ringsBoard(t,{}):null,name:['soundboard',ss(land-.1,land+.15,T)],bg:[.5,.66,.5,.45],L:{size:1500,at:[1200,120,0]}}} }
  { const c=cut(5),e=cut(6),slow=say(5,'slow'),thud=say(5,'thud');const cm=cam([[c,{t:[640,166,0],w:120,yaw:30,pitch:7,sy:.47,ap:1}],[thud,{t:[640,155,0],w:92,yaw:36,pitch:10,sy:.47,ap:.8}],[e,{t:[640,153,0],w:86,yaw:39,pitch:11,sy:.47,ap:.8}]]);
    const py=pchip([[c,44],[c+.45,14],[slow+.4,0],[thud,-13.5],[thud+.25,-14.2],[e,-14.2]]);
    S[5]=T=>{const y=py(T),t=T-thud;return{cam:cm(T),str:{amp:t>0?.8*Math.exp(-t/.13):0,y:kink(640,Math.min(0,y)),r:.75},pins:{},pad:[640,YS+y+.6,-.06],board:{field:t>0?flex(t,1.2,24,.25):null,st:{dim:.75}},bg:[.5,.62,.4,.45],L:{size:230}}} }
  // ---- key, hammer ----
  const base6={all,key:{show:1},capstan:{show:1},whippen:{show:1},post:{show:1},hammer:{show:1},hflange:{show:1}};
  { const c=cut(6),e=cut(7),see=say(6,'a seesaw'),thr=say(6,'throwing'),five=say(6,'five'),fas=say(6,'faster'),fin=say(6,'finger');
    const hamIn=thr+.02,go=say(6,'hammer')+.1;
    const rock=pchip([[c,.05],[see+.05,.05],[see+.42,.0875],[thr-.02,.05]]),tm=pchip([[thr,.05],[go,.052],[five,.076],[fas+.12,.0885],[fin,.0900],[e,.0925]]);
    const cm=cam([[c,{t:[172,-4,0],w:300,yaw:54,pitch:27,sy:.43,fov:38}],[thr,{t:[166,34,0],w:306,yaw:56,pitch:20,sy:.43,fov:38}],[five,{t:[168,56,0],w:300,yaw:56,pitch:14,sy:.42,fov:38}],[fas+.1,{t:[170,58,0],w:296,yaw:55,pitch:13,sy:.42,fov:38}],[fin+.05,{t:[384,120,0],w:175,yaw:20,pitch:5,sy:.43}],[e,{t:[392,128,0],w:150,yaw:18,pitch:3,sy:.43}]]);
    const path=(pt,body,t1,z,w,a)=>{const pts=[];for(let i=0;i<=40;i++){const t=lerp(.052,t1,i/40),v=new TH.Vector3(pt[0],pt[1],0).applyMatrix4(bodies(M,at('stuck',t))[body]);pts.push([v.x,v.y])}return{pts,z,w,a}};
    S[6]=T=>{const kin=out(c-.12,c+.42,T),h=ss(thr-.45,hamIn+.3,T),wh=ss(thr-.6,hamIn+.05,T),t1=T<thr?rock(T):tm(T),q=at('stuck',t1);const ok=1-ss(thr-.2,thr+.3,T),oh=1-ss(e-.5,e-.1,T);const a=T>go?ss(.055,.066,t1)*.85:0;
      return{cam:cm(T),q,hero:{all,key:{show:1,or:ok},front_rail:{or:0},balance_rail:{or:0},back_rail:{or:0},front_rail_felt:{or:0},back_rail_felt:{or:0},balance_felt:{or:0},key:{show:1,or:ok*.9,off:[0,(1-kin)*190,0],rot:0},
          capstan:{show:wh>0,off:[0,(1-wh)*260,0]},whippen:{show:wh>0,off:[0,(1-wh)*300,0],or:0},post:{show:wh>0,off:[0,(1-wh)*300,0]},hflange:{show:wh>0,off:[0,(1-h)*340,0]},hammer:{show:h>0,off:[0,(1-h)*340,0],or:oh}},
        str:{amp:0,r:.75,dim:ss(thr,go,T)*.9+.1},pins:{dim:.6},trails:a>0?[path([-5,0],'key',t1,0,9,a),path([436,104],'hammer',t1,0,9,a)]:null,
        pad:T>thr-.3?[12,-q.key_dip+.3+(1-out(thr-.3,go-.02,T))*170,0]:null,name:T<thr-.05?['key',ss(see-.1,see+.1,T)]:['hammer',ss(go-.15,go+.05,T)*(1-ss(e-.3,e-.1,T))],bg:[.5,.6,.45,.5],L:{size:420,at:[230,40,0]},floor:null}} }
  { const c=cut(7),e=cut(8),sh=say(7,'shoving'),jam=say(7,'jams'),ch=say(7,'chokes');const tm=pchip([[c,.0885],[sh,.0915],[jam,.0938],[ch,.145],[e,.45]]);
    const cm=cam([[c,{t:[400,140,0],w:150,yaw:38,pitch:-7,sy:.45,ap:.9}],[jam,{t:[412,155,0],w:74,yaw:30,pitch:-3,sy:.45,ap:.5}],[e,{t:[413,156,0],w:58,yaw:20,pitch:1,sy:.45,ap:.45}]]);
    S[7]=T=>{const q=at('stuck',tm(T)),j=ss(jam-.05,jam+.35,T),a=ss(jam-.03,jam+.05,T)*(1-ss(ch-.15,ch+.35,T));return{cam:cm(T),q,hero:{...base6,post:{show:1,glow:.35*ss(sh-.2,sh+.2,T)}},hamX:j*.018,str:{amp:3.4*a,env:x=>Math.sqrt(Math.max(0,Math.sin(Math.PI*(x-XA)/(XB-XA))))*(1-.93*j*Math.exp(-Math.pow((x-413)/26,2))),y:bend(q,j*.018,.35+.5*j),r:.62},pins:{dim:.7},bg:[.52,.62,.36,1],L:{size:190}}} }
  // ---- jack and let-off ----
  { const c=cut(8),e=cut(9),L=say(8,'an l'),jk=say(8,'the jack');const tm=pchip([[c,.02],[jk+.05,.05],[e,.071]]);
    const cm=cam([[c,{t:[290,74,0],w:185,yaw:30,pitch:-8,sy:.42}],[jk,{t:[284,72,0],w:150,yaw:24,pitch:-5,sy:.42}],[e,{t:[282,74,0],w:140,yaw:18,pitch:-2,sy:.42}]]);
    S[8]=T=>{const q=at('letoff_nolever',tm(T)),o=ss(c-.05,c+.5,T),u=ss(c+.25,jk+.02,T);return{cam:cm(T),q,hero:{...base6,all:{show:0,dim:.72},post:{show:o<1,off:[0,-o*40,o*170]},jack:{show:u>0,or:1,off:[-(1-u)*120,(1-u)*4,0]}},str:{amp:0,dim:.85},pins:{dim:.6},name:['jack',ss(jk-.05,jk+.15,T)],bg:[.45,.6,.42,.6],L:{size:260}}} }
  const base9={...base6,post:{show:0},jack:{show:1},button:{show:1}};
  { const c=cut(9),e=cut(10),hit=say(9,'hits'),sl=say(9,'slips');const tm=pchip([[c,.072],[hit,.0895],[sl,.0925],[e-.35,.0968],[e,.0982]]);
    const cm=cam([[c,{t:[272,74,0],w:98,yaw:16,pitch:4,sy:.43,ap:.5}],[hit,{t:[266,76,0],w:92,yaw:12,pitch:5,sy:.43,ap:.45}],[sl,{t:[276,82,0],w:86,yaw:10,pitch:5,sy:.43,ap:.45}],[e,{t:[286,92,0],w:72,yaw:7,pitch:4,sy:.43,ap:.4}]]);
    S[9]=T=>{const q=at('letoff_nolever',tm(T)),u=out(c-.1,c+.65,T);return{cam:cm(T),q,hero:{...base9,all:{show:0,dim:.8},letoff_rail:{or:0},letoff_screw:{or:0},jack:{show:1,glow:.15*(1-ss(sl+.4,e,T))},button:{show:1,or:1-ss(sl,e,T),off:[0,(1-u)*70,0]}},str:{amp:0,dim:.85},pins:{dim:.6},bg:[.45,.62,.4,.7],L:{size:170}}} }
  { const c=cut(10),e=cut(11),al=say(10,'alone'),hit=al+.42;const tm=pchip([[c,.0928],[al-.1,.0932],[hit,.0940],[hit+.35,.0965],[e,.113]]);
    const cm=cam([[c,{t:[352,126,0],w:150,yaw:44,pitch:-3,sy:.45,ap:.5}],[c+.9,{t:[356,130,0],w:140,yaw:42,pitch:-2,sy:.45,ap:.5}],[al,{t:[410,158,0],w:52,yaw:24,pitch:0,sy:.45,ap:.3}],[hit+.2,{t:[412,158,0],w:50,yaw:20,pitch:0,sy:.45,ap:.3}],[e,{t:[430,154,0],w:120,yaw:16,pitch:4,sy:.42,ap:.6}]]);
    S[10]=T=>{const q=at('letoff_nolever',tm(T)),r=ss(hit,hit+.12,T);return{cam:cm(T),q,hero:{...base9,hammer:{show:1,glow:.22*(1-ss(hit,hit+.4,T))}},str:{amp:3.6*r*Math.exp(-Math.max(0,T-hit)/6),r:.6,y:bend(q)},pins:{dim:.7},lamps:[tip(q,3.2*(1-r)),[...jackGap(q,2.6*(1-ss(al-.3,al,T)))]],dots:r>0?ringsString(T-hit,{s:1.5,reach:75,v:42,lam:15,a:.6}):null,bg:[.52,.6,.34,1.15],L:{size:180}}} }
  { const c=cut(11),e=cut(12),no=say(11,'nothing'),cu=say(11,'the jack');const n='no_repeat_nocheck_early';const tm=pchip([[c,.150],[c+.45,.205],[c+.62,.30],[no+.15,.345],[cu,.40]]),t2=pchip([[cu,.29],[lerp(cu,e,.35),.318],[lerp(cu,e,.7),.338],[e,.352]]);
    const cA=cam([[c,{t:[146,40,0],w:256,yaw:60,pitch:19,sy:.45,fov:44}],[cu,{t:[152,44,0],w:246,yaw:58,pitch:16,sy:.45,fov:44}]]),cB=cam([[cu,{t:[290,92,0],w:80,yaw:14,pitch:10,sy:.43,ap:.45}],[e,{t:[290,93,0],w:58,yaw:8,pitch:8,sy:.43,ap:.35}]]);
    S[11]=T=>{const f=T>=cu,q=at(n,f?t2(T):tm(T));const push=ss(c+.5,c+.75,T);return{cam:(f?cB:cA)(T),q,hero:{...base9,all:{show:0,dim:f?.75:1},jack:{show:1,glow:f?.42:.15,dim:1},hammer:{show:1}},str:{amp:0,r:f?.6:.8},pins:{dim:.7},pad:f?null:[12,-q.key_dip+(T<c+.5?ss(c+.1,c+.4,T)*0:0),.0],bg:[.5,.6,.42,f?.8:.55],L:{size:f?150:400}}} }
  { const c=cut(12),e=cut(13),hold=say(12,'holds'),slip=say(12,'slips'),un=say(12,'under');const tm=pchip([[c,.145],[hold,.150],[slip-.35,.203],[slip+.25,.2145],[un+.1,.232],[un+.3,.29],[e-.12,.3335],[e,.339]]);
    const cm=cam([[c,{t:[312,86,0],w:190,yaw:-40,pitch:18,sy:.43}],[hold,{t:[314,88,0],w:165,yaw:-34,pitch:14,sy:.43}],[slip,{t:[300,92,0],w:100,yaw:-26,pitch:9,sy:.43,ap:.6}],[un+.15,{t:[300,93,0],w:92,yaw:-20,pitch:7,sy:.43,ap:.55}],[e,{t:[345,112,0],w:160,yaw:-22,pitch:4,sy:.43}]]);
    S[12]=T=>{const q=at('repeat_nocheck',tm(T)),u=ss(c-.05,hold-.1,T),o=1-ss(un+.1,e-.1,T);return{cam:cm(T),q,hero:{...base9,all:{show:0,dim:.78},lever:{show:1,or:o,off:[0,(1-u)*22,-(1-u)*190]},lever_near:{ghost:.86*ss(slip-.75,slip-.3,T)*(1-ss(un+.2,un+.45,T))},drop_screw:{or:0,off:[0,(1-u)*60,0]},jack:{show:1,dim:1.15,glow:.4*ss(slip-.4,slip,T)*(1-ss(un+.3,e,T))}},str:{amp:2*ss(e-.12,e-.02,T)},pins:{dim:.6},name:['repetition lever',ss(hold-.5,hold-.3,T)*(1-ss(un+.2,un+.4,T))],bg:[.5,.6,.42,.6],L:{size:230,key:[.35,1,.75]}}} }
  { const c=cut(13),e=cut(14),kick=say(13,'can kick'),hits=say(13,'hits'),tw=say(13,'twice');const h1=c+.42,h2=tw+.12;const tm=pchip([[c,.089],[h1,.0938],[kick,.128],[kick+.25,.146],[hits,.2085],[h2,.2313],[e,.262]]);
    const cm=cam([[c,{t:[362,118,0],w:180,yaw:30,pitch:-11,sy:.42}],[kick,{t:[352,112,0],w:192,yaw:24,pitch:-8,sy:.42}],[h2,{t:[396,146,0],w:98,yaw:17,pitch:-5,sy:.44}],[e,{t:[398,146,0],w:94,yaw:14,pitch:-4,sy:.44}]]);
    S[13]=T=>{const q=at('letoff',tm(T)),a=ss(h1,h1+.08,T)*1.8*Math.exp(-Math.max(0,T-h1)/3)+ss(h2-.02,h2+.05,T)*3.2*Math.exp(-Math.max(0,T-h2)/2);const g=ss(kick-.1,kick+.2,T)*(1-ss(h2,e,T));return{cam:cm(T),q,hero:{...base9,lever:{show:1,glow:.5*g},spring:{glow:g}},str:{amp:a,y:bend(q)},pins:{dim:.7},dots:T>h2?ringsString(T-h2,{s:2,reach:110,v:140,lam:34,a:.85}):T>h1?ringsString(T-h1,{s:1.8,reach:80,v:110,lam:34,a:.5,life:.6}):null,bg:[.55,.62,.42,.8],L:{size:240}}} }
  const full={all:{show:1},post:{show:0},damper:{show:0}};
  { const c=cut(14),e=cut(15),blk=say(14,'block'),cat=say(14,'catches');const hit=cat-.28,ck=cat+.12;const tm=pchip([[c,.082],[hit,.0938],[ck,.1035],[ck+.5,.113],[e,.3]]);
    const cm=cam([[c,{t:[418,82,0],w:130,yaw:-46,pitch:12,sy:.42}],[cat,{t:[417,84,0],w:108,yaw:-36,pitch:8,sy:.46,ap:.6}],[e,{t:[416,84,0],w:90,yaw:-28,pitch:6,sy:.47,ap:.5}]]);
    S[14]=T=>{const q=at('caught',tm(T)),u=ss(c-.1,blk-.02,T);return{cam:cm(T),q,hero:{...full,all:{show:1,dim:.8},check:{or:1-ss(e-.3,e,T),off:[(1-u)*110,(1-u)*30,0]},back_check_leather:{or:0},hammer:{dim:1}},str:{amp:1.6*ss(hit,hit+.1,T)},pins:{dim:.6},name:['back check',ss(cat-.05,cat+.2,T)],bg:[.45,.6,.42,.75],L:{size:200,key:[.45,1,.75]}}} }
  { const c=cut(15),e=cut(16),wn=say(15,'won');const tm=pchip([[c,.553],[c+.3,.575],[wn-.2,.70],[e,.94]]);
    const cm=cam([[c,{t:[480,140,0],w:320,yaw:57,pitch:16,sy:.5,ap:2}],[e,{t:[570,150,0],w:380,yaw:50,pitch:20,sy:.49,ap:2}]]);
    S[15]=T=>{const q=at('full',tm(T)),t=T-c+1.2;return{cam:cm(T),q,hero:{...full,all:{show:1,dim:.85}},str:{amp:7*Math.exp(-(T-c)/9),r:1},pins:{dim:.8},board:{field:flex(((T-c)%60)+.4,2.4,19,60),st:{dim:.38}},dots:ringsBoard(t,{c:[900,130,-10],v:330,lam:170,rad:560,s:4.6,a:.95,life:30,n:420}),bg:[.5,.66,.45,.5],L:{size:480}}} }
  { const c=cut(16),e=cut(17),fe=say(16,'felt'),dr=say(16,'drops');const land=say(16,'on')+.12;const tm=pchip([[c,.558],[dr,.585],[land,.6218],[land+.35,.64],[e,.70]]);
    const cm=cam([[c,{t:[452,170,0],w:118,yaw:40,pitch:9,sy:.44,ap:.9}],[land,{t:[454,166,0],w:88,yaw:32,pitch:7,sy:.45,ap:.7}],[e,{t:[455,165,0],w:78,yaw:27,pitch:6,sy:.45,ap:.6}]]);
    S[16]=T=>{const q=at('full',tm(T)),u=out(c-.1,dr+.05,T),a=1-ss(land-.02,land+.4,T);return{cam:cm(T),q,hero:{all:{show:1,dim:.75},post:{show:0},damper:{show:1,or:1-ss(land+.4,e,T),off:[0,(1-u)*95,0]}},str:{amp:4.6*a,r:.62,env:x=>Math.sqrt(Math.max(0,Math.sin(Math.PI*(x-XA)/(XB-XA))))},pins:{dim:.7},board:{st:{dim:.38}},dots:T<land+.5?ringsString(T-c+1,{s:1.7,reach:90,v:70,lam:26,a:.7*a}):null,name:['damper',ss(fe,fe+.25,T)],bg:[.55,.64,.4,.8],L:{size:190}}} }
  { // one clean stroke, then the whole instrument, then back into the first picture
    const c=cut(17),r=b[16].end,n8=cut(18),e=END,th=say(17,'throw'),lt=say(17,'let go'),ca=say(17,'catch'),rs=say(17,'reset'),hu=say(17,'hush');
    const tm=pchip([[c,.062],[th,.083],[lt,.0928],[lt+.16,.094],[ca+.05,.1035],[ca+.2,.12],[rs-.12,.556],[rs+.08,.61],[hu+.03,.622],[hu+.3,.66],[hu+.8,.80]]),tb=pchip([[n8,.052],[lerp(n8,e,.55),.080],[e,.0920]]);
    const g=(a,x,T)=>ss(a-.08,a+.08,T)*(1-ss(x,x+.3,T));
    const wide={t:[930,160,40],w:2480,yaw:32,pitch:21,sy:.47,ap:3,fov:27},start={t:[352,95,0],w:222,yaw:24,pitch:7,sy:.43,ap:.8,fov:28};
    const cm=cam([[c,start],[r,{...start,w:204,yaw:29,t:[358,98,0]}],[r+.75,{t:[380,120,0],w:560,yaw:31,pitch:15,sy:.43,ap:1.5}],[lerp(r,n8,.78),wide],[n8+.1,{...wide,w:2380,yaw:35}],[lerp(n8,e,.58),{t:[420,140,0],w:480,yaw:39,pitch:10,sy:.44,ap:1.4,fov:32}],[lerp(n8,e,.84),{...hookCam,w:158,pitch:4.2,t:[401,142,0]}],[e-.02,hookCam],[e,hookCam]]);
    const build=T=>T<n8?0:1;
    S[17]=S[18]=T=>{const I=T>=n8,q=at('full',I?tb(T):tm(T)),x=I?0:1;
      const open=I?1-ss(n8+.05,n8+1.0,T):ss(r+.1,r+1.55,T); // front half of the row
      const vis=i=>{if(i<HERO)return{show:T>r-.02||I,off:I?null:[0,-(1-ss(r-.02+(HERO-i)*.008,r+.55+(HERO-i)*.008,T))*330,0]};const d=(i-HERO)/48,k=I?1-ss(n8+.05+(1-d)*.35,n8+.75+(1-d)*.35,T):ss(r+.3+d*.5,r+1.1+d*.5,T);return{show:k>0,off:[0,-(1-k)*300,0]}};
      const cs=I?1-ss(n8+.0,n8+.75,T):ss(r+.55,r+1.75,T),ld=I?1-ss(n8,n8+.6,T):ss(r+1.1,r+2.2,T);
      const bd=I?1-ss(n8+.1,n8+.95,T):ss(r+.2,r+1.2,T);const w=I?60:T;
      return{shutter:.16,cam:cm(T),q,hero:{all:{show:1},post:{show:0},hammer:{glow:.8*g(th,lt,T)*x},jack:{glow:1*g(lt,ca-.05,T)*x},check:{glow:1*g(ca,rs-.05,T)*x},lever:{glow:1*g(rs,hu-.02,T)*x},damper:{glow:1*g(hu,hu+.25,T)*x}},
        str:{amp:x*3*ss(lt+.14,lt+.2,T)*(1-ss(hu,hu+.3,T)),r:.6,y:bend(q)},pins:{dim:1,a:cs>.6||(I&&T>n8+.8)?0:1},
        lamps:I?[tip(q,3.4*ss(e-.7,e-.1,T))]:null,
        row:T>r-.02?{pose:wave(T),vis,dim:I?lerp(1,.42,ss(n8+.6,e,T)):1,sr:lerp(.5,1.5,open)}:null,
        board:bd>0?{off:[0,-(1-bd)*900,0],st:{}}:null,case:cs>0?{low:-(1-cs)*1300,top:(1-cs)*1300,plate:-(1-bd)*900,lid:.70*ld,lidOff:(1-ld)*900}:null,
        dots:bd>.9&&open>.95?ringsBoard(T-r-1,{v:700,lam:260,rad:1700,s:11,a:.5,c:[1100,170,-100]}):null,floor:cs>.02?[900,-658,40,3000]:null,
        bg:I?[lerp(.5,.58,ss(n8,e,T)),lerp(.62,.56,ss(n8,e,T)),lerp(.5,.34,ss(n8,e,T)),lerp(.55,1.5,ss(n8,e,T))]:[.5,.62,lerp(.45,.55,open),lerp(.6,1.05,open)],
        L:{size:lerp(300,2100,ss(.1,.7,cs)),at:cs>.1?[930,100,40]:undefined}}} }
  return T=>{let n=1;while(n<18&&T>=cut(n+1))n++;return S[n](T)}}
