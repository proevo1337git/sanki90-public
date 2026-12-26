// Druga mapa: wielka górka z lodem (dane z ../../Gorka2). Stałą DRUGA podstawia pakuj.mjs (--gorka=2); w grze z pierwszą górką cały ten plik znika przy składaniu.
// Układ jak w grze: x = wschód, z = południe, y = góra.
import J from '../../Gorka2/dane/mapa.json' with { type: 'json' };
const obrys = (o) => o.map(([, x0, y0, x1, y1]) => [x0, -y1, x1, -y0]);

// wieżowce z narzedzia/wieze.py: jak stały na pierwszej mapie [x, z, długość, głębokość, obrót w stopniach]
const WIEZE = [[-8, 136, 25, 14, 0], [-60, 137, 62, 12.5, 6], [31, 139, 25, 14, 0], [66, 141, 25, 14, 0], [-114, 62, 62, 12.5, 90], [-112, 8, 25, 14, 90], [-116, 128, 25, 14, 20], [-98, -88, 62, 12.5, 90], [-60, -98, 25, 14, 0], [-12, -104, 62, 12.5, 0], [40, -110, 25, 14, 0], [92, -96, 62, 12.5, -8], [152, -78, 25, 14, 90], [156, -12, 62, 12.5, 90], [150, 50, 25, 14, 90], [148, 104, 62, 12.5, 78]];
// strona z elewacją (tyłów nie ma, bo z pierwszej mapy nikt ich nie widzi) i jedyny gotowy szczyt; 0 = są oba
const PRZOD = [-1, -1, -1, -1, 1, 1, -1, 1, 1, 1, 1, 1, -1, -1, -1, -1], SZCZYT_W = [1, 1, 0, -1, 1, -1, 1, -1, 1, 1, -1, -1, -1, -1, 1, 1];
// i gdzie stoją tutaj: [który, x, z, obrót], elewacją do górki; dwa rzędy domykają widok z każdej strony
const STOJA = [
  [0, 14, 246, 0], [1, -44, 250, 0], [2, 52, 243, 0], [3, 88, 238, 8], [9, 148, 226, -166], [8, -98, 244, 172], [11, -150, 230, 164], [6, 112, 262, 0],
  [13, 12, 264, 0], [13, 132, 30, 90], [14, 128, 92, 90], [7, 134, 146, -90], [12, 130, -36, 90], [10, 126, 192, -110], [4, 160, 66, -90], [5, 158, -14, -90],
  [4, -132, 34, 90], [5, -126, -30, 90], [6, -122, 92, -100], [7, -136, 186, 80], [14, -128, -82, -90], [12, -162, 78, -90], [13, -162, -40, -90], [9, 0, -141, 0],
  [10, 58, -139, 0], [11, 112, -126, 14], [8, -88, -138, 0], [1, -146, -128, 160], [2, 166, -108, -150], [13, 138, -85, 166], [4, -215, 186, 98], [11, -99, -178, 0],
  [3, -190, 116, -90], [7, 65, -161, 0], [4, -103, -13, 90], [15, 184, -41, 90], [0, -121, -156, 180], [14, -33, -166, 172], [9, -117, 272, 180], [15, 208, 125, 98],
  [3, 76, 265, 0]];
const RAD = Math.PI / 180;
const miejsceW = (W, o, x, z) => { const a = o * RAD, c = Math.cos(a), s = Math.sin(a), dx = x - W[0], dz = z - W[1]; return [dx * c - dz * s, dx * s + dz * c]; };
const ktory = (x, z) => { let b = 1e9, w = 0; WIEZE.forEach((W, i) => { const [u, v] = miejsceW(W, W[4], x, z), d = Math.hypot(Math.max(0, Math.abs(u) - W[2] / 2), Math.max(0, Math.abs(v) - W[3] / 2)); if (d < b) { b = d; w = i; } }); return w; };
// czy z terenu gry widać tył wieżowca (stoi bokiem)
const TYL = !DRUGA ? [] : STOJA.map(([i, X, Z, o]) => { const nx = -PRZOD[i] * Math.sin(o * RAD), nz = -PRZOD[i] * Math.cos(o * RAD), D = WIEZE[i][3] / 2; return [[-63, -76], [62, -76], [-63, 184], [62, 184]].some(([x, z]) => (x - X - nx * D) * nx + (z - Z - nz * D) * nz > 0); });
/** Dla punktu (x, z) z pierwszej mapy: lista przekształceń na miejsca, w których stoi tu jego wieżowiec.
 *  Dla ściany (rogi: [[x, z], ...]) także obrócone kopie, które zastępują brakujący szczyt i tył. */
export function rozstaw(x, z, rogi) {
  const w = ktory(x, z), W = WIEZE[w], szczyt = rogi && rogi.every(([a, b]) => Math.abs(Math.abs(miejsceW(W, W[4], a, b)[0]) - W[2] / 2) < .35), o = [];
  STOJA.forEach(([i, X, Z, k], n) => { if (i !== w) return; const f = (q) => { const a = (k - W[4]) * RAD, c = q * Math.cos(a), s = q * Math.sin(a); o.push((x, z) => [X + (x - W[0]) * c + (z - W[1]) * s, Z - (x - W[0]) * s + (z - W[1]) * c]); }; f(1); if (rogi && (szczyt ? SZCZYT_W[w] : TYL[n])) f(-1); }); return o;
}

const BL = DRUGA ? obrys(J.bloki) : [], LUKA_W = [82, 24], LUKA_Z = [-84, -5], LUKA_P = [-1, 214], LUKA_N = [21, -114];
export const M2 = DRUGA ? {
  J, BLOKI: BL,
  // rozjazd i start na płaskim wierzchu, twarzą w dół długiego stoku
  START: { x: 3.4, z: -37.2, kurs: Math.PI + .09 }, WIERZCH: 16.2,
  MENU: { p: [1.6, 12.2, 13], f: [-2, -14, 100] },
  SKO: { x: J.sko[0], z: -J.sko[1], dx: .0444, dz: .999, dl: 4.6, wys: .86, szer: 1.0, tor: 12.6 },
  SWIAT: { x0: -63, x1: 62, x2: 62, zw: -999, z0: -76, z1: 184 },
  // oś drogi co 6 m od północy; dalej na zachód nie ma już terenu
  DROGA: J.droga.reduce((o, v, i, a) => { if (i % 2 === 0 && a[i + 1] < 146 && v > -200) o.push(v, a[i + 1]); return o; }, []),
  LATARNIE: [[-60, -96], [-61, -128], [-92, -40], [-96, 62], [-94, 104], [-98, 152], [-142, 128], [-62, 216], [32, 222], [76, 192], [92, 148], [94, 90], [92, -52], [46, -114], [-2, -118], [-36, -114], [-100, -84], [118, 6], [116, 110], [-116, 4], [108, 196], [-108, 226], [100, -88], [-26, 236], [90, 232]],
  DRZEWA: [['g_lipa', -104, 30, 40], ['g_lipa', 104, 62, 200], ['g_topola', -112, 160, 0], ['g_lipa', 60, 226, 110], ['g_topola', 98, 176, 0], ['g_lipa', -84, 218, 300], ['g_lipa', 98, -70, 20]],
  FAJ: [...BL.map((b) => [...b, 14]), ...STOJA.map(([i, X, Z, o]) => { const c = Math.abs(Math.cos(o * RAD)), s = Math.abs(Math.sin(o * RAD)), [, , L, D] = WIEZE[i], hx = (L * c + D * s) / 2, hz = (L * s + D * c) / 2; return [X - hx, Z - hz, X + hx, Z + hz, 37]; })],
  NAPISY: [['super', 71.7, 1.95, 13.8, 9.3, 0, 1], ['mural', 69.7, 3.05, 34, 6.6, 2, 1], ['super', -75.2, 2.0, 4.2, 9.2, 2, 1], ['pany', -74.2, 2.3, -14, 4.2, 0, 1], ['mural', -6, 4.6, 201.2, 6.6, 1, 1], ['super', 4.2, 3.5, 205.2, 9.0, 3, 1], ['pany', 72.2, 2.4, 98, 4.2, 2, 1]],
  PIES: [6.5, -33.5], BALWAN: { x: -11.2, z: 112, k: .2 },
  ZNAJ: [[4.4, -41.4], [10.3, 50], [2.6, -67], [-32.1, 105.4], [-57.2, 4.6], [40.7, 110.6], [-35.7, 159.4], [7.9, 177.3], [18.9, 180.2]],
  // spacerowicz: od przejścia między blokami do przejścia
  DRZWI: LUKA_P, TRASY: [
    [LUKA_W, [74, 24], [62, 24], [56.5, 30], [54.5, 60], [51, 90], [44, 124], [32, 141], [12, 168], [-1, 184], [-1, 198], LUKA_P],
    [LUKA_Z, [-74, -5], [-62, -5], [-50, -.4], [-48, 20], [-46.5, 60], [-40, 104], [-22, 150], [-1, 184], [-1, 198], LUKA_P],
    [LUKA_N, [21, -99], [22, -86], [43, -73], [55, -44], [57.3, -8], [56.6, 20], [66, 24], [74, 24], LUKA_W]],
  ODGLOSY: { pies: [[60, 1, -44], [-50, 1, 60], [34, 1, 150], [84, 1, 24], [-20, 1, -90]], maluch: [[-60, .6, -10], [-60, .6, 26]], lopata: [[62, .5, 4], [-66, .5, 20], [-20, .5, 193]], trzepak: [[31, 1, 98], [-46, 1, 122]], drzwi: [[66, 1.5, -10], [64, 1.5, 50], [-69, 1.5, -30], [-28, 2.5, 196]], okno: [[66, 8, -4], [64, 11, 60], [-69, 9, 30], [20, 9, 200]], telewizor: [[66, 5, -8], [64, 5, 44]], dzieci: [[44, 1, 112]], wrony: [[34.5, 13, 60], [-21.5, 12, 84], [24.5, 10, -4], [60, 15, 54]], gwizd: [[-40, 1.5, 100], [54, 1.5, 70], [20, 1.5, 150]], kot: [[62, .3, 30], [-64, .3, 0]] },
  BALKON: [64, 8.4, 52], HUS: [40.1, 1.9, 108.45], SASIAD: [66, 8.4, -6],
} : null;

// ---------------------------------------------------------------- lód środkiem stoku
const gl = (a, b, x) => { const t = Math.max(0, Math.min(1, (x - a) / (b - a))); return t * t * (3 - 2 * t); };
/** Ile lodu jest pod sankami w punkcie: 0..1 (te same granice co maska_lodu w teren2.py) */
export const lod = DRUGA ? (x, z) => { const L = J.lod, y = -z, f = gl(L.y1 - 7, L.y1 + 9, y) * (1 - gl(L.y0 - 4, L.y0 + 1.5, y)); if (f <= .2) return 0; const w = L.w * (.55 + .45 * f), b = Math.abs(x - L.x); return (1 - gl(w - .12, w + .10, b)) * gl(.2, .42, f); } : () => 0;
