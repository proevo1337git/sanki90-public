# -*- coding: utf-8 -*-
"""
Dłonie chłopca w rękawiczkach z dzianiny + rękawy ortalionowej kurtki (Blender 5.x, tryb batch).

    blender -b --factory-startup --python buduj_dlonie.py -- [--render] [--podglad] [--kamera NAZWA] [--out KATALOG]

Jedna geometria (lewa ręka) + lustrzana prawa, obie ze szkieletem.
    klatka 1  - poza "grzbiet dłoni"    (pierwsze zdjęcie)
    klatka 40 - poza "wnętrze dłoni"    (drugie zdjęcie)

Układ ręki (mm): y - wzdłuż palców, x - w stronę kciuka, z - strona grzbietowa, (0,0,0) - nadgarstek.
"""
import bpy, sys, os, math, argparse, random
import numpy as np
import openvdb
from mathutils import Matrix, Vector, noise

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--render", action="store_true"); ap.add_argument("--podglad", action="store_true")
ap.add_argument("--kamera", default=""); ap.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
args = ap.parse_args(argv)
random.seed(3); RNG = np.random.default_rng(3)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"; scene.unit_settings.length_unit = "MILLIMETERS"
SET = bpy.data.collections.new("Studio"); scene.collection.children.link(SET)


def lin(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def sm(x, a, b):
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


NAVY, RED, GREEN, YELLOW, BLUE = (41, 51, 92), (212, 24, 42), (18, 132, 104), (238, 180, 36), (30, 78, 176)
S_TEAL, S_PURP, S_PINK, S_YEL, S_BLUE = (18, 130, 110), (94, 58, 152), (200, 44, 108), (242, 188, 44), (30, 90, 176)

# =================================================================== 1. bryła rękawiczki (pole odległości)
FING = {   # nazwa: (MCP, PIP, DIP, środek opuszki), promienie
    "wskazujacy": (((25, 50, 1), (31.5, 70, 2), (36.5, 86, .5), (41, 100, -3)), (10.0, 9.5, 9.0, 8.7)),
    "srodkowy": (((8.5, 53, 2), (12, 77, 3), (15, 96, 1.5), (17.5, 112, -2.5)), (10.0, 9.6, 9.1, 8.8)),
    "serdeczny": (((-9, 51, 2), (-8, 73, 3), (-7, 91, 1), (-6, 106, -3)), (9.8, 9.4, 9.0, 8.7)),
    "maly": (((-26, 45, 0), (-28, 63, 1), (-29.5, 78, -.5), (-30.5, 91, -4)), (9.4, 8.9, 8.6, 8.3)),
}
THUMB = (((15, 5, -5), (36, 24, -6), (49, 36.5, -6), (61.5, 48, -6)), (15.0, 11.6, 10.4, 9.4))
FN = list(FING)


def cone(P, a, b, ra, rb):
    a, b = np.array(a, np.float32), np.array(b, np.float32); d = b - a
    h = np.clip(((P - a) @ d) / (d @ d), 0, 1)
    return np.linalg.norm(P - a - h[..., None] * d, axis=-1) - (ra + (rb - ra) * h)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25


def chain(P, pts, rad, k=2.5):
    d = cone(P, pts[0], pts[1], rad[0], rad[1])
    for i in (1, 2): d = smin(d, cone(P, pts[i], pts[i + 1], rad[i], rad[i + 1]), k)
    return d


def d_palm(P):
    d = None
    for (x0, r0), f in zip(((13, 13.5), (5, 13.5), (-5, 13.5), (-13, 13)), FN):
        m = FING[f][0][0]; c = cone(P, (x0, 6, -1), m, r0, 11.4)
        d = c if d is None else smin(d, c, 9)
    # poduszka kłębika
    return smin(d, cone(P, (-20, 14, -5), (-25, 38, -3), 10.5, 11), 8)


def d_rib(P):
    q = np.sqrt((P[..., 0] / 27.5) ** 2 + (P[..., 2] / 18.5) ** 2)
    return np.maximum((q - 1) * 18.5, np.maximum(P[..., 1] - 9, -62 - P[..., 1]))


def d_all(P):
    d = smin(d_palm(P), chain(P, *THUMB), 7)
    d = smin(d, d_rib(P), 5)
    f = None
    for n in FN:
        c = chain(P, *FING[n]); f = c if f is None else smin(f, c, 1.5 + 9 * (1 - sm(P[..., 1], 56, 69)).astype(np.float32))
    d = smin(d, f, 9)
    # "uszka" po zamknięciu oczek na czubkach palców
    for pts, r in list(FING.values()) + [THUMB]:
        t = np.array(pts[3], float); a = t - np.array(pts[2], float); a /= np.linalg.norm(a)
        s = np.cross(a, (0, 0, 1)); s /= np.linalg.norm(s)
        for sg in (-1, 1):
            e = t + a * 1.5 + s * sg * (r[3] - .7); d = smin(d, cone(P, e, e + s * sg * .9, 1.1, .7), 2.2)
    return d


VOX = 0.62
lo = np.array([-46, -60, -27.0]); hi = np.array([80, 126, 25.0])
ax = [np.arange(l, h, VOX, dtype=np.float32) for l, h in zip(lo, hi)]
D = np.empty([len(a) for a in ax], np.float32)
yz = np.stack(np.meshgrid(ax[1], ax[2], indexing="ij"), -1)
for i in range(0, len(ax[0]), 16):
    xs = ax[0][i:i + 16]
    P = np.empty((len(xs), *yz.shape[:2], 3), np.float32); P[..., 0] = xs[:, None, None]; P[..., 1:] = yz
    D[i:i + 16] = d_all(P)
g = openvdb.FloatGrid(background=5.0); g.copyFromArray(np.clip(D, -5, 5))
V, Q = g.convertToQuads(isovalue=0.0); V = V.astype(float) * VOX + lo; Q = Q.astype(int)
n = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]])
if (n * V[Q].mean(1)).sum() < 0: Q = Q[:, ::-1]
# otwarty mankiet: usuń denko ukryte w rękawie
Q = Q[V[Q][:, :, 1].min(1) > -57]; used = np.unique(Q); mp = -np.ones(len(V), int); mp[used] = np.arange(len(used)); V, Q = V[used], mp[Q]
print("rekawiczka: wierzcholki", len(V), "czworokaty", len(Q))


def vnormals(V, Q):
    n = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]]); N = np.zeros_like(V)
    for k in range(4): np.add.at(N, Q[:, k], n)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)


# =================================================================== 2. współrzędne dzianiny (kolumna, rządek)
COLW, ROWH = 2.2, 1.62
PAL_COLS, FIN_COLS = 80, 24
FL, FB = 24.0, 13.0                                   # przekrój dłoni jako "stadion": odcinek + półokręgi
PER = 4 * FL + 2 * math.pi * FB


def chain_coords(P, pts, r):
    """t - droga wzdłuż palca od pierwszego stawu, ang - kąt dookoła, (oś lokalna)."""
    pts = np.array(pts, float); best = np.full(len(P), 1e9); T = np.zeros(len(P)); A = np.zeros(len(P)); s0 = 0
    for i in range(3):
        a, b = pts[i], pts[i + 1]; L = np.linalg.norm(b - a); d = (b - a) / L
        h = (P - a) @ d; hc = np.clip(h, -1e9 if i == 0 else 0, L if i < 2 else 1e9)
        q = P - a - hc[:, None] * d; dist = np.linalg.norm(q, axis=1)
        s = np.cross(d, (0, 0, 1.0)); s /= np.linalg.norm(s); u = np.cross(s, d)
        over = np.maximum(h - L, 0) if i == 2 else 0
        full = np.sqrt(dist ** 2 + (over if i == 2 else 0) ** 2)
        m = full < best - 1e-6; best[m] = full[m]
        t = s0 + hc
        if i == 2:                                    # opuszka: rządki idą po łuku
            cap = np.arctan2(np.maximum(h - L, 0), np.maximum(dist, 1e-6)); t = np.where(h > L, s0 + L + r[3] * cap, t)
        T[m] = t[m]; A[m] = np.arctan2(q @ u, q @ s)[m]; s0 += L
    return T, A, best


def y_eff(P):
    """Wysokość 'dziewiarska': rządki lekko łukowate, przy kciuku układają się równolegle do jego szwu."""
    x, y = P[:, 0], P[:, 1]; b = y + 6.5 * np.minimum((x / 37) ** 2, 1.2) * sm(y, 8, 55)
    m = np.array(THUMB[0][1], float); a = np.array(THUMB[0][2], float) - m; a /= np.linalg.norm(a)
    w = sm(x, 20, 37) * (1 - sm(y, 36, 50)) * sm(y, -4, 6)
    return b * (1 - w) + (46.0 - (4.5 - (P - m) @ a)) * w


xw = np.interp(V[:, 1], [-60, 2, 12, 26, 50, 70], [27.5, 27.5, 31.5, 36, 37.5, 38.5]); xn = V[:, 0] * 37 / xw
zn = V[:, 2] + 1.0
side = np.abs(xn) > FL; th = np.arctan2(zn, np.abs(xn) - FL)            # 90° = grzbiet, -90° = wnętrze
s_top = np.sign(xn) * (FL + FB * (math.pi / 2 - th))
s_bot = np.where(xn > 0, 1, -1) * (FL + FB * math.pi + (FL - np.abs(xn)))
S = np.where(side, s_top, np.where(zn > 0, xn, s_bot))
YE = y_eff(V)
UVS = [np.c_[(S / PER * PAL_COLS) % PAL_COLS, YE / ROWH]]; PERIOD = [PAL_COLS]
CH = []
for k, (pts, r) in enumerate(list(FING.values()) + [THUMB]):
    T, A, dist = chain_coords(V, pts, r); CH.append((T, A, dist))
    UVS.append(np.c_[((A + math.pi / 2) / (2 * math.pi) * FIN_COLS) % FIN_COLS, T / ROWH + 200 * (k + 1)]); PERIOD.append(FIN_COLS)
P32 = V.astype(np.float32)
DF = np.stack([chain(P32, *FING[f]) for f in FN], 1).astype(float); DT = chain(P32, *THUMB).astype(float); DP = d_palm(P32).astype(float)

seg = np.zeros(len(V), int)
WEB = 70.5
fin = YE > WEB; seg[fin] = 1 + DF[fin].argmin(1)
tm = np.array(THUMB[0][1], float); ta = np.array(THUMB[0][2], float) - tm; ta /= np.linalg.norm(ta)
isth = ((V - tm) @ ta > 4.5) & (DT < np.minimum(DP, DF.min(1))); seg[isth] = 5

# rzeczywista geometria: ściągacz (na przemian prawe/lewe kolumny), lekkie nierówności dzianiny, szew u nasady palców
N = vnormals(V, Q)
rib = 1 - sm(YE, 7.0, 10.5)
disp = rib * (.95 * np.cos(2 * math.pi * UVS[0][:, 0] / 2) - .3)
disp += (1 - rib) * 1.0 * np.exp(-((YE - 14) / 6) ** 2) * (seg == 0)                    # dzianina "przelewa się" nad ściągaczem
disp += np.array([.38 * noise.noise(Vector(p) * .06) + .2 * noise.noise(Vector(p) * .19 + Vector((9, 1, 4))) for p in V]) * (1 - .6 * rib)
for k in range(4): disp -= .5 * np.exp(-((YE - WEB) / 1.3) ** 2) * (DF.argmin(1) == k)
disp -= .55 * np.exp(-(((V - tm) @ ta - 4.5) / 1.2) ** 2) * (DT < DP + 1.5)
# zmarszczki przy zgięciach palców
for k, (pts, r) in enumerate(FING.values()):
    T, A, _ = CH[k]; L1 = np.linalg.norm(np.subtract(pts[1], pts[0])); L2 = L1 + np.linalg.norm(np.subtract(pts[2], pts[1]))
    for L in (L1, L2): disp -= .45 * np.exp(-((T - L) / 1.7) ** 2) * (seg == k + 1) * sm(-np.sin(A), -.2, .8)
V = V + N * disp[:, None]
N = vnormals(V, Q)

# UV na narożnikach ścian (bez rozmazania na łączeniach)
fs = seg[Q[:, 0]]
fuv = np.empty((len(Q), 4, 2))
for k in range(6):
    m = fs == k; u = UVS[k][Q[m]].copy(); c = u[..., 0]
    wrap = (c.max(1) - c.min(1)) > PERIOD[k] / 2; c[wrap] = np.where(c[wrap] < PERIOD[k] / 2, c[wrap] + PERIOD[k], c[wrap]); fuv[m] = u

# =================================================================== 3. szkielet i wagi
BONES = [("przedramie", None, (0, -240, 0), (0, 0, 0)), ("dlon", "przedramie", (0, 0, 0), (0, 48, 0))]
for f in FN:
    p = FING[f][0]; par = "dlon"
    for j in range(3):
        BONES.append((f"{f}_{j + 1}", par, p[j], p[j + 1])); par = f"{f}_{j + 1}"
par = "dlon"
for j in range(3):
    BONES.append((f"kciuk_{j + 1}", par, THUMB[0][j], THUMB[0][j + 1])); par = f"kciuk_{j + 1}"
BI = {b[0]: i for i, b in enumerate(BONES)}
WG = np.zeros((len(V), len(BONES)))
wrist = sm(V[:, 1], -16, 24)
sf = np.exp(-(DF - DF.min(1, keepdims=True)) / 1.1); sf /= sf.sum(1, keepdims=True)
rest = np.ones(len(V))
st = 1 / (1 + np.exp(np.clip((DT - np.minimum(DP, DF.min(1))) / 2.2, -30, 30)))
Tt = CH[4][0]; Lt = [np.linalg.norm(np.subtract(THUMB[0][j + 1], THUMB[0][j])) for j in range(3)]
wt = st * sm(Tt, 0, 24) * wrist
wt2 = sm(Tt, Lt[0] - 6, Lt[0] + 7); wt3 = sm(Tt, Lt[0] + Lt[1] - 5, Lt[0] + Lt[1] + 5)
for j, w in enumerate((1 - wt2, wt2 * (1 - wt3), wt2 * wt3)): WG[:, BI[f"kciuk_{j + 1}"]] = wt * w
rest -= wt
for k, f in enumerate(FN):
    T = CH[k][0]; L = [np.linalg.norm(np.subtract(FING[f][0][j + 1], FING[f][0][j])) for j in range(3)]
    a = sf[:, k] * sm(T, -4, 17) * rest; b = sm(T, L[0] - 6, L[0] + 6); c = sm(T, L[0] + L[1] - 5, L[0] + L[1] + 5)
    for j, w in enumerate((1 - b, b * (1 - c), b * c)): WG[:, BI[f"{f}_{j + 1}"]] += a * w
hand = np.clip(1 - WG.sum(1), 0, 1); WG[:, BI["dlon"]] = hand * wrist; WG[:, BI["przedramie"]] = hand * (1 - wrist)
WG /= WG.sum(1, keepdims=True)

# =================================================================== 4. meszek - włókna wełny jako cienkie paseczki
NH = 85000
area = np.linalg.norm(np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]]), axis=1) / 2
area = area * (V[Q[:, 0], 1] > -20)
pick = RNG.choice(len(Q), NH, p=area / area.sum()); vi = Q[pick, 0]
base = V[Q[pick]].mean(1); nn = N[vi]
ln = RNG.gamma(3.0, .30, NH).clip(.4, 3.2)[:, None]
d1 = nn * .75 + RNG.normal(size=(NH, 3)) * .62; d1 /= np.linalg.norm(d1, axis=1, keepdims=True)
d2 = d1 + RNG.normal(size=(NH, 3)) * .75; d2 /= np.linalg.norm(d2, axis=1, keepdims=True)
p0, p1, p2 = base, base + d1 * ln * .5, base + d1 * ln * .5 + d2 * ln * .5
sd = np.cross(d1, RNG.normal(size=(NH, 3))); sd /= np.linalg.norm(sd, axis=1, keepdims=True); wd = RNG.uniform(.028, .05, NH)[:, None]
HV = np.stack([p0 - sd * wd, p0 + sd * wd, p1 - sd * wd * .8, p1 + sd * wd * .8, p2 - sd * wd * .3, p2 + sd * wd * .3], 1).reshape(-1, 3)
o = np.arange(NH)[:, None] * 6
HQ = np.concatenate([o + [0, 1, 3, 2], o + [2, 3, 5, 4]]); HW = np.repeat(WG[vi], 6, 0)
HUV = np.tile(fuv[pick].mean(1), (2, 1))[:, None, :].repeat(4, 1)

# =================================================================== 5. ściągacz rękawa (gumka w tunelu)
NT_, prof, CUFF_UP = 720, [], 13.0
for t in np.linspace(0, 1, 30): prof.append((-52 + 30 * t, 39.5 + 1.6 * math.sin(math.pi * t) - 1.5 * t, 1.0))          # zewnętrzna
for a in np.linspace(.15, math.pi, 12): prof.append((-22 + 2.2 * math.sin(a), 38 - 2.2 + 2.2 * math.cos(a), .75))      # zawinięcie
for t in np.linspace(.05, 1, 14): prof.append((-22 - 34 * t, 33.6 + 1.0 * t, .5))                                       # wnętrze
tt = np.linspace(0, 2 * math.pi, NT_, endpoint=False); CV = []
pleat = np.zeros(NT_)
for q in np.sort(RNG.uniform(0, 2 * math.pi, 74)):                                                                    # nieregularne fałdki
    dd = np.angle(np.exp(1j * (tt - q))); pleat -= RNG.uniform(.5, 1.5) * np.exp(-(np.abs(dd) / RNG.uniform(.014, .036)) ** 1.5)
for i, (y, r, am) in enumerate(prof):
    for j, a in enumerate(tt):
        jj = (j + int(16 * noise.noise((y * .05, math.cos(a) * 2, math.sin(a) * 2)))) % NT_
        w = 2.1 * am * (pleat[jj] + .8 * noise.noise((math.cos(a) * 7, math.sin(a) * 7, y * .035)))
        CV.append(((r + w) * math.cos(a), y + .9 * noise.noise((math.cos(a) * 5, math.sin(a) * 5, 3)), (r * .80 + w) * math.sin(a)))
CV = np.array(CV) + (0, CUFF_UP, 0); m_ = len(prof)
CQ = np.array([(i * NT_ + j, (i + 1) * NT_ + j, (i + 1) * NT_ + (j + 1) % NT_, i * NT_ + (j + 1) % NT_) for i in range(m_ - 1) for j in range(NT_)])

# =================================================================== 6. rękaw - symulacja tkaniny: za długa rura ściśnięta między końcami
SL = 5.0 * .001                                        # symulacja w skali 5x (stabilniejsza)
NA, NS, LEN0, Y0, Y1 = 250, 180, 288.0, -50.0 + CUFF_UP, -288.0 + CUFF_UP
SEAMS_T = (0.0, 70.0, 180.0, 270.0)                    # szwy wzdłużne [stopnie]; 0 = kciuk, 90 = grzbiet
S1, S2, S3 = 84.0, 82.0, 110.0                         # szwy poprzeczne: grzbiet, wnętrze, wnętrze
ang = np.linspace(0, 2 * math.pi, NA, endpoint=False)
sv = np.linspace(0, LEN0, NS)


def r_rest(s): return 53 + 7 * sm(s, 0, 30) + 5 * s / LEN0


BV, KV = [], []
for s in sv:
    r = r_rest(s); jit = 1.1
    for a in ang:
        e = noise.noise((math.cos(a) * 1.8, math.sin(a) * 1.8, s * .022)) * 4.0 + noise.noise((math.cos(a) * 6, math.sin(a) * 6, s * .09)) * jit
        BV.append(((r + e) * math.cos(a), Y0 - s, (r * .88 + e) * math.sin(a)))
        f = s / LEN0; rk = 39.4 + (64 - 39.4) * f; zig = 1.1 * math.sin(a * 31 + 2 * math.sin(3 * a)) * (1 - f)
        KV.append(((rk + zig) * math.cos(a), Y0 + (Y1 - Y0) * f, (rk * .82 + zig) * math.sin(a)))
BV, KV = np.array(BV), np.array(KV)
SQ = np.array([(i * NA + j, (i + 1) * NA + j, (i + 1) * NA + (j + 1) % NA, i * NA + (j + 1) % NA) for i in range(NS - 1) for j in range(NA)])[:, ::-1]   # normalne na zewnątrz (ciśnienie!)
me = bpy.data.meshes.new("sym"); me.from_pydata((BV * SL).tolist(), [], SQ.tolist()); me.update()
sim = bpy.data.objects.new("sym", me); scene.collection.objects.link(sim)
sim.shape_key_add(name="Basis"); kb = sim.shape_key_add(name="cel"); kb.data.foreach_set("co", (KV * SL).ravel())
kb.value = 0; kb.keyframe_insert("value", frame=1); kb.value = 1; kb.keyframe_insert("value", frame=45)
vg = sim.vertex_groups.new(name="pin"); vg.add(list(range(NA)) + list(range((NS - 1) * NA, NS * NA)), 1.0, "REPLACE")
vs = sim.vertex_groups.new(name="szwy")
degs = np.degrees(ang); lab = []
for i, s in enumerate(sv):
    for j, a in enumerate(degs):
        dl = min(abs((a - t + 180) % 360 - 180) for t in SEAMS_T) * 1.0
        dt = abs(s - S1) if a < 180 else min(abs(s - S2), abs(s - S3)) if a > 270 else 99
        w = max(0, 1 - min(dl, dt) / 2.6)
        if w > 0: vs.add([i * NA + j], w, "REPLACE")
md = sim.modifiers.new("tkanina", "CLOTH"); cs = md.settings
cs.quality = 7; cs.mass = .22; cs.air_damping = 2.0
cs.tension_stiffness = cs.compression_stiffness = 28; cs.shear_stiffness = 9; cs.bending_stiffness = .7
cs.tension_damping = cs.compression_damping = 12; cs.shear_damping = 8; cs.bending_damping = .5
cs.vertex_group_mass = "pin"; cs.vertex_group_shrink = "szwy"; cs.shrink_min = 0.0; cs.shrink_max = .13
cs.use_pressure = True; cs.uniform_pressure_force = 1.2
cs.effector_weights.gravity = 0.0
md.collision_settings.use_self_collision = False; md.collision_settings.self_distance_min = .004; md.collision_settings.collision_quality = 3; md.collision_settings.use_collision = False
FR = 62; md.point_cache.frame_start = 1; md.point_cache.frame_end = FR
scene.frame_start, scene.frame_end = 1, FR
for f in range(1, FR + 1): scene.frame_set(f)
ev = sim.evaluated_get(bpy.context.evaluated_depsgraph_get()); em = ev.to_mesh()
SV = np.empty(len(em.vertices) * 3); em.vertices.foreach_get("co", SV); SV = SV.reshape(-1, 3) / SL
print("rekaw po symulacji: x", SV[:, 0].min().round(1), SV[:, 0].max().round(1), "z", SV[:, 2].min().round(1), SV[:, 2].max().round(1), "NaN" if np.isnan(SV).any() else "ok")
ev.to_mesh_clear(); bpy.data.objects.remove(sim, do_unlink=True)
SUVv = np.array([(j / NA, i / (NS - 1)) for i in range(NS) for j in range(NA)]); suv = SUVv[SQ].copy()
wrap = suv[..., 0].max(1) - suv[..., 0].min(1) > .5; suv[wrap, :, 0] = np.where(suv[wrap, :, 0] < .5, suv[wrap, :, 0] + 1, suv[wrap, :, 0])


# =================================================================== 7. tekstury liczone w numpy
def image(name, arr, color):
    h, w = arr.shape[:2]; im = bpy.data.images.new(name, w, h, float_buffer=not color, is_data=not color)
    a = np.ones((h, w, 4), np.float32); a[..., :arr.shape[2]] = arr; im.pixels.foreach_set(a.ravel()); im.update(); im.pack(); return im


def knit_tile(w=192, h=160):
    """Jedno oczko dżerseju: R=wysokość, G=przesunięcie rządka (0/.5/1 -> -1/0/+1), B=cień w szczelinach."""
    u, v = np.meshgrid((np.arange(w) + .5) / w - .5, (np.arange(h) + .5) / h); asp = ROWH / COLW
    x, y = np.abs(u), v * asp; best = np.zeros_like(u); idx = np.zeros_like(u)
    a0, b0 = np.array([.07, -.10]), np.array([.40, 1.02])
    for k in (-2, -1, 0, 1, 2):
        a = np.array([a0[0], (a0[1] + k) * asp]); b = np.array([b0[0], (b0[1] + k) * asp]); d = b - a; L = math.hypot(*d); d = d / L
        px, py = x - a[0], y - a[1]; t = np.clip((px * d[0] + py * d[1]) / L, 0, 1)
        bow = .05 * np.sin(math.pi * t); q = np.hypot(px - t * L * d[0] - bow, py - t * L * d[1]); cr = (px * d[1] - py * d[0])
        r = .135 + .115 * np.sin(math.pi * np.clip(t * .92 + .06, 0, 1)); hh = np.sqrt(np.clip(1 - (q / r) ** 2, 0, 1)) * (r / .25) + .10 * (1 - t)
        hh = np.where(q < r, hh + .05 * np.sin((t * L * 26 + cr * 24)), 0)                   # skręt przędzy
        m = hh > best; best[m] = hh[m]; idx[m] = k
    best = np.clip(best, 0, 1.15) / 1.15
    return np.stack([best, np.clip((idx + 1) / 2, 0, 1), np.clip(best * 1.7, 0, 1) ** .7], -1)


IMG_KNIT = image("oczko_dzianiny", knit_tile(), False)

TW, TH = 3072, 2560; MM = 345.0                        # rozwinięcie rękawa: obwód ~345 mm, długość LEN0
TX, TY = np.meshgrid((np.arange(TW) + .5) / TW * 360, (np.arange(TH) + .5) / TH * LEN0)


def blue_edge(s): return np.where(s < 175, 345 - 45 * (s - S3) / 65, 300 + (s - 175) * .45)


def sleeve_maps(low_back):
    """Kolor paneli + wysokość (szwy, stebnówka). low_back - kolor dolnego panelu od grzbietu."""
    L = np.zeros((TH, TW), int); pal = [S_PURP, S_PINK, S_YEL, low_back, S_TEAL, S_BLUE]
    b = TX < 180
    L[b & (TX < 70)] = 1; L[b & (TX < 70) & (TY > S1)] = 2; L[b & (TX >= 70) & (TY > S1)] = 3
    f = TX >= 270; L[f] = 4; L[f & (TY > S2)] = 1; L[f & (TY > S3)] = 2; L[f & (TY > S3) & (TX > blue_edge(TY))] = 5
    col = lin(np.array(pal))[L]; hgt = np.full((TH, TW), .5); shade = np.ones((TH, TW))
    k = MM / 360

    def seam(dist, along, mask, both=False):           # dist [mm] ze znakiem, along [mm]
        nonlocal hgt, shade
        a = np.abs(dist)
        hgt = np.where(mask, hgt - .42 * np.exp(-(a / .45) ** 2) + .16 * np.exp(-((dist - 2.6) / 2.0) ** 2), hgt)
        shade = np.where(mask, shade * (1 - .55 * np.exp(-(a / .40) ** 2)), shade)
        for off in ((1.6, 6.2) if both else (5.6,)):
            dash = (along % 3.3) < 2.3; c = np.exp(-((dist - off) / .32) ** 2) * mask
            hgt = hgt + c * np.where(dash, .20, -.28); shade = shade * (1 - c * np.where(dash, .30, .5))
    wr = lambda t: ((TX - t + 180) % 360 - 180) * k
    seam(wr(70), TY, np.ones_like(b), False) if False else seam(wr(70), TY, (np.abs(wr(70)) < 12))
    seam(-wr(270), TY, np.abs(wr(270)) < 12); seam(-wr(0), TY, np.abs(wr(0)) < 12); seam(wr(180), TY, (np.abs(wr(180)) < 12) & (TY > S1))
    seam(-(TY - S1), TX * k, b & (np.abs(TY - S1) < 12)); seam(-(TY - S2), TX * k, f & (np.abs(TY - S2) < 12))
    seam(TY - S3, TX * k, f & (np.abs(TY - S3) < 12))
    e = (TX - blue_edge(TY)) * k * .82; seam(e, TY * 1.2, f & (TY > S3) & (np.abs(e) < 12))
    return image("panele_" + ("lewy" if low_back is S_TEAL else "prawy"), (np.clip(np.where((c := col * shade[..., None]) <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055), 0, 1)), True), \
        image("szwy_" + ("lewy" if low_back is S_TEAL else "prawy"), np.repeat(np.clip(hgt, 0, 1)[..., None], 3, 2), False)


# =================================================================== 8. materiały
class NT:
    def __init__(s, name):
        s.mat = bpy.data.materials.new(name)
        if not s.mat.node_tree: s.mat.use_nodes = True
        s.t = s.mat.node_tree; s.t.nodes.clear(); s.x = 0

    def n(s, typ, ins=None, **pr):
        nd = s.t.nodes.new(typ); s.x += 40; nd.location = (s.x, -s.x % 700)
        for k, v in pr.items(): setattr(nd, k, v)
        for k, v in (ins or {}).items():
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, nd.inputs[k])
            else: nd.inputs[k].default_value = v
        return nd

    def math(s, op, a, b=0.0): return s.n("ShaderNodeMath", {0: a, 1: b}, operation=op).outputs[0]
    def noise(s, v, sc, det=4, ro=.55): return s.n("ShaderNodeTexNoise", {"Vector": v, "Scale": sc, "Detail": det, "Roughness": ro}).outputs[0]
    def ramp(s, f, a, b, c=0., d=1.): return s.n("ShaderNodeMapRange", {0: f, 1: a, 2: b, 3: c, 4: d}, interpolation_type="SMOOTHSTEP").outputs[0]

    def mix(s, f, a, b, blend="MIX"):
        nd = s.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, nd.inputs[i])
            else: nd.inputs[i].default_value = v if i == 0 else (*v, 1)
        return nd.outputs[2]

    def done(s, bumps=(), **ins):
        nrm = None
        for h, dist, st in bumps:
            b = s.n("ShaderNodeBump", {"Height": h, "Distance": dist, "Strength": st})
            if nrm: s.t.links.new(nrm, b.inputs["Normal"])
            nrm = b.outputs[0]
        p = s.n("ShaderNodeBsdfPrincipled", {k.replace("_", " "): v for k, v in ins.items()})
        if nrm: s.t.links.new(nrm, p.inputs["Normal"])
        s.t.links.new(p.outputs[0], s.n("ShaderNodeOutputMaterial").inputs[0]); return s.mat


# granice pasów [mm wzdłuż dłoni] -> rządki
STRIPES = [(-1e3, NAVY), (10.5, RED), (22, BLUE), (34, YELLOW), (47, GREEN), (58, RED), (69, NAVY)]


def knit_mat(fuzz=False):
    m = NT("Welna - meszek" if fuzz else "Welna - dzianina"); uv = m.n("ShaderNodeUVMap", uv_map="UVMap").outputs[0]
    sep = m.n("ShaderNodeSeparateXYZ", {0: uv}); obj = m.n("ShaderNodeTexCoord").outputs["UV"]
    row = m.math("FLOOR", sep.outputs[1])
    if not fuzz:
        tex = lambda ip: m.n("ShaderNodeTexImage", {0: uv}, image=IMG_KNIT, interpolation=ip, extension="REPEAT").outputs[0]
        a = m.n("ShaderNodeSeparateColor", {0: tex("Cubic")}); b = m.n("ShaderNodeSeparateColor", {0: tex("Closest")})
        row = m.math("ADD", row, m.math("SUBTRACT", m.math("MULTIPLY", b.outputs[1], 2.0), 1.0))
    col = None
    for y, c in STRIPES:                                # kolor według numeru rządka -> naturalnie ząbkowane granice pasów
        c = tuple(lin(c))
        col = c if col is None else m.mix(m.math("GREATER_THAN", row, round(y / ROWH) - .5), col, c)
    cell = m.n("ShaderNodeCombineXYZ", {0: m.math("FLOOR", sep.outputs[0]), 1: row}).outputs[0]
    rnd = m.n("ShaderNodeTexWhiteNoise", {0: cell}, noise_dimensions="3D").outputs[0]
    mott = m.noise(uv, .35, 5, .6)
    col = m.mix(1.0, col, m.n("ShaderNodeCombineColor", {k: m.math("ADD", m.math("MULTIPLY", rnd, .22), m.ramp(mott, .3, .7, .84, 1.02)) for k in range(3)}).outputs[0], "MULTIPLY")
    if fuzz:
        col = m.mix(.18, col, (.75, .75, .78))
        return m.done(Base_Color=col, Roughness=.9, Specular_IOR_Level=.1, Sheen_Weight=.3)
    fib = m.noise(m.n("ShaderNodeVectorMath", {0: uv, 1: (9, 5, 1)}, operation="MULTIPLY").outputs[0], 2.2, 5, .75)
    col = m.mix(m.ramp(a.outputs[2], .0, .95, .80, 0), col, (.0, .0, .004))
    col = m.mix(m.ramp(fib, .56, .74, 0, .28), col, m.mix(.5, col, (.8, .8, .8)))
    return m.done(bumps=((a.outputs[0], .0011, .9), (fib, .00035, .6)), Base_Color=col, Roughness=.92, Specular_IOR_Level=.12,
                  Sheen_Weight=.25, Sheen_Roughness=.5)


def nylon(name, img=None, hgt=None, flat=None):
    m = NT(name); uv = m.n("ShaderNodeUVMap", uv_map="UVMap").outputs[0]; ob = m.n("ShaderNodeUVMap", uv_map="UVmm").outputs[0]
    col = m.n("ShaderNodeTexImage", {0: uv}, image=img, interpolation="Cubic").outputs[0] if img else tuple(lin(flat))
    big = m.noise(ob, 22, 6, .62)
    col = m.mix(m.ramp(big, .3, .7, .22, 0), col, (.0, .0, .01))
    cr = m.n("ShaderNodeMath", {0: m.math("MULTIPLY", m.math("ABSOLUTE", m.math("SUBTRACT", m.noise(ob, 38, 5, .55), .5)), 5.0), 1: 1.0}, operation="MINIMUM").outputs[0]
    cr2 = m.n("ShaderNodeMath", {0: m.math("MULTIPLY", m.math("ABSOLUTE", m.math("SUBTRACT", m.noise(ob, 105, 4, .6), .5)), 4.0), 1: 1.0}, operation="MINIMUM").outputs[0]
    weave = m.noise(ob, 2600, 1, .5)
    bumps = [(cr, .0012, .45), (cr2, .0005, .5), (weave, .00005, .5)]
    if hgt: bumps.insert(0, (m.n("ShaderNodeTexImage", {0: uv}, image=hgt, interpolation="Cubic").outputs[0], .0022, .9))
    return m.done(bumps=bumps, Base_Color=col, Roughness=m.ramp(big, .3, .7, .55, .68), Specular_IOR_Level=.3, Sheen_Weight=.12, Sheen_Roughness=.4)


M_KNIT, M_FUZZ, M_CUFF = knit_mat(), knit_mat(True), nylon("Ortalion - sciagacz", flat=S_TEAL)
M_SLV = {"L": nylon("Ortalion - rekaw lewy", *sleeve_maps(S_TEAL)), "P": nylon("Ortalion - rekaw prawy", *sleeve_maps(S_BLUE))}


# =================================================================== 9. składanie rąk
def add_mesh(name, V, Q, fuv, mat, col, sx, uvmm=None):
    V = V.copy(); V[:, 0] *= sx; Q = Q if sx > 0 else Q[:, ::-1]; me = bpy.data.meshes.new(name)
    me.from_pydata((V * .001).tolist(), [], Q.tolist()); me.materials.append(mat)
    for n, u in (("UVMap", fuv), ("UVmm", uvmm)):
        if u is not None:
            l = me.uv_layers.new(name=n); l.data.foreach_set("uv", (u if sx > 0 else u[:, ::-1]).astype(np.float32).ravel())
    me.shade_smooth(); me.update(); o = bpy.data.objects.new(name, me); col.objects.link(o); return o


def bind(ob, arm, names, W):
    for k, nme in enumerate(names):
        idx = np.nonzero(W[:, k] > .004)[0]
        if not len(idx): continue
        g_ = ob.vertex_groups.new(name=nme); w = np.round(W[idx, k], 2)
        for val in np.unique(w): g_.add(idx[w == val].tolist(), float(val), "REPLACE")
    md = ob.modifiers.new("Szkielet", "ARMATURE"); md.object = arm; ob.parent = arm


def R(axis, deg): return Matrix.Rotation(math.radians(deg), 3, Vector(axis))


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
ta_ = tuple(ta); tn = tuple(np.cross(ta, (0, 0, 1)))     # oś kciuka i oś jego zginania
POSES = {
    1: dict(loc=(-91, -30, 0), obj=R(Z, -43) @ R(X, -10),
            dlon=R(Z, 37) @ R(X, 8), wskazujacy=(3, 3, 3), srodkowy=(1, 2, 3), serdeczny=(2, 3, 3), maly=(4, 4, 4),
            spread=(-1, 0, 0, 1), kciuk=(R(Z, -4), 2, 4)),
    40: dict(loc=(-107, -16, 0), obj=R(Z, -48) @ R(X, -12) @ R(Y, 180),
             dlon=R(Z, 20) @ R(X, -10), wskazujacy=(11, 16, 10), srodkowy=(12, 16, 11), serdeczny=(13, 16, 11), maly=(13, 15, 10),
             spread=(-2, 0, 1, 1), kciuk=(R(Z, -14) @ R(X, -8), 4, 6)),
}
ARMS = {}
for side, sx in (("L", 1), ("P", -1)):
    col = bpy.data.collections.new("Reka lewa" if side == "L" else "Reka prawa"); scene.collection.children.link(col)
    ad = bpy.data.armatures.new("Szkielet_" + side); ad.display_type = "STICK"
    arm = bpy.data.objects.new("Szkielet_" + side, ad); col.objects.link(arm); arm.show_in_front = True; ARMS[side] = arm
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for nme, par, a, b in BONES:
        e = ad.edit_bones.new(nme); e.head = (a[0] * sx * .001, a[1] * .001, a[2] * .001); e.tail = (b[0] * sx * .001, b[1] * .001, b[2] * .001)
        if par: e.parent = ad.edit_bones[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    names = [b[0] for b in BONES]
    bind(add_mesh("Rekawiczka_" + side, V, Q, fuv, M_KNIT, col, sx), arm, names, WG)
    bind(add_mesh("Meszek_" + side, HV, HQ, HUV, M_FUZZ, col, sx), arm, names, HW)
    cuv = np.array([(j / NT_ * .24, i / m_ * .06) for i in range(m_) for j in range(NT_)])[CQ]
    c_ = bind(add_mesh("Sciagacz_rekawa_" + side, CV, CQ, cuv, M_CUFF, col, sx, cuv), arm, ["przedramie"], np.ones((len(CV), 1)))
    s_ = add_mesh("Rekaw_" + side, SV, SQ, suv, M_SLV[side], col, sx, suv * (.345, .300)); bind(s_, arm, ["przedramie"], np.ones((len(SV), 1)))
    ss = s_.modifiers.new("Wygladzenie", "SUBSURF"); ss.levels = 0; ss.render_levels = 1

    def mir(M3):                                       # odbicie obrotu w płaszczyźnie x=0
        F = Matrix.Diagonal((sx, 1, 1)); return F @ M3 @ F

    def setrot(b, M3, fr):
        pb = arm.pose.bones[b]; r = pb.bone.matrix_local.to_3x3(); pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (r.inverted() @ mir(M3) @ r).to_quaternion(); pb.keyframe_insert("rotation_quaternion", frame=fr)
    arm.rotation_mode = "QUATERNION"
    for fr, ps in POSES.items():
        l = ps["loc"]; arm.location = (l[0] * sx * .001, l[1] * .001, l[2] * .001); arm.keyframe_insert("location", frame=fr)
        arm.rotation_quaternion = mir(ps["obj"]).to_quaternion(); arm.keyframe_insert("rotation_quaternion", frame=fr)
        setrot("dlon", ps["dlon"], fr)
        for f, sp in zip(FN, ps["spread"]):
            for j, a in enumerate(ps[f]): setrot(f"{f}_{j + 1}", (R(Z, sp) if j == 0 else Matrix.Identity(3)) @ R(X, -a), fr)
        k = ps["kciuk"]; setrot("kciuk_1", k[0], fr)
        for j in (1, 2): setrot(f"kciuk_{j + 1}", R(tn, -k[j]), fr)
scene.frame_start, scene.frame_end = 1, 40
scene.timeline_markers.new("grzbiet dloni", frame=1); scene.timeline_markers.new("wnetrze dloni", frame=40)


# =================================================================== 10. światło, kamery, render
def aim(o, t): o.rotation_euler = (Vector(t) - o.location).to_track_quat("-Z", "Y").to_euler()


def area(name, loc, size, power, color=(1, 1, 1), t=(0, 0, 0)):
    l = bpy.data.lights.new(name, "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = size; l.energy = power; l.color = color
    o = bpy.data.objects.new(name, l); o.location = loc; SET.objects.link(o); aim(o, t)


area("Glowne", (-.55, .85, 1.0), (.55, .55), 15, (1, .98, .95)); area("Wypelniajace", (.95, -.1, .8), (.9, .9), 4.5, (.94, .97, 1))
area("Kontra", (.0, .7, -.7), (1.2, .4), 4)
w = bpy.data.worlds.new("Biale tlo"); scene.world = w
if not w.node_tree: w.use_nodes = True
t = w.node_tree; t.nodes.clear(); a, b, mx, lp, ou = [t.nodes.new(n) for n in ("ShaderNodeBackground", "ShaderNodeBackground", "ShaderNodeMixShader", "ShaderNodeLightPath", "ShaderNodeOutputWorld")]
a.inputs[0].default_value = (.93, .96, 1, 1); a.inputs[1].default_value = .42; b.inputs[0].default_value = (1, 1, 1, 1); b.inputs[1].default_value = 1.0
t.links.new(lp.outputs["Is Camera Ray"], mx.inputs[0]); t.links.new(a.outputs[0], mx.inputs[1]); t.links.new(b.outputs[0], mx.inputs[2]); t.links.new(mx.outputs[0], ou.inputs[0])

CAMS = []


def cam(name, loc, target, lens, frame, res, up=None):
    c = bpy.data.cameras.new(name); c.lens = lens; c.clip_start = .01; o = bpy.data.objects.new(name, c); o.location = loc; SET.objects.link(o)
    if up is None: o.rotation_euler = (0, 0, 0)
    else: aim(o, target)
    o["klatka"] = frame; o["res_x"], o["res_y"] = res; CAMS.append(o)


cam("01_grzbiet", (0, 0, .90), None, 36 * 900 / 490, 1, (2000, 1125))
cam("02_wnetrze", (0, 0, .90), None, 36 * 900 / 490, 40, (2000, 1125))
cam("03_perspektywa", (.0, -.40, .62), (0, -.005, .0), 50, 1, (2000, 1125), up=1)
cam("04_detal", (.03, -.02, .34), (-.078, .035, .0), 62, 1, (1600, 1200), up=1)

r = scene.render; r.engine = "CYCLES"; r.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
cy = scene.cycles; cy.samples = 32 if args.podglad else 256; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .012; cy.use_denoising = True; cy.max_bounces = 6
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    for typ in ("OPTIX", "CUDA"):
        try: pr.compute_device_type = typ
        except TypeError: continue
        pr.get_devices()
        if any(d.type == typ for d in pr.devices):
            for d in pr.devices: d.use = d.type == typ
            cy.device = "GPU"; print("GPU:", typ); break
except Exception as e: print("Render na CPU:", e)

scene.frame_set(1); scene.camera = CAMS[0]; r.resolution_x, r.resolution_y = 2000, 1125
tr = sum(len(p.vertices) - 2 for o in bpy.data.objects if o.type == "MESH" for p in o.data.polygons)
print(f"STATYSTYKI trojkaty={tr} kosci_na_reke={len(BONES)}")
os.makedirs(args.out, exist_ok=True); bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, "dlonie.blend"), compress=True); print("ZAPISANO dlonie.blend")
if args.render:
    rd = os.path.join(args.out, "rendery"); os.makedirs(rd, exist_ok=True)
    for o in CAMS:
        if args.kamera and args.kamera not in o.name: continue
        scene.frame_set(o["klatka"]); scene.camera = o; r.resolution_x, r.resolution_y = o["res_x"], o["res_y"]
        r.resolution_percentage = 70 if args.podglad else 100
        r.filepath = os.path.join(rd, o.name + ".png"); bpy.ops.render.render(write_still=True); print("RENDER", r.filepath)
