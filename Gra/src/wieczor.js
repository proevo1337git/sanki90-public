// Wieczór na osiedlu: światła w oknach gasną jedno po drugim, a latarnia przy górce jest zepsuta i mruga.
import * as THREE from 'three';
import { CH_G } from './choinki.js';
/** uWiecz: sekundy od początku wieczoru; uMig: [siła zepsutej latarni w wypalonym świetle, ile z niej teraz świeci 0..1] */
export const WIE_U = { uWiecz: { value: 0 }, uMig: { value: new THREE.Vector2(0, 1) } };
export const ZEPSUTA = 4, OD = 14, DO = 560, NIGDY = 1e6;       // okna gasną między 14. sekundą a ok. 9. minutą
const los = (n) => { const x = Math.sin(n * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x); };
/** O której gaśnie każda szyba: sąsiednie szyby tej samej barwy to jedno mieszkanie. P: rogi szyb po 12 liczb, C: barwy po 3 na róg. */
export function godziny(P, C, ziarno = 0) {
  const n = P.length / 12, T = new Float32Array(n * 4).fill(NIGDY), sw = [], gr = []; for (let i = 0; i < n; i++) { const m = Math.max(C[i * 12], C[i * 12 + 1], C[i * 12 + 2]); if (m > .03 && m < 5) sw.push([i, (P[i * 12] + P[i * 12 + 6]) / 2, (P[i * 12 + 1] + P[i * 12 + 7]) / 2, (P[i * 12 + 2] + P[i * 12 + 8]) / 2, C[i * 12] / m, C[i * 12 + 1] / m, C[i * 12 + 2] / m]); }   // powyżej 5 świecą klatki schodowe, te palą się całą noc
  const kor = (a) => { while (gr[a] !== a) a = gr[a]; return a; }; for (let i = 0; i < sw.length; i++) gr.push(i);
  for (let i = 0; i < sw.length; i++) for (let j = i + 1; j < sw.length; j++) { const a = sw[i], b = sw[j]; if (Math.abs(a[2] - b[2]) < .9 && Math.hypot(a[1] - b[1], a[3] - b[3]) < 2.6 && Math.abs(a[4] - b[4]) + Math.abs(a[5] - b[5]) + Math.abs(a[6] - b[6]) < .04) gr[kor(j)] = kor(i); }
  sw.forEach((a, i) => { const k = kor(i) + 1 + ziarno * 977; if (los(k) < .60) T.fill(OD + los(k + .37) * (DO - OD), a[0] * 4, a[0] * 4 + 4); }); return T;
}
/** Ktoś zapala światło i wygląda, kto rzuca: szyba i świeci przez s sekund. Mieszkania, w których światło i tak się pali, zostają bez zmian. */
export function zapal(g, i, s) {
  const G = g.attributes.aGas, C = g.attributes.aC, P = g.attributes.position, n = i * 4, T = WIE_U.uWiecz.value, m = Math.max(C.getX(n), C.getY(n), C.getZ(n)); if (m > 5 || (m > .03 && G.getX(n) > T + s)) return;
  for (let j = Math.max(0, i - 3); j < Math.min(P.count / 4, i + 4); j++) { const q = j * 4; if (j !== i && (Math.abs(P.getY(q) - P.getY(n)) > .9 || Math.hypot(P.getX(q) - P.getX(n), P.getZ(q) - P.getZ(n)) > 1.8 || Math.max(C.getX(q), C.getY(q)) > 5)) continue; for (let k = 0; k < 4; k++) { if (m <= .03) C.setXYZ(q + k, 1.05, .80, .50); G.setX(q + k, T + s); } } C.needsUpdate = G.needsUpdate = true;
}
// ---------------------------------------------------------------- shadery
const wst = (t, a, f) => t.includes(a) ? t.replace(a, () => f(a)) : (console.warn('wieczor: brak miejsca', a.slice(0, 50)), t);
const PALI = 'uniform float uWiecz; float pali(float t){ return 1.-smoothstep(t,t+.10,uWiecz); }\n';
// światło latarń jest wypalone, więc zepsutą odejmujemy: jaka część światła w tym punkcie pochodzi od niej
const MIG = /* glsl */`uniform vec2 uMig; float mig(vec3 p,vec3 n){ if(uMig.y>.995) return 1.; vec3 q=uLampP[${ZEPSUTA}]-p; if(dot(q,q)>2500.${DRUGA ? '' : '||p.z<-.35'}) return 1.; float W=.0,e=0.; for(int i=0;i<NL;i++){ vec3 l=uLampP[i]-p; float r2=dot(l,l)+.02; l/=sqrt(r2); float w=(i==${ZEPSUTA}?uMig.x:uLampC[i].r)/r2*max((dot(n,l)+.06)/1.06,0.)*(uLampC[i].w>.5?smoothstep(-.1,.25,l.y):1.); W+=w; if(i==${ZEPSUTA}) e=w; } return 1.-(1.-uMig.y)*e/(W+.055); }\n`;
/** Dokłada do shaderów gasnące okna i mruganie. f0: shader sprzed innych łatek, po nim rozpoznajemy rodzaj. */
export function zWiecz(v, f0, f, S) {
  const gl = (t, a) => wst(t, 'void main(){', (m) => a + m);
  if (f0 === S.SZYBY_F) return [wst(wst(v, 'in vec3 aC;', (a) => a + ' in float aGas; out float vGas; in vec3 aCh; out vec3 vCh;'), 'vC=aC;', (a) => a + ' vGas=aGas; vCh=aCh;'), wst(wst(gl(f, 'in float vGas; ' + PALI + CH_G), 'vec3 c=t*vC;', () => 'vec3 c=t*vC*pali(vGas);'), '*vec3(.0125,.0130,.0145);', (a) => a + ' if(vCh.z>.5) c=choinka(c,vCh.xy,vCh.z-1.,vC*pali(vGas));')];
  if (f0 === S.TEREN_F) return [v, wst(gl(f, MIG), 'vec3 nd=n;', (a) => a + ' c*=mig(vP,n);')];
  if (f0 === S.ATLAS_F) return [v, wst(gl(f, MIG), 'vec3 c=dec(texture(uT,vU).rgb,uS);', (a) => a + ' if(uMig.y<.995){ vec3 nm=normalize(cross(dFdx(vP),dFdy(vP))); if(dot(nm,uCam-vP)<0.) nm=-nm; c*=mig(vP,nm); }')];
  if (f0 === S.DROBNE_F || f0 === S.KORA_F || (DRUGA && f0 === S.BRAM_F)) return [v, wst(f.replace(/void main\(\)\s*\{/, (m) => MIG + m), 'vec3 c=vC;', (a) => a + ' c*=mig(vP,normalize(vN+vec3(0.,1e-4,0.)));')];
  return [v, f];
}
export const WIEZA_GAS = [PALI, `mix(1.,mix(.035,1.,pali(${OD}.+texture(uGas,vU).r*255./254.*${DO - OD}.+step(.998,texture(uGas,vU).r)*${NIGDY}.)),m)`];

// ---------------------------------------------------------------- zepsuta latarnia
let lampy = null, zar = null, kula = null, pkt = null, dch = null, pK = null, dK = null, stan = 'swieci', t = 6, krok_ = 0, cel = 1, f = 1, c0 = null; export const lampa = { f: 1, trzask: 0 };
/** l: latarnie, C: uLampC, kule: siatka żarówki, p, d: rozbłysk i flary (instancje z atrybutem aK) */
export function podlacz(l, C, kula_, p, d) {
  lampy = l; zar = C; kula = kula_; c0 = C[ZEPSUTA].clone(); WIE_U.uMig.value.x = c0.x; pkt = p.geometry.attributes.aK; dch = d.geometry.attributes.aK; pK = pkt.array.slice(ZEPSUTA * 4, ZEPSUTA * 4 + 3); dK = dch.array.slice(ZEPSUTA * 44, ZEPSUTA * 44 + 44); kula.uK0 = kula.material.uniforms.uK.value.clone();
}
const rr = (a, b) => a + Math.random() * (b - a);
/** Raz na klatkę. spokojnie: bez szybkich błysków (ustawienie systemu). Błysków jest najwyżej trzy na sekundę. */
export function wieczorKrok(dt, gra, spokojnie) {
  if (gra) WIE_U.uWiecz.value += dt; if (!zar || !dt) return; t -= dt; lampa.trzask = 0; const st = stan;
  if (stan === 'swieci') { stan = 'mruga'; t = rr(2, 6); krok_ = 0; }                     // zepsuta na dobre: nigdy nie świeci równo
  else if (stan === 'mruga') {
    if ((krok_ -= dt) < 0) { const w = cel > .5; cel = w ? rr(.04, .42) : rr(.72, 1); krok_ = w ? rr(.08, .30) : rr(.26, .75); if (w) lampa.trzask = rr(.4, 1); }
    if (t < 0) { stan = 'zgasla'; t = rr(.5, 1.5); lampa.trzask = 1; }
  } else if (stan === 'zgasla') { cel = .025; if (t < 0) { stan = 'rozpala'; t = rr(.7, 1.3); lampa.trzask = .7; } }
  else { cel = Math.min(1, .16 + (1 - t / 2.6) * .8) * (Math.sin(t * 15) > .86 ? .55 : 1); if (t < 0) { stan = 'mruga'; t = rr(3, 9); krok_ = 0; } }
  if (spokojnie) { cel = .72 + .28 * Math.sin(WIE_U.uWiecz.value * .5); lampa.trzask = 0; }
  f += (cel - f) * (1 - Math.exp(-dt * (spokojnie ? 1 : stan === 'zgasla' ? 14 : stan === 'mruga' ? 38 : 9))); ustaw(spokojnie ? f : f * (1 - .05 * Math.random()));
}
/** Trafiona śnieżką latarnia gaśnie na moment. */
export const szturchnij = () => { stan = 'zgasla'; t = rr(.9, 1.8); lampa.trzask = 1; cel = .025; };
export function ustaw(w) {
  lampa.f = w; const z = zar[ZEPSUTA], b = Math.sqrt(w); z.set(c0.x * w, c0.y * w * (.8 + .2 * w), c0.z * w * (.6 + .4 * w), c0.w); WIE_U.uMig.value.y = w; lampy[ZEPSUTA].f = w; kula.material.uniforms.uK.value.copy(kula.uK0).multiplyScalar(Math.max(.012, w)); kula.material.uniforms.uK.value.z *= .5 + .5 * w;
  for (let i = 0; i < 3; i++) pkt.array[ZEPSUTA * 4 + i] = pK[i] * w * (i ? .8 + .2 * b : 1); for (let i = 0; i < 44; i++) if (i % 4 < 3) dch.array[ZEPSUTA * 44 + i] = dK[i] * w; pkt.needsUpdate = dch.needsUpdate = true;
}
export const odNowa = () => { WIE_U.uWiecz.value = 0; };
/** Światło gruntu na procesorze (rękawiczki, sanki): to samo co mig() dla poziomej powierzchni. */
export function migGrunt(x, y, z) {
  const w = lampa.f; if (!lampy || w > .995) return 1; let W = .055, e = 0; for (let i = 0; i < 11; i++) { const l = lampy[i], dx = l.p[0] - x, dy = l.p[1] - y, dz = l.p[2] - z, r2 = dx * dx + dy * dy + dz * dz + .02, q = (i === ZEPSUTA ? c0.x : zar[i].x) / r2 * Math.max(0, dy / Math.sqrt(r2)); W += q; if (i === ZEPSUTA) e = q; } return 1 - (1 - w) * e / W;
}
