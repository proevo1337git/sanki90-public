// Orzełek na śniegu: chłopiec odwraca się od sanek, pada na plecy, macha rękami i nogami, wstaje i ogląda swój odcisk.
// Moduł liczy samą pozę (oczy, tułów, nogi, dłonie) i odciska ślad; stan gry, kamerę i ręce spina gra.js.
import * as THREE from 'three';
import { mat, wys } from './scena.js';
import * as SG from './shadery_gry.js';
import { kolizja, OCZY } from './fizyka.js';
const V = () => new THREE.Vector3(), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, gl = (t) => { t = lim(t); return t * t * (3 - 2 * t); }, eu = new THREE.Euler(0, 0, 0, 'YXZ'), PI = Math.PI;
export const STOI = 1.12;
export const CHUDY = new THREE.Vector3(.94, 1, .94);              // sama zimowa odzież z bliska pogrubia, więc leżący jest smuklejszy
const D = 1.19, OKO = new THREE.Vector3(0, .83, .34), LEZY = .19, OKRES = 1.12, RAZY = 4, STAJE = STOI;      // D: od pięt do oczu, STAJE: jak daleko od pięt staje, żeby obejrzeć orzełka
const PAD = .62, LEZ = 1.05, SIAD = .60, WSTA = .80, OBR = 1.0, KONIEC_PIT = -.70, WZROK = -.21;
/** Miejsce na orzełka: kierunek najbliższy spojrzeniu, przy którym jest wolny, w miarę równy śnieg, a sanki nie leżą za plecami. */
export function miejsce(x, z, kurs, sx, sz, sk) {
  const cs = Math.cos(sk), ss = Math.sin(sk), wolne = (px, pz, r) => { if (kolizja(px, pz, r)) return false; const dx = px - sx, dz = pz - sz; return !(Math.abs(dx * cs - dz * ss) < .26 + r && Math.abs(dx * ss + dz * cs) < .66 + r); };
  for (const d of [0, .35, -.35, .7, -.7, 1.05, -1.05, 1.4, -1.4, 1.8, -1.8, 2.2, -2.2, 2.7, -2.7, PI]) {
    const k = kurs + d, s = Math.sin(k), c = Math.cos(k), p = (t, b) => [x + s * t + c * b, z + c * t - s * b]; let ok = true;      // t: za plecy, b: w prawo
    for (const t of [-STAJE, -.6, 0, .4, .8, 1.15, 1.4]) ok &&= wolne(...p(t, 0), t < 0 ? .42 : .20); for (const b of [-.72, .72]) for (const t of [.55, 1.1]) ok &&= wolne(...p(t, b), .08);
    const h = (t, b) => wys(...p(t, b)); if (ok && Math.abs(h(1.4, 0) - h(0, 0)) < .52 && Math.abs(h(.9, .6) - h(.9, -.6)) < .34 && Math.abs(h(.7, 0) - (h(0, 0) + h(1.4, 0)) / 2) < .12) return d;
  }
  return null;
}
export function zacznij({ x, z, kurs, obrot, pit }) {
  const o = { x, z, k0: kurs, d: obrot, k: kurs, pit0: pit, t: 0, lad: 0, lx: 0, ly: 0, c: 0, p: V(), oczy: V(), yaw: kurs, pit, roll: 0, q: new THREE.Quaternion(), baza: V(), nogi: true, rece: 0, sn: 0, fi: 1.35, n: [{ a: V(), but: 0, obr: 0 }, { a: V(), but: 0, obr: 0 }], t1: .08 + Math.abs(obrot) * .30 };
  o.t2 = o.t1 + PAD; o.t3 = o.t2 + LEZ; plan(o, RAZY); return o;
}
function plan(o, n) { o.t4 = o.t3 + n * OKRES; o.t5 = o.t4 + .55; o.t6 = o.t5 + SIAD; o.t7 = o.t6 + WSTA; o.t8 = o.t7 + OBR - .2; }
/** Gracz chce wstać wcześniej: dokańcza bieżące machnięcie. */
export const dosc = (o) => { if (o.t > o.t3 + .3 && o.t < o.t4 - OKRES) plan(o, Math.ceil((o.t - o.t3) / OKRES)); };
const w1 = V(), qi = new THREE.Quaternion();
/** Punkt w układzie orzełka: t metrów za pięty (w stronę głowy), b metrów w prawo. */
export const punkt = (o, t, b, out) => { const s = Math.sin(o.k), c = Math.cos(o.k); out.set(o.x + s * t + c * b, 0, o.z + c * t - s * b); out.y = wys(out.x, out.z); return out; };
/** Zwraca zdarzenie: 'pada', 'lad', 'mach' (początek ruchu w górę lub w dół), 'smiech', 'siada', 'krok', 'koniec'. */
export function krok(o, dt, slad) {
  const p0 = o.t, t = o.t += dt, mija = (a) => p0 < a && t >= a; let zd = null; if (mija(o.t1)) zd = 'pada'; if (mija(o.t2)) { zd = 'lad'; o.lad = 1; } if (mija(o.t4 + .05)) zd = 'smiech'; if (mija(o.t5)) zd = 'siada'; if (slad && mija(o.t6 + .1)) stopy(o, slad, -.10, .15); if (slad && mija(o.t7 + .1)) stopy(o, slad, -STAJE, .11); if (mija(o.t6 + .3) || mija(o.t7 - .05)) zd = 'krok'; if (t >= o.t8) zd = 'koniec';
  o.k = o.k0 + o.d * gl(t / o.t1); const f = lim((t - o.t1) / PAD) ** 2, lez = t >= o.t2, wS = gl((t - o.t5) / SIAD), wW = gl((t - o.t6) / WSTA), wO = gl((t - o.t7 + .2) / OBR), m = t > o.t3 && t < o.t4 ? 1 : 0;
  // machanie: 0 ręce przy bokach i nogi razem, 1 ręce nad barkami i nogi szeroko
  const fz = (t - o.t3) / OKRES, c0 = o.c; o.c = m ? (1 - Math.cos(fz * 2 * PI)) / 2 : 0; if (m && Math.floor(fz * 2) !== Math.floor((p0 - o.t3) / OKRES * 2)) zd ||= 'mach';
  o.fi = lez ? mix(mix(1.35, .40, gl((t - o.t2 - .35) / (LEZ - .35))), 2.08, o.c) : 1.35; const a = lez ? mix(.05, .50, o.c) : .05;
  // oczy: łuk upadku wokół pięt, potem leżenie, siad i dwa kroki naprzód
  const th = f * PI / 2, kopn = lez ? Math.exp(-(t - o.t2) * 7) * Math.cos((t - o.t2) * 24) * .035 : 0; let za = Math.sin(th) * D; punkt(o, za, 0, o.oczy); const g0 = punkt(o, 0, 0, w1).y, stok = Math.atan2(punkt(o, D, 0, w1).y - g0, D); let y = Math.max(g0 + OCZY * Math.cos(th), o.oczy.y + mix(OCZY, LEZY, f)); o.oczy.y = y;
  const glowa = lez ? gl((t - o.t3 + .45) / .6) * (1 - gl((t - o.t4) / .4)) : 0;                       // podniesiona, żeby widzieć ręce i nogi
  if (wS > 0) { za = mix(mix(D, .86, wS), -STAJE, wW); punkt(o, za, 0, o.oczy); o.oczy.y += mix(mix(LEZY, .64, wS), OCZY, wW) - Math.sin(wW * PI) * .05; }
  o.baza.copy(o.oczy); o.p.copy(o.oczy); o.p.y += glowa * .52 + kopn; const wprzod = glowa * .10; o.p.x -= Math.sin(o.k) * wprzod; o.p.z -= Math.cos(o.k) * wprzod;
  const niebo = 1.22 - stok, tul = mix(th - stok * f, .42, wS); o.pit = lez ? mix(mix(niebo, WZROK - stok, glowa), 0, wS) : mix(o.pit0, niebo, gl(f * 1.15)); o.pit = mix(mix(o.pit, -.34, gl(wS * 1.2) * (1 - wW * .2)), KONIEC_PIT, Math.max(wO, wW * .35)) + (lez ? kopn * 1.6 : 0) + o.ly * (1 - wW);
  o.yaw = o.k + PI * wO + o.lx * (1 - wW); o.roll = m * Math.sin(fz * 2 * PI) * .028 + Math.sin(wO * PI) * .05 + Math.sin(wW * PI) * .04; o.kursK = o.k + PI;
  // tułów i nogi: pięty zostają w miejscu
  eu.set(tul, o.k, 0); o.q.setFromEuler(eu); o.nogiP = (o.nogiP || V()).copy(OKO).multiply(CHUDY).applyQuaternion(o.q).negate().add(o.baza); qi.copy(o.q).invert(); o.nogi = wW < .12;
  for (const i of [0, 1]) { const n = o.n[i], sg = i ? 1 : -1; punkt(o, .70 * (1 - Math.cos(a)) + .03 + .10 * wS, sg * (.115 + .70 * Math.sin(a)), n.a); n.a.y += lez ? .082 : .105; n.a.sub(o.nogiP).applyQuaternion(qi).divide(CHUDY); n.a.x *= sg; n.but = lez ? PI / 2 - stok - tul : -th * .35; n.obr = .18 + a * .55; n.q = lez ? but(n, qi) : null; n.sk = lez ? 1.26 : 1; }
  o.sameNogi = lez && t < o.t6 + .25; o.rece = lez ? 1 - gl(wW * 1.6) : gl(f * 1.6); o.sn = lez ? gl((t - o.t2 + .04) / .10) * (1 - wS) : 0;
  if (slad && lez && t < o.t5) odcisk(o, slad, mija(o.t2) || !o.bryla, Math.abs(o.c - c0) > 1e-4 || t < o.t3); return zd;
}
/** Dłoń i leżącej postaci: miejsce na śniegu i kierunek do łokcia (oba w świecie). */
export function dlon(o, i, p, kier) { const sg = i ? 1 : -1, r = .60; punkt(o, 1.01 - Math.cos(o.fi) * r, sg * (.17 + Math.sin(o.fi) * r), p); p.y += .062 + .02 * Math.abs(Math.sin(o.fi * 2)); punkt(o, 1.01, sg * .17, kier).y += .11; return kier.sub(p).normalize(); }
/** Oba buty postawione obok siebie: przy wstawaniu i tam, gdzie chłopiec staje obejrzeć orzełka. */
function stopy(o, slad, t, b) { for (const sg of [-1, 1]) { punkt(o, t, sg * b, w1); slad(w1.x, w1.z, -Math.sin(o.k - sg * .22), -Math.cos(o.k - sg * .22), .060, .142, 1, 1); } }
// ślad: tułów, głowa i czapka raz, a ręce i nogi w każdej klatce tam, gdzie właśnie leżą (z tego powstają skrzydła i suknia)
function odcisk(o, slad, raz, ruch) {
  const kx = Math.sin(o.k), kz = Math.cos(o.k), pas = (t, b, dt_, db, w, l, s, typ = 0) => { punkt(o, t, b, w1); const c = Math.cos(o.k), n = Math.sin(o.k); slad(w1.x, w1.z, n * dt_ + c * db, c * dt_ - n * db, w, l, s, typ); };
  if (raz) { o.bryla = 1; pas(.86, 0, 1, 0, .215, .27, 1, 2); pas(.66, 0, 1, 0, .20, .20, 1, 2); pas(1.02, 0, 1, 0, .235, .12, .95, 2); pas(1.27, 0, 1, 0, .125, .155, 1, 2); }
  if (!ruch) return; const fi = o.fi, a = mix(.05, .50, o.c); for (const sg of [-1, 1]) { pas(1.01 - Math.cos(fi) * .36, sg * (.17 + Math.sin(fi) * .36), -Math.cos(fi), sg * Math.sin(fi), .070, .34, .86, 2); pas(.74 - Math.cos(a) * .34, sg * (.10 + Math.sin(a) * .36), -Math.cos(a), sg * Math.sin(a), .080, .40, .88, 2); pas(.74 - Math.cos(a) * .86, sg * (.10 + Math.sin(a) * .86), -Math.cos(a), sg * Math.sin(a), .125, .40, 1, 2); pas(.74 - Math.cos(a) * 1.02, sg * (.16 + Math.sin(a) * 1.02), -Math.cos(a + .5), sg * Math.sin(a + .5), .105, .27, 1, 2); }
}
// ---------------------------------------------------------------- proste nogawki: leżąc, chłopiec widzi same nogi, które wychodzą zza dolnej krawędzi kadru
const NOGAWKI = [], BIO = [.080, .345, .350], DL = .665, dol = new THREE.Vector3(0, -1, 0), hv = V();
function bryla(P, C, I, srodek) {
  const g = new THREE.BufferGeometry(), N = P.length / 3; g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(P), 3)); g.setIndex(I); g.computeVertexNormals(); const n = g.attributes.normal.array, n4 = new Float32Array(N * 4); for (let i = 0; i < N; i++) { const k = i * 3, z = P[k] * n[k] + (P[k + 2] - srodek) * n[k + 2] < 0 ? -1 : 1; n4.set([n[k] * z, n[k + 1] * z, n[k + 2] * z, .92], i * 4); }
  g.setAttribute('p0', g.attributes.position); g.setAttribute('n0', new THREE.BufferAttribute(n4, 4)); g.setAttribute('aC', new THREE.BufferAttribute(new Float32Array(C), 3)); g.setAttribute('aU', new THREE.BufferAttribute(new Float32Array(N * 2), 2));
  const o = new THREE.Mesh(g, mat(SG.PROSTY_V, SG.NYLON_F, { uL0: { value: V() }, uH0: { value: new THREE.Vector3(1, 1, 1) }, uLU: { value: new THREE.Vector4(0, 0, 1, 1) }, uKol: { value: V() }, uT: { value: null }, uSz: { value: null }, uTx: { value: 0 }, uSnieg: { value: .75 } }, { side: THREE.DoubleSide, defines: { KOLOR: 1 } })); o.frustumCulled = false; o.renderOrder = -3; return o;
}
/** N pierścieni po K+1 punktów; prof: [y, pół szerokości, pół grubości, środek z] */
function rura(prof, N, K, faldy, kolor) {
  const P = [], C = [], I = []; for (let j = 0; j <= N; j++) { const y = mix(prof[0][0], prof[prof.length - 1][0], j / N); let i = 0; while (i < prof.length - 2 && (prof[i + 1][0] - y) * (prof[1][0] - prof[0][0]) < 0) i++; const a = prof[i], b = prof[i + 1], f = gl((y - a[0]) / (b[0] - a[0])), w = [1, 2, 3].map((q) => mix(a[q], b[q], f)); for (let k = 0; k <= K; k++) { const u = k / K * 2 * PI, s = Math.sin(u), c = Math.cos(u), m = 1 + faldy(y, u); P.push(s * w[0] * m, y, w[2] - c * w[1] * m); C.push(...kolor(y, s * w[0], c)); if (j < N && k < K) { const v = j * (K + 1) + k; I.push(v, v + 1, v + K + 1, v + 1, v + K + 2, v + K + 1); } } }
  return bryla(P, C, I, prof[1][3]);
}
export function nogiLezace(rodzic) {
  const o = new THREE.Group(), q = (r, g, b) => [r, g, b].map(Math.cbrt), GRA = q(.030, .036, .085);
  for (const i of [0, 1]) { const n = rura([[.24, .074, .072, 0], [-.10, .072, .068, 0], [-.26, .065, .063, .004], [-.33, .062, .064, -.004], [-.45, .060, .058, .002], [-.555, .061, .060, 0], [-.60, .050, .050, 0], [-.66, .044, .044, 0]], 60, 32, (y, u) => .035 * Math.sin(y * 46 + Math.sin(u + i) * 1.3) * Math.sin(y * 17 + u * 2 + i * 2) + .02 * Math.sin(u * 3 + y * 21), () => GRA); NOGAWKI[i] = n; o.add(n); }
  o.visible = false; rodzic.add(o); return o;
}
// but leżącego: cholewka celuje w biodro, a palce sterczą do góry i trochę na zewnątrz (siatka buta ma w spoczynku palce zadarte o 24 stopnie)
const bx = V(), by = V(), bz = V(), bm = new THREE.Matrix4(), ZAD = new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), -19 * PI / 180);
function but(n, qi) { by.fromArray(BIO).sub(n.a).normalize(); bz.set(0, 1, 0).applyQuaternion(qi); bz.addScaledVector(by, -bz.dot(by)).normalize(); bx.crossVectors(bz, by).normalize(); bz.addScaledVector(bx, .46).normalize().negate(); bx.crossVectors(by, bz).normalize(); by.crossVectors(bz, bx); return (n.qb ||= new THREE.Quaternion()).setFromRotationMatrix(bm.makeBasis(bx, by, bz)).multiply(ZAD); }
/** Nogawka idzie prosto od biodra do kostki. A.noga ustawia but, a zwykłe nogawki (z kolanem do siedzenia) są w tym czasie schowane. */
export function nogawki(o) { for (const i of [0, 1]) { const m = NOGAWKI[i], sg = i ? 1 : -1; m.position.set(sg * BIO[0], BIO[1], BIO[2]); hv.copy(o.n[i].a); hv.x *= sg; hv.sub(m.position); const d = hv.length(); m.quaternion.setFromUnitVectors(dol, hv.divideScalar(d)); m.scale.set(1, lim(d / DL, .6, 1.15), 1); } }
