# Jabłuszko: czerwony plastikowy ślizg z lat 90. Uruchamianie:
#   blender -b --factory-startup --python buduj_jabluszko.py -- [podglad] [gora] [dol] [noc]
# Układ: x w bok, y w stronę uchwytu, z w górę, metry. Blacha plastiku to pole wysokości z(x, y) o grubości GR.
import bpy, sys, math, os, numpy as np
from mathutils import Vector, Matrix, geometry
TU = os.path.dirname(os.path.abspath(__file__)); ARG = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
POD = 'podglad' in ARG; CO = [a for a in ARG if a in ('gora', 'dol', 'noc')] or ['gora', 'dol', 'noc']
R = np.random.default_rng(1990); GR = .0030; ZAOK = .0048; RANT = .0058
# ---------------------------------------------------------------- kształt
def sel(x, y, a, b, n): return (((np.abs(x) / a) ** n + (np.abs(y) / b) ** n) ** (1 / n) - 1) * min(a, b)
def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def gl(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def F(x, y):                                                      # < 0 wewnątrz obrysu
    c = sel(x, y - .010 * np.exp(-((np.abs(x) - .09) / .06) ** 2) * (y > 0), .216, .179, 2.45)
    s = np.maximum(np.abs(x) - .0400, np.abs(y - .19) - .09)
    u = sel(x, y - .296 + 1.5 * x * x, .079, .044, 2.5)
    return smin(smin(c, s, .058), u, .040)
def H(x, y): return sel(x, y - .298 + 1.5 * x * x, .054, .0155, 3.2)      # < 0 w otworze uchwytu
def grad(f, x, y, e=1e-5): return (f(x + e, y) - f(x - e, y)) / (2 * e), (f(x, y + e) - f(x, y - e)) / (2 * e)
def obrys(f, x, y, krok):                                         # obejście poziomicy zerowej
    P = []; x0 = y0 = None
    for i in range(9000):
        for _ in range(4):
            gx, gy = grad(f, x, y); g = gx * gx + gy * gy; v = f(x, y); x -= v * gx / g; y -= v * gy / g
        if x0 is None: x0, y0 = x, y
        elif i > 20 and math.hypot(x - x0, y - y0) < krok * .75: break
        P.append((x, y)); gx, gy = grad(f, x, y); g = math.hypot(gx, gy); x += -gy / g * krok; y += gx / g * krok
    P = np.array(P); d = np.r_[0, np.cumsum(np.hypot(*np.diff(np.r_[P, P[:1]], axis=0).T))]; n = int(round(d[-1] / krok)); t = np.linspace(0, d[-1], n, endpoint=False); Q = np.r_[P, P[:1]]
    return np.c_[np.interp(t, d, Q[:, 0]), np.interp(t, d, Q[:, 1])]
K = .0024 if POD else .0013
OB, OT = obrys(F, .216, .0, K), obrys(H, .054, .29, K)
def odl(x, y, P):                                                 # odległość od łamanej
    p = np.c_[np.ravel(x), np.ravel(y)]; o = np.empty(len(p)); A = P; B = np.roll(P, -1, 0) - P; L = (B ** 2).sum(1)
    for i in range(0, len(p), 4000):
        q = p[i:i + 4000, None] - A[None]; t = np.clip((q * B).sum(2) / L, 0, 1); o[i:i + 4000] = np.sqrt((((q - t[..., None] * B)) ** 2).sum(2).min(1))
    return o.reshape(np.shape(x))
def misa(x, y):                                                   # głębokość 0..1: dwa zagłębienia połączone garbem
    p = lambda s: gl(-.001, .056, -sel(x - s * .0790, y + .003, .120, .158, 2.3)); a, b = p(1), p(-1); m = 1 - (1 - a) * (1 - b)
    return m * (1 - .22 * np.exp(-(x / .030) ** 2))
def zebro(x, y): q = np.maximum(np.abs(np.abs(x) - .082), 0); return (1 - gl(.0, .0080, q)) * (1 - gl(.080, .098, np.abs(y + .004)))
def Z0(x, y):                                                     # bez zaokrąglenia krawędzi
    return -.036 * misa(x, y) + .0050 * zebro(x, y) + .9 * np.maximum(0, y - .16) ** 2 + .0016 * np.sin(x * 9 + .7) * np.sin(y * 7)
def szyja(y): return gl(.155, .21, y)
def wal(x, y, d): return (.0010 + .0016 * szyja(y)) * np.exp(-((d - .0050) / .0021) ** 2)   # wałek przy krawędzi
def okr(d, r): return r * (1 - np.sqrt(np.clip(1 - (np.clip(ZAOK - d, 0, r) / r) ** 2, 0, 1)))
def zg(x, y, d): return Z0(x, y) + wal(x, y, d) - okr(d, ZAOK)
def zd(x, y, d):
    gx, gy = grad(Z0, x, y, 2e-4); return Z0(x, y) + .6 * wal(x, y, d) - GR * np.sqrt(1 + gx * gx + gy * gy) - okr(d, ZAOK - .0024)
# ---------------------------------------------------------------- siatka
def norm_obr(P, s): t = np.roll(P, -1, 0) - np.roll(P, 1, 0); t /= np.hypot(*t.T)[:, None]; return np.c_[-t[:, 1], t[:, 0]] * s
def strona(P, f): n = norm_obr(P, 1); return n if f(*(P + n * .002).T).mean() * (1 if f is F else -1) < 0 else -n       # do środka plastiku
NO, NT = strona(OB, F), strona(OT, H)
WC = ZAOK * (1 - np.cos(np.linspace(0, math.pi / 2, 7)))[0:]; WC = np.r_[WC[:-1], .0024, .0056, .0068, .0082, .0096]; WC = np.unique(np.round(WC, 6)); iW = int(np.argmin(np.abs(WC - .0024)))
pier = lambda P, N: [P + N * w for w in WC]
RO, RT = pier(OB, NO), pier(OT, NT)
g = np.arange(-.23, .33, K); X, Y = np.meshgrid(g + K / 2, g); X = X + (np.arange(len(g)) % 2)[:, None] * K / 2; X, Y = X.ravel(), Y.ravel(); m = (F(X, Y) < -.004) & (H(X, Y) > .004); X, Y = X[m], Y[m]
dO, dT = odl(X, Y, OB), odl(X, Y, OT); m = np.minimum(dO, dT) > WC[-1] + K * .75; W2 = np.c_[X, Y][m]
P2 = np.vstack(RO + RT + [W2]); D2 = np.r_[np.repeat(WC, len(OB)), np.repeat(WC, len(OT)), np.minimum(dO, dT)[m]]; nO, nT, nW = len(OB), len(OT), len(WC)
kon = [];                                                         # wymuszone krawędzie pierścieni
for j in range(nW):
    for n, b in ((nO, j * nO), (nT, nW * nO + j * nT)): kon += [(b + i, b + (i + 1) % n) for i in range(n)]
v, e, f, ov, oe, of = geometry.delaunay_2d_cdt([Vector(p) for p in P2], kon, [], 0, 1e-9, True); v = np.array([tuple(p) for p in v]); f = np.array(f)
naj = np.array([o[0] if o else -1 for o in ov]); assert (naj >= 0).all() and len(v) == len(P2); f = naj[f]; c = P2[f].mean(1); p1 = np.r_[np.repeat(np.arange(nW), nO), np.repeat(np.arange(nW), nT) + 100, np.full(len(W2), 999)]; f = f[~((p1[f] == 0).all(1) | (p1[f] == 100).all(1))]
a = P2[f]; zn = np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]); f[zn < 0] = f[zn < 0][:, ::-1]
x, y = P2.T; n = len(P2); VG = np.c_[P2, zg(x, y, D2)]; VD = np.c_[P2, zd(x, y, D2)]
pw = np.r_[np.repeat(np.arange(nW), nO), np.repeat(np.arange(nW), nT), np.full(len(W2), 99)]; fd = f[(pw[f] >= iW).all(1)][:, ::-1] + n
U = [P2, P2]; V = [VG, VD]; Fc = [tuple(q) for q in f] + [tuple(q) for q in fd]; ile = 2 * n; MI = [0] * len(f) + [1] * len(fd)
for nr, N, baz, s in ((nO, NO, 0, 1), (nT, NT, nW * nO, -1)):       # rant w dół, dolna krawędź i powrót pod spód
    p = P2[baz:baz + nr]; z = VG[baz:baz + nr, 2]; gl_ = np.where(szyja(p[:, 1]) > .5, .85, 1) * (RANT if s > 0 else RANT * .8); pr = [np.arange(baz, baz + nr)]
    fala = .00015 * np.sin(np.arange(nr) * .9) * R.random(nr)
    for q, w in ((.45, -.0002), (.88, 0), (1, .0006), (1, .0020)): V.append(np.c_[p + N * w, z - gl_ * q + fala * q]); U.append(p - N * (RANT * q + .001)); pr.append(np.arange(ile, ile + nr)); ile += nr
    pr.append(np.arange(baz + iW * nr, baz + (iW + 1) * nr) + n)
    for a, b in zip(pr[:-1], pr[1:]):
        for i in range(nr):
            j = (i + 1) % nr; q = (a[i], b[i], b[j], a[j]); Fc.append(q); MI.append(0)
V = np.vstack(V); U = np.vstack(U)
def siatka(n, V, F, mi=None, gl=True, uv=None):
    me = bpy.data.meshes.new(n); me.from_pydata([tuple(p) for p in V], [], [tuple(int(i) for i in q) for q in F]); me.validate(); 
    if mi is not None and len(mi) == len(me.polygons): me.polygons.foreach_set('material_index', mi)
    li = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', li); q = (np.array(V)[:, :2] if uv is None else uv)[li]; me.uv_layers.new(name='uv').data.foreach_set('uv', np.c_[(q[:, 0] + .3) / .6, (q[:, 1] + .22) / .6].astype(np.float32).ravel())
    me.polygons.foreach_set('use_smooth', [gl] * len(me.polygons)); o = bpy.data.objects.new(n, me); bpy.context.scene.collection.objects.link(o); return o
bpy.ops.wm.read_factory_settings(use_empty=True)
import bmesh
J = siatka('jabluszko', V, Fc, MI, uv=U); used = np.zeros(len(V), bool); used[np.concatenate([np.array(q) for q in Fc])] = 1
bm = bmesh.new(); bm.from_mesh(J.data); bmesh.ops.delete(bm, geom=[q for q in bm.verts if not q.link_faces], context='VERTS'); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); print('siatka', len(bm.verts), 'otwarte krawedzie', sum(1 for q in bm.edges if len(q.link_faces) != 2)); bm.to_mesh(J.data); bm.free()
# pęknięcia rantu: postrzępione kliny wycięte od krawędzi
def klin(px, py, kx, ky, dl, sz, zi):
    k = np.array([kx, ky]) / math.hypot(kx, ky); p = np.array([-k[1], k[0]]); t = np.linspace(0, 1, 12); r = np.random.default_rng(zi); os_ = np.cumsum(r.normal(0, .0011, 12)); w = sz * (1 - t) ** .7 + .00012
    A = [np.array([px, py]) + k * (dl * u - .006) + p * (o + s) for u, o, s in zip(t, os_, w / 2)]; B = [np.array([px, py]) + k * (dl * u - .006) + p * (o - s) for u, o, s in zip(t, os_, w / 2)]
    V = [(*q, z) for z in (-.05, .02) for q in A + B[::-1]]; m = 24; return V, [tuple(range(m))[::-1], tuple(range(m, 2 * m))] + [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)]
xr = lambda y0, s: OB[np.argmin(np.abs(OB[:, 1] - y0) + 9 * (OB[:, 0] * s < 0))]
for (px, py), k, dl, sz, zi in ((xr(-.012, -1), (1, .10), .036, .0036, 3), (xr(.030, 1), (-1, -.16), .040, .0040, 5), ((-.045, OB[np.argmin(np.hypot(OB[:, 0] + .045, OB[:, 1] + .185))][1]), (.5, 1), .017, .0020, 8)):
    o = siatka('klin', *klin(px, py, *k, dl, sz, zi), gl=False); bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free(); b = J.modifiers.new('p', 'BOOLEAN'); b.object = o; b.operation = 'DIFFERENCE'; b.solver = 'EXACT'
    bpy.context.view_layer.objects.active = J; bpy.ops.object.modifier_apply(modifier='p'); bpy.data.objects.remove(o)
print('po pekniciach', len(J.data.vertices))
# żebra pod szyjką: trzy podłużne i poprzeczne żeberka
def deska(p, q, wys, gr, n=26):
    p, q = np.array(p), np.array(q); k = (q - p) / np.hypot(*(q - p)); s = np.array([-k[1], k[0]]) * gr / 2; V = []; F = []
    for i, t in enumerate(np.linspace(0, 1, n)):
        c = p + (q - p) * t; d = odl(np.array([c[0]]), np.array([c[1]]), OB); zz = float(zd(np.array([c[0]]), np.array([c[1]]), np.maximum(d, .007))[0])
        for a, b in ((-1, .0012), (-1, -wys + .0007), (-.55, -wys), (.55, -wys), (1, -wys + .0007), (1, .0012)): V.append((*(c + s * a), zz + b))
        if i: a = 6 * (i - 1); F += [(a + j, a + (j + 1) % 6, a + 6 + (j + 1) % 6, a + 6 + j) for j in range(6)]
    return V, F + [tuple(range(6))[::-1], tuple(range(6 * n - 6, 6 * n))]
ZE = [siatka('zebro', *deska(*d)) for d in [((s * .023, .150 + .006 * abs(s)), (s * .021, .273), .0070, .0021) for s in (-1, 0, 1)] + [((s * .022, .222), (s * .0385, .222), .0058, .0020) for s in (-1, 1)]]
# zadziory i strzępy na krawędzi
def strzepy():
    V, F = [], []; L = len(OB); mocne = [(-.02, -1), (.035, 1), (.10, 1)]
    for i in range(130 if POD else 620):
        j = int(R.integers(L)); p = OB[j]; duzy = R.random() < .014; 
        if not duzy and p[1] > .16 and R.random() < .8: continue
        no = -NO[j]; t = np.array([-no[1], no[0]]); d = R.uniform(.0022, .0042) if duzy else R.gamma(2., .00045); sz = R.uniform(.0016, .0034) if duzy else R.uniform(.00010, .00034); z0 = float(zg(np.array([p[0]]), np.array([p[1]]), np.array([.0]))[0]) - R.uniform(-.0004, .0060); kr = R.uniform(-1.2, 1.2); up = R.uniform(-.8, .9); b = len(V); m = 6
        for k in range(m + 1):
            u = k / m; c = p - no * .0006 + no * d * u * (1 - .3 * u) + t * d * kr * u * u; z = z0 + d * up * u * u; w = sz * (1 - u) ** .6 * (1 + .3 * R.normal() * duzy) / 2 + .00002
            V += [(*(c + t * w), z), (*(c - t * w), z + .0002 * duzy), (*c, z - (.0005 if duzy else sz * .6) * (1 - u) - .00002)]
            if k: a = b + 3 * (k - 1); F += [(a + q, a + (q + 1) % 3, a + 3 + (q + 1) % 3, a + 3 + q) for q in range(3)]
    return siatka('strzepy', V, F)
ST = strzepy()
# ---------------------------------------------------------------- tekstury: rzut z góry 0,6 m x 0,6 m
N = 2048 if POD else 4096; PX = .6 / N; ux = (np.arange(N) + .5) * PX - .3; uy = (np.arange(N) + .5) * PX - .22; TX, TY = np.meshgrid(ux, uy)
def szum(sk, w=2.2, zi=0):                                        # szum ułamkowy: sk = największa plama [m]
    r = np.random.default_rng(zi); M = 2048; k = np.hypot(np.fft.fftfreq(M)[:, None], np.fft.rfftfreq(M)[None]); k0 = .6 / M / sk; s = np.fft.irfft2(np.fft.rfft2(r.standard_normal((M, M))) / np.maximum(k, k0) ** (w / 1.0) * (k > k0 * .3), (M, M)); s = (s - s.mean()) / s.std(); return (np.kron(s, np.ones((N // M, N // M))) if N > M else s).astype(np.float32)
def rozmyj(a, s): k = np.fft.fftfreq(N)[:, None] ** 2 + np.fft.rfftfreq(N)[None] ** 2; return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (math.pi * s) ** 2 * k), (N, N)).astype(np.float32)
def rysy(ile, maska, dl, sila, gr=0, kat=None, roz=.5, krz=.15):    # pociągnięcia: początki losowane z maski
    p = maska.ravel().astype(np.float64); p = np.cumsum(p); i = np.searchsorted(p, R.random(ile) * p[-1]); y0, x0 = np.divmod(np.minimum(i, N * N - 1), N); L = np.minimum(R.lognormal(math.log(dl), .7, ile), .16) / PX
    a = R.uniform(0, 2 * math.pi, ile) if kat is None else (kat(x0, y0) if callable(kat) else kat) + R.normal(0, roz, ile); k = R.normal(0, krz, ile) / np.maximum(L, 1); s = R.gamma(2., .5, ile) * sila; o = np.zeros((N, N), np.float32); n = np.maximum((L * 1.4).astype(int), 2); id_ = np.repeat(np.arange(ile), n); t = (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)) / 1.4; an = a[id_] + k[id_] * t
    xx = x0[id_] + np.cos(an) * t; yy = y0[id_] + np.sin(an) * t; w = s[id_] * np.sin(np.pi * np.clip(t / L[id_], 0, 1)) ** .5 * np.where(R.random(len(t)) < .1, .3, 1); g = gr
    for dx in range(-g, g + 1):
        for dy in range(-g, g + 1):
            if dx * dx + dy * dy <= g * g + .3: u, v = (xx + dx).astype(int), (yy + dy).astype(int); q = (u >= 0) & (v >= 0) & (u < N) & (v < N); np.maximum.at(o, (v[q], u[q]), (w * (1 - .5 * math.hypot(dx, dy) / (g + 1)))[q].astype(np.float32))
    return np.minimum(o, 1.4)
FF = F(TX, TY); w0 = ((FF < .012) & (H(TX, TY) > -.010)).astype(np.float32); maly = slice(None, None, 4); kr = lambda a: np.kron(a, np.ones((4, 4)))
DK = kr(np.minimum(odl(TX[maly, maly], TY[maly, maly], OB), odl(TX[maly, maly], TY[maly, maly], OT))).astype(np.float32); ZZ = Z0(TX, TY); MI_ = misa(TX, TY).astype(np.float32); ZB = zebro(TX, TY).astype(np.float32)
wkl = np.clip((rozmyj(ZZ, .006 / PX) - ZZ) / .0022, -1, 1)          # > 0: zagłębienie oglądane z góry
s1, s2, s3 = szum(.12, 1.5, 1), szum(.03, 1.3, 2), szum(.25, 2., 3); drob = szum(.004, .7, 4); rant = np.exp(-(DK / .0075) ** 2) * (1 - .8 * szyja(TY)) * gl(-1.5, 1.4, s2 + .7 * s1)
def plama(x, y, rx, ry, k): c, s = math.cos(k), math.sin(k); a = (TX - x) * c + (TY - y) * s; b = -(TX - x) * s + (TY - y) * c; return np.exp(-((a / rx) ** 2 + (b / ry) ** 2)).astype(np.float32)
def zrob(gora):
    zi = 0 if gora else 50; W = np.zeros((N, N), np.float32); m = 1 if gora else -1
    ciag = lambda x0, y0: math.pi / 2                             # jazda: rysy wzdłuż osi uchwytu
    pol = w0 * (.25 + MI_ * .9) * np.clip(1 + .5 * s1, .15, 2)
    if gora: tar = w0 * np.clip(1.0 * ZB ** 3 * (.4 + .6 * gl(-.6, .8, s2)) + .55 * np.exp(-((TX) / .035) ** 2) * gl(-.3, 1.2, s1) * (TY < .18) * .6 + .80 * rant + .35 * gl(.7, 1.5, s2) * MI_, 0, 1.5)
    else:                                                         # spód: dwa owale starte o śnieg i asfalt oraz żebra
        ow = sum(np.exp(-((sel(TX - s * .081, TY + .004, .078, .112, 2.4) + .004) / .012) ** 2) for s in (-1, 1)); tar = w0 * np.clip(1.35 * ow * gl(-1.3, .5, s2) * (.55 + .45 * gl(-.8, .8, s1)) + 1.1 * ZB ** 2 + .70 * rant + .45 * gl(.2, 1.4, s2) * (MI_ > .8), 0, 1.6)
    q = .25 if POD else 1
    dlu = np.maximum(rysy(int(1500 * q), pol, .028, .50, 0), rysy(int(120 * q), pol, .035, .75, 1)); dlu = np.maximum(dlu, rysy(int(1300 * q), pol, .030, .42, 0, ciag, .35)); szy = rysy(int(700 * q), w0 * szyja(TY) * .8 + 1e-6, .012, .4, 0)
    wlo = np.maximum(rysy(int(52000 * q), tar ** 1.6 + 1e-6, .0042, .60, 0, ciag, .22), rysy(int(2600 * q), tar ** 2 + 1e-6, .007, .6, 0)); ziar = np.clip(tar * (.50 + .30 * drob), 0, 1) ** 1.3
    bia = np.zeros((N, N), np.float32)
    for x, y, rx, ry, k in ((.004, .108, .010, .0045, -.9), (.006, -.112, .012, .005, -.8), (-.170, -.03, .009, .004, -.5), (.170, .035, .009, .004, -.4), (-.03, -.02, .012, .005, .5)): p = plama(x, y, rx, ry, k); bia = np.maximum(bia, p * (.22 if abs(x) == .03 else .50) * (.72 + .28 * np.clip(rozmyj(R.standard_normal((N, N)).astype(np.float32), 1.2) * 2.2, -1, 1)))
    for (px, py), s in ((xr(-.012, -1), 1), (xr(.030, 1), -1)): bia = np.maximum(bia, .45 * plama(px + s * .030, py, .010, .007, s * .1) * (.8 + .2 * drob.clip(-1, 1)))
    row = np.exp(-((DK - .0125) / .0035) ** 2) * (.35 + .65 * szyja(TY)); zag = np.clip(wkl * m, 0, 1)
    br = np.clip(row * gl(-.6, 1.2, s2) * .55 + zag * gl(.1, 1.3, s1 + .6 * s2) * .55 + .30 * gl(.9, 2.2, s2 + .5 * s3) * MI_, 0, .8) * (.75 + .25 * np.clip(drob, -1, 1)) * w0
    cz = np.zeros((N, N), np.float32); lp = [(-.12, -.085, .030, .010, .2), (-.085, -.10, .016, .009, -.1), (-.16, .03, .008, .013, .4), (.135, .055, .012, .005, -.6), (.150, -.03, .015, .010, .8), (.05, -.115, .010, .007, 0), (.13, -.125, .009, .005, .6), (.19, -.06, .006, .010, 0)] if not gora else [(-.10, -.105, .022, .007, -.2), (-.14, .06, .005, .004, 0), (.11, .10, .012, .004, .3), (.10, -.09, .008, .005, .8), (-.03, -.04, .004, .003, 0), (.16, -.02, .004, .007, .4)]
    for x, y, rx, ry, k in lp: cz = np.maximum(cz, plama(x, y, rx, ry, k) * gl(.0, 1.1, s2 * .5 + .9 * drob + .45))
    cz = np.clip(cz + .55 * rysy(int(45 * q) + 6, pol, .010, .9, 1), 0, 1) * .75
    baz = np.stack([.500 + .02 * s3.clip(-2, 2), .040 + .004 * s3.clip(-2, 2), .032 + .003 * s3.clip(-2, 2)], -1).astype(np.float32); mie = lambda a, k, w: a + (np.array(k, np.float32) - a) * np.clip(w, 0, 1)[..., None]
    C = mie(baz, (.60, .13, .10), .22 * gl(-.5, 1.8, s1) * gl(.1, .5, MI_)); C = mie(C, (.74, .30, .235), np.clip(ziar * .70, 0, .55)); C = mie(C, (.80, .40, .32), np.clip(np.maximum(wlo * .30, np.maximum(dlu, szy) * .42), 0, .85)); C = mie(C, (.90, .55, .50), bia)
    C = mie(C, (.20, .135, .085), br * .62); C = mie(C, (.055, .060, .045), cz)
    ch = np.clip(.40 + .045 * s2.clip(-1.5, 1.5) * .6 + .34 * ziar + .30 * np.maximum(wlo, dlu * .7) + .30 * br + .35 * cz - .08 * bia, .18, .92); wy = np.clip(.5 - .30 * np.maximum(dlu, szy) - .16 * wlo + .05 * drob * ziar + .06 * cz + .012 * s2, 0, 1)
    nz = 'gora' if gora else 'dol'; wyn = []
    for a, b, sr in ((C, 'kolor', 1), (np.stack([wy, ch, wy], -1), 'szorstkosc', 0)):
        im = bpy.data.images.new(f'{nz}_{b}', N, N, alpha=False, float_buffer=False, is_data=not sr); a = np.clip(a, 0, 1); a = np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055) if sr else a; im.pixels.foreach_set(np.concatenate([a, np.ones((N, N, 1))], -1).astype(np.float32).ravel()); im.filepath_raw = os.path.join(TU, 'tekstury', f'{nz}_{b}.png'); im.file_format = 'PNG'; im.save(); im.pack(); wyn.append(im)
    return wyn
def mat(n, im):
    M = bpy.data.materials.new(n); M.use_nodes = True; T = M.node_tree; b = T.nodes['Principled BSDF']; L = T.links.new; uv = T.nodes.new('ShaderNodeTexCoord'); t = []
    for i in im: q = T.nodes.new('ShaderNodeTexImage'); q.image = i; q.interpolation = 'Cubic'; q.extension = 'EXTEND'; L(uv.outputs['UV'], q.inputs[0]); t.append(q)
    L(t[0].outputs[0], b.inputs['Base Color']); s = T.nodes.new('ShaderNodeSeparateColor'); L(t[1].outputs[0], s.inputs[0]); L(s.outputs[1], b.inputs['Roughness']); bu = T.nodes.new('ShaderNodeBump'); bu.inputs['Distance'].default_value = .00035; bu.inputs['Strength'].default_value = .55; L(s.outputs[0], bu.inputs['Height'])
    fa = T.nodes.new('ShaderNodeTexNoise'); fa.inputs['Scale'].default_value = 34; fa.inputs['Detail'].default_value = 3; L(uv.outputs['Object'], fa.inputs[0]); b2 = T.nodes.new('ShaderNodeBump'); b2.inputs['Distance'].default_value = .0011; b2.inputs['Strength'].default_value = .12; L(fa.outputs[0], b2.inputs['Height']); L(b2.outputs[0], bu.inputs['Normal']); L(bu.outputs[0], b.inputs['Normal'])
    b.inputs['Subsurface Weight'].default_value = .18; b.inputs['Subsurface Radius'].default_value = (.0045, .0012, .0009); b.inputs['Subsurface Scale'].default_value = 1; b.inputs['IOR'].default_value = 1.5; b.inputs['Coat Weight'].default_value = 0; return M
MG, MD = mat('plastik_gora', zrob(True)), mat('plastik_dol', zrob(False)); J.data.materials.append(MG); J.data.materials.append(MD)
if len(J.data.materials) > 2:
    for _ in range(len(J.data.materials) - 2): J.data.materials.pop(index=0)
for o in ZE: o.data.materials.append(MD); o.parent = J
MS = bpy.data.materials.new('strzepy'); MS.use_nodes = True; b = MS.node_tree.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.60, .075, .055, 1); b.inputs['Roughness'].default_value = .55; b.inputs['Subsurface Weight'].default_value = .3; b.inputs['Subsurface Radius'].default_value = (.002, .0006, .0005); ST.data.materials.append(MS); ST.parent = J
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TU, 'jabluszko.blend'), compress=True)
# ---------------------------------------------------------------- zdjęcia
S = bpy.context.scene; S.render.engine = 'CYCLES'; cp = bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type = 'OPTIX'; cp.get_devices(); [setattr(d, 'use', d.type != 'CPU') for d in cp.devices]; S.cycles.device = 'GPU'; S.cycles.samples = 64 if POD else 420; S.cycles.use_denoising = True; S.render.resolution_x, S.render.resolution_y = (1000, 750) if POD else (2000, 1500); S.view_settings.view_transform = 'AgX'; S.render.image_settings.file_format = 'PNG'
kam = bpy.data.objects.new('kam', bpy.data.cameras.new('kam')); S.collection.objects.link(kam); S.camera = kam
def patrz(o, z, do): o.location = z; o.rotation_euler = (Vector(do) - Vector(z)).to_track_quat('-Z', 'Y').to_euler()
def swiatlo(n, z, do, moc, roz, kol=(1, 1, 1), typ='AREA'): l = bpy.data.lights.new(n, typ); l.energy = moc; l.color = kol; (setattr(l, 'size', roz) if typ == 'AREA' else setattr(l, 'shadow_soft_size', roz)); o = bpy.data.objects.new(n, l); S.collection.objects.link(o); patrz(o, z, do); TYM.append(o); return o
TYM = []
def posprzataj():
    for o in TYM: bpy.data.objects.remove(o)
    TYM.clear()
def tlo(kol, moc): w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (*kol, 1); w.node_tree.nodes['Background'].inputs[1].default_value = moc; S.world = w
def najnizej(M): p = np.empty(len(J.data.vertices) * 3, np.float32); J.data.vertices.foreach_get('co', p); p = p.reshape(-1, 3) @ np.array(M.to_3x3()).T; return -p[:, 2].min()
def studio(dol):
    tlo((1, 1, 1), .42); S.view_settings.view_transform = 'Khronos PBR Neutral'; S.view_settings.look = 'None'; S.view_settings.exposure = .25
    M = Matrix.Rotation(math.pi, 4, 'Y') if dol else Matrix.Rotation(math.radians(-1.5), 4, 'X'); M = Matrix.Translation((0, 0, najnizej(M))) @ M; J.matrix_world = M
    p = siatka('podloga', [(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [(0, 1, 2, 3)]); TYM.append(p); m = bpy.data.materials.new('b'); m.use_nodes = True; q = m.node_tree.nodes['Principled BSDF']; q.inputs['Base Color'].default_value = (.93, .93, .93, 1); q.inputs['Roughness'].default_value = .8; q.inputs['Specular IOR Level'].default_value = .1; p.data.materials.append(m)
    swiatlo('gl', (-.7, 1.2, 1.5), (0, 0, 0), 27, .8); swiatlo('kontra', (1.3, .9, .9), (0, 0, 0), 7, .8); swiatlo('przod', (.3, -1.6, 1.2), (0, 0, 0), 5, 1.2)
    t, e, d = math.radians(23.5), math.radians(40), 1.27; c = Vector((-.006, .046, .025)); kam.data.lens = 74; kam.data.dof.use_dof = False; patrz(kam, c + Vector((-math.sin(t) * math.cos(e), -math.cos(t) * math.cos(e), math.sin(e))) * d, c)
def noc():
    tlo((.045, .035, .045), .5); S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.view_settings.exposure = 1.0; n = 700 if not POD else 350; g = np.linspace(-1, 1, n); q = np.sign(g) * np.abs(g) ** 1.7 * 3.2; X, Y = np.meshgrid(q, q); r = np.random.default_rng(5); Z = np.zeros_like(X)
    for i in range(34): k = 2.2 * 1.17 ** i; a = r.uniform(0, 6.28); Z += .022 / k ** 1.05 * 2.2 * np.sin(k * (X * math.cos(a) + Y * math.sin(a)) + r.uniform(0, 6.28))
    xy = np.hypot(X, Y * 1.1); M = Matrix.Translation((0, 0, .052)) @ Matrix.Rotation(math.radians(4), 4, 'X') @ Matrix.Rotation(math.radians(-3), 4, 'Y'); J.matrix_world = M
    Z -= .5 * Z * np.exp(-(xy / .3) ** 2); wg = np.minimum(1, misa(X, Y)); Z = np.where(wg > .02, np.minimum(Z, -.004 - .035 * wg), Z)
    o = siatka('snieg', np.c_[X.ravel(), Y.ravel(), Z.ravel()], [(i * n + j, i * n + j + 1, i * n + n + j + 1, i * n + n + j) for i in range(n - 1) for j in range(n - 1)]); TYM.append(o); m = bpy.data.materials.new('s'); m.use_nodes = True; T = m.node_tree; b = T.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (.86, .88, .92, 1); b.inputs['Roughness'].default_value = .62; b.inputs['Subsurface Weight'].default_value = .5; b.inputs['Subsurface Radius'].default_value = (.012, .014, .018); b.inputs['Subsurface Scale'].default_value = 1
    tc = T.nodes.new('ShaderNodeTexCoord'); a = T.nodes.new('ShaderNodeTexNoise'); a.inputs['Scale'].default_value = 120; a.inputs['Detail'].default_value = 5; T.links.new(tc.outputs['Object'], a.inputs[0]); bu = T.nodes.new('ShaderNodeBump'); bu.inputs['Distance'].default_value = .003; bu.inputs['Strength'].default_value = .8; T.links.new(a.outputs[0], bu.inputs['Height']); T.links.new(bu.outputs[0], b.inputs['Normal'])
    vo = T.nodes.new('ShaderNodeTexVoronoi'); vo.inputs['Scale'].default_value = 1500; T.links.new(tc.outputs['Object'], vo.inputs[0]); gb = T.nodes.new('ShaderNodeBsdfGlossy'); gb.inputs['Roughness'].default_value = .12; nn = T.nodes.new('ShaderNodeVectorMath'); nn.operation = 'MULTIPLY_ADD'; nn.inputs[1].default_value = (1.6, 1.6, .2); nn.inputs[2].default_value = (-.8, -.8, .8); T.links.new(vo.outputs['Color'], nn.inputs[0]); nz = T.nodes.new('ShaderNodeVectorMath'); nz.operation = 'NORMALIZE'; T.links.new(nn.outputs[0], nz.inputs[0]); T.links.new(nz.outputs[0], gb.inputs['Normal']); mx = T.nodes.new('ShaderNodeMixShader'); mx.inputs[0].default_value = .06; T.links.new(b.outputs[0], mx.inputs[1]); T.links.new(gb.outputs[0], mx.inputs[2]); T.links.new(mx.outputs[0], T.nodes['Material Output'].inputs[0]); o.data.materials.append(m)
    swiatlo('lampa', (-1.5, 2.6, 3.0), (0, 0, 0), 210, .10, (1, .62, .30), 'POINT'); swiatlo('druga', (3.0, 1.5, 2.6), (0, 0, 0), 60, .1, (1, .66, .36), 'POINT'); swiatlo('niebo', (0, -1.5, 3), (0, 0, 0), 9, 3, (.72, .70, .9))
    c = Vector((0, .055, .01)); kam.data.lens = 55; patrz(kam, (-.36, -.92, .56), c); kam.data.dof.use_dof = True; kam.data.dof.focus_distance = (Vector((-.36, -.92, .56)) - c).length; kam.data.dof.aperture_fstop = 4
for a, f, nz in (('gora', lambda: studio(False), '01_gora'), ('dol', lambda: studio(True), '02_spod'), ('noc', noc, '03_noc_na_sniegu')):
    if a not in CO: continue
    posprzataj(); f(); S.render.filepath = os.path.join(TU, 'rendery', nz + '.png'); bpy.ops.render.render(write_still=True); print('zapisano', nz)
