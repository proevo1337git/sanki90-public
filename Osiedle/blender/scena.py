# -*- coding: utf-8 -*-
"""Osiedle zimą - budowa, podgląd, wypalanie światła (Cycles) i eksport do three.js.
blender -b --factory-startup --python scena.py -- [podglad] [wypal] [szybko] [kam=0,1,3]"""
import bpy, sys, os, math, json, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from narzedzia import *
import teren, przyroda, obiekty
from budynki import Block, m_panes, window_atlas, FH, Z0

ARG = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["podglad"]
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "..", "build"); os.makedirs(OUT, exist_ok=True)
FAST = "szybko" in ARG; G = 2048 if FAST else 4096; t0 = time.time()
log = lambda *a: print(f"[{time.time() - t0:6.1f}s]", *a, flush=True)
SOD = np.array([1.0, .655, .375])

bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; COL = sc.collection
pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
for d in pr.devices: d.use = d.type == "OPTIX"
sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"; sc.cycles.max_bounces = 6; sc.cycles.diffuse_bounces = 5; sc.cycles.sample_clamp_indirect = 4; sc.cycles.use_light_tree = True; sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False
sc.view_settings.view_transform = "Standard"

# ---------------------------------------------------------------- teren
def cached(name, fn):
    p = os.path.join(OUT, name + ".npz")
    src = max(os.path.getmtime(os.path.join(HERE, f)) for f in ("teren.py", "narzedzia.py"))
    if os.path.exists(p) and os.path.getmtime(p) > src: d = np.load(p); return d["z"], d["A"], d["g"]
    z, A, g = fn(); np.savez(p, z=z.astype(np.float32), A=A.astype(np.float16), g=g.astype(np.float16)); return z, A, g


def mk_c(): _, _, z, A, g = teren.make(G, teren.X0, teren.Y0, teren.S); return z, A, g
OX, OY, OS = -125., -150., 300.
OG = 1536 if FAST else 3072


def mk_o(): _, _, z, A, r = teren.make(OG, OX, OY, OS, False); return z, A, z[:4, :4] * 0
z, A, gm = cached(f"teren_{G}", mk_c); log("teren srodek", z.min(), z.max()); zo, Ao, _ = cached(f"okolica_{OG}", mk_o); log("teren okolica")
X0, Y0, S = teren.X0, teren.Y0, teren.S


def ground(x, y):
    i, j = (y - Y0) / S * G - .5, (x - X0) / S * G - .5
    if 0 <= i < G - 1 and 0 <= j < G - 1: return float(z[int(round(i)), int(round(j))])
    i, j = int((y - OY) / OS * OG), int((x - OX) / OS * OG); return float(zo[np.clip(i, 0, OG - 1), np.clip(j, 0, OG - 1)])


def terrain_obj(name, zz, AA, x0, y0, size, n, hole=None):
    N = len(zz); res = size / N; q = np.linspace(0, N, n + 1); zp = np.pad(zz, ((0, 1), (0, 1)), mode="edge"); k = max(1, N // n // 2); zb = blur(zz, k * .7) if k > 1 else zz; zp = np.pad(zb, ((0, 1), (0, 1)), mode="edge")
    f = np.clip(q - .5, 0, N - 1.001); i0 = f.astype(int); fr = f - i0; a = zp[i0] * (1 - fr)[:, None] + zp[i0 + 1] * fr[:, None]; h = a[:, i0] * (1 - fr) + a[:, i0 + 1] * fr
    xs = q * res; X, Y = np.meshgrid(x0 + xs, y0 + xs); V = np.stack([X, Y, h], -1).reshape(-1, 3).astype(np.float32); idx = np.arange((n + 1) ** 2).reshape(n + 1, n + 1); F = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
    if hole: hx0, hy0, hx1, hy1 = hole; c = V[F].mean(1); F = F[~((c[:, 0] > hx0) & (c[:, 0] < hx1) & (c[:, 1] > hy0) & (c[:, 1] < hy1))]
    me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, 4, dtype=np.int32)); me.update(calc_edges=True)
    uv = ((V[:, :2] - (x0, y0)) / size).astype(np.float32); me.uv_layers.new(name="atlas").data.foreach_set("uv", uv[F.ravel()].ravel()); me.shade_smooth()
    dy, dx = np.gradient(zz, res); nn = np.stack([-dx, -dy, np.ones_like(dx)], -1); nn /= np.linalg.norm(nn, axis=2, keepdims=True); ia, inn = image(name + "_a", AA.astype(np.float32)), image(name + "_n", nn)

    def b(n):
        u = n("ShaderNodeUVMap", uv_map="atlas").outputs[0]
        return n("ShaderNodeBsdfDiffuse", {0: n("ShaderNodeTexImage", {0: u}, image=ia, extension="EXTEND").outputs[0], "Normal": n("ShaderNodeTexImage", {0: u}, image=inn, extension="EXTEND").outputs[0]}).outputs[0]
    me.materials.append(material(name, b)); o = bpy.data.objects.new(name, me); COL.objects.link(o); return o, h


TER, _ = terrain_obj("teren", z, A, X0, Y0, S, 1020 if FAST else 1360); OKO, _ = terrain_obj("okolica", zo, Ao, OX, OY, OS, 500, (X0 + .3, Y0 + .3, X0 + S - .3, Y0 + S - .3)); log("siatki terenu")

# ---------------------------------------------------------------- latarnie
LAMPS = []; lampG = Geo()
for kind, x, y, h, yaw, P, c in (("uliczna", 39.7, -15.6, 9.1, 0, 3300, SOD), ("uliczna", 40.3, -34.5, 9, .1, 3300, SOD), ("uliczna", 25, -58.5, 9, 1.5, 4600, SOD), ("uliczna", 50.6, -1.2, 7.6, math.pi, 1500, SOD * (1, .95, .9)), ("parkowa", 20.4, -5.6, 6.9, 0, 900, SOD), ("parkowa", -12.4, -.5, 5.0, 0, 520, SOD),
                              ("uliczna", -38, -34, 8, 1.2, 1500, SOD), ("uliczna", 52, 34, 8, 3.1, 1500, SOD), ("uliczna", 74, 12, 8, 1.5, 900, SOD), ("uliczna", 12, -72, 8, 1.9, 1300, SOD), ("uliczna", -45, 18, 8, 0, 1200, SOD), ("parkowa", -30, -12, 4.7, 0, 420, SOD)):
    g, e = obiekty.lamp(kind, h, yaw); gz = ground(x, y); lampG.merge(g, t=(x, y, gz)); LAMPS.append(dict(p=[x + e[0], y + e[1], gz + e[2]], P=P, c=[float(q) for q in c], k=kind, d=[math.cos(yaw), math.sin(yaw)]))
    li = bpy.data.lights.new("lampa", "POINT"); li.energy = P; li.color = tuple(c); li.shadow_soft_size = .09 if kind == "uliczna" else .11; o = bpy.data.objects.new("lampa", li); o.location = LAMPS[-1]["p"]; COL.objects.link(o)

# ---------------------------------------------------------------- bloki
W, CO = (1, .70, .38), (.80, 1.0, .72); PANES = []; GEO = {}; ATL = []; ENT = []


def put(b, M, t, key):
    b.at.build(COL, M, t); ATL.append(b.at); g = Geo(); g.merge(b.g, M, t); GEO[key] = g
    for P, c, col, st in b.panes: PANES.append((P @ M.T + np.array(t), c, col * st))
    for q in getattr(b, "lamp", []):
        p = M @ np.array(q) + np.array(t); ENT.append(p.tolist()); li = bpy.data.lights.new("wejscie", "POINT"); li.energy = 26; li.color = (1, .60, .32); li.shadow_soft_size = .06; o = bpy.data.objects.new("wejscie", li); o.location = p; COL.objects.link(o)


ox = 1.7; wx = [9.59, 12.14, 15.55, 18.07, 27.12, 29.57, 32.86, 35.29]; wl = [v - ox for v in wx]; r1 = lambda v: round(v - ox, 1)
lit = {(r1(27.12), 3): (W, 1.5), (r1(32.86), 1): (W, .22), (r1(27.12), 1): ((1, .55, .25), .05), (r1(9.59), 2): (W, .8), ("b0p", 3): (W, 1.3), ("b0l", 2): (W, 1.5), ("b0l", 0): (W, .5), ("b1l", 2): (W, 1.7), ("b1p", 2): ((1, .80, .50), 2.6), ("b2l", 3): (CO, 1.5), ("b2p", 3): (W, 1.7), ("b2p", 1): (W, 1.1)}
blk = Block("blok", 41.8, 10.5, 4096 if not FAST else 2048, wl, [(1.79 - ox, 5.0 - ox, 8.33 - ox), (19.37 - ox, 22.65 - ox, 25.97 - ox), (36.87 - ox, 40.13 - ox, 43.42 - ox)], [wl[1], wl[5]], [v - ox for v in (8.45, 10.87, 13.85, 16.8, 19.25, 26.08, 28.35, 31.2, 34.07, 36.75)], lit, 3)
for x, zz, yy in ((26.35 - ox, 3, .9), (26.35 - ox, 2, .8), (22.75 - ox, 1, .3), (40.2 - ox, 2, .4)): blk.dish(x, Z0 + FH * zz + 1.45 - (zz < 3 and x < 22) * .2, r=.40, yaw=yy)
put(blk, np.eye(3), (ox, 0, 0), "blok"); log("blok glowny")


def rnd(seed, wins, nb, p=.16):
    r = np.random.default_rng(seed); o = {}
    for f in range(4):
        for x in wins:
            if r.random() < p: o[(round(x, 1), f)] = ((1, r.uniform(.6, .8), r.uniform(.3, .55)), r.uniform(.4, 1.5))
        for i in range(nb):
            for h in "lp":
                if r.random() < p * 1.3: o[(f"b{i}{h}", f)] = ((1, r.uniform(.62, .85), r.uniform(.32, .6)), r.uniform(.5, 1.8))
    return o


w2 = [1.9, 4.2, 14.4, 16.9, 20.3, 22.8, 33.0, 35.4, 38.8]; b2 = [(5.8, 9.1, 12.4), (24.6, 27.9, 31.2)]; s2 = [3.05, 5.7, 12.5, 15.65, 18.6, 21.6, 24.5, 31.3, 34.2, 37.1]
for nm, M, t, size, seed, det, base, p in (("prawy", rotz(-90), (57.2, -3, -.32), 3072, 11, True, (126, 114, 92), .14), ("dalszy", rotz(0), (58, 22, 0), 2048, 12, True, (120, 116, 108), .2), ("boczny", rotz(90), (-1, 14, 0), 1024, 13, False, (121, 113, 99), .2), ("tylny", rotz(0), (15, 50, 0), 1024, 14, False, (112, 104, 92), .2), ("poludniowy", rotz(180), (52, -98, 0), 1536, 15, False, (120, 108, 90), .22), ("zachodni", rotz(90), (-62, -44, 0), 1536, 16, False, (120, 108, 90), .22), ("zachodni2", rotz(90), (-66, 8, 0), 1024, 17, False, (112, 104, 92), .2)):
    put(Block(nm, 41.8 if nm != "dalszy" else 40, 10.5, size // (2 if FAST else 1), w2, b2, [w2[3], w2[1]] if nm != "dalszy" else [w2[3]], s2, rnd(seed, w2, 2, p), seed, det, base), M, t, nm)
log("bloki")

# ---------------------------------------------------------------- przyroda
def plant(g, x, y, s=1., yaw=0., key="drzewa", snow=1., dz=0.):
    GEO.setdefault(key, Geo()).merge(przyroda.snowy(g, snow, int(abs(x * 7 + y))) if snow else g, rotz(math.degrees(yaw)) * s, (x, y, ground(x, y) + dz)); GEO[key].N[-1] /= np.linalg.norm(GEO[key].N[-1], axis=1, keepdims=True) + 1e-9; GEO[key].R[-1] = GEO[key].R[-1] * s
T = przyroda.tree
br, br2 = T("brzoza", 4), T("brzoza", 9); li1, li2, li3 = T("lipa", 1), T("lipa", 2), T("lipa", 6); to = T("topola", 3); ja, ja2 = T("jablon", 5), T("jablon", 8); kr, kr2, kr3 = T("krzak", 1), T("krzak", 2), T("krzak", 3); ml = T("mlode", 1)
plant(br, 17.4, -4.5, 1.0, .4, "brzoza"); plant(br2, 8.8, -33, 1.0, 2.2, "brzoza2"); plant(li1, 4.3, -25.8, 1.0, 0, "lipa"); plant(li2, -7.0, -24, .95, 1.2, "lipa2"); plant(li3, -2.1, -4.2, .85, 2, "lipa2"); plant(to, 52.4, 1.8, 1.0, 0, "topola"); plant(ja, 39, -3.9, 1.3, .6, "jablon"); plant(ja2, .5, -8.5, 1.0, 2, "jablon")
plant(kr, 22.4, -4.9, 2.0, 0, "krzaki", 1.); plant(kr2, 25.3, -3.0, 1.1, 1, "krzaki"); plant(ml, 1.2, -10.6, 1, 0, "krzaki", .6); plant(ml, 5.1, -27.4 + 3, 1, 2, "krzaki", .6)
br, br2, li1, li2, li3, to = T('brzoza', 21, .6), T('brzoza', 22, .6), T('lipa', 23, .62), T('lipa', 24, .62), T('lipa', 25, .62), T('topola', 26, .6)
for i, (x, y, s, g) in enumerate([(56.5, 8, 1.15, li2), (62, 15, 1.0, li1), (48, 16, 1.2, li3), (-16, -9, 1.1, li1), (-19, -20, 1.25, li3), (-26, 3, 1.2, li2), (-14, 20, 1.2, li1), (-34, -26, 1.2, li2), (-6, -62, 1.1, li3), (28, -76, 1.2, li2), (56, -70, 1.1, li1), (70, 6, .9, br2), (-42, -8, 1.1, br), (-30, -52, 1.2, li1), (6, -70, 1.0, br2), (44, 22, 1.0, to), (-9, 34, .9, br)]): plant(g, x, y, s, i * 1.7, "tlo" if i % 2 else "tlo2", .8)
r = np.random.default_rng(3); H = Geo()


def hedge(x0, y0, x1, y1, w=.8, h=.75, seed=0):
    L = math.hypot(x1 - x0, y1 - y0); a = math.degrees(math.atan2(y1 - y0, x1 - x0)); H.merge(przyroda.hedge(L, w, h, seed), rotz(a), (x0, y0, ground((x0 + x1) / 2, (y0 + y1) / 2) - .02))
for i, (a, b) in enumerate([(2.2, 7.6), (14.6, 16.6), (18.4, 20.8), (23.2, 28.0), (32.2, 35.6), (36.4, 38.2), (40.2, 43.4)]): hedge(a, -2.0, b, -2.0 + r.normal(0, .1), .85, r.uniform(.6, .9), i)
hedge(54.6, -5, 54.6, -17, 1.0, .95, 20); hedge(54.6, -20.5, 54.6, -27, 1.0, .95, 21); hedge(-7, -9, -7, -20, .9, .9, 22); hedge(44.2, 3, 48, 4.5, .9, .9, 23)
GEO["zywoplot"] = H
for i in range(9): plant([kr, kr2, kr3][i % 3], *[(8.9, -1.6), (17, -2.6), (29, -3.3), (36.1, -2.9), (43.2, -4.1), (52, -2.5), (56.0, -36), (-5, -7.5), (24.4, -2.1)][i], r.uniform(.8, 1.5), i, "krzaki")
gi, gj = np.nonzero(gm > .45); k = r.choice(len(gi), min(len(gi), 9000), False); pts = [(X0 + (gj[q] + .5) * S / G, Y0 + (gi[q] + .5) * S / G, z[gi[q], gj[q]]) for q in k]
for (cx, cy, n, s) in ((20.6, -33.2, 34, .45), (21.9, -32.9, 16, .3), (24, -35, 10, .5)): pts += [(cx + a, cy + b, ground(cx + a, cy + b)) for a, b in r.normal(0, s, (n, 2)) * (1, .5)]
GEO["trawa"] = przyroda.grass(pts, 1); g2 = przyroda.grass([p for p in pts[-60:]] * 2, 2, .19); GEO["trawa"].merge(g2); log("przyroda")

# ---------------------------------------------------------------- plac zabaw, auta
D = Geo()
def place(g, x, y, yaw=0., dz=0.): D.merge(g, rotz(yaw), (x, y, ground(x, y) + dz))
place(obiekty.swing(), 34.6, -7.8, 3, -.03); place(obiekty.climber(), 38.4, -12.7, 4, -.03); place(obiekty.trzepak(), 31.6, -21.9, -17); place(obiekty.bench(), 26.2, -5.2, 0); place(obiekty.bench(), -4.5, -14, 90); place(obiekty.bench(), -12, -15, 80); place(obiekty.bin_(), 9.7, -5.7); place(obiekty.bin_(), 44.2, -5.0, 90)
place(obiekty.swing(), -9.5, -11.5, 80, -.03); place(obiekty.trzepak(), -14, -26, 20)
for x, y in ((1.2, -10.6), (5.1, -24.4)): place(obiekty.stakes(), x, y)
C = Geo()
for kind, x, y, a, col in (("maluch", 48.4, -2.6, 90, None), ("fiat125", 48.5, -10.6, 91, None), ("polonez", 48.45, -15.9, 90, None), ("fiat125", 48.6, -24.6, 89, lin(120, 40, 30)), ("maluch", 48.5, -29.6, 91, lin(70, 92, 110)), ("polonez", 50, 14, 80, lin(80, 90, 96)), ("maluch", 60, 15.5, 5, lin(60, 80, 60)), ("polonez", 68, 15.5, -4, None), ("fiat125", 41, 30, 85, lin(160, 150, 130))): C.merge(obiekty.car(kind, int(x * 3 + abs(y)), col), rotz(a), (x, y, ground(x, y) - .02))
GEO.update(plac=D, auta=C, latarnie=lampG)

mv = m_vcol("wierzcholki"); GOB = {}
for k, g in GEO.items(): GOB[k] = g.blender("g_" + k, mv, COL); print("  ", k, g.n, sum(len(f) for f in g.F))
log("drobnica: wierzcholkow", sum(g.n for g in GEO.values()))

# ---------------------------------------------------------------- szyby
WA = window_atlas(1024 if FAST else 2048); wim = image("wnetrza", WA)
me = bpy.data.meshes.new("szyby"); V = np.concatenate([p for p, _, _ in PANES]); n = len(PANES); me.from_pydata(V.tolist(), [], np.arange(4 * n).reshape(-1, 4).tolist())
U = np.array([[(c % 4 + a * .992 + .004) / 4, (c // 4 + b * .992 + .004) / 4] for _, c, _ in PANES for a, b in ((0, 0), (1, 0), (1, 1), (0, 1))], np.float32); me.uv_layers.new(name="UVMap").data.foreach_set("uv", U.ravel())
pc = np.repeat(np.array([c for _, _, c in PANES]), 4, 0); me.color_attributes.new("kolor", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[pc, np.ones(4 * n)].astype(np.float32).ravel()); me.materials.append(m_panes("szyby", wim, 1.0)); po = bpy.data.objects.new("szyby", me); COL.objects.link(po); log("szyb", n)

# ---------------------------------------------------------------- niebo
w = bpy.data.worlds.new("noc"); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); N = nt.nodes.new; tc = N("ShaderNodeTexCoord"); sx = N("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Generated"], sx.inputs[0]); cr = N("ShaderNodeValToRGB"); nt.links.new(sx.outputs[2], cr.inputs[0]); cr.color_ramp.elements[0].color = (.098, .086, .080, 1); cr.color_ramp.elements[1].color = (.066, .069, .080, 1); cr.color_ramp.elements[1].position = .6; bg = N("ShaderNodeBackground"); nt.links.new(cr.outputs[0], bg.inputs[0]); ow = N("ShaderNodeOutputWorld"); nt.links.new(bg.outputs[0], ow.inputs[0]); bg.inputs[1].default_value = 1.0

# ---------------------------------------------------------------- kamery z fotografii
CAMS = {int(k): v for k, v in json.load(open(os.path.join(HERE, "kamery.json"))).items()}
for i, c in CAMS.items():
    R = np.array(c["R"]); cd = bpy.data.cameras.new(f"foto{i}"); cd.sensor_width = 36; cd.lens = 36 * c["f"]; cd.clip_end = 600; o = bpy.data.objects.new(f"foto{i}", cd); m = np.eye(4); m[:3, 0] = R[0]; m[:3, 1] = -R[1]; m[:3, 2] = -R[2]; m[:3, 3] = c["C"]; import mathutils; o.matrix_world = mathutils.Matrix(m.tolist()); COL.objects.link(o)

if "podglad" in ARG:
    sc.render.resolution_x, sc.render.resolution_y = 1600, 900; sc.cycles.samples = 48; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"; sc.view_settings.exposure = .6; sc.render.image_settings.file_format = "JPEG"
    for i in [int(q) for a in ARG if a.startswith("kam=") for q in a[4:].split(",")] or [0]: sc.camera = bpy.data.objects[f"foto{i}"]; sc.render.filepath = os.path.join(OUT, f"podglad{i}.jpg"); bpy.ops.render.render(write_still=True); log("podglad", i)
if "wypal" in ARG:
    import wypalanie; wypalanie.run(globals())
