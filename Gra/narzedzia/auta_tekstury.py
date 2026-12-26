# -*- coding: utf-8 -*-
"""Atlasy aut: python narzedzia/auta_tekstury.py [folder na podgląd]
auto_X_k.webp  kolor (na lakierze G to jasność, resztę daje kolor auta)   auto_X_m.webp  R lakier, G szyba, B połysk   auto_X_n.webp  RG nachylenie, B metal"""
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, str(Path(__file__).parent)); from auta_ksztalt import *
Q = 2; DANE = Path(__file__).parent.parent / "dane"; TAB = dict(maluch="KRB 4127", fiat125="KRC 0836", polonez="KRG 5290")   # czarne tablice, województwo krakowskie
czc = lambda px, n="arialbd.ttf": ImageFont.truetype("C:/Windows/Fonts/" + n, int(px))


class Plotno:
    """Warstwy rysowane w metrach wybranego rzutu."""
    def __init__(s, r):
        sz = (AW * Q, AH * Q); s.kol = Image.new("RGB", sz, (200, 200, 200)); s.lak = Image.new("L", sz, 255); s.szk = Image.new("L", sz, 0); s.pol = Image.new("L", sz, 205); s.met = Image.new("L", sz, 0); s.wys = Image.new("F", sz, 0.); s.r = r; s.rz = "bok"
        s.D = {k: ImageDraw.Draw(getattr(s, k)) for k in ("kol", "lak", "szk", "pol", "met", "wys")}

    def widok(s, rz):
        """Zaczyna rysowanie w innym rzucie; to, co wyszło poza poprzedni, znika."""
        N = ("kol", "lak", "szk", "pol", "met", "wys")
        if getattr(s, "kopia", None):
            for k in N: w = tuple(int(a * Q) for a in OBR[s.rz]); c = getattr(s, k).crop(w); i = s.kopia[k]; i.paste(c, w[:2]); setattr(s, k, i)
        s.rz = rz; s.kopia = {k: getattr(s, k).copy() for k in N}; s.D = {k: ImageDraw.Draw(getattr(s, k)) for k in N}

    def p(s, pts):
        o = []
        for a, b in pts: u, v = uv(s.rz, a, b, 0, False) if s.rz == "gora" else uv(s.rz, a, 0, b) if s.rz == "bok" else uv(s.rz, 0, a, b); o.append((u * AW * Q, v * AH * Q))
        return o

    def maluj(s, co, kol=None, lak=0, szk=None, pol=None, met=None, wys=None):
        for k, v in dict(kol=kol, lak=lak, szk=szk, pol=pol, met=met, wys=wys).items():
            if v is not None: co(s.D[k], v)

    def wiel(s, pts, gl=0, **k): P = s.p(zaokr(pts, gl) if gl else pts); s.maluj(lambda d, v: d.polygon(P, fill=v), **k)

    def lin(s, pts, w, zam=False, gl=0, **k):
        P = s.p(zaokr(pts, gl) if gl else pts); P = P + [P[0], P[1]] if zam or gl else P; px = max(1, round(w * S * Q)); s.maluj(lambda d, v: d.line(P, fill=v, width=px, joint="curve"), **k)

    def kol_(s, x, y, r, **k): (a, b), = s.p([(x, y)]); R = r * S * Q; s.maluj(lambda d, v: d.ellipse((a - R, b - R, a + R, b + R), fill=v), **k)

    def pierscien(s, x, y, r, w, **k): (a, b), = s.p([(x, y)]); R = r * S * Q; s.maluj(lambda d, v: d.ellipse((a - R, b - R, a + R, b + R), outline=v, width=max(1, round(w * S * Q))), **k)

    def prost(s, x, y, w, h, r=0, **k):
        (a, b), (c, e) = s.p([(x - w / 2, y + h / 2), (x + w / 2, y - h / 2)]); a, c, b, e = min(a, c), max(a, c), min(b, e), max(b, e); s.maluj(lambda d, v: d.rounded_rectangle((a, b, c, e), r * S * Q, fill=v), **k)

    def napis(s, x, y, t, h, f="arialbd.ttf", **k): (a, b), = s.p([(x, y)]); F = czc(h * S * Q * 1.38, f); s.maluj(lambda d, v: d.text((a, b), t, font=F, fill=v, anchor="mm"), **k)

    def szpara(s, pts, zam=False, gl=0, w=.0052): s.lin(pts, w + .010, zam, gl, lak=None, wys=-.0012); s.lin(pts, w, zam, gl, kol=(20, 19, 18), lak=0, pol=40, wys=-.0052)

    def szyba(s, pts, listwa=None, gl=.040):
        s.lin(pts, .046, zam=True, gl=gl, kol=(17, 17, 18), pol=70, met=0, wys=.0028)
        if listwa: s.lin(pts, .046, zam=True, gl=gl, kol=listwa, pol=215, met=230, lak=0); s.lin(pts, .031, zam=True, gl=gl, kol=(17, 17, 18), pol=70, met=0, lak=0)
        s.wiel(pts, gl=gl, kol=(9, 11, 12), szk=255, pol=250, met=0, wys=-.0035); s.lin(pts, .004, zam=True, gl=gl, kol=(6, 6, 6), szk=0, pol=60)


def krata(P, x0, x1, z0, z1, n, pion, jasne=(58, 58, 60), met=0):
    P.prost((x0 + x1) / 2, (z0 + z1) / 2, x1 - x0, z1 - z0, .008, kol=(11, 11, 12), pol=70, wys=-.010)
    for i in range(n):
        t = (i + .5) / n
        if pion: P.prost(x0 + (x1 - x0) * t, (z0 + z1) / 2, (x1 - x0) / n * .34, z1 - z0 - .01, kol=jasne, pol=150, met=met, wys=-.002)
        else: P.prost((x0 + x1) / 2, z0 + (z1 - z0) * t, x1 - x0 - .01, (z1 - z0) / n * .34, kol=jasne, pol=150, met=met, wys=-.002)


def tablica(P, y, z, t):
    P.prost(y, z, .53, .122, .012, kol=(10, 10, 10), pol=120, met=0, wys=.004); P.prost(y, z, .522, .114, .010, kol=(205, 205, 200), pol=120, wys=.005); P.prost(y, z, .512, .104, .008, kol=(12, 12, 13), pol=120, wys=.004); P.napis(y, z - .001, t, .076, "bahnschrift.ttf", kol=(214, 213, 206), pol=130, wys=.0055)


def lampa(P, y, z, w, h, k, r=.012, n=9):
    """Klosz z żebrowaniem w ramce."""
    P.prost(y, z, w + .016, h + .016, r, kol=(150, 150, 150), pol=210, met=220, wys=.004); P.prost(y, z, w, h, r, kol=k, pol=235, met=0, wys=.008)
    for i in range(n): P.prost(y - w / 2 + w * (i + .5) / n, z, w / n * .28, h * .94, kol=tuple(int(c * .72) for c in k), pol=235, met=0, wys=.006)


def rysuj(kto):
    K = AUTA[kto]; P = Plotno(np.random.default_rng(len(kto) * 7)); L = K["L"]; chrom = (176, 178, 180); czarne = (26, 26, 27)
    # ---- bok
    P.widok("bok")
    for w in K["kola"]: P.pierscien(w, K["wr"], K["luki"] + .020, .006, lak=None, wys=-.0014); P.kol_(w, K["wr"], K["luki"] - .001, kol=(9, 9, 9), pol=10, wys=-.004)
    P.wiel([(0, .10), (L, .10), (L, .30), (0, .30)] if kto != "polonez" else [(0, .10), (L, .10), (L, .345), (0, .345)], kol=(17, 17, 17), pol=45)
    for x0, x1, zd in K["drzwi"]:
        c = .035; i = K["drzwi"].index((x0, x1, zd)); wk = K["kola"][1]; okno = K["szyby"][i]; gz = max(p[1] for p in okno) + .032
        o = [(x0, zd + c), (x0 + c, zd)]
        if x1 > wk - K["luki"] - .05: r = K["luki"] + .045; th = np.linspace(np.arccos(np.clip((x1 - wk) / r, -1, 1)), np.pi - np.arcsin(np.clip((zd + .02 - K["wr"]) / r, -1, 1)), 14)[::-1]; o += [(wk + r * np.cos(t), K["wr"] + r * np.sin(t)) for t in th]
        else: o += [(x1 - c, zd), (x1, zd + c)]
        o += [(x1, .90)]
        if kto == "maluch": o += [(1.762, gz - .02), (1.725, gz), (1.325, gz - .028), (.955, .885)]
        elif i == 0: o += [(x1, gz - .02), (x1 - .03, gz), (okno[1][0] - .012, okno[1][1] + .034), (okno[0][0] - .052, .955)]
        else: o += [(okno[-2][0] + .055 if kto == "polonez" else 3.075, .965), (okno[-2][0] + .012 if kto == "fiat125" else okno[2][0] + .035, okno[2][1] + .022), (okno[1][0], gz), (x0, gz - .015)]
        P.szpara(o, zam=True)
    for i, o in enumerate(K["szyby"]): P.szyba(o, chrom if kto == "fiat125" else None)
    if kto == "fiat125":
        P.lin([(1.835, 1.33), (1.80, .955)], .020, kol=chrom, szk=0, pol=215, met=230, wys=.004); P.lin([(.10, .612), (4.16, .612)], .020, kol=(188, 190, 192), pol=228, met=245, wys=.007); P.lin([(.10, .612), (4.16, .612)], .005, kol=(24, 24, 24), pol=90, met=0, wys=.009); P.lin([(.4, .334), (3.9, .334)], .016, kol=chrom, pol=205, met=220, wys=.004); P.lin([(1.32, .944), (3.10, .944)], .012, kol=chrom, pol=220, met=235, wys=.004)
       
        P.pierscien(3.52, .795, .082, .005, kol=(24, 22, 21), pol=60, wys=-.004) if False else None; P.prost(.62, .795, .052, .024, .006, kol=(205, 98, 22), pol=235, wys=.006)
    if kto == "polonez":
        P.lin([(.06, .492), (4.21, .492)], .070, kol=(24, 24, 25), pol=95, wys=.010); P.lin([(.06, .508), (4.21, .508)], .006, kol=(44, 44, 45), pol=120, wys=.012); P.lin([(.05, .708), (4.2, .728)], .004, lak=None, wys=-.0014); P.prost(.56, .625, .062, .030, .006, kol=(205, 98, 22), pol=235, wys=.006)
        for k in range(5): P.prost(3.575 + k * .022, 1.02 - k * .010, .009, .075 - k * .006, .003, kol=(15, 15, 16), pol=60, wys=-.004)
    if kto == "maluch":
        P.lin([(.05, .664), (3.0, .676)], .005, lak=None, wys=.0018); P.prost(.44, .610, .050, .024, .006, kol=(205, 98, 22), pol=235, wys=.006)
        for k in range(7): P.prost(2.50 + k * .026, .765, .012, .085, .004, kol=(14, 14, 15), pol=60, wys=-.005)
    kr = K["kola"][1] + (.10 if kto != "maluch" else 0); zk = {"maluch": None, "fiat125": (3.60, .800), "polonez": (3.73, .815)}[kto]
    if zk: P.pierscien(*zk, .078, .005, kol=(20, 19, 18), pol=40, wys=-.005); P.kol_(zk[0] - .045, zk[1], .008, kol=(30, 30, 30), pol=120, met=120)
    for x, z in K["klamki"]: P.prost(x, z - .004, .125, .036, .010, lak=None, wys=-.0060); P.kol_(x + .092, z - .004, .0085, kol=chrom, pol=200, met=220, wys=.002)
    # ---- góra (połowa, druga to odbicie)
    P.widok("gora"); m0, m1, mw = K["maska"]
    P.szpara([(m0, 0), (m0, mw - .03), (m0 + .04, mw), (m1 - .05, mw - .010), (m1, mw - .06), (m1 - .012, 0)])
    P.szyba([(K["przednia"][0][0], -.7), K["przednia"][0], K["przednia"][1], (K["przednia"][1][0], -.7)], chrom if kto == "fiat125" else None)
    P.szyba([(K["tylna"][0][0], -.7), K["tylna"][0], K["tylna"][1], (K["tylna"][1][0], -.7)], chrom if kto == "fiat125" else None)
    if K["klapa"]: a, b, w = K["klapa"]; P.szpara([(a, 0), (a, w - .05), (a + .04, w), (b, w)])
    g0, g1 = K["przednia"][1][0] + .06, K["tylna"][0][0] - .05; P.lin([(g0, .455), (g1, .455)], .014, lak=None, wys=-.004)
    for k in range(9): P.prost(K["przednia"][0][0] - .052, .06 + k * .050, .016, .036, .004, kol=(14, 14, 14), pol=50, wys=-.004)
    if kto == "maluch":
        for k in range(8): P.prost(2.735 + k * .0, .05 + k * .052, .070, .020, .004, kol=(14, 14, 14), pol=50, wys=-.005)
    # ---- przód
    P.widok("przod")
    if kto == "maluch":
        P.szpara([(-.52, .70), (-.50, .672), (.50, .672), (.52, .70)]); P.lin([(-.40, .575), (.40, .575)], .016, kol=chrom, pol=225, met=240, wys=.005); P.prost(0, .575, .085, .058, .006, kol=(150, 22, 18), pol=225, wys=.009); P.napis(0, .575, "FIAT", .030, kol=(222, 222, 220), pol=225, met=160, wys=.011)
        for s in (-1, 1): P.prost(s * .490, .575, .205, .170, .030, kol=(30, 30, 31), pol=100, wys=.006); P.prost(s * .490, .575, .176, .142, .022, kol=(205, 208, 208), pol=248, met=150, wys=.012); P.prost(s * .455, .440, .200, .046, .010, kol=(206, 104, 26), pol=235, wys=.008)
        for k in range(6): P.prost(-.15 + k * .06, .330, .042, .016, .004, kol=(12, 12, 12), pol=40, wys=-.006)
        tablica(P, 0, .455, TAB[kto])
    else:
        z = .700 if kto == "fiat125" else .655; h = .165 if kto == "fiat125" else .150; sz = 1.44 if kto == "fiat125" else 1.50
        P.prost(0, z, sz + .024, h + .024, .014, kol=chrom if kto == "fiat125" else (22, 22, 23), pol=220 if kto == "fiat125" else 90, met=235 if kto == "fiat125" else 0, wys=.004)
        krata(P, -sz / 2, sz / 2, z - h / 2, z + h / 2, 7 if kto == "fiat125" else 6, False, (150, 152, 154) if kto == "fiat125" else (40, 40, 41), 200 if kto == "fiat125" else 0)
        if kto == "fiat125": P.prost(0, z, .115, .050, .006, kol=(24, 24, 26), pol=220, wys=.006); P.napis(0, z, "FSO", .032, kol=(215, 215, 214), pol=225, met=200, wys=.009)
        else: P.prost(0, z, .070, .070, .030, kol=(150, 24, 20), pol=220, wys=.006); P.napis(0, z, "FSO", .022, kol=(215, 215, 214), pol=225, met=200, wys=.009)
        for s in (-1, 1):
            for y in (.625, .440): P.kol_(s * y, z, .086, kol=(36, 36, 38), pol=110, wys=.002); P.pierscien(s * y, z, .080, .009, kol=chrom, pol=228, met=240, wys=.009); P.kol_(s * y, z, .070, kol=(200, 204, 205), pol=250, met=150, wys=.012)
            P.prost(s * .60, .555 if kto == "fiat125" else .530, .165, .048, .010, kol=(206, 104, 26), pol=235, wys=.008)
        P.prost(0, .355, 1.0, .06, .01, kol=(14, 14, 14), pol=40, wys=-.006); tablica(P, 0, .335 if kto == "fiat125" else .345, TAB[kto])
    # ---- tył
    P.widok("tyl"); cz, po, bi = (150, 14, 10), (205, 100, 24), (196, 196, 190)
    if kto == "maluch":
        P.szpara([(-.46, .80), (-.46, .46), (.46, .46), (.46, .80)])
        for k in range(5): P.prost(0, .765 - k * .023, .62, .010, .003, kol=(13, 13, 14), pol=50, wys=-.006)
        for s in (-1, 1): lampa(P, s * .555, .655, .092, .070, po, n=6); lampa(P, s * .555, .585, .092, .070, cz, n=6); lampa(P, s * .555, .523, .092, .040, bi, n=6)
        tablica(P, 0, .585, TAB[kto]); P.napis(-.31, .500, "126p", .030, "ariali.ttf", kol=(190, 192, 194), pol=230, met=245, wys=.004); P.prost(.0, .660, .16, .030, .008, kol=(24, 24, 24), pol=110, wys=.012)
    else:
        z = .745 if kto == "fiat125" else .770; h = .125 if kto == "fiat125" else .150
        if kto == "polonez": P.prost(0, z, 1.50, h + .030, .014, kol=(24, 24, 25), pol=100, wys=.003)
        else: P.lin([(-.70, z - h / 2 - .022), (.70, z - h / 2 - .022)], .012, kol=chrom, pol=220, met=235, wys=.004); P.szpara([(-.52, .92), (-.50, z - h / 2 - .045), (.50, z - h / 2 - .045), (.52, .92)])
        for s in (-1, 1): lampa(P, s * .690, z, .105, h, po, n=6); lampa(P, s * .575, z, .115, h, cz, n=7); lampa(P, s * .485, z, .055, h, bi, n=4)
        tablica(P, 0, z - .006, TAB[kto]); P.napis(-.345 if kto == "fiat125" else -.34, z + (.085 if kto == "fiat125" else .118), "FSO 1500" if kto == "fiat125" else "POLONEZ", .028, kol=(190, 192, 194), pol=230, met=245, wys=.004)
    P.widok("bok"); return zlozenie(P, K)


def szum(r, w, h, o):
    a = np.zeros((h, w), np.float32); s = 0
    for k in range(6): n = o * 2 ** k; g = r.random((max(2, h * n // w + 2), n + 2)).astype(np.float32); a += np.asarray(Image.fromarray(g).resize((w, h), Image.BICUBIC)) * .55 ** k; s += .55 ** k
    return a / s


def zlozenie(P, K):
    sc = lambda i: np.asarray(i.resize((AW, AH), Image.BOX), np.float32); kol = np.stack([sc(c) for c in P.kol.split()], 2); lak, szk, pol, met = (sc(getattr(P, k)) / 255 for k in ("lak", "szk", "pol", "met")); wys = np.asarray(P.wys, np.float32).reshape(AH, Q, AW, Q).mean((1, 3)); r = P.r
    # przecieranie krawędzi: lekki ambient ze szczelin
    bl = np.asarray(Image.fromarray(wys).filter(ImageFilter.GaussianBlur(4))) if False else wys; n1, n2, n3 = szum(r, AW, AH, 6), szum(r, AW, AH, 26), szum(r, AW, AH, 90)
    v = np.arange(AH)[:, None] + .5; u = np.arange(AW)[None] + .5; zb = 1.47 - (v - 8) / S; bok = (v < 8 + 611); fr = v > 1058; zf = 1.06 - (v - 1064) / S; z = np.where(bok, zb, np.where(fr, zf, 1.)); xb = (u - 8) / S - .02
    J = 1 + (n1 - .5) * .10 + (n2 - .5) * .05                                                               # nierówno wyblakły lakier
    # rdza: progi, ranty błotników, dół drzwi
    kr = np.zeros((AH, AW), np.float32)
    if True:
        for w in K["kola"]: ro = np.hypot(xb - w, zb - K["wr"]); kr = np.maximum(kr, bok * np.exp(-np.abs(ro - K["luki"] - .012) / .016) * (.75 + .25 * np.sign(xb - w)))
        kr = np.maximum(kr, bok * np.exp(-np.abs(zb - .345) / .022) * .9); kr = np.maximum(kr, fr * np.exp(-np.abs(zf - .33) / .03) * .6)
    rdza = np.clip((kr * 1.05 + (n2 - .5) * 1.7 + (n3 - .5) * .9 - .80) * 5, 0, 1) * (lak > .5); babel = np.clip((kr * 1.05 + (n2 - .5) * 1.7 + (n3 - .5) * .9 - .62) * 4, 0, 1) * (lak > .5)
    rk = np.stack([np.full_like(n3, 96), np.full_like(n3, 48), np.full_like(n3, 24)], 2) * (.55 + .9 * n3[..., None]); kol = np.where(lak[..., None] > .5, 200 * J[..., None], kol); kol = kol * (1 - rdza[..., None]) + rk * rdza[..., None]; lak = lak * (1 - rdza); pol = pol * (1 - .85 * rdza) * (1 - .25 * babel); wys = wys + babel * .0012 * (n3 + .4)
    # rysy i odpryski
    im = Image.new("L", (AW, AH), 0); d = ImageDraw.Draw(im)
    for _ in range(70): a, b, l, k = r.random() * AW, r.random() * AH, 6 + r.random() ** 3 * 90, r.normal(0, .12); d.line([(a, b), (a + l, b + l * k)], fill=int(40 + r.random() * 110), width=1)
    rys = np.asarray(im, np.float32) / 255 * (lak > .5); kol = kol * (1 - .25 * rys[..., None]); pol = pol * (1 - .35 * rys)
    odp = (r.random((AH, AW)) > .99985).astype(np.float32); odp = np.asarray(Image.fromarray(odp).filter(ImageFilter.MaxFilter(3))) * (lak > .5) * (z < .75); kol = kol * (1 - .6 * odp[..., None]); pol = pol * (1 - .5 * odp)
    gy, gx = np.gradient(wys * S); nx, ny = np.clip(-gx * .5, -1, 1), np.clip(gy * .5, -1, 1); b = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8)
    return np.clip(kol, 0, 255).astype(np.uint8), np.stack([b(lak), b(szk), b(pol)], 2), np.stack([b(nx * .5 + .5), b(ny * .5 + .5), b(met)], 2)


if __name__ == "__main__":
    for kto in AUTA:
        for n, a in zip("kmn", rysuj(kto)):
            i = Image.fromarray(a); i.save(DANE / f"auto_{kto}_{n}.webp", quality=90, method=6, lossless=n != "k")
            if len(sys.argv) > 1: i.save(Path(sys.argv[1]) / f"{kto}_{n}.png")
        print(kto, [round((DANE / f"auto_{kto}_{n}.webp").stat().st_size / 1e3) for n in "kmn"], "kB")
