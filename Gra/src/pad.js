// Pad: podłączony do komputera działa od pierwszego wciśnięcia. Lewa gałka chodzi i skręca, prawa patrzy, a w menu gałka i krzyżak przesuwają zaznaczenie.
const H = document.documentElement, $ = (q, e = document) => e.querySelector(q), lim = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
// numery guzików w układzie standardowym (https://w3c.github.io/gamepad/#remapping); a jest zawsze na dole, b z prawej, x z lewej, y u góry
const N = { a: 0, b: 1, x: 2, y: 3, lb: 4, rb: 5, lt: 6, rt: 7, wstecz: 8, start: 9, l3: 10, gora: 12, dol: 13, lewo: 14, prawo: 15 };
const OBROT = 1250, POCHYL = 820;   // rozglądanie: piksele myszy na sekundę przy pełnym wychyleniu, dalej mnoży je czułość z pauzy
const p = { nr: -1, uzywany: false, x: 0, y: 0, m: 0, bieg: false, nogi: false, ham: false }, bylo = new Set(), wci = new Set(), zywe = new Set();
let A = null, kula = false, kierunek = '', powtorz = 0, ost = 0, klik = false, okno = null, otwarte = 0;

/** Czy gracz trzyma teraz pada w ręku, czyli czy pokazywać podpowiedzi z pada. */
export const naPadzie = () => p.uzywany;
/** Czy pad właśnie czymś rusza; gdy nie, sterują klawisze albo dotyk. */
export const padRusza = () => p.uzywany && (p.m > 0 || p.nogi || p.ham);
/** To samo co z klawiatury, tylko płynnie, jak wejscie() z dotyk.js. */
export const wejsciePada = (stan) => stan === 'zjazd' ? { x: p.x, y: p.nogi ? 1 : p.ham ? -1 : 0, b: false, m: 1 } : { x: p.x, y: p.y, b: p.bieg, m: p.m };

const zeruj = () => { Object.assign(p, { x: 0, y: 0, m: 0, bieg: false, nogi: false, ham: false }); kierunek = ''; if (kula) { kula = false; A.rzut(); } };
function tryb(t) { if (p.uzywany === t) return; p.uzywany = t; H.classList.toggle('pad', t); if (!t) zeruj(); }
/** Gałka: martwe pole w środku i przy krawędzi, kierunek bez zmian. */
function galka(g, i) {
  const o = [i, i + 1].map((k) => { const v = g.axes[k] || 0; if (Math.abs(v) < .3) zywe.add(k); return zywe.has(k) ? v : 0; });   // oś, która nigdy nie była w środku, to spust albo popsuta gałka
  const d = Math.hypot(...o), m = lim((d - .17) / .77); return m ? [o[0] / d * m, o[1] / d * m, m] : [0, 0, 0];
}
/** Pad, którego gracz używa: ostatni, na którym coś wcisnął. */
function wybierz() {
  const w = [...navigator.getGamepads()].filter((g) => g?.connected), n = w.find((g) => g.index !== p.nr && g.buttons.some((b) => b.pressed)); let g = w.find((q) => q.index === p.nr);
  if (n && !g?.buttons.some((b) => b.pressed)) {
    g = n; p.nr = g.index; zywe.clear(); bylo.clear(); g.buttons.forEach((b, i) => { if (b.pressed) bylo.add(i); });   // pierwsze wciśnięcie tylko budzi pada, niczego nie uruchamia
    H.dataset.pad = /054c|playstation|dualsense|dualshock|^wireless controller/i.test(g.id) ? 'ps' : /057e|nintendo|switch|joy-con/i.test(g.id) ? 'nin' : 'xb'; tryb(true);
  }
  return g;
}

// ---------------------------------------------------------------- menu i okna
const ekran = () => { const o = [...document.querySelectorAll('dialog[open]')], m = $('#menu'); return o.find((d) => d.id !== 'pauza') || o[0] || (!m.hidden && !m.classList.contains('odjazd') && m.dataset.faza === 'gotowe' ? m : null); };
const cele = (e) => [...e.querySelectorAll('button,input:not([type=text])')].filter((b) => !b.disabled && b.offsetWidth && getComputedStyle(b).visibility !== 'hidden');
const pierwszy = (e) => { const c = cele(e); return c.find((b) => b.id === 'graj' || b.autofocus) || c[0]; };
const zaznacz = (b) => { b?.focus({ focusVisible: true }); b?.scrollIntoView({ block: 'nearest' }); };
/** Najbliższa pozycja w danym kierunku; liczy się najpierw to, co leży na wprost. */
function przesun(e, kx, ky) {
  const z = document.activeElement; if (z === e || !e.contains(z) || z === document.body) return zaznacz(pierwszy(e));
  if (kx && z.type === 'range') { for (let i = 0; i < 2; i++) kx > 0 ? z.stepUp() : z.stepDown(); for (const n of ['input', 'change']) z.dispatchEvent(new Event(n, { bubbles: true })); return; }
  const r = z.getBoundingClientRect(); let naj = null, ile = 1e9;
  for (const b of cele(e)) {
    if (b === z) continue; const q = b.getBoundingClientRect(), dx = (q.left + q.right - r.left - r.right) / 2, dy = (q.top + q.bottom - r.top - r.bottom) / 2, wx = Math.max(0, q.left - r.right, r.left - q.right), wy = Math.max(0, q.top - r.bottom, r.top - q.bottom);
    if (kx ? kx * (kx > 0 ? q.left - r.left : q.right - r.right) < 8 || (!wx && wy) : ky * dy < 8 || (!wy && wx)) continue;
    const k = kx ? wx + wy * 3 + Math.abs(dy) * .3 : wy + wx * 3 + Math.abs(q.left - r.left) * .1; if (k < ile) { ile = k; naj = b; }
  }
  if (naj) zaznacz(naj);
}
const WROC = { pauza: 'graj', wynik: 'wstan', znajdka: 'kieszen' };
function wMenu(e, dt, nowy, lx, ly, px, py) {
  const f = document.activeElement; if (f === e || !e.contains(f)) zaznacz(pierwszy(e));   // na padzie zawsze coś jest zaznaczone
  const s = Math.abs(lx) > Math.abs(ly), k = wci.has(N.gora) ? 'g' : wci.has(N.dol) ? 'd' : wci.has(N.lewo) ? 'l' : wci.has(N.prawo) ? 'p' : Math.hypot(lx, ly) < .5 ? '' : s ? (lx > 0 ? 'p' : 'l') : ly > 0 ? 'd' : 'g';
  if (k !== kierunek) { kierunek = k; powtorz = .38; if (k) przesun(e, k === 'p' ? 1 : k === 'l' ? -1 : 0, k === 'd' ? 1 : k === 'g' ? -1 : 0); }
  else if (k && (powtorz -= dt) < 0) { powtorz = .11; przesun(e, k === 'p' ? 1 : k === 'l' ? -1 : 0, k === 'd' ? 1 : k === 'g' ? -1 : 0); }
  if (px || py) { if (e.id === 'znajdka') e.dispatchEvent(new WheelEvent('wheel', { deltaX: px * dt * 1500, deltaY: py * dt * 1500 })); else if (e.id === 'rekordy') $('#r-lista').scrollTop += py * dt * 900; }
  const dalej = H.dataset.pad === 'nin' ? N.b : N.a, wroc = H.dataset.pad === 'nin' ? N.a : N.b;   // na padzie Nintendo A jest z prawej
  if (nowy(dalej)) { const z = document.activeElement; if (z !== e && e.contains(z) && z.matches('button,input:not([type=text])')) z.click(); else zaznacz(pierwszy(e)); }
  else if (nowy(wroc) || (nowy(N.start) && e.id === 'pauza')) $(`button[value=${WROC[e.id] || 'wroc'}]`, e)?.click(); else if (nowy(N.start) && e.id === 'menu') $('#graj').click();
}

// ---------------------------------------------------------------- gra
function wGrze(dt, nowy, lx, ly, lm, px, py) {
  const kx = (wci.has(N.prawo) ? 1 : 0) - (wci.has(N.lewo) ? 1 : 0), ky = (wci.has(N.dol) ? 1 : 0) - (wci.has(N.gora) ? 1 : 0), krz = kx || ky;
  p.x = krz ? kx : lx; p.y = -(krz ? ky : ly) || 0; p.m = krz ? 1 : lm; p.nogi = wci.has(N.a) || wci.has(N.rt); p.ham = wci.has(N.b) || wci.has(N.lt);
  if (nowy(N.l3)) p.pstryk = true; if (p.m < .3) p.pstryk = false; p.bieg = wci.has(N.lt) || wci.has(N.lb) || !!p.pstryk;
  if (px || py) A.patrz(px * Math.abs(px) ** .6 * OBROT * dt, py * Math.abs(py) ** .6 * POCHYL * dt);
  if (nowy(N.start)) return A.pauza(); if (nowy(N.a)) A.skok(); if (nowy(N.x)) A.brzuch(); if (nowy(N.y)) A.orzel(); if (nowy(N.b)) A.pies();
  if (nowy(N.rt)) { kula = true; A.kula(); } if (nowy(N.wstecz)) dispatchEvent(new KeyboardEvent('keydown', { code: 'KeyK' }));
}

function klatka(t) {
  requestAnimationFrame(klatka); const dt = Math.min(.05, (t - ost) / 1000); ost = t; let g; try { g = wybierz(); } catch { return; }
  if (!g) { if (p.nr >= 0) { p.nr = -1; const gral = p.uzywany; tryb(false); if (gral && A.gra()) A.pauza(); } return; }   // pad odłączony albo rozładowany w trakcie gry: pauza
  if (!document.hasFocus()) { zeruj(); bylo.clear(); g.buttons.forEach((b, i) => { if (b.pressed) bylo.add(i); }); return; }
  wci.clear(); g.buttons.forEach((b, i) => { if (b.value > (bylo.has(i) ? .25 : .45) || (b.pressed && i !== N.lt && i !== N.rt)) wci.add(i); });
  const nowy = (i) => wci.has(i) && !bylo.has(i), [lx, ly, lm] = galka(g, 0), [px, py, pm] = g.mapping === 'standard' || g.axes.length === 4 ? galka(g, 2) : [0, 0, 0];
  if (lm > .3 || pm > .3 || [...wci].some(nowy)) tryb(true);
  if (kula && !wci.has(N.rt)) { kula = false; A.rzut(); }
  H.classList.toggle('kliknal', navigator.userActivation?.hasBeenActive ?? klik);   // przeglądarka może nie uznać pada za gest gracza, wtedy dźwięk czeka na kliknięcie
  // wynik czeka chwilę na guziki: gracz mógł jeszcze odpychać się albo hamować
  if (p.uzywany) { if (A.gra()) { kierunek = ''; okno = null; wGrze(dt, nowy, lx, ly, lm, px, py); } else { Object.assign(p, { x: 0, y: 0, m: 0, bieg: false, nogi: false, ham: false }); const e = ekran(); if (e !== okno) { okno = e; otwarte = t; } if (e && !(e.id === 'wynik' && t - otwarte < 700)) wMenu(e, dt, nowy, lx, ly, px, py); } }
  bylo.clear(); for (const i of wci) bylo.add(i);
}
/** a: te same czynności, które dostaje sterowanie dotykiem. */
export function sterujPadem(a) {
  if (!navigator.getGamepads) return; A = a; requestAnimationFrame(klatka);
  // ruch myszy, klawisz albo dotknięcie oddają podpowiedzi klawiaturze; zdarzenia z tego pliku nie są isTrusted
  for (const n of ['keydown', 'pointerdown']) addEventListener(n, (e) => { if (e.isTrusted) { klik = true; tryb(false); } }, true); addEventListener('mousemove', (e) => { if (e.isTrusted && Math.abs(e.movementX) + Math.abs(e.movementY) > 4) tryb(false); }, true);
}
const G = (g) => `<kbd class="g-${g}"></kbd>`;   // nazwę guzika wstawia styl, zależnie od pada (szablon.html)
const POD = {
  '<kbd>Spacja</kbd> siadasz na jabłuszku': `${G('a')} siadasz na jabłuszku`, '<kbd>Spacja</kbd> siadasz na nartosankach': `${G('a')} siadasz na nartosankach`, '<kbd>Spacja</kbd> siadasz, <kbd>E</kbd> na brzuch': `${G('a')} siadasz, ${G('x')} na brzuch`,
  '<kbd>Shift</kbd> + <kbd>W</kbd> rozbieg, <kbd>Spacja</kbd> wskok': `${G('lt')} rozbieg, ${G('a')} wskok`, '<kbd>Shift</kbd> + <kbd>W</kbd> rozbieg, <kbd>Spacja</kbd> albo <kbd>E</kbd> wskok': `${G('lt')} rozbieg, ${G('a')} albo ${G('x')} wskok`,
  'Wejdź na górkę. <kbd>WASD</kbd> i mysz': 'Wejdź na górkę. Lewa gałka idzie, prawa patrzy', 'Zadyszka. Puść Shift i złap oddech.': 'Zadyszka. Zwolnij i złap oddech.',
  '<kbd>G</kbd> głaszczesz psa': `${G('b')} głaszczesz psa`, '<kbd>G</kbd> inna pieszczota, <kbd>W</kbd> wstajesz': `${G('b')} inna pieszczota, ${G('a')} wstajesz`, 'Lewy przycisk myszy albo <kbd>F</kbd>: śnieżka': `Przytrzymaj ${G('rt')} i puść: śnieżka`, '<kbd>Q</kbd> orzełek na śniegu': `${G('y')} orzełek na śniegu`,
  '<kbd>W</kbd> odpychaj się nogami': `${G('a')} odpychaj się nogami`, '<kbd>W</kbd> odpychaj się piętami': `${G('a')} odpychaj się piętami`, '<kbd>W</kbd> odpychaj się rękami': `${G('a')} odpychaj się rękami`, '<kbd>A</kbd> i <kbd>D</kbd> skręcaj, <kbd>S</kbd> hamuj butami': `Lewą gałką skręcaj, ${G('b')} hamuj butami`, '<kbd>A</kbd> i <kbd>D</kbd> skręcaj, <kbd>S</kbd> hamuj nogami': `Lewą gałką skręcaj, ${G('b')} hamuj nogami`,
};
export const podpowiedzPada = (t) => POD[t] ?? t;
