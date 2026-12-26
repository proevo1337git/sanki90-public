# -*- coding: utf-8 -*-
"""Druga górka: całe osiedle dookoła wielkiej góry. Budowa, podgląd, wypalanie światła i eksport (../dane).
blender -b --factory-startup --python-exit-code 1 --python scena2.py -- [podglad kam=0,1] [wypal] [szybko]
Bloki, drzewa, latarnie i wypalanie są te same co w Osiedle/blender (nic tam nie zmieniamy), inny jest teren i rozstawienie."""
import sys, os, json, math, zlib, tempfile
sys.dont_write_bytecode = True
TU = os.path.dirname(os.path.abspath(__file__)); BL = os.path.join(TU, "..", "..", "Osiedle", "blender"); TMP = os.path.join(tempfile.gettempdir(), "gorka2"); os.makedirs(TMP, exist_ok=True); sys.path[:0] = [TU, BL]
SRC = open(os.path.join(BL, "scena.py"), encoding="utf8").read()
def wez(a, b): i = SRC.index(a); return SRC[i:SRC.index(b, i)]
def rob(s, *zam):
    for a, b in zam: assert s.count(a) == 1, a; s = s.replace(a, b)
    exec(compile(s, "scena.py", "exec"), globals())
rob(SRC[:SRC.index("# ---------------------------------------------------------------- teren")], ('OUT = os.path.join(HERE, "..", "build")', "OUT = TMP"))
import teren2 as T2
rob(wez("def terrain_obj", "TER, _ ="))

# ---------------------------------------------------------------- teren: jeden raster na oba kafle
S, X0, Y0, BY, OX, OY, OS = T2.S, T2.X0, T2.AY, T2.BY, T2.OX, T2.OY, T2.OS; RES = S / G; ZP = round(T2.ZAK / RES); OG = 1536 if FAST else 3072


def cached(name, fn):
    p = os.path.join(OUT, name + ".npz"); src = max(os.path.getmtime(os.path.join(d, f)) for d, f in ((TU, "teren2.py"), (BL, "narzedzia.py")))
    if os.path.exists(p) and os.path.getmtime(p) > src: d = np.load(p); return d["z"], d["A"].astype(np.float32), d["g"].astype(np.float32)
    z, A, g = fn(); np.savez(p, z=z.astype(np.float32), A=A.astype(np.float16), g=(z[:4, :4] * 0 if g is None else g).astype(np.float16)); return z, A, g


zC, AC, gm = cached(f"teren_{G}", lambda: T2.make((2 * G - ZP, G), X0, BY, RES)); log("teren", zC.shape, zC.min(), zC.max()); zo, Ao, _ = cached(f"okolica_{OG}", lambda: T2.make((OG, OG), OX, OY, OS / OG, False)); log("okolica")
z, A = zC[-G:], AC[-G:]; zB, AB = zC[:G], AC[:G]


def ground(x, y):
    i, j = int((y - BY) / RES), int((x - X0) / RES)
    if 0 <= i < len(zC) and 0 <= j < G: return float(zC[i, j])
    return float(zo[np.clip(int((y - OY) / OS * OG), 0, OG - 1), np.clip(int((x - OX) / OS * OG), 0, OG - 1)])


n_ = 1020 if FAST else 1360
TER, _ = terrain_obj("teren", z, A, X0, Y0, S, n_); TEB, _ = terrain_obj("podworko", zB, AB, X0, BY, S, n_, (X0 - 1, Y0 + .02, X0 + S + 1, Y0 + 40)); OKO, _ = terrain_obj("okolica", zo, Ao, OX, OY, OS, 500, (X0 - .42, BY - .42, X0 + S + .42, Y0 + S + .42)); log("siatki terenu")

# ---------------------------------------------------------------- latarnie: na górce stoi tylko jedna, przy ławce na szczycie, reszta dookoła, na płaskim; pierwsze szesc daje flary w obiektywie, piąta (4) jest zepsuta
MAPA = dict(kola=[], pudla=[], auta=[], bloki=[]); kolo = lambda t, x, y, r: MAPA["kola"].append([t, round(x, 3), round(y, 3), r]); pudlo = lambda t, x, y, hx, hy, a=0: MAPA["pudla"].append([t, round(x, 3), round(y, 3), hx, hy, a])
LAMPS = []; lampG = Geo(); PI = math.pi
for kind, x, y, h, yaw, P, c in (("uliczna", 44, -30, 9.6, PI, 7500, SOD), ("uliczna", -36, -62, 9.6, 0, 7000, SOD), ("uliczna", 27, -84, 9.3, PI, 5200, SOD), ("parkowa", -27, -94, 5.6, 0, 1250, SOD), ("uliczna", 47, -4, 9.4, PI, 5600, SOD), ("uliczna", 7.6, 40.4, 8.6, -2.3, 5200, SOD), ("uliczna", -28, -112, 9.3, .2, 5200, SOD),
                              ("uliczna", 31, -144, 9.3, PI - .4, 4800, SOD), ("parkowa", -25, 74, 5.4, 0, 900, SOD), ("uliczna", -52.4, 44, 9.2, PI, 4200, SOD), ("uliczna", -51.4, 3, 9.2, PI, 4600, SOD), ("uliczna", -52.2, -44, 9.2, PI, 4200, SOD), ("uliczna", -58, -101, 9, PI + .6, 3300, SOD), ("parkowa", 43.5, -112.5, 5.2, 0, 1000, SOD),
                              ("uliczna", -25, -164, 9, .7, 3800, SOD), ("uliczna", 53, 24, 9, PI, 4200, SOD), ("parkowa", 52.5, -40, 5, 0, 700, SOD), ("uliczna", 58.5, -84, 9, PI, 3000, SOD), ("parkowa", 9, -176, 5, 0, 800, SOD), ("uliczna", 25, 79, 9, -1.8, 3600, SOD), ("uliczna", -42, 82, 9, PI, 2200, SOD),
                              ("uliczna", 54, -176, 9, 2.4, 2600, SOD), ("uliczna", -86, -118, 9, 1.2, 2200, SOD), ("uliczna", -1, -222, 9, 1.5, 2200, SOD), ("uliczna", 92, -26, 8, PI, 1800, SOD), ("uliczna", -92, 10, 8, 0, 1800, SOD)):
    g, e = obiekty.lamp(kind, h, yaw); gz = ground(x, y); lampG.merge(g, t=(x, y, gz)); LAMPS.append(dict(p=[x + e[0], y + e[1], gz + e[2]], P=P, c=[float(q) for q in c], k=kind, d=[math.cos(yaw), math.sin(yaw)])); kolo("slup", x, y, .12 if kind == "uliczna" else .1)
    li = bpy.data.lights.new("lampa", "POINT"); li.energy = P; li.color = tuple(c); li.shadow_soft_size = .09 if kind == "uliczna" else .11; o = bpy.data.objects.new("lampa", li); o.location = LAMPS[-1]["p"]; COL.objects.link(o)

# ---------------------------------------------------------------- bloki
rob(wez("W, CO =", "ox = 1.7;")); rob(wez("def rnd", "w2 = ["))
w2 = [1.9, 4.2, 14.4, 16.9, 20.3, 22.8, 33.0, 35.4, 38.8]; b2 = [(5.8, 9.1, 12.4), (24.6, 27.9, 31.2)]; s2 = [3.05, 5.7, 12.5, 15.65, 18.6, 21.6, 24.5, 31.3, 34.2, 37.1]; L_ = 41.8
wx = [7.9, 10.4, 13.9, 16.4, 25.4, 27.9, 31.2, 33.6]; b3 = [(.1, 3.3, 6.6), (17.7, 21., 24.3), (35.2, 38.4, 41.7)]; s3 = [6.75, 9.2, 12.1, 15.1, 17.5, 24.4, 26.6, 29.5, 32.4, 35.05]
for nm, a, x, y, h, px, typ, seed, det, base, p in (("wsch1", -90, 66.5, 28, 0, 2048, 0, 21, True, (126, 114, 92), .2), ("wsch2", -90, 64.5, -34, 0, 3072, 1, 22, True, (120, 110, 94), .2), ("wsch3", -90, 67, -98, 0, 2048, 0, 23, True, (112, 108, 100), .2), ("zach1", 90, -69, 14, 0, 2048, 1, 24, True, (122, 108, 88), .18), ("zach2", 90, -70, -46, 0, 2048, 0, 25, True, (116, 112, 102), .2), ("zach3", 90, -69, -104, 0, 2048, 0, 26, True, (126, 112, 90), .2), ("zach4", 90, -73, -186, .5, 1024, 0, 27, False, (112, 104, 92), .2),
                                       ("pld1", 180, -6, -196, 1.5, 2048, 0, 28, True, (124, 112, 92), .24), ("pld2", 180, 46, -200, 1.5, 2048, 1, 29, True, (114, 106, 94), .24), ("pln1", 0, -26, 96, 0, 1536, 0, 30, False, (120, 108, 90), .2), ("pln2", 0, 27, 92, 0, 1536, 0, 31, False, (112, 106, 96), .2)):
    win, bay, sch, sz = ((w2, b2, [w2[3], w2[1]], s2), (wx, b3, [wx[1], wx[5]], s3))[typ]
    put(Block(nm, L_, 10.5, px // (2 if FAST else 1), win, bay, sch, sz, rnd(seed, win, len(bay), p), seed, det, base), rotz(a), (x, y, h), nm); M = rotz(a); q = np.array([M @ v + (x, y, 0) for v in ((0, 0, 0), (L_, 10.5, 0))]); r = [*q.min(0)[:2], *q.max(0)[:2]]; MAPA["bloki"].append([nm] + [round(float(v), 2) for v in r]); pudlo("mur", (r[0] + r[2]) / 2, (r[1] + r[3]) / 2, round((r[2] - r[0]) / 2, 2), round((r[3] - r[1]) / 2, 2))
log("bloki")

# ---------------------------------------------------------------- przyroda
rob(wez("def plant", "br, br2 = T(")); rob(wez("r = np.random.default_rng(3); H = Geo()", "for i, (a, b) in enumerate([(2.2"))


def drzewo(g, x, y, s, yaw, key, r=.24, snow=1.): plant(g, x, y, s, yaw, key, snow); kolo("drzewo", x, y, r)


drzewo(T("brzoza", 4), -21.5, -84, 1.0, .4, "brzoza", .2); drzewo(T("brzoza", 9), 24.5, 4, .95, 2.2, "brzoza2", .2); drzewo(T("lipa", 1), 34.5, -60, 1.0, 0, "lipa", .28); drzewo(T("lipa", 2), -34, -72, .95, 1.2, "lipa2", .28); drzewo(T("lipa", 6), 37, -134, .95, 2, "lipa2", .27); drzewo(T("topola", 3), 60.6, -54, 1.0, 0, "topola", .3); drzewo(T("jablon", 5), 29.5, -106.5, 1.25, .6, "jablon", .2); drzewo(T("jablon", 8), -36.5, -119, 1.05, 2, "jablon", .18)
br, br2, li1, li2, li3, to = T("brzoza", 21, .6), T("brzoza", 22, .6), T("lipa", 23, .62), T("lipa", 24, .62), T("lipa", 25, .62), T("topola", 26, .6)
for i, (x, y, s, g) in enumerate([(-46.5, 27, 1.15, li2), (-44, -30, 1.05, li1), (-43, -142, 1.2, li3), (-31, -178, 1.05, li1), (46.5, -154, 1.2, li2), (58.5, -122, 1.05, li3), (50, 9, 1.1, li1), (46, 60, 1.2, li2), (-42, 66, 1.15, li3), (-17, 86, 1.0, br2), (35, 84, 1.1, li1), (60, 68, 1.0, to), (-52, -164, 1.1, br), (24, -186, 1.0, br2), (-53, -188, 1.1, li2), (-27, -2, .95, br), (45, -70, 1.0, br2), (30, -30, .9, br), (-40, -88, 1.0, br2),
                                      (-84, -58, 1.2, li1), (86, -88, 1.2, li3), (-78, 74, 1.2, li2), (84, 38, 1.1, li1), (-96, -112, 1.2, li3), (70, -160, 1.2, li2), (2, 112, 1.1, li1)]): drzewo(g, x, y, s, i * 1.7, "tlo" if y > -75 else "tlo2", .24, .8)
kr, kr2, kr3 = T("krzak", 1), T("krzak", 2), T("krzak", 3)
for i, (x, y, s) in enumerate([(27.5, -40, 1.7), (-25, -60, 1.6), (-24, -99, 1.4), (33, -90, 1.5), (51.5, -116, 1.6), (-37, -158, 1.5), (24, -160, 1.3), (59.5, -8, 1.6), (59.5, 40, 1.5), (-15.5, 26, 1.1), (15.5, 21, 1.2), (40, 78, 1.6), (-34, 84, 1.5), (56, -188, 1.5)]): plant([kr, kr2, kr3][i % 3], x, y, s, i, "krzaki"); kolo("krzak", x, y, round(.42 * s, 2))


def zywoplot(x0, y0, x1, y1, w, h, s): hedge(x0, y0, x1, y1, w, h, s); pudlo("zywoplot", (x0 + x1) / 2, (y0 + y1) / 2, *((abs(x1 - x0) / 2, .42) if abs(x1 - x0) > abs(y1 - y0) else (.42, abs(y1 - y0) / 2)))
for i, q in enumerate([(63.0, 27, 63.0, 16), (61.6, -36, 61.6, -46), (61.6, -61, 61.6, -72), (63.4, -102, 63.4, -113), (63.4, -125, 63.4, -136), (-66, 18, -66, 28), (-67, -42, -67, -33), (-67, -17, -67, -8), (-66, -74, -66, -65), (-45, -193.4, -35, -193.4), (-22, -193.4, -12, -193.4), (8, -197.4, 19, -197.4), (30, -197.4, 41, -197.4)]): zywoplot(*q, .95, float(r.uniform(.7, .95)), 30 + i)
GEO["zywoplot"] = H
gi, gj = np.nonzero(gm > .45); k = r.choice(len(gi), min(len(gi), 9000), False); pts = [(X0 + (gj[q] + .5) * RES, BY + (gi[q] + .5) * RES, zC[gi[q], gj[q]]) for q in k]
for (cx, cy, n, s) in ((12, -92.5, 30, .6), (-11, -100.5, 26, .5), (22, -70, 20, .5), (-26, -40, 20, .5)): pts += [(cx + a, cy + b, ground(cx + a, cy + b)) for a, b in r.normal(0, s, (n, 2)) * (1, .5)]
GEO["trawa"] = przyroda.grass(pts, 1); log("przyroda")

# ---------------------------------------------------------------- plac zabaw, ławki, auta
D = Geo()
def place(g, x, y, yaw=0., dz=0.): D.merge(g, rotz(yaw), (x, y, ground(x, y) + dz))
def obr(a, b, d): c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return a * c - b * s, a * s + b * c
def hustawka(x, y, a):
    place(obiekty.swing(), x, y, a, -.03)
    for u in (-1.62, 1.62):
        for v in (-.85, .85): p, q = obr(u, v, a); kolo("slup", x + p, y + q, .05)
def trzepak(x, y, a):
    place(obiekty.trzepak(), x, y, a)
    for u in (0, 3.1):
        for v in (0, 2.2): p, q = obr(u, v, a); kolo("trzepak", x + p, y + q, .05)
def lawka(x, y, a): place(obiekty.bench(), x, y, a); pudlo("lawka", x, y, .95, .3, a)
def kosz(x, y, a=0): place(obiekty.bin_(), x, y, a); kolo("slup", x, y, .22)
def bramka(x, y, a):
    """Drewniana bramka z osiedlowego boiska: kantówka 11 cm, z tyłu zastrzały do belki leżącej na ziemi; światło 5 x 2,1 m otwarte w stronę -y."""
    g = Geo(); w, w2, w3 = lin(112, 88, 62), lin(94, 74, 54), lin(124, 104, 80); B, H, D, k = 2.5, 2.1, 1.25, .11
    def belka(p, q, gr, col, obrot=0.):
        p, q = np.array(p, float), np.array(q, float); d = q - p; L = float(np.linalg.norm(d)); d /= L; u = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (0, 1, 0)); u /= np.linalg.norm(u); v = np.cross(d, u); c_, s_ = math.cos(obrot), math.sin(obrot); g.box((p + q) / 2, (gr, gr, L), col, np.stack([u * c_ + v * s_, v * c_ - u * s_, d], 1))
    for i, sx_ in enumerate((-1, 1)):
        belka((sx_ * B, 0, -.25), (sx_ * (B + .012 * i), .015, H), k, (w, w3)[i]); belka((sx_ * B, .05, H - .16), (sx_ * (B + .02), D, .05), .075, w2, .06); belka((sx_ * B, 0, .10), (sx_ * (B + .02), D, .06), .07, w2)
    belka((-B - .10, 0, H + .055), (B + .10, .012, H + .04), k, w3, .02); belka((-B - .12, D, .07), (B + .12, D + .03, .05), .10, w2, .05)
    g.tube([(-B - .08, 0, H + .118), (-1.2, .005, H + .13), (.7, .004, H + .122), (B + .06, .01, H + .108)], [.045, .056, .052, .042], SNOW, 8, squash=.75); g.tube([(-B, D, .13), (0, D + .01, .15), (B, D + .03, .12)], .07, SNOW, 8, squash=.6)
    place(g, x, y, a)
    for u, v, r_ in ((-B, 0, .075), (B, 0, .075), (-B, D, .06), (B, D, .06)): q0, q1 = obr(u, v, a); kolo("slup", x + q0, y + q1, r_)
bramka(-20.5, -129, 91); bramka(20.5, -128, -88)      # w lecie to boisko
hustawka(40.1, -108.45, 0); place(obiekty.climber(), 46.4, -117.6, 20, -.03); pudlo("slup", 46.4, -117.6, 1.0, .85, 20); trzepak(31.5, -98, -12); trzepak(-46, -122, 18); hustawka(-41, -176, 25)
lawka(5.6, 39.6, 0); lawka(36.2, -113.6, 60); lawka(-31, -106, 100); lawka(49, -96, -80); lawka(18, -178.5, 180); lawka(-49.6, -28, 88); kosz(8.6, 39.2); kosz(37.6, -116); kosz(20, -178.6); kosz(-49.8, -25.6)
R2 = T2.smooth_line(T2.ROAD, 40); osx = lambda y: float(np.interp(-y, -R2[:, 1], R2[:, 0])); C = Geo()
for kind, y, da, col, lak, od in (("polonez", 39, 1, None, [.62, .58, .49], 2), ("maluch", 31.5, -1, lin(70, 92, 110), [.10, .19, .30], 3), ("fiat125", 23, 2, lin(120, 40, 30), [.30, .030, .018], 3), ("maluch", 9.5, 0, None, [.70, .64, .50], 1), ("fiat125", -11, -2, None, [.040, .058, .030], 3), ("polonez", -18.5, 1, lin(80, 90, 96), [.13, .17, .20], 3), ("maluch", -26, 0, lin(60, 80, 60), [.08, .15, .08], 3), ("fiat125", -35, 1, lin(160, 150, 130), [.45, .40, .30], 2)):
    x = osx(y) - 3.75; C.merge(obiekty.car(kind, int(abs(x) * 3 + abs(y)), col), rotz(90 + da), (x, y, ground(x, y) - .02)); MAPA["auta"].append([kind, round(x, 2), y, 90 + da, lak, od]); pudlo("auto", x, y, .80, {"maluch": 3.05, "fiat125": 4.22, "polonez": 4.27}[kind] / 2, da)
GEO.update(plac=D, auta=C, latarnie=lampG); rob(wez("mv = m_vcol", "# ---------------------------------------------------------------- szyby")); rob(wez("WA = window_atlas", "# ---------------------------------------------------------------- kamery z fotografii"))

# ---------------------------------------------------------------- kamery: 0 menu, 1 ze szczytu, 2 z dołu, 3 wzdłuż lodu, 4 plac zabaw, 5 z góry
import mathutils
CAMS = {}
for i, (p, t, f) in enumerate((((25, -129, 2.6), (-2, -20, 9.5), .75), ((0, 36.5, None), (0, -60, 2), .62), ((6, -112, None), (0, 0, 9), .62), ((1.7, 20, None), (0, -40, 5), .62), ((24, -120, None), (44, -108, 1), .62), ((-60, -230, 95), (0, -50, 0), .72), ((3, -104, None), (-3, -150, 1), .55), ((-15, -122, None), (-26, -130, .8), .62), ((-3, 30.5, None), (6.5, 40, 18.6), .55), ((.6, 39, None), (0, -20, 8), .6))):
    p = np.array([p[0], p[1], ground(*p[:2]) + 1.3 if p[2] is None else p[2]], float); d = np.array(t, float) - p; d /= np.linalg.norm(d); r_ = np.cross(d, (0, 0, 1)); r_ /= np.linalg.norm(r_); u = np.cross(r_, d); CAMS[i] = dict(C=p.tolist(), R=[r_.tolist(), (-u).tolist(), d.tolist()], f=f)
    cd = bpy.data.cameras.new(f"foto{i}"); cd.sensor_width = 36; cd.lens = 36 * f; cd.clip_end = 900; o = bpy.data.objects.new(f"foto{i}", cd); m = np.eye(4); m[:3, 0], m[:3, 1], m[:3, 2], m[:3, 3] = r_, u, -d, p; o.matrix_world = mathutils.Matrix(m.tolist()); COL.objects.link(o)
if "podglad" in ARG: rob(wez('if "podglad" in ARG:', 'if "wypal" in ARG:'))
if "wypal" in ARG:
    bg.inputs[1].default_value = 1.5      # łuna nad osiedlem: bez niej wierzch górki byłby czarny
    import wypalanie; ARG.append("surowe"); wypalanie.run(globals()); DST = os.path.join(HERE, "..", "dane")
    # --- drugi kafel: wypał jak w Gra/narzedzia/podworko.py; pas pod kaflem stoku przepisany z niego piksel w piksel
    im = bpy.data.images.new("w", G, G, float_buffer=True, is_data=True); o = TEB; o.data.uv_layers["atlas"].active_render = True
    for m in o.data.materials: nd = m.node_tree.nodes.new("ShaderNodeTexImage"); nd.image = im; m.node_tree.nodes.active = nd
    for q in bpy.context.view_layer.objects: q.select_set(False)
    o.select_set(True); bpy.context.view_layer.objects.active = o; sc.cycles.samples = 40 if FAST else 192; bpy.ops.object.bake(type="DIFFUSE", target="IMAGE_TEXTURES", uv_layer="atlas", use_clear=True)
    a = np.empty(G * G * 4, np.float32); im.pixels.foreach_get(a); a = np.nan_to_num(a.reshape(G, G, 4)[..., :3]).copy(); ter = np.load(os.path.join(OUT, "teren.npy")).astype(np.float32); a[-ZP:] = ter[:ZP]; lum = a.max(-1); s = float(np.percentile(lum[lum > 0], 99.95)); rng = np.random.default_rng(1); e = np.clip(np.floor(np.clip(a / s, 0, 1) ** (1 / 3) * 255 + rng.random((G, G, 1)).astype(np.float32)), 0, 255) / 255
    by = bpy.data.images.new("b", G, G, is_data=True); f = np.ones((G, G, 4), np.float32); f[..., :3] = e; by.pixels.foreach_set(f.ravel()); by.file_format = "WEBP"; p = os.path.join(DST, "podworko.webp"); by.filepath_raw = p; by.save(filepath=p, quality=94); log("podworko, skala", s, f"{os.path.getsize(p) / 1e6:.1f} MB")
    # --- siatka drugiego kafla i nawierzchnia obu (jasność podłoża dla tarcia)
    PN, PK = 544, 680; zb = blur(zB, G / PN * .45); f = np.clip(np.linspace(0, G, PN + 1) - .5, 0, G - 1.001); i = f.astype(int); fr = f - i; h = zb[i] * (1 - fr)[:, None] + zb[i + 1] * fr[:, None]; h = h[:, i] * (1 - fr) + h[:, i + 1] * fr; lo, hi = float(h.min()), float(h.max()); Hq = np.round((h - lo) / (hi - lo) * 65535).astype(np.uint16)
    dl = lambda a: np.ascontiguousarray(np.diff(a, axis=0, prepend=np.zeros((1, a.shape[1]), a.dtype))); ix = np.linspace(0, G, PK + 1).astype(int); pole = lambda L: np.add.reduceat(np.add.reduceat(L, ix[:-1], 0), ix[:-1], 1) / np.outer(np.diff(ix), np.diff(ix)); u8 = lambda a: np.round(np.clip(a, 0, 1) * 255).astype(np.uint8)
    d = dl(Hq); czesci = [zlib.compress((d & 255).astype(np.uint8).tobytes() + (d >> 8).astype(np.uint8).tobytes(), 9)] + [zlib.compress(dl(u8(pole(q))).tobytes(), 9) for q in (AB.mean(-1), A.mean(-1), gm[-G:])]
    open(os.path.join(DST, "podworko.bin"), "wb").write(b"".join(czesci)); json.dump(dict(x0=X0, y0=BY, s=S, n=PN, lo=lo, hi=hi, nn=PK, sw=s, h=len(czesci[0]), cz=[len(c) for c in czesci], dziura=[X0 - 6, Y0 + 1.2, X0 + S + 6, Y0 + S + 6]), open(os.path.join(DST, "podworko.json"), "w"))
    os_ = []; R2 = T2.smooth_line(T2.ROAD, 60); dd = np.r_[0, np.cumsum(np.hypot(*np.diff(R2, axis=0).T))]
    for t in np.arange(0, dd[-1], 6.0): os_ += [round(float(np.interp(t, dd, R2[:, 0])), 2), round(float(np.interp(t, dd, R2[:, 1])), 2)]
    MAPA.update(droga=os_, wejscia=[[round(q, 2) for q in p] for p in ENT], lod=T2.LOD, sko=[*T2.SKO], latarnie=[[round(l["p"][0], 2), round(l["p"][1], 2)] for l in LAMPS]); json.dump(MAPA, open(os.path.join(DST, "mapa.json"), "w")); log("gotowe")
