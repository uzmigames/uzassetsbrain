"""Inside Blender (headless, --factory-startup): skeleton and weights of a hexapod with a pressure sac and a plated crust.

  blender -b --factory-startup --python Pipeline/rig/hexapod_rig_blender.py -- --low LOW.blend --out DIR [--influences 8]
          [--skeleton hexapod_skeleton.py] [--plan PLAN.json]

The low (one mesh <Name>_Low, metres, Z up, head toward -Y, face attribute UV_region with the physical part and the mesh
property part_names) is moved so the centre of its feet sits at the origin on the ground; hexapod_skeleton.py (system
python) measures joints and weights; this script builds the armature `Armature` (bones along +Y of their frame, roll with
local Z up on the trunk and forward on the legs), the vertex groups and the Armature modifier. Faces, UVs and materials
are untouched. --skeleton: the measuring script of another body in this folder (serpent_skeleton.py), the same files in and
out; a body without feet is centred on what touches the ground. Writes DIR/rig.blend, DIR/rig-report.json and DIR/work/. The low file is only read."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
LIMB = ('coxa_', 'femur_', 'tibia_', 'claw_', 'jaw_', 'upperarm_', 'forearm_', 'thigh_', 'shin_', 'dome_', 'belly')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--skeleton', default='hexapod_skeleton.py')
    p.add_argument('--plan', help='what the measuring script cannot read on the low (dome_quadruped_skeleton.py)')
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    out = Path(a.out).resolve()
    work = out / 'work'
    work.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(Path(a.low).resolve()))
    bpy.context.preferences.filepaths.save_version = 0
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    if len(meshes) != 1 or not meshes[0].name.endswith('_Low'):
        raise SystemExit(f'the low file must hold one mesh named <Name>_Low, found {[o.name for o in meshes]}')
    low = meshes[0]
    for o in list(bpy.data.objects):
        if o is not low:
            bpy.data.objects.remove(o)
    low.parent = None
    me = low.data
    if 'UV_region' not in me.attributes or 'part_names' not in me:
        raise SystemExit('the low carries no part map (face attribute UV_region, mesh property part_names)')
    me.transform(low.matrix_world)
    low.matrix_world.identity()
    n = len(me.vertices)
    V = np.empty(n * 3, np.float64)
    me.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)
    height = float(np.ptp(V[:, 2]))
    feet = V[V[:, 2] < V[:, 2].min() + 0.04 * height]
    move = -np.array([(feet[:, 0].min() + feet[:, 0].max()) / 2, (feet[:, 1].min() + feet[:, 1].max()) / 2, V[:, 2].min()])
    V += move
    me.vertices.foreach_set('co', V.ravel())
    me.update()
    T = np.empty(len(me.polygons) * 3, np.int32)
    me.polygons.foreach_get('vertices', T)
    part = np.empty(len(me.polygons), np.int32)
    me.attributes['UV_region'].data.foreach_get('value', part)
    np.savez(work / 'mesh.npz', V=V, T=T.reshape(-1, 3), part=part, names=np.array(json.loads(me['part_names'])), move=move)
    run = subprocess.run(['python', str(HERE / a.skeleton), str(work / 'mesh.npz'), str(work), '--influences', str(a.influences), *(['--plan', a.plan] if a.plan else [])],
                         capture_output=True, text=True)
    if run.returncode != 0 or not (work / 'skeleton.json').is_file():
        raise SystemExit('skeleton measurement failed: ' + (run.stdout + run.stderr)[-1500:])
    skeleton = json.loads((work / 'skeleton.json').read_text(encoding='utf8'))
    weights = np.load(work / 'weights.npz')
    data = bpy.data.armatures.new('Armature')
    arm = bpy.data.objects.new('Armature', data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    for bone in skeleton['bones']:
        eb = data.edit_bones.new(bone['name'])
        eb.head, eb.tail = Vector(bone['head']), Vector(bone['tail'])
        eb.align_roll(Vector((0, -1, 0)) if bone['name'].startswith(LIMB) else Vector((0, 0, 1)))
        eb.use_deform = bone['deform']
        if bone['parent']:
            eb.parent = data.edit_bones[bone['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    low.vertex_groups.clear()
    groups = [low.vertex_groups.new(name=name) for name in skeleton['deform_bones']]
    rows, cols, vals = (weights[k] for k in ('rows', 'cols', 'vals'))
    for r, c, w in zip(rows.tolist(), cols.tolist(), vals.tolist()):
        groups[c].add([r], w, 'REPLACE')
    for mod in list(low.modifiers):
        if mod.type == 'ARMATURE':
            low.modifiers.remove(mod)
    low.modifiers.new('Armature', 'ARMATURE').object = arm
    low.parent = arm
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'rig.blend'), compress=True)
    used = np.bincount(cols, minlength=len(groups))
    report = {'low': a.low, 'object': low.name, 'vertices': n, 'triangles': len(part), 'height_m': round(height, 4),
              'ground_translation_m': [round(float(c), 5) for c in move], 'bone_count': skeleton['bone_count'],
              'deform_bone_count': len(groups), 'deform_bones_without_vertices': [g.name for g, k in zip(groups, used) if not k],
              'unweighted_vertices': int((np.bincount(rows, vals, n) < 0.99).sum()),
              'max_influences': int(np.bincount(rows, minlength=n).max()), 'influence_limit': a.influences,
              'measurement': skeleton['measurement'],
              'bones': {b['name']: {k: b[k] for k in ('head', 'tail', 'parent', 'deform')} for b in skeleton['bones']}}
    (out / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('RIG', json.dumps({k: report[k] for k in ('bone_count', 'deform_bone_count', 'vertices', 'unweighted_vertices', 'max_influences', 'deform_bones_without_vertices')}))


main()
