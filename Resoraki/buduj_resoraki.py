# -*- coding: utf-8 -*-
"""
Zdarty resorak: czerwony maluch (odlewane autko z lat 80./90., skala ok. 1:60) do gry „Sanki '90" - Blender 5.x, tryb batch.

    blender -b --factory-startup --python buduj_resoraki.py -- [opcje]

    --tylko 1             które auta zbudować; 2-5 (radiowóz, klin, straż, krążownik) to porzucone szkice, bez poprawek
    --tekstura N          rozmiar atlasu (domyślnie 2048)
    --out KATALOG         gdzie zapisać wynik (domyślnie folder skryptu)
    --bez-blend
    --kontrola GLB KAT    osobne uruchomienie: wczytuje GLB, sprawdza go i renderuje planszę do katalogu
    --probne GLB KAT      szybki render roboczy z 6 stron     --ujecia GLB KAT NAZWY   wybrane ujęcia planszy
    --gpu                 render na karcie (domyślnie procesor)

Układ modelu (mm): x - prawa strona auta, s - od przedniego zderzaka do tyłu, z - w górę, koła stoją na z = 0.
W GLB: metry, y w górę, przód patrzy w -z.

Kolejność: bryła jako pole odległości (numpy) -> gęsta siatka -> siatka lekka z normalnymi z pola -> płaty UV ->
tekstury liczone dla każdego teksela z dokładnego pola (linie podziału, napisy, odpryski, rysy, brud) -> GLB -> blend.
Żadnych obcych modeli, tekstur ani znaków firmowych; napisy na podwoziach są zmyślone.
"""
import bpy, blf, imbuf, sys, os, math, argparse, time, json, struct, tempfile, shutil
import numpy as np
from types import SimpleNamespace as NS
from concurrent.futures import ThreadPoolExecutor

T0 = time.time(); TU = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--tylko", default="1"); ap.add_argument("--tekstura", type=int, default=2048); ap.add_argument("--out", default=TU)
ap.add_argument("--bez-blend", action="store_true"); ap.add_argument("--kontrola", nargs=2, default=None); ap.add_argument("--probne", nargs=2, default=None); ap.add_argument("--ujecia", nargs=3, default=None, metavar=("GLB", "KAT", "NAZWY")); ap.add_argument("--gpu", action="store_true")
args = ap.parse_args(argv); args.out = os.path.abspath(args.out); KTORE = [int(k) for k in args.tylko.split(",")]
WATKI = max(2, (os.cpu_count() or 4) - 2); F = np.float32


def log(*a): print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


# =================================================================== 1. narzędzia: pola, szum, napisy
def st(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def rmax(a, b, r): return np.minimum(-r, np.maximum(a, b)) + np.sqrt(np.maximum(a + r, 0) ** 2 + np.maximum(b + r, 0) ** 2)
def rmin(a, b, r): return -rmax(-a, -b, r)
def dzwon(d, w): return np.exp(-(d / w) ** 2)


def rown(f, *T, kaw=50000):
    """Liczy f w kawałkach na wielu wątkach; f zwraca tablicę albo krotkę tablic."""
    n = len(T[0]); ks = [slice(i, min(n, i + kaw)) for i in range(0, n, kaw)]
    with ThreadPoolExecutor(WATKI) as ex: W = list(ex.map(lambda k: f(*[t[k] for t in T]), ks))
    return tuple(np.concatenate(w) for w in zip(*W)) if isinstance(W[0], tuple) else np.concatenate(W)


def zaokr(p, r, n=8):
    """Wielokąt z zaokrąglonymi narożnikami."""
    p = np.asarray(p, float); o = []
    for i in range(len(p)):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]; u, w = a - b, c - b; lu, lw = np.linalg.norm(u), np.linalg.norm(w); k = min(r, lu * .48, lw * .48); q0, q1 = b + u / lu * k, b + w / lw * k
        for t in np.linspace(0, 1, n): o.append((1 - t) ** 2 * q0 + 2 * t * (1 - t) * b + t * t * q1)
    return np.array(o)


class Pole:
    """Odległość ze znakiem od wielokąta (ujemna w środku), stablicowana i czytana dwuliniowo."""
    def __init__(s, P, r=.6, h=.045, m=6.):
        P = zaokr(P, r); s.h = h; s.a0, s.b0 = P.min(0) - m; n = np.ceil((P.max(0) + m - [s.a0, s.b0]) / h).astype(int) + 1
        X, Z = np.meshgrid(s.a0 + np.arange(n[0]) * h, s.b0 + np.arange(n[1]) * h, indexing="ij"); s.G = rown(lambda x, z: s.licz(P, x, z), X.ravel(), Z.ravel(), kaw=20000).reshape(X.shape).astype(F)

    @staticmethod
    def licz(P, X, Z):
        d = np.full(X.shape, 1e9); zn = np.ones(X.shape)
        for i in range(len(P)):
            ax, az = P[i]; bx, bz = P[(i + 1) % len(P)]; ex, ez = bx - ax, bz - az; wx, wz = X - ax, Z - az; t = np.clip((wx * ex + wz * ez) / (ex * ex + ez * ez + 1e-12), 0, 1)
            d = np.minimum(d, (wx - ex * t) ** 2 + (wz - ez * t) ** 2); c = ((az > Z) != (bz > Z)) & (X < ex * (Z - az) / (ez + 1e-12) + ax); zn = np.where(c, -zn, zn)
        return zn * np.sqrt(d)

    def __call__(s, a, b):
        G = s.G; u = np.clip((a - s.a0) / s.h, 0, G.shape[0] - 1.001); v = np.clip((b - s.b0) / s.h, 0, G.shape[1] - 1.001); i = u.astype(np.int32); j = v.astype(np.int32); u = u - i; v = v - j; k = i * G.shape[1] + j; g = G.ravel()
        return (g[k] * (1 - u) + g[k + G.shape[1]] * u) * (1 - v) + (g[k + 1] * (1 - u) + g[k + G.shape[1] + 1] * u) * v


def krzywa(pts, sz=.06):
    """Funkcja jednej zmiennej z wygładzonymi węzłami."""
    p = np.array(pts, float); X = np.linspace(p[0, 0], p[-1, 0], 1200); f = np.interp(X, p[:, 0], p[:, 1]); m = max(3, int(1200 * sz)) | 1; k = np.hanning(m + 2); k /= k.sum()
    for _ in range(2): f = np.convolve(np.pad(f, len(k) // 2, mode="reflect", reflect_type="odd"), k, "valid")
    return lambda x: np.interp(x, X, f)


def pud(x, y, z, c, h, r):
    """Prostopadłościan o zaokrąglonych krawędziach."""
    a, b, d = np.abs(x - c[0]) - h[0] + r, np.abs(y - c[1]) - h[1] + r, np.abs(z - c[2]) - h[2] + r
    return np.sqrt(np.maximum(a, 0) ** 2 + np.maximum(b, 0) ** 2 + np.maximum(d, 0) ** 2) + np.minimum(np.maximum(np.maximum(a, b), d), 0) - r


def pros(a, b, ha, hb, r): u, v = np.abs(a) - ha + r, np.abs(b) - hb + r; return np.hypot(np.maximum(u, 0), np.maximum(v, 0)) + np.minimum(np.maximum(u, v), 0) - r


def los(i, j, k, z=0):
    h = (i.astype(np.int64) * 374761393 + j.astype(np.int64) * 668265263 + k.astype(np.int64) * 1440662683 + z * 1274126177) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff; h = ((h ^ (h >> 16)) * 2246822519) & 0xffffffff; return ((h ^ (h >> 15)) & 0xffffff) / 16777216.


def szum(x, y, z, sk, ziarno=0):
    """Gładki szum 0..1, komórka sk mm."""
    x, y, z = (.61 * x + .64 * y + .47 * z) / sk + 91.3, (-.72 * x + .69 * y + .0021 * z) / sk + 47.7, (-.33 * x - .34 * y + .88 * z) / sk + 63.1      # skośnie, żeby kratka szumu nie pokrywała się z krawędziami
    i, j, k = np.floor(x), np.floor(y), np.floor(z); u, v, w = x - i, y - j, z - k; u, v, w = [t * t * (3 - 2 * t) for t in (u, v, w)]; o = 0.
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): o = o + (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w) * los(i + a, j + b, k + c, ziarno)
    return o


def fbm(x, y, z, sk, ziarno=0, n=3): return sum(szum(x, y, z, sk / 2.03 ** i, ziarno + i) * .5 ** i for i in range(n)) / sum(.5 ** i for i in range(n))


def plamy(x, y, z, sk, moc, ziarno):
    """Odpryski: nieregularne plamy, w każdej komórce najwyżej jedna; moc 0..1 steruje wielkością. Zwraca odległość od brzegu [mm], dodatnią w środku."""
    w = sk * .30; wx, wy, wz = [(fbm(x, y, z, sk * .55, ziarno + 40 + 9 * i, 3) - .5) * w * 2 for i in range(3)]; x, y, z = x + wx, y + wy, z + wz; X, Y, Z = (.61 * x + .64 * y + .47 * z) / sk + 31.7, (-.72 * x + .69 * y) / sk + 77.1, (-.33 * x - .34 * y + .88 * z) / sk + 12.9
    i, j, k = np.floor(X), np.floor(Y), np.floor(Z); o = np.full(x.shape, -9.)
    for a in (-1, 0, 1):
        for b in (-1, 0, 1):
            for c in (-1, 0, 1):
                I, J, K = i + a, j + b, k + c; q = np.sqrt((X - I - .15 - .7 * los(I, J, K, ziarno)) ** 2 + (Y - J - .15 - .7 * los(I, J, K, ziarno + 1)) ** 2 + (Z - K - .15 - .7 * los(I, J, K, ziarno + 2)) ** 2)
                o = np.maximum(o, (los(I, J, K, ziarno + 3) ** .7 * .95 * moc - q) * sk)
    return o


def rozmyj(a, sig):
    k = np.exp(-.5 * (np.arange(-int(3 * sig) - 1, int(3 * sig) + 2) / sig) ** 2); k /= k.sum()
    for _ in range(2): a = np.stack([np.convolve(w, k, "same") for w in a]).T
    return a


KAT_FONT = os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "fonts"); TMP = tempfile.mkdtemp(prefix="resoraki_")


class Napis:
    """Maska napisu (wbudowana czcionka Blendera). Wołanie: (u w prawo, v w górę) od środka napisu [mm] -> krycie 0..1."""
    _f = None

    def __init__(s, t, wys, grub=.0, szer=1., R=110):
        if Napis._f is None: Napis._f = blf.load(os.path.join(KAT_FONT, "Inter.woff2"))
        f = Napis._f; blf.size(f, R / .73); w, _ = blf.dimensions(f, t); W, H = int(w + R), int(R * 1.9); ib = imbuf.new((W, H)); blf.position(f, R * .5, R * .45, 0); blf.color(f, 1, 1, 1, 1)
        with blf.bind_imbuf(f, ib): blf.draw_buffer(f, t)
        p = os.path.join(TMP, "n.png"); imbuf.write(ib, filepath=p); im = bpy.data.images.load(p, check_existing=False); a = np.array(im.pixels[:], F).reshape(H, W, 4); bpy.data.images.remove(im)
        M = a[..., 0] * a[..., 3]; M = np.clip((rozmyj(M, 1.6 + R * grub * .6) - (.5 - .38 * min(1, grub * 14))) / .3 + .0, 0, 1); s.M = rozmyj(M, 1.5); s.px = R / wys; s.szer = szer; s.c = (W * .5, R * .95); s.w, s.h = w / s.px * szer, wys

    def __call__(s, u, v):
        a = np.clip(u / s.szer * s.px + s.c[0], 0, s.M.shape[1] - 1.01); b = np.clip(v * s.px + s.c[1], 0, s.M.shape[0] - 1.01); i, j = a.astype(int), b.astype(int); a, b = a - i, b - j; M = s.M
        return (M[j, i] * (1 - a) + M[j, i + 1] * a) * (1 - b) + (M[j + 1, i] * (1 - a) + M[j + 1, i + 1] * a) * b


# =================================================================== 2. auta: wymiary [mm]
LAKIER, SPOD, STAL, CHROM, NIEB, CZARNY, DRABINA, GUMA = range(8)          # z czego jest dana część
P_ = lambda *a, **k: Pole(*a, **k)


def lustro(p): return p + [(-x, z) for x, z in p[::-1] if x]                   # wielokąt (x, z) symetryczny


def auto1():      # maluch: pudełeczko z silnikiem z tyłu
    A = NS(nr=1, L=56., r=(1.45, 1.8), rl=.6, lp=.009, lt=.009, lg=(.014, .014), kr=(.004, .009), zb=2.8, kola=(10.9, 44.2), wr=(5.3, 5.3), wsz=3.7, R=6.45, plaszcz=.26, typ=0, zuz=1.0, ziarno=100)
    A.dol = P_([(3.6, 4.3), (1.5, 4.8), (.4, 7.2), (.0, 10.), (.25, 12.7), (1.5, 13.9), (6.5, 14.5), (13, 15.3), (16.5, 15.7), (26, 16.), (42, 16.), (49.6, 15.7), (54.0, 14.6), (55.5, 12.4), (55.9, 9.5), (55.9, 7.2), (54.8, 4.8), (52.6, 4.3), (50.8, 3.3), (4.6, 3.3)], 1.0)
    A.gora = P_([(14.4, 14.), (16.5, 16.2), (22.9, 23.4), (25.4, 24.8), (31, 25.2), (37, 25.), (41., 23.9), (47.9, 16.4), (49.9, 14.)], 1.9)
    A.hw = krzywa([(0, 12.2), (2, 12.6), (9, 12.95), (28, 13.1), (46, 13.), (53, 12.7), (56, 12.2)]); A.cz = krzywa([(0, -1.5), (3, -.95), (6.2, -.2), (9.5, 0), (12.6, .1), (13.4, 0), (15.4, -.7), (17, -1.3), (30, -5)], .03); A.gw = krzywa([(10, 13.4), (15, 12.3), (24.8, 10.1), (30, 8.9)])
    A.szyby = [("bok", P_([(20.1, 17.), (25.5, 22.8), (31.2, 23.2), (31.2, 17.)], .9)), ("bok", P_([(33.4, 17.), (33.4, 23.2), (38.3, 22.8), (43., 18.), (42.1, 17.)], .9)), ("przod", P_(lustro([(0, 17.2), (9.5, 17.2), (8.1, 22.9), (0, 23.2)]), 1.2)), ("tyl", P_(lustro([(0, 17.5), (9.2, 17.5), (8., 22.7), (0, 22.9)]), 1.2))]
    A.lbok = [P_([(17.8, 5.2), (17.8, 40.), (32.3, 40.), (32.3, 5.2)], 1.)]; A.lbz = lambda s, z: np.where(s < 25, st(16.4, 15.6, z), st(23.6, 22.8, z)); A.lgora = [P_(lustro([(0, 4.6), (9.9, 5.), (10.4, 13.4), (0, 14.2)]), 1.5), P_(lustro([(0, 53.), (9.6, 52.5), (9.9, 49.3), (0, 49.6)]), 1.2)]; A.lgz = 12.5
    A.klamki = [(29.4, 14.2, 1.35, .5)]; A.pasy = [(12.9, .28, 7, 50, .28)]
    A.lampy = [("p", "o", 8.7, 10.5, 2.2, 2.2, "s"), ("p", "r", 8.7, 7.2, 1.5, .42, "p"), ("t", "r", 9.8, 10.7, 1.2, 1.9, "c")]; A.kraty = []
    A.zderz = [("p", 5.4, 1.05, .95), ("t", 5.4, 1.05, .95)]
    def przem(x, s, z, s1):      # żaluzje wlotu powietrza na klapie silnika
        q = np.abs((s - 51.1) % 1.15 - .575) - .27; m = np.maximum(np.abs(np.abs(x) - 4.6) - 2.9, np.abs(s - 51.1) - 1.40); return np.where(z > 12, .42 * st(.14, -.14, np.maximum(q, m)), 0) - np.where(s1 > 53, .30 * st(.14, -.14, pros(x, z - 9.3, 5.1, 1.2, .3)), 0)
    TAB = Napis("RES 001", 1.32, .04)
    def farba(c):                # tablica rejestracyjna: białe znaki na czarnym
        t = np.where(c.s > 50, 1., 0) * st(.4, .62, c.ns) * st(.03, -.03, pros(c.x, c.z - 9.3, 4.95, 1.05, .25)); c.druk(t, (.014, .014, .016)); c.druk(t * np.maximum(TAB(c.x, c.z - 9.3), st(.03, -.03, np.abs(pros(c.x, c.z - 9.3, 4.72, .84, .2)) - .045)), BIEL, 1)
    A.przem, A.czarne = przem, lambda c: np.where(c.z > 12, st(.02, -.10, np.maximum(np.abs((c.s - 51.1) % 1.15 - .575) - .27, np.maximum(np.abs(c.ax - 4.6) - 2.9, np.abs(c.s - 51.1) - 1.40))), 0)
    A.extra = lambda x, s, z, det: []; A.farba = farba; A.kol = (.44, .008, .010); A.met = 0.; A.szk = (.020, .026, .022); A.fotel = (.115, .075, .035); A.spodk = "cynk"
    A.napisy = [("RESORAK", 2.45, 5.9), ("MADE IN", 1.7, 2.), ("POLAND", 2.05, -1.5), ("Nr 1   1:60", 1.75, -6.)]; A.druk_t = {}
    A.nazwa = "Czerwony maluch"; A.opis = "Mały, ale własny. Lakier obity od piaskownicy, silnik z tyłu, jak w prawdziwym."
    return A


def auto2():      # radiowóz: kanciasta limuzyna z lat 70.
    A = NS(nr=2, L=72., r=(1.5, 1.9), rl=.5, lp=.007, lt=.007, lg=(.014, .012), kr=(.004, .010), zb=2.8, kola=(13.9, 56.), wr=(5.6, 5.6), wsz=3.8, R=6.7, plaszcz=.35, typ=1, zuz=.95, ziarno=200)
    A.dol = P_([(2.4, 3.3), (.9, 4.6), (.2, 6.5), (0, 9), (.2, 12.4), (1.3, 13.9), (8, 14.8), (18, 15.6), (22.5, 15.9), (32, 16.1), (51, 16.1), (58, 16.), (64, 15.7), (70, 15.2), (71.4, 14.2), (72, 12.4), (72, 8.5), (71.3, 5.2), (69.6, 3.3)], 1.)
    A.gora = P_([(20.8, 14.), (22.9, 16.3), (29.1, 23.2), (31.4, 24.5), (38.3, 25.1), (46, 24.8), (49.8, 23.6), (56.7, 16.4), (58.8, 14.)], 1.7)
    A.hw = krzywa([(0, 13.3), (2, 13.6), (10, 14.), (36, 14.2), (61, 14.), (70, 13.7), (72, 13.3)]); A.cz = krzywa([(0, -1.6), (3, -1.), (6, -.2), (9, 0), (12.2, .1), (14, -.2), (16.2, -.8), (30, -4)], .04); A.gw = krzywa([(10, 14.6), (15, 13.3), (24.6, 10.8), (30, 9.4)])
    A.szyby = [("bok", P_([(24.9, 17.), (31., 22.9), (38.4, 23.3), (38.4, 17.)], .7)), ("bok", P_([(40.4, 17.), (40.4, 23.3), (46., 23.), (48., 22.1), (52.4, 17.)], .7)), ("przod", P_(lustro([(0, 17.2), (11.4, 17.2), (9.7, 22.9), (0, 23.2)]), 1.)), ("tyl", P_(lustro([(0, 17.4), (11., 17.4), (9.5, 22.6), (0, 22.9)]), 1.))]
    A.lbok = [P_([(23.8, 5.), (23.8, 16.6), (30.6, 23.7), (39.4, 24.1), (39.4, 5.)], .8), P_([(39.4, 5.), (39.4, 24.1), (46.2, 23.8), (48.6, 22.7), (52.4, 18.3), (52.4, 13.2), (49.2, 9.6), (49.2, 5.)], .8)]; A.lgora = [P_(lustro([(0, 2.6), (11.6, 2.9), (11.8, 20.6), (0, 21.4)]), .8), P_(lustro([(0, 69.6), (11.2, 69.2), (11.4, 59.4), (0, 59.2)]), .8)]; A.lgz = 13.
    A.klamki = [(36.6, 14.1, 1.5, .5), (49.6, 14.1, 1.5, .5)]; A.pasy = [(9.1, .3, 21.4, 48.6, .3)]
    A.lampy = [("p", "o", 10.1, 10.7, 1.65, 1.65, "s"), ("p", "o", 6.2, 10.7, 1.65, 1.65, "s"), ("t", "r", 9.7, 11., 2.5, 1.35, "c")]
    A.kraty = [("p", P_(lustro([(0, 8.6), (12., 8.6), (12.1, 12.8), (0, 12.8)]), .5), .45, "poz", .95)]
    A.zderz = [("p", 5.8, 1.1, 1.05), ("t", 5.8, 1.1, 1.05)]
    A.przem = lambda x, s, z, s1: np.where((s1 > 69) & (np.abs(x) < 7), -.18 * st(.12, -.12, pros(x, z - 10.4, 3.6, 1.1, .3)), 0)
    A.czarne = lambda c: 0
    def extra(x, s, z, det):
        q = np.hypot(x, s - 37.5); kog = rmax(q - 2.35 + .09 * (z - 26), z - 29.2, 1.2); kog = np.maximum(kog, 25.4 - z)
        if det: kog = kog - .10 * np.cos(np.arctan2(x, s - 37.5) * 16) * st(1.2, 2., q) * st(29., 28., z)
        return [(CHROM, rmax(q - 3.05, np.maximum(23.5 - z, z - 26.1), .4)), (NIEB, kog)]
    A.extra = extra
    MIL, MIL2, NR = Napis("MILICJA", 2.5, .055), Napis("MILICJA", 2.3, .055), Napis("07", 2.6, .05)
    def farba(c):
        pas = c.bok * st(-.05, .05, np.minimum(np.minimum(c.z - 9.75, 13.55 - c.z), np.minimum(c.s - 2.5, 69.8 - c.s))); c.druk(pas, BIEL)
        c.druk(c.bok * MIL(c.ub(35.6), c.z - 11.65) * pas, (.012, .03, .16), 1); mas = c.gora * st(.05, -.05, pros(c.x, c.s - 11.6, 8.6, 3., .8)); c.druk(mas, BIEL); c.druk(mas * MIL2(-c.x, c.s - 11.6), (.012, .03, .16), 1)
        kl = c.gora * st(.05, -.05, pros(c.x, c.s - 64.2, 5.2, 2.6, .7)); c.druk(kl, BIEL); c.druk(kl * NR(c.x, 64.2 - c.s), (.012, .03, .16), 1)
    A.farba = farba; A.kol = (.010, .062, .33); A.met = 0.; A.szk = (.017, .021, .028); A.fotel = (.07, .07, .075); A.spodk = "cynk"
    A.napisy = [("RADIOWÓZ Nr 2", 2.5, 5.6), ("MADE IN POLAND", 2.2, 0), ("SKALA 1:60", 2.3, -5.6)]
    A.nazwa = "Radiowóz"; A.opis = "Niebiesko-biały, z kogutem. Tylne koło zostało w czyjejś piaskownicy."
    return A


def auto3():      # klin: sportowe auto z lat 80.
    A = NS(nr=3, L=70., r=(1.25, 1.7), rl=.8, lp=.016, lt=.006, lg=(.022, .004), kr=(.003, .010), zb=2.3, kola=(13.6, 54.8), wr=(5.5, 5.9), wsz=4.3, R=6.6, plaszcz=.4, typ=2, zuz=1.05, ziarno=300)
    A.dol = P_([(3, 2.8), (1.1, 3.4), (.1, 4.9), (.2, 6.3), (2, 7.4), (14, 9.9), (24, 11.7), (34, 12.3), (50, 12.9), (62, 13.5), (68.6, 13.8), (69.8, 13.), (70, 10), (69.6, 5.6), (68.4, 2.9)], .8)
    A.gora = P_([(18.5, 9.6), (23, 11.9), (34.3, 17.8), (37.2, 18.8), (42, 18.95), (46.2, 18.3), (60, 13.9), (63, 11.6)], 1.7)
    A.hw = krzywa([(0, 13.), (3, 14.2), (12, 15.1), (35, 15.3), (55, 15.8), (66, 15.5), (70, 14.8)]); A.cz = krzywa([(0, -2.), (3, -1.3), (6.8, 0), (8.6, 0), (12, -.75), (14, -1.5), (30, -7)], .03); A.gw = krzywa([(8, 14.1), (11, 13.), (18.4, 9.2), (30, 3.3)])
    A.szyby = [("bok", P_([(28.4, 13.4), (36.2, 17.4), (41.6, 17.5), (43.6, 13.7)], .6)), ("gora", P_(lustro([(0, 24.6), (11., 26.4), (8.2, 34.4), (0, 34.)]), 1.))]
    A.lbok = [P_([(26.2, 4.6), (26.2, 12.7), (35.9, 18.2), (42.4, 18.3), (44.8, 12.9), (44.8, 4.6)], .8)]; A.lgora = [P_(lustro([(0, 3.8), (10.6, 5.6), (11.4, 21.4), (0, 22.6)]), 1.2), P_([(6.4, 5.8), (11.2, 6.7), (11.4, 11.2), (6.4, 10.8)], .5)]; A.lgz = 7.
    A.klamki = [(42.4, 11.2, 1.1, .42)]; A.pasy = [(8.2, .32, 4, 67, -.32)]
    A.lampy = [("p", "r", 9.4, 5.6, 2.3, .55, "p"), ("t", "r", 10., 10.3, 3.4, 1.05, "c")]
    A.kraty = [("t", P_([(-5.6, 9.1), (5.6, 9.1), (5.6, 11.4), (-5.6, 11.4)], .3), .4, "poz", .8), ("t", P_(lustro([(0, 4.2), (11.6, 4.2), (12, 6.8), (0, 6.8)]), .5), .5, "poz", 1.1), ("b", P_([(46.4, 9.7), (46.9, 12.2), (50.6, 12.3), (47.9, 9.7)], .3), .7, None, 1), ("p", P_(lustro([(0, 3.7), (6.2, 3.7), (6.2, 4.75), (0, 4.75)]), .3), .35, None, 1)]
    A.zderz = []
    def lam(x, s): return np.maximum(np.abs(x) - 7.2 + .07 * (s - 47), np.abs(s - 54.2) - 6.7)
    A.przem = lambda x, s, z, s1: np.where((z > 12.6) & (s < 62), st(.15, -.15, lam(x, s)) * (.15 + .75 * ((s - 47.5) % 1.9) / 1.9 * st(1.9, 1.75, (s - 47.5) % 1.9)), 0)
    A.czarne = lambda c: np.where((c.z > 12.6) & (c.s < 62), st(.05, -.1, lam(c.x, c.s)), 0)
    A.extra = lambda x, s, z, det: [(LAKIER, np.minimum(pud(x, s, z - .10 * (s - 65.8) + .012 * (x * x) * .25, (0, 65.8, 17.3), (14.1, 3., .62), .55), pud(np.abs(x), s, z, (9.6, 65.4, 15.2), (.62, 1.7, 2.1), .35)))]
    N5, NB = Napis("5", 5.6, .06), Napis("5", 6.6, .06)
    def farba(c):
        for q in (1.7, 4.6):
            c.druk(c.gora * st(.05, -.05, np.abs(c.ax - q - (.35 if q > 2 else 0)) - (1.15 if q < 2 else .45)) * ((c.s < 47) | (c.s > 61)), (.012, .012, .014))
        for w in (c.bok * st(.06, -.06, np.hypot(c.s - 35.2, c.z - 8.55) - 3.75), c.gora * st(.06, -.06, np.hypot(c.x, c.s - 14.4) - 4.3)): c.druk(w, BIEL)
        c.druk(c.bok * N5(c.ub(35.2), c.z - 8.55), (.012, .012, .014), 1); c.druk(c.gora * NB(-c.x, c.s - 14.4), (.012, .012, .014), 1)
        c.druk(c.bok * st(.05, -.05, np.maximum(np.abs(c.z - 5.) - .5, np.maximum(21.6 - c.s, c.s - 47.6))), (.012, .012, .014)); c.druk(c.bok * st(.05, -.05, np.maximum(np.abs(c.z - 6.1) - .18, np.maximum(21.6 - c.s, c.s - 47.6))), (.012, .012, .014))
    A.farba = farba; A.kol = (.80, .40, .008); A.met = 0.; A.szk = (.030, .019, .011); A.fotel = (.10, .03, .02); A.spodk = "czarny"
    A.napisy = [("KLIN Nr 3", 2.6, 6.2), ("MADE IN POLAND", 2.3, 0), ("SKALA 1:60", 2.3, -6.2)]
    A.nazwa = "Żółty klin"; A.opis = "Najszybszy na całym podwórku, nawet z krzywą ośką."
    return A


def auto4():      # straż pożarna z drabiną
    A = NS(nr=4, L=76., r=(1.5, 1.5), rl=.3, lp=.006, lt=.0, lg=(.0, .0), kr=(.004, .0), zb=3.6, kola=(12.6, 57.2), wr=(6., 6.), wsz=4.2, R=7.1, plaszcz=.3, typ=3, zuz=1.0, ziarno=400)
    A.dol = P_([(2.2, 4.2), (.7, 5.2), (.2, 8), (.1, 14.4), (.6, 16), (2.4, 25), (4., 27), (7, 27.6), (17.4, 27.6), (20.2, 26.8), (20.9, 25), (20.9, 14.), (24, 13.4), (74, 13.4), (75, 12.5), (75, 5.5), (74.2, 4.2)], 1.3)
    A.gora = P_([(22.4, 5.), (22.3, 22.2), (23.2, 23.4), (74.6, 23.4), (75.8, 22.4), (76, 19), (76, 5.6), (75, 4.4), (23.4, 4.4)], .9)
    A.hw = krzywa([(0, 13.), (3, 13.6), (12, 13.9), (20.5, 13.9), (22., 11.4), (30, 11.4), (76, 11.4)], .015); A.cz = krzywa([(0, -1.6), (4, -.8), (7, 0), (15, 0), (17, -.25), (27.6, -1.6), (32, -2.2)], .03); A.gw = lambda z: 14.3 + 0 * z
    A.szyby = [("bok", P_([(4.4, 17.2), (5.7, 24.7), (11.4, 24.7), (11.4, 17.2)], .7)), ("bok", P_([(13.3, 17.2), (13.3, 24.7), (18.9, 24.7), (18.9, 17.2)], .7)), ("przod", P_(lustro([(0, 17.2), (11.7, 17.2), (11.1, 24.8), (0, 25.)]), .9))]
    A.lbok = [P_([(3.6, 14.5), (5.1, 25.5), (12.35, 25.5), (12.35, 14.5)], .6), P_([(12.35, 14.5), (12.35, 25.5), (19.7, 25.5), (19.7, 6.), (19.4, 6.)], .5)]; A.lgora = []; A.lgz = 99
    A.klamki = [(10.2, 15.7, 1.2, .45), (15., 15.7, 1.2, .45)]; A.pasy = []
    A.lampy = [("p", "o", 10.1, 9.9, 1.85, 1.85, "s"), ("p", "r", 10.1, 7.1, 1.6, .5, "p"), ("t", "r", 11.6, 8., 1.1, 1.8, "c")]
    A.kraty = [("p", P_(lustro([(0, 8.2), (7.3, 8.2), (7.3, 13.2), (0, 13.2)]), .5), .45, "pion", 1.1)] + [("b", P_([(a, d), (a, 21.2), (b, 21.2), (b, d)], .4), .55, "rol", 1.05) for a, b, d in ((25.2, 34.6, 8.4), (36.2, 45.6, 8.4), (47.2, 66.8, 15.4), (68.4, 74., 8.4))] + [("t", P_(lustro([(0, 7.4), (8.4, 7.4), (8.4, 21.), (0, 21.)]), .5), .5, "rol", 1.05)]
    A.zderz = [("p", 5.9, 1.2, 1.1)]; A.przem = lambda x, s, z, s1: 0; A.czarne = lambda c: 0
    def extra(x, s, z, det):
        ax = np.abs(x); zd = 28.55 + .012 * (s - 60); szcz = (s - 11.) - 4.35 * np.round((s - 11.) / 4.35); w = np.maximum(9.9 - s, s - 73.6)
        por = pud(ax, s, z - zd, (4.6, 41.6, 0), (.72, 32., 1.05), .28); szc = np.maximum(np.hypot(szcz, z - zd) - .62, np.maximum(ax - 4.6, w + 1.))
        pod = np.minimum(pud(ax, s, z, (4.6, 70.2, 25.), (1., 1.4, 2.7), .3), pud(ax, s, z, (4.6, 30.5, 24.8), (1., 1.2, 2.5), .3)); ob = rmax(np.hypot(x, s - 50) - 5.4, z - 24.6, .4); ob = np.maximum(ob, 22 - z); sl = rmax(np.hypot(x, s - 50) - 2.6, np.maximum(22 - z, z - 28.2), .3)
        lp = np.hypot(ax - 9.3, s - 8.6); b = pud(ax, s, z, (9.3, 8.6, 27.), (2.6, 2.4, 1.), .4); k = np.maximum(rmax(lp - 1.95 + .1 * (z - 28), z - 31., 1.1), 27. - z)
        return [(DRABINA, np.minimum(por, szc)), (CHROM, np.minimum(np.minimum(pod, ob), sl)), (CZARNY, b), (NIEB, k)]
    A.extra = extra
    STR, N998, NS4 = Napis("STRAŻ", 2.5, .05), Napis("998", 3.1, .05), Napis("STRAŻ", 2.6, .05)
    def farba(c):
        c.druk(c.bok * (c.s > 22) * st(.06, -.06, np.maximum(np.abs(c.z - 6.5) - .62, np.maximum(22.4 - c.s, c.s - 76))), BIEL)
        c.druk(c.bok * (c.s > 22) * STR(c.ub(57.), c.z - 14.), BIEL, 1) if 0 else None
        dr = c.bok * st(.06, -.06, pros(c.s - 12.4, c.z - 12.6, 5.4, 1.55, .3)) * 0; c.druk(dr, BIEL)
        c.druk(c.bok * N998(c.ub(5.6), c.z - 11.2) * 0, BIEL, 1); c.druk(c.przod * STR(-c.x, c.z - 15.1), BIEL, 1)
    A.farba = farba; A.kol = (.72, .115, .008); A.met = 0.; A.szk = (.015, .020, .024); A.fotel = (.05, .05, .05); A.spodk = "czarny"
    A.napisy = [("STRAŻ Nr 4", 2.7, 5.8), ("MADE IN POLAND", 2.3, 0), ("SKALA 1:60", 2.3, -5.8)]
    A.nazwa = "Straż pożarna"; A.opis = "Z drabiną i dwoma kogutami. Gasiła już niejeden pożar w piaskownicy."
    return A


def auto5():      # amerykański krążownik: długa maska, silnik na wierzchu, płomienie
    A = NS(nr=5, L=74., r=(1.8, 2.0), rl=.8, lp=.010, lt=.008, lg=(.016, .012), kr=(.005, .011), zb=2.6, kola=(14.6, 57.2), wr=(5.6, 6.4), wsz=4.5, R=6.8, plaszcz=.55, typ=4, zuz=.95, ziarno=500)
    A.dol = P_([(2.6, 3.1), (1.1, 4.4), (.6, 6.4), (0, 9), (.2, 12.2), (1.3, 13.6), (4, 14.1), (15, 14.7), (27, 15.3), (31, 15.4), (44, 15.4), (54, 15.9), (62, 16.3), (71, 16.), (73.4, 15.1), (74, 13.4), (73.6, 9), (73, 5.2), (71.4, 3.1)], 1.1)
    A.gora = P_([(27.5, 13.), (30.6, 15.6), (37.4, 21.), (40, 22.), (45, 22.2), (49.4, 21.5), (66.5, 16.2), (69, 14.)], 2.)
    A.hw = krzywa([(0, 13.6), (3, 14.3), (14, 15.), (31, 14.5), (40, 14.5), (56, 15.5), (66, 15.2), (74, 14.2)]); A.cz = krzywa([(0, -1.7), (3, -1.1), (6.5, -.1), (9.6, .1), (12, -.05), (14.5, -.8), (17, -1.8), (30, -6)], .04); A.gw = krzywa([(10, 14.8), (14.5, 13.2), (22, 9.7), (30, 6.)])
    A.szyby = [("bok", P_([(33.7, 16.4), (39.4, 20.7), (45.4, 20.9), (45.4, 16.4)], .7)), ("bok", P_([(47.2, 16.4), (47.2, 20.7), (49.6, 20.2), (55.4, 17.2), (54.8, 16.4)], .6)), ("przod", P_(lustro([(0, 16.5), (11.2, 16.4), (8.9, 20.6), (0, 20.9)]), .9)), ("gora", P_(lustro([(0, 52.6), (7.8, 52.4), (8.8, 62.6), (0, 63.4)]), 1.2))]
    A.lbok = [P_([(32.6, 5.6), (32.6, 16.), (39.1, 21.4), (46.3, 21.7), (46.3, 5.6)], .9)]; A.lgora = [P_(lustro([(0, 2.2), (10.4, 3.), (11.2, 27.), (0, 28.2)]), 1.), P_(lustro([(0, 72.2), (11., 71.8), (11., 66.6), (0, 67.)]), .8)]; A.lgz = 13.
    A.klamki = [(43.6, 13.3, 1.4, .45)]; A.pasy = [(9.9, .3, 3, 71, -.25)]
    A.lampy = [("p", "o", 10.6, 10.6, 1.6, 1.6, "s"), ("p", "o", 7., 10.6, 1.6, 1.6, "s"), ("t", "r", 8.8, 12.2, 3.6, 1.05, "c")]
    A.kraty = [("p", P_(lustro([(0, 8.5), (12.6, 8.5), (12.8, 12.6), (0, 12.6)]), .8), .6, "pion", .85), ("t", P_(lustro([(0, 10.7), (13., 10.7), (13., 13.7), (0, 13.7)]), .5), .35, None, 1)]
    A.zderz = [("p", 6., 1.05, 1.0), ("t", 6.6, 1.1, 1.0)]; A.przem = lambda x, s, z, s1: 0; A.czarne = lambda c: 0
    def extra(x, s, z, det):
        ax = np.abs(x); bl = pud(x, s, z, (0, 18.3, 15.6), (3.1, 4., 2.4), .45); wl = pud(x, s, z - .06 * (s - 17), (0, 17.8, 19.), (2.7, 3.2, 1.25), .6); ot = pros(x, z - 19.05 - .06 * (s - 17), 2.1, .75, .4); wl = np.maximum(wl, -np.maximum(ot, s - 16.4)); gl = pud(ax, s, z, (4.1, 18.3, 15.2), (1.1, 3.4, 1.), .4)
        rura = np.hypot(ax - 14.4, z - 4.5) - 1.02; rura = rmax(rura, np.abs(s - 36) - 13.6, .4)
        if det: bl = bl + .28 * st(.1, -.1, np.abs((s - 18.3) % 1.3 - .65) - .3) * (z > 13); gl = gl + .2 * st(.1, -.1, np.abs((s - 18.3) % 1.7 - .85) - .3)
        return [(CHROM, np.minimum(np.minimum(bl, wl), np.minimum(gl, rura)))]
    A.extra = extra
    J = [(4.0, 9.2, 2.5, 25., .9, .5), (3.5, 11.9, 1.7, 21.5, .8, 2.1), (3.5, 7.0, 1.5, 20.5, -.7, 1.), (2., 10.4, 1.9, 30.5, -.8, 3.4)]                 # języki ognia: początek, wysokość, półgrubość, koniec, falowanie, faza
    G = [(3.2, 11., 1.9, 23., .7, 0), (3., 7.6, 1.7, 19.5, -.6, 1.), (3., 4.4, 1.4, 13.5, .5, 2.), (2., 9.2, 1.5, 28., .5, 2.6)]
    def ogien(p, v, zb):
        o = 9.
        for a, w, g, k, f, fz in zb: t = np.clip((p - a) / (k - a), 0, 1); o = np.minimum(o, np.where(p > k, 9., np.abs(v - w - f * np.sin(t * 5.2 + fz) * t) - g * (1 - t) ** .75 * (1 + .35 * np.sin(t * 6.3))))
        return o
    def farba(c):
        b = ogien(c.s, c.z, J); b = np.minimum(b, c.s - 4.6 - .5 * np.sin(c.z * 1.7)); g = ogien(c.s, c.ax, G); g = np.minimum(g, c.s - 3.8 - .5 * np.sin(c.ax * 1.5)); g = np.where(c.ax < 3.4, np.maximum(g, c.s - 12.), g); d = np.where(c.bok > c.gora, b, g); w = np.maximum(c.bok, np.maximum(c.gora, c.przod * 0)) * (c.s < 32) * st(.9, 1.4, c.s)
        c.druk(w * st(.32, .22, d), (.60, .035, .008)); c.druk(w * st(-.18, -.30, d), (.82, .20, .008)); c.druk(w * st(-.75, -.95, d), (.86, .52, .03))
    A.farba = farba; A.kol = (.010, .150, .060); A.met = .55; A.szk = (.014, .024, .017); A.fotel = (.09, .055, .035); A.spodk = "cynk"
    A.napisy = [("OGNISTY Nr 5", 2.6, 6.), ("MADE IN POLAND", 2.3, 0), ("SKALA 1:60", 2.3, -6.)]
    A.nazwa = "Zielony krążownik"; A.opis = "Płomienie na masce i silnik na wierzchu. Taki widziałem tylko na filmie."
    return A


BIEL = (.70, .69, .63)


# =================================================================== 3. bryła auta i koła
def cialo(A, x, s, z):
    ax = np.abs(x); q = ax * ax; L = A.L; fr = 1 - st(0, .5 * L, s); re = st(.5 * L, L, s); s1 = s - A.lp * q * fr + A.lt * q * re; hw = A.hw(s) + A.cz(z)
    a = rmax(A.dol(s1, z + A.kr[0] * q * st(5, 11, z)), ax - hw, A.r[0]); g = rmax(A.gora(s - A.lg[0] * q * fr + A.lg[1] * q * re, z + A.kr[1] * q), (ax - A.gw(z)) * .95, A.r[1]); return a, g, s1, hw


def nadkola(A, ax, s, z, hw):
    o = np.full(ax.shape, -99.); f = np.zeros(ax.shape)
    for k, sk in enumerate(A.kola):
        R = A.R + (A.wr[k] - A.wr[0]); zk = A.wr[k]; ro = np.hypot(s - sk, np.maximum(z - zk, 0)); o = np.maximum(o, np.minimum(R - .10 * np.maximum(hw - ax, 0) - ro, ax - (A.hw(sk) - A.wsz - 1.5))); f = f + dzwon(np.hypot(s - sk, z - zk) - R - .75, .75) * (z > 3.6)
    return o, f


def lbz(A, s, z): return A.lbz(s, z) if hasattr(A, 'lbz') else 1.


def pole(A, x, s, z, det=2, czesci=False):
    """Odległość od powierzchni autka. det: 0 - sama bryła, 1 - z zagłębieniami szyb i lampami (siatka), 2 - wszystko (tekstury)."""
    ax = np.abs(x); L = A.L; a, g, s1, hw = cialo(A, x, s, z); luk, fl = nadkola(A, ax, s, z, hw); d = rmin(a, g, A.rl); szk = np.zeros(ax.shape)
    d = d - A.plaszcz * fl * st(2., .5, np.abs(ax - hw)); w = 0.
    for rodz, P in A.szyby:
        if rodz == "bok": p = np.where(ax > 5, P(s, z), 9.)
        elif rodz == "gora": p = np.where(z > 10, P(x, s), 9.)
        else: p = np.where((s < .5 * L) == (rodz == "przod"), P(x, z), 9.)
        w = w + (.62 * st(.16, -.30, p) if det > 1 else .55 * st(.25, -.45, p) if det else 0); szk = np.maximum(szk, st(-.12, -.24, p))
        if det > 1: w = w - .10 * dzwon(p - .42, .26)
    for str_, P, gl, zeb, skok in A.kraty:
        p = np.where(ax > 9, P(s, z), 9.) if str_ == "b" else np.where((s1 < 3.2) if str_ == "p" else (s1 > L - 3.2), P(x, z), 9.); m = st(.12, -.22, p); w = w + gl * m
        if det > 1 and zeb: f = (z if zeb in ("poz", "rol") else ax) / skok; w = w - m * (gl * .75 * st(.30, .75, .5 + .5 * np.cos(2 * np.pi * f)) if zeb != "rol" else .22 * np.sqrt(np.maximum(0, 1 - (2 * (f % 1) - 1) ** 2)))
    for str_, ksz, lx, lz, rx, rz, _ in A.lampy:
        m = (s1 < 3.2) if str_ == "p" else (s1 > L - 3.2)
        if ksz == "o": e = np.hypot((ax - lx) / rx, (z - lz) / rz); h = .62 * st(1.40, 1.12, e) - .20 * dzwon(e - .97, .07) + .42 * np.clip(1 - e * e, 0, 1)
        else: h = .5 * st(.20, -.30, pros(ax - lx, z - lz, rx, rz, .35)) - (.16 * dzwon(pros(ax - lx, z - lz, rx - .32, rz - .32, .2), .08) if det > 1 and rz > 1 else 0)
        w = w - np.where(m, h, 0)
    if det > 1: w = w + A.przem(x, s, z, s1)
    if det > 1:
        lin = 0.
        for P in A.lbok: lin = np.maximum(lin, np.where(ax > 6, dzwon(P(s, z), .15), 0) * lbz(A, s, z))
        for P in A.lgora: lin = np.maximum(lin, np.where(z > A.lgz, dzwon(P(ax if P.G.shape[0] * P.h < 26 else x, s), .17) * st(-.1, .5, g), 0))
        w = w + .26 * lin
    for ks, kz, ka, kb in A.klamki: w = w - np.where(ax > 8, .5 * st(.16, -.24, pros(s - ks, z - kz, ka, kb, .3)), 0)
    for pz, pg, p0, p1, ph in A.pasy: w = w - np.where(ax > 8, ph * dzwon(z - pz, pg) * st(p0 - .6, p0 + .6, s) * st(p1 + .6, p1 - .6, s), 0)
    d = d + w; d = rmax(d, luk, .28); pl = rmax(ax - A.hw(s) + 1.7, np.maximum(3.2 - s1, s1 - L + 3.2), 2.); d = np.maximum(d, A.zb + .45 - z)
    if det > 1: d = np.maximum(d, -np.maximum(pl - .28, z - A.zb - 1.7))                                                                  # szpara wokół podwozia tylko w teksturze
    b = rmax(np.maximum(pl, z - A.zb - 2.2), A.zb - z, .45); b = rmax(b, luk, .2)
    if det > 1: b = b - np.where(z < A.zb + 1.2, spodni(A, x, s), 0)
    C = [(LAKIER, d), (SPOD, b)]
    for str_, zc, zh, wy in A.zderz:
        t = rmax(np.minimum(a, 9) - wy, np.abs(z - zc) - zh, .5); t = rmax(t, (s1 - 4.) if str_ == "p" else (L - 4. - s1), .4)
        C.append((SPOD if A.spodk == "cynk" else CHROM, t))
    for k, sk in enumerate(A.kola): C.append((STAL, np.maximum(np.hypot(s - sk, z - A.wr[k]) - .62, ax - A.hw(sk) + A.wsz - .6)))
    if A.nr == 2: C.append((STAL, pretbrak(A, x, s, z)))
    C += A.extra(x, s, z, det > 1); D = np.stack([c[1] for c in C]); 
    if not czesci: return D.min(0)
    i = D.argmin(0); return D.min(0), np.array([c[0] for c in C])[i], np.where(i == 0, szk, 0)


def pretbrak(A, x, s, z):      # goła, lekko zgięta ośka tam, gdzie brakuje koła (lewe tylne)
    sk = A.kola[1]; xk = -A.hw(sk) + .9; u = np.clip((-x - 8) / 6, 0, 1); q = np.hypot(s - sk - .5 * u * u, z - A.wr[1] + .7 * u * u); return np.minimum(np.maximum(q - .62, np.maximum(xk - x, x + 5)), np.sqrt(q * q + (x - xk) ** 2) - .82)


def spodni(A, x, s):
    """Wypukłości metalowego podwozia: ramka, żebra, nity i napisy (czytane od spodu)."""
    L = A.L; ax = np.abs(x); s0, s1 = A.kola[0] + A.R + 1.4, A.kola[1] - A.R - 1.4; cs = .5 * (s0 + s1); h = .28 * st(.12, -.12, np.abs(pros(x, s - cs, 9.4, .5 * (s1 - s0), 1.)) - .25)
    for t, wys, v in A.napisy: h = np.maximum(h, .30 * A.masks[t](s - cs, -x - v * .86))
    for sn in (A.kola[0] + .0, A.kola[1] - 0.):
        h = np.maximum(h, .35 * st(.15, -.15, pros(x, s - sn, 7.6, 2.2, .8))); q = np.hypot(x, s - sn); h = np.maximum(h, np.where(q < 1.75, .55 + .30 * np.sqrt(np.clip(1 - (q / 1.75) ** 2, 0, 1)) - .35 * st(.55, .3, q), 0)); h = h - .25 * dzwon(q - 2.05, .2)
    for i in (-1, 0, 1): h = np.maximum(h, .25 * st(.12, -.12, np.maximum(np.abs(ax - 6 - i * 1.5) - .3, np.abs(s - A.kola[1] - A.R * .5 - 5.2) - 2.2)))
    return h


KOLO = {      # felgi: promień srebrnego środka względem koła i kształt
    0: dict(f=.60), 1: dict(f=.62), 2: dict(f=.68), 3: dict(f=.58), 4: dict(f=.70)}


def pole_kola(T, x, s, z, det=2, czesci=False):
    """Koło w swoim środku: x - oś, na zewnątrz dodatnia."""
    r, w = T.r, T.w; q = np.hypot(s, z); fi = np.arctan2(s, z); f = KOLO[T.typ]["f"] * r; d = rmax(q - r, np.abs(x) - .5 * w, .75); p = np.where(x > 0, 1., 0.)
    g = .55 * st(f + .30, f - .25, q) - .30 * dzwon(q - f - .28, .28)                                  # zagłębiony środek, wypukły rant felgi
    if T.typ == 0: g = g - .45 * st(1.9, 1.5, q) + (det > 1) * .30 * st(.18, -.18, np.hypot(q - f * .72, (((fi / (2 * np.pi) * 8) % 1) - .5) * 2 * np.pi / 8 * f * .72) - .42)
    elif T.typ == 1: g = g - .50 * st(f * .62, f * .30, q) + (det > 1) * .10 * dzwon(q - f * .72, .2)
    elif T.typ == 2: k = np.abs(((fi / (2 * np.pi) * 5) % 1) - .5) * 2 * np.pi / 5 * q; g = g + (det > 1) * (.42 * st(-.05, .35, k - .62 - .10 * q) * st(1.1, 1.5, q) * st(f, f - .4, q)); g = g - .42 * st(1.5, 1.2, q)
    elif T.typ == 3: g = g + .35 * st(f * .8, f * .5, q) - .75 * st(1.5, 1.2, q) - (det > 1) * .35 * st(.15, -.15, np.hypot(q - f * .74, (((fi / (2 * np.pi) * 6) % 1) - .5) * 2 * np.pi / 6 * f * .74) - .34)
    else: k = np.abs(((fi / (2 * np.pi) * 5) % 1) - .5) * 2 * np.pi / 5 * q; g = g + (det > 1) * .5 * st(.15, -.2, np.maximum(k * -1 + .75, np.abs(q - f * .62) - f * .20)) - .4 * st(1.3, 1., q)
    g = np.where(q < .95, np.minimum(g, .2) - .55 * np.sqrt(np.clip(1 - (q / .95) ** 2, 0, 1)), g); b = .5 * st(r - 1.1, r - 1.5, q)
    if det > 1: g = g + .10 * dzwon(q - r * .84, .12); d = d + .13 * dzwon(np.abs(x) - .22 * w, .16) * st(r - .5, r - .2, q)
    d = d + np.where(x > 0, g, b) * st(.5 * w - 1.6, .5 * w - .9, np.abs(x)); part = np.where((x > 0) & (q < .95), STAL, np.where((x > 0) & (q < f + .42), CHROM, GUMA)); return (d, part, np.zeros(x.shape)) if czesci else d


# =================================================================== 4. siatki lekkie i płaty UV
def gradient(f, P, e):
    x, s, z = P.T; g = np.stack([f(x + e, s, z) - f(x - e, s, z), f(x, s + e, z) - f(x, s - e, z), f(x, s, z + e) - f(x, s, z - e)], 1); return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-9)


def siatka_auta(A, ile):
    import openvdb
    h = .25; f1 = lambda x, s, z: pole(A, x, s, z, 1); lo = np.array([-17.5, -2.6, 1.2]); hi = np.array([17.5, A.L + 2.6, 33.]); n = np.ceil((hi - lo) / h).astype(int) + 1; n[0] |= 1; lo[0] = -(n[0] - 1) * h / 2
    X, S, Z = np.meshgrid(*[(lo[i] + np.arange(n[i]) * h).astype(F) for i in range(3)], indexing="ij"); D = rown(f1, X.ravel(), S.ravel(), Z.ravel()).reshape(n).astype(F); del X, S, Z
    g = openvdb.FloatGrid(background=5.); g.copyFromArray(np.clip(D, -5, 5)); V, Q = g.convertToQuads(isovalue=0.); V = lo + V.astype(float) * h; Q = Q.astype(int)
    me = bpy.data.meshes.new("t"); me.from_pydata(V.tolist(), [], Q.tolist()); ob = bpy.data.objects.new("t", me); bpy.context.collection.objects.link(ob); 
    # osobne okruchy (zamknięte bąble w środku) precz
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); zn = np.full(len(bm.verts), -1); grupy = []
    for v in bm.verts:
        if zn[v.index] >= 0: continue
        st_, zn[v.index] = [v], len(grupy); k = 0
        while k < len(st_):
            for e in st_[k].link_edges:
                u = e.other_vert(st_[k])
                if zn[u.index] < 0: zn[u.index] = len(grupy); st_.append(u)
            k += 1
        grupy.append(st_)
    naj = max(len(q) for q in grupy); bmesh.ops.delete(bm, geom=[v for q in grupy if len(q) < naj for v in q], context="VERTS"); bmesh.ops.triangulate(bm, faces=bm.faces); bm.to_mesh(me); nt = len(me.polygons); bm.free()
    q = np.array([v.co for v in me.vertices]); ukryte = (q[:, 2] < A.zb + .5) | ((np.abs(q[:, 0]) < A.hw(q[:, 1]) - 1.2) & (q[:, 2] < 12.) & (np.minimum(np.abs(q[:, 1] - A.kola[0]), np.abs(q[:, 1] - A.kola[1])) < A.R + .3)); vg = ob.vertex_groups.new(name="w"); vg.add(np.where(~ukryte)[0].tolist(), .25, "REPLACE"); vg.add(np.where(ukryte)[0].tolist(), 1., "REPLACE")
    wazne = np.zeros(len(q), bool)
    for str_, ksz, lx, lz, rx, rz, _ in A.lampy: wazne |= (np.hypot(np.abs(q[:, 0]) - lx, q[:, 2] - lz) < rx * 1.5) & (q[:, 1] < 6) & (ksz == "o") & (str_ == "p")
    for k in (0, 1): wazne |= (np.abs(np.hypot(q[:, 1] - A.kola[k], q[:, 2] - A.wr[k]) - A.R) < .5) & (np.abs(q[:, 0]) > A.hw(q[:, 1]) - .8) & (q[:, 2] > 3.6)
    vg.add(np.where(wazne)[0].tolist(), .06, "REPLACE")
    m = ob.modifiers.new("d", "DECIMATE"); m.ratio = ile / nt; m.vertex_group = "w"; m.vertex_group_factor = 1.; m.use_collapse_triangulate = True
    lek = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); bm = bmesh.new(); bm.from_mesh(lek)
    for _ in range(3): bmesh.ops.beautify_fill(bm, faces=bm.faces, edges=[e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(9) < .10], method="ANGLE")
    bm.to_mesh(lek); bm.free(); V = np.array([v.co for v in lek.vertices]); T = np.array([p.vertices[:] for p in lek.polygons]); bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); bpy.data.meshes.remove(lek)
    def zle(V):       # ścianki odwrócone albo stojące w poprzek powierzchni
        q = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-12; return (q * gradient(f1, V[T].mean(1), .2)).sum(1) * zn_ < .15
    q = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); zn_ = np.sign((q * gradient(f1, V[T].mean(1), .2)).sum()); kr = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0); st0 = len(np.where(zle(V))[0])
    for obieg in range(14):
        V = V - gradient(f1, V, .12) * np.clip(f1(*V.T), -.12, .12)[:, None]; q = zle(V)
        if obieg > 10 or not q.any(): continue
        w = np.zeros(len(V), bool); w[T[q]] = True; s_, k = np.zeros_like(V), np.zeros(len(V)); np.add.at(s_, kr[:, 0], V[kr[:, 1]]); np.add.at(s_, kr[:, 1], V[kr[:, 0]]); np.add.at(k, kr.ravel(), 1); m = s_ / k[:, None] - V; g = gradient(f1, V, .3); m -= g * (m * g).sum(1, keepdims=True); V = V + m * .5 * w[:, None]
    q = V[T].mean(1); log(f"  pod spodem i w nadkolach {(q[:, 2] < A.zb + .5).sum()} trójkątów, nad pasem {(q[:, 2] > 15).sum()}"); log(f"  siatka: {nt} -> {len(T)} trójkątów, {len(V)} wierzchołków, części {len(grupy)}, złe ścianki {st0} -> {zle(V).sum()}"); T = T if zn_ > 0 else T[:, ::-1]; N = gradient(f1, V, .30)
    for _ in range(8):       # normalna wierzchołka nie może wskazywać za ściankę
        q = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); q /= np.linalg.norm(q, axis=1, keepdims=True) + 1e-12; m = np.where(((q * N[T].mean(1)).sum(1) < .2) | ((q[:, None] * N[T]).sum(2).min(1) < -.2))[0]
        for i in m: N[T[i]] += .4 * q[i]
        N /= np.linalg.norm(N, axis=1, keepdims=True)
    return V, T, N


OSIE = np.array([(1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1)], float)      # układ (x, s, z)


def platy(V, T, wagi):
    """Dzieli siatkę na płaty rzutowane wzdłuż osi, bez nakładania. Zwraca UV [mm] na rogach i numer płata."""
    a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]; N = np.cross(b - a, c - a); pole_ = np.linalg.norm(N, axis=1) + 1e-12; N /= pole_[:, None]; n = len(T); kr = {}
    for i, t in enumerate(T):
        for j in range(3): kr.setdefault(tuple(sorted((t[j], t[(j + 1) % 3]))), []).append(i)
    sas = [[] for _ in range(n)]
    for e, l in kr.items():
        if len(l) == 2: d = np.linalg.norm(V[e[0]] - V[e[1]]); sas[l[0]].append((l[1], d)); sas[l[1]].append((l[0], d))
    K = N @ OSIE.T; et = np.argmax(K * wagi, 1)
    for _ in range(12):                                     # wygładzanie granic
        zm = 0
        for i in range(n):
            g = np.zeros(6)
            for j, d in sas[i]: g[et[j]] += d
            g = g / (g.sum() + 1e-9) * .55 + K[i] * wagi; g[K[i] < .17] = -9; q = int(np.argmax(g))
            if q != et[i] and g[q] > -9: et[i] = q; zm += 1
        if not zm: break
    et = et.copy(); wyd = np.zeros(n, int)
    def skladowe():
        zn = np.full(n, -1); k = 0
        for i in range(n):
            if zn[i] >= 0: continue
            zn[i] = k; q = [i]
            while q:
                u = q.pop()
                for j, _ in sas[u]:
                    if zn[j] < 0 and et[j] == et[u] and wyd[j] == wyd[u]: zn[j] = k; q.append(j)
            k += 1
        return zn, k
    for _ in range(4):                                      # drobne płatki do sąsiadów
        zn, k = skladowe(); P = np.bincount(zn, pole_, k); zm = 0
        for u in np.where(P < 14)[0]:
            F_ = np.where(zn == u)[0]; g = np.zeros(6)
            for i in F_:
                for j, d in sas[i]:
                    if zn[j] != u: g[et[j]] += d
            for q in np.argsort(-g):
                if g[q] > 0 and K[F_, q].min() > .10: et[F_] = q; zm += 1; break
        if not zm: break
    def rzut(P, e): return np.stack([(P[..., 1] * [-1, 1][e]) if e < 2 else P[..., 0] * [0, 0, 1, -1, 1, -1][e], P[..., 2] if e < 4 else -P[..., 1]], -1)      # bez lustra w rzeczywistym układzie
    for obieg in range(8):                                  # nakładki: głębsze ścianki dostają własny płat
        zn, k = skladowe(); zm = 0
        for u in range(k):
            F_ = np.where(zn == u)[0]
            if len(F_) < 2: continue
            e = et[F_[0]]; U = rzut(V[T[F_]], e); g = (V[T[F_]].mean(1) @ OSIE[e]); lo = U.reshape(-1, 2).min(0); R = 9.; wym = np.ceil((U.reshape(-1, 2).max(0) - lo) * R).astype(int) + 2; bf = np.full(wym, -1); zle = set()
            for m in np.argsort(-g):
                p = (U[m] - lo) * R; i0, j0 = np.floor(p.min(0)).astype(int); i1, j1 = np.ceil(p.max(0)).astype(int); I, J = np.meshgrid(np.arange(i0, i1 + 1) + .5, np.arange(j0, j1 + 1) + .5, indexing="ij"); d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[1, 1] - p[0, 1]) * (p[2, 0] - p[0, 0])
                if abs(d) < 1e-9: continue
                w1 = ((I - p[0, 0]) * (p[2, 1] - p[0, 1]) - (J - p[0, 1]) * (p[2, 0] - p[0, 0])) / d; w2 = ((p[1, 0] - p[0, 0]) * (J - p[0, 1]) - (p[1, 1] - p[0, 1]) * (I - p[0, 0])) / d; M = (w1 > .02) & (w2 > .02) & (w1 + w2 < .98); I, J = I[M].astype(int), J[M].astype(int)
                if len(I) and (bf[I, J] >= 0).sum() > max(1, .12 * len(I)): zle.add(m)
                else: bf[I, J] = m
            if zle: wyd[F_[list(zle)]] = wyd.max() + 1; zm += 1
        if not zm: break
    zn, k = skladowe(); P = np.bincount(zn, pole_ / 2, k); log('  pola płatów mm2:', np.sort(P)[::-1][:14].astype(int).tolist(), 'drobnych <2 mm2:', int((P < 2).sum())); UV = np.zeros((n, 3, 2))
    for i in range(n): UV[i] = rzut(V[T[i]], et[i])
    det = (UV[:, 1, 0] - UV[:, 0, 0]) * (UV[:, 2, 1] - UV[:, 0, 1]) - (UV[:, 1, 1] - UV[:, 0, 1]) * (UV[:, 2, 0] - UV[:, 0, 0]); log(f"  płaty UV: {k}, odwróconych ścianek {(det >= 0).sum()}"); return UV, zn, et


def siatka_kola(T):
    r, w = T.r, T.w * .5; f = KOLO[T.typ]["f"] * r; n = 32; pf = lambda x, s, z: pole_kola(T, x, s, z, 1)
    Rq = [0, .98, f - .28, f + .32, r - .75, r - .12]; C = [(q, w + 1.) for q in Rq]
    def rzuc(q, x0, kier):          # wysokość ścianki bocznej koła przy promieniu q
        t = np.full(1, x0)
        for _ in range(60): t = t - kier * np.clip(pf(t, np.array([q * .309]), np.array([q * .951])), -.3, .3) * .7
        return float(t[0])
    pr = [(q, rzuc(q, w + 1., 1)) for q in Rq] + [(r, w - .75), (r, -w + .75), (r - 1.2, None), (0, None)]; pr = [(q, rzuc(max(q, .3), -w - 1., -1) if x is None else x) for q, x in pr]
    V, idx = [], []
    for q, x in pr:
        if q == 0: idx.append([len(V)] * n); V.append((x, 0, 0)); continue
        idx.append(list(range(len(V), len(V) + n))); V += [(x, q * math.sin(2 * math.pi * i / n), q * math.cos(2 * math.pi * i / n)) for i in range(n)]
    V = np.array(V); Tr, UV, zn = [], [], []; ip = len(Rq)                                  # pierścienie 0..ip-1 przód, ip..ip+1 bieżnik
    for k in range(len(pr) - 1):
        g = 0 if k < ip else 1 if k == ip else 2
        for i in range(n):
            j = (i + 1) % n; q = [(k, i), (k, j), (k + 1, j), (k + 1, i)]
            for t in ((0, 1, 2), (0, 2, 3)):
                v = [idx[q[m][0]][q[m][1]] for m in t]
                if len(set(v)) < 3: continue
                P = V[v]
                if g == 0: uv = [(-p[1], p[2]) for p in P]
                elif g == 2: uv = [(p[1], p[2]) for p in P]
                else: uv = [((i + (q[m][1] != i)) * 2 * math.pi * r / n, P[o][0]) for o, m in enumerate(t)]
                uv = np.array(uv, float); nr = np.cross(P[1] - P[0], P[2] - P[0]); c = P.mean(0); zewn = nr @ ([1, 0, 0] if g == 0 else [-1, 0, 0] if g == 2 else [0, c[1], c[2]])
                if zewn < 0: v = [v[0], v[2], v[1]]; uv = uv[[0, 2, 1]]
                Tr.append(v); UV.append(uv); zn.append(g)
    return V, np.array(Tr), gradient(pf, V, .30), np.array(UV), np.array(zn)


def upakuj(OB, rozm):
    """Układa płaty w kwadracie: od największych, każdy najniżej jak się da (splot masek), skala dobierana połowieniem."""
    G = 512; PL = []
    for O in OB:
        O.uv = np.zeros((len(O.T), 3, 2))
        for p in range(O.zn.max() + 1):
            m = O.zn == p
            if m.any(): U = O.UV[m] * O.skala[p]; U = U - U.reshape(-1, 2).min(0); a, b = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]; PL.append((O, m, U, np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0]).sum() / 2))
    PL.sort(key=lambda q: -q[3]); cale = sum(q[3] for q in PL)
    def maska(U, sk):
        w = np.ceil(U.reshape(-1, 2).max(0) * sk).astype(int) + 2; M = np.zeros(w, bool)
        for p in U * sk + 1.:
            i0, j0 = np.floor(p.min(0) - .5).astype(int); i1, j1 = np.ceil(p.max(0) + .5).astype(int); i0, j0 = max(i0, 0), max(j0, 0); I, J = np.ogrid[i0:min(i1, w[0]), j0:min(j1, w[1])]; ok = True; zn = np.sign((p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[1, 1] - p[0, 1]) * (p[2, 0] - p[0, 0])) or 1
            for k in range(3): a, e = p[k], p[(k + 1) % 3] - p[k]; ok = ok & (zn * (e[0] * (J + .5 - a[1]) - e[1] * (I + .5 - a[0])) >= -1.0 * (abs(e[0]) + abs(e[1])))
            M[i0:min(i1, w[0]), j0:min(j1, w[1])] |= ok
        return M
    def uloz(sk):
        Z = np.zeros((G, G), F); W = []
        for O, m, U, _ in PL:
            M = maska(U, sk); naj = None; fZ = np.fft.rfft2(Z)
            for ob in (0, 1):
                Q = np.rot90(M, ob); h, w = Q.shape
                if h > G or w > G: continue
                q = np.zeros((G, G), F); q[:h, :w] = Q; k = np.fft.irfft2(fZ * np.conj(np.fft.rfft2(q)), (G, G))[:G - h + 1, :G - w + 1] < .5; r = np.argmax(k.any(1))
                if k[r].any() and (naj is None or r + h < naj[0]): naj = (r + h, r, int(np.argmax(k[r])), ob, Q)
            if naj is None: return None
            _, i, j, ob, Q = naj; Z[i:i + Q.shape[0], j:j + Q.shape[1]] += Q; W.append((i, j, ob, M.shape))
        return W
    d, g, dob = .60, .92, None
    for _ in range(6):
        s_ = .5 * (d + g); sk = G * math.sqrt(s_ / cale); W = uloz(sk)
        if W: d = s_; dob = (W, sk)
        else: g = s_
    if dob is None: sk = G * math.sqrt(.5 / cale); dob = (uloz(sk), sk)
    W, sk = dob
    for (O, m, U, _), (i, j, ob, ks) in zip(PL, W):
        q = U * sk + 1.; q = np.stack([ks[1] - q[..., 1], q[..., 0]], -1) if ob else q; O.uv[m] = (q + [i, j]) / G
    log(f"atlas: zajęte {d * 100:.0f}%, {len(PL)} płatów, gęstość {sk / G * rozm:.1f} px/mm")


def rogi(O):
    """Styczne jak w MikkTSpace, liczone przez Blendera na gotowej siatce."""
    me = bpy.data.meshes.new("s"); me.from_pydata(O.V.tolist(), [], O.T.tolist()); l = me.uv_layers.new(name="UV"); l.data.foreach_set("uv", O.uv.ravel().astype(F)); me.normals_split_custom_set_from_vertices(O.N.tolist()); me.calc_tangents(uvmap="UV"); n = len(me.loops)
    t = np.zeros(n * 3, F); me.loops.foreach_get("tangent", t); z = np.zeros(n, F); me.loops.foreach_get("bitangent_sign", z); bpy.data.meshes.remove(me); return t.reshape(-1, 3, 3).astype(float), z.reshape(-1, 3).astype(float)


def rastruj(O, R):
    """Które teksele należą do obiektu: indeks, trójkąt i wagi."""
    n = R; bf = np.full((n, n), -1, np.int32); W = np.zeros((n, n, 2), F); U = O.uv * R
    for luz in (.9, 0.):
        for t in range(len(U)):
            p = U[t]; d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[1, 1] - p[0, 1]) * (p[2, 0] - p[0, 0])
            if abs(d) < 1e-7: continue
            i0, j0 = np.maximum(np.floor(p.min(0) - luz - .5), 0).astype(int); i1, j1 = np.minimum(np.ceil(p.max(0) + luz + .5), n - 1).astype(int); I, J = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1), indexing="ij"); x, y = I + .5, J + .5
            w1 = ((x - p[0, 0]) * (p[2, 1] - p[0, 1]) - (y - p[0, 1]) * (p[2, 0] - p[0, 0])) / d; w2 = ((p[1, 0] - p[0, 0]) * (y - p[0, 1]) - (p[1, 1] - p[0, 1]) * (x - p[0, 0])) / d; w0 = 1 - w1 - w2
            e = [np.linalg.norm(p[2] - p[1]), np.linalg.norm(p[0] - p[2]), np.linalg.norm(p[1] - p[0])]; M = (w0 * abs(d) / (e[0] + 1e-9) >= -luz) & (w1 * abs(d) / (e[1] + 1e-9) >= -luz) & (w2 * abs(d) / (e[2] + 1e-9) >= -luz)
            if luz: M &= bf[J, I] < 0
            j, i = J[M], I[M]; bf[j, i] = t; W[j, i, 0] = np.clip(w1[M], -.5, 1.5); W[j, i, 1] = np.clip(w2[M], -.5, 1.5)
    j, i = np.where(bf >= 0); w = W[j, i].astype(float); return j, i, bf[j, i], np.stack([1 - w.sum(1), w[:, 0], w[:, 1]], 1)


# =================================================================== 5. tekstury
CYNK = np.array((.40, .40, .405)); PIACH = np.array((.170, .125, .080))


class Farby:
    """Stan malowania tekseli jednego obiektu."""
    def __init__(c, x, s, z, nl): c.x, c.s, c.z, c.ax = x, s, z, np.abs(x); c.bok = st(.42, .62, np.abs(nl[:, 0])); c.gora = st(.40, .62, nl[:, 2]) * (z > 5); c.przod = st(.4, .62, -nl[:, 1]); c.ns = nl[:, 1]
    def ub(c, s0): return np.where(c.x > 0, s0 - c.s, c.s - s0)             # w prawo dla patrzącego na bok auta

    def druk(c, m, kolor, duzy=0):
        m = np.clip(m, 0, 1) * (1 - c.tar * (.85 if duzy else 1.)); c.kol[:] = c.kol * (1 - m[:, None]) + np.array(kolor) * m[:, None]; c.nad = np.maximum(c.nad, m)


def maluj(O, P, n, nl, kr, kr1, ao, cz, szk):
    """Kolor, szorstkość, metaliczność i wysokość odprysków dla tekseli (P w układzie x, s, z auta albo koła)."""
    x, s, z = P.T; A = O.A; zi = A.ziarno + O.zi; N = len(x); wyp = st(.40, 2.3, kr1); wkl = st(-.5, -2.6, kr); duz = fbm(x, s, z, 9., zi, 3); sr = fbm(x, s, z, 2.2, zi + 5, 3); dr = fbm(x, s, z, .55, zi + 9, 3); mik = szum(x, s, z, .16, zi + 13); h = np.zeros(N); brud = np.zeros(N)
    kol = np.zeros((N, 3)); szo = np.full(N, .5); met = np.zeros(N); c = Farby(x, s, z, nl); c.kol = kol; c.nad = np.zeros(N)
    metal = CYNK * (.72 + .42 * sr[:, None] + .16 * (mik[:, None] - .5)) * (1 - .28 * st(.55, .75, duz)[:, None] * np.array((.6, .8, 1.))); mszo = .40 + .30 * sr
    # rysy: krótkie łuki przecinające powierzchnię; r1 - w lakierze, r2 - do metalu
    los_ = np.random.default_rng(zi); r1, r2 = np.zeros(N), np.zeros(N); L = A.L if O.rodz == "auto" else 0
    if L:
        for k in range(260):
            i = los_.integers(N); p0, n0 = P[i], nl[i]
            if n0[2] < -.3: continue
            v = np.cross(n0, los_.normal(size=3)); v[2] *= .45; v -= n0 * (v @ n0); v /= np.linalg.norm(v) + 1e-9; w = np.cross(n0, v); dl = los_.uniform(.5, 3.) if k % 9 else los_.uniform(5, 11); sze = los_.uniform(.010, .045); q = np.where((np.abs(x - p0[0]) < dl) & (np.abs(s - p0[1]) < dl) & (np.abs(z - p0[2]) < dl) & (nl @ n0 > .3))[0]; D = P[q] - p0; u = D @ v / dl
            d = np.abs(D @ w + los_.normal() * .55 * u * u * min(1, dl / 5) + .10 * (dr[q] - .5)); m = np.clip((sze - d) / .035 + .5, 0, 1) * st(1, .7, np.abs(u)) * los_.uniform(.35, 1) ** 1.6 * st(.30, .55, sr[q] + .2 * los_.random()) * st(.30, .5, dr[q] + .2 * los_.random()); (r1 if k % 4 else r2)[q] = np.maximum((r1 if k % 4 else r2)[q], m)
    lak = cz == LAKIER; sz = lak & (szk > .01)
    if lak.any():
        kol[:] = np.array(A.kol) * (.90 + .20 * duz[:, None]); szo[:] = .20 + .16 * st(.35, .75, sr) + .10 * duz; met[:] = A.met; c.tar = np.clip(st(.52, .66, .55 * sr + .30 * duz + .15 * dr + .35 * wyp + .06 * st(.4, .8, dr)) + r1 * .7 + r2 * .8, 0, 1)
        A.farba(c); met[:] = met * (1 - c.nad); szo[:] = szo * (1 - c.nad) + (.38 + .1 * sr) * c.nad; nier = .10 * (dr - .5)
        for str_, Pk, gl, zeb, skok in A.kraty:
            m = st(.10 + nier, -.08 + nier, Pk(s, z) if str_ == "b" else Pk(x, z)) * ((np.abs(x) > 9) if str_ == "b" else (s < 4.5) if str_ == "p" else (s > L - 4.5)); k = np.array((.36, .36, .365)) if zeb == "rol" else np.array((.016, .016, .017)); kol[:] = kol * (1 - m[:, None]) + k * m[:, None]; met[:] = met * (1 - m) + (.55 if zeb == "rol" else 0) * m; szo[:] = szo * (1 - m) + .45 * m
            if zeb in ("poz", "pion"): f = (z if zeb == "poz" else np.abs(x)) / skok; m2 = m * st(.55, .85, .5 + .5 * np.cos(2 * np.pi * f)) * st(.65, .45, sr) * st(0, -.35, Pk(x, z)); kol[:] = kol * (1 - m2[:, None]) + np.array((.45, .45, .45)) * m2[:, None]; met[:] = np.maximum(met, .7 * m2)
        cz_ = np.broadcast_to(A.czarne(c), N) * 1.; kol[:] = kol * (1 - cz_[:, None]) + .015 * cz_[:, None]; met[:] *= 1 - cz_; szo[:] = np.where(cz_ > .5, .45, szo)
        lamp = np.zeros(N)
        for str_, ksz, lx, lz, rx, rz, ko in A.lampy:
            e = (np.hypot(np.abs(x) - lx, (z - lz) * rx / rz) - rx * 1.24) if ksz == "o" else pros(np.abs(x) - lx, z - lz, rx + .12, rz + .12, .4); m = st(.07, -.07, e + nier * 1.6) * ((s < 6) if str_ == "p" else (s > L - 6)); m = m * (1 - .7 * st(.60, .72, .5 * sr + .5 * dr + .12 * wyp)); lamp = np.maximum(lamp, m); k = {"s": (.62, .62, .61), "p": (.62, .20, .01), "c": (.15, .003, .004)}[ko]
            kol[:] = kol * (1 - m[:, None]) + np.array(k) * m[:, None]; met[:] = met * (1 - m) + (.75 if ko == "s" else 0) * m; szo[:] = szo * (1 - m) + (.30 if ko == "s" else .16) * m
            if ko == "c": r = m * st(-.36, -.30, e) * st(.62, .50, .5 * sr + .5 * dr); kol[:] = kol * (1 - r[:, None]) + .58 * r[:, None]; met[:] = np.maximum(met, .8 * r); szo[:] = szo * (1 - r) + .32 * r
        # odpryski do gołego odlewu: gęste na krawędziach, dachu i rogach, rzadkie na płaskich ściankach
        W = np.clip(A.zuz * (.42 * st(.22, .75, kr1) * st(.38, .62, duz) + .80 * wyp + .10 * st(.55, .95, nl[:, 2]) + .30 * st(.75, .97, nl[:, 2]) * (z > .8 * z.max()) * st(.36, .56, duz) + .50 * st(.50, .74, duz) - .05), 0, 1.1) * (1 - .8 * wkl); pl = lambda sk, z0: fbm(x, s, z, sk, z0, 4) + .10 * (dr - .5)
        o1 = (pl(3.1, zi + 20) - .79 + .26 * W) * 3.6; o2 = (pl(1.15, zi + 25) - .81 + .30 * W) * 1.5; o3 = plamy(x, s, z, .55, np.clip(W * 1.1 - .36, 0, .8), zi + 30); kraw = (wyp - 1.06 + 1.5 * (sr - .5) + .9 * (duz - .5) + .8 * (dr - .5)) * .5 - 3 * (1 - st(0, .25, wyp))
        o1, o2, o3, kraw = [q - 1.2 * lamp for q in (o1, o2, o3, kraw)]
        od = np.maximum(np.maximum(o1, o2), np.maximum(o3, kraw)) + (mik - .5) * .05; m = np.clip(od / .045 + .5, 0, 1); m = np.maximum(m, r2 * .95); br = dzwon(od + .05, .05) * (1 - r2)
        kol[:] = kol * (1 + .22 * r1[:, None]) + .035 * r1[:, None]; kol[:] = kol * (1 - .22 * br[:, None]); kol[:] = kol * (1 - m[:, None]) + metal * m[:, None]; met[:] = met * (1 - m) + .96 * m; szo[:] = np.clip(szo + .18 * r1, 0, 1) * (1 - m) + mszo * m; h -= (.035 + .035 * st(.02, .35, od)) * m + .014 * r1; h += .012 * (szum(x, s, z, .9, zi + 60) - .5)
    if sz.any():      # szyba: jeden ciemny wkład z przezroczystego plastiku, w środku majaczą fotele
        nb = np.abs(nl[:, 0]) > .6; pas = .5 * (A.kola[0] + A.kola[1]); fot = 0.
        for sf in (.47, .66): u = s - A.L * sf - .25 * (z - 17); fot = np.maximum(fot, np.where(nb, st(.5, -.5, pros(u, z - 15.5, 1.5, 4.6 if A.nr != 3 else 2.2, 1.)), 0))
        fot = np.maximum(fot, np.where(~nb, st(.5, -.5, pros(np.abs(x) - 4.9, z - 14.5, 2.9, 5.6 if A.nr != 3 else 1.5, 1.4)), 0)); fot = np.maximum(fot, np.where(~nb & (s < .5 * A.L), .7 * st(.35, .05, np.abs(np.hypot(x + 5., z - (18.6 if A.nr != 4 else 18.8)) - 1.7)), 0)); gk = np.array(A.szk) * (.8 + .5 * sr[:, None]) + np.array(A.fotel) * fot[:, None] * .50 * (.45 + .9 * st(12, 22, z)[:, None])
        r = .55 * np.clip(r1 + r2, 0, 1); mg = np.clip(szk, 0, 1); gk = gk + .16 * r[:, None] + .02 * st(.5, .8, duz)[:, None] * mik[:, None]; sg = .045 + .07 * st(.45, .8, sr) + .12 * st(.55, .8, duz) + .4 * r; kol[:] = np.where(sz[:, None], kol * (1 - mg[:, None]) + gk * mg[:, None], kol); met[:] = np.where(sz, met * (1 - mg), met); szo[:] = np.where(sz, szo * (1 - mg) + sg * mg, szo); h = np.where(sz, h * (1 - mg) - .02 * r * mg, h)
    def czesc(k, kk, ss, mm, mk=None):
        q = cz == k
        if mk is not None: kol[:] = kol * (1 - mk[:, None]) + kk * mk[:, None]; szo[:] = szo * (1 - mk) + ss * mk; met[:] = met * (1 - mk) + mm * mk; return
        if q.any(): kol[q] = np.broadcast_to(kk, (N, 3))[q]; szo[q] = np.broadcast_to(ss, N)[q]; met[q] = np.broadcast_to(mm, N)[q]
        return q
    sr3, dr3 = sr[:, None], dr[:, None]; h = np.where((cz == LAKIER), h, 0) + np.where(cz == SPOD, -.05 * st(.03, -.03, .74 - fbm(x, s, z, .9, zi + 70, 3)), 0)
    if A.spodk == "cynk" or O.rodz != "auto": czesc(SPOD, metal * (.92 + .5 * wyp[:, None]), mszo - .10 * wyp, .96)
    else:            # podwozie malowane na czarno, starte na wypukłościach
        m = np.clip((wyp * 1.1 - .45 - .7 * (dr - .5) + .35 * (sr - .5)) * 5, 0, 1); czesc(SPOD, (.018 + .02 * sr3) * (1 - m[:, None]) + metal * m[:, None], .42 * (1 - m) + mszo * m, .96 * m)
    rdza = st(.42, .72, .5 * sr + .5 * dr + .2 * (duz - .5)); czesc(STAL, np.array((.50, .50, .49)) * (1 - rdza[:, None]) + np.array((.17, .062, .022)) * (.6 + .8 * dr3) * rdza[:, None], .32 + .5 * rdza, 1 - .9 * rdza)
    star = st(.50, .66, .55 * sr + .35 * dr + .10 * duz + .34 * wyp)             # napylane srebro schodzi z plastiku i odsłania szare tworzywo
    czesc(CHROM, np.array((.66, .66, .65)) * (1 - star[:, None]) + np.array((.10, .10, .102)) * star[:, None], .24 + .30 * star + .12 * sr, .95 * (1 - star))
    czesc(NIEB, np.array((.010, .045, .42)) * (.75 + .5 * sr3) + .10 * wyp[:, None] * dr3, .16 + .25 * sr + .2 * wyp, 0.); czesc(CZARNY, .018 + .02 * sr3, .45, 0.); czesc(DRABINA, np.array((.56, .55, .50)) * (.82 + .25 * sr3) + .06 * wyp[:, None], .42 + .2 * sr, 0.)
    if O.rodz == "kolo":
        q = np.hypot(s, z); r = O.K.r; gr = KOLO[O.K.typ]["f"] * r + .42; prz = (x > 0) * 1.; otar = st(.5, .72, .5 * sr + .3 * dr + .35 * wyp + .12 * (q > r - .3)); szcz = np.maximum(fbm(x, s, z, 1.3, zi + 80, 4) - .80 + .24 * st(.5, 1.6, kr1) * (q > r - 1.6), 0); nd = st(0, .11, szcz)
        kol[:] = .010 + .008 * sr3 + (.018 * otar + .022 * nd)[:, None] * (.6 + .8 * dr3); szo[:] = .40 + .2 * sr + .18 * otar + .1 * (q > r - .3); met[:] = 0; h -= .09 * nd + .012 * st(.5, .8, dr) * otar
        czesc(CHROM, np.array((.64, .64, .63)) * (1 - star[:, None]) + np.array((.035, .035, .036)) * star[:, None], .26 + .22 * star + .14 * sr, .95 * (1 - star), prz * np.clip((gr - q) / .045 + .5, 0, 1)); czesc(STAL, np.array((.50, .50, .49)) * (1 - rdza[:, None]) + np.array((.17, .062, .022)) * (.6 + .8 * dr3) * rdza[:, None], .30 + .5 * rdza, 1 - .9 * rdza, prz * np.clip((.95 - q) / .045 + .5, 0, 1))
    else: czesc(GUMA, .012 + .01 * sr3, .5, 0.)
    # brud: zaschnięty piach w zagłębieniach, rowkach i pod spodem
    b = np.clip(1.0 * wkl + .62 * st(.48, .16, ao) + .25 * st(-.2, -.9, nl[:, 2]) - .10, 0, 1.2); b = st(.34, .80, b * (.55 + .75 * sr) + .55 * (dr - .5) + .45 * (sr - .5)); b = np.maximum(b * (.62 + .3 * dr), .16 * st(.56, .82, duz) * dr); b = b * (1 - .82 * st(.2, .9, szk)) * (1 - .8 * (lamp if lak.any() else 0)) * (.32 if O.rodz == 'kolo' else 1.); row = st(.15, .6, wkl)[:, None]; kol[:] = kol * (1 - b[:, None]) + PIACH * (.55 + .7 * dr3) * (1 - .62 * row) * b[:, None]; szo[:] = szo * (1 - b) + .93 * b; met[:] *= 1 - b; h += .03 * b * dr * (1 - np.clip(szk, 0, 1))
    return np.clip(kol, .002, .95), np.clip(szo, .05, 1), np.clip(met, 0, 1), h


def wypal(O, R, KOL, NOR, ORM, ZAJ):
    j, i, tr, w = rastruj(O, R); T = O.T[tr]; P = np.einsum("nk,nkd->nd", w, O.V[T]); nl = np.einsum("nk,nkd->nd", w, O.N[T]); nl /= np.linalg.norm(nl, axis=1, keepdims=True) + 1e-9; t, zn = rogi(O); tg = np.einsum("nk,nkd->nd", w, t[tr]); bz = np.einsum("nk,nk->n", w, zn[tr]); bz = np.where(bz < 0, -1., 1.); f = O.f
    def doklej(x, s, z, a, b, c):        # od lekkiej siatki do dokładnej powierzchni, wzdłuż normalnej
        p, m = np.stack([x, s, z], 1), np.stack([a, b, c], 1); t0 = np.zeros(len(x)); ok = np.ones(len(x), bool)
        for q in (.12, .25, .4, .6): d = f(*(p + m * q).T); ok &= d > 0; t0 = np.where(ok, q, t0)
        for _ in range(16): t0 = np.maximum(t0 - np.clip(f(*(p + m * t0[:, None]).T), -.12, .3) * .8, -.9)
        p = p + m * t0[:, None]; g = gradient(f, p, .07); e = .32; lap = -6 * f(*p.T)
        for o in np.eye(3) * e: lap = lap + f(*(p + o).T) + f(*(p - o).T)
        _, cz, sk = O.fc(*p.T); ok = (g * m).sum(1) > .05; g = np.where(ok[:, None], g, m); lap1 = -6 * O.fk(*p.T)
        for o in np.eye(3) * e: lap1 = lap1 + O.fk(*(p + o).T) + O.fk(*(p - o).T)
        return p, g, lap / e ** 2, lap1 / e ** 2, cz, sk
    p, n, kr, kr1, cz, szk = rown(doklej, *P.T, *nl.T, kaw=20000); 
    def zaslon(x, s, z, a, b, c):        # okluzja z pola: stożek kierunków wokół normalnej
        p, m = np.stack([x, s, z], 1), np.stack([a, b, c], 1); pom = np.where(np.abs(m[:, 2:3]) > .8, [[1., 0, 0]], [[0, 0, 1.]]); u = np.cross(m, pom); u /= np.linalg.norm(u, axis=1, keepdims=True); v = np.cross(m, u); o = 0.
        for k in range(7):
            k_ = (m if k == 6 else m * .55 + (u * math.cos(k * math.pi / 3) + v * math.sin(k * math.pi / 3)) * .835); wid = np.ones(len(x))
            for q in (.45, 1.2, 2.8, 5.5): wid = np.minimum(wid, np.clip(O.fo(*(p + k_ * q).T) / (q * .42), 0, 1))
            o = o + wid * (1.5 if k == 6 else 1)
        return o / 7.5
    ao = rown(zaslon, *p.T, *n.T, kaw=20000); kol, szo, met, h = maluj(O, p, n, nl, kr, kr1, ao, cz, szk)
    # odpryski i rysy do normalnych: różnice wysokości na sąsiednich tekselach
    B = np.full((R, R), np.nan, F); B[j, i] = h; PX = np.full((R, R, 3), np.nan, F); PX[j, i] = p
    def roz(a, o): q = np.roll(a, -1, o) - np.roll(a, 1, o); q1 = np.roll(a, -1, o) - a; q2 = a - np.roll(a, 1, o); return np.where(np.isfinite(q), q * .5, np.where(np.isfinite(q1), q1, np.where(np.isfinite(q2), q2, 0)))[j, i]
    du, dv = roz(PX, 1), roz(PX, 0); hu, hv = roz(B, 1), roz(B, 0); J = np.einsum("nd,nd->n", n, np.cross(du, dv)); ok = np.abs(J) > 1e-5; J = np.where(ok, J, 1.); gr = (hu[:, None] * np.cross(dv, n) + hv[:, None] * np.cross(n, du)) / J[:, None]; dl = np.linalg.norm(gr, axis=1, keepdims=True); gr = gr * np.minimum(1, .8 / (dl + 1e-9)) * ok[:, None]; n = n - gr; n /= np.linalg.norm(n, axis=1, keepdims=True)
    tg = tg - nl * (tg * nl).sum(1, keepdims=True); tg /= np.linalg.norm(tg, axis=1, keepdims=True) + 1e-9; bt = np.cross(nl, tg) * bz[:, None] * O.recz; q = np.stack([(n * tg).sum(1), (n * bt).sum(1), np.maximum((n * nl).sum(1), .08)], 1); q /= np.linalg.norm(q, axis=1, keepdims=True)
    KOL[j, i] = np.where(kol <= .0031308, kol * 12.92, 1.055 * kol ** (1 / 2.4) - .055); NOR[j, i] = q * .5 + .5; ORM[j, i] = np.stack([.25 + .75 * np.clip(ao * 1.08, 0, 1), szo, met], 1); ZAJ[j, i] = True; log(f"  {O.nazwa}: {len(j)} tekseli, odchył normalnych śr. {np.degrees(np.arccos(np.clip(q[:, 2], -1, 1))).mean():.1f} st.")


def rozlej(T, Z, n):
    """Poszerza płaty o n pikseli, resztę wypełnia średnią."""
    Z = Z.copy()
    for _ in range(n):
        s = np.zeros_like(T); k = np.zeros(Z.shape, F)
        for o, d in ((0, 1), (0, -1), (1, 1), (1, -1)): q = np.roll(Z, d, o); s += np.roll(T, d, o) * q[..., None]; k += q
        m = ~Z & (k > 0); T[m] = s[m] / k[m][:, None]; Z = Z | m
    T[~Z] = T[Z].mean(0); return T


def zapisz_jpg(T, plik, jak, srgb):
    h, w, _ = T.shape; im = bpy.data.images.new("z", w, h, alpha=False); im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"; q = np.ones((h, w, 4), F); q[..., :3] = T; im.pixels.foreach_set(q.ravel()); im.file_format = "JPEG"; im.filepath_raw = plik; im.save(filepath=plik, quality=jak); bpy.data.images.remove(im); return os.path.getsize(plik)


# =================================================================== 6. GLB (własny zapis: bez rozszerzeń, JPEG w środku)
def do_gry(V): return np.stack([V[:, 0], V[:, 2], V[:, 1]], 1)            # (x, s, z) -> (x, y w górę, z do tyłu); przód (małe s) patrzy w -z


def zapisz_glb(plik, AUTA, JPG):
    bufor = bytearray(); bv, acc, mesh, node = [], [], [], []
    def wloz(b, cel=None):
        while len(bufor) % 4: bufor.append(0)
        bv.append(dict(buffer=0, byteOffset=len(bufor), byteLength=len(b), **({"target": cel} if cel else {}))); bufor.extend(b); return len(bv) - 1
    def siatka(naz, V, N, T, uv):
        rog = np.concatenate([V[T.ravel()], N[T.ravel()], uv.reshape(-1, 2)], 1); _, i, od = np.unique(np.round(np.concatenate([T.reshape(-1, 1), uv.reshape(-1, 2) * 1e6], 1)).astype(np.int64), axis=0, return_index=True, return_inverse=True); q = rog[i]; od = od.ravel()
        p = q[:, :3].astype("<f4"); a = []
        for d, typ in ((p, "VEC3"), (q[:, 3:6].astype("<f4"), "VEC3"), (np.stack([q[:, 6], 1 - q[:, 7]], 1).astype("<f4"), "VEC2")): acc.append(dict(bufferView=wloz(d.tobytes(), 34962), componentType=5126, count=len(d), type=typ, **(dict(min=[float(v) for v in d.min(0)], max=[float(v) for v in d.max(0)]) if d is p else {}))); a.append(len(acc) - 1)
        acc.append(dict(bufferView=wloz(od.astype("<u2").tobytes(), 34963), componentType=5123, count=len(od), type="SCALAR")); mesh.append(dict(name=naz, primitives=[dict(attributes=dict(POSITION=a[0], NORMAL=a[1], TEXCOORD_0=a[2]), indices=len(acc) - 1, material=0)])); return len(mesh) - 1
    kor = []
    for A in AUTA:
        dz = []; O = A.ob; sr = A.sr; V = do_gry(O.V - sr) / 1000; m = siatka(f"resorak_{A.nr}", V, do_gry(O.N), O.T[:, ::-1], O.uv[:, ::-1])
        wsp = {}
        for naz, x, s, zk, K, przech in A.kolka:
            # lewe koło to prawe obrócone o pół obrotu wokół pionu (nie lustro)
            kl = (K.nazwa, x < 0, przech)
            if kl not in wsp:
                Q, M = K.V.copy(), K.N.copy()
                if x < 0: Q[:, :2] *= -1; M[:, :2] *= -1
                if przech: ca, sa = math.cos(przech), math.sin(przech); R = np.array([[ca, 0, sa], [0, 1, 0], [-sa, 0, ca]]); Q, M = Q @ R.T, M @ R.T
                wsp[kl] = siatka(f"{K.nazwa}_{'l' if x < 0 else 'p'}" + ("_krzywe" if przech else ""), do_gry(Q) / 1000, do_gry(M), K.T[:, ::-1], K.uv[:, ::-1])
            node.append(dict(name=naz, mesh=wsp[kl], translation=[float(v) for v in do_gry(np.array([[x, s, zk]]) - sr)[0] / 1000])); dz.append(len(node) - 1)
        node.append(dict(name=f"resorak_{A.nr}", mesh=m, children=dz)); kor.append(len(node) - 1)
    obr = [dict(name=n, mimeType="image/jpeg", bufferView=wloz(open(p, "rb").read())) for n, p in JPG]
    G = dict(asset=dict(version="2.0", generator="buduj_resoraki.py"), scene=0, scenes=[dict(name="resoraki", nodes=kor)], nodes=node, meshes=mesh, accessors=acc, bufferViews=bv, images=obr, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], textures=[dict(source=k, sampler=0) for k in range(3)],
             materials=[dict(name="resoraki", pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2), metallicFactor=1, roughnessFactor=1), normalTexture=dict(index=1), occlusionTexture=dict(index=2))])
    while len(bufor) % 4: bufor.append(0)
    G["buffers"] = [dict(byteLength=len(bufor))]; js = json.dumps(G, separators=(",", ":"), ensure_ascii=False).encode(); js += b" " * (-len(js) % 4)
    with open(plik, "wb") as f: f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(js) + len(bufor))); f.write(struct.pack("<II", len(js), 0x4E4F534A)); f.write(js); f.write(struct.pack("<II", len(bufor), 0x004E4942)); f.write(bufor)
    return os.path.getsize(plik)


# =================================================================== 7. budowa
def buduj():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    AUTA = [f() for k, f in enumerate((auto1, auto2, auto3, auto4, auto5)) if k + 1 in KTORE]; OB = []; R = args.tekstura
    for A in AUTA:
        log(f"auto {A.nr}: {A.nazwa}"); A.masks = {t: Napis(t, w, .035) for t, w, _ in A.napisy}; A.kolka, A.typy = [], []
        for k in range(2):
            if k and A.wr[1] == A.wr[0]: A.typy.append(A.typy[0]); continue
            K = NS(r=A.wr[k], w=A.wsz, typ=A.typ); V, T, N, UV, zn = siatka_kola(K); O = NS(nazwa=f"kolo_{A.nr}{'t' if k else ''}", rodz="kolo", A=A, K=K, V=V, T=T, N=N, UV=UV, zn=zn, zi=50 + k, i=len(OB), skala=[1.35, .8, .6], recz=1); O.f = lambda x, s, z, K=K: pole_kola(K, x, s, z, 2); O.fc = lambda x, s, z, K=K: pole_kola(K, x, s, z, 2, True); O.fo = O.f; O.fk = lambda x, s, z, K=K: pole_kola(K, x, s, z, 1); OB.append(O); A.typy.append(O)
        for k, (kk, sk) in enumerate(zip("pt", A.kola)):
            for zn_, lit in ((-1, "l"), (1, "p")):
                if A.nr == 2 and kk + lit == "tl": continue                                        # to koło przepadło
                A.kolka.append((f"kolo_{kk}{lit}", float(zn_ * (A.hw(sk) - A.wsz * .5 - .25)), sk, A.wr[k], A.typy[k], 0.))
        if A.nr == 3: n, x, s, z, K, _ = A.kolka[0]; A.kolka[0] = (n, x, s, z, K, math.radians(-8.5)); 
        nk = sum(len(k[4].T) for k in A.kolka); V, T, N = siatka_auta(A, min(5950 - nk, 4150));
        UV, zn, et = platy(V, T, np.array([1.05, 1.05, .92, .92, 1.05, 1.])); O = NS(nazwa=f"resorak_{A.nr}", rodz="auto", A=A, V=V, T=T, N=N, UV=UV, zn=zn, zi=0, i=len(OB), recz=1); O.f = lambda x, s, z, A=A: pole(A, x, s, z, 2); O.fc = lambda x, s, z, A=A: pole(A, x, s, z, 2, True); O.fo = lambda x, s, z, A=A: pole(A, x, s, z, 0); O.fk = lambda x, s, z, A=A: pole(A, x, s, z, 1)
        ao = np.zeros(zn.max() + 1); O.skala = []
        for p in range(zn.max() + 1):
            q = zn == p; sr = V[T[q]].reshape(-1, 3).mean(0); e = et[q][0]; pw = np.ptp(UV[q].reshape(-1, 2), axis=0); wn = pw.max() < 13 and (e in (2, 3, 5)) and sr[2] < 13.5; O.skala.append(.70 if e == 5 and pw.max() > 13 else .45 if wn else 1.)
        A.ob = O; OB.append(O); A.sr = np.array([0., .5 * (V[:, 1].min() + V[:, 1].max()), 0.]); A.tr = len(T) + nk; A.wym = (np.ptp(V[:, 0]), V[:, 2].max(), np.ptp(V[:, 1]))
    upakuj(OB, R); KOL, NOR, ORM = [np.zeros((R, R, 3), F) for _ in range(3)]; ZAJ = np.zeros((R, R), bool)
    for O in OB: wypal(O, R, KOL, NOR, ORM, ZAJ)
    KOL, NOR, ORM = [rozlej(t, ZAJ, 8) for t in (KOL, NOR, ORM)]; kat = args.out; os.makedirs(kat, exist_ok=True)
    pl = [(n, os.path.join(TMP, n + ".jpg")) for n in ("resoraki_kolor", "resoraki_normalne", "resoraki_orm")]
    for jk, jn, jo in ((95, 94, 90), (93, 92, 88), (91, 90, 86), (89, 87, 84), (87, 85, 82), (84, 82, 84), (81, 79, 82), (77, 75, 78), (72, 70, 74), (66, 64, 70)):
        b = [zapisz_jpg(t, p[1], j, k == 0) for k, (t, p, j) in enumerate(zip((KOL, NOR, ORM), pl, (jk, jn, jo)))]; glb = os.path.join(kat, "resoraki_gra.glb"); w = zapisz_glb(glb, AUTA, pl)
        if w < 2.42e6: break
    log(f"GLB {w / 1e6:.2f} MB (tekstury {[round(v / 1e6, 2) for v in b]}, jakość {jk}/{jn}/{jo})")
    for A in AUTA: log(f"  resorak_{A.nr}: {A.tr} trójkątów, {A.wym[0]:.1f} x {A.wym[1]:.1f} x {A.wym[2]:.1f} mm, kół {len(A.kolka)}")
    if not args.bez_blend:
        wczytaj(glb); [o.select_set(False) for o in bpy.data.objects]; k = 0
        for A in AUTA: bpy.data.objects[f"resorak_{A.nr}"].location.x = (A.nr - 3) * .045
        bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=os.path.join(kat, "resoraki.blend"), compress=True); log("zapisano resoraki.blend")


# =================================================================== 8. kontrola i rendery z GLB
def wczytaj(glb):
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb); return sorted([o for o in bpy.data.objects if o.name.startswith("resorak_") and o.parent is None], key=lambda o: o.name)


def scena(W, H, prob):
    S = bpy.context.scene; S.render.engine = "CYCLES"; S.render.resolution_x, S.render.resolution_y = W, H; S.cycles.samples = prob; S.cycles.use_denoising = True; S.view_settings.view_transform = "AgX"; S.view_settings.look = "AgX - Medium High Contrast"; S.cycles.max_bounces = 6; S.render.threads_mode = "FIXED"; S.render.threads = WATKI
    try: S.cycles.denoiser = "OPENIMAGEDENOISE"; S.cycles.denoising_use_gpu = args.gpu
    except Exception: pass
    if args.gpu:
        pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
        for d in pr.devices: d.use = d.type == "OPTIX"
        S.cycles.device = "GPU"
    w = bpy.data.worlds.new("w"); S.world = w; w.use_nodes = True; t = w.node_tree; bg = next(n for n in t.nodes if n.type == "BACKGROUND"); return S, t, bg


def swiatlo(naz, poz, cel, moc, kolor, rozm):
    from mathutils import Vector
    l = bpy.data.lights.new(naz, "AREA"); l.energy = moc; l.color = kolor; l.size = rozm; o = bpy.data.objects.new(naz, l); bpy.context.collection.objects.link(o); o.location = poz; o.rotation_euler = (Vector(cel) - Vector(poz)).to_track_quat("-Z", "Y").to_euler(); return o


def kamera(poz, cel, ogn=70, orto=None, ost=None):
    from mathutils import Vector
    S = bpy.context.scene; k = bpy.data.cameras.new("k"); o = bpy.data.objects.new("k", k); bpy.context.collection.objects.link(o); o.location = poz; d = Vector(cel) - Vector(poz); o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler(); k.lens = ogn; k.clip_start = .001; k.clip_end = 20
    if orto: k.type = "ORTHO"; k.ortho_scale = orto
    if ost: k.dof.use_dof = True; k.dof.focus_distance = ost; k.dof.aperture_fstop = 11
    S.camera = o; return o


def podloga(kol=(.10, .085, .07), z=0):
    bpy.ops.mesh.primitive_plane_add(size=6, location=(0, 0, z)); o = bpy.context.object; m = bpy.data.materials.new("p"); m.use_nodes = True; t = m.node_tree; b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED"); b.inputs["Base Color"].default_value = (*kol, 1); b.inputs["Roughness"].default_value = .75; n = t.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 900; u = t.nodes.new("ShaderNodeBump"); u.inputs["Strength"].default_value = .25; u.inputs["Distance"].default_value = .0004; t.links.new(n.outputs[0], u.inputs["Height"]); t.links.new(u.outputs[0], b.inputs["Normal"]); o.data.materials.append(m); return o


def render(plik): S = bpy.context.scene; S.render.filepath = plik; S.render.image_settings.file_format = "PNG" if plik.endswith("png") else "JPEG"; bpy.ops.render.render(write_still=True); log("render", plik)


def probne(glb, kat):
    """Robocze: każde auto z sześciu stron na jednym obrazie."""
    os.makedirs(kat, exist_ok=True); A = wczytaj(glb); S, t, bg = scena(1800, 1200, 40); bg.inputs[0].default_value = (.55, .60, .70, 1); bg.inputs[1].default_value = .45; from mathutils import Matrix, Euler
    swiatlo("l", (.25, .5, .5), (0, 0, 0), 6., (1, .86, .70), .25); kamera((0, 0, 1), (0, 0, 0), orto=.196); U = [((-.063, .031), (62, 0, 218)), ((.004, .031), (62, 0, 38)), ((.062, .031), (0, 0, 90)), ((-.055, -.032), (90, 0, -90)), ((.005, -.032), (90, 0, 180)), ((.058, -.032), (180, 0, 90))]; kop = []
    for a in A:
        for o in kop: bpy.data.objects.remove(o)
        kop = []; cz = [a] + list(a.children); a_ = a.matrix_world.copy(); M = {o: o.matrix_world.copy() for o in cz}
        for (px, py), (rx, ry, rz) in U:
            W = Matrix.Translation((px, py, 0)) @ Euler((math.radians(-rx if rx not in (180,) else 180), 0, 0)).to_matrix().to_4x4() @ Matrix.Rotation(math.radians(rz), 4, "Z") @ Matrix.Translation((0, 0, -.012))
            for o in cz: k = bpy.data.objects.new("k", o.data); bpy.context.collection.objects.link(k); k.matrix_world = W @ M[o]; kop.append(k)
        for b in A:
            for o in [b] + list(b.children): o.hide_render = True
        render(os.path.join(kat, a.name + ".png"))


# ujęcia (mm od środka auta): kamera, cel, ogniskowa, szerokość x wysokość, na podłożu czy w powietrzu (spód)
UJECIA = {
    "glowne": ((-105, 150, 62), (0, 0, 10.5), 92, 1600, 1080), "tyl": ((112, -138, 66), (0, -1, 10), 92, 800, 540), "bok": ((-260, 0, 16), (0, 0, 12.4), 126, 800, 540), "przod": ((0, 260, 30), (0, 0, 11.6), 160, 800, 540),
    "gora": ((-60, 0, 222), (0, 0, 10), 118, 800, 540), "spod": None, "bliz1": ((-46, 66, 34), (-4, 14, 12), 78, 1200, 800), "bliz2": ((-62, 30, 11), (-8, 13, 7), 80, 1200, 800), "bliz3": ((40, -66, 40), (2, -14, 14), 80, 1200, 800)}


def studio(prob, moc=1.):
    """Ciepła, nisko stojąca lampa jak na osiedlu, chłodna noc w cieniach."""
    S, t, bg = scena(800, 540, prob); bg.inputs[0].default_value = (.16, .22, .36, 1); bg.inputs[1].default_value = .16 * moc
    swiatlo("lampa", (-.42, .30, .26), (0, 0, .01), 5.2 * moc, (1, .60, .27), .10); swiatlo("odblask", (.50, .02, .42), (0, 0, 0), 1.5 * moc, (1, .74, .48), .22); swiatlo("noc", (-.12, -.55, .42), (0, 0, .01), 2. * moc, (.45, .62, 1.), .22); return S


def ujecia(kat, ktore, prob, sk=1.):
    os.makedirs(kat, exist_ok=True); S = studio(prob); pd = podloga(); o = {}
    a = [q for q in bpy.data.objects if q.name.startswith("resorak_") and q.parent is None][0]
    for n in ktore:
        u = UJECIA[n]
        if u is None: a.rotation_mode = "XYZ"; a.rotation_euler = (0, math.pi, 0); a.location.z = .0252; u = ((-50, 0, 226), (0, 0, 18), 118, 800, 540)
        else: a.rotation_mode = "XYZ"; a.rotation_euler = (0, 0, 0); a.location.z = 0
        c, d, og, w, h = u; kamera([v / 1000 for v in c], [v / 1000 for v in d], og); S.render.resolution_x, S.render.resolution_y = int(w * sk), int(h * sk); o[n] = os.path.join(kat, n + ".png"); render(o[n])
    return o


def kontrola(glb, kat):
    """Osobny proces: dane GLB wprost z pliku, potem import i rendery."""
    b = open(glb, "rb").read(); n, = struct.unpack("<I", b[12:16]); G = json.loads(b[20:20 + n]); bin_ = b[28 + n:]; wez = lambda i: np.frombuffer(bin_, {5126: "<f4", 5123: "<u2"}[G["accessors"][i]["componentType"]], G["accessors"][i]["count"] * {"SCALAR": 1, "VEC2": 2, "VEC3": 3}[G["accessors"][i]["type"]], G["bufferViews"][G["accessors"][i]["bufferView"]]["byteOffset"]).reshape(G["accessors"][i]["count"], -1)
    log(f"plik {len(b) / 1e6:.2f} MB, rozszerzenia: {G.get('extensionsUsed', 'brak')}, materiałów {len(G['materials'])}, obrazów {len(G['images'])}"); bl = 0
    for k in G["scenes"][0]["nodes"]:
        w = G["nodes"][k]; tr = 0; lo, hi = np.full(3, 9.), np.full(3, -9.)
        for q, prz in [(w, np.zeros(3))] + [(G["nodes"][c], np.array(G["nodes"][c]["translation"])) for c in w.get("children", [])]:
            pr = G["meshes"][q["mesh"]]["primitives"][0]; V, N, T = wez(pr["attributes"]["POSITION"]) + prz, wez(pr["attributes"]["NORMAL"]), wez(pr["indices"]).reshape(-1, 3); UV = wez(pr["attributes"]["TEXCOORD_0"]); tr += len(T); lo, hi = np.minimum(lo, V.min(0)), np.maximum(hi, V.max(0)); f = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); zg = ((f * N[T].mean(1)).sum(1) < 0).sum(); kl = np.unique(np.round(V * 1e6), axis=0, return_inverse=True)[1].ravel()[T]; e = np.sort(np.concatenate([kl[:, [0, 1]], kl[:, [1, 2]], kl[:, [2, 0]]]), 1); ot = (np.unique(e, axis=0, return_counts=True)[1] != 2).sum(); d1, d2 = UV[T[:, 1]] - UV[T[:, 0]], UV[T[:, 2]] - UV[T[:, 0]]; lus = (d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0] > 0).sum()
            log(f"  {q['name']}: {len(T)} trójkątów, {len(V)} wierzchołków, środek {np.round(prz * 1000, 2).tolist()} mm, normalne przeciw ściankom {zg}, krawędzie otwarte {ot}, ścianki z lustrzanym UV {lus}"); bl += zg + ot
        log(f"{w['name']}: {tr} trójkątów, od {np.round(lo * 1000, 2).tolist()} do {np.round(hi * 1000, 2).tolist()} mm"); assert tr <= 6000 and abs(lo[1]) < 1e-5 and abs(lo[0] + hi[0]) < 3e-4 and abs(lo[2] + hi[2]) < 3e-4 and "rotation" not in w and "scale" not in w
    assert len(b) < 2.5e6 and "extensionsUsed" not in G; A = wczytaj(glb); tmp = os.path.join(TMP, "u"); U = ujecia(tmp, ["glowne", "tyl", "bok", "przod", "gora", "spod", "bliz1", "bliz3", "bliz2"], 72)
    P = np.zeros((2420, 2400, 3), F); mj = dict(glowne=(0, 0), tyl=(1600, 0), bok=(1600, 540), przod=(0, 1080), gora=(800, 1080), spod=(1600, 1080), bliz1=(0, 1620), bliz3=(1200, 1620))
    for n, (x, y) in mj.items(): im = bpy.data.images.load(U[n]); w, h = im.size; q = np.zeros(w * h * 4, F); im.pixels.foreach_get(q); P[y:y + h, x:x + w] = q.reshape(h, w, 4)[::-1, :, :3]
    im = bpy.data.images.new("plansza", 2400, 2420); q = np.ones((2420, 2400, 4), F); q[..., :3] = P[::-1]; im.pixels.foreach_set(q.ravel()); im.file_format = "PNG"; os.makedirs(kat, exist_ok=True); im.save(filepath=os.path.join(kat, "01_plansza.png"))
    for n, c in (("bliz2", "02_kolo_z_bliska.png"), ("bliz3", "03_tyl_z_bliska.png")): shutil.copy(U[n], os.path.join(kat, c))
    log("plansza gotowa")


if args.kontrola: kontrola(*[os.path.abspath(p) for p in args.kontrola])
elif args.ujecia: wczytaj(os.path.abspath(args.ujecia[0])); ujecia(os.path.abspath(args.ujecia[1]), args.ujecia[2].split(","), 48)
elif args.probne: probne(*[os.path.abspath(p) for p in args.probne])
else: buduj()
shutil.rmtree(TMP, ignore_errors=True)
