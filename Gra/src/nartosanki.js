// Nartosanki: czerwony skibob z kierownicą zamiast sanek (model Nartosanki/). Siedzi w grupie sanek, więc ciągnięcie, jazda, upadek i cień liczą się tak samo.
// Kierownica, kolumna i przednia narta to część skrętna: obraca ją NAR_V w shadery_gry.js, a obroc() liczy ten sam obrót dla dłoni i sznurka.
import * as THREE from 'three';
import * as SG from './shadery_gry.js';
import { mat, obraz, U } from './scena.js';
import { czytaj } from './glb.js';
import { sanie, CHWYT } from './aktorzy.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), mix = (a, b, t) => a + (b - a) * t;
/** jest: wybrane nartosanki; kat: skręt kierownicy w radianach (dodatni w lewo); WYZ: o ile wyżej niż na sankach siedzi chłopiec */
export const NB = { jest: false, kat: 0 }, WYZ = .085;
// oś kolumny, środek chwytu, pedał i koniec przedniej narty, w układzie sanek (skala i przesunięcie z Nartosanki/eksport_gry.py)
const OP = V(0, .157, -.193), OD = V(0, .9375, .348).normalize(), RACZ = V(.196, .483, -.189), CZUB = V(0, .117, -.580), PALAK = V(0, .440, -.172);
const uKier = { value: 0 }; let siatka = null;
export async function przygotuj() {
  const G = czytaj('n-glb'), p = G.J.meshes[0].primitives[0], g = new THREE.BufferGeometry(); for (const [n, i] of [['position', p.attributes.POSITION], ['aN', p.attributes.NORMAL], ['uv', p.attributes.TEXCOORD_0]]) { const c = G.acc(i); g.setAttribute(n, new THREE.BufferAttribute(c.a, c.k, c.norm)); } g.setIndex(new THREE.BufferAttribute(G.acc(p.indices).a, 1));
  siatka = new THREE.Mesh(g, mat(SG.NAR_V, SG.NAR_F, { uKier, uOP: { value: OP }, uOD: { value: OD }, uT: { value: await obraz('u-nar_kolor') }, uD: { value: await obraz('u-nar_dane') } }, { side: THREE.DoubleSide })); siatka.frustumCulled = false; siatka.renderOrder = -3; siatka.visible = false; sanie.add(siatka);
}
/** Wołane po ustaw() z jabluszko.js, które wcześniej pokazuje sanki. */
export function ustaw(j) { NB.jest = !!j; siatka.visible = NB.jest; skrec(0); if (!j) return; sanie.children.find((o) => o.isMesh && o !== siatka).visible = false; U.uJab.value = 2; document.documentElement.classList.add('jab'); }
export const skrec = (a) => { NB.kat = uKier.value = a; };
export const obroc = (v) => v.sub(OP).applyAxisAngle(OD, NB.kat).add(OP);
/** Końce sznurka: przywiązany do czuba przedniej narty, a w czasie jazdy zarzucony na kolumnę kierownicy; s = strona -1 albo 1 */
export const czub = (s, o) => obroc(o.copy(CZUB).setX(s * .012)), palak = (s, o) => obroc(o.copy(PALAK).setX(s * .016));
// dłoń na uchwycie, w układzie sanek: sg = strona, c = 0..1 skręt w tę stronę, drg = drgania, b i q = wynik
const ha = V(), lok = V(), x = V(), y = V(), z = V(), p1 = V(), M = new THREE.Matrix4();
export function dlon(sg, c, drg, b, q) {
  obroc(ha.copy(RACZ).setX(sg * RACZ.x)); ha.y += drg; lok.set(sg * mix(.205, .235, c), mix(.590, .620, c), .22); z.copy(lok).sub(ha).normalize(); y.set(0, 1, -.42); x.crossVectors(y, z).normalize(); y.crossVectors(z, x); q.setFromRotationMatrix(M.makeBasis(x, y, z)); b.copy(ha).sub(p1.copy(CHWYT[0]).applyQuaternion(q));
}
