"""G2 contracts, using only synthetic meshes and private fixture outputs."""
import copy
import json
import os
from pathlib import Path
import shutil
import sys
import subprocess
import unittest
import uuid

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/qa'))
import gate_prepaint as gate
from covered_regions import CoveredRegions, surface_areas
from gate_preservation import check_features, distance_statistics, sample_distances, validate_spec, validate_zones
from intersection_exact import confirm_crossing
from prepaint_geometry import NumpySurfaceTree, audit_high
from preservation_core import aabb_candidates, intersection_audit, topology
from texture_sets import authoring_budget, partition_sets
from test_prepaint import quad
from test_preservation import cylinder

OUT = ROOT / '_tmp/gates/tests' / uuid.uuid4().hex


def tearDownModule():
    shutil.rmtree(OUT, ignore_errors=True)


def two_quads(size2=.01, tile2=1001):
    a, b = quad(), quad(size=size2)
    b['vertices'] += [.03, 0, 0]
    b['uv'] += gate.tile_offset(tile2)
    mesh = {k: np.concatenate((a[k], b[k])) for k in ('vertices', 'uv', 'normals', 'tangents', 'bitangent_sign')}
    mesh.update(indices=np.vstack((a['indices'], b['indices']+4)), basis=np.array('MikkTSpace'),
                material_slots=np.array([0, 0, 1, 1]))
    return mesh


def fixture_spec(folder, mesh, sets):
    folder.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(folder/'mesh.npz', **mesh)
    (folder/'high.txt').write_text('Analytic synthetic planes; no production source', encoding='utf8')
    items = copy.deepcopy(sets)
    for index, item in enumerate(items):
        size = item['authoring_resolution']
        normal = np.zeros((size, size, 3), np.float32) + [.5, .5, 1]
        arrays = dict(normal=normal, raw=normal, stages=np.zeros_like(normal),
                      hits=np.ones((size, size)), ao=np.full((size, size), .01))
        paths = {}
        for role, array in arrays.items():
            path = folder/f'{index}-{role}.npy'
            np.save(path, array)
            paths[role] = path
        paths.update(mesh=folder/'mesh.npz', ao_hits=paths['hits'])
        binding = {k: item[k] for k in ('name', 'material_slots', 'udim_tile') if k in item}
        receipt = dict(schema='prepaint-bake-receipt-v1', texture_set=binding,
                       sha256={k: gate.sha(p) for k, p in paths.items()},
                       high=dict(path=str(folder/'high.txt'), sha256=gate.sha(folder/'high.txt')))
        gate.write_json(folder/f'{index}-receipt.json', receipt)
        item['bake'] = {key: dict(path=str(paths[key]), row_origin='bottom') for key in ('normal', 'raw', 'stages', 'ao', 'hits')}
        item['bake'].update(receipt=str(folder/f'{index}-receipt.json'))
    return dict(schema='prepaint-spec-v1', piece='G2 synthetic garment', mesh=str(folder/'mesh.npz'),
                output=str(folder/'review'), geometry_gate='pass', visual_gate='pass', texture_sets=items,
                regions=[dict(name='complete low')],
                uv=dict(min_density_px_cm=30, target_occupancy=.75, max_surface_fraction_below_density=0,
                        anisotropy_p90_max=1.3, anisotropy_over_2_fraction_max=.04, min_occupancy=.3,
                        max_overlap_pairs=0, max_flips=0, max_zero_area=0,
                        delivery_mips=[dict(level=0, min_padding_per_side_px=1), dict(level=1, min_padding_per_side_px=.5)]),
                bake=dict(normal=dict(basis='MikkTSpace', green='+Y'),
                          hits=dict(min_hit_value=.5, provenance='analytic plane', cage=dict(extrusion_m=.002), ray=dict(max_distance_m=.004)),
                          ao=dict(same_projection_as_normal=True), normal_length_tolerance=.03,
                          max_invalid_normal_texels=0, max_miss_texels=0, ao_low_threshold=.02,
                          seams=dict(smooth_edge_degrees=1, max_samples_per_edge=16, max_degrees=20,
                                     max_bad_fraction=0, max_missing_samples=0)))


def material_sets(resolution2=64):
    return [dict(name='front', material_slots=[0], authoring_resolution=64, delivery_resolution=32),
            dict(name='back', material_slots=[1], authoring_resolution=resolution2, delivery_resolution=64)]


def run_fixture(name, mesh, sets, change=None):
    folder = OUT/name
    spec = fixture_spec(folder, mesh, sets)
    if change:
        change(spec)
    gate.write_json(folder/'spec.json', spec)
    return gate.run(folder/'spec.json')


class TextureSetTests(unittest.TestCase):
    def test_documented_garment_spec_has_valid_set_contracts(self):
        spec = json.loads((ROOT/'Pipeline/qa/examples/multi-set-garment.json').read_text())
        gate.validate_sets(spec['texture_sets'])
        for item in spec['texture_sets']:
            child = copy.deepcopy(spec)
            child.pop('texture_sets')
            child['authoring_resolution'] = item['authoring_resolution']
            child['uv']['delivery_mips'] = [dict(m, resolution=item['delivery_resolution']) for m in child['uv']['delivery_mips']]
            child['bake'] = gate.merge_records(spec['bake'], item['bake'])
            gate.validate_spec(child)

    def test_material_overlap_across_sets_passes_and_mips_are_per_set(self):
        mesh = two_quads()
        self.assertGreater(gate.uv_audit(mesh, 64)['result']['exact_overlap_pairs'], 0)
        result = run_fixture('materials-pass', mesh, material_sets())
        self.assertTrue(result['painting_allowed'], result['checks'])
        self.assertEqual(result['piece_summary']['declared_sets'], 2)
        for item in result['texture_sets']:
            self.assertEqual(item['uv']['exact_overlap_pairs'], 0)
            self.assertAlmostEqual(item['density']['global_px_cm'], 38.4)
            paddings = [c for c in item['checks'] if c['check'] == 'uv.padding']
            self.assertEqual({p['delivery_resolution'] for p in paddings}, {item['delivery_resolution']})
            self.assertEqual(len(paddings), 2)

    def test_material_sets_different_density_cannot_average_away_failure(self):
        result = run_fixture('materials-density-fail', two_quads(size2=.02), material_sets())
        a, b = result['texture_sets']
        self.assertAlmostEqual(a['density']['global_px_cm'], 38.4)
        self.assertAlmostEqual(b['density']['global_px_cm'], 19.2)
        self.assertEqual(a['status'], 'pass')
        self.assertEqual(b['status'], 'fail')
        self.assertFalse(result['painting_allowed'])

    def test_material_sets_different_authoring_resolutions(self):
        result = run_fixture('materials-resolutions', two_quads(size2=.02), material_sets(128))
        self.assertTrue(result['painting_allowed'], result['checks'])
        self.assertAlmostEqual(result['piece_summary']['density']['global_px_cm'], 38.4)

    def test_pending_prerequisite_never_releases_piece_or_subset(self):
        result = run_fixture('pending-prerequisite', two_quads(), material_sets(), lambda s: s.update(geometry_gate='pending'))
        self.assertEqual(result['status'], 'pending')
        self.assertFalse(result['painting_allowed'])
        self.assertTrue(all(not s['painting_allowed'] for s in result['texture_sets']))

    def test_empty_named_region_cannot_disappear_during_partition(self):
        def change(spec):
            spec['regions'].append(dict(name='missing region', triangles=[99]))
        result = run_fixture('missing-region', two_quads(), material_sets(), change)
        self.assertFalse(result['painting_allowed'])
        self.assertEqual(next(c for c in result['checks'] if c['check'] == 'uv.region_definitions')['status'], 'fail')

    def test_udim_two_tiles_and_straddling_triangle(self):
        sets = [dict(name=str(t), udim_tile=t, authoring_resolution=64, delivery_resolution=64) for t in (1001, 1002)]
        mesh = two_quads(tile2=1002)
        result = run_fixture('udim-pass', mesh, sets)
        self.assertTrue(result['painting_allowed'], result['checks'])
        mesh['uv'][0, 1, 0] = 1.1
        result = run_fixture('udim-spill', mesh, sets)
        partition = result['checks'][0]
        self.assertEqual(partition['status'], 'fail')
        self.assertIn(0, partition['outside_declared_tile_faces'])
        self.assertFalse(result['painting_allowed'])

    def test_high_numbered_udim_removes_old_absolute_bounds(self):
        mesh = two_quads(tile2=1029)
        sets = [dict(name=str(t), udim_tile=t, authoring_resolution=64, delivery_resolution=64) for t in (1001, 1029)]
        self.assertTrue(run_fixture('udim-1029', mesh, sets)['painting_allowed'])

    def test_continuous_island_cannot_cross_tiles_at_shared_edge(self):
        mesh = quad()
        mesh['uv'] = np.array([[[.5, .2], [1, .2], [1, .8]], [[1, .2], [1.5, .8], [1, .8]]])
        mesh['indices'] = np.array([[0, 1, 2], [1, 3, 2]])
        sets = [dict(name=str(t), udim_tile=t, authoring_resolution=64, delivery_resolution=64) for t in (1001, 1002)]
        _, _, report = partition_sets(mesh, sets)
        self.assertEqual(report['continuous_island_cross_tile_edges'], [[0, 1]])
        self.assertEqual(report['status'], 'fail')

    def test_overlap_inside_set_still_fails(self):
        mesh = two_quads()
        mesh['material_slots'][:] = 0
        result = run_fixture('within-set-overlap', mesh, material_sets()[:1])
        self.assertFalse(result['painting_allowed'])
        self.assertEqual(next(c for c in result['checks'] if c['check'] == 'uv.overlap')['status'], 'fail')

    def test_missing_or_ambiguous_assignment(self):
        mesh = two_quads()
        _, _, report = partition_sets(mesh, material_sets()[:1])
        self.assertEqual(report['unassigned_faces'], [2, 3])
        bad = material_sets()
        bad[1]['material_slots'] = [0]
        with self.assertRaisesRegex(ValueError, 'selectors overlap'):
            partition_sets(mesh, bad)

    def test_material_plus_tile_selectors(self):
        mesh = two_quads()
        sets = material_sets()
        for item in sets:
            item['udim_tile'] = 1001
        partitions, _, report = partition_sets(mesh, sets)
        self.assertEqual(report['status'], 'pass')
        self.assertEqual([len(m['indices']) for _, m in partitions], [2, 2])

    def test_budget_without_uv(self):
        mesh = quad(size=2)
        del mesh['uv']
        budget = authoring_budget(mesh, 30, .75)
        self.assertEqual(budget['surface_m2'], 4)
        self.assertEqual(budget['required_texels'], 36000000)
        self.assertEqual(budget['required_4k_sets'], 3)
        self.assertEqual(authoring_budget(mesh, 30, .6)['required_4k_sets'], 4)
        with self.assertRaises(ValueError):
            authoring_budget(mesh, 30, 0)

    def test_set_receipt_cannot_be_reused_for_another_partition(self):
        receipt = dict(schema='prepaint-bake-receipt-v1', sha256={}, texture_set=dict(name='front', material_slots=[0]))
        result = gate.verify_receipt(receipt, {}, Path, dict(name='back', material_slots=[1]))
        self.assertIn('texture_set', result['differences'])

    def test_cross_material_seam_is_not_lost_by_partition(self):
        mesh = quad()
        maps = {0: np.zeros((64, 64, 3)) + [.5, .5, 1], 1: np.zeros((128, 128, 3)) + [1, .5, .5]}
        hits = {i: np.ones(m.shape[:2], bool) for i, m in maps.items()}
        spec = dict(smooth_edge_degrees=1, max_samples_per_edge=8, max_degrees=20)
        result, _ = gate.seam_continuity(mesh, maps, hits, spec, np.array([0, 1]), {0: [0, 0], 1: [0, 0]}, {0: '+Y', 1: '+Y'})
        self.assertGreater(result['bad_samples'], 0)
        maps[1][:] = [.5, .5, 1]
        result, _ = gate.seam_continuity(mesh, maps, hits, spec, np.array([0, 1]), {0: [0, 0], 1: [0, 0]}, {0: '+Y', 1: '+Y'})
        self.assertEqual(result['bad_samples'], 0)
        self.assertGreater(result['samples'], 0)


class CoveredRegionTests(unittest.TestCase):
    def setUp(self):
        hv, ht = cylinder(True)
        lv, lt = cylinder(False)
        self.high = dict(vertices=hv / 1000, indices=ht, attr_region=np.array([0]*32+[1]*16),
                         vg_cap=(hv[:, 2] == 2).astype(float))
        self.low = dict(vertices=lv / 1000, indices=lt)
        self.declaration = dict(id='head_cap', covering_piece='head', reason='Inside cap rests on head',
                                region=dict(box_m=[[-.002, -.002, .002], [.002, .002, .002]]))
        self.contract = dict(high_mesh='high', preservation=dict(distance_mm={key: .001 for key in ('p50_mm', 'p95_mm', 'p99_mm', 'max_mm')},
                             features=dict(landmarks=[dict(id='cap_center', position_mm=[0, 0, 2], high_anchor_tolerance_mm=.001, tolerance_mm=.001)])))

    def test_undeclared_cap_fails_declared_cap_excludes_distance_and_landmark(self):
        plain = audit_high(self.contract, self.low, lambda _: self.high)
        self.assertGreater(plain['high_to_low']['max_mm'], .9)
        self.assertEqual(plain['features'][0]['status'], 'fail')
        declared = dict(self.contract, covered_regions=[self.declaration])
        result = audit_high(declared, self.low, lambda _: self.high)
        self.assertLess(result['high_to_low']['max_mm'], 1e-12)
        self.assertEqual(result['features'][0]['status'], 'excluded_covered')
        self.assertEqual(result['covered_regions']['excluded_triangles'], 16)
        self.assertAlmostEqual(result['covered_regions']['excluded_area_m2'], surface_areas(self.high)[32:].sum())
        self.assertTrue(all(c['status'] == 'pass' for c in result['checks']))

    def test_shared_boundary_and_undeclared_side_remain_checked(self):
        coverage = CoveredRegions(self.high, [self.declaration])
        self.assertFalse(coverage.vertex_mask[16:32].any())
        self.assertTrue(coverage.vertex_mask[32])
        self.assertEqual(coverage.hull_regions([[.001, 0, .002]]), [])
        damaged = copy.deepcopy(self.low)
        damaged['vertices'][0, 0] += .001
        result = audit_high(dict(self.contract, covered_regions=[self.declaration]), damaged, lambda _: self.high)
        self.assertGreater(result['high_to_low']['max_mm'], .001)
        self.assertEqual(result['checks'][0]['status'], 'fail')

    def test_group_label_and_box_select_same_cap_union_not_double_counted(self):
        group = dict(self.declaration, id='group', region=dict(vertex_group=dict(name='cap', min_weight=.5)))
        label = dict(self.declaration, id='label', region=dict(label=dict(attribute='region', values=[1])))
        result = CoveredRegions(self.high, [self.declaration, group, label])
        self.assertEqual(result.report['excluded_triangles'], 16)
        self.assertEqual([r['excluded_triangles'] for r in result.report['regions']], [16, 16, 16])
        self.assertAlmostEqual(result.report['excluded_area_m2'], result.report['regions'][0]['excluded_area_m2'])

    def test_distance_rule_has_conservative_complete_triangle_bound(self):
        cap = dict(vertices=self.high['vertices'], indices=self.high['indices'][32:])
        rule = dict(self.declaration, region=dict(distance_to_covering_mesh=dict(mesh='cover.npz', max_distance_m=1e-10)))
        coverage = CoveredRegions(self.high, [rule], lambda path: cap)
        self.assertEqual(coverage.report['excluded_triangles'], 16)
        # Three corner hits around a large covering hole cannot excuse its interior.
        triangle = dict(vertices=np.array([[0., 0., 0.], [10., 0., 0.], [0., 10., 0.]]), indices=np.array([[0, 1, 2]]))
        fragments = np.concatenate([np.array([p, p+[.01, 0, 0], p+[0, .01, 0]]) for p in triangle['vertices']])
        cover = dict(vertices=fragments, indices=np.arange(9).reshape(-1, 3))
        with self.assertRaisesRegex(ValueError, 'no complete high triangles'):
            CoveredRegions(triangle, [rule], lambda path: cover)

    def test_partial_box_does_not_select_by_centroid(self):
        bad = dict(self.declaration, region=dict(box_m=[[-.0008, -.0008, .002], [.0008, .0008, .002]]))
        with self.assertRaisesRegex(ValueError, 'no complete high triangles'):
            CoveredRegions(self.high, [bad])

    def test_reason_required_and_unknown_selector_rejected(self):
        with self.assertRaises(ValueError):
            CoveredRegions(self.high, [dict(id='bad', region=self.declaration['region'])])
        with self.assertRaises(ValueError):
            CoveredRegions(self.high, [dict(self.declaration, region=dict(whole=True))])

    def test_coverage_never_excuses_low_projection_miss(self):
        mesh = two_quads()
        def change(spec):
            high = dict(vertices=np.vstack((mesh['vertices'], [[.1, 0, .001], [.11, 0, .001], [.1, .01, .001]])),
                        indices=np.vstack((mesh['indices'], [8, 9, 10])), attr_region=np.array([0, 0, 0, 0, 1]))
            path = Path(spec['mesh']).with_name('high.npz')
            np.savez_compressed(path, **high)
            spec.update(high_mesh=str(path), covered_regions=[dict(id='cap', covering_piece='head', region=dict(label=dict(attribute='region', values=[1])))])
            np.save(spec['texture_sets'][0]['bake']['hits']['path'], np.zeros((64, 64)))
        result = run_fixture('covered-high-low-miss', mesh, material_sets(), change)
        self.assertEqual(result['geometry']['covered_regions']['excluded_triangles'], 1)
        self.assertEqual(next(c for c in result['checks'] if c['check'] == 'bake.projection_hits')['status'], 'fail')
        self.assertFalse(result['painting_allowed'])

    def test_partial_thickness_keeps_visible_surface_witness(self):
        vertices = np.array([[-2., -2., 0.], [2., -2., 0.], [0., 2., 0.],
                             [-2., -2., 1.], [2., -2., 1.], [0., 2., 1.]]) / 1000
        high = dict(vertices=vertices, indices=np.array([[0, 1, 2], [3, 4, 5]]), attr_region=np.array([0, 1]))
        low = dict(vertices=vertices[:3].copy(), indices=np.array([[0, 1, 2]]))
        spec = dict(high_mesh='high', covered_regions=[dict(id='top', reason='Covered by outer layer', region=dict(label=dict(attribute='region', values=[1])))],
                    preservation=dict(distance_mm={k:.001 for k in ('p50_mm', 'p95_mm', 'p99_mm', 'max_mm')},
                        features=dict(thin_parts=[dict(id='skin', segments_mm=[[[0, 0, -1], [0, 0, 2]]], min_thickness_mm=.9, max_thickness_mm=1.1)])))
        result = audit_high(spec, low, lambda _: high)
        self.assertEqual(result['features'][0]['status'], 'pass')
        self.assertEqual(len(result['features'][0]['retained_surface_witnesses']), 1)
        low['vertices'][:, 2] -= .001
        result = audit_high(spec, low, lambda _: high)
        self.assertEqual(result['features'][0]['status'], 'fail')


class IntersectionClassTests(unittest.TestCase):
    def setUp(self):
        self.a = np.array([[0., 0., 0.], [2., 0., 0.], [0., 2., 0.]])
        self.b = np.array([[.5, .5, -1], [.5, .5, 1], [1.4, .5, 0]])

    def audit(self, b, covered=None, exact=False):
        v, t = np.vstack((self.a, b)), np.array([[0, 1, 2], [3, 4, 5]])
        return intersection_audit(v, t, aabb_candidates(v, t, 1e-6), 1e-6, covered, exact)

    def test_visible_crossing_fails_and_exact_verifier_confirms(self):
        result = self.audit(self.b, exact=True)
        self.assertEqual(result['failing_pairs'], 1)
        self.assertTrue(result['pairs'][0]['exact_verification']['confirmed'])

    def test_declared_crossing_reported_without_failure(self):
        high = dict(vertices=self.a/1000, indices=np.array([[0, 1, 2]]), attr_hidden=np.array([1]))
        region = dict(id='inside', reason='Covered by lining', region=dict(label=dict(attribute='hidden', values=[1])))
        covered = CoveredRegions(high, [region])
        result = self.audit(self.b, covered)
        self.assertEqual(result['covered_crossing_pairs'], 1)
        self.assertEqual(result['failing_pairs'], 0)
        self.assertEqual(result['pairs'][0]['covered_regions'], ['inside'])

    def test_crossing_inside_construction_zone_reported_without_failure(self):
        v, t = np.vstack((self.a, self.b)), np.array([[0, 1, 2], [3, 4, 5]])
        zone = dict(id='eye_socket_l', box_m=[[0, 0, -0.001], [0.002, 0.002, 0.001]])
        result = intersection_audit(v, t, aabb_candidates(v, t, 1e-6), 1e-6, zones=[zone])
        self.assertEqual((result['zone_crossing_pairs'], result['failing_pairs']), (1, 0))
        self.assertEqual(result['pairs'][0]['construction_zones'], ['eye_socket_l'])

    def test_crossing_leaving_construction_zone_still_fails(self):
        v, t = np.vstack((self.a, self.b)), np.array([[0, 1, 2], [3, 4, 5]])
        zone = dict(id='small', box_m=[[0, 0, -0.001], [0.0008, 0.002, 0.001]])     # the segment runs x 0.5-1.4 mm
        result = intersection_audit(v, t, aabb_candidates(v, t, 1e-6), 1e-6, zones=[zone])
        self.assertEqual((result['zone_crossing_pairs'], result['failing_pairs']), (0, 1))

    def test_coplanar_fan_overlap_reported_tilted_shared_vertex_crossing_fails(self):
        a = np.array([[0., 0., 0.], [2., 0., 0.], [0., 2., 0.]])
        for tilt, expected in ((0.02, 'fan_overlap'), (0.6, 'visible_crossing')):
            v = np.vstack((a, [[2., 1., tilt], [1., 2., -tilt]]))
            t = np.array([[0, 1, 2], [0, 3, 4]])
            result = intersection_audit(v, t, aabb_candidates(v, t, 1e-6), 1e-6, fan_normal_dot=0.985)
            crossings = [h for h in result['pairs'] if h['kind'] == 'crossing']
            self.assertEqual([h['class'] for h in crossings], [expected])
            self.assertEqual(result['failing_pairs'], int(expected == 'visible_crossing'))
            gated = intersection_audit(v, t, aabb_candidates(v, t, 1e-6), 1e-6)       # without the option: gated as before
            self.assertEqual(gated['failing_pairs'], 1)

    def test_orientation_and_fan_options_are_validated(self):
        spec = {'schema': 'preservation/1', 'units': {'coordinate_space': 'Blender world Z-up', 'meters_per_unit': 1},
                'high': {'objects': ['H']}, 'low': {'objects': ['L']},
                'features': {g: [] for g in ('openings', 'layers', 'thin_parts', 'landmarks', 'protected_neighbors')},
                'review': {'views': [{}], 'color_max_mm': 10}, 'sampling': {'barycentric': [[1/3, 1/3, 1/3]]},
                'tolerances': {k: 0 for k in ('non_manifold_edges', 'inconsistent_winding_edges', 'multi_fan_vertices', 'zero_area_faces',
                                              'flipped_faces', 'self_intersection_pairs')} | {'distance': {'p50_mm': 1, 'p95_mm': 1, 'p99_mm': 1, 'max_mm': 1}}}
        validate_spec(dict(spec, orientation={'method': 'ray_parity', 'rays': 5}, intersections={'fan_overlaps': 'report', 'fan_normal_dot': 0.985}))
        for bad in ({'orientation': {'method': 'nearest_high'}}, {'orientation': {'method': 'ray_parity', 'rays': 4}},
                    {'intersections': {'fan_overlaps': 'report', 'fan_normal_dot': 0.5}}, {'intersections': {'fan_overlaps': 'ignore'}}):
            with self.assertRaises(ValueError):
                validate_spec(dict(spec, **bad))

    def test_construction_zones_need_id_reason_and_ordered_box(self):
        good = dict(id='mouth', reason='MetaHuman mouth bag', box_m=[[0, 0, 0], [1, 1, 1]])
        validate_zones([good])
        for bad in ([good, dict(good)], [dict(good, reason=' ')], [dict(good, box_m=[[1, 0, 0], [0, 1, 1]])], [dict(good, box_m=[0, 1])]):
            with self.assertRaises(ValueError):
                validate_zones(bad)

    def test_crossing_outside_declared_surface_still_fails(self):
        high = dict(vertices=(self.a+[10, 0, 0])/1000, indices=np.array([[0, 1, 2]]), attr_hidden=np.array([1]))
        region = dict(id='elsewhere', reason='Covered elsewhere', region=dict(label=dict(attribute='hidden', values=[1])))
        self.assertEqual(self.audit(self.b, CoveredRegions(high, [region]))['failing_pairs'], 1)

    def test_covered_crossing_spans_multiple_high_triangles(self):
        vertices = np.vstack((self.a, (self.a[0]+self.a[1])/2, (self.a[1]+self.a[2])/2, (self.a[2]+self.a[0])/2))
        high = dict(vertices=vertices/1000, indices=np.array([[0, 3, 5], [3, 1, 4], [5, 4, 2], [3, 4, 5]]), attr_hidden=np.ones(4))
        region = dict(id='inside', reason='Covered by lining', region=dict(label=dict(attribute='hidden', values=[1])))
        self.assertEqual(self.audit(self.b, CoveredRegions(high, [region]))['covered_crossing_pairs'], 1)
        high['attr_hidden'][-1] = 0
        self.assertEqual(self.audit(self.b, CoveredRegions(high, [region]))['failing_pairs'], 1)

    def test_crossing_coverage_unions_distinct_declarations(self):
        vertices = np.vstack((self.a, (self.a[0]+self.a[1])/2, (self.a[1]+self.a[2])/2, (self.a[2]+self.a[0])/2))
        high = dict(vertices=vertices/1000, indices=np.array([[0, 3, 5], [3, 1, 4], [5, 4, 2], [3, 4, 5]]), attr_hidden=np.arange(4))
        declarations = [dict(id=str(i), reason='Covered by lining', region=dict(label=dict(attribute='hidden', values=[i]))) for i in range(4)]
        result = self.audit(self.b, CoveredRegions(high, declarations))
        self.assertEqual(result['covered_crossing_pairs'], 1)
        self.assertGreater(len(result['pairs'][0]['covered_regions']), 1)

    def test_surface_tolerance_does_not_expand_spatial_box(self):
        high = dict(vertices=self.a/1000, indices=np.array([[0, 1, 2]]))
        region = dict(id='plane', reason='Covered plane', surface_tolerance_m=.001,
                      region=dict(box_m=[[0, 0, 0], [.002, .002, 0]]))
        covered = CoveredRegions(high, [region])
        self.assertEqual(covered.crossing_regions_mm([[.5, .5, .1], [.8, .5, .1]]), [])
        self.assertEqual(covered.crossing_regions_mm([[.5, .5, 0], [.8, .5, 0]]), ['plane'])

    def test_coplanar_overlap_and_zero_length_contact_are_contacts(self):
        for b in (self.a+[.2, .2, 0], np.array([[0, 0, 0], [-1, 0, 0], [0, -1, 0]]),
                  np.array([[.5, .5, 0], [.5, .5, 1], [1.5, .5, 1]])):
            result = self.audit(b)
            self.assertEqual(result['failing_pairs'], 0)
            self.assertEqual(result['contact_pairs'], 1)

    def test_exact_verifier_disagrees_on_contact_and_parallel_planes(self):
        self.assertFalse(confirm_crossing(self.a, self.a+[.1, .1, 0])['confirmed'])
        b = np.array([[.5, .5, 0], [.5, .5, 1], [1.5, .5, 1]])
        self.assertFalse(confirm_crossing(self.a, b)['confirmed'])


class BlenderIntegrationTests(unittest.TestCase):
    def test_private_blender_preservation_and_export_contracts(self):
        blender = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
        if not blender.exists():
            self.skipTest('Blender unavailable; set PREPAINT_BLENDER for extraction and A0 integration')
        folder = OUT/'blender-preservation'
        runtime = folder/'runtime'
        runtime.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, TEMP=str(runtime), TMP=str(runtime), BLENDER_USER_CONFIG=str(runtime),
                   BLENDER_USER_SCRIPTS=str(runtime), BLENDER_USER_DATAFILES=str(runtime),
                   BLENDER_USER_EXTENSIONS=str(runtime), PYTHONDONTWRITEBYTECODE='1')
        command = [str(blender), '-b', '--factory-startup', '--python-exit-code', '2', '--python',
                   str(Path(__file__).with_name('blender_preservation_checks.py')), '--', str(folder)]
        process = subprocess.run(command, capture_output=True, text=True, timeout=180, env=env)
        (folder/'blender.log').write_text(process.stdout+process.stderr, encoding='utf8')
        self.assertEqual(process.returncode, 0, (process.stdout+process.stderr)[-8000:])


if __name__ == '__main__':
    unittest.main()
