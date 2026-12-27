// Shadery gry: łatki na shadery osiedla (ślady i cienie na śniegu, ostrość z bliska) + materiały postaci, sanek, liny i cząstek
import * as S from '../../Osiedle/src/shadery.js';
import { SMUGA_F as SM } from './obiektyw.js';
import { terenOddal } from './oddal.js';
import { M2 } from './mapa2.js';
import { PARK } from './droga.js';
const ul = (v) => v.toFixed(3);
const zam = (s, a, b) => { if (!s.includes(a)) throw new Error('Brak miejsca na łatkę: ' + a.slice(0, 60)); return s.replace(a, () => b); };

// z bliska rozmycie słabsze: dłonie mają być czytelne, światła w tle dalej miękkie
export const DEPTH = zam(S.DEPTH, 'float coc(float d){', 'uniform float uBlisko; float coc(float d){ if(d<uFoc.y) return max(uFoc.x*(d-uFoc.y)/d*uBlisko,-uFoc.z); ').replace(/ return clamp/, ' return clamp');
const D = (s) => zam(s, S.DEPTH, DEPTH);
// na wielkiej górce dalsze rejony toną we mgle: do 36 m jest czysto, dalej gęstnieje, a dołem bardziej niż górą
const MG = DRUGA ? zam(zam(S.MGLA_F, 'min(lin(z)*L,260.)', 'min(lin(z)*L,420.)'), 'float tr=exp(-T*.0024*uFog);', 'float dT=max(T-36.,0.),tr=exp(-(T*.0024+.85*(1.-exp(-dT/58.))*mix(1.45,.85,smoothstep(0.,32.,uCam.y+d.y*T)))*uFog);') : S.MGLA_F;
// lampy dalekie od promienia patrzenia nie dokładają się do mgły, więc ich nie licz
// Cykl od zmierzchu, 12 minut aktywnej gry. Zegar współdzielony z oknami.
// Rozjaśniamy światło zastane przed dodaniem poświaty lamp, auta i fajerwerków.
const doba = (mgla) => zam(zam(mgla, 'void main(){',
  'uniform float uWiecz;\nvoid main(){'), 'if(z<1.) c=mix(amb,c,tr);', /* glsl */`
  float faza = mod(uWiecz,720.) * (2.*PI/720.) + PI;
  float wysokosc = sin(faza);
  float dzien = smoothstep(-.16,.33,wysokosc);
  float zorza = 1.-smoothstep(.0,.32,abs(wysokosc));
  vec3 slonce = normalize(vec3(cos(faza),.52*wysokosc,-.42));
  float kat = max(0.,dot(d,slonce));
  float horyzont = exp(-max(d.y,0.)*4.);
  vec3 blekit = mix(vec3(.10,.24,.47),vec3(.48,.60,.71),horyzont);
  vec3 pora = mix(amb,blekit,dzien);
  pora += zorza*horyzont*vec3(.42,.145,.048)*(.38+.62*kat);
  if(z<1.){
    float jasnosc = dot(c,vec3(.213,.715,.072));
    vec3 chlod = vec3(.90,1.08,1.32);
    vec3 odbite = dzien*(chlod*jasnosc + vec3(.023,.037,.058));
    odbite += zorza*vec3(.38,.12,.035)*jasnosc;
    c += odbite*(1.-smoothstep(.28,1.2,jasnosc));
    c = mix(pora,c,tr);
  } else {
    float blask = smoothstep(-.09,.06,wysokosc);
    c = mix(c,pora,max(dzien,zorza));
    c += blask*vec3(1.,.74,.44)*(.26*pow(kat,48.)+1.6*smoothstep(.99972,.99989,kat));
  }
`);
export const MGLA_F = D(zam(doba(MG), 'float h=sqrt(max(dot(l,l)-b*b,0.))+.10;', 'float h=sqrt(max(dot(l,l)-b*b,0.))+.10; if(h>70.||b<-h*2.) continue;')), POL_F = D(S.POL_F), ZLOZ_F = D(S.ZLOZ_F), AF_F = D(S.AF_F), SMUGA_F = DEPTH + SM;
// obraz końcowy: śnieg na szkle załamuje i rozjaśnia to, co za nim
let FI = zam(S.FINAL_F, 'uniform float uTime;', 'uniform float uTime; uniform sampler2D tSn;'); FI = zam(FI, 'float ca=uCA', 'vec4 sn=texture(tSn,vU); vec2 vv=vU+sn.gb*vec2(uRes.y/uRes.x,1.)*.9; float ca=uCA');
FI = FI.replace('dst(vU,uDi+', 'dst(vv,uDi+').replace('vec2 u=dst(vU,uDi);', 'vec2 u=dst(vv,uDi);'); FI = zam(FI, 'c+=du*uFl;', 'c+=du*uFl; float sk=min(sn.r,1.); c=mix(c,bl*1.45+vec3(.125,.120,.124)+c*.10,sk*.92);');
FI = zam(FI, 'sl*vec3(.20,.42,1.0)', 'sl*vec3(.62,.50,.42)');       // smuga anamorficzna: bursztynowa zamiast niebieskiej, żeby żarówki nie wyglądały zimno
export const FINAL_F = FI;

const CIENIE = /* glsl */`
uniform sampler2D uSlad; uniform vec3 uSlT; uniform mat4 uSanI; uniform vec4 uGa,uGb,uPa,uPb,uPc,uPn[12],uMa,uMb,uMc,uMn[6],uPlam[8],uBk[10]; uniform vec3 uSanP; uniform float uJab;
float promien(vec3 p,vec3 d,vec3 a,vec3 b,out float t){ vec3 u=b-a,w=p-a; float B=dot(d,u),C=dot(u,u),DD=dot(d,w),E=dot(u,w),q=C-B*B; float s=q>1e-5?clamp((E-B*DD)/q,0.,1.):0.; t=max(dot(a+u*s-p,d),0.); s=clamp(dot(p+d*t-a,u)/C,0.,1.); return length(p+d*t-a-u*s); }
float zasl(vec3 p,vec3 d){
  float o=0.,t; float r=promien(p,d,uGa.xyz,uGb.xyz,t); float s=.02+t*.035; o=smoothstep(uGa.w+s,uGa.w-s,r); r=promien(p,d,uGb.xyz+vec3(0.,.12,0.),uGb.xyz+vec3(0.,.15,0.),t); o=max(o,smoothstep(uGb.w+s,uGb.w-s,r));
  vec3 q=(uSanI*vec4(p,1.)).xyz,e=mat3(uSanI)*d; if(uJab>1.5){ if(e.y>.02){ float h=max(.30-q.y,0.)/e.y; vec2 k=q.xz+e.xz*h; s=.006+h*.03; float m=smoothstep(s,-s,max(abs(k.x)-.098,abs(k.y-.32)-.325)); h=max(.22-q.y,0.)/e.y; k=q.xz+e.xz*h; s=.006+h*.03; m=max(m,smoothstep(s,-s,max(abs(k.x)-.036,abs(k.y+.10)-.12)));
    h=max(.48-q.y,0.)/e.y; k=q.xz+e.xz*h; s=.006+h*.03; m=max(m,smoothstep(s,-s,max(abs(k.x)-.265,abs(k.y+.19)-.028))); h=max(.12-q.y,0.)/e.y; k=q.xz+e.xz*h; s=.006+h*.03; m=max(m,smoothstep(s,-s,max(abs(abs(k.x)-.165)-.03,abs(k.y-.315)-.075))); h=max(.03-q.y,0.)/e.y; k=q.xz+e.xz*h; s=.006+h*.03; m=max(m,smoothstep(s,-s,min(max(abs(abs(k.x)-.223)-.041,abs(k.y-.20)-.45),max(abs(k.x)-.039,abs(k.y+.33)-.26)))); o=max(o,m); } } else if(uJab>.5){ float h=(.045-q.y)/(abs(e.y)<.02?.02:e.y); if(h>0.){ vec2 k=q.xz+e.xz*h-vec2(0.,.16); s=.006+h*.03; float r=(length(k/vec2(.216,.180))-1.)*.19; r=min(r,max(abs(k.x)-.052,abs(k.y+.24)-.10)); o=max(o,smoothstep(s,-s,r)); } } else if(e.y>.02){ float h=max(.245-q.y,0.)/e.y; vec2 k=q.xz+e.xz*h; s=.006+h*.03; float m=smoothstep(.24+s,.24-s,abs(k.x))*smoothstep(.58+s,.58-s,abs(k.y)); float l=abs(fract(k.x/.082)-.5)*.082; m*=mix(smoothstep(.026+s,.026-s,l),.62,smoothstep(.01,.03,s)); o=max(o,m);
    h=max(.12-q.y,0.)/e.y; k=q.xz+e.xz*h; m=smoothstep(.02+s,.02-s,abs(abs(k.x)-.167))*smoothstep(.56,.52,abs(k.y)); o=max(o,m*.8); }
  return o; }
`;
// uGra: 0 dalekie otoczenie, 1 kafel z górką, 2 podwórko dookoła; ślady czytane z kafla uSlT
let T = zam(S.TEREN_F, 'void main(){', CIENIE + 'void main(){'); T = zam(T, 'uniform vec4 uTile,uDz;', 'uniform vec4 uTile,uDz; uniform float uGra;');
T = zam(T, 'if(uDz.z<=uDz.x) return', 'if(uGra>1.5) return u; if(uDz.z<=uDz.x) return');
T = zam(T, 'return (p-uTile.xy)/uTile.z; }', 'return clamp((p-uTile.xy)/uTile.z,.6/uTile.z,1.-.6/uTile.z); }');
// drobna faktura: pochodna szumu liczona wprost zamiast trzech próbek wysokości
T = zam(T, 'void main(){', `vec2 vng(vec2 p){ vec2 i=floor(p),f=p-i,u=f*f*(3.-2.*f); float a=h21(i),b=h21(i+vec2(1,0)),c=h21(i+vec2(0,1)),d=h21(i+vec2(1,1)); return 6.*f*(1.-f)*vec2(mix(b-a,d-c,u.y),mix(c-a,d-b,u.x)); }
vec2 hhg(vec2 p){ return vng(p*26.)*.1716+vng(p*61.+7.)*.2562+vng(p*150.)*.30+vng(p*390.)*.25; }
uniform vec2 uJak;
void main(){`);
T = zam(T, 'float a=hh(q); vec2 g=vec2(hh(q+vec2(e,0))-a,hh(q+vec2(0,e))-a)/e; nd=', 'vec2 g=hhg(q); nd=');
T = zam(T, 'if(fd>.01){ float e=.0022;', `bool ctr=uGra>.5; vec2 vS=(vec2(vP.x,-vP.z)-uSlT.xy)/uSlT.z; vec2 sl=vec2(0.),sg=vec2(0.); if(ctr&&fd>.01){ float te=.0166; vec2 du=vec2(te/uSlT.z,0.); sl=texture(uSlad,vS).rg; vec2 hw=vec2(.034,.075); float sx=dot(texture(uSlad,vS+du.xy).rg-texture(uSlad,vS-du.xy).rg,hw), sy=dot(texture(uSlad,vS+du.yx).rg-texture(uSlad,vS-du.yx).rg,hw); sg=vec2(-sx,sy)/(2.*te); }
  if(fd>.01){ float e=.0022;`);
T = zam(T, 'vec2 g=hhg(q); nd=', 'vec2 g=hhg(q)*(1.-.75*sl.r)+sg; nd=');
T = zam(T, '  // iskry:', `  if(ctr){ c*=1.-sl.r*.20*fd; c*=mix(vec3(1.),vec3(.60,.64,.72),sl.g*fd); vec3 rs=vP-uSanP; float rr=dot(rs,rs); if(CIEN_&&rr<196.){ float so=0.; vec3 os=vec3(0.,.55,0.)-rs; for(int i=0;i<7;i++){ vec3 l=uLampP[i]-vP; float r2=dot(l,l),w=uLampC[i].r/r2; if(w>max(.004,W*uJak.x)){ l/=sqrt(r2); float tc=dot(os,l); if(tc>-1.7&&dot(os,os)-tc*tc<3.4) so+=w*zasl(vP+n*.004,l); } } c*=1.-.84*min(1.,1.7*so/(W+.05))*(1.-smoothstep(120.,196.,rr)); vec3 q=(uSanI*vec4(vP,1.)).xyz; float k=(1.-smoothstep(.12,.40,abs(q.x)))*(1.-smoothstep(.42,.74,abs(q.z)))*(1.-smoothstep(.0,.35,abs(q.y))); if(uJab>1.5) k=(1.-smoothstep(.0,.075,min(max(abs(abs(q.x)-.223)-.036,abs(q.z-.20)-.42),max(abs(q.x)-.034,abs(q.z+.33)-.20))))*(1.-smoothstep(.0,.30,abs(q.y))); else if(uJab>.5) k=(1.-smoothstep(.12,.29,length(q.xz-vec2(0.,.16))))*(1.-smoothstep(.0,.16,abs(q.y))); c*=1.-.80*k; }
    vec3 rp=vP-uPb.xyz; float rq=dot(rp,rp); if(CIEN_&&rq<64.){ float so=0.,t; vec3 os=(uPa.xyz+uPb.xyz)*.5-vP; for(int i=0;i<7;i++){ vec3 l=uLampP[i]-vP; float r2=dot(l,l),w=uLampC[i].r/r2; if(w>max(.004,W*uJak.x)){ l/=sqrt(r2); float tc=dot(os,l); if(tc>-.7&&dot(os,os)-tc*tc<.72){ float r=promien(vP,l,uPa.xyz,uPb.xyz,t),s=.02+t*.035,k=smoothstep(uPb.w+s,uPb.w-s,r); r=promien(vP,l,uPb.xyz,uPc.xyz,t); s=.02+t*.035; k=max(k,smoothstep(uPc.w+s,uPc.w-s,r));
      if(k<.98) for(int j=0;j<12;j+=3){ r=promien(vP,l,uPn[j].xyz,uPn[j+1].xyz,t); s=.008+t*.03; k=max(k,smoothstep(uPn[j].w+s,uPn[j].w-s,r)); r=promien(vP,l,uPn[j+1].xyz,uPn[j+2].xyz,t); s=.012+t*.03; k=max(k,smoothstep(uPn[j+2].w+s,uPn[j+2].w-s,r)); } so+=w*k; } } } c*=1.-.84*min(1.,1.7*so/(W+.05))*(1.-smoothstep(45.,64.,rq));
      vec2 u=uPb.xz-uPa.xz,q2=vP.xz-uPa.xz; float k=length(q2-u*clamp(dot(q2,u)/max(dot(u,u),1e-4),0.,1.)); c*=1.-.42*exp(-k*k*28.)*smoothstep(.75,.25,min(uPa.y,uPb.y)-vP.y); k=0.; for(int j=0;j<12;j+=3){ vec2 a=vP.xz-uPn[j].xz; k+=exp(-dot(a,a)*420.)*smoothstep(.13,.02,uPn[j].y-vP.y); } c*=1.-.58*min(k,1.); }
    // spacerowicz: tułów, głowa i nogi od podeszwy po biodro
    rp=vP-uMa.xyz; rq=dot(rp,rp); if(CIEN_&&rq<121.){ float so=0.,t; vec3 os=(uMa.xyz+uMb.xyz)*.5-vec3(0.,.15,0.)-vP; for(int i=0;i<7;i++){ vec3 l=uLampP[i]-vP; float r2=dot(l,l),w=uLampC[i].r/r2; if(w>max(.004,W*uJak.x)){ l/=sqrt(r2); float tc=dot(os,l); if(tc>-1.2&&dot(os,os)-tc*tc<1.4){ float r=promien(vP,l,uMa.xyz,uMb.xyz,t),s=.02+t*.035,k=smoothstep(uMb.w+s,uMb.w-s,r); r=promien(vP,l,uMb.xyz,uMc.xyz,t); s=.02+t*.035; k=max(k,smoothstep(uMc.w+s,uMc.w-s,r));
      if(k<.98) for(int j=0;j<6;j+=3){ r=promien(vP,l,uMn[j].xyz,uMn[j+1].xyz,t); s=.012+t*.035; k=max(k,smoothstep(uMn[j].w+s,uMn[j].w-s,r)); r=promien(vP,l,uMn[j+1].xyz,uMn[j+2].xyz,t); s=.015+t*.035; k=max(k,smoothstep(uMn[j+2].w+s,uMn[j+2].w-s,r)); } so+=w*k; } } } c*=1.-.84*min(1.,1.7*so/(W+.05))*(1.-smoothstep(81.,121.,rq));
      float k=0.; for(int j=0;j<6;j+=3){ vec2 a=vP.xz-uMn[j].xz; k+=exp(-dot(a,a)*70.)*smoothstep(.24,.05,uMn[j].y-vP.y); } c*=1.-.55*min(k,1.); }
    // bałwan: trzy kule, a po rozbiciu głowa i największe bryły
    rp=vP-uBk[0].xyz; rq=dot(rp,rp); if(CIEN_&&rq<196.){ float so=0.; for(int i=0;i<7;i++){ vec3 l=uLampP[i]-vP; float r2=dot(l,l),w=uLampC[i].r/r2; if(w>max(.004,W*uJak.x)){ l/=sqrt(r2); float k=0.; for(int j=0;j<10;j++){ vec4 q=uBk[j]; if(q.w<=0.) break; vec3 e=q.xyz-vP; float t=dot(e,l); if(t<=0.) continue; float r=length(e-l*t),s=.02+t*.035; k=max(k,smoothstep(q.w+s,q.w-s,r)); } so+=w*k; } } c*=1.-.84*min(1.,1.7*so/(W+.05))*(1.-smoothstep(150.,196.,rq));
      float k=0.; for(int j=0;j<10;j++){ vec4 q=uBk[j]; if(q.w<=0.) break; float d=length(vP.xz-q.xz)/q.w; k+=exp(-d*d*1.5)*smoothstep(1.5,.6,(q.y-vP.y)/q.w); } c*=1.-.60*min(k,1.); }
    // żółte plamy po psie: wytopione dołki z rozpryskami
    for(int i=0;i<8;i++){ vec4 q=uPlam[i]; if(q.w<.01) continue; vec2 a=vP.xz-q.xy; float d=length(a); if(d>.6) continue; float s=q.z*17.,n1_=vn(a*9.+s),n2=vn(a*31.+s),R=.17*sqrt(q.w)*(.72+.62*n1_); float m=smoothstep(R,R*.55,d+(n2-.5)*.05); vec2 g=floor(a*26.+s); m=max(m,smoothstep(.42,.2,length(fract(a*26.+s)-.5-(h32(g).xy-.5)*.4))*step(.80,h21(g+3.))*smoothstep(.42*sqrt(q.w),.10,d)*.8); c*=mix(vec3(1.),mix(vec3(1.02,.80,.22),vec3(.80,.50,.07),smoothstep(.35,.95,m*(.6+.7*n2))*smoothstep(R,R*.2,d)),m*.95); } }
  // iskry:`);
// ---- droga przy autach: rozjeżdżona, zamarznięta breja z pojedynczych przejazdów, asfalt, lód w koleinach; oraz usypana i oklepana skocznia
const DROGA = /* glsl */`
uniform vec4 uSko; uniform vec3 uSkw; uniform highp sampler2D uDrg;
// podwórko: odległość od osi drogi i miejsce wzdłuż niej z mapy (droga.js); zw: gradient odległości
vec4 mapaD(vec2 p){ float N=float(textureSize(uDrg,0).x); vec2 u=(p-uTile.xy)/uTile.z*N-.5; ivec2 i=ivec2(clamp(floor(u),0.,N-2.)); vec2 f=clamp(u-vec2(i),0.,1.),a=texelFetch(uDrg,i,0).rg; if(abs(a.x)>8.) return vec4(99.,0.,1.,0.); vec2 b=texelFetch(uDrg,i+ivec2(1,0),0).rg,c=texelFetch(uDrg,i+ivec2(0,1),0).rg,d=texelFetch(uDrg,i+ivec2(1,1),0).rg; return vec4(mix(mix(a,b,f.x),mix(c,d,f.x),f.y),normalize(vec2(mix(b.x-a.x,d.x-c.x,f.y),mix(c.x-a.x,d.x-b.x,f.x)))); }
float osDrogi(float y){ float t=(y+27.)/35.; return 44.07135+t*(2.99982+t*(-3.72404+t*(3.18545+t*(-2.20206+t*(1.57096+t*(.41128-.72356*t)))))); }
float nw(vec2 p){ return vn(p)*.6+vn(p*2.17+5.)*.28+vn(p*4.7+11.)*.12; }
// szum obracany co oktawę: przy progowaniu nie widać kratki
float sz(vec2 p){ const mat2 m=mat2(.8,.6,-.6,.8); float a=vn(p)*.48; p=m*p*2.13+3.; a+=vn(p)*.28; p=m*p*2.21+7.; a+=vn(p)*.16; p=m*p*2.17+1.; return a+vn(p)*.08; }
float n1(float x,float s){ float i=floor(x),f=x-i; f=f*f*(3.-2.*f); return mix(h11(i+s*57.3+200.),h11(i+s*57.3+201.),f); }
// obła bryłka w komórce siatki: ile = szansa, że w ogóle jest
float gruda(vec2 p,float ile){ if(ile<.02) return 0.; p+=(vec2(vn(p*2.6),vn(p*2.6+9.))-.5)*.42; vec2 i=floor(p),f=p-i; vec3 r=h32(i+3.); float R=.14+.30*r.z*r.z; vec2 d=f-mix(vec2(R),vec2(1.-R),r.xy); d*=vec2(1.,.75+.5*r.x); float q=max(0.,1.-dot(d,d)/(R*R)); return smoothstep(.0,.12,ile-h21(i+71.))*q*(1.6-.6*q)*R; }
// przejazdy aut: środek śladu i jego siła w danym miejscu drogi; ostatnie dwa schodzą pod auta
float pO[7],pS[7]; vec4 wol0; float bi0;
void przejazdy(float y){ for(int i=0;i<7;i++){ float s=float(i)*3.7+1.,a=i<2?.55:i<4?1.35:i<5?2.6:4.4,o=i<5?(i==1?-.22:.10):2.05; pO[i]=o+(n1(y*(i<4?.13:.21),s)-.5)*a+(n1(y*.71,s+1.)-.5)*.10; pS[i]=i<2?.62+.38*n1(y*.4,s+2.):smoothstep(.34,.62,n1(y*.23,s+2.))*(i<5?.85:.75); } }
// wolnozmienne szumy liczone raz na piksel: x poszarpanie, y płaty, z resztki w koleinie, w poziom wody; bi0: gdzie widać bieżnik
void tlo(vec2 k,float px){ wol0=vec4(nw(k*vec2(3.1,2.3)),nw(k*vec2(.9,.5)+21.),nw(k*vec2(1.7,.8)+13.),nw(k*vec2(.60,.26)+7.)); bi0=px<.018?smoothstep(.52,.66,nw(k*vec2(1.1,.55)+40.))*smoothstep(.30,.55,vn(k*19.+5.)):0.; }
// x: wysokość brei w metrach, y: rozjeżdżenie 0..1, z: woda i lód 0..1, w: wał przy koleinie. dr: 1 na jezdni, 0 na śniegu pod autami
vec4 breja(vec2 k,float px,float dr){
  float f1=1.-smoothstep(.02,.07,px),f2=1.-smoothstep(.005,.018,px),n3=wol0.x,n9=f1>0.?vn(k*vec2(12.,9.)+7.):.5,s=.030+px*1.3; float jag=(n3-.5)*.17+(n9-.5)*.075*f1+(f2>0.?(vn(k*33.)-.5)*.034*f2:0.);
  float wol=1.,wal=0.,naj=9.,bx=0.,id=0.; for(int i=0;i<7;i++){ float u=k.x-pO[i],q=abs(u)-.68,d=abs(q); if(d>.45) continue; float w=smoothstep(.095+s,.095-s,d+jag)*pS[i]; wol*=1.-.86*w; wal=max(wal,exp(-pow((d+jag*.8-.165)/.055,2.))*pS[i]); if(d<naj&&pS[i]>.4){ naj=d; bx=q; id=float(i); } }
  float r=1.-wol; wal*=1.-r; float gr=vn(k*vec2(6.3,5.1)+2.)*.68+vn(k*vec2(14.,11.5)+7.)*.32,pl=wol0.y; vec2 kr=mat2(.83,.56,-.56,.83)*k;
  float h=mix(.052*(.30+.95*gr*mix(.6,1.25,pl)),.006+.020*smoothstep(.40,.70,wol0.z)*(.5+gr),r)+wal*.044*(.35+1.2*n9);
  if(f1>0.){ float zi=sz(kr*17.)-.5; h+=(gruda(kr*6.5,.50*wal)*.16*(1.-.75*r)+gruda(kr.yx*14.+3.,.46*wal)*.075*(1.-.55*r)+zi*(.026+.022*wal)*(1.-.66*r))*f1; } if(f2>0.) h+=((vn(k*61.)-.5)*.0060+(vn(kr*131.)-.5)*.0026)*f2*(1.-.55*r);
  // odcisk bieżnika: tylko tam, gdzie ostatnie auto przejechało po ubitej brei, wykruszony
  float bi=r*f2*bi0*smoothstep(.085,.06,naj); if(bi>.01) h+=bi*.0075*(smoothstep(.22,.36,abs(fract(k.y*21.+abs(bx)*13.+id*.37+n9*.5)-.5))*smoothstep(.006,.014,abs(abs(bx)-.028))-.6);
  float lvl=-.005+.036*smoothstep(.40,.66,wol0.w)*dr+.007*r; float wo=smoothstep(-.0030-px*.12,.0050+px*.25,lvl-h)*dr; return vec4(mix(h,lvl,wo),r,wo,wal); }
vec3 zarL(vec3 p,vec3 n,vec3 v,float ro,out vec3 sp){ vec3 e=vec3(0.); sp=vec3(0.); float a2=ro*ro*ro*ro; for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-p; float r2=dot(l,l); l/=sqrt(r2); vec3 L=uLampC[i].rgb/r2*(uLampC[i].w>.5?smoothstep(-.1,.25,l.y):1.); float nl=max(dot(n,l),0.); e+=L*nl; vec3 h=normalize(l+v); float nh=max(dot(n,h),0.),q=nh*nh*(a2-1.)+1.; sp+=L*nl*a2/(q*q)*(.03+.97*pow(1.-max(dot(v,h),0.),5.))/max(.12,max(dot(n,v),.05)); } return e+vec3(.060,.052,.050)*(.55+.45*n.y); }
// skocznia: przybliżona bryła do cienia, klepnięcia łopatą (xy pochylenie płatka, z odległość od krawędzi)
float skoH(vec2 s){ float k=pow(clamp((s.x+uSkw.x)/uSkw.x,0.,1.),2.7); return uSkw.z*k*(1.-smoothstep(.0,.32,s.x))*(1.-smoothstep(uSkw.y,uSkw.y+.14+.36*k,abs(s.y))); }
vec3 klep(vec2 p){ vec2 i=floor(p),f=p-i; float a=9.,b=9.; vec2 t=vec2(0.); for(int y=-1;y<2;y++) for(int x=-1;x<2;x++){ vec2 g=vec2(x,y); vec3 r=h32(i+g+17.); float d=length((g+r.xy-f)*vec2(1.,.8+.5*r.z)); if(d<a){ b=a; a=d; t=h32(i+g+91.).xy-.5; } else b=min(b,d); } return vec3(t,b-a); }
`;
T = zam(T, 'void main(){', DROGA + 'void main(){');
T = zam(T, '  if(ctr){ c*=1.-sl.r*.20*fd;', `  float blo=0.;
  if(ctr){ float yy=-vP.z,kz=1.; vec2 k,ex=vec2(1.,0.),ey=vec2(0.,-1.); if(uGra<1.5){ float xc=osDrogi(yy),sk=osDrogi(yy+.5)-osDrogi(yy-.5); k=vec2((vP.x-xc)/sqrt(1.+sk*sk),yy); } else { vec4 m=mapaD(vec2(vP.x,yy)); k=m.xy; yy=k.y; ex=vec2(m.z,-m.w); ey=-m.wz; kz=smoothstep(-59.5,-47.,vP.x); }
    if(DROGA_&&k.x>-3.9&&k.x<5.4&&yy<6.){ c=mix(c,vec3(dot(c,vec3(.32,.56,.12)))*vec3(1.24,.98,.72),.65*kz*smoothstep(3.9,2.9,-k.x)*smoothstep(5.4,4.4,k.x)*smoothstep(6.,3.5,yy)); float kon=smoothstep(6.,3.5,yy)*kz,ne=nw(k*vec2(1.1,.8)+3.),ns=nw(k*5.),dr=1.-smoothstep(1.95,2.55,abs(k.x)+(ne-.5)*1.5+(ns-.5)*.65); przejazdy(yy); tlo(k,px);
      float e=max(.005,px*1.2); vec4 b=vec4(0.); vec2 bxy=vec2(0.); int ile=uJak.y>.5?3:1; for(int j=0;j<ile;j++){ vec4 t=breja(k+vec2(j==1?e:0.,j==2?e:0.),px,dr); if(j==0) b=t; else if(j==1) bxy.x=t.x-b.x; else bxy.y=t.x-b.x; } float par=smoothstep(1.6,2.4,k.x)*smoothstep(5.3,4.2,k.x)*smoothstep(-52.,-44.,yy),on=max(dr,max(max(b.y,b.w*.8)*.80,par*.50*smoothstep(.42,.70,nw(k*vec2(1.6,1.1)+15.)+(ns-.5)*.3)))*kon;
      if(on>.004){ float f2=1.-smoothstep(.005,.018,px),f1=1.-smoothstep(.02,.07,px),dz=mix(.5,vn(k*95.),f2),gz=sz(k*7.+3.),pl=nw(k*vec2(1.3,.7)+6.); vec2 gb=ex*bxy.x+ey*bxy.y; vec3 nb=normalize(n-vec3(gb.x,0.,gb.y)/e*(1.-b.z)*1.05+vec3(vn(k*7.)-.5,0.,vn(k*7.+5.)-.5)*.035*b.z);
        // od brudnego śniegu przez szarą breję po mokry asfalt
        float wys=smoothstep(.012,.062,b.x+(gz-.5)*.016); vec3 bre=mix(vec3(.092,.089,.088),vec3(.215,.210,.210),smoothstep(.30,.72,gz*.6+pl*.4)),sni=mix(vec3(.36,.355,.36),vec3(.60,.605,.62),smoothstep(.40,.72,pl*.55+gz*.45)); vec3 al=mix(bre,sni,wys*(1.-.72*b.y)); al*=.80+.40*dz;
        float as=smoothstep(.55,.85,b.y+(gz-.5)*.35)*smoothstep(.40,.56,nw(k*vec2(1.5,.55)+27.)+(ns-.5)*.16)*smoothstep(.024,.010,b.x)*dr; vec3 asf=vec3(.040,.040,.042)*(.55+.9*dz)+.05*smoothstep(.80,.92,vn(k*140.))*f2; al=mix(al,asf,as);
        // lód: ciemny, przy brzegu biały od powietrza, miejscami zmatowiały
        float mat=smoothstep(.50,.80,sz(k*vec2(3.1,2.3)+33.)+(ns-.5)*.12),rant=b.z*(1.-b.z)*4.; al=mix(al,mix(vec3(.034,.035,.038),vec3(.20,.205,.215),mat*.75),b.z*.93); al=mix(al,vec3(.42,.425,.44),rant*.14*f1*gz);
        // świeży śnieg przyprószył wierzch grud i zmatowiały lód
        float pr=mix(.40,smoothstep(.32,.74,sz(k*29.)),f2)*mix(.24+.42*wys,.10+.42*mat,b.z)*(1.-.80*b.y*(1.-b.z))*smoothstep(.55,.95,nb.y); al=mix(al,vec3(.70,.705,.72),pr);
        al*=mix(1.,.62+.42*smoothstep(.0,.030,b.x),f1*(1.-b.z)*(1.-as*.6));
        float mok=max(b.z*(1.-.65*mat)*(1.-pr),max(as*.62,b.y*.34)*(1.-pr)),ro=mix(.70,mix(.40,.11,b.z*(1.-mat)),mok); vec3 sp,s2,L=zarL(vP,nb,v,ro,sp); if(dr<.98) L=mix(c/.74*clamp(L/zarL(vP,n,v,.7,s2),.45,1.7),L,dr); L=mix(vec3(dot(L,vec3(.3,.6,.1))),L,.88);
        vec3 cb=al*L+sp*(.05+.95*mok)*mix(.35,1.,dr)*(1.-.60*b.z); if(mok*dr>.03){ float F=.02+.98*pow(1.-max(dot(nb,v),0.),5.); vec3 rf=reflect(-v,nb); rf.y=abs(rf.y); cb+=min(env(vP,rf),vec3(36.))*F*mok*mix(.30,1.,b.z)*dr; } c=mix(c,cb,on); blo=on; }
      // pobocze: zgarnięte brudne grudy
      float po=smoothstep(.75,.0,abs(abs(k.x)-2.65))*(1.-on)*kon; c*=mix(vec3(1.),mix(vec3(.56,.55,.545),vec3(.97),smoothstep(.34,.60,nw(k*6.5+9.))),po*.75); }
    vec2 s0=vP.xz-uSko.xy,s1=vec2(dot(s0,uSko.zw),dot(s0,vec2(-uSko.w,uSko.z))); if(SKOCZ_&&s1.x>-13.&&s1.x<3.6&&abs(s1.y)<3.4){ float a=s1.x,bb=abs(s1.y),f1=1.-smoothstep(.008,.035,px),ro=0.,rg=0.;
      // wyjeżdżony środek: kilka par rowków po płozach, zaczynają się już na rozbiegu
      for(int i=0;i<4;i++){ float u=abs(s1.y-(n1(a*.7,float(i)+3.)-.5)*(.18+.10*float(i)))-.167,w=.020+px*.8,z=exp(-u*u/(w*w))*(.55+.45*n1(a*1.3,float(i)+9.)); ro=max(ro,z); rg+=-2.*u/(w*w)*z*sign(s1.y)*.004; } float naz=smoothstep(-12.6,-10.6,a)*smoothstep(-1.6,-2.8,a); c*=1.-naz*(.30*ro+.15*smoothstep(.52,.30,bb+(nw(s1*vec2(1.2,5.))-.5)*.14));
      if(a>-uSkw.x-.4){
      // cień bryły na śniegu i na niej samej (stok opada tu o 0,36 m na metr)
      float cw=.02,co=0.,h0=skoH(s1); for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-vP; float r2=dot(l,l),w=uLampC[i].r/r2; cw+=w; if(w<.003) continue; l/=sqrt(r2); vec2 d=vec2(dot(l.xz,uSko.zw),dot(l.xz,vec2(-uSko.w,uSko.z))); float o=0.,t=.14; for(int j=0;j<5;j++){ o=max(o,smoothstep(.02,.10+t*.06,skoH(s1+d*t)-h0-(l.y+.36*d.x)*t)); t*=1.62; } co+=w*o; } float cien=1.-.72*co/cw; cien*=.80+.20*exp(-max(0.,skoH(s1*vec2(.90,.86))-h0)*4.);
      float kk=pow(clamp((a+uSkw.x)/uSkw.x,0.,1.),2.7),bw=bb+(nw(s1*3.)-.5)*.22,m=smoothstep(-uSkw.x+.2,-uSkw.x+1.3,a+(nw(s1*2.6+8.)-.5)*.9)*smoothstep(.62,.30,a+(nw(s1*4.)-.5)*.3)*smoothstep(uSkw.y+.22+.36*kk,uSkw.y+.04+.30*kk,bw);
      if(m>.003){ vec3 t1=normalize(vec3(uSko.z,0.,uSko.w)-n*dot(vec3(uSko.z,0.,uSko.w),n)),t2=cross(t1,n); if(dot(t2.xz,vec2(-uSko.w,uSko.z))<0.) t2=-t2;
        vec2 q=vec2(a-.9*(vP.y+.0),s1.y+sign(s1.y)*max(0.,bb-uSkw.y+.05)*1.1); float tor=smoothstep(.46,.30,bb+(nw(s1*vec2(1.2,5.))-.5)*.12)*smoothstep(.02,-.10,a),rek=1.-tor; float f2=1.-smoothstep(.003,.012,px);
        vec3 kl=klep(q*vec2(4.7,4.1)+(vec2(sz(q*4.),sz(q*4.+4.))-.5)*1.3); vec2 e=vec2(.006,0.); float ge=.12+.28*smoothstep(.0,.25,a);
        #define SKG(p) (gruda((p)*8.5,ge*.75)*.115*f1+gruda((p).yx*19.+5.,ge)*.050*f1+(sz((p)*23.)*.020)*f2)
        float g0=SKG(q); vec2 gg=vec2(SKG(q+e)-g0,SKG(q+e.yx)-g0)/e.x*rek; if(fd>.01){ float h=hh(q); gg+=vec2(hh(q+vec2(.0022,0.))-h,hh(q+vec2(0.,.0022))-h)/.0022*fd*(.25+.75*rek); } vec2 ti=kl.xy*.86*f1*rek*smoothstep(.0,.26,kl.z);
        ro*=tor; rg*=tor*f1;
        vec3 ns=normalize(n-t1*(gg.x+ti.x)-t2*(gg.y+ti.y-rg)),sp,L=zarL(vP,ns,v,.62,sp); L=mix(vec3(dot(L,vec3(.3,.6,.1))),L,.82)*vec3(1.,.98,.955); float sz=smoothstep(.10,.0,kl.z)*rek*f1; float kra=smoothstep(uSkw.y-.22,uSkw.y-.04,bw)*smoothstep(uSkw.y+.20,uSkw.y+.02,bw)+smoothstep(-.12,-.02,a)*smoothstep(.10,.0,a); vec3 al=vec3(.80,.805,.82)*(.88+.20*nw(q*vec2(3.,4.)))*(1.-.14*sz)*(1.-.34*ro)*mix(vec3(1.),vec3(.76,.79,.83),tor*(1.-min(kra,1.)))*(1.+.16*min(kra,1.)); al*=mix(vec3(1.),vec3(.80,.775,.75),smoothstep(.60,.74,nw(q*3.3+14.))*rek*.7); al*=.86+.22*smoothstep(.0,.012,g0);
        c=mix(c,al*L*1.08+sp*.12*tor,m*.96); } c*=cien; } } }
  if(ctr){ c*=1.-sl.r*.20*fd;`);
T = zam(T, 'c+=S*snow*uGlint', 'c+=S*snow*(1.-.93*blo)*uGlint');
// iskry zapalają trzy najmocniejsze lampy w tym miejscu, wybrane raz na piksel tuż przed iskrami (wcześniej trzymałyby rejestry przez całą breję i cienie)
T = zam(T, 'for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-vP; float d2=dot(l,l); vec3 h=normalize(l/sqrt(d2)+v); float g=max(dot(h,m),0.); g=exp((g-1.)*520.); sc+=uLampC[i].rgb/d2*g; }', 'sc=e1*exp((dot(a1,m)-1.)*520.)+e2*exp((dot(a2,m)-1.)*520.)+e3*exp((dot(a3,m)-1.)*520.);');
T = zam(T, 'for(int k=0;k<2;k++){ float cs=', `if(blo<.9&&px<.09&&snow>.003){ vec3 a1=n,a2=n,a3=n,e1=vec3(0.),e2=e1,e3=e1; float m1=0.,m2=0.,m3=0.;
    for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-vP,e=uLampC[i].rgb/dot(l,l); float w=e.r; if(w>m1){ m3=m2; a3=a2; e3=e2; m2=m1; a2=a1; e2=e1; m1=w; a1=l; e1=e; } else if(w>m2){ m3=m2; a3=a2; e3=e2; m2=w; a2=l; e2=e; } else if(w>m3){ m3=w; a3=l; e3=e; } } a1=normalize(normalize(a1)+v); a2=normalize(normalize(a2)+v); a3=normalize(normalize(a3)+v);
    for(int k=0;k<2;k++){ float cs=`);
T = zam(T, 'c+=S*snow*(1.-.93*blo)', '} c+=S*snow*(1.-.93*blo)');
T = zam(T, 'length(f-of));', 'length(f-of))*(k==0?1.-fr:fr); if(shape<=.004) continue;'); T = zam(T, 'S+=sc*hue*shape*(k==0?1.-fr:fr);', 'S+=sc*hue*shape;');
if (DRUGA) {
  // stok ma tu mniejszy spadek przy skoczni; droga wychodzi z mapy na północy i na zachodzie, parking leży po jej zachodniej stronie
  T = zam(T, 'l.y+.36*d.x', 'l.y+.18*d.x'); T = zam(T, 'kz=smoothstep(-59.5,-47.,vP.x);', 'kz=mix(smoothstep(-67.4,-61.,vP.x),1.,smoothstep(100.,92.,vP.z))*smoothstep(-79.4,-70.,vP.z);');
  T = zam(T, 'smoothstep(-52.,-44.,yy)', `smoothstep(${ul(PARK[0] - 6)},${ul(PARK[0])},yy)*smoothstep(${ul(PARK[1] + 6)},${ul(PARK[1])},yy)`);
  // lód: wypalone światło zostaje, dochodzą rysy po płozach, połysk latarń i odbicie nieba; granice jak lod() w mapa2.js
  const L = M2.J.lod; T = zam(T, 'void main(){', `// odbicie w lodzie: jasna mgła nad osiedlem i długie, pionowe smugi od latarń, jak na mokrej tafli
vec3 lodOdb(vec3 p,vec3 r,float mat){ float h=max(r.y,0.); vec3 c=mix(vec3(.052,.041,.032),vec3(.018,.018,.021),1.-exp(-h*5.)); vec2 rh=r.xz/max(length(r.xz),1e-4); float re=atan(r.y,length(r.xz));
  for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-p; float d=length(l.xz),r2=dot(l,l),ka=1.-dot(rh,l.xz/max(d,.01)),de=re-atan(l.y,d); c+=uLampC[i].rgb/(r2*.35+90.)*(3.4*exp(-ka*mix(5200.,900.,mat))+.62*exp(-ka*70.))*exp(-de*de*mix(5.,3.5,mat)); }
  float az=atan(rh.x,rh.y),w=pow(vn(vec2(az*46.,3.)),4.)+.8*pow(vn(vec2(az*130.,8.)),5.); return c+vec3(1.,.70,.40)*w*mix(.46,.2,mat)*exp(-re*re*7.); }   // na końcu światła okien całego osiedla
float lodM(vec2 q){ float y=-q.y,f=smoothstep(${ul(L.y1 - 7)},${ul(L.y1 + 9)},y)*(1.-smoothstep(${ul(L.y0 - 4)},${ul(L.y0 + 1.5)},y)); if(f<=.15) return 0.; float w=${ul(L.w)}*(.55+.45*f)+(vn(q*vec2(2.,1.3))-.5)*.16+(vn(q*11.)-.5)*.05; return (1.-smoothstep(w-.10,w+.05,abs(q.x-${ul(L.x)})))*smoothstep(.2,.45,f); }
void main(){`);
  T = zam(T, '  vec3 E=vec3(0.),Ld=', '  vec3 cB=c; vec3 E=vec3(0.),Ld=');
  T = zam(T, '  float blo=0.;\n', `  float blo=0.,ld=ctr?lodM(vP.xz):0.; if(ld>.003){ vec2 q1=vP.xz; float f2=1.-smoothstep(.003,.012,px),f1=1.-smoothstep(.02,.09,px),r1=vn(vec2(q1.x*70.+vn(q1*.7)*4.,q1.y*.8)),r2=vn(vec2(q1.x*210.+vn(q1*.9+5.)*5.,q1.y*2.1+9.)),ry=smoothstep(.70,.93,r1)*.7*f1+smoothstep(.76,.95,r2)*.55*f2,mat=smoothstep(.40,.72,nw(q1*vec2(2.1,.30)+31.));
    vec3 nb=normalize(n+vec3((vn(q1*vec2(4.,.5))-.5)*.030*f1+(r1-.5)*.045*f2,0.,(vn(q1*vec2(3.,.8)+7.)-.5)*.022*f1)),sp; zarL(vP,nb,v,mix(.11,.27,mat),sp); float sz=dot(cB,vec3(.3,.6,.1)); vec3 ci=mix(cB,vec3(sz)*vec3(1.03,1.,.96),.75)*mix(.42,.92,mat*.6)*(1.+1.5*ry)+sp*mix(1.5,.95,mat);
    float F=.05+.95*pow(1.-max(dot(nb,v),0.),4.); vec3 rf=reflect(-v,nb); rf.y=abs(rf.y); ci+=min(lodOdb(vP,rf,mat)+env(vP,rf)*.35,vec3(30.))*F*mix(1.5,.6,mat)*(1.-.45*min(ry,1.)); c=mix(c,ci,ld); blo=ld*.8; }
`);
  // z dala od latarń śnieg nie jest szary i płaski: łuna osiedla wydobywa fakturę i zapala drobne iskry
  T = zam(T, 'Ld=vec3(0,.12,0); float W=0.;', 'Ld=vec3(.050,.045,.036); float W=0.; { float lm=dot(c,vec3(.3,.6,.1)); c*=mix(vec3(1.),vec3(1.20,1.13,1.03),smoothstep(.16,.03,lm)); }');
  T = zam(T, 'vec3 a1=n,', 'vec3 b1=normalize(vec3(.55,.42,.72)+v),b2=normalize(vec3(-.62,.38,.55)+v),b3=normalize(vec3(.1,.5,-.86)+v); vec3 a1=n,');
  T = zam(T, 'vec3 hue=.94+', 'sc+=vec3(.16,.150,.135)*(exp((dot(b1,m)-1.)*520.)+exp((dot(b2,m)-1.)*520.)+exp((dot(b3,m)-1.)*520.)); vec3 hue=.94+');
}
export const TEREN_F = terenOddal(T);

// ---------------------------------------------------------------- światło obiektów ruchomych
const SWIATLO = /* glsl */`
uniform float uCien; uniform vec3 uGrunt; uniform float uGlebi;
vec3 swiatlo(vec3 p,vec3 n,vec3 v,vec3 alb,float ro,float f0,float sh,float ao){
  vec3 df=vec3(0.),sp=vec3(0.); float a2=ro*ro*ro*ro;
  for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-p; float r2=dot(l,l); l/=sqrt(r2); vec3 E=uLampC[i].rgb/r2*uCien*(uLampC[i].w>.5?smoothstep(-.1,.25,l.y):1.); float nl=dot(n,l); df+=E*mix(max(nl,0.),max((nl+.35)/1.35,0.),sh); vec3 h=normalize(l+v); float nh=max(dot(n,h),0.),q=nh*nh*(a2-1.)+1.; float F=f0+(1.-f0)*pow(1.-max(dot(v,h),0.),5.); sp+=E*max(nl,0.)*a2/(q*q)*.25*F/max(.1,mix(max(nl,.05),1.,.5)*mix(max(dot(n,v),.05),1.,.5)); }
  vec3 am=mix(uGrunt*.62,vec3(.060,.052,.050)+uGrunt*.10,n.y*.5+.5); float fr=pow(1.-max(dot(n,v),0.),4.); float a3=mix(ao*ao,1.,.15);
  return alb*(df*mix(a3,1.,.35)+am*a3)+sp*ao+alb*sh*fr*(df+am)*1.4*ao; }
`;
// rękawiczka: skórowanie 16 kośćmi palców (macierze i wagi liczy aktorzy.js), zacienienie dobrane do zgięcia palca; rękaw i ściągacz są sztywne
const PALCE_G = /* glsl */`
#ifdef PALCE
in vec4 aI,aW; uniform vec4 uKosc[48];
mat3 kosc(inout vec3 p){ vec4 a=vec4(0.),b=a,c=a; for(int i=0;i<4;i++){ int k=int(aI[i]+.5)*3; a+=uKosc[k]*aW[i]; b+=uKosc[k+1]*aW[i]; c+=uKosc[k+2]*aW[i]; } float r=1.-dot(aW,vec4(1.)); a.x+=r; b.y+=r; c.z+=r; vec4 q=vec4(p,1.); p=vec3(dot(a,q),dot(b,q),dot(c,q)); return transpose(mat3(a.xyz,b.xyz,c.xyz)); }
#endif
`;
export const POZA_V = PALCE_G + /* glsl */`
in vec3 p0; in vec4 n0; in vec2 aU; out vec3 vP; out vec3 vN; out vec2 vU; out float vA; out vec3 vL; uniform vec3 uL0,uH0; uniform vec4 uLU;
#ifdef PALCE
in vec3 aO; uniform float uZg[16];
#else
uniform float uRek;
#endif
void main(){ vec3 p=mix(uL0,uH0,p0),n=n0.xyz; vA=n0.w;
#ifdef PALCE
  n=normalize(kosc(p)*n); float z=0.; for(int i=0;i<4;i++) z+=uZg[int(aI[i]+.5)]*aW[i]; vA=z<1.?mix(aO.x,aO.y,z):mix(aO.y,aO.z,z-1.);
#else
  // rękaw z symulacji ma 11–12 cm średnicy, za dużo jak na dziecięcą dłoń: tu szczupleje do ok. 8,5 cm przy ściągaczu i 9,5 cm wyżej, a poduszki pikowania są płytsze
  { float r=length(p.xy),e=smoothstep(.036,.066,p.z),R=mix(.036,.056,e); vec2 u=p.xy/max(r,1e-4); n=normalize(mix(n,vec3(u*sign(dot(n.xy,u)+1e-4),0.),.08*e)); p.xy=u*max(R*mix(.92,mix(.75,.82,smoothstep(.07,.26,p.z)),e)+(r-R)*mix(.92,.78,e),.012); }
  float dl=max(p.z-.20,0.); p.z+=dl*4.6+uRek*clamp((dl-.055)/.020,0.,1.); p.xy*=1.+dl*1.2;
#endif
  vL=p; vU=mix(uLU.xy,uLU.zw,aU); vec4 w=modelMatrix*vec4(p,1.); vP=w.xyz; vN=mat3(modelMatrix)*n; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const PROSTY_V = /* glsl */`
in vec3 p0; in vec4 n0; in vec2 aU; in vec3 aC; out vec3 vP; out vec3 vN; out vec2 vU; out float vA; out vec3 vL; out vec3 vC; uniform vec3 uL0,uH0; uniform vec4 uLU;
void main(){ vec3 p=mix(uL0,uH0,p0); vA=n0.w; vL=p; vC=aC*aC*aC; vU=mix(uLU.xy,uLU.zw,aU); vec4 w=modelMatrix*vec4(p,1.); vP=w.xyz; vN=mat3(modelMatrix)*n0.xyz; gl_Position=projectionMatrix*viewMatrix*w; }`;
// noga: udo i podudzie to dwie kości z miękkim przejściem w kolanie, but obraca się wokół kostki (macierze liczy aktorzy.js)
export const NOGA_V = PROSTY_V.replace('uniform vec4 uLU;', 'uniform vec4 uLU; uniform mat4 uUdo,uPod,uBut; uniform vec3 uKol0,uOs;').replace('vA=n0.w; vL=p;', `vA=n0.w; vL=p; vec3 nn=n0.xyz;
#ifdef KOLOR
  p=(uBut*vec4(p,1.)).xyz; nn=mat3(uBut)*nn;
#else
  float k=smoothstep(-.075,.075,dot(p-uKol0,uOs)); vec3 g=n0.xyz; p=mix((uUdo*vec4(p,1.)).xyz,(uPod*vec4(p,1.)).xyz,k); nn=mix(mat3(uUdo)*g,mat3(uPod)*g,k);
#endif
  `).replace('mat3(modelMatrix)*n0.xyz', 'mat3(modelMatrix)*nn');
const WYB = /* glsl */`
vec3 wyboj(vec3 n,float h,float s){ vec3 dx=dFdx(vP),dy=dFdy(vP); vec3 r1=cross(dy,n),r2=cross(n,dx); float d=dot(dx,r1); vec3 g=sign(d)*(dFdx(h)*r1+dFdy(h)*r2); return normalize(abs(d)*n-s*g); }
float n3(vec3 p){ vec3 i=floor(p),f=fract(p); f=f*f*(3.-2.*f); float a=h21(i.xy+i.z*37.),b=h21(i.xy+vec2(1,0)+i.z*37.),c=h21(i.xy+vec2(0,1)+i.z*37.),d=h21(i.xy+1.+i.z*37.); float z=i.z*37.+37.; float e=h21(i.xy+z),g=h21(i.xy+vec2(1,0)+z),k=h21(i.xy+vec2(0,1)+z),l=h21(i.xy+1.+z); return mix(mix(mix(a,b,f.x),mix(c,d,f.x),f.y),mix(mix(e,g,f.x),mix(k,l,f.x),f.y),f.z); }
float fb3(vec3 p){ return n3(p)*.5+n3(p*2.03+7.)*.27+n3(p*4.1+3.)*.15+n3(p*8.3)*.08; }
`;
// dzianina rękawiczek: oczka i pasy liczone z numeru rządka, jak w Blenderze
export const WELNA_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in float vA; in vec3 vL; out vec4 o; uniform sampler2D uK;
` + WYB + /* glsl */`
vec3 pas(float r){ vec3 N=vec3(.022,.033,.107); if(r<5.5) return N; if(r<13.5) return vec3(.658,.009,.023); if(r<20.5) return vec3(.013,.076,.434); if(r<28.5) return vec3(.855,.456,.018); if(r<35.5) return vec3(.006,.231,.138); if(r<42.5) return vec3(.658,.009,.023); return N; }
void main(){ vec3 n=normalize(vN),v=normalize(uCam-vP); if(dot(n,v)<-.2) n=-n; vec2 dx=dFdx(vU),dy=dFdy(vU); float w=max(length(dx),length(dy)); vec3 k=textureGrad(uK,vU,dx,dy).rgb; float det=1.-smoothstep(.25,.9,w); float gz=textureGrad(uK,(floor(vU*vec2(192.,160.))+.5)/vec2(192.,160.),vec2(0.),vec2(0.)).g; float row=floor(vU.y)+floor(gz*2.+.5)-1.; vec3 c=pas(row+.5); vec2 id=vec2(floor(vU.x),row); c*=.86+.24*h21(id)*det+.10*vn(vU*.35); float fib=vn(vU*vec2(23.,13.)); c=mix(c,c*.18,(1.-smoothstep(0.,.8,k.b))*.85*det); c=mix(c,c*.6+.10,smoothstep(.62,.9,fib)*.35);
  n=wyboj(n,(k.r*.0010+fib*.0002)*det,1.); c*=mix(.80,1.,det); o=vec4(swiatlo(vP,n,v,c,.85,.03,.75,vA),0.); }`;
export const NYLON_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in float vA; in vec3 vL; `+`
#ifdef KOLOR
in vec3 vC;
#endif
out vec4 o; uniform vec3 uKol; uniform sampler2D uT,uSz; uniform float uTx,uSnieg;
` + WYB + /* glsl */`
void main(){ vec3 n=normalize(vN),v=normalize(uCam-vP); if(dot(n,v)<-.2) n=-n; vec3 c=uKol; float h=0.; float d=length(uCam-vP);
#ifdef KOLOR
  c=vC;
#endif
  if(uTx>.5){ vec3 t=texture(uT,vU).rgb; c=mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)); h+=texture(uSz,vU).r*.0017; }
  float big=fb3(vL*22.); c*=.80+.36*big; float cr=min(1.,abs(fb3(vL*38.)-.5)*5.),c2=min(1.,abs(fb3(vL*105.+4.)-.5)*4.); h+=cr*.0007+c2*.00028*smoothstep(2.5,.8,d); n=wyboj(n,h,1.);
  vec3 ws=vL+.004*vec3(n3(vL*260.),n3(vL*260.+9.),n3(vL*260.+4.)); float s=smoothstep(.62,.80,fb3(ws*38.)*.60+fb3(ws*330.+vL.zxy*90.)*.46+n.y*.17-.17)*uSnieg; c=mix(c,vec3(.72),s); o=vec4(swiatlo(vP,n,v,c,mix(mix(.42,.60,big),.9,s),.05,.18,vA),0.); }`;
export const DREWNO_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in float vA; in vec3 vL; out vec4 o; uniform sampler2D uT,uNm,uAo; uniform mat3 uOb; uniform float uSiedzi;
` + WYB + /* glsl */`
void main(){ vec3 v=normalize(uCam-vP),t=texture(uT,vU).rgb; vec3 c=mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)); c=mix(vec3(dot(c,vec3(.3,.6,.1))),c,.80); vec3 m=texture(uNm,vU).xyz*2.-1.; vec3 n=normalize(uOb*vec3(m.y,m.z,m.x)); vec3 g=normalize(vN); if(dot(n,g)<.1||dot(m,m)<.2) n=g; float ao=texture(uAo,vU).r; float met=1.-smoothstep(.02,.06,max(c.r,c.g)); vec3 ws=vL+.004*vec3(n3(vL*260.),n3(vL*260.+9.),n3(vL*260.+4.)); float s=smoothstep(.58,.74,fb3(ws*vec3(34.,30.,16.))*.62+fb3(ws*300.)*.44+g.y*.10-.12)*smoothstep(.2,.6,g.y)*.85; float sr=smoothstep(.055,.02,vL.y)*smoothstep(.35,.6,n3(vL*120.)); s=max(s,sr); c=mix(c,vec3(.74),s*.85); float cien=uSiedzi*smoothstep(-.15,.1,vL.z)*.55; o=vec4(swiatlo(vP,n,v,c,mix(mix(.42,.34,met),.9,s),mix(.045,.12,met),0.,ao*(1.-cien)),0.); }`;
export const LINA_V = /* glsl */`
in vec3 aP; in vec3 aN; in vec2 aU; out vec3 vP; out vec3 vN; out vec2 vU; void main(){ vP=aP; vN=aN; vU=aU; gl_Position=projectionMatrix*viewMatrix*vec4(aP,1.); }`;
export const LINA_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; out vec4 o;
` + WYB + /* glsl */`
void main(){ vec3 n=normalize(vN),v=normalize(uCam-vP); float a=vU.y,s=vU.x*115.; float p=sin((a*3.+s*.9)),q=sin((a*3.-s*.9)); float h=max(p,q); float f=smoothstep(.02,.004,fwidth(s)*.05+fwidth(a)*.02+length(uCam-vP)*.004); vec3 c=mix(vec3(.036,.020,.011),vec3(.138,.078,.040),smoothstep(-.2,.9,vn(vec2(vU.x*42.,a*.6))*1.3-.2)); c*=mix(.8,.45+.6*smoothstep(-.3,.8,h),f); n=wyboj(n,h*.0007*f,1.); float sn=smoothstep(.66,.8,vn(vec2(vU.x*160.,a*2.))+n.y*.2-.1); c=mix(c,vec3(.6),sn*.5); o=vec4(swiatlo(vP,n,v,c*1.25,.85,.03,.5,.9),0.); }`;
export const MESZEK_V = PALCE_G + /* glsl */`
in vec3 p0; in vec2 aU; in float aS; out vec3 vP; out vec3 vN; out vec2 vU; out float vA; uniform vec3 uL0,uH0,uSrod; uniform vec4 uLU; uniform float uPix;
void main(){ vec3 p=mix(uL0,uH0,p0); kosc(p); vU=mix(uLU.xy,uLU.zw,aU); vec4 w=modelMatrix*vec4(p,1.); vec3 e=w.xyz-uCam; float px=length(e)*uPix; vec3 c=(modelMatrix*vec4(uSrod,1.)).xyz; vN=normalize(w.xyz-c); vec3 s=normalize(cross(e,vN)+1e-5); float R=.00006; float want=max(R,px*.42); vA=clamp(R/want*1.9,.12,.9); vP=w.xyz+s*want*aS; gl_Position=projectionMatrix*viewMatrix*vec4(vP,1.); }`;
export const MESZEK_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in float vA; out vec4 o; vec3 pas(float r){ vec3 N=vec3(.022,.033,.107); if(r<5.5) return N; if(r<13.5) return vec3(.658,.009,.023); if(r<20.5) return vec3(.013,.076,.434); if(r<28.5) return vec3(.855,.456,.018); if(r<35.5) return vec3(.006,.231,.138); if(r<42.5) return vec3(.658,.009,.023); return N; }
void main(){ vec3 v=normalize(uCam-vP); o=vec4(swiatlo(vP,normalize(vN),v,pas(floor(vU.y)+.5)*.8+.05,.9,.04,1.,.85),vA); }`;

// śnieżka: ubity śnieg z grudkami; aSw = barwa światła od gruntu i zasłonięcie lamp w tym miejscu, osobno dla każdej instancji
export const KULA_V = /* glsl */`in vec4 aSw; out vec3 vP; out vec3 vN; out vec3 vL; flat out vec4 vSw; void main(){ mat4 m=modelMatrix*instanceMatrix; vec4 w=m*vec4(position,1.); vP=w.xyz; vL=position; vec3 s=vec3(dot(m[0].xyz,m[0].xyz),dot(m[1].xyz,m[1].xyz),dot(m[2].xyz,m[2].xyz)); vN=mat3(m)*(normal/max(s,vec3(1e-9))); vSw=aSw; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const KULA_F = SWIATLO.replace('uniform float uCien; uniform vec3 uGrunt;', 'flat in vec4 vSw;\n#define uCien vSw.w\n#define uGrunt vSw.xyz\n') + /* glsl */`
in vec3 vP; in vec3 vN; in vec3 vL; out vec4 o;
` + WYB + /* glsl */`
void main(){ vec3 n=normalize(vN),v=normalize(uCam-vP); if(dot(n,v)<-.2) n=-n; float d=length(uCam-vP),h=fb3(vL*5.)*.0045+n3(vL*19.)*.0013; n=wyboj(n,h*(1.-smoothstep(1.5,7.,d)),1.); vec3 c=swiatlo(vP,n,v,vec3(.80,.82,.86)*(.90+.16*n3(vL*7.)),.8,.02,.5,mix(.62,1.,n.y*.5+.5)); o=vec4(c,0.);
#ifdef SWIAT
  o.a=1.;
#endif
}`;

// bałwan: sztywne części z jednym atlasem
export const BALWAN_V = /* glsl */`out vec3 vP; out vec3 vN; out vec2 vU; out vec3 vL; void main(){ vec4 w=modelMatrix*vec4(position,1.); vP=w.xyz; vL=position; vN=mat3(modelMatrix)*normal; vU=uv; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const BALWAN_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in vec3 vL; out vec4 o; uniform sampler2D uT,uNm,uSz;
` + WYB + /* glsl */`
void main(){ vec3 v=normalize(uCam-vP),n=normalize(vN),t=texture(uT,vU).rgb,c=mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)),k=texture(uSz,vU).rgb; if(!gl_FrontFacing) n=-n; vec3 dx=dFdx(vP),dy=dFdy(vP); vec2 ux=dFdx(vU),uy=dFdy(vU); float D=ux.x*uy.y-uy.x*ux.y; vec3 m=texture(uNm,vU).rgb*2.-1.; if(abs(D)>1e-14){ vec3 T=normalize((dx*uy.y-dy*ux.y)*sign(D)),B=normalize((dy*ux.x-dx*uy.x)*sign(D)); n=normalize(n+T*m.x-B*m.y); }
  float d=length(uCam-vP),sn=smoothstep(.30,.55,min(c.r,min(c.g,c.b))); n=wyboj(n,(fb3(vL*24.)*.0022+n3(vL*95.)*.0006)*sn*(1.-smoothstep(1.5,6.,d)),1.); o=vec4(swiatlo(vP,n,v,c,clamp(k.g,.3,1.),.03,mix(.15,.5,sn),k.r*mix(.7,1.,n.y*.5+.5)),1.); }`;
// znajdźki: w śniegu świecą je lampy, a oglądane z bliska (uReka = 1) mają własne ciepłe światło ustawione względem oczu; blacha odbija miękkie okna światła
export const ZNAJ_V = BALWAN_V;
export const ZNAJ_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in vec3 vL; out vec4 o; uniform sampler2D uT,uNm,uSz; uniform float uReka,uMoc; uniform vec3 uPraw,uGora;
vec3 oto(vec3 r,float ro){ float w=mix(.05,.75,ro); vec3 c=mix(vec3(.10,.075,.055),vec3(.24,.20,.17),r.y*.5+.5); vec2 a=r.xy-vec2(-.42,.62); c+=vec3(3.1,2.55,1.9)*smoothstep(.34+w,.34-w*.5,length(a*vec2(1.,1.25)))*step(0.,r.z+.5)/(1.+ro*2.2); a=r.xy-vec2(.80,.10); c+=vec3(1.5,1.05,.62)*smoothstep(.16+w,.16-w*.5,abs(a.x))*smoothstep(.75+w,.75-w*.5,abs(a.y))/(1.+ro*2.2); return c; }
void main(){ vec3 v=normalize(uCam-vP),n=normalize(vN),t=texture(uT,vU).rgb,c=mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)),k=texture(uSz,vU).rgb; vec3 dx=dFdx(vP),dy=dFdy(vP); vec2 ux=dFdx(vU),uy=dFdy(vU); float D=ux.x*uy.y-uy.x*ux.y; vec3 m=texture(uNm,vU).rgb*2.-1.; if(abs(D)>1e-16){ vec3 T=normalize((dx*uy.y-dy*ux.y)*sign(D)),B=normalize((dy*ux.x-dx*uy.x)*sign(D)); n=normalize(n+T*m.x-B*m.y); }
  float ro=clamp(k.g,.12,1.),me=k.b; vec3 z=vec3(0.); if(uReka<.999) z=swiatlo(vP,n,v,c*(1.-.8*me),ro,mix(.04,.55,me),.05,k.r)+c*me*uGrunt*(.7+.5*n.y)*k.r;
  if(uReka>.001){ vec3 b=cross(uPraw,uGora),q=vec3(dot(n,uPraw),dot(n,uGora),dot(n,b)),w=vec3(dot(v,uPraw),dot(v,uGora),dot(v,b)),r=reflect(-w,q); float nv=max(dot(q,w),0.); vec3 df=vec3(2.35,1.95,1.50)*max(dot(q,normalize(vec3(-.5,.75,.62))),0.)+vec3(.95,.62,.34)*max(dot(q,normalize(vec3(.9,.05,.25))),0.)+vec3(.42,.36,.32)*(q.y*.3+.7); vec3 f0=mix(vec3(.04),c,me),F=f0+(max(vec3(1.-ro),f0)-f0)*pow(1.-nv,5.); vec3 h=c*(1.-me)*df*.62*mix(1.,k.r,.8)+oto(r,ro)*F*mix(1.,k.r,.6)*1.15; z=mix(z,h*uMoc,uReka); }
  o=vec4(z,1.-uReka); }`;
// ---------------------------------------------------------------- pies: skórowanie 33 kośćmi, sierść z powłok (jedna instancja = jedna warstwa), włos układa się do tyłu i w dół
export const PIES_V = /* glsl */`
in vec3 aN; in vec2 aU; in vec4 aI;
#ifdef SIERSC
in vec4 aC0,aC1,aC2,aC3;
#else
in vec4 aW;
#endif
in float aF; out vec3 vP; out vec3 vN; out vec2 vU; out vec3 vB; out float vF; out float vH; uniform vec4 uKosc[99]; uniform float uWar,uOdd,uTrz; uniform vec4 uDl[2];
void main(){ float h=uWar>1.5?float(gl_InstanceID)/(uWar-1.):0.; vec3 p=position,n=normalize(aN); vB=p; vF=aF; vH=h; vU=aU;
#ifdef SIERSC
  vec3 cz=mix(vec3(0.,-1.,.15),vec3(0.,-.42,1.),smoothstep(.20,.36,p.y)); vec3 t=cz-n*dot(cz,n); float L=aF*.040; p+=n*L*h*.78+t*L*h*h*.85; p.y-=uTrz*L*h*h*.55; p+=n*uOdd*smoothstep(.17,.04,abs(position.z+.02))*smoothstep(.25,.34,position.y); n=normalize(n+t*.35*h);
#endif
  vec4 a=vec4(0.),b=a,c=a;
#ifdef SIERSC
  // skóra wygładzona z góry (Pies/popraw_wagi.py): każda kość niesie własny punkt aC.xyz z wagą aC.w, więc fałdy w stawach układają się łagodnie
  mat4 C=mat4(aC0,aC1,aC2,aC3); vec3 s=vec3(0.),d=p-position; for(int i=0;i<4;i++){ int k=int(aI[i]+.5)*3; vec4 e=C[i]; s+=vec3(dot(uKosc[k],e),dot(uKosc[k+1],e),dot(uKosc[k+2],e)); a+=uKosc[k]*e.w; b+=uKosc[k+1]*e.w; c+=uKosc[k+2]*e.w; } { // dłoń przygniata sierść
    vec3 g=(modelMatrix*vec4(s,1.)).xyz; float k=max(uDl[0].w*(1.-smoothstep(.045,.085,distance(g,uDl[0].xyz))),uDl[1].w*(1.-smoothstep(.045,.085,distance(g,uDl[1].xyz)))); d*=1.-.72*k; }
  p=s+vec3(dot(a.xyz,d),dot(b.xyz,d),dot(c.xyz,d)); n=
#else
  for(int i=0;i<4;i++){ int k=int(aI[i]+.5)*3; a+=uKosc[k]*aW[i]; b+=uKosc[k+1]*aW[i]; c+=uKosc[k+2]*aW[i]; } vec4 q=vec4(p,1.); p=vec3(dot(a,q),dot(b,q),dot(c,q)); n=
#endif
    vec3(dot(a.xyz,n),dot(b.xyz,n),dot(c.xyz,n));
  vec4 w=modelMatrix*vec4(p,1.); vP=w.xyz; vN=mat3(modelMatrix)*n; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const PIES_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in vec3 vB; in float vF; in float vH; out vec4 o; uniform sampler2D uT,uNm,uSz; uniform vec3 uKol; uniform float uRo,uMe,uWar,uMru,uBl;
` + WYB + /* glsl */`
vec3 lin(vec3 t){ return mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)); }
void main(){ vec3 n=normalize(vN),v=normalize(uCam-vP); if(dot(n,v)<-.2) n=-n; vec3 c=uKol; float ro=uRo,a=1.,ao=1.,sh=.1,f0=.04;
#ifdef SIERSC
  c=lin(texture(uT,vU).rgb); float fu=smoothstep(.02,.10,vF); if(vH>0.&&vF<.03) discard;
  float w=length(fwidth(vB))*520.,det=1.-smoothstep(.55,1.7,w); float g=n3(vB*520.)*.62+n3(vB*230.+5.)*.38; if(uBl>.01) g=mix(g,n3(vB*1150.+3.)*.58+n3(vB*430.)*.30+n3(vB*170.+9.)*.12,uBl); g=smoothstep(.24,.76,g); float kep=n3(vB*70.);
  if(vH>0.){ float cel=vH*(.92+.25*(1.-kep)); a=mix(1.-cel*.96,clamp((g-cel)/max(.16,w*.22)+.5,0.,1.),det); if(a<.06) discard; }
  c*=mix(1.,mix(.45,1.16,vH)*(.80+.36*mix(.5,g,det))*(.86+.26*kep),fu); ao=mix(1.,mix(.55,1.,vH),fu); ro=mix(clamp(texture(uSz,vU).g,.12,1.),.62,fu); sh=mix(.25,.75,fu);
  { vec3 dx=dFdx(vP),dy=dFdy(vP); vec2 ux=dFdx(vU),uy=dFdy(vU); float D=ux.x*uy.y-uy.x*ux.y; vec3 m=texture(uNm,vU).rgb*2.-1.; if(abs(D)>1e-14){ vec3 T=normalize((dx*uy.y-dy*ux.y)*sign(D)),B=normalize((dy*ux.x-dx*uy.x)*sign(D)); n=normalize(n+(T*m.x-B*m.y)*mix(.9,.35,fu)); } }
  // powieka schodzi z góry po gałce oka
  { vec3 oc=vB-vec3(sign(vB.x)*.0382,.5645,-.3828); float ok=step(length(oc),.0205)*(1.-fu); if(ok>.5&&uMru>.01){ float h=oc.y-abs(oc.z+.002)*.12,l=mix(.0165,-.0095,uMru),z=smoothstep(l-.0005,l+.0005,h); vec3 pw=vec3(.115,.070,.040)*(.75+.5*n3(vB*900.)); pw*=1.-.55*smoothstep(.0022,.0,abs(h-l)); c=mix(c,pw,z); ro=mix(ro,.62,z); sh=mix(sh,.3,z); } }
  float sn=smoothstep(.60,.74,fb3(vB*46.)*.7+n3(vB*300.)*.3)*smoothstep(.35,.95,n.y)*fu*smoothstep(.3,.9,vH); c=mix(c,vec3(.70),sn*.55);
#endif
#ifdef TEKST
  c=lin(texture(uT,vU).rgb);
#endif
#ifdef WNETRZE
  c*=.55;
#endif
  f0=mix(f0,.6,uMe); o=vec4(swiatlo(vP,n,v,c*(1.-uMe*.7),ro,f0,sh,ao),a); }`;

// ---------------------------------------------------------------- spacerowicz (model Pan/) i jego papieros
const ZAREK = /* glsl */`uniform vec4 uZar; vec3 zarek(vec3 p,vec3 n){ vec3 l=uZar.xyz-p; float r2=dot(l,l)+.0004; return vec3(1.,.30,.05)*uZar.w/r2*max(dot(n,l/sqrt(r2))*.7+.3,0.); }
`;
export const PIESZY_V = /* glsl */`
in vec3 aN; in vec2 aU; in vec4 aI,aW; out vec3 vP; out vec3 vN; out vec2 vU; out vec3 vR; uniform vec4 uKosc[93];
void main(){ vec4 a=vec4(0.),b=a,c=a; for(int i=0;i<4;i++){ int k=int(aI[i]+.5)*3; a+=uKosc[k]*aW[i]; b+=uKosc[k+1]*aW[i]; c+=uKosc[k+2]*aW[i]; } vec4 q=vec4(position,1.); vec3 p=vec3(dot(a,q),dot(b,q),dot(c,q)),n=vec3(dot(a.xyz,aN),dot(b.xyz,aN),dot(c.xyz,aN));
  vec4 w=modelMatrix*vec4(p,1.); vP=w.xyz; vN=mat3(modelMatrix)*n; vU=aU; vR=position; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const PIESZY_F = SWIATLO + ZAREK + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in vec3 vR; out vec4 o; uniform sampler2D uT,uNm,uSz; uniform float uMru;
vec3 lin(vec3 t){ return mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)); }
void main(){ vec3 v=normalize(uCam-vP),n=normalize(vN); float ro=.8,sh=.25; vec4 t=texture(uT,vU); vec3 c=lin(t.rgb);
#ifdef WLOSY
  if(t.a<.4) discard; if(dot(n,v)<0.) n=-n; sh=.6;
#else
  if(dot(n,v)<-.2) n=-n; ro=clamp(texture(uSz,vU).g,.25,1.); vec3 dx=dFdx(vP),dy=dFdy(vP); vec2 ux=dFdx(vU),uy=dFdy(vU); float D=ux.x*uy.y-uy.x*ux.y; vec3 m=texture(uNm,vU).rgb*2.-1.; if(abs(D)>1e-14){ vec3 T=normalize((dx*uy.y-dy*ux.y)*sign(D)),B=normalize((dy*ux.x-dx*uy.x)*sign(D)); n=normalize(n+(T*m.x-B*m.y)*.9); }
#endif
  // skóra: miękkie przejście światła i cienia, mniej ceglasta barwa; oczy z białkiem i powieką, która mruga
  float ti=smoothstep(1.45,1.47,vR.y)*smoothstep(1.645,1.635,vR.y)*smoothstep(-.065,-.085,vR.z),sk=0.;
#ifndef WLOSY
  vec3 oc=vR-vec3(sign(vR.x)*.0336,1.588,-.1195); float ok=step(length(oc),.0132)*ti; sk=smoothstep(.46,.58,(c.r-c.b)/max(c.r,.001))*smoothstep(1.44,1.46,vR.y)*(1.-ok);
  if(ok>.5){ c*=1.55; float h=oc.y+oc.x*sign(vR.x)*.15,l=mix(.0062,-.0048,uMru),z=smoothstep(l-.0004,l+.0004,h); c=mix(c,vec3(.36,.185,.130)*(.75+.25*smoothstep(l,l+.0022,h)),z); c*=1.-.7*smoothstep(.0009,.0,abs(h-l))*step(.02,uMru); ro=mix(.10,.55,z); }
  c=mix(c,mix(vec3(dot(c,vec3(.3,.55,.15))),c,.80)*vec3(1.10,1.13,1.16),sk); sh=mix(sh,.62,sk); c*=mix(1.35,1.,max(sk,ti));
#endif
  // śnieg na czapce i ramionach, nigdy na twarzy
  float ny=mix(n.y,normalize(vN).y,.6),sn=smoothstep(.62,.95,ny+(fbm(vP.xz*19.)-.45)*.5)*smoothstep(1.30,1.40,vR.y)*(1.-ti)*(1.-sk)*.55; c=mix(c,vec3(.72,.74,.78),sn); ro=mix(ro,.85,sn);
  float ao=mix(.55,1.,smoothstep(.0,.55,vR.y)); o=vec4(swiatlo(vP,n,v,c,ro,.04,sh,ao)+c*(zarek(vP,n)+uGrunt*mix(.55*(.6+.4*n.y),.34,sk)),1.); }`;
export const PET_V = /* glsl */`out vec3 vP; out vec3 vN; out float vH; void main(){ vec4 w=modelMatrix*vec4(position,1.); vP=w.xyz; vN=normalize(mat3(modelMatrix)*vec3(normal.x,0.,normal.z)); vH=position.y; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const PET_F = SWIATLO + /* glsl */`in vec3 vP; in vec3 vN; in float vH; out vec4 o; uniform float uDl,uIle; void main(){ float x=vH*uDl,k=uDl-x; vec3 c=mix(vec3(.62,.33,.12),vec3(.80,.79,.76),smoothstep(.0205,.0215,x)); c=mix(c,vec3(.16,.155,.15),smoothstep(.010,.008,k)); float z=smoothstep(.0045,.0015,k)*(.6+.8*vn(vP.xz*900.)); o=vec4(swiatlo(vP,normalize(vN),normalize(uCam-vP),c,.8,.04,.3,1.)+vec3(1.,.22,.03)*z*uIle*2.4,1.); }`;

// ---------------------------------------------------------------- ślady: dorysowywane do tekstury kafla
export const SLAD_V = /* glsl */`precision highp float; in vec3 position; in vec4 aM; in vec4 aX; out vec2 q; flat out vec2 k; uniform vec4 uTile; void main(){ q=position.xy; k=aX.zw; vec2 d=vec2(cos(aM.z),sin(aM.z)); vec2 p=aM.xy+d*position.y*aX.y+vec2(-d.y,d.x)*position.x*aX.x; vec2 u=(p-uTile.xy)/uTile.z; gl_Position=vec4(u*2.-1.,0.,1.); }`;
export const SLAD_F = /* glsl */`precision highp float; in vec2 q; flat in vec2 k; out vec4 o; void main(){ float a; if(k.y>1.5){ float r=length(vec2(q.x,max(0.,(abs(q.y)-.62)/.38))); a=smoothstep(1.,.72,r)*(.93+.07*sin(q.y*9.+q.x*5.)); } else if(k.y<.5) a=smoothstep(1.,.45,abs(q.x))*smoothstep(1.,.8,abs(q.y)); else { float w=.80+.2*sign(q.y)-.18*exp(-pow((q.y+.1)*4.,2.)); a=smoothstep(1.05,.70,length(vec2(q.x/w,q.y))); a*=.86+.14*sin(q.y*38.); } o=vec4(a*k.x*(k.y>1.5?.55:1.),a*k.x*(k.y>1.5?1.:k.y>.5?.95:.30),0.,a*k.x); }`;

// ---------------------------------------------------------------- cząstki: para z ust i śnieg spod płóz
export const CZAST_V = DEPTH + /* glsl */`
in vec3 position; in vec4 aPz; in vec4 aQ; out vec2 vQ; flat out vec3 vC; flat out vec2 vK; out float vD2; uniform mat4 viewMatrix,projectionMatrix; uniform float uFpx,uCien; uniform vec2 uRes;
void main(){ vec3 p=aPz.xyz; vec4 c=viewMatrix*vec4(p,1.); float d=-c.z; vD2=d; gl_Position=vec4(2.,2.,2.,1.); vC=vec3(0.); vQ=position.xy; vK=aQ.yz; if(aQ.x<=0.||d<.14) return; float r=aPz.w; float mn=.75*d/uFpx; float a=1.; if(r<mn){ a=r*r/(mn*mn); r=mn; } c.xy+=position.xy*r; gl_Position=projectionMatrix*c; vec3 vd=normalize(p-uCam),E=vec3(.045,.040,.042); for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-p; float r2=dot(l,l)+.12; float cs=max(dot(vd,l/sqrt(r2)),0.); E+=uLampC[i].rgb/r2*uCien*(.5+3.5*pow(cs,5.)+8.*pow(cs,40.)); } vC=min(E,vec3(20.))*aQ.x*a*smoothstep(.14,.5,d); }`;
export const CZAST_F = /* glsl */`
in vec2 vQ; flat in vec3 vC; flat in vec2 vK; in float vD2; out vec4 o; uniform vec2 uRes; void main(){ float r=length(vQ); if(r>1.) discard; float a=vK.x>.5?pow(1.-r*r,2.)*(.35+1.1*fbm(vQ*1.7+vK.y*50.+uTime*.12)):smoothstep(1.,.3,r); float dz=lin(texture(tD,gl_FragCoord.xy/uRes).r); a*=smoothstep(0.,vK.x>.5?.25:.02,dz-vD2+.01); o=vec4(vC*a,1.); }`;

// Projekcja w przestrzeni osiedla, bez szwu na obwodzie pnia.
export const KORA_V = zam(zam(S.DROBNE_V,'void main()', 'out float vR; void main()'),'float R=rr/2000.;','float R=rr/2000.; vR=R;');
export const KORA_F = zam(zam(S.DROBNE_F,'void main()',`
uniform sampler2D uKora;
uniform float uSlup;
in float vR;
void main()`),'vec3 c=vC;',`vec3 c=vC;
  vec3 N=normalize(vN+vec3(0.,.0001,0.));
  float d=distance(vP,uCam);
  float mask=mix(smoothstep(.011,.043,vR),1.-smoothstep(.15,.55,max(c.r,c.b)),uSlup)
             *(1.-smoothstep(.24,.56,N.y))*(1.-smoothstep(14.,29.,d));
  vec3 p=vP*mix(1.85,1.32,uSlup);
  vec3 dx=dFdx(p),dy=dFdy(p);
  vec3 t=vec3(.5);
  if(mask>.001){
    vec3 w=pow(abs(N),vec3(4.)); w/=dot(w,vec3(1.));
    t=w.x*textureGrad(uKora,p.zy,dx.zy,dy.zy).rgb+
           w.y*textureGrad(uKora,p.xz,dx.xz,dy.xz).rgb+
           w.z*textureGrad(uKora,p.xy,dx.xy,dy.xy).rgb;
  }
  vec2 dh=vec2(dFdx(t.g),dFdy(t.g));
  if(mask>.001){
    vec3 L=vec3(.02,.05,.01);
    for(int i=0;i<NL;i++){
      vec3 l=uLampP[i]-vP;
      float q=1./(dot(l,l)+.2);
      L+=l*uLampC[i].r*q*sqrt(q);
    }
    L=normalize(L);

    vec3 a=cross(dy,N),b=cross(N,dx);
    float det=dot(dx,a);
    vec3 grad=(a*dh.x+b*dh.y)*sign(det)/max(abs(det),1.e-9);
    float relief=clamp(-dot(L,grad)*mix(.009,.004,uSlup),-.36,.46);
    vec3 detal=max(vec3(.09),1.+(t-.5)*mix(2.35,2.,uSlup)+relief);
    c*=mix(vec3(1.),detal,mask);
  }`);

// ---------------------------------------------------------------- auta na parkingu
export const AUTO_V = /* glsl */`
in vec3 p0; in vec4 n0; in vec2 aU; in vec4 aC; in vec2 aG; out vec3 vP; out vec3 vL; out vec3 vN; out vec3 vNl; out vec2 vU; out float vA; out vec3 vC; out vec2 vG; flat out float vR; flat out float vGr; uniform vec3 uLo,uHi; uniform float uOd,uObr; uniform vec4 uKol;
void main(){ vec3 p=mix(uLo,uHi,p0),nn=n0.xyz; vL=p; vNl=nn; vA=n0.w; vU=vec2(aU.x,1.-aU.y); vC=pow(aC.rgb,vec3(2.2)); vG=aG; vR=floor(aC.w*255.+.5); vGr=floor(aG.x*10.+.5);
  float bi=floor(uOd+.5); if(vR>4.5&&vR<5.5&&((vGr==1.&&mod(bi,2.)<.5)||(vGr==3.&&bi<1.5))) p=vec3(0.,.4,0.);
  if(uObr!=0.&&vR>3.5&&vR<4.5&&abs(p.x)>.44){ vec2 c=vec2(uKol.z,p.z<0.?uKol.x:uKol.y),q=p.yz-c; if(length(q)<uKol.w*1.012){ float s=sin(uObr),k=cos(uObr); mat2 M=mat2(k,-s,s,k); p.yz=c+M*q; nn.yz=M*nn.yz; } }
  vec4 w=modelMatrix*vec4(p,1.); vP=w.xyz; vN=mat3(modelMatrix)*nn; gl_Position=projectionMatrix*viewMatrix*w; }`;
export const AUTO_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vL; in vec3 vN; in vec3 vNl; in vec2 vU; in float vA; in vec3 vC; in vec2 vG; flat in float vR; flat in float vGr; out vec4 o;
uniform sampler2D uK,uM,uN; uniform vec3 uLak,uLo,uHi; uniform float uZ; uniform mat4 uAutoI; uniform vec2 uJedzie;
` + WYB + /* glsl */`
#ifdef PROSTY
// na pierwsze sekundy, zanim przeglądarka skompiluje pełną wersję
void main(){ vec3 v=normalize(uCam-vP),n=normalize(vN),al=vC; if(dot(n,v)<0.) n=-n; if(vR<3.5){ vec3 k=texture(uK,vU).rgb,m=texture(uM,vU).rgb; al=mix(mix(pow(k,vec3(2.2)),uLak*k.g*1.275,m.r),vec3(.03),step(.5,m.g)); } else if(vR>4.5&&vR<5.5) al=vec3(.76,.78,.82); o=vec4(swiatlo(vP,n,v,al,.5,.04,0.,vA*vA),1.); }
#else
void main(){ vec3 v=normalize(uCam-vP),nl=normalize(vNl),n=normalize(vN);
#ifdef SZKLO
  if(vR>3.5||texture(uM,vU).g<.5||dot(n,v)<-.05) discard;
#else
  if(uJedzie.x>.5&&vR<3.5){ if(texture(uM,vU).g>.5) discard; if(dot(n,v)<-.12&&vL.y>.30){ o=vec4(vec3(.006,.0052,.0048),1.); return; } }
#endif
  if(dot(n,v)<-.12){ n=-n; nl=-nl; } float ao=vA*vA; vec3 lp=vL; float sz=lp.y;
  if(vR>4.5&&vR<5.5){                                            // śnieg
    float d=length(uCam-vP),h=fb3(vP*26.)*.006+fb3(vP*7.)*.018; vec3 q=wyboj(n,h*(1.-smoothstep(6.,24.,d)),.8); vec3 al=vec3(.80,.82,.86)*(.93+.10*fb3(vP*13.)); vec3 c=swiatlo(vP,q,v,al,.75,.02,.55,mix(1.,ao,.65));
    vec3 g=floor(vP*420.); float is=step(.992,h21(g.xy+g.z*17.)); if(d<7.){ vec3 rn=normalize(h33(g)-.5); for(int i=0;i<4;i++){ vec3 l=uLampP[i]-vP; float r2=dot(l,l); vec3 hh=normalize(l/sqrt(r2)+v); c+=uLampC[i].rgb/r2*is*smoothstep(.93,1.,dot(rn,hh))*5.*(1.-smoothstep(4.,7.,d)); } }
    o=vec4(c,1.); return; }
  vec3 al=vC; float gl=vG.x,me=vG.y,la=0.,sk=0.;
  if(vR<3.5){ vec3 k=texture(uK,vU).rgb,m=texture(uM,vU).rgb,t=texture(uN,vU).rgb; al=pow(k,vec3(2.2)); la=m.r; sk=m.g; gl=m.b; me=t.b; vec2 s=(t.rg*2.-1.)*2.; if(dot(s,s)<.0006) s=vec2(0.);
    vec3 T=vR<.5?vec3(0.,0.,1.):vR<1.5?vec3(0.,0.,1.):vR<2.5?vec3(-1.,0.,0.):vec3(1.,0.,0.), B=vR<.5||vR>1.5?vec3(0.,1.,0.):vec3(-sign(lp.x),0.,0.); vec3 dn=T*s.x+B*s.y; n=normalize(n+mat3(transpose(mat3(uAutoI)))*dn); al=mix(al,uLak*k.g*1.275,la); }
  // brud: sól i błoto od dołu, mocniej za kołami, plus cienki szron na poziomych blachach
  float nz=fb3(vec3(lp.z*3.+uZ,sz*7.,lp.x*3.)),nd=fb3(vec3(lp.z*17.,sz*17.,lp.x*17.+uZ)); float br=smoothstep(.80,.18,sz+(nz-.5)*.16)*(.58+.30*nd); float sm=fb3(vec3(lp.z*9.+uZ,sz*1.2,lp.x*9.)); br=max(br,smoothstep(.95,.45,sz)*smoothstep(.45,.85,sm)*.22); if(vR>3.5&&vR<4.5) br*=.55; if(sk>.5) br*=.35; if(vR>6.5) br*=.45;
  vec3 bl=mix(vec3(.17,.145,.12),vec3(.25,.23,.205),smoothstep(.30,.75,nd)); al=mix(al,bl,br*.72); gl*=1.-.80*br; me*=1.-br;
  float sr=smoothstep(.22,.80,nl.y)*smoothstep(.34,.60,nd*.6+nz*.4)*(sk>.5?.5:1.); if(vR>3.5&&vR<4.5) sr*=smoothstep(.05,.5,ao)*.8;
  float ro=mix(.72,.16,gl); vec3 c;
  if(sk>.5){                                                     // szyba: szron od ramki, za nią ciemne wnętrze z fotelami i drugą szybą
    vec3 e=texture(uM,vU).rgb; float ob=textureLod(uM,vU,5.).g; float pio=fb3(vec3(lp.z*52.,sz*44.,lp.x*52.+uZ)); float sz1=smoothstep(1.02,.50,ob+(nz-.5)*.34)*(.55+.55*pio)+.10*smoothstep(.3,.8,pio); sz1=clamp(sz1+sr*.4,.05,.88)*(1.-.72*uJedzie.x);
    vec3 rd=mat3(uAutoI)*(-v),pp=lp; vec3 ins=vec3(.0045,.0040,.0036); float tr=1.; float wx=.56,t=1e3; if(abs(rd.x)>1e-3){ t=(sign(rd.x)*wx-pp.x)/rd.x; } vec3 q=pp+rd*max(t,0.); 
    for(int i=0;i<2;i++){ float zf=mix(uLo.z,uHi.z,i==0?.50:.70); if(abs(rd.z)>1e-3){ float ts=(zf-pp.z)/rd.z; vec3 s=pp+rd*ts; if(ts>0.&&ts<max(t,.0)&&t<900.){ vec2 b=vec2(abs(abs(s.x)-.32)-.19,s.y-(i==0?1.02:.94)); float g=max(b.x,b.y); vec2 zg=vec2(abs(abs(s.x)-.32)-.09,abs(s.y-1.09)-.055); if(i==0) g=min(g,max(zg.x,zg.y)); if(g<0.){ tr=0.; ins=vec3(.010,.0085,.0075)*(.6+.4*step(0.,sin(s.x*90.))); } } } }
    float ok=smoothstep(.90,.95,q.y)*smoothstep(1.27,1.22,q.y)*step(.30,(q.z-uLo.z)/(uHi.z-uLo.z))*step((q.z-uLo.z)/(uHi.z-uLo.z),.80); if(t<900.&&t>0.) ins+=tr*ok*env(vP,-v)*.35;
    float F=.04+.96*pow(1.-max(dot(n,v),0.),5.); vec3 rf=reflect(-v,n); c=ins*(1.-F)+env(vP,rf)*(F+.035)*(.55+.45*ao)+swiatlo(vP,n,v,vec3(0.),.10,.04,0.,ao);
#ifdef SZKLO
    c-=ins*(1.-F); c+=env(vP,rf)*.035; { float par=.10*smoothstep(.25,.75,fb3(vec3(lp.z*3.,sz*4.,lp.x*3.+uZ))); float mg=min(.9,sz1*.70+par),a=mg+(1.-mg)*(.34+F*.66); c=c*(1.-mg)+swiatlo(vP,n,v,vec3(.62,.66,.72),.6,.03,.5,ao)*mg; o=vec4(c,a); return; }
#endif
    c=mix(c,swiatlo(vP,n,v,vec3(.62,.66,.72),.6,.03,.5,ao),sz1); }
  else { al=mix(al,vec3(.74,.76,.80),sr*.75); ro=mix(ro,.8,sr); gl*=1.-sr; vec3 f0=mix(vec3(.04),al,me); vec3 dl=al*(1.-me); c=swiatlo(vP,n,v,dl,ro,.04,0.,ao); float F=pow(1.-max(dot(n,v),0.),5.); vec3 rf=reflect(-v,n); vec3 E=env(vP,rf); float pol=smoothstep(.25,.95,gl);
    c+=E*(f0+(1.-f0)*F)*pol*mix(ao,1.,.2)*(1.+me*.4); if(me>.05){ vec3 am=mix(uGrunt*.5,vec3(.05,.045,.045),rf.y*.5+.5); c+=am*f0*me*ao*.9+swiatlo(vP,n,v,vec3(0.),max(ro,.22),.6,0.,ao)*me*.6; }
    if(vR>6.5){ float rb=.5+.5*sin(lp.x*260.); c+=E*.10*rb+vec3(.03,.028,.024)*ao; } }
  // jadące auto: żarzące się klosze z przodu, czerwone z tyłu (przy hamowaniu mocniej)
  if(uJedzie.x>.5){ if(vR>6.5&&lp.z<-1.9){ float w=max(-(mat3(uAutoI)*v).z,0.); c+=vec3(1.,.74,.40)*(1.5+26.*w*w); } if(vR>2.5&&vR<3.5){ vec3 k=pow(texture(uK,vU).rgb,vec3(2.2)); float rd=smoothstep(.55,.85,(k.r-k.g)/(k.r+.02))*(1.-texture(uM,vU).r); c+=vec3(1.,.045,.015)*rd*(1.1+4.5*uJedzie.y); } }
  o=vec4(c,1.); }
#endif
`;

// ---------------------------------------------------------------- drewniane bramki: vB = [m od początku belki, m nad ziemią, rodzaj: -1 śruba, 0 surowe, 1 malowane, 2 śnieg, 3 czoło belki, krawędź]
export const BRAM_V = DRUGA ? /* glsl */`
in vec3 aN; in vec3 aT; in vec3 aC; in vec2 aU; in vec4 aB; out vec3 vP; out vec3 vN; out vec3 vT; out vec3 vC; out vec2 vU; out vec4 vB; out float vA;
void main(){ vP=position; vN=aN; vT=aT; vC=aC; vU=aU; vB=aB; vA=1.; gl_Position=projectionMatrix*viewMatrix*vec4(position,1.); }` : '';
export const BRAM_F = DRUGA ? /* glsl */`
in vec3 vP; in vec3 vN; in vec3 vT; in vec3 vC; in vec2 vU; in vec4 vB; in float vA; out vec4 o; uniform sampler2D uDr; uniform vec4 uSr[16];
void main(){ vec3 c=vC; vec3 N=normalize(vN),v=normalize(uCam-vP); if(dot(N,v)<0.) N=-N; vec3 L=vec3(.02,.05,.01); for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-vP; float q=1./(dot(l,l)+.2); L+=l*uLampC[i].r*q*sqrt(q); } L=normalize(L); float d=distance(vP,uCam);
  if(vB.z>1.5&&vB.z<2.5){ float a=vn(vP.xz*31.+vP.y*17.),b=vn(vP.zx*140.+vP.y*90.); c*=.80+.26*a+.20*(b-.5)*smoothstep(9.,2.,d); }
  else { vec3 E=c/vec3(.155,.096,.052),al; float rel=1.,po=0.;
    if(vB.z<-.5){ al=mix(vec3(.10,.055,.032),vec3(.24,.095,.035),vn(vP.xy*260.+vP.z*300.)); float h=max(dot(N,normalize(L+v)),0.); E*=1.+1.6*pow(h,40.); }
    else if(vB.z>2.5){ float r=length((vU-.5)*vec2(1.,1.1)+.012); al=mix(vec3(.075,.056,.040),vec3(.21,.165,.12),.5+.5*sin(r*900.+vn(vU*90.)*3.))*(.75+.5*vn(vU*420.)); al*=1.-.7*smoothstep(.10,.02,abs(fract(atan(vU.y-.5,vU.x-.5)*.8+.3)-.5))*smoothstep(.05,.0,r); }
    else {
      vec3 t=texture(uDr,vU).rgb; vec2 e=vec2(1./2048.,1./1024.); vec3 a1=texture(uDr,vU+vec2(e.x*1.5,0.)).rgb,a2=texture(uDr,vU+vec2(0.,e.y)).rgb;
      float pr=.44+.30*smoothstep(.70,.05,vB.y)+.10*vB.w-.10*smoothstep(1.2,2.1,vB.y); float mk=vB.z>.5?1.:0.; po=mk*smoothstep(pr,pr+.045,t.b); float p1=mk*smoothstep(pr,pr+.045,a1.b),p2=mk*smoothstep(pr,pr+.045,a2.b);
      float h0=mix(t.g,.62+.12*t.g,po),hx=mix(a1.g,.62+.12*a1.g,p1)-h0,hy=mix(a2.g,.62+.12*a2.g,p2)-h0; vec3 B=normalize(cross(N,vT)),n=normalize(N-(vT*hx*1.1+B*hy*1.5)*smoothstep(16.,3.,d)); rel=clamp((max(dot(n,L),0.)+.30)/(max(dot(N,L),0.)+.30),.45,1.75);
      float s1=vn(vec2(vB.x*5.+vU.y*3.,vU.y*22.)),r=clamp(t.r+(s1-.5)*.22,0.,1.); al=mix(vec3(.040,.030,.022),mix(vec3(.30,.225,.155),vec3(.31,.285,.25),s1),r*r*1.15+.02);
      vec3 fa=vec3(.60,.585,.53)*(.70+.42*vn(vec2(vB.x*9.,vU.y*60.)))*(.62+.55*t.r); fa=mix(fa,vec3(.30,.25,.17),.45*smoothstep(.62,.35,s1)); al=mix(al*(1.-.35*mk*smoothstep(pr-.05,pr,t.b)),fa,po);
      float bl=smoothstep(.55,.0,vB.y+.18*(s1-.5)); al*=mix(vec3(1.),vec3(.50,.50,.42),bl);
      for(int i=0;i<16;i++){ vec3 q=vP-uSr[i].xyz; if(dot(q,q)>.12) continue; float x=length(q.xz)+.004*vn(vec2(q.y*60.,float(i))); float z=smoothstep(.024,.010,length(q))+smoothstep(.014,.002,x)*smoothstep(-.30*uSr[i].w,-.01,q.y)*step(q.y,.004)*.8; al=mix(al,vec3(.20,.075,.028)*(.6+.6*t.r),clamp(z,0.,.85)); }
      float sn=smoothstep(.42,.70,N.y+.45*(vn(vec2(vB.x*13.,vU.y*48.))-.5)+.25*(t.g-.5)); al=mix(al,vec3(.74,.76,.80),sn); rel=mix(rel,1.,sn*.7);
    }
    c=E*al*rel; if(po>.0){ float h=max(dot(N,normalize(L+v)),0.); c+=E*.10*po*pow(h,24.); } }
  o=vec4(c,vA); }` : '';

// nartosanki: lakier, guma, skaj i metal z jednego atlasu; aN.w = znaczniki (1 metal, 2 część skrętna)
export const NAR_V = /* glsl */`in vec4 aN; out vec3 vP; out vec3 vN; out vec2 vU; out vec3 vL; out float vM; uniform float uKier; uniform vec3 uOP,uOD;
vec3 ob(vec3 p){ float c=cos(uKier),s=sin(uKier); return p*c+cross(uOD,p)*s+uOD*dot(uOD,p)*(1.-c); }
void main(){ vec3 p=position.xyz,n=normalize(aN.xyz); vL=p; vM=mod(aN.w+.1,2.)>.9?1.:0.; if(aN.w>1.5){ p=ob(p-uOP)+uOP; n=ob(n); } vec4 w=modelMatrix*vec4(p,1.); vP=w.xyz; vN=mat3(modelMatrix)*n; vU=vec2(uv.x,1.-uv.y); gl_Position=projectionMatrix*viewMatrix*w; }`;
export const NAR_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in vec3 vL; in float vM; out vec4 o; uniform sampler2D uT,uD;
` + WYB + /* glsl */`
void main(){ vec3 v=normalize(uCam-vP),n=normalize(vN),t=texture(uT,vU).rgb,c=mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)),k=texture(uD,vU).rgb; if(dot(n,v)<-.05) n=-n; vec3 g=n,dx=dFdx(vP),dy=dFdy(vP); vec2 ux=dFdx(vU),uy=dFdy(vU); float D=ux.x*uy.y-uy.x*ux.y; vec2 m=k.rg*2.-1.; if(abs(D)>1e-14){ vec3 T=normalize((dx*uy.y-dy*ux.y)*sign(D)),B=normalize((dy*ux.x-dx*uy.x)*sign(D)); n=normalize(n+T*m.x+B*m.y); }
  // śnieg: gęsto na nartach i pedałach, wyżej tylko drobiny
  float nis=smoothstep(.17,.07,vL.y),s=smoothstep(.60,.74,fb3(vL*vec3(34.,24.,20.))*.62+fb3(vL*260.)*.44+nis*.10-.075)*smoothstep(.35,.8,g.y)*.9; c=mix(c,vec3(.74),s); float me=vM*(1.-s);
  o=vec4(swiatlo(vP,n,v,c*mix(1.12,.30,me),mix(clamp(k.b*.95,.2,1.),.9,s),mix(.045,.55,me),.20,1.),0.); }`;

// jabłuszko: czerwony, przetarty plastik; uchwyt daje się odgiąć do góry (ten sam wzór liczy belka() w jabluszko.js)
export const JAB_V = /* glsl */`out vec3 vP; out vec3 vN; out vec2 vU; out vec3 vL; uniform float uGnij;
void main(){ vec3 p=position,n=normal; vL=p; float a=uGnij*smoothstep(.0,.12,-p.z-.155),c=cos(a),s=sin(a); vec2 q=vec2(p.y,p.z+.155); if(p.z<-.155){ p.y=q.x*c-q.y*s; p.z=q.x*s+q.y*c-.155; n=vec3(n.x,n.y*c-n.z*s,n.y*s+n.z*c); } vec4 w=modelMatrix*vec4(p,1.); vP=w.xyz; vN=mat3(modelMatrix)*n; vU=vec2(uv.x,1.-uv.y); gl_Position=projectionMatrix*viewMatrix*w; }`;
export const JAB_F = SWIATLO + /* glsl */`
in vec3 vP; in vec3 vN; in vec2 vU; in vec3 vL; out vec4 o; uniform sampler2D uT,uD;
` + WYB + /* glsl */`
void main(){ vec3 v=normalize(uCam-vP),n=normalize(vN),t=texture(uT,vU).rgb,c=mix(t/12.92,pow((t+.055)/1.055,vec3(2.4)),step(.04045,t)),k=texture(uD,vU).rgb; if(dot(n,v)<-.05) n=-n; vec3 g=n,dx=dFdx(vP),dy=dFdy(vP); vec2 ux=dFdx(vU),uy=dFdy(vU); float D=ux.x*uy.y-uy.x*ux.y; vec2 m=k.rg*2.-1.; if(abs(D)>1e-14){ vec3 T=normalize((dx*uy.y-dy*ux.y)*sign(D)),B=normalize((dy*ux.x-dx*uy.x)*sign(D)); n=normalize(n+T*m.x+B*m.y); }
  // śnieg nawiany do misy i na rant
  float gora=step(vU.x,.5),mis=smoothstep(-.004,-.030,vL.y); float s=smoothstep(.60,.76,fb3(vL*vec3(30.,20.,30.))*.62+fb3(vL*260.)*.44+mis*.07-.05)*smoothstep(.25,.7,g.y)*gora*.85; c=mix(c,vec3(.74),s);
  float ao=mix(1.,.78,mis*gora); o=vec4(swiatlo(vP,n,v,c*1.12,mix(clamp(k.b*.92,.2,1.),.9,s),.045,.22,ao),0.); }`;
