"""Inside Blender (headless, --factory-startup): skeleton and weights of a quadruped with back appendage chains.

  blender -b --factory-startup --python Pipeline/rig/chain_quadruped_rig_blender.py -- --low LOW.blend --out DIR
          [--chains 6] [--chain-bones 8] [--influences 8] [--plan PLAN.json]

The low (one mesh, object <Name>_Low, metres, Z up, head toward -Y) is moved so the centre of its feet sits at the
origin on the ground; Pipeline/rig/chain_quadruped_skeleton.py (system python) measures the joints and the weights on
it; this script builds the armature `Armature` (root at the origin, bones along +Y of their frame, roll with local Z
up on the trunk and forward on the limbs and chains), the vertex groups and the Armature modifier. Faces, UVs and
materials are untouched. Writes DIR/rig.blend, DIR/rig-report.json and DIR/work/ (mesh.npz, skeleton.json,
weights.npz). The low file is only read."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

HERE = Path(__file__).resolve().parent
LIMB = ('scapula', 'upperarm', 'forearm', 'wrist', 'hand', 'toe_', 'thigh', 'shin', 'hock', 'foot', 'chain_')


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--chains', type=int, default=6)
    p.add_argument('--chain-bones', type=int, default=8)
    p.add_argument('--influences', type=int, default=8)
    p.add_argument('--plan')
    a = p.parse_args(argv)
    out = Path(a.out).resolve()
    work = out / 'work'
    work.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(Path(a.low).resolve()))
    bpy.context.preferences.filepaths.save_version = 0
    meshes = [o for o in bpy.data.objects if o.type == 'MESH']
    lows = [o for o in meshes if o.name.endswith('_Low')]
    if len(lows) != 1 or len(meshes) != 1:
        raise SystemExit(f'the low file must hold one mesh named <Name>_Low, found {[o.name for o in meshes]}')
    low = lows[0]
    for o in list(bpy.data.objects):
        if o is not low:
            bpy.data.objects.remove(o)
    low.parent = None
    me = low.data
    me.transform(low.matrix_world)
    low.matrix_world.identity()
    n = len(me.vertices)
    V = np.empty(n * 3, np.float64)
    me.vertices.foreach_get('co', V)
    V = V.reshape(-1, 3)
    height = float(V[:, 2].max() - V[:, 2].min())
    feet = V[V[:, 2] < V[:, 2].min() + 0.04 * height]
    move = -np.array([(feet[:, 0].min() + feet[:, 0].max()) / 2, (feet[:, 1].min() + feet[:, 1].max()) / 2, V[:, 2].min()])
    V += move
    me.vertices.foreach_set('co', V.ravel())
    me.update()
    me.calc_loop_triangles()
    T = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get('vertices', T)
    arrays = {'V': V, 'T': T.reshape(-1, 3)}
    layers = json.loads(Path(a.plan).read_text(encoding='utf8')).get('rigid_layers') if a.plan else None
    if layers:                                             # the vertices of the faces the region ID paints as bone
        layer = me.attributes.get('id_layer')
        if layer is None or layer.domain != 'FACE':
            raise SystemExit('the plan names rigid_layers and the low has no face layer id_layer')
        value, face = np.empty(len(me.polygons), np.int32), np.empty(len(me.loop_triangles), np.int32)
        layer.data.foreach_get('value', value)
        me.loop_triangles.foreach_get('polygon_index', face)
        arrays['rigid'] = np.zeros(n, bool)
        arrays['rigid'][np.unique(arrays['T'][np.isin(value[face], layers)])] = True
    np.savez(work / 'mesh.npz', **arrays)
    cmd = ['python', str(HERE / 'chain_quadruped_skeleton.py'), str(work / 'mesh.npz'), str(work), '--chains', str(a.chains),
           '--chain-bones', str(a.chain_bones), '--influences', str(a.influences)]
    if a.plan:
        cmd += ['--plan', str(Path(a.plan).resolve())]
    run = subprocess.run(cmd, capture_output=True, text=True)
    if run.returncode != 0 or not (work / 'skeleton.json').is_file():
        raise SystemExit('skeleton measurement failed: ' + (run.stdout + run.stderr)[-800:])
    skeleton = json.loads((work / 'skeleton.json').read_text(encoding='utf8'))
    weights = np.load(work / 'weights.npz')

    arm_data = bpy.data.armatures.new('Armature')
    arm = bpy.data.objects.new('Armature', arm_data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    short = []
    for bone in skeleton['bones']:
        eb = arm_data.edit_bones.new(bone['name'])
        eb.head, eb.tail = Vector(bone['head']), Vector(bone['tail'])
        if (eb.tail - eb.head).length < 0.005 * height:
            short.append(bone['name'])
            eb.tail = eb.head + Vector((0, 0, 0.005 * height))
        eb.align_roll(Vector((0, -1, 0)) if bone['name'].startswith(LIMB) else Vector((0, 0, 1)))
        eb.use_deform = bone['deform']
        if bone['parent']:
            eb.parent = arm_data.edit_bones[bone['parent']]
    bpy.ops.object.mode_set(mode='OBJECT')
    low.vertex_groups.clear()
    deform = skeleton['deform_bones']
    groups = [low.vertex_groups.new(name=name) for name in deform]
    rows, cols, vals = (weights[k] for k in ('rows', 'cols', 'vals'))
    for r, c, w in zip(rows.tolist(), cols.tolist(), vals.tolist()):
        groups[c].add([r], w, 'REPLACE')
    if len(weights['ribs']):                                # the animation tools keep the legs out of the rib cage
        cage = np.zeros(n, bool)
        cage[weights['ribs']] = True
        me.attributes.new('rib_cage', 'BOOLEAN', 'POINT').data.foreach_set('value', cage)
    for mod in list(low.modifiers):
        if mod.type == 'ARMATURE':
            low.modifiers.remove(mod)
    mod = low.modifiers.new('Armature', 'ARMATURE')
    mod.object = arm
    low.parent = arm
    per_vertex = np.bincount(rows, minlength=n)
    total = np.bincount(rows, vals, n)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'rig.blend'), compress=True)
    report = {
        'low': a.low, 'object': low.name, 'vertices': n, 'triangles': len(T) // 3, 'height_m': round(height, 4),
        'ground_translation_m': [round(float(c), 5) for c in move],
        'bone_count': skeleton['bone_count'], 'deform_bone_count': len(deform),
        'deform_share': round(len(deform) / skeleton['bone_count'], 4),
        'unweighted_vertices': int((total < 0.99).sum()), 'max_influences': int(per_vertex.max()),
        'influence_limit': a.influences, 'short_bones_lengthened': short,
        'chain_count': a.chains, 'chain_bones': a.chain_bones, 'plan': a.plan,
        'rigid': {'layers': layers, **skeleton['rigid']},
        'measurement': {k: skeleton[k] for k in ('chain_cut_z', 'mean_edge_m', 'blend_width_m', 'folds', 'mouth_z', 'chains',
                                                 'legs', 'plan_joints', 'ratios')},
        'bones': {b['name']: {'head': b['head'], 'tail': b['tail'], 'parent': b['parent'], 'deform': b['deform']}
                  for b in skeleton['bones']},
    }
    (out / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('RIG', json.dumps({k: report[k] for k in ('bone_count', 'deform_bone_count', 'vertices', 'unweighted_vertices',
                                                    'max_influences')}))


main()
