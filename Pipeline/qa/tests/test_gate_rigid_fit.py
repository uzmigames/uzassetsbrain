import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import json  # noqa: E402
import tempfile  # noqa: E402
import unittest.mock  # noqa: E402

import gate_rigid_fit  # noqa: E402
import uzsource  # noqa: E402
from gate_rigid_fit import (conform_inputs, file_sha256, instance_masks, judge, judge_conform,  # noqa: E402
                            polygon_edges, similarity_fit)


def meta(modifiers=(), shape_keys=(), faces='same'):
    side = {'shape_keys': list(shape_keys), 'parent': None, 'constraints': [], 'modifiers': [], 'faces_sha256': 'same'}
    return {'source': dict(side), 'placed': dict(side, modifiers=list(modifiers), faces_sha256=faces)}


def rotation(axis, degrees):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    a = np.radians(degrees)
    k = np.array([[0, -axis[2], axis[1]], [axis[2], 0, -axis[0]], [-axis[1], axis[0], 0]])
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


class RigidFitCase(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(7)
        self.source = rng.normal(scale=0.2, size=(2000, 3))
        self.R = rotation([0.3, 1.0, 0.2], 37)
        self.placed = 1.08 * self.source @ self.R.T + np.array([0.01, -0.4, 1.1])

    def test_similarity_recovers_transform(self):
        scale, R, t, sign = similarity_fit(self.source, self.placed)
        self.assertAlmostEqual(scale, 1.08, places=9)
        self.assertTrue(np.allclose(R, self.R))
        self.assertEqual(sign, 1.0)

    def test_rigid_placement_passes(self):
        verdict = judge(self.source, self.placed, meta(), 0.05)
        self.assertEqual(verdict['status'], 'pass', verdict['failures'])
        self.assertLess(verdict['residual_mm']['max'], 1e-6)

    def test_local_deformation_fails(self):
        bent = self.placed.copy()
        bent[:40] += np.array([0.0, 0.0, 0.002])      # a 2 mm push, the size of a shrinkwrap clearance
        verdict = judge(self.source, bent, meta(), 0.05)
        self.assertEqual(verdict['status'], 'fail')
        self.assertIn('not a rigid placement', verdict['failures'][0])

    def test_deforming_modifier_and_shape_keys_fail(self):
        verdict = judge(self.source, self.placed, meta(modifiers=['SURFACE_DEFORM', 'WEIGHTED_NORMAL']), 0.05)
        self.assertEqual(verdict['failures'], ["placed: deforming modifiers ['SURFACE_DEFORM']"])
        verdict = judge(self.source, self.placed, meta(shape_keys=['pose']), 0.05)
        self.assertEqual(verdict['status'], 'fail')

    def test_mirror_fails(self):
        mirrored = self.placed * np.array([-1.0, 1.0, 1.0])
        self.assertEqual(judge(self.source, mirrored, meta(), 0.05)['status'], 'fail')

    def test_coverage_cut_with_index_map(self):
        keep = np.arange(0, 2000, 3)
        verdict = judge(self.source, self.placed[keep], meta(faces='cut'), 0.05, index_map=keep)
        self.assertEqual(verdict['status'], 'pass')
        with self.assertRaises(ValueError):
            judge(self.source, self.placed[keep], meta(faces='cut'), 0.05)


def pair_source():
    """Two separate quad strips (a generated pair): left at x>0, right at x<0, as loops/starts of 4-vertex faces."""
    rng = np.random.default_rng(3)
    side = rng.normal(scale=0.03, size=(400, 3))
    source = np.vstack([side + [0.35, 0, 1.0], side * [-1, 1, 1] + [-0.35, 0, 1.0]])
    quads = [[i, i + 1, i + 2, i + 3] for i in range(0, 397, 1)]
    loops = np.array([v + off for off in (0, 400) for q in quads for v in q], np.int32)
    starts = np.arange(0, len(loops), 4, dtype=np.int32)
    return source, loops, starts


SPEC = {'schema': 'rigid-fit-instances-v1',
        'instances': [{'name': 'hand_l', 'axis': 'x', 'min': 0.0}, {'name': 'hand_r', 'axis': 'x', 'max': 0.0}]}


class InstanceCase(unittest.TestCase):
    def setUp(self):
        self.source, self.loops, self.starts = pair_source()
        self.masks = instance_masks(self.source, self.loops, self.starts, SPEC)
        left, right = self.masks[0][1], self.masks[1][1]
        self.placed = self.source.copy()
        self.placed[left] = 1.02 * self.source[left] @ rotation([0, 1, 0], 12).T + [0.02, 0.01, -0.03]
        self.placed[right] = 1.02 * self.source[right] @ rotation([0, 1, 0], -15).T + [-0.01, 0.0, -0.02]

    def test_partition_by_whole_components(self):
        self.assertEqual([m.sum() for _, m in self.masks], [400, 400])
        self.assertTrue(self.masks[0][1][:400].all())

    def test_each_side_placed_rigidly_passes_only_with_instances(self):
        self.assertEqual(judge(self.source, self.placed, meta(), 0.05)['status'], 'fail')
        verdict = judge(self.source, self.placed, meta(), 0.05, instances=self.masks)
        self.assertEqual(verdict['status'], 'pass', verdict['failures'])
        self.assertEqual([i['name'] for i in verdict['instances']], ['hand_l', 'hand_r'])

    def test_deforming_one_instance_fails(self):
        bent = self.placed.copy()
        bent[400:420] += [0.0, 0.0, 0.002]
        verdict = judge(self.source, bent, meta(), 0.05, instances=self.masks)
        self.assertEqual(verdict['status'], 'fail')
        self.assertIn('instance hand_r', verdict['failures'][0])

    def test_mirrored_instance_fails(self):
        mirrored = self.placed.copy()
        mirrored[:400] = self.placed[:400] * [-1, 1, 1]
        self.assertIn('mirrored', ' '.join(judge(self.source, mirrored, meta(), 0.05, instances=self.masks)['failures']))

    def test_bad_specs_refused(self):
        with self.assertRaises(ValueError):            # a component left unassigned
            instance_masks(self.source, self.loops, self.starts, {'instances': [SPEC['instances'][0], dict(SPEC['instances'][1], max=-1.0)]})
        with self.assertRaises(ValueError):            # overlapping ranges
            instance_masks(self.source, self.loops, self.starts, {'instances': [SPEC['instances'][0], {'name': 'all', 'axis': 'x'}]})




def grid(n=20, size=0.4):
    """A flat n x n quad grid in metres: vertices, loop vertex indices and polygon loop starts."""
    xs = np.linspace(0, size, n)
    verts = np.array([[x, 0.0, z] for z in xs for x in xs])
    loops, starts = [], []
    for r in range(n - 1):
        for c in range(n - 1):
            a = r * n + c
            starts.append(len(loops))
            loops += [a, a + 1, a + n + 1, a + n]
    return verts, np.array(loops, np.int32), np.array(starts, np.int32)


class ConformCase(unittest.TestCase):
    def setUp(self):
        self.base, self.loops, self.starts = grid()
        side = {'shape_keys': [], 'parent': None, 'constraints': [], 'modifiers': [], 'faces_sha256': 'f', 'uv_sha256': 'u'}
        self.meta = {'source': dict(side), 'placed': dict(side)}

    def bent(self, degrees):
        """The grid folded about the hinge line x = 0.2 m (along z), the way a sleeve follows a rotated arm."""
        out = self.base.copy()
        far = out[:, 0] > 0.2
        rot = rotation([0, 0, 1], degrees)
        pivot = np.array([0.2, 0.0, 0.0])
        out[far] = (out[far] - pivot) @ rot.T + pivot
        return out

    def test_edges_of_quads(self):
        edges = polygon_edges(*grid(3)[1:])
        self.assertEqual(len(edges), 12)

    def test_bounded_bend_passes(self):
        verdict = judge_conform(self.base, self.bent(12), self.meta, self.loops, self.starts, 5.0)
        self.assertEqual(verdict['status'], 'pass', verdict['failures'])
        self.assertEqual(verdict['mode'], 'conform')
        self.assertGreater(verdict['moved_mm']['max'], 10.0)

    def test_tear_fails(self):
        torn = self.base.copy()
        torn[150] += [0.0, 0.0, 0.02]
        verdict = judge_conform(self.base, torn, self.meta, self.loops, self.starts, 5.0)
        self.assertEqual(verdict['status'], 'fail')
        self.assertIn('tore or stretched', ' '.join(verdict['failures']))

    def test_uv_change_and_modifier_fail(self):
        meta = {'source': self.meta['source'], 'placed': dict(self.meta['placed'], uv_sha256='other', modifiers=['SHRINKWRAP'])}
        failures = ' '.join(judge_conform(self.base, self.bent(5), meta, self.loops, self.starts, 5.0)['failures'])
        self.assertIn('UVs', failures)
        self.assertIn('SHRINKWRAP', failures)

    def test_topology_change_refused(self):
        with self.assertRaises(ValueError):
            judge_conform(self.base, self.base[:-1], self.meta, self.loops, self.starts, 5.0)


class ConformInputsCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.source, self.base, self.placed = d / 'source.blend', d / 'base.blend', d / 'fit' / 'placed.blend'
        self.placed.parent.mkdir()
        for path, data in ((self.source, b'src'), (self.base, b'base'), (self.placed, b'placed')):
            path.write_bytes(data)
        self.verdict = d / 'verdict.json'
        self.verdict.write_text(json.dumps({'status': 'pass', 'placed': {'file_sha256': file_sha256(self.base), 'object': 'Mesh_0'},
                                            'source': {'file_sha256': file_sha256(self.source)}}))
        self.report = d / 'report.json'
        self.report.write_text(json.dumps({'status': 'pass', 'garments': {'tunic': {'source': str(self.base), 'object': 'Mesh_0'}}}))
        self.spec = self.placed.parent / 'conform.json'
        self.write_spec()

    def tearDown(self):
        self.tmp.cleanup()

    def write_spec(self, **changes):
        spec = {'schema': 'garment-conform-fit-v1', 'base': str(self.base), 'base_object': 'Mesh_0',
                'base_verdict': str(self.verdict), 'report': str(self.report), 'garment': 'tunic',
                'owner_quote': 'A-pose do MetaHuman (Recomendado)', **changes}
        self.spec.write_text(json.dumps(spec))

    def test_linked_inputs_accepted(self):
        base, obj, record = conform_inputs(self.spec, self.source, self.placed)
        self.assertEqual((base, obj), (self.base.resolve(), 'Mesh_0'))
        self.assertEqual(record['base']['file_sha256'], file_sha256(self.base))

    def test_missing_owner_quote_refused(self):
        self.write_spec(owner_quote='')
        with self.assertRaises(ValueError):
            conform_inputs(self.spec, self.source, self.placed)

    def test_base_from_another_source_refused(self):
        self.source.write_bytes(b'another source')
        with self.assertRaises(ValueError):
            conform_inputs(self.spec, self.source, self.placed)

    def test_failed_report_or_other_garment_refused(self):
        self.write_spec(garment='mantle')
        with self.assertRaises(ValueError):
            conform_inputs(self.spec, self.source, self.placed)
        self.write_spec()
        self.report.write_text(json.dumps({'status': 'fail', 'garments': {'tunic': {'source': str(self.base), 'object': 'Mesh_0'}}}))
        with self.assertRaises(ValueError):
            conform_inputs(self.spec, self.source, self.placed)

    def test_base_not_rigid_refused(self):
        self.verdict.write_text(json.dumps({'status': 'pass', 'mode': 'conform', 'placed': {'file_sha256': file_sha256(self.base), 'object': 'Mesh_0'},
                                            'source': {'file_sha256': file_sha256(self.source)}}))
        with self.assertRaises(ValueError):
            conform_inputs(self.spec, self.source, self.placed)


def ball(name, at, seed):
    """An open cloud of triangles that no turn brings back onto itself."""
    points = np.random.default_rng(seed).normal(scale=0.1, size=(300, 3))
    corners = np.arange(300, dtype=np.uint32)
    return {'name': name, 'positions': points + at, 'corners': corners, 'uv': [{'name': 'UVMap', 'values': np.zeros((300, 2))}]}


def scene(meshes):
    return {'name': 'made', 'materials': [], 'bones': [], 'clips': [], 'meshes': meshes}


class CompositeSourceCase(unittest.TestCase):
    """A composite source has one object per component and no object of the recipe's single name."""

    def run_gate(self, mode):
        parts = [ball('Chest__000', (0, 0, 0), 1), ball('Gloves__000', (-1, 0, 0), 2), ball('Gloves__001', (1, 0, 0), 3)]
        placed = [dict(p) for p in parts]
        placed[0]['positions'] = parts[0]['positions'] + (0, 0, 0.5)
        placed[1]['positions'] = (parts[1]['positions'] + (1, 0, 0)) @ rotation((0, 0, 1), 17).T + (-0.8, 0.1, 0.2)
        placed[2]['positions'] = (parts[2]['positions'] - (1, 0, 0)) * 0.9 + (1, 0, 0)
        if mode == 'deform':
            placed[2]['positions'][0, 0] += 0.05
        if mode == 'missing':
            placed.pop()
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            uzsource.write(tmp / 'source.uzsource', scene(parts))
            uzsource.write(tmp / 'placed.uzsource', scene(placed))
            code = gate_rigid_fit.main(['--source', str(tmp / 'source.uzsource'), '--source-object', 'Mesh_0',
                                        '--placed', str(tmp / 'placed.uzsource'), '--placed-object', 'Mesh_0',
                                        '--output', str(tmp / 'verdict.json')])
            verdict = json.loads((tmp / 'verdict.json').read_text()) if (tmp / 'verdict.json').exists() else None
        return code, verdict

    def test_each_component_placed_rigidly_passes(self):
        code, verdict = self.run_gate('rigid')
        self.assertEqual(code, 0)
        self.assertEqual([i['name'] for i in verdict['instances']], ['Chest__000', 'Gloves__000', 'Gloves__001'])
        self.assertAlmostEqual(verdict['instances'][2]['uniform_scale'], 0.9, places=6)

    def test_deformed_component_fails_and_missing_component_is_refused(self):
        code, verdict = self.run_gate('deform')
        self.assertEqual(code, 1)
        self.assertTrue(any('Gloves__001' in f for f in verdict['failures']))
        code, verdict = self.run_gate('missing')
        self.assertEqual((code, verdict), (2, None))


class BlendCase(unittest.TestCase):
    """A .blend is read by UzToolbox; what the reader refuses is an input error, never a pass."""

    def judge(self, name):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'part.blend'          # what it holds is said by the patched reader
            file.write_bytes(b'BLENDER')
            code = gate_rigid_fit.main(['--source', str(file), '--source-object', name, '--placed', str(file),
                                        '--placed-object', name, '--output', str(Path(tmp) / 'verdict.json')])
        return code

    def test_refused_file_is_an_input_error(self):
        with unittest.mock.patch.object(gate_rigid_fit.blend, 'read', side_effect=RuntimeError('import.blend: shape keys')):
            self.assertEqual(self.judge('Any'), 2)

    def test_parent_and_modifier_of_the_report_fail(self):
        mesh = dict(ball('Part', (0, 0, 0), 1), node='Part')
        for lines, facts, code in (([], {}, 0), ([], {'parent': 'Empty'}, 1),
                                   (['object Part: modifier Bend (old) (type 7), not applied'], {}, 1),
                                   (['object Other: modifier Bend (type 7), not applied'], {}, 0)):
            made = dict(scene([mesh]), not_carried=lines), {'objects': [{'name': 'Part', **facts}]}
            with unittest.mock.patch.object(gate_rigid_fit.blend, 'read', return_value=made):
                self.assertEqual(self.judge('Part'), code, (lines, facts))


if __name__ == '__main__':
    unittest.main()
