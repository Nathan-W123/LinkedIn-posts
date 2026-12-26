// Renders frame N: shots.js describes the scene at a time, this file draws it with jittered passes, tonemaps and adds the text.
import * as T from 'three';
import {halton,cl,lerp,ss,D2R} from './util.js';
import {clawHammer,woodBlock,box,Hero,Row,Board,Case,MATS,tint,XA,XB,YS,ORANGE} from './model.js';
import {makeShots} from './shots.js';
const W=1080,H=1920,Q=new URLSearchParams(location.search),scale=+(Q.get('scale')||1),w=Math.round(W*scale),h=Math.round(H*scale);
const [M,BE,CUE]=await Promise.all([['../src/out/motion.json'],['../audio/beats.json','../audio/out/beats.json'],['../audio/cue_times.json']].map(async l=>{for(const u of l){const r=await fetch(u);if(r.ok)return r.json()}throw Error('missing '+l)}));
await document.fonts.load('800 80px IX');
const gl=document.getElementById('gl'),R=new T.WebGLRenderer({canvas:gl,antialias:false,preserveDrawingBuffer:true});R.setPixelRatio(1);R.setSize(w,h,false);
R.shadowMap.enabled=true;R.shadowMap.type=T.PCFShadowMap;R.shadowMap.autoUpdate=false;R.toneMapping=T.NoToneMapping;R.outputColorSpace=T.LinearSRGBColorSpace;R.autoClear=false;
const S=new T.Scene(),cam=new T.PerspectiveCamera(30,W/H,5,20000);
{ // studio seen in reflections: a big warm softbox, a cool strip, dark warm walls
  const e=new T.Scene(),b=(c,i,p,s)=>{const m=new T.Mesh(new T.PlaneGeometry(...s),new T.MeshBasicMaterial({color:new T.Color(c).multiplyScalar(i),side:T.DoubleSide}));m.position.set(...p);m.lookAt(0,0,0);e.add(m)};
  const sky=new T.Mesh(new T.SphereGeometry(50,32,16),new T.ShaderMaterial({side:T.BackSide,vertexShader:'varying vec3 p;void main(){p=normalize(position);gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying vec3 p;void main(){float u=p.y*.5+.5;gl_FragColor=vec4(mix(vec3(.10,.075,.06),vec3(.34,.31,.29),smoothstep(.2,1.,u)),1.);}'}));e.add(sky);
  b(0xfff0dc,9,[-9,15,10],[13,9]);b(0xcfe0ff,8,[17,7,-9],[4,15]);b(0xffe6c8,2.2,[-16,2,4],[5,12]);b(0xffffff,3,[4,18,-4],[10,3]);
  const pm=new T.PMREMGenerator(R);S.environment=pm.fromScene(e,.02).texture;S.environmentIntensity=.62}
const key=new T.DirectionalLight(0xffeed8,2.6),dome=new T.DirectionalLight(0xf3ece6,1.0),rim=new T.DirectionalLight(0xbcd2ff,1.7),back=new T.DirectionalLight(0xffdcb0,.5);
for(const l of[key,dome]){l.castShadow=true;l.shadow.mapSize.set(1024,1024);l.shadow.bias=-.0006;l.shadow.normalBias=.35;l.shadow.radius=1.6}dome.shadow.mapSize.set(768,768);S.add(key,key.target,dome,dome.target,rim,rim.target,back,back.target);
// backdrop: soft warm gradient with a glow that sits behind the subject
const bg=new T.Mesh(new T.PlaneGeometry(2,2),new T.ShaderMaterial({depthTest:false,depthWrite:false,uniforms:{g:{value:new T.Vector4(.5,.6,.5,1)},b:{value:1}},vertexShader:'varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,1.,1.);}',
  fragmentShader:'varying vec2 v;uniform vec4 g;uniform float b;void main(){vec2 d=(v-g.xy)*vec2(1.,1.78);float r=exp(-dot(d,d)/(g.z*g.z));vec3 c=mix(vec3(.010,.0085,.008),vec3(.036,.031,.029),smoothstep(0.,1.,v.y))*b+vec3(.42,.31,.22)*r*.42*g.w;gl_FragColor=vec4(c,1.);}'}));bg.frustumCulled=false;bg.renderOrder=-10;S.add(bg);
const hero=new Hero(M),row=new Row(M),board=new Board(),kase=new Case();S.add(hero.g,row.g,board.g,kase.g);
// floor under the grand: a pool of light with contact shadows, and a dim mirror image of the case showing through it
const FY=-658,floor=new T.Mesh(new T.CircleGeometry(1,64).rotateX(-Math.PI/2),new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{k:{value:1}},vertexShader:'varying vec2 v;varying vec3 w;void main(){v=uv;w=(modelMatrix*vec4(position,1.)).xyz;gl_Position=projectionMatrix*viewMatrix*vec4(w,1.);}',
  fragmentShader:'varying vec2 v;varying vec3 w;uniform float k;float g(vec2 c,vec2 s){vec2 d=(w.xz-c)/s;return exp(-dot(d,d));}void main(){float r=length(v-.5)*2.;float sh=.72*g(vec2(1000.,40.),vec2(1150.,560.))+.9*(g(vec2(60.,682.),vec2(95.))+g(vec2(60.,-560.),vec2(95.))+g(vec2(2080.,-330.),vec2(95.)));gl_FragColor=vec4(vec3(.074,.060,.050)*(1.-min(.93,sh)),.84*k*smoothstep(1.,.15,r));}'}));floor.renderOrder=-5;S.add(floor);
const mirror=new T.Group(),mm=new T.MeshBasicMaterial({color:0x040303,side:T.DoubleSide});for(const o of kase.low.children)mirror.add(new T.Mesh(o.geometry,o.material.metalness>.5?o.material:mm));mirror.scale.y=-1;mirror.position.y=2*FY;S.add(mirror);
// ---------- string ----------
let curW=100;const NS=140,sg=new T.CylinderGeometry(1,1,1,14,NS,false).rotateZ(-Math.PI/2),sB=sg.attributes.position.array.slice();
const str=new T.Mesh(sg,MATS.steel());str.castShadow=str.receiveShadow=true;str.frustumCulled=false;str.userData={base:str.material.color.clone()};S.add(str);
const blurG=new T.PlaneGeometry(1,2,NS,1),blurM=new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,uniforms:{c:{value:new T.Color(1,.95,.88)},k:{value:1}},vertexShader:'attribute float a;varying float A;varying float u;void main(){A=a;u=uv.y*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader:'uniform vec3 c;uniform float k;varying float A,u;void main(){float q=min(1.,.55*A/sqrt(max(.03,1.-u*u*.985)))*smoothstep(1.,.93,abs(u));gl_FragColor=vec4(c*k,q);}'});
blurG.setAttribute('a',new T.BufferAttribute(new Float32Array((NS+1)*2),1));const blur=new T.Mesh(blurG,blurM);blur.frustumCulled=false;blur.renderOrder=5;S.add(blur);
function setString(s,ph){const on=s&&s.show!==0;str.visible=!!on;blur.visible=false;if(!on)return;const xa=s.xa??XA-6,xb=s.xb??1180,p=sg.attributes.position,r=Math.max(s.r||.55,.0026*curW)*(s.fat||1),z=s.z||0;
  const env=x=>x<XA||x>XB?0:s.amp*(s.env?s.env(x):Math.sin(Math.PI*(x-XA)/(XB-XA))),base=x=>YS+(s.y?s.y(x):0)+(s.off||0);
  const f=u=>xa+(xb-xa)*(s.dense?Math.pow(u,s.dense):u),live=s.noblur?0:Math.min(1,s.amp/(r*1.6)),rt=r*(1-.97*live);
  for(let i=0;i<p.count;i++){const x=f(sB[3*i]+.5);p.array[3*i]=x;p.array[3*i+1]=base(x)+env(x)*ph+sB[3*i+1]*rt;p.array[3*i+2]=z+sB[3*i+2]*rt}p.needsUpdate=true;sg.computeVertexNormals();
  tint(str,{or:0,glow:0,dim:1,...s});
  if(s.amp>r*.25&&!s.noblur){blur.visible=true;const q=blurG.attributes.position,a=blurG.attributes.a;for(let i=0;i<=NS;i++){const x=f(i/NS),e=env(x)+r;for(const j of[0,1]){const k=j*(NS+1)+i;q.setXYZ(k,x,base(x)+(j?-e:e),z);a.array[k]=Math.min(1,r*1.9/e)*live}}q.needsUpdate=a.needsUpdate=true;blurM.uniforms.k.value=(s.dim??1)*1.25}}
// ---------- end posts, pads, trails, dots ----------
const mk=(g,m)=>{const o=new T.Mesh(g,MATS[m]());o.castShadow=o.receiveShadow=true;o.userData={base:o.material.color.clone()};S.add(o);return o};
const plate=mk(box(326,344,164,178,-20,20,1.6),'gold'),stud=mk(new T.CylinderGeometry(3.2,3.2,13,20).translate(XA,161,0),'brass'),post=mk(new T.CylinderGeometry(2.4,2.4,44,20).translate(XB,YS-20,0),'steel'),block=mk(box(XB-26,XB+26,100,141,-24,24,3),'maple');
// mannequin finger: tapered segments with ball joints, tip at the origin, coming from the upper left
const pad=new T.Group();S.add(pad);{const seg=(a,b,r0,r1)=>{const L=a.distanceTo(b),p=[];const s=(r0-r1)/L,t0=Math.asin(s);for(let i=0;i<=14;i++){const u=-Math.PI/2+(t0+Math.PI/2)*i/14;p.push(new T.Vector2(Math.max(.001,r0*Math.cos(u)),r0*Math.sin(u)))}for(let i=0;i<=14;i++){const u=t0+(Math.PI/2-t0)*i/14;p.push(new T.Vector2(Math.max(.001,r1*Math.cos(u)),L+r1*Math.sin(u)))}
    const o=new T.Mesh(new T.LatheGeometry(p,40),MATS.pad());o.position.copy(a);o.quaternion.setFromUnitVectors(new T.Vector3(0,1,0),b.clone().sub(a).normalize());o.castShadow=o.receiveShadow=true;pad.add(o)};
  const ball=(c,r)=>{const o=new T.Mesh(new T.SphereGeometry(r,36,24),MATS.joint());o.position.copy(c);o.castShadow=o.receiveShadow=true;pad.add(o)};
  let c=new T.Vector3(0,7,0);[[24,24,7,7.7],[52,30,7.9,8.9],[74,150,9.2,12]].forEach(([deg,L,r0,r1],i)=>{const d=new T.Vector3(-Math.sin(deg*D2R),Math.cos(deg*D2R),0);if(i){ball(c,r0+1.1);const a=c.clone().addScaledVector(d,r0*1.05);c=c.clone().addScaledVector(d,L+r0);seg(a,c.clone().addScaledVector(d,-r1*1.0),r0,r1)}else{const a=c.clone();c=c.clone().addScaledVector(d,L);seg(a,c.clone().addScaledVector(d,-r1*.9),r0,r1)}})}
// light standing in a gap, behind the part that floats free
const lampM=()=>new T.ShaderMaterial({transparent:true,depthWrite:false,blending:T.AdditiveBlending,uniforms:{k:{value:1}},vertexShader:'varying vec2 v;void main(){v=uv*2.-1.;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'uniform float k;varying vec2 v;void main(){float r=v.x*v.x+v.y*v.y,g=exp(-r*5.)*smoothstep(1.,.6,r);gl_FragColor=vec4(vec3(1.,.74,.42)*g*k,1.);}'});
const lamps=[0,1].map(()=>{const o=new T.Mesh(new T.PlaneGeometry(2,2),lampM());o.frustumCulled=false;o.renderOrder=7;S.add(o);return o});
const tool=clawHammer(),anvil=woodBlock();S.add(tool,anvil);
const table=new T.Mesh(new T.CircleGeometry(1,72).rotateX(-Math.PI/2),new T.MeshStandardMaterial({color:0x1d1611,roughness:1,transparent:true,depthWrite:false}));table.receiveShadow=true;table.renderOrder=-4;S.add(table);
{const c=document.createElement('canvas');c.width=c.height=256;const x=c.getContext('2d'),g=x.createRadialGradient(128,128,0,128,128,128);g.addColorStop(0,'#fff');g.addColorStop(.25,'#c0c0c0');g.addColorStop(.55,'#3a3a3a');g.addColorStop(.8,'#0a0a0a');g.addColorStop(1,'#000');x.fillStyle=g;x.fillRect(0,0,256,256);table.material.alphaMap=new T.CanvasTexture(c)}
const trail=[0,1].map(()=>{const g=new T.BufferGeometry(),n=60;g.setAttribute('position',new T.BufferAttribute(new Float32Array(n*2*3),3));g.setAttribute('a',new T.BufferAttribute(new Float32Array(n*2),1));const ix=[];for(let i=0;i<n-1;i++)ix.push(2*i,2*i+1,2*i+2,2*i+1,2*i+3,2*i+2);g.setIndex(ix);
  const o=new T.Mesh(g,new T.ShaderMaterial({transparent:true,depthWrite:false,side:T.DoubleSide,vertexShader:'attribute float a;varying float A;void main(){A=a;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',fragmentShader:'varying float A;void main(){gl_FragColor=vec4(vec3(1.,.36,.07)*1.1,A);}'}));o.frustumCulled=false;o.renderOrder=6;S.add(o);return o});
function setTrail(o,t){o.visible=!!t&&t.pts.length>1;if(!o.visible)return;const p=o.geometry.attributes.position,a=o.geometry.attributes.a,n=60;for(let i=0;i<n;i++){const k=i/(n-1)*(t.pts.length-1),j=Math.min(t.pts.length-2,Math.floor(k)),f=k-j,A=t.pts[j],B=t.pts[j+1],x=lerp(A[0],B[0],f),y=lerp(A[1],B[1],f),u=i/(n-1);for(const s of[0,1]){p.setXYZ(2*i+s,x+(s?1:-1)*t.w*(.2+.8*u)*.5,y,(t.z||0)+(s?-1:1)*t.w*.3);a.array[2*i+s]=t.a*Math.pow(u,1.3)}}p.needsUpdate=a.needsUpdate=true}
const ND=9000,dg=new T.BufferGeometry();dg.setAttribute('position',new T.BufferAttribute(new Float32Array(ND*3),3));dg.setAttribute('s',new T.BufferAttribute(new Float32Array(ND*2),2));
const dots=new T.Points(dg,new T.ShaderMaterial({transparent:true,depthWrite:false,uniforms:{h:{value:h},c:{value:new T.Color(1,.93,.84)}},vertexShader:'attribute vec2 s;uniform float h;varying float A;void main(){A=s.y;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);gl_PointSize=max(1.2,s.x*h*projectionMatrix[1][1]*.5/gl_Position.w);if(A<.01)gl_Position=vec4(2.,2.,2.,1.);}',
  fragmentShader:'uniform vec3 c;varying float A;void main(){float r=length(gl_PointCoord-.5)*2.;gl_FragColor=vec4(c,A*smoothstep(1.,.45,r));}'}));dots.frustumCulled=false;dots.renderOrder=8;S.add(dots);
function setDots(d){dots.visible=!!d&&d.n>0;if(!dots.visible)return;dg.attributes.position.array.set(d.pos.subarray(0,d.n*3));dg.attributes.s.array.set(d.sa.subarray(0,d.n*2));dg.attributes.position.needsUpdate=dg.attributes.s.needsUpdate=true;dg.setDrawRange(0,d.n)}
// ---------- post ----------
const tgt=(a,b,d)=>new T.WebGLRenderTarget(a,b,{type:T.HalfFloatType,depthBuffer:d,minFilter:T.LinearFilter,magFilter:T.LinearFilter,generateMipmaps:false}),one=tgt(w,h,true),acc=tgt(w,h,false),bw=Math.round(w/6),bh=Math.round(h/6),b1=tgt(bw,bh,false),b2=tgt(bw,bh,false);
const qc=new T.OrthographicCamera(-1,1,1,-1,0,1),vs='varying vec2 v;void main(){v=uv;gl_Position=vec4(position.xy,0.,1.);}',quad=(fs,u,o={})=>{const s=new T.Scene(),m=new T.ShaderMaterial({uniforms:u,vertexShader:vs,fragmentShader:fs,depthTest:false,depthWrite:false,...o}),q=new T.Mesh(new T.PlaneGeometry(2,2),m);q.frustumCulled=false;s.add(q);s.u=u;return s};
const addQ=quad('uniform sampler2D t;uniform float k;varying vec2 v;void main(){gl_FragColor=vec4(min(texture2D(t,v).rgb,vec3(4.5))*k,1.);}',{t:{value:one.texture},k:{value:1}},{blending:T.CustomBlending,blendSrc:T.OneFactor,blendDst:T.OneFactor});
const blr=quad('uniform sampler2D t;uniform vec2 d;uniform float th;varying vec2 v;void main(){vec3 c=vec3(0.);float s=0.;for(int i=-9;i<=9;i++){float f=float(i),g=exp(-f*f/28.);vec3 x=texture2D(t,v+d*f).rgb;c+=g*x*smoothstep(th,th*2.5+.001,max(max(x.r,x.g),x.b)+(th==0.?1.:0.));s+=g;}gl_FragColor=vec4(c/s,1.);}',{t:{value:acc.texture},d:{value:new T.Vector2()},th:{value:.9}});
const fin=quad(`uniform sampler2D t,b;uniform float ex,fade;varying vec2 v;vec3 A(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}
void main(){vec3 c=texture2D(t,v).rgb+texture2D(b,v).rgb*.35;vec2 q=v-.5;c*=ex*(1.-.55*dot(q,q)*1.2);vec3 a=A(c*.72);float l=dot(a,vec3(.2126,.7152,.0722));a=mix(vec3(l),a,1.02);a=pow(a,vec3(1./2.2));float n=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5453);gl_FragColor=vec4(a*fade+(n-.5)/170.,1.);}`,{t:{value:acc.texture},b:{value:b1.texture},ex:{value:1},fade:{value:1}});
const draw=(s,t)=>{R.setRenderTarget(t);R.render(s,qc)};
// ---------- camera ----------
function setCam(c,i,N){const hf=(c.fov||24)*D2R,vf=2*Math.atan(Math.tan(hf/2)*H/W),d=c.w/2/Math.tan(hf/2),y=c.yaw*D2R,p=c.pitch*D2R;cam.fov=vf/D2R;
  const dir=new T.Vector3(-Math.sin(y)*Math.cos(p),Math.sin(p),Math.cos(y)*Math.cos(p)),t=new T.Vector3(...c.t);cam.position.copy(t).addScaledVector(dir,d);cam.up.set(0,1,0);if(c.roll)cam.up.set(Math.sin(c.roll*D2R)*Math.cos(y),Math.cos(c.roll*D2R),Math.sin(c.roll*D2R)*Math.sin(y));cam.lookAt(t);cam.updateMatrixWorld();
  cam.near=Math.max(1,d*.03);cam.far=d*12+9000;
  const sy=(c.sy??.42)-.5,ax=(halton(i+1,2)-.5)/w,ay=(halton(i+1,3)-.5)/h;cam.clearViewOffset();cam.updateProjectionMatrix();
  const a=i*2.39996,r=Math.sqrt((i+.5)/N)*(c.ap??c.w*.006),dx=Math.cos(a)*r,dy=Math.sin(a)*r,e=cam.matrixWorld.elements,D=d*(c.focus||1),P=cam.projectionMatrix.elements;
  cam.position.x+=e[0]*dx+e[4]*dy;cam.position.y+=e[1]*dx+e[5]*dy;cam.position.z+=e[2]*dx+e[6]*dy;
  P[8]-=P[0]*dx/D+ax*2;P[9]-=P[5]*dy/D-sy*2+ay*2; // lens shift: focus plane stays put, target sits at height sy
  cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert();cam.updateMatrixWorld();return{d,t}}
function setLights(c,L,i,N){const s=(L.size||c.w*1.5),t=new T.Vector3(...(L.at||c.t)),far=s*4;const u=(i+.5)/N,a=i*2.39996,r=Math.sqrt(u)*.13;
  const place=(l,x,y,z)=>{const v=new T.Vector3(x,y,z).normalize();l.target.position.copy(t);l.position.copy(t).addScaledVector(v,s*1.6);l.target.updateMatrixWorld();if(l.castShadow){const q=l.shadow.camera;q.left=q.bottom=-s;q.right=q.top=s;q.near=s*.05;q.far=far;q.updateProjectionMatrix();l.shadow.normalBias=s/1024*1.6;l.shadow.bias=-.0007}};
  const k=L.key||[-.55,1,.62];place(key,k[0]+Math.cos(a)*r,k[1],k[2]+Math.sin(a)*r);
  const f=halton(i+1,2)*2*Math.PI,g=Math.sqrt(halton(i+1,3)*.85+.05);place(dome,Math.cos(f)*g,Math.sqrt(1-g*g)+.12,Math.sin(f)*g*.7+.35);
  place(rim,...(L.rim||[.8,.45,-.9]));place(back,-.9,-.1,-.3);key.intensity=2.6*(L.k??1);dome.intensity=1.0*(L.d??1);rim.intensity=1.9*(L.r??1);S.environmentIntensity=.62*(L.e??1)}
// ---------- frame ----------
const shots=makeShots(M,BE,CUE),octx=document.getElementById('out');octx.width=w;octx.height=h;const C2=octx.getContext('2d');
function apply(T0,i,N){const s=shots(T0),c=s.cam,first=i===0;
  hero.g.visible=!!s.hero&&(s.heroFade===undefined||s.heroFade>((i*.61803+.5)%1));hero.lvl=(i*.61803+.5)%1;if(s.hero)hero.set(s.q,s.hero,s.hamX||0);
  row.g.visible=!!s.row;if(s.row)row.set(s.row.pose,s.row.vis,s.row.sr||.5,s.row.dim??1,(i*.61803+.5)%1);
  const lvl=((i*.61803+.5)%1),on=u=>u===undefined||u>lvl;board.g.visible=!!s.board&&on(s.board.fade);if(s.board&&first)board.set(s.board.field,s.board.off,s.board.st||{});
  kase.set(s.case||{show:0});if(s.case?.fade){const f=s.case.fade;kase.low.visible=on(f.low);kase.plate.visible=on(f.plate);kase.top.visible=on(f.top);kase.lid.visible=on(f.lid);kase.prop.visible=on(f.lid)}curW=c.w>12&&c.w<900?c.w:0;
  setString(s.str,Math.sin(2*Math.PI*((i+.5)/N*1.0)+.4));
  const pn=s.pins||{};plate.visible=stud.visible=pn.a!==0;plate.visible=stud.visible=plate.visible&&on(pn.af);post.visible=block.visible=!!pn.b&&on(pn.bf);if(pn.off)for(const o of[post,block])o.position.set(...pn.off);else for(const o of[post,block])o.position.set(0,0,0);for(const o of[plate,stud,post,block]){tint(o,{or:0,glow:0,dim:pn.dim??1})}if(pn.plateOnly)stud.visible=true;
  pad.visible=!!s.pad;if(s.pad){pad.position.set(s.pad[0],s.pad[1],0);pad.rotation.z=s.pad[2]||0;pad.position.z=s.pad[3]||0}// tool: face position, heading, swing angle, size, opacity; anvil: top centre, shudder
  tool.visible=!!s.tool&&on(s.tool.fade);if(s.tool){const o=s.tool;tool.position.set(...o.at);tool.rotation.y=o.turn;tool.userData.pivot.rotation.z=o.swing;tool.scale.setScalar(o.size||1)}
  anvil.visible=table.visible=!!s.anvil;if(s.anvil){const o=s.anvil;anvil.position.set(o.at[0],o.at[1]+(o.dy||0),o.at[2]);anvil.rotation.set(0,.32,o.tilt||0);table.position.set(o.at[0],o.at[1]-92,o.at[2]);table.scale.setScalar(620)}
  lamps.forEach((o,j)=>{const l=s.lamps?.[j];o.visible=!!l&&l[5]>.01;if(o.visible){{const y=c.yaw*D2R,p=c.pitch*D2R;o.position.set(l[0]-l[2]*Math.sin(y)*Math.cos(p),l[1]+l[2]*Math.sin(p),l[2]*Math.cos(y)*Math.cos(p))}o.rotation.set(0,-c.yaw*D2R,l[6]||0);o.scale.set(l[3],l[4],1);o.material.uniforms.k.value=l[5]}});
  setTrail(trail[0],s.trails?.[0]);setTrail(trail[1],s.trails?.[1]);if(first)setDots(s.dots);if(s.dots?.c)dots.material.uniforms.c.value.set(...s.dots.c);else dots.material.uniforms.c.value.set(1,.93,.84);
  floor.visible=!!s.floor;mirror.visible=!!s.floor&&kase.low.visible;if(s.floor)floor.material.uniforms.k.value=s.floor[4]??1;if(s.floor){floor.position.set(s.floor[0],s.floor[1],s.floor[2]);floor.scale.setScalar(s.floor[3])}
  bg.material.uniforms.g.value.set(...(s.bg||[.5,.6,.45,.35]));bg.material.uniforms.b.value=s.bgk??1;
  setCam(c,i,N);setLights(c,s.L||{},i,N);return s}
const fit=(t,px,max)=>{C2.font=`800 ${px*scale}px IX`;const m=C2.measureText(t).width/scale;return m>max?px*max/m:px};
const TC=new OffscreenCanvas(w,Math.ceil(170*scale)),X=TC.getContext('2d'); // drawn solid, then faded as one piece
function label(t,x,y,px,col,a,max,sw=.2,hot=null){if(a<=.004)return;px=fit(t,px,max);X.clearRect(0,0,w,TC.height);X.font=`800 ${px*scale}px IX`;X.textAlign='center';X.textBaseline='middle';X.lineJoin='round';X.shadowColor='rgba(0,0,0,.55)';X.shadowBlur=18*scale;X.lineWidth=px*sw*scale;X.strokeStyle='#0c0a09';X.strokeText(t,x*scale,85*scale);X.shadowBlur=0;X.fillStyle=col;if(!hot)X.fillText(t,x*scale,85*scale);else{X.textAlign='left';let q=x*scale-X.measureText(t).width/2;for(const wd of t.split(/(?<= )/)){const k=wd.toLowerCase().replace(/[^a-z']/g,'').replace(/'s$/,'');X.fillStyle=hot.includes(k)?'#FFBA6E':col;X.fillText(wd,q,85*scale);q+=X.measureText(wd).width}}
  C2.globalAlpha=a;C2.drawImage(TC,0,Math.round((y-85)*scale));C2.globalAlpha=1}
function words(s,T0,J){const hd=1-ss(3.0,3.45,T0);if(J.headline&&hd>0){const wd=J.headline.split(' '),k=Math.ceil(wd.length/2);label(wd.slice(0,k).join(' '),540,322,96,'#fff',hd,920,.16);label(wd.slice(k).join(' '),540,428,96,'#fff',hd,920,.16)}
    if(s.name)label(s.name[0],540,s.name[2]||1292,s.name[2]?84:70,'#FFBA6E',s.name[1],780);const cp=J.captions.find(c=>T0>=c.start&&T0<c.end);if(cp)label(cp.text,540,1385,82,'#fff',1,780,.2,s.hot)}
// lays headline and captions from any beats file over a finished clean picture
window.renderText=async(n,url,J)=>{const t0=performance.now(),im=new Image();im.src=url;await im.decode();C2.drawImage(im,0,0);words(shots(n/BE.fps),n/BE.fps,J);return{ms:performance.now()-t0,url:octx.toDataURL('image/jpeg',.95)}};
window.renderFrame=async(n,N0=14,notext)=>{const t0=performance.now(),T0=n/BE.fps,s0=shots(T0),N=s0.row?Math.max(4,Math.round(N0*.72)):N0,sh=s0.shutter||.4; // rows of 88 cost more, so fewer passes
  R.setRenderTarget(acc);R.setClearColor(0,1);R.clear();addQ.u.k.value=1/N;let s;
  for(let i=0;i<N;i++){s=apply(Math.min(BE.duration,T0+(i+.5)/N*sh/BE.fps),i,N);R.shadowMap.needsUpdate=true;R.setRenderTarget(one);R.clear();R.render(S,cam);draw(addQ,acc)}
  const u=blr.u;u.t.value=acc.texture;u.th.value=1.3;u.d.value.set(1./bw,0);draw(blr,b2);u.t.value=b2.texture;u.th.value=0;u.d.value.set(0,1./bh);draw(blr,b1);
  fin.u.ex.value=s.ex??1;draw(fin,null);C2.drawImage(gl,0,0);
  if(!notext)words(s,T0,BE);
  const px=performance.now()-t0;return{ms:px,url:octx.toDataURL('image/jpeg',notext?.97:.95)}};
window.ready=1;
