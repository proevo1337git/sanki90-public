# -*- coding: utf-8 -*-
"""Wspólne narzędzia: szumy, siatki szczegółów, atlas map światła."""
import bpy, math
import numpy as np


def lin(r, g=None, b=None):
    c = np.array([r, g, b] if g is not None else r, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def sm(x, a, b):
    t = np.clip((np.asarray(x, np.float32) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def spectral(shape, res, lo, hi, beta=1.0, seed=0, aniso=(1, 1)):
    """Kafelkowalny szum pasmowy: długości fal lo..hi [m] przy rozdzielczości res [m/px]; odch. std = 1."""
    h, w = shape; rng = np.random.default_rng(seed)
    fy = np.fft.fftfreq(h, res)[:, None] * aniso[1]; fx = np.fft.rfftfreq(w, res)[None, :] * aniso[0]
    f = np.sqrt(fx * fx + fy * fy).astype(np.float32); f[0, 0] = 1
    amp = f ** (-(beta + 1)) * (f > 1 / hi) * np.exp(-(f * lo) ** 2 * .7)
    F = np.fft.rfft2(rng.standard_normal(shape).astype(np.float32)) * amp; o = np.fft.irfft2(F, s=shape).astype(np.float32)
    return (o - o.mean()) / (o.std() + 1e-9)


def blur(a, px):
    h, w = a.shape; fy = np.fft.fftfreq(h)[:, None]; fx = np.fft.rfftfreq(w)[None, :]
    return np.fft.irfft2(np.fft.rfft2(a) * np.exp(-2 * (math.pi * px) ** 2 * (fx * fx + fy * fy)), s=a.shape).astype(np.float32)


def rotz(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d)); return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]])


def tangents(P):
    T = np.gradient(P, axis=0); return T / np.maximum(np.linalg.norm(T, axis=1, keepdims=True), 1e-9)


SNOW = np.array([.80, .82, .86])


class Geo:
    """Siatka szczegółów oświetlana analitycznie w przeglądarce: pozycja, normalna, albedo, połysk, promień."""
    def __init__(s): s.V, s.N, s.C, s.A, s.R, s.F, s.n = [], [], [], [], [], [], 0

    def add(s, V, N, C, F, a=0., r=1.):
        V = np.asarray(V, np.float32); k = len(V)
        s.V.append(V); s.N.append(np.asarray(N, np.float32)); s.C.append(np.broadcast_to(np.asarray(C, np.float32), (k, 3)))
        s.A.append(np.broadcast_to(np.float32(a), (k,))); s.R.append(np.broadcast_to(np.asarray(r, np.float32), (k,)))
        s.F.append(np.asarray(F, np.int64) + s.n); s.n += k

    def merge(s, g, M=np.eye(3), t=(0, 0, 0)):
        V, N, C, A, R, F = g.arrays(); s.add(V @ M.T + np.array(t), N @ M.T, C, F, 0, 1); s.A[-1] = A; s.R[-1] = R

    def arrays(s):
        return [np.concatenate(x) for x in (s.V, s.N, s.C, s.A, s.R, s.F)]

    def quad(s, p, col, a=0.):
        p = np.asarray(p, float); n = np.cross(p[1] - p[0], p[2] - p[0]); n /= np.linalg.norm(n) + 1e-12
        s.add(p, np.repeat(n[None], 4, 0), col, [(0, 1, 2), (0, 2, 3)], a)

    def box(s, c, size, col, M=np.eye(3), a=0., top=None):
        c = np.asarray(c, float); h = np.asarray(size, float) / 2
        for ax in range(3):
            for sg in (-1, 1):
                u, v = [(1, 2), (2, 0), (0, 1)][ax]; n = np.zeros(3); n[ax] = sg; P = []
                for (i, j) in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                    q = np.zeros(3); q[ax] = sg * h[ax]; q[u] = i * h[u] * sg; q[v] = j * h[v]; P.append(M @ q + c)
                s.add(P, np.repeat((M @ n)[None], 4, 0), top if (top is not None and ax == 2 and sg == 1) else col, [(0, 1, 2), (0, 2, 3)], a)

    def tube(s, P, r, col, sides=6, a=0., squash=1., caps=False):
        P = np.asarray(P, float); T = tangents(P); k = len(P); r = np.broadcast_to(np.asarray(r, float), (k,))
        ref = np.array([0, 0, 1.0]) if abs(T[0][2]) < .9 else np.array([1.0, 0, 0])
        N = np.cross(T, ref); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9; B = np.cross(N, T)
        th = np.arange(sides) * 2 * math.pi / sides
        D = N[:, None] * np.cos(th)[None, :, None] + B[:, None] * np.sin(th)[None, :, None] * squash
        V = P[:, None] + D * r[:, None, None]; nn = D / (np.linalg.norm(D, axis=2, keepdims=True) + 1e-9)
        i = np.arange(k - 1)[:, None] * sides; j = np.arange(sides)[None]; j2 = (j + 1) % sides
        F = np.concatenate([np.stack([i + j, i + sides + j2, i + j2], -1).reshape(-1, 3), np.stack([i + j, i + sides + j, i + sides + j2], -1).reshape(-1, 3)])
        C = np.asarray(col, float); C = np.repeat(C, sides, 0) if C.ndim == 2 else C
        s.add(V.reshape(-1, 3), nn.reshape(-1, 3), C, F, a, np.repeat(r, sides))
        if caps:
            for e, sg in ((0, -1), (k - 1, 1)):
                s.add(np.vstack([V[e], P[e:e + 1]]), np.repeat((T[e] * sg)[None], sides + 1, 0), C[0] if C.ndim == 2 else C,
                      [((q, (q + 1) % sides, sides) if sg > 0 else ((q + 1) % sides, q, sides)) for q in range(sides)], a)

    def rod(s, p0, p1, r, col, sides=6, a=0., snow=0.):
        k = max(2, int(np.linalg.norm(np.subtract(p1, p0)) / .45) + 1) if r > .011 else 2; s.tube(np.linspace(p0, p1, k), r, col, sides, a, caps=r > .02)
        if snow:
            p0, p1 = np.asarray(p0, float), np.asarray(p1, float); n = max(3, int(np.linalg.norm(p1 - p0) / .12)); t = np.linspace(0.01, .99, n)[:, None]
            P = p0 + (p1 - p0) * t; w = 1 + .22 * np.sin(t[:, 0] * n * 1.7 + p0[0]) * np.cos(t[:, 0] * n * .6); P[:, 2] += r * .75 + snow * .28 * w
            s.tube(P, r * .95 + .004 + snow * .1 * w, SNOW, 7, 0, squash=max(.5, snow / (r + .01) * .55), caps=True)

    def blender(s, name, mat, col):
        V, N, C, A, R, F = s.arrays(); fl = (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * N[F].mean(1)).sum(1) < 0; F = np.where(fl[:, None], F[:, ::-1], F); me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel())
        me.loops.add(F.size); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel()); me.polygons.add(len(F))
        me.polygons.foreach_set("loop_start", np.arange(0, F.size, 3, dtype=np.int32)); me.update(calc_edges=True)
        at = me.color_attributes.new("kolor", "FLOAT_COLOR", "POINT"); at.data.foreach_set("color", np.c_[C, np.ones(len(C))].astype(np.float32).ravel())
        me.materials.append(mat); me.shade_smooth(); o = bpy.data.objects.new(name, me); col.objects.link(o); return o


class Atlas:
    """Obiekt z wypalaną teksturą. Każda płaska powierzchnia = prostokąt (chart) w atlasie."""
    def __init__(s, name, size): s.name, s.size, s.ch, s.q, s.mats = name, size, [], [], []

    def chart(s, w, h, dens): s.ch.append((w, h, dens)); return len(s.ch) - 1

    def quad(s, ch, uv, P, mat, uv2=None):
        """uv=(u0,v0,u1,v1) [m] w obrębie chartu; P - 4 punkty CCW od (u0,v0)."""
        if mat not in s.mats: s.mats.append(mat)
        s.q.append((ch, uv, np.asarray(P, float), s.mats.index(mat), uv2 or uv))

    def face(s, P, mat, dens):
        P = np.asarray(P, float); w, h = np.linalg.norm(P[1] - P[0]), np.linalg.norm(P[3] - P[0])
        if w < 1e-6 or h < 1e-6: return
        s.quad(s.chart(w, h, dens), (0, 0, w, h), P, mat)

    def box(s, lo, hi, mat, dens, skip="", top=None, topd=None, M=None):
        x0, y0, z0 = lo; x1, y1, z1 = hi
        fs = {"f": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], "b": [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
              "l": [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], "r": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
              "t": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], "d": [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)]}
        for k, P in fs.items():
            if k not in skip: s.face(P, top if (k == "t" and top) else mat, topd if (k == "t" and topd) else dens)

    def pack(s):
        lo, hi = .05, 6.0; pad = 3

        def layout(k):
            R = [(max(4, math.ceil(w * d * k)), max(4, math.ceil(h * d * k))) for w, h, d in s.ch]
            o = []; 
            for i, (w, h) in enumerate(R): o.append((h, w, i, False) if h <= w or h > s.size - 8 else (w, h, i, True))
            o.sort(reverse=True); x = y = pad; sh = 0; pos = {}
            for h, w, i, r in o:
                if w + 2 * pad > s.size: return None
                if x + w + pad > s.size: x = pad; y += sh + 2 * pad; sh = 0
                if y + h + pad > s.size: return None
                pos[i] = (x, y, w, h, r); x += w + 2 * pad; sh = max(sh, h)
            return pos
        best = None
        for _ in range(22):
            m = (lo + hi) / 2; p = layout(m)
            if p: best, lo = p, m
            else: hi = m
        s.k = lo; s.pos = best; return s

    def build(s, col, M=np.eye(3), t=(0, 0, 0)):
        s.pack(); V, F, U, U2, MI = [], [], [], [], []
        for ch, (u0, v0, u1, v1), P, m, w2 in s.q:
            w, h, d = s.ch[ch]; x, y, pw, ph, rot = s.pos[ch]; b = len(V); V += list(P @ M.T + np.array(t)); F.append((b, b + 1, b + 2, b + 3)); MI.append(m)
            for (u, v) in ((u0, v0), (u1, v0), (u1, v1), (u0, v1)):
                a, c = (v / h, 1 - u / w) if rot else (u / w, v / h)
                U.append(((x + .5 + a * (pw - 1)) / s.size, (y + .5 + c * (ph - 1)) / s.size))
            U2 += [(w2[0], w2[1]), (w2[2], w2[1]), (w2[2], w2[3]), (w2[0], w2[3])]
        me = bpy.data.meshes.new(s.name); me.from_pydata([tuple(map(float, v)) for v in V], [], F)
        for m in s.mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", MI)
        for n, u in (("atlas", U), ("lok", U2)): me.uv_layers.new(name=n).data.foreach_set("uv", np.array(u, np.float32).ravel())
        o = bpy.data.objects.new(s.name, me); col.objects.link(o); s.V, s.F, s.U = np.array(V), np.array(F), np.array(U)
        print(f"  atlas {s.name}: czworokaty={len(F)} gestosc facjaty={s.k * max(d for _, _, d in s.ch):.0f} px/m"); s.ob = o; return o


def image(name, arr, color=False):
    h, w = arr.shape[:2]; im = bpy.data.images.new(name, w, h, float_buffer=True, is_data=True); a = np.ones((h, w, 4), np.float32)
    a[..., :3] = arr if arr.ndim == 3 else arr[..., None]; im.pixels.foreach_set(a.ravel()); im.update(); return im


def material(name, build):
    m = bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    t = m.node_tree; t.nodes.clear(); L = t.links

    def n(typ, ins=None, **pr):
        nd = t.nodes.new(typ)
        for k, v in pr.items(): setattr(nd, k, v)
        for k, v in (ins or {}).items():
            if isinstance(v, bpy.types.NodeSocket): L.new(v, nd.inputs[k])
            else: nd.inputs[k].default_value = v
        return nd
    L.new(build(n), n("ShaderNodeOutputMaterial").inputs[0]); return m


def m_noise(name, c1, c2, scale=3., rough=.6, detail=8, streak=1.):
    def b(n):
        g = n("ShaderNodeNewGeometry").outputs["Position"]; v = n("ShaderNodeVectorMath", {0: g, 1: (1, 1, streak)}, operation="MULTIPLY").outputs[0]
        f = n("ShaderNodeTexNoise", {"Vector": v, "Scale": scale, "Detail": detail, "Roughness": rough}).outputs[0]
        f = n("ShaderNodeMapRange", {0: f, 1: .3, 2: .7}).outputs[0]
        c = n("ShaderNodeMix", {0: f, 6: (*c1, 1), 7: (*c2, 1)}, data_type="RGBA").outputs[2]
        return n("ShaderNodeBsdfDiffuse", {0: c}).outputs[0]
    return material(name, b)


def m_vcol(name):
    return material(name, lambda n: n("ShaderNodeBsdfDiffuse", {0: n("ShaderNodeVertexColor", layer_name="kolor").outputs[0]}).outputs[0])
