// Choinki w oknach: rysuje je shader szyb, więc stoją za szkłem, a lampki palą się także wtedy, gdy w mieszkaniu zgaśnie światło.
const los = (n) => { const x = Math.sin(n * 91.7 + 47.3) * 24634.6345; return x - Math.floor(x); };
/** Dla każdego rogu szyby [metry od środka okna, metry od parapetu, ziarno choinki albo 0]. P: rogi po 12 liczb, C: barwy po 3 na róg. */
export function choinki(P, C, ziarno = 0) {
  const n = P.length / 12, A = new Float32Array(n * 12); let ost = null;
  for (let i = 0; i < n; i++) {
    const p = (k, o) => P[i * 12 + k * 3 + o], sz = Math.hypot(p(1, 0) - p(0, 0), p(1, 2) - p(0, 2)), w = p(2, 1) - p(0, 1), m = Math.max(C[i * 12], C[i * 12 + 1], C[i * 12 + 2]); if (sz < 1.2 || sz > 1.7 || w < 1.3 || w > 1.5 || m > 5) continue;   // powyżej 5 świecą klatki schodowe
    const x = (p(0, 0) + p(1, 0)) / 2, z = (p(0, 2) + p(1, 2)) / 2, l = los(i + 1 + ziarno * 613); if (l > (m > .03 ? .60 : .20) || (ost && Math.hypot(x - ost[0], p(0, 1) - ost[1], z - ost[2]) < 3.4)) continue; ost = [x, p(0, 1), z];   // obok siebie nie stoją dwie
    const s = 1 + Math.floor(los(i * 3.1 + ziarno + .5) * 1022) / 1024; for (let k = 0; k < 4; k++) A.set([(k === 1 || k === 2 ? .5 : -.5) * sz, k > 1 ? w : 0, s], (i * 4 + k) * 3);
  }
  return A;
}
export const CH_G = /* glsl */`in vec3 vCh;
const vec3 LAM[5]=vec3[5](vec3(1.,.07,.03),vec3(1.,.50,.07),vec3(.08,.85,.16),vec3(.10,.26,1.),vec3(1.,.16,.42)),ZOL=vec3(1.,.55,.13);
#define LO(k) fract(sin(z*.7391+k*12.9898)*43758.5453)
// p: metry od środka parapetu, s: ziarno, pok: światło w pokoju; z ziarna wychodzi wszystko: wzrost, kształt, zieleń, lampki, bombki, łańcuch i czubek
vec3 choinka(vec3 c,vec2 p,float s,vec3 pok){
  float z=floor(s*1024.+.5),d_=step(.40,LO(1.)),H=mix(mix(.70,1.16,LO(2.)),mix(1.60,2.05,LO(2.)),d_),y0=-d_*(H-mix(1.02,1.27,LO(3.))),W=H*mix(.26,.42,LO(4.)),pie=mix(4.,mix(7.,12.,d_),LO(5.)),px=max(length(fwidth(p))*.7,.0015),t=(p.y-y0)/H; if(t<0.||t>1.14) return c;
  p.x-=(LO(6.)-.5)*mix(.46,.20,d_)+(p.y-y0)*(LO(7.)-.5)*.07; float ks=mix(.80,1.20,LO(8.)),q=fract(t*pie+.1),w=W*pow(max(1.-t,0.),ks)*(.80+mix(.12,.42,LO(17.))*(1.-q))+(vn(p*vec2(52.,70.)+z)-.5)*mix(.035,.085,LO(18.))*(1.3-t),a=t<1.?smoothstep(px,-px,abs(p.x)-w):0.;
  vec3 zi=mix(vec3(.018,.074,.044),vec3(.050,.088,.022),LO(9.)); float ig=vn(p*vec2(95.,60.)+z)*.6+vn(p*210.)*.4; vec3 g=zi*(.25+1.3*ig)*(.55+.6*(1.-q))*(pok*.75+vec3(.05,.042,.034)),sw=vec3(0.),bl=vec3(0.);
  if(LO(15.)>.62){ float l=abs(fract((p.y-y0)*mix(2.6,4.2,LO(19.))/max(H*.6,.6)+p.x*.55*sign(LO(20.)-.5)+.03*sin(p.x*30.))-.5); g=mix(g,mix(vec3(.75,.55,.20),vec3(.62,.66,.72),step(.5,LO(21.)))*(pok*.42+.035)*(.4+1.1*vn(p*260.)),smoothstep(.055+px*2.,.02,l)*a*.85); }
  float bo=LO(14.); vec3 kj=bo<.72?vec3(.85,.05,.04):vec3(.90,.60,.16);
  if(bo>.22) for(int i=0;i<8;i++){ float f=float(i),tb=1.-sqrt((f+.8)/8.6),r=mix(.019,.031,LO(22.)); vec2 b=vec2(W*pow(1.-tb,ks)*.80*sin(f*2.399+z),y0+H*tb+.01); vec3 kb=bo<.55?LAM[(i*2+int(z))%5]:kj; g=mix(g,kb*(pok*.40+.045)*(.35+.9*smoothstep(.03,0.,length(p-b-vec2(-.008,.010))))+smoothstep(.009,.002,length(p-b-vec2(-.009,.011)))*(pok*.6+.10),smoothstep(r+px,r-px,length(p-b))*a); }
  // lampki: kolorowe, same żółte albo dwa kolory; połowa świeci stale, reszta faluje, gaśnie cała albo miga pojedynczo
  float ko=LO(10.),mi=LO(11.),sp=step(.5,LO(12.)),R0=mix(.0125,.0185,LO(23.)),R=max(R0,px*1.05),mn=pow(R0/R,.9),fz=LO(24.)*6.283,n=floor(mix(11.,22.,LO(13.)));
  for(int i=0;i<22;i++){ float f=float(i); if(f>=n) break; float tb=1.-sqrt((f+.6)/(n+.6)); vec2 b=vec2(W*pow(1.-tb,ks)*.90*sin(f*mix(2.399,.95,sp)+z*1.7),y0+H*tb); float d=length(p-b);
    float mg=mi<.50?1.:mi<.70?.22+.78*smoothstep(-.35,.35,sin(uTime*1.2+mod(f,3.)*2.094+fz)):mi<.86?.06+.94*smoothstep(-.25,.25,sin(uTime*mix(1.5,3.1,LO(25.))+fz)):.12+.88*smoothstep(-.6,.1,sin(uTime*(1.1+1.5*fract(f*.618))+f*4.7));
    vec3 kb=(ko<.36?LAM[i%5]:ko<.82?ZOL:ko<.94?(i%2==0?LAM[0]:ZOL):(i%2==0?LAM[3]:LAM[2]))*mg; bl+=kb*smoothstep(R*1.5,R*.35,d)*22.*mn; sw+=kb*(.0026/(d*d+.0016)); }
  c=mix(c,g+zi*sw*(.5+1.6*ig)*2.2,a); c+=sw*.045*(1.-a)*smoothstep(1.12,.9,t)+bl*max(a,.25);
  // czubek: gwiazda, szpic albo nic
  float cz=LO(16.); vec2 v=p-vec2(0.,y0+H+.015); if(cz<.45){ float gw=smoothstep(px,-px,length(v)-mix(.045,.066,LO(26.))*(.66+.34*cos(atan(v.x,v.y)*5.))); c=mix(c,vec3(1.,.55,.14)*(pok*.5+(LO(27.)<.5?.75:.10)),gw); }
  else if(cz<.75){ float sz=smoothstep(px,-px,abs(v.x)-max(.016*(1.-(v.y+.05)/.17),0.))*step(-.05,v.y)*step(v.y,.12); sz=max(sz,smoothstep(px,-px,length(v+vec2(0.,.005))-.024)); c=mix(c,mix(kj,vec3(.8),.35)*(pok*.55+.05),sz); }
  return c; }
`;
