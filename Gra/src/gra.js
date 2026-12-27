import * as THREE from 'three';
import { scene, $, HEAD, REDUCE, U, ST, O, JAK, cam, canvas, buduj, krok, rysuj, rozmiar, ruchKamery, fade, wys, qs, swiatloGruntu, rozgrzej, dograj, wymiary, LAMPY, LAMPY_TU, H, POD, naGorce, gl } from './scena.js';
import * as A from './aktorzy.js';
import * as D from './dzwiek.js';
import * as G from './gui.js';
import { sniegNaSzkle, platek, czyste, zasypane } from './obiektyw.js';
import { Sanki, kolizja, OCZY, SIED, punkty } from './fizyka.js';
import * as ST_ from './styl.js';
import * as UP from './upadek.js';
import * as J from './jazda.js';
import * as DT from './dotyk.js';
import * as OR from './orzelek.js';
import * as PS from './pies.js';
import * as SK from './sniezki.js';
import * as GL from './glaskanie.js';
import * as PN from './spacer.js';
import * as RK_ from './rekordy.js';
import * as DU_ from './duchy.js';
import * as BA from './balwan.js';
import * as ZN from './znajdzki.js';
import * as FA from './fajerwerki.js';
import * as JA from './jabluszko.js';
import * as NA from './nartosanki.js';
import * as GS from './gesty.js';
import { ubij as ubijTor, GK } from './skocznia.js';
import { M2, lod } from './mapa2.js';
import { tl, lb, stan, przyZmianie } from './jezyk.js';
import { poziom, zMiary } from './jakosc.js';
import { wieczorKrok, odNowa, lampa, ZEPSUTA } from './wieczor.js';

const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a, b) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, wyg = (a, b, k, dt) => a + (b - a) * (1 - Math.exp(-k * dt)), gl3 = (t) => { t = lim(t, 0, 1); return t * t * (3 - 2 * t); }, kat = (a) => Math.atan2(Math.sin(a), Math.cos(a));
const Q = () => new THREE.Quaternion(), GORA = V(0, 1, 0), eu = new THREE.Euler(0, 0, 0, 'YXZ');
// na drugiej górce nie ma jeszcze rekordów, więc ani tabeli, ani duchów
const nic = () => {}, RK = DRUGA ? { przygotuj: nic, poZjezdzie: nic } : RK_, DU = DRUGA ? { zgas: nic, start: nic, nagrywaj: nic, zakoncz: nic, zKim: nic, zapamietaj: nic, przygotuj: nic, krok: nic } : DU_;
// ---------------------------------------------------------------- stan
const START = DRUGA ? M2.START : { x: 23.6, z: 28.2, kurs: .18 }, SZCZYT = DRUGA ? M2.START : { x: 19.1, z: 12.0, kurs: Math.PI - .12 };
const g = { stan: 'menu', t: 0, czas: 20, x: START.x, z: START.z, y: 0, vx: 0, vz: 0, kurs: START.kurs, pit: -.05, kond: 1, krok: 0, noga: 1, bieg: 0, siad: 0, odk: 0, start: null, maxV: 0, dyst: 0, tStop: 0, pauza: false, wst: 0, dal: 0, upad: 0, fov: 0, proba: 0, naSzczycie: false, podp: '' };
const SN = SK.SN, GP = GL.GP, GE = GS.GE, S = new Sanki(wys, nawierzchnia), kl = new Set(); let mysz = 1, zapis = { rek: [], glos: .8, mysz: 1, ruch: REDUCE ? 0 : 1 };
try { zapis = { ...zapis, ...JSON.parse(localStorage.getItem('na-sanki') || '{}') }; } catch { /* tryb prywatny */ }
const zapisz = () => { try { localStorage.setItem('na-sanki', JSON.stringify(zapis)); } catch { /* tryb prywatny */ } };
function nawierzchnia(x, z) {
  let L = 0, q = 0, u = 0; for (const [a, b] of [[0, 0], [.12, 0], [-.12, 0], [0, .12], [0, -.12]]) {
    if (naGorce(x + a, z + b)) { const p = lim((-(z + b) - H.y0) * GK | 0, 0, 679) * 680 + lim((x + a - H.x0) * GK | 0, 0, 679); L += A.NAW.d[p * 2] / 1275; q += A.NAW.d[p * 2 + 1] / 1275; u += A.NAW.u[p] / 1275; } else { const p = poleP(x + a, z + b); L += POD.nd[p] / 1275; u += POD.u[p] / 1275; }
  } return { L, g: q, u };
}
// podwórko ma komórki 20 cm, kafel z górką 10 cm
const poleP = (x, z) => { const n = POD.nn, e = n / POD.s; return lim((-z - POD.y0) * e | 0, 0, n - 1) * n + lim((x - POD.x0) * e | 0, 0, n - 1); };
const ubij = (x, z, k) => {
  if (!naGorce(x, z)) { const p = poleP(x, z); POD.u[p] = Math.min(255, POD.u[p] + k); return; }
  const i = (x - H.x0) * GK | 0, j = (-z - H.y0) * GK | 0; for (let a = -1; a < 2; a++) for (let b = -1; b < 2; b++) { const p = (j + b) * 680 + i + a; if (p >= 0 && p < 462400) A.NAW.u[p] = Math.min(255, A.NAW.u[p] + k * (a || b ? .6 : 1)); }
};

// ---------------------------------------------------------------- sanki na sznurku (gdy idziemy)
const ciag = { x: 0, z: 0, k: 0, v: 0, q: Q(), bok: 0 }, tv = V(), tw = V(), tu = V(), tm = new THREE.Matrix4(), tq = Q();
const teren3 = (x, z, k, q, p) => { const s = Math.sin(k), c = Math.cos(k), h = (a, b) => wys(x + a * c + b * s, z - a * s + b * c), f = (h(0, -.4) + h(-.16, -.3) + h(.16, -.3)) / 3, t = (h(0, .4) + h(-.16, .3) + h(.16, .3)) / 3, l = (h(-.17, .1) + h(-.17, -.2)) / 2, r = (h(.17, .1) + h(.17, -.2)) / 2; eu.set(Math.atan((f - t) / .67), k, Math.atan((r - l) / .34)); q.setFromEuler(eu); p.set(x, (f + t) / 2 + .004, z); };
const JB = JA.JB, NB = NA.NB, inne = () => JB.jest || NB.jest, zP = V(), zQ = Q(), sznurek = (v) => { if (!JB.jest) D.raz('sznurek', v); };
// jabłuszko nie ma sznurka: niesione w ręce, a odłożone leży po prawej stronie chłopca; na lodzie sunie obok niego
function jabObok(dt) {
  const lezy = g.stan === 'poslizg' || GP.stan === 2 || GP.w > 0; ciag.v = 0; if (g.stan === 'poslizg') { const u = g.up; if (JB.w > .9) ciag.kr = (Math.random() - .5) * 3; ciag.x += u.v.x * dt; ciag.z += u.v.z * dt; ciag.k += ciag.kr * Math.min(1, Math.hypot(u.v.x, u.v.z)) * dt; } else if (JB.w > .97 && !lezy) { const s = Math.sin(g.kurs), c = Math.cos(g.kurs); ciag.x = g.x + .60 * c - .30 * s; ciag.z = g.z - .60 * s - .30 * c; ciag.k = g.kurs + .5; }
  const k = kolizja(ciag.x, ciag.z, .22); if (k) { ciag.x += k.nx * k.g; ciag.z += k.nz * k.g; }
}
function jabReka(dt) {                                             // wołane po ustawieniu dłoni
  const n = g.stan === 'idzie' && !(GP.stan === 2 || GP.w > 0); JB.w = lim(JB.w + (n ? dt / .55 : -dt / .40), 0, 1); teren3(ciag.x, ciag.z, ciag.k, zQ, zP); JA.niesione(RE[1], (g.jabH = wyg(g.jabH || 0, -.10 - .05 * (g.v || 0) + .10 * Math.sin(g.krok * Math.PI) * lim(g.v || 0, 0, 1), 7, dt)), gl3(SN.lina), kam.p, g.ry || 0, zP, zQ);
}
function sankiZa(dt) {
  if (JB.jest) return jabObok(dt);
  const ox = ciag.x, oz = ciag.z, f = [-Math.sin(ciag.k), -Math.cos(ciag.k)], cel = gl3(g.bieg);
  // rozbieg: sanki lecą obok, po prawej i trochę z przodu
  if (cel > .01) { const s = Math.sin(g.kurs), c = Math.cos(g.kurs), tx = g.x + .62 * c - .62 * s, tz = g.z - .62 * s - .62 * c, w = 1 - Math.exp(-dt * 6.5 * cel); ciag.x += (tx - ciag.x) * w; ciag.z += (tz - ciag.z) * w; ciag.k += kat(g.kurs - ciag.k) * w; }
  if (cel < .6) { const px = ciag.x + f[0] * .57, pz = ciag.z + f[1] * .57, hx = g.x - Math.sin(g.kurs) * .30 + Math.cos(g.kurs) * .10, hz = g.z - Math.cos(g.kurs) * .30 - Math.sin(g.kurs) * .10, dx = hx - px, dz = hz - pz, d = Math.hypot(dx, dz), L = 1.02; if (d > L) { const w = (d - L) / d * Math.min(1, dt * 16), nx = px + dx * w, nz = pz + dz * w, tx = ciag.x - f[0] * .42, tz = ciag.z - f[1] * .42, e = Math.hypot(nx - tx, nz - tz) || 1; f[0] = (nx - tx) / e; f[1] = (nz - tz) / e; ciag.k = Math.atan2(-f[0], -f[1]); ciag.x = nx - f[0] * .57; ciag.z = nz - f[1] * .57; } }
  if (cel < .5) { const dx = ciag.x - g.x, dz = ciag.z - g.z, u = lim(-(dx * f[0] + dz * f[1]), -.55, .55), qx = dx + f[0] * u, qz = dz + f[1] * u, d = Math.hypot(qx, qz); if (d < .46) { const n = d > .01 ? [qx / d, qz / d] : [Math.cos(ciag.k), -Math.sin(ciag.k)]; const w = Math.min(1, dt * 12) * (.46 - d); ciag.x += n[0] * w; ciag.z += n[1] * w; } }
  for (const o of [.4, -.3]) { const k = kolizja(ciag.x + f[0] * o, ciag.z + f[1] * o, .22); if (k) { ciag.x += k.nx * k.g; ciag.z += k.nz * k.g; } }
  ciag.v = dt > 0 ? wyg(ciag.v, Math.hypot(ciag.x - ox, ciag.z - oz) / dt, 10, dt) : ciag.v; if (ciag.v > .1) smugi(ciag.x, ciag.z, ciag.k, ox, oz, .35);
  teren3(ciag.x, ciag.z, ciag.k, tq, tv); A.sanie.position.y = wyg(A.sanie.position.y, tv.y, 22, dt); A.sanie.position.x = tv.x; A.sanie.position.z = tv.z; A.sanie.quaternion.slerp(tq, 1 - Math.exp(-dt * 14));
}
function smugi(x, z, k, ox, oz, sila) { const d = Math.hypot(x - ox, z - oz); if (d < .004) return; const c = Math.cos(k), s = Math.sin(k), dx = (x - ox) / d, dz = (z - oz) / d; if (JB.jest) { for (const b of [-.075, .075]) A.slad(ox + (x - ox) / 2 + b * c + .16 * s, oz + (z - oz) / 2 - b * s + .16 * c, dx, dz, .070, d / 2 + .04, sila * .62, 0); return; } if (NB.jest) { for (const [b, w] of [[-.223, .22], [.223, .22], [0, -.24]]) A.slad(ox + (x - ox) / 2 + b * c + w * s, oz + (z - oz) / 2 - b * s + w * c, dx, dz, .040, d / 2 + .05, sila * .85, 0); return; } for (const b of [-.167, .167]) { A.slad(ox + (x - ox) / 2 + b * c + .22 * s, oz + (z - oz) / 2 - b * s + .22 * c, dx, dz, .024, d / 2 + .05, sila, 0); } }

// ---------------------------------------------------------------- ruch
const wej = () => DT.analog() && !kl.size ? DT.wejscie(g.stan) : ({ x: (kl.has('KeyD') || kl.has('ArrowRight') ? 1 : 0) - (kl.has('KeyA') || kl.has('ArrowLeft') ? 1 : 0), y: (kl.has('KeyW') || kl.has('ArrowUp') ? 1 : 0) - (kl.has('KeyS') || kl.has('ArrowDown') ? 1 : 0), b: kl.has('ShiftLeft') || kl.has('ShiftRight') });
// lód: podeszwy nie trzymają. Pierwszy krok jeszcze się uda, potem nogi uciekają do przodu
const posl = { r: 0, n: 0 };
function slisko(dt, bieg) { const l = lod(g.x, g.z), v = Math.hypot(g.vx, g.vz); posl.r = l > .4 ? posl.r + dt * l * lim(v / 1.1, 0, 1) * (bieg ? 2.6 : 1.8) : Math.max(0, posl.r - dt * 3); return l; }
function poslizg() {
  const v = Math.max(.6, Math.hypot(g.vx, g.vz)), kx = Math.hypot(g.vx, g.vz) > .3 ? g.vx / v : -Math.sin(g.kurs), kz = Math.hypot(g.vx, g.vz) > .3 ? g.vz / v : -Math.cos(g.kurs); g.stan = 'poslizg'; g.t = 0; g.odk = 0; nos.t = -1; bezStop(); g.bokU = Math.random() < .5 ? -1 : 1; g.ry = g.kurs;
  g.up = UP.zacznij({ p: kam.p, ry: g.kurs, rp: g.pit, rl: kam.roll, q: tm2.setFromEuler(eu.set(0, g.kurs, 0)), z: { t: 'lod', v, nx: -kx, nz: -kz, pieszo: 1 }, vx: g.vx, vz: g.vz, bok: g.bokU, ruch: REDUCE ? 0 : zapis.ruch * .8 }); g.up.odk = 0; g.up.pit0 = g.pit; g.vx = g.vz = 0; A.sanie.parent.attach(A.nogi); D.raz('obrot', .8); D.raz('jek', .75, { op: .05 });
  if (posl.n++ < 2) { g.info = 'Po lodzie nie wejdziesz. Idź bokiem, po śniegu.'; g.infoDo = g.czas + 5; }
}
function lezyNaLodzie(dt) {
  g.t += dt; upada(dt, ciag.x, ciag.z, g.kurs); const u = g.up; g.x = u.p.x; g.z = u.p.z; g.v = Math.hypot(u.v.x, u.v.z); g.y = wys(g.x, g.z); g.bieg = wyg(g.bieg, 0, 9, dt);
  { const s = Math.sin(u.yaw), c = Math.cos(u.yaw), dx = ciag.x - g.x, dz = ciag.z - g.z, w = -dx * s - dz * c, b = dx * c - dz * s, z = 1.05 - Math.abs(b); if (z > 0 && w > -.9 && w < 2) { const o = (b < 0 ? -1 : 1) * Math.min(z, dt * 4.5); ciag.x += c * o; ciag.z -= s * o; } }   // sanki zjeżdżają obok, nie po nogach
  sankiZa(dt); if (!u.tw0) return; g.upad = 1 - gl3((u.t - u.tw0 - .45) / .5);
  if (u.t > u.tw0 + 1.05) { S.x = ciag.x; S.z = ciag.z; S.kurs = ciag.k; posl.r = -1.1; wstan(); }
}
function idz(dt) {
  if (DRUGA && posl.r > 1 && g.siad < .05 && !GP.stan && !g.up) return poslizg();
  const w = GP.stan || boi.t >= 0 ? { x: 0, y: 0 } : wej(), s = Math.sin(g.kurs), c = Math.cos(g.kurs), r = w.b && w.y > 0 && g.kond > .04 && !g.zad, L = Math.hypot(w.x, w.y) || 1, wx = (w.x * c - w.y * s) / L, wz = (-w.x * s - w.y * c) / L, idzie = w.x || w.y, e = .5, gr = idzie ? (wys(g.x + wx * e, g.z + wz * e) - wys(g.x - wx * e, g.z - wz * e)) / (2 * e) : 0;
  if (g.kond <= .04) g.zad = true; if (g.kond > .28 || !w.b) g.zad = false;
  const cel = idzie ? (r ? 4.7 * (.62 + .38 * g.kond) : 1.75 * (w.m ?? 1)) * (w.y < 0 ? .7 : 1) * lim(1 - 1.15 * Math.max(0, gr) + .30 * Math.max(0, -gr), .45, 1.12) * (1 - .6 * SN.k) : 0, sl = DRUGA ? slisko(dt, r) : 0, a = (r ? 2.9 : 6) * (1 - .72 * sl); const dvx = wx * cel - g.vx, dvz = wz * cel - g.vz, dl = Math.hypot(dvx, dvz), m = Math.min(1, a * dt * (cel ? 1 : 1.3) / (dl || 1)); g.vx += dvx * m; g.vz += dvz * m;
  g.x += g.vx * dt; g.z += g.vz * dt; for (let i = 0; i < 3; i++) { const k = kolizja(g.x, g.z, .24); if (!k) break; g.x += k.nx * k.g; g.z += k.nz * k.g; const vn = g.vx * k.nx + g.vz * k.nz; if (vn < 0) { g.vx -= k.nx * vn; g.vz -= k.nz * vn; } }
  const v = Math.hypot(g.vx, g.vz); g.kond = lim(g.kond + dt * (r && v > 2 ? -(.17 + .30 * Math.max(0, gr)) : v > .4 ? .085 - .16 * Math.max(0, gr) : .20), 0, 1); g.bieg = wyg(g.bieg, r && v > 1.9 ? 1 : 0, r ? 5 : 3.5, dt); if (r && v > 1.9 && !g.obr) { g.obr = 1; D.raz('obrot', .5); sznurek( .35); } if (g.bieg < .1) g.obr = 0;
  // kroki
  const dk = mix(.66, 1.12, lim((v - 1.6) / 2.6, 0, 1)); const p0 = g.krok; g.krok += v * dt / dk; if (v > .25 && Math.floor(g.krok) !== Math.floor(p0)) { g.noga = -g.noga; const f = v > 2.6; D.krokDzw(f, g.noga, f ? .8 : .62); dr.v -= f ? 1.25 : .42; const ax = g.vx / v, az = g.vz / v, px = g.x - az * .10 * g.noga + ax * .12, pz = g.z + ax * .10 * g.noga + az * .12; A.slad(px, pz, ax, az, .060, .142, 1, 1); if (f) for (let i = 0; i < 7; i++) A.czastka(tv.set(px, wys(px, pz) + .03, pz), tw.set(g.vx * .3 + (Math.random() - .5) * 1.2, .5 + Math.random() * 1.1, g.vz * .3 + (Math.random() - .5) * 1.2), .002 + Math.random() * .005, 0, .55, .5, 0, 7); }
  const y = wys(g.x, g.z); g.y = wyg(g.y, y, 13, dt); g.v = v;
}
// Wielka górka: długi stok od frontu jest łagodny (11°), ale boki i tył mają ponad 25°. Tam chłopiec kręci głową i nie zjedzie.
/** Czy jadąc z (x, z) w stronę k trafi się między a a b metrów dalej na stromy bok */
const stromo = (x, z, k, a, b) => { const s = -Math.sin(k), c = -Math.cos(k), h = (d) => wys(x + s * d, z + c * d); for (let d = a; d < b; d += 2) if (h(d) - h(d + 4) > 1.75) return true; return false; };
const BOI = 1.5, boi = { t: -1, r: 0, w: 0 };                       // t: kręcenie głową, r: kiedy znów wolno się odezwać, w: w którą stronę odbija na sankach
function bojeSie() { if (boi.t < 0) boi.t = 0; if (g.czas < boi.r) return; boi.r = g.czas + 3.5; D.powiem('chlopiec_boi'); if (g.stan === 'idzie') GS.zamow('nie', {}, .15, 1); $('#wola').textContent = tl('„Boję się!”'); g.wolaT = 2.4; }
/** Na sankach: gdy przed sobą widzi stromy bok, sam hamuje i skręca z powrotem na środek łagodnego stoku */
const strome = (x, z) => Math.hypot(x - M2.SKO.x, z - M2.SKO.z) > 5 && Math.hypot(wys(x + 1.2, z) - wys(x - 1.2, z), wys(x, z + 1.2) - wys(x, z - 1.2)) / 2.4 > .36;
const stok = (x, z, k, L) => { for (let d = 0; d < L; d += 2) if (strome(x - Math.sin(k) * d, z - Math.cos(k) * d)) return true; return false; };
function omin(w) {
  if (S.lot || S.lod > .3) { boi.w = 0; return w; } const z = stok(S.x, S.z, S.wir ? Math.atan2(-S.vx, -S.vz) : S.kurs, 6 + S.v * 1.2);
  const cel = Math.atan2(S.x, -18), e = kat(S.kurs - cel); if (z) { if (!boi.w) { boi.w = 1; bojeSie(); } } else if (Math.abs(e) < .35 || Math.abs(S.x) < 9) boi.w = 0;
  return boi.w ? { ...w, x: lim(e * 2.2, -1, 1), y: z && S.v > 3 ? -1 : w.y } : w;
}
/** brz: 1 = szczupakiem na brzuch, głową do przodu */
function wskocz(brz = 0) {
  if (g.stan !== 'idzie' || g.siad > .05) return; if (GP.stan) return GL.koniec(); if (inne() && brz) { g.info = JB.jest ? 'Na jabłuszku jeździ się tylko na siedząco.' : 'Na nartosankach jeździ się tylko na siedząco.'; g.infoDo = g.czas + 2.5; return; } if (DRUGA) { if (boi.t >= 0) return; const k = Math.hypot(g.vx, g.vz) > 1 ? Math.atan2(-g.vx, -g.vz) : g.kurs; if (stromo(g.x, g.z, k, 0, 20) || stok(g.x, g.z, k, 11)) return bojeSie(); } g.brz = S.brz = brz ? 1 : 0; odReset(); const v = Math.hypot(g.vx, g.vz), k = v > 1 ? Math.atan2(-g.vx, -g.vz) : g.kurs; g.stan = 'wskok'; g.t = 0; g.odk = kat(g.kurs - k); S.kurs = k; S.pochyl = S.przechyl = S.skret = S.hamulec = 0; g.k0 = { d: A.sanie.position.clone().sub(tv.set(g.x, g.y, g.z)), p: A.sanie.position.clone(), q: A.sanie.quaternion.clone(), v: v + .45, k }; D.raz('wskok', .85, { op: .16 }); sznurek( .4); g.vx = -Math.sin(k) * (v + .45); g.vz = -Math.cos(k) * (v + .45); if (v > 3) D.raz('jek', .25);
}
 /** Orzełek: rzuca sznurek, pada na plecy i macha. */
let TUL = null; const zwykle = (v) => { for (const n of A.nogi.children) if (n !== TUL) n.children[0].visible = v; }; function orzelek() {
  if (g.stan !== 'idzie' || g.siad > .05 || g.niz > .1) return; if (GP.stan) return GL.koniec(); if (JB.jest) { const s = Math.sin(g.kurs), c = Math.cos(g.kurs); ciag.x = g.x + .80 * c - .70 * s; ciag.z = g.z - .80 * s - .70 * c; } const d = OR.miejsce(g.x, g.z, g.kurs, ciag.x, ciag.z, ciag.k); if (d === null) { g.info = 'Tu nie ma miejsca na orzełka.'; g.infoDo = g.czas + 2.2; return; }
  g.orz = OR.zacznij({ x: g.x, z: g.z, kurs: g.kurs, obrot: d, pit: g.pit }); g.stan = 'orzel'; g.t = 0; g.vx = g.vz = g.v = 0; g.bieg = 0; nos.t = -1; bezStop(); A.sanie.parent.attach(A.nogi); A.nogi.scale.copy(OR.CHUDY); (TUL ||= OR.nogiLezace(A.nogi)).visible = true; sznurek( .35);
}
function orzel(dt) {
  const o = g.orz, w = wej(); g.t += dt; g.v = 0; TUL.visible = o.t > o.t2 - .12; g.kond = lim(g.kond + dt * .12, 0, 1); if (w.y > 0) OR.dosc(o); const zd = OR.krok(o, dt, A.slad), P = o.oczy;
  if (zd === 'pada') D.raz('wskok', .5); if (zd === 'lad') { D.raz('ladowanie', .75); D.raz('zaspa', .8); if (Math.random() < .5) D.raz('hurra', .5, { op: .1 }); for (let i = 0; i < 9; i++) platek(1, 1); for (let i = 0; i < 90; i++) { OR.punkt(o, .1 + Math.random() * 1.3, (Math.random() - .5) * .7, tv); const a = Math.random() * 6.28, q = .3 + Math.random() * 1.6; A.czastka(tv.setY(tv.y + .05), tw.set(Math.cos(a) * q, .6 + Math.random() * 1.9, Math.sin(a) * q), .002 + Math.random() ** 2 * .010, 0, .7, .9, 0, 6); } }
  if (zd === 'mach') D.raz('slizg_wolny', .42, { dl: .62, r: 1.15 + Math.random() * .35, pan: Math.random() * .4 - .2 }); if (zd === 'smiech') D.raz('smiech', .6); if (zd === 'siada') D.krokDzw(false, 1, .5); if (zd === 'krok') { g.noga = -g.noga; D.krokDzw(false, g.noga, .7); OR.punkt(o, o.t < o.t7 - .1 ? -.72 : -OR.STOI + .05, g.noga * .10, tv); A.slad(tv.x, tv.z, -Math.sin(o.k), -Math.cos(o.k), .060, .142, 1, 1); }
  if (o.t > o.t3 && o.t < o.t4) for (const i of [0, 1]) if (Math.random() < dt * 34) { OR.dlon(o, i, tv, tw); A.czastka(tv, tu.set((Math.random() - .5) * 1.4, .5 + Math.random() * 1.3, (Math.random() - .5) * 1.4), .002 + Math.random() ** 2 * .007, 0, .65, .7, 0, 6); }
  A.nogi.position.copy(o.nogiP); A.nogi.quaternion.copy(o.q); for (const i of [0, 1]) A.noga(i, o.n[i], 0, .8); OR.nogawki(o); zwykle(false); A.nogi.updateMatrixWorld(true); g.x = P.x; g.z = P.z; g.y = wys(P.x, P.z);
  if (zd === 'koniec') { TUL.visible = false; zwykle(true); nogiNaSanki(); g.orz = null; g.stan = 'idzie'; g.kurs = kat(o.kursK); g.pit = o.pit; g.niz = 0; g.linaReset = true; g.orzly = (g.orzly || 0) + 1; bezStop(); GS.zamow('otrzepuje', {}, .45, 5); }
}
/** Głaskanie psa: pierwsze wciśnięcie woła go pod rękę, następne zmieniają pieszczotę. */
function glaszcz() {
  if (GP.stan) return GL.dalej(); if (g.stan !== 'idzie' || g.siad > .05 || g.niz > .1 || SN.t >= 0) return; let i = null; if (!GL.mozna(g.x, g.z)) i = 'Pies jest za daleko.'; else if (!GL.zacznij({ x: g.x, z: g.z, kurs: g.kurs }, ciag)) i = 'Tu nie ma miejsca dla psa.'; if (i) { g.info = i; g.infoDo = g.czas + 2.2; } else { nos.t = -1; bezStop(); g.glx = g.kurs; }
}
function glaskanie(dt) {
  const byl = GP.w; GL.krok(dt, g, wej(), kam.p); if (GP.stan === 1 || GP.stan === 2) { const k = 1 - Math.exp(-dt * 4.2); g.kurs = kat(g.kurs + kat(GP.ry + GP.lx - g.kurs) * k); g.pit += (GP.rp + GP.ly - g.pit) * k; } if (byl > .5 && GP.w <= .5) g.linaReset = true;
}
/** Śnieżka: wciśnięcie lepi, puszczenie rzuca. */
function sniezka() { if (GP.stan) return GL.dalej(); if (g.stan === 'idzie' && g.siad < .05 && g.niz < .1) SK.zacznij(); }
const TWS = .40, TWB = .52, TWJ = .78, TWN = .62, JNS = V().set(.165, .30, -.13);
function wskok(dt) {
  const TW = JB.jest ? TWJ : NB.jest ? TWN : g.brz ? TWB : TWS;
  g.t += dt; g.x += g.vx * dt; g.z += g.vz * dt; const f = gl3(g.t / TW), k = kolizja(g.x, g.z, .24); if (k) { g.x += k.nx * k.g; g.z += k.nz * k.g; } g.siad = JB.jest ? gl3((g.t / TW - .16) / .84) : f; g.y = wyg(g.y, wys(g.x, g.z), 13, dt); teren3(g.x - Math.sin(g.k0.k) * .22, g.z - Math.cos(g.k0.k) * .22, g.k0.k, tq, tv); A.sanie.position.lerpVectors(g.k0.p, tv, f); A.sanie.position.y += Math.sin(f * Math.PI) * .06; A.sanie.quaternion.slerpQuaternions(g.k0.q, tq, f); S.pochyl = eu.x; S.przechyl = eu.z; if (JB.jest) naJablko(); else if (NB.jest) naSiodelko(f); g.bieg = wyg(g.bieg, 0, 6, dt);
  if (g.t >= TW) { g.stan = 'zjazd'; g.t = 0; S.ustaw(tv.x, tv.z, g.k0.k, g.k0.v); S.otarcie = 0; g.start = { x: S.x, z: S.z }; g.odk = kat(g.kurs - S.kurs); g.maxV = S.v; g.dyst = 0; g.tStop = 0; g.wst = .5; g.krzyk = 0; odReset(); ST_.zacznij(g.brz); DU.start(S); g.proba++; pyl(g.brz ? 34 : 14, g.brz ? 1.7 : 1.2); if (g.brz) { g.wst = .95; D.raz('ladowanie', .6); D.raz('zaspa', .3); for (let i = 0; i < 4; i++) platek(1, 1); } }
}
// siadanie na jabłuszku: prawa ręka podsuwa je pod siebie (cały czas trzymając uchwyt), dopiero na nim chłopiec siada, wyciąga nogi i ciągnie uchwyt do siebie. Wszystko kończy się dokładnie w pozie z naJabluszku
function naJablko() {
  const u = g.t / TWJ, f = gl3(u / .66), n = gl3((u - .48) / .52); A.sanie.position.set(g.x, g.y, g.z).add(g.k0.d).lerp(tv, f); A.sanie.position.y += Math.sin(f * Math.PI) * .05; A.sanie.quaternion.slerpQuaternions(g.k0.q, tq, f); A.sanie.updateMatrixWorld(true);
  JA.gnij(.80 * gl3((u - .55) / .45)); const q = 1 - gl3((u - .36) / .56); A.nogi.position.set(0, -JA.NIZ - .12 * q, .46 * q); for (const i of [0, 1]) { tu.lerpVectors(JNS, JNG, n); tu.y += Math.sin(n * Math.PI) * .035; A.noga(i, { a: tu, but: mix(.15, .72, n), obr: .14 }, 0, mix(.45, .72, n)); }
}
// siadanie na nartosankach: chłopiec chwyta kierownicę, siada okrakiem, a stopy z boków wchodzą na pedały; koniec dokładnie w pozie z naNartosankach
function naSiodelko(f) {
  const q = 1 - gl3((f - .30) / .70); A.sanie.updateMatrixWorld(true); A.nogi.position.set(0, NA.WYZ - .05 * q, .30 * q); for (const i of [0, 1]) { tu.copy(NPED); tu.x += .10 * q; tu.y -= NA.WYZ - .02 * q; A.noga(i, { a: tu, but: NBUT, obr: .10 }, 0, NROZ); }
}
const pyl = (n, v) => { const s = Math.sin(S.kurs), c = Math.cos(S.kurs); for (let i = 0; i < n; i++) { const b = Math.random() < .5 ? -.167 : .167, p = Math.random() * .9 - .5, x = S.x + b * c + p * s, z = S.z - b * s + p * c; A.czastka(tv.set(x, wys(x, z) + .02, z), tw.set(S.vx * .45 + b * c * v * 4 * Math.random() + (Math.random() - .5) * .8, (.3 + Math.random()) * v * .7, S.vz * .45 - b * s * v * 4 * Math.random() + (Math.random() - .5) * .8), .0018 + Math.random() ** 2 * .007, 0, .6, .7 + Math.random() * .4, 0, 5); } };
// ---------------------------------------------------------------- nogi na sankach: odpychanie (W) i hamowanie piętami (S)
// f: 0 stopy na płozach, 1 wymach do przodu, 2 but stoi na śniegu, a sanki jadą nad nim, 3 powrót
const ODP = { ile: 6, czas: 9, vmax: 5.4, sila: 1.75, przod: V().set(.335, .155, -.52), tyl: .10 }, ODB = { ile: 9, czas: 9, vmax: 4.8, sila: 3.1, przod: V().set(.190, .05, -.92), tyl: -.74 }, ODJ = { ile: 9, czas: 9, vmax: 2.2, sila: 3.0, przod: V().set(.205, .045, -.44), tyl: -.30 }, ODN = { ile: 6, czas: 9, vmax: 5.4, sila: 1.75, przod: V().set(.350, .155, -.26), tyl: .30 }, NPED = V().set(.236, .218, -.085), NBUT = .10, NROZ = .62, JNG = V().set(.235, .265 + JA.NIZ, -.325), GLB = { y: .545, z: -.07, wys: .27, dol: .05 }, CHW = V().set(.225, .268, -.500), od = { b: 0, f: 0, t: 0, n: 0, sw: [V(), V()], a: [V(), V()], z: [V(), V()], but: 0, but0: 0, e: 0, s: 0}, odM = new THREE.Matrix4();
const odReset = () => { od.f = od.t = od.n = od.e = od.s = od.but = od.b = 0; for (const i of [0, 1]) od.a[i].copy(JB.jest ? JNG : NB.jest ? NPED : g.brz ? CHW : A.SPOCZ.a); };
function odpychaj(dt, w) {
  const v = S.v, O = JB.jest ? ODJ : NB.jest ? ODN : g.brz ? ODB : ODP, chce = w.y > 0 && od.n < O.ile && g.t < O.czas && v < O.vmax && !S.lot; od.t += dt;
  if (od.f === 0 && chce) { od.f = 1; od.t = 0; od.but0 = od.but; for (const i of [0, 1]) od.z[i].copy(od.a[i]); }
  if (od.f === 1 && od.t > .27 - .06 * lim(v / 4, 0, 1)) {
    od.f = 2; od.t = 0; od.n++; g.kond = lim(g.kond - .055, .05, 1); D.krokDzw(true, -1, .55); D.krokDzw(true, 1, .55); dr.v -= .5;
    for (const i of [0, 1]) { const sg = i ? 1 : -1; od.sw[i].copy(O.przod); od.sw[i].x *= sg; od.sw[i].applyMatrix4(A.sanie.matrixWorld); const p = od.sw[i]; p.y = wys(p.x, p.z) + (g.brz || JB.jest ? .040 : .150); A.slad(p.x, p.z, -Math.sin(S.kurs), -Math.cos(S.kurs), g.brz || JB.jest ? .045 : .055, g.brz || JB.jest ? .08 : .13, .95, 1); obsyp(p, 9, .9); }
  }
  if (od.f === 2) { tv.copy(od.sw[1]).applyMatrix4(odM.copy(A.sanie.matrixWorld).invert()); if ((tv.z > O.tyl && od.t > .11) || od.t > .75 || w.y < 0) { od.f = 3; od.t = 0; od.but0 = od.but; for (const i of [0, 1]) { od.z[i].copy(od.a[i]); obsyp(od.sw[i], 7, 1.3); } } }
  if (od.f === 3 && od.t > .20) { od.f = chce ? 1 : 0; od.t = 0; od.but0 = od.but; for (const i of [0, 1]) od.z[i].copy(od.a[i]); }
  return od.f === 2 ? O.sila : 0;
}
const obsyp = (p, n, k) => { for (let i = 0; i < n; i++) A.czastka(tu.set(p.x + (Math.random() - .5) * .12, wys(p.x, p.z) + .03, p.z + (Math.random() - .5) * .16), tw.set(-S.vx * .15 * k + (Math.random() - .5) * 1.1, .4 + Math.random() * 1.1 * k, -S.vz * .15 * k + (Math.random() - .5) * 1.1), .002 + Math.random() ** 2 * .006, 0, .6, .6, 0, 6); };
// na brzuchu odpychają ręce: chłopiec wysuwa pierś nad przód sanek (GLB.wys), łapie śnieg tuż przed deskami i ciągnie; hamują czubki butów wleczone z tyłu
function receNaBrzuchu(dt) {
  const h = S.hamulec * lim((S.v + .3) / 1, 0, 1); od.e = wyg(od.e, od.f ? 1 : 0, od.f ? 9 : 4, dt); odM.copy(A.sanie.matrixWorld).invert(); let pr = 0, b = 0;
  for (const i of [0, 1]) {
    const sg = i ? 1 : -1, a = od.a[i], z = od.z[i];
    if (od.f === 1) { const f = gl3(od.t / .25); a.lerpVectors(z, ODB.przod, f); a.y += Math.sin(f * Math.PI) * .13; b = f; pr = f; }
    else if (od.f === 2) { a.copy(od.sw[i]).applyMatrix4(odM); a.x *= sg; a.x = lim(a.x, .15, .23); a.z = Math.min(a.z, -.72); b = 1; pr = 1 - lim((a.z + .92) / .18, 0, 1) * 1.6; }
    else if (od.f === 3) { const f = gl3(od.t / .20); a.lerpVectors(z, CHW, f); a.x += Math.sin(f * Math.PI) * .05; a.y += Math.sin(f * Math.PI) * .15; b = 1 - f; pr = -(1 - f); }
    else a.lerp(CHW, 1 - Math.exp(-dt * 13));
    if (h > .05 && S.v > .8 && Math.random() < dt * 40 * h) obsyp(tv.set(sg * .13, 0, 1.12).applyMatrix4(A.sanie.matrixWorld), 3, 1 + S.v * .2);
  }
  od.b = b; od.s = wyg(od.s, pr, 12, dt);
}
function brzDlon(i, sg, cg) {                                    // dłoń na przedniej listwie albo w śniegu; przedramię od łokcia opartego o deskę, przy odpychaniu od barku tuż obok kamery
  const a = od.a[i], q = od.b; bB.set(sg * (a.x + cg * .012), a.y + cg * .02, a.z + cg * .05); tw.set(sg * mix(.300, .330, q), mix(.335, .400, q), mix(-.02, GLB.z - GLB.wys + .06, q)).sub(bB).normalize(); tv.set(sg * -.18, 1, 0); tu.crossVectors(tv, tw).normalize(); tv.crossVectors(tw, tu); tq.setFromRotationMatrix(mI.makeBasis(tu, tv, tw));
}
// jabłuszko: ręce cały czas trzymają uchwyt, skręca się ciałem; nogi wyciągnięte nad śniegiem, hamują pięty. Pięty też ruszają je z miejsca, gdy nie było rozbiegu
function naJabluszku(dt) {
  const h = S.hamulec * lim((S.v + .3) / 1, 0, 1), O = ODJ; od.e = wyg(od.e, od.f ? 1 : 0, od.f ? 8 : 4, dt); odM.copy(A.sanie.matrixWorld).invert(); let pr = 0; JA.gnij(.80 + .12 * od.e * Math.max(0, od.s) + .05 * Math.abs(S.skret));
  for (const i of [0, 1]) {
    const sg = i ? 1 : -1, a = od.a[i], z = od.z[i];
    const t = g.czas, v = lim(S.v / 6, 0, 1) * (g.stan === 'zjazd' ? gl3(g.t / .6) : 1), dy = (szm(t * 7, 90 + i) * .012 + szm(S.lot ? 0 : t * 17, 92 + i) * .006) * v; tu.copy(JNG); tu.x += .02 * v; tu.y += dy + (S.lot ? .05 : 0) - .02 * sg * S.skret; tu.lerp(tw.set(.205, .095 + JA.NIZ + .010 * Math.sin(t * 41 + i * 2) * v, -.415), h); if (h > .01 && S.v > .8 && Math.random() < dt * 34 * h) obsyp(tv.set(sg * .205, 0, -.42).applyMatrix4(A.sanie.matrixWorld), 3, 1 + S.v * .18);
    let b = 0; if (od.f === 1) { const f = gl3(od.t / .25); a.lerpVectors(z, tw.copy(O.przod).setY(O.przod.y + JA.NIZ), f); a.y += Math.sin(f * Math.PI) * .07; b = f; pr = -f; }
    else if (od.f === 2) { a.copy(od.sw[i]).applyMatrix4(odM); a.x = lim(a.x * sg, .17, .24); a.y += JA.NIZ; a.z = Math.min(a.z, O.tyl); b = 1; pr = 1; }
    else if (od.f === 3) { const f = gl3(od.t / .20); a.lerpVectors(z, tu, f); a.y += Math.sin(f * Math.PI) * .05; b = 1 - f; pr = 1 - f; }
    else a.copy(tu);
    A.noga(i, { a, but: .72 - .14 * Math.max(h, b) + dy * 3, obr: .14 }, 0, .72);
  }
  od.s = wyg(od.s, pr, 12, dt);
}
// nartosanki: dłonie na kierownicy, stopy na pedałach; odpychanie i hamowanie butami po bokach nart
function naNartosankach(dt) {
  const h = S.hamulec * lim((S.v + .3) / 1, 0, 1); od.e = wyg(od.e, od.f ? 1 : 0, od.f ? 9 : 4, dt); odM.copy(A.sanie.matrixWorld).invert(); let pr = 0; NA.skrec(wyg(NB.kat, -.34 * S.skret, 14, dt));
  for (const i of [0, 1]) {
    const sg = i ? 1 : -1, a = od.a[i], z = od.z[i], t = g.czas, v = lim(S.v / 6, 0, 1) * (g.stan === 'zjazd' ? gl3(g.t / .6) : 1);
    if (od.f === 1) { const f = gl3(od.t / .25); a.lerpVectors(z, ODN.przod, f); a.x += Math.sin(f * Math.PI) * .03; a.y += Math.sin(f * Math.PI) * .08; od.but = mix(od.but0, .10, f); pr = f; }
    else if (od.f === 2) { a.copy(od.sw[i]).applyMatrix4(odM); a.x = lim(a.x * sg, .32, .42); if (a.z > ODN.tyl) { a.z = ODN.tyl + (a.z - ODN.tyl) * .2; a.y += .02; } const f = lim((a.z + .22) / .48, 0, 1); od.but = mix(.05, -.55, f); pr = 1 - f * 1.5; }
    else if (od.f === 3) { const f = gl3(od.t / .20); a.copy(z); a.y += .13 * f; a.z -= .14 * f; od.but = mix(od.but0, -.1, f); pr = -.5 * (1 - f); }
    else { a.lerp(NPED, 1 - Math.exp(-dt * 11)); od.but = wyg(od.but, NBUT, 11, dt); }
    let b = od.but; const p = tu.copy(a); if (!od.f) { p.y += (szm(t * 9, 94 + i) * .006 + (S.lot ? 0 : szm(t * 19, 96 + i) * .004)) * v; p.x += .012 * sg * S.skret; } if (h > .01) { p.lerp(tw.set(.345, .165 + .012 * Math.sin(t * 41 + i * 2) * lim(S.v / 3, 0, 1), -.16), h); b = mix(b, .42, h); if (S.v > 1 && Math.random() < dt * 26 * h) obsyp(tv.copy(p).setX(p.x * sg).applyMatrix4(A.sanie.matrixWorld), 2, 1 + S.v * .15); }
    p.y -= NA.WYZ; A.noga(i, { a: p, but: b, obr: .10 + .06 * Math.max(od.e, h) }, .10 * od.e, Math.max(NROZ, od.e * .8, h * .7));
  }
  od.s = wyg(od.s, pr, 12, dt);
}
function nogiNaSankach(dt) {
  if (JB.jest) return naJabluszku(dt); if (NB.jest) return naNartosankach(dt); if (g.brz) return receNaBrzuchu(dt);
  const h = S.hamulec * lim((S.v + .3) / 1, 0, 1); od.e = wyg(od.e, od.f ? 1 : 0, od.f ? 9 : 4, dt); odM.copy(A.sanie.matrixWorld).invert(); let pr = 0;
  for (const i of [0, 1]) {
    const sg = i ? 1 : -1, a = od.a[i], z = od.z[i];
    if (od.f === 1) { const f = gl3(od.t / .25); a.lerpVectors(z, ODP.przod, f); a.y += Math.sin(f * Math.PI) * .10; od.but = mix(od.but0, .10, f); pr = f; }
    else if (od.f === 2) { a.copy(od.sw[i]).applyMatrix4(odM); a.x *= sg; a.x = lim(a.x, .28, .40); if (a.z > ODP.tyl) { a.z = ODP.tyl + (a.z - ODP.tyl) * .2; a.y += .02; } od.but = mix(.05, -.62, lim((a.z + .42) / .52, 0, 1)); pr = 1 - lim((a.z + .42) / .52, 0, 1) * 1.5; }
    else if (od.f === 3) { const f = gl3(od.t / .20); a.copy(z); a.y += .15 * f; a.z += -.16 * f; od.but = mix(od.but0, -.2, f); pr = -.5 * (1 - f); }
    else { a.lerp(A.SPOCZ.a, 1 - Math.exp(-dt * 11)); od.but = wyg(od.but, 0, 11, dt); }
    let b = od.but, p = a; if (h > .01) { p = tu.copy(a).lerp(tw.set(.30, .165 + .012 * Math.sin(g.czas * 41 + i * 2) * lim(S.v / 3, 0, 1), -.40), h); b = mix(b, .42, h); if (S.v > 1 && Math.random() < dt * 26 * h) obsyp(tv.copy(p).setX(p.x * sg).applyMatrix4(A.sanie.matrixWorld), 2, 1 + S.v * .15); }
    A.noga(i, { a: p, but: b, obr: .12 * Math.max(od.e, h) }, .14 * od.e, Math.max(od.e, h * .7));
  }
  od.s = wyg(od.s, pr, 12, dt);                                  // kołysanie tułowia w rytm odepchnięć
}
function zjazd(dt) {
  const w = DRUGA ? omin(wej()) : wej(); g.t += dt; const ox = S.x, oz = S.z; S.krok(dt, w.x, w.y < 0 ? 1 : 0, odpychaj(dt, w)); DU.nagrywaj(dt, S); const v = S.v; g.maxV = Math.max(g.maxV, v); g.dyst = Math.hypot(S.x - g.start.x, S.z - g.start.z);
  if (!S.lot) { smugi(S.x, S.z, S.kurs, ox, oz, lim(.45 + v * .05, 0, .85)); const c = Math.cos(S.kurs), s = Math.sin(S.kurs), ub = dt * (60 + v * 60); for (const b of [-.167, .167]) ubij(S.x + b * c, S.z - b * s, ub); const n = v * (.35 + 1.6 * Math.abs(S.skret) + 2.6 * S.hamulec) * dt * 26; g.pyl = (g.pyl || 0) + n; if (g.pyl > 1) { pyl(g.pyl | 0, .35 + v * .13 + S.hamulec * .6 + Math.abs(S.skret) * .5); g.pyl %= 1; } }
  if (S.ladowanie > .05) { g.wst = Math.min(1.2, g.wst + S.ladowanie * 1.4); D.raz('ladowanie', .35 + S.ladowanie * .6); pyl(20, 1.1); } if (S.otarcie > .5) { D.raz('ladowanie', .5); g.wst += .4; } S.otarcie = 0;
  if (S.rozbite) balwan(S.rozbite);
  if (S.zakrecony) { S.zakrecony = 0; D.raz('obrot', .8); D.raz('jek', .6, { op: .05 }); D.raz('smiech', .7, { op: 1.3 }); g.wst = .5; pyl(40, 1.6); }
  { const k = ST_.krok(dt, S); if (k) { komunikat(k); D.raz('punkt', .4); } }
  if (!g.krzyk && v > 5.9) { g.krzyk = 1; D.raz('hurra', .7); D.halas(); }
  A.sanie.position.set(S.x, S.y + .004, S.z); eu.set(S.pochyl, S.kurs, S.przechyl - S.skret * .03); A.sanie.quaternion.setFromEuler(eu); if (g.brz && !S.lot && Math.random() < dt * (v * .5 + 7 * Math.abs(S.skret) * lim(v / 5, 0, 1))) platek(0, 1); g.x = S.x + Math.sin(S.kurs) * .22; g.z = S.z + Math.cos(S.kurs) * .22; g.y = S.y; g.v = v; g.vx = S.vx; g.vz = S.vz; g.kond = lim(g.kond + dt * .1, 0, 1);
  A.sanie.updateMatrixWorld(true); nogiNaSankach(dt); if (S.zdarzenie) return uderz(S.zdarzenie); g.tStop = v < .22 && od.f === 0 ? g.tStop + dt : 0; if (g.tStop > (g.t < 3 ? 1.3 : .55)) koniec(null);
}
// sanki przejechały przez bałwana: śnieg na obiektywie, szarpnięcie i dalej w drogę
function balwan(r) { S.rozbite = null; BA.rozbij(r.vx, r.vz); const v = Math.hypot(r.vx, r.vz); D.raz('zaspa', 1); D.raz('ladowanie', .8); D.raz('smiech', .8, { op: .7 }); g.wst = 1.3; for (let i = 0; i < (g.brz ? 20 : 13); i++) platek(1, 1); komunikat(ST_.balwan()); D.raz('punkt', .4, { op: .25 }); if (v > 4) D.halas(); }
const graty = [{ r: .30 }, { r: .22 }, { r: .16 }];
function balwanKrok(dt) { const [a, b, c] = graty, p = A.sanie.position, j = g.stan === 'zjazd', w = g.stan === 'idzie'; a.x = nies() ? 999 : p.x; a.z = p.z; a.y = p.y; a.vx = j ? S.vx : w ? -Math.sin(ciag.k) * ciag.v : 0; a.vz = j ? S.vz : w ? -Math.cos(ciag.k) * ciag.v : 0; b.x = g.x; b.z = g.z; b.y = g.y; b.vx = w ? g.vx : 0; b.vz = w ? g.vz : 0; const k = PS.pies; c.x = k.x; c.z = k.z; c.y = k.y; c.vx = -Math.sin(k.k) * k.v; c.vz = -Math.cos(k.k) * k.v; const q = BA.krok(dt, graty); if (j && q && S.v > .1) { const e = Math.max(.5, 1 - q / 45 / S.v); S.vx *= e; S.vz *= e; } }
// wejście na znajdźkę: chłopiec staje i ogląda; kursor jest wtedy wolny, żeby dało się nią obracać
function znajdz(dt) { g.kiesz ??= ((DRUGA ? zapis.g2 : zapis).kieszen || []).length; const w = g.stan === 'idzie' && g.siad < .05 && g.niz < .1 && SN.t < 0 && !GP.stan && !document.querySelector('dialog[open]'); if (ZN.krok(dt, w ? g : null)) stojak(); }
const stojak = () => { zwolnij(); kl.clear(); DT.pusc(); bezStop(); g.vx = g.vz = 0; }, kieszen = () => { if (g.stan !== 'idzie' || g.siad > .05 || SN.t >= 0 || GP.stan) return; if (ZN.otworzKieszen()) stojak(); else komunikat(tl('Kieszeń jest pusta.')); };
function uderz(z) { if (z.t === 'pan') PN.trafiony(); const m = z.t === 'slup' || z.t === 'trzepak' || z.t === 'auto' || z.t === 'jadace'; if (z.t === 'jadace') J.stluczka(); D.raz(m ? 'slup' : 'zaspa', lim(.45 + z.sila * .09, 0, 1)); if (!m || z.v > 4) D.raz('zaspa', .7, { op: .1 }); D.raz('jek', .7, { op: .06 }); g.wst = 1.4; if (m) D.halas(); pyl(110, 2.6); for (let i = 0; i < 9; i++) platek(1, 1); g.bokU = kolizja(S.x + Math.cos(S.kurs) * 1.1, S.z - Math.sin(S.kurs) * 1.1, .4) || Math.random() < .5 && !kolizja(S.x - Math.cos(S.kurs) * 1.1, S.z + Math.sin(S.kurs) * 1.1, .4) ? -1 : 1; 
  // chłopiec leci dalej sam, sanki odbijają się, kręcą i przy mocnym uderzeniu kładą na bok
  g.up = UP.zacznij({ p: kam.p, ry: g.ry, rp: g.pit - .10, rl: kam.roll, q: A.sanie.quaternion, z, vx: S.vx, vz: S.vz, bok: g.bokU, ruch: REDUCE ? 0 : zapis.ruch, brz: g.brz }); g.up.odk = g.odk; g.up.pit0 = g.pit; A.sanie.parent.attach(A.nogi);
  const vn = S.vx * z.nx + S.vz * z.nz, r = g.up.slizg ? 0 : g.up.tw ? 1.32 : 1, t = g.up.slizg ? .97 : g.up.tw ? .55 : .30; S.vx = (S.vx - z.nx * vn * r) * t; S.vz = (S.vz - z.nz * vn * r) * t; if (g.up.tw) { S.vx += z.nx * z.sila * .10; S.vz += z.nz * z.sila * .10; }
  const m1 = lim(z.v / 7, 0, 1); wyw.w = -g.bokU * (1.2 + 3.4 * m1) * (g.up.tw ? 1 : .5); wyw.r = S.przechyl; wyw.vr = -g.bokU * (g.up.tw ? 2.4 + 4.2 * m1 : 1.4); wyw.h = 0; wyw.vh = g.up.tw ? .5 + 1.1 * m1 : .3; wyw.p = S.pochyl; wyw.vp = g.up.tw ? -2.6 * m1 : -.8;
  if (z.t === 'drzewo') for (let i = 0; i < 90; i++) { const a = Math.random() * 6.28, d = Math.random() * 1.5; A.czastka(tv.set(S.x + Math.cos(a) * d, S.y + 1.6 + Math.random() * 2.2, S.z + Math.sin(a) * d), tw.set((Math.random() - .5) * .5, -.4 - Math.random(), (Math.random() - .5) * .5), .004 + Math.random() ** 2 * .013, 0, .75, 1.6, 0, 4); }
  koniec(z); }
const tm2 = Q(), wyw = { w: 0, r: 0, vr: 0, h: 0, vh: 0, p: 0, vp: 0 };
const sunie = (h) => { tw.set(S.vx, 0, S.vz); const k = UP.zjezdza(S, tw, h); S.vx = tw.x; S.vz = tw.z; return k; };
function wywrotka(dt) {
  upada(dt, S.x, S.z, S.kurs);
  // sanki
  const n = Math.ceil(dt / .008) || 1, h = dt / n; for (let i = 0; i < n; i++) {
    S.x += S.vx * h; S.z += S.vz * h; const k = kolizja(S.x, S.z, .30); if (k) { S.x += k.nx * k.g; S.z += k.nz * k.g; } wyw.vh -= 9.81 * h; wyw.h += wyw.vh * h; const ziemia = wyw.h <= 0; if (ziemia) { wyw.h = 0; if (wyw.vh < -.6 && !wyw.cicho) { wyw.cicho = 1; D.raz('ladowanie', .35); } wyw.vh = wyw.vh < -.5 ? -wyw.vh * .25 : 0; }
    const f = Math.exp(-h * (ziemia ? g.up.slizg ? sunie(h) : 4 : .6)); S.vx *= f; S.vz *= f; wyw.w *= f; S.kurs += wyw.w * h; const nab = Math.abs(wyw.r), znak = Math.sign(wyw.r || 1); wyw.vr += (nab > .95 && !JB.jest ? znak * Math.cos(Math.min(nab, 1.57)) * 22 + (nab > 1.45 ? (znak * 1.5 - wyw.r) * 120 : 0) : -Math.sin(wyw.r) * 16) * h; wyw.vr *= Math.exp(-h * (nab > 1.45 || nab < .12 ? 9 : 1.2)); wyw.r = lim(wyw.r + wyw.vr * h, -1.62, 1.62); const pc = Math.atan(S.podloze().gp) * (nab > .9 ? .3 : 1); wyw.vp += ((pc - wyw.p) * 90 - wyw.vp * 9) * h; wyw.p += wyw.vp * h;
  }
  S.y = wys(S.x, S.z); A.sanie.position.set(S.x, S.y + .004 + wyw.h + Math.abs(Math.sin(wyw.r)) * (NB.jest ? .235 : .175), S.z); if (NB.jest) NA.skrec(wyg(NB.kat, g.bokU * .55, 6, dt)); eu.set(wyw.p, S.kurs, wyw.r); A.sanie.quaternion.setFromEuler(eu); A.sanie.updateMatrixWorld(true);
}
function upada(dt, sx, sz, k) {
  const zd = UP.krok(g.up, dt, sx, sz), P = g.up.p; g.upad = gl3(g.t / .16);
  if (zd === 'lad') { D.raz('ladowanie', .8); D.raz('zaspa', .55); g.wst = .8; for (let i = 0; i < (g.up.tw ? 12 : 24); i++) platek(1, 1); for (let i = 0; i < 80; i++) { const a = Math.random() * 6.28, q = Math.random() * 1.9; A.czastka(tv.set(P.x + Math.cos(a) * .22, wys(P.x, P.z) + .04, P.z + Math.sin(a) * .22), tw.set(Math.cos(a) * q + g.up.v.x * .4, .4 + Math.random() * 1.9, Math.sin(a) * q + g.up.v.z * .4), .002 + Math.random() ** 2 * .010, 0, .7, .9, 0, 6); } A.slad(P.x, P.z, Math.cos(k), -Math.sin(k), .24, .42, .8, 0); }
  if (zd === 'siada') { D.krokDzw(false, 1, .5); sznurek( .25); }
  if (g.up.lad && !g.up.wst && Math.hypot(g.up.v.x, g.up.v.z) > .6) obsyp(P, 2, .7);
  A.nogi.position.copy(g.up.nogi); A.nogi.quaternion.copy(g.up.qt); for (const i of [0, 1]) A.noga(i, UP.noga(g.up, i ? 1 : -1), 0, .35 + .3 * g.up.wst); A.nogi.updateMatrixWorld(true);
}
const nogiNaSanki = () => { A.sanie.add(A.nogi); A.nogi.position.set(0, JB.jest ? -JA.NIZ : NB.jest ? NA.WYZ : 0, 0); if (NB.jest) NA.skrec(0); A.nogi.quaternion.identity(); A.nogi.scale.set(1, 1, 1); g.up = null; wyw.cicho = 0; odReset(); for (const i of [0, 1]) A.noga(i, NB.jest ? { a: tu.copy(NPED).setY(NPED.y - NA.WYZ), but: NBUT, obr: .10 } : A.SPOCZ, 0, NB.jest ? NROZ : 0); };
function koniec(z) { g.stan = 'koniec'; g.t = 0; g.zderz = z; { const b = punkty(g.dyst, g.maxV * 3.6), s = ST_.koniec(b); g.wynik = { m: g.dyst, k: g.maxV * 3.6, p: b + s.razem, s: s.razem, opis: s.opis, z: z?.t || null, t: DU.zakoncz(S) }; g.wynik.r = DU.zKim(); if (!inne()) DU.zapamietaj(g.wynik.p, g.wynik.t); } if (!z && g.wynik.p > 500) D.raz('smiech', .7, { op: .5 }); GS.zeruj(); g.hura = !z && !g.brz && g.wynik.p >= (DRUGA ? 4500 : Math.max(900, inne() ? 0 : Math.min(1650, zapis.rek[0]?.p || 0))); if (g.hura) GS.zacznij('hura'); }
function pokoniec(dt) { g.t += dt; if (g.up) wywrotka(dt); else { od.f = 0; nogiNaSankach(dt); } g.v = S.v; g.x = kam.p.x; g.z = kam.p.z; if (g.t > (g.up ? (g.up.tw0 ? g.up.tw0 + 1.35 : 4) : g.hura ? 1.75 : 1.0) && !g.wynik.ok) { g.wynik.ok = true; pokazWynik(); } }

// ---------------------------------------------------------------- kamera i ręce
const kam = { p: V(), q: Q(), roll: 0 }, RE = A.rece, cel = [0, 1].map(() => ({ p: V(), q: Q(), pz: [1, 0, 0] })), bA = V(), bB = V(), mI = new THREE.Matrix4(), qa = Q(), qb = Q();
// drgania kamery: krok uderza (sprężyna), bieg kołysze, na sankach trzęsie tak, jak nierówny jest śnieg pod płozami
const szm = (x, s) => { const i = Math.floor(x), f = x - i, h = (k) => { const a = Math.sin((k + s * 57.3) * 127.1) * 43758.5453; return (a - Math.floor(a)) * 2 - 1; }; return mix(h(i), h(i + 1), f * f * (3 - 2 * f)); };
const dr = { y: 0, v: 0, d: 0, x: 0, dy: 0, p: 0, r: 0, k: 0 };
function drgania(dt, s, v, rn) {
  const t = g.czas, M = zapis.ruch, zm = 1 - g.kond; for (let n = Math.ceil(dt / .008), h = dt / (n || 1); n > 0; n--) { dr.v += (-900 * dr.y - 24 * dr.v) * h; dr.y += dr.v * h; }
  dr.d += v * dt; const a = s * lim(v / 7, 0, 1) ** 1.15 * (S.lot ? .10 : 1) * (S.teren === 'snieg' ? 1 : S.teren === 'lod' ? .8 + .05 * v : 1.5) * (1 + .6 * S.hamulec + .5 * Math.abs(S.skret)), w = 1 - s, d = dr.d;
  dr.x = M * a * .010 * szm(t * 13, 8); dr.dy = M * (w * dr.y + a * .013 * (szm(d * 2.1, 1) + .7 * szm(t * 23, 2)));
  dr.p = M * (w * (dr.y * .62 + .0045 * szm(t * .8, 3) + zm * .009 * Math.sin(g.fazaO || 0)) + a * .0105 * (szm(d * 1.7, 4) + .7 * szm(t * 19, 5)));
  dr.k = M * (w * (.0050 * szm(t * .6, 6) + rn * .008 * szm(t * 3.1, 7)) + a * .0055 * szm(t * 11, 9)); dr.r = M * (w * (.004 * szm(t * .5, 10) + zm * .004 * szm(t * 1.3, 12)) + a * .0135 * (szm(d * 1.2, 11) + .5 * szm(t * 17, 13)));
}
// wycieranie nosa: co kilkanaście–kilkadziesiąt sekund marszu z sankami
const NOS_T = 1.75, nos = { t: -1, za: 7 };
function nosKrok(dt, rn) { if (SN.t >= 0 || GP.stan || ZN.oglada() || GE.n) { nos.t = -1; nos.za = Math.max(nos.za, 5); } if (nos.t >= 0) { const a = nos.t; nos.t += dt; if (a < .5 && nos.t >= .5) D.raz('nos', .32); if (nos.t > NOS_T || g.stan !== 'idzie') { nos.t = -1; nos.za = 14 + Math.random() * 22; } } else if (g.stan === 'idzie' && rn < .15) { nos.za -= dt * ((g.v || 0) > .4 ? 1 : .35); if (nos.za <= 0) nos.t = 0; } }
const DOL_BRZUCH = -.52, DOL_IDZIE = -.86, DOL_SANKI = -.60, DOL_BOK = -.30, BOK_MAX = .72;
function kamera(dt) {
  const s = g.siad, t = g.czas, v = g.v || 0, bob = zapis.ruch * (1 - s) * lim(v / 1.7, 0, 1), b = g.krok * Math.PI, rn = lim((v - 2) / 2.4, 0, 1); g.wst = Math.max(0, g.wst - dt * 3.2); const trz = zapis.ruch; drgania(dt, s, v, rn);
  const odd = Math.sin(g.fazaO || 0) * mix(.007, .003, s), stY = g.y + OCZY - .40 * SN.k - GL.kuca() - (g.niz = Math.max(0, (g.niz || 0) - dt * (.35 + 1.5 * Math.min(1, g.niz * 3)))) + odd + bob * (mix(.022, .050, rn) * Math.cos(b * 2)); const siY = JB.jest ? SIED - JA.NIZ : NB.jest ? SIED + NA.WYZ : SIED; g.brz ? tv.set(0, GLB.y - GLB.dol * gl3(od.e), GLB.z - GLB.wys * gl3(od.e)) : tv.set(0, siY, JB.jest ? .42 : NB.jest ? .42 : .34); tv.applyQuaternion(A.sanie.quaternion).add(A.sanie.position); tw.set(g.x, stY, g.z); kam.p.lerpVectors(tw, tv, s); if (s > 0 && s < 1) kam.p.y += Math.sin(s * Math.PI) * (g.brz ? .16 : .10);
  const wsk = g.stan === 'wskok'; let ry, rp = g.pit, rl = 0; if (g.stan === 'zjazd' || g.stan === 'koniec' || wsk) { ry = wsk ? g.kurs : S.kurs + g.odk; rp += (g.brz ? -.17 : JB.jest ? -.27 : NB.jest ? -.29 : -.10) * s + S.pochyl * (g.brz ? .80 : .55) * s; rl = (S.przechyl * .5 * Math.cos(g.odk) - S.skret * .07 * lim(v / 4, 0, 1) + S.wir * .012 * zapis.ruch) * s; if (DRUGA && g.stan === 'zjazd') { const c = lim(S.chw || 0, 0, 1); rl += c * (.05 * Math.sin(t * 15) - .09 * S.skret); ry += c * .035 * Math.sin(t * 11 + 1); } } else ry = g.kurs; if (wsk) { rp -= JB.jest ? Math.sin(gl3(lim(g.t / TWJ / .92, 0, 1)) * Math.PI) ** 1.3 * .42 : Math.sin(s * Math.PI) * (g.brz ? .34 : NB.jest ? .20 : .10); }
  if (g.brz && g.stan === 'zjazd') { rp -= od.s * .04 * trz + od.e * .24; tv.set(0, -.012 * od.s, -.04 * od.s).applyQuaternion(A.sanie.quaternion); kam.p.add(tv); }
  else if (g.stan === 'zjazd' && od.e > .001) { rp -= od.e * .30 + od.s * .055 * trz; tv.set(0, -.012 * od.s, -.05 * od.e - .055 * od.s).applyQuaternion(A.sanie.quaternion); kam.p.add(tv); }
  kam.p.y += dr.dy - g.wst * g.wst * .060 * trz * s; rp += dr.p - g.wst * .045 * trz * Math.sin(t * 30); rl += bob * mix(.007, .022, rn) * Math.sin(b); ry += dr.k; const bk = bob * mix(.014, .034, rn) * Math.sin(b) + dr.x; kam.p.x += Math.cos(ry) * bk; kam.p.z -= Math.sin(ry) * bk;
  if (DRUGA && g.stan === 'idzie' && posl.r > .1) { const q = posl.r * zapis.ruch; rl += .09 * q * Math.sin(t * 12); rp -= .05 * q; ry += .03 * q * Math.sin(t * 9 + 1); }
  if (g.up) { const u = g.up, w = u.wst; kam.p.copy(u.p); ry = u.yaw + (u.pieszo ? lim(kat(g.kurs - u.ry), -.9, .9) : (g.odk - u.odk) * w); rp = u.pit + (g.pit - u.pit0) * w + dr.p * w; rl = u.roll; kam.roll = rl; kam.p.y += odd * w; }
  if (g.orz) { const o = g.orz; kam.p.copy(o.p); ry = o.yaw; rp = o.pit + dr.p * .5; rl = o.roll; kam.roll = rl; kam.p.y += odd * .5; }
  if (DRUGA && boi.t >= 0) { boi.t += dt; const u = boi.t / BOI; if (u >= 1 || g.up || g.orz) boi.t = -1; else if (!REDUCE) { ry += .34 * Math.sin(u * 5 * Math.PI) * Math.sin(u * Math.PI) ** .7; rp -= .06 * Math.sin(u * Math.PI); } }
  rp += GE.pit * zapis.ruch; rl += GE.rol * zapis.ruch;
  if (SN.k > 0 && !g.up && !g.orz) { rp -= .16 * SN.k; kam.p.y += .012 * Math.sin(SN.k * 3); }
  // nie da się spojrzeć tam, gdzie kończą się rękawy i nogawki: granica liczona względem pochylenia sanek, ciaśniejsza przy patrzeniu w bok
  { const bokL = lim(Math.abs(g.odk) / BOK_MAX, 0, 1), d = g.orz ? -9 : g.up ? (g.up.wst > .99 ? -.62 : -9) : mix(DOL_IDZIE, S.pochyl * (g.stan === 'zjazd' || g.stan === 'koniec' || wsk ? 1 : 0) + (g.brz ? mix(DOL_BRZUCH, -.22, bokL * bokL) : mix(DOL_SANKI, DOL_BOK, bokL * bokL)), s), wz = rp - g.pit; rp = Math.max(rp, d); g.pitMin = d - wz; }
  kam.rp = rp; kam.roll = g.up || g.orz ? rl : wyg(kam.roll, rl, 9, dt); eu.set(lim(rp, -1.35, 1.3), ry, kam.roll + dr.r); kam.q.setFromEuler(eu); cam.position.copy(kam.p); cam.quaternion.copy(kam.q);
  g.fov = wyg(g.fov, REDUCE ? 0 : s * (lim((v - 2) / 6, 0, 1) * 13 + (DRUGA ? lim((v - 8) / 12, 0, 1) * 13 : 0)) + rn * (1 - s) * 5, 4, dt); const hf = Math.tan((78 + g.fov) * Math.PI / 360), vf = Math.max(hf / cam.aspect, .52) * (1 - .53 * GP.zb); cam.fov = 2 * Math.atan(vf) * 180 / Math.PI; ST.mm = 18 / (vf * cam.aspect); cam.updateProjectionMatrix(); cam.updateMatrixWorld(true); ruchKamery(dt);
  nosKrok(dt, rn); g.ry = ry; gesty(dt, rn); rece(dt, b, bob, rn, rp);
}
// ---------------------------------------------------------------- gesty całych rąk
const NADG = { p: [0, 1].map(() => V()), v: V(), s: [0, 1].map(() => ({ x: 0, y: 0, vx: 0, vy: 0 })) };
const BLK = DRUGA ? M2.BALKON : [31, 8.4, 96], widzi = (x, y, z, c) => { tv.set(x, y, z).sub(kam.p).normalize(); tw.set(0, 0, -1).applyQuaternion(kam.q); return tv.dot(tw) > c; };
function gesty(dt, rn) {
  const w = g.stan === 'idzie' && g.siad < .05 && !g.up && !g.orz && g.niz < .12 && rn < .12 && !(wej().b && wej().y > 0) && SN.t < 0 && !GP.stan && GP.w <= 0 && nos.t < 0 && !ZN.oglada() && !document.querySelector('dialog[open]') && !(DRUGA && posl.r > .3);
  if (w && FA.nowa()) { const p = FA.nowa(true); if (p.y > 0 && Math.random() < .7 && widzi(p.x, p.y, p.z, .80)) GS.zamow('pokazuje', { cel: p }, .15, .8); }
  { const p = PN.pan, d = Math.hypot(p.x - g.x, p.z - g.z); if (p.jest && d < 9 && !p.zly && !g.pozdr && widzi(p.x, p.y + 1.4, p.z, .82)) { g.pozdr = 1; GS.zamow('macha', {}, .2, 4); } else if (!p.jest) g.pozdr = 0; }
  if (g.stan !== 'koniec') GS.losuj(dt, w, g.v || 0, g.naSzczycie, JB.jest); GS.krok(dt, kam.p, kam.q);
}
/** Nadgarstek nie jest sztywny: dłoń zostaje w tyle za ruchem przedramienia i dogania je z lekkim przestrzeleniem. */
function nadgarstek(i, dt, R, ile) {
  const o = NADG.p[i], S_ = NADG.s[i], v = NADG.v; if (dt > 0) { v.copy(R.g.position).sub(kam.p); tu.copy(v).sub(o).divideScalar(dt); o.copy(v); if (tu.lengthSq() > 9) tu.set(0, 0, 0); tu.applyQuaternion(tq.copy(R.g.quaternion).invert()); const cx = lim(-tu.y * 46, -20, 20) * ile, cy = lim(tu.x * 38, -15, 15) * ile; for (let n = Math.ceil(dt / .008), h = dt / n; n > 0; n--) { S_.vx += ((cx - S_.x) * 330 - 15 * S_.vx) * h; S_.x += S_.vx * h; S_.vy += ((cy - S_.y) * 330 - 15 * S_.vy) * h; S_.y += S_.vy * h; } }
  return S_;
}
// ---------------------------------------------------------------- żywe palce
// Każda dłoń: poza podstawowa + drobny ruch każdego palca we własnym tempie (z chwilami spokoju) + co parę sekund gest. Skala zgięcia jak w aktorzy.js: 0 otwarta, 1 pięść, 2 mocny chwyt.
const garb = (u, a, w, t, o) => gl3((u - a) / w) * (1 - gl3((u - a - w - t) / o)), ku = (l, f, c, k) => { l[f] += (c - l[f]) * k; }, pusc = (c, f, k) => { ku(c.m, f, Math.min(.50, c.m[f] - .30), k); ku(c.p, f, Math.min(.34, c.p[f] - .35), k); };
// gest: [czas, ruch(u: czas od początku, c: cel, P: dłoń, q(f): kolejność palca 0..3)]
const GEST = {
  fala: [1.95, (u, c, P, q) => { for (let f = 0; f < 4; f++) { const o = q(f) * .13, a = garb(u, o, .28, .02, .34), z = garb(u, .62 + o, .26, .06, .46); ku(c.m, f, -.05, a * .85); ku(c.p, f, -.10, garb(u, o + .05, .28, .02, .34) * .9); ku(c.m, f, .80, z * .6); ku(c.p, f, 1.05, z * .8); } c.t += (-.15 - c.t) * garb(u, .20, .4, .1, .5) * .7; }],
  pociera: [2.7, (u, c) => { const e = garb(u, 0, .45, 1.45, .55), w = Math.sin(u * 9.4) * garb(u, .4, .2, 1.1, .3); [.60, .66, .74, .82].forEach((v, f) => ku(c.m, f, v, e)); [.55, .62, .72, .82].forEach((v, f) => ku(c.p, f, v, e)); c.p[0] += .10 * w; c.p[1] -= .08 * w; c.m[1] += .03 * w; c.o = e; c.os = w; }],
  piesc: [3.3, (u, c, P, q) => { for (let f = 0; f < 4; f++) { const e = garb(u, q(f) * .06, .36, 1.45 - q(f) * .02, .60), r = garb(u, 2.35 + q(f) * .05, .30, .05, .50), d = e * P.sp * .035 * szm(u * 11, f + 60); ku(c.m, f, 1.75, e); ku(c.p, f, 1.9, e); c.p[f] += d; ku(c.m, f, -.15, r * .7); ku(c.p, f, -.1, r * .7); } c.o *= 1 - garb(u, 0, .3, 1.8, .4); c.t += (1.6 - c.t) * garb(u, .28, .34, 1.05, .40); c.r += .6 * garb(u, 2.4, .3, .05, .5); }],
  prost: [1.9, (u, c, P, q) => { for (let f = 0; f < 4; f++) { const e = garb(u, q(f) * .05, .38, .45, .65); ku(c.m, f, -.45, e); ku(c.p, f, -.30, e); } const e = garb(u, .08, .4, .4, .6); c.t += (-.7 - c.t) * e; c.r += 1.1 * e; }],
  bebni: [2.1, (u, c, P, q) => { const e = garb(u, 0, .28, 1.25, .45); for (let f = 0; f < 4; f++) { let w = 0; for (let n = 0; n < 3; n++) w += garb(u, .26 + n * .46 + q(f) * .085, .08, .01, .13); ku(c.m, f, .22, e); ku(c.p, f, .50, e); c.m[f] += .42 * w * e; c.p[f] += .10 * w * e; } }],
  jeden: [1.25, (u, c, P) => { const e = garb(u, 0, .20, .10, .32), z = garb(u, .46, .18, .10, .40); for (let f = 0; f < 4; f++) { const w = f === P.los ? 1 : Math.abs(f - P.los) === 1 ? .22 : 0; pusc(c, f, w * e); c.m[f] += .5 * w * z; c.p[f] += .5 * w * z; } }],
  chwyt: [2.1, (u, c, P, q) => { const z = garb(u, 1.12, .22, .18, .5); for (let f = 0; f < 4; f++) { const e = garb(u, .10 + q(f) * .21, .17, .08, .22); pusc(c, f, e); c.m[f] += .9 * z; c.p[f] += .9 * z; } c.od = .42 * garb(u, 0, .22, .10, .28) + .30 * garb(u, .62, .2, .06, .26); c.t += .7 * z; c.n += .30 * z; }],
  scisk: [1.3, (u, c, P, q) => { let s = 0; for (let f = 0; f < 4; f++) { const e = garb(u, q(f) * .05, .20, .25, .55); c.m[f] += .9 * e; c.p[f] += .9 * e; s += e / 4; } c.t += .7 * s; c.n += .35 * s; }],
};
// tryb dłoni: gesty do losowania, przerwa między nimi [od, do] s, siła drobnego ruchu
const TRYB = { wolna: [['fala', 'pociera', 'piesc', 'fala', 'prost'], .5, 2.4, 1], bieg: [['fala', 'piesc'], 1.5, 4, .6], stoi: [['piesc', 'bebni', 'pociera', 'prost', 'fala'], .25, 1.5, 1.2], sznur: [['chwyt', 'jeden', 'jeden', 'scisk'], .9, 3, .6], jazda: [['jeden', 'scisk', 'chwyt', 'jeden'], 1.4, 4, .5], snieg: [['fala', 'jeden', 'piesc', 'prost'], .5, 1.6, .9], cisza: [[], 1, 1, 0], lot: [[], 1, 1, 0] };
const PL = [0, 1].map((i) => ({ i, c: { ...A.stanDloni(), m: [0, 0, 0, 0], p: [0, 0, 0, 0] }, tryb: '', gest: null, u: 0, za: .6 + i * 1.1, los: 0, kier: 0, ost: '', uw: 0, obr: .8, sp: 1, gotowa: false }));
// przy geście wolna dłoń podnosi się do oczu, przestaje machać i obraca się tak, żeby było widać palce
const OBR = { fala: .28, prost: .22, bebni: .20, piesc: .55, pociera: .85 };
/** Palce dłoni i: tr = tryb, x = zgięcie podstawowe palców, n = nadgarstek, kc = kciuk, roz = rozstaw, dod(c) = dodatek trybu (lot, śnieg). */
function palce(i, dt, tr, x, n, kc, roz = 1, dod = null) {
  const P = PL[i], c = P.c, R = RE[i], s = R.st, t = g.czas + i * 31.7, sp = P.sp = REDUCE ? 0 : zapis.ruch, [lista, od, dd, zy] = TRYB[tr], am = mix(.45, 1, sp);
  if (tr !== P.tryb) { P.tryb = tr; if (P.gest && !lista.includes(P.gest)) P.gest = null; P.za = Math.min(P.za, od + Math.random() * .6); }
  if (P.gest) { P.u += dt * mix(.75, 1, sp); if (P.u >= GEST[P.gest][0]) { P.gest = null; P.za = (od + Math.random() ** 1.6 * (dd - od)) * mix(2.4, 1, sp); } }
  else if (lista.length && (P.za -= dt) <= 0) { do P.gest = lista[Math.random() * lista.length | 0]; while (P.gest === P.ost); P.ost = P.gest; P.u = 0; P.los = Math.random() * 4 | 0; P.kier = Math.random() < .7 ? 1 : 0; }
  if (dt > 0) { const u = P.gest && P.u < GEST[P.gest][0] - .45 && (tr === 'wolna' || tr === 'stoi' || tr === 'sznur' && P.gest !== 'jeden') ? 1 : 0; P.uw = wyg(P.uw, u, u ? 5 : 2.6, dt); P.obr = wyg(P.obr, u ? OBR[P.gest] ?? .8 : .8, u ? 5.5 : 2.2, dt); }
  // poza podstawowa: luźna dłoń nie jest równa, mały palec zgina się mocniej niż wskazujący
  const luz = lim(1 - Math.abs(x - .5) * 2, 0, 1), akt = zy * am * gl3((szm(t * .27, 21) + .25) / .6); c.n = n; c.r = roz; c.t = kc; c.o = c.os = c.od = c.wx = c.wy = 0;
  for (let f = 0; f < 4; f++) { const b = x + (f - 1.5) * .055 * luz, w = .62 + f * .13; c.m[f] = b + akt * .13 * szm(t * w, 30 + f); c.p[f] = b + akt * .19 * szm(t * w * 1.23 + .4, 40 + f); }
  c.t += akt * .16 * szm(t * .55, 50); if (dod) dod(c, t, am);
  if (P.gest) { const m0 = c.m.slice(), p0 = c.p.slice(), t0 = c.t, n0 = c.n, r0 = c.r; GEST[P.gest][1](P.u, c, P, (f) => P.kier ? 3 - f : f); if (am < 1) { for (let f = 0; f < 4; f++) { c.m[f] = mix(m0[f], c.m[f], am); c.p[f] = mix(p0[f], c.p[f], am); } c.t = mix(t0, c.t, am); c.n = mix(n0, c.n, am); c.r = mix(r0, c.r, am); } }
  GS.palce(i, c); { const f = i && (tr === 'sznur' || tr === 'jazda') || !i && tr === 'jazda' ? .22 : tr === 'cisza' && !GS.zajeta(i) || tr === 'snieg' || tr === 'lot' ? 0 : 1, b = nadgarstek(i, dt, R, f * sp * (GS.zajeta(i) && GS.OBUR(GE.n) ? .35 : 1)); c.wx += b.x; c.wy += b.y; }
  // stawy doganiają cel z różną bezwładnością: najpierw kostka, na końcu opuszek
  const k = dt > 0 && P.gotowa ? (q) => 1 - Math.exp(-dt * q) : () => 1; P.gotowa = true; R.pl = P; const km = k(20), kp = k(16), kd = k(12), mx = dt > 0 ? dt * 7 : 9, kr = (d) => lim(d, -mx, mx); for (let f = 0; f < 4; f++) { s.m[f] += kr((lim(c.m[f], -.6, 2.15) - s.m[f]) * km); s.p[f] += kr((lim(c.p[f], -.5, 2.15) - s.p[f]) * kp); s.d[f] += kr((lim(c.p[f], -.5, 2.15) - s.d[f]) * kd); }
  s.t += kr((lim(c.t, -1, 2) - s.t) * k(13)); s.o += kr((c.o - s.o) * k(14)); s.os += (c.os - s.os) * k(22); s.od += (c.od - s.od) * k(18); s.r += (c.r - s.r) * k(12); s.n += (lim(c.n, 0, 2) - s.n) * k(24); s.wx += (c.wx - s.wx) * k(26); s.wy += (c.wy - s.wy) * k(26); A.palceDoKarty(R, dt);
}
const lw = new THREE.Vector3(); let drI = 0; const drz = (k) => S.lot ? 0 : .6 * szm(g.czas * 17 + drI * 4.7, 60 + k) + .4 * szm(g.czas * 31 + drI * 2.3, 62 + k);
function rece(dt, b, bob, rn, rp) {
  const s = g.siad; A.REK.value = .8 * Math.max(lim(s * 6, 0, 1) * (1 - g.upad), GP.wr * .12); const otw = g.upad, od_e = od.e, od_b = od.b; const zb = lim(-rp - .5, 0, .8); g.lotR = wyg(g.lotR || 0, g.stan === 'zjazd' && S.lot ? 1 : 0, S.lot ? 9 : 14, dt);                       // przy patrzeniu w dół dłonie podnoszą się do kadru
  for (const i of [0, 1]) {
    drI = i; const sg = i ? 1 : -1, c = cel[i], ph = b + (i ? Math.PI : 0), od = Math.sin(g.fazaO || 0) * .006; let nK = 0, lK = 0;
    // idąc: pięści przed brzuchem, w biegu pracują na zmianę; prawa trzyma sanki krótko
    bA.set(sg * mix(.152, .170, rn), mix(-.196, -.185, rn) + od + bob * (Math.abs(Math.sin(ph / 1)) * mix(.010, .035, rn)), mix(-.45, -.42, rn) + bob * Math.sin(ph) * mix(.012, .060, rn)); eu.set(mix(.42, .55, rn) + bob * Math.sin(ph) * rn * .22, sg * mix(.42, .30, rn), sg * mix(-.12, -.30, rn)); qa.setFromEuler(eu); eu.set(rp * .72 + zb * .10, g.ry, kam.roll * .5); qb.setFromEuler(eu); 
    // idąc: prawa pięść trzyma sznurek (małym palcem do sanek), lewa jest wolna i pracuje do kroku
    { const r1 = 1 - rn, k1 = Math.sin(ph), sz = g.szarp || 0; if (i) { bA.set(mix(.150, .19, rn), mix(-.165, -.19, rn) + od + bob * Math.abs(k1) * .010, mix(-.43, -.42, rn) + bob * k1 * mix(.010, .045, rn) + sz * .035); const u = PL[1].uw * r1; bA.x -= .014 * u; bA.y += .026 * u; bA.z += .018 * u; tq.setFromEuler(eu.set(mix(.26, .45, rn) + .10 * u, mix(.62, .30, rn), mix(-.72, -.50, rn) + .26 * u)); } else { const u = PL[0].uw, w = bob * k1 * (1 - .78 * u); bA.set(mix(-.225, -.165, u), mix(-.285, -.208, u) + od + w * .035 + bob * rn * .06, mix(-.36, -.40, u) - w * mix(.085, .13, rn)); tq.setFromEuler(eu.set(mix(.34, .52, u) + w * .30, mix(-.16, -.30, u), PL[0].obr)); } qa.copy(tq); }
    bA.applyQuaternion(qb).add(kam.p); qa.premultiply(qb);
    if (!i && nos.t >= 0 && s < .5) {                            // lewa wyciera nos wierzchem rękawiczki: w górę, dwa pociągnięcia w bok, w dół
      const k = gl3(nos.t / .42) * gl3((NOS_T - nos.t) / .45), r = gl3((nos.t - .40) / .18) * gl3((1.25 - nos.t) / .15), f = Math.sin((nos.t - .40) * 7.4) * r; nK = k; tv.set(-.062 + f * .045, -.098 + Math.abs(f) * .010, -.170).applyQuaternion(kam.q).add(kam.p); bA.lerp(tv, k); bA.y -= Math.sin(k * Math.PI) * .02; tq.setFromEuler(eu.set(.42, -1.02 - f * .14, .30)).premultiply(kam.q); qa.slerp(tq, k);
    }
    if (SN.t >= 0) { SK.reka(i, bA, qa, kam.p, kam.q, g.ry, od + bob * .008 * Math.sin(b)); }
    if (GP.w > 0) GL.reka(i, bA, qa, kam.p, g.ry);
    if (GS.zajeta(i) && (g.stan === 'idzie' || g.stan === 'wskok')) GS.reka(i, bA, qa);
    // na saniach: nad kolanami, przy skręcie jedna ręka ciągnie
    const cg = lim(sg * S.skret, 0, 1), v = g.v || 0, dr = REDUCE ? 0 : lim(v / 8, 0, 1) * .006; bB.set(sg * (.155 + cg * .035 + g.lotR * .02), .665 + cg * .03 - S.hamulec * .02 + drz(1) * dr + g.lotR * .045 - g.wst * g.wst * .035 * zapis.ruch, -.15 + cg * .085 + S.hamulec * .07 + drz(2) * dr - g.lotR * .02); eu.set(.34 + cg * .20, sg * .34, sg * (-.10 - cg * .22)); tq.setFromEuler(eu); if (od_e > .001) { const f = gl3(od_e); bB.lerp(tv.set(sg * .235, .455, -.03), f); tq.slerp(tm2.setFromEuler(eu.set(-.35, sg * .10, sg * -.75)), f); } if (g.brz) brzDlon(i, sg, cg); if (JB.jest) JA.dlon(sg, cg, drz(1) * dr * .5, bB, tq); if (NB.jest) NA.dlon(sg, cg, drz(1) * dr * .5, bB, tq); bB.applyQuaternion(A.sanie.quaternion).add(A.sanie.position); tq.premultiply(A.sanie.quaternion); { const q = JB.jest && g.stan === 'wskok' ? gl3(i ? g.t / TWJ / .30 : (g.t / TWJ - .34) / .50) : s; c.p.lerpVectors(bA, bB, q); c.q.slerpQuaternions(qa, tq, q); } if (g.brz && g.stan === 'wskok') c.p.add(tv.set(sg * .03, .17, -.15).multiplyScalar(Math.sin(s * Math.PI)).applyQuaternion(kam.q)); // w szczupaku ręce wyciągnięte przed siebie
    if (GS.zajeta(i) && g.stan === 'koniec') GS.reka(i, c.p, c.q);
    if (g.up) {                                                  // w locie ręce szukają podparcia, na śniegu się na nim opierają
      const u = g.up, l = u.lad ? gl3((u.t - Math.max(u.tLad, u.pelny ? .74 : .3)) / .24) : 0, t1 = u.t * 11 + i * 2.4; lK = l; eu.set(0, g.ry, 0); qb.copy(kam.q).slerp(tm2.setFromEuler(eu), l); bB.set(sg * (.25 + .05 * Math.sin(t1)), -.13 + .07 * Math.cos(t1 * .8), -.40).applyQuaternion(kam.q); tv.set(sg * mix(.19, .50, u.wst), 0, mix(-.40, -.52, u.wst) - .05 * i).applyQuaternion(qb); bB.lerp(tv, l).add(kam.p); const y = wys(bB.x, bB.z) + .038; bB.y = Math.max(y, mix(bB.y, y, l));
      tw.set(sg * mix(.17, .44, u.wst), mix(-.24, -.40, u.wst), mix(.06, .12, u.wst)).applyQuaternion(qb).add(kam.p).sub(bB).normalize(); tw.y = lim(tw.y, -.5, .62); tw.normalize(); tv.set(0, 1, 0); tu.crossVectors(tv, tw).normalize(); tv.crossVectors(tw, tu); mI.makeBasis(tu, tv, tw); tq.setFromRotationMatrix(mI); c.p.lerp(bB, otw); c.q.slerp(tq, otw);
    }
    if (g.orz) {                                                 // orzełek: ręce lecą na boki, potem leżą grzbietem na śniegu i zataczają łuki
      const o = g.orz; eu.set(0, o.k, 0); qb.copy(kam.q).slerp(tm2.setFromEuler(eu), o.sn); tv.set(sg * .40, -.10, -.34).applyQuaternion(kam.q).add(kam.p); OR.dlon(o, i, bB, tw); bB.lerpVectors(tv, bB, Math.max(o.sn, lim((o.t - o.t2 + .2) / .2, 0, 1) * (o.t < o.t5 ? 1 : 0))); if (o.t > o.t5) { tv.set(sg * .30, -.42, -.10).applyQuaternion(tm2).add(kam.p); tv.y = Math.max(tv.y, wys(tv.x, tv.z) + .06); bB.lerp(tv, 1 - o.sn); }
      tu.set(sg * .19, -.20, .05).applyQuaternion(qb).add(kam.p).sub(bB).normalize(); tw.lerp(tu, 1 - o.sn).normalize(); tv.set(0, o.sn > .5 ? -1 : 1, 0); tu.crossVectors(tv, tw).normalize(); tv.crossVectors(tw, tu); tq.setFromRotationMatrix(mI.makeBasis(tu, tv, tw)); c.p.lerp(bB, o.rece); c.q.slerp(tq, o.rece);
    }
    const R = RE[i], w = 1 - Math.exp(-dt * mix(g.orz ? 40 : 26, 60, s)); if (dt > 0) { tu.copy(kam.p).sub(kam.pp || kam.p); R.g.position.add(tu); } R.g.position.lerp(c.p, dt > 0 ? w : 1); R.g.quaternion.slerp(c.q, dt > 0 ? w : 1); const na = lim(cg * .9 + S.hamulec * .5 * s + rn * .4, 0, 1) * (1 - otw); const pred = g.stan === 'zjazd' ? lim((v - 4) / 5, 0, 1) * .55 * s : 0, nk = Math.max(na, pred) * (1 - otw);
    // palce: x = zgięcie, n = nadgarstek (z nim wędruje otwór na sznurek)
    if (g.up) { const u = g.up, w = u.wst; palce(i, dt, u.lad && w > .6 ? 'snieg' : 'lot', mix(1, 0, otw), 1 - otw, mix(1, -.3, otw), 1, (c, t, am) => { for (let f = 0; f < 4; f++) { const lt = -.30 + am * .34 * szm(u.t * 4.6 + f * 3.1, 70 + f + i * 9), gr = am * .22 * szm(u.t * 1.9, 80 + f + i * 9) * (1 - w), sn = mix(.34, .20, w) + f * .03; c.m[f] = mix(c.m[f], mix(lt, sn + gr * .5, lK), otw); c.p[f] = mix(c.p[f], mix(lt * .8, mix(.74, .34, w) + gr, lK), otw); } c.r = mix(1, mix(2.5, mix(1.7, 1.2, w), lK), otw); c.t = mix(1, mix(-.8, .05, lK), otw); }); }
    else if (g.orz && g.orz.rece > .3) palce(i, dt, g.orz.sn > .5 ? 'snieg' : 'lot', .16, .5, 0, 1.7);
    else if (JB.jest && s > .5) palce(i, dt, 'jazda', 1.25, 1, 1.15, 1); else if (NB.jest && s > .5) palce(i, dt, 'jazda', 1.0, 1, .9, 1);
    else if (g.brz && s > .5) { const q = od_b, m = 1 + nk * .5; palce(i, dt, q > .3 ? 'cisza' : 'jazda', mix(m, .24, q), mix(m, .45, q), mix(m, .10, q), mix(1, 1.4, q)); }
    else if (SN.t >= 0 && s < .5) palce(i, dt, 'cisza', ...SK.palce(i));
    else if (GP.w > 0) palce(i, dt, 'cisza', ...GL.palce(i));
    else if (i || s > .5) palce(i, dt, GS.zajeta(i) ? 'cisza' : s > .5 ? 'jazda' : 'sznur', 1 + nk, 1 + nk, 1 + nk);
    else { const st = lim(1 - (g.v || 0) / .5, 0, 1); palce(i, dt, nK > .02 || GS.zajeta(0) ? 'cisza' : rn > .3 ? 'bieg' : st > .5 ? 'stoi' : 'wolna', mix(mix(mix(.46, .74, rn), 1, s * 2), .70, nK), mix(.55, 1, Math.max(s * 2, rn * .5)), mix(mix(.10, 1, s * 2), .25, nK)); }
    R.na = lim(R.st.n - 1, 0, 1) * (1 - otw); R.g.updateMatrixWorld(true); if (i) SK.wDloni(R);
  }
  if (JB.jest && (g.stan === 'idzie' || g.stan === 'orzel' || g.stan === 'poslizg')) jabReka(dt);
  GL.nacisk(PS.uDl.value, RE); (kam.pp ||= V()).copy(kam.p); A.nogi.visible = !!g.up || (g.orz ? g.orz.nogi : s > (inne() && g.stan === 'wskok' ? .22 : .55) && !g.brz); A.sanie.userData.uSiedzi.value = s; A.sanie.updateMatrixWorld(true); A.sanie.userData.uOb.value.setFromMatrix4(A.sanie.matrixWorld);
  if (JB.jest) return;
  // lina od węzłów na drążku przez obie pięści
  const L = A.LINA, o = L.odc, ch = (i, d, out) => { const R = RE[i], sg = i ? -1 : 1; out.lerpVectors(A.CHWYT[0], A.CHWYT[1], R.na); out.x = (out.x + d) * sg; return out.applyMatrix4(R.g.matrixWorld); };
  // przy śnieżce sznurek przechodzi z prawej pięści na lewy przegub, a potem do lewej pięści
  const trzyma = (d, out) => { ch(1, d, out); if (SN.lina > 0) { ch(0, d, tu); tu.lerp(lw.set(0, -.030 + d * .6, .052).applyMatrix4(RE[0].g.matrixWorld), SN.nadg); out.lerp(tu, gl3(SN.lina)); } return out; };
  const cs = mix(1.12, .80, s) * (1 - .35 * gl3(g.bieg)); L.dl[0] = L.dl[2] = Math.max(cs, 0); L.dl[1] = .46; (NB.jest ? NA.czub(-1, tv) : tv.copy(A.WEZLY[0])).applyMatrix4(A.sanie.matrixWorld); o[0].a.copy(tv); (NB.jest ? NA.czub(1, tv) : tv.copy(A.WEZLY[1])).applyMatrix4(A.sanie.matrixWorld); o[2].b.copy(tv);
  const luzna = otw > .5 || !!g.orz || GP.w > .5; if (luzna) { for (const [k, i] of [[0, 0], [2, 1]]) { const e = k ? 'a' : 'b'; tv.set(i ? .22 : -.22, .02, -1.0).applyMatrix4(A.sanie.matrixWorld); tv.y = wys(tv.x, tv.z) + .01; o[k][e].lerp(tv, .2); o[k][k ? 'ka' : 'kb'].set(0, 0, 0); } o[1].a.copy(o[0].b); o[1].b.copy(o[2].a); o[1].ka.set(0, 0, 0); o[1].kb.set(0, 0, 0); }
  else if (s < .5) {                                            // jedna ręka: oba końce wchodzą w prawą pięść od spodu
    trzyma(0, o[2].a); o[0].b.copy(o[2].a); trzyma(-.052, tv); o[2].ka.copy(tv).sub(o[2].a); o[0].kb.copy(o[2].ka); tw.set(0, .004, .006).applyQuaternion(RE[1].g.quaternion); o[2].a.add(tw); o[0].b.sub(tw);
    trzyma(0, o[1].a); o[1].b.copy(o[1].a); o[1].ka.set(0, 0, 0); o[1].kb.set(0, 0, 0); L.dl[1] = .001; g.jedna = true; for (const q of o[1].p) q.copy(o[1].a); for (const q of o[1].q) q.copy(o[1].a);
  }
  else if (NB.jest) {                                           // na nartosankach sznurek przechodzi z pięści na kolumnę kierownicy
    const f = g.stan === 'wskok' ? gl3((s - .5) / .45) : 1; trzyma(0, tw); for (const [e, k] of [[o[0].b, -1], [o[2].a, 1]]) e.lerpVectors(tw, NA.palak(k, tu).applyMatrix4(A.sanie.matrixWorld), f); o[1].a.copy(o[0].b); o[1].b.copy(o[2].a); for (const q of [o[0].kb, o[1].ka, o[1].kb, o[2].ka]) q.set(0, 0, 0); L.dl[0] = L.dl[2] = mix(.50, 0, f); L.dl[1] = .05; g.jedna = true;
  }
  else if (g.brz) {                                             // na brzuchu sznurek leży na deskach, przyciśnięty piersią
    for (const [e, x] of [[o[0].b, -.085], [o[2].a, .075]]) e.set(x, .268, -.20).applyMatrix4(A.sanie.matrixWorld); o[1].a.copy(o[0].b); o[1].b.copy(o[2].a); for (const q of [o[0].kb, o[1].ka, o[1].kb, o[2].ka]) q.set(0, 0, 0); L.dl[0] = L.dl[2] = .30; L.dl[1] = .20; g.jedna = true;
  }
  else { ch(0, 0, o[0].b); o[0].kb.copy(ch(0, -.052, tv)).sub(o[0].b); o[1].a.copy(o[0].b); o[1].ka.copy(ch(0, .052, tv)).sub(o[1].a); ch(1, 0, o[2].a); o[2].ka.copy(ch(1, -.052, tv)).sub(o[2].a); o[1].b.copy(o[2].a); o[1].kb.copy(ch(1, .052, tv)).sub(o[1].b); L.dl[1] = Math.max(.46, o[1].a.distanceTo(o[1].b) * 1.03); if (g.jedna) { g.jedna = false; for (let j = 0; j < o[1].p.length; j++) { const f = j / (o[1].p.length - 1); o[1].p[j].lerpVectors(o[1].a, o[1].b, f).y -= Math.sin(f * Math.PI) * .10; o[1].q[j].copy(o[1].p[j]); } } }
  // lina nie może być krótsza niż odległość do pięści
  if (s < .5 && !luzna) for (const [k, a, b, kk] of [[0, o[0].a, o[0].b, o[0].kb], [2, o[2].b, o[2].a, o[2].ka]]) L.dl[k] = Math.max(L.dl[k], tw.copy(b).add(kk).distanceTo(a) * 14 / 13);
  else for (const k of [0, 2]) { const d = o[k].a.distanceTo(o[k].b); L.dl[k] = Math.max(L.dl[k], d * 1.015 + .02); } tu.copy(kam.p).sub(kam.pl || kam.p); (kam.pl ||= V()).copy(kam.p); if (tu.length() > 1) tu.set(0, 0, 0); A.linaKrok(dt, g.linaReset, tu.multiplyScalar(.93)); g.linaReset = false;
}

// ---------------------------------------------------------------- oddech, światło, dźwięk
const gr = [0, 0, 0]; let cien = 1, emO = 0;
/** Ile światła latarń dochodzi w to miejsce (1 = bez zasłony); gr dostaje barwę odbitą od śniegu. */
function swiatloW(sx, sz, gr) { swiatloGruntu(sx, sz, gr); let E = .02; for (const l of LAMPY_TU) { const dx = l.p[0] - sx, dy = l.p[1] - wys(sx, sz), dz = l.p[2] - sz, r2 = dx * dx + dy * dy + dz * dz; E += l.c[0] * l.P * (l.f ?? 1) * (l.w ?? 1) / (4 * Math.PI ** 2) / r2 * Math.max(0, dy) / Math.sqrt(r2); } const alb = Math.max(.12, nawierzchnia(sx, sz).L); return lim((gr[0] / alb - .045) / E * 1.05, .12, 1.15); }
const chl = { x: 0, z: 0, ry: 0, vx: 0, vz: 0, stan: '', orz: null, up: null, oczy: 1 }, snk = { x: 0, z: 0, k: 0, v: 0 }, kulaPsa = { trzyma: false, lot: null }; chl.kula = kulaPsa;
const nies = () => JB.jest && JB.w > .5 && (g.stan === 'idzie' || g.stan === 'orzel');
function piesKrok(dt) {
  const j = g.stan === 'zjazd' || g.stan === 'wskok' || g.stan === 'koniec', p = A.sanie.position; chl.x = j && !g.up ? p.x : kam.p.x; chl.z = j && !g.up ? p.z : kam.p.z; if (g.stan === 'menu') { chl.x = g.x; chl.z = g.z; } chl.ry = g.ry || 0; chl.vx = g.stan === 'zjazd' ? S.vx : g.vx; chl.vz = g.stan === 'zjazd' ? S.vz : g.vz; chl.stan = g.stan; chl.orz = g.orz; chl.up = g.up; chl.gl = GP.pl; chl.oczy = kam.p.y; snk.x = nies() ? 999 : p.x; snk.z = p.z; tv.set(0, 0, -1).applyQuaternion(A.sanie.quaternion); snk.k = Math.atan2(-tv.x, -tv.z); snk.v = g.stan === 'zjazd' ? S.v : 0; kulaPsa.trzyma = SN.t > .45 && (SN.r < 0 || SN.kula > 0); kulaPsa.lot = SN.loty[SN.loty.length - 1] || null; PS.krok(dt, chl, snk, swiatloW);
}
function otoczenie(dt) {
  const zm = 1 - g.kond, gra = g.stan !== 'menu', om = mix(1.5, 8.6, lim(zm * 1.35, 0, 1)); g.fazaO = (g.fazaO || 0) + dt * om; const lm = lim((zm - .22) / .3, 0, 1); let ob = D.obwiednia(lm > .5 ? 'oddech_zmeczony' : 'oddech_spokojny'); if (ob < 0) ob = Math.max(0, Math.sin(g.fazaO)) ** 2; if (D.mowi()) ob = 1;
  if (gra && ob > .34) { emO += dt * mix(9, 26, lm) * ob; while (emO > 1) { emO--; tv.set((Math.random() - .5) * .03, -.13, -.20).applyQuaternion(kam.q).add(kam.p); tw.set((Math.random() - .5) * .14, -.10 + Math.random() * .1, -.75 - .5 * lm).applyQuaternion(kam.q); tw.x += g.vx * .82 + .10; tw.z += g.vz * .82; tw.y += .10; A.czastka(tv, tw, .03, .20 + .12 * lm, mix(.13, .34, lm), 1.0 + Math.random() * .6, 1, -.12); } }
  const p = A.sanie.position, sx = gra ? kam.p.x : p.x, sz = gra ? kam.p.z : p.z, c = swiatloW(sx, sz, gr); cien = wyg(cien, c, 5, dt); U.uCien.value = cien; for (const [i, k] of [[0, 'x'], [1, 'y'], [2, 'z']]) U.uGrunt.value[k] = wyg(U.uGrunt.value[k], gr[i], 5, dt);
  // cień chłopca i sanek na śniegu
  U.uSanI.value.copy(A.sanie.matrixWorld).invert(); U.uSanP.value.copy(p); const s = g.siad; if (gra) { tv.set(g.x, g.y + .10, g.z); tw.set(0, g.brz ? .30 : JB.jest ? .13 : NB.jest ? .41 : .32, g.brz ? .72 : NB.jest ? .24 : .16).applyMatrix4(A.sanie.matrixWorld); tv.lerp(tw, s); if (g.up || g.orz?.nogi) tv.set(0, .40, .20).applyMatrix4(A.nogi.matrixWorld); U.uGa.value.set(tv.x, tv.y, tv.z, mix(.10, .17, s)); tv.set(kam.p.x, kam.p.y - .12, kam.p.z); U.uGb.value.set(tv.x, tv.y, tv.z, .115); } else { U.uGa.value.y = -99; U.uGb.value.y = -98; }
  const v = g.v || 0, z = g.stan === 'zjazd', L = D.petlaUstaw, zi = z && !S.lot ? 1 : 0, sz2 = lim((v - 2.2) / 4.5, 0, 1), tr = S.teren === 'droga' || S.teren === 'trawa' ? 1 : 0; L('noc', .48); L('oddech_spokojny', gra ? .08 * (1 - lm) : 0); L('oddech_zmeczony', gra ? .30 * lm : 0, mix(.92, 1.06, lm)); L('slizg_szybki', zi * sz2 * .95 * (1 - tr * .4), mix(.82, 1.16, lim(v / 8, 0, 1)) + (DRUGA ? .22 * lim((v - 8) / 12, 0, 1) + (S.teren === 'lod' ? .16 : 0) : 0)); L('slizg_wolny', g.stan === 'poslizg' ? (g.up?.lad ? .5 * lim(v / 3, 0, 1) : 0) : zi * lim(v / 1.2, 0, 1) * (1 - sz2 * .8) * .9 * (1 + tr * .5), mix(.8, 1.15, lim(v / 4, 0, 1))); L('ped', lim((v - 2.5) / 6, 0, 1) ** 1.4 * 1.1 + (DRUGA ? .9 * lim((v - 8) / 12, 0, 1) : 0), mix(.8, 1.25, lim(v / 8, 0, 1)) + (DRUGA ? .25 * lim((v - 8) / 12, 0, 1) : 0)); L('hamowanie', zi * S.hamulec * lim(v / 3, 0, 1) * .9); L('skret', zi * Math.abs(S.skret) * lim((v - 1) / 4, 0, 1) * .55); L('ciagniecie', g.stan === 'idzie' ? lim(ciag.v / 1.7, 0, 1) * .42 : 0, mix(.85, 1.25, lim(ciag.v / 4, 0, 1)));
  if (gra) { const w = D.osiedle(dt, kam.p.x, kam.p.y, kam.p.z, g.ry || 0, !!g.up); if (w) { $('#wola').textContent = tl(w.t); g.wolaT = w.s; if (/pięć minut|Zaraz przyjdę/.test(w.t) && widzi(BLK[0], BLK[1], BLK[2], .72)) GS.zamow('macha', {}, .3, 3); } g.wolaT = (g.wolaT || 0) - dt; $('#wola').classList.toggle('jest', g.wolaT > 0); }
  let lb = 0; LAMPY.forEach((l, i) => { const zl = i === ZEPSUTA; lb = Math.max(lb, (1 - Math.hypot(l.p[0] - sx, l.p[2] - sz) / (zl ? 12 : 7)) * (zl ? (lampa.f < .1 ? .1 : 1.5 - .7 * lampa.f) : 1)); }); if (gra && lampa.trzask) D.trzask(...LAMPY[ZEPSUTA].p, lampa.trzask); L('lampa', Math.max(0, lb) * .22);
}
function ostrosc(dt) {                                            // ostrość tam, gdzie patrzy chłopiec
  tv.set(0, 0, -1).applyQuaternion(kam.q); let d = .6; while (d < 26) { if (kam.p.y + tv.y * d < wys(kam.p.x + tv.x * d, kam.p.z + tv.z * d)) break; d *= 1.09; } O.cel = lim(d, 1.1, g.stan === 'zjazd' ? 14 : 20); if (g.stan === 'koniec') O.cel = Math.min(O.cel, 2.4); if (GP.stan === 2) O.cel = GP.d; O.ostr = Math.exp(wyg(Math.log(O.ostr), Math.log(O.cel), 4.5, dt)); ST.f = g.stan === 'koniec' ? .55 : g.siad > .5 ? .95 : .8; U.uBlisko.value = .16; ST.eksp = .22; ST.smuga = zapis.ruch * g.siad;
}
// ---------------------------------------------------------------- interfejs
const el = { hud: $('#hud'), km: $('#km'), m: $('#m'), pod: $('#pod'), odb: $('#oddech'), rek: $('#rek'), skok: $('#skok'), cel: $('#celownik') }, komunikat = (t) => { el.skok.textContent = t; g.skokDo = g.czas + 1.8; };
const SIADASZ = () => JB.jest ? '<kbd>Spacja</kbd> siadasz na jabłuszku' : NB.jest ? '<kbd>Spacja</kbd> siadasz na nartosankach' : '<kbd>Spacja</kbd> siadasz, <kbd>E</kbd> na brzuch';
function hud() {
  if (SN.info) { komunikat(SN.info); SN.info = null; } el.skok.classList.toggle('jest', g.czas < (g.skokDo || 0)); el.cel.classList.toggle('jest', SN.gotowa && SN.r < 0);
  const z = g.stan === 'zjazd' || g.stan === 'koniec', w = g.stan === 'idzie'; el.hud.dataset.stan = g.stan; if (z) { el.km.textContent = Math.round((g.v || 0) * 3.6); el.m.textContent = lb(g.dyst); G.tabliczka(g.dyst, inne() ? 0 : g.rekM); } el.odb.style.setProperty('--k', (Math.ceil(g.kond * 10) / 10).toFixed(1)); el.odb.classList.toggle('malo', g.kond < .3); el.odb.classList.toggle('pelny', !w || g.kond > .985);
  const top = wys(g.x, g.z); let p = ''; if (w) { g.naSzczycie = top > (DRUGA ? M2.WIERZCH : 3.45); const n = DRUGA ? g.proba : zapis.rek.length; if (DRUGA && g.czas < boi.r - 1) p = ''; else if (g.zad) p = 'Zadyszka. Puść Shift i złap oddech.'; else if (g.naSzczycie) p = g.bieg > .5 ? SIADASZ() : g.kond < .6 ? 'Złap oddech przed rozbiegiem.' : inne() ? '<kbd>Shift</kbd> + <kbd>W</kbd> rozbieg, <kbd>Spacja</kbd> wskok' : '<kbd>Shift</kbd> + <kbd>W</kbd> rozbieg, <kbd>Spacja</kbd> albo <kbd>E</kbd> wskok'; else if (top < 1.2 && n < 3) p = 'Wejdź na górkę. <kbd>WASD</kbd> i mysz'; else if (g.bieg > .5) p = SIADASZ(); } else if (g.stan === 'zjazd' && (g.proba < 4 || g.t < 2)) p = od.n < ODP.ile && g.t < 4 && S.v < (JB.jest ? ODJ.vmax : 3.2) ? `<kbd>W</kbd> odpychaj się ${g.brz ? 'rękami' : JB.jest ? 'piętami' : 'nogami'}` : `<kbd>A</kbd> i <kbd>D</kbd> skręcaj, <kbd>S</kbd> hamuj ${g.brz ? 'butami' : 'nogami'}`; if (w && !p && !g.orzly && g.czas > 25 && (g.v || 0) < 1) p = '<kbd>Q</kbd> orzełek na śniegu'; if (w && !p && !SN.ile && g.czas > 32) p = 'Lewy przycisk myszy albo <kbd>F</kbd>: śnieżka'; { const bl = w && g.siad < .05 && SN.t < 0 && GL.mozna(g.x, g.z, 2.6) && (g.v || 0) < 1.2; el.hud.dataset.pies = GP.stan ? 'glaszcze' : bl ? 'blisko' : ''; if (bl && GP.ile < 3 && g.bieg < .5) p = '<kbd>G</kbd> głaszczesz psa'; if (GP.stan) p = GP.stan === 2 && GP.t > 1.5 && GP.t < 9 ? '<kbd>G</kbd> inna pieszczota, <kbd>W</kbd> wstajesz' : ''; } if (w && !GP.stan && g.siad < .05 && ZN.kusi(g.x, g.z)) p = 'Coś błyszczy w śniegu.'; if (g.czas < (g.infoDo || 0)) p = g.info; p = DT.podpowiedz(p); p = p && tl(p); if (p !== g.podp) { g.podp = p; el.pod.innerHTML = p; el.pod.classList.toggle('jest', !!p); }
}
const POW = { balwan: 'Bałwan był twardszy, niż wyglądał.', slup: 'Słup. Dobrze, że czapka gruba.', trzepak: 'Trzepak wygrał.', drzewo: 'Drzewo stało tu pierwsze.', jadace: 'Kierowca wyhamował. Ty nie.', auto: 'Zaparkowane auto. Lepiej stąd znikać.', zywoplot: 'Żywopłot. Pełno śniegu za kołnierzem.', krzak: 'Prosto w krzaki.', lawka: 'Ławka zajęta.', mur: 'Blok się nie przesunął.', kraniec: 'Dalej już nie wolno. Mama woła.', ...(DRUGA && { lod: 'Lód nie wybacza skręcania.' }) };
const OCENA = [[2100, 'Rekord podwórka'], [1650, 'Zjazd, o którym się opowiada'], [1100, 'Porządny zjazd'], [600, 'Dobry początek'], [0, 'Zjazd na rozgrzewkę']];
function pokazWynik() {
  if (DRUGA || inne()) return pokazWynik2(); const w = g.wynik, st = zapis.rek[0]?.p || 0, nowy = w.p > st && w.p > 0, rekM = zapis.rek[0]?.m || 0; zapis.rek.push({ p: w.p, m: +w.m.toFixed(1), k: Math.round(w.k), ...(w.s && { s: w.s }), t: g.proba + ':' + Date.now() }); const moj = zapis.rek[zapis.rek.length - 1]; zapis.rek.sort((a, b) => b.p - a.p); zapis.rek.length = Math.min(5, zapis.rek.length); zapisz(); rekord();
  $('#w-tyt').textContent = tl(nowy && st ? 'Nowy rekord' : OCENA.find((o) => w.p >= o[0])[1]); { const r = w.r && !w.r.ja && w.r, d = r && r.p - w.p; $('#w-pow').textContent = [w.z ? tl(POW[w.z] || '') : !r && w.p < st ? tl('Do rekordu zabrakło {0} pkt.', st - w.p) : '', r && (d >= 0 ? tl('{0}: zabrakło {1} pkt.', r.n, d + 1) : tl('{0}: wygrywasz o {1} pkt.', r.n, -d))].filter(Boolean).join(' '); } $('#w-m').textContent = lb(w.m) + ' m'; $('#w-k').textContent = Math.round(w.k) + ' km/h' + (w.s ? ' + ' + tl('{0} za styl', w.s) : ''); $('#w-styl').textContent = w.opis;
  RK.poZjezdzie(w, moj, w.t); zwolnij(); $('#wynik').showModal(); G.uloz($('#wynik')); const T0 = performance.now(), P = $('#w-pkt'); let op = -1; const lec = () => { const f = REDUCE || HEAD ? 1 : Math.min(1, (performance.now() - T0) / 1300), n = Math.round(w.p * (1 - (1 - f) ** 3)); P.textContent = n; G.przebieg(w.m, rekM, 1 - (1 - f) ** 3); if (n - op > w.p / 22) { op = n; D.raz('punkt', .25); } if (f < 1) requestAnimationFrame(lec); else if (nowy) D.raz('rekord', .8); }; lec();
}
// druga górka, jabłuszko i nartosanki: ten sam ekran, tylko bez rekordów
function pokazWynik2() {
  const w = g.wynik; $('#w-tyt').textContent = tl((DRUGA ? [[8500, 'Zjazd, o którym się opowiada'], [4500, 'Porządny zjazd'], [1800, 'Dobry początek'], [0, 'Zjazd na rozgrzewkę']] : OCENA.slice(1)).find((o) => w.p >= o[0])[1]); $('#w-pow').textContent = [w.z ? tl(POW[w.z] || '') : '', DRUGA ? '' : tl(JB.jest ? 'Zjazdy na jabłuszku nie liczą się do rekordów.' : 'Zjazdy na nartosankach nie liczą się do rekordów.')].filter(Boolean).join(' '); $('#w-m').textContent = lb(w.m) + ' m'; $('#w-k').textContent = Math.round(w.k) + ' km/h' + (w.s ? ' + ' + tl('{0} za styl', w.s) : ''); $('#w-styl').textContent = w.opis;
  zwolnij(); $('#wynik').showModal(); G.uloz($('#wynik')); const T0 = performance.now(), P = $('#w-pkt'); let op = -1; const lec = () => { const f = REDUCE || HEAD ? 1 : Math.min(1, (performance.now() - T0) / 1300), n = Math.round(w.p * (1 - (1 - f) ** 3)); P.textContent = n; G.przebieg(w.m, 0, 1 - (1 - f) ** 3); if (n - op > w.p / 22) { op = n; D.raz('punkt', .25); } if (f < 1) requestAnimationFrame(lec); }; lec();
}
const rekord = () => { if (DRUGA) return; g.rekM = zapis.rek[0]?.m || 0; el.rek.textContent = zapis.rek[0] ? tl('Rekord {0} pkt', zapis.rek[0].p) : ''; };
// lekka bezwładność spojrzenia: ruch myszy trafia do zapasu (x, y), a głowa dogania go tłumioną sprężyną bez przeskoku (suma ruchu się zgadza, wynik nie zależy od fps)
const BEZ = 21, bez = { x: 0, y: 0, vx: 0, vy: 0 }, bezStop = () => { bez.x = bez.y = bez.vx = bez.vy = 0; };
function spojrz(dt) {
  const e = Math.exp(-BEZ * dt), os = (o, v) => { const c = BEZ * bez[o] - bez[v], z = (bez[o] + c * dt) * e, d = bez[o] - z; bez[v] = (bez[v] + BEZ * c * dt) * e; bez[o] = z; return d; }, dx = os('x', 'vx'), dy = os('y', 'vy');
  if (GP.stan) { GP.lx = lim(GP.lx + dx, -.10, .10); GP.ly = lim(GP.ly + dy, -.06, .08); return; }
  if (g.orz) { const o = g.orz; o.lx = lim(o.lx + dx, -.75, .75); o.ly = lim(o.ly + dy, 0, .75); return; }
  if (g.stan === 'zjazd' || g.stan === 'koniec') { const n = g.odk + dx, bm = g.brz && !g.up ? .60 : BOK_MAX; g.odk = lim(n, -bm, bm); if (n !== g.odk) bez.x = bez.vx = 0; } else g.kurs = kat(g.kurs + dx); const p = g.pit + dy; g.pit = lim(p, Math.max(-1.25, Math.min(g.pitMin ?? -1.25, .2)), g.brz && g.siad > .5 && !g.up ? .42 : 1.1); if (p !== g.pit) bez.y = bez.vy = 0;
}
// wybór: 0 sanki, 1 jabłuszko, 2 nartosanki. W trakcie zjazdu zmienia się dopiero przy następnym wejściu na górkę
const naZiemi = () => teren3(ciag.x, ciag.z, ciag.k, A.sanie.quaternion, A.sanie.position), slizg = () => { const j = zapis.jab; if (j === (JB.jest ? 1 : NB.jest ? 2 : 0)) return; JA.ustaw(j === 1); NA.ustaw(j === 2); S.jab = j === 1 ? 1 : 0; S.nar = j === 2 ? 1 : 0; g.linaReset = true; kam.pl = null; };
function wybierzSlizg(j) { zapis.jab = [0, 1, 2].includes(j) ? j : 0; zapisz(); for (const b of document.querySelectorAll('.slizg button')) b.setAttribute('aria-pressed', String(+b.dataset.jab === zapis.jab)); if (g.stan === 'menu' || g.stan === 'idzie' && !g.siad && !GP.stan && SN.t < 0) { slizg(); nogiNaSanki(); if (g.stan === 'menu') naZiemi(); } }
function stan0(m) { GS.zeruj(); GE.kol = null; slizg(); JB.w = 1; posl.r = 0; bezStop(); DU.zgas(); GL.przerwij(); g.brz = S.brz = 0; nogiNaSanki(); g.orz = null; if (TUL) TUL.visible = false; zwykle(true); g.niz = 0; g.stan = 'idzie'; g.t = 0; g.x = m.x; g.z = m.z; g.kurs = m.kurs; g.pit = -.06; g.vx = g.vz = g.v = 0; g.siad = g.upad = g.bieg = 0; g.kond = 1; g.y = wys(m.x, m.z); S.vx = S.vz = 0; S.skret = S.hamulec = 0; g.zderz = null; g.linaReset = true; kam.pp = kam.pl = null; const s = Math.sin(m.kurs), c = Math.cos(m.kurs); ciag.k = m.kurs + .35; ciag.x = m.x + .85 * c - .75 * s; ciag.z = m.z - .85 * s - .75 * c; teren3(ciag.x, ciag.z, ciag.k, A.sanie.quaternion, A.sanie.position); kamera(0); O.ostr = 6; g.jasno = 0; czyste(); }
function wstan() { const u = g.up; GS.zeruj(); if (u) GS.zamow('otrzepuje', {}, .55, 6); g.stan = 'idzie'; g.t = 0; g.kurs = u ? g.ry : S.kurs + (g.odk || 0); ciag.x = S.x; ciag.z = S.z; ciag.k = S.kurs; g.x = u ? u.p.x : S.x + Math.cos(S.kurs) * .7; g.z = u ? u.p.z : S.z - Math.sin(S.kurs) * .7; slizg(); JB.w = u && Math.hypot(S.x - g.x, S.z - g.z) > 1.8 ? 1 : 0; if (u) { g.siad = 0; g.niz = OCZY - (u.p.y - wys(g.x, g.z)); g.pit = kam.rp ?? g.pit; } nogiNaSanki(); g.y = wys(g.x, g.z); g.vx = g.vz = 0; S.vx = S.vz = 0; S.skret = S.hamulec = 0; g.upad = 0; g.zderz = null; g.linaReset = true; }
// druga górka to osobny plik obok (na_sanki2.html), ale adres w przeglądarce się nie zmienia: poprawia go skrypt z pakuj.mjs, a wybór pamięta karta
const zmienGorke = () => { if (!/^http/.test(location.protocol)) { location.href = DRUGA ? 'na_sanki.html' : 'na_sanki2.html'; return; } try { DRUGA ? sessionStorage.removeItem('sanki90-gorka') : sessionStorage.setItem('sanki90-gorka', '2'); } catch { /* bez pamięci karty odświeżenie wraca na pierwszą górkę */ } DRUGA ? location.reload() : location.replace('na_sanki2.html' + location.search); };
const zlap = () => { if (HEAD || DT.DOTYK || ZN.oglada()) return; try { const r = canvas.requestPointerLock?.({ unadjustedMovement: true }); r?.catch?.(() => { canvas.requestPointerLock?.()?.catch?.(() => { clearTimeout(zlap.t); zlap.t = setTimeout(() => { if (!g.pauza && g.stan !== 'menu' && !document.querySelector('dialog[open]') && !document.pointerLockElement) canvas.requestPointerLock?.()?.catch?.(() => {}); }, 1400); }); }); } catch { /* zostaje przeciąganie */ } }, zwolnij = () => { g.sam = true; document.exitPointerLock?.(); };
function pauza(v) { if (v === g.pauza || (v && !['idzie', 'wskok', 'zjazd', 'orzel', 'poslizg'].includes(g.stan))) return; g.pauza = v; bezStop(); kl.clear(); DT.pusc(); D.cisza(v); if (v) { zwolnij(); $('#pauza').showModal(); G.uloz($('#pauza')); } else { $('#pauza').close(); zlap(); } }
function sterowanie() {
  const graj = (m) => { DT.poziom(); D.start(); D.glosno(zapis.glos); if (!m) return; document.body.classList.add('gra'); G.schowajMenu(); stan0(m); zlap(); canvas.focus(); }; $('#graj').onclick = () => graj(START); if (DT.DOTYK) $('#menu').addEventListener('click', (e) => { if (g.stan === 'menu' && $('#menu').dataset.faza === 'gotowe' && !e.target.closest('.wybor, .jezyk, dialog')) graj(START); });
  $('#b-gorka').onclick = zmienGorke; for (const b of document.querySelectorAll('.slizg button')) b.onclick = () => wybierzSlizg(+b.dataset.jab); wybierzSlizg(zapis.jab);
  DU.przygotuj(A.sanie, zapis, zapisz); RK.przygotuj(zapis, zapisz); przyZmianie(() => { rekord(); if ($('#pauza').open) G.uloz($('#pauza')); });
  const W = $('#wynik'); W.addEventListener('close', () => { const r = W.returnValue; W.returnValue = ''; if (r === 'szczyt' || r === '') stan0(SZCZYT); else wstan(); zlap(); canvas.focus(); });
  ZN.poOgladaniu(() => { { const k = ((DRUGA ? zapis.g2 : zapis).kieszen || []).length; if (k > (g.kiesz ?? k)) GS.zamow('kciuk', {}, .3, 3); g.kiesz = k; } if (g.pauza) { if (!DT.DOTYK) $('#b-kieszen').focus(); } else { zlap(); canvas.focus(); } }); $('#b-kieszen').addEventListener('click', () => ZN.otworzKieszen());
  const P = $('#pauza'); P.addEventListener('close', () => { const r = P.returnValue; P.returnValue = ''; if (!g.pauza) return; g.pauza = false; D.cisza(false); if (r === 'szczyt') stan0(SZCZYT); if (r === 'dol') { odNowa(); stan0(START); } zlap(); canvas.focus(); });
  for (const [id, k, f] of [['glos', 'glos', D.glosno], ['czul', 'mysz', (v) => { mysz = v; }], ['ruch', 'ruch', () => {}]]) { const i = document.getElementById(id); i.value = zapis[k]; G.suwak(i); f(zapis[k]); i.addEventListener('input', () => { zapis[k] = +i.value; f(zapis[k]); zapisz(); }); }
  let ciagnie = null; const obroc = (dx, dy) => { const k = .0021 * mysz; bez.x -= dx * k; bez.y -= dy * k * (zapis.odwroc ? -1 : 1); };   // odwrócona mysz: tylko góra–dół, jak w ustawieniach innych gier
  { const L = [...document.querySelectorAll('#dzwieki [data-dz]')]; zapis.cisza = L.map((i) => i.dataset.dz).filter((k) => zapis.cisza?.includes?.(k)); D.wycisz(zapis.cisza); $('#b-grafika').onclick = () => { zapis.grafika = ((zapis.grafika || 0) + 3) % 4; zapisz(); grafika(true); grafikaOpis(); }; grafikaOpis(); przyZmianie(grafikaOpis); $('#b-dzwieki').onclick = () => { $('#dzwieki').showModal(); G.uloz($('#dzwieki')); };
    for (const i of L) { i.checked = !zapis.cisza.includes(i.dataset.dz); i.addEventListener('change', () => { zapis.cisza = L.filter((q) => !q.checked).map((q) => q.dataset.dz); D.wycisz(zapis.cisza); zapisz(); }); } }
  { const o = document.getElementById('odwroc'); o.checked = !!zapis.odwroc; o.addEventListener('change', () => { zapis.odwroc = o.checked; zapisz(); }); }
  document.addEventListener('mousemove', (e) => { if (g.stan === 'menu' || g.pauza) return; if (document.pointerLockElement === canvas) { if (Math.abs(e.movementX) < 400) obroc(e.movementX, e.movementY); } else if (ciagnie) obroc(e.movementX * 1.6, e.movementY * 1.6); }); canvas.addEventListener('pointerdown', (e) => { if (g.stan === 'menu' || DT.DOTYK && e.pointerType !== 'mouse') return; if (document.pointerLockElement === canvas) { if (e.button === 0) sniezka(); return; } ciagnie = 1; zlap(); }); addEventListener('pointerup', () => { ciagnie = null; if (!kl.has('KeyF')) SK.pusc(); });
  document.addEventListener('pointerlockchange', () => { if (document.pointerLockElement === canvas) g.sam = false; else if (!g.sam) pauza(true); });
  addEventListener('keydown', (e) => { if (e.ctrlKey || e.metaKey || e.altKey || g.stan === 'menu' || document.querySelector('dialog[open]')) return; if (['Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.code)) e.preventDefault(); if (e.code === 'Escape' || e.code === 'KeyP') { if (!e.repeat) { e.preventDefault(); pauza(true); } return; } if (!e.repeat && e.code === 'Space') wskocz(); if (!e.repeat && (e.code === 'KeyE' || e.code === 'KeyB')) wskocz(1); if (!e.repeat && (e.code === 'KeyQ' || e.code === 'KeyO')) orzelek(); if (!e.repeat && e.code === 'KeyF') sniezka(); if (!e.repeat && e.code === 'KeyG') glaszcz(); if (!e.repeat && e.code === 'KeyK') { kieszen(); return; } kl.add(e.code); }); addEventListener('keyup', (e) => { kl.delete(e.code); if (e.code === 'KeyF') SK.pusc(); }); addEventListener('blur', () => { kl.clear(); SK.pusc(); }); addEventListener('resize', () => rozmiar());
  DT.sterujDotykiem({ canvas, patrz: obroc, skok: () => wskocz(), brzuch: () => wskocz(1), orzel: orzelek, kula: sniezka, pies: glaszcz, rzut: SK.pusc, pauza: () => pauza(true), gra: () => g.stan !== 'menu' && !g.pauza && !document.querySelector('dialog[open]') });
}
// ---------------------------------------------------------------- pętla
let M0 = null, last = 0, akum = 0, klat = 0, okres = 0, dobre = 0, sufit = 1;
function menuKamera(dt) { const k = DRUGA ? M2.MENU : M0.kamery[0], t = g.czas, a = REDUCE ? 0 : 1; cam.position.set(k.p[0] + a * Math.sin(t * .05) * 1.4, k.p[1] + .1 * a * Math.sin(t * .11), k.p[2]); eu.set(Math.asin(k.f[1] / Math.hypot(...k.f)) + .0012 * Math.sin(t * .8), Math.atan2(-k.f[0], -k.f[2]) + .02 * a * Math.sin(t * .05) + lim(cam.aspect - 1.2, 0, .5) * .44, 0); cam.quaternion.setFromEuler(eu); ST.mm = 27; ST.f = .4; ST.eksp = DRUGA ? .35 : 0; ST.smuga = 0; cam.fov = Math.max(34, 2 * Math.atan(18 / 27 / cam.aspect) * 180 / Math.PI); O.ostr = O.cel = 27; U.uBlisko.value = 1; cam.updateProjectionMatrix(); cam.updateMatrixWorld(true); kam.p.copy(cam.position); ruchKamery(dt); }
import { ekipa } from './dzieci.js';
let dzieci;
function klatka(dt) {
  if (!g.pauza) {
    g.czas += dt; U.uTime.value = g.czas; const mn = g.stan === 'menu'; for (const r of RE) r.g.visible = !mn && !g.orz?.sameNogi; A.LINA.o.visible = !mn && !JB.jest; A.sanie.visible = !mn || true;
    if (mn) { menuKamera(dt); g.kond = 1; } else { spojrz(dt);
      const n = Math.max(1, Math.ceil(dt / .034)); for (let i = 0; i < n; i++) { const h = dt / n; if (g.stan === 'idzie') { if (g.siad > 0) { g.siad = Math.max(0, g.siad - h * 2.6); if (!g.siad) g.brz = S.brz = 0; } glaskanie(h); idz(h); if (g.stan === 'idzie') sankiZa(h); } else if (DRUGA && g.stan === 'poslizg') lezyNaLodzie(h); else if (g.stan === 'wskok') wskok(h); else if (g.stan === 'zjazd') zjazd(h); else if (g.stan === 'orzel') orzel(h); else if (g.stan === 'koniec') pokoniec(h); }
      kamera(dt); ostrosc(dt); hud(); }
    J.krok(dt, !mn, A.sanie.position); piesKrok(dt); PN.krok(dt, { x: mn ? 99 : cam.position.x, z: mn ? 99 : cam.position.z, oczy: cam.position.y, gra: !mn }, A.sanie.position, swiatloW); balwanKrok(dt); SK.krok(dt, g.stan === 'idzie' && g.siad < .05 && !GP.stan); if (HEAD && window.T?.kamA) { const q = window.T.kamA, M = J.macierz(); cam.position.set(q[0], q[1], q[2]).applyMatrix4(M); cam.lookAt(tv.set(q[3], q[4], q[5]).applyMatrix4(M)); cam.fov = q[6] || 45; cam.updateProjectionMatrix(); cam.updateMatrixWorld(true); } znajdz(dt); FA.krok(dt, !mn); DU.krok(dt, g.stan);
    if (!DRUGA && !qs.has('bezDzieci')) {
      dzieci ??= ekipa(scene, wys);
      dzieci(dt,!mn);
    }
    wieczorKrok(dt, !mn, REDUCE); otoczenie(dt); { const v = g.siad * (g.v || 0); sniegNaSzkle(dt, mn ? 8 : 7 + (1 - g.siad) * (g.v || 0) * 1.2 + v * 2.6, v); } A.czastkiKrok(dt); A.sladyRysuj();
  }
  g.jasno = Math.min(1, (g.jasno ?? 0) + dt * 1.6); ZN.widok(dt); const cel = ZN.oglada() ? 1 : document.querySelector('dialog[open]') ? .40 : g.stan === 'menu' ? .60 : 1; g.przyc = wyg(g.przyc ?? cel, cel, 5, dt); fade((REDUCE || HEAD ? 1 : gl3(g.jasno)) * g.przyc); rysuj(g.pauza ? 0 : dt);
}
// grafika: 0 = automatyczna (pomiar przy starcie), 1..3 = wybrana w pauzie
const DOTYK = DT.DOTYK, NAZWY = ['automatyczna', 'niska', 'średnia', 'wysoka'], grafikaOpis = () => { $('#b-grafika').textContent = tl('Grafika: {0}', tl(NAZWY[zapis.grafika || 0])); };
function zmierz(ile = 3) {
  const c = gl.getContext(), px = new Uint8Array(4), kon = () => { gl.setRenderTarget(null); c.readPixels(0, 0, 1, 1, c.RGBA, c.UNSIGNED_BYTE, px); }; let naj = 1e9;   /* najlepsza z kilku serii: w pierwszych karta dopiero się rozpędza i dogrywa tekstury */
  for (let k = 0; k < 6; k++) { kon(); const t = performance.now(); for (let i = 0; i < ile; i++) klatka(.016); kon(); const ms = (performance.now() - t) / ile; if (k) naj = Math.min(naj, ms); if (k > 2 && ms > 40) break; } return naj;
}
function grafika(mierz) {
  sufit = 1; okres = dobre = 0; akum = klat = 0; JAK.sk = DOTYK ? .6 : 1; if (zapis.grafika) poziom(zapis.grafika); else if (DOTYK) poziom(2); else { poziom(3); rozmiar(true); if (mierz) zapis.grafikaAuto = zMiary(zmierz()); poziom(zapis.grafikaAuto || 3); zapisz(); } rozmiar(true);
}
function petla(now) {
  if (document.hidden) { last = 0; return; } requestAnimationFrame(petla); const dt = last ? Math.min(.1, (now - last) / 1000) : .016; last = now; klatka(dt); akum += dt; klat++;
  if (akum > 1.6) { const ms = akum / klat * 1000; akum = klat = 0; if (GP.stan && ms < 36) return; if (++okres < 3) return; if (ms > 21) { dobre = 0;
      // najpierw trochę mniejsza rozdzielczość, potem niższy poziom, a na końcu rozdzielczość do oporu
      if (JAK.sk > JAK.min) { sufit = JAK.sk * .97; JAK.sk = Math.max(JAK.min, JAK.sk * (ms > 34 ? .75 : .87)); } else if (!zapis.grafika && JAK.p > 1) { poziom(JAK.p - 1); zapis.grafikaAuto = JAK.p; zapisz(); sufit = 1; JAK.sk = DOTYK ? .6 : .85; } else return; rozmiar(true);
    } else if (ms < 17.3 && ++dobre > 5 && JAK.sk * 1.12 < sufit) { JAK.sk *= 1.12; dobre = 0; rozmiar(true); } }
}
(async () => {
  M0 = await buduj(); await krok(.9, 'Szykuję sanki'); await Promise.all([A.wczytaj(), D.przygotuj()]); await JA.przygotuj(); await NA.przygotuj(); ubijTor(H, A.NAW.u); await PS.wczytaj(); await J.przygotuj(); await PN.przygotuj(); SK.przygotuj(swiatloW); await BA.przygotuj(swiatloW); await ZN.przygotuj(swiatloW, DRUGA ? (zapis.g2 ||= {}) : zapis, zapisz); FA.przygotuj(); rozmiar(true); sterowanie(); rekord(); await krok(.96, 'Kompiluję shadery');
  stan0(START); g.stan = 'idzie'; for (const r of RE) r.g.visible = true; A.nogi.visible = true; await rozgrzej(); if (HEAD && !qs.has('pomiar')) await dograj(); klatka(.016); if (!HEAD || qs.has('pomiar')) grafika(true); klatka(.016); dograj(); if (JB.jest) naZiemi(); g.stan = 'menu'; g.podp = ''; klatka(.016); g.jasno = 0; await krok(1, ''); G.pokazMenu(); if (!HEAD) $('#graj').focus({ focusVisible: false });
  document.addEventListener('visibilitychange', () => { if (document.hidden) { pauza(true); D.cisza(true); } else { if (!g.pauza) D.cisza(false); last = 0; requestAnimationFrame(petla); } });
  if (HEAD) window.T = { JB, NB, NA, od, wybierzSlizg, FA, ZN, BA, DU, GL, GP, glaszcz, scena: scene, PN, SK, SN, GS, GE, platek, zas: zasypane, ST_, sniezka, nos, J, PS, pies: PS.pies, g, S, A, D, U, ST, O, kl, stan0, START, SZCZYT, wskocz, orzelek, cam, kam, wys, krok: (n = 1, dt = 1 / 60) => { for (let i = 0; i < n; i++) klatka(dt); }, wymiary, gl, JAK, poziom, rozmiar, zmierz, grafika, bez, obroc: (x, y) => { bez.x -= x; bez.y -= y; } }; if (!HEAD || new URLSearchParams(location.search).has('petla')) requestAnimationFrame(petla); window.gotowe = true;
})().catch((e) => { console.error(e.stack || e); stan('Nie udało się uruchomić gry: {0}', e.message); });
