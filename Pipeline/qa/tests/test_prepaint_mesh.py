"""prepaint_mesh.py on a made-up scene: three sorts of faces, weights, labels."""
import shutil
import sys
import unittest
from pathlib import Path

import numpy as np

QA = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(QA), str(QA.parent / 'scene')]
import gate_prepaint  # noqa: E402
import prepaint_mesh  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

OUT = QA.parents[1] / '_tmp/test_prepaint_mesh'
# A triangle, a flat quad, and a quad whose first corner lies behind the line of its neighbours, so that the usual cut would fold it.
POINTS = np.array([[0, 0, 0], [1, 0, 0], [0, 1, 0], [1, 1, 0], [2, 0, 0], [2, 1, 0], [3.8, .5, 0], [3, 0, 0], [4, .5, 0], [3, 1, 0]], float)
CORNERS = np.array([0, 1, 2, 1, 4, 5, 3, 7, 8, 9, 6], np.uint32)


def scene(**more):
    uv = POINTS[CORNERS][:, :2] / 5
    uv[:3, 0] = .5 - uv[:3, 0]                                      # the triangle is mirrored in the UV
    mesh = {'name': 'Low', 'node': 'Low', 'positions': POINTS, 'corners': CORNERS, 'face_sizes': np.array([3, 4, 4], np.uint32),
            'vertex_normals': np.tile([0., 0, 1], (len(POINTS), 1)), 'uv': [{'name': 'UVMap', 'values': uv}],
            'attributes': [{'name': 'id_layer', 'domain': 'face', 'values': np.array([5, 6, 7], np.int32)}]} | more
    return {'schema': 'uzasset.source/2', 'name': 'low', 'units': 'metres', 'frame': 'z_up', 'materials': [], 'bones': [], 'clips': [], 'meshes': [mesh]}


class PrepaintMeshTest(unittest.TestCase):
    def setUp(self):
        try:
            toolbox.program('import.fbx')
        except FileNotFoundError as missing:
            self.skipTest(str(missing))
        shutil.rmtree(OUT, ignore_errors=True)
        OUT.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, OUT, True)

    def make(self, document, **more):
        uzsource.write(OUT / 'low.uzsource', document)
        prepaint_mesh.make(OUT / 'low.uzsource', OUT / 'made', **more)
        return gate_prepaint.load_mesh_npz(OUT / 'made/mesh.npz')

    def test_arrays_of_the_gate(self):
        m = self.make(scene(), high=OUT / 'low.uzsource')
        self.assertEqual(m['indices'].tolist(), [[0, 1, 2], [1, 4, 5], [1, 5, 3], [7, 8, 6], [8, 9, 6]])
        self.assertEqual(m['polygon_indices'].tolist(), [0, 1, 1, 2, 2])
        self.assertEqual(m['attr_id_layer'].tolist(), [5, 6, 6, 7, 7])
        self.assertEqual(gate_prepaint.region_faces(m, {'attribute': 'id_layer', 'values': [7]}).tolist(), [False] * 3 + [True] * 2)
        p = m['vertices'][m['indices']]
        self.assertTrue((np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])[:, 2] > 0).all(), 'a folded quad')
        self.assertEqual(gate_prepaint.basis_audit(m)[0]['bad_corners'], 0)
        np.testing.assert_allclose(m['tangents'][0], [[-1, 0, 0]] * 3, atol=1e-6)
        np.testing.assert_allclose(m['tangents'][1:], np.tile([1, 0, 0], (4, 3, 1)), atol=1e-6)
        self.assertEqual(m['bitangent_sign'].tolist(), [[-1] * 3] + [[1] * 3] * 4)
        high = gate_prepaint.load_mesh_npz(OUT / 'made/high-mesh.npz')
        self.assertNotIn('uv', high)
        np.testing.assert_array_equal(high['indices'], m['indices'])

    def test_what_is_refused(self):
        uv = scene()['meshes'][0]['uv'][0]['values']
        with self.assertRaisesRegex(ValueError, 'name the UV layer'):
            self.make(scene(uv=[{'name': 'A', 'values': uv}, {'name': 'B', 'values': uv}]))
        with self.assertRaisesRegex(ValueError, 'more than four corners'):
            self.make(scene(face_sizes=np.array([3, 3, 5], np.uint32)))
        uzsource.write(OUT / 'low.uzsource', scene())
        with self.assertRaisesRegex(ValueError, '0 meshes, one is needed'):
            prepaint_mesh.make(f'{OUT / "low.uzsource"}:Hat', OUT / 'made')


if __name__ == '__main__':
    unittest.main()
