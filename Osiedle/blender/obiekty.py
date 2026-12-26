# -*- coding: utf-8 -*-
"""Latarnie, plac zabaw, ławki, samochody."""
import math
import numpy as np
from narzedzia import *

RUST, OLIVE, YEL = lin(84, 40, 28), lin(44, 62, 48), lin(170, 138, 62)


def lamp(kind, h, yaw):
    """Zwraca (Geo, położenie źródła względem podstawy)."""
    g = Geo(); conc = lin(142, 126, 104); d = np.array([math.cos(yaw), math.sin(yaw), 0])
    if kind == "uliczna":
        g.tube([(0, 0, -.1), (0, 0, 1.1), (0, 0, 1.12), (0, 0, h * .84)], [.165, .150, .118, .085], conc, 14, caps=True); a = np.linspace(0, 1, 14); H0 = h * .84
        P = np.array([np.array([0, 0, H0 - .4]) + d * (1.75 * (1 - math.cos(t * math.pi / 2)) ** 1.15) + np.array([0, 0, (h - H0 + .4) * math.sin(t * math.pi / 2) ** .9]) for t in a]); g.tube(P, .034, lin(92, 88, 80), 8, .3)
        e = P[-1] + d * .05; g.tube([e - d * .1, e + d * .08, e + d * .34, e + d * .60, e + d * .70], [.045, .095, .13, .10, .03], lin(120, 118, 112), 12, .2, squash=.55); g.tube([e + d * .02 + (0, 0, .05), e + d * .3 + (0, 0, .075), e + d * .62 + (0, 0, .045)], [.05, .10, .05], SNOW, 8, squash=.45)
        return g, e + d * .34 + np.array([0, 0, -.10])
    g.tube([(0, 0, -.1), (0, 0, .9), (0, 0, .92), (0, 0, h - .3)], [.10, .09, .062, .05], conc, 12); g.tube([(0, 0, h - .32), (0, 0, h - .1), (0, 0, h + .02)], [.05, .075, .10], lin(70, 66, 60), 10); g.tube([(0, 0, h + .30), (0, 0, h + .36), (0, 0, h + .42)], [.17, .13, .02], SNOW, 12); return g, np.array([0, 0, h + .17])


def swing():
    g = Geo(); h, w = 2.25, 3.0
    for x, c in ((-w / 2, OLIVE), (w / 2, RUST)):
        for s in (-1, 1): g.rod((x + .12 * np.sign(x), s * .85, 0), (x, 0, h), .032, c, 8, .1)
        g.rod((x + .06 * np.sign(x), -.5, .95), (x + .06 * np.sign(x), .5, .95), .02, c, 6)
    g.rod((-w / 2, 0, h), (w / 2, 0, h), .036, RUST, 8, .1, snow=.05)
    for cx, a in ((-.68, .10), (.62, -.05)):
        for s in (-.2, .2):
            P = [(cx + s, 0, h), (cx + s, math.sin(a) * 1.75, h - math.cos(a) * 1.75)]; g.rod(P[0], P[1], .008, lin(70, 62, 54), 4, .3)
        q = np.array(P[1]) - (.2, 0, 0); g.box(q, (.48, .19, .035), lin(70, 48, 34)); g.box(q + (0, 0, .035), (.45, .17, .04), SNOW)
    return g


def climber():
    g = Geo(); W, n = 1.9, 7
    for s, c in ((-1, YEL), (1, RUST)):
        for x in (-W / 2, 0, W / 2): g.rod((x * 1.08, s * .85, 0), (x, s * .16, 2.35), .026, c if x else YEL, 8, .1)
        for i in range(n): t = (i + .7) / n; y = s * (.85 - .69 * t); z = 2.35 * t; g.rod((-W / 2 * (1.08 - .08 * t), y, z), (W / 2 * (1.08 - .08 * t), y, z), .017, YEL if i % 2 else lin(150, 60, 40), 6, .1, snow=.022)
    for x in (-W / 2, W / 2): g.rod((x, -.16, 2.35), (x, .16, 2.35), .022, YEL, 6)
    return g


def trzepak():
    g = Geo(); W, D, H = 3.1, 2.2, 2.15
    for x in (0, W):
        for y in (0, D): g.rod((x, y, -.1), (x, y, H), .036, RUST, 10, .08)
        g.rod((x, 0, H), (x, D, H), .034, RUST, 8, .08, snow=.045)
    for y in (0, D): g.rod((0, y, H), (W, y, H), .036, RUST, 8, .08, snow=.055)
    return g


def bench():
    g = Geo(); w = lin(104, 74, 46)
    for x in (-.75, .75): g.box((x, 0, .2), (.09, .42, .42), lin(130, 122, 112)); g.rod((x, .2, .4), (x, .30, .86), .022, lin(50, 48, 46), 6)
    for y in (-.16, 0, .16): g.box((0, y, .44), (1.9, .12, .04), w)
    for z in (.66, .82): g.box((0, .27 + (z - .66) * .2, z), (1.9, .035, .11), w)
    g.tube([(-.93, 0, .47), (-.4, 0, .49), (.3, .01, .485), (.93, 0, .47)], .2, SNOW, 8, squash=.35); g.tube([(-.93, .31, .88), (0, .31, .89), (.93, .31, .88)], .03, SNOW, 6); return g


def bin_(): g = Geo(); g.tube([(0, 0, .15), (0, 0, .75)], [.17, .2], lin(44, 70, 48), 12); g.tube([(0, 0, .72), (0, 0, .82), (0, 0, .87)], [.2, .16, .03], SNOW, 12); g.rod((0, .2, 0), (0, .2, .7), .025, lin(60, 58, 54), 6); return g


def stakes(h=1.4):
    g = Geo()
    for a in range(3): t = a * 2.094; g.rod((.22 * math.cos(t), .22 * math.sin(t), 0), (.2 * math.cos(t), .2 * math.sin(t), h), .025, lin(92, 72, 50), 6, snow=0); u = t + 2.094; g.rod((.2 * math.cos(t), .2 * math.sin(t), h - .1), (.2 * math.cos(u), .2 * math.sin(u), h - .1), .016, lin(92, 72, 50), 5)
    return g


CARS = {   # stacje: x, z_spód, z_pas(maska/szyba dół), z_dach, pół-szer. pasa, pół-szer. dachu;  oś przód->tył = +x
    "polonez": dict(L=4.32, st=[(0, .34, .60, .62, .70, .66), (.10, .26, .68, .72, .79, .74), (.9, .22, .76, .83, .82, .76), (1.22, .20, .80, .88, .825, .74), (1.95, .20, .86, 1.34, .825, .60), (2.35, .20, .87, 1.39, .825, .60), (3.05, .20, .87, 1.37, .825, .59), (3.45, .22, .88, 1.28, .82, .58), (4.12, .28, .88, .93, .79, .66), (4.28, .36, .80, .84, .74, .68)],
                     glass=[(1.28, 1.92, "w"), (1.98, 2.62, "s"), (2.72, 3.28, "s"), (3.48, 4.02, "w")], wh=(.78, 3.29), wr=.30, col=lin(206, 200, 186)),
    "maluch": dict(L=3.05, st=[(0, .36, .56, .58, .56, .52), (.08, .28, .66, .69, .64, .60), (.55, .22, .74, .80, .675, .62), (.80, .20, .78, .86, .68, .60), (1.28, .20, .80, 1.28, .685, .50), (1.6, .20, .81, 1.33, .685, .505), (2.15, .20, .81, 1.29, .68, .49), (2.45, .22, .82, 1.12, .67, .50), (2.90, .30, .78, .84, .63, .56), (3.02, .38, .72, .75, .58, .54)],
                    glass=[(.86, 1.25, "w"), (1.32, 1.86, "s"), (1.94, 2.32, "s"), (2.24, 2.44, "x")], wh=(.55, 2.39), wr=.26, col=lin(214, 206, 188)),
    "fiat125": dict(L=4.22, st=[(0, .36, .66, .68, .72, .70), (.07, .28, .76, .79, .79, .76), (.9, .22, .82, .87, .81, .76), (1.30, .20, .85, .92, .81, .72), (1.80, .20, .87, 1.38, .81, .59), (2.2, .20, .88, 1.43, .81, .60), (2.8, .20, .88, 1.40, .81, .59), (3.02, .22, .88, 1.34, .81, .58), (3.42, .24, .89, .95, .80, .70), (4.10, .30, .86, .90, .78, .74), (4.2, .38, .76, .79, .73, .70)],
                     glass=[(1.36, 1.77, "w"), (1.84, 2.38, "s"), (2.46, 3.0, "s"), (3.05, 3.38, "w")], wh=(.82, 3.32), wr=.29, col=lin(58, 66, 50))}


def car(kind, seed=0, col=None, snow=.085):
    K = CARS[kind]; g = Geo(); r = np.random.default_rng(seed); col = K["col"] if col is None else col; S = np.array(K["st"], float); L = K["L"]; xs = np.unique(np.r_[np.linspace(0, L * .995, 270), S[:, 0]])
    ker = lambda c: np.interp(xs, S[:, 0], c); f = [ker(S[:, i]) for i in range(1, 6)]
    def smo(a):
        b = np.pad(a, 2, mode="edge")
        for _ in range(4): b[2:-2] = (b[:-4] + 2 * b[1:-3] + 3 * b[2:-2] + 2 * b[3:-1] + b[4:]) / 9
        return b[2:-2]
    f[1:] = [smo(a) for a in f[1:]]; zb, zw, zr, wb, wr = f; prof = []                             # przekrój: 0..1 bok dolny, bok szyb, dach
    for t in np.linspace(0, 1, 26): prof.append(("b", t))
    for t in np.linspace(.04, .96, 12): prof.append(("g", t))
    for t in np.linspace(0, 1, 10): prof.append(("r", t))
    m = len(prof); P = np.zeros((len(xs), m, 3))
    for j, (k, t) in enumerate(prof):
        if k == "b": bul = .045 * math.sin(math.pi * min(1, t * 1.15)) - .05 * (1 - t) ** 3 - .012 * (abs(t - .62) < .07); P[:, j, 1] = wb + bul - .02; P[:, j, 2] = zb + (zw - zb) * t
        elif k == "g": P[:, j, 1] = wb - .025 + (wr - wb + .025) * t ** .92; P[:, j, 2] = zw + (zr - zw) * t * .95
        else: a = t * math.pi / 2; P[:, j, 1] = wr * np.cos(a) ** .55 if t < 1 else 0; P[:, j, 2] = zr * 1 - (zr - zw) * .05 * (1 - math.sin(a)) ** 2 + .035 * math.sin(a)
        P[:, j, 0] = xs
    nx = len(xs); du = np.gradient(P, axis=0); dv = np.gradient(P, axis=1); N = np.cross(du, dv); N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9; N *= np.sign((N[..., 1:2] * 1 + N[..., 2:3]).mean()) or 1
    tal = zr - zw; slope = np.abs(np.gradient(zr, xs)); C = np.tile(col, (nx, m, 1)); A = np.full((nx, m), .55); GL = lin(10, 12, 15)
    for a, b, k in K["glass"]:
        inx = (xs > a) & (xs < b)
        for j, (q, t) in enumerate(prof):
            if k == "s" and q == "g" and .1 < t < .9: h = inx & (tal > .20); C[h, j] = GL; A[h, j] = 1.
            if k == "w" and (q == "r" and t > .12): C[inx, j] = GL; A[inx, j] = 1.
    for j, (q, t) in enumerate(prof):
        if q == "b":
            if t < .16: C[:, j] = lin(26, 25, 24); A[:, j] = .05
            for w in K["wh"]: dd = K["wr"] + .055 - np.hypot(xs - w, P[:, j, 2] - K["wr"]); h = dd > 0; C[h, j] = lin(8, 8, 8); A[h, j] = 0; P[h, j, 1] -= .12 * np.clip(dd[h] / .02, 0, 1); rim = (dd <= 0) & (dd > -.03); C[rim, j] = C[rim, j] * .72
            for dx in ([1.96, 2.66, 3.32] if kind != "maluch" else [1.27, 1.90]): h = np.abs(xs - dx) < .012; C[h, j] = C[h, j] * .25
    idx = np.arange(nx * m).reshape(nx, m); a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel(); F = np.r_[np.c_[a, b, c], np.c_[a, c, d]]
    for s in (1, -1):
        Q = P.copy(); Q[..., 1] *= s; M = N.copy(); M[..., 1] *= s; g.add(Q.reshape(-1, 3), M.reshape(-1, 3), C.reshape(-1, 3), F if s > 0 else F[:, ::-1], 0); g.A[-1] = A.astype(np.float32).ravel()
    # czoło i tył
    for i, sg in ((0, -1), (nx - 1, 1)):
        for j in range(m - 1):
            p, q = P[i, j], P[i, j + 1]; pts = [p * (1, -1, 1), p, q, q * (1, -1, 1)]; g.quad(pts if sg > 0 else pts[::-1], col, .4)
    # śnieg na masce, szybach i dachu
    top = [j for j, (q, t) in enumerate(prof) if q == "r"]; Z = P[:, top].copy(); u = np.linspace(0, 1, len(top))[None]; nz = N[:, top, 2]; n1 = np.interp(xs, np.linspace(0, L, 14), r.normal(0, 1, 14))[:, None]
    keep = sm(nz, .50, .82) * sm(u, .02, .30) * sm(xs, .05, .35)[:, None] * (1 - sm(xs, L - .3, L - .05))[:, None]; T = snow * keep * (1 + .22 * n1 + .16 * np.sin(xs[:, None] * 5 + u * 4)); Z[..., 2] += T - .012 * (T < .012); Z[..., 1] *= 1 + .02 * (T > .03)
    dU, dV = np.gradient(Z, axis=0), np.gradient(Z, axis=1); NN = np.cross(dU, dV); NN /= np.linalg.norm(NN, axis=2, keepdims=True) + 1e-9; NN *= np.sign(NN[..., 2:3].mean()); k = len(top); idx = np.arange(nx * k).reshape(nx, k); a, b, c, d = idx[:-1, :-1].ravel(), idx[1:, :-1].ravel(), idx[1:, 1:].ravel(), idx[:-1, 1:].ravel(); F2 = np.r_[np.c_[a, b, c], np.c_[a, c, d]]; ok = T.ravel()[F2].max(1) > .010; F2 = F2[ok]
    for s in (1, -1): Q = Z.copy(); Q[..., 1] *= s; M = NN.copy(); M[..., 1] *= s; g.add(Q.reshape(-1, 3), M.reshape(-1, 3), SNOW, F2 if s > 0 else F2[:, ::-1], 0)
    W = S[:, 4].max(); wr_ = K["wr"]
    for w in K["wh"]:
        for s in (-1, 1):
            y = s * (W - .11); th = np.linspace(0, 2 * math.pi, 25); g.tube(np.c_[w + (wr_ - .065) * np.cos(th), np.full(25, y), wr_ + (wr_ - .065) * np.sin(th)], .07, lin(14, 13, 13), 8); 
            V = [(w, y + s * .045, wr_)] + [(w + .19 * math.cos(t), y + s * .055, wr_ + .19 * math.sin(t)) for t in th]; g.add(V, [(0, s, 0)] * 26, lin(96, 94, 90), [((0, i + 1, i + 2) if s < 0 else (0, i + 2, i + 1)) for i in range(24)], .3)
            for q in range(8): t = q * math.pi / 4; g.box((w + .12 * math.cos(t), y + s * .057, wr_ + .12 * math.sin(t)), (.035, .006, .035), lin(20, 20, 20))
        g.box((w, 0, wr_ + .1), (.6, W * 1.6, .4), lin(6, 6, 6))
    zf = S[1, 2]; blk = lin(24, 24, 25)
    for x, sg in ((-.03, -1), (L + .02, 1)):
        g.box((x, 0, .44), (.13, W * 1.94, .13), blk, a=.1); g.tube([(x, -W * .93, .51), (x, 0, .515), (x, W * .93, .51)], .05, SNOW, 7, squash=.6); g.box((x + sg * .07, 0, .44 if kind != "maluch" else .36), (.012, .52, .11), lin(200, 198, 188), a=.1)
        for s in (-1, 1):
            hy = s * W * (.70 if kind != "maluch" else .72); g.box((x - sg * .02, hy, zf - .07 if sg < 0 else .66), (.07, .30 if kind != "maluch" else .2, .13), lin(188, 188, 180) if sg < 0 else lin(120, 14, 10), a=1.); g.box((x - sg * .02, s * W * .93, zf - .07 if sg < 0 else .66), (.07, .09, .12), lin(180, 88, 20), a=.8)
    if kind != "maluch": g.box((-.005, 0, zf - .07), (.05, W * .95, .12), lin(16, 16, 17), a=.3); [g.box((-.03, y, zf - .07), (.02, .012, .11), lin(60, 60, 60)) for y in np.linspace(-.35, .35, 18)]
    for s in (-1, 1): g.box((1.42 if kind != "maluch" else .98, s * (W + .07), .95 if kind != "maluch" else .90), (.09, .16, .11), blk, a=.4, top=SNOW)
    g.V = [v - np.array([L / 2, 0, 0], np.float32) for v in g.V]; return g
