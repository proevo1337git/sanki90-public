// Głaskanie psa: pies podchodzi i siada, chłopiec kuca, puszcza sznurek i pieści go obiema rękami: po głowie, za uszami, a na koniec po brzuchu.
import * as THREE from 'three';
import { wys, cam } from './scena.js';
import { kolizja } from './fizyka.js';
import { slad, czastka } from './aktorzy.js';
import * as PS from './pies.js';
import * as D from './dzwiek.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, gl3 = (t) => { t = lim(t); return t * t * (3 - 2 * t); }, wyg = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt)), kat = (a) => Math.atan2(Math.sin(a), Math.cos(a)), rr = (a, b) => a + Math.random() * (b - a);
/** stan: 0 nic, 1 pies podchodzi, 2 pieszczoty, 3 chłopiec wstaje; rodz: 0 głowa, 1 za uszami, 2 brzuch; k: przyklęk, w: ile rąk zajmuje pies, lx, ly: rozglądanie się wokół psa */
export const GP = { stan: 0, t: 0, rodz: 0, u: 0, k: 0, w: 0, wr: 0, ry: 0, rp: 0, lx: 0, ly: 0, ile: 0, puszcz: false, d: 1, pl: null, moc: 0, ruch: 0, zb: 0 };
const R1 = .70, R2 = .50, KUCA = .40, CZAS = [8.5, 8.5, 1e9], ZASIEG = 9;
const p = PS.pies, t1 = V(), t2 = V(), t3 = V(), m1 = new THREE.Matrix4(), q1 = new THREE.Quaternion();
/** Czy psa da się teraz zawołać (nie w trakcie sikania ani w pogoni za kulką w locie). */
export const mozna = (x, z, r = ZASIEG) => !GP.stan && !(p.stan === 'sika' && p.etap > 0) && !p.kl?.z && Math.hypot(p.x - x, p.z - z) < r;
/** ch: { x, z, kurs }, san: { x, z }. Zwraca false, gdy wokół nie ma miejsca. */
export function zacznij(ch, san) {
  const b0 = Math.atan2(-(p.x - ch.x), -(p.z - ch.z)), y0 = wys(ch.x, ch.z); let naj = null, nk = 1e9;
  for (let i = 0; i < 24; i++) { const a = (i + 1 >> 1) * .26 * (i & 1 ? 1 : -1), k = b0 + a, s = -Math.sin(k), c = -Math.cos(k); let kos = Math.abs(a) + .5 * Math.abs(kat(k - ch.kurs)), zle = false; for (const [r, m] of [[R1, .22], [R1 + .25, .18], [R2, .30]]) { const x = ch.x + s * r, z = ch.z + c * r; if (kolizja(x, z, m) || Math.hypot(x - san.x, z - san.z) < .80) zle = true; kos += Math.abs(wys(x, z) - y0) * 3; } if (!zle && kos < nk) { nk = kos; naj = k; } }
  if (naj === null) return false; const s = -Math.sin(naj), c = -Math.cos(naj), str = kat(p.k - naj) > 0 ? 1 : -1;
  // miejsca psa: przodem do chłopca, a do drapania po brzuchu bokiem i bliżej
  GP.pl = { rodz: 0, x1: ch.x + s * R1, z1: ch.z + c * R1, k1: kat(naj + Math.PI), x2: ch.x + s * R2, z2: ch.z + c * R2, k2: kat(naj + str * Math.PI / 2), str, gl: 0, przy: 0 }; Object.assign(GP, { stan: 1, t: 0, u: 0, rodz: 0, ry: ch.kurs, rp: null, lx: 0, ly: 0, puszcz: false, trz: 0, moc: 0, faza: 0, mrT: 1.5 }); return true;
}
/** Następna pieszczota. */
export function dalej() { if (GP.stan !== 2 || GP.u < .8) return; GP.rodz = GP.pl.rodz = (GP.rodz + 1) % 3; GP.u = 0; }
export function koniec() { if (!GP.stan || GP.stan === 3) return; if (GP.stan === 2) { GP.ile++; p.radosc = 1; } GP.stan = 3; GP.t = 0; GP.pl = null; }
export const przerwij = () => { GP.stan = GP.k = GP.w = GP.wr = GP.moc = GP.zb = 0; GP.pl = null; };
// ---------------------------------------------------------------- punkty na psie w pozie spoczynkowej modelu: położenie skóry, normalna i kość, która ją niesie
const KOSC = [['glowa', -.30], ['szyja2', -.215], ['szyja1', -.135], ['klatka', -.05], ['kreg2', .08], ['miednica', .22]];
const mA = new THREE.Matrix4(), mB = new THREE.Matrix4(), v1 = V(), v2 = V();
function naPsie(P, N, outP, outN, sam) { let i = 0; if (!sam) while (i < 4 && P.z > KOSC[i + 1][1]) i++; const w = sam ? 0 : gl3((P.z - KOSC[i][1]) / (KOSC[i + 1][1] - KOSC[i][1])); PS.naKosci(KOSC[i][0], mA); outP.copy(P).applyMatrix4(mA); outN.copy(N).transformDirection(mA); if (w > 0) { PS.naKosci(KOSC[i + 1][0], mB); outP.lerp(v1.copy(P).applyMatrix4(mB), w); outN.lerp(v2.copy(N).transformDirection(mB), w).normalize(); } }
// pociągnięcie po głowie: od czoła przez ciemię i kark do łopatek
const GRZ = [[-.408, .600], [-.375, .628], [-.335, .645], [-.295, .645], [-.255, .612], [-.215, .555], [-.175, .512], [-.13, .505], [-.08, .495]];
function grzbiet(u, P, N) { const f = lim(u) * (GRZ.length - 1), i = Math.min(GRZ.length - 2, f | 0), a = GRZ[Math.max(0, i - 1)], b = GRZ[i], c = GRZ[i + 1], d = GRZ[Math.min(GRZ.length - 1, i + 2)], t = f - i, w = gl3(t); P.set(0, mix(b[1], c[1], t), mix(b[0], c[0], t)); const s0 = [c[0] - a[0], c[1] - a[1]], s1 = [d[0] - b[0], d[1] - b[1]], dz = mix(s0[0], s1[0], w), dy = mix(s0[1], s1[1], w); N.set(0, dz, -dy).normalize(); }
/** Cel dłoni i (0 lewa, 1 prawa): punkt styku, normalna skóry, uniesienie nad sierść, ugięcie palców. */
const C = [0, 1].map(() => ({ P: V(), N: V(), p: V(), n: V(), q: new THREE.Quaternion(), od: .1, zg: .3, wst: false }));
function cel(i, rodz, t, dt) {
  const c = C[i], sg = i ? 1 : -1, bok = -sg; let sam = false, od = 0, zg = .30;                          // lewa ręka chłopca trafia na prawy bok psa (x > 0)
  if (rodz === 0) {
    if (i) { const T = 1.75, f = GP.faza = t / T % 1, u = f < .68 ? gl3(f / .68) : 1 - gl3((f - .68) / .32); grzbiet(.02 + u * .42, c.P, c.N); c.P.x = -.018; od = f < .68 ? 0 : .032 * Math.sin((f - .68) / .32 * Math.PI); zg = mix(.16, .34, Math.sin(u * Math.PI)); }
    else { c.P.set(.066, .488 + .006 * Math.sin(t * 2.6), -.335 + .012 * Math.sin(t * 1.3)); c.N.set(.90, -.42, -.10).normalize(); sam = true; zg = .34 + .06 * Math.sin(t * 2.6); }
  } else if (rodz === 1) {
    const b = .55 + .45 * Math.sin(t * .8 + i * 1.7), f = t * 15 + i * 1.3; c.P.set(bok * (.082 + .004 * Math.sin(f)), .572 + .010 * Math.sin(f) * b, -.268 + .010 * Math.cos(f * .5) * b); c.N.set(bok * .93, .26, .12).normalize(); sam = true; zg = .46 + .30 * Math.sin(f) * b; if (dt && i) GP.faza = t * 1.2 % 1;
  } else {
    const gora = c.gora = (GP.pl?.str ?? 1) > 0 ? i === 0 : i === 1;                                              // ręka bliżej głowy psa drapie pierś, druga głaszcze brzuch
    if (gora) { const f = t * 12; c.P.set(.004 * Math.sin(f), .230, -.050 + .012 * Math.sin(f * .5)); c.N.set(0, -1, -.10).normalize(); zg = .42 + .26 * Math.sin(f) * (.5 + .5 * Math.sin(t * .9)); }
    else { const f = t * 4.6; c.P.set(.030 * Math.cos(f), .238 + .004 * Math.sin(f), .095 + .036 * Math.sin(f)); c.N.set(.18 * Math.cos(f), -1, 0).normalize(); zg = .24 + .08 * Math.sin(f + 1); }
  }
  naPsie(c.P, c.N, t1, t2, sam); if (!c.wst || !dt) { c.p.copy(t1); c.n.copy(t2); c.od = .10; c.wst = true; } const k = 1 - Math.exp(-dt * (GP.u < .7 ? 7 : 24)); c.p.lerp(t1, k); c.n.lerp(t2, k).normalize(); c.zg = wyg(c.zg, zg, 20, dt);
  const gotow = GP.pl && GP.pl.gl > .9; c.od = wyg(c.od, gotow ? od + (GP.u < .35 ? .05 : 0) : .11, gotow ? 9 : 6, dt); return gotow;
}
// ---------------------------------------------------------------- krok i ręce
/** ch: { x, z, y }, w: wejście gracza, kam: pozycja kamery. */
export function krok(dt, ch, w, kam) {
  const G = GP; if (!G.stan) { if (G.k > 0 || G.w > 0) przerwij(); D.petlaUstaw('glaskanie', 0); return; } G.t += dt; G.u += dt; const chce = !!(w.x || w.y); if (!chce) G.puszcz = true; else if (G.puszcz || (G.trz += dt) > 1.1) koniec();
  const d = Math.hypot(p.x - ch.x, p.z - ch.z), P = G.pl;
  if (G.stan === 1) { if (P.gl > .9 && P.rodz === 0) { G.stan = 2; G.t = G.u = 0; for (const c of C) c.wst = false; } else if (G.t > 9) koniec(); }
  if (G.stan === 2) { if (G.u > CZAS[G.rodz]) dalej(); }
  if (G.stan === 3 && G.k < .01 && G.w < .01) { przerwij(); return; }
  const wd = G.stan < 3, blisko = wd && (G.stan === 2 || d < 3.2); G.lk = lim((G.lk || 0) * (G.k > 0 ? 1 : 0) + (blisko ? dt / .75 : -dt / .6)); G.k = gl3(G.lk) + 1e-5 * (G.stan > 0 && wd); G.w = lim(G.w + (wd && G.stan === 2 ? dt / .45 : -dt / .4)); if (!wd && G.lk <= 0) G.k = 0; G.zb = wyg(G.zb, wd && G.stan === 2 ? (P.gl > .9 || !G.rodz ? (G.rodz === 2 ? .95 : 1) : .25) : 0, 2.6, dt); G.wr = wyg(G.wr, wd && G.stan === 2 && P.gl > .9 ? 1 : 0, wd && P?.gl > .9 ? 5 : 8, dt);
  // spojrzenie: na psa, potem na pysk albo na brzuch; mysz dodaje do tego swoje
  if (wd) { if (G.stan === 2) { PS.naKosci(G.rodz === 2 ? 'klatka' : 'glowa', m1); t3.set(0, G.rodz === 2 ? .33 : .54, G.rodz === 2 ? -.13 : -.33).applyMatrix4(m1); if (G.rodz === 2) { t3.x -= Math.sin(G.ry) * .025; t3.z -= Math.cos(G.ry) * .025; } } else t3.set(p.x, p.y + .45, p.z); const a = t3.x - ch.x, b = t3.z - ch.z, r = Math.hypot(a, b), oy = ch.y + 1.24 - KUCA * G.k; G.ry = Math.atan2(-a, -b); G.rp = Math.atan2(t3.y - oy, Math.max(.3, r)) * (G.stan === 2 ? .92 : .8); G.d = wyg(G.d, Math.hypot(r, t3.y - oy), 5, dt || 1); }
  // jak mocno pies to czuje: ręka na sierści i w ruchu
  G.moc = wyg(G.moc, G.stan === 2 && P.gl > .9 && G.w > .9 && G.u > .4 ? 1 : 0, 4, dt); p.blogo = G.moc; p.reka = G.stan === 2 ? G.faza : 0; let v = 0;
  if (G.w > 0 && P) for (const i of [0, 1]) { const c = C[i]; t2.copy(c.p); if (cel(i, G.rodz, G.t, dt) && c.od < .03 && dt) v = Math.max(v, t2.sub(c.p).length() / dt * (i === 1 || G.rodz ? 1 : .5)); } G.ruch = wyg(G.ruch, lim(v / .28) * G.moc, 12, dt); D.petlaUstaw('glaskanie', .36 * G.ruch, .88 + .25 * G.ruch);
  if (G.moc > .5 && (G.mrT -= dt) < 0 && !p.sz) { G.mrT = rr(3.2, 6.5); p.mrucz = G.rodz === 0 ? 'pies_ziaje' : Math.random() < .5 ? 'pies_mruczy1' : 'pies_mruczy2'; }
}
export const kuca = () => KUCA * GP.k;
const bx = V(), by = V(), bz = V(), ra = V();
/** Dłoń i leży na sierści (p, q w świecie): grzbiet dłoni wzdłuż normalnej skóry, palce tam, dokąd sięga ramię. */
export function reka(i, pp, q, kp, ry) {
  const w = Math.min(gl3(GP.w), GP.wr); if (GP.w > 0) pp.y -= .24 * gl3(GP.w) * (1 - GP.wr); if (w <= .001) return; const c = C[i], sg = i ? 1 : -1; if (GP.pl) { ra.set(sg * (GP.rodz === 2 ? c.gora ? .26 : .55 : .85), GP.rodz === 2 ? -.30 : GP.rodz ? -.22 : i ? -.12 : -.50, GP.rodz === 2 ? .14 : -.10).applyQuaternion(q1.setFromAxisAngle(by.set(0, 1, 0), ry)).add(kp); by.copy(c.n); bz.copy(ra).sub(c.p); bz.normalize(); bx.copy(bz).addScaledVector(by, -bz.dot(by)).normalize(); bz.lerp(bx, .30).normalize(); by.addScaledVector(bz, -by.dot(bz)).normalize(); bx.crossVectors(by, bz); c.q.setFromRotationMatrix(m1.makeBasis(bx, by, bz)); t1.set(0, -.020 - c.od, -.066).applyQuaternion(c.q); c.r = (c.r ||= V()).copy(c.p).sub(t1); }
  if (c.r) { pp.lerp(c.r, w); q.slerp(c.q, w); }
}
/** Palce dłoni i: [zgięcie, nadgarstek, kciuk, rozstaw]. */
export const palce = (i) => { const w = GP.w, r = GP.wr, c = C[i]; return [mix(i ? 1 : .46, mix(.42, c.zg, r), w), mix(i ? 1 : .55, mix(.5, .35, r), w), mix(i ? 1 : .1, mix(.1, .05 + c.zg * .3, r), w), mix(1, 1 + .25 * r, w)]; };
/** Gdzie dłonie przygniatają sierść: do shadera psa. */
export const nacisk = (u, RE) => { for (const i of [0, 1]) { if (GP.wr < .5) { u[i].w = 0; continue; } t1.set(0, -.012, -.072).applyMatrix4(RE[i].g.matrixWorld); u[i].set(t1.x, t1.y, t1.z, GP.wr); } };
