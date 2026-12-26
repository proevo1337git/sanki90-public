# -*- coding: utf-8 -*-
"""Druga górka: teren. Wysoka na 17 m, od południa długi, łagodny stok z wyślizganym lodem pośrodku, na dole szerokie wypłaszczenie.
x na wschód, y na północ, metry. Dwa kafle po 136 m (stok A i wypłaszczenie B) wycięte z jednego rastra, więc na styku zgadzają się co do piksela."""
import sys, os, math
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Osiedle", "blender"))
from narzedzia import *
from teren import smooth_line, line_coords

S = 136.0; X0 = -68.0; AY = -56.0; ZAK = 128 / 4096 * S; BY = AY - S + ZAK        # bok kafla, róg A i B; zakładka 128 pikseli
OX, OY, OS = -210., -270., 420.                                                   # otoczenie
WYS, PLASK, STOK, TYL = 17.0, (30.0, 40.0), 114.0, 38.0                           # wysokość, płaski wierzch (y od, do), długość stoku na południe i na północ
LOD = dict(x=0.0, y0=29.0, y1=-92.0, w=1.05)                                      # lód: oś, początek, koniec, pół szerokości
SKO = (9.5, -38.0)                                                                # próg skoczni: tu teren ma być równy
ROAD = np.array([(-58, 190), (-57.5, 130), (-57, 95), (-57.5, 60), (-56, 25), (-56, -15), (-57, -55), (-59.5, -86), (-66, -108), (-80, -124), (-100, -132), (-150, -137), (-260, -140)], float)
PATHS = [[(-15, -98), (-14.5, -78), (-13.5, -52), (-11.5, -20), (-8.5, 8), (-5, 27), (-3.5, 34)],                        # podejście lewym brzegiem stoku
         [(82, -24), (62, -24), (56.5, -30), (54.5, -60), (51, -90), (34, -136), (12, -168), (-1, -184), (-1, -214)],    # wschodnią stroną na południe
         [(-84, 5), (-62, 5), (-51, 3), (-48, -20), (-46.5, -60), (-40, -104), (-22, -150), (-1, -184)],                 # zachodnią
         [(21, 114), (21, 86), (43, 73), (55, 44), (57.5, 8), (56.5, -30)], [(-46.5, -60), (-15, -96), (20, -104), (51, -90)]]
RUNS = [([(3.4, 30), (4.6, 12), (6.6, -8), (9.0, -28), (9.8, -46), (10.8, -66), (13, -88), (15, -108)], 1.0, .09, .30, .06),                         # tor pod skocznię
        ([(-3.6, 30), (-4.6, 6), (-4.9, -24), (-5.6, -56), (-7.4, -86), (-10.5, -108), (-13, -124)], .95, .08, .26, .05),
        ([(6.5, 31), (11.5, 10), (16.5, -14), (20.2, -42), (23.5, -66), (28, -84)], .60, .06, .5, .55), ([(-6.5, 31), (-12, 14), (-18.5, -6), (-24, -26), (-29, -44)], .55, .05, .4, .5),
        ([(5, 38), (12, 39), (22, 41), (33, 44), (43, 47)], .55, .06, .5, .7), ([(2, 41), (3, 50), (1, 60), (3, 72)], .60, .06, .5, .6)]


def trap(t, a, b):
    """Całka z trapezu: gładkie przejście 0..1 z rozbiegiem długości a i dobiegiem długości b, pośrodku stały spadek."""
    t = np.clip(t, 0, 1); h = 1 / (1 - a / 2 - b / 2); sc = lambda u, d: d * (u ** 3 - u ** 4 / 2)
    return h * np.where(t < a, sc(np.minimum(t / a, 1), a), np.where(t < 1 - b, a / 2 + t - a, 1 / h - sc(np.clip((1 - t) / b, 0, 1), b)))


def grzbiet(y):
    """Wysokość na osi góry."""
    return WYS * np.where(y < PLASK[0], 1 - trap((PLASK[0] - y) / STOK, .14, .24), 1 - trap((y - PLASK[1]) / TYL, .22, .26))


def low(X, Y):
    y = Y + 1.2 * np.sin(X * .11 + .6); r = grzbiet(y); s = np.clip((PLASK[0] - Y) / STOK, 0, 1); w = np.where(Y < PLASK[0], 9 + 15 * s, 9 + 4 * sm(Y, PLASK[1], PLASK[1] + TYL)); R = 1.9 * r + 6
    q = np.abs(X + .8 * np.sin(Y * .05 + 1)) * (1 + .035 * np.sin(Y * .09 + np.sign(X) * 1.3)); z = r * (1 - trap((q - w) / R, .24, .30))
    z = z + 1.6 * sm(-Y, 146, 184) * (1 - sm(-Y, 222, 250)) + .12 * np.sin(X * .09 + 1) * np.cos(Y * .10) * sm(np.abs(X), 4, 18) * (1 - .5 * sm(np.abs(X), 50, 62))
    far = sm(np.hypot(X / 1.0, (Y + 55) / 1.5), 95, 170); return (z + far * .6 * np.sin(X * .03) * np.sin(Y * .034 + 1)).astype(np.float32)


def maska_lodu(X, Y, N1=0, N2=0):
    b = np.abs(X - LOD["x"] + .10 * np.sin(Y * .13) * 0); f = sm(Y, LOD["y1"] - 7, LOD["y1"] + 9) * (1 - sm(Y, LOD["y0"] - 4, LOD["y0"] + 1.5)); w = LOD["w"] * (.55 + .45 * f) + .06 * N1 + .02 * N2
    return (1 - sm(b, w - .10, w + .07)) * sm(f + .05 * N1, .22, .42), b, f


def make(shape, x0, y0, res, center=True):
    """Zwraca wysokość i albedo rastra shape (wiersze na północ), maskę gołej ziemi."""
    H, W = shape; X, Y = np.meshgrid(x0 + (np.arange(W, dtype=np.float32) + .5) * res, y0 + (np.arange(H, dtype=np.float32) + .5) * res); z = low(X, Y)
    k = lambda s, b, lo, hi: spectral((H, W), res, lo, hi, b, s); N1, N2, N3, N4 = k(1, 1.0, .6, 5), k(2, .8, max(.10, res), .7), k(3, .2, max(.03, res * .5), .16), k(4, .6, 1.5, 14)
    clean = .026 * N1 + .0055 * N2 + .0026 * N3 + .02 * N4
    # --- droga, jak na pierwszej mapie: koleiny, wały, breja
    lat, al = line_coords(X, Y, smooth_line(ROAD, 12)); wob = .18 * N1; d = np.abs(lat + wob * .5); on = 1 - sm(d, 2.0, 2.6); RN = spectral((1024, 1024), 1., 3, 90, .5, 6); lng = blur(RN[(np.abs(lat) * 45 + (lat > 0) * 300).astype(int) % 1024, (al * 5).astype(int) % 1024], 1.2)
    rut = np.clip(sum(np.exp(-((np.abs(lat - o + wob * .35)) / .30) ** 4) for o in (-1.35, -.55, .55, 1.35)), 0, 1); CH = k(9, .5, max(.05, res), .30)
    ridge = np.exp(-((d - 2.75) / .42) ** 2) * (.075 + .035 * N1 + .022 * np.maximum(CH, -.3)); zach = -lat if float(lat[H // 2, 0]) < 0 else lat; park = sm(zach, 2.2, 2.8) * (1 - sm(zach, 5.4, 6.0)) * (Y > -48) * (Y < 48)
    z += -.07 * on + ridge * (1 - .6 * park) + on * (.007 * N2 + .004 * N3 - .038 * rut + .010 * lng) + (1 - on) * clean * (1 - .4 * park)
    A = np.empty((H, W, 3), np.float32); A[:] = SNOW; A *= (1 + .022 * N1 + .02 * N3)[..., None]

    def paint(m, c, var=.12):
        nonlocal A
        m = m.astype(np.float32); A = A * (1 - m[..., None]) + m[..., None] * (np.asarray(c, np.float32) * (1 + var * N2 + var * .8 * N3)[..., None]).astype(np.float32)
    paint(np.clip(on * (.62 + .10 * N2 + .22 * lng), 0, 1), lin(176, 156, 130)); paint(np.clip(rut * on * (.72 + .20 * N1 + .24 * lng), 0, .96), lin(104, 82, 58)); paint(np.clip(rut * on * sm(N1 * .7 + .8 * lng, .5, 1.7), 0, 1), lin(46, 38, 30))
    paint(np.clip(np.exp(-((d - 2.75) / .4) ** 2) * .35 * sm(N2, -.6, 1.2), 0, 1), lin(150, 132, 108)); paint(np.clip(park * (.18 + .15 * N1), 0, .5), lin(170, 152, 128)); del ridge, lng, rut, zach
    wol = 1 - on
    for P in PATHS:
        l, a = line_coords(X, Y, smooth_line(P, 12)); m = np.exp(-(np.abs(l + .22 * N4) / .62) ** 3) * wol; z += m * (-.055 + .020 * N2); paint(np.clip(m * (.34 + .16 * N2), 0, .8), lin(196, 178, 152))
    lm, lb, lf = maska_lodu(X, Y, N1, N2)
    if not center: paint(lm * .9, (.44, .455, .47)); return z, np.clip(A, .01, .9), None
    # --- tory sanek
    grass = np.zeros((H, W), np.float32)
    for i, (P, w, dep, dirt, soil) in enumerate(RUNS):
        L = smooth_line(P, 14); l, a = line_coords(X, Y, L); T = a.max(); l = l + .10 * N1 * w; f = sm(a, .05, 1.6) * (1 - sm(a, T - 9, T - .1)); m = np.exp(-(np.abs(l) / w) ** 3.2) * f; q = np.random.default_rng(40 + i); gr = np.zeros_like(l)
        for _ in range(int(9 + w * 14)): c = q.normal(0, .55) * w; s0 = q.uniform(0, 6.28); gr += q.uniform(.3, 1) * np.exp(-((l - c - .10 * np.sin(a * q.uniform(.15, .5) + s0)) / .026) ** 2) * sm(np.sin(a * q.uniform(.15, .4) + s0), -.7, -.2)
        edge = np.exp(-((np.abs(l) - w * 1.12) / .16) ** 2) * f; z += -m * dep - m * np.clip(gr, 0, 1.6) * .017 + edge * (.030 + .020 * np.maximum(CH, -.5) + .012 * N1) - m * clean * .75
        paint(np.clip(m * dirt * (.70 + .26 * N1 + .20 * gr), 0, .93), lin(172, 156, 132)); paint(np.clip(m * dirt * np.clip(gr, 0, 1.2) * (.36 + .22 * N1), 0, .7), lin(116, 98, 76)); so = np.clip(m * soil * sm(N1 * .7 + .75 * N2 + .35 * gr + (.10 if soil > .5 else -.35), .15, 1.25), 0, 1); z -= so * .035
        paint(so * .86, lin(94, 78, 54), .30); grass = np.maximum(grass, so)
    # --- wydeptany wierzch
    m = np.exp(-(np.abs(X) / 8.6) ** 6 - (np.abs(Y - 35.5) / 6.4) ** 6); z += -m * (.04 + clean * .55); paint(np.clip(m * (.22 + .16 * N1 + .10 * N2), 0, .6), lin(188, 172, 148))
    # --- lód: rynna wyślizgana na szkło, po bokach zgarnięty śnieg
    lin_ = lb / LOD["w"]; ryn = sm(lf, .05, .6) * (1 - sm(lin_, .75, 1.55)); wj = 1 - .85 * sm(Y, 10, 29); z += -ryn * wj * (.17 - .05 * lin_ ** 2 * (lin_ < 1.6)) + wj * sm(lf, .1, .7) * np.exp(-((lb - 1.42) / .24) ** 2) * (.085 + .035 * N1 + .025 * np.maximum(CH, -.4)); z -= lm * clean * .97
    ry = k(17, .2, max(.03, res * .5), .12); st = spectral((H, W), res, max(.03, res * .5), 7, .2, 18, aniso=(1, 26)); rys = sm(st, .9, 2.1)      # rysy po płozach wzdłuż jazdy
    ob = np.clip(np.exp(-((lb - 1.30) / .34) ** 2) * sm(lf, .1, .6), 0, 1); paint(ob * .30, lin(206, 200, 192)); paint(lm * .97, (.36, .374, .392), .10); paint(lm * np.clip(.16 + .20 * N1 + .10 * N4, 0, .55), (.22, .231, .247)); paint(lm * np.clip(rys * .50 + .10 * np.clip(ry, 0, 2), 0, .7), (.72, .73, .75)); z += lm * (.0016 * ry - .0022 * rys)
    # --- zryty śnieg u podnóża i na bokach
    cl = np.zeros_like(z)
    for (cx, cy, sx, sy, r, am) in ((12, -92, 6, 2.6, -.4, .10), (-11, -100, 6, 2.4, .3, .09), (22, -70, 4, 2, .6, .08), (3.5, -112, 7, 3.2, .05, .09), (-26, -40, 4, 2, -.7, .08), (8, -132, 8, 3, .2, .05), (-6, -146, 9, 3, -.1, .05)):
        c, s = math.cos(r), math.sin(r); u, v = (X - cx) * c + (Y - cy) * s, -(X - cx) * s + (Y - cy) * c; cl += am * np.exp(-(u / sx) ** 2 - (v / sy) ** 2)
    z += cl * (.55 * sm(CH, -.1, 1.6) + .25 * sm(N1, -.5, 1.5) + .05 * N3)
    slady(z, A, X, Y, x0, y0, res, wol * (1 - lm) * (1 - np.clip(grass, 0, 1)), N2, N3)
    for (cx, cy, rr) in ((39.3, -108.5, .55), (40.9, -108.4, .55)): m = np.exp(-(((X - cx) / rr) ** 2 + ((Y - cy) / (rr * 1.5)) ** 2) ** 1.5); z -= m * .07; paint(m * .75, lin(92, 74, 52))
    A *= (1 - .05 * sm(N2, .6, 2))[..., None]; return z, np.clip(A, .008, .88), grass


def slady(z, A, X, Y, x0, y0, res, off, N2, N3):
    """Ślady butów i sanek."""
    H, W = z.shape; q = np.random.default_rng(5); foot, rim, row, wal = (np.zeros((H, W), np.float32) for _ in range(4)); R = int(.36 / res) + 1

    def odcisk(x, y, a, dp, buf, brz, ksz):
        i, j = int((y - y0) / res), int((x - x0) / res)
        if i < R or j < R or i >= H - R or j >= W - R: return
        gy, gx = np.mgrid[-R:R, -R:R] * res; gx = gx + x0 + j * res - x; gy = gy + y0 + i * res - y; u, v = gx * math.cos(a) + gy * math.sin(a), -gx * math.sin(a) + gy * math.cos(a); e = ksz(u, v); s = (slice(i - R, i + R), slice(j - R, j + R)); buf[s] = np.maximum(buf[s], (1 - sm(e, .72, 1.22)) * dp); brz[s] = np.maximum(brz[s], np.exp(-((e - 1.45) / .28) ** 2) * dp)
    but = lambda u, v: np.sqrt((u / .145) ** 2 + (v / (.057 + .010 * np.sign(u))) ** 2)

    def idz(P, jit=.05, st=.58, dp=1.):
        L = smooth_line(P, 30); d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; sd = 1
        for t in np.arange(q.uniform(0, .5), d[-1], st):
            t += q.normal(0, .05); x, y, x2, y2 = (np.interp(t + o, d, L[:, c]) for o in (0, .2) for c in (0, 1)); a = math.atan2(y2 - y, x2 - x); sd = -sd
            odcisk(x - math.sin(a) * .11 * sd + q.normal(0, jit), y + math.cos(a) * .11 * sd + q.normal(0, jit), a + q.normal(-.12 * sd, .1), dp * q.uniform(.7, 1.1), foot, rim, but)

    def sanki(P, dp):
        L = smooth_line(P, 40); d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; T = d[-1]
        for t in np.arange(0, T, .10):
            x, y, x2, y2 = (np.interp(t + o, d, L[:, c]) for o in (0, .2) for c in (0, 1)); a = math.atan2(y2 - y, x2 - x)
            for b in (-.167, .167): odcisk(x - math.sin(a) * b, y + math.cos(a) * b, a, dp * min(1, (T - t) / 6 + .3), row, wal, lambda u, v: np.sqrt((u / .16) ** 4 + (v / .030) ** 2))
    w = lambda p, s=1.: np.array(p, float) + q.normal(0, s, (len(p), 2))
    for i in range(9): idz(w(PATHS[0], .55), .08, .46)
    for P in PATHS[1:]:
        for _ in range(4): idz(w(P, .5))
    for _ in range(5): idz(w([(14, -100), (17.5, -72), (17, -44), (14, -14), (10, 12), (6, 30)], 1.0), .08, .48)
    for _ in range(3): idz(w([(3, 76), (6, 62), (4, 50), (2, 40)], .8), .08, .44)
    for _ in range(80):
        a = q.uniform((-50, -182), (60, -84)); b = q.uniform((-50, -182), (60, -84)); L_ = np.hypot(*(b - a))
        if L_ > 9: b = a + (b - a) * min(1, 40 / L_); idz([a, (a + b) / 2 + q.normal(0, 5, 2), b], .04, .62, q.uniform(.5, 1.))
    for _ in range(26):
        y = q.uniform(-70, 60); s = q.choice([-1, 1]); a = np.array([s * q.uniform(24, 52), y]); b = a + q.normal(0, 14, 2); idz([a, (a + b) / 2 + q.normal(0, 2, 2), b], .05, .56, q.uniform(.5, 1.))
    for _ in range(620):
        c = [(40, -109), (46, -117), (30, -101), (3, 35), (-5, 36), (-44, -118), (36, -92)][q.integers(0, 7)]; odcisk(c[0] + q.normal(0, 2.2), c[1] + q.normal(0, 1.6), q.uniform(0, 6.28), q.uniform(.4, .9), foot, rim, but)
    for x in (2.4, -2.2, 1.6, -2.9, 5.4, 7.6, -5.2, -7.0, 12, -10.5, 15.5, -16):                                       # zjazdy obok lodu i dobiegi na płaskim
        a = x * .6; e = x * q.uniform(1.3, 2.0) + q.normal(0, 2.5); sanki(w([(a, 29), (x, 4), (x * 1.15, -30), (x * 1.3, -62), (x * 1.5, -92), (e * 1.1, -108 - q.uniform(0, 26))], .35), q.uniform(.55, 1.))
    for e, y in ((-.6, -168), (1.2, -160), (.2, -174), (-2.6, -152), (3.4, -146)): sanki([(q.normal(0, .3), -88), (e * .3, -112), (e, y)], q.uniform(.7, 1.))
    z += off * (-.058 * foot + .016 * rim * (1 + .4 * N3) - .030 * row + .010 * wal); A *= (1 - (.10 * foot + .09 * row) * off)[..., None]
