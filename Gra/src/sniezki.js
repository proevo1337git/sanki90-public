// Śnieżki: lepienie obiema rękami (sznurek przejmuje na ten czas lewa), rzut prawą tam, gdzie patrzy chłopiec, i to, w co kulka trafi: śnieg, ściana, okno, drzewo, auto albo pies.
import * as THREE from 'three';
import { scene, mat, wys, cam, MURY, SZYBY } from './scena.js';
import { czastka, slad } from './aktorzy.js';
import { KOLA, PUDLA } from './fizyka.js';
import * as PN from './spacer.js';
import * as SG from './shadery_gry.js';
import * as D from './dzwiek.js';
import * as J from './jazda.js';
import { kula } from './balwan.js';
import * as PS from './pies.js';
import { zapal, szturchnij, ZEPSUTA } from './wieczor.js';
import { platek } from './obiektyw.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, gl3 = (t) => { t = lim(t); return t * t * (3 - 2 * t); }, rr = (a, b) => a + Math.random() * (b - a), G = 9.81;
/** t: czas od sięgnięcia po śnieg (-1 = nic), r: czas od początku zamachu (-1 = jeszcze nie), w: ile ręki zajmuje śnieżka, k: przykucnięcie, gotowa: można rzucać, lina: ile sznurka jest w lewej ręce (0 = cały w prawej), nadg: 1 = pętla na przegubie, 0 = w pięści. */
export const SN = { t: -1, r: -1, w: 0, k: 0, x: .5, kula: 0, puscil: false, gotowa: false, ile: 0, loty: [], ostatni: null, pm: V(), info: null, lina: 0, nadg: 1 };
const DOL = .30, NAB = .46, GORA = .80, LEP = 1.45, ZAM = .16, WYP = .25, ODD = .66, KON = 1.02, R0 = .037;
export function zacznij() { if (SN.t >= 0 && SN.r < .42) return; SN.t = 0; SN.r = -1; SN.puscil = SN.gotowa = false; SN.kula = 0; }
export const pusc = () => { SN.puscil = true; };
/** Wskok na sanki albo orzełek w trakcie: kulka wypada z ręki. */
export function anuluj() { if (SN.t < 0) return; if (SN.kula > .5 && SN.r < WYP) obsyp(SN.pm, 14, .8); SN.t = SN.r = -1; SN.kula = 0; SN.gotowa = false; }

// ---------------------------------------------------------------- siatka: jedna nierówna kulka, instancje to kulka w ręce, kulki w locie i plamy śniegu
const NR = 1, NL = 4, NP = 240; let o = null, aSw = null, iP = 0; const PL = [], m4 = new THREE.Matrix4(), m5 = new THREE.Matrix4(), q1 = new THREE.Quaternion(), q2 = new THREE.Quaternion(), q3 = new THREE.Quaternion(), eu = new THREE.Euler(), t1 = V(), t2 = V(), t3 = V(), t4 = V(), ZERO = new THREE.Matrix4().makeScale(0, 0, 0), E3 = [0, 0, 0]; let SW = () => 1;
/** Nierówna bryła śniegu o promieniu 1; ciec: ile płaskich ścięć, jak w odłamanym kawałku. */
export function bryla(gest, ciec = 0) {
  const g = new THREE.IcosahedronGeometry(1, gest), P = g.attributes.position, N = g.attributes.normal, los = (i) => { const x = Math.sin(i * 91.7 + 4) * 43758.5453; return x - Math.floor(x); }, CI = Array.from({ length: ciec }, (_, i) => { const y = los(i * 3) * 2 - 1, a = los(i * 3 + 1) * 6.283, s = Math.sqrt(1 - y * y); return [V(Math.cos(a) * s, y, Math.sin(a) * s), .56 + .24 * los(i * 3 + 2)]; }), f0 = (v) => 1 + .075 * Math.sin(v.x * 3.1 + 1) * Math.sin(v.y * 3.7 + 2) + .06 * Math.sin(v.z * 5.3 + v.x * 2.2) + .035 * Math.sin(v.y * 9.1 + v.z * 7.7), f = (v) => { let r = f0(v); for (const [n, d] of CI) { const c = n.dot(v); if (c > .05) r = Math.min(r, d / c + .03 * f0(v)); } return r; }, w = V(), a = V(), b = V(), c = V(), h = .02;
  for (let i = 0; i < P.count; i++) { w.fromBufferAttribute(P, i).normalize(); a.set(-w.y, w.x, .3 * w.z + .1).cross(w).normalize(); b.crossVectors(w, a); const p = (x, y, q) => { q.copy(w).addScaledVector(a, x).addScaledVector(b, y).normalize(); return q.multiplyScalar(f(q)); }; const p0 = p(0, 0, V()), p1 = p(h, 0, V()).sub(p0), p2 = p(0, h, V()).sub(p0); c.crossVectors(p1, p2).normalize(); if (c.dot(w) < 0) c.negate(); P.setXYZ(i, p0.x, p0.y, p0.z); N.setXYZ(i, c.x, c.y, c.z); }
  return g;
}
export function przygotuj(swiatlo) {
  SW = swiatlo; const g = bryla(3);
  o = new THREE.InstancedMesh(g, mat(SG.KULA_V, SG.KULA_F), NR + NL + NP); aSw = new THREE.InstancedBufferAttribute(new Float32Array((NR + NL + NP) * 4), 4).setUsage(THREE.DynamicDrawUsage); g.setAttribute('aSw', aSw); o.instanceMatrix.setUsage(THREE.DynamicDrawUsage); o.frustumCulled = false; o.renderOrder = -1; for (let i = 0; i < NR + NL + NP; i++) o.setMatrixAt(i, ZERO); for (let i = 0; i < NP; i++) PL.push({ z: 0, zy: 1, m: new THREE.Matrix4(), auto: false, kosc: null }); scene.add(o); o.visible = false;
  for (const q of MURY) { q.geometry.boundingBox || q.geometry.computeBoundingBox(); BOKS.push(q.geometry.boundingBox.clone().expandByScalar(.3)); }
}
const daj = (i, m, sw) => { o.setMatrixAt(i, m); if (sw) { aSw.setXYZW(i, sw[0], sw[1], sw[2], sw[3]); aSw.needsUpdate = true; } o.instanceMatrix.needsUpdate = true; }, swiatlo = (x, z, mn = 0) => { const w = SW(x, z, E3); return [E3[0], E3[1], E3[2], Math.max(mn, w)]; };
const obsyp = (p, n, v, nx = 0, ny = 1, nz = 0) => { for (let i = 0; i < n; i++) czastka(t1.copy(p), t2.set(nx * rr(.2, 1.6) + rr(-1, 1) * .9, ny * rr(.1, 1.4) + rr(-.3, .9) * .8, nz * rr(.2, 1.6) + rr(-1, 1) * .9).multiplyScalar(v), .002 + Math.random() ** 2 * .009, 0, .8, rr(.5, .9), 0, 6.5); };
/** Placek rozbitej kulki na powierzchni o normalnej n: spłaszczona bryła i okruchy wokół. */
function plama(p, n, r, na = false, k0 = null) {
  q1.setFromUnitVectors(t1.set(0, 0, 1), n); const sw = swiatlo(p.x + n.x * .4, p.z + n.z * .4, .75); for (let i = 0; i < 10; i++) {
    const k = PL[iP], a = Math.random() * 6.283, d = i ? r * rr(.8, 2.6) : 0, s = i ? r * rr(.10, .36) : r * 1.05, gr = i ? .5 : .30; t2.set(Math.cos(a) * d, Math.sin(a) * d - (i && n.y < .5 ? r * .3 : 0), 0); q2.copy(q1); if (k0) { const f = lim(t2.x / k0.r, -1.3, 1.3); q2.premultiply(q3.setFromAxisAngle(t1.set(0, 1, 0), f)); t2.set(k0.x - p.x, t2.y, k0.z - p.z).addScaledVector(t1.copy(n).applyQuaternion(q3), k0.r).add(p); } else t2.applyQuaternion(q1).add(p); m4.compose(t2, q3.setFromAxisAngle(t1.set(0, 0, 1), Math.random() * 6.283).premultiply(q2), t3.set(s * rr(.85, 1.15), s * rr(.85, 1.15), s * gr)); if (na) m4.premultiply(m5.copy(J.macierz()).invert()); k.m.copy(m4); k.auto = na; k.kosc = null; k.z = k.zy = i ? rr(25, 60) : rr(60, 110); daj(NR + NL + iP, na ? ZERO : k.m, sw); iP = (iP + 1) % NP;
  }
}
/** Usuwa placki śniegu wokół miejsca, w którym coś przestało stać. */
export function zmyj(x, z, R) { for (let i = 0; i < NP; i++) { const k = PL[i]; if (k.z > 0 && !k.auto && !k.kosc && Math.hypot(k.m.elements[12] - x, k.m.elements[14] - z) < R) { k.z = 0; daj(NR + NL + i, ZERO); } } }
// ---------------------------------------------------------------- co stoi na drodze kulki
const BOKS = [], ray = new THREE.Raycaster(), od = V(), wy = V(), bs = new THREE.Box3(), WYSOKI = { drzewo: 7, krzak: .95, trzepak: 1.9, lawka: .85, zywoplot: 1.0 };
const wysokosc = (k) => k.t === 'pan' ? 1.74 : k.t === 'slup' ? (k.hx ? 2 : k.r > .2 ? 1 : k.r < .06 ? 2.2 : 5) : WYSOKI[k.t] ?? 0;
/** Bryła auta: nadwozie do .92 m, wyżej węższa kabina. Zwraca normalną (g: jak głęboko w środku) albo null. */
function wAucie(k, x, y, z) {
  const dx = x - k.x, dz = z - k.z; if (Math.abs(dx) > 3 || Math.abs(dz) > 3 || y > 1.4) return null; const u = dx * k.c + dz * k.s, v = -dx * k.s + dz * k.c, s = k.hz / 2.15, vv = v / s, hu = y < .92 ? .83 : .76 - (y - .92) * .4, hv = y < .92 ? 2.1 : 1.05 - (y - .92) * .7; if (y > 1.38 || Math.abs(u) > hu || Math.abs(vv) > hv) return null;
  const a = hu - Math.abs(u), b = (hv - Math.abs(vv)) * s, c = y < .92 ? .92 - y : 1.38 - y, kab = Math.abs(u) < .62 && Math.abs(vv) < 1; let n; if (c < a && c < b && !(y < .92 && kab)) n = [0, 1, 0]; else if (a < b) n = [Math.sign(u), .06, 0]; else n = [0, .3, Math.sign(v)]; const w = V(n[0] * k.c - n[2] * k.s, n[1], n[0] * k.s + n[2] * k.c).normalize(); w.g = n[1] === 1 ? c : Math.min(a, b); return w;
}
function przeszkoda(p) {
  const gr = wys(p.x, p.z); if (p.y < gr + .015) return { t: 'snieg', p: p.clone().setY(gr), n: V(0, 1, 0) }; const h = p.y - gr; if (h > 7) return null;
  { const b = kula(p); if (b) return { t: 'balwan', ...b }; }
  for (const k of KOLA) { const dx = p.x - k.x, dz = p.z - k.z, R = k.r + .02; if (k.t === 'balwan' || Math.abs(dx) > R || Math.abs(dz) > R) continue; const d = Math.hypot(dx, dz); if (d < R && h < wysokosc(k)) return { t: k.t, k, p: V(k.x + dx / d * k.r, p.y, k.z + dz / d * k.r), n: V(dx / d, 0, dz / d) }; }
  for (const k of PUDLA) { if (k.t === 'jadace' || k.t === 'mur') continue; if (k.t === 'auto') { const n = wAucie(k, p.x, h, p.z); if (n) return { t: 'auto', p: p.clone().addScaledVector(n, n.g), n }; continue; } const dx = p.x - k.x, dz = p.z - k.z, u = dx * k.c + dz * k.s, v = -dx * k.s + dz * k.c; if (Math.abs(u) < k.hx && Math.abs(v) < k.hz && h < wysokosc(k)) return { t: k.t === 'slup' ? 'drabinka' : k.t, p: p.clone(), n: V(0, 1, 0) }; }
  return null;
}
function mur(a, b) {
  bs.makeEmpty().expandByPoint(a).expandByPoint(b); let naj = null; wy.copy(b).sub(a); const d = wy.length(); wy.divideScalar(d || 1); ray.set(a, wy); ray.near = 0; ray.far = d;
  MURY.forEach((q, i) => { if (!bs.intersectsBox(BOKS[i])) return; for (const h of ray.intersectObject(q, false)) if (!naj || h.distance < naj.distance) naj = h; }); if (!naj) return null; const n = naj.face.normal.clone(); if (n.dot(wy) > 0) n.negate(); return { t: naj.object.geometry === SZYBY ? 'okno' : 'mur', i: naj.faceIndex >> 1, p: naj.point.clone(), n };
}
/** Tor od punktu p z prędkością v (bez grawitacji, gdy g = 0) do pierwszej przeszkody: { T, hit }. */
function tor(p, v, g, T, h) { const a = p.clone(), b = V(); let s = 0; for (let t = h; t < T; t += h) { b.set(p.x + v.x * t, p.y + v.y * t - g * t * t / 2, p.z + v.z * t); const x = przeszkoda(b); if (x || ++s % 8 === 0) { const m = mur(a, b); if (m) return { T: t, hit: m }; a.copy(b); } if (x) return { T: t, hit: x }; } return { T, hit: null }; }
/** Prędkość początkowa, przy której kulka z punktu p doleci do celu c; poza zasięgiem leci po prostu najdalej, jak się da. */
function wyceluj(p, c, v) { const dx = c.x - p.x, dz = c.z - p.z, d = Math.hypot(dx, dz) || .01, y = c.y - p.y, D2 = v ** 4 - G * (G * d * d + 2 * y * v * v), a = D2 > 0 ? Math.atan2(v * v - Math.sqrt(D2), G * d) : .8; return V(dx / d * Math.cos(a) * v, Math.sin(a) * v, dz / d * Math.cos(a) * v); }
// jadący samochód: celownik na aucie albo tuż przed nim, śnieżka leci z wyprzedzeniem
function wyprzedz(f) { const a = J.auto; if (!a.jedzie) return null; const s = V(a.x, a.y + .72, a.z), d = s.distanceTo(cam.position); if (d > 26) return null; const c = s.clone().addScaledVector(J.przod(), a.v * d / 11.5); od.subVectors(c, s); const w = od.length(), e = V(); for (let u = 0; u <= 1; u += .25) { e.copy(s).addScaledVector(od, u).sub(cam.position); const wz = e.dot(f); if (wz > 1 && Math.sqrt(Math.max(0, e.lengthSq() - wz * wz)) < 1.15 + wz * .02) return c.addScaledVector(J.przod(), w > .1 ? rr(-.5, .5) : 0); } return null; }
function rzuc() {
  const p = SN.pm.clone(), f = V(0, 0, -1).applyQuaternion(cam.quaternion), k = PS.pies, pm = PS.pyszczek(V()); let cel; od.copy(pm).sub(cam.position); const wz = od.dot(f), bok = Math.sqrt(Math.max(0, od.lengthSq() - wz * wz)), dop = wz > 1.2 && wz < 15 && bok < .35 + wz * .06;
  if (dop) cel = pm.set(k.x - Math.sin(k.k) * .22, k.y + rr(.38, .50), k.z - Math.cos(k.k) * .22).add(t1.set(-Math.sin(k.k), 0, -Math.cos(k.k)).multiplyScalar(k.v * (k.v < 1.8 ? .08 : Math.min(.5, wz / 11)))); else if ((cel = wyprzedz(f))) ; else { const w = tor(cam.position, f, 0, 46, .07); cel = w.hit ? w.hit.p : cam.position.clone().addScaledVector(f, 24).setY(cam.position.y + f.y * 24 + 3); }
  const d = p.distanceTo(cel), v = wyceluj(p, cel, lim(7.2 + d * .62, 8.6, 16.5)), L = { p, p0: p.clone(), v, w: v.clone(), t: 0, ...tor(p, v, G, 4, .006), plan: null, os: V(rr(-1, 1), rr(-1, 1), rr(-1, 1)).normalize(), z: true };
  // pies próbuje złapać: szukamy chwili, w której kulka mija jego pysk; gdy musi podbiec, mija się z nią o włos
  for (let t = .24; t < L.T; t += .02) { const x = p.x + v.x * t, y = p.y + v.y * t - G * t * t / 2, z = p.z + v.z * t, h = y - wys(x, z); if (h < .42 || h > 1.02) continue; const dx = x - k.x, dz = z - k.z, r = Math.hypot(dx, dz); if (dop && r > .75) continue; const obr = Math.abs(Math.atan2(Math.sin(Math.atan2(-dx, -dz) - k.k), Math.cos(Math.atan2(-dx, -dz) - k.k))); if (r - .47 < .12 + 5.0 * Math.max(0, t - .16 - (r > .5 ? obr * .22 : obr * .1) - (k.siad > .3 ? .35 : 0)) && (r > .25 || h > .6)) { const e = r > .9 && !dop ? rr(.20, .34) * (Math.random() < .5 ? -1 : 1) : 0; L.plan = { t, x, y, z, h, wNiego: dop, ex: dz / (r || 1) * e, ez: -dx / (r || 1) * e }; break; } }
  SN.loty.push(L); if (SN.loty.length > NL) SN.loty.shift(); SN.ostatni = L; SN.ile++; D.raz('sniezka_rzut', .55); return L;
}
// ---------------------------------------------------------------- trafienie
const DZW = { snieg: ['sniezka_snieg', .8], mur: ['sniezka_mur', 1], okno: ['sniezka_szyba', 1.25], drzewo: ['sniezka_mur', .9], slup: ['sniezka_mur', .8], trzepak: ['sniezka_blacha', .5], drabinka: ['sniezka_blacha', .5], auto: ['sniezka_blacha', 1.2], krzak: ['sniezka_snieg', .8], zywoplot: ['sniezka_snieg', .9], lawka: ['sniezka_mur', .7], pan: ['sniezka_snieg', 1.2], balwan: ['sniezka_snieg', 1.1] };
function trafia(L) {
  const { t, p, n, k, i } = L.hit, [d, g] = DZW[t] || DZW.mur, a = L.v; D.wMiejscu(d, p.x, p.y, p.z, g, t === 'trzepak' || t === 'drabinka' ? 1.5 : 1); const v = V(a.x, a.y - G * L.t, a.z), odb = v.dot(n); v.addScaledVector(n, -1.25 * odb).multiplyScalar(.09); obsyp(t2.copy(p).addScaledVector(n, .03).clone(), 26, 1.15, n.x + v.x * .3, n.y * .8, n.z + v.z * .3);
  if (t === 'snieg') { slad(p.x, p.z, a.x, a.z, .05, .07, .9, 2); plama(p, n, R0 * 1.15); return; } if (t !== 'krzak' && t !== 'zywoplot' && t !== 'drabinka' && t !== 'pan') plama(p, n, R0 * 2.3, false, k?.r ? k : null);
  if (t === 'pan') PN.trafiony();
  if (t === 'okno') { zapal(SZYBY, i, rr(9, 16)); D.okno(); }
  if (t === 'drzewo' || t === 'krzak' || t === 'zywoplot') { const wysoko = t === 'drzewo'; for (let j = 0; j < (wysoko ? 90 : 40); j++) { const q = Math.random() * 6.283, r = Math.random() * (wysoko ? 1.5 : .4); czastka(t1.set(p.x + Math.cos(q) * r, wysoko ? wys(p.x, p.z) + rr(2.2, 4.6) : p.y + rr(-.1, .3), p.z + Math.sin(q) * r), t2.set(rr(-.25, .25), rr(-.8, -.1), rr(-.25, .25)), .004 + Math.random() ** 2 * .012, 0, .75, 1.6, 0, 4); } if (wysoko && Math.hypot(cam.position.x - p.x, cam.position.z - p.z) < 2) for (let j = 0; j < 5; j++) platek(1, 1); }
  if (t === 'slup' && k && Math.hypot(k.x - 40.3, k.z - 34.5) < 1 && ZEPSUTA === 4) szturchnij();
}
/** Kulka rozbija się na psie: chmura pyłu, grudki na wszystkie strony i śnieg, który zostaje na futrze, aż pies się otrzepie. */
function wPsa(p, v, u) {
  const k = PS.pies, s = Math.sin(k.k), c = Math.cos(k.k), glowa = u > .28, R = glowa ? .085 : u > .16 ? .10 : .125, os_ = V(k.x - s * u, k.y + k.hop + (glowa ? .53 : .42), k.z - c * u), n = p.clone().sub(os_).normalize(), sw = swiatlo(k.x, k.z, .75), m = os_.clone().addScaledVector(n, R), vn = v.clone().normalize();
  for (let i = 0; i < 190; i++) { t2.set(rr(-1, 1), rr(-1, 1), rr(-1, 1)).normalize(); const d = t2.dot(n); if (d < 0) t2.addScaledVector(n, -1.7 * d); t2.addScaledVector(vn, Math.random() < .35 ? .8 : -.25).multiplyScalar(rr(.6, 4.4)); t2.y += rr(.2, 2.1); czastka(t1.copy(m).addScaledVector(n, .02), t2, .003 + Math.random() ** 2.6 * .021, 0, .95, rr(.6, 1.2), 0, 7.5); }
  for (let i = 0; i < 20; i++) { t2.set(rr(-1, 1), rr(-.4, 1), rr(-1, 1)).multiplyScalar(rr(.3, 1.3)).addScaledVector(n, .5); czastka(t1.copy(m).addScaledVector(n, .04), t2, rr(.04, .09), rr(.26, .55), rr(.16, .32), rr(.7, 1.6), 1, .30); }
  const kosc = glowa ? 'glowa' : u > .16 ? 'szyja1' : u > -.02 ? 'klatka' : 'miednica'; PS.naKosci(kosc, m5).invert(); const osP = V(-s, 0, -c), bok = V().crossVectors(osP, n).normalize();
  for (let i = 0; i < 38; i++) { const k_ = PL[iP], a = i ? rr(-1.25, 1.25) * Math.sqrt(Math.random()) : 0, d = i ? rr(-.13, .13) * (glowa ? .5 : 1) : 0, r = i < 1 ? .034 : i < 12 ? rr(.014, .028) : rr(.005, .013); t3.copy(n).multiplyScalar(Math.cos(a)).addScaledVector(bok, Math.sin(a)); t4.copy(os_).addScaledVector(osP, d).addScaledVector(t3, R); q1.setFromUnitVectors(t1.set(0, 0, 1), t3); m4.compose(t4, q1.multiply(q2.setFromAxisAngle(t1, Math.random() * 6.283)), t2.set(r * rr(.8, 1.3), r * rr(.8, 1.3), r * .62)).premultiply(m5); k_.m.copy(m4); k_.auto = false; k_.kosc = kosc; k_.z = k_.zy = rr(9, 16); daj(NR + NL + iP, ZERO, sw); iP = (iP + 1) % NP; }
  for (let i = 0; i < 6; i++) { const a = Math.random() * 6.283, d = rr(.15, .7); slad(m.x + Math.cos(a) * d, m.z + Math.sin(a) * d, 1, 0, .02, .02, .5, 2); }
  D.wMiejscu('sniezka_snieg', p.x, p.y, p.z, 1.5, .9); D.wMiejscu('sniezka_mur', p.x, p.y, p.z, .35, .8); PS.oberwal();
}
function krokLotu(L, dt) {
  L.t += dt; const { p, p0, v, t } = { ...L, t: L.t }, k = PS.pies; p.set(p0.x + v.x * t, p0.y + v.y * t - G * t * t / 2, p0.z + v.z * t);
  if (L.plan && L.plan.t - t < -.05) L.plan = null;
  if (t > .08) { const s = Math.sin(k.k), c = Math.cos(k.k), a = p.x - k.x, b = p.z - k.z, u = lim(-(a * s + b * c), -.30, .42), h = p.y - k.y - k.hop - (u > .3 ? .52 : .42); if (Math.hypot(a + s * u, b + c * u, h) < .20) { L.z = false; L.hit = { t: 'pies', u }; wPsa(p, V(v.x, v.y - G * t, v.z), u); return; } }
  if (J.auto.jedzie) { const q = PUDLA.find((x) => x.t === 'jadace'), n = q && wAucie(q, p.x, p.y - J.auto.y, p.z); if (n) { L.z = false; L.hit = { t: 'jadace' }; D.wMiejscu('sniezka_blacha', p.x, p.y, p.z, 1.3); obsyp(t4.copy(p), 26, 1.1, n.x, .4, n.z); plama(t4.copy(p).addScaledVector(n, n.g), n, R0 * 2.3, true); J.trafiony(); return; } }
  if (t >= L.T) { L.z = false; if (L.hit) trafia(L); }
}
// ---------------------------------------------------------------- krok i ręka
let bylDol = false;
export function krok(dt, wolno) {
  if (!o) return; if (SN.t >= 0 && !wolno) anuluj(); const S = SN;
  if (S.t >= 0) {
    const a = S.t; S.t += dt; if (a < .24 && S.t >= .24) D.raz('sniezka_lepi', .5); if (a < NAB - .05 && S.t >= NAB - .05) { obsyp(S.pm, 16, .55); slad(S.pm.x, S.pm.z, 1, 0, .07, .07, .8, 2); }
    S.kula = S.t < NAB ? 0 : mix(.62, 1, gl3((S.t - GORA) / (LEP - GORA))); if (S.t > GORA && S.t < LEP && Math.random() < dt * 30) obsyp(S.pm, 1, .3, 0, -.5, 0); S.gotowa = S.t > LEP;
    if (S.r < 0 && S.gotowa && S.puscil) S.r = 0; if (S.r >= 0) { const b = S.r; S.r += dt; if (b < WYP - .035 && S.r >= WYP - .035) { rzuc(); S.kula = 0; } if (S.r > WYP - .035) S.kula = 0; if (S.r > KON) { S.t = S.r = -1; S.gotowa = false; } }
  }
  { const c = S.t > .16 && S.r < ODD ? 1 : 0; S.lina = lim(S.lina + lim(c - S.lina, -dt * 7, dt * 7)); S.nadg = S.t < 0 ? S.nadg : 1 - gl3((S.t - LEP) / .25); }
  const t = S.t; S.k = t < 0 ? 0 : gl3(t / DOL) * (1 - gl3((t - NAB) / (GORA - NAB))); S.w = t < 0 ? 0 : gl3(t / .2) * (S.r < 0 ? 1 : 1 - gl3((S.r - .70) / (KON - .70)));
  for (const L of S.loty) krokLotu(L, dt); S.loty = S.loty.filter((L) => L.z);
  for (let i = 0; i < NL; i++) { const L = S.loty[i]; if (L) { m4.compose(L.p, q1.setFromAxisAngle(L.os, L.t * 9), t1.setScalar(R0)); daj(NR + i, m4, swiatlo(L.p.x, L.p.z, .5)); } else daj(NR + i, ZERO); }
  let zyje = S.t >= 0 || S.loty.length > 0; for (let i = 0; i < NP; i++) { const k = PL[i]; if (k.z <= 0) continue; zyje = true; k.z -= dt; const f = k.z <= 0 || (k.auto && !J.auto.jedzie) ? 0 : Math.min(1, k.z / 6); if (!f) k.z = 0; if (k.kosc) { PS.naKosci(k.kosc, m4); if (PS.pies.oA > .4 && Math.random() < dt * 3.2) { t4.setFromMatrixPosition(m5.multiplyMatrices(m4, k.m)); obsyp(t4, 3, 1.1); k.z = 0; daj(NR + NL + i, ZERO); continue; } m4.multiply(k.m); if (f < 1) m4.scale(t1.setScalar(f)); daj(NR + NL + i, f ? m4 : ZERO); continue; } if (f < 1 || k.auto) { m4.copy(k.m).scale(t1.setScalar(f)); if (k.auto) m4.premultiply(J.macierz()); daj(NR + NL + i, f ? m4 : ZERO); } } o.visible = zyje;
}
/** Pozy rąk bez śnieżki [lewa, prawa], do których dłonie wracają po rzucie. */
export const BAZA = [0, 1].map(() => ({ p: V(), q: new THREE.Quaternion() }));
const SRO = V(), SR1 = V(), DLO = V(), bije = (t) => gl3((t - GORA + .1) / .12) * (1 - gl3((t - LEP + .04) / .12));   // DLO: gdzie w dłoni leży kulka
/** Dokłada do pozy ręki i (0 lewa, 1 prawa; p, q w świecie) ruch ze śnieżką; kp, kq: kamera, ry: kierunek patrzenia. */
export function reka(i, p, q, kp, kq, ry, dod) {
  const t = SN.t, r = SN.r; if (t < 0) return; BAZA[i].p.copy(p); BAZA[i].q.copy(q); const sg = i ? 1 : -1, g = gl3((t - NAB + .06) / (GORA - NAB)), b = bije(t), f = (t - GORA) * 9.6, kol = Math.sin(f) * b, sc = Math.abs(Math.cos(f)) * b, daleko = mix(.115, 0, gl3((t - DOL + .02) / (NAB - DOL)));
  // obie dłonie zgarniają śnieg z dwóch stron, unoszą go i ściskają: prawa od spodu, lewa z góry, kulka obraca się między nimi
  q1.setFromEuler(eu.set(0, ry, 0, 'YXZ')); SRO.set(.01, 0, -.52).applyQuaternion(q1).add(kp); SRO.y = wys(SRO.x, SRO.z) + .055; SR1.set(.012 + kol * .008, -.128 + dod - sc * .006, -.385).applyQuaternion(kq).add(kp); SRO.lerp(SR1, g); SRO.y += Math.sin(g * Math.PI) * .01;
  q3.setFromEuler(eu.set(-.62, sg * .22, sg * -1.22, 'YXZ')).premultiply(q1); q2.setFromEuler(i ? eu.set(.42 + sc * .06, .50 + kol * .16, -2.12 - kol * .30, 'YXZ') : eu.set(.40 - sc * .06, -.56 + kol * .22, 1.08 - kol * .30, 'YXZ')).premultiply(kq); q3.slerp(q2, g);
  DLO.set(sg * -.004, -(i ? .050 : .014 + R0 * Math.max(.62, SN.kula) + .006 * (1 - sc)) - daleko, -.062).applyQuaternion(q3); t1.copy(SRO).sub(DLO); const we = gl3(t / DOL); p.lerp(t1, we); q.slerp(q3, we);
  const h = gl3((t - LEP) / .30); if (h > 0) { if (i) { t1.set(.150, -.185 + dod, -.40).applyQuaternion(kq).add(kp); q2.setFromEuler(eu.set(.42, .42, -2.45, 'YXZ')).premultiply(kq); p.lerp(t1, h); q.slerp(q2, h); } else { t1.set(-.045, -.03, .03).multiplyScalar(Math.sin(h * Math.PI)).applyQuaternion(kq); p.lerp(BAZA[0].p, h).add(t1); q.slerp(BAZA[0].q, h); } }
  if (r < 0) return;
  // rzut prawą, a potem lewa oddaje jej sznurek przed brzuchem
  if (i) { const a = gl3(r / ZAM), y = gl3((r - ZAM + .02) / (WYP - ZAM)), c = gl3((r - WYP) / .16), wz = 1 - gl3((r - .36) / .30); t1.set(mix(mix(.29, .10, y), .02, c), mix(mix(.03, .05, y), -.27, c), mix(mix(-.20, -.56, y), -.50, c)).applyQuaternion(kq).add(kp); q2.setFromEuler(eu.set(mix(mix(1.75, .85, y), -.5, c), mix(.1, .25, c), -.15, 'YXZ')).premultiply(kq); if (r < .36) { p.lerp(t1, a); q.slerp(q2, a); } else { p.copy(BAZA[1].p).lerp(t1, wz); q.copy(BAZA[1].q).slerp(q2, wz); } }
  else { const h2 = gl3((t - LEP) / .30); p.copy(BAZA[0].p).lerp(t1.copy(p), 1 - h2); }
  const m = gl3((r - .36) / .26) * (1 - gl3((r - ODD - .06) / (KON - ODD - .06))); if (m > 0) { t1.set(i ? .085 : -.015, i ? -.205 : -.235, -.41).applyQuaternion(kq).add(kp); p.lerp(t1, m); q2.setFromEuler(i ? eu.set(.30, .55, -.70, 'YXZ') : eu.set(.40, -.62, .55, 'YXZ')).premultiply(kq); q.slerp(q2, m); }
}
/** Kulka siedzi w prawej dłoni (wywołać po ustawieniu rękawiczki). */
export function wDloni(R) { SN.pm.set(-.004, -.050, -.062).applyMatrix4(R.g.matrixWorld); if (SN.kula > 0) { const s = R0 * SN.kula, n = Math.min(SN.t, LEP) * 5; m4.compose(SN.pm, q1.setFromEuler(eu.set(n, n * .7, 0)).premultiply(R.g.quaternion), t1.set(s, s * (SN.t < LEP ? .90 : 1), s)); daj(0, m4, swiatlo(cam.position.x, cam.position.z)); } else daj(0, ZERO); }
/** Palce dłoni i: [zgięcie, nadgarstek, kciuk, rozstaw]. Prawa puszcza sznurek, lewa zamyka się na nim, gdy kulka jest gotowa. */
export function palce(i) {
  const t = SN.t, r = SN.r, b = bije(t), lep = t < NAB ? mix(.10, .62, gl3((t - DOL + .02) / (NAB - DOL))) : (i ? .54 : .40) + .16 * Math.abs(Math.cos((t - GORA) * 9.6)) * b; let x = lep, z;
  if (i) { z = 1 - gl3(t / .18); if (r >= 0) { if (r > WYP - .06) x = -.1; z = Math.max(z, gl3((r - ODD + .14) / .14)); } return [mix(x, 1, z), mix(.2, 1, z), mix(x * .55, 1, z), mix(1.35, 1, z)]; }
  z = gl3((t - LEP - .08) / .2) * (r < 0 ? 1 : 1 - gl3((r - ODD) / .18)); if (r > ODD) x = .46; const w = SN.w; return [mix(mix(.46, x, w), 1, z), mix(mix(.55, .2, w), 1, z), mix(mix(.10, x * .55, w), 1, z), mix(mix(1, 1.35, w), 1, z)];
}
