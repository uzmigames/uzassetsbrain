"""The looks of the hooked serpent without Blender and without a window: the drawing is taken out. Run: python -m unittest discover -s Pipeline/rig/tests -p test_hooked_serpent_looks.py"""
import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import hooked_serpent_looks as looks  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

ROOT = HERE.parents[3]
BOX = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])


def rig():
    """Two boxes: the body on body_01, the head in front of it at -Y."""
    corner = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 1)], float)
    scene = toolbox.triangles('Serpent_Low', np.concatenate([corner, corner * .5 + [.25, -.6, .25]]), np.concatenate([BOX, BOX + 8]))
    mesh = scene['meshes'][0]
    mesh['skin'] = {'offsets': np.arange(17, dtype=np.uint32), 'bones': np.repeat([1, 2], 8).astype(np.uint32), 'weights': np.ones(16)}
    scene['bones'] = [{'name': n, 'parent': p, 'deform': d, 'length': .2} for n, p, d in (('root', -1, False), ('body_01', 0, True), ('head', 1, True))]
    scene['rest'] = np.tile(np.eye(4), (3, 1, 1))
    scene['rest'][2, :3, 3] = [.5, -.1, .5]
    return scene


class Draw:
    seen = []

    def __init__(self, out):
        self.work = Path(out) / 'glb'

    def __enter__(self):
        self.work.mkdir(parents=True, exist_ok=True)
        return self

    def __exit__(self, *_):
        return False

    def __call__(self, shots, *size):
        Draw.seen += [(m.is_file(), o.name, size) for m, _, o in shots]


class Looks(unittest.TestCase):
    def test_a_part_is_what_its_name_says_and_a_tooth_in_the_jaw_is_a_tooth(self):
        self.assertEqual(looks.kinds(['Jaw_Tooth_3', 'Mouth_Lining', 'Skull_Roof', 'Body_Skin', 'Side_Hook', 'thing']), ['tooth', 'lining', 'plate', 'skin', 'hook', 'skin'])

    def test_the_regions_take_the_first_links_with_their_hooks(self):
        names = ['root', 'body_01', 'body_09', 'body_12', 'hook_a', 'hook_b', 'head', 'mandible_l']
        got = looks.regions(names, ['', 'root', 'body_01', 'body_09', 'body_01', 'body_12', 'body_01', 'head'])
        self.assertEqual({k: [names[i] for i in v] for k, v in got.items()},
                         {'head': ['head', 'mandible_l'], 'neck': ['body_01', 'body_09', 'hook_a', 'head', 'mandible_l'], 'front': ['body_01', 'hook_a']})

    def test_a_look_holds_the_region_and_looks_at_its_middle(self):
        points = np.array([[x, y, z] for x in (-1, 3) for y in (-.5, .5) for z in (0, 1)], float)
        _, _, centre, width = looks.framed(points, 'other')
        np.testing.assert_allclose(centre, [1, 0, .5], atol=1e-9)
        self.assertAlmostEqual(looks.framed(points, 'side')[3], max(1, 1 * looks.SIZE[0] / looks.SIZE[1]) * 1.08)

    def test_every_look_of_a_pose_is_drawn_and_the_points_are_kept(self):
        out = ROOT / '_tmp/test-hooked-serpent-looks'
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, out, True)
        uzsource.write(out / 'rig.uzsource', rig())
        Draw.seen = []
        named = (None, BOX_FACES, np.repeat([0, 1], 12), ['Body_Skin', 'Head_Shield'])
        with mock.patch.object(looks.cv, 'drawn', Draw), mock.patch.object(looks.body_rig, 'the_low', return_value=named):
            made = looks.run(out / 'rig.uzsource', {'rest': {}, 'gape': {'head': ['X', 90]}, 'hooks_back': {}}, out / 'looks', ['rest', 'gape'])
        self.assertEqual(made, ['rest-quarter', 'gape-mouth', 'gape-front'])
        self.assertEqual(json.loads((out / 'looks/looks.json').read_text(encoding='utf8')), made)
        self.assertEqual(Draw.seen, [(True, name + '.png', looks.SIZE) for name in made])
        with np.load(out / 'looks/posed.npz') as kept:
            self.assertEqual(sorted(k for k in kept if k.startswith('pose_')), ['pose_gape', 'pose_rest'])
            self.assertEqual(kept['kind'].tolist(), ['skin', 'plate'])
            np.testing.assert_allclose(kept['pose_gape'][:8], kept['pose_rest'][:8], atol=1e-6)
            self.assertGreater(np.abs(kept['pose_gape'][8:] - kept['pose_rest'][8:]).max(), .1)


BOX_FACES = np.concatenate([BOX, BOX + 8])

if __name__ == '__main__':
    unittest.main()
