"""ROM metric regressions: bent tube, twist collapse, rigid turns and crossings."""
import sys
from pathlib import Path
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import rom_gate as rom


def cylinder(rings=21, sides=20):
    theta = np.arange(sides)*2*np.pi/sides
    vertices = np.array([[.2*np.cos(a), .2*np.sin(a), z]
                         for z in np.linspace(-1, 1, rings) for a in theta])
    triangles = []
    for i in range(rings-1):
        for j in range(sides):
            a, b = i*sides+j, i*sides+(j+1) % sides
            triangles.extend([[a, b, b+sides], [a, b+sides, a+sides]])
    return vertices, np.array(triangles)


class ROMTests(unittest.TestCase):
    def test_bent_cylinder_volume_and_forced_intersection(self):
        neutral, tri = cylinder()
        angle = np.radians(120)
        rotation = np.array([[1, 0, 0], [0, np.cos(angle), -np.sin(angle)],
                             [0, np.sin(angle), np.cos(angle)]])
        weight = np.clip((neutral[:, 2]+.5), 0, 1)[:, None]
        bent = neutral*(1-weight)+(neutral @ rotation.T)*weight
        original_volume = rom.capped_volume(neutral, tri)
        bent_volume = rom.capped_volume(bent, tri)
        self.assertGreater(original_volume, 0)
        self.assertGreater(100*(1-bent_volume/original_volume), 10)
        # Force two nonadjacent surface faces through each other.
        forced = bent.copy()
        f1, f2 = 0, len(tri)-2
        self.assertFalse(set(tri[f1]) & set(tri[f2]))
        forced[tri[f1]] = [[-.1, -.1, 0], [.1, -.1, 0], [0, .1, 0]]
        forced[tri[f2]] = [[0, -.08, -.1], [0, -.08, .1], [0, .08, 0]]
        hit = rom.exact_self_intersections(forced, tri, [(f1, f2)])
        self.assertEqual(hit['pair_count'], 1)
        self.assertTrue(hit['pairs'][0]['exact']['confirmed'])

    def test_material_section_detects_twist_collapse(self):
        v, tri = cylinder()
        sections = rom.material_sections(v, tri, [0, 0, 0], [0, 0, 1], [.025])
        a = np.radians(90)
        r = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
        twist = .5*v+.5*(v @ r.T)
        self.assertAlmostEqual(rom.section_area(twist, sections[0])/rom.section_area(v, sections[0]), .5, places=6)

    def test_rigid_turn_preserves_volume_edges_and_reference(self):
        v, tri = cylinder()
        rotated = v*np.array([1, -1, -1])+[2, 3, 4]
        self.assertAlmostEqual(rom.capped_volume(v, tri), rom.capped_volume(rotated, tri), places=9)
        self.assertAlmostEqual(rom.edge_measure(v, rotated, tri)['max'], 1, places=9)
        normals = rom.normalize(v)
        p, n, _ = rom.dual_quaternion_reference(v, normals, np.ones((len(v), 1)),
                                                np.array([[0., 1, 0, 0]]), np.array([[2, 3, 4]]))
        np.testing.assert_allclose(p, rotated, atol=1e-12)


if __name__ == '__main__':
    unittest.main()
