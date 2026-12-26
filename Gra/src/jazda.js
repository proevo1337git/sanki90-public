// Auto, które co jakiś czas przejeżdża osiedlową drogą: tor jazdy, hamowanie przed dzieckiem, reflektory, breja spod kół, dźwięk.
import * as THREE from 'three';
import { U, AUTA, scene, mat, raw, fx, inst, cam, swiatloGruntu, wTle } from './scena.js';
import * as S from '../../Osiedle/src/shadery.js';
import * as SG from './shadery_gry.js';
import * as D from './dzwiek.js';
import { PUDLA } from './fizyka.js';
import { platek } from './obiektyw.js';
import * as KB from './kabina.js';
import { tor, DL } from './droga.js';
import { REF_U as R, BREJA_V, BREJA_F } from './reflektory.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a, b) => Math.min(b, Math.max(a, v)), rr = (a, b) => a + Math.random() * (b - a), gl = (t) => { t = lim(t, 0, 1); return t * t * (3 - 2 * t); };
const LAK = [.050, .125, .052], MOC = 1100, KOLA = [-1.313, 1.192], RK = .30, LAMP = [[-.625, .70, -2.10], [.625, .70, -2.10]], TYL = [[-.60, .80, 2.16], [.60, .80, 2.16]];
export const auto = { jedzie: false, s: 0, v: 0, kier: 1, za: 14, stop: 0, obrot: 0, x: 0, y: -50, z: 0, tr: 0, wPoch: 0, poch: 0, klak: 0, ham: 0, bliskoT: 0, krz: 0, ktory: 0, glos: null };
let o = null, u = null, pud = null, zar = null, gB = null, uTyl = { value: V(0, -99, 0) }; const f = V(0, 0, 1), p = V(1, 0, 0), up = V(0, 1, 0), m4 = new THREE.Matrix4(), t1 = V(), t2 = V(), og = V(), ogV = V(), NB = 1500, BR = []; let iB = 0;
export { KB };
let gK = null, szk = null;
export async function przygotuj() {
  o = AUTA.zrob('fiat125', LAK, 0); u = o.material.uniforms; u.uJedzie.value.set(1, 0); o.visible = false; scene.add(o);
  // prawdziwe wnętrze za przezroczystymi szybami: karoseria pomija szkło, a rysuje je osobny przebieg na tej samej siatce
  gK = await KB.przygotuj(u); gK.visible = false; scene.add(gK); szk = new THREE.Mesh(o.geometry, mat(SG.AUTO_V, SG.AUTO_F, u, { side: THREE.DoubleSide, defines: { SZKLO: 1 }, transparent: true, depthWrite: false, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendSrcAlpha: THREE.ZeroFactor, blendDstAlpha: THREE.OneFactor })); szk.matrixAutoUpdate = szk.matrixWorldAutoUpdate = false; szk.renderOrder = 2; szk.visible = false; wTle(szk.material, o.geometry, () => scene.add(szk));
  pud = { x: 999, z: 999, hx: .84, hz: 2.2, c: 1, s: 0, t: 'jadace' }; PUDLA.push(pud);
  zar = inst(6, [['aL', new Float32Array(18).fill(-99), 3], ['aK', new Float32Array(24), 4]], raw(S.PUNKT_V.replace(S.DEPTH, SG.DEPTH), S.PUNKT_F), fx);
  const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); for (const [n, k] of [['aA', 4], ['aB', 4], ['aD', 3]]) g.setAttribute(n, new THREE.InstancedBufferAttribute(new Float32Array(NB * k), k).setUsage(THREE.DynamicDrawUsage)); g.instanceCount = NB; gB = new THREE.Mesh(g, mat(BREJA_V, BREJA_F, { uTyl }, { transparent: true, depthWrite: false, side: THREE.DoubleSide })); gB.frustumCulled = false; gB.renderOrder = 30; scene.add(gB);
  for (let i = 0; i < NB; i++) BR.push({ z: 0, zy: 1, p: V(), w: V(), r: 0, dr: 0, a: 0, m: 0, j: 0, s: Math.random() });
}
const kropla = (x, y, z, r, dr, a, zy, m) => { const b = BR[iB = (iB + 1) % NB]; b.p.set(x, y, z); b.w.copy(t2); b.r = r; b.dr = dr; b.a = a; b.z = b.zy = zy; b.m = m; b.j = Math.random(); };
export function rusz(kier = Math.random() < .5 ? 1 : -1, s) { const a = auto; a.jedzie = true; a.kier = kier; a.s = s ?? (kier > 0 ? 4 : DL - 4); a.v = 7; a.cel = rr(6.6, 8.4); a.stop = a.klak = a.krz = a.ktory = 0; o.visible = true; }
// kierowca krzyczy przez zamkniętą szybę: najpierw „Ja ci dam!”, a jeśli dalej stoimy na drodze, „Do domu, gnojku!”
const KRZYKI = [['pan_ja_ci_dam', '„Ja ci dam!”'], ['pan_do_domu', '„Do domu, gnojku!”']];
function krzyknij(a) { const [n, t] = KRZYKI[a.ktory++ % 2]; a.glos = D.glosZ(n, a.x, a.y + 1.1, a.z, { g: 1.5, f: 1500, e: .22, r: 1, pol: .8 }); if (!a.glos) return; KB.zlosc(a.glos.s + 1); if (Math.hypot(a.x - cam.position.x, a.z - cam.position.z) < 45) D.napis(t, a.glos.s); }
/** Dostał śnieżką: hamuje, trąbi i krzyczy. */
export const trafiony = () => { KB.zlosc(3.4); auto.stop = Math.max(auto.stop, 2.6); auto.klak = .3; if (!auto.glos && !auto.krz) auto.krz = 1.1; };
export const macierz = () => o.matrix, przod = () => f;
/** Wypadek z udziałem auta: staje, trąbi i chwilę czeka. */
export const stluczka = () => { KB.zlosc(5); auto.v = 0; auto.stop = 5; auto.klak = .5; if (!auto.glos) auto.krz = 1.3; };
// czy ktoś stoi (albo zaraz stanie) na drodze: wolne miejsce przed zderzakiem
function wolne(a, ludzie) { let w = 99; for (const [x, z] of ludzie) { if (Math.hypot(x - a.x, z - a.z) > 34) continue; for (let d = 1.2; d < 30; d += .5) { const [tx, tz] = tor(a.s + a.kier * d); if (Math.hypot(x - tx, z - tz) < 1.65) { w = Math.min(w, d - 3.3); break; } } } return w; }
export function krok(dt, gra, sanki) {
  const a = auto; ogV.copy(cam.position).sub(og).divideScalar(Math.max(dt, .001)); if (ogV.length() > 14) ogV.set(0, 0, 0); og.copy(cam.position);
  if (!a.jedzie) { a.za -= dt; if (a.za < 0) rusz(); }
  if (a.jedzie) {
    const ludzie = gra ? [[og.x, og.z], [og.x + ogV.x * .5, og.z + ogV.z * .5], [og.x + ogV.x * 1.1, og.z + ogV.z * 1.1], [sanki.x, sanki.z]] : [], w = wolne(a, ludzie), [q0, r0] = tor(a.s + a.kier * 4), [q1, r1] = tor(a.s + a.kier * 9), sk = Math.sin(Math.atan2(q1 - q0, r1 - r0) - Math.atan2(f.x, f.z)), zak = Math.abs(sk); a.skret = a.obrot || a.v ? sk : 0;
    a.stop = Math.max(0, a.stop - dt); let cel = a.stop > 0 ? 0 : Math.min(a.cel * (1 - .9 * Math.min(.45, zak)), Math.sqrt(2 * 3.6 * Math.max(0, w))); const dv = lim(cel - a.v, -7.5 * dt, 1.5 * dt * (1 - a.v / 14)); a.v = Math.max(0, a.v + dv); a.ham += ((dv < -.8 * dt || a.v < .1 ? 1 : 0) - a.ham) * Math.min(1, dt * 14); if (a.v < .03 && cel === 0) a.v = 0;
    if (w < 2 && a.v < 2.5) { a.klak -= dt; if (a.klak < 0) { D.klakson(a.x, a.y + .7, a.z); a.klak = rr(5, 7.5); KB.zlosc(2.4); if (!a.glos) a.krz = rr(.9, 1.2); } } else if (a.stop > 0 && a.klak > 0 && (a.klak -= dt) <= 0) { D.klakson(a.x, a.y + .7, a.z); a.klak = 0; } else if (a.v > 3) a.klak = .25;
    if (a.krz > 0 && (a.krz -= dt) <= 0) { a.krz = 0; krzyknij(a); } if (a.glos) { const u = a.glos(); KB.kier.usta = u; if (u < 0) a.glos = null; else a.glos.gdzie(a.x, a.y + 1.1, a.z); } if (a.v > 5) a.ktory = 0;
    a.s += a.v * a.kier * dt; a.obrot = (a.obrot + a.v * dt / RK) % 6.28318531; if (a.s < 3 || a.s > DL - 3) { a.jedzie = false; a.za = rr(28, 65); }
    // postawienie na drodze: cztery koła, przysiad przy hamowaniu, kołysanie na koleinach
    const [xa, za] = tor(a.s + 1.313 * a.kier), [xb, zb] = tor(a.s - 1.192 * a.kier); f.set(xa - xb, 0, za - zb).normalize(); p.set(-f.z, 0, f.x); a.x = (xa + xb) / 2; a.z = (za + zb) / 2; const h = (d, b) => AUTA.wys(a.x + f.x * d + p.x * b, a.z + f.z * d + p.z * b), h1 = h(1.25, .65), h2 = h(1.25, -.65), h3 = h(-1.25, .65), h4 = h(-1.25, -.65), kv = lim(a.v / 6, 0, 1);
    a.wPoch += ((lim(dv / Math.max(dt, .001), -6, 2) * .0052 - a.poch) * 90 - a.wPoch * 9) * dt; a.poch += a.wPoch * dt; const tr = Math.sin(a.s * 2.3) * .006 + Math.sin(a.s * 5.1 + 1) * .004, pr = Math.sin(a.s * 1.7 + 2) * .008 + Math.sin(a.s * 4.3) * .005;
    f.y = (h1 + h2 - h3 - h4) / 5 + a.poch + tr * kv; f.normalize(); p.y = (h1 + h3 - h2 - h4) / 2.6 + pr * kv; p.addScaledVector(f, -p.dot(f)).normalize(); up.crossVectors(p, f); a.y = (h1 + h2 + h3 + h4) / 4 - .03;
    o.matrix.makeBasis(p, up, t1.copy(f).negate()).setPosition(a.x, a.y, a.z); o.matrixWorld.copy(o.matrix); szk.matrix.copy(o.matrix); szk.matrixWorld.copy(o.matrix); gK.matrix.copy(o.matrix); gK.matrixWorldNeedsUpdate = true; m4.copy(o.matrix).invert(); u.uAutoI.value.copy(m4); R.uAutoM.value.copy(m4); u.uObr.value = a.obrot || .0001; u.uJedzie.value.y = a.ham; const E = [0, 0, 0]; swiatloGruntu(a.x, a.z, E); u.uGrunt.value.lerp(t1.set(...E), Math.min(1, dt * 4)); const c = pud; c.x = a.x; c.z = a.z; c.s = -f.x; c.c = f.z;
    // reflektory i światła pozycyjne
    const wj = gl(Math.min(a.kier > 0 ? a.s - 3 : DL - 3 - a.s, a.kier > 0 ? DL - 3 - a.s : a.s - 3) / 14); R.uRefG.value = MOC * wj * (a.v < .2 ? .86 + .02 * Math.sin(U.uTime.value * 47) : 1); R.uAutoJ.value = 1; R.uRefA.value.copy(f); R.uRefB.value.copy(p); LAMP.forEach((l, i) => R.uRefP.value[i].set(...l).applyMatrix4(o.matrix)); uTyl.value.set(0, .6, 2.4).applyMatrix4(o.matrix);
    const L = zar.geometry.attributes.aL, K = zar.geometry.attributes.aK; const daj = (i, q, kol, r) => { t1.set(...q).applyMatrix4(o.matrix); L.setXYZ(i, t1.x, t1.y, t1.z); t2.copy(cam.position).sub(t1).normalize(); const w = t2.dot(f), e = t2.dot(up) / Math.max(w, .1), b = t2.dot(p) / Math.max(w, .1); let k; if (i < 4) k = w <= 0 ? 0 : gl(w * 4) * wj * (9 + 26 * Math.exp(-b * b * 5) + 120 * Math.exp(-b * b * 14 - Math.max(0, e - .02) ** 2 * 260)) * (i < 2 ? 1 : .35); else k = w >= 0 ? 0 : gl(-w * 4) * wj * (1.5 + 7 * a.ham) * gl((t1.distanceTo(cam.position) - 9) / 9); K.setXYZW(i, kol[0] * k, kol[1] * k, kol[2] * k, r); };
    LAMP.forEach((l, i) => { daj(i, l, [1, .74, .40], .075); daj(i + 2, [l[0] * .704, l[1], l[2] - .01], [1, .74, .40], .07); }); TYL.forEach((l, i) => daj(4 + i, l, [1, .05, .015], .055)); L.needsUpdate = K.needsUpdate = true;
    a.dv = dv / Math.max(dt, .001); KB.krok(dt, a); gK.visible = szk.visible = true;
    pryska(dt, a, h);
  } else if (o.visible) { o.visible = gK.visible = szk.visible = false; pud.x = pud.z = 999; R.uRefG.value = R.uAutoJ.value = 0; zar.geometry.attributes.aK.array.fill(0); zar.geometry.attributes.aK.needsUpdate = true; uTyl.value.y = -99; a.v = 0; }
  breja(dt); D.jazda(a.jedzie ? a : null, dt);
}
// breja leci spod tyłu opony po stycznej, na boki i za auto; w kałużach mocniej
let em = 0, emM = 0; const kal = (s) => .35 + 1.5 * gl((Math.sin(s * .83) + Math.sin(s * 1.91 + 1) + Math.sin(s * .31 + 4)) * .4 + .1);
function pryska(dt, a, h) {
  if (a.v < .8) return; const d = Math.hypot(cam.position.x - a.x, cam.position.z - a.z); if (d > 60) return; const sl = a.ham > .5 ? 1.5 : 1, moc = (a.v / 7.5) ** 1.6 * kal(a.s) * sl; em += dt * 1500 * moc; emM += dt * 80 * moc; const v = a.v;
  const kolo = () => { const b = Math.random() < .5 ? -1 : 1, k = Math.random() < .42 ? 0 : 1, q = -KOLA[k] - .20 - .10 * Math.random(), l = b * (.690 + rr(-.10, .12)); return { b, x: a.x + f.x * q + p.x * l, z: a.z + f.z * q + p.z * l, y: h(q, l) }; };
  while (em > 1) { em--; const c = kolo(), th = rr(.12, .95) * rr(.5, 1), bo = c.b * Math.abs(rr(-.4, 1) * rr(.3, 1)) * (1.6 + v * .60), n = v * (1 - Math.cos(th)) - v * .10 * Math.random(), g = v * Math.sin(th) * rr(.35, .95) + .45; t2.set(f.x * n + p.x * bo, g, f.z * n + p.z * bo); kropla(c.x, c.y + .04 + .10 * Math.random(), c.z, .0045 + .019 * Math.random() ** 2.2, 0, .97, 1.4, 0); }
  while (emM > 1) { emM--; const c = kolo(); t2.set(f.x * v * .22 + p.x * c.b * rr(.4, 1.6), rr(.1, .8), f.z * v * .22 + p.z * c.b * rr(.4, 1.6)); kropla(c.x + p.x * c.b * .10, c.y + .07, c.z + p.z * c.b * .10, rr(.04, .08), rr(.30, .70), rr(.20, .42), rr(.45, .9), 1); }
  // kto stoi przy samej drodze, temu chlapnie na szkło
  if (d < 3.4 && v > 3 && Math.random() < dt * 16 * moc) platek(Math.random() < .3 ? 1 : 0, 1);
}
function breja(dt) {
  const A = gB.geometry.attributes, a = A.aA.array, b = A.aB.array, d = A.aD.array; let zyje = 0;
  for (let i = 0; i < NB; i++) { const c = BR[i]; if (c.z > 0) { zyje++; c.z -= dt; if (c.m) { c.w.multiplyScalar(Math.exp(-dt * 2.6)); c.w.y -= .5 * dt; } else { c.w.y -= 9.81 * dt; c.w.multiplyScalar(Math.exp(-dt * .5)); } c.p.addScaledVector(c.w, dt); c.r += c.dr * dt; if (!c.m && c.w.y < 0 && c.p.y < AUTA.wys(c.p.x, c.p.z)) c.z = 0; } const t = Math.max(0, c.z / c.zy); a.set([c.p.x, c.p.y, c.p.z, c.r], i * 4); b.set([c.w.x, c.w.y, c.w.z, c.j], i * 4); d.set([c.z > 0 ? c.a * (c.m ? t * Math.min(1, (1 - t) * 9) : 1) : 0, c.m, c.s], i * 3); }
  gB.visible = zyje > 0; if (zyje) A.aA.needsUpdate = A.aB.needsUpdate = A.aD.needsUpdate = true;
}
