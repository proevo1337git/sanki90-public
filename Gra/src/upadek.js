// Wywrotka oczami chłopca: szarpnięcie, lot, przeturlanie po śniegu, chwila leżenia i siad ze spojrzeniem na sanki.
// Tor głowy liczy prosta fizyka (grawitacja, odbicie, tarcie, przeszkody), obrót głowy i tułowia to klatki kluczowe spięte z lądowaniem.
import * as THREE from 'three';
import { kolizja } from './fizyka.js';
import { wys } from './scena.js';
import { lod, M2 } from './mapa2.js';
// upadek na lodzie: chłopiec sunie dalej na plecach, wolno się obracając, a stok jeszcze go ciągnie
export const zjezdza = (p, v, h) => { const l = lod(p.x, p.z), e = .4, s = 9.81 * h * (.35 + .65 * l); v.x -= (wys(p.x + e, p.z) - wys(p.x - e, p.z)) / (2 * e) * s; v.z -= (wys(p.x, p.z + e) - wys(p.x, p.z - e)) / (2 * e) * s; return 2.3 - 1.95 * l; };
// pieszy, który przewrócił się na lodzie, nie wstaje w połowie: rynna trzyma go pośrodku i zsuwa aż na śnieg pod górką, także tam, gdzie lód jest prawie płaski
const rynna = (u, h) => { const l = lod(u.p.x, u.p.z); if (l < .1) return; const c = M2.J.lod.x - u.p.x; u.v.x += (c * .9 - u.v.x * .8) * l * h; if (u.v.z < 2.4) u.v.z += 1.9 * l * h; };
const zjechal = (u, dt) => { const v = Math.hypot(u.v.x, u.v.z); u.stoi = v < .25 ? (u.stoi || 0) + dt : 0; return lod(u.p.x, u.p.z) < .1 ? v < .7 : u.stoi > 2.5; };
const lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, t) => a + (b - a) * t, gl = (t) => { t = lim(t); return t * t * (3 - 2 * t); }, V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion();
const MIEKKIE = ['zywoplot', 'krzak', 'kraniec'], OKO = new THREE.Vector3(0, .83, .34), LEZY = .19, SIEDZI = .57, kat = (a) => Math.atan2(Math.sin(a), Math.cos(a)), eu = new THREE.Euler(0, 0, 0, 'YXZ');
/** z: zdarzenie z fizyki (t, v, nx, nz), vx/vz: prędkość tuż przed uderzeniem, bok: -1/1, ruch: 0..1 (ustawienie „Drgania i rozmycie”) */
export function zacznij({ p, ry, rp, rl, q, z, vx, vz, bok, ruch, brz = 0 }) {
  const tw = !MIEKKIE.includes(z.t), v = Math.hypot(vx, vz), nx = z.nx, nz = z.nz, vn = vx * nx + vz * nz, tx = vx - nx * vn, tz = vz - nz * vn, c = Math.cos(ry), s = Math.sin(ry), b = bok * (tw ? 1.05 : .5), u = { t: 0, tw, bok, ruch, ry, rp, rl, p: p.clone(), q0: q.clone(), v: V(), lad: 0, tLad: 0, wst: 0, tw0: 0, kopn: 0, pelny: ruch > .5 && v > 5 ? 1 : 0, yaw: ry, pit: rp, roll: rl, yaw1: ry, qk: Q(), qt: Q(), nogi: V() }; u.qt.copy(q); u.qk.setFromEuler(eu.set(rp, ry, rl)); u.nogi.copy(OKO).applyQuaternion(q).negate().add(p);
  // z brzucha: tułów leży głową do przodu, nogi ciągną się z tyłu
  u.brz = brz; if (brz) { u.q0.multiply(new THREE.Quaternion().setFromEuler(eu.set(-1.45, 0, 0))); u.nogi.copy(OKO).applyQuaternion(u.q0).negate().add(p); }
  u.slizg = DRUGA && z.t === 'lod' ? 1 : 0; u.krec = 0; u.pieszo = z.pieszo || 0; if (u.pieszo) u.v.set(vx * .9 + b * c * .35, .30, vz * .9 - b * s * .35); else if (u.slizg) u.v.set(vx * .93 + b * c * .9, 1.0 + .05 * v, vz * .93 - b * s * .9); else if (tw) u.v.set(tx * .7 - nx * vn * .30 + b * c, 1.25 + .13 * v, tz * .7 - nz * vn * .30 - b * s); else u.v.set(vx * .50 + b * c, 1.2 + .12 * v, vz * .50 - b * s);
  return u;
}
/** Zwraca 'lad' w klatce pierwszego lądowania i 'siada', gdy zaczyna się podnosić. */
export function krok(u, dt, sx, sz) {
  let zd = null; u.t += dt; const n = Math.max(1, Math.ceil(dt / .008)), h = dt / n;
  for (let i = 0; i < n; i++) {
    if (u.t < .07) { u.p.addScaledVector(u.v, h * .15); continue; }                 // ciało jeszcze zapiera się o sanki
    const hL = mix(LEZY, SIEDZI, u.wst); if (!u.wst) u.v.y -= 9.81 * h; u.p.addScaledVector(u.v, h); const y = wys(u.p.x, u.p.z) + hL;
    if (u.wst) { u.p.y = y; u.v.y = 0; } else if (u.p.y < y) { u.p.y = y; if (!u.lad) { u.lad = 1; u.tLad = u.t; u.kopn = lim(-u.v.y / 3.5, .4, 1); zd = 'lad'; } u.v.y = u.v.y < -1.2 ? -u.v.y * .22 : 0; }
    if (u.pieszo && u.lad && !u.tw0) rynna(u, h); if (u.lad) { const f = Math.exp(-h * (u.slizg ? (u.pieszo && u.tw0 ? 4 : 0) + zjezdza(u.p, u.v, h) : u.tw ? 3.6 : 5)); u.v.x *= f; u.v.z *= f; }
    // leżąc i siadając, odsuwa się od przeszkody, żeby nie skończyć pod ławką
    if (u.lad && u.tw) { const o = kolizja(u.p.x, u.p.z, .62); if (o) { const d = Math.min(o.g, h * 1.1); u.p.x += o.nx * d; u.p.z += o.nz * d; } }
    const k = kolizja(u.p.x, u.p.z, .27); if (k) { u.p.x += k.nx * k.g; u.p.z += k.nz * k.g; const w = u.v.x * k.nx + u.v.z * k.nz; if (w < 0) { u.v.x -= k.nx * w * 1.2; u.v.z -= k.nz * w * 1.2; } }
  }
  if (u.slizg && u.lad && !u.tw0) { const w = Math.hypot(u.v.x, u.v.z); if (u.pieszo) { const c = kat(Math.atan2(-u.v.x, -u.v.z) + .28 * Math.sin(u.t * .55) * u.ruch - u.yaw), p = lim(Math.abs(c) > 2.6 ? u.bok * 1.5 : c * 1.3, -1.5, 1.5) * lim(w / 1.5) * lim((u.t - .8) / .8); u.wk = (u.wk || 0) + (p - (u.wk || 0)) * Math.min(1, dt * 2.2); u.krec += u.wk * dt; } else u.krec += u.bok * dt * Math.min(2.6, w * .30) * mix(.35, 1, u.ruch); }
  if (u.lad && !u.tw0 && u.t - u.tLad > .75 && u.t > 1.15 && !(u.slizg && (u.pieszo ? u.t < 2.5 || !zjechal(u, dt) : u.t < 9 && Math.hypot(u.v.x, u.v.z) > 1.1))) { u.tw0 = u.t; const d = u.pieszo ? 0 : kat(Math.atan2(-(sx - u.p.x), -(sz - u.p.z)) - u.yaw); u.yaw1 = u.yaw + lim(d, -1.9, 1.9); u.yawL = u.yaw; zd = 'siada'; }
  u.wst = u.tw0 ? gl((u.t - u.tw0) / .85) : 0; u.kopn *= Math.exp(-dt * 6);
  // głowa
  const r = u.ruch, bicz = u.t < .09 ? gl(u.t / .09) : Math.exp(-(u.t - .09) * 7), a = gl((u.t - .09) / (u.pelny ? .85 : .52)), w = u.wst, R = u.bok * (u.pieszo ? (.15 + .30 * r) * mix(1, .3, gl((u.t - 1.6) / 2.2)) : mix(.35, 1.28, r) + u.pelny * 6.2832), otrz = w > .75 ? Math.sin((u.t - u.tw0 - .7) * 17) * Math.exp(-(u.t - u.tw0 - .7) * 4.2) * .15 * r : 0;
  u.yaw = u.tw0 ? mix(u.yawL, u.yaw1, w) + otrz : u.ry + u.bok * .55 * a + u.krec; u.roll = mix(mix(u.rl, -R, a), -u.bok * u.pelny * 6.2832, w) - .10 * u.bok * Math.sin(w * Math.PI);
  u.pit = mix(mix(u.rp, u.tw ? .30 : -.80, a), u.tw ? .06 : -.42, gl((u.t - (u.tLad || 9)) / .35)); u.pit = mix(u.pit, -.33, w) - bicz * (u.tw ? .55 : .30) * mix(.4, 1, r) - u.kopn * .14 * r * Math.sin(u.t * 38) - Math.sin(w * Math.PI) * .22;
  eu.set(u.pit, u.yaw, u.roll); u.qk.setFromEuler(eu);
  // tułów: rusza z położenia na sankach, potem idzie za głową, w siadzie lekko odchylony
  eu.set(mix(u.tw ? .30 * a : -.55 * a, .20, w), u.yaw - otrz, u.roll); u.qt.setFromEuler(eu); if (u.t < .3) u.qt.slerpQuaternions(u.q0, u.qt.clone(), gl(u.t / .3)); u.nogi.copy(OKO); if (u.pieszo) { u.nogi.z -= .15 * a * (1 - w); u.nogi.y -= .05 * a * (1 - w); } u.nogi.applyQuaternion(u.qt).negate().add(u.p);
  return zd;
}
const A1 = V(), P1 = V(), qo = Q();
/** Kostka nogi s (1 prawa, -1 lewa) w układzie tułowia, po prawej stronie (x > 0): { a, but, bieg } */
export function noga(u, s) {
  const t = u.t, f = s > 0 ? 0 : 2.1, lot = gl((t - .08) / .25), l = u.lad ? gl((t - u.tLad) / .3) : 0, w = u.wst; u.brz ? A1.set(.12, -.36, .20) : A1.set(.118, .365, -.355);
  P1.set(.20, .50 + .11 * Math.sin(t * 10 + f), -.34 + .10 * Math.cos(t * 9 + f)); A1.lerp(P1, lot); P1.set(s * u.bok > 0 ? .10 : .20, s * u.bok > 0 ? .40 : .47, s * u.bok > 0 ? -.36 : -.24); A1.lerp(P1, l); P1.set(s > 0 ? .17 : .21, .40, s > 0 ? -.40 : -.36); A1.lerp(P1, w);
  // kostka nie wchodzi pod śnieg, a w siadzie pięty leżą na nim
  P1.copy(A1); P1.x *= s; P1.applyQuaternion(u.qt).add(u.nogi); const y = wys(P1.x, P1.z) + .115; if (P1.y < y || w > 0) { P1.y = P1.y < y ? y : mix(P1.y, y, w); P1.sub(u.nogi).applyQuaternion(qo.copy(u.qt).invert()); P1.x *= s; A1.copy(P1); }
  return { a: A1, but: mix(mix(.25 * lot, -.1, l), .62, w), obr: mix(0, s > 0 ? .30 : .42, w) };
}
