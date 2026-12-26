// Światła i cień jadącego auta, dokładane do gotowych shaderów: śnieg i breja na ziemi, bloki, drzewa, płatki w snopie, mgła.
import * as THREE from 'three';
export const REF_U = { uRefP: { value: [new THREE.Vector3(0, -99, 0), new THREE.Vector3(0, -99, 0)] }, uRefA: { value: new THREE.Vector3(0, 0, -1) }, uRefB: { value: new THREE.Vector3(1, 0, 0) }, uRefG: { value: 0 }, uAutoJ: { value: 0 }, uAutoM: { value: new THREE.Matrix4() } };
// żarówki sprzed ery halogenów: ciepłe, z ostrą górną granicą światła mijania i prawym skrzydłem w stronę pobocza
const REF = /* glsl */`
uniform vec3 uRefP[2],uRefA,uRefB; uniform float uRefG,uAutoJ; uniform mat4 uAutoM; const vec3 REFK=vec3(1.,.74,.40);
float snop(vec3 d){ float f=dot(d,uRefA); if(f<.15) return 0.; float a=dot(d,uRefB)/f,e=dot(d,cross(uRefB,uRefA))/f,g=e+.012-max(0.,a-.03)*.13; float h=(e+.050)/.045; return smoothstep(.016,-.022,g)*(.062*exp(-a*a*4.2+min(e,0.)*3.2)*(.86+.14*sin(a*31.))+exp(-a*a*26.-h*h))+.0045*exp(-a*a*3.-e*e*5.); }
float kloc(vec3 o,vec3 d,vec3 a,vec3 b){ vec3 i=1./(d+vec3(1e-5)),t0=(a-o)*i,t1=(b-o)*i,m=min(t0,t1),M=max(t0,t1); float n=max(max(max(m.x,m.y),m.z),0.),f=min(min(M.x,M.y),M.z); return smoothstep(0.,.22+.10*n,f-n); }
float bryla(vec3 o,vec3 d){ return max(kloc(o,d,vec3(-.79,.20,-2.10),vec3(.79,.90,2.10)),kloc(o,d,vec3(-.64,.85,-.70),vec3(.64,1.36,1.45))); }
`;
const wst = (t, a, f) => t.includes(a) ? t.replace(a, () => f(a)) : (console.warn('reflektory: brak miejsca', a.slice(0, 50)), t);
const KON = '  o=vec4(c,1.); }', ZIEMIA = /* glsl */`
  if(uAutoJ>.5){ vec3 qa=(uAutoM*vec4(vP,1.)).xyz; float ra=dot(qa.xz,qa.xz); if(ra<300.){ float so=0.,w0=.05; for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-vP; float r2=dot(l,l),w=uLampC[i].r/r2*max(l.y,0.)/sqrt(r2); w0+=w; if(w>.004) so+=w*bryla(qa+vec3(0.,.02,0.),mat3(uAutoM)*(l/sqrt(r2))); } c*=1.-.80*so/w0*(1.-smoothstep(200.,300.,ra)); vec2 ka=smoothstep(vec2(1.12,2.55),vec2(.55,1.75),abs(qa.xz)); c*=1.-.80*ka.x*ka.y; } }
  if(uRefG>0.){ vec3 rc=vec3(0.); for(int j=0;j<2;j++){ vec3 l=uRefP[j]-vP; float r2=dot(l,l); if(r2>4900.) continue; float r=sqrt(r2); l/=r; float s=snop(-l); if(s<.0002) continue; float nl=max(dot(nR,l)+.022,0.)/1.022,sh=1.; if(dot(uGa.xyz-uRefP[j],uRefA)>0.&&uGra>.5) sh=1.-.93*zasl(vP+n*.012,l);
      vec3 h=normalize(l+v); float nh=max(dot(nR,h),0.),ro=mix(.6,.16,mR),a2=ro*ro*ro*ro,q=nh*nh*(a2-1.)+1.; rc+=(aR*nl+nl*a2/(q*q)*.25*(.03+.97*pow(1.-max(dot(v,h),0.),5.))/max(.08,max(dot(nR,v),.05))*(.05+.6*mR))*s/(r2+.3)*sh; } c+=rc*REFK*uRefG; }
`;
export function naziemny(t) {
  t = wst(t, 'void main(){', (a) => REF + a); t = wst(t, 'vec3 nd=n;', (a) => a + ' vec3 nR=n,aR=vec3(.70,.71,.74); float mR=0.;');
  t = wst(t, 'c=mix(c,cb,on); blo=on;', (a) => a + ' nR=normalize(mix(n,nb,on)); aR=mix(aR,al,on); mR=mok*on;'); t = wst(t, '  // iskry:', (a) => ' if(blo<.5) nR=normalize(mix(nR,nd,1.-blo));\n' + a);
  t = wst(t, 'vec3 hue=.94+.14', (a) => 'if(uRefG>0.) for(int i=0;i<2;i++){ vec3 l=uRefP[i]-vP; float d2=dot(l,l); l/=sqrt(d2); vec3 h=normalize(l+v); sc+=REFK*uRefG*snop(-l)/d2*exp((max(dot(h,m),0.)-1.)*520.)*.8; } ' + a);
  return wst(t, KON, (a) => ZIEMIA + a);
}
const OBIEKT = `if(uRefG>0.) for(int i=0;i<2;i++){ vec3 l=uRefP[i]-p; float r2=dot(l,l)+.2; l/=sqrt(r2); float s0=snop(-l); if(s0<=0.) continue; vec3 E=REFK*uRefG*s0/r2; float nl=dot(n,l); df+=E*mix(max(nl,0.),max((nl+.35)/1.35,0.),sh); vec3 h=normalize(l+v); float nh=max(dot(n,h),0.),q=nh*nh*(a2-1.)+1.; sp+=E*max(nl,0.)*a2/(q*q)*.25*(f0+(1.-f0)*pow(1.-max(dot(v,h),0.),5.))/max(.1,mix(max(nl,.05),1.,.5)*mix(max(dot(n,v),.05),1.,.5)); }\n`;
const sciana = (al, n) => `if(uRefG>0.){ vec3 nw_=${n}; vec3 rc=vec3(0.); for(int j=0;j<2;j++){ vec3 l=uRefP[j]-vP; float r2=dot(l,l); if(r2>6400.) continue; l/=sqrt(r2); rc+=snop(-l)/r2*max(abs(dot(nw_,l)),.0); } c+=rc*REFK*uRefG*${al}; } `;
/** Dokłada reflektory do shadera pikseli, jeśli rozpozna jego rodzaj. */
export function zRefl(f, S) {
  if (f === S.TEREN_F) return naziemny(f);
  if (f.includes('vec3 swiatlo(')) return wst(wst(f, 'vec3 swiatlo(', (a) => REF + a), '  vec3 am=mix(uGrunt', (a) => '  ' + OBIEKT + a);
  if (f === S.ATLAS_F) return wst(wst(f, 'void main(){', (a) => REF + a), 'o=vec4(c,1.); }', (a) => sciana('(.10+.30*c/(max(c.r,max(c.g,c.b))+.02))', 'normalize(cross(dFdx(vP),dFdy(vP)))') + a);
  if (f === S.DROBNE_F || f === S.KORA_F || (DRUGA && f === S.BRAM_F)) { const k = f.lastIndexOf('o=vec4(c,vA)'); if (k < 0) return f; f = f.slice(0, k) + sciana('.20', 'normalize(vN+vec3(0.,1e-4,0.))') + f.slice(k); return wst(f, 'void main(){', (a) => REF + a); }
  return f;
}
/** Płatki śniegu w snopie świecą, bo rozpraszają światło głównie do przodu. */
export const zReflV = (v, S) => v !== S.SNIEG_V ? v : wst(wst(v, 'void main(){', (a) => REF + a), '  float sl=length(st);', (a) => '  if(uRefG>0.) for(int i=0;i<2;i++){ vec3 l=uRefP[i]-p; float r2=dot(l,l)+.25; l/=sqrt(r2); float cs=max(dot(vd,l),0.); E+=REFK*uRefG*(snop(-l)+.002)/r2*(.75+3.2*pow(cs,5.)+16.*pow(cs,60.)+gl*hue*9.); }\n' + a);
export const zReflM = (f) => wst(wst(f, 'void main(){', (a) => REF + a), 'o=vec4(c,1.); }', (a) => /* glsl */`
  if(uRefG>0.){ vec3 S0=(uRefP[0]+uRefP[1])*.5+uRefA*8.-uCam; float b=dot(S0,d),t0=max(b-13.,.0),t1=min(b+13.,T); if(t1>t0&&dot(S0,S0)-b*b<260.){ float kr=(t1-t0)/16.,j=fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715)))),a=0.; for(int i=0;i<16;i++){ vec3 p=uCam+d*(t0+(float(i)+j)*kr),l=p-uRefP[i&1]; float r2=dot(l,l)+.06; l/=sqrt(r2); a+=snop(l)/r2*(.5+3.*pow(max(-dot(l,d),0.),4.)); } c+=REFK*uRefG*a*kr*.0034*uFog*n; } }
  ` + a);

// ---------------------------------------------------------------- breja spod kół: grudki i mgiełka
export const BREJA_V = REF + /* glsl */`
in vec4 aA,aB; in vec3 aD; out vec2 vQ; flat out vec4 vC; flat out vec2 vK; uniform float uFpx; uniform vec3 uTyl;
void main(){ vQ=position.xy; vC=vec4(0.); vK=aD.yz; gl_Position=vec4(2.,2.,2.,1.); if(aD.x<=0.) return; vec3 p=aA.xyz; vec4 c=viewMatrix*vec4(p,1.); float d=-c.z; if(d<.12) return; float r=aA.w,mn=.65*d/uFpx,a=1.; if(r<mn){ a=r/mn; r=mn; }
  vec2 w=(mat3(viewMatrix)*aB.xyz).xy; float s=length(w); vec2 u=s>.01?w/s:vec2(1.,0.); float dl=aD.y<.5?min(s*.009,r*2.2+.012):0.; c.xy+=u*position.x*(r+dl)+vec2(-u.y,u.x)*position.y*r; gl_Position=projectionMatrix*c;
  vec3 vd=normalize(p-uCam),E=vec3(.055,.048,.046); for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-p; float r2=dot(l,l)+.3; E+=uLampC[i].rgb/r2*(.42+1.6*pow(max(dot(vd,l/sqrt(r2)),0.),4.)); }
  if(uRefG>0.) for(int i=0;i<2;i++){ vec3 l=uRefP[i]-p; float r2=dot(l,l)+.25; l/=sqrt(r2); E+=REFK*uRefG*snop(-l)/r2*(.4+1.5*pow(max(dot(vd,l),0.),4.)); } vec3 lt=uTyl-p; E+=vec3(1.,.05,.02)*.05*uAutoJ/(dot(lt,lt)+.25);
  vec3 al=aD.y<.5?mix(vec3(.10,.085,.072),vec3(.50,.50,.51),aB.w*aB.w):vec3(.36,.345,.33); vC=vec4(al*E,aD.x*a); }`;
export const BREJA_F = /* glsl */`
in vec2 vQ; flat in vec4 vC; flat in vec2 vK; out vec4 o; void main(){ float r=length(vQ); if(r>1.) discard; float a=vK.x>.5?pow(1.-r*r,1.6)*(.25+1.3*fbm(vQ*2.1+vK.y*60.)):smoothstep(.95,.70,r+.95*(vn(vQ*2.3+vK.y*90.)-.45)); vec3 c=vC.rgb*(vK.x>.5?1.:.72+.55*vQ.y+.2*vn(vQ*5.+vK.y*30.)); o=vec4(max(c,0.),clamp(a*vC.a,0.,1.)); }`;
