"""Inside Blender (headless, --factory-startup): skeleton and weights of a skeletal quadruped low (bone + hair cards).

  blender -b --factory-startup --python Pipeline/rig/quadruped_rig_blender.py -- --low LOW.blend --out DIR

The low is in the importer's frame (metres, ground z = 0, head toward -Y, the creature's left toward +X). Landmarks from
the bone surface (Pipeline/generation/quadruped_hair.py: poll, withers, croup, tail dock and chain, hoof clusters) and
from horizontal slices of each leg column give the joints:
  root (ground, under the body) > pelvis > spine_01..03 > chest > neck_base > neck_01..03 > head > jaw, ear_l, ear_r
  pelvis > tail_01..06 (along the tail chain); pelvis > thigh > shin > cannon_back > pastern_back > hoof_back (_l, _r)
  chest > scapula > upperarm > forearm > cannon_front > pastern_front > hoof_front (_l, _r)
Leg joints sit at the column centroid of their slice; their heights are the equine ratios of the withers height
(fore: shoulder 0.72, elbow 0.62, carpus 0.32, fetlock 0.15, coronet 0.06; hind: hip 0.70, stifle 0.56, hock 0.36,
fetlock 0.15, coronet 0.06). Bones point along +Y of their own frame, roll so local Z faces forward (-Y world) on the
limbs and up on the spine.
Weights: every bone vertex goes to the bone it reaches first along the surface (geodesic labels with a cost on concave
creases, Pipeline/rig/geodesic_labels.py: a rib must not follow the scapula beside it), each bone walking only inside its
own region (REACH capsule, SIDE of the body, CLIP at the chain joints: the sternum and ribs never follow a leg); leg joints
sit at the centroid of the front (elbow, hock) or back (carpus) of the slice (FRONT); the mesh is then cut along the
label borders (border vertices duplicated, faces and UVs unchanged). Most segments weigh 1.0 on their bone; the four
fore-carpus and hip seams share identical weights across duplicates, transitioning over 6 cm of surface distance on
each side to prevent visible openings. Every hair card follows rigidly the bone nearest its root (never an ear), or a
child of it when the card hangs along the child (fetlock feathering over the pastern); mane cards bend along the neck
chain (per-vertex weights blended across each joint),
except tail hair, whose vertices follow the nearest tail bone so the tail hair bends with the tail.
Writes DIR/rig.blend (object <name>_Low parented with an Armature modifier to the armature `Armature`, root at the
origin), DIR/rig-report.json (bones with heads/tails, weight counts, unweighted vertices) and DIR/review/rig-<view>.png
(bones over the mesh). The low file is only read."""
import argparse
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from joint_transition_weights import transition
sys.path.insert(0, str(HERE.parent / 'generation'))
import quadruped_hair  # noqa: E402

FORE = {'scapula': 0.92, 'upperarm': 0.72, 'forearm': 0.62, 'cannon_front': 0.32, 'pastern_front': 0.15,
        'hoof_front': 0.06}
HIND = {'thigh': 0.70, 'shin': 0.56, 'cannon_back': 0.36, 'pastern_back': 0.15, 'hoof_back': 0.06}
REACH = {'head': 0.30, 'jaw': 0.12, 'ear_': 0.06, 'neck_0': 0.14, 'tail_': 0.08, 'scapula': 0.14, 'upperarm': 0.12,
         'forearm': 0.13, 'cannon': 0.12, 'pastern': 0.12, 'hoof': 0.12, 'thigh': 0.13, 'shin': 0.10, 'pelvis': 0.65,
         'spine': 0.65, 'chest': 0.65, 'neck_base': 0.65}
FRONT = {'forearm': 0.07, 'cannon_front': -0.04, 'cannon_back': 0.07}   # elbow, hock: front of the slice; carpus: back (m)
# chain bones start at their joint planes (segment parameter range); the parent takes the wedge between two tilted planes,
# the last neck bone ends at the skull's, and the skull reaches only a little behind its pivot (the nuchal crest rises
# above and behind the condyles: measured 0.17 of the skull length); the distal radius flares 0.12 m from its axis
CLIP = {'neck_03': (0.0, 1.0), 'neck_0': (0.0, None), 'tail_': (0.0, None), 'head': (-0.25, None)}
NECK_CHAIN = ['neck_base', 'neck_01', 'neck_02', 'neck_03', 'head']   # mane cards rooted on the neck bend along it
BLEND = 0.06
JOINT_TRANSITIONS = [('forearm_' + side, 'cannon_front_' + side) for side in ('l', 'r')] + [
    ('pelvis', 'thigh_' + side) for side in ('l', 'r')]
SIDE = {'ear_': 0.0, 'scapula': 0.02, 'upperarm': 0.07, 'forearm': 0.09, 'thigh': 0.04}


def column_centre(v, xy, z, radius, band=0.025, front=None):
    """Centroid in x, y of the bone vertices in a horizontal slice near xy (the leg column at height z). With `front`
    (metres), only the front of the slice counts (negative: the back): the elbow and hock axes lie in the condyles, and the
    olecranon and calcaneus behind them would pull the centroid back; the carpus folds about its palmar side, where the
    rows stay in contact while the joint opens in front (a centred pivot drives the cannon into the forearm)."""
    s = v[(np.abs(v[:, 2] - z) < band) & (np.hypot(v[:, 0] - xy[0], v[:, 1] - xy[1]) < radius)]
    if front is not None and len(s) >= 6:
        s = s[s[:, 1] < s[:, 1].min() + front] if front > 0 else s[s[:, 1] > s[:, 1].max() + front]   # faces -Y
    return (s[:, 0].mean(), s[:, 1].mean()) if len(s) >= 6 else tuple(xy)


def leg_joints(v, hoof_xy, ratios, withers_z):
    """Joint positions from the hoof up: each slice is searched around the joint below it."""
    names = list(ratios)[::-1]                       # hoof first
    joints, xy = {}, hoof_xy
    for name in names:
        z = ratios[name] * withers_z
        radius = 0.09 if z < 0.7 * withers_z else 0.14
        c = column_centre(v, xy, z, radius, front=FRONT.get(name))
        joints[name] = Vector((c[0], c[1], z))
        xy = column_centre(v, xy, z, radius)              # the next slice is searched around the whole column
    return joints


def skeleton(v):
    lm = quadruped_hair.landmarks(v)
    prof = np.array(lm['profile'])
    top = lambda y: float(np.interp(y, prof[:, 0], prof[:, 1]))
    poll, withers, dock = (np.array(lm[k]) for k in ('poll', 'withers', 'dock'))
    wz = withers[2]
    lo = v.min(0)
    hooves = np.array(lm['fetlocks'])               # x, y (rear of the hoof), z: one per leg
    head_pts = v[v[:, 1] < poll[1] + 0.05]
    muzzle = head_pts[head_pts[:, 1].argmin()]
    croup_y = float(np.interp(0.75, [0, 1], [lo[1], v[:, 1].max()]))
    bones = {}

    def add(name, head, tail, parent):
        bones[name] = (Vector(head), Vector(tail), parent)
    def centre_z(y, below, above):
        """Height of the vertebral bodies at y: the median of the mid-sagittal bone between `below` and `above` metres
        under the dorsal line (the spinous processes are the dorsal line; the bodies sit under them)."""
        t = top(y)
        s_ = v[(np.abs(v[:, 0]) < 0.04) & (np.abs(v[:, 1] - y) < 0.03) & (v[:, 2] < t - above) & (v[:, 2] > t - below)]
        return float(np.median(s_[:, 2])) if len(s_) > 5 else t - (below + above) / 2
    ys = np.linspace(croup_y, withers[1], 5)          # pelvis to chest along the back, vertebral bodies under the tips
    pts = [Vector((0, y, centre_z(y, 0.32, 0.10))) for y in ys]
    add('root', (0, 0, 0), (0, -0.3, 0), None)          # at the origin: the engine export expects an origin root
    add('pelvis', pts[0] + Vector((0, 0.15, 0)), pts[0], 'root')
    for i, name in enumerate(['spine_01', 'spine_02', 'spine_03', 'chest']):
        add(name, pts[i], pts[i + 1], 'pelvis' if i == 0 else ['spine_01', 'spine_02', 'spine_03'][i - 1])
    # the neck leaves the thorax low, in front of the withers (the cervical bodies, not the tall withers spines)
    neck_ys = np.linspace(withers[1] - 0.18, poll[1] + 0.06, 4)
    neck = [Vector((0, y, centre_z(y, 0.30, 0.02))) for y in neck_ys]
    for i, name in enumerate(['neck_01', 'neck_02', 'neck_03']):
        add(name, neck[i], neck[i + 1], 'neck_base' if i == 0 else f'neck_0{i}')
    add('neck_base', pts[-1], neck[0], 'chest')
    add('head', neck[-1], Vector(muzzle), 'neck_03')
    add('jaw', neck[-1] + Vector((0, -0.06, -0.12)), Vector(muzzle) + Vector((0, 0.06, -0.08)), 'head')
    for side, s in (('l', 1), ('r', -1)):
        ear = v[(v[:, 1] < poll[1] + 0.1) & (v[:, 2] > poll[2]) & (np.sign(v[:, 0]) == s)]
        tip = ear[ear[:, 2].argmax()] if len(ear) else poll + np.array([0.06 * s, 0, 0.1])
        add(f'ear_{side}', Vector((0.045 * s, poll[1] + 0.02, poll[2] - 0.01)), Vector(tip), 'head')
    chain = np.array(lm['tail_chain'])
    rear = v[(np.abs(v[:, 0]) < 0.05) & (v[:, 1] > dock[1] - 0.02) & (v[:, 2] < dock[2])]
    path = np.vstack([dock[None], chain, rear])
    path = path[np.argsort(-path[:, 2])]                 # the tail hangs: top to bottom is root to tip
    keep = [0]
    for i in range(1, len(path)):                        # a monotone walk down the chain, small steps only
        if np.linalg.norm(path[i] - path[keep[-1]]) < 0.12:
            keep.append(i)
    path = path[keep]
    seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    at = np.linspace(0, seg[-1], 7)
    tail_pts = [Vector([float(np.interp(t, seg, path[:, k])) for k in range(3)]) for t in at]
    for i in range(6):
        add(f'tail_0{i + 1}', tail_pts[i], tail_pts[i + 1], 'pelvis' if i == 0 else f'tail_0{i}')
    hoof_y = np.median(hooves[:, 1])
    for leg in hooves:
        side = 'l' if leg[0] > 0 else 'r'
        front = leg[1] < hoof_y
        ratios = FORE if front else HIND
        j = leg_joints(v, (leg[0], leg[1] - 0.04), ratios, wz)
        if front:                                       # the scapula blade lies on the ribcage side, below the withers
            sh = j['upperarm']
            j['scapula'] = Vector((sh.x * 0.85, sh.y + 0.12, wz - 0.12))
        names = list(ratios)
        ground = Vector((j[names[-1]].x, j[names[-1]].y - 0.05, 0.0))
        for k, name in enumerate(names):
            head = j[name]
            tail = j[names[k + 1]] if k + 1 < len(names) else ground
            parent = ('chest' if front else 'pelvis') if k == 0 else f'{names[k - 1]}_{side}'
            add(f'{name}_{side}', head, tail, parent)
    return bones, lm


def build_armature(bones):
    arm = bpy.data.armatures.new('Armature')
    ob = bpy.data.objects.new('Armature', arm)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode='EDIT')
    for name, (head, tail, _) in bones.items():
        eb = arm.edit_bones.new(name)
        eb.head, eb.tail = head, tail
        if (tail - head).length < 1e-4:
            eb.tail = head + Vector((0, 0, 0.02))
        limb = any(k in name for k in ('thigh', 'shin', 'cannon', 'pastern', 'hoof', 'scapula', 'upperarm', 'forearm'))
        eb.align_roll(Vector((0, -1, 0)) if limb else Vector((0, 0, 1)))
    for name, (_, _, parent) in bones.items():
        if parent:
            arm.edit_bones[name].parent = arm.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT')
    return ob


def seg_dist(p, a, b):
    d = b - a
    t = np.clip(((p - a) @ d) / max(d @ d, 1e-12), 0, 1)
    return np.linalg.norm(p - (a + np.outer(t, d)), axis=1)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    p = argparse.ArgumentParser()
    p.add_argument('--low', required=True)
    p.add_argument('--out', required=True)
    a = p.parse_args(argv)
    out = Path(a.out).resolve()
    (out / 'review').mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(Path(a.low).resolve()))
    bpy.context.preferences.filepaths.save_version = 0
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    for o in list(bpy.data.objects):
        if o is not low:
            bpy.data.objects.remove(o)
    me = low.data
    V = np.array([(low.matrix_world @ x.co)[:] for x in me.vertices])
    hair_mats = {i for i, m in enumerate(me.materials) if m and m.name in ('Hair', 'Mane')}
    face_mat = np.array([f.material_index for f in me.polygons])
    hair_vert = np.zeros(len(V), bool)
    for f in me.polygons:
        if f.material_index in hair_mats:
            hair_vert[list(f.vertices)] = True
    bone_v = V[~hair_vert]
    bones, lm = skeleton(bone_v)
    arm = build_armature(bones)
    names = [n for n in bones if n != 'root']
    A = np.array([bones[n][0][:] for n in names])
    B = np.array([bones[n][1][:] for n in names])
    D = np.stack([seg_dist(V, A[i], B[i]) for i in range(len(names))], 1)      # (verts, bones)
    weights = np.zeros_like(D)
    rows = np.arange(len(V))
    # bone vertices: geodesic labels over the fused mesh (Pipeline/rig/geodesic_labels.py), seeds = vertices within
    # 3 cm of their nearest bone segment; concave creases (where two bones of the generated skeleton touch) cost more
    near = np.argmin(D, 1)
    # seed radius per bone: wide bones (skull, vertebrae with their processes, pelvis) need their whole surface seeded,
    # or a small neighbour (an ear, the jaw) floods them along the surface
    wide = {'head': 0.10, 'chest': 0.08, 'spine_01': 0.08, 'spine_02': 0.08, 'spine_03': 0.08, 'pelvis': 0.10,
            'neck_base': 0.07, 'neck_01': 0.06, 'neck_02': 0.06, 'neck_03': 0.06, 'jaw': 0.025}
    radius = np.array([wide.get(n, 0.03) for n in names])
    seed = (~hair_vert) & (D[rows, near] < radius[near])
    for side in ('l', 'r'):                               # an ear starts above its base: the poll belongs to the head
        k = names.index(f'ear_{side}')
        seed &= ~((near == k) & (V[:, 2] < A[k][2] + 0.03))
    # the region each bone may take: a capsule around its segment (REACH, metres; wide for the trunk bones, which own the
    # ribs and sternum) on its own side of the body (SIDE: minimum |x| on the bone's side), chain bones cut at their joint
    # planes (CLIP), so a leg cannot walk through the elbow or hip contact into the sternum, ribs or pelvis, an ear into
    # the poll, the neck into the skull, the tail into the sacrum, nor the trunk down a leg
    M = np.ones((len(V), len(names)), bool)
    for k, n in enumerate(names):
        r = next((v_ for key, v_ in REACH.items() if n.startswith(key)), None)
        if r is not None:
            M[:, k] = D[:, k] < r
        cl = next((v_ for key, v_ in CLIP.items() if n.startswith(key)), None)
        if cl is not None:
            d_ = B[k] - A[k]
            t_ = ((V - A[k]) @ d_) / max(d_ @ d_, 1e-12)
            M[:, k] &= (t_ >= cl[0]) & ((t_ <= cl[1]) if cl[1] is not None else True)
        sd = next((v_ for key, v_ in SIDE.items() if n.startswith(key)), None)
        if sd is not None and n[-2:] in ('_l', '_r'):
            M[:, k] &= V[:, 0] * (1 if n.endswith('_l') else -1) > sd
    seed &= M[rows, near]
    bm0 = bmesh.new()
    bm0.from_mesh(me)
    E = np.array([[e.verts[0].index, e.verts[1].index] for e in bm0.edges])
    C = np.array([e.calc_face_angle_signed(0.0) if len(e.link_faces) == 2 else 0.0 for e in bm0.edges])
    bm0.free()
    work = out / 'work'
    work.mkdir(exist_ok=True)
    np.savez(work / 'geo-in.npz', V=V, E=E, C=C, S=np.flatnonzero(seed), L=near[seed], M=M)
    import subprocess
    run = subprocess.run(['python', str(HERE / 'geodesic_labels.py'), str(work / 'geo-in.npz'), str(work / 'geo-out.npz')],
                         capture_output=True, text=True)
    if run.returncode != 0 or not (work / 'geo-out.npz').is_file():
        raise SystemExit('geodesic labels failed: ' + (run.stdout + run.stderr)[-600:])
    label = np.load(work / 'geo-out.npz')['label']
    # a separate island with no seed of a bone allowed there (a sternum tip seeded only by the excluded legs) takes the
    # nearest bone whose region holds it
    lone = np.flatnonzero((label < 0) & ~hair_vert & M.any(1))
    label[lone] = np.argmin(np.where(M[lone], D[lone], np.inf), 1)
    unreached = int(((label < 0) & ~hair_vert).sum())
    if unreached:
        idx = np.flatnonzero((label < 0) & ~hair_vert)          # outside every bone's region: reported per nearest bone
        groups_ = {}
        for i in idx:
            groups_.setdefault(names[int(np.argmin(D[i]))], []).append(i)
        detail = {n: [len(g), np.round(V[g].mean(0), 3).tolist(), round(float(D[g, names.index(n)].max()), 3)]
                  for n, g in groups_.items()}
        raise SystemExit(f'geodesic labels: {unreached} bone vertices outside every bone region '
                         f'(nearest bone: count, centre, max distance) {detail}')
    # rigid segments: the fused generated skeleton is cut along the label borders (faces keep their UVs and shape, only
    # the border vertices are duplicated), so every bone moves as one rigid piece: no stretched or turned-over
    # triangles at the joints, the articulation of a real skeleton
    face_label = np.array([np.bincount(label[list(f.vertices)]).argmax() if f.material_index not in hair_mats else -1
                           for f in me.polygons])
    rest_corners = np.array([me.vertices[loop.vertex_index].co[:] for loop in me.loops])
    rest_uv = {uv.name: np.array([item.uv[:] for item in uv.data]) for uv in me.uv_layers}
    bm1 = bmesh.new()
    bm1.from_mesh(me)
    bm1.verts.ensure_lookup_table()
    bm1.faces.ensure_lookup_table()
    source_layer = bm1.verts.layers.int.new('rig_source_index')
    for vertex in bm1.verts:
        vertex[source_layer] = vertex.index
    cut = [e for e in bm1.edges if len(e.link_faces) == 2
           and face_label[e.link_faces[0].index] != face_label[e.link_faces[1].index]
           and face_label[e.link_faces[0].index] >= 0 and face_label[e.link_faces[1].index] >= 0]
    transitions = []
    for parent_name, child_name in JOINT_TRANSITIONS:
        parent, child = names.index(parent_name), names.index(child_name)
        seam = sorted({vertex.index for edge in cut
                       if {int(face_label[f.index]) for f in edge.link_faces} == {parent, child}
                       for vertex in edge.verts})
        ids, child_weight = transition(V, E, label, seam, parent, child)
        transitions.append((parent_name, child_name, parent, child, np.array(seam), ids, child_weight))
    bmesh.ops.split_edges(bm1, edges=cut)
    bm1.to_mesh(me)
    bm1.free()
    me.update()
    original_ids = np.array([item.value for item in me.attributes['rig_source_index'].data])
    me.attributes.remove(me.attributes['rig_source_index'])
    after_corners = np.array([me.vertices[loop.vertex_index].co[:] for loop in me.loops])
    assert np.array_equal(rest_corners, after_corners), 'rig split changed rest face corners'
    for uv in me.uv_layers:
        assert np.array_equal(rest_uv[uv.name], np.array([item.uv[:] for item in uv.data])), 'rig split changed UV'
    V = np.array([(low.matrix_world @ x.co)[:] for x in me.vertices])
    rows = np.arange(len(V))
    hair_vert = np.zeros(len(V), bool)
    vlabel = np.full(len(V), -1)
    for f in me.polygons:
        if f.material_index in hair_mats:
            hair_vert[list(f.vertices)] = True
        else:
            vlabel[list(f.vertices)] = face_label[f.index]
    D = np.stack([seg_dist(V, A[i], B[i]) for i in range(len(names))], 1)
    weights = np.zeros_like(D)
    bone_rows = np.flatnonzero(vlabel >= 0)
    weights[bone_rows, vlabel[bone_rows]] = 1.0
    transition_report = []
    shared_weights = np.zeros((len(label), len(names)))
    for parent_name, child_name, parent, child, seam, ids, child_weight in transitions:
        shared_weights[ids, child] += child_weight
        shared_weights[ids, parent] += 1.0 - child_weight
    shared_weights /= np.maximum(shared_weights.sum(1, keepdims=True), 1.0)
    affected = (vlabel >= 0) & (shared_weights[original_ids, np.maximum(vlabel, 0)] > 0)
    weights[affected] = shared_weights[original_ids[affected]]
    for parent_name, child_name, parent, child, seam, ids, child_weight in transitions:
        # Equal rest points and weights guarantee equal skinned positions for every pose.
        for source_id in seam:
            duplicate_ids = np.flatnonzero((original_ids == source_id) & ((vlabel == parent) | (vlabel == child)))
            assert len(duplicate_ids) >= 2, 'joint seam did not retain both sides'
            assert np.all(weights[duplicate_ids] == weights[duplicate_ids[0]]), 'joint seam weights diverged'
        transition_report.append({'parent': parent_name, 'child': child_name, 'width_m': 0.06,
            'seam_source_vertices': len(seam),
            'affected_split_vertices': int((affected & np.isin(original_ids, ids)).sum()),
            'seam_weights_identical': True})
    cut_edges = len(cut)
    # hair: one island per card; rigid to the bone nearest its root, tail hair per vertex to the tail bones
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    seen = np.zeros(len(V), bool)
    tail_idx = [i for i, n in enumerate(names) if n.startswith('tail_')]
    no_hair = np.array([n.startswith('ear_') for n in names])
    chain = [names.index(n) for n in NECK_CHAIN]

    def chain_weights(P):
        """Weights of points along the neck chain: arc position of the nearest chain point, linear blend of the two
        bones meeting at a joint within BLEND of it."""
        L_ = np.array([np.linalg.norm(B[k] - A[k]) for k in chain])
        start = np.r_[0, np.cumsum(L_)[:-1]]
        best = np.full(len(P), np.inf)
        arc = np.zeros(len(P))
        for j, k in enumerate(chain):
            d_ = B[k] - A[k]
            t_ = np.clip(((P - A[k]) @ d_) / (d_ @ d_), 0, 1)
            dist_ = np.linalg.norm(P - (A[k] + np.outer(t_, d_)), axis=1)
            win = dist_ < best
            best[win], arc[win] = dist_[win], start[j] + t_[win] * L_[j]
        W = np.zeros((len(P), len(names)))
        for j, k in enumerate(chain):
            lo, hi = start[j], start[j] + L_[j]
            up = np.clip((arc - (lo - BLEND)) / (2 * BLEND), 0, 1) if j else np.ones(len(P))
            down = np.clip(((hi + BLEND) - arc) / (2 * BLEND), 0, 1) if j < len(chain) - 1 else np.ones(len(P))
            W[:, k] = np.minimum(up, down)
        return W / np.maximum(W.sum(1, keepdims=True), 1e-9)
    for vert in bm.verts:
        if not hair_vert[vert.index] or seen[vert.index]:
            continue
        stack, island = [vert], []
        seen[vert.index] = True
        while stack:
            x = stack.pop()
            island.append(x.index)
            for e in x.link_edges:
                y = e.other_vert(x)
                if not seen[y.index]:
                    seen[y.index] = True
                    stack.append(y)
        island = np.array(island)
        root = island[np.argmax(V[island, 2])]
        nearest = int(np.argmin(np.where(no_hair, np.inf, D[root])))    # ears carry no hair: the forelock is the skull's
        kids = [nearest] + [i for i, n in enumerate(names) if bones[n][2] == names[nearest] and not no_hair[i]]
        centre = V[island].mean(0)
        nearest = kids[int(np.argmin([seg_dist(centre[None], A[i], B[i])[0] for i in kids]))]   # a card hanging over a
        # joint (fetlock feathering) follows the bone it hangs along
        weights[island] = 0
        if names[nearest] in NECK_CHAIN[1:-1]:
            # mane: the cards bend with the neck like skin, each vertex weighted along the chain by its position, blended
            # across every joint over BLEND metres (a rigid card would be cut by the next vertebra when the neck bends)
            weights[island] = chain_weights(V[island])
        elif names[nearest].startswith('tail_'):
            sub = D[np.ix_(island, tail_idx)]
            weights[island, np.array(tail_idx)[np.argmin(sub, 1)]] = 1.0
        else:
            weights[island, nearest] = 1.0
    bm.free()
    weights /= np.maximum(weights.sum(1, keepdims=True), 1e-9)
    for i, n in enumerate(names):
        vg = low.vertex_groups.new(name=n)
        idx = np.flatnonzero(weights[:, i] > 1e-4)
        for k in idx:
            vg.add([int(k)], float(weights[k, i]), 'REPLACE')
    mod = low.modifiers.new('Armature', 'ARMATURE')
    mod.object = arm
    low.parent = arm
    unweighted = int((weights.sum(1) < 0.99).sum())
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'rig.blend'), compress=True)
    report = {'low': a.low, 'bones': {n: {'head': [round(c, 4) for c in bones[n][0]], 'tail': [round(c, 4) for c in bones[n][1]],
                                          'parent': bones[n][2]} for n in bones},
              'bone_count': len(bones), 'vertices': len(V), 'hair_vertices': int(hair_vert.sum()),
              'unweighted_vertices': unweighted, 'max_influences': int((weights > 1e-4).sum(1).max()),
              'rigid_segment_cut_edges': cut_edges, 'island_fallback_vertices': int(len(lone)),
              'joint_transitions': transition_report, 'rest_face_corners_unchanged': True, 'rest_uv_unchanged': True}
    (out / 'rig-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('RIG', json.dumps({k: report[k] for k in ('bone_count', 'vertices', 'unweighted_vertices', 'max_influences')}))


main()
