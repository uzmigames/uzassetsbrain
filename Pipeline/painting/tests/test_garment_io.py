import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'painting'), str(ROOT / 'scene')]
import garment_io as g  # noqa: E402
import uzsource  # noqa: E402


def sheet(n=21, bump=.002):
    """A sheet of 20 cm in squares, one point raised."""
    x, y = np.meshgrid(np.linspace(0, .2, n), np.linspace(0, .2, n))
    z = np.zeros_like(x)
    z[n // 2, n // 2] = bump
    i = np.arange(n * n).reshape(n, n)
    corners = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1)
    points = np.stack([x, y, z], -1).reshape(-1, 3)
    return {'name': 'Sheet', 'node': 'Sheet', 'positions': points.astype(np.float32), 'corners': corners.astype(np.int32),
            'face_sizes': np.full((n - 1) ** 2, 4, np.int32), 'face_materials': np.zeros((n - 1) ** 2, np.int32), 'materials': ['Cloth'],
            'corner_normals': np.tile(np.float32([0, 0, 2]), (len(corners), 1)),
            'uv': [{'name': 'UVMap', 'values': (points[corners, :2] * 5).astype(np.float32)}]}


class GarmentIo(unittest.TestCase):
    def test_extract_gives_what_the_masks_read(self):
        mesh = sheet()
        mesh['attributes'] = [{'name': 'LiningMask', 'domain': 'vertex', 'values': np.linspace(0, 1, len(mesh['positions'])).astype(np.float32)}]
        (ROOT.parent / '_tmp').mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=ROOT.parent / '_tmp') as d:
            d = Path(d)
            uzsource.write(d / 's.uzsource', {'format': 'uzasset.source/2', 'meshes': [mesh]})
            normal = np.full((4, 8, 3), 32768, np.uint16)
            normal[0, 0] = (65535, 0, 16384)                                    # top left, written as blue, green, red
            cv2.imwrite(str(d / 'n.png'), normal)
            cv2.imwrite(str(d / 'ao.png'), np.arange(32, dtype=np.uint8).reshape(4, 8))
            report = g.extract(d / 's.uzsource', 'Sheet', d / 'out', normal=d / 'n.png', ao=d / 'ao.png')
            low = np.load(d / 'out/low.npz')
            hn, ao = np.load(d / 'out/highnormal.npy'), np.load(d / 'out/ao.npy')
            self.assertTrue(report['lining'])
            self.assertEqual(low['lt'].shape, (800, 3))
            a, b, c = low['co'][low['lv'][low['lt']]].transpose(1, 0, 2)
            self.assertAlmostEqual(float(np.cross(b - a, c - a)[:, 2].sum() / 2), .04, places=5)
            np.testing.assert_allclose(low['uv'], low['co'][low['lv']][:, :2] * 5, atol=1e-6)
            np.testing.assert_allclose(np.linalg.norm(low['cn'], axis=1), 1, atol=1e-6)
            self.assertAlmostEqual(float(low['lining'][-1]), 1)
            np.testing.assert_allclose(hn[-1, 0], (.25, 0, 1), atol=1e-4)       # the top row is the last one; red first
            self.assertAlmostEqual(float(ao[0, 0]), 24 / 255, places=3)
            low.close()

    def test_an_attribute_per_face_reaches_its_points(self):
        mesh = sheet(3)
        mesh['attributes'] = [{'name': 'L', 'domain': 'face', 'values': np.float32([1, 0, 0, 0])}]
        self.assertEqual(sorted(np.flatnonzero(g.lining_of(mesh, 'L'))), [0, 1, 3, 4])
        self.assertIsNone(g.lining_of(mesh, 'Other'))

    def test_relief_stands_where_the_bump_is(self):
        mesh = sheet()
        no, height = g.relief(mesh['positions'], mesh['corners'], mesh['face_sizes'], 40)
        self.assertEqual(int(height.argmax()), 21 * 10 + 10)
        self.assertGreater(height.max(), .0015)
        np.testing.assert_allclose(no[0], (0, 0, 1), atol=1e-6)


if __name__ == '__main__':
    unittest.main()
