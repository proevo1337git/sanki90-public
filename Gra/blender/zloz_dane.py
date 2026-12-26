# -*- coding: utf-8 -*-
"""Składa dane gry: siatki z build/*.npz + zacienienie (AO) + tekstury WebP -> dane/gra.json, gra.bin, *.webp"""
import bpy, os, json, zlib, math
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
D = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(D, "..", "build"); O = os.path.join(D, "..", "dane"); os.makedirs(O, exist_ok=True)
blob, buf, gi = bytearray(), {}, {}


def dodaj(n, a, typ, k, delta=True, **m):
    a = np.asarray(a).reshape(-1, k); w = a.astype(typ)
    if delta: q = w.astype(np.int64); w = np.concatenate([q[:1], np.diff(q, axis=0)]).T.astype(typ).reshape(-1)          # kanałami, różnicowo
    z = zlib.compress(w.tobytes(), 9); buf[n] = dict(o=len(blob), n=len(z), t=np.dtype(typ).name, k=k, d=int(delta), **m); blob.extend(z)


def q16(n, a): a = np.asarray(a, np.float64); a = a.reshape(-1, a.shape[-1]); lo, hi = a.min(0), a.max(0); hi = np.maximum(hi, lo + 1e-6); dodaj(n, np.round((a - lo) / (hi - lo) * 65535), np.uint16, a.shape[1], lo=lo.tolist(), hi=hi.tolist())


def nrm(n, a, ao): dodaj(n, np.concatenate([np.round(a * 127), np.round(ao * 127)[:, None]], 1), np.int8, 4)


g = np.random.default_rng(1).normal(size=(40, 3)); KIER = g / np.linalg.norm(g, axis=1, keepdims=True)


def ao(P, N, bry, dl):
    V = np.concatenate([b[0] for b in bry]); o = np.cumsum([0] + [len(b[0]) for b in bry]); T = np.concatenate([b[1] + i for b, i in zip(bry, o)]); t = BVHTree.FromPolygons(V.tolist(), T.tolist()); r = np.empty(len(P), np.float32)
    for i, (p, n) in enumerate(zip(P, N)):
        s = w = 0.; p = Vector(p + n * .0012)
        for d in KIER:
            c = d @ n
            if c < 0: d, c = -d, -c
            h = t.ray_cast(p, Vector(d), dl); w += c; s += c * (1. if h[0] is None else min(1., (h[3] / dl) ** .7))
        r[i] = s / w
    return r


# układ gry: x = prawo, y = góra, -z = przód. Dłoń: (x, z, -y); sanie i nogi: (y, z, x)
RK = lambda a: np.stack([a[..., 0], a[..., 2], -a[..., 1]], -1); SN = lambda a: np.stack([a[..., 1], a[..., 2], a[..., 0]], -1)
d = np.load(os.path.join(B, "dlonie.npz")); el = ("rekawiczka", "sciagacz", "rekaw")
for i in range(3):
    br = [(d[f"{e}_p{i}"], d[e + "_t"]) for e in el]
    for e in el: a = ao(d[f"{e}_p{i}"], d[f"{e}_n{i}"], br, .035); q16(f"{e}_p{i}", RK(d[f"{e}_p{i}"])); nrm(f"{e}_n{i}", RK(d[f"{e}_n{i}"]), a); print(e, i, a.mean())
    q16(f"meszek_p{i}", RK(d[f"meszek_p{i}"]).reshape(-1, 9))
for e in el: q16(e + "_uv", d[e + "_uv"]); dodaj(e + "_t", d[e + "_t"], np.uint32, 3)
q16("meszek_uv", d["meszek_uv"])
s = np.load(os.path.join(B, "sanie.npz")); q16("sanie_p", SN(s["p"])); nrm("sanie_n", SN(s["n"]), np.ones(len(s["p"]))); q16("sanie_uv", s["uv"]); dodaj("sanie_t", s["t"], np.uint32, 3)
n = np.load(os.path.join(B, "nogi.npz")); M = np.array((1, -1, 1.)); br = []
for e in ("nogawka", "but"): br += [(n[e + "_p"], n[e + "_t"]), (n[e + "_p"] * M, n[e + "_t"])]
for e in ("nogawka", "but"): q16(e + "_p", SN(n[e + "_p"])); nrm(e + "_n", SN(n[e + "_n"]), ao(n[e + "_p"], n[e + "_n"], br, .10)); dodaj(e + "_t", n[e + "_t"], np.uint32, 3)
q16("nogawka_uv", n["nogawka_uv"]); dodaj("but_c", np.round(np.cbrt(np.c_[n["but_c"], n["but_c"][:, 0]]) * 255), np.uint8, 4)
w = np.load(os.path.join(B, "nawierzchnia.npy")); dodaj("nawierzchnia", np.clip(np.round(w * 255), 0, 255), np.uint8, 2)


def webp(src, out, rozm=None, q=92, alfa=None):
    im = bpy.data.images.load(os.path.join(B, src))
    if rozm: im.scale(*rozm)
    a = np.empty(len(im.pixels), np.float32); im.pixels.foreach_get(a); im.pixels.foreach_set(a); im.update()                       # wymusza ponowne kodowanie
    im.file_format = "WEBP"; im.save(filepath=os.path.join(O, out), quality=q)
webp("sanie_kolor.png", "sanie_kolor.webp", q=93); webp("sanie_normal.png", "sanie_normal.webp", (1024, 1024), 95); webp("sanie_ao.png", "sanie_ao.webp", (1024, 1024), 88); webp("dzianina.png", "dzianina.webp", q=100)
for s_ in ("lewy", "prawy"): webp(f"rekaw_{s_}.png", f"rekaw_{s_}.webp", (1024, 854), 94)
webp("szwy_lewy.png", "szwy.webp", q=92)
open(os.path.join(O, "gra.bin"), "wb").write(blob); json.dump(dict(bufory=buf), open(os.path.join(O, "gra.json"), "w")); print("bin", len(blob) / 1e6, [(f, os.path.getsize(os.path.join(O, f)) // 1000) for f in os.listdir(O)])
