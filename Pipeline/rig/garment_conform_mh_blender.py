"""Conform garments generated in another arm pose to the MetaHuman standard A-pose through the MH skeleton skin, and
write the MH skeleton with the character's arm proportions.

  blender -b --factory-startup --python Pipeline/rig/garment_conform_mh_blender.py -- --out DIR
      --base MH_Base.blend [--armature MH_Base] [--donor Body]
      --garment LABEL GARMENT.blend OBJECT [--garment ...]
      --wrist-target l X Y Z --wrist-target r X Y Z [--arm-ratio l K --arm-ratio r K]
      [--rigid-hands LABEL HANDS.blend OBJECT] [--sleeve-to-wrist] [--transfer LABEL OUT_LABEL LOW.blend OBJECT]

Method (first proven on a tunic):
  1. Garment pose. Per side with a wrist target (the centre of that sleeve's cuff, world metres), the whole MH arm
     (upperarm subtree) is rotated rigidly about the shoulder joint (upperarm head) by the smallest rotation that
     points the MH wrist (hand head) at the target. Elbow bend and the rest of the skeleton keep the MH rest.
  2. Weights. The donor body (default: the largest mesh skinned to the armature) is evaluated in that pose; each
     garment vertex takes, from the nearest point of the posed donor surface (barycentric interpolation), the fraction
     of its normalised deform weight that belongs to each side's arm subtree. That fraction is smoothed over the
     garment's own edges (--smooth-iterations, default 400): neighbours that reach donor points far apart (folds,
     layers away from the body) would otherwise tear (a tunic, 0 passes: 1,716 edges changed by > 5 mm).
  3. Conform. Every arm bone moves by the same rigid transform, so linear blend skinning back to the MH rest is exactly
     v' = v + a_l (R_l^-1 v - v) + a_r (R_r^-1 v - v). Vertices with no arm weight do not move. Vertex order, faces,
     UVs, materials and every other attribute stay; only coordinates change.
     --sleeve-to-wrist (MH hands at their MH rest): after R^-1 each side's transform adds an axial
     stretch about the shoulder along the MH arm axis d, x + (k-1) max((x - shoulder).d, 0) d, with
     k = arm ratio x |MH wrist - shoulder| / |target - shoulder|, so the cuff lands on the delivered wrist; the arm
     ratio defaults to 1.0 (MH skeleton unchanged). Same smoothed fractions; normals by the inverse transpose.
     --transfer (the lows after bake): the other mesh takes, from the nearest point of the garment's source surface
     (barycentric), the garment's smoothed fractions and goes through the same transforms. Running the tool on a low
     directly does not give the same field: the smoothing is per edge pass, so it spreads farther on a coarse mesh.
  4. Skeleton. A copy of the armature with each side's upperarm subtree scaled uniformly about the shoulder by the
     arm-length ratio (default |target - shoulder| / |MH wrist - shoulder|) and the hand subtree translated with the
     wrist: MH bone directions, rolls and hand size kept, arm bones K times their MH length. The meshes skinned to
     the armature (the hidden weight donor) are carried to it through their skin (each arm bone translated to its new
     head, never rotated) and saved with that shape as their rest.
  5. Optional rigid hands (MH hands in donor coordinates): each vertex is translated with the nearer MH wrist to the
     proportioned wrist; no rotation, no deformation.
Outputs: DIR/garments/<LABEL>.blend (collection Conformed, the object with its source name), DIR/garments/<LABEL>.
displacement.npy (float32 world displacement vector per vertex, metres), DIR/skeleton/MH_Proportioned.blend (the armature and its skinned meshes, source names),
DIR/conform-report.json. Exit 0 on success, 1 when an invariant fails (topology/UV changed, motion outside the arm
region, skeleton directions changed), 2 on bad input.
CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "rig-garment-conform-mh",
  "stages": ["rig"],
  "status": "candidate",
  "runtime": "Blender 5.2 headless (numpy, mathutils)",
  "inputs": {"base": "MH base .blend with the MH armature and its skinned body", "garment": "LABEL, .blend and object of each garment in the generated arm pose", "wrist-target": "per-side cuff centre in world metres", "arm-ratio": "optional per-side arm-length ratio", "rigid-hands": "optional MH hands in donor coordinates", "sleeve-to-wrist": "optional axial sleeve stretch so the cuff reaches the wrist (arm ratio 1.0 default)", "transfer": "optional LABEL OUT_LABEL BLEND OBJECT: the garment's field applied to its low"},
  "outputs": {"garments": "DIR/garments/<LABEL>.blend and .displacement.npy", "skeleton": "DIR/skeleton/MH_Proportioned.blend", "report": "DIR/conform-report.json"},
  "effects": {"files": "writes DIR only; the base and garment sources are read, never saved", "shared_app": false},
  "usage": "blender -b --factory-startup --python Pipeline/rig/garment_conform_mh_blender.py -- --out DIR --base MH_Base.blend --garment tunic placed.blend Mesh_0 --wrist-target l X Y Z --wrist-target r X Y Z",
  "archetypes": ["humanoid"],
  "limits": ["The owner-ordered MH arm conform only: rigid whole-arm rotation per side, linear blend; a garment far from the donor takes the nearest donor weights (see nearest_distance_m)", "Shape keys are refused; custom split normals are rotated with the same blend", "Arm twist about the arm axis is the minimal rotation, not measured from the garment"]
}
CATALOG_JSON_END
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

SIDES = ('l', 'r')
POSE_TOLERANCE_M = 1e-4
SMOOTH_ITERATIONS = 400


def parse(argv):
    p = argparse.ArgumentParser(description=__doc__.split('CATALOG_JSON_BEGIN')[0],
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--out', required=True)
    p.add_argument('--base', required=True)
    p.add_argument('--armature', default='MH_Base')
    p.add_argument('--donor', default=None, help='donor body mesh; default the largest mesh skinned to the armature')
    p.add_argument('--garment', nargs=3, action='append', default=[], metavar=('LABEL', 'BLEND', 'OBJECT'))
    p.add_argument('--wrist-target', nargs=4, action='append', default=[], metavar=('SIDE', 'X', 'Y', 'Z'))
    p.add_argument('--arm-ratio', nargs=2, action='append', default=[], metavar=('SIDE', 'K'))
    p.add_argument('--rigid-hands', nargs=3, default=None, metavar=('LABEL', 'BLEND', 'OBJECT'))
    p.add_argument('--smooth-iterations', type=int, default=SMOOTH_ITERATIONS,
                   help='Laplacian passes of the arm-fraction field over the garment edges')
    p.add_argument('--sleeve-to-wrist', action='store_true',
                   help='stretch each sleeve along the MH arm axis so its cuff (the wrist target) lands on the '
                        'delivered wrist; the arm ratio defaults to 1.0 (MH skeleton unchanged)')
    p.add_argument('--transfer', nargs=4, action='append', default=[], metavar=('LABEL', 'OUT_LABEL', 'BLEND', 'OBJECT'),
                   help="apply garment LABEL's field to another mesh of the same garment (its low)")
    a = p.parse_args(argv)
    try:
        a.targets = {s: np.array([float(x), float(y), float(z)]) for s, x, y, z in a.wrist_target}
        a.ratios = {s: float(k) for s, k in a.arm_ratio}
    except ValueError as e:
        p.error(str(e))
    if a.sleeve_to_wrist:
        a.ratios = {s: a.ratios.get(s, 1.0) for s in a.targets}
    labels = [g[0] for g in a.garment] + [t[1] for t in a.transfer]
    if len(set(labels)) != len(labels) or any(t[0] not in labels[:len(a.garment)] for t in a.transfer):
        p.error('transfer: LABEL must be a garment, OUT_LABEL unique')
    bad = (set(a.targets) | set(a.ratios)) - set(SIDES)
    if bad or not a.targets or any(k <= 0 for k in a.ratios.values()):
        p.error(f'wrist targets for sides {SIDES} required, positive ratios only (got {sorted(bad)})')
    if len({g[0] for g in a.garment}) != len(a.garment) or not a.garment:
        p.error('at least one garment, unique labels')
    return a


def world_points(ob, mesh=None):
    mesh = mesh or ob.data
    co = np.empty(len(mesh.vertices) * 3)
    mesh.vertices.foreach_get('co', co)
    m = np.asarray(ob.matrix_world, dtype=np.float64)
    return co.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]


def digest(mesh):
    """Topology and UV fingerprint: vertex count, face corners and every UV layer."""
    h = hashlib.sha256()
    h.update(str(len(mesh.vertices)).encode())
    loops = np.empty(len(mesh.loops), dtype=np.int32)
    mesh.loops.foreach_get('vertex_index', loops)
    h.update(loops.tobytes())
    for layer in mesh.uv_layers:
        uv = np.empty(len(mesh.loops) * 2, dtype=np.float32)
        layer.data.foreach_get('uv', uv)
        h.update(layer.name.encode() + uv.tobytes())
    return h.hexdigest()


def load_object(blend, name):
    with bpy.data.libraries.load(str(Path(blend).resolve()), link=False) as (src, dst):
        if name not in src.objects:
            raise SystemExit(f'object {name!r} not in {blend}')
        dst.objects = [name]
    ob = dst.objects[0]
    if ob.name != name:
        raise SystemExit(f'object {name!r} from {blend} collides with {ob.name!r} in the base')
    bpy.context.scene.collection.objects.link(ob)
    if ob.type != 'MESH':
        raise SystemExit(f'{blend}:{name} is not a mesh')
    if ob.data.users > 1:
        ob.data = ob.data.copy()
    bpy.context.view_layer.update()
    return ob


def write_local(ob, pts):
    inv = np.linalg.inv(np.asarray(ob.matrix_world, dtype=np.float64))
    ob.data.vertices.foreach_set('co', (pts @ inv[:3, :3].T + inv[:3, 3]).astype(np.float32).ravel())
    ob.data.update()


def save_object(ob, path):
    """Write only this object and its data (materials, images by absolute path) under a fake-user collection."""
    col = bpy.data.collections.new('Conformed')
    col.objects.link(ob)
    col.use_fake_user = True
    path.parent.mkdir(parents=True, exist_ok=True)
    bpy.data.libraries.write(str(path), {col}, path_remap='ABSOLUTE', compress=True)
    bpy.data.collections.remove(col)
    mesh = ob.data   # freed so the next source keeps its own object name
    bpy.data.objects.remove(ob)
    if mesh.users == 0:
        bpy.data.meshes.remove(mesh)


def subtree(bones, name):
    b = bones[name]
    return {b.name} | {c.name for c in b.children_recursive}


def donor_fractions(donor, deform, arm_sets):
    """Per donor vertex, the fraction of its deform weight on each side's arm subtree."""
    names = {g.index: g.name for g in donor.vertex_groups}
    out = {s: np.zeros(len(donor.data.vertices)) for s in arm_sets}
    for v in donor.data.vertices:
        tot, part = 0.0, dict.fromkeys(arm_sets, 0.0)
        for g in v.groups:
            n = names.get(g.group)
            if n in deform and g.weight > 0:
                tot += g.weight
                for s, bones in arm_sets.items():
                    if n in bones:
                        part[s] += g.weight
        if tot > 0:
            for s in arm_sets:
                out[s][v.index] = part[s] / tot
    return out


def barycentric(p, a, b, c):
    v0, v1, v2 = b - a, c - a, p - a
    d00, d01, d11 = (v0 * v0).sum(1), (v0 * v1).sum(1), (v1 * v1).sum(1)
    d20, d21 = (v2 * v0).sum(1), (v2 * v1).sum(1)
    den = d00 * d11 - d01 * d01
    den = np.where(np.abs(den) < 1e-20, 1e-20, den)
    w1 = (d11 * d20 - d01 * d21) / den
    w2 = (d00 * d21 - d01 * d20) / den
    w = np.clip(np.stack([1 - w1 - w2, w1, w2], 1), 0, 1)
    return w / np.maximum(w.sum(1, keepdims=True), 1e-12)


def mesh_edges(mesh):
    edges = np.empty(len(mesh.edges) * 2, dtype=np.int64)
    mesh.edges.foreach_get('vertices', edges)
    return edges.reshape(-1, 2)


def mesh_tris(mesh):
    mesh.calc_loop_triangles()
    tris = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int64)
    mesh.loop_triangles.foreach_get('vertices', tris)
    return tris.reshape(-1, 3)


def nearest_on(tree, tris, verts, pts):
    """Nearest surface point of each point: triangle vertex indices, barycentric weights and distance."""
    near = np.empty((len(pts), 3))
    tri_i = np.empty(len(pts), dtype=np.int64)
    dist = np.empty(len(pts))
    for i, p in enumerate(pts):
        loc, _, idx, d = tree.find_nearest(Vector(p))
        near[i], tri_i[i], dist[i] = loc, idx, d
    t = tris[tri_i]
    return t, barycentric(near, verts[t[:, 0]], verts[t[:, 1]], verts[t[:, 2]]), dist


def side_points(pts, rot, stretch):
    """World points through one side's conform: back to the MH arm direction (R^-1), then, with --sleeve-to-wrist,
    the axial stretch about the shoulder along the MH arm axis (points beyond the shoulder plane only)."""
    inv = np.linalg.inv(rot)
    q = pts @ inv[:3, :3].T + inv[:3, 3]
    if stretch is None:
        return q, None
    sh, d, k = stretch
    beyond = (q - sh) @ d > 0
    return q + ((k - 1) * np.where(beyond, (q - sh) @ d, 0.0))[:, None] * d, beyond


def conform(ob, pts, fractions, rot_w, stretch):
    """Move ob by the per-side arm fractions: v' = v + sum_s f_s (T_s v - v). Returns the new world points and the stats."""
    before_digest = digest(ob.data)
    mesh = ob.data
    custom = bool(getattr(mesh, 'has_custom_normals', False))
    if custom:   # world corner normals, moved with the same blend so the shading follows the sleeve
        M3 = np.asarray(ob.matrix_world, dtype=np.float64)[:3, :3]
        cn = np.empty(len(mesh.loops) * 3)
        mesh.corner_normals.foreach_get('vector', cn)
        nw = cn.reshape(-1, 3) @ M3.T
        nw /= np.maximum(np.linalg.norm(nw, axis=1, keepdims=True), 1e-12)
        loop_v = np.empty(len(mesh.loops), dtype=np.int64)
        mesh.loops.foreach_get('vertex_index', loop_v)
        nnew = nw.copy()
    edges = mesh_edges(mesh)
    new = pts.copy()
    arm_total = np.zeros(len(pts))
    for s, f in fractions.items():
        arm_total += f
        q, beyond = side_points(pts, rot_w[s], stretch.get(s))
        new += f[:, None] * (q - pts)
        if custom:
            nr = nw @ np.linalg.inv(rot_w[s])[:3, :3].T
            if beyond is not None:   # normals by the inverse transpose of the stretch I + (k-1) d d^T
                _, d, k = stretch[s]
                nr -= (beyond[loop_v] * (k - 1) / k * (nr @ d))[:, None] * d
                nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-12)
            nnew += f[loop_v][:, None] * (nr - nw)
    write_local(ob, new)
    if custom:
        nl = nnew @ np.linalg.inv(M3).T
        nl /= np.maximum(np.linalg.norm(nl, axis=1, keepdims=True), 1e-12)
        mesh.normals_split_custom_set(nl.astype(np.float32))
    moved = np.linalg.norm(world_points(ob) - pts, axis=1)
    l0 = np.linalg.norm(pts[edges[:, 0]] - pts[edges[:, 1]], axis=1)
    l1 = np.linalg.norm(new[edges[:, 0]] - new[edges[:, 1]], axis=1)
    change = np.abs(l1 - l0)   # absolute change: a weight seam tears; relative strain only on edges >= 1 mm
    strain = np.abs(l1[l0 >= 1e-3] / l0[l0 >= 1e-3] - 1) if (l0 >= 1e-3).any() else np.zeros(1)
    after_digest = digest(mesh)
    outside = moved[arm_total <= 1e-9]
    g = {'object': ob.name, 'vertices': int(len(pts)),
         'arm_weighted_vertices': int((arm_total > 1e-9).sum()),
         'moved_max_m': float(moved.max()), 'moved_mean_m': float(moved.mean()),
         'moved_p50_m': float(np.median(moved)),
         'moved_p95_m': float(np.percentile(moved, 95)), 'moved_over_1cm': int((moved > 0.01).sum()),
         'moved_outside_arm_region_max_m': float(outside.max()) if len(outside) else 0.0,
         'topology_uv_digest': before_digest, 'topology_uv_unchanged': before_digest == after_digest,
         'edge_strain': {'p99': float(np.percentile(strain, 99)), 'max': float(strain.max()),
                         'edges_over_10pct': int((strain > 0.1).sum()),
                         'length_change_p99_m': float(np.percentile(change, 99)),
                         'length_change_max_m': float(change.max()),
                         'edges_changed_over_5mm': int((change > 0.005).sum())},
         'custom_split_normals_rotated': custom}
    return new, g


def main(a):
    out = Path(a.out)
    bpy.ops.wm.open_mainfile(filepath=str(Path(a.base).resolve()), load_ui=False)
    scene = bpy.context.scene
    arm = bpy.data.objects.get(a.armature)
    if arm is None or arm.type != 'ARMATURE':
        raise SystemExit(f'armature {a.armature!r} not found')
    bodies = [o for o in bpy.data.objects if o.type == 'MESH'
              and any(m.type == 'ARMATURE' and m.object == arm for m in o.modifiers)]
    donor = bpy.data.objects.get(a.donor) if a.donor else max(bodies, key=lambda o: len(o.data.vertices), default=None)
    if donor is None or donor not in bodies:
        raise SystemExit('no donor body skinned to the armature')
    pose_dev = max(max((pb.head - pb.bone.head_local).length, (pb.tail - pb.bone.tail_local).length)
                   for pb in arm.pose.bones)
    if pose_dev > POSE_TOLERANCE_M:   # an imported MH keeps float noise (1e-5 m) in its pose; a real pose is refused
        raise SystemExit(f'the base armature is posed ({pose_dev:.5f} m); the MH A-pose must be its rest')
    basis = {s: arm.pose.bones[f'upperarm_{s}'].matrix_basis.copy() for s in a.targets}
    W = np.asarray(arm.matrix_world, dtype=np.float64)
    bones = arm.data.bones
    deform = {b.name for b in bones if b.use_deform}
    arm_sets = {s: subtree(bones, f'upperarm_{s}') & deform for s in a.targets}
    report = {'base': str(Path(a.base).resolve()), 'armature': arm.name, 'donor': donor.name,
              'base_pose_deviation_m': pose_dev, 'sides': {}, 'garments': {}}

    # 1. garment pose: rigid rotation of each arm about its shoulder
    rot_w, stretch = {}, {}
    for s, target in a.targets.items():
        sh_a = bones[f'upperarm_{s}'].head_local.copy()
        wr_a = bones[f'hand_{s}'].head_local.copy()
        tg_a = Matrix(W.tolist()).inverted() @ Vector(target)
        q = (wr_a - sh_a).rotation_difference(tg_a - sh_a)
        R = Matrix.Translation(sh_a) @ q.to_matrix().to_4x4() @ Matrix.Translation(-sh_a)
        pb = arm.pose.bones[f'upperarm_{s}']
        pb.matrix = R @ pb.matrix
        bpy.context.view_layer.update()
        rot_w[s] = W @ np.asarray(R, dtype=np.float64) @ np.linalg.inv(W)
        sh, wr = W[:3, :3] @ np.array(sh_a) + W[:3, 3], W[:3, :3] @ np.array(wr_a) + W[:3, 3]
        k_derived = float(np.linalg.norm(target - sh) / np.linalg.norm(wr - sh))
        report['sides'][s] = {
            'shoulder_m': sh.tolist(), 'mh_wrist_m': wr.tolist(), 'wrist_target_m': target.tolist(),
            'rotation_deg': float(np.degrees(q.angle)), 'rotation_axis_armature': list(q.axis),
            'mh_shoulder_to_wrist_m': float(np.linalg.norm(wr - sh)),
            'target_shoulder_to_wrist_m': float(np.linalg.norm(target - sh)),
            'arm_length_ratio_derived': k_derived, 'arm_length_ratio_used': a.ratios.get(s, k_derived)}
        if a.sleeve_to_wrist:   # the cuff (target) lands on the delivered wrist: stretch along the MH arm axis
            k = report['sides'][s]['arm_length_ratio_used'] / k_derived
            stretch[s] = (sh, (wr - sh) / np.linalg.norm(wr - sh), k)
            report['sides'][s]['sleeve_stretch'] = k

    # 2. donor in the garment pose: surface and arm fractions
    dg = bpy.context.evaluated_depsgraph_get()
    ev = donor.evaluated_get(dg)
    me = ev.to_mesh()
    if len(me.vertices) != len(donor.data.vertices):
        raise SystemExit('donor evaluation changed its vertex count')
    dpts = world_points(ev, me)
    me.calc_loop_triangles()
    tris = np.empty(len(me.loop_triangles) * 3, dtype=np.int64)
    me.loop_triangles.foreach_get('vertices', tris)
    tris = tris.reshape(-1, 3)
    ev.to_mesh_clear()
    frac = donor_fractions(donor, deform, arm_sets)
    tree = BVHTree.FromPolygons([Vector(p) for p in dpts], tris.tolist(), all_triangles=True)
    for s in a.targets:   # back to the MH rest
        arm.pose.bones[f'upperarm_{s}'].matrix_basis = basis[s]
    bpy.context.view_layer.update()

    # 3. conform each garment
    failures = []
    fields = {}
    dist_stats = lambda d: {'p50': float(np.median(d)), 'p95': float(np.percentile(d, 95)), 'max': float(d.max())}
    for label, blend, name in a.garment:
        ob = load_object(blend, name)
        if ob.data.shape_keys:
            raise SystemExit(f'{label}: shape keys are not supported')
        pts = world_points(ob)
        t, bary, dist = nearest_on(tree, tris, dpts, pts)
        edges = mesh_edges(ob.data)
        n = len(pts)
        degree = np.bincount(edges.ravel(), minlength=n) + 1.0
        fractions = {}
        for s in a.targets:
            f = (frac[s][t] * bary).sum(1)
            # neighbouring vertices can take donor points far apart (folds, layers away from the body): the
            # fraction field is smoothed over the garment's own edges so the blend cannot tear an edge
            for _ in range(a.smooth_iterations):
                f = (f + np.bincount(edges[:, 0], f[edges[:, 1]], n) + np.bincount(edges[:, 1], f[edges[:, 0]], n)) / degree
            fractions[s] = f
        if any(tl == label for tl, *_ in a.transfer):   # kept to carry this exact field to other meshes (lows)
            fields[label] = (pts, mesh_tris(ob.data), fractions)
        new, g = conform(ob, pts, fractions, rot_w, stretch)
        g.update({'source': str(Path(blend).resolve()), 'object': name, 'nearest_distance_m': dist_stats(dist),
                  'smooth_iterations': a.smooth_iterations,
                  'displacement': f'garments/{label}.displacement.npy', 'blend': f'garments/{label}.blend'})
        if not g['topology_uv_unchanged'] or g['moved_outside_arm_region_max_m'] > 1e-6:
            failures.append(label)
        (out / 'garments').mkdir(parents=True, exist_ok=True)
        np.save(out / 'garments' / f'{label}.displacement.npy', (new - pts).astype(np.float32))
        if label in fields:
            fields[label] += (new - pts,)
        scene.collection.objects.unlink(ob)
        save_object(ob, out / 'garments' / f'{label}.blend')
        report['garments'][label] = g
        print('CONFORMED', label, json.dumps({k: g[k] for k in ('vertices', 'moved_max_m', 'moved_over_1cm',
                                                                 'edge_strain')}), flush=True)

    # 3b. the same field on another mesh of the same garment (a low): each vertex takes the smoothed arm fractions
    # from the nearest point of the garment's source surface, then the same per-side transforms
    for label, out_label, blend, name in a.transfer:
        hpts, htris, hfrac, hdisp = fields[label]
        htree = BVHTree.FromPolygons([Vector(p) for p in hpts], htris.tolist(), all_triangles=True)
        ob = load_object(blend, name)
        if ob.data.shape_keys:
            raise SystemExit(f'{out_label}: shape keys are not supported')
        pts = world_points(ob)
        t, bary, dist = nearest_on(htree, htris, hpts, pts)
        del htree
        new, g = conform(ob, pts, {s: (f[t] * bary).sum(1) for s, f in hfrac.items()}, rot_w, stretch)
        dev = np.linalg.norm((new - pts) - (hdisp[t] * bary[:, :, None]).sum(1), axis=1)
        g.update({'source': str(Path(blend).resolve()), 'object': name, 'field_from': label,
                  'nearest_distance_to_field_source_m': dist_stats(dist),
                  'displacement_deviation_from_field_source_m': dist_stats(dev),
                  'displacement': f'garments/{out_label}.displacement.npy', 'blend': f'garments/{out_label}.blend'})
        if not g['topology_uv_unchanged'] or g['moved_outside_arm_region_max_m'] > 1e-6:
            failures.append(out_label)
        np.save(out / 'garments' / f'{out_label}.displacement.npy', (new - pts).astype(np.float32))
        scene.collection.objects.unlink(ob)
        save_object(ob, out / 'garments' / f'{out_label}.blend')
        report['garments'][out_label] = g
        print('TRANSFERRED', out_label, json.dumps({k: g[k] for k in ('vertices', 'moved_max_m', 'edge_strain',
                                                                       'displacement_deviation_from_field_source_m')}),
              flush=True)

    # 5. rigid hands to the proportioned wrists
    deltas = {}
    for s, side in report['sides'].items():
        sh, wr = np.array(side['shoulder_m']), np.array(side['mh_wrist_m'])
        deltas[s] = (side['arm_length_ratio_used'] - 1) * (wr - sh)
    if a.rigid_hands:
        label, blend, name = a.rigid_hands
        ob = load_object(blend, name)
        before_digest = digest(ob.data)
        pts = world_points(ob)
        sides = list(deltas)
        wrists = np.array([report['sides'][s]['mh_wrist_m'] for s in sides])
        nearest = np.argmin(np.linalg.norm(pts[:, None, :] - wrists[None], axis=2), axis=1)
        new = pts + np.array([deltas[s] for s in sides])[nearest]
        write_local(ob, new)
        moved = np.linalg.norm(world_points(ob) - pts, axis=1)
        h = {'source': str(Path(blend).resolve()), 'object': name, 'vertices': int(len(pts)),
             'translation_m': {s: deltas[s].tolist() for s in sides},
             'vertices_per_side': {s: int((nearest == i).sum()) for i, s in enumerate(sides)},
             'moved_max_m': float(moved.max()), 'topology_uv_unchanged': digest(ob.data) == before_digest,
             'blend': f'garments/{label}.blend'}
        if not h['topology_uv_unchanged']:
            failures.append(label)
        scene.collection.objects.unlink(ob)
        save_object(ob, out / 'garments' / f'{label}.blend')
        report['rigid_hands'] = {label: h}

    # 4. proportioned skeleton: uniform scale of each arm about its shoulder, hand subtree translated
    chains = {s: (subtree(bones, f'hand_{s}'), subtree(bones, f'upperarm_{s}')) for s in report['sides']}
    # the skinned MH meshes (the hidden weight donor) follow through their own skin: every arm bone is translated,
    # never rotated, to its proportioned head; the evaluated shape becomes their rest geometry in the output
    offsets = {}
    for s, side in report['sides'].items():
        k = side['arm_length_ratio_used']
        sh, wrist = bones[f'upperarm_{s}'].head_local, bones[f'hand_{s}'].head_local
        hand, upper = chains[s]
        for n in upper:
            offsets[n] = (wrist - sh) * (k - 1) if n in hand else (bones[n].head_local - sh) * (k - 1)
    # linear blend of pure translations (a pose cannot translate connected bones): v' = v + sum w_b o_b / sum w_b
    world_off = {n: W[:3, :3] @ np.array(o) for n, o in offsets.items()}
    body_rest = {}
    for b in bodies:
        names = {g.index: g.name for g in b.vertex_groups}
        pts = world_points(b)
        for v in b.data.vertices:
            tot, acc = 0.0, np.zeros(3)
            for g in v.groups:
                n = names.get(g.group)
                if n in deform and g.weight > 0:
                    tot += g.weight
                    if n in world_off:
                        acc += g.weight * world_off[n]
            if tot > 0:
                pts[v.index] += acc / tot
        body_rest[b.name] = pts
    for pb in arm.pose.bones:   # the proportioned rest is the delivered pose; the import's float noise is cleared
        pb.matrix_basis = Matrix.Identity(4)
    bpy.context.view_layer.update()
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    skel = {}
    for s, side in report['sides'].items():
        k = side['arm_length_ratio_used']
        sh = eb[f'upperarm_{s}'].head.copy()
        wrist = eb[f'hand_{s}'].head.copy()
        d = (k - 1) * (wrist - sh)
        hand, upper = chains[s]
        armset = upper - hand
        old = {n: (eb[n].head.copy(), eb[n].tail.copy(), eb[n].roll) for n in armset | hand}
        for n, (hd, tl, roll) in old.items():
            if n in hand:
                eb[n].head, eb[n].tail = hd + d, tl + d
            else:
                eb[n].head, eb[n].tail = sh + k * (hd - sh), sh + k * (tl - sh)
        for n, (hd, tl, roll) in old.items():
            eb[n].roll = roll
        dots = [(eb[n].tail - eb[n].head).normalized().dot((tl - hd).normalized()) for n, (hd, tl, _) in old.items()]
        lens = {n: [(tl - hd).length, (eb[n].tail - eb[n].head).length] for n, (hd, tl, _) in old.items()
                if n in (f'upperarm_{s}', f'lowerarm_{s}', f'hand_{s}')}
        skel[s] = {'ratio': k, 'bones_scaled': len(armset), 'bones_translated': len(hand),
                   'min_direction_dot': float(min(dots)), 'lengths_m_before_after': lens,
                   'hand_head_m': list(Matrix(W.tolist()) @ eb[f'hand_{s}'].head)}
        if min(dots) < 1 - 1e-6:
            failures.append(f'skeleton_{s}')
    bpy.ops.object.mode_set(mode='OBJECT')
    body_moved = {}
    for b in bodies:
        before = world_points(b)
        write_local(b, body_rest[b.name])
        body_moved[b.name] = float(np.linalg.norm(body_rest[b.name] - before, axis=1).max())
    for o in list(bpy.data.objects):
        if o != arm and o not in bodies:
            bpy.data.objects.remove(o)
    bpy.data.orphans_purge(do_recursive=True)
    (out / 'skeleton').mkdir(parents=True, exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str((out / 'skeleton' / 'MH_Proportioned.blend').resolve()), compress=True)
    report['skeleton'] = {'blend': 'skeleton/MH_Proportioned.blend', 'sides': skel,
                          'skinned_meshes_rest_moved_max_m': body_moved}
    report['failures'] = failures
    report['status'] = 'fail' if failures else 'pass'
    (out / 'conform-report.json').write_text(json.dumps(report, indent=1))
    print('STATUS', report['status'], failures, flush=True)
    return 1 if failures else 0


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    try:
        args = parse(argv)
    except SystemExit as e:
        sys.exit(2 if e.code else 0)
    try:
        code = main(args)
    except SystemExit as e:
        print('ERROR', e, flush=True)
        code = 2
    sys.stdout.flush()
    sys.exit(code)
