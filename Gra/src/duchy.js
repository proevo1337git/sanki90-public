// Duchy: świetliste sanki innych graczy, które jadą obok swoją prawdziwą trasą. Tu jest nagrywanie zjazdu, zapis w paru setkach bajtów, wybór rywala i rysowanie.
import * as THREE from 'three';
import * as SG from './shadery_gry.js';
import { fx, raw, V3, cam, wys, LAMPY } from './scena.js';
import { Sanki } from './fizyka.js';
import { tl } from './jezyk.js';
const lim = (v, a, b) => Math.min(b, Math.max(a, v)), gl3 = (t) => { t = lim(t, 0, 1); return t * t * (3 - 2 * t); }, kat = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const KROK = .2, MAKS = 300, BLISKO = 12, OD = 250, ADRES = /^https?:$/.test(location.protocol) ? new URL('api/duchy', location.href.split(/[?#]/)[0]).href : null;
// zapis: duch { p, t } mój najlepszy nagrany zjazd, rywal: nick wybrany z listy, bezDuchow
let zapis = null, zapisz = null, lista = [], R = null, rywal = null; const sloty = [], P = new Sanki(wys, null);

// ---------------------------------------------------------------- nagrywanie i zapis trasy
/** Ten sam układ bajtów czyta serwer (trasa_z w Serwer/rekordy.py): 1 = na brzuchu, start x i z w cm, kurs; potem próbki co 0,2 s. Błąd zaokrąglenia przechodzi na następną próbkę. */
export function nagraj(S, brz) { R = { t: 0, n: 0, b: [brz ? 1 : 0], x: Math.round(S.x * 100) / 100, z: Math.round(S.z * 100) / 100, k: Math.round(kat(S.kurs) * 1e4) / 1e4, o: stan3(S) }; for (const v of [R.x * 100, R.z * 100, R.k * 1e4]) { const i = Math.round(v); R.b.push(i & 255, i >> 8 & 255); } }
const stan3 = (S) => ({ x: S.x, z: S.z, k: S.kurs, l: S.lot ? Math.max(0, S.y - S.podloze().y) : 0 });
function probka(a) { const q = (v, e) => lim(Math.round(v / e), -127, 127), dx = q(a.x - R.x, .02), dz = q(a.z - R.z, .02), dk = q(kat(a.k - R.k), 1 / 128); R.x += dx * .02; R.z += dz * .02; R.k += dk / 128; R.b.push(dx & 255, dz & 255, lim(Math.round(a.l / .02), 0, 255), dk & 255); R.n++; }
export function nagrywaj(dt, S) {
  if (!R || dt <= 0) return; const a = R.o, b = stan3(S), t0 = R.t; R.t += dt; R.o = b;
  for (let n = Math.floor(t0 / KROK) + 1; n * KROK <= R.t; n++) { const f = (n * KROK - t0) / dt; probka({ x: a.x + (b.x - a.x) * f, z: a.z + (b.z - a.z) * f, k: a.k + kat(b.k - a.k) * f, l: a.l + (b.l - a.l) * f }); }
}
/** Koniec zjazdu: gotowa trasa jako tekst albo null. */
export function zakoncz(S) { if (!R) return null; const r = R; if (r.n < MAKS) probka(stan3(S)); R = null; return r.n < 2 || r.n >= MAKS ? null : btoa(String.fromCharCode(...r.b)); }
const odczytaj = (t) => {
  try {
    const b = Uint8Array.from(atob(t), (c) => c.charCodeAt(0)), d = new DataView(b.buffer), n = (b.length - 7) / 4; if (n < 2 || n % 1) return null; const o = { brz: b[0] & 1, n, x: [d.getInt16(1, true) / 100], z: [d.getInt16(3, true) / 100], k: [d.getInt16(5, true) / 1e4], l: [0] };
    for (let i = 0; i < n; i++) { const p = 7 + i * 4; o.x.push(o.x[i] + d.getInt8(p) * .02); o.z.push(o.z[i] + d.getInt8(p + 1) * .02); o.l.push(b[p + 2] * .02); o.k.push(o.k[i] + d.getInt8(p + 3) / 128); } return o;
  } catch { return null; }
};
const cr = (a, t) => { const i = Math.min(a.length - 2, Math.floor(t)), f = t - i, p1 = a[i], p2 = a[i + 1], p0 = a[i - 1] ?? 2 * p1 - p2, p3 = a[i + 2] ?? p2; return p1 + .5 * f * (p2 - p0 + f * (2 * p0 - 5 * p1 + 4 * p2 - p3 + f * (3 * (p1 - p2) + p3 - p0))); };

// ---------------------------------------------------------------- kto jedzie
export const pobierz = async () => { if (!ADRES || !zapis || zapis.bezDuchow) return; try { const r = await fetch(ADRES + (zapis.rywal ? '?kto=' + encodeURIComponent(zapis.rywal) : ''), { cache: 'no-store', signal: AbortSignal.timeout(8000), ...(zapis.id && { headers: { 'X-Gracz': zapis.id } }) }), d = await r.json(); if (r.ok && Array.isArray(d.duchy)) przyjmij(d.duchy); } catch { /* zostają poprzednie */ } };
export const przyjmij = (l) => { lista = l.map((d) => ({ ...d, tr: odczytaj(d.t) })).filter((d) => d.tr).sort((a, b) => b.p - a.p); };
const moj = () => { const d = zapis.duch, tr = d && odczytaj(d.t); return tr ? { n: null, p: d.p, tr, ja: 1 } : null; };
export const wybrany = () => zapis?.rywal ? lista.find((d) => d.n === zapis.rywal) || null : null;
/** Rywal: wskazany z listy, a jak go nie ma, to najbliższy nad moim wynikiem spośród ruszających niedaleko; prowadzący dostaje własny zjazd. Drugi duch to najlepszy z ruszających niedaleko. */
export function dobierz(x, z) {
  if (zapis.bezDuchow) return []; const blisko = (d) => Math.hypot(d.tr.x[0] - x, d.tr.z[0] - z) < BLISKO, l = lista.filter(blisko), ja = moj(), od = Math.max(OD, ja?.p ?? zapis.rek[0]?.p ?? 0), wyzej = l.filter((d) => d.p > od), w = wybrany() || wyzej[wyzej.length - 1] || (ja && blisko(ja) ? ja : null) || l[0], o = w ? [w] : []; if (wyzej[0] && wyzej[0].n !== w?.n) o.push(wyzej[0]); return o;
}
/** Zapamiętuje mój zjazd do ścigania się z samym sobą. */
export const zapamietaj = (p, t) => { if (t && p > (zapis.duch?.p || 0)) { zapis.duch = { p, t }; zapisz(); } };
export const start = (S) => { nagraj(S, S.brz); const l = dobierz(S.x, S.z); rywal = l[0] || null; sloty.forEach((s, i) => { s.d = l[i] || null; s.t = 0; s.czeka = false; if (s.d) podpis(s, s.d); }); };
export const zKim = () => rywal;
export const zgas = () => { R = null; rywal = null; for (const s of sloty) { s.d = null; s.g.visible = false; } };

// ---------------------------------------------------------------- wygląd
const DUCH_V = /* glsl */`
in vec3 p0; in vec4 n0; out vec3 vP; out vec3 vN; out vec3 vL; out float vD; uniform mat4 modelMatrix,viewMatrix,projectionMatrix; uniform vec3 uL0,uH0;
void main(){ vL=mix(uL0,uH0,p0); vec4 w=modelMatrix*vec4(vL,1.); vP=w.xyz; vN=mat3(modelMatrix)*n0.xyz; vec4 c=viewMatrix*w; vD=-c.z; gl_Position=projectionMatrix*c; }`;
// sam brzeg świeci mocniej, a przy krawędzi sylwetki gaśnie, żeby nie było schodków; w środku iskrzy śnieg
const DUCH_F = /* glsl */`
in vec3 vP; in vec3 vN; in vec3 vL; in float vD; out vec4 o; uniform vec2 uRes; uniform float uA,uMoc,uFaza; uniform vec3 uBar;
void main(){ vec3 V=normalize(uCam-vP); float nv=abs(dot(normalize(vN),V)); float r=pow(1.-nv,2.2)*smoothstep(.0,.30,nv);
  float m=fbm(vL.xy*5.+vec2(uFaza,-uTime*.35))*fbm(vL.zy*6.+vec2(-uTime*.22,uFaza)); vec3 q=floor(vL*120.); vec3 h=h33(q+uFaza); float g=step(.985,h.x)*pow(.5+.5*sin(uTime*(3.+5.*h.y)+h.z*40.),6.);
  float dz=lin(texture(tD,gl_FragCoord.xy/uRes).r); float a=uA*smoothstep(0.,.05,dz-vD+.03);
  o=vec4(uBar*uMoc*a*(.03+.34*m+1.5*r+.9*g*(.2+m)),1.); }`;
const NAPIS_V = /* glsl */`in vec3 position; out vec2 vU; out float vD; uniform mat4 viewMatrix,projectionMatrix; uniform vec3 uP; uniform vec2 uW; void main(){ vU=position.xy*.5+.5; vec4 c=viewMatrix*vec4(uP,1.); c.xy+=position.xy*uW; vD=-c.z; gl_Position=projectionMatrix*c; }`;
const NAPIS_F = /* glsl */`in vec2 vU; in float vD; out vec4 o; uniform sampler2D uT; uniform float uA; uniform vec3 uBar; uniform vec2 uRes; void main(){ float dz=lin(texture(tD,gl_FragCoord.xy/uRes).r); float t=texture(uT,vU).r; o=vec4(mix(uBar,vec3(1.),.45)*t*uA*mix(.28,1.,smoothstep(-.3,.3,dz-vD)),1.); }`;

// chłopiec z miękko zlanych brył, w układzie sanek (przód to -z): na siedząco i na brzuchu
const KSZT = [
  [[0, .40, .30, .150, 0, .62, .35, .150], [0, .62, .35, .135, 0, .70, .345, .080], [0, .865, .33, .118, 0, .885, .335, .118], [0, .945, .34, .108, 0, .985, .345, .070], [0, 1.045, .35, .038, 0, 1.05, .35, .038], ...[-1, 1].flatMap((s) => [[s * .145, .635, .335, .072, s * .235, .47, .17, .058], [s * .235, .47, .17, .056, s * .125, .43, -.08, .048], [s * .105, .43, -.11, .050, s * .10, .425, -.15, .046], [s * .090, .385, .24, .088, s * .135, .535, -.075, .070], [s * .135, .535, -.075, .068, s * .118, .365, -.34, .056], [s * .118, .335, -.36, .050, s * .125, .330, -.52, .046]])],
  [[0, .385, .45, .140, 0, .43, .04, .148], [0, .45, .0, .100, 0, .52, -.08, .085], [0, .56, -.13, .116, 0, .565, -.15, .114], [0, .635, -.10, .100, 0, .665, -.07, .070], [0, .725, -.04, .038, 0, .728, -.04, .038], ...[-1, 1].flatMap((s) => [[s * .15, .43, -.02, .070, s * .285, .345, -.17, .056], [s * .285, .345, -.17, .054, s * .222, .285, -.44, .046], [s * .222, .285, -.47, .048, s * .215, .282, -.51, .044], [s * .080, .375, .48, .085, s * .100, .345, .82, .066], [s * .100, .345, .82, .062, s * .105, .33, 1.10, .050], [s * .105, .31, 1.13, .048, s * .115, .24, 1.20, .044]])]];
/** Siatka z pola odległości: jeden wierzchołek na komórkę, przez którą przechodzi powierzchnia, normalne z gradientu. */
function wyrzezb(K) {
  const e = .024, lo = [9, 9, 9], hi = [-9, -9, -9]; for (const k of K) for (const o of [0, 4]) for (let q = 0; q < 3; q++) { lo[q] = Math.min(lo[q], k[o + q] - k[o + 3] - .05); hi[q] = Math.max(hi[q], k[o + q] + k[o + 3] + .05); }
  const f = (x, y, z) => { let d = 9; for (const k of K) { const ax = k[4] - k[0], ay = k[5] - k[1], az = k[6] - k[2], px = x - k[0], py = y - k[1], pz = z - k[2], h = lim((px * ax + py * ay + pz * az) / (ax * ax + ay * ay + az * az), 0, 1), c = Math.hypot(px - ax * h, py - ay * h, pz - az * h) - k[3] - (k[7] - k[3]) * h, w = Math.max(.045 - Math.abs(d - c), 0) / .045; d = Math.min(d, c) - w * w * .011; } return d; };
  const N = [0, 1, 2].map((q) => Math.ceil((hi[q] - lo[q]) / e) + 1), [a, b, c] = N, D = new Float32Array(a * b * c), id = new Int32Array(a * b * c).fill(-1), pz = [], nr = [], I = [], at = (i, j, k) => (k * b + j) * a + i;
  for (let k = 0; k < c; k++) for (let j = 0; j < b; j++) for (let i = 0; i < a; i++) D[at(i, j, k)] = f(lo[0] + i * e, lo[1] + j * e, lo[2] + k * e);
  for (let k = 0; k < c - 1; k++) for (let j = 0; j < b - 1; j++) for (let i = 0; i < a - 1; i++) {
    let n = 0, x = 0, y = 0, z = 0; for (let q = 0; q < 12; q++) { const o = q >> 2, u = q & 1, v = q >> 1 & 1, A = [0, 0, 0], B = [0, 0, 0]; A[(o + 1) % 3] = B[(o + 1) % 3] = u; A[(o + 2) % 3] = B[(o + 2) % 3] = v; B[o] = 1; const p = D[at(i + A[0], j + A[1], k + A[2])], r = D[at(i + B[0], j + B[1], k + B[2])]; if (p < 0 === r < 0) continue; const t = p / (p - r); x += A[0] + (B[0] - A[0]) * t; y += A[1] + (B[1] - A[1]) * t; z += A[2] + (B[2] - A[2]) * t; n++; }
    if (!n) continue; const X = lo[0] + (i + x / n) * e, Y = lo[1] + (j + y / n) * e, Z = lo[2] + (k + z / n) * e, h = .012, g = [f(X + h, Y, Z) - f(X - h, Y, Z), f(X, Y + h, Z) - f(X, Y - h, Z), f(X, Y, Z + h) - f(X, Y, Z - h)], l = Math.hypot(...g) || 1; id[at(i, j, k)] = pz.length / 3; pz.push(X, Y, Z); nr.push(g[0] / l, g[1] / l, g[2] / l, 0);
  }
  for (let k = 1; k < c - 1; k++) for (let j = 1; j < b - 1; j++) for (let i = 1; i < a - 1; i++) { const p = D[at(i, j, k)] < 0; for (const [q, d1, d2] of [[[1, 0, 0], [0, 1, 0], [0, 0, 1]], [[0, 1, 0], [0, 0, 1], [1, 0, 0]], [[0, 0, 1], [1, 0, 0], [0, 1, 0]]]) { if (p === D[at(i + q[0], j + q[1], k + q[2])] < 0) continue; const w = (u, v) => id[at(i - d1[0] * u - d2[0] * v, j - d1[1] * u - d2[1] * v, k - d1[2] * u - d2[2] * v)], [A, B, C, E] = [w(1, 1), w(0, 1), w(0, 0), w(1, 0)]; p ? I.push(A, B, C, A, C, E) : I.push(A, C, B, A, E, C); } }
  const g = new THREE.BufferGeometry(); g.setAttribute('p0', new THREE.BufferAttribute(new Float32Array(pz), 3)); g.setAttribute('n0', new THREE.BufferAttribute(new Float32Array(nr), 4)); g.setAttribute('position', g.getAttribute('p0')); g.setIndex(I); return g;
}
export function przygotuj(sanie, z, f) {
  zapis = z; zapisz = f; const s = sanie.children.find((o) => o.isMesh), chl = KSZT.map(wyrzezb), kw = new THREE.BufferGeometry(); kw.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, -1, 0, 1, 1, 0, -1, 1, 0]), 3));
  // barwa z latarni na podwórku, trochę rozjaśniona, żeby duch odcinał się od oświetlonego śniegu
  const l = LAMPY[0].c, mx = Math.max(...l), uBar = { value: V3(l.map((v) => v / mx * .82 + .18)) };
  for (let i = 0; i < 2; i++) {
    const g = new THREE.Group(), uA = { value: 0 }, uMoc = { value: i ? .24 : .32 }, uFaza = { value: 3.7 + i * 11 }, m = (geo, u) => { const o = new THREE.Mesh(geo, raw(DUCH_V, DUCH_F, { uA, uMoc, uFaza, uBar, ...u }, { side: THREE.FrontSide })); o.frustumCulled = false; g.add(o); return o; }; m(s.geometry, { uL0: s.material.uniforms.uL0, uH0: s.material.uniforms.uH0 });
    const c = chl.map((q) => m(q, { uL0: { value: V3([0, 0, 0]) }, uH0: { value: V3([1, 1, 1]) } })), cv = Object.assign(document.createElement('canvas'), { width: 1024, height: 224 }), T = new THREE.CanvasTexture(cv); T.colorSpace = THREE.NoColorSpace; T.generateMipmaps = true; T.minFilter = THREE.LinearMipmapLinearFilter; T.anisotropy = 4;
    const un = { uT: { value: T }, uBar, uA: { value: 0 }, uP: { value: V3([0, 0, 0]) }, uW: { value: new THREE.Vector2(1, .2) } }, n = new THREE.Mesh(kw, raw(NAPIS_V, NAPIS_F, un)); n.frustumCulled = false; g.visible = n.visible = false; fx.add(g, n); sloty.push({ g, c, cv, T, un, n, uA, d: null, t: 0, tekst: '' });
  }
  document.fonts?.load('700 90px Montserrat').catch(() => {});
}
function podpis(s, d) {
  const a = d.ja ? tl('Twój najlepszy') : d.n, b = `${d.p} ${tl('pkt')}`; if (s.tekst === a + b) return; s.tekst = a + b; const c = s.cv.getContext('2d'); c.globalCompositeOperation = 'source-over'; c.fillStyle = '#000'; c.fillRect(0, 0, 1024, 224); c.fillStyle = '#fff'; c.textAlign = 'center'; c.textBaseline = 'alphabetic'; c.font = '700 96px Montserrat, sans-serif'; c.fillText(a, 512, 106, 1000); c.font = '700 58px Montserrat, sans-serif'; c.fillText(b, 512, 188, 1000); s.T.needsUpdate = true;
}
const e = new THREE.Euler(0, 0, 0, 'YXZ');
/** Co klatkę: tj to czas mojego zjazdu, a poza zjazdem czeka tylko rywal wskazany z listy, na swoim starcie. */
export function krok(dt, stan) {
  const jedzie = stan === 'zjazd' || stan === 'koniec'; if (!jedzie && stan !== 'wskok') { const w = stan === 'idzie' && !zapis.bezDuchow ? wybrany() : null; sloty.forEach((s, i) => { s.d = i ? null : w; s.t = 0; s.czeka = true; if (s.d) podpis(s, s.d); }); }
  for (const s of sloty) {
    const d = s.d; s.g.visible = s.n.visible = !!d; if (!d) { s.uA.value = 0; continue; } if (jedzie) s.t += dt; const T = d.tr, t = Math.min(T.n, s.t / KROK), po = s.t - T.n * KROK;
    P.x = cr(T.x, t); P.z = cr(T.z, t); P.kurs = cr(T.k, t); const p = P.podloze(), l = Math.max(0, cr(T.l, t)); s.g.position.set(P.x, p.y + l + .004, P.z); s.g.rotation.copy(e.set(Math.atan(p.gp), P.kurs, Math.atan(p.gb) - (l > .05 ? 0 : lim((T.k[Math.min(T.n, Math.floor(t) + 1)] - T.k[Math.floor(t)]) * -.25, -.12, .12)))); s.c[0].visible = !T.brz; s.c[1].visible = !!T.brz;
    // tuż przy kamerze duch znika, żeby nie zasłaniał drogi; po swoim zjeździe zostaje na chwilę i gaśnie
    const sx = Math.sin(P.kurs), cz = Math.cos(P.kurs), dx = cam.position.x - P.x, dz = cam.position.z - P.z, u = lim(dx * sx + dz * cz, -.6, T.brz ? 1.2 : .4), o = Math.hypot(dx, dz), a = gl3((Math.hypot(dx - sx * u, dz - cz * u) - .95) / 1.3) * gl3((75 - o) / 25) * (po > 0 ? gl3((3.2 - po) / 1.4) : 1) * (s.czeka ? .7 : gl3(s.t / .5 + .35)); s.uA.value = a; s.un.uA.value = .55 * a * gl3((o - 1.6) / 1.6); const w = lim(o * .15, .55, 7); s.un.uW.value.set(w, w * 224 / 1024); s.un.uP.value.set(P.x, s.g.position.y + (T.brz ? .82 : 1.12) + w * .22, P.z); if (a < .003) s.g.visible = s.n.visible = false;
  }
}
export const T_ = { sloty, odczytaj, get lista() { return lista; } };
