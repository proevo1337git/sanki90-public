# -*- coding: utf-8 -*-
"""
Bałwan z osiedla (trzy lepione kule, węgiel, marchewka, guziki, gałęzie) - Blender 5.x, tryb batch.

    blender -b --factory-startup --python buduj_balwana.py -- [opcje]

    --out KATALOG         gdzie zapisać wynik (domyślnie folder skryptu)
    --bez-blend           pomija balwan.blend
    --podglad KATALOG     zapisuje mapy pośrednie (wgłębienia, lód i brud odczytane ze zdjęcia, atlas)
    --kontrola GLB KAT    osobne uruchomienie: wczytuje GLB, sprawdza siatki i renderuje 01_porownanie, 02_noc, 03_twarz
    --ujecia A,B          przy --kontrola tylko wybrane: cztery, noc, twarz, zblizenia, kule
    --probki N            próbki renderu kontrolnego (domyślnie 96)

Układ (metry): y - do przodu (twarz), x - prawa strona bałwana, z - w górę, śnieg na z = 0.
W GLB daje to: y w górę, twarz w -z, lewa strona bałwana = -x.

Kolejność: obrys kul z czterech ujęć -> wgłębienia, lód i brud ze zdjęcia -> rzeźba (funkcja kierunku r(d)) ->
atlas liczony w numpy dla każdego teksela -> lekkie siatki -> balwan_gra.glb -> balwan.blend.
Kula to sześcian rozdęty do kuli: 6 kwadratowych płatów UV. Ten sam wzór r(d) liczy siatkę i teksturę, więc szwów nie ma.
"""
import bpy, sys, os, math, argparse, time, json, struct, tempfile, shutil
import numpy as np
from concurrent.futures import ThreadPoolExecutor

T0 = time.time(); TU = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--out", default=TU); ap.add_argument("--bez-blend", action="store_true"); ap.add_argument("--podglad", default="")
ap.add_argument("--kontrola", nargs=2, default=None); ap.add_argument("--ujecia", default="cztery,noc,twarz"); ap.add_argument("--probki", type=int, default=96)
args = ap.parse_args(argv); args.out = os.path.abspath(args.out)
ATLAS = 2048


def log(*a): print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)
def nrm(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def sm(x, a, b):
    t = np.clip((np.asarray(x) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def smin(a, b, k): h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25


def ab(x, e): return np.sqrt(x * x + e * e) - e        # wartość bezwzględna z zaokrąglonym dnem: miękkie bruzdy między grudkami


def rownolegle(fn, *A, n=150000):
    """Dzieli tablice punktów na kawałki i liczy je w wątkach (numpy zwalnia GIL)."""
    m = len(A[0])
    if m <= n: return fn(*A)
    with ThreadPoolExecutor(max(2, (os.cpu_count() or 4) // 2)) as ex: W = list(ex.map(lambda i: fn(*[a[i:i + n] for a in A]), range(0, m, n)))
    return {k: np.concatenate([w[k] for w in W]) for k in W[0]} if isinstance(W[0], dict) else np.concatenate(W)


# =================================================================== 1. szum gradientowy 3D
_g = np.random.default_rng(3).normal(size=(256, 3)); GRAD = (_g / np.linalg.norm(_g, axis=1, keepdims=True)).astype(np.float32)


def szum(P, f, z=0):
    """Szum Perlina, zakres ok. -0.7..0.7, f - częstość [1/m]."""
    Q = P * f + 1000.37 + z * 1.713; I = np.floor(Q); q = (Q - I).astype(np.float32); I = I.astype(np.int64); w = q * q * q * (q * (q * 6 - 15) + 10); s = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1):
                h = ((I[..., 0] + a) * 374761393 + (I[..., 1] + b) * 668265263 + (I[..., 2] + c) * 2147483647 + z * 974634777) & 0xffffffff
                h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff; g = GRAD[((h ^ (h >> 16)) >> 7) & 255]
                s = s + (g[..., 0] * (q[..., 0] - a) + g[..., 1] * (q[..., 1] - b) + g[..., 2] * (q[..., 2] - c)) * (w[..., 0] if a else 1 - w[..., 0]) * (w[..., 1] if b else 1 - w[..., 1]) * (w[..., 2] if c else 1 - w[..., 2])
    return s


def fbm(P, f, n, z=0, g=.5): return sum(szum(P, f * 2.03 ** i, z + i) * g ** i for i in range(n))


def grudy(P, f, z=0, gest=.5, ostr=.018):
    """Przyklejony śnieg: płaty o postrzępionej linii brzegowej, strome na skraju i wypukłe w środku. Wartości 0..1; f - liczba płatów na metr, gest - pokrycie, ostr - miękkość skraju."""
    x = szum(P, f * .72, z) + .46 * szum(P, f * 1.65, z + 101) + .26 * szum(P, f * 3.7, z + 102) + .15 * szum(P, f * 8.1, z + 103); w = np.maximum(x - (.5 - gest) * .75, 0); return np.minimum(w / np.sqrt(w + ostr) * 1.30, 1.1)


# =================================================================== 2. kamery odpowiadające czterem ujęciom referencji
SK, DYST, WYS, PPY = 529., 5., .75, 545.                 # piksele na metr przy osi bałwana, odległość i wysokość kamery, wiersz osi
WIDOKI = {"przod": ((0, DYST, WYS), (-1, 0, 0)), "tyl": ((0, -DYST, WYS), (1, 0, 0)), "lewo": ((-DYST, 0, WYS), (0, -1, 0)), "prawo": ((DYST, 0, WYS), (0, 1, 0))}
KOL = {"przod": 0, "tyl": 1, "lewo": 2, "prawo": 3}


def osie(w): r = np.array(WIDOKI[w][1], float); u = np.array([0, 0, 1.]); return np.array(WIDOKI[w][0], float), r, u, np.cross(u, r)


def rzut(w, P):
    """Punkt [m] -> piksel w kadrze ujęcia (kadr ma 500 px szerokości)."""
    o, r, u, f = osie(w); d = P - o; g = d @ f; return 250 + SK * DYST * (d @ r) / g, PPY - SK * DYST * (d @ u) / g


def promien(w, x, y): o, r, u, f = osie(w); return o, nrm(f + r * (x - 250) / (SK * DYST) + u * (PPY - y) / (SK * DYST))


# =================================================================== 3. obrys kul odczytany ze zdjęcia (wiersz: lewy-prawy brzeg w kadrze)
OBRYS = dict(
    przod="176:228-272 188:206-298 200:188-318 212:167-333 224:154-341 236:149-354 248:147-359 260:141-361 272:136-367 284:132-370 296:133-371 308:136-370 320:140-366 332:142-362 344:143-359 356:151-354 368:160-346 380:171-334 388:172-333 392:170-335 404:155-353 416:142-361 428:130-371 440:124-378 452:117-385 464:109-391 476:110-392 488:107-396 500:107-397 512:104-397 524:101-398 536:102-399 548:105-396 560:110-391 572:113-387 584:116-382 596:126-378 608:135-367 620:139-365 626:139-364 632:128-379 644:113-392 656:105-400 668:94-411 680:84-419 692:77-426 704:76-431 716:71-432 728:68-436 740:63-440 752:59-443 764:58-445 776:56-447 788:55-445 800:59-444 812:62-442 824:64-440 836:67-440 848:66-435 860:70-433 872:76-429 884:82-419 900:98-404 915:116-382 930:140-352 945:170-318",
    tyl="176:226-274 188:206-300 200:190-320 212:176-338 224:160-348 236:145-352 248:142-356 260:137-361 272:134-366 284:129-371 296:128-370 308:129-368 320:133-364 332:137-361 344:140-360 356:144-353 368:152-345 380:164-334 388:166-333 392:167-332 404:148-347 416:139-359 428:127-368 440:121-374 452:114-381 464:104-391 476:108-391 488:103-396 500:101-396 512:102-398 524:101-403 536:101-400 548:104-399 560:108-394 572:112-389 584:113-387 596:120-379 608:129-369 620:136-362 626:135-363 632:126-372 644:108-388 656:100-397 668:89-407 680:80-417 692:73-425 704:68-428 716:66-430 728:64-434 740:60-439 752:55-443 764:54-444 776:52-447 788:52-448 800:55-445 812:55-442 824:54-439 836:57-437 848:64-437 860:67-432 872:70-428 884:78-421 896:86-409 910:102-394 925:128-368 940:160-330",
    lewo="176:226-274 188:204-302 200:188-318 212:174-330 224:163-338 236:148-348 248:142-357 260:138-360 272:135-363 284:133-365 296:132-367 308:131-368 320:133-364 332:134-360 344:139-356 356:144-353 368:150-343 380:163-331 388:173-331 392:173-335 404:157-353 416:142-361 428:132-368 440:128-374 452:121-379 464:114-384 476:109-388 488:107-394 500:104-397 512:102-397 524:99-398 536:99-396 548:102-395 560:105-392 572:107-393 584:112-384 596:120-379 608:126-373 620:139-362 626:139-362 632:133-369 644:118-387 656:109-396 668:97-403 680:90-414 692:82-423 704:76-425 716:72-429 728:69-435 740:66-438 752:60-442 764:61-444 776:59-446 788:60-448 800:61-448 812:61-445 824:63-442 836:70-437 848:72-436 860:76-433 872:80-429 884:88-419 900:104-404 915:122-384 930:146-356 945:176-322",
    prawo="176:222-284 188:204-302 200:192-312 212:178-326 224:165-335 236:152-348 248:141-357 260:138-362 272:136-366 284:137-369 296:136-370 308:134-370 320:133-367 332:138-365 344:143-363 356:146-356 368:157-349 380:170-338 388:168-330 392:167-328 404:151-346 416:140-360 428:130-368 440:126-373 452:122-380 464:118-386 476:110-390 488:108-395 500:104-398 512:103-401 524:104-401 536:106-399 548:108-397 560:109-396 572:110-393 584:114-389 596:119-381 608:126-374 620:139-364 626:138-364 632:134-369 644:116-385 656:104-394 668:96-404 680:90-413 692:82-418 704:74-425 716:69-428 728:67-432 740:64-436 752:61-440 764:58-442 776:55-441 788:52-440 800:54-439 812:57-438 824:58-433 836:60-430 848:65-427 860:68-422 872:72-419 884:81-413 900:96-398 915:116-378 930:140-350 945:172-316")
Z_SRODEK, Z_GLOWA = .597, 1.047                           # wysokości spoin
KULE = {                                                  # c - wysokość środka, z - zakres wysokości z obrysu, bieg - bieguny schowane w sąsiedniej kuli,
                                                          # n - podział krawędzi płata, tr - trójkąty na płat, px - bok płata w atlasie, z0 - ziarno szumu
    "kula_dol": dict(c=.322, z=(-.004, Z_SRODEK), bieg=(-.040, .652), skala=.9950, n=30, tr=(1160, 1160, 1160, 1160, 510, 220), px=530, z0=100),
    "kula_srodek": dict(c=.800, z=(Z_SRODEK, Z_GLOWA), bieg=(.548, 1.086), skala=.9905, n=26, tr=(900, 900, 900, 900, 320, 320), px=410, z0=200),
    "glowa": dict(c=1.246, z=(Z_GLOWA, 1.45), bieg=(1.006, 1.450), skala=.9910, n=24, tr=(890, 890, 890, 890, 890, 300), px=352, z0=300)}


def profile():
    """Dla każdej kuli cztery tabele promienia r(wzniesienie): strony -x, +x, przód, tył; część gładka i reszta (guzy obrysu)."""
    O = {}
    for w, t in OBRYS.items(): O[w] = np.array([[float(q) for q in s.replace(":", "-").split("-")] for s in t.split()])
    m = lambda w, k: ((PPY - O[w][:, 0]) / SK + WYS, np.abs(O[w][:, k] - 250) / SK)
    strony = [(m("przod", 2), m("tyl", 1)), (m("przod", 1), m("tyl", 2)), (m("lewo", 1), m("prawo", 2)), (m("lewo", 2), m("prawo", 1))]; el = np.linspace(-90, 90, 361)
    for n, K in KULE.items():
        G, R = [], []
        for a, b in strony:
            z = a[0]; W = .65 * a[1] + .35 * np.interp(z[::-1], b[0][::-1], b[1][::-1])[::-1]; ok = (z >= K["z"][0] - 1e-6) & (z <= K["z"][1] + 1e-6)
            if n == "glowa": ok &= z < 1.435
            e = np.degrees(np.arctan2(z[ok] - K["c"], W[ok])); r = np.hypot(z[ok] - K["c"], W[ok]); o = np.argsort(e); e, r = e[o], r[o]
            e = np.concatenate([[-90, -84], e, [84, 90]]); r = np.concatenate([[K["c"] - K["bieg"][0]] * 2, r, [K["bieg"][1] - K["c"]] * 2]); t = np.interp(el, e, r)
            def gl(t, s): k = np.exp(-(np.arange(-80, 81) * .5 / s) ** 2 / 2); return np.convolve(np.pad(t, 80, mode="reflect"), k / k.sum(), "valid")
            G.append(gl(t, 5.5)); R.append(gl(t, 1.2) - G[-1])
        sr = np.mean([g[[0, -1]] for g in G], 0)
        for g in G: g[0], g[-1] = sr
        K["gladka"], K["reszta"], K["el"] = np.array(G), np.array(R), el


# =================================================================== 4. zdjęcie: wgłębienia, lód, brud
def gauss(A, s):
    """Rozmycie Gaussa przez FFT, z odbiciem brzegów."""
    p = int(3 * s) + 2; B = np.pad(A, p, mode="reflect"); h, w = B.shape; fy, fx = np.fft.fftfreq(h)[:, None], np.fft.rfftfreq(w)[None]
    return np.fft.irfft2(np.fft.rfft2(B) * np.exp(-2 * (math.pi * s) ** 2 * (fx * fx + fy * fy)), s=(h, w))[p:-p, p:-p].astype(np.float32)


# przedmioty zasłaniające śnieg: koła (x, y, r) i odcinki (r, punkty) w kadrach
ZASLONY = dict(
    przod=[(207, 244, 19), (297, 244, 20), (252, 282, 46), (197, 316, 14), (218, 331, 15), (244, 338, 16), (271, 339, 14), (293, 330, 13), (312, 317, 13), (252, 444, 20), (252, 506, 18), (253, 570, 20), (254, 685, 21), (252, 757, 18), (292, 724, 14), (240, 891, 17), (14, [(0, 392), (130, 468)]), (14, [(500, 400), (372, 468)])],
    tyl=[(14, [(0, 400), (120, 466)]), (14, [(500, 400), (380, 466)])],
    lewo=[(170, 246, 17), (165, 318, 26), (148, 338, 20), (133, 445, 20), (112, 504, 16), (114, 565, 18), (104, 675, 18), (95, 714, 13), (75, 738, 15), (80, 862, 13), (16, [(257, 482), (280, 408)]), (11, [(262, 430), (238, 372)]), (16, [(50, 300), (143, 283)])],
    prawo=[(328, 245, 17), (335, 318, 22), (352, 338, 20), (369, 444, 18), (390, 503, 16), (388, 565, 18), (398, 676, 18), (424, 705, 12), (425, 740, 16), (410, 869, 13), (16, [(238, 482), (204, 395)]), (11, [(232, 425), (234, 365)]), (9, [(204, 455), (245, 424)]), (16, [(455, 294), (358, 283)]), (366, 866, 30)])


def ref_px():
    im = bpy.data.images.load(os.path.join(TU, "referencja.png")); w, h = im.size; R = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(R); bpy.data.images.remove(im); return R.reshape(h, w, 4)[::-1, :, :3].copy()


def zdjecie():
    R = ref_px(); h = R.shape[0]; yy, xx = np.mgrid[0:h, 0:500].astype(np.float32); F = {}
    for v, k in KOL.items():
        A = R[:, k * 500:k * 500 + 500]; Z = np.zeros((h, 500), np.float32)
        for q in ZASLONY[v]:
            if len(q) == 3: Z = np.maximum(Z, 1 - sm(np.hypot(xx - q[0], yy - q[1]), q[2] - 2, q[2] + 2))
            else: r, ((x0, y0), (x1, y1)) = q; t = np.clip(((xx - x0) * (x1 - x0) + (yy - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2), 0, 1); Z = np.maximum(Z, 1 - sm(np.hypot(xx - x0 - t * (x1 - x0), yy - y0 - t * (y1 - y0)), r - 2, r + 2))
        Z = np.clip(gauss(Z, 3) * 2.2, 0, 1); W = 1 - Z; wyp = lambda B: B * W + Z * gauss(B * W, 9) / np.maximum(gauss(W, 9), 1e-3)
        L = wyp(A.mean(2)); C = wyp(A[..., 0] - A[..., 2]); tlo = gauss(L, 22); ciem = np.clip((tlo - L) / tlo, 0, 1); ciep = C + .022
        brud = np.clip(sm(ciem * .9 + ciep * 2.2, .085, .36) * sm(ciep, .008, .045) + .8 * sm(ciem, .30, .5), 0, 1); plama = gauss(brud, 2.2)
        w2 = 1 - np.clip(gauss(brud, 3.5) * 5, 0, 1); L2 = L * w2 + (1 - w2) * gauss(L * w2, 7) / np.maximum(gauss(w2, 7), 1e-3); tl = gauss(L2, 24); wgl, wgl0 = (np.clip((gauss(L2, s) - tl) / .022, -2.0, 1.6) for s in (4.0, 6.0)); cz = 1 - np.clip(gauss(brud, 9) * 14, 0, 1); wgl, wgl0 = wgl * cz, wgl0 * cz
        lod = sm((gauss(L2, 26) - gauss(L2, 3)) / tlo, .018, .060) * cz
        F[v] = np.stack([wgl * W, lod * W, brud * W, np.clip(plama * 2.4, 0, 1) * W, wgl0 * W], -1).astype(np.float32)
    return F


def ze_zdjecia(P, N, zlo, zhi):
    """Mieszanka czterech rzutów zdjęcia w punktach P o normalnych N: wgłębienie, lód, brud, plama."""
    S, Wg = 0, .012
    for v in WIDOKI:
        o = np.array(WIDOKI[v][0]); w = np.clip((N * nrm(o - P)).sum(-1), 0, 1) ** 6 * sm(P[..., 2], zlo, zlo + .03) * (1 - sm(P[..., 2], zhi - .02, zhi + .005)); x, y = rzut(v, P); x = np.clip(x - .5, 0, 498.9); y = np.clip(y - .5, 0, 1123.9)
        i, j = x.astype(int), y.astype(int); a, b = (x - i)[..., None], (y - j)[..., None]; A = FOTO[v]; q = (A[j, i] * (1 - a) + A[j, i + 1] * a) * (1 - b) + (A[j + 1, i] * (1 - a) + A[j + 1, i + 1] * a) * b
        S = S + q * w[..., None]; Wg = Wg + w
    return S / Wg[..., None]


# =================================================================== 5. kula: promień powierzchni w kierunku D
def klepniecia(n):
    """Płaskie miejsca po dłoniach: kierunki i głębokości."""
    K = KULE[n]; g = np.random.default_rng(K["z0"]); R = K["gladka"].mean(); m = int(4 * math.pi * R * R / .0085); D = nrm(g.normal(size=(m * 12, 3))); W = [D[0]]
    for d in D:                                          # rozrzut bez skupisk
        if len(W) < m and (np.array(W) @ d).max() < math.cos(.070 / R): W.append(d)
    K["klep"] = np.array(W); K["klep_g"] = g.uniform(.0010, .0055, len(W)); K["docisk"], K["dziury"] = [], []


def baza(n, D):
    K = KULE[n]; el = np.degrees(np.arcsin(np.clip(D[..., 2], -1, 1))); h = np.maximum(np.hypot(D[..., 0], D[..., 1]), 1e-6); cx, cy = np.where(h > 1e-5, D[..., 0] / h, 1.), np.where(h > 1e-5, D[..., 1] / h, 0.)
    w = [np.where(cx < 0, cx * cx, 0), np.where(cx > 0, cx * cx, 0), np.where(cy > 0, cy * cy, 0), np.where(cy < 0, cy * cy, 0)]
    return sum(a * np.interp(el, K["el"], G) + a ** 5 * np.interp(el, K["el"], R) for a, G, R in zip(w, K["gladka"], K["reszta"]))


def rzezba(n, D, drobne=True):
    """Promień i maski kuli n w kierunkach D. drobne=False - bez szczegółów mniejszych od oczka lekkiej siatki."""
    K = KULE[n]; c = np.array([0, 0, K["c"]]); z0 = K["z0"]; D = D.astype(np.float64); r = baza(n, D) * K["skala"]; P = c + D * r[..., None]
    F = ze_zdjecia(P, D, K["z"][0] + .012, K["z"][1] + .004).astype(np.float32); r = r + fbm(P, 8, 2, z0) * .0100
    r = r + (grudy(P, 9, z0 + 60, .55, .10) - .32) * .0120 + szum(P, 14, z0 + 59) * .0120 + szum(P, 27, z0 + 58) * .0062                                                                      # wielkie zlepy
    for d, g in zip(K["klep"], K["klep_g"]):             # dłoń spłaszcza śnieg: ścięcie płaszczyzną
        q = D @ d; m = q > .80
        if m.any(): r[m] = smin(r[m], (baza(n, d[None])[0] - g) / q[m], .0035)
    r = r + F[..., 0 if drobne else 4] * .0034
    spoina = np.maximum(np.exp(-((P[..., 2] - Z_SRODEK) / .034) ** 2) * (n != "glowa"), np.exp(-((P[..., 2] - Z_GLOWA) / .030) ** 2) * (n != "kula_dol"))
    szorst = np.clip(sm(szum(P, 7, z0 + 11) + .5 * szum(P, 19, z0 + 12) + F[..., 1] * .30, -.02, .34) + .75 * spoina, 0, 1)             # gdzie śnieg się kruszy, a gdzie jest wygładzony dłonią
    g2 = grudy(P, 19, z0 + 61, .46, .035); g3 = grudy(P, 42, z0 + 62, .46, .03); d1 = grudy(P, 11, z0 + 63, .22, .14); d2 = grudy(P, 27, z0 + 64, .16, .07); s2, s3 = .35 + .65 * szorst, .06 + .94 * szorst
    sr = (g2 - .28) * .0080 * s2 + (g3 - .28) * .0038 * s3 - d1 * .0125 - d2 * .0065 * (.40 + .60 * szorst); r = r + sr; dc = np.zeros(len(P))
    for d, gl, R, _ in K["dziury"]:                      # nierówna dziura po wetkniętym patyku albo marchewce
        X = np.linalg.norm(P - c - d * baza(n, d[None])[0], axis=-1)
        if (X < 4 * R).any(): Y = X * (1 + .55 * szum(P, 30, z0 + 70) + .40 * szum(P, 75, z0 + 71)); r = r - gl * (1 - sm(Y, R * .75, R * 1.55)) * (.85 + .9 * szum(P, 16, z0 + 72)) + gl * .42 * grudy(P, 38, z0 + 75, .6) * np.exp(-((Y - 1.75 * R) / (.5 * R)) ** 2)
    for d, pl, R in K["docisk"]:                         # pod guzikiem śnieg jest dociśnięty na płasko
        q = D @ d; m = q > .9
        if m.any(): X = np.linalg.norm(D[m] * r[m][..., None] - d * pl, axis=-1) * (1 + .22 * szum(P[m], 45, z0 + 74)); w = 1 - sm(X, R * 1.12, R * 1.75); r[m] = r[m] * (1 - w) + (pl - .0012) / q[m] * w; dc[m] = np.maximum(dc[m], w)
    if not drobne: return r
    g4 = grudy(P, 95, z0 + 65, .5, .03); g5 = grudy(P, 210, z0 + 66, .5, .04); d3 = grudy(P, 70, z0 + 67, .10, .03); z1 = szum(P, 430, z0 + 23); z2 = szum(P, 800, z0 + 24); s4 = .12 + .88 * szorst
    r = r + ((g4 - .28) * .0015 * s4 + (g5 - .28) * .0008 * s4 - d3 * .0020 * (.25 + .75 * szorst) + z1 * .00060 * (.45 + .75 * szorst) + z2 * .00045) * (1 - .85 * dc)
    lod = np.clip((F[..., 1] * .8 + 1.0 * d1 + .8 * d2) * sm(szum(P, 60, z0 + 30) + .6 * szum(P, 150, z0 + 31) + .25, .05, .7) + .55 * sm(szum(P, 7.5, z0 + 32) + .5 * szum(P, 31, z0 + 33) + .3 * szum(P, 110, z0 + 34), .26, .60), 0, 1) * (1 - .5 * spoina)
    zi = szum(P, 420, z0 + 40) * .8 + szum(P, 850, z0 + 41) * .6 + szum(P, 130, z0 + 42) * .4                                             # ziarna ziemi: szum progowany gęstością brudu ze zdjęcia
    ziemia = sm(zi + F[..., 2] * 1.15, .55, 1.0) * sm(F[..., 2], .06, .35); pyl = sm(szum(P, 300, z0 + 43) + .3 * szum(P, 12, z0 + 44) - (0 if n == "kula_dol" else .06), .60, .68); cien = np.zeros(len(P))
    for d, gl, R, moc in K["dziury"]: X = np.linalg.norm(P - c - d * baza(n, d[None])[0], axis=-1) * (1 + .60 * szum(P, 30, z0 + 70) + .45 * szum(P, 75, z0 + 71) + .3 * szum(P, 190, z0 + 73)); cien = np.maximum(cien, moc * (1 - sm(X, R * .80, R * 1.35))); ziemia = np.maximum(ziemia, moc * sm(zi + .70 * (1 - sm(X, R * .9, R * 2.6)), .62, .92) * .9)
    ziemia = np.maximum(ziemia, pyl * .85); r = r + ziemia * .0008
    wkl = np.clip(-sr / .0075, 0, 1) * .42 + np.clip(.16 - g4, 0, 1) * 1.0 * szorst + d3 * .3 * szorst + (d1 + d2) * .30 + ziemia * .15
    return dict(r=r, lod=lod, ziemia=ziemia, plama=F[..., 3], szorst=szorst, spoina=spoina, wkl=wkl, cien=cien)


def os_kuli(n): return np.array([0, 0, KULE[n]["c"]])


def normalna(n, d, s=.05):
    """Wygładzona normalna powierzchni w kierunku d."""
    a = nrm(np.cross(d, [0, 0, 1.] if abs(d[2]) < .9 else [1., 0, 0])); b = np.cross(d, a); D = nrm(np.array([d + a * s, d - a * s, d + b * s, d - b * s])); X = D * rzezba(n, D, False)[:, None]; v = nrm(np.cross(X[0] - X[1], X[2] - X[3])); return v * np.sign(v @ d)


def trafienie(w, x, y, kule=None):
    """Piksel ujęcia -> (kula, punkt, kierunek) na powierzchni bałwana; None, gdy promień mija kule."""
    o, k = promien(w, x, y); naj = None
    for n in kule or KULE:
        c = os_kuli(n); t = np.linspace(DYST - .5, DYST + .1, 400)
        for _ in range(2):
            X = o + k * t[:, None] - c; q = np.linalg.norm(X, axis=1); m = q < .42; f = np.full(len(t), 1.)
            if m.any(): f[m] = q[m] - rzezba(n, X[m] / q[m][:, None], False)
            i = int(np.argmax(f < 0))
            if f[i] >= 0: break
            t = np.linspace(t[max(i - 1, 0)], t[i], 40)
        else:
            if naj is None or t[-1] < naj[3]: X = o + k * t[-1]; naj = (n, X, nrm(X - c), t[-1])
    return naj[:3] if naj else None


# =================================================================== 6. atlas: karty (prostokąty tekstury liczone wzorem) i ich układanie
KARTY = []


class Karta:
    """fn(u, v) -> dict(P, kol, szor, ao) albo dict(plaska=1, ...); u w prawo, v w górę, liczone też na marginesie."""
    def __init__(s, w, h, fn, pad=5): s.w, s.h, s.fn, s.pad = int(w), int(h), fn, pad; KARTY.append(s)
    def uv(s, u, v): return np.stack([s.x + np.asarray(u) * s.w, s.y + (1 - np.asarray(v)) * s.h], -1)
    def wzor(s):
        """Płaski kwadrat na całej karcie: układ odniesienia normalnych dla kart liczonych na płasko."""
        q = np.array([[0, 0], [1, 0], [1, 1], [0, 1.]]); return Siatka(np.c_[q, 0 * q[:, 0]], [[0, 1, 2], [0, 2, 3]], s.uv(q[:, 0], q[:, 1]))


def uloz(R):
    """MaxRects, najlepsze dopasowanie krótszego boku. True, gdy wszystko się mieści."""
    wolne = [(0, 0, R, R)]
    for k in sorted(KARTY, key=lambda k: -max(k.w, k.h) * 1e4 - min(k.w, k.h)):
        w, h = k.w + 2 * k.pad, k.h + 2 * k.pad; kand = [(min(a[2] - w, a[3] - h), a[1], a[0]) for a in wolne if a[2] >= w and a[3] >= h]
        if not kand: return False
        _, y, x = min(kand); k.x, k.y = x + k.pad, y + k.pad; n = []
        for X, Y, W, H in wolne:
            if x >= X + W or x + w <= X or y >= Y + H or y + h <= Y: n.append((X, Y, W, H)); continue
            if x > X: n.append((X, Y, x - X, H))
            if x + w < X + W: n.append((x + w, Y, X + W - x - w, H))
            if y > Y: n.append((X, Y, W, y - Y))
            if y + h < Y + H: n.append((X, y + h, W, Y + H - y - h))
        wolne = [a for i, a in enumerate(n) if not any(j != i and b[0] <= a[0] and b[1] <= a[1] and b[0] + b[2] >= a[0] + a[2] and b[1] + b[3] >= a[1] + a[3] and (b != a or j < i) for j, b in enumerate(n))]
    return True


SCIANY = [np.array(a, float) for a in (((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, -1, 0), (0, 0, 1)), ((0, 1, 0), (-1, 0, 0), (0, 0, 1)), ((0, -1, 0), (1, 0, 0), (0, 0, 1)), ((0, 0, 1), (1, 0, 0), (0, 1, 0)), ((0, 0, -1), (1, 0, 0), (0, -1, 0)))]


def kier(s, u, v): n, a, b = SCIANY[s]; k = math.pi / 4; return nrm(n + np.tan((2 * np.asarray(u) - 1) * k)[..., None] * a + np.tan((2 * np.asarray(v) - 1) * k)[..., None] * b)


# =================================================================== 7. siatki
class Siatka:
    """V [m], F trójkąty, UV [px atlasu], G - numery wierzchołków sklejonych (wspólna normalna), wz - siatki wzorcowe do wypieku."""
    def __init__(s, V, F, UV, G=None, wz=None):
        s.V, s.F, s.UV = np.asarray(V, float), np.asarray(F, int), np.asarray(UV, float); G = np.arange(len(s.V)) if G is None else np.asarray(G); e = [s.V[s.F[:, i]] for i in range(3)]; fn = np.cross(e[1] - e[0], e[2] - e[0]); N = np.zeros((G.max() + 1, 3))
        for i in range(3): kat = np.arccos(np.clip((nrm(e[(i + 1) % 3] - e[i]) * nrm(e[(i + 2) % 3] - e[i])).sum(1), -1, 1)); np.add.at(N, G[s.F[:, i]], nrm(fn) * kat[:, None])
        s.N = nrm(N)[G]; q = [s.UV[s.F[:, i]] * (1, -1) for i in range(3)]; d1, d2, e1, e2 = q[1] - q[0], q[2] - q[0], e[1] - e[0], e[2] - e[0]; det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]; z = np.where(np.abs(det) < 1e-9, 1, det)[:, None]
        t = (e1 * d2[:, 1:] - e2 * d1[:, 1:]) / z; b = (e2 * d1[:, :1] - e1 * d2[:, :1]) / z; T, B = np.zeros_like(s.V), np.zeros_like(s.V)
        for i in range(3): np.add.at(T, s.F[:, i], nrm(t)); np.add.at(B, s.F[:, i], nrm(b))
        T = T - s.N * (T * s.N).sum(1, keepdims=True); zle = np.linalg.norm(T, axis=1) < 1e-4; T[zle] = np.cross(s.N[zle], [.31, .87, .38]); s.T = nrm(T); s.w = np.where((np.cross(s.N, s.T) * B).sum(1) < 0, -1., 1.); s.wz = [s] if wz is None else wz
    def kopia(s, R=None, t=(0, 0, 0), sk=1.):
        k = object.__new__(Siatka); R = np.eye(3) if R is None else R; k.V = s.V * sk @ R.T + np.asarray(t); k.N, k.T, k.w, k.F, k.UV, k.wz = s.N @ R.T, s.T @ R.T, s.w, s.F, s.UV, s.wz; return k


def zlacz(L):
    k = object.__new__(Siatka); o = np.cumsum([0] + [len(s.V) for s in L]); k.V, k.N, k.T, k.UV, k.w = (np.concatenate([getattr(s, a) for s in L]) for a in ("V", "N", "T", "UV", "w")); k.F = np.concatenate([s.F + a for s, a in zip(L, o)]); k.wz = list({id(w): w for s in L for w in s.wz}.values()); return k


def z_szescianu(karty, r_fn, n):
    """Bryła gwiaździsta r(d) z sześciu płatów n x n."""
    t = np.linspace(0, 1, n + 1); U, W = np.meshgrid(t, t, indexing="ij"); i, j = np.meshgrid(np.arange(n), np.arange(n), indexing="ij"); a = (i * (n + 1) + j).ravel(); q = np.stack([a, a + n + 1, a + n + 2, a + 1], 1); V, F, UV, K = [], [], [], []
    for s in range(6): D = kier(s, U.ravel(), W.ravel()); K.append(D); V.append(D * r_fn(D)[:, None]); UV.append(karty[s].uv(U.ravel(), W.ravel()))
    V = np.concatenate(V); UV = np.concatenate(UV); _, G = np.unique(np.round(np.concatenate(K) * 1e4).astype(int), axis=0, return_inverse=True); G = G.ravel()
    for s in range(6):
        Q = q + s * (n + 1) ** 2; kr = np.linalg.norm(V[Q[:, 0]] - V[Q[:, 2]], axis=1) <= np.linalg.norm(V[Q[:, 1]] - V[Q[:, 3]], axis=1)
        F += [Q[kr][:, [0, 1, 2]], Q[kr][:, [0, 2, 3]], Q[~kr][:, [0, 1, 3]], Q[~kr][:, [1, 2, 3]]]
    return Siatka(V, np.concatenate(F), UV, G)


def adaptacyjna(karty, r_fn, nb, cele, G=96):
    """Bryła r(d) z sześciu płatów: brzeg równy (wspólny z sąsiadem), wnętrze zagęszczane tam, gdzie płaski trójkąt najbardziej odbiega od rzeźby."""
    from mathutils import Vector
    from mathutils.geometry import delaunay_2d_cdt
    G = nb * max(1, round(G / nb)); q = np.linspace(0, 1, G + 1); V, F, UV, K, o = [], [], [], [], 0
    for s in range(6):
        U, W = np.meshgrid(q, q, indexing="ij"); D = kier(s, U, W); P = D * rownolegle(r_fn, D.reshape(-1, 3), n=20000).reshape(G + 1, G + 1)[..., None]; k = G // nb; br = np.arange(0, G + 1, k); pk = {(i, j) for i in br for j in (0, G)} | {(i, j) for i in (0, G) for j in br}; pk |= {(i, j) for i in np.linspace(0, G, 7).astype(int)[1:-1] for j in np.linspace(0, G, 7).astype(int)[1:-1]}; cel = (cele[s] + 2 + 4 * nb) // 2; runda = 0
        while True:
            pt = np.array(sorted(pk)); tr = np.array(delaunay_2d_cdt([Vector((float(a), float(b))) for a, b in pt], [], [], 0, 1e-6)[2]); X = pt[tr].astype(float); po = (X[:, 1, 0] - X[:, 0, 0]) * (X[:, 2, 1] - X[:, 0, 1]) - (X[:, 2, 0] - X[:, 0, 0]) * (X[:, 1, 1] - X[:, 0, 1]); tr[po < 0] = tr[po < 0][:, ::-1]; tr = tr[np.abs(po) > .5]
            if len(pk) >= cel: break
            kand = []
            for a, b, c in pt[tr]:
                x0, y0 = np.minimum(np.minimum(a, b), c); x1, y1 = np.maximum(np.maximum(a, b), c); x, y = np.arange(x0, x1 + 1)[:, None], np.arange(y0, y1 + 1)[None]; d = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]); f = ((x - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (y - a[1])) / d; g = ((b[0] - a[0]) * (y - a[1]) - (x - a[0]) * (b[1] - a[1])) / d; e = 1 - f - g; w = (e > .04) & (f > .04) & (g > .04)
                if not w.any(): continue
                B = np.linalg.norm(P[x0:x1 + 1, y0:y1 + 1] - e[..., None] * P[a[0], a[1]] - f[..., None] * P[b[0], b[1]] - g[..., None] * P[c[0], c[1]], axis=-1) * w; m = np.unravel_index(B.argmax(), B.shape); kand.append((B[m], x0 + m[0], y0 + m[1]))
            kand.sort(reverse=True); ile = max(12, min(cel - len(pk), len(kand) // 3)); pk |= {(int(a), int(b)) for _, a, b in kand[:ile] if 0 < a < G and 0 < b < G}; runda += 1
            if runda > 60: break
        i, j = pt[:, 0], pt[:, 1]; V.append(P[i, j]); K.append(D[i, j]); UV.append(karty[s].uv(i / G, j / G)); F.append(tr + o); o += len(pt)
    _, g = np.unique(np.round(np.concatenate(K) * 1e4).astype(int), axis=0, return_inverse=True); return Siatka(np.concatenate(V), np.concatenate(F), np.concatenate(UV), g.ravel())


# =================================================================== 8. materiały kart
SNIEG, LOD = np.array([.872, .885, .900]), np.array([.715, .752, .782])


def mie(a, b, t): return a + (b - a) * np.asarray(t)[..., None]


def karta_kuli(n, s, px):
    def fn(u, v):
        D = kier(s, u, v); ks = D.shape; D = D.reshape(-1, 3); W = rownolegle(lambda d: rzezba(n, d), D); K = KULE[n]; P = D * W["r"][:, None] + os_kuli(n)
        kol = SNIEG * (1 + .022 * szum(P, 24, K["z0"] + 50)[:, None] + .050 * szum(P, 700, K["z0"] + 51)[:, None]); kol = mie(kol, LOD, sm(szum(P, 480, K["z0"] + 55), .22, .55) * (.18 + .5 * W["szorst"])); kol = mie(kol, LOD, W["lod"] * .62); kol = mie(kol, np.array([.600, .640, .670]), np.clip(W["lod"] * .26 + W["wkl"] * .20, 0, .45))
        kol = mie(kol, np.array([.36, .29, .185]), np.clip(W["plama"], 0, 1) ** 1.4 * np.clip(.62 + .9 * szum(P, 130, K["z0"] + 52) + .5 * szum(P, 420, K["z0"] + 54), 0, 1)); gleba = mie(np.array([.060, .040, .022]), np.array([.150, .105, .050]), sm(szum(P, 180, K["z0"] + 53), -.3, .5)); kol = mie(kol, gleba, W["ziemia"] * .95)
        szor = .80 + .08 * W["szorst"] - .36 * W["lod"] * (1 - .35 * W["szorst"]); szor = szor + (.95 - szor) * W["ziemia"]; ao = (1 - np.clip(W["wkl"], 0, .85) * .62) * (1 - .85 * W["cien"]); kol = mie(kol, np.array([.17, .150, .125]), W["cien"] * .80)
        for m, R in (("kula_dol", .355), ("kula_srodek", .272), ("glowa", .218)):                                             # cień otoczenia od sąsiedniej kuli (wzór na kulę zasłaniającą)
            if m != n: d = os_kuli(m) - P; q = np.linalg.norm(d, axis=1); ao = ao * (1 - .62 * np.clip((D * d).sum(1) / q * .8 + .2, 0, 1) * np.clip(R / q, 0, 1) ** 2 * sm(q, 2.6 * R, 1.0 * R))
        return dict(P=(P - os_kuli(n)).reshape(ks), kol=kol.reshape(ks), szor=szor.reshape(ks[:2]), ao=ao.reshape(ks[:2]))
    return Karta(px, px, fn)


# ------------------------------------------------------------------- 8z. śnieg wepchnięty w spoinę: mostki, zlepy i ciemne kieszenie
class Spoina:
    """Zamknięty, nieregularny pierścień między kulą dolną a górną. Karta: u - kąt, v - od dolnej kuli do górnej."""
    def __init__(s, dol, gora, zs, ziarno, px, wys):
        s.dol, s.gora, s.zs, s.z = dol, gora, zs, ziarno; s.karta = Karta(px, wys, s.fn, 4); s.t = None
    def tabela(s):
        k = np.arange(1024) / 1024 * 2 * math.pi; e = np.stack([np.cos(k), np.sin(k), 0 * k], 1); R = (.2125 if s.dol == "kula_dol" else .152); f = lambda c, z: szum(e * R, c, s.z + z)
        def pkt(n, dz): c = KULE[n]["c"]; D = nrm(e * R + np.array([0, 0, 1.]) * (s.zs + dz - c)[:, None]); return D * rzezba(n, D, False)[:, None] + os_kuli(n), D
        a = np.clip(.050 + .070 * f(8, 1) + .045 * f(22, 2), .016, .092); b = np.clip(.046 + .060 * f(8, 3) + .045 * f(24, 4), .030, .080); A, Da = pkt(s.dol, -a); B, Db = pkt(s.gora, b); J = (pkt(s.dol, 0 * a)[0] + pkt(s.gora, 0 * a)[0]) / 2
        most = sm(f(12, 5) + .55 * f(27, 6) + .15, -.10, .26); C = J + e * (-.052 + .038 * most)[:, None] + (A + B - 2 * J) * (.03 + .15 * most)[:, None]; s.t = dict(k=k, e=e, A=A - Da * .006, B=B - Db * .006, C=C, m=most, J=J)
    def krzywa(s, u, v):
        if s.t is None: s.tabela()
        x = (np.asarray(u) % 1) * 1024; i = x.astype(int) % 1024; j = (i + 1) % 1024; w = x - np.floor(x); g = lambda q: s.t[q][i] * (1 - w)[..., None] + s.t[q][j] * w[..., None] if s.t[q].ndim > 1 else s.t[q][i] * (1 - w) + s.t[q][j] * w; A, B, C = g("A"), g("B"), g("C"); v = np.asarray(v)[..., None]; return A * (1 - v) ** 2 + 2 * C * v * (1 - v) + B * v * v, g("m"), g("J"), nrm(g("e") + nrm(C - (A + B) / 2) * -.4)
    def bryla(s, u, v, drobne=True):
        X, m, J, N = s.krzywa(u, np.clip(v, -.05, 1.05)); br = sm(v, 0, .16) * sm(1 - np.asarray(v), 0, .16); g2, g3 = grudy(X, 20, s.z + 10, .52, .04), grudy(X, 44, s.z + 11, .5, .03); d = grudy(X, 24, s.z + 12, .22, .04); h = (g2 - .30) * .0130 + (g3 - .30) * .0065 - d * .0110
        if drobne: g4, g5 = grudy(X, 95, s.z + 13, .5, .03), grudy(X, 210, s.z + 14, .5, .04); h = h + (g4 - .3) * .0026 + (g5 - .3) * .0011 + szum(X, 430, s.z + 15) * .0009 + szum(X, 800, s.z + 16) * .0005
        return X + N * (h * (.35 + .65 * br))[..., None], m, h, d
    def fn(s, u, v):
        ks = u.shape; X, m, h, d = s.bryla(u.ravel(), v.ravel()); kol = SNIEG * (1 + .05 * szum(X, 700, s.z + 20))[:, None]; l = np.clip((1 - m) * .55 + d * .5, 0, 1) * sm(szum(X, 60, s.z + 21) + .3, 0, .5); kol = mie(kol, LOD, l * .6); kol = mie(kol, np.array([.42, .36, .26]), np.clip((1 - m) * .9 + d * .5, 0, 1) * sm(szum(X, 9, s.z + 22) + .6 * szum(X, 60, s.z + 23) + .3 * szum(X, 200, s.z + 26), .02, .55) * .62); pyl = sm(szum(X, 330, s.z + 24) + .5 * szum(X, 14, s.z + 25), .55, .70); kol = mie(kol, np.array([.09, .062, .035]), pyl * .85)
        ao = (.42 + .58 * m) * (1 - np.clip(-h / .009, 0, 1) * .45); return dict(P=X.reshape(*ks, 3), kol=np.clip(kol, 0, 1).reshape(*ks, 3), szor=(.86 - .28 * l).reshape(ks), ao=ao.reshape(ks))
    def siatka(s, m):
        T = np.array([0, .14, .28, .42, .56, .70, .85, 1]); U, V = np.meshgrid(np.linspace(0, 1, m + 1), T, indexing="ij"); u, v = U.ravel(), V.ravel(); X = s.bryla(u, v, False)[0]; k = len(T); w = s.krzywa(np.linspace(0, 1, m + 1), np.full(m + 1, .5))[2] * (.72, .72, 1); X = np.concatenate([X, w, w, X[::k], X[k - 1::k]]); uv = np.concatenate([s.karta.uv(u, v), s.karta.uv(np.linspace(0, 1, m + 1), np.zeros(m + 1)), s.karta.uv(np.linspace(0, 1, m + 1), np.ones(m + 1)), s.karta.uv(u, v)[::k], s.karta.uv(u, v)[k - 1::k]]); n = (m + 1) * k; i, j = np.meshgrid(np.arange(m), np.arange(k - 1), indexing="ij"); a = (i * k + j).ravel(); F = [np.stack([a, a + k, a + k + 1], 1), np.stack([a, a + k + 1, a + 1], 1)]; i = np.arange(m); a = n + 2 * (m + 1) + i; F += [np.stack([n + i, n + i + 1, a + 1], 1), np.stack([n + i, a + 1, a], 1)]; b = a + m + 1; c = n + m + 1 + i; F += [np.stack([b, b + 1, c + 1], 1), np.stack([b, c + 1, c], 1)]; G = np.arange(len(X)); G[m * k:(m + 1) * k] = G[:k]; G[n + m] = G[n]; G[n + m + 1:n + 2 * m + 2] = G[n:n + m + 1]; G[n + 3 * m + 2] = G[n + 2 * m + 2]; G[-1] = G[n + 3 * m + 3]; return Siatka(X, np.concatenate(F), uv, np.unique(G, return_inverse=True)[1])


def bryla_plaska(g, n, los=.16, splasz=(1, 1, 1)):
    """Wielościan wypukły jako r(d): płaszczyzny o losowych, równo rozrzuconych normalnych."""
    N = [nrm(g.normal(size=3))]
    while len(N) < n: k = nrm(g.normal(size=(40, 3))); N.append(k[np.argmin((k @ np.array(N).T).max(1))])
    N = np.array(N); d = 1 - g.uniform(0, los, n); S = np.array(splasz)
    def r(D, k=.02): E = D / S; q = np.linalg.norm(E, axis=-1); E = E / q[..., None]; w = d / np.maximum(E @ N.T, 1e-3); a = np.sort(w, -1)[..., :2]; return smin(a[..., 0], a[..., 1], k) / q
    return r


def kamien(ziarno, prom, px, n, rodzaj, kolor, splasz=(1, 1, 1)):
    g = np.random.default_rng(ziarno); wegiel = rodzaj == "wegiel"; f = bryla_plaska(g, 13 if wegiel else 24, .24 if wegiel else .14, splasz); kolor = np.array(kolor)
    def r0(D): return prom * f(D, .012 if wegiel else .085) * (1 + (0 if wegiel else .22) * szum(D, 1.1, ziarno + 9) + (.05 if wegiel else .09) * szum(D, 2.7, ziarno + 10))
    def r1(D):
        X = D * prom; r = r0(D)
        if wegiel: return r - np.abs(szum(X, 150, ziarno)) * .0016 - np.abs(szum(X, 420, ziarno + 1)) * .0007
        return r + szum(X, 150, ziarno) * .0019 - np.abs(szum(X, 260, ziarno + 3)) * .0013 + szum(X, 520, ziarno + 1) * .0009 + szum(X, 1100, ziarno + 2) * .0004
    def karta(s):
        def fn(u, v):
            D = kier(s, u, v); P = D * r1(D)[..., None]; a, b = szum(P, 260, ziarno + 5), szum(P, 900, ziarno + 6)
            if wegiel: kol = kolor * (1 + .5 * a + .5 * b)[..., None]; kol = mie(kol, np.array([.045, .048, .055]), sm(a + b, .35, .8) * .6); szor = .40 + .28 * a + .15 * b
            else: kol = kolor * (1 + .45 * a + .75 * b)[..., None]; kol = mie(kol, kolor * 2.4, sm(szum(P, 1300, ziarno + 7), .38, .6) * .6); szor = .80 + .12 * a
            return dict(P=P, kol=np.clip(kol, .004, 1), szor=np.clip(szor, .2, 1), ao=.45 + .55 * sm(D[..., 2], -.15, .45))
        return Karta(px, px, fn, 3)
    K = [karta(s) for s in range(6)]; return lambda: z_szescianu(K, r0, n)


def ramka(z, x=None): z = nrm(np.asarray(z, float)); x = np.array([0, 0, 1.]) if x is None else np.asarray(x, float); x = nrm(x - z * (x @ z)); return np.stack([x, np.cross(z, x), z], 1)
def obr(k): c, s = math.cos(k), math.sin(k); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])


def krzywa(P, R, n):
    """Gładka krzywa Catmulla-Roma przez P z promieniami R: parametr, środki, promienie, ramki (przenoszenie równoległe)."""
    P, R = np.asarray(P, float), np.asarray(R, float); X = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); L = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); L /= L[-1]; t = np.linspace(0, 1, n); i = np.clip(np.searchsorted(L, t, "right") - 1, 0, len(P) - 2); s = ((t - L[i]) / (L[i + 1] - L[i]))[:, None]; a, b, c, d = X[i], X[i + 1], X[i + 2], X[i + 3]
    C = .5 * (2 * b + (c - a) * s + (2 * a - 5 * b + 4 * c - d) * s ** 2 + (3 * b - a - 3 * c + d) * s ** 3); Z = nrm(np.gradient(C, axis=0)); A = [nrm(np.cross(Z[0], [.2, .9, .37]))]
    for z in Z[1:]: q = A[-1] - z * (A[-1] @ z); A.append(nrm(q))
    A = np.array(A); return t, C, np.interp(t, L, R), A, np.cross(Z, A)


class Rura:
    """Rurka z kartą (kąt, długość): relief liczy fn(kąt, t, P) -> (przyrost promienia, kolor, szorstkość, ao)."""
    def __init__(s, P, R, relief, px, pyl, wezly=()):
        s.k = krzywa(P, R, 256); s.dl = np.linalg.norm(np.diff(s.k[1], axis=0), axis=1).sum(); s.wezly = wezly; s.relief = relief
        def fn(u, v):
            v = np.clip(v, 0, 1); X = s.punkt(u, v, 0); dr, kol, szor, ao = relief(u * 2 * math.pi, v, X); return dict(P=s.punkt(u, v, dr), kol=kol, szor=szor, ao=ao)
        s.karta = Karta(px, max(8, s.dl * pyl), fn, 4)
    def promien(s, v): return np.interp(v, s.k[0], s.k[2]) + sum(h * np.exp(-((v - a) / b) ** 2) for a, b, h in s.wezly)
    def punkt(s, u, v, dr): t, C, R, A, B = s.k; i = lambda M: np.stack([np.interp(v, t, M[:, j]) for j in range(3)], -1); r = s.promien(v) + dr; k = u * 2 * math.pi; return i(C) + (np.cos(k) * r)[..., None] * i(A) + (np.sin(k) * r)[..., None] * i(B)
    def siatka(s, T, m):
        T = np.asarray(T, float); U, V = np.meshgrid(np.linspace(0, 1, m + 1), T, indexing="ij"); u, v = U.ravel(), V.ravel(); X = s.punkt(u, v, s.relief(u * 2 * math.pi, v, s.punkt(u, v, 0))[0]); k = len(T); i, j = np.meshgrid(np.arange(m), np.arange(k - 1), indexing="ij"); a = (i * k + j).ravel(); Q = np.stack([a, a + k, a + k + 1, a + 1], 1); G = np.arange(len(u)); G[-k:] = G[:k]
        return Siatka(X, np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]), s.karta.uv(u, v), G)
    def czubek(s, t, m, wys):
        """Domknięcie końca rurki szpicem na tej samej karcie."""
        i = np.arange(m); u = np.concatenate([i / m, (i + 1) / m, (i + .5) / m]); X = s.punkt(u, np.full(3 * m, float(t)), s.relief(u * 2 * math.pi, np.full(3 * m, float(t)), s.punkt(u, np.full(3 * m, float(t)), 0))[0]); X[2 * m:] = X[:m].mean(0) + nrm(s.k[1][-1] - s.k[1][-9] if t else s.k[1][0] - s.k[1][8]) * wys; F = np.stack([i, i + m, i + 2 * m], 1); return Siatka(X, F if t else F[:, ::-1], s.karta.uv(u, np.full(3 * m, float(t))), np.concatenate([i, (i + 1) % m, np.full(m, m)]), wz=[])
    def denko(s, karta, t, m, odwr=False):
        """Zaślepka: wachlarz na karcie przekroju drewna."""
        u = np.arange(m) / m; tt = np.full(m, float(t)); X = s.punkt(u, tt, s.relief(u * 2 * math.pi, tt, s.punkt(u, tt, 0))[0]); X = np.vstack([X.mean(0), X]); k = u * 2 * math.pi * (-1 if odwr else 1); q = karta.uv(np.concatenate([[.5], .5 + .47 * np.cos(k)]), np.concatenate([[.5], .5 + .47 * np.sin(k)])); i = np.arange(m) + 1; F = np.stack([0 * i, i, np.roll(i, -1)], 1); return Siatka(X, F[:, ::-1] if odwr else F, q, wz=[karta.wzor()])


# ------------------------------------------------------------------- 8a. marchewka
def marchew_relief(k, t, X):
    c, s = np.cos(k), np.sin(k); Q = np.stack([c * .6, s * .6, t * 7], -1); f = lambda z, cz: szum(np.stack([c * .9, s * .9, t * cz], -1), 1.7, z); pierscien, rys = np.zeros_like(t), np.zeros_like(t); g = np.random.default_rng(12)
    for a in np.sort(g.uniform(.05, .985, 38)):          # poprzeczne rowki: każdy obejmuje tylko część obwodu
        faza, zas, gl = g.uniform(0, 6.28), g.uniform(-.5, .9), g.uniform(.4, 1); x = t + .010 * szum(Q, 1.5, 61) - a; ob = sm(np.cos(k - faza), zas - .4, zas + .3); pierscien = pierscien - gl * ob * np.exp(-(x / .0055) ** 2) + .35 * gl * ob * np.exp(-((x - .011) / .009) ** 2); rys = np.maximum(rys, gl * ob * np.exp(-(x / .0042) ** 2))
    kre = sm(szum(np.stack([c * 2.6, s * 2.6, t * 62], -1), 1.5, 69), .36, .50); rys = np.maximum(rys, kre * .8); bz = sm(szum(Q, 2.6, 74), .30, .52); dr = pierscien * .0011 - kre * .0005 + fbm(Q, 1.5, 3, 62) * .0046 * sm(t, 0, .2) * (1 - .6 * t) + f(63, 60) * .0005 - bz * .0009
    kol = mie(np.array([.72, .165, .030]), np.array([.80, .285, .085]), sm(fbm(Q, 1.6, 3, 64), -.3, .45)); kol = mie(kol, np.array([.52, .100, .022]), sm(f(65, 45), .05, .5) * .5); kol = mie(kol, np.array([.42, .20, .085]), bz * .65); kol = mie(kol, np.array([.27, .085, .022]), rys * .85); kon = sm(t, .945, .995); kol = mie(kol, np.array([.30, .150, .045]), kon * .85); kol = mie(kol, np.array([.86, .62, .50]), sm(f(66, 30) + .35 * f(67, 80), .30, .62) * .32)
    return dr, kol, .50 + .14 * f(68, 40) + .3 * rys + .25 * kon, (1 - .35 * rys) * (.50 + .50 * sm(t, .15, .30))


# ------------------------------------------------------------------- 8b. kora i przekrój gałęzi
def kora(ziarno, jasn=1.):
    def fn(k, t, X):
        c, s = np.cos(k), np.sin(k); q = lambda a, b: np.stack([c * a, s * a, t * b], -1); a = szum(q(2.6, 9), 1.6, ziarno); b = szum(q(6, 26), 1.6, ziarno + 1); d = szum(X, 420, ziarno + 2); e = szum(X, 900, ziarno + 3); sp = sm(-np.abs(a) * 1.3 - .35 * np.abs(b), -.13, -.01); prz = sm(szum(q(1.6, 55), 1.5, ziarno + 4), .34, .5)
        pek = sm(szum(q(3.4, 7), 1.7, ziarno + 7), .20, .34) * sm(szum(q(7, 30), 1.5, ziarno + 8), -.35, .2); luska = sm(szum(q(2.2, 20), 1.6, ziarno + 9) + .4 * szum(q(6, 60), 1.4, ziarno + 10), .10, .16); obr_ = sum(np.exp(-((t + .006 * c - g) / .0055) ** 2) for g in np.random.default_rng(ziarno).uniform(.12, .97, 9)); kr = szum(q(1.3, 5), 1.2, ziarno + 11)
        dr = kr * .0026 + a * .0018 + b * .0012 + d * .0007 + e * .0003 - sp * .0016 - pek * .0020 + luska * .0009 + obr_ * .0013 + prz * .0008; kol = mie(np.array([.100, .066, .043]), np.array([.235, .178, .130]), sm(.7 * a + .8 * b + .5 * d + .8 * kr, -.35, .60)) * jasn; kol = mie(kol, np.array([.255, .215, .170]), luska * .45); kol = mie(kol, np.array([.028, .019, .013]), np.maximum(sp * .75, pek * .9)); kol = mie(kol, np.array([.33, .27, .205]), prz * .55); kol = mie(kol, np.array([.060, .038, .026]), np.clip(obr_, 0, 1) * .45); kol = mie(kol, np.array([.17, .19, .12]), sm(szum(X, 55, ziarno + 6), .28, .5) * .30); sp = np.maximum(sp, pek)
        return dr, kol * (1 + .3 * e)[..., None], .86 + .08 * b, 1 - .5 * sp
    return fn


def przekroj(u, v):
    x, y = u * 2 - 1, v * 2 - 1; q = np.hypot(x, y); X = np.stack([x, y, 0 * x], -1); s = np.sin((q + .05 * szum(X, 2.5, 91)) * 34); prom = szum(np.stack([np.arctan2(y, x) * 7, q * 1.2, 0 * x], -1), 1., 92); kol = mie(np.array([.46, .27, .135]), np.array([.62, .42, .24]), .5 + .35 * s + .5 * prom); kol = mie(kol, np.array([.17, .10, .06]), sm(q, .80, .93)); kol = mie(kol, np.array([.24, .13, .06]), 1 - sm(q, .05, .13)); kol = mie(kol, np.array([.20, .12, .07]), sm(szum(X, 3.5, 93), .2, .5) * .5)
    return dict(P=np.stack([x * .01, y * .01, .0003 * s + .0008 * szum(X, 7, 94) - .0015 * sm(q, .85, 1)], -1), kol=kol, szor=.85 + 0 * q, ao=1 - .25 * sm(q, .8, 1))


# ------------------------------------------------------------------- 8c. guziki
GUZ_R = np.array([0, .50, .66, .74, .84, .94, 1.0, 1.06, 1.20]); GUZ_Z = np.array([2.1, 2.2, 2.6, 3.9, 4.7, 4.4, 3.4, 1.8, -3.2])       # przekrój [promień, mm]; ostatni punkt siedzi w śniegu


def guzik(ziarno, R, kolor, rant, nitka=False, plama=None, px=112):
    kolor, rant = np.array(kolor), np.array(rant); t = np.linspace(0, 1.2, 241); gl = np.convolve(np.pad(np.interp(t, GUZ_R, GUZ_Z), 6, mode="edge"), np.ones(13) / 13, "valid"); ks = lambda q: np.where(q > 1, 1 + (q - 1) * .12, q)
    def fn(u, v):
        x, y = (u * 2 - 1) * 1.2, (v * 2 - 1) * 1.2; q = np.maximum(np.hypot(x, y), 1e-6); X = np.stack([x, y, 0 * x], -1); z = np.interp(q, t, gl); d = np.min([np.hypot(x - a * .17, y - b * .17) for a in (-1, 1) for b in (-1, 1)], 0); otw = 1 - sm(d, .075, .115); z = z - otw * 1.8 + .25 * np.exp(-((d - .13) / .03) ** 2); kol = mie(kolor, rant, sm(q, .66, .76)); m = fbm(X, 2.2, 3, ziarno); kol = kol * (1 + .75 * m + .25 * szum(X, 26, ziarno + 5))[..., None]
        if plama is not None: kol = mie(kol, np.array(plama), sm(m + .5 * szum(X, 1.4, ziarno + 9), .12, .45) * .8)
        rys = (1 - sm(np.abs(szum(X @ np.array([[.8, .6, 0], [-3.0, 4.0, 0], [0, 0, 1]]), 5., ziarno + 7)), 0, .03)) * .5; ao = (1 - .9 * otw) * (1 - .35 * np.exp(-((q - .71) / .07) ** 2)) * (1 - .55 * sm(q, 1.0, 1.1)); kol = mie(kol, kolor * .12, otw * .92)
        if nitka: n = np.maximum(1 - sm(np.abs(x - y), .03, .055), 1 - sm(np.abs(x + y), .03, .055)) * (1 - sm(q, .19, .22)); z = z + n * 1.2; kol = mie(kol, np.array([.30, .27, .22]), n); ao = ao + (1 - ao) * n * .8
        kol = mie(kol, SNIEG, sm(szum(X, 5, ziarno + 11) + .5 * szum(X, 14, ziarno + 12) + .22 * np.exp(-((q - .74) / .08) ** 2), .48, .72) * .55 * (1 - sm(q, .93, 1.0)))                                  # szron i śnieg wciśnięty przy rancie
        f = ks(q) / q * R; return dict(P=np.stack([x * f, y * f, z * .001], -1), kol=np.clip(kol, .004, 1), szor=np.clip(.40 + .25 * m + rys + .3 * otw, .25, 1), ao=ao)
    K = Karta(px, px, fn, 3)
    def siatka(m=22):
        k = np.arange(m) / m * 2 * math.pi; V, UV = [[0, 0, .0021]], [[.5, .5]]
        for a in (.66, .84, 1.0, 1.20): z = np.interp(a, t, gl) * .001; V += [[math.cos(i) * ks(a) * R, math.sin(i) * ks(a) * R, z] for i in k]; UV += [[.5 + math.cos(i) * a / 2.4, .5 + math.sin(i) * a / 2.4] for i in k]
        i = np.arange(m); j = (i + 1) % m; F = [np.stack([0 * i, 1 + i, 1 + j], 1)]
        for w in range(3): a, b = 1 + w * m, 1 + (w + 1) * m; F += [np.stack([a + i, b + i, b + j], 1), np.stack([a + i, b + j, a + j], 1)]
        UV = np.array(UV); przod = Siatka(V, np.concatenate(F), K.uv(UV[:, 0], UV[:, 1])); a = 1 + 3 * m; ty = np.stack([.5 + .46 * np.cos(k), .5 + .46 * np.sin(k)], 1); tyl = Siatka(np.array(V)[a:], [[0, x + 1, x] for x in range(1, m - 1)], K.uv(ty[:, 0], ty[:, 1]), wz=[]); return zlacz([przod, tyl])
    return siatka


# ------------------------------------------------------------------- 8d. trawa, patyczki, grudki ziemi, bryłki śniegu
def paski(u, v):
    """Pięć pasków koloru wzdłuż źdźbła: ciemny patyk, brązowa słoma, jasna słoma, oliwkowa trawa, zgniła trawa."""
    P = np.array([[.088, .056, .036], [.215, .130, .066], [.420, .290, .145], [.220, .200, .080], [.120, .100, .048]]); i = np.clip((u * 5).astype(int), 0, 4); X = np.stack([u * 60, v * 14, 0 * u], -1); kol = P[i] * (1 + .5 * szum(X, 1., 95) + .25 * szum(X, 3.1, 96))[..., None]; kol = mie(kol, P[1] * .6, sm(v, .75, 1) * .5); return dict(plaska=1, kol=np.clip(kol, .004, 1), szor=.82 + 0 * u, ao=.75 + .25 * sm(v, 0, .25))


def gleba(u, v): X = np.stack([u, v, 0 * u], -1); a = szum(X, 9, 97) + .6 * szum(X, 23, 98); return dict(P=X * .02 + np.stack([0 * u, 0 * u, a * .0011], -1), kol=mie(np.array([.040, .026, .015]), np.array([.150, .105, .055]), sm(a, -.4, .7)), szor=.95 + 0 * u, ao=.75 + .25 * sm(a, -.5, .2))


def puch(u, v): X = np.stack([u * 1.55, v, 0 * u], -1); return dict(P=X * .02 + np.stack([0 * u, 0 * u, grudy(X, 7, 87, .55, .10) * .0005 + grudy(X, 17, 88, .5, .08) * .00025 + szum(X, 46, 86) * .00014], -1), kol=SNIEG * (1 + .03 * szum(X, 12, 89))[..., None], szor=.86 + 0 * u, ao=.86 + .14 * sm(grudy(X, 7, 87, .55, .06), 0, .3))


def zdzblo(K, A, W, B, r0, r1, pas, g):
    """Cienki graniastosłup trójkątny od A przez W do B (13 trójkątów)."""
    C = np.array([A, .25 * A + .5 * W + .25 * B, B]); Z = nrm(np.gradient(C, axis=0)); a = nrm(np.cross(Z, nrm(g.normal(size=3)))); b = np.cross(Z, a); R = [r0, (r0 + r1) / 2, r1 * .6]; V, UV, F = [], [], []
    for i in range(3):
        for k in range(3): f = k * 2 * math.pi / 3; V.append(C[i] + (a[i] * math.cos(f) + b[i] * math.sin(f)) * R[i]); UV.append([(pas + .3 + .2 * k) / 5, .04 + .46 * i])
    for i in range(2):
        for k in range(3): p, q = i * 3 + k, i * 3 + (k + 1) % 3; F += [[p, q, q + 3], [p, q + 3, p + 3]]
    F.append([6, 7, 8]); UV = np.array(UV); return Siatka(V, F, K.uv(UV[:, 0], UV[:, 1]), wz=[])


IKO = np.array([(0, 1, 1.618), (0, -1, 1.618), (0, 1, -1.618), (0, -1, -1.618), (1, 1.618, 0), (-1, 1.618, 0), (1, -1.618, 0), (-1, -1.618, 0), (1.618, 0, 1), (-1.618, 0, 1), (1.618, 0, -1), (-1.618, 0, -1)]) / 1.902


OKT = np.array([(1, 0, 0), (0, 1, 0), (-1, 0, 0), (0, -1, 0), (.1, .1, .9), (.1, -.1, -.9)], float); OKT_F = np.array([(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4), (1, 0, 5), (2, 1, 5), (3, 2, 5), (0, 3, 5)])


def dwudziestoscian():
    F = [(i, j, k) for i in range(12) for j in range(i + 1, 12) for k in range(j + 1, 12) if all(np.linalg.norm(IKO[a] - IKO[b]) < 1.1 for a, b in ((i, j), (j, k), (i, k)))]; return np.array([f if np.cross(IKO[f[1]] - IKO[f[0]], IKO[f[2]] - IKO[f[0]]) @ IKO[f[0]] > 0 else f[::-1] for f in F])


def brylka(ziarno, px, n):
    """Bryłka śniegu o promieniu ok. 1 (skalowana przy ustawianiu): kilka zlepionych grudek."""
    g = np.random.default_rng(ziarno); S = nrm(g.normal(size=(7, 3))) * g.uniform(.25, .55, (7, 1)); Rk = g.uniform(.42, .66, 7)
    def r(D, drobne=True):
        w = np.full(D.shape[:-1], .45)
        for c, q in zip(S, Rk): b = D @ c; de = b * b - (c @ c - q * q); w = -smin(-w, -(b + np.sqrt(np.maximum(de, 0))) * (de > 0), .10)
        P = D * w[..., None]; w = w * .55 + .36 + .16 * szum(P, 1.8, ziarno); return w + (grudy(P, 1.7, ziarno + 1, .55, .25) - .3) * .16 + (grudy(P, 6.5, ziarno + 2, .5, .12) - .3) * .045 + szum(P, 18, ziarno + 3) * .024 + szum(P, 36, ziarno + 6) * .014 if drobne else w
    def karta(s):
        def fn(u, v): D = kier(s, u, v); P = D * r(D)[..., None]; a = grudy(P, 1.7, ziarno + 1, .55, .25); return dict(P=P, kol=mie(SNIEG * (1 + .03 * szum(P, 30, ziarno + 4))[..., None], LOD, sm(szum(P, 3, ziarno + 5), .25, .5) * .35), szor=.86 + 0 * u, ao=(1 - np.clip(.12 - a, 0, 1) * .7) * (.62 + .38 * sm(D[..., 2], -.7, .1)))
        return Karta(px, px, fn, 3)
    K = [karta(s) for s in range(6)]; return lambda: z_szescianu(K, lambda D: r(D, False), n)


# =================================================================== 9. rozmieszczenie szczegółów (piksele w kadrach referencji)
OCZY = [("przod", 207, 244, .0262, 41), ("przod", 297, 244, .0268, 42)]
USTA = [(197, 316, .0185, (.050, .052, .050)), (218.6, 331, .0185, (.170, .125, .078)), (244, 338, .0200, (.125, .096, .062)), (271, 338.6, .0172, (.115, .108, .092)), (293, 330, .0160, (.085, .080, .068)), (312, 317, .0162, (.120, .108, .084))]
GUZIKI = dict(
    guziki_srodek=[(252, 444, .0278, (.013, .014, .017), (.017, .018, .022), 0, None), (252, 506, .0238, (.080, .062, .044), (.050, .040, .030), 1, None), (253, 570, .0270, (.014, .013, .013), (.012, .012, .013), 0, (.090, .058, .034))],
    guziki_dol=[(254, 685, .0282, (.060, .053, .050), (.020, .020, .023), 0, None), (252, 757, .0240, (.330, .255, .155), (.270, .195, .110), 0, None)])
KAM_D = [(292, 724, .0178, (.150, .112, .070)), (240, 891, .0225, (.120, .092, .064))]
# (ujęcie, początek, koniec, odstawanie końca [mm], ugięcie [mm], promień [mm], pasek)
ZDZBLA = [("przod", (435, 742), (457, 770), 12, 1, 1.7, 0), ("przod", (405, 729), (406, 752), 5, 0, 1.2, 1), ("przod", (68, 746), (49, 761), 10, 1, 1.0, 1), ("przod", (93, 816), (82, 839), 7, 2, .9, 1), ("przod", (155, 862), (157, 893), 8, 3, .8, 2), ("przod", (291, 842), (287, 860), 6, 0, 1.2, 1), ("przod", (359, 851), (365, 866), 6, 0, 1.6, 0), ("przod", (399, 896), (421, 921), 14, -3, .9, 2), ("przod", (105, 904), (93, 916), 8, 0, 1.0, 1), ("przod", (198, 416), (181, 431), 5, 6, .6, 2), ("przod", (397, 530), (408, 550), 9, 4, .6, 1), ("przod", (142, 286), (143, 306), 4, 2, .8, 1), ("przod", (362, 275), (363, 290), 4, 0, .9, 2), ("przod", (194, 803), (201, 797), 5, 0, 1.4, 0), ("przod", (141, 852), (128, 838), 9, 2, .8, 3), ("przod", (143, 858), (146, 888), 9, 4, .8, 4), ("przod", (139, 850), (150, 832), 8, 2, .7, 3), ("przod", (396, 878), (404, 860), 9, 2, .8, 3), ("przod", (392, 890), (378, 912), 8, 3, .8, 4), ("przod", (180, 351), (190, 346), 4, 3, .6, 2),
    ("tyl", (134, 840), (97, 871), 13, 7, .9, 3), ("tyl", (133, 841), (111, 859), 12, 4, .9, 3), ("tyl", (136, 842), (160, 894), 12, 7, .9, 1), ("tyl", (135, 843), (147, 868), 11, 3, .8, 3), ("tyl", (132, 838), (107, 836), 10, 3, .8, 3), ("tyl", (134, 836), (124, 820), 9, 2, .8, 4), ("tyl", (137, 838), (150, 826), 9, 2, .7, 3), ("tyl", (294, 775), (285, 801), 9, 3, .8, 3), ("tyl", (296, 773), (305, 755), 9, 1, 1.0, 1), ("tyl", (297, 777), (328, 787), 9, 3, .7, 2), ("tyl", (293, 773), (280, 766), 8, 2, .7, 3), ("tyl", (386, 724), (394, 711), 8, 1, 1.9, 1), ("tyl", (239, 726), (247, 734), 5, 0, 1.1, 0), ("tyl", (218, 575), (218, 591), 5, 1, 1.0, 2), ("tyl", (305, 340), (311, 330), 6, 0, 1.4, 0), ("tyl", (404, 902), (416, 910), 8, 0, .9, 1), ("tyl", (223, 218), (230, 229), 4, 1, .7, 1), ("tyl", (204, 713), (212, 722), 6, 1, 1.2, 0),
    ("lewo", (189, 744), (170, 764), 7, 0, 1.3, 0), ("lewo", (259, 764), (281, 804), 10, -2, 1.9, 0), ("lewo", (317, 846), (291, 861), 6, 0, 1.0, 1), ("lewo", (295, 867), (295, 892), 6, 2, .8, 1), ("lewo", (389, 564), (396, 578), 8, 2, .7, 1), ("lewo", (436, 740), (452, 747), 9, 1, .8, 1), ("lewo", (81, 825), (82, 838), 5, 0, .9, 1), ("lewo", (196, 910), (212, 898), 9, 2, .8, 3), ("lewo", (195, 912), (182, 896), 9, 2, .8, 3), ("lewo", (198, 914), (214, 922), 8, 2, .8, 4), ("lewo", (266, 357), (276, 362), 4, 3, .6, 2),
    ("prawo", (217, 744), (180, 766), 9, 2, 1.3, 0), ("prawo", (219, 781), (227, 802), 6, 3, .8, 2), ("prawo", (179, 858), (197, 877), 7, 2, .9, 1), ("prawo", (309, 835), (320, 859), 8, 2, .9, 1), ("prawo", (310, 834), (299, 861), 7, 3, .7, 2), ("prawo", (274, 927), (268, 965), 9, 2, 1.2, 1), ("prawo", (272, 929), (283, 928), 5, 1, .9, 2), ("prawo", (102, 724), (120, 723), 6, 0, 1.4, 1), ("prawo", (114, 726), (119, 715), 6, 0, 1.6, 0), ("prawo", (66, 743), (58, 733), 8, 0, 1.0, 1), ("prawo", (65, 749), (47, 769), 10, 2, .9, 1), ("prawo", (343, 903), (350, 911), 5, 2, .7, 2), ("prawo", (434, 822), (438, 837), 7, 1, .9, 1), ("prawo", (119, 464), (110, 453), 7, 1, .7, 1), ("prawo", (322, 418), (321, 435), 4, 5, .6, 2), ("prawo", (274, 520), (282, 531), 5, 2, .8, 1), ("prawo", (244, 604), (254, 596), 5, 3, .7, 2), ("prawo", (256, 285), (258, 297), 6, 0, 1.2, 0), ("prawo", (222, 218), (231, 208), 5, 3, .7, 1), ("prawo", (151, 333), (156, 343), 4, 1, .7, 1)]
GRUDKI = [("przod", 141, 853, 7), ("przod", 396, 884, 6), ("tyl", 135, 841, 7), ("tyl", 295, 775, 5), ("tyl", 236, 881, 5), ("tyl", 206, 673, 3), ("tyl", 372, 816, 3), ("lewo", 197, 911, 7), ("prawo", 216, 746, 3), ("tyl", 272, 527, 2), ("lewo", 297, 740, 2)]     # ziemia: ujęcie, piksel, liczba grudek


# ręce: x i z z ujęcia od przodu, y (głębokość) z ujęć bocznych; l = lewa strona bałwana (-x)
def _p(x, y, g): return ((250 - x) / SK, g, (PPY - y) / SK + WYS)


RECE = dict(
    l=dict(wej=(378, 463, -.012), glowna=[(350, 477, -.006), (378, 463, -.012), (402, 451, -.016), (424, 442, -.024), (446, 425, -.030), (474, 416, -.041), (502, 402, -.047), (533, 387, -.058)], r=[17.5, 17.0, 15.6, 14.2, 14.6, 12.4, 11.8, 11.2], gora=[(442, 428, -.028), (447, 414, -.016), (455, 394, -.004), (465, 367, .014)], rg=[9.5, 7.6, 7.2, 6.6], dol=[(444, 429, -.029), (454, 436, -.024), (471, 441, -.026), (492, 446, -.030)], rd=[8, 5.8, 5.2, 4.8], z=700),
    p=dict(wej=(124, 464, -.018), glowna=[(152, 478, -.012), (124, 464, -.018), (102, 451, -.026), (87, 440, -.033), (55, 420, -.046), (30, 405, -.056), (0, 392, -.068), (-32, 376, -.078)], r=[17.5, 17.0, 15.6, 14.4, 14.4, 12.6, 12.0, 11.4], gora=[(56, 420, -.045), (50, 408, -.038), (44, 388, -.030), (32, 361, -.018)], rg=[9.5, 7.8, 7.2, 6.6], dol=[(58, 424, -.046), (47, 432, -.052), (25, 438, -.066), (-4, 446, -.080)], rd=[8, 6.0, 5.2, 4.6], z=800))
MARCHEW = dict(P=[(.001, .160, 1.2490), (0, .206, 1.2420), (-.003, .243, 1.2370), (-.001, .285, 1.2275), (.003, .322, 1.2240), (.004, .358, 1.2150), (.001, .380, 1.2135), (-.002, .392, 1.2085)], R=[.0320, .0335, .0312, .0262, .0232, .0150, .0092, .0026])
BRYLY = [("przod", 128, 958, .052, 0), ("przod", 160, 968, .040, 1), ("przod", 362, 962, .056, 1), ("przod", 392, 975, .036, 0), ("przod", 330, 972, .030, 2), ("tyl", 187, 966, .030, 1), ("tyl", 122, 956, .050, 1), ("tyl", 292, 966, .040, 0), ("tyl", 350, 958, .036, 2), ("lewo", 266, 960, .050, 1), ("lewo", 112, 960, .055, 0), ("lewo", 372, 956, .052, 1), ("prawo", 163, 955, .062, 0), ("prawo", 245, 967, .034, 1), ("prawo", 352, 956, .056, 0), ("prawo", 206, 972, .026, 2), ("przod", 258, 960, .018, 2), ("przod", 272, 968, .020, 2)]     # większe bryłki: ujęcie, piksel, promień, wzór


def poziom(n, d, R):
    """Średnia odległość powierzchni wokół kierunku d: na tej wysokości leży guzik."""
    a = ramka(d); r = KULE[n]["gladka"].mean(); D = nrm(np.array([d + (a[:, 0] * math.cos(k) + a[:, 1] * math.sin(k)) * R / r * s for s in (.5, 1., 1.5) for k in np.arange(10) * .628])); return float((rzezba(n, D, False) * (D @ d)).mean() + .0008)


def na_ziemi(w, x, y): o, k = promien(w, x, y); return o - k * o[2] / k[2]


# środki węzłów ustalone w pierwszej wersji - gra już na nich stoi, więc się nie zmieniają (x, y, z w układzie roboczym)
SRODKI = dict(oczy=(-0.0044, 0.1793, 1.2989), usta=(-0.0071, 0.1859, 1.146), guziki_srodek=(-0.0042, 0.2533, 0.819), guziki_dol=(-0.025, 0.3174, 0.3194))


def sceneria():
    """Karty i funkcje budujące siatki: węzeł -> (początek układu albo None = środek, funkcja zwracająca siatkę we współrzędnych sceny)."""
    W = {}; sn = Karta(150, 84, puch, 3); dw = dwudziestoscian(); g = np.random.default_rng(5); miej = {}; kule_g = dict(guziki_srodek="kula_srodek", guziki_dol="kula_dol")
    for gr, w in kule_g.items():                         # najpierw miejsca dociśnięte pod guzikami
        miej[gr] = [trafienie("przod", q[0], q[1], [w])[1:] for q in GUZIKI[gr]]
        for (P, d), q in zip(miej[gr], GUZIKI[gr]): KULE[w]["docisk"].append((d, poziom(w, d, q[2]), q[2]))
    for A in RECE.values(): k, C = krzywa([_p(*q) for q in A["glowna"]], A["r"], 256)[:2]; q = C - os_kuli("kula_srodek"); d = np.linalg.norm(q, axis=1); i = int(np.argmax(d > rzezba("kula_srodek", q / d[:, None], False))); KULE["kula_srodek"]["dziury"].append((q[i] / d[i], .026, .0205, 1.))
    q = np.array(MARCHEW["P"][1]) - os_kuli("glowa"); KULE["glowa"]["dziury"].append((nrm(q), .0060, .035, 0.))
    T = {n: [karta_kuli(n, s, int(K["px"] * {("kula_dol", 4): .72, ("kula_dol", 5): .5, ("kula_srodek", 4): .7, ("kula_srodek", 5): .7, ("glowa", 5): .65}.get((n, s), 1))) for s in range(6)] for n, K in KULE.items()}; sp = [Spoina("kula_dol", "kula_srodek", Z_SRODEK, 400, 1060, 76), Spoina("kula_srodek", "glowa", Z_GLOWA, 450, 790, 70)]
    for n, K in KULE.items(): W[n] = (os_kuli(n), lambda n=n, K=K: zlacz([adaptacyjna(T[n], lambda D: rzezba(n, D, False), K["n"], K["tr"]).kopia(t=os_kuli(n))] + ([sp[0].siatka(88), sp[1].siatka(66), drobnica()] if n == "kula_srodek" else [])))
    def drobnica():
        """Grudki przyklejone do śniegu w spoinach."""
        h = np.random.default_rng(31); L = []
        for S, ile in ((sp[0], 15), (sp[1], 9)):
            for _ in range(ile): u, v = h.uniform(0, 1), h.uniform(.12, .88); X = S.bryla(np.array([u]), np.array([v]), False)[0][0]; r = .0035 + .0055 * h.random() ** 2; L.append(Siatka(IKO * h.uniform(.55, 1.35, (12, 1)) * h.uniform(.65, 1.2, (1, 3)), dw, sn.uv(.5 + IKO[:, 0] * .45, .5 + IKO[:, 1] * .45), wz=[sn.wzor()]).kopia(ramka(h.normal(size=3), h.normal(size=3)), X, r))
        return zlacz(L)
    def osadz(fn, x, y, kula, wci, obrot):
        """Ustawia bryłkę na kuli: oś z na zewnątrz, wciśnięta o wci."""
        def f(): n, P, d = trafienie("przod", x, y, [kula]); N = nrm(normalna(n, d) * .5 + d); return fn().kopia(ramka(N) @ obr(obrot), P - N * wci)
        return f
    grupa = lambda L: (lambda: zlacz([f() for f in L]))
    W["oczy"] = (None, grupa([osadz(kamien(z, r, 56, 5, "wegiel", (.016, .017, .020), (1.05, .95, 1)), x, y, "glowa", r * .12, g.uniform(0, 6)) for w, x, y, r, z in OCZY]))
    m = Rura(MARCHEW["P"], MARCHEW["R"], marchew_relief, 200, 1150); W["nos"] = (np.array(MARCHEW["P"][1]), lambda m=m: zlacz([m.siatka([0, .14, .20, .27, .34, .41, .48, .55, .62, .69, .76, .83, .89, .94, .98, 1], 18), m.czubek(1, 18, .0012), m.czubek(0, 18, 0)]))
    W["usta"] = (None, grupa([osadz(kamien(60 + i, r, 36, 5, "kamyk", k, (1.12, .92, 1)), x, y, "glowa", r * .15, g.uniform(0, 6)) for i, (x, y, r, k) in enumerate(USTA)]))
    for gr, w in kule_g.items():
        fs = []
        for i, ((P, d), (x, y, R, kol, rant, nit, pl)) in enumerate(zip(miej[gr], GUZIKI[gr])): b = guzik(500 + i * 13 + 40 * (w == "kula_dol"), R, kol, rant, nit, pl); fs.append(lambda b=b, i=i, d=d, o=g.uniform(-.25, .25), w=w: b().kopia(ramka(d) @ obr(o), os_kuli(w) + d * (KULE[w]["docisk"][i][1] + .0014)))
        if w == "kula_dol": fs += [osadz(kamien(80 + i, r, 40, 4, "kamyk", k, (1.1, .95, .95)), x, y, w, r * .2, g.uniform(0, 6)) for i, (x, y, r, k) in enumerate(KAM_D)]
        W[gr] = (None, grupa(fs))
    kol = Karta(56, 56, przekroj, 3)
    for s, A in RECE.items():
        gl = Rura([_p(*q) for q in A["glowna"]], np.array(A["r"]) / 1000, kora(A["z"]), 124, 1100, [(.28, .014, .0018), (.42, .018, .0034), (.56, .034, .0034), (.70, .014, .0026), (.86, .013, .0022)]); go = Rura([_p(*q) for q in A["gora"]], np.array(A["rg"]) / 1000, kora(A["z"] + 20, 1.08), 56, 950, [(.30, .04, .0012), (.55, .035, .0018)]); do = Rura([_p(*q) for q in A["dol"]], np.array(A["rd"]) / 1000, kora(A["z"] + 40, 1.08), 44, 950, [(.5, .04, .0014), (.75, .03, .0010)])
        kk = gl.k[1]; b = kk[180]; kz = nrm(kk[190] - kk[170]); bok = nrm(np.cross(kz, [.3, 1., .5 if s == "l" else -.4])); sek = Rura([b, b + bok * .014 + kz * .003, b + bok * .027 + kz * .010], [.0068, .0056, .0050], kora(A["z"] + 60, 1.05), 40, 950)                     # krótki ucięty sęk
        W["reka_" + s] = (np.array(_p(*A["wej"])), lambda gl=gl, go=go, do=do, sek=sek: zlacz([gl.siatka([0, .10, .16, .20, .24, .28, .32, .36, .39, .42, .45, .49, .53, .57, .61, .66, .70, .74, .79, .83, .86, .90, .95, 1], 11), gl.denko(kol, 1, 11), gl.denko(kol, 0, 11, True), go.siatka([0, .15, .28, .40, .52, .60, .72, .86, 1], 8), go.denko(kol, 1, 8), do.siatka([0, .2, .38, .5, .62, .75, .88, 1], 7), do.denko(kol, 1, 7), sek.siatka([0, .6, 1], 7), sek.denko(kol, 1, 7)]))
    pas = Karta(60, 96, paski, 3); zie = Karta(56, 56, gleba, 3); zdzbla = []
    def zdz(w, a, b, od, ug, r, p, z):
        g = np.random.default_rng(z); A = next(q for q in (trafienie(w, a[0] + np.sign(250 - a[0]) * i, a[1]) for i in range(0, 60, 2)) if q); B = trafienie(w, *b); n, Pa, da = A; o, k = promien(w, *b)
        if B is None or B[0] != n: Pb = o + k * ((Pa - o) @ k); db = nrm(Pb - os_kuli(n))                                             # koniec wystaje poza obrys
        else: Pb, db = B[1], B[2]
        Pa, Pb = Pa - da * .004, Pb + db * od * .0007; sr = (Pa + Pb) / 2 + (da + db) * .5 * (od * .0006 + .002); return n, zdzblo(pas, Pa, sr + nrm(np.cross(Pb - Pa, da)) * ug * .0025, Pb, r * .001, r * .00055, p, g)
    def zrob_smieci(n):
        if not zdzbla: zdzbla.extend(zdz(*q, 900 + i) for i, q in enumerate(ZDZBLA))
        L = [s for m, s in zdzbla if m == n]
        for i, (w, x, y, ile) in enumerate(GRUDKI):
            h = np.random.default_rng(1200 + i)
            for _ in range(ile):
                t = trafienie(w, x + h.normal() * 5, y + h.normal() * 5)
                if t and t[0] == n: r = h.uniform(.0018, .0046); V = OKT * h.uniform(.65, 1.3, (6, 1)) * r; q = .5 + OKT[:, :2] * .42; L.append(Siatka(V, OKT_F, zie.uv(q[:, 0], q[:, 1]), wz=[zie.wzor()]).kopia(ramka(t[2], h.normal(size=3)), t[1] - t[2] * r * .10))
        return zlacz(L)
    for n, m in (("kula_dol", "smieci_dol"), ("kula_srodek", "smieci_srodek"), ("glowa", "smieci_glowa")): W[m] = (os_kuli(n), lambda n=n: zrob_smieci(n))
    wz = [brylka(300 + i, a, n) for i, (a, n) in enumerate(((84, 3), (72, 3), (44, 2)))]
    def okruchy():
        B = [b() for b in wz]; h = np.random.default_rng(77); L = []
        def obrot(): return ramka(h.normal(size=3) * (.35, .35, 0) + (0, 0, 1), h.normal(size=3))
        for w, x, y, r, i in BRYLY: X = na_ziemi(w, x, y); L.append(B[i].kopia(obrot(), X + (0, 0, r * .30), r))
        def przy():                                      # większość drobnicy leży przy dużych bryłkach, reszta dookoła
            if h.random() < .75: w, x, y, r, i = BRYLY[h.integers(len(BRYLY))]; X = na_ziemi(w, x, y); k = h.uniform(0, 6.283); return X[0] + math.cos(k) * r * h.uniform(.9, 1.7), X[1] + math.sin(k) * r * h.uniform(.9, 1.7)
            k, q = h.uniform(0, 6.283), .23 + abs(h.normal()) * .15; return math.cos(k) * q, math.sin(k) * q
        for _ in range(16): r = h.uniform(.013, .028); L.append(B[2].kopia(obrot(), (*przy(), r * .35), r))
        for _ in range(28): r = h.uniform(.005, .014); L.append(Siatka(IKO * h.uniform(.75, 1.2, (12, 1)), dw, sn.uv(.5 + IKO[:, 0] * .45, .5 + IKO[:, 1] * .45), wz=[sn.wzor()]).kopia(obrot(), (*przy(), r * .45), r))
        m = 36; k = np.arange(m + 1) / m * 2 * math.pi; rz = np.array([(.160, .030), (.228, .040), (.300, .022), (.385, -.016)]); V, UV = [], []          # wał sypkiego śniegu, w którym siedzi kula
        for j, (q, w) in enumerate(rz): X = np.stack([np.cos(k), np.sin(k), 0 * k], 1); a, b = szum(X, 3.1, 70), szum(X, 7.3, 71); f = q * (1 + (0, .08, .20, .24)[j] * a + (0, .05, .06, .05)[j] * b); V.append(np.c_[X[:, :2] * f[:, None], w * (1 + (.0, .9, 1.3, 0)[j] * b + (0, .5, .5, 0)[j] * a)]); c = np.arange(m + 1) / 6; UV.append(np.c_[np.abs((c + 1) % 2 - 1), 0 * c + j / 3])
        V, UV = np.concatenate(V), np.concatenate(UV); i, j = np.meshgrid(np.arange(m), np.arange(3), indexing="ij"); a = (j * (m + 1) + i).ravel(); G = np.arange(len(V)); G[m::m + 1] = G[::m + 1]; L.append(Siatka(V, np.concatenate([np.stack([a, a + m + 1, a + m + 2], 1), np.stack([a, a + m + 2, a + 1], 1)]), sn.uv(UV[:, 0], UV[:, 1]), G, wz=[sn.wzor()])); return zlacz(L)
    W["okruchy"] = (np.zeros(3), okruchy)
    for n, o in SRODKI.items(): W[n] = (np.array(o), W[n][1])
    return W


# =================================================================== 10. wypiekanie atlasu
def rasteryzuj(S, N, T, Z):
    """Normalne i styczne lekkiej siatki w środkach tekseli."""
    H = N.shape[0]
    for f in S.F:
        p = S.UV[f]; x0, y0 = np.maximum(np.floor(p.min(0) - .5).astype(int), 0); x1, y1 = np.minimum(np.ceil(p.max(0) + .5).astype(int), H); d = (p[1, 0] - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (p[1, 1] - p[0, 1])
        if abs(d) < 1e-6 or x1 <= x0 or y1 <= y0: continue
        X, Y = np.arange(x0, x1) + .5, (np.arange(y0, y1) + .5)[:, None]; b = ((X - p[0, 0]) * (p[2, 1] - p[0, 1]) - (p[2, 0] - p[0, 0]) * (Y - p[0, 1])) / d; c = ((p[1, 0] - p[0, 0]) * (Y - p[0, 1]) - (X - p[0, 0]) * (p[1, 1] - p[0, 1])) / d; a = 1 - b - c; m = (a > -.02) & (b > -.02) & (c > -.02)
        if not m.any(): continue
        W = np.stack([a[m], b[m], c[m]], 1); i, j = np.nonzero(m); N[i + y0, j + x0] = W @ S.N[f]; T[i + y0, j + x0] = W @ S.T[f]; Z[i + y0, j + x0] = S.w[f[0]]


def wypiecz(siatki):
    R = ATLAS; N = np.zeros((R, R, 3), np.float32); T = np.zeros_like(N); Z = np.zeros((R, R), np.float32); kol = np.full((R, R, 3), SNIEG, np.float32); orm = np.zeros_like(kol); orm[..., :2] = (1, .85); nor = np.zeros_like(kol); nor[..., 2] = 1
    for S in siatki: rasteryzuj(S, N, T, Z)
    log("rasteryzacja")
    for K in KARTY:
        p = K.pad; ys, xs = slice(K.y - p, K.y + K.h + p), slice(K.x - p, K.x + K.w + p); v, u = np.meshgrid(1 - (np.arange(-p, K.h + p) + .5) / K.h, (np.arange(-p, K.w + p) + .5) / K.w, indexing="ij"); D = K.fn(u, v); kol[ys, xs] = np.clip(D["kol"], 0, 1); orm[ys, xs, 0] = np.clip(D["ao"], 0, 1); orm[ys, xs, 1] = np.clip(D["szor"], .05, 1)
        if "plaska" in D: continue
        n, t, z = N[ys, xs].copy(), T[ys, xs].copy(), Z[ys, xs].copy()
        for _ in range(p + max(K.w, K.h) // 2):                                                                                       # rozciągnięcie ramek na margines
            pu = z == 0
            if not pu.any(): break
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                zz = np.roll(z, (dy, dx), (0, 1)); m = pu & (zz != 0) & (z == 0)
                if dy: m[0 if dy == 1 else -1] = 0
                if dx: m[:, 0 if dx == 1 else -1] = 0
                n[m] = np.roll(n, (dy, dx), (0, 1))[m]; t[m] = np.roll(t, (dy, dx), (0, 1))[m]; z[m] = zz[m]
        P = D["P"]; H = nrm(np.cross(np.gradient(P, axis=1), -np.gradient(P, axis=0))) * z[..., None]; n = nrm(n); t = nrm(t - n * (t * n).sum(-1, keepdims=True)); b = np.cross(n, t) * z[..., None]; q = np.stack([(H * t).sum(-1), (H * b).sum(-1), (H * n).sum(-1)], -1); q[..., 2] = np.maximum(q[..., 2], .12); nor[ys, xs] = nrm(q)
    return kol, nor, orm


def srgb(x): return np.where(x <= .0031308, x * 12.92, 1.055 * np.maximum(x, 1e-9) ** (1 / 2.4) - .055)


def zapisz_px(A, plik, jakosc=90):
    """Tablica H x W x 3 (wiersze od góry, wartości już zakodowane) -> JPG albo PNG."""
    h, w = A.shape[:2]; im = bpy.data.images.new("t", w, h, is_data=True); im.pixels.foreach_set(np.concatenate([np.clip(A[::-1], 0, 1), np.ones((h, w, 1))], 2).astype(np.float32).ravel()); im.file_format = "JPEG" if plik.endswith("jpg") else "PNG"; im.filepath_raw = plik; im.save(quality=jakosc); bpy.data.images.remove(im); return os.path.getsize(plik)


def wczytaj_px(p): im = bpy.data.images.load(p); im.colorspace_settings.name = "Non-Color"; w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); return a.reshape(h, w, 4)[::-1, :, :3].copy()


# =================================================================== 11. zapis GLB i pliku .blend
def do_gl(v): v = np.asarray(v, float); return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1) + 0.


def zapisz_glb(W, obrazy, plik):
    """Własny zapis: bufory bez przeplotu, bez rozszerzeń, jeden materiał."""
    bw, bufory, acc, meshes, nodes = [b""], [], [], [], []
    def dodaj(a, cel=None):
        a = a if isinstance(a, bytes) else a.tobytes(); v = dict(buffer=0, byteOffset=len(bw[0]), byteLength=len(a))
        if cel: v["target"] = cel
        bw[0] += a + b"\0" * (-len(a) % 4); bufory.append(v); return len(bufory) - 1
    def akc(a, typ, ct, cel, mm=False):
        q = dict(bufferView=dodaj(a, cel), componentType=ct, count=len(a), type=typ)
        if mm: q["min"], q["max"] = a.min(0).tolist(), a.max(0).tolist()
        acc.append(q); return len(acc) - 1
    f4 = lambda a: np.ascontiguousarray(a, np.float32)
    for n, (o, S) in W.items():
        A = dict(POSITION=akc(f4(do_gl(S.V - o)), "VEC3", 5126, 34962, True), NORMAL=akc(f4(do_gl(S.N)), "VEC3", 5126, 34962), TEXCOORD_0=akc(f4(S.UV / ATLAS), "VEC2", 5126, 34962))
        meshes.append(dict(name=n, primitives=[dict(attributes=A, indices=akc(S.F.astype(np.uint16).ravel(), "SCALAR", 5123, 34963), material=0)])); nodes.append(dict(name=n, mesh=len(meshes) - 1, translation=[round(float(x), 4) + 0. for x in do_gl(o)]))
    im = [dict(name=n, mimeType="image/jpeg", bufferView=dodaj(open(p, "rb").read())) for n, p in obrazy]; bw = bw[0]
    J = dict(asset=dict(version="2.0", generator="buduj_balwana.py"), scene=0, scenes=[dict(name="balwan", nodes=list(range(len(nodes))))], nodes=nodes, meshes=meshes, accessors=acc, bufferViews=bufory, buffers=[dict(byteLength=len(bw))], images=im, samplers=[dict(magFilter=9729, minFilter=9987, wrapS=33071, wrapT=33071)], textures=[dict(source=i, sampler=0) for i in range(3)], materials=[dict(name="Balwan", pbrMetallicRoughness=dict(baseColorTexture=dict(index=0), metallicRoughnessTexture=dict(index=2), metallicFactor=1, roughnessFactor=1), normalTexture=dict(index=1), occlusionTexture=dict(index=2))])
    j = json.dumps(J, separators=(",", ":")).encode(); j += b" " * (-len(j) % 4)
    with open(plik, "wb") as f: f.write(struct.pack("<III", 0x46546C67, 2, 28 + len(j) + len(bw)) + struct.pack("<II", len(j), 0x4E4F534A) + j + struct.pack("<II", len(bw), 0x004E4942) + bw)
    return os.path.getsize(plik)


def do_blend(W, obrazy, plik):
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; sc.unit_settings.system = "METRIC"; m = bpy.data.materials.new("Balwan"); m.use_nodes = True; t = m.node_tree; b = next((q for q in t.nodes if q.type == "BSDF_PRINCIPLED"), None) or t.nodes.new("ShaderNodeBsdfPrincipled"); w = []
    for i, (n, p) in enumerate(obrazy): im = bpy.data.images.load(p); im.name = n; im.colorspace_settings.name = "Non-Color" if i else "sRGB"; im.pack(); q = t.nodes.new("ShaderNodeTexImage"); q.image = im; q.location = (-900, 300 - 320 * i); w.append(q)
    t.links.new(w[0].outputs[0], b.inputs["Base Color"]); nm = t.nodes.new("ShaderNodeNormalMap"); nm.location = (-500, -100); t.links.new(w[1].outputs[0], nm.inputs["Color"]); t.links.new(nm.outputs[0], b.inputs["Normal"]); sp = t.nodes.new("ShaderNodeSeparateColor"); sp.location = (-500, -400); t.links.new(w[2].outputs[0], sp.inputs[0]); t.links.new(sp.outputs[1], b.inputs["Roughness"]); t.links.new(sp.outputs[2], b.inputs["Metallic"])
    def ob(n, V, F, o, N=None, UV=None):
        me = bpy.data.meshes.new(n); me.from_pydata((V - o).tolist(), [], F.tolist()); x = bpy.data.objects.new(n, me); x.location = o
        if UV is not None: l = me.uv_layers.new(name="UV"); i = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", i); q = UV / ATLAS; q[:, 1] = 1 - q[:, 1]; l.data.foreach_set("uv", q[i].astype(np.float32).ravel()); me.materials.append(m)
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if N is not None: me.normals_split_custom_set_from_vertices(N.tolist())
        return x
    kg = bpy.data.collections.new("Balwan_gra"); kr = bpy.data.collections.new("Rzezba_wysoka"); sc.collection.children.link(kg); sc.collection.children.link(kr)
    for n, (o, S) in W.items(): kg.objects.link(ob(n, S.V, S.F, np.asarray(o, float), S.N, S.UV))
    for n in KULE:                                       # gęsta rzeźba kul (podgląd; normalne w atlasie są liczone wprost z tego samego wzoru)
        k = 110; q = np.linspace(0, 1, k + 1); U, Q = np.meshgrid(q, q, indexing="ij"); i, j = np.meshgrid(np.arange(k), np.arange(k), indexing="ij"); a = (i * (k + 1) + j).ravel(); f = np.stack([a, a + k + 1, a + k + 2, a + 1], 1); D = np.concatenate([kier(s, U.ravel(), Q.ravel()) for s in range(6)]); _, ix, inv = np.unique(np.round(D * 1e5).astype(int), axis=0, return_index=True, return_inverse=True); D = D[ix]; F = inv.ravel()[np.concatenate([f + s * (k + 1) ** 2 for s in range(6)])]; kr.objects.link(ob("rzezba_" + n, D * rownolegle(lambda d: rzezba(n, d), D)["r"][:, None] + os_kuli(n), F, os_kuli(n)))
    kr.hide_viewport = kr.hide_render = True; bpy.ops.wm.save_as_mainfile(filepath=plik, compress=True); log("blend", round(os.path.getsize(plik) / 1e6, 2), "MB")


def buduj():
    global FOTO
    bpy.ops.wm.read_factory_settings(use_empty=True); FOTO = zdjecie(); profile()
    for n in KULE: klepniecia(n)
    if args.podglad:
        os.makedirs(args.podglad, exist_ok=True)
        for i, a in enumerate(("wgl", "lod", "brud", "plama")): q = np.concatenate([FOTO[v][160:1010, :, i] for v in KOL], 1); zapisz_px(np.repeat((q * .25 + .5 if i == 0 else q)[..., None], 3, 2), os.path.join(args.podglad, a + ".png"))
    log("zdjecie i profile"); W = sceneria(); kul = [k for k in KARTY if k.w == k.h and k.w > 150]; sz = [k.w for k in kul]
    for s in np.arange(1.12, .7, -.01):                  # największa skala płatów kul, przy której wszystko mieści się w atlasie
        for k, a in zip(kul, sz): k.w = k.h = int(a * s)
        if uloz(ATLAS): break
    log("atlas: skala platow", round(float(s), 2), sorted({k.w for k in kul})); G = {}
    for n, (o, f) in W.items(): S = f(); o = (S.V.min(0) + S.V.max(0)) / 2 if o is None else o; G[n] = (np.round(o, 4), S)
    tr = {n: len(S.F) for n, (o, S) in G.items()}; log("trojkaty", sum(tr.values()), tr)
    kol, nor, orm = wypiecz(list({id(w): w for o, S in G.values() for w in S.wz}.values())); log("wypiek"); kat = args.podglad or tempfile.mkdtemp(prefix="balwan_"); O = []
    for n, A, q in (("balwan_kolor", srgb(kol), 86), ("balwan_normalne", nor * .5 + .5, 90), ("balwan_orm", orm, 76)): p = os.path.join(kat, n + ".jpg"); log(n, zapisz_px(A, p, q), "jakosc", q); O.append((n, p))
    siat = sum(32 * len(S.V) + 6 * len(S.F) for _, S in G.values()); q = 90
    while siat + sum(os.path.getsize(p) for _, p in O) > 2.94e6: q -= 2; log("normalne: jakosc", q, zapisz_px(nor * .5 + .5, O[1][1], q))
    os.makedirs(args.out, exist_ok=True); log("GLB", zapisz_glb(G, O, os.path.join(args.out, "balwan_gra.glb")), "B")
    for n, (o, S) in G.items(): print(f"  {n:14s} {tr[n]:5d}  poczatek GLB {np.round(do_gl(o), 4).tolist()}  min {np.round(do_gl(S.V).min(0), 3).tolist()} max {np.round(np.array([S.V[:, 0].max(), S.V[:, 2].max(), -S.V[:, 1].min()]), 3).tolist()}")
    if not args.bez_blend: do_blend(G, O, os.path.join(args.out, "balwan.blend"))
    if not args.podglad: shutil.rmtree(kat, ignore_errors=True)
    log("koniec")


# =================================================================== 12. kontrola GLB (osobny proces)
def karta_graficzna():
    pr = bpy.context.preferences.addons["cycles"].preferences
    for typ in ("OPTIX", "CUDA"):
        try: pr.compute_device_type = typ
        except TypeError: continue
        pr.get_devices()
        if any(d.type == typ for d in pr.devices):
            for d in pr.devices: d.use = d.type == typ
            bpy.context.scene.cycles.device = "GPU"; return


def sprawdz_siatki(obs):
    """Dziury, odwrócone ściany, zdegenerowane trójkąty - osobno dla każdego spójnego kawałka."""
    razem = 0
    for o in obs:
        me = o.data; V = np.array([o.matrix_world @ v.co for v in me.vertices]); F = np.array([p.vertices[:] for p in me.polygons]); razem += len(F); _, ix, G = np.unique(np.round(V * 2e5).astype(int), axis=0, return_index=True, return_inverse=True); G = G.ravel(); f = G[F]; lab = np.arange(len(ix))
        while True:
            m = lab[f].min(1); new = lab.copy(); [np.minimum.at(new, f[:, k], m) for k in range(3)]; new = new[new]
            if (new == lab).all(): break
            lab = new
        e = np.sort(np.concatenate([f[:, [0, 1]], f[:, [1, 2]], f[:, [2, 0]]]), 1); u, c = np.unique(e, axis=0, return_counts=True); br = u[c != 2]; X = V[ix]; pole = np.linalg.norm(np.cross(X[f[:, 1]] - X[f[:, 0]], X[f[:, 2]] - X[f[:, 0]]), axis=1); odw = 0; kaw = np.unique(lab)
        for k in kaw: q = f[lab[f[:, 0]] == k]; c0 = X[q].mean((0, 1)); odw += np.einsum("ij,ij->", np.cross(X[q[:, 0]] - c0, X[q[:, 1]] - c0), X[q[:, 2]] - c0) <= 0
        L = np.array([n.vector[:] for n in me.corner_normals]); fn = np.array([p.normal[:] for p in me.polygons]); zg = (L.reshape(-1, 3, 3) * fn[:, None]).sum(-1).min()
        print(f"  {o.name:14s} trojkaty {len(F):5d}  kawalki {len(kaw):3d}  odwrocone {odw}  krawedzie otwarte {len(br):3d} (kawalki otwarte {len(np.unique(lab[br[:, 0]]))})  zerowe pola {(pole < 1e-10).sum()}  min(normalna*sciana) {zg:.2f}  polozenie {[round(x, 4) for x in o.location]} obrot {[round(x, 4) for x in o.rotation_euler]}")
    print("  RAZEM", razem)


def swiatlo(noc):
    sc = bpy.context.scene; w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True; t = w.node_tree; t.nodes.clear(); N = t.nodes.new; L = t.links.new; out = N("ShaderNodeOutputWorld"); b = N("ShaderNodeBackground"); L(b.outputs[0], out.inputs[0])
    for o in [o for o in bpy.data.objects if o.type == "LIGHT"]: bpy.data.objects.remove(o)
    def lampa(typ, loc, cel, moc, kol, **kw):
        l = bpy.data.lights.new("l", typ); l.energy = moc; l.color = kol; o = bpy.data.objects.new("l", l); sc.collection.objects.link(o); o.location = loc; from mathutils import Vector; o.rotation_euler = (Vector(cel) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        for k, v in kw.items(): setattr(l, k, v)
    if noc: b.inputs[0].default_value = (.010, .013, .024, 1); b.inputs[1].default_value = 1.; lampa("SPOT", (-2.6, 3.0, 4.6), (0, 0, .6), 900, (1, .52, .17), spot_size=1.6, spot_blend=.6, shadow_soft_size=.12); return
    lp = N("ShaderNodeLightPath"); mx = N("ShaderNodeMixShader"); tl = N("ShaderNodeBackground"); tl.inputs[0].default_value = (.807, .838, .863, 1); L(lp.outputs["Is Camera Ray"], mx.inputs[0]); L(b.outputs[0], mx.inputs[1]); L(tl.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    tc = N("ShaderNodeTexCoord"); sx = N("ShaderNodeSeparateXYZ"); mr = N("ShaderNodeMapRange"); L(tc.outputs["Generated"], sx.inputs[0]); L(sx.outputs[2], mr.inputs[0]); mr.inputs[1].default_value = 0; mr.inputs[2].default_value = 1; mr.inputs[3].default_value = .16; mr.inputs[4].default_value = 1.08; L(mr.outputs[0], b.inputs[1]); b.inputs[0].default_value = (.95, .975, 1, 1)
    lampa("SUN", (0, 0, 6), (.0, .0, 0), .75, (1, .99, .97), angle=1.0)


def ziemia_probna(noc):
    """Śnieg pod bałwanem do renderów kontrolnych (nie trafia do GLB)."""
    n = 220; s = np.sign(np.linspace(-1, 1, n)) * np.abs(np.linspace(-1, 1, n)) ** 2.2 * 14; X, Y = np.meshgrid(s, s, indexing="ij"); P = np.stack([X.ravel(), Y.ravel(), 0 * X.ravel()], 1); q = np.hypot(P[:, 0], P[:, 1]); P[:, 2] = fbm(P, 3.2, 4, 40) * .020 * sm(q, .1, .7) - .004 + sm(q, .7, 3) * fbm(P, 1.1, 3, 44) * .07
    i, j = np.meshgrid(np.arange(n - 1), np.arange(n - 1), indexing="ij"); a = (i * n + j).ravel(); me = bpy.data.meshes.new("Ziemia"); me.from_pydata(P.tolist(), [], np.stack([a, a + n, a + n + 1, a + 1], 1).tolist()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); o = bpy.data.objects.new("Ziemia", me); bpy.context.scene.collection.objects.link(o); m = bpy.data.materials.new("Ziemia"); m.use_nodes = True; t = m.node_tree; t.nodes.clear(); N, L = t.nodes.new, t.links.new; out = N("ShaderNodeOutputMaterial"); d = N("ShaderNodeBsdfDiffuse"); d.inputs[0].default_value = (.87, .885, .90, 1); no = N("ShaderNodeTexNoise"); no.inputs["Scale"].default_value = 45; no.inputs["Detail"].default_value = 6; g = N("ShaderNodeNewGeometry"); L(g.outputs["Position"], no.inputs[0]); bu = N("ShaderNodeBump"); bu.inputs["Strength"].default_value = .5; bu.inputs["Distance"].default_value = .012; L(no.outputs[0], bu.inputs["Height"]); L(bu.outputs[0], d.inputs["Normal"]); L(d.outputs[0], out.inputs[0]); me.materials.append(m)
    if not noc: e = N("ShaderNodeEmission"); e.inputs[0].default_value = (.807, .838, .863, 1); mx = N("ShaderNodeMixShader"); cd = N("ShaderNodeCameraData"); mr = N("ShaderNodeMapRange"); mr.inputs[1].default_value = 5.5; mr.inputs[2].default_value = 11; L(cd.outputs["View Distance"], mr.inputs[0]); L(mr.outputs[0], mx.inputs[0]); L(d.outputs[0], mx.inputs[1]); L(e.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
    return o


def kontrola(glb, kat):
    from mathutils import Vector
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=os.path.abspath(glb)); obs = [o for o in bpy.data.objects if o.type == "MESH"]; os.makedirs(kat, exist_ok=True); print("GLB", os.path.getsize(glb), "B, wezly", len(bpy.data.objects), "materialy", [m.name for m in bpy.data.materials], "obrazy", [(i.name, i.size[:]) for i in bpy.data.images]); sprawdz_siatki(obs)
    sc = bpy.context.scene; r = sc.render; r.engine = "CYCLES"; sc.cycles.samples = args.probki; sc.cycles.use_denoising = True; sc.view_settings.view_transform = "Standard"; karta_graficzna(); T = tempfile.mkdtemp(prefix="balwan_k_"); uj = args.ujecia.split(",")
    def kam(loc, cel, ogn, wym, shift=0.):
        c = bpy.data.cameras.new("k"); o = bpy.data.objects.new("k", c); sc.collection.objects.link(o); o.location = loc; o.rotation_euler = (Vector(cel) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); c.sensor_fit = "HORIZONTAL"; c.sensor_width = 36; c.lens = ogn; c.shift_y = shift; c.clip_start = .02; sc.camera = o; r.resolution_x, r.resolution_y = wym
    def rend(p):
        r.filepath = p
        try: bpy.ops.render.render(write_still=True)
        except RuntimeError as e: log("GPU nie dal rady, licze na CPU:", str(e)[:120]); sc.cycles.device = "CPU"; bpy.ops.render.render(write_still=True)
        log("render", p)
    zd = ziemia_probna(False)
    if set(uj) & {"cztery", "twarz", "zblizenia", "kule"}: swiatlo(False)
    if "cztery" in uj:
        kaf = []
        for v in KOL: o, _, _, f = osie(v); kam(o, o + f, 36 * SK * DYST / 500, (750, 1275), -40 / 500); p = os.path.join(T, v + ".png"); rend(p); kaf.append(wczytaj_px(p))
        R = ref_px()[160:1010]; ys = np.clip((np.arange(1275) + .5) / 1.5 - .5, 0, 848.99); xs = np.clip((np.arange(3000) + .5) / 1.5 - .5, 0, 1998.99); y, x = ys.astype(int), xs.astype(int); a, b = (ys - y)[:, None, None], (xs - x)[None, :, None]; R = (R[y][:, x] * (1 - b) + R[y][:, x + 1] * b) * (1 - a) + (R[y + 1][:, x] * (1 - b) + R[y + 1][:, x + 1] * b) * a
        zapisz_px(np.concatenate([R, np.ones((12, 3000, 3)), np.concatenate(kaf, 1)], 0), os.path.join(kat, "01_porownanie.png"))
    if "twarz" in uj: kam((-.30, 1.16, 1.33), (0, .10, 1.245), 46, (1300, 1000)); rend(os.path.join(kat, "03_twarz.png"))
    if "zblizenia" in uj:
        for n, loc, cel, og in (("dol", (-.35, 1.35, .75), (-.02, .2, .33), 42), ("brzuch", (.25, 1.15, .95), (0, .2, .78), 45), ("spoina", (-.95, .55, .95), (-.1, .05, .62), 45), ("reka", (-1.05, .75, 1.2), (-.36, 0, 1.0), 50), ("tyl", (-.75, -1.0, .70), (-.15, -.2, .32), 42), ("nos", (-.62, .50, 1.30), (0, .22, 1.24), 45)): kam(loc, cel, og, (1100, 850)); rend(os.path.join(kat, "z_" + n + ".png"))
    if "kule" in uj:
        poz = {o.name: o.location.copy() for o in obs}
        for o in obs: o.hide_render = o.name not in KULE
        for i, n in enumerate(KULE): o = bpy.data.objects[n]; o.location = ((.75, 0, -.72)[i], 0, (.36, .28, .23)[i]); o.rotation_euler = (2.2, .4 * i, .3)
        kam((0, 3.2, 1.3), (0, 0, .25), 46, (1500, 800)); rend(os.path.join(kat, "z_kule.png"))
        for o in obs: o.location = poz[o.name]; o.rotation_euler = (0, 0, 0); o.hide_render = False
    if "noc" in uj: bpy.data.objects.remove(zd); ziemia_probna(True); swiatlo(True); kam((-.85, 2.35, 1.20), (0, 0, .72), 44, (1100, 1300)); rend(os.path.join(kat, "02_noc.png"))
    shutil.rmtree(T, ignore_errors=True); log("kontrola gotowa")


if __name__ == "__main__": kontrola(*args.kontrola) if args.kontrola else buduj()
