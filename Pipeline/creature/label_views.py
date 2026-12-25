"""blender -b --factory-startup --python label_views.py -- HIGH.blend(repo path) LEGEND.json VIEWS.json OUT export|views
export: OUT/high.npz (V, T in metres). views: clay (views/), flat legend colours (id-views/) and lit labels (labels-*.png) from the same cameras, spec.json."""
import bpy, json, math, os, sys, numpy as np
from mathutils import Matrix, Vector
high, leg, vw, out, mode = sys.argv[sys.argv.index('--') + 1:]; bpy.ops.wm.open_mainfile(filepath=os.path.abspath(high), load_ui=False); sc = bpy.context.scene; o = max((x for x in bpy.data.objects if x.type == 'MESH'), key=lambda x: len(x.data.polygons)); obj = o.name; me = o.data; out = os.path.abspath(out)
if mode == 'export':
    V = np.empty(len(me.vertices) * 3, np.float32); me.vertices.foreach_get('co', V); M = np.array(o.matrix_world); V = V.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]; T = np.empty(len(me.loops), np.int32); me.loops.foreach_get('vertex_index', T); assert len(T) == 3 * len(me.polygons)
    np.savez(out + '/high.npz', V=V.astype(np.float32), T=T.reshape(-1, 3)); print('EXPORT', len(V), len(T) // 3); sys.exit()
L = np.load(out + '/labels.npy'); assert len(L) == len(me.polygons); layers = json.load(open(leg, encoding='utf-8'))['layers']
rgb = np.array([l['rgb'] for l in layers], float) / 255; lin = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
me.materials.clear()
for i, c in enumerate(lin): m = bpy.data.materials.new(f'R{i}'); m.diffuse_color = (*c, 1); me.materials.append(m)
me.polygons.foreach_set('material_index', L.astype(np.int32)); me.update()
for x in bpy.data.objects:
    if x.type == 'MESH': x.hide_render = x is not o
sc.render.engine = 'BLENDER_WORKBENCH'; h = sc.display.shading; sc.world = sc.world or bpy.data.worlds.new('World'); sc.world.color = (0, 0, 0); sc.render.film_transparent = False; sc.render.resolution_x = sc.render.resolution_y = 1254; sc.render.resolution_percentage = 100; sc.view_settings.view_transform = 'Standard'
cam = bpy.data.objects.new('ViewCam', bpy.data.cameras.new('ViewCam')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; cam.data.clip_start = .0005; cam.data.clip_end = 200; V = {}
for n, (az, el, w, x, y, z) in json.load(open(vw))['views'].items():
    a, e = math.radians(az), math.radians(el); d = Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))); up = Vector((-math.sin(a) * math.sin(e), math.cos(a) * math.sin(e), math.cos(e)))
    V[n] = {'location': list(Vector((x, y, z)) + d * 20), 'forward': list(-d), 'up': list(up), 'right': list((-d).cross(up)), 'ortho_scale': w, 'resolution': 1254}
for d in ('views', 'id-views'): os.makedirs(f'{out}/{d}', exist_ok=True)
for kind, path in (('clay', 'views/{}.png'), ('id', 'id-views/{}.png'), ('lit', 'labels-{}.png')):
    h.light = 'FLAT' if kind == 'id' else 'STUDIO'; h.color_type = 'SINGLE' if kind == 'clay' else 'MATERIAL'; h.single_color = (.8, .8, .8); h.show_cavity = kind != 'id'; sc.display.render_aa = 'OFF' if kind == 'id' else '8'
    for n, v in V.items():
        cam.data.ortho_scale = v['ortho_scale']; cam.matrix_world = Matrix.Translation(Vector(v['location'])) @ Matrix((Vector(v['right']), Vector(v['up']), -Vector(v['forward']))).transposed().to_4x4(); sc.render.filepath = f'{out}/' + path.format(n); bpy.ops.render.render(write_still=True)
rel = lambda p: os.path.relpath(p, os.getcwd()).replace('\\', '/')
json.dump({'schema': 'part-views-v1', 'high': rel(os.path.abspath(high)), 'object': obj, 'views': V}, open(f'{out}/views/cameras.json', 'w'), indent=1)
json.dump({'high': rel(os.path.abspath(high)), 'object': obj, 'legend': rel(out + '/legend.json'), 'materials': {l['colour']: l['material'] for l in layers}, 'cameras': rel(out + '/views/cameras.json'), 'views': [{'camera': n, 'image': rel(f'{out}/id-views/{n}.png')} for n in V]}, open(f'{out}/spec.json', 'w'), indent=1)
json.dump({'high': rel(os.path.abspath(high))}, open(f'{out}/views-spec.json', 'w'), indent=1); print('LABEL VIEWS', len(V))
