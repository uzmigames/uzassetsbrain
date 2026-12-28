"""Geometry predicates of the gate before painting: surface distance, openings, layers, thin parts, crossings, UV texels.

Coordinates and lengths are millimetres. NumPy is the only dependency; the caller gives the tree that answers
`find_nearest` and `ray_cast` (`prepaint_geometry.NumpySurfaceTree`).
"""
from collections import defaultdict
import hashlib
import itertools

import numpy as np


def array_hash(array, dtype):
    return hashlib.sha256(np.ascontiguousarray(array, dtype=dtype).tobytes()).hexdigest()


def components(vertex_count, triangles):
    parent = list(range(vertex_count))
    def root(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    for a, b, c in triangles:
        a, b, c = root(int(a)), root(int(b)), root(int(c))
        parent[b] = a
        parent[c] = a
    labels = np.array([root(i) for i in range(vertex_count)], dtype=np.int64)
    return np.unique(labels, return_inverse=True)[1]


def topology(vertices, triangles, zero_area_mm2):
    vertices, triangles = np.asarray(vertices), np.asarray(triangles)
    edge_faces = defaultdict(list)
    vertex_faces = defaultdict(list)
    for fi, tri in enumerate(triangles):
        for v in tri:
            vertex_faces[int(v)].append(fi)
        for a, b in zip(tri, np.roll(tri, -1)):
            edge_faces[tuple(sorted((int(a), int(b))))].append((fi, int(a) < int(b)))
    boundary = [e for e, fs in edge_faces.items() if len(fs) == 1]
    adjacency = defaultdict(list)
    for a, b in boundary:
        adjacency[a].append(b)
        adjacency[b].append(a)
    remaining = set(adjacency)
    loops = []
    while remaining:
        seed = min(remaining)
        stack, vs = [seed], []
        remaining.remove(seed)
        while stack:
            v = stack.pop()
            vs.append(v)
            for w in adjacency[v]:
                if w in remaining:
                    remaining.remove(w)
                    stack.append(w)
        subset = set(vs)
        edges = [e for e in boundary if e[0] in subset]
        points = vertices[vs]
        lengths = np.array([np.linalg.norm(vertices[a]-vertices[b]) for a, b in edges])
        mids = np.array([(vertices[a]+vertices[b])/2 for a, b in edges])
        center = np.average(mids, axis=0, weights=np.maximum(lengths, 1e-30))
        loops.append(dict(indices=vs, edges=edges,
                          closed=all(len(adjacency[v]) == 2 for v in vs),
                          center_mm=center.tolist(), perimeter_mm=float(lengths.sum()),
                          radius_mm=float(np.linalg.norm(points-center, axis=1).mean())))
    multifan = []
    for v, fs in vertex_faces.items():
        neighbors = defaultdict(set)
        for fi in fs:
            for w in triangles[fi]:
                if w != v:
                    for fj, _ in edge_faces[tuple(sorted((v, int(w))))]:
                        neighbors[fi].add(fj)
        seen, stack = set(), [fs[0]]
        while stack:
            f = stack.pop()
            if f not in seen:
                seen.add(f)
                stack.extend(neighbors[f]-seen)
        if len(seen) != len(set(fs)):
            multifan.append(v)
    xyz = vertices[triangles]
    area = np.linalg.norm(np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]), axis=1)/2
    labels = components(len(vertices), triangles)
    return dict(vertex_count=len(vertices), triangle_count=len(triangles),
                component_count=len(np.unique(labels[np.unique(triangles)])),
                boundary_edges=len(boundary), boundary_loops=loops,
                non_manifold_edges=sum(len(fs) > 2 for fs in edge_faces.values()),
                inconsistent_winding_edges=sum(len(fs) == 2 and fs[0][1] == fs[1][1] for fs in edge_faces.values()),
                multi_fan_vertices=len(multifan), multi_fan_vertex_ids=multifan,
                zero_area_faces=int((area <= zero_area_mm2).sum()),
                zero_area_face_ids=np.flatnonzero(area <= zero_area_mm2).tolist(),
                isolated_vertices=int(len(vertices)-len(np.unique(triangles))))


def faces_in_boxes(vertices_mm, triangles, face_ids, boxes_m):
    """Mask of the faces (by id) whose centroid lies inside any declared box_m region (metres)."""
    face_ids = np.asarray(face_ids, int)
    inside = np.zeros(len(face_ids), bool)
    if len(face_ids) == 0 or not boxes_m:
        return inside
    centroids = np.asarray(vertices_mm, float)[np.asarray(triangles)[face_ids]].mean(axis=1) / 1000.0
    for box in boxes_m:
        lower, upper = np.asarray(box, float)
        inside |= np.all((centroids >= lower) & (centroids <= upper), axis=1)
    return inside


def boundary_feature(feature, high_topology, low_topology):
    """Match a labelled loop, never an arbitrary total boundary count."""
    anchor = np.array(feature['center_mm'])
    def pick(topo):
        options = [l for l in topo['boundary_loops'] if l['closed']]
        if not options:
            return None
        loop = min(options, key=lambda l: np.linalg.norm(np.array(l['center_mm'])-anchor))
        return loop if np.linalg.norm(np.array(loop['center_mm'])-anchor) <= feature['center_tolerance_mm'] else None
    high, low = pick(high_topology), pick(low_topology)
    if high is None:
        return dict(status='spec_error', reason='labelled boundary loop absent on high')
    if low is None:
        return dict(status='fail', reason='labelled opening has no matching closed boundary loop')
    ratio = low['perimeter_mm']/high['perimeter_mm']
    radius_ratio = low['radius_mm']/high['radius_mm']
    interval = feature['size_ratio_range']
    passed = interval[0] <= ratio <= interval[1] and interval[0] <= radius_ratio <= interval[1]
    return dict(status='pass' if passed else 'fail', perimeter_ratio=ratio,
                radius_ratio=radius_ratio, high_center_mm=high['center_mm'],
                low_center_mm=low['center_mm'], low_boundary_vertices=len(low['indices']))


def layer_feature(feature, vertices, triangles):
    """Seeds identify physical sheets. Region supports sheets joined elsewhere."""
    tri = np.asarray(triangles)
    if 'region_mm' in feature:
        bounds = np.array(feature['region_mm'])
        center = np.asarray(vertices)[tri].mean(axis=1)
        tri = tri[np.all((center >= bounds[0]) & (center <= bounds[1]), axis=1)]
    if not len(tri):
        return dict(status='fail', reason='empty layer region')
    labels = components(len(vertices), tri)
    used = np.unique(tri)
    assignments, distances = [], []
    for seed in feature['seeds_mm']:
        point, face, distance = nearest_surface(vertices, tri, seed)
        distances.append(distance)
        assignments.append(int(labels[tri[face, 0]]))
    present = all(d <= feature['seed_tolerance_mm'] for d in distances)
    separate = len(set(assignments)) == len(assignments)
    return dict(status='pass' if present and separate else 'fail',
                reason='separate labelled shells' if present and separate else
                ('missing layer seed' if not present else 'new bridge: labelled layers share a component'),
                component_ids=assignments, seed_distances_mm=distances,
                scoped_component_count=len(np.unique(labels[used])))


def nearest_surface(vertices, triangles, point):
    """Vectorized closest point on triangle interiors AND edges, no vertex proxy."""
    xyz = np.asarray(vertices, float)[triangles]
    point = np.asarray(point, float)
    e0, e1 = xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]
    rel = point-xyz[:, 0]
    a, b, c = (e0*e0).sum(1), (e0*e1).sum(1), (e1*e1).sum(1)
    d, e = (rel*e0).sum(1), (rel*e1).sum(1)
    denominator = a*c-b*b
    valid = denominator > 1e-24
    u = np.divide(c*d-b*e, denominator, out=np.zeros_like(d), where=valid)
    v = np.divide(a*e-b*d, denominator, out=np.zeros_like(d), where=valid)
    inside = valid & (u >= 0) & (v >= 0) & (u+v <= 1)
    projected = xyz[:, 0]+u[:, None]*e0+v[:, None]*e1
    distance2 = np.where(inside, ((projected-point)**2).sum(1), np.inf)
    for i, j in ((0, 1), (1, 2), (2, 0)):
        edge = xyz[:, j]-xyz[:, i]
        t = np.clip(((point-xyz[:, i])*edge).sum(1)/np.maximum((edge*edge).sum(1), 1e-30), 0, 1)
        p = xyz[:, i]+t[:, None]*edge
        ds = ((p-point)**2).sum(1)
        better = ds < distance2
        projected[better] = p[better]
        distance2[better] = ds[better]
    index = int(distance2.argmin())
    return projected[index], index, float(np.sqrt(distance2[index]))


def statistics(values):
    values = np.asarray(values)
    if not len(values) or not np.isfinite(values).all():
        raise ValueError('Measurements must be nonempty and finite')
    return {**{f'p{p}_mm': float(np.percentile(values, p)) for p in (50, 95, 99)},
            'max_mm': float(values.max()), 'sample_count': len(values)}


def _cross2(a, b):
    return a[0]*b[1]-a[1]*b[0]


def _coplanar_area(a, b, normal, epsilon):
    axis = int(np.argmax(np.abs(normal)))
    aa, bb = np.delete(a, axis, axis=1), np.delete(b, axis, axis=1)
    sign = 1 if _cross2(bb[1]-bb[0], bb[2]-bb[0]) >= 0 else -1
    poly = list(aa)
    for k in range(3):
        start, edge = bb[k], bb[(k+1) % 3]-bb[k]
        old, poly = poly, []
        if not old:
            return 0.0
        for p, q in zip(old, old[1:]+old[:1]):
            dp, dq = sign*_cross2(edge, p-start), sign*_cross2(edge, q-start)
            pin, qin = dp >= 0, dq >= 0
            if pin:
                poly.append(p)
            if pin != qin and abs(dp-dq) > epsilon*epsilon:
                poly.append(p+(q-p)*dp/(dp-dq))
    if len(poly) < 3:
        return 0.0
    area = abs(sum(_cross2(p, q) for p, q in zip(poly, poly[1:]+poly[:1])))/2
    return float(area/max(abs(normal[axis]), 1e-30))


def triangle_intersection(a, b, shared_points=(), epsilon_mm=1e-6):
    """Float64 plane/interval predicate, including coplanar and adjacent overlap.

    A legal shared edge/vertex is excluded; positive overlap beyond it is not.
    This is tolerance-based arithmetic, not an exact rational predicate.
    """
    a, b = np.asarray(a, float), np.asarray(b, float)
    origin = a[0].copy()
    a, b = a-origin, b-origin
    shared = np.asarray(shared_points, float).reshape((-1, 3))-origin
    eps = epsilon_mm
    plane_eps = 64*np.finfo(float).eps*max(float(np.max(abs(a))), float(np.max(abs(b))), 1.0)
    na, nb = np.cross(a[1]-a[0], a[2]-a[0]), np.cross(b[1]-b[0], b[2]-b[0])
    la, lb = np.linalg.norm(na), np.linalg.norm(nb)
    if la <= eps*eps or lb <= eps*eps:
        return None
    na, nb = na/la, nb/lb
    da, db = (a-b[0]) @ nb, (b-a[0]) @ na
    if (da.min() > eps or da.max() < -eps or db.min() > eps or db.max() < -eps):
        return None
    line = np.cross(na, nb)
    if np.linalg.norm(line) < 1e-10:
        if np.max(abs(da)) > eps:
            return None
        area = _coplanar_area(a, b, na, eps)
        if area > eps*eps:
            return dict(kind='coplanar_overlap', area_mm2=area)
        if len(shared_points):
            return None
        distances = [nearest_surface(b, [[0, 1, 2]], p)[2] for p in a]
        distances += [nearest_surface(a, [[0, 1, 2]], p)[2] for p in b]
        return dict(kind='coplanar_contact', area_mm2=0.0) if min(distances) <= eps else None
    line /= np.linalg.norm(line)
    def cut(t, d, tolerance):
        points = [t[i] for i in range(3) if abs(d[i]) <= tolerance]
        for i, j in ((0, 1), (1, 2), (2, 0)):
            if d[i]*d[j] < 0:
                points.append(t[i]+(t[j]-t[i])*d[i]/(d[i]-d[j]))
        return np.array(points)
    # Physical proximity is not plane incidence: admitting nearby vertices here
    # invents long crossings on almost-coplanar adjacent faces.
    ca, cb = cut(a, da, plane_eps), cut(b, db, plane_eps)
    if not len(ca) or not len(cb):
        if len(shared):
            return None
        ca, cb = cut(a, da, eps), cut(b, db, eps)
        if not len(ca) or not len(cb):
            return None
        pa, pb = ca @ line, cb @ line
        lo, hi = max(pa.min(), pb.min()), min(pa.max(), pb.max())
        if hi < lo-eps:
            return None
        return dict(kind='unshared_contact', length_mm=0.0,
                    segment_mm=[(origin+ca[0]+(lo-pa[0])*line).tolist()]*2)
    pa, pb = ca @ line, cb @ line
    lo, hi = max(pa.min(), pb.min()), min(pa.max(), pb.max())
    if hi < lo-eps:
        return None
    if len(shared):
        ps = shared @ line
        if lo >= ps.min()-eps and hi <= ps.max()+eps:
            return None
    return dict(kind='crossing' if hi-lo > eps else 'unshared_contact',
                length_mm=float(max(0, hi-lo)),
                segment_mm=[(origin + ca[0] + (s-pa[0])*line).tolist() for s in (lo, max(lo, hi))])


def adjacent_pairs(triangles):
    incident = defaultdict(list)
    for i, tri in enumerate(triangles):
        for v in tri:
            incident[int(v)].append(i)
    return {pair for fs in incident.values() for pair in itertools.combinations(fs, 2)}


def aabb_candidates(vertices, triangles, epsilon_mm):
    """Inclusive sweep broad phase. Blender BVH.overlap omits coplanar pairs."""
    xyz = vertices[triangles]
    lower, upper = xyz.min(1), xyz.max(1)
    axis = int(np.argmax(np.ptp((lower+upper)/2, axis=0)))
    order = np.argsort(lower[:, axis], kind='stable')
    lower, upper = lower[order], upper[order]
    ends = np.searchsorted(lower[:, axis], upper[:, axis]+epsilon_mm, side='right')
    for i, end in enumerate(ends):
        candidates = np.arange(i+1, end)
        if not len(candidates):
            continue
        overlap = np.all((lower[candidates] <= upper[i]+epsilon_mm) &
                         (upper[candidates] >= lower[i]-epsilon_mm), axis=1)
        for j in candidates[overlap]:
            yield int(order[i]), int(order[j])


def normal_cosine(a, b):
    """Cosine between the geometric normals of two triangles (rows of three points)."""
    na, nb = np.cross(a[1]-a[0], a[2]-a[0]), np.cross(b[1]-b[0], b[2]-b[0])
    return float(na @ nb / max(np.linalg.norm(na)*np.linalg.norm(nb), 1e-30))


def zones_containing_segment(segment_mm, zones):
    """Ids of the construction zones (box_m, metres) that hold the whole crossing segment (both ends: a box is convex)."""
    ends = np.asarray(segment_mm, float) / 1000.0
    return [z['id'] for z in zones
            if np.all((ends >= np.asarray(z['box_m'][0], float)) & (ends <= np.asarray(z['box_m'][1], float)))]


def intersection_audit(vertices, triangles, candidates, epsilon_mm, covered=None, exact_verifier=False, zones=(), fan_normal_dot=None):
    """zones: construction zones ({id, box_m}); a crossing wholly inside one is reported as zone_crossing, not failing.
    fan_normal_dot: a crossing of two triangles that share a vertex and whose normals agree within that cosine is a
    fan overlap (a vertex fan folding over itself in the surface plane), reported, not failing (panel decision 07);
    a shared-vertex crossing at an angle stays a crossing."""
    pairs = sorted({(min(a, b), max(a, b)) for a, b in candidates if a != b} | adjacent_pairs(triangles))
    hits = []
    for a, b in pairs:
        ta, tb = triangles[a], triangles[b]
        common = sorted(set(map(int, ta)) & set(map(int, tb)))
        hit = triangle_intersection(vertices[ta], vertices[tb], vertices[common], epsilon_mm)
        if hit:
            regions = covered.crossing_regions_mm(hit['segment_mm']) if covered is not None and hit['kind'] == 'crossing' else []
            in_zones = zones_containing_segment(hit['segment_mm'], zones) if zones and hit['kind'] == 'crossing' and not regions else []
            fan = (fan_normal_dot is not None and hit['kind'] == 'crossing' and common and not regions and not in_zones
                   and normal_cosine(vertices[ta], vertices[tb]) >= fan_normal_dot)
            hit['class'] = ('covered_crossing' if regions else 'zone_crossing' if in_zones else 'fan_overlap' if fan else 'visible_crossing') \
                if hit['kind'] == 'crossing' else 'contact'
            hit['covered_regions'] = regions
            if in_zones:
                hit['construction_zones'] = in_zones
            if exact_verifier and hit['class'] == 'visible_crossing':
                from intersection_exact import confirm_crossing
                hit['exact_verification'] = confirm_crossing(vertices[ta], vertices[tb], vertices[common])
            hits.append(dict(faces=[a, b], shared_vertices=len(common), **hit))
    return dict(tested_pairs=len(pairs), intersection_pairs=len(hits),
                failing_pairs=sum(h['class'] == 'visible_crossing' for h in hits),
                visible_crossing_pairs=sum(h['class'] == 'visible_crossing' for h in hits),
                covered_crossing_pairs=sum(h['class'] == 'covered_crossing' for h in hits),
                zone_crossing_pairs=sum(h['class'] == 'zone_crossing' for h in hits),
                fan_overlap_pairs=sum(h['class'] == 'fan_overlap' for h in hits),
                contact_pairs=sum(h['class'] == 'contact' for h in hits),
                crossing_pairs=sum(h['kind'] == 'crossing' for h in hits),
                coplanar_pairs=sum(h['kind'] in ('coplanar_overlap', 'coplanar_contact') for h in hits),
                unshared_contact_pairs=sum(h['kind'] == 'unshared_contact' for h in hits),
                adjacent_intersection_pairs=sum(h['shared_vertices'] > 0 for h in hits),
                epsilon_mm=epsilon_mm, pairs=hits,
                exact_verifier_enabled=exact_verifier,
                coverage='Inclusive AABB sweep broad phase plus ALL vertex-adjacent pairs; float64 non-coplanar, coplanar-area and shared-simplex tests')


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


def triangle_uvs(mesh, uv_layer, size, triangles=None):
    """UV pixel coordinates of the low loop triangles (all, or the listed loop-triangle indices)."""
    uv = np.asarray([loop.uv[:] for loop in uv_layer.data], np.float64)
    loops = [tuple(t.loops) for t in mesh.loop_triangles]
    if triangles is not None:
        loops = [loops[i] for i in triangles]
    return uv[loops].reshape(-1, 3, 2) * size


def uv_coverage(mesh, uv_layer, size, triangles=None):
    """Texels whose pixel square touches a low UV triangle (conservative: separating-axis test, not pixel centres).

    Pixel rows start at v = 0, like UV. A thin triangle crossing a pixel without covering its centre still
    marks it, so the padding-only repair can never change a texel that any used triangle samples."""
    tris = triangle_uvs(mesh, uv_layer, size, triangles)
    covered = np.zeros((size, size), bool)
    eps = 1e-9
    for tri in tris:
        lo, hi = tri.min(0), tri.max(0)
        x0, y0 = np.maximum(np.floor(lo - eps).astype(int), 0)
        x1, y1 = np.minimum(np.floor(hi + eps).astype(int) + 1, size)
        if x1 <= x0 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        touch = np.ones(gx.shape, bool)
        for i in range(3):
            e = tri[(i + 1) % 3] - tri[i]
            n = np.array((e[1], -e[0]))
            proj = tri @ n
            centre = gx * n[0] + gy * n[1]
            radius = 0.5 * (abs(n[0]) + abs(n[1]))
            touch &= (centre + radius >= proj.min() - eps) & (centre - radius <= proj.max() + eps)
        covered[y0:y1, x0:x1] |= touch
    return covered


def uv_centre_coverage(mesh, uv_layer, size, triangles=None):
    """Texels whose pixel centre lies inside a low UV triangle: the texels a bake with margin 0 fills."""
    tris = triangle_uvs(mesh, uv_layer, size, triangles)
    centre = np.zeros((size, size), bool)
    for a, b, c in tris:
        lo, hi = np.minimum(np.minimum(a, b), c), np.maximum(np.maximum(a, b), c)
        x0, y0 = np.maximum(np.floor(lo - 0.5).astype(int), 0)
        x1, y1 = np.minimum(np.ceil(hi - 0.5).astype(int) + 1, size)
        if x1 <= x0 or y1 <= y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1) + 0.5, np.arange(y0, y1) + 0.5)
        d = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        l1 = ((b[1] - c[1]) * (gx - c[0]) + (c[0] - b[0]) * (gy - c[1])) / d
        l2 = ((c[1] - a[1]) * (gx - c[0]) + (a[0] - c[0]) * (gy - c[1])) / d
        centre[y0:y1, x0:x1] |= (l1 >= -1e-9) & (l2 >= -1e-9) & (1 - l1 - l2 >= -1e-9)
    return centre
