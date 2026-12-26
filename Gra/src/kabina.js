// Wnętrze jadącego Fiata: fotele, kanapa, deska, kierownica i boczki liczone z zaokrąglonych brył; za kierownicą pan z Pan/ (dane/pan.glb).
import * as THREE from 'three';
import { mat, cam, U } from './scena.js';
import { model, szkielet } from './pan.js';
import * as KS from './kabina_sh.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, gl3 = (t) => { t = lim(t); return t * t * (3 - 2 * t); }, wyg = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt)), rr = (a, b) => a + Math.random() * (b - a), DEG = Math.PI / 180;
// ---------------------------------------------------------------- bryły
const SDF = [], q0 = V();
/** Zaokrąglona bryła: c środek, h połowy wymiarów, r promień, k pochylenie wokół x [stopnie], wyp(p, n) wybrzuszenie [m], n gęstość siatki. */
function bryla(B, m, c, h, r, k = 0, wyp = null, n = [14, 14, 14]) {
  const R = new THREE.Matrix4().makeRotationX(k * DEG), C = V(...c), M = R.clone().setPosition(C), I = M.clone().invert(); SDF.push({ I, h: V(h[0] - r, h[1] - r, h[2] - r), r });
  const pkt = (a, s, u, v) => { const p = V(); p.setComponent(a, s * h[a]); p.setComponent((a + 1) % 3, u * h[(a + 1) % 3]); p.setComponent((a + 2) % 3, v * h[(a + 2) % 3]); const q = V(lim(p.x, r - h[0], h[0] - r), lim(p.y, r - h[1], h[1] - r), lim(p.z, r - h[2], h[2] - r)), nn = p.clone().sub(q).normalize(); p.copy(q).addScaledVector(nn, r); if (wyp) p.addScaledVector(nn, wyp(p, nn)); return p; };
  for (let a = 0; a < 3; a++) for (const s of [-1, 1]) {
    const nu = n[(a + 1) % 3], nv = n[(a + 2) % 3], o = B.P.length / 3, f = (i, w) => { const t = i / w * 2 - 1; return Math.sin(t * Math.PI / 2) * .55 + t * .45; }, e = .004;
    for (let j = 0; j <= nv; j++) for (let i = 0; i <= nu; i++) { const u = f(i, nu), v = f(j, nv), p = pkt(a, s, u, v), du = pkt(a, s, Math.min(1, u + e), v).sub(pkt(a, s, Math.max(-1, u - e), v)), dv = pkt(a, s, u, Math.min(1, v + e)).sub(pkt(a, s, u, Math.max(-1, v - e))), no = du.cross(dv).multiplyScalar(s); if (no.lengthSq() < 1e-14) no.copy(p).normalize(); no.normalize(); B.L.push(p.x, p.y, p.z); B.M.push(m, 1); p.applyMatrix4(M); no.applyMatrix4(R); B.P.push(p.x, p.y, p.z); B.N.push(no.x, no.y, no.z); }
    for (let j = 0; j < nv; j++) for (let i = 0; i < nu; i++) { const q = o + j * (nu + 1) + i; s > 0 ? B.I.push(q, q + 1, q + nu + 2, q, q + nu + 2, q + nu + 1) : B.I.push(q, q + nu + 2, q + 1, q, q + nu + 1, q + nu + 2); }
  }
}
function siatka(B, ao) {
  if (ao) for (let i = 0; i < B.P.length; i += 3) { let z = 0; for (let k = 1; k <= 5; k++) { const d = k * .045; q0.set(B.P[i] + B.N[i] * d, B.P[i + 1] + B.N[i + 1] * d, B.P[i + 2] + B.N[i + 2] * d); let s = 9; for (const b of SDF) { const p = t1.copy(q0).applyMatrix4(b.I), x = Math.abs(p.x) - b.h.x, y = Math.abs(p.y) - b.h.y, w = Math.abs(p.z) - b.h.z; s = Math.min(s, Math.hypot(Math.max(x, 0), Math.max(y, 0), Math.max(w, 0)) + Math.min(Math.max(x, y, w), 0) - b.r); } z += Math.max(0, d - s) / d * .5 ** (k - 1) * .5; } B.M[i / 3 * 2 + 1] = lim(1 - 1.05 * z, .12, 1); }
  const g = new THREE.BufferGeometry(); for (const [n, a, k] of [['position', B.P, 3], ['aN', B.N, 3], ['aL', B.L, 3], ['aM', B.M, 2]]) g.setAttribute(n, new THREE.BufferAttribute(new Float32Array(a), k)); g.setIndex(B.I); return g;
}
const nowa = () => ({ P: [], N: [], L: [], M: [], I: [] }), t1 = V(), t2 = V(), t3 = V(), dorzuc = (B, m, g, M = new THREE.Matrix4()) => { const o = B.P.length / 3, p = g.attributes.position, n = g.attributes.normal; for (let i = 0; i < p.count; i++) { t1.fromBufferAttribute(p, i); B.L.push(t1.x, t1.y, t1.z); t1.applyMatrix4(M); t2.fromBufferAttribute(n, i).transformDirection(M); B.P.push(t1.x, t1.y, t1.z); B.N.push(t2.x, t2.y, t2.z); B.M.push(m, 1); } for (const i of g.index.array) B.I.push(o + i); };
const FZ = -.095, KX = -.34, KOLO = V(KX, .885, -.345), OSK = 24 * DEG, RK = .192;       // kierownica: środek, pochylenie, promień
function wnetrze() {
  const B = nowa(), boki = (sr, wys) => (p, n) => (n.y > .3 ? 1 : 0) * (Math.abs(p.x) > sr ? wys * gl3((Math.abs(p.x) - sr) / .03) * (1 - gl3((Math.abs(p.x) - sr - .05) / .03)) : 0);
  for (const x of [KX, -KX]) {
    bryla(B, 0, [x, .405, .02 + FZ], [.250, .100, .265], .055, 6, (p, n) => boki(.165, .020)(p, n) + (n.y > .3 ? .018 * Math.cos(p.x / .165 * 1.4) * Math.cos(p.z / .27 * 1.3) : 0) + (n.z < -.3 ? .012 * Math.cos(p.x / .25 * 1.5) : 0), [26, 12, 20]);   // siedzisko
    bryla(B, 0, [x, .745, .315 + FZ], [.245, .315, .062], .050, 14, (p, n) => { const w = .5 + .5 * Math.abs(n.z); return w * (Math.abs(p.x) > .165 ? .022 * gl3((Math.abs(p.x) - .165) / .03) * (1 - gl3((Math.abs(p.x) - .21) / .035)) * (n.z < -.2 ? 1 : 0) : n.z < -.2 ? .016 * Math.cos(p.x / .165 * 1.4) * (1 + .6 * Math.cos((p.y + .16) * 9)) : .006) - gl3((p.y - .20) / .115) * .012 * w; }, [26, 24, 10]);   // oparcie
    bryla(B, 0, [x, 1.145, .418 + FZ], [.135, .078, .042], .038, 10, (p, n) => .008 * Math.cos(p.x / .135 * 1.3), [16, 12, 8]); for (const s of [-1, 1]) bryla(B, 4, [x + s * .065, 1.060, .402 + FZ], [.006, .055, .006], .0055, 10, null, [3, 2, 3]);   // zagłówek na prętach
    bryla(B, 2, [x, .30, .04 + FZ], [.20, .035, .22], .01, 0, null, [4, 2, 4]); bryla(B, 4, [x + (x < 0 ? -.256 : .256), .505, .235 + FZ], [.006, .045, .032], .006, 14, null, [3, 6, 4]);
  }
  bryla(B, 1, [0, .405, .80], [.625, .105, .235], .060, 5, (p, n) => n.y > .3 ? .020 * Math.cos((Math.abs(p.x) - .315) / .26 * 1.4) * Math.cos(p.z / .24 * 1.3) : 0, [40, 10, 14]); bryla(B, 1, [0, .720, 1.045], [.625, .290, .070], .055, 20, (p, n) => n.z < -.2 ? .020 * Math.cos((Math.abs(p.x) - .315) / .26 * 1.4) : 0, [40, 18, 8]);   // kanapa
  bryla(B, 2, [0, .955, 1.165], [.60, .012, .12], .01, 0, null, [8, 2, 4]);                                             // półka pod tylną szybą
  bryla(B, 9, [0, .235, .10], [.70, .02, 1.05], .012, 0, null, [10, 2, 14]); bryla(B, 9, [0, .285, .0], [.11, .065, .80], .05, 0, null, [8, 6, 8]); bryla(B, 9, [0, .53, -.86], [.72, .34, .03], .02, -12, null, [6, 6, 2]);   // podłoga, tunel, gródź
  bryla(B, 6, [0, .835, -.665], [.675, .085, .150], .040, 0, (p, n) => n.y > .3 ? .010 * Math.cos(p.x * 2.2) : 0, [30, 12, 10]); bryla(B, 6, [KX, .925, -.600], [.180, .040, .095], .030, -8, null, [16, 8, 8]); bryla(B, 7, [KX, .905, -.508], [.145, .021, .006], .005, -8, null, [10, 4, 2]);   // deska, daszek zegarów, zegary
  bryla(B, 2, [.02, .74, -.535], [.135, .045, .03], .012, 0, null, [6, 4, 3]); bryla(B, 4, [.35, .845, -.512], [.045, .010, .006], .005, 0, null, [5, 3, 2]);
  for (const s of [-1, 1]) for (const [z, d] of [[-.24, .415], [.585, .365]]) { bryla(B, 3, [s * .708, .635, z], [.018, .310, d], .014, 0, null, [3, 14, 16]); bryla(B, 2, [s * .672, .735, z + .06], [.028, .020, .125], .018, 0, null, [5, 5, 8]); bryla(B, 4, [s * .682, .60, z - d * .55], [.008, .012, .045], .006, 35, null, [3, 3, 5]); }   // boczki z podłokietnikiem i korbką
  bryla(B, 4, [.0, .44, -.21], [.006, .115, .006], .0055, -14, null, [3, 4, 3]); bryla(B, 2, [.0, .565, -.24], [.021, .027, .021], .020, 0, null, [7, 7, 7]);   // lewarek
  bryla(B, 2, [0, 1.288, -.455], [.105, .030, .012], .010, 12, null, [8, 5, 3]); for (const s of [-1, 1]) bryla(B, 5, [s * .32, 1.322, -.375], [.17, .050, .008], .007, 64, null, [6, 5, 2]);   // lusterko i daszki
  { const g = new THREE.PlaneGeometry(1.10, 1.10, 14, 12); g.rotateX(Math.PI / 2); const p = g.attributes.position; for (let i = 0; i < p.count; i++) { const x = p.getX(i), z = p.getZ(i); p.setXYZ(i, x, 1.396 - .070 * x * x - .055 * (z / .55) ** 2 * (z < 0 ? 1.2 : 1.5), z + .20); } g.computeVertexNormals(); dorzuc(B, 5, g); }   // podsufitka
  const g = siatka(B, true);
  // kierownica osobno, bo się kręci; choinka zapachowa wisi na lusterku i się buja
  const K = nowa(), tor = new THREE.TorusGeometry(RK, .0125, 10, 40), M = new THREE.Matrix4(); dorzuc(K, 2, tor); for (const a of [200, 340]) { const c = new THREE.CylinderGeometry(.009, .013, RK - .03, 8); M.makeRotationZ((a - 90) * DEG).multiply(new THREE.Matrix4().makeTranslation(0, RK / 2 + .01, -.006)); dorzuc(K, 4, c, M); } { const c = new THREE.CylinderGeometry(.050, .058, .032, 24); dorzuc(K, 2, c, M.makeRotationX(Math.PI / 2)); const d = new THREE.CylinderGeometry(.020, .020, .30, 12); dorzuc(K, 2, d, M.makeRotationX(Math.PI / 2).setPosition(0, 0, -.17)); }
  const Z = nowa(), s = new THREE.Shape(); [[-.012, 0], [-.012, .016], [-.036, .016], [-.018, .042], [-.028, .042], [-.012, .066], [-.018, .066], [0, .092]].forEach(([x, y], i) => i ? s.lineTo(x, y) : s.moveTo(x, y)); [[.018, .066], [.012, .066], [.028, .042], [.018, .042], [.036, .016], [.012, .016], [.012, 0]].forEach(([x, y]) => s.lineTo(x, y)); { const e = new THREE.ExtrudeGeometry(s, { depth: .002, bevelEnabled: false }); if (!e.index) e.setIndex([...Array(e.attributes.position.count).keys()]); dorzuc(Z, 8, e, M.makeTranslation(0, -.155, 0)); dorzuc(Z, 2, new THREE.CylinderGeometry(.0009, .0009, .066, 4), M.makeTranslation(0, -.032, 0)); }
  return [g, siatka(K), siatka(Z)];
}
// ---------------------------------------------------------------- kierowca
let SZ = null, grupa = null, kolo = null, szyja = null, zap = null, uW = null, czas = 0; const eu = new THREE.Euler(), qc = new THREE.Quaternion(), HIP = V(KX, .565, .125 + FZ);
export const jasniej = (v) => { uW.uZly.value = v; };   // tylko do podglądu w teście
export const kier = { kat: 0, hy: 0, hp: 0, zly: 0, zlyA: 0, za: 2, py: 0, pp: 0, buj: 0, bujV: 0, px: 0, pv: 0, usta: -1 };
export async function przygotuj(auto) {
  uW = { uAutoI: auto.uAutoI, uCien: auto.uCien, uGrunt: auto.uGrunt, uZly: { value: 0 } }; grupa = new THREE.Group(); grupa.matrixAutoUpdate = false; const [gW, gK, gZ] = wnetrze(), mW = mat(KS.WNE_V, KS.WNE_F, uW, { side: THREE.DoubleSide }), dodaj = (g, m) => { const o = new THREE.Mesh(g, m); o.frustumCulled = false; o.renderOrder = 1; grupa.add(o); return o; }; dodaj(gW, mW); kolo = dodaj(gK, mW); zap = dodaj(gZ, mW); zap.position.set(0, 1.262, -.445); kolo.position.copy(KOLO);
  const M = await model(); SZ = szkielet(M.kos, HIP); for (const c of M.czesci) dodaj(c.g, mat(KS.PAN_V, KS.PAN_F, { ...uW, uKosc: SZ.uKosc, ...c.u }, { side: THREE.DoubleSide, defines: c.wlosy ? { WLOSY: 1 } : {} }));
  { const B = nowa(); bryla(B, 10, [0, 1.435, -.012], [.054, .070, .054], .050, 0, null, [10, 8, 10]); szyja = dodaj(siatka(B), mW); szyja.matrixAutoUpdate = false; }   // pod szalikiem siatka szyi jest wycięta; to wypełnienie widać w szparze po skręcie głowy
  krok(0, null); return grupa;
}
export const zlosc = (t = 2.6) => { kier.zly = Math.max(kier.zly, t); };
/** a: stan auta { v, ham, skret }; macierz auta ustawia grupa.matrix (jazda.js). */
export function krok(dt, a) {
  czas += dt; const ob = SZ.ob, k = kier, sk = a ? lim(a.skret * 5, -1.7, 1.7) : 0; k.kat = wyg(k.kat, sk + (a ? Math.sin(czas * 1.3) * .03 * lim(a.v / 3) : 0), 5, dt); k.zly = Math.max(0, k.zly - dt); k.zlyA = wyg(k.zlyA, k.zly > .35 ? 1 : 0, 7, dt);
  // głowa: patrzy na drogę, zerka na boki i do lusterka, a chłopca z bliska odprowadza wzrokiem
  let y = 0, p = 0; if (a) { t1.copy(cam.position).applyMatrix4(uW.uAutoI.value).sub(t2.set(KX, 1.24, .02 + FZ)); const d = t1.length(), ky = Math.atan2(-t1.x, -t1.z); if ((k.za -= dt) < 0) { k.za = rr(1.2, 4); const q = Math.random(); k.py = q < .5 ? 0 : q < .7 ? -.42 : rr(-.55, .55); k.pp = q > .5 && q < .7 ? .14 : rr(-.06, .03); } y = k.py + k.kat * .16; p = k.pp; if (d < (k.zly > 0 ? 30 : 11) && Math.abs(ky) < 1.9) { y = lim(ky, -1.25, 1.25); p = lim(Math.atan2(t1.y, Math.hypot(t1.x, t1.z)), -.35, .3); } } k.hy = wyg(k.hy, y, 6, dt); k.hp = wyg(k.hp, p, 6, dt);
  const ham = a ? a.ham * lim(a.v / 3) : 0; k.px = wyg(k.px, ham, 5, dt); const od = Math.sin(czas * 1.7) * .5, z = k.zlyA, H = k.hy / DEG, P = k.hp / DEG;
  ob('miednica', 14); ob('kreg1', -1); ob('kreg2', -3 - k.px * 4 - z * 5 + od * .4, H * .08); ob('klatka', -4 - k.px * 4 + od * .5, H * .13); ob('szyja', -2 + P * .35, H * .62); ob('glowa', -3 + P * .6 - k.px * 3, H * .17, -H * .04); ob('zuchwa', k.usta >= 0 ? -15 * k.usta : -z * (5 + 4 * Math.sin(czas * 13)));
  ob('bark_l', 0, 6, 8); ob('bark_p', 0, -6, -8); for (const s of ['l', 'p']) { const g = s === 'l' ? -1 : 1; ob('udo_' + s, 68, g * -2, g * 4); ob('podudzie_' + s, -52 + (s === 'p' ? 6 : 0)); ob('stopa_' + s, 6); ob('palce_stopy_' + s); }
  SZ.korpus();
  // ręce na kierownicy: chwyt jedzie z obręczą, a w złości prawa wygraża pięścią
  const nW = V(0, Math.sin(OSK), Math.cos(OSK)), gW = V(0, Math.cos(OSK), -Math.sin(OSK)); kolo.quaternion.setFromEuler(eu.set(-OSK, 0, 0, 'XYZ')).multiply(qc.setFromAxisAngle(t1.set(0, 0, 1), k.kat)); kolo.updateMatrix();
  for (const i of [0, 1]) { const al = (i ? 38 : 142) * DEG + lim(k.kat, -.5, .5), ra = V(Math.cos(al), 0, 0).addScaledVector(gW, Math.sin(al)), st = V(-Math.sin(al), 0, 0).addScaledVector(gW, Math.cos(al)).multiplyScalar(i ? 1 : -1), G = KOLO.clone().addScaledVector(ra, RK), pal = st.clone().multiplyScalar(.35).addScaledVector(nW, -.8).addScaledVector(ra, .12).normalize(), dl = ra.clone().multiplyScalar(-.9).addScaledVector(nW, -.25); dl.addScaledVector(pal, -dl.dot(pal)).normalize(); let W = G.clone().addScaledVector(pal, -.072).addScaledVector(dl, -.036), zg = .95; const lok = V(i ? .55 : -.55, -1, .1);
    if (i && z > .01) { const m = Math.sin(czas * 15) * z; W.lerp(t1.set(KX + .27 + .01 * m, 1.075 + .028 * m, -.255 - .035 * m), z); pal.lerp(t2.set(-.10, .96, -.12 - .22 * m), z).normalize(); dl.lerp(t3.set(-.75, .1, .55), z); dl.addScaledVector(pal, -dl.dot(pal)).normalize(); zg = mix(zg, 1.36, z); }
    SZ.reka(i, W, pal, dl, zg, lok); }
  szyja.matrix.copy(SZ.M4[SZ.idx.szyja]); SZ.zapisz();
  if (a) { k.bujV += (-k.buj * 60 - k.bujV * 1.6 + (a.dv || 0) * 5 - a.skret * a.v * 2) * dt; k.buj = lim(k.buj + k.bujV * dt, -.9, .9); zap.rotation.set(k.buj * .8, czas * .7 % 6.283 + k.buj, k.buj * .4); }
}
