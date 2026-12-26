// Silnik obrazu: scena osiedla z wypalonym światłem i łańcuch efektów (na bazie Osiedle/src/main.js), rozszerzony o ślady i cienie na śniegu
import * as THREE from 'three';
import * as S0 from '../../Osiedle/src/shadery.js';
import * as SG from './shadery_gry.js';
import * as OBK from './obiektyw.js';
import { dobuduj, mapaLatarni, LATARNIE } from './oddal.js';
import { maluj } from './graffiti.js';
import { parkuj } from './auta.js';
import { DOTYK, wym } from './dotyk.js';
import { JAK, uJak, OSZCZEDNIE } from './jakosc.js';
import { REF_U, zRefl, zReflV, zReflM } from './reflektory.js';
import { ciepla, cieplo, zCieplo } from './cieplo.js';
import { FAJ_U, zBlaskM } from './blask.js';
import { stan } from './jezyk.js';
import { usyp, podnies, podniesDrobne, SKO } from './skocznia.js';
import { WIE_U, zWiecz, godziny, podlacz, migGrunt, ZEPSUTA } from './wieczor.js';
import { choinki } from './choinki.js';
import { mapaDrogi, os } from './droga.js';
import { bramki } from './bramki.js';
import { fundamenty, zaspy } from './fundament.js';
import { galezie, wstazka, GAL_V, GESTE } from './galezie.js';
import { inflate, kolumny, otworz } from './skrzynka.js';
const S = { ...S0, ...SG };
export const $ = (q) => document.querySelector(q), qs = new URLSearchParams(location.search), HEAD = qs.has('test');
export const REDUCE = matchMedia('(prefers-reduced-motion: reduce)').matches;
// ---------------------------------------------------------------- dane
const GOTOWE = {};                                                // pliki wyjęte ze skrzynek, czekają na swój moduł
export const maPlik = (id) => !!(GOTOWE[id] || document.getElementById(id));
export const b64 = (id) => { if (GOTOWE[id]) { const u = GOTOWE[id]; delete GOTOWE[id]; return u; } const e = document.getElementById(id), t = e.textContent.trim(); e.remove(); if (Uint8Array.fromBase64) return Uint8Array.fromBase64(t); const s = atob(t), u = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) u[i] = s.charCodeAt(i); return u; };
const T = { float32: Float32Array, uint16: Uint16Array, uint32: Uint32Array, int8: Int8Array, uint8: Uint8Array };
export const krok = (p, t) => { $('#stok').style.strokeDashoffset = 1 - p; stan(t); return new Promise((r) => setTimeout(r, 0)); };

// zieleń, w którą wjeżdżało auto: żywopłot w poprzek drogi za blokiem i krzak przy krawędzi [x od, x do, y od, y do; y na północ]
const NA_STOKU = new Set(['g_trawa', 'g_krzaki']);
const NA_DRODZE = { g_zywoplot: [43, 49, 2, 7], g_krzaki: [41, 46.5, -6.5, -1.5] }, przetnij = ([x0, x1, y0, y1], m, P, I) => { const w = (k, o) => m.lo[o] + (m.hi[o] - m.lo[o]) * P[k * 4 + o] / 65535; for (let i = 0; i < I.length; i += 3) { const x = w(I[i], 0), y = w(I[i], 1); if (x > x0 && x < x1 && y > y0 && y < y1) I[i + 1] = I[i + 2] = I[i]; } };
export async function rozpakuj(idM, idB) {
  const M = JSON.parse(document.getElementById(idM).textContent), bin = b64(idB), B = {}, names = Object.entries(M.bufory); let k = 0;
  await Promise.all(names.map(async ([n, m]) => {
    const raw = await inflate(bin.subarray(m.o, m.o + m.n)); k++; if (m.b) { B[n] = kolumny(raw, m); return; } const a = new T[m.t](raw.buffer);
    if (!m.d) { B[n] = a; return; }
    const c = m.k, L = a.length / c, o = new T[m.t](a.length); for (let j = 0; j < c; j++) { let s = 0; for (let i = 0, p = j * L, q = j; i < L; i++, q += c) { o[q] = s += a[p + i]; s = o[q]; } } B[n] = o;
  }));
  return { M, B };
}
export const canvas = $('#kadr'); export let gl;
try { gl = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', alpha: false, stencil: false, depth: false, preserveDrawingBuffer: HEAD }); } catch (e) { stan('Ta przeglądarka nie udostępnia WebGL 2. Otwórz plik w aktualnym Chrome, Edge albo Firefoksie z włączoną akceleracją sprzętową.'); throw e; }
gl.outputColorSpace = THREE.LinearSRGBColorSpace; gl.toneMapping = THREE.NoToneMapping; gl.autoClear = false; gl.info.autoReset = false; gl.debug.checkShaderErrors = HEAD && !/pomiar/.test(location.search);   /* czytanie dziennika każdego shadera to przy starcie 2 sekundy */
export const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(50, 1.78, .09, 600), HF = THREE.HalfFloatType;
export const U = { ...REF_U, ...WIE_U, ...FAJ_U, uBlisko: { value: .1 }, uCien: { value: 1 }, uGrunt: { value: new THREE.Vector3(.2, .14, .09) }, uSlad: { value: null }, uSanI: { value: new THREE.Matrix4() }, uJab: { value: 0 }, uSanP: { value: new THREE.Vector3(0, -99, 0) }, uGa: { value: new THREE.Vector4(0, -99, 0, .1) }, uGb: { value: new THREE.Vector4(0, -98, 0, .1) }, uPa: { value: new THREE.Vector4(0, -99, 0, .1) }, uPb: { value: new THREE.Vector4(0, -98, 0, .1) }, uPc: { value: new THREE.Vector4(0, -98, 0, .1) }, uPn: { value: Array.from({ length: 12 }, () => new THREE.Vector4(0, -99, 0, .1)) }, uMa: { value: new THREE.Vector4(0, -99, 0, .1) }, uMb: { value: new THREE.Vector4(0, -98, 0, .1) }, uMc: { value: new THREE.Vector4(0, -98, 0, .1) }, uMn: { value: Array.from({ length: 6 }, () => new THREE.Vector4(0, -99, 0, .1)) }, uBk: { value: Array.from({ length: 10 }, () => new THREE.Vector4(0, -99, 0, 0)) }, uPlam: { value: Array.from({ length: 8 }, () => new THREE.Vector4(0, 0, 0, 0)) }, uLampP: { value: [] }, uLampC: { value: [] }, uCam: { value: new THREE.Vector3() }, uJak, uTime: { value: 0 }, uPix: { value: .001 }, uGlint: { value: 1 }, uWind: { value: 1 },
  tD: { value: null }, uNF: { value: new THREE.Vector2(.09, 600) }, uFoc: { value: new THREE.Vector3(0, 20, 40) }, uRes: { value: new THREE.Vector2() }, uFpx: { value: 1000 }, uSq: { value: .52 } };
export const mat = (v, f, u = {}, o = {}) => { const [w, p] = zWiecz(v, f, zRefl(f, S), S); return new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: S.COMMON + w, fragmentShader: S.COMMON + zCieplo(f, p, S), uniforms: { ...U, ...u }, ...o }); };
export const raw = (v, f, u = {}, o = {}) => new THREE.RawShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: S.COMMON + zReflV(v, S), fragmentShader: S.COMMON + SG.DEPTH + f, uniforms: { ...U, ...u }, depthTest: false, depthWrite: false, transparent: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneFactor, ...o });
export const V3 = (a) => new THREE.Vector3(...a);
export let AUTA = null, H = null, LAMPY = [], LAMPY_TU = [], OSW = null, SZYBY = null, POD = null, OKO = null; export const MURY = [];   // MURY: siatki bloków, w które może trafić śnieżka
// wysokość śniegu: kafel z górką, dookoła niego podwórko, dalej okolica
export const wys = (x, z) => wysZ(H, x, z) ?? wysZ(POD, x, z) ?? wysZ(OKO, x, z) ?? -.2;
const wysZ = (H, x, z) => { if (!H) return null; const y = -z, i = (x - H.x0) / H.s * H.n, j = (y - H.y0) / H.s * H.n; if (!(i >= 0 && j >= 0 && i < H.n && j < H.n)) return null; const a = i | 0, b = j | 0, f = i - a, g = j - b, w = H.n + 1, q = (p) => H.lo + H.a[p] / 65535 * (H.hi - H.lo); return (q(b * w + a) * (1 - f) + q(b * w + a + 1) * f) * (1 - g) + (q((b + 1) * w + a) * (1 - f) + q((b + 1) * w + a + 1) * f) * g; };

// Kafle terenu dostają tylko ten shader, którego potrzebują: droga, skocznia i cienie postaci to dużo kodu, który spowalnia też piksele, na których nic z tego nie ma.
const KAFLE = [], WAR = [], CIEZKIE = [[], []], jest = [false, false], PUSTA = new THREE.BufferGeometry();   /* z normalnymi jak prawdziwy teren, bo inaczej three skompiluje wszystko drugi raz */
{ const a = new THREE.BufferAttribute(new Float32Array(9), 3); PUSTA.setAttribute('position', a); PUSTA.setAttribute('normal', a); }
function naKaflu(m, gra, x0, y0, x1, y1) {
  let dr = false, sk = false; if (gra) for (let y = y0; y <= y1 + .01; y += .5) for (let x = x0; x <= x1 + .01; x += .5) {
    if (gra === 1) { const d = x - os(y); if (d > -6.5 && d < 8 && y < 6.5) dr = true; } else { const i = Math.max(0, Math.min(271, Math.round((x - m.x0) / m.s * 272 - .5))), j = Math.max(0, Math.min(271, Math.round((y - m.y0) / m.s * 272 - .5))), d = m.drg.image.data[(j * 272 + i) * 2]; if (d > -5.2 && d < 6.7) dr = true; }
    const a = x - SKO.x, b = -y - SKO.z, u = a * SKO.dx + b * SKO.dz, v = -a * SKO.dz + b * SKO.dx; if (u > -14 && u < 4.6 && Math.abs(v) < 4.4) sk = true;
  } return [dr, sk];
}
// w każdej klatce: kafle blisko sanek, psa, przechodnia i bałwana liczą cienie, reszta nie
const KTO = [['uSanP', 14.5], ['uPb', 8.5], ['uMa', 11.5]], kt = new THREE.Vector3(); function wybierzShadery() { for (const q of KAFLE) { let c = false; for (const [n, r] of KTO) if (q.box.distanceToPoint(kt.copy(U[n].value)) < r) { c = true; break; } if (!c) c = q.box.distanceToPoint(kt.copy(U.uBk.value[0])) < 14.5; q.o.material = q.k >= 0 && !jest[q.k] ? q.lek : c ? q.z : q.bez; } }
function teren(m, h, tex, s, gra = 0) {
  const n = m.n, w = n + 1, P = new Float32Array(w * w * 3), N = new Int8Array(w * w * 4), st = m.s / n, k = (m.hi - m.lo) / 65535;
  for (let j = 0, i = 0; j < w; j++) for (let q = 0; q < w; q++, i++) {
    P[i * 3] = m.x0 + q * st; P[i * 3 + 1] = m.lo + h[i] * k; P[i * 3 + 2] = -(m.y0 + j * st);
    if (m.dziura) { const x = P[i * 3], y = -P[i * 3 + 2], d = m.dziura; if (x > d[0] - .4 && x < d[2] + .4 && y > d[1] - .4 && y < d[3] + .4) P[i * 3 + 1] -= .22; }
    const dx = (h[q < n ? i + 1 : i] - h[q ? i - 1 : i]) * k / (2 * st), dy = (h[j < n ? i + w : i] - h[j ? i - w : i]) * k / (2 * st), l = 127 / Math.hypot(dx, dy, 1); N[i * 4] = -dx * l; N[i * 4 + 1] = l; N[i * 4 + 2] = dy * l;
  }
  // gra: 0 dalekie otoczenie (na drugiej mapie oba kafle gry mają 2), 1 kafel z górką (bez skrajnych 70 cm, tam leży już podwórko), 2 podwórko
  const C = m.kw ? 68 : 84;                                     // kafle do odrzucania poza kadrem
  const pa = new THREE.BufferAttribute(P, 3), na = new THREE.BufferAttribute(N, 4, true), WS = new Map(), mtr = (w, dr, sk) => { const nr = [w?.x0, w?.y0, dr, sk].join(); if (WS.has(nr)) return WS.get(nr); const def = (c) => ({ defines: { DROGA_: '' + dr, SKOCZ_: '' + sk, CIEN_: '' + c } }), z = mat(S.TEREN_V, S.TEREN_F, { ...(w && { uSlad: w.uSlad }), uSlT: { value: w ? new THREE.Vector3(w.x0, w.y0, w.s) : new THREE.Vector3(m.x0, m.y0, m.s) }, uGra: { value: gra }, uDrg: { value: m.drg || null }, uDal: { value: m.dal || null }, uT: { value: tex }, uS: { value: s }, uSko: { value: new THREE.Vector4(SKO.x, SKO.z, SKO.dx, SKO.dz) }, uSkw: { value: new THREE.Vector3(SKO.dl, SKO.szer, SKO.wys) }, uTile: { value: new THREE.Vector4(m.x0, m.y0, m.s, 0) }, uDz: { value: new THREE.Vector4(...(m.dziura || [0, 0, 0, 0])) } }, def(!!gra)); let bez = z; if (gra && !dr && !sk) { bez = mat(S.TEREN_V, S.TEREN_F, {}, def(false)); bez.uniforms = z.uniforms; } let lek = z; const k = sk ? 1 : dr ? 0 : -1; if (k >= 0) { lek = mat(S.TEREN_V, S.TEREN_F, {}, { defines: { DROGA_: 'false', SKOCZ_: 'false', CIEN_: 'true' } }); lek.uniforms = z.uniforms; CIEZKIE[k].push([z]); WAR.push(lek); } else WAR.push(z, bez); const r = [z, bez, lek, k]; WS.set(nr, r); return r; };
  for (let by = 0; by < n; by += C) for (let bx = 0; bx < n; bx += C) {
    const I = [], ex = Math.min(n, bx + C), ey = Math.min(n, by + C), jest = (q, j) => { if (gra === 1 && Math.min(q, j, n - 1 - q, n - 1 - j) < 7 || j < (m.pas || 0)) return false; if (!m.dziura) return true; const x = m.x0 + (q + .5) * st, y = m.y0 + (j + .5) * st, d = m.dziura; return !(x > d[0] && x < d[2] && y > d[1] && y < d[3]); }, kom = (q, j) => { const a = j * w + q; I.push(a, a + 1, a + w + 1, a, a + w + 1, a + w); };
    for (let j = by; j < ey; j++) for (let q = bx; q < ex; q++) if (jest(q, j)) kom(q, j); if (!I.length) continue;
    // dalej te same kafle, ale z co drugim, a potem co czwartym wierzchołkiem: duże trójkąty kosztują kartę mniej niż drobne. Na brzegach kafla i przy dziurach zostają wszystkie wierzchołki, żeby na styku nie było szpar.
    const zak = [[0, I.length]]; for (const s of [2, 4]) {
      const caly = (q, j) => { if (q < bx || j < by || q + s > ex || j + s > ey) return false; for (let v = 0; v < s; v++) for (let u = 0; u < s; u++) if (!jest(q + u, j + v)) return false; return true; }, od = I.length;
      for (let j = by; j < ey; j += s) for (let q = bx; q < ex; q += s) { if (!caly(q, j)) { for (let v = j; v < Math.min(ey, j + s); v++) for (let u = q; u < Math.min(ex, q + s); u++) if (jest(u, v)) kom(u, v); continue; }
        const a = j * w + q, A = a + s, B = a + s * w + s, D = a + s * w, d = caly(q, j - s), p = caly(q + s, j), g = caly(q, j + s), l = caly(q - s, j); if (d && p && g && l) { I.push(a, A, B, a, B, D); continue; }
        const o = [], bok = (x, k, ok) => { o.push(x); if (!ok) for (let i = 1; i < s; i++) o.push(x + k * i); }; bok(a, 1, d); bok(A, w, p); bok(B, -1, g); bok(D, -w, l); const sr = a + s / 2 * (w + 1); for (let i = 0; i < o.length; i++) I.push(sr, o[i], o[(i + 1) % o.length]); }
      zak.push([od, I.length - od]);
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', pa); g.setAttribute('normal', na); g.setIndex(new THREE.BufferAttribute(new Uint32Array(I), 1));
    const e = Math.min(n, by + C), f = Math.min(n, bx + C); g.boundingBox = new THREE.Box3(new THREE.Vector3(m.x0 + bx * st, m.lo, -(m.y0 + e * st)), new THREE.Vector3(m.x0 + f * st, m.hi, -(m.y0 + by * st))); g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere()); const [z, bez, lek, k] = mtr(m.kw?.[(by >= n / 2) * 2 + (bx >= n / 2)], ...naKaflu(m, gra, m.x0 + bx * st, m.y0 + by * st, m.x0 + f * st, m.y0 + e * st)), o = new THREE.Mesh(g, lek); o.renderOrder = 2; scene.add(o); if (z !== bez || lek !== z) KAFLE.push({ o, z, bez, lek, k, box: g.boundingBox });
    const sr = g.boundingBox; o.onBeforeRender = (_, __, k) => { const d = sr.distanceToPoint(k.position); g.setDrawRange(...zak[d > JAK.dal ? 2 : d > JAK.dal * .42 ? 1 : 0]); };
  }
}
/** Podwórko dookoła górki (narzedzia/podworko.py): siatka wysokości, wypalone światło i jasność podłoża; kw: ćwiartki 68 m, każda z własną mapą śladów, zakładaną dopiero, gdy ktoś tam wejdzie */
async function podworko(TX, sT) {
  const m = JSON.parse(document.getElementById('w-json').textContent), bin = b64('w-bin'), [h, d, nH, tH] = await Promise.all((m.cz || [m.h, bin.length - m.h]).map((n, i, a) => { const o = a.slice(0, i).reduce((p, q) => p + q, 0); return inflate(bin.subarray(o, o + n)); })), w = m.n + 1, L = w * w, a = new Uint16Array(L);
  for (let i = 0; i < L; i++) a[i] = (h[i] | h[i + L] << 8) + (i < w ? 0 : a[i - w]); for (const q of [d, nH, tH]) if (q) for (let i = m.nn; i < q.length; i++) q[i] += q[i - m.nn];
  // przy zewnętrznym brzegu śnieg schodzi się z dalszym otoczeniem, żeby na styku nie było szpary
  const zejdz = (m, a, pln, pld) => { const w = m.n + 1, st = m.s / m.n, k = (m.hi - m.lo) / 65535; for (let j = 0, i = 0; j < w; j++) for (let q = 0; q < w; q++, i++) { const b = Math.min(q, m.n - q, pld ? j : 1e9, pln ? m.n - j : 1e9) * st; if (b >= 4) continue; const t = Math.max(0, b - .8) / 3.2; a[i] = Math.max(0, Math.min(65535, a[i] + ((wysZ(OKO, m.x0 + q * st, -m.y0 - j * st) + .06 - m.lo) / k - a[i]) * (1 - t * t * (3 - 2 * t)))); } };
  zaspy(m, a); zejdz(m, a, !DRUGA, true); if (DRUGA) zejdz(H, H.a, true, false);
  const bm = await obrazek(b64('u-podworko'), 2), t = tekstura(bm), pusty = new THREE.DataTexture(new Uint8Array(4), 1, 1); pusty.needsUpdate = true; const mapy = (m, a) => { const drg = new THREE.DataTexture(mapaDrogi(m, 272, H.y0), 272, 272, THREE.RGFormat, THREE.FloatType); drg.needsUpdate = true; const dal = new THREE.DataTexture(mapaLatarni(m, 272, (x, z) => wysZ({ ...m, a }, x, z) ?? 0), 272, 272, THREE.RGBAFormat, HF); dal.minFilter = dal.magFilter = THREE.LinearFilter; dal.needsUpdate = true; return { drg, dal, kw: [0, 1, 2, 3].map((i) => ({ x0: m.x0 + (i & 1) * m.s / 2, y0: m.y0 + (i >> 1) * m.s / 2, s: m.s / 2, uSlad: { value: pusty } })) }; }, osw = { d: probki(bm), s: m.sw }; bm.close?.();
  POD = { ...m, a, nd: d, u: new Uint8Array(m.nn * m.nn), osw, ...mapy(m, a) }; teren(POD, a, t, m.sw, 2);
  // druga mapa: kafel ze stokiem jest taki sam jak podwórko; nh to jasność podłoża i gołej ziemi na przemian, jak w gra.bin pierwszej mapy
  if (DRUGA) { const nh = new Uint8Array(nH.length * 2); for (let i = 0; i < nH.length; i++) { nh[i * 2] = nH[i]; nh[i * 2 + 1] = tH[i]; } Object.assign(H, mapy(H, H.a), { nh, pas: Math.round(.8 / (H.s / H.n)) }); U.uSlad.value = pusty; teren(H, H.a, TX.teren, sT, 2); }
}
const tekstura = (bm) => { const t = new THREE.Texture(bm); t.flipY = false; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.anisotropy = Math.min(12, gl.capabilities.getMaxAnisotropy()); t.needsUpdate = true; t.colorSpace = THREE.NoColorSpace; gl.initTexture(t); return t; };
// na słabym sprzęcie i telefonie duże obrazy wchodzą do pamięci karty w połowie rozmiaru (szerokość i wysokość czyta z nagłówka WebP)
const wymWebp = (u) => { const v = (i, n) => { let s = 0; for (let k = 0; k < n; k++) s |= u[i + k] << 8 * k; return s; }, t = String.fromCharCode(...u.subarray(12, 16)); return t === 'VP8X' ? [v(24, 3) + 1, v(27, 3) + 1] : t === 'VP8 ' ? [v(26, 2) & 16383, v(28, 2) & 16383] : t === 'VP8L' ? [(v(21, 4) & 16383) + 1, (v(21, 4) >>> 14 & 16383) + 1] : [0, 0]; };
const obrazek = (u, dz) => { const [a, b] = OSZCZEDNIE && dz > 1 ? wymWebp(u) : [0, 0]; return createImageBitmap(new Blob([u], { type: 'image/webp' }), { imageOrientation: 'flipY', premultiplyAlpha: 'none', colorSpaceConversion: 'none', ...(Math.max(a, b) > 2048 && { resizeWidth: a / dz, resizeHeight: b / dz, resizeQuality: 'high' }) }); };
const probki = (bm) => { const c = new OffscreenCanvas(680, 680), g = c.getContext('2d', { willReadFrequently: true }); g.drawImage(bm, 0, 0, 680, 680); return g.getImageData(0, 0, 680, 680).data; };

// Uśrednij światło po obwodzie słupa w przestrzeni liniowej.
// Wspólny zakres z żarówkami zostawia na betonie ledwie kilka poziomów.
function wygladzSlup(g) {
  const p = g.attributes.aP.array, c = g.attributes.aC.array, I = g.index.array;
  const wynik = Float32Array.from(c), obok = Array.from({ length: c.length / 4 }, () => new Set());
  for (let i = 0; i < I.length; i += 3) for (let j = 0; j < 3; j++) {
    const a = I[i+j], b = I[i+(j+1)%3];
    if (p[4*a+2] !== p[4*b+2] || Math.max(c[4*a],c[4*b]) > 25) continue;
    obok[a].add(b); obok[b].add(a);
  }
  obok.forEach((s,i) => {
    if (s.size !== 2) return;
    const [a,b] = s;
    for (let k = 0; k < 3; k++) wynik[4*i+k] = Math.cbrt((2*c[4*i+k]**3 + c[4*a+k]**3 + c[4*b+k]**3)/4);
  });
  g.setAttribute('aC', new THREE.BufferAttribute(wynik, 4));
}
export async function buduj() {
  await Promise.all([...document.querySelectorAll('script[data-z]')].map(async (e) => { const u = await otworz(b64(e.id)); GOTOWE[e.id] = u; }));
  const { M, B } = await rozpakuj('d-scena', 'd-bin'); await krok(.4, 'Wczytuję wypalone światło'); const TX = {}; let k = 0, all = Object.keys(M.teksturki).length;
  for (const n of Object.keys(M.teksturki)) {
    const bm = await obrazek(b64('t-' + n), n === 'teren' ? 1 : 2);
    const t = tekstura(bm); if (n === 'teren') OSW = { d: probki(bm), s: M.teksturki.teren.s }; bm.close?.(); TX[n] = t; await krok(.4 + .45 * ++k / all, 'Wczytuję wypalone światło');
  }
  await krok(.88, 'Ustawiam scenę');
  const kora = {};
  await Promise.all(['brzoza','lipa','jablon','beton'].map(async n => {
    const t = kora[n] = await obraz('u-' + n, true);
    t.image.close();
  }));
  LAMPY = M.lampy.map((l) => ({ ...l, c: ciepla(l.c) })); LAMPY_TU = LAMPY.slice(0, 11); const q = 1 / (4 * Math.PI ** 2); U.uLampP.value = LAMPY_TU.map((l) => V3(l.p)); U.uLampC.value = LAMPY_TU.map((l) => new THREE.Vector4(l.c[0] * l.P * q, l.c[1] * l.P * q, l.c[2] * l.P * q, l.k === 'uliczna' ? 1 : 0));
  fundamenty(M, B); for (const [n, m] of Object.entries(M.siatki)) {
    if (n === 'g_auta') continue;                                // auta stawia auta.js
    if (m.typ === 'teren') { zaspy(m, B[m.h]); if (n === 'teren') { if (!DRUGA) podnies(m, B[m.h]); H = { ...m, a: B[m.h] }; usyp(H); if (DRUGA) continue; } else { const p = JSON.parse(document.getElementById('w-json').textContent); m.dziura = [p.x0 + .4, p.y0 + .4, p.x0 + p.s - .4, (DRUGA ? M.siatki.teren.y0 + M.siatki.teren.s : p.y0 + p.s) - .4]; OKO = { ...m, a: B[m.h] }; } teren(m, B[m.h], TX[n], M.teksturki[n].s, +(n === 'teren')); continue; }
    const g = new THREE.BufferGeometry(); let mt;
    if (m.typ === 'drobne') {
      const slup = n === 'g_latarnie', t = slup ? kora.beton : /^g_brzoza2?$/.test(n) ? kora.brzoza : n === 'g_jablon' ? kora.jablon : /^g_(lipa2?|topola|tlo2?)$/.test(n) ? kora.lipa : null;
      if (m.gal) { const w = galezie(m, B, DRUGA ? null : NA_DRODZE[n] && [NA_DRODZE[n]], !DRUGA && NA_STOKU.has(n) ? podniesDrobne : null), wm = mat(GAL_V, t ? S.KORA_F : S.DROBNE_F, { uKora: { value: t }, uSlup: { value: 0 }, uLo: { value: V3(w.lo) }, uHi: { value: V3(w.hi) }, uSc: { value: m.s }, uGest: GESTE }, { side: THREE.DoubleSide, alphaToCoverage: true }); m.wst = w.kafle.map((q) => [q, wm]); for (const q of m.wst) { const o = wstazka(...q); o.renderOrder = 1; scene.add(o); } }
      if (DRUGA && n === 'g_plac') await bramki({ m, P: B[m.p], N: B[m.n], C: B[m.c], I: B[m.i], scene, mat, S, obraz });
      if (!DRUGA && NA_STOKU.has(n)) podniesDrobne(m, B[m.p]);
      g.setAttribute('aP', new THREE.BufferAttribute(B[m.p], 4)); g.setAttribute('aN', new THREE.BufferAttribute(B[m.n], 4, true)); g.setAttribute('aC', new THREE.BufferAttribute(B[m.c], 4)); g.setIndex(new THREE.BufferAttribute(B[m.i], 1)); g.setDrawRange(0, B[m.i].length);
      if (!DRUGA && NA_DRODZE[n]) przetnij(NA_DRODZE[n], m, B[m.p], B[m.i]);
      if (slup) wygladzSlup(g);
      mt = mat(t ? S.KORA_V : S.DROBNE_V, t ? S.KORA_F : S.DROBNE_F, { uKora: { value: t }, uSlup: { value: +slup }, uLo: { value: V3(m.lo) }, uHi: { value: V3(m.hi) }, uSc: { value: m.s } }, { side: THREE.DoubleSide, alphaToCoverage: true });
      const lo = m.lo, hi = m.hi; g.boundingBox = new THREE.Box3(V3([lo[0], lo[2], -hi[1]]), V3([hi[0], hi[2], -lo[1]]));
    } else {
      const p = B[m.p], nq = p.length / 12, I = new Uint32Array(nq * 6); for (let i = 0; i < nq; i++) I.set([0, 1, 2, 0, 2, 3].map((v) => v + i * 4), i * 6);
      g.setAttribute('position', new THREE.BufferAttribute(p, 3)); g.setAttribute('uv', new THREE.BufferAttribute(B[m.u], 2)); g.setIndex(new THREE.BufferAttribute(I, 1)); g.computeBoundingBox();
      if (m.typ === 'szyby') { g.setAttribute('aC', new THREE.BufferAttribute(B[m.c], 3)); g.setAttribute('aGas', new THREE.BufferAttribute(godziny(p, B[m.c]), 1)); g.setAttribute('aCh', new THREE.BufferAttribute(choinki(p, B[m.c]), 3)); SZYBY = g; mt = mat(S.SZYBY_V, S.SZYBY_F, { uT: { value: TX.wnetrza }, uS: { value: M.teksturki.wnetrza.s } }, { side: THREE.DoubleSide }); }
      else mt = mat(S.ATLAS_V, S.ATLAS_F, { uT: { value: TX[n] }, uS: { value: M.teksturki[n].s } }, { side: THREE.DoubleSide });
    }
    g.boundingSphere = g.boundingBox.getBoundingSphere(new THREE.Sphere()); const o = new THREE.Mesh(g, mt); o.renderOrder = m.typ === 'atlas' ? 0 : 1; scene.add(o); if (m.typ !== 'drobne') MURY.push(o);
  }
  await podworko(TX, M.teksturki.teren.s); await dobuduj({ M, B, TX, scene, mat, S, obraz, b64 }); await maluj({ scene, mat, obraz }); AUTA = await parkuj({ scene, mat, wTle, obraz, wys, grunt: (x, z) => V3(swiatloGruntu(x, z, [0, 0, 0])), dane: b64('a-bin').buffer, J: JSON.parse(document.getElementById('a-json').textContent) });
  const sk = new THREE.Mesh(new THREE.SphereGeometry(10, 32, 16), mat(S.NIEBO_V, S.NIEBO_F, {}, { side: THREE.BackSide, depthWrite: false, depthFunc: THREE.LessEqualDepth })); sk.frustumCulled = false; sk.renderOrder = 9; scene.add(sk);
  const sg = new THREE.SphereGeometry(1, 20, 12);
  const kule = []; for (const l of LAMPY) { const c = new THREE.Vector3(...l.c), o = new THREE.Mesh(sg, mat(S.ZAR_V, S.ZAR_F, { uK: { value: c.multiplyScalar(7) } })); o.position.set(...l.p); if (l.k === 'uliczna') { o.scale.set(.23, .05, .09); o.rotation.y = Math.atan2(-l.d[2], l.d[0]); o.position.y += .055; } else o.scale.set(.13, .16, .13); scene.add(o); kule.push(o); }
  podlacz(LAMPY_TU, U.uLampC.value, kule[4], ...punkty(M)); post(); return M;
}
// ---------------------------------------------------------------- śnieg, światła, duszki
const QUAD = new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]); export const fx = new THREE.Scene(), fl = new THREE.Scene(); let sniegi = [], uCamV = { value: new THREE.Vector3() }, uGain = { value: 1 }, uShut = { value: 1 / 60 };
export const inst = (n, attrs, m, sc) => { const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(QUAD, 3)); for (const [k, a, s] of attrs) g.setAttribute(k, new THREE.InstancedBufferAttribute(a, s)); g.instanceCount = n; const o = new THREE.Mesh(g, m); o.frustumCulled = false; sc.add(o); return o; };
function punkty(M) {
  let sd = 7; const rnd = () => ((sd = (sd * 48271) % 2147483647) / 2147483647), seeds = (n) => { const a = new Float32Array(n * 4); for (let i = 0; i < a.length; i++) a[i] = rnd(); return a; }, vel = { value: new THREE.Vector3(.38, -.95, .16) };
  const add = (n, box, org) => { const u = { uBox: { value: V3(box) }, uOrg: { value: new THREE.Vector3() }, uVel: vel, uCamV, uGain, uShut }; const o = inst(n, [['aS', seeds(n), 4]], raw(S.SNIEG_V, S.SNIEG_F, u), fx); sniegi.push({ o, n, u, box, org }); };
  add(52000, [22, 13, 22], null); add(16000, [7, 5, 7], null); for (const i of [0, 1, 2, 3]) { const p = LAMPY[i].p, h = p[1] + .6; add(i === 3 ? 7000 : 11000, [11, h, 11], [p[0] - 5.5, p[1] + .9 - h, p[2] - 5.5]); }
  const L = [], K = []; for (const l of LAMPY) { L.push(...l.p); const s = l.k === 'uliczna' ? 150 : 95; K.push(l.c[0] * s, l.c[1] * s, l.c[2] * s, l.k === 'uliczna' ? .16 : .13); } for (const p of M.wejscia) { L.push(...p); K.push(26, 14, 6, .06); }
  for (const [x, z] of LATARNIE) { L.push(x, 7.9, z); K.push(...ciepla([120, 79, 46]), .16); }
  // odległe światła miasta między blokami
  for (let i = 0; i < 46; i++) { const a = rnd() * 6.283, r = (DRUGA ? 230 : 120) + rnd() * 130; const w = rnd(); L.push((DRUGA ? 0 : 22) + Math.cos(a) * r, 1.5 + rnd() * 9, (DRUGA ? 55 : 25) + Math.sin(a) * r); const s = 10 + 26 * rnd(); K.push(...(w < .7 ? [s, s * .6, s * .3] : w < .88 ? [s, s * .86, s * .66] : [s * .55, s * .8, s]), .16); }
  const pk = inst(L.length / 3, [['aL', new Float32Array(L), 3], ['aK', new Float32Array(K), 4]], raw(S.PUNKT_V, S.PUNKT_F), fx);
  const G = [[-.32, .13, 0, .08], [-.55, .055, 0, .55], [-.78, .22, 1, .62], [-1.05, .34, 0, .70], [-1.28, .10, 0, .30], [-1.55, .62, 1, .02], [.42, .045, 0, .45], [.66, .09, 0, .92], [1.55, .30, 0, .60], [-.16, .32, 2, .10], [-2.0, .95, 0, .66]], gL = [], gK = [], gG = [], str = [.022, .055, .010, .005, .038, .006, .06, .028, .005, .008, .0025];
  LAMPY.slice(0, 6).forEach((l) => G.forEach((g, i) => { gL.push(...l.p); gK.push(l.c[0] * str[i] * 5, l.c[1] * str[i] * 5, l.c[2] * str[i] * 5, .16); gG.push(...g); }));
  return [pk, inst(gG.length / 4, [['aL', new Float32Array(gL), 3], ['aK', new Float32Array(gK), 4], ['aG', new Float32Array(gG), 4]], raw(S.DUCH_V, S.DUCH_F), fl)];
}

// ---------------------------------------------------------------- potok obrazu
const fsG = new THREE.BufferGeometry(); fsG.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3)); const fsS = new THREE.Scene(), fsM = new THREE.Mesh(fsG); fsM.frustumCulled = false; fsS.add(fsM); const fsC = new THREE.Camera();
let P = {}, R = {}, bl = [], sm = [], W = 0, HH = 0;
const full = (f, u, common = true) => new THREE.ShaderMaterial({ glslVersion: THREE.GLSL3, vertexShader: S.FS_V, fragmentShader: (common ? S.COMMON : 'precision highp float; precision highp int; precision highp sampler2D;\n') + f, uniforms: u, depthTest: false, depthWrite: false });
const pass = (m, rt) => { fsM.material = m; gl.setRenderTarget(rt); gl.render(fsS, fsC); };
const v2 = () => ({ value: new THREE.Vector2() }), t_ = () => ({ value: null }), f_ = (v) => ({ value: v });
function post() {
  P.mgla = full(zBlaskM(zReflM(S.MGLA_F)), { ...U, tC: t_(), uRight: f_(new THREE.Vector3()), uUp: f_(new THREE.Vector3()), uFwd: f_(new THREE.Vector3()), uTan: v2(), uFog: f_(1) }); P.pol = full(S.POL_F, { ...U, tC: t_(), uPx: v2() }); P.dof = full(S.DOF_F, { tC: t_(), uPx: v2(), uMax: f_(10), uSq: U.uSq, uAsp: f_(2.39), uN: f_(110) }, false); P.dofb = full(S.DOFB_F, { tC: t_(), uPx: v2() }, false);
  P.zloz = full(S.ZLOZ_F, { ...U, tC: t_(), tB: t_() }); P.down = full(S.DOWN_F, { tC: t_(), uPx: v2(), uFirst: f_(0) }, false); P.up = full(S.UP_F, { tC: t_(), tB: t_(), uPx: v2(), uW: f_(.6) }, false); P.s0 = full(S.SMUGA0_F, { tC: t_(), uPx: v2() }, false); P.sd = full(S.SMUGAD_F, { tC: t_(), uPx: v2() }, false); P.su = full(S.SMUGAU_F, { tC: t_(), tB: t_(), uPx: v2() }, false);
  P.fin = full(SG.FINAL_F, { tC: t_(), tBl: t_(), tHal: t_(), tSm: t_(), tDu: t_(), tSn: t_(), uRes: U.uRes, uExp: f_(1), uFl: f_(1), uSm: f_(1), uBl: f_(.1), uGr: f_(.05), uCA: f_(.003), uDi: f_(.035), uFade: f_(0), uVig: f_(1), uTime: U.uTime }, false); P.smu = full(SG.SMUGA_F, { ...U, tC: t_(), tA: t_(), uRe: f_(new THREE.Matrix4()), uSt: f_(0), uAsp: f_(1.78), uIle: f_(14) }); P.af = full(S.AF_F, { ...U, uP: f_(new THREE.Vector2(.5, .5)) });
}
export function cele(w, h) {
  for (const r of [...Object.values(R), ...bl, ...sm]) { r.depthTexture?.dispose(); r.dispose(); } W = w; HH = h; const mk = (a, b, o = {}) => new THREE.WebGLRenderTarget(Math.max(1, a | 0), Math.max(1, b | 0), { type: HF, depthBuffer: false, generateMipmaps: false, ...o });
  const dt = new THREE.DepthTexture(w, h, THREE.FloatType); dt.format = THREE.DepthFormat; R.a = mk(w, h, { samples: Math.min(JAK.msaa, gl.capabilities.maxSamples), depthBuffer: true, depthTexture: dt }); R.b = mk(w, h); R.c = mk(w, h); const a = w >> 1, b = h >> 1; R.h = mk(a, b, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter }); R.d = mk(a, b); R.e = mk(a, b); R.du = mk(w / 3, h / 3); R.sn = mk(w / 2, h / 2); R.af = new THREE.WebGLRenderTarget(1, 1, { type: THREE.FloatType, depthBuffer: false });
  bl = []; for (let i = 1; i < 8; i++) bl.push(mk(w >> i, h >> i)); for (let i = 1; i < 7; i++) bl.push(mk(w >> i, h >> i)); sm = []; for (let i = 0; i < 9; i++) sm.push(mk(w >> (i + 1), h >> 2)); for (let i = 0; i < 8; i++) sm.push(mk(w >> (i + 1), h >> 2)); U.uRes.value.set(w, h);
}
// Druga mapa ma 25 latarni, a shadery liczą 11: zepsuta zawsze siedzi na swoim miejscu, reszta to najbliższe graczowi; ostatnie z nich wygasają, zanim ustąpią miejsca następnym.
function wybierzLampy() {
  const x = cam.position.x, z = cam.position.z, q = 1 / (4 * Math.PI ** 2), r = LAMPY.filter((l, i) => i !== ZEPSUTA); for (const l of r) l.od = Math.hypot(l.p[0] - x, l.p[2] - z); r.sort((a, b) => a.od - b.od); const kon = r[10].od;
  for (let i = 0, j = 0; i < 11; i++) { if (i === ZEPSUTA) continue; const l = r[j++], t = Math.min(1, Math.max(0, (kon - l.od) / (kon * .16))), w = l.w = t * t * (3 - 2 * t); LAMPY_TU[i] = l; U.uLampP.value[i].set(...l.p); U.uLampC.value[i].set(l.c[0] * l.P * q * w, l.c[1] * l.P * q * w, l.c[2] * l.P * q * w, l.k === 'uliczna' ? 1 : 0); }
}
const uz = new THREE.Vector3(), ax = new THREE.Vector3(), ay = new THREE.Vector3();
export function rysuj(dt = 0) {
  gl.info.reset(); if (DRUGA) wybierzLampy(); U.uCam.value.copy(cam.position); const ty = Math.tan(cam.fov * Math.PI / 360), tx = ty * cam.aspect; U.uPix.value = 2 * ty / HH; U.uFpx.value = HH / (2 * ty); const s = O.ostr, fm = ST.mm / 1000; U.uFoc.value.set(fm / ST.f * fm / Math.max(.05, s - fm) / .036 * W / 2, s, W / 26);
  wybierzShadery(); gl.setRenderTarget(R.a); gl.clear(true, true, false); gl.render(scene, cam); U.tD.value = R.a.depthTexture;
  let u = P.mgla.uniforms; u.tC.value = R.a.texture; cam.matrixWorld.extractBasis(ax, ay, uz); u.uRight.value.copy(ax); u.uUp.value.copy(ay); u.uFwd.value.copy(uz).negate(); u.uTan.value.set(tx, ty); u.uFog.value = .55 + .55 * ST.snieg; pass(P.mgla, R.b);
  // rozmycie głębi: promień z najbliższego przedmiotu (dłonie), a próbek tyle, ile ten promień potrzebuje; na niskim poziomie tylko przy oglądaniu z bliska
  const K = U.uFoc.value, mx = Math.min(K.z * .5, Math.max(1.5, Math.max(K.x, K.x * Math.abs(.4 - s) / .4 * U.uBlisko.value) * .5)); let C = R.b; if (JAK.gleb || U.uBlisko.value > .5) {
  u = P.pol.uniforms; u.tC.value = R.b.texture; u.uPx.value.set(1 / W, 1 / HH); pass(P.pol, R.h); u = P.dof.uniforms; u.tC.value = R.h.texture; u.uPx.value.set(2 / W, 2 / HH); u.uMax.value = mx; u.uN.value = Math.round(Math.min(JAK.n, Math.max(14, mx * mx * 3))); pass(P.dof, R.d); u = P.dofb.uniforms; u.tC.value = R.d.texture; u.uPx.value.set(2 / W, 2 / HH); pass(P.dofb, R.e);
  u = P.zloz.uniforms; u.tC.value = R.b.texture; u.tB.value = R.e.texture; pass(P.zloz, R.c); C = R.c; }
  // rozmycie w ruchu: gdzie ten punkt świata był w poprzedniej klatce (gdy gra stoi na pauzie, zostaje ostatnie)
  vpT.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); if (dt > 0) { P.smu.uniforms.uRe.value.multiplyMatrices(ostP.distanceTo(cam.position) < 1 ? vpP : vpT, vpI.copy(vpT).invert()); P.smu.uniforms.uSt.value = ST.smuga * Math.min(2.2, .025 / dt); vpP.copy(vpT); ostP.copy(cam.position); }
  if (ST.smuga > .01 && JAK.sm) { u = P.smu.uniforms; u.uIle.value = JAK.sm; u.tC.value = C.texture; u.tA.value = R.a.texture; u.uAsp.value = W / HH; C = C === R.c ? R.b : R.c; pass(P.smu, C); }
  const box = sniegi; for (const q of box) { q.o.visible = ST.snieg > .01; q.o.geometry.instanceCount = q.n * Math.min(1, ST.snieg / 1.6) * JAK.sn; q.org ? q.u.uOrg.value.set(...q.org) : q.u.uOrg.value.copy(cam.position).addScaledVector(uz, -q.box[2] * .36).sub(uv3.set(q.box[0] / 2, q.box[1] / 2, q.box[2] / 2)); }
  gl.setRenderTarget(C); gl.render(fx, cam); OBK.uAsp.value = W / HH; gl.setRenderTarget(R.sn); gl.clear(true, false, false); gl.render(OBK.szklo, fsC); gl.setRenderTarget(R.du); gl.clear(true, false, false); if (ST.flary > .01) gl.render(fl, cam);
  u = P.down.uniforms; for (let i = 0; i < 7; i++) { const src = i ? bl[i - 1] : C; u.tC.value = src.texture; u.uPx.value.set(1 / src.width, 1 / src.height); u.uFirst.value = i ? 0 : 1; pass(P.down, bl[i]); }
  u = P.up.uniforms; for (let i = 5; i >= 0; i--) { const src = i === 5 ? bl[6] : bl[7 + i + 1]; u.tC.value = src.texture; u.tB.value = bl[i].texture; u.uPx.value.set(1 / src.width, 1 / src.height); u.uW.value = .62; pass(P.up, bl[7 + i]); }
  u = P.s0.uniforms; u.tC.value = C.texture; u.uPx.value.set(1 / W, 1.3 / HH); pass(P.s0, sm[0]); u = P.sd.uniforms; for (let i = 1; i < 9; i++) { u.tC.value = sm[i - 1].texture; u.uPx.value.set(1 / sm[i - 1].width, 0); pass(P.sd, sm[i]); } u = P.su.uniforms; for (let i = 7; i >= 0; i--) { const src = i === 7 ? sm[8] : sm[9 + i + 1]; u.tC.value = src.texture; u.tB.value = sm[i].texture; u.uPx.value.set(1 / src.width, 0); pass(P.su, sm[9 + i]); }
  u = P.fin.uniforms; u.tC.value = C.texture; u.tSn.value = R.sn.texture; u.tBl.value = bl[7].texture; u.tHal.value = bl[9].texture; u.tSm.value = sm[9].texture; u.tDu.value = R.du.texture; u.uExp.value = 2 ** ST.eksp * 2.15; u.uFl.value = ST.flary; u.uSm.value = .20 * ST.flary; u.uBl.value = .05 + .05 * ST.flary; u.uGr.value = .055 * ST.ziarno; pass(P.fin, null);
}
const uv3 = new THREE.Vector3(), afb = new Float32Array(4);
const mierz = (x, y) => { P.af.uniforms.uP.value.set(x, y); pass(P.af, R.af); gl.readRenderTargetPixels(R.af, 0, 0, 1, 1, afb); return Math.min(150, Math.max(.45, afb[0])); };

export const ST = { smuga: 0, mm: 22, f: 1.2, snieg: 1, flary: 1, eksp: 0, ziarno: 1 }, O = { ostr: 20, cel: 20 };
export { JAK };
const vpT = new THREE.Matrix4(), vpP = new THREE.Matrix4(), vpI = new THREE.Matrix4(), ostP = new THREE.Vector3(0, 1e9, 0);
const prev = new THREE.Vector3(), pp = new THREE.Vector3(), q0 = new THREE.Quaternion();
export function ruchKamery(dt) { if (dt > 0) { pp.copy(cam.position).sub(prev).divideScalar(dt); if (pp.length() > 25) pp.set(0, 0, 0); uCamV.value.copy(pp).applyQuaternion(q0.copy(cam.quaternion).invert()); } prev.copy(cam.position); }
export const fade = (v) => { P.fin.uniforms.uFade.value = v; }, winieta = (v) => { P.fin.uniforms.uVig.value = v; }, CAM = cam;
export function rozmiar(force) {
  const [vw, vh] = wym(), pr = Math.max(1, Math.min(devicePixelRatio, 2)) * JAK.sk; let w = Math.round(vw * pr), h = Math.round(vh * pr); const mx = JAK.w; if (w > mx) { h = Math.round(h * mx / w); w = mx; } w = Math.max(64, w & ~1); h = Math.max(64, h & ~1); canvas.style.width = vw + 'px'; canvas.style.height = vh + 'px'; if (!force && w === W && h === HH) return; gl.setPixelRatio(1); gl.setSize(w, h, false); cam.aspect = w / h; cele(w, h);
}
// jasność wypalonego światła na śniegu w punkcie (do cieni i odbicia od podłoża)
export const naGorce = (x, z) => x >= H.x0 && x < H.x0 + H.s && -z >= H.y0 && -z < H.y0 + H.s;
export function swiatloGruntu(x, z, o) { const c = naGorce(x, z), T = c ? H : POD, W = c ? OSW : POD.osw, e = 680 / T.s, i = Math.max(0, Math.min(679, (x - T.x0) * e | 0)), j = Math.max(0, Math.min(679, (-z - T.y0) * e | 0)), p = (j * 680 + i) * 4, d = W.d, k = migGrunt(x, wys(x, z), z), f = (v) => (v / 255) ** 3 * W.s * k; o[0] = f(d[p]); o[1] = f(d[p + 1]); o[2] = f(d[p + 2]); return cieplo(o); }
const kompiluj = (L) => { const q = new THREE.Group(); for (const [m, g = PUSTA] of L) q.add(new THREE.Mesh(g, m)); gl.setRenderTarget(R.a); return gl.compileAsync(q, cam, scene); };
export async function rozgrzej() { gl.setRenderTarget(R.a); const a = gl.compileAsync(scene, cam); await Promise.all([a, kompiluj(WAR.map((m) => [m]))]); if (!gl.extensions.has('KHR_parallel_shader_compile')) await dograj(); }
/** Breja na drodze, skocznia i lakier aut to shadery, które przy pierwszej wizycie kompilują się po kilka-kilkanaście sekund: do tego czasu w ich miejscu jest prostsza wersja, a gra już działa. */
export const dograj = () => Promise.all(CIEZKIE.map(async (L, i) => { if (L.length && !jest[i]) await kompiluj(L); jest[i] = true; }).concat(NIECH.splice(0).map(async ([m, g, f]) => { await kompiluj([[m, g]]); f(); })));
const NIECH = []; export const wTle = (m, g, gdyGotowe) => NIECH.push([m, g, gdyGotowe]);
export const obraz = async (id, kafel = false) => { const bm = await obrazek(b64(id), /siatka|gasnie/.test(id) ? 1 : 2), t = new THREE.Texture(bm); t.flipY = false; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; if (kafel) t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = 8; t.colorSpace = THREE.NoColorSpace; t.needsUpdate = true; gl.initTexture(t); return t; };
export const wymiary = () => ({ W, HH, info: gl.info.render });
