"""Two eye spheres, separate objects, set into a high. blender -b --factory-startup --python eyes_blender.py -- BODY.glb OUT.glb PICKS.json VIEW_DIR
PICKS: {"radius": m, "out": m the sphere stands out of the surface at the pick, "at": [x,y,z] and "width" of the views the pixels were read in (square, camera level at az -A and A; "az": A, 75 if left out), "size": px, "R": [u,v], "L": [u,v]}; optional per eye: "out_L": m, "look_L": [x,y,z] when the skin round the socket is too rough to give the direction
R is the animal's right eye (view from az -A), L its left. The body is not touched. The front of the sphere (local +Z, where the pupil goes) looks away from the socket, almost level. OUT with "eyes" in its file name holds only the two spheres, any other name the body too. What was placed is written into PICKS. Examples: Docs/Creatures/Animals/Farm-Animals/eyes-Ox.json, eyes-Cow.json."""
import json, math, sys
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree
src, out, picks, views = sys.argv[sys.argv.index('--') + 1:]; p = json.load(open(picks)); bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.import_scene.gltf(filepath=src); sc = bpy.context.scene
src_out = lambda f: f.replace('\\', '/').split('/')[-1].lower()
body = next(o for o in sc.objects if o.type == 'MESH'); body.name = 'Body'; body.data.polygons.foreach_set('use_smooth', [True] * len(body.data.polygons)); me = body.data; M = body.matrix_world; tree = BVHTree.FromPolygons([M @ v.co for v in me.vertices], [f.vertices for f in me.polygons]); rec = {}; A = p.get('az', 75)
for side, az in (('R', -A), ('L', A)):
    a = math.radians(az); d = Vector((math.sin(a), -math.cos(a), 0)); right = Vector((math.cos(a), math.sin(a), 0)); u, v = p[side]; k = p['width'] / p['size']
    o = Vector(p['at']) + right * (u - p['size'] / 2) * k + Vector((0, 0, 1)) * (p['size'] / 2 - v) * k + d * 3; hit, n, *_ = tree.ray_cast(o, -d)
    near = [tree.ray_cast(o + right * x * p['radius'] * .8 + Vector((0, 0, y * p['radius'] * .8)), -d) for x in (-1, 0, 1) for y in (-1, 0, 1)]; n = sum((q[1] for q in near if q[0]), Vector()); n.z *= .3; n = Vector(p[f'look_{side}']) if f'look_{side}' in p else n; n.normalize()
    c = hit - n * (p['radius'] - p.get(f'out_{side}', p['out'])); bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=p['radius'], location=c, rotation=n.to_track_quat('Z', 'Y').to_euler()); e = bpy.context.object; e.name = e.data.name = f'Eye_{side}'; bpy.ops.object.shade_smooth()
    e.color = (.015, .012, .01, 1); rec[side] = {'centre_m': [round(x, 4) for x in c], 'looks_to': [round(x, 3) for x in n]}
body.color = (.55, .55, .55, 1); print(json.dumps(rec)); json.dump({**p, 'placed': rec}, open(picks, 'w'), indent=1); only = 'eyes' in src_out(out); [o.select_set(o != body or not only) for o in sc.objects]
bpy.ops.export_scene.gltf(filepath=out, export_format='GLB', export_materials='NONE', export_yup=True, use_selection=True)
cam = bpy.data.objects.new('c', bpy.data.cameras.new('c')); sc.collection.objects.link(cam); sc.camera = cam; cam.data.type = 'ORTHO'; sc.render.engine = 'BLENDER_WORKBENCH'; s = sc.display.shading; s.light = 'STUDIO'; s.color_type = 'OBJECT'; s.show_cavity = True; s.show_specular_highlight = True; s.background_type = 'VIEWPORT'; s.background_color = (.05, .05, .05); sc.view_settings.view_transform = 'Standard'; sc.render.resolution_x = sc.render.resolution_y = 700
for name, az, w in (('R', -A, 1), ('front', 0, 1.3), ('L', A, 1), ('tq', -40, 1.8)):
    a = math.radians(az); d = Vector((math.sin(a), -math.cos(a), .08)).normalized(); cam.location = Vector(p['at']) + d * 5; cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler(); cam.data.ortho_scale = w * p['width']; sc.render.filepath = f'{views}/eye-{name}.png'; bpy.ops.render.render(write_still=True)
