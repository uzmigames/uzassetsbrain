"""Inside Blender (headless, --factory-startup): the two ends of chain_quadruped_anim_stage.py.

  blender -b --factory-startup --python Pipeline/rig/chain_quadruped_anim_blender.py -- dump  --rig RIG.blend --out DIR
  blender -b --factory-startup --python Pipeline/rig/chain_quadruped_anim_blender.py -- apply --rig RIG.blend --out DIR
          --clips DIR/clips.json --arrays DIR/clips.npz --name NAME [--review DIR] [--tiles 8]

dump: DIR/rig.npz (vertices, triangles, weights, rib cage vertices) and DIR/bones.json (head, tail, parent, deform; parent first) of the
one armature and its one skinned mesh, in world metres.
apply: one action per clip on the armature, a rotation key per frame on the bones that move and one key on the others,
location keys on the pelvis only (or, when the arrays carry <clip>__shift, (samples, bones, 3) translations in the rest
frame carried by the parent, on every bone that moves), no scale keys; DIR/animations.blend; DIR/fbx/A_<NAME>_<clip>.fbx, the armature alone
with the axes, units and deform-bone rule of the delivered mesh (export_split_regions_blender.py); DIR/readback.json,
the bone heads of every action read back from the posed armature, for the stage to compare with what was authored; and
with --review, --tiles frames of every clip from the side and the front three-quarter. The rig file is only read."""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Quaternion, Vector


def open_rig(path):
    bpy.ops.wm.open_mainfile(filepath=str(Path(path).resolve()))
    bpy.context.preferences.filepaths.save_version = 0
    arms = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    meshes = [o for o in bpy.data.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)]
    if len(arms) != 1 or len(meshes) != 1:
        raise SystemExit(f'one armature and one skinned mesh required, found {len(arms)} and {len(meshes)}')
    arm, mesh = arms[0], meshes[0]
    if max(abs(arm.matrix_world[i][j] - (i == j)) for i in range(4) for j in range(4)) > 1e-6:
        raise SystemExit('the armature must sit at the world origin without rotation or scale')
    return arm, mesh


def ordered(arm):
    out, queue = [], [b for b in arm.data.bones if b.parent is None]
    while queue:
        b = queue.pop(0)
        out.append(b)
        queue += list(b.children)
    return out


def dump(a):
    arm, mesh = open_rig(a.rig)
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    bones = {b.name: {'head': list(b.head_local), 'tail': list(b.tail_local), 'deform': b.use_deform,
                      'parent': b.parent.name if b.parent else None} for b in ordered(arm)}
    (out / 'bones.json').write_text(json.dumps(bones, indent=1), encoding='utf8')
    me = mesh.data
    me.calc_loop_triangles()
    V = np.array([(mesh.matrix_world @ v.co)[:] for v in me.vertices])
    T = np.array([t.vertices[:] for t in me.loop_triangles])
    groups = [g.name for g in mesh.vertex_groups]
    known = {i for i, g in enumerate(groups) if g in bones}
    rows, cols, vals = [], [], []
    for v in me.vertices:
        own = [(g.group, g.weight) for g in v.groups if g.group in known and g.weight > 0]
        total = sum(w for _, w in own) or 1.0
        for g, w in own:
            rows.append(v.index)
            cols.append(g)
            vals.append(w / total)
    keep = sorted(known)
    place = {g: i for i, g in enumerate(keep)}
    ribs = me.attributes.get('rib_cage')                       # written by the rig stage when the region ID names the bone
    cage = np.zeros(len(V), bool)
    if ribs is not None:
        ribs.data.foreach_get('value', cage)
    np.savez(out / 'rig.npz', V=V, T=T, cage=cage, rows=rows, cols=[place[c] for c in cols], vals=vals,
             groups=np.array([groups[g] for g in keep]))
    print('DUMP', json.dumps({'bones': len(bones), 'vertices': len(V), 'mesh': mesh.name}))


def key_action(arm, clip, names, turns, places):
    """turns: (samples, bones, 4) world-axis quaternions of the rest frame; basis = rest^-1 * turn * rest. places: bone name ->
    (samples, 3) translation in the rest frame carried by the parent, metres."""
    action = bpy.data.actions.new(clip['name'])
    action.use_fake_user = True
    arm.animation_data_create()
    arm.animation_data.action = action
    dense = []
    for b, name in enumerate(names):
        pb = arm.pose.bones[name]
        pb.rotation_mode = 'QUATERNION'
        rest = pb.bone.matrix_local.to_quaternion()
        q = np.array([(rest.inverted() @ Quaternion(t) @ rest)[:] for t in turns[:, b]])
        for f in range(1, len(q)):
            if q[f] @ q[f - 1] < 0:
                q[f] = -q[f]
        moving = bool(np.abs(q - q[0]).max() > 1e-6)
        if moving:
            dense.append(name)
        for f in range(len(q)) if moving else (0,):
            pb.rotation_quaternion = q[f]
            pb.keyframe_insert('rotation_quaternion', frame=f, group=name)
    for name, move in places.items():
        pb = arm.pose.bones[name]
        to_local = pb.bone.matrix_local.to_3x3().inverted()
        if np.abs(move).max() > 1e-9:
            for f, m in enumerate(move):
                pb.location = to_local @ Vector(m)
                pb.keyframe_insert('location', frame=f, group=name)
    for bag in [b for layer in action.layers for strip in layer.strips for b in strip.channelbags]:
        for curve in bag.fcurves:
            for k in curve.keyframe_points:
                k.interpolation = 'LINEAR'
    action.use_frame_range = True
    action.frame_start, action.frame_end = 0, clip['frames']
    action.use_cyclic = clip['loop']
    for m in clip['markers']:
        marker = action.pose_markers.new(m['name'])
        marker.frame = m['frame']
    return action, dense


def clear_pose(arm):
    for pb in arm.pose.bones:
        pb.matrix_basis.identity()


def review(arm, mesh, clips, actions, folder, tiles):
    folder.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'SINGLE'
    scene.display.shading.single_color = (0.75, 0.72, 0.66)
    scene.display.shading.show_cavity = True
    scene.render.resolution_x, scene.render.resolution_y = 640, 480
    scene.render.image_settings.file_format = 'PNG'
    arm.hide_render = True
    ground = bpy.data.meshes.new('Ground')
    ground.from_pydata([(-6, -6, 0), (6, -6, 0), (6, 6, 0), (-6, 6, 0)], [], [(0, 1, 2, 3)])
    scene.collection.objects.link(bpy.data.objects.new('Ground', ground))
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    box = np.array([(mesh.matrix_world @ Vector(c))[:] for c in mesh.bound_box])
    size = float((box.max(0) - box.min(0)).max())
    cam.data.ortho_scale = size * 1.75
    cam.data.clip_end = 100
    views = {'side': 90.0, 'three_quarter': 40.0}
    for clip in clips:
        clear_pose(arm)
        arm.animation_data.action = actions[clip['name']]
        arm.animation_data.action_slot = actions[clip['name']].slots[0]
        last = clip['frames'] - (1 if clip['loop'] else 0)
        for f in sorted({int(round(v)) for v in np.linspace(0, last, tiles)}):
            scene.frame_set(f)
            for view, azimuth in views.items():
                r = math.radians(azimuth)
                pitch = math.radians(8)
                direction = Vector((math.sin(r) * math.cos(pitch), -math.cos(r) * math.cos(pitch), math.sin(pitch)))
                cam.location = Vector((0, float(box[:, 1].mean()), size * 0.42)) + direction * 20
                cam.rotation_euler = Euler((math.pi / 2 - pitch, 0, r))
                scene.render.filepath = str(folder / f"{clip['name']}-{view}-{f:03d}.png")
                bpy.ops.render.render(write_still=True)


def export_fbx(arm, clips, actions, folder, name):
    """The armature alone, as the delivered skeletal mesh is exported: centimetres, identity root, deform bones."""
    folder.mkdir(parents=True, exist_ok=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(o == arm)
    bpy.context.view_layer.objects.active = arm
    arm.animation_data.action = None
    clear_pose(arm)
    bpy.ops.object.mode_set(mode='EDIT')
    root = arm.data.edit_bones['root']
    root.tail = root.head + Vector((0.0, root.length, 0.0))
    root.roll = 0.0
    bpy.ops.object.mode_set(mode='OBJECT')
    scene = bpy.context.scene
    scene.unit_settings.scale_length = 0.01
    arm.scale = (100.0, 100.0, 100.0)
    bpy.context.view_layer.update()
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    files = {}
    for clip in clips:
        action = actions[clip['name']]
        # transform_apply scales the rest bones only; the pelvis travel is scaled here, once
        for bag in [b for layer in action.layers for strip in layer.strips for b in strip.channelbags]:
            for curve in bag.fcurves:
                if curve.data_path.endswith('location'):
                    for k in curve.keyframe_points:
                        k.co.y *= 100.0
        clear_pose(arm)   # a clip that never moves the pelvis has no location keys: it would keep the place of the clip before
        arm.animation_data.action = action
        arm.animation_data.action_slot = action.slots[0]
        scene.frame_start, scene.frame_end = 0, clip['frames']
        path = folder / f"A_{name}_{clip['name']}.fbx"
        bpy.ops.export_scene.fbx(
            filepath=str(path), use_selection=True, object_types={'ARMATURE'}, add_leaf_bones=False,
            use_armature_deform_only=True, primary_bone_axis='Y', secondary_bone_axis='X',
            apply_scale_options='FBX_SCALE_UNITS', bake_anim=True, bake_anim_use_all_bones=True,
            bake_anim_use_nla_strips=False, bake_anim_use_all_actions=False, bake_anim_force_startend_keying=True,
            bake_anim_step=1.0, bake_anim_simplify_factor=0.0)
        files[clip['name']] = path.name
    return files


def apply(a):
    arm, mesh = open_rig(a.rig)
    out = Path(a.out).resolve()
    clips = json.loads(Path(a.clips).read_text(encoding='utf8'))['clips']
    arrays = np.load(a.arrays)
    names = [b.name for b in ordered(arm)]
    scene = bpy.context.scene
    scene.render.fps, scene.render.fps_base = clips[0]['fps'], 1.0
    actions, readback, heads = {}, {}, {}
    for clip in clips:
        clear_pose(arm)
        shift = arrays.get(clip['name'] + '__shift')
        places = {'pelvis': arrays[clip['name'] + '__move']} if shift is None else {n: shift[:, b] for b, n in enumerate(names)}
        actions[clip['name']], dense = key_action(arm, clip, names, arrays[clip['name'] + '__turn'], places)
        rows = []
        for f in range(clip['frames'] + 1):
            scene.frame_set(f)
            rows.append([arm.pose.bones[n].head[:] for n in names])
        heads[clip['name']] = np.array(rows)
        readback[clip['name']] = {'dense_rotation_bones': len(dense), 'constant_rotation_bones': len(names) - len(dense),
                                  'scale_animated': False, 'markers': [[m.name, m.frame] for m in actions[clip['name']].pose_markers]}
    np.savez(out / 'readback.npz', **heads)
    arm.animation_data.action = None
    clear_pose(arm)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'animations.blend'), compress=True)
    if a.review:
        review(arm, mesh, clips, actions, Path(a.review).resolve(), a.tiles)
    for name, file in export_fbx(arm, clips, actions, out / 'fbx', a.name).items():
        readback[name]['fbx'] = file
    (out / 'readback.json').write_text(json.dumps(readback, indent=1), encoding='utf8')
    print('APPLY', json.dumps({'clips': len(clips), 'fbx': len(readback)}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=('dump', 'apply'))
    p.add_argument('--rig', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--clips')
    p.add_argument('--arrays')
    p.add_argument('--name')
    p.add_argument('--review')
    p.add_argument('--tiles', type=int, default=8)
    a = p.parse_args(sys.argv[sys.argv.index('--') + 1:])
    (dump if a.mode == 'dump' else apply)(a)


if __name__ == '__main__':
    main()
