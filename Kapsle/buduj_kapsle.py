# -*- coding: utf-8 -*-
"""
Kapsle z przełomu lat 80. i 90. (5 z nadrukiem, 3 wyścigowe) - Blender 5.x, tryb batch.

    blender -b --factory-startup --python buduj_kapsle.py -- [opcje]

    --out KATALOG         gdzie zapisać wynik (domyślnie folder skryptu)
    --robocze KATALOG     dodatkowo zrzut atlasów jako PNG do oceny
    --bez-blend
    --kontrola GLB KATALOG [--ujecia plansza,z1,z2] [--skala N]
                          osobne uruchomienie: wczytuje GLB, sprawdza siatki i renderuje plansze

Układ roboczy (mm): kapsel leży wierzchem do góry, z w górę. Powierzchnia jest funkcją położenia (X, Y) na "rozwiniętym krążku":
odległość od środka = długość łuku przekroju, więc wierzch, przetłoczenie i karbowany kołnierz leżą w UV bez szwu i prawie bez rozciągnięć.
Ta sama funkcja daje siatkę lekką (wierzchołki) i dokładny kształt pod każdym tekselem (mapa normalnych) - nic nie trzeba rzutować.

Kolejność: kształt -> rysunek i zużycie w numpy (2x gęściej niż atlas) -> normalne względem siatki lekkiej -> atlas JPEG -> kapsle_gra.glb -> kapsle.blend.
Litery z nadruków pochodzą z krojów systemowych (tylko jako obraz), pismo dziecka jest narysowane kreskami w tym pliku.
"""
import bpy, sys, os, math, argparse, time, tempfile, shutil, json, struct
import numpy as np
import OpenImageIO as oiio
from concurrent.futures import ThreadPoolExecutor
from mathutils import Vector
from mathutils.bvhtree import BVHTree

T0 = time.time(); TU = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=TU); ap.add_argument("--robocze", default=""); ap.add_argument("--bez-blend", action="store_true")
ap.add_argument("--kontrola", nargs=2, default=None); ap.add_argument("--ujecia", default="plansza,z1,z2,spody"); ap.add_argument("--skala", type=int, default=100)
args = ap.parse_args(argv); args.out = os.path.abspath(args.out)


def log(*a): print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


# =================================================================== 1. drobne narzędzia
def sm(x, a, b): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def nrm(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)
def mix(a, b, t): return a + (b - a) * t
def kol(*c): return np.array(c, np.float32) / 255.
_KRATY = {}


def szum(x, y, f, z):
    """Szum wartości -1..1 o częstości f [1/mm], ziarno z."""
    if z not in _KRATY: _KRATY[z] = np.random.default_rng(1000 + z).uniform(-1, 1, (128, 128)).astype(np.float32)
    K = _KRATY[z]; c, s = math.cos(z * 1.7), math.sin(z * 1.7); u, v = (x * c - y * s) * f + 37.3, (x * s + y * c) * f + 11.9
    i, j = np.floor(u).astype(int), np.floor(v).astype(int); a, b = u - i, v - j; a = a * a * a * (a * (a * 6 - 15) + 10); b = b * b * b * (b * (b * 6 - 15) + 10)
    i &= 127; j &= 127; i1 = (i + 1) & 127; j1 = (j + 1) & 127
    return (K[i, j] * (1 - a) + K[i1, j] * a) * (1 - b) + (K[i, j1] * (1 - a) + K[i1, j1] * a) * b


def fbm(x, y, f, z, n=4, p=.5): return sum(szum(x, y, f * 2 ** i, z + i) * p ** i for i in range(n)) / sum(p ** i for i in range(n)) * 1.5


def rozmyj(a, s):
    """Rozmycie Gaussa o promieniu s pikseli (splot w FFT)."""
    n = a.shape[0]; f = np.fft.fftfreq(n); g = np.exp(-2 * (math.pi * s * f) ** 2)
    return np.fft.irfft2(np.fft.rfft2(a) * g[:, None] * np.exp(-2 * (math.pi * s * np.fft.rfftfreq(n)) ** 2)[None], a.shape).astype(np.float32)


def worley(x, y, f, z):
    """Komórki: odległość do najbliższego i drugiego ziarna oraz losowa wartość komórki."""
    R = np.random.default_rng(z).random((64, 64, 3)).astype(np.float32); u, v = x * f + 80, y * f + 80; i, j = np.floor(u).astype(int), np.floor(v).astype(int)
    d1 = np.full(x.shape, 9., np.float32); d2 = d1.copy(); w = np.zeros(x.shape, np.float32)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            r = R[(i + a) & 63, (j + b) & 63]; d = np.hypot(i + a + r[..., 0] - u, j + b + r[..., 1] - v)
            m = d < d1; d2 = np.where(m, d1, np.minimum(d2, d)); w = np.where(m, r[..., 2], w); d1 = np.where(m, d, d1)
    return d1, d2, w


# =================================================================== 2. kształt kapsla
N_K = 21                                                # liczba karbów (standard 26 mm: 21)
S1, RB, S_K = 12.2, 2.0, 18.8                           # koniec płaskiego wierzchu, promień przetłoczenia, długość łuku do krawędzi
BLACHA, RANT, POL = .25, .36, 20.2                      # grubość blachy, zgrubiony rant, połowa boku wysepki w atlasie


def karb(th, k):
    """0 na grzbiecie karbu, 1 w środku wgłębienia. Karby nie są idealnie równe."""
    ph = N_K * th + .22 * np.sin(3 * th + k["z"]) + .16 * np.sin(5 * th + 2.1 * k["z"]); return np.sqrt(np.sin(ph / 2) ** 2 + .004)


def srodek(x, y, k):
    """Powierzchnia środkowa blachy przed wygięciem kapsla."""
    s = np.hypot(x, y); th = np.arctan2(y, x); z0 = k["z"]
    psi = np.full(s.shape, math.radians(k["psi"])) + math.radians(k["nier"]) * (.6 * np.sin(2 * th + z0) + .4 * np.sin(5 * th + z0 * 3) + .35 * np.sin(9 * th + z0 * 5))
    for t, d, w in k["odgiecia"]: dt = np.angle(np.exp(1j * (th - math.radians(t)))); psi = psi - math.radians(d) * np.exp(-(dt / math.radians(w)) ** 2)
    a = np.clip((s - S1) / RB, 0, psi); L = np.maximum(s - S1 - RB * psi, 0)
    r = np.minimum(s, S1) + RB * np.sin(a) + L * np.cos(psi); z = -.22 * np.minimum(s / S1, 1) ** 2 - RB * (1 - np.cos(a)) - L * np.sin(psi)
    c = karb(th, k); nieA = 1 + .16 * np.sin(4 * th + z0 * 2) + k.get("nierA", 0) * np.sin(8 * th + z0) * np.sin(3 * th + z0 * 7)
    e = k["A"] * nieA * sm(s, 12.9 + 1.5 * (1 - c), 17.8) * (1 - 2 * c ** 2.1) + .16 * sm(s, 17.4, S_K) * (1 - c) ** 2
    for wx, wy, wr, wd in k["wgniecenia"]: e = e - wd * np.exp(-(((x - wx) ** 2 + (y - wy) ** 2) / wr ** 2))
    e = e + .05 * szum(x, y, .16, 50 + int(z0 * 10))
    r = r + e * np.sin(a) + k.get("zab", 0) * (1 - 2 * c ** 1.7) * sm(s, 14.5, 18.8); z = z + e * np.cos(a); return np.stack([r * np.cos(th), r * np.sin(th), z], -1)


def zegnij(P, k):
    """Zgięcie po otwieraczu: wierzch wygina się wzdłuż cięciwy prostopadłej do kierunku."""
    for kier, d, beta, w in k["zgiecia"]:
        cx, cy = math.cos(math.radians(kier)), math.sin(math.radians(kier)); b = math.radians(beta)
        T = np.linspace(-30, 30, 1201); al = b / (1 + np.exp(-(T - d) / w)); dt = T[1] - T[0]
        U = np.cumsum(np.cos(al)) * dt; Z = np.cumsum(np.sin(al)) * dt; i0 = 600; U -= U[i0]; Z -= Z[i0]
        t = P[..., 0] * cx + P[..., 1] * cy; q = -P[..., 0] * cy + P[..., 1] * cx; a = np.interp(t, T, al)
        u = np.interp(t, T, U) - np.sin(a) * P[..., 2]; z = np.interp(t, T, Z) + np.cos(a) * P[..., 2]
        P = np.stack([u * cx - q * cy, u * cy + q * cx, z], -1)
    return P


def pow_(X, Y, k, spod):
    """Punkt powierzchni [mm]. (X, Y) - krążek w atlasie; spód jest odbity w Y, żeby oglądany od środka nie był lustrzany."""
    X = np.asarray(X, np.float64); Y = np.asarray(Y, np.float64); x, y = X, (-Y if spod else Y); ro = np.maximum(np.hypot(x, y), 1e-6); s = np.minimum(ro, S_K)
    xc, yc = x * s / ro, y * s / ro; h = .02; M = srodek(xc, yc, k)
    n = nrm(np.cross(srodek(xc + h, yc, k) - srodek(xc - h, yc, k), srodek(xc, yc + h, k) - srodek(xc, yc - h, k)))
    g = (BLACHA + (RANT - BLACHA) * sm(s, S_K - .7, S_K))[..., None] / 2
    if spod:
        P = M - n * g; L = k["wklad"](X, Y)                                  # wkładka, papierek, plastelina: wypełnienie do poziomu L pod wierzchem
        zw = -L; K = k.get("miekko", .0)
        if K: hh = np.maximum(K - np.abs(P[..., 2] - zw), 0) / K; z = np.minimum(P[..., 2], zw) - hh * hh * K / 4
        else: z = np.minimum(P[..., 2], zw)
        P = np.stack([P[..., 0], P[..., 1], z], -1)
    else:
        t = np.clip((ro - S_K) / .45, 0, 1)[..., None] * math.pi; e = nrm(srodek(xc * (1 + .02 / s), yc * (1 + .02 / s), k) - srodek(xc * (1 - .02 / s), yc * (1 - .02 / s), k))
        P = M + n * g * np.cos(t) + e * g * np.sin(t)
    return zegnij(P, k)


def norm(X, Y, k, spod, h=.12):
    return nrm(np.cross(pow_(X + h, Y, k, spod) - pow_(X - h, Y, k, spod), pow_(X, Y + h, k, spod) - pow_(X, Y - h, k, spod)))


# =================================================================== 3. wkładki i zawartość spodu
def wielokat(z, R, n=15, luz=.35):
    """Krążek wycięty nożyczkami: przecięcie półpłaszczyzn. Zwraca odległość ze znakiem (ujemna w środku)."""
    g = np.random.default_rng(z); t = np.sort((np.arange(n) + g.uniform(-.3, .3, n)) / n * 2 * math.pi); r = R + g.uniform(-luz, luz * .4, n)
    def d(x, y): return np.max(np.stack([x * math.cos(a) + y * math.sin(a) - b for a, b in zip(t, r)]), 0)
    d.promien = lambda th: np.min(np.stack([np.where(np.cos(th - a) > .2, b / np.maximum(np.cos(th - a), .2), 99) for a, b in zip(t, r)]), 0)
    return d


def wkladka(gr, rowek=.28, wys=12.35):
    """Krążek uszczelki z odciśniętym pierścieniem szyjki butelki."""
    def L(x, y): r = np.hypot(x - .15, y + .1); return (gr - rowek * sm(r, 8.6, 9.6) * (1 - sm(r, 11.3, 11.9)) + .03 * szum(x, y, .5, 61)) * (1 - sm(np.hypot(x, y), wys, wys + .28))
    return L


def pcv(x, y):
    """Uszczelka z tworzywa: cienka błona i dwa wyprasowane pierścienie."""
    r = np.hypot(x, y); return (.5 + .55 * sm(r, 9.9, 10.3) * (1 - sm(r, 12.1, 12.5)) + .18 * np.exp(-((r - 9.1) / .22) ** 2)) * (1 - sm(r, 12.35, 12.6))


def z_papierem(wkl, dp, z, h=.16, fala=.55):
    """Papierek na wkładce: brzegi miejscami odstają."""
    def L(x, y):
        d = dp(x, y); th = np.arctan2(y, x); f = np.clip(.5 + .8 * np.sin(2 * th + z) * np.sin(3 * th + 2 * z), 0, 1)
        p = 1.12 + h + fala * f * sm(d, -4.5, 0) ** 2 + .05 * szum(x, y, .3, 70 + z); return np.maximum(wkl(x, y), np.where(d < 0, p, 0)) if np.ndim(d) else max(wkl(x, y), p if d < 0 else 0)
    return L


PALCE = [(-10.6, 2.6, 100, 3.6, 2.6, .85), (-7.6, -8.2, 45, 3.5, 2.5, .8), (3.6, -10.7, 8, 3.6, 2.4, .75), (10.7, -2.6, 85, 3.5, 2.5, .85), (7.0, 8.7, 130, 3.4, 2.4, .7), (-3.2, 11.0, 12, 3.2, 2.2, .6)]
#        x, y, kierunek, półosie i głębokość odcisków palców


def odcisk(x, y, p):
    cx, cy, a, A, B, gl = p; a = math.radians(a); u = ((x - cx) * math.cos(a) + (y - cy) * math.sin(a)) / A; v = (-(x - cx) * math.sin(a) + (y - cy) * math.cos(a)) / B; return u, v, np.exp(-(u * u + v * v) ** 1.5)


def plastelina(dp):
    """Plastelina wciśnięta w kapsel; papierek leży w niecce, a wałek plasteliny zachodzi na jego brzeg. Zwraca (poziom plasteliny, poziom papieru)."""
    def wal(x, y):
        d = dp(x, y); p = 2.55 + .38 * fbm(x, y, .16, 81, 3) + .1 * szum(x, y, .7, 85)
        for o in PALCE: u, v, g = odcisk(x, y, o); q = u * u + v * v; p = p - 1.35 * o[5] * g + .22 * np.exp(-((np.sqrt(q) - 1.35) / .28) ** 2)
        return p * sm(d, -1.0 + .95 * szum(x, y, .3, 88), .5)
    def pap(x, y): return 1.75 + .06 * szum(x, y, .25, 90) + .14 * sm(dp(x, y), -3, 0)
    return wal, pap


# =================================================================== 4. rysowanie na wysepce
class Plotno:
    """Kwadrat 2*POL mm, środek krążka w środku, Y w górę."""
    def __init__(s, n, ziarno):
        s.n = n; s.g = n / (2 * POL); t = (np.arange(n) + .5) / s.g - POL; s.X, s.Y = np.meshgrid(t, -t); s.X = s.X.astype(np.float32); s.Y = s.Y.astype(np.float32)
        s.R = np.hypot(s.X, s.Y); s.T = np.arctan2(s.Y, s.X); s.los = np.random.default_rng(ziarno); s.z = ziarno

    def linia(s, pkt, w, M=None, moc=1., ostre=1.):
        """Łamana o szerokości w [mm] (liczba lub tablica na punkt), dopisana do maski M jako maksimum."""
        M = np.zeros_like(s.X) if M is None else M; pkt = np.asarray(pkt, float); w = np.broadcast_to(w, len(pkt)); mo = np.broadcast_to(moc, len(pkt))
        for a, b, w0, w1, m0, m1 in zip(pkt[:-1], pkt[1:], w[:-1], w[1:], mo[:-1], mo[1:]):
            q = max(w0, w1) / 2 + 1.5 / s.g; x0, x1 = min(a[0], b[0]) - q, max(a[0], b[0]) + q; y0, y1 = min(a[1], b[1]) - q, max(a[1], b[1]) + q
            j0, j1 = int(max((x0 + POL) * s.g, 0)), int(min((x1 + POL) * s.g + 1, s.n)); i0, i1 = int(max((POL - y1) * s.g, 0)), int(min((POL - y0) * s.g + 1, s.n))
            if j1 <= j0 or i1 <= i0: continue
            S = np.s_[i0:i1, j0:j1]; d = b - a; h = np.clip(((s.X[S] - a[0]) * d[0] + (s.Y[S] - a[1]) * d[1]) / max(d @ d, 1e-9), 0, 1)
            e = np.hypot(s.X[S] - a[0] - h * d[0], s.Y[S] - a[1] - h * d[1]); M[S] = np.maximum(M[S], np.clip(.5 + ((w0 + (w1 - w0) * h) / 2 - e) * s.g * ostre, 0, 1) * (m0 + (m1 - m0) * h))
        return M

    def rysy(s, ile, dl, szer, rmax=19.5, kier=None, rozrzut=3.14, srodek=None, promien=None):
        """Zadrapania: lekko łukowate, zwężające się na końcach."""
        M = np.zeros_like(s.X); g = s.los
        for _ in range(ile):
            if srodek is None: r = rmax * math.sqrt(g.random()); t = g.uniform(0, 6.283); p = np.array([r * math.cos(t), r * math.sin(t)])
            else: p = np.array(srodek) + g.normal(0, promien, 2)
            a = (kier if kier is not None else 0) + g.uniform(-rozrzut, rozrzut); L = dl * g.lognormal(0, .6); kr = g.normal(0, .06); m = 6; q = [p]
            for i in range(m): q.append(q[-1] + L / m * np.array([math.cos(a), math.sin(a)])); a += kr
            w = szer * g.lognormal(0, .4) * np.sin(np.linspace(.15, 3.0, m + 1)); s.linia(q, w, M, g.uniform(.45, 1.))
        return M

    def napis(s, tekst, kroj, h, cx=0., cy=0., luk=None, kat=90., dol=False, szer=1., odst=0., pochyl=0., obrot=0., akcenty=()):
        """Maska napisu o wysokości wersalików h [mm]. luk - promień linii pisma, kat - środek łuku w stopniach, dol - czytany od dołu."""
        B, G, W = bitmapa(tekst, kroj, odst); sk = 1 / h
        if luk:
            t = np.angle(np.exp(1j * (s.T - math.radians(kat)))); r = s.R
            u, v = ((t * (luk + h / 2), luk + h - r) if dol else (-t * (luk + h / 2), r - luk))
        else:
            a = math.radians(obrot); u = (s.X - cx) * math.cos(a) + (s.Y - cy) * math.sin(a); v = -(s.X - cx) * math.sin(a) + (s.Y - cy) * math.cos(a); u = u - pochyl * v
        u = u * sk / szer + W / 2; v = v * sk; i = (v + .5) * G; j = (u + .25) * G; hB, wB = B.shape
        i = np.clip(i, 0, hB - 1.01); j = np.clip(j, 0, wB - 1.01); a, b = i.astype(int), j.astype(int); p, q = i - a, j - b
        return ((B[a, b] * (1 - p) + B[a + 1, b] * p) * (1 - q) + (B[a, b + 1] * (1 - p) + B[a + 1, b + 1] * p) * q).astype(np.float32)

    def druk(s, m, z, dx=0., dy=0.):
        """Litografia: przesunięcie warstwy (niedopasowanie), nierówna krawędź farby i drobne niedodruki."""
        a, b = int(round(-dy * s.g)), int(round(dx * s.g)); m = np.roll(m, (a, b), (0, 1)); m = rozmyj(m, .035 * s.g); m = sm(m + .16 * szum(s.X, s.Y, 5, z), .36, .64)
        return m * (1 - .7 * sm(fbm(s.X, s.Y, 1.6, z + 3, 4) + .5 * szum(s.X, s.Y, .12, z + 9), .95, 1.1))


_BM = {}


def bitmapa(tekst, kroj, odst):
    """Napis w jednostkach wysokości wersalika, linia pisma na v = 0; zwraca (bitmapa, gęstość, szerokość)."""
    if (tekst, kroj, odst) in _BM: return _BM[tekst, kroj, odst]
    sc = os.path.join(os.environ.get("WINDIR", "C:/Windows"), "Fonts", kroj); cu = bpy.data.curves.new("t", "FONT"); ob = bpy.data.objects.new("t", cu); bpy.context.scene.collection.objects.link(ob)
    if os.path.exists(sc): cu.font = bpy.data.fonts.load(sc, check_existing=True)
    else: log("BRAK KROJU", kroj, "- używam wbudowanego")
    cu.resolution_u = 8; cu.space_character = 1 + odst

    def trojkaty(t):
        cu.body = t; bpy.context.view_layer.update(); me = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); me.calc_loop_triangles()
        V = np.array([v.co[:2] for v in me.vertices]); F = np.array([l.vertices for l in me.loop_triangles]); return V[F]
    H = trojkaty("H")[..., 1].max(); T = trojkaty(tekst) / H; x0, W = T[..., 0].min(), np.ptp(T[..., 0]); T[..., 0] -= x0; G = 150
    B = np.zeros((int(2. * G), int((W + .5) * G) + 2), np.float32); T = (T + (.25, .5)) * G
    for t in T: wypelnij(B, t)
    cu.font = None if False else cu.font; bpy.data.objects.remove(ob); bpy.data.curves.remove(cu); _BM[tekst, kroj, odst] = B, G, W; return _BM[tekst, kroj, odst]


def bary(t, i0, i1, j0, j1):
    x, y = np.arange(j0, j1) + .5, (np.arange(i0, i1) + .5)[:, None]; (ax, ay), (bx, by), (cx, cy) = t; D = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
    if abs(D) < 1e-9: return None
    b = ((x - ax) * (cy - ay) - (cx - ax) * (y - ay)) / D; c = ((bx - ax) * (y - ay) - (x - ax) * (by - ay)) / D; return 1 - b - c, b, c


def wypelnij(B, t):
    j0, i0 = np.maximum(np.floor(t.min(0)).astype(int), 0); j1, i1 = np.ceil(t.max(0)).astype(int) + 1; i1, j1 = min(i1, B.shape[0]), min(j1, B.shape[1])
    q = bary(t, i0, i1, j0, j1)
    if q is not None: S = B[i0:i1, j0:j1]; S[(q[0] >= -1e-3) & (q[1] >= -1e-3) & (q[2] >= -1e-3)] = 1


# pismo dziecka: kreski liter w kwadracie 0..1 (wysokość 1)
LIT = {"P": [[(.08, 0), (.05, .5), (.08, 1)], [(.04, .97), (.45, .98), (.56, .78), (.4, .54), (.08, .5)]],
       "Ę": [[(.52, .96), (.08, 1), (.06, .5), (.07, 0), (.54, .03)], [(.07, .52), (.42, .5)], [(.46, .02), (.36, -.14), (.54, -.2)]],
       "D": [[(.08, 1), (.07, 0)], [(.0, .98), (.42, .9), (.6, .5), (.42, .08), (.02, .0)]],
       "Z": [[(.04, .95), (.55, .98), (.3, .5), (.03, .02), (.58, .04)]], "I": [[(.1, 1), (.12, .5), (.08, 0)]],
       "K": [[(.08, 1), (.07, 0)], [(.52, .98), (.1, .46)], [(.2, .56), (.58, .0)]], "H": [[(.06, 1), (.08, 0)], [(.52, .98), (.54, .02)], [(.07, .5), (.53, .54)]],
       "O": [[(.34, .98), (.08, .76), (.06, .3), (.3, .0), (.56, .26), (.55, .74), (.3, .99)]], "N": [[(.06, 0), (.08, 1)], [(.08, .98), (.52, .03)], [(.54, .0), (.55, 1)]],
       "7": [[(.03, .93), (.3, .97), (.6, .98), (.4, .5), (.26, .0)], [(.2, .5), (.54, .53)]], "1": [[(.02, .66), (.28, 1), (.27, .5), (.26, 0)]],
       "2": [[(.05, .74), (.16, .97), (.42, .98), (.52, .74), (.36, .4), (.03, .03)], [(.03, .03), (.3, .06), (.58, .02)]],
       "3": [[(.06, .9), (.3, 1), (.5, .8), (.38, .57), (.2, .53)], [(.2, .53), (.48, .46), (.55, .2), (.32, .0), (.03, .12)]]}


def krzywa(p, m=9):
    p = np.asarray(p, float)
    if len(p) < 3: return np.linspace(p[0], p[1], m)
    q = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); o = []; t = np.linspace(0, 1, m, endpoint=False)[:, None]
    for a, b, c, d in zip(q[:-3], q[1:-2], q[2:-1], q[3:]): o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(o + [p[-1:]])


LAM = ("Z", "K", "N", "P", "Ę", "D", "1", "7")            # litery z ostrymi załamaniami


def dlugopis(pl, tekst, h, x, y, w=.32, odst=.26, chwiej=.05, obrot=0., razy=1):
    """Napis dziecka od punktu (x, y) - lewy dół. razy > 1: litery poprawiane drugi raz."""
    M = np.zeros_like(pl.X); g = pl.los; u = 0.; co, si = math.cos(math.radians(obrot)), math.sin(math.radians(obrot))
    for ch in tekst:
        if ch == " ": u += .5; continue
        sk = g.uniform(.92, 1.1); dy = g.normal(0, .05); sz = max(p[0] for k in LIT[ch] for p in k)
        for _ in range(razy):
            for kr in LIT[ch]:
                p = np.array(kr) + g.normal(0, chwiej * .5, (len(kr), 2)); m = 9
                if ch in LAM and ch not in "PDĘ" and len(p) > 2 or ch == "Ę" and len(p) > 3: q = np.vstack([np.linspace(a, b, m) for a, b in zip(p[:-1], p[1:])])
                else: q = krzywa(p, m)
                q = q + .012 * np.stack([np.sin(np.arange(len(q)) * .9 + g.uniform(0, 6)), np.cos(np.arange(len(q)) * .7 + g.uniform(0, 6))], -1)
                X = (u + q[:, 0] * sk) * h; Y = (q[:, 1] * sk + dy) * h; n = len(q); w_ = w * (1 + .18 * np.sin(np.arange(n) * .5 + g.uniform(0, 6)))
                pl.linia(np.stack([x + X * co - Y * si, y + X * si + Y * co], -1), w_, M, .78 + .22 * np.sin(np.arange(n) * .35 + g.uniform(0, 6)))
        u += sz * sk + odst
    return M


def kredka(pl, gran, kier, odst=.66, szer=.6, z=0, wystaje=.35):
    """Zamalowanie kreskami: gran - odległość ze znakiem od brzegu pola (dodatnia w polu). Zwraca krycie 0..1 zależne od ziarna papieru."""
    M = np.zeros_like(pl.X)
    for p in (0, .5):                                                  # dwie warstwy kresek pod trochę innym kątem, druga rzadsza
        a = math.radians(kier + 26 * p); u = pl.X * math.cos(a) + pl.Y * math.sin(a); v = -pl.X * math.sin(a) + pl.Y * math.cos(a); v = v + .4 * szum(u, v, .1, 110 + z) + .1 * szum(u, v, .5, 111 + z)
        i = np.floor(v / odst + p); f = np.abs(v / odst + p - i - .5) * odst; r = np.random.default_rng(z * 10 + int(p * 2)).random(400)[(i.astype(int) + 200) % 400]
        m = sm(szer / 2 - f + .06 * szum(u, v, 3, 113 + z), -.05, .12) * sm(gran + (r - .55) * 2 * wystaje, -.05, .12) * (.72 + .28 * r) * (1 if p == 0 else (r > .35) * .8); M = np.maximum(M, m)
    ziarno = fbm(pl.X, pl.Y, 7, 120 + z, 2); return M, ziarno


# =================================================================== 5. materiały: zużycie, rdza, brud
STAL = kol(166, 162, 154); ZLOTO = kol(203, 164, 88); RDZA = [kol(70, 38, 24), kol(124, 66, 32), kol(168, 98, 48)]


class Powloka:
    """Warstwy powierzchni: kolor (sRGB), metal, szorstkość i mikrowysokość [mm]."""
    def __init__(s, pl, kolor, metal, szorst):
        s.pl = pl; n = pl.X.shape; s.k = np.ones(n + (3,), np.float32) * kolor; s.m = np.full(n, metal, np.float32); s.r = np.full(n, szorst, np.float32); s.h = np.zeros(n, np.float32)

    def na(s, M, kolor=None, metal=None, szorst=None, h=0.):
        M = np.clip(M, 0, 1); 
        if kolor is not None: s.k += (np.asarray(kolor, np.float32) - s.k) * M[..., None]
        if metal is not None: s.m += (metal - s.m) * M
        if szorst is not None: s.r += (szorst - s.r) * M
        s.h += h * M


def zuzycie(po, k, spod, rdza=.5, rysy=1., otarcia=.5, brud=.5, grzbiety=.6, wierzch=None):
    """Zadrapania do gołej blachy, otarte grzbiety karbów i rant, rdza w karbach i od krawędzi, brud w zagłębieniach."""
    pl = po.pl; X, Y, R = pl.X, pl.Y, pl.R; z = pl.z; c = karb(-pl.T if spod else pl.T, k); kol_ = sm(R, 13.6, 16.5)
    f1 = fbm(X, Y, .35, z + 1, 5); f2 = fbm(X, Y, 1.3, z + 11, 4); f3 = fbm(X, Y, .12, z + 21, 3)
    glebokie = pl.rysy(int(16 * rysy), 4.2, .16); srednie = pl.rysy(int(70 * rysy), 2.6, .08); wlos = pl.rysy(int(260 * rysy), 3.4, .035)
    peki = np.zeros_like(X)
    for _ in range(int(3 * rysy) + (rysy > 0)):
        t = pl.los.uniform(0, 6.28); r = pl.los.uniform(3, 12); peki = np.maximum(peki, pl.rysy(13, 2.4, .045, kier=pl.los.uniform(0, 3.1), rozrzut=.1, srodek=(r * math.cos(t), r * math.sin(t)), promien=1.1))
    grz = sm((1 - c) + .35 * f2 + .25 * f1, 1.2 - .5 * grzbiety, 1.28 - .5 * grzbiety) * sm(R, 14.6, 16.6)
    rant = sm(R + .35 * f2 + .5 * f1, S_K - .35, S_K + .05); bark = sm(np.exp(-((R - 13.0) / .8) ** 2) * (.75 + .6 * f2 + .5 * f3), .88 - .3 * otarcia, .97 - .3 * otarcia)
    otw = np.zeros_like(X)
    for t, d, w in k["odgiecia"]: dt = np.angle(np.exp(1j * ((-pl.T if spod else pl.T) - math.radians(t)))); otw += np.exp(-(dt / math.radians(w * .55)) ** 2)
    tarcie = sm(otw * sm(R, 15.5, 18.5) + .4 * f2, .88, .98)
    E = np.maximum.reduce([glebokie, srednie * .9, peki, grz, rant, bark, tarcie])
    odpr = sm(f2 + .75 * f1 + .9 * rozmyj(glebokie, .25 * pl.g) + .3 * kol_, 1.08, 1.15) * min(1, rdza * 1.8); E = np.maximum(E, odpr)     # odpryski farby
    if wierzch is not None: E = E * wierzch
    # farba ma grubość: krawędź odprysku to mały próg
    stal = STAL * (1 + .06 * f2 + .05 * f1)[..., None]; po.na(E, stal, 1., .42 + .1 * f1, -.018); po.na(wlos * .4, None, None, .55, -.004)
    # rdza: rant, zagłębienia karbów, okolice odsłoniętej blachy
    pole = (.85 + .45 * szum(X, Y, .09, z + 45)) * sm(R, 17.9, S_K + .1) + .62 * kol_ * sm(c, .45, .95) + .5 * rozmyj(E, .3 * pl.g) + .35 * np.exp(-((R - 13.6) / .7) ** 2) + .7 * f1 + .4 * f2 + .45 * f3 + .35 * otw * kol_
    prog = 1.75 - 1.1 * rdza; Rd = sm(pole, prog, prog + .3)
    if wierzch is not None: Rd = Rd * wierzch
    t = np.clip(.5 + .55 * f2 + .35 * szum(X, Y, 6, z + 31), 0, 1)[..., None]; kr = np.where(t < .5, mix(RDZA[0], RDZA[1], t * 2), mix(RDZA[1], RDZA[2], t * 2 - 1))
    nalot = sm(pole, prog - .45, prog + .1) * (1 if wierzch is None else wierzch); po.k *= 1 - (1 - kol(214, 178, 140)) * (nalot * .75)[..., None]; po.r = mix(po.r, np.maximum(po.r, .6), nalot * .6)
    po.na(Rd * (.86 + .14 * f2), kr, .0, .88, .012); po.h += Rd * .03 * fbm(X, Y, 3.5, z + 41, 3)
    # brud: przetłoczenie i zagłębienia
    D = np.clip(np.exp(-((R - 14.0) / .9) ** 2) * .5 + kol_ * sm(c, .5, 1.) * .55 + .1 * sm(f3, .1, .7), 0, 1) * sm(.5 + .8 * f1 + .4 * f2, .1, .9) * brud
    if wierzch is not None: D = D * wierzch
    po.na(D * .72, kol(62, 52, 40), None, .85, 0); po.m *= 1 - .7 * D; return E, Rd


def gwiazda(x, y, R, r, n=5, faza=math.pi / 2):
    a = np.abs(np.angle(np.exp(1j * n * (np.arctan2(y, x) - faza)))) / n; q = np.hypot(x, y); b = math.pi / n; ex, ey = r * math.cos(b) - R, r * math.sin(b); return (ex * (q * np.sin(a)) - ey * (q * np.cos(a) - R) > 0).astype(np.float32)
def pier(pl, a, b): return ((pl.R > a) & (pl.R < b)).astype(np.float32)


def kapsel1(pl, k):                                      # oranżada: pomarańczowy i ciemnozielony na białym lakierze
    X, Y = pl.X, pl.Y; po = Powloka(pl, kol(232, 226, 208), 0., .34); POM, ZIE = kol(226, 104, 22), kol(24, 74, 50)
    o = np.maximum(pier(pl, 12.55, 30), pier(pl, 11.75, 12.1)); qx, qy = X, Y - 1.0; q = np.hypot(qx, qy); gora = qy > 0; a = np.arctan2(qy, qx) / math.pi * 6; da = np.abs(a - np.round(a)) * math.pi / 6 * q
    kaw = gora & (da > .22) & (q < 5.0) & (q > .75) & (np.hypot(da - .8, q - 4.6) < 9); o = np.maximum(o, (gora & (q > 5.55) & (q < 6.6)).astype(np.float32)); o = np.maximum(o, kaw)
    zi = pl.napis("ORANŻADA", "TCB_____.TTF", 2.05, luk=8.75, kat=90, odst=.16); zi = np.maximum(zi, pl.napis("GAZOWANA · 0,33 l", "TCB_____.TTF", 1.3, luk=9.3, kat=270, dol=True, odst=.14))
    n = pl.napis("Fikusna", "BRUSHSCI.TTF", 4.3, 0, -4.1, obrot=5); zi = np.maximum(zi, n); pl.linia([(2.05, -.85), (2.95, .05)], [.35, .6], zi)
    pl.linia([(-5.6, -6.0), (0, -5.55), (5.9, -4.75)], [.12, .5, .15], zi)
    po.na(pl.druk(o, 201, .2, -.12) * .97, POM); po.na(pl.druk(zi, 205) * .96, ZIE); zuzycie(po, k, False, rdza=.5, rysy=1.0, otarcia=.6, brud=.55); return po


def kapsel2(pl, k):                                      # woda: granat na srebrzystej blasze
    X, Y = pl.X, pl.Y; f = szum(X, Y * .15, 4, 211) * .02; po = Powloka(pl, kol(188, 190, 190), .95, .33); po.k *= (1 + f)[..., None]; GR = kol(20, 52, 122)
    o = np.maximum(pier(pl, 11.5, 11.95), pier(pl, 12.9, 30))
    gory = np.max([h - np.abs(X - x) * s - .25 * np.abs(np.sin((X - x) * 2.6)) for x, h, s in ((-2.6, 6.1, .95), (2.5, 7.3, 1.05), (6.0, 4.7, .9), (-6.1, 4.3, .9))], 0); gm = (Y < gory) & (Y > 2.15) & (pl.R < 8.0)
    snieg = np.max([(Y > h - 1.7 + .5 * np.abs(((X - x) * 1.9) % 2 - 1)) & (np.abs(X - x) < (h - Y) / s - .32) for x, h, s in ((-2.6, 6.1, .95), (2.5, 7.3, 1.05))], 0) & (Y < gory - .5); o = np.maximum(o, gm & ~snieg)
    o = np.maximum(o, (np.abs(Y) < 1.65) & (pl.R < 11.0)); o *= 1 - pl.napis("WIERCHLANKA", "FRADMCN.TTF", 2.3, 0, -1.15, odst=.08, szer=.95)
    for i, y in enumerate((-2.9, -3.9, -4.9)): o = np.maximum(o, (np.abs(Y - y - .28 * np.sin(X * 2.1 + i)) < .19) & (np.abs(X) < 6.4 - i * 1.3))
    o = np.maximum(o, pl.napis("WODA MINERALNA", "FRADMCN.TTF", 1.75, luk=8.95, kat=90, odst=.16)); o = np.maximum(o, pl.napis("ZDROJOWA", "FRADMCN.TTF", 1.75, luk=8.8, kat=270, dol=True, odst=.2))
    po.na(pl.druk(o, 215) * .93, GR, .62, .36); zuzycie(po, k, False, rdza=.46, rysy=1.3, otarcia=.55, brud=.5); return po


def kapsel3(pl, k):                                      # cola: brąz i żółty na białym podkładzie, między farbami biała szpara
    X, Y = pl.X, pl.Y; po = Powloka(pl, kol(234, 226, 206), 0., .42); BR, ZO = kol(66, 22, 18), kol(238, 178, 38)
    gw = np.hypot(X - 6.1, Y - 5.0); gwi = gwiazda(X - 6.1, Y - 5.0, 2.7, 1.15, faza=1.35)
    a = np.arctan2(5.0 + 1.4 - Y, 6.1 + 2.6 - X); wx, wy = X - 6.1, Y - 5.0; u = -(wx * math.cos(.33) + wy * math.sin(.33)); v = wx * math.sin(.33) * -1 + wy * math.cos(.33) - .028 * u * u
    og = np.zeros_like(X)
    for c, w, d in ((.95, .42, 11.5), (0., .5, 14.), (-.95, .42, 12.)): og = np.maximum(og, (np.abs(v - c * (1 + u * .05)) < w * (1 - u / d)) & (u > 1.9) & (u < d) & (pl.R < 11.3))
    zo = np.maximum(np.maximum(gwi, og), pier(pl, 11.75, 12.2)); nk = pl.napis("KOMETA", "ROCKBI.TTF", 3.9, -.1, -2.5, odst=.0, szer=.8); nc = pl.napis("cola", "BRUSHSCI.TTF", 4.0, 3.2, -8.0, obrot=6)
    dr = pl.napis("NAPÓJ GAZOWANY", "TCB_____.TTF", 1.15, -3.3, -5.2, odst=.03, szer=.8)
    bialy = np.maximum(nk, 0); ob = rozmyj(np.maximum(zo, np.maximum(nc, dr)), .05 * pl.g) > .3; br = 1 - np.maximum(ob, bialy)
    po.na(pl.druk(np.maximum(np.maximum(zo, nc), dr), 221, .17, .1), ZO); po.na(pl.druk(br, 225) * .97, BR); zuzycie(po, k, False, rdza=.42, rysy=1.35, otarcia=.65, brud=.45); return po


def kapsel4(pl, k):                                      # piwo: czerń i czerwień na złotym lakierze
    X, Y = pl.X, pl.Y; po = Powloka(pl, ZLOTO, .9, .32); po.k *= (1 + .03 * szum(X, Y * .2, 3, 231))[..., None]; CZ, CR = kol(28, 24, 22), kol(158, 26, 24)
    cz = np.maximum(pier(pl, 11.65, 12.05), pier(pl, 7.75, 7.95) * (Y > .6)); Yb = Y - .6
    mur = (np.abs(X) < 2.3) & (Yb > .6) & (Yb < 4.4); gl = (np.abs(X) < 2.9) & (Yb >= 4.4) & (Yb < 5.3); bl = (np.abs(X) < 2.9) & (Yb >= 5.3) & (Yb < 6.3) & (np.abs(((X + .58) / 1.16) % 1 - .5) < .3)
    okno = ((np.abs(X) < .42) & (Yb > 2.2) & (Yb < 3.3)) | (np.hypot(X, Yb - 3.3) < .42); skrz = (np.abs(X) > 2.9) & (np.abs(X) < 5.6) & (Yb > .6) & (Yb < 2.6 + .7 * (np.abs(((np.abs(X) - 2.9) / .9) % 1 - .5) < .28))
    fuga = ((np.abs((Yb / .62) % 1) < .13) | (np.abs(((X + .31 * (np.floor(Yb / .62) % 2)) / 1.05) % 1) < .08)) & (np.hypot(X - 1.1, Yb - 2) > 1.5) & (X > -.6)
    cz = np.maximum(cz, (mur & ~okno & ~(fuga & mur)) | gl | bl | (skrz & (np.hypot(np.abs(X) - 4.2, Yb - .8) > .75)))
    cr = ((np.abs(Y + 1.55) < 2.15) & (pl.R < 10.6)).astype(np.float32); cr = np.maximum(cr, pier(pl, 12.7, 30)); ram = ((np.abs(Y + 1.55) < 2.15) & (np.abs(Y + 1.55) > 1.93) & (pl.R < 10.6))
    n = sm(rozmyj(pl.napis("Basztnik", "OLDENGL.TTF", 2.95, 0, -2.6, szer=1.12, odst=.06), .07 * pl.g), .22, .45); cz = np.maximum(cz, ram); cz = np.maximum(cz, pl.napis("PIWO JASNE", "GILB____.TTF", 1.7, luk=8.95, kat=90, odst=.18))
    cz = np.maximum(cz, pl.napis("PEŁNE", "GILB____.TTF", 1.7, luk=8.7, kat=270, dol=True, odst=.22))
    for s in (-1, 1): cz = np.maximum(cz, np.hypot(X - s * 9.1, Y + 5.0) < .38)
    cz = np.maximum(cz, pl.napis("12% e.w.", "GILB____.TTF", 1.15, 0, -6.4, odst=.06))
    po.na(pl.druk(cr * (1 - n), 233, -.18, .1) * .95, CR, .6, .36); po.na(pl.druk(cz, 237) * .95, CZ, .5, .4); zuzycie(po, k, False, rdza=.44, rysy=1.1, otarcia=.6, brud=.55); return po


def kapsel5(pl, k):                                      # kwas: zieleń na kremowym lakierze, kapsel przejechany przez auto
    X, Y = pl.X, pl.Y; po = Powloka(pl, kol(226, 212, 168), 0., .4); ZI = kol(38, 92, 44)
    o = np.maximum(pier(pl, 12.3, 30), pier(pl, 7.9, 8.2) * 0); kl = np.zeros_like(X)
    for s in (-1, 1):
        for i in range(8):
            t = math.radians(-58 + i * 11); r0 = 8.35; cx, cy = s * r0 * math.cos(t), r0 * math.sin(t) + .3
            for b in (-1, 1):
                a = math.atan2(math.cos(t), -s * math.sin(t)) + b * .5 * s; px, py = cx + .62 * b * math.cos(t) * s, cy + .62 * b * math.sin(t); u = (X - px) * math.cos(a) + (Y - py) * math.sin(a); v = -(X - px) * math.sin(a) + (Y - py) * math.cos(a)
                kl = np.maximum(kl, (u / .95) ** 2 + (v / (.36 * (1 - .3 * u))) ** 2 < 1)
                if i > 4: pl.linia([(px, py), (px + 1.6 * math.cos(a), py + 1.6 * math.sin(a))], .11, kl)
        t = np.radians(np.linspace(-84, 30, 14)); kl = np.maximum(kl, pl.linia(np.stack([s * 8.35 * np.cos(t), 8.35 * np.sin(t) + .3], -1), .2))
    o = np.maximum(o, kl * (pl.R < 9.75)); hz, sz = 3.9, .74; o = np.maximum(o, pl.napis("ZYTKO", "TCCEB.TTF", hz, 0, -2.0, odst=.06, szer=sz)); W, Wz = (bitmapa(t, "TCCEB.TTF", .06)[2] for t in ("ZYTKO", "Z")); o = np.maximum(o, np.hypot(X + (W - Wz) / 2 * hz * sz, Y - 2.75) < .52); o = np.maximum(o, pl.napis("KWAS CHLEBOWY", "TCB_____.TTF", 1.7, luk=9.75, kat=90, odst=.15))
    o = np.maximum(o, pl.napis("DOBRZE SCHŁODZIĆ", "TCB_____.TTF", 1.25, luk=9.75, kat=270, dol=True, odst=.15))
    po.na(pl.druk(o, 241) * .94, ZI, None, .42); X_ = pl.rysy(170, 6, .09, kier=.6, rozrzut=.16, rmax=18); E, R = zuzycie(po, k, False, rdza=.6, rysy=1.5, otarcia=.95, brud=.8, grzbiety=.95)
    m = sm(X_ * (.4 + .9 * fbm(X, Y, .25, 247, 3)), .25, .6); po.na(m * (1 - R), STAL, .9, .5, -.015); return po


def wierzch_prosty(kolor, metal, wzor=None, kw=None):   # wierzch kapsli wyścigowych (rzadko widoczny): jednobarwny lakier i prosty znak
    def f(pl, k):
        po = Powloka(pl, kolor, metal, .34)
        if wzor: wzor(pl, po)
        zuzycie(po, k, False, rdza=.5, rysy=1.2, otarcia=.6, brud=.5); return po
    return f


def w_gwiazda(pl, po): po.na(pl.druk(np.maximum(gwiazda(pl.X, pl.Y, 7., 2.9), pier(pl, 8.6, 9.2)), 251), kol(236, 226, 196), 0, .36)
def w_krople(pl, po): po.na(pl.druk(np.maximum(pier(pl, 9.4, 10.0), ((np.abs(pl.X) + np.abs(pl.Y)) < 6) & ((np.abs(pl.X) + np.abs(pl.Y)) > 4.2)), 253), kol(30, 60, 120), .6, .36)


def spod_blacha(pl, k, kolor=STAL, rdza=.45):
    po = Powloka(pl, kolor, .92, .38); po.k *= (1 + .03 * fbm(pl.X, pl.Y, .3, pl.z + 5))[..., None]; return po, dict(rdza=rdza, rysy=.7, otarcia=.0, brud=.6, grzbiety=.3)


def korek(po, wys=12.5):
    pl = po.pl; X, Y, R = pl.X, pl.Y, pl.R; x, y = X + .15 * szum(X, Y, 1.2, 301), Y + .15 * szum(X, Y, 1.2, 302); a, b, w = worley(x, y, 1.25, 303); c, d, w2 = worley(x, y, 2.9, 304)
    kk = mix(kol(150, 106, 66), kol(202, 160, 112), np.clip(.55 * w + .45 * w2, 0, 1)[..., None]); kk = kk * (1 + .1 * fbm(X, Y, 2.5, 305))[..., None]; M = 1 - sm(R, wys, wys + .12); sp = 1 - sm(b - a, .02, .13)
    po.na(M, kk, 0., .9); po.na(M * sp * .38 * (.6 + .6 * w), kol(98, 64, 40), None, None, -.03); po.na(M * (w2 > .93) * sm(d - c, .05, .3), kol(84, 54, 36), None, None, -.08); po.h += M * .035 * fbm(X, Y, 1.6, 307, 4)
    pr = sm(R, 8.6, 9.6) * (1 - sm(R, 11.3, 11.9)); po.na(M * pr * .35, kol(96, 62, 40)); po.na(M * sm(fbm(X, Y, .14, 309 + pl.z, 4), .05, .7) * .55, kol(78, 48, 34)); return M


def tworzywo(po, kolor=kol(206, 200, 184), wys=12.55):
    pl = po.pl; X, Y, R = pl.X, pl.Y, pl.R; M = 1 - sm(R, wys, wys + .12); po.na(M, kolor * (1 + .04 * fbm(X, Y, .3, 311))[..., None], 0., .46); po.na(M * sm(fbm(X, Y, .18, 313 + pl.z, 5), .1, .8) * .6, kol(150, 118, 76))
    po.na(M * pl.rysy(40, 2.5, .07, rmax=12) * .5, kol(120, 104, 84), None, None, -.01); return M


def spod(rodzaj, kolor=STAL):
    def f(pl, k): po, zu = spod_blacha(pl, k, kolor); zuzycie(po, k, True, **zu); (korek if rodzaj == "korek" else tworzywo)(po); return po
    return f


def papier(po, dp, kolor, z, M=None, kratka=False):
    """Papier z zeszytu: włókna, pożółkłe brzegi, zagniecenia, ewentualnie kratka 5 mm."""
    pl = po.pl; X, Y = pl.X, pl.Y; d = dp(X, Y) + .05 * szum(X, Y, 3, z); M = sm(-d, -.02, .04) if M is None else M; wl = fbm(X, Y, 4, z + 1, 3)
    po.na(M, kolor * (1 + .02 * wl)[..., None], 0., .86); po.h = mix(po.h, 0, M) + M * .008 * wl
    if kratka:
        a = math.radians(8); u, v = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
        for q in (u + 1.1, v + .4): po.na(M * sm(.075 - np.abs((q / 5 + .5) % 1 - .5) * 5, -.03, .03) * .5, kol(120, 130, 190))
    po.na(M * sm(d, -1.6, .1) * (.45 + .3 * fbm(X, Y, .5, z + 5)), kol(150, 116, 74)); po.na(M * sm(fbm(X, Y, .22, z + 7, 4), .15, .75) * .4, kol(164, 134, 92))
    zg = np.zeros_like(X); g = np.random.default_rng(z)
    for _ in range(5):
        t = g.uniform(0, 3.14); e = X * math.cos(t) + Y * math.sin(t) - g.uniform(-7, 7) + .25 * szum(X, Y, .5, z + 9); w = sm(szum(X, Y, .12, int(g.integers(400, 440))), -.1, .4); po.h -= M * w * .035 * np.exp(-(e / .16) ** 2); zg = np.maximum(zg, w * np.exp(-(e / .1) ** 2))
    po.na(M * zg * .3, kol(140, 116, 84)); po.na(M * np.clip(pl.rysy(26, 2.5, .1, rmax=11), 0, 1) * .25, kol(96, 80, 62)); return M


def maluj(po, M, kr, ziarno, kolor, wosk=.5):
    kryje = np.clip(kr * (1 - wosk * sm(ziarno, -.15, .55)), 0, 1) * M; po.na(kryje * .95, kolor * (1 + .06 * ziarno)[..., None], 0., .72, .006); return kryje


def atrament(po, M, m, kolor=kol(26, 40, 120)): po.na(m * M * (.86 + .14 * szum(po.pl.X, po.pl.Y, 6, 330)), kolor, 0, .55, -.012)


D6, D7, D8 = wielokat(61, 10.9), wielokat(74, 11.1, 13), wielokat(83, 8.6, 12)
CZE, NIE, ZIEL = kol(196, 38, 36), kol(34, 66, 158), kol(30, 124, 62)


def kapsel6(pl, k):                                      # Polska: kartka w kratkę, dół zamalowany czerwoną kredką
    X, Y = pl.X, pl.Y; po, zu = spod_blacha(pl, k, ZLOTO, .5); zuzycie(po, k, True, **zu); korek(po); M = papier(po, D6, kol(236, 230, 212), 340, kratka=True)
    kr, zi = kredka(pl, np.minimum(-1.3 - Y - .02 * X, -D6(X, Y) + .3), 17, z=1); maluj(po, M, kr, zi, CZE, .24)
    atrament(po, M, dlugopis(pl, "7", 5.0, -1.7, 3.6, .46, razy=2)); atrament(po, M, dlugopis(pl, "PĘDZIK", 2.75, -6.6, -.35, .36, .3, obrot=1.5)); pass
    atrament(po, M, pl.linia(krzywa([(-10.4, -1.2), (-4, -1.35), (3, -1.2), (10.5, -1.45)]), .2)); return po


def kapsel7(pl, k):                                      # Czechosłowacja: flaga flamastrami w ramce, numer i imię
    X, Y = pl.X, pl.Y; po, zu = spod_blacha(pl, k, STAL, .5); zuzycie(po, k, True, **zu); tworzywo(po); M = papier(po, D7, kol(232, 220, 190), 350); a = math.radians(-3); x, y = X * math.cos(a) + Y * math.sin(a), -X * math.sin(a) + Y * math.cos(a)
    pr = np.minimum(np.minimum(x + 7.2, 7.2 - x), np.minimum(y + 3.9, 4.1 - y)); tr = np.minimum(np.minimum(x + 7.2, (.1 - x) - np.abs(y - .1) * 1.75), 9) * .85
    kr, zi = kredka(pl, np.minimum(np.minimum(pr, .1 - y), -tr), 4, .5, .66, 3, .14); maluj(po, M, kr, zi, kol(204, 34, 40), .22); kr, zi = kredka(pl, np.minimum(tr, pr), 62, .5, .66, 5, .14); maluj(po, M, kr, zi, NIE, .22)
    L = lambda *p: atrament(po, M, pl.linia(np.vstack([krzywa([(px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)) for px, py in q]) for q in p]), .22), kol(30, 30, 44))
    L([(-7.4, 4.1), (0, 4.2), (7.3, 4.05)]); L([(7.2, 4.3), (7.1, 0), (7.25, -4.1)]); L([(7.4, -3.95), (0, -3.85), (-7.3, -4.0)]); L([(-7.2, -4.2), (-7.25, 0), (-7.15, 4.3)]); L([(-7.2, 4.1), (.15, .1)]); L([(.15, .1), (-7.2, -3.9)]); L([(.1, .1), (7.2, .05)])
    atrament(po, M, dlugopis(pl, "12", 3.6, -2.1, 5.2, .42, .3, razy=2), kol(30, 30, 44)); atrament(po, M, dlugopis(pl, "HONZIK", 2.6, -5.7, -7.6, .36, .3, obrot=-1), kol(30, 30, 44)); return po


def kapsel8(pl, k):                                      # Włochy: papierek wciśnięty w żółtą plastelinę
    X, Y = pl.X, pl.Y; po, zu = spod_blacha(pl, k, STAL, .55); zuzycie(po, k, True, **zu); wal, pap = plastelina(D8); d = D8(X, Y); W, P = wal(X, Y), np.where(d < 0, pap(X, Y), 0); poz = np.maximum(W, P)
    zb = -srodek(X.astype(float), -Y.astype(float), k)[..., 2] + BLACHA / 2; A = sm(poz - zb, -.14, .0).astype(np.float32); f = fbm(X, Y, .5, 361, 4)
    pk = mix(kol(196, 138, 38), kol(218, 166, 62), np.clip(.5 + .5 * f, 0, 1)[..., None])
    po.na(A, pk, 0., .68); po.h *= 1 - A; po.na(A * sm(fbm(X, Y, 1.7, 371, 3), .8, .95) * .7, kol(60, 54, 48), None, .8); po.r += A * .08 * f
    for o in PALCE:                                                                      # linie papilarne w odciskach
        u, v, g = odcisk(X, Y, o); q = np.sqrt(((u + .55) * o[3]) ** 2 * .38 + (v * o[4]) ** 2 * 1.5) + .3 * szum(X, Y, .35, 375); g2 = sm(g, .25, .6) * A; po.h += g2 * .02 * np.sin(q * 2 * math.pi / .55); po.na(g2 * (.5 - .5 * np.sin(q * 2 * math.pi / .55)) * .3, kol(128, 84, 28), None, .55)
    po.h += A * (.02 * fbm(X, Y, 1.5, 377, 3) - .03 * pl.rysy(22, 2.2, .14)); Mp = sm(P - W, .0, .05) * sm(-d, 0, .05); papier(po, D8, kol(234, 226, 204), 380, Mp)
    a = math.radians(4); x = X * math.cos(a) + Y * math.sin(a); g = -d + .3; kr, zi = kredka(pl, np.minimum(-2.9 - x, g), 78, z=7); maluj(po, Mp, kr, zi, ZIEL, .24); kr, zi = kredka(pl, np.minimum(x - 2.8, g), 97, z=8); maluj(po, Mp, kr, zi, CZE, .5)
    atrament(po, Mp, dlugopis(pl, "3", 6.6, -1.9, -3.3, .62, razy=2), kol(24, 24, 34)); c = np.exp(-(np.clip(d + .9 + .3 * f, 0, 9) / .5) ** 2) * Mp; po.na(Mp * sm(fbm(X, Y, .7, 385, 4) + sm(d, -3, 0) * .7, .75, 1.15) * .4, kol(206, 160, 70)); return po


# =================================================================== 6. lista kapsli
wk, wp = wkladka(1.25), pcv; _w8, _p8 = plastelina(D8)
def _w8L(x, y): return np.maximum(_w8(x, y), np.where(D8(x, y) < 0, _p8(x, y), 0)) * (np.hypot(x, y) < 17)
# zgięcia: (kierunek st., odległość od środka mm, kąt st., łagodność mm); odgięcia kołnierza: (kierunek, o ile st., szerokość st.); wgniecenia: (x, y, promień, głębokość) mm
KAPSLE = [
    dict(tytul="Oranżada Fikuśna", opis="Kapsel od oranżady. Jeszcze trochę pachnie latem.", mat=(kapsel1, spod("korek", ZLOTO)), spod=False, z=1.3, psi=72, nier=4, A=.7, zgiecia=[(-60, 1.5, 13, 2.2)], odgiecia=[(-60, 16, 26), (120, 6, 40)], wgniecenia=[(-.8, 1.6, 2.2, .28)], wklad=wk),
    dict(tytul="Wierchlanka", opis="Srebrny kapsel od wody mineralnej, z górami na wierzchu.", mat=(kapsel2, spod("pcv")), spod=False, z=2.1, los=122, psi=74, nier=3, A=.7, zgiecia=[(200, 3., 9, 1.8)], odgiecia=[(200, 20, 22)], wgniecenia=[(1.5, -.4, 1.6, .22), (7, 7, 2.2, .2)], wklad=wp),
    dict(tytul="Kometa Cola", opis="Kometa Cola, rarytas. Za taki dają dwa zwykłe.", mat=(kapsel3, spod("pcv")), spod=False, z=3.7, psi=73, nier=4, A=.7, zgiecia=[(35, .5, 18, 1.6)], odgiecia=[(35, 18, 24), (215, 5, 50)], wgniecenia=[(-2.2, -1.4, 1.8, .35)], wklad=wp),
    dict(tytul="Piwo Basztnik", opis="Złoty kapsel z basztą, znaleziony pod ławką.", mat=(kapsel4, spod("korek", ZLOTO)), spod=False, z=4.4, psi=75, nier=3, A=.7, zgiecia=[(100, 4.5, 14, 1.8)], odgiecia=[(100, 22, 20)], wgniecenia=[(-.5, 1., 1.5, .25), (-8, -5, 2.6, .3)], wklad=wk),
    dict(tytul="Kwas chlebowy Żytko", opis="Przejechany przez auto. Płaski, za to najlepiej się ślizga.", mat=(kapsel5, spod("pcv")), spod=False, z=5.9, psi=36, nier=12, A=.62, nierA=.3, zab=.45, zgiecia=[(150, -4, 4, 3), (60, 6, -5, 2)], odgiecia=[(20, 12, 30), (170, -22, 28), (290, 8, 25)], wgniecenia=[(3, 4, 2.4, .3), (-6, -3, 2.8, .35), (5, -7, 2, .3)], wklad=lambda x, y: .6 * pcv(x, y)),
    dict(tytul="Pędzik, Polska", opis="Zawodnik z numerem 7. Biało-czerwony, wygrał niejeden wyścig.", mat=(wierzch_prosty(kol(168, 34, 30), 0., w_gwiazda), kapsel6), spod=True, z=6.2, psi=74, nier=3, A=.7, zgiecia=[(250, 5, 8, 2)], odgiecia=[(250, 16, 22)], wgniecenia=[(1, 2, 1.8, .2)], wklad=z_papierem(wk, D6, 6), promien=D6.promien),
    dict(tytul="Honzik, Czechosłowacja", opis="Numer 12, flaga flamastrami. Zawsze wypadał na zakręcie.", mat=(wierzch_prosty(ZLOTO, .9), kapsel7), spod=True, z=7.7, psi=73, nier=4, A=.7, zgiecia=[(20, 6, 10, 1.8)], odgiecia=[(20, 20, 20), (190, 7, 30)], wgniecenia=[(-2, 1, 1.8, .2)], wklad=z_papierem(wkladka(1.05, .1), D7, 7), promien=D7.promien),
    dict(tytul="Trójka, Włochy", opis="Dociążony plasteliną, żeby nie wylatywał z trasy. Widać odciski palców.", mat=(wierzch_prosty(STAL * 1.05, .92, w_krople), kapsel8), spod=True, z=8.5, psi=74, nier=3, A=.7, zgiecia=[(140, 7, 6, 2)], odgiecia=[(140, 14, 22), (330, 7, 30)], wgniecenia=[(0, -2, 1.8, .2)], wklad=_w8L, miekko=.5, promien=D8.promien),
]

# =================================================================== 7. siatka lekka
ATL = 1792; DUZY, MALY = 298, 122                       # bok atlasu koloru; połowa boku wysepki widocznej i ukrytej [px]
CD = [(298 + 598 * (i % 3), 298 + 598 * (i // 3)) for i in range(8)]
CM = [(596, 596), (1194, 596), (596, 1194), (1194, 1194), (1666, 1666), (1666, 1412), (1412, 1666), (1412, 1412)]


def pierscienie(k, spod):
    """(promień albo funkcja kąta, liczba podziałów); pierwszy to środek, ostatni krawędź."""
    pok = k["spod"] == spod
    if not spod: return [(0, 1), (4.5, 21), (9, 42), (12.3, 42), (13.5, 63), (14.8, 84), (17, 126), (S_K, 168)] if pok else [(0, 1), (6.5, 21), (12.3, 42), (13.6, 42), (15.4, 84), (S_K, 168)]
    if not pok: return [(0, 1), (8, 21), (12.3, 42), (12.68, 42), (14., 42), (15.6, 84), (S_K, 168)]
    p = k["promien"]; w = lambda d: (lambda th: p(th) + d)
    if k.get("miekko"): return [(0, 1), (4.5, 21), (w(-1.6), 42), (w(.35), 63), (11.2, 63), (13.4, 63), (15.2, 84), (17, 126), (S_K, 168)]
    return [(0, 1), (5, 21), (w(-2.2), 42), (w(-.04), 63), (w(.14), 63), (13.2, 63), (14.7, 84), (17, 126), (S_K, 168)]


def pas(a, b, ta, tb):
    """Trójkąty między dwoma pierścieniami o różnych podziałach (a - wewnętrzny); ta, tb - rosnące kąty wierzchołków."""
    na, nb = len(ta), len(tb); F = []; i = j = 0
    if na == 1: return [(a, b + q, b + (q + 1) % nb) for q in range(nb)]
    A = np.append(ta, ta[0] + 2 * math.pi); B = np.append(tb, tb[0] + 2 * math.pi)
    while i < na or j < nb:
        if i >= na or (j < nb and B[j + 1] + B[j] <= A[i + 1] + A[i]): F.append((a + i % na, b + j, b + (j + 1) % nb)); j += 1
        else: F.append((a + i, b + j % nb, a + (i + 1) % na)); i += 1
    return F


def katy(n, k):
    """Kąty wierzchołków pierścienia: grzbiet karbu dostaje kilka wierzchołków, żeby ząbek był zaokrąglony, a nie szpiczasty."""
    if n % N_K or n == N_K: return np.arange(n) / n * 2 * math.pi
    f = {2: (0, 180), 3: (0, 120, 240), 4: (-34, 34, 125, 235), 6: (-30, 30, 84, 146, 214, 276), 8: (-38, -13, 13, 38, 88, 146, 214, 272)}[n // N_K]; cel = np.radians((np.arange(N_K)[:, None] * 360. + f).ravel()); th = cel / N_K; z0 = k["z"]
    for _ in range(12): th = (cel - .22 * np.sin(3 * th + z0) - .16 * np.sin(5 * th + 2.1 * z0)) / N_K
    return th


def siatka(k):
    """Zwraca wierzchołki, trójkąty, normalne i UV (mm na krążku) na narożnik oraz stronę trójkąta."""
    P, N, UV, F, ST = [], [], [], [], []; o = 0
    for spod in (False, True):
        pr = pierscienie(k, spod); pocz = []; kt = []
        if not spod: pr = pr + [(S_K + .45, 168)]
        for r, n in pr:
            th = katy(n, k); th = -th[::-1] if spod else th; r = r(th) if callable(r) else np.full(n, float(r)); X, Y = r * np.cos(th), r * np.sin(th); Q = np.maximum(np.hypot(X, Y), 1e-9); r1 = np.minimum(r, S_K - .15) / Q
            nn = norm(X * r1, Y * r1, k, spod); P.append(pow_(X, Y, k, spod)); 
            if r[0] >= S_K:                                                       # rant: normalna pośrednia między ścianką a krawędzią
                x, y = X * S_K / Q, Y * S_K / Q; e = nrm(pow_(x * .995, y * .995, k, spod) - pow_(x * .97, y * .97, k, spod)); nn = nrm((norm(X * r1, -Y * r1, k, True) if r[0] > S_K else nn) + e)
            N.append(nn); UV.append(np.stack([X, Y], -1)); pocz.append(o); kt.append(th); o += n
        for i in range(len(pr) - 1): f = pas(pocz[i], pocz[i + 1], kt[i], kt[i + 1]); F += f; ST += [spod] * len(f)
    P[-1] = P[len(pierscienie(k, False))][::-1].copy()                          # wspólna krawędź obu stron, bez szpary
    P, N, UV, F, ST = np.vstack(P), np.vstack(N), np.vstack(UV), np.array(F), np.array(ST); a, b = UV[F[:, 1]] - UV[F[:, 0]], UV[F[:, 2]] - UV[F[:, 0]]; assert (a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).min() > 1e-4, "odwrócony trójkąt w UV"; return P, F, N, UV, ST


def normalne(pl, P, F, N, UV, H):
    """Mapa normalnych w układzie stycznym liczonym tak jak w three.js (pochodne UV i interpolowana normalna)."""
    n = pl.n; O = np.zeros((n, n, 3), np.float32); O[..., 2] = 1; Hn = H
    for f in F:
        t = np.stack([(UV[f, 0] + POL) * pl.g, (POL - UV[f, 1]) * pl.g], -1); j0, i0 = np.maximum(np.floor(t.min(0)).astype(int) - 3, 0); j1, i1 = np.minimum(np.ceil(t.max(0)).astype(int) + 4, n); q = bary(t, i0, i1, j0, j1)
        if q is None: continue
        zew = np.hypot(*UV[f].T).max() > S_K + .1 or np.hypot(*UV[f].T).max() > S_K - .01; e = -4. / max(np.ptp(t, 0).min(), 4) if zew else -1e-3; m = (q[0] >= e) & (q[1] >= e) & (q[2] >= e)
        if zew: m &= ~pl.zaj[i0:i1, j0:j1] | ((q[0] >= -1e-3) & (q[1] >= -1e-3) & (q[2] >= -1e-3))
        if not m.any(): continue
        w = np.clip(np.stack([x[m] for x in q], -1), 0, 1); nn = nrm(w @ N[f]); hh = Hn[i0:i1, j0:j1][m]; d1, d2 = P[f[1]] - P[f[0]], P[f[2]] - P[f[0]]; (u1, v1), (u2, v2) = UV[f[1]] - UV[f[0]], UV[f[2]] - UV[f[0]]
        # styczna i bistyczna: gradienty u i v na trójkącie, prostopadłe do normalnej interpolowanej
        D = u1 * v2 - u2 * v1; s = 1. if D > 0 else -1.; T = (np.cross(d2, nn) * -u1 + np.cross(d1, nn) * u2) * 1.; T = np.cross(d2, nn) * u1 - np.cross(d1, nn) * u2; B = np.cross(d2, nn) * v1 - np.cross(d1, nn) * v2
        ng = np.cross(d1, d2); zn = np.sign((nn @ ng))[:, None]; T, B = T * zn, B * zn; sk = 1 / np.sqrt(np.maximum(np.maximum((T * T).sum(-1), (B * B).sum(-1)), 1e-20))[:, None]; T, B = T * sk, B * sk
        c = (hh * nn).sum(-1); ht, hb = (hh * T).sum(-1), (hh * B).sum(-1); a, b, g = (T * T).sum(-1), (T * B).sum(-1), (B * B).sum(-1); de = np.maximum(a * g - b * b, 1e-9)
        o = nrm(np.stack([(g * ht - b * hb) / de, (a * hb - b * ht) / de, np.maximum(c, .34)], -1)); S = O[i0:i1, j0:j1]; S[m] = o; pl.zaj[i0:i1, j0:j1] |= m
    return O


def okluzja(k):
    """Przesłonięcie nieba liczone promieniami z samego kapsla; zwraca funkcję (plansza, spod) -> mapa."""
    rr = np.concatenate([np.linspace(.3, 11.8, 9), np.linspace(12.3, S_K, 14)]); nt = 126; th = np.arange(nt) / nt * 2 * math.pi; R, T = np.meshgrid(rr, th, indexing="ij"); V, F, o = [], [], 0
    for sp in (False, True):
        V.append(pow_(R * np.cos(T), R * np.sin(T), k, sp).reshape(-1, 3))
        for i in range(len(rr) - 1):
            for j in range(nt): j1 = (j + 1) % nt; F.append((o + i * nt + j, o + (i + 1) * nt + j, o + (i + 1) * nt + j1, o + i * nt + j1))
        o += R.size
    B = BVHTree.FromPolygons(np.vstack(V).tolist(), F); g = np.random.default_rng(5); m = 40; u = (np.arange(m) + .5) / m; ph = np.arange(m) * 2.39996; K = np.stack([np.sqrt(u) * np.cos(ph), np.sqrt(u) * np.sin(ph), np.sqrt(1 - u)], -1); W = {}
    for sp in (False, True):
        P = pow_(R * np.cos(T), R * np.sin(T), k, sp); N = norm(R * np.cos(T), R * np.sin(T), k, sp); A = np.ones(R.shape)
        for i in range(R.shape[0]):
            for j in range(0, nt, 2):
                n = N[i, j]; t = nrm(np.cross(n, (0, 0, 1.) if abs(n[2]) < .9 else (1., 0, 0))); D = K @ np.stack([t, np.cross(n, t), n]); p = Vector(P[i, j] + n * .08); A[i, j] = 1 - sum(B.ray_cast(p, Vector(d), 25.)[0] is not None for d in D) / m
        A[:, 1::2] = (A[:, ::2] + np.roll(A[:, ::2], -1, 1)) / 2; W[sp] = A

    def mapa(pl, sp):
        A = np.hstack([W[sp], W[sp][:, :1]]); i = np.interp(pl.R, rr, np.arange(len(rr))); j = (pl.T % (2 * math.pi)) / (2 * math.pi) * nt; a, b = np.minimum(i.astype(int), len(rr) - 2), np.minimum(j.astype(int), nt - 1); p, q = i - a, j - b
        return ((A[a, b] * (1 - p) + A[a + 1, b] * p) * (1 - q) + (A[a, b + 1] * (1 - p) + A[a + 1, b + 1] * p) * q).astype(np.float32)
    return mapa


def zmniejsz(a, r): n = a.shape[0] // r; return a.reshape((n, r, n, r) + a.shape[2:]).mean((1, 3))


def wklej(A, a, cx, cy, pol):
    """Wkleja wysepkę (kwadrat) w atlas, tylko w obrębie jej koła z zapasem na mipmapy."""
    n = a.shape[0]; y, x = np.mgrid[:n, :n] + .5; m = np.hypot(x - n / 2, y - n / 2) < pol; S = A[cy - n // 2:cy + n // 2, cx - n // 2:cx + n // 2]; S[m] = a[m]


def zapisz(sc, a, jak, pod="4:2:0"):
    a = np.ascontiguousarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)); sp = oiio.ImageSpec(a.shape[1], a.shape[0], 3, "uint8")
    if sc.endswith("jpg"): sp.attribute("Compression", f"jpeg:{jak}"); sp.attribute("jpeg:subsampling", pod); sp.attribute("jpeg:progressive", 1)
    o = oiio.ImageOutput.create(sc); assert o.open(sc, sp), oiio.geterror(); o.write_image(a); o.close()


def buduj():
    bpy.ops.wm.read_factory_settings(use_empty=True); tmp = tempfile.mkdtemp(prefix="kapsle_"); KOL = np.ones((ATL, ATL, 3), np.float32) * kol(140, 118, 92); NRM = np.ones((ATL // 2, ATL // 2, 3), np.float32) * (.5, .5, 1); ORM = np.ones((ATL // 2, ATL // 2, 3), np.float32) * (1, .6, .3); S = []
    for k in KAPSLE: [k["mat"][sp](Plotno(48, 1), k) for sp in (0, 1)]              # litery trzeba przygotować w głównym wątku

    def jeden(i):
        k = KAPSLE[i]; P, F, N, UV, ST = siatka(k); ok = okluzja(k)
        for sp in (False, True):
            pok = k["spod"] == sp; pol = DUZY if pok else MALY; cx, cy = (CD if pok else CM)[i]; pl = Plotno(pol * 4, k.get("los", 20 + i * 2) + sp); po = k["mat"][sp](pl, k); a = pow_(pl.X, pl.Y, k, sp); h = 1 / pl.g; hm = rozmyj(po.h, .8)
            # dokładna normalna: pochodne położenia plus gradient mikrowysokości
            dx = (np.roll(a, -1, 1) - np.roll(a, 1, 1)) / (2 * h); dy = (np.roll(a, 1, 0) - np.roll(a, -1, 0)) / (2 * h); n0 = nrm(np.cross(dx, dy)); gx = (np.roll(hm, -1, 1) - np.roll(hm, 1, 1)) / (2 * h); gy = (np.roll(hm, 1, 0) - np.roll(hm, -1, 0)) / (2 * h)
            n1 = nrm(n0 - gx[..., None] * nrm(dx) - gy[..., None] * nrm(dy)); pl.zaj = np.zeros(pl.X.shape, bool); fi = F[ST == sp]; o = normalne(pl, P, fi, N, UV, n1); o = nrm(zmniejsz(o, 4))
            ao = ok(pl, sp); szcz = np.clip(1 - 9 * np.clip(rozmyj(po.h, .15 * pl.g) - po.h, 0, .05), .5, 1); ao = np.clip(ao * szcz, 0, 1); c2, c4 = zmniejsz(po.k, 2), None; orm = zmniejsz(np.stack([ao, np.clip(po.r, .2, 1), np.clip(po.m, 0, 1)], -1), 4)
            zap = pol * 19.75 / POL + (5 if pok else 4); wklej(KOL, np.clip(c2, 0, 1), cx, cy, zap); wklej(NRM, o * .5 + .5, cx // 2, cy // 2, zap / 2); wklej(ORM, orm, cx // 2, cy // 2, zap / 2)
        uv = np.zeros((len(F), 3, 2)); 
        for sp in (False, True): pok = k["spod"] == sp; pol = DUZY if pok else MALY; cx, cy = (CD if pok else CM)[i]; q = UV[F[ST == sp]] * pol / POL; uv[ST == sp] = np.stack([(cx + q[..., 0]) / ATL, 1 - (cy - q[..., 1]) / ATL], -1)
        if k["spod"]: P, N = P * (1, -1, -1), N * (1, -1, -1)
        P = P - (P.max(0) + P.min(0)) / 2; log(f"kapsel_{i + 1}", k["tytul"], "-", len(F), "trójkątów", np.round(np.ptp(P, 0), 1), "mm"); return P / 1000, F, N, uv
    with ThreadPoolExecutor(4) as w: S = list(w.map(jeden, range(8)))
    if args.robocze: os.makedirs(args.robocze, exist_ok=True); [zapisz(os.path.join(args.robocze, n), a, 0) for n, a in (("kolor.png", KOL), ("normalne.png", NRM), ("orm.png", ORM))]
    pliki = [os.path.join(tmp, n) for n in ("kapsle_kolor.jpg", "kapsle_normalne.jpg", "kapsle_orm.jpg")]; zapisz(pliki[0], KOL, 57); zapisz(pliki[1], NRM, 82, "4:4:4"); zapisz(pliki[2], ORM, 61, "4:4:4"); log("tekstury:", [os.path.getsize(p) // 1024 for p in pliki], "KB")
    mat = material(pliki); obs = []
    for i, (P, F, N, uv) in enumerate(S):
        me = bpy.data.meshes.new(f"kapsel_{i + 1}"); q, inv = np.unique(np.round(P, 8), axis=0, return_inverse=True); inv = inv.ravel(); G = inv[F]; me.from_pydata(q.tolist(), [], G.tolist()); me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.reshape(-1).astype(np.float32)); me.materials.append(mat)
        me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); assert not me.validate(), "zepsuta siatka"; me.normals_split_custom_set(N[F].reshape(-1, 3).tolist()); ob = bpy.data.objects.new(f"kapsel_{i + 1}", me); ob["tytul"] = KAPSLE[i]["tytul"]; ob["opis"] = KAPSLE[i]["opis"]; bpy.context.scene.collection.objects.link(ob); obs.append(ob)
    glb = os.path.join(args.out, "kapsle_gra.glb"); bpy.ops.object.select_all(action="SELECT")
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=True, export_yup=True, export_tangents=False, export_animations=False, export_skins=False, export_morph=False, export_extras=False, export_image_format="AUTO"); odchudz(glb); log("GLB", round(os.path.getsize(glb) / 1e6, 3), "MB")
    if not args.bez_blend:
        scena([(o, (((i % 4) - 1.5) * .043, (.5 - i // 4) * .043)) for i, o in enumerate(obs)]); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, "kapsle.blend"), compress=True); log("kapsle.blend", round(os.path.getsize(os.path.join(args.out, "kapsle.blend")) / 1e6, 2), "MB")
        b1 = os.path.join(args.out, "kapsle.blend1"); os.path.exists(b1) and os.remove(b1)
    shutil.rmtree(tmp, ignore_errors=True)


def odchudz(glb):
    """UV jako znormalizowane uint16 (zwykły glTF 2.0, bez rozszerzeń) - mniej bajtów na wierzchołek."""
    d = open(glb, "rb").read(); n = struct.unpack("<I", d[12:16])[0]; J = json.loads(d[20:20 + n]); B = d[28 + n:]; uv = {m_["attributes"]["TEXCOORD_0"] for m in J["meshes"] for m_ in m["primitives"]}; gdzie = {a["bufferView"]: i for i, a in enumerate(J["accessors"])}; o = b""
    for i, v in enumerate(J["bufferViews"]):
        b = B[v.get("byteOffset", 0):v.get("byteOffset", 0) + v["byteLength"]]; a = gdzie.get(i)
        if a in uv: q = np.frombuffer(b, "<f4"); assert q.min() >= 0 and q.max() <= 1; b = np.round(q * 65535).astype("<u2").tobytes(); A = J["accessors"][a]; A.update(componentType=5123, normalized=True); A.pop("min", 0); A.pop("max", 0)
        v["byteOffset"] = len(o); v["byteLength"] = len(b); o += b + bytes(-len(b) % 4)
    J["buffers"][0]["byteLength"] = len(o); j = json.dumps(J, separators=(",", ":"), ensure_ascii=False).encode(); j += b" " * (-len(j) % 4)
    open(glb, "wb").write(struct.pack("<4sIII4s", b"glTF", 2, 28 + len(j) + len(o), len(j), b"JSON") + j + struct.pack("<I4s", len(o), b"BIN\0") + o)


def material(pliki):
    m = bpy.data.materials.new("Kapsle"); m.use_nodes = True; nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); T = []
    for i, p in enumerate(pliki):
        im = bpy.data.images.load(p); im.pack(); im.name = os.path.splitext(os.path.basename(p))[0]; t = nt.nodes.new("ShaderNodeTexImage"); t.image = im; t.location = (-700, 300 - 300 * i); T.append(t)
        if i: im.colorspace_settings.name = "Non-Color"
    nt.links.new(T[0].outputs[0], b.inputs["Base Color"]); nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(T[1].outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
    s = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(T[2].outputs[0], s.inputs[0]); nt.links.new(s.outputs[1], b.inputs["Roughness"]); nt.links.new(s.outputs[2], b.inputs["Metallic"])
    g = bpy.data.node_groups.new("glTF Material Output", "ShaderNodeTree"); g.interface.new_socket("Occlusion", in_out="INPUT", socket_type="NodeSocketFloat"); w = nt.nodes.new("ShaderNodeGroup"); w.node_tree = g; nt.links.new(s.outputs[0], w.inputs["Occlusion"]); m.use_backface_culling = True; return m


# =================================================================== 8. scena pokazowa i kontrola GLB
def scena(ustaw, seed=3):
    """Śnieg, niska ciepła lampa sodowa i chłodne niebo. ustaw: [(obiekt, (x, y))] w metrach."""
    sc = bpy.context.scene; g = np.random.default_rng(seed); n = 260; L = .34; t = np.linspace(-L, L, n); X, Y = np.meshgrid(t, t); mm = 1000.; H = (1.2 * fbm(X * mm, Y * mm, .02, 501, 3) + .55 * fbm(X * mm, Y * mm, .11, 503, 4)) / mm
    for o, (x, y) in ustaw: d = np.hypot(X - x, Y - y); r = max(o.dimensions[:2]) / 2; w = sm(d, r - .003, r + .005); H = H * w - .004 * (1 - w) + .0014 * np.exp(-((d - r - .004) / .003) ** 2)
    me = bpy.data.meshes.new("Snieg"); idx = np.arange(n * n).reshape(n, n); q = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4); me.from_pydata(np.stack([X, Y, H], -1).reshape(-1, 3).tolist(), [], q.tolist()); me.polygons.foreach_set("use_smooth", np.ones(len(q), bool)); ob = bpy.data.objects.new("Snieg", me); sc.collection.objects.link(ob)
    m = bpy.data.materials.new("Snieg"); m.use_nodes = True; nt = m.node_tree; b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (.8, .84, .9, 1); b.inputs["Roughness"].default_value = .6; b.inputs["Subsurface Weight"].default_value = .6; b.inputs["Subsurface Radius"].default_value = (.002, .0025, .003); b.inputs["Subsurface Scale"].default_value = 1.
    no = nt.nodes.new("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 1800; no.inputs["Detail"].default_value = 5; tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], no.inputs["Vector"]); bu = nt.nodes.new("ShaderNodeBump"); bu.inputs["Distance"].default_value = .0005; bu.inputs["Strength"].default_value = .6; nt.links.new(no.outputs[0], bu.inputs["Height"]); nt.links.new(bu.outputs[0], b.inputs["Normal"]); me.materials.append(m)
    for o, (x, y) in ustaw: o.rotation_mode = "XYZ"; o.rotation_euler = (math.radians(g.uniform(2, 7)), math.radians(g.uniform(-4, 4)), math.radians(g.uniform(-9, 9))); R = np.array(o.rotation_euler.to_matrix()); o.location = (x, y, -(np.array([v.co for v in o.data.vertices]) @ R.T)[:, 2].min() - .0012)
    def lampa(nazwa, typ, poz, cel, moc, kolr, rozm):
        l = bpy.data.lights.new(nazwa, typ); l.energy = moc; l.color = kolr; l.size = rozm; o = bpy.data.objects.new(nazwa, l); o.location = poz; o.rotation_euler = (Vector(cel) - Vector(poz)).to_track_quat("-Z", "Y").to_euler(); sc.collection.objects.link(o)
    lampa("Lampa_sodowa", "AREA", (-.75, .55, .62), (0, 0, 0), 7.0, (1, .6, .27), .14); lampa("Okno", "AREA", (.7, .8, .5), (0, 0, 0), .9, (1, .72, .42), .3); lampa("Niebo", "AREA", (.2, -.6, 1.1), (0, 0, 0), .45, (.55, .7, 1), .8)
    w = bpy.data.worlds.new("Noc"); w.use_nodes = True; bg = next(x for x in w.node_tree.nodes if x.type == "BACKGROUND"); bg.inputs[1].default_value = 1.; nt = w.node_tree; tc = nt.nodes.new("ShaderNodeTexCoord"); se = nt.nodes.new("ShaderNodeSeparateXYZ"); ra = nt.nodes.new("ShaderNodeValToRGB"); nt.links.new(tc.outputs["Generated"], se.inputs[0]); nt.links.new(se.outputs[2], ra.inputs[0]); nt.links.new(ra.outputs[0], bg.inputs[0]); sc.world = w
    e = ra.color_ramp.elements; e[0].position = 0; e[0].color = (.16, .1, .055, 1); e[1].position = 1; e[1].color = (.03, .04, .07, 1); x = e.new(.35); x.color = (.1, .075, .06, 1); x = e.new(.6); x.color = (.035, .04, .06, 1)


def kamera(poz, cel, mm_, f=None):
    c = bpy.data.cameras.new("Kamera"); c.lens = mm_; c.clip_start = .005; o = bpy.data.objects.new("Kamera", c); o.location = poz; o.rotation_euler = (Vector(cel) - Vector(poz)).to_track_quat("-Z", "Y").to_euler(); bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera = o
    if f: c.dof.use_dof = True; c.dof.focus_distance = (Vector(cel) - Vector(poz)).length; c.dof.aperture_fstop = f


def kontrola(glb, kat):
    os.makedirs(kat, exist_ok=True)
    for uj in args.ujecia.split(","):
        bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb); obs = sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name); assert len(obs) == 8
        if uj == args.ujecia.split(",")[0]:
            for o in obs:
                me = o.data; me.calc_loop_triangles(); V = np.array([v.co for v in me.vertices]); q, inv = np.unique(np.round(V, 7), axis=0, return_inverse=True); inv = inv.ravel(); F = inv[np.array([t.vertices for t in me.loop_triangles])]; E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); kr = {}
                for a, b in E: kr[a, b] = kr.get((a, b), 0) + 1
                zle = sum(1 for (a, b), n in kr.items() if n != 1 or kr.get((b, a)) != 1); obj = np.einsum("ij,ij->i", q[F[:, 0]], np.cross(q[F[:, 1]], q[F[:, 2]])).sum() / 6 * 1e9
                fn = np.cross(q[F[:, 1]] - q[F[:, 0]], q[F[:, 2]] - q[F[:, 0]]); cn = np.array([c.vector for c in me.corner_normals]).reshape(-1, 3, 3).mean(1); odw = int((np.einsum("ij,ij->i", fn, cn) <= 0).sum()); sr = (V.max(0) + V.min(0)) / 2 * 1000
                log(o.name, "trojkaty", len(F), "wierzcholki", len(V), "wymiary mm", np.round(np.ptp(V, 0) * 1000, 1), "srodek", np.round(sr, 3), "krawedzie nieszczelne", zle, "objetosc blachy mm3", round(float(obj)), "normalne przeciw sciance", odw, "obrot/skala", [round(x, 4) for x in o.matrix_world.to_euler()], [round(x, 4) for x in o.scale], "mat", [m.name for m in me.materials])
        sc = bpy.context.scene; r = sc.render; sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices(); [setattr(d, "use", d.type == "OPTIX") for d in pr.devices]; sc.cycles.device = "GPU"; sc.cycles.samples = 96; sc.cycles.use_denoising = True; r.resolution_x, r.resolution_y, r.resolution_percentage = 1920, 1080, args.skala; sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"; sc.view_settings.exposure = 1.15; r.image_settings.file_format = "PNG"
        poz = [(o, (((i % 4) - 1.5) * .042, (.5 - i // 4) * .043)) for i, o in enumerate(obs)]; nazwa = {"plansza": "01_plansza", "z1": "02_zblizenie_cola", "z2": "03_zblizenie_plastelina", "spody": "04_spody"}.get(uj, uj)
        if uj == "spody":
            for o, _ in poz: o.data.transform(__import__("mathutils").Matrix.Rotation(math.pi, 4, "X"))
        scena(poz)
        if uj in ("plansza", "spody"): kamera((0, -.17, .27), (0, -.002, 0), 63)
        elif uj == "z1": x, y = poz[2][1]; kamera((x + .01, y - .064, .1), (x, y, .003), 60, 16)
        elif uj == "z2": x, y = poz[7][1]; kamera((x - .012, y - .056, .1), (x, y, .002), 60, 16)
        elif uj.startswith("k"): x, y = poz[int(uj[1]) - 1][1]; kamera((x, y - .045, .07), (x, y - .001, .003), 60)
        r.filepath = os.path.join(kat, nazwa + ".png")
        try: bpy.ops.render.render(write_still=True)
        except RuntimeError as e: log("GPU nie dalo rady, licze na CPU:", e); sc.cycles.device = "CPU"; bpy.ops.render.render(write_still=True)
        log(r.filepath)


if args.kontrola: kontrola(os.path.abspath(args.kontrola[0]), os.path.abspath(args.kontrola[1]))
else: buduj()
