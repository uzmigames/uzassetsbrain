"""blender -b --factory-startup --python Pipeline/rig/hooked_serpent_looks_blender.py -- --rig rig.blend --poses poses.json --out DIR [--only pose,pose]
Looks at the posed low that the two ROM views hide, whole body in frame, coloured by what each part is; the posed vertices go to DIR/posed.npz."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
COLOUR = {'plate': (.16, .17, .20), 'skin': (.72, .58, .54), 'flesh': (.62, .10, .10), 'lining': (.35, .05, .10), 'tooth': (.90, .84, .62), 'hook': (.55, .42, .26)}
WORDS = (('tooth', ('tooth', 'teeth')), ('hook', ('hook', 'spike', 'tip', 'claw')), ('lining', ('mouth', 'lining', 'palate')), ('flesh', ('flap', 'gum', 'flesh', 'throat')),
         ('plate', ('shield', 'plate', 'slab', 'roof', 'skull', 'scale', 'tile')), ('skin', ('skin', 'body', 'mandible', 'jaw', 'arm', 'neck', 'belly', 'flank', 'tube')))
VIEW = {'top': (0, 89.9), 'back': (150, 35), 'front': (0, 8), 'mouth': (28, -4), 'low': (70, 8), 'other': (-65, 12), 'side': (90, 0), 'quarter': (40, 20)}
LOOKS = {'rest': ['quarter'], 'gape': ['mouth:head', 'front:head'], 'bite': ['mouth:head', 'front:head'], 'coil_left': ['top', 'quarter', 'other'], 'coil_right': ['top', 'back'],
         'raised': ['quarter', 'low', 'back', 'side:neck'], 'arch_up': ['low'], 'hooks_forward': ['side:front'], 'hooks_back': ['side:front']}

p = argparse.ArgumentParser()
p.add_argument('--rig', required=True)
p.add_argument('--poses', required=True)
p.add_argument('--out', required=True)
p.add_argument('--only')
a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
out = Path(a.out).resolve()
out.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=str(Path(a.rig).resolve()))
arm = bpy.data.objects['Armature']
low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
me = low.data
names = json.loads(me['part_names'])
kind = [next((k for k, w in WORDS if any(x in n.lower() for x in w)), 'skin') for n in names]
part = np.empty(len(me.polygons), np.int32)
me.attributes['UV_region'].data.foreach_get('value', part)
me.materials.clear()
order = list(COLOUR)
for k in order:
    m = bpy.data.materials.new(k)
    m.diffuse_color = (*COLOUR[k], 1)
    me.materials.append(m)
me.polygons.foreach_set('material_index', np.array([order.index(k) for k in kind], np.int32)[part])
scene = bpy.context.scene
scene.render.engine = 'BLENDER_WORKBENCH'
sh = scene.display.shading
sh.light, sh.color_type, sh.show_cavity, sh.cavity_type, sh.show_shadows = 'STUDIO', 'MATERIAL', True, 'BOTH', True
scene.render.resolution_x, scene.render.resolution_y = 1500, 1100
scene.world = scene.world or bpy.data.worlds.new('World')
scene.world.color = (.45, .45, .47)
scene.view_settings.view_transform = 'Standard'
cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.type, cam.data.sensor_fit, cam.data.clip_end = 'ORTHO', 'HORIZONTAL', 100
dg = bpy.context.evaluated_depsgraph_get()
groups = [g.name for g in low.vertex_groups]
top = np.array([max(v.groups, key=lambda g: g.weight).group if v.groups else 0 for v in me.vertices])
index = {n: i for i, n in enumerate(groups)}
of_body = lambda n: int(n[5:7]) if n.startswith('body_') else int(arm.data.bones[n].parent.name[5:7]) if n.startswith('hook_') else 99
region = {'head': [i for n, i in index.items() if n == 'head' or n.startswith(('mandible', 'flap'))],
          'neck': [i for n, i in index.items() if n == 'head' or n.startswith(('mandible', 'flap')) or of_body(n) <= 10],
          'front': [i for n, i in index.items() if of_body(n) <= 8]}
poses = json.loads(Path(a.poses).read_text(encoding='utf8'))['poses']
posed, made = {}, []
for pose, turns in poses.items():
    if a.only and pose not in a.only.split(','):
        continue
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    for bone, (axis, deg) in sorted(turns.items(), key=lambda t: len(arm.pose.bones[t[0]].parent_recursive)):
        pb = arm.pose.bones[bone]
        if axis == 'MOVE':
            pb.matrix = Matrix.Translation(Vector(deg)) @ pb.matrix
        else:
            vec = {'X': Vector((-1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}[axis] if isinstance(axis, str) else Vector(axis)
            head = pb.head.copy()
            pb.matrix = Matrix.Translation(head) @ Matrix.Rotation(math.radians(deg), 4, vec) @ Matrix.Translation(-head) @ pb.matrix
        bpy.context.view_layer.update()
    dg.update()
    ev = low.evaluated_get(dg)
    co = np.empty(len(me.vertices) * 3, np.float32)
    ev.to_mesh().vertices.foreach_get('co', co)
    ev.to_mesh_clear()
    co = co.reshape(-1, 3)
    posed[pose] = co
    for look in LOOKS.get(pose, []):
        view, _, where = look.partition(':')
        P = co[np.isin(top, region[where])] if where else co
        az, el = map(math.radians, VIEW[view])
        d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))
        cam.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
        R = np.array(cam.rotation_euler.to_matrix())
        q = P @ R
        mid = (q.min(0) + q.max(0)) / 2
        cam.location = Vector(R @ mid) + d * 20
        span = np.ptp(q, axis=0)
        cam.data.ortho_scale = max(span[0], span[1] * 1500 / 1100) * 1.08
        name = f'{pose}-{view}'
        scene.render.filepath = str(out / f'{name}.png')
        bpy.ops.render.render(write_still=True)
        made.append(name)
T = np.empty(len(me.polygons) * 3, np.int32)
me.polygons.foreach_get('vertices', T)
W = np.zeros((len(me.vertices), len(groups)), np.float32)
for v in me.vertices:
    for g in v.groups:
        W[v.index, g.group] = g.weight
np.savez(out / 'posed.npz', T=T.reshape(-1, 3), part=part, names=np.array(names), kind=np.array(kind), top=top, groups=np.array(groups), W=W,
         parent=np.array([next((p.name for p in arm.data.bones[g].parent_recursive), '') for g in groups]), **{'pose_' + k: v for k, v in posed.items()})
(out / 'looks.json').write_text(json.dumps(made), encoding='utf8')
print('LOOKS', len(made))
