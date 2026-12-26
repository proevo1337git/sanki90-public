# -*- coding: utf-8 -*-
"""Lekkie wersje modeli do gry: dłonie (3 pozy), sanie (atlas z wypalonym kolorem i normalnymi), nogi chłopca.
blender -b --factory-startup --python eksport.py -- [dlonie] [sanie] [nogi]   (bez argumentów: wszystko)"""
import bpy, sys, os, math, json, zlib
import numpy as np
from mathutils import Vector
D = os.path.dirname(os.path.abspath(__file__)); PRJ = os.path.join(D, "..", ".."); OUT = os.path.join(D, "..", "build"); os.makedirs(OUT, exist_ok=True)
AR = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []; CO = AR or ["dlonie", "sanie", "nogi"]
sm = lambda x, a, b: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def pobierz(me):
    """Trójkąty z rozdzielonymi wierzchołkami tam, gdzie różni się UV. Zwraca idx źródłowy, UV, trójkąty."""
    me.calc_loop_triangles(); n = len(me.loops); lv = np.empty(n, np.int32); me.loops.foreach_get("vertex_index", lv); uvs = []
    for l in me.uv_layers: u = np.empty(n * 2, np.float32); l.uv.foreach_get("vector", u); uvs.append(u.reshape(-1, 2))
    tl = np.empty(len(me.loop_triangles) * 3, np.int32); me.loop_triangles.foreach_get("loops", tl)
    key = np.concatenate([lv[:, None].astype(np.float64)] + [np.round(u.astype(np.float64), 4) for u in uvs], 1); _, a, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
    return lv[a], [u[a] for u in uvs], inv.ravel()[tl].reshape(-1, 3)


def wierzch(me): v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", v); return v.reshape(-1, 3)


def normalne(V, T, wsp=None):
    n = np.cross(V[T[:, 1]] - V[T[:, 0]], V[T[:, 2]] - V[T[:, 0]]); k = wsp if wsp is not None else np.arange(len(V)); N = np.zeros((k.max() + 1, 3))
    for i in range(3): np.add.at(N, k[T[:, i]], n)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12); return N[k]


def uprosc(o, r):
    """Kopia obiektu bez szkieletu, uproszczona do ułamka r."""
    c = o.copy(); c.data = o.data.copy(); c.animation_data_clear(); c.parent = None; bpy.context.scene.collection.objects.link(c)
    for m in list(c.modifiers):
        if m.type in ("ARMATURE", "SUBSURF"): c.modifiers.remove(m)
    if r < 1: d = c.modifiers.new("d", "DECIMATE"); d.ratio = r; d.use_collapse_triangulate = True
    bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(c.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get()); g = [v.name for v in c.vertex_groups]; bpy.data.objects.remove(c); return me, g


def obraz(im, plik, w, h, f="PNG", linia=False):
    c = im.copy(); c.scale(w, h); a = np.empty(w * h * 4, np.float32); c.pixels.foreach_get(a); n = bpy.data.images.new("t", w, h, alpha=False); n.colorspace_settings.name = "Non-Color" if im.colorspace_settings.name == "Non-Color" else "sRGB"; n.pixels.foreach_set(a); zapisz(n, plik)


def zapisz(n, plik): n.filepath_raw = os.path.join(OUT, plik); n.file_format = "PNG"; n.save()


# =================================================================== DŁONIE
def R(axis, deg):
    a = np.array(axis, float); a /= np.linalg.norm(a); t = math.radians(deg); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]]); return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def dlonie():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(PRJ, "Dlonie", "dlonie.blend")); O = bpy.data.objects; arm = O["Szkielet_L"].data; B = {}
    for b in arm.bones: B[b.name] = (b.parent.name if b.parent else None, np.array(b.head_local), np.array(b.tail_local))
    th = [np.array(B[f"kciuk_{i}"][1]) for i in (1, 2, 3)]; ta = th[2] - th[1]; ta /= np.linalg.norm(ta); tn = np.cross(ta, (0, 0, 1))
    F = ("wskazujacy", "srodkowy", "serdeczny", "maly")
    # poza: nadgarstek, zgięcia palców, rozstaw, kciuk
    POZY = [dict(dlon=R(X, 16) @ R(Z, 0), p=[(70, 88, 52), (74, 90, 54), (78, 90, 54), (80, 88, 52)], s=(-3, 0, 3, 6), k=((.46, .40, -.79), (.05, .75, -.66), (-.75, .60, -.25))),
            dict(dlon=R(X, 2) @ R(Z, 0), p=[(78, 94, 58), (81, 95, 60), (84, 95, 60), (86, 92, 58)], s=(-3, 0, 3, 7), k=((.42, .42, -.80), (0, .76, -.65), (-.80, .54, -.25))),
            dict(dlon=R(X, 24) @ R(Z, 6), p=[(12, 14, 8), (8, 12, 8), (11, 14, 9), (16, 16, 10)], s=(-5, -1, 3, 9), k=((.80, .60, .02), (.74, .66, -.05), (.70, .70, -.12)))]

    def skin(poza):
        M = {}
        def lok(n):
            if n == "dlon": return poza["dlon"]
            if n.startswith("kciuk"):
                j = int(n[-1]); A = np.eye(3); a = ta
                for i in range(j):
                    b = np.array(poza["k"][i], float); b /= np.linalg.norm(b); ax = np.cross(a, b); q = np.linalg.norm(ax); G = R(ax, math.degrees(math.atan2(q, a @ b))) if q > 1e-6 else np.eye(3); L_ = A.T @ G @ A; A = G @ A; a = b
                return L_
            f, j = n.rsplit("_", 1) if "_" in n else (None, 0)
            if f in F: i = F.index(f); j = int(j); return (R(Z, poza["s"][i]) if j == 1 else np.eye(3)) @ R(X, -poza["p"][i][j - 1])
            return np.eye(3)
        def mac(n):
            if n in M: return M[n]
            pr, h, _ = B[n]; r = lok(n); A = np.eye(4); A[:3, :3] = r; A[:3, 3] = h - r @ h; M[n] = (mac(pr) if pr else np.eye(4)) @ A; return M[n]
        for n in B: mac(n)
        return M
    MM = [skin(p) for p in POZY]; res = {}

    def poz(V, W, names):
        o = []
        for M in MM:
            A = np.stack([M[n] for n in names]); T = np.einsum("vb,bij->vij", W, A); o.append(np.einsum("vij,vj->vi", T[:, :3, :3], V) + T[:, :3, 3])
        return o
    for nm, ob, r in (("rekawiczka", "Rekawiczka_L", .115), ("sciagacz", "Sciagacz_rekawa_L", .14), ("rekaw", "Rekaw_L", .34)):
        me, g = uprosc(O[ob], r); V = wierzch(me); W = np.zeros((len(V), len(g)))
        for v in me.vertices:
            for q in v.groups: W[v.index, q.group] = q.weight
        W /= np.maximum(W.sum(1, keepdims=True), 1e-6); src, uv, T = pobierz(me); PP = poz(V, W, g)
        for i, P in enumerate(PP): res[f"{nm}_p{i}"] = P[src].astype(np.float32); res[f"{nm}_n{i}"] = normalne(P[src], T, src).astype(np.float32)
        res[nm + "_uv"] = uv[0]; res[nm + "_t"] = T.astype(np.uint32); print(nm, len(src), len(T))
        if len(uv) > 1: res[nm + "_uv2"] = uv[1]
    # meszek: podzbiór włókien, środek + kierunek szerokości
    o = O["Meszek_L"]; V = wierzch(o.data).reshape(-1, 6, 3); NH = 15000; q = np.sort(np.random.default_rng(3).choice(len(V), NH, replace=False)); g = [v.name for v in o.vertex_groups]; W = np.zeros((NH, len(g)))
    for i, k in enumerate(q):
        for w in o.data.vertices[int(k) * 6].groups: W[i, w.group] = w.weight
    W /= W.sum(1, keepdims=True); H = V[q]; ctr = np.stack([(H[:, 0] + H[:, 1]) / 2, (H[:, 2] + H[:, 3]) / 2, (H[:, 4] + H[:, 5]) / 2], 1)
    for i, P in enumerate(poz(ctr.reshape(-1, 3), np.repeat(W, 3, 0), g)): res[f"meszek_p{i}"] = P.astype(np.float32).reshape(-1, 3, 3)
    u = np.empty(len(o.data.loops) * 2, np.float32); o.data.uv_layers[0].uv.foreach_get("vector", u); res["meszek_uv"] = u.reshape(-1, 4, 2)[:, 0][q]
    # oś liny w pięści: środek otworu między palcami a dłonią
    for i, M in enumerate(MM):
        c = []
        for f in ("srodkowy", "serdeczny"):
            t = lambda n, p: (M[n] @ np.r_[p, 1])[:3]; c += [t(f + "_1", B[f + "_1"][1]), t(f + "_2", B[f + "_2"][1]), t(f + "_3", B[f + "_3"][1]), t(f + "_3", B[f + "_3"][2])]
        print("poza", i, "chwyt", np.round(np.mean(c, 0), 4), "kostki", np.round(c[0], 4), "opuszek", np.round(c[3], 4))
    np.savez(os.path.join(OUT, "dlonie.npz"), **res)
    obraz(bpy.data.images["oczko_dzianiny"], "dzianina.png", 192, 160)
    for s in ("lewy", "prawy"): obraz(bpy.data.images["panele_" + s], f"rekaw_{s}.png", 1536, 1280); obraz(bpy.data.images["szwy_" + s], f"szwy_{s}.png", 1536, 1280)


# =================================================================== SANIE
def sanie():
    bpy.ops.wm.open_mainfile(filepath=os.path.join(PRJ, "Sanie", "sanie.blend")); sc = bpy.context.scene; hi, lo = [], []; root = sc.collection
    cel = {"Listwa": .10, "Ploza": .10, "Tasma": .06, "Drazek": .10, "Poprzeczka": .08, "Nozka": .10, "Wezel": .22, "Fredzel": .22, "Lina_na": .14, "Drut": .16, "Sznurek": .2, "Papier": .3}
    for o in list(bpy.data.objects):
        if o.type != "MESH" or o.name in ("Tlo", "Lina_glowna", "Meszek_liny"):
            if o.type != "EMPTY": o.hide_render = True
            continue
        r = next((v for k, v in cel.items() if o.name.startswith(k)), .5); dg = bpy.context.evaluated_depsgraph_get(); hi.append(o)
        c = o.copy(); c.data = o.data.copy(); root.objects.link(c); d = c.modifiers.new("d", "DECIMATE"); d.ratio = r; lo.append(c)
    bpy.ops.object.select_all(action="DESELECT")
    for c in lo: c.select_set(True)
    bpy.context.view_layer.objects.active = lo[0]; bpy.ops.object.convert(target="MESH"); bpy.ops.object.parent_clear(type="CLEAR_KEEP_TRANSFORM"); bpy.ops.object.join(); L = bpy.context.view_layer.objects.active; bpy.ops.object.transform_apply()
    for u in list(L.data.uv_layers): L.data.uv_layers.remove(u)
    L.data.uv_layers.new(name="A"); L.data.materials.clear(); m = bpy.data.materials.new("bake"); m.use_nodes = True; L.data.materials.append(m); L.data.polygons.foreach_set("material_index", [0] * len(L.data.polygons))
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=.0012, area_weight=.2, scale_to_bounds=False); bpy.ops.object.mode_set(mode="OBJECT"); L.data.shade_smooth()
    print("sanie low", len(L.data.vertices), sum(len(p.vertices) - 2 for p in L.data.polygons))
    sc.render.engine = "CYCLES"; sc.cycles.device = "GPU"; pr = bpy.context.preferences.addons["cycles"].preferences; pr.compute_device_type = "OPTIX"; pr.get_devices()
    for d in pr.devices: d.use = d.type == "OPTIX"
    sc.cycles.use_denoising = False; N = 2048; b = sc.render.bake; b.use_selected_to_active = True; b.cage_extrusion = .0022; b.max_ray_distance = .006; b.margin = 6; b.use_clear = True
    bpy.ops.object.select_all(action="DESELECT")
    for o in hi: o.hide_render = False; o.hide_set(False); o.select_set(True)
    L.select_set(True); bpy.context.view_layer.objects.active = L; t = m.node_tree.nodes.new("ShaderNodeTexImage"); m.node_tree.nodes.active = t
    def piecz(nazwa, typ, spp, cs, **k):
        im = bpy.data.images.new(nazwa, N, N, alpha=False, float_buffer=False, is_data=cs); t.image = im; sc.cycles.samples = spp; bpy.ops.object.bake(type=typ, **k); a = np.empty(N * N * 4, np.float32); im.pixels.foreach_get(a); return im, a.reshape(N, N, 4)
    im, a = piecz("kolor", "DIFFUSE", 24, False, pass_filter={"COLOR"}); zapisz(im, "sanie_kolor.png"); print("kolor", a[..., :3].mean())
    im, a = piecz("nrm", "NORMAL", 16, True, normal_space="OBJECT"); zapisz(im, "sanie_normal.png")
    b.use_selected_to_active = False; bpy.ops.object.select_all(action="DESELECT"); L.select_set(True)
    for o in hi: o.hide_render = True
    for o in bpy.data.objects:
        if o.type == "LIGHT": o.hide_render = True
    im, a = piecz("ao", "AO", 96, True); zapisz(im, "sanie_ao.png")
    src, uv, T = pobierz(L.data); V = wierzch(L.data)[src]; np.savez(os.path.join(OUT, "sanie.npz"), p=V, n=normalne(V, T, src).astype(np.float32), uv=uv[0], t=T.astype(np.uint32)); print("sanie", len(V), len(T), V.min(0), V.max(0))


# =================================================================== NOGI (pozycja siedząca na saniach, układ sań: przód = -X, metry)
def nogi():
    import openvdb
    from mathutils import noise
    bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; res = {}; SL = 5.0
    bio, kol, kos = np.array((.27, .095, .365)), np.array((-.075, .135, .545)), np.array((-.355, .118, .365))
    # --- nogawka: za długa rura materiału ściśnięta między biodrem, kolanem i cholewką (symulacja tkaniny jak w rękawach)
    NA, NS = 168, 190; ts = np.linspace(0, 1, NS); L1, L2 = np.linalg.norm(kol - bio), np.linalg.norm(kos - kol); k = L1 / (L1 + L2)
    P = np.array([bio + (kol - bio) * t / k if t < k else kol + (kos - kol) * (t - k) / (1 - k) for t in ts]); w = np.exp(-((np.arange(-40, 41)) / 13.) ** 2); w /= w.sum(); pad = np.vstack([2 * P[0] - P[40:0:-1], P, 2 * P[-1] - P[-2:-42:-1]]); C = np.stack([np.convolve(pad[:, i], w, "valid") for i in range(3)], 1)
    Tn = np.gradient(C, axis=0); Tn /= np.linalg.norm(Tn, axis=1, keepdims=True); sd = np.cross(Tn, (0, 0, 1.)); sd /= np.linalg.norm(sd, axis=1, keepdims=True); up = np.cross(sd, Tn); ang = np.linspace(0, 2 * math.pi, NA, endpoint=False)
    def rura(r, sc_=1., dl=1.):
        V = []
        for i, t in enumerate(ts):
            for j, a in enumerate(ang):
                e = .0045 * noise.noise((math.cos(a) * 1.8, math.sin(a) * 1.8, t * 9)) + .0016 * noise.noise((math.cos(a) * 6, math.sin(a) * 6, t * 40)); q = (r(t) + e) * sc_; V.append(C[i] * 1. + (C[i] - C[NS // 2]) * (dl - 1) + sd[i] * math.cos(a) * q + up[i] * math.sin(a) * q)
        return np.array(V)
    rr = lambda t: .088 - .020 * t + .004 * math.exp(-((t - k) / .08) ** 2); BV = rura(rr, 1.04, 1.13); KV = rura(lambda t: .080 - .034 * t)
    SQ = np.array([(i * NA + j, (i + 1) * NA + j, (i + 1) * NA + (j + 1) % NA, i * NA + (j + 1) % NA) for i in range(NS - 1) for j in range(NA)]); c = (BV[SQ[0]].mean(0) - C[0]); n = np.cross(BV[SQ[0][2]] - BV[SQ[0][0]], BV[SQ[0][3]] - BV[SQ[0][1]]); SQ = SQ if n @ c > 0 else SQ[:, ::-1]
    me = bpy.data.meshes.new("n"); me.from_pydata((BV * SL).tolist(), [], SQ.tolist()); me.update(); s = bpy.data.objects.new("n", me); sc.collection.objects.link(s); s.shape_key_add(name="Basis"); kb = s.shape_key_add(name="cel"); kb.data.foreach_set("co", (KV * SL).ravel().astype(np.float32)); kb.value = 0; kb.keyframe_insert("value", frame=1); kb.value = 1; kb.keyframe_insert("value", frame=40)
    vg = s.vertex_groups.new(name="pin"); vg.add(list(range(NA)) + list(range((NS - 1) * NA, NS * NA)), 1., "REPLACE"); ik = int(k * NS)
    for d in range(-9, 10): vg.add([(ik + d) * NA + j for j in range(NA) if math.sin(ang[j]) > .1], .22 * (1 - abs(d) / 10), "REPLACE")
    vs = s.vertex_groups.new(name="szwy")
    for i in range(NS):
        for j in range(NA):
            q = max(max(0, 1 - min(abs((j - j0 + NA // 2) % NA - NA // 2) for j0 in (0, NA // 2)) / 1.6), max(0, 1 - min(abs(i - ik + 26), abs(i - ik - 26)) / 1.4))
            if q > 0: vs.add([i * NA + j], q, "REPLACE")
    md = s.modifiers.new("t", "CLOTH"); q = md.settings; q.quality = 7; q.mass = .22; q.air_damping = 2.; q.tension_stiffness = q.compression_stiffness = 30; q.shear_stiffness = 9; q.bending_stiffness = .55; q.tension_damping = q.compression_damping = 12; q.shear_damping = 8; q.bending_damping = .5; q.vertex_group_mass = "pin"; q.vertex_group_shrink = "szwy"; q.shrink_min = 0; q.shrink_max = .12; q.use_pressure = True; q.uniform_pressure_force = 1.0; q.effector_weights.gravity = 0; md.collision_settings.use_collision = False; md.point_cache.frame_end = 58; sc.frame_end = 58
    for f in range(1, 59): sc.frame_set(f)
    em = s.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh(); SV = wierzch(em).copy() / SL; print("nogawka", SV.min(0), SV.max(0), np.isnan(SV).any())
    uv = np.array([(j / NA, i / (NS - 1)) for i in range(NS) for j in range(NA)], np.float32)
    n2 = bpy.data.meshes.new("nog"); n2.from_pydata(SV.tolist(), [], SQ.tolist()); u = n2.uv_layers.new(name="u"); fu = uv[SQ].copy(); wr = fu[..., 0].max(1) - fu[..., 0].min(1) > .5; fu[wr, :, 0] = np.where(fu[wr, :, 0] < .5, fu[wr, :, 0] + 1, fu[wr, :, 0]); u.uv.foreach_set("vector", fu.ravel()); no = bpy.data.objects.new("nog", n2); sc.collection.objects.link(no)
    me, _ = uprosc(no, .32); V = wierzch(me); src, uvs, T = pobierz(me); res["nogawka_p"] = V[src]; res["nogawka_n"] = normalne(V[src], T, src).astype(np.float32); res["nogawka_uv"] = uvs[0]; res["nogawka_t"] = T.astype(np.uint32); print("nogawka", len(src), len(T))
    # --- śniegowiec "relaks": pole odległości w układzie buta [mm] (y do przodu, z w górę)
    vox = 1.6; g = [np.arange(l, h, vox, dtype=np.float32) for l, h in zip((-75, -95, -14), (75, 190, 215))]; PX, PY, PZ = np.meshgrid(*g, indexing="ij")
    def cap(a, b, ra, rb): a, b = np.array(a, float), np.array(b, float); d = b - a; q = np.stack([PX - a[0], PY - a[1], PZ - a[2]], -1); h = np.clip((q @ d) / (d @ d), 0, 1); return np.linalg.norm(q - h[..., None] * d, axis=-1) - (ra + (rb - ra) * h)
    smin = lambda a, b, k_: np.minimum(a, b) - np.maximum(k_ - np.abs(a - b), 0) ** 2 / k_ * .25
    chol = np.maximum(np.sqrt((PX / 1.) ** 2 + ((PY + 18) / 1.12) ** 2) - (57 + 9 * sm(PZ, 90, 200)), np.abs(PZ - 110) - 96) - 5; stopa = cap((0, -28, 40), (0, 112, 34), 45, 41); d = smin(chol, stopa, 46); d = np.maximum(d, 4 - PZ)
    rowki = sum(np.exp(-((PZ - z0 + .02 * PY) / 3.2) ** 2) for z0 in (92, 128, 164)) * sm(PZ, 70, 90); d += 3.4 * rowki; pod = np.maximum(np.minimum(cap((0, -34, 8), (0, 116, 8), 51, 47), 1e3), np.maximum(PZ - 24, -8 - PZ)) - 1.5; biez = np.where(PZ < 0, 5 * (np.sin(PY * .42) > .2), 0) ; d = np.minimum(d, pod + biez)
    gr = openvdb.FloatGrid(background=5.); gr.copyFromArray(np.clip(d, -5, 5).astype(np.float32)); V, Q = gr.convertToQuads(isovalue=0.); V = V.astype(float) * vox + (-75, -95, -14); Q = Q.astype(int)[:, ::-1]; n = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]])
    if (n * (V[Q].mean(1) - V.mean(0))).sum() < 0: Q = Q[:, ::-1]
    n2 = bpy.data.meshes.new("but"); n2.from_pydata((V * .001).tolist(), [], Q.tolist()); bo = bpy.data.objects.new("but", n2); sc.collection.objects.link(bo); me, _ = uprosc(bo, .11); V = wierzch(me); src, _, T = pobierz(me); V = V[src]; loc = V * 1000
    f = np.array((-1., -.05, .0)); f /= np.linalg.norm(f); th = math.radians(24); fwd = np.array((-math.cos(th), .10, math.sin(th))); fwd /= np.linalg.norm(fwd); si = np.cross(fwd, (0, 0, 1.)); si /= np.linalg.norm(si); u3 = np.cross(si, fwd); org = kos - u3 * .150 + fwd * .015
    W = org + V[:, :1] * si + V[:, 1:2] * fwd + V[:, 2:] * u3; N = normalne(W, T, src)
    lin = lambda r, g_, b_: (np.array((r, g_, b_)) / 255.) ** 2.2; col = np.tile(lin(38, 46, 84), (len(V), 1)); z = loc[:, 2]
    for a, b, c in ((112, 126, lin(206, 40, 52)), (130, 144, lin(228, 222, 210)), (148, 161, lin(24, 128, 106))): col = np.where(((z > a) & (z < b))[:, None], c, col)
    col = np.where((z < 25)[:, None], lin(196, 190, 178), col); col = np.where(((z < 60) & (z >= 25) & (loc[:, 1] > 70))[:, None], lin(30, 34, 58), col)
    res["but_p"] = W.astype(np.float32); res["but_n"] = N.astype(np.float32); res["but_c"] = col.astype(np.float32); res["but_t"] = T.astype(np.uint32); print("but", len(W), len(T), W.min(0), W.max(0)); np.savez(os.path.join(OUT, "nogi.npz"), **res)


for c in CO: globals()[c]()
