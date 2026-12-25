"""Conservative, explicit high-surface exclusions shared by A0 and B/C.

Public coordinates are metres. Only whole triangles are excluded; a selector
touching part of a triangle never excuses the rest of that triangle.
"""
import numpy as np

from preservation_core import nearest_surface


def triangles(mesh):
    return np.asarray(mesh['indices'] if 'indices' in mesh else mesh['triangles'])


def surface_areas(mesh):
    xyz = np.asarray(mesh['vertices'])[triangles(mesh)]
    return np.linalg.norm(np.cross(xyz[:, 1] - xyz[:, 0], xyz[:, 2] - xyz[:, 0]), axis=1) / 2


def validate_declarations(declarations):
    ids = set()
    for declaration in declarations:
        name = declaration.get('id')
        if not isinstance(name, str) or not name.strip() or name in ids:
            raise ValueError('Covered region IDs must be nonempty and unique')
        ids.add(name)
        if not any(isinstance(declaration.get(k), str) and declaration[k].strip()
                   for k in ('covering_piece', 'reason')):
            raise ValueError('Covered region needs covering_piece or reason')
        region = declaration.get('region', {})
        allowed = {'vertex_group', 'label', 'box_m', 'distance_to_covering_mesh'}
        if not region or set(region) - allowed:
            raise ValueError('Unknown or empty covered region selector')
        if 'box_m' in region:
            box = np.asarray(region['box_m'], float)
            if box.shape != (2, 3) or not np.isfinite(box).all() or (box[0] > box[1]).any():
                raise ValueError('box_m requires finite ordered lower/upper XYZ bounds')
        if 'vertex_group' in region:
            group = region['vertex_group']
            weight = group.get('min_weight', .5)
            if not group.get('name') or not np.isfinite(weight) or not 0 < weight <= 1:
                raise ValueError('vertex_group needs name and min_weight in (0, 1]')
        if 'label' in region:
            label = region['label']
            if not label.get('attribute') or not label.get('values'):
                raise ValueError('label needs attribute and nonempty values')
        if 'distance_to_covering_mesh' in region:
            rule = region['distance_to_covering_mesh']
            if not rule.get('mesh') or not np.isfinite(rule['max_distance_m']) or rule['max_distance_m'] < 0:
                raise ValueError('Cover mesh and finite nonnegative max_distance_m required')
        tolerance = declaration.get('surface_tolerance_m', 1e-6)
        if not np.isfinite(tolerance) or tolerance < 0:
            raise ValueError('surface_tolerance_m must be finite and nonnegative')


def within_one_triangle(points, mesh, maximum):
    """Sufficient bound: distance to one convex triangle is convex on a hull.

    Nearest vertices alone are unsafe across holes in the covering surface.
    Using one common target triangle certifies every point in the source hull.
    This deliberately under-selects coarse triangles over many cover triangles.
    """
    vertices, indices = mesh['vertices'], triangles(mesh)
    if not len(indices):
        return False
    _, face, _ = nearest_surface(vertices, indices, np.mean(points, axis=0))
    return all(nearest_surface(vertices, indices[face:face+1], p)[2] <= maximum for p in points)


def segment_surface_intervals(points, mesh, maximum):
    """Intervals inside triangle-normal prisms, a conservative surface tube.

    Barycentric and plane-distance inequalities are linear along the segment.
    Their interval union certifies crossings spanning many selected triangles.
    """
    xyz = np.asarray(mesh['vertices'])[triangles(mesh)]
    if not len(xyz):
        return []
    edge0, edge1 = xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0]
    a, b, c = (edge0*edge0).sum(1), (edge0*edge1).sum(1), (edge1*edge1).sum(1)
    det = a*c-b*b
    valid = det > 1e-40
    normal = np.cross(edge0, edge1)
    normal /= np.maximum(np.linalg.norm(normal, axis=1, keepdims=True), 1e-30)
    bounds = []
    for point in points:
        rel = point-xyz[:, 0]
        d, e = (rel*edge0).sum(1), (rel*edge1).sum(1)
        u = np.divide(c*d-b*e, det, out=np.zeros_like(d), where=valid)
        v = np.divide(a*e-b*d, det, out=np.zeros_like(d), where=valid)
        height = (rel*normal).sum(1)
        bounds.append(np.stack((u, v, 1-u-v, maximum-height, maximum+height)))
    start, end = bounds
    low, high = np.zeros(len(xyz)), np.ones(len(xyz))
    for first, last in zip(start, end):
        delta = last-first
        stationary = delta == 0
        valid &= ~stationary | (first >= 0)
        crossing = np.divide(-first, delta, out=np.zeros_like(first), where=~stationary)
        low = np.where(delta > 0, np.maximum(low, crossing), low)
        high = np.where(delta < 0, np.minimum(high, crossing), high)
    return sorted(zip(low[valid & (low <= high)].tolist(), high[valid & (low <= high)].tolist()))


def intervals_cover_segment(intervals):
    end = 0.0
    for low, high in intervals:
        if low > end + 1e-12:
            return False
        end = max(end, high)
    return end >= 1.0


def box_interval(points, box):
    low, high = 0., 1.
    for axis in range(3):
        start, end = points[:, axis]
        if end == start:
            if not box[0][axis] <= start <= box[1][axis]:
                return []
            continue
        a, b = sorted(((box[0][axis]-start)/(end-start), (box[1][axis]-start)/(end-start)))
        low, high = max(low, a), min(high, b)
    return [(low, high)] if low <= high else []


class CoveredRegions:
    def __init__(self, high, declarations=(), load_cover=None):
        validate_declarations(declarations)
        self.high = high
        self.declarations = declarations
        self.cover_meshes = {}
        indices = triangles(high)
        xyz = np.asarray(high['vertices'])[indices]
        areas = surface_areas(high)
        self.masks, records = [], []
        for declaration in declarations:
            region = declaration['region']
            mask = np.ones(len(indices), bool)
            if 'vertex_group' in region:
                group = region['vertex_group']
                values = np.asarray(high['vg_' + group['name']])
                if values.shape != (len(high['vertices']),) or not np.isfinite(values).all():
                    raise ValueError('Invalid high vertex group')
                mask &= (values[indices] >= group.get('min_weight', .5)).all(axis=1)
            if 'label' in region:
                label = region['label']
                values = np.asarray(high['attr_' + label['attribute']])
                if values.shape != (len(indices),):
                    raise ValueError('High label must have one value per triangle')
                mask &= np.isin(values, label['values'])
            if 'box_m' in region:
                lower, upper = np.asarray(region['box_m'], float)
                mask &= ((xyz >= lower) & (xyz <= upper)).all(axis=(1, 2))
            if 'distance_to_covering_mesh' in region:
                if load_cover is None:
                    raise ValueError('Covering mesh loader required')
                rule = region['distance_to_covering_mesh']
                cover = load_cover(rule['mesh'])
                self.cover_meshes[declaration['id']] = cover
                for face in np.flatnonzero(mask):
                    mask[face] = within_one_triangle(xyz[face], cover, rule['max_distance_m'])
            if not mask.any():
                raise ValueError('Covered region selects no complete high triangles: ' + declaration['id'])
            self.masks.append(mask)
            records.append(dict(id=declaration['id'], covering_piece=declaration.get('covering_piece'),
                                reason=declaration.get('reason'), excluded_triangles=int(mask.sum()),
                                excluded_area_m2=float(areas[mask].sum()),
                                surface_tolerance_m=declaration.get('surface_tolerance_m', 1e-6)))
        self.face_mask = np.logical_or.reduce(self.masks) if self.masks else np.zeros(len(indices), bool)
        self.visible_mesh = dict(vertices=high['vertices'], indices=indices[~self.face_mask])
        self.selected_meshes = [dict(vertices=high['vertices'], indices=indices[mask]) for mask in self.masks]
        self.vertex_mask = np.zeros(len(high['vertices']), bool)
        self.vertex_mask[np.unique(indices[self.face_mask])] = True
        self.vertex_mask[np.unique(indices[~self.face_mask])] = False
        self.report = dict(regions=records, excluded_triangles=int(self.face_mask.sum()),
                           excluded_area_m2=float(areas[self.face_mask].sum()),
                           retained_area_m2=float(areas[~self.face_mask].sum()),
                           total_area_m2=float(areas.sum()),
                           area_method='Whole high triangles; union counted once; shared visible boundary vertices retained')

    def sample_mask(self, face_ids):
        face_ids = np.asarray(face_ids)
        result = np.zeros(len(face_ids), bool)
        interior = face_ids >= 0
        result[interior] = self.face_mask[face_ids[interior]]
        vertices = np.flatnonzero(~interior)
        if len(vertices) != len(self.vertex_mask):
            raise ValueError('Expected original ordered vertex samples before face samples')
        result[vertices] = self.vertex_mask
        return result

    def hull_regions(self, points):
        """Certify complete witness hull against selected high, never its centroid."""
        if not self.declarations:
            return []
        points = np.asarray(points, float).reshape(-1, 3)
        result = []
        visible = self.visible_mesh['indices']
        if len(points) == 2:
            intervals = []
            for declaration, selected in zip(self.declarations, self.selected_meshes):
                tolerance = declaration.get('surface_tolerance_m', 1e-6)
                part = segment_surface_intervals(points, selected, tolerance)
                region = declaration['region']
                if 'box_m' in region:
                    box = box_interval(points, region['box_m'])
                    part = [(max(a, lo), min(b, hi)) for a, b in part for lo, hi in box if max(a, lo) <= min(b, hi)]
                if 'distance_to_covering_mesh' in region:
                    rule = region['distance_to_covering_mesh']
                    part = [(a, b) for a, b in part if within_one_triangle(
                        np.array([points[0]+t*(points[1]-points[0]) for t in (a, b)]),
                        self.cover_meshes[declaration['id']], rule['max_distance_m'])]
                if part:
                    if len(visible) and segment_surface_intervals(points, self.visible_mesh, tolerance):
                        return []
                    intervals.extend(part)
                    result.append(declaration['id'])
            return result if intervals_cover_segment(sorted(intervals)) else []
        for declaration, selected in zip(self.declarations, self.selected_meshes):
            tolerance = declaration.get('surface_tolerance_m', 1e-6)
            region = declaration['region']
            if 'box_m' in region and not ((points >= region['box_m'][0]) & (points <= region['box_m'][1])).all():
                continue
            if 'distance_to_covering_mesh' in region and not within_one_triangle(
                    points, self.cover_meshes[declaration['id']], region['distance_to_covering_mesh']['max_distance_m']):
                continue
            if not within_one_triangle(points, selected, tolerance):
                continue
            # A tie at a genuine opening or visible boundary stays protected.
            if len(visible) and any(nearest_surface(self.high['vertices'], visible, p)[2] <= tolerance for p in points):
                continue
            result.append(declaration['id'])
        return result

    def crossing_regions_mm(self, segment):
        return self.hull_regions(np.asarray(segment) / 1000)
