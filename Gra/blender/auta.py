# -*- coding: utf-8 -*-
"""Auta z parkingu: karoseria z pola odległości, koła, zderzaki, lampy, lusterka i czapy śniegu.
blender -b --python blender/auta.py            -> dane/auta.bin, dane/auta.json"""
import bpy, bmesh, json, math, sys
from pathlib import Path
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
KAT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(KAT / "narzedzia")); from auta_ksztalt import *
CHROM, CZ, GUMA = (.62, .63, .64), (.018, .018, .019), (.012, .012, .012)


def siatka(F, lo, hi, st):
    """Powierzchnia zerowa pola F (surface nets)."""
    ax = [np.arange(a, b, st, np.float32) for a, b in zip(lo, hi)]; n = [len(a) for a in ax]; D = np.empty(n, np.float32)
    for i in range(0, n[0], 24): X, Y, Z = np.meshgrid(ax[0][i:i + 24], ax[1], ax[2], indexing="ij"); D[i:i + 24] = F(X, Y, Z)
    s = D < 0; c = np.zeros([k - 1 for k in n], np.uint8); w = [slice(None, -1), slice(1, None)]
    for a in (0, 1):
        for b in (0, 1):
            for d in (0, 1): c += s[w[a], w[b], w[d]]
    I = np.argwhere((c > 0) & (c < 8)); nr = np.full(c.shape, -1, np.int64); nr[tuple(I.T)] = np.arange(len(I)); sm = np.zeros((len(I), 3)); il = np.zeros(len(I)); ro = [(a, b, d) for a in (0, 1) for b in (0, 1) for d in (0, 1)]
    for p in ro:
        for k in range(3):
            if p[k]: continue
            q = list(p); q[k] = 1; A = D[I[:, 0] + p[0], I[:, 1] + p[1], I[:, 2] + p[2]]; B = D[I[:, 0] + q[0], I[:, 1] + q[1], I[:, 2] + q[2]]; m = (A < 0) != (B < 0); t = np.where(m, A / np.where(m, A - B, 1), 0); e = np.array(p, float)[None].repeat(len(I), 0); e[:, k] += t; sm += e * m[:, None]; il += m
    V = np.array(lo) + (I + sm / il[:, None]) * st; Q = []
    for k in range(3):
        a, b = [(1, 2), (2, 0), (0, 1)][k]; s0 = [slice(1, -1)] * 3; s0[k] = slice(0, -1); s1 = list(s0); s1[k] = slice(1, None); s1[k] = slice(1, n[k]); A = s[tuple(s0)]; B = s[tuple(s1)]; E = np.argwhere(A != B); of = np.ones(3, int); of[k] = 0; E = E + of; zn = s[tuple(E.T)]
        da, db = np.zeros(3, int), np.zeros(3, int); da[a] = 1; db[b] = 1; q = np.stack([nr[tuple((E - da - db).T)], nr[tuple((E - db).T)], nr[tuple(E.T)], nr[tuple((E - da).T)]], 1); q[~zn] = q[~zn][:, ::-1]; Q.append(q)
    return V, np.concatenate(Q)


class Siatka:
    """Wierzchołki: położenie, normalna, uv, rzut (0 bok, 1 góra, 2 przód, 3 tył, 4 bez atlasu, 5 śnieg, 6 lakier), kolor, połysk, metal."""
    def __init__(s): s.P, s.N, s.U, s.R, s.C, s.G, s.M, s.F, s.n = [], [], [], [], [], [], [], [], 0

    def dodaj(s, P, N, F, rz=4, uv_=None, kol=(0, 0, 0), g=.3, m=0.):
        k = len(P); s.P.append(np.asarray(P, float)); s.N.append(np.asarray(N, float)); s.U.append(np.zeros((k, 2)) if uv_ is None else uv_); s.R.append(np.broadcast_to(np.asarray(rz, float), (k,))); s.C.append(np.broadcast_to(np.asarray(kol, float), (k, 3))); s.G.append(np.full(k, float(g))); s.M.append(np.full(k, float(m))); s.F.append(np.asarray(F, int) + s.n); s.n += k

    def rura(s, P, r, seg=10, sp=1., **k):
        """Rura po łamanej; sp spłaszcza w pionie."""
        P = np.array(P, float); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-9; r = np.broadcast_to(np.asarray(r, float), (len(P),)); up = np.array([0, 0, 1.]); A = np.cross(T, up); A /= np.linalg.norm(A, axis=1, keepdims=True) + 1e-9; B = np.cross(A, T); th = np.linspace(0, 2 * np.pi, seg, endpoint=False); O = A[:, None] * np.cos(th)[None, :, None] + B[:, None] * np.sin(th)[None, :, None] * sp; V = P[:, None] + O * r[:, None, None]; Nn = A[:, None] * np.cos(th)[None, :, None] * sp + B[:, None] * np.sin(th)[None, :, None]; Nn /= np.linalg.norm(Nn, axis=2, keepdims=True); n, F = len(P), []
        for i in range(n - 1):
            for j in range(seg): a, b = i * seg + j, i * seg + (j + 1) % seg; F += [(a, b, b + seg), (a, b + seg, a + seg)]
        V, Nn = V.reshape(-1, 3), Nn.reshape(-1, 3); s.dodaj(V, Nn, F, **k)
        for i, z in ((0, -1), (n - 1, 1)): s.dodaj(np.r_[V[i * seg:(i + 1) * seg], P[i:i + 1]], np.repeat(T[i:i + 1] * z, seg + 1, 0), [(j, (j + 1) % seg, seg)[::z] for j in range(seg)], **k)

    def tocz(s, pr, os_, o, zn, seg=40, **k):
        """Bryła obrotowa: profil [(promień, przesunięcie wzdłuż osi)], os_ 'y' albo 'x', zn: strona."""
        pr = np.array(pr, float); th = np.linspace(0, 2 * np.pi, seg + 1); c, q = np.cos(th), np.sin(th); d = np.gradient(pr, axis=0); nr = np.stack([d[:, 1], -d[:, 0]], 1); nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9; m = len(pr); r, h = pr[:, 0:1], pr[:, 1:2] * zn; b = h + 0 * c[None]
        w = lambda R, H: np.stack([R * c, H, R * q] if os_ == "y" else [H, R * c, R * q], 2)
        V = w(r, b) + np.array(o); N = w(nr[:, 0:1], nr[:, 1:2] * zn + 0 * c[None]); F = []
        for i in range(m - 1):
            for j in range(seg): a = i * (seg + 1) + j; e = a + seg + 1; F += [(a, a + 1, e + 1), (a, e + 1, e)]
        F = np.array(F); V, N = V.reshape(-1, 3), N.reshape(-1, 3); g = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); zl = (g * N[F].sum(1)).sum(1) < 0; F[zl] = F[zl][:, ::-1]; s.dodaj(V, N, F, **k)

    def klocek(s, o, w, r=.008, obr=0., **k):
        """Prostopadłościan z fazowanymi krawędziami."""
        b = bmesh.new(); bmesh.ops.create_cube(b, size=1.); [setattr(v, "co", Vector((v.co.x * w[0], v.co.y * w[1], v.co.z * w[2]))) for v in b.verts]; bmesh.ops.bevel(b, geom=b.edges[:], offset=min(r, min(w) * .45), segments=3, profile=.5, affect="EDGES"); bmesh.ops.triangulate(b, faces=b.faces[:]); b.normal_update(); b.verts.ensure_lookup_table(); V = np.array([v.co for v in b.verts]); N = np.array([v.normal for v in b.verts]); F = [[v.index for v in f.verts] for f in b.faces]; b.free(); c, q = math.cos(obr), math.sin(obr); R = np.array([[c, -q, 0], [q, c, 0], [0, 0, 1]]); s.dodaj(V @ R.T + np.array(o), N @ R.T, F, **k)

    def razem(s): return [np.concatenate(a) for a in (s.P, s.N, s.U, s.R, s.C, s.G, s.M, s.F)]


def bryla(K, B, S_):
    V, Q = siatka(B.sdf, (-.06, -.90, .16), (K["L"] + .08, .90, 1.50), .0125); me = bpy.data.meshes.new("b"); me.from_pydata(V.tolist(), [], Q.tolist()); ob = bpy.data.objects.new("b", me); bpy.context.collection.objects.link(ob); d = ob.modifiers.new("d", "DECIMATE"); d.ratio = 30000 / (len(Q) * 2); d.use_symmetry = True; d.symmetry_axis = "Y"; me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.calc_loop_triangles(); V = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); F = np.empty(len(me.loop_triangles) * 3, int); me.loop_triangles.foreach_get("vertices", F); F = F.reshape(-1, 3)
    for _ in range(2): V -= B.normalna(V) * B.sdf(*V.T)[:, None] * .9
    N = B.normalna(V, .006); T = V[F]; fn = np.cross(T[:, 1] - T[:, 0], T[:, 2] - T[:, 0]); ok = np.linalg.norm(fn, axis=1) > 1e-9; F, fn, T = F[ok], fn[ok], T[ok]; fn /= np.linalg.norm(fn, axis=1, keepdims=True); m = T.mean(1); L = K["L"]
    if (fn * N[F].mean(1)).sum(1).mean() < 0: F = F[:, ::-1]; fn = -fn
    # rzut: szyby skośne należą do góry, pasy przedni i tylny osobno
    kon = (m[:, 0] < .16) | (m[:, 0] > L - .22); sc = np.stack([np.abs(fn[:, 1]) * 1.02, np.maximum(fn[:, 2], 0) * 1.25 + (m[:, 2] > .98) * np.abs(fn[:, 0]) * 1.3, np.where(kon & (m[:, 2] < 1.0), np.abs(fn[:, 0]) * 1.25, 0)], 1); r = sc.argmax(1); r = np.where((r == 2) & (m[:, 0] > L / 2), 3, r)
    # wnętrze nadkoli i podwozie: bez atlasu
    ay = np.abs(m[:, 1]); nad = np.zeros(len(F), bool)
    for w in K["kola"]: ro = np.hypot(m[:, 0] - w, m[:, 2] - K["wr"]); nad |= (ro < K["luki"] + .004) & (ay < gladko(m[:, 0], K["hw"]) - .012)
    nad |= fn[:, 2] < -.72; r = np.where(nad, 4, r)
    for k in range(5):
        f = F[r == k]
        if not len(f): continue
        u, i = np.unique(f, return_inverse=True); P = V[u]; i = i.reshape(-1, 3)
        if k == 4: S_.dodaj(P, N[u], i, kol=(.012, .011, .010), g=.05)
        else: S_.dodaj(P, N[u], i, rz=k, uv_=np.stack(uv(("bok", "gora", "przod", "tyl")[k], *P.T), 1))
    return V, F


def snieg(K, B, S_):
    r = np.random.default_rng(int(K["L"] * 100)); m0, m1, mw = K["maska"]; pz, ty = K["przednia"], K["tylna"]; L = K["L"]; kl = K["klapa"]
    G = [(m0 + .01, pz[0][0] - .025, mw + .02, mw + .03, .085, .09, 0), (pz[0][0] + .035, pz[1][0] - .01, pz[0][1] - .015, pz[1][1] - .01, .045, .05, 1), (pz[1][0] + .02, ty[0][0] - .02, pz[1][1] - .005, ty[0][1] + .01, .110, .10, 2), (ty[0][0] + .012, ty[1][0] - .02, ty[0][1] - .01, ty[1][1] - .01, .050, .05, 3)]
    G.append((kl[0] + .02, L - .10, kl[2] + .02, kl[2] + .01, .085, .08, 4) if kl and kl[0] > ty[1][0] - .05 else (ty[1][0] + .02, L - (.17 if L < 3.5 else .06), ty[1][1] + .01, ty[1][1] + .02, .060, .06, 4))
    for xa, xb, wa, wb, T, R, gr in G:
        nx, ny = max(8, int((xb - xa) / .030)), 2 * int(max(wa, wb) / .030) + 1; tx = np.linspace(0, 1, nx); e = lambda t: t + .10 * np.sin(2 * np.pi * t) / (2 * np.pi) * -1; u, v = np.meshgrid(tx, np.linspace(-1, 1, ny), indexing="ij"); v = np.sin(v * np.pi / 2) * .55 + v * .45; X = xa + (xb - xa) * u; W = wa + (wb - wa) * u; fa = r.random(8) * 6.28
        krz = .016 * np.sin(v * 5 + fa[0]) + .010 * np.sin(v * 13 + fa[1]); X = X + krz * np.clip(np.abs(u - .5) * 2, 0, 1) ** 3 * np.sign(u - .5) - K["luk"][0 if gr in (0, 4) else 1] * (W * v) ** 2 * np.sign(X - L / 2) * np.where(np.abs(X - L / 2) > L * .12, 1, 0) * (1.2 if gr in (1, 3) else .6); Y = W * v * (1 + .018 * np.sin(u * 9 + fa[2]) * np.abs(v) ** 3)
        Z = B.wierzch(X, Y); dz = np.nan_to_num(np.minimum(np.minimum((u) * (xb - xa), (1 - u) * (xb - xa)), (1 - np.abs(v)) * W), nan=0); p = np.sqrt(np.clip(1 - (1 - np.clip(dz / R, 0, 1)) ** 2, 0, 1)); gs = T * p * (1 + .20 * np.sin(X * 4.1 + fa[3]) * np.sin(Y * 3.3 + fa[4]) + .10 * np.sin(X * 9.7 + Y * 6 + fa[5])); bad = np.isnan(Z)
        if bad.any(): Z = np.where(bad, np.nanmin(Z), Z)
        P = np.stack([X, Y, Z + gs - .006], 2); d1, d2 = np.gradient(P, axis=0), np.gradient(P, axis=1); N = np.cross(d1, d2); N /= np.linalg.norm(N, axis=2, keepdims=True) + 1e-9; N *= np.sign(N[..., 2:3].mean()); i = np.arange(nx * ny).reshape(nx, ny); a, b, c, d = i[:-1, :-1].ravel(), i[1:, :-1].ravel(), i[1:, 1:].ravel(), i[:-1, 1:].ravel(); S_.dodaj(P.reshape(-1, 3), N.reshape(-1, 3), np.r_[np.c_[a, b, c], np.c_[a, c, d]], rz=5, g=gr / 10)


def czapka(S_, P, r, sp=.55): S_.rura(P, r, 9, sp, rz=5, g=.9)


def detale(kto, K, B, S_):
    L, wr = K["L"], K["wr"]; hw = lambda x: float(gladko(x, K["hw"]))
    # koła
    ff = .165 if kto != "maluch" else .152
    for w in K["kola"]:
        for s in (-1, 1):
            o = (w, s * K["rozstaw"], wr); h = K["szer"] / 2; S_.tocz([(ff, -h), (ff + .02, -h - .004), (wr - .030, -h), (wr - .010, -h + .014), (wr - .001, -h + .035), (wr, 0), (wr - .001, h - .035), (wr - .010, h - .014), (wr - .028, h), (wr - .050, h + .006), (ff + .028, h + .005), (ff + .008, h - .002), (ff, h - .010)], "y", o, s, 44, kol=GUMA, g=.18)
            fel = (.36, .36, .35) if kto != "polonez" else (.30, .30, .30); S_.tocz([(ff + .006, h - .004), (ff + .002, h + .004), (ff - .010, h + .003), (ff - .016, h - .018), (ff - .030, h - .024), (ff - .055, h - .010), (.085, h - .004), (.070, h - .008), (.0, h - .008)], "y", o, s, 44, kol=fel, g=.45, m=.35)
            if kto == "polonez": S_.tocz([(.072, h - .010), (.070, h + .014), (.060, h + .022), (.0, h + .024)], "y", o, s, 28, kol=(.03, .03, .03), g=.35)
            else: S_.tocz([(.092 if kto == "fiat125" else .074, h - .008), (.090 if kto == "fiat125" else .072, h + .010), (.070 if kto == "fiat125" else .056, h + .026), (.03, h + .033), (.0, h + .034)], "y", o, s, 28, kol=CHROM, g=.9, m=1.)
            n = 12 if kto == "maluch" else 10
            for q in range(n): t = q * 2 * math.pi / n; rr = ff - .040; c = np.array([w + rr * math.cos(t), s * (K["rozstaw"] + h - .012), wr + rr * math.sin(t)]); a = np.linspace(0, 2 * np.pi, 9)[:-1]; T1 = np.array([math.cos(t), 0, math.sin(t)]); T2 = np.array([-math.sin(t), 0, math.cos(t)]); V = np.r_[c[None], c + .009 * np.cos(a)[:, None] * T1 + .018 * np.sin(a)[:, None] * T2] + np.array([0, s * .0045, 0]); f = [(0, j + 1, (j + 1) % 8 + 1) for j in range(8)]; g = np.cross(V[1] - V[0], V[2] - V[0]); f = f if g[1] * s > 0 else [x[::-1] for x in f]; S_.dodaj(V, np.repeat([[0, s, 0]], 9, 0), f, kol=(.004, .004, .004), g=.05)
            S_.tocz([(ff + .07, -h - .02), (ff + .07, -h - .16), (.0, -h - .16)], "y", o, s, 16, kol=(.006, .006, .006), g=.02)
    # zderzaki
    for zn, x0 in ((-1, 0.), (1, L)):
        w = hw(x0 if zn < 0 else L) + .012; k = K["luk"][0]; y = np.linspace(-1, 1, 23); f = lambda yy: x0 - zn * k * 2.0 * (yy * w) ** 2 * 1.0
        if kto == "polonez": zz, wys, gr, kol, g, m = .435, .118, .062, (.030, .030, .032), .30, 0
        elif kto == "maluch": zz, wys, gr, kol, g, m = .392, .100, .050, (.040, .040, .042), .30, 0
        else: zz, wys, gr, kol, g, m = .455, .104, .046, CHROM, .93, 1
        P = [(f(a) + zn * (.030 + gr / 2), a * w, zz) for a in y]; bok = .42 if kto == "polonez" else .24; P = [(x0 - zn * bok, -w - .010, zz), (x0 - zn * bok * .5, -w - .014, zz), (f(-1) - zn * .010, -w - .004, zz)] + P[1:-1] + [(f(1) - zn * .010, w + .004, zz), (x0 - zn * bok * .5, w + .014, zz), (x0 - zn * bok, w + .010, zz)]
        P = np.array(P); P = np.stack([np.convolve(np.pad(P[:, i], 1, mode="edge"), [.2, .6, .2], "valid") for i in range(3)], 1); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1, keepdims=True); A = np.stack([-T[:, 1], T[:, 0], 0 * T[:, 0]], 1) * -zn; A *= np.sign((A * np.array([zn, 0, 0])).sum(1).mean()); pr = np.array([(-.5, -.42), (.12, -.5), (.42, -.40), (.5, -.12), (.5, .14), (.42, .40), (.12, .5), (-.5, .42)]); V = P[:, None] + A[:, None] * pr[None, :, :1] * gr + np.array([0, 0, 1.]) * pr[None, :, 1:] * wys; d = np.gradient(pr, axis=0); nn = np.stack([d[:, 1], -d[:, 0] * gr / wys], 1); nn /= np.linalg.norm(nn, axis=1, keepdims=True); N = A[:, None] * nn[None, :, :1] + np.array([0, 0, 1.]) * nn[None, :, 1:]; n, q = len(P), len(pr); F = []
        for i in range(n - 1):
            for j in range(q - 1): a = i * q + j; F += [(a, a + 1, a + q + 1), (a, a + q + 1, a + q)]
        F = np.array(F); V, N = V.reshape(-1, 3), N.reshape(-1, 3); gg = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); z = (gg * N[F].sum(1)).sum(1) < 0; F[z] = F[z][:, ::-1]; S_.dodaj(V, N, F, kol=kol, g=g, m=m)
        if kto == "fiat125": S_.rura(P + A * gr * .5, .012, 8, 1.6, kol=(.02, .02, .02), g=.25); [S_.klocek((f(s * .42) + zn * (.030 + gr), s * w * .42, zz - .005), (.040, .050, .135), .014, kol=CHROM, g=.92, m=1) for s in (-1, 1)]
        czapka(S_, P[3:-3] + np.array([0, 0, wys * .5 + .004]) + A[3:-3] * gr * .05, [.012] + [.024 + .006 * math.sin(i * 1.7) for i in range(n - 8)] + [.012])
    # reflektory: szklane klosze
    if kto == "maluch":
        for s in (-1, 1): S_.klocek((K["luk"][0] * .53 + .004, s * .490, .575), (.030, .172, .138), .013, kol=(.55, .58, .58), g=1., m=.55, rz=7)
    else:
        z = .700 if kto == "fiat125" else .655
        for s in (-1, 1):
            for y in (.625, .440): x = .010 + K["luk"][0] * y * y * 2.0; S_.tocz([(.084, -.012), (.083, .006), (.076, .012), (.071, .006)], "x", (x, s * y, z), -1, 32, kol=CHROM, g=.92, m=1); S_.tocz([(.072, .004), (.058, .013), (.036, .019), (0, .021)], "x", (x, s * y, z), -1, 32, kol=(.55, .58, .58), g=1., m=.55, rz=7)
    # lusterka, klamki, wycieraczki, antena, wydech
    x, z = K["szyby"][0][0][0] + (.12 if kto == "maluch" else .15), K["szyby"][0][0][1] - .005
    for s in ((-1, 1) if kto == "polonez" else (-1,)):
        y = hw(x) - .012; S_.rura([(x + .02, s * (y - .035), z - .015), (x, s * (y + .025), z + .02), (x - .005, s * (y + .06), z + .045)], .010, 8, kol=CZ if kto != "fiat125" else CHROM, g=.3 if kto != "fiat125" else .9, m=kto == "fiat125"); S_.klocek((x - .008, s * (y + .100), z + .072), (.052, .160, .098), .022, -s * .12, kol=CZ if kto != "fiat125" else CHROM, g=.32 if kto != "fiat125" else .9, m=float(kto == "fiat125")); S_.klocek((x + .019, s * (y + .100), z + .072), (.004, .138, .078), .0015, -s * .12, kol=(.5, .52, .54), g=1., m=1.); czapka(S_, [(x - .006, s * (y + .030), z + .122), (x - .008, s * (y + .06), z + .126), (x - .008, s * (y + .10), z + .127), (x - .008, s * (y + .145), z + .125), (x - .006, s * (y + .172), z + .121)], [.008, .021, .025, .022, .008], .7)
    for x, z in K["klamki"]:
        for s in (-1, 1): p = np.array([[x - .058, 0, z], [x - .045, 0, z + .001], [x, 0, z + .002], [x + .045, 0, z + .001], [x + .058, 0, z]]); p[:, 1] = [s * (float(gladko(a, K["hw"]) + gladko(z, K["cz"])) + d) for a, d in zip(p[:, 0], (.002, .020, .023, .020, .002))]; S_.rura(p, .0085, 8, .8, kol=CHROM if kto != "polonez" else CZ, g=.9 if kto != "polonez" else .35, m=float(kto != "polonez"))
    a, b = K["przednia"]; dx, dz = b[0] - a[0], .40
    for s in (-1, 1):
        q = []
        for t in np.linspace(0, 1, 6): X = a[0] + .02 + (dx * .62) * t; Y = s * .33 - (.22 - .44 * (s > 0) * 0) * t * .9; Zt = float(B.wierzch(np.array([X - K["luk"][1] * Y * Y * 1.2]), np.array([Y]))[0]); q.append((X - K["luk"][1] * Y * Y * 1.2, Y, Zt + .014))
        S_.rura(q, .0055, 6, kol=CZ, g=.3)
    if kto != "maluch": X = a[0] - .10; Z = float(B.wierzch(np.array([X]), np.array([-.60]))[0]); S_.rura([(X, -.60, Z - .01), (X, -.60, Z + .03)], .010, 8, kol=CZ, g=.3); S_.rura([(X, -.60, Z + .03), (X + .10, -.63, Z + .45), (X + .20, -.66, Z + .86)], [.0028, .0024, .0016], 5, kol=CHROM, g=.8, m=1.)
    S_.rura([(L - .30, .38, .235), (L - .02, .38, .225)], .019, 10, kol=(.05, .035, .025), g=.15)


def zaslona(P, N, F, R):
    """Zacienienie otoczenia: promienie z każdego wierzchołka, z ziemią."""
    g = 6.; V = [tuple(p) for p in P] + [(-g, -g, 0), (g + 4, -g, 0), (g + 4, g, 0), (-g, g, 0)]; n = len(P); bez = R[F[:, 0]] != 5; T = BVHTree.FromPolygons(V, [tuple(int(i) for i in f) for f in F] + [(n, n + 1, n + 2), (n, n + 2, n + 3)]); q = 40; i = np.arange(q) + .5; ph = np.pi * (1 + 5 ** .5) * i; ct = np.sqrt(1 - i / q); st = np.sqrt(i / q); K = np.stack([st * np.cos(ph), st * np.sin(ph), ct], 1); o = np.ones(n)
    for k in range(n):
        m = N[k]; a = np.array([0, 0, 1.]) if abs(m[2]) < .9 else np.array([1., 0, 0]); t = np.cross(a, m); t /= np.linalg.norm(t); b = np.cross(m, t); D = K[:, :1] * t + K[:, 1:2] * b + K[:, 2:] * m; s = 0; p = Vector(P[k] + m * .006)
        for d in D:
            h = T.ray_cast(p, Vector(d), 1.6)[3]
            if h is None: s += 1
            else: s += min(1, h / 1.6) ** .7
        o[k] = s / q
    return o


OUT = {}; bufor = b""
def daj(a):
    global bufor
    while len(bufor) % 4: bufor += b"\0"
    o = len(bufor); bufor += a.tobytes(); return dict(o=o, n=a.size, t=str(a.dtype))


bpy.ops.wm.read_factory_settings(use_empty=True)
for kto, K in AUTA.items():
    B = Karoseria(kto); S_ = Siatka(); bryla(K, B, S_); snieg(K, B, S_); detale(kto, K, B, S_); P, N, U, R, C, G, M, F = S_.razem(); N = N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-9); ao = zaslona(P, N, F, R); lo, hi = P.min(0), P.max(0)
    # układ gry: przód auta to -z, y w górę, środek w połowie długości
    c8 = lambda a: np.clip(np.round(a * 255), 0, 255).astype(np.uint8); q = lambda V: np.stack([V[:, 1], V[:, 2], V[:, 0]], 1); Pg = q(P - np.array([K["L"] / 2, 0, 0])); lo, hi = Pg.min(0), Pg.max(0)
    ob = P[F]; Ng = q(N); OUT[kto] = dict(lo=lo.tolist(), hi=hi.tolist(), L=K["L"], p=daj(np.round((Pg - lo) / (hi - lo) * 65535).astype(np.uint16)), n=daj(np.c_[np.round(Ng * 127), ao * 127].astype(np.int8)), u=daj(np.round(np.clip(U, 0, 1) * 65535).astype(np.uint16)), c=daj(np.c_[c8(C ** (1 / 2.2)), R.astype(np.uint8)]), g=daj(np.c_[c8(G), c8(M)]), i=daj(F.astype(np.uint32)))
    print("AUTO", kto, len(P), "wierzchołków", len(F), "trójkątów")
(KAT / "dane" / "auta.bin").write_bytes(bufor); (KAT / "dane" / "auta.json").write_text(json.dumps(OUT)); print("GOTOWE", len(bufor) / 1e6, "MB")
