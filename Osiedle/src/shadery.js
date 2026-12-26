// Wspólne funkcje GLSL
export const COMMON = /* glsl */`
precision highp float; precision highp int; precision highp sampler2D;
#define PI 3.14159265
#define NL 11
uniform vec3 uLampP[NL]; uniform vec4 uLampC[NL];          // xyz kolor*moc/(4pi^2), w: 1 uliczna / 0 parkowa
uniform vec3 uCam; uniform float uTime;
float h11(float p){ p=fract(p*.1031); p*=p+33.33; p*=p+p; return fract(p); }
float h21(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
vec3 h32(vec2 p){ vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973)); q+=dot(q,q.yxz+33.33); return fract((q.xxy+q.yzz)*q.zyx); }
vec3 h33(vec3 p){ p=fract(p*vec3(.1031,.1030,.0973)); p+=dot(p,p.yxz+33.33); return fract((p.xxy+p.yxx)*p.zyx); }
float vn(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); return mix(mix(h21(i),h21(i+vec2(1,0)),f.x),mix(h21(i+vec2(0,1)),h21(i+vec2(1,1)),f.x),f.y); }
float fbm(vec2 p){ float a=0.,s=.5; for(int i=0;i<4;i++){ a+=s*vn(p); p=p*2.03+17.1; s*=.5; } return a; }
vec3 dec(vec3 c,float s){ return c*c*c*s; }
vec3 sky(vec3 d){
  float h=max(d.y,0.); vec3 c=mix(vec3(.078,.066,.060),vec3(.0265,.0285,.0365),1.-exp(-h*4.2));
  vec2 q=d.xz/(h+.22); c*=.90+.22*fbm(q*.8+3.); return c; }
vec3 env(vec3 p,vec3 d){                                       // odbicie: niebo, sylwety, latarnie
  float sil=.17+.05*sin(d.x*9.)+.04*sin(d.z*13.+1.); vec3 c=mix(vec3(.020,.017,.014),sky(d),smoothstep(sil-.03,sil+.03,d.y));
  if(d.y<0.) c=mix(c,vec3(.16,.115,.075),smoothstep(0.,-.15,d.y));
  for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-p; float r2=dot(l,l); float k=dot(d,l/sqrt(r2)); c+=uLampC[i].rgb*(.016*exp((k-1.)*420.)+.16*exp((k-1.)*16000.)); }
  return c; }
`;

export const TEREN_V = /* glsl */`
out vec3 vP; out vec3 vN; out vec2 vU; uniform vec4 uTile;
void main(){ vP=position; vN=normal; vU=vec2((position.x-uTile.x)/uTile.z,(-position.z-uTile.y)/uTile.z); gl_Position=projectionMatrix*viewMatrix*vec4(position,1.); }`;

export const TEREN_F = /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; out vec4 o; uniform sampler2D uT; uniform float uS,uPix,uGlint; uniform vec4 uTile,uDz;
vec2 poza(vec2 u){ if(uDz.z<=uDz.x) return clamp(u,.6/uTile.z,1.-.6/uTile.z); vec2 p=u*uTile.z+uTile.xy; vec4 z=uDz+vec4(-.7,-.7,.7,.7); if(p.x>z.x&&p.x<z.z&&p.y>z.y&&p.y<z.w){ float a=p.x-z.x,b=z.z-p.x,c=p.y-z.y,d=z.w-p.y,m=min(min(a,b),min(c,d)); if(m==a) p.x=z.x; else if(m==b) p.x=z.z; else if(m==c) p.y=z.y; else p.y=z.w; } return (p-uTile.xy)/uTile.z; }
float hh(vec2 p){ return vn(p*26.)*.0066+vn(p*61.+7.)*.0042+vn(p*150.)*.0021+vn(p*390.)*.0010; }
void main(){
  vec3 c=dec(texture(uT,poza(vU)).rgb,uS); vec3 v=uCam-vP; float dist=length(v); v/=dist; vec3 n=normalize(vN); vec2 q=vP.xz;
  float px=dist*uPix;                                          // rozmiar piksela w terenie
  float fd=1.-smoothstep(.0035,.016,px); vec3 nd=n;
  vec3 E=vec3(0.),Ld=vec3(0,.12,0); float W=0.;
  for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-vP; float r2=dot(l,l); vec3 e=uLampC[i].rgb/r2; float w=e.r; Ld+=l/sqrt(r2)*w; W+=w; }
  if(fd>.01){ float e=.0022; float a=hh(q); vec2 g=vec2(hh(q+vec2(e,0))-a,hh(q+vec2(0,e))-a)/e; nd=normalize(n+vec3(-g.x,0,-g.y)*1.0*fd); vec3 L=normalize(Ld); c*=clamp((.30+max(dot(nd,L),0.))/(.30+max(dot(n,L),0.)),.55,1.7); c*=1.+(vn(q*330.)-.5)*.26*fd; }
  // iskry: mikrokryształy w komórkach o rozmiarze dopasowanym do piksela
  float lum=dot(c,vec3(.33)); float sat=(max(c.r,max(c.g,c.b))-min(c.r,min(c.g,c.b)))/(max(c.r,.001)); float snow=smoothstep(.80,.55,sat);
  float lod=log2(max(px*1.15,.0035)/.0035),l0=floor(lod),fr=lod-l0; vec3 S=vec3(0.);
  for(int k=0;k<2;k++){ float cs=.0035*exp2(l0+float(k)); vec2 id=floor(q/cs),f=fract(q/cs)-.5; vec3 r=h32(id+float(k)*19.+l0*7.); vec2 of=(r.xy-.5)*.5; float shape=smoothstep(.42,.12,length(f-of)); vec3 r2=h32(id.yx+31.7); vec3 m=normalize(n+(r2*2.-1.)*vec3(1.1,.4,1.1));
    float s=0.; vec3 sc=vec3(0.);
    for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-vP; float d2=dot(l,l); vec3 h=normalize(l/sqrt(d2)+v); float g=max(dot(h,m),0.); g=exp((g-1.)*520.); sc+=uLampC[i].rgb/d2*g; }
    vec3 hue=.94+.14*cos(6.283*(r2.z+vec3(0.,.33,.67))); S+=sc*hue*shape*(k==0?1.-fr:fr); }
  c+=S*snow*uGlint*40.*smoothstep(.09,.02,px);
  o=vec4(c,1.); }`;

export const ATLAS_V = /* glsl */`
out vec3 vP; out vec2 vU; void main(){ vP=position; vU=uv; gl_Position=projectionMatrix*viewMatrix*vec4(position,1.); }`;
export const ATLAS_F = /* glsl */`
in vec3 vP; in vec2 vU; out vec4 o; uniform sampler2D uT; uniform float uS,uPix;
void main(){ vec3 c=dec(texture(uT,vU).rgb,uS); float px=length(uCam-vP)*uPix; float f=1.-smoothstep(.004,.02,px); if(f>.01){ vec3 n=abs(normalize(cross(dFdx(vP),dFdy(vP)))); vec2 q=n.y>.6?vP.xz:(n.x>n.z?vP.zy:vP.xy); c*=1.+f*((vn(q*95.)-.5)*.24+(vn(q*240.)-.5)*.20); } o=vec4(c,1.); }`;

export const DROBNE_V = /* glsl */`
in vec4 aP; in vec3 aN; in vec3 aC; out vec3 vP; out vec3 vN; out vec3 vC; out float vA; out float vG; uniform vec3 uLo,uHi; uniform float uPix,uSc; uniform float uWind;
void main(){
  vec3 b=mix(uLo,uHi,aP.xyz/65535.); vec3 p=vec3(b.x,b.z,-b.y); float rr=floor(aP.w/256.); vG=mod(aP.w,256.)/255.; float R=rr/2000.; vec3 n=dot(aN,aN)>.01?normalize(aN):vec3(0.,1.,0.); vA=1.;
  if(rr<250.){ float px=length(uCam-p)*uPix; float want=px*.62; if(R<want){ p+=n*(want-R); vA=clamp(R/want*1.15,.06,1.); }
    if(R<.02&&uWind>0.){ float a=(1.-R/.02)*uWind; p+=vec3(sin(uTime*1.3+p.y*.7+p.x*.5),0.,cos(uTime*1.1+p.y*.6))*.012*a*smoothstep(1.,6.,p.y); } }
  vec3 c=aC/255.; vC=c*c*c*uSc; vP=p; vN=n; gl_Position=projectionMatrix*viewMatrix*vec4(p,1.); }`;
export const DROBNE_F = /* glsl */`
in vec3 vP; in vec3 vN; in vec3 vC; in float vA; in float vG; out vec4 o;
void main(){ vec3 c=vC;
  if(vG>.05){ vec3 n=normalize(vN+vec3(0.,1e-4,0.)),v=normalize(vP-uCam); if(dot(n,v)>0.) n=-n; float f=.04+.96*pow(clamp(1.-dot(-v,n),0.,1.),5.); f=mix(f*.35,f+.03,vG); c+=env(vP,reflect(v,n))*f; }
  o=vec4(c,vA); }`;

export const SZYBY_V = /* glsl */`
in vec3 aC; out vec3 vP; out vec2 vU; out vec3 vC; void main(){ vP=position; vU=uv; vC=aC; gl_Position=projectionMatrix*viewMatrix*vec4(position,1.); }`;
export const SZYBY_F = /* glsl */`
in vec3 vP; in vec2 vU; in vec3 vC; out vec4 o; uniform sampler2D uT; uniform float uS;
void main(){ vec3 n=normalize(cross(dFdx(vP),dFdy(vP))),v=normalize(vP-uCam); if(dot(n,v)>0.) n=-n; vec2 id=floor(vU*4.);
  vec3 t=dec(texture(uT,vU).rgb,uS); vec3 c=t*vC; c+=min(t,vec3(1.2))*vec3(.0125,.0130,.0145);
  n=normalize(n+(vec3(vn(vP.xy*1.3+vP.z),vn(vP.zy*1.3+9.),vn(vP.xz+vP.y))-.5)*.035); float f=.05+.95*pow(clamp(1.-dot(-v,n),0.,1.),5.); c=c*(1.-f)+env(vP,reflect(v,n))*f*1.25; o=vec4(c,1.); }`;

export const NIEBO_V = /* glsl */`out vec3 vD; void main(){ vD=position; vec4 p=projectionMatrix*vec4(mat3(viewMatrix)*position,1.); gl_Position=p.xyww; }`;
export const NIEBO_F = /* glsl */`in vec3 vD; out vec4 o; void main(){ o=vec4(sky(normalize(vD)),1.); }`;
export const ZAR_V = /* glsl */`out vec3 vN; out vec3 vP; void main(){ vec4 w=modelMatrix*vec4(position,1.); vP=w.xyz; vN=normalize(mat3(modelMatrix)*normal); gl_Position=projectionMatrix*viewMatrix*w; }`;
export const ZAR_F = /* glsl */`in vec3 vN; in vec3 vP; out vec4 o; uniform vec3 uK; void main(){ o=vec4(uK*(.6+.4*abs(dot(normalize(vN),normalize(uCam-vP)))),1.); }`;

// ---------------------------------------------------------------- post
export const FS_V = /* glsl */`out vec2 vU; void main(){ vU=position.xy*.5+.5; gl_Position=vec4(position.xy,0.,1.); }`;
export const DEPTH = /* glsl */`
uniform sampler2D tD; uniform vec2 uNF; float lin(float z){ return uNF.x*uNF.y/(uNF.y-z*(uNF.y-uNF.x)); }
uniform vec3 uFoc; // K[px promień], odległość ostrości, maks
float coc(float d){ return clamp(uFoc.x*(d-uFoc.y)/d,-uFoc.z,uFoc.z); }`;

export const MGLA_F = DEPTH + /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC; uniform vec3 uRight,uUp,uFwd; uniform vec2 uTan; uniform float uFog;
void main(){ vec3 c=texture(tC,vU).rgb; c=vec3(c.r>=0.?min(c.r,200.):0.,c.g>=0.?min(c.g,200.):0.,c.b>=0.?min(c.b,200.):0.); float z=texture(tD,vU).r; vec3 r=uFwd+uRight*(vU.x*2.-1.)*uTan.x+uUp*(vU.y*2.-1.)*uTan.y; float L=length(r); float T=min(lin(z)*L,260.); vec3 d=r/L;
  float tr=exp(-T*.0024*uFog); vec3 amb=sky(normalize(vec3(d.x,max(d.y,.02),d.z)))*1.0; if(z<1.) c=mix(amb,c,tr);
  vec3 g=vec3(0.);
  for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-uCam; float b=dot(l,d); float h=sqrt(max(dot(l,l)-b*b,0.))+.10; float a=(atan((T-b)/h)+atan(b/h))/h; float y=(d*clamp(b,0.,T)+uCam-uLampP[i]).y; float dn=uLampC[i].w>.5?smoothstep(1.6,-1.2,y/(h+.5)):1.; a*=mix(1.,dn,.65); g+=uLampC[i].rgb*a*exp(-max(b,0.)*.006); }
  float n=.8+.4*vn(d.xy*7.+uTime*.05); c+=g*.00080*uFog*n; o=vec4(c,1.); }`;

export const POL_F = DEPTH + /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC; uniform vec2 uPx;
void main(){ vec3 s=vec3(0.); float W=0.,cn=0.,cf=0.; for(int i=0;i<4;i++){ vec2 u=vU+(vec2(i&1,i>>1)-.5)*uPx; vec3 c=texture(tC,u).rgb; float k=coc(lin(texture(tD,u).r)); float w=1./(1.+max(c.r,max(c.g,c.b))*.25); s+=c*w; W+=w; cn=min(cn,k); cf+=k*.25; } o=vec4(s/W,(cn<-1.?cn:cf)*.5); }`;

export const DOF_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC; uniform vec2 uPx; uniform float uMax,uSq,uAsp; uniform int uN;
float ign(vec2 p){ return fract(52.9829189*fract(dot(p,vec2(.06711056,.00583715)))); }
void main(){ vec4 c0=textureLod(tC,vU,0.); float s0=abs(c0.a); vec3 col=c0.rgb; float tot=1.,nearA=0.; float a=ign(gl_FragCoord.xy)*6.2832; float N=float(uN); vec2 cat=(vU*2.-1.)*vec2(uAsp/2.39,1.)*.42;
  float lod=max(0.,log2(uMax*1.9/sqrt(N))-.6);
  for(int i=0;i<uN;i++){ float r=sqrt((float(i)+.6)/N)*uMax; a+=2.39996323; vec2 q=vec2(cos(a),sin(a)); vec2 u=vU+q*vec2(uSq,1.)*r*uPx; vec4 s=textureLod(tC,u,min(lod,log2(1.+r*.35))); float ss=abs(s.a); if(s.a>c0.a) ss=min(ss,s0*1.6);
    float m=smoothstep(r-1.1,r+.4,ss); vec2 e=q*r/max(ss,1.); m*=smoothstep(1.12,.92,length(e+cat*smoothstep(3.,10.,ss))); float rim=1.+.35*smoothstep(.70,.97,r/max(ss,.5))*smoothstep(5.,14.,ss); if(m>0.) col+=mix(col/tot,s.rgb*rim,m); else col+=col/tot; tot+=1.; if(s.a<-.5) nearA+=m; }
  o=vec4(col/tot,max(s0,smoothstep(0.,.25,nearA/N*uMax*uMax/40.)*4.)); }`;

export const DOFB_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC; uniform vec2 uPx;
void main(){ vec4 c=texture(tC,vU); float k=clamp(c.a*.22,0.,1.6); vec4 s=c*2.; float w=2.; for(int i=0;i<8;i++){ float a=float(i)*.7854+.3; vec4 t=texture(tC,vU+vec2(cos(a)*.6,sin(a))*k*uPx*(1.+float(i&1))); s+=t; w+=1.; } o=s/w; }`;

export const ZLOZ_F = DEPTH + /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC,tB; void main(){ vec3 c=texture(tC,vU).rgb; vec4 b=texture(tB,vU); float k=max(abs(coc(lin(texture(tD,vU).r)))*.5,b.a*.8); o=vec4(mix(c,b.rgb,smoothstep(.35,1.3,k)),1.); }`;

export const SNIEG_V = DEPTH + /* glsl */`
in vec3 position; in vec4 aS; out vec2 vQ; out vec3 vC; flat out vec2 vH; flat out float vR; out float vD2; out vec2 vUV; flat out float vCat;
uniform mat4 viewMatrix,projectionMatrix; uniform vec3 uBox,uOrg,uVel; uniform vec2 uRes; uniform float uFpx,uSq,uShut,uGain; uniform vec3 uCamV; uniform float uFollow;
void main(){
  float t=uTime; vec3 r=aS.xyz; float sp=.75+.5*aS.w; vec3 v=vec3(uVel.x,uVel.y*sp,uVel.z); vec3 sw=vec3(sin(t*.9*sp+aS.w*40.),.25*sin(t*1.7+r.x*30.),cos(t*.8*sp+r.y*50.))*.16;
  vec3 p=r*uBox+v*t+sw; p=mod(p-uOrg,uBox)+uOrg; vec3 c=(viewMatrix*vec4(p,1.)).xyz; float d=-c.z; vD2=d; gl_Position=vec4(2.,2.,2.,1.); vC=vec3(0.); vQ=vec2(0.); vH=vec2(0.); vR=1.; vUV=vec2(0.); vCat=0.;
  if(d<.35) return; vec4 cl=projectionMatrix*vec4(c,1.); vec2 ndc=cl.xy/cl.w; if(abs(ndc.x)>1.25||abs(ndc.y)>1.35) return;
  vec3 rel=(mat3(viewMatrix)*(v+vec3(cos(t*.9*sp+aS.w*40.),0.,-sin(t*.8*sp+r.y*50.))*.14))-uCamV; vec2 st=(rel.xy+c.xy/d*rel.z)/d*uFpx*uShut*.5;             // smuga ruchu w pikselach
  float R=(.0016+.0026*pow(fract(aS.w*7.31),2.)); float rp=R/d*uFpx; float k=abs(uFoc.x*(d-uFoc.y)/d); k=min(k,uFoc.z*1.6); float rr=max(sqrt(rp*rp+k*k),.62);
  vec3 E=vec3(.020,.019,.021); vec3 vd=normalize(p-uCam); float ph=t*(3.+9.*fract(aS.w*13.7))+aS.w*90.; float gl=pow(max(cos(ph),0.),36.); vec3 hue=1.+(.02+.16*exp(-k*.5))*cos(6.283*(fract(aS.w*31.)+vec3(0.,.33,.67)));
  for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-p; float r2=dot(l,l)+.12; float cs=dot(vd,l/sqrt(r2)); float hg=.55+2.6*pow(max(cs,0.),5.)+14.*pow(max(cs,0.),60.); float dn=uLampC[i].w>.5?smoothstep(-.6,.9,l.y):1.; E+=uLampC[i].rgb/r2*dn*(hg+gl*hue*11.); }
  float sl=length(st); float area=3.14159*rr*rr+4.*rr*sl; vC=min(E,vec3(60.))*(3.14159*rp*rp)/area*uGain; float bl=smoothstep(.35,.9,d); vC*=bl;
  if(max(vC.r,vC.g)<.0012) return;
  vH=st; vR=rr; vec2 e=abs(st)+rr+1.; vQ=position.xy*e; vec2 off=vQ*vec2(uSq<1.&&k>1.5?uSq:1.,1.)/uRes*2.; vUV=ndc*.5+.5; vCat=smoothstep(4.,12.,k); gl_Position=vec4(ndc+off,0.,1.); }`;
export const SNIEG_F = /* glsl */`
in vec2 vQ; in vec3 vC; flat in vec2 vH; flat in float vR; in float vD2; in vec2 vUV; flat in float vCat; out vec4 o; uniform vec2 uRes; 
void main(){ float dz=lin(texture(tD,gl_FragCoord.xy/uRes).r); float vis=smoothstep(-.15,.05,dz-vD2); if(vis<=0.) discard;
  float h=clamp(dot(vQ,vH)/max(dot(vH,vH),1e-4),-1.,1.); float d=length(vQ-vH*h); float a=smoothstep(vR+.6,vR-.6,d); float e=d/vR; a*=mix(1.,.72+.55*smoothstep(.55,.95,e),vCat); vec2 c=(vUV*2.-1.)*.42*vCat; a*=smoothstep(1.06,.94,length(vQ/vR+c)*step(.01,vCat)); o=vec4(vC*a*vis,1.); }`;

// światła punktowe jako krążki rozmycia (owal, kocie oko)
export const PUNKT_V = DEPTH + /* glsl */`
in vec3 position; in vec3 aL; in vec4 aK; out vec2 vQ; flat out vec3 vC; flat out float vB; flat out float vR; flat out vec2 vS; uniform mat4 viewMatrix,projectionMatrix; uniform vec2 uRes; uniform float uFpx,uSq;
float visib(vec3 p,float d){ vec4 c=projectionMatrix*viewMatrix*vec4(p,1.); vec2 u=c.xy/c.w*.5+.5; float s=0.,w=0.; float r=max(aK.w/d*uFpx,1.5); for(int i=0;i<16;i++){ float a=float(i)*2.4,q=sqrt((float(i)+.5)/16.)*r; vec2 t=u+vec2(cos(a),sin(a))*q/uRes; if(t.x<0.||t.x>1.||t.y<0.||t.y>1.) continue; s+=step(d-.55,lin(texture(tD,t).r)); w+=1.; } return w>0.?s/w:0.; }
void main(){ vec3 c=(viewMatrix*vec4(aL,1.)).xyz; float d=-c.z; gl_Position=vec4(2.,2.,2.,1.); vC=vec3(0.); vQ=vec2(0.); vB=0.; vR=1.; vS=vec2(0.); if(d<.4) return; vec4 cl=projectionMatrix*vec4(c,1.); vec2 n=cl.xy/cl.w; if(abs(n.x)>1.2||abs(n.y)>1.2) return;
  float vis=visib(aL,d); if(vis<=0.) return; float rp=max(aK.w/d*uFpx,.7); float k=min(abs(uFoc.x*(d-uFoc.y)/d),uFoc.z*1.5); float r=sqrt(rp*rp+k*k); vC=aK.rgb*vis*(rp*rp)/(r*r); vB=smoothstep(3.,9.,k); vR=r; vQ=position.xy*(r+1.5); vS=n; gl_Position=vec4(n+vQ*vec2(mix(1.,uSq,smoothstep(1.,4.,k)),1.)/uRes*2.,0.,1.); }`;
export const PUNKT_F = /* glsl */`
in vec2 vQ; flat in vec3 vC; flat in float vB; flat in float vR; flat in vec2 vS; out vec4 o;
void main(){ float d=length(vQ); float a=smoothstep(vR+.8,vR-.8,d),e=d/vR; vec2 q=vQ/vR; a*=mix(1.,.64+.04*sin(e*30.)*smoothstep(1.,.3,e)+.62*smoothstep(.72,.97,e),vB); a*=smoothstep(1.05,.95,length(q+vS*.42*vB)*step(.01,vB)); vec3 c=vC; c*=mix(vec3(1.),vec3(1.+.18*smoothstep(.8,1.,e),1.,1.+.25*smoothstep(.75,.9,e)),vB); o=vec4(c*a,1.); }`;

export const DOWN_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC; uniform vec2 uPx; uniform float uFirst;
vec3 T(float x,float y){ vec3 c=texture(tC,vU+vec2(x,y)*uPx).rgb; return uFirst>.5?min(c,vec3(90.)):c; }
void main(){ vec3 a=T(-2.,2.),b=T(0.,2.),c=T(2.,2.),d=T(-2.,0.),e=T(0.,0.),f=T(2.,0.),g=T(-2.,-2.),h=T(0.,-2.),i=T(2.,-2.),j=T(-1.,1.),k=T(1.,1.),l=T(-1.,-1.),m=T(1.,-1.); vec3 r=e*.125+(a+c+g+i)*.03125+(b+d+f+h)*.0625+(j+k+l+m)*.125;
  if(uFirst>.5){ vec3 w=vec3(.3,.6,.1); vec3 A=(a+b+d+e)*.25,B=(b+c+e+f)*.25,C=(d+e+g+h)*.25,D=(e+f+h+i)*.25,E=(j+k+l+m)*.25; float wa=1./(1.+dot(A,w)*.25),wb=1./(1.+dot(B,w)*.25),wc=1./(1.+dot(C,w)*.25),wd=1./(1.+dot(D,w)*.25),we=1./(1.+dot(E,w)*.25); r=(A*wa+B*wb+C*wc+D*wd+E*we*4.)/(wa+wb+wc+wd+we*4.); } o=vec4(r,1.); }`;
export const UP_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC,tB; uniform vec2 uPx; uniform float uW;
void main(){ vec3 s=vec3(0.); for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++) s+=texture(tC,vU+vec2(x,y)*uPx).rgb*float((2-abs(x))*(2-abs(y))); o=vec4(mix(texture(tB,vU).rgb,s/16.,uW),1.); }`;
export const SMUGA0_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC; uniform vec2 uPx; void main(){ vec3 s=vec3(0.); for(int y=-1;y<=1;y++) for(int x=-1;x<=1;x++) s+=min(texture(tC,vU+vec2(x,y)*uPx).rgb,vec3(60.)); s/=9.; float l=max(s.r,max(s.g,s.b)); s*=smoothstep(2.5,9.,l); o=vec4(s,1.); }`;
export const SMUGAD_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC; uniform vec2 uPx; void main(){ vec3 s=vec3(0.); float W=0.; for(int i=-3;i<=3;i++){ float w=exp(-float(i*i)*.18); s+=texture(tC,vU+vec2(float(i)*uPx.x,0.)).rgb*w; W+=w; } o=vec4(s/W,1.); }`;
export const SMUGAU_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC,tB; uniform vec2 uPx; void main(){ vec3 s=(texture(tC,vU-vec2(uPx.x*1.2,0.)).rgb+texture(tC,vU).rgb*2.+texture(tC,vU+vec2(uPx.x*1.2,0.)).rgb)*.25; o=vec4(texture(tB,vU).rgb*.62+s*.66,1.); }`;

// duszki obiektywu: owale na osi światło-środek kadru
export const DUCH_V = DEPTH + /* glsl */`
in vec3 position; in vec3 aL; in vec4 aK; in vec4 aG; out vec2 vQ; flat out vec3 vC; flat out vec4 vG; uniform mat4 viewMatrix,projectionMatrix; uniform vec2 uRes; uniform float uFpx,uSq;
void main(){ vec3 c=(viewMatrix*vec4(aL,1.)).xyz; float d=-c.z; gl_Position=vec4(2.,2.,2.,1.); vQ=position.xy; vC=vec3(0.); vG=aG; if(d<.4) return; vec4 cl=projectionMatrix*vec4(c,1.); vec2 n=cl.xy/cl.w; float ed=max(abs(n.x),abs(n.y)); if(ed>1.12) return; vec2 u=n*.5+.5; float s=0.; for(int i=0;i<12;i++){ float a=float(i)*2.4,q=sqrt((float(i)+.5)/12.)*max(aK.w/d*uFpx,2.); vec2 t=clamp(u+vec2(cos(a),sin(a))*q/uRes,.001,.999); s+=step(d-.55,lin(texture(tD,t).r)); } s/=12.; if(s<=0.) return;
  float str=s*smoothstep(1.12,.92,ed)/(1.+d*d*.0011); vC=aK.rgb*str; vec2 p=n*aG.x*vec2(1.,mix(1.,.86,step(0.,-aG.x))); float r=aG.y*(1.+.25*length(n)); gl_Position=vec4(p+position.xy*r*vec2(uRes.y/uRes.x*uSq*1.15,1.),0.,1.); }`;
export const DUCH_F = /* glsl */`
in vec2 vQ; flat in vec3 vC; flat in vec4 vG; out vec4 o;
void main(){ float r=length(vQ); vec3 e=vec3(r*1.05,r,r*.955); vec3 disc=smoothstep(vec3(1.),vec3(.90),e)*(.35+.65*pow(clamp(e,0.,1.),vec3(3.))); vec3 ring=exp(-pow((e-.86)/.055,vec3(2.))); vec3 soft=pow(max(1.-e,0.),vec3(2.)); vec3 a=vG.z<.5?disc:(vG.z<1.5?ring:soft); vec3 tint=.5+.5*cos(6.283*(vG.w+vec3(0.,.33,.67))); o=vec4(vC*a*mix(vec3(1.),tint,.75)*(vG.z<.5?1.:(vG.z<1.5?.7:1.3)),1.); }`;

export const FINAL_F = /* glsl */`
in vec2 vU; out vec4 o; uniform sampler2D tC,tBl,tHal,tSm,tDu; uniform vec2 uRes; uniform float uExp,uFl,uSm,uBl,uGr,uCA,uDi,uFade,uVig; uniform float uTime;
float h21(vec2 p){ vec3 q=fract(vec3(p.xyx)*.1031); q+=dot(q,q.yzx+33.33); return fract((q.x+q.y)*q.z); }
vec3 agx(vec3 v){ const mat3 M=mat3(.842479062253094,.0423282422610123,.0423756549057051,.0784335999999992,.878468636469772,.0784336,.0792237451477643,.0791661274605434,.879142973793104); v=M*max(v,1e-6); v=clamp(log2(v),-12.47393,4.026069); v=(v+12.47393)/16.5; vec3 x2=v*v,x4=x2*x2; v=15.5*x4*x2-40.14*x4*v+31.96*x4-6.868*x2*v+.4298*x2+.1191*v-.00232;
  float l=dot(v,vec3(.2126,.7152,.0722)); v=pow(max(v,0.),vec3(1.43)); v=l+(v-l)*1.0; l=dot(v,vec3(.2126,.7152,.0722)); v=l+(v-l)*1.17; const mat3 I=mat3(1.19687900512017,-.0528968517574562,-.0529716355144438,-.0980208811401368,1.15190312990417,-.0980434501171241,-.0990297440797205,-.0989611768448433,1.15107367264116); return clamp(I*v,0.,1.); }
vec2 dst(vec2 u,float k){ vec2 p=u*2.-1.; vec2 q=p*uRes/length(uRes)*1.15; float r=dot(q,q); return (p*(1.+k*r)/(1.+max(uDi,0.)*1.33+uCA))*.5+.5; }
void main(){ vec3 c=vec3(0.),W=vec3(0.); vec2 p=vU*2.-1.; float ca=uCA*dot(p,p);
  for(int i=0;i<6;i++){ float t=float(i)/5.; vec3 w=clamp(vec3(1.5-3.*t,1.-abs(t-.5)*2.4,3.*t-1.5),0.,1.)+.02; vec2 u=dst(vU,uDi+(t-.5)*ca); c+=texture(tC,u).rgb*w; W+=w; } c/=W;
  vec2 u=dst(vU,uDi); vec3 bl=texture(tBl,u).rgb,hal=texture(tHal,u).rgb,sm=(texture(tSm,u).rgb*.30+(texture(tSm,u+vec2(0.,.0045)).rgb+texture(tSm,u-vec2(0.,.0045)).rgb)*.23+(texture(tSm,u+vec2(0.,.010)).rgb+texture(tSm,u-vec2(0.,.010)).rgb)*.12),du=texture(tDu,vU).rgb;
  vec2 ep=1./uRes; vec3 nb=(texture(tC,u+vec2(ep.x,0.)).rgb+texture(tC,u-vec2(ep.x,0.)).rgb+texture(tC,u+vec2(0.,ep.y)).rgb+texture(tC,u-vec2(0.,ep.y)).rgb)*.25; c=max(c+clamp((texture(tC,u).rgb-nb)*.75,-c*.35,c*.5+.02),0.); c=mix(c,bl,uBl); c+=max(hal-.35,0.)*vec3(.075,.018,.004)*uFl; float sl=dot(sm,vec3(.33)); c+=(sm*.35+sl*vec3(.20,.42,1.0))*uSm; c+=du*uFl;
  float v=dot(p*vec2(.78,.62),p*vec2(.78,.62)); c*=mix(1.,1./pow(1.+v*.55,2.),uVig); c*=uExp;
  c*=vec3(1.,.985,1.0); float L=dot(c,vec3(.2126,.7152,.0722)); c=mix(c,c*vec3(.88,.98,1.14),smoothstep(.12,.0,L)*.7);
  c=agx(c); vec2 g=gl_FragCoord.xy; float t=floor(uTime*24.); float n1=h21(g+t*17.3)+h21(g*.5+t*9.1)-1.; vec3 n3=vec3(h21(g+t*3.7+11.),h21(g+t*5.1+37.),h21(g+t*7.9+71.))-.5; float lu=dot(c,vec3(.3,.6,.1)); c+=(n1*.55+n3*.35)*uGr*(.35+1.3*sqrt(max(lu,0.))*(1.-lu)); c+=(h21(g+t)-.5)/255.; o=vec4(c*uFade,1.); }`;
export const AF_F = DEPTH + /* glsl */`in vec2 vU; out vec4 o; uniform vec2 uP; void main(){ float m=0.; vec4 a; float s[5]; for(int i=0;i<5;i++){ vec2 q=uP+vec2(float(i-2)*.004,float((i*2)%5-2)*.006); s[i]=lin(texture(tD,q).r); } for(int i=0;i<5;i++) for(int j=i+1;j<5;j++) if(s[j]<s[i]){ float t=s[i]; s[i]=s[j]; s[j]=t; } o=vec4(s[1],0.,0.,1.); }`;
