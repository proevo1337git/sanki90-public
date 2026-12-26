// Przedsylwestrowe strzelanie: co jakiś czas zza któregoś bloku leci raca. Nie widać, kto ją odpalił: najpierw słychać gwizd, potem iskry wychodzą nad dach i pękają na niebie. Huk dolatuje z opóźnieniem, jak naprawdę.
import * as THREE from 'three';
import { raw, fx, inst, cam, REDUCE } from './scena.js';
import * as SG from './shadery_gry.js';
import { FAJ_U } from './blask.js';
import * as D from './dzwiek.js';
import { M2 } from './mapa2.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), rr = (a, b) => a + Math.random() * (b - a), los = (a) => a[Math.random() * a.length | 0];
// obrysy bloków [x od, z od, x do, z do, wysokość]; pierwsze niskie, dalej wieżowce
const BLOKI = DRUGA ? M2.FAJ : [[2, -11, 44, 1, 14], [56, 3, 68, 44, 14], [58, -27, 76, -21, 14], [-6, -32, 0, -14, 14], [15, -55, 33, -49, 14], [34, 97, 52, 103, 14], [-67, 26, -61, 44, 14], [-71, -26, -65, -8, 14], [-29, 97, -11, 103, 14], [-84, 104, -78, 122, 14], [84, 58, 90, 76, 13], [103, 116, 121, 122, 13], [-101, -27, -95, -9, 14], [115, -1, 121, 17, 13],
  [-21, 129, 5, 143, 37], [-92, 127, -28, 143, 37], [18, 130, 44, 146, 37], [53, 132, 79, 148, 37], [-120, 31, -106, 93, 36], [-116, -5, -103, 21, 37], [-101, -119, -90, -57, 37], [-73, -110, 19, -89, 38], [27, -114, 53, -101, 37], [60, -102, 122, -85, 37], [143, -91, 159, -65, 37], [148, -43, 162, 19, 37], [143, 37, 157, 63, 36], [135, 72, 161, 133, 37]];
// v: rozmiar kuli, k: opór powietrza, l: ile żyją gwiazdki [s], g: jak opadają, og: długość ogonka [s], mig: iskrzenie, iskry: trzaski po huku
const CZER = [1, .16, .07], ZIEL = [.22, 1, .26], ZLO = [1, .62, .20], BIEL = [1, .90, .74], NIEB = [.28, .46, 1], RODZAJE = [
  { v: 1, k: 2.1, l: 1.7, g: 2.6, og: .20, mig: 0, k1: [CZER, ZIEL, ZLO, NIEB], k2: null },
  { v: 1, k: 2.1, l: 1.8, g: 2.6, og: .18, mig: 0, k1: [CZER, ZIEL], k2: [BIEL, ZLO] },
  { v: .95, k: 1.7, l: 2.9, g: 3.4, og: .62, mig: 0, k1: [ZLO], k2: null },
  { v: .85, k: 2.4, l: 2.3, g: 2.0, og: .08, mig: 1, k1: [BIEL, ZLO], k2: [CZER, ZIEL, BIEL], iskry: 1 }];
const N = 120, OG = 7, GN = 2, WIATR = 'vec3(1.1,0.,.45)';
const FAJ_V = SG.DEPTH + /* glsl */`
in vec3 position; in vec4 aS,aT; out vec2 vQ; flat out vec3 vC; flat out vec2 vR; uniform mat4 viewMatrix,projectionMatrix; uniform vec2 uRes; uniform float uFpx,uCzas; uniform vec4 uP,uL,uPar,uQ; uniform vec3 uK1,uK2;
vec3 gw(float t){ float e=(1.-exp(-uPar.y*t))/uPar.y; return uP.xyz+aS.xyz*uPar.x*e+${WIATR}*t*.7-vec3(0.,uPar.w*(t-e)/uPar.y,0.); }
vec3 lot(float s){ float q=1.-(1.-s)*(1.-s); return vec3(mix(uL.xz,uP.xz,s)+vec2(sin(s*23.),cos(s*19.))*.28*s,mix(uL.y,uP.y,q)).xzy; }
void main(){ gl_Position=vec4(2.,2.,2.,1.); vQ=vec2(0.); vC=vec3(0.); vR=vec2(1.); float t=uP.w,I,w=uQ.z; vec3 a,b,c;
  if(t<0.){ float wi=aT.y*aT.y*.62,te=uL.w+t-wi; if(te<=.02) return; vec3 d=aS.xyz*vec3(1.5,1.1,1.5)*wi-vec3(0.,2.4*wi*wi,0.); a=lot(te/uL.w)+d; b=lot((te-.022)/uL.w)+d*.96; I=1.5*exp(-wi*6.5)*(.55+.9*fract(aT.y*91.+floor(uCzas*24.)*.37)); c=mix(vec3(1.,.40,.12),vec3(1.,.78,.46),exp(-wi*14.)); w*=.62; }
  else { float L=uPar.z*aT.z,t1=t-uQ.x*aT.x,t2=max(t1-uQ.x/${OG.toFixed(1)},0.); if(t1<=0.||t1>L) return; a=gw(t1); b=gw(t2); I=pow(1.-aT.x,1.6)*smoothstep(L,L*.45,t1)*(1.+2.2*exp(-t*9.)); c=mix(aT.w>.5?uK2:uK1,vec3(1.,.42,.14),.55*smoothstep(L*.45,L,t1)); c=mix(c,vec3(1.,.93,.82),.8*exp(-t*9.));
    if(uQ.y>.5){ float m=fract(sin(floor(t*17.+aT.y*40.)*12.9+aT.y*311.)*4375.5); I*=mix(1.,m>.62?2.6:.12,smoothstep(.15,.6,t)); } }
  vec4 va=viewMatrix*vec4(a,1.),vb=viewMatrix*vec4(b,1.); float d=-va.z; if(d<2.||vb.z>-2.) return; vec4 ca=projectionMatrix*va,cb=projectionMatrix*vb; vec2 na=ca.xy/ca.w,nb=cb.xy/cb.w; if(max(abs(na.x),abs(na.y))>1.1) return;
  if(lin(textureLod(tD,clamp(na*.5+.5,vec2(0.),vec2(1.)),0.).r)<d-1.) return;   // za blokiem, drzewem albo słupem
  float r0=max(w/d*uFpx,.62),r=sqrt(r0*r0+.25); vec2 h=(na-nb)*.5*uRes*.5; float l=length(h); vec2 u=l>.01?h/l:vec2(1.,0.); vR=vec2(l,r); vQ=vec2(position.x*(l+r+1.),position.y*(r+1.)); vC=c*I*uQ.w*(r0*r0)/(r*r)/(1.+l*.10);
  vec2 s=(na+nb)*.5+(u*vQ.x+vec2(-u.y,u.x)*vQ.y)/uRes*2.; gl_Position=vec4(s,0.,1.); }`;
const FAJ_F = /* glsl */`in vec2 vQ; flat in vec3 vC; flat in vec2 vR; out vec4 o; void main(){ float d=length(vec2(max(abs(vQ.x)-vR.x,0.),vQ.y)); o=vec4(vC*smoothstep(vR.y+.8,vR.y-.8,d),1.); }`;
const G = []; let czek = rr(30, 55), nast = null, ostB = null; const t1 = V(), t2 = V();
export function przygotuj() {
  const S = new Float32Array(N * OG * 4), T = new Float32Array(N * OG * 4); for (let i = 0; i < N; i++) { const y = 1 - 2 * (i + .5) / N, a = i * 2.39996 + rr(-.5, .5), r = Math.sqrt(1 - y * y), k = rr(.70, 1.06), l = rr(.60, 1.05), c = i % 2; for (let j = 0; j < OG; j++) { const q = (i * OG + j) * 4; S.set([Math.cos(a) * r * k, y * k, Math.sin(a) * r * k, 0], q); T.set([j / OG, Math.random(), l, c], q); } }
  for (let i = 0; i < GN; i++) { const u = { uP: { value: new THREE.Vector4(0, 0, 0, -9) }, uL: { value: new THREE.Vector4(0, 0, 0, 1) }, uPar: { value: new THREE.Vector4(20, 2, 2, 2) }, uQ: { value: new THREE.Vector4(.2, 0, .15, 30) }, uCzas: { value: 0 }, uK1: { value: V() }, uK2: { value: V() } }; G.push({ u, o: inst(N * OG, [['aS', S, 4], ['aT', T, 4]], raw(FAJ_V, FAJ_F, u), fx), zyje: false }); }
}
/** Skąd puścić: blok, za którym raca się schowa, najchętniej w stronę, w którą patrzy gracz, i tak, żeby wybuch wyszedł nad dachy. */
function miejsce(zza) {
  const C = cam.position; cam.getWorldDirection(t1); const kier = Math.atan2(t1.x, t1.z), kand = []; let suma = 0;
  for (const b of BLOKI) { if (zza && b !== zza) continue; const x = rr(b[0] + 1, b[2] - 1), z = rr(b[1] + 1, b[3] - 1), dx = x - C.x, dz = z - C.z, d0 = Math.hypot(dx, dz), ux = dx / d0, uz = dz / d0; let we = 1e9, wy = 0; for (const [o, u, lo, hi] of [[C.x, ux, b[0], b[2]], [C.z, uz, b[1], b[3]]]) { if (Math.abs(u) < 1e-5) continue; const p = (lo - o) / u, q = (hi - o) / u; wy = wy ? Math.min(wy, Math.max(p, q)) : Math.max(p, q); we = we > 1e8 ? Math.min(p, q) : Math.max(we, Math.min(p, q)); }
    if (we < 24) continue; const d = wy + rr(7, 16), dach = Math.atan((b[4] - C.y) / we), el = Math.max(rr(.30, .36), dach + rr(.085, .12)); if (el > .62) continue; const p = V(C.x + ux * d + rr(-6, 6), C.y + Math.tan(el) * d, C.z + uz * d + rr(-6, 6)); if (zasloniete(C, p)) continue;
    let k = Math.abs(Math.atan2(ux, uz) - kier); k = Math.min(k, Math.PI * 2 - k); const w = (.03 + 2 * Math.exp(-((k / .5) ** 2))) * (el < .41 ? 1 : .12) * (b === ostB ? .3 : 1); suma += w; kand.push({ b, p, d, w, s: V(C.x + ux * d, .5, C.z + uz * d) }); }
  let q = Math.random() * suma; return kand.find((k) => (q -= k.w) <= 0) || kand[0] || null;
}
function zasloniete(a, p) { for (const b of BLOKI) { let u = 0, v = 1; for (const [o, d, lo, hi] of [[a.x, p.x - a.x, b[0], b[2]], [a.z, p.z - a.z, b[1], b[3]]]) { const q = (lo - o) / (d || 1e-6), r = (hi - o) / (d || 1e-6); u = Math.max(u, Math.min(q, r)); v = Math.min(v, Math.max(q, r)); } if (v > u && a.y + (p.y - a.y) * u < b[4] + 5) return true; } return false; }
export function odpal(o = {}) {
  const g = G.find((q) => !q.zyje); if (!g) return null; const m = miejsce(o.zza); if (!m) return null; const R = o.rodzaj ?? Math.random() * RODZAJE.length | 0, r = RODZAJE[R], d = m.p.distanceTo(cam.position), kr = Math.random() < .4, T = kr ? rr(1.35, 1.6) : rr(1.9, 2.25), R0 = lim(d * .105, 7.5, 15) * r.v * rr(.88, 1.1);
  ostB = m.b; g.zyje = true; g.widz = 0; g.t = -T; g.T = T; g.r = r; g.m = m; g.d = d; g.kon = r.l * 1.05 + r.og; g.u.uP.value.set(m.p.x, m.p.y, m.p.z, -T); g.u.uL.value.set(m.s.x, m.s.y, m.s.z, T); g.u.uPar.value.set(R0 * r.k * 1.04, r.k, r.l, r.g); g.u.uQ.value.set(r.og, r.mig, .15, r.mig ? 9 : 5.5); const a = los(r.k1); g.u.uK1.value.fromArray(a); g.u.uK2.value.fromArray(r.k2 ? los(r.k2) : a);
  g.gw = D.raca(kr ? 'raca_gwizd1' : 'raca_gwizd2', m.p, .55, { za: d / 343 }); return g;
}
/** Raz na klatkę. gra = trwa rozgrywka (w menu nikt nie strzela). */
export function krok(dt, gra) {
  if (gra && (czek -= dt) < 0) { const g = odpal(nast ? { zza: nast.b } : {}); if (nast) { nast = null; czek = rr(50, 125); } else if (g && Math.random() < .35) { nast = g.m; czek = rr(1.3, 3.6); } else czek = g ? rr(50, 125) : 4; }
  const K = FAJ_U.uFaK.value.set(0, 0, 0); for (const g of G) {
    g.o.visible = g.zyje; if (!g.zyje) continue; const p = g.t; g.t += dt; g.u.uP.value.w = g.t; g.u.uCzas.value += dt;
    if (p < 0 && g.t >= 0) { const za = g.d / 343; g.gw?.cisza(za); D.huk(los(['raca_huk1', 'raca_huk2', 'raca_huk3']), g.m.p, za); if (g.r.iskry) D.raca('raca_iskry', g.m.p, .45, { za, f: 12000 }); if (Math.random() < .4) D.raca(los(['pies1', 'pies2', 'pies3', 'pies4']), t2.set(cam.position.x + rr(-90, 90), 1, cam.position.z + rr(50, 90)), .30, { za: za + rr(.7, 1.8), f: 2600 }); }
    if (g.t > g.kon) { g.zyje = false; g.o.visible = false; continue; } if (g.t < 0) continue;
    const z = lim(1 - g.t / (g.r.l * .95)), s = .055 * z ** 1.4 * (g.r.mig ? rr(.6, 1.3) : 1), b = (REDUCE ? .03 : .17) * Math.exp(-g.t * 11); t1.copy(g.u.uK1.value).add(g.u.uK2.value).multiplyScalar(s * .5); K.x += t1.x + b; K.y += t1.y + b * .88; K.z += t1.z + b * .70; FAJ_U.uFaP.value.copy(g.m.p);
  }
}
/** Raca, która właśnie pękła i jeszcze nikt się nią nie zajął; wez = odbiera ją i zwraca miejsce. */
export const nowa = (wez) => { const q = G.find((k) => k.zyje && k.t > 0 && k.t < .6 && !k.widz); if (!q) return null; if (wez) q.widz = 1; return q.m.p; };
export const T_ = { G, BLOKI, miejsce, get czek() { return czek; }, set czek(v) { czek = v; } };
