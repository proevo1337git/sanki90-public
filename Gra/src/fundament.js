// Fundamenty: ściany bloków kończyły się na stałej wysokości, a śnieg obok bywa niżej, więc pod blokiem było widać szparę. Ściany schodzą teraz w głąb śniegu, a sam śnieg dosuwa się do ścian i wiatrołapów.
const OBRYSY = [];
/** Dokłada pod każdą pionową ścianą zaczynającą się nie wyżej niż doY pas w dół o gl_ metrów, w barwie jej dolnej krawędzi (ściana na całą wysokość wieżowca może zaczynać się do 1,6 m). p: rogi czworokątów, u: ich miejsca w teksturze */
export function podmuruj(p, u, doY, gl_) {
  const P = [], K = []; for (let i = 0, j = 0; i < p.length; i += 12, j += 8) {
    let y0 = 1e9, y1 = -1e9; for (let e = 0; e < 12; e += 3) { y0 = Math.min(y0, p[i + e + 1]); y1 = Math.max(y1, p[i + e + 1]); } if (y1 - y0 < .25 || y0 > (y1 - y0 > 10 ? 1.6 : doY)) continue;
    const d = [0, 1, 2, 3].filter((e) => p[i + e * 3 + 1] < y0 + .02); if (d.length !== 2) continue; const [a, b] = d; for (const [e, y] of [[a, 0], [b, 0], [b, gl_], [a, gl_]]) { P.push(p[i + e * 3], p[i + e * 3 + 1] - y, p[i + e * 3 + 2]); K.push(u[j + e * 2], u[j + e * 2 + 1]); }
  }
  if (!P.length) return [p, u, []]; const np = new p.constructor(p.length + P.length), nu = new u.constructor(u.length + K.length); np.set(p); np.set(P, p.length); nu.set(u); nu.set(K, u.length); return [np, nu, P];
}
/** Bloki z wypalonej sceny (M: opis, B: bufory): fundamenty i obrysy, do których zaspy() dosunie śnieg. */
export function fundamenty(M, B) {
  for (const m of Object.values(M.siatki)) if (m.typ === 'atlas') {
    const p = B[m.p]; let y0 = 1e9; for (let i = 1; i < p.length; i += 3) y0 = Math.min(y0, p[i]); const [np, nu, P] = podmuruj(p, B[m.u], y0 + .2, 1.6); B[m.p] = np; B[m.u] = nu; const o = { x0: 1e9, x1: -1e9, z0: 1e9, z1: -1e9, y: y0 }; for (let i = 0; i < P.length; i += 3) { o.x0 = Math.min(o.x0, P[i]); o.x1 = Math.max(o.x1, P[i]); o.z0 = Math.min(o.z0, P[i + 2]); o.z1 = Math.max(o.z1, P[i + 2]); }
    o.we = M.wejscia.filter(([x, , z]) => x > o.x0 - 3 && x < o.x1 + 3 && z > o.z0 - 3 && z < o.z1 + 3); OBRYSY.push(o);
  }
}
/** Śnieg przy blokach sięga ich podstawy i opada łagodnym stokiem, bez kopczyków; m: opis kafla, a: jego wysokości (zmieniane w miejscu). */
export function zaspy(m, a) {
  const w = m.n + 1, st = m.s / m.n, k = (m.hi - m.lo) / 65535, R = 8, G = .12; for (const o of OBRYSY) {
    const od = (v, p) => Math.max(0, Math.floor((v - R - p) / st)), dd = (v, p) => Math.min(m.n, Math.ceil((v + R - p) / st)); for (let j = od(-o.z1, m.y0); j <= dd(-o.z0, m.y0); j++) for (let i = od(o.x0, m.x0); i <= dd(o.x1, m.x0); i++) {
      const x = m.x0 + i * st, z = -m.y0 - j * st; let d = Math.hypot(Math.max(o.x0 - x, 0, x - o.x1), Math.max(o.z0 - z, 0, z - o.z1)) - .5; for (const [ex, , ez] of o.we) d = Math.min(d, Math.hypot(x - ex, z - ez) - 1.6); d = Math.max(0, d);
      const q = j * w + i, h = m.lo + a[q] * k, c = o.y + .05 - .17 * (Math.sqrt(d * d + 1.2) - Math.sqrt(1.2)), r = c - h; if (r <= -G || d > R - .5) continue; const t = Math.min(1, (r + G) / (2 * G)), n = r >= G ? c : h + r * t + G * t * (1 - t); a[q] = Math.max(0, Math.min(65535, Math.round((Math.max(h, n) - m.lo) / k)));
    }
  }
}
