"""Numerical regressions; all generated evidence remains under the private test dir."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
import uuid

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'Pipeline/qa'))
import gate_prepaint as gate
TEST_OUTPUT = Path(os.environ.get('QA_TEST_OUTPUT', ROOT / '_tmp/gates/tests')) / uuid.uuid4().hex


def tearDownModule():
    shutil.rmtree(TEST_OUTPUT, ignore_errors=True)


def quad(size=.01, span=.6):
    vertices = np.array([[0, 0, 0], [size, 0, 0], [size, size, 0], [0, size, 0]], float)
    indices = np.array([[0, 1, 2], [0, 2, 3]], np.int32)
    coords = np.array([[.2, .2], [.2+span, .2], [.2+span, .2+span], [.2, .2+span]])
    return dict(vertices=vertices, indices=indices, uv=coords[indices],
                normals=np.tile([0., 0., 1.], (2, 3, 1)),
                tangents=np.tile([1., 0., 0.], (2, 3, 1)),
                bitangent_sign=np.ones((2, 3)), basis=np.array('MikkTSpace'))


class UVTests(unittest.TestCase):
    def test_known_density_quad(self):
        audit = gate.uv_audit(quad(), 64)
        self.assertAlmostEqual(audit['result']['texel_density_global_px_cm'], 38.4, places=6)
        self.assertEqual(len(np.unique(audit['islands'])), 1)
        self.assertEqual(audit['result']['exact_overlap_pairs'], 0)

    def test_two_overlapping_islands(self):
        mesh = quad()
        mesh['indices'] = np.array([[0, 1, 2], [1, 2, 3]])
        mesh['uv'][1] = mesh['uv'][0]
        audit = gate.uv_audit(mesh, 64)
        self.assertEqual(audit['result']['exact_overlap_pairs'], 1)
        self.assertAlmostEqual(audit['result']['exact_overlap_area'], .18)
        self.assertEqual(len(np.unique(audit['islands'])), 2)

    def test_declared_stack_shares_padding_footprint(self):
        mesh = quad()
        mesh['indices'] = np.array([[0, 1, 2], [1, 2, 3]])
        mesh['uv'][1] = mesh['uv'][0]
        audit = gate.uv_audit(mesh, 64)
        self.assertEqual(gate.stack_padding(audit, []), 0)
        self.assertGreater(gate.stack_padding(audit, [{0, 1}]), 0)

    def test_adjacent_fold_is_not_skipped(self):
        mesh = quad()
        mesh['uv'][1, 2] = (.6, .4)
        self.assertGreater(gate.uv_audit(mesh, 64)['result']['exact_overlap_pairs'], 0)

    def test_uv_corner_pairs_not_column_sort(self):
        mesh = quad()
        mesh['uv'][1] = mesh['uv'][1, [0, 2, 1]]
        self.assertEqual(gate.uv_audit(mesh, 64)['result']['uv_flipped_triangles'], 1)

    def test_density_scales_with_physical_size(self):
        self.assertAlmostEqual(gate.uv_audit(quad(size=.02), 64)['result']['texel_density_global_px_cm'], 19.2)

    def test_anisotropy_nonuniform_scale(self):
        mesh = quad()
        mesh['vertices'][:, 0] *= 4
        self.assertAlmostEqual(gate.uv_audit(mesh, 64)['result']['anisotropy_area_weighted_p50_p90_p95_p99'][1], 4)

    def test_zero_area_partial(self):
        mesh = quad()
        mesh['uv'][1, 2] = mesh['uv'][1, 0]
        self.assertEqual(gate.uv_audit(mesh, 64)['result']['uv_zero_area_triangles'], 1)

    def test_subpixel_surface_is_edge_ring_not_miss(self):
        mesh = quad(span=.0001)
        center, covered = gate.coverage(mesh, 64)
        self.assertEqual(int(center.sum()), 0)
        self.assertGreater(int(covered.sum()), 0)

    def test_bad_finite_data_rejected(self):
        mesh = quad()
        mesh['uv'][0, 0, 0] = np.nan
        with self.assertRaises(ValueError):
            gate.uv_audit(mesh, 64)


class BakeTests(unittest.TestCase):
    def test_dark_contact_hit_not_miss(self):
        ao = np.array([[0., .01, 1.]])
        hit = np.array([[True, True, False]])
        result = gate.classify_ao(ao, hit, np.ones_like(hit), .02)
        self.assertEqual(result['dark_hit_occlusion'].sum(), 2)
        self.assertEqual(result['projection_miss'].sum(), 1)
        self.assertEqual(result['dark_miss'].sum(), 0)

    def test_zero_ao_miss_vs_contact(self):
        result = gate.classify_ao(np.zeros((2, 2)), np.eye(2, dtype=bool), np.ones((2, 2), bool), .02)
        self.assertEqual(result['dark_miss'].sum(), 2)
        self.assertEqual(result['dark_hit_occlusion'].sum(), 2)

    def test_padding_darkness_not_classified(self):
        center = np.array([[True, False]])
        result = gate.classify_ao(np.zeros((1, 2)), np.zeros((1, 2), bool), center, .02)
        self.assertEqual(result['projection_miss'].sum(), 1)

    def test_black_normal_invalid_neutral_valid(self):
        normal = np.array([[[0., 0., 0.], [.5, .5, 1.]]])
        result, _ = gate.normal_sanity(normal, np.ones((1, 2), bool), .02)
        self.assertEqual(result['invalid_texels'], 1)

    def test_corner_basis_zero_and_mirrored(self):
        mesh = quad()
        mesh['bitangent_sign'][0] = -1
        report, _ = gate.basis_audit(mesh)
        self.assertEqual(report['bad_corners'], 0)
        self.assertEqual(report['negative_handed_corners'], 3)
        mesh['normals'][1, 0] = 0
        self.assertGreater(gate.basis_audit(mesh)[0]['bad_corners'], 0)

    def test_seam_rotation_decodes_same_world_normal(self):
        mesh = quad(span=.25)
        mesh['uv'][1] += [.45, .2]
        mesh['tangents'][1] = [0, 1, 0]
        normal = np.zeros((64, 64, 3)) + [.8, .5, .9]
        normal[20:, 40:] = [.5, .2, .9]
        spec = dict(green='+Y', smooth_edge_degrees=1, max_samples_per_edge=32, max_degrees=1)
        report, _ = gate.seam_continuity(mesh, normal, np.ones((64, 64), bool), spec)
        self.assertGreater(report['samples'], 0)
        self.assertEqual(report['bad_samples'], 0)
        spec['green'] = '-Y'
        report, _ = gate.seam_continuity(mesh, normal, np.ones((64, 64), bool), spec)
        self.assertGreater(report['bad_samples'], 0)


    def test_seam_samples_step_inward_to_a_baked_texel(self):
        mesh = quad(span=.25)
        mesh['uv'][1] += [.45, .2]
        mesh['tangents'][1] = [0, 1, 0]
        normal = np.zeros((64, 64, 3)) + [.8, .5, .9]
        normal[20:, 40:] = [.5, .2, .9]
        spec = dict(green='+Y', smooth_edge_degrees=1, max_samples_per_edge=32, max_degrees=1)
        full = gate.seam_continuity(mesh, normal, np.ones((64, 64), bool), spec)[0]
        hits = np.ones((64, 64), bool)
        for face in range(len(mesh['indices'])):                      # clear the texels touching every edge
            for a, b in ((0, 1), (1, 2), (2, 0)):
                for t in np.linspace(0, 1, 200):
                    x, y = np.clip(np.floor(((1 - t) * mesh['uv'][face, a] + t * mesh['uv'][face, b]) * 64).astype(int), 0, 63)
                    hits[y, x] = False
        ring = gate.seam_continuity(mesh, normal, hits, spec)[0]
        self.assertEqual((ring['missing_samples'], ring['samples']), (0, full['samples']))
        self.assertGreater(gate.seam_continuity(mesh, normal, np.zeros((64, 64), bool), spec)[0]['missing_samples'], 0)


class ConcealedTests(unittest.TestCase):
    def test_concealed_faces_select_their_texels_only_when_declared(self):
        import numpy as np
        mesh = {'vertices': np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0]], float),
                'indices': np.array([[0, 1, 2], [1, 3, 2]]), 'attr_concealed': np.array([0, 1])}
        labels = np.array([[0, 1], [-1, 1]])
        self.assertFalse(gate.concealed_texels(mesh, labels, {}).any())
        hidden = gate.concealed_texels(mesh, labels, {'concealed': {'attribute': 'concealed', 'values': [1]}})
        self.assertEqual(hidden.tolist(), [[False, True], [False, True]])


class ReceiptTests(unittest.TestCase):
    def test_mesh_or_uv_change_invalidates_bake(self):
        folder = TEST_OUTPUT / 'receipt'
        folder.mkdir(parents=True, exist_ok=True)
        actual = {}
        for role in ['mesh', 'normal', 'hits', 'ao', 'ao_hits', 'raw', 'stages', 'high']:
            path = folder / (role + '.bin')
            path.write_bytes(role.encode())
            actual[role] = path
        receipt = {'schema': 'prepaint-bake-receipt-v1', 'sha256': {k: gate.sha(p) for k, p in actual.items()},
                   'high': {'path': str(actual['high']), 'sha256': gate.sha(actual['high'])}}
        self.assertTrue(gate.verify_receipt(receipt, actual, Path)['matches'])
        actual['mesh'].write_bytes(b'new UV corners')
        self.assertIn('mesh', gate.verify_receipt(receipt, actual, Path)['differences'])

    def test_missing_high_or_stages_blocks(self):
        receipt = {'schema': 'prepaint-bake-receipt-v1', 'sha256': {}}
        result = gate.verify_receipt(receipt, {}, Path)
        self.assertFalse(result['matches'])
        self.assertIn('high_source_missing', result['differences'])
        self.assertIn('stages_missing', result['differences'])


class EndToEndTests(unittest.TestCase):
    def test_complete_evidence_passes_and_diagnostic_never_releases(self):
        folder = TEST_OUTPUT / 'positive'
        folder.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(folder / 'mesh.npz', **quad())
        normal = np.zeros((64, 64, 3), np.float32) + [.5, .5, 1]
        np.save(folder / 'normal.npy', normal)
        np.save(folder / 'raw.npy', normal)
        np.save(folder / 'stages.npy', np.zeros_like(normal))
        np.save(folder / 'hits.npy', np.ones((64, 64), np.float32))
        np.save(folder / 'ao.npy', np.full((64, 64), .01, np.float32))
        (folder / 'high.txt').write_text('Synthetic planar source fixture; normal=+Z')
        paths = dict(mesh=folder/'mesh.npz', normal=folder/'normal.npy', raw=folder/'raw.npy',
                     stages=folder/'stages.npy', hits=folder/'hits.npy', ao_hits=folder/'hits.npy', ao=folder/'ao.npy')
        receipt = dict(schema='prepaint-bake-receipt-v1', sha256={k: gate.sha(p) for k,p in paths.items()},
                       high=dict(path=str(folder/'high.txt'), sha256=gate.sha(folder/'high.txt')),
                       producer='Analytic planar unit-test fixture')
        gate.write_json(folder/'receipt.json', receipt)
        spec = dict(schema='prepaint-spec-v1', piece='synthetic positive', authoring_resolution=64,
                    mesh=str(folder/'mesh.npz'), output=str(folder/'review'), geometry_gate='pass', visual_gate='pass',
                    regions=[dict(name='whole visible plane')],
                    uv=dict(min_density_px_cm=30, max_surface_fraction_below_density=0, anisotropy_p90_max=1.3,
                            anisotropy_over_2_fraction_max=.04, min_occupancy=.3, max_overlap_pairs=0,
                            max_flips=0, max_zero_area=0, delivery_mips=[dict(resolution=64, level=0, min_padding_per_side_px=1)]),
                    bake=dict(normal=dict(path=str(folder/'normal.npy'), row_origin='bottom', basis='MikkTSpace', green='+Y'),
                              hits=dict(path=str(folder/'hits.npy'), row_origin='bottom', min_hit_value=.5, provenance='analytic full-high hit',
                                        cage=dict(extrusion_m=.002), ray=dict(max_distance_m=.004)),
                              ao=dict(path=str(folder/'ao.npy'), row_origin='bottom', same_projection_as_normal=True),
                              raw=dict(path=str(folder/'raw.npy'), row_origin='bottom'),
                              stages=dict(path=str(folder/'stages.npy'), row_origin='bottom'), receipt=str(folder/'receipt.json'),
                              normal_length_tolerance=.03, max_invalid_normal_texels=0, max_miss_texels=0, ao_low_threshold=.02,
                              seams=dict(smooth_edge_degrees=1, max_samples_per_edge=64, max_degrees=20,
                                         max_bad_fraction=.02, max_missing_samples=0)))
        gate.write_json(folder/'spec.json', spec)
        result = gate.run(folder/'spec.json')
        self.assertTrue(result['painting_allowed'], result['checks'])
        spec.update(diagnostic_only=True, output=str(folder/'diagnostic-review'))
        gate.write_json(folder/'diagnostic-spec.json', spec)
        self.assertFalse(gate.run(folder/'diagnostic-spec.json')['painting_allowed'])
        spec.update(output=str(folder/'mip-fail-review'))
        spec['uv']['delivery_mips'] = [dict(resolution=64, level=6, min_padding_per_side_px=1)]
        gate.write_json(folder/'mip-fail-spec.json', spec)
        failed = gate.run(folder/'mip-fail-spec.json')
        self.assertEqual(next(x for x in failed['checks'] if x['check']=='uv.padding')['status'], 'fail')


class BlenderBakeHoleTest(unittest.TestCase):
    def test_shared_baker_detects_hole_in_high(self):
        blender = Path(os.environ.get('UZ_BLENDER') or 'C:/Program Files/Blender Foundation/Blender 5.2/blender.exe')
        if not blender.exists():
            self.skipTest('Blender unavailable; set PREPAINT_BLENDER for actual bake regression')
        output = TEST_OUTPUT / 'blender-hole'
        output.mkdir(parents=True, exist_ok=True)
        command = [str(blender), '-b', '--factory-startup', '--python',
                   str(Path(__file__).with_name('blender_hole_fixture.py')), '--', str(output)]
        runtime = output / 'runtime'
        runtime.mkdir(parents=True, exist_ok=True)
        env = dict(os.environ, TEMP=str(runtime), TMP=str(runtime), BLENDER_USER_CONFIG=str(runtime),
                   BLENDER_USER_SCRIPTS=str(runtime), BLENDER_USER_DATAFILES=str(runtime),
                   BLENDER_USER_EXTENSIONS=str(runtime), PYTHONDONTWRITEBYTECODE='1')
        process = subprocess.run(command, capture_output=True, text=True, timeout=900, env=env)
        (output / 'blender.log').write_text(process.stdout + process.stderr, encoding='utf8')
        self.assertEqual(process.returncode, 0, process.stdout[-4000:] + process.stderr[-4000:])
        evidence = json.loads((output / 'evidence.json').read_text())
        self.assertGreater(evidence['hole']['misses'], 0)
        self.assertGreater(evidence['hole']['hits'], 0)
        self.assertEqual(evidence['full']['misses'], 0)
        self.assertEqual(evidence['full']['ring_counted_as_miss'], 0)


if __name__ == '__main__':
    unittest.main()
