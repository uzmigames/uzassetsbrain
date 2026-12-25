"""Optional high correspondence in B/C, reusing A0 witnesses and exclusions."""
import numpy as np

from covered_regions import CoveredRegions
from gate_preservation import check_features, distance_statistics, sample_distances
from preservation_core import nearest_surface, topology


class NumpySurfaceTree:
    """Small-fixture / interchange adapter; linear triangle queries, no Blender."""
    def __init__(self, mesh):
        self.mesh = mesh
        xyz = mesh['vertices'][mesh['triangles']]
        self.xyz = xyz
        normals = np.cross(xyz[:, 1]-xyz[:, 0], xyz[:, 2]-xyz[:, 0])
        self.normals = normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-30)

    def find_nearest(self, point):
        p, face, distance = nearest_surface(self.mesh['vertices'], self.mesh['triangles'], point)
        return p, self.normals[face], face, distance

    def ray_cast(self, start, direction, maximum):
        start, direction = np.asarray(start), np.asarray(direction)
        e1, e2 = self.xyz[:, 1]-self.xyz[:, 0], self.xyz[:, 2]-self.xyz[:, 0]
        h = np.cross(direction, e2)
        determinant = (e1*h).sum(axis=1)
        valid = np.abs(determinant) > 1e-14
        inverse = np.divide(1, determinant, out=np.zeros_like(determinant), where=valid)
        s = start-self.xyz[:, 0]
        u = inverse*(s*h).sum(axis=1)
        q = np.cross(s, e1)
        v = inverse*(q*direction).sum(axis=1)
        distance = inverse*(q*e2).sum(axis=1)
        valid &= (u >= 0) & (v >= 0) & (u+v <= 1) & (distance >= 0) & (distance <= maximum)
        if not valid.any():
            return None, None, None, None
        face = int(np.argmin(np.where(valid, distance, np.inf)))
        return start+direction*distance[face], self.normals[face], face, float(distance[face])


def audit_high(spec, low, load_mesh):
    if not spec.get('high_mesh'):
        if spec.get('covered_regions') or spec.get('preservation'):
            raise ValueError('high_mesh NPZ required for covered_regions / preservation')
        return None
    high = load_mesh(spec['high_mesh'])
    covered = CoveredRegions(high, spec.get('covered_regions', []), load_mesh)
    result = dict(covered_regions=covered.report, checks=[])
    contract = spec.get('preservation')
    if not contract:
        return result
    limits = contract['distance_mm']
    if set(limits) != {'p50_mm', 'p95_mm', 'p99_mm', 'max_mm'} or any(
            not np.isfinite(v) or v < 0 for v in limits.values()):
        raise ValueError('preservation.distance_mm needs finite nonnegative p50/p95/p99/max_mm')
    barycentric = contract.get('barycentric', [[1/3, 1/3, 1/3]])
    if not barycentric or any(len(b) != 3 or min(b) <= 0 or abs(sum(b)-1) > 1e-10 for b in barycentric):
        raise ValueError('Invalid preservation barycentric samples')
    def mm(mesh):
        return dict(vertices=mesh['vertices'] * 1000,
                    triangles=mesh['indices'] if 'indices' in mesh else mesh['triangles'])
    h, l = mm(high), mm(low)
    ht, lt = NumpySurfaceTree(h), NumpySurfaceTree(l)
    samples = sample_distances(h, lt, barycentric, covered)
    distances = distance_statistics(samples)
    result['high_to_low'] = distances
    result['checks'].append(dict(check='geometry.high_to_low', status='pass' if all(
        distances[k] <= v for k, v in limits.items()) else 'fail', **distances))
    features = {key: contract.get('features', {}).get(key, []) for key in ('openings', 'layers', 'thin_parts', 'landmarks')}
    feature_spec = dict(features=features, sampling=dict(ray_epsilon_mm=contract.get('ray_epsilon_mm', 1e-5)),
                        tolerances=dict(zero_area_mm2=1e-12, distance=limits))
    result['features'] = check_features(feature_spec, h, l, ht, lt, topology(l['vertices'], l['triangles'], 1e-12), covered)
    for feature in result['features']:
        result['checks'].append(dict(check='geometry.feature:' + feature['id'],
                                      status='pass' if feature['status'] in ('pass', 'excluded_covered') else 'fail',
                                      feature=feature))
    return result
