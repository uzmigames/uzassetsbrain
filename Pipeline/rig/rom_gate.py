"""Measure an exported-triangle mesh under linear-blend skeletal ROM poses.

Run in a private Blender process (does not save or modify the input blend)::

    blender -b --factory-startup --python rom_gate.py -- --blend INPUT.blend
        --armature Armature --mesh Body --pose-set poses.json --out-dir Review

The pose JSON supplies ``poses`` (id, rotations in XYZ degrees or quaternions,
optional translations, volume_bands, section_bands, armpit_sides), optional
``max_influences`` (default 4; the humanoid recipe's set declares 8), ``bands``
(id, centre, axis, half_length, radius, optional box_m), and fixed ``views``
(id, location, target, ortho_scale). Distances are metres in the contract.
Geometry must already be triangulated. Shape keys, non-armature modifiers,
constraints and nonidentity mesh/armature transforms are rejected.

Volume uses the SAME neutral material triangle patch in every pose, with
oppositely oriented centroid-fan caps on its boundary loops. Cross-sections
track neutral plane/triangle intersection points barycentrically and report
their oriented projected area. This avoids a moving spatial ROI measuring
different tissue. Nonplanar contour area is a projected material-section
measurement, not a minimum over all possible posed Euclidean cutting planes.

Triangle inversion compares the deformed normal with the neutral normal rotated
by the normalized blend of influencing bone rotations. A rigid 180-degree turn
therefore does not count as inversion. Armpit collapse is inward displacement
from dual-quaternion skinning of the same rest vertices and weights; it diagnoses
linear-blend collapse, not anatomical correctness of joint placement.

Crossings already present in the neutral pose (the same face pair, same mesh) are
the rest mesh's own construction, judged by the A0 preservation gate: each pose is
judged on the pairs it adds, and the inherited count is reported.

BVH overlap is broad phase only. The shared float triangle predicate filters
candidates, then intersection_exact.confirm_crossing confirms noncoplanar
crossings with rational arithmetic. Coplanar positive-area overlaps remain
failures; the rational helper does not certify those. Intersection depth is a
triangle-pair minimum separating translation, a lower bound on the rigid
translation needed to resolve every mesh crossing, NOT a global upper bound.
If intersections exist but sampled visibility/depth do not fail, that limit is
pending. No intersections, or a measured violation, gives a definitive result.

No numerical result grants artistic approval. Every fixed-view render must be
inspected independently. Missing/invalid band evidence is pending, never pass.

CATALOG_JSON_BEGIN
{
  "schema": 2,
  "id": "rig-rom-gate",
  "stages": ["rig"],
  "status": "candidate",
  "runtime": "Blender 5.2 Python; bundled numpy; private background process",
  "inputs": {"blend": "read-only triangulated rig", "armature": "object name", "mesh": "object name", "pose_set": "JSON: explicit rotations, material bands, armpit vertex groups and fixed cameras"},
  "outputs": {"rom-report.json": "all poses, band measures, weight hygiene and limit verdicts", "poses": "per-pose JSON, deformed NPZ, fixed-view clay PNGs"},
  "effects": {"files": "writes only out-dir; never saves source blend", "shared_app": false},
  "usage": "blender -b --factory-startup --python Pipeline/rig/rom_gate.py -- --blend IN.blend --armature Armature --mesh Body --pose-set POSES.json --out-dir OUT",
  "archetypes": ["humanoid"],
  "limits": ["Material-band caps and projected material sections require closed, simple contour boundaries", "Inversion is measured in a blended rotation frame", "Armpit reference is dual-quaternion skinning, not a second artist-authored anatomy", "Maximum triangle-pair penetration is a lower bound, not a mesh-wide upper bound", "Visual acceptance and retargeted motion remain separate"]
}
CATALOG_JSON_END
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

sys.dont_write_bytecode = True
QA = Path(__file__).resolve().parents[1] / 'qa'
sys.path.insert(0, str(QA))
from intersection_exact import confirm_crossing
from preservation_core import triangle_intersection


LIMITS = dict(volume_loss_percent=10.0, section_ratio=0.8,
              inverted_triangles=0, degenerate_triangles=0,
              intersection_depth_mm=2.0, visible_intersection_pairs=0,
              armpit_collapse_mm=3.0, edge_stretch=2.0,
              sum_error=1e-4, influences=4)


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf8')


def normalize(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-30)


def qmul(a, b):
    aw, av, bw, bv = a[..., :1], a[..., 1:], b[..., :1], b[..., 1:]
    return np.concatenate((aw*bw-(av*bv).sum(-1, keepdims=True),
                           aw*bv+bw*av+np.cross(av, bv)), axis=-1)


def qrotate(q, p):
    return p + 2*np.cross(q[..., 1:], np.cross(q[..., 1:], p)+q[..., :1]*p)


def dual_quaternion_reference(vertices, normals, weights, quaternions, translations):
    """Same weighted rigid transforms, with a unit dual quaternion per vertex."""
    anchor = quaternions[weights.argmax(1)]
    signs = np.where(anchor @ quaternions.T < 0, -1.0, 1.0)
    signed = weights*signs
    real = signed @ quaternions
    dual_bones = .5*qmul(np.column_stack((np.zeros(len(translations)), translations)), quaternions)
    dual = signed @ dual_bones
    length = np.linalg.norm(real, axis=1, keepdims=True)
    real /= np.maximum(length, 1e-30)
    dual /= np.maximum(length, 1e-30)
    dual -= real*(real*dual).sum(1, keepdims=True)
    conjugate = real*np.array([1, -1, -1, -1])
    translation = 2*qmul(dual, conjugate)[:, 1:]
    return qrotate(real, vertices)+translation, qrotate(real, normals), real


def boundary_loops(triangles):
    """Directed boundaries of an oriented face patch; rejects branched caps."""
    edges = defaultdict(list)
    for a, b, c in triangles:
        for u, v in ((a, b), (b, c), (c, a)):
            edges[tuple(sorted((int(u), int(v))))].append((int(u), int(v)))
    if any(len(e) > 2 for e in edges.values()):
        raise ValueError('nonmanifold material patch')
    boundary = [e[0] for e in edges.values() if len(e) == 1]
    successors, incoming = {}, defaultdict(int)
    for u, v in boundary:
        if u in successors:
            raise ValueError('branched material boundary')
        successors[u] = v
        incoming[v] += 1
    if set(successors) != set(incoming) or any(c != 1 for c in incoming.values()):
        raise ValueError('open or branched material boundary')
    remaining, loops = set(successors), []
    while remaining:
        start = min(remaining)
        loop, u = [], start
        while u in remaining:
            loop.append(u)
            remaining.remove(u)
            u = successors[u]
        if u != start or len(loop) < 3:
            raise ValueError('invalid material boundary cycle')
        loops.append(np.array(loop, dtype=np.int32))
    return loops


def capped_volume(vertices, triangles, loops=None):
    """Signed volume in m3, with caps opposing each patch boundary orientation."""
    loops = boundary_loops(triangles) if loops is None else loops
    used = np.unique(triangles)
    origin = vertices[used].mean(0)
    p = vertices[triangles]-origin
    volume = np.einsum('ij,ij->i', p[:, 0], np.cross(p[:, 1], p[:, 2])).sum()/6
    for loop in loops:
        q = vertices[loop]-origin
        centre = q.mean(0)
        volume += np.einsum('ij,ij->i', np.roll(q, -1, axis=0), np.cross(q, centre)).sum()/6
    return float(volume)


def material_sections(vertices, triangles, centre, axis, offsets):
    """Store exact linear edge interpolation and direction for neutral contours."""
    axis = normalize(np.asarray(axis, float))
    p = vertices[triangles]
    normal = np.cross(p[:, 1]-p[:, 0], p[:, 2]-p[:, 0])
    sections = []
    for offset in offsets:
        d = (p-np.asarray(centre)) @ axis-offset
        candidates = np.flatnonzero((d.min(1) < 0) & (d.max(1) > 0))
        ends, fractions = [], []
        for fi in candidates:
            pairs, frac = [], []
            for i, j in ((0, 1), (1, 2), (2, 0)):
                if d[fi, i]*d[fi, j] < 0:
                    pairs.append([int(triangles[fi, i]), int(triangles[fi, j])])
                    frac.append(float(d[fi, i]/(d[fi, i]-d[fi, j])))
            if len(pairs) != 2:
                continue
            q = [(1-f)*vertices[a]+f*vertices[b] for (a, b), f in zip(pairs, frac)]
            if np.dot(q[1]-q[0], np.cross(axis, normal[fi])) < 0:
                pairs.reverse()
                frac.reverse()
            ends.append(pairs)
            fractions.append(frac)
        sections.append(dict(offset=float(offset), edges=np.asarray(ends, dtype=np.int32).reshape(-1, 2, 2),
                             fractions=np.asarray(fractions).reshape(-1, 2)))
    return sections


def section_area(vertices, section):
    e, f = section['edges'], section['fractions']
    if len(e) < 3:
        return None
    p = vertices[e[:, :, 0]]*(1-f[..., None])+vertices[e[:, :, 1]]*f[..., None]
    # A closed contour has zero sum of directed edges, even after skinning.
    closure = np.linalg.norm((p[:, 1]-p[:, 0]).sum(0))
    if closure > 1e-5:
        return None
    p -= p.reshape(-1, 3).mean(0)
    return float(np.linalg.norm(np.cross(p[:, 0], p[:, 1]).sum(0))/2)


def prepare_band(vertices, triangles, band):
    centre, axis = np.asarray(band['centre']), normalize(np.asarray(band['axis']))
    p = vertices[triangles].mean(1)-centre
    along = p @ axis
    radial = np.linalg.norm(p-along[:, None]*axis, axis=1)
    mask = (abs(along) < band['half_length']) & (radial < band['radius'])
    if 'box_m' in band:
        box = np.array(band['box_m'])
        mask &= ((p+centre >= box[0]) & (p+centre <= box[1])).all(1)
    initial_count = int(mask.sum())
    if band.get('repair_boundary', False):
        # A centroid-cut ROI can touch itself at one vertex. Complete that local
        # face fan in the measurement patch only; never alter the source mesh.
        for _ in range(6):
            patch = triangles[mask]
            edges = np.sort(np.vstack([patch[:, [0, 1]], patch[:, [1, 2]], patch[:, [2, 0]]]), axis=1)
            unique, counts = np.unique(edges, axis=0, return_counts=True)
            boundary = unique[counts == 1]
            verts, degree = np.unique(boundary, return_counts=True)
            bad = verts[degree != 2]
            if not len(bad):
                break
            mask |= np.isin(triangles, bad).any(1)
    ids = np.flatnonzero(mask)
    faces = triangles[ids]
    if not len(faces):
        raise ValueError('empty material band')
    loops = boundary_loops(faces)
    volume = capped_volume(vertices, faces, loops)
    if volume <= 1e-12:
        raise ValueError('nonpositive neutral material volume')
    # Avoid caps: sections span the central half of the declared band.
    sections = material_sections(vertices, faces, centre, axis,
                                 np.linspace(-.45, .45, 9)*band['half_length'])
    areas = [section_area(vertices, section) for section in sections]
    return dict(id=band['id'], face_ids=ids, triangles=faces, loops=loops,
                neutral_volume=volume, sections=sections, neutral_areas=areas,
                measurement_patch_fan_completion_faces=len(faces)-initial_count)


def measure_band(vertices, band):
    volume = capped_volume(vertices, band['triangles'], band['loops'])
    area = [section_area(vertices, s) for s in band['sections']]
    ratios = [a/n if a is not None and n is not None and n > 1e-12 else None
              for a, n in zip(area, band['neutral_areas'])]
    valid = [r for r in ratios if r is not None]
    return dict(neutral_volume_mm3=band['neutral_volume']*1e9, volume_mm3=volume*1e9,
                volume_loss_percent=100*(1-volume/band['neutral_volume']),
                boundary_loops=len(band['loops']), triangles=len(band['triangles']),
                measurement_patch_fan_completion_faces=band.get('measurement_patch_fan_completion_faces', 0),
                section_ratios=ratios, section_ratio_min=min(valid) if valid else None,
                all_sections_valid=len(valid) == len(ratios),
                neutral_section_areas_mm2=[a*1e6 if a is not None else None for a in band['neutral_areas']],
                section_areas_mm2=[a*1e6 if a is not None else None for a in area])


def edge_measure(neutral, posed, triangles):
    edges = np.unique(np.sort(np.vstack([triangles[:, [0, 1]], triangles[:, [1, 2]],
                                        triangles[:, [2, 0]]]), axis=1), axis=0)
    a = np.linalg.norm(neutral[edges[:, 1]]-neutral[edges[:, 0]], axis=1)
    b = np.linalg.norm(posed[edges[:, 1]]-posed[edges[:, 0]], axis=1)
    ratios = b/np.maximum(a, 1e-30)
    bad = np.flatnonzero(ratios > LIMITS['edge_stretch']+1e-6)
    worst = int(ratios.argmax())
    return dict(max=float(ratios[worst]), p95=float(np.percentile(ratios, 95)),
                over_limit_edges=len(bad), zero_neutral_edges=int((a <= 1e-12).sum()),
                worst_edge=edges[worst].tolist(), worst_neutral_midpoint_m=neutral[edges[worst]].mean(0).tolist(),
                over_limit_vertex_pairs=edges[bad].tolist())


def triangle_pair_depth(a, b):
    """Minimum translation separating two intersecting noncoplanar triangles.

    Separating axes are both face normals and all nine edge cross products.
    Units match the input. This is a local convex-pair penetration depth.
    """
    ea, eb = np.roll(a, -1, axis=0)-a, np.roll(b, -1, axis=0)-b
    axes = np.vstack([np.cross(ea[0], ea[1]), np.cross(eb[0], eb[1]),
                      np.cross(ea[:, None, :], eb[None, :, :]).reshape(-1, 3)])
    axes = axes[np.linalg.norm(axes, axis=1) > 1e-12]
    axes = normalize(axes)
    pa, pb = a @ axes.T, b @ axes.T
    depths = np.minimum(pa.max(0)-pb.min(0), pb.max(0)-pa.min(0))
    return float(max(0, depths.min()))


def exact_self_intersections(vertices, triangles, candidates=None):
    """Exact noncoplanar narrow phase after inclusive broad phase and float filter."""
    xyz = vertices[triangles]*1000
    if candidates is None:
        from preservation_core import aabb_candidates
        candidates = aabb_candidates(vertices*1000, triangles, 1e-6)
    findings, disagreements = [], []
    for i, j in candidates:
        if i >= j or np.intersect1d(triangles[i], triangles[j]).size:
            continue
        hit = triangle_intersection(xyz[i], xyz[j], epsilon_mm=1e-6)
        if not hit:
            continue
        if hit['kind'] == 'coplanar_overlap':
            if hit.get('area_mm2', 0) > 1e-10:
                findings.append(dict(faces=[int(i), int(j)], **hit, exact=None))
            continue
        exact = confirm_crossing(xyz[i], xyz[j])
        if not exact['confirmed']:
            if hit.get('length_mm', 0) > 1e-6:
                disagreements.append(dict(faces=[int(i), int(j)], float=hit, exact=exact))
            continue
        findings.append(dict(faces=[int(i), int(j)], **hit, exact=exact,
                             triangle_pair_penetration_depth_mm=triangle_pair_depth(xyz[i], xyz[j])))
    return dict(pairs=findings, pair_count=len(findings), exact_disagreements=disagreements,
                depth_lower_bound_mm=max((f.get('triangle_pair_penetration_depth_mm', 0) for f in findings), default=0))


def pose_limits(ref):
    """The limits of one pose: the reference's value of each measure, decision 04's where the
    reference has none."""
    base = dict(inverted_triangles=LIMITS['inverted_triangles'], degenerate_triangles=LIMITS['degenerate_triangles'],
                edge_stretch_max=LIMITS['edge_stretch'], volume_loss_percent=LIMITS['volume_loss_percent'],
                section_ratio_min=LIMITS['section_ratio'], armpit_collapse_mm=LIMITS['armpit_collapse_mm'],
                visible_intersection_pairs=LIMITS['visible_intersection_pairs'], intersection_depth_mm=LIMITS['intersection_depth_mm'])
    used = {k: ref[k] for k in base if k in ref}
    return dict(base, **used, from_reference=sorted(used))


def weight_hygiene(weights, names, forbidden=None, influence_limit=LIMITS['influences']):
    sums = weights.sum(1)
    nonzero = weights > 1e-8
    result = dict(vertices=len(weights), unweighted_vertices=int((sums <= 1e-8).sum()),
                  negative_values=int((weights < 0).sum()), nonfinite_values=int((~np.isfinite(weights)).sum()),
                  sum_error_max=float(abs(sums-1).max()),
                  sum_error_over_limit_vertices=int((abs(sums-1) > LIMITS['sum_error']).sum()),
                  max_influences=int(nonzero.sum(1).max()), influence_limit=int(influence_limit),
                  over_influence_limit_vertices=int((nonzero.sum(1) > influence_limit).sum()))
    if forbidden is None:
        result.update(cross_digit_vertices=None, opposite_limb_vertices=None, anatomical_status='pending_no_region_contract')
    else:
        for key, mask in forbidden.items():
            result[key+'_vertices'] = int((nonzero & mask).any(1).sum())
        result['anatomical_status'] = 'measured_from_explicit_vertex_region_groups'
    return result


def evaluated_arrays(ob):
    import bpy
    evaluated = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    mesh = evaluated.to_mesh()
    v = np.empty((len(mesh.vertices), 3), dtype=np.float64)
    mesh.vertices.foreach_get('co', v.ravel())
    evaluated.to_mesh_clear()
    return v


def main(argv=None):
    import bpy
    from mathutils import Matrix, Quaternion, Vector
    from mathutils.bvhtree import BVHTree
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('blend', 'armature', 'mesh', 'pose-set', 'out-dir'):
        parser.add_argument('--'+name, required=True)
    parser.add_argument('--no-render', action='store_true', help='Measurements only; visual gate remains pending')
    parser.add_argument('--gpu', action='store_true', help='Render the fixed views on the GPU (same preset)')
    parser.add_argument('--reference', help='Reference limits (rom_reference.py): per pose, a measure '
                                            'passes when not worse than the reference; decision 04 where it has no value')
    args = parser.parse_args(argv)
    out = Path(args.out_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    source = Path(args.blend).resolve()
    source_hash = hashlib.sha256(source.read_bytes()).hexdigest()
    spec = json.loads(Path(args.pose_set).read_text(encoding='utf8'))
    reference = json.loads(Path(args.reference).read_text(encoding='utf8')) if args.reference else {}
    bpy.ops.wm.open_mainfile(filepath=str(source))
    bpy.context.preferences.filepaths.save_version = 0
    arm, ob = bpy.data.objects[args.armature], bpy.data.objects[args.mesh]
    for obj in (arm, ob):
        if not np.allclose(np.array(obj.matrix_world), np.eye(4), atol=1e-6):
            raise ValueError(obj.name+': nonidentity world transform')
    if any(len(p.vertices) != 3 for p in ob.data.polygons):
        raise ValueError('Triangulate the saved low before ROM; pose-dependent triangulation is forbidden')
    if ob.data.shape_keys or any(m.type != 'ARMATURE' for m in ob.modifiers):
        raise ValueError('Unsupported mesh modifier or shape key')
    mods = [m for m in ob.modifiers if m.type == 'ARMATURE']
    if len(mods) != 1 or mods[0].object != arm:
        raise ValueError('Exactly one armature modifier on the requested armature is required')
    if any(b.constraints for b in arm.pose.bones):
        raise ValueError('Bake control constraints to an export skeleton before ROM')
    mods[0].use_deform_preserve_volume = False
    mods[0].use_vertex_groups = True
    mods[0].use_bone_envelopes = False
    arm.animation_data_clear()
    for pb in arm.pose.bones:
        pb.matrix_basis = Matrix.Identity(4)
    arm.data.pose_position = 'POSE'
    bpy.context.view_layer.update()
    neutral = evaluated_arrays(ob)
    tri = np.array([p.vertices[:] for p in ob.data.polygons], dtype=np.int32)
    names = [b.name for b in arm.data.bones if b.use_deform]
    name_index = {n: i for i, n in enumerate(names)}
    weights = np.zeros((len(neutral), len(names)))
    group_names = {g.index: g.name for g in ob.vertex_groups}
    region_groups = {}
    for vertex in ob.data.vertices:
        for g in vertex.groups:
            name = group_names[g.group]
            if name in name_index:
                weights[vertex.index, name_index[name]] = g.weight
            elif name.startswith('ROM_') and g.weight > .5:
                region_groups.setdefault(name, []).append(vertex.index)
    forbidden = {'cross_digit': np.zeros(weights.shape, bool), 'opposite_limb': np.zeros(weights.shape, bool)}
    region_contract = spec.get('weight_regions', [])
    for rule in region_contract:
        ids = region_groups.get(rule['group'], [])
        disallowed = [name_index[n] for n in names if n in rule['forbidden_bones']]
        if not ids:
            raise ValueError('Missing anatomical weight region: '+rule['group'])
        forbidden[rule['kind']][np.ix_(ids, disallowed)] = True
    hygiene = weight_hygiene(weights, names, forbidden if region_contract else None, spec.get('max_influences', LIMITS['influences']))
    raw_normals = np.cross(neutral[tri[:, 1]]-neutral[tri[:, 0]], neutral[tri[:, 2]]-neutral[tri[:, 0]])
    vertex_normals = np.zeros_like(neutral)
    for k in range(3):
        np.add.at(vertex_normals, tri[:, k], raw_normals)
    vertex_normals = normalize(vertex_normals)
    bands, band_errors = {}, {}
    for band in spec.get('bands', []):
        try:
            bands[band['id']] = prepare_band(neutral, tri, band)
        except ValueError as exc:
            band_errors[band['id']] = str(exc)
    rest_tree = BVHTree.FromPolygons(neutral.tolist(), tri.tolist(), all_triangles=True, epsilon=1e-9)
    rest_crossings = exact_self_intersections(neutral, tri, rest_tree.overlap(rest_tree))
    neutral_pairs = {tuple(sorted(f['faces'])) for f in rest_crossings['pairs']}
    report = dict(schema='rom-gate/1', source_blend=str(source), source_sha256=source_hash,
                  neutral_intersections=dict(pair_count=len(neutral_pairs),
                                             definition='crossings of the rest mesh, judged by the A0 gate; poses are judged on the pairs they add'),
                  pose_set=spec, limits=LIMITS, blender=bpy.app.version_string,
                  tool_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                  triangles=len(tri), vertices=len(neutral), weights=hygiene,
                  linear_blend_skinning=True, band_errors=band_errors, poses=[],
                  artistic_acceptance='pending_inspection', retargeted_walk='not_run')
    # Independent fixed cameras; same framing for every pose and candidate.
    camera = bpy.data.objects.new('ROM_Camera', bpy.data.cameras.new('ROM_Camera'))
    bpy.context.scene.collection.objects.link(camera)
    camera.data.type = 'ORTHO'
    camera.data.clip_start, camera.data.clip_end = .001, 100
    bpy.context.scene.camera = camera
    for other in bpy.context.scene.objects:
        other.hide_render = other not in (ob, camera, arm)
    if not args.no_render:
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'render'))
        import blender_render_standard as standard
        report['render_standard'] = standard.apply(str(Path(__file__).resolve().parents[1]/'render/Render-Comparison-Standard.json'), preset='ref_match')
        report['render_device'] = standard.use_gpu(bpy.context.scene) if args.gpu else 'CPU'
    views = spec['views']
    for pose in spec['poses']:
        started = time.monotonic()
        for pb in arm.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
            pb.rotation_mode = 'QUATERNION'
        for name, degrees in pose.get('rotations', {}).items():
            pb = arm.pose.bones[name]
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = np.radians(degrees)
        for name, quat in pose.get('quaternions', {}).items():
            pb = arm.pose.bones[name]
            pb.rotation_mode = 'QUATERNION'
            pb.rotation_quaternion = Quaternion(quat)
        for name, pos in pose.get('translations', {}).items():
            arm.pose.bones[name].location = pos
        bpy.context.view_layer.update()
        posed = evaluated_arrays(ob)
        if len(posed) != len(neutral):
            raise ValueError('Vertex correspondence changed during pose')
        transforms = [arm.pose.bones[n].matrix @ arm.data.bones[n].matrix_local.inverted() for n in names]
        quats = np.array([m.to_quaternion()[:] for m in transforms])
        translations = np.array([m.translation[:] for m in transforms])
        dqs, expected_normal, blended_q = dual_quaternion_reference(neutral, vertex_normals, weights, quats, translations)
        corner_q = blended_q[tri]
        corner_q *= np.where((corner_q*corner_q[:, :1]).sum(2, keepdims=True) < 0, -1, 1)
        face_q = normalize(corner_q.sum(1))
        expected_face_normal = qrotate(face_q, normalize(raw_normals))
        pn = np.cross(posed[tri[:, 1]]-posed[tri[:, 0]], posed[tri[:, 2]]-posed[tri[:, 0]])
        area = np.linalg.norm(pn, axis=1)/2
        inverted = np.flatnonzero(np.einsum('ij,ij->i', pn, expected_face_normal) < -1e-14)
        degenerate = np.flatnonzero(area <= 1e-12)
        bm = {name: measure_band(posed, b) for name, b in bands.items()}
        tree = BVHTree.FromPolygons(posed.tolist(), tri.tolist(), all_triangles=True, epsilon=1e-9)
        overlap = tree.overlap(tree)
        intersections = exact_self_intersections(posed, tri, overlap)
        added = [f for f in intersections['pairs'] if tuple(sorted(f['faces'])) not in neutral_pairs]
        intersections['neutral_pairs_excluded'] = len(intersections['pairs']) - len(added)
        intersections['pairs'], intersections['pair_count'] = added, len(added)
        intersections['depth_lower_bound_mm'] = max((f.get('triangle_pair_penetration_depth_mm', 0) for f in added), default=0)
        visible = []
        for finding in intersections['pairs']:
            segment = finding.get('segment_mm')
            if segment is None:
                points = posed[tri[finding['faces']]].mean(1)
            else:
                endpoints = np.asarray(segment)/1000
                points = np.linspace(endpoints[0], endpoints[1], 9)
            seen = []
            for view in views:
                toward_camera = normalize(np.asarray(view['location'])-np.asarray(view['target']))
                for p in points:
                    origin = p+toward_camera*10
                    hit, _, _, distance = tree.ray_cast(origin, -toward_camera, 10.01)
                    if hit is not None and abs(distance-10) <= .0005:
                        seen.append(view['id'])
                        break
            finding['visible_in_fixed_views'] = seen
            if seen:
                visible.append(finding['faces'])
        intersections['visible_pair_count'] = len(visible)
        armpits = {}
        for side in pose.get('armpit_sides', []):
            ids = region_groups.get('ROM_armpit_'+side, [])
            inward = np.einsum('ij,ij->i', dqs[ids]-posed[ids], expected_normal[ids])*1000
            armpits[side] = dict(vertices=len(ids), max_mm=float(max(0, inward.max())) if len(ids) else None,
                                 p95_mm=float(np.percentile(inward, 95)) if len(ids) else None,
                                 definition='positive inward LBS displacement from same-weights dual-quaternion reference')
        edges = edge_measure(neutral, posed, tri)
        lim = pose_limits(reference.get('poses', {}).get(pose['id'], {}))
        checks = dict(inverted_triangles='pass' if len(inverted) <= lim['inverted_triangles'] else 'fail',
                      degenerate_triangles='pass' if len(degenerate) <= lim['degenerate_triangles'] else 'fail',
                      edge_stretch='pass' if edges['max'] <= lim['edge_stretch_max'] + 1e-6 else 'fail')
        for name in pose.get('volume_bands', []):
            value = bm.get(name, {}).get('volume_loss_percent')
            checks['volume:'+name] = 'pending' if value is None else 'pass' if value <= lim['volume_loss_percent'] else 'fail'
        for name in pose.get('section_bands', []):
            value = bm.get(name, {}).get('section_ratio_min')
            checks['section:'+name] = ('pending' if value is None or not bm[name]['all_sections_valid']
                                       else 'pass' if value >= lim['section_ratio_min'] else 'fail')
        for side, result in armpits.items():
            value = result['max_mm']
            checks['armpit:'+side] = 'pending' if value is None else 'pass' if value <= lim['armpit_collapse_mm'] else 'fail'
        if intersections['visible_pair_count'] > lim['visible_intersection_pairs'] or intersections['depth_lower_bound_mm'] > lim['intersection_depth_mm']:
            checks['self_intersection'] = 'fail'
        elif (intersections['pair_count'] or intersections['exact_disagreements']) and 'visible_intersection_pairs' not in lim['from_reference']:
            checks['self_intersection'] = 'pending'
        else:
            checks['self_intersection'] = 'pass'
        pose_dir = out/pose['id']
        pose_dir.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(pose_dir/'deformed.npz', vertices=posed, triangles=tri,
                            inverted=inverted, degenerate=degenerate)
        angles = {}
        # Limb directions run from a bone's head to its child's head: a bone's own axis need not follow the limb
        # (an FBX-imported MetaHuman keeps the UE frames, its Blender Y points backwards, not down the arm).
        for side in ('l', 'r'):
            for label, chain in (('elbow', ('upperarm', 'lowerarm', 'hand')), ('knee', ('thigh', 'calf', 'foot'))):
                a, b, c = (arm.pose.bones.get(n+'_'+side) for n in chain)
                if a and b and c:
                    u, v = normalize(np.array(b.head-a.head)), normalize(np.array(c.head-b.head))
                    angles[label+'_'+side] = float(np.degrees(np.arccos(np.clip(u @ v, -1, 1))))
            a, b = arm.pose.bones.get('upperarm_'+side), arm.pose.bones.get('lowerarm_'+side)
            if a and b:
                u = normalize(np.array(b.head-a.head))
                angles['shoulder_elevation_'+side] = float(np.degrees(np.arccos(np.clip(u @ np.array([0, 0, -1]), -1, 1))))
        result = dict(id=pose['id'], pose=pose, limits_used=lim, measured_joint_angles_degrees=angles,
                      bands=bm, inverted_triangles=len(inverted),
                      inverted_face_ids=inverted.tolist(), degenerate_triangles=len(degenerate),
                      degenerate_face_ids=degenerate.tolist(), edge_stretch=edges,
                      intersections=intersections, armpits=armpits, checks=checks, renders=[])
        write_json(pose_dir/'measurements.json', result)
        if not args.no_render:
            for view in views:
                camera.location = view['location']
                camera.rotation_euler = (Vector(view['target'])-camera.location).to_track_quat('-Z', 'Y').to_euler()
                camera.data.ortho_scale = view['ortho_scale']
                bpy.context.scene.render.filepath = str(pose_dir/(view['id']+'.png'))
                bpy.ops.render.render(write_still=True)
                result['renders'].append(bpy.context.scene.render.filepath)
        result['seconds'] = time.monotonic()-started
        result['status'] = 'fail' if 'fail' in checks.values() else 'pending' if 'pending' in checks.values() else 'pass'
        write_json(pose_dir/'measurements.json', result)
        report['poses'].append(result)
        write_json(out/'rom-report.json', report)
        print('ROM_POSE', pose['id'], result['status'], round(result['seconds'], 2), flush=True)
    hygiene_fail = any(hygiene[k] for k in ('unweighted_vertices', 'negative_values', 'nonfinite_values',
                                           'sum_error_over_limit_vertices', 'over_influence_limit_vertices'))
    hygiene_fail |= any(hygiene.get(k, 0) for k in ('cross_digit_vertices', 'opposite_limb_vertices'))
    report['weight_status'] = 'fail' if hygiene_fail else 'pass' if region_contract else 'pending'
    states = [p['status'] for p in report['poses']]+[report['weight_status']]
    report['technical_status'] = 'fail' if 'fail' in states else 'pending' if 'pending' in states else 'pass'
    report['source_unchanged'] = hashlib.sha256(source.read_bytes()).hexdigest() == source_hash
    write_json(out/'rom-report.json', report)
    return report


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
