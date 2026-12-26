# -*- coding: utf-8 -*-
"""Wymiary i kształt trzech aut z parkingu (metry; x: przód -> tył, y: w bok, z: w górę). Tylko numpy."""
import numpy as np

AUTA = {
    "maluch": dict(
        L=3.054, dol=[(.10, .27), (.03, .33), (.0, .44), (.0, .56), (.025, .665), (.09, .705), (.35, .752), (.70, .805), (.90, .835), (1.4, .85), (2.3, .85), (2.70, .835), (2.88, .775), (2.985, .66), (3.04, .52), (3.05, .40), (3.01, .30), (2.92, .25), (.25, .23)],
        gora=[(.80, .79), (.88, .855), (1.27, 1.245), (1.40, 1.305), (1.70, 1.335), (2.02, 1.318), (2.20, 1.262), (2.60, .885), (2.68, .79)],
        hw=[(0, .600), (.10, .645), (.5, .674), (1.5, .682), (2.5, .676), (2.9, .652), (3.06, .605)], cz=[(.20, -.060), (.34, -.014), (.52, 0), (.655, .004), (.67, -.002), (.76, -.018), (.86, -.050)],
        gw=[(.80, .632), (1.32, .492)], r=(.050, .070), kr=(.050, .042), luk=(.045, .10), kola=(.575, 2.415), wr=.262, luki=.312, rozstaw=.558, szer=.138,
        szyby=[[(1.005, .875), (1.335, 1.222), (1.725, 1.252), (1.725, .875)], [(1.80, .875), (1.80, 1.252), (2.10, 1.222), (2.365, .955), (2.335, .875)]], przednia=[(.905, .560), (1.265, .470)], tylna=[(2.225, .440), (2.580, .535)],
        drzwi=[(.935, 1.762, .305)], klamki=[(1.655, .775)], maska=(.075, .845, .565), klapa=None),
    "fiat125": dict(
        L=4.226, dol=[(.14, .29), (.05, .36), (.012, .46), (.0, .62), (.018, .765), (.07, .815), (.5, .866), (1.05, .908), (1.32, .925), (1.9, .934), (3.0, .934), (3.4, .928), (3.75, .916), (4.10, .890), (4.185, .850), (4.222, .74), (4.222, .52), (4.17, .37), (4.05, .29), (.3, .24)],
        gora=[(1.24, .88), (1.32, .945), (1.70, 1.345), (1.83, 1.402), (2.25, 1.438), (2.70, 1.420), (2.92, 1.360), (3.335, .955), (3.43, .87)],
        hw=[(0, .752), (.12, .778), (.6, .797), (2.1, .807), (3.6, .796), (4.1, .778), (4.23, .752)], cz=[(.20, -.070), (.36, -.014), (.52, 0), (.735, .002), (.75, -.006), (.84, -.020), (.94, -.050)],
        gw=[(.88, .752), (1.42, .592)], r=(.028, .060), kr=(.034, .034), luk=(.030, .10), kola=(.800, 3.305), wr=.300, luki=.352, rozstaw=.652, szer=.165,
        szyby=[[(1.480, .960), (1.835, 1.322), (2.270, 1.358), (2.270, .960)], [(2.355, .960), (2.355, 1.358), (2.700, 1.332), (2.800, 1.262), (3.030, .960)]], przednia=[(1.345, .665), (1.700, .575)], tylna=[(2.945, .550), (3.320, .655)],
        drzwi=[(1.405, 2.312, .335), (2.312, 3.135, .335)], klamki=[(2.200, .862), (3.010, .862)], maska=(.075, 1.285, .690), klapa=(3.400, 4.165, .640)),
    "polonez": dict(
        L=4.272, dol=[(.14, .27), (.05, .34), (.015, .46), (.0, .60), (.022, .705), (.075, .755), (.5, .822), (1.0, .880), (1.30, .908), (1.9, .932), (3.0, .950), (3.6, .960), (4.02, .958), (4.20, .935), (4.258, .890), (4.270, .78), (4.248, .56), (4.20, .37), (4.06, .28), (.3, .24)],
        gora=[(1.20, .85), (1.30, .930), (1.79, 1.308), (1.93, 1.358), (2.32, 1.385), (2.80, 1.372), (3.12, 1.325), (3.27, 1.272), (3.93, .990), (4.08, .89)],
        hw=[(0, .742), (.12, .782), (.6, .808), (2.1, .822), (3.6, .812), (4.1, .792), (4.28, .758)], cz=[(.20, -.060), (.36, -.012), (.52, 0), (.70, .003), (.715, -.004), (.84, -.020), (.96, -.052)],
        gw=[(.90, .765), (1.38, .572)], r=(.026, .055), kr=(.030, .030), luk=(.040, .10), kola=(.825, 3.334), wr=.305, luki=.358, rozstaw=.660, szer=.170,
        szyby=[[(1.545, .965), (1.935, 1.285), (2.330, 1.322), (2.330, .968)], [(2.415, .970), (2.415, 1.322), (2.850, 1.302), (3.000, .978)], [(3.080, .982), (2.945, 1.290), (3.090, 1.268), (3.500, 1.060), (3.470, .990)]], przednia=[(1.330, .672), (1.790, .560)], tylna=[(3.300, .535), (3.905, .640)],
        drzwi=[(1.420, 2.372, .335), (2.372, 3.120, .335)], klamki=[(2.245, .868), (3.000, .882)], maska=(.080, 1.270, .690), klapa=(3.240, 4.215, .665)),
}


def chaikin(p, n=3):
    p = np.asarray(p, float)
    for _ in range(n): q = np.roll(p, -1, 0); p = np.stack([p * .78 + q * .22, p * .22 + q * .78], 1).reshape(-1, 2)
    return p


def zaokr(p, r=.045, n=6):
    """Wielokąt z zaokrąglonymi narożnikami o stałym promieniu."""
    p = np.asarray(p, float); o = []
    for i in range(len(p)):
        a, b, c = p[i - 1], p[i], p[(i + 1) % len(p)]; u, w = a - b, c - b; lu, lw = np.linalg.norm(u), np.linalg.norm(w); k = min(r, lu * .46, lw * .46); q0, q1 = b + u / lu * k, b + w / lw * k
        for t in np.linspace(0, 1, n): o.append((1 - t) ** 2 * q0 + 2 * t * (1 - t) * b + t * t * q1)
    return np.array(o)


def wielokat(P, X, Z):
    """Odległość ze znakiem od wielokąta (ujemna w środku)."""
    d = np.full(X.shape, 1e9); s = np.ones(X.shape); n = len(P)
    for i in range(n):
        ax, az = P[i]; bx, bz = P[(i + 1) % n]; ex, ez = bx - ax, bz - az; wx, wz = X - ax, Z - az; t = np.clip((wx * ex + wz * ez) / (ex * ex + ez * ez + 1e-12), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wz - ez * t) ** 2); c = ((az > Z) != (bz > Z)) & (X < (bx - ax) * (Z - az) / (bz - az + 1e-12) + ax); s = np.where(c, -s, s)
    return s * np.sqrt(d)


def gladko(x, pts):
    """Interpolacja z zaokrąglonymi węzłami."""
    p = np.array(pts, float); f = np.interp(np.linspace(p[0, 0], p[-1, 0], 400), p[:, 0], p[:, 1]); k = np.hanning(25); k /= k.sum(); g = np.convolve(np.pad(f, 12, mode="edge"), k, "valid"); return np.interp(x, np.linspace(p[0, 0], p[-1, 0], 400), g)


rmax = lambda a, b, r: np.minimum(-r, np.maximum(a, b)) + np.sqrt(np.maximum(a + r, 0) ** 2 + np.maximum(b + r, 0) ** 2)
rmin = lambda a, b, r: -rmax(-a, -b, r)


class Karoseria:
    X0, Z0, ST = -.4, -.1, .005

    def __init__(s, kto):
        s.K = K = AUTA[kto]; gx = np.arange(s.X0, K["L"] + .4, s.ST); gz = np.arange(s.Z0, 1.9, s.ST); X, Z = np.meshgrid(gx, gz, indexing="ij"); s.gd = wielokat(zaokr(K["dol"], .09), X, Z); s.gg = wielokat(zaokr(K["gora"], .16), X, Z)

    def _b(s, G, x, z):
        u = np.clip((x - s.X0) / s.ST, 0, G.shape[0] - 1.001); v = np.clip((z - s.Z0) / s.ST, 0, G.shape[1] - 1.001); i = u.astype(int); j = v.astype(int); u = u - i; v = v - j
        return (G[i, j] * (1 - u) + G[i + 1, j] * u) * (1 - v) + (G[i, j + 1] * (1 - u) + G[i + 1, j + 1] * u) * v

    def sdf(s, x, y, z, luki=True):
        K = s.K; L = K["L"]; ay = np.abs(y); xm = np.clip((x - L * .5) / (L * .5), -1, 1); ky = ay * ay
        # łuk w planie: przód i tył są wygięte, szyby mocniej
        x1 = x + K["luk"][0] * ky * np.sign(xm) * np.minimum(1, np.abs(xm) * 1.6) * 2.2; x2 = x + K["luk"][1] * ky * np.clip(xm * 3, -1, 1) * 1.7
        hw = gladko(x, K["hw"]) + gladko(z, K["cz"])
        for w in K["kola"]: ro = np.hypot(x - w, z - K["wr"]); hw = hw + .011 * np.exp(-((ro - K["luki"] - .012) / .026) ** 2) * (z > .15)
        a = rmax(s._b(s.gd, x1, z + K["kr"][0] * ky * 1.4), ay - hw, K["r"][0]); gw = K["gw"]; g = rmax(s._b(s.gg, x2, z + K["kr"][1] * ky * 2.2), (ay - (gw[0][1] + (gw[1][1] - gw[0][1]) * (z - gw[0][0]) / (gw[1][0] - gw[0][0]) + .012 * np.sin(np.clip((z - gw[0][0]) / .5, 0, 1) * np.pi))) * .95, K["r"][1])
        d = rmin(a, g, .014)
        if luki:
            for w in K["kola"]: d = rmax(d, -np.maximum(np.hypot(x - w, z - K["wr"]) - K["luki"], (gladko(x, K["hw"]) - .235) - ay), .006)
        return d

    def normalna(s, P, h=.004):
        x, y, z = P.T; N = np.stack([s.sdf(x + h, y, z) - s.sdf(x - h, y, z), s.sdf(x, y + h, z) - s.sdf(x, y - h, z), s.sdf(x, y, z + h) - s.sdf(x, y, z - h)], 1); return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9)

    def wierzch(s, x, y):
        """Wysokość dachu/maski nad punktem (x, y)."""
        lo = np.full(x.shape, .45); hi = np.full(x.shape, 1.6); zz = np.linspace(1.6, .45, 116); z = np.full(x.shape, .45); got = np.zeros(x.shape, bool)
        for a in zz: d = s.sdf(x, y, np.full(x.shape, a), False); n = (d < 0) & ~got; z[n] = a; got |= n
        lo, hi = z.copy(), z + .0101
        for _ in range(9): m = (lo + hi) / 2; c = s.sdf(x, y, m, False) < 0; lo = np.where(c, m, lo); hi = np.where(c, hi, m)
        return np.where(got, (lo + hi) / 2, np.nan)


# ---- atlas: rzuty na karoserię; piksele na metr i położenie rzutu w obrazie
S, AW, AH = 470, 2048, 1536
RZ = dict(bok=(8, 8, .17, 1.47), gora=(8, 8 + 611 + 12, 0, .87), przod=(8, 1064, .22, 1.06), tyl=(1032, 1064, .22, 1.06))   # x0, y0 w pikselach oraz zakres drugiej osi


OBR = dict(bok=(0, 0, AW, 625), gora=(0, 625, AW, 1052), przod=(0, 1052, 1020, AH), tyl=(1020, 1052, AW, AH))


def uv(rz, x, y, z, zloz=True):
    x0, y0, a, b = RZ[rz]
    if rz == "bok": u, v = x0 + (x + .02) * S, y0 + (b - z) * S
    elif rz == "gora": u, v = x0 + (x + .02) * S, y0 + ((np.abs(y) if zloz else y) - a) * S
    elif rz == "przod": u, v = x0 + (.88 - y) * S, y0 + (b - z) * S
    else: u, v = x0 + (y + .88) * S, y0 + (b - z) * S
    return u / AW, v / AH
