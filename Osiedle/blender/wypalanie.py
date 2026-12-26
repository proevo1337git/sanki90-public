# -*- coding: utf-8 -*-
"""Wypalanie path-tracingu do tekstur/wierzchołków i eksport do ../dane."""
import bpy, os, json, zlib, time, math
import numpy as np
from narzedzia import *


def run(g):
    sc, OUT, FAST, log, G, OG = g["sc"], g["OUT"], g["FAST"], g["log"], g["G"], g["OG"]
    DST = os.path.join(g["HERE"], "..", "dane"); os.makedirs(DST, exist_ok=True); blob, META = bytearray(), dict(teksturki={}, siatki={}, bufory={}); only = [q for a in g["ARG"] if a.startswith("tylko=") for q in a[6:].split(",")]      # tylko=trawa,auta - przelicz wybrane, resztę weź z poprzedniego eksportu
    if only: OLD, OB = json.load(open(os.path.join(DST, "scena.json"))), open(os.path.join(DST, "scena.bin"), "rb").read()
    sc.cycles.use_denoising = False; sc.render.bake.use_pass_direct = sc.render.bake.use_pass_indirect = sc.render.bake.use_pass_color = True; sc.render.bake.margin = 3; sc.render.bake.margin_type = "EXTEND"; sc.cycles.use_adaptive_sampling = False
    ax = lambda V: np.stack([V[..., 0], V[..., 2], -V[..., 1]], -1)              # Blender Z-up -> three.js Y-up

    def put(name, a, delta=False):
        a = np.ascontiguousarray(a); st = a.reshape(len(a), -1)
        if delta: st = np.diff(st, axis=0, prepend=np.zeros((1, st.shape[1]), a.dtype))                             # różnice + kolumny
        raw = st.T.tobytes() if delta else a.tobytes(); c = zlib.compress(raw, 9); META["bufory"][name] = dict(o=len(blob), n=len(c), t=a.dtype.name, k=int(st.shape[1]), d=int(delta)); blob.extend(c); return name

    def keep(name):
        for k in [k for k in OLD["bufory"] if k.rsplit("_", 1)[0] == name]: m = OLD["bufory"][k]; META["bufory"][k] = dict(m, o=len(blob)); blob.extend(OB[m["o"]:m["o"] + m["n"]])
        META["siatki"][name] = OLD["siatki"][name]

    def sel(o):
        for q in bpy.context.view_layer.objects: q.select_set(False)
        o.select_set(True); bpy.context.view_layer.objects.active = o

    def tex(o, uvname, size, name, spp, q=91):
        if only and name not in only: META["teksturki"][name] = OLD["teksturki"][name]; return name
        im = bpy.data.images.new("w_" + name, size, size, float_buffer=True, is_data=True); o.data.uv_layers.active = o.data.uv_layers[uvname]; o.data.uv_layers[uvname].active_render = True
        for m in o.data.materials:
            nd = m.node_tree.nodes.get("cel") or m.node_tree.nodes.new("ShaderNodeTexImage"); nd.name = "cel"; nd.image = im; m.node_tree.nodes.active = nd
        sel(o); sc.cycles.samples = spp; bpy.ops.object.bake(type="DIFFUSE", target="IMAGE_TEXTURES", uv_layer=uvname, use_clear=True)
        a = np.empty(size * size * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(size, size, 4)[..., :3]; lum = a.max(-1); s = float(max(.05, np.percentile(lum[lum > 0], 99.95))) if (lum > 0).any() else 1.
        a = np.nan_to_num(a); rng = np.random.default_rng(1); e = np.clip(a / s, 0, 1) ** (1 / 3); e = np.clip(np.floor(e * 255 + rng.random((size, size, 1)).astype(np.float32)), 0, 255) / 255
        by = bpy.data.images.new("b_" + name, size, size, is_data=True); f = np.ones((size, size, 4), np.float32); f[..., :3] = e; by.pixels.foreach_set(f.ravel()); by.file_format = "WEBP"; p = os.path.join(DST, name + ".webp"); by.filepath_raw = p; by.save(filepath=p, quality=q)
        META["teksturki"][name] = dict(s=s, w=size); np.save(os.path.join(OUT, name + ".npy"), a.astype(np.float16)) if "surowe" in g["ARG"] else None
        for m in o.data.materials: m.node_tree.nodes.remove(m.node_tree.nodes["cel"])
        bpy.data.images.remove(im); bpy.data.images.remove(by); log("wypalono", name, size, "skala", round(s, 2), f"{os.path.getsize(p) / 1e6:.1f} MB"); return name
    # --- teren
    tex(g["TER"], "atlas", G, "teren", 40 if FAST else 192, 96); tex(g["OKO"], "atlas", 1024 if FAST else 3072, "okolica", 40 if FAST else 128, 84)
    n = 340 if FAST else 680
    for nm, zz, x0, y0, size, m in (("teren", g["z"], g["X0"], g["Y0"], g["S"], n), ("okolica", g["zo"], g["OX"], g["OY"], g["OS"], 400)):
        N = len(zz); zb = blur(zz, max(.4, N / m * .45)); f = np.clip(np.linspace(0, N, m + 1) - .5, 0, N - 1.001); i = f.astype(int); fr = f - i; a = zb[i] * (1 - fr)[:, None] + zb[i + 1] * fr[:, None]; h = a[:, i] * (1 - fr) + a[:, i + 1] * fr
        lo, hi = float(h.min()), float(h.max()); q = np.round((h - lo) / (hi - lo) * 65535).astype(np.uint16); META["siatki"][nm] = dict(typ="teren", n=m, x0=x0, y0=y0, s=size, lo=lo, hi=hi, h=put(nm + "_h", q, True))
        if nm == "okolica": META["siatki"][nm]["dziura"] = [g["X0"] + .4, g["Y0"] + .4, g["X0"] + g["S"] - .4, g["Y0"] + g["S"] - .4]
    # --- bloki
    for at in g["ATL"]:
        tex(at.ob, "atlas", at.size, at.name, 48 if FAST else 192, 90); META["siatki"][at.name] = dict(typ="atlas", p=put(at.name + "_p", ax(at.V).astype(np.float32)), u=put(at.name + "_u", at.U.astype(np.float32)))
    # --- drobnica: kolor na wierzchołkach; próbki lekko wciągnięte w głąb ścianek, żeby nie łapać styku ze ścianą
    for k, o in g["GOB"].items():
        V, N, C, A, R, F = g["GEO"][k].arrays(); me = o.data; F = o["F"] if "F" in o else F
        cen = V[F].mean(1); s = np.zeros_like(V); c = np.zeros(len(V), np.float32)
        for j in range(3): np.add.at(s, F[:, j], cen); np.add.at(c, F[:, j], 1)
        P = V + .13 * (s / np.maximum(c, 1)[:, None] - V) + N * np.minimum(.003, R * .2)[:, None]; me.vertices.foreach_set("co", P.astype(np.float32).ravel()); me.update()
    for k, o in g["GOB"].items():
        if only and k not in only: keep("g_" + k); continue
        V, N, C, A, R, F = g["GEO"][k].arrays(); me = o.data; at = me.color_attributes.new("wypal", "FLOAT_COLOR", "POINT"); me.color_attributes.active_color = me.color_attributes["wypal"]; sel(o); sc.cycles.samples = 48 if FAST else 256
        bpy.ops.object.bake(type="DIFFUSE", target="VERTEX_COLORS", use_clear=True); L = np.empty(len(V) * 4, np.float32); me.color_attributes["wypal"].data.foreach_get("color", L); L = np.nan_to_num(L.reshape(-1, 4)[:, :3])
        bad = L.max(1) < 2e-5; tot = int(bad.sum())
        for _ in range(3):
            if not bad.any(): break
            s = np.zeros_like(L); c = np.zeros(len(V), np.float32)
            for a, b in ((0, 1), (1, 2), (2, 0), (1, 0), (2, 1), (0, 2)): ok = ~bad[F[:, b]]; np.add.at(s, F[ok, a], L[F[ok, b]]); np.add.at(c, F[ok, a], 1)
            fx = bad & (c > 0); L[fx] = s[fx] / c[fx, None]; bad &= ~fx
        if k == "trawa":                                       # źdźbła prześwitują: bierz jaśniejszą stronę całego źdźbła
            E = (L / np.maximum(C, 1e-3)).reshape(-1, 5, 3); top = np.sort(E.max(1), 0)[int(len(E) * .75)]; e = np.maximum(E.max(1), .55 * top); L = C * np.repeat(e, 5, 0) * np.tile([.45, .45, .85, .85, 1.1], len(E))[:, None] * 1.25
        lo, hi = V.min(0), V.max(0); q = np.round((V - lo) / (hi - lo) * 65535).astype(np.uint16); sc_ = float(max(.3, np.percentile(L.max(1), 99.8))); w = (np.round(np.clip(R * 2000, 0, 255)).astype(np.uint16) << 8) | np.round(np.clip(A, 0, 1) * 255).astype(np.uint16)
        L8 = np.clip(np.floor(np.clip(L / sc_, 0, 1) ** (1 / 3) * 255 + .5), 0, 255).astype(np.uint8); nn = ax(N); N8 = np.round(np.clip(nn, -1, 1) * 127).astype(np.int8); gn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); fl = (gn * N[F].mean(1)).sum(1) < 0; F = np.where(fl[:, None], F[:, ::-1], F)
        META["siatki"]["g_" + k] = dict(typ="drobne", lo=lo.tolist(), hi=hi.tolist(), s=sc_, p=put(f"g_{k}_p", np.c_[q, w], True), n=put(f"g_{k}_n", np.c_[N8, np.zeros(len(V), np.int8)], True), c=put(f"g_{k}_c", np.c_[L8, np.zeros(len(V), np.uint8)], True), i=put(f"g_{k}_i", F.ravel().astype(np.uint32).reshape(-1, 3), True)); log("wierzcholki", k, len(V), "czarne", tot, "->", int(bad.sum()))
    # --- szyby
    V = np.concatenate([p for p, _, _ in g["PANES"]]); META["siatki"]["szyby"] = dict(typ="szyby", p=put("szyby_p", ax(V).astype(np.float32)), u=put("szyby_u", g["U"].astype(np.float32)), c=put("szyby_c", g["pc"].astype(np.float32)))
    WA = g["window_atlas"](1024 if FAST else 2048); s = float(np.percentile(WA, 99.9)); by = bpy.data.images.new("wn", WA.shape[1], WA.shape[0], is_data=True); f = np.ones((*WA.shape[:2], 4), np.float32); f[..., :3] = np.clip(WA / s, 0, 1) ** (1 / 3); by.pixels.foreach_set(f.ravel()); by.file_format = "WEBP"; p = os.path.join(DST, "wnetrza.webp"); by.filepath_raw = p; by.save(filepath=p, quality=90); META["teksturki"]["wnetrza"] = dict(s=s, w=WA.shape[1])
    v3 = lambda p: [p[0], p[2], -p[1]]
    META["lampy"] = [dict(p=v3(l["p"]), P=l["P"], c=l["c"], k=l["k"], d=[l["d"][0], 0, -l["d"][1]]) for l in g["LAMPS"]]; META["wejscia"] = [v3(p) for p in g["ENT"]]
    META["kamery"] = {i: dict(p=v3(c["C"]), r=v3(c["R"][0]), u=[-q for q in v3(c["R"][1])], f=v3(c["R"][2]), fw=c["f"]) for i, c in g["CAMS"].items()}
    open(os.path.join(DST, "scena.bin"), "wb").write(blob); json.dump(META, open(os.path.join(DST, "scena.json"), "w")); log("scena.bin", round(len(blob) / 1e6, 1), "MB")
