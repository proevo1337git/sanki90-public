# -*- coding: utf-8 -*-
"""Zabudowa w oddali: 11-piętrowe wieżowce i kopie bliższych bloków, światło liczone w Cycles tak samo jak dla bliskich bloków.
1) blender -b --factory-startup --python-exit-code 1 --python wieze.py -- [szybko] [wieze] [kopie] [tylko=1,3]   -> surowe obrazy w %TEMP%/wieze (albo WIEZE_TMP)
2) python wieze.py                                                                                              -> ../dane/wieza_*.webp
Elewacja to rzut prostokątny prawdziwej geometrii (ramy, parapety, loggie, balustrady), a boki i stropy loggii, daszki, gzymsy i nadbudówki mają osobne wypalenie.
wieza_siatka.webp to obraz 1x1 z dodatkowym blokiem RIFF "SIAT" (siatki, współrzędne tekstur, barwy szyb), czyta go src/oddal.js."""
import sys, os, math, json, zlib, time, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); OS = os.path.join(HERE, "..", "..", "Osiedle"); DANE = os.path.join(HERE, "..", "dane"); TMP = os.environ.get("WIEZE_TMP") or os.path.join(tempfile.gettempdir(), "wieze"); os.makedirs(TMP, exist_ok=True)
sys.dont_write_bytecode = True
try: import bpy
except ImportError: bpy = None
t0 = time.time(); log = lambda *a: print(f"[{time.time() - t0:6.1f}s]", *a, flush=True)

FH, Z0, N = 2.8, 1.35, 11; ZT = Z0 + FH * N; H = ZT + .95
SW, SG, SP = .62, 2.6, 1.0                              # skale zapisu: ściana, szyby, balustrady
SER = {"o": 3.0, "w": 3.6, "k": 2.5, "x": 2.2, "S": 2.7, "L": 3.9, "P": 3.9, "Q": 3.9}
YO = {"L": (0., 1.2), "P": (-1.15, 0.), "Q": (-.5, .75)}
# wieżowiec: x, z, długość, głębokość, obrót, ziarno, front, szczyty, barwa płyt, loggie, balustrady, nadbudówki, szczyt (0 płyta, 1 docieplony blachą, 2 łaty styropianu), numer
RUDY, ZIEL, NIEB, OCHR, SZAR, BRAZ, BIEL, BORD = (92, 58, 46), (50, 64, 54), (58, 68, 82), (124, 100, 64), (98, 96, 90), (74, 56, 44), (150, 144, 130), (78, 42, 40)
WIEZE = [(-8, 136, 25, 14, 0, 1, "LowSwoL", "xokx", (122, 112, 96), (208, 186, 140), (RUDY, "blacha"), 1, 0, "14"),
         (-60, 137, 62, 12.5, 6, 2, "oPSoowPSwooPSo" + "wPSo", "xkx", (104, 98, 90), (196, 188, 168), (ZIEL, "plyta"), 3, 2, "8"),
         (31, 139, 25, 14, 0, 3, "oPwSwPo", "xokx", (146, 134, 112), (212, 196, 158), (SZAR, "szklo"), 1, 2, "12"),
         (66, 141, 25, 14, 0, 4, "LLoSoLL", "xookx", (100, 98, 94), (200, 176, 120), (NIEB, "blacha"), 1, 1, "10"),
         (-114, 62, 62, 12.5, 90, 5, "oLSLooLSLooLSLo", "xkx", (134, 120, 96), (206, 180, 126), (OCHR, "prety"), 3, 0, "6"),
         (-112, 8, 25, 14, 90, 6, "oQwSwQo", "xokx", (150, 144, 128), (198, 190, 170), (BORD, "plyta"), 1, 0, "4"),
         (-116, 128, 25, 14, 20, 7, "LowSwoL", "xokx", (104, 98, 88), (204, 182, 132), (ZIEL, "blacha"), 1, 1, "16"),
         (-98, -88, 62, 12.5, 90, 8, "wQSQwwQSQwwQSQw", "xkx", (126, 114, 94), (208, 192, 150), (NIEB, "plyta"), 3, 1, "3"),
         (-60, -98, 25, 14, 0, 9, "oPwSwPo", "xokx", (142, 126, 98), (202, 178, 124), (RUDY, "plyta"), 1, 0, "5"),
         (-12, -104, 62, 12.5, 0, 10, "oLSooLoSoLooSLo", "xkx", (108, 104, 96), (210, 188, 138), (BRAZ, "blacha"), 3, 2, "7"),
         (40, -110, 25, 14, 0, 11, "LLoSoLL", "xookx", (118, 108, 92), (198, 190, 172), (ZIEL, "szklo"), 1, 0, "9"),
         (92, -96, 62, 12.5, -8, 12, "oPSoowPSwooPSowPSo", "xkx", (148, 140, 122), (206, 184, 130), (SZAR, "prety"), 3, 1, "11"),
         (152, -78, 25, 14, 90, 13, "oQwSwQo", "xokx", (106, 98, 84), (200, 178, 128), (OCHR, "plyta"), 1, 0, "13"),
         (156, -12, 62, 12.5, 90, 14, "oLSLooLSLooLSLo", "xkx", (128, 118, 100), (208, 194, 154), (BORD, "blacha"), 3, 0, "15"),
         (150, 50, 25, 14, 90, 15, "LowSwoL", "xokx", (146, 132, 106), (204, 180, 124), (ZIEL, "plyta"), 1, 2, "17"),
         (148, 104, 62, 12.5, 78, 16, "wQSQwwQSQwwQSQw", "xkx", (102, 98, 90), (198, 188, 164), (RUDY, "prety"), 3, 0, "19")]
# pomalowane piony: numer wieżowca -> (rodzaje kolumn, barwa)
AKCENT = {2: ("S", (134, 114, 88)), 4: ("S", (150, 142, 124)), 5: ("S", (92, 80, 66)), 6: ("w", (118, 104, 84)), 8: ("SQ", (150, 140, 118)), 9: ("oS", (112, 96, 74)), 10: ("S", (142, 128, 100)), 12: ("S", (96, 104, 104)), 14: ("S", (144, 128, 100)), 15: ("S", (104, 84, 64)), 16: ("wS", (124, 112, 92))}
# bloki z Osiedla widoczne tylko z daleka, wypalane na nowo w większej rozdzielczości: źródło, bok, barwa płyt, balustrady, ziarno
ZAMIANA = [("poludniowy", 2048, (124, 112, 90), (ZIEL, BRAZ, RUDY), 41), ("zachodni", 1536, (120, 110, 92), (BRAZ, OCHR, ZIEL), 42), ("zachodni2", 1536, (112, 106, 96), (SZAR, NIEB, ZIEL), 43), ("boczny", 1536, (122, 112, 96), (BORD, ZIEL, SZAR), 44)]
# kopie: źródło, x, z, obrót, bok wypalanej tekstury, barwa płyt, barwy balustrad, ziarno
KOPIE = [("poludniowy", -32, 103, 0, 2048, (122, 112, 92), (RUDY, BRAZ, OCHR), 31), ("zachodni", -84, 101, 0, 1536, (114, 108, 98), (ZIEL, SZAR, NIEB), 32), ("zachodni2", 90, 79, 180, 2048, (118, 108, 92), (BRAZ, ZIEL, BORD), 33), ("poludniowy", 100, 122, 0, 1536, (110, 104, 94), (NIEB, SZAR, BIEL), 34),
         ("boczny", -101, -30, 0, 1024, (120, 112, 96), (OCHR, BRAZ, RUDY), 35), ("tylny", 122, -52, 90, 1024, (116, 110, 98), (BORD, SZAR, ZIEL), 36), ("boczny", 121, 20, 180, 1536, (112, 104, 90), (ZIEL, OCHR, RUDY), 37)]
GRA = (-7., 57., .6, 60.)                               # teren gry: x0, x1, z0, z1
FPX = 1330.                                             # piksele na radian, na które liczona jest gęstość tekstur


def rect_dist(p): return math.hypot(max(GRA[0] - p[0], 0, p[0] - GRA[1]), max(-GRA[3] - p[1], 0, p[1] + GRA[2]))


def widac(c, n): return max((np.dot(np.array([x, -z]) - c, n) / np.linalg.norm(np.array([x, -z]) - c)) for x in GRA[:2] for z in GRA[2:])


# ================================================================ część 1: Blender
if bpy:
    sys.path.insert(0, os.path.join(OS, "blender"))
    from narzedzia import *
    import budynki
    from budynki import Block, window_atlas, m_facade
    ARG = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; FAST = "szybko" in ARG; TY = [int(q) for a in ARG if a.startswith("tylko=") for q in a[6:].split(",")]; CO = [a for a in ARG if a in ("wieze", "kopie")] or ["wieze", "kopie"]
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; COL = sc.collection
    pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "OPTIX"
    sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"; sc.cycles.max_bounces = 6; sc.cycles.diffuse_bounces = 5; sc.cycles.transparent_max_bounces = 4; sc.cycles.sample_clamp_indirect = 4; sc.cycles.use_light_tree = True; sc.cycles.caustics_reflective = sc.cycles.caustics_refractive = False; sc.view_settings.view_transform = "Standard"
    M_ = json.load(open(os.path.join(OS, "dane", "scena.json"))); BIN = open(os.path.join(OS, "dane", "scena.bin"), "rb").read()

    def buf(n):
        m = M_["bufory"][n]; a = np.frombuffer(zlib.decompress(BIN[m["o"]:m["o"] + m["n"]]), m["t"]); return np.cumsum(a.reshape(m["k"], -1).T, 0, dtype=a.dtype) if m["d"] else a.reshape(-1, m["k"])
    ok = M_["siatki"]["okolica"]; hz = ok["lo"] + buf(ok["h"]).reshape(ok["n"] + 1, ok["n"] + 1) / 65535 * (ok["hi"] - ok["lo"])
    grunt = lambda x, y: float(hz[int(np.clip(round((y - ok["y0"]) / ok["s"] * ok["n"]), 0, ok["n"])), int(np.clip(round((x - ok["x0"]) / ok["s"] * ok["n"]), 0, ok["n"]))])
    os_ = lambda k: (np.array([math.cos(k), math.sin(k)]), np.array([math.sin(k), -math.cos(k)]))                    # prawo i normalna ściany w rzucie (x, y Blendera)

    def niski(x, y, a, b, k): r, n = os_(k); return min(grunt(*(np.array([x, y]) + r * a * u + n * b * v)) for u in (-1, 0, 1) for v in (-1, 0, 1))

    def swiatlo(p, P, c, r=.09): li = bpy.data.lights.new("lampa", "POINT"); li.energy = P; li.color = tuple(c); li.shadow_soft_size = r; o = bpy.data.objects.new("lampa", li); o.location = p; COL.objects.link(o)

    # --- niebo jak w Osiedle/blender/scena.py, śnieżna okolica, bliskie bloki jako zasłony, latarnie
    w = bpy.data.worlds.new("noc"); sc.world = w; w.use_nodes = True; nt = w.node_tree; nt.nodes.clear(); Nn = nt.nodes.new; tc = Nn("ShaderNodeTexCoord"); sx = Nn("ShaderNodeSeparateXYZ"); nt.links.new(tc.outputs["Generated"], sx.inputs[0]); cr = Nn("ShaderNodeValToRGB"); nt.links.new(sx.outputs[2], cr.inputs[0]); cr.color_ramp.elements[0].color = (.098, .086, .080, 1); cr.color_ramp.elements[1].color = (.066, .069, .080, 1); cr.color_ramp.elements[1].position = .6; bg = Nn("ShaderNodeBackground"); nt.links.new(cr.outputs[0], bg.inputs[0]); ow = Nn("ShaderNodeOutputWorld"); nt.links.new(bg.outputs[0], ow.inputs[0])

    def siatka(name, V, F, mats, mi=None, uv=None, uvn="lok"):
        me = bpy.data.meshes.new(name); V = np.asarray(V, np.float32); F = np.asarray(F, np.int32); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel()); me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, F.size, F.shape[1], dtype=np.int32)); me.update(calc_edges=True)
        for m in mats: me.materials.append(m)
        if mi is not None: me.polygons.foreach_set("material_index", np.asarray(mi, np.int32))
        for n, u in ([(uvn, uv)] if uv is not None and not isinstance(uv, dict) else (uv or {}).items()): me.uv_layers.new(name=n).data.foreach_set("uv", np.asarray(u, np.float32).ravel())
        o = bpy.data.objects.new(name, me); COL.objects.link(o); return o
    q = np.linspace(ok["x0"], ok["x0"] + ok["s"], ok["n"] + 1); X, Y = np.meshgrid(q, np.linspace(ok["y0"], ok["y0"] + ok["s"], ok["n"] + 1)); idx = np.arange(X.size).reshape(X.shape)
    far = siatka("okolica", np.stack([X, Y, hz], -1).reshape(-1, 3), np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4), [m_noise("snieg", SNOW * .74, SNOW * .92, .35)])
    siatka("dal", [(-900, -900, -1), (900, -900, -1), (900, 900, -1), (-900, 900, -1)], [(0, 1, 2, 3)], [bpy.data.materials["snieg"]])
    SCIANY = m_noise("bliskie", lin(110, 100, 84), lin(140, 128, 106), 1)
    for n in ("blok", "prawy", "dalszy", "boczny", "tylny", "poludniowy", "zachodni", "zachodni2"):
        if "kopie" in CO and n in [q[0] for q in ZAMIANA]: continue             # stanie tu dokładna geometria
        p = buf(n + "_p"); siatka("b_" + n, np.stack([p[:, 0], -p[:, 2], p[:, 1]], -1), np.arange(len(p)).reshape(-1, 4), [SCIANY])
    for l in M_["lampy"]: swiatlo((l["p"][0], -l["p"][2], l["p"][1]), l["P"], l["c"])
    for n, x, z, st, *_ in KOPIE:                         # bryły kopii zasłaniają latarnie wieżowcom; schowane głęboko pod ich ścianami
        p = buf(n + "_p"); a, b = np.ptp(p[:, 0]) / 2 - 1.9, np.ptp(p[:, 2]) / 2 - 1.9; r, q = os_(math.radians(st)); c = np.array([x, -z]); Q = [c + r * u * a + q * v * b for u, v in ((-1, 1), (1, 1), (1, -1), (-1, -1))]; siatka("k_" + n, [(*e, h) for h in (0, 12.8) for e in Q], [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 6, 7)], [SCIANY])
    LAT = json.loads(open(os.path.join(HERE, "..", "src", "oddal.js"), encoding="utf-8").read().split("LATARNIE = ")[1].split(";")[0])
    for x, z in LAT: swiatlo((x, -z, 7.9), 1421, (1, .661, .38))
    log("otoczenie", len(LAT), "latarni w oddali")

    class Geom(Geo):
        """Geo z szybkim dokładaniem wielu prostopadłościanów naraz."""
        S6 = [(ax, sg) for ax in range(3) for sg in (-1, 1)]

        def boxes(s, C, D, col):
            C = np.atleast_2d(np.asarray(C, float)); D = np.broadcast_to(np.atleast_2d(np.asarray(D, float)) / 2, C.shape); col = np.broadcast_to(np.atleast_2d(np.asarray(col, float)), C.shape); k = len(C)
            for ax, sg in s.S6:
                u, v = [(1, 2), (2, 0), (0, 1)][ax]; P = np.repeat(C[:, None], 4, 1).copy(); P[:, :, ax] += sg * D[:, ax, None]; P[:, :, u] += D[:, u, None] * np.array([-1, 1, 1, -1]) * sg; P[:, :, v] += D[:, v, None] * np.array([-1, -1, 1, 1]); n = np.zeros(3); n[ax] = sg
                i = np.arange(k)[:, None] * 4; s.add(P.reshape(-1, 3), np.tile(n, (k * 4, 1)), np.repeat(col, 4, 0), np.concatenate([i + [0, 1, 2], i + [0, 2, 3]]))

        def box(s, c, size, col, top=None):
            s.boxes([c], [size], col)
            if top is not None: s.boxes([np.add(c, (0, 0, size[2] / 2 + .02))], [(size[0], size[1], .04)], top)

    # --- wnętrza: 16 bliskich + choinki, lampki, żaluzje, telewizory
    def okna_atlas(S=192):
        A = window_atlas(S * 4); C = [A[(c // 4) * S:(c // 4 + 1) * S, (c % 4) * S:(c % 4 + 1) * S].copy() for c in range(16)]; y, x = np.mgrid[0:S, 0:S].astype(np.float32) / S
        for c in range(16):
            r = np.random.default_rng(900 + c); im = C[(c * 5 + 1) % 15].copy()
            if c < 5:                                       # choinka z lampkami
                cx, hh = r.uniform(.25, .75), r.uniform(.6, .85); wv = .5 + .5 * np.sin(y * 34 + 3 * np.sin(x * 20)); m = (np.abs(x - cx) < (hh - y) * .34 * (.72 + .28 * wv)) & (y < hh) & (y > .06); im[m] = im[m] * np.array([.10, .16, .08]); im *= .75
                for _ in range(46):
                    py = r.uniform(.1, hh - .05); px = cx + r.uniform(-1, 1) * (hh - py) * .28; k = np.exp(-(((x - px) ** 2 + (y - py) ** 2) / .011 ** 2)); im += k[..., None] * np.array([(3, .5, .25), (.5, 2.4, .5), (.4, .7, 3), (3, 1.9, .5)][r.integers(0, 4)]) * 1.6
            elif c < 9:                                     # lampki wzdłuż ościeżnicy
                im *= .55; P = [(t, .04) for t in np.linspace(.04, .96, 12)] + [(t, .95) for t in np.linspace(.04, .96, 12)] + [(e, t) for e in (.05, .95) for t in np.linspace(.1, .9, 11)]
                for i, (px, py) in enumerate(P): k = np.exp(-(((x - px - r.normal(0, .006)) ** 2 + (y - py - .012 * math.sin(i * 2)) ** 2) / .012 ** 2)); im += k[..., None] * np.array([(3, .5, .25), (.5, 2.4, .5), (.4, .7, 3), (3, 1.9, .5)][(i if c % 2 else 3) % 4]) * 1.5
            elif c < 12: im *= (.45 + .55 * (np.sin(y * 150) > -.2))[..., None]                                                                                                    # żaluzje
            elif c < 14: d = np.hypot(x - r.uniform(.3, .7), y - .3); im = im * .25 + np.exp(-(d / .35) ** 2)[..., None] * np.array([.9, 1., 1.1]) * .9                             # telewizor
            elif c == 14: im = np.ones_like(im) * (.75 + .25 * np.exp(-((x - .5) ** 2 + (y - .85) ** 2) / .12))[..., None] * (1 - .35 * ((np.abs(((x * 6) % 1) - .5) > .44) | (np.abs(((y * 6) % 1) - .5) > .44)))[..., None]   # luksfery klatki
            else: im = np.ones_like(im)
            C.append(im)
        return np.concatenate([np.concatenate(C[j * 8:j * 8 + 8], 1) for j in range(4)], 0)
    OKN = image("okna", okna_atlas())

    def m_szyby():
        def b(n):
            t = n("ShaderNodeTexImage", {0: n("ShaderNodeUVMap", uv_map="lok").outputs[0]}, image=OKN).outputs[0]; k = n("ShaderNodeVertexColor", layer_name="kolor").outputs[0]
            a = n("ShaderNodeMix", {0: 1., 6: t, 7: k}, data_type="RGBA", blend_type="MULTIPLY").outputs[2]; m = n("ShaderNodeMix", {0: 1., 6: t, 7: (1.2, 1.2, 1.2, 1)}, data_type="RGBA", blend_type="DARKEN").outputs[2]; m = n("ShaderNodeMix", {0: 1., 6: m, 7: (.0125, .0130, .0145, 1)}, data_type="RGBA", blend_type="MULTIPLY").outputs[2]
            aov = n("ShaderNodeOutputAOV", {1: 1.}); aov.aov_name = "szklo"; return n("ShaderNodeEmission", {0: n("ShaderNodeMix", {0: 1., 6: a, 7: m}, data_type="RGBA", blend_type="ADD").outputs[2]}).outputs[0]
        return material("szyby", b)
    MSZ = m_szyby(); MV = m_vcol("wierzcholki"); MSW = material("swiatelka", lambda n: n("ShaderNodeEmission", {0: n("ShaderNodeVertexColor", layer_name="kolor").outputs[0], 1: 1.}).outputs[0])

    def plyty(name, L, kol, seed, base, szczyt, akc=None, ppm=30):
        """Albedo elewacji: płyty o różnych odcieniach, uszczelniane spoiny, zacieki spod okien i gzymsu, łaty dociepleń, blacha na szczycie."""
        w, h = int(L * ppm), int(H * ppm); rng = np.random.default_rng(seed); X = (np.arange(w) + .5) / ppm; Z = ((np.arange(h) + .5) / ppm)[:, None]; c = np.ones((h, w), np.float32); hue = np.zeros((h, w), np.float32)
        xs = [k[1] for k in kol] + [L]; zs = [0, Z0 - .12] + [Z0 - .12 + FH * k for k in range(1, N + 1)] + [H]; ii = lambda v: int(v * ppm)
        for a, b in zip(xs, xs[1:]):
            kc = rng.uniform(.95, 1.05)
            for p, q in zip(zs, zs[1:]): c[ii(p):ii(q), ii(a):ii(b)] *= kc * rng.uniform(.86, 1.10); hue[ii(p):ii(q), ii(a):ii(b)] = rng.normal(0, .5)
        n1 = spectral((h, w), 1 / ppm, .06, 5, .6, seed); n2 = spectral((h, w), 1 / ppm, .05, .9, .2, seed + 2); st = spectral((h, w), 1 / ppm, .05, 9, .45, seed + 3, aniso=(1, 16))
        c *= 1 + .09 * n1 + .06 * n2; c *= 1 - .16 * sm(st, .2, 1.8)
        for t, a, b in kol:                                 # zacieki spod okien i spod gzymsu
            if t in "owkS":
                sr, ow_ = (a + b) / 2, SZER[t] / 2 + .12
                for f in range(N):
                    z = Z0 + FH * f + (.85 if t != "S" else 2.2); j0, j1 = ii(max(0, z - rng.uniform(.7, 1.9))), ii(z); i0, i1 = ii(sr - ow_), ii(sr + ow_); g = np.linspace(0, 1, j1 - j0)[:, None] ** 1.2; e = np.abs(np.linspace(-1, 1, i1 - i0)) ** 5 * .6 + .4; c[j0:j1, i0:i1] *= 1 - rng.uniform(.18, .42) * g * e * np.clip(.6 + .4 * st[j0:j1, i0:i1], 0, 1)
        c *= 1 - .30 * np.exp(-(H - Z) / .9) * np.clip(.7 + .5 * st, .2, 1.4)
        if szczyt == 1:                                     # blacha trapezowa na szczycie
            c = 1 + .05 * n1 - .16 * sm(st, .3, 2.); c *= 1 + .16 * np.sign(np.sin(X * 2 * math.pi / .28))[None] * .5
            for z in np.arange(Z0, H, 5.6): c *= 1 - .5 * np.exp(-((Z - z) / .03) ** 2)
            hue *= 0
        else:
            for z in zs[1:-1]:
                d = np.abs(Z - z - .006 * n2); c = c * (1 - .62 * np.exp(-(d / .034) ** 2)) * (1 - .20 * np.exp(-np.maximum(z - Z, 0) / .3) * (Z < z))
            for x in xs[1:-1]: d = np.abs(X[None] - x - .005 * n2); c = c * (1 - .60 * np.exp(-(d / .034) ** 2)) * (1 - .10 * np.exp(-(d / .12) ** 2))
            for _ in range(int(L * .9)):                    # spoiny zaciągnięte kitem: jaśniejsze i ciemniejsze pasy
                f, k = rng.integers(0, N), rng.uniform(.68, 1.34)
                if rng.random() < .5: x = xs[rng.integers(1, len(xs) - 1)] if len(xs) > 2 else L / 2; c[ii(zs[f + 1]):ii(zs[f + 2]), max(0, ii(x - .09)):ii(x + .09)] = k * .82 + .06 * n2[ii(zs[f + 1]):ii(zs[f + 2]), max(0, ii(x - .09)):ii(x + .09)]
                else: a = rng.integers(0, len(xs) - 1); z = zs[f + 1]; c[max(0, ii(z - .08)):ii(z + .08), ii(xs[a]):ii(xs[a + 1])] = k * .82 + .06 * n2[max(0, ii(z - .08)):ii(z + .08), ii(xs[a]):ii(xs[a + 1])]
        b = lin(*base); t = np.clip(n1 * .35 + .5 + hue * .35, 0, 1)[..., None]; rgb = c[..., None] * (b * np.array([.97, 1.0, 1.05]) * (1 - t) + b * np.array([1.06, .98, .87]) * t)
        if akc and szczyt != 1:                             # pomalowane piony i pas pod gzymsem
            for t_, a, e in kol:
                if t_ in akc[0]: rgb[:, ii(a):ii(e)] *= lin(*akc[1]) / b
            rgb[ii(ZT + .1):] *= lin(*akc[1]) / b
        if szczyt == 1: rgb = c[..., None] * lin(134, 130, 118)
        if szczyt == 2:                                     # łaty styropianu z tynkiem w innym odcieniu
            for _ in range(7 if L < 20 else 5):
                a = rng.integers(0, len(xs) - 1); f = rng.integers(0, N); g = min(N, f + rng.integers(1, 5)); i0, i1, j0, j1 = ii(xs[a]), ii(xs[a + 1]), ii(zs[f + 1]), ii(zs[g + 1]); k = lin(*[(164, 154, 132), (150, 148, 142), (168, 150, 116)][rng.integers(0, 3)]); rgb[j0:j1, i0:i1] = k * (1 + .06 * n1[j0:j1, i0:i1] - .12 * sm(st[j0:j1, i0:i1], .4, 2))[..., None]
        rgb *= (1 - .30 * np.exp(-Z / .6))[..., None]; co = sm(np.broadcast_to(Z, (h, w)) + .02 * n2, Z0 - .14, Z0 - .20)[..., None]; rgb = rgb * (1 - co) + co * lin(66, 60, 54) * (1 + .12 * n1 - .2 * sm(st, 0, 2))[..., None]
        return image(name, np.clip(rgb, .004, .85))
    SZER = {"o": 1.5, "w": 2.15, "k": 1.05, "S": 1.25}

    CH = []                                                 # wypalane czworokąty: P, materiał, gęstość px/m
    KON, PRE, FASADY, SZ, OZD = [], [], [], [], []          # do pliku: czworokąty ortho, pręty; do renderu: ściany

    class Sciana:
        """Jedna widoczna elewacja w układzie: x w prawo, y w głąb, z w górę."""
        def __init__(s, T, f, O, R, nrm, L, wzor, g, przod, gl, szczyt, dens):
            (s.T, s.f, s.O, s.L, s.g, s.p, s.gl, s.dens) = (T, f, O, L, g, przod, gl, dens); s.M = np.array([[R[0], -nrm[0], 0], [R[1], -nrm[1], 0], [0, 0, 1.]]); s.rng = rng = np.random.default_rng(T["seed"] * 10 + f); s.loc = []; s.szyby = []; s.F, s.E = Geom(), Geom()
            sz = [SER[c] for c in wzor]; k = L / sum(sz); x = 0; s.kol = []
            for c, q in zip(wzor, sz): s.kol.append((c, x, x + q * k)); x += q * k
            s.kol[-1] = (*s.kol[-1][:2], L); s.id = len(FASADY); FASADY.append(s); s.name = f"w{T['nr']}_{f}"; s.fr = f in (0, 2); s.szczyt = szczyt
            s.mF = m_facade(s.name, plyty(s.name, L, s.kol, T["seed"] * 7 + f, T["base"], szczyt, AKCENT.get(T["nr"]) if s.fr else None), L, H); s.mieszkania(); s.pas = []; s.licz()

        def P(s, P): return np.asarray(P, float) @ s.M.T + s.O
        def quad(s, x0, z0, x1, z1, y, m): s.loc.append((s.P([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]), m, (x0, z0, x1, z1)))
        def ort(s, x0, z0, x1, z1, y): KON.append((s.id, 0, s.P([(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]), (x0, z0, x1, z1)))
        def wyp(s, P, m, d=None): CH.append((s.P(P), m, d or s.dens * .75))

        def mieszkania(s):
            """Które okna świecą: sąsiednie okna należą do jednego mieszkania."""
            r, s.lit = s.rng, {}; gr, cur = [], []
            for i, (c, a, b) in enumerate(s.kol):
                if c in "Sx": gr.append(cur); cur = []
                else:
                    cur.append(i)
                    if len(cur) >= r.integers(2, 4): gr.append(cur); cur = []
            gr.append(cur); w = lambda: (np.array([1, r.uniform(.62, .80), r.uniform(.28, .48)]), r.uniform(.35, 1.5) ** 1.15)
            for f in range(N):
                for g in gr:
                    if not g or r.random() > .46: continue
                    for i in g:
                        if r.random() < .62:
                            q = r.random(); c = r.integers(0, 15)
                            if q < .74: k, v = w()
                            elif q < .85: k, v = np.array([.86, 1., .74]), r.uniform(.6, 1.3)                                    # świetlówka w kuchni
                            elif q < .89: k, v, c = np.array([.42, .60, 1.]), r.uniform(.12, .3), 28 + r.integers(0, 2)            # telewizor
                            elif q < .94: k, v = np.array([1, .42, .20]), r.uniform(.25, .6)                                       # abażur
                            else: (k, v), c = w(), 16 + r.integers(0, 9); v = .35 + v * .4
                            if q < .74 and r.random() < .08: c = 25 + r.integers(0, 3)
                            s.lit[i, f] = (k, v, int(c))

        def szyba(s, P, lit, c=None, k=1.):
            if lit is None: c = int(s.rng.integers(0, 15)) if c is None else c; col = np.zeros(3)
            else: col = lit[0] * lit[1] * k; c = lit[2] if c is None else c
            j, i = c // 8, c % 8; e = .006; s.szyby.append((s.P(P), np.array([(i + e, j + e), (i + 1 - e, j + e), (i + 1 - e, j + 1 - e), (i + e, j + 1 - e)]) / (8, 4), col)); return c

        def okno(s, x, z, w, h, y, rec, lit, skrz=2, c=None, parapet=True, kol=None):
            g, r = s.g, s.rng; k = kol if kol is not None else RAMY[r.choice(len(RAMY), p=[.42, .24, .16, .12, .06])] * r.uniform(.85, 1.05); yb = y + rec; x0, x1, z0, z1 = x - w / 2, x + w / 2, z - h / 2, z + h / 2; b = lin(98, 90, 80); t = .075; yf = yb - .03
            g.boxes([(x0 - .01, y + rec / 2, z), (x1 + .01, y + rec / 2, z), (x, y + rec / 2, z1 + .01)], [(.02, rec, h), (.02, rec, h), (w, rec, .02)], b); c = s.szyba([(x0, yb, z0), (x1, yb, z0), (x1, yb, z1), (x0, yb, z1)], lit, c)
            g.boxes([(x0 + t / 2, yf, z), (x1 - t / 2, yf, z), (x, yf, z0 + t / 2), (x, yf, z1 - t / 2)], [(t, .07, h), (t, .07, h), (w, .07, t), (w, .07, t)], k)
            for q in range(1, skrz): g.box((x0 + w * (q / skrz + (.0 if skrz != 2 or s.par % 3 else .16)), yf - .01, z), (.10, .08, h), k)
            if parapet: g.box((x, y - .03, z0 - .03), (w + .16, .22, .05), lin(112, 110, 104)); g.box((x, y - .035, z0 + .022 + .012), (w + .14, .18, .05 + r.uniform(0, .03)), SNOW)
            return c

        def licz(s):
            T, r, L = s.T, s.rng, s.L; s.par = T["seed"]; ty = s.kol; run = None; mB, mL = T["mB"], T["mL"]; wn = [z for z in (0, Z0 - .16, ZT, H)]

            def zamknij(b):
                nonlocal run
                if run is not None:
                    for p, q in zip(wn, wn[1:]): s.ort(run, p, b, q, 0)
                run = None
            for i, (c, a, b) in enumerate(ty):
                sr = (a + b) / 2
                if c in "LPQ":
                    zamknij(a); s.loggia(i, c, a, b); continue
                if run is None: run = a
                ot = []
                if c in "owk":
                    w, h = SZER[c], 1.45 if c != "k" else 1.3
                    for f in range(N): z = Z0 + FH * f + .87 + h / 2; ot.append((z - h / 2, z + h / 2)); s.okno(sr, z, w, h, 0, .13, s.lit.get((i, f)), 3 if c == "w" else 2)
                elif c == "S":
                    w = SZER["S"]; ziel = r.random() < .5; awaria = r.integers(0, N, 2)
                    for f in range(N - 1): z = Z0 + FH * (f + 1) + .05; ot.append((z - .6, z + .6)); s.okno(sr, z, w, 1.2, 0, .13, None if f in awaria else (np.array([1, .86, .56] if ziel else [1, .74, .42]), r.uniform(.30, .42), 30), 2, c=30, kol=lin(92, 60, 44) if T["seed"] % 2 else lin(150, 146, 136))
                    s.wejscie(sr)
                e = SZER.get(c, 0) / 2; zz = 0
                if not ot: s.quad(a, 0, b, H, 0, s.mF); continue
                dol = 0
                if c == "S": dol = zz = 2.6; s.quad(a, 0, sr - 1.12, dol, 0, s.mF); s.quad(sr + 1.12, 0, b, dol, 0, s.mF)       # wejście
                s.quad(a, dol, sr - e, H, 0, s.mF); s.quad(sr + e, dol, b, H, 0, s.mF)
                for p, q in ot:
                    if zz < p: s.quad(sr - e, zz, sr + e, p, 0, s.mF)
                    zz = q
                s.quad(sr - e, zz, sr + e, H, 0, s.mF)
                if c == "o" and r.random() < .8: s.g.box((sr, -.0, Z0 - .55), (.8, .06, .36), lin(24, 22, 20)); s.g.box((sr, -.03, Z0 - .77), (.95, .1, .05), SNOW * .8)
            zamknij(L)
            if not s.fr and s.kol[0][0] == "x": s.numer()
            # gzyms i czapa śniegu
            y = -.14; s.wyp([(-.14, y, H - .02), (L + .14, y, H - .02), (L + .14, y, H + .2), (-.14, y, H + .2)], T["mD"]); s.wyp([(-.14, 0, H - .02), (L + .14, 0, H - .02), (L + .14, y, H - .02), (-.14, y, H - .02)], T["mD"]); n = int(L / 1.6); xx = np.linspace(-.18, L + .18, n + 1); hh = H + .2 + .10 + .07 * np.abs(r.normal(0, 1, n + 1)); y = -.18
            for i in range(n): s.wyp([(xx[i], y, H + .19), (xx[i + 1], y, H + .19), (xx[i + 1], y + .05, hh[i + 1]), (xx[i], y + .05, hh[i])], MSN)

        def wejscie(s, x):
            g, T = s.g, s.T; k = lin(*[(96, 40, 28), (70, 62, 50), (60, 80, 64)][T["seed"] % 3]); a, b = x - 1.3, x + 1.3; lt = (np.array([1, .72, .40]), .75, 31)
            s.loc.append((s.P([(a, .12, .1), (b, .12, .1), (b, .12, 2.62), (a, .12, 2.62)]), T["mL"], (0, 0, 1, 1)))
            for dx in (-.55, .55): g.box((x + dx, .08, 1.2), (.98, .06, 2.1), k); s.szyba([(x + dx - .32, .03, .75), (x + dx + .32, .03, .75), (x + dx + .32, .03, 2.05), (x + dx - .32, .03, 2.05)], lt)
            g.box((x + 1.2, .05, 1.5), (.3, .06, .4), lin(120, 116, 104)); mB, mW = T["mB"], T["mL"]; D = -1.55; zz = 2.78
            s.wyp([(a - .3, D, zz), (b + .3, D, zz), (b + .3, D, zz + .16), (a - .3, D, zz + .16)], mB, 20); s.wyp([(a - .3, 0, zz), (b + .3, 0, zz), (b + .3, D, zz), (a - .3, D, zz)], mB, 14); s.wyp([(a - .34, D - .04, zz + .15), (b + .34, D - .04, zz + .15), (b + .34, D, zz + .36), (a - .34, D, zz + .36)], MSN, 14); s.wyp([(a - .34, D, zz + .36), (b + .34, D, zz + .36), (b + .34, 0, zz + .40), (a - .34, 0, zz + .40)], MSN, 10)
            for q, e in ((a - .3, -1), (b + .3, 1)):
                s.wyp([(q, 0, zz), (q, D, zz), (q, D, zz + .3), (q, 0, zz + .3)] if e < 0 else [(q, D, zz), (q, 0, zz), (q, 0, zz + .3), (q, D, zz + .3)], mB, 14); u = q - e * .16
                s.wyp([(u, 0, 0), (u, D + .15, 0), (u, D + .15, zz), (u, 0, zz)] if e < 0 else [(u, D + .15, 0), (u, 0, 0), (u, 0, zz), (u, D + .15, zz)], mW, 14); u2 = u - e * .14; s.wyp([(u2, D + .15, 0), (u2, 0, 0), (u2, 0, zz), (u2, D + .15, zz)] if e < 0 else [(u2, 0, 0), (u2, D + .15, 0), (u2, D + .15, zz), (u2, 0, zz)], mW, 14)
                l, p = min(u, u2), max(u, u2); s.wyp([(l, D + .15, 0), (p, D + .15, 0), (p, D + .15, zz), (l, D + .15, zz)], mW, 14)
            q = s.P([(x - .5, -.55, 2.55)])[0]; swiatlo(q, 26, (1, .60, .32), .06); OZD.append(q)

        def loggia(s, i, c, a, b):
            T, r, g, F = s.T, s.rng, s.g, s.F; yo, yi = YO[c]; mB, mL, mS = T["mB"], T["mL"], T["mSp"]; e = .08; x0, x1 = a + e, b - e; zb = 0 if c != "L" else Z0 - .16; w = x1 - x0; cx = (x0 + x1) / 2
            s.ort(x0, Z0 - .16, x1, ZT, yi)
            for p, q in ((a, x0), (x1, b)): s.quad(p, zb, q, ZT, yo, mS); s.ort(p, zb, q, ZT, yo)
            s.wyp([(x0, yo, zb), (x0, yi, zb), (x0, yi, ZT), (x0, yo, ZT)], mL); s.wyp([(x1, yi, zb), (x1, yo, zb), (x1, yo, ZT), (x1, yi, ZT)], mL)
            if yo < 0:
                s.wyp([(a, 0, 0), (a, yo, 0), (a, yo, ZT), (a, 0, ZT)], mS); s.wyp([(b, yo, 0), (b, 0, 0), (b, 0, ZT), (b, yo, ZT)], mS)
                s.wyp([(a - .05, yo - .08, ZT), (b + .05, yo - .08, ZT), (b + .05, yo - .08, ZT + .2), (a - .05, yo - .08, ZT + .2)], mB, 18); s.wyp([(a - .07, yo - .11, ZT + .19), (b + .07, yo - .11, ZT + .19), (b + .07, yo - .05, ZT + .4), (a - .07, yo - .05, ZT + .4)], MSN, 14); s.wyp([(a - .07, yo - .05, ZT + .4), (b + .07, yo - .05, ZT + .4), (b + .07, 0, ZT + .5), (a - .07, 0, ZT + .5)], MSN, 10)
                s.wyp([(a - .05, 0, ZT), (a - .05, yo - .08, ZT), (a - .05, yo - .08, ZT + .3), (a - .05, 0, ZT + .3)], mB, 14); s.wyp([(b + .05, yo - .08, ZT), (b + .05, 0, ZT), (b + .05, 0, ZT + .3), (b + .05, yo - .08, ZT + .3)], mB, 14)
                s.quad(a, 0, b, Z0 - .16, 0, s.mF); s.ort(a, 0, b, Z0 - .16, 0)
            else: s.quad(a, 0, b, Z0 - .16, 0, s.mF); s.ort(a, 0, b, Z0 - .16, 0)
            s.quad(a, ZT, b, H, 0, s.mF); s.ort(a, ZT, b, H, 0); (bk, rodz) = T["bal"]; bk = lin(*bk); s.pas.append((a, b, zb, yo))
            KON.append((s.id, 1, s.P([(a, yo - .07, Z0 - .2), (b, yo - .07, Z0 - .2), (b, yo - .07, ZT), (a, yo - .07, ZT)]), (len(s.pas) - 1,)))
            for f in range(N + 1):
                z = Z0 + FH * f; s.quad(x0, z - .16, x1, z, yo, mB); s.ort(x0, z - .16, x1, z, yo)
                if f: s.wyp([(x0, yi, z - .16), (x1, yi, z - .16), (x1, yo, z - .16), (x0, yo, z - .16)], mB, s.dens * .6)
                if f == N: break
                z1 = z + FH - .16; lit = s.lit.get((i, f)); od = r.random() < .5; gx = cx + (.15 if od else -.15); H1, H2 = ((gx - 1.45, gx + .45), (gx + .47, gx + 1.32)) if od else ((gx - .45, gx + 1.45), (gx - 1.32, gx - .47))
                for (p, q), dol in ((H1, .87), (H2, .08)): s.quad(p, z, q, z + dol, yi, mL)
                xs = sorted((x0, H1[0], H1[1], H2[0], H2[1], x1)); s.quad(xs[0], z, xs[1], z1, yi, mL); s.quad(xs[2], z, xs[3], z1, yi, mL); s.quad(xs[4], z, xs[5], z1, yi, mL)
                for p, q in (H1, H2): s.quad(p, z + 2.3, q, z1, yi, mL)
                s.g.quad(np.array([(x0, yo, z), (x1, yo, z), (x1, yi, z), (x0, yi, z)]), SNOW * .55); ram = RAMY[r.choice(len(RAMY), p=[.42, .24, .16, .12, .06])]
                cc = s.okno(sum(H1) / 2, z + .87 + .715, H1[1] - H1[0], 1.43, yi, .09, lit, 2, None if lit else int(r.integers(0, 15)), False, ram); s.okno(sum(H2) / 2, z + .08 + 1.11, H2[1] - H2[0], 2.22, yi, .09, lit, 1, cc, False, ram)
                if lit is None and r.random() < .05: k = Geom(); s.szyba([(H2[0], yi + .085, z + .1), (H2[1], yi + .085, z + .1), (H2[1], yi + .085, z + 2.2), (H2[0], yi + .085, z + 2.2)], (np.array([1, .7, .4]), .3, 31))
                s.balustrada(x0, x1, yo, z, bk, rodz, yi); s.graty(x0, x1, yo, yi, z, z1, r)

        def balustrada(s, a, b, y, z, k, rodz, yi):
            F, r = s.F, s.rng; q = r.random(); L = b - a; top = z + 1.08; y += .02
            if q < .13: k = lin(*[RUDY, ZIEL, NIEB, OCHR, SZAR, BRAZ, BIEL][r.integers(0, 7)]); rodz = ["blacha", "prety", "blacha"][r.integers(0, 3)]
            k = k * r.uniform(.72, 1.18)
            if rodz == "plyta":
                F.box(((a + b) / 2, y + .03, z + .56), (L - .1, .07, .86), k); F.box(((a + b) / 2, y + .03, z + 1.03), (L, .1, .06), k * .6)
                for x in (a + L * .33, a + L * .67): F.box((x, y - .008, z + .56), (.03, .01, .86), k * .45)
            else:
                F.boxes([((a + b) / 2, y, top), ((a + b) / 2, y, z + .1)], [(L, .05, .05), (L, .035, .035)], k * (.7 if rodz != "prety" else 1))
                for x in np.linspace(a + .03, b - .03, 4): F.box((x, y, z + .55), (.045, .045, 1.05), k * .7)
                if rodz == "prety": x = np.arange(a + .06, b, .125); F.boxes(np.c_[x, np.full_like(x, y), np.full_like(x, z + .57)], [(.018, .018, .95)], k)
                elif rodz == "blacha": x = np.arange(a + .02, b - .05, .16); m = np.arange(len(x)) % 2; F.boxes(np.c_[x + .08, y + .015 * m, np.full_like(x, z + .56)], [(.162, .012, .84)], np.outer(np.where(m, .74, 1.12), k))
                else:
                    for i in range(3): c = np.array([.30, .36, .32]) * r.uniform(.62, 1.05); w = (L - .06) / 3; F.box((a + .03 + w * (i + .5), y, z + .57), (w - .05, .012, .82), c)
            if r.random() < .13 and rodz != "plyta": F.box(((a + b) / 2, y - .025, z + r.uniform(.5, .6)), (L - .06, .015, r.uniform(.8, .95)), lin(*[(120, 104, 70), (70, 92, 74), (150, 146, 132), (128, 84, 60)][r.integers(0, 4)]))   # mata, koc
            F.box(((a + b) / 2, y, top + .045), (L, .085, .04 + r.uniform(0, .035)), SNOW)
            if r.random() < .055:                            # zabudowana loggia
                k = [lin(204, 200, 190), lin(120, 84, 56), lin(150, 148, 140)][r.integers(0, 3)]; z1 = z + FH - .18; F.boxes([((a + b) / 2, y, z1 - .04), ((a + b) / 2, y, z + 1.14)], [(L, .06, .09), (L, .07, .09)], k); n = r.integers(3, 6)
                F.boxes([(x, y, (z + 1.1 + z1) / 2) for x in np.linspace(a + .04, b - .04, n + 1)], [(.08, .06, z1 - z - 1.1)], k); F.box(((a + b) / 2, y + .02, (z + 1.1 + z1) / 2), (L, .01, z1 - z - 1.1), np.array([.060, .062, .066]) * r.uniform(.5, 1.2))
            if r.random() < .035:                            # lampki na balustradzie
                for j, x in enumerate(np.linspace(a + .1, b - .1, 16)): s.E.box((x, y - .05, top - .05 - .10 * abs(math.sin(j * .55))), (.05, .04, .05), np.array([(3, .4, .15), (.4, 2.2, .4), (.3, .6, 3), (3, 1.7, .4)][j % 4 if s.id % 2 else 3]) * .8)

        def graty(s, a, b, yo, yi, z, z1, r):
            F = s.F; q = r.random()
            if q < .16:                                      # pranie pod stropem
                x = a + r.uniform(.1, .5); y = yo + .35
                F.box(((a + b) / 2, y, z1 - .22), (b - a, .012, .012), lin(150, 150, 146))
                while x < b - .5:
                    w, h = r.uniform(.3, .75), r.uniform(.45, 1.15); F.box((x + w / 2, y + r.uniform(-.05, .05), z1 - .22 - h / 2), (w, .02, h), lin(*[(196, 194, 188), (170, 176, 190), (150, 60, 54), (70, 90, 130), (188, 170, 120), (90, 120, 96), (60, 58, 62)][r.integers(0, 7)])); x += w + r.uniform(.03, .3)
            for _ in range(r.integers(0, 3)):
                x = r.uniform(a + .3, b - .3); t = r.integers(0, 5)
                if t == 0: F.box((x, yi - .3, z + .75), (r.uniform(.5, .8), .4, 1.5), lin(124, 104, 78) * r.uniform(.5, 1))         # szafka
                elif t == 1: F.boxes([(x, yo + .3, z + .85), (x + .13, yo + .32, z + .83)], [(.07, .03, 1.7)], lin(*[(150, 60, 40), (70, 90, 140), (170, 150, 90)][r.integers(0, 3)]))   # narty
                elif t == 2: F.boxes([(x + o, yo + .25, z + .65) for o in (-.17, -.06, .06, .17)], [(.06, .03, 1.1)], lin(150, 112, 66))  # sanki oparte o balustradę
                elif t == 3: F.box((x, yo + .3, z + .25), (.5, .35, .5), lin(110, 90, 74) * r.uniform(.4, 1.1))
                elif t == 4:
                    n = 12; e = r.normal(size=(n, 3)) * (.17, .06, .13) + (x, yo - .02, z + 1.30); F.boxes(e, [(.05, .05, .05)], lin(62, 56, 34)); F.box((x, yo + .0, z + 1.14), (.55, .16, .15), lin(120, 70, 44)); F.box((x, yo, z + 1.23), (.5, .14, .05), SNOW)   # skrzynka na kwiaty
            if r.random() < .05:                             # talerz anteny
                x = r.uniform(a + .5, b - .5); t = np.linspace(0, 2 * math.pi, 17)[:-1]; V = np.c_[x + .4 * np.cos(t), np.full(16, yo - .1), z + 1.5 + .4 * np.sin(t)]; F.add(np.r_[V, [(x, yo - .03, z + 1.5)]], np.tile([0, -1, .2], (17, 1)), lin(178, 174, 164), [(j, (j + 1) % 16, 16) for j in range(16)]); F.box((x, yo - .2, z + 1.36), (.05, .2, .05), lin(80, 78, 72))

        def numer(s):
            t = s.T["num"]
            c = bpy.data.curves.new("numer", "FONT"); c.body = t; c.size = 2.5; c.align_x = "CENTER"; c.extrude = .004; o = bpy.data.objects.new("numer", c); COL.objects.link(o); m = np.eye(4); x = sum(s.kol[0][1:]) / 2
            m[:3, 0] = s.M[:, 0]; m[:3, 1] = (0, 0, 1); m[:3, 2] = -s.M[:, 1]; m[:3, 3] = s.P([(x, -.008, Z0 + FH * 9.02)])[0]; import mathutils; o.matrix_world = mathutils.Matrix(m.tolist()); k = lin(*[(40, 52, 80), (60, 40, 32), (190, 186, 172)][s.T["seed"] % 3]) if s.szczyt != 1 else lin(44, 50, 70); c.materials.append(material("numer" + s.name, lambda n: n("ShaderNodeBsdfDiffuse", {0: (*k, 1)}).outputs[0])); s.num = o

    RAMY = [lin(206, 203, 196), lin(176, 170, 156), lin(120, 84, 58), lin(92, 62, 44), lin(150, 156, 150)]; MSN = m_noise("snieg_dach", SNOW * .88, SNOW, 2)

    def wieza(nr, x, z, L, D, st, seed, front, szcz, base, logg, bal, nad, rodz, num):
        y = -z; k = math.radians(st); T = dict(nr=nr, seed=seed, base=base, bal=bal, num=num); j = lambda c, q: np.clip(lin(*c) * q, 0, .8)
        T["mB"] = m_noise(f"beton{nr}", lin(96, 90, 82), lin(134, 126, 114), 2.2, streak=.4); T["mL"] = m_noise(f"loggia{nr}", j(logg, .82), j(logg, 1.05), 1.6, streak=.35); T["mSp"] = m_noise(f"scianka{nr}", j(base, .85), j(base, 1.25), 1.6, streak=.3); T["mD"] = m_noise(f"blacha{nr}", lin(44, 46, 46), lin(66, 66, 64), 3); G, F, E = Geom(), Geom(), Geom(); h0 = niski(x, y, L / 2, D / 2, k) - .05; mD, mN = T["mD"], T["mSp"]; scz = []
        for f in range(4):
            R, n = os_(k + f * math.pi / 2); ln, ot = (L, D) if f % 2 == 0 else (D, L); c = np.array([x, y]) + n * ot / 2; O = np.array([*(c - R * ln / 2), h0]); wd = widac(c, n)
            d = min(rect_dist(c + R * u) for u in np.linspace(-ln / 2, ln / 2, 9)); vis = wd > .05
            if vis:
                g = Geom(); p = Geom(); s = Sciana(T, f, O, R, n, ln, front if f % 2 == 0 else szcz, g, p, None, rodz if f % 2 else (2 if rodz == 2 and seed % 2 else 0), FPX / d * (1 if wd > .5 else .75)); scz.append(s)
                for geo, cel in ((s.g, G), (s.F, F), (s.E, E)):
                    if geo.n: cel.merge(geo, s.M, s.O)
            else: M = np.array([[R[0], -n[0], 0], [R[1], -n[1], 0], [0, 0, 1.]]); PLASKIE.append(((np.array([(0, 0, 0), (ln, 0, 0), (ln, 0, H), (0, 0, H)]) @ M.T + O), T["mSp"]))
        # dach, nadbudówki maszynowni, kominy, anteny
        R, n = os_(k); M = np.array([[R[0], -n[0], 0], [R[1], -n[1], 0], [0, 0, 1.]]); W = lambda P: np.asarray(P, float) @ M.T + (x, y, h0); PLASKIE.append((W([(-L / 2, -D / 2, H + .1), (L / 2, -D / 2, H + .1), (L / 2, D / 2, H + .1), (-L / 2, D / 2, H + .1)]), MSN)); r = np.random.default_rng(seed + 70); dd = 11

        def bryla(cx, cy, a, b, z0, z1, m, snieg=.18, dens=dd):
            for f in range(4):
                RR, nn = os_(k + f * math.pi / 2); ce = W([(cx, cy, 0)])[0][:2]
                if widac(ce, nn) < .05: continue
                e = [((-a, -b), (a, -b)), ((a, -b), (a, b)), ((a, b), (-a, b)), ((-a, b), (-a, -b))][f]; q = lambda p, z, o=0.: (cx + p[0] * (1 + o / a), cy + p[1] * (1 + o / b), z); CH.append((W([q(e[0], z0), q(e[1], z0), q(e[1], z1), q(e[0], z1)]), m, dens))
                if snieg: CH.append((W([q(e[0], z1, .1), q(e[1], z1, .1), q(e[1], z1 + .12, .1), q(e[0], z1 + .12, .1)]), mD, dens)); CH.append((W([q(e[0], z1 + .11, .13), q(e[1], z1 + .11, .13), q(e[1], z1 + .11 + snieg, .05), q(e[0], z1 + .11 + snieg, .05)]), MSN, dens))
            if snieg: PLASKIE.append((W([(cx - a, cy - b, z1 + .2), (cx + a, cy - b, z1 + .2), (cx + a, cy + b, z1 + .2), (cx - a, cy + b, z1 + .2)]), MSN))
        cz = lin(26, 26, 28)
        for u in ([-.31, .02, .33] if nad == 3 else [.06]):
            cx, cy = u * L + r.uniform(-.8, .8), r.uniform(-.6, .6); h = r.uniform(2.4, 3.0); a = r.uniform(2.6, 3.6); bryla(cx, cy, a, 2.4, H, H + h, mN)
            if r.random() < .6: bryla(cx + a * .35, cy, a * .4, 1.5, H + h, H + h + 1.3, mN, .14)
            # maszt z antenami Yagi
            mx, my, t = cx - a * .6, cy + r.uniform(-1, 1), r.uniform(3.4, 5.4); zz = H + h; PRE.append((W([(mx, my, zz), (mx, my, zz + t)]), .032, 0)); az = r.uniform(0, 3.1)
            for q, l, m, wd in ((t - .1, 2.4, 9, .5), (t - 1.05, 1.7, 6, .8), (t - 1.9, 1.2, 4, 1.1))[:r.integers(2, 4)]:
                e = np.array([math.cos(az), math.sin(az), 0]); p = np.array([-e[1], e[0], 0]); c = np.array([mx, my, zz + q]); PRE.append((W([c - e * l * .4, c + e * l * .6]), .014, 0)); az += r.uniform(-.4, 1.2)
                for v in np.linspace(-.38, .58, m): PRE.append((W([c + e * l * v - p * wd * .5, c + e * l * v + p * wd * .5]), .007, 0))
            for v in ((2, 1), (-2, 1), (0, -2)): PRE.append((W([(mx, my, zz + t * .7), (mx + v[0], my + v[1], zz + .1)]), .005, 0))
        for cx in np.arange(-L / 2 + 3, L / 2 - 2, r.uniform(5, 7)):
            cy = r.uniform(-D * .28, D * .28); a, h = r.uniform(.5, 1.1), r.uniform(1.0, 1.6); bryla(cx, cy, a, .4, H, H + h, T["mB"], .12)
            for v in (-.3, .3): PRE.append((W([(cx + v, cy, H + h), (cx + v, cy, H + h + .75)]), .09, 1))
        for v in (-L / 2 + .3, L / 2 - .3): PRE.append((W([(v, 0, H), (v, 0, H + 1.6)]), .012, 0))                      # zwody odgromowe
        for q, m, v in ((G, MV, "g"), (F, MV, "f"), (E, MSW, "e")):
            if q.n: o = q.blender(f"{v}{nr}", m, COL); (PRZOD if v != "g" else TYL).append(o)
        P, m_, U = [], [], []
        for s in scz:
            for Q, m, u in s.loc: P.append(Q); m_.append(m); U += [(u[0], u[1]), (u[2], u[1]), (u[2], u[3]), (u[0], u[3])]
        ms = list(dict.fromkeys(m_)); TYL.append(siatka(f"s{nr}", np.concatenate(P), np.arange(4 * len(P)).reshape(-1, 4), ms, [ms.index(m) for m in m_], U))
        PA = [q for s in scz for q in s.szyby]; o = siatka(f"z{nr}", np.concatenate([p for p, _, _ in PA]), np.arange(4 * len(PA)).reshape(-1, 4), [MSZ], None, np.concatenate([u for _, u, _ in PA])); k_ = np.repeat(np.array([c for _, _, c in PA]), 4, 0); o.data.color_attributes.new("kolor", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[k_, np.ones(len(k_))].astype(np.float32).ravel()); TYL.append(o)
        log("wieża", nr, "ściany", [(s.f, round(s.dens, 1)) for s in scz], "drobnica", G.n, F.n)
    TYL, PRZOD, PLASKIE = [], [], []
    if "wieze" in CO:
        for nr, w_ in enumerate(WIEZE, 1):
            if not TY or nr in TY: wieza(nr, *w_)
        ms = list(dict.fromkeys(m for _, m in PLASKIE)); siatka("plaskie", np.concatenate([p for p, _ in PLASKIE]), np.arange(4 * len(PLASKIE)).reshape(-1, 4), ms, [ms.index(m) for _, m in PLASKIE])

    def pakuj(R, W, pad):
        """Półkowe układanie prostokątów (w, h) na szerokość W; zwraca pozycje i wysokość."""
        o = sorted(range(len(R)), key=lambda i: (-R[i][1], -R[i][0])); x = y = sh = 0; p = [None] * len(R)
        for i in o:
            w, h = R[i][0] + 2 * pad, R[i][1] + 2 * pad
            if x + w > W: x = 0; y += sh; sh = 0
            p[i] = (x + pad, y + pad); x += w; sh = max(sh, h)
        return p, y + sh

    def wypal(o, w, h, spp, uvn="atlas"):
        im = bpy.data.images.new("wyp", w, h, float_buffer=True, is_data=True); o.data.uv_layers.active = o.data.uv_layers[uvn]; o.data.uv_layers[uvn].active_render = True
        for m in o.data.materials: nd = m.node_tree.nodes.new("ShaderNodeTexImage"); nd.name = "cel"; nd.image = im; m.node_tree.nodes.active = nd
        for q in bpy.context.view_layer.objects: q.select_set(False)
        o.select_set(True); bpy.context.view_layer.objects.active = o; sc.cycles.samples = spp; sc.cycles.use_denoising = False; sc.cycles.use_adaptive_sampling = False; sc.render.bake.use_pass_direct = sc.render.bake.use_pass_indirect = sc.render.bake.use_pass_color = True; sc.render.bake.margin = 3; sc.render.bake.margin_type = "EXTEND"
        bpy.ops.object.bake(type="DIFFUSE", target="IMAGE_TEXTURES", uv_layer=uvn, use_clear=True); a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a)
        for m in o.data.materials: m.node_tree.nodes.remove(m.node_tree.nodes["cel"])
        bpy.data.images.remove(im); return np.nan_to_num(a.reshape(h, w, 4)[..., :3])

    if "wieze" in CO:
        # jedna tekstura 4096: elewacje + pasy balustrad + wypalane czworokąty; skala gęstości z połowienia
        CW, PAD = 1360, 4
        # osobna tekstura wypalana: boki długie układane pionowo
        def uklad(k):
            R = []
            for s in FASADY:
                d = s.dens * k; R.append((math.ceil(s.L * d), math.ceil(H * d)))
                for a, b, _, _ in s.pas: R.append((math.ceil((b - a) * d), math.ceil((ZT - Z0 + .2) * d)))
            q = []
            for P, m, d in CH: w, h = np.linalg.norm(P[1] - P[0]) * d * k, np.linalg.norm(P[3] - P[0]) * d * k; q.append((max(3, math.ceil(max(w, h))), max(3, math.ceil(min(w, h)))))
            pq, hq = pakuj(q, 4096, 2); pr, hr = pakuj(R, 4096, PAD); return R, q, pr, pq, hr, hq
        lo, hi = .2, 2.2
        for _ in range(24):
            m = (lo + hi) / 2; u = uklad(m)
            if u[4] + u[5] <= 4096: lo = m
            else: hi = m
        lo = min(lo, 1.7); R, q, pr, pq, hr, hq = uklad(lo); log("układ: skala", round(lo, 3), "elewacje", hr, "wypalane", hq, "czworokątów", len(CH), "ortho", len(KON)); hq = min(4096 - hr, (hq + 7) // 8 * 8)
        # obiekt wypalany
        U = []
        for (P, m, d), (w, h), (x, y) in zip(CH, q, pq):
            rot = np.linalg.norm(P[1] - P[0]) < np.linalg.norm(P[3] - P[0]); e = [(0, 0), (w - 1, 0), (w - 1, h - 1), (0, h - 1)]; e = e if not rot else [e[3], e[0], e[1], e[2]]; U += [((x + .5 + a) / 4096, (y + .5 + b) / hq) for a, b in e]
        ms = list(dict.fromkeys(m for _, m, _ in CH)); WY = siatka("wypiek", np.concatenate([P for P, _, _ in CH]), np.arange(4 * len(CH)).reshape(-1, 4), ms, [ms.index(m) for _, m, _ in CH], U, "atlas"); U = np.array(U).reshape(-1, 4, 2) * (4096, hq)
        a = wypal(WY, 4096, hq, 32 if FAST else 384); np.save(os.path.join(TMP, "wypiek.npy"), a.astype(np.float16)); log("wypieczone", a.shape, float(np.percentile(a.max(-1), 99)))
        # rzuty prostokątne
        vl = bpy.context.view_layer; av = vl.aovs.add(); av.name = "szklo"; av.type = "VALUE"; cd = bpy.data.cameras.new("rzut"); cd.type = "ORTHO"; cd.clip_start = .05; cd.clip_end = 8; cam = bpy.data.objects.new("rzut", cd); COL.objects.link(cam); sc.camera = cam; sc.render.use_persistent_data = True; sc.render.film_transparent = True; sc.cycles.use_denoising = True; sc.cycles.denoiser = "OPENIMAGEDENOISE"; sc.cycles.samples = 24 if FAST else 160; sc.cycles.use_adaptive_sampling = False; sc.cycles.pixel_filter_type = "BLACKMAN_HARRIS"; sc.cycles.filter_width = 1.2
        try: sc.render.image_settings.media_type = "MULTI_LAYER_IMAGE"
        except Exception: pass
        sc.render.image_settings.file_format = "OPEN_EXR_MULTILAYER"; sc.render.image_settings.color_depth = "16"
        import mathutils, OpenImageIO as oiio
        FR = {o.name for o in PRZOD}; WID = {o.name for o in TYL} | {s.num.name for s in FASADY if hasattr(s, "num")}

        def zdjecie(s, w, h, x0, z0, d, plik):
            cd.ortho_scale = max(w, h) / d; m = np.eye(4); m[:3, 0] = s.M[:, 0]; m[:3, 1] = (0, 0, 1); m[:3, 2] = -s.M[:, 1]; m[:3, 3] = s.P([(x0 + w / d / 2, -2.6, z0 + h / d / 2)])[0]; cam.matrix_world = mathutils.Matrix(m.tolist()); sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = w, h, 100; p = os.path.join(TMP, plik + ".exr"); sc.render.filepath = p; bpy.ops.render.render(write_still=True)
            i = oiio.ImageInput.open(p); k, D = 0, {}
            while i.seek_subimage(k, 0):                     # każda warstwa obrazu leży w osobnym podobrazie
                q = i.spec(); n = np.asarray(i.read_image(k, 0, 0, q.nchannels, oiio.FLOAT)).reshape(q.height, q.width, -1)[::-1]; k += 1
                for j, c in enumerate(q.channelnames): D[c.split(".", 1)[1]] = n[..., j]
            i.close(); os.remove(p); return np.stack([D["Combined." + c] for c in "RGBA"], -1), D["szklo.X"]
        ATL = np.zeros((hr, 4096, 4), np.float32); j = 0; poz = []
        for etap in (0, 1):
            for o in bpy.data.objects:
                if o.type in ("MESH", "FONT", "CURVE"): o.visible_camera = o.name in (FR if etap else WID)
            j = 0
            for s in FASADY:
                d = s.dens * lo; (w, h), (x, y) = R[j], pr[j]; j += 1
                if not etap:
                    c, m = zdjecie(s, w, h, 0, 0, d, s.name); a = np.concatenate([c[..., :3] / np.maximum(c[..., 3:], .2), np.clip(m, 0, 1)[..., None]], -1); ATL[y - PAD:y + h + PAD, x - PAD:x + w + PAD] = np.pad(a, ((PAD, PAD), (PAD, PAD), (0, 0)), mode="edge"); s.uv = (x, y, d); s.puv = []
                for a_, b_, zb, yo in s.pas:
                    (w, h), (x, y) = R[j], pr[j]; j += 1
                    if etap: c, _ = zdjecie(s, w, h, a_, Z0 - .2, d, s.name + "p"); ATL[y:y + h, x:x + w] = c
                    else: s.puv.append((x, y, d))
            log("rzuty", etap)
        np.savez(os.path.join(TMP, "elewacje.npz"), a=ATL.astype(np.float16)); maska = np.zeros((hr, 4096), np.uint8); j = 0
        for s in FASADY:
            j += 1
            for _ in s.pas: (w, h), (x, y) = R[j], pr[j]; maska[y - PAD:y + h + PAD, x - PAD:x + w + PAD] = 1; j += 1
        # siatki
        P, V, PP, PV = [], [], [], []
        for i, t, Q, u in KON:
            s = FASADY[i]
            if t: x, y, d = s.puv[u[0]]; a, b, zb, yo = s.pas[u[0]]; w, h = (b - a) * d, (ZT - Z0 + .2) * d; PP.append(Q); PV.append([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])
            else: x, y, d = s.uv; P.append(Q); V.append([(x + u[0] * d, y + u[1] * d), (x + u[2] * d, y + u[1] * d), (x + u[2] * d, y + u[3] * d), (x + u[0] * d, y + u[3] * d)])
        for (Q, _, _), u in zip(CH, U): P.append(Q); V.append(u + (0, hr))
        np.savez(os.path.join(TMP, "siatki.npz"), P=np.array(P), V=np.array(V), PP=np.array(PP), PV=np.array(PV), hr=hr, maska=maska, pr=np.array([[*q[0][0], *q[0][1], q[1], q[2]] for q in PRE]), oz=np.array(OZD)); log("gotowe wieże", len(P), len(PP), len(PRE))

    # ================================================================ kopie bliższych bloków, światło policzone na ich miejscu
    if "kopie" in CO:
        sc.render.use_persistent_data = False; sc.render.film_transparent = False      # inaczej pierwsze wypalenie po rzutach wychodzi czarne
        for o in bpy.data.objects:
            if hasattr(o, "visible_camera"): o.visible_camera = True
        w2 = [1.9, 4.2, 14.4, 16.9, 20.3, 22.8, 33.0, 35.4, 38.8]; b2 = [(5.8, 9.1, 12.4), (24.6, 27.9, 31.2)]; s2 = [3.05, 5.7, 12.5, 15.65, 18.6, 21.6, 24.5, 31.3, 34.2, 37.1]; ZR = dict(boczny=(90, (-1, 14, 0), 1024, 13), tylny=(0, (15, 50, 0), 1024, 14), poludniowy=(180, (52, -98, 0), 1536, 15), zachodni=(90, (-62, -44, 0), 1536, 16), zachodni2=(90, (-66, 8, 0), 1024, 17)); stara_plyta, stara_bal = budynki.facade_texture, Block.railing; KOP, SZY = [], []
        SPR = json.loads(json.dumps(M_["siatki"]))
        su, sco, spz = buf("szyby_u"), buf("szyby_c"), buf("szyby_p")
        for i, (n, x, z, st, bok, base, kol, seed) in enumerate(KOPIE + [(n, None, None, 0, *q) for n, *q in ZAMIANA]):
            zam = x is None
            rz, tr, size, sd = ZR[n]; r = np.random.default_rng(seed); budynki.facade_texture = lambda name, L, H_, wins, se, s_, b_, ppm=96, seed=seed, base=base: stara_plyta(name, L, H_, wins, se, seed, base, 64)

            def bal(s, a, b, y, zz, v, r=r, kol=kol):
                p = s.g; k0 = len(p.C); stara_bal(s, a, b, y, zz, v); c = lin(*(kol[0] if r.random() < .6 else kol[r.integers(1, len(kol))])) * r.uniform(.6, 1.05) / budynki.RAIL[1]
                for q in range(k0, len(p.C)):
                    m = np.abs(p.C[q][:, 0] - p.C[q][:, 1] * budynki.RAIL[1][0] / budynki.RAIL[1][1]) < .003; p.C[q] = np.where(m[:, None], p.C[q] * c, p.C[q]).astype(np.float32)
            Block.railing = bal; b = Block(f"k{i}", 41.8, 10.5, size, w2, b2, [w2[3], w2[1]], s2, {}, sd, False, base); k = math.radians(st); sp = buf(n + "_p"); lo_, hi_ = sp.min(0), sp.max(0); cx, cz = (lo_[0] + hi_[0]) / 2, (lo_[2] + hi_[2]) / 2; x, z = (cx, cz) if zam else (x, z)
            h0 = 0. if zam else niski(x, -z, (hi_[0] - lo_[0]) / 2, (hi_[2] - lo_[2]) / 2, k) - .05; A = rotz(st); M = A @ rotz(rz); t = A @ (np.array(tr, float) - (cx, -cz, 0)) + (x, -z, h0)
            for q, (ch, uv, P, mi, u2) in enumerate(b.at.q):   # szczyty: płyty ze spoinami zamiast gładkiego tynku
                if uv == (0, 0, b.D, b.H):
                    if not hasattr(b, "mZ"): b.mZ = m_facade(f"k{i}_szczyt", stara_plyta(f"k{i}_szczyt", b.D, b.H, [], [2.9, 7.6], seed + 60, tuple(int(e * f) for e, f in zip(base, [(1, 1, 1), (1.12, 1.1, 1.04), (.92, .94, .98)][seed % 3])), 64), b.D, b.H); b.at.mats.append(b.mZ)
                    b.at.q[q] = (ch, uv, P, b.at.mats.index(b.mZ), u2)
            b.at.build(COL, M, t); assert np.allclose(b.at.U, buf(n + "_u"), atol=2e-4), "inny układ atlasu " + n
            g = Geo(); g.merge(b.g, M, t); V = g.arrays()[0]; assert len(V) == len(buf("g_" + n + "_p")), "inna drobnica " + n; V0 = V @ A - (np.array([x, -z, h0]) @ A) + (cx, -cz, 0); q = SPR["g_" + n]; p = buf("g_" + n + "_p")[:, :3] / 65535 * (np.array(q["hi"]) - q["lo"]) + q["lo"]; log("zgodność drobnicy", n, float(np.abs(V0 - p).max()))
            pn = []; pod = r.random((4, 12)) < .30
            for (P, c, col, s_) in b.panes:
                if s_ in (9., .55) and c in (15, 5): pn.append((c, col * s_)); continue
                f, u = int((P[:, 2].mean() - budynki.Z0) // 2.8), int(P[:, 0].mean() // 3.6); on = pod[min(max(f, 0), 3), min(u, 11)] and r.random() < .8; q = r.random(); cc = int(r.integers(0, 15)) if abs(P[1, 0] - P[0, 0]) > 1.2 or P[2, 2] - P[0, 2] < 2 else c
                pn.append((cc, np.array([1, r.uniform(.66, .82), r.uniform(.28, .46)]) * r.uniform(.4, 1.6) if on and q < .85 else np.array([.84, 1., .72]) * r.uniform(.6, 1.3) if on else np.zeros(3)))
            nP = len(b.panes)
            if zam:                                          # światła w oknach zostają takie, jak w scenie
                m = ((spz[::4] > lo_ - 1) & (spz[::4] < hi_ + 1))[:, [0, 2]].all(1); assert m.sum() == nP; pn = [(int(u[0] * 4) + 4 * int(u[1] * 4), np.array(c, float)) for u, c in zip(su[::4][m], sco[::4][m])]
            for j in range(1, 0 if zam else nP):                           # drzwi balkonowe świecą razem z oknem obok
                if np.ptp(b.panes[j][0][:, 2]) > 2 and b.panes[j][1] == b.panes[j - 1][1]: pn[j] = pn[j - 1]
            V = np.concatenate([p for p, _, _, _ in b.panes]) @ M.T + t; me = siatka(f"szyby{i}", V, np.arange(4 * nP).reshape(-1, 4), [MSZ], None, np.array([[(c % 8 + a_ * .98 + .01) / 8, (c // 8 + b_ * .98 + .01) / 4] for c, _ in pn for a_, b_ in ((0, 0), (1, 0), (1, 1), (0, 1))])); ko = np.repeat(np.array([c for _, c in pn]), 4, 0); me.data.color_attributes.new("kolor", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.c_[ko, np.ones(len(ko))].astype(np.float32).ravel())
            for q in b.lamp: swiatlo(M @ np.array(q) + t, 26, (1, .60, .32), .06); SZY.extend([] if zam else [(M @ np.array(q) + t).tolist()])
            KOP.append((i, zam, n, x, z, st, bok, b, g, g.blender(f"gk{i}", MV, COL), h0, cx, cz, pn, M, t)); log("kopia", i, n)
        MET = []; BU = {}
        for (i, zam, n, x, z, st, bok, b, g, ob, h0, cx, cz, pn, M, t) in KOP:
            a = wypal(b.at.ob, bok, bok, 32 if FAST else 320); assert a.max() > .01, "czarne wypalenie"; P = np.array(b.at.V).reshape(-1, 4, 3); nn = np.cross(P[:, 1] - P[:, 0], P[:, 3] - P[:, 0]); nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-9; wid = np.array([(abs(m[2]) < .5 and widac(p.mean(0)[:2], m[:2]) > .02) or m[2] < -.5 or (m[2] > .5) for p, m in zip(P, nn)]); mk = np.zeros((bok, bok), np.float32); uv = b.at.U.reshape(-1, 4, 2) * bok
            for q in np.nonzero(wid)[0]: l, h = np.floor(uv[q].min(0)).astype(int) - 2, np.ceil(uv[q].max(0)).astype(int) + 2; mk[max(0, l[1]):h[1], max(0, l[0]):h[0]] = 1
            np.savez(os.path.join(TMP, f"kopia{i}.npz"), a=(a * mk[..., None]).astype(np.float16)); log("wypalono kopię", i, bok, "widoczne", round(float(wid.mean()), 2))
            V, Nn_, C, A_, R_, F_ = g.arrays(); me = ob.data; F = F_; cen = V[F].mean(1); s = np.zeros_like(V); c = np.zeros(len(V), np.float32)
            for j in range(3): np.add.at(s, F[:, j], cen); np.add.at(c, F[:, j], 1)
            me.vertices.foreach_set("co", (V + .13 * (s / np.maximum(c, 1)[:, None] - V) + Nn_ * np.minimum(.003, R_ * .2)[:, None]).astype(np.float32).ravel()); me.update(); at = me.color_attributes.new("wypal", "FLOAT_COLOR", "POINT"); me.color_attributes.active_color = me.color_attributes["wypal"]
            for q in bpy.context.view_layer.objects: q.select_set(False)
            ob.select_set(True); bpy.context.view_layer.objects.active = ob; sc.cycles.samples = 32 if FAST else 320; bpy.ops.object.bake(type="DIFFUSE", target="VERTEX_COLORS", use_clear=True); Lk = np.empty(len(V) * 4, np.float32); me.color_attributes["wypal"].data.foreach_get("color", Lk); Lk = np.nan_to_num(Lk.reshape(-1, 4)[:, :3]); bad = Lk.max(1) < 2e-5
            for _ in range(3):
                s = np.zeros_like(Lk); c = np.zeros(len(V), np.float32)
                for q, w in ((0, 1), (1, 2), (2, 0), (1, 0), (2, 1), (0, 2)): o_ = ~bad[F[:, w]]; np.add.at(s, F[o_, q], Lk[F[o_, w]]); np.add.at(c, F[o_, q], 1)
                fx = bad & (c > 0); Lk[fx] = s[fx] / c[fx, None]; bad &= ~fx
            sk = float(max(.25, np.percentile(Lk.max(1), 99.8))); BU[f"c{i}"] = np.clip(np.floor(np.clip(Lk / sk, 0, 1) ** (1 / 3) * 255 + .5), 0, 255).astype(np.uint8)
            if not zam: BU[f"p{i}"] = np.array([[k, *c] for k, c in pn], np.float32)
            MET.append(dict(n=n, zam=int(zam), x=float(x), z=float(z), st=st, y=round(float(h0), 3), cx=float(cx), cz=float(cz), sg=sk)); log("wierzchołki", i, round(sk, 3))
        np.savez(os.path.join(TMP, "kopie.npz"), met=json.dumps(MET), we=np.array(SZY), **BU)
    log("koniec"); sys.exit(0)

# ================================================================ część 2: PIL
from PIL import Image
rng = np.random.default_rng(1)


def kod(a, s): return np.clip(np.floor(np.clip(a / s, 0, 1) ** (1 / 3) * 255 + rng.random(a.shape[:2] + (1,)).astype(np.float32)), 0, 255).astype(np.uint8)


def zapisz(n, a, q, **k): p = os.path.join(DANE, f"wieza_{n}.webp"); Image.fromarray(a[::-1]).save(p, quality=q, method=6, **k); log(n, a.shape, round(os.path.getsize(p) / 1e3), "kB"); return p


BU, J = {}, {}
S_ = np.load(os.path.join(TMP, "siatki.npz")); E = np.load(os.path.join(TMP, "elewacje.npz"))["a"].astype(np.float32); W = np.load(os.path.join(TMP, "wypiek.npy")).astype(np.float32); hr = int(S_["hr"]); mp = S_["maska"].astype(bool)
A = np.zeros((4096, 4096, 4), np.uint8); A[..., 3] = 255
gl = np.clip(E[..., 3], 0, 1); sk = SW + (SG - SW) * gl[..., None]; A[:hr] = np.dstack([kod(np.maximum(E[..., :3], 0), sk), np.round(255 - 127 * gl).astype(np.uint8)])
al = np.clip(E[..., 3:], 0, 1); c = E[..., :3] / np.maximum(al, 1e-3); wg = (al > .02).astype(np.float32); s, w_ = c * al * wg, al * wg   # barwa balustrad rozlana poza krawędź, żeby mipmapy nie ciemniały
for k in range(1, 7):
    for ax in (0, 1): s = s + (np.roll(s, 1 << (k - 1), ax) + np.roll(s, -(1 << (k - 1)), ax)) * .12; w_ = w_ + (np.roll(w_, 1 << (k - 1), ax) + np.roll(w_, -(1 << (k - 1)), ax)) * .12
c = np.where(al > .5, c, s / np.maximum(w_, 1e-6)); A[:hr][mp] = np.dstack([kod(np.maximum(c, 0), SP), np.round(al * 255).astype(np.uint8)])[mp]
A[hr:hr + W.shape[0], :, :3] = kod(np.maximum(W, 0), SW)
zapisz("atlas", A, 80, exact=True, alpha_quality=80)
q16 = lambda P: np.round(np.stack([P[..., 0], P[..., 2], -P[..., 1]], -1) * 128).astype(np.int16)
u16 = lambda U: np.round(U / 4096 * 65535).clip(0, 65535).astype(np.uint16)
BU.update(p=q16(S_["P"]).reshape(-1, 3), u=u16(S_["V"]).reshape(-1, 2), bp=q16(S_["PP"]).reshape(-1, 3), bu=u16(S_["PV"]).reshape(-1, 2)); r = S_["pr"]; BU["r"] = np.c_[r[:, [0, 2]], -r[:, 1], r[:, [3, 5]], -r[:, 4], r[:, 6:8]].astype(np.float32)
K = np.load(os.path.join(TMP, "kopie.npz")); J["kopie"] = json.loads(str(K["met"]))
for i, k in enumerate(J["kopie"]):
    a = np.load(os.path.join(TMP, f"kopia{i}.npz"))["a"].astype(np.float32); m = a.max(-1); k["s"] = float(max(.05, np.percentile(m[m > 0], 99.95))); zapisz(f"k{i}", kod(a, k["s"]), 88); BU.update({q: K[q] for q in (f"c{i}", f"p{i}") if q in K.files})
J.update(sw=SW, sg=SG, sp=SP, wejscia=[[round(float(p[0]), 2), round(float(p[2]), 2), round(float(-p[1]), 2)] for p in np.concatenate([S_["oz"], K["we"]])], b={}); blob = bytearray()
for n, a in BU.items():
    a = np.ascontiguousarray(a); d = a.dtype.kind in "iu"; kk = a.shape[1]; q = np.diff(a, axis=0, prepend=np.zeros((1, kk), a.dtype)).T if d else a; blob.extend(b"\0" * (-len(blob) % 4)); J["b"][n] = [a.dtype.name, len(blob), a.size, kk if d else 0]; blob.extend(q.tobytes())
js = json.dumps(J, separators=(",", ":")).encode(); js += b" " * (-len(js) % 4); z = zlib.compress(len(js).to_bytes(4, "little") + js + bytes(blob), 9); p = zapisz("siatka", np.zeros((1, 1, 3), np.uint8), 0, lossless=True); w = bytearray(open(p, "rb").read()); w += b"SIAT" + len(z).to_bytes(4, "little") + z + b"\0" * (len(z) % 2); w[4:8] = (len(w) - 8).to_bytes(4, "little"); open(p, "wb").write(w); Image.open(p).load(); log("siatka", len(w) // 1000, "kB; razem", sum(os.path.getsize(os.path.join(DANE, f)) for f in os.listdir(DANE) if f.startswith("wieza_")) // 1000, "kB")
