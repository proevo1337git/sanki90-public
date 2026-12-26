// Dźwięk: nagrania z ElevenLabs (gra/dzwieki/*.mp3). Dopóki jakiegoś brakuje, gra używa zamiennika zbudowanego z tych, które są.
import { b64 } from './scena.js';
import { M2 } from './mapa2.js';
let ac = null, wy = null, szum = null, miks = null, hb = null, kon = null; const B = {}, PET = {}, OBW = {}; export const MA = new Set();
let glosnosc = .8;
// ustawienia „Dźwięki”: każda grupa ma własną szynę do każdego wyjścia (s: miks, e: echo podwórka, h: huk), więc wyciszenie działa od razu, także na to, co już gra
let CI = new Set(); const SZ = {}, CEL = { s: () => wy, e: () => pogl(), h: () => hb };
const GRUPY = [[/^(matka|sasiad|chlopiec|pan_|idzze|kaszel|dzieci|hurra|jek|smiech)/, 'rozmowy'], [/^raca/, 'fajerwerki'], [/^pies/, 'pies'], [/^(auto|maluch)/, 'auta'], [/^oddech/, 'oddech'], [/^lampa/, 'osiedle']], grupa = (n) => GRUPY.find((q) => q[0].test(n))?.[1];
const szyna = (k, c = 's') => { if (!k) return CEL[c](); if (!SZ[k + c]) { const g = SZ[k + c] = ac.createGain(); g.gain.value = CI.has(k) ? 0 : 1; g.connect(CEL[c]()); } return SZ[k + c]; };
/** Wycisza podane grupy: rozmowy, fajerwerki, pies, auta, osiedle, oddech. */
export const wycisz = (l) => { CI = new Set(l); for (const i in SZ) SZ[i].gain.value = CI.has(i.slice(0, -1)) ? 0 : 1; };
export function przygotuj() {                                     // dekodowanie nie wymaga jeszcze kliknięcia
  const e = [...document.querySelectorAll('script[id^="s-"]')].map((x) => x.id); const oc = new OfflineAudioContext(1, 1, 44100);
  return Promise.all(e.map(async (id) => { try { const b = await oc.decodeAudioData(b64(id).buffer); B[id.slice(2)] = wyrownaj(b, id.slice(2)); MA.add(id.slice(2)); } catch (x) { console.warn('dźwięk', id, x.message); } }));
}
const PETLE = new Set(['oddech_spokojny', 'oddech_zmeczony', 'noc', 'slizg_szybki', 'slizg_wolny', 'ciagniecie', 'ped', 'hamowanie', 'skret', 'lampa', 'glaskanie']);
function wyrownaj(b, n) {                                         // pętle do wspólnej głośności RMS, uderzenia do wspólnego szczytu
  let sz = 0, e = 0; const N = b.length; for (let c = 0; c < b.numberOfChannels; c++) { const d = b.getChannelData(c); for (let i = 0; i < N; i++) { const a = Math.abs(d[i]); if (a > sz) sz = a; e += a * a; } } const rms = Math.sqrt(e / N / b.numberOfChannels), k = PETLE.has(n) ? Math.min(.11 / (rms + 1e-5), .97 / (sz + 1e-5)) : .9 / (sz + 1e-5);
  for (let c = 0; c < b.numberOfChannels; c++) { const d = b.getChannelData(c); for (let i = 0; i < N; i++) d[i] *= k; } if (n.startsWith('oddech')) { const d = b.getChannelData(0), h = b.sampleRate / 25 | 0, o = new Float32Array(Math.ceil(N / h)); let m = 0; for (let i = 0; i < o.length; i++) { let s = 0; for (let j = i * h; j < Math.min(N, (i + 1) * h); j++) s += d[j] * d[j]; o[i] = Math.sqrt(s / h); m = Math.max(m, o[i]); } OBW[n] = o.map((v) => v / m); } return b;
}
// gra zaczęta padem: przeglądarka włącza dźwięk dopiero po kliknięciu albo klawiszu
for (const n of ['pointerdown', 'pointerup', 'keydown']) addEventListener(n, () => { if (ac?.state === 'suspended' && !cichy) ac.resume(); }, true);
export function start() {
  if (ac) { ac.resume(); return; } ac = new AudioContext({ latencyHint: 'interactive' }); wy = ac.createGain(); wy.gain.value = glosnosc; const k = ac.createDynamicsCompressor(); k.threshold.value = -14; k.ratio.value = 5; miks = ac.createGain(); kon = ac.createGain(); wy.connect(miks).connect(k).connect(kon).connect(ac.destination);
  hb = ac.createGain(); hb.gain.value = glosnosc * glosnosc * 1.25; const m = ac.createWaveShaper(); m.curve = Float32Array.from({ length: 4097 }, (_, i) => .93 * Math.tanh((i / 2048 - 1) * 6)); const w6 = ac.createGain(); w6.gain.value = 1 / 6; hb.connect(w6).connect(m).connect(kon);   // huk omija kompresor miksu: sam jest najgłośniejszy, a reszta na chwilę milknie
  szum = ac.createBuffer(1, ac.sampleRate * 4, ac.sampleRate); const d = szum.getChannelData(0); let a = 0; for (let i = 0; i < d.length; i++) { a = a * .985 + (Math.random() * 2 - 1) * .13; d[i] = a; }
  const p = (n, src, o = {}) => petla(n, src, o); p('noc', 'noc'); p('oddech_spokojny', 'oddech_spokojny'); p('oddech_zmeczony', 'oddech_zmeczony'); p('slizg_szybki', 'slizg_szybki'); p('slizg_wolny', 'slizg_wolny');
  MA.has('ciagniecie') ? p('ciagniecie', 'ciagniecie') : p('ciagniecie', 'slizg_wolny', { r: .82, typ: 'highpass', f: 500 }); MA.has('ped') ? p('ped', 'ped') : p('ped', null, { typ: 'bandpass', f: 520, q: .45, g: .62 });
  MA.has('hamowanie') ? p('hamowanie', 'hamowanie') : p('hamowanie', 'slizg_szybki', { r: .62, typ: 'lowpass', f: 2600, g: 1.4 }); MA.has('skret') ? p('skret', 'skret') : p('skret', 'slizg_szybki', { r: 1.45, typ: 'highpass', f: 1700 });
  if (MA.has('lampa')) p('lampa', 'lampa'); if (MA.has('glaskanie')) p('glaskanie', 'glaskanie');
}
function petla(n, src, o) { const b = src ? B[src] : szum; if (!b) return; const s = ac.createBufferSource(), g = ac.createGain(); s.buffer = b; s.loop = true; s.playbackRate.value = o.r || 1; let q = s; if (o.typ) { const f = ac.createBiquadFilter(); f.type = o.typ; f.frequency.value = o.f; f.Q.value = o.q ?? .7; q.connect(f); q = f; } g.gain.value = 0; q.connect(g).connect(szyna(grupa(n))); s.start(0, 0); PET[n] = { s, g, r: o.r || 1, k: o.g || 1, t0: ac.currentTime }; }
export const petlaUstaw = (n, g, r = 1) => { const p = PET[n]; if (!p) return; const t = ac.currentTime; if (t < GL.do && n.startsWith('oddech')) g = 0; p.g.gain.setTargetAtTime(g * p.k, t, .09); p.s.playbackRate.setTargetAtTime(p.r * r, t, .12); };
export const obwiednia = (n) => { const p = PET[n], o = OBW[n]; if (!p || !o) return -1; const L = B[n].duration, t = (ac.currentTime - p.t0) % L; return o[Math.min(o.length - 1, t * 25 | 0)]; };
function gra(b, g = 1, r = 1, pan = 0, dl = 0, op = 0, f = null) { if (!ac || !b) return; const s = ac.createBufferSource(), a = ac.createGain(), p = ac.createStereoPanner(), t = ac.currentTime + op; s.buffer = b; s.playbackRate.value = r; a.gain.setValueAtTime(g, t); if (dl) { a.gain.setValueAtTime(g, t + dl * .6); a.gain.exponentialRampToValueAtTime(.001, t + dl); } p.pan.value = pan; let q = s; if (f) { const h = ac.createBiquadFilter(); h.type = f[0]; h.frequency.value = f[1]; q.connect(h); q = h; } q.connect(a).connect(p).connect(wy); s.start(t); if (dl) s.stop(t + dl + .05); }
const ton = (f, g, dl, op = 0, typ = 'sine') => { const o = ac.createOscillator(), a = ac.createGain(), t = ac.currentTime + op; o.type = typ; o.frequency.value = f; a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(g, t + .004); a.gain.exponentialRampToValueAtTime(.0004, t + dl); o.connect(a).connect(wy); o.start(t); o.stop(t + dl + .05); };
const los = (...a) => a[Math.random() * a.length | 0], rr = (a, b) => a + Math.random() * (b - a);
const ZAST = {                                                    // zamienniki brakujących nagrań
  wskok: (g) => { gra(B.bieg2, g, .62, 0, .5); gra(B.krok3, g * .9, .8, 0, .5, .09); ton(92, g * .35, .16); ton(188, g * .12, .09, .01, 'triangle'); },
  ladowanie: (g) => { gra(B.bieg1, g, .7, 0, .4); ton(80, g * .4, .14); },
  zaspa: (g) => { gra(B.krok2, g, .42, 0, 1.3); gra(B.bieg2, g, .5, .2, 1, .05); gra(B.slizg_szybki, g * .5, .5, 0, 1.4, .05, ['lowpass', 1800]); ton(58, g * .5, .25); },
  slup: (g) => { for (const [f, a, d] of [[311, .20, 1.3], [517, .13, 1.0], [843, .10, .8], [1291, .06, .5], [2107, .03, .3]]) ton(f, g * a, d); gra(B.bieg1, g * .8, .8, 0, .4); ton(110, g * .4, .12, 0, 'triangle'); },
  obrot: (g) => gra(B.slizg_wolny, g * .8, 1.1, .3, .45), sznurek: (g) => gra(B.krok4, g * .18, 1.9, 0, .2, 0, ['bandpass', 1400]),
  rekord: (g) => [659, 784, 988, 1319].forEach((f, i) => { ton(f, g * .13, 1.1, i * .13); ton(f * 2.76, g * .02, .4, i * .13); }), punkt: (g) => ton(1250, g * .05, .05, 0, 'triangle'),
};
// głos chłopca: jedno gardło, więc okrzyki, oddech i odpowiedzi mamie nie nakładają się; do = koniec bieżącego dźwięku [s zegara audio]
const GL = { do: 0, od: 0, czeka: 0, wiek: 0, i: 0 };
export const mowi = () => { if (!ac) return 0; const t = ac.currentTime; return t > GL.od && t < GL.do - .25 ? 1 : 0; };
export function raz(n, g = 1, o = {}) { if (!ac || CI.has(grupa(n))) return; if (n === 'hurra') { if (mowi()) return; n = los('hurra1', 'hurra2'); } if (B[n] && /^(hurra|jek|smiech)/.test(n)) GL.do = Math.max(GL.do, ac.currentTime + (o.op || 0) + B[n].duration); if (B[n]) gra(B[n], g, o.r || rr(.96, 1.05), o.pan || 0, o.dl || 0, o.op || 0); else ZAST[n]?.(g); }
let ost = -1; export function krokDzw(bieg, str, g = 1) { const z = bieg ? ['bieg1', 'bieg2', 'bieg3'] : ['krok1', 'krok2', 'krok3', 'krok4']; let i; do i = Math.random() * z.length | 0; while (i === ost); ost = i; gra(B[z[i]], g * rr(.75, 1) * (bieg ? .85 : .55), rr(.93, 1.1), str * .16, bieg ? .42 : .55); }
// ---------------------------------------------------------------- odgłosy osiedla: źródła w przestrzeni, echo od bloków
export const probaHus = () => HUS.s && [HUS.t, HUS.s.g.gain.value, B.hustawka.duration, HUS.s.P.positionX.value];
let echo = null; const AUTO = { s: null }, AUTO_SZCZYT = 4.7, HUS = { s: null, t: 0 }, HUS_G = .7;
function sluch(x, y, z, kurs) {                                   // głowa chłopca
  const L = ac.listener, t = ac.currentTime, fx = -Math.sin(kurs), fz = -Math.cos(kurs); if (L.positionX) { L.positionX.setTargetAtTime(x, t, .03); L.positionY.setTargetAtTime(y, t, .03); L.positionZ.setTargetAtTime(z, t, .03); L.forwardX.setTargetAtTime(fx, t, .03); L.forwardZ.setTargetAtTime(fz, t, .03); L.forwardY.value = 0; L.upY.value = 1; } else { L.setPosition(x, y, z); L.setOrientation(fx, 0, fz, 0, 1, 0); }
}
function pogl() {                                                 // odpowiedź podwórka: kilka odbić od ścian i krótki ogon
  if (echo) return echo; const f = ac.sampleRate, b = ac.createBuffer(2, f * 2.2 | 0, f); for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); let l = 0; for (let i = 0; i < d.length; i++) { l = l * .72 + (Math.random() * 2 - 1) * .28; d[i] = l * .10 * Math.exp(-i / f * 3.2) * Math.min(1, i / f / .06); } for (const [t, a] of [[.11, .55], [.19, .40], [.31, .30], [.47, .19], [.66, .10]]) { const o = (t + c * .013) * f | 0; for (let i = 0; i < 260; i++) d[o + i] += a * (Math.random() * 2 - 1) * Math.exp(-i / 60); } } echo = ac.createConvolver(); echo.buffer = b; const g = ac.createGain(); g.gain.value = .9; echo.connect(g).connect(wy); return echo;
}
function zrodlo(b, p, o = {}) {                                   // f: filtr zasłonięcia (ściana, odległość), e: ile pogłosu, gr: grupa z ustawień dźwięku
  const gr = o.gr || 'osiedle';
  const s = ac.createBufferSource(), f = ac.createBiquadFilter(), g = ac.createGain(), P = ac.createPanner(), e = ac.createGain(); s.buffer = b; s.loop = !!o.petla; s.playbackRate.value = o.r || rr(.97, 1.04); f.type = 'lowpass'; f.frequency.value = o.f || 5000; g.gain.value = o.g ?? 1; e.gain.value = (o.e ?? .5) * (o.g ?? 1) * .5; P.panningModel = 'HRTF'; P.distanceModel = 'inverse'; P.refDistance = 14; P.rolloffFactor = .9; P.positionX.value = p[0]; P.positionY.value = p[1]; P.positionZ.value = p[2]; s.connect(f); let q = f; if (o.daleko) { const a = ac.createBiquadFilter(), b = ac.createBiquadFilter(); a.type = 'lowpass'; a.frequency.value = o.f; b.type = 'highpass'; b.frequency.value = 260; f.connect(a).connect(b); q = b; } q.connect(g).connect(P).connect(szyna(gr)); q.connect(e).connect(szyna(gr, 'e')); s.start(ac.currentTime + (o.za || 0)); return { s, P, g, e, f };
}
// [nagrania], miejsca [x, y, z], głośność, filtr [Hz], pogłos, waga losowania, 1 = mocno stłumione (zza szyby), 1 = tylko raz na grę
const ODGLOSY = [
  [['pies1', 'pies2', 'pies3', 'pies4'], [[62, 1, 66], [-14, 1, 34], [6, 9, 1], [92, 1, -26], [30, 1, 88]], 1.5, 4200, .45, 5], [['maluch'], [[48, .6, 11], [48, .6, 25]], 0.85, 3200, .5, 1.4], [['lopata'], [[56, .5, -5], [11.6, .5, 2], [-1, .5, 24]], 0.8, 4200, .6, 2], [['trzepak'], [[58, 1, 34], [-20, 1, 44]], 1, 1600, 1, 1.2],
  [['drzwi'], [[11.6, 1.5, 1], [29, 1.5, 1], [56, 1.5, 6.6], [56, 1.5, 19]], 0.8, 2400, .8, 2.4], [['okno'], [[20, 8, 1], [36, 11, 1], [56, 9, 12]], 0.5, 4000, .7, 1.6], [['telewizor'], [[24, 5, 1], [56, 5, 16]], .16, 700, .2, 1.2], [['pociag'], [[-160, 2, -120]], 1.5, 700, .5, 1.2], [['dzwon'], [[210, 24, 120]], 1.5, 1500, .7, .8], [['dzieci'], [[-30, 1, 70]], 1, 2200, .8, 1.6], [['wrony1', 'wrony2'], [[52.4, 13, -1.8], [-7, 9, 24], [4.3, 10, 25.8], [48, 15, -16]], .55, 4500, .7, 2.2], [['gwizd1'], [[-4, 1.5, 48], [60, 1.5, 52], [30, 1.5, 84]], .5, 4200, .9, 1.3], [['karetka'], [[-150, 3, -70], [170, 3, 60], [-60, 3, 170]], .7, 1300, .8, .7], [['kot'], [[4, .3, 3], [52, .3, 30]], 0.5, 5000, .5, .8],
];
if (DRUGA) for (const o of ODGLOSY) { const n = o[0][0].replace(/\d+$/, ''); if (M2.ODGLOSY[n]) o[1] = M2.ODGLOSY[n]; }
export const WOLA = [['matka1', '„Piooootrek! Do domuuuu!”'], ['matka5', '„Ile jeszcze mam cię wołać? Natychmiast!”'], ['matka2', '„Piotrek! Kolacja na stole!”'], ['matka3', '„PIOOOOTREEEEK! DO DOMUUUU!”'], ['matka4', '„Piotrek! Bo zaraz ojciec po ciebie zejdzie!”']], BALKON = DRUGA ? M2.BALKON : [31, 8.4, 96];   // blok po drugiej stronie pola, ok. 80 m od górki
const T = { o: 5, a: 16, m: 38, i: 0, h: 0, c: 0 }; let ostO = null; export const dziennik = [];
function zagrajOdglos() { const m = ODGLOSY.filter((o) => o !== ostO && !(o[7] && dziennik.includes(o[0][0])) && o[0].some((n) => B[n])); if (!m.length) return; let w = Math.random() * m.reduce((a, o) => a + o[5], 0); const o = m.find((q) => (w -= q[5]) <= 0) || m[0], n = los(...o[0].filter((q) => B[q])); ostO = o; zrodlo(B[n], los(...o[1]), { g: o[2], f: o[3], e: o[4], daleko: o[6], gr: grupa(n) }); dziennik.push(n); }
// odpowiedzi chłopca: chwilę po mamie, wyraźnie i z bliska, bo mówi sam gracz; reszta osiedla na ten moment przycicha
const GLOS = .9, ODP = [['chlopiec1', '„Jeszcze pięć minut!”'], ['chlopiec2', '„Zaraz przyjdę!”']];
function odpowiedz(dt, lezy) {
  if (!GL.czeka) return null; GL.wiek += dt; if (GL.wiek < GL.czeka) return null; if (GL.wiek > GL.czeka + 5) { GL.czeka = 0; return null; }   // po dłuższym czasie nie ma już na co odpowiadać
  if (lezy || ac.currentTime < GL.do) return null; GL.czeka = 0; const m = ODP.filter((q) => B[q[0]]); if (!m.length) return null;
  const w = m[(GL.i + (GL.i >> 1)) % m.length]; GL.i++; return { t: w[1], s: powiem(w[0]) + .5 };
}
/** Kwestia gracza. Zwraca jej długość [s] albo 0, gdy nagrania nie ma lub chłopiec akurat coś mówi. */
export function powiem(n) {
  if (!ac || !B[n] || CI.has('rozmowy') || ac.currentTime < GL.do) return 0; const b = B[n], t = ac.currentTime, r = rr(.98, 1.03), s = ac.createBufferSource(), a = ac.createGain(), hp = ac.createBiquadFilter(), ob = ac.createBiquadFilter(), k = ac.createDynamicsCompressor(); s.buffer = b; s.playbackRate.value = r; hp.type = 'highpass'; hp.frequency.value = 110; ob.type = 'peaking'; ob.frequency.value = 3200; ob.Q.value = .8; ob.gain.value = 4; k.threshold.value = -20; k.ratio.value = 3; k.attack.value = .004; k.release.value = .15; a.gain.value = .8 * GLOS * glosnosc * glosnosc * 1.25;
  s.connect(hp).connect(ob).connect(k).connect(a).connect(ac.destination); s.start(t + .05);   // z bliska: sucho, środkiem, z pominięciem miksu osiedla
  const pel = glosnosc * glosnosc * 1.25; wy.gain.setTargetAtTime(pel * .42, t, .06); wy.gain.setTargetAtTime(pel, t + .1 + b.duration / r, .35); GL.od = t; GL.do = t + .05 + b.duration / r; T.c = T.c > 0 ? Math.max(T.c, b.duration + 1) : T.c; dziennik.push(n); return b.duration;
}
/** Raz na klatkę w trakcie gry (lezy = chłopiec właśnie się przewraca). Zwraca napis, gdy ktoś woła: mama, sąsiad albo chłopiec. */
export function osiedle(dt, x, y, z, kurs, lezy) {
  if (!ac || ac.state !== 'running') return null; sluch(x, y, z, kurs); T.o -= dt; T.a -= dt; T.m -= dt; if (T.o < 0) { T.o = rr(8, 19); zagrajOdglos(); }
  // nagranie to cały przejazd (narasta, najgłośniej w AUTO_SZCZYT s, zmiana biegu, cichnie), więc źródło mija gracza dokładnie w tej chwili
  if (AUTO.s) { AUTO.x += AUTO.v * dt; AUTO.t += dt * AUTO.r; AUTO.s.P.positionX.setTargetAtTime(AUTO.x, ac.currentTime, .04); if (AUTO.t > B.auto.duration) { AUTO.s = null; T.a = rr(26, 60); } }
  else if (T.a < 0 && B.auto && !JAZ) { const k = Math.random() < .5 ? 1 : -1, za = Math.random() < .6; AUTO.r = rr(.92, 1.08); AUTO.v = k * rr(6.5, 9.5); AUTO.x = x - AUTO.v * AUTO_SZCZYT / AUTO.r; AUTO.t = 0; AUTO.z = za ? -27 : 78; AUTO.s = zrodlo(B.auto, [AUTO.x, .6, AUTO.z], { g: za ? 1.2 : 1.6, f: za ? 1800 : 3500, e: .25, r: AUTO.r, gr: 'auta' }); dziennik.push('auto'); }
  // huśtawka obok górki: kołysze ją wiatr, więc skrzypi falami i cichnie
  if (!HUS.s && B.hustawka) HUS.s = zrodlo(B.hustawka, DRUGA ? M2.HUS : [34.6, 1.9, 7.8], { petla: 1, g: 0, f: 6000, e: .25, r: 1 }); if (HUS.s) { HUS.t += dt; const w = Math.max(0, Math.sin(HUS.t * .11 + 1.2) * .7 + Math.sin(HUS.t * .29) * .4 + .3); HUS.s.g.gain.setTargetAtTime(HUS_G * Math.min(1, w), ac.currentTime, .6); HUS.s.e.gain.setTargetAtTime(HUS_G * .12 * Math.min(1, w), ac.currentTime, .6); HUS.s.s.playbackRate.setTargetAtTime(.94 + .10 * Math.min(1, w), ac.currentTime, .8); }
  // sąsiad z balkonu nad górką: krzyczy chwilę po hałasie (patrz halas)
  if (CI.has('rozmowy')) { napisZ = null; T.c = 0; T.m = Math.max(T.m, 6); GL.czeka = 0; return null; }   // wyciszone rozmowy: bez napisów, bo nikt nie woła
  if (napisZ) { const n = napisZ; napisZ = null; return n; }
  T.h -= dt; if (T.c > 0 && (T.c -= dt) <= 0 && B.sasiad1) { T.h = 45; T.m = Math.max(T.m, 6); zrodlo(B.sasiad1, DRUGA ? M2.SASIAD : [23.9, 8.4, .9], { g: .85, f: 2800, e: .6, r: rr(.98, 1.01), gr: 'rozmowy' }); dziennik.push('sasiad1'); return { t: '„Ciszej tam!”', s: B.sasiad1.duration + .8 }; }
  if (T.m < 0) { T.m = rr(55, 100); const ma = WOLA.filter((q) => B[q[0]]); if (!ma.length) return null; const w = ma[T.i % ma.length]; T.i++; zrodlo(B[w[0]], BALKON, { g: 2.6, f: 1250, e: .28, r: rr(.985, 1.015), daleko: 1, gr: 'rozmowy' }); dziennik.push(w[0]); GL.czeka = B[w[0]].duration + rr(.7, 1.3); GL.wiek = 0; return { t: w[1], s: B[w[0]].duration + .6 }; }
  return odpowiedz(dt, lezy);
}
// ---------------------------------------------------------------- auto na drodze: silnik (środek nagrania przejazdu w pętli) i opony w brei
let JAZ = null, bufS = null;
function silnik() {
  if (bufS) return bufS; const b = B.auto, f = b.sampleRate, N = f * 2.4 | 0, X = f * .4 | 0, d = b.getChannelData(0), q = 3.35 * f | 0, o = ac.createBuffer(1, N, f), y = o.getChannelData(0); let e = 0;
  for (let i = 0; i < N; i++) { const k = i < X ? Math.sqrt(i / X) : 1; y[i] = d[q + i] * k + (i < X ? d[q + N + i] * Math.sqrt(1 - i / X) : 0); e += y[i] * y[i]; } const g = .13 / (Math.sqrt(e / N) + 1e-6); for (let i = 0; i < N; i++) y[i] = Math.max(-1, Math.min(1, y[i] * g)); return bufS = o;
}
const wPrz = (x, y, z) => { const P = ac.createPanner(); P.panningModel = 'HRTF'; P.distanceModel = 'inverse'; P.refDistance = 5; P.rolloffFactor = 1.25; P.positionX.value = x; P.positionY.value = y; P.positionZ.value = z; return P; };
/** Raz na klatkę: a = stan auta z jazda.js albo null, gdy odjechało. */
export function jazda(a, dt) {
  if (!ac || ac.state !== 'running') return; const t = ac.currentTime;
  if (!a) { if (JAZ) { const j = JAZ; JAZ = null; j.w.gain.setTargetAtTime(0, t, .3); j.s.stop(t + 2); j.o.stop(t + 2); } return; }
  if (!JAZ) { if (!B.auto) return; const w = ac.createGain(), P = wPrz(a.x, a.y, a.z), F = ac.createBiquadFilter(), e = ac.createGain(), s = ac.createBufferSource(), gs = ac.createGain(), o = ac.createBufferSource(), go = ac.createGain(), h = ac.createBiquadFilter(), l = ac.createBiquadFilter(); w.gain.value = 0; F.type = 'lowpass'; F.frequency.value = 1500; e.gain.value = .10; s.buffer = silnik(); s.loop = true; s.connect(gs).connect(F); o.buffer = szum; o.loop = true; h.type = 'highpass'; h.frequency.value = 900; l.type = 'lowpass'; l.frequency.value = 6500; o.connect(h).connect(l).connect(go).connect(F); go.gain.value = 0; F.connect(w); w.connect(P).connect(szyna('auta')); w.connect(e).connect(szyna('auta', 'e')); s.start(); o.start(); JAZ = { w, P, F, s, gs, o, go, d: 0 }; dziennik.push('jazda'); }
  const j = JAZ, L = ac.listener, d = L.positionX ? Math.hypot(a.x - L.positionX.value, a.z - L.positionZ.value) : 20, u = (p, v, k = .08) => p.setTargetAtTime(v, t, k); const zbl = Math.max(-12, Math.min(12, (j.d - d) / Math.max(dt, .001))); j.d = d;
  const v = a.v, bieg = v < 2.6 ? .52 + v * .19 : v < 5.2 ? .68 + (v - 2.6) * .14 : .78 + (v - 5.2) * .085; u(j.P.positionX, a.x, .04); u(j.P.positionY, a.y + .5, .04); u(j.P.positionZ, a.z, .04); u(j.w.gain, 1.05, .8); u(j.F.frequency, 900 + 9000 / (1 + d * .09), .15); u(j.s.playbackRate, bieg * (1 + zbl / 340), .16); u(j.gs.gain, .55 + .45 * Math.min(1, v / 6), .15); u(j.go.gain, .42 * Math.min(1.2, v / 7) ** 1.3, .12);
}
/** Pojedynczy dźwięk w danym miejscu: im dalej, tym ciszej i bardziej głucho. */
export function wMiejscu(n, x, y, z, g = 1, r = 1) {
  if (!ac || ac.state !== 'running' || !B[n]) return; const P = wPrz(x, y, z), a = ac.createGain(), e = ac.createGain(), f = ac.createBiquadFilter(), s = ac.createBufferSource(), L = ac.listener, d = L.positionX ? Math.hypot(x - L.positionX.value, z - L.positionZ.value) : 10; P.rolloffFactor = .8; s.buffer = B[n]; s.playbackRate.value = r * rr(.94, 1.06); f.type = 'lowpass'; f.frequency.value = 12000 / (1 + d * .06); a.gain.value = g; e.gain.value = .16 * g; s.connect(f).connect(a); a.connect(P).connect(wy); a.connect(e).connect(pogl()); s.start(ac.currentTime + d / 340); dziennik.push(n);
}
/** Śnieżka w okno: sąsiad odkrzykuje prawie zawsze, najwyżej raz na 12 s. */
export const okno = () => { if (T.c > 0 || T.h > 33) return; T.c = rr(.9, 1.5); };
/** Trzask przepalającej się latarni. */
/** Chuchnięcie w dłonie: ciepły szum z ust, d = ile trwa [s]. */
export function chuch(g, d) {
  if (!ac || ac.state !== 'running' || CI.has('oddech')) return; const t = ac.currentTime, s = ac.createBufferSource(), a = ac.createGain(), f = ac.createBiquadFilter(), h = ac.createBiquadFilter(); s.buffer = szum; s.playbackRate.value = rr(.95, 1.05); f.type = 'bandpass'; f.Q.value = .9; f.frequency.setValueAtTime(620, t); f.frequency.linearRampToValueAtTime(980, t + d * .35); f.frequency.linearRampToValueAtTime(540, t + d); h.type = 'lowpass'; h.frequency.value = 2600;
  a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(g, t + d * .28); a.gain.linearRampToValueAtTime(g * .7, t + d * .6); a.gain.linearRampToValueAtTime(0, t + d); s.connect(f).connect(h).connect(a).connect(szyna('oddech')); s.start(t, Math.random() * 2, d + .05);
}
export function trzask(x, y, z, g = 1) {
  if (!ac || ac.state !== 'running') return; const P = wPrz(x, y, z), n = ac.createBuffer(1, ac.sampleRate * .09 | 0, ac.sampleRate), d = n.getChannelData(0); for (let i = 0; i < d.length; i++) { const u = i / ac.sampleRate; d[i] = (Math.random() * 2 - 1) * Math.exp(-u * 70) * (Math.random() < .35 ? 1 : .12) + .25 * Math.sin(u * 628 * 6) * Math.exp(-u * 40); }
  const s = ac.createBufferSource(), h = ac.createBiquadFilter(), a = ac.createGain(); s.buffer = n; h.type = 'highpass'; h.frequency.value = 1400; a.gain.value = .5 * g; s.connect(h).connect(a).connect(P).connect(szyna('osiedle')); s.start();
}
/** Głos z danego miejsca (szczek, kaszel, okrzyk). o: { g, e, f, r } głośność, pogłos, filtr [Hz], tempo. Zwraca funkcję: siła głosu 0..1 w tej chwili, -1 po końcu; .gdzie(x, y, z) przesuwa źródło, .cisza() urywa, .s = długość [s]. */
export function glosZ(n, x, y, z, o = {}) {
  if (!B[n] || !ac || ac.state !== 'running') return null; const b = B[n]; if (!OBW[n]) { const d = b.getChannelData(0), h = b.sampleRate / 40 | 0, o = new Float32Array(Math.ceil(d.length / h)); let m = 1e-6; for (let i = 0; i < o.length; i++) { let s = 0, j = i * h; const k = Math.min(d.length, j + h); for (; j < k; j++) s += d[j] * d[j]; o[i] = Math.sqrt(s / h); m = Math.max(m, o[i]); } OBW[n] = o.map((v) => Math.min(1, v / m * 1.7)); }
  const P = wPrz(x, y, z), f = ac.createBiquadFilter(), g = ac.createGain(), e = ac.createGain(), s = ac.createBufferSource(), r = o.r || rr(.97, 1.04), t = ac.currentTime + .02; if (o.pol) P.rolloffFactor = o.pol; s.buffer = b; s.playbackRate.value = r; f.type = 'lowpass'; f.frequency.value = o.f || 18000; g.gain.value = o.g ?? .62; e.gain.value = o.e ?? .14; s.connect(f).connect(g); g.connect(P).connect(szyna(grupa(n))); g.connect(e).connect(szyna(grupa(n), 'e')); s.start(t); dziennik.push(o.n || n);
  const F = () => { const i = (ac.currentTime - t) * r; return i > b.duration ? -1 : i < 0 ? 0 : OBW[n][i * 40 | 0] || 0; }; F.s = b.duration / r; F.cisza = () => { g.gain.setTargetAtTime(0, ac.currentTime, .03); s.stop(ac.currentTime + .2); }; F.gdzie = (a, c, d) => { P.positionX.setTargetAtTime(a, ac.currentTime, .05); P.positionY.setTargetAtTime(c, ac.currentTime, .05); P.positionZ.setTargetAtTime(d, ac.currentTime, .05); }; return F;
}
/** Raca albo jej huk z oddali: słychać kierunek, a siłę ustala g. o.za: ile sekund później dolatuje dźwięk. Zwraca { cisza(za) }. */
export function raca(n, p, g, o = {}) {
  if (!B[n] || !ac || ac.state !== 'running') return null; const L = ac.listener, x = L.positionX ? L.positionX.value : 0, y = L.positionX ? L.positionY.value : 1, z = L.positionX ? L.positionZ.value : 0, k = 40 / (Math.hypot(p.x - x, p.y - y, p.z - z) || 1);
  const q = zrodlo(B[n], [x + (p.x - x) * k, y + (p.y - y) * k, z + (p.z - z) * k], { g: g * 1.7, f: o.f || 6500, e: .30, r: rr(.94, 1.06), za: o.za, gr: grupa(n) }); dziennik.push(n); return { cisza: (za) => { const t = ac.currentTime + za; q.g.gain.setTargetAtTime(0, t, .025); q.s.stop(t + .3); } };
}
// huk nad osiedlem: długi pogłos, w którym słychać kolejne odbicia od coraz dalszych bloków, z każdym coraz głuchsze
let dal = null; function dalekie() {
  if (dal) return dal; const f = ac.sampleRate, n = f * 5.5 | 0, b = ac.createBuffer(2, n, f), ODB = [[.21, .95], [.38, .72], [.62, .80], [.95, .56], [1.36, .46], [1.88, .32], [2.55, .22], [3.3, .13]];
  for (let c = 0; c < 2; c++) { const d = b.getChannelData(c); let l = 0; for (let i = 0; i < n; i++) { const t = i / f, k = Math.max(.05, .42 * Math.exp(-t * .9)); l += k * (Math.random() * 2 - 1 - l); d[i] = l * .085 * Math.exp(-t * 1.05) * Math.min(1, t / .15) / Math.sqrt(k); } for (const [t0, a] of ODB) { const o = (t0 * (1 + (c ? .035 : -.02) * Math.sin(t0 * 9))) * f | 0, m = f * (.018 + .022 * t0) | 0, k = .55 / (1 + t0 * 1.6); let q = 0; for (let i = 0; i < m * 4 && o + i < n; i++) { q += k * (Math.random() * 2 - 1 - q); d[o + i] += a * .5 * q * Math.exp(-i / m) / Math.sqrt(k); } } }
  dal = ac.createConvolver(); dal.buffer = b; const g = ac.createGain(); g.gain.value = HUK.echo; dal.connect(g).connect(szyna('fajerwerki', 'h')); return dal;
}
export const HUK = { g: 1.9, echo: 1.5, dol: 1, pel: .16 };
/** Wybuch racy w punkcie p: nagranie lekko przesterowane, żeby miało masę, pod nim niskie uderzenie, a za nim echo od bloków. za: ile sekund później dolatuje. */
export function huk(n, p, za = 0) {
  if (!B[n] || !ac || ac.state !== 'running' || CI.has('fajerwerki')) return; const t = ac.currentTime + za, L = ac.listener, l = L.positionX ? [L.positionX.value, L.positionY.value, L.positionZ.value] : [0, 1, 0], k = 8 / (Math.hypot(p.x - l[0], p.y - l[1], p.z - l[2]) || 1), P = ac.createPanner(), s = ac.createBufferSource(), w = ac.createWaveShaper(), f = ac.createBiquadFilter(), g = ac.createGain(), e = ac.createGain();
  P.panningModel = 'HRTF'; P.refDistance = 14; P.positionX.value = l[0] + (p.x - l[0]) * k; P.positionY.value = l[1] + (p.y - l[1]) * k; P.positionZ.value = l[2] + (p.z - l[2]) * k; w.curve = Float32Array.from({ length: 1025 }, (_, i) => Math.tanh((i / 512 - 1) * 3.2)); s.buffer = B[n]; s.playbackRate.value = rr(.86, .98); f.type = 'lowpass'; f.frequency.value = 7000; g.gain.value = HUK.g * (n === 'raca_huk3' ? .68 : 1); e.gain.value = .9; s.connect(w).connect(f).connect(g); g.connect(P).connect(szyna('fajerwerki', 'h')); g.connect(e).connect(dalekie()); s.start(t); miks.gain.setTargetAtTime(HUK.pel, Math.max(ac.currentTime, t - .03), .015); miks.gain.setTargetAtTime(1, t + 1.1, .9);
  const o = ac.createOscillator(), a = ac.createGain(); o.frequency.setValueAtTime(130, t); o.frequency.exponentialRampToValueAtTime(42, t + .22); a.gain.setValueAtTime(0, t); a.gain.linearRampToValueAtTime(HUK.dol, t + .006); a.gain.exponentialRampToValueAtTime(.001, t + .55); o.connect(a).connect(g); o.start(t); o.stop(t + .6); dziennik.push(n);
}
/** Pies szczeka z danego miejsca (zwraca to samo co glosZ). */
export function szczek(x, y, z) { const n = los(...['pies1', 'pies2', 'pies3', 'pies4'].filter((q) => B[q])); return n ? glosZ(n, x, y, z, { n: 'szczek' }) : null; }
/** Napis do okrzyku, który właśnie pada poza kolejką odgłosów osiedla; mama i sąsiad chwilę milczą. */
let napisZ = null; export const napis = (t, s) => { napisZ = { t, s: s + .6 }; T.m = Math.max(T.m, s + 4); if (T.c > 0) T.c = Math.max(T.c, s + 1); };
/** Dwutonowy klakson. */
export function klakson(x, y, z) {
  if (!ac || ac.state !== 'running') return; const P = wPrz(x, y, z), g = ac.createGain(), F = ac.createBiquadFilter(), e = ac.createGain(); F.type = 'lowpass'; F.frequency.value = 2300; g.gain.value = 0; e.gain.value = .22; F.connect(g); g.connect(P).connect(szyna('auta')); g.connect(e).connect(szyna('auta', 'e')); let t = ac.currentTime; const t0 = t; for (const dl of Math.random() < .5 ? [.16, .42] : [.5]) { g.gain.setTargetAtTime(.20, t, .008); g.gain.setTargetAtTime(0, t + dl, .02); t += dl + .12; }
  for (const f of [392, 494]) { const o = ac.createOscillator(); o.type = 'sawtooth'; o.frequency.value = f * rr(.995, 1.005); o.connect(F); o.start(t0); o.stop(t + .3); } dziennik.push('klakson');
}
/** Hałas pod blokiem. Za pierwszym razem sąsiad reaguje zawsze, potem co drugi raz i najwyżej raz na 45 s. */
export const halas = () => { if (T.h > 0 || T.c > 0 || (T.h && Math.random() < .5)) return; T.c = rr(1.5, 2.2); };
export const przyspiesz = (o = 0, a = 0, m = 0) => { T.o = o; T.a = a; T.m = m; };
export const glosno = (v) => { glosnosc = v; if (ac) for (const n of [wy, hb]) n.gain.setTargetAtTime(v * v * 1.25, ac.currentTime, .03); };
let cichy = false; export const cisza = (v) => { cichy = v; if (ac) v ? ac.suspend() : ac.resume(); };
export const zmierz = async () => { const o = {}; for (const [n, p] of Object.entries(PET)) { const a = ac.createAnalyser(); a.fftSize = 32768; p.g.connect(a); o[n] = a; } await new Promise((r) => setTimeout(r, 900)); const d = new Float32Array(32768); for (const n in o) { o[n].getFloatTimeDomainData(d); let s = 0; for (const v of d) s += v * v; PET[n].g.disconnect(o[n]); o[n] = +(10 * Math.log10(s / d.length + 1e-9)).toFixed(1); } return o; };
export const podsluch = async (ms = 700, pasmo = 0, koniec = 0) => { const a = ac.createAnalyser(), h = ac.createBiquadFilter(); a.fftSize = 32768; h.type = pasmo ? 'bandpass' : 'allpass'; h.frequency.value = pasmo || 1000; h.Q.value = .8; const zr = koniec ? kon : wy; zr.connect(h).connect(a); await new Promise((r) => setTimeout(r, ms)); const d = new Float32Array(32768); a.getFloatTimeDomainData(d); zr.disconnect(h); let s = 0, m = 0; for (const v of d) { s += v * v; m = Math.max(m, Math.abs(v)); } return [10 * Math.log10(s / d.length + 1e-9), m].map((v) => +v.toFixed(2)); };
export const stanAudio = () => ({ ma: [...MA], petle: Object.fromEntries(Object.entries(PET).map(([k, p]) => [k, +p.g.gain.value.toFixed(3)])), stan: ac?.state });
