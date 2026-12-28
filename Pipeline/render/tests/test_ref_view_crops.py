"""The cameras of the reference crops, and the two models that are drawn for them; nothing is drawn here."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import render_ref_view_crops as crops  # noqa: E402

FRONT = {'kind': 'ref', 'name': 'ref_Front', 'W': 1000, 'H': 1400, 'px_per_m': 780, 'col0': 506, 'row0': 11, 'z0': 1.804, 'right': [1, 0, 0], 'dir': [0, 1, 0], 'crop': [530, 150, 760, 385]}
SIDE = {**FRONT, 'name': 'ref_Side', 'right': [0, 1, 0], 'dir': [-1, 0, 0], 'crop': [390, 130, 690, 360], 'z_offset': .02}


def pixel(view, point):
    """Where the calibration puts a point, counted from the corner of the crop."""
    s = view['px_per_m']
    return np.array([view['col0'] + np.dot(point, view['right']) * s, view['row0'] + (view['z0'] + view.get('z_offset', 0) - point[2]) * s]) - view['crop'][:2]


def drawn_at(view, point):
    """Where the camera of the crop puts it, as UzCatalog looks: azimuth 0 from the front, 90 from its left side."""
    azimuth, _, middle, tall = crops.camera(view)
    a = np.radians(azimuth)
    x0, y0, x1, y1 = view['crop']
    scale = (y1 - y0) / tall
    off = np.asarray(point) - middle
    return np.array([(x1 - x0) / 2 + off @ [np.cos(a), np.sin(a), 0] * scale, (y1 - y0) / 2 - off[2] * scale])


class Cameras(unittest.TestCase):
    def test_a_point_falls_on_the_pixel_of_the_calibration(self):
        for view in (FRONT, SIDE):
            for point in ([.12, -.02, 1.5], [.25, .1, 1.41]):
                np.testing.assert_allclose(drawn_at(view, point), pixel(view, point), atol=1e-6)

    def test_what_is_drawn(self):
        with tempfile.TemporaryDirectory(dir=HERE) as room:
            table = Path(room) / 'V19.json'
            table.write_text(json.dumps([FRONT, SIDE, {**FRONT, 'name': 'ref_26'}, {**FRONT, 'kind': 'free', 'name': 'other'}]), encoding='utf-8')
            found = crops.wanted([f'{table}:19'], {'ref_26'}, 2)
            self.assertEqual([(n, w, h) for n, _, w, h in found], [('19_ref_Front', 460, 470), ('19_ref_Side', 600, 460)])
            self.assertEqual(crops.wanted([str(table)], {'ref_26'}, 1)[0][0], 'ref_Front')


class Models(unittest.TestCase):
    def test_every_part_is_white_in_the_shape_and_keeps_its_place(self):
        corners = np.arange(3, dtype=np.uint32)
        mesh = {'name': 'Plate', 'positions': np.array([[0, 0, 1.], [1, 0, 1], [0, 0, 2]]), 'corners': corners, 'face_sizes': np.array([3]), 'corner_normals': np.tile([0., -1, 0], (3, 1))}
        scene = {'meshes': [{**mesh, 'materials': [0], 'face_materials': np.array([0])}, {**mesh, 'name': 'Bare', 'positions': mesh['positions'] + [0, 1, 0]}], 'bones': [],
                 'materials': [{'name': 'Iron', 'base_color': [.2, .2, .2], 'metallic': 1., 'roughness': .4}]}
        with tempfile.TemporaryDirectory(dir=HERE) as room:
            lit, shape = (crops.eyes.load(f) for f in crops.models(scene, Path(room)))
        for doc, blob in (lit, shape):
            self.assertEqual([n['name'] for n in doc['nodes']], ['Plate', 'Bare', 'far'])
            part = doc['meshes'][0]['primitives'][0]
            np.testing.assert_allclose(crops.eyes.values(doc, blob, part['attributes']['POSITION']), [[0, 1, 0], [1, 1, 0], [0, 2, 0]])
        doc = shape[0]
        self.assertTrue(all(doc['materials'][p['material']]['emissiveFactor'] == [1, 1, 1] for m in doc['meshes'] for p in m['primitives']))


if __name__ == '__main__':
    unittest.main()
