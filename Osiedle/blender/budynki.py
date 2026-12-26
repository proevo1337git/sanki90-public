# -*- coding: utf-8 -*-
"""Blok z wielkiej płyty: ściany do wypalenia (Atlas) + drobnica (Geo) + szyby (lista)."""
import math
import numpy as np
from narzedzia import *

FH, Z0 = 2.8, 1.55                                   # wysokość kondygnacji, poziom parteru
WHITE, FRAME = lin(196, 192, 182), lin(206, 203, 196)
RAIL = [lin(58, 40, 30), lin(40, 56, 50), lin(70, 66, 58), lin(92, 52, 32), lin(36, 44, 46), lin(104, 92, 70)]


def facade_texture(name, L, H, wins, seams_x, seed, base=(121, 113, 99), ppm=96):
    """Albedo płyt: kruszywo, różnice odcieni płyt, spoiny, zacieki pod parapetami."""
    w, h = int(L * ppm), int(H * ppm); rng = np.random.default_rng(seed); X = (np.arange(w) + .5) / ppm; Z = ((np.arange(h) + .5) / ppm)[:, None]
    c = np.ones((h, w), np.float32); sx = [0] + sorted(seams_x) + [L]; zs = [0, Z0 - .25] + [Z0 - .12 + FH * k for k in range(1, 5)] + [H]
    for a, b in zip(sx, sx[1:]):
        for p, q in zip(zs, zs[1:]):
            c[int(p * ppm):int(q * ppm), int(a * ppm):int(b * ppm)] *= rng.uniform(.86, 1.10)
    n1 = spectral((h, w), 1 / ppm, .5, 6, .9, seed); n2 = spectral((h, w), 1 / ppm, .008, .06, -.4, seed + 1); n3 = spectral((h, w), 1 / ppm, .05, .8, .3, seed + 2)
    st = spectral((h, w), 1 / ppm, .03, 6, .4, seed + 3, aniso=(1, 14))
    c *= 1 + .07 * n1 + .15 * n2 + .05 * n3; c *= 1 - .13 * sm(st, .3, 1.8)
    for (x, z, ww, hh) in wins:                      # zacieki
        i0, i1 = int((x - ww / 2 - .1) * ppm), int((x + ww / 2 + .1) * ppm); j1 = int((z - hh / 2) * ppm); j0 = max(0, j1 - int(1.5 * ppm))
        if j1 <= j0: continue
        g = np.linspace(0, 1, j1 - j0)[:, None] ** 1.3; e = np.abs(np.linspace(-1, 1, i1 - i0)) ** 6 * .5 + .5
        c[j0:j1, i0:i1] *= 1 - .34 * g * e * np.clip(.55 + .4 * st[j0:j1, i0:i1], 0, 1)
    wob = (spectral((1, w), 1 / ppm, .1, 2, .5, seed + 5)[0] * .004)
    for z in zs[1:-1]:
        d = np.abs(Z - z - wob[None]); c = np.where(d < .10, c * (1 + .10 * n3), c); c = c * (1 - .72 * np.exp(-(d / .026) ** 2)) * (1 - .22 * np.exp(-(np.maximum(z - Z, 0) / .28) ** 1.0) * (Z < z))
    for x in seams_x:
        d = np.abs(X[None] - x - .003 * n3); c = c * (1 - .70 * np.exp(-(d / .025) ** 2)) * (1 - .10 * np.exp(-(d / .10) ** 2))
    c *= 1 - .35 * np.exp(-Z / .5) - .16 * np.exp(-(H - Z) / .6)
    b = lin(*base); t = np.clip(n1 * .5 + .5, 0, 1)[..., None]
    rgb = c[..., None] * (b * (1 - t) + b * np.array([1.05, .97, .88]) * t)
    return image(name, np.clip(rgb, .004, .9))


def m_facade(name, img, L, H):
    def b(n):
        uv = n("ShaderNodeUVMap", uv_map="lok").outputs[0]; s = n("ShaderNodeVectorMath", {0: uv, 1: (1 / L, 1 / H, 0)}, operation="MULTIPLY").outputs[0]
        return n("ShaderNodeBsdfDiffuse", {0: n("ShaderNodeTexImage", {0: s}, image=img, extension="EXTEND").outputs[0]}).outputs[0]
    return material(name, b)


class Block:
    def __init__(s, name, L, D, size, windows, bays, stairs, seams, lit, seed=0, detail=True, base=(121, 113, 99), dens=96):
        s.name, s.L, s.D = name, L, D; s.at = Atlas(name, size); s.g = Geo(); s.panes = []; s.rng = np.random.default_rng(seed); s.detail = detail
        s.H = H = Z0 + 4 * FH + .55; A = s.at; k = 1 if detail else .6
        wl = [(x, Z0 + 1.55 + FH * f, 1.34 if x not in stairs else 1.25, 1.42) for x in windows for f in range(4) if not (x in stairs and f == 0)]
        s.mF = m_facade(name + "_plyta", facade_texture(name + "_plyta", L, H, wl, seams, seed, base, dens if detail else 48), L, H)
        s.mC = m_noise(name + "_cokol", lin(58, 52, 46), lin(84, 76, 66), 5); s.mL = m_noise(name + "_loggia", lin(196, 168, 112), lin(214, 190, 138), 2.2, streak=.4)
        s.mW = m_noise(name + "_tynk", lin(150, 138, 116), lin(178, 164, 138), 1.6, streak=.25); s.mS = m_noise("snieg_dach", SNOW * .9, SNOW, 2); s.mB = m_noise(name + "_beton", lin(92, 86, 78), lin(130, 122, 110), 4)
        s.mD = m_noise(name + "_papa", lin(24, 32, 30), lin(40, 50, 46), 3)
        holes = [(x - w / 2, x + w / 2, z - h / 2, z + h / 2) for x, z, w, h in wl]
        zt = Z0 + 4 * FH; holes += [(a, b, Z0 - .16, zt) for a, m, b in bays]
        doors = []
        for x in stairs: doors.append((x - 1.35, x + 1.35, 0.12, 2.55)); holes.append(doors[-1])
        s.wall(holes, H, dens)
        for x, z, w, h in wl:
            f = round((z - Z0 - 1.55) / FH); s.window(x, z, w, h, 0, .13, lit.get((round(x, 1), f)), grille=(f == 0 and detail))
        for i, b in enumerate(bays): s.bay(i, b, lit, k)
        for x in stairs: s.entrance(x, k)
        # ściany szczytowe, tył, dach
        A.quad(A.chart(D, H, 40 * k), (0, 0, D, H), [(L, 0, 0), (L, D, 0), (L, D, H), (L, 0, H)], s.mW); A.quad(A.chart(D, H, 40 * k), (0, 0, D, H), [(0, D, 0), (0, 0, 0), (0, 0, H), (0, D, H)], s.mW)
        A.face([(L, D, 0), (0, D, 0), (0, D, H), (L, D, H)], s.mW, 16)
        for f in range(4):
            for x in np.arange(2.2, L - 1, 3.3):
                z = Z0 + 1.55 + FH * f; w = 1.4; lt = ((1, .72, .42), s.rng.uniform(.4, 1.1)) if s.rng.random() < .2 else None
                s.pane([(x + w / 2, D + .02, z - .7), (x - w / 2, D + .02, z - .7), (x - w / 2, D + .02, z + .7), (x + w / 2, D + .02, z + .7)], lt)
                s.g.box((x, D + .03, z), (.07, .05, 1.4), FRAME); [s.g.box((x + q, D + .03, z), (.08, .05, 1.5), FRAME) for q in (-.7, .7)]; [s.g.box((x, D + .03, z + q), (1.5, .05, .08), FRAME) for q in (-.7, .7)]
        s.roof(bays, k)
        if detail: s.clutter(bays)

    def wall(s, holes, H, dens):
        A, L = s.at, s.L; ch = A.chart(L, H, dens); xs = sorted({0, L} | {h[0] for h in holes} | {h[1] for h in holes}); zs = sorted({0, H} | {h[2] for h in holes} | {h[3] for h in holes})
        for a, b in zip(xs, xs[1:]):
            r = None
            for p, q in zip(zs, zs[1:]):
                cx, cz = (a + b) / 2, (p + q) / 2; hole = any(h[0] < cx < h[1] and h[2] < cz < h[3] for h in holes)
                if hole:
                    if r: A.quad(ch, (a, r[0], b, r[1]), [(a, 0, r[0]), (b, 0, r[0]), (b, 0, r[1]), (a, 0, r[1])], s.mF); r = None
                else: r = (r[0], q) if r else (p, q)
            if r: A.quad(ch, (a, r[0], b, r[1]), [(a, 0, r[0]), (b, 0, r[0]), (b, 0, r[1]), (a, 0, r[1])], s.mF)
        A.box((0, -.05, 0), (L, 0, .85), s.mC, 24, skip="bd")

    def pane(s, P, lit, cell=None):
        c = s.rng.integers(0, 16) if cell is None else cell; col, st = (lit[0], lit[1]) if lit else ((1, .8, .6), 0.)
        s.panes.append((np.array(P, float), int(c) if cell == 15 else int(c) % 15, np.array(col, float), float(st)))

    def window(s, x, z, w, h, y, rec, lit, grille=False, door=False, cell=None):
        g, yb = s.g, y + rec; x0, x1, z0, z1 = x - w / 2, x + w / 2, z - h / 2, z + h / 2
        s.at.face([(x0, y, z1), (x1, y, z1), (x1, yb, z1), (x0, yb, z1)][::-1], s.mB, 16)
        s.at.face([(x0, y, z0), (x0, yb, z0), (x0, yb, z1), (x0, y, z1)], s.mB, 16); s.at.face([(x1, yb, z0), (x1, y, z0), (x1, y, z1), (x1, yb, z1)], s.mB, 16)
        s.pane([(x0, yb, z0), (x1, yb, z0), (x1, yb, z1), (x0, yb, z1)], lit, cell); t = .075; yf = yb - .03
        for xx in (x0 + t / 2, x1 - t / 2): g.box((xx, yf, z), (t, .07, h), FRAME)
        for zz in (z0 + t / 2, z1 - t / 2): g.box((x, yf, zz), (w, .07, t), FRAME)
        m = x + (.0 if s.rng.random() < .6 else .17 * w); g.box((m, yf - .01, z), (.10, .08, h), FRAME)
        if not door:
            g.box((x, y - .02, z0 - .02), (w + .12, .26, .03), lin(120, 118, 112)); V = np.array([[x0, y - .13, z0 - .003], [x1, y - .13, z0 - .003]])
            g.tube([(x0 - .03, y - .03, z0 + .005), (x, y - .035, z0 + .012), (x1 + .03, y - .03, z0 + .005)], .075, SNOW, 6, squash=.5)
        if grille:
            for q in np.arange(-w, w, .19):
                for sg in (-1, 1):
                    a, b = max(-w / 2, q), min(w / 2, q + h)
                    if b > a: g.rod((x + sg * a, y - .03, z0 + (a - q)), (x + sg * b, y - .03, z0 + (b - q)), .006, lin(30, 28, 26), 3)

    def bay(s, bi, b, lit, k):
        A, g, rng = s.at, s.g, s.rng; xl, xm, xr = b; yo, yi = -.50, 1.0; zt = Z0 + 4 * FH
        for x in (xl, xm, xr): A.box((x - .06, yo, 0.5), (x + .06, yi, zt), s.mL if x == xm else s.mB, 34 * k, skip="btd")
        for f in range(5):
            z = Z0 + FH * f
            A.box((xl, yo, z - .16), (xr, yi, z), s.mB, 40 * k, skip="blr")
            if f == 4: break
            for h, (a, c) in enumerate(((xl, xm), (xm, xr))):
                a, c = a + .06, c - .06; cx, w = (a + c) / 2, c - a; z1 = z + FH - .16; lt = lit.get((f"b{bi}{'lp'[h]}", f)); cell = rng.integers(0, 16)
                gx = cx + (.15 if h else -.15); hs = [(gx - 1.25, gx + .35, z + .85, z + 2.3), (gx + .35, gx + 1.2, z + .08, z + 2.3)]; ch = A.chart(w, z1 - z, 48 * k)
                xs, zs = sorted({a, c, hs[0][0], hs[0][1], hs[1][1]}), sorted({z, z1, z + .08, z + .85, z + 2.3})
                for p, q in zip(xs, xs[1:]):
                    for u, v in zip(zs, zs[1:]):
                        if not any(H[0] < (p + q) / 2 < H[1] and H[2] < (u + v) / 2 < H[3] for H in hs): A.quad(ch, (p - a, u - z, q - a, v - z), [(p, yi, u), (q, yi, u), (q, yi, v), (p, yi, v)], s.mL)
                for (p, q, u, v), dr in zip(hs, (False, True)): s.window((p + q) / 2, (u + v) / 2, q - p, v - u, yi, .09, lt, door=True, cell=cell % 15)
                s.railing(a - .06, c + .06, yo, z, (bi * 7 + f * 3 + h) if s.detail else 1)
                if s.detail and rng.random() < .75: s.stuff(a, c, yo, yi, z)
        # daszek nad ostatnim balkonem
        z = zt + .12; P = [(xl - .15, -1.05, z - .02), (xr + .15, -1.05, z - .02), (xr + .15, .1, z + .33), (xl - .15, .1, z + .33)]
        A.face(P, s.mS, 40 * k); A.face([P[1], P[0], tuple(np.add(P[0], (0, 0, -.05))), tuple(np.add(P[1], (0, 0, -.05)))][::-1], s.mS, 40)
        D = [tuple(np.add(p, (0, 0, -.06))) for p in P]; A.face([D[1], D[0], D[3], D[2]], s.mD, 24); g.tube([(xl - .15, -1.05, z - .01), ((xl + xr) / 2, -1.06, z), (xr + .15, -1.05, z - .01)], .07, SNOW, 7, squash=.9)

    def railing(s, a, b, y, z, v):
        g = s.g; col = RAIL[v % len(RAIL)]; top = z + 1.05; kind = v % 5
        g.rod((a, y, top), (b, y, top), .024, col, 6, .2, snow=.03); g.rod((a, y, z + .1), (b, y, z + .1), .016, col, 5)
        if kind in (0, 2, 3):
            for x in np.arange(a + .06, b, .115): g.box((x, y, z + .57), (.014, .014, .95), col)
        else:                                          # blacha falista / deski
            n = int((b - a) / .055); xs = np.linspace(a + .02, b - .02, n); yy = y - .012 + .012 * np.cos(np.arange(n) * math.pi)
            for i in range(n - 1): g.quad([(xs[i], yy[i], z + .14), (xs[i + 1], yy[i + 1], z + .14), (xs[i + 1], yy[i + 1], z + .98), (xs[i], yy[i], z + .98)], col * (1 + .25 * (i % 2)))
            g.quad([(b, y + .03, z + .14), (a, y + .03, z + .14), (a, y + .03, z + .98), (b, y + .03, z + .98)], col * .7)
        for x in (a + .1, b - .1):
            if s.rng.random() < .4: g.rod((x, y, top - .1), (x + .02, y - .85, top + .05), .012, lin(60, 58, 54), 4)

    def stuff(s, a, c, yo, yi, z):
        g, r = s.g, s.rng; w = c - a
        for _ in range(r.integers(1, 5)):
            x = r.uniform(a + .3, c - .3); q = r.integers(0, 4)
            if q == 0:                                  # doniczka z suchą rośliną
                g.rod((x, yo + .22, z), (x, yo + .22, z + .24), .11, lin(120, 62, 38), 9)
                for _ in range(14): e = r.normal(size=3) * (.16, .13, .1) + (0, 0, .45); g.rod((x, yo + .22, z + .22), (x + e[0], yo + .22 + e[1], z + .22 + e[2]), .006, lin(52, 48, 28), 3)
            elif q == 1: g.box((x, yi - .25, z + .4), (.55, .4, .8), lin(120, 104, 80) * r.uniform(.5, 1))
            elif q == 2: g.box((x, yo + .3, z + .2), (.4, .3, .4), lin(90, 70, 60) * r.uniform(.4, 1.1))
            else:                                       # suszarka
                for dy in np.linspace(.1, .6, 5): g.rod((a, yo + .2 + dy, z + 2.35), (c, yo + .2 + dy, z + 2.35), .004, WHITE, 3)

    def dish(s, x, z, y=-.75, r=.42, yaw=.5):
        g = s.g; n = np.array([math.sin(yaw), -math.cos(yaw), .42]); n /= np.linalg.norm(n); u = np.cross(n, (0, 0, 1)); u /= np.linalg.norm(u); v = np.cross(u, n); c = np.array([x, y, z]); V, N, F = [], [], []
        for i in range(6):
            q = i / 5; 
            for j in range(22): t = j / 22 * 2 * math.pi; d = u * math.cos(t) + v * math.sin(t); V.append(c + d * r * q + n * (.1 * q * q)); N.append(n * 1 - d * .4 * q)
        N = np.array(N); N /= np.linalg.norm(N, axis=1, keepdims=True)
        for i in range(5):
            for j in range(22): a, b = i * 22 + j, i * 22 + (j + 1) % 22; F += [(a, b, b + 22), (a, b + 22, a + 22)]
        g.add(V, N, lin(186, 182, 172), F, .1); g.add(np.array(V) - n * .01, -N, lin(120, 116, 108), [f[::-1] for f in F]); g.rod(c - v * r * .9 + n * .1, c + n * .42, .012, lin(90, 88, 82), 4); g.rod(c, (x, y + .8, z - .1), .02, lin(80, 78, 72), 5)
        g.box(c + n * .43, (.07, .1, .07), lin(150, 148, 140))

    def entrance(s, x, k):
        A, g = s.at, s.g; g.box((x, -.72, 2.72), (3.3, 1.55, .14), lin(110, 100, 86)); g.box((x, -.72, 2.85), (3.36, 1.6, .13), SNOW); g.tube([(x - 1.68, -1.5, 2.84), (x, -1.52, 2.85), (x + 1.68, -1.5, 2.84)], .075, SNOW, 7)
        A.box((x - 1.35, 0, .12), (x + 1.35, 1.2, 2.55), s.mW, 40 * k, skip="ftblrd"); 
        for P in ([(x - 1.35, .9, .12), (x + 1.35, .9, .12), (x + 1.35, .9, 2.55), (x - 1.35, .9, 2.55)], [(x - 1.35, 0, .12), (x - 1.35, .9, .12), (x - 1.35, .9, 2.55), (x - 1.35, 0, 2.55)],
                  [(x + 1.35, .9, .12), (x + 1.35, 0, .12), (x + 1.35, 0, 2.55), (x + 1.35, .9, 2.55)], [(x - 1.35, .9, 2.55), (x + 1.35, .9, 2.55), (x + 1.35, 0, 2.55), (x - 1.35, 0, 2.55)], [(x - 1.35, 0, .12), (x + 1.35, 0, .12), (x + 1.35, .9, .12), (x - 1.35, .9, .12)]): A.face(P, s.mW, 40 * k)
        for sx in (-1.42, 1.42): g.box((x + sx, -.7, 1.35), (.14, 1.35, 2.6), lin(150, 132, 96))
        for i, dx in enumerate((-.58, .58)):
            c = lin(74, 38, 24); g.box((x + dx, .86, 1.2), (1.0, .06, 2.1), c)
            s.pane([(x + dx - .32, .82, 1.15), (x + dx + .32, .82, 1.15), (x + dx + .32, .82, 2.05), (x + dx - .32, .82, 2.05)], ((1, .60, .30), .55), 5); g.rod((x + dx - .4, .8, 1.0), (x + dx - .4, .8, 1.25), .015, lin(150, 150, 140), 5, .5)
        g.box((x, -.6, .1), (3, 1.3, .14), lin(120, 112, 100), top=SNOW * .6); s.lamp = getattr(s, "lamp", []) + [(x - .55, -.35, 2.5)]
        s.pane([(x - .7, -.42, 2.62), (x - .7, -.26, 2.62), (x - .4, -.26, 2.62), (x - .4, -.42, 2.62)], ((1, .66, .36), 9.), 15)

    def roof(s, bays, k):
        A, g, L, D, H, r = s.at, s.g, s.L, s.D, s.H, s.rng; o = .38
        A.box((-.1, -o, H - .03), (L + .1, D + o, H + .13), s.mD, 24, skip="t"); A.face([(-.1, -o, H + .16), (L + .1, -o, H + .16), (L + .1, D / 2, H + .55), (-.1, D / 2, H + .55)], s.mS, 26 * k); A.face([(-.1, D / 2, H + .55), (L + .1, D / 2, H + .55), (L + .1, D + o, H + .16), (-.1, D + o, H + .16)], s.mS, 20 * k)
        x = np.linspace(-.1, L + .1, int(L * 3)); g.tube(np.c_[x, np.full_like(x, -o), H + .15 + .012 * np.sin(x * 5) + .012 * np.sin(x * 13.1)], .075, SNOW, 7, squash=.9)
        g.rod((-.1, -o - .07, H + .02), (L + .1, -o - .07, H + .02), .07, lin(38, 50, 46), 8, .15)                 # rynna
        for sx in (0, L): g.quad([(sx + (.1 if sx else -.1), -o, H + .1), (sx + (.1 if sx else -.1), D + o, H + .1), (sx + (.1 if sx else -.1), D / 2, H + .6), (sx + (.1 if sx else -.1), D / 2, H + .6)], lin(60, 58, 54))
        for x in np.arange(4, L, 7.2):
            y = D * .5 + r.uniform(-1.5, 1.5); z = H + .4; g.box((x, y, z + .45), (r.uniform(.8, 1.5), .75, .95), lin(74, 66, 58)); g.box((x, y, z + .98), (1.6, .9, .1), lin(66, 62, 56), top=SNOW); g.box((x, y, z + 1.08), (1.5, .8, .12), SNOW)
            for q in (-.3, .3): g.rod((x + q, y, z + 1.1), (x + q, y, z + 1.6), .09, lin(50, 48, 46), 8); g.rod((x + q, y, z + 1.6), (x + q, y, z + 1.72), .15, lin(44, 42, 40), 8)
        for x in (6.8, L * .47, L - 8.8):                                                                       # rury spustowe
            if all(abs(x - q) > .3 for b in bays for q in b): pass

    def clutter(s, bays):
        g, L, H, D = s.g, s.L, s.H, s.D
        def ant(x, y, h, yaw):
            z = H + .4; c = lin(26, 26, 28); g.rod((x, y, z), (x, y, z + h), .028, c, 6); d = np.array([math.cos(yaw), math.sin(yaw), 0]); p = np.array([-d[1], d[0], 0])
            for zz, l, n, w in ((h - .1, 2.4, 9, .5), (h - 1.0, 1.7, 5, .8), (h - 1.8, 1.0, 3, 1.0)):
                a = np.array([x, y, z + zz]); g.rod(a - d * l * .4, a + d * l * .6, .014, c, 4)
                for t in np.linspace(-.38, .58, n): q = a + d * l * t; g.rod(q - p * w * .5, q + p * w * .5, .007, c, 3)
            for q in ((2, 1), (-2, 1), (0, -2)): g.rod((x, y, z + h * .7), (x + q[0], y + q[1], z), .004, c, 3)
        ant(29.0 if L > 35 else 8, 4.5, 4.4, .25); ant(L - .9, 5.5, 1.7, 1.1)


def m_panes(name, atlas_img, k):
    """Szyby świecące w Cycles - oświetlają balkony i śnieg."""
    def b(n):
        t = n("ShaderNodeTexImage", {0: n("ShaderNodeUVMap", uv_map="UVMap").outputs[0]}, image=atlas_img).outputs[0]
        c = n("ShaderNodeMix", {0: 1.0, 6: t, 7: n("ShaderNodeVertexColor", layer_name="kolor").outputs[0]}, data_type="RGBA", blend_type="MULTIPLY").outputs[2]
        return n("ShaderNodeEmission", {0: c, 1: k}).outputs[0]
    return material(name, b)


def window_atlas(N=2048):
    """16 wnętrz: firanki, zasłony, żyrandole, rośliny na parapecie."""
    S = N // 4; out = np.zeros((N, N, 3), np.float32); y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S
    for c in range(16):
        r = np.random.default_rng(100 + c); lx, ly = r.uniform(.25, .75), r.uniform(.68, .92); d = np.hypot(x - lx, (y - ly) * 1.1); room = .34 + .75 * np.exp(-(d / .42) ** 2)
        ph = np.cumsum(r.normal(0, .55, S)); ph = np.convolve(ph, np.ones(9) / 9, "same"); fr = r.uniform(26, 46)
        fold = .5 + .5 * np.sin(x * fr * 2 * math.pi / 2 + ph[None] * .5 + .5 * np.sin(y * 3 + c)); n = np.abs(spectral((S, S), 1 / S, .01, .3, .4, c)); lace = .95 + .05 * np.sin(x * 260) * np.sin(y * 260)
        img = np.stack([room, room * .86, room * .66], -1)
        img[(y > .8) & (np.abs(x - .12) < .1) & (c % 3 == 0)] *= .55; furn = (y < .42 + .1 * (c % 2)) & (np.abs(x - r.uniform(.2, .8)) < .16); img[furn] *= .45
        lamp = np.exp(-(d / .045) ** 2) * 2.4 + np.exp(-(d / .13) ** 2) * .7; img += lamp[..., None] * np.array([1, .82, .55])
        if c % 5 != 4:                                  # firanka
            op = .62 + .20 * fold; bot = .06 + .05 * np.sin(x * 9 + c); op = np.where(y < bot, .15, op); cur = room * (.66 + .5 * fold) * lace + .55 * lamp
            img = img * (1 - op[..., None]) + op[..., None] * cur[..., None] * np.array([1, .93, .80])
        if c % 2 == 0:                                  # zasłony po bokach
            w = r.uniform(.10, .2); m = sm(np.abs(x - .5), .5 - w - .015, .5 - w + .015); tint = [(.62, .34, .18), (.72, .60, .36), (.40, .44, .34), (.7, .42, .36)][c // 2 % 4]
            img = img * (1 - m[..., None]) + m[..., None] * (.25 + .5 * fold * room)[..., None] * np.array(tint)
        for _ in range(r.integers(0, 4)):               # rośliny / bibeloty na parapecie
            px, h = r.uniform(.1, .9), r.uniform(.08, .26); pot = (np.abs(x - px) < .035) & (y < .07); img[pot] *= .15
            for _ in range(22): a = r.normal(math.pi / 2, .7); q = np.linspace(0, 1, 40); qx, qy = px + np.cos(a) * h * q + .03 * np.sin(q * 5), .06 + np.sin(a) * h * q; ii, jj = np.clip((qy * S).astype(int), 0, S - 3), np.clip((qx * S).astype(int), 0, S - 3); img[ii, jj] *= .3; img[ii + 1, jj] *= .35; img[ii, jj + 1] *= .35
        if c == 15: img = np.ones_like(img)
        j, i = divmod(c, 4); out[j * S:(j + 1) * S, i * S:(i + 1) * S] = img
    return out
