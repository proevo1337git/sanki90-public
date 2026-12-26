# -*- coding: utf-8 -*-
"""Śnieg: górka, tory sanek, koleiny, ślady butów, zaspy. Raster wysokości + albedo."""
import math
import numpy as np
from narzedzia import *

X0, Y0, S = -9.0, -62.0, 68.0                        # kafel centralny [m]
MOUND = (21.3, -14.5, 12.6, 10.6, 2.75)
ROAD = np.array([(47.5, 60), (46.3, 20), (45.4, 5), (45.0, -8), (44.6, -20), (43.8, -31), (42.0, -42), (38.5, -52), (32, -62), (20, -74), (0, -84), (-40, -90), (-150, -92)], float)
PATHS = [[(-60, -4.5), (-6, -3.8), (12, -3.4), (27, -3.2), (40, -3.6), (44, -4)], [(12.4, -1), (12, -6), (6, -14), (-3, -24), (-14, -38), (-40, -60)], [(30.5, -1), (30.6, -3.4)], [(6, -14), (10, -28), (22, -40), (38, -46)]]


def smooth_line(P, n=40):
    P = np.asarray(P, float); e = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); o = []
    for i in range(len(P) - 1):
        a, b, c, d = e[i:i + 4]
        for t in np.linspace(0, 1, n, endpoint=False): o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(o + [P[-1]])


def up(a, k, shape):
    n, m = shape; i = np.minimum(np.arange(n) / k, a.shape[0] - 1.001).astype(np.float32); j = np.minimum(np.arange(m) / k, a.shape[1] - 1.001).astype(np.float32)
    i0, j0 = i.astype(int), j.astype(int); fi, fj = (i - i0)[:, None], (j - j0)[None]; t = a[i0] * (1 - fi) + a[i0 + 1] * fi; return t[:, j0] * (1 - fj) + t[:, j0 + 1] * fj


def line_coords(X, Y, P):
    """Odległość ze znakiem od łamanej i droga wzdłuż niej (liczone na rzadszej siatce i interpolowane)."""
    if X.shape[0] > 1500:
        k = 4; a, b = line_coords(X[::k, ::k], Y[::k, ::k], P); return up(a, k, X.shape), up(b, k, X.shape)
    best = np.full(X.shape, 1e9, np.float32); lat = np.zeros(X.shape, np.float32); al = np.zeros(X.shape, np.float32); s = 0.
    for a, b in zip(P, P[1:]):
        d = b - a; L = math.hypot(*d); 
        if L < 1e-6: continue
        d = d / L; px, py = X - a[0], Y - a[1]; t = np.clip(px * d[0] + py * d[1], 0, L); qx, qy = px - t * d[0], py - t * d[1]; e = qx * qx + qy * qy; m = e < best
        best = np.where(m, e, best); lat = np.where(m, np.sign(d[0] * py - d[1] * px) * np.sqrt(e), lat); al = np.where(m, s + t, al); s += L
    return lat, al


def low(X, Y):
    """Duże formy - wspólne dla kafla centralnego i otoczenia."""
    mx, my, rx, ry, h = MOUND; r = np.sqrt(((X - mx) / rx) ** 2 + ((Y - my) / ry) ** 2) * (1 + .05 * np.sin(3 * np.arctan2(Y - my, X - mx) + 1))
    z = h * (.5 + .5 * np.cos(math.pi * np.clip(r, 0, 1))) ** .86
    far = sm(np.hypot(X - 22, Y + 25), 40, 120)
    z = z + .10 * np.sin(X * .11 + 1) * np.cos(Y * .13) * (1 - sm(Y, -8, -2)) - .38 * sm(X, 23, 38) * (1 - sm(Y, -9, -1)) + far * .5 * np.sin(X * .03) * np.sin(Y * .034 + 1)
    return z.astype(np.float32)


def wide(G, res, seed, beta, lo, hi): return spectral((G, G), res, lo, hi, beta, seed)


def roadmask(X, Y):
    lat, al = line_coords(X, Y, smooth_line(ROAD, 12)); return lat, al


def make(G, x0, y0, size, center=True):
    """Zwraca wysokość (G,G) i albedo (G,G,3)."""
    res = size / G; g = (np.arange(G, dtype=np.float32) + .5) * res; X, Y = np.meshgrid(x0 + g, y0 + g); z = low(X, Y)
    k = lambda s, b, lo, hi: wide(G, res, s, b, lo, hi); N1, N2, N3, N4 = k(1, 1.0, .6, 5), k(2, .8, .10, .7), k(3, .2, .03, .16), k(4, .6, 1.5, 14)
    ed = np.minimum(np.minimum(X - X0, X0 + S - X), np.minimum(Y - Y0, Y0 + S - Y)); clean = (.024 * N1 + .0055 * N2 + .0026 * N3) * sm(np.abs(ed), .3, 2.5)
    # --- droga
    lat, al = roadmask(X, Y); wob = .18 * N1; d = np.abs(lat + wob * .5); on = 1 - sm(d, 2.0, 2.6); RN = spectral((1024, 1024), 1., 3, 90, .5, 6); lng = RN[(np.abs(lat) * 45 + (lat > 0) * 300).astype(int) % 1024, (al * 5).astype(int) % 1024]; lng = blur(lng, 1.2)
    rut = sum(np.exp(-((np.abs(lat - o + wob * .35)) / .30) ** 4) for o in (-1.35, -.55, .55, 1.35)); rut = np.clip(rut, 0, 1)
    CH = spectral((G, G), res, .05, .30, .5, 9); ridge = np.exp(-((d - 2.75) / .42) ** 2) * (.075 + .035 * N1 + .022 * np.maximum(CH, -.3)); park = sm(lat, 2.2, 2.8) * (1 - sm(lat, 5.4, 6.0)) * (Y > -46) * (Y < 8)
    z += -.07 * on + ridge * (1 - .6 * park) + on * (.007 * N2 + .004 * N3 - .038 * rut + .010 * lng) + (1 - on) * clean * (1 - .4 * park)
    A = np.empty((G, G, 3), np.float32); A[:] = SNOW; A *= (1 + .022 * N1 + .02 * N3)[..., None]

    def paint(m, c, var=.12):
        nonlocal A
        A = A * (1 - m[..., None]) + m[..., None] * (np.asarray(c, np.float32) * (1 + var * N2 + var * .8 * N3)[..., None])
    paint(np.clip(on * (.62 + .10 * N2 + .22 * lng), 0, 1), lin(176, 156, 130)); paint(np.clip(rut * on * (.72 + .20 * N1 + .24 * lng), 0, .96), lin(104, 82, 58)); paint(np.clip(rut * on * sm(N1 * .7 + .8 * lng, .5, 1.7), 0, 1), lin(46, 38, 30))
    paint(np.clip(np.exp(-((d - 2.75) / .4) ** 2) * .35 * sm(N2, -.6, 1.2), 0, 1), lin(150, 132, 108)); paint(np.clip(park * (.18 + .15 * N1), 0, .5), lin(170, 152, 128))
    # --- ścieżki udeptane
    for i, P in enumerate(PATHS):
        l, a = line_coords(X, Y, smooth_line(P, 12)); m = np.exp(-(np.abs(l + .22 * N4) / .62) ** 3) * (1 - on); z += m * (-.055 + .020 * N2); paint(np.clip(m * (.34 + .16 * N2), 0, .8), lin(196, 178, 152))
    if not center: return X, Y, z, np.clip(A, .01, .9), res
    # --- zjazdy z górki: (łamana, szerokość, głębokość, brud, goła ziemia)
    runs = [([(22.0, -12.6), (23.0, -16.0), (24.3, -20.5), (26.6, -26.0), (30.5, -32.0), (36.0, -37.5), (42, -41)], 1.35, .11, .74, .20),
            ([(23.2, -13.2), (25.0, -17.2), (27.0, -21.4), (30.3, -26.2), (35.4, -30.8)], .55, .09, .55, .16), ([(24.6, -13.0), (27.6, -16.6), (30.4, -20.2), (33.6, -23.6)], .40, .08, .8, .75),
            ([(20.4, -13.4), (20.2, -17.0), (20.35, -20.5), (20.8, -24.0)], .62, .10, .72, .98), ([(18.4, -13.2), (15.8, -16.6), (13.4, -19.6), (10.4, -23.2)], .50, .06, .42, .42), ([(17.2, -11.8), (13.6, -13.6), (10.2, -16.4), (7.6, -20.0)], .75, .05, .30, .22)]
    grass = np.zeros((G, G), np.float32)
    for i, (P, w, dep, dirt, soil) in enumerate(runs):
        L = smooth_line(P, 14); l, a = line_coords(X, Y, L); T = a.max(); l = l + .10 * N1 * w; f = sm(a, .05, .9) * (1 - sm(a, T - 3.5, T - .1)); m = np.exp(-(np.abs(l) / w) ** 3.2) * f; q = np.random.default_rng(40 + i)
        gr = np.zeros_like(l)                                                      # rowki po płozach
        for _ in range(int(10 + w * 16)): c = q.normal(0, .55) * w; s0 = q.uniform(0, 6.28); gr += q.uniform(.3, 1) * np.exp(-((l - c - .10 * np.sin(a * q.uniform(.15, .5) + s0)) / .022) ** 2) * sm(np.sin(a * q.uniform(.15, .4) + s0), -.7, -.2)
        edge = np.exp(-((np.abs(l) - w * 1.12) / .16) ** 2) * f; z += -m * dep - m * np.clip(gr, 0, 1.6) * .017 + edge * (.030 + .020 * np.maximum(CH, -.5) + .012 * N1) - m * clean * .75
        paint(np.clip(m * dirt * (.70 + .26 * N1 + .20 * gr), 0, .93), lin(166, 142, 112)); paint(np.clip(m * dirt * np.clip(gr, 0, 1.2) * (.42 + .25 * N1), 0, .8), lin(98, 76, 52)); so = np.clip(m * soil * sm(N1 * .7 + .75 * N2 + .35 * gr + (.30 if soil > .7 else -.25), .15, 1.25), 0, 1); z -= so * .035
        paint(so * .86, lin(94, 78, 54), .30); grass = np.maximum(grass, so)
    # --- zryte, bryłowate fragmenty + zaspa na pierwszym planie
    cl = np.zeros_like(z)
    for (cx, cy, sx, sy, r, am) in ((30.5, -27.5, 3.4, 1.2, -.75, .16), (22.5, -34.5, 5.5, 2.4, .1, .07), (33.5, -34, 5, 2.2, -.4, .08), (24.6, -41.5, 6, 3, 0, .05)):
        c, s = math.cos(r), math.sin(r); u, v = (X - cx) * c + (Y - cy) * s, -(X - cx) * s + (Y - cy) * c; cl += am * np.exp(-(u / sx) ** 2 - (v / sy) ** 2)
    z += cl * (.55 * sm(CH, -.1, 1.6) + .25 * sm(N1, -.5, 1.5) + .05 * N3)
    lump = np.exp(-(((X - 21.6) * .92 + (Y + 32.6) * .4) / 1.25) ** 2 - (((Y + 32.6) * .92 - (X - 21.6) * .4) / .55) ** 2); z += .40 * lump * (1 + .20 * N1 + .07 * N2)
    # --- ślady butów
    q = np.random.default_rng(5); yy, xx = np.mgrid[-11:12, -11:12] * .025
    foot = np.zeros((G, G), np.float32); rim = np.zeros_like(foot)

    def step(x, y, a, dp=1.):
        i, j = int((y - y0) / res), int((x - x0) / res); R = int(.30 / res)
        if i < R or j < R or i >= G - R or j >= G - R: return
        gy, gx = np.mgrid[-R:R, -R:R] * res; u, v = gx * math.cos(a) + gy * math.sin(a), -gx * math.sin(a) + gy * math.cos(a); e = np.sqrt((u / .145) ** 2 + (v / (.055 + .010 * np.sign(u))) ** 2)
        s = 1 - sm(e, .72, 1.22); foot[i - R:i + R, j - R:j + R] = np.maximum(foot[i - R:i + R, j - R:j + R], s * dp); rim[i - R:i + R, j - R:j + R] = np.maximum(rim[i - R:i + R, j - R:j + R], np.exp(-((e - 1.45) / .28) ** 2) * dp)

    def walk(P, jit=.05, st=.58, dp=1.):
        L = smooth_line(P, 30); d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; sd = 1
        for t in np.arange(q.uniform(0, .5), d[-1], st):
            t += q.normal(0, .05); x, y = np.interp(t, d, L[:, 0]), np.interp(t, d, L[:, 1]); x2, y2 = np.interp(t + .2, d, L[:, 0]), np.interp(t + .2, d, L[:, 1]); a = math.atan2(y2 - y, x2 - x); sd = -sd
            step(x - math.sin(a) * .11 * sd + q.normal(0, jit), y + math.cos(a) * .11 * sd + q.normal(0, jit), a + q.normal(-.12 * sd, .1), dp * q.uniform(.7, 1.1))
    for _ in range(7): walk([(19.2 + q.normal(0, .3), -26 + q.normal(0, 1)), (18.9 + q.normal(0, .3), -21), (19.2 + q.normal(0, .25), -17), (20.3, -13.6)], .07, .45)
    for _ in range(3): walk([(25 + q.normal(0, .8), -30), (22.3, -24), (21.7, -18), (21.8, -13)], .08, .48)
    for _ in range(34):
        a, b = q.uniform((-8, -52), (42, -4)), q.uniform((-8, -52), (42, -4)); c = (a + b) / 2 + q.normal(0, 5, 2)
        if np.hypot(*(a - b)) > 8: walk([a, c, b], .04, .62, q.uniform(.5, 1.))
    for P in ([(8, -45), (13, -37), (17, -30), (19, -25)], [(2, -36), (10, -33.5), (20, -36.5), (30, -36.4)], [(6, -40), (18, -39.5), (28, -41), (38, -44)], [(34, -21.5), (36, -16), (38, -11)], [(33, -7), (36, -9), (38, -14), (39, -18)]):
        for _ in range(3): walk(np.array(P) + q.normal(0, .35, 2), .06, .56)
    for _ in range(420):
        c = [(35.5, -19), (34.6, -8), (38, -12.6), (21.5, -12.5)][q.integers(0, 4)]; step(c[0] + q.normal(0, 1.9), c[1] + q.normal(0, 1.3), q.uniform(0, 6.28), q.uniform(.4, .9))
    off = (1 - on) * (1 - np.clip(grass, 0, 1)); z += off * (-.062 * foot + .017 * rim * (1 + .4 * N3)); A *= (1 - .10 * foot * off)[..., None]
    # --- wydeptane pod huśtawkami, wytopione przy ścianach i studzienka
    for (cx, cy, rr) in ((33.7, -7.8, .55), (35.3, -7.8, .55)): m = np.exp(-(((X - cx) / rr) ** 2 + ((Y - cy) / (rr * 1.5)) ** 2) ** 1.5); z -= m * .07; paint(m * .75, lin(92, 74, 52))
    m = np.clip(1 - sm(np.abs(X - 51.3) + .05 * N2, 1.0, 1.12), 0, 1) * np.clip(1 - sm(np.abs(Y + 34.5) + .06 * N2, 1.6, 1.75), 0, 1) * sm(N1 + .5 * N2, -1.1, -.4); z -= m * .03; paint(m * .9, lin(74, 66, 56))
    A *= (1 - .05 * sm(N2, .6, 2))[..., None]; return X, Y, z, np.clip(A, .008, .88), grass
