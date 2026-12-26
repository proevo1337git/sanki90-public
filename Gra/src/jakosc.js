// Poziomy grafiki: 3 wysoka, 2 średnia, 1 niska. Gra sama mierzy kartę przy starcie i dobiera poziom, a w czasie gry pilnuje płynności rozdzielczością, a gdy to nie starcza, niższym poziomem.
import * as THREE from 'three';
import { DOTYK } from './dotyk.js';
import { GESTE } from './galezie.js';
// msaa: próbki wygładzania, n: najwięcej próbek rozmycia głębi, sm: próbki rozmycia w ruchu (0 = bez), sn: część płatków, w: najszerszy obraz [px], ge: gałązki (do ilu metrów wszystkie, jaka część w oddali), dal: od ilu metrów rzadsza siatka
// uJak: x = od jakiej części światła lampa rzuca cień, y = 1: pełna faktura drogi
const POZIOMY = { 3: { msaa: 4, n: 90, sm: 14, sn: 1, w: 2400, ge: [26, .16], dal: 32, u: [.03, 1], min: .72, gleb: true }, 2: { msaa: 2, n: 36, sm: 8, sn: .75, w: 1760, ge: [18, .12], dal: 24, u: [.10, 1], min: .66, gleb: true }, 1: { msaa: 2, n: 18, sm: 0, sn: .45, w: 1366, ge: [11, .08], dal: 17, u: [.24, 0], min: .46, gleb: false } };
export const uJak = { value: new THREE.Vector2(...POZIOMY[3].u) }, JAK = { p: 0, sk: 1 };
const zapis = (() => { try { return JSON.parse(localStorage.getItem('na-sanki') || '{}'); } catch { return {}; } })();
/** Czy karta jest słaba albo pamięci mało: wtedy największe tekstury wczytują się w połowie rozmiaru. Wiadomo to z poprzedniej gry albo z opisu urządzenia. */
export const OSZCZEDNIE = DOTYK || zapis.grafika === 1 || (!zapis.grafika && zapis.grafikaAuto === 1) || navigator.deviceMemory <= 4;
export function poziom(p) { p = Math.max(1, Math.min(3, p)); if (p === JAK.p) return; Object.assign(JAK, POZIOMY[p], { p }); if (DOTYK) { JAK.n = Math.min(JAK.n, 36); JAK.msaa = 2; JAK.sn *= .6; } uJak.value.fromArray(JAK.u); GESTE.value.fromArray(JAK.ge); }
poziom(DOTYK ? 2 : 3); if (DOTYK) JAK.sk = .6;
/** ms: czas klatki na poziomie 3 w pełnej rozdzielczości; zwraca poziom, który utrzyma płynność */
export const zMiary = (ms) => ms < 13 ? 3 : ms < 24 ? 2 : 1;
