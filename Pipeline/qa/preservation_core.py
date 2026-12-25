"""Geometry predicates shared by the headless preservation gate and unit tests.

Coordinates and lengths are millimetres. NumPy is the only dependency; Blender
supplies triangle BVHs to the runner, not to these topology predicates.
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
    fan overlap (a vertex fan folding over itself in the surface plane), reported, not failing;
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
