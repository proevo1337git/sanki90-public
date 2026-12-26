# -*- coding: utf-8 -*-
"""Podwórko dookoła kafla z górką: teren, po którym można jeździć i chodzić dalej na zachód, południe i południowy wschód.
Buduje całe Osiedle z Osiedle/blender/scena.py (bez zmieniania go), wstawia dokładniejszy kafel POD z dołożonymi śladami i wypala na nim światło w Cycles.
blender -b --factory-startup --python-exit-code 1 --python podworko.py -- [szybko]   -> ../dane/podworko.{webp,bin,json}"""
import sys, os, json, math, zlib, tempfile
sys.dont_write_bytecode = True
HERE_ = os.path.dirname(os.path.abspath(__file__)); BL = os.path.join(HERE_, "..", "..", "Osiedle", "blender"); DANE = os.path.join(HERE_, "..", "dane"); TMP = os.path.join(tempfile.gettempdir(), "podworko"); os.makedirs(TMP, exist_ok=True)
SZYBKO = "szybko" in sys.argv; sys.path.insert(0, BL)
import numpy as np, teren
from narzedzia import *

PX, PY, PS = -60., -104., 136.                          # kafel: róg SW (x, y na północ) i bok [m]
PG, PN, PK = (2048 if SZYBKO else 4096), 544, 680       # piksele światła, oczka siatki, komórki mapy nawierzchni
CX0, CY0, CS = teren.X0, teren.Y0, teren.S


def slady(z, A):
    """Udeptane ścieżki, ślady butów i sanek; przy styku z kaflem górki wygasają."""
    res = PS / PG; g = (np.arange(PG, dtype=np.float32) + .5) * res; X, Y = np.meshgrid(PX + g, PY + g); q = np.random.default_rng(77)
    N2, N4 = spectral((PG, PG), res, .12, .8, .8, 52), spectral((PG, PG), res, 1.5, 14, .6, 54); lat, _ = teren.roadmask(X, Y); on = 1 - sm(np.abs(lat), 1.9, 2.5)
    dx = np.maximum(np.maximum(CX0 - X, X - CX0 - CS), 0); dy = np.maximum(np.maximum(CY0 - Y, Y - CY0 - CS), 0); ed = sm(np.hypot(dx, dy), .1, 1.6); wol = (1 - on) * ed
    for P in ([(35.6, -96), (35, -88), (29, -80), (24.5, -72.5)], [(48.3, -96), (47.5, -86), (45, -74), (44, -63.5)], [(-60, -27.6), (-48, -26.5), (-34, -21), (-22, -14), (-10.5, -8)], [(-60, -40.3), (-50, -43), (-38, -56), (-26, -70), (-18, -86)], [(70, -44), (62, -50), (52, -57), (44, -64), (30, -73)]):
        l, a = teren.line_coords(X, Y, teren.smooth_line(P, 12)); m = np.exp(-(np.abs(l + .22 * N4) / .55) ** 3) * wol; z += m * (-.05 + .018 * N2); c = np.clip(m * (.30 + .15 * N2), 0, .8)[..., None]; A[:] = A * (1 - c) + c * lin(196, 178, 152) * (1 + .1 * N2)[..., None]
    foot, rim, row, wal = (np.zeros((PG, PG), np.float32) for _ in range(4)); R = int(.36 / res) + 1

    def odcisk(x, y, a, dp, buf, brz, ksz):
        i, j = int((y - PY) / res), int((x - PX) / res)
        if i < R or j < R or i >= PG - R or j >= PG - R: return
        gy, gx = np.mgrid[-R:R, -R:R] * res; gx = gx + PX + j * res - x; gy = gy + PY + i * res - y; u, v = gx * math.cos(a) + gy * math.sin(a), -gx * math.sin(a) + gy * math.cos(a); e = ksz(u, v); s = (slice(i - R, i + R), slice(j - R, j + R)); buf[s] = np.maximum(buf[s], (1 - sm(e, .72, 1.22)) * dp); brz[s] = np.maximum(brz[s], np.exp(-((e - 1.45) / .28) ** 2) * dp)
    but = lambda u, v: np.sqrt((u / .145) ** 2 + (v / (.057 + .010 * np.sign(u))) ** 2)

    def idz(P, jit=.05, st=.58, dp=1.):
        L = teren.smooth_line(P, 30); d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; sd = 1
        for t in np.arange(q.uniform(0, .5), d[-1], st):
            t += q.normal(0, .05); x, y, x2, y2 = (np.interp(t + o, d, L[:, k]) for o in (0, .2) for k in (0, 1)); a = math.atan2(y2 - y, x2 - x); sd = -sd
            odcisk(x - math.sin(a) * .11 * sd + q.normal(0, jit), y + math.cos(a) * .11 * sd + q.normal(0, jit), a + q.normal(-.12 * sd, .1), dp * q.uniform(.7, 1.1), foot, rim, but)

    def sanki(P, dp):                                    # dwie płozy co 33 cm, ślad płytszy tam, gdzie sanki zwalniały
        L = teren.smooth_line(P, 40); d = np.r_[0, np.cumsum(np.hypot(*np.diff(L, axis=0).T))]; T = d[-1]
        for t in np.arange(0, T, .10):
            x, y, x2, y2 = (np.interp(t + o, d, L[:, k]) for o in (0, .2) for k in (0, 1)); a = math.atan2(y2 - y, x2 - x)
            for b in (-.167, .167): odcisk(x - math.sin(a) * b, y + math.cos(a) * b, a, dp * min(1, (T - t) / 4 + .3), row, wal, lambda u, v: np.sqrt((u / .16) ** 4 + (v / .030) ** 2))
    def w(p, s=1.): return np.array(p, float) + q.normal(0, s, (len(p), 2))
    for _ in range(4): idz(w([(-58, -5), (-40, -5), (-24, -4.6), (-9, -4.2)], .5)); idz(w([(-10, -34), (-22, -45), (-34, -55), (-52, -64)], .8)); idz(w([(35.6, -95), (34, -86), (28, -78), (22, -70), (16, -63)], .7)); idz(w([(-60, -27.6), (-46, -26), (-32, -20), (-20, -14), (-10, -9)], .6))
    for _ in range(3): idz(w([(48, -95), (47, -84), (45, -73), (43, -63)], .7)); idz(w([(72, -46), (62, -51), (52, -58), (43, -66)], .8)); idz(w([(-59, -40), (-50, -44), (-38, -57), (-25, -71)], .8)); idz(w([(-10, -20), (-15, -25), (-22, -24), (-28, -16), (-22, -8)], 1.4), .07)
    for _ in range(46):
        a, b = q.uniform((-57, -96), (72, -2)), q.uniform((-57, -96), (72, -2)); L_ = np.hypot(*(b - a))
        if L_ > 10: b = a + (b - a) * min(1, 38 / L_); idz([a, (a + b) / 2 + q.normal(0, 5, 2), b], .04, .62, q.uniform(.5, 1.))
    for _ in range(260): c = [(-9.5, -11.5), (-14, -26), (-12, -15), (-30, -12)][q.integers(0, 4)]; odcisk(c[0] + q.normal(0, 2), c[1] + q.normal(0, 1.6), q.uniform(0, 6.28), q.uniform(.4, .9), foot, rim, but)
    for P in ([(-9, -26), (-15, -29), (-23, -33)], [(-9, -18), (-17, -19), (-27, -23), (-33, -24)], [(8, -62), (6, -68), (2, -73)], [(19, -62), (18, -67), (15, -71)], [(-8, -40), (-13, -46), (-17, -53)], [(-9, -31), (-19, -38), (-30, -42)], [(46, -62), (52, -67), (55, -73)], [(-3, -62), (-8, -69), (-15, -75)], [(-9, -22), (-20, -27), (-31, -34), (-41, -37)]):
        for _ in range(2): sanki(w(P, .5), q.uniform(.6, 1.))
    z += wol * (-.055 * foot + .015 * rim - .030 * row + .010 * wal); A *= (1 - (.10 * foot + .09 * row) * wol)[..., None]
    for (cx, cy) in ((-9.7, -10.6), (-9.3, -12.3)): m = np.exp(-(((X - cx) / .8) ** 2 + ((Y - cy) / .55) ** 2) ** 1.5) * ed; z -= m * .06; c = (m * .7)[..., None]; A[:] = A * (1 - c) + c * lin(92, 74, 52)
    return z, np.clip(A, .01, .9)


def kafel():
    p = os.path.join(TMP, f"pod_{PG}.npz")
    if os.path.exists(p) and os.path.getmtime(p) > os.path.getmtime(os.path.abspath(__file__)): d = np.load(p); return d["z"], d["A"].astype(np.float32)
    _, _, z, A, _ = teren.make(PG, PX, PY, PS, False); z, A = slady(z.astype(np.float32), A.astype(np.float32)); np.savez(p, z=z, A=A.astype(np.float16)); return z, A


# Osiedle: ten sam kod, tylko wyniki pośrednie idą do TEMP, a otoczenie ma większą dziurę na nowy kafel
src = open(os.path.join(BL, "scena.py"), encoding="utf8").read(); src = src[:src.index("# ---------------------------------------------------------------- kamery z fotografii")]
def zam(s, a, b): assert s.count(a) == 1, a; return s.replace(a, b)
src = zam(src, 'OUT = os.path.join(HERE, "..", "build")', "OUT = TMP_"); src = zam(src, "G = 2048 if FAST else 4096", "G = 2048")
src = zam(src, "(X0 + .3, Y0 + .3, X0 + S - .3, Y0 + S - .3))", "(PX + .3, PY + .3, PX + PS - .3, PY + PS - .3)); PZ, PA = kafel(); POD, _ = terrain_obj('podworko', PZ, PA, PX, PY, PS, 1360, (X0 + 1.4, Y0 + 1.4, X0 + S - 1.4, Y0 + S - 1.4))")
# kafel z górką bez metrowego brzegu: tam w grze leży już podwórko i jego śnieg musi dostać światło
src = zam(src, 'TER, _ = terrain_obj("teren", z, A, X0, Y0, S, 1020 if FAST else 1360)', 'cb = round(1. / S * G); TER, _ = terrain_obj("teren", z[cb:-cb, cb:-cb], A[cb:-cb, cb:-cb], X0 + cb * S / G, Y0 + cb * S / G, S * (1 - 2 * cb / G), 1320)')
sys.argv = [sys.argv[0], "--", "nic"] + (["szybko"] if SZYBKO else [])
ns = dict(__name__="scena", __file__=os.path.join(BL, "scena.py"), TMP_=TMP, kafel=kafel, PX=PX, PY=PY, PS=PS); exec(compile(src, "scena.py", "exec"), ns)
bpy, sc, log = ns["bpy"], ns["sc"], ns["log"]

o = ns["POD"]; im = bpy.data.images.new("w", PG, PG, float_buffer=True, is_data=True); o.data.uv_layers["atlas"].active_render = True
for m in o.data.materials: nd = m.node_tree.nodes.new("ShaderNodeTexImage"); nd.image = im; m.node_tree.nodes.active = nd
sc.cycles.use_denoising = False; b = sc.render.bake; b.use_pass_direct = b.use_pass_indirect = b.use_pass_color = True; b.margin = 3; b.margin_type = "EXTEND"; sc.cycles.use_adaptive_sampling = False; sc.cycles.samples = 24 if SZYBKO else 160
for k in bpy.context.view_layer.objects: k.select_set(False)
o.select_set(True); bpy.context.view_layer.objects.active = o; log("wypalam"); bpy.ops.object.bake(type="DIFFUSE", target="IMAGE_TEXTURES", uv_layer="atlas", use_clear=True)
a = np.empty(PG * PG * 4, np.float32); im.pixels.foreach_get(a); a = np.nan_to_num(a.reshape(PG, PG, 4)[..., :3]).copy()
# pod kaflem z górką i na zewnętrznym brzegu wypał łapie zakładkę: przedłuż najbliższy czysty śnieg
lum = a.max(-1); s = 1.2772208452224731; rng = np.random.default_rng(1)
r = PS / PG; q = int(.65 / r); w = lambda v, o: int((v - o) / r); x0, x1, y0, y1 = w(CX0 + .92, PX), w(CX0 + CS - .92, PX), w(CY0 + .92, PY), w(CY0 + CS - .92, PY); i, j = np.mgrid[0:PG, 0:PG]; i, j = np.clip(i, q, PG - 1 - q), np.clip(j, q, PG - 1 - q); m = (i > y0) & (i < y1) & (j > x0) & (j < x1)
d = np.stack([j - x0, x1 - j, i - y0, y1 - i]); k = d.argmin(0); j = np.where(m & (k == 0), x0, np.where(m & (k == 1), x1, j)); i = np.where(m & (k == 2), y0, np.where(m & (k == 3), y1, i)); a = a[i, j]; a[m & (d.min(0) > 3 / r)] = (.1, .09, .088); lum = a.max(-1); del i, j, d, k, m
print("max", np.percentile(lum[lum > 0], [50, 99, 99.9, 99.99]))      # skala jak w teren.webp, żeby śnieg pod latarnią na styku kafli był tak samo jasny
e = np.clip(np.floor(np.clip(a / s, 0, 1) ** (1 / 3) * 255 + rng.random((PG, PG, 1)).astype(np.float32)), 0, 255) / 255; e[lum <= 0] = 0
by = bpy.data.images.new("b", PG, PG, is_data=True); f = np.ones((PG, PG, 4), np.float32); f[..., :3] = e; by.pixels.foreach_set(f.ravel()); by.file_format = "WEBP"; p = os.path.join(DANE, "podworko.webp"); by.filepath_raw = p; by.save(filepath=p, quality=92); log("wypalone, skala", s, f"{os.path.getsize(p) / 1e6:.1f} MB")

# siatka wysokości (jak w Osiedle/blender/wypalanie.py) i mapa nawierzchni dla tarcia; w obu różnice kolejnych wierszy
z, A = kafel(); zb = blur(z, PG / PN * .45); f = np.clip(np.linspace(0, PG, PN + 1) - .5, 0, PG - 1.001); i = f.astype(int); fr = f - i; h = zb[i] * (1 - fr)[:, None] + zb[i + 1] * fr[:, None]; h = h[:, i] * (1 - fr) + h[:, i + 1] * fr
lo, hi = float(h.min()), float(h.max()); H = np.round((h - lo) / (hi - lo) * 65535).astype(np.uint16)
L = A.mean(-1); ix = np.linspace(0, PG, PK + 1).astype(int); L = np.add.reduceat(np.add.reduceat(L, ix[:-1], 0), ix[:-1], 1) / np.outer(np.diff(ix), np.diff(ix)); N = np.round(np.clip(L, 0, 1) * 255).astype(np.uint8)
dl = lambda a: np.ascontiguousarray(np.diff(a, axis=0, prepend=np.zeros((1, a.shape[1]), a.dtype))); d = dl(H); b1 = zlib.compress((d & 255).astype(np.uint8).tobytes() + (d >> 8).astype(np.uint8).tobytes(), 9); b2 = zlib.compress(dl(N).tobytes(), 9)
open(os.path.join(DANE, "podworko.bin"), "wb").write(b1 + b2); json.dump(dict(x0=PX, y0=PY, s=PS, n=PN, lo=lo, hi=hi, nn=PK, sw=s, h=len(b1), dziura=[CX0 + 1.15, CY0 + 1.15, CX0 + CS - 1.15, CY0 + CS - 1.15]), open(os.path.join(DANE, "podworko.json"), "w")); log("gotowe", len(b1), len(b2), lo, hi)
