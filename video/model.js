// Geometry: one detailed action ("hero"), an instanced row of simple ones, the piano around them. Units mm; x to the back, y up, z to the player's right.
import * as T from 'three';
import {toCreasedNormals,mergeGeometries} from 'jsm/utils/BufferGeometryUtils.js';
import {rng,cl,lerp,ss} from './util.js';
export const P=13.708,HERO=39,YS=159.5,XA=335,XB=955;           // key pitch, hero index (C4), string height, string ends
export const ORANGE=new T.Color(0xFFBA6E),ORG=new T.Color(.86,.34,.075);
// ---------- textures ----------
function noise1(r,n){const a=Array.from({length:n},()=>r());return x=>{const i=Math.floor(x),f=x-i,u=f*f*(3-2*f);return lerp(a[((i%n)+n)%n],a[(((i+1)%n)+n)%n],u)}}
function woodTex(seed,ring,fine){ // u runs along the grain; tileable enough at these scales
  const W=1024,H=512,c=document.createElement('canvas');c.width=W;c.height=H;const g=c.getContext('2d'),im=g.createImageData(W,H),r=rng(seed);
  const wob=noise1(r,8),wob2=noise1(r,16),fib=Array.from({length:64},()=>noise1(r,32)),tone=noise1(r,128),ph=r()*9;
  for(let y=0;y<H;y++)for(let x=0;x<W;x++){
    const v=y/H*ring+(wob(x/W*8)-.5)*.34+(wob2(x/W*16+y/H*3)-.5)*.09+ph,s=v-Math.floor(v),late=Math.pow(s,5);
    const f=fib[y%64](x/W*32+y*.37)*.5+fib[(y*7+13)%64](x/W*32*1.0+y*1.7)*.5;
    let k=1-.17*late-.10*(1-tone(y/H*128))-fine*(1-f)*.34;const i=(y*W+x)*4;im.data[i]=255*cl(k);im.data[i+1]=255*cl(k*.985-.02*late);im.data[i+2]=255*cl(k*.96-.05*late);im.data[i+3]=255}
  g.putImageData(im,0,0);const t=new T.CanvasTexture(c);t.wrapS=t.wrapT=T.RepeatWrapping;t.colorSpace=T.SRGBColorSpace;t.anisotropy=2;t.generateMipmaps=true;return t}
function feltTex(){const N=256,c=document.createElement('canvas');c.width=c.height=N;const g=c.getContext('2d'),r=rng(5);g.fillStyle='#808080';g.fillRect(0,0,N,N);
  for(let i=0;i<5200;i++){const x=r()*N,y=r()*N,a=r()*6.3,l=4+r()*13,b=Math.floor(70+r()*130);g.strokeStyle=`rgba(${b},${b},${b},.4)`;g.lineWidth=.6+r()*.9;for(const ox of[-N,0,N])for(const oy of[-N,0,N]){if(x+ox<-20||x+ox>N+20||y+oy<-20||y+oy>N+20)continue;g.beginPath();g.moveTo(x+ox,y+oy);g.quadraticCurveTo(x+ox+Math.cos(a)*l*.5+r()*3,y+oy+Math.sin(a)*l*.5,x+ox+Math.cos(a+.6)*l,y+oy+Math.sin(a+.6)*l);g.stroke()}}
  const t=new T.CanvasTexture(c);t.wrapS=t.wrapT=T.RepeatWrapping;return t}
export const tex={maple:woodTex(3,13,.42),spruce:woodTex(11,34,.3),felt:feltTex()};
// ---------- materials ----------
const S=(c,ro,me=0,o={})=>new T.MeshStandardMaterial({color:c,roughness:ro,metalness:me,...o});
export const MATS={
  maple:()=>S(0xe6c99c,.42,0,{map:tex.maple}),beech:()=>S(0xd9b487,.45,0,{map:tex.maple}),pear:()=>S(0x94664a,.4,0,{map:tex.maple}),
  spruce:()=>S(0xd9b67e,.72,0,{map:tex.spruce}),felt:()=>S(0xf1ece0,.96,0,{bumpMap:tex.felt,bumpScale:1.6}),red:()=>S(0x9c2f2a,.95,0,{bumpMap:tex.felt,bumpScale:1.2}),green:()=>S(0x3f6b4c,.95,0,{bumpMap:tex.felt,bumpScale:1.2}),
  leather:()=>S(0xb98d62,.85,0,{bumpMap:tex.felt,bumpScale:.6}),brass:()=>S(0xe3b556,.24,1),steel:()=>S(0xe6eaee,.3,1),rail:()=>S(0x3b332d,.5,0,{map:tex.maple}),
  lacquer:()=>S(0x0d0b0b,.22,0),satin:()=>S(0x0c0a0a,.62,0),ivory:()=>S(0xdcd6c9,.4,0),ebony:()=>S(0x121112,.28,0),gold:()=>S(0xa57c38,.52,.85),pad:()=>S(0x9fb2c2,.62,0),joint:()=>S(0x6d8093,.5,0),handle:()=>S(0xb06a35,.36,0,{map:tex.maple}),forged:()=>S(0x6d737b,.34,1),polish:()=>S(0xe9edf1,.13,1),floor:()=>S(0x1b1613,.55,0)};
// ---------- geometry helpers ----------
const uvPlanar=(g,ax,sc)=>{ // texture u along part axis ax (radians in xy), v across or depth
  const p=g.attributes.position,n=g.attributes.normal,u=new Float32Array(p.count*2),c=Math.cos(ax),s=Math.sin(ax);
  for(let i=0;i<p.count;i++){const x=p.getX(i),y=p.getY(i),z=p.getZ(i),a=x*c+y*s,b=-x*s+y*c;u[2*i]=a/sc;u[2*i+1]=((Math.abs(n.getZ(i))>.6?b:z+b*.3+31)/(sc*.33))}
  g.setAttribute('uv',new T.BufferAttribute(u,2));return g};
const rdp=(p,e)=>{if(p.length<3)return p;let m=0,k=0;const[a,b]=[p[0],p[p.length-1]],L=Math.hypot(b[0]-a[0],b[1]-a[1])||1e-9;for(let i=1;i<p.length-1;i++){const d=Math.hypot(b[0]-a[0],b[1]-a[1])<1e-6?Math.hypot(p[i][0]-a[0],p[i][1]-a[1]):Math.abs((b[0]-a[0])*(a[1]-p[i][1])-(a[0]-p[i][0])*(b[1]-a[1]))/L;if(d>m){m=d;k=i}}
  return m>e?[...rdp(p.slice(0,k+1),e).slice(0,-1),...rdp(p.slice(k),e)]:[a,b]};
const simp=(o,e)=>{const h=o.length>>1;return[...rdp(o.slice(0,h+1),e).slice(0,-1),...rdp([...o.slice(h),o[0]],e).slice(0,-1)]};
const clipX=(o,x0,keepLeft)=>{const r=[],f=q=>keepLeft?q[0]<=x0:q[0]>=x0;for(let i=0;i<o.length;i++){const a=o[i],b=o[(i+1)%o.length];if(f(a))r.push(a);if(f(a)!==f(b)){const t=(x0-a[0])/(b[0]-a[0]);r.push([x0,a[1]+t*(b[1]-a[1])])}}return r};
export function ext(o,th,bev=.8,seg=3,z=0,ax=0,sc=90,cr=.6){
  const s=new T.Shape(o.map(q=>new T.Vector2(q[0],q[1])));bev=Math.min(bev,th*.45);
  let g=new T.ExtrudeGeometry(s,{depth:th-2*bev,bevelEnabled:bev>0,bevelSize:bev,bevelThickness:bev,bevelOffset:-bev,bevelSegments:seg,curveSegments:6});
  g.translate(0,0,z-th/2+bev);g=toCreasedNormals(g,cr);return uvPlanar(g,ax,sc)}
export const box=(x0,x1,y0,y1,z0,z1,bev=1,ax=0,sc=90)=>ext([[x0,y0],[x1,y0],[x1,y1],[x0,y1]],z1-z0,bev,2,(z0+z1)/2,ax,sc);
const slabXZ=(pts,holes,y0,y1,bev=1.5,sc=300)=>{ // plate given by its top view
  const s=new T.Shape(pts.map(q=>new T.Vector2(q[0],-q[1])));for(const h of holes)s.holes.push(new T.Path(h.map(q=>new T.Vector2(q[0],-q[1]))));
  let g=new T.ExtrudeGeometry(s,{depth:y1-y0-2*bev,bevelSize:bev,bevelThickness:bev,bevelOffset:-bev,bevelSegments:2,curveSegments:4});g.translate(0,0,y0+bev);g.rotateX(-Math.PI/2);g=toCreasedNormals(g,.6);
  const p=g.attributes.position,u=new Float32Array(p.count*2);for(let i=0;i<p.count;i++){u[2*i]=p.getX(i)/sc;u[2*i+1]=(p.getZ(i)+p.getY(i)*.5)/(sc*.33)}g.setAttribute('uv',new T.BufferAttribute(u,2));return g};
const cylY=(x,y0,y1,r,z=0,n=20)=>{const g=new T.CylinderGeometry(r,r,y1-y0,n).toNonIndexed();g.translate(x,(y0+y1)/2,z);return g};
const rod=(a,b,r,n=12)=>{const d=new T.Vector3().subVectors(b,a),g=new T.CylinderGeometry(r,r,d.length(),n).toNonIndexed();g.applyQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0,1,0),d.normalize()));g.translate((a.x+b.x)/2,(a.y+b.y)/2,(a.z+b.z)/2);return g};
const V=(x,y,z=0)=>new T.Vector3(x,y,z);
const lathe=(o,cx,n=36)=>{const m=new Map();for(const[x,y]of o){const k=y.toFixed(2);m.set(k,Math.max(m.get(k)??0,x-cx))}const p=[...m].map(([k,r])=>new T.Vector2(Math.max(r,.01),+k)).sort((a,b)=>a.y-b.y);p.unshift(new T.Vector2(.001,p[0].y));p.push(new T.Vector2(.001,p[p.length-1].y));const g=toCreasedNormals(new T.LatheGeometry(p,n),.6);g.translate(cx,0,0);return g};
// ---------- keys ----------
const HEAD={0:0,2:1,4:2,5:3,7:4,9:5,11:6};
export const keyInfo=i=>{const m=21+i,pc=m%12,z=(i-HERO)*P,oct=z-pc*P-P/2;return{pc,z,black:!(pc in HEAD),hz:pc in HEAD?oct+HEAD[pc]*23.5+11.75-z:0}};
function keyGeos(M,pc,lod){ // geometries of one key around z=0 (its tail); returns {wood,top}
  const o=lod?simp(M.parts.key.outline,.5):M.parts.key.outline,bl=!(pc in HEAD),B=lod?.5:.8,n=lod?1:3;
  if(bl)return{wood:ext(clipX(o,52,false),12.6,B,n),top:ext([[52,-1],[52,3],[57,11.2],[60,12],[146,12],[148,10.5],[148,-1]],9.6,1.4,lod?1:4)};
  const hz=keyInfo(HERO+pc).hz,w=22.4,wood=mergeGeometries([ext(clipX(o,49.5,false),12.4,B,n),box(.6,50,-22,-2,hz-w/2+.4,hz+w/2-.4,.5)]);
  const a=hz-w/2,b=hz+w/2,t0=Math.max(a,-6.3),t1=Math.min(b,6.3); // plastic cover: wide head, narrow tail
  const cov=slabXZ([[-1.6,a],[50,a],[50,t0],[150,t0],[150,t1],[50,t1],[50,b],[-1.6,b]],[],-2.6,.2,.6);
  const front=box(-1.4,1,-19,-1,a+.2,b-.2,.5);return{wood,top:mergeGeometries([cov,front])}}
const FELT=M=>new T.CatmullRomCurve3(M.parts.hammer_felt.outline.map(q=>V(q[0],q[1])),true,'centripetal').getPoints(72).slice(0,-1).map(v=>[v.x,v.y]);
// ---------- the hero action ----------
export const GROUPS={key:['key','key_top','front_rail','front_rail_felt','balance_rail','balance_felt','balance_pin','back_rail','back_rail_felt'],
  capstan:['capstan'],whippen:['whippen','whippen_flange','whippen_rail'],post:['post'],jack:['jack','jack_stop'],button:['letoff_button','letoff_rail','letoff_screw'],
  lever:['repetition_lever','lever_near','repetition_button','drop_screw'],hammer:['hammer_shank','hammer_knuckle','hammer_head','hammer_felt','hammer_under','hammer_core'],hflange:['hammer_flange','hammer_rail','hammer_rest'],
  check:['back_check','back_check_leather','back_check_wire'],damper:['damper_wire','damper_foot','damper_felt','damper_head']};
const WOOD=new Set(['maple','beech','pear','leather','ivory']),GREY=new T.Color();
export class Hero{
  constructor(M){this.M=M;this.g=new T.Group();this.p={};const p=M.parts;for(const q of p.hammer_shank.outline)if(q[0]>400&&!q.long){q[0]+=4.7;q[1]-=1.63;q.long=1} // shank runs on into the head
    const mk=(k,g,m,b)=>{const o=new T.Mesh(g,MATS[m]());o.castShadow=o.receiveShadow=true;o.matrixAutoUpdate=false;o.userData={body:b,base:o.material.color.clone(),mat:m};this.p[k]=o;this.g.add(o)};
    const e=(k,m,o={})=>{const q=p[k];mk(k,ext(o.o||q.outline,o.th||q.thick,o.b??.9,o.s??3,o.z??0,o.ax||0,o.sc||90),m,q.body)};
    const kg=keyGeos(M,0,false);mk('key',kg.wood,'maple','key');mk('key_top',kg.top,'ivory','key');
    mk('capstan',lathe(p.capstan.outline,316),'brass','key');
    e('back_check','beech',{ax:1.2});e('back_check_leather','green',{b:.5,th:12.5});this.p.back_check_leather.geometry.translate(-.4,.13,0);const w=p.back_check_wire.outline;const mid=(a,b)=>V((a[0]+b[0])/2,(a[1]+b[1])/2);
    {const c=w.map(q=>V(...q)),lo=c.filter(v=>v.y<20),hi=c.filter(v=>v.y>=20);mk('back_check_wire',rod(lo[0].clone().add(lo[1]).multiplyScalar(.5),hi[0].clone().add(hi[1]).multiplyScalar(.5),1.25),'steel','key')}
    e('whippen','beech',{b:1});e('jack','pear',{b:.7,ax:1.3});e('jack_stop','red',{b:.6});
    mk('post',ext([[272.5,40],[281.7,40],[295.9,90.6],[295.5,91.7],[291,93.2],[290.1,92.6]],6,.7,3,0,1.3),'pear','whippen'); // straight pusher used before the jack is invented
    {const o=p.repetition_lever.outline,s=p.repetition_lever.slot;mk('repetition_lever',mergeGeometries([ext(o,2.6,.6,2,-4.7,-.34),ext(clipX(o,s[0][0],true),7.4,.3,1,0,-.34),ext(clipX(o,s[1][0],false),7.4,.3,1,0,-.34)]),'beech','repetition_lever');mk('lever_near',mergeGeometries([ext(clipX(o,s[0][0]-1.5,true),2.6,.35,2,4.7,-.34),ext(clipX(o,s[1][0]+1.5,false),2.6,.35,2,4.7,-.34)]),'beech','repetition_lever') /* near cheek cut away at the slot, so the jack tip is seen */}
    e('repetition_button','red',{b:.8});
    e('hammer_shank','maple',{b:2.2,s:4,ax:-.33});e('hammer_knuckle','leather',{b:.8});e('hammer_head','maple',{b:1.2,ax:1.2});mk('hammer_felt',ext(FELT(M),11.2,2,5),'felt','hammer');
    {const q=(w,l,t)=>[[411.8-.92*w,82+.391*w],[411.8+.92*w,82-.391*w],[411.8+.391*l+.92*t,82+.92*l-.391*t],[411.8+.391*(l+t*.8),82+.92*(l+t*.8)],[411.8+.391*l-.92*t,82+.92*l+.391*t]];mk('hammer_under',ext(q(6.6,20,2.2),11.5,.15,1),'red','hammer');mk('hammer_core',ext(q(5.2,16.5,1.4),11.9,.2,1,0,1.2),'maple','hammer')}
    for(const[k,m]of[['hammer_flange','beech'],['hammer_rail','rail'],['letoff_rail','rail'],['whippen_flange','beech'],['whippen_rail','rail'],['front_rail','rail'],['balance_rail','rail'],['back_rail','rail'],['front_rail_felt','red'],['back_rail_felt','red'],['balance_felt','red'],['letoff_button','red'],['hammer_rest','rail']])e(k,m,{b:1.1});
    mk('drop_screw',rod(V(271.5,106.6),V(271.5,117),2.2,18),'brass','fixed');mk('letoff_screw',rod(V(248.5,66),V(248.5,95),1.3),'brass','fixed');mk('balance_pin',rod(V(215,-26),V(215,8),1.8,16),'steel','fixed');
    mk('damper_wire',rod(V(455,4,3.4),V(455,170,3.4),1.1),'steel','damper');e('damper_foot','rail',{});e('damper_felt','felt',{b:1.2});e('damper_head','lacquer',{b:1.8,s:5});
    // springs: a coil and an arm, redrawn every frame
    this.sp=new T.Mesh(new T.BufferGeometry(),MATS.steel());this.sp.castShadow=true;this.sp.userData={base:this.sp.material.color.clone()};this.g.add(this.sp);
    this.grp={};for(const[k,l]of Object.entries(GROUPS))for(const n of l)this.grp[n]=k}
  // st: {part or group: {show, off:[x,y,z], or:0..1 orange, glow, dim}}, q: channel values, dim: default brightness
  set(q,st,hamX=0){const mute=Math.max(0,...Object.values(st).map(s=>s?.or||0));const B=bodies(this.M,q,hamX);this.B=B;const all=st.all||{};
    for(const[k,o]of Object.entries(this.p)){const s={show:1,or:0,glow:0,dim:1,...all,...(st[this.grp[k]]||{}),...(st[k]||{})};o.visible=s.show>0&&(s.fade===undefined||s.fade>this.lvl);if(!o.visible)continue;
      o.matrix.copy(B[o.userData.body]);if(s.off){const m=new T.Matrix4().makeTranslation(...s.off);if(s.rot)m.multiply(new T.Matrix4().makeRotationZ(s.rot));o.matrix.premultiply(m)}
      o.matrixWorldNeedsUpdate=true;tint(o,s);if(mute&&WOOD.has(o.userData.mat)){const k=mute*(1-s.or),c=o.material.color,l=.3*c.r+.59*c.g+.11*c.b;c.lerp(GREY.setRGB(l,l*.97,l*.93),.72*k).multiplyScalar(1-.45*k)}const g=(s.ghost||0)>0;if(o.material.transparent!==g){o.material.transparent=g;o.material.needsUpdate=true}o.material.opacity=1-(s.ghost||0);o.material.depthWrite=!g;o.castShadow=(s.ghost||0)<.5}
    const s={show:1,or:0,glow:0,dim:1,...all,...(st.lever||{}),...(st.spring||{})};this.sp.visible=s.show>0&&(s.fade===undefined||s.fade>this.lvl);if(this.sp.visible){this.spring(B,s.off);tint(this.sp,s)}}
  spring(B,off){const a=V(330,63,0),b=V(304.5,79.2,0),W=B.whippen,R=B.repetition_lever,pts=[];const c=V(324.8,62,7.2);
    for(let i=0;i<=40;i++){const t=i/40*Math.PI*2*3.6;pts.push(c.clone().add(V(Math.cos(t)*4.6,Math.sin(t)*4.6,-1.6+i/40*3.2)).applyMatrix4(W))}
    const e=b.clone().setZ(7.4).applyMatrix4(R),s=pts[pts.length-1];for(let i=1;i<=14;i++){const t=i/14,p=s.clone().lerp(e,t);p.y-=Math.sin(t*Math.PI)*5;pts.push(p)}
    if(off)pts.forEach(p=>p.add(V(...off)));this.sp.geometry.dispose();this.sp.geometry=new T.TubeGeometry(new T.CatmullRomCurve3(pts),110,.75,7)}}
export function tint(o,s){const m=o.material,b=o.userData.base;m.color.copy(b);if(s.or)m.color.lerp(ORG,s.or*.95);m.color.multiplyScalar(s.dim);
  if(m.map===undefined)return;const k=.10*(s.or||0)+.16*(s.glow||0);m.emissive.setRGB(k,k*.42,k*.09);if(s.glow)m.color.lerp(ORG,.6*Math.min(1,s.glow));if(b&&m.metalness>.5&&s.or)m.metalness=1-.0*s.or}
export function bodies(M,q,hamX=0){const c=(p,a)=>new T.Matrix4().makeTranslation(p[0],p[1],0).multiply(new T.Matrix4().makeRotationZ(a)).multiply(new T.Matrix4().makeTranslation(-p[0],-p[1],0)),K=M.contacts;
  const W=c(K.whippen_pivot,q.whippen_angle);return{fixed:new T.Matrix4(),key:c(K.balance,q.key_angle),whippen:W,jack:W.clone().multiply(c(K.jack_pivot,q.jack_angle)),repetition_lever:W.clone().multiply(c(K.lever_pivot,q.rep_angle)),hammer:c(K.hammer_pivot,q.hammer_angle+hamX),damper:new T.Matrix4().makeTranslation(0,q.damper_y,0)}}
// ---------- a plain carpenter's hammer: striking face at the origin looking down, handle towards -x ----------
export function clawHammer(){const g=new T.Group(),add=(geo,mat)=>{const o=new T.Mesh(geo,MATS[mat]());o.castShadow=o.receiveShadow=true;g.add(o)};
  const L=(p,n=48)=>toCreasedNormals(new T.LatheGeometry(p.map(q=>new T.Vector2(...q)),n),.5);
  add(L([[.01,0],[12.6,0],[14.2,1.1],[14.8,3],[14.8,14],[14,16.5]]),'polish');add(L([[14,16.5],[11.4,20],[10.6,27],[11.2,35],[11.2,46]]),'forged');
  add(ext([[-13.5,38],[13.5,38],[15.5,46],[15.5,78],[12,88],[-9,90],[-15.5,80],[-15.5,46]],25,3.2,5),'forged');
  const c=(o,b)=>new T.CatmullRomCurve3(o.map(q=>V(...q))).getPoints(18).map(v=>[v.x,v.y]);
  const top=c([[13,82],[8,101],[-7,117],[-31,127],[-53,128]]),low=c([[-54,125],[-34,117],[-18,103],[-12,82]]);
  for(const s of[-1,1]){const h=ext([...top,...low],8.6,1.8,4),p=h.attributes.position;for(let i=0;i<p.count;i++){const t=cl((p.getY(i)-84)/44+(-p.getX(i))/140);p.setZ(i,p.getZ(i)*(1-.25*t)+s*(5.0+3.6*t))}h.computeVertexNormals();add(toCreasedNormals(h,.6),'polish')}
  const prof=[[-17.5,.01],[-17,10],[-15,11.4],[16,11.4],[40,10.6],[110,10],[180,12.2],[250,14.4],[300,14.8],[322,16.2],[330,13],[333,.01]],hd=toCreasedNormals(new T.LatheGeometry(prof.map(([x,r])=>new T.Vector2(r,x)),44),.6);hd.rotateZ(Math.PI/2);hd.scale(1,1.12,.84);hd.translate(0,62,0);add(uvPlanar(hd,0,150),'handle');
  const inner=new T.Group();inner.add(...g.children.slice());inner.position.set(300,-62,0);const pivot=new T.Group();pivot.add(inner);pivot.position.set(-300,62,0);const outer=new T.Group();outer.add(pivot);outer.userData={pivot};return outer}
export function woodBlock(){const o=new T.Group(),b=new T.Mesh(box(-92,92,-92,0,-62,62,6,0,190),MATS.beech());b.castShadow=b.receiveShadow=true;o.add(b);return o}
// ---------- the row ----------
export const strLen=i=>i>=20?620*Math.pow(2,-(i-HERO)*.93/12):lerp(2010,1705,i/20);
export class Row{ // 88 simple actions, hero slot left empty
  constructor(M){this.M=M;this.g=new T.Group();this.im=[];const p=M.parts,L=(k,e=.7)=>simp(p[k].outline,e),x=(k,th,b=.6,ax=0)=>ext(L(k),th||p[k].thick,b,1,0,ax);
    const add=(geo,mat,body,pcs)=>{const o=new T.InstancedMesh(geo,MATS[mat](),88);o.castShadow=o.receiveShadow=true;o.frustumCulled=false;o.userData={body,pcs,base:o.material.color.clone()};this.im.push(o);this.g.add(o);return o};
    for(const pc of[0,2,4,5,7,9,11]){const g=keyGeos(M,pc,true);add(g.wood,'maple','key',[pc]);add(g.top,'ivory','key',[pc])}
    {const g=keyGeos(M,1,true);add(g.wood,'maple','key',[1,3,6,8,10]);add(g.top,'ebony','key',[1,3,6,8,10])}
    add(mergeGeometries([x('whippen',9),x('whippen_flange',11)]),'beech','whippen');add(x('jack',6,.5,1.3),'pear','jack');add(x('repetition_lever',11,.6,-.34),'beech','repetition_lever');
    add(mergeGeometries([x('hammer_shank',6,1.4,-.33),x('hammer_head',9.6,.9,1.2)]),'maple','hammer');add(ext(simp(FELT(M),.12),10.4,1.6,2),'felt','hammer');add(x('hammer_knuckle',9),'leather','hammer');
    add(x('back_check',10,.8,1.2),'beech','key');add(x('back_check_leather',10.4,.4).translate(-.4,.13,0),'green','key');add(rod(V(404,-2),V(420,51),1.2,6),'steel','key');add(lathe(L('capstan',.3),316,10),'brass','key');
    this.dmp=[add(rod(V(455,4,3.4),V(455,170,3.4),1,6),'steel','damper'),add(x('damper_felt',9.4,.8),'felt','damper'),add(ext(L('damper_head',.2),9.4,1.4,2),'lacquer','damper')];
    this.flange=add(mergeGeometries([x('hammer_flange',9.4),ext(L('letoff_button'),8.6,.7,1)]),'beech','fixed');
    this.str=new T.InstancedMesh(new T.CylinderGeometry(1,1,1,6).rotateZ(Math.PI/2).translate(.5,0,0),MATS.steel(),88);this.str.frustumCulled=false;this.str.userData={base:this.str.material.color.clone()};this.g.add(this.str)}
  // pose(i)->channels, vis(i)->{show,off:[x,y,z]}, sr = drawn string radius
  set(pose,vis,sr=.5,dim=1,lvl=0){const m=new T.Matrix4(),Z=new T.Matrix4().makeScale(0,0,0),cache=[];
    for(let i=0;i<88;i++){const v=i===HERO?null:vis(i);cache[i]=v&&v.show&&(v.fade===undefined||v.fade>lvl)?{B:bodies(this.M,pose(i)),k:keyInfo(i),v,rest:v.rest===undefined||v.rest>lvl}:null}
    for(const o of this.im){for(let i=0;i<88;i++){const c=cache[i];if(!c||(!c.rest&&o.userData.body!=='hammer')||(o.userData.pcs&&!o.userData.pcs.includes(c.k.pc))||(o.userData.body==='damper'&&i>66)){o.setMatrixAt(i,Z);continue}
        m.makeTranslation(c.v.off?.[0]||0,c.v.off?.[1]||0,c.k.z+(c.v.off?.[2]||0)).multiply(c.B[o.userData.body]);o.setMatrixAt(i,m)}o.instanceMatrix.needsUpdate=true;o.material.color.copy(o.userData.base).multiplyScalar(dim)}
    for(let i=0;i<88;i++){const c=cache[i];if(!c){this.str.setMatrixAt(i,Z);continue}const r=sr*(i<20?1.7:1);m.makeScale(strLen(i),r*(1+(c.v.vib||0)),r).setPosition(XA+(c.v.off?.[0]||0),YS+(c.v.off?.[1]||0),c.k.z+(c.v.off?.[2]||0));this.str.setMatrixAt(i,m)}
    this.str.instanceMatrix.needsUpdate=true;this.str.material.color.copy(this.str.userData.base).multiplyScalar(dim)}}
// ---------- soundboard, bridge, case ----------
const cr=(pts,n)=>new T.CatmullRomCurve3(pts.map(q=>V(q[0],0,q[1])),false,'centripetal').getPoints(n).map(v=>[v.x,v.z]);
const Z0=-600,Z1=722,XF=-62;
const curve=o=>cr([[640,Z1+o],[800,Z1-28+o],[1010,590+o*.9],[1210,400+o*.8],[1420,215+o*.8],[1700,75+o*.9],[2020,-20+o],[2300,-130+o*.8],[2430+o*.7,-290+o*.3],[2430+o*.7,-440-o*.2],[2330+o*.3,-560-o*.8],[2170,Z0-o]],70); // bent side, inner line pushed out by o
export const inner=()=>[...curve(0)],zmax=(()=>{const c=curve(-10);return x=>{if(x<=c[0][0])return c[0][1];for(let i=0;i<c.length-1;i++)if(c[i][0]<=x&&c[i+1][0]>x)return lerp(c[i][1],c[i+1][1],(x-c[i][0])/(c[i+1][0]-c[i][0]));return Z0+30}})();
const zminTail=x=>x<2160?Z0+10:lerp(Z0+10,-440,Math.pow((x-2160)/290,2));
export class Board{ // spruce sheet with ribs and a curved bridge; field(x,z) bends all of it
  constructor(){this.g=new T.Group();this.m={};const X0=490,X1=2425,nx=84,nz=52,pos=[],uv=[],idx=[],TH=11,Y=123;
    for(const s of[0,1])for(let i=0;i<=nx;i++)for(let j=0;j<=nz;j++){const x=lerp(X0,X1,i/nx),a=zminTail(x),b=Math.max(a+2,zmax(x)),z=lerp(a,b,j/nz);pos.push(x,Y-s*TH,z);uv.push((x*.72+z*.69)/520,(z*.72-x*.69)/210)}
    const n1=(nx+1)*(nz+1),at=(s,i,j)=>s*n1+i*(nz+1)+j;for(let i=0;i<nx;i++)for(let j=0;j<nz;j++){let a=at(0,i,j),b=at(0,i+1,j),c=at(0,i+1,j+1),d=at(0,i,j+1);idx.push(a,d,c,a,c,b);a+=n1;b+=n1;c+=n1;d+=n1;idx.push(a,c,d,a,b,c)}
    const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(pos,3));g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));g.setIndex(idx);g.computeVertexNormals();
    // edge band
    const ep=[],en=[],eu=[];const per=[];for(let i=0;i<=nx;i++)per.push([i,nz]);for(let j=nz;j>=0;j--)per.push([nx,j]);for(let i=nx;i>=0;i--)per.push([i,0]);for(let j=0;j<=nz;j++)per.push([0,j]);
    for(let k=0;k<per.length-1;k++){const A=at(0,...per[k])*3,C=at(0,...per[k+1])*3,p=[pos[A],pos[A+2]],q=[pos[C],pos[C+2]];const dx=q[0]-p[0],dz=q[1]-p[1],l=Math.hypot(dx,dz)||1,nn=[-dz/l,0,dx/l];const v=[[...p,Y],[...q,Y],[...q,Y-TH],[...p,Y],[...q,Y-TH],[...p,Y-TH]];for(const t of v){ep.push(t[0],t[2],t[1]);en.push(-nn[0],0,-nn[2]);eu.push((t[0]+t[1])/300,t[2]/90)}}
    const eg=new T.BufferGeometry();eg.setAttribute('position',new T.Float32BufferAttribute(ep,3));eg.setAttribute('normal',new T.Float32BufferAttribute(en,3));eg.setAttribute('uv',new T.Float32BufferAttribute(eu,2));
    const add=(k,geo,mat,ds)=>{const m=MATS[mat]();if(ds)m.side=T.DoubleSide;const o=new T.Mesh(geo,m);o.castShadow=o.receiveShadow=true;o.frustumCulled=false;o.userData={base:m.color.clone(),p0:geo.attributes.position.array.slice()};this.m[k]=o;this.g.add(o)};
    add('sheet',g,'spruce',true);add('edge',eg,'spruce',true);
    const rb=[];for(let k=0;k<11;k++){const x=600+k*165;let a=zminTail(x)+25,b=zmax(x)-25;if(b-a<60)continue;for(let s=0;s<14;s++)rb.push(box(x-11,x+11,Y-TH-22,Y-TH+1,lerp(a,b,s/14),lerp(a,b,(s+1)/14),0,1.57,200))}add('ribs',mergeGeometries(rb),'maple');
    const br=[],S=(i,o)=>[XA+strLen(i)+o,(i-HERO)*P],L=[],R=[];for(let i=20;i<=60;i+=2){L.push(S(i,-13));R.push(S(i,13))}add('bridge',slabXZ([...L,...R.reverse()],[],Y,YS-.8,2.5),'maple');
    this.Y=Y}
  set(field,off,st){for(const o of Object.values(this.m)){const a=o.geometry.attributes.position,p=o.userData.p0;if(field||o.userData.bent){for(let i=0;i<a.count;i++)a.array[3*i+1]=p[3*i+1]+(field?field(p[3*i],p[3*i+2]):0);a.needsUpdate=true;o.userData.bent=!!field;if(o===this.m.sheet)o.geometry.computeVertexNormals()}
      o.position.set(...(off||[0,0,0]));tint(o,{or:0,dim:1,glow:0,...st})}}}
export class Case{ // rim, plate, lid, legs, keyboard surround
  constructor(){this.g=new T.Group();this.low=new T.Group();this.plate=new T.Group();this.top=new T.Group();this.lid=new T.Group();this.g.add(this.low,this.plate,this.top,this.lid);
    const add=(G,geo,mat)=>{const o=new T.Mesh(geo,MATS[mat]());o.castShadow=o.receiveShadow=true;o.frustumCulled=false;o.userData={base:o.material.color.clone()};G.add(o);return o};
    const inC=curve(4),outC=curve(48),oL=[[168,Z1+48],...outC,[168,Z0-48]],iL=[[168,Z1+4],...inC,[168,Z0-4]];
    add(this.low,slabXZ([...oL,...iL.slice().reverse()],[],-125,205,4,500),'lacquer');
    // arms, keybed, slip, legs, lyre
    for(const[a,b]of[[Z1-44,Z1+48],[Z0-48,Z0+47]]){add(this.low,box(XF,172,-125,62,a,b,8),'satin');add(this.low,box(158,184,-22,204.6,a-4,b+2,3),'satin')};
    add(this.low,box(XF,500,-125,-58,Z0-46,Z1+46,4),'satin');add(this.low,box(XF,-20,-60,-8,Z0+44,Z1-42,4),'satin');
    const leg=(x,z)=>{const g=new T.CylinderGeometry(62,38,480,28);g.translate(x,-365,z);add(this.low,g,'lacquer');const c=new T.SphereGeometry(30,20,14);c.translate(x,-628,z);add(this.low,c,'brass')};leg(60,Z1-40);leg(60,Z0+40);leg(2080,-330);
    for(const z of[25,95])add(this.low,rod(V(420,-120,z),V(330,-560,z),13,16),'lacquer');add(this.low,box(270,430,-600,-555,-25,145,8),'satin');for(const z of[20,60,100])add(this.low,box(215,290,-585,-574,z-11,z+11,4),'brass');
    // iron frame: perimeter with openings, struts above the strings, pin block
    const hole=(z0,z1)=>{const x0=500,A=[],B=[];for(let k=0;k<=12;k++){const z=lerp(z0,z1,k/12);let x=2360;while(x>x0&&zmax(x)<z+42)x-=8;B.push([Math.min(x-70,2330),z])}return[[x0,z0],...B,[x0,z1]]};
    const zs=[-575,-355,-150,40,215,390,560],hs=[];for(let k=0;k<zs.length-1;k++){const h=hole(zs[k]+14,zs[k+1]-14);if(h[6][0]>560)hs.push(h.slice().reverse())}
    add(this.plate,slabXZ([[478,Z1-8],...curve(-4),[478,Z0+6]],hs,133,141,2),'gold');
    for(const z of zs.slice(1,6)){let x=2330;while(zmax(x)<z+20)x-=8;add(this.top,box(330,x-20,176,196,z-7,z+7,3),'gold')}
    add(this.top,box(196,346,163,172,Z0+8,Z1-8,2),'gold');add(this.top,box(327,342,150,164,Z0+8,Z1-8,1),'brass');
    const pin=new T.InstancedMesh(new T.CylinderGeometry(3,3,24,8),MATS.steel(),176),m=new T.Matrix4();for(let i=0;i<176;i++){const k=i>>1;pin.setMatrixAt(i,m.makeTranslation(222+(i%2)*46+(k%3)*13,184,(k-HERO)*P+(i%2)*4))}pin.frustumCulled=false;pin.castShadow=true;pin.userData={base:pin.material.color.clone()};this.top.add(pin);
    add(this.top,box(152,180,-20,164,Z0-30,Z1+30,3),'satin');add(this.top,box(149,154,6,12,Z0+48,Z1-46,1),'red');
    // lid, hinged on the bass side
    const piv=V(0,208,Z0-46);const l=slabXZ([[172,Z1+52],...curve(52),[172,Z0-46]],[],0,20,5,700);l.translate(0,0,-piv.z);add(this.lid,l,'lacquer');const f=slabXZ([[180,Z1+30],[600,Z1+30],[600,Z0-30],[180,Z0-30]],[],21,38,4,700);f.translate(0,0,-piv.z);add(this.lid,f,'lacquer');this.lid.position.copy(piv);
    this.prop=add(this.g,new T.CylinderGeometry(9,9,1,14).translate(0,.5,0),'lacquer')}
  set({low=0,top=0,plate=0,lid=.66,lidOff=0,show=1}){this.g.visible=show>0;if(!show)return;this.low.position.y=low;this.top.position.y=top;this.plate.position.y=plate;this.lid.rotation.x=-lid;this.lid.position.y=208+lidOff;
    this.low.visible=low>-1500;this.top.visible=top<1500;this.lid.visible=lidOff<1500;
    const L=1080,a=new T.Vector3(690,200,Z1+20),b=new T.Vector3(690,208+Math.sin(lid)*L+lidOff,Z0-46+Math.cos(lid)*L),d=b.clone().sub(a),n=d.length();this.prop.visible=lidOff<1&&lid>.3&&low>-1;this.prop.position.copy(a);this.prop.scale.set(1,n,1);this.prop.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),d.normalize())}}
