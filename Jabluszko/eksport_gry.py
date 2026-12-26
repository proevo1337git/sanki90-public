# Jabłuszko do gry: lżejsza siatka z normalnymi z gęstego modelu (Gra/dane/jabluszko.glb). Obrazy skleja potem Gra/narzedzia/jabluszko_atlas.py.
#   blender -b --factory-startup jabluszko.blend --python eksport_gry.py
import bpy, os, numpy as np
TU = os.path.dirname(os.path.abspath(__file__)); CEL = os.path.join(TU, '..', 'Gra', 'dane', 'jabluszko.glb')
X0, X1, Y0, Y1 = -.222, .222, -.186, .346                          # wycinek rzutu z góry, wspólny z jabluszko_atlas.py
J = bpy.data.objects['jabluszko']; ZE = [o for o in bpy.data.objects if o.name.startswith('zebro')]; print('czesci', [o.name for o in bpy.data.objects])
for o in list(bpy.data.objects):
    if o is not J and o not in ZE: bpy.data.objects.remove(o)
def wybierz(o): bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active = o
for o in ZE: M = o.matrix_world.copy(); o.parent = None; o.matrix_world = J.matrix_world.inverted() @ M
J.matrix_world.identity(); wz = J.copy(); wz.data = J.data.copy(); bpy.context.scene.collection.objects.link(wz); wz.name = 'wzor'
wybierz(J); m = J.modifiers.new('d', 'DECIMATE'); n0 = sum(len(p.vertices) - 2 for p in J.data.polygons); m.ratio = 24000 / n0; m.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier='d')
J.data.polygons.foreach_set('use_smooth', [True] * len(J.data.polygons)); m = J.modifiers.new('n', 'DATA_TRANSFER'); m.object = wz; m.use_loop_data = True; m.data_types_loops = {'CUSTOM_NORMAL'}; m.loop_mapping = 'POLYINTERP_NEAREST'; bpy.ops.object.modifier_apply(modifier='n'); bpy.data.objects.remove(wz)
def uv(o, dol=None):
    me = o.data; n = len(me.loops); li = np.empty(n, np.int32); me.loops.foreach_get('vertex_index', li); u = np.empty(2 * n, np.float32); w = me.uv_layers[0].data; w.foreach_get('uv', u); u = u.reshape(-1, 2); x, y = u[:, 0] * .6 - .3, u[:, 1] * .6 - .22; s = np.zeros(n)
    for p in me.polygons: s[p.loop_start:p.loop_start + p.loop_total] = 1 if dol else p.material_index
    a = np.clip((x - X0) / (X1 - X0), .004, .996); w.foreach_set('uv', np.c_[(a + s) / 2, np.clip((y - Y0) / (Y1 - Y0), .003, .997)].astype(np.float32).ravel()); w[0]
uv(J); [uv(o, True) for o in ZE]
bpy.ops.object.select_all(action='DESELECT'); [o.select_set(True) for o in ZE + [J]]; bpy.context.view_layer.objects.active = J; bpy.ops.object.join(); J.data.materials.clear()
me = J.data; me.polygons.foreach_set('material_index', [0] * len(me.polygons)); print('trojkaty', sum(len(p.vertices) - 2 for p in me.polygons), 'wierzcholki', len(me.vertices)); v = np.empty(len(me.vertices) * 3); me.vertices.foreach_get('co', v); v = v.reshape(-1, 3); print('wymiary', v.min(0), v.max(0)); q = v[(np.abs(v[:, 1] - .30) < .03) & (np.abs(v[:, 0]) < .03)]; print('uchwyt', q.min(0), q.max(0))
wybierz(J); bpy.ops.export_scene.gltf(filepath=CEL, use_selection=True, export_format='GLB', export_yup=True, export_materials='NONE', export_normals=True, export_texcoords=True, export_apply=True); print('zapisano', os.path.getsize(CEL))
