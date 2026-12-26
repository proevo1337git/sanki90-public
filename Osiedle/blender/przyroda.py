# -*- coding: utf-8 -*-
"""Drzewa (rozgałęzianie rekurencyjne), krzewy, żywopłoty, trawa."""
import math
import numpy as np
from narzedzia import *

KINDS = dict(
    brzoza=dict(h=15.2, r=.15, lean=.025, levels=[(38, .29, .50, 50, -.02, 14), (10, .46, .55, 42, -.40, 9), (8, .62, .6, 36, -1.7, 8)], bark=lin(176, 168, 156), dark=lin(30, 24, 21), start=.24),
    lipa=dict(h=10.5, r=.19, lean=.05, levels=[(17, .52, .75, 52, .10, 12), (12, .42, .6, 44, .02, 8), (13, .40, .62, 42, -.05, 5)], bark=lin(50, 42, 36), dark=lin(34, 28, 25), start=.20),
    topola=dict(h=17.5, r=.27, lean=.008, levels=[(52, .33, .5, 30, .55, 12), (9, .42, .6, 26, .40, 7), (7, .45, .62, 30, .2, 5)], bark=lin(58, 50, 42), dark=lin(38, 32, 28), start=.10),
    jablon=dict(h=3.7, r=.13, lean=.15, levels=[(13, .84, .8, 66, -.10, 12), (12, .45, .6, 50, .02, 8), (10, .42, .6, 48, .10, 5)], bark=lin(48, 38, 32), dark=lin(34, 27, 23), start=.30),
    krzak=dict(h=.5, r=.03, lean=.2, levels=[(26, 3.6, .8, 34, -.05, 9), (7, .42, .6, 34, .05, 6), (6, .40, .6, 36, .05, 4)], bark=lin(58, 46, 34), dark=lin(46, 36, 27), start=.0),
    mlode=dict(h=2.9, r=.025, lean=.03, levels=[(12, .30, .6, 42, .15, 7), (6, .4, .6, 40, .0, 5)], bark=lin(56, 46, 38), dark=lin(40, 32, 28), start=.4))


def tree(kind, seed, q=1.):
    K = KINDS[kind]; dens = q; r = np.random.default_rng(seed); g = Geo()

    def grow(p, d, L, rad, lev, grav, n):
        P = [np.array(p, float)]; d = np.array(d, float); st = L / n
        for i in range(n):
            d = d + r.normal(0, (.10 if kind in ('jablon', 'krzak', 'lipa') else .035) if lev == 0 else .09 + .05 * lev, 3) + np.array([0, 0, grav]) * (st * (.5 + i / n)) / max(.25, L * .35) * .35; d /= np.linalg.norm(d); P.append(P[-1] + d * st)
        t = np.linspace(0, 1, n + 1); rr = rad * (1 - t * .86) if lev else rad * ((1 - t) ** .8 * .94 + .06); 
        if lev == 0 and kind != "krzak": rr = rr * (1 + .55 * np.exp(-t * K["h"] / .22))
        return np.array(P), np.maximum(rr, .0035)
    n0 = 22 if K["h"] > 4 else 9; T, R = grow((0, 0, -.12), (r.normal(0, K["lean"]), r.normal(0, K["lean"]), 1), K["h"], K["r"], 0, .5, n0)
    c = np.repeat(K["bark"][None], n0 + 1, 0)
    if kind == "brzoza":                                # kora: pień gęsto, poprzeczne ciemne blizny
        q = np.linspace(0, 1, 260); T2 = np.c_[[np.interp(q, np.linspace(0, 1, n0 + 1), T[:, k]) for k in range(3)]].T; R2 = np.interp(q, np.linspace(0, 1, n0 + 1), R); base = np.clip(1.25 - q * K["h"] / 2.0, 0, 1) ** 1.2
        th = np.arange(16) * 2 * math.pi / 16; g0 = Geo(); g0.tube(T2, R2, K["bark"], 16); V, N, C, A, RR, F = g0.arrays(); C = np.array(C); i = np.repeat(np.arange(260), 16); j = np.tile(np.arange(16), 260)
        scar = np.zeros(len(V)); 
        for _ in range(230): a, b, w, h = r.integers(0, 260), r.integers(0, 16), r.uniform(.8, 3.6), r.uniform(.5, 1.3); dj = np.minimum((j - b) % 16, (b - j) % 16); scar = np.maximum(scar, np.exp(-(dj / w) ** 2 - ((i - a) / h) ** 2) * r.uniform(.6, 1))
        rough = r.uniform(0, 1, len(V)); m = np.clip(np.maximum(scar, base[i] * (.65 + .6 * rough)), 0, 1)[:, None]; C = C * (1 - m) + lin(26, 21, 18) * m; V = V + N * ((rough - .5) * .03 * base[i])[:, None]; g.add(V, N, C, F, 0, RR)
    else: g.tube(T, R, c * r.uniform(.85, 1.1, (n0 + 1, 1)), 10)

    def children(P, R, lev, L):
        if lev >= len(K["levels"]): return
        cnt, lr, rr, ang, grav, n = K["levels"][lev]; start = K["start"] if lev == 0 else .22; k = len(P) - 1; cnt = max(2, int(cnt * dens * r.uniform(.8, 1.2))) if lev else cnt; az = r.uniform(0, 6.28)
        for q in range(cnt):
            t = start + (1 - start) * ((q + r.uniform(.1, .9)) / cnt); i = min(int(t * k), k - 1); f = t * k - i; p = P[i] * (1 - f) + P[i + 1] * f; d = P[i + 1] - P[i]; d /= np.linalg.norm(d); az += 2.4 + r.normal(0, .3)
            u = np.cross(d, (0.3, .5, .8)); u /= np.linalg.norm(u); v = np.cross(d, u); a = math.radians(ang * r.uniform(.75, 1.25)); dd = d * math.cos(a) + (u * math.cos(az) + v * math.sin(az)) * math.sin(a)
            shape = (1.15 - .75 * t) if lev == 0 and kind in ("brzoza", "lipa", "topola") else (1.1 - .4 * t); l = L * lr * shape * r.uniform(.75, 1.2); rad = np.interp(t, np.linspace(0, 1, k + 1), R) * rr * r.uniform(.6, .85)
            rad = min(rad, l * .022 + .004); P2, R2 = grow(p, dd, l, rad, lev + 1, grav, n); mixc = np.clip(R2 / .05, 0, 1)[:, None] if kind == "brzoza" else np.ones((n + 1, 1)) * .5
            g.tube(P2, R2, K["dark"] * (1 - mixc) + K["bark"] * mixc, [6, 4, 3][min(lev, 2)]); children(P2, R2, lev + 1, l)
    children(T, R, 0, K["h"]); return g


def hedge(L, w, h, seed):
    """Żywopłot w osi x: ciemny, nieregularny rdzeń, gęsty splot gałązek i czapy śniegu."""
    r = np.random.default_rng(seed); g = Geo(); nx = max(8, int(L / .12)); xs = np.linspace(-.05, L + .05, nx); nz = lambda k: np.interp(xs, np.linspace(0, L, max(3, int(L * k))), r.normal(0, 1, max(3, int(L * k))))
    top = h * (1 + .07 * nz(1.2) + .05 * nz(4)); env = np.clip(np.minimum(xs + .05, L + .05 - xs) / .40, 0, 1) ** .5
    th = np.linspace(0, math.pi, 13); R = r.normal(1, .10, (nx, 13)); P = np.stack([np.repeat(xs[:, None], 13, 1) + r.normal(0, .025, (nx, 13)), np.cos(th) * np.abs(np.cos(th)) ** -.35 * w * .33 * R * env[:, None], (np.abs(np.sin(th)) ** .5) * (top * .80 * env)[:, None] * (.95 + .05 * R)], -1); P[:, 6, 1] = 0
    N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)); N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9; N *= np.sign(N[:, 6, 2].mean()); i = np.arange(nx * 13).reshape(nx, 13); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel()
    g.add(P.reshape(-1, 3), N.reshape(-1, 3), lin(46, 37, 27) * r.uniform(.4, 1.4, (nx * 13, 1)), np.r_[np.c_[a, b, c], np.c_[a, c, d]], 0)
    for _ in range(int(L * 260)):
        x = r.uniform(0, L); t = r.uniform(.05, math.pi - .05); H = np.interp(x, xs, top); e = np.interp(x, xs, env); p = np.array([x, math.cos(t) * w * .28 * e, math.sin(t) ** .6 * H * .72 * e]); d = np.array([r.normal(0, .45), math.cos(t) * r.uniform(.4, 1), .35 + math.sin(t) * r.uniform(.3, 1)]); d /= np.linalg.norm(d); l = r.uniform(.12, .30)
        g.tube([p, p + d * l * .5, p + d * l + r.normal(0, .03, 3)], [.006, .0045, .003], lin(66, 50, 34) * r.uniform(.45, 1.2), 3)
    g = snowy(g, .55, seed)
    for _ in range(int(L * 16)):
        x = r.uniform(.1, L - .1); y = r.normal(0, w * .17); q = r.uniform(.06, .19); z = np.interp(x, xs, top) * .86 - abs(y) * .35; a = r.uniform(-.5, .5); u = np.array([math.cos(a), math.sin(a) * .6, 0]); P = [np.array([x, y, z]) + u * s * q + (0, 0, k) for s, k in ((-1, -.04), (-.6, .015), (0, .03), (.6, .015), (1, -.04))]; g.tube(P, np.array([.02, .55, .7, .5, .02]) * q, SNOW, 7, squash=.5)
    return g


def grass(pts, seed, hh=.13):
    r = np.random.default_rng(seed); g = Geo(); V, N, C, F = [], [], [], []
    for (x, y, z) in pts:
        a = r.uniform(0, 6.28); l = r.uniform(.4, 1.3) * hh; b = r.uniform(.2, .9) * l; w = .0028; d = np.array([math.cos(a), math.sin(a), 0]); s = np.array([-d[1], d[0], 0]) * w; p = np.array([x, y, z - .015]); q = p + d * b * .35 + (0, 0, l * .7); e = p + d * b + (0, 0, l); k = len(V)
        V += [p - s, p + s, q - s * .8, q + s * .8, e]; n = np.cross(s, q - p); n /= np.linalg.norm(n) + 1e-9; N += [n + (0, 0, .5)] * 5; c = lin(*[(88, 80, 44), (120, 100, 62), (58, 62, 32)][r.integers(0, 3)]); C += [c * .5, c * .5, c, c, c * 1.1]; F += [(k, k + 1, k + 3), (k, k + 3, k + 2), (k + 2, k + 3, k + 4)]
    N = np.array(N); g.add(V, N / np.linalg.norm(N, axis=1, keepdims=True), np.array(C), F, 0, .003); return g


def snowy(g, amt=1., seed=0):
    """Śnieg na górnych stronach gałęzi (im grubsza i bardziej pozioma, tym więcej)."""
    r = np.random.default_rng(seed); V, N, C, A, R, F = g.arrays(); h = Geo(); w = .75 + .25 * np.sin(V[:, 0] * 7 + V[:, 1] * 5) * np.sin(V[:, 2] * 9)
    m = np.clip(sm(N[:, 2], .15, .60) * (.35 + .65 * sm(R, .004, .014)) * w * amt, 0, 1)[:, None]; V = V + np.c_[np.zeros((len(V), 2)), m[:, 0] * np.minimum(R * .5, .014) + 0 * R]
    h.add(V, N, C * (1 - m) + SNOW * m, F, 0, R); return h
