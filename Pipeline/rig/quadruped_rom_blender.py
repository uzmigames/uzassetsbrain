"""Inside Blender (headless, --factory-startup): range-of-motion check of a rigged quadruped (quadruped_rig_blender.py).

  blender -b --factory-startup --python Pipeline/rig/quadruped_rom_blender.py -- --rig DIR/rig.blend --out DIR [--poses P.json]

Poses (rotations about each bone's head on a world axis, X, Y, Z or a vector [x, y, z], or ["MOVE", [x, y, z]] in metres; the rest pose first): rest; neck down (grazing); head and neck
turned; jaw open and ears turned; fore leg step (carpus folded); both carpi folded; hind leg step (hock and fetlock);
rear (fore legs folded, croup lowered); tail swing and lift; gallop reach (fore forward, hind back). For every pose: Workbench renders from the side and the front
three-quarter (DIR/review/rom-<pose>-<view>.png) with the bone lines drawn over them (bone heads/tails projected to
the camera, DIR/review/rom-bones.json), and the edge stretch of the bone material (deformed / rest length of every
bone edge: a skeleton must stay rigid away from the joints): fraction of edges stretched over 25 % and the p99 ratio;
inverted bone triangles (normal turned over 120 degrees from weighted inverse-transpose skin transport), with
degenerate triangles and singular/reflected skin maps counted as failures; original all-edge and dominant-bone
normal measurements retained as raw diagnostics; new bone self-intersections
(BVH overlap pairs absent at rest, unless the two triangles were under 2 mm apart at rest and their pieces moved
together within 2 mm) between bones that are not the same, parent and child or siblings (contact
inside a joint is articulation, reported as joint_contacts). Each pose and the whole set get technical_status (LIMITS). Weight colours
per dominant bone: DIR/review/weights-<view>.png. Writes DIR/rom-report.json. The rig file is only read."""
import argparse
import json
from collections import Counter
import math
import sys
from pathlib import Path

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Euler, Matrix, Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import rom_contacts  # noqa: E402
import rom_skin_metrics  # noqa: E402

# world-axis rotations in degrees about each bone's head: X = flexion in the side plane (positive turns the bone's tail
# toward the head: a leg steps forward, the hanging tail tucks under; negative lifts the tail), Z = turn about the vertical (positive to the creature's left), Y = roll about the body's long axis
POSES = {
    'rest': {},
    'neck_down': {'neck_02': ('X', -15), 'neck_03': ('X', -20), 'head': ('X', -20)},
    'head_turn': {'neck_02': ('Z', 12), 'neck_03': ('Z', 12), 'head': ('Z', 12)},
    'jaw_ears': {'jaw': ('X', -12), 'ear_l': ('Y', 20), 'ear_r': ('Y', -20)},
    'fore_step': {'forearm_l': ('X', 25), 'cannon_front_l': ('X', -70), 'pastern_front_l': ('X', 20)},
    'fore_flex_both': {'cannon_front_l': ('X', -80), 'cannon_front_r': ('X', -80)},
    'hind_step': {'thigh_l': ('X', 20), 'cannon_back_l': ('X', 40), 'pastern_back_l': ('X', -25)},
    'rear': {'pelvis': ('X', -15), 'forearm_l': ('X', 35), 'forearm_r': ('X', 35),
             'cannon_front_l': ('X', -70), 'cannon_front_r': ('X', -70)},
    'tail_swing': {'tail_01': ('Z', 10), 'tail_02': ('Z', 10), 'tail_03': ('Z', 10), 'tail_01x': ('X', -15)},
    'gallop_reach': {'forearm_l': ('X', 30), 'forearm_r': ('X', 30), 'thigh_l': ('X', -25), 'thigh_r': ('X', -25)},
}
POSE_LIMITS = {}     # --poses {"pose_limits": {pose: {limit: value}}}: a limit of one pose, over the common one
LIMITS = {'edges_over_25pct': 0.0, 'inverted_triangles': 0, 'new_intersections': 0, 'hair_edges_over_25pct': 0.02,
          'hair_bone_contacts': 0}
SKINNED = False      # --poses {"skinned": true}: a skinned body, not a skeleton of rigid pieces cut at the joints



def main():
    argv = sys.argv[sys.argv.index('--') + 1:]
    p = argparse.ArgumentParser()
    p.add_argument('--rig', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--poses', help='JSON {"poses": {pose: {bone: [axis, degrees]}}, "limits": {...}} replacing POSES and LIMITS; "views": {name: degrees} adds '
                                   'level cameras, 0 in front of the creature, 90 on its left, 180 behind it')
    a = p.parse_args(argv)
    more_views = {}
    if a.poses:
        global POSES, LIMITS, POSE_LIMITS, SKINNED
        spec = json.loads(Path(a.poses).read_text(encoding='utf8'))
        SKINNED = bool(spec.get('skinned'))
        POSES = {pose: {bone: tuple(turn) for bone, turn in rots.items()} for pose, rots in spec['poses'].items()}
        LIMITS = spec['limits']
        POSE_LIMITS = spec.get('pose_limits') or {}
        more_views = spec.get('views') or {}
    out = Path(a.out).resolve()
    (out / 'review').mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(Path(a.rig).resolve()))
    arm = bpy.data.objects['Armature']
    low = next(o for o in bpy.data.objects if o.type == 'MESH' and o.name.endswith('_Low'))
    me = low.data
    hair = {i for i, m in enumerate(me.materials) if m and m.name in ('Hair', 'Mane')}
    edges = np.array([e.vertices[:] for e in me.edges])
    bone_edge = np.ones(len(edges), bool)
    vmat = np.full(len(me.vertices), -1)
    for f in me.polygons:
        if f.material_index in hair:
            vmat[list(f.vertices)] = 1
    bone_edge = (vmat[edges[:, 0]] != 1) & (vmat[edges[:, 1]] != 1)
    scene = bpy.context.scene
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'SINGLE'
    scene.display.shading.single_color = (0.75, 0.72, 0.66)
    scene.render.resolution_x, scene.render.resolution_y = 1200, 900
    scene.world = scene.world or bpy.data.worlds.new('World')
    scene.world.color = (0.62, 0.62, 0.63)
    cam = bpy.data.objects.new('Cam', bpy.data.cameras.new('Cam'))
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.data.type = 'ORTHO'
    cam.data.sensor_fit = 'HORIZONTAL'
    cam.data.ortho_scale = 3.1
    q = (math.sin(math.radians(45)), -math.cos(math.radians(45)), 0)
    views = {'side': ((1, 0, 0), (math.pi / 2, 0, math.pi / 2)), 'three_quarter': (q, (math.pi / 2, 0, math.radians(45)))}
    for view, degrees in more_views.items():
        t = math.radians(degrees)
        views[view] = ((math.sin(t), -math.cos(t), 0), (math.pi / 2, 0, t))
    centre = Vector((0, -0.35, 0.95))

    def frame_view(points, direction, rotation):
        matrix = np.array(Euler(rotation).to_matrix())
        camera_points = points @ matrix
        camera_centre = (camera_points.min(axis=0) + camera_points.max(axis=0)) / 2
        centre = Vector(camera_centre @ matrix.T)
        cam.location = centre + Vector(direction) * 10
        cam.rotation_euler = rotation
        span = np.ptp(camera_points, axis=0)
        aspect = scene.render.resolution_x / scene.render.resolution_y
        cam.data.ortho_scale = max(float(span[0]), float(span[1]) * aspect) * 1.12
    dg = bpy.context.evaluated_depsgraph_get()
    rest = None
    rest_exact = None
    rest_hair = None
    me.calc_loop_triangles()
    tri_all = np.array([t.vertices[:] for t in me.loop_triangles])
    bone_tri = np.array([me.polygons[t.polygon_index].material_index not in hair for t in me.loop_triangles])
    groups = {g.index: g.name for g in low.vertex_groups}
    groups_rev = {n: i for i, n in groups.items()}
    dominant = np.zeros(len(me.vertices), int)
    skin_weights = np.zeros((len(me.vertices), max(groups) + 1))
    for vtx in me.vertices:
        if vtx.groups:
            dominant[vtx.index] = max(vtx.groups, key=lambda g: g.weight).group
            for group in vtx.groups:
                skin_weights[vtx.index, group.group] = group.weight
    skin_weights /= np.maximum(skin_weights.sum(1, keepdims=True), 1e-12)

    def rotations(tri):
        """Rotation of the dominant bone of each triangle's first vertex (pose matrix relative to rest)."""
        mats = {}
        for gi, name in groups.items():
            pb = arm.pose.bones.get(name)
            if pb:
                m = (arm.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ arm.matrix_world.inverted()).to_3x3()
                mats[gi] = np.array(m)
        eye = np.eye(3)
        return np.array([mats.get(dominant[t[0]], eye) for t in tri])

    parent_of = {groups_rev[b.name]: groups_rev.get(b.parent.name) for b in arm.data.bones if b.parent and b.name in groups_rev}

    # the cut surfaces between rigid pieces: vertices duplicated by the rig's split (same rest position, two bones)
    rest_co = np.array([(low.matrix_world @ x.co)[:] for x in me.vertices])
    key = {}
    for i, c in enumerate(np.round(rest_co, 6)):
        key.setdefault(tuple(c), []).append(i)
    cut = {}
    for idx in key.values():
        labs = {int(dominant[i]) for i in idx}
        if len(labs) == 2:
            pair = tuple(sorted(labs))
            cut.setdefault(pair, []).append(rest_co[idx[0]])
    cut = {k: np.array(v) for k, v in cut.items()}

    def in_joint(g1, g2, c1, c2, reach=0.04):
        """Contact inside a joint: the same bone, or a parent and child with both triangles within `reach` of the cut
        surface between their two pieces (where the generated skeleton was fused). Anything else is a collision."""
        if g1 == g2:
            return True
        if SKINNED:                # one continuous skin: bones up to two links apart (parent, sibling) share a joint
            p1, p2 = parent_of.get(g1), parent_of.get(g2)
            return p1 == g2 or p2 == g1 or (p1 is not None and p1 == p2) or parent_of.get(p1) == g2 or parent_of.get(p2) == g1
        if not (parent_of.get(g1) == g2 or parent_of.get(g2) == g1):
            return False
        border = cut.get(tuple(sorted((int(g1), int(g2)))))
        if border is None:
            return False
        return max(np.min(np.linalg.norm(border - c1, axis=1)), np.min(np.linalg.norm(border - c2, axis=1))) < reach

    def rest_gap(c, ta, tb):
        """Distance between two triangles (vertex to triangle both ways; edge crossings are caught by the overlap)."""
        from mathutils.geometry import closest_point_on_tri
        A_ = [Vector(c[i]) for i in ta]
        B_ = [Vector(c[i]) for i in tb]
        return min(min((q - closest_point_on_tri(q, *B_)).length for q in A_),
                   min((q - closest_point_on_tri(q, *A_)).length for q in B_))

    def deform():
        """Pose matrix of every weighted bone (armature space to armature space; the armature sits at the origin)."""
        out_ = {}
        for gi, name in groups.items():
            pb = arm.pose.bones.get(name)
            if pb:
                out_[gi] = np.array(arm.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted() @ arm.matrix_world.inverted())
        return out_

    def rest_contact(c, ta, tb, mats):
        """A crossing that only repeats a rest contact: the triangles were under 2 mm apart at rest AND the two pieces
        moved together (the second triangle, carried by the first one's bone, lands within 2 mm of where it is). Pieces
        touching at rest that then move against each other are counted like any other crossing."""
        m = mats.get(int(dominant[ta[0]]))
        return m is not None and rom_contacts.repeats_rest_contact(rest_gap(rest, ta, tb), rest[list(tb)], c[list(tb)], m)

    def self_pairs(co, tri, eps=0.0):
        from mathutils.bvhtree import BVHTree
        t_ = BVHTree.FromPolygons([Vector(c) for c in co], [tuple(int(i) for i in x) for x in tri], epsilon=eps)
        out_ = set()
        for a_, b_ in t_.overlap(t_):
            if a_ < b_ and not (set(tri[a_]) & set(tri[b_])):
                out_.add((a_, b_))
        return out_
    report, bones2d = {}, {}
    for pose, rots in POSES.items():
        for pb in arm.pose.bones:                          # every pose starts from the rest pose
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (0, 0, 0)
            pb.location = (0, 0, 0)
            pb.scale = (1, 1, 1)
        bpy.context.view_layer.update()
        depth = lambda n: len(arm.pose.bones[n].parent_recursive)
        todo = [(name[:-1] if name.endswith('x') and name[:-1] in arm.pose.bones else name, val) for name, val in rots.items()]
        missing = [b_ for b_, _ in todo if b_ not in arm.pose.bones]
        if missing:
            raise SystemExit(f'pose {pose}: bones missing from the rig: {missing}')     # an unexecuted pose never passes
        for bone, (axis, deg) in sorted(todo, key=lambda x: depth(x[0])):
            pb = arm.pose.bones[bone]
            if axis == 'MOVE':                             # deg is a world-axis translation in metres
                pb.matrix = Matrix.Translation(Vector(deg)) @ pb.matrix
                bpy.context.view_layer.update()
                continue
            vec = {'X': Vector((-1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}[axis] if isinstance(axis, str) else Vector(axis)
            R = Matrix.Rotation(math.radians(deg), 4, vec)
            head = pb.head.copy()
            pb.matrix = Matrix.Translation(head) @ R @ Matrix.Translation(-head) @ pb.matrix
            bpy.context.view_layer.update()
        dg.update()
        ev = low.evaluated_get(dg)
        co = np.array([(low.matrix_world @ x.co)[:] for x in ev.to_mesh().vertices])
        ev.to_mesh_clear()
        if rest is None:
            rest = co.copy()
        L0 = np.linalg.norm(rest[edges[:, 0]] - rest[edges[:, 1]], axis=1)
        L1 = np.linalg.norm(co[edges[:, 0]] - co[edges[:, 1]], axis=1)
        ratio = (L1 / np.maximum(L0, 1e-9))[bone_edge]
        # inversion: a bone triangle whose normal turned more than 120 degrees from the rigid turn of its bone
        tri = np.array([t.vertices[:] for t in me.loop_triangles])
        n0 = np.cross(rest[tri[:, 1]] - rest[tri[:, 0]], rest[tri[:, 2]] - rest[tri[:, 0]])
        n1 = np.cross(co[tri[:, 1]] - co[tri[:, 0]], co[tri[:, 2]] - co[tri[:, 0]])
        rot = rotations(tri)
        n0r = np.einsum('nij,nj->ni', rot, n0)
        cosang = np.sum(n0r * n1, 1) / np.maximum(np.linalg.norm(n0r, axis=1) * np.linalg.norm(n1, axis=1), 1e-12)
        raw_inverted = int((cosang[bone_tri] < -0.5).sum())
        mats = deform()
        skin_matrices = np.array([mats.get(i, np.eye(4)) for i in range(skin_weights.shape[1])])
        orientation = rom_skin_metrics.normal_metrics(rest, co, tri, skin_weights, skin_matrices)
        inverted = int(orientation['failed'][bone_tri].sum())
        # new intersections: bone triangle pairs crossing in this pose and not in the rest pose (BVH self-overlap)
        pairs = self_pairs(co, tri[bone_tri])
        btri = tri[bone_tri]
        # rest contacts: pairs whose triangles are within 2 mm in the rest pose (a BVH epsilon only widens the boxes,
        # the triangle test stays exact, so touching pieces would read as new crossings from rounding alone)
        if rest_exact is None:
            rest_exact = pairs
        fresh = {pr for pr in pairs - rest_exact if not rest_contact(co, btri[pr[0]], btri[pr[1]], mats)}
        # contact inside a joint (the same bone or parent and child) is articulation; anything else is a collision
        cen = (rest[btri[:, 0]] + rest[btri[:, 1]] + rest[btri[:, 2]]) / 3
        far = [(a_, b_) for a_, b_ in fresh if not in_joint(dominant[btri[a_][0]], dominant[btri[b_][0]], cen[a_], cen[b_])]
        new_pairs = len(far)
        joint_pairs = len(fresh) - len(far)
        entry = rom_skin_metrics.edge_metrics(rest, co, edges, skin_weights, bone_edge)
        entry.update(inverted_triangles=inverted, new_intersections=new_pairs, joint_contacts=joint_pairs,
                     raw_dominant_inverted_triangles=raw_inverted,
                     orientation_flipped_triangles=int(orientation['flipped'][bone_tri].sum()),
                     degenerate_triangles=int(orientation['degenerate'][bone_tri].sum()),
                     invalid_skin_triangles=int(orientation['invalid_skin'][bone_tri].sum()))
        rigid_vertex = ((skin_weights > 0).sum(1) == 1)
        rigid_triangle = (rigid_vertex[tri].all(axis=1)
                          & (dominant[tri] == dominant[tri[:, 0]][:, None]).all(axis=1))
        entry['orientation_failure_triangles'] = {}
        for category, region in [('rigid', rigid_triangle), ('blend', ~rigid_triangle)]:
            ids = np.flatnonzero(bone_tri & region & orientation['failed'])
            entry['orientation_failure_triangles'][category] = {
                'count': len(ids), 'first_triangle_ids': ids[:12].tolist()}
        entry_pairs = Counter(tuple(sorted((groups.get(dominant[btri[a_][0]]), groups.get(dominant[btri[b_][0]])))) for a_, b_ in far)
        where = {}
        for a_, b_ in far:                                  # rest position of each colliding pair, to find its cause
            k_ = tuple(sorted((groups.get(dominant[btri[a_][0]]), groups.get(dominant[btri[b_][0]]))))
            where.setdefault(k_, []).append((cen[a_] + cen[b_]) / 2)
        entry['intersecting_bones'] = [[f'{x}/{y}', n, [round(float(c), 3) for c in np.mean(where[(x, y)], 0)]]
                                       for (x, y), n in entry_pairs.most_common(6)]
        # hair: the cards follow their bones (stretch of hair edges) and do not pass into the bone in the pose
        hr = (L1 / np.maximum(L0, 1e-9))[~bone_edge]
        entry['hair_edges_over_25pct'] = round(float((np.abs(hr - 1) > 0.25).mean()), 5) if len(hr) else 0.0
        htri = tri[~bone_tri]
        if len(htri):
            from mathutils.bvhtree import BVHTree
            hb = BVHTree.FromPolygons([Vector(c) for c in co], [tuple(int(i) for i in x) for x in htri])
            bb = BVHTree.FromPolygons([Vector(c) for c in co], [tuple(int(i) for i in x) for x in tri[bone_tri]])
            crossing = set(hb.overlap(bb))
            if rest_hair is None:
                rest_hair = crossing                                       # cards crossing at rest: the low/UV gate's
            contacts = {pr for pr in crossing - rest_hair if not rest_contact(co, htri[pr[0]], btri[pr[1]], mats)}
            entry['hair_bone_contacts'] = len(contacts)                   # new contacts of the cards with the bone
            hb_pairs = Counter(groups.get(dominant[htri[a_][0]]) + '>' + groups.get(dominant[tri[bone_tri][b_][0]]) for a_, b_ in contacts)
            entry['hair_contact_bones'] = [[k, n] for k, n in hb_pairs.most_common(6)]
        entry['technical_status'] = 'pass' if all(entry[k] <= v for k, v in {**LIMITS, **POSE_LIMITS.get(pose, {})}.items()) else 'fail'
        report[pose] = entry
        for view, (d, rot) in views.items():
            frame_view(co, d, rot)
            dg.update()
            path = out / 'review' / f'rom-{pose}-{view}.png'
            scene.render.filepath = str(path)
            bpy.ops.render.render(write_still=True)
            lines = []
            for pb in arm.pose.bones:
                h = world_to_camera_view(scene, cam, arm.matrix_world @ pb.head)
                t = world_to_camera_view(scene, cam, arm.matrix_world @ pb.tail)
                lines.append([pb.name, [h.x, 1 - h.y], [t.x, 1 - t.y]])
            bones2d[path.name] = lines
    # weight colours: one hue per bone (dominant influence), rest pose, side and three-quarter
    for pb in arm.pose.bones:
        pb.rotation_euler = (0, 0, 0)
        pb.location = (0, 0, 0)
    dg.update()
    col = me.color_attributes.new('BoneColour', 'BYTE_COLOR', 'POINT') if 'BoneColour' not in me.color_attributes else me.color_attributes['BoneColour']
    rng = np.random.default_rng(5)
    palette = rng.uniform(0.15, 1.0, (max(groups) + 1 if groups else 1, 3))
    for vtx in me.vertices:
        c = palette[dominant[vtx.index]]
        col.data[vtx.index].color = (*c, 1.0)
    me.color_attributes.active_color = col
    scene.display.shading.color_type = 'VERTEX'
    for view, (d, rot) in views.items():
        frame_view(rest, d, rot)
        scene.render.filepath = str(out / 'review' / f'weights-{view}.png')
        bpy.ops.render.render(write_still=True)
    report['technical_status'] = 'pass' if all(v.get('technical_status') == 'pass' for k, v in report.items() if isinstance(v, dict)) else 'fail'
    (out / 'review' / 'rom-bones.json').write_text(json.dumps(bones2d), encoding='utf8')
    (out / 'rom-report.json').write_text(json.dumps(report, indent=1), encoding='utf8')
    print('ROM', json.dumps(report))


main()
