"""Inside Blender (headless): pose a rigged low onto its high through the skeleton, for the bake. The rest pose is
never changed; the fitted pose is written as JSON and as a posed, baked-geometry copy for the A0 gate and the bake.

  blender -b LOW.blend --factory-startup --python Pipeline/rig/fit_pose_to_high.py -- --high HIGH.blend [--high-object High]
          [--out-pose POSE.json] [--out-posed POSED.blend] --report REPORT.json [--chains arms|hand fingers] [--sample 3000]
          [--parts Body Head] [--posed-extra Eyes Teeth] [--apply-pose POSE.json]

Why (measured on a clothed humanoid): the MetaHuman conform commits its own A pose, so the conformed low matched the
generated high within 5-11 mm p95 everywhere except the arms (p95 28 mm) and hands (p95 60 mm), whose angle the
generator had drifted. A bake needs the low on the high; deforming either mesh is forbidden, posing the rigged low is not.
Method: for each side, the chain clavicle -> upperarm -> lowerarm -> hand, then each finger chain, bone by bone: the
vertices the bone's subtree deforms (dominant vertex group) are sampled, and the bone's local rotation (Euler XYZ,
pattern search with shrinking steps) minimises their mean distance to the high surface (BVH nearest point). The
pose is evaluated through the real armature modifier at each step. Arm bones turn about their three local axes
(35 degrees); finger bones only as a finger can (finger_axes: flexion 40 degrees, the first phalanx also abducts 10,
never a twist; the thumb 30 on each axis): free three-axis fingers turned into their neighbours (clothed humanoid run 11:
about 20 finger-to-finger crossings created by the fit). After each finger bone is fitted,
its faces are tested against the other fingers of the hand (triangle overlap through the evaluated pose); while they
cross, the bone's fitted turn is halved (at most 6 times): a high whose fingertips touch must not make the low's
fingers pass through each other (run 12: 11 crossings at two fingertips). Writes the pose (local quaternion per bone),
the posed bare copy (skin parts with the armature applied, no modifiers, no parents, transforms identity) and a report
of the distances per region before and after. --parts limits the fit, the report and the posed copy to those meshes
(default: every mesh with an armature modifier); --posed-extra adds meshes to the posed copy only, posed by the same
armature but neither fitted nor measured (the eyes and teeth the interior split needs as occluders). --apply-pose applies a pose written by an earlier fit instead of
fitting (the same pose on a later file of the same rig: the low_uv tool fits once on the probe, splits the interior on
that posed geometry, and poses the finished low with the same JSON). Never saves the input file.
"""
import argparse
import json
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Euler, Vector
from mathutils.bvhtree import BVHTree

ARM = ['clavicle_{s}', 'upperarm_{s}', 'lowerarm_{s}', 'hand_{s}']
FINGERS = [[f'{f}_0{i}_{{s}}' for i in (1, 2, 3)] for f in ('thumb', 'index', 'middle', 'ring', 'pinky')]
STEPS_DEG = (6.0, 2.0, 0.6, 0.2)
ARM_LIMIT_DEG = 35.0
FLEX_DEG, ABDUCT_DEG, THUMB_DEG = 40.0, 10.0, 30.0
REGIONS = {'hands': lambda p: np.abs(p[:, 0]) > 0.45, 'arms': lambda p: (np.abs(p[:, 0]) > 0.25) & (np.abs(p[:, 0]) <= 0.45),
           'rest': lambda p: np.abs(p[:, 0]) <= 0.25}


def args():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument('--high', required=True)
    parser.add_argument('--high-object', default='High')
    parser.add_argument('--out-pose')
    parser.add_argument('--out-posed')
    parser.add_argument('--report', required=True)
    parser.add_argument('--chains', nargs='*', default=['arms', 'fingers'])
    parser.add_argument('--sample', type=int, default=3000)
    parser.add_argument('--parts', nargs='*')
    parser.add_argument('--posed-extra', nargs='*', default=[])
    parser.add_argument('--apply-pose')
    return parser.parse_args(argv)


def load_high(path, name):
    with bpy.data.libraries.load(path) as (src, dst):
        dst.objects = [name]
    high = dst.objects[0]
    bpy.context.scene.collection.objects.link(high)
    high.hide_set(True)
    return high, BVHTree.FromObject(high, bpy.context.evaluated_depsgraph_get())


def evaluated_points(part):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    mesh = part.evaluated_get(depsgraph).data
    pts = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get('co', pts)
    pts = pts.reshape(-1, 3)
    m = np.array(part.matrix_world)
    return pts @ m[:3, :3].T + m[:3, 3]


def distances(tree, pts):
    out = np.empty(len(pts))
    for i, p in enumerate(pts):
        hit = tree.find_nearest(Vector(p))
        out[i] = (hit[0] - Vector(p)).length if hit[0] is not None else 1.0
    return out * 1000.0


def dominant_groups(part):
    """Index of the dominant vertex group per vertex (-1 when unweighted)."""
    out = np.full(len(part.data.vertices), -1)
    for v in part.data.vertices:
        if v.groups:
            best = max(v.groups, key=lambda g: g.weight)
            out[v.index] = best.group
    return out


def subtree(armature, bone):
    names = [bone]
    stack = [armature.data.bones[bone]]
    while stack:
        b = stack.pop()
        for c in b.children:
            names.append(c.name)
            stack.append(c)
    return names


def finger_axes(armature, bone_name):
    """{local axis index: limit in degrees} a finger bone may turn about, from its rest frame: the twist axis is the
    local axis most parallel to the bone's direction (towards its child, or from its parent for the last phalanx) and
    is never free; flexion is the remaining axis most parallel to the knuckle line (index_01 -> pinky_01 heads of
    the same hand); the first phalanx also abducts about the last axis. The thumb keeps its three axes."""
    if bone_name.startswith('thumb'):
        return {0: THUMB_DEG, 1: THUMB_DEG, 2: THUMB_DEG}
    bones = armature.data.bones
    bone = bones[bone_name]
    side = bone_name.rsplit('_', 1)[1]
    child = bone.children[0] if bone.children else None
    direction = (child.head_local - bone.head_local) if child else (bone.head_local - bone.parent.head_local)
    knuckle = bones[f'pinky_01_{side}'].head_local - bones[f'index_01_{side}'].head_local
    axes = [bone.matrix_local.to_3x3().col[i].normalized() for i in range(3)]
    twist = max(range(3), key=lambda i: abs(axes[i].dot(direction.normalized())))
    rest = [i for i in range(3) if i != twist]
    flex = max(rest, key=lambda i: abs(axes[i].dot(knuckle.normalized())))
    out = {flex: FLEX_DEG}
    if bone_name.split('_')[1] == '01':
        out[next(i for i in rest if i != flex)] = ABDUCT_DEG
    return out


def finger_faces(armature, parts, dominant, side):
    """{finger: {part: polygon indices}} of one hand: polygons whose every vertex is dominated by that finger's bones
    (its phalanges and their helpers, not the metacarpal)."""
    out = {}
    for f in ('thumb', 'index', 'middle', 'ring', 'pinky'):
        names = {b.name for b in armature.data.bones if b.name.startswith(f + '_0') and b.name.endswith('_' + side)}
        out[f] = {}
        for part in parts:
            own = np.isin(dominant[part.name], [g.index for g in part.vertex_groups if g.name in names])
            out[f][part] = [p.index for p in part.data.polygons if own[list(p.vertices)].all()]
    return out


def finger_contacts(parts, faces, finger):
    """Overlapping triangle pairs between `finger` and the hand's other fingers, plus the finger's own faces crossing
    each other without sharing a vertex (the crease of a flexed joint passing through itself), through the evaluated pose."""
    def tree(selection):
        verts, polys, keys = [], [], []
        for part, idx in selection.items():
            if not idx:
                continue
            base = len(verts)
            verts.extend(map(tuple, evaluated_points(part)))
            polys.extend([[base + i for i in part.data.polygons[j].vertices] for j in idx])
            keys.extend([{(part.name, *rest_key(part)[i]) for i in part.data.polygons[j].vertices} for j in idx])
        return (BVHTree.FromPolygons(verts, polys), keys) if polys else (None, [])
    mine, own = tree(faces[finger])
    others, theirs = tree({part: [j for f, sel in faces.items() if f != finger for j in sel.get(part, [])] for part in parts})
    if mine is None:
        return 0
    # Triangles that share a vertex position touch, they do not cross: the low is not welded on its UV seams, so
    # neighbours across a seam share a position, not an index.
    crossing = sum(1 for i, j in mine.overlap(others) if not own[i] & theirs[j]) if others is not None else 0
    return crossing + sum(1 for i, j in mine.overlap(mine) if i < j and not own[i] & own[j])


REST_KEYS = {}


def rest_key(part):
    """Each vertex's rest position rounded to 1 micrometre: the identity of a vertex across UV-seam duplicates."""
    if part.name not in REST_KEYS:
        co = np.empty(len(part.data.vertices) * 3)
        part.data.vertices.foreach_get('co', co)
        REST_KEYS[part.name] = [tuple(k) for k in np.round(co.reshape(-1, 3) * 1e6).astype(np.int64)]
    return REST_KEYS[part.name]


def fit_bone(armature, bone_name, parts, samples, tree, axes, rng):
    """Pattern search on the bone's local Euler rotation about the allowed axes ({axis index: limit in degrees});
    samples = {part: vertex indices}."""
    pose_bone = armature.pose.bones[bone_name]
    pose_bone.rotation_mode = 'XYZ'
    base = np.array(pose_bone.rotation_euler)

    def cost(delta):
        pose_bone.rotation_euler = Euler(base + np.radians(delta), 'XYZ')
        bpy.context.view_layer.update()
        total, count = 0.0, 0
        for part, idx in samples.items():
            d = distances(tree, evaluated_points(part)[idx])
            total += d.sum()
            count += len(d)
        return total / max(1, count)

    delta = np.zeros(3)
    best = cost(delta)
    start = best
    for step in STEPS_DEG:
        improved = True
        while improved:
            improved = False
            for axis, limit in axes.items():
                for sign in (1, -1):
                    trial = delta.copy()
                    trial[axis] += sign * step
                    if abs(trial[axis]) > limit:
                        continue
                    c = cost(trial)
                    if c < best - 1e-6:
                        best, delta, improved = c, trial, True
    pose_bone.rotation_euler = Euler(base + np.radians(delta), 'XYZ')
    bpy.context.view_layer.update()
    return {'bone': bone_name, 'delta_deg': [round(float(x), 2) for x in delta], 'mean_mm_before': round(start, 2), 'mean_mm_after': round(best, 2),
            'samples': int(sum(len(i) for i in samples.values()))}


def samples_for(armature, bone_name, parts, dominant, rng, n):
    names = set(subtree(armature, bone_name))
    out = {}
    for part in parts:
        groups = {g.index for g in part.vertex_groups if g.name in names}
        idx = np.where(np.isin(dominant[part.name], list(groups)))[0]
        if len(idx):
            out[part] = rng.choice(idx, min(n, len(idx)), replace=False)
    return out


def apply_pose(armature, path):
    """Set the bones of a pose JSON written by this script (local Euler XYZ in degrees, relative to the rest pose)."""
    pose = json.loads(Path(path).read_text(encoding='utf8'))
    for name, value in pose['bones'].items():
        bone = armature.pose.bones[name]
        bone.rotation_mode = 'XYZ'
        bone.rotation_euler = Euler([math.radians(x) for x in value['euler_xyz_deg']], 'XYZ')
    bpy.context.view_layer.update()


def write_posed(parts, path):
    """Bare posed copy: the skin parts with the armature applied, no modifiers, no parents."""
    keep = []
    for part in parts:
        depsgraph = bpy.context.evaluated_depsgraph_get()
        mesh = bpy.data.meshes.new_from_object(part.evaluated_get(depsgraph), depsgraph=depsgraph)
        mesh.name = part.name + '_posed'
        ob = bpy.data.objects.new(part.name + '_posed', mesh)
        ob.matrix_world = part.matrix_world.copy()
        bpy.context.scene.collection.objects.link(ob)
        keep.append(ob)
    for ob in list(bpy.context.scene.objects):
        if ob not in keep:
            bpy.data.objects.remove(ob)
    for ob in keep:
        ob.name = ob.name.replace('_posed', '')
        ob.data.name = ob.name
        ob.select_set(True)
        bpy.context.view_layer.objects.active = ob
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        ob.vertex_groups.clear()
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)


def main():
    a = args()
    bpy.context.preferences.filepaths.save_version = 0
    rng = np.random.default_rng(0)
    high, tree = load_high(a.high, a.high_object)
    armature = next(o for o in bpy.context.scene.objects if o.type == 'ARMATURE')
    parts = [o for o in bpy.context.scene.objects if o.type == 'MESH' and any(m.type == 'ARMATURE' for m in o.modifiers)
             and (not a.parts or o.name in a.parts)]
    dominant = {p.name: dominant_groups(p) for p in parts}

    def region_report():
        pts = np.concatenate([evaluated_points(p) for p in parts])
        if len(pts) > 12000:
            pts = pts[rng.choice(len(pts), 12000, replace=False)]
        d, sample_pts = distances(tree, pts), pts
        out = {'all': [round(float(np.percentile(d, 50)), 1), round(float(np.percentile(d, 95)), 1), round(float(d.max()), 1)]}
        for name, select in REGIONS.items():
            m = select(sample_pts)
            if m.sum() > 20:
                out[name] = [round(float(np.percentile(d[m], 50)), 1), round(float(np.percentile(d[m], 95)), 1), round(float(d[m].max()), 1)]
        return out

    rng_pts = np.random.default_rng(1)
    before = region_report()
    fits = []
    hand_faces = {}
    chains = []
    if a.apply_pose:
        apply_pose(armature, a.apply_pose)
    elif 'arms' in a.chains:
        chains += [(bone, 'arms') for s in 'lr' for bone in [b.format(s=s) for b in ARM]]
    elif 'hand' in a.chains:                       # the wrist alone: the hand frame without moving the forearm
        chains += [(f'hand_{s}', 'arms') for s in 'lr']
    if 'fingers' in a.chains and not a.apply_pose:
        chains += [(bone, 'fingers') for s in 'lr' for finger in FINGERS for bone in [b.format(s=s) for b in finger]]
    for bone, kind in chains:
        if bone not in armature.pose.bones:
            fits.append({'bone': bone, 'skipped': 'not in the armature'})
            continue
        samples = samples_for(armature, bone, parts, dominant, rng_pts, a.sample)
        if not samples:
            fits.append({'bone': bone, 'skipped': 'no vertices'})
            continue
        axes = {0: ARM_LIMIT_DEG, 1: ARM_LIMIT_DEG, 2: ARM_LIMIT_DEG} if kind == 'arms' else finger_axes(armature, bone)
        pose_bone = armature.pose.bones[bone]
        pose_bone.rotation_mode = 'XYZ'
        rest_turn = np.array(pose_bone.rotation_euler)
        fits.append(dict(fit_bone(armature, bone, parts, samples, tree, axes, rng_pts), axes_deg={'xyz'[i]: v for i, v in axes.items()}))
        if kind == 'fingers':
            side, finger = bone.rsplit('_', 1)[1], bone.split('_')[0]
            if side not in hand_faces:
                hand_faces[side] = finger_faces(armature, parts, dominant, side)
            turn = np.array(pose_bone.rotation_euler) - rest_turn
            contacts = first = finger_contacts(parts, hand_faces[side], finger)
            halvings = 0
            while contacts and halvings < 6:
                halvings += 1
                turn *= 0.5
                pose_bone.rotation_euler = Euler(rest_turn + turn, 'XYZ')
                bpy.context.view_layer.update()
                contacts = finger_contacts(parts, hand_faces[side], finger)
            fits[-1].update(contact_pairs_fitted=first, contact_pairs_after=contacts, halvings=halvings,
                            delta_deg=[round(float(math.degrees(x)), 2) for x in turn])
        print('FIT', json.dumps(fits[-1]), flush=True)
    after = region_report()
    pose = {b.name: [round(float(x), 6) for x in b.rotation_quaternion] if b.rotation_mode == 'QUATERNION'
            else {'euler_xyz_deg': [round(math.degrees(x), 4) for x in b.rotation_euler]} for b in armature.pose.bones
            if b.rotation_mode != 'QUATERNION' and any(abs(x) > 1e-6 for x in b.rotation_euler)}
    if a.out_pose:
        Path(a.out_pose).write_text(json.dumps({'armature': armature.name, 'bones': pose, 'rotation_mode': 'XYZ euler degrees, local, relative to the rest pose'}, indent=1), encoding='utf8')
    report = {'high': a.high, 'parts': [p.name for p in parts], 'distance_mm_p50_p95_max': {'before': before, 'after': after}, 'fits': fits,
              'applied_pose': a.apply_pose, 'pose': a.out_pose, 'posed': a.out_posed}
    Path(a.report).write_text(json.dumps(report, indent=1), encoding='utf8')
    if a.out_posed:
        extra = [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name in a.posed_extra and o not in parts]
        write_posed(parts + extra, a.out_posed)
    print('POSEFIT', json.dumps({'before': before, 'after': after}))


main()
