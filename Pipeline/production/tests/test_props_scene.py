"""The scenes of an environment (Pipeline/panel/props_scene.py, level_scene.py, stone_look.py): where each piece stands, which
pixels a face gets, what a stone looks like."""
import json
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'panel'))
import level_scene  # noqa: E402
import props_scene  # noqa: E402
import stone_look  # noqa: E402


class PropsSceneCase(unittest.TestCase):
    def test_no_prop_touches_or_hides_another(self):
        rng = np.random.default_rng(7)
        props = [{'name': str(i), 'v': np.array([[0, 0, 0], size]) + rng.uniform(-3, 3, 3)} for i, size in enumerate(rng.uniform(.3, 5, (40, 3)))]
        placed = props_scene.places(props)
        self.assertEqual(sorted(p['name'] for p, _at in placed), sorted(p['name'] for p in props))
        boxes = [(p['v'].min(0) + at, p['v'].max(0) + at) for p, at in placed]
        up, away = np.cos(.6), np.sin(.6)   # the view UzCatalog opens a scene with (App::show_object)
        for i, (lo, hi) in enumerate(boxes):
            self.assertAlmostEqual(lo[2], 0)   # on the floor
            for lo2, hi2 in boxes[:i]:   # placed earlier: beside it, or in a row behind
                beside = lo[0] > hi2[0] or lo2[0] > hi[0]
                self.assertTrue(beside or lo2[1] > hi[1])
                self.assertTrue(beside or hi[2] * up + hi[1] * away < lo2[1] * away + .01)   # its top is below the feet of the other

    def test_a_square_of_two_faces_is_covered_once_and_whole(self):
        px = np.array([[2., 2.], [10., 2.], [10., 10.], [2., 10.]])
        pixel, owner, w = props_scene.raster(px, np.array([[0, 1, 2], [0, 2, 3]]), 16)
        inside = w.min(1) >= 0
        covered = set(pixel[inside])
        self.assertEqual(covered, {y * 16 + x for y in range(2, 10) for x in range(2, 10)})
        at = (px[np.array([[0, 1, 2], [0, 2, 3]])[owner]] * w[:, :, None]).sum(1)
        np.testing.assert_allclose(at, np.stack([pixel % 16, pixel // 16], 1) + .5, atol=1e-9)

    def test_a_piece_is_named_after_its_file(self):
        self.assertEqual([props_scene.called(f'kit/{n}.npz') for n in ('SM_Prop_BroodColumn', 'SM_Floor_C0_1', 'SM_LavaFall', 'SM_Rock_1_LOD0')], ['Brood Column', 'Floor C0 1', 'Lava Fall', 'Rock 1'])

    def test_a_low_with_its_own_layout_gets_a_vertex_for_every_place_in_it(self):
        co, tri = np.array([[0., 0, 0], [1, 0, 0], [1, 1, 0], [0, 1, 0]]), np.array([[0, 1, 2], [0, 2, 3]])
        whole = np.array([[.1, .1], [.4, .1], [.4, .4], [.1, .4]])[tri]
        apart = whole + np.array([[[0, 0]], [[.5, .5]]])   # the second face lies elsewhere in the sheet
        for uv, vertices in ((whole, 4), (apart, 6)):
            ref, out, faces = props_scene.corners(co, tri, uv)
            self.assertEqual(len(ref), vertices)
            np.testing.assert_array_equal(ref[faces], tri)
            np.testing.assert_allclose(out[faces], uv * (1, -1) + (0, 1))   # V down, as the picture is stored

    def test_sheets_and_shells_are_whole_from_every_side(self):
        """A cavern has its faces turned inward: drawn from one side only, half of it is missing from outside."""
        kinds = {n: stone_look.kind(n) in stone_look.OPEN for n in ('SM_Cavern', 'SM_LavaLake', 'SM_LavaFall', 'SM_MagmaBed', 'SM_AshDrift_0', 'SM_Block_0', 'SM_Basalt_0', 'SM_ChainLink')}
        self.assertEqual([n for n, both in kinds.items() if both], ['SM_LavaLake', 'SM_LavaFall', 'SM_MagmaBed', 'SM_AshDrift_0'])
        self.assertEqual(stone_look.kind('SM_Cavern'), stone_look.SHELL)
        box = np.array([[x, y, z] for x in (-1., 1) for y in (-1., 1) for z in (-1., 1)])
        inward = np.array([[0, 1, 3], [0, 3, 2], [4, 7, 5], [4, 6, 7], [0, 5, 1], [0, 4, 5], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
        away = lambda v, f: (np.cross(v[f[:, 1]] - v[f[:, 0]], v[f[:, 2]] - v[f[:, 0]]) * v[f].mean(1)).sum(1) > 0   # noqa: E731
        inward[away(box, inward)] = inward[away(box, inward)][:, ::-1]
        self.assertFalse(away(box, inward).any())
        v, n, uv, f = props_scene.thicken(box, props_scene.unit(-box), np.zeros((8, 2)), inward)
        self.assertEqual((away(v, f[:12]).any(), away(v, f[12:]).all(), len(v), len(n), len(uv)), (False, True, 16, 16, 16))   # the inside as it was, and an outside
        self.assertTrue((np.linalg.norm(v[8:], axis=1) > np.linalg.norm(box, axis=1)).all() and ((n[8:] * box).sum(1) > 0).all())
        square = {'v': np.array([[0., 0, 0], [1, 0, 0], [0, 1, 0]]), 'n': np.array([[0., 0, 1]] * 3), 'uv': np.zeros((3, 2)), 'f': np.array([[0, 1, 2]]), 'sheet': np.zeros((8, 8, 12), np.uint8)}
        with patch.object(props_scene, 'SHEET', 16):
            for both in (False, True):
                kept = []
                props_scene.write(SimpleNamespace(write_bytes=kept.append, with_suffix=lambda _s: SimpleNamespace(write_text=lambda *_a, **_k: None)),
                                  [{**square, 'open': False}, {**square, 'open': both}], 2, lambda _accessor: [{'mesh': 0}, {'mesh': 1}])
                raw = b''.join(bytes(k) for k in kept)
                doc = json.loads(raw[20:20 + int.from_bytes(raw[12:16], 'little')])
                used = [doc['materials'][m['primitives'][0]['material']].get('doubleSided', False) for m in doc['meshes']]
                self.assertEqual((used, len(doc['materials'])), ([False, both], 1 + both))

    def test_the_rooms_of_a_level_hold_their_pieces_where_the_engine_puts_them(self):
        half = .5 ** .5
        piece = {'mesh': 'SM_A', 'loc': [1, 2, 3], 'rot': [half, 0, 0, half], 'scale': [1, 2, 3]}   # a quarter turn about Z, which is up
        plan = {'blocks': {'Span_Whole': {'placements': [piece, piece]}, 'Ash_Gate_R3': {'placements': [{**piece, 'mesh': 'SM_Flame'}, piece]}},
                'instances': [{'name': 'gate', 'block': 'Ash_Gate_R3', 'at': [10, 20, 30]}, {'name': 'span_1', 'block': 'Span_Whole', 'at': [0, 0, 0]},
                              {'name': 'span_2', 'block': 'Span_Whole', 'at': [5, 0, 0]}], 'rock': [piece], 'lava': []}
        rooms = level_scene.rooms(plan)
        self.assertEqual([r[:2] for r in rooms], [('Ash Gate', 'gate'), ('Span Whole 1', 'span_1'), ('Span Whole 2', 'span_2'), ('Rock walls', 'rock')])
        nodes = level_scene.nodes(rooms, {('SM_A', False): 0}, lambda a, *_rest: a)
        gate, stones = nodes[0], nodes[1]
        self.assertEqual((gate['name'], gate['translation'], gate['children'], len(nodes)), ('Ash Gate', [10, 30, -20], [1], 8))   # the flame is left out
        places = stones['extensions']['EXT_mesh_gpu_instancing']['attributes']
        np.testing.assert_allclose(places['TRANSLATION'], [[1, 3, -2]])
        np.testing.assert_allclose(places['ROTATION'], [[0, half, 0, half]], atol=1e-6)   # x y z w: about Y, which is up there
        np.testing.assert_allclose(places['SCALE'], [[1, 3, 2]])
        self.assertEqual(len(nodes[3]['extensions']['EXT_mesh_gpu_instancing']['attributes']['SCALE']), 2)

    def test_a_copy_with_a_negative_first_scale_stands_on_the_mirrored_mesh(self):
        plain = {'mesh': 'SM_A', 'loc': [1, 2, 3], 'rot': [1, 0, 0, 0], 'scale': [1, 2, 3]}
        nodes = level_scene.nodes([('Wall', 'wall', [0, 0, 0], [plain, {**plain, 'scale': [-1.5, 2, 3]}])], {('SM_A', False): 0, ('SM_A', True): 1}, lambda a, *_rest: a)
        self.assertEqual([n['mesh'] for n in nodes[1:]], [0, 1])
        np.testing.assert_allclose(nodes[2]['extensions']['EXT_mesh_gpu_instancing']['attributes']['SCALE'], [[1.5, 3, 2]])   # the mesh is mirrored, not the copy: its faces keep looking out

    def test_what_a_stone_looks_like_follows_its_mask_and_where_it_faces(self):
        wide = {'T_Stone_BaseColor': (.25, .24, .23), 'T_Stone_Normal': (.5, .5, 1), 'T_Stone_ORMH': (1, .5, .6), 'T_Lava_Heat': (.6,), 'T_Lava_Normal': (.5, .5, 1), 'T_LavaDetail': (.5, .5, .5)}

        def look(name, normal, mask):
            with patch.object(stone_look, 'texture', lambda _folder, which, side: np.full((side, side, len(wide[which])), wide[which], np.float32)):
                got = stone_look.look(name, np.array([[1., 2., 3.]]), np.array([normal], float), np.array([mask], float), .01, '')
            self.assertEqual(got.shape, (1, 12))
            self.assertTrue(np.isfinite(got).all() and (got[:, :9] >= 0).all() and (got[:, :9] <= 1).all(), name)
            np.testing.assert_allclose(np.linalg.norm(got[:, 9:], axis=1), 1, atol=1e-6)
            return got[0]
        side, up, flat = (1, 0, 0), (0, 0, 1), (.5, 0, 0)
        plain = look('SM_Block_0', side, flat)
        self.assertLess(look('SM_Block_0', side, (1, 0, 0))[:3].max(), plain[:3].min())   # a crack is darker, a worn edge is lighter
        self.assertGreater(look('SM_Block_0', side, (.5, 1, 0))[:3].min(), plain[:3].max())
        self.assertGreater(look('SM_Block_0', up, flat)[4], plain[4] + .2)                 # ash lies on top and is dull
        self.assertGreater(look('SM_Block_0', side, (.5, 0, 1))[6], .05)                   # only the cracks of the masonry glow
        self.assertEqual((plain[6], look('SM_Basalt_0', side, (.5, 0, 1))[6]), (0, 0))
        self.assertGreater(look('SM_ChainLink', side, (.5, 1, 0))[5], .3)                  # metal
        for name in ('SM_LavaTile', 'SM_LavaFall', 'SM_LavaLake', 'SM_MagmaBed'):
            self.assertGreater(look(name, up, flat)[6], .2, name)
        for name in ('SM_AshDrift_0', 'SM_Gravel_0', 'SM_Cavern', 'SM_Rubble_Heap'):
            self.assertEqual(look(name, up, flat)[6], 0, name)


if __name__ == '__main__':
    unittest.main()
