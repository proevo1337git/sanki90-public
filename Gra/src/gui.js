// Interfejs: linia stoku z logo w pauzie i wyniku, sanki przy zaznaczonej pozycji, przebieg zjazdu w trakcie jazdy
import { wym } from './dotyk.js';
import { tl, lb } from './jezyk.js';
const $ = (q, e = document) => e.querySelector(q), NS = 'http://www.w3.org/2000/svg', lim = (v, a, b) => Math.min(b, Math.max(a, v));
// krzywa linii z logo w układzie 0..1: dwa odcinki Beziera
const K = [[0, 0], [.1757, .0193], [.28, .1678], [.4716, .4723], [.7059, .8449], [.7977, .9924], [1, 1]];
const pkt = (t) => { const s = t < .5 ? 0 : 3, u = lim(t * 2 - (s ? 1 : 0), 0, 1), v = 1 - u, b = (i) => v * v * v * K[s][i] + 3 * v * v * u * K[s + 1][i] + 3 * v * u * u * K[s + 2][i] + u * u * u * K[s + 3][i]; return [b(0), b(1)]; };
const ksztalt = new Map();
/** Prowadzi linię stoku nad treścią ekranu. */
export function uloz(z) {
  const t = 1;
  const [W, H] = wym(), l = $('.lewa', z), p = $('.pas', z), niski = H <= 520 && W > H, waski = W <= 860 && !niski; if (!l.offsetHeight) return; const gl = l.offsetTop - Math.min(40, H * .045), gp = p.offsetHeight ? p.offsetTop - 34 : H * .86;
  const y0 = gl * t - (1 - t) * 30, y1 = (niski ? (gp < gl + 40 ? Math.min(gp, gl) : gl + 40) : waski ? Math.min(gl + 50, gp) : gp + 34 < gl + 50 ? Math.min(gp, gl) : Math.max(gp, gl + 40)) * t - (1 - t) * 30, wyzej = y1 < y0 && !waski, x0 = niski ? W * .20 : waski ? W * .3 : wyzej ? p.offsetLeft - 78 - (y0 - y1) * 1.75 : l.offsetLeft + l.offsetWidth * .93, x1 = wyzej ? p.offsetLeft - 18 : niski ? W * .8 : waski ? W * .95 : Math.min(W * .74, x0 + (y1 - y0) * 1.75 + 60), P = K.map(([a, b]) => `${(x0 + a * (x1 - x0)).toFixed(1)} ${(y0 + b * (y1 - y0)).toFixed(1)}`);
  $('.kontur', z).setAttribute('d', `M-10 ${y0.toFixed(1)}H${x0.toFixed(1)}C${P.slice(1).join(' ')}H${W + 10}`); ksztalt.set(z.id, { x0, x1, y0, y1, W });
}
// punkt na krawędzi śniegu dla ułamka drogi 0..1 (najpierw stok, potem płasko)
const krawedz = (k, f) => { const konc = k.W - 90, x = k.x0 + 30 + f * (konc - k.x0 - 30); if (x >= k.x1) return [x, k.y1, 0]; const q = (x - k.x0) / (k.x1 - k.x0); let a = 0, b = 1; for (let i = 0; i < 18; i++) { const m = (a + b) / 2; pkt(m)[0] < q ? a = m : b = m; } const A = pkt(Math.max(0, a - .01)), B = pkt(Math.min(1, a + .01)), w = k.x1 - k.x0, h = k.y1 - k.y0; return [x, k.y0 + pkt(a)[1] * h, Math.atan2((B[1] - A[1]) * h, (B[0] - A[0]) * w) * 180 / Math.PI]; };
const el = (n, a, t) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (t) e.textContent = t; return e; };
let ost = null;
/** Sanki zjeżdżają po krawędzi zaspy na odległość wyniku; chorągiewka stoi tam, gdzie najlepszy wcześniejszy zjazd. */
export function przebieg(m, rek, f = 1) {
  ost = [m, rek, f]; const z = $('#wynik'), k = ksztalt.get('wynik'); if (!k) return; const skala = Math.max(45, m * 1.08, (rek || 0) * 1.08), G = $('#choragwie'), s = $('#slizg'); G.replaceChildren(); const fm = m / skala * f, [x, y, a] = krawedz(k, fm); s.setAttribute('transform', `translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${a.toFixed(1)}) translate(-58 -41)`);
  if (rek) { const [rx, ry] = krawedz(k, rek / skala); G.append(el('path', { class: 'chor', d: `M${rx} ${ry}v-76l28 12l-28 12` }), el('text', { class: 'napis', x: rx + 34, y: ry - 55 }, tl('rekord {0} m', lb(rek)))); }
  if (f === 1) { const blisko = rek && Math.abs(rek - m) / skala * (k.W - k.x0) < 230; G.append(el('text', { class: 'napis', x: x + (a > 12 ? 58 : 0), y: y - (blisko ? 100 : 52), 'text-anchor': a > 12 ? 'start' : 'middle' }, `${lb(m)} m`)); }
}
export function pokazMenu() { $('#menu').dataset.faza = 'gotowe'; }
export const schowajMenu = () => { const M = $('#menu'); M.classList.add('odjazd'); setTimeout(() => { M.hidden = true; }, 520); };
const tor = $('#licz .tor'), sanT = $('#licz .san'), L = tor.getTotalLength(); let bylo = '';
export function tabliczka(m, rek) {
  const k = Math.max(45, (rek || 0) * 1.12, m * 1.02), klucz = `${(rek || 0)}|${k.toFixed(1)}`; if (klucz !== bylo) { bylo = klucz; const G = $('#licz .rek'); G.replaceChildren(); if (rek) { const p = tor.getPointAtLength(L * rek / k); G.append(el('path', { d: `M${p.x} ${p.y}v-24l11 5l-11 5` })); } }
  const s = 24 + (L - 48) * m / k, p = tor.getPointAtLength(s), q = tor.getPointAtLength(s + 2); sanT.setAttribute('transform', `translate(${p.x} ${p.y}) rotate(${Math.atan2(q.y - p.y, q.x - p.x) * 180 / Math.PI}) translate(-24 -17)`);
}
export function suwak(i) { const f = () => { for (const [a, b] of [['--attr-min', i.min], ['--attr-max', i.max], ['--control-value', i.value]]) i.style.setProperty(a, b); }; f(); i.addEventListener('input', f); }
/** Po zmianie treści albo rozmiaru okna: linia stoku jeszcze raz, a na niej sanki. */
export const odswiez = () => { for (const id of ['pauza', 'wynik', 'rekordy', 'dzwieki']) { const z = document.getElementById(id); if (z.open) uloz(z); } if (ost && $('#wynik').open) przebieg(...ost); }; addEventListener('resize', odswiez);
// mysz i strzałki przesuwają zaznaczenie
for (const w of document.querySelectorAll('.wybor')) { const b = [...w.children]; w.addEventListener('pointerover', (e) => e.target.closest('button')?.focus()); w.addEventListener('keydown', (e) => { const k = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (k) { e.preventDefault(); b[(b.indexOf(document.activeElement) + k + b.length) % b.length].focus(); } }); }
