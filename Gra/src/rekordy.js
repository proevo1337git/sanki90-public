// Wspólne rekordy: nick, wysyłanie wyników i lista ze strony (API w ../../Serwer/rekordy.py). Gdy gra leży na dysku albo serwer milczy, zostają same rekordy z tej przeglądarki.
import { uloz, odswiez } from './gui.js';
import { DOTYK } from './dotyk.js';
import { pobierz } from './duchy.js';
import { tl, lb, przyZmianie } from './jezyk.js';
const $ = (q) => document.querySelector(q), ADRES = /^https?:$/.test(location.protocol) ? new URL('api/rekordy', location.href.split(/[?#]/)[0]).href : null;
// zapis: nick, id (losowy klucz gracza, zna go tylko ta przeglądarka i serwer), wys: najlepszy wysłany wynik, czeka: lepszy, jeszcze niewysłany, trP: najlepszy wynik wysłany z trasą dla ducha, pomin: gracz nie chce podawać nicka
let zapis, zapisz, stan = null, wTrakcie = null, wszyscy = false, moje = null;
const ustaw = (o) => { Object.assign(zapis, o); zapisz(); };
const BLEDY = { nick: 'Od 2 do 16 znaków: litery, cyfry, odstęp, kropka, myślnik.', brzydki: 'Bez brzydkich słów. Wybierz inny nick.', zajety: 'Ten nick jest już zajęty.', 'za-czesto': 'Za dużo zgłoszeń. Spróbuj za chwilę.', siec: 'Nie udało się połączyć. Spróbuj jeszcze raz.' };

async function pytaj(tresc) {
  if (!ADRES) return { blad: 'siec' };
  try {
    const r = await fetch(ADRES, { cache: 'no-store', signal: AbortSignal.timeout(8000), ...(tresc ? { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(tresc) } : zapis.id && { headers: { 'X-Gracz': zapis.id } }) }), d = await r.json();
    if (r.ok && Array.isArray(d.lista)) { stan = d; pokaz(); return d; }
    return { blad: BLEDY[d.blad] || d.blad === 'wynik' ? d.blad : 'siec' };
  } catch { return { blad: 'siec' }; }
}
/** Wysyła nick i czekający wynik. Zwraca null albo powód odmowy. */
async function wyslij(nick) {
  while (wTrakcie) await wTrakcie; if (!zapis.id) ustaw({ id: [...crypto.getRandomValues(new Uint8Array(16))].map((b) => b.toString(16).padStart(2, '0')).join('') });
  const c = zapis.czeka, praca = pytaj({ id: zapis.id, nick, ...(c && { m: c.m, k: c.k, s: c.s, ...(c.t && { t: c.t }) }) }); wTrakcie = praca; const o = await praca; wTrakcie = null;
  // wynik odrzucony na dobre nie może blokować następnych
  if (o.blad === 'wynik') { if (zapis.czeka === c) ustaw({ czeka: null }); return c ? wyslij(nick) : 'siec'; } if (o.blad) { if (o.blad === 'brzydki' && nick === zapis.nick) { ustaw({ nick: '' }); wszyscy = false; pokaz(); $('#w-info').textContent = tl(BLEDY.brzydki); } return o.blad; }   // zapisany nick przestał przechodzić: gra pyta o nowy
  ustaw({ nick: o.ja?.n || nick, pomin: false, ...(c && { wys: Math.max(zapis.wys || 0, c.p), ...(c.t && { trP: Math.max(zapis.trP || 0, c.p) }), ...(zapis.czeka === c && { czeka: null }) }) }); pokaz(); pobierz(); return null;
}

// ---------------------------------------------------------------- listy
const wiersz = (kl, ...cz) => { const l = document.createElement('li'); if (kl) l.className = 'moj'; for (const [t, s] of cz) { const e = document.createElement(t); e.textContent = s; l.append(e); } return l; };
const opis = (r) => `${lb(r.m)} m × ${r.k} km/h${r.s ? ` + ${r.s}` : ''}`, miejsce = () => stan?.ja ? tl('{0}. miejsce na {1}', stan.ja.miejsce, stan.ile) : '';
function naRywala(s, n) {                                       // nick z nagraną trasą jest przyciskiem: wybiera ducha, a drugi raz oddaje wybór grze
  const b = document.createElement('button'); b.type = 'button'; b.textContent = n; b.setAttribute('aria-pressed', zapis.rywal === n); b.addEventListener('click', () => { ustaw({ rywal: zapis.rywal === n ? '' : n }); pokaz(); [...document.querySelectorAll('#r-lista button')].find((q) => q.textContent === n)?.focus(); pobierz(); }); s.replaceChildren(b);
}
function pokaz() {
  const jest = !!stan, W = $('#wynik'), pyta = jest && !zapis.nick && !zapis.pomin && !!zapis.czeka, ws = jest && wszyscy;
  document.documentElement.classList.toggle('wspolne', jest); W.classList.toggle('pyta', pyta); $('#w-moje').setAttribute('aria-pressed', !ws); $('#w-wsz').setAttribute('aria-pressed', ws); $('#w-msc').textContent = ws ? miejsce() : '';
  $('#w-lista').replaceChildren(...(ws ? [...stan.lista.slice(0, 5).map((r, i) => wiersz(r.ja, ['b', r.p], ['span', `${i + 1}. ${r.n}`])), ...(stan.ja?.miejsce > 5 ? [wiersz(1, ['b', stan.ja.p], ['span', `${stan.ja.miejsce}. ${stan.ja.n}`])] : [])] : zapis.rek.map((r) => wiersz(r === moje, ['b', r.p], ['span', opis(r)]))));
  if (jest) {
    $('#r-lista').replaceChildren(...stan.lista.map((r, i) => { const l = wiersz(r.ja, ['i', i + 1 + '.'], ['span', r.n], ['b', r.p], ['small', opis(r)]); if (r.d && !r.ja) naRywala(l.children[1], r.n); return l; }));
    $('#r-duch').textContent = zapis.bezDuchow || !stan.lista.some((r) => r.d && !r.ja) ? '' : zapis.rywal ? tl('Ścigasz się z: {0}', zapis.rywal) : tl('Wybierz podkreślony nick, a jego duch pojedzie z tobą.');
    $('#r-msc').textContent = stan.ja ? `${miejsce()}, ${stan.ja.p} ${tl('pkt')}` : stan.ile ? '' : tl('Jeszcze nikogo tu nie ma. Zjedź pierwszy.');
  }
  if (document.activeElement !== $('#p-nick')) $('#p-nick').value = zapis.nick || '';
  odswiez();
}
/** Nowy wynik na ekranie: w to p, m, k, s bez zaokrągleń, moj to jego wpis w lokalnej liście. */
export function poZjezdzie(w, moj, t) {
  moje = moj; if (w.p > 0 && w.p > Math.max((t ? zapis.trP : zapis.wys) || 0, zapis.czeka?.p || 0)) ustaw({ czeka: { m: w.m, k: w.k, s: w.s, p: w.p, ...(t && { t }) } });   // pierwszy nagrany zjazd idzie na serwer, nawet gdy jest słabszy od rekordu
  wszyscy = !!zapis.nick; pokaz(); if (zapis.nick && zapis.czeka) wyslij(zapis.nick).then((b) => { if (b && !stan) pytaj(); }); else pytaj();
}

// ---------------------------------------------------------------- formularze
function formularz(f, pole, info, robota) {
  const powiedz = (t, zle) => { info.textContent = t; pole.setAttribute('aria-invalid', !!zle); zle ? pole.setAttribute('aria-describedby', info.id) : pole.removeAttribute('aria-describedby'); }; let zajety = false;
  powiedz('', false); pole.addEventListener('input', () => powiedz('', false));
  f.addEventListener('submit', async (e) => {
    e.preventDefault(); if (zajety) return; const n = pole.value.normalize('NFKC').trim().replace(/\s+/g, ' ');
    const b = /^[\p{L}\p{N} _.'’-]{2,16}$/u.test(n) && /[\p{L}\p{N}]/u.test(n) ? (zajety = true, powiedz(tl('Zapisuję'), false), await wyslij(n)) : 'nick'; zajety = false;
    if (b) { powiedz(tl(BLEDY[b] || BLEDY.siec), true); pole.focus(); } else { powiedz('', false); robota(powiedz); }
  });
}
export function przygotuj(z, f) {
  zapis = z; zapisz = f; const W = $('#wynik'), R = $('#rekordy'), dalej = () => W.querySelector('.wybor button').focus();
  formularz($('#f-nick'), $('#w-nick'), $('#w-info'), () => { wszyscy = true; pokaz(); dalej(); });
  formularz($('#f-pnick'), $('#p-nick'), $('#p-info'), (powiedz) => powiedz(tl('Zapisane')));
  $('#w-pomin').addEventListener('click', () => { ustaw({ pomin: true }); pokaz(); dalej(); });
  for (const [id, v] of [['#w-moje', false], ['#w-wsz', true]]) $(id).addEventListener('click', () => { wszyscy = v; pokaz(); });
  let skad = null; for (const b of [$('#b-rekordy'), $('#b-rekordy2')]) b.addEventListener('click', (e) => { e.stopPropagation(); skad = b; R.showModal(); uloz(R); $('#r-lista').scrollTop = 0; pytaj(); }); R.addEventListener('close', () => { if (!DOTYK) skad?.focus(); });
  przyZmianie(() => { $('#w-info').textContent = $('#p-info').textContent = ''; pokaz(); }); { const d = $('#duchy'); d.checked = !zapis.bezDuchow; d.addEventListener('change', () => { ustaw({ bezDuchow: !d.checked }); pokaz(); pobierz(); }); }
  pobierz(); pokaz(); pytaj().then(() => { if (stan && zapis.nick && zapis.czeka) wyslij(zapis.nick); });
}
