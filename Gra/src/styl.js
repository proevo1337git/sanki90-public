// Punkty za styl: skok, przejazd o włos od przeszkody i zjazd na brzuchu.
import { KOLA, PUDLA } from './fizyka.js';
import { tl, lb } from './jezyk.js';
const lim = (v, a, b) => Math.min(b, Math.max(a, v)), do10 = (v) => Math.round(v / 10) * 10;
const LICZY = new Set(['drzewo', 'slup', 'trzepak', 'lawka', 'auto', 'jadace']), BLISKO = .45;
const s = { bal: 0, skok: 0, wlos: 0, ile: 0, naj: 0, brz: 0, byly: new Set(), blisko: new Map() };
export const zacznij = (brz) => { s.bal = s.skok = s.wlos = s.ile = s.naj = 0; s.brz = brz; s.byly.clear(); s.blisko.clear(); };
const luz = (k, x, z) => { const dx = x - k.x, dz = z - k.z; if (k.r !== undefined) return Math.hypot(dx, dz) - k.r; const u = dx * k.c + dz * k.s, v = -dx * k.s + dz * k.c; return Math.hypot(Math.max(0, Math.abs(u) - k.hx), Math.max(0, Math.abs(v) - k.hz)); };
/** Raz na klatkę zjazdu. Zwraca napis, gdy coś właśnie zapunktowało. */
export function krok(dt, S) {
  let w = null; if (S.skok?.t > .25 && S.skok.m > .5) { const p = do10(S.skok.m * 45); s.skok += p; s.naj = Math.max(s.naj, S.skok.m); w = tl('Skok {0} m  +{1}', lb(S.skok.m), p); }
  const v = S.v, x = S.x - Math.sin(S.kurs) * .16, z = S.z - Math.cos(S.kurs) * .16;
  for (const l of [KOLA, PUDLA]) for (const k of l) {
    if (!LICZY.has(k.t) || s.byly.has(k) || Math.abs(k.x - x) > 5 || Math.abs(k.z - z) > 5) continue; const d = Math.max(0, luz(k, x, z) - .22), m = s.blisko.get(k); if (d < BLISKO && v > 3) { if (!m || d < m.d) s.blisko.set(k, { d, v }); continue; }
    // liczy się dopiero, gdy sanki bezpiecznie miną przeszkodę
    if (m && d > BLISKO + .35) { s.blisko.delete(k); for (const q of l) if (q.t === k.t && Math.hypot(q.x - k.x, q.z - k.z) < 4) s.byly.add(q); const p = do10((40 + 90 * (1 - m.d / BLISKO)) * lim(m.v / 6, .6, 1.4)); s.wlos += p; s.ile++; w = tl('O włos!  +{0}', p); }
  }
  return w;
}
/** Rozbity bałwan: tyle, ile mniej więcej zabiera wytracona prędkość. */
export const balwan = () => { s.bal = 250; return tl('Bałwan rozbity!  +{0}', s.bal); };
/** b: punkty za metry i prędkość. */
export function koniec(b) { const br = s.brz ? do10(b * .2) : 0, o = []; if (s.skok) o.push(tl('skok {0} m +{1}', lb(s.naj), s.skok)); if (s.bal) o.push(tl('bałwan +{0}', s.bal)); if (s.ile) o.push(tl('o włos{0} +{1}', s.ile > 1 ? ' ×' + s.ile : '', s.wlos)); if (br) o.push(tl('na brzuchu +{0}', br)); const t = o.join(', '); return { razem: s.bal + s.skok + s.wlos + br, opis: t && t[0].toUpperCase() + t.slice(1) }; }
