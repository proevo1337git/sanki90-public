// Znajdźki: kapsle i resorak leżące w śniegu. Błyska je lampa; kto na nie wejdzie, ogląda je z bliska, obraca i chowa do kieszeni albo wyrzuca. Wyrzucone leżą tam, gdzie spadły.
import * as THREE from 'three';
import { scene, mat, raw, maPlik, fx, inst, wys, cam, $, ST, O, REDUCE } from './scena.js';
import * as S from '../../Osiedle/src/shadery.js';
import * as SG from './shadery_gry.js';
import { statyczny } from './glb.js';
import { kolizja, SWIAT } from './fizyka.js';
import { slad, czastka } from './aktorzy.js';
import { lok, DOTYK } from './dotyk.js';
import { tl, przyZmianie } from './jezyk.js';
import * as D from './dzwiek.js';
import { M2 } from './mapa2.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), gl3 = (t) => { t = lim(t); return t * t * (3 - 2 * t); }, rr = (a, b) => a + Math.random() * (b - a), Q = () => new THREE.Quaternion();
// co, gdzie leży (x, z) i jak się nazywa; n: węzeł w pliku z modelem; poza: pochylenie i obrót przy oglądaniu
const LISTA = [
  { n: 'kapsel_1', x: 25.6, z: 25.4, t: 'Oranżada Fikuśna', o: 'Kapsel od oranżady. Jeszcze trochę pachnie latem.' },
  { n: 'kapsel_2', x: 24.4, z: 13.2, t: 'Wierchlanka', o: 'Srebrny kapsel od wody mineralnej, z górami na wierzchu.' },
  { n: 'kapsel_3', x: 32.9, z: 20.8, t: 'Kometa Cola', o: 'Kometa Cola, rarytas. Za taki dają dwa zwykłe.' },
  { n: 'kapsel_4', x: 26.6, z: 6.2, t: 'Piwo Basztnik', o: 'Złoty kapsel z basztą, znaleziony pod ławką.' },
  { n: 'kapsel_5', x: 45.4, z: 21.5, t: 'Kwas chlebowy Żytko', o: 'Przejechany przez auto. Płaski, za to najlepiej się ślizga.' },
  { n: 'kapsel_6', x: -8.0, z: 13.9, t: 'Pędzik, Polska', o: 'Zawodnik z numerem 7. Biało-czerwony, wygrał niejeden wyścig.' },
  { n: 'kapsel_7', x: 5.3, z: 26.9, t: 'Honzik, Czechosłowacja', o: 'Numer 12, flaga flamastrami. Zawsze wypadał na zakręcie.' },
  { n: 'kapsel_8', x: 23.6, z: 57.4, t: 'Trójka, Włochy', o: 'Dociążony plasteliną, żeby nie wylatywał z trasy. Widać odciski palców.' },
  { n: 'resorak_1', x: 36.7, z: 14.6, t: 'Czerwony maluch', o: 'Mały, ale własny. Lakier obity, a kółka dalej się kręcą.', duze: 1.25, poza: [.36, 2.45] }];
if (DRUGA) LISTA.forEach((d, i) => { [d.x, d.z] = M2.ZNAJ[i]; });
const ZASIEG = .55, WIDAC = 8, ODL = .30, DUZE = 1.5;   // WIDAC: z ilu metrów widać błysk; DUZE: w śniegu leżą trochę większe niż naprawdę, żeby dało się je wypatrzyć
let Z = [], zapis = null, zapisz = () => {}, blysk = null, B = null, SW = () => 1, czas = 0; const okno = $('#znajdka'), E3 = [0, 0, 0], t1 = V(), t2 = V(), t3 = V(), q1 = Q(), q2 = Q(), eu = new THREE.Euler(), uPraw = { value: V(1) }, uGora = { value: V(0, 1) };
// w: co oglądamy, a: 0 leży, 1 w ręku; tryb 'nowa' albo 'kieszen'
const W = { z: null, a: 0, od: V(), oq: Q(), q: Q(), vx: 0, vy: 0, sam: true, tryb: '', koniec: 0, bylo: null };
export const oglada = () => okno.open;
/** Podpowiedź przy pierwszej znajdźce w pobliżu; potem gracz już wie. */
export const kusi = (x, z) => !kieszen().length && Z.some((q) => q.stan === 'lezy' && !q.cicho && Math.hypot(q.x - x, q.z - z) < 7);
 const kieszen = () => Z.filter((z) => z.stan === 'kieszen');
export async function przygotuj(swiatlo, z, f) {
  SW = swiatlo; zapis = z; zapisz = f; for (const id of ['z-glb', 'r-glb']) { if (!maPlik(id)) continue; const M = await statyczny(id); for (const d of LISTA) { const c = M.czesci[d.n]; if (!c) continue; const u = { uCien: { value: 1 }, uGrunt: { value: V(.2, .14, .09) }, uReka: { value: 0 }, uMoc: { value: 1 }, uPraw, uGora, ...M.u }, g = new THREE.Group(), m = mat(SG.ZNAJ_V, SG.ZNAJ_F, u), siatka = (h) => { const o = new THREE.Mesh(h, m); o.frustumCulled = false; g.add(o); return o; }; let r = 0; const bb = new THREE.Box3(), kola = []; for (const h of c.g) { h.computeBoundingBox(); bb.union(h.boundingBox); siatka(h); } for (const n of c.dz) for (const h of M.czesci[n].g) { const o = siatka(h); o.position.fromArray(M.czesci[n].p); bb.expandByObject(o); kola.push(o); } if (kola.length) { bb.getCenter(t1); for (const o of g.children) o.position.sub(t1); } r = bb.getSize(t1).length() / 2; g.visible = false; scene.add(g); Z.push({ duze: DUZE, poza: [1.12, 0], ...d, g, u, r, kola, vk: 0, wy: bb.max.y - bb.min.y, stan: 'lezy', cicho: false, v: V(), fi: rr(0, 9) }); } }
  const k = new Set(Array.isArray(zapis.kieszen) ? zapis.kieszen : []), rz = zapis.rzucone || {}; for (const q of Z) { if (Array.isArray(rz[q.n]) && rz[q.n].every(Number.isFinite)) [q.x, q.z] = rz[q.n]; if (k.has(q.n)) q.stan = 'kieszen'; else poloz(q); }
  B = { L: new Float32Array(Z.length * 3).fill(-99), K: new Float32Array(Z.length * 4) }; blysk = inst(Z.length, [['aL', B.L, 3], ['aK', B.K, 4]], raw(S.PUNKT_V.replace(S.DEPTH, SG.DEPTH), S.PUNKT_F), fx); sterowanie(); przyZmianie(opisz); opisz();
}
const pamietaj = () => { zapis.kieszen = kieszen().map((z) => z.n); zapisz(); opisz(); };
function poloz(z) { const h = .06, nx = (wys(z.x - h, z.z) - wys(z.x + h, z.z)) / (2 * h), nz = (wys(z.x, z.z - h) - wys(z.x, z.z + h)) / (2 * h); z.stan = 'lezy'; z.g.visible = true; z.g.scale.setScalar(z.duze); t1.set(nx * .7 + .10 * Math.sin(z.fi * 7), 1, nz * .7 + .16 * Math.cos(z.fi * 5)).normalize(); z.g.quaternion.setFromUnitVectors(t2.set(0, 1, 0), t1).multiply(q1.setFromAxisAngle(t2, z.fi)); z.g.position.set(z.x, wys(z.x, z.z) + z.wy * .5, z.z); swiatlo(z); slad(z.x, z.z, Math.sin(z.fi), Math.cos(z.fi), z.r * 3, z.r * 2.8, .55, 2); }
const swiatlo = (z) => { z.u.uCien.value = lim(SW(z.g.position.x, z.g.position.z, E3), .35, 1.1); z.u.uGrunt.value.fromArray(E3); };

// ---------------------------------------------------------------- leżą w śniegu, lecą po wyrzuceniu, błyskają
/** p: { x, z } chłopiec albo null, gdy nie chodzi. Zwraca true, gdy właśnie na coś wszedł. */
export function krok(dt, p) {
  czas += dt; let traf = null; for (let i = 0; i < Z.length; i++) {
    const z = Z[i], P = z.g.position; if (z.stan === 'leci') { z.t += dt; z.v.y -= 9.81 * dt; P.addScaledVector(z.v, dt); const k = kolizja(P.x, P.z, .05); if (k) { P.x += k.nx * k.g; P.z += k.nz * k.g; const w = z.v.x * k.nx + z.v.z * k.nz; if (w < 0) { z.v.x -= 1.4 * w * k.nx; z.v.z -= 1.4 * w * k.nz; } } z.g.quaternion.premultiply(q1.setFromAxisAngle(z.os, dt * 13)); if (P.y <= wys(P.x, P.z) + .01) { z.x = lim(P.x, SWIAT.x0 + 1, SWIAT.x2 - 1); z.z = lim(P.z, SWIAT.z0 + 1, SWIAT.z1 - 1); D.wMiejscu('sniezka_snieg', P.x, P.y, P.z, .35, 1.5); for (let j = 0; j < 9; j++) czastka(t1.copy(P), t2.set(rr(-.5, .5), rr(.3, 1), rr(-.5, .5)), .002 + Math.random() * .003, 0, .7, .5, 0, 6); poloz(z); (zapis.rzucone ||= {})[z.n] = [+z.x.toFixed(2), +z.z.toFixed(2)]; pamietaj(); } }
    let k = 0, pr = .0065; if (z.stan === 'lezy') { if (p) { const d = Math.hypot(p.x - z.x, p.z - z.z); if (z.cicho) z.cicho = d < 1.1; else if (d < ZASIEG) traf = z; } const d = Math.hypot(cam.position.x - z.x, cam.position.z - z.z); pr = .0085 * lim(d / 2.8, 1, 1.7); if (d < WIDAC) { const f = (czas * .42 + z.fi) % 1; k = (.10 + Math.exp(-(((f - .5) / .045) ** 2)) + .45 * Math.exp(-(((f - .66) / .03) ** 2))) * gl3((WIDAC - d) / 5) * lim(d / 2.5, .10, 1) * 15; } if (Math.random() < dt * .7) swiatlo(z); }
    B.L.set([P.x, P.y + z.wy * .5 + .012, P.z], i * 3); B.K.set([k, k * .74, k * .40, pr], i * 4);
  } blysk.geometry.attributes.aL.needsUpdate = blysk.geometry.attributes.aK.needsUpdate = true; if (traf) otworz(traf, 'nowa'); return !!traf;
}

// ---------------------------------------------------------------- oglądanie
function wez(z) { W.z = z; W.a = 0; W.koniec = 0; W.t = 0; W.sam = true; W.vx = W.vy = 0; z.g.visible = true; W.od.copy(z.g.position); W.oq.copy(z.g.quaternion); W.q.setFromEuler(eu.set(z.poza[0], z.poza[1], 0, 'XYZ')); z.vk = 16; }
export function otworz(z, tryb) { W.bylo = { ostr: O.ostr, f: ST.f, eksp: ST.eksp, smuga: ST.smuga }; W.tryb = tryb; z.stan = 'reka'; wez(z); if (tryb === 'kieszen') zKieszeni(z); opisz(); okno.showModal(); okno.querySelector('.wybor button:not([hidden])').focus(); D.raz('punkt', .5); }
const zKieszeni = (z) => { W.od.set(.16, -.26, -.24).applyQuaternion(cam.quaternion).add(cam.position); z.g.position.copy(W.od); };
/** Kieszeń z pauzy albo spod K. */
export function otworzKieszen() { const k = kieszen(); if (!k.length || okno.open) return false; otworz(k[k.length - 1], 'kieszen'); return true; }
function opisz() {
  const k = kieszen().length, b = $('#b-kieszen'); b.textContent = tl('Kieszeń ({0})', k); b.hidden = !k; const z = W.z; if (!z) return; $('#z-tyt').textContent = tl(z.t); $('#z-opis').textContent = tl(z.o); const nowa = W.tryb === 'nowa', ma = k + (nowa ? 0 : z.stan === 'reka' ? 1 : 0);
  $('#z-ile').textContent = nowa ? tl('W kieszeni {0} z {1}', ma, Z.length) : ma === Z.length ? tl('Cała kolekcja: {0} z {1}', ma, Z.length) : tl('W kieszeni {0} z {1}', ma, Z.length); $('#z-schowaj').textContent = tl(nowa ? 'Do kieszeni' : 'Schowaj'); $('#z-nast').hidden = nowa || k < 1;
}
/** Koniec oglądania: 'kieszen' albo 'rzut'. */
function odloz(co) {
  const z = W.z; if (!z || W.koniec) return; if (co === 'rzut') { z.stan = 'leci'; z.t = 0; z.cicho = true; z.g.scale.setScalar(z.duze); z.u.uReka.value = 0; z.os = V(rr(-1, 1), rr(-.3, .3), rr(-1, 1)).normalize(); z.v.set(0, 0, -1).applyQuaternion(cam.quaternion); z.v.y = 0; z.v.normalize().multiplyScalar(rr(5.2, 6.4)); z.v.y = 2.3; D.raz('sniezka_rzut', .55); W.z = null; }
  else { z.stan = 'kieszen'; W.koniec = .001; D.raz('sznurek', .5); } pamietaj();
}
function sterowanie() {
  okno.addEventListener('close', () => { const r = okno.returnValue; okno.returnValue = ''; odloz(r === 'rzut' ? 'rzut' : 'kieszen'); if (W.bylo) { O.ostr = O.cel = W.bylo.ostr; ST.f = W.bylo.f; ST.eksp = W.bylo.eksp; ST.smuga = W.bylo.smuga; } poZamknieciu(); });
  $('#z-nast').addEventListener('click', () => { const k = kieszen(), z = W.z; if (!k.length) return; const i = Z.indexOf(z), n = k.find((q) => Z.indexOf(q) > i) || k[0]; z.stan = 'kieszen'; schowajModel(z); n.stan = 'reka'; wez(n); zKieszeni(n); W.a = .35; opisz(); D.raz('punkt', .35); });
  let pt = null; okno.addEventListener('pointerdown', (e) => { if (e.target.closest('button')) return; const [x, y] = lok(e); pt = { id: e.pointerId, x, y }; okno.setPointerCapture(e.pointerId); }); okno.addEventListener('pointermove', (e) => { if (pt?.id !== e.pointerId) return; const [x, y] = lok(e), k = DOTYK ? .011 : .009; obroc((x - pt.x) * k, (y - pt.y) * k); pt.x = x; pt.y = y; }); for (const n of ['pointerup', 'pointercancel']) okno.addEventListener(n, (e) => { if (pt?.id === e.pointerId) pt = null; });
  okno.addEventListener('wheel', (e) => obroc(e.deltaX * .002, e.deltaY * .002), { passive: true }); okno.addEventListener('keydown', (e) => { const k = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (k) { e.preventDefault(); obroc(k * .35, 0); } });
}
let poZamknieciu = () => {}; export const poOgladaniu = (f) => { poZamknieciu = f; };
const obrocQ = (x, y) => W.q.premultiply(q1.setFromAxisAngle(t1.set(0, 1, 0), x)).premultiply(q1.setFromAxisAngle(t1.set(1, 0, 0), y)); function obroc(x, y) { W.sam = false; obrocQ(x, y); W.vx = x * 26; W.vy = y * 26; }
const uz = (z) => { const v = z.u.uGrunt.value; return v.x * .5 + v.y * .4 + v.z * .1; };
const schowajModel = (z) => { z.g.visible = false; z.g.scale.setScalar(1); z.u.uReka.value = 0; };
/** Wołane w każdej klatce po ustawieniu kamery, także na pauzie: model wędruje przed oczy, obraca się i znika w kieszeni. */
export function widok(dt) {
  const z = W.z; if (!z) return; W.a = Math.min(1, W.a + dt / (REDUCE ? .01 : .5)); if (W.koniec) { W.koniec += dt / (REDUCE ? .01 : .32); if (W.koniec >= 1) { schowajModel(z); W.z = null; return; } }
  W.t += dt; if (W.sam && !REDUCE) W.q.setFromEuler(eu.set(z.poza[0] + .14 * Math.sin(W.t * .9), z.poza[1] + .62 * Math.sin(W.t * .75), 0, z.kola.length ? 'XYZ' : 'YXZ')); else if (!W.sam) { const e = Math.exp(-dt * 4.5); obrocQ(W.vx * dt * .5, W.vy * dt * .5); W.vx *= e; W.vy *= e; }
  if (z.kola.length) { if (!W.sam) z.vk = Math.max(z.vk, Math.min(22, Math.hypot(W.vx, W.vy) * 5)); z.vk *= Math.exp(-dt * .55); for (const o of z.kola) o.rotation.x -= z.vk * dt; }   // kółka: puszczone palcem, zwalniają powoli
  const a = gl3(W.a), k = gl3(W.koniec), ty = Math.tan(cam.fov * Math.PI / 360), waski = cam.aspect < 1.25, sk = ODL * ty * (waski ? .44 : .68) / Math.max(z.r, .001); t1.set(waski ? 0 : ODL * ty * cam.aspect * .22, ODL * ty * (waski ? .34 : .20), -ODL); if (k) t1.lerp(t2.set(.17, -.27, -.22), k); t1.applyQuaternion(cam.quaternion).add(cam.position); z.g.position.lerpVectors(W.od, t1, a); z.g.scale.setScalar((z.duze + (sk - z.duze) * a) * (1 - .75 * k)); z.g.quaternion.copy(W.oq).slerp(q2.copy(cam.quaternion).multiply(W.q), a); z.g.updateMatrixWorld(true); z.u.uReka.value = a;
  uPraw.value.set(1, 0, 0).applyQuaternion(cam.quaternion); uGora.value.set(0, 1, 0).applyQuaternion(cam.quaternion); if (okno.open) { O.ostr = O.cel = Math.exp(Math.log(W.bylo.ostr) + (Math.log(ODL) - Math.log(W.bylo.ostr)) * a); ST.f = 2.4; const sc = lim(uz(z) * 1.5), sp = .9 + 1.5 * sc; z.u.uMoc.value = 2 ** (sp - 1.25); ST.eksp = W.bylo.eksp - sp * a; ST.smuga = 0; }
}
export const T_ = { get Z() { return Z; }, get czas() { return czas; }, W, LISTA };
