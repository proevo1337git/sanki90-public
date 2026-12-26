# -*- coding: utf-8 -*-
"""
Pies ze zdjęcia referencyjnego (kundelek, ok. 50 cm w kłębie) - Blender 5.x, tryb batch.

    blender -b --factory-startup --python buduj_psa.py -- [opcje]

    --render              rendery 01-06 do rendery\\ (bez tego tylko pies.blend i brakujący GLB)
    --kamera A,B          tylko wybrane ujęcia            --skala N    procent rozdzielczości
    --podglad             szybka wersja próbna            --out KATALOG
    --gra                 zbuduj pies_gra.glb od nowa (istniejącego pliku skrypt sam nie nadpisuje)
    --tylko-gra           sam pies_gra.glb, bez włosów i .blend
    --bez-gry --bez-blend --bez-wlosow
    --pozy KATALOG        kontrolne rendery zgiętych póz (pełny model z sierścią)
    --kontrola GLB PNG    osobne uruchomienie: wczytuje GLB i renderuje planszę kontrolną

Układ psa (cm): y - do przodu (pysk), x - prawa strona psa, z - w górę, łapy na z = 0.
W GLB daje to: y w górę, pies patrzy w -z, metry.

Kolejność: bryła (pole odległości) -> siatka -> szkielet i wagi -> maść (rzut referencji + poprawki) ->
sierść (włosy liczone w numpy) -> oczy, nos, obroża -> pies.blend -> rendery -> lekka wersja do gry.
"""
import bpy, sys, os, math, argparse, random, time, tempfile, shutil
import numpy as np
import openvdb
from mathutils import Matrix, Vector, kdtree, noise
from mathutils.bvhtree import BVHTree

T0 = time.time(); TU = os.path.dirname(os.path.abspath(__file__))
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--render", action="store_true"); ap.add_argument("--podglad", action="store_true")
ap.add_argument("--kamera", default=""); ap.add_argument("--out", default=TU)
ap.add_argument("--bez-wlosow", action="store_true"); ap.add_argument("--bez-gry", action="store_true")
ap.add_argument("--tylko-gra", action="store_true"); ap.add_argument("--gra", action="store_true"); ap.add_argument("--bez-blend", action="store_true"); ap.add_argument("--kontrola", nargs=2, default=None); ap.add_argument("--pozy", default="")
ap.add_argument("--skala", type=int, default=0)       # procent rozdzielczości podglądu
args = ap.parse_args(argv); args.out = os.path.abspath(args.out); args.pozy = os.path.abspath(args.pozy) if args.pozy else ""
random.seed(7); RNG = np.random.default_rng(7)
TMP = tempfile.mkdtemp(prefix="pies_")                  # pliki pośrednie - kasowane na końcu


def use_gpu():
    """Cycles na karcie graficznej, a gdy jej nie ma - na procesorze."""
    pr = bpy.context.preferences.addons["cycles"].preferences
    for typ in ("OPTIX", "CUDA"):
        try: pr.compute_device_type = typ
        except TypeError: continue
        pr.get_devices()
        if any(d.type == typ for d in pr.devices):
            for d in pr.devices: d.use = d.type == typ
            bpy.context.scene.cycles.device = "GPU"; print("GPU:", typ); return


def rot3(ax, deg): return Matrix.Rotation(math.radians(deg), 3, ax)


def both(d): return {k.replace("*", s): v for k, v in d.items() for s in "lp"}


def test_poses():
    """Pozy próbne (obroty w osiach świata) i przesunięcie miednicy w metrach."""
    X = lambda q: rot3("X", q); Z = lambda q: rot3("Z", q)
    return {
        "galop_wyciag": (both({"lopatka_*": X(15), "ramie_*": X(45), "przedramie_*": X(-10), "udo_*": X(-45), "podudzie_*": X(5)}) | {"kreg1": X(8), "kreg2": X(8), "szyja1": X(-10)}, (0, 0, .05)),
        "galop_skupienie": (both({"ramie_*": X(-45), "przedramie_*": X(80), "srodrecze_*": X(-40), "udo_*": X(45), "podudzie_*": X(-60), "srodstopie_*": X(50)}) | {"kreg1": X(-20), "kreg2": X(-20)}, (0, 0, .05)),
        "glowa_dol_ogon_bok": ({"szyja1": X(-25), "szyja2": X(-25), "glowa": X(-15), "ogon1": Z(25), "ogon2": Z(25), "ogon3": Z(15)}, (0, 0, 0)),
        "siad": (both({"udo_*": X(31), "podudzie_*": X(-108), "srodstopie_*": X(106), "lapa_t*": X(-78), "lopatka_*": X(-27), "ramie_*": X(-29)}) | {"miednica": X(49), "kreg1": X(4), "kreg2": X(4), "szyja1": X(-17), "szyja2": X(-17), "glowa": X(-15), "ogon1": X(-29), "ogon2": X(-12)}, (0, 0, -.299)),
    }


def check_glb(glb, png):
    """Kontrola GLB w osobnym procesie: import i plansza 2 x 3 (spoczynek z trzech stron, dwie fazy galopu, siad)."""
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=glb); sc = bpy.context.scene; arm = next(o for o in bpy.data.objects if o.type == "ARMATURE"); body = [o for o in bpy.data.objects if o.type == "MESH" and o.parent == arm]
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in body: o.hide_render = True
    print("GLB trojkaty", sum(len(o.data.polygons) for o in body), "kosci", len(arm.data.bones))
    for m in bpy.data.materials:                         # COLOR_0 to długość sierści, więc nie może mnożyć koloru
        if not m.node_tree: continue
        p = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None); im = [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image and any(k in n.image.name for k in ("kolor", "obroza"))]
        if p is None: continue
        for l in list(p.inputs["Base Color"].links): m.node_tree.links.remove(l)
        if im: m.node_tree.links.new(im[0].outputs[0], p.inputs["Base Color"])
        else: p.inputs["Base Color"].default_value = (.012, .012, .014, 1) if "plastik" in m.name else (.35, .31, .27, 1)

    def pose(rot, dp):
        for b in arm.pose.bones:
            R = b.bone.matrix_local.to_3x3(); b.rotation_mode = "QUATERNION"; b.rotation_quaternion = (R.inverted() @ rot.get(b.name, Matrix.Identity(3)) @ R).to_quaternion(); b.location = R.inverted() @ Vector(dp) if b.name == "miednica" else (0, 0, 0)
    w = bpy.data.worlds.new("w"); sc.world = w
    if not w.node_tree: w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND"); bg.inputs[0].default_value = (.92, .95, 1, 1); bg.inputs[1].default_value = .8
    l = bpy.data.lights.new("s", "SUN"); l.energy = 2.2; l.angle = .2; so = bpy.data.objects.new("s", l); so.rotation_euler = (math.radians(40), math.radians(-35), 0); sc.collection.objects.link(so)
    cd = bpy.data.cameras.new("c"); cam = bpy.data.objects.new("c", cd); sc.collection.objects.link(cam); sc.camera = cam; cd.clip_start = .02; r = sc.render; r.engine = "CYCLES"; sc.cycles.samples = 48; sc.cycles.use_denoising = True; use_gpu(); sc.view_settings.view_transform = "Standard"; r.resolution_x, r.resolution_y = 800, 600
    T = test_poses(); rest = ({}, (0, 0, 0)); side = ((-2.6, 0, .58), (0, 0, .34), 58); tiles = []
    for (rot, dp), (loc, tgt, lens) in ((rest, side), (rest, ((-1.6, 2.0, .9), (0, .02, .3), 66)), (rest, ((-.62, 1.25, .66), (-.02, .36, .53), 84)), (T["galop_wyciag"], side), (T["galop_skupienie"], side), (T["siad"], ((-2.2, 1.3, .7), (0, 0, .3), 58))):
        pose(rot, dp); cam.location = loc; cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler(); cd.lens = lens; r.filepath = os.path.join(TMP, "k.png"); bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(r.filepath); a = np.empty(800 * 600 * 4, np.float32); im.pixels.foreach_get(a); tiles.append(a.reshape(600, 800, 4)); bpy.data.images.remove(im)
    a = np.concatenate([np.concatenate(tiles[3:], 1), np.concatenate(tiles[:3], 1)], 0); im = bpy.data.images.new("plansza", 2400, 1200); im.pixels.foreach_set(a.ravel()); im.filepath_raw = os.path.abspath(png); im.file_format = "PNG"; im.save(); print("RENDER", png)


if args.kontrola: check_glb(*args.kontrola); shutil.rmtree(TMP, ignore_errors=True); sys.exit(0)


def log(*a): print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = "METRIC"; scene.unit_settings.length_unit = "CENTIMETERS"
CM = .01


def lin(c):
    c = np.asarray(c, float) / 255
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def srgb(c):
    c = np.clip(c, 0, 1); return np.where(c <= .0031308, c * 12.92, 1.055 * np.maximum(c, 1e-9) ** (1 / 2.4) - .055)


def sm(x, a, b):
    t = np.clip((np.asarray(x) - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def nrm(v): return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


# =================================================================== 1. kamery odpowiadające czterem rzutom referencji
# każda: pozycja [cm], osie (prawo, góra, przód), ogniskowa [px zdjęcia], punkt główny [px], kadr [px]
REF_W, REF_H = 2000, 1500
_t = math.radians(23)
VIEWS = {
    "przod": dict(loc=(-17, 270, 56), right=(-1, 0, 0), up=(0, 0, 1), f=2272., pp=(659., 148.), box=(290, 40, 710, 690)),
    "tyl": dict(loc=(0, -275, 52), right=(1, 0, 0), up=(0, 0, 1), f=2280., pp=(1500., 172.), box=(1290, 40, 1710, 690)),
    "bok": dict(loc=(-260, 0, 56.5), right=(0, -1, 0), up=(0, 0, 1), f=2239., pp=(514.4, 896.8), box=(60, 800, 980, 1420)),
    "od_gory": dict(loc=(-140 * math.sin(_t), 0, 38 + 140 * math.cos(_t)), right=(0, -1, 0), up=(math.cos(_t), 0, math.sin(_t)), f=1146., pp=(1516., 1102.), box=(1040, 930, 1980, 1310)),
}


def project(view, P):
    """Punkt [cm] -> piksel zdjęcia referencyjnego + głębokość."""
    v = VIEWS[view]; r, u = np.array(v["right"], float), np.array(v["up"], float); f = -np.cross(r, u)
    d = np.asarray(P, float) - np.array(v["loc"], float); z = d @ f
    return np.stack([v["pp"][0] + v["f"] * (d @ r) / z, v["pp"][1] - v["f"] * (d @ u) / z], -1), z


# =================================================================== 2. bryła: prymitywy pola odległości
def cone(P, a, b, ra, rb):
    a, b = np.array(a, np.float32), np.array(b, np.float32); d = b - a
    h = np.clip(((P - a) @ d) / max(d @ d, 1e-6), 0, 1)
    return np.linalg.norm(P - a - h[..., None] * d, axis=-1) - (ra + (rb - ra) * h)


def ell(P, c, r, rot=None):
    """Elipsoida; rot - obrót wokół osi x [stopnie] (pochylenie w płaszczyźnie boku)."""
    q = P - np.array(c, np.float32)
    if rot:
        s, k = math.sin(math.radians(rot)), math.cos(math.radians(rot))
        q = np.stack([q[..., 0], q[..., 1] * k + q[..., 2] * s, -q[..., 1] * s + q[..., 2] * k], -1)
    r = np.array(r, np.float32); k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / (r * r), axis=-1)
    return k0 * (k0 - 1) / np.maximum(k1, 1e-6)


def smin(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - h * h * k * .25


def smax(a, b, k): return -smin(-a, -b, k)


class Loft:
    """Bryła z przekrojów eliptycznych wzdłuż osi leżącej w płaszczyźnie symetrii: stacje (t, góra, dół, pół-szerokość)."""
    def __init__(s, o, a, st, n=2.0, gl=.35, egg=0.):
        s.o = np.array(o, float); a = np.array(a, float); s.a = a / np.linalg.norm(a); st = np.array(sorted(st), float); s.n = n; s.egg = egg
        s.t = np.linspace(st[0, 0], st[-1, 0], 400); step = s.t[1] - s.t[0]; w = max(1, int(gl * np.diff(st[:, 0]).mean() / step))
        k = np.hanning(2 * w + 3); k /= k.sum(); s.v = []
        for j in (1, 2, 3):
            y = np.interp(s.t, st[:, 0], st[:, j]); s.v.append(np.convolve(np.pad(y, w + 1, mode="reflect", reflect_type="odd"), k, "valid"))

    def frame(s, P):
        y, z = P[..., 1] - s.o[0], P[..., 2] - s.o[1]; return y * s.a[0] + z * s.a[1], -y * s.a[1] + z * s.a[0]

    def __call__(s, P):
        t, h = s.frame(P); tc = np.clip(t, s.t[0], s.t[-1]); top, bot, w = [np.interp(tc, s.t, v).astype(np.float32) for v in s.v]
        c = (top + bot) / 2; b = np.maximum((top - bot) / 2, .05); Z = np.abs(h - c) / b; X = np.abs(P[..., 0]) / np.maximum(w * (1 - s.egg * np.clip((h - c) / b, -1, 1)), .05)
        q = np.maximum((X ** s.n + Z ** s.n) ** (1 / s.n), 1e-3); d = np.sqrt(P[..., 0] ** 2 + (h - c) ** 2) * (1 - 1 / q)
        o = np.abs(t - tc); return np.where(o > 0, np.sqrt(np.maximum(d, 0) ** 2 + o * o) + np.minimum(d, 0) * 0, d).astype(np.float32)


# --- tułów, szyja, głowa ---------------------------------------------------------------------------------------------
TRUNK = Loft((0, 0), (1, 0), [   # y, grzbiet, spód, pół-szerokość (już pod sierścią)
    (27.2, 41.0, 31.0, 5.2), (25.4, 43.5, 28.8, 7.2), (22, 46.6, 25.2, 8.9), (18, 48.6, 22.6, 9.9), (12.5, 49.4, 21.4, 10.2), (6, 48.0, 22.0, 10.1),
    (0, 46.9, 23.6, 9.9), (-7, 47.4, 25.8, 9.3), (-14, 47.5, 27.8, 8.9), (-20, 46.7, 28.8, 9.0), (-26, 44.4, 29.8, 8.4), (-29.5, 41.3, 31.0, 6.4), (-31.8, 38.0, 33.0, 3.0)], n=2.1, egg=.12)
NECK_O, NECK_A = (25.2, 45.4), (.68, .73)              # środek obroży i oś szyi
NECK = Loft(NECK_O, NECK_A, [(-15, 9.0, -10.0, 9.0), (-8, 7.9, -9.0, 8.0), (-3, 7.2, -7.7, 6.9), (0, 6.9, -7.2, 6.4), (4, 8.2, -7.2, 6.3), (9, 8.9, -6.6, 6.5), (13, 7.2, -4.5, 5.8)], n=2.1)
MUZZLE = Loft((0, 0), (1, 0), [(49.0, 52.4, 49.7, 1.5), (47.4, 53.0, 48.3, 2.45), (45.3, 54.2, 47.6, 2.95), (43.4, 55.4, 47.4, 3.25), (41.4, 56.6, 47.3, 3.6), (39, 57.6, 47.4, 4.3), (36, 58.4, 47.6, 5.4), (33, 58, 48, 5.6)], n=2.5)
JAW = Loft((0, 0), (1, 0), [(46.7, 48.4, 47.3, 1.1), (45.6, 48.6, 46.7, 1.9), (43.5, 48.6, 46.6, 2.35), (40, 48.8, 46.4, 2.9), (36, 50.0, 46.4, 4.1), (32, 51, 46.8, 5.0), (29.5, 51, 48, 4.0)], n=2.3)
MOUTH = np.array([(30, 50.4), (36.4, 49.4), (37.6, 48.7), (40, 48.0), (43, 47.7), (45.5, 47.9), (47.2, 48.35), (50, 48.7)])      # linia ust (y, z)
EYE_C, EYE_R = np.array([3.40, 37.80, 56.4]), 1.36
EYE_F = nrm(np.array([math.sin(math.radians(38)), math.cos(math.radians(38)), .04])); EYE_U = nrm(np.array([0, 0, 1.0]) - EYE_F * EYE_F[2]); EYE_S = np.cross(EYE_F, EYE_U)
EYE_S = EYE_S * (1 if EYE_S[0] > 0 else -1)            # w bok (na zewnątrz)
EYE_HW, EYE_HH = 1.27, .90                             # połowa szpary powiekowej


def d_head(P):
    x = P[..., 0]; d = ell(P, (0, 33.0, 56.1), (6.4, 7.8, 6.8), -8); d = smin(d, ell(P, (2.6, 32.5, 59.6), (3.6, 5.6, 3.9)), 2.0)
    d = smin(d, ell(P, (2.8, 37.7, 58.7), (2.5, 2.3, 1.9)), 2.0)                                    # łuk brwiowy
    d = smin(d, ell(P, (4.6, 33.2, 52.2), (2.9, 5.6, 4.6)), 2.5)                                    # policzek / żwacz
    d = smin(d, cone(P, (3.9, 39.4, 53.4), (5.3, 34, 54.6), 1.5, 1.9), 1.6)                         # łuk jarzmowy
    m = MUZZLE(P)
    m = smin(m, ell(P, (1.75, 45.4, 49.7), (1.85, 2.9, 2.0)), 1.0)                                 # fafle z podstawą wąsów
    m = smin(m, ell(P, (2.75, 41.6, 49.1), (1.75, 3.2, 1.75)), 1.2)
    d = smin(d, m, 3.4)
    d = smax(d, -(np.linalg.norm(P - (EYE_C + EYE_F * 4.05).astype(np.float32), axis=-1) - 3.1), 1.3)                 # płytki oczodół - oko leży równo z twarzą
    d = d + .32 * np.exp(-(x / .55) ** 2 - ((P[..., 1] - 39.6) / 2.6) ** 2 - ((P[..., 2] - 59.8) / 2.0) ** 2)     # bruzda czołowa
    return d


def eye_local(P):
    q = P - EYE_C.astype(np.float32); return q @ EYE_S.astype(np.float32), q @ EYE_U.astype(np.float32), q @ EYE_F.astype(np.float32)


def mouth_slab(P):
    """Szpara ustna: cienka szczelina oddzielająca żuchwę (żeby pysk dało się otworzyć)."""
    y, z = P[..., 1], P[..., 2]; zm = np.interp(y, MOUTH[:, 0], MOUTH[:, 1]).astype(np.float32)
    zm = zm + .18 * (1 - (P[..., 0] / 2.4) ** 2); gap = .10
    return np.maximum(np.abs(z - zm) - gap, 37.0 - y)


# --- nogi ------------------------------------------------------------------------------------------------------------
FRONT = [((8.0, 15.0, 41.0), 4.0), ((8.4, 20.5, 31.5), 4.3), ((8.4, 13.6, 24.4), 3.3), ((8.5, 14.7, 10.2), 1.95), ((8.6, 15.4, 5.4), 1.95), ((8.7, 18.6, 3.0), 1.8)]
HIND = [((6.6, -23.5, 39.0), 5.0), ((8.0, -19.8, 26.0), 3.9), ((8.8, -31.0, 13.4), 1.75), ((9.2, -29.6, 5.0), 1.75), ((9.3, -27.0, 3.0), 1.7)]


def toes(P, cx, y0, s=1.0):
    """Łapa: grzbiet, cztery palce z kostkami, poduszki (zwraca też same poduszki)."""
    d = ell(P, (cx, y0 + .2, 2.45), (2.35 * s, 2.7, 2.1)); pads = ell(P, (cx, y0 - .2, .62), (1.45 * s, 1.25, .62)); t = None
    for dx, f in ((-2.0, -1.15), (-.72, 0), (.72, 0), (2.0, -1.15)):
        k = dx * s; a = (cx + k * .85, y0 + 1.2 + f, 2.6); b = (cx + k * 1.02, y0 + 3.2 + f, 2.25); c = (cx + k * 1.05, y0 + 4.7 + f, 1.25)
        q = smin(cone(P, a, b, .98, 1.04), cone(P, b, c, 1.04, .92), .5); t = q if t is None else smin(t, q, .34)
        pads = np.minimum(pads, ell(P, (cx + k * 1.05, y0 + 4.1 + f, .42), (.55, .85, .42)))
    return smin(d, t, .9), pads


def d_front(P):
    d = ell(P, (7.3, 14.6, 38.0), (2.7, 6.0, 9.0), -18)                                              # łopatka
    d = smin(d, ell(P, (8.3, 19.6, 30.5), (3.3, 4.6, 5.6), 20), 3)                                   # bark / ramię
    d = smin(d, ell(P, (8.4, 13.2, 27.0), (2.9, 4.0, 5.2), -15), 3)                                  # triceps
    f = cone(P, (8.4, 14.0, 23.5), (8.5, 14.6, 10.0), 2.95, 1.85)
    f = smin(f, cone(P, (8.4, 12.4, 23.0), (8.45, 13.3, 11.0), 1.7, 1.0), 1.5)                       # łokieć i ścięgno
    f = smin(f, ell(P, (8.5, 14.7, 9.3), (2.0, 2.0, 2.0)), 1.2)                                      # nadgarstek
    f = smin(f, cone(P, (8.5, 14.8, 8.6), (8.65, 16.2, 4.2), 1.75, 1.8), 1.5)
    p, pads = toes(P, 8.7, 17.2, 1.06)
    f = smin(f, cone(P, (6.75, 14.4, 6.4), (6.65, 15.3, 4.9), .6, .42), .7)                          # wilczy pazur
    pads = np.minimum(pads, ell(P, (8.4, 12.95, 7.4), (.62, .5, .75)))
    return smin(d, smin(f, p, 1.6), 3.2), pads


def d_hind(P):
    d = ell(P, (6.0, -23.6, 36.5), (4.5, 7.2, 8.4), -10)                                             # pośladek / udo
    d = smin(d, ell(P, (7.4, -23.4, 29.3), (3.3, 6.0, 7.2), 16), 3)
    d = smin(d, ell(P, (7.6, -19.4, 26.4), (2.6, 2.9, 3.2)), 2.5)                                    # kolano
    f = cone(P, (8.0, -21.4, 24.6), (8.8, -30.2, 13.6), 3.2, 1.45)
    f = smin(f, cone(P, (8.0, -26.8, 25.0), (8.6, -30.2, 18.5), 2.5, 1.35), 2.2)                     # brzusiec łydki
    f = smin(f, cone(P, (8.6, -30.2, 18.0), (8.85, -32.0, 13.6), .95, .95), 1.4)                     # ścięgno Achillesa
    f = smin(f, cone(P, (8.85, -31.9, 13.7), (8.85, -31.4, 12.0), 1.15, 1.3), 1.0)                   # guz piętowy
    f = smin(f, cone(P, (8.85, -30.6, 13.0), (9.2, -29.8, 5.0), 1.65, 1.55), 1.0)
    f = smin(f, cone(P, (9.2, -29.8, 5.4), (9.3, -28.8, 3.4), 1.6, 1.7), 1.0)
    p, pads = toes(P, 9.3, -29.6, .98)
    return smin(d, smin(f, p, 1.4), 2.8), pads


# --- ogon i uszy -----------------------------------------------------------------------------------------------------
TAIL = np.array([(-28.6, 42.2), (-32.0, 38.3), (-34.0, 33.4), (-36.2, 29.3), (-40.2, 26.6), (-44.8, 25.0)]); TAIL_R = [1.9, 1.7, 1.5, 1.3, 1.0, .35]


def curve(pts, n):
    """Gładka krzywa (Catmull-Rom) przez punkty."""
    p = np.array(pts, float); p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); m = len(p) - 3; u = np.linspace(0, m - 1e-9, n); i = u.astype(int); t = (u - i)[:, None]
    a, b, c, d = p[i], p[i + 1], p[i + 2], p[i + 3]
    return .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3)


TAILC = curve([(0, *p) for p in TAIL], 25); TAILR = np.interp(np.linspace(0, 5, 25), range(6), TAIL_R)


def d_tail(P):
    d = None
    for i in range(24):
        c = cone(P, TAILC[i], TAILC[i + 1], TAILR[i], TAILR[i + 1]); d = c if d is None else smin(d, c, .3)
    return d


EAR_C = [(5.9, 28.9, 60.1), (7.7, 28.4, 61.3), (9.8, 28.0, 61.8), (11.6, 27.5, 61.0), (12.8, 26.9, 59.6), (13.4, 26.5, 58.2), (13.6, 26.2, 56.9)]     # linia środkowa ucha
EAR_W = [3.7, 3.7, 3.3, 2.8, 2.65, 2.2, .9]                                                                                                          # pół-szerokość
EAR_D = nrm(np.array([(-.40, .54, .75), (-.42, .55, .72), (-.36, .72, .56), (-.44, .86, .22), (-.50, .86, .0), (-.50, .86, -.05), (-.50, .86, -.05)]))     # kierunek do przedniego brzegu
EAR_CUP = [1.6, 1.0, .35, .12, .08, .05, 0]


def ear_surface(nu=150, nv=70):
    k = np.linspace(0, 6, nu); C = curve(EAR_C, nu); D = nrm(curve(EAR_D, nu)); W = np.interp(k, range(7), EAR_W)
    W = W * np.sqrt(np.clip(1 - np.clip((k - 4.2) / 1.85, 0, 1) ** 2.6, .02, 1)); cup = np.interp(k, range(7), EAR_CUP)
    T = nrm(np.gradient(C, axis=0)); N = nrm(np.cross(D, T)); N = N * np.sign(N[0, 2])                       # N - strona wypukła (góra/tył)
    v = np.linspace(-1, 1, nv); S = C[:, None] + D[:, None] * (W[:, None] * v)[..., None] - N[:, None] * (cup[:, None] * np.abs(v) ** 1.8 * 1.35)[..., None]
    return S, C, T, D, N, k


EAR_S, EAR_CL, EAR_T, EAR_DD, EAR_N, EAR_K = ear_surface()


def d_ear(P, d0):
    m = (P[..., 0] > 3.8) & (P[..., 1] > 22.5) & (P[..., 1] < 36) & (P[..., 2] > 53) & (P[..., 2] < 66)
    d = np.full(P.shape[:-1], 9.0, np.float32); pts = EAR_S.reshape(-1, 3); kd = kdtree.KDTree(len(pts))
    for i, p in enumerate(pts): kd.insert(p, i)
    kd.balance(); q = P[m]
    if not len(q): return d
    r = np.array([kd.find(p)[1:] for p in q]); th = np.interp(r[:, 0] // 70, [0, 40, 149], [.32, .27, .24]); d[m] = r[:, 1] - th; return d


# --- nos (osobne, gęstsze pole odległości)
NOSE_DY = .40


def d_hole(PX): return smin(ell(PX, (.88, 49.6, 51.26), (.45, .85, .50)), cone(PX, (1.02, 49.55, 51.12), (1.90, 48.8, 50.85), .20, .08), .15)


def d_nose(P, holes=True):
    x, y_, z_ = np.abs(P[..., 0]), P[..., 1] + NOSE_DY, P[..., 2]; PX = np.stack([x, y_, z_], -1)
    d = ell(PX, (0, 47.55, 51.70), (1.70, 1.95, 1.62)); d = smin(d, ell(PX, (.98, 48.75, 51.55), (.96, 1.05, 1.02)), .5); d = smin(d, ell(PX, (0, 48.5, 50.60), (1.05, .85, 1.22)), .5); d = smax(d, (y_ - 49.72) + .20 * (51.6 - z_), .5)
    if not holes: return d
    d = smax(d, -d_hole(PX), .16); return smax(d, -cone(PX, (0, 49.95, 51.5), (0, 49.35, 49.4), .10, .10), .16)


def d_parts(P):
    """Słownik odległości do części ciała (P z x >= 0)."""
    fr, pf = d_front(P); hi, ph = d_hind(P)
    return dict(tulow=TRUNK(P), szyja=NECK(P), glowa=d_head(P), zuchwa=JAW(P), przod=fr, tyl=hi, ogon=d_tail(P), pod=np.minimum(pf, ph),
                podbrzusze=cone(P, (0, -8.5, 26.0), (0, -13.5, 27.4), 1.5, 1.7))


def d_body(P, ear=True):
    p = d_parts(P)
    d = smin(p["tulow"], p["podbrzusze"], 1.8); d = smin(d, ell(P, (0, 22.8, 35.6), (7.4, 5.9, 7.6), 20), 4); d = smin(d, ell(P, (0, -28.0, 36.5), (4.6, 4.2, 6.0)), 3); d = smin(d, p["szyja"], 5.0); d = smin(d, p["przod"], 4.0); d = smin(d, p["tyl"], 4.5); d = smin(d, p["ogon"], 2.2)
    h = smin(p["glowa"], p["zuchwa"], .5); h = smax(h, -mouth_slab(P), .12)
    h = np.maximum(h, -(np.where(P[..., 1] > 44, d_nose(P, False), 9) + .12))                               # gniazdo nosa
    if ear: h = smin(h, d_ear(P, h), 1.0)
    d = smin(d, h, 2.6 * (1 - sm(P[..., 1], 36, 39)) + .05)
    d = smin(d, np.where(p["pod"] < 2, p["pod"], 9), .25)
    e = EYE_C.astype(np.float32); s, u, f = eye_local(P)                                             # oprawa oka
    d = smin(d, np.linalg.norm(P - e, axis=-1) - (EYE_R + .16), .9)
    q = np.sqrt((s / (EYE_HW + .10)) ** 2 + (u / (EYE_HH + .10)) ** 2)
    d = np.where(f > 0, smax(d, (1 - q) * .8, .1), d)
    d = np.maximum(d, -(np.linalg.norm(P - e, axis=-1) - (EYE_R + .02)))
    return np.maximum(d, -P[..., 2])                                                                 # płaskie podeszwy na ziemi


def axes(q=1.0):
    def seg(*s):
        a = [np.arange(l, h, st * q) for l, h, st in s]; return np.concatenate(a).astype(np.float32)
    x = seg((.07 * q, 14.6, .15)); x = np.concatenate([-x[::-1], x]).astype(np.float32)
    return x, seg((-48, -33, .24), (-33, -22, .17), (-22, 14, .25), (14, 23, .17), (23, 30, .24), (30, 50, .14)), seg((-.5, 6, .15), (6, 45, .24), (45, 66, .14))


def evaluate(ax, fn):
    nx = len(ax[0]) // 2; xs = ax[0][nx:]; D = np.empty((nx, len(ax[1]), len(ax[2])), np.float32); yz = np.stack(np.meshgrid(ax[1], ax[2], indexing="ij"), -1)
    for i in range(0, nx, 12):
        s = xs[i:i + 12]; P = np.empty((len(s), *yz.shape[:2], 3), np.float32); P[..., 0] = s[:, None, None]; P[..., 1:] = yz; D[i:i + 12] = fn(P)
    return np.concatenate([D[::-1], D])


def to_mesh(D, ax):
    g = openvdb.FloatGrid(background=5.0); g.copyFromArray(np.clip(D, -5, 5)); V, Q = g.convertToQuads(isovalue=0.0)
    V = np.stack([np.interp(V[:, k], np.arange(len(ax[k])), ax[k]) for k in range(3)], 1).astype(float); Q = Q.astype(int)
    n = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]])
    if (n * V[Q].mean(1)).sum() < 0: Q = Q[:, ::-1]
    return V, Q


def biggest(V, Q):
    """Zostaw największy spójny kawałek siatki."""
    lab = np.arange(len(V))
    while True:
        m = lab[Q].min(1); new = lab.copy()
        for k in range(4): np.minimum.at(new, Q[:, k], m)
        new = new[new]
        if (new == lab).all(): break
        lab = new
    u, c = np.unique(lab, return_counts=True); keep = lab == u[c.argmax()]; mp = np.cumsum(keep) - 1; return V[keep], mp[Q[keep[Q[:, 0]]]]


def vnormals(V, Q):
    n = np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]]); N = np.zeros_like(V)
    for k in range(4): N += np.stack([np.bincount(Q[:, k], n[:, j], len(V)) for j in range(3)], 1)
    return nrm(N)


GQ = 1.6 if args.podglad else 1.0
AX = axes(GQ); GRID = evaluate(AX, d_body); log("pole odleglosci", GRID.shape)
V, Q = biggest(*to_mesh(GRID, AX)); N = vnormals(V, Q); log("cialo: wierzcholki", len(V), "czworokaty", len(Q))

# =================================================================== 3. szkielet, wagi i poza z referencji
def bn(n_, suf):
    """Nazwa kości ze stroną: udo_l, ale lapa_pl / lapa_tp (przednia/tylna + lewa/prawa)."""
    return n_ + suf[1:] if n_ in ("lapa_p", "lapa_t") else n_ + suf


def seg_bones(pre, names, pts, par, suf=""):
    out = []
    for i, n_ in enumerate(names): out.append((bn(n_, suf), par, pts[i], pts[i + 1])); par = bn(n_, suf)
    return out


SPINE = [(0, -19, 42), (0, -7, 43), (0, 5, 42.5), (0, 15, 42.5), (0, 22.5, 48), (0, 29.5, 55), (0, 47.5, 52)]
FL_PTS = [(7.0, 12.5, 45.5), (8.0, 20.5, 33.5), (8.4, 13.0, 25.2), (8.5, 14.5, 9.8), (8.65, 16.3, 4.0), (8.8, 21.8, 1.6)]; FL_N = ["lopatka", "ramie", "przedramie", "srodrecze", "lapa_p"]
HL_PTS = [(6.5, -23.5, 39.0), (7.9, -19.8, 26.0), (8.85, -30.9, 13.4), (9.25, -29.4, 4.4), (9.3, -24.8, 1.6)]; HL_N = ["udo", "podudzie", "srodstopie", "lapa_t"]
EAR_PTS = [(5.8, 29.6, 60.0), (13.3, 26.5, 56.3)]
mirx = lambda pts: [(-a, b, c) for a, b, c in pts]
BONES = [("miednica", None, (0, -19, 42), (0, -28, 41.5))]
BONES += seg_bones("", ["kreg1", "kreg2", "klatka", "szyja1", "szyja2", "glowa"], SPINE, "miednica")
BONES += [("zuchwa", "glowa", (0, 34.5, 50.2), (0, 46.5, 47.6))]
BONES += seg_bones("", [f"ogon{i}" for i in range(1, 6)], [(0, *q) for q in TAIL], "miednica")
for suf, f_ in (("_p", lambda q: q), ("_l", mirx)):      # _p - prawa strona psa (x > 0), _l - lewa
    BONES += seg_bones("", ["ucho"], f_(EAR_PTS), "glowa", suf)
    BONES += seg_bones("", FL_N, f_(FL_PTS), "klatka", suf); BONES += seg_bones("", HL_N, f_(HL_PTS), "miednica", suf)
BN = [b[0] for b in BONES]; BI = {n_: i for i, n_ in enumerate(BN)}


def arc(P, pts):
    """Droga wzdłuż łamanej (najbliższy odcinek) i granice stawów."""
    pts = np.array(pts, float); best = np.full(len(P), 1e9); T = np.zeros(len(P)); s0 = 0; J = [0]
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]; L = np.linalg.norm(b - a); d = (b - a) / L; h = np.clip((P - a) @ d, 0, L); q = np.linalg.norm(P - a - h[:, None] * d, axis=1)
        m = q < best; best[m] = q[m]; T[m] = (s0 + h)[m]; s0 += L; J.append(s0)
    return T, J


def chain_w(T, J, r):
    """Wagi kości łańcucha: płynne przejścia w stawach (r - pół-szerokość przejścia)."""
    st = np.stack([np.ones(len(T))] + [sm(T, J[i] - r[i - 1], J[i] + r[i - 1]) for i in range(1, len(J) - 1)] + [np.zeros(len(T))], 1); return np.clip(st[:, :-1] - st[:, 1:], 0, 1)


EAR_KD = kdtree.KDTree(EAR_S.shape[0] * EAR_S.shape[1])
for i_, p_ in enumerate(EAR_S.reshape(-1, 3)): EAR_KD.insert(p_, i_)
EAR_KD.balance()


def ear_param(PA):
    """k (0..6 wzdłuż ucha), odległość od ucha i kierunek ku czubkowi dla punktów z |x|."""
    k = np.zeros(len(PA)); d = np.full(len(PA), 9.0); T = np.zeros((len(PA), 3)); side = np.zeros(len(PA))
    m = np.nonzero((PA[:, 0] > 4) & (PA[:, 1] > 22) & (PA[:, 1] < 36) & (PA[:, 2] > 53))[0]
    for i in m:
        c, j, q = EAR_KD.find(PA[i]); u = j // EAR_S.shape[1]; k[i] = EAR_K[u]; d[i] = q; T[i] = EAR_T[u]; side[i] = (PA[i] - np.array(c)) @ EAR_N[u]
    return k, d, T, side


def groups(P):
    """Miękki podział na części: tułów, szyja, głowa, noga przednia, tylna, ogon (P z |x|)."""
    p = d_parts(P.astype(np.float32)); D_ = np.stack([np.minimum(p["tulow"], p["podbrzusze"]), p["szyja"], np.minimum(p["glowa"], p["zuchwa"]), p["przod"], p["tyl"], p["ogon"]], 1).astype(float)
    w = np.exp(-np.clip(D_ - D_.min(1, keepdims=True), 0, 40) / 1.3); return w / w.sum(1, keepdims=True), p


def weights(P):
    PA = np.c_[np.abs(P[:, 0]), P[:, 1:]]; n_ = len(P); W = np.zeros((n_, len(BN))); G, p = groups(PA); y = P[:, 1]
    def spread(names, w, g):
        for k, nm in enumerate(names): W[:, BI[nm]] += w[:, k] * g
    st = np.stack([np.ones(n_), sm(y, -25, -14), sm(y, -12, -2), sm(y, 0, 10), np.zeros(n_)], 1)
    tn, _ = NECK.frame(P); nk = np.stack([sm(-tn, 4, 13), sm(tn, -13, -4), sm(tn, -5, 5), sm(tn, 5, 14)], 1); nk[:, 1] = np.clip(nk[:, 1] - nk[:, 2], 0, 1); nk[:, 2] = np.clip(nk[:, 2] - nk[:, 3], 0, 1); nk /= nk.sum(1, keepdims=True)
    tr = st[:, :-1] - st[:, 1:]; fwd = sm(y, 16, 28)[:, None] * .5; tr = np.c_[tr * (1 - fwd), fwd]
    spread(["miednica", "kreg1", "kreg2", "klatka", "szyja1"], tr, G[:, 0]); spread(["klatka", "szyja1", "szyja2", "glowa"], nk, G[:, 1]); W[:, BI["glowa"]] += G[:, 2]
    T, J = arc(P, [(0, *q) for q in TAIL]); spread([f"ogon{i}" for i in range(1, 6)], chain_w(T, J, [2.2] * 4), G[:, 5])
    Tf, Jf = arc(PA, FL_PTS); wf = chain_w(Tf, Jf, [4.5, 3.4, 1.8, 1.4]); Th, Jh = arc(PA, HL_PTS); wh = chain_w(Th, Jh, [4.0, 2.2, 1.4])
    up_f = sm(P[:, 2], 48, 30)[:, None]; up_h = sm(P[:, 2], 44, 31)[:, None]                          # górą łopatka i udo trzymają się tułowia
    ek, ed, _, _ = ear_param(PA); ew = np.where(ed < .75, 1, 0) * sm(ek, .25, 1.6)
    for s_, suf in ((P[:, 0] >= 0, "_p"), (P[:, 0] < 0, "_l")):
        spread([bn(n2, suf) for n2 in FL_N], wf * (up_f * .75 + .25), G[:, 3] * s_); W[:, BI["klatka"]] += G[:, 3] * s_ * (1 - up_f[:, 0]) * .75
        spread([bn(n2, suf) for n2 in HL_N], wh * up_h, G[:, 4] * s_); W[:, BI["miednica"]] += G[:, 4] * s_ * (1 - up_h[:, 0])
    W *= (1 - ew)[:, None]
    for s_, suf in ((P[:, 0] >= 0, "_p"), (P[:, 0] < 0, "_l")): W[:, BI["ucho" + suf]] += ew * s_
    zm = np.interp(y, MOUTH[:, 0], MOUTH[:, 1]) + .18 * (1 - (P[:, 0] / 2.4) ** 2)
    j = sm(y, 34.8, 38.0) * np.where(y > 37.2, P[:, 2] < zm, sm(P[:, 2], zm + 1.2, zm - 1.2)); g = W[:, BI["glowa"]] * j; W[:, BI["zuchwa"]] += g; W[:, BI["glowa"]] -= g
    return W / W.sum(1, keepdims=True)


def smooth_field(F, Q, it, nv):
    """Wygładzanie pola po krawędziach siatki."""
    F = F.astype(np.float32); cnt = np.maximum(np.bincount(Q.ravel(), minlength=nv), 1).astype(np.float32)[:, None]; o = np.argsort(Q.ravel(), kind="stable"); q = Q.ravel()[o]
    st = np.nonzero(np.r_[True, q[1:] != q[:-1]])[0]; ids = q[st]; fi = o // Q.shape[1]
    for _ in range(it):
        m = F[Q].mean(1); s_ = np.add.reduceat(m[fi], st, axis=0); A = F.copy(); A[ids] = s_ / cnt[ids]; F = A
    return F


SI = lambda n_: max(1, round(n_ * (1.6 / GQ) ** 2))        # liczba wygładzeń niezależna od gęstości siatki
W = smooth_field(weights(V), Q, SI(8), len(V)); m_ = (sm(V[:, 2], 22, 29) * sm(V[:, 1], 23, 17))[:, None]; W = W * (1 - m_) + smooth_field(W, Q, SI(26), len(V)) * m_; W[W < .008] = 0   # bark i udo przechodzą w tułów szeroko
W /= W.sum(1, keepdims=True); log("wagi")


def X3(ax, deg): return Matrix.Rotation(math.radians(deg), 3, Vector(ax))


RX, RY, RZ = (1, 0, 0), (0, 1, 0), (0, 0, 1)             # obrót dodatni wokół x: przód w górę


def solve_pose(rot, pelvis=(0, 0, 0)):
    """rot: {kość: obrót 3x3 w osiach świata} -> macierze skórowania (4x4) i macierze świata kości."""
    M = {}; out = np.zeros((len(BN), 4, 4))
    for i, (n_, par, a, b) in enumerate(BONES):
        P0 = M[par] if par else Matrix.Translation(Vector(pelvis)); R = rot.get(n_, Matrix.Identity(3)).to_4x4(); a = Vector(a)
        M[n_] = P0 @ Matrix.Translation(a) @ R @ Matrix.Translation(-a); out[i] = np.array(M[n_])
    return out


def leg_ik(pts, names, suf, target, meta=0.0, dz=0.0, foot=0.0):
    """Dwa człony nogi ustawiane tak, by łapa trafiła w punkt przesunięty o (dy=target, dz); meta - pochylenie śródstopia/śródręcza."""
    sx = 1 if suf == "_p" else -1; p = [np.array(q, float) * (sx, 1, 1) for q in pts]; a0 = len(pts) - 5 if len(pts) > 5 else 0
    A, B, C, F_ = p[a0], p[a0 + 1], p[a0 + 2], p[a0 + 3]; Rm = np.array(X3(RX, meta)); goal = F_ + (0, target, dz) - Rm @ (F_ - C)
    f = lambda q: A + np.array(X3(RX, q[0])) @ ((B - A) + np.array(X3(RX, q[1])) @ (C - B)); q = np.zeros(2)
    for _ in range(40):
        e = (goal - f(q))[1:]; Jm = np.stack([(f(q + h) - f(q))[1:] / .01 for h in (np.array([.01, 0]), np.array([0, .01]))], 1); q = q + np.clip(np.linalg.lstsq(Jm, e, rcond=None)[0], -8, 8)
    n4 = [bn(names[a0 + i], suf) for i in range(4)]
    return {n4[0]: X3(RX, q[0]), n4[1]: X3(RX, q[1]), n4[2]: X3(RX, meta - q[0] - q[1]), n4[3]: X3(RX, foot - meta)}


# postawa ze zdjęcia z boku: prawe nogi wysunięte do przodu, głowa lekko w lewo; z przodu i z tyłu nogi stoją równo
STEP = {**leg_ik(FL_PTS, FL_N, "_p", 4.8), **leg_ik(HL_PTS, HL_N, "_p", 8.0, meta=20)}
POSES = {
    "bok": {**STEP, "szyja1": X3(RZ, 2), "szyja2": X3(RZ, 2), "glowa": X3(RZ, 1)},
    "od_gory": {**STEP, "ogon1": X3(RX, -24), "ogon2": X3(RX, -8), "ogon4": X3(RX, -6), "szyja1": X3(RZ, 5), "szyja2": X3(RZ, 4), "glowa": X3(RZ, 2)},
    "przod": {"szyja1": X3(RZ, 3) @ X3(RX, -1), "szyja2": X3(RZ, 2.5) @ X3(RX, -.5), "glowa": X3(RZ, 1.5) @ X3(RX, -.5)},
    "tyl": {"ogon1": X3(RX, 14), "ogon2": X3(RX, 10), "ogon3": X3(RX, 14), "ogon4": X3(RX, 18), "ogon5": X3(RX, 20)},
}


def skin(P, W, S_):
    H = np.c_[P, np.ones(len(P))]; out = np.zeros((len(P), 3))
    for k in range(len(BN)):
        m = W[:, k] > 0; out[m] += W[m, k:k + 1] * (H[m] @ S_[k][:3].T)
    return out


SKIN = {k: solve_pose(q) for k, q in POSES.items()}

# =================================================================== 4. maść: rzut referencji na siatkę + poprawki
def load_px(path):
    im = bpy.data.images.load(path); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im)
    return a.reshape(h, w, 4)[::-1, :, :3].astype(float)


def gblur(a, s):
    r_ = int(3 * s); k = np.exp(-.5 * (np.arange(-r_, r_ + 1) / s) ** 2); k /= k.sum()
    for ax_ in (0, 1):
        pad = [(r_, r_) if i == ax_ else (0, 0) for i in range(a.ndim)]; b = np.pad(a, pad, mode="edge"); a = sum(k[i] * np.take(b, np.arange(i, i + a.shape[ax_]), ax_) for i in range(2 * r_ + 1))
    return a


REF = load_px(os.path.join(TU, "referencja.jpg")); RL = lin(REF * 255)
bg = REF.min(2) > .90; red = (REF[..., 0] > .32) & (REF[..., 1] < .52 * REF[..., 0]) & (REF[..., 2] > .38 * REF[..., 1] + .02) & (REF[..., 2] > REF[..., 1] * .85)
OKPX = (~bg & ~red).astype(float)
for x0, y0, x1, y1 in ((225, 1015, 292, 1100), (445, 285, 575, 365), (1540, 180, 1558, 205), (1262, 1150, 1290, 1180), (478, 188, 522, 228), (80, 918, 113, 958), (168, 882, 197, 910), (443, 132, 478, 166), (521, 132, 557, 166), (226, 830, 308, 908)): OKPX[y0:y1, x0:x1] = 0      # zawieszki, klamra, nos
OKPX = (gblur(OKPX, 1.5) > .93).astype(float)


def blurred(s): w = gblur(OKPX, s); return gblur(RL * OKPX[..., None], s) / np.maximum(w, 1e-3)[..., None], w


BL, BW = blurred(2.4); BLH, BWH = blurred(1.3)                # tułów / głowa


def view_colors(v, P, Nn, BL, BW):
    """Kolor z danego ujęcia dla punktów siatki (już w pozie z tego ujęcia) + waga widoczności."""
    uv, _ = project(v, P); L = np.array(VIEWS[v]["loc"], float); d = nrm(L - P); w = np.clip((Nn * d).sum(1) - .12, 0, 1) ** 1.5
    tr_ = BVHTree.FromPolygons(P.tolist(), Q.tolist()); idx = np.nonzero(w > .01)[0]; o = P + Nn * .35
    for i in idx:
        if tr_.ray_cast(o[i], d[i], 400)[0] is not None: w[i] = 0
    x, y = np.clip(uv[:, 0], 0, REF_W - 2), np.clip(uv[:, 1], 0, REF_H - 2); xi, yi = x.astype(int), y.astype(int); fx, fy = (x - xi)[:, None], (y - yi)[:, None]
    c = (BL[yi, xi] * (1 - fx) + BL[yi, xi + 1] * fx) * (1 - fy) + (BL[yi + 1, xi] * (1 - fx) + BL[yi + 1, xi + 1] * fx) * fy
    return c, w * np.clip((BW[yi, xi] - .25) / .5, 0, 1)


PA = np.c_[np.abs(V[:, 0]), V[:, 1:]]; EK, ED, ET, ESIDE = ear_param(PA); isear = ED < .6
CS = np.zeros((len(V), 3)); CW = np.zeros(len(V)); y, z = V[:, 1], V[:, 2]; head = sm(y, 22, 28)
for v_, base in (("bok", 1.0), ("przod", .75), ("tyl", .6), ("od_gory", .75)):
    P_ = skin(V, W, SKIN[v_]); N_ = vnormals(P_, Q); c, w_ = view_colors(v_, P_, N_, BL, BW); c2, _ = view_colors(v_, P_, N_, BLH, BWH); c = c * (1 - head[:, None]) + c2 * head[:, None]
    if v_ == "przod": w_ = w_ * (sm(y, 8, 16) * (1 + 1.6 * head))
    if v_ == "od_gory": w_ = w_ * (1 - sm(y, 26, 30)) * sm(z, 26, 36)
    if v_ == "bok": w_ = w_ * (V[:, 0] < .5)
    if v_ == "tyl": w_ = w_ * (1 - sm(y, -12, -4) * (1 - .8 * head))
    shade = np.clip(.86 + .16 * N_[:, 2:3], .72, 1.05); CS += c / shade * (w_ * base)[:, None]; CW += w_ * base
log("rzut masci: widoczne", round(float((CW > .05).mean()), 3))
# symetria: strona widoczna na zdjęciu z boku uzupełnia drugą
kd = kdtree.KDTree(len(V))
for i in range(len(V)): kd.insert(V[i], i)
kd.balance(); MIR = np.array([kd.find((-a, b, c))[1] for a, b, c in V]); CS = CS + CS[MIR]; CW = CW + CW[MIR]
F = np.c_[CS, CW]; K = np.zeros((len(V), 3)); done = np.zeros(len(V))
for it in (0, 3, 12, 40, 120):                         # dziury (pod pachami, brzuch) wypełnia sąsiedztwo
    F = smooth_field(F, Q, it, len(V)) if it else F; g = np.clip(F[:, 3] / .12, 0, 1) * (1 - done); K += F[:, :3] / np.maximum(F[:, 3:4], 1e-6) * g[:, None]; done += g
K /= np.maximum(done, 1e-3)[:, None]; K[done < .02] = lin((176, 132, 88))
# białe tło i odblaski na krawędziach zdjęcia bielą łapy i policzki: jasna sierść nie może być mniej nasycona niż prawdziwa
_g = groups(PA)[0]; leg = (_g[:, 3] + _g[:, 4]) * sm(z, 36, 26); mz = sm(y, 39.5, 43); lit = sm(K @ np.array([.3, .55, .15]), .05, .13)
K[:, 0] = np.minimum(K[:, 0], .66 - .08 * leg)
for ch, body_, leg_, muz_ in ((1, .665, .63, .85), (2, .41, .35, .68)): cap = (body_ * (1 - leg) + leg_ * leg) * (1 - mz) + muz_ * mz; K[:, ch] = np.minimum(K[:, ch], K[:, 0] * (cap * lit + .93 * (1 - lit)))


def paint(col, mask, k=1.0):
    global K
    m = np.clip(mask * k, 0, 1)[:, None]; K = K * (1 - m) + lin(col) * m


def blob(c, r_): return np.exp(-(((PA - np.array(c)) / np.array(r_)) ** 2).sum(1))


inner = isear & (ESIDE < 0); zmv = np.interp(y, MOUTH[:, 0], MOUTH[:, 1]) + .18 * (1 - (V[:, 0] / 2.4) ** 2); ax_ = np.abs(V[:, 0])
paint((140, 86, 48), isear & ~inner, .9); paint((78, 54, 42), (isear & ~inner) * sm(EK, 2.4, 4.6), .9); paint((82, 54, 44), inner, .85); paint((170, 116, 72), inner * sm(EK, 1.5, .5), .7)
er_ = np.linalg.norm(PA - EYE_C, axis=1); paint((196, 152, 106), sm(er_, 3.2, 2.2), .65); paint((222, 164, 116), blob((3.3, 38.8, 58.7), (1.5, 2.0, .75)), .85); paint((112, 90, 70), blob((6.3, 34.6, 58.6), (1.5, 2.6, 1.7)), .60); paint((58, 44, 38), sm(er_, 1.86, 1.58), .85); paint((198, 154, 106), blob((5.0, 35.6, 56.6), (.9, 1.2, 1.0)), .8); paint((74, 56, 46), blob((2.1, 39.6, 55.6), (.55, .7, .5)), .8)     # brwi, oprawa oka, kącik
paint((44, 36, 34), blob((6.0, 32.0, 55.1), (2.0, 2.6, .85)), .95)                                     # ciemna smuga za okiem
paint((70, 54, 44), np.exp(-((ax_ - .25) / .55) ** 2 - ((y - 36.8) / 2.6) ** 2) * sm(z, 58, 60), .85); paint((96, 74, 56), np.exp(-((ax_ - 3.4) / 1.1) ** 2 - ((y - 34.5) / 2.0) ** 2) * sm(z, 58, 60), .6)   # smugi na czole
paint((66, 50, 42), np.exp(-((ax_ - 1.0) / 1.0) ** 2 - ((y - 46.4) / 1.7) ** 2) * sm(z, 51.5, 53), .55)  # ciemny grzbiet kufy przy nosie
paint((196, 186, 172), np.exp(-((y - 45.5) / 2.6) ** 2) * sm(z, 51.6, 50.4) * sm(z, 46, 47), .62)     # siwiejące fafle
paint((60, 48, 44), sm(d_nose(V), .30, .05), .85); paint((170, 118, 78), sm(z, 52, 57) * sm(y, 31, 26) * sm(y, 14, 20), .4)
paint((190, 168, 142), blob((0, 45.4, 46.6), (2.6, 2.6, .9)), .6)                                    # siwa broda
paint((48, 40, 38), np.exp(-((z - zmv - .06) / .27) ** 2) * sm(y, 37.5, 40) * (ax_ < 5), .85)          # ciemne wargi
paint((214, 200, 184), blob((0, 26.6, 26.6), (1.9, 2.6, 2.6)), .75)                                   # biała łatka na piersi
paint((180, 124, 78), sm(y, -21, -29) * sm(z, 14, 20) * sm(z, 47, 40), .40); paint((172, 150, 130), sm(-N[:, 2], .55, .95) * sm(z, 18, 21) * sm(y, 20, 10), .5)                    # jasny spód brzucha
_, _PT = groups(PA); T_t, J_t = arc(V, [(0, *q) for q in TAIL]); ut = T_t / J_t[-1]; tailm = sm(_PT["ogon"], .9, .3) * sm(ut, .10, .22); dors = sm(N[:, 2] - .45 * N[:, 1] * -1 * 0 - N[:, 1] * .6, -.1, .5)
paint((182, 124, 82), tailm, .85); paint((112, 78, 50), tailm * sm(ut, .30, .15), .7); paint((60, 48, 42), tailm * dors, .42); paint((30, 27, 29), tailm * np.exp(-((ut - .36) / .075) ** 2), .95); paint((26, 23, 25), tailm * sm(ut, .86, .95), .97)
K[:, 2] = np.minimum(K[:, 2], K[:, 1] * .90); lum = K.mean(1); log("masc gotowa, srednia", srgb(K.mean(0)).round(2))

# =================================================================== 5. sierść: pola kierunku i długości, potem włosy
G6, PRT = groups(PA); TT = nrm(np.gradient(TAILC, axis=0)); ti = np.clip((ut * 24).round().astype(int), 0, 24)
sx = np.sign(V[:, 0]); o1 = np.ones(len(V)); vec = lambda a, b, c: np.stack([a * o1, b * o1, c * o1], 1)
side_ = 1 - np.abs(N[:, 2])
D_tul = vec(0, -1, -.12 - .55 * side_ * sm(z, 47, 38)); q_ = sm(y, 20, 27)[:, None]; D_tul = D_tul * (1 - q_) + vec(-sx * .15, -.25, -1) * q_
D_szy = vec(0, -NECK_A[0], -NECK_A[1]) + vec(0, -.25, -.1) * sm(z, 48, 56)[:, None]
D_glo = vec(sx * .10, -1, -.25 * side_)
muz = sm(y, 40.5, 43.5); D_glo += vec(sx * .25, 0, -.75) * (muz * sm(z, 53, 50.5))[:, None]; D_glo += vec(0, .2, -.9) * (sm(z, 48.6, 47.2) * sm(y, 38, 42))[:, None]
D_glo += vec(sx * .35, .15, .55) * (np.exp(-((y - 41.5) / 2.2) ** 2 - (V[:, 0] / 2.2) ** 2) * sm(z, 54, 57))[:, None]                                    # włosy stawiające się na stopie czołowym
el = PA - EYE_C; er = np.linalg.norm(el, axis=1); rad = nrm(el - (el @ EYE_F)[:, None] * EYE_F); rad[:, 0] *= np.where(sx == 0, 1, sx); D_glo += rad * (1.3 * np.exp(-(er / 2.0) ** 4))[:, None]
up_ = sm(z, 22, 34)[:, None]; paw = sm(z, 5.0, 3.0)[:, None]; D_prz = vec(sx * .05, -.18, -1) * (1 - up_) + vec(0, -.55, -1) * up_; D_prz = D_prz * (1 - paw) + vec(0, 1, -.55) * paw
D_tyl = vec(0, -.45, -1); shin = (sm(z, 26, 22) * sm(z, 11, 14))[:, None]; D_tyl = D_tyl * (1 - shin) + vec(sx * .06, -.62, -.78) * shin; D_tyl = D_tyl * (1 - paw) + vec(0, 1, -.55) * paw
D_ogo = TT[ti]
DIR = sum(nrm(d) * G6[:, i:i + 1] for i, d in enumerate((D_tul, D_szy, D_glo, D_prz, D_tyl, D_ogo)))
et = ET.copy(); et[:, 0] *= np.where(sx == 0, 1, sx); eb = (isear * 1.0)[:, None]; DIR = DIR * (1 - eb) + (et + vec(0, -.25, 0)) * eb
NS_ = nrm(smooth_field(N, Q, 6, len(V)).astype(float))
wob = np.array([noise.noise_vector(Vector(p) * .16) for p in V]); wob2 = np.array([noise.noise_vector(Vector(p) * .45 + Vector((7, 3, 1))) for p in V])
DIR = nrm(DIR) + (wob * .55 + wob2 * .22) * (1 - .5 * muz[:, None]) * (1 - .6 * eb); DIR = nrm(smooth_field(DIR - (DIR * N).sum(1, keepdims=True) * N, Q, 3, len(V)).astype(float)); DIR = nrm(DIR - (DIR * N).sum(1, keepdims=True) * N)

LEN = np.stack([1.9 + .5 * sm(y, 5, 14) + .5 * sm(-N[:, 2], .3, .9) + .5 * q_[:, 0], 2.6 * o1, 1.25 * o1, .95 + 1.0 * up_[:, 0], 1.0 + 1.2 * up_[:, 0], 3.1 + .9 * np.sin(math.pi * np.clip(ut, 0, 1)) + .8 * sm(ut, .8, 1)], 1)
LEN[:, 2] += 1.15 * sm(y, 36, 31) + .5 * sm(z, 51, 48) * sm(y, 40, 35) - .55 * muz * sm(z, 49.8, 51.5) - .35 * sm(z, 57, 60) * sm(y, 34, 38) + .8 * np.exp(-((z - 47.2) / 1.0) ** 2) * sm(y, 47.6, 45.5) * sm(y, 37, 39.5)
LEN[:, 4] += 1.0 * np.exp(-((y + 30.5) / 2.5) ** 2) * sm(z, 24, 28) * sm(z, 42, 38)                   # portki
LEN[:, 5] *= 1 + .35 * sm(-N[:, 2], -.2, .8)                                                          # ogon dłuższy od spodu
LEN[:, 3:5] *= (1 - .40 * paw)
LN = (LEN * G6).sum(1); LN *= 1 - .74 * np.exp(-(er / 1.95) ** 6); LN *= 1 - .5 * np.exp(-((z - zmv - .1) / .35) ** 2 - (V[:, 0] / 1.4) ** 2) * sm(y, 38, 41); LN *= .35 + .65 * sm(d_nose(V, False), 0, 1.1); LN = LN * (1 - eb[:, 0]) + eb[:, 0] * np.where(inner, 1.1 - .6 * sm(EK, 2, 4), .55 + .6 * sm(EK, 1.6, .5))
LN *= 1 + .16 * wob[:, 0] * 2
LIFT = np.radians(14 * o1 + 9 * G6[:, 1] + 13 * G6[:, 5] * (1 - 1.5 * sm(ut, .68, .95)) + 4 * G6[:, 2] - 5 * (G6[:, 3] + G6[:, 4]) * (1 - up_[:, 0]) + 16 * np.exp(-((y - 41.2) / 1.6) ** 2 - (V[:, 0] / 3) ** 2) * sm(z, 56, 58))
WAVE = np.clip(.27 * G6[:, 0] + .24 * G6[:, 1] + .10 * G6[:, 4] + .05, 0, .27) * (1 - eb[:, 0]) * (1 - .8 * muz)

m_ = sm(z, 20, 25) * sm(z, 42, 36) * sm(ut, .05, 0); LNS = LN * (1 - m_) + smooth_field(LN[:, None], Q, SI(40), len(V))[:, 0] * m_      # na przejściu tułów-nogi długość zmienia się płynnie
TIP = sm(ut, .84, .97) * G6[:, 5]

# --- maski: gdzie włosów nie ma
nose_m = d_nose(V, False) < .06
pad_m = (PRT["pod"] < .10) & (N[:, 2] < -.35) | (ell(PA, (8.4, 12.95, 7.4), (.62, .5, .75)) < .05)
eye_q = np.sqrt((eye_local(PA)[0] / (EYE_HW + .15)) ** 2 + (eye_local(PA)[1] / (EYE_HH + .13)) ** 2); eye_m = (eye_q < 1) & (eye_local(PA)[2] > 0) & (er < 2.4)
mouth_in = (ax_ < np.interp(y, [37, 40, 43.5, 45.6, 47], [3.4, 2.5, 1.9, 1.4, .5])) & (y > 36.9) & (y < 47.6) & (np.abs(z - zmv) < .30) & (np.abs(N[:, 2]) > .6)
tn_, hn_ = NECK.frame(V); STRAP = 1.30; collar_m = (np.abs(tn_) < STRAP - .12) & (G6[:, 1] + G6[:, 0] > .35) & (y > 10)
DENS = np.where(nose_m | pad_m | eye_m | mouth_in | collar_m | (z < .12), 0, 1.0)
DENS *= 1 + 1.3 * G6[:, 2] + 1.0 * eb[:, 0] + .9 * (G6[:, 3] + G6[:, 4]) * (1 - up_[:, 0]) + .5 * G6[:, 5]; DENS = np.where(inner, DENS * .7, DENS)


def tri(P, ax=None):
    """Interpolacja trójliniowa pola odległości + gradient."""
    ax = ax or AX; i = []; f = []
    for k in range(3):
        j = np.clip(np.searchsorted(ax[k], P[:, k]) - 1, 0, len(ax[k]) - 2); i.append(j); f.append(np.clip((P[:, k] - ax[k][j]) / (ax[k][j + 1] - ax[k][j]), 0, 1))
    c = lambda a, b, d: GRID[i[0] + a, i[1] + b, i[2] + d]; x_, y_, z_ = f
    c00 = c(0, 0, 0) * (1 - x_) + c(1, 0, 0) * x_; c10 = c(0, 1, 0) * (1 - x_) + c(1, 1, 0) * x_; c01 = c(0, 0, 1) * (1 - x_) + c(1, 0, 1) * x_; c11 = c(0, 1, 1) * (1 - x_) + c(1, 1, 1) * x_
    return (c00 * (1 - y_) + c10 * y_) * (1 - z_) + (c01 * (1 - y_) + c11 * y_) * z_


def grad(P, h=.12): return nrm(np.stack([tri(P + np.eye(3)[k] * h) - tri(P - np.eye(3)[k] * h) for k in range(3)], 1))


# --- obroża: promień skóry w płaszczyźnie obroży
NB = np.array([0, -NECK_A[1], NECK_A[0]]) / math.hypot(*NECK_A); NAX = np.array([0, *NECK_A]) / math.hypot(*NECK_A); NO = np.array([0, *NECK_O]); NPH = 360
phi_c = np.linspace(-math.pi, math.pi, NPH, endpoint=False)


def ring_radius(t):
    r_ = np.full(NPH, 4.0); d = np.cos(phi_c)[:, None] * np.array([1.0, 0, 0]) + np.sin(phi_c)[:, None] * NB
    for _ in range(60): r_ -= np.clip(tri(NO + NAX * t + d * r_[:, None]), -1, 1) * .7
    k = np.exp(-.5 * (np.arange(-20, 21) / 7) ** 2); return np.convolve(np.r_[r_[-20:], r_, r_[:20]], k / k.sum(), "valid")


RC = [ring_radius(t) + .12 for t in (-STRAP, 0, STRAP)]


def collar_r(ph, t):
    a = [np.interp(ph, np.r_[phi_c, math.pi], np.r_[q, q[0]]) for q in RC]; u = np.clip(t / STRAP, -1, 1); return a[1] + np.where(u > 0, u * (a[2] - a[1]), -u * (a[0] - a[1]))


def collar_co(P): q = P - NO; t = q @ NAX; h = q @ NB; return t, np.hypot(q[:, 0], h), np.arctan2(h, q[:, 0])


BUCK, RINGP = math.radians(-125), math.radians(-105)     # klamra po lewej z przodu, kółko niemal na środku


def SAT(c, k=.22):
    """Lekkie podbicie nasycenia (połyski włosów i białe studio odbarwiają maść)."""
    g = c.mean(1, keepdims=True); return np.clip((g + (c - g) * (1 + k)) / np.maximum(c, 1e-4), .2, 2.5)


def grow(n_hair, K_, dens, lscale=1.0, seed=0, ng=21000, studio=True):
    """Rozsiewa i układa włosy. Zwraca punkty (n, K_, 3), ścianę i UV zaczepu, kolory nasady i końca."""
    rng = np.random.default_rng(100 + seed); a_ = np.linalg.norm(np.cross(V[Q[:, 2]] - V[Q[:, 0]], V[Q[:, 3]] - V[Q[:, 1]]), axis=1) / 2
    pr_ = a_ * dens[Q].min(1); f = rng.choice(len(Q), n_hair, p=pr_ / pr_.sum()); b = rng.random((n_hair, 2)) * .98 + .01
    w4 = np.stack([(1 - b[:, 0]) * (1 - b[:, 1]), b[:, 0] * (1 - b[:, 1]), b[:, 0] * b[:, 1], (1 - b[:, 0]) * b[:, 1]], 1)
    at = lambda F_: (F_[Q[f]] * (w4[..., None] if F_.ndim > 1 else w4)).sum(1)
    R0 = at(V); n0 = nrm(at(NS_)); d0 = at(DIR); d0 = nrm(d0 - (d0 * n0).sum(1, keepdims=True) * n0); tip_ = np.clip(at(TIP), 0, 1)[:, None]; d0 = nrm(d0 * (1 - tip_) + at(D_ogo) * tip_ * 1.5); L = at(LNS if studio else LN) * lscale * np.clip(rng.normal(1, .17, n_hair), .45, 1.5); lf = at(LIFT) * rng.uniform(.6, 1.3, n_hair); wv = at(WAVE)
    if studio:                                             # w studio sierść gładsza: na twarzy krótka i przylegająca, na piersi mniej puszysta
        hy, hx = R0[:, 1], np.abs(R0[:, 0]); face = at(G6[:, 2]) * sm(hy, 33, 37); L *= 1 - .30 * face * sm(R0[:, 2], 48.5, 50.5); lf *= .72 - .22 * face; L *= 1 - .12 * at(G6[:, 0]) * sm(hy, 8, 16)
    # kosmyki: każdy włos dąży do osi najbliższego kosmyka
    kd_ = kdtree.KDTree(ng)
    for i in range(ng): kd_.insert(R0[i], i)
    kd_.balance(); cl = np.array([kd_.find(p)[1] for p in R0]); off = R0 - R0[cl]; off -= (off * n0).sum(1, keepdims=True) * n0; off *= np.minimum(1, 1.0 / np.maximum(np.linalg.norm(off, axis=1), 1e-6))[:, None]
    ck = rng.uniform(.55, 1.0, ng)[cl] * (np.linalg.norm(R0 - R0[cl], axis=1) < 1.6) * (1 - .75 * at(eb[:, 0])); jd = rng.normal(0, .075, (ng, 1))[cl] + rng.normal(0, .035, (n_hair, 1)); la = np.cross(n0, d0); d0 = nrm(d0 + la * jd); la = np.cross(n0, d0)
    # skracanie przed obrożą
    t0, r0, ph0 = collar_co(R0); near = (r0 < 12) & (t0 > 0) & (t0 < 6); dt = -(d0 @ NAX); room = np.maximum(t0 - STRAP, 0) / np.maximum(dt, .15) + rng.uniform(.05, .8, n_hair) ** 1.3 * (.5 + (2.6 if studio else 1.1) * sm(np.sin(ph0), -.2, .7))
    L = np.where(near & (dt > .05), np.minimum(L, room), L)
    u = np.linspace(0, 1, K_); P_ = np.empty((n_hair, K_, 3)); P_[:, 0] = R0 - n0 * .05; ph_ = (R0 @ np.array([.9, 1.35, .8])) * 1.1 + 2.5 * at(wob[:, 1]) + rng.normal(0, .16, ng)[cl] + rng.normal(0, .10, n_hair); fr = rng.uniform(.93, 1.07, ng)[cl]
    lat = lambda s: (np.sin(2 * math.pi * s * fr * np.clip(L / 2, .5, 1.6) + ph_) - np.sin(ph_)) * wv * L * .42
    for k in range(1, K_):
        s = (u[k] + u[k - 1]) / 2; an = lf * (1.7 - 1.5 * s); st = L * (u[k] - u[k - 1]); P_[:, k] = P_[:, k - 1] + (d0 * np.cos(an)[:, None] + n0 * np.sin(an)[:, None]) * st[:, None]
    for k in range(1, K_): P_[:, k] += la * lat(u[k])[:, None] - off * (ck * u[k] ** 1.4)[:, None]
    hang = np.clip(L - 2.6, 0, 3) * .16
    for k in range(1, K_): P_[:, k, 2] -= hang * u[k] ** 2
    # nad skórą: pole odległości wypycha włosy na zewnątrz
    lay = rng.uniform(.25, 1, n_hair) * np.clip(L * .20, .06, .55)
    for k in range(1, K_):
        for _ in range(2):
            d = tri(P_[:, k]); need = (.04 + lay * min(1, u[k] * 2)) - d; m = need > 0
            if m.any(): P_[m, k] += grad(P_[m, k]) * np.minimum(need[m], .8)[:, None]
    # nad obrożą, nie przez nią
    for k in range(1, K_):
        t, r_, ph = collar_co(P_[:, k]); rc = collar_r(ph, t); m = (np.abs(t) < STRAP + .15) & (r_ < rc + .42) & (r_ > rc - 3) & (P_[:, k, 1] > 14)
        if m.any(): q = P_[m, k] - NO; ax2 = np.outer(q @ NAX, NAX); P_[m, k] = NO + ax2 + (q - ax2) * ((rc[m] + .30 + .16 * rng.random(m.sum())) / r_[m])[:, None]
    # oczy: włosy omijają szparę powiekową
    for sg in (1, -1):
        for k in range(1, K_):
            q = P_[:, k] * (sg, 1, 1); s_, u_, f_ = eye_local(q); e = np.sqrt((s_ / (EYE_HW + .16)) ** 2 + (u_ / (EYE_HH + .16)) ** 2); m = (e < 1) & (f_ > 0) & (f_ < 4)
            if m.any(): g_ = (1 / np.maximum(e[m], .2) - 1)[:, None]; mv = (EYE_S * s_[m, None] + EYE_U * u_[m, None]) * g_; P_[m, k] += mv * (sg, 1, 1)
    P_[:, 1:, 2] = np.maximum(P_[:, 1:, 2], .03)
    # kolor: średnia z mapy maści rozłożona na jasne i ciemne włosy (umaszczenie "agouti")
    vis = np.array([kd.find(p)[1] for p in P_[:, K_ // 2 + 1]]); c = np.maximum(.8 * K[vis] + .2 * at(K), .004); lm = c @ np.array([.3, .55, .15]); dk = lin((25, 21, 21)) * rng.uniform(.6, 1.5, n_hair)[:, None]; ld = dk @ np.array([.3, .55, .15])
    ear_ = at(eb[:, 0]); leg_ = at((G6[:, 3] + G6[:, 4]) * (1 - up_[:, 0])); hd_ = at(G6[:, 2])
    if studio:                                             # korekta tylko dla cieniowania włosów w Cycles: wielokrotne rozpraszanie spłaszcza i odbarwia maść
        lm = c @ np.array([.3, .55, .15]); c = c * (np.clip(lm / .27, .03, 1.12) ** (.26 + .22 * hd_))[:, None]; kol = np.clip((1 - c[:, 2:] / np.maximum(c[:, :1], 1e-3)) / .55, 0, 1) ** 1.5; c = np.clip(c * SAT(c, .16) * (np.array([1.24, .915, .79]) * kol + np.array([1.10, 1.07, .98]) * (1 - kol)) * (1 - .30 * ear_)[:, None], .004, .88); dk = dk * np.array([.76, .88, .76])
    hd_ = at(G6[:, 2]); lm = c @ np.array([.3, .55, .15]); pd = np.clip((.25 - lm) / .24, 0, .88) * .92 * (1 - .9 * ear_) * (1 - .6 * leg_) * (1 - .55 * hd_); li = np.maximum((c - dk * pd[:, None]) / (1 - pd)[:, None], c * .8); isd = (rng.random(ng)[cl] * .45 + rng.random(n_hair) * .55) < pd * .9 + (.02 if studio else -.05)
    var = np.exp(rng.normal(0, .16, n_hair) + rng.normal(0, .13, ng)[cl])[:, None]; tint = 1 + rng.normal(0, .05, (n_hair, 1)) * np.array([[.4, 0, -1.0]])
    ca = np.where(isd[:, None], dk * 1.0, li * var * tint); cb = np.where(isd[:, None], dk * .8, ca * rng.uniform(.95, 1.35, n_hair)[:, None])
    agu = (~isd) & (rng.random(n_hair) < np.clip(pd * 1.1, 0, .6)); cb[agu] = dk[agu]                # ciemne końcówki
    return P_, f, b, np.clip(ca, .002, .9), np.clip(cb, .002, .95), L


# =================================================================== 6. materiały
class NT:
    def __init__(s, name):
        s.mat = bpy.data.materials.new(name)
        if not s.mat.node_tree: s.mat.use_nodes = True
        s.t = s.mat.node_tree; s.t.nodes.clear(); s.x = 0

    def n(s, typ, ins=None, **pr):
        nd = s.t.nodes.new(typ); s.x += 40; nd.location = (s.x, -s.x % 700)
        for k, v in pr.items(): setattr(nd, k, v)
        for k, v in (ins or {}).items():
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, nd.inputs[k])
            else: nd.inputs[k].default_value = v
        return nd

    def math(s, op, a, b=0.0): return s.n("ShaderNodeMath", {0: a, 1: b}, operation=op).outputs[0]
    def noise(s, v, sc, det=4, ro=.55): return s.n("ShaderNodeTexNoise", {"Vector": v, "Scale": sc, "Detail": det, "Roughness": ro}).outputs[0]
    def ramp(s, f, a, b, c=0., d=1.): return s.n("ShaderNodeMapRange", {0: f, 1: a, 2: b, 3: c, 4: d}, interpolation_type="SMOOTHSTEP").outputs[0]
    def attr(s, name, out="Color"): return s.n("ShaderNodeAttribute", attribute_name=name).outputs[out]

    def mix(s, f, a, b, blend="MIX"):
        nd = s.n("ShaderNodeMix", data_type="RGBA", blend_type=blend)
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket): s.t.links.new(v, nd.inputs[i])
            else: nd.inputs[i].default_value = v if i == 0 else (*v, 1)
        return nd.outputs[2]

    def done(s, bumps=(), **ins):
        nr = None
        for h, dist, st in bumps:
            b = s.n("ShaderNodeBump", {"Height": h, "Distance": dist, "Strength": st})
            if nr: s.t.links.new(nr, b.inputs["Normal"])
            nr = b.outputs[0]
        p = s.n("ShaderNodeBsdfPrincipled", {k.replace("_", " "): v for k, v in ins.items()})
        if nr: s.t.links.new(nr, p.inputs["Normal"])
        s.t.links.new(p.outputs[0], s.n("ShaderNodeOutputMaterial").inputs[0]); return s.mat


def mat_skin():
    m = NT("Skora"); c = m.attr("kolor"); bare = m.attr("nagie", "Fac"); o = m.n("ShaderNodeTexCoord").outputs["Object"]
    col = m.mix(bare, m.mix(1.0, c, (.40, .39, .40), "MULTIPLY"), tuple(lin((44, 37, 36))))
    return m.done(bumps=((m.noise(o, 420, 3), .0006, .5),), Base_Color=col, Roughness=m.ramp(bare, 0, 1, .75, .5), Specular_IOR_Level=.3)


def mat_hair():
    m = NT("Siersc"); s = m.n("ShaderNodeHairInfo").outputs["Intercept"]
    col = m.mix(m.ramp(s, .35, .95), m.attr("ka"), m.attr("kb")); root = m.ramp(s, 0, .40, .42, 1.0); col = m.mix(1.0, col, m.n("ShaderNodeCombineColor", {0: root, 1: root, 2: root}).outputs[0], "MULTIPLY")
    h = m.n("ShaderNodeBsdfHairPrincipled", {"Color": col, "Roughness": .42, "Radial Roughness": .55, "Coat": .0, "IOR": 1.42, "Random Roughness": .25}); h.parametrization = "COLOR"
    m.t.links.new(h.outputs[0], m.n("ShaderNodeOutputMaterial").inputs[0]); return m.mat


def mat_nose():
    m = NT("Nos"); o = m.n("ShaderNodeTexCoord").outputs["Object"]; vo = m.n("ShaderNodeTexVoronoi", {"Vector": o, "Scale": 520}, feature="DISTANCE_TO_EDGE").outputs[0]
    col = m.mix(m.ramp(m.noise(o, 60, 4), .35, .7), tuple(lin((8, 7, 8))), tuple(lin((19, 17, 18)))); col = m.mix(m.attr("dziurka", "Fac"), col, (.002, .0015, .0015))
    return m.done(bumps=((m.ramp(vo, 0, .22), .0004, .30), (m.noise(o, 260, 3), .0004, .3)), Base_Color=col, Roughness=m.ramp(m.noise(o, 110, 3), .3, .7, .34, .46), Specular_IOR_Level=.34, Coat_Weight=.12, Coat_Roughness=.22)


def mat_eye():
    m = NT("Oko"); a = m.attr("kat", "Fac"); z_ = m.attr("azymut", "Vector"); fib = m.noise(z_, 9, 5, .7)
    iris = m.mix(m.ramp(fib, .3, .7), tuple(lin((52, 27, 14))), tuple(lin((104, 58, 30)))); iris = m.mix(m.ramp(a, .74, .95), iris, tuple(lin((16, 9, 7)))); iris = m.mix(m.ramp(a, .60, .38), iris, tuple(lin((30, 16, 10))))
    c = m.mix(m.ramp(a, .31, .35), (.002, .0015, .0015), iris); c = m.mix(m.ramp(a, .95, 1.03), c, tuple(lin((38, 28, 25))))
    return m.done(Base_Color=c, Roughness=.5, Specular_IOR_Level=.0, IOR=1.4, Coat_Weight=.25, Coat_Roughness=.008, Coat_IOR=1.5)


def simple(name, col, rough, metal=0., spec=.5, bump=None, **kw):
    m = NT(name); o = m.n("ShaderNodeTexCoord").outputs["Object"]; b = ((m.noise(o, *bump[:1]), bump[1], bump[2]),) if bump else ()
    return m.done(bumps=b, Base_Color=(*lin(col), 1), Roughness=rough, Metallic=metal, Specular_IOR_Level=spec, **kw)


def mat_web():
    m = NT("Obroza - tasma"); uv = m.n("ShaderNodeSeparateXYZ", {0: m.n("ShaderNodeUVMap", uv_map="UVMap").outputs[0]})      # uv w cm: x - wzdłuż, y - w poprzek
    wv = lambda s_, f: m.math("ABSOLUTE", m.math("SINE", m.math("MULTIPLY", s_, f)))
    a = wv(uv.outputs[0], math.pi / .13); b = wv(uv.outputs[1], math.pi / .17); h = m.math("ADD", m.math("MULTIPLY", a, .8), m.math("MULTIPLY", b, .35))
    e = m.ramp(m.math("ABSOLUTE", uv.outputs[1]), 1.02, 1.12, 0, 1); n_ = m.noise(m.n("ShaderNodeTexCoord").outputs["Object"], 55, 4)
    col = m.mix(m.ramp(h, .1, .9), tuple(lin((88, 13, 15))), tuple(lin((164, 32, 34)))); col = m.mix(m.ramp(n_, .35, .7, 0, .35), col, tuple(lin((146, 40, 42)))); col = m.mix(m.math("MULTIPLY", e, .45), col, tuple(lin((128, 27, 31))))
    return m.done(bumps=((h, .0009, .8),), Base_Color=col, Roughness=.78, Specular_IOR_Level=.25, Sheen_Weight=.15)


M_SKIN, M_HAIR, M_NOSE, M_EYE, M_WEB = mat_skin(), mat_hair(), mat_nose(), mat_eye(), mat_web()
M_LID = simple("Powieka", (30, 23, 22), .58, spec=.22, bump=(300, .0004, .5)); M_CLAW = simple("Pazur", (52, 44, 42), .38, spec=.5, bump=(90, .0006, .3))
M_PLAST = simple("Klamra - czarny plastik", (24, 24, 26), .42, bump=(700, .0002, .3)); M_METAL = simple("Metal", (150, 142, 134), .27, 1.0, bump=(500, .0001, .3)); M_TAG = simple("Zawieszka", (136, 126, 116), .36, 1.0, bump=(420, .0002, .4))

# =================================================================== 7. składanie: szkielet i siatki
DOG = bpy.data.collections.new("Pies"); scene.collection.children.link(DOG); SET = bpy.data.collections.new("Studio"); scene.collection.children.link(SET)
ad = bpy.data.armatures.new("Szkielet"); ad.display_type = "OCTAHEDRAL"; ARM = bpy.data.objects.new("Szkielet", ad); DOG.objects.link(ARM); ARM.show_in_front = True
bpy.context.view_layer.objects.active = ARM; bpy.ops.object.mode_set(mode="EDIT")
for nme, par, a, b in BONES:
    e = ad.edit_bones.new(nme); e.head = Vector(a) * CM; e.tail = Vector(b) * CM
    if par: e.parent = ad.edit_bones[par]
bpy.ops.object.mode_set(mode="OBJECT")


def set_pose(rot, pelvis=(0, 0, 0)):
    for n_, par, a, b in BONES:
        pb = ARM.pose.bones[n_]; r_ = pb.bone.matrix_local.to_3x3(); pb.rotation_mode = "QUATERNION"; R = rot.get(n_, Matrix.Identity(3)); pb.rotation_quaternion = (r_.inverted() @ R @ r_).to_quaternion()
        pb.location = (r_.inverted() @ Vector(pelvis)) * CM if par is None else (0, 0, 0)
    bpy.context.view_layer.update()


def bind(ob, WM):
    """WM: macierz wag (n, kości) albo słownik {kość: waga} dla części sztywnych."""
    n_ = len(ob.data.vertices)
    if isinstance(WM, dict):
        for b, w in WM.items(): ob.vertex_groups.new(name=b).add(list(range(n_)), w, "REPLACE")
    else:
        for k, nm in enumerate(BN):
            idx = np.nonzero(WM[:, k] > .008)[0]
            if not len(idx): continue
            g_ = ob.vertex_groups.new(name=nm); w = np.round(WM[idx, k], 2)
            for v_ in np.unique(w): g_.add(idx[w == v_].tolist(), float(v_), "REPLACE")
    md = ob.modifiers.new("Szkielet", "ARMATURE"); md.object = ARM; ob.parent = ARM; return ob


def add_mesh(name, V_, F_, mat, WM=None, uv=None, col=None):
    me = bpy.data.meshes.new(name); me.from_pydata((np.asarray(V_) * CM).tolist(), [], F_.tolist() if hasattr(F_, "tolist") else F_); me.materials.append(mat); me.shade_smooth()
    if uv is not None: me.uv_layers.new(name="UVMap").data.foreach_set("uv", np.asarray(uv, np.float32).ravel())
    me.update(); o = bpy.data.objects.new(name, me); (col or DOG).objects.link(o)
    return bind(o, WM) if WM is not None else o


def fattr(me, name, data, typ="FLOAT", dom="POINT"):
    a = me.attributes.new(name, typ, dom); a.data.foreach_set("value" if typ == "FLOAT" else "vector" if typ == "FLOAT_VECTOR" else "color", np.asarray(data, np.float32).ravel()); return a


rgba = lambda c: np.c_[c, np.ones(len(c))]
GC = math.ceil(math.sqrt(len(Q)))                       # każda ściana ma własną komórkę UV - zaczep włosów jest jednoznaczny
fi = np.arange(len(Q)); org = np.stack([fi % GC, fi // GC], 1) / GC; UVH = org[:, None] + np.array([(.1, .1), (.9, .1), (.9, .9), (.1, .9)]) / GC
BODY = add_mesh("Cialo", V, Q, M_SKIN, W); me = BODY.data; me.uv_layers.new(name="UV_wlosy").data.foreach_set("uv", UVH.astype(np.float32).ravel())
fattr(me, "kolor", rgba(K), "BYTE_COLOR"); bare = np.clip(nose_m * 1.0 + pad_m + mouth_in * .8 + (eye_q < 1.12) * (er < 2.4) * .9, 0, 1)
fattr(me, "nagie", smooth_field(bare[:, None], Q, 1, len(V))[:, 0]); BODY.add_rest_position_attribute = True


def add_hair(name, P_, f, b, ca, cb, rad_, taper=.75):
    n_, k_ = P_.shape[:2]; cd = bpy.data.hair_curves.new(name); cd.add_curves([k_] * n_); cd.attributes["position"].data.foreach_set("vector", (np.round(P_ * CM * 2 ** 17) / 2 ** 17).astype(np.float32).ravel())      # siatka 8 um: plik .blend lepiej się kompresuje
    u = np.linspace(0, 1, k_); r_ = np.broadcast_to(np.asarray(rad_, float).reshape(-1, 1), (n_, 1)) * (1 - taper * u ** 1.6) * CM; fattr(cd, "radius", np.round(r_ * 2 ** 21) / 2 ** 21)
    fattr(cd, "ka", rgba(ca), "BYTE_COLOR", "CURVE"); fattr(cd, "kb", rgba(cb), "BYTE_COLOR", "CURVE")
    a = cd.attributes.new("surface_uv_coordinate", "FLOAT2", "CURVE"); a.data.foreach_set("vector", (np.round((org[f] + (.1 + .8 * b) / GC) * 2 ** 16) / 2 ** 16).astype(np.float32).ravel())
    cd.materials.append(M_HAIR); cd.surface = BODY; cd.surface_uv_map = "UV_wlosy"; o = bpy.data.objects.new(name, cd); DOG.objects.link(o); o.parent = BODY
    md = o.modifiers.new("Sledz skore", "NODES"); md.node_group = FOLLOW; return o


FOLLOW = bpy.data.node_groups.new("Wlosy sledza skore", "GeometryNodeTree")
FOLLOW.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"); FOLLOW.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
_i, _d, _o = [FOLLOW.nodes.new(t_) for t_ in ("NodeGroupInput", "GeometryNodeDeformCurvesOnSurface", "NodeGroupOutput")]; FOLLOW.links.new(_i.outputs[0], _d.inputs[0]); FOLLOW.links.new(_d.outputs[0], _o.inputs[0])

HAIR = []
if not args.bez_wlosow and not args.tylko_gra:
    q_h = .45 if args.podglad else 1.0; rs = 1.4 if args.podglad else 1.0
    P1, f1, b1, a1, c1, L1 = grow(int(560000 * q_h), 7, DENS, seed=1); HAIR.append(add_hair("Siersc", P1, f1, b1, a1, c1, RNG.uniform(.0065, .0105, len(P1)) * rs)); log("siersc", len(P1))
    P2, f2, b2, a2, c2, L2 = grow(int(260000 * q_h), 5, DENS, lscale=.55, seed=2, ng=30000); HAIR.append(add_hair("Podszerstek", P2, f2, b2, a2 * .85, c2 * .85, RNG.uniform(.007, .010, len(P2)) * rs)); log("podszerstek", len(P2))
    # wąsy, brwi i rzadka bródka
    bt = BVHTree.FromPolygons(V.tolist(), Q.tolist()); WP, WF, WB, WC, WR = [], [], [], [], []

    def tuft(c, d, n_, L_, spread, bend, col, rad_, dj=.18):
        for sg in (1, -1):
            for _ in range(n_):
                p = np.array(c, float) + RNG.normal(0, 1, 3) * np.array(spread); p[0] *= sg; h_, n1, i_, _d2 = bt.find_nearest(p)
                if i_ is None or nose_m[Q[i_]].any() or eye_m[Q[i_]].any(): continue
                h_, n1 = np.array(h_), np.array(n1); v0 = nrm(np.array(d, float) * (sg, 1, 1) + RNG.normal(0, dj, 3)); v0 = nrm(v0 + n1 * max(0, .25 - v0 @ n1)); l_ = L_ * RNG.uniform(.6, 1.15); u = np.linspace(0, 1, 7)[:, None]
                WP.append(h_ - n1 * .05 + v0 * u * l_ + np.array(bend, float) * (sg, 1, 1) * u ** 2 * l_); WF.append(i_); WB.append((.5, .5)); WC.append(lin(col) * RNG.uniform(.6, 1.5)); WR.append(rad_)
    dark, grey = (34, 28, 28), (196, 186, 172)
    tuft((2.7, 44.8, 50.0), (.9, -.35, -.05), 14, 4.2, (.3, .9, .6), (0, -.35, -.12), dark, .010); tuft((2.7, 44.0, 49.6), (.9, -.4, -.25), 7, 3.6, (.3, .9, .6), (0, -.3, -.2), grey, .010)
    tuft((2.75, 41.3, 46.9), (.45, .1, -1), 30, 2.9, (.10, .28, .15), (-.35, -.12, 0), (26, 21, 21), .015, .07); tuft((1.9, 44.2, 46.7), (.2, .1, -1), 14, 1.7, (.6, .9, .2), (0, -.4, 0), grey, .009); tuft((1.6, 43.4, 46.6), (.15, 0, -1), 7, 1.8, (.6, 1.2, .2), (0, -.4, 0), dark, .009)
    tuft((3.0, 40.6, 59.6), (.25, .75, .65), 7, 2.7, (.5, .3, .3), (.1, -.1, -.1), dark, .010); tuft((5.4, 36.6, 51.6), (.9, .1, -.1), 4, 3.0, (.4, .8, .5), (0, -.3, -.2), dark, .009)
    HAIR.append(add_hair("Wasy i brodka", np.array(WP), np.array(WF), np.array(WB), np.array(WC), np.array(WC) * .8, np.array(WR) * (1.3 if args.podglad else 1), .8)); log("wasy", len(WP))

# --- oczy i powieki
uu, vv = np.meshgrid(np.r_[np.linspace(0, 1.05, 56), np.linspace(1.1, math.pi, 24)], np.linspace(0, 2 * math.pi, 96, endpoint=False), indexing="ij"); nr_, ns_ = uu.shape
GF = [(i * ns_ + j, i * ns_ + (j + 1) % ns_, (i + 1) * ns_ + (j + 1) % ns_, (i + 1) * ns_ + j) for i in range(nr_ - 1) for j in range(ns_)]
for sg, suf in ((1, "_p"), (-1, "_l")):
    m3 = np.array([sg, 1, 1]); r_ = EYE_R - .03 + .07 * np.exp(-(uu / .62) ** 4)
    loc_ = (EYE_S * np.cos(vv)[..., None] + EYE_U * np.sin(vv)[..., None]) * np.sin(uu)[..., None] + EYE_F * np.cos(uu)[..., None]; EV = (EYE_C + loc_ * r_[..., None]).reshape(-1, 3) * m3
    q = GF[ns_ * 5]; GO = GF if np.cross(EV[q[1]] - EV[q[0]], EV[q[2]] - EV[q[0]]) @ (EV[q[0]] - EYE_C * m3) > 0 else [q[::-1] for q in GF]; o = add_mesh("Oko" + suf, EV, GO, M_EYE, {"glowa": 1.0}); fattr(o.data, "kat", uu.ravel()); fattr(o.data, "azymut", np.stack([np.cos(vv), np.sin(vv), uu * .15], -1).reshape(-1, 3), "FLOAT_VECTOR")
    a = np.linspace(0, 2 * math.pi, 120, endpoint=False); s_ = EYE_HW * np.cos(a) * np.where(np.cos(a) < 0, 1.13, 1.05); u_ = EYE_HH * np.sin(a) * np.where(np.sin(a) > 0, .80, .92) * (1 - .30 * np.abs(np.cos(a)) ** 3) - .16 * np.where(np.cos(a) < 0, np.cos(a) ** 2, 0) + .05 * np.where(np.cos(a) > 0, np.cos(a) ** 2, 0)
    LV = []; ring = 12; LIDS = globals().setdefault("LIDS", [])
    for i in range(120):
        q = np.array([s_[i], u_[i]]); c_ = EYE_S * q[0] + EYE_U * q[1]; f_ = math.sqrt(max((EYE_R + .06) ** 2 - q @ q, .02)); p = EYE_C + c_ + EYE_F * f_; out_ = nrm(c_); up2 = nrm(p - EYE_C); out_ = nrm(out_ - up2 * (out_ @ up2)); th = .070 + .03 * max(math.sin(a[i]), 0)
        for j in range(ring): b_ = 2 * math.pi * j / ring; LV.append(p + out_ * (math.cos(b_) * th * 1.45 + th * .75) + up2 * (math.sin(b_) * th - (.06 + .16 * (math.cos(b_) > 0) * math.cos(b_))))
    LF = [(i * ring + j, i * ring + (j + 1) % ring, ((i + 1) % 120) * ring + (j + 1) % ring, ((i + 1) % 120) * ring + j) for i in range(120) for j in range(ring)]
    LIDS.append(np.array(LV) * m3); add_mesh("Powieki" + suf, np.array(LV) * m3, [q[::sg] for q in LF], M_LID, {"glowa": 1.0})


h_ = .075 if args.podglad else .05; NAXS = [np.arange(-2.5, 2.5, h_, dtype=np.float32) + .001, np.arange(45.3, 50.3, h_, dtype=np.float32), np.arange(49.0, 53.8, h_, dtype=np.float32)]
ND = d_nose(np.stack(np.meshgrid(*NAXS, indexing="ij"), -1)); NV, NQ = to_mesh(ND, NAXS); o = add_mesh("Nos", NV, NQ, M_NOSE, {"glowa": 1.0})
NVA = np.c_[np.abs(NV[:, 0]), NV[:, 1] + NOSE_DY, NV[:, 2]]; fattr(o.data, "dziurka", sm(49.45 - NVA[:, 1], -.05, .35) * (d_hole(NVA) < .06))


# --- pazury
def claw(p, d, L_, r0):
    d = nrm(np.array(d, float)); up = nrm(np.cross(np.cross(d, (0, 0, 1.0)), d)); s_ = np.cross(d, up); vs = []; n_, m_ = 9, 10
    for i in range(n_ + 1):
        t = i / n_; c = np.array(p) + d * L_ * t - up * .42 * L_ * t * t + up * .10 * L_ * t; r_ = r0 * (1 - t) ** .6 + .015
        for j in range(m_): a = 2 * math.pi * j / m_; vs.append(c + s_ * math.cos(a) * r_ * .78 + up * math.sin(a) * r_)
    fs = [(i * m_ + j, i * m_ + (j + 1) % m_, (i + 1) * m_ + (j + 1) % m_, (i + 1) * m_ + j) for i in range(n_) for j in range(m_)] + [tuple(range(n_ * m_, n_ * m_ + m_))]; return vs, fs


CLAWS = []
for sg, suf in ((1, "_p"), (-1, "_l")):
    for bone, cx, y0, s_ in (("lapa_p", 8.7, 17.2, 1.06), ("lapa_t", 9.3, -29.6, .98)):
        VS, FS = [], []
        lst = [((cx + dx * s_ * 1.05, y0 + 4.95 + f_, 1.42), (dx * .05, 1, -.28), 1.25, .27) for dx, f_ in ((-2.0, -1.15), (-.72, 0), (.72, 0), (2.0, -1.15))]
        if bone == "lapa_p": lst.append(((6.65, 15.35, 4.85), (-.15, .75, -.65), 1.1, .24))
        for c in lst: v_, f_ = claw(*c); k_ = len(VS); VS += v_; FS += [tuple(k_ + q for q in g_) for g_ in f_]
        CLAWS.append(add_mesh("Pazury_" + bn(bone, suf), np.array(VS) * (sg, 1, 1), [q[::-sg] for q in FS], M_CLAW, {bn(bone, suf): 1.0}))

# --- obroża: taśma, klamra, kółko, zawieszka
NW = {"szyja1": .5, "szyja2": .5}; prof = [(-STRAP, 0), (-STRAP, .10), (-STRAP + .06, .20), (-.6, .24), (0, .25), (.6, .24), (STRAP - .06, .20), (STRAP, .10), (STRAP, 0), (0, -.02)]
CV, CUV, np_ = [], [], len(prof); al = np.cumsum(np.r_[0, np.full(NPH - 1, 2 * math.pi / NPH) * RC[1][:-1]])
def cpt(ph, t, dr): rr = collar_r(np.array([ph]), np.array([t]))[0] + dr; return NO + NAX * t + (np.array([1.0, 0, 0]) * math.cos(ph) + NB * math.sin(ph)) * rr
for i, ph in enumerate(phi_c):
    for t, dr in prof: CV.append(cpt(ph, t, dr)); CUV.append((al[i], t))
CF = [(i * np_ + j, i * np_ + (j + 1) % np_, ((i + 1) % NPH) * np_ + (j + 1) % np_, ((i + 1) % NPH) * np_ + j) for i in range(NPH) for j in range(np_)]
cu = np.array(CUV)[np.array(CF)]; cu[-np_:, 2:, 0] = al[-1] + .13; COLLAR = [add_mesh("Obroza", CV, CF, M_WEB, NW, cu)]


def tube(path, r_, n=10, closed=True, flat=1.0, up=None):
    path = np.array(path, float); m_ = len(path); vs = []
    for i in range(m_):
        t = nrm(path[(i + 1) % m_] - path[i - 1]) if closed else nrm(path[min(i + 1, m_ - 1)] - path[max(i - 1, 0)]); a = np.array(up if up is not None else ((1, 0, 0) if abs(t[0]) < .8 else (0, 0, 1)), float); s_ = nrm(np.cross(t, a)); u_ = np.cross(s_, t)
        for j in range(n): b_ = 2 * math.pi * j / n + math.pi / n; vs.append(path[i] + s_ * math.cos(b_) * r_ + u_ * math.sin(b_) * r_ * flat)
    return vs, [(i * n + j, i * n + (j + 1) % n, ((i + 1) % m_) * n + (j + 1) % n, ((i + 1) % m_) * n + j) for i in range(m_ if closed else m_ - 1) for j in range(n)]


def rrect(w, h, r_, n=6):
    out = []
    for cx, cy, a0 in ((w - r_, h - r_, 0), (-w + r_, h - r_, 90), (-w + r_, -h + r_, 180), (w - r_, -h + r_, 270)):
        for k in range(n + 1): a = math.radians(a0 + 90 * k / n); out.append((cx + r_ * math.cos(a), cy + r_ * math.sin(a)))
    return out


def on_collar(ph0, pts, dr):
    """Punkty (wzdłuż taśmy, w poprzek) nawinięte na obrożę."""
    rm = float(collar_r(np.array([ph0]), np.array([0.0]))[0]); return [cpt(ph0 + a / rm, t, dr) for a, t in pts]


def dens(pts, k=5): p = np.array(pts); q = np.roll(p, -1, 0); return [tuple(p[i] + (q[i] - p[i]) * j / k) for i in range(len(p)) for j in range(k)]


e_r = np.array([1.0, 0, 0]) * math.cos(BUCK) + NB * math.sin(BUCK)
v1, f1_ = tube(on_collar(BUCK, dens(rrect(1.55, 1.72, .35)), .36), .27, 8, flat=1, up=e_r); v2, f2_ = tube(on_collar(BUCK, [(-.95, -1.5 + 3 * k / 8) for k in range(9)], .46), .17, 8, closed=False, up=e_r)
COLLAR.append(add_mesh("Klamra", v1 + v2, f1_ + [tuple(len(v1) + q for q in g_) for g_ in f2_], M_PLAST, NW))
sg_ = [(a, t) for a in np.linspace(-1.25, 4.2, 24) for t in np.linspace(-1.12, 1.12, 9)]; v3 = on_collar(BUCK, sg_, .36)                                 # zakładka taśmy za klamrą
v3 = v3 + on_collar(BUCK, sg_, .20); f3 = [(i * 9 + j, i * 9 + j + 1, (i + 1) * 9 + j + 1, (i + 1) * 9 + j) for i in range(23) for j in range(8)]; cu3 = np.array([[sg_[q] for q in g_] for g_ in f3])
rim = [i * 9 for i in range(24)] + [23 * 9 + j for j in range(1, 9)] + [i * 9 + 8 for i in range(22, -1, -1)] + [j for j in range(7, 0, -1)]; f3b = [(rim[i], rim[(i + 1) % len(rim)], rim[(i + 1) % len(rim)] + 216, rim[i] + 216) for i in range(len(rim))]
COLLAR.append(add_mesh("Obroza_zakladka", v3, f3 + f3b, M_WEB, NW, np.concatenate([cu3, np.zeros((len(f3b), 4, 2))])))
pr0 = cpt(RINGP, .0, .25); er_ = nrm(pr0 - NO - NAX * ((pr0 - NO) @ NAX)); dn = np.array([0, 0, -1.0]); fw = nrm(np.array([-.18, 1, 0])); a_ = np.linspace(0, 2 * math.pi, 48, endpoint=False)
R1, R2 = 1.28, .72; c1_ = pr0 + er_ * .42 + dn * (R1 - .55); v4, f4 = tube([c1_ + fw * R1 * math.cos(q) + dn * R1 * math.sin(q) for q in a_], .125, 10); c2_ = c1_ + dn * (R1 + R2 - .16) + np.array([0, .35, 0]); sd = sd_ring = nrm(np.array([.75, .6, 0]))
v5, f5 = tube([c2_ + sd * R2 * math.cos(q) + dn * R2 * math.sin(q) for q in a_], .065, 8); COLLAR.append(add_mesh("Kolka", v4 + v5, f4 + [tuple(len(v4) + q for q in g_) for g_ in f5], M_METAL, NW))


def bone_shape():
    """Obrys zawieszki-kostki (cm)."""
    P_ = []; r_ = .52
    for a in np.linspace(0, 2 * math.pi, 128, endpoint=False):
        d = np.array([math.cos(a), math.sin(a)]); best = 0
        for cx, cy in ((.95, .5), (.95, -.5), (-.95, .5), (-.95, -.5)):
            c = np.array([cx, cy]); b_ = d @ c; q = b_ * b_ - c @ c + r_ * r_
            if q > 0: best = max(best, b_ + math.sqrt(q))
        box_ = min(1.0 / max(abs(d[0]), 1e-6), .62 / max(abs(d[1]), 1e-6)); P_.append(d * max(best, box_))
    P_ = np.array(P_); return (np.roll(P_, 1, 0) + 2 * P_ + np.roll(P_, -1, 0)) / 4


BS = bone_shape(); tc = c2_ + dn * (R2 + .78) + np.array([0, .45, 0]); tw = nrm(np.array([-.30, 1, 0])); tn2 = np.cross(tw, dn); vs = []
for off_, sc_ in ((.10, .93), (.13, .0), (.10, .93), (.05, 1.0), (-.05, 1.0), (-.10, .93), (-.13, .0)): vs += [tc + (tw * q[0] - dn * q[1]) * sc_ * 1.02 + tn2 * off_ for q in BS]
nb = len(BS); f6 = [(i * nb + j, i * nb + (j + 1) % nb, (i + 1) * nb + (j + 1) % nb, (i + 1) * nb + j) for i in range(6) for j in range(nb) if i != 1]; COLLAR.append(add_mesh("Zawieszka", vs, f6, M_TAG, NW))
for o in COLLAR + CLAWS:
    if o.name in ("Zawieszka", "Klamra"): bv = o.modifiers.new("Krawedz", "EDGE_SPLIT"); bv.split_angle = math.radians(50)
log("obroza i dodatki")

# =================================================================== 8. światło, kamery
def aim(o, t): o.rotation_euler = (Vector(t) - o.location).to_track_quat("-Z", "Y").to_euler()


LAMPS = []


def area(name, loc, size, power, color=(1, 1, 1), t=(0, 0, .30)):
    l = bpy.data.lights.new(name, "AREA"); l.shape = "RECTANGLE"; l.size, l.size_y = size; l.energy = power; l.color = color; o = bpy.data.objects.new(name, l); LAMPS.append(o); o.location = loc; SET.objects.link(o); aim(o, t); return o


area("Glowne", (-1.3, 1.9, 2.3), (1.2, 1.2), 92, (1, .98, .95)); area("Wypelniajace", (2.2, .8, 1.5), (1.8, 1.8), 30, (.98, .985, 1)); area("Gora", (-.4, .1, 2.9), (2.0, 1.6), 20); area("Tylne", (-.9, -2.6, 1.6), (1.8, 1.4), 9); area("Bok", (-2.7, .1, 1.3), (1.4, 1.2), 31)
blik = area("Blik w oku", (-.55, 2.0, 1.95), (.85, .85), 330, t=(0, .4, .56)); blik.visible_diffuse = False; eyes_ = [o for o in DOG.objects if o.name.startswith("Oko")]
for l_ in LAMPS:                                         # lampy studyjne nie odbijają się w oczach, świeci w nich tylko "Blik"
    c_ = bpy.data.collections.new("swiatlo " + l_.name); l_.light_linking.receiver_collection = c_
    for o in eyes_: c_.objects.link(o)
    for q in c_.collection_objects: q.light_linking.link_state = "INCLUDE" if l_ is blik else "EXCLUDE"
wd = bpy.data.worlds.new("Studio"); scene.world = wd
if not wd.node_tree: wd.use_nodes = True
b_ = next(n_ for n_ in wd.node_tree.nodes if n_.type == "BACKGROUND"); b_.inputs[0].default_value = (1, 1, 1, 1); lp = wd.node_tree.nodes.new("ShaderNodeLightPath"); mr_ = wd.node_tree.nodes.new("ShaderNodeMapRange"); mr_.inputs[3].default_value = .52; mr_.inputs[4].default_value = .52; wd.node_tree.links.new(lp.outputs["Is Glossy Ray"], mr_.inputs[0]); wd.node_tree.links.new(mr_.outputs[0], b_.inputs[1])
M_FLOOR = simple("Podloga", (245, 245, 245), .9, spec=.1); FLOOR = add_mesh("Podloga", np.array([(-400, -400, 0), (400, -400, 0), (400, 400, 0), (-400, 400, 0)]), [(0, 1, 2, 3)], M_FLOOR, col=SET); FLOOR.is_shadow_catcher = True
t_ = M_FLOOR.node_tree; out_n = next(n_ for n_ in t_.nodes if n_.type == "OUTPUT_MATERIAL"); bs_ = next(n_ for n_ in t_.nodes if n_.type == "BSDF_PRINCIPLED")
geo = t_.nodes.new("ShaderNodeNewGeometry"); vm = t_.nodes.new("ShaderNodeVectorMath"); vm.operation = "MULTIPLY"; vm.inputs[1].default_value = (1 / .42, 1 / .62, 0); ln = t_.nodes.new("ShaderNodeVectorMath"); ln.operation = "LENGTH"
mr = t_.nodes.new("ShaderNodeMapRange"); mr.interpolation_type = "SMOOTHSTEP"; mr.inputs[1].default_value = .35; mr.inputs[2].default_value = 1.15; mr.inputs[3].default_value = .62; mr.inputs[4].default_value = 0; mx = t_.nodes.new("ShaderNodeMixShader"); tb = t_.nodes.new("ShaderNodeBsdfTransparent")
for a_, b1_ in ((geo.outputs["Position"], vm.inputs[0]), (vm.outputs[0], ln.inputs[0]), (ln.outputs["Value"], mr.inputs[0]), (mr.outputs[0], mx.inputs[0]), (tb.outputs[0], mx.inputs[1]), (bs_.outputs[0], mx.inputs[2]), (mx.outputs[0], out_n.inputs[0])): t_.links.new(a_, b1_)
CAMS = []


def add_cam(name, pose, M, lens, res, shift=(0, 0)):
    c = bpy.data.cameras.new(name); c.sensor_fit = "HORIZONTAL"; c.sensor_width = 36; c.lens = lens; c.shift_x, c.shift_y = shift; c.clip_start = .02; o = bpy.data.objects.new(name, c); SET.objects.link(o); o.matrix_world = M
    o["poza"] = pose; o["res_x"], o["res_y"] = res; CAMS.append(o)


def view_cam(name, v, box=None, scale=2.0):
    d = VIEWS[v]; b = box or d["box"]; Wd, Hd = b[2] - b[0], b[3] - b[1]; r_, u_ = Vector(d["right"]), Vector(d["up"]); M = Matrix((r_, u_, r_.cross(u_))).transposed().to_4x4(); M.translation = Vector(d["loc"]) * CM
    add_cam(name, v, M, d["f"] / Wd * 36, (int(Wd * scale), int(Hd * scale)), (((b[0] + b[2]) / 2 - d["pp"][0]) / Wd, (d["pp"][1] - (b[1] + b[3]) / 2) / Wd))


def look_cam(name, pose, loc, target, lens, res):
    l_, t_ = Vector(loc) * CM, Vector(target) * CM; M = (t_ - l_).to_track_quat("-Z", "Y").to_matrix().to_4x4(); M.translation = l_; add_cam(name, pose, M, lens, res)


view_cam("01_przod", "przod", scale=2.4); view_cam("02_tyl", "tyl", scale=2.4); view_cam("03_bok", "bok"); view_cam("04_od_gory", "od_gory", box=(1040, 890, 1980, 1330))
look_cam("05_perspektywa", "bok", (-175, 190, 92), (0, 3, 30), 72, (1800, 1350)); look_cam("06_glowa", "bok", (-62, 128, 66), (-2.5, 35, 52.5), 105, (1600, 1400))

r = scene.render; r.engine = "CYCLES"; r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGBA"; r.film_transparent = True
scene.view_settings.view_transform = "Standard"; scene.view_settings.look = "None"
cy = scene.cycles; cy.samples = 48 if args.podglad else 256; cy.use_adaptive_sampling = True; cy.adaptive_threshold = .04 if args.podglad else .015; cy.use_denoising = True; cy.max_bounces = 14; cy.diffuse_bounces = 5; cy.glossy_bounces = 6; cy.transmission_bounces = 14; cy.transparent_max_bounces = 8
scene.cycles_curves.shape = "RIBBONS"; scene.cycles_curves.subdivisions = 2
use_gpu()


def shot(path):
    """Render na białym tle: przezroczysty obraz (z cieniem na podłodze) złożony z bielą."""
    t_ = os.path.join(TMP, "r.png"); r.filepath = t_; bpy.ops.render.render(write_still=True); im = bpy.data.images.load(t_); w, h = im.size; a = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(a); a = a.reshape(-1, 4); bpy.data.images.remove(im)
    a[:, :3] = a[:, :3] * a[:, 3:] + (1 - a[:, 3:]) * .995; a[:, 3] = 1; im = bpy.data.images.new("wynik", w, h); im.pixels.foreach_set(a.ravel()); im.filepath_raw = path; im.file_format = "PNG"; im.save(); bpy.data.images.remove(im); log("RENDER", path)


def render_cam(o, path, pct=100):
    set_pose(POSES[o["poza"]]); scene.camera = o; r.resolution_x, r.resolution_y = o["res_x"], o["res_y"]; r.resolution_percentage = pct; shot(path)


# =================================================================== 9. lekka wersja do gry (GLB): jedna siatka ciała + obroża
def warp(P, inv=False):
    """Powiększa głowę i łapy na czas upraszczania i rozkładania UV - dostają więcej trójkątów i tekseli."""
    P = P.copy(); yy = np.linspace(-60, 60, 2401); s_ = 1 + .75 * sm(yy, 27, 36); yw = np.cumsum(np.r_[0, s_[1:] * np.diff(yy)]); yw += yy[0] - 0; off = np.interp(20, yy, yw) - 20; yw -= off
    y0 = np.interp(P[:, 1], yw, yy) if inv else P[:, 1]; s1 = np.interp(y0, yy, s_)
    if inv: P[:, 1] = y0; P[:, 0] /= s1; P[:, 2] = (P[:, 2] - 53) / s1 + 53
    else: P[:, 0] *= s1; P[:, 2] = (P[:, 2] - 53) * s1 + 53; P[:, 1] = np.interp(y0, yy, yw)
    low = P[:, 2] < 12; s2 = 1 + .55 * sm(P[:, 2], 9, 5); cx = 8.9 * np.sign(P[:, 0]); s2 = np.where(low, s2, 1); P[:, 0] = np.where(low, cx + (P[:, 0] - cx) * (1 / s2 if inv else s2), P[:, 0]); return P


def raw_mesh(name, V_, F_):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V_).tolist(), [], [tuple(int(i) for i in q) for q in F_]); me.update(); o = bpy.data.objects.new(name, me); scene.collection.objects.link(o); return o


def get_mesh(o):
    dg = bpy.context.evaluated_depsgraph_get(); m = o.evaluated_get(dg).to_mesh(); v = np.empty(len(m.vertices) * 3, np.float32); m.vertices.foreach_get("co", v); f = [tuple(p.vertices) for p in m.polygons]; o.evaluated_get(dg).to_mesh_clear(); return v.reshape(-1, 3).astype(float), f


def decimated(V_, F_, target, sym=True):
    o = raw_mesh("tmp", V_, F_); tris = sum(len(f) - 2 for f in F_); m = o.modifiers.new("d", "DECIMATE"); m.ratio = target / tris; m.use_symmetry = sym; m.symmetry_axis = "X"; m.use_collapse_triangulate = True
    v, f = get_mesh(o); me_ = o.data; bpy.data.objects.remove(o); bpy.data.meshes.remove(me_); return v, f


def select_only(*obs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs: o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]


def build_game(path):
    for o in LAMPS + [blik]: o.hide_render = True
    set_pose({})
    # 1. ciało: skóra lekko wypchnięta pod sierść, potem uproszczenie
    off = smooth_field(np.where(DENS > 0, np.clip(LN * .16, 0, .5), 0)[:, None], Q, 6, len(V))[:, 0]; VL = V + N * off[:, None]
    LV0, LF0 = decimated(warp(VL), Q, 10400); LV0 = warp(LV0, True); log("gra: cialo", len(LF0))
    kdv = kdtree.KDTree(len(V))
    for i in range(len(V)): kdv.insert(VL[i], i)
    kdv.balance(); near = np.array([kdv.find(p)[1] for p in LV0]); LW = W[near].copy(); fur = np.where(DENS > 0, LN / 4.0, 0)
    fur = smooth_field(fur[:, None], Q, 2, len(V))[:, 0]; fur = np.where(DENS > 0, fur, 0); LC = np.clip(fur[near], 0, 1)
    nbv = [set() for _ in LV0]                             # przy szparze ust najbliższy wierzchołek bywa z drugiej wargi: rozstrzygają sąsiedzi po siatce
    for f in LF0:
        for a in f: nbv[a].update(f)
    for _ in range(4):
        jz = LW[:, BI["zuchwa"]].copy(); W0 = LW.copy()
        for i in np.nonzero(LV0[:, 1] > 38)[0]:
            q = [b for b in nbv[i] if b != i]; same = [b for b in q if abs(jz[b] - jz[i]) < .5]
            if q and len(same) < .5 * len(q): LW[i] = W0[[b for b in q if b not in same]].mean(0)
    hh = np.clip(LN * .34, .12, 1.3)[near]; part = G6[near]; earl = isear[near]; inn = inner[near]
    # 2. wyspy UV: części ciała cięte wzdłuż linii pośrodku (szwy schowane po wewnętrznej stronie nóg, na brzuchu i pod szyją)
    F3 = np.array([f if len(f) == 3 else f[:3] for f in LF0]); fc = LV0[F3].mean(1); pf = part[F3].mean(1); g0 = np.zeros(len(F3), int); amax = pf.argmax(1); sgn = (fc[:, 0] > 0).astype(int)
    fn = nrm(np.cross(LV0[F3[:, 1]] - LV0[F3[:, 0]], LV0[F3[:, 2]] - LV0[F3[:, 0]])); ax3 = np.abs(fc[:, 0])
    g0 = np.select([earl[F3].mean(1) > .6, amax == 2, amax == 1, amax == 0, amax == 3, amax == 4, amax == 5], [20 + 2 * sgn + (inn[F3].mean(1) > .5), 2 + sgn, 2 + sgn, sgn, 4 + 2 * sgn, 8 + 2 * sgn, 12 + (fn[:, 2] < 0)], 0)
    legs = (amax == 3) | (amax == 4); inside = legs & (np.sign(fc[:, 0]) * fn[:, 0] < -.05) & (fc[:, 2] < 27); g0 = g0 + inside * 1; g0 = np.where(legs & (fc[:, 2] > 25) & ~inside, sgn, g0)
    zf = np.interp(fc[:, 1], MOUTH[:, 0], MOUTH[:, 1]) + .18 * (1 - (fc[:, 0] / 2.4) ** 2); jaw = LW[F3, BI["zuchwa"]].mean(1) > .5                                      # żuchwa, dno pyska i podniebienie to osobne wyspy
    slit = (np.abs(fc[:, 2] - zf) < .5) & (fc[:, 1] > 36.8) & (ax3 < np.interp(fc[:, 1], [37, 40, 43.5, 45.6, 47], [3.5, 2.7, 2.1, 1.6, .7])) & (np.abs(fn[:, 2]) > .55); g0 = np.where(jaw, 14, g0); g0 = np.where(slit & (fn[:, 2] > 0) & (fc[:, 2] < zf), 15, g0); g0 = np.where(slit & (fn[:, 2] < 0) & (fc[:, 2] > zf), 16, g0)
    ed_ = {}
    for i, f in enumerate(F3):
        for a, b in ((0, 1), (1, 2), (2, 0)): ed_.setdefault((min(f[a], f[b]), max(f[a], f[b])), []).append(i)
    adj = [[] for _ in F3]
    for q in ed_.values():
        for a in q:
            for b in q:
                if a != b: adj[a].append(b)
    for _ in range(12):                                  # wygładzenie granic wysp głosowaniem sąsiadów
        g1 = g0.copy()
        for i, nb_ in enumerate(adj):
            c = [g0[j] for j in nb_]; m = max(set(c), key=c.count) if c else g0[i]
            if c.count(m) >= 2 and m != g0[i]: g1[i] = m
        g0 = g1
    lab = -np.ones(len(F3), int); k = 0                   # drobne skrawki dołączają do większego sąsiada
    for _ in range(3):
        lab[:] = -1; k = 0
        for i in range(len(F3)):
            if lab[i] >= 0: continue
            st = [i]; lab[i] = k; comp = [i]
            while st:
                a = st.pop()
                for b in adj[a]:
                    if lab[b] < 0 and g0[b] == g0[a]: lab[b] = k; st.append(b); comp.append(b)
            if len(comp) < (14 if g0[i] in (15, 16) else 40):
                o_ = [g0[b] for a in comp for b in adj[a] if lab[b] != k]
                if o_: g0[comp] = max(set(o_), key=o_.count)
            k += 1
    # 3. nos, oczy, pazury dokładane do tej samej siatki (sztywno na swoich kościach)
    parts = [(LV0, LF0, LW, LC, hh, g0)]; one = lambda n_, b: np.tile(np.eye(len(BN))[BI[b]], (n_, 1))
    v, f = decimated(NV, NQ, 520, False); parts.append((v, f, one(len(v), "glowa"), np.zeros(len(v)), np.full(len(v), .12), np.where(np.array([v[list(q)].mean(0)[1] for q in f]) > 48.3, 40, 41)))
    for sg, i_ in ((1, 0), (-1, 1)):                      # oko: czasza z gęstszym środkiem
        nr2, ns2 = 7, 18; u2, v2 = np.meshgrid(np.linspace(0, 1.45, nr2), np.linspace(0, 2 * math.pi, ns2, endpoint=False), indexing="ij"); r2 = EYE_R + .03 + .06 * np.exp(-(u2 / .62) ** 4)
        pe = ((EYE_S * np.cos(v2)[..., None] + EYE_U * np.sin(v2)[..., None]) * np.sin(u2)[..., None] + EYE_F * np.cos(u2)[..., None]) * r2[..., None] + EYE_C; pe = pe.reshape(-1, 3) * (sg, 1, 1)
        pe = np.vstack([pe[:1], pe[ns2:]]); fe = [(0, 1 + j, 1 + (j + 1) % ns2) for j in range(ns2)] + [(1 + i * ns2 + j, 1 + (i + 1) * ns2 + j, 1 + (i + 1) * ns2 + (j + 1) % ns2, 1 + i * ns2 + (j + 1) % ns2) for i in range(nr2 - 2) for j in range(ns2)]
        n_ = np.cross(pe[fe[0][1]] - pe[0], pe[fe[0][2]] - pe[0]); fe = fe if n_ @ (EYE_F * (sg, 1, 1)) > 0 else [q[::-1] for q in fe]; parts.append((pe, fe, one(len(pe), "glowa"), np.zeros(len(pe)), np.full(len(pe), .10), np.full(len(fe), 50 + i_)))
        a = np.linspace(0, 2 * math.pi, 28, endpoint=False); LVs = np.array(LIDS[i_]); ring_ = 12; ids = [int(round(q / (2 * math.pi) * 120)) % 120 for q in a]; pick = (0, 3, 6, 9); vl = np.array([LVs[i * ring_ + j] for i in ids for j in pick]) * (1, 1, 1); m_ = len(ids)
        fl = [(i * 4 + j, i * 4 + (j + 1) % 4, ((i + 1) % m_) * 4 + (j + 1) % 4, ((i + 1) % m_) * 4 + j) for i in range(m_) for j in range(3)]; fl = [q[::sg] for q in fl]; parts.append((vl, fl, one(len(vl), "glowa"), np.zeros(len(vl)), np.full(len(vl), .06), np.full(len(fl), 60 + i_)))
    ic = 70
    for o in CLAWS:
        v = np.array([p.co[:] for p in o.data.vertices]) / CM; b = o.vertex_groups[0].name
        for c in range(len(v) // 100):
            w = v[c * 100:(c + 1) * 100].reshape(10, 10, 3); lv = np.vstack([w[i][::2] for i in (0, 4, 7)] + [w[9].mean(0)[None]]); lf = [(i * 5 + j, i * 5 + (j + 1) % 5, (i + 1) * 5 + (j + 1) % 5, (i + 1) * 5 + j) for i in range(2) for j in range(5)] + [(10 + j, 10 + (j + 1) % 5, 15) for j in range(5)]
            e_ = lv[lf[0][1]] - lv[lf[0][0]]; n_ = np.cross(e_, lv[lf[0][2]] - lv[lf[0][1]]); lf = lf if n_ @ (lv[lf[0][0]] - w[0].mean(0)) > 0 else [q[::-1] for q in lf]; parts.append((lv, lf, one(len(lv), b), np.zeros(len(lv)), np.full(len(lv), .10), np.full(len(lf), ic))); ic += 1
    AV, AF, AW, AC, AH, AG = [], [], [], [], [], []; n0 = 0
    for v, f, w, c, h, g_ in parts: AV.append(v); AF += [tuple(int(i) + n0 for i in q) for q in f]; AW.append(w); AC.append(c); AH.append(h); AG.append(g_); n0 += len(v)
    AV, AW, AC, AH, AG = np.vstack(AV), np.vstack(AW), np.concatenate(AC), np.concatenate(AH), np.concatenate(AG)
    top = np.argsort(-AW, 1)[:, :4]; w4 = np.take_along_axis(AW, top, 1); w4[w4 < .02] = 0; w4 /= w4.sum(1, keepdims=True); AW = np.zeros_like(AW); np.put_along_axis(AW, top, w4, 1)      # najwyżej 4 kości na wierzchołek
    # 4. UV
    o = raw_mesh("Pies", warp(AV), AF); me = o.data; me.uv_layers.new(name="UVMap"); fe_ = {}
    for p in me.polygons:
        for l in p.loop_indices: fe_.setdefault(me.loops[l].edge_index, []).append(p.index)
    for e in me.edges:
        q = fe_.get(e.index, []); e.use_seam = bool(len(q) != 2 or AG[q[0]] != AG[q[1]])
    select_only(o); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=.004)
    bpy.ops.uv.select_all(action="SELECT"); bpy.ops.uv.average_islands_scale(); bpy.ops.uv.pack_islands(rotate=True, margin=.006); bpy.ops.object.mode_set(mode="OBJECT")
    me.vertices.foreach_set("co", (AV * CM).astype(np.float32).ravel()); me.shade_smooth(); me.update()
    uvs = np.empty(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uvs); uvs = uvs.reshape(-1, 2); ar = 0
    for p in me.polygons: q = uvs[list(p.loop_indices)]; ar += abs(sum((q[i][0] - q[0][0]) * (q[i + 1][1] - q[0][1]) - (q[i][1] - q[0][1]) * (q[i + 1][0] - q[0][0]) for i in range(1, len(q) - 1))) / 2
    log("gra: UV wypelnienie", round(float(ar), 3))
    # 5. źródła wypalania: skóra + włosy jako wypukłe wstążki + oczy, powieki, nos, pazury
    P_, f_, b_h, ca, cb, _ = grow(230000, 4, DENS, lscale=.85, seed=5, ng=16000, studio=False); n_, k_ = P_.shape[:2]; t_ = nrm(np.gradient(P_, axis=1)); nn = NS_[Q[f_, 0]][:, None]; sd = nrm(np.cross(t_, nn)); up = np.cross(sd, t_); up *= np.sign((up * nn).sum(-1, keepdims=True))
    wd_ = (RNG.uniform(.028, .050, n_)[:, None] * (1 - .75 * np.linspace(0, 1, k_) ** 2))[..., None]; RV = np.stack([P_ - sd * wd_, P_ + up * wd_ * .8, P_ + sd * wd_], 2).reshape(-1, 3)
    o4 = (np.arange(n_)[:, None, None, None] * k_ * 3 + np.arange(k_ - 1)[None, :, None, None] * 3 + np.arange(2)[None, None, :, None] + np.array([0, 1, 4, 3])[None, None, None]).reshape(-1, 4)
    rm = bpy.data.meshes.new("wstazki"); rm.vertices.add(len(RV)); rm.vertices.foreach_set("co", (RV * CM).astype(np.float32).ravel()); rm.loops.add(o4.size); rm.loops.foreach_set("vertex_index", o4.astype(np.int32).ravel()); rm.polygons.add(len(o4)); rm.polygons.foreach_set("loop_start", (np.arange(len(o4)) * 4).astype(np.int32)); rm.update(); rm.shade_smooth()
    ss_ = np.linspace(0, 1, k_)[None, :, None]; rc_ = (ca[:, None] * (1 - sm(ss_, .35, .95)) + cb[:, None] * sm(ss_, .35, .95)) * (.80 + .20 * sm(ss_, 0, .4)); fattr(rm, "kolor", rgba(np.repeat(rc_.reshape(-1, 3), 3, 0)), "FLOAT_COLOR")
    ribs = bpy.data.objects.new("wstazki", rm); scene.collection.objects.link(ribs); mr2 = NT("Wypal - wlosy"); mr2.done(Base_Color=mr2.attr("kolor"), Roughness=.82, Specular_IOR_Level=.0); rm.materials.append(mr2.mat)
    ms = NT("Wypal - skora"); bare_ = ms.attr("nagie", "Fac"); fattr(BODY.data, "pysk", mouth_in.astype(float)); pys = ms.mix(ms.attr("pysk", "Fac"), tuple(lin((44, 37, 36))), tuple(lin((112, 58, 56)))); ms.done(Base_Color=ms.mix(bare_, ms.mix(1.0, ms.attr("kolor"), (.8, .8, .8), "MULTIPLY"), pys), Roughness=.8); BODY.material_slots[0].material = ms.mat
    src = [ribs, BODY] + [q for q in DOG.objects if q.name.startswith(("Oko", "Powieki", "Nos", "Pazury"))]; hid = [q for q in DOG.objects if q not in src and q.type != "ARMATURE"]
    for q in hid: q.hide_render = True
    # klatka: ta sama siatka wypchnięta ponad włosy
    cage = o.copy(); cage.data = me.copy(); scene.collection.objects.link(cage); nl = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("normal", nl); cage.data.vertices.foreach_set("co", ((AV + nl.reshape(-1, 3) * (AH + .10)[:, None]) * CM).astype(np.float32).ravel()); cage.data.update(); cage.hide_render = True
    bm = bpy.data.materials.new("Pies"); bm.use_nodes = True; me.materials.append(bm); nt = bm.node_tree; tex = nt.nodes.new("ShaderNodeTexImage"); nt.nodes.active = tex; cy.samples = 24; imgs = {}
    FLOOR.hide_render = True
    for nme, typ, sz, data in (("kolor", "DIFFUSE", 1024, False), ("normalne", "NORMAL", 1024, True), ("szorstkosc", "ROUGHNESS", 512, True)):
        im = bpy.data.images.new("pies_" + nme, sz, sz, is_data=data); tex.image = im; imgs[nme] = im; select_only(o, *src); bpy.context.view_layer.objects.active = o
        bpy.ops.object.bake(type=typ, pass_filter={"COLOR"} if typ == "DIFFUSE" else set(), use_selected_to_active=True, use_cage=True, cage_object=cage.name, max_ray_distance=.05, margin=10, margin_type="EXTEND", normal_space="TANGENT", use_clear=True); log("gra: wypalone", nme)
    # błysk w oku: w grze wieczorem nie ma czego odbić, więc mały blik jest w teksturze
    a = np.empty(1024 * 1024 * 4, np.float32); imgs["kolor"].pixels.foreach_get(a); a = a.reshape(1024, 1024, 4); uvl = {}
    for p in me.polygons:
        if AG[p.index] in (50, 51):
            for l in p.loop_indices: uvl[me.loops[l].vertex_index] = uvs[l]
    pus = a[..., :3].sum(-1) < 1e-4; a[pus, :3] = a[~pus][:, :3].mean(0)      # tło atlasu w średnim kolorze sierści (mipmapy nie ciemnieją na szwach)
    for sg, i_ in ((1, 0), (-1, 1)):
        ids = [i for i in uvl if AV[i][0] * sg > 0]; tgt = nrm(EYE_F * (sg, 1, 1) + np.array([-.10, .22, .34])); d_ = nrm(AV[ids] - EYE_C * (sg, 1, 1)) @ tgt; o_ = np.argsort(-d_)[:3]; w_ = 1 / np.maximum(1.0001 - d_[o_], 1e-4) ** 1.0; c_ = (np.array([uvl[ids[q]] for q in o_]) * w_[:, None]).sum(0) / w_.sum() * 1024
        e_ = np.array([uvl[i] for i in ids]); rp = np.ptp(e_, axis=0).max() * 1024 * .055; yy, xx = np.mgrid[0:1024, 0:1024]; m_ = np.clip(rp + .7 - np.hypot(xx + .5 - c_[0], yy + .5 - c_[1]), 0, 1)[..., None]; a[..., :3] = a[..., :3] * (1 - m_) + np.array([.93, .95, .97]) * m_
    imgs["kolor"].pixels.foreach_set(a.ravel()); imgs["kolor"].update()
    # oczy i powieki są gładkie: płaska mapa normalnych (z marginesem wokół wysp)
    b = np.empty(1024 * 1024 * 4, np.float32); imgs["normalne"].pixels.foreach_get(b); b = b.reshape(1024, 1024, 4); yy, xx = np.mgrid[0:1024, 0:1024] / 1024 + .5 / 1024
    for i_ in (50, 51, 60, 61):
        q = np.array([uvs[l] for p in me.polygons if AG[p.index] == i_ for l in p.loop_indices]); lo, hi = q.min(0), q.max(0); ce, ra = (lo + hi) / 2, (hi - lo) / 2 + .006; b[((xx - ce[0]) / ra[0]) ** 2 + ((yy - ce[1]) / ra[1]) ** 2 < 1.03, :3] = (.5, .5, 1)
    b[b[..., 2] < .56, :3] = (.5, .5, 1)                   # w szparze ust i uszu promień trafia czasem w przeciwną ściankę - odwrócona normalna robiłaby czarne plamy
    ro = np.empty(512 * 512 * 4, np.float32); imgs["szorstkosc"].pixels.foreach_get(ro); ro = ro.reshape(512, 512, 4); y5, x5 = np.mgrid[0:512, 0:512] / 512 + .5 / 512
    for i_ in (50, 51): q = np.array([uvs[l] for p in me.polygons if AG[p.index] == i_ for l in p.loop_indices]); lo, hi = q.min(0), q.max(0); ce, ra = (lo + hi) / 2, (hi - lo) / 2 + .004; ro[((x5 - ce[0]) / ra[0]) ** 2 + ((y5 - ce[1]) / ra[1]) ** 2 < 1.03, :3] = .16
    imgs["szorstkosc"].pixels.foreach_set(ro.ravel()); imgs["szorstkosc"].update()
    imgs["normalne"].pixels.foreach_set(b.ravel()); imgs["normalne"].update()
    td = os.path.join(TMP, "tex"); os.makedirs(td, exist_ok=True); r.image_settings.color_mode = "RGB"; files = {}
    for nme, im in imgs.items():                         # JPEG osadzony w GLB
        im.file_format = "JPEG"; im.filepath_raw = os.path.join(td, f"pies_{nme}.jpg"); im.save(quality=91 if nme != "szorstkosc" else 85); files[nme] = bpy.data.images.load(im.filepath_raw); files[nme].colorspace_settings.name = "sRGB" if nme == "kolor" else "Non-Color"
    r.image_settings.color_mode = "RGBA"
    # 6. materiał końcowy, obroża, szkielet z jednostkowymi obrotami
    pb = next(q for q in nt.nodes if q.type == "BSDF_PRINCIPLED"); tex.image = files["kolor"]; nt.links.new(tex.outputs[0], pb.inputs["Base Color"]); t2 = nt.nodes.new("ShaderNodeTexImage"); t2.image = files["normalne"]; nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(t2.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], pb.inputs["Normal"])
    t3 = nt.nodes.new("ShaderNodeTexImage"); t3.image = files["szorstkosc"]; sp = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(t3.outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[1], pb.inputs["Roughness"]); pb.inputs["Metallic"].default_value = 0
    ga = bpy.data.armatures.new("Szkielet_gra"); [setattr(q, "name", q.name + "_studio") for q in list(bpy.data.objects) if q.name in ("Szkielet", "Obroza", "Pies")]; o.name = "Pies"; GA = bpy.data.objects.new("Szkielet", ga); scene.collection.objects.link(GA); select_only(GA); bpy.ops.object.mode_set(mode="EDIT")
    for nme, par, a_, b_ in BONES:                       # kości pionowo: w GLB każdy staw ma obrót spoczynkowy = 0, osie jak osie świata
        e = ga.edit_bones.new(nme); e.head = Vector(a_) * CM; e.tail = e.head + Vector((0, 0, .04)); e.roll = 0
        if par: e.parent = ga.edit_bones[par]
    bpy.ops.object.mode_set(mode="OBJECT")

    def gbind(ob, WM, C):
        fattr(ob.data, "Color", np.c_[np.repeat(np.asarray(C)[:, None], 3, 1), np.ones(len(C))], "FLOAT_COLOR"); ob.data.color_attributes.active_color = ob.data.color_attributes["Color"]; ob.data.color_attributes.render_color_index = 0
        for k_2, nm_ in enumerate(BN):
            for i in np.nonzero(WM[:, k_2] > 0)[0]: (ob.vertex_groups.get(nm_) or ob.vertex_groups.new(name=nm_)).add([int(i)], float(WM[i, k_2]), "REPLACE")
        md = ob.modifiers.new("Szkielet", "ARMATURE"); md.object = GA; ob.parent = GA
    gbind(o, AW, AC)
    wt = 64; q2, q1 = np.mgrid[0:wt, 0:wt] / wt; hw = np.abs(np.sin(q1 * math.pi * 4)) * .7 + np.abs(np.sin(q2 * math.pi * 4)) * .5; cw = srgb(lin((92, 20, 26))[None, None] * (1 - np.clip(hw, 0, 1))[..., None] + lin((158, 38, 46))[None, None] * np.clip(hw, 0, 1)[..., None])
    ti_ = bpy.data.images.new("obroza", wt, wt); ti_.pixels.foreach_set(np.concatenate([cw, np.ones((wt, wt, 1))], 2).astype(np.float32).ravel()); ti_.filepath_raw = os.path.join(td, "obroza.png"); ti_.file_format = "PNG"; ti_.save(); ti_ = bpy.data.images.load(ti_.filepath_raw)
    def gm(name, col, ro, me_=0., img=None):
        m = bpy.data.materials.new(name); m.use_nodes = True; p = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED"); p.inputs["Base Color"].default_value = (*lin(col), 1); p.inputs["Roughness"].default_value = ro; p.inputs["Metallic"].default_value = me_
        if img: t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = img; m.node_tree.links.new(t.outputs[0], p.inputs["Base Color"])
        return m
    gmats = [gm("Obroza_tasma", (150, 36, 44), .8, img=ti_), gm("Obroza_plastik", (26, 26, 28), .45), gm("Obroza_metal", (158, 150, 142), .32, .85)]; CVs, CFs, CMt, CU = [], [], [], []
    def addp(v, f, mi, uv=None):
        n1 = sum(len(q) for q in CVs); CVs.append(np.asarray(v, float)); u = 0
        for k_3, q in enumerate(f): CFs.append(tuple(int(i) + n1 for i in q)); CMt.append(mi); CU.extend(uv[k_3] if uv is not None else [(0, 0)] * len(q))
    ns3 = 44; ph3 = np.linspace(-math.pi, math.pi, ns3, endpoint=False); pr3 = [(-STRAP, -.25), (-STRAP, .22), (STRAP, .22), (STRAP, -.25)]; dl = [np.interp(p, phi_c, al) for p in ph3] + [al[-1] + .13]
    addp([cpt(p, t, d) for p in ph3 for t, d in pr3], [(i * 4 + j, i * 4 + j + 1, ((i + 1) % ns3) * 4 + j + 1, ((i + 1) % ns3) * 4 + j) for i in range(ns3) for j in range(3)], 0, [[(dl[i] / .52, pr3[j][0] / .52), (dl[i] / .52, pr3[j + 1][0] / .52), (dl[i + 1] / .52, pr3[j + 1][0] / .52), (dl[i + 1] / .52, pr3[j][0] / .52)] for i in range(ns3) for j in range(3)])
    v, f = tube(on_collar(BUCK, rrect(1.55, 1.72, .35, 1), .36), .27, 4, up=e_r); addp(v, f, 1); v, f = tube(on_collar(BUCK, [(-.95, -1.5), (-.95, 0), (-.95, 1.5)], .42), .17, 4, closed=False, up=e_r); addp(v, f, 1)
    a16, a12 = np.linspace(0, 2 * math.pi, 16, endpoint=False), np.linspace(0, 2 * math.pi, 12, endpoint=False); v, f = tube([c1_ + fw * R1 * math.cos(q) + dn * R1 * math.sin(q) for q in a16], .125, 5); addp(v, f, 2); v, f = tube([c2_ + sd_ring * R2 * math.cos(q) + dn * R2 * math.sin(q) for q in a12], .075, 4); addp(v, f, 2)
    bs4 = BS[::4]; nb4 = len(bs4); vt = [tc + (tw * q[0] - dn * q[1]) * 1.02 + tn2 * d for d in (.10, -.10) for q in bs4] + [tc + tn2 * .10, tc - tn2 * .10]; ft = [(i, (i + 1) % nb4, nb4 + (i + 1) % nb4, nb4 + i) for i in range(nb4)] + [((i + 1) % nb4, i, 2 * nb4) for i in range(nb4)] + [(nb4 + i, nb4 + (i + 1) % nb4, 2 * nb4 + 1) for i in range(nb4)]; addp(vt, ft, 2)
    co = raw_mesh("Obroza_gra", np.vstack(CVs) * CM, CFs); cme = co.data
    for m in gmats: cme.materials.append(m)
    cme.polygons.foreach_set("material_index", CMt); cme.uv_layers.new(name="UVMap").data.foreach_set("uv", np.array(CU, np.float32).ravel()); cme.shade_smooth(); select_only(co); bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.mesh.normals_make_consistent(inside=False); bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.shade_smooth_by_angle(angle=math.radians(50)); nco = len(cme.vertices); wc = np.zeros((nco, len(BN))); wc[:, BI["szyja1"]] = .5; wc[:, BI["szyja2"]] = .5; gbind(co, wc, np.zeros(nco)); co.name = "Obroza"; cme.name = "Obroza"
    select_only(GA, o, co)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_yup=True, export_apply=False, export_animations=False, export_skins=True, export_influence_nb=4, export_all_influences=False, export_def_bones=False, export_rest_position_armature=True,
                              export_vertex_color="ACTIVE", export_all_vertex_colors=False, export_image_format="AUTO", export_tangents=False, export_morph=False, export_cameras=False, export_lights=False, export_extras=False)
    tn3 = sum(len(p.vertices) - 2 for q in (o, co) for p in q.data.polygons); log(f"gra: {path} {os.path.getsize(path) / 1e6:.2f} MB, trojkaty {tn3}")
    return o, co, GA


os.makedirs(args.out, exist_ok=True); bpy.context.preferences.filepaths.save_version = 0
tr_n = sum(len(p.vertices) - 2 for o in DOG.objects if o.type == "MESH" for p in o.data.polygons); log(f"STATYSTYKI trojkaty={tr_n} wlosy={sum(len(h.data.curves) for h in HAIR)} kosci={len(BN)}")
GLB = os.path.join(args.out, "pies_gra.glb"); BL = os.path.join(args.out, "pies.blend")
if not (args.tylko_gra or args.bez_blend):
    set_pose(POSES["bok"]); scene.camera = CAMS[4]; r.resolution_x, r.resolution_y = CAMS[4]["res_x"], CAMS[4]["res_y"]; bpy.ops.file.pack_all(); bpy.ops.wm.save_as_mainfile(filepath=BL, compress=True, copy=True); log(f"BLEND {BL} {os.path.getsize(BL) / 1e6:.1f} MB")
if args.render:
    rd = os.path.join(args.out, "rendery"); os.makedirs(rd, exist_ok=True)
    for o in CAMS:
        if args.kamera and not any(k in o.name for k in args.kamera.split(",")): continue
        render_cam(o, os.path.join(rd, o.name + ".png"), args.skala or (50 if args.podglad else 100))
if args.pozy:
    os.makedirs(args.pozy, exist_ok=True); look_cam("poza_bok", "bok", (-270, 60, 62), (0, 0, 32), 62, (1000, 750)); look_cam("poza_skos", "bok", (-175, 190, 92), (0, 3, 30), 58, (1000, 750))
    for n_, (rot, dp) in test_poses().items():
        for o in CAMS[-2:]: set_pose(rot, tuple(q / CM for q in dp)); scene.camera = o; r.resolution_x, r.resolution_y = 1000, 750; r.resolution_percentage = 100; shot(os.path.join(args.pozy, f"{n_}_{o.name[5:]}.png"))
if args.tylko_gra or args.gra or not (args.bez_gry or os.path.exists(GLB)): build_game(GLB)        # na końcu, bo przestawia materiały i światła do wypalania
elif os.path.exists(GLB): log("GLB juz istnieje - zostaje bez zmian (--gra buduje od nowa)")
shutil.rmtree(TMP, ignore_errors=True); log("KONIEC")
