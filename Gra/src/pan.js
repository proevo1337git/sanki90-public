// Pan z osiedla (dane/pan.glb): siatka, tekstury i szkielet wspólne dla kierowcy (kabina.js) i spacerowicza (spacer.js).
import * as THREE from 'three';
import { czytaj } from './glb.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), DEG = Math.PI / 180, bz = new THREE.Matrix4();
let mod = null;
/** { kos, czesci: [{ g, wlosy, u: { uT, uNm, uSz } }] }; wczytuje się raz. */
export async function model() {
  if (mod) return mod; const G = czytaj('k-glb'), czesci = [];
  for (const m of G.J.meshes) for (const p of m.primitives) {
    const A = p.attributes, g = new THREE.BufferGeometry(), q = G.J.materials[p.material], r = q.pbrMetallicRoughness, w = q.alphaMode === 'MASK';
    for (const [n, a] of [['position', 'POSITION'], ['aN', 'NORMAL'], ['aU', 'TEXCOORD_0'], ['aI', 'JOINTS_0'], ['aW', 'WEIGHTS_0']]) { const c = G.acc(A[a]); if (n === 'position') for (let i = 0; i < c.a.length; i += 3) if (Math.hypot(c.a[i] - .002, c.a[i + 1] - 1.426, c.a[i + 2] + .043) < .002) { c.a[i + 1] = 1.40; c.a[i + 2] = .03; }   // podszewka kurtki pod szyją: po skręcie głowy wychodziła przy szczęce
      g.setAttribute(n, new THREE.BufferAttribute(c.a, c.k, c.norm)); }
    g.setIndex(new THREE.BufferAttribute(G.acc(p.indices).a, 1)); czesci.push({ g, wlosy: w, u: { uT: { value: await G.tex(r.baseColorTexture.index) }, uNm: { value: w ? null : await G.tex(q.normalTexture.index) }, uSz: { value: w ? null : await G.tex(r.metallicRoughnessTexture.index) } } });
  }
  return mod = { kos: G.kosci, czesci };
}
/** Obrót, w którym y idzie wzdłuż os, a z w stronę bok. */
export const baza = (os, bok) => { const y = os.clone().normalize(), z = bok.clone().addScaledVector(y, -bok.dot(y)).normalize(), x = V().crossVectors(y, z); return new THREE.Quaternion().setFromRotationMatrix(bz.makeBasis(x, y, z)); };
/** Osobna poza na wspólnej siatce. hip: gdzie jest miednica w układzie postaci. */
export function szkielet(kos, hip) {
  const { idx, stawy, rodzice, kolej, nazwy } = kos, M4 = nazwy.map(() => new THREE.Matrix4()), OB = nazwy.map(() => [0, 0, 0]), uKosc = { value: new Float32Array(nazwy.length * 12) }, eu = new THREE.Euler(), m1 = new THREE.Matrix4(), m2 = new THREE.Matrix4(), qa = new THREE.Quaternion(), qb = new THREE.Quaternion(), t3 = V(), PRZ = V(0, 0, -1);
  // ułożenie w spoczynku: kierunki kości, wygięcie łokcia i kolana, palce i wnętrze dłoni (palce modelu zginają się wokół osi z)
  const P = (n) => stawy[idx[n]], RECE = ['l', 'p'].map((s, i) => { const S = P('ramie_' + s), E = P('przedramie_' + s), H = P('dlon_' + s), os = H.clone().sub(S).normalize(), bok = E.clone().sub(S); bok.addScaledVector(os, -bok.dot(os)); const pal = P('palce1_' + s).clone().sub(H).normalize(), osP = V(0, 0, i ? -1 : 1), dl = V().crossVectors(osP, pal).normalize(); return { s, S, E, H, a: E.distanceTo(S), b: H.distanceTo(E), qA: baza(E.clone().sub(S), bok).invert(), qB: baza(H.clone().sub(E), bok).invert(), qD: baza(pal, dl).invert(), osP, pal, dl, osK: P('kciuk2_' + s).clone().sub(P('kciuk1_' + s)).cross(pal).normalize(), osZ: P('kciuk2_' + s).clone().sub(P('kciuk1_' + s)).cross(dl).normalize() }; });
  const NOGI = ['l', 'p'].map((s) => { const S = P('udo_' + s), E = P('podudzie_' + s), H = P('stopa_' + s); return { s, S, E, H, a: E.distanceTo(S), b: H.distanceTo(E), qA: baza(E.clone().sub(S), PRZ).invert(), qB: baza(H.clone().sub(E), PRZ).invert() }; });
  const kosc = (i) => { const r = rodzice[i], S = stawy[i], o = OB[i]; m1.makeRotationFromEuler(eu.set(o[0], o[1], o[2], 'YXZ')); m2.makeTranslation(-S.x, -S.y, -S.z); M4[i].makeTranslation(S.x, S.y, S.z).multiply(m1).multiply(m2); if (r >= 0) M4[i].premultiply(M4[r]); else M4[i].premultiply(m2.makeTranslation(hip.x - S.x, hip.y - S.y, hip.z - S.z)); };
  const wstaw = (n, q, staw, cel) => { const i = idx[n]; M4[i].makeRotationFromQuaternion(q); M4[i].setPosition(t3.copy(staw).applyQuaternion(q).negate().add(cel)); };
  const zgiecie = (S, W, a, b, lok) => { const d = W.clone().sub(S), L = Math.min(d.length(), (a + b) * .998); d.normalize(); const c = (a * a + L * L - b * b) / (2 * a * L), po = lok.clone().addScaledVector(d, -lok.dot(d)).normalize(), E = S.clone().addScaledVector(d, a * c).addScaledVector(po, a * Math.sqrt(Math.max(0, 1 - c * c))); return [po, E, S.clone().addScaledVector(d, L)]; };
  const wzgl = (n, r, os, k) => { const j = idx[n], p = stawy[j]; qb.setFromAxisAngle(os, k); m1.makeRotationFromQuaternion(qb); m2.makeTranslation(-p.x, -p.y, -p.z); M4[j].makeTranslation(p.x, p.y, p.z).multiply(m1).multiply(m2).premultiply(M4[idx[r]]); };
  const OX = V(1, 0, 0), RUCH = /ramie|dlon|kciuk|palce\d/, NOG = /udo|podudzie|stop/;
  return {
    M4, idx, uKosc, hip, RECE, NOGI, ob: (n, x = 0, y = 0, z = 0) => { const o = OB[idx[n]]; o[0] = x * DEG; o[1] = y * DEG; o[2] = z * DEG; },
    /** Tułów i głowa z kątów; nogi też, chyba że liczy je noga(). */
    korpus(bezNog) { for (const i of kolej) if (!RUCH.test(nazwy[i]) && !(bezNog && NOG.test(nazwy[i]))) kosc(i); },
    /** Ręka i: nadgarstek w punkcie W, palce w stronę pal, wnętrze dłoni w stronę dl, zgięcie palców zg; łokieć w stronę lok; kc przytula kciuk do palców, a ujemne zamyka go na pięści. */
    reka(i, W, pal, dl, zg, lok, kc = 0) {
      const R = RECE[i], S = R.S.clone().applyMatrix4(M4[idx['bark_' + R.s]]), [po, E, H] = zgiecie(S, W, R.a, R.b, lok);
      wstaw('ramie_' + R.s, qa.copy(baza(E.clone().sub(S), po)).multiply(R.qA), R.S, S); wstaw('przedramie_' + R.s, qa.copy(baza(H.clone().sub(E), po)).multiply(R.qB), R.E, E); wstaw('dlon_' + R.s, qa.copy(baza(pal, dl)).multiply(R.qD), R.H, H);
      for (const n of ['kciuk1', 'kciuk2']) M4[idx[n + '_' + R.s]].copy(M4[idx['dlon_' + R.s]]); if (kc) { const o = kc > 0 ? R.osK : R.osZ, k = Math.abs(kc); wzgl('kciuk1_' + R.s, 'dlon_' + R.s, o, k); wzgl('kciuk2_' + R.s, 'kciuk1_' + R.s, o, k * .8); } wzgl('palce1_' + R.s, 'dlon_' + R.s, R.osP, zg); wzgl('palce2_' + R.s, 'palce1_' + R.s, R.osP, zg * 1.2);
    },
    /** Noga i: kostka w punkcie A, stopa skręcona o ky i pochylona o fi (czubek w górę dodatnio), palce stopy odgięte o pal. */
    noga(i, A, ky, fi, pal) {
      const R = NOGI[i], S = R.S.clone().applyMatrix4(M4[idx.miednica]), [po, E, H] = zgiecie(S, A, R.a, R.b, V(-Math.sin(ky), 0, -Math.cos(ky)));
      wstaw('udo_' + R.s, qa.copy(baza(E.clone().sub(S), po)).multiply(R.qA), R.S, S); wstaw('podudzie_' + R.s, qa.copy(baza(H.clone().sub(E), po)).multiply(R.qB), R.E, E); wstaw('stopa_' + R.s, qa.setFromEuler(eu.set(fi, ky, 0, 'YXZ')), R.H, H); wzgl('palce_stopy_' + R.s, 'stopa_' + R.s, OX, pal);
    },
    zapisz() { const D = uKosc.value; M4.forEach((m, i) => { const e = m.elements; for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) D[i * 12 + r * 4 + c] = e[c * 4 + r]; }); },
  };
}
