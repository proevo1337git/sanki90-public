// Bałwan na końcu zjazdu, tuż obok toru ze skoczni. Sanki rozbijają go na kawałki: głowa toczy się dalej, ręce i guziki lecą w śnieg, zostaje kopiec. Nikt go nie odbudowuje, więc stoi raz na całą grę.
import * as THREE from 'three';
import { scene, mat, wys, U, cam } from './scena.js';
import { statyczny } from './glb.js';
import { KOLA } from './fizyka.js';
import { czastka, slad } from './aktorzy.js';
import { bryla, zmyj } from './sniezki.js';
import * as SG from './shadery_gry.js';
import * as D from './dzwiek.js';
import { M2 } from './mapa2.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), rr = (a, b) => a + Math.random() * (b - a), PI2 = Math.PI * 2;
export const BAL = { x: 16.35, z: 37, y: 0, k: -.11, ...(DRUGA && M2.BALWAN), stoi: true, spi: true, kolo: null, kule: [{ y: .322, r: .355 }, { y: .800, r: .272 }, { y: 1.23, r: .218 }] };
const N = 132, DUZE = 9, B = [], czesci = {}, E3 = [0, 0, 0], ZERO = new THREE.Matrix4().makeScale(0, 0, 0), m4 = new THREE.Matrix4(), q1 = new THREE.Quaternion(), t1 = V(), t2 = V(), t3 = V(), uCien = { value: 1 }, uGrunt = { value: V(.2, .14, .09) }; let o = null, aSw = null, SW = () => 1, swiatT = 0, grupa = null;
const naKuli = { oczy: 2, nos: 2, usta: 2, smieci_glowa: 2, guziki_srodek: 1, smieci_srodek: 1, guziki_dol: 0, smieci_dol: 0 }, NAZWY = ['kula_dol', 'kula_srodek', 'glowa'];
const wezel = (n) => { const g = new THREE.Object3D(); g.name = n; return g; };
/** Rozdziela siatkę na osobne guziki: wierzchołki bliższe niż d należą do tego samego. */
function kawalki(g, d = .07) {
  const P = g.attributes.position, I = g.index.array, gr = [], kt = new Int32Array(P.count), v = V(); for (let i = 0; i < P.count; i++) { v.fromBufferAttribute(P, i); let k = gr.findIndex((c) => c.distanceTo(v) < d); if (k < 0) { k = gr.length; gr.push(v.clone()); } kt[i] = k; }
  const out = gr.map(() => []); for (let i = 0; i < I.length; i += 3) out[kt[I[i]]].push(I[i], I[i + 1], I[i + 2]); return out.map((ix) => { const h = new THREE.BufferGeometry(), id = [...new Set(ix)], no = new Map(id.map((a, i) => [a, i])), c = V(); for (const n of ['position', 'normal', 'uv']) { const A = g.attributes[n], w = A.itemSize, a = new Float32Array(id.length * w); id.forEach((q, i) => { for (let j = 0; j < w; j++) a[i * w + j] = A.array[q * w + j]; }); h.setAttribute(n, new THREE.BufferAttribute(a, w)); } id.forEach((_, i) => c.add(v.fromBufferAttribute(h.attributes.position, i))); c.divideScalar(id.length); h.translate(-c.x, -c.y, -c.z); h.setIndex(ix.map((a) => no.get(a))); return { g: h, c }; }).filter((q) => q.g.index.count > 30);
}
export async function przygotuj(swiatlo) {
  SW = swiatlo; const G = await statyczny('b-glb'), mt = mat(SG.BALWAN_V, SG.BALWAN_F, { uCien, uGrunt, ...G.u }, { side: THREE.DoubleSide });
  grupa = new THREE.Group(); BAL.y = wys(BAL.x, BAL.z) - .035; grupa.position.set(BAL.x, BAL.y, BAL.z); grupa.rotation.y = BAL.k; scene.add(grupa);
  for (const [n, c] of Object.entries(G.czesci)) { const w = wezel(n); w.position.fromArray(c.p); for (const g of c.g) { const q = new THREE.Mesh(g, mt); q.renderOrder = -1; w.add(q); } czesci[n] = w; grupa.add(w); }
  NAZWY.forEach((n, i) => { const w = czesci[n], g = w.children[0].geometry; g.computeBoundingBox(); const b = g.boundingBox; BAL.kule[i] = { y: w.position.y, r: (b.max.x - b.min.x + b.max.z - b.min.z) / 4 }; }); for (const [n, i] of Object.entries(naKuli)) if (czesci[n]) grupa.updateMatrixWorld(true), czesci[NAZWY[i]].attach(czesci[n]);
  o = new THREE.InstancedMesh(bryla(2, 7), mat(SG.KULA_V, SG.KULA_F, {}, { defines: { SWIAT: 1 } }), N); aSw = new THREE.InstancedBufferAttribute(new Float32Array(N * 4), 4).setUsage(THREE.DynamicDrawUsage); o.geometry.setAttribute('aSw', aSw); o.instanceMatrix.setUsage(THREE.DynamicDrawUsage); o.frustumCulled = false; o.renderOrder = -1; for (let i = 0; i < N; i++) o.setMatrixAt(i, ZERO); scene.add(o); o.visible = false;
  BAL.kolo = { x: BAL.x, z: BAL.z, r: BAL.kule[0].r * 1.12, t: 'balwan' }; KOLA.push(BAL.kolo); barwa(true); cienie();
}
function barwa() { uCien.value = lim(SW(BAL.x, BAL.z, E3), .5, 1.1); uGrunt.value.fromArray(E3); }
// kule rzucające cień na śnieg: trzy, póki stoi, potem głowa i największe bryły
function cienie() { const K = U.uBk.value; for (const k of K) k.set(0, -99, 0, 0); if (BAL.stoi) return BAL.kule.forEach((k, i) => K[i].set(BAL.x, BAL.y + k.y, BAL.z, k.r)); let j = 0; const g = B.find((b) => b.w === czesci.glowa); if (g) K[j++].set(g.p.x, g.p.y, g.p.z, g.r); for (const b of B) { if (j >= K.length) break; if (b.i >= 0 && b.i < DUZE) K[j++].set(b.p.x, b.p.y, b.p.z, b.r * .92); } }
/** Pierwsza kula na drodze punktu: { p, n } na jej powierzchni albo null. */
export function kula(p) { if (!BAL.stoi) return null; for (const k of BAL.kule) { const n = t1.set(p.x - BAL.x, p.y - BAL.y - k.y, p.z - BAL.z), d = n.length(); if (d < k.r) { n.divideScalar(d || 1); const m = n.clone(); return { n: m, p: V(BAL.x, BAL.y + k.y, BAL.z).addScaledVector(m, k.r * .985) }; } } return null; }
const pyl = (n, v, vx, vz) => { for (let i = 0; i < n; i++) { const a = Math.random() * PI2, y = Math.random(), r = .36 * (1 - y * .45); czastka(t1.set(BAL.x + Math.cos(a) * r, BAL.y + .1 + y * 1.25, BAL.z + Math.sin(a) * r), t2.set(Math.cos(a) * rr(.2, 1.7) * v + vx * rr(.1, .7), rr(-.2, 2.2) * v, Math.sin(a) * rr(.2, 1.7) * v + vz * rr(.1, .7)), .002 + Math.random() ** 2 * .011, 0, .85, rr(.6, 1.3), 0, 6); } };
/** Sanki wjechały w bałwana: (vx, vz) prędkość sprzed uderzenia. */
export function rozbij(vx, vz) {
  if (!BAL.stoi) return; BAL.stoi = BAL.spi = false; BAL.t = 0; const v = Math.hypot(vx, vz) || 1, fx = vx / v, fz = vz / v, kon = lim(v / 6, .55, 1.25); grupa.updateMatrixWorld(true); zmyj(BAL.x, BAL.z, .6);
  // głowa spada całą kulą z marchewką, ręce i guziki osobno
  const luzem = (w, r, p) => { scene.attach(w); w.updateMatrix(); B.push({ w, i: -1, r, p: w.position, q: w.quaternion, v: V(), o: V(), sp: false, wys: 0, ...p }); return B[B.length - 1]; }, bok = Math.random() < .5 ? -1 : 1;
  const gl = luzem(czesci.glowa, BAL.kule[2].r, { kula: 1, os: .8 }); gl.v.set(fx * v * .42 - fz * bok * 1.5, 1.7 * kon, fz * v * .42 + fx * bok * 1.5); gl.o.set(fz * 5, bok * 2, -fx * 5);
  for (const n of ['reka_l', 'reka_p']) if (czesci[n]) { const w = czesci[n], g = w.children[0].geometry, os = V(); g.computeBoundingBox(); g.boundingBox.getCenter(os).normalize(); const b = luzem(w, .018, { pret: os, os: 0 }); b.v.set(fx * v * rr(.1, .4) + rr(-1.4, 1.4), rr(2, 3.2) * kon, fz * v * rr(.1, .4) + rr(-1.4, 1.4)); b.o.set(rr(-7, 7), rr(-5, 5), rr(-7, 7)); }
  for (const [n, k] of [['guziki_srodek', 1], ['guziki_dol', 0]]) if (czesci[n]) { const s = czesci[n].children[0]; for (const { g, c } of kawalki(s.geometry)) { const w = wezel('guzik'), m = new THREE.Mesh(g, s.material); m.renderOrder = -1; w.add(m); w.position.copy(c.applyMatrix4(s.matrixWorld)); w.quaternion.copy(grupa.quaternion); scene.add(w); const b = luzem(w, .016, { plaski: V(0, 0, 1), os: 0 }); b.v.set(fx * v * rr(.1, .7) + rr(-1.3, 1.3), rr(.8, 2.6), fz * v * rr(.1, .7) + rr(-1.3, 1.3)); b.o.set(rr(-12, 12), rr(-12, 12), rr(-12, 12)); } }
  czesci.kula_dol.visible = czesci.kula_srodek.visible = false; o.visible = true;
  // bryły: kilka wielkich z dolnej kuli zostaje kopcem, reszta leci z sankami i na boki
  for (let i = 0; i < N; i++) {
    const wielka = i < DUZE, sr = !wielka && i < 34, r = wielka ? rr(.125, .185) : sr ? rr(.05, .10) : .014 + .038 * Math.random() ** 1.8, y = wielka ? rr(.10, .42) : sr ? rr(.15, .95) : rr(.05, 1.02), a = Math.random() * PI2, R = (y < .6 ? .30 : .22) * Math.sqrt(Math.random()) * (wielka ? .75 : 1), lekko = wielka ? .16 : sr ? .42 : .62;
    const b = { i, r, p: V(BAL.x + Math.cos(a) * R, BAL.y + y, BAL.z + Math.sin(a) * R), q: new THREE.Quaternion().random(), v: V(Math.cos(a) * rr(.2, 1.5) * (wielka ? .5 : 1.1) * kon + fx * v * lekko * rr(.35, 1.25), rr(.1, wielka ? .8 : 2.6) * kon, Math.sin(a) * rr(.2, 1.5) * (wielka ? .5 : 1.1) * kon + fz * v * lekko * rr(.35, 1.25)), o: V(rr(-6, 6), rr(-6, 6), rr(-6, 6)), s: V(rr(.85, 1.2), rr(.7, 1), rr(.85, 1.2)), sp: false, os: wielka ? .55 : .62, wys: 0 }; B.push(b);
    b.sw = [E3[0], E3[1], E3[2], uCien.value]; aSw.setXYZW(i, ...b.sw);
  } aSw.needsUpdate = true; pyl(210, kon, vx, vz);
  for (let i = 0; i < 12; i++) { const a = Math.random() * PI2; czastka(t1.set(BAL.x + Math.cos(a) * .2, BAL.y + rr(.2, 1.1), BAL.z + Math.sin(a) * .2), t2.set(Math.cos(a) * .7 + vx * .3, rr(.1, .8), Math.sin(a) * .7 + vz * .3), .10, .75, .26, rr(.7, 1.3), 1, .5); }
  for (let i = 0; i < 9; i++) { const a = Math.random() * PI2, d = rr(.05, .45); slad(BAL.x + Math.cos(a) * d + fx * .2, BAL.z + Math.sin(a) * d + fz * .2, Math.cos(a), Math.sin(a), rr(.10, .22), rr(.12, .25), rr(.4, .8), 2); }
}
const grunt = (b) => { let h = wys(b.p.x, b.p.z) + b.r * b.os; if (b.r < .13 || b.sp) for (const c of B) { if (c === b || !c.sp || c.r <= b.r || c.i < 0) continue; const d = Math.hypot(c.p.x - b.p.x, c.p.z - b.p.z), R = c.r * .9; if (d < R) h = Math.max(h, c.p.y + Math.sqrt(R * R - d * d) + b.r * .45); } return h; };
const GORA = V(0, 1, 0), obrot = (b, dt) => { const w = b.o.length(); if (w > .01) b.q.premultiply(q1.setFromAxisAngle(t3.copy(b.o).divideScalar(w), w * dt)); };
/** kto: [{ x, z, vx, vz, r, y }] sanki, chłopiec i pies roztrącają to, co leży. Zwraca, ile pędu [kg·m/s] oddały bryłom sanki. */
export function krok(dt, kto) {
  if (!dt) return 0; if ((swiatT -= dt) < 0) { swiatT = .25; if (Math.hypot(cam.position.x - BAL.x, cam.position.z - BAL.z) < 60) barwa(); } if (BAL.stoi) return 0; BAL.t += dt; let ped = 0, ruch = false;
  for (const b of B) {
    for (const [i, k] of kto.entries()) { if (!k) continue; const dx = b.p.x - k.x, dz = b.p.z - k.z, R = k.r + b.r * .8, d2 = dx * dx + dz * dz, v = Math.hypot(k.vx, k.vz); if (d2 > R * R || v < .25 || b.p.y - k.y > .55) continue; const d = Math.sqrt(d2) || .01, zbl = (k.vx * dx + k.vz * dz) / d - (b.v.x * dx + b.v.z * dz) / d; if (zbl <= .1) continue; const c = b.i < 0 && !b.kula ? .5 : 1.12; b.v.x += dx / d * zbl * c + k.vx * .15; b.v.z += dz / d * zbl * c + k.vz * .15; b.v.y = Math.max(b.v.y, Math.min(1.6, v * .16) * rr(.4, 1.2)); b.sp = false; b.t = 0; if (!i) { const sg = Math.sign(k.vx * dz - k.vz * dx) || 1; b.v.x += -k.vz * sg * .45; b.v.z += k.vx * sg * .45; if (BAL.t > 1) ped += 4.2 * b.r ** 3 * 380 * zbl; } if (b.i < 0 && !b.kula) b.o.set(rr(-5, 5), rr(-3, 3), rr(-5, 5)); }
    if (b.sp) continue; ruch = true; b.t = (b.t || 0) + dt; b.v.y -= 9.81 * dt; b.p.addScaledVector(b.v, dt); const h = grunt(b);
    if (b.p.y <= h) {
      const ud = -b.v.y; b.p.y = h; b.v.y = ud > .9 ? ud * (b.kula ? .22 : .12) : 0; if (ud > 1.3 && b.r > .08) { slad(b.p.x, b.p.z, 1, 0, b.r * .7, b.r * .7, .5, 2); D.wMiejscu('sniezka_snieg', b.p.x, b.p.y, b.p.z, b.kula ? 1.1 : .45, b.kula ? .8 : 1.1); for (let i = 0; i < 6; i++) czastka(t1.copy(b.p).setY(h - b.r * .4), t2.set(rr(-1, 1), rr(.3, 1.2), rr(-1, 1)), .002 + Math.random() ** 2 * .006, 0, .7, .6, 0, 6); }
      const e = Math.exp(-dt * (b.kula ? 1.25 : b.i < 0 ? 7 : 3.4 + .1 / b.r)); b.v.x *= e; b.v.z *= e; const v = Math.hypot(b.v.x, b.v.z);
      if (b.pret || b.plaski) { b.o.multiplyScalar(Math.exp(-dt * 14)); t2.copy(b.pret || b.plaski).applyQuaternion(b.q); const cel = b.pret ? t3.copy(t2).setY(.04).normalize() : t3.set(0, t2.y < 0 ? -1 : 1, 0); b.q.premultiply(q1.setFromUnitVectors(t2, cel).slerp(new THREE.Quaternion(), Math.exp(-dt * 12))); } else { b.o.set(b.v.z / b.r, 0, -b.v.x / b.r); if (b.kula && v > .3 && Math.random() < dt * 14) slad(b.p.x, b.p.z, b.v.x, b.v.z, .07, .10, .35, 2); }
      if (v < .05 && b.t > .25 && (!b.pret || b.t > 1.5)) { b.sp = true; b.v.set(0, 0, 0); b.o.set(0, 0, 0); }
    } obrot(b, dt); if (b.w) b.w.matrixWorldNeedsUpdate = true; else o.setMatrixAt(b.i, m4.compose(b.p, b.q, t1.copy(b.s).multiplyScalar(b.r)));
  }
  if (ruch) { o.instanceMatrix.needsUpdate = true; cienie(); } BAL.spi = !ruch; return ped;
}
export const T_ = { B, czesci, get g() { return grupa; } };
