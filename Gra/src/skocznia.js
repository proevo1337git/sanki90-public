// Mała skocznia usypana przez dzieciaki na dole górki, tam gdzie sanki mają już pełny rozpęd. Zmienia siatkę wysokości terenu, więc sanki, buty i ślady widzą ją tak samo jak resztę śniegu.
import { M2 } from './mapa2.js';
export const SKO = DRUGA ? M2.SKO : { x: 17.55, z: 24.6, dx: -.12, dz: .9928, dl: 3.4, wys: .66, szer: .72, tor: 12.6 };   // próg, kierunek jazdy (jednostkowy), długość najazdu, wysokość progu, pół szerokości, początek toru najazdowego
/** Ile pól siatki ubicia śniegu przypada na metr kafla z górką */
export const GK = DRUGA ? 5 : 10;
const PS = SKO.szer - .72, gl = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
const ziarno = (i, j) => { const s = Math.sin(i * 127.1 + j * 311.7) * 43758.5453; return s - Math.floor(s); }, szum = (x, y) => { const i = Math.floor(x), j = Math.floor(y), u = gl(0, 1, x - i), v = gl(0, 1, y - j); return (ziarno(i, j) * (1 - u) + ziarno(i + 1, j) * u) * (1 - v) + (ziarno(i, j + 1) * (1 - u) + ziarno(i + 1, j + 1) * u) * v; };
// bryły, które stoczyły się pod czoło i boki: [a, b, promień, wysokość]
const BRYLY = Array.from({ length: 34 }, (_, i) => { const r = (k) => ziarno(i + 3, k), q = .07 + .09 * r(1) ** 2; if (i < 15) return [.34 + .55 * r(2) ** 1.6, (r(3) * 2 - 1) * (1.15 + PS), q, q * (.55 + .4 * r(4))]; const s = i % 2 ? 1 : -1; return [-2.1 * r(2) + .15, s * (1.10 + PS + .45 * r(3) ** 1.5), q, q * (.55 + .4 * r(4))]; });
// tor wyjeżdżony od płaskiego wierzchu do skoczni: płytka rynna z wałkami po bokach
const rynna = (a, b) => { const S = SKO; if (a < -S.tor || a > -1.6) return 0; const o = Math.abs(b + (szum(a * .5, 7) - .5) * .16), f = gl(-S.tor, -S.tor + 1.6, a) * (1 - gl(-2.9, -1.7, a)); return f * (.030 * Math.exp(-(((o - .56) / .13) ** 2)) * (.5 + szum(a * 3, b > 0 ? 3 : 8)) - .055 * (1 - gl(.30, .52, o))); };
/** Dosypany śnieg w punkcie: a wzdłuż jazdy (0 = próg), b w bok */
const dosyp = (a, b) => {
  const S = SKO; if (a < -S.dl - .1 || a > 1.4 || Math.abs(b) > 2.1 + PS) return 0;
  const s = b > 0 ? 3 : 8, k = Math.pow(gl2((a + S.dl) / S.dl), 2.7), br = Math.abs(b) + (szum(a * 1.9 + 9, s) - .5) * .20 + (szum(a * 5.2 + 2, s + 9) - .5) * .09, a0 = (szum(b * 2.6 + 4, 2) - .5) * .10;
  const czolo = 1 - gl(a0 - .01, a0 + .27 + .14 * szum(b * 3.1, 6), a), bok = 1 - gl(S.szer, S.szer + .14 + .36 * k, br), zew = gl(.30, .62, br);
  // wierzch wyjeżdżony i równy, brzegi z ręki: garby po łopacie, wałek nad bokiem
  let h = (S.wys * k + .040 * Math.exp(-(((br - S.szer + .07) / .12) ** 2)) * gl(-2.4, -.7, a) + ((szum(a * 3.6, b * 3.6 + 20) - .5) * .07 + (szum(a * 7.5, b * 7.5) - .5) * .035) * k * Math.max(zew, gl(.0, .1, a - a0))) * czolo * bok;
  for (const [x, y, r, w] of BRYLY) { const d = ((a - x) ** 2 + (b - y) ** 2) / (r * r); if (d < 5) h += w * Math.exp(-d * .9) * (1 - .8 * czolo * bok); }
  // płytkie doły po obu stronach, skąd brali śnieg
  h -= .085 * gl(-1.9, -1.45, a + .2 * szum(b * 3, 5)) * (1 - gl(-.55, -.15, a)) * gl(1.22 + PS, 1.42 + PS, br) * (1 - gl(1.62 + PS, 1.92 + PS, br)) * (.6 + .8 * szum(a * 4, b * 4 + 3)); return h;
};
const gl2 = (t) => Math.max(0, Math.min(1, t));
export function usyp(H) {
  const S = SKO, w = H.n + 1, st = H.s / H.n, k = 65535 / (H.hi - H.lo), i0 = Math.floor((S.x - 14 - H.x0) / st), j0 = Math.floor((-S.z - 14 - H.y0) / st);
  for (let j = j0; j < j0 + 28 / st; j++) for (let i = i0; i < i0 + 28 / st; i++) { const x = H.x0 + i * st - S.x, z = -(H.y0 + j * st) - S.z, a = x * S.dx + z * S.dz, b = -x * S.dz + z * S.dx; if (Math.abs(b) > 2.2 + PS) continue; const d = dosyp(a, b) + rynna(a, b); if (d) H.a[j * w + i] = Math.min(65535, Math.max(0, H.a[j * w + i] + d * k)); }
}

// Górka z modelu osiedla ma 2,75 m. Tu rośnie o połowę i rozlewa się na wschód, zachód i południe; od północy zostaje w miejscu, bo tam są ścieżka, latarnia i ławka. Wierzch jest płaski (plask: ułamek promienia), żeby było gdzie wziąć rozbieg.
// Dodawana jest tylko różnica między nową a starą bryłą, więc koleiny, ślady i grudy z modelu zostają.
const GORA = { x: 21.3, y: -14.5, rx: 12.6, ry: 10.6, h: 2.75, H: 4.12, zach: 1.30, wsch: 1.02, pld: 1.35, pln: .95, plask: .24 };
const kopa = (dx, dy, h, p = 0) => { const r = Math.hypot(dx, dy); if (r > 1.06) return 0; const q = r * (1 + .05 * Math.sin(3 * Math.atan2(dy * GORA.ry, dx * GORA.rx) + 1)); return q >= 1 ? 0 : h * (.5 + .5 * Math.cos(Math.PI * Math.max(0, (q - p) / (1 - p)))) ** .86; };
/** O ile wyżej jest teraz śnieg w punkcie (x, y na północ) */
export const przyrost = (x, y) => { const G = GORA, dx = x - G.x, dy = y - G.y; if (Math.abs(dx) > 18 || Math.abs(dy) > 16) return 0; return kopa(dx / G.rx / (dx < 0 ? G.zach : G.wsch), dy / G.ry / (dy < 0 ? G.pld : G.pln), G.H, G.plask) - kopa(dx / G.rx, dy / G.ry, G.h); };
/** Podnosi siatkę terenu (m: opis kafla, a: wysokości 0..65535); zakres wysokości rośnie razem z nią */
export function podnies(m, a) {
  const w = m.n + 1, st = m.s / m.n, hi = m.hi + GORA.H - GORA.h + .15, k0 = (m.hi - m.lo) / (hi - m.lo), k = 65535 / (hi - m.lo); m.hi = hi;
  for (let j = 0, i = 0; j < w; j++) for (let q = 0; q < w; q++, i++) a[i] = Math.max(0, Math.min(65535, Math.round(a[i] * k0 + przyrost(m.x0 + q * st, m.y0 + j * st) * k)));
}
/** To samo dla drobnych siatek rosnących na stoku (trawa, krzaki): z w górę, pozycje 0..65535 w pudełku lo..hi */
export function podniesDrobne(m, P) {
  const s = [0, 1, 2].map((o) => (m.hi[o] - m.lo[o]) / 65535), hi = m.hi[2] + GORA.H - GORA.h + .5, k = 65535 / (hi - m.lo[2]);
  for (let i = 0; i < P.length; i += 4) P[i + 2] = Math.max(0, Math.min(65535, Math.round((P[i + 2] * s[2] + przyrost(m.lo[0] + P[i] * s[0], m.lo[1] + P[i + 1] * s[1])) * k))); m.hi = [m.hi[0], m.hi[1], hi];
}
/** Śnieg w torze najazdowym jest ubity: u to siatka ubicia 10 cm (0..255), z której czyta fizyka sanek */
export function ubij(H, u) { const S = SKO; for (let a = -S.tor + .6; a < 0; a += .05) for (let b = -.4; b <= .4; b += .05) { const x = S.x + a * S.dx - b * S.dz, z = S.z + a * S.dz + b * S.dx, i = (x - H.x0) * GK | 0, j = (-z - H.y0) * GK | 0; u[j * 680 + i] = 190; } }
