"""All GLSL. Sub-frame: shadow map -> G-buffer -> light -> ghost/flow/fire on top -> accumulate. Then post()."""
COMMON = '''#version 450
#define PI 3.14159265
float ignm(vec2 p,float k,float m){return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))+k*m);}
float ign(vec2 p,float k){return ignm(p,k,.61803399);} // stratified over sub-frames
vec3 heat(float T){T=clamp(T,0.,1.3);return vec3(5.5*pow(T,1.7),2.7*pow(T,3.1),1.5*pow(T,5.6));}
'''

FS_VS = '''#version 450
out vec2 uv; void main(){vec2 p=vec2((gl_VertexID<<1)&2,gl_VertexID&2);uv=p;gl_Position=vec4(p*2.-1.,0,1);}'''

MESH_VS = '''#version 450
layout(location=0) in vec3 p; layout(location=1) in vec3 n; layout(location=2) in vec3 t;
uniform mat4 VP; uniform float a0,da; uniform vec3 off; uniform float grow; uniform vec3 flare; // radius change (m) reached between x = flare.y and flare.z
 uniform vec4 bend; // tip shift along x and z, between radii z and w
out vec3 vP; out vec3 vN; out vec3 vT; out vec3 vO; flat out float vI;
void main(){ float a=a0+da*float(gl_InstanceID),c=cos(a),s=sin(a);
 vec3 q=p,m=n; if(grow!=1.) q.yz*=grow; if(flare.x!=0.) q.yz+=normalize(q.yz)*flare.x*smoothstep(flare.y,flare.z,q.x);
 if(bend.x!=0.||bend.y!=0.){ float h=bend.w-bend.z,u=max((length(p.yz)-bend.z)/h,0.),f=u*u,g=2.*u/h; vec2 b=bend.xy; q.x+=b.x*f; q.z+=b.y*f; q.y-=dot(b,b)*.667*u*u*u/h; m.y-=(b.x*n.x+b.y*n.z)*g; }
 q=vec3(q.x,q.y*c-q.z*s,q.y*s+q.z*c)+off;
 vP=q; vN=vec3(m.x,m.y*c-m.z*s,m.y*s+m.z*c); vT=t; vO=p; vI=float(gl_InstanceID);
 gl_Position=VP*vec4(q,1);}'''

# drilled sheet: rows of round holes at (x, count, radius, first angle) in metres around the axis
PERF = '''
uniform vec4 holes[8]; uniform int nholes;
float perfd(vec3 T,vec3 q){ if(nholes==0||T.z>.5) return 1.; float r=length(q.yz),m=1.; for(int i=0;i<nholes;i++){ float dx=q.x-holes[i].x; if(abs(dx)>.02) continue; float p=6.2831853/holes[i].y;
 m=min(m,length(vec2(dx,(fract((T.y-holes[i].w)/p+.5)-.5)*p*r))-holes[i].z);} return m;}
'''

SHADOW_FS = '''#version 450
#define PI 3.14159265
in vec3 vT; in vec3 vO;
''' + PERF + 'void main(){ if(perfd(vT,vO)<0.) discard; }'

GBUF_FS = COMMON + '''
in vec3 vP; in vec3 vN; in vec3 vT; in vec3 vO; flat in float vI;
layout(location=0) out vec4 gA; layout(location=1) out vec4 gN; layout(location=2) out vec4 gE;
uniform vec3 eye; uniform mat3 V3; uniform float subk,subf;
uniform vec4 mat;  uniform float rough,brush,brushf,smudge; uniform vec4 cmat; uniform float crough;
uniform float firelit,drill,edge; uniform vec4 frow[8]; uniform float accent,glow,fade,ghost; uniform vec3 gdir; uniform int feat; uniform float film,ftime;
uniform sampler3D nz;
''' + PERF + '''
float h1(float x){return fract(sin(x*127.1)*43758.5453);}
float n1(float x){float i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(h1(i),h1(i+1.),f);}
void main(){
 if(fade<1.||ghost>0.){ float th=fract(ign(gl_FragCoord.xy,0.)+subf); if(th>=fade*(1.-ghost)) discard; }
 float pd=perfd(vT,vO); if(pd<0.) discard;
 vec3 N=normalize(vN), V=normalize(eye-vP);
 if(dot(N,V)<0.) N=-N;
 bool cut=vT.z>.5; float lit=firelit;
 vec4 M=cut?cmat:mat; float r=cut?crough:rough; vec3 alb=M.rgb; float met=M.a;
 vec3 tx=texture(nz,vO*1.7).rgb;
 r*=1.+smudge*(tx.x-.5)*1.6; alb*=1.+smudge*.35*(tx.y-.5);
 float br=cut?.05:brush; vec3 e=vec3(0);
 float T=glow;
 if(br>0.){
  float x=cut?vP.y*1.0+vP.z:vT.x; float f=brushf;
  float g=n1(x*f)+.6*n1(x*f*2.7+7.)+.5*n1(x*f*.23+3.)-1.05;
  vec3 D=cut?vec3(0,.7,.7):(length(vN.yz)>.02?normalize(cross(vN,vec3(0,-vP.z,vP.y))):vec3(1,0,0));
  if(feat==1) D=vec3(0,vP.y,vP.z)/length(vP.yz);
  N=normalize(N+D*(g*br+(ign(gl_FragCoord.xy,subk)-.5)*br*.8)); alb*=1.+g*br*1.2;
 }
 if(nholes>0&&!cut){ float w=vO.x*6.2832/.0155; N=normalize(N+vec3(.30*cos(w),0,0)); alb*=(.62+.75*tx.x)*(.80+.20*sin(w)); if(pd<.0014) alb*=.4; }
 if(feat==3){ // spinner spiral
   float a=atan(vO.z,vO.y),q=length(vO.yz); float s=fract(a/(2.*PI)-q*4.6); float w=smoothstep(.0,.012,s)*smoothstep(.13,.118,s)*smoothstep(.035,.05,q);
   alb=mix(alb,vec3(.86),w); met=mix(met,0.,w); r=mix(r,.35,w); }
 if(feat==2&&!cut){ // cooled blade: u along chord (0 = nose), v span; rows of film holes
   float eff=0.,hole=1e3;
   for(int k=0;k<8;k++){ vec4 q=frow[k]; float sg=sign(q.x),s0=abs(q.x),n=(vT.y-q.y)/q.z; if(sg*vT.x<0.&&s0>.05) continue; float ss=(sg*vT.x<0.)?-abs(vT.x):abs(vT.x);
     float id=clamp(floor(n+.5),0.,q.w-1.); float dy=(n-id)*q.z*COOLS,dx=ss-s0; float l=length(vec2(dx*(s0<.08?1.:.6),dy*(s0<.08?.6:1.)))/COOLR; hole=min(hole,l);
     if(dx>0.){ float w=COOLR*(1.2+dx*5.); float y=dy+.003*sin(dx*22.+id*2.+ftime*5.); float in_=smoothstep(-1.7,-.8,n)*smoothstep(q.w+2.2,q.w+.6,n);
       eff=max(eff,exp(-y*y/(w*w))/(1.+dx*.45)*smoothstep(0.,.02,dx)); eff=max(eff,in_*.74/(1.+dx*.30)*smoothstep(.0,.10,dx)); } }
   if(vT.y>.02&&vT.y<.98){ float ho=smoothstep(1.,.86,hole)*drill; alb=mix(alb,vec3(.012),ho); met*=1.-ho; r=mix(r,.7,ho);
     float rim=smoothstep(1.5,1.12,hole)*(1.-ho)*drill; r=mix(r,.22,rim*.7); alb*=1.+.35*rim; T*=1.-ho; eff*=1.-ho; }
   T*=1.-film*clamp(eff*1.5,0.,1.);
   T*=(.66+.34*clamp(-vT.z,0.,1.)+.22*smoothstep(.25,.0,abs(vT.x)))*(.86+.28*tx.y); 
   e+=vec3(.10,.30,.62)*film*eff*.16;
 } else if(glow>0.){ T*=(.72+.5*dot(gdir,vec3(vT.y,1.-vT.x,tx.z)))*(.86+.28*tx.y); }
 if(cut) T*=.45;
 if(T>0.) e+=heat(T)*(.55+.45*max(dot(N,V),0.));
 float acc=(edge>.5&&!cut)?0.:accent; // edge: only the cut faces take the accent
 if(acc>0.){ float a=acc; alb=mix(alb,vec3(1.,.47,.13)*(cut?.8:1.),a); met=mix(met,.25,a); r=mix(r,.40,a); e=mix(e,vec3(1.,.42,.10)*.045,a); }
 if(feat==4&&!cut){ // timing marks, so a smooth shaft is seen to turn
   float w=fract(atan(vO.z,vO.y)/(2.*PI)*3.+vO.x*1.1); float k=smoothstep(0.,.02,w)*smoothstep(.26,.24,w); alb*=1.-.80*k; r=mix(r,.5,k); e*=1.-.8*k; }
 gA=vec4(clamp(alb,0.,1.),met); gN=vec4(V3*N,clamp(r,.06,1.)); gE=vec4(e,acc*.98+2.*floor(lit*10.+.5));
}'''

ENV = '''
// studio: y up, soft boxes. s = blur of the box edge.
float box(vec3 d,vec3 c,vec3 ax,vec3 ay,vec2 h,float s){ float z=dot(d,c); if(z<=.02) return 0.; vec2 q=vec2(dot(d,ax),dot(d,ay))/z;
 vec2 k=smoothstep(h+s,h-s,abs(q)); return k.x*k.y; }
vec3 studio(vec3 d){
 vec3 c=mix(vec3(.012,.014,.018),vec3(.055,.064,.080),smoothstep(-.5,1.,d.y));
 c+=vec3(.03,.027,.024)*smoothstep(-.2,-1.,d.y);
 vec3 a,x,y;
 #define SB(P,W,H,S,COL) a=normalize(P); x=normalize(cross(vec3(0,1,.001),a)); y=cross(a,x); c+=COL*box(d,a,x,y,vec2(W,H),S);
 SB(vec3(-.25,1.,.35),.75,.42,.10,vec3(5.6,5.7,5.9))       // big overhead
 SB(vec3(-1.,.25,.55),.16,.95,.05,vec3(4.2,4.5,5.0))        // tall strip, left
 SB(vec3(1.,.10,.35),.12,1.0,.05,vec3(2.6,2.9,3.4))        // thin strip, right
 SB(vec3(.55,.35,-1.),.55,.14,.05,vec3(4.6,4.9,5.4))        // rim behind
 SB(vec3(-.6,-.1,-1.),.12,.8,.05,vec3(3.4,3.7,4.3))         // rim behind left
 SB(vec3(.15,.12,1.),.60,.34,.30,vec3(.95,.98,1.03))         // weak front fill
 SB(vec3(.2,-1.,.4),.8,.25,.2,vec3(.34,.30,.26))            // low bounce
 return c; }
'''
ENV_FS = COMMON + ENV + '''
in vec2 uv; out vec4 o; uniform float R;
void main(){ float ph=(uv.x-.5)*2.*PI, th=uv.y*PI; vec3 N=vec3(sin(th)*sin(ph),cos(th),sin(th)*cos(ph));
 if(R<.01){o=vec4(studio(N),1);return;}
 vec3 u=normalize(cross(abs(N.y)<.9?vec3(0,1,0):vec3(1,0,0),N)),v=cross(N,u); float a=R*R; vec3 s=vec3(0); float w=0.;
 const int M=220; for(int i=0;i<M;i++){ float e1=(float(i)+.5)/float(M),e2=fract(float(i)*.61803399);
  float ct=sqrt((1.-e1)/(1.+(a*a-1.)*e1)),st=sqrt(1.-ct*ct),f=2.*PI*e2; vec3 H=st*cos(f)*u+st*sin(f)*v+ct*N; vec3 L=2.*dot(N,H)*H-N;
  float nl=dot(N,L); if(nl>0.){s+=studio(L)*nl;w+=nl;} } o=vec4(s/w,1);}'''

LIGHT_FS = COMMON + '''
in vec2 uv; out vec4 o;
uniform sampler2D gA,gN,gE,gZ,prev; uniform sampler3D env; uniform sampler2DShadow sh;
uniform mat4 iP,iVP,SM,P; uniform mat3 V2S; uniform vec3 Lv; uniform vec3 Lcol; uniform float envk,aoR,subk,dim,havePrev; uniform vec2 res; uniform vec3 bg0,bg1; uniform vec2 bgc;
uniform int nl; uniform float flr; uniform mat3 V2W; uniform float nb; uniform vec4 fl[6]; uniform vec3 flc[6]; uniform int nao,nssr;
vec3 E(vec3 d,float r){ d=V2S*d; return texture(env,vec3(atan(d.x,d.z)/(2.*PI)+.5,acos(clamp(d.y,-1.,1.))/PI,(sqrt(clamp((r-.0),0.,1.))*7.+.5)/8.)).rgb; }
vec3 vp(vec2 u,float d){ float z=-P[3][2]/((2.*d-1.)+P[2][2]); vec2 n=u*2.-1.; return vec3((n.x*-z-P[2][0]*z-P[3][0])/P[0][0],(n.y*-z-P[2][1]*z-P[3][1])/P[1][1],z);}
void main(){
 ivec2 ip=ivec2(gl_FragCoord.xy); float d=texelFetch(gZ,ip,0).r;
 if(d>=1.){ vec2 q=(uv-bgc)*vec2(res.x/res.y,1.); float g=exp(-dot(q,q)*5.5); vec3 c=mix(bg0,bg1,g); o=vec4(c*mix(1.,.62,dim),1); return; }
 vec4 A=texelFetch(gA,ip,0),NR=texelFetch(gN,ip,0),EM=texelFetch(gE,ip,0);
 vec3 X=vp(uv,d),N=normalize(NR.xyz),V=normalize(-X); float r=NR.w,met=A.a; vec3 alb=A.rgb;
 float nv=max(dot(N,V),.02); vec3 F0=mix(vec3(.04),alb,met);
 // ambient occlusion: two radii, rotated per pixel and per sub-frame
 float rn=ign(gl_FragCoord.xy,subk), oc=0.; float R0=aoR*(mod(subk,2.)<.5?1.:.33); float px=R0*P[1][1]*.5*res.y/-X.z; px=min(px,.22*res.y);
 for(int i=0;i<nao;i++){ float f=(float(i)+rn)/float(nao); float a=2.*PI*(rn+float(i)*.61803); vec2 q=gl_FragCoord.xy+vec2(cos(a),sin(a))*px*f; ivec2 iq=ivec2(q);
  if(iq.x<0||iq.y<0||iq.x>=int(res.x)||iq.y>=int(res.y)) continue; float dd=texelFetch(gZ,iq,0).r; if(dd>=1.) continue;
  vec3 v=vp((vec2(iq)+.5)/res,dd)-X; float l2=dot(v,v); oc+=max(dot(v,N)/sqrt(l2+1e-7)-.12,0.)*clamp(1.-l2/(R0*R0*1.6),0.,1.); }
 float ao=clamp(1.-2.1*oc/float(nao),0.,1.);
 // environment
 vec3 Rf=reflect(-V,N); Rf=normalize(mix(Rf,N,r*r*.4));
 vec4 c0=r*vec4(-1.,-.0275,-.572,.022)+vec4(1.,.0425,1.04,-.04); float a004=min(c0.x*c0.x,exp2(-9.28*nv))*c0.x+c0.y; vec2 ab=vec2(-1.04,1.04)*a004+c0.zw;
 vec3 Fs=F0*ab.x+ab.y; float so=clamp(pow(nv+ao,exp2(-12.*r-1.))-1.+ao,0.,1.);
 vec3 spec=E(Rf,r)*envk; vec3 dark=alb*vec3(.050,.054,.060)*envk;
 // screen-space reflection: one jittered ray per sub-frame
 if(nssr>0&&havePrev>.5&&r<.62){ float j=ign(gl_FragCoord.yx+17.,subk); vec3 rj=vec3(ignm(gl_FragCoord.xy+43.,subk,.8191725),ignm(gl_FragCoord.yx+7.,subk,.6710436),ignm(gl_FragCoord.xy+31.,subk,.5497005))-.5;
  vec3 D=normalize(Rf+rj*r*r*1.5); if(dot(D,N)>0.){ float t=.02,k=1.55; t*=1.+j*.7; float hit=0.; vec2 hu;
   for(int i=0;i<nssr;i++){ vec3 Q=X+N*.004+D*t; if(Q.z>-.05) break; vec4 cp=P*vec4(Q,1); vec2 u=cp.xy/cp.w*.5+.5; if(u.x<0.||u.y<0.||u.x>1.||u.y>1.) break;
    float zz=vp(u,textureLod(gZ,u,0.).r).z; float dz=zz-Q.z; if(dz>0.&&dz<t*.75+.02){hit=1.;hu=u;break;} t*=k; }
   if(hit>.5){ vec2 b=min(hu,1.-hu); hit*=smoothstep(0.,.05,min(b.x,b.y)); spec=mix(spec,min(textureLod(prev,hu,0.).rgb,vec3(3.)),hit*(1.-smoothstep(.4,.62,r))); so=mix(so,1.,.75*hit); } } }
 vec3 c=mix(dark,spec,so)*Fs + E(N,1.)*envk*alb*(1.-met)*ao;
 // key light with shadow map
 vec4 W=iVP*vec4(uv*2.-1.,d*2.-1.,1); W/=W.w; vec4 S=SM*vec4(W.xyz+V2W*N*nb,1); vec3 s3=S.xyz*.5+.5; float s=1.; if(all(greaterThan(s3,vec3(0)))&&all(lessThan(s3,vec3(1)))) s=texture(sh,vec3(s3.xy,s3.z-.0016));
 float nl_=dot(N,Lv); if(nl_>0.&&s>0.){ vec3 H=normalize(Lv+V); float nh=max(dot(N,H),0.),a=max(r*r,.02),q=nh*nh*(a*a-1.)+1.; float D=a*a/(PI*q*q); float k=a*.5; float G=1./((nl_*(1.-k)+k)*(nv*(1.-k)+k)*4.);
  vec3 F=F0+(1.-F0)*pow(1.-max(dot(V,H),0.),5.); c+=Lcol*s*nl_*(alb*(1.-met)/PI+min(D*G,14.)*F); }
 float lit=floor(EM.a*.5)/10., acc=clamp((EM.a-20.*lit)/.98,0.,1.);
 // light thrown by the fire
 for(int i=0;i<nl;i++){ vec3 l=fl[i].xyz-X; float l2=dot(l,l); l/=sqrt(l2); float n=max(dot(N,l)*.92+.08,0.)*exp(-l2/(flr*flr)); vec3 H=normalize(l+V); float nh=max(dot(N,H),0.); float a=max(r*r,.24),q=nh*nh*(a*a-1.)+1.;
  c+=lit*flc[i]*fl[i].w/(l2+.03)*n*(.25+.75*ao)*(alb*.45/PI+.18*a*a/(PI*q*q)*F0); }
  
 c+=EM.rgb;
 if(dim>0.){ float L=dot(c,vec3(.25,.6,.15)); vec3 g=mix(c,vec3(L)*vec3(.82,.92,1.1),.75)*.34; c=mix(c,g,dim*(1.-acc)); }
 o=vec4(min(c,vec3(24.)),1);
}'''

GHOST_FS = COMMON + '''
in vec3 vP; in vec3 vN; in vec3 vT; in vec3 vO; out vec4 o; uniform vec3 eye; uniform float ghost,fade,dim; uniform vec3 gcol; uniform int feat; uniform float cools,coolr; uniform vec4 frow[8]; uniform sampler3D env; uniform mat3 W2S;
void main(){ vec3 N=normalize(vN),V=normalize(eye-vP); float nv=abs(dot(N,V)); if(dot(N,V)<0.)N=-N; vec3 R=W2S*reflect(-V,N);
 vec3 e=texture(env,vec3(atan(R.x,R.z)/(2.*PI)+.5,acos(clamp(R.y,-1.,1.))/PI,2.2/8.)).rgb; float f=pow(1.-nv,2.6);
 float rg=0.; if(feat==2&&vT.z<.5){ float h=1e3; for(int i=0;i<8;i++){ vec4 q=frow[i]; if(q.x*vT.x<0.&&abs(q.x)>.05) continue; float n=(vT.y-q.y)/q.z,id=clamp(floor(n+.5),0.,q.w-1.); h=min(h,length(vec2(abs(vT.x)-abs(q.x),(n-id)*q.z*cools))/coolr); } rg=smoothstep(.75,1.,h)*smoothstep(1.45,1.1,h); }
 if(feat==4){ float w=fract(atan(vO.z,vO.y)/(2.*PI)*3.+vO.x*1.1); rg=max(rg,.8*smoothstep(0.,.02,w)*smoothstep(.26,.24,w)*step(dot(vN,V),1.)); }
 float k=ghost*fade; e+=rg*vec3(1.6,2.2,3.); f=max(f,rg*.5); o=vec4((e*(.022+.22*f)+gcol*(.015+.42*f))*k*mix(1.,.45,dim),1.-k*(.04+.22*f)); }'''

# flow: each path is a row of the texture (xyz, temperature), columns equally spaced in time
FLOW_VS = COMMON + '''
uniform sampler2D paths; uniform mat4 VP; uniform vec3 eye; uniform float time,rate,len,width,npath,per; uniform vec2 pxs;
out vec4 vC; out vec2 vU; uniform int segs; uniform float alpha; uniform vec4 clipx; uniform float reveal; // reveal: how far along the paths the air has got (0..1)
vec4 at(float s,float row){return textureLod(paths,vec2(s,(row+.5)/npath),0.);}
vec3 tcol(float T){ // <0 cold .. 1 squeezed .. 2 burning .. 3 white hot
 vec3 a=vec3(.36,.82,1.4),b=vec3(.10,.24,1.5),c=vec3(.42,.20,1.55),d=vec3(1.9,.62,.10),e=vec3(2.4,1.5,.62);
 if(T<.6) return mix(a,b,clamp(T/.6,0.,1.)); if(T<1.) return mix(b,c,(T-.6)/.4); if(T<1.35) return mix(c,d,smoothstep(1.,1.35,T)); if(T<2.) return d; return mix(d,e,clamp(T-2.,0.,1.)); }
float h(float n){return fract(sin(n*91.345+3.7)*47453.545);}
void main(){ float id=float(gl_InstanceID),row=mod(id,npath),k=floor(id/npath); float r1=h(id+.1),r2=h(id*1.7+9.),r3=h(id*2.3+4.);
 int v=gl_VertexID; float u=float(v/2)/float(segs),side=float(v&1)*2.-1.;
 float L=len*mix(.55,1.5,r1); float head=fract((k+r2)/per+time*rate*mix(.92,1.08,r3))*(1.+L); float s=head-L*(1.-u);
 float sc=clamp(s,0.,1.); vec4 a=at(sc,row); vec4 b=at(min(sc+.008,1.),row),b0=at(max(sc-.008,0.),row);
 vec3 T=b.xyz-b0.xyz+1e-6; vec3 V=eye-a.xyz; vec3 S=normalize(cross(T,V)+1e-7); float D=length(V);
 float w=width*mix(.45,1.6,r3*r3)*(.35+.65*smoothstep(0.,.8,u)); float mn=D*pxs.x*.9; float kk=min(w/mn,1.); w=max(w,mn);
 float al=alpha*pow(u,1.5)*smoothstep(1.,.93,u)*kk*mix(.45,1.35,r2); al*=smoothstep(0.,.04,s)*smoothstep(1.,.95,s);
 if(a.x<clipx.x||a.x>clipx.y) al=0.; if(s<0.||s>1.) al=0.; al*=smoothstep(reveal,reveal-.04,s); al*=smoothstep(w*8.,w*30.,D);   // no streak pops up right at the lens

 vC=vec4(tcol(a.w)*al,al); vU=vec2(side,u); gl_Position=VP*vec4(a.xyz+S*side*w,1); }'''
FLOW_FS = '''#version 450
in vec4 vC; in vec2 vU; out vec4 o; uniform float dim; void main(){ if(vC.a<=.0005||vC.a>2.||abs(vU.x)>1.) discard;   /* sliver triangles can extrapolate to huge values */ float d=1.-vU.x*vU.x; float g=d*d; o=vec4(vC.rgb*(g+.55*g*g*g*g)*mix(1.,.5,dim),1.-.25*min(vC.a*g,1.)); }'''

# fire in an annulus around the x axis. table: (r_in, r_out, density, temperature) over x0..x1
FIRE_FS = COMMON + '''
in vec2 uv; out vec4 o; uniform sampler2D gZ; uniform sampler3D nz; uniform sampler2D tab; uniform mat4 iVP; uniform vec3 eye; uniform vec4 box; // x0,x1,rmax,xs(source)
uniform float clock,smoke; uniform float ft,subk,scale,stretch,swirl,erode,dens,bright,two; uniform int steps; uniform float dim; uniform vec2 jres; uniform vec4 sect,cells; uniform vec3 wall; // solid wall: inner radius between x = wall.y and wall.z uniform vec2 frame; 
void main(){ ivec2 ip=ivec2(uv*jres); float d=texelFetch(gZ,ip,0).r; vec4 a=iVP*vec4(uv*2.-1.,d*2.-1.,1),b=iVP*vec4(uv*2.-1.,-1.,1); vec3 q=a.xyz/a.w; vec3 ro=eye; vec3 rd=q-ro; float tm=length(rd); rd/=tm;
 // cylinder and slab
 float A=dot(rd.yz,rd.yz),B=dot(ro.yz,rd.yz),C=dot(ro.yz,ro.yz)-box.z*box.z; float D=B*B-A*C; o=vec4(0,0,0,1); if(D<=0.) return; D=sqrt(D);
 float t0=(-B-D)/A,t1=(-B+D)/A; float x0=(box.x-ro.x)/rd.x,x1=(box.y-ro.x)/rd.x; t0=max(max(t0,min(x0,x1)),.02); t1=min(min(t1,max(x0,x1)),tm); if(t1<=t0) return;
 float dt=(t1-t0)/float(steps); dt=max(dt,.008); float j=ign(gl_FragCoord.xy,subk); vec3 L=vec3(0); float Tr=1.;
 for(int i=0;i<steps;i++){ float t=t0+dt*(float(i)+j); if(t>t1) break; vec3 p=ro+rd*t; float r=length(p.yz); vec4 k=textureLod(tab,vec2((p.x-box.x)/(box.y-box.x),.5),0.); if(r>k.y*1.25||r<k.x*.8||k.z<=.001) continue;
  float s=p.x-box.w; float sg=two>.5?(smoothstep(-.22,.22,s)>fract(j*7.31+float(i)*.618)?1.:-1.):1.;   // both ways: the two streams cross-fade at the source
 float adv=sg*ft; // distance travelled
  float an=swirl*(p.x-box.w)*sg; float cs=cos(an),sn=sin(an); vec3 y=vec3((p.x-adv)*stretch,p.y*cs-p.z*sn,p.y*sn+p.z*cs)*scale;
  vec3 n0=textureLod(nz,y*.5+vec3(0,clock*.07,0),0.).rgb; vec3 n1=textureLod(nz,y+vec3(-.35*adv*scale*stretch*.3,0,0)+(n0-.5)*.34,0.).rgb;
  float n=n0.x*.55+n1.y*.45; n=n*.72+.28*textureLod(nz,y*2.7+(n1-.5)*.3,0.).z;
  if(p.x>wall.y&&p.x<wall.z){ if(r>=wall.x) continue; k.z*=smoothstep(wall.x,wall.x*.955,r); }
  if(sect.w<1.){ float da=abs(mod(atan(p.z,p.y)-sect.x+3.*PI,2.*PI)-PI); k.z*=mix(sect.w,1.,smoothstep(sect.y,sect.y-sect.z,da+(n0.z-.5)*.25)); if(k.z<=.003) continue; }
  float mid=.5*(k.x+k.y),hw=.5*(k.y-k.x); float e=abs(r-mid)/hw; if(k.x<.002) e=r/k.y;
  if(cells.x>0.){ float c=.5-.5*cos((atan(p.z,p.y)-cells.y)*2.*PI/cells.x); e+=c*cells.z*(1.-smoothstep(0.,cells.w,p.x-box.w)); }
  float far=clamp(1.-k.w,0.,1.); float th=.40+erode*(.10+.30*far); float body=1.-e*e; float rho=clamp((n-th+.17*body*(1.-.6*far))*5.,0.,1.)*smoothstep(1.22,.80,e+(n1.x-.5)*.5)*k.z; if(rho<=.002) continue;
  float T=clamp(k.w*(.40+.70*smoothstep(.0,1.,rho)*(.50+.50*body)+.85*(n-.5)+.35*(n0.y-.5)),0.,1.15);
  vec3 em=vec3(5.2*pow(T,1.45),2.05*pow(T,2.9),.34*pow(T,5.5))*bright; em=mix(em,vec3(.36,.39,.45)*(.15+1.4*n0.y),smoke); float ab=rho*dens*dt; L+=Tr*em*ab*1.7; Tr*=exp(-ab*.55); if(Tr<.03) break; }
 o=vec4(L*mix(1.,.35,dim),Tr);}'''

BLIT_FS = '''#version 450
in vec2 uv; out vec4 o; uniform sampler2D t; uniform float k; void main(){o=texture(t,uv)*vec4(vec3(k),1);}'''
ACC_FS = '''#version 450
in vec2 uv; out vec4 o; uniform sampler2D t; void main(){vec3 c=texelFetch(t,ivec2(gl_FragCoord.xy),0).rgb; o=vec4(any(isnan(c))?vec3(0):clamp(c,0.,60.),1);}'''
DOWN_FS = '''#version 450
in vec2 uv; out vec4 o; uniform sampler2D t; uniform vec2 px; uniform float k,first;
vec3 f(vec2 d){vec3 c=texture(t,uv+d*px).rgb*k; if(first>.5){float l=max(c.r,max(c.g,c.b)); c*=smoothstep(.75,2.6,l);} return c;}
void main(){o=vec4((f(vec2(-1))+f(vec2(1,-1))+f(vec2(-1,1))+f(vec2(1)))*.25,1);}'''
UP_FS = '''#version 450
in vec2 uv; out vec4 o; uniform sampler2D t; uniform vec2 px; uniform float k;
void main(){vec3 c=vec3(0);for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++)c+=texture(t,uv+vec2(i,j)*px).rgb*(2.-abs(float(i)))*(2.-abs(float(j)));o=vec4(c/16.*k,1);}'''
POST_FS = COMMON + '''
in vec2 uv; out vec4 o; uniform sampler2D t,bl; uniform float k,expo,bloom,sat,contrast,vig,grain,seed; uniform vec2 res;
vec3 agx(vec3 v){ const mat3 m=mat3(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104);
 v=m*max(v,1e-10); v=clamp(log2(v),-12.47393,4.026069); v=(v+12.47393)/16.5; vec3 x2=v*v,x4=x2*x2; v=15.5*x4*x2-40.14*x4*v+31.96*x4-6.868*x2*v+.4298*x2+.1191*v-.00232;
 float l=dot(v,vec3(.2126,.7152,.0722)); v=pow(max(v,0.),vec3(contrast)); v=l+sat*(v-l)+ (pow(max(l,0.),contrast)-l)*0.;
 const mat3 n=mat3(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116); return clamp(n*v,0.,1.);}
float hs(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233))+seed)*43758.5453);}
uniform sampler2D gN,gZ; uniform float clean;
vec3 filtered(ivec2 p){ // 3x3, stays on one surface: hides the sub-frame dither of reflections and occlusion
 vec3 c0=texelFetch(t,p,0).rgb; if(clean<=0.) return c0; float z0=texelFetch(gZ,p,0).r; if(z0>=1.) return c0; vec3 n0=texelFetch(gN,p,0).xyz; vec3 s=log(c0+.02*1./k)*2.; float w=2.; float zz=1.-z0;
 for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){ if(i==0&&j==0) continue; ivec2 q=clamp(p+ivec2(i,j),ivec2(0),ivec2(res)-1); float zq=1.-texelFetch(gZ,q,0).r; vec3 n=texelFetch(gN,q,0).xyz;
  float g=(i==0||j==0?1.:.7)*pow(max(dot(n,n0),0.),24.)*exp(-abs(zq-zz)/zz*160.); s+=g*log(texelFetch(t,q,0).rgb+.02*1./k); w+=g; }
 return mix(c0,exp(s/w)-.02*1./k,clean); }
void main(){ vec3 c=max(filtered(ivec2(gl_FragCoord.xy)),0.)*k; vec3 b=texture(bl,uv).rgb; c+=b*bloom; vec2 q=uv-.5; c*=1.-vig*smoothstep(.18,.85,length(q*vec2(1.,.92))*1.15); c*=expo;
 c=agx(c); float g=hs(gl_FragCoord.xy)-hs(gl_FragCoord.xy+7.3); c+=g*grain*(1.-.6*c); o=vec4(clamp(c,0.,1.),1);}'''
