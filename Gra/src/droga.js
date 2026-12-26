import { M2 } from './mapa2.js';
// Osiedlowa droga: oś dla jadącego auta i współrzędne wzdłuż drogi dla brei w shaderze śniegu
// oś drogi (x, y na północ) co 6 m, z Osiedle/blender/teren.py; przy śmietniku tor odsunięty o 30 cm
const TOR = DRUGA ? M2.DROGA : [47.50,60.00,47.32,54.00,47.15,48.01,46.98,42.01,46.81,36.01,46.63,30.01,46.44,24.02,46.22,18.02,45.89,12.03,45.46,6.04,45.37,.05,45.35,-5.95,44.97,-11.94,44.70,-17.93,44.39,-23.93,43.92,-29.91,43.17,-35.86,42.06,-41.75,40.39,-47.51,37.99,-53.01,34.93,-58.16,31.25,-62.90,27.34,-67.45,23.05,-71.64,18.24,-75.22,13.23,-78.52,7.90,-81.27,2.28,-83.35,-3.50,-84.95,-9.31,-86.46,-15.19,-87.63,-21.13,-88.49,-27.10,-89.10,-33.08,-89.57,-39.07,-89.94,-45.06,-90.23,-51.06,-90.45,-57.05,-90.64,-63.05,-90.79,-69.05,-90.91,-75.05,-91.02,-81.05,-91.12,-87.05,-91.20,-93.05,-91.28,-99.05,-91.35,-105.05,-91.42,-111.05,-91.48,-117.05,-91.55,-123.05,-91.62];
const KR = 6, NT = TOR.length / 2, lim = (v, a, b) => Math.min(b, Math.max(a, v)), gl = (a, b, x) => { const t = lim((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
export const DL = (NT - 1) * KR;
/** Punkt osi (x, z) w odległości s od północnego początku */
export function tor(s) { s = lim(s / KR, 0, NT - 1.001); const i = s | 0, t = s - i, p = (k, o) => TOR[lim(k, 0, NT - 1) * 2 + o], c = (o) => { const a = p(i - 1, o), b = p(i, o), d = p(i + 1, o), e = p(i + 2, o); return .5 * (2 * b + (d - a) * t + (2 * a - 5 * b + 4 * d - e) * t * t + (3 * b - a - 3 * d + e) * t * t * t); }; return [c(0), -c(1)]; }
/** O tyle przesunięta jest współrzędna wzdłuż drogi na drugiej mapie */
export const WZDLUZ = 600;
/** Odcinek z parkingiem na drugiej mapie: od–do we współrzędnej wzdłuż drogi */
export const PARK = DRUGA ? [-45, 41].map((z) => { let s = 0; while (s < DL && tor(s)[1] < z) s += .5; return s - WZDLUZ; }) : [0, 0];
// ta sama oś co osDrogi() w shadery_gry.js
export const os = (y) => { const t = (y + 27) / 35; return 44.07135 + t * (2.99982 + t * (-3.72404 + t * (3.18545 + t * (-2.20206 + t * (1.57096 + t * (.41128 - .72356 * t)))))); };
/** Mapa n x n dla kafla m: [odległość od osi (dodatnia po prawej, patrząc na północ), miejsce wzdłuż drogi]. Przy styku z kaflem górki (y = ys) zgadza się z tym, co liczy shader. */
export function mapaDrogi(m, n, ys) {
  if (DRUGA) return mapaDrogi2(m, n);
  const o = new Float32Array(n * n * 2), st = m.s / n, P = [], sk0 = os(ys + .5) - os(ys - .5), x0 = os(ys), kw = 1 / Math.sqrt(1 + sk0 * sk0); let s0 = 0; while (-tor(s0)[1] > ys) s0 += .1; for (let s = s0 - 30; s <= DL; s += .5) { const [x, z] = tor(s); P.push([x, -z, ys - (s - s0)]); }
  for (let j = 0, i = 0; j < n; j++) for (let q = 0; q < n; q++, i += 2) {
    const x = m.x0 + (q + .5) * st, y = m.y0 + (j + .5) * st; o[i] = 99; o[i + 1] = ys; if (y > ys + 6) continue; let b = 1e9, k = 0; for (let e = 0; e < P.length; e++) { const d = (P[e][0] - x) ** 2 + (P[e][1] - y) ** 2; if (d < b) { b = d; k = e; } } if (b > 900) continue;
    k = lim(k, 1, P.length - 2); const A = P[k - 1], B = P[k + 1], L = Math.hypot(A[0] - B[0], A[1] - B[1]), dx = (A[0] - B[0]) / L, dy = (A[1] - B[1]) / L, u = x - P[k][0], v = y - P[k][1], w = gl(1, 11, ys - y); o[i] = (u * dy - v * dx) * w + (x - x0 - sk0 * (y - ys)) * kw * (1 - w); o[i + 1] = (P[k][2] + u * dx + v * dy) * w + y * (1 - w);
  } return o;
}
/** Druga mapa: droga biegnie zachodnią stroną, a parking leży po jej zachodniej stronie, więc odległość jest dodatnia na zachód; wzdłuż liczymy od południa, zawsze ujemnie (shader rysuje breję tylko dla liczb poniżej 6). */
function mapaDrogi2(m, n) {
  const o = new Float32Array(n * n * 2), st = m.s / n, P = []; for (let s = 0; s <= DL; s += .5) { const [x, z] = tor(s); P.push([x, -z, s - WZDLUZ]); }
  for (let j = 0, i = 0; j < n; j++) for (let q = 0; q < n; q++, i += 2) {
    const x = m.x0 + (q + .5) * st, y = m.y0 + (j + .5) * st; o[i] = 99; o[i + 1] = -99; if (x > -30) continue; let b = 1e9, k = 0; for (let e = 0; e < P.length; e++) { const d = (P[e][0] - x) ** 2 + (P[e][1] - y) ** 2; if (d < b) { b = d; k = e; } } if (b > 900) continue;
    k = lim(k, 1, P.length - 2); const A = P[k - 1], B = P[k + 1], L = Math.hypot(A[0] - B[0], A[1] - B[1]), dx = (B[0] - A[0]) / L, dy = (B[1] - A[1]) / L, u = x - P[k][0], v = y - P[k][1]; o[i] = u * dy - v * dx; o[i + 1] = P[k][2] + u * dx + v * dy;
  } return o;
}
