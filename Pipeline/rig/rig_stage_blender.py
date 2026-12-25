"""Inside Blender (headless, --factory-startup): the rig stage's build for a humanoid low that carries the base's
skeleton and weights (the MetaHuman conform of the low_uv stage). Launched by Pipeline/rig/rig_stage.py:
  blender -b LOW.blend --factory-startup --python Pipeline/rig/rig_stage_blender.py -- --out DIR --name Walker
          [--sets Body__Upper Body__Middle Body__Lower Head] [--rom-sets ...] [--influences 8]
Writes:
  DIR/rig/<name>_Rig.blend   the low with linear-blend weights, limited to --influences per
                             vertex and normalized, every set and interior bound to the armature
  DIR/rig/weights.json       the helpers moved, the region contract, each joint's chosen falloff with its measured
                             failing checks, influences before and after the limit
  DIR/rom/rom-input.blend    the body sets joined into `RomBody` (set borders welded without bow-ties), its armature,
                             identity transforms, ROM_ region groups (armpits, distal phalanges, limbs)
  DIR/rom/pose-set.json      the ROM pose set for rom_gate.py, generated from this skeleton (below)
The head is not in the ROM mesh: its eyelid and mouth construction crosses itself at rest (A0's construction zones),
and no ROM pose moves it.
Poses (elbow 60/120/140, knee 60/120/130, shoulder
elevation 90/150, forearm twist +-90, hip flexion 90/110, wrist +-60, finger flexion 90 and fist, crouch), each
side: every rotation is defined about an anatomical axis measured on this skeleton's rest pose (armature space, which
is world: the armature has identity transforms) and converted into the bone's local frame, so the pose does not
depend on how the bones' own axes were authored. Limb directions run from a bone's head to its child's head. Targets
are joint angles (the angle between the two limb segments; shoulder elevation from straight down); the rotation is
target minus the rest angle. The forearm twist turns the hand about the forearm axis and each lowerarm_twist bone by
its fraction of the forearm's length (UE twist bones follow the hand that way; without them LBS shows a candy wrapper).
Fingers bend about the axis across the phalanx and the palm normal (the mean curl of the rest fingers).
Never saves the input file.
"""
import argparse
import json
import math
import sys

import numpy as np
from pathlib import Path

import bpy
from mathutils import Quaternion, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import lbs_weights as lbs  # noqa: E402

FINGERS = ('index', 'middle', 'ring', 'pinky')
FIST = {'01': 85.0, '02': 100.0, '03': 70.0}
THUMB_FIST = {'02': 35.0, '03': 45.0}


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--name', required=True)
    parser.add_argument('--sets', nargs='*', help="the low's texture sets (default: every Body__* object and Head)")
    parser.add_argument('--rom-sets', nargs='*', help='the sets joined for the ROM (default: every Body__* object)')
    parser.add_argument('--influences', type=int, default=8)
    parser.add_argument('--reference', help="the ROM reference limits (rom_reference.py output) the joint solve measures against")
    return parser.parse_args(argv)


def select_only(objects):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objects:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objects[0] if objects else None


def influence_stats(ob, deform):
    names = {g.index: g.name for g in ob.vertex_groups}
    counts = [sum(1 for g in v.groups if g.weight > 1e-8 and names[g.group] in deform) for v in ob.data.vertices]
    return {'max': max(counts, default=0), 'unweighted': sum(c == 0 for c in counts), 'over_8': sum(c > 8 for c in counts),
            'over_4': sum(c > 4 for c in counts), 'vertices': len(counts)}


def limit_weights(ob, limit, deform):
    """Limit the deform-bone influences per vertex and normalize them (the non-deform groups are left alone)."""
    before = influence_stats(ob, deform)
    weights = [{g.group: g.weight for g in v.groups} for v in ob.data.vertices]
    select_only([ob])
    bpy.ops.object.vertex_group_limit_total(group_select_mode='BONE_DEFORM', limit=limit)
    bpy.ops.object.vertex_group_normalize_all(group_select_mode='BONE_DEFORM', lock_active=False)
    changed = sum(1 for v, w in zip(ob.data.vertices, weights)
                  if any(abs(w.get(g.group, 0.0) - g.weight) > 1e-6 for g in v.groups) or len(v.groups) != len(w))
    return {'before': before, 'after': influence_stats(ob, deform), 'vertices_changed': changed}


def fans(v):
    faces, groups, seen = list(v.link_faces), [], set()
    for f in faces:
        if f in seen:
            continue
        group, stack = set(), [f]
        while stack:
            g = stack.pop()
            if g in group:
                continue
            group.add(g)
            for e in g.edges:
                if v in e.verts:
                    stack.extend(h for h in e.link_faces if h not in group)
        seen |= group
        groups.append(group)
    return groups


def weld_borders(ob, distance=1e-4):
    """Merge coincident border vertices (the set seams); a vertex left with several fans is split by fan only
    (bmesh.utils.vert_separate with no edge: Docs/Lessons/bmesh-vert-separate-rips-given-edges.md)."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=[v for v in bm.verts if any(e.is_boundary for e in v.link_edges)], dist=distance)
    for v in list(bm.verts):
        if len(fans(v)) > 1:
            bmesh.utils.vert_separate(v, [])
    bm.to_mesh(ob.data)
    bm.free()
    ob.data.update()
    return before - len(ob.data.vertices)


def head(arm, name):
    bone = arm.data.bones.get(name)
    return None if bone is None else bone.head_local.copy()


def unit(v):
    return v.normalized() if v.length > 1e-9 else None


def angle(u, v):
    return math.degrees(u.angle(v))


def quat(arm, bone, axis_world, degrees):
    """Pose-basis quaternion [w, x, y, z] turning `bone` by `degrees` about an armature-space rest axis."""
    rest = arm.data.bones[bone].matrix_local.to_3x3()
    q = Quaternion((rest.transposed() @ axis_world).normalized(), math.radians(degrees))
    return [round(c, 7) for c in q]


def palm_normal(arm, s):
    """Mean curl of the rest fingers: the component of (tip - knuckle) across the first phalanx, towards the palm."""
    total = Vector()
    for f in FINGERS:
        base, mid, tip = head(arm, f'{f}_01_{s}'), head(arm, f'{f}_02_{s}'), head(arm, f'{f}_03_{s}')
        d = unit(mid - base)
        reach = tip - base
        total += reach - d * reach.dot(d)
    return unit(total)


def pose_set(arm, height):
    """The ROM pose set for rom_gate.py (see the module docstring)."""
    poses, bands, report = [], [], {}
    front, back, up = Vector((0, -1, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
    for s in 'lr':
        sh, el, wr = head(arm, f'upperarm_{s}'), head(arm, f'lowerarm_{s}'), head(arm, f'hand_{s}')
        hip, kn, an = head(arm, f'thigh_{s}'), head(arm, f'calf_{s}'), head(arm, f'foot_{s}')
        d_up, d_low, d_thigh, d_calf = unit(el - sh), unit(wr - el), unit(kn - hip), unit(an - kn)
        rest = {'elbow': angle(d_up, d_low), 'knee': angle(d_thigh, d_calf), 'shoulder': angle(d_up, -up), 'hip': angle(d_thigh, -up)}
        report[s] = {k: round(v, 2) for k, v in rest.items()}
        hinge = unit(d_up.cross(d_low)) if d_up.cross(d_low).length > 0.05 else unit(d_low.cross(front))
        knee_axis = unit(d_calf.cross(back))
        lift = unit(d_up.cross(up))
        hip_axis = unit(d_thigh.cross(front))
        palm = palm_normal(arm, s)
        hand_dir = unit(head(arm, f'middle_01_{s}') - wr)
        wrist_axis = unit(hand_dir.cross(palm))
        bands += [
            {'id': f'elbow_{s}', 'centre': list(el), 'axis': list(d_up), 'half_length': 0.06, 'radius': 0.065, 'repair_boundary': True},
            {'id': f'knee_{s}', 'centre': list(kn), 'axis': list(d_thigh), 'half_length': 0.08, 'radius': 0.09, 'repair_boundary': True},
            {'id': f'forearm_{s}', 'centre': list((el + wr) / 2), 'axis': list(d_low), 'half_length': 0.4 * (wr - el).length,
             'radius': 0.06, 'repair_boundary': True}]
        for target in (60, 120, 140):
            poses.append({'id': f'elbow_{target}_{s}', 'quaternions': {f'lowerarm_{s}': quat(arm, f'lowerarm_{s}', hinge, target - rest['elbow'])},
                          'volume_bands': [f'elbow_{s}'], 'section_bands': [f'elbow_{s}']})
        for target in (60, 120, 130):
            poses.append({'id': f'knee_{target}_{s}', 'quaternions': {f'calf_{s}': quat(arm, f'calf_{s}', knee_axis, target - rest['knee'])},
                          'volume_bands': [f'knee_{s}'], 'section_bands': [f'knee_{s}']})
        for target in (90, 150):
            poses.append({'id': f'shoulder_{target}_{s}', 'quaternions': {f'upperarm_{s}': quat(arm, f'upperarm_{s}', lift, target - rest['shoulder'])},
                          'armpit_sides': [s]})
        length = (wr - el).length
        for sign in (1, -1):
            twist = {f'hand_{s}': quat(arm, f'hand_{s}', d_low, sign * 90.0)}
            for i in (1, 2):
                bone = f'lowerarm_twist_0{i}_{s}'
                if bone in arm.data.bones:
                    fraction = max(0.0, min(1.0, (head(arm, bone) - el).dot(d_low) / length))
                    twist[bone] = quat(arm, bone, d_low, sign * 90.0 * fraction)
            poses.append({'id': f'forearm_twist_{"+" if sign > 0 else "-"}90_{s}', 'quaternions': twist, 'section_bands': [f'forearm_{s}']})
        for target in (90, 110):
            poses.append({'id': f'hip_{target}_{s}', 'quaternions': {f'thigh_{s}': quat(arm, f'thigh_{s}', hip_axis, target - rest['hip'])}})
        for sign in (1, -1):
            poses.append({'id': f'wrist_{"+" if sign > 0 else "-"}60_{s}', 'quaternions': {f'hand_{s}': quat(arm, f'hand_{s}', wrist_axis, sign * 60.0)}})
        flex90, fist = {}, {}
        for f in FINGERS:
            for i in ('01', '02', '03'):
                bone = f'{f}_{i}_{s}'
                nxt = head(arm, f'{f}_0{int(i) + 1}_{s}') if i != '03' else None
                d = unit((nxt - head(arm, bone)) if nxt is not None else (head(arm, bone) - head(arm, f'{f}_02_{s}')))
                axis = unit(d.cross(palm))
                if i == '01':
                    flex90[bone] = quat(arm, bone, axis, 90.0)
                fist[bone] = quat(arm, bone, axis, FIST[i])
        for i, degrees in THUMB_FIST.items():
            bone = f'thumb_{i}_{s}'
            nxt = head(arm, f'thumb_0{int(i) + 1}_{s}') if i != '03' else None
            d = unit((nxt - head(arm, bone)) if nxt is not None else (head(arm, bone) - head(arm, f'thumb_02_{s}')))
            fist[bone] = quat(arm, bone, unit(d.cross(palm)), degrees)
        poses.append({'id': f'fingers_90_{s}', 'quaternions': flex90})
        poses.append({'id': f'fist_{s}', 'quaternions': fist})
    crouch = {}
    for s in 'lr':
        hip, kn, an = head(arm, f'thigh_{s}'), head(arm, f'calf_{s}'), head(arm, f'foot_{s}')
        d_thigh, d_calf = unit(kn - hip), unit(an - kn)
        crouch[f'thigh_{s}'] = quat(arm, f'thigh_{s}', unit(d_thigh.cross(front)), 100.0 - report[s]['hip'])
        crouch[f'calf_{s}'] = quat(arm, f'calf_{s}', unit(d_calf.cross(back)), 120.0 - report[s]['knee'])
    poses.append({'id': 'crouch', 'quaternions': crouch, 'volume_bands': ['knee_l', 'knee_r'], 'section_bands': ['knee_l', 'knee_r']})
    centre = [0.0, 0.0, round(height / 2, 4)]
    scale = round(height * 1.15, 3)
    views = [{'id': n, 'location': [centre[0] + d[0] * 6, centre[1] + d[1] * 6, centre[2] + d[2] * 6], 'target': centre, 'ortho_scale': scale}
             for n, d in (('front', (0, -1, 0)), ('side', (1, 0, 0)), ('back', (0, 1, 0)), ('three-quarter', (0.7, -0.7, 0.15)))]
    return poses, bands, views, report


def deform_names(arm):
    return {b.name for b in arm.data.bones if b.use_deform}


def subtree(arm, root):
    bone = arm.data.bones.get(root)
    return set() if bone is None else {root} | {c.name for c in bone.children_recursive}


def region_groups(ob, arm):
    """ROM_ vertex groups (weight 1) and the weight contract rom_gate.py checks: each distal phalanx region (dominant
    bone a finger's 02 or 03 bone or its helpers) must carry no influence from another finger's 02/03 bones; each
    limb (dominant bone in the upperarm or thigh subtree) none from the opposite limb; the armpits (vertices within
    9 cm below the shoulder joint, inside the arm's line) for the dual-quaternion collapse measure."""
    names = {g.index: g.name for g in ob.vertex_groups}
    dominant = [names[max(v.groups, key=lambda g: g.weight).group] if v.groups else '' for v in ob.data.vertices]
    bones = [b.name for b in arm.data.bones]
    rules, made = [], {}

    def group(name, ids):
        g = ob.vertex_groups.new(name=name)
        g.add(ids, 1.0, 'REPLACE')
        made[name] = len(ids)

    for s in 'lr':
        for f in FINGERS:
            own = {b for b in bones if b.startswith((f'{f}_02', f'{f}_03')) and b.endswith(f'_{s}')}
            others = sorted(b for g in FINGERS if g != f for b in bones if b.startswith((f'{g}_02', f'{g}_03')) and b.endswith(f'_{s}'))
            ids = [i for i, d in enumerate(dominant) if d in own]
            if ids:
                group(f'ROM_digit_{f}_{s}', ids)
                rules.append({'group': f'ROM_digit_{f}_{s}', 'kind': 'cross_digit', 'forbidden_bones': others})
        o = 'r' if s == 'l' else 'l'
        for limb, root in (('arm', 'upperarm'), ('leg', 'thigh')):
            own, opposite = subtree(arm, f'{root}_{s}'), sorted(subtree(arm, f'{root}_{o}'))
            ids = [i for i, d in enumerate(dominant) if d in own]
            if ids:
                group(f'ROM_limb_{limb}_{s}', ids)
                rules.append({'group': f'ROM_limb_{limb}_{s}', 'kind': 'opposite_limb', 'forbidden_bones': opposite})
        shoulder = head(arm, f'upperarm_{s}')
        ids = [v.index for v in ob.data.vertices
               if (v.co - shoulder).length < 0.09 and v.co.z < shoulder.z and abs(v.co.x) < abs(shoulder.x) + 0.02]
        if ids:
            group(f'ROM_armpit_{s}', ids)
    return rules, made


def main():
    a = args()
    bpy.context.preferences.filepaths.save_version = 0
    out = Path(a.out)
    (out / 'rig').mkdir(parents=True, exist_ok=True)
    (out / 'rom').mkdir(parents=True, exist_ok=True)
    arm = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    body = sorted(o.name for o in bpy.context.scene.objects if o.type == 'MESH' and o.name.startswith('Body__'))
    a.sets = a.sets or body + ['Head']
    a.rom_sets = a.rom_sets or body
    deform = deform_names(arm)
    meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH' and (o.name in a.sets or o.name.endswith('_Interior'))]
    missing = [n for n in a.sets if n not in bpy.data.objects]
    if missing:
        raise RuntimeError(f'sets missing from the low: {missing}')
    helpers = lbs.transfer_helpers(meshes, arm)
    body_sets = [bpy.data.objects[n] for n in a.rom_sets]
    height = max((ob.matrix_world @ v.co).z for ob in body_sets for v in ob.data.vertices)
    poses, bands, views, rest = pose_set(arm, height)
    welded = lbs.Welded(body_sets, sorted(b for b in deform if not b.startswith('FACIAL_')))
    contract = lbs.region_contract(welded, arm)
    band = np.zeros(len(welded.position), bool)
    for joint in lbs.JOINTS:
        for side in 'lr':
            band |= lbs.band_mask(welded, joint, side, arm)
    lbs.smooth(welded, band)
    reference = json.loads(Path(a.reference).read_text(encoding='utf8')) if a.reference else None
    joints = lbs.solve_joints(welded, arm, {'poses': poses, 'bands': bands}, reference)
    contract += lbs.region_contract(welded, arm)        # smoothing across the crotch and armpits mixes the two sides again
    lbs.cap(welded, a.influences)
    welded.write_back()
    print('RIG_WEIGHTS', json.dumps({'helpers_moved': len(helpers), 'region_contract_vertices': contract, 'joints': joints}), flush=True)
    weights = {ob.name: limit_weights(ob, a.influences, deform) for ob in meshes}
    for ob in meshes:
        if not any(m.type == 'ARMATURE' and m.object == arm for m in ob.modifiers):
            raise RuntimeError(f'{ob.name} is not bound to {arm.name}')
    rig_path = out / 'rig' / f'{a.name}_Rig.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(rig_path), compress=True)
    (out / 'rig' / 'weights.json').write_text(json.dumps({'influence_limit': a.influences, 'helpers_moved': helpers,
                                                          'region_contract_vertices': contract, 'band_vertices': int(band.sum()),
                                                          'joints': joints, 'objects': weights}, indent=1), encoding='utf8')
    # The ROM input: the body sets joined, welded, with the region groups; identity transforms, one armature modifier.
    for ob in list(bpy.context.scene.objects):
        if ob.type == 'MESH' and ob.name not in a.rom_sets:
            bpy.data.objects.remove(ob)
    rom = [bpy.data.objects[n] for n in a.rom_sets]
    select_only(rom)
    bpy.ops.object.join()
    body = bpy.context.view_layer.objects.active
    body.name = body.data.name = 'RomBody'
    for m in [m for m in body.modifiers if m.type != 'ARMATURE' or m.object != arm][::-1]:
        body.modifiers.remove(m)
    while sum(m.type == 'ARMATURE' for m in body.modifiers) > 1:
        body.modifiers.remove([m for m in body.modifiers if m.type == 'ARMATURE'][-1])
    if any(abs(x - y) > 1e-6 for r1, r2 in zip(body.matrix_world, arm.matrix_world) for x, y in zip(r1, r2)) or \
            any(abs(arm.matrix_world[i][j] - (i == j)) > 1e-6 for i in range(4) for j in range(4)):
        raise RuntimeError('RomBody and the armature must have identity world transforms')
    welded = weld_borders(body)
    if any(len(p.vertices) != 3 for p in body.data.polygons):
        raise RuntimeError('the body low is not a triangle mesh: rom_gate measures the export triangulation')
    rules, regions = region_groups(body, arm)
    spec = {'schema': 'rom-pose-set/1', 'source': 'Pipeline/rig/rig_stage_blender.py', 'max_influences': a.influences,
            'rest_angles_deg': rest, 'poses': poses, 'bands': bands, 'views': views, 'weight_regions': rules}
    (out / 'rom' / 'pose-set.json').write_text(json.dumps(spec, indent=1), encoding='utf8')
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'rom' / 'rom-input.blend'), compress=True)
    print('RIG_BUILD', json.dumps({'rig': str(rig_path), 'armature': arm.name, 'rom_mesh': body.name, 'welded': welded,
                                   'triangles': len(body.data.polygons), 'poses': len(poses), 'regions': regions, 'rest_angles_deg': rest,
                                   'weights_changed': {k: v['vertices_changed'] for k, v in weights.items()}}))


main()
