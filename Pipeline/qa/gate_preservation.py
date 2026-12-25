"""Read-only high-to-low feature-preservation gate.

python Pipeline/qa/gate_preservation.py --spec PIECE/qa/preservation-spec.json
    --output _tmp/gates/CASE --blender PATH --runtime-dir PRIVATE_DIR

Or: blender -b --factory-startup --python gate_preservation.py -- --worker
    --spec SPEC --output OUTPUT

Exit codes: 0 technical pass, 1 measured failure, 2 invalid spec/runtime error.
Never saves a blend or changes a source file. See README.md for the contract.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import traceback

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from preservation_core import (faces_in_boxes, aabb_candidates, array_hash, boundary_feature, intersection_audit,
                               layer_feature, statistics, topology)
from covered_regions import CoveredRegions, validate_declarations


def file_hash(path):
    with Path(path).open('rb') as handle:
        return hashlib.file_digest(handle, 'sha256').hexdigest()


def save_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2, allow_nan=False)+'\n', encoding='utf8')


def resolved(base, path):
    return (base / path).resolve()


def load_mesh(source, base, meters_per_unit):
    import bpy
    path = resolved(base, source['file'])
    names = list(source['objects'])
    with bpy.data.libraries.load(str(path), link=False) as (available, loaded):
        missing = set(names)-set(available.objects)
        if missing:
            raise ValueError(f'Missing objects in {path}: {sorted(missing)}')
        # Blender replaces this list's strings with datablocks on context exit.
        # Never hand it a spec-owned list or the immutable object-name snapshot.
        loaded.objects = list(names)
    vertices, triangles, local_hashes, records, attributes = [], [], {}, [], []
    offset = 0
    for name, ob in zip(names, loaded.objects):
        if ob.type != 'MESH':
            raise ValueError(f'{name}: expected mesh')
        if ob.modifiers or ob.data.shape_keys or ob.parent or ob.constraints:
            raise ValueError(f'{name}: unapplied modifier/shape-key/parent/constraint; provide an explicit baked geometry copy')
        me = ob.data
        xyz = np.empty((len(me.vertices), 3), dtype=np.float32)
        me.vertices.foreach_get('co', xyz.ravel())
        local_hashes[name] = array_hash(xyz, '<f4')
        # Appended, unlinked objects can retain an unevaluated identity
        # matrix_world. For these explicitly parent/constraint-free objects,
        # matrix_basis is the full world transform (including delta transforms).
        matrix = np.array(ob.matrix_basis, dtype=np.float64)
        world = (xyz.astype(float) @ matrix[:3, :3].T + matrix[:3, 3])*meters_per_unit*1000
        me.calc_loop_triangles()
        tri = np.empty((len(me.loop_triangles), 3), dtype=np.int32)
        me.loop_triangles.foreach_get('vertices', tri.ravel())
        polygon_ids = np.array([t.polygon_index for t in me.loop_triangles])
        data = {}
        for group in ob.vertex_groups:
            values = np.zeros(len(xyz))
            for vertex in me.vertices:
                for member in vertex.groups:
                    if member.group == group.index:
                        values[vertex.index] = member.weight
            data['vg_' + group.name] = values
        for attribute in me.attributes:
            if attribute.domain == 'FACE' and attribute.data_type in ('INT', 'FLOAT', 'BOOLEAN') and not attribute.name.startswith('.'):
                data['attr_' + attribute.name] = np.array([d.value for d in attribute.data])[polygon_ids]
        attributes.append(data)
        vertices.append(world)
        triangles.append(tri+offset)
        records.append(dict(object=name, vertex_offset=offset, vertices=len(xyz),
                            triangles=len(tri), matrix_world=matrix.tolist()))
        offset += len(xyz)
    vertices, triangles = np.vstack(vertices), np.vstack(triangles)
    if not len(vertices) or not len(triangles) or not np.isfinite(vertices).all():
        raise ValueError('Empty or non-finite source mesh')
    geometry_hash = hashlib.sha256(np.asarray(vertices, '<f8').tobytes()+np.asarray(triangles, '<i4').tobytes()).hexdigest()
    merged = {key: np.concatenate([data.get(key, np.full(record['vertices'] if key.startswith('vg_') else record['triangles'],
                                                       0 if key.startswith('vg_') else np.nan))
                                   for data, record in zip(attributes, records)])
              for key in set().union(*(set(a) for a in attributes))}
    return dict(vertices=vertices, triangles=triangles, objects=records, **merged,
                local_vertex_sha256=local_hashes, geometry_sha256=geometry_hash,
                file=str(path), file_sha256=file_hash(path))


def make_bvh(mesh, epsilon_mm=0):
    from mathutils.bvhtree import BVHTree
    return BVHTree.FromPolygons(mesh['vertices'].tolist(), mesh['triangles'].tolist(),
                               all_triangles=True, epsilon=epsilon_mm)


def orientation_by_parity(low, extra, rays=5, tilt_deg=20.0, epsilon_mm=0.001):
    """Faces of `low` whose normal points into the closed body of low + extra (its interior surfaces): from each face
    centroid, offset along the normal, rays along the normal and (rays - 1) directions tilted by tilt_deg count their
    hits through the assembly; an odd count means the ray starts inside. A face is inward when a majority says so and
    unresolved when fewer than rays - 1 agree (open borders or grazing rays). The true orientation
    test of a conformed low, replacing the nearest-high-normal proxy. Returns (inward ids, unresolved ids)."""
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    verts = [low['vertices']] + [e['vertices'] for e in extra]
    offsets = np.cumsum([0] + [len(v) for v in verts[:-1]])
    tris = np.vstack([low['triangles']] + [e['triangles'] + o for e, o in zip(extra, offsets[1:])])
    combined = np.vstack(verts)
    centre = (combined.min(axis=0) + combined.max(axis=0)) * 0.5
    # BVH uses float32. Local coordinates retain thin-shell clearance, and the
    # 1-micrometre step does not jump the measured 1.087-micrometre eyelid gap.
    tree = BVHTree.FromPolygons((combined-centre).tolist(), tris.tolist(), all_triangles=True)
    xyz = low['vertices'][low['triangles']] - centre
    normals = np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1)[:, None], 1e-30)
    centroids = xyz.mean(axis=1)
    tilt = np.radians(tilt_deg)
    inward, unresolved = [], []
    for face, (c, n) in enumerate(zip(centroids, normals)):
        helper = np.array([1.0, 0, 0]) if abs(n[0]) < 0.9 else np.array([0, 1.0, 0])
        u = np.cross(n, helper)
        u /= np.linalg.norm(u)
        w = np.cross(n, u)
        directions = [n] + [np.cos(tilt)*n + np.sin(tilt)*(np.cos(k*2*np.pi/(rays-1))*u + np.sin(k*2*np.pi/(rays-1))*w) for k in range(rays-1)]
        inside = 0
        exhausted = False
        for d in directions:
            origin, direction, hits = Vector(c + n*epsilon_mm), Vector(d), 0
            for _ in range(64):
                location, _, _, _ = tree.ray_cast(origin, direction)
                if location is None:
                    break
                hits += 1
                origin = location + direction*epsilon_mm
            else:
                exhausted = True
            inside += hits % 2
        if exhausted or max(inside, rays-inside) < rays-1:
            unresolved.append(face)
        elif inside > rays-inside:
            inward.append(face)
    return np.array(inward, int), np.array(unresolved, int)


def sample_distances(source, target_tree, barycentric, covered=None):
    """All vertices AND identical barycentric samples in every face, both ways."""
    v, tri = source['vertices'], source['triangles']
    all_points, all_distance, all_face_ids, all_normal_dot = [], [], [], []
    xyz = v[tri]
    normals = np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0])
    normals /= np.maximum(np.linalg.norm(normals, axis=1)[:, None], 1e-30)
    batches = [(v, np.full(len(v), -1))]
    batches.extend((np.einsum('tvc,v->tc', xyz, b), np.arange(len(tri))) for b in barycentric)
    for points, face_ids in batches:
        distances, normal_dot = np.empty(len(points)), np.full(len(points), np.nan)
        for i, point in enumerate(points):
            nearest, normal, face, distance = target_tree.find_nearest(point)
            if nearest is None:
                raise ValueError('BVH returned no nearest surface')
            distances[i] = distance
            if face_ids[i] >= 0:
                normal_dot[i] = np.dot(normals[face_ids[i]], normal)
        all_points.append(points)
        all_face_ids.append(face_ids)
        all_distance.append(distances)
        all_normal_dot.append(normal_dot)
    result = dict(points_mm=np.vstack(all_points), face_ids=np.concatenate(all_face_ids),
                  distance_mm=np.concatenate(all_distance), normal_dot=np.concatenate(all_normal_dot))
    result['excluded_covered'] = covered.sample_mask(result['face_ids']) if covered else np.zeros(len(result['face_ids']), bool)
    return result


def distance_statistics(samples):
    keep = ~samples['excluded_covered']
    return dict(**statistics(samples['distance_mm'][keep]), excluded_sample_count=int((~keep).sum()),
                total_sample_count=len(keep))


def distance_failures(distances, tolerances):
    """Distance failures per direction. tolerances['distance_by_direction'][direction] replaces the shared
    tolerances['distance'] limits for that direction (relief-aware A0)."""
    by_direction = tolerances.get('distance_by_direction', {})
    failures = []
    for direction, measures in distances.items():
        for metric, tolerance in by_direction.get(direction, tolerances['distance']).items():
            if measures[metric] > tolerance:
                failures.append(f'distance:{direction}:{metric}')
    return failures


def segment_hits(tree, start, end, epsilon_mm):
    start, end = np.asarray(start, float), np.asarray(end, float)
    delta = end-start
    length = np.linalg.norm(delta)
    if length <= epsilon_mm:
        raise ValueError('Probe segment must have positive length')
    direction = delta/length
    traveled, hits = 0.0, []
    while traveled < length:
        point, normal, face, distance = tree.ray_cast(start+direction*traveled, direction, length-traveled)
        if point is None:
            break
        along = traveled+distance
        hits.append(dict(distance_mm=float(along), face=int(face), point_mm=list(point),
                         normal_dot=float(np.dot(normal, direction))))
        traveled = along+epsilon_mm
        if len(hits) > 10000:
            raise ValueError('Probe did not converge')
    return hits


def check_features(spec, high, low, ht, lt, low_topo, covered=None):
    features = []
    def regions(points):
        return covered.hull_regions(np.asarray(points).reshape(-1, 3) / 1000) if covered else []
    def visible_hits(hits, high_side):
        return [h for h in hits if not (covered.face_mask[h['face']] if covered and high_side else regions([h['point_mm']]))]
    for f in spec['features']['openings']:
        if f['mode'] == 'boundary_loop':
            high_topo = topology(high['vertices'], high['triangles'], spec['tolerances']['zero_area_mm2'])
            result = boundary_feature(f, high_topo, low_topo)
            matches = [loop for loop in high_topo['boundary_loops'] if loop['closed'] and
                       np.linalg.norm(np.asarray(loop['center_mm'])-f['center_mm']) <= f['center_tolerance_mm']]
            if covered and matches:
                loop = min(matches, key=lambda x: np.linalg.norm(np.asarray(x['center_mm'])-f['center_mm']))
                if covered.vertex_mask[loop['indices']].all():
                    result = dict(status='excluded_covered', reason='Entire labelled high boundary is covered')
        else:
            probes = []
            for segment in f['segments_mm']:
                hh = segment_hits(ht, *segment, spec['sampling']['ray_epsilon_mm'])
                lh = segment_hits(lt, *segment, spec['sampling']['ray_epsilon_mm'])
                probes.append(dict(high_hits=visible_hits(hh, True), low_hits=visible_hits(lh, False),
                                   excluded_high_hits=len(hh)-len(visible_hits(hh, True)),
                                   excluded_low_hits=len(lh)-len(visible_hits(lh, False))))
            high_valid = all(not p['high_hits'] for p in probes)
            low_valid = all(not p['low_hits'] for p in probes)
            result = dict(status=('spec_error' if not high_valid else 'pass' if low_valid else 'fail'),
                          reason=('high occludes declared aperture' if not high_valid else
                                  'open probe segments' if low_valid else 'sealed or bridged aperture'), probes=probes)
            if 'low_boundary' in f:
                b = f['low_boundary']
                matches = [l for l in low_topo['boundary_loops'] if l['closed'] and
                           np.linalg.norm(np.array(l['center_mm'])-b['center_mm']) <= b['center_tolerance_mm'] and
                           b['perimeter_range_mm'][0] <= l['perimeter_mm'] <= b['perimeter_range_mm'][1]]
                result['matching_low_boundary_loops'] = len(matches)
                if not matches and result['status'] != 'spec_error':
                    result.update(status='fail', reason='protected low boundary loop sealed or missing')
        features.append(dict(id=f['id'], kind='opening', **result))
    for f in spec['features']['layers']:
        excluded = [i for i, point in enumerate(f['seeds_mm']) if regions([point])]
        active = [point for i, point in enumerate(f['seeds_mm']) if i not in excluded]
        if not active:
            features.append(dict(id=f['id'], kind='layers', status='excluded_covered', excluded_seed_indices=excluded))
            continue
        scoped = dict(f, seeds_mm=active)
        high_triangles = high['triangles'][~covered.face_mask] if covered else high['triangles']
        h = layer_feature(scoped, high['vertices'], high_triangles)
        l = layer_feature(scoped, low['vertices'], low['triangles'])
        features.append(dict(id=f['id'], kind='layers', high=h, low=l,
                             excluded_seed_indices=excluded,
                             status='spec_error' if h['status'] != 'pass' else l['status']))
    for f in spec['features']['thin_parts']:
        sides = {}
        active_segments, excluded_probes, witnesses = [], [], []
        for index, segment in enumerate(f['segments_mm']):
            hh = segment_hits(ht, *segment, spec['sampling']['ray_epsilon_mm'])
            vh = visible_hits(hh, True)
            if len(vh) != len(hh):
                excluded_probes.append(index)
                for hit in vh:
                    distance = lt.find_nearest(hit['point_mm'])[3]
                    witnesses.append(dict(point_mm=hit['point_mm'], low_distance_mm=distance,
                                          passed=distance <= spec['tolerances']['distance']['max_mm']))
            else:
                active_segments.append(segment)
        for label, tree in [('high', ht), ('low', lt)]:
            probes = []
            for segment in active_segments:
                hits = visible_hits(segment_hits(tree, *segment, spec['sampling']['ray_epsilon_mm']), label == 'high')
                width = hits[1]['distance_mm']-hits[0]['distance_mm'] if len(hits) == 2 else None
                probes.append(dict(hits=hits, thickness_mm=width,
                                   pass_probe=width is not None and f['min_thickness_mm'] <= width <= f['max_thickness_mm']))
            sides[label] = dict(probes=probes, status='pass' if all(p['pass_probe'] for p in probes) else 'fail')
        status = 'spec_error' if sides['high']['status'] != 'pass' else sides['low']['status']
        if any(not w['passed'] for w in witnesses):
            status = 'fail'
        elif not active_segments and not witnesses:
            status = 'excluded_covered'
        features.append(dict(id=f['id'], kind='thickness', **sides, status=status,
                             excluded_probe_indices=excluded_probes, retained_surface_witnesses=witnesses))
    for f in spec['features']['landmarks']:
        hp, _, _, hd = ht.find_nearest(f['position_mm'])
        lp, _, _, ld = lt.find_nearest(f['position_mm'])
        valid = hd <= f['high_anchor_tolerance_mm']
        excluded = regions([hp]) if valid else []
        features.append(dict(id=f['id'], kind='landmark', high_distance_mm=hd, low_distance_mm=ld,
                             high_nearest_mm=list(hp), low_nearest_mm=list(lp),
                             covered_regions=excluded,
                             status='spec_error' if not valid else 'excluded_covered' if excluded else 'pass' if ld <= f['tolerance_mm'] else 'fail'))
    return features


def validate_zones(zones):
    """Construction zones: boxes where crossings and opposed normals are reported, not gated;
    they never touch the distance, silhouette or covered-region accounting."""
    if not isinstance(zones, list):
        raise ValueError('construction_zones must be a list')
    ids = [z.get('id') for z in zones]
    if len(ids) != len(set(ids)) or not all(isinstance(i, str) and i for i in ids):
        raise ValueError('construction_zones need unique non-empty ids')
    for z in zones:
        if not str(z.get('reason', '')).strip():
            raise ValueError(f"construction zone {z['id']} needs a reason")
        box = np.asarray(z.get('box_m'), float)
        if box.shape != (2, 3) or not np.all(box[0] <= box[1]):
            raise ValueError(f"construction zone {z['id']}: box_m must be [[min x, y, z], [max x, y, z]] in metres")


def validate_spec(spec):
    validate_declarations(spec.get('covered_regions', []))
    validate_zones(spec.get('construction_zones', []))
    orientation = spec.get('orientation')
    if orientation is not None and (orientation.get('method') != 'ray_parity' or orientation.get('rays', 5) < 3 or orientation.get('rays', 5) % 2 == 0):
        raise ValueError('orientation: method ray_parity with an odd number of rays (>= 3)')
    fan = spec.get('intersections', {})
    if fan.get('fan_overlaps', 'gate') not in ('gate', 'report') or (fan.get('fan_overlaps') == 'report' and not 0.9 <= fan.get('fan_normal_dot', 0) < 1):
        raise ValueError('intersections.fan_overlaps report needs fan_normal_dot in [0.9, 1)')
    if not isinstance(spec.get('intersections', {}).get('exact_verifier', False), bool):
        raise ValueError('intersections.exact_verifier must be a boolean')
    if spec['schema'] != 'preservation/1':
        raise ValueError('Unsupported spec schema')
    if spec['units']['coordinate_space'] != 'Blender world Z-up' or spec['units']['meters_per_unit'] <= 0:
        raise ValueError('Explicit positive units and Blender world coordinates required')
    for side in ('high', 'low'):
        if not spec[side]['objects']:
            raise ValueError('Explicit source objects required')
    for group in ('openings', 'layers', 'thin_parts', 'landmarks', 'protected_neighbors'):
        if not isinstance(spec['features'][group], list):
            raise ValueError(f'{group} must be an explicit list (empty requires scope explanation)')
    if not spec['review']['views'] or not spec['sampling']['barycentric']:
        raise ValueError('Fixed views and face-interior sampling required')
    for b in spec['sampling']['barycentric']:
        if len(b) != 3 or min(b) <= 0 or abs(sum(b)-1) > 1e-10:
            raise ValueError('Samples must be strictly inside triangles')
    for name in ('non_manifold_edges', 'inconsistent_winding_edges', 'multi_fan_vertices',
                 'zero_area_faces', 'flipped_faces', 'self_intersection_pairs'):
        if spec['tolerances'][name] < 0:
            raise ValueError('Negative count tolerance')
    for name in ('p50_mm', 'p95_mm', 'p99_mm', 'max_mm'):
        if spec['tolerances']['distance'][name] < 0:
            raise ValueError('Negative distance tolerance')
    for direction, limits in spec['tolerances'].get('distance_by_direction', {}).items():
        if direction not in ('high_to_low', 'low_to_high'):
            raise ValueError('distance_by_direction keys are high_to_low and low_to_high')
        if not limits or set(limits) - {'p50_mm', 'p95_mm', 'p99_mm', 'max_mm'} or min(limits.values()) < 0:
            raise ValueError('distance_by_direction limits are nonnegative p50_mm, p95_mm, p99_mm or max_mm')
    diagnostic = spec['tolerances'].get('diagnostic_flipped_normal_dot')
    if diagnostic is not None and not -1 <= diagnostic <= 1:
        raise ValueError('diagnostic_flipped_normal_dot must lie in [-1, 1]')
    if spec['review']['color_max_mm'] <= 0:
        raise ValueError('Positive fixed deviation color scale required')
    ids = [f['id'] for group in spec['features'].values() for f in group]
    if len(ids) != len(set(ids)):
        raise ValueError('Feature IDs must be unique')
    for f in spec['features']['openings']:
        if f['mode'] not in ('aperture', 'boundary_loop'):
            raise ValueError('Unknown opening mode')
        if f['mode'] == 'aperture' and not f['segments_mm']:
            raise ValueError('An aperture needs nonempty probes')
    for f in spec['features']['layers']:
        if len(f['seeds_mm']) < 2:
            raise ValueError('A layer separation needs at least two seeds')
    for f in spec['features']['thin_parts']:
        if not f['segments_mm'] or not 0 < f['min_thickness_mm'] <= f['max_thickness_mm']:
            raise ValueError('Thickness needs nonempty probes and positive bounds')


def run_gate(spec_path, output):
    import bpy
    from preservation_render import render_review
    start = datetime.now(timezone.utc)
    raw = spec_path.read_bytes()
    tool_hashes = {p.name: file_hash(p) for p in [Path(__file__), *(Path(__file__).with_name(n) for n in
                   ('preservation_core.py', 'preservation_render.py', 'covered_regions.py', 'intersection_exact.py'))]}
    spec = json.loads(raw)
    validate_spec(spec)
    base = resolved(spec_path.parent, spec['root'])
    sources = [spec['high'], spec['low']]+spec['features']['protected_neighbors']
    sources += [d['region']['distance_to_covering_mesh']['mesh'] for d in spec.get('covered_regions', [])
                if 'distance_to_covering_mesh' in d['region']]
    source_paths = {resolved(base, s['file']) for s in sources}
    # Output may never overwrite a source, even if callers supply a bad directory.
    for path in source_paths:
        if path == output or output in path.parents:
            raise ValueError('Output directory contains a source; choose a separate evidence directory')
    before = {str(p): file_hash(p) for p in source_paths}
    print('A0 loading explicit source objects', flush=True)
    high = load_mesh(spec['high'], base, spec['units']['meters_per_unit'])
    low = load_mesh(spec['low'], base, spec['units']['meters_per_unit'])
    def metres(mesh):
        return dict(mesh, vertices=mesh['vertices'] / 1000)
    covered = CoveredRegions(metres(high), spec.get('covered_regions', []),
                             lambda source: metres(load_mesh(source, base, spec['units']['meters_per_unit'])))
    print('A0 topology and BVHs', flush=True)
    topo = topology(low['vertices'], low['triangles'], spec['tolerances']['zero_area_mm2'])
    ht, lt = make_bvh(high), make_bvh(low)
    features = check_features(spec, high, low, ht, lt, topo, covered)
    neighbors = []
    for f in spec['features']['protected_neighbors']:
        m = load_mesh(f, base, spec['units']['meters_per_unit'])
        passed = m['local_vertex_sha256'] == f['local_vertex_sha256']
        if 'file_sha256' in f:
            passed = passed and m['file_sha256'] == f['file_sha256']
        if 'geometry_sha256' in f:
            passed = passed and m['geometry_sha256'] == f['geometry_sha256']
        neighbors.append(dict(id=f['id'], status='pass' if passed else 'fail',
                              local_vertex_sha256=m['local_vertex_sha256'],
                              geometry_sha256=m['geometry_sha256'], file_sha256=m['file_sha256']))
    print('A0 bilateral all-vertex and all-face-interior distances', flush=True)
    hl = sample_distances(high, lt, spec['sampling']['barycentric'], covered)
    lh = sample_distances(low, ht, spec['sampling']['barycentric'])
    distances = dict(high_to_low=distance_statistics(hl), low_to_high=distance_statistics(lh))
    output.mkdir(parents=True, exist_ok=True)
    for name, values in [('high-to-low', hl), ('low-to-high', lh)]:
        np.savez_compressed(output/(name+'-deviation.npz'), **values)
    # Keep local max per face for maps; a small bad region must not disappear in a mean.
    face_max = np.zeros(len(low['triangles']))
    face_samples = lh['face_ids'] >= 0
    np.maximum.at(face_max, lh['face_ids'][face_samples], lh['distance_mm'][face_samples])
    vertex_distance = lh['distance_mm'][:len(low['vertices'])]
    face_max = np.maximum(face_max, vertex_distance[low['triangles']].max(axis=1))
    diagnostic = spec['tolerances'].get('diagnostic_flipped_normal_dot')
    if diagnostic is not None:
        # reported for classification (relief wall or real fold), not counted as a failure
        flagged = np.unique(lh['face_ids'][face_samples & (lh['normal_dot'] < diagnostic)])
        topo['flipped_faces_diagnostic'] = int(len(flagged))
        topo['flipped_face_ids_diagnostic'] = flagged.tolist()
        topo['flipped_diagnostic_dot'] = diagnostic
    flipped = np.unique(lh['face_ids'][face_samples & (lh['normal_dot'] < spec['tolerances']['flipped_normal_dot'])])
    boxes = [d['region']['box_m'] for d in spec.get('covered_regions', []) if 'box_m' in d['region']]
    zones = spec.get('construction_zones', [])
    in_declared = faces_in_boxes(low['vertices'], low['triangles'], flipped, boxes)
    in_zones = faces_in_boxes(low['vertices'], low['triangles'], flipped, [z['box_m'] for z in zones]) & ~in_declared
    topo['flipped_faces_in_declared_regions'] = int(in_declared.sum())
    topo['flipped_face_ids_in_declared_regions'] = flipped[in_declared].tolist()
    topo['flipped_faces_in_construction_zones'] = int(in_zones.sum())
    topo['flipped_face_ids_in_construction_zones'] = flipped[in_zones].tolist()
    flipped = flipped[~(in_declared | in_zones)]
    topo['flipped_faces'] = len(flipped)
    topo['flipped_face_ids'] = flipped.tolist()
    topo['flipped_definition'] = 'Any declared interior sample opposes nearest high geometric normal below fixed dot threshold; thin close sheets may be ambiguous'
    orientation = spec.get('orientation')
    if orientation:
        extra = [load_mesh(orientation['with'], base, spec['units']['meters_per_unit'])] if orientation.get('with') else []
        inward, unresolved = orientation_by_parity(low, extra, orientation.get('rays', 5), orientation.get('tilt_deg', 20.0))
        topo['inward_faces'], topo['inward_face_ids'] = len(inward), inward.tolist()
        topo['unresolved_orientation_faces'], topo['unresolved_orientation_face_ids'] = len(unresolved), unresolved.tolist()
        topo['orientation_definition'] = 'ray parity through the low and its interior surfaces; the nearest-high-normal count is reported, not gated'
        topo['flipped_faces_reported'] = topo.pop('flipped_faces')
    print('A0 triangle intersections', flush=True)
    candidates = aabb_candidates(low['vertices'], low['triangles'], spec['tolerances']['intersection_epsilon_mm'])
    intersections = intersection_audit(low['vertices'], low['triangles'], candidates,
                                       spec['tolerances']['intersection_epsilon_mm'], covered,
                                       spec.get('intersections', {}).get('exact_verifier', False), zones,
                                       spec.get('intersections', {}).get('fan_normal_dot') if spec.get('intersections', {}).get('fan_overlaps') == 'report' else None)
    save_json(output/'self-intersections.json', intersections)
    zone_flips = np.asarray(topo['flipped_face_ids_in_construction_zones'], int)
    zone_report = [dict(id=z['id'], reason=z['reason'], box_m=z['box_m'],
                        flipped_faces=int(faces_in_boxes(low['vertices'], low['triangles'], zone_flips, [z['box_m']]).sum()),
                        crossing_pairs=sum(z['id'] in h.get('construction_zones', ()) for h in intersections['pairs']))
                   for z in zones]
    save_json(output/'measurements.json', dict(features=features, protected_neighbors=neighbors,
                                              distances=distances, topology=topo, covered_regions=covered.report,
                                              construction_zones=zone_report,
                                              tolerances=spec['tolerances'],
                                              spec_sha256=hashlib.sha256(raw).hexdigest()))
    print('A0 fixed inspection views', flush=True)
    review = render_review(spec, high, low, face_max, output, base)
    after = {str(p): file_hash(p) for p in source_paths}
    source_unchanged = before == after
    # Re-read protected vertex buffers from disk after all checks and renders.
    for f, result in zip(spec['features']['protected_neighbors'], neighbors):
        post = load_mesh(f, base, spec['units']['meters_per_unit'])
        result['local_vertex_sha256_after'] = post['local_vertex_sha256']
        result['vertex_buffers_unchanged'] = result['local_vertex_sha256'] == post['local_vertex_sha256']
        if not result['vertex_buffers_unchanged']:
            result['status'] = 'fail'
    failures, spec_errors = [], []
    for f in features+neighbors:
        if f['status'] == 'spec_error':
            spec_errors.append(f['id'])
        elif f['status'] not in ('pass', 'excluded_covered'):
            failures.append('feature:'+f['id'])
    gated = ('non_manifold_edges', 'inconsistent_winding_edges', 'multi_fan_vertices', 'zero_area_faces') + \
        (('inward_faces', 'unresolved_orientation_faces') if spec.get('orientation') else ('flipped_faces',))
    for metric in gated:
        if topo[metric] > spec['tolerances'].get(metric, 0):
            failures.append('topology:'+metric)
    if intersections['failing_pairs'] > spec['tolerances']['self_intersection_pairs']:
        failures.append('geometry:self_intersections')
    failures += distance_failures(distances, spec['tolerances'])
    offset_limit = spec['tolerances'].get('silhouette_mean_offset_mm')
    for v in review['silhouettes']:
        if (v['mean_offset_mm'] > offset_limit if offset_limit is not None
                else v['difference_over_union'] > spec['tolerances']['silhouette_difference_over_union']):
            failures.append('silhouette:'+v['id'])
    if not source_unchanged:
        failures.append('sources:changed')
    immutable_spec = hashlib.sha256(raw).hexdigest() == file_hash(spec_path)
    if not immutable_spec:
        failures.append('spec:changed_during_run')
    status = 'spec_error' if spec_errors else 'fail' if failures else 'pass'
    def metadata(m):
        return {k: v for k, v in m.items() if not isinstance(v, np.ndarray)}
    verdict = dict(schema='preservation-verdict/1', piece=spec['piece'], status=status,
                   technical_status=status, artistic_acceptance='pending_independent_visual_review',
                   started_utc=start.isoformat(), finished_utc=datetime.now(timezone.utc).isoformat(),
                   blender=bpy.app.version_string, spec_path=str(spec_path), spec_sha256=hashlib.sha256(raw).hexdigest(),
                   tool_sha256=tool_hashes,
                   spec_snapshot=spec, tolerances=spec['tolerances'], high=metadata(high), low=metadata(low),
                   features=features, protected_neighbors=neighbors, topology=topo, distances=distances,
                   covered_regions=covered.report,
                   intersections={k: v for k, v in intersections.items() if k != 'pairs'},
                   review=review, failures=failures, spec_errors=spec_errors,
                   source_files_before=before, source_files_after=after,
                   sources_unchanged=source_unchanged, spec_unchanged=immutable_spec,
                   limits=[
                       'Distance maxima are sampled, not continuous Hausdorff bounds; raw vertex/face samples are saved and only declared covered high samples are excluded from statistics.',
                       'Percentiles weight samples equally; varying triangle density is not area-uniform sampling.',
                       'Aperture and thickness probes certify only labelled finite segments. Unlabelled features are outside the contract.',
                       'Layer seeds use vertex connectivity, including point bridges, within declared optional region.',
                       'Intersections use an inclusive float64 AABB sweep and tolerance-based float64 narrow phase, not exact rational predicates.',
                       'Only positive visible crossings consume the intersection budget; optional rational verification confirms failing pairs without overriding disagreements.',
                       'Covered area is a whole-triangle selection; declarations do not establish camera occlusion or authorize changes to visible geometry.',
                       'Nearest-surface normal comparison can flag opposite sides of thin sheets. Face IDs are retained for diagnosis.',
                       'Silhouette compares high against low at shared fixed cameras, not against segmented reference artwork.',
                       'Technical pass is not geometry/artistic acceptance; independent matched reference review remains required.'
                   ])
    save_json(output/'verdict.json', verdict)
    print(json.dumps(dict(status=status, failures=failures, spec_errors=spec_errors,
                          sources_unchanged=source_unchanged)), flush=True)
    return 2 if spec_errors else 1 if failures else 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--spec', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    parser.add_argument('--blender', default=os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
    parser.add_argument('--runtime-dir', type=Path)
    parser.add_argument('--worker', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else None)
    spec, output = args.spec.resolve(), args.output.resolve()
    if not args.worker:
        runtime = (args.runtime_dir or output/'runtime').resolve()
        runtime.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, TEMP=str(runtime), TMP=str(runtime),
                   BLENDER_USER_CONFIG=str(runtime), BLENDER_USER_SCRIPTS=str(runtime),
                   BLENDER_USER_DATAFILES=str(runtime), BLENDER_USER_EXTENSIONS=str(runtime),
                   PYTHONDONTWRITEBYTECODE='1')
        command = [args.blender, '-b', '--factory-startup', '--python-exit-code', '2',
                   '--python', str(Path(__file__).resolve()), '--', '--worker',
                   '--spec', str(spec), '--output', str(output)]
        completed = subprocess.run(command, env=env)
        if completed.returncode:
            return completed.returncode
        verdict = json.loads((output/'verdict.json').read_text(encoding='utf8'))
        return {'pass': 0, 'fail': 1, 'spec_error': 2, 'error': 2}[verdict['status']]
    try:
        return run_gate(spec, output)
    except Exception as exc:
        output.mkdir(parents=True, exist_ok=True)
        save_json(output/'verdict.json', dict(schema='preservation-verdict/1', status='error',
                                             error=str(exc), traceback=traceback.format_exc()))
        traceback.print_exc()
        return 2


if __name__ == '__main__':
    code = main()
    if '--worker' not in sys.argv:
        sys.exit(code)
