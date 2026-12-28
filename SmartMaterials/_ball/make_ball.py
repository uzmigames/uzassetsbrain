"""The mesh every material is shown on: our own shader ball, a ball on a foot with a porthole that opens on an inner ball, a groove, a raised band and studs, so that each kind of mask
(occlusion, edges, drips, flat and round surface) has a place to act.
  Tools/mesh-venv/Scripts/python.exe make_ball.py      writes Ball.obj, Ball.glb, Ball_{Normal,AO,Curvature}.png (2048, 16 bit) and ball.json beside this file
The shape is a distance field, cut into a high of 1.6 mm; Blender makes the low, its UV and the bake."""
import json, os, subprocess, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; HIGH = ROOT / '_tmp/uzp-materials/ball-high.npz'; SIZE = 2048; TRIS = 40000
BLENDER = os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe'


def shape():
    from skimage.measure import marching_cubes
    h = .0016; x, y, z = (np.arange(a, b, h, dtype=np.float32) for a, b in ((-.265, .265), (-.265, .265), (-.305, .265))); X, Y, Z = np.meshgrid(x, y, z, indexing='ij', sparse=True)
    def mn(a, b, k): q = np.maximum(k - np.abs(a - b), 0) / k; return np.minimum(a, b) - q * q * k / 4       # union and cut with a rounded edge of about k / 2
    def mx(a, b, k): return -mn(-a, -b, k)
    r = np.sqrt(X * X + Y * Y + Z * Z); q = np.sqrt(X * X + Y * Y); d = np.array([.38, -.86, .30]); d /= np.linalg.norm(d); ang = np.arccos(np.clip((X * d[0] + Y * d[1] + Z * d[2]) / np.maximum(r, 1e-6), -1, 1)); A = np.radians
    ball = r - .25; band = mx(np.abs(Z + .085) - .017, r - .2585, .006); ball = mn(ball, band, .005)                                                # raised band under the belly
    ball = mx(ball, -(np.maximum(np.abs(Z + .125) - .0045, .241 - r)), .005)                                                                          # thin groove below it
    rim = np.maximum((np.abs(ang - A(43)) - A(4.5)) * r, np.abs(r - .25) - .008); ball = mn(ball, rim, .008)                                          # rim of the porthole
    hole = np.maximum((ang - A(37)) * r, .188 - r); under = np.maximum(np.maximum((ang - A(47)) * r, .188 - r), r - .214); ball = mx(ball, -np.minimum(hole, under), .007)      # porthole, the inner ball in it, a dark gap round it
    neck = np.maximum(q - .135, np.abs(Z + .235) - .045); foot = mx(q - .195, np.abs(Z + .278) - .018, .016); body = mn(mn(ball, neck, .03), foot, .02)
    for k in range(10): a = A(36 * k + 18); body = mn(body, np.sqrt((X - .172 * np.cos(a)) ** 2 + (Y - .172 * np.sin(a)) ** 2 + (Z + .260) ** 2) - .0125, .004)                      # studs on the foot
    v, f, n, _ = marching_cubes(body.astype(np.float32), 0, spacing=(h, h, h)); v += [x[0], y[0], z[0]]; HIGH.parent.mkdir(parents=True, exist_ok=True); np.savez(HIGH, v=v.astype(np.float32), f=f[:, ::-1].astype(np.int32)); print('HIGH', len(v), len(f), np.ptp(v, axis=0).round(3))


def low():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True); D = np.load(HIGH); s = bpy.context.scene
    def mesh(name): m = bpy.data.meshes.new(name); m.from_pydata(D['v'].tolist(), [], D['f'].tolist()); m.update(); o = bpy.data.objects.new(name, m); s.collection.objects.link(o); return o
    hi, lo = mesh('High'), mesh('Ball'); v = np.empty(len(hi.data.polygons) * 3); hi.data.polygons.foreach_get('normal', v); c = np.empty_like(v); hi.data.polygons.foreach_get('center', c)
    if (v.reshape(-1, 3) * c.reshape(-1, 3)).sum(1).mean() < 0: hi.data.flip_normals(); lo.data.flip_normals()
    act = lambda o: (bpy.ops.object.select_all(action='DESELECT'), o.select_set(True), setattr(bpy.context.view_layer.objects, 'active', o))
    act(lo); m = lo.modifiers.new('d', 'DECIMATE'); m.ratio = TRIS / len(lo.data.polygons); bpy.ops.object.modifier_apply(modifier='d')
    for o in (hi, lo): act(o); bpy.ops.object.shade_smooth()
    act(lo); bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT'); bpy.ops.uv.smart_project(angle_limit=np.radians(72), island_margin=.004, area_weight=.6); bpy.ops.object.mode_set(mode='OBJECT')
    mt = bpy.data.materials.new('Body'); mt.use_nodes = True; lo.data.materials.append(mt); node = mt.node_tree.nodes.new('ShaderNodeTexImage'); mt.node_tree.nodes.active = node
    mh = bpy.data.materials.new('High'); mh.use_nodes = True; hi.data.materials.append(mh); t = mh.node_tree; e = t.nodes.new('ShaderNodeEmission'); g = t.nodes.new('ShaderNodeNewGeometry'); r = t.nodes.new('ShaderNodeMapRange'); r.inputs['From Min'].default_value, r.inputs['From Max'].default_value = .44, .56
    out = next(n for n in t.nodes if n.type == 'OUTPUT_MATERIAL'); t.links.new(g.outputs['Pointiness'], r.inputs['Value']); t.links.new(r.outputs[0], e.inputs['Color'])
    sys.path.insert(0, str(ROOT / 'Pipeline/archive/blender/render')); import blender_render_standard as standard
    s.render.engine = 'CYCLES'; print('device', standard.use_gpu(s)); s.world = bpy.data.worlds.new('w'); s.world.light_settings.distance = .12; b = s.render.bake; b.use_selected_to_active = True; b.cage_extrusion = .004; b.max_ray_distance = .010; b.margin = 16; s.view_settings.view_transform = 'Raw'; i = s.render.image_settings; i.file_format = 'PNG'; i.color_depth = '16'
    act(lo); hi.select_set(True); bpy.context.view_layer.objects.active = lo
    for k, kind in (('Normal', 'NORMAL'), ('AO', 'AO'), ('Curvature', 'EMIT')):
        if k == 'Curvature': t.links.new(e.outputs[0], out.inputs['Surface'])
        img = bpy.data.images.new(k, SIZE, SIZE, float_buffer=True, is_data=True); node.image = img; s.cycles.samples = {'AO': 128}.get(k, 8); bpy.ops.object.bake(type=kind)
        i.color_mode = 'RGB' if k == 'Normal' else 'BW'; img.save_render(str(HERE / f'Ball_{k}.png'), scene=s)      # UzPainter takes the normal in 16 bits RGB and the others in grey, at the size of the texture set
    act(lo); bpy.ops.wm.obj_export(filepath=str(HERE / 'Ball.obj'), export_selected_objects=True, export_triangulated_mesh=True)
    bpy.ops.export_scene.gltf(filepath=str(HERE / 'Ball.glb'), use_selection=True, export_materials='EXPORT', export_image_format='NONE')      # the same low, for UzCatalog
    (HERE / 'ball.json').write_text(json.dumps({'size': SIZE, 'extent_cm': round(max(lo.dimensions) * 100, 2), 'triangles': len(lo.data.polygons)}) + '\n'); print('BALL', (HERE / 'ball.json').read_text().strip())


if 'bpy' in sys.modules or 'blender' in Path(sys.executable).name.lower() or '--low' in sys.argv: low()
else:
    shape(); p = subprocess.run([BLENDER, '-b', '--factory-startup', '--python-exit-code', '1', '--python', __file__, '--', '--low'], capture_output=True, text=True, errors='replace', creationflags=0x08000000); print('\n'.join(l for l in p.stdout.splitlines() if l.startswith(('BALL', 'device', 'Error')))); print(p.stderr[-1800:] if p.returncode else '')
