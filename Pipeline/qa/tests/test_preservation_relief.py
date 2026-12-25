"""Relief-aware A0 for baked part lows: per-direction distance limits and the diagnostic
flipped threshold."""
import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/qa'))
from gate_preservation import distance_failures, validate_spec  # noqa: E402

DISTANCES = {'high_to_low': {'p50_mm': 0.32, 'p95_mm': 1.8, 'p99_mm': 2.87, 'max_mm': 5.9},
             'low_to_high': {'p50_mm': 0.01, 'p95_mm': 0.69, 'p99_mm': 1.04, 'max_mm': 2.15}}
SHARED = {'p50_mm': 0.2, 'p95_mm': 0.75, 'p99_mm': 1.0, 'max_mm': 2.0}
RELIEF = {'high_to_low': {'p95_mm': 2.0, 'max_mm': 6.0}, 'low_to_high': {'p99_mm': 1.5}}

SPEC = {
    'schema': 'preservation/1', 'root': '.',
    'high': {'file': 'h.blend', 'objects': ['Mesh_0']}, 'low': {'file': 'l.blend', 'objects': ['Low']},
    'units': {'meters_per_unit': 1, 'coordinate_space': 'Blender world Z-up'},
    'features': {'openings': [], 'layers': [], 'thin_parts': [], 'protected_neighbors': [], 'landmarks': []},
    'covered_regions': [],
    'tolerances': {'distance': dict(SHARED), 'non_manifold_edges': 0, 'inconsistent_winding_edges': 0,
                   'multi_fan_vertices': 0, 'zero_area_faces': 0, 'flipped_faces': 0, 'self_intersection_pairs': 0,
                   'zero_area_mm2': 1e-6, 'flipped_normal_dot': -0.7, 'intersection_epsilon_mm': 0.001,
                   'silhouette_difference_over_union': 0.03},
    'intersections': {'exact_verifier': True, 'fan_overlaps': 'report', 'fan_normal_dot': 0.985},
    'sampling': {'barycentric': [[1 / 3, 1 / 3, 1 / 3]], 'ray_epsilon_mm': 0.001},
    'review': {'views': [{'id': 'front', 'direction': [0, -1, 0], 'up': [0, 0, 1], 'target_mm': [0, 0, 0],
                          'ortho_scale_mm': 230}], 'color_max_mm': 2, 'resolution': [64, 64], 'threads': 1,
               'diagnostic_samples': 1},
}


class ReliefAwareA0(unittest.TestCase):
    def test_shared_limits_still_apply_to_both_directions(self):
        failures = distance_failures(DISTANCES, {'distance': SHARED})
        self.assertIn('distance:high_to_low:p95_mm', failures)
        self.assertIn('distance:low_to_high:p99_mm', failures)

    def test_per_direction_limits_replace_the_shared_ones(self):
        self.assertEqual(distance_failures(DISTANCES, {'distance': SHARED, 'distance_by_direction': RELIEF}), [])

    def test_per_direction_limits_still_fail_a_real_excess(self):
        worse = copy.deepcopy(DISTANCES)
        worse['high_to_low']['max_mm'] = 6.4
        worse['low_to_high']['p99_mm'] = 1.6
        failures = distance_failures(worse, {'distance': SHARED, 'distance_by_direction': RELIEF})
        self.assertEqual(sorted(failures), ['distance:high_to_low:max_mm', 'distance:low_to_high:p99_mm'])

    def test_spec_accepts_the_relief_fields(self):
        spec = copy.deepcopy(SPEC)
        spec['tolerances']['distance_by_direction'] = RELIEF
        spec['tolerances']['diagnostic_flipped_normal_dot'] = -0.25
        validate_spec(spec)

    def test_spec_rejects_unknown_direction_or_metric(self):
        for bad in ({'sideways': {'p95_mm': 1}}, {'high_to_low': {'mean_mm': 1}}, {'high_to_low': {'p95_mm': -1}}):
            spec = copy.deepcopy(SPEC)
            spec['tolerances']['distance_by_direction'] = bad
            with self.assertRaises(ValueError):
                validate_spec(spec)


if __name__ == '__main__':
    unittest.main()
