"""Headless parity regressions for thin surfaces and real reversed winding."""
from pathlib import Path
import sys
import unittest
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gate_preservation import orientation_by_parity


def cube(lo, hi):
    v = np.array([[0,0,0],[1,0,0],[1,1,0],[0,1,0],
                  [0,0,1],[1,0,1],[1,1,1],[0,1,1]],float)
    v = np.asarray(lo) + v*(np.asarray(hi)-np.asarray(lo))
    t = np.array([[0,2,1],[0,3,2],[4,5,6],[4,6,7],[0,1,5],[0,5,4],
                  [1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]])
    return {'vertices':v,'triangles':t}


def join(*meshes):
    offsets=np.cumsum([0]+[len(m['vertices']) for m in meshes[:-1]])
    return {'vertices':np.vstack([m['vertices'] for m in meshes]),
            'triangles':np.vstack([m['triangles']+o for m,o in zip(meshes,offsets)])}


class Orientation(unittest.TestCase):
    def assert_outward(self, mesh, extra=()):
        inside, unresolved=orientation_by_parity(mesh,list(extra))
        self.assertEqual(inside.tolist(),[])
        self.assertEqual(unresolved.tolist(),[])

    def test_close_external_sheets_do_not_invert_normals(self):
        mesh=join(cube((0,0,0),(1,1,1)),cube((1.004,0,0),(2.004,1,1)))
        self.assertGreater(len(orientation_by_parity(mesh,[],epsilon_mm=.01)[0]),0)
        self.assert_outward(mesh)

    def test_real_reversed_face_remains_inward(self):
        mesh=cube((0,0,0),(1,1,1))
        mesh['triangles'][2]=mesh['triangles'][2][::-1]
        inside, unresolved=orientation_by_parity(mesh,[])
        self.assertEqual(inside.tolist(),[2])
        self.assertEqual(unresolved.tolist(),[])

    def test_translation_preserves_thin_gap_result(self):
        mesh=join(cube((0,0,0),(1,1,1)),cube((1.004,0,0),(2.004,1,1)))
        mesh['vertices']+=np.array([0,250,1500])
        self.assert_outward(mesh)

    def test_ray_march_counts_thin_closed_shell_entry_and_exit(self):
        low=cube((0,0,0),(1,1,1))
        thin=cube((-2,-2,2),(3,3,2.004))
        self.assertGreater(len(orientation_by_parity(low,[thin],epsilon_mm=.01)[0]),0)
        self.assert_outward(low,[thin])

    def test_hit_limit_is_unresolved_instead_of_even_parity_pass(self):
        low = cube((0, 0, 0), (1, 1, 1))
        slabs = [cube((-100, -100, z), (100, 100, z + 0.1))
                 for z in range(2, 66, 2)]
        inside, unresolved = orientation_by_parity(low, slabs)
        self.assertTrue({2, 3}.issubset(set(unresolved.tolist())))
        self.assertFalse({2, 3}.intersection(inside.tolist()))


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Orientation))
    if not result.wasSuccessful():
        raise SystemExit(1)
