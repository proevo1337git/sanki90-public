# Nartosanki: czerwony stalowy skibob dla dzieci, lata 80. Uruchamianie:
#   blender -b --factory-startup --python buduj_nartosanki.py -- [podglad] [a] [b] [noc] [bok]
# Układ: x w bok (+x = prawa strona), y do przodu, z w górę, metry. Wymiary i obie kamery odtworzone fotogrametrycznie z dwóch zdjęć.
import bpy, bmesh, sys, math, os, numpy as np
from mathutils import Vector, Matrix, noise
TU = os.path.dirname(os.path.abspath(__file__)); ARG = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
POD = 'podglad' in ARG; WID = ('a', 'b', 'noc', 'bok', 'przod'); CO = [a for a in ARG if a in WID] or list(WID)
os.makedirs(os.path.join(TU, 'rendery'), exist_ok=True); os.makedirs(os.path.join(TU, 'tekstury'), exist_ok=True)
R = np.random.default_rng(1986); bpy.ops.wm.read_factory_settings(use_empty=True); S = bpy.context.scene; KOR = bpy.data.objects.new('nartosanki', None); S.collection.objects.link(KOR)
KAM = dict(a=([1.8507, 1.517, .9978], 3.7803, .3383, .0154, 3868.9), b=([2.0409, -1.1487, .943], 2.6047, .3047, -.0245, 3932.6))
# ---------------------------------------------------------------- materiały
def mat(n, kol, ch, metal=0, **k):
    M = bpy.data.materials.new(n); M.use_nodes = True; T = M.node_tree; b = T.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = (*kol, 1); b.inputs['Roughness'].default_value = ch; b.inputs['Metallic'].default_value = metal
    for a, w in k.items(): b.inputs[a.replace('_', ' ')].default_value = w
    return M
class W:                                                          # skróty do węzłów
    def __init__(s, M): s.T = M.node_tree; s.b = s.T.nodes['Principled BSDF']; s.poz = s.n('TexCoord').outputs['Object']
    def n(s, t, **k):
        q = s.T.nodes.new('ShaderNode' + t)
        for a, w in k.items(): setattr(q, a, w)
        return q
    def l(s, a, b): s.T.links.new(a, b)
    def szum(s, sk, det=4, w=None, rozc=None, ch=.55):
        q = s.n('TexNoise'); q.inputs['Scale'].default_value = sk; q.inputs['Detail'].default_value = det; q.inputs['Roughness'].default_value = ch; v = w or s.poz
        if rozc: m = s.n('Mapping'); m.inputs['Scale'].default_value = rozc; s.l(v, m.inputs[0]); v = m.outputs[0]
        s.l(v, q.inputs['Vector']); return q.outputs[0]
    def mr(s, v, a, b, c=0, d=1): q = s.n('MapRange', interpolation_type='SMOOTHSTEP'); s.l(v, q.inputs[0]); [setattr(q.inputs[i + 1], 'default_value', x) for i, x in enumerate((a, b, c, d))]; return q.outputs[0]
    def m(s, op, a, b=0, c=False):
        q = s.n('Math', operation=op, use_clamp=c)
        for i, x in enumerate((a, b)): s.l(x, q.inputs[i]) if hasattr(x, 'links') else setattr(q.inputs[i], 'default_value', x)
        return q.outputs[0]
    def mie(s, f, a, b):
        q = s.n('Mix', data_type='RGBA')
        for i, x in ((0, f), (6, a), (7, b)):
            if hasattr(x, 'links'): s.l(x, q.inputs[i])
            else: q.inputs[i].default_value = (*x, 1) if isinstance(x, tuple) else x
        return q.outputs[2]
    def krawedz(s, r):                                            # 0 na płaskim, rośnie na ostrych krawędziach
        q = s.n('Bevel', samples=6); q.inputs[0].default_value = r; g = s.n('NewGeometry'); d = s.n('VectorMath', operation='DOT_PRODUCT'); s.l(q.outputs[0], d.inputs[0]); s.l(g.outputs['Normal'], d.inputs[1]); return s.m('SUBTRACT', 1, d.outputs['Value'])
    def zakamarek(s, r): q = s.n('AmbientOcclusion', samples=8); q.inputs['Distance'].default_value = r; return s.m('SUBTRACT', 1, q.outputs['AO'])
    def wyp(s, *w):                                               # wypukłości: (wysokość, odległość, siła)
        p = None
        for h, d, a in w:
            q = s.n('Bump'); q.inputs['Distance'].default_value = d; q.inputs['Strength'].default_value = a; s.l(h, q.inputs['Height'])
            if p: s.l(p, q.inputs['Normal'])
            p = q.outputs[0]
        s.l(p, s.b.inputs['Normal'])
def lakier(n, kol, kol2, ch, odpr, spod=(.055, .040, .032), pyl=(.17, .115, .085), polysk=.35):
    M = mat(n, kol, ch, Coat_Weight=polysk, Coat_Roughness=.16); w = W(M); kr = w.krawedz(.0040); s1 = w.szum(70, 5); s2 = w.szum(420, 4); s3 = w.szum(9, 3)
    # odpryski: głównie na krawędziach, trochę plamek na płaskim
    o = w.mr(w.m('ADD', w.m('MULTIPLY', w.mr(kr, .004, .06), .30 * odpr), w.m('ADD', w.m('MULTIPLY', s1, .62), w.m('MULTIPLY', s2, .22))), .672, .682); o2 = w.mr(w.m('ADD', w.szum(46, 6, ch=.7), w.m('MULTIPLY', s2, .12)), .748 - .012 * odpr, .754 - .012 * odpr); o = w.m('MAXIMUM', o, o2)
    ry = w.mr(w.szum(60, 2, rozc=(1, .06, 1)), .67, .70, 0, .35); ry = w.m('MAXIMUM', ry, w.mr(w.szum(75, 2, rozc=(.9, 1, .05)), .68, .71, 0, .3)); br = w.m('MULTIPLY', w.mr(w.zakamarek(.011), .34, .85), w.mr(s1, .32, .60, .15, .85))
    k = w.mie(w.mr(s3, .35, .7), kol, kol2); k = w.mie(ry, k, tuple(min(1, c * 1.5 + .05) for c in kol)); k = w.mie(br, k, pyl); k = w.mie(o, k, w.mie(w.mr(s2, .4, .65), spod, tuple(c * 3 for c in spod))); w.l(k, w.b.inputs['Base Color'])
    w.l(w.m('ADD', w.m('ADD', ch - .07, w.m('MULTIPLY', s1, .14)), w.m('ADD', w.m('MULTIPLY', o, .35), w.m('MULTIPLY', br, .4)), True), w.b.inputs['Roughness']); w.l(w.m('MULTIPLY', w.m('SUBTRACT', 1, w.m('MAXIMUM', o, br)), polysk), w.b.inputs['Coat Weight'])
    w.wyp((w.szum(240, 3), .0004, .10), (w.m('SUBTRACT', 1, o), .00022, .9)); return M
CZER = lakier('czerwony_lakier', (.480, .024, .0075), (.400, .017, .006), .37, 1.0); CZAR = lakier('czarny_lakier', (.0095, .0095, .0105), (.013, .012, .013), .36, .8, (.10, .085, .07), (.035, .028, .022), .18)
def metal(n, kol, ch, plam, brud=(.05, .036, .026)):
    M = mat(n, kol, ch, 1); w = W(M); s1 = w.szum(160, 6); s2 = w.szum(900, 3); z = w.m('MULTIPLY', w.mr(w.zakamarek(.004), .35, .95), w.mr(s1, .3, .6, .35, 1)); f = w.m('MAXIMUM', z, w.mr(s1, .72 - plam * .25, .80 - plam * .2)); w.l(w.mie(f, w.mie(w.mr(s1, .3, .7), kol, tuple(c * (.72 if plam > 0 else .93) for c in kol)), brud), w.b.inputs['Base Color']); w.l(w.m('SUBTRACT', 1, w.m('MULTIPLY', f, .85)), w.b.inputs['Metallic']); w.l(w.m('ADD', w.m('ADD', ch - .10, w.m('MULTIPLY', s1, .2)), w.m('MULTIPLY', f, .35), True), w.b.inputs['Roughness']); w.wyp((s2, .0002, .18 if plam > 0 else .05), (s1, .0004, .15 if plam > 0 else .03)); return M
CYNK = metal('ocynk', (.56, .54, .50), .40, .15); ZOLT = metal('cynk_zolty', (.56, .51, .39), .44, .3); SRUB = metal('sruby', (.40, .36, .32), .42, .32); CHROM = metal('chrom', (.60, .61, .63), .24, -.9)
def guma(n, kol, ch):
    M = mat(n, kol, ch, Specular_IOR_Level=.45); w = W(M); s1 = w.szum(90, 5); s2 = w.szum(1500, 3); br = w.m('MULTIPLY', w.mr(w.zakamarek(.008), .4, .95), .35); w.l(w.mie(br, w.mie(w.mr(s1, .4, .75), kol, tuple(c * 1.9 + .003 for c in kol)), (.05, .042, .036)), w.b.inputs['Base Color']); w.l(w.m('ADD', ch - .12, w.m('MULTIPLY', s1, .24)), w.b.inputs['Roughness']); w.wyp((s2, .00012, .35), (s1, .0005, .10)); return M
GUMA = guma('guma', (.0085, .0085, .0095), .46); PLAS = guma('czarny_plastik', (.0095, .0095, .0105), .40)
def skora():
    M = mat('skaj', (.0085, .0085, .0098), .40, Specular_IOR_Level=.5); w = W(M); v = w.n('TexVoronoi', feature='DISTANCE_TO_EDGE'); v.inputs['Scale'].default_value = 760; d = w.n('VectorMath', operation='MULTIPLY_ADD'); d.inputs[1].default_value = (.003,) * 3; nn = w.n('TexNoise'); nn.inputs['Scale'].default_value = 150; w.l(w.poz, nn.inputs['Vector']); w.l(nn.outputs[1], d.inputs[0]); w.l(w.poz, d.inputs[2]); w.l(d.outputs[0], v.inputs['Vector'])
    zi = w.mr(v.outputs[0], 0, .20); zm = w.mr(w.m('ABSOLUTE', w.m('SUBTRACT', w.szum(52, 3, rozc=(1, .45, 1.8)), .5)), 0, .020); gdz = w.mr(w.szum(13, 2), .50, .68); zm = w.m('SUBTRACT', 1, w.m('MULTIPLY', w.m('SUBTRACT', 1, zm), gdz)); s1 = w.szum(22, 3)
    w.l(w.mie(w.mr(s1, .35, .7), (.0068, .0068, .0080), (.0098, .0096, .0108)), w.b.inputs['Base Color']); w.l(w.m('ADD', .27, w.m('MULTIPLY', s1, .07)), w.b.inputs['Roughness']); w.wyp((zi, .00012, .20), (zm, .0004, .07), (w.szum(9, 2), .004, .10)); return M
SKOR = skora(); SZEW = mat('szew', (.028, .027, .029), .5)
def odblask():
    M = mat('odblask', (.62, .59, .53), .42, Subsurface_Weight=.25, Subsurface_Radius=(.004, .003, .002), Subsurface_Scale=1.); w = W(M); s1 = w.szum(34, 6, rozc=(1.6, 1, .7), ch=.65); s2 = w.szum(700, 3); pl = w.mr(s2, .64, .70); k = w.mie(w.mr(s1, .35, .72), (.66, .63, .57), (.44, .39, .32)); w.l(w.mie(w.m('MULTIPLY', pl, .55), k, (.13, .10, .075)), w.b.inputs['Base Color']); f = w.n('TexWave', bands_direction='X'); f.inputs['Scale'].default_value = 330; w.l(w.poz, f.inputs['Vector']); w.wyp((f.outputs[1], .0003, .22), (s2, .0002, .3)); return M
ODBL = odblask()
def lina():
    M = mat('lina', (.62, .56, .47), .85, Subsurface_Weight=.15, Subsurface_Radius=(.003, .002, .0015), Subsurface_Scale=1.); w = W(M); uv = w.n('TexCoord').outputs['UV']; sp = w.n('SeparateXYZ'); w.l(uv, sp.inputs[0]); u, v = sp.outputs[0], sp.outputs[1]; fale = []
    for zn in (1, -1): fale.append(w.m('SINE', w.m('ADD', w.m('MULTIPLY', u, 2 * math.pi / .0062), w.m('MULTIPLY', v, zn * 4 * 2 * math.pi))))
    h = w.m('MAXIMUM', w.m('ABSOLUTE', fale[0]), w.m('ABSOLUTE', fale[1])); h = w.m('MULTIPLY', w.m('ABSOLUTE', fale[0]), w.m('ABSOLUTE', fale[1])); wl = w.szum(1400, 3); w.l(w.mie(w.mr(h, .02, .5), (.33, .28, .215), w.mie(w.mr(w.szum(40, 4), .35, .7), (.68, .63, .54), (.52, .46, .37))), w.b.inputs['Base Color']); w.wyp((h, .0011, .85), (wl, .0004, .35)); return M
LINA = lina()
# ---------------------------------------------------------------- narzędzia do siatek
def ob(n, V, F, m, faza=0, seg=3, kat=35, uv=None, mi=None, gladko=True):
    me = bpy.data.meshes.new(n); me.from_pydata([tuple(map(float, p)) for p in V], [], [tuple(int(i) for i in q) for q in F]); o = bpy.data.objects.new(n, me); S.collection.objects.link(o); o.parent = KOR
    for q in (m if isinstance(m, (list, tuple)) else [m]): me.materials.append(q)
    if mi: me.polygons.foreach_set('material_index', mi)
    bm = bmesh.new(); bm.from_mesh(me)
    if uv is None: bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if faza:
        kr = [e for e in bm.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(28)]; bmesh.ops.bevel(bm, geom=kr, offset=faza, segments=seg, profile=.5, affect='EDGES', clamp_overlap=True)
    bm.to_mesh(me); bm.free()
    if uv is not None:
        li = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', li); me.uv_layers.new(name='uv').data.foreach_set('uv', np.asarray(uv, np.float32)[li].ravel() if len(uv) == len(V) else np.asarray(uv, np.float32).ravel())
    me.polygons.foreach_set('use_smooth', [gladko] * len(me.polygons)); me.set_sharp_from_angle(angle=math.radians(kat)); return o
def lustro(o, n=None):                                            # odbicie na lewą stronę (prawdziwa geometria, inny układ zużycia)
    q = o.copy(); q.data = o.data.copy(); q.name = n or o.name + '_L'; S.collection.objects.link(q); v = np.empty(len(q.data.vertices) * 3, np.float32); q.data.vertices.foreach_get('co', v); v[::3] *= -1; q.data.vertices.foreach_set('co', v); q.data.flip_normals(); return q
def baza(d): d = np.array(d, float); d /= np.linalg.norm(d); a = np.cross(d, (0, 0, 1) if abs(d[2]) < .9 else (0, 1, 0)); a /= np.linalg.norm(a); return a, np.cross(d, a), d
def tocz(n, p, d, prof, m, seg=40, faza=0, kat=35, f=None):       # bryła obrotowa: prof = [(t wzdłuż osi, promień)]
    a, b, d = baza(d); p = np.array(p, float); V, F = [], []
    for i, (t, r) in enumerate(prof):
        for j in range(seg):
            u = 2 * math.pi * j / seg; q = f(t, r, u) if f else r; V.append(p + d * t + (a * math.cos(u) + b * math.sin(u)) * q)
            if i: k = (i - 1) * seg; F.append((k + j, k + (j + 1) % seg, k + seg + (j + 1) % seg, k + seg + j))
    if prof[0][1] > 1e-6: F.append(tuple(range(seg))[::-1])
    if prof[-1][1] > 1e-6: F.append(tuple(range(len(V) - seg, len(V))))
    return ob(n, V, F, m, faza, kat=kat)
def walec(n, p, q, r, m, faza=.0008, seg=40): p, q = np.array(p, float), np.array(q, float); L = np.linalg.norm(q - p); f = min(faza, r * .45); return tocz(n, p, q - p, [(0, r - f), (f * .3, r - f * .3), (f, r), (L - f, r), (L - f * .3, r - f * .3), (L, r - f)], m, seg)
def gladka(P, krok=.004):                                         # krzywa Catmulla-Roma, próbkowana równo
    P = np.array(P, float); Q = np.vstack([2 * P[0] - P[1], P, 2 * P[-1] - P[-2]]); o = []
    for i in range(1, len(Q) - 2):
        a, b, c, d = Q[i - 1:i + 3]
        for t in np.linspace(0, 1, 24, endpoint=False): o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    o = np.array(o + [P[-1]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))]; t = np.linspace(0, s[-1], max(2, int(s[-1] / krok) + 1)); return np.c_[[np.interp(t, s, o[:, k]) for k in range(3)]].T
def rura(n, P, r, m, krok=.004, seg=24, zam=False, prosta=False, uv=False, kat=50):
    P = np.array(P, float) if prosta else gladka(P, krok); T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; a = baza(T[0])[0]; V, F, U = [], [], []; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    for i, (p, t) in enumerate(zip(P, T)):
        a = a - t * (a @ t); a /= np.linalg.norm(a); b = np.cross(t, a); q = r(s[i], s[-1]) if callable(r) else r
        for j in range(seg + uv):
            u = 2 * math.pi * j / seg; V.append(p + (a * math.cos(u) + b * math.sin(u)) * (q[j % seg] if hasattr(q, '__len__') else q)); U.append((s[i], j / seg)); w = seg + uv
            if i and j < seg: k = (i - 1) * w; F.append((k + j, k + (j + 1) % w, k + w + (j + 1) % w, k + w + j))
    w = seg + uv; F += [tuple(range(seg))[::-1], tuple(range(len(V) - w, len(V) - w + seg))]; return ob(n, V, F, m, kat=kat, uv=U if uv else None)
def spaw(n, P, r, m=None, dl=.0024):                              # spoina: łuski i nierówny brzeg
    P = gladka(P, .0007); g = np.random.default_rng(abs(hash(n)) % 9999 if False else len(n) * 37 + len(P)); fa = g.uniform(0, 6)
    def q(s, L): k = min(1, s / .003, (L - s) / .003); return r * (.45 + .55 * max(k, 0) ** .5) * (1 + .055 * math.cos(2 * math.pi * s / dl) + .24 * noise.noise((s * 260 + fa, fa, 0)))
    return rura(n, P, q, m or CZER, seg=12, prosta=True, kat=80)
def wycisk(n, P, o, gr, m, faza=.001, seg=3, uklad='yz', os_=None):  # wielokąt w płaszczyźnie wyciągnięty na grubość
    P = [np.array(p, float) for p in P]; i = {'yz': lambda p, t: (t, p[0], p[1]), 'xy': lambda p, t: (p[0], p[1], t), 'xz': lambda p, t: (p[0], t, p[1])}[uklad]; k = len(P); V = [i(p, o) for p in P] + [i(p, o + gr) for p in P]; return ob(n, V, [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)], m, faza, seg)
def pudlo(n, a, b, m, faza=.001): (x0, y0, z0), (x1, y1, z1) = a, b; return wycisk(n, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1 - z0, m, faza, uklad='xy')
def zaokr(P, r, n=6):                                             # wielokąt z zaokrąglonymi narożnikami; r = liczba albo lista
    P = [np.array(p, float) for p in P]; o = []; L = len(P)
    for i, p in enumerate(P):
        q = r[i] if hasattr(r, '__len__') else r; a, b = P[i - 1] - p, P[(i + 1) % L] - p; la, lb = np.linalg.norm(a), np.linalg.norm(b); q = min(q, la * .49, lb * .49)
        if q < 1e-5: o.append(p); continue
        a, b = p + a / la * q, p + b / lb * q; o += [(1 - t) ** 2 * a + 2 * t * (1 - t) * p + t * t * b for t in np.linspace(0, 1, n)]
    return o
def wytnij(o, *c):
    for q in c:
        b = o.modifiers.new('b', 'BOOLEAN'); b.object = q; b.operation = 'DIFFERENCE'; b.solver = 'EXACT'; bpy.context.view_layer.objects.active = o; bpy.ops.object.modifier_apply(modifier='b'); bpy.data.objects.remove(q)
    o.data.set_sharp_from_angle(angle=math.radians(35)); return o
def sruba(n, p, d=(0, 0, 1), r=.0058, h=.0052, m=None, podk=.0072, kat=0., trzpien=0):
    a, b, d = baza(d); p = np.array(p, float); V, F = [], []; N = 48                                # łeb sześciokątny ze ścięciem i odlanym kołnierzem
    pr = [(0, podk, 0), (.0009, podk, 0), (.0013, podk * .97, 0), (.0013, r, 1), (h * .80, r, 1), (h, r, 2), (h * .93, r * .5, 0), (h * .90, 1e-4, 0)]
    for i, (t, q, s) in enumerate(pr):
        for j in range(N):
            u = 2 * math.pi * j / N; he = math.cos(math.pi / 6) / math.cos((u + kat) % (math.pi / 3) - math.pi / 6); w = q * (he if s else 1); w = min(w, r * .885) if s == 2 else w; V.append(p + d * t + (a * math.cos(u) + b * math.sin(u)) * w)
            if i: k = (i - 1) * N; F.append((k + j, k + (j + 1) % N, k + N + (j + 1) % N, k + N + j))
    o = ob(n, V, F, m or SRUB, kat=28)
    if trzpien: walec(n + '_trzpien', p + d * h * .8, p + d * (h + trzpien), r * .52, m or SRUB, .0008, 20)
    return o
def wygl(xs, ys, x, s=.012): g = np.linspace(xs[0] - .1, xs[-1] + .1, 1400); y = np.interp(g, xs, ys); y = np.where(g < xs[0], ys[0] + (g - xs[0]) * (ys[1] - ys[0]) / (xs[1] - xs[0]), np.where(g > xs[-1], ys[-1] + (g - xs[-1]) * (ys[-1] - ys[-2]) / (xs[-1] - xs[-2]), y)); h = g[1] - g[0]; k = np.exp(-.5 * (np.arange(-120, 121) * h / s) ** 2); y = np.convolve(np.pad(y, 120, 'edge'), k / k.sum(), 'valid'); return np.interp(x, g, y)
# ---------------------------------------------------------------- narty
NB = ([-.405, .0, .160, .205, .243, .268, .294, .330, .365, .395, .428], [0, 0, 0, .0010, .0040, .0068, .0108, .0215, .0365, .0530, .0765])       # profil spodu nart bocznych
NP = ([.270, .40, .480, .520, .550, .575, .602, .633, .664, .713, .752], [0, 0, 0, .0020, .0052, .0100, .0170, .0290, .0445, .0735, .0975])     # profil spodu narty przedniej
HN, HB = .0136, .0040
def tex_narty(n, L, w, odp, wew, ziarno, drewno, przod):          # tekstura w metrach: u wzdłuż, v po obwodzie
    NX, NY = (2048, 512) if POD else (4096, 1024); per = 2 * (w + HN); g = np.random.default_rng(ziarno); U, V = np.meshgrid((np.arange(NX) + .5) / NX * L, (np.arange(NY) + .5) / NY * per)
    def sz(a, b, z):                                              # szum gładki o oczkach a x b
        q = np.random.default_rng(z).standard_normal((max(3, int(per / b)) + 3, max(3, int(L / a)) + 3)); y, x = V / per * (q.shape[0] - 2), U / L * (q.shape[1] - 2); i, j = y.astype(int), x.astype(int); f, e = y - i, x - j; f, e = f * f * (3 - 2 * f), e * e * (3 - 2 * e); return (q[i, j] * (1 - e) + q[i, j + 1] * e) * (1 - f) + (q[i + 1, j] * (1 - e) + q[i + 1, j + 1] * e) * f
    kr1, kr2 = w / 2 + HN, w / 2 + HN + w; top = ((V > kr1) & (V < kr2)).astype(float); st = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1) ** 2 * (3 - 2 * np.clip((x - a) / (b - a), 0, 1))
    s1, s2, s3 = sz(.05, .02, ziarno + 1), sz(.012, .006, ziarno + 2), sz(.0016, .0012, ziarno + 3); sl = sz(.09, .0011, ziarno + 4) + .5 * sz(.03, .0008, ziarno + 5)
    C = np.ones((NY, NX, 3)) * np.array([.0105, .0105, .0115]); mie = lambda C, k, a: C + (np.array(k) - C) * np.clip(a, 0, 1)[..., None]
    C = mie(C, (.022, .021, .022), .40 * st(-.3, 1.9, s1 + .18 * sl) * top); C = mie(C, (.017, .0118, .0120), .6 * st(przod, przod + .08, U) * top * st(-1.2, .4, s1)); C = mie(C, (.060, .055, .052), .16 * st(.9, 2.4, sl + .5 * s2) * top)
    rys = np.zeros((NY, NX))                                      # cienkie rysy wzdłuż i w poprzek
    for i in range(520):
        u, v = g.uniform(0, L), kr1 + g.uniform(0, w); d = g.lognormal(math.log(.018), .8); a = g.normal(0, .22) if g.random() < .75 else g.uniform(-1.4, 1.4); t = np.linspace(0, 1, 400); x = ((u + d * t * math.cos(a)) / L * NX).astype(int); y = ((v + d * t * math.sin(a) * (1 + .2 * t)) / per * NY).astype(int); q = (x >= 0) & (x < NX) & (y >= 0) & (y < NY) & (v + d * t * math.sin(a) < kr2) & (v + d * t * math.sin(a) > kr1); rys[y[q], x[q]] = np.maximum(rys[y[q], x[q]], g.uniform(.15, .7))
    C = mie(C, (.085, .078, .072), rys * .7)
    dr = np.zeros((NY, NX))                                       # prześwitujące drewno: podłużne drzazgi
    for u, v, d, q in drewno: dr = np.maximum(dr, np.exp(-((U - u) / d) ** 2 - ((V - (kr1 + v) - .0012 * np.sin((U - u) * 260)) / .0011) ** 2) * q * (st(.1, 1.0, s2 + .9 * s3)))
    C = mie(C, (.25, .165, .095), dr * 1.1); br = np.exp(-((V - kr1) / .0035) ** 2) + np.exp(-((V - kr2) / .0035) ** 2); C = mie(C, (.045, .040, .037), .35 * br * st(-.2, 1.2, s2))
    od = np.zeros((NY, NX))
    for lst, kv, zn in ((odp, kr1, 1), (wew, kr2, -1)):           # białe odpryski na górnej krawędzi
        for u0, u1, h in lst: a = st(-.0016, .0010, np.minimum(U - u0, u1 - U) + .0011 * s2) ; b = st(.0011, -.0002, np.abs((V - kv) * zn - h * .15 + .0006 * s2 + .0004 * s3) - h * (.60 + .22 * s2 + .10 * s3)); od = np.maximum(od, a * b)
        dl = st(1.55, 1.8, s3 * .75 + .8 * s2 + .25 * s1) * st(.0016, .0004, np.abs(V - kv)); od = np.maximum(od, dl * .8)
    C = mie(C, (.60, .58, .54), od); ch = np.clip(.40 + .05 * s1 + .02 * sl - .06 * st(przod, przod + .1, U) + .12 * rys + .3 * od + .3 * dr, .2, .95); wy = np.clip(.6 - .5 * od - .25 * rys - .25 * dr + .012 * sl + .02 * s3, 0, 1); im = []
    for a, b, sr in ((C, 'kolor', 1), (np.stack([wy, ch, wy], -1), 'szorstkosc', 0)):
        q = bpy.data.images.new(f'{n}_{b}', NX, NY, alpha=False, is_data=not sr); a = np.clip(a, 0, 1); a = np.where(a <= .0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - .055) if sr else a; q.pixels.foreach_set(np.concatenate([a, np.ones((NY, NX, 1))], -1).astype(np.float32).ravel()); q.filepath_raw = os.path.join(TU, 'tekstury', f'{n}_{b}.png'); q.file_format = 'PNG'; q.save(); q.pack(); im.append(q)
    M = mat(n, (0, 0, 0), .4); w_ = W(M); uv = w_.n('TexCoord').outputs['UV']; t = []
    for i in im: q = w_.n('TexImage', image=i, interpolation='Cubic', extension='EXTEND'); w_.l(uv, q.inputs[0]); t.append(q)
    w_.l(t[0].outputs[0], w_.b.inputs['Base Color']); sp = w_.n('SeparateColor'); w_.l(t[1].outputs[0], sp.inputs[0]); w_.l(sp.outputs[1], w_.b.inputs['Roughness']); w_.wyp((w_.szum(38, 3), .0012, .12), (sp.outputs[0], .0005, .6)); return M
def slizg():                                                      # jasna, zszarzała warstwa ślizgowa
    M = mat('slizg', (.36, .34, .31), .6); w = W(M); s1 = w.szum(60, 5); s2 = w.szum(900, 3, rozc=(1, .25, 1)); w.l(w.mie(w.mr(s2, .52, .68, 0, .55), w.mie(w.mr(s1, .35, .7), (.44, .42, .385), (.27, .25, .225)), (.10, .088, .075)), w.b.inputs['Base Color']); w.wyp((s2, .0004, .4)); return M
SLIZ = slizg()
def narta(n, x0, w, pr, y0, y1, ybial, sc_t, sc_p, rowek, m, zad=0):
    y = np.unique(np.r_[y0, y0 + .0015, y0 + .004, np.arange(y0 + .008, y1 - .03, .004), np.linspace(y1 - .03, y1, 22), ybial, ybial + .0006]); z = wygl(*pr, y); s = np.r_[0, np.cumsum(np.hypot(np.diff(y), np.diff(z)))]; ty, tz = np.gradient(y, s), np.gradient(z, s); q = np.hypot(ty, tz); ty, tz = ty / q, tz / q; g = np.random.default_rng(zad + 11)
    def pas(nz, h0, h1, wd, mm, koniec, gora):
        rn, rg = .0008, .0022 if gora else .0006; nt = 28; pr_ = [(0., h0)] ; hw = wd / 2                    # przekrój jednostkowy: (x, wysokość)
        pr_ += [(hw - rn, h0), (hw, h0 + rn)] + [(hw, h1 - rg)] + [(hw - rg + rg * math.sin(t), h1 - rg + rg * math.cos(t)) for t in (1.2, .8, .4)] ; k = len(pr_); pr_ += [(x, h1) for x in np.linspace(hw - rg, -hw + rg, nt)] + [(-x, h) for x, h in pr_[1:k][::-1]]; P = np.array(pr_); N = len(P); od = np.r_[0, np.cumsum(np.hypot(*np.diff(np.r_[P, P[:1]], axis=0).T))]; per = 2 * (wd + (h1 - h0)) ; V, F, U = [], [], []; I = [i for i in range(len(y)) if y[i] <= koniec + 1e-9]
        for c, i in enumerate(I):
            sk = 0
            if y[i] < y0 + sc_t: sk = (sc_t - (y[i] - y0)) * .9
            if y[i] > y1 - sc_p: sk = max(sk, (y[i] - (y1 - sc_p)) * 1.0)
            if y[i] > y1 - .003: sk += .003 * (1 - math.sqrt(max(0, 1 - ((y[i] - y1 + .003) / .003) ** 2)))
            hh = max(hw - sk, .004); zwez = np.clip(P[:, 0], -hh, hh); h = P[:, 1].copy()
            if gora:
                if y[i] > ybial: h = np.where(h < h0 + .003, h - (h0 - .0002) * min(1, (y[i] - ybial) / .0005), h)
                a, b = rowek[0], rowek[1]; ok = np.clip((y[i] - a) / .05, 0, 1) * np.clip((b - y[i]) / .06, 0, 1); h = h + (P[:, 1] >= h1 - 1e-9) * ok * rowek[2] * (np.exp(-((P[:, 0] - .0035) / .0035) ** 2) - np.exp(-((P[:, 0] + .0035) / .0035) ** 2))
                r_ = max(0, 1 - (y[i] - y0) / .004); h = h - (P[:, 1] >= h1 - 1e-9) * r_ * .0016
            dy = np.zeros(N)
            if c == 0: dy = np.array([.0013 * noise.noise((p[0] * 260, p[1] * 400, zad * 7.7)) + .0010 * noise.noise((p[0] * 700, p[1] * 900, zad)) for p in P]) * (1 if gora else .5)      # postrzępiony tył
            for j in range(N + 1):
                e = j % N; V.append((x0 + zwez[e], y[i] - tz[i] * h[e] + dy[e], z[i] + ty[i] * h[e])); U.append((s[i] / s[-1], min(od[j] / od[-1], 1)))
                if c and j < N: k = (c - 1) * (N + 1); F.append((k + j, k + j + 1, k + N + 2 + j, k + N + 1 + j))
        F += [tuple(range(N)), tuple(range(len(V) - N - 1, len(V) - 1))[::-1]]; F = [q[::-1] for q in F]; return ob(nz, V, F, mm, uv=U, kat=40)
    pas(n + '_slizg', 0, HB + .0002, w - .0006, SLIZ, ybial, False); return pas(n, HB, HN, w, m, y1, True), s[-1]
SZ = .0765; XN = .2065; ys = lambda *a: [(p + .405, q + .405, h) for p, q, h in a]
dre = [(.03, .040, .02, 1), (.055, .034, .014, .9), (.09, .030, .018, .7), (.13, .045, .012, .6), (.02, .055, .010, .8), (.36, .05, .012, .5)]
MNP = tex_narty('narta_prawa', .855, SZ, ys((-.371, -.365, .0022), (-.330, -.326, .0016), (-.318, -.312, .0014), (-.303, -.252, .0020), (-.247, -.243, .0014), (-.068, -.060, .0024), (-.02, -.017, .0012), (.095, .101, .0016), (.128, .162, .0019), (.252, .259, .0022), (.335, .338, .0012)), ys((-.405, -.397, .003), (-.33, -.322, .0014), (.03, .034, .001)), 3, dre, .50)
MNL = tex_narty('narta_lewa', .855, SZ, ys((-.405, -.390, .0026), (-.36, -.352, .0016), (-.29, -.27, .0012), (.12, .126, .0016), (.19, .203, .0014)), ys((-.33, -.318, .0012), (-.20, -.19, .001)), 8, [(.02, .048, .03, 1), (.06, .044, .03, 1), (.10, .040, .02, .7), (.62, .035, .012, 1), (.60, .042, .010, .8)], .60)
narta('narta_prawa', XN, SZ, NB, -.405, .4195, .3965, .002, .019, (.09, .34, .0007), MNP, 1); narta('narta_lewa_tmp', XN, SZ, NB, -.408, .4195, .3965, .002, .019, (.09, .34, .0007), MNL, 2)
for q in ('narta_lewa_tmp', 'narta_lewa_tmp_slizg'): o = bpy.data.objects[q]; lustro(o, q.replace('_tmp', '')); bpy.data.objects.remove(o)
yp = lambda *a: [(p - .270 + .006 * (p > .6), q - .270 + .006 * (q > .6), h) for p, q, h in a]
MPR = tex_narty('narta_przednia', .497, .0725, yp((.300, .303, .0016), (.476, .488, .0018), (.494, .503, .0014), (.548, .551, .0012), (.558, .567, .0022), (.588, .591, .0012), (.595, .606, .0022), (.640, .643, .0016), (.668, .694, .0022), (.702, .710, .0016)), yp((.43, .433, .001),), 21, [(.44, .02, .008, .8)], .30)
narta('narta_przednia', 0, .0725, NP, .272, .7400, .7135, .010, .018, (.46, .68, .0010), MPR, 3)
def na_przedniej(y, h=0): z = wygl(*NP, np.array([y - .002, y + .002])); t = np.array([0, .004, z[1] - z[0]]); t /= np.linalg.norm(t); n = np.array([0, -t[2], t[1]]); return np.array([0, y, z.mean()]) + n * (HN + h), t, n
# naklejka
im = bpy.data.images.load(os.path.join(TU, 'naklejka.png')); im.pack()
M = mat('naklejka', (1, 1, 1), .45); w = W(M); q = w.n('TexImage', image=im); w.l(w.n('TexCoord').outputs['UV'], q.inputs[0]); w.l(q.outputs[0], w.b.inputs['Base Color']); z = HN + .00025; ob('naklejka', [(.0105, .292, z), (.0105, .362, z), (-.0065, .362, z), (-.0065, .292, z)], [(0, 1, 2, 3)], M, uv=[(0, 0), (1, 0), (1, 1), (0, 1)])
# ---------------------------------------------------------------- płytki, śruby i wsporniki siedziska
RY = ([-.392, -.289, -.197, -.108, -.023, .060, .125], [.2520, .2412, .2350, .2312, .2288, .2285, .2300]); RR = .0088; XR = .0885
def strona():
    z0, z1 = .0085, .0168; o = [ob('plytka', [(x, y, z) for z in (z0, z1) for x, y in ((.1705, -.2325), (.2465, -.2325), (.2465, -.0205), (.1705, -.0205))], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], CZER, .0026, 4)]
    for i, (y, xx) in enumerate([(y, x) for y in (-.2183, -.1816, -.0727, -.0347) for x in (.1903, .2260)]): o.append(sruba(f'sruba_p{i}', (xx, y, z1 - .0001), kat=R.uniform(0, 1)))
    # tłoczony wspornik: płaska ścianka z przetłoczeniem i kołnierze zagięte do środka
    TT, TP, DP, DT = (np.array(p) for p in ((.0950, -.2000, .2250), (.0930, -.0075, .2200), (.1755, -.0790, .0160), (.1725, -.1790, .0160))); nm = np.cross(TP - TT, DT - TT); nm /= np.linalg.norm(nm); nm = nm if nm[0] > 0 else -nm
    zag = zaokr([(.0000, -.0205), (0, 0), (1, 0), (1, -.0205)], 0); r = .0042; pas = [('L', -.0200), ('L', -.0120), ('L', -.0070)] + [('l', t) for t in np.linspace(0, 1, 7)]; NX, NY = (64, 84) if POD else (110, 150)
    t = np.array([(.1203, -.1645, .1950), (.1100, -.0535, .1880), (.1418, -.0800, .0905), (.1502, -.1580, .0945)]); ex = (TP - TT) - nm * ((TP - TT) @ nm); ex /= np.linalg.norm(ex); ey = np.cross(nm, ex); ey = ey if ey[2] > 0 else -ey; f2 = lambda p: np.array([(p - TT) @ ex, (p - TT) @ ey]); okno = [f2(p) for p in t]; okno[0], okno[1], okno[2], okno[3] = okno
    def sdf(p):                                                   # odległość od zaokrąglonego czworokąta (ujemna w środku)
        c = sum(okno) / 4; d = -1e9
        rr = .010; e = []
        for i in range(4):
            a, b = okno[i], okno[(i + 1) % 4]; k = (b - a) / np.linalg.norm(b - a); n_ = np.array([k[1], -k[0]]); n_ = n_ if (a - c) @ n_ > 0 else -n_; e.append((p - a) @ n_ + rr)
        e = np.array(e); m = np.maximum(e, 0); return np.minimum(e.max(), 0) + math.sqrt((np.sort(m)[-2:] ** 2).sum()) - rr
    V, F = [], []; dl = None
    for j in range(NY + 1):
        v = j / NY; A, B = DT + (TT - DT) * v, DP + (TP - DP) * v; k = (B - A); Lk = np.linalg.norm(k); k /= Lk; ry = []
        ry += [A - nm * h for h in (.0190, .0120, r)] + [A + k * r * (1 - math.cos(u)) - nm * r * (1 - math.sin(u)) for u in (.4, .8, 1.2)]
        for i in range(NX + 1): p = A + k * (r + (Lk - 2 * r) * i / NX); d = sdf(f2(p)); g = np.clip((.0015 - d) / .0062, 0, 1); ry.append(p - nm * (.0072 * g * g * (3 - 2 * g) - .0007 * math.exp(-((d - .0022) / .0012) ** 2)))
        ry += [B - k * r * (1 - math.cos(u)) - nm * r * (1 - math.sin(u)) for u in (1.2, .8, .4)] + [B - nm * h for h in (r, .0120, .0190)]; w = len(ry); V += ry
        if j: q = (j - 1) * w; F += [(q + i, q + i + 1, q + w + i + 1, q + w + i) for i in range(w - 1)]
    q = ob('wspornik', V, F, CZER, kat=50); b = q.modifiers.new('g', 'SOLIDIFY'); b.thickness = .0022; b.offset = 0; bpy.context.view_layer.objects.active = q; bpy.ops.object.modifier_apply(modifier='g'); q.data.set_sharp_from_angle(angle=math.radians(50)); o.append(q)
    g = lambda p, y: np.array([np.interp(y, [TT[1], TP[1]], [TT[0], TP[0]]) + p, y, np.interp(y, *RY) - RR * .93]); o += [spaw('spaw_g1', [g(.0008, y) for y in (-.187, -.170, -.150)], .0026), spaw('spaw_g2', [g(.0008, y) for y in (-.072, -.050, -.028)], .0026)]
    pn = lambda y, z: TT + (TP - TT) * ((y - TT[1]) / (TP[1] - TT[1])) if False else np.array([DT[0] + (z - .016) / (.221 - .016) * (.0940 - DT[0]) + .0012, y, z])      # punkt na ściance
    o.append(spaw('spaw_dol', [pn(y, .0178) + (.0008, 0, 0) for y in (-.176, -.150, -.110, -.081)], .0022))
    # języczek: wygięty klin wspawany w dół ścianki
    a, b, c, d = pn(-.1405, .0560), pn(-.1125, .0545), np.array([.1935, -.1125, .0205]), np.array([.1935, -.1420, .0205]); e, f_ = pn(-.1125, .022), pn(-.1420, .022); h = np.array([-.002, 0, -.0022]); o.append(ob('jezyczek', [a, b, c, d, c + h, d + h, e, f_], [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6, 7), (0, 3, 5, 7), (1, 6, 4, 2), (0, 7, 6, 1)], CZER, .0016)); o += [spaw('spaw_jg', [pn(-.1435, .050), pn(-.1410, .0572), pn(-.127, .0582), pn(-.1115, .0565), pn(-.1090, .049)], .0024), spaw('spaw_jp', [pn(-.1090, .050), pn(-.1085, .036), pn(-.1090, .022)], .0022), spaw('spaw_jt', [pn(-.1435, .050), pn(-.1440, .036), pn(-.1440, .022)], .0020)]
    # trójkątne zastrzały przy kołnierzach
    for nz, y0, dy, k in (('t', -.1795, -.036, -1), ('p', -.0785, .031, 1)):
        x = .1665; zb, zt = .0160, .0480; yt = y0 + (zt - zb) * (-.10 if k < 0 else .36); o.append(wycisk('zastrzal_' + nz, [(y0 - k * .002, zb), (y0 + dy, zb), (y0 + dy, zb + .002), (yt, zt), (yt - k * .002, zt)], x, .0024, CZER, .0006)); o.append(spaw('spaw_z' + nz, [(x + .003, y0 + k * .001, zb + .003), (x + .002, (y0 + yt) / 2 + k * .001, (zb + zt) / 2), (x + .0005, yt + k * .0005, zt - .001)], .0019))
    return o
for o in strona(): lustro(o)
rz = lambda y: float(np.interp(y, *RY))
po = [(XR, -.391, .2520), (XR, -.340, .2464), (XR, -.289, .2412), (XR, -.197, .2350), (XR, -.108, .2312), (XR, -.023, .2288), (XR, .060, .2285), (XR - .001, .115, .2298), (XR - .012, .150, .2312), (XR - .034, .171, .2320), (XR - .055, .179, .2325), (.022, .183, .2325)]
rura('rama', po + [(-x, y, z) for x, y, z in po[::-1]], RR, CZER, .005, 28); walec('rama_tyl', (-XR, -.386, .2515), (XR, -.386, .2515), .0072, CZER)
for s in (-1, 1): d = np.array([0, -.0995, .0113]); d /= np.linalg.norm(d); p = np.array([s * XR, -.391, .2520]); tocz(f'zaslepka_{s}', p - d * .006, d, [(0, .0092), (.0006, .0102), (.0120, .0104), (.0150, .0098), (.0168, .0080), (.0174, .0040), (.0174, 0)], PLAS, 36)
# ---------------------------------------------------------------- siedzisko
def siedzisko():
    W_, L_, H_ = .0880, .2930, .038; yc = -.1085; r = .0105; ZT = ([-.405, -.385, -.370, -.350, -.325, -.300, -.285, -.240, -.190, -.140, -.090, 0, .050, .100, .140, .165, .190], [.3440, .3475, .3475, .3420, .3325, .3190, .3125, .3045, .2990, .2938, .2925, .2935, .2955, .2970, .2995, .2990, .2950]); ZB = ([-.41, -.30, -.20, -.10, 0, .19], [.2590, .2478, .2405, .2368, .2344, .2362])
    def os_(d, n, r_=r): t = np.tan(np.linspace(0, math.pi / 4, 7)) * r_; a = np.linspace(-(d - r_), d - r_, n); return np.r_[-(d - r_) - t[:0:-1], a, d - r_ + t[1:]]
    g = 2 if POD else 1; X, Y, Z = os_(W_, 48 // g), os_(L_, 150 // g), os_(H_, 22 // g)
    def M_(p):
        p = np.asarray(p, float); d = np.array([W_, L_, H_]); i = np.clip(p, -(d - r), d - r); q = p - i; n = np.linalg.norm(q, axis=-1, keepdims=True); p = i + np.where(n > 1e-9, q / np.maximum(n, 1e-9) * np.minimum(n, r), 0) if False else i + q / np.maximum(n, 1e-9) * r * (n > 1e-9)
        x, y, z = p[..., 0], p[..., 1] + yc, p[..., 2]; t = (z / H_ + 1) / 2; zt, zb = wygl(*ZT, y, .007) + .0032, wygl(*ZB, y, .02); u = np.clip(np.abs(x) / W_, 0, 1); zz = zb + t * (zt - zb) + .0065 * (1 - u ** 2.4) * np.clip((t - .5) * 2, 0, 1) ** 2 * np.clip((y + .43) / .05, 0, 1)
        kl = np.clip((-.33 - y) / .07, 0, 1); kp = np.clip((y - .14) / .04, 0, 1); y = y - kl * (1 - t) ** 1.2 * .020 + kl * .006 - .006 * kl * np.exp(-((t - .06) / .06) ** 2) + kp * (1 - t) * .007; b = 4 * t * (1 - t); x = x + np.sign(x) * np.clip((u - .8) / .2, 0, 1) * (.0030 * b + .0034 * (1 - t) ** 2 - .0012); ro = np.clip((np.abs(x) - .064) / .027, 0, 1); y = y - kp * ro ** 2 * .011 + kl * ro ** 2 * .004
        fa = np.array([noise.noise((a * 13, c * 9, e * 16)) * .0026 + noise.noise((a * 34 + 5, c * 24, e * 40)) * .0011 for a, c, e in zip(x.ravel(), y.ravel(), zz.ravel())]).reshape(x.shape); sr = np.clip((t - .1) * 3, 0, 1); li = y - .055 + .33 * (x + .04) * -1; zz = zz + fa * sr - .0008 * np.exp(-(li / .0016) ** 2) * (np.abs(x + .035) < .055) * (t > .9); x = x + fa * .9 * np.clip((u - .85) / .1, 0, 1); return np.stack([x, y, zz], -1)
    V, F = [], []; ile = 0
    for a, b, c, s in ((X, Y, H_, 1), (X, Y, -H_, -1), (X, Z, L_, -1), (X, Z, -L_, 1), (Y, Z, W_, 1), (Y, Z, -W_, -1)):
        A, B = np.meshgrid(a, b, indexing='ij'); C = np.full_like(A, c); P = np.stack([A, B, C], -1) if a is X and b is Y else np.stack([A, C, B], -1) if a is X else np.stack([C, A, B], -1); n, m = A.shape; V.append(P.reshape(-1, 3)); i = np.arange((n - 1) * m).reshape(n - 1, m)[:, :-1].ravel() + ile; q = np.c_[i, i + m, i + m + 1, i + 1]; F += [tuple(k) for k in (q if s > 0 else q[:, ::-1])]; ile += n * m
    V = np.vstack(V); k, od = np.unique(np.round(V, 7), axis=0, return_inverse=True); od = od.ravel(); F = [tuple(od[list(f)]) for f in F]; P = M_(k); o = ob('siedzisko', P, F, SKOR, kat=180)
    rg = lambda x, y, z: M_(np.array([[x, y, z]]))[0]
    for s in (-1, 1):                                             # lamówka wzdłuż górnych krawędzi i szwy na narożnikach
        c = rg(0, 0, 0); kr = [M_(np.array([[s * W_, y, H_]]))[0] + np.array([-s * .0002, 0, -.0002]) for y in np.linspace(-L_ + .004, L_ - .004, 150)]; rura(f'lamowka_{s}', kr, .00085, SZEW, seg=8, prosta=True, kat=180)
        for e in (-1, 1):
            p = np.array([M_(np.array([[s * W_, e * L_, z]]))[0] + np.array([s * .0001, e * .0001, 0]) for z in np.linspace(-H_ * .86, H_ * .97, 60)]); rura(f'szew_{s}{e}', p, .0007, SKOR, seg=8, prosta=True, kat=180); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
            for a in np.arange(.002, L[-1] - .004, .0052): t = np.linspace(a, a + .0034, 5); q = np.c_[[np.interp(t, L, p[:, i]) for i in range(3)]].T + np.array([s, e, 0]) * .00055; rura('scieg', q, .00042, SZEW, seg=6, prosta=True, kat=180)
siedzisko()
# ---------------------------------------------------------------- skrzynka przednia z odblaskiem
def skrzynka():
    zb = lambda y: float(wygl([.05, .100, .1322, .164, .2027, .245, .300, .372], [.229, .2175, .2010, .1880, .1775, .1688, .1650, .1632], y, .010)); xt, xm, xb = .0272, .0322, .0262; Y = np.r_[np.linspace(.060, .150, 10), .160, .1745, .1765, np.linspace(.19, .368, 22)]; V, F = [], []
    zt = lambda y: .2545 if y > .176 else .2545 - (.1765 - y) * 1.25 if y > .160 else .2335 - (.160 - y) * .08
    sc = lambda z: np.interp(z, [.1632, .218, .2545], [.0230, .0062, 0])
    for i, y in enumerate(Y):
        a, c = zt(y), zb(y); m = .2175 + (.2335 - .2175) * np.clip((.37 - y) / .21, 0, 1); m = min(m, a - .002); c = min(c, m - .002)
        for x, z in ((xt, a), (xm, m), (xb, c), (-xb, c), (-xm, m), (-xt, a)): V.append((x, y + sc(z) * np.clip((y - .28) / .088, 0, 1) ** 1.3, z))
        if i: k = 6 * (i - 1); F += [(k + j, k + (j + 1) % 6, k + 6 + (j + 1) % 6, k + 6 + j) for j in range(6)]
    n = len(V); F += [tuple(range(6)), tuple(range(n - 6, n))]; V = np.array(V); ob('skrzynka', V, F, CZER, .0030, 4, kat=30)
    for s in (-1, 1):
        q = lambda y: np.array([s * (xm + .0001), y, .2175 + .016 * np.clip((.37 - y) / .21, 0, 1)]); rura(f'zakladka_{s}', [q(y) for y in np.linspace(.172, .366, 12)], .0011, CZER, seg=8, kat=90); spaw(f'spaw_s{s}', [q(y) for y in (.335, .350, .366)], .0024); spaw(f'spaw_t{s}', [q(y) for y in (.196, .208, .220)], .0021); spaw(f'spaw_ramy{s}', [(s * .0330, .176, .2430), (s * .0345, .188, .2400), (s * .0335, .1905, .2320), (s * .033, .184, .2235)], .0024)
    H6 = lambda d, z0=.1632, z1=.2545: np.array([(xt + d, z1 + d), (xm + d, .2175), (xb + d, z0 - d), (-xb - d, z0 - d), (-xm - d, .2175), (-xt - d, z1 + d)])
    tyl = lambda z: .3672 + sc(z); prz = lambda z: np.interp(z, [.162, .2175, .257], [.4045, .3905, .3838]); V, F, mi = [], [], []
    for f, d, dy in ((tyl, .0022, 0), (prz, .0022, 0), (prz, -.0030, 0), (prz, -.0036, -.0034)): V += [(x, f(z) + dy, z) for x, z in H6(d)]
    for i in range(3): F += [(6 * i + j, 6 * i + (j + 1) % 6, 6 * i + 6 + (j + 1) % 6, 6 * i + 6 + j) for j in range(6)]
    F += [tuple(range(6)), tuple(range(18, 24))]; ob('oprawa', V, F, PLAS, .0012, 3, kat=30); P = H6(-.0030); ob('szybka', [(x, prz(z) + dy, z) for dy in (-.0060, -.0018) for x, z in P], [tuple(range(6))[::-1], tuple(range(6, 12))] + [(j, (j + 1) % 6, 6 + (j + 1) % 6, 6 + j) for j in range(6)], ODBL, .0009, 3)
skrzynka()
# ---------------------------------------------------------------- oś kierownicy
NO = .375; oy = lambda z: .3645 + (.1439 - z) * NO; os_ = np.array([0, -NO, 1]) / math.hypot(NO, 1); A = lambda z: np.array([0, oy(z), z])
walec('glowka', A(.1500), A(.2755), .0162, CZER, .001, 48); spaw('spaw_glowki', [np.array([.0180 * math.cos(u), oy(.2550) + .0190 * math.sin(u), .2553]) for u in np.linspace(0, 2 * math.pi, 26)], .0024); spaw('spaw_glowki_d', [np.array([.0172 * math.cos(u), oy(.1632) + .0182 * math.sin(u), .1628]) for u in np.linspace(0, 2 * math.pi, 26)], .0018)
tocz('pierscien_g', A(.2705), os_, [(0, .0150), (0, .0192), (.0012, .0202), (.0108, .0202), (.0120, .0192), (.0120, .0115)], CYNK, 56); tocz('pierscien_d', A(.1505), -os_, [(-.0008, .0150), (0, .0182), (.0010, .0192), (.0095, .0190), (.0108, .0178), (.0108, .0110)], CYNK, 56); tocz('podkladka', A(.2855), os_, [(0, .009), (0, .0140), (.0022, .0140), (.0022, .009)], PLAS, 40)
walec('rura_wewn', A(.120), A(.150), .0112, CZER, .0005); tocz('oring', A(.1345), -os_, [(0, .010), (0, .0140), (.0010, .0150), (.0026, .0150), (.0036, .0140), (.0036, .010)], GUMA, 40); walec('rura_dolna', A(.1310), A(.0700), .0138, CZER, .0012, 44); spaw('spaw_dolny', [A(.0725) + .0146 * (np.array([1, 0, 0]) * math.cos(u) + np.cross(os_, (1, 0, 0)) * math.sin(u)) for u in np.linspace(0, 2 * math.pi, 24)], .0022)
rura('wspornik_kier', [A(.262), A(.285), (0, .3040, .306), (0, .2962, .330), (0, .2950, .354), (0, .2995, .3765), (0, .3085, .3955), (0, .3205, .4125), (0, .3345, .4290), (0, .3520, .4480)], .0090, CZER, .003, 32); YK, ZK = .3605, .4478; walec('kierownica', (-.226, YK, ZK), (.226, YK, ZK), .0106, CZER, .001, 44); spaw('spaw_kier', [np.array([.0098 * math.cos(u), .3455 + .0075 * math.sin(u) * .8 - .0005, .4408 + .0085 * math.sin(u) * -.78]) for u in np.linspace(0, 2 * math.pi, 24)], .0019)
pudlo('nosek', (-.007, .3630, .4290), (.007, .3725, .4390), CZER, .0015)
# zacisk chromowany ze śrubą
tocz('zacisk', np.array([0, oy(.2795) + .0005, .2795]) + 0, np.array([0, -.0085, .0300]), [(0, .0098), (0, .0128), (.0010, .0136), (.0300, .0136), (.0312, .0128), (.0312, .0085)], CHROM, 56)
def ramie():
    P = zaokr([(.3010, .3085), (.3125, .2800), (.3270, .2855), (.3520, .3100), (.3620, .3165), (.3600, .3265), (.3440, .3270), (.3100, .3150)], [.001, .001, .012, .006, .004, .004, .004, .003]); k = len(P); f = lambda y: .0134 - .0026 * np.clip((y - .315) / .045, 0, 1); V = [(-f(p[0]), *p) for p in P] + [(f(p[0]), *p) for p in P]; o = ob('ramie_zacisku', V, [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)], CHROM, .0016, 4, kat=30); return wytnij(o, pudlo('c', (-.0011, .322, .26), (.0011, .39, .35), CHROM, 0))
ramie(); walec('tulejka', (-.0125, .3590, .3205), (.0135, .3590, .3205), .0078, CHROM, .001); sruba('sruba_zac', (.0135, .3590, .3205), (1, 0, 0), .0052, .0046, SRUB, .0068, .3); tocz('nakretka_zac', (-.0125, .3590, .3205), (-1, 0, 0), [(0, .0072), (.0012, .0074), (.0014, .0058), (.0060, .0058), (.0075, .0040), (.0078, 0)], SRUB, 24)
# rączki: gumowe tuleje z falami na palce i grzybkiem na końcu
def raczka(s):
    t = np.r_[np.linspace(0, .003, 5), np.linspace(.004, .086, 130), np.linspace(.087, .1285, 60)]; pr = []
    for q in t:
        b = .0132 + .0026 * math.sqrt(max(0, 1 - (1 - min(q / .003, 1)) ** 2))
        if q > .080: u = np.clip((q - .080) / .040, 0, 1); b = .0158 - .0024 * math.sin(min(u * 2.2, 1) * math.pi) + (.0315 - .0158) * u ** 3.0
        if q > .1205: b = .0315 - .0004 + .0006 * math.sin((q - .1205) / .003 * 1.5)
        pr.append((q, b))
    tk = .1235; pr = [p for p in pr if p[0] < tk] + [(tk + .0006 + .0140 * math.sin(a), .0317 * math.cos(a) ** .82) for a in np.linspace(.03, 1.44, 26)]; pr = [p for p in pr if p[1] > .0036] + [(tk + .0143, .0034), (tk + .0060, .0030), (tk + .0060, 0)]
    def f(x, r, u):                                               # u = 0: przód, potem w dół
        if .006 < x < .090 and r > .009: g = (1 - math.cos(u - ang)) / 2; c = 1 - np.clip((g - .52) / .30, 0, 1) ** 2 * (3 - 2 * np.clip((g - .52) / .30, 0, 1)); ok = min(1, (x - .006) / .010, (.090 - x) / .008); r += ok * (c * (.0040 * abs(math.sin(math.pi * (x - .010) / .0200)) ** .8 - .0026) + (1 - c) * (.0007 * (math.sin(2 * math.pi * x / .0052) > .1) - .0002) * (x > .022))
        return r
    a, b, d = baza((s, 0, 0)); cel = np.array([0, .10, -.99]); ang = math.atan2(cel @ b, cel @ a); o = tocz(f'raczka_{s}', (s * .1080, YK, ZK), (s, 0, 0), pr, GUMA, 96, f=f, kat=40); return o
raczka(1); raczka(-1)
def oslona(n, z0, z1, gora):
    k = 1 if gora else .80; q = [(.1120, .0085), (.0480, .0185), (-.0480, .0185), (-.1120, .0085), (-.1120, -.0075), (-.0480, -.0175), (.0480, -.0175), (.1120, -.0075)]; P = zaokr(q, [.004, .014, .014, .004, .004, .014, .014, .004], 5); P = [(x, YK + (.0085 if gora else .001) + y * k) for x, y in P]; o = wycisk(n, P, z0, z1 - z0, PLAS, .0020, 4, uklad='xy')
    if gora:
        for a, b in (((-.0210, -.0075), (.0210, -.0069)), ((-.0210, .0069), (.0210, .0075)), ((-.0210, -.0075), (-.0204, .0075)), ((.0204, -.0075), (.0210, .0075))): pudlo('znak', (a[0], YK + .0085 + a[1], z1 - .0002), (b[0], YK + .0085 + b[1], z1 + .00055), PLAS, 0)
        t = bpy.data.curves.new('znak', 'FONT'); t.body = 'SKI'; t.size = .0150; t.align_x = 'CENTER'; t.align_y = 'CENTER'; t.extrude = .0005; q = bpy.data.objects.new('t', t); S.collection.objects.link(q); q.location = (0, YK + .0085, z1 + .0001); bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(q.evaluated_get(bpy.context.evaluated_depsgraph_get())); me.transform(q.matrix_world); bpy.data.objects.remove(q); q = bpy.data.objects.new('znak', me); S.collection.objects.link(q); q.parent = KOR; me.materials.clear(); me.materials.append(PLAS)
    return o
oslona('oslona_g', ZK + .0108, ZK + .0205, True); oslona('oslona_d', ZK - .0190, ZK - .0125, False)
# ---------------------------------------------------------------- zwrotnica i widełki nad przednią nartą
walec('drazek', (-.1800, .3452, .0835), (.1800, .3452, .0835), .0100, CZER, .001, 40)
def ucho(s):
    c = np.array([.3452, .0835]); P = [c + .0192 * np.array([math.cos(a), math.sin(a)]) for a in np.linspace(math.radians(62), math.radians(285), 26)] + [(.3660, .0615), (.3860, .0640), (.3800, .1060), (.3620, .1035)]; x = .0142 if s > 0 else -.0176; o = wycisk(f'ucho_{s}', P, x, .0034, CZER, .0010); spaw(f'spaw_ucho{s}', [(x + .0017, .3790, .066), (x + .0017, .3745, .085), (x + .0017, .3690, .103)], .0026); return o
ucho(1); ucho(-1); wycisk('ucho_mostek', [(.3650, .0640), (.3690, .0640), (.3650, .1030), (.3610, .1030)], -.0150, .0300, CZER, .0010); rura('zaczep', [(.0060, .3640, .0650), (.0075, .3650, .0560), (.0040, .3750, .0500), (0, .3850, .0530)], .0042, CZER, .002, 14)
for s in (-1, 1):
    P = zaokr([(.3790, .0660), (.4290, .0847), (.4350, .0730), (.4290, .0570), (.4225, .0330), (.4100, .0250), (.3975, .0320), (.3830, .0540)], [.002, .003, .004, .010, .008, .010, .008, .004]); wycisk(f'policzek_wid{s}', P, .0195 if s > 0 else -.0225, .0030, CZER, .0010); sruba(f'sruba_wid{s}', (s * .0225, .4100, .0400), (s, 0, 0), .0064, .0058, SRUB, .0086, .2)
ob('widelki_gora', [(x, y, z) for x in (-.0225, .0225) for y, z in ((.3790, .0660), (.4290, .0847), (.4302, .0815), (.3802, .0628))], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], CZER, .0012); ob('widelki_przod', [(x, y, z) for x in (-.0225, .0225) for y, z in ((.4272, .0842), (.4302, .0832), (.4352, .0700), (.4322, .0690))], [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], CZER, .0009)
wycisk('podstawa_g', zaokr([(-.0275, .3480), (.0250, .3480), (.0250, .4570), (-.0275, .4570)], .005), HN - .0004, .0040, GUMA, .0008, uklad='xy'); wycisk('podstawa_p', zaokr([(-.0265, .3495), (.0240, .3495), (.0240, .4555), (-.0265, .4555)], .005), HN + .0036, .0032, CZAR, .0010, uklad='xy'); ob('podstawa_blok', [(x * k, y, z) for z, k, ya, yb in ((HN + .006, 1.12, .3800, .4440), (.0520, .93, .3960, .4260)) for x, y in ((-.0168, ya), (.0168, ya), (.0168, yb), (-.0168, yb))], [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], CZAR, .0030, 4)
for i, (x, y) in enumerate(((.0155, .3610), (-.0180, .3610), (.0155, .4470), (-.0180, .4470))): sruba(f'sruba_b{i}', (x, y, HN + .0067), r=.0050, h=.0050, podk=.0066, kat=i * .3, m=SRUB, trzpien=.0028)
# ---------------------------------------------------------------- pedały na dziobach nart (prawa strona + odbicie)
def pedal():
    o = []; xl, xp = .1830, .2535; P = zaokr([(.3315, .0400), (.3365, .0780), (.3440, .0868), (.3530, .0850), (.3830, .0725), (.3860, .0655)], [.003, .010, .009, .010, .004, .003])
    for x in (xl, xp - .0024): o.append(wycisk('policzek_ped', P, x, .0024, CZAR, .0007))
    a, b = np.array([.3315, .0400]), np.array([.3860, .0655]); t = (b - a) / np.linalg.norm(b - a); n = np.array([-t[1], t[0]]); o.append(wycisk('podstawa_ped', [a, b, b + n * .0030, a + n * .0030], xl + .0005, xp - xl - .001, CZAR, .0006)); o.append(wycisk('podkladka_ped', [a - n * .0052 + t * .002, b - n * .0052 - t * .002, b, a], xl + .002, xp - xl - .004, GUMA, .0006))
    for i, (x, y) in enumerate(((.2016, .3735), (.2375, .3735), (.2016, .3420), (.2375, .3420))): p = a + t * ((y - a[0]) / t[0]) + n * .0028; o.append(sruba(f'sruba_ped{i}', (x, *p), (0, *n), .0055, .0058, SRUB, .0076, i * .4)); q = np.array([0, *n]) * .0056; o.append(walec('trzpien_ped', np.array([x, *p]) + q, np.array([x, *p]) + q * 1.75, .0030, SRUB, .0008, 20))
    hy, hz = .3470, .0735; o.append(walec('tuleja_ped', (xl + .0024, hy, hz), (xp - .0024, hy, hz), .0100, CZAR, .0006)); o.append(tocz('oczko', (xp, hy, hz), (1, 0, 0), [(0, .0088), (.0012, .0088), (.0020, .0080), (.0021, .0056), (.0006, .0050), (.0006, .0040), (.0012, .0036), (.0010, 0)], CYNK, 36)); o.append(tocz('oczko_w', (xl, hy, hz), (-1, 0, 0), [(0, .0086), (.0016, .0084), (.0020, .0060), (.0020, 0)], CYNK, 28))
    # stopka: karbowana płyta z bokami zwężającymi się ku tyłowi
    zg = lambda y: .0977 - .155 * (y - .2535); xa, xb = .1865, .2505; ya, yb = .2525, .3175; Y = [ya + .0045]; Z = [0]; yk = ya + .0055
    while yk < yb - .003: Y += [yk, yk + .0006, yk + .0020, yk + .0026]; Z += [0, .0011, .0011, 0]; yk += .00355
    Y += [yb]; Z += [0]; V, F = [], []
    for x in (xa + .004, xb - .004): V += [(x, y, zg(y) + z) for y, z in zip(Y, Z)]
    k = len(Y); F = [(i, i + 1, k + i + 1, k + i) for i in range(k - 1)]; m = len(V); V += [(x, y, zg(y) - .003) for x in (xa + .004, xb - .004) for y in (Y[0], Y[-1])]; F += [tuple(range(k))[::-1] + (m, m + 1), tuple(range(k, 2 * k)) + (m + 3, m + 2), (m, m + 2, m + 3, m + 1), (0, k, m + 2, m), (k - 1, m + 1, m + 3, 2 * k - 1)]; o.append(ob('karby', V, F, PLAS, kat=20))
    rm = zaokr([(xa, yb + .0005), (xa, ya), (xb, ya), (xb, yb + .0005)], [0, .009, .009, 0], 6); wn = zaokr([(xa + .0042, yb + .0005), (xa + .0042, ya + .0046), (xb - .0042, ya + .0046), (xb - .0042, yb + .0005)], [0, .006, .006, 0], 6); k = len(rm); V = [(*p, zg(p[1]) + d + e) for q, d in ((rm, 0), (wn, 0), (wn, -.004), (rm, -.0085)) for p in q for e in ((.0006 if d == 0 else 0),)]; F = [(i * k + j, i * k + j + 1, (i + 1) % 4 * k + j + 1, (i + 1) % 4 * k + j) for i in range(4) for j in range(k - 1)] + [(0, k, 2 * k, 3 * k), (k - 1, 4 * k - 1, 3 * k - 1, 2 * k - 1)]; o.append(ob('ramka_ped', V, F, PLAS, .0010, 3, kat=30))
    for x in (xa, xb - .0042): o.append(wycisk('bok_ped', [(ya + .008, zg(ya) - .0085), (yb - .02, zg(yb) + .002), (.3340, zg(.334) + .0006), (.3440, .0800), (.3440, .0665), (.3330, .0655), (.27, .0835)], x, .0042, PLAS, .0010))
    o.append(pudlo('most_ped', (.2085, yb - .002, zg(yb) - .0045), (.2290, .3460, zg(yb) - .0005), PLAS, .001)); o.append(pudlo('listwa_ped', (xa + .003, yb - .003, zg(yb) - .0050), (xb - .003, yb + .0012, zg(yb) + .0002), PLAS, .0006))
    # skrzydełko po wewnętrznej stronie stopki
    pz = lambda x, y: .1000 - .70 * (x - .16) - .12 * (y - .24); P = zaokr([(.1725, .2205), (.1500, .2205), (.1435, .2390), (.1430, .2700), (.1555, .3030), (.1720, .3105), (.1880, .3000), (.1880, .2620), (.1735, .2540), (.1735, .2300)], [.003, .004, .004, .006, .004, .004, .001, .001, .006, .004], 4); k = len(P); nn = np.array([.70, .12, 1]); nn /= np.linalg.norm(nn); G = [np.array([p[0], p[1], pz(*p)]) for p in P]; q = ob('skrzydelko', [g - nn * .0045 for g in G] + G, [tuple(range(k))[::-1], tuple(range(k, 2 * k))] + [(j, (j + 1) % k, k + (j + 1) % k, k + j) for j in range(k)], PLAS, .0012, 3, kat=30); h = np.array([.1640, .2885, pz(.1640, .2885)]); wytnij(q, walec('c', h - nn * .02, h + nn * .02, .0072, PLAS, 0, 28)); o.append(q)
    o.append(tocz('kolnierz_sk', h - nn * .0002, nn, [(-.003, .0072), (.0003, .0074), (.0008, .0082), (.0006, .0096), (-.0004, .0102)], PLAS, 32)); g = lambda x, y, d=.0006: np.array([x, y, pz(x, y)]) + nn * d; o.append(rura('zebro_sk', [g(.1585, .2300, .0002), g(.1590, .245, .0002), g(.1605, .262, .0002)], .0011, PLAS, seg=10)); o.append(rura('rant_sk', [g(.1705, .2265, 0), g(.1600, .2265, 0), g(.1500, .2275, 0)], .0015, PLAS, seg=10)); o.append(rura('zebro_sk2', [g(.1580, .2690, 0), g(.1590, .2760, 0)], .0022, PLAS, seg=12))
    # klamra z żółtego cynku na końcu drążka
    x0, x1, y0, y1 = .1572, .1826, .3325, .3580; o += [pudlo('klamra_g', (x0, y0, .0932), (x1, y1, .0960), ZOLT, .0010), pudlo('klamra_d', (x0, y0, .0695), (x1, y1, .0722), ZOLT, .0010), pudlo('klamra_b', (x1 - .0028, y0, .0700), (x1, y1, .0955), ZOLT, .0010), pudlo('klamra_t', (x0 + .001, y0, .0700), (x1, y0 + .0026, .0955), ZOLT, .0010), sruba('sruba_kl', (.1700, .3455, .0959), r=.0066, h=.0055, podk=.0070, m=ZOLT), sruba('nakretka_kl', (.1700, .3455, .0697), (0, 0, -1), .0062, .0050, ZOLT, .0068, .4), walec('trzpien_kl', (.1700, .3455, .0660), (.1700, .3455, .0590), .0036, ZOLT)]
    return o
for o in pedal(): lustro(o)
# ---------------------------------------------------------------- dziób przedniej narty: blaszka, nity, sznurek
def dziob():
    y = np.linspace(.676, .7335, 24); V, F = [], []
    for i, q in enumerate(y):
        p, t, n = na_przedniej(q, -.0002); u = i / 23; w = min(.0235, .0165 + .02 * min(u * 6, 1) * .35, .0235 - max(0, (q - .718)) * .45); w -= .004 * max(0, 1 - i / 2.) ; V += [p + n * h + np.array([s * w, 0, 0]) for s, h in ((-1, 0), (-1, .0026), (1, .0026), (1, 0))]
        if i: k = 4 * (i - 1); F += [(k + j, k + (j + 1) % 4, k + 4 + (j + 1) % 4, k + 4 + j) for j in range(4)]
    ob('blaszka', V, F + [(0, 1, 2, 3), (92, 93, 94, 95)], CZAR, .0008, 3)
    for s in (-1, 1): p, t, n = na_przedniej(.6875, .0022); tocz(f'nit_{s}', p + np.array([s * .0150, 0, 0]), n, [(0, .0062), (.0006, .0061), (.0016, .0050), (.0024, .0032), (.0027, 0)], CYNK, 28)
dziob()
def sznurek():
    def ziemia(u, v, z=.0042): c, ps, th, ro, f = KAM['a']; d = np.array([math.cos(th) * math.cos(ps), math.cos(th) * math.sin(ps), -math.sin(th)]); r = np.array([d[1], -d[0], 0]); r /= np.linalg.norm(r); g = np.cross(r, d); r, g = math.cos(ro) * r + math.sin(ro) * g, math.cos(ro) * g - math.sin(ro) * r; k = d + r * (u - 1000) / f - g * (v - 750) / f; return np.array(c) + k * (z - c[2]) / k[2]
    p, t, n = na_przedniej(.7270); w = p + n * .012; r = .0040
    A_ = [w + (.004, -.004, .004), ziemia(1780, 1097, .108), ziemia(1735, 1113, .092), ziemia(1690, 1147, .064), ziemia(1650, 1188, .036), ziemia(1600, 1235, .014), ziemia(1540, 1274, .0110), ziemia(1470, 1296), ziemia(1400, 1303), ziemia(1335, 1292), ziemia(1292, 1264), ziemia(1288, 1238), ziemia(1330, 1222), ziemia(1400, 1231), ziemia(1470, 1253), ziemia(1550, 1281, .0042), ziemia(1620, 1296), ziemia(1690, 1293), ziemia(1742, 1264, .012), ziemia(1776, 1222, .034), p - n * .030 + (.004, -.010, -.004), p - n * .016 + (.001, -.002, 0), p - n * .002, p + n * .010]
    rura('sznurek', A_, r, LINA, .0025, 20, uv=True, kat=180); wz = [w + 1.0 * np.array([(.0125 + .0055 * math.cos(3 * u)) * math.cos(2 * u), (.0125 + .0055 * math.cos(3 * u)) * math.sin(2 * u) * .8, .0065 * math.sin(3 * u) + .0035]) for u in np.linspace(0, 2 * math.pi, 40)]; rura('wezel', wz, r * .98, LINA, .0018, 20, uv=True, kat=180)
    rura('petla', [p + n * .012 + (.001, .003, 0), p + n * .009 + t * .012, p + t * .0215 + n * .000, p + t * .0195 - n * .0165, p + t * .004 - n * .0205, p - n * .015], r, LINA, .002, 20, uv=True, kat=180); og = [w + (.004, .004, .008), w + (.002, .018, .013), w + (-.002, .030, .010), w + (-.004, .038, .009)]; rura('ogonek', og, lambda s, L: r * (1 + .15 * max(0, (s - L + .006) / .006)), LINA, .002, 20, uv=True, kat=180)
    g = np.random.default_rng(2); e = og[-1]; d = (og[-1] - og[-2]); d /= np.linalg.norm(d)
    for i in range(60): a = g.normal(0, .0022, 3); rura('strzep', [e - d * .002 + a, e + d * g.uniform(.001, .004) + a * 1.2, e + d * g.uniform(.004, .0075) + a * 1.6 + g.normal(0, .0008, 3)], .00022, LINA, .001, 5, uv=True, kat=180)
sznurek()
# scalenie drobnych elementów wg nazw, żeby plik był przejrzysty
for n in ('scieg', 'strzep', 'znak'):
    L = [o for o in bpy.data.objects if o.name.split('.')[0] == n]; bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in L]; bpy.context.view_layer.objects.active = L[0]; bpy.ops.object.join()
kom = [o for o in bpy.data.objects if o.type == 'MESH']; print('elementy', len(kom), 'wierzcholki', sum(len(o.data.vertices) for o in kom))
# ---------------------------------------------------------------- zdjęcia
S.render.engine = 'CYCLES'; cp = bpy.context.preferences.addons['cycles'].preferences; cp.compute_device_type = 'OPTIX'; cp.get_devices(); [setattr(d, 'use', d.type != 'CPU') for d in cp.devices]; S.cycles.device = 'GPU'; S.cycles.samples = 64 if POD else 160 if 'szybko' in ARG else 384; S.cycles.use_denoising = True; S.render.resolution_x, S.render.resolution_y = (1000, 750) if POD else (2000, 1500); S.render.image_settings.file_format = 'PNG'; S.cycles.max_bounces = 8
kam = bpy.data.objects.new('kamera', bpy.data.cameras.new('kamera')); S.collection.objects.link(kam); S.camera = kam; kam.data.sensor_width = 36; TYM = []
def patrz(o, z, do): o.location = z; o.rotation_euler = (Vector(do) - Vector(z)).to_track_quat('-Z', 'Y').to_euler()
def swiatlo(n, z, do, moc, roz, kol=(1, 1, 1), typ='AREA'): l = bpy.data.lights.new(n, typ); l.energy = moc; l.color = kol; (setattr(l, 'size', roz) if typ == 'AREA' else setattr(l, 'shadow_soft_size', roz)); o = bpy.data.objects.new(n, l); S.collection.objects.link(o); patrz(o, z, do); TYM.append(o); return o
def tlo(kol, moc): w = bpy.data.worlds.new('w'); w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (*kol, 1); w.node_tree.nodes['Background'].inputs[1].default_value = moc; S.world = w
def studio():
    tlo((1, 1, 1), .60); S.view_settings.view_transform = 'Khronos PBR Neutral'; S.view_settings.look = 'None'; S.view_settings.exposure = .30; kam.data.dof.use_dof = False
    p = ob('podloga', [(-9, -9, 0), (9, -9, 0), (9, 9, 0), (-9, 9, 0)], [(0, 1, 2, 3)], mat('biale', (.93, .93, .93), .8, Specular_IOR_Level=.1)); p.parent = None; p.is_shadow_catcher = True; S.render.film_transparent = True; TYM.append(p); swiatlo('gl', (-.9, .15, 2.0), (0, .1, .1), 34, 1.7); swiatlo('bok', (2.6, .3, 1.3), (0, .1, .15), 14, 1.2); swiatlo('kontra', (-1.8, -1.2, 1.2), (0, 0, .2), 9, .7)
def zdjecie(k):
    studio(); c, ps, th, ro, f = KAM[k]; d = Vector((math.cos(th) * math.cos(ps), math.cos(th) * math.sin(ps), -math.sin(th))); r = Vector((d.y, -d.x, 0)).normalized(); u = r.cross(d); r, u = r * math.cos(ro) + u * math.sin(ro), u * math.cos(ro) - r * math.sin(ro); kam.matrix_world = Matrix(((r.x, u.x, -d.x, c[0]), (r.y, u.y, -d.y, c[1]), (r.z, u.z, -d.z, c[2]), (0, 0, 0, 1))); kam.data.lens = f * 36 / 2000
def widok(z, do, og): studio(); kam.data.lens = og; patrz(kam, z, do)
def na_bialym(p):                                                # podkład bieli pod przezroczyste tło
    i = bpy.data.images.load(p); a = np.empty(len(i.pixels), np.float32); i.pixels.foreach_get(a); a = a.reshape(-1, 4); a[:, :3] = a[:, :3] * a[:, 3:] + 1 - a[:, 3:]; a[:, 3] = 1; i.pixels.foreach_set(a.ravel()); i.file_format = 'PNG'; i.save(); bpy.data.images.remove(i)
def noc():
    S.render.film_transparent = False
    tlo((.045, .035, .045), .5); S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'; S.view_settings.exposure = 1.0; n = 420 if POD else 900; g = np.linspace(-1, 1, n); q = np.sign(g) * np.abs(g) ** 1.6 * 4.5; X, Y = np.meshgrid(q, q + .1); r = np.random.default_rng(5); Z = np.zeros_like(X)
    for i in range(34): k = 1.9 * 1.17 ** i; a = r.uniform(0, 6.28); Z += .022 / k ** 1.05 * 2.0 * np.sin(k * (X * math.cos(a) + Y * math.sin(a)) + r.uniform(0, 6.28))
    Z *= np.clip(np.hypot(X, Y - .15) / .9, .25, 1); po = lambda a, b, x: np.clip((x - a) / (b - a), 0, 1)                      # koleiny pod nartami i za nimi
    for x0, w, y1 in ((-XN, SZ, .29), (XN, SZ, .29), (0, .0725, .57)): sl = po(w / 2 + .010, w / 2 - .002, np.abs(X - x0)) * po(y1 + .03, y1 - .03, Y); Z = Z * (1 - sl) + (.011) * sl * 1. + .012 * np.exp(-((np.abs(X - x0) - w / 2 - .016) / .010) ** 2) * po(y1 + .04, y1 - .04, Y)
    Z -= .012; o = ob('snieg', np.c_[X.ravel(), Y.ravel(), Z.ravel()], [(i * n + j, i * n + j + 1, i * n + n + j + 1, i * n + n + j) for i in range(n - 1) for j in range(n - 1)], mat('snieg', (.86, .88, .92), .62, Subsurface_Weight=.5, Subsurface_Radius=(.012, .014, .018), Subsurface_Scale=1.), kat=180); o.parent = None; TYM.append(o); M = o.data.materials[0]; w = W(M); w.wyp((w.szum(120, 5), .003, .8)); T = w.T
    vo = w.n('TexVoronoi'); vo.inputs['Scale'].default_value = 1500; w.l(w.poz, vo.inputs[0]); nn = w.n('VectorMath', operation='MULTIPLY_ADD'); nn.inputs[1].default_value = (1.6, 1.6, .2); nn.inputs[2].default_value = (-.8, -.8, .8); w.l(vo.outputs['Color'], nn.inputs[0]); nz = w.n('VectorMath', operation='NORMALIZE'); w.l(nn.outputs[0], nz.inputs[0]); gb = w.n('BsdfGlossy'); gb.inputs['Roughness'].default_value = .12; w.l(nz.outputs[0], gb.inputs['Normal']); mx = w.n('MixShader'); mx.inputs[0].default_value = .06; w.l(w.b.outputs[0], mx.inputs[1]); w.l(gb.outputs[0], mx.inputs[2]); w.l(mx.outputs[0], T.nodes['Material Output'].inputs[0])
    swiatlo('lampa', (-1.6, 2.9, 3.2), (0, 0, 0), 260, .10, (1, .62, .30), 'POINT'); swiatlo('druga', (3.2, 1.2, 2.6), (0, 0, 0), 120, .1, (1, .66, .36), 'POINT'); swiatlo('niebo', (0, -1.5, 3), (0, 0, 0), 14, 3, (.72, .70, .9)); z, c = Vector((1.35, 1.62, .62)), Vector((0, .13, .19)); kam.data.lens = 52; patrz(kam, z, c); kam.data.dof.use_dof = True; kam.data.dof.focus_distance = (z - c).length - .12; kam.data.dof.aperture_fstop = 3.2
SC = dict(a=(lambda: zdjecie('a'), '01_z_przodu'), b=(lambda: zdjecie('b'), '02_z_tylu'), noc=(noc, '03_noc_na_sniegu'), bok=(lambda: widok((3.4, .17, .34), (0, .17, .215), 88), '04_bok'), przod=(lambda: widok((.0, 3.6, .75), (0, .1, .20), 110), '05_przod')); pierw = True
for a in WID:
    if a not in CO: continue
    for o in TYM: bpy.data.objects.remove(o)
    TYM.clear(); SC[a][0]()
    if pierw: bpy.ops.wm.save_as_mainfile(filepath=os.path.join(TU, 'nartosanki.blend'), compress=True); pierw = False
    S.render.filepath = os.path.join(TU, 'rendery', ('podglad_' if POD else '') + SC[a][1] + '.png'); bpy.ops.render.render(write_still=True); S.render.film_transparent and na_bialym(S.render.filepath); print('zapisano', SC[a][1])
