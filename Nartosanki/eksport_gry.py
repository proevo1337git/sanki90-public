# Nartosanki do gry: lżejsza siatka i wypalony atlas w tekstury/. Do Gra/dane pakuje je potem Gra/narzedzia/nartosanki_atlas.py.
#   blender -b --factory-startup nartosanki.blend --python eksport_gry.py [-- szybko]
# Druga warstwa UV niesie znaczniki: u = metal, v = część skrętna (kierownica z przednią nartą).
import bpy, os, sys, re, math, numpy as np
TU = os.path.dirname(os.path.abspath(__file__)); CEL = os.path.join(TU, 'tekstury', 'gra.glb'); SZ = 'szybko' in sys.argv; N = 1024 if SZ else 2048
SKALA, PRZES = 1.08, .20                                          # w grze: z = -(y * SKALA - PRZES); te same liczby są w Gra/src/nartosanki.js
SKRET = re.compile(r'^(kierownica|nosek|oslona_|raczka_|znak|wspornik_kier|spaw_kier|zacisk|ramie_zacisku|tulejka|nakretka_zac|sruba_zac|podkladka$|rura_wewn|rura_dolna|spaw_dolny|spaw_ucho|ucho_|zaczep|widelki|policzek_wid|sruba_wid|sruba_b|podstawa_(blok|g|p)$|narta_przednia|naklejka|blaszka|nit_|petla|wezel|ogonek|strzep)')
CEL_TR = [(r'^raczka', 2800), (r'^siedzisko', 4200), (r'^wspornik(_L)?$', 2400), (r'^narta_(prawa|lewa)$', 1500), (r'^narta_przednia$', 1300), (r'_slizg$', 420), (r'^rama$', 2200), (r'^(scieg|lamowka)', 500), (r'^strzep', 600), (r'^wezel', 1100), (r'^spaw_(glowki|kier)', 420), (r'^spaw', 110), (r'^wspornik_kier', 1100), (r'^skrzynka', 1100), (r'^(szew|sruba|nakretka|trzpien)', 100)]
WAGA = [(r'^(raczka|oslona|znak|naklejka|wspornik_kier|zacisk|ramie_zacisku|kierownica|ramka_ped|karby)', 1.5), (r'^(spaw|sruba|nakretka)', 1.2), (r'_slizg$', .45)]
MET = {'ocynk', 'cynk_zolty', 'sruby', 'chrom'}
C = bpy.context; S = C.scene; wez = lambda L, n, d: next((w for r, w in L if re.search(r, n)), d)
def wybierz(*o): bpy.ops.object.select_all(action='DESELECT'); [q.select_set(True) for q in o]; C.view_layer.objects.active = o[0]
for o in list(bpy.data.objects):
    if o.type != 'MESH' or o.name in ('podloga', 'sznurek'): bpy.data.objects.remove(o)
OB = sorted(bpy.data.objects, key=lambda o: o.name); tr = lambda me: sum(len(p.vertices) - 2 for p in me.polygons)
for o in OB:
    n = o.name; M = o.matrix_world.copy(); o.parent = None; o.data.transform(M); o.matrix_world.identity(); me = o.data; n0, cel = tr(me), wez(CEL_TR, n, max(150, tr(me) * .45))
    if n0 > cel * 1.1:
        wz = o.copy(); wz.data = me.copy(); S.collection.objects.link(wz); wybierz(o); m = o.modifiers.new('d', 'DECIMATE'); m.ratio = cel / n0; m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d')
        m = o.modifiers.new('n', 'DATA_TRANSFER'); m.object = wz; m.use_loop_data = True; m.data_types_loops = {'CUSTOM_NORMAL'}; m.loop_mapping = 'POLYINTERP_NEAREST'; bpy.ops.object.modifier_apply(modifier='n'); bpy.data.objects.remove(wz)
    if me.uv_layers: me.uv_layers[0].name = 'uv'
    else: me.uv_layers.new(name='uv')
    me.uv_layers.new(name='atlas'); f = me.uv_layers.new(name='znaczniki'); mt = [m.name in MET for m in me.materials]; k = np.zeros((len(me.loops), 2), np.float32); k[:, 1] = bool(SKRET.search(n))
    for p in me.polygons: k[p.loop_start:p.loop_start + p.loop_total, 0] = mt[p.material_index]
    f.data.foreach_set('uv', k.ravel()); a = me.attributes.new('waga', 'FLOAT', 'FACE'); a.data.foreach_set('value', np.full(len(me.polygons), wez(WAGA, n, 1.), np.float32))
print('skretne', [o.name for o in OB if SKRET.search(o.name)])
wybierz(*OB); bpy.ops.object.join(); J = C.object; J.name = 'nartosanki'; me = J.data; print('trojkaty', tr(me), 'wierzcholki', len(me.vertices))
# atlas: rozwinięcie, powiększenie tego, co jest blisko oczu, i ułożenie od nowa
me.uv_layers.active = me.uv_layers['atlas']; me.uv_layers['uv'].active_render = True; bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=math.radians(62), island_margin=0, area_weight=.3, correct_aspect=True, scale_to_bounds=False); bpy.ops.object.mode_set(mode='OBJECT')
u = np.empty(len(me.loops) * 2, np.float32); d = me.uv_layers['atlas'].data; d.foreach_get('uv', u); u = u.reshape(-1, 2); w = np.empty(len(me.polygons), np.float32); me.attributes['waga'].data.foreach_get('value', w); lt = np.array([p.loop_total for p in me.polygons]); u *= np.repeat(w, lt)[:, None]; d.foreach_set('uv', u.ravel())
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.select_all(action='SELECT'); bpy.ops.uv.pack_islands(rotate=True, scale=True, margin_method='FRACTION', margin=.0022, shape_method='CONCAVE'); bpy.ops.object.mode_set(mode='OBJECT')
d = me.uv_layers['atlas'].data; d.foreach_get('uv', u.ravel()); u = np.empty(len(me.loops) * 2, np.float32); d.foreach_get('uv', u); u = u.reshape(-1, 2); print('uv', u.min(0), u.max(0)); q = 0
for p in me.polygons: a = u[p.loop_start:p.loop_start + p.loop_total]; q += abs(np.dot(a[:, 0], np.roll(a[:, 1], 1)) - np.dot(a[:, 1], np.roll(a[:, 0], 1))) / 2
print('zapelnienie', round(q, 3))
# wypalanie: barwa, szorstkość, normalna i zacienienie
S.render.engine = 'CYCLES'; cp = C.preferences.addons['cycles'].preferences; cp.compute_device_type = 'OPTIX'; cp.get_devices(); [setattr(x, 'use', x.type != 'CPU') for x in cp.devices]; S.cycles.device = 'GPU'; S.render.bake.margin = 6; S.render.bake.use_clear = False
if not S.world: S.world = bpy.data.worlds.new('w')
S.world.light_settings.distance = .12; os.makedirs(os.path.join(TU, 'tekstury'), exist_ok=True); wybierz(J); MA = [m for m in me.materials]
def wypal(co, typ, pr):
    im = bpy.data.images.new('gra_' + co, N, N, alpha=False, is_data=co != 'kolor'); co_ = []
    for M in dict.fromkeys(MA):
        T = M.node_tree; q = T.nodes.new('ShaderNodeTexImage'); q.image = im; T.nodes.active = q; co_.append((T, q))
        if co in ('kolor', 'szorstkosc'):
            b = T.nodes['Principled BSDF'].inputs['Base Color' if co == 'kolor' else 'Roughness']; e = T.nodes.new('ShaderNodeEmission'); wy = next(x for x in T.nodes if x.type == 'OUTPUT_MATERIAL'); st = wy.inputs[0].links[0].from_socket
            if b.is_linked: T.links.new(b.links[0].from_socket, e.inputs[0])
            else: e.inputs[0].default_value = tuple(b.default_value) if co == 'kolor' else (b.default_value,) * 3 + (1,)
            T.links.new(e.outputs[0], wy.inputs[0]); co_[-1] += (e, st, wy)
    S.cycles.samples = pr; bpy.ops.object.bake(type=typ); im.filepath_raw = os.path.join(TU, 'tekstury', f'gra_{co}.png'); im.file_format = 'PNG'; im.save(); print('wypalone', co)
    for T, q, *r in co_:
        if r: T.links.new(r[1], r[2].inputs[0]); T.nodes.remove(r[0])
        T.nodes.remove(q)
wypal('kolor', 'EMIT', 24); wypal('szorstkosc', 'EMIT', 12); wypal('normalna', 'NORMAL', 24); wypal('ao', 'AO', 64 if SZ else 200)
me.uv_layers.remove(me.uv_layers['uv']); me.materials.clear(); me.polygons.foreach_set('material_index', [0] * len(me.polygons)); me.attributes.remove(me.attributes['waga'])
v = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3) * SKALA; v[:, 1] -= PRZES; me.vertices.foreach_set('co', v.ravel()); me.update(); print('wymiary w grze (x, y, z)', v[:, [0, 2, 1]].min(0) * (1, 1, 1), v[:, [0, 2, 1]].max(0), [l.name for l in me.uv_layers])
wybierz(J); bpy.ops.export_scene.gltf(filepath=CEL, use_selection=True, export_format='GLB', export_yup=True, export_materials='NONE', export_normals=True, export_texcoords=True, export_apply=True); print('zapisano', os.path.getsize(CEL))
