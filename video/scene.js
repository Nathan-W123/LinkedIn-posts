// Renderer: materials, lights, thread tubes, cloth, sub-frame accumulation, tone map, mirror. Everything that moves comes from shots.py.
import * as T from 'three';

const MATS = { // colour (linear), metal, rough, type
  steel: [[.70, .73, .78], 1, .22, 0], needle: [[.80, .83, .88], 1, .17, 3], hooksteel: [[.70, .73, .78], 1, .2, 0], dogsteel: [[.72, .75, .80], 1, .26, 0],
  brass: [[.86, .55, .20], 1, .25, 0], enamel: [[.018, .060, .072], 0, .16, 4], enamel2: [[.016, .045, .055], 0, .14, 0], rubber: [[.035, .036, .040], 0, .55, 0],
  ivory: [[.72, .62, .46], 0, .35, 0], glass: [[.55, .75, .85], 0, .05, 5], ghost: [[.30, .62, .72], 0, .1, 5], outline: [[.75, .95, 1.0], 0, .1, 5], red: [[1.0, .040, .072], 0, .6, 6], blue: [[.012, .36, 1.0], 0, .6, 6],
  cloth: [[.80, .70, .54], 0, .9, 1], thread: [[1, 1, 1], 0, .55, 2], table: [[.020, .026, .032], 0, .34, 7],
};
const VS = `
precision highp float; in vec3 aT; out vec3 wp; out vec3 n; out vec3 op; out vec3 tt; out vec2 vuv;
uniform mat4 M, VP, LP; out vec4 lp; uniform float grow;
void main(){ vec4 p=vec4(position,1.);
#ifdef USE_INSTANCING
 p=instanceMatrix*p; vec3 nn=mat3(instanceMatrix)*normal;
#else
 vec3 nn=normal;
#endif
 op=p.xyz; vuv=uv; wp=(M*p).xyz; n=mat3(M)*nn; tt=mat3(M)*aT; lp=LP*vec4(wp,1.); gl_Position=VP*vec4(wp,1.); }`;
const NOISE = `
float h21(vec2 p){p=fract(p*vec2(123.34,456.21));p+=dot(p,p+45.32);return fract(p.x*p.y);}
float vn(vec2 p){vec2 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y);}`;
const FS = `
precision highp float; precision highp sampler2DShadow; layout(location=0) out vec4 o;
in vec3 wp,n,op,tt; in vec2 vuv; in vec4 lp;
uniform vec3 base,eye,keyD,keyC,rimD,rimC,fillC,skyC,gndC; uniform float metal,rough,glow,dim,alpha,xray,time,yarn,shadeS,shBias,wind; uniform int type; uniform vec2 res;
uniform sampler2D tAO; uniform sampler2DShadow tSh; uniform vec4 envR; uniform vec4 eyeG; uniform vec4 xbox0,xbox1; uniform vec2 cloth; uniform vec4 rot; uniform vec3 emis;
${NOISE}
float sbox(vec3 R,vec3 c,vec3 u,vec3 v,vec2 h,float b){float a=dot(R,c);if(a<=0.)return 0.;vec2 q=abs(vec2(dot(R,u),dot(R,v))/a)-h;vec2 s=1.-smoothstep(-b,b,q);return s.x*s.y*smoothstep(0.,.15,a);}
mat3 fr(vec3 c){vec3 u=normalize(cross(vec3(0,0,1),c));return mat3(u,cross(c,u),c);}
uniform mat3 B0,B1,B2,B3; uniform vec3 B4; uniform vec4 foc;
vec3 env(vec3 R,float r){ float b=.05+r*1.1; float up=R.z*.5+.5;
 vec3 c=mix(gndC,skyC,smoothstep(.05,.95,up))*1.7; float fq=dot(R,B4); c+=envR.x*vec3(.86,.93,1.)*(.05*smoothstep(-.4,.9,fq)+.32*pow(max(fq,0.),6.));
 c+=envR.x*vec3(1.,.95,.88)*sbox(R,B0[2],B0[0],B0[1],vec2(.62,.42),b);
 c+=envR.y*vec3(.62,.82,1.)*sbox(R,B1[2],B1[0],B1[1],vec2(.17,1.3),b);
 c+=envR.z*vec3(1.,.86,.70)*sbox(R,B2[2],B2[0],B2[1],vec2(.12,1.1),b);
 c+=envR.w*vec3(.8,.9,1.)*sbox(R,B3[2],B3[0],B3[1],vec2(.9,.22),b);
 return c; }
float ggx(vec3 N,vec3 V,vec3 L,float r){vec3 H=normalize(V+L);float a=r*r,a2=a*a,nh=max(dot(N,H),0.),d=nh*nh*(a2-1.)+1.;float nl=max(dot(N,L),0.),nv=max(dot(N,V),.05);float k=(r+1.)*(r+1.)/8.;return a2/(3.1416*d*d)*nl/(4.*(nl*(1.-k)+k)*(nv*(1.-k)+k));}
uniform float shR,passI; float shadow(vec3 N){ vec3 p=lp.xyz*.5+.5; if(any(lessThan(p,vec3(0.)))||any(greaterThan(p,vec3(1.))))return 1.; float s=0.;float e=shR/float(textureSize(tSh,0).x); p.z-=shBias*(1.+2.*(1.-abs(dot(N,keyD))))*max(1.,shR*.6); float t=6.2832*fract(h21(gl_FragCoord.xy)+passI*.618); for(int i=0;i<5;i++){float r=sqrt((float(i)+.5)/5.),k=t+float(i)*2.4; s+=texture(tSh,vec3(p.xy+e*r*vec2(cos(k),sin(k)),p.z));} return s*.2; }
vec3 fing(vec3 p){vec2 d=p.xz-vec2(-2.95,-11.2);return vec3(d.x*.95630+d.y*.29237,p.y,-d.x*.29237+d.y*.95630);} // the stop finger's own axes (slant -17 deg)
bool hitb(vec3 a,vec3 b,vec3 lo,vec3 hi){vec3 d=b-a;vec3 u=(lo-a)/d,v=(hi-a)/d;vec3 n=min(u,v),f=max(u,v);float t0=max(max(n.x,n.y),n.z),t1=min(min(f.x,f.y),f.z);return t0<t1&&t1>0.&&t0<1.;}
void main(){
 vec3 V=normalize(eye-wp),N=normalize(n); if(dot(N,V)<0.&&type!=2)N=-N;
 vec3 b=base; float m=metal,r=rough,occ=1.,sheen=0.,al=alpha; vec3 em=emis;
 if(xray>0.){ if(any(lessThan(wp,xbox0.xyz))||any(greaterThan(wp,xbox1.xyz)))discard; vec3 a=fing(eye),q=fing(wp); if(hitb(a,q,vec3(-.66,-3.7,-.96),vec3(.66,1.66,.96))||hitb(a,q,vec3(-1.06,-9.56,-1.21),vec3(1.06,-2.6,1.21)))discard; }
 if(type==0||type==3){ r*=.93+.14*vn(op.xz*2.+op.y*1.3); }
 if(type==1){ // cloth. vuv.x = length along the seam, vuv.y = depth or height, tt.x = face: 0 top, 1 cut face, 2 bottom
  float p=cloth.y; float s=(vuv.x)/p; float fw=clamp(1.-1.6*fwidth(s),0.,1.);
  vec3 X=vec3(1,0,0);
  if(tt.x<.5||tt.x>1.5){ vec2 q=vec2(s,vuv.y/p); vec2 c=floor(q),f=fract(q)-.5; float par=mod(c.x+c.y,2.);
    float a=par<.5?f.x:f.y, l=par<.5?f.y:f.x; float hh=cos(a*3.1416)*(.75+.25*cos(l*3.1416)); vec2 g=par<.5?vec2(a*1.5,l*.5):vec2(l*.5,a*1.5);
    float tw=par<.5?sin((l*1.+a*.6)*26.):sin((l+a*.6)*26.); float fib=vn(q*vec2(9.,9.));
    N=normalize(N+fw*(vec3(g*1.15,0.))+fw*.10*vec3(tw,tw,0.)); occ*=mix(.80,mix(.36,1.,smoothstep(.05,.75,hh)),fw); b*=mix(1.,.86+.24*fib+.05*tw,fw); b*=.94+.12*h21(c*.37+par); if(tt.x>1.5)b*=vec3(.90,.84,.76); }
  else { float z=vuv.y; float ly=step(1.,z); float zz=fract(z)-.5; b=mix(b*vec3(.87,.80,.70),b,ly);
    float ph=s*3.1416; float w=.24*sin(ph+ly*1.6); float d1=(zz-w)/.17; // weft running along the seam
    vec2 cc=vec2(fract(s+.5+ly*.51)-.5, 0.); float ci=floor(s+.5+ly*.51); float sgn=mod(ci,2.)<.5?1.:-1.; vec2 q=vec2(cc.x*p*1.0,(zz+sgn*.20*1.)); float d2=length(q*vec2(1./(p*.36),1./.23));
    float A=smoothstep(1.,.72,abs(d1)), C=smoothstep(1.,.8,d2); vec3 col=b*.30; vec3 nn=N; float oc=.42;
    float t1=sin((s*7.+zz*9.)*3.1416); if(C>0.){ float rr=length(q*vec2(1./(p*.36),1./.23)); col=mix(col,b*(.74+.34*vn(q*34.+ci*7.)),C); nn=mix(nn,normalize(vec3(q.x/(p*.36)*.8,-1.,q.y/.23*.8)),C); oc=mix(oc,1.-.35*rr*rr,C);} 
    if(A>0.){ col=mix(col,b*(.92+.10*t1+.12*vn(vec2(s*14.,zz*40.))),A); nn=mix(nn,normalize(vec3(0.,-1.,d1*.95)+vec3(.12*t1,0,.0)),A); oc=mix(oc,1.-.30*d1*d1,A);} 
    float edge=smoothstep(.5,.42,abs(zz)); col=mix(b*.26,col,edge); oc*=mix(.5,1.,edge);
    b=mix(b*.80,col,fw); N=normalize(mix(N,nn,fw)); occ*=mix(.8,oc,fw); occ*=clamp(1.-(wp.y-.2)*.9,.25,1.); }
  sheen=.10; }
 if(type==2){ float a=vuv.y*6.2832, L=vuv.x*yarn; float fw=clamp(1.-1.2*fwidth(L),0.,1.); float w=L-a/6.2832*2.; float f=fract(w)-.5; float g=sin(w*6.2832);
   N=normalize(N+fw*.55*normalize(tt+cross(N,tt)*.6)*g); occ*=mix(.92,.62+.38*sqrt(max(0.,1.-4.*f*f*.9)),fw); b*=mix(1.,.93+.14*vn(vec2(L*14.,a*5.)),fw); sheen=.16; em+=b*.20; r=.5; }
 if(type==3&&eyeG.w>0.){ float d=length(op-eyeG.xyz); em+=vec3(1.,.42,.10)*eyeG.w*(2.2*smoothstep(1.5,.45,length((op-eyeG.xyz)*vec3(1.,.35,.6)))); }
 if(type==4){ float c=max(step(abs(op.y-.2),.10)*step(.92,abs(n.y)),step(abs(op.x+15.),.16)*step(.92,abs(n.x))); c=max(c,step(abs(op.y-5.5),.25)*step(.92,abs(n.y))); b=mix(b,vec3(.62,.64,.67),c); m=mix(m,1.,c); r=mix(r,.36,c); }
 if(type==6&&wind>1.5&&abs(n.y)>.8){ float rr=length(op.xz); float w=rr*3.4+atan(op.x,op.z)/6.2832; float f=fract(w)-.5; vec3 rd=normalize(vec3(op.x,0.,op.z)); float tw=sin(atan(op.x,op.z)*rr*5.+w*3.); N=normalize(vec3(0.,-1.,0.)+rd*f*1.7+.12*tw); occ*=(.45+.55*sqrt(1.-3.6*f*f))*(.9+.1*tw); em+=b*.07; b*=.8; }
 else if(type==6){ float k=wind>1.5?atan(op.x,op.z):atan(op.y-13.3,op.x-22.7); float ax=wind>1.5?op.y:op.z; float sc=wind>1.5?9.:15.; float w=k*sc+ax*(wind>1.5?7.:3.); float fw=clamp(1.-.7*fwidth(w),0.,1.); occ*=mix(.9,.75+.25*sin(w*2.),fw); em+=b*.13; sheen=.12; }
 vec3 gl=vec3(1.,.36,.055); float G=glow; b=mix(b,vec3(1.,.43,.10),G*.95); m*=1.-.45*G; r=mix(r,.32,G*.6);
 float ao=xray>0.?1.:texture(tAO,gl_FragCoord.xy/res).r; ao*=occ; float sh=(type==5||xray>0.)?1.:shadow(N); sh=mix(1.,sh,shadeS);
 float nl=dot(N,keyD); float wrap=(type==1||type==2||type==6)?.28:0.; if(type==1) sh*=smoothstep(.0,.22,nl); float kd=max((nl+wrap)/(1.+wrap),0.)*sh; float rl=max(dot(N,rimD),0.);
 vec3 amb=mix(gndC,skyC,N.z*.5+.5)*2.2+fillC*max(dot(N,V),0.);
 vec3 dif=b*(1.-m)*(keyC*kd*mix(1.,occ,.6)+rimC*rl*.5*ao+amb*ao);
 vec3 F0=mix(vec3(.045),b,m); float nv=max(dot(N,V),0.); vec3 R=reflect(-V,N); R=normalize(R+.55*(wp-foc.xyz)/foc.w);
 vec4 c4=r*vec4(-1.,-.0275,-.572,.022)+vec4(1.,.0425,1.04,-.04); float a4=min(c4.x*c4.x,exp2(-9.28*nv))*c4.x+c4.y; vec2 AB=vec2(-1.04,1.04)*a4+c4.zw;
 vec3 S=(F0*AB.x+AB.y)*env(R,r)*mix(1.,ao,.75)*mix(.55,1.,sh);
 vec3 Fk=F0+(1.-F0)*pow(1.-max(dot(normalize(V+keyD),V),0.),5.);
 if(type!=1) S+=Fk*(keyC*ggx(N,V,keyD,max(r,.14))*sh*1.1+rimC*ggx(N,V,rimD,max(r,.14))*ao);
 if(type==1||type==2||type==6) S*=.25;
 float fz=pow(1.-nv,3.); vec3 c=dif+S+sheen*b*fz*(rimC+keyC*.4)*ao+em;
 c=mix(c,c*vec3(1.,.72,.45),G*.8); c+=G*(gl*(.42+.9*pow(1.-nv,1.6)));
 c*=dim;
 if(type==5){ float f=pow(1.-nv,2.6); float aa=clamp(al*(.35+2.6*f),0.,.92); vec3 spec=S*(.9+0.*f); o=vec4((b*(amb*.8+keyC*.22)*aa+spec*mix(.25,1.,clamp(al*6.,0.,1.))+G*gl*(.10+f))*dim,aa); if(al<.02)o*=al*50.; return; }
 if(type==7){ float d=length(wp.xy-rot.xy)/rot.z; float f=1.-smoothstep(.25,1.,d); al*=f; }
 o=vec4(c*al,al); }`;
const DFS = `precision highp float; in vec3 op; uniform vec4 xc; layout(location=0) out vec4 o; void main(){o=vec4(1.);}`;

const R = new T.WebGLRenderer({ canvas: document.createElement('canvas'), antialias: false, alpha: false, preserveDrawingBuffer: true });
R.autoClear = false; R.outputColorSpace = T.LinearSRGBColorSpace; R.setPixelRatio(1);
const gl = R.getContext(); gl.getExtension('EXT_color_buffer_float'); gl.getExtension('EXT_float_blend'); gl.getExtension('OES_texture_float_linear');
const GEOM = {}, OBJ = {}; let W = 0, H = 0, RT = {};
const scene = new T.Scene(), shadowScene = scene; const cam = new T.PerspectiveCamera(30, 9 / 16, 1, 3000); cam.up.set(0, 0, 1);
const lcam = new T.OrthographicCamera(-1, 1, 1, -1, 1, 1000); lcam.up.set(0, 0, 1);
const U0 = {}; // shared uniforms
const sh = (k, v) => U0[k] = { value: v };
sh('eye', new T.Vector3()); sh('keyD', new T.Vector3()); sh('keyC', new T.Vector3()); sh('rimD', new T.Vector3()); sh('rimC', new T.Vector3()); sh('fillC', new T.Vector3()); sh('skyC', new T.Vector3()); sh('gndC', new T.Vector3());
sh('res', new T.Vector2()); sh('tAO', null); sh('tSh', null); sh('envR', new T.Vector4()); sh('VP', new T.Matrix4()); sh('LP', new T.Matrix4()); sh('time', 0); sh('shadeS', 1); sh('shBias', .001); sh('xbox0', new T.Vector4()); sh('xbox1', new T.Vector4()); sh('cloth', new T.Vector2(0, .55)); sh('rot', new T.Vector4(0, 80, 420, 0));
for (let i = 0; i < 4; i++) sh('B' + i, new T.Matrix3()); sh('B4', new T.Vector3()); sh('shR', 1.3); sh('passI', 0); sh('foc', new T.Vector4(0, 0, 0, 1));
const white = new T.DataTexture(new Uint8Array([255, 255, 255, 255]), 1, 1); white.needsUpdate = true;

function material(name) {
  const [c, m, r, ty] = MATS[name];
  const u = { ...U0, M: { value: new T.Matrix4() }, base: { value: new T.Vector3(...c) }, metal: { value: m }, rough: { value: r }, type: { value: ty }, glow: { value: 0 }, dim: { value: 1 }, alpha: { value: 1 }, xray: { value: 0 }, yarn: { value: 1 }, wind: { value: name == 'blue' ? 2 : 1 }, eyeG: { value: new T.Vector4() }, emis: { value: new T.Vector3() }, grow: { value: 0 } };
  const M = new T.ShaderMaterial({ glslVersion: T.GLSL3, vertexShader: VS, fragmentShader: FS, uniforms: u, side: T.DoubleSide, transparent: false });
  const blend = () => { M.transparent = true; M.depthWrite = false; M.blending = T.CustomBlending; M.blendSrc = T.OneFactor; M.blendDst = T.OneMinusSrcAlphaFactor; M.blendSrcAlpha = T.OneFactor; M.blendDstAlpha = T.OneMinusSrcAlphaFactor; };
  M.userData.blend = blend; if (ty == 5) blend(); if (ty == 7) { blend(); M.depthWrite = true; } return M;
}
const depthMat = (u) => new T.ShaderMaterial({ glslVersion: T.GLSL3, vertexShader: VS, fragmentShader: DFS, uniforms: u, side: T.DoubleSide });

async function load() {
  const idx = await (await fetch('/parts/parts.json')).json(), buf = await (await fetch('/parts/parts.bin')).arrayBuffer();
  for (const k in idx) { const d = idx[k], g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(buf, d.off, d.n * 3), 3)); g.setAttribute('normal', new T.BufferAttribute(new Int16Array(buf, d.off + d.n * 12, d.n * 3), 3, true)); GEOM[k] = [g, d.mat]; }
  GEOM.needle_straight = [GEOM.needle[0].clone(), 'outline'];
  const pg = new T.PlaneGeometry(1800, 1800); GEOM.table = [pg, 'table'];
}
function obj(key, part, matName) { // key: unique object name
  let o = OBJ[key]; if (o) return o;
  const [g, mt] = GEOM[key == 'needle_straight' ? key : part]; const mat = material(matName || mt);
  const mesh = part == 'belt_rib' ? new T.InstancedMesh(g, mat, 128) : new T.Mesh(g, mat); mesh.frustumCulled = false; mesh.matrixAutoUpdate = false; scene.add(mesh);
  o = OBJ[key] = { mesh, mat, dm: depthMat(mat.uniforms), solid: mat.uniforms.type.value != 5 }; return o;
}
// ---------------------------------------------------------------- thread tubes
function tubeObj(key) {
  if (OBJ[key]) return OBJ[key];
  const g = new T.BufferGeometry(), mat = material('thread'); const mesh = new T.Mesh(g, mat); mesh.frustumCulled = false; scene.add(mesh);
  const xm = material('thread'); xm.uniforms = { ...mat.uniforms, xray: { value: 1 }, alpha: { value: .5 } }; xm.userData.blend(); xm.depthFunc = T.GreaterDepth; const x = new T.Mesh(g, xm); x.frustumCulled = false; x.visible = false; scene.add(x);
  return OBJ[key] = { mesh, mat, dm: depthMat(mat.uniforms), solid: true, x, xm, cap: 0 };
}
function setTube(o, P, rad, seg, uv0) { // P Float32 xyz*n, rad per point
  const n0 = P.length / 3; const Q = [], RR = []; let lx = 1e9, ly = 0, lz = 0;
  for (let i = 0; i < n0; i++) { const x = P[3 * i], y = P[3 * i + 1], z = P[3 * i + 2]; const d = Math.hypot(x - lx, y - ly, z - lz); if (d > .02) { Q.push(x, y, z); RR.push(rad[i]); lx = x; ly = y; lz = z; } }
  const n = RR.length; if (n < 3) { o.mesh.visible = false; o.x.visible = false; return; } o.mesh.visible = true;
  const g = o.mesh.geometry, need = n * (seg + 1);
  if (o.cap < need || o.seg != seg) { o.cap = Math.ceil(need * 1.3); o.seg = seg; for (const [k, c] of [['position', 3], ['normal', 3], ['aT', 3], ['uv', 2]]) g.setAttribute(k, new T.BufferAttribute(new Float32Array(o.cap * c), c)); const N = Math.floor(o.cap / (seg + 1)), I = new Uint32Array(N * seg * 6); let q = 0; for (let i = 0; i < N - 1; i++)for (let j = 0; j < seg; j++) { const a = i * (seg + 1) + j, b = a + seg + 1; I[q++] = a; I[q++] = b; I[q++] = a + 1; I[q++] = a + 1; I[q++] = b; I[q++] = b + 1; } g.setIndex(new T.BufferAttribute(I, 1)); }
  const p = g.attributes.position.array, nn = g.attributes.normal.array, tt = g.attributes.aT.array, uv = g.attributes.uv.array;
  let L = 0; for (let i = 1; i < n; i++)L += Math.hypot(Q[3 * i] - Q[3 * i - 3], Q[3 * i + 1] - Q[3 * i - 2], Q[3 * i + 2] - Q[3 * i - 1]);
  let s = -L; let ux = 0, uy = 0, uz = 0, first = true;
  for (let i = 0; i < n; i++) {
    const a = Math.max(i - 1, 0), b = Math.min(i + 1, n - 1); let tx = Q[3 * b] - Q[3 * a], ty = Q[3 * b + 1] - Q[3 * a + 1], tz = Q[3 * b + 2] - Q[3 * a + 2]; let l = Math.hypot(tx, ty, tz) || 1; tx /= l; ty /= l; tz /= l;
    if (first) { [ux, uy, uz] = Math.abs(tz) > .8 ? [1, 0, 0] : [0, 0, 1]; first = false; }
    let d = ux * tx + uy * ty + uz * tz; ux -= d * tx; uy -= d * ty; uz -= d * tz; l = Math.hypot(ux, uy, uz) || 1; ux /= l; uy /= l; uz /= l;
    const vx = ty * uz - tz * uy, vy = tz * ux - tx * uz, vz = tx * uy - ty * ux;
    if (i) s += Math.hypot(Q[3 * i] - Q[3 * i - 3], Q[3 * i + 1] - Q[3 * i - 2], Q[3 * i + 2] - Q[3 * i - 1]);
    for (let j = 0; j <= seg; j++) { const w = j / seg * 6.283185, c = Math.cos(w), S = Math.sin(w), k = (i * (seg + 1) + j) * 3, x = c * ux + S * vx, y = c * uy + S * vy, z = c * uz + S * vz, r = RR[i]; nn[k] = x; nn[k + 1] = y; nn[k + 2] = z; p[k] = Q[3 * i] + r * x; p[k + 1] = Q[3 * i + 1] + r * y; p[k + 2] = Q[3 * i + 2] + r * z; tt[k] = tx; tt[k + 1] = ty; tt[k + 2] = tz; const e = (i * (seg + 1) + j) * 2; uv[e] = s; uv[e + 1] = j / seg; }
  }
  for (const k of ['position', 'normal', 'aT', 'uv']) g.attributes[k].needsUpdate = true; g.setDrawRange(0, (n - 1) * seg * 6);
}
// ---------------------------------------------------------------- cloth: sliced block with open holes; flat near the seam, draped over the bed edges
function clothObj(key, side) {
  if (OBJ[key]) return OBJ[key];
  const xs = []; for (let x = -15; x <= 15.001; x += .1) xs.push(x); const far = []; for (let k = 1, x = 15; x < 230; k++) { x += Math.min(.25 * k, 4); far.push(x); } const X = [...far.slice().reverse().map(v => -v), ...xs, ...far];
  const zr = [0, .1, .4, .8, 1, 1.2, 1.6, 1.9, 2], yr = [0, .1, .2, .35, .6, .9, 1.4, 2.2, 3.5, 6, 10, 16, 24, 34, 46, 60];
  const rows = []; for (const y of yr.slice().reverse()) rows.push([2, y, 0]); for (const z of zr) rows.push([1, 0, z]); for (const y of yr) rows.push([0, y, 2]);
  const n = X.length, m = rows.length, g = new T.BufferGeometry(); for (const [k, c] of [['position', 3], ['normal', 3], ['aT', 3], ['uv', 2]]) g.setAttribute(k, new T.BufferAttribute(new Float32Array(n * m * c), c));
  const I = []; for (let i = 0; i < n - 1; i++)for (let j = 0; j < m - 1; j++) { if (rows[j][0] != rows[j + 1][0]) continue; const a = i * m + j, b = a + m; I.push(a, b, a + 1, a + 1, b, b + 1); } g.setIndex(I);
  const mat = material('cloth'), mesh = new T.Mesh(g, mat); mesh.frustumCulled = false; scene.add(mesh); return OBJ[key] = { mesh, mat, dm: depthMat(mat.uniforms), solid: true, X, rows, side };
}
const C0 = .5;
function setCloth(o, c) {
  const { X, rows, side } = o, g = o.mesh.geometry, p = g.attributes.position.array, nn = g.attributes.normal.array, tt = g.attributes.aT.array, uv = g.attributes.uv.array, m = rows.length, cut = .2, depth = c.depth || 60, e = c.edge || 1e9, br = 9, len = c.len || 1e9;
  for (let i = 0; i < X.length; i++) {
    const s = Math.max(-len, Math.min(len, X[i])); let yb = 0, dy = 0, inh = 0; for (const h of c.holes) { const d = s - h[0]; if (Math.abs(d) < h[1]) { const q = Math.sqrt(h[1] * h[1] - d * d); if (q > yb) { yb = q; dy = -d / Math.max(q, .08); inh = 1; } } }
    let y0 = side > 0 ? Math.max(cut, yb) : Math.min(cut, inh ? -yb : cut); const moved = Math.abs(y0 - cut) > 1e-6;
    // path over the bed edge
    let px = s, pz = C0, nx = 0, nz = 1; const a = Math.abs(s) - e, sg = Math.sign(s);
    if (a > 0) { const q = Math.PI / 2 * br; if (a < q) { const t = a / br; px = sg * (e + br * Math.sin(t)); pz = C0 - br * (1 - Math.cos(t)); nx = sg * Math.sin(t); nz = Math.cos(t); } else { const dn = a - q, lim = 46 - 2 * br; if (dn < lim) { px = sg * (e + br + dn * .06); pz = C0 - br - dn; nx = sg; nz = 0; } else { const t = Math.min((dn - lim) / br, Math.PI / 2), rest = Math.max(dn - lim - br * Math.PI / 2, 0); px = sg * (e + br + lim * .06 + br * (1 - Math.cos(t)) + rest); pz = C0 - br - lim - br * Math.sin(t); nx = sg * Math.cos(t); nz = Math.sin(t); } } }
    const wv = (y) => { const f = Math.min(Math.max((Math.abs(s) - 62) / 60, 0), 1) * 5; return f * Math.sin(y * .16 + s * .02) * .6 * (1 - Math.exp(-Math.max(y - .3, 0) / 22)); };
    for (let j = 0; j < m; j++) {
      const [f, d, z] = rows[j], k = (i * m + j) * 3, y = f == 1 ? y0 : (side > 0 ? y0 + (depth - y0) * d / 60 : y0 - (depth + y0) * d / 60), w = wv(y); const zz = f == 2 ? 0 : f == 0 ? 2 : z; const hh = zz + w;
      p[k] = px + nx * hh; p[k + 1] = y; p[k + 2] = pz + nz * hh;
      if (f == 1) { const l = Math.hypot(1, moved ? dy : 0); nn[k] = side * (moved ? dy : 0) / l; nn[k + 1] = -side / l; nn[k + 2] = 0; } else { const q = f == 0 ? 1 : -1, t = f == 0 ? -.6 * .16 * Math.min(Math.max((Math.abs(s) - 62) / 60, 0), 1) * 5 * Math.cos(y * .16 + s * .02) : 0; nn[k] = nx * q; nn[k + 1] = t; nn[k + 2] = nz * q; }
      tt[k] = f; const e2 = (i * m + j) * 2; uv[e2] = s - c.dx; uv[e2 + 1] = f == 1 ? z * .9999 : y;
    }
  }
  for (const k of ['position', 'normal', 'aT', 'uv']) g.attributes[k].needsUpdate = true;
}
// ---------------------------------------------------------------- full-screen passes
const fsq = new T.Mesh(new T.PlaneGeometry(2, 2)); fsq.frustumCulled = false; const fsS = new T.Scene(); fsS.add(fsq); const fsC = new T.Camera();
const FV = `out vec2 q; void main(){q=uv; gl_Position=vec4(position.xy,0.,1.);}`;
const pass = (fs, u, extra = {}) => new T.ShaderMaterial({ glslVersion: T.GLSL3, vertexShader: FV, fragmentShader: 'precision highp float; in vec2 q; layout(location=0) out vec4 o;\n' + fs, uniforms: u, depthTest: false, depthWrite: false, ...extra });
const aoM = pass(`uniform sampler2D tD; uniform mat4 iP,P; uniform vec2 res; uniform float rad,seed; ${NOISE}
vec3 vp(vec2 u){float d=texture(tD,u).r;vec4 p=iP*vec4(vec3(u,d)*2.-1.,1.);return p.xyz/p.w;}
void main(){ float d0=texture(tD,q).r; if(d0>.99999){o=vec4(1.);return;} vec3 p=vp(q); vec2 e=1./res; vec3 a=vp(q+vec2(e.x,0))-p,a2=p-vp(q-vec2(e.x,0)),b=vp(q+vec2(0,e.y))-p,b2=p-vp(q-vec2(0,e.y)); if(abs(a2.z)<abs(a.z))a=a2; if(abs(b2.z)<abs(b.z))b=b2; vec3 N=normalize(cross(a,b));
 float t0=6.2832*(h21(gl_FragCoord.xy*.731+seed*3.1)); float s=0.; float pr=rad*P[1][1]/(-p.z)*.5; vec2 asp=vec2(res.y/res.x,1.); 
 for(int i=0;i<8;i++){ float r=(float(i)+h21(gl_FragCoord.yx*.37+seed))/8.; float t=t0+float(i)*2.39996; r=r*r+.02; vec2 u=q+vec2(cos(t),sin(t))*r*min(pr,.25)*asp; vec3 v=vp(u)-p; float l=length(v)+1e-5; s+=max(dot(v/l,N)-.12,0.)*smoothstep(1.,.3,l/rad)*(1.+.6*r); }
 o=vec4(vec3(clamp(1.-s*.30,0.,1.)),1.); }`, { tD: { value: null }, iP: { value: null }, P: { value: null }, res: { value: new T.Vector2() }, rad: { value: 1 }, seed: { value: 0 } });
const bgM = pass(`uniform vec3 c0,c1; uniform vec2 ctr; uniform float gain; ${NOISE} void main(){ vec2 d=(q-ctr)*vec2(1.,1.35); float r=length(d); vec3 c=mix(c1,c0,smoothstep(.05,.85,r)); o=vec4(c*gain,1.); }`, { c0: { value: new T.Vector3() }, c1: { value: new T.Vector3() }, ctr: { value: new T.Vector2(.5, .58) }, gain: { value: 1 } });
const cpM = pass(`uniform sampler2D t; uniform float w; void main(){o=vec4(min(texture(t,q).rgb,vec3(2.6))*w,1.);}`, { t: { value: null }, w: { value: 1 } }, { transparent: true, blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneFactor });
const blM = pass(`uniform sampler2D t; uniform vec2 d; uniform float th; void main(){vec3 s=vec3(0.);float w=0.;for(int i=-6;i<=6;i++){float g=exp(-float(i*i)/14.);vec3 c=texture(t,q+d*float(i)).rgb; if(th>0.){float l=max(c.r,max(c.g,c.b));c*=smoothstep(th,th*2.2,l);} s+=c*g;w+=g;}o=vec4(s/w,1.);}`, { t: { value: null }, d: { value: new T.Vector2() }, th: { value: 0 } });
const outM = pass(`uniform sampler2D t,b1,b2; uniform vec2 res; uniform float expo,fade; uniform vec3 c0,c1; uniform vec2 ctr; ${NOISE}
vec3 tm(vec3 x){ x*=expo; vec3 a=x*(1.+x/9.)/(1.+x*.72); return a; }
void main(){ vec2 u=vec2(1.-q.x,q.y); vec3 c=texture(t,u).rgb; vec2 e=1./res; vec3 bl=(texture(t,u+vec2(e.x,0)).rgb+texture(t,u-vec2(e.x,0)).rgb+texture(t,u+vec2(0,e.y)).rgb+texture(t,u-vec2(0,e.y)).rgb)*.25; c=max(c+(c-bl)*.35,0.);
 c+=texture(b1,u).rgb*.10+texture(b2,u).rgb*.12; float ypx=(1.-q.y)*1920.; float mk=fade*(1.-smoothstep(120.,250.,abs(ypx-385.)))*(1.-smoothstep(.27,.46,abs(q.x-.5))); // soft patch behind the headline
 vec2 bd=(q-ctr)*vec2(1.,1.35); c=mix(c,mix(c1,c0,smoothstep(.05,.85,length(bd)))*.8,mk); vec2 v=(q-vec2(.5,.57))*vec2(.9,1.); c*=1.-.55*smoothstep(.3,.85,length(v)); c=tm(c); c=clamp(c,0.,1.); c=mix(c,c*c*(3.-2.*c),.22);
 c=mix(12.92*c,1.055*pow(c,vec3(1./2.4))-.055,step(.0031308,c)); c+=(h21(gl_FragCoord.xy)-.5)/255.*1.4; o=vec4(c,1.); }`, { t: { value: null }, b1: { value: null }, b2: { value: null }, res: { value: new T.Vector2() }, expo: { value: 1 }, fade: { value: 0 }, c0: bgM.uniforms.c0, c1: bgM.uniforms.c1, ctr: bgM.uniforms.ctr });
const quad = (m, rt) => { fsq.material = m; R.setRenderTarget(rt); R.render(fsS, fsC); };

function size(w, h, sm) {
  if (W == w && H == h && RT.sm == sm) return; W = w; H = h; R.setSize(w, h, false);
  const mk = (a, b, ty, dp) => new T.WebGLRenderTarget(a, b, { type: ty, minFilter: T.LinearFilter, magFilter: T.LinearFilter, depthBuffer: !!dp, depthTexture: dp || null });
  RT.sm = sm; const dt = (a, b) => { const d = new T.DepthTexture(a, b, T.UnsignedIntType); d.minFilter = d.magFilter = T.NearestFilter; return d; };
  const a = Math.round(w / 2), b = Math.round(h / 2); RT.pre = mk(a, b, T.UnsignedByteType, dt(a, b)); RT.ao = mk(a, b, T.UnsignedByteType); RT.main = new T.WebGLRenderTarget(w, h, { type: T.HalfFloatType, minFilter: T.NearestFilter, magFilter: T.NearestFilter }); RT.acc = mk(w, h, T.HalfFloatType);
  const c = Math.round(w / 6), d = Math.round(h / 6); RT.b = [0, 1, 2, 3].map(() => mk(c, d, T.HalfFloatType));
  const sd = new T.DepthTexture(sm, sm, T.UnsignedIntType); sd.compareFunction = T.LessEqualCompare; sd.minFilter = sd.magFilter = T.LinearFilter; RT.sh = new T.WebGLRenderTarget(sm, sm, { type: T.UnsignedByteType, depthTexture: sd, depthBuffer: true }); U0.tSh.value = sd; U0.tAO.value = RT.ao.texture; U0.res.value.set(w, h);
}
const hal = (i, b) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
const V3 = (a) => new T.Vector3(...a); const dec = (s) => { const b = atob(s), a = new Uint8Array(b.length); for (let i = 0; i < b.length; i++)a[i] = b.charCodeAt(i); return new Float32Array(a.buffer); };
const fr3 = (d, up = [0, 0, 1]) => { const c = V3(d).normalize(), u = new T.Vector3().crossVectors(V3(up), c).normalize(), v = new T.Vector3().crossVectors(c, u); const m = new T.Matrix3(); m.set(u.x, v.x, c.x, u.y, v.y, c.y, u.z, v.z, c.z); return m; };

const BACK = { casing: 2, bed: 2, plate_back: 1, hook: 1, bobbin_wind: 1 }; // big things behind the action are drawn last: fewer hidden pixels shaded
function apply(ps) { // one sub-frame pose
  for (const k in OBJ) { OBJ[k].mesh.visible = false; if (OBJ[k].x) OBJ[k].x.visible = false; }
  for (const key in ps.objs) {
    const d = ps.objs[key], o = obj(key, d.part, d.mat), u = o.mat.uniforms; o.mesh.visible = true; u.M.value.fromArray(d.m).transpose(); u.glow.value = d.glow || 0; u.dim.value = d.dim ?? 1; u.alpha.value = d.a ?? 1; if (d.eye) u.eyeG.value.set(...d.eye); else u.eyeG.value.w = 0;
    o.mesh.renderOrder = d.order || (o.solid ? (BACK[d.part] || 0) : 10); o.mesh.userData.nosh = d.nosh;
    if (o.solid && MATS[d.mat || GEOM[d.part][1]][3] != 7) { const tr = (d.a ?? 1) < .995; if (tr != !!o.tr) { o.tr = tr; if (tr) o.mat.userData.blend(); else { o.mat.transparent = false; o.mat.depthWrite = true; o.mat.blending = T.NormalBlending; } o.mat.needsUpdate = true; } if (tr) { o.mat.depthWrite = true; o.mesh.renderOrder = 5; } }
    if (d.inst) { const a = dec(d.inst), n = a.length / 16, mm = new T.Matrix4(); for (let i = 0; i < n; i++) { mm.fromArray(a, i * 16).transpose(); o.mesh.setMatrixAt(i, mm); } o.mesh.count = n; o.mesh.instanceMatrix.needsUpdate = true; }
    if (d.bend) { const g = o.mesh.geometry, p = g.attributes.position; if (!o.p0) o.p0 = p.array.slice(); const b = d.bend, n = b.length - 1; for (let i = 0; i < p.count; i++) { const z = Math.min(Math.max(o.p0[3 * i + 2] / 30, 0), 1) * n, j = Math.min(Math.floor(z), n - 1); p.array[3 * i] = o.p0[3 * i] + b[j] + (b[j + 1] - b[j]) * (z - j); } p.needsUpdate = true; o.bent = true; } else if (o.bent) { o.mesh.geometry.attributes.position.array.set(o.p0); o.mesh.geometry.attributes.position.needsUpdate = true; o.bent = false; }
  }
  for (const key in ps.tubes) { const d = ps.tubes[key], o = tubeObj(key), P = dec(d.p), r = dec(d.r); setTube(o, P, r, d.seg || 10); o.mesh.userData.nosh = d.nosh; const u = o.mat.uniforms; u.base.value.set(...MATS[d.c][0]); u.yarn.value = d.yarn || 1; u.dim.value = d.dim ?? 1; u.glow.value = 0; if (d.xray && o.mesh.visible) { o.x.visible = true; o.x.renderOrder = 3; o.xm.uniforms.alpha.value = d.xray; } }
  for (const key in ps.cloth) { const d = ps.cloth[key], o = clothObj(key, d.side); o.mesh.visible = true; setCloth(o, d); o.mat.uniforms.dim.value = d.dim ?? 1; const a = d.a ?? 1; o.mat.uniforms.alpha.value = a; if ((a < .995) != !!o.tr) { o.tr = a < .995; if (o.tr) { o.mat.userData.blend(); } else { o.mat.transparent = false; o.mat.depthWrite = true; o.mat.blending = T.NormalBlending; } o.mat.needsUpdate = true; } o.mesh.renderOrder = o.tr ? 6 : 1; }
  U0.cloth.value.y = ps.weave || .55;
}
function drawDepth(rt, vp) { const keep = []; const old = U0.VP.value; U0.VP.value = vp; for (const k in OBJ) { const o = OBJ[k]; keep.push([o, o.mesh.visible, o.mesh.material]); if (!o.solid || o.tr || o.mesh.userData.nosh) o.mesh.visible = false; else o.mesh.material = o.dm; if (o.x) { o.xv = o.x.visible; o.x.visible = false; } } R.setRenderTarget(rt); R.clear(true, true, false); R.render(scene, cam); for (const [o, v, m] of keep) { o.mesh.visible = v; o.mesh.material = m; if (o.x) o.x.visible = o.xv; } U0.VP.value = old; }

window.renderFrame = async (job) => {
  const { w, h, sm, look, poses, url, reuse = 1 } = job; size(w, h, sm || 1536); const n = poses.length; R.setClearColor(0, 1); R.setRenderTarget(RT.acc); R.clear();
  U0.keyC.value.set(...look.keyC); U0.rimC.value.set(...look.rimC); U0.fillC.value.set(...look.fill); U0.skyC.value.set(...look.sky); U0.gndC.value.set(...look.gnd); U0.envR.value.set(...look.env); U0.rimD.value.set(...look.rim).normalize(); U0.shadeS.value = look.shade ?? 1; U0.shR.value = look.shR ?? 1.6;
  look.boxes.forEach((d, i) => U0['B' + i].value.copy(fr3(d))); U0.B4.value.set(...look.front); if (look.xbox) { U0.xbox0.value.set(...look.xbox[0], 0); U0.xbox1.value.set(...look.xbox[1], 0); }
  bgM.uniforms.c0.value.set(...look.bg0); bgM.uniforms.c1.value.set(...look.bg1); bgM.uniforms.ctr.value.set(...look.bgc);
  for (let i = 0; i < n; i++) {
    const ps = poses[i]; U0.passI.value = i; apply(ps); const c = ps.cam; cam.position.set(...c.eye); cam.lookAt(...c.at); cam.fov = c.fov; cam.aspect = w / h; cam.near = c.near || 1; cam.far = c.far || 3000; cam.updateProjectionMatrix(); cam.updateMatrixWorld();
    const jx = (hal(i + 1, 2) - .5) * 1.3, jy = (hal(i + 1, 3) - .5) * 1.3, e = cam.projectionMatrix.elements; e[8] += jx * 2 / w + ((c.cx ?? 540) - 540) / 540; e[9] += jy * 2 / h - (1 - 2 * (c.cy ?? 805) / 1920); cam.projectionMatrixInverse.copy(cam.projectionMatrix).invert(); U0.VP.value = new T.Matrix4().multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); U0.eye.value.copy(cam.position);
    const kd = V3(look.key).normalize(), kf = fr3(kd.toArray()), a = 6.2832 * hal(i + 1, 2), rr = look.soft * Math.sqrt((i + .5) / n); const ju = new T.Vector3(rr * Math.cos(a), rr * Math.sin(a), 1).applyMatrix3(kf).normalize(); U0.keyD.value.copy(ju);
    U0.foc.value.set(...look.focus, look.fr); const F = V3(look.focus), fr = look.fr; lcam.left = -fr; lcam.right = fr; lcam.top = fr; lcam.bottom = -fr; lcam.near = 1; lcam.far = fr * 6 + 200; lcam.position.copy(F).addScaledVector(ju, fr * 3 + 100); lcam.lookAt(F); lcam.updateProjectionMatrix(); lcam.updateMatrixWorld(); const LP = new T.Matrix4().multiplyMatrices(lcam.projectionMatrix, lcam.matrixWorldInverse); U0.shBias.value = fr / (fr * 6 + 200) * (3.2 / RT.sm) * 1.2;
    if (i % reuse == 0) { U0.LP.value = LP; drawDepth(RT.sh, LP); drawDepth(RT.pre, U0.VP.value); }
    aoM.uniforms.tD.value = RT.pre.depthTexture; aoM.uniforms.iP.value = cam.projectionMatrixInverse; aoM.uniforms.P.value = cam.projectionMatrix; aoM.uniforms.res.value.set(RT.pre.width, RT.pre.height); aoM.uniforms.rad.value = look.ao; aoM.uniforms.seed.value = i + 1; quad(aoM, RT.ao);
    R.setRenderTarget(RT.main); R.clear(); quad(bgM, RT.main); R.setRenderTarget(RT.main); R.render(scene, cam);
    cpM.uniforms.t.value = RT.main.texture; cpM.uniforms.w.value = 1 / n; quad(cpM, RT.acc);
  }
  const b = RT.b, bw = b[0].width, bh = b[0].height, bl = (s, t, x, y, th) => { blM.uniforms.t.value = s.texture; blM.uniforms.d.value.set(x / bw, y / bh); blM.uniforms.th.value = th; quad(blM, t); };
  bl(RT.acc, b[0], .8, 0, 1.35); bl(b[0], b[1], 0, .8, 0); bl(b[1], b[2], 3, 0, 0); bl(b[2], b[3], 0, 3, 0);
  const u = outM.uniforms; u.t.value = RT.acc.texture; u.b1.value = b[1].texture; u.b2.value = b[3].texture; u.res.value.set(w, h); u.expo.value = look.expo ?? 1; u.fade.value = look.fade ?? 0; quad(outM, null);
  const px = new Uint8Array(w * h * 4); gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px); if (url) await fetch(url, { method: 'POST', body: px }); return n;
};
await load(); window.ready = true;
