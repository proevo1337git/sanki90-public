// Jabłuszko: plastikowy ślizg zamiast sanek (model Jabluszko/). Siedzi w grupie sanek, więc jazda, upadek i cień liczą się tak samo.
// Nie ma sznurka: chłopiec niesie je w prawej ręce, a na czas śnieżki wsuwa pod lewą pachę.
import * as THREE from 'three';
import * as SG from './shadery_gry.js';
import { mat, obraz, U } from './scena.js';
import { czytaj } from './glb.js';
import { sanie, LINA, CHWYT } from './aktorzy.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), Q = () => new THREE.Quaternion(), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, gl3 = (t) => { t = lim(t); return t * t * (3 - 2 * t); };
/** jest: wybrane jabłuszko; w: 1 = w ręce, 0 = leży na śniegu; NIZ: o ile niżej niż na sankach siedzi chłopiec */
export const JB = { jest: false, w: 1, gnij: 0 }, NIZ = .22, SRODEK = V(0, .046, .16);
const uGnij = { value: 0 }; let siatka = null;
export async function przygotuj() {
  const G = czytaj('j-glb'), p = G.J.meshes[0].primitives[0], g = new THREE.BufferGeometry(); for (const [n, i] of [['position', p.attributes.POSITION], ['normal', p.attributes.NORMAL], ['uv', p.attributes.TEXCOORD_0]]) { const c = G.acc(i); g.setAttribute(n, new THREE.BufferAttribute(c.a, c.k, c.norm)); } g.setIndex(new THREE.BufferAttribute(G.acc(p.indices).a, 1));
  siatka = new THREE.Mesh(g, mat(SG.JAB_V, SG.JAB_F, { uGnij, uT: { value: await obraz('u-jab_kolor') }, uD: { value: await obraz('u-jab_dane') } }, { side: THREE.DoubleSide })); siatka.frustumCulled = false; siatka.renderOrder = -3; siatka.position.copy(SRODEK); siatka.visible = false; sanie.add(siatka);
}
export function ustaw(j) { JB.jest = !!j; JB.w = 1; const s = sanie.children.find((o) => o.isMesh && o !== siatka); s.visible = !j; siatka.visible = !!j; LINA.o.visible = !j; U.uJab.value = j ? 1 : 0; document.documentElement.classList.toggle('jab', !!j); }
/** Uchwyt wygina się do góry, gdy chłopiec za niego ciągnie. */
export const gnij = (a) => { JB.gnij = uGnij.value = a; };
// środek zewnętrznej belki uchwytu względem środka misy, z tym samym wygięciem co w JAB_V
const BELKA = V(0, .016, -.325), OS = -.155;
export const belka = (a, out) => { const y = BELKA.y, z = BELKA.z - OS, c = Math.cos(a), s = Math.sin(a); return out.set(0, y * c - z * s, OS + y * s + z * c); };
const x = V(), y = V(), z = V(), p1 = V(), p2 = V(), q1 = Q(), q2 = Q(), M = new THREE.Matrix4(), DOL = V(0, -1, 0);
const zawies = (os, dol, chwyt, a, P, q) => { x.copy(os); z.copy(dol).addScaledVector(x, -dol.dot(x)).normalize(); y.crossVectors(z, x); q.setFromRotationMatrix(M.makeBasis(x, y, z)); P.copy(chwyt).sub(belka(a, p1).add(SRODEK).applyQuaternion(q)); };
/** Pozycja niesionego jabłuszka. R: prawa dłoń, hust: wychylenie, pacha: 0..1 pod lewą pachą, kp i ry: oczy i kierunek, zp i zq: gdzie leży na śniegu */
export function niesione(R, hust, pacha, kp, ry, zp, zq) {
  gnij(0); q1.copy(R.g.quaternion); x.set(1, 0, 0).applyQuaternion(q1); p2.copy(CHWYT[0]).applyMatrix4(R.g.matrixWorld); const os = x.clone().setY(x.y * .35).normalize(), dol = DOL.clone().addScaledVector(p1.set(-Math.sin(ry), 0, -Math.cos(ry)), hust); zawies(os, dol, p2, 0, sanie.position, sanie.quaternion);
  if (pacha > 0) { const c = Math.cos(ry), s = Math.sin(ry), P = V(); p2.set(kp.x - .27 * c - .06 * s, kp.y - .34, kp.z + .27 * s - .06 * c); zawies(V(-s, 0, -c), V(-.10 * c, -1, .10 * s), p2, 0, P, q2); sanie.position.lerp(P, pacha); sanie.quaternion.slerp(q2, pacha); }
  if (JB.w < 1) { const f = gl3(JB.w); sanie.position.lerpVectors(zp, p2.copy(sanie.position), f); sanie.position.y += Math.sin(f * Math.PI) * .05; sanie.quaternion.copy(q2.copy(zq).slerp(sanie.quaternion, f)); }
}
// dłoń na uchwycie, w układzie sanek: sg = strona, c = 0..1 skręt w tę stronę (łokieć idzie w bok razem z ciałem), b i q = wynik
const ha = V(), lok = V();
export function dlon(sg, c, drg, b, q) {
  belka(JB.gnij, ha).add(SRODEK); ha.x = sg * .046; ha.y += .010 + drg; lok.set(sg * mix(.14, .17, c), mix(.35, .34, c), .24); z.copy(lok).sub(ha).normalize(); y.set(sg * .10, 1, -.55); x.crossVectors(y, z).normalize(); y.crossVectors(z, x); q.setFromRotationMatrix(M.makeBasis(x, y, z)); b.copy(ha).sub(p1.copy(CHWYT[0]).applyQuaternion(q));
}
