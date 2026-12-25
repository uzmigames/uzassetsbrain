"""Linear-blend weights for a MetaHuman-based humanoid.
Imported inside Blender by Pipeline/rig/rig_stage_blender.py. Steps, with fixed parameters:
  1. transfer_helpers: every deform bone that is not a primary bone (the FK bones animation drives, Manny-compatible:
     PRIMARY) and not facial is a pose-driven helper (corrective roots and their children, twistCor, bicep/tricep,
     clavicle pec/scap/out, latissimus, ankle and wrist helpers, metacarpal slides, the finger helpers); its weight moves
     to its nearest primary ancestor and its vertex group is removed (the bone stays in the skeleton). A helper under a
     `*_half` bone (the knuckle helpers: half, mcp, palm, pip, dip, in) turns with half of its finger joint, which linear
     blending reproduces by splitting its weight evenly between the joint's two primary bones (clothed humanoid rig run 2: moved
     whole onto the phalanx, the palm skin turned the full 90 degrees with the finger, edge stretch 12-18x).
  2. Welded: the body sets as one vertex graph keyed by rest position (UV-seam duplicates and the split between sets are
     one vertex), mesh borders (the neck seam) locked.
  3. region_contract: no influence from the opposite limb on a limb's vertices, none from another finger's 02/03 bones
     on a distal phalanx.
  4. smooth: Laplacian smoothing of the weights inside the joint bands, 10 iterations, factor 0.5, borders locked.
  5. solve_joint: per joint, the parent/child split of each band vertex follows a smoothstep along the joint axis with
     half-width h and offset o from a fixed grid; each candidate is skinned (linear blend) through every ROM pose of
     the joint (clothed humanoid rig run 5: solved on 120/130 alone, the knee at 60 went from passing to 90 inverted triangles)
     and measured with rom_gate.py's own functions (band volume and sections, inverted triangles, edge stretch, armpit
     collapse) against the gate's limits of each pose (rom_gate.pose_limits: the reference file,
     the fixed limit where it has no value); the candidate with the fewest failing poses, then the smallest excess
     over the limits, then grid order, is kept, the smoothed weights (no falloff) being candidate 0. (Fewest
     failing checks first, against the fixed limits only, kept a shoulder falloff with one check
     fewer and twice the excess, 37.6 against 17.5: edge stretch 17.7x at shoulder 150.)
  6. cap: at most `influences` per vertex, normalized; written back to every instance of the vertex.
"""
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rom_gate as rg  # noqa: E402

PRIMARY = re.compile(r'^(root|pelvis|spine_0[1-5]|neck_0[12]|head'
                     r'|(clavicle|upperarm|lowerarm|hand|thigh|calf|foot|ball)_[lr]'
                     r'|(index|middle|ring|pinky)_metacarpal_[lr]|(thumb|index|middle|ring|pinky)_0[123]_[lr]'
                     r'|(bigtoe|indextoe|middletoe|ringtoe|littletoe)_0[12]_[lr]|(upperarm|lowerarm|thigh|calf)_twist_0[12]_[lr])$')
SMOOTH_ITERATIONS, SMOOTH_FACTOR = 10, 0.5
H_GRID = (0.02, 0.03, 0.045, 0.06, 0.08)
O_GRID = (-0.02, -0.01, 0.0, 0.01, 0.02)
JOINTS = {
    # joint: (parent-side bones, child-side bones, joint bone whose head is the centre, axis bones, band radius, poses)
    'elbow': (('upperarm', 'upperarm_twist_01', 'upperarm_twist_02'), ('lowerarm', 'lowerarm_twist_01', 'lowerarm_twist_02'),
              'lowerarm', ('upperarm', 'lowerarm', 'hand'), 0.09, ('elbow_60', 'elbow_120', 'elbow_140')),
    'knee': (('thigh', 'thigh_twist_01', 'thigh_twist_02'), ('calf', 'calf_twist_01', 'calf_twist_02'),
             'calf', ('thigh', 'calf', 'foot'), 0.12, ('knee_60', 'knee_120', 'knee_130')),
    'shoulder': (('clavicle', '*spine_05', '*spine_04'), ('upperarm', 'upperarm_twist_01', 'upperarm_twist_02'),
                 'upperarm', ('upperarm', 'lowerarm'), 0.14, ('shoulder_90', 'shoulder_150')),
    'hip': (('*pelvis', '*spine_01'), ('thigh', 'thigh_twist_01', 'thigh_twist_02'),
            'thigh', ('thigh', 'calf'), 0.16, ('hip_90', 'hip_110')),
    'wrist': (('lowerarm', 'lowerarm_twist_01', 'lowerarm_twist_02'), ('hand',), 'hand', ('lowerarm', 'hand', 'middle_01'), 0.07,
              ('wrist_+60', 'wrist_-60')),
}


def side_name(base, s):
    """'*spine_05' is a centre bone (no side suffix)."""
    return base[1:] if base.startswith('*') else f'{base}_{s}'


def primary_ancestor(bone):
    b = bone
    while b is not None:
        if b.name.startswith('FACIAL_'):
            return None
        if PRIMARY.match(b.name):
            return b
        b = b.parent
    return None


def driver_of(bone):
    """The nearest primary ancestor of a helper bone (None for a facial bone)."""
    found = primary_ancestor(bone)
    return found.name if found is not None else None


def targets_of(bone):
    """[(primary bone, share)] a helper's weight goes to: its nearest primary ancestor, or, under a `*_half` helper,
    the two primary bones of that joint half and half."""
    b = bone
    while b is not None and not PRIMARY.match(b.name):
        if b.name.endswith(('_half_l', '_half_r')):
            joint = primary_ancestor(b)
            before = primary_ancestor(joint.parent) if joint is not None else None
            if joint is not None and before is not None:
                return [(before.name, 0.5), (joint.name, 0.5)]
            break
        b = b.parent
    target = driver_of(bone)
    return [(target, 1.0)] if target else []


def transfer_helpers(objects, arm):
    """Move every helper bone's weights to its driving primary bone; remove the helper groups. Returns {helper: [target, weight moved]}."""
    moved = {}
    deform = {b.name: b for b in arm.data.bones if b.use_deform}
    for ob in objects:
        for group in list(ob.vertex_groups):
            bone = deform.get(group.name)
            if bone is None or group.name.startswith('FACIAL_') or PRIMARY.match(group.name):
                continue
            targets = targets_of(bone)
            if not targets:
                continue
            groups = [(ob.vertex_groups.get(t) or ob.vertex_groups.new(name=t), share) for t, share in targets]
            total = 0.0
            for v in ob.data.vertices:
                for g in v.groups:
                    if g.group == group.index and g.weight > 0:
                        for dst, share in groups:
                            dst.add([v.index], g.weight * share, 'ADD')
                        total += g.weight
            name = group.name
            ob.vertex_groups.remove(group)
            entry = moved.setdefault(name, [[t for t, _ in targets], 0.0])
            entry[1] = round(entry[1] + total, 3)
    return moved


class Welded:
    """The body sets as one graph: vertices keyed by rest position (1 micrometre), weights as a dense matrix over bones."""

    def __init__(self, objects, bones):
        self.objects = objects
        keys, self.instances = {}, []
        positions = []
        for ob in objects:
            m = ob.matrix_world
            for v in ob.data.vertices:
                p = m @ v.co
                key = (round(p.x * 1e6), round(p.y * 1e6), round(p.z * 1e6))
                if key not in keys:
                    keys[key] = len(positions)
                    positions.append(tuple(p))
                self.instances.append((ob, v.index, keys[key]))
        self.position = np.array(positions)
        self.bones = list(bones)
        index = {b: i for i, b in enumerate(self.bones)}
        self.weights = np.zeros((len(positions), len(self.bones)))
        done = set()
        triangles, edge_faces, edges = [], {}, set()
        lookup = {(ob.name, vi): wid for ob, vi, wid in self.instances}
        for ob in objects:
            names = {g.index: g.name for g in ob.vertex_groups}
            for v in ob.data.vertices:
                wid = lookup[(ob.name, v.index)]
                if wid in done:
                    continue
                done.add(wid)
                for g in v.groups:
                    if names[g.group] in index:
                        self.weights[wid, index[names[g.group]]] = g.weight
            for p in ob.data.polygons:
                tri = [lookup[(ob.name, i)] for i in p.vertices]
                triangles.append(tri)
                for a, b in zip(tri, tri[1:] + tri[:1]):
                    key = (min(a, b), max(a, b))
                    edges.add(key)
                    edge_faces[key] = edge_faces.get(key, 0) + 1
        self.triangles = np.array(triangles)
        self.border = np.zeros(len(positions), bool)
        for (a, b), n in edge_faces.items():
            if n == 1:
                self.border[[a, b]] = True
        self.edges = np.array(sorted(edges))

    def neighbours_mean(self, values, mask):
        """Mean of each vertex's edge neighbours (rows of `values`), for the vertices in mask."""
        total = np.zeros_like(values)
        count = np.zeros(len(values))
        a, b = self.edges[:, 0], self.edges[:, 1]
        np.add.at(total, a, values[b])
        np.add.at(total, b, values[a])
        np.add.at(count, a, 1)
        np.add.at(count, b, 1)
        out = values.copy()
        ok = mask & (count > 0)
        out[ok] = total[ok] / count[ok, None]
        return out

    def write_back(self):
        index = {b: i for i, b in enumerate(self.bones)}
        for ob, vi, wid in self.instances:
            v = ob.data.vertices[vi]
            for gi in [g.group for g in v.groups]:            # indices first: removing invalidates the group elements
                if ob.vertex_groups[gi].name in index:
                    ob.vertex_groups[gi].remove([vi])
            for b in np.flatnonzero(self.weights[wid] > 1e-6):
                (ob.vertex_groups.get(self.bones[b]) or ob.vertex_groups.new(name=self.bones[b])).add([vi], float(self.weights[wid, b]), 'REPLACE')


def normalize(w):
    total = w.sum(axis=1, keepdims=True)
    return np.where(total > 1e-12, w / np.maximum(total, 1e-12), w)


def subtree(arm, root):
    bone = arm.data.bones.get(root)
    return set() if bone is None else {root} | {c.name for c in bone.children_recursive}


def region_contract(welded, arm):
    """Zero the opposite limb's influence on a limb's vertices and another finger's 02/03 influence on a distal phalanx
    (the vertex's dominant bone decides its region), then normalize. Returns the vertices changed."""
    w, bones = welded.weights, welded.bones
    index = {b: i for i, b in enumerate(bones)}
    dominant = w.argmax(axis=1)
    changed = np.zeros(len(w), bool)
    for s, o in (('l', 'r'), ('r', 'l')):
        for root in ('upperarm', 'thigh'):
            own = [index[b] for b in subtree(arm, f'{root}_{s}') if b in index]
            other = [index[b] for b in subtree(arm, f'{root}_{o}') if b in index]
            rows = np.isin(dominant, own)
            hit = rows[:, None] & (w[:, other] > 0) if other else np.zeros((len(w), 0), bool)
            if hit.size:
                changed |= hit.any(axis=1)
                w[np.ix_(rows, other)] = 0.0
        fingers = ('index', 'middle', 'ring', 'pinky')
        for f in fingers:
            own = [index[b] for b in bones if b.startswith((f'{f}_02', f'{f}_03')) and b.endswith(f'_{s}')]
            other = [index[b] for g in fingers if g != f for b in bones if b.startswith((f'{g}_02', f'{g}_03')) and b.endswith(f'_{s}')]
            rows = np.isin(dominant, own)
            if own and other:
                changed |= rows & (w[:, other] > 0).any(axis=1)
                w[np.ix_(rows, other)] = 0.0
    welded.weights = normalize(w)
    return int(changed.sum())


def joint_frame(arm, joint, s):
    parent, child, centre_bone, axis_bones, radius, poses = JOINTS[joint]
    heads = [arm.data.bones[side_name(b, s)].head_local for b in axis_bones]
    dirs = [(heads[i + 1] - heads[i]).normalized() for i in range(len(heads) - 1)]
    axis = sum(dirs[1:], dirs[0]).normalized()
    centre = arm.data.bones[side_name(centre_bone, s)].head_local
    return np.array(centre), np.array(axis), radius


def band_mask(welded, joint, s, arm):
    parent, child = [side_name(b, s) for b in JOINTS[joint][0]], [side_name(b, s) for b in JOINTS[joint][1]]
    index = {b: i for i, b in enumerate(welded.bones)}
    cols = [index[b] for b in parent + child if b in index]
    centre, axis, radius = joint_frame(arm, joint, s)
    near = np.linalg.norm(welded.position - centre, axis=1) < radius
    return near & (welded.weights[:, cols].sum(axis=1) >= 0.6) & ~welded.border


def smooth(welded, mask, iterations=SMOOTH_ITERATIONS, factor=SMOOTH_FACTOR):
    w = welded.weights
    for _ in range(iterations):
        w = (1 - factor) * w + factor * welded.neighbours_mean(w, mask)
        w[~mask] = welded.weights[~mask]
    welded.weights = normalize(w)


def falloff(welded, joint, s, arm, h, o, base):
    """New weights of the band vertices: the parent/child split follows a smoothstep along the joint axis."""
    parent, child = [side_name(b, s) for b in JOINTS[joint][0]], [side_name(b, s) for b in JOINTS[joint][1]]
    index = {b: i for i, b in enumerate(welded.bones)}
    pc, cc = [index[b] for b in parent if b in index], [index[b] for b in child if b in index]
    centre, axis, _ = joint_frame(arm, joint, s)
    mask = band_mask(welded, joint, s, arm)
    w = base.copy()
    t = ((welded.position[mask] - centre) @ axis - o) / h
    share = np.clip((t + 1) / 2, 0, 1)
    share = share * share * (3 - 2 * share)
    total = w[np.ix_(mask, pc + cc)].sum(axis=1)
    for cols, part in ((pc, 1 - share), (cc, share)):
        side = w[np.ix_(mask, cols)]
        sums = side.sum(axis=1, keepdims=True)
        main = np.argmin([np.linalg.norm(np.array(arm.data.bones[welded.bones[c]].head_local) - centre) for c in cols])
        fallback = np.zeros_like(side)
        fallback[:, main] = 1.0
        dist = np.where(sums > 1e-9, side / np.maximum(sums, 1e-9), fallback)
        w[np.ix_(mask, cols)] = dist * (total * part)[:, None]
    return w, mask


def pose_matrices(arm, bones, pose):
    """Skinning matrices (4x4, armature space) of `bones` for a ROM pose (quaternions per bone, pose-basis)."""
    import bpy
    from mathutils import Matrix, Quaternion
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    for name, q in pose.get('quaternions', {}).items():
        pb = arm.pose.bones[name]
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = Quaternion(q)
    bpy.context.view_layer.update()
    out = np.array([np.array(arm.pose.bones[b].matrix @ arm.data.bones[b].matrix_local.inverted()) for b in bones])
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    return out


def skin(position, weights, matrices):
    homogeneous = np.c_[position, np.ones(len(position))]
    moved = np.einsum('bij,vj->vbi', matrices[:, :3, :], homogeneous)
    return np.einsum('vb,vbi->vi', weights, moved)


def evaluate(welded, weights, poses, matrices, band_specs, armpit_ids, limits=None):
    """(failing poses, total excess) of a weight candidate over the joint's poses, with rom_gate.py's measures against
    each pose's limits (rom_gate.pose_limits; decision 04's for every pose when None)."""
    failing, excess = 0, 0.0
    tri = welded.triangles
    neutral = welded.position
    raw = np.cross(neutral[tri[:, 1]] - neutral[tri[:, 0]], neutral[tri[:, 2]] - neutral[tri[:, 0]])
    vertex_normals = np.zeros_like(neutral)
    for k in range(3):
        np.add.at(vertex_normals, tri[:, k], raw)
    vertex_normals = rg.normalize(vertex_normals)
    used = np.flatnonzero(weights.sum(axis=0) > 0)
    for k, (pose, mats) in enumerate(zip(poses, matrices)):
        lim = limits[k] if limits else rg.pose_limits({})
        fails = 0
        posed = skin(neutral, weights[:, used], mats[used])
        quats = np.array([[*rg_quat(m)] for m in mats[used]])
        dqs, _, blended = rg.dual_quaternion_reference(neutral, vertex_normals, weights[:, used], quats, mats[used][:, :3, 3])
        corner = blended[tri]
        corner *= np.where((corner * corner[:, :1]).sum(2, keepdims=True) < 0, -1, 1)
        expected = rg.qrotate(rg.normalize(corner.sum(1)), rg.normalize(raw))
        pn = np.cross(posed[tri[:, 1]] - posed[tri[:, 0]], posed[tri[:, 2]] - posed[tri[:, 0]])
        inverted = int((np.einsum('ij,ij->i', pn, expected) < -1e-14).sum())
        if inverted > lim['inverted_triangles']:
            fails += 1
            excess += (inverted - lim['inverted_triangles']) / 10
        stretch = rg.edge_measure(neutral, posed, tri)['max']
        if stretch > lim['edge_stretch_max'] + 1e-6:
            fails += 1
            excess += stretch - lim['edge_stretch_max']
        for band in band_specs:
            m = rg.measure_band(posed, band)
            if m['volume_loss_percent'] > lim['volume_loss_percent']:
                fails += 1
                excess += (m['volume_loss_percent'] - lim['volume_loss_percent']) / 10
            if m['section_ratio_min'] is not None and m['section_ratio_min'] < lim['section_ratio_min']:
                fails += 1
                excess += lim['section_ratio_min'] - m['section_ratio_min']
        if len(armpit_ids):
            inward = np.einsum('ij,ij->i', dqs[armpit_ids] - posed[armpit_ids], vertex_normals[armpit_ids]) * 1000
            if inward.max() > lim['armpit_collapse_mm']:
                fails += 1
                excess += (inward.max() - lim['armpit_collapse_mm']) / 3
        failing += fails > 0
    return failing, round(excess, 5)


def rg_quat(matrix):
    from mathutils import Matrix
    return Matrix(matrix.tolist()).to_quaternion()


def solve_joints(welded, arm, pose_set, reference=None, joints=('elbow', 'knee', 'shoulder', 'hip', 'wrist')):
    """Per joint and side, the falloff candidate kept (see the module docstring), against the reference limits
    (rom_reference.py output; decision 04's limits when None). Returns the record of every choice."""
    poses = {p['id']: p for p in pose_set['poses']}
    reference_poses = (reference or {}).get('poses', {})
    bands = {b['id']: b for b in pose_set['bands']}
    record = {}
    for joint in joints:
        for s in 'lr':
            ids = [f'{p}_{s}' for p in JOINTS[joint][5] if f'{p}_{s}' in poses]
            if not ids:
                continue
            matrices = [pose_matrices(arm, welded.bones, poses[i]) for i in ids]
            limits = [rg.pose_limits(reference_poses.get(i, {})) for i in ids]
            band_specs = []
            for name in {b for i in ids for b in poses[i].get('volume_bands', [])}:
                try:
                    band_specs.append(rg.prepare_band(welded.position, welded.triangles, bands[name]))
                except ValueError:
                    pass
            armpit = np.flatnonzero((np.linalg.norm(welded.position - np.array(arm.data.bones[f'upperarm_{s}'].head_local), axis=1) < 0.09)
                                    & (welded.position[:, 2] < arm.data.bones[f'upperarm_{s}'].head_local.z)) if joint == 'shoulder' else np.array([], int)
            base = welded.weights.copy()
            candidates = [('smoothed', None, None, base)]
            for h in H_GRID:
                for o in O_GRID:
                    w, _ = falloff(welded, joint, s, arm, h, o, base)
                    candidates.append(('falloff', h, o, normalize(w)))
            scored = [(evaluate(welded, c[3], ids, matrices, band_specs, armpit, limits), n, c) for n, c in enumerate(candidates)]
            (failing, excess), n, chosen = min(scored, key=lambda x: (x[0][0], x[0][1], x[1]))
            welded.weights = chosen[3]
            record[f'{joint}_{s}'] = {'kind': chosen[0], 'half_width_m': chosen[1], 'offset_m': chosen[2], 'failing_poses': failing,
                                      'excess': excess, 'smoothed_baseline': list(scored[0][0]), 'poses': ids}
    return record


def cap(welded, influences):
    """At most `influences` weights per vertex (the largest), normalized."""
    w = welded.weights
    if w.shape[1] > influences:
        order = np.argsort(-w, axis=1)
        keep = np.zeros_like(w, bool)
        np.put_along_axis(keep, order[:, :influences], True, axis=1)
        w = np.where(keep, w, 0.0)
    welded.weights = normalize(w)
