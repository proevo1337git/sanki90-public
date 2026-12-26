// Shadery wnętrza jadącego Fiata: latarnie świecą do środka tylko przez szyby, więc plamy światła wędrują po fotelach i kierowcy.
export const KAB_G = /* glsl */`
uniform mat4 uAutoI; uniform float uCien,uZly; uniform vec3 uGrunt;
// czy promień z punktu p (układ auta) w stronę d wychodzi szybą
float szyba(vec3 p,vec3 d){
  float t=1e3,w=0.,s; if(d.y>.001){ s=(1.395-p.y)/d.y; if(s<t){ t=s; w=0.; } }
  if(abs(d.x)>.001){ s=(sign(d.x)*(.70-.24*max(p.y+.0-.95,0.))-p.x)/d.x; if(s>0.&&s<t){ t=s; vec3 q=p+d*s; float k=clamp((q.y-.96)/.38,0.,1.); w=smoothstep(.945,.975,q.y)*smoothstep(1.36,1.33,q.y)*smoothstep(-.02,.02,q.z-mix(-.633,-.26,k))*smoothstep(.02,-.02,q.z-mix(.917,.66,k))*smoothstep(.03,.05,abs(q.z-.20)); } }
  float m=d.z-.95*d.y; if(m<-.001){ s=-(p.z+.793-(p.y-.945)*.95)/m; if(s>0.&&s<t){ t=s; vec3 q=p+d*s; w=smoothstep(.94,.97,q.y)*smoothstep(1.35,1.32,q.y)*smoothstep(.64,.60,abs(q.x)); } }
  m=d.z+1.0247*d.y; if(m>.001){ s=-(p.z-1.222+(p.y-.955)*1.0247)/m; if(s>0.&&s<t){ t=s; vec3 q=p+d*s; w=smoothstep(.95,.98,q.y)*smoothstep(1.36,1.33,q.y)*smoothstep(.62,.58,abs(q.x)); } }
  return w; }
vec3 wKabinie(vec3 P,vec3 p,vec3 n,vec3 v,vec3 al,float ro,float f0,float ao,float mk){
  mat3 R=mat3(uAutoI); vec3 nl=R*n,df=vec3(0.),sp=vec3(0.); float a2=ro*ro*ro*ro;
  for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-P; float r2=dot(l,l); vec3 E=uLampC[i].rgb/r2; if(E.r<.003) continue; l/=sqrt(r2); E*=uLampC[i].w>.5?smoothstep(-.1,.25,l.y):1.; float k=dot(n,l); if(k<-mk) continue; float w=szyba(p,R*l); if(w<.01) continue; E*=w;
    df+=E*max((k+mk)/(1.+mk),0.); vec3 h=normalize(l+v); float nh=max(dot(n,h),0.),q=nh*nh*(a2-1.)+1.; sp+=E*max(k,0.)*a2/(q*q)*.25*(f0+(1.-f0)*pow(1.-max(dot(v,h),0.),5.))/max(.1,max(dot(n,v),.1)); }
  // blask śniegu przez szyby, odbicie własnych reflektorów od drogi i podświetlone zegary
  float w=smoothstep(.40,1.10,p.y); vec3 am=vec3(.0060,.0054,.0052)+uGrunt*w*(.25+.44*max(-nl.z,0.)+.36*abs(nl.x)+.18*max(nl.z,0.)); am+=vec3(1.,.72,.42)*.060*max(dot(nl,vec3(0.,.10,-.995)),0.)*smoothstep(.72,1.1,p.y);
  vec3 g=vec3(-.34,.935,-.50)-p; float g2=dot(g,g)+.012; am+=vec3(.75,1.,.50)*.0011/g2*max(dot(nl,g/sqrt(g2))*.8+.2,0.);
  // przydymiona, lekko zaparowana szyba: do środka i z powrotem dociera tylko część światła
  df*=.62; sp*=.62; am*=.50;
  return al*(df*mix(ao,1.,.3)+am*ao+uZly*(.6+.4*nl.y)*ao)+sp*ao; }
`;
export const WNE_V = /* glsl */`
in vec3 aN; in vec3 aL; in vec2 aM; out vec3 vP; out vec3 vN; out vec3 vL; out float vA; flat out float vM;
void main(){ vec4 w=modelMatrix*vec4(position,1.); vP=w.xyz; vN=mat3(modelMatrix)*aN; vL=aL; vA=aM.y; vM=aM.x; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const WNE_F = KAB_G + /* glsl */`
in vec3 vP; in vec3 vN; in vec3 vL; in float vA; flat in float vM; out vec4 o;
float n3k(vec3 p){ vec3 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); float a=mix(mix(h11(dot(i,vec3(1.,57.,113.))),h11(dot(i+vec3(1,0,0),vec3(1.,57.,113.))),f.x),mix(h11(dot(i+vec3(0,1,0),vec3(1.,57.,113.))),h11(dot(i+vec3(1,1,0),vec3(1.,57.,113.))),f.x),f.y),b=mix(mix(h11(dot(i+vec3(0,0,1),vec3(1.,57.,113.))),h11(dot(i+vec3(1,0,1),vec3(1.,57.,113.))),f.x),mix(h11(dot(i+vec3(0,1,1),vec3(1.,57.,113.))),h11(dot(i+vec3(1,1,1),vec3(1.,57.,113.))),f.x),f.y); return mix(a,b,f.z); }
void main(){ vec3 v=normalize(uCam-vP),n=normalize(vN); if(dot(n,v)<-.1) n=-n; vec3 p=(uAutoI*vec4(vP,1.)).xyz,T=transpose(mat3(uAutoI))*vec3(1.,0.,0.); vec3 al=vec3(.02),e=vec3(0.); float ro=.6,f0=.04,mk=.15,ao=vA,d=length(uCam-vP); float zi=n3k(vL*420.);
  if(vM<1.5){                                                    // fotel (0) i kanapa (1): welurowy środek w pionowe wałki, skajowe boczki, wypustka na szwie
    float x=vL.x,m=.165; if(vM>.5){ x=abs(x)-.315; m=.215; } float sr=smoothstep(m+.004,m-.004,abs(x)),s=.046,u=abs(fract(x/s+.5)-.5)*2.; float gl=1.-smoothstep(3.,14.,d);
    vec3 we=vec3(.205,.150,.105)*(.82+.30*zi*gl),sk=vec3(.062,.041,.030); al=mix(sk,we,sr); ro=mix(.42,.85,sr); mk=mix(.1,.4,sr);
    float w=(fract(x/s+.5)-.5)*2.; n=normalize(n+T*sr*w*abs(w)*.95*(vM>.5?sign(vL.x):1.)); ao*=mix(1.,.72,sr*smoothstep(.70,1.,u)); float wy=smoothstep(.0075,.0035,abs(abs(x)-m)); al=mix(al,vec3(.30,.22,.14),wy*.8); ao*=1.-.5*smoothstep(.018,.008,abs(abs(x)-m-.002))*(1.-wy); n=normalize(n+(zi-.5)*.10*gl); }
  else if(vM<2.5){ al=vec3(.016)*(.8+.4*zi); ro=.55; }             // czarny plastik i guma
  else if(vM<3.5){ al=vec3(.080,.044,.026)*(.85+.3*zi); ro=.48; float y=vL.y; float f=abs(fract(vL.z/.052)-.5)*2.; if(y<.12&&y>-.20){ ao*=mix(1.,.80,smoothstep(.80,1.,f)); al*=1.25; } float li=smoothstep(.007,.004,abs(y-.135)); al=mix(al,vec3(.55),li); ro=mix(ro,.22,li); f0=mix(f0,.6,li); }   // boczek drzwi
  else if(vM<4.5){ al=vec3(.10); ro=.20; f0=.65; }                 // chrom
  else if(vM<5.5){ al=vec3(.36,.32,.26)*(.93+.10*zi); ro=.8; ao*=.9; }   // podsufitka
  else if(vM<6.5){ al=vec3(.020,.017,.015)*(.7+.6*zi); ro=.42; float l=smoothstep(.024,.021,abs(vL.y+.015))*step(.01,vL.z); al=mix(al,vec3(.13,.055,.022)*(.7+.5*n3k(vec3(vL.x*9.,vL.y*260.,3.))),l); }   // deska rozdzielcza z listwą
  else if(vM<7.5){ float x=vL.x,y=vL.y; al=vec3(.012); ro=.25; float kr=smoothstep(.0016,.0006,abs(fract(x/.02+.5)-.5)*.02)*step(-.002,y)*step(y,.010)*step(abs(x),.112),wz=smoothstep(.0022,.0010,abs(x+.052))*step(abs(y),.015),tl=smoothstep(.13,.05,abs(x))*smoothstep(.03,.0,abs(y)); e=vec3(.55,.95,.45)*(tl*.05+kr*.75)+vec3(1.,.14,.03)*wz*1.1; }   // zegary
  else if(vM<8.5){ al=vec3(.03,.16,.045); ro=.8; }                  // choinka zapachowa
  else if(vM>9.5){ al=vec3(.36,.18,.125); ro=.7; }                 // szyja pod szalikiem
  else { al=vec3(.045,.04,.036)*(.7+.6*zi); ro=.95; }               // dywanik
  o=vec4(wKabinie(vP,p,n,v,al,ro,f0,ao*ao,mk)+e*.42,1.); }`;
export const PAN_V = /* glsl */`
in vec3 aN; in vec2 aU; in vec4 aI,aW; out vec3 vP; out vec3 vN; out vec2 vU; uniform vec4 uKosc[93];
void main(){ vec4 a=vec4(0.),b=a,c=a; for(int i=0;i<4;i++){ int k=int(aI[i]+.5)*3; a+=uKosc[k]*aW[i]; b+=uKosc[k+1]*aW[i]; c+=uKosc[k+2]*aW[i]; } vec4 q=vec4(position,1.); vec3 p=vec3(dot(a,q),dot(b,q),dot(c,q)),n=vec3(dot(a.xyz,aN),dot(b.xyz,aN),dot(c.xyz,aN));
  vec4 w=modelMatrix*vec4(p,1.); vP=w.xyz; vN=mat3(modelMatrix)*n; vU=aU; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const PAN_F = KAB_G + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; out vec4 o; uniform sampler2D uT,uNm,uSz;
vec3 lin(vec3 t){ return mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)); }
void main(){ vec3 v=normalize(uCam-vP),n=normalize(vN),p=(uAutoI*vec4(vP,1.)).xyz; float ro=.8,mk=.2; vec4 t=texture(uT,vU);
#ifdef WLOSY
  if(t.a<.4) discard; if(dot(n,v)<0.) n=-n; mk=.5;
#else
  if(dot(n,v)<-.2) n=-n; ro=clamp(texture(uSz,vU).g,.25,1.); vec3 dx=dFdx(vP),dy=dFdy(vP); vec2 ux=dFdx(vU),uy=dFdy(vU); float D=ux.x*uy.y-uy.x*ux.y; vec3 m=texture(uNm,vU).rgb*2.-1.; if(abs(D)>1e-14){ vec3 T=normalize((dx*uy.y-dy*ux.y)*sign(D)),B=normalize((dy*ux.x-dx*uy.x)*sign(D)); n=normalize(n+(T*m.x-B*m.y)*.9); }
#endif
  float ao=mix(.35,1.,smoothstep(.55,1.05,p.y)); o=vec4(wKabinie(vP,p,n,v,lin(t.rgb),ro,.04,ao,mk),1.); }`;
