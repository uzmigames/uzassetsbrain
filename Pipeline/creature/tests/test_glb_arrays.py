"""The largest mesh of a GLB as arrays (glb_arrays.py): objects inside each other, turned and scaled, a mesh of two parts, welding."""
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import eyes
import glb_arrays

SQUARE = np.array([[0, 0, 0], [1, 0, 0], [1, 1, 0], [0, 0, 0], [1, 1, 0], [0, 1, 0]], float)      # two triangles, six points at four places
TURN = [0, 0, np.sin(np.pi / 4), np.cos(np.pi / 4)]                                                 # a quarter turn round Z of the file


def scene(path):
    """A small triangle, and in a turned, scaled and moved parent a mesh of two parts: a square without indices and one of indices, 2 in front of it."""
    blob = bytearray()
    doc = {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [0, 1]}],
           'nodes': [{'mesh': 0}, {'rotation': TURN, 'scale': [2, 3, 1], 'translation': [5, 0, 0], 'children': [2]}, {'mesh': 1, 'matrix': [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 4, 1]}]}
    one = {'attributes': {'POSITION': eyes.store(doc, blob, SQUARE[:3], 'VEC3')}}
    parts = [{'attributes': {'POSITION': eyes.store(doc, blob, SQUARE, 'VEC3')}},
             {'attributes': {'POSITION': eyes.store(doc, blob, SQUARE[[0, 1, 2, 5]] + [0, 0, 2], 'VEC3')}, 'indices': eyes.store(doc, blob, np.array([0, 1, 2, 0, 2, 3, 1, 1, 2]), 'SCALAR')}]
    doc['meshes'] = [{'primitives': [one]}, {'primitives': parts}]
    eyes.save(path, doc, blob)


class GlbArrays(unittest.TestCase):
    def test_largest_mesh_in_place_scaled_and_welded(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as folder:
            scene(Path(folder) / 'a.glb')
            before, sys.argv = sys.argv, ['glb_arrays.py', str(Path(folder) / 'a.glb'), str(Path(folder) / 'a.npz'), '4']
            try:
                glb_arrays.main()
            finally:
                sys.argv = before
            with np.load(Path(folder) / 'a.npz') as made:
                v, t = made['co'], made['tri']
        # in the file 3 wide (x), 2 high (y) and 2 deep (z); here Z up and 4 high
        np.testing.assert_allclose(np.ptp(v, 0), [6, 4, 4], atol=1e-6)
        np.testing.assert_allclose(v.max(0) + v.min(0), 0, atol=1e-6)
        self.assertEqual((len(v), len(t)), (8, 4))              # welded, and the triangle without area is gone
        n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
        self.assertTrue((n[:, 1] < 0).all())                    # +Z of the file is the front, -Y


if __name__ == '__main__':
    unittest.main()
