// Telefon i tablet: ekran zawsze w poziomie, gałka pod lewym kciukiem, rozglądanie prawym, przyciski z prawej. Tędy wchodzi do gry także pad (pad.js).
import { naPadzie, padRusza, wejsciePada, sterujPadem, podpowiedzPada } from './pad.js';
const qs = new URLSearchParams(location.search), $ = (q) => document.querySelector(q), H = document.documentElement;
export const DOTYK = qs.has('dotyk') || matchMedia('(pointer:coarse)').matches;
// telefon trzymany pionowo: cała strona leży obrócona o 90 stopni (iPhone nie pozwala stronie zablokować obrotu)
export const obrocony = () => DOTYK && innerHeight > innerWidth;
export const wym = () => obrocony() ? [innerHeight, innerWidth] : [innerWidth, innerHeight];
/** Położenie dotknięcia w układzie strony, także obróconej. */
export const lok = (e) => obrocony() ? [e.clientY, innerWidth - e.clientX] : [e.clientX, e.clientY];
const uklad = () => H.classList.toggle('obrot', obrocony()); H.classList.toggle('dotyk', DOTYK);
if (DOTYK) { uklad(); addEventListener('resize', uklad); for (const t of [120, 450]) screen.orientation?.addEventListener?.('change', () => setTimeout(() => dispatchEvent(new Event('resize')), t)); }
/** Pełny ekran i blokada poziomu tam, gdzie przeglądarka na to pozwala (Android). Wołać z dotknięcia. */
export async function poziom() { if (!DOTYK) return; try { if (!document.fullscreenElement) await H.requestFullscreen?.({ navigationUI: 'hide' }); await screen.orientation?.lock?.('landscape'); } catch { /* zostaje obrócona strona */ } }

const R = 56, s = { x: 0, y: 0, m: 0, bieg: false, nogi: false, ham: false }; let gal = null, pat = null;
const krz = (v) => Math.sign(v) * Math.max(0, Math.abs(v) - .10) / .90;
/** Czy zamiast klawiszy steruje teraz gałka: na ekranie albo na padzie. */
export const analog = () => DOTYK || padRusza();
/** To samo co z klawiatury, tylko płynnie: x, y, bieg oraz m, czyli jak mocno wychylona jest gałka. */
export const wejscie = (stan) => padRusza() ? wejsciePada(stan) : stan === 'zjazd' ? { x: krz(s.x), y: s.nogi ? 1 : s.ham ? -1 : 0, b: false, m: 1 } : { x: s.m > .12 ? s.x : 0, y: s.m > .12 ? -s.y : 0, b: s.bieg, m: Math.min(1, s.m * 1.25) };
export function pusc() { gal = pat = null; Object.assign(s, { x: 0, y: 0, m: 0, bieg: false, nogi: false, ham: false }); const G = $('#galka'); G.classList.remove('jest', 'bieg'); G.style.cssText = ''; for (const b of document.querySelectorAll('#dotyk .wcis')) b.classList.remove('wcis'); }
export function sterujDotykiem({ canvas, patrz, skok, brzuch, orzel, kula, pies, rzut, pauza, gra }) {
  sterujPadem({ patrz, skok, brzuch, orzel, kula, pies, rzut, pauza, gra }); if (!DOTYK) return; const G = $('#galka'), K = G.firstElementChild;
  canvas.addEventListener('pointerdown', (e) => { if (!gra()) return; e.preventDefault(); const [x, y] = lok(e), [W, h] = wym(); if (x < W * .44 && !gal) { const cx = Math.max(R + 14, x), cy = Math.min(h - R - 14, Math.max(R + 14, y)); gal = { id: e.pointerId, cx, cy }; G.style.left = cx + 'px'; G.style.top = cy + 'px'; G.style.bottom = 'auto'; G.classList.add('jest'); ruch(x, y); } else if (!pat) pat = { id: e.pointerId, x, y }; });
  const ruch = (x, y) => { let dx = x - gal.cx, dy = y - gal.cy; const d = Math.hypot(dx, dy), q = d / R; s.m = Math.min(1, q); s.x = dx / Math.max(d, R); s.y = dy / Math.max(d, R); s.bieg = q > (s.bieg ? 1.05 : 1.30) && dy < 0; const k = Math.min(1, R * (s.bieg ? 1.28 : 1) / Math.max(d, 1)); K.style.transform = `translate(${(dx * k).toFixed(1)}px,${(dy * k).toFixed(1)}px)`; G.classList.toggle('bieg', s.bieg); };
  addEventListener('pointermove', (e) => { if (gal?.id === e.pointerId) ruch(...lok(e)); else if (pat?.id === e.pointerId) { const [x, y] = lok(e); patrz((x - pat.x) * 2.1, (y - pat.y) * 1.7); pat.x = x; pat.y = y; } });
  const koniec = (e) => { if (gal?.id === e.pointerId) { gal = null; s.x = s.y = s.m = 0; s.bieg = false; G.classList.remove('jest', 'bieg'); G.style.cssText = K.style.cssText = ''; } if (pat?.id === e.pointerId) pat = null; }; addEventListener('pointerup', koniec); addEventListener('pointercancel', koniec);
  const guz = (id, a, b) => { const o = $(id); o.addEventListener('pointerdown', (e) => { e.preventDefault(); o.setPointerCapture?.(e.pointerId); o.classList.add('wcis'); a(); }); for (const n of ['pointerup', 'pointercancel', 'lostpointercapture']) o.addEventListener(n, () => { o.classList.remove('wcis'); b?.(); }); };
  guz('#d-skok', skok); guz('#d-brzuch', brzuch); guz('#d-orzel', orzel); guz('#d-pies', pies); guz('#d-kula', kula, rzut); guz('#d-nogi', () => { s.nogi = true; }, () => { s.nogi = false; }); guz('#d-ham', () => { s.ham = true; }, () => { s.ham = false; }); $('#d-pauza').addEventListener('click', pauza); addEventListener('contextmenu', (e) => e.preventDefault());
}
const POD = { '<kbd>Spacja</kbd> siadasz na jabłuszku': 'Teraz wskocz na jabłuszko', '<kbd>Spacja</kbd> siadasz na nartosankach': 'Teraz wskocz na nartosanki', '<kbd>Shift</kbd> + <kbd>W</kbd> rozbieg, <kbd>Spacja</kbd> wskok': 'Pchnij gałkę poza okrąg, rozpędź się i wskocz', '<kbd>G</kbd> głaszczesz psa': 'Dotknij kółka z psem i pogłaszcz go', '<kbd>G</kbd> inna pieszczota, <kbd>W</kbd> wstajesz': 'Dotknij ponownie: inna pieszczota', 'Lewy przycisk myszy albo <kbd>F</kbd>: śnieżka': 'Przytrzymaj kółko z kulką i puść: śnieżka', '<kbd>Q</kbd> orzełek na śniegu': 'Połóż się i zrób orzełka', 'Zadyszka. Puść Shift i złap oddech.': 'Zadyszka. Zwolnij i złap oddech.', '<kbd>Spacja</kbd> siadasz, <kbd>E</kbd> na brzuch': 'Teraz wskocz, na siedząco albo na brzuch', '<kbd>Shift</kbd> + <kbd>W</kbd> rozbieg, <kbd>Spacja</kbd> albo <kbd>E</kbd> wskok': 'Pchnij gałkę poza okrąg, rozpędź się i wskocz', 'Wejdź na górkę. <kbd>WASD</kbd> i mysz': 'Wejdź na górkę. Lewy kciuk idzie, prawy patrzy', '<kbd>W</kbd> odpychaj się nogami': 'Odpychaj się nogami', '<kbd>W</kbd> odpychaj się piętami': 'Odpychaj się piętami', '<kbd>W</kbd> odpychaj się rękami': 'Odpychaj się rękami', '<kbd>A</kbd> i <kbd>D</kbd> skręcaj, <kbd>S</kbd> hamuj butami': 'Lewym kciukiem skręcasz', '<kbd>A</kbd> i <kbd>D</kbd> skręcaj, <kbd>S</kbd> hamuj nogami': 'Lewym kciukiem skręcasz' };
export const podpowiedz = (p) => naPadzie() ? podpowiedzPada(p) : DOTYK ? POD[p] ?? p : p;
