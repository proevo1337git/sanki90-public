// Obiekty ruchome: dłonie, sanie, nogi, lina, ślady na śniegu, cząstki
import * as THREE from 'three';
import * as SG from './shadery_gry.js';
import { scene, fx, inst, mat, raw, U, H, POD, gl, obraz, rozpakuj, wys, V3 } from './scena.js';
import { DOTYK } from './dotyk.js';

// o ile metrów koniec rękawa ucieka za plecy: na sankach ręce są daleko od tułowia i ucięty rękaw wchodziłby w kadr
export const REK = { value: 0 };
export const sanie = new THREE.Group(), nogi = new THREE.Group(), rece = [], NAW = { d: null, u: null }; const v = () => new THREE.Vector3();
export const WEZLY = [V3([-.146, .172, -.578]), V3([.078, .165, -.572])], CHWYT = [V3([.003, .0003, -.047]), V3([.003, -.009, -.045])];
const uv4 = (m) => new THREE.Vector4(m.lo[0], m.lo[1], m.hi[0], m.hi[1]);

export async function wczytaj() {
  const { M, B } = await rozpakuj('g-json', 'g-bin'), F = M.bufory, T = {}; for (const n of ['sanie_kolor', 'sanie_normal', 'sanie_ao', 'dzianina', 'rekaw_lewy', 'rekaw_prawy', 'szwy']) T[n] = await obraz('u-' + n); for (const n of ['dzianina']) { T[n].wrapS = T[n].wrapT = THREE.RepeatWrapping; T[n].needsUpdate = true; }
  NAW.d = DRUGA ? H.nh : B.nawierzchnia; NAW.u = new Uint8Array(680 * 680);
  const at = (n, k, norm = true) => { let a = B[n]; if (a instanceof Uint16Array && k === 3) { const o = new Uint16Array(a.length / 3 * 4); for (let i = 0, j = 0; i < a.length; i += 3, j += 4) { o[j] = a[i]; o[j + 1] = a[i + 1]; o[j + 2] = a[i + 2]; } a = o; k = 4; } return new THREE.BufferAttribute(a, k, norm); };
  const poz = (n, u, i = 0) => { u['uL' + i] = { value: V3(F[n].lo) }; u['uH' + i] = { value: V3(F[n].hi) }; };
  const dwu = { side: THREE.DoubleSide }, siatka = (g, m, r, ord = 3) => { const o = new THREE.Mesh(g, m); o.frustumCulled = false; o.renderOrder = -ord; r.add(o); return o; };
  // dłonie: jedna geometria, prawa to odbicie
  // rękawiczka i meszek mają szkielet palców (szkieletuj), rękaw i ściągacz są sztywne
  const geo = {}, uni = {}; for (const e of ['rekawiczka', 'sciagacz', 'rekaw']) { const g = geo[e] = new THREE.BufferGeometry(), u = uni[e] = {}; g.setAttribute('aU', at(e + '_uv', 2)); u.uLU = { value: uv4(F[e + '_uv']) }; g.setIndex(new THREE.BufferAttribute(B[e + '_t'], 1)); if (e !== 'rekawiczka') { g.setAttribute('p0', at(e + '_p0', 3)); g.setAttribute('n0', at(e + '_n0', 4)); poz(e + '_p0', u, 0); g.setAttribute('position', g.getAttribute('p0')); } }
  { const a = B.rekawiczka_p2, m = F.rekawiczka_p2; szkieletuj(geo.rekawiczka, uni.rekawiczka, a.length / 3, 1, 1, (i, j, c) => m.lo[c] + a[i * 3 + c] / 65535 * (m.hi[c] - m.lo[c]), [B.rekawiczka_n0, B.rekawiczka_n1, B.rekawiczka_n2]); }
  const mg = new THREE.BufferGeometry(), mu = {}, nh = B.meszek_uv.length / 2; { const a = B.meszek_p2, m = F.meszek_p2; szkieletuj(mg, mu, nh, 3, 2, (i, j, c) => { const q = j * 3 + c; return m.lo[q] + a[i * 9 + q] / 65535 * (m.hi[q] - m.lo[q]); }); }
  { const u = new Uint16Array(nh * 12), s = new Float32Array(nh * 6), I = new Uint32Array(nh * 12); for (let k = 0; k < nh; k++) { for (let j = 0; j < 6; j++) { u[(k * 6 + j) * 2] = B.meszek_uv[k * 2]; u[(k * 6 + j) * 2 + 1] = B.meszek_uv[k * 2 + 1]; s[k * 6 + j] = (j & 1 ? 1 : -1) * (j < 4 ? 1 : .35); } I.set([0, 1, 3, 0, 3, 2, 2, 3, 5, 2, 5, 4].map((q) => q + k * 6), k * 12); } mg.setAttribute('aU', new THREE.BufferAttribute(u, 2, true)); mg.setAttribute('aS', new THREE.BufferAttribute(s, 1)); mg.setIndex(new THREE.BufferAttribute(I, 1)); mu.uLU = { value: uv4(F.meszek_uv) }; }
  for (const s of [1, -1]) {
    const gr = new THREE.Group(), uKosc = { value: new Float32Array(16 * 12) }, uZg = { value: new Float32Array(16) }, PAL = { defines: { PALCE: 1 } }; siatka(geo.rekawiczka, mat(SG.POZA_V, SG.WELNA_F, { ...uni.rekawiczka, uKosc, uZg, uK: { value: T.dzianina } }, { ...dwu, ...PAL }), gr); siatka(geo.sciagacz, mat(SG.POZA_V, SG.NYLON_F, { ...uni.sciagacz, uRek: REK, uKol: { value: V3([.006, .224, .156]) }, uT: { value: null }, uSz: { value: null }, uTx: { value: 0 }, uSnieg: { value: .15 } }, dwu), gr);
    siatka(geo.rekaw, mat(SG.POZA_V, SG.NYLON_F, { ...uni.rekaw, uRek: REK, uKol: { value: V3([1, 1, 1]) }, uT: { value: s > 0 ? T.rekaw_lewy : T.rekaw_prawy }, uSz: { value: T.szwy }, uTx: { value: 1 }, uSnieg: { value: .5 } }, dwu), gr); siatka(mg, mat(SG.MESZEK_V, SG.MESZEK_F, { ...mu, uKosc, uSrod: { value: V3([0, 0, -.04]) } }, { side: THREE.DoubleSide, alphaToCoverage: true, ...PAL }), gr, 2);
    const z = new THREE.Group(); gr.scale.x = s; z.add(gr); scene.add(z); const R = { g: z, s, uKosc, uZg, kosci: nowaDlon(), st: stanDloni() }; palceDoKarty(R); rece.push(R);
  }
  // sanie i nogi
  const uSiedzi = { value: 0 }, uOb = { value: new THREE.Matrix3() }; { const g = new THREE.BufferGeometry(), u = { uOb, uSiedzi, uT: { value: T.sanie_kolor }, uNm: { value: T.sanie_normal }, uAo: { value: T.sanie_ao }, uLU: { value: uv4(F.sanie_uv) } }; poz('sanie_p', u); g.setAttribute('p0', at('sanie_p', 3)); g.setAttribute('position', g.getAttribute('p0')); g.setAttribute('n0', at('sanie_n', 4)); g.setAttribute('aU', at('sanie_uv', 2)); g.setIndex(new THREE.BufferAttribute(B.sanie_t, 1)); siatka(g, mat(SG.PROSTY_V, SG.DREWNO_F, u, dwu), sanie); scene.add(sanie); sanie.userData = { uOb, uSiedzi }; }
  for (const s of [1, -1]) { const gr = new THREE.Group(), uN = KOSCI[s > 0 ? 1 : 0]; gr.scale.x = s; for (const e of ['nogawka', 'but']) { const g = new THREE.BufferGeometry(), u = { ...uN, uKol: { value: V3([.030, .036, .085]) }, uT: { value: null }, uSz: { value: null }, uTx: { value: 0 }, uSnieg: { value: e === 'but' ? 1.05 : .8 }, uLU: { value: e === 'but' ? new THREE.Vector4() : uv4(F.nogawka_uv) } }; poz(e + '_p', u); g.setAttribute('p0', at(e + '_p', 3)); g.setAttribute('position', g.getAttribute('p0')); g.setAttribute('n0', at(e + '_n', 4)); if (e === 'but') g.setAttribute('aC', at('but_c', 4)); else g.setAttribute('aU', at('nogawka_uv', 2)); g.setIndex(new THREE.BufferAttribute(B[e + '_t'], 1)); siatka(g, mat(SG.NOGA_V, SG.NYLON_F, u, { ...dwu, defines: e === 'but' ? { KOLOR: 1 } : {} }), gr); } nogi.add(gr); }
  sanie.add(nogi); noga(0, SPOCZ); noga(1, SPOCZ); lina(); slady(); czastki();
}

// ---------------------------------------------------------------- palce: ten sam szkielet co w Blenderze (Dlonie/buduj_dlonie.py), jednostki mm, układ gry: x kciuk, y grzbiet, -z palce
const RK = (p) => [p[0], p[2], -p[1]], PALCE = [[[25, 50, 1], [31.5, 70, 2], [36.5, 86, .5], [41, 100, -3]], [[8.5, 53, 2], [12, 77, 3], [15, 96, 1.5], [17.5, 112, -2.5]], [[-9, 51, 2], [-8, 73, 3], [-7, 91, 1], [-6, 106, -3]], [[-26, 45, 0], [-28, 63, 1], [-29.5, 78, -.5], [-30.5, 91, -4]], [[15, 5, -5], [36, 24, -6], [49, 36.5, -6], [61.5, 48, -6]]].map((l) => l.map(RK)), GRUB = [[10, 9.5, 9, 8.7], [10, 9.6, 9.1, 8.8], [9.8, 9.4, 9, 8.7], [9.4, 8.9, 8.6, 8.3], [15, 11.6, 10.4, 9.4]];
// trzy wzorce: 0 dłoń otwarta (z niej odtwarzany jest spoczynek, nie zmieniać), 1 pięść na sznurku, 2 mocny chwyt; zgięcia stawów w stopniach, rozstaw, kierunki członów kciuka
const WZ = [{ x: 24, y: 6, p: [[12, 14, 8], [8, 12, 8], [11, 14, 9], [16, 16, 10]], s: [-5, -1, 3, 9], k: [[.80, .60, .02], [.74, .66, -.05], [.70, .70, -.12]] }, { x: 16, y: 0, p: [[70, 88, 52], [74, 90, 54], [78, 90, 54], [80, 88, 52]], s: [-3, 0, 3, 6], k: [[.46, .40, -.79], [-.12, .64, -.76], [-.88, .26, -.40]] }, { x: 2, y: 0, p: [[78, 94, 58], [81, 95, 60], [84, 95, 60], [86, 92, 58]], s: [-3, 0, 3, 7], k: [[.42, .42, -.80], [-.18, .64, -.75], [-.92, .20, -.34]] }].map((w) => ({ ...w, k: w.k.map(RK).map((a) => { const l = Math.hypot(...a); return a.map((q) => q / l); }) }));
// macierze 3×4 wierszami: 0 dłoń, 1+3p+j człon j palca p (4 = kciuk); 16 = przedramię (bez ruchu)
const mn = (A, B, o) => { for (let r = 0; r < 3; r++) for (let c = 0; c < 4; c++) o[r * 4 + c] = A[r * 4] * B[c] + A[r * 4 + 1] * B[4 + c] + A[r * 4 + 2] * B[8 + c] + (c === 3 ? A[r * 4 + 3] : 0); return o; };
const wokol = (R, h, o) => { for (let r = 0; r < 3; r++) { o[r * 4] = R[r * 3]; o[r * 4 + 1] = R[r * 3 + 1]; o[r * 4 + 2] = R[r * 3 + 2]; o[r * 4 + 3] = h[r] - R[r * 3] * h[0] - R[r * 3 + 1] * h[1] - R[r * 3 + 2] * h[2]; } return o; };
const obrYX = (ry, rx, o) => { const a = Math.cos(ry), b = Math.sin(ry), c = Math.cos(rx), d = Math.sin(rx); o[0] = a; o[1] = b * d; o[2] = b * c; o[3] = 0; o[4] = c; o[5] = -d; o[6] = -b; o[7] = a * d; o[8] = a * c; return o; };
const luk = (a, b, o) => { const x = a[1] * b[2] - a[2] * b[1], y = a[2] * b[0] - a[0] * b[2], z = a[0] * b[1] - a[1] * b[0], c = a[0] * b[0] + a[1] * b[1] + a[2] * b[2], k = 1 / (1 + c); o[0] = c + k * x * x; o[1] = k * x * y - z; o[2] = k * x * z + y; o[3] = k * x * y + z; o[4] = c + k * y * y; o[5] = k * y * z - x; o[6] = k * x * z - y; o[7] = k * y * z + x; o[8] = c + k * z * z; return o; };
const tR = new Float64Array(9), tA = new Float64Array(12), tB = new Float64Array(12), tK = [0, 0, 0], RAD = Math.PI / 180, KC0 = (() => { const a = PALCE[4][1], b = PALCE[4][2], l = Math.hypot(b[0] - a[0], b[1] - a[1], b[2] - a[2]); return [0, 1, 2].map((q) => (b[q] - a[q]) / l); })();
/** Pozycja dłoni -> 16 macierzy 3×4 (mm). z = { x, y: nadgarstek °, p[4][3]: zgięcia °, s[4]: rozstaw °, k[3]: kierunki członów kciuka } */
export function kosciDloni(z, M) {
  { const a = Math.cos(z.y * RAD), b = Math.sin(z.y * RAD), c = Math.cos(z.x * RAD), d = Math.sin(z.x * RAD); M[0].set([a, 0, b, 0, d * b, c, -d * a, 0, -c * b, d, c * a, 0]); }
  for (let p = 0; p < 4; p++) for (let j = 0; j < 3; j++) mn(M[j ? 3 * p + j : 0], wokol(obrYX(j ? 0 : z.s[p] * RAD, -z.p[p][j] * RAD, tR), PALCE[p][j], tA), M[1 + 3 * p + j]);
  return kciuk(z.k, M);
}
function kciuk(k, M) {
  let a = KC0; const A = [1, 0, 0, 0, 1, 0, 0, 0, 1], H = [0, 0, 0];                    // kciuk: człony ustawiane kierunkiem, każdy obraca się najkrótszą drogą od poprzedniego
  for (let j = 0; j < 3; j++) {
    const h = PALCE[4][j]; if (!j) H.splice(0, 3, ...h); else { const q = PALCE[4][j - 1], d = [h[0] - q[0], h[1] - q[1], h[2] - q[2]]; for (let r = 0; r < 3; r++) H[r] += A[r * 3] * d[0] + A[r * 3 + 1] * d[1] + A[r * 3 + 2] * d[2]; }
    luk(a, k[j], tR); const B = A.slice(); for (let r = 0; r < 3; r++) for (let c = 0; c < 3; c++) A[r * 3 + c] = tR[r * 3] * B[c] + tR[r * 3 + 1] * B[3 + c] + tR[r * 3 + 2] * B[6 + c]; a = k[j];
    wokol(A, h, tA); for (let r = 0; r < 3; r++) tA[r * 4 + 3] += H[r] - h[r]; mn(M[0], tA, M[13 + j]);
  }
  return M;
}
export const nowaDlon = () => Array.from({ length: 16 }, () => new Float64Array(12));
// wagi kości z położenia w pozie spoczynkowej (te same pola odległości, z których powstała siatka)
const sm = (x, a, b) => { const t = x <= a ? 0 : x >= b ? 1 : (x - a) / (b - a); return t * t * (3 - 2 * t); }, smin = (a, b, k) => { const h = Math.max(k - Math.abs(a - b), 0) / k; return Math.min(a, b) - h * h * k * .25; };
const stozek = (x, y, z, a, b, ra, rb) => { const dx = b[0] - a[0], dy = b[1] - a[1], dz = b[2] - a[2], px = x - a[0], py = y - a[1], pz = z - a[2], h = Math.min(1, Math.max(0, (px * dx + py * dy + pz * dz) / (dx * dx + dy * dy + dz * dz))); return Math.hypot(px - h * dx, py - h * dy, pz - h * dz) - ra - (rb - ra) * h; };
const SROD = [[[13, 6, -1], 13.5], [[5, 6, -1], 13.5], [[-5, 6, -1], 13.5], [[-13, 6, -1], 13]].map(([p, r]) => [RK(p), r]), KLAB = [RK([-20, 14, -5]), RK([-25, 38, -3])], DL = PALCE.map((l) => [0, 1, 2].map((j) => Math.hypot(...[0, 1, 2].map((q) => l[j + 1][q] - l[j][q]))));
const odl = [0, 0, 0, 0, 0], droga = [0, 0, 0, 0, 0];
function wagi(x, y, z, W) {
  for (let p = 0; p < 5; p++) {
    const l = PALCE[p], g = GRUB[p]; let d = 1e9, naj = 1e9, T = 0, s0 = 0; for (let j = 0; j < 3; j++) {
      const c = stozek(x, y, z, l[j], l[j + 1], g[j], g[j + 1]); d = j ? smin(d, c, 2.5) : c;
      const a = l[j], b = l[j + 1], L = DL[p][j], ux = (b[0] - a[0]) / L, uy = (b[1] - a[1]) / L, uz = (b[2] - a[2]) / L, px = x - a[0], py = y - a[1], pz = z - a[2], h = px * ux + py * uy + pz * uz, hc = Math.min(j < 2 ? L : 1e9, Math.max(j ? 0 : -1e9, h)), r = Math.hypot(px - hc * ux, py - hc * uy, pz - hc * uz), pe = Math.hypot(r, j === 2 ? Math.max(h - L, 0) : 0); if (pe < naj - 1e-6) { naj = pe; T = s0 + hc; } s0 += L;
    } odl[p] = d; droga[p] = T;
  }
  let dl = 0, sf = 0; for (let p = 0; p < 4; p++) { const c = stozek(x, y, z, SROD[p][0], PALCE[p][0], SROD[p][1], 11.4); dl = p ? smin(dl, c, 9) : c; } dl = smin(dl, stozek(x, y, z, KLAB[0], KLAB[1], 10.5, 11), 8);
  const m = Math.min(odl[0], odl[1], odl[2], odl[3]), nad = sm(-z, -16, 24), e = [0, 0, 0, 0]; for (let p = 0; p < 4; p++) sf += e[p] = Math.exp((m - odl[p]) / 1.1);
  const kc = nad * sm(droga[4], 0, 24) / (1 + Math.exp(Math.min(30, Math.max(-30, (odl[4] - Math.min(dl, m)) / 2.2)))); let r = 1;
  for (let p = 0; p < 5; p++) { const L = DL[p], T = droga[p], k = p === 4, a = k ? kc : e[p] / sf * sm(T, -4, 17) * (1 - kc), b = sm(T, L[0] - 6, L[0] + (k ? 7 : 6)), c = sm(T, L[0] + L[1] - 5, L[0] + L[1] + 5); W[1 + 3 * p] = a * (1 - b); W[2 + 3 * p] = a * b * (1 - c); W[3 + 3 * p] = a * b * c; r -= a; }
  r = Math.max(0, r); W[0] = r * nad; W[16] = r * (1 - nad); return W;
}
/** Cofa siatkę z pozy otwartej do spoczynku: nieznane położenie i jego wagi zbiegają się w kilku krokach. Zwraca { W, odw } i zapisuje p. */
const tW = new Float64Array(17), tM = new Float64Array(12), tO = new Float64Array(9);
function mieszaj(M, W, o) { o.fill(0); for (let b = 0; b < 16; b++) if (W[b] > 1e-5) for (let c = 0; c < 12; c++) o[c] += W[b] * M[b][c]; o[0] += W[16]; o[5] += W[16]; o[10] += W[16]; return o; }
function odwroc(m, o) { const [a, b, c, , d, e, f, , g, h, i] = m, A = e * i - f * h, B = f * g - d * i, C = d * h - e * g, D = 1 / (a * A + b * B + c * C); o[0] = A * D; o[1] = (c * h - b * i) * D; o[2] = (b * f - c * e) * D; o[3] = B * D; o[4] = (a * i - c * g) * D; o[5] = (c * d - a * f) * D; o[6] = C * D; o[7] = (b * g - a * h) * D; o[8] = (a * e - b * d) * D; return o; }
const wstecz = (p, o) => { const x = p[0] - tM[3], y = p[1] - tM[7], z = p[2] - tM[11]; o[0] = tO[0] * x + tO[1] * y + tO[2] * z; o[1] = tO[3] * x + tO[4] * y + tO[5] * z; o[2] = tO[6] * x + tO[7] * y + tO[8] * z; return o; };
function spoczynek(M, p, o) { let a = p[0], b = p[1], c = p[2]; for (let n = 0; n < 12; n++) { wagi(a, b, c, tW); odwroc(mieszaj(M, tW, tM), tO); wstecz(p, o); const e = Math.abs(o[0] - a) + Math.abs(o[1] - b) + Math.abs(o[2] - c); a = o[0]; b = o[1]; c = o[2]; if (e < .02) break; } return o; }
/** Stan palców -> kości. Skala zgięcia: 0 dłoń otwarta, 1 pięść na sznurku, 2 mocny chwyt, poniżej 0 przeprost.
 *  s = { n: nadgarstek, m[4] kostki, p[4] środkowe stawy, d[4] końcowe, r: rozstaw (1 zwykły), t: kciuk, o: kciuk do opuszek 0..1, os: przesuw po opuszkach, e: odsunięcie kciuka, wx i wy: dodatkowe zgięcie nadgarstka w stopniach (w górę, w lewo) } */
const zg = (c, a, b, d) => c < 0 ? a * (1 + 1.7 * c) : c < 1 ? a + (b - a) * c : b + (d - b) * (c - 1), PZ = { x: 0, y: 0, p: [0, 1, 2, 3].map(() => [0, 0, 0]), s: [0, 0, 0, 0], k: [0, 1, 2].map(() => [0, 0, 0]) }, OPUSZ = [[.51, -.74, -.45], [.14, -.85, -.51], [-.088, -.44, -.90]], PROST = [.25, .30, .12];
const pkt = (M, p, o) => { for (let r = 0; r < 3; r++) o[r] = M[r * 4] * p[0] + M[r * 4 + 1] * p[1] + M[r * 4 + 2] * p[2] + M[r * 4 + 3]; return o; }, KN = Array.from({ length: 5 }, () => Array.from({ length: 4 }, () => [0, 0, 0]));
// odstęp dwóch członów (stożki z grubością palca)
function odstep(a, b, ra, rb, c, d, rc, rd) {
  let A = 0, E = 0, B = 0, C = 0, F = 0; for (let q = 0; q < 3; q++) { const u = b[q] - a[q], w = d[q] - c[q], r = a[q] - c[q]; A += u * u; E += w * w; B += u * w; C += u * r; F += w * r; }
  const D = A * E - B * B, j = (x) => Math.min(1, Math.max(0, x)); let s = D > 1e-6 ? j((B * F - C * E) / D) : 0, t = (B * s + F) / E; if (t < 0) { t = 0; s = j(-C / A); } else if (t > 1) { t = 1; s = j((B - C) / A); }
  let g = 0; for (let q = 0; q < 3; q++) g += (a[q] + (b[q] - a[q]) * s - c[q] - (d[q] - c[q]) * t) ** 2; return Math.sqrt(g) - ra - (rb - ra) * s - rc - (rd - rc) * t;
}
export function ustawDlon(s, M, dt = 0) {
  PZ.x = zg(Math.max(0, s.n), WZ[0].x, WZ[1].x, WZ[2].x); PZ.y = zg(Math.max(0, s.n), WZ[0].y, WZ[1].y, WZ[2].y) + s.wy; PZ.x += s.wx;
  for (let f = 0; f < 4; f++) { [s.m, s.p, s.d].forEach((c, j) => { PZ.p[f][j] = zg(c[f], WZ[0].p[f][j], WZ[1].p[f][j], WZ[2].p[f][j]); }); PZ.s[f] = zg(Math.max(0, s.m[f]), WZ[0].s[f], WZ[1].s[f], WZ[2].s[f]) * s.r; }
  const ust = (e) => { for (let j = 0; j < 3; j++) { const k = PZ.k[j], t = Math.max(0, s.t), w = e * (j ? 1 : .7); for (let q = 0; q < 3; q++) { k[q] = zg(t, WZ[0].k[j][q], WZ[1].k[j][q], WZ[2].k[j][q]) - Math.min(0, s.t) * PROST[q]; k[q] += (OPUSZ[j][q] - k[q]) * s.o; } k[0] += s.os * [.02, .07, .14][j] + w * .4; k[1] -= w; k[2] += w * .3; const l = Math.hypot(k[0], k[1], k[2]); for (let q = 0; q < 3; q++) k[q] /= l; } };
  ust(s.e); kosciDloni(PZ, M); for (let p = 0; p < 4; p++) { pkt(M[1 + 3 * p], PALCE[p][0], KN[p][0]); for (let j = 0; j < 3; j++) pkt(M[1 + 3 * p + j], PALCE[p][j + 1], KN[p][j + 1]); }
  // kciuk leży na palcach, nie w nich: najmniejsze odsunięcie, przy którym jest luz, dogonione miękko
  const luz = (e) => { ust(e); kciuk(PZ.k, M); let g = 1e9; const G = GRUB[4]; for (let j = 0; j < 3; j++) pkt(M[13 + j], PALCE[4][j + 1], KN[4][j + 1]); for (let a = 1; a < 3; a++) for (let p = 0; p < 4; p++) for (let j = 0; j < 3; j++) g = Math.min(g, odstep(KN[4][a], KN[4][a + 1], G[a], G[a + 1], KN[p][j], KN[p][j + 1], GRUB[p][j], GRUB[p][j + 1])); return g; };
  let e = s.od || 0; if (luz(e) < -1.4) { let a = e, b = Math.max(1.1, e + .3); for (let n = 0; n < 6; n++) { const c = (a + b) / 2; if (luz(c) < -1.4) a = c; else b = c; } e = b; } s.e += dt > 0 ? Math.min(dt * 13, (e - s.e) * (1 - Math.exp(-dt * (e > s.e ? 60 : 9)))) : e - s.e; ust(s.e); return kciuk(PZ.k, M);
}
/** Siatka z trzech póz -> spoczynek + cztery najsilniejsze kości na wierzchołek. K: punktów na jeden zestaw wag (włos ma 3), Z: ile razy powtórzyć punkt. */
const ZAK = .13;                                                 // zakres kwantyzacji ±130 mm
function szkieletuj(g, u, n, K, Z, poz, norm) {
  const M = kosciDloni(WZ[0], nowaDlon()), N = n * K * Z, P = new Uint16Array(N * 4), I = new Uint8Array(N * 4), W = new Uint16Array(N * 4), C = norm && new Int8Array(N * 4), AO = norm && new Int8Array(N * 4), a = [0, 0, 0], o = [0, 0, 0], q16 = (v) => Math.max(0, Math.min(65535, Math.round((v / 1000 + ZAK) / (2 * ZAK) * 65535))), nr = [0, 0, 0, 0];
  for (let i = 0; i < n; i++) {
    for (let j = 0; j < K; j++) {
      for (let c = 0; c < 3; c++) a[c] = poz(i, j, c) * 1000; if (!j) { spoczynek(M, a, o); nr.fill(-1); for (let k = 0; k < 4; k++) { let m = 1e-4; for (let b = 0; b < 16; b++) if (tW[b] > m && !nr.includes(b)) { m = tW[b]; nr[k] = b; } } } else wstecz(a, o);
      for (let z = 0; z < Z; z++) { const w = ((i * K + j) * Z + z) * 4; for (let c = 0; c < 3; c++) P[w + c] = q16(o[c]); for (let k = 0; k < 4; k++) if (nr[k] >= 0) { I[w + k] = nr[k]; W[w + k] = Math.round(tW[nr[k]] * 65535); } }
      if (norm) { const w = i * 4, x = norm[2][w], y = norm[2][w + 1], v = norm[2][w + 2], m = [tO[0] * x + tO[1] * y + tO[2] * v, tO[3] * x + tO[4] * y + tO[5] * v, tO[6] * x + tO[7] * y + tO[8] * v], l = Math.hypot(...m) || 1; for (let c = 0; c < 3; c++) C[w + c] = Math.round(m[c] / l * 127); AO[w] = norm[2][w + 3]; AO[w + 1] = norm[0][w + 3]; AO[w + 2] = norm[1][w + 3]; }
    }
  }
  g.setAttribute('p0', new THREE.BufferAttribute(P, 4, true)); g.setAttribute('position', g.getAttribute('p0')); g.setAttribute('aI', new THREE.BufferAttribute(I, 4)); g.setAttribute('aW', new THREE.BufferAttribute(W, 4, true)); if (norm) { g.setAttribute('n0', new THREE.BufferAttribute(C, 4, true)); g.setAttribute('aO', new THREE.BufferAttribute(AO, 4, true)); }
  u.uL0 = { value: V3([-ZAK, -ZAK, -ZAK]) }; u.uH0 = { value: V3([ZAK, ZAK, ZAK]) };
}
export const stanDloni = () => ({ n: 1, m: [1, 1, 1, 1], p: [1, 1, 1, 1], d: [1, 1, 1, 1], r: 1, t: 1, o: 0, os: 0, od: 0, e: 0, wx: 0, wy: 0 });
/** Przelicza stan R.st na kości i przekazuje je karcie. */
export function palceDoKarty(R, dt = 0) { const M = ustawDlon(R.st, R.kosci, dt), a = R.uKosc.value, z = R.uZg.value, s = R.st, w = (c) => Math.min(2, Math.max(0, c)); for (let b = 0; b < 16; b++) for (let c = 0; c < 12; c++) a[b * 12 + c] = c % 4 === 3 ? M[b][c] / 1000 : M[b][c]; z[0] = 0; for (let f = 0; f < 4; f++) { z[1 + 3 * f] = w(s.m[f]); z[2 + 3 * f] = w(s.p[f]); z[3 + 3 * f] = w(s.d[f]); z[0] += w(s.m[f]) / 4; } z[13] = z[14] = z[15] = w(s.t); }

// ---------------------------------------------------------------- nogi: biodro, kolano, kostka (układ sanek, noga po prawej; lewa to odbicie)
const BIO = V3([.095, .365, .27]), KOL = V3([.135, .545, -.075]), KOS = V3([.118, .365, -.355]), LU = BIO.distanceTo(KOL), LP = KOL.distanceTo(KOS); export const SPOCZ = { a: KOS, but: 0, obr: 0 };
const os0 = KOL.clone().sub(BIO).normalize().add(KOS.clone().sub(KOL).normalize()).normalize(), KOSCI = [0, 1].map(() => ({ uUdo: { value: new THREE.Matrix4() }, uPod: { value: new THREE.Matrix4() }, uBut: { value: new THREE.Matrix4() }, uKol0: { value: KOL }, uOs: { value: os0 } }));
const n1 = v(), n2 = v(), n3 = v(), n4 = v(), nH = v(), nA = v(), nK = v(), nN = v(), mA = new THREE.Matrix4(), mB = new THREE.Matrix4(), bE = new THREE.Euler(0, 0, 0, 'YXZ');
const baza = (m, a, b, n, o) => { n1.copy(b).sub(a).normalize(); n2.crossVectors(n, n1).normalize(); n3.crossVectors(n1, n2); return m.makeBasis(n1, n2, n3).setPosition(o); };
const nor0 = v().crossVectors(KOL.clone().sub(BIO), KOS.clone().sub(KOL)).normalize(), bu0 = baza(new THREE.Matrix4(), BIO, KOL, nor0, BIO).clone().invert(), bp0 = baza(new THREE.Matrix4(), KOL, KOS, nor0, KOL).clone().invert(), bieg0 = (() => { const u = KOS.clone().sub(BIO).normalize(), w = KOL.clone().sub(BIO); return w.addScaledVector(u, -w.dot(u)).normalize(); })();
// but wydłużony o 40% wzdłuż podeszwy (kierunek palców w siatce jest zadarty o 24 stopnie), pięta zostaje na miejscu
const DLUGA = (() => { const f = .40, y = Math.sin(24 * Math.PI / 180), z = -Math.cos(24 * Math.PI / 180), p = .05 * f; return new THREE.Matrix4().set(1, 0, 0, 0, 0, 1 + f * y * y, f * y * z, p * y, 0, f * y * z, 1 + f * z * z, p * z, 0, 0, 0, 1); })();
/** Ustawia nogę i (0 lewa, 1 prawa): a = kostka, but = uniesienie palców, obr = rozchylenie stopy, przod = przesunięcie bioder, roz = rozchylenie kolana 0..1, q = gotowy obrót buta zamiast but i obr, sk = powiększenie buta (różne od 1 także go wydłuża). Zwraca kostkę po ograniczeniu długością nogi. */
export function noga(i, { a, but = 0, obr = 0, q = null, sk = 1 }, przod = 0, roz = 0) {
  const K = KOSCI[i]; nH.copy(BIO); nH.z -= przod; nA.copy(a); n4.copy(nA).sub(nH); let d = n4.length(); n4.divideScalar(d || 1); const mx = (LU + LP) * .985; if (d > mx) { d = mx; nA.copy(nH).addScaledVector(n4, d); } d = Math.max(d, .16);
  const x = (LU * LU - LP * LP + d * d) / (2 * d), h = Math.sqrt(Math.max(0, LU * LU - x * x)); nK.set(.42, .9, -.12).lerp(bieg0, 1 - roz); nK.addScaledVector(n4, -nK.dot(n4)).normalize(); nK.multiplyScalar(h).addScaledVector(n4, x).add(nH);
  nN.crossVectors(n1.copy(nK).sub(nH), n2.copy(nA).sub(nK)); if (nN.lengthSq() < 1e-6) nN.copy(nor0); nN.normalize(); const nx = nN.x, ny = nN.y, nz = nN.z; baza(mA, nH, nK, nN, nH); K.uUdo.value.multiplyMatrices(mA, bu0); nN.set(nx, ny, nz); baza(mA, nK, nA, nN, nK); K.uPod.value.multiplyMatrices(mA, bp0);
  if (q) mA.makeRotationFromQuaternion(q); else mA.makeRotationFromEuler(bE.set(but, -obr, 0)); mA.setPosition(nA); if (sk !== 1) mA.scale(n1.setScalar(sk)).multiply(DLUGA); K.uBut.value.multiplyMatrices(mA, mB.makeTranslation(-KOS.x, -KOS.y, -KOS.z)); return nA;
}

// ---------------------------------------------------------------- lina: trzy odcinki (sanie–lewa, lewa–prawa, prawa–sanie)
const NW = 15, PIER = 4, BOK = 8; export const LINA = { odc: [], g: null, dl: [1.35, .46, 1.35] };
function lina() {
  for (let k = 0; k < 3; k++) LINA.odc.push({ p: Array.from({ length: NW }, v), q: Array.from({ length: NW }, v), a: v(), b: v(), ka: v(), kb: v() }); const R = (NW - 1) * PIER + 1, n = 3 * R * (BOK + 1), g = LINA.g = new THREE.BufferGeometry(), I = []; for (const a of ['aP', 'aN']) g.setAttribute(a, new THREE.BufferAttribute(new Float32Array(n * 3), 3).setUsage(THREE.DynamicDrawUsage)); const u = new Float32Array(n * 2); g.setAttribute('aU', new THREE.BufferAttribute(u, 2).setUsage(THREE.DynamicDrawUsage)); g.setAttribute('position', g.getAttribute('aP'));
  for (let k = 0; k < 3; k++) for (let i = 0; i < R - 1; i++) for (let j = 0; j < BOK; j++) { const a = (k * R + i) * (BOK + 1) + j, b = a + BOK + 1; I.push(a, b, a + 1, a + 1, b, b + 1); } g.setIndex(I); const o = LINA.o = new THREE.Mesh(g, mat(SG.LINA_V, SG.LINA_F, {}, { side: THREE.DoubleSide })); o.frustumCulled = false; o.renderOrder = -2; scene.add(o);
}
const t1 = v(), t2 = v(), t3 = v(), t4 = v(), t5 = v();
// końce: a,b w świecie; ka,kb to kierunek wyjścia z uchwytu (zerowy = swobodny)
export function linaKrok(dt, reset, prz) {
  const h = Math.min(dt, .033) / 3; for (let k = 0; k < 3; k++) {
    const o = LINA.odc[k], L = LINA.dl[k] / (NW - 1); if (reset) for (let i = 0; i < NW; i++) { o.p[i].lerpVectors(o.a, o.b, i / (NW - 1)); o.p[i].y -= Math.sin(i / (NW - 1) * Math.PI) * .12; o.q[i].copy(o.p[i]); }
    else for (let i = 0; i < NW; i++) { o.p[i].add(prz); o.q[i].add(prz); }
    for (let s = 0; s < (dt > 0 ? 3 : 0); s++) {
      for (let i = 1; i < NW - 1; i++) { t1.copy(o.p[i]).sub(o.q[i]).multiplyScalar(.982); if (t1.lengthSq() > .09) t1.setLength(.3); o.q[i].copy(o.p[i]); o.p[i].add(t1); o.p[i].y -= 9.81 * h * h; }
      for (let it = 0; it < 12; it++) { przypnij(o); for (let i = 0; i < NW - 1; i++) { const a = o.p[i], b = o.p[i + 1]; t1.copy(b).sub(a); const d = t1.length() || 1e-5, w = (d - L) / d * .5; a.addScaledVector(t1, w); b.addScaledVector(t1, -w); } } przypnij(o);
      for (let i = 1; i < NW - 1; i++) { const y = wys(o.p[i].x, o.p[i].z) + .007; if (o.p[i].y < y) { o.p[i].y = y; o.q[i].lerp(o.p[i], .5); } }
    }
  }
  const P = LINA.g.attributes.aP.array, N = LINA.g.attributes.aN.array, W = LINA.g.attributes.aU.array; let c = 0; for (let k = 0; k < 3; k++) { const p = LINA.odc[k].p; let s = 0; t4.set(.13, .31, .94).normalize(); for (let i = 0; i <= (NW - 1) * PIER; i++) { const a = Math.min(NW - 2, i / PIER | 0), f = i / PIER - a, p0 = p[Math.max(0, a - 1)], p1 = p[a], p2 = p[a + 1], p3 = p[Math.min(NW - 1, a + 2)], f2 = f * f, f3 = f2 * f; t1.set(0, 0, 0).addScaledVector(p0, -.5 * f3 + f2 - .5 * f).addScaledVector(p1, 1.5 * f3 - 2.5 * f2 + 1).addScaledVector(p2, -1.5 * f3 + 2 * f2 + .5 * f).addScaledVector(p3, .5 * f3 - .5 * f2); t2.copy(p2).sub(p1).normalize(); t3.crossVectors(t2, t4).normalize(); t5.crossVectors(t3, t2); t4.copy(t5); s = (i / PIER) * LINA.dl[k] / (NW - 1); for (let j = 0; j <= BOK; j++) { const g = j / BOK * 6.28318, x = Math.cos(g), y = Math.sin(g); for (const [q, m] of [['x', 0], ['y', 1], ['z', 2]]) { const nn = t3[q] * x + t5[q] * y; N[c * 3 + m] = nn; P[c * 3 + m] = t1[q] + nn * .0046; } W[c * 2] = s; W[c * 2 + 1] = g; c++; } } }
  for (const a of ['aP', 'aN', 'aU']) LINA.g.attributes[a].needsUpdate = true;
}
function przypnij(o) { o.p[0].copy(o.a); o.p[NW - 1].copy(o.b); if (o.ka.lengthSq() > 1e-6) o.p[1].copy(o.a).add(o.ka); if (o.kb.lengthSq() > 1e-6) o.p[NW - 2].copy(o.b).add(o.kb); }

// ---------------------------------------------------------------- ślady
// mapa śladów na kafel 68 m: górka od razu, ćwiartki podwórka dopiero przy pierwszym śladzie
let scS, camS, gS, mS, nS = 0; const MS = 64, MAPY = [];
const nowaMapa = (n) => { const r = new THREE.WebGLRenderTarget(n, n, { format: THREE.RGFormat, type: THREE.UnsignedByteType, depthBuffer: false, generateMipmaps: false, minFilter: THREE.LinearFilter }); gl.setRenderTarget(r); gl.setClearColor(0, 0); gl.clear(true, false, false); gl.setRenderTarget(null); return r; };
function slady() {
  const cw = (K, pod) => K.map((k) => ({ ...k, n: DOTYK ? 2048 : 3072, pod })); if (DRUGA) MAPY.push(...cw(H.kw, 0), ...cw(POD.kw, 1)); else { MAPY.push({ x0: H.x0, y0: H.y0, s: H.s, uSlad: U.uSlad, n: 4096 }, ...cw(POD.kw, 1)); MAPY[0].rt = nowaMapa(4096); U.uSlad.value = MAPY[0].rt.texture; } scS = new THREE.Scene(); camS = new THREE.Camera(); gS = new THREE.InstancedBufferGeometry(); gS.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]), 3)); for (const n of ['aM', 'aX']) gS.setAttribute(n, new THREE.InstancedBufferAttribute(new Float32Array(MS * 4), 4).setUsage(THREE.DynamicDrawUsage)); gS.instanceCount = 0;
  mS = new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: SG.SLAD_V, fragmentShader: SG.SLAD_F, uniforms: { uTile: { value: new THREE.Vector4() } }, depthTest: false, depthWrite: false, side: THREE.DoubleSide, transparent: true, blending: THREE.CustomBlending, blendEquation: THREE.MaxEquation, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor }); const m = new THREE.Mesh(gS, mS); m.frustumCulled = false; scS.add(m);
}
// x,z świata, dx,dz kierunek; pol = [pół szerokości, pół długości]; typ 0 smuga płozy, 1 but, 2 odcisk ciała (orzełek: drugi kanał, głębszy)
export function slad(x, z, dx, dz, w, l, sila, typ) { if (nS >= MS) sladyRysuj(); const a = gS.attributes.aM.array, b = gS.attributes.aX.array; a.set([x, -z, Math.atan2(-dz, dx), 0], nS * 4); b.set([w, l, sila, typ], nS * 4); nS++; }
export function sladyRysuj() {
  if (!nS) return; gS.instanceCount = nS; gS.attributes.aM.needsUpdate = gS.attributes.aX.needsUpdate = true; const a = gS.attributes.aM.array, w = (T, x, y, m) => x > T.x0 - m && x < T.x0 + T.s + m && y > T.y0 - m && y < T.y0 + T.s + m;
  for (const T of MAPY) { let jest = false; for (let i = 0; i < nS && !jest; i++) { const x = a[i * 4], y = a[i * 4 + 1]; jest = w(T, x, y, 1) && !(T.pod && w(H, x, y, -1.4)); } if (!jest) continue; if (!T.rt) { T.rt = nowaMapa(T.n); T.uSlad.value = T.rt.texture; } mS.uniforms.uTile.value.set(T.x0, T.y0, T.s, 0); gl.setRenderTarget(T.rt); gl.render(scS, camS); }
  gl.setRenderTarget(null); nS = 0;
}

// ---------------------------------------------------------------- cząstki
const NC = 520, C = []; let gC, iC = 0;
function czastki() { for (let i = 0; i < NC; i++) C.push({ z: 0, p: v(), w: v(), r: .01, dr: 0, a: 0, zy: 1, para: 0, g: 0, s: Math.random() }); const o = inst(NC, [['aPz', new Float32Array(NC * 4), 4], ['aQ', new Float32Array(NC * 4), 4]], raw(SG.CZAST_V, SG.CZAST_F), fx); gC = o.geometry; gC.attributes.aPz.setUsage(THREE.DynamicDrawUsage); gC.attributes.aQ.setUsage(THREE.DynamicDrawUsage); }
export function czastka(p, w, r, dr, a, zy, para, g = 0) { const c = C[iC = (iC + 1) % NC]; c.p.copy(p); c.w.copy(w); c.r = r; c.dr = dr; c.a = a; c.zy = zy; c.z = zy; c.para = para; c.g = g; c.s = Math.random(); }
export function czastkiKrok(dt) { const P = gC.attributes.aPz.array, Q = gC.attributes.aQ.array; for (let i = 0; i < NC; i++) { const c = C[i]; if (c.z > 0) { c.z -= dt; c.w.y -= c.g * dt; c.w.multiplyScalar(Math.exp(-dt * (c.para ? 1.9 : 1.3))); c.p.addScaledVector(c.w, dt); c.r += c.dr * dt; if (!c.para && c.p.y < wys(c.p.x, c.p.z)) c.z = 0; } const t = Math.max(0, c.z / c.zy); P.set([c.p.x, c.p.y, c.p.z, c.r], i * 4); Q.set([c.z > 0 ? c.a * (c.para ? t * t * Math.min(1, (1 - t) * 7) : Math.min(1, t * 2.5)) : 0, c.para, c.s, 0], i * 4); } gC.attributes.aPz.needsUpdate = gC.attributes.aQ.needsUpdate = true; }
