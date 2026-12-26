# -*- coding: utf-8 -*-
"""
Stare drewniane sanie - model budowany w całości skryptem (Blender 5.x, tryb batch).

    blender -b --factory-startup --python buduj_sanie.py -- [--render] [--podglad] [--kamera NAZWA] [--out KATALOG]

Wymiary pochodzą z dopasowania 4 zdjęć (fotogrametria na punktach charakterystycznych),
przyjęto długość całkowitą listew ok. 1,12 m.

Układ roboczy skryptu (milimetry):
    x - wzdłuż sań, 0 = środkowa poprzeczka, minus = przód
    y - w poprzek, minus = bok bliższy kamerze na zdjęciach
    z - w górę, 0 = wierzch listew siedziska, GROUND = podłoże
"""
import bpy, bmesh, sys, os, math, json, random, argparse
import numpy as np
from mathutils import Vector, Matrix, noise

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--render", action="store_true", help="wyrenderuj wszystkie kamery")
ap.add_argument("--podglad", action="store_true", help="szybki render: mała rozdzielczość, mało próbek")
ap.add_argument("--kamera", default="", help="renderuj tylko kamery, których nazwa zawiera ten tekst")
ap.add_argument("--dopasowanie", default="", help="cams.json - dodaj kamery odtworzone ze zdjęć (kontrola)")
ap.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
args = ap.parse_args(argv)

random.seed(7)
RNG = np.random.default_rng(7)
GROUND = -268.0
OFF = np.array([165.0, 0.0, -GROUND])           # środek sań w x=0, podłoże w z=0


def W(p):
    """mm robocze -> metry sceny"""
    return (np.asarray(p, float) + OFF) * 0.001


# ------------------------------------------------------------------ scena
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"
scene.unit_settings.length_unit = "CENTIMETERS"

COL = bpy.data.collections.new("Sanie"); scene.collection.children.link(COL)
SET = bpy.data.collections.new("Studio"); scene.collection.children.link(SET)
SUB = {}
for n in ("Listwy", "Konstrukcja", "Okucia", "Lina"):
    SUB[n] = bpy.data.collections.new(n); COL.children.link(SUB[n])
ROOT = bpy.data.objects.new("Sanie", None); ROOT.empty_display_size = 0.2
COL.objects.link(ROOT)


# ------------------------------------------------------------------ materiały
class NT:
    """Skrót do budowania drzew węzłów."""
    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        try: self.mat.use_nodes = True
        except Exception: pass
        self.t = self.mat.node_tree; self.t.nodes.clear()
        self.x = 0

    def n(self, typ, ins=None, **props):
        nd = self.t.nodes.new(typ); self.x += 40; nd.location = (self.x, -self.x % 700)
        for k, v in props.items(): setattr(nd, k, v)
        for k, v in (ins or {}).items():
            s = nd.inputs[k]
            if isinstance(v, bpy.types.NodeSocket): self.t.links.new(v, s)
            else: s.default_value = v
        return nd

    def math(self, op, a, b=0.0, clamp=False):
        return self.n("ShaderNodeMath", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def noise(self, vec, scale, detail=4.0, rough=0.55, dist=0.0):
        return self.n("ShaderNodeTexNoise", {"Vector": vec, "Scale": scale, "Detail": detail,
                                             "Roughness": rough, "Distortion": dist}).outputs[0]

    def scale(self, vec, s):
        return self.n("ShaderNodeVectorMath", {0: vec, 1: s}, operation="MULTIPLY").outputs[0]

    def ramp(self, f, lo, hi, a=0.0, b=1.0):
        return self.n("ShaderNodeMapRange", {0: f, 1: lo, 2: hi, 3: a, 4: b},
                      interpolation_type="SMOOTHSTEP").outputs[0]

    def mix(self, f, a, b, blend="MIX"):
        nd = self.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): self.t.links.new(v, nd.inputs[i])
            else: nd.inputs[i].default_value = v if i == 0 else (*v, 1.0)
        return nd.outputs[2]

    def out(self, **ins):
        bump = ins.pop("bump", None)
        p = self.n("ShaderNodeBsdfPrincipled", {k.replace("_", " "): v for k, v in ins.items()})
        if bump:
            h, dist, strength = bump
            b = self.n("ShaderNodeBump", {"Height": h, "Distance": dist, "Strength": strength})
            self.t.links.new(b.outputs[0], p.inputs["Normal"])
        o = self.n("ShaderNodeOutputMaterial")
        self.t.links.new(p.outputs[0], o.inputs[0])
        return self.mat


def srgb(r, g, b):
    f = lambda c: (c / 255 / 12.92) if c / 255 <= 0.04045 else ((c / 255 + 0.055) / 1.055) ** 2.4
    return (f(r), f(g), f(b))


def wood(name, varnish=0.5, dark=0.0, dark_top=0.0, red=0.0, crack=False):
    """Buk ze starym, przetartym lakierem bursztynowym.
    varnish - ile lakieru ocalało na wierzchu, dark - ogólne zabrudzenie,
    dark_top - dodatkowe ściemnienie górnych płaszczyzn, red - czerwonawy ton."""
    m = NT(name)
    u1 = m.n("ShaderNodeUVMap", uv_map="UVMap").outputs[0]
    u2 = m.n("ShaderNodeUVMap", uv_map="UVPrzekroj").outputs[0]
    a = m.n("ShaderNodeSeparateXYZ", {0: u1}); b = m.n("ShaderNodeSeparateXYZ", {0: u2})
    rnd = m.n("ShaderNodeObjectInfo").outputs["Random"]
    along = m.math("ADD", a.outputs[0], m.math("MULTIPLY", rnd, 37.0))
    # współrzędne słojów: s wzdłuż (m), przekrój (m) - słoje podążają za gięciem
    g = m.n("ShaderNodeCombineXYZ", {0: along, 1: a.outputs[1], 2: b.outputs[0]}).outputs[0]
    edge = b.outputs[1]
    mk = m.n("ShaderNodeSeparateColor", {0: m.n("ShaderNodeVertexColor", layer_name="maski").outputs[0]})
    stain, tip, raw = mk.outputs[0], mk.outputs[1], mk.outputs[2]
    top = m.ramp(m.n("ShaderNodeSeparateXYZ", {0: m.n("ShaderNodeNewGeometry").outputs["Normal"]}).outputs[2], 0.35, 0.8)

    grain = m.noise(m.scale(g, (11, 230, 230)), 1.0, 7, 0.68, 0.5)       # smugi słojów
    fine = m.noise(m.scale(g, (45, 900, 900)), 1.0, 3, 0.6)             # włókna
    mid = m.noise(m.scale(g, (75, 420, 420)), 1.0, 5, 0.7)              # drobne cętki
    fleck = m.noise(m.scale(g, (210, 1300, 1300)), 1.0, 1, 0.5)         # błyszcz bukowy - krótkie kreski
    fleck = m.ramp(fleck, 0.57, 0.66)
    blot = m.noise(m.scale(g, (13, 38, 38)), 1.0, 7, 0.70, 0.3)          # płaty lakieru
    big = m.noise(m.scale(g, (3.0, 9, 9)), 1.0, 3, 0.5)
    dirt = m.noise(m.scale(g, (14, 60, 60)), 1.0, 8, 0.72, 0.3)

    # surowe, spatynowane drewno
    bare = m.mix(m.ramp(grain, 0.34, 0.66), srgb(66, 44, 34), srgb(122, 91, 69))
    bare = m.mix(m.math("MULTIPLY", m.ramp(fine, 0.5, 0.7), 0.55), bare, srgb(62, 38, 25))
    bare = m.mix(m.math("MULTIPLY", fleck, 0.6), bare, srgb(50, 32, 24))
    # lakier
    var = m.mix(m.ramp(grain, 0.32, 0.68), srgb(143, 86, 30), srgb(206, 141, 52))
    var = m.mix(m.math("MULTIPLY", m.ramp(fine, 0.52, 0.72), 0.5), var, srgb(108, 60, 22))
    var = m.mix(m.math("MULTIPLY", fleck, 0.6), var, srgb(88, 46, 18))
    if red: var = m.mix(red, var, srgb(130, 54, 20))
    # maska: na bokach lakieru dużo więcej niż na przetartym wierzchu
    f = m.math("ADD", m.math("MULTIPLY", blot, 0.75), m.math("MULTIPLY", big, 0.55))
    f = m.math("ADD", f, m.math("ADD", m.math("MULTIPLY", m.math("SUBTRACT", fine, 0.5), 0.3), m.math("MULTIPLY", m.math("SUBTRACT", mid, 0.5), 0.75)))
    thr = m.ramp(top, 0, 1, 0.56, 0.90 - 0.42 * varnish)
    keep = m.ramp(m.math("SUBTRACT", f, thr), -0.05, 0.05)
    keep = m.math("MULTIPLY", keep, m.math("SUBTRACT", 1.0, m.math("MULTIPLY", m.math("MAXIMUM", tip, raw), 0.95)), True)
    col = m.mix(keep, bare, var)
    # świeższe drewno tam, gdzie odłupało
    col = m.mix(m.math("MULTIPLY", raw, 0.6), col, srgb(170, 118, 66))
    # wytarte krawędzie
    worn = m.math("MULTIPLY", edge, m.ramp(m.noise(m.scale(g, (30, 90, 90)), 1.0, 5, 0.65), 0.42, 0.62))
    col = m.mix(m.math("MULTIPLY", worn, 0.55), col, srgb(186, 134, 80))
    # brud w porach, zacieki przy śrubach, okopcone końce
    dm = m.math("ADD", m.math("MULTIPLY", dirt, 0.6), m.math("MULTIPLY", mid, 0.4))
    d = m.ramp(dm, 0.54 - 0.12 * dark, 0.66 - 0.10 * dark, 0.0, 0.66 + 0.28 * dark)
    col = m.mix(d, col, srgb(43, 27, 20))
    if dark: col = m.mix(dark * 0.62, col, srgb(40, 25, 19))
    if dark_top:
        dt = m.math("MULTIPLY", top, m.ramp(m.noise(m.scale(g, (6, 40, 40)), 1.0, 6, 0.65), 0.30, 0.56))
        col = m.mix(m.math("MULTIPLY", dt, dark_top), col, srgb(46, 34, 31))
    st = m.math("MULTIPLY", stain, m.ramp(m.noise(m.scale(g, (60, 260, 260)), 1.0, 4), 0.25, 0.55, 0.45, 1.0))
    col = m.mix(st, col, srgb(24, 15, 12))
    tp = m.math("MULTIPLY", tip, m.ramp(dirt, 0.25, 0.6, 0.72, 1.0))
    col = m.mix(tp, col, srgb(36, 25, 20))
    h = m.math("ADD", m.math("MULTIPLY", fine, 0.45), m.math("MULTIPLY", grain, 0.55))
    h = m.math("ADD", h, m.math("MULTIPLY", keep, 0.35))
    h = m.math("SUBTRACT", h, m.math("MULTIPLY", fleck, 0.3))
    if crack:   # długie pęknięcie wzdłuż włókien od okucia do tyłu
        wob = m.math("MULTIPLY", m.math("SUBTRACT", m.noise(m.scale(g, (22, 0, 0)), 1.0, 4), 0.5), 0.006)
        off = m.math("ABSOLUTE", m.math("SUBTRACT", m.math("ADD", a.outputs[1], wob), 0.003))
        width = m.ramp(a.outputs[0], 0.03, 0.19, 0.0011, 0.0)
        c = m.math("MULTIPLY", m.math("LESS_THAN", off, width), top)
        col = m.mix(m.math("MULTIPLY", c, 0.93), col, srgb(18, 11, 8))
        h = m.math("SUBTRACT", h, m.math("MULTIPLY", c, 1.5))
    rough = m.math("ADD", m.ramp(keep, 0, 1, 0.74, 0.44), m.math("MULTIPLY", d, 0.12))
    return m.out(Base_Color=col, Roughness=rough, Specular_IOR_Level=0.32,
                 Coat_Weight=m.math("MULTIPLY", keep, 0.10), Coat_Roughness=0.3, bump=(h, 0.0005, 0.75))


def objcoord(m):
    return m.n("ShaderNodeTexCoord").outputs["Object"]


def iron(name, base=(70, 60, 57), rust=0.5):
    m = NT(name); v = objcoord(m)
    a = m.noise(v, 90, 8, 0.7); b = m.noise(v, 420, 5, 0.65); c = m.noise(v, 28, 4, 0.6)
    col = m.mix(m.ramp(a, 0.35, 0.65), srgb(*[x * 0.55 for x in base]), srgb(*base))
    r = m.ramp(m.math("ADD", m.math("MULTIPLY", c, 0.6), m.math("MULTIPLY", a, 0.4)), 0.62 - 0.2 * rust, 0.74 - 0.14 * rust)
    col = m.mix(m.math("MULTIPLY", r, 0.8), col, srgb(88, 50, 32))
    pale = m.ramp(m.noise(v, 55, 9, 0.75), 0.58, 0.68)
    col = m.mix(m.math("MULTIPLY", pale, 0.45), col, srgb(160, 146, 138))
    return m.out(Base_Color=col, Metallic=m.ramp(r, 0, 1, 0.75, 0.15), Roughness=m.ramp(b, 0.3, 0.7, 0.42, 0.68),
                 bump=(m.math("ADD", a, b), 0.0005, 0.6))


def rope_mat(name, c1, c2):
    m = NT(name); v = objcoord(m)
    a = m.noise(v, 900, 4, 0.7); b = m.noise(v, 60, 6, 0.65)
    ao = m.n("ShaderNodeVertexColor", layer_name="maski").outputs[0]
    col = m.mix(m.ramp(b, 0.35, 0.68), srgb(*c1), srgb(*c2))
    col = m.mix(m.ramp(a, 0.55, 0.8, 0, 0.5), col, srgb(*[min(255, x * 1.45) for x in c2]))
    col = m.mix(0.85, col, ao, "MULTIPLY")
    return m.out(Base_Color=col, Roughness=0.95, Specular_IOR_Level=0.15, Sheen_Weight=0.35, Sheen_Roughness=0.6,
                 bump=(a, 0.0006, 0.8))


def paper_mat():
    m = NT("Papier pakowy"); v = objcoord(m)
    a = m.noise(v, 45, 6, 0.65); b = m.noise(v, 350, 5, 0.7)
    col = m.mix(m.ramp(a, 0.35, 0.66), srgb(98, 74, 48), srgb(176, 148, 108))
    col = m.mix(m.ramp(b, 0.55, 0.75, 0, 0.5), col, srgb(70, 50, 33))
    return m.out(Base_Color=col, Roughness=0.62, bump=(b, 0.0004, 0.4))


def simple(name, rgb, rough, metal=0.0):
    m = NT(name); v = objcoord(m)
    a = m.noise(v, 300, 5, 0.65)
    col = m.mix(m.ramp(a, 0.35, 0.7), srgb(*[x * 0.6 for x in rgb]), srgb(*rgb))
    return m.out(Base_Color=col, Roughness=rough, Metallic=metal)


M_SLAT = wood("Drewno - listwa", varnish=0.57)
M_SLAT_O = wood("Drewno - listwa skrajna", varnish=0.62, dark=0.06, crack=True)
M_RUN = wood("Drewno - płoza", varnish=0.75, dark=0.20, dark_top=0.9, red=0.18)
M_LEG = wood("Drewno - nóżka", varnish=0.7, dark=0.28, red=0.15)
M_BEAM = wood("Drewno - poprzeczka", varnish=0.3, dark=0.62, dark_top=0.5, red=0.5)
M_IRON = iron("Żelazo - okucie")
M_SCREW = iron("Żelazo - wkręt", (52, 42, 38), 0.65)
M_SCREW2 = iron("Wkręt krzyżakowy", (120, 114, 108), 0.2)
M_HOLE = simple("Ciemny otwór", (16, 11, 9), 0.95)
M_ROPE = rope_mat("Lina", (54, 38, 26), (104, 79, 56))
M_FRAY = rope_mat("Lina - wystrzępiony koniec", (104, 78, 52), (168, 134, 96))
M_PAPER = paper_mat()
M_WIRE = simple("Drut w otulinie", (186, 158, 104), 0.38)
M_WIRE_W = simple("Sznurek jasny", (222, 208, 176), 0.6)


# ------------------------------------------------------------------ geometria
def smooth_path(pts, step, sigma, dims=None):
    """Łamana -> gładka krzywa o równym kroku (filtr Gaussa, końce zachowane)."""
    p = np.asarray(pts, float)
    d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    n = max(int(d[-1] / step), 4) + 1
    s = np.linspace(0, d[-1], n)
    q = np.c_[[np.interp(s, d, p[:, k]) for k in range(p.shape[1])]].T
    if sigma > 0:
        k = int(3 * sigma / (d[-1] / (n - 1))) + 1
        head = 2 * q[0] - q[1:k + 1][::-1] if k < n else np.repeat(q[:1], k, 0)
        tail = 2 * q[-1] - q[-k - 1:-1][::-1] if k < n else np.repeat(q[-1:], k, 0)
        e = np.vstack([head, q, tail])
        g = np.exp(-0.5 * (np.arange(-k, k + 1) * (d[-1] / (n - 1)) / sigma) ** 2); g /= g.sum()
        q = np.c_[[np.convolve(e[:, j], g, "valid") for j in range(p.shape[1])]].T
    return q


def spline(pts, n=12):
    """Catmull-Rom przez punkty."""
    p = np.asarray(pts, float); e = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); o = []
    for i in range(len(p) - 1):
        a, b, c, d = e[i:i + 4]
        for t in np.linspace(0, 1, n, endpoint=False):
            o.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(o + [p[-1]])


def tangents(C):
    T = np.gradient(C, axis=0)
    return T / np.linalg.norm(T, axis=1, keepdims=True)


def make_obj(name, verts, faces, col, mats, smooth=True, angle=38.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): me.materials.append(m)
    me.validate(clean_customdata=False); me.update()
    ob = bpy.data.objects.new(name, me); SUB[col].objects.link(ob); ob.parent = ROOT
    if smooth:
        me.shade_smooth()
        if angle: me.set_sharp_from_angle(angle=math.radians(angle))
    return ob


def write_uv(ob, uv1, uv2, col):
    me = ob.data
    vi = np.empty(len(me.loops), int); me.loops.foreach_get("vertex_index", vi)
    for n, u in (("UVMap", uv1), ("UVPrzekroj", uv2)):
        l = me.uv_layers.new(name=n); l.data.foreach_set("uv", np.asarray(u, float)[vi].astype(np.float32).ravel())
    c = me.color_attributes.new("maski", "FLOAT_COLOR", "CORNER")
    c.data.foreach_set("color", np.c_[np.asarray(col, float), np.ones(len(col))][vi].astype(np.float32).ravel())


def profile(nw, nh, nc=4):
    """Punkty przekroju: (znak a, znak b, udział a, udział b, kąt, czy_naroże) - przeciwnie do zegara."""
    P = []
    for (sa, sb, a0) in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for i in range(nc + 1):
            t = math.radians(a0 + 90 * i / nc)
            P.append((sa, sb, math.cos(t), math.sin(t), None))
        # odcinek prosty do następnego naroża
        n = nh if (sa, sb) in ((1, -1), (-1, 1)) else nw
        for i in range(1, n): P.append((sa, sb, 0, 0, i / n))
    return P


def beam(name, C, w, h, r, mat, col, side=(0, 1, 0), nw=9, nh=6, end=(3.0, 3.0), chamf=(3.0, 3.0), wear=0.45,
         stains=(), tipdark=(0, 0), shape=None, cut=None, seed=0, raw=None):
    """Listwa o zaokrąglonym przekroju w x h przeciągnięta wzdłuż C (mm).
    end/chamf - długość i głębokość fazowania końców (przód, tył)."""
    C = np.asarray(C, float); T = tangents(C)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; L = s[-1]
    # zagęszczenie przy końcach, żeby faza była gładka
    ex = [L * 0 + end[0] * k for k in (0.12, 0.3, 0.55, 0.8, 1.0)] + [L - end[1] * k for k in (0.12, 0.3, 0.55, 0.8, 1.0)]
    s2 = np.unique(np.round(np.r_[s, ex], 3)); s2 = s2[np.r_[True, np.diff(s2) > 0.15]]
    C = np.c_[[np.interp(s2, s, C[:, k]) for k in range(3)]].T
    T = np.c_[[np.interp(s2, s, T[:, k]) for k in range(3)]].T; T /= np.linalg.norm(T, axis=1, keepdims=True)
    s = s2
    A = np.asarray(side, float) - (T @ np.asarray(side, float))[:, None] * T
    A /= np.linalg.norm(A, axis=1, keepdims=True)
    B = np.cross(T, A)                                    # "góra" przekroju
    P = profile(nw, nh); m = len(P)
    V, uv1, uv2, mask = [], [], [], []
    for i in range(len(s)):
        e0 = max(0, 1 - s[i] / end[0]); e1 = max(0, 1 - (L - s[i]) / end[1])
        inset = chamf[0] * (1 - math.sqrt(max(0, 1 - e0 ** 2))) + chamf[1] * (1 - math.sqrt(max(0, 1 - e1 ** 2)))
        hw, hh = w / 2 - inset, h / 2 - min(inset, 2.2)
        rr = min(r * (1 + 0.45 * noise.noise((s[i] * 0.02, seed * 3.1, 0))), hw * 0.9, hh * 0.9)
        # naroża
        co = {}
        for (sa, sb) in ((1, -1), (1, 1), (-1, 1), (-1, -1)): co[(sa, sb)] = (sa * (hw - rr), sb * (hh - rr))
        nxt = {(1, -1): (1, 1), (1, 1): (-1, 1), (-1, 1): (-1, -1), (-1, -1): (1, -1)}
        nrm = {(1, -1): (1, 0), (1, 1): (0, 1), (-1, 1): (-1, 0), (-1, -1): (0, -1)}
        for (sa, sb, ca, sn, f) in P:
            c0 = co[(sa, sb)]
            if f is None: a, b, na, nb, ed = c0[0] + rr * ca, c0[1] + rr * sn, ca, sn, 1.0
            else:
                c1 = co[nxt[(sa, sb)]]; na, nb = nrm[(sa, sb)]
                a = c0[0] * (1 - f) + c1[0] * f + rr * na; b = c0[1] * (1 - f) + c1[1] * f + rr * nb; ed = 0.0
            rawv = 0.0
            if shape: a, b, rawv = shape(s[i], a, b, hw, hh)
            q = (s[i] * 0.012, a * 0.05, b * 0.05 + seed * 7.7)
            dd = wear * noise.noise(q) + 0.25 * wear * noise.noise((s[i] * 0.09, a * 0.2, b * 0.2 + seed))
            if ed: dd -= wear * 2.2 * max(0, noise.noise((s[i] * 0.05, sa * 5 + seed, sb * 5)) - 0.18)   # wyszczerbione krawędzie
            p = C[i] + A[i] * (a + na * dd) + B[i] * (b + nb * dd)
            V.append(p); uv1.append((s[i] * 0.001, a * 0.001)); uv2.append((b * 0.001, ed))
            stv = 0.0
            for (sx, sa_, rad) in stains:
                if b > -hh * 0.2:
                    dx, dy = (s[i] - sx) / (rad * 1.9), (a - sa_) / rad
                    stv = max(stv, math.exp(-1.6 * (dx * dx + dy * dy)))
            tp = max(math.exp(-(s[i] / 4.5) ** 2) * tipdark[0], math.exp(-((L - s[i]) / 5.0) ** 2) * tipdark[1])
            mask.append((stv, tp, rawv))
    if cut is not None:                                   # ucięcie pierwszego przekroju płaszczyzną z=cut
        for j in range(m):
            t = (cut - V[j][2]) / T[0][2]; V[j] = V[j] + T[0] * t
    n = len(s); F = []
    for i in range(n - 1):
        for j in range(m):
            k = (j + 1) % m
            F.append((i * m + j, i * m + k, (i + 1) * m + k, (i + 1) * m + j))
    F.append(tuple(range(m))[::-1]); F.append(tuple(range((n - 1) * m, n * m)))
    # orientacja: przekrój jest CCW w (A,B) patrząc od -T, więc boki mogą wymagać odwrócenia
    ob = make_obj(name, [W(p) for p in V], F, col, mat)
    write_uv(ob, uv1, uv2, mask)
    bm = bmesh.new(); bm.from_mesh(ob.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(ob.data); bm.free()
    ob.data.set_sharp_from_angle(angle=math.radians(40))
    return ob, C, T, B, s


def tube(name, C, rad, mat, col, seg=10, prof=None, closed_ends=True, shade=None, angle=None, up=(0.13, 0.31, 0.94)):
    """Rura o promieniu rad(i) wzdłuż C z ramką równoległą; prof(i,theta)->mnożnik promienia."""
    C = np.asarray(C, float); T = tangents(C); n = len(C)
    N = np.zeros_like(C); a = np.cross(T[0], up); N[0] = a / np.linalg.norm(a)
    for i in range(1, n):
        v = N[i - 1] - (N[i - 1] @ T[i]) * T[i]; N[i] = v / np.linalg.norm(v)
    B = np.cross(T, N); rad = np.broadcast_to(np.asarray(rad, float), (n,))
    th = np.linspace(0, 2 * np.pi, seg, endpoint=False)
    mul = np.ones((n, seg)) if prof is None else prof(np.arange(n)[:, None], th[None, :])
    V = C[:, None, :] + (rad[:, None] * mul)[..., None] * (np.cos(th)[None, :, None] * N[:, None] + np.sin(th)[None, :, None] * B[:, None])
    F = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j)
         for i in range(n - 1) for j in range(seg)]
    if closed_ends: F += [tuple(range(seg))[::-1], tuple(range((n - 1) * seg, n * seg))]
    ob = make_obj(name, [W(p) for p in V.reshape(-1, 3)], F, col, mat, angle=angle)
    c = ob.data.color_attributes.new("maski", "FLOAT_COLOR", "POINT")
    val = np.ones(n * seg) if shade is None else shade(mul).ravel()
    c.data.foreach_set("color", np.c_[val, val, val, np.ones(n * seg)].astype(np.float32).ravel())
    return ob


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.join(); obs[0].name = name; obs[0].data.name = name
    return obs[0]


def lathe(prof, origin, axis, seg=28):
    """Bryła obrotowa: prof = [(r, h)...] wzdłuż axis. Zwraca (verts, faces)."""
    q = Vector((0, 0, 1)).rotation_difference(Vector(axis)); V, F = [], []
    for (r, h) in prof:
        for j in range(seg):
            t = 2 * math.pi * j / seg
            V.append(np.array(origin) + np.array(q @ Vector((r * math.cos(t), r * math.sin(t), h))))
    for i in range(len(prof) - 1):
        for j in range(seg):
            k = (j + 1) % seg; F.append((i * seg + j, i * seg + k, (i + 1) * seg + k, (i + 1) * seg + j))
    F += [tuple(range(seg))[::-1], tuple(range((len(prof) - 1) * seg, len(prof) * seg))]
    return V, F


def boolean(ob, cutters):
    """Odejmij listę obiektów i usuń je."""
    cut = join(cutters, "tmp_cut") if len(cutters) > 1 else cutters[0]
    md = ob.modifiers.new("wyciecia", "BOOLEAN"); md.operation = "DIFFERENCE"; md.solver = "EXACT"
    md.object = cut; md.use_self = True; md.material_mode = "TRANSFER"
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.modifier_apply(modifier=md.name)
    bpy.data.objects.remove(cut, do_unlink=True)


def screw(pos, nrm, r=4.3, rot=0.0, phillips=False, open_hole=False):
    """Zwraca (narzędzie wycinające, wkręt lub None); pos = punkt na powierzchni listwy."""
    pos = np.asarray(pos, float); nrm = np.asarray(nrm, float) / np.linalg.norm(nrm)
    if open_hole: prof = [(r * .62, -13), (r * .66, -1.6), (r * .95, 0.4), (r * 1.05, 3)]
    else: prof = [(r * .5, -6.0), (r * 1.0, -2.6), (r * 1.12, -0.6), (r * 1.25, 3)]
    c = make_obj("tmp", *[f if k else [W(v) for v in f] for k, f in enumerate(lathe(prof, pos, nrm))], "Okucia", M_HOLE)
    if open_hole: return c, None
    head = make_obj("wkret", *[f if k else [W(v) for v in f] for k, f in enumerate(
        lathe([(r * .5, -5.5), (r * .97, -2.7), (r * .97, -1.9), (r * .85, -1.65), (r * .3, -1.55)], pos, nrm))], "Okucia", M_SCREW)
    boolean(head, slot_cutters(pos, nrm, r, rot, -1.55, 0.9, False))
    return c, head


def slot_cutters(pos, nrm, r, rot, h, depth, phillips):
    q = Vector((0, 0, 1)).rotation_difference(Vector(nrm)); out = []
    for k in range(2 if phillips else 1):
        a = rot + k * math.pi / 2; L, w = (r * .55, r * .13) if phillips else (r * 1.3, r * .13)
        V = [np.array(pos) + np.array(q @ Vector((x * math.cos(a) - y * math.sin(a), x * math.sin(a) + y * math.cos(a), z)))
             for z in (h - depth, h + 3) for (x, y) in ((-L, -w), (L, -w), (L, w), (-L, w))]
        F = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
        out.append(make_obj("tmp", [W(v) for v in V], F, "Okucia", M_HOLE, smooth=False))
    return out


# ------------------------------------------------------------------ wymiary (mm) ze zdjęć
X_MID, X_REAR, X_END, X_BAR = 0.0, 295.0, 406.0, -686.0
W_SLAT, T_SLAT = 37.0, 21.0
Y_BEAM = [-209, -123, -39, 37, 123, 209]                 # osie listew na poprzeczkach
Y_FRONT = [-181, -112, -24, 42, 113, 200]                # osie listew z przodu
X_TIP = [-723, -735, -752, -756, -734, -723]
Z_IN = [(-770, -15), (-752, -16.5), (-684, -21.5), (-614, -26), (-541, -30.5), (-454, -28), (-385, -18.5), (-317, -9),
        (-228, -2.2), (-118, 0), (0, 0), (420, 0)]       # wygięcie listew środkowych (wierzch)

Z_IN4 = [(-780, -14), (-726, -21), (-656, -31), (-578, -39.5), (-499, -43), (-420, -38), (-341, -25), (-263, -13), (-187, -5),
         (-77, -.5), (0, 0), (420, 0)]                    # listwa 5 jest wygięta mocniej i dalej do tyłu

# ------------------------------------------------------------------ listwy
for i in range(6):
    outer = i in (0, 5)
    x1 = X_END + [5, -2, 1, -3, 0, -2][i]
    xs = np.arange(X_TIP[i], x1 + .1, 3.0); xs[-1] = x1
    zt = np.zeros_like(xs)
    if not outer:
        zz = np.interp(np.arange(-900, 500, 2.0), *zip(*([(-900, -8)] + (Z_IN4 if i == 4 else Z_IN))))
        k = np.exp(-0.5 * (np.arange(-60, 61, 2.0) / 22) ** 2); zz = np.convolve(zz, k / k.sum(), "same")
        zt = np.interp(xs, np.arange(-900, 500, 2.0), zz)
        if i == 3: zt += 27 * np.clip((-430 - xs) / 330, 0, 1) ** 1.5      # poluzowana listwa odstaje z przodu
        zt[xs > 300] = 0
    ys = np.where(xs < 0, np.interp(xs, [-684, 0], [Y_FRONT[i], Y_BEAM[i]]), Y_BEAM[i])
    if (xs < -684).any(): ys[xs < -684] = Y_FRONT[i] + (xs[xs < -684] + 684) * (Y_BEAM[i] - Y_FRONT[i]) / 684
    ys = np.convolve(np.pad(ys, 20, mode="reflect", reflect_type="odd"), np.ones(41) / 41, "valid")
    C = np.c_[xs, ys, zt - T_SLAT / 2]
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]
    sx = lambda x: float(np.interp(x, xs, s))

    holes = [(X_MID, 0, False), (X_REAR, 0, False)]
    if not outer: holes.append((X_BAR + random.uniform(-3, 3), 0, False))
    if i == 0: holes += [(79, 1.5, True), (149, -1, False)]
    if i == 5: holes += [(86, 1, False)]
    holes = [(x + random.uniform(-2, 2), a + random.uniform(-2, 2), o) for x, a, o in holes]
    st = [(sx(x), a, random.uniform(6.5, 9.5)) for x, a, o in holes]
    if i == 1: st += [(sx(-703), 8, 5), (sx(-707), -4, 5), (sx(-705), 2, 4)]
    if i == 4: st += [(sx(-47), -2, 13), (sx(-40), -7, 8)]                 # duży sęk
    if i == 2: st += [(sx(-150), 4, 5)]
    if i == 5: st += [(sx(-560), 0, 9)]

    shape = None
    if i == 4:                                            # odłupana drzazga na bliższej krawędzi
        s0, s1 = sx(-240), sx(-52)

        def shape(sv, a, b, hw, hh, s0=s0, s1=s1):
            if s0 < sv < s1:
                f = (sv - s0) / (s1 - s0)
                d = 9.5 * min(1, (sv - s0) / 5.0) * (1 - f) ** 0.8 * (0.85 + 0.3 * noise.noise((sv * .06, 3, 1)))
                lim = -hw + d * (0.75 + 0.25 * (b / hh))
                if a < lim: return lim, b, min(1, d / 4)
            return a, b, 0.0

    ob, C2, T2, B2, s2 = beam(f"Listwa_{i + 1}", C, W_SLAT + (1.5 if outer else random.uniform(-.8, .8)), T_SLAT, 2.6,
                              M_SLAT_O if outer else M_SLAT, "Listwy",
                              end=((3, 9) if outer else (11, 9)), chamf=((2.5, 5) if outer else (8, 5)),
                              tipdark=(0.5 if outer else 1.0, 0.65), stains=st, shape=shape, seed=i + 1)
    cut, heads = [], []
    for (x, a, o) in holes:
        z = float(np.interp(x, xs, zt)); y = float(np.interp(x, xs, ys))
        dz = float(np.interp(x + 4, xs, zt) - np.interp(x - 4, xs, zt)) / 8
        c, hd = screw((x, y + a, z), (-dz, 0, 1), r=4.6 if o else random.uniform(3.7, 4.4), rot=random.uniform(0, 3), open_hole=o)
        cut.append(c); heads += [hd] if hd else []
    if i == 3:                                            # otwór po gwoździu na skraju czoła
        c, _ = screw((X_TIP[3] + 11, float(np.interp(X_TIP[3] + 11, xs, ys)) - 13, zt[4]), (0, 0, 1), r=4.2, open_hole=True)
        cut.append(c)
    boolean(ob, cut)
    join(heads, f"Wkrety_listwa_{i + 1}")

# ------------------------------------------------------------------ poprzeczki, nóżki, płozy
for nm, x0 in (("srodek", X_MID), ("tyl", X_REAR)):
    beam(f"Poprzeczka_{nm}", np.c_[np.full(97, x0 + 1), np.linspace(-238, 238, 97), np.full(97, -T_SLAT - 14.8)],
         34, 29, 2.4, M_BEAM, "Konstrukcja", side=(1, 0, 0), wear=0.7, seed=11 + x0, stains=[(80, 0, 11), (396, 0, 11)], tipdark=(.15, .15), end=(3, 3), chamf=(2.5, 2.5))

RUN_B = [(-739, -24), (-715, -71), (-670, -124), (-605, -168), (-535, -203), (-435, -228), (-300, -245), (-127, -256),
         (14, -262), (120, -265), (228, -266), (409, -266)]                # spód płozy
H_RUN, W_RUN = 33.0, 34.0
rb = smooth_path([(-772, 40)] + RUN_B + [(520, -266)], 4.0, 26.0)
t2 = np.gradient(rb, axis=0); t2 /= np.linalg.norm(t2, axis=1, keepdims=True)
n2 = np.c_[-t2[:, 1], t2[:, 0]]                                             # normalna "do góry/do tyłu"
yrun = lambda x: np.interp(x, [-740, 0], [172, 162])


def runner_line(off, zcut=None, xmax=409):
    q = rb + n2 * off
    k = q[:, 0] <= xmax
    if zcut is not None: k &= ~((q[:, 1] > zcut) & (q[:, 0] < -500))
    return q[k]


for nm, sg in (("L", -1), ("P", 1)):
    q = runner_line(H_RUN / 2 + 1.0, -23.0)
    C = np.c_[q[:, 0], sg * yrun(q[:, 0]), q[:, 1]]
    beam(f"Ploza_{nm}", C, W_RUN, H_RUN, 3.2, M_RUN, "Konstrukcja", wear=0.6, seed=20 + sg, cut=-22.6,
         end=(0.5, 6), chamf=(0.3, 4), tipdark=(0.2, .5),
         stains=[(float(np.sum(np.linalg.norm(np.diff(C[C[:, 0] < x], axis=0), axis=1))), 0, 7) for x in (-90, -330)])
    # wkręty z wierzchu płozy
    # nóżki lekko pochylone do środka; czop wychodzi na wierzch poprzeczki
    for nn, x0 in (("srodek", X_MID), ("tyl", X_REAR)):
        zb = float(np.interp(x0, rb[:, 0], rb[:, 1])) + H_RUN - 3
        zz = np.linspace(zb, -T_SLAT - 28, 45); f = (zz - zz[0]) / (zz[-1] - zz[0])
        beam(f"Nozka_{nn}_{nm}", np.c_[x0 + 3.5 + f * 0, sg * (162.5 - 19 * f), zz], 29, 30, 2.2, M_LEG, "Konstrukcja",
             side=(1, 0, 0) if sg < 0 else (1, 0, 0), wear=0.6, seed=x0 + sg * 5, end=(1, 1), chamf=(.5, .5))
        zz = np.linspace(-T_SLAT - 12, -T_SLAT + 0.15, 9)
        beam(f"Czop_{nn}_{nm}", np.c_[np.full(9, x0 + 1), np.full(9, sg * 158.0), zz], 13, 27, 1.5, M_LEG, "Konstrukcja",
             side=(1, 0, 0), wear=0.3, seed=x0 + sg * 9, end=(1, 1), chamf=(.4, .8), tipdark=(0, .75))

# ------------------------------------------------------------------ okucia: stalowa taśma pod płozą zawinięta na listwę
for nm, sg, isl in (("L", -1, 0), ("P", 1, 5)):
    low = runner_line(0.2, None, 414)
    low = low[~((low[:, 0] < -600) & (low[:, 1] > -48))]
    curl = np.array([(-688, 1.0), (-710, 1.1), (-723, 1.2), (-733, -0.6), (-740, -6.5), (-742.5, -15), (-740.5, -25), (-735, -36)], float)
    tail = np.array([(414.5, -263.5), (417, -257), (415.5, -248), (412.5, -240)], float)
    pth = np.vstack([smooth_path(curl, 1.5, 2.5), low, smooth_path(tail, 1.5, 1.0)])
    # odetnij pierwszy odcinek dokładnie; wygładź łączenia
    pth = smooth_path(pth, 2.0, 3.0)
    ysl = Y_FRONT[isl] - sg * 1.0
    y = np.interp(pth[:, 0], [-740, -690, -600], [ysl, ysl, sg * yrun(-600)]) * 1.0
    y = np.where(pth[:, 0] > -600, sg * yrun(pth[:, 0]), y)
    ob, *_ = beam(f"Tasma_{nm}", np.c_[pth[:, 0], y, pth[:, 1]], 31, 1.9, 0.5, M_IRON, "Okucia", nw=10, nh=2, wear=0.35,
                  seed=40 + sg, end=(4, 4), chamf=(2, 3))
    # wkręt krzyżakowy z wypukłym łbem
    pos = np.array([-716, ysl + sg * 1.5, 1.8]); r = 6.2
    V, F = lathe([(r * .9, -1.0), (r, 0.1), (r * .97, .6), (r * .85, 1.35), (r * .6, 2.0), (r * .3, 2.3), (r * .08, 2.4)], pos, (0, 0, 1), 40)
    hd = make_obj(f"Wkret_okucia_{nm}", [W(v) for v in V], F, "Okucia", M_SCREW2)
    boolean(hd, slot_cutters(pos, (0, 0, 1), r, .5 + sg, 2.0, 1.6, True))
    # małe gwoździki z tyłu i na czole taśmy
    V, F = lathe([(2.6, -.6), (2.6, .5), (1.6, 1.1), (.3, 1.25)], (-697, ysl + sg * 9, 1.6), (0, 0, 1), 20)
    make_obj(f"Gwozdzik_{nm}", [W(v) for v in V], F, "Okucia", M_SCREW)

# ------------------------------------------------------------------ przedni drążek, zwinięta lina, papier, drut
XB, ZB, RB = X_BAR - 1, -58.0, 12.5
XR, ZR, RR = XB - 20.5, ZB - 7, 8.0
yy = np.linspace(-165, 185, 176)
C = np.c_[np.full_like(yy, XB), yy, np.full_like(yy, ZB) + 0.6 * np.sin(yy * .03)]
bar = tube("Drazek_przedni", C, RB, M_BEAM, "Konstrukcja", seg=36,
           prof=lambda i, t: 1 + 0.018 * np.sin(3 * t + i * .02) + 0.012 * np.sin(i * .13 + t))
me = bar.data; co = np.empty(len(me.vertices) * 3); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
me.color_attributes.remove(me.color_attributes["maski"])
write_uv(bar, np.c_[co[:, 1], co[:, 0]], np.c_[co[:, 2], np.zeros(len(co))], np.zeros((len(co), 3)))

R_ROPE = 5.6


def braid(n_strands=4, pitch=26.0, step=1.0, amp=.17):
    """Splot: dwie przeciwbieżne rodziny pasm przechodzących raz górą, raz dołem."""
    k = 2 * math.pi / pitch * step

    def f(i, t):
        a = np.sin(n_strands * (t + k * i)); b = np.sin(n_strands * (t - k * i))
        return 1 - amp + amp * (np.maximum(np.abs(a), np.abs(b)) ** 1.5) * 1.6 - 0.02
    return f


rope_shade = lambda mul: np.clip((mul - .80) / .28, 0, 1) * .75 + .25


def rope(name, pts, r=R_ROPE, sigma=5.0, step=1.0, mat=M_ROPE):
    C = smooth_path(pts, step, sigma)
    C = C + np.array([[noise.noise((k * .02, j * 9, 1)) * .8 for j in range(3)] for k in range(len(C))])
    return tube(name, C, [r * (1 + .06 * noise.noise((k * .015, 4, r))) for k in range(len(C))], mat, "Lina", seg=26,
                prof=braid(step=step), shade=rope_shade), C


yy = np.linspace(-142, 150, 80)
wob = lambda y, s: np.array([noise.noise((v * .02, s, 0)) for v in y])
rope("Lina_na_drazku", np.c_[XR + 1.5 * wob(yy, 1), yy, ZR + 2 * wob(yy, 5)], r=RR, sigma=4)


def paper(name, y0, y1, r0, seed, cx=XR, cz=ZR, flare=0.0):
    """Pomięty papier: rura o fasetowej, zagniecionej powierzchni i postrzępionych brzegach."""
    ys = np.arange(y0, y1, 1.6); seg = 72; n = len(ys); V = []
    for i, y in enumerate(ys):
        e = min(i, n - 1 - i) / n
        for j in range(seg):
            t = 2 * math.pi * j / seg; c, s = math.cos(t), math.sin(t)
            p = Vector((y * .055, c * 1.3, s * 1.3 + seed))
            d = noise.voronoi(p)[0]                       # grzbiety zagnieceń
            cr = (d[1] - d[0]) * -3.2 + 3.0 * noise.noise(p * 1.7) + 1.1 * noise.noise(p * 5)
            lip = flare * max(0, 1 - e * 9) * (1 + 1.4 * noise.noise((c * 2, s * 2, seed)))
            r = r0 + cr + lip + (0.05 * j if j < 20 else 0)
            r = max(r, r0 - 1.6)
            dy = (2.5 + 6 * noise.noise((c * 1.6, s * 1.6, seed + 3))) * (max(0, 1 - i / 7) - max(0, 1 - (n - 1 - i) / 7))
            V.append((cx + r * c, y - dy, cz + r * s * .95))
    F = [(i * seg + j, i * seg + (j + 1) % seg, (i + 1) * seg + (j + 1) % seg, (i + 1) * seg + j) for i in range(n - 1) for j in range(seg)]
    ob = make_obj(name, [W(v) for v in V], F, "Lina", M_PAPER, angle=28)
    md = ob.modifiers.new("grubosc", "SOLIDIFY"); md.thickness = 0.0003
    return ob


paper("Papier_1", -128, 2, 10.8, 2.0, flare=2.5)
paper("Papier_2", 122, 152, 13.0, 9.0, flare=7, cx=XR + 9, cz=ZR + 5)


def wire(name, y0, y1, turns, phase, r, mat, sgn=1, slack=0.6):
    """Drut owinięty wokół owalu obejmującego drążek i linę."""
    n = int(abs(turns) * 90) + 2; f = np.linspace(0, 1, n); t = phase + sgn * f * turns * 2 * math.pi
    cx, cz = (XB + XR) / 2, (ZB + ZR) / 2; a, b = 25.5, 15.0; tilt = math.atan2(ZB - ZR, XB - XR)
    ex = np.sign(np.cos(t)) * np.abs(np.cos(t)) ** .85 * a; ez = np.sign(np.sin(t)) * np.abs(np.sin(t)) ** .85 * b
    j = np.array([noise.noise((v * 1.3, phase, y0)) for v in t]); k = 1 + slack * .06 * j
    C = np.c_[cx + (ex * math.cos(tilt) - ez * math.sin(tilt)) * k, y0 + (y1 - y0) * f + 7 * slack * j,
              cz + (ex * math.sin(tilt) + ez * math.cos(tilt)) * k]
    return tube(name, smooth_path(C, 1.2, 1.5), r, mat, "Lina", seg=10)


join([wire("d1", 92, 58, 2, 1.0, .95, M_WIRE), wire("d2", 60, 30, 2.2, 2.0, .95, M_WIRE, -1), wire("d3", 6, -14, 3.1, .3, .95, M_WIRE),
      wire("d4", 34, 4, 1.2, 2.6, .95, M_WIRE)], "Drut_owijka")
join([wire("s1", -52, -88, 1.4, 1.9, .8, M_WIRE_W), wire("s2", -86, -48, 1.4, 1.2, .8, M_WIRE_W, 1), wire("s3", -98, -140, 2.2, .5, .8, M_WIRE_W)],
     "Sznurek_owijka")


# ------------------------------------------------------------------ lina do ciągnięcia
def loop_on_bar(y, turns, y_dir, start):
    """Pętla wokół drążka z liną."""
    n = int(40 * turns); t = start + np.linspace(0, 1, n) * turns * 2 * math.pi
    cx, cz = (XB + XR) / 2, (ZB + ZR) / 2; a, b = 31.0, 21.5
    return np.c_[cx - a * np.cos(t), y + y_dir * np.linspace(0, 1, n) * 12.5 * turns, cz - b * np.sin(t)]


def coils(c, axis_pts, r, turns, start=0.0):
    """Zwoje węzła wokół stojącej części liny."""
    ax = np.asarray(axis_pts, float); n = int(26 * turns); f = np.linspace(0, 1, n); t = start + f * turns * 2 * math.pi
    p = ax[0] + (ax[1] - ax[0]) * f[:, None]
    return np.c_[p[:, 0] + r * np.cos(t), p[:, 1] + r * np.sin(t), p[:, 2] + 3.0 * np.sin(t + 1)]


zg = GROUND + R_ROPE + .4
YF, YN = 84.0, -148.0                                     # punkty wiązania: dalszy i bliższy
# rzut liny na podłoże odczytany ze zdjęcia nr 5
FLOOR = [(-751, -63), (-777, -163), (-827, -267), (-889, -333), (-951, -362), (-1020, -372), (-1071, -391), (-1097, -433), (-1100, -488),
         (-1078, -527), (-1036, -554), (-965, -582), (-857, -635), (-781, -655), (-707, -684), (-636, -724), (-573, -751), (-519, -749),
         (-478, -725), (-461, -689), (-465, -651), (-489, -601), (-534, -539), (-587, -455), (-646, -369), (-710, -283), (-768, -215)]
FL = [(x, y, zg + (R_ROPE * 2.1 * math.exp(-((x + 797) ** 2 + (y + 205) ** 2) / 45 ** 2) if k > 20 else 0)) for k, (x, y) in enumerate(FLOOR)]
main = ([(-735, YF, -92), (-738, YF, -112), (-741, YF, -140), (-744, YF - 2, -168), (-746, YF - 10, -205), (-746, YF - 34, -240), (-746, YF - 75, zg + 6)]
        + FL[:21] + FL[21:] + [(-792, -184, zg + 20), (-806, -158, -212), (-803, -146, -158), (-783, YN + 1, -106), (-757, YN, -72), (-737, YN, -66)])
far = loop_on_bar(YF, 1.0, -1, -.15)
near = loop_on_bar(YN, 1.1, 1, .0)
rope("Lina_glowna", np.vstack([far, smooth_path(spline(main), 3.0, 9.0), near]), sigma=5.0)
# węzły (dwa półsztyki) i koniec z frędzlem - dalszy bok
_, ck = rope("Wezel_dalszy", np.vstack([[(-705, YF - 19, -70), (-713, YF - 20, -84), (-724, YF - 17, -98)], coils(None, [(-740, YF, -108), (-741, YF, -121)], 10.2, 1.25, -1.2),
                                        coils(None, [(-742, YF, -131), (-743, YF - 1, -145)], 10.4, 1.5, .6),
                                        [(-756, YF - 16, -156), (-757, YF - 19, -172), (-758, YF - 21, -188)]]), sigma=2.6, step=.8)
rope("Wezel_blizszy", np.vstack([[(-712, YN + 13, -84), (-732, YN + 12, -84)], coils(None, [(-752, YN, -74), (-760, YN, -80)], 10.4, 1.3, -1.6),
                                 [(-752, YN + 13, -92), (-746, YN + 14, -106)]]), sigma=2.6, step=.8)
end = ck[-1]; obs = []
for k in range(64):
    a, q = random.uniform(0, 2 * math.pi), math.sqrt(random.random()); L = random.uniform(38, 64); fl = random.uniform(2, 9)
    d = np.array([math.cos(a), math.sin(a), 0])
    P = [end + d * 4.2 * q + (0, 0, 7), end + d * 5.0 * q + (0, 0, -4), end + d * (6 + fl * .5) * q + (0, 0, -L * .5),
         end + d * (5.5 + fl) * q + (random.uniform(-3, 3), random.uniform(-3, 3), -L)]
    c = smooth_path(P, 1.6, 4); w = np.array([noise.noise((j * .16, k * 3.3, 0)) for j in range(len(c))])
    c[:, 0] += 1.3 * w; c[:, 1] += 1.3 * np.roll(w, 5)
    obs.append(tube("fr", c, random.uniform(.55, .95), M_FRAY, "Lina", seg=7, prof=lambda i, t: 1 + .22 * np.sin(2 * t + i * .9)))
join(obs, "Fredzel")

# meszek na linie - krótkie włoski
fz = bpy.data.curves.new("Meszek_liny", "CURVE"); fz.dimensions = "3D"; fz.bevel_depth = 0.00007; fz.bevel_resolution = 0
for o in [o for o in SUB["Lina"].objects if o.name.startswith(("Lina", "Wezel"))]:
    vs = o.data.vertices
    for k in RNG.integers(0, len(vs), int(len(vs) / (9 if o.name != "Lina_glowna" else 11))):
        v = vs[int(k)]; nn = Vector(v.normal); j = Vector(RNG.normal(size=3)) * .8; L = float(RNG.uniform(.0012, .0036))
        d1 = (nn + j).normalized(); d2 = (d1 + Vector(RNG.normal(size=3)) * .7).normalized()
        sp = fz.splines.new("POLY"); sp.points.add(2)
        for q, p in enumerate((v.co, v.co + d1 * L * .5, v.co + d1 * L * .5 + d2 * L * .5)): sp.points[q].co = (*p, 1)
fz.materials.append(M_FRAY)
ob = bpy.data.objects.new("Meszek_liny", fz); SUB["Lina"].objects.link(ob); ob.parent = ROOT

# ------------------------------------------------------------------ studio: tło, światło, kamery
fl = NT("Tlo"); v = objcoord(fl)
M_FLOOR = fl.out(Base_Color=(*srgb(176, 172, 166), 1), Roughness=.8, Specular_IOR_Level=.2, bump=(fl.noise(v, 260, 4, .6), .0002, .2))
V, F, SG = [], [], 96
prof = [(1e-4, 0), (4.0, 0)] + [(4.0 + 2.2 * math.sin(a), 2.2 - 2.2 * math.cos(a)) for a in np.linspace(.06, 1.35, 20)]
for (rr, z) in prof: V += [(rr * math.cos(2 * math.pi * k / SG), rr * math.sin(2 * math.pi * k / SG), z) for k in range(SG)]
for i in range(len(prof) - 1): F += [(i * SG + k, i * SG + (k + 1) % SG, (i + 1) * SG + (k + 1) % SG, (i + 1) * SG + k) for k in range(SG)]
me = bpy.data.meshes.new("Tlo"); me.from_pydata(V, [], F); me.materials.append(M_FLOOR); me.shade_smooth()
SET.objects.link(bpy.data.objects.new("Tlo", me))


def aim(ob, target):
    ob.rotation_euler = (Vector(target) - ob.location).to_track_quat("-Z", "Y").to_euler()


def area(name, loc, target, size, power, color=(1, 1, 1)):
    l = bpy.data.lights.new(name, "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = size; l.energy = power; l.color = color
    o = bpy.data.objects.new(name, l); o.location = loc; SET.objects.link(o); aim(o, target); return o


area("Swiatlo_glowne", (-1.9, -1.5, 2.5), (0, 0, .15), (1.3, 1.3), 62, (1, .965, .91))
area("Swiatlo_wypelniajace", (2.3, -2.3, 1.5), (0, 0, .1), (2.2, 1.6), 20, (.88, .94, 1))
area("Swiatlo_kontra", (.9, 1.9, 2.0), (0, 0, .2), (2.0, .7), 40, (1, .98, .95))
world = bpy.data.worlds.new("Swiat"); scene.world = world
try: world.use_nodes = True
except Exception: pass
bg = next((n for n in world.node_tree.nodes if n.type == "BACKGROUND"), None)
if bg is None:
    bg = world.node_tree.nodes.new("ShaderNodeBackground"); wo = world.node_tree.nodes.new("ShaderNodeOutputWorld")
    world.node_tree.links.new(bg.outputs[0], wo.inputs[0])
bg.inputs[0].default_value = (.80, .87, 1, 1); bg.inputs[1].default_value = .32

CAMS = []


def camera(name, loc, target, lens, res, fstop=None, focus=None):
    c = bpy.data.cameras.new(name); c.lens = lens; c.clip_start = .01
    o = bpy.data.objects.new(name, c); o.location = loc; SET.objects.link(o); aim(o, target)
    if fstop:
        c.dof.use_dof = True; c.dof.aperture_fstop = fstop; c.dof.focus_distance = (Vector(focus or target) - o.location).length
    o["res_x"], o["res_y"] = res; CAMS.append(o); return o


camera("01_calosc", (-1.28, -2.05, 1.42), (-.235, -.17, .07), 47, (1920, 1350))
camera("02_bok", (.02, -2.75, .50), (-.03, 0, .125), 68, (1920, 860))
camera("03_przod_detal", (-.93, -.21, .335), (-.50, .035, .185), 34, (1600, 1190), 9, tuple(W((-745, 20, -50))))
camera("04_siedzisko", (-1.02, -.68, .86), (-.33, -.03, .20), 42, (1600, 1190), 11, (-.45, -.05, .26))
camera("05_tyl", (1.35, -1.25, .85), (.12, -.02, .13), 50, (1920, 1190))

if args.dopasowanie:                                      # kamery odtworzone ze zdjęć - do kontroli proporcji
    for k, d in json.load(open(args.dopasowanie)).items():
        R_, w_, h_ = np.array(d["R"]), *d["size"]
        c = bpy.data.cameras.new(f"foto_{k}"); o = bpy.data.objects.new(f"foto_{k}", c); SET.objects.link(o)
        M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2] = R_[0], -R_[1], -R_[2]; M[:3, 3] = np.array(d["C"]) + OFF * .001
        o.matrix_world = Matrix(M.tolist()); c.sensor_fit = "HORIZONTAL"; c.sensor_width = 36; c.lens = d["f"] * 36 / w_
        c.shift_x = -(d["pp"][0] - w_ / 2) / w_; c.shift_y = (d["pp"][1] - h_ / 2) / w_; c.clip_start = .01
        o["res_x"], o["res_y"] = w_, h_; CAMS.append(o)

# ------------------------------------------------------------------ render
r = scene.render; r.engine = "CYCLES"; r.image_settings.file_format = "PNG"
scene.view_settings.view_transform = "AgX"; scene.view_settings.look = "None"
scene.view_settings.exposure = 0.42
cy = scene.cycles; cy.samples = 48 if args.podglad else 256; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .015
cy.use_denoising = True; cy.max_bounces = 8
try:
    pr = bpy.context.preferences.addons["cycles"].preferences
    for typ in ("OPTIX", "CUDA"):
        try: pr.compute_device_type = typ
        except TypeError: continue
        pr.get_devices(); dev = [d for d in pr.devices if d.type == typ]
        if dev:
            for d in pr.devices: d.use = d.type == typ
            cy.device = "GPU"; print("GPU:", typ, [d.name for d in dev]); break
except Exception as e:
    print("Render na CPU:", e)

scene.camera = CAMS[0]; r.resolution_x, r.resolution_y = CAMS[0]["res_x"], CAMS[0]["res_y"]
dg = bpy.context.evaluated_depsgraph_get(); lo, hi, tris = np.full(3, 9e9), np.full(3, -9e9), 0
for o in COL.all_objects:
    if o.type != "MESH": continue
    e = o.evaluated_get(dg).to_mesh(); e.calc_loop_triangles(); tris += len(e.loop_triangles)
    if o.name.startswith(("Listwa", "Ploza", "Tasma", "Poprz", "Nozka")):
        co = np.empty(len(e.vertices) * 3); e.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
        lo, hi = np.minimum(lo, co.min(0)), np.maximum(hi, co.max(0))
print(f"STATYSTYKI obiekty={len(COL.all_objects)} trojkaty={tris} wymiary_cm(bez liny)={np.round((hi - lo) * 100, 1)} min_z_mm={lo[2] * 1000:.1f}")

os.makedirs(args.out, exist_ok=True)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(args.out, "sanie.blend"), compress=True)
print("ZAPISANO sanie.blend")

if args.render:
    rd = os.path.join(args.out, "rendery"); os.makedirs(rd, exist_ok=True)
    for o in CAMS:
        if args.kamera and args.kamera not in o.name: continue
        scene.camera = o; r.resolution_x, r.resolution_y = o["res_x"], o["res_y"]
        r.resolution_percentage = 70 if args.podglad else 100
        r.filepath = os.path.join(rd, o.name + ".png"); bpy.ops.render.render(write_still=True)
        print("RENDER", r.filepath)
