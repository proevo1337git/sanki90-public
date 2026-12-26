// Gesty całych rąk: chuchanie w rękawiczki, zacieranie i otrzepywanie, płatek na dłoni, machanie, poprawianie czapki i rękawiczki, przecieranie oczu, kciuk w górę. Prawa cały czas trzyma sznurek, więc przy gestach oburącz idzie razem z nim.
import * as THREE from 'three';
import { czastka } from './aktorzy.js';
import { cam } from './scena.js';
import { zetrzyj, roztop, zasypane } from './obiektyw.js';
import * as D from './dzwiek.js';
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, gl3 = (t) => { t = lim(t); return t * t * (3 - 2 * t); }, rr = (a, b) => a + Math.random() * (b - a), garb = (u, a, w, t, o) => gl3((u - a) / w) * (1 - gl3((u - a - w - t) / o));
/** n: nazwa trwającego gestu, t: jego czas, w: ile rąk zajmuje, za: kiedy następny, pit i rol: ruch głowy, cel: kierunek pokazywania (świat) */
export const GE = { n: '', t: 0, w: 0, m: 1, za: 6, ost: '', pit: 0, rol: 0, cel: null, kol: null, czek: 0 };
// układ palców: m[4] kostki, p[4] dalsze stawy (0 otwarta, 1 pięść, 2 mocny chwyt), t kciuk (-1 odstawiony), r rozstaw, x i y zgięcie nadgarstka w stopniach
const P4 = (a) => Array.isArray(a) ? a : [a, a, a, a], pal = (m, p, t, r = 1, x = 0, y = 0) => [...P4(m), ...P4(p), t, r, x, y], F = {
  luz: pal([.38, .44, .50, .56], [.38, .46, .54, .62], .1), otw: pal([.02, 0, .04, .10], [.05, .06, .10, .16], -.15, 1.15), rozp: pal(-.35, -.25, -.8, 2.3, 8), miska: pal([.52, .50, .50, .54], [.48, .50, .52, .56], .35, .5, -6), dach: pal([.40, .42, .46, .52], [.34, .38, .42, .48], .30, .5, -10), piesc: pal(1.7, 1.8, 1.5), sznur: pal(1, 1, 1), luzna: pal([.78, .82, .86, .9], [.80, .84, .88, .92], .8), wsk: pal([-.12, 1.35, 1.5, 1.6], [-.05, 1.6, 1.7, 1.7], 1.35, .6), kciuk: pal(1.55, 1.75, -1, .8), dlon: pal([.10, .08, .10, .16], [.16, .16, .20, .26], .05, .8, 4) };
// klatka: [czas, położenie nadgarstka, kierunek przedramienia (tam patrzą palce), kierunek grzbietu dłoni, palce]; układ kamery: x prawo, y góra, z do tyłu. L lewa, P prawa.
const G = {
  chucha: { T: 4.3, we: .55, wy: .65, ob: 1, L: [[0, [-.075, -.20, -.32], [.45, .60, -.66], [-.50, .55, -.60], F.luz], [.60, [-.047, -.142, -.245], [.34, .84, -.42], [-.62, .36, -.70], F.miska], [3.35, [-.047, -.142, -.245], [.34, .84, -.42], [-.62, .36, -.70], F.miska], [4.3, [-.12, -.21, -.36], [.30, .50, -.80], [-.50, .75, -.40], F.luz]],
    P: [[0, [.085, -.19, -.36], [-.45, .55, -.70], [.55, .60, -.55], F.sznur], [.60, [.040, -.146, -.250], [-.34, .82, -.46], [.62, .36, -.70], F.luzna], [3.35, [.040, -.146, -.250], [-.34, .82, -.46], [.62, .36, -.70], F.luzna], [4.3, [.13, -.18, -.40], [-.35, .45, -.80], [.50, .75, -.40], F.sznur]] },
  zaciera: { T: 2.9, we: .42, wy: .55, ob: 1, L: [[0, [-.10, -.19, -.38], [.55, .45, -.70], [-.70, .70, -.10], F.luz], [.45, [-.036, -.158, -.352], [.40, .62, -.68], [-.90, .40, -.10], F.dlon], [2.35, [-.036, -.158, -.352], [.40, .62, -.68], [-.90, .40, -.10], F.dlon], [2.9, [-.14, -.20, -.38], [.40, .40, -.80], [-.60, .80, -.10], F.luz]],
    P: [[0, [.11, -.18, -.40], [-.55, .42, -.70], [.70, .70, -.10], F.sznur], [.45, [.034, -.140, -.352], [-.40, .58, -.70], [.88, .45, -.10], F.sznur], [2.35, [.034, -.140, -.352], [-.40, .58, -.70], [.88, .45, -.10], F.sznur], [2.9, [.13, -.17, -.41], [-.45, .40, -.80], [.65, .75, -.10], F.sznur]] },
  otrzepuje: { T: 2.5, we: .36, wy: .5, ob: 1, L: [[0, [-.11, -.17, -.39], [.60, .30, -.70], [-.60, .80, 0], F.luz], [.40, [-.050, -.160, -.392], [.66, .34, -.67], [-.36, .92, .10], F.otw], [2.05, [-.050, -.160, -.392], [.66, .34, -.67], [-.36, .92, .10], F.otw], [2.5, [-.16, -.19, -.39], [.45, .35, -.80], [-.45, .90, 0], F.luz]],
    P: [[0, [.12, -.18, -.41], [-.55, .35, -.75], [.60, .80, -.05], F.sznur], [.40, [.050, -.162, -.394], [-.46, .42, -.78], [.62, .78, -.05], F.sznur], [2.05, [.050, -.162, -.394], [-.46, .42, -.78], [.62, .78, -.05], F.sznur], [2.5, [.14, -.17, -.42], [-.45, .35, -.80], [.55, .82, -.05], F.sznur]] },
  platek: { T: 5.2, we: .60, wy: .7, L: [[0, [-.16, -.20, -.37], [.32, .35, -.88], [-.90, .20, -.10], F.luz], [.75, [-.090, -.140, -.330], [.30, .56, -.70], [-.24, -.62, -.72], F.dlon], [4.0, [-.082, -.128, -.315], [.30, .58, -.68], [-.22, -.60, -.74], F.dlon], [4.55, [-.115, -.170, -.35], [.34, .34, -.87], [-.60, -.65, -.30], F.luzna], [5.2, [-.17, -.21, -.37], [.30, .35, -.88], [-.90, .30, -.10], F.luz]] },
  macha: { T: 2.7, we: .42, wy: .55, L: [[0, [-.23, -.20, -.40], [.05, .80, -.60], [-.35, .55, .60], F.luz], [.42, [-.205, -.105, -.44], [-.02, .98, -.16], [-.10, .12, .98], F.otw], [2.15, [-.205, -.105, -.44], [-.02, .98, -.16], [-.10, .12, .98], F.otw], [2.7, [-.23, -.23, -.40], [.10, .70, -.70], [-.35, .60, .50], F.luz]] },
  nie: { T: 1.75, we: .30, wy: .45, L: [[0, [-.20, -.22, -.40], [.10, .80, -.55], [-.35, .55, .60], F.luzna], [.32, [-.150, -.130, -.43], [.06, .98, -.18], [-.16, .16, .97], F.wsk], [1.35, [-.150, -.130, -.43], [.06, .98, -.18], [-.16, .16, .97], F.wsk], [1.75, [-.20, -.24, -.40], [.10, .75, -.65], [-.35, .60, .50], F.luzna]] },
  czapka: { T: 2.5, we: .46, wy: .55, L: [[0, [-.17, -.14, -.34], [.25, .85, -.45], [-.55, .35, -.45], F.luz], [.55, [-.120, .020, -.215], [.42, .88, -.10], [-.30, .22, -.92], F.miska], [.95, [-.120, .030, -.212], [.42, .88, -.10], [-.30, .22, -.92], F.luzna], [1.22, [-.122, -.002, -.215], [.42, .88, -.12], [-.30, .22, -.92], F.luzna], [1.50, [-.120, .026, -.212], [.42, .88, -.10], [-.30, .22, -.92], F.luzna], [1.78, [-.122, -.004, -.215], [.42, .88, -.12], [-.30, .22, -.92], F.luzna], [2.5, [-.19, -.20, -.36], [.25, .70, -.65], [-.55, .60, -.30], F.luz]] },
  rekawiczka: { T: 3.7, we: .50, wy: .60, ob: 1, L: [[0, [-.13, -.19, -.38], [.25, .65, -.70], [-.70, .55, .30], F.luz], [.55, [-.070, -.092, -.365], [.20, .86, -.46], [-.62, .46, .62], F.rozp], [1.75, [-.070, -.088, -.365], [.20, .86, -.46], [-.62, .46, .62], F.rozp], [2.25, [-.085, -.115, -.375], [.18, .84, -.50], [-.50, .50, .70], F.piesc], [2.70, [-.085, -.115, -.375], [.18, .84, -.50], [-.45, .50, .72], F.rozp], [3.7, [-.17, -.21, -.38], [.22, .60, -.75], [-.55, .75, .20], F.luz]],
    P: [[0, [.12, -.18, -.41], [-.60, .30, -.70], [.40, .90, -.05], F.sznur], [.55, [.012, -.140, -.372], [-.86, .34, -.38], [.36, .92, .06], F.luzna], [.90, [.014, -.142, -.372], [-.86, .34, -.38], [.36, .92, .06], F.sznur], [1.15, [.018, -.164, -.366], [-.86, .30, -.38], [.36, .92, .06], F.piesc], [1.40, [.014, -.144, -.372], [-.86, .34, -.38], [.36, .92, .06], F.sznur], [1.68, [.018, -.168, -.366], [-.86, .30, -.38], [.36, .92, .06], F.piesc], [2.15, [.09, -.185, -.40], [-.60, .34, -.70], [.45, .88, -.05], F.sznur], [3.7, [.14, -.17, -.42], [-.45, .35, -.80], [.55, .82, -.05], F.sznur]] },
  oczy: { T: 2.0, we: .34, wy: .45, L: [[0, [-.19, -.15, -.24], [.35, .75, -.45], [-.30, .40, .80], F.luz], [.40, [-.200, -.080, -.175], [.45, .88, -.12], [-.10, .10, .98], F.dlon], [.78, [-.055, -.070, -.170], [.40, .90, -.10], [.05, .10, .98], F.dlon], [1.12, [-.170, -.045, -.172], [.42, .90, -.10], [-.10, .10, .98], F.dlon], [1.48, [-.045, -.110, -.175], [.42, .88, -.12], [.05, .10, .98], F.dlon], [2.0, [-.17, -.22, -.30], [.30, .70, -.60], [-.35, .55, .60], F.luz]] },
  kciuk: { T: 1.9, we: .34, wy: .5, L: [[0, [-.17, -.19, -.38], [.42, .30, -.80], [-.80, .50, -.20], F.piesc], [.36, [-.150, -.085, -.41], [.56, .22, -.78], [-.80, .16, -.55], F.kciuk], [.50, [-.150, -.098, -.41], [.56, .20, -.78], [-.80, .16, -.55], F.kciuk], [1.45, [-.150, -.095, -.41], [.56, .20, -.78], [-.80, .16, -.55], F.kciuk], [1.9, [-.18, -.21, -.38], [.40, .35, -.80], [-.70, .60, -.20], F.luz]] },
  hura: { T: 1.7, we: .24, wy: .4, L: [[0, [-.17, -.20, -.38], [.10, .75, -.60], [-.50, .55, .60], F.piesc], [.26, [-.170, -.060, -.42], [.06, .96, -.26], [-.40, .20, .90], F.piesc], [.46, [-.170, -.150, -.41], [.08, .92, -.36], [-.40, .25, .88], F.piesc], [.68, [-.170, -.045, -.42], [.06, .97, -.22], [-.40, .20, .90], F.piesc], [.90, [-.170, -.140, -.41], [.08, .92, -.36], [-.40, .25, .88], F.piesc], [1.10, [-.168, -.060, -.42], [.06, .96, -.26], [-.40, .20, .90], F.piesc], [1.7, [-.18, -.22, -.38], [.15, .70, -.70], [-.50, .65, .40], F.luzna]] },
  pokazuje: { T: 2.6, we: .40, wy: .6, L: [[0, [-.17, -.19, -.38], [.20, .40, -.85], [-.30, .92, 0], F.luzna], [.40, [-.130, -.120, -.40], [.10, .35, -.92], [-.20, .92, .20], F.wsk], [2.1, [-.130, -.120, -.40], [.10, .35, -.92], [-.20, .92, .20], F.wsk], [2.6, [-.18, -.21, -.38], [.20, .40, -.85], [-.35, .90, 0], F.luz]] },
};
export const czas = (n) => G[n].T, NAZWY = Object.keys(G), OBUR = (n) => !!G[n]?.ob;
// krzywa przez klatki (Hermite'a, w końcach zatrzymana), więc ręka nie staje w każdej klatce
const wart = (k, j, o) => j ? Array.isArray(k[j]) ? k[j][o] : 0 : k[0];
function krzywa(K, t, j, o) {
  let a = 0; while (a < K.length - 2 && t > K[a + 1][0]) a++; const A = K[a], B = K[a + 1], h = B[0] - A[0], u = lim((t - A[0]) / h), y0 = wart(A, j, o), y1 = wart(B, j, o), st = (i) => { if (i <= 0 || i >= K.length - 1) return 0; const l = (wart(K[i], j, o) - wart(K[i - 1], j, o)) / (K[i][0] - K[i - 1][0]), r = (wart(K[i + 1], j, o) - wart(K[i], j, o)) / (K[i + 1][0] - K[i][0]); return l * r <= 0 ? 0 : 2 * l * r / (l + r); };   // bez przestrzeleń: tam, gdzie ruch zawraca, prędkość jest zerowa
  const m0 = st(a) * h, m1 = st(a + 1) * h, u2 = u * u, u3 = u2 * u; return (2 * u3 - 3 * u2 + 1) * y0 + (u3 - 2 * u2 + u) * m0 + (3 * u2 - 2 * u3) * y1 + (u3 - u2) * m1;
}
// ---------------------------------------------------------------- bieżąca poza obu dłoni
const H = [0, 1].map(() => ({ jest: false, p: V(), d: V(), y: V(), f: new Array(12).fill(0) })), x = V(), y = V(), z = V(), t1 = V(), t2 = V(), M = new THREE.Matrix4(), q1 = new THREE.Quaternion(), kq = new THREE.Quaternion(), kp = V(); let sz = 0;
/** Zaczyna gest. Zwraca false, gdy inny jeszcze trwa. */
export function zacznij(n, o = {}) { if (GE.n || !G[n]) return false; GE.n = GE.ost = n; GE.t = 0; GE.m = 1; GE.kon = 0; GE.cel = o.cel || null; GE.los = Math.random(); GE.byl = 0; return true; }
/** Przerywa: ręce od razu, ale miękko wracają do swojej pracy. */
export const przerwij = () => { if (GE.n) GE.kon = 1; }, zeruj = () => { GE.n = ''; GE.w = GE.pit = GE.rol = 0; };
const swiat = (o, a, b, c) => o.set(a, b, c).applyQuaternion(kq).add(kp), kier = (o, a, b, c) => o.set(a, b, c).applyQuaternion(kq);
const raz = (n, t) => { if (GE.t >= t && !(GE.byl & 1 << n)) { GE.byl |= 1 << n; return true; } return false; };
const proch = (n, s) => { for (let i = 0; i < n; i++) czastka(t1.set(rr(-.022, .022), rr(-.012, .012), rr(-.022, .022)).add(s), t2.set(rr(-.45, .45), rr(-.15, .55), rr(-.35, .35)), .0010 + Math.random() ** 2 * .0032, 0, .75, rr(.35, .8), 0, 4.5); };
// ruch dokładany do klatek kluczowych: tarcie, klaśnięcia, machnięcia, chuchnięcia
const RUCH = {
  chucha(u, dt) {
    for (const [n, a, d] of [[0, .95, .75], [1, 2.15, .95]]) { if (raz(n, a)) D.chuch(.5, d); if (u > a && u < a + d && Math.random() < dt * 46) czastka(swiat(t1, rr(-.012, .012), -.085, -.16), kier(t2, rr(-.12, .12), rr(.16, .34), rr(-.55, -.28)), .016, rr(.13, .20), .42, rr(.7, 1.15), 1, -.14); }
    const e = garb(u, 1.75, .15, .10, .15) + garb(u, 3.15, .12, .2, .2), c = Math.sin(u * 17) * e; H[0].p.y += c * .005; H[1].p.y -= c * .005; H[0].p.x += .004 * e; const w = garb(u, .9, .3, .5, .3) + garb(u, 2.1, .3, .7, .3); for (let f = 0; f < 4; f++) { H[0].f[f] += .10 * w; H[0].f[4 + f] += .12 * w; } GE.pit = -.075 * garb(u, .35, .5, 2.6, .6) - .03 * w;
  },
  zaciera(u, dt) { const e = garb(u, .42, .15, 1.65, .25), c = Math.sin((u - .42) * 15.5); for (const i of [0, 1]) { const s = (i ? -1 : 1) * c * e * .021; H[i].p.addScaledVector(H[i].d, s); } H[0].f[11] += c * e * 4; if (e > .5 && raz(0, .45)) D.raz('glaskanie', .5, { dl: 1.8, r: 1.35 }); GE.pit = -.05 * garb(u, .2, .4, 1.6, .5); GE.rol = .006 * c * e; },
  otrzepuje(u, dt) {
    let k = 0; [.56, .92, 1.28, 1.60].forEach((a, n) => { k += garb(u, a - .17, .15, .015, .19); if (raz(n, a - .02)) { D.raz('sniezka_snieg', .22 - n * .03, { r: 1.5 + n * .08, dl: .22 }); swiat(sr, -.004, -.112, -.45); proch(16 - n * 3, sr); GE.ud = 1; } });
    H[0].p.y += .030 * (1 - k) - .010 * k; H[0].p.x += .004 * (1 - k); H[0].f[10] += 14 * (1 - k); H[1].p.y -= .007 * k; GE.pit = -.05 * garb(u, .2, .35, 1.4, .5);
  },
  platek(u, dt) {
    const c = t2.set(-.003, -.024, -.046); dl.copy(c).applyQuaternion(H[0].qk).add(H[0].p); const L = 1.75, a = lim((u - .25) / (L - .25)); let zyw = u > .25 && u < 3.62; if (zyw) { const f = 1 - a; t1.copy(dl); t1.x += f * .10 + Math.sin(u * 3.1) * .025 * f; t1.y += f * .27; t1.z += -f * .06 + Math.cos(u * 2.3) * .018 * f; }
    else if (u < 4.7 && u >= 3.62) { const v = u - 3.62; zyw = true; t1.set(dl.x + .05 * v + Math.sin(v * 7) * .02, dl.y + .02 + .10 * v - .10 * v * v, dl.z - .75 * v + .22 * v * v); }
    if (zyw) { swiat(sr, t1.x, t1.y, t1.z); czastka(sr, t2.set(0, 0, 0), 0.0050, 0, 1, .034, 0, 0); } if (raz(0, 3.35)) D.chuch(.36, .42); if (u > 3.42 && u < 3.80 && Math.random() < dt * 40) czastka(swiat(t1, rr(-.01, .01), -.085, -.17), kier(t2, rr(-.08, .02), rr(-.06, .02), rr(-.75, -.45)), .012, rr(.10, .16), .40, rr(.6, .9), 1, -.10);
    const p = garb(u, 1.75, .10, .02, .30); H[0].p.y -= .004 * p; for (let f = 0; f < 4; f++) H[0].f[4 + f] += .10 * garb(u, 1.9 + f * .07, .4, .8, .5); GE.pit = -.13 * garb(u, .3, .8, 2.9, .8); GE.rol = -.02 * garb(u, 1.6, .5, 1.6, .6);
  },
  macha(u) { const e = garb(u, .36, .20, 1.42, .30), c = Math.sin((u - .36) * 10.6), o = Math.sin((u - .36) * 10.6 - .75); H[0].d.x += c * e * .24; H[0].p.x += c * e * .020; H[0].f[11] -= o * e * 13; for (let f = 0; f < 4; f++) H[0].f[4 + f] += .06 * o * e; },
  nie(u) { const e = garb(u, .30, .14, .85, .25), c = Math.sin((u - .30) * 15), o = Math.sin((u - .30) * 15 - .6); H[0].d.x += c * e * .13; H[0].f[11] -= o * e * 12; },
  czapka(u) { const k = garb(u, 1.0, .16, .08, .22) + garb(u, 1.56, .16, .08, .30); if (raz(0, 1.02)) D.raz('glaskanie', .35, { dl: .3, r: 1.5 }); if (raz(1, 1.58)) D.raz('glaskanie', .35, { dl: .3, r: 1.6 }); GE.pit = -.035 * k; GE.rol = .018 * Math.sin(u * 5) * garb(u, .8, .3, .8, .4); },
  rekawiczka(u) { const k = garb(u, .95, .16, .06, .18) + garb(u, 1.45, .18, .08, .25); H[0].p.y -= .006 * k; if (raz(0, .98)) D.raz('glaskanie', .4, { dl: .28, r: 1.5 }); if (raz(1, 1.5)) D.raz('glaskanie', .4, { dl: .28, r: 1.6 }); for (let f = 0; f < 4; f++) { const w = Math.sin(u * 13 + f * 1.3) * garb(u, 1.1, .3, .4, .3); H[0].f[f] += .10 * w; H[0].f[4 + f] += .16 * w; } GE.pit = -.05 * garb(u, .3, .4, 2.0, .6); },
  oczy(u) { if (u > .42 && u < 1.55) { t1.copy(H[0].d).multiplyScalar(.075).add(H[0].p); const e = cam.projectionMatrix.elements; zetrzyj(t1.x / -t1.z * e[0], t1.y / -t1.z * e[5], .85, cam.aspect); } if (raz(1, 1.3)) roztop(); if (raz(0, .45)) D.raz('glaskanie', .45, { dl: .9, r: 1.2 }); GE.rol = .015 * Math.sin((u - .4) * 8) * garb(u, .4, .2, .8, .3); GE.pit = .02 * garb(u, .3, .3, .8, .5); },
  kciuk(u) { H[0].f[8] = Math.min(H[0].f[8], -.2); GE.pit = .015 * garb(u, .3, .15, .1, .3); }, hura(u) { GE.pit = .02 * (garb(u, .16, .12, .02, .18) + garb(u, .58, .12, .02, .18) + garb(u, 1.0, .12, .02, .2)); },
  pokazuje(u) { const e = garb(u, .1, .35, 1.6, .5); if (GE.cel) { t1.copy(GE.cel).sub(kp).normalize().applyQuaternion(q1.copy(kq).invert()); if (t1.z < -.2) { H[0].d.lerp(t1, e).normalize(); H[0].p.x += t1.x * .06 * e; H[0].p.y += t1.y * .10 * e; } } const s = garb(u, .62, .10, .02, .16) + garb(u, .98, .10, .02, .18); H[0].p.addScaledVector(H[0].d, .022 * s); },
};
const sr = V(), dl = V(), baza = (h, o) => { z.copy(h.d).normalize().negate(); x.crossVectors(h.y, z).normalize(); y.crossVectors(z, x); return o.setFromRotationMatrix(M.makeBasis(x, y, z)); };
for (const h of H) h.qk = new THREE.Quaternion();
/** Raz na klatkę, przed ustawieniem dłoni. p, q: kamera. */
export function krok(dt, p, q) {
  kp.copy(p); kq.copy(q); H[0].jest = H[1].jest = false; if (!GE.n) { GE.w = 0; GE.pit *= Math.exp(-dt * 6); GE.rol *= Math.exp(-dt * 6); return; }
  const g = G[GE.n]; GE.t += dt; if (GE.kon) GE.m = Math.max(0, GE.m - dt * 4.5); const u = GE.t; if (u >= g.T || GE.m <= 0) { GE.n = ''; GE.w = 0; return; }
  GE.w = gl3(u / g.we) * gl3((g.T - u) / g.wy) * gl3(GE.m); for (const i of [0, 1]) { const K = i ? g.P : g.L, h = H[i]; if (!K) continue; h.jest = true; h.p.set(krzywa(K, u, 1, 0), krzywa(K, u, 1, 1), krzywa(K, u, 1, 2)); h.d.set(krzywa(K, u, 2, 0), krzywa(K, u, 2, 1), krzywa(K, u, 2, 2)); h.y.set(krzywa(K, u, 3, 0), krzywa(K, u, 3, 1), krzywa(K, u, 3, 2)); for (let o = 0; o < 12; o++) h.f[o] = krzywa(K, u, 4, o); baza(h, h.qk); }
  RUCH[GE.n]?.(u, dt); GE.pit *= GE.m; GE.rol *= GE.m;
}
export const zajeta = (i) => GE.w > 0 && H[i].jest;
/** Dokłada gest do pozy dłoni i (0 lewa, 1 prawa; p, q w świecie). */
export function reka(i, p, q) { const h = H[i]; if (!(GE.w > 0) || !h.jest) return; baza(h, q1).premultiply(kq); p.lerp(t1.copy(h.p).applyQuaternion(kq).add(kp), GE.w); q.slerp(q1, GE.w); }
/** Dokłada gest do palców: c jak w palce() w gra.js. */
export function palce(i, c) { const h = H[i], w = GE.w; if (!(w > 0) || !h.jest) return; for (let f = 0; f < 4; f++) { c.m[f] = mix(c.m[f], h.f[f], w); c.p[f] = mix(c.p[f], h.f[4 + f], w); } c.t = mix(c.t, h.f[8], w); c.r = mix(c.r, h.f[9], w); c.wx += h.f[10] * w; c.wy += h.f[11] * w; }
// ---------------------------------------------------------------- kiedy który gest
const STOI = { chucha: 3, zaciera: 3, platek: 3, rekawiczka: 2, czapka: 2 }, IDZIE = { chucha: 2, zaciera: 1, rekawiczka: 1.5, czapka: 2 };
/** Zamówienie: gest poczeka najwyżej do s sekund na wolną chwilę. */
export const zamow = (n, o = {}, za = 0, s = 3) => { GE.kol = { n, o, za, s }; };
/** wolno: ręce nie robią nic ważnego; v: prędkość marszu; gora: stoi na szczycie; jedna: prawa niesie jabłuszko */
export function losuj(dt, wolno, v, gora, jedna) {
  if (!wolno) { if (GE.n && GE.n !== 'hura') przerwij(); GE.za = Math.max(GE.za, 2.5); if (GE.kol && (GE.kol.s -= dt) < 0) GE.kol = null; return; }
  const k = GE.kol; if (k) { k.za -= dt; if (k.za <= 0) { if (!(jedna && OBUR(k.n)) && !GE.n) { GE.kol = null; zacznij(k.n, k.o); GE.za = rr(8, 14); return; } if ((k.s -= dt) < 0) GE.kol = null; } }
  if (GE.n) return; GE.czek -= dt; if (GE.czek < 0) { GE.czek = .5; if (zasypane() > 5) { zacznij('oczy'); GE.za = rr(7, 13); return; } }
  GE.za -= dt * (v < .4 ? 1 : .55); if (GE.za > 0) return; const W = { ...(v < .4 ? STOI : IDZIE) }; if (gora && v < .4) W.zaciera *= 3; delete W[GE.ost]; let s = 0; for (const n in W) { if (jedna && OBUR(n)) delete W[n]; else s += W[n]; } let r = Math.random() * s; for (const n in W) if ((r -= W[n]) <= 0) { zacznij(n); break; } GE.za = rr(8, 17);
}
