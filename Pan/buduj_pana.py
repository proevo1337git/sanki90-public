# -*- coding: utf-8 -*-
"""
Mężczyzna ze zdjęcia referencyjnego (ok. 55-60 lat, czapka, wąsy, granatowa kurtka) - Blender 5.x, tryb batch.

    blender -b --factory-startup --python buduj_pana.py -- [opcje]

    --render              rendery 01-06 do rendery\\
    --kamera A,B          tylko wybrane ujęcia            --skala N    procent rozdzielczości
    --out KATALOG         gdzie zapisać wynik (domyślnie folder skryptu)
    --tekstura N          rozdzielczość tekstur studyjnych (domyślnie 4096; gra dostaje zawsze najwyżej 2048)
    --probne KATALOG      rendery robocze w kadrach zdjęcia   --bryla KATALOG  same bryły bez materiałów
    --pamiec KATALOG      pamięć podręczna etapów przy pracy nad modelem
    --bez-blend --bez-gry
    --kontrola GLB PNG    osobne uruchomienie: wczytuje GLB i renderuje planszę kontrolną z pozami

Układ postaci (cm): y - do przodu (twarz), x - prawa strona postaci, z - w górę, podeszwy na z = 0.
W GLB daje to: y w górę, postać patrzy w -z, metry.

Kolejność: bryły (pola odległości) -> siatki wysokie -> fałdy z fotografii -> siatka lekka z UV ->
tekstury liczone w numpy dla każdego teksela -> szkielet i wagi -> pan.blend -> rendery -> pan_gra.glb.
"""
import bpy, sys, os, math, argparse, time, tempfile, shutil
import numpy as np
import openvdb
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

T0 = time.time(); TU = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--render", action="store_true"); ap.add_argument("--kamera", default=""); ap.add_argument("--skala", type=int, default=100)
ap.add_argument("--out", default=TU); ap.add_argument("--bez-blend", action="store_true"); ap.add_argument("--bez-gry", action="store_true")
ap.add_argument("--kontrola", nargs=2, default=None); ap.add_argument("--tekstura", type=int, default=4096); ap.add_argument("--pamiec", default=""); ap.add_argument("--probne", default=""); ap.add_argument("--bryla", default="")       # --bryla: szybkie rendery samej bryły do katalogu
args = ap.parse_args(argv); args.out = os.path.abspath(args.out)
RNG = np.random.default_rng(7)


def log(*a): print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


# =================================================================== 1. kamery odpowiadające trzem ujęciom referencji
SK = .1825                                               # cm na piksel w płaszczyźnie środka postaci (1,75 m = 955 px + perspektywa)
DYST, WYS = 740., 100.                                   # odległość i wysokość kamery [cm]
OGN = DYST / SK; PPY = 482.8
WIDOKI = {                                               # położenie, oś w prawo, piksel osi, kadr na zdjęciu
    "przod": dict(loc=(0, DYST, WYS), right=(-1, 0, 0), ppx=417.5, kadr=(20, 50, 820, 1070)),
    "bok": dict(loc=(DYST, 0, WYS), right=(0, 1, 0), ppx=985., kadr=(840, 50, 1160, 1070)),
    "tyl": dict(loc=(0, -DYST, WYS), right=(1, 0, 0), ppx=1584.5, kadr=(1190, 50, 1980, 1070)),
}


def rzut(widok, P):
    """Punkt [cm] -> piksel zdjęcia referencyjnego i głębokość."""
    v = WIDOKI[widok]; r = np.array(v["right"], float); u = np.array([0, 0, 1.]); f = -np.cross(r, u)
    d = np.asarray(P, float) - np.array(v["loc"], float); g = d @ f
    return np.stack([v["ppx"] + OGN * (d @ r) / g, PPY - OGN * (d @ u) / g], -1), g


def zp(py): return WYS + (PPY - np.asarray(py, float)) * SK          # wiersz zdjęcia -> wysokość [cm]
def yb(px): return (np.asarray(px, float) - 985.) * SK               # kolumna widoku z boku -> y
def xp(px): return (417.5 - np.asarray(px, float)) * SK              # kolumna widoku z przodu -> x


# =================================================================== 2. pola odległości (P: tablica N x 3, cm)
def sm(x, a, b):
    t = np.clip((np.asarray(x) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def nrm(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25


def smax(a, b, k): return -smin(-a, -b, k)


def stozek(P, a, b, ra, rb):
    a, b = np.array(a, np.float32), np.array(b, np.float32); d = b - a
    h = np.clip(((P - a) @ d) / max(d @ d, 1e-6), 0, 1)
    return np.linalg.norm(P - a - h[..., None] * d, axis=-1) - (ra + (rb - ra) * h)


def lancuch(P, pts, rs, k=.0):
    d = None
    for i in range(len(pts) - 1):
        e = stozek(P, pts[i], pts[i + 1], rs[i], rs[i + 1]); d = e if d is None else (smin(d, e, k) if k else np.minimum(d, e))
    return d


def elip(P, c, r, R=None):
    q = P - np.array(c, np.float32)
    if R is not None: q = q @ np.array(R, np.float32).T    # wiersze R = osie lokalne
    r = np.array(r, np.float32); k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def gladka(z, zs, vs, s=1.2):
    """Tabela wartości po wysokości, wygładzona filtrem Gaussa o promieniu s [cm]."""
    zs, vs = np.asarray(zs, float), np.asarray(vs, float); o = np.argsort(zs); zs, vs = zs[o], vs[o]
    g = np.arange(zs[0] - 4 * s, zs[-1] + 4 * s, .1); w = np.interp(g, zs, vs); n = int(3 * s / .1)
    if n: k = np.exp(-(np.arange(-n, n + 1) * .1 / s) ** 2 / 2); w = np.convolve(np.pad(w, n, mode="edge"), k / k.sum(), "valid")
    return np.interp(z, g, w).astype(np.float32)


def stos(P, zs, cx, a, ty, prz, yc, p, s=1.2):
    """Bryła z przekrojów poziomych: superelipsa o środku (cx, yc), półszerokości a, tyle ty i przodzie prz."""
    def q(x, y, z):
        A, T, F, C, X = (gladka(z, zs, v, s) if np.ndim(v) else v for v in (a, ty, prz, yc, cx)); E = gladka(z, zs, p, s) if np.ndim(p) else p
        dy = y - C; b = np.where(dy > 0, F - C, C - T)
        return ((np.abs(x - X) / np.maximum(A, .05) + 1e-4) ** E + (np.abs(dy) / np.maximum(b, .05) + 1e-4) ** E) ** (1 / E)
    x, y, z = P[..., 0], P[..., 1], P[..., 2]; e = .1; q0 = q(x, y, z)
    g = np.sqrt((q(x + e, y, z) - q0) ** 2 + (q(x, y + e, z) - q0) ** 2 + (q(x, y, z + e) - q0) ** 2) / e
    d = (q0 - 1) / np.maximum(g, .012); d = np.maximum(d, np.maximum(np.min(zs) - z, z - np.max(zs))); return np.clip(d, -30, 30)


def siatka(fn, lo, hi, h, najw=True):
    """Pole -> siatka czworokątów. Gęsto liczone są tylko bloki 4x4x4 przy powierzchni."""
    lo, hi = np.array(lo, float), np.array(hi, float); nb = np.ceil((hi - lo) / (4 * h)).astype(int); n = nb * 4
    c = np.stack(np.meshgrid(*[np.arange(k) for k in nb], indexing="ij"), -1).reshape(-1, 3)
    ctr = (lo + (c * 4 + 1.5) * h).astype(np.float32); d = np.concatenate([fn(ctr[i:i + 200000]) for i in range(0, len(ctr), 200000)])
    D = np.repeat(np.repeat(np.repeat(np.where(d > 0, 9, -9).astype(np.float32).reshape(nb), 4, 0), 4, 1), 4, 2)
    act = np.abs(d) < h * 7.5; off = np.stack(np.meshgrid(*[np.arange(4)] * 3, indexing="ij"), -1).reshape(-1, 3); ca = c[act]
    for i in range(0, len(ca), 4000):
        ix = (ca[i:i + 4000, None] * 4 + off[None]).reshape(-1, 3); D[ix[:, 0], ix[:, 1], ix[:, 2]] = fn((lo + ix * h).astype(np.float32))
    g = openvdb.FloatGrid(background=9.0); g.copyFromArray(np.clip(D, -9, 9)); V, Q = g.convertToQuads(isovalue=0.0); V = lo + V.astype(float) * h; Q = Q.astype(int)
    a = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]])
    if (a * V[Q].mean(1)).sum() < 0 or np.einsum("ij,ij->", a, V[Q].mean(1) - V.mean(0)) < 0: Q = Q[:, ::-1]
    return najwiekszy(V, Q) if najw else (V, Q)


def najwiekszy(V, Q):
    lab = np.arange(len(V))
    while True:
        m = lab[Q].min(1); new = lab.copy()
        for k in range(Q.shape[1]): np.minimum.at(new, Q[:, k], m)
        new = new[new]
        if (new == lab).all(): break
        lab = new
    u, c = np.unique(lab, return_counts=True); keep = lab == u[c.argmax()]; mp = np.cumsum(keep) - 1; return V[keep], mp[Q[keep[Q[:, 0]]]]


def norm_wierz(V, Q):
    n = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, -1]] - V[Q[:, 1]]) if Q.shape[1] == 4 else np.cross(V[Q[:, 1]] - V[Q[:, 0]], V[Q[:, 2]] - V[Q[:, 0]])
    N = np.zeros_like(V)
    for k in range(Q.shape[1]): np.add.at(N, Q[:, k], n)
    return nrm(N)


def lustro(V, Q): return V * (-1, 1, 1), Q[:, ::-1]


# ------------------------------------------------------------------- 2a. kurtka
_r = np.array  # tabele: wiersze zdjęcia -> wymiary
KUR_Z = zp([640, 618, 604, 576, 548, 520, 478, 466, 450, 422, 394, 366, 338, 310, 282, 268, 256, 246, 236, 226, 214, 204])
KUR_A = _r([22.6, 22.6, 22.6, 22.5, 22.4, 22.4, 22.3, 22.1, 22.3, 22.4, 22.4, 22.5, 22.8, 23.1, 23.3, 23.0, 21.6, 18.6, 14.6, 11.4, 9.2, 8.2])
KUR_T = yb([899, 898, 897, 895, 894, 893, 893, 894.5, 893, 891, 891.5, 890, 890, 892, 899, 905, 912, 919, 927, 934, 943, 950])
KUR_P = yb([1125, 1124, 1122, 1118, 1113, 1109, 1108, 1106, 1105, 1102, 1098, 1092, 1088, 1083, 1074, 1067, 1059, 1050, 1040, 1030, 1022, 1014])
KUR_C = _r([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, -.5, -1, -1.5, -2, -3, -3.5, -4, -4, -4, -3.5, -3, -3]) * 1.
REK = [((18.2, -4.6, 135.8), 8.3), ((28.6, -4.4, 125.0), 8.9), ((39.6, -3.6, 115.7), 8.05), ((50.6, 0.2, 108.0), 6.85), ((59.0, 4.2, 102.0), 5.75), ((61.5, 5.4, 100.2), 5.6)]
MANK, MANK_D = np.array([57.9, 3.7, 102.8]), nrm(np.array([8.4, 4.0, -6.0]))       # płaszczyzna końca rękawa


def f_kurtka(P):
    ax = np.abs(P[..., 0]); x, y, z = P[..., 0], P[..., 1], P[..., 2]
    d = stos(P, KUR_Z, 0., KUR_A, KUR_T, KUR_P, KUR_C, _r([2.7] * 8 + [2.6, 2.5, 2.45, 2.4, 2.35, 2.3, 2.2, 2.15, 2.1, 2.1, 2.1, 2.1, 2.1, 2.1]))
    d = smax(d, 72.7 - z, 1.6); d = smax(d, z - 150.5, 1.)                                                       # dolny brzeg
    d = smax(d, -np.maximum(d + 2.0, z - 84), .6)                                     # wnęka od spodu
    M = np.stack([ax, y, z], -1); r = lancuch(M, [p for p, _ in REK], [q for _, q in REK], 2.0)
    t = (M - MANK) @ MANK_D; r = smax(r, t, .9)
    r = np.maximum(r, -np.maximum(stozek(M, MANK - MANK_D * 5, MANK + MANK_D * 5, 4.75, 4.75), -(t + 3.5)))   # otwarty koniec rękawa
    d = smin(d, r, 3.2)
    # rozpięcie w kształcie V pod szyją (w nim leży szalik)
    v = np.where(x > 0, 8.0, 8.2) * np.clip((z - 128.6) / 13.5, 0, 1.3); rim = (np.abs(x - .6 * (1 - np.clip((z - 128.6) / 10, 0, 1))) - v) * .85
    gl = gladka(z, KUR_Z, KUR_P) - 4.6 - 3.5 * sm(z, 134, 140)
    d = smax(d, -np.maximum(rim, np.maximum(gl - y, (128.6 - z) * .7)), .5)
    return d


# ------------------------------------------------------------------- 2b. spodnie
SP_PY = _r([560, 600, 632, 646, 660, 674, 688, 702, 716, 730, 744, 758, 772, 786, 800, 814, 828, 842, 856, 870, 884, 898, 912, 926, 940, 954, 966, 978])
SP_ZE = _r([307, 307, 307, 307, 308.5, 308.5, 309, 308.5, 309.5, 311, 312, 313.5, 313, 311.5, 312, 311, 310, 309, 308, 306.5, 305, 305, 307, 315, 311, 311, 315, 316])
SP_WE = _r([421, 421, 421, 421, 420, 413, 411, 409, 406, 403.5, 401, 398.5, 396, 395.5, 392.5, 390, 391.5, 392, 393, 393.5, 393, 393, 389.5, 387.5, 390.5, 388, 383, 380])
SP_T = _r([922, 925, 928, 928, 929, 932, 933, 935, 935, 933, 932, 932, 931, 929, 928, 928, 927, 927, 926, 925, 924, 924, 923, 924, 926, 925, 926, 926])
SP_P = _r([1062, 1061, 1060, 1058, 1056, 1054, 1053, 1052, 1051, 1051, 1050, 1048, 1046, 1043, 1037, 1034, 1032, 1029, 1027, 1024, 1019, 1019, 1016, 1012, 1016, 1014, 1016, 1017])


def f_spodnie(P):
    M = P.copy(); M[..., 0] = np.abs(M[..., 0]); z = zp(SP_PY); ze, we = xp(SP_ZE), xp(SP_WE)
    d = d1 = stos(M, z, (ze + we) / 2, (ze - we) / 2, yb(SP_T), yb(SP_P), yb((SP_T + SP_P) / 2), 2.25, .9)
    d2 = stos(np.stack([-np.abs(P[..., 0]), P[..., 1], P[..., 2]], -1), z, (ze + we) / 2, (ze - we) / 2, yb(SP_T), yb(SP_P), yb((SP_T + SP_P) / 2), 2.25, .9)
    d = smin(d, d2, 2.2)
    d = smax(d, zp(978) - .42 * np.clip(-P[..., 1] + 1, -4, 9) - P[..., 2], .9)
    d = smax(d, P[..., 2] - 96, 1.)
    return smax(d, -np.maximum(d1 + 1.6, P[..., 2] - 15), .5)                          # nogawka otwarta od dołu


# ------------------------------------------------------------------- 2c. buty
BUT_P, BUT_K = np.array([12.8, -1.0, 0.]), math.radians(-13)      # punkt obrotu i skręt stopy na zewnątrz


def but_lok(P):
    q = P - BUT_P.astype(np.float32); c, s = math.cos(BUT_K), math.sin(BUT_K); return np.stack([q[..., 0] * c + q[..., 1] * s, -q[..., 0] * s + q[..., 1] * c, q[..., 2]], -1)


def but_swiat(q):
    c, s = math.cos(BUT_K), math.sin(BUT_K); return np.stack([q[..., 0] * c - q[..., 1] * s, q[..., 0] * s + q[..., 1] * c, q[..., 2]], -1) + BUT_P


OBRYS = [((-.1, -5.9), 4.45), ((-.1, 1.5), 4.35), ((.15, 11.0), 5.75), ((-.15, 14.0), 5.35)]          # obrys podeszwy (x, y), promień


def but_obrys(q, dr=0.):
    p2 = np.stack([q[..., 0], q[..., 1], 0 * q[..., 0]], -1); return lancuch(p2, [(*c, 0) for c, _ in OBRYS], [r + dr for _, r in OBRYS], 2.5)


SZNUR = [((-1.85, 8.7, 10.0), (1.75, 7.2, 11.25)), ((1.85, 8.7, 10.0), (-1.75, 7.2, 11.25)), ((-1.75, 7.2, 11.25), (1.5, 5.6, 12.6)), ((1.75, 7.2, 11.25), (-1.5, 5.6, 12.6))]


def f_but(P):
    q = but_lok(P); x, y, z = q[..., 0], q[..., 1], q[..., 2]; o = but_obrys(q)
    spod = .8 * sm(y, 13, 20) ** 1.3 + 1.05 * sm(y, .8, 1.6) * sm(y, 5.5, 3.5)                        # noski w górę, wcięcie przed obcasem
    gora = 3.35 + .35 * sm(y, 12, 19) + .75 * sm(y, 3, -7)
    pod = smax(smax(o + .35 * sm(gora - z, .4, 3.2), z - gora, .3), spod - z, .25)
    zab = np.abs(((np.arctan2(x, y - 8) * 5.6 if False else y) / 1.75 + .25) % 1 - .5) - .17; zab = np.maximum(np.maximum(zab * 1.75, z - spod - .95), -.9 - o)             # nacięcia protektora
    pod = np.where((y < .4) | (y > 5.6), np.maximum(pod, -zab), pod); pod = np.maximum(pod, -(np.abs(z - gora + .62) - .07 + 3 * np.maximum(-o - .12, 0)))     # rowek pod rantem
    H = np.interp(y, [-11, -7, 0, 3, 5.6, 7.2, 8.7, 10.5, 13.5, 16, 18], [20, 20, 20, 15.8, 12.9, 11.5, 10.3, 9.3, 8.7, 8.1, 7.0]); hz = np.clip((z - 3) / np.maximum(H - 3, 1), 0, 1.2)
    prof = np.where(y > 1, (2.3 * hz ** 2.2 * sm(y, 12, 4) + 1.5 * hz ** 3.0) * sm(y, 0, 5), 0) + .15
    ch = but_obrys(q, -.5) + prof; ch = smax(ch, (z - H) * .85, 3.0)
    tyl = np.interp(z, [3, 7, 12, 18], [0, .35, -.1, .2]); ch = smax(ch, -y - 9.75 + tyl, .8)
    bok = np.abs(x) - np.interp(z, [3, 8, 12, 18], [6, 4.5, 4.3, 4.6]); ch = np.where(y < 6, smax(ch, bok * sm(y, 7, 2) + (1 - sm(y, 7, 2)) * -3, 1.), ch)
    ch = np.maximum(ch, 2.5 - z); ch = np.maximum(ch, z - 15.5)
    ob = np.maximum((y - 9.4) * .9 + .16 * (z - 9) ** 2 * (z < 9), 1.45 - np.abs(x) - .05 * np.clip(9 - y, 0, 9)); ch = ch - .14 * sm(ob, .12, -.12) * (z > 3.5)       # obłożyna z dziurkami nad językiem
    ch = smax(ch, -(np.abs(ob) + .02) * 9 - 9, .1)
    d = smin(pod, ch, .15); M = np.stack([x, y, z], -1); szn = None
    for a, b in SZNUR:
        e = lancuch(M, [a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + .15, (a[2] + b[2]) / 2 + .32), b], [.24, .27, .24], .1); szn = e if szn is None else np.minimum(szn, e)
    return smin(d, szn, .12)


# ------------------------------------------------------------------- 2d. rękawiczki (prawa, lewa jest lustrem)
PALCE = [  # staw przy dłoni, środkowy, koniec, promień
    ((63.3, 12.6, 97.9), (66.0, 13.6, 94.0), (66.9, 13.7, 89.4), 1.12),
    ((63.9, 10.3, 97.7), (66.9, 10.9, 93.4), (67.6, 10.9, 87.9), 1.17),
    ((63.5, 8.0, 97.5), (66.5, 8.1, 93.3), (67.2, 8.0, 88.0), 1.15),
    ((62.6, 5.9, 97.5), (65.0, 5.5, 94.0), (65.7, 5.2, 89.8), 1.02)]
KCIUK = [(58.4, 9.0, 100.4), (58.9, 13.4, 96.4), (59.2, 15.3, 91.8)]; NADG = np.array([57.6, 5.9, 103.0]); NADG0 = np.array([52.0, 3.3, 107.0])


def f_rekaw(P):
    P = P - np.array((-.25, 0, .55), np.float32); d = None
    for m, s, k, r in PALCE:
        p = lancuch(P, [m, s, k], [r + .34, r + .26, r + .08], .3); d = p if d is None else smin(d, p, .28)
    dl = None
    for m, _, _, r in PALCE:
        t = np.array([NADG[0] + .2, NADG[1] + (m[1] - 9.2) * .42, NADG[2] - .2]); p = stozek(P, t, m, 2.55, r + .8); dl = p if dl is None else smin(dl, p, 1.3)
    d = smin(d, dl, .55); kc = lancuch(P, KCIUK, [2.0, 1.65, 1.4], .5); d = smin(d, kc, 1.0)
    d = smin(d, elip(P, (59.9, 10.8, 99.2), (2.2, 2.4, 2.3)), 1.2)
    sc = lancuch(P, [NADG0, NADG], [3.75, 3.7], 0); return smin(d, sc, .8)


# ------------------------------------------------------------------- 2e. głowa
OKO, OKO_R = np.array([3.36, 11.95, 159.55]), 1.22
GL_Z = _r([144.5, 145.8, 147.0, 148.4, 150, 152, 154, 156, 158, 160, 162, 164, 167, 170, 172, 173.2])
GL_A = _r([3.2, 4.3, 5.1, 5.75, 6.25, 6.75, 7.15, 7.45, 7.6, 7.6, 7.5, 7.5, 7.4, 6.6, 4.8, 1.])
GL_F = _r([11.0, 12.3, 13.5, 14.2, 13.95, 14.35, 14.5, 14.2, 13.9, 14.1, 14.8, 14.8, 13.9, 11.5, 8.6, 5.5])
GL_B = _r([-2, -2, -2, -2.5, -3, -3.8, -4.6, -5.2, -5.6, -5.8, -5.8, -5.7, -5.0, -3.2, -.8, 2.5])
UCHO, U_F, U_G = np.array([8.0, 2.3, 156.9]), nrm(np.array([-.42, .90, .10])), None
_n = nrm(np.array([.93, .34, .08])); U_G = nrm(np.cross(_n, U_F)); U_G = U_G * np.sign(U_G[2]); U_N = _n


DG = -.75                                                # przesunięcie głowy; funkcje twarzy liczą w układzie lokalnym (z - DG)
OKO_S = OKO + (0, 0, DG)


def usta_z(x): return 151.85 - .035 * x * x


def f_ucho(M):
    q = M - UCHO.astype(np.float32); u, v, n = q @ U_F, q @ U_G, q @ U_N
    sz = np.interp(v, [-3.3, -2.4, -1, 0, 1.5, 3.3], [.8, 1.35, 1.75, 1.9, 1.95, 1.7]); r = np.sqrt((u / sz) ** 2 + (v / 3.25) ** 2)
    pl = np.maximum((r - 1) * 1.3, np.abs(n - .25 * (r ** 2)) - .22)                                  # płatek
    rim = np.sqrt(((r - .93) * 1.4) ** 2 + (n - .38) ** 2) - .27; rim = np.where(v < -2.2, rim + .3 * sm(v, -2.2, -3), rim)       # obrąbek
    anty = np.sqrt((np.sqrt(((u + .05) / .95) ** 2 + ((v + .1) / 1.95) ** 2) - 1) ** 2 * 1.2 + (n - .22) ** 2) - .2
    d = smin(smin(pl, rim, .25), np.where(u < .5, anty, 9), .3); d = smin(d, elip(q, U_F * 1.25 - U_G * .55 + U_N * .25, (.35, .35, .45)), .3)
    d = smax(d, -elip(np.stack([u, v, n], -1), (.35, -.45, .35), (.72, 1.0, .42)), .25)
    d = smin(d, stozek(M, (7.0, 1.6, 158.5), (7.0, 2.2, 155.2), .9, .6), .5); return smax(d, cz_lok(M + np.array((0, 0, DG), np.float32))[..., 2] + 4.9, .3)


def f_glowa(P):
    P = P - np.array((0, 0, DG), np.float32); M = P.copy(); M[..., 0] = np.abs(M[..., 0]); x, y, z = M[..., 0], M[..., 1], M[..., 2]
    d = stos(M, GL_Z, 0., GL_A, GL_B, GL_F, 3.0, 2.12, .7)
    # spód żuchwy i szyja
    zj = np.interp(y, [2, 4, 6, 8, 10, 12, 14.5], [153.5, 151.6, 149.4, 147.4, 146.1, 145.9, 146.4]); d = smax(d, (zj - z) * .85, 1.3)
    szy = lancuch(M, [(0, .8, 157), (0, .4, 147), (0, -.8, 138)], [5.7, 5.9, 6.4]); szy = smin(szy, stozek(M, (0, 5.6, 148.5), (0, 5.4, 138), 2.7, 3.2), 1.5)
    d = smin(d, szy, 1.6)
    # kości: łuk brwiowy, jarzmowa, żwacz, broda
    d = smin(d, lancuch(M, [(.8, 14.1, 161.0), (3.2, 13.75, 161.7), (5.3, 11.7, 161.0)], [.72, .72, .75]), 1.6)
    d = smin(d, elip(M, (3.7, 9.9, 156.7), (2.5, 2.5, 1.9)), 2.4)
    d = smin(d, elip(M, (.7, 12.7, 148.3), (1.9, 1.85, 1.5)), 1.2)
    d = smin(d, elip(M, (4.1, 10.6, 151.8), (2.0, 2.5, 2.5)), 2.2); d = smin(d, elip(M, (3.6, 10.2, 148.8), (1.4, 2.1, 1.0)), 1.6)      # policzek i chomik przy żuchwie
    # oczodół i powieki
    d = smax(d, -elip(M, (2.95, 15.0, 159.7), (1.8, 1.95, 1.1)), 1.2)
    p = M - OKO.astype(np.float32); s, u = p[..., 0], p[..., 2]
    d = smin(d, np.linalg.norm(p, axis=-1) - (OKO_R + .20), .45)
    d = smin(d, lancuch(M, [(1.9, 13.3, 158.9), (3.3, 13.05, 158.05), (5.0, 11.9, 158.5)], [.22, .34, .22]), .7)         # worek pod okiem
    d = smin(d, lancuch(M, [(1.9, 13.4, 160.55), (3.6, 13.3, 160.80), (5.35, 11.85, 159.55)], [.28, .50, .52]), .7)            # opadający fałd górnej powieki
    hu, hd = .32, .41; sk = s * .15; q = np.sqrt((s / 1.5) ** 2 + ((u + .03 + sk) / np.where(u + .03 + sk > 0, hu, hd)) ** 2)
    d = np.where(y > 11.5, smax(d, -np.maximum((q - 1) * .42, 12.35 - y), .08), d)
    # nos
    nos = lancuch(M, [(0, 13.5, 160.6), (0, 14.45, 158.4), (0, 15.6, 156.2)], [.85, .88, 1.0], .8); nos = smin(nos, elip(M, (0, 15.75, 155.5), (1.25, 1.3, 1.08)), .7)
    nos = smin(nos, elip(M, (1.42, 14.6, 155.1), (.80, 1.15, .82)), .55)
    d = smin(d, nos, 1.35)
    d = smin(d, elip(M, (0, 14.9, 154.3), (.42, 1.1, .5)), .3)
    d = smax(d, -elip(M, (.80, 15.0, 154.2), (.34, .62, .42)), .25)
    # usta
    zu = usta_z(x)
    d = smin(d, elip(M, (0, 13.9, 153.2), (2.7, 1.05, 1.25)), .9)
    d = smin(d, np.maximum(elip(np.stack([x, y, z - zu], -1), (0, 13.95, -.55), (2.4, .70, .42)), -9), .5)
    d = smax(d, -np.maximum(np.maximum(np.abs(z - zu) - .055, x - 2.9), 13.4 - y), .12)
    # bruzdy nosowo-wargowe i od kącików ust
    d = smax(d, -lancuch(M, [(2.35, 14.75, 155.6), (3.5, 14.2, 153.7), (4.15, 13.0, 151.6)], [.22, .28, .10]), .9)
    d = smax(d, -lancuch(M, [(3.35, 13.9, 151.4), (3.9, 12.9, 149.4)], [.18, .10]), .5)
    return smin(d, f_ucho(M), .35)


# ------------------------------------------------------------------- 2f. czapka
CZ, CZ_K = np.array([0, 4.4, 163.5]), math.radians(21); CZ_Y, CZ_ZZ = np.array([0, math.cos(CZ_K), math.sin(CZ_K)]), np.array([0, -math.sin(CZ_K), math.cos(CZ_K)])


def cz_lok(P): q = P - CZ.astype(np.float32); return np.stack([q[..., 0], q @ CZ_Y.astype(np.float32), q @ CZ_ZZ.astype(np.float32)], -1)


def f_czapka(P, czesc=0):
    q = cz_lok(P); x, y, z = q[..., 0], q[..., 1], q[..., 2]; dol = -4.5 - .8 * (x / 9.5) ** 2; gora = np.interp(y, [-11, 0, 10], [1.0, 1.7, 2.7])
    Z = _r([-7, -4.4, -1, 2, 5, 7, 9, 10.5, 11.4, 12.0]); w = stos(q, Z, 0., _r([9.0, 9.1, 9.35, 9.2, 8.5, 7.45, 5.95, 4.4, 3.0, .6]), _r([-10.8, -11.0, -11.1, -10.9, -10.2, -8.9, -6.9, -5.0, -3.3, -1.2]), _r([9.5, 9.7, 9.9, 9.8, 9.0, 7.6, 5.7, 3.9, 2.3, .1]), -.6, 2.15, .8)
    w = smax(w, dol + .8 - z, .8)
    r = stos(q, Z, 0., _r([9.75, 10.0, 10.3, 9.95, 9.3, 8.6, 6.8, 5, 3, .6]), _r([-11.4, -11.65, -11.7, -11.4, -11, -10, -8, -5, -3, -1]), _r([10.2, 10.5, 10.6, 10.4, 9.7, 8, 6, 4, 2, .1]), -.6, 2.15, .8)
    r = smax(smax(r, dol - z, 1.1), z - gora, .7); return smin(w, r, .18)


# ------------------------------------------------------------------- 2g. szalik
def f_szalik(P):
    x, y, z = P[..., 0], P[..., 1], P[..., 2]
    def pas(pts, w, t):                                    # płaski pas wzdłuż łamanej; w - półszerokość, t - półgrubość
        d = None
        for i in range(len(pts) - 1):
            a, b, na, nb = (np.array(v, np.float32) for v in (pts[i][0], pts[i + 1][0], pts[i][1], pts[i + 1][1])); e = b - a; L = np.linalg.norm(e); h = np.clip((P - a) @ e / L ** 2, 0, 1)[..., None]
            q = P - a - h * e; n = nrm(na + (nb - na) * h); s = nrm(np.cross(e / L, n)); qs, qn, qt = (q * s).sum(-1), (q * n).sum(-1), q @ (e / L)
            k = np.sqrt((np.maximum(np.abs(qs) - (w - t), 0)) ** 2 + qn ** 2 + qt ** 2) - t; d = k if d is None else smin(d, k, 1.)
        return d
    pier = pas([((0, -5.4, 154.6), (0, -1, .15)), ((5.7, -3.0, 154.0), (.8, -.6, .2)), ((7.6, 1.4, 152.4), (1, .1, .25)), ((7.2, 5.2, 150.0), (.85, .5, .3))], 2.8, 1.05)
    lew = pas([((0, -5.4, 154.6), (0, -1, .15)), ((-5.7, -3.0, 154.0), (-.8, -.6, .2)), ((-7.6, 1.4, 152.4), (-1, .1, .25)), ((-7.2, 5.2, 150.0), (-.85, .5, .3))], 2.8, 1.05)
    a = pas([((7.2, 5.2, 150.0), (.85, .5, .3)), ((5.7, 8.7, 145.2), (.5, .85, .3)), ((2.8, 11.9, 138.8), (.2, 1, .3)), ((.6, 13.3, 132.4), (0, 1, .25)), ((-1, 14.3, 126), (0, 1, .1))], 3.1, 1.1)
    b = pas([((-7.2, 5.2, 150.0), (-.85, .5, .3)), ((-5.7, 9.4, 145.2), (-.5, .85, .3)), ((-2.8, 13.0, 138.8), (-.2, 1, .3)), ((.3, 14.4, 132.4), (0, 1, .25)), ((1.4, 14.2, 126), (0, 1, .1))], 3.1, 1.15)
    return smin(smin(pier, lew, .8), np.minimum(a, b), .35)


# ------------------------------------------------------------------- 2h. kołnierz: powierzchnia parametryczna
KOL = [  # (kąt u, brzeg wewnętrzny, grzbiet, brzeg zewnętrzny, półgrubość)
    (0., (0, -6.3, 153.2), (0, -8.6, 153.7), (0, -10.0, 148.5), 1.0),
    (.2, (5.0, -4.7, 153.1), (6.5, -7.4, 153.3), (8.2, -9.7, 148.1), 1.0),
    (.4, (8.1, -.9, 151.9), (11.2, -3.6, 152.3), (14.0, -5.4, 146.8), 1.05),
    (.6, (8.9, 3.4, 149.4), (12.4, 1.8, 149.7), (16.6, .6, 144.0), 1.2),
    (.8, (8.6, 7.6, 146.0), (12.2, 6.9, 146.6), (17.6, 6.0, 141.0), 1.15),
    (1., (8.2, 11.4, 141.6), (12.0, 11.4, 141.8), (17.0, 10.0, 139.0), 1.0)]


def kolnierz(nu=150, nv=36):
    """Siatka (u, v): u od lewego do prawego końca, v dookoła przekroju. Zwraca wierzchołki, czworokąty i (u, v)."""
    k = np.array([[r[0], *r[1], *r[2], *r[3], r[4]] for r in KOL]); k = np.vstack([k[:0:-1] * ([-1, -1, 1, 1] + [-1, 1, 1] * 2 + [1]), k])
    U = np.linspace(-1, 1, nu); z_ = np.stack([np.interp(U, k[:, 0], k[:, j]) for j in range(1, 11)], 1)
    for _ in range(int(nu * .18) ** 1): z_[1:-1] = (z_[:-2] + 2 * z_[1:-1] + z_[2:]) / 4
    I, G, O, t = z_[:, :3], z_[:, 3:6], z_[:, 6:9], z_[:, 9]; dU = nrm(np.gradient((I + O) / 2, axis=0)); V = np.linspace(0, 1, nv, endpoint=False)
    out = []
    for i, u in enumerate(U):
        kon = math.sqrt(max(1 - max(0, (abs(u) - .93) / .07) ** 2, 0)) * .9 + .1; a = 2 * np.pi * V; c = np.cos(a); s = np.sin(a); w = (1 - np.sign(c) * np.abs(c) ** .8) / 2          # w: 0 = brzeg wewn., 1 = zewn.
        C = 2 * G[i] - (I[i] + O[i]) / 2; p = ((1 - w) ** 2)[:, None] * I[i] + (2 * w * (1 - w))[:, None] * C + (w ** 2)[:, None] * O[i]; tg = nrm((2 * (1 - w))[:, None] * (C - I[i]) + (2 * w)[:, None] * (O[i] - C)); n = nrm(np.cross(dU[i], tg)); n *= np.sign((n * ((0, 0, 1) + .5 * nrm(p * (1, 1, 0)))).sum(-1).mean())
        out.append(p + n * (np.sign(s) * np.abs(s) ** .75 * t[i] * kon)[:, None])
    P = np.array(out); P[0] = P[0] * .35 + P[0].mean(0) * .65; P[-1] = P[-1] * .35 + P[-1].mean(0) * .65
    F = [(i * nv + j, (i + 1) * nv + j, (i + 1) * nv + (j + 1) % nv, i * nv + (j + 1) % nv) for i in range(nu - 1) for j in range(nv)]; Vv = P.reshape(-1, 3); F = np.array(F)
    c0, c1 = len(Vv), len(Vv) + 1; Vv = np.vstack([Vv, P[0].mean(0), P[-1].mean(0)])
    cap = [(c0, j, (j + 1) % nv, (j + 1) % nv) for j in range(nv)] + [(c1, (nu - 1) * nv + (j + 1) % nv, (nu - 1) * nv + j, (nu - 1) * nv + j) for j in range(nv)]
    n = np.cross(Vv[F[:, 2]] - Vv[F[:, 0]], Vv[F[:, 3]] - Vv[F[:, 1]]); srod = np.repeat(P.mean(1), nv, 0)[F[:, 0]]
    if (n * (Vv[F].mean(1) - srod)).sum() < 0: F = F[:, ::-1]; cap = [(a, c, b, b) for a, b, c, _ in cap]
    return Vv, F, np.array(cap), U, V


# ------------------------------------------------------------------- 2i. wąsy (bryła pod włosami)
WAS = [((0, 14.95, 153.75), .54), ((1.3, 14.85, 153.6), .62), ((2.5, 14.3, 153.0), .64), ((3.45, 13.6, 152.05), .52), ((3.9, 13.05, 151.2), .30)]


def f_wasy(P):
    M = P - np.array((0, 0, DG), np.float32); M[..., 0] = np.abs(M[..., 0]); d = lancuch(M, [p for p, _ in WAS], [r for _, r in WAS], .5); return smax(d, -elip(M, (0, 16.0, 154.8), (.5, 1.0, .7)), .4)


# =================================================================== 3. siatki wysokie
CZESCI = ["glowa", "czapka", "szalik", "kolnierz", "kurtka", "spodnie", "but_p", "but_l", "rek_p", "rek_l", "wasy"]


def bryly():
    H = {}
    H["glowa"] = siatka(f_glowa, (-11, -9, 138.5), (11, 19, 176), .11)
    H["czapka"] = siatka(f_czapka, (-12, -10, 152), (12, 18, 177), .18)
    H["szalik"] = siatka(f_szalik, (-13, -10, 124), (13, 18, 158), .2)
    v, f, cap, _, _ = kolnierz(); H["kolnierz"] = (v, np.vstack([f, cap]))
    H["kurtka"] = siatka(f_kurtka, (-66, -21, 70), (66, 29, 155), .42)
    H["spodnie"] = siatka(f_spodnie, (-26, -18, 5), (26, 20, 98), .4)
    H["but_p"] = siatka(f_but, (0, -16, -1), (26, 23, 19), .17); H["but_l"] = lustro(*H["but_p"])
    H["rek_p"] = siatka(f_rekaw, (47, -2, 84), (72, 20, 111), .15); H["rek_l"] = lustro(*H["rek_p"])
    H["wasy"] = siatka(f_wasy, (-6, 10, 149), (6, 18, 156), .12)
    return H


# =================================================================== 4. Blender: siatki, materiały, światło, kamery
CM = .01


def lin(c):
    c = np.asarray(c, float) / 255; return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def obiekt(nazwa, V, F, gladko=True, kol=None):
    """Szybkie utworzenie siatki z tablic (cm -> m)."""
    F = np.asarray(F, np.int32); me = bpy.data.meshes.new(nazwa); me.vertices.add(len(V)); me.vertices.foreach_set("co", (np.asarray(V) * CM).astype(np.float32).ravel())
    if F.shape[1] == 4 and (F[:, 2] == F[:, 3]).any():     # trójkąty zapisane jako czworokąty z powtórzonym rogiem
        t = F[:, 2] == F[:, 3]; li = np.concatenate([F[~t].ravel(), F[t][:, :3].ravel()]); ile = np.r_[np.full((~t).sum(), 4), np.full(t.sum(), 3)]
    else: li = F.ravel(); ile = np.full(len(F), F.shape[1])
    me.loops.add(len(li)); me.loops.foreach_set("vertex_index", li.astype(np.int32)); me.polygons.add(len(ile)); me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(ile)[:-1]].astype(np.int32))
    me.update(calc_edges=True); me.validate(); o = bpy.data.objects.new(nazwa, me); (kol or bpy.context.scene.collection).objects.link(o)
    if gladko: me.shade_smooth()
    return o


def mat_prosty(nazwa, kolor, szorst=.8, metal=0., spec=.4):
    m = bpy.data.materials.new(nazwa); m.use_nodes = True; p = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Base Color"].default_value = (*lin(kolor), 1); p.inputs["Roughness"].default_value = szorst; p.inputs["Metallic"].default_value = metal; p.inputs["Specular IOR Level"].default_value = spec; return m


def karta_graficzna():
    pr = bpy.context.preferences.addons["cycles"].preferences
    for typ in ("OPTIX", "CUDA"):
        try: pr.compute_device_type = typ
        except TypeError: continue
        pr.get_devices()
        if any(d.type == typ for d in pr.devices):
            for d in pr.devices: d.use = d.type == typ
            bpy.context.scene.cycles.device = "GPU"; return


def studio(probki=48):
    """Szare studio jak na referencji: duże miękkie światło z góry i z przodu, jasna podłoga."""
    sc = bpy.context.scene; r = sc.render; r.engine = "CYCLES"; sc.cycles.samples = probki; sc.cycles.use_denoising = True; karta_graficzna(); sc.view_settings.view_transform = "Standard"; r.film_transparent = False
    w = bpy.data.worlds.new("Studio"); sc.world = w; w.use_nodes = True; nt = w.node_tree; bg = next(n for n in nt.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (*lin((206, 205, 200)), 1); bg.inputs[1].default_value = 1.0
    lp = nt.nodes.new("ShaderNodeLightPath"); mx = nt.nodes.new("ShaderNodeMixRGB"); nt.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); mx.inputs[1].default_value = (*(lin((206, 205, 200)) * .30), 1); mx.inputs[2].default_value = (*lin((200, 199, 194)), 1); nt.links.new(mx.outputs[0], bg.inputs[0])
    kol = bpy.data.collections.new("Studio"); sc.collection.children.link(kol)

    def lampa(n, loc, rozm, moc, cel=(0, 0, 1.0)):
        l = bpy.data.lights.new(n, "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = rozm; l.energy = moc; o = bpy.data.objects.new(n, l); o.location = loc; o.rotation_euler = (Vector(cel) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); o.visible_camera = False; kol.objects.link(o); return o
    L = [lampa("Glowne", (1.6, 2.6, 3.2), (2.2, 1.6), 120), lampa("Boczne", (3.2, -.4, 2.7), (1.6, 2.0), 60), lampa("Tylne", (-1.5, -2.8, 3.1), (2.4, 1.6), 105), lampa("Lewe", (-3.2, .6, 2.4), (1.6, 2.0), 30)]
    p = obiekt("Podloga", np.array([(-900, -900, 0), (900, -900, 0), (900, 900, 0), (-900, 900, 0)]), np.array([(0, 1, 2, 3)]), False, kol); p.data.materials.append(mat_prosty("Podloga", (214, 213, 209), .9, 0, .1)); pn = p.data.materials[0].node_tree; tc = pn.nodes.new("ShaderNodeNewGeometry"); ln = pn.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"; pn.links.new(tc.outputs["Position"], ln.inputs[0])
    mr = pn.nodes.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; mr.inputs[1].default_value = .7; mr.inputs[2].default_value = 2.6; pn.links.new(ln.outputs["Value"], mr.inputs[0]); em = pn.nodes.new("ShaderNodeEmission"); em.inputs[0].default_value = (*lin((200, 199, 194)), 1)
    ms = pn.nodes.new("ShaderNodeMixShader"); out = next(n for n in pn.nodes if n.type == "OUTPUT_MATERIAL"); bs = next(n for n in pn.nodes if n.type == "BSDF_PRINCIPLED"); pn.links.new(mr.outputs[0], ms.inputs[0]); pn.links.new(bs.outputs[0], ms.inputs[1]); pn.links.new(em.outputs[0], ms.inputs[2]); pn.links.new(ms.outputs[0], out.inputs[0])
    return L, p


def kam_widok(widok, kadr=None):
    """Kamera zgodna ze zdjęciem; kadr w pikselach referencji."""
    v = WIDOKI[widok]; x0, y0, x1, y1 = kadr or v["kadr"]; W, H = x1 - x0, y1 - y0; cd = bpy.data.cameras.new("Kamera_" + widok); o = bpy.data.objects.new("Kamera_" + widok, cd); bpy.context.scene.collection.objects.link(o)
    cd.sensor_fit = "HORIZONTAL"; cd.sensor_width = 36; cd.lens = OGN * 36 / W; cd.shift_x = ((x0 + x1) / 2 - v["ppx"]) / W; cd.shift_y = (PPY - (y0 + y1) / 2) / W; cd.clip_start = .1
    o.location = np.array(v["loc"]) * CM; f = -np.cross(v["right"], (0, 0, 1)); o.rotation_euler = Vector(f).to_track_quat("-Z", "Y").to_euler(); o["res_x"], o["res_y"] = W, H; return o


def kam_cel(nazwa, loc, cel, ogn, res):
    cd = bpy.data.cameras.new(nazwa); o = bpy.data.objects.new(nazwa, cd); bpy.context.scene.collection.objects.link(o); cd.sensor_fit = "HORIZONTAL"; cd.lens = ogn; cd.clip_start = .02
    o.location = loc; o.rotation_euler = (Vector(cel) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); o["res_x"], o["res_y"] = res; return o


def render(kam, plik, skala=1.0):
    sc = bpy.context.scene; r = sc.render; sc.camera = kam; r.resolution_x, r.resolution_y = int(kam["res_x"] * skala), int(kam["res_y"] * skala); r.resolution_percentage = 100; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGB"; r.filepath = plik; bpy.ops.render.render(write_still=True); log("render", os.path.basename(plik))


BARWY = {"glowa": (196, 140, 115), "czapka": (38, 38, 40), "szalik": (92, 80, 70), "kolnierz": (96, 86, 74), "kurtka": (48, 55, 74), "spodnie": (52, 51, 50), "but_p": (66, 52, 44), "but_l": (66, 52, 44), "rek_p": (50, 50, 52), "rek_l": (50, 50, 52), "wasy": (120, 102, 82), "oko": (225, 220, 210)}


def kula(c, r, nu=24, nv=16):
    a = np.linspace(0, np.pi, nv); b = np.linspace(0, 2 * np.pi, nu, endpoint=False); V = np.array([(math.sin(i) * math.cos(j), math.sin(i) * math.sin(j), math.cos(i)) for i in a for j in b]) * r + c
    return V, np.array([(i * nu + j, (i + 1) * nu + j, (i + 1) * nu + (j + 1) % nu, i * nu + (j + 1) % nu) for i in range(nv - 1) for j in range(nu)])


if args.bryla:                                           # szybki podgląd samych brył
    bpy.ops.wm.read_factory_settings(use_empty=True); os.makedirs(args.bryla, exist_ok=True); H = bryly(); log("bryly", {k: len(v[1]) for k, v in H.items()})
    for k, (v, q) in H.items(): obiekt(k, v, q).data.materials.append(mat_prosty(k, BARWY[k]))
    for s in (1, -1): obiekt("oko", *kula(OKO_S * (s, 1, 1), OKO_R)).data.materials.append(mat_prosty("oko", BARWY["oko"], .1))
    studio(24)
    K = {"przod": kam_widok("przod"), "bok": kam_widok("bok"), "tyl": kam_widok("tyl"), "g_skos": kam_cel("g_skos", (.75, 1.55, 1.66), (0, .05, 1.575), 100, (200, 220)), "t_przod": kam_widok("przod", (320, 60, 520, 280)), "t_bok": kam_widok("bok", (900, 60, 1100, 280)), "b_przod": kam_widok("przod", (280, 900, 560, 1060)), "b_bok": kam_widok("bok", (900, 900, 1120, 1060)), "d_przod": kam_widok("przod", (20, 430, 150, 560)), "d_bok": kam_widok("bok", (970, 440, 1110, 590)), "skos": kam_cel("skos", (2.2, 4.2, 1.6), (0, 0, .92), 62, (700, 900))}
    for n, k in K.items():
        if not args.kamera or any(n.startswith(q) for q in args.kamera.split(",")): render(k, os.path.join(os.path.abspath(args.bryla), n + ".png"), 1 if n in WIDOKI or n == "skos" else 4)
    sys.exit(0)


# =================================================================== 5. fotografia: maski części, usunięcie światła, rzeźba z cieniowania
def _gladka_liczba(k):
    for d in (2, 3, 5):
        while k % d == 0: k //= d
    return k == 1


def rozmyj(a, s):
    """Rozmycie Gaussa przez FFT (z odbiciem na brzegach)."""
    if s <= 0: return a
    p = int(3 * s) + 2; dob = lambda n: next(k for k in range(n, 2 * n) if _gladka_liczba(k)); r1, r2 = dob(a.shape[0] + 2 * p) - a.shape[0] - p, dob(a.shape[1] + 2 * p) - a.shape[1] - p
    b = np.pad(a, [(p, r1), (p, r2)] + [(0, 0)] * (a.ndim - 2), mode="edge"); h, w = b.shape[:2]
    g = np.exp(-2 * (np.pi * s) ** 2 * (np.fft.fftfreq(h)[:, None] ** 2 + np.fft.rfftfreq(w)[None] ** 2))
    if a.ndim == 3: g = g[..., None]
    return np.fft.irfft2(np.fft.rfft2(b, axes=(0, 1)) * g, s=(h, w), axes=(0, 1))[p:-r1, p:-r2].astype(np.float32)


def rozlej(C, m):
    """Rozciąga kolory z maski m na resztę obrazu (od drobnej do grubej skali)."""
    out = np.where(m[..., None], C, 0).astype(np.float32); w = m.astype(np.float32); brak = ~m
    for s in (1.5, 4, 10, 25, 60, 160):
        W = rozmyj(w, s); K = rozmyj(np.where(m[..., None], C, 0), s) / np.maximum(W, 1e-6)[..., None]; t = brak & (W > .02); out[t] = K[t]; brak &= ~t
    if brak.any(): out[brak] = C[m].mean(0)
    return out


def dwulin(I, px):
    """Próbkowanie dwusześcienne obrazu I w punktach px (kolumna, wiersz)."""
    h, w = I.shape[:2]; x = np.clip(px[:, 0] - .5, 1, w - 3.001); y = np.clip(px[:, 1] - .5, 1, h - 3.001); x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int); fx, fy = (x - x0).astype(np.float32), (y - y0).astype(np.float32)
    k = lambda t: (((-.5 * t + 1) * t - .5) * t, (1.5 * t - 2.5) * t * t + 1, ((-1.5 * t + 2) * t + .5) * t, (.5 * t - .5) * t * t)
    kx, ky = k(fx), k(fy); out = 0
    for j in range(4):
        for i in range(4):
            W = kx[i] * ky[j]; out = out + I[y0 + j - 1, x0 + i - 1] * (W[:, None] if I.ndim == 3 else W)
    return out


GRUPA = {"but_p": "but", "but_l": "but", "rek_p": "rek", "rek_l": "rek"}
SWIATLO = {  # rozmycie światła [px], siła usuwania, ile zostaje z cieniowania drobnego
    "glowa": (11, .94, .62), "czapka": (16, .9, .75), "szalik": (14, .9, .75), "kolnierz": (13, .9, .85), "kurtka": (13, .95, .30), "spodnie": (16, .85, .62), "but": (11, .75, .65), "rek": (10, .9, .7), "wasy": (9, .6, .8)}


def fotografia(H):
    """Dla każdego widoku: głębokość, numer części w pikselu, kolory bez światła dla każdej części oraz rzeźba fałd."""
    im = bpy.data.images.load(os.path.join(TU, "referencja.jpg")); w, h = im.size; R = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(R); R = R.reshape(h, w, 4)[::-1, :, :3].copy(); bpy.data.images.remove(im)
    L = R.mean(2); tlo = (L > .47) & (R[..., 0] - R[..., 2] < .13); nazwy = list(H); F = {"nazwy": nazwy}
    for wd, v in WIDOKI.items():
        x0, y0, x1, y1 = v["kadr"]; hh, ww = y1 - y0, x1 - x0; Z = np.full((hh, ww), 1e9, np.float32); ID = np.full((hh, ww), -1)
        for k, nm in enumerate(nazwy):
            V, Q = H[nm]; P = np.vstack([V, V[Q].mean(1)]); px, g = rzut(wd, P); ix = np.floor(px - (x0, y0)).astype(int)
            a, b = ix.T; ok = (a >= 0) & (b >= 0) & (a < ww) & (b < hh); a, b, gg = a[ok], b[ok], g[ok]; o = np.argsort(-gg); buf = np.full((hh, ww), 1e9, np.float32); buf[b[o], a[o]] = gg[o]
            if nm in ("kurtka", "spodnie", "kolnierz"):        # rzadsze siatki: zalep dziury po sąsiadach
                q = np.pad(buf, 1, constant_values=1e9); buf = np.minimum(buf, np.min([q[i:i + hh, j:j + ww] for i in range(3) for j in range(3)], 0) + .02)
            t = buf < Z - .02; Z[t] = buf[t]; ID[t] = k
        C = R[y0:y1, x0:x1]; T = tlo[y0:y1, x0:x1]; T = rozmyj(T.astype(np.float32), 1.0) > .25; F[wd] = dict(Z=Z, ID=ID, kol={}, rzezba={})
        for gr in SWIATLO:
            ids = [i for i, n in enumerate(nazwy) if GRUPA.get(n, n) == gr]; m = np.isin(ID, ids) & ~T; m = rozmyj(m.astype(np.float32), 1.0) > .72
            lum = C.mean(2)
            RB = rozmyj(C[..., 0] - C[..., 2], .8)
            if gr == "glowa": m &= ~((lum < .16) & (np.arange(hh)[:, None] + y0 < 150)); m &= ~((RB < .11) & (np.arange(hh)[:, None] + y0 > 200) & (wd == "przod"))
            if gr == "szalik": m &= RB > .035
            if gr == "kurtka": m &= ~((RB > .045) & (np.arange(hh)[:, None] + y0 < 278))
            if gr in ("czapka", "szalik", "kolnierz", "kurtka", "rek"): m &= rozmyj(((C[..., 0] - C[..., 2]) > .15).astype(np.float32), 1.2) < .12
            if gr == "kurtka" and wd == "bok": m &= ~((np.arange(hh)[:, None] + y0 > 474) & (np.arange(hh)[:, None] + y0 < 592) & (np.arange(ww)[None] + x0 > 985) & (np.arange(ww)[None] + x0 < 1098))      # dłoń na tle kurtki
            if m.sum() < 30: continue
            s, a, b = SWIATLO[gr]; E = rozlej(C, m); mw = m.astype(np.float32); lE = np.log(np.maximum(E.mean(2), .02)); W = rozmyj(mw, s) + 1e-4; niski = (rozmyj(lE * mw, s) / W); niski = np.where(W > .05, niski, rozmyj(lE, s)); sr = np.median(lE[m])
            det = lE - niski; nowa = sr + (niski - sr) * (1 - a) + det * b; kol = E * np.exp(nowa - lE)[..., None]
            # barwa: usuń powolną dominantę oświetlenia tylko częściowo, zostaw zabrudzenia
            F[wd]["kol"][gr] = np.clip(kol, 0, 1); F[wd].setdefault("mask", {})[gr] = m
            if gr in ("kurtka", "spodnie", "glowa", "szalik"):
                D = np.where(m, det, 0); D = np.tanh(D / .5) * .5; gl_ = dict(kurtka=1.1, spodnie=1.7).get(gr, .7); D = rozmyj(D, gl_); q = .86 if gr != "glowa" else .7; I = np.zeros_like(D); cum = np.zeros(ww, np.float32)
                for y in range(hh): cum = cum * q + D[y]; I[y] = cum                                        # jaśniej = ku górze, więc wypukłość narasta w dół obrazu
                I = I - rozmyj(I, 9 if gr != "glowa" else 5); I = rozmyj(I, gl_ + .1); F[wd]["rzezba"][gr] = np.where(m, I, 0) * .16 + D * .35
    return F


def widoki_wagi(F, P, N, gr, moc=3.):
    """Wagi trzech rzutów w punktach P o normalnych N; lewy bok bierze odbicie lustrzane prawego."""
    out = {}
    for wd, v in WIDOKI.items():
        if gr not in F[wd]["kol"]: continue
        PP, NN = P, N
        if wd == "bok": s = np.where(P[:, :1] < 0, -1, 1); PP = P * np.concatenate([s, np.ones_like(s), np.ones_like(s)], 1); NN = N * np.concatenate([s, np.ones_like(s), np.ones_like(s)], 1)
        px, g = rzut(wd, PP); x0, y0, x1, y1 = v["kadr"]; px = px - (x0, y0); d = nrm(np.array(v["loc"]) - PP); c = np.clip((d * NN).sum(1), 0, 1)
        a, b = np.clip(px[:, 0].astype(int), 0, x1 - x0 - 1), np.clip(px[:, 1].astype(int), 0, y1 - y0 - 1); wid = 1 - sm(g - F[wd]["Z"][b, a], .8, 2.0); m = F[wd].setdefault("miekka", {})
        if gr not in m: m[gr] = rozmyj(F[wd]["mask"][gr].astype(np.float32), 5 if gr == "kurtka" and wd == "bok" else 1.5)
        out[wd] = (c ** moc * wid * sm(m[gr][b, a], .5, .95), px)
    return out


def kolor_foto(F, P, N, gr, moc=3.):
    W = np.zeros(len(P), np.float32); C = np.zeros((len(P), 3), np.float32)
    for wd, (w, px) in widoki_wagi(F, P, N, gr, moc).items(): C += dwulin(F[wd]["kol"][gr], px) * w[:, None]; W += w.astype(np.float32)
    return C / np.maximum(W, 1e-5)[:, None], W


def rzezba_foto(F, P, N, gr):
    W = np.full(len(P), .12, np.float32); h = np.zeros(len(P), np.float32)
    for wd, (w, px) in widoki_wagi(F, P, N, gr, 2.).items(): h += dwulin(F[wd]["rzezba"][gr], px) * w; W += w.astype(np.float32)
    return h / W, np.clip(W, 0, 1)


# =================================================================== 6. szum i linie
_S = np.random.default_rng(3).random((64, 64, 64)).astype(np.float32)


def szum(P, skala, okt=1):
    out = np.zeros(len(P), np.float32); am = 1.; tot = 0
    for o in range(okt):
        q = P / skala * 2 ** o + 17.3 * o; i = np.floor(q).astype(np.int64); f = (q - i).astype(np.float32); f = f * f * (3 - 2 * f); v = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1): v = v + _S[(i[:, 0] + a) & 63, (i[:, 1] + b) & 63, (i[:, 2] + c) & 63] * (f[:, 0] if a else 1 - f[:, 0]) * (f[:, 1] if b else 1 - f[:, 1]) * (f[:, 2] if c else 1 - f[:, 2])
        out += am * v; tot += am; am *= .5
    return out / tot * 2 - 1


def odl_lam(p, pts, zamk=False):
    """Odległość punktów 2D od łamanej i położenie wzdłuż niej."""
    pts = np.array(pts, np.float32); pts = np.vstack([pts, pts[:1]]) if zamk else pts; D = np.full(len(p), 1e9, np.float32); T = np.zeros(len(p), np.float32); s0 = 0
    for a, b in zip(pts[:-1], pts[1:]):
        e = b - a; L = max(np.linalg.norm(e), 1e-6); h = np.clip(((p - a) @ e) / L ** 2, 0, 1); d = np.linalg.norm(p - a - h[:, None] * e, axis=1); t = d < D; D[t] = d[t]; T[t] = s0 + h[t] * L; s0 += L
    return D, T


def w_srodku(p, pts):
    pts = np.array(pts, float); ins = np.zeros(len(p), bool)
    for a, b in zip(pts, np.roll(pts, -1, 0)): t = ((a[1] > p[:, 1]) != (b[1] > p[:, 1])) & (p[:, 0] < (b[0] - a[0]) * (p[:, 1] - a[1]) / (b[1] - a[1] + 1e-9) + a[0]); ins ^= t
    return ins


# ------------------------------------------------------------------- 6a. krój kurtki w pikselach referencji
PRZOD = dict(
    karczek=[[(290, 312), (313, 305.5), (341, 303), (384, 305.7), (404, 309)], [(441, 304), (484, 307), (521, 308.5), (546, 311)]],
    listwa=[(404, 345), (436, 317), (434, 420), (434, 534), (436, 640), (403, 640), (402, 534), (400, 420)],
    kieszen=[[(294, 515), (363, 515), (361, 607), (295, 603)], [(470, 518), (541, 518), (539, 605.5), (471.5, 607)]],
    klapa=[[(293, 487), (363.4, 487), (363, 505), (353, 518.6), (320, 527), (285.7, 515.7)], [(470, 487), (540, 487), (548.6, 515.7), (518.6, 527.7), (480, 518.6), (471, 494)]],
    piers=[[(327, 343), (343, 346), (326, 434), (315.5, 428)], [(493, 346), (507, 343), (521, 428), (509, 435.5)]],
    zamek=[[(373, 260), (396, 283), (409, 306), (412, 322)], [(458, 258), (432, 283), (419, 306), (414, 322)]],
    klapka=[(406, 347), (412, 322), (437, 288), (457, 267), (475.7, 278.6), (473, 285), (440, 313), (421, 344), (408, 352)],
    napy=[(409, 355), (406.6, 445.7), (406.6, 536.6), (412, 623.5), (397.7, 623.5), (318, 517), (515.7, 517), (324.3, 390.6), (511.7, 390), (462.3, 280.3)],
    pacha=[[(283, 257), (288.6, 306), (293, 385)], [(552, 257), (546.4, 306), (542, 385)]])
TYL = dict(karczek=[[(1460, 302), (1512, 290.5), (1584, 288), (1656, 292), (1708, 304)]], srodek=[[(1584.5, 290), (1584.5, 455)]], pacha=[[(1444, 252), (1456, 300), (1467, 348), (1461, 385)], [(1725, 252), (1713, 300), (1702, 348), (1708, 385)]])


def szew(d, t, gl=.05, szer=.10, ilosc=1, odst=.45):
    """Szew: rowek w linii i jedna lub dwie linie ściegu obok. d, t w cm."""
    h = -gl * np.exp(-(d / szer) ** 2) + .03 * np.exp(-((d - .22) / .16) ** 2)
    for k in range(ilosc): h -= .028 * np.exp(-((d - odst * (k + 1)) / .055) ** 2) * (np.abs((t / .42) % 1 - .5) < .33)
    return h


# =================================================================== 7. fałdy (przesunięcie siatek wysokich) i klapy
def px_przod(P): return rzut("przod", P)[0].astype(np.float32)
def px_tyl(P): return rzut("tyl", P)[0].astype(np.float32)
def na_rekawie(P): return sm(np.abs(P[:, 0]) - np.interp(P[:, 2], [100, 112, 118, 126, 136, 142], [22.6, 22.8, 22.8, 23.4, 24.0, 24.6]), -.4, .6)


def faldy(nm, V, N, F):
    """Przesunięcie wzdłuż normalnej [cm] - fałdy odczytane z cieniowania zdjęcia plus to, czego zdjęcie nie widzi."""
    x, y, z = V.T
    if nm == "kurtka":
        h, w = rzezba_foto(F, V, N, "kurtka"); r = na_rekawie(V); amp = FALD_K * (1 + .25 * r); d = np.clip(h * amp, -.6, .6)
        t = (np.abs(V * (1, 0, 0) + 0).sum(1) * .77 - z * .64); d += (1 - w) * (.16 * szum(V * (1, 1, .45), 5.5, 2) + r * .22 * np.sin(t * 1.25 + 2.2 * szum(V, 9)) * sm(szum(V, 6), -.4, .5))
        d += (1 - r) * (-.30 * np.exp(-((z - zp(464)) / .9) ** 2) + .16 * np.exp(-((z - zp(464)) / 2.6) ** 2) * np.sin(np.arctan2(x, y + 1) * 46 + 3 * szum(V, 4)))                 # ściągacz w pasie
        d += (1 - r) * (-.26 * np.exp(-((z - zp(612.5)) / .45) ** 2) + .16 * sm(z, zp(612), zp(616)))                      # wałek na dole
        c = MANK_D; t = (np.abs(x) - MANK[0]) * c[0] + (y - MANK[1]) * c[1] + (z - MANK[2]) * c[2]; d *= 1 - r * sm(t, -4.0, -2.2); d += r * -.18 * np.exp(-((t + 2.5) / .4) ** 2)     # mankiet
        fr = (N[:, 1] > .15) & (r < .5); p = px_przod(V[fr]); q = np.zeros(fr.sum(), np.float32)
        for pol, hh in [(PRZOD["listwa"], .32)] + [(k, .28) for k in PRZOD["kieszen"]]: D, _ = odl_lam(p, pol, True); D = np.where(w_srodku(p, pol), D, -D) * SK; q += hh * sm(D, -.25, .3)
        d[fr] += q; return d
    if nm == "spodnie":
        h, w = rzezba_foto(F, V, N, "spodnie"); d = np.clip(h * FALD_S, -.8, .8); dol = sm(z, 34, 14); d += (1 - w) * (.13 * szum(V * (1, 1, .6), 5, 2) + dol * .24 * np.sin(z * 1.45 + 2.5 * szum(V, 8)))
        return d * sm(z, 8, 12) - .06 * np.exp(-((z - 13.2) / .3) ** 2)
    if nm == "glowa":
        h, w = rzezba_foto(F, V, N, "glowa"); z = z - DG; oko = np.exp(-(((np.abs(x) - OKO[0]) / 1.9) ** 2 + ((z - OKO[2]) / .85) ** 2) ** 2); us = np.exp(-((z - 152) / 1.5) ** 4 - (x / 4.4) ** 4) * (y > 9)
        return np.clip(h * .55, -.13, .13) * (1 - oko) * (1 - .8 * us) * (y > 1)
    if nm == "szalik":
        h, w = rzezba_foto(F, V, N, "szalik"); return np.clip(h * 1.2, -.3, .3) + .12 * szum(V * (1.6, 1.6, .35), 2.2, 2)
    if nm == "czapka":
        q = cz_lok(V); a = np.arctan2(q[:, 0], q[:, 1] + .6); g = sm(q[:, 2], 4.5, 9); return .20 * szum(V, 4.5, 2) + g * (.32 * np.abs(np.sin(a * 2 + .5)) ** .7 - .2) * sm(q[:, 2], 12.2, 10.5)
    if nm == "kolnierz": return .28 * szum(V, 3.2, 2) + .12 * szum(V, 1.1)
    if nm.startswith("rek"): return .05 * szum(V, 1.8, 2)
    if nm.startswith("but"): q = but_lok(V * (1 if nm == "but_p" else -1, 1, 1)); return .05 * szum(V, 2.2, 2) * (z > 4) - .07 * sm(z, 5, 7) * sum(np.exp(-((q[:, 1] - c + .25 * np.abs(q[:, 0])) / .28) ** 2) for c in (9.0, 10.3)) * (np.abs(q[:, 0]) < 4.5)
    return np.zeros(len(V))


FALD_K, FALD_S = 2.3, 2.7


def klapy(bvh):
    """Klapy kieszeni i odwinięty róg listwy: cienkie płaty leżące na kurtce."""
    v = WIDOKI["przod"]; o = np.array(v["loc"], float)
    def traf(px):
        best = None
        for dx in (0, 3, 6, 9, 12):
            d = nrm(np.array([-(min(max(px[0] + dx, 299), 536) - v["ppx"]) / OGN, -1., (PPY - px[1]) / OGN])); h = bvh.ray_cast(Vector(o), Vector(d))
            if h[0] is None: continue
            y = h[0][1]; best = y if best is None else max(best, y)
            if dx == 0 and px[1] > 400: break
        t = (o[1] - best); return np.array([-(px[0] - v["ppx"]) / OGN * t, best, o[2] + (PPY - px[1]) / OGN * t])
    def plat(gora, dol, od0, od1, gr, n, m):
        rs = lambda L, n: (lambda s: np.stack([np.interp(np.linspace(0, s[-1], n), s, np.array(L, float)[:, k]) for k in (0, 1)], 1))(np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.array(L, float), axis=0), axis=1))])
        a, b = rs(gora, n), rs(dol, n); G = np.array([[traf(a[i] * (1 - j / (m - 1)) + b[i] * j / (m - 1)) for j in range(m)] for i in range(n)]); G[:, :, 1] = (G[:, :, 1] + np.pad(G[:, :, 1], 1, mode="edge")[2:, 1:-1] + np.pad(G[:, :, 1], 1, mode="edge")[:-2, 1:-1]) / 3
        T = np.gradient(G, axis=0); S = np.gradient(G, axis=1); nn = nrm(np.cross(T, S)); nn *= np.sign(nn[..., 1:2]); od = (od0 + (od1 - od0) * np.linspace(0, 1, m) ** 1.5)[None, :, None]
        up = G + nn * (od + gr); dn = G + nn * (od - .1); id_ = lambda i, j, s: s * n * m + i * m + j; Fq = []
        for i in range(n - 1):
            for j in range(m - 1): Fq += [(id_(i, j, 0), id_(i + 1, j, 0), id_(i + 1, j + 1, 0), id_(i, j + 1, 0)), (id_(i, j, 1), id_(i, j + 1, 1), id_(i + 1, j + 1, 1), id_(i + 1, j, 1))]
        ob = [(i, 0) for i in range(n)] + [(n - 1, j) for j in range(1, m)] + [(i, m - 1) for i in range(n - 2, -1, -1)] + [(0, j) for j in range(m - 2, 0, -1)]
        for (a_, b_), (c_, d_) in zip(ob, ob[1:] + ob[:1]): Fq.append((id_(a_, b_, 0), id_(a_, b_, 1), id_(c_, d_, 1), id_(c_, d_, 0)))
        Vv = np.vstack([up.reshape(-1, 3), dn.reshape(-1, 3)]); Fq = np.array(Fq); nq = np.cross(Vv[Fq[0, 1]] - Vv[Fq[0, 0]], Vv[Fq[0, 2]] - Vv[Fq[0, 0]]); return Vv, (Fq if nq[1] > 0 else Fq[:, ::-1])
    K = PRZOD["klapa"]; out = [plat(K[0][:2], [K[0][5], K[0][4], K[0][3], K[0][2]], .05, .75, .32, 8, 4), plat(K[1][:2], [K[1][5], K[1][4], K[1][3], K[1][2]], .05, .75, .32, 8, 4),
                               plat([(411, 321), (437, 288), (457, 266), (476, 278)], [(408, 352), (421, 345), (440, 315), (474, 286)], .15, .3, .3, 8, 3)]
    n = 0; VV, FF = [], []
    for v_, f_ in out: VV.append(v_); FF.append(f_ + n); n += len(v_)
    return np.vstack(VV), np.vstack(FF)


# =================================================================== 8. siatka lekka, UV, siatka studyjna
def ukryte(nm, V):
    x, y, z = V.T; P = V.astype(np.float32)
    if nm == "glowa": return (f_czapka(P) < -.5) | (f_szalik(P) < -.45) | (f_kurtka(P) < -.4)
    if nm == "czapka": return f_glowa(P) < -.6
    if nm == "szalik": return (f_kurtka(P) < -.7) | (f_glowa(P) < -.6) | (z < 126.5)
    if nm == "kurtka": return (f_szalik(P) < -.6) | ((z > 149.6) & (np.abs(x) < 7.5))
    if nm == "spodnie": return z > 91
    if nm.startswith("but"): return z > 14.6
    if nm.startswith("rek"): return (np.abs(x) - MANK[0]) * MANK_D[0] + (y - MANK[1]) * MANK_D[1] + (z - MANK[2]) * MANK_D[2] < -3.2
    if nm == "wasy": return f_glowa(P) < -.3
    return np.zeros(len(V), bool)


def wytnij(V, Q, zly):
    keep = ~zly[Q].all(1); Q = Q[keep]; u = np.unique(Q); mp = -np.ones(len(V), int); mp[u] = np.arange(len(u)); return V[u], mp[Q]


def uprosc(V, Q, cel, warp=None):
    U = warp(V) if warp else V; o = obiekt("tmp", U / CM, Q); m = o.modifiers.new("d", "DECIMATE"); il = sum(len(p.vertices) - 2 for p in o.data.polygons); m.ratio = min(1, cel / il); m.use_collapse_triangulate = True
    dg = bpy.context.evaluated_depsgraph_get(); e = o.evaluated_get(dg); me = e.to_mesh(); v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3).astype(float); f = np.array([p.vertices[:] for p in me.polygons if len(p.vertices) == 3]); e.to_mesh_clear(); d = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(d)
    if warp:                                             # powrót z przestrzeni powiększonej: najbliższy punkt na powiększonej siatce -> te same współrzędne barycentryczne
        w = warp(v); x = v.copy()
        for _ in range(40): x = x + (v - warp(x)) * .7
        v = x
    return v, f


def warp_twarz(V):
    c = np.array([0, 12.5, 155.4]); w = np.exp(-(((V - c) / (5.2, 6.5, 6.5)) ** 2).sum(1)); return c + (V - c) * (1 + .55 * w)[:, None]


CEL = {"glowa": 4300, "czapka": 900, "szalik": 760, "kurtka": 4500, "spodnie": 1700, "but_p": 1000, "but_l": 1000, "rek_p": 1050, "rek_l": 1050, "wasy": 260}
SKALA_UV = {"glowa": 2.35, "wasy": 1.7, "czapka": 1.2, "szalik": 1.05, "kolnierz": .9, "kurtka": 1., "klapy": 1.15, "spodnie": .95, "but_p": 1.2, "but_l": 1.2, "rek_p": 1.15, "rek_l": 1.15, "oczy": 3.}


def wyspy(nm, C, N, V, F):
    """Etykiety wysp UV dla trójkątów (środki C, normalne N) i skala wnętrz."""
    x, y, z = C.T; ax = np.abs(x); sg = (x > 0).astype(int); wn = np.zeros(len(C), bool)
    if nm == "kurtka":
        r = na_rekawie(C) > .5; t = (ax - MANK[0]) * MANK_D[0] + (y - MANK[1]) * MANK_D[1] + (z - MANK[2]) * MANK_D[2]; os_ = np.stack([np.interp(ax, [18, 28.6, 39.6, 50.6, 59], q) for q in ([-4.6, -4.4, -3.6, .2, 4.2], [136, 125, 115.7, 108, 102])], 1)
        rad = (C[:, 1:] - os_); odw = (N[:, 1] * rad[:, 0] + N[:, 2] * rad[:, 1]) + np.sign(x) * N[:, 0] * .5; wn = (r & (t > -4.4) & (np.hypot(rad[:, 0], rad[:, 1] * .8) < 4.95) & (odw < 0)) | (~r & (z < 85) & ((N[:, 0] * x + N[:, 1] * (y + 1)) < 0)) | (~r & (N[:, 2] < -.8) & (z < 76))
        g = np.where(r, 4 + 2 * sg + (y > os_[:, 0]), (y > -2.5).astype(int)); g = np.where(wn, np.where(r, 10 + sg, 12), g)
    elif nm == "spodnie":
        cx = np.interp(z, zp(SP_PY)[::-1], ((xp(SP_ZE) + xp(SP_WE)) / 2)[::-1]); cy = np.interp(z, zp(SP_PY)[::-1], yb((SP_T + SP_P) / 2)[::-1]); wn = (z < 17) & ((N[:, 0] * (ax - cx) * np.sign(x) + N[:, 1] * (y - cy)) < -.3); wn |= (N[:, 2] < -.75) & (z < 13)
        g = 2 * sg + (y > cy); g = np.where(wn, 6 + sg, g)
    elif nm == "glowa":
        u = f_ucho(np.stack([ax, y, z - DG], 1).astype(np.float32)) < .12; g = np.where(u, 2 + sg * 2 + ((N * np.array(U_N) * np.stack([np.sign(x), 1 + 0 * x, 1 + 0 * x], 1)).sum(1) < -.1), (y < 1.5).astype(int))
    elif nm == "czapka": q = cz_lok(C); wn = (N @ CZ_ZZ < -.75) & (q[:, 2] < -2); g = np.where(wn, 9, (q[:, 1] > -.6).astype(int))
    elif nm == "szalik": g = (y > 5.).astype(int) * 1 + 2 * ((N[:, 0] * x + N[:, 1] * (y - .5)) < 0); wn = g >= 2
    elif nm == "kolnierz": g = (N[:, 2] + .5 * (N[:, 0] * x + N[:, 1] * y) / np.maximum(np.hypot(x, y), 1) < -.05).astype(int); wn = g == 1
    elif nm.startswith("but"): q = but_lok(np.stack([ax, y, z], 1)); pod = z < 3.6 + .6 * sm(q[:, 1], 3, -7) + .3 * sm(q[:, 1], 12, 19); wn = N[:, 2] < -.6; g = np.where(wn, 3, np.where(pod, 2, (q[:, 0] > 0).astype(int)))
    elif nm.startswith("rek"): d = nrm(np.array([.55, 0, .62])); g = (N[:, 0] * np.sign(x) * d[0] + N[:, 2] * d[2] < -.05).astype(int)
    elif nm == "klapy": g = np.where(N[:, 1] > .1, (z < 110).astype(int) * (1 + sg), 5); wn = g == 5
    else: g = np.zeros(len(C), int)
    return g, wn


def wygladz_etykiety(g, F, it=10):
    e = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); t = np.tile(np.arange(len(F)), 3); k = e[:, 0] * (F.max() + 1) + e[:, 1]; o = np.argsort(k, kind="stable"); k, t = k[o], t[o]; p = k[1:] == k[:-1]; A, B = t[:-1][p], t[1:][p]; sas = [[] for _ in F]
    for a, b in zip(A, B): sas[a].append(b); sas[b].append(a)
    for _ in range(it):
        g1 = g.copy()
        for i, s in enumerate(sas):
            c = [g[j] for j in s]; m = max(set(c), key=c.count) if c else g[i]
            if c.count(m) >= 2 and m != g[i]: g1[i] = m
        g = g1
    for _ in range(3):                                   # skrawki dołączają do sąsiada
        lab = -np.ones(len(F), int); n = 0
        for i in range(len(F)):
            if lab[i] >= 0: continue
            st, comp = [i], [i]; lab[i] = n
            while st:
                a = st.pop()
                for b in sas[a]:
                    if lab[b] < 0 and g[b] == g[a]: lab[b] = n; st.append(b); comp.append(b)
            if len(comp) < 12:
                q = [g[b] for a in comp for b in sas[a] if lab[b] != n]
                if q: g[comp] = max(set(q), key=q.count)
            n += 1
    return g


def oczy_siatka(gest=1):
    """Przednie czasze gałek ocznych (w siatce lekkiej). UV: rzut z przodu."""
    VV, FF = [], []; nr, ns = 4 * gest, 14 * gest
    for s in (1, -1):
        c = OKO_S * (s, 1, 1); f = nrm(np.array([-.02 * s, 1, -.01])); a = nrm(np.cross(f, (0, 0, 1))); b = np.cross(a, f); v = [c + f * (OKO_R + .05)]
        for i in range(1, nr + 1):
            t = 1.25 * i / nr; r = OKO_R + .05 * np.exp(-(t / .45) ** 4)
            for j in range(ns): q = 2 * np.pi * j / ns; v.append(c + r * (f * math.cos(t) + math.sin(t) * (a * math.cos(q) + b * math.sin(q))))
        n0 = sum(len(q) for q in VV); fc = [(0, 1 + j, 1 + (j + 1) % ns) for j in range(ns)]
        for i in range(nr - 1):
            for j in range(ns): p, q, r_, t_ = 1 + i * ns + j, 1 + i * ns + (j + 1) % ns, 1 + (i + 1) * ns + (j + 1) % ns, 1 + (i + 1) * ns + j; fc += [(p, t_, r_), (p, r_, q)]
        v = np.array(v); fc = np.array(fc); n = np.cross(v[fc[0, 1]] - v[fc[0, 0]], v[fc[0, 2]] - v[fc[0, 0]])
        if n @ f < 0: fc = fc[:, ::-1]
        VV.append(v); FF.append(fc + n0)
    return np.vstack(VV), np.vstack(FF)


def trojkaty(Q):
    Q = np.asarray(Q)
    if Q.shape[1] == 3: return Q
    t = np.vstack([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]); return t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]


def lekka(H):
    """Wszystkie części w jednej siatce trójkątów: V, F, numer części trójkąta, UV rogów."""
    LV, LF, LP, LG, LS, n = [], [], [], [], [], 0; nazwy = []
    for nm in CZESCI + ["klapy", "oczy"]:
        if nm == "oczy": v, f = oczy_siatka()
        elif nm == "klapy": v, f = H["klapy"]; f = trojkaty(f)
        elif nm == "kolnierz":
            nu, nv = 27, 10; a, b, cap, _, _ = kolnierz(nu, nv); f = np.vstack([trojkaty(b), cap[:, :3]]); t = BVHTree.FromPolygons(H[nm][0].tolist(), H[nm][1].tolist()); v = np.array([t.find_nearest(Vector(p))[0] for p in a])
        else: v, q = wytnij(*H[nm], ukryte(nm, H[nm][0])); v, f = uprosc(v, q, CEL[nm], warp_twarz if nm == "glowa" else None)
        fn = np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]); f = f[np.linalg.norm(fn, axis=1) > 1e-7]; fn = nrm(np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]))
        if nm == "oczy": g, wn = (v[f].mean(1)[:, 0] > 0).astype(int), np.zeros(len(f), bool)
        else:
            g, wn = wyspy(nm, v[f].mean(1), fn, v, f); g = wygladz_etykiety(g.copy(), f)
        LV.append(v); LF.append(f + n); LP.append(np.full(len(f), len(nazwy))); LG.append(g + 100 * len(nazwy)); LS.append(np.where(wn, .5, 1.)); nazwy.append(nm); n += len(v); log("lekka", nm, len(f))
    V, F = np.vstack(LV), np.vstack(LF); u_ = np.unique(F); mp = np.zeros(len(V), int); mp[u_] = np.arange(len(u_)); V, F = V[u_], mp[F]             # bez luźnych wierzchołków
    PT, G, S = np.concatenate(LP), np.concatenate(LG), np.concatenate(LS)
    sk = np.array([SKALA_UV[nm] for nm in nazwy]); vs = np.zeros(len(V)); vs[F] = sk[PT][:, None]
    o = obiekt("uv", V * vs[:, None], F); me = o.data; me.uv_layers.new(name="UVMap"); assert len(me.polygons) == len(F), "validate usunął trójkąty"
    e = np.sort(np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1); gg = np.tile(G, 3); d = {}
    for (a, b), g in zip(e.tolist(), gg.tolist()): d.setdefault((a, b), set()).add(g)
    for ed in me.edges: ed.use_seam = len(d.get(tuple(sorted(ed.vertices)), ())) != 1
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=.001)
    bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.object.mode_set(mode="OBJECT"); uv = np.empty(len(F) * 6, np.float32); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 3, 2)
    for g in np.unique(G):                               # wnętrza dostają mniej tekseli
        m = G == g; s = np.median(S[m])
        if s < 1: c = uv[m].mean((0, 1)); uv[m] = c + (uv[m] - c) * s
    me.uv_layers[0].data.foreach_set("uv", uv.ravel()); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.pack_islands(rotate=True, margin_method="FRACTION", margin=.0025, shape_method="CONCAVE"); bpy.ops.object.mode_set(mode="OBJECT")
    uv = np.empty(len(F) * 6, np.float32); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 3, 2).copy(); bpy.data.objects.remove(o); bpy.data.meshes.remove(me)
    ar = np.abs(np.cross(np.c_[uv[:, 1] - uv[:, 0], np.zeros(len(F))], np.c_[uv[:, 2] - uv[:, 0], np.zeros(len(F))])[:, 2]).sum() / 2; log("UV wypelnienie", round(float(ar), 3), "trojkaty", len(F))
    return dict(V=V, F=F, PT=PT, UV=uv, nazwy=nazwy, G=G)


PODZIAL = {"kurtka": 3, "spodnie": 3, "glowa": 2, "kolnierz": 3, "czapka": 3, "szalik": 3, "klapy": 2, "oczy": 2, "but_p": 2, "but_l": 2, "rek_p": 2, "rek_l": 2, "wasy": 2}


def studyjna(L, H):
    """Siatka lekka podzielona i dociśnięta do siatek wysokich; dziedziczy UV."""
    V, F, PT, UV = L["V"], L["F"], L["PT"], L["UV"]; NL = np.zeros_like(V); fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    for k in range(3): np.add.at(NL, F[:, k], fn)
    NL = nrm(NL); L["N"] = NL; out = dict(V=[], N0=[], F=[], UV=[], T=[], BT=[], BB=[]); n = 0
    for ip, nm in enumerate(L["nazwy"]):
        s = 2 ** PODZIAL[nm]; idx = np.nonzero(PT == ip)[0]; kr = np.array([(s - i - j, i, j) for i in range(s + 1) for j in range(s + 1 - i)]); lp = {tuple(k): a for a, k in enumerate(kr.tolist())}; tr = []
        for i in range(s):
            for j in range(s - i):
                a, b, c = lp[(s - i - j, i, j)], lp[(s - i - j - 1, i + 1, j)], lp[(s - i - j - 1, i, j + 1)]; tr.append((a, b, c))
                if i + j < s - 1: tr.append((b, lp[(s - i - j - 2, i + 1, j + 1)], c))
        tr = np.array(tr); B = kr / s; f = F[idx]; P = np.einsum("kc,tcd->tkd", B, V[f]); N = np.einsum("kc,tcd->tkd", B, NL[f]); U = np.einsum("kc,tcd->tkd", B, UV[idx]); K = np.round(np.concatenate([P, nrm(N) * .01], 2).reshape(-1, 6) * 2e4).astype(np.int64)
        _, fi, inv = np.unique(K, axis=0, return_index=True, return_inverse=True); inv = inv.reshape(len(idx), -1); p, nn = P.reshape(-1, 3)[fi], nrm(N.reshape(-1, 3)[fi])
        if nm in H and nm != "klapy":
            hv, hq = H[nm]; t = BVHTree.FromPolygons(hv.tolist(), hq.tolist() if hq.shape[1] == 3 or not (hq[:, 2] == hq[:, 3]).any() else trojkaty(hq).tolist()); mx = 1.3 if nm in ("kurtka", "spodnie") else .9
            for i in range(len(p)):
                a = Vector(p[i]); d = Vector(nn[i]); best = None
                for sg in (1, -1):
                    h = t.ray_cast(a - d * (.02 * sg), d * sg, mx)
                    if h[0] is not None and h[1].dot(d) > .25 and (best is None or h[3] < best[1]): best = (h[0], h[3])
                if best is None:
                    h = t.find_nearest(a, mx * .6)
                    if h[0] is not None and h[1].dot(d) > .1: best = (h[0], 0)
                if best: p[i] = best[0]
        out["BT"].append(idx[fi // len(B)]); out["BB"].append(B[fi % len(B)]); out["V"].append(p); out["N0"].append(nn); out["F"].append(inv[:, tr].reshape(-1, 3) + n); out["UV"].append(U[:, tr].reshape(-1, 3, 2)); out["T"].append(np.repeat(idx, len(tr))); n += len(p); log("studyjna", nm, len(idx) * len(tr))
    return {k: np.concatenate(v) for k, v in out.items()}


# =================================================================== 9. tekstury: każdy teksel ma położenie, normalną i część
def rastruj(UV, R):
    """UV: T x 3 x 2 -> (indeksy tekseli, numer trójkąta, współrzędne barycentryczne)."""
    p = UV * R - .5; lo = np.floor(p.min(1)).astype(int); hi = np.ceil(p.max(1)).astype(int); w, h = (hi - lo + 1).T; out = np.full(R * R, -1, np.int32); B = np.zeros((R * R, 3), np.float32); kl = w * h; o = np.argsort(kl); i = 0
    while i < len(o):
        j = min(len(o), i + max(1, int(6e6 // max(kl[o[min(i + 1000, len(o) - 1)]], 1)))); ii = o[i:j]; k = kl[ii]; cs = np.cumsum(k)
        if cs[-1] > 3e7: j = i + max(1, int(np.searchsorted(cs, 3e7))); ii = o[i:j]; k = kl[ii]; cs = np.cumsum(k)
        t = np.repeat(ii, k); r = np.arange(cs[-1]) - np.repeat(cs - k, k); x = lo[t, 0] + r % w[t]; y = lo[t, 1] + r // w[t]; a, b, c = p[t, 0], p[t, 1], p[t, 2]
        den = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); den = np.where(np.abs(den) < 1e-12, 1e-12, den); u = ((x - a[:, 0]) * (c[:, 1] - a[:, 1]) - (y - a[:, 1]) * (c[:, 0] - a[:, 0])) / den; v = ((b[:, 0] - a[:, 0]) * (y - a[:, 1]) - (b[:, 1] - a[:, 1]) * (x - a[:, 0])) / den
        e = -1e-3; ok = (u >= e) & (v >= e) & (u + v <= 1 - e) & (x >= 0) & (y >= 0) & (x < R) & (y < R); q = y[ok] * R + x[ok]; out[q] = t[ok]; B[q] = np.stack([1 - u - v, u, v], 1)[ok]; i = j
    idx = np.nonzero(out >= 0)[0]; return idx, out[idx], B[idx]


BAZA = {k: np.array(v) / 255. for k, v in {"glowa": (176, 128, 108), "czapka": (40, 40, 42), "szalik": (98, 86, 76), "kolnierz": (104, 92, 78), "kurtka": (52, 58, 76), "spodnie": (56, 54, 52), "but": (74, 60, 50), "rek": (56, 56, 58), "wasy": (124, 106, 86)}.items()}


def material_czesci(nm, P, N, F):
    """Wysokość mikrorzeźby [cm], kolor sRGB 0..1 (bez światła) i szorstkość w punktach P."""
    gr = "kurtka" if nm == "klapy" else GRUPA.get(nm, nm); n = len(P); P = P.astype(np.float32); x, y, z = P.T; h = np.zeros(n, np.float32); M = np.stack([np.abs(x), y, z], 1)
    if nm == "oczy": return oko_material(P)
    cf, w = kolor_foto(F, P, N, gr, 4. if gr == "glowa" else 3.); w = np.clip(w * 2.2, 0, 1)[:, None]; col = BAZA_F[gr] * (1 - w) + cf * w; ro = np.full(n, .8, np.float32)
    if gr == "kurtka":
        sza = col.mean(1, keepdims=True); col = np.clip(sza + (col - sza) * 1.9 + sza * np.array((-.12, -.01, .12)), 0, 1) * .64
        r = na_rekawie(P) if nm == "kurtka" else np.zeros(n); brud = szum(P, 9, 3); drobny = szum(P, .5, 2); col = col * (1 + .05 * szum(P, 2.2, 3) + .03 * drobny)[:, None]
        b = (np.clip(brud - .25, 0, 1) * 1.3 * (1 - w[:, 0] * .7))[:, None]; col = col * (1 - b * .5) + np.array((96, 88, 66)) / 255 * b * .5
        ro = .62 + .16 * sm(brud, -.3, .6) + .04 * drobny; h += .006 * drobny + .035 * szum(P * (1, 1, .5), 1.6, 2)
        fr = (N[:, 1] > .1) & (r < .5) if nm == "kurtka" else np.ones(n, bool); p = px_przod(P[fr]); q = np.zeros(fr.sum(), np.float32); ciem = np.zeros_like(q); met = np.zeros_like(q); sr_ = np.zeros_like(q)
        def linia(pts, zamk=False, **k):
            nonlocal q, ciem
            D, T = odl_lam(p, pts, zamk); m = D < 9; q[m] += szew(D[m] * SK, T[m] * SK, **k); ciem[m] = np.maximum(ciem[m], np.maximum(.5 * np.exp(-(D[m] * SK / .14) ** 2), .38 * np.exp(-((D[m] * SK - .45) / .07) ** 2) * (np.abs((T[m] * SK / .42) % 1 - .5) < .33)))
        if nm == "kurtka":
            for pts in PRZOD["karczek"]: linia(pts, ilosc=1)
            for pts in PRZOD["pacha"]: linia(pts, ilosc=1)
            linia([(436, 317), (434, 420), (434, 534), (436, 640)], ilosc=1); linia([(404, 345), (400, 420), (402, 534), (403, 640)], ilosc=1)
            for pts in PRZOD["kieszen"]: linia(pts, ilosc=1)
            for pts in PRZOD["piers"]: linia(pts, zamk=True, ilosc=1)
            for y0 in (459, 469): linia([(294, y0), (398, y0 + 1)]); linia([(437, y0 + 1), (541, y0)])
            linia([(293, 612.5), (403, 613), (436, 613), (542, 612.5)], ilosc=1)
            for pts in PRZOD["zamek"]:
                D, T = odl_lam(p, pts); D *= SK; T *= SK; m = np.exp(-(D / .22) ** 4); zb = (np.abs((T / .3) % 1 - .5) < .3); q += m * (.05 + .07 * zb); met = np.maximum(met, m * (.45 + .55 * zb)); ciem = np.maximum(ciem, .5 * np.exp(-((D - .5) / .2) ** 2))
            sw = np.maximum(np.abs(p[:, 0] - 414) / 2.1, np.abs(p[:, 1] - 322) / 6.); m = sm(sw, 1.05, .85); q += .16 * m; met = np.maximum(met, m); sr_ = np.maximum(sr_, m)
        else:
            for pts in PRZOD["klapa"] + [PRZOD["klapka"]]:
                D, T = odl_lam(p, pts, True); D *= SK; T *= SK; m = (D < 1.4) & (N[fr, 1] > .3); q[m] += -.03 * np.exp(-((D[m] - .55) / .06) ** 2) * (np.abs((T[m] / .42) % 1 - .5) < .33) - .03 * np.exp(-((D[m] - .8) / .15) ** 2)
        for c in PRZOD["napy"]:
            D = np.hypot(p[:, 0] - c[0], p[:, 1] - c[1]) * SK; m = sm(D, .70, .60) * (N[fr, 1] > .25); q += m * (.13 * np.sqrt(np.clip(1 - (D / .74) ** 2, 0, 1)) + .05 * np.exp(-((D - .52) / .07) ** 2) - .06 * sm(D, .34, .2)); met = np.maximum(met, m); ciem = np.maximum(ciem, .5 * np.exp(-((D - .82) / .14) ** 2))
        h[fr] += q; ct = col[fr] * (1 - ciem)[:, None]; mk = np.array((92, 82, 68)) / 255 * (1 - sr_[:, None]) + np.array((168, 164, 154)) / 255 * sr_[:, None]; col[fr] = ct * (1 - met[:, None]) + mk * met[:, None]; ro[fr] = ro[fr] * (1 - met) + .32 * met
        if nm == "kurtka":
            ty = (N[:, 1] < -.1) & (r < .5); p = px_tyl(P[ty]); q = np.zeros(ty.sum(), np.float32); ciem = np.zeros_like(q)
            for pts in TYL["karczek"] + TYL["pacha"]: linia(pts, ilosc=1)
            linia(TYL["srodek"][0], ilosc=0, gl=.02)
            for y0 in (459, 470): linia([(1462, y0), (1707, y0)])
            linia([(1460, 613.5), (1708, 613.5)]); h[ty] += q; col[ty] *= (1 - ciem)[:, None]
            t = (np.abs(x) - MANK[0]) * MANK_D[0] + (y - MANK[1]) * MANK_D[1] + (z - MANK[2]) * MANK_D[2]; m = r > .5; k = np.arctan2(y - 2, z - 104) * 6.5; h[m] += szew(np.abs(t[m] + 2.5), k[m], ilosc=1); col[m] *= (1 - .4 * np.exp(-((t[m] + 2.5) / .14) ** 2))[:, None]
            pas = (1 - r) * np.exp(-((z - zp(464)) / 1.3) ** 4) * (np.abs(x + .3) > 3.6); h += pas * .06 * np.sin(np.arctan2(x, y + 1) * 60 + 2 * szum(P, 3))
        gr_ = sm(h, .03, .12) * .08; col = col * (1 + gr_)[:, None]
    elif gr == "spodnie":
        zz = zp(SP_PY)[::-1]; cx = np.interp(z, zz, ((xp(SP_ZE) + xp(SP_WE)) / 2)[::-1]); cy = np.interp(z, zz, yb((SP_T + SP_P) / 2)[::-1]); a = np.arctan2(y - cy, np.abs(x) - cx); s = a * 23.2; pr = np.abs(np.cos(np.pi * s / 1.)) ; pr = np.abs(np.cos(a * 66 + .25 * szum(P, 7)))
        sza = col.mean(1, keepdims=True); col = (sza + (col - sza) * .9) * np.array((1.05, 1.01, .97)) * .98; zuz = sm(szum(P, 7, 3) + .5 * sm(np.abs(z - 48), 14, 0) * (y > cy), .1, .8); h += .055 * pr * (1 - .5 * zuz) + .008 * szum(P * (1, 1, .4), .5, 2); col = col * (.74 + .42 * pr * (1 - .35 * zuz) + .10 * zuz + .06 * szum(P, 3, 3))[:, None]; ro[:] = .92
        d = np.abs(a + .18) * 9; m = d < 1.2; h[m] += -.09 * np.exp(-(d[m] / .13) ** 2); col[m] *= (1 - .35 * np.exp(-(d[m] / .16) ** 2))[:, None]
        zb = zp(978) - .42 * np.clip(-y + 1, -4, 9) + 2.6; d = np.abs(z - zb); m = d < 1; h[m] += szew(d[m], s[m] * .36, gl=.04, ilosc=0); col[m] *= (1 - .3 * np.exp(-(d[m] / .13) ** 2))[:, None]
    elif gr == "glowa":
        z = z - DG; M = np.stack([np.abs(x), y, z], 1); por = szum(P, .16, 2); lic = (z < 163.5) & (y > 1); h += (.010 * por + .012 * szum(P * (1, 1, 2.2), .55, 2)) * lic; plam = szum(P, 1.3, 2); col = col * (1 + .025 * por + .035 * plam)[:, None]; ro = .52 + .08 * por
        zar = np.exp(-(((np.abs(x)) / 4.6) ** 2 + ((z - 149.5) / 3.6) ** 2) ** 2) * (y > 7); st = sm(szum(P, .11), .25, .7) * zar; col = col * (1 - .20 * st)[:, None]
        rz, _ = rzezba_foto(F, P, N, "glowa"); us = np.exp(-(((np.abs(x) - OKO[0]) / 1.8) ** 2 + ((z - OKO[2]) / .7) ** 2) ** 2); h += np.clip(rz, -.35, .35) * .16 * (1 - us)
        wl = (cz_lok(P)[:, 2] > -7.2) & (y < 3.) | ((y > 3) & (y < 8.0) & (z > 157.0) & (np.abs(x) > 6.2)); wl &= f_ucho(M) > .15; hs = szum(P * (1.5, 1.5, .18), .22, 2); k = wl * 1.; sm_ = sm(szum(P, 1.2), -.7, .2); k = k * sm_; col = col * (1 - .75 * k)[:, None] + (np.array((128, 120, 112)) / 255 * (1 + .45 * hs)[:, None]) * (.75 * k)[:, None]; h += .05 * hs * k; ro = ro + .15 * k
        usta = (y > 9) & (np.abs(z - usta_z(x)) < .16) & (np.abs(x) < 2.9); col[usta] *= .6; no = (y > 13.5) & (z < 154.9) & (z > 153.7) & (((np.abs(x) - .82) / .45) ** 2 + ((z - 154.25) / .5) ** 2 < 1) ; col[no] *= .7
        br = (w_brwiach(P) * (.62 + .25 * szum(P * (1.6, 1, .5), .16, 2)))[:, None]; col = col * (1 - br) + np.array((92, 74, 58)) / 255 * br; h += .05 * br[:, 0]
        ok_ = (y > 11) & (np.abs(M[:, 0] - OKO[0]) < 1.6) & (np.linalg.norm(M - OKO, axis=1) < OKO_R + .12); col[ok_] = col[ok_] * .4 + np.array((96, 56, 48)) / 255 * .5; ro[ok_] = .35
    elif gr == "czapka":
        q = cz_lok(P); a = np.arctan2(q[:, 0], q[:, 1] + .6); R_ = np.hypot(q[:, 0], q[:, 1] + .6); il = np.where(q[:, 2] > 7.5, 44, 88); pr = np.abs(np.cos(a * il + .3 * szum(P, 3))); gi = 1 - .5 * (q[:, 2] > 7.5); o = (.5 + .5 * np.sin(q[:, 2] / .30 * 2 * np.pi + np.sign(np.cos(a * il * 2)) * 1.2)); h += .085 * pr * gi + .02 * o + .012 * szum(P, .25, 2)
        col = col * .86 * (.66 + .5 * pr * gi + .1 * o + .10 * szum(P, .4, 2))[:, None]; kl = szum(P, .33); kl = sm(kl, .80, .9); col = col * (1 - kl * .6)[:, None] + np.array((150, 146, 136)) / 255 * (kl * .6)[:, None]; ro[:] = .95
        for a0 in (0., np.pi): d = np.abs(np.angle(np.exp(1j * (a - a0)))) * R_; m = (d < .5) & (q[:, 2] > 3); h[m] -= .10 * np.exp(-(d[m] / .12) ** 2)
    elif gr == "szalik":
        t = P @ np.array((.62, .25, .74), np.float32); u = P @ np.array((.75, .1, -.65), np.float32); tk = np.sin((t + u * .5) / .30 * np.pi) * .5 + np.sin((t - u * .5) / .30 * np.pi) * .5; mel = szum(P, .22, 2); h += .022 * tk + .02 * mel; col = col * (1 + .10 * tk + .32 * mel)[:, None]; ro[:] = .95
    elif gr == "kolnierz":
        kie = szum(P * (1.4, 1.4, .5) + .8 * np.stack([szum(P, 2.5), szum(P + 9, 2.5), szum(P + 21, 2.5)], 1), .34, 3); h += .10 * kie; col = (col * .5 + np.array((108, 97, 82)) / 255 * .5) * (1 + .42 * kie + .15 * szum(P, 2.4, 2))[:, None]; ro[:] = .9
    elif gr == "rek":
        s = np.where(np.abs(N[:, 1]) < .75, y, P @ np.array((.62, 0, .78), np.float32)); t = P @ np.array((.70, .2, -.68), np.float32); sc = t < (57.9 * .70 + 6 * .2 - 102.2 * .68); an = np.arctan2(y - 5, (P @ np.array((.62, 0, .78), np.float32)) - (57 * .62 + 103 * .78)) if False else 0
        sg = (np.abs(x) * .77 - z * .64) - (57.9 * .77 - 102.7 * .64); s = np.where(np.abs(N[:, 1]) < .75, y, np.abs(x) * .62 + z * .78); pr = np.abs(np.cos(np.pi * s / .30)); o = np.abs(((sg / .26 + .35 * np.abs((s / .30) % 1 - .5) * 2) % 1) - .5) * 2; m = sm(sg, .9, .3)
        h += (.03 * pr + .022 * o) * (1 - m) + m * (.10 * np.abs(np.cos(np.pi * s / .62))) + .016 * szum(P, .22, 2); col = col * (.80 + .18 * pr + .10 * o + .16 * szum(P, .3, 2) - m * .22 * (1 - np.abs(np.cos(np.pi * s / .62))))[:, None]; ro[:] = .96; h += .07 * np.exp(-((sg - .85) / .35) ** 2)
    elif gr == "but":
        q = but_lok(M); u, v, t = q.T; gora = 3.35 + .35 * sm(v, 12, 19) + .75 * sm(v, 3, -7); pod = sm(t, gora + .12, gora - .02); sk = szum(P, .35, 3); zm = szum(P, 2.6, 3); g = np.array((44, 42, 40)) / 255
        prz = sm(zm + .5 * sm(v, 13, 17) * sm(t, 5, 8.5), .15, .8); sza = col.mean(1, keepdims=True); col = sza * np.array((1.15, .98, .83)) * .70 + col * .25; col = col * (1 + .09 * sk + .10 * zm)[:, None]; col = col * (1 - .45 * prz[:, None]) + np.array((122, 94, 70)) / 255 * .45 * prz[:, None]; ro = .56 + .22 * prz + .05 * sk; h += .014 * sk
        ob = (v - 9.4) * .9 + .16 * (t - 9) ** 2 * (t < 9); ob = np.maximum(ob, 1.45 - np.abs(u) - .05 * np.clip(9 - v, 0, 9)); hh = szew(np.abs(ob + .32), (v + t) * 1., gl=0, ilosc=0); st = np.exp(-((ob + .32) / .06) ** 2) * (np.abs((t / .36) % 1 - .5) < .33); h -= .025 * st; col = col * (1 - .3 * st)[:, None] + np.array((118, 92, 66)) / 255 * (.3 * st)[:, None]; kr = np.exp(-(ob / .12) ** 2) * (t > 4); col *= (1 - .45 * kr)[:, None]
        jez = (ob > .1) & (v < 9.5) & (t > 8); col[jez] *= .55
        for a, b in SZNUR:
            for e in (a, b):
                if abs(e[1] - 8.7) < .1 or abs(e[1] - 7.2) < .1:
                    d = np.linalg.norm(np.abs(q) * (1, 1, 1) - (abs(e[0]) + .15, e[1], e[2]), axis=1); m = sm(d, .42, .34); col = col * (1 - m)[:, None] + np.array((150, 138, 120)) / 255 * m[:, None]; ro = ro * (1 - m) + .3 * m
        ds = np.full(n, 9., np.float32)
        for a, b in SZNUR: ds = np.minimum(ds, lancuch(q.astype(np.float32), [a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + .15, (a[2] + b[2]) / 2 + .32), b], [.24, .27, .24], .1))
        m = sm(ds, .10, .03); col = col * (1 - m)[:, None] + np.array((40, 36, 34)) / 255 * m[:, None]; h += m * .03 * np.sin((u * 1.2 + v) * 22)
        gum = g * (1 + .10 * zm + .08 * sk)[:, None]; bl = sm(zm, .1, .8)[:, None] * .3; gum = gum * (1 - bl) + np.array((96, 86, 74)) / 255 * bl; col = col * (1 - pod)[:, None] + gum * pod[:, None]; ro = ro * (1 - pod) + .85 * pod
        ra = np.exp(-((t - gora + .28) / .20) ** 4) * (np.abs(but_obrys(q)) < .5); col = col * (1 - .7 * ra)[:, None] + np.array((112, 90, 64)) / 255 * (.7 * ra)[:, None]
    elif gr == "wasy":
        hs = szum(np.stack([x * 1.6 + np.sign(x) * (z - 153) * .9, y * .5, z * .22], 1), .16, 3); h += .10 * hs; col = col * (1 + .45 * hs)[:, None]; ro[:] = .7
    return h, np.clip(col, 0, 1), np.clip(ro, .1, 1)


def oko_material(P):
    s = np.sign(P[:, 0]); d = P - OKO_S * np.stack([s, 1 + 0 * s, 1 + 0 * s], 1); d = nrm(d); a = d[:, 0] + .02 * s; b = d[:, 2] + .005; r = np.hypot(a, b) * OKO_R; an = np.arctan2(b, a); q = np.stack([np.cos(an) * 6, np.sin(an) * 6, r * 1.2], 1)
    bia = np.array((158, 144, 132)) / 255 * (1 - .30 * sm(r, .55, 1.2))[:, None]; zyl = sm(szum(np.stack([a * 3, b * 9, 0 * a], 1), .5, 2), .35, .7); bia = bia * (1 - .25 * zyl[:, None]) + np.array((168, 96, 84)) / 255 * .25 * zyl[:, None]
    te = np.array((86, 74, 58)) / 255 * (1 + .4 * szum(q, .5, 2))[:, None]; te = te * (1 - .55 * sm(r, .40, .58))[:, None]; col = bia * sm(r, .57, .66)[:, None] + te * (1 - sm(r, .57, .66))[:, None]; col = col * sm(r, .19, .24)[:, None] + .02
    col *= (1 - .6 * sm(b, .08, .32))[:, None]          # cień górnej powieki
    bl = sm(np.hypot(a - .13, b - .13), .06, .04); col = col * (1 - bl)[:, None] + .92 * bl[:, None]; return np.zeros(len(P), np.float32), col, np.full(len(P), .12, np.float32)


BAZA_F = {}


def tekstury(L, S, F, R):
    """Obrazy R x R: kolor, szorstkość, normalne dla siatki lekkiej (całość) i dla studyjnej (sama mikrorzeźba)."""
    for gr in BAZA:                                      # kolor bazowy = średnia z fotografii bez światła
        c = [F[w]["kol"][gr][F[w]["mask"][gr]] for w in WIDOKI if gr in F[w]["kol"]]; BAZA_F[gr] = np.median(np.vstack(c), 0) if c else BAZA[gr]
    log("barwy bazowe", {k: tuple((v * 255).astype(int)) for k, v in BAZA_F.items()})
    NS = norm_wierz(S["V"], S["F"]); S["N"] = NS; idx, t, B = rastruj(S["UV"], R); f = S["F"][t]; pol = lambda A: np.einsum("nk,nkd->nd", B, A[f].astype(np.float32)).astype(np.float32)
    P, N, N0 = pol(S["V"]), nrm(pol(NS)), nrm(pol(S["N0"])); lt = S["T"][t]; pt = L["PT"][lt]; log("teksele", len(idx), "z", R * R)
    H, C, RO = np.zeros(len(idx), np.float32), np.zeros((len(idx), 3), np.float32), np.zeros(len(idx), np.float32)
    for ip, nm in enumerate(L["nazwy"]):
        m = np.nonzero(pt == ip)[0]
        for i in range(0, len(m), 1500000): q = m[i:i + 1500000]; H[q], C[q], RO[q] = material_czesci(nm, P[q], N[q], F)
    log("materialy policzone")
    # układ styczny z UV siatki lekkiej
    V, Fl, U = L["V"], L["F"], L["UV"]; e1, e2 = V[Fl[:, 1]] - V[Fl[:, 0]], V[Fl[:, 2]] - V[Fl[:, 0]]; d1, d2 = U[:, 1] - U[:, 0], U[:, 2] - U[:, 0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
    Tu, Tv = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / det, (e2 * d1[:, :1] - e1 * d2[:, :1]) / det; su, sv = np.linalg.norm(Tu, axis=1) / R, np.linalg.norm(Tv, axis=1) / R         # cm na teksel
    I = np.full(R * R, -1, np.int32); I[idx] = np.arange(len(idx)); isl = L["G"][lt]
    def poch(kr):
        a, b = I[np.minimum(idx + kr, R * R - 1)], I[np.maximum(idx - kr, 0)]; ka = (a >= 0) & (isl[np.maximum(a, 0)] == isl); kb = (b >= 0) & (isl[np.maximum(b, 0)] == isl); return (np.where(ka, H[a], H) - np.where(kb, H[b], H)) / np.maximum(ka.astype(np.float32) + kb, 1)
    gx, gy = -poch(1) / su[lt], -poch(R) / sv[lt]; lim = 1.6; gx, gy = np.clip(gx, -lim, lim), np.clip(gy, -lim, lim); mik = nrm(np.stack([gx, gy, np.ones_like(gx)], 1))
    T = nrm(Tu[lt] - N0 * (Tu[lt] * N0).sum(1, keepdims=True)); W = np.cross(N0, T); W *= np.sign((W * Tv[lt]).sum(1, keepdims=True)); mak = np.stack([(N * T).sum(1), (N * W).sum(1), np.maximum((N * N0).sum(1), .15)], 1); mak = nrm(mak); cal = nrm(np.stack([mak[:, 0] + mik[:, 0] / mik[:, 2] * mak[:, 2], mak[:, 1] + mik[:, 1] / mik[:, 2] * mak[:, 2], mak[:, 2]], 1))
    def obraz(A, tlo): im = np.empty((R * R, 3), np.float32); im[:] = tlo; im[idx] = A; m = I.reshape(R, R) >= 0; return margines(im.reshape(R, R, 3), m, 10)
    return dict(kolor=obraz(C, C.mean(0)), szorst=obraz(np.repeat(RO[:, None], 3, 1), .8), normalne=obraz(cal * .5 + .5, (.5, .5, 1)), mikro=obraz(mik * .5 + .5, (.5, .5, 1)))


def margines(im, m, n):
    for _ in range(n):
        b = ~m; s = np.zeros_like(im); c = np.zeros(m.shape, np.float32)
        for ax, d in ((0, 1), (0, -1), (1, 1), (1, -1)): mm = np.roll(m, d, ax); s += np.roll(im, d, ax) * mm[..., None]; c += mm
        g = b & (c > 0); im[g] = s[g] / c[g][:, None]; m = m | g
    return im


def do_obrazu(nazwa, A, dane, kat, jakosc=92, rozm=None):
    R = A.shape[0]
    if rozm and rozm < R: k = R // rozm; A = A.reshape(rozm, k, rozm, k, 3).mean((1, 3)); R = rozm
    im = bpy.data.images.new(nazwa + "_", R, R, is_data=dane); im.pixels.foreach_set(np.concatenate([A, np.ones((R, R, 1), np.float32)], 2).astype(np.float32).ravel()); im.file_format = "JPEG"; im.filepath_raw = os.path.join(kat, nazwa + ".jpg"); im.save(quality=jakosc); bpy.data.images.remove(im)
    j = bpy.data.images.load(os.path.join(kat, nazwa + ".jpg")); j.name = nazwa; j.colorspace_settings.name = "Non-Color" if dane else "sRGB"; return j


def mat_tekst(nazwa, kolor, normalne, szorst, orm=False):
    m = bpy.data.materials.new(nazwa); m.use_nodes = True; nt = m.node_tree; p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"); t = [nt.nodes.new("ShaderNodeTexImage") for _ in range(3)]; t[0].image, t[1].image, t[2].image = kolor, normalne, szorst
    nm = nt.nodes.new("ShaderNodeNormalMap"); sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t[0].outputs[0], p.inputs["Base Color"]); nt.links.new(t[1].outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], p.inputs["Normal"]); nt.links.new(t[2].outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], p.inputs["Roughness"]); p.inputs["Metallic"].default_value = 0
    if orm: nt.links.new(sp.outputs[2], p.inputs["Metallic"])
    return m


def siatka_uv(nazwa, V, F, UV, kol=None):
    o = obiekt(nazwa, V, F, True, kol); me = o.data; assert len(me.polygons) == len(F), nazwa; me.uv_layers.new(name="UVMap").data.foreach_set("uv", UV.astype(np.float32).ravel()); return o


# =================================================================== 10. włosy: futro kołnierza, wąsy, brwi, siwe włosy
def losuj(V, F, n, waga=None):
    """n losowych punktów na trójkątach (z wagą po środkach). Zwraca punkty i normalne."""
    a = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); p = np.linalg.norm(a, axis=1); nn = nrm(a)
    if waga is not None: p = p * waga(V[F].mean(1), nn)
    t = RNG.choice(len(F), n, p=p / p.sum()); r = RNG.random((n, 2)); r = np.where(r.sum(1, keepdims=True) > 1, 1 - r, r); P = V[F[t, 0]] + r[:, :1] * (V[F[t, 1]] - V[F[t, 0]]) + r[:, 1:] * (V[F[t, 2]] - V[F[t, 0]]); return P, nn[t]


def kier_futra(P, N):
    r = nrm(np.stack([P[:, 0], P[:, 1] - 1, 0 * P[:, 0]], 1)); d = r + (0, 0, -.35) + .8 * np.stack([szum(P + k * 13, 2.6) for k in range(3)], 1); return nrm(d - N * (d * N).sum(1, keepdims=True))


def kier_wasow(P, N): x = P[:, 0]; d = np.stack([np.sign(x) * (.05 + .30 * np.abs(x)), .10 + 0 * x, -1 + .06 * np.abs(x)], 1); return nrm(d - N * (d * N).sum(1, keepdims=True) * .7)
def kier_brwi(P, N): x = P[:, 0]; d = np.stack([np.sign(x), -.25 * np.abs(x) / 4, .34 - .16 * np.abs(x)], 1); return nrm(d - N * (d * N).sum(1, keepdims=True))
def kier_siwych(P, N): d = np.stack([0 * P[:, 0], -.35 + 0 * P[:, 0], -1 + 0 * P[:, 0]], 1); return nrm(d - N * (d * N).sum(1, keepdims=True))


def w_brwiach(P): x = np.abs(P[:, 0]); return (P[:, 1] > 9) * sm(np.abs(P[:, 2] - np.interp(x, [1.3, 3.2, 5.0, 6.2], [159.95, 160.50, 160.25, 159.15])), .78, .36) * sm(x, 1.1, 1.7) * sm(x, 6.4, 5.6)


def w_siwych(P):
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2] - DG; k = cz_lok(P)[:, 2]; kark = (y < 1.0) & (k > -8.2); bok = (y > 4.0) & (y < 7.4) & (x > 5.5) & (z > 156.6 + .35 * (y - 4)); M = np.stack([x, y, z], 1).astype(np.float32); return ((kark | bok) & (f_ucho(M) > .2)).astype(float)


def pasma(S, L, F):
    """Włosy studyjne: lista (nazwa, punkty n x k x 3 [cm], kolor sRGB, promień [cm])."""
    pt = L["PT"][S["T"]]; cz = lambda nm: S["F"][pt == L["nazwy"].index(nm)]; V = S["V"]; out = []
    def wlos(P, N, D, dl, unies, k=6, opad=.3, zawij=.12):
        t = np.linspace(0, 1, k)[None, :, None]; kr = RNG.normal(size=(len(P), 3)) * zawij; Q = P[:, None] + D[:, None] * (dl[:, None, None] * t) + N[:, None] * (dl[:, None, None] * unies[:, None, None] * t * (1 - .45 * t)) + kr[:, None] * dl[:, None, None] * t ** 2; Q[..., 2] -= (dl[:, None, None] * opad * t ** 2)[..., 0]; return Q
    P, N = losuj(V, cz("kolnierz"), 70000); D = kier_futra(P, N); kep = szum(P, .9, 2); c, w = kolor_foto(F, P, N, "kolnierz"); w = np.clip(w * 2.2, 0, 1)[:, None]; c = BAZA_F["kolnierz"] * (1 - w) + c * w
    c = (c * .6 + np.array((74, 67, 58)) / 255 * .4) * (1.75 + .8 * kep + .3 * RNG.normal(size=len(P)))[:, None]; out.append(("Futro", wlos(P, nrm(N), D, (.95 + .3 * kep) * RNG.uniform(.7, 1.15, len(P)), .75 + .3 * kep, opad=.1), c, .011))
    P, N = losuj(V, cz("wasy"), 5200); D = kier_wasow(P, N); c = np.array((150, 128, 102)) / 255 * (1 + .30 * szum(P * (1, 1, .3), .5) + .22 * RNG.normal(size=len(P)))[:, None]; siwy = RNG.random(len(P)) < .22; c[siwy] = np.array((176, 166, 150)) / 255
    out.append(("Wasy", wlos(P - N * .15, N, D, RNG.uniform(.55, 1.05, len(P)), np.full(len(P), .24), opad=.12, zawij=.12), c, .010))
    P, N = losuj(V, cz("glowa"), 1300, lambda C, n: w_brwiach(C)); D = kier_brwi(P, N); c = np.array((132, 112, 92)) / 255 * (1 + .3 * RNG.normal(size=len(P)))[:, None]; out.append(("Brwi", wlos(P, N, D, RNG.uniform(.5, 1.0, len(P)), np.full(len(P), .35), opad=.1), c, .008))
    P, N = losuj(V, cz("glowa"), 5000, lambda C, n: w_siwych(C)); D = kier_siwych(P, N); c = np.array((138, 132, 124)) / 255 * (1 + .28 * RNG.normal(size=len(P)) + .3 * szum(P * (1, 1, .3), .6))[:, None]; out.append(("Siwe", wlos(P, N, D, RNG.uniform(1.0, 2.0, len(P)), np.full(len(P), .22), opad=.15), c, .009))
    return out


def dodaj_wlosy(nazwa, Q, kol_, r):
    n, k = Q.shape[:2]; hc = bpy.data.hair_curves.new(nazwa); hc.add_curves([k] * n); hc.attributes["position"].data.foreach_set("vector", (Q * CM).astype(np.float32).ravel()); a = hc.attributes.get("radius") or hc.attributes.new("radius", "FLOAT", "POINT"); a.data.foreach_set("value", np.tile(r * CM * (1 - .75 * np.linspace(0, 1, k) ** 1.5), n).astype(np.float32))
    c = hc.attributes.new("kolor", "FLOAT_COLOR", "CURVE"); c.data.foreach_set("color", np.c_[lin(np.clip(kol_, .02, .95) * 255), np.ones(n)].astype(np.float32).ravel()); o = bpy.data.objects.new(nazwa, hc); bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.new(nazwa); m.use_nodes = True; nt = m.node_tree; p = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED"); at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "kolor"; nt.links.new(at.outputs[0], p.inputs["Base Color"]); p.inputs["Roughness"].default_value = .6; p.inputs["Specular IOR Level"].default_value = .25; hc.materials.append(m); return o


# =================================================================== 11. szkielet i wagi
def _obie(n, rodz, p, wl=True): return [(f"{n}_{s}", (f"{rodz}_{s}" if wl else rodz), (k * p[0], p[1], p[2])) for s, k in (("l", -1), ("p", 1))]


KOSCI = [("miednica", None, (0, -2, 93)), ("kreg1", "miednica", (0, -2.5, 101)), ("kreg2", "kreg1", (0, -3, 113)), ("klatka", "kreg2", (0, -3.5, 125)), ("szyja", "klatka", (0, -.5, 145.5)), ("glowa", "szyja", (0, 1.5, 152.0)), ("zuchwa", "glowa", (0, 4.6, 153.6))] \
    + _obie("bark", "klatka", (4.0, -2.5, 141.5), False) + _obie("ramie", "bark", (18.6, -4.5, 136.6)) + _obie("przedramie", "ramie", (40.4, -3.4, 115.2)) + _obie("dlon", "przedramie", (57.4, 5.4, 103.2)) \
    + _obie("palce1", "dlon", (63.0, 9.3, 98.4)) + _obie("palce2", "palce1", (65.9, 9.5, 94.3)) + _obie("kciuk1", "dlon", (58.3, 9.3, 100.9)) + _obie("kciuk2", "kciuk1", (58.6, 13.4, 97.0)) \
    + _obie("udo", "miednica", (10.2, -1.5, 90), False) + _obie("podudzie", "udo", (12.0, -1.0, 49)) + _obie("stopa", "podudzie", (12.6, -3.5, 10.5)) + _obie("palce_stopy", "stopa", tuple(but_swiat(np.array([[.1, 9.3, 3.2]]))[0]))
BI = {b[0]: i for i, b in enumerate(KOSCI)}; STAW = {b[0]: np.array(b[2], float) for b in KOSCI}


def wagi(nm, V):
    """Wagi kości [n x liczba kości] w pozycji spoczynkowej - funkcje położenia, potem wygładzane po siatce."""
    x, y, z = V.T; ax = np.abs(x); W = np.zeros((len(V), len(KOSCI))); P = x >= 0; a1 = lambda n: (BI[n + "_p"], BI[n + "_l"])
    def dod(n, w):
        if n in BI: W[:, BI[n]] += w
        else: p, l = a1(n); W[:, p] += w * P; W[:, l] += w * ~P
    if nm in ("kurtka",):
        d = nrm(STAW["przedramie_p"] - STAW["ramie_p"]); M = np.stack([ax, y, z], 1); u = (M - STAW["ramie_p"]) @ d; xb = np.interp(z, [100, 108, 113, 116, 121, 127, 133, 139, 145], [31, 28, 24.2, 23.0, 21.6, 19.6, 18.0, 17.0, 16.0]); sz = np.interp(z, [116, 121, 127, 135], [1.3, 2.2, 3.6, 5.0])
        r = sm(ax - xb, -sz, sz); ue = np.linalg.norm(STAW["przedramie_p"] - STAW["ramie_p"]); lok = sm(u, ue - 5.5, ue + 5.0); dod("ramie", r * (1 - lok)); dod("przedramie", r * lok); t = 1 - r
        b = .75 * sm(ax, 3, 15) * sm(z, 122, 137); dod("bark", t * b); t = t * (1 - b)
        nog = sm(z, 97, 78) * (.55 + .40 * sm(y, -9, 3)); lp = sm(x, -6, 6); W[:, BI["udo_p"]] += t * nog * lp; W[:, BI["udo_l"]] += t * nog * (1 - lp); t = t * (1 - nog)
        k1, k2, k3 = sm(z, 94, 105), sm(z, 105, 117), sm(z, 117, 129); W[:, BI["miednica"]] += t * (1 - k1); W[:, BI["kreg1"]] += t * k1 * (1 - k2); W[:, BI["kreg2"]] += t * k2 * (1 - k3); W[:, BI["klatka"]] += t * k3
    elif nm == "spodnie":
        g = sm(z, 98, 81); lp = sm(x, -np.interp(z, [66, 72, 90], [.6, 3, 7]), np.interp(z, [66, 72, 90], [.6, 3, 7])); k = sm(z, 55.5, 42.5); W[:, BI["miednica"]] = 1 - g; W[:, BI["udo_p"]] = g * lp * (1 - k); W[:, BI["udo_l"]] = g * (1 - lp) * (1 - k); W[:, BI["podudzie_p"]] = g * lp * k; W[:, BI["podudzie_l"]] = g * (1 - lp) * k
    elif nm.startswith("but"): q = but_lok(np.stack([ax, y, z], 1)); g = sm(z, 9.5, 14.5); p = sm(q[:, 1], 6.8, 11.2) * (1 - g); dod("podudzie", g); dod("palce_stopy", p); dod("stopa", 1 - g - p)
    elif nm.startswith("rek"):
        M = np.stack([ax + .25, y, z - .55], 1).astype(np.float32); d = nrm(NADG - NADG0); t = sm((M - STAW["dlon_p"]) @ d, -2.0, 2.2); df = np.min([lancuch(M, [m, s, k], [r, r, r]) for m, s, k, r in PALCE], 0); dk = lancuch(M, KCIUK, [1.9, 1.6, 1.4]); kc = sm(df - dk, -.5, .9) * sm((M - KCIUK[0]) @ nrm(np.subtract(KCIUK[1], KCIUK[0])), -.3, 2.2)
        k2 = sm((M - KCIUK[1]) @ nrm(np.subtract(KCIUK[2], KCIUK[1])), -1.0, 1.0); f1 = sm((M - STAW["palce1_p"]) @ nrm(STAW["palce2_p"] - STAW["palce1_p"]), -1.3, 1.1) * (1 - kc); f2 = sm((M - STAW["palce2_p"]) @ nrm(np.array([.18, 0, -1])), -1.0, 1.0) * f1
        dod("przedramie", 1 - t); dod("kciuk1", t * kc * (1 - k2)); dod("kciuk2", t * kc * k2); dod("palce1", t * (f1 - f2)); dod("palce2", t * f2); dod("dlon", t * (1 - kc - f1 * 1.))
    elif nm == "glowa":
        k = sm(z - (144.0 + .6 * (4 - y)), -.5, 4.0); zl = z - DG; lin_ = np.interp(y, [4, 13], [154.6, 151.85]); sz = np.where((ax < 3.0) & (y > 12.8), .05, np.interp(ax, [0, 2.9, 4.2], [.6, .6, 1.6])); lin_ = np.where((ax < 3.2) & (y > 12.8), usta_z(np.minimum(ax, 2.9)), lin_)
        j = sm(lin_ - zl, -sz, sz) * sm(y, 4.0, 9.0) * k; W[:, BI["zuchwa"]] = j; W[:, BI["glowa"]] = k - j; d = sm(z, 144, 139); W[:, BI["szyja"]] = (1 - k) * (1 - d); W[:, BI["klatka"]] = (1 - k) * d
    elif nm == "szalik": g = .75 * sm(z, 139, 151); W[:, BI["szyja"]] = g; W[:, BI["klatka"]] = 1 - g
    elif nm == "kolnierz": g = .18 * sm(ax, 14, 4); b = .30 * sm(ax, 7, 16); W[:, BI["szyja"]] = g; dod("bark", b); W[:, BI["klatka"]] += 1 - g - b
    else: W[:, BI["glowa"]] = 1
    W = np.clip(W, 0, 1); return W / W.sum(1, keepdims=True)


def wagi_lekkiej(L):
    V, F, PT = L["V"], L["F"], L["PT"]; W = np.zeros((len(V), len(KOSCI)))
    for ip, nm in enumerate(L["nazwy"]):
        f = F[PT == ip]; u = np.unique(f)
        if nm == "klapy":
            k = np.unique(F[PT == L["nazwy"].index("kurtka")]); d = ((V[u][:, None] - V[k][None]) ** 2).sum(2); o = np.argsort(d, 1)[:, :4]; w = 1 / (np.take_along_axis(d, o, 1) + .5); W[u] = (W[k][o] * w[..., None]).sum(1) / w.sum(1, keepdims=True); continue
        W[u] = wagi(nm, V[u]); it = {"kurtka": 4, "spodnie": 2}.get(nm, 0); e = np.vstack([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]); e = np.vstack([e, e[:, ::-1]])
        for _ in range(it): S = np.zeros_like(W); c = np.zeros(len(V)); np.add.at(S, e[:, 0], W[e[:, 1]]); np.add.at(c, e[:, 0], 1); W[u] = .5 * W[u] + .5 * S[u] / c[u][:, None]
    return W


def cztery(W):
    o = np.argsort(-W, 1)[:, :4]; w = np.take_along_axis(W, o, 1); w[w < .015] = 0; w /= np.maximum(w.sum(1, keepdims=True), 1e-9); R = np.zeros_like(W); np.put_along_axis(R, o, w, 1); return R


def szkielet(nazwa, kol=None):
    """Kości skierowane pionowo w górę: w GLB każdy staw ma obrót spoczynkowy 0, a osie są osiami świata."""
    a = bpy.data.armatures.new(nazwa); o = bpy.data.objects.new(nazwa, a); (kol or bpy.context.scene.collection).objects.link(o); bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o; bpy.ops.object.mode_set(mode="EDIT")
    for n, r, p in KOSCI:
        e = a.edit_bones.new(n); e.head = Vector(p) * CM; e.tail = e.head + Vector((0, 0, .05)); e.roll = 0
        if r: e.parent = a.edit_bones[r]
    bpy.ops.object.mode_set(mode="OBJECT"); o.show_in_front = True; return o


def zwiaz(o, W, arm):
    for k, (n, _, _) in enumerate(KOSCI):
        ii = np.nonzero(W[:, k] > 0)[0]
        if not len(ii): continue
        g = o.vertex_groups.new(name=n); w = np.round(W[ii, k], 3)
        for q in np.unique(w): g.add(ii[w == q].tolist(), float(q), "REPLACE")
    m = o.modifiers.new("Szkielet", "ARMATURE"); m.object = arm; o.parent = arm


# =================================================================== 12. karty włosów do wersji lekkiej
KAFLE = {"futro": [0, 1, 2, 3], "wasy": [4, 5], "siwe": [6], "brwi": [7]}      # atlas 4 x 2


def atlas_wlosow(kat, R=512):
    A = np.zeros((R, R, 4), np.float32); w, h = R // 4, R // 2; rg = np.random.default_rng(11)
    def kosmyk(k, n, kol_, roz, szer, dl, gr, zbieg, krot=.62):
        x0, y0 = (k % 4) * w, (k // 4) * h; T = np.zeros((h, w, 4), np.float32); T[..., :3] = np.array(kol_) / 255 * .8
        for i in range(n):
            a = rg.uniform(-1, 1); b = a * zbieg + rg.normal() * .10; L_ = dl * rg.uniform(krot, 1) * (1 - .30 * a * a); c = np.array(kol_) / 255 * (1 + roz * rg.normal()) * (.80 + .34 * i / n); t = np.linspace(0, 1, 420); px = w / 2 + w * .5 * szer * (a + (b - a) * t ** 1.4) + 2.0 * np.sin(t * 5 + i); py = t * L_ * (h - 6) + 1; g = gr * (1 - .7 * t ** 2)
            for dx in (-2, -1, 0, 1, 2):
                q = np.abs(dx) <= g; xi = np.clip((px + dx).astype(int), 1, w - 2)[q]; yi = np.clip(py.astype(int), 0, h - 3)[q]; T[yi, xi, :3] = c * (.80 + .28 * t[q])[:, None] * (1 - .12 * abs(dx)); T[yi, xi, 3] = 1
        A[y0:y0 + h, x0:x0 + w] = T
    for i, j in enumerate((.92, .98, 1.04, 1.10)): kosmyk(i, 105, np.array((116, 104, 88)) * j, .13, .86, .98, 1.25, .95, .35)
    for k in (4, 5): kosmyk(k, 100, (146, 124, 99), .20, .84, .97, 1.5, .80)
    kosmyk(6, 100, (134, 128, 120), .20, .84, .97, 1.4, .80); kosmyk(7, 60, (120, 100, 82), .20, .80, .95, 1.3, .7)
    im = bpy.data.images.new("pan_wlosy_", R, R, alpha=True); im.pixels.foreach_set(np.clip(A, 0, 1).ravel()); im.file_format = "PNG"; im.filepath_raw = os.path.join(kat, "pan_wlosy.png"); im.save(); bpy.data.images.remove(im); j = bpy.data.images.load(os.path.join(kat, "pan_wlosy.png")); j.name = "pan_wlosy"; return j


def karty(L):
    """Prostokąty z kosmykami: wierzchołki, trójkąty, UV, normalne (jak powierzchnia pod spodem), wagi."""
    V, F, PT = L["V"], L["F"], L["PT"]; cz = lambda nm: F[PT == L["nazwy"].index(nm)]; VV, FF, UU, NN, WW = [], [], [], [], []; n0 = 0
    def rozrzuc(nm, n, waga, od):                          # próbkowanie z odstępem (zachłannie)
        P, N = losuj(V, cz(nm), n * 14, waga); wyb = []
        for i in range(len(P)):
            if len(wyb) >= n: break
            if not wyb or np.min(((P[wyb] - P[i]) ** 2).sum(1)) > od * od: wyb.append(i)
        return P[wyb], N[wyb]
    def dodaj(nm, P, N, D, dl, sz, unies, kaf, seg, cof):
        nonlocal n0
        NL = L["N"]; u = np.unique(cz(nm)); m = len(P); o = np.argmin(((P[:, None] - V[u][None]) ** 2).sum(2), 1) if m * len(u) < 4e7 else None; NS = nrm(NL[u][o] * .7 + N * .3); S = nrm(np.cross(D, NS)); k = RNG.choice(KAFLE[kaf], m); W = wagi(nm, P); lus = RNG.random(m) < .5
        for i in range(m):
            for j in range(seg + 1):
                t = j / seg; c = P[i] + D[i] * dl[i] * (t - cof) + NS[i] * (-.12 + unies * dl[i] * t * (1.25 - .5 * t)); c = c + (0, 0, -.06 * dl[i] * t * t)
                for s in (-1, 1): VV.append(c + S[i] * s * sz / 2 * (1 - .12 * t)); u_ = ((s + 1) / 2 if not lus[i] else (1 - s) / 2) * .96 + .02; UU.append(((k[i] % 4 + u_) / 4, (k[i] // 4 + .01 + .97 * t) / 2)); NN.append(nrm(NS[i] + D[i] * .25 * t)); WW.append(W[i])
            for j in range(seg):
                a = n0 + 2 * j; FF.extend([(a, a + 1, a + 3), (a, a + 3, a + 2)])
            n0 += 2 * (seg + 1)
    zew = lambda C, n: (n[:, 2] + .7 * (n[:, 0] * C[:, 0] + n[:, 1] * C[:, 1]) / np.maximum(np.hypot(C[:, 0], C[:, 1]), 1) > -.15).astype(float)
    P, N = rozrzuc("kolnierz", 520, zew, 1.05); D = kier_futra(P, N); dodaj("kolnierz", P, N, D, RNG.uniform(1.8, 2.6, len(P)), 2.5, .30, "futro", 1, .25)
    P, N = rozrzuc("wasy", 74, lambda C, n: (n[:, 1] + .35 * np.abs(n[:, 0]) + .3 * n[:, 2] > -.05).astype(float), .42); D = kier_wasow(P, N); o = np.argsort(P[:, 2]); dodaj("wasy", P[o], N[o], D[o], RNG.uniform(.95, 1.35, len(P)), 1.15, .20, "wasy", 2, .3)
    # brwi są w teksturze (material_czesci): pojedyncze karty wystawały nad łukiem jako czarne kreski
    P, N = rozrzuc("glowa", 60, lambda C, n: w_siwych(C), .8); D = kier_siwych(P, N); dodaj("glowa", P, N, D, RNG.uniform(1.7, 2.4, len(P)), 1.7, .10, "siwe", 1, .3)
    VV, FF, NN, UU = np.array(VV), np.array(FF), np.array(NN), np.array(UU); fn = np.cross(VV[FF[:, 1]] - VV[FF[:, 0]], VV[FF[:, 2]] - VV[FF[:, 0]]); zle = (fn * NN[FF[:, 0]]).sum(1) < 0; FF[zle] = FF[zle][:, ::-1]; return VV, FF, UU[FF], NN, np.array(WW)


def eksport(L, T, kat, plik):
    kol_ = bpy.data.collections.new("Gra"); bpy.context.scene.collection.children.link(kol_); W = cztery(L["W"]); arm = szkielet("Szkielet", kol_)
    o = siatka_uv("Pan", L["V"], L["F"], L["UV"], kol_); o.data.normals_split_custom_set_from_vertices(L["N"].tolist()); m = mat_tekst("Pan", do_obrazu("pan_gra_kolor", T["kolor"], False, kat, 92, 2048), do_obrazu("pan_gra_normalne", T["normalne"], True, kat, 90, 2048), do_obrazu("pan_gra_szorst", T["szorst"] * np.array((0, 1, 0), np.float32) + np.array((1, 0, 0), np.float32), True, kat, 88, 1024), orm=True); m.use_backface_culling = True; o.data.materials.append(m); zwiaz(o, W, arm)
    v, f, u, n, w = karty(L); k = siatka_uv("Pan_wlosy", v, f, u, kol_); k.data.normals_split_custom_set_from_vertices(n.tolist()); a = atlas_wlosow(kat); m = bpy.data.materials.new("Pan_wlosy"); m.use_nodes = True; nt = m.node_tree; p = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED"); t = nt.nodes.new("ShaderNodeTexImage"); t.image = a
    nt.links.new(t.outputs[0], p.inputs["Base Color"]); g = nt.nodes.new("ShaderNodeMath"); g.operation = "GREATER_THAN"; g.inputs[1].default_value = .4; nt.links.new(t.outputs[1], g.inputs[0]); nt.links.new(g.outputs[0], p.inputs["Alpha"]); p.inputs["Roughness"].default_value = .85; p.inputs["Metallic"].default_value = 0; m.use_backface_culling = False; k.data.materials.append(m); zwiaz(k, cztery(w), arm)
    bpy.ops.object.select_all(action="DESELECT"); [q.select_set(True) for q in (arm, o, k)]; bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.gltf(filepath=plik, export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_animations=False, export_skins=True, export_influence_nb=4, export_all_influences=False, export_def_bones=False, export_rest_position_armature=True, export_vertex_color="NONE", export_image_format="AUTO", export_tangents=False, export_morph=False, export_cameras=False, export_lights=False, export_extras=False)
    log(f"GLB {os.path.getsize(plik) / 1e6:.2f} MB, trojkaty: Pan {len(L['F'])}, Pan_wlosy {len(f)}, razem {len(L['F']) + len(f)}, wierzcholki {len(L['V'])}, kosci {len(KOSCI)}"); return kol_, arm


# =================================================================== 13. pozy próbne i kontrola GLB
def obr(os_, st): return Matrix.Rotation(math.radians(st), 3, os_)


def pozy():
    """Obroty stawów w osiach świata Blendera (x w prawo postaci, y w przód, z w górę) i przesunięcie miednicy [cm]."""
    X, Y, Z = (lambda a: obr("X", a)), (lambda a: obr("Y", a)), (lambda a: obr("Z", a)); I = {}
    dol = lambda k=1.: {"bark_p": Y(5 * k), "bark_l": Y(-5 * k), "ramie_p": Y(38 * k), "ramie_l": Y(-38 * k)}
    def chod(f):                                           # f = +1: prawa noga z przodu
        a, b = ("p", "l") if f > 0 else ("l", "p"); s_ = 1 if a == "p" else -1; d = dol()
        d.update({f"udo_{a}": X(27), f"podudzie_{a}": X(-9), f"stopa_{a}": X(-6), f"udo_{b}": X(-20), f"podudzie_{b}": X(-12), f"stopa_{b}": X(4), f"palce_stopy_{b}": X(26), "kreg2": Z(5 * s_), "miednica": Z(-4 * s_)})
        d[f"ramie_{a}"] = X(-24) @ d[f"ramie_{a}"]; d[f"ramie_{b}"] = X(20) @ d[f"ramie_{b}"]; d[f"przedramie_{a}"] = X(12); d[f"przedramie_{b}"] = X(26); return d, (0, 0, -4.6)
    gr = dol(); gr.update({"bark_p": Y(-10), "ramie_p": Z(52) @ Y(-34), "palce1_p": Y(78), "palce2_p": Y(95), "glowa": X(-4), "zuchwa": X(-9), "kreg2": X(-4) @ Z(4), "przedramie_l": X(14)})
    d0 = nrm(STAW["dlon_p"] - STAW["przedramie_p"]); R = gr["bark_p"] @ gr["ramie_p"]; cel = R.inverted() @ Vector(nrm(np.array([.10, .30, 1.]))); gr["przedramie_p"] = Vector(d0).rotation_difference(cel).to_matrix()
    si = dol(.92); si.update({f"{k}_{q}": v for q in "pl" for k, v in (("udo", X(84)), ("podudzie", X(-86)), ("stopa", X(2)))}); si.update({"kreg1": X(-3), "kreg2": X(-5), "glowa": X(-3)})
    for q, s_ in (("p", 1), ("l", -1)): si[f"udo_{q}"] = Z(-5 * s_) @ si[f"udo_{q}"]; si[f"ramie_{q}"] = X(20) @ si[f"ramie_{q}"]; si[f"przedramie_{q}"] = Z(16 * s_) @ X(50); si[f"dlon_{q}"] = Matrix.Rotation(math.radians(-75 * s_), 3, Vector(d0 * (s_, 1, 1))); si[f"palce1_{q}"] = Y(18 * s_)
    return {"spoczynek": (I, (0, 0, 0)), "rece_w_dol": (dol(), (0, 0, 0)), "chod_1": chod(1), "chod_2": chod(-1), "grozenie": (gr, (0, 0, 0)), "siad": (si, (0, 0, -37.3))}


def ustaw(arm, poza):
    rot, dp = poza
    for b in arm.pose.bones:
        R = b.bone.matrix_local.to_3x3(); b.rotation_mode = "QUATERNION"; b.rotation_quaternion = (R.inverted() @ rot.get(b.name, Matrix.Identity(3)) @ R).to_quaternion(); b.location = R.inverted() @ (Vector(dp) * CM) if b.name == "miednica" else (0, 0, 0)


def wczytaj_px(plik): im = bpy.data.images.load(plik); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)
def zapisz_px(A, plik): h, w = A.shape[:2]; im = bpy.data.images.new("plansza", w, h); im.pixels.foreach_set(A.astype(np.float32).ravel()); im.filepath_raw = os.path.abspath(plik); im.file_format = "PNG"; im.save(); bpy.data.images.remove(im); log("zapis", plik)


def kontrola(glb, png):
    """Osobny proces: import GLB i plansza 2 x 6 (spoczynek z trzech stron, twarz, kołnierz, pozy)."""
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb); arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); sia = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in sia: o.hide_render = True
    P = np.vstack([np.array([v.co[:] for v in o.data.vertices]) for o in sia]); maks = max(sum(g.weight > 0 for g in v.groups) for o in sia for v in o.data.vertices)
    print("GLB trojkaty", {o.name: sum(len(p.vertices) - 2 for p in o.data.polygons) for o in sia}, "kosci", len(arm.data.bones), "maks. wag", maks, "min", P.min(0).round(3), "max", P.max(0).round(3)); studio(32); PZ = pozy(); T = tempfile.mkdtemp(prefix="pan_k_"); kafle = []
    lawka = obiekt("Lawka", *pudlo((-40, -26, 0), (40, 3, 44))); lawka.data.materials.append(mat_prosty("Lawka", (150, 140, 125))); lawka.hide_render = True
    K = dict(sk=((2.6, 4.6, 1.55), (0, 0, .90), 122), bok=((5.2, .4, 1.2), (0, 0, .90), 122), prz=((0, 5.3, 1.2), (0, 0, .90), 122), tyl=((-2.2, -4.7, 1.5), (0, 0, .90), 122), twarz=((.42, 1.5, 1.62), (0, .06, 1.55), 105), sie=((2.9, 3.9, 1.35), (0, .15, .62), 118), tyls=((3.6, -3.0, 1.35), (0, .1, .62), 118), gr=((1.5, 5.0, 1.45), (0, 0, .95), 116))
    for poza, k in (("spoczynek", "prz"), ("spoczynek", "bok"), ("spoczynek", "tyl"), ("spoczynek", "twarz"), ("grozenie", "gr"), ("grozenie", "tyl"), ("rece_w_dol", "sk"), ("rece_w_dol", "tyl"), ("chod_1", "sk"), ("chod_2", "bok"), ("siad", "sie"), ("siad", "tyls")):
        ustaw(arm, PZ[poza]); lawka.hide_render = poza != "siad"; loc, cel, og = K[k]; c = kam_cel("k", loc, cel, og, (640, 860)); p = os.path.join(T, "k.png"); render(c, p); kafle.append(wczytaj_px(p))
    zapisz_px(np.concatenate([np.concatenate(kafle[6:], 1), np.concatenate(kafle[:6], 1)], 0), png); shutil.rmtree(T, ignore_errors=True)


def pudlo(a, b): (x0, y0, z0), (x1, y1, z1) = a, b; return np.array([(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], float), np.array([(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)])


# =================================================================== 14. składanie
TMP = tempfile.mkdtemp(prefix="pan_")


def pamiec(nazwa, fn):
    """Pamięć podręczna etapów (tylko z opcją --pamiec KATALOG, przy pracy nad modelem)."""
    import pickle
    if not args.pamiec: return fn()
    p = os.path.join(args.pamiec, nazwa + ".pkl")
    if os.path.exists(p): return pickle.load(open(p, "rb"))
    w = fn(); os.makedirs(args.pamiec, exist_ok=True); pickle.dump(w, open(p, "wb")); return w


def przygotuj(R):
    H = pamiec("bryly", bryly); log("bryly gotowe"); F = pamiec("foto", lambda: fotografia(H)); log("fotografia")
    H["klapy"] = None
    for nm in list(H):
        if nm == "klapy": t = BVHTree.FromPolygons(H["kurtka"][0].tolist(), H["kurtka"][1].tolist()); H["klapy"] = klapy(t); continue
        V, Q = H[nm]; N = norm_wierz(V, Q); H[nm] = (V + N * np.asarray(faldy(nm, V, N, F))[:, None], Q)
    log("faldy"); L = lekka(H); S = studyjna(L, H); T = tekstury(L, S, F, R); log("tekstury"); return L, S, T, F


def zbuduj():
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.unit_settings.system = "METRIC"; sc.unit_settings.length_unit = "CENTIMETERS"; kat = TMP
    L, S, T, F = pamiec("calosc", lambda: przygotuj(args.tekstura)) if args.tekstura <= 2048 else przygotuj(args.tekstura); L["W"] = wagi_lekkiej(L); os.makedirs(args.out, exist_ok=True)
    glb = os.path.join(args.out, "pan_gra.glb"); gra = eksport(L, T, kat, glb)[0] if not args.bez_gry else None
    WS = np.einsum("nk,nkb->nb", S["BB"], L["W"][L["F"][S["BT"]]]); arm = szkielet("Szkielet_studio"); ob = siatka_uv("Pan_studio", S["V"], S["F"], S["UV"]); ob.data.materials.append(mat_tekst("Pan_studio", do_obrazu("pan_kolor", T["kolor"], False, kat, 94), do_obrazu("pan_mikro", T["mikro"], True, kat, 94), do_obrazu("pan_szorst", T["szorst"], True, kat, 88, 2048))); zwiaz(ob, cztery(WS), arm); log("studio zwiazane")
    for q in pasma(S, L, F):
        o = dodaj_wlosy(*q); b = "klatka" if q[0] == "Futro" else "glowa"; o.parent = arm; o.parent_type = "BONE"; o.parent_bone = b; pb = arm.data.bones[b]; o.matrix_parent_inverse = (arm.matrix_world @ pb.matrix_local @ Matrix.Translation((0, pb.length, 0))).inverted()
    if gra: bpy.context.view_layer.layer_collection.children["Gra"].exclude = True
    studio(64 if args.render else 40); return arm


KADRY = {"t_przod": ("przod", (320, 60, 520, 280)), "t_bok": ("bok", (900, 60, 1100, 280)), "b_przod": ("przod", (280, 900, 560, 1060)), "b_bok": ("bok", (900, 900, 1120, 1060)), "d_przod": ("przod", (20, 430, 150, 560)), "d_bok": ("bok", (970, 440, 1110, 590)), "k_przod": ("przod", (270, 220, 570, 650)), "k_tyl": ("tyl", (1440, 170, 1730, 650)), "k_bok": ("bok", (880, 220, 1130, 650)), "s_przod": ("przod", (280, 630, 560, 990)), "s_bok": ("bok", (900, 630, 1080, 990))}

if __name__ == "__main__" and args.kontrola: kontrola(*args.kontrola)
elif __name__ == "__main__":
    ARM = zbuduj(); sc = bpy.context.scene
    if args.probne:                                      # szybkie rendery porównawcze w kadrach referencji
        os.makedirs(args.probne, exist_ok=True); K = {w: kam_widok(w) for w in WIDOKI} | {n: kam_widok(*k) for n, k in KADRY.items()} | {"g_skos": kam_cel("g_skos", (.75, 1.55, 1.66), (0, .05, 1.575), 100, (200, 220)), "skos": kam_cel("skos", (2.2, 4.2, 1.6), (0, 0, .92), 62, (700, 900))}
        for n, k in K.items():
            if not args.kamera or any(n.startswith(q) for q in args.kamera.split(",")): render(k, os.path.join(os.path.abspath(args.probne), n + ".png"), 1 if n in WIDOKI or n == "skos" else 3)
        for k in K.values(): bpy.data.objects.remove(k)
    KAM = {"01_przod": kam_widok("przod"), "02_tyl": kam_widok("tyl"), "03_bok": kam_widok("bok", (740, 50, 1260, 1070)), "04_perspektywa": kam_cel("04_perspektywa", (2.3, 4.1, 1.62), (0, .02, .90), 70, (840, 1080)), "05_twarz": kam_cel("05_twarz", (.40, 1.72, 1.60), (0, .05, 1.555), 100, (900, 900))}
    sc.camera = KAM["04_perspektywa"]; sc.render.resolution_x, sc.render.resolution_y = 840, 1080
    if not args.bez_blend: bpy.context.preferences.filepaths.save_version = 0; bpy.ops.file.pack_all(); p = os.path.join(args.out, "pan.blend"); bpy.ops.wm.save_as_mainfile(filepath=p, compress=True, copy=True); log(f"BLEND {os.path.getsize(p) / 1e6:.1f} MB")
    if args.render:
        rd = os.path.join(args.out, "rendery"); os.makedirs(rd, exist_ok=True); sk = args.skala / 100
        for n, k in KAM.items():
            if not args.kamera or any(q in n for q in args.kamera.split(",")): render(k, os.path.join(rd, n + ".png"), sk * (1.8 if n[:2] in ("01", "02", "03") else 1.4))
        if not args.kamera or "06" in args.kamera:
            kaf = []
            for n in ("d_przod", "d_bok", "b_przod", "b_bok"):
                k = kam_widok(*KADRY[n]); render(k, os.path.join(TMP, "k.png"), 700 / k["res_y"]); kaf.append(wczytaj_px(os.path.join(TMP, "k.png")))
            g, d = np.concatenate(kaf[:2], 1), np.concatenate(kaf[2:], 1); w = max(g.shape[1], d.shape[1]); tl = np.array((*np.array((200, 199, 194)) / 255, 1)); u = lambda A: np.concatenate([np.tile(tl, (A.shape[0], (w - A.shape[1]) // 2, 1)), A, np.tile(tl, (A.shape[0], w - A.shape[1] - (w - A.shape[1]) // 2, 1))], 1); zapisz_px(np.concatenate([u(d), u(g)], 0), os.path.join(rd, "06_dlonie_i_buty.png"))
    log("KONIEC")
shutil.rmtree(TMP, ignore_errors=True)
