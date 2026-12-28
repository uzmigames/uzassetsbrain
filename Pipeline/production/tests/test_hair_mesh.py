"""The fur of a groom inside the preview of the results viewer (Pipeline/panel/hair_mesh.py)."""
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'panel'))
import card_mesh  # noqa: E402
import hair_mesh  # noqa: E402
import portal  # noqa: E402

PIECE = '00-Body'
STAND = np.array([.3, 0, 0])      # how far the rig stands from the low


class HairMeshCase(unittest.TestCase):
    """A flat skin of one square metre that lies on the ground (Z up in the low, Y up in the GLB) and is moved by two bones."""

    def setUp(self):
        scratch = Path(__file__).resolve().parents[3] / '_tmp'   # temporary files stay inside the project
        scratch.mkdir(exist_ok=True)
        tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        cache = patch.object(portal, 'GLB', self.root / 'glb')    # what is remembered of its files stays out of the real cache
        cache.start()
        self.addCleanup(cache.stop)
        self.glb = self.root / 'body.glb'
        n = 21
        u, v = (g.ravel() for g in np.meshgrid(np.linspace(0, 1, n), np.linspace(0, 1, n)))
        low = np.stack((u, v, np.zeros(n * n)), 1)                                  # the UV of a point is its place
        doc = {'asset': {'version': '2.0'}, 'buffers': [{}], 'bufferViews': [], 'accessors': [], 'scene': 0, 'scenes': [{'nodes': [0]}],
               'nodes': [{'children': [1, 2, 3]}, {}, {}, {'mesh': 0, 'skin': 0}], 'skins': [{'joints': [1, 2]}], 'meshes': []}
        blob = bytearray()
        put = hair_mesh.Adder(doc, blob)
        at = {'POSITION': put.accessor(((low + STAND)[:, [0, 2, 1]] * (1, 1, -1)).astype('<f4'), 'VEC3', 5126),
              'NORMAL': put.accessor(np.tile([0, 1, 0], (n * n, 1)).astype('<f4'), 'VEC3', 5126),
              'TEXCOORD_0': put.accessor(np.stack((u, 1 - v), 1).astype('<f4'), 'VEC2', 5126),
              'JOINTS_0': put.accessor(np.tile([0, 1, 0, 0], (n * n, 1)).astype('u1'), 'VEC4', 5121),
              'WEIGHTS_0': put.accessor(np.stack((1 - u, u, 0 * u, 0 * u), 1).astype('<f4'), 'VEC4', 5126)}
        a = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel()
        faces = np.stack((a, a + 1, a + n, a + n, a + 1, a + n + 1), 1).astype('<u4')
        doc['meshes'].append({'primitives': [{'attributes': at, 'indices': put.accessor(faces.ravel(), 'SCALAR', 5125, index=True)}]})
        hair_mesh.write(self.glb, doc, blob)
        self.picture = self.root / 'colour.png'                                     # red at the left half, blue at the right one
        px = np.zeros((64, 64, 3), 'u1')
        px[:, :32, 0], px[:, 32:, 2] = 200, 200
        Image.fromarray(px).save(self.picture)

    def strands(self, up=0.):
        """Nine hairs of four points, ten centimetres long, straight up."""
        root = np.stack([g.ravel() for g in np.meshgrid([.2, .4, .8], [.2, .5, .8])], 1)
        co = np.array([[x, y, up + h] for x, y in root for h in (0, .03, .06, .1)], 'f4')
        path = self.root / 'lod0.npz'
        np.savez(path, co=co, radius=np.full(36, .001, 'f4'), offset=np.arange(10) * 4, group=np.arange(9) % 2, groups=np.array(['coat', 'tuft']),
                 root_uv=root.astype('f4'))
        return path

    def hair(self):
        doc, blob = hair_mesh.read(self.glb)
        p = doc['meshes'][doc['nodes'][-1]['mesh']]['primitives'][0]
        return doc, {k: hair_mesh.values(doc, blob, at) for k, at in p['attributes'].items()}, hair_mesh.values(doc, blob, p['indices']).reshape(-1, 3)

    def test_the_hair_stands_on_the_body_where_the_rig_put_it(self):
        told = hair_mesh.add(self.glb, self.strands(), self.picture)
        self.assertEqual((told['strands'], told['triangles']), (9, 9 * 5))          # three pieces of a hair: two faces each, one at the tip
        np.testing.assert_allclose(told['shift_m'], STAND, atol=1e-3)
        doc, a, faces = self.hair()
        self.assertEqual(len(faces), 2 * 9 * 5)                                     # both sides
        self.assertAlmostEqual(float(a['POSITION'][:, 1].max()), .1, places=5)      # Y is up
        np.testing.assert_allclose(a['POSITION'][:2].mean(0), [.5, 0, -.2], atol=1e-3)
        self.assertEqual(doc['nodes'][-1]['skin'], 0)
        self.assertIn(len(doc['nodes']) - 1, doc['nodes'][0]['children'])           # beside the body

    def test_long_hair_brings_its_own_light_and_shade(self):
        path = self.strands()
        with np.load(path) as z:
            plain = dict(z)
        np.savez(path, **plain, normal=np.tile(np.array([0, -1, 0], 'f4'), (36, 1)), shade=np.where(np.arange(9) == 4, .25, 1).astype('f4'))
        hair_mesh.add(self.glb, path, self.picture)
        doc, a, _faces = self.hair()
        np.testing.assert_allclose(a['NORMAL'], np.tile([0, 0, 1], (72, 1)), atol=1e-6)     # to the front of the low, not up from the skin
        view = doc['bufferViews'][doc['images'][-1]['bufferView']]
        _doc, blob = hair_mesh.read(self.glb)
        with Image.open(io.BytesIO(bytes(blob[view['byteOffset']:view['byteOffset'] + view['byteLength']]))) as im:
            px = np.asarray(im.convert('RGB')).reshape(-1, 3).max(1)
        self.assertEqual(int((np.unique(px[px > 0]) < 110).sum()), 2)               # root and tip of the dark one, and no other

    def test_only_hair_that_asks_for_it_gets_the_hair_material_and_its_way(self):
        path, plain = self.strands(), self.root / 'plain.glb'
        plain.write_bytes(self.glb.read_bytes())
        hair_mesh.add(plain, path, self.picture)
        with np.load(path) as z:
            data = dict(z)
        np.savez(path, **data, look=np.array('hair'))
        hair_mesh.add(self.glb, path, self.picture)
        doc, a, _faces = self.hair()
        np.testing.assert_allclose(a['TANGENT'], np.tile([0, 1, 0, 1], (72, 1)), atol=1e-5)        # straight up, Y is up
        self.assertEqual(doc['materials'][-1]['extras'], {'hair': 1})
        self.glb = plain
        doc, b, _faces = self.hair()
        self.assertNotIn('TANGENT', b)
        self.assertNotIn('extras', doc['materials'][-1])
        for k in b:
            np.testing.assert_array_equal(a[k], b[k])                               # nothing else differs

    def test_a_hair_moves_as_one_with_the_skin_under_its_root(self):
        hair_mesh.add(self.glb, self.strands(), self.picture)
        _doc, a, _faces = self.hair()
        first = a['WEIGHTS_0'][:8]
        np.testing.assert_allclose(first, np.tile([.8, .2, 0, 0], (8, 1)), atol=1e-6)
        np.testing.assert_array_equal(a['JOINTS_0'][:8], np.tile([0, 1, 0, 0], (8, 1)))

    def test_the_skin_of_a_player_may_lie_on_two_sheets(self):
        doc, blob = hair_mesh.read(self.glb)
        put, p = hair_mesh.Adder(doc, blob), doc['meshes'][0]['primitives'][0]
        a = {k: hair_mesh.values(doc, blob, at) for k, at in p['attributes'].items()}
        head = a['TEXCOORD_0'][:, 0] > .7                                           # it has gone to a sheet of its own, the roots still name the old one
        kinds = {'POSITION': ('<f4', 'VEC3', 5126), 'NORMAL': ('<f4', 'VEC3', 5126), 'TEXCOORD_0': ('<f4', 'VEC2', 5126), 'JOINTS_0': ('u1', 'VEC4', 5121), 'WEIGHTS_0': ('<f4', 'VEC4', 5126)}
        parts = []
        for i, own in enumerate((~head, head)):
            part = {k: v[own].copy() for k, v in a.items()}
            if i:
                part['TEXCOORD_0'][:, 0] = (part['TEXCOORD_0'][:, 0] - .7) * 3
            parts.append({'attributes': {k: put.accessor(v.astype(kinds[k][0]), *kinds[k][1:]) for k, v in part.items()}, 'indices': p['indices'], 'material': i})
        doc['meshes'][0]['primitives'] = parts
        doc['materials'] = [{'name': 'preview_Body', 'extras': {'skin': 1}}, {'name': 'preview_Head', 'extras': {'skin': 1}}]
        hair_mesh.write(self.glb, doc, blob)
        told = hair_mesh.add(self.glb, self.strands(), self.picture)
        np.testing.assert_allclose(told['shift_m'], STAND, atol=1e-3)
        _doc, hair, _faces = self.hair()
        np.testing.assert_allclose(hair['WEIGHTS_0'][:, 1], hair['POSITION'][:, 0] - STAND[0], atol=.03)      # each hair goes with the skin under it, on the head too

    def test_colour_of_the_paint_at_the_root_times_the_tint(self):
        png, uv, _tips = hair_mesh.colours(self.picture, np.array([[.2, .5], [.8, .5]]), np.array([[1.] * 3, [.5] * 3]))
        with Image.open(__import__('io').BytesIO(png)) as im:
            px = np.asarray(im)
        red, blue = (px[int(v * px.shape[0]), int(u * px.shape[1])] for u, v in uv)
        self.assertEqual((red[1], red[2], blue[0], blue[1]), (0, 0, 0, 0))
        self.assertGreater(red[0], blue[2])                                         # the tint of the second is half
        self.assertGreater(blue[2], 0)

    def test_a_hair_that_brings_the_colour_under_its_root_does_not_ask_the_picture(self):
        path = self.strands()
        with np.load(path) as z:
            data = dict(z)
        np.savez(path, **data, under=np.tile(np.array([0, 200, 0], 'u1'), (9, 1)))
        hair_mesh.add(self.glb, path, self.picture)
        doc, blob = hair_mesh.read(self.glb)
        view = doc['bufferViews'][doc['images'][-1]['bufferView']]
        with Image.open(io.BytesIO(bytes(blob[view['byteOffset']:view['byteOffset'] + view['byteLength']]))) as im:
            px = np.asarray(im.convert('RGB'))
        self.assertGreater(px[..., 1].max(), 100)
        self.assertEqual((px[..., 0].max(), px[..., 2].max()), (0, 0))

    def test_a_tint_may_be_one_factor_for_each_of_red_green_and_blue(self):
        cooler = [.2, 1, 1]
        for tint in ({'coat': cooler, 'tuft': cooler}, {'coat': .2, 'tuft': .2}):       # some roots stand on red, some on blue: the first dims the red ones alone
            glb = self.root / 'one.glb'
            glb.write_bytes(self.glb.read_bytes())
            hair_mesh.add(glb, self.strands(), self.picture, tint)
            doc, blob = hair_mesh.read(glb)
            view = doc['bufferViews'][doc['images'][-1]['bufferView']]
            with Image.open(io.BytesIO(bytes(blob[view['byteOffset']:view['byteOffset'] + view['byteLength']]))) as im:
                px = np.asarray(im.convert('RGB')).reshape(-1, 3)
            self.assertLess(px[:, 0].max(), 140)
            self.assertEqual(bool(px[:, 2].max() > 200), tint['coat'] is cooler)

    def test_fewer_hairs_when_asked(self):
        self.assertEqual(hair_mesh.add(self.glb, self.strands(), self.picture, share=.34)['strands'], 3)

    def test_the_hair_of_another_mesh_is_refused_and_nothing_is_written(self):
        before = self.glb.read_bytes()
        path = self.strands()
        with np.load(path) as z:
            data = dict(z)
        data['co'] = data['co'] * 3                                                 # the UV fits, the size does not
        np.savez(path, **data)
        with self.assertRaises(ValueError):
            hair_mesh.add(self.glb, path, self.picture)
        self.assertEqual(self.glb.read_bytes(), before)


class CardMeshCase(unittest.TestCase):
    """One feather card of two faces on the second bone of the same model."""

    def setUp(self):
        HairMeshCase.setUp(self)
        doc, blob = hair_mesh.read(self.glb)
        doc['nodes'][1]['name'], doc['nodes'][2]['name'] = 'spine', 'wing'
        hair_mesh.write(self.glb, doc, blob)
        self.maps = {k: str(self.picture) for k in ('basecolor', 'normal', 'orm')}

    def cards(self, bone='wing'):
        path = self.root / 'lod0.npz'
        np.savez(path, co=np.array([[0, 0, .1], [.1, 0, .1], [0, .2, .1], [.1, .2, .1]], 'f4'), nor=np.tile([0, 0, 1], (4, 1)).astype('f4'), tan=np.tile([1, 0, 0, 1], (4, 1)).astype('f4'),
                 uv=np.array([[0, 0], [1, 0], [0, 1], [1, 1]], 'f4'), tri=np.array([[0, 1, 2], [2, 1, 3]]), joints=np.tile([1, 0, 0, 0], (4, 1)), weights=np.tile([1, 0, 0, 0], (4, 1)).astype('f4'),
                 bones=np.array(['nobody', bone]), card=np.zeros(4, int))
        return path

    def test_cards_are_a_cut_out_mesh_on_the_same_bones(self):
        self.assertEqual(card_mesh.add(self.glb, self.cards(), self.maps, name='Feathers'), {'cards': 1, 'triangles': 2, 'vertices': 4, 'materials': 1})
        doc, a, faces = HairMeshCase.hair(self)
        np.testing.assert_allclose(a['POSITION'][2], [0, .1, -.2], atol=1e-6)       # Y is up
        np.testing.assert_array_equal(a['JOINTS_0'][:, 0], [1] * 4)                 # `wing` is the second bone of the skin
        look = doc['materials'][-1]
        self.assertEqual((look['name'], look['alphaMode'], look['doubleSided'], len(faces)), ('Feathers', 'MASK', True, 2))

    def test_a_bone_that_the_model_does_not_have_is_refused_and_nothing_is_written(self):
        before = self.glb.read_bytes()
        with self.assertRaises(ValueError):
            card_mesh.add(self.glb, self.cards('tail'), self.maps)
        self.assertEqual(self.glb.read_bytes(), before)

    def test_a_variant_dresses_the_cards_with_its_own_maps(self):
        look = self.root / 'White'
        (look / 'maps').mkdir(parents=True)
        for name in ('Body_BaseColor.png', 'Feathers_BaseColor.png'):
            (look / 'maps' / name).write_bytes(self.picture.read_bytes())
        base = {'blend': self.glb, 'maps': {'Body': {'basecolor': 'body.png', 'normal': 'n.png'}}, 'label': 'paint',
                'hair': {'cards': 'lod0.npz', 'name': 'Feathers', 'material': 'preview_Feathers', 'maps': {'basecolor': 'red.png', 'normal': 'n.png', 'orm': 'o.png'}}}
        with patch.object(portal, 'attempt_dirs', return_value=[]), patch.object(portal, 'rel', side_effect=str):
            white = portal.variant_source(None, PIECE, look, base)
        self.assertEqual(white['hair']['maps'], {'basecolor': str(look / 'maps/Feathers_BaseColor.png'), 'normal': 'n.png', 'orm': 'o.png'})
        self.assertEqual(white['maps'], {'Body': {'basecolor': str(look / 'maps/Body_BaseColor.png'), 'normal': 'n.png'}})      # the feathers are not a set of the body
        self.assertEqual(base['hair']['maps']['basecolor'], 'red.png')                                                          # the original keeps its own


class FurInTheListCase(unittest.TestCase):
    def setUp(self):
        HairMeshCase.setUp(self)
        (self.root / 'Docs').mkdir()
        self.prod = SimpleNamespace(pieces=[{'id': PIECE, 'kind': 'body'}, {'id': '01-Cleaver', 'kind': 'hand_item'}])

    def note(self, **more):
        (self.root / 'Docs/hair.json').write_text(json.dumps({'kind': 'groom', 'state': 'working', **more}), encoding='utf8')

    def dressed(self, piece, maps):
        with patch.object(portal, 'model_source', return_value={'blend': self.glb, 'maps': maps, 'label': ''}):
            return portal.dressed(self.root, self.prod, piece).get('hair')

    def test_only_a_painted_body_whose_strands_are_there_gets_its_fur(self):
        painted = {'Body': {'basecolor': str(self.picture)}}
        self.assertIsNone(self.dressed(PIECE, painted))                             # no note
        self.note(strands='lod0.npz', tint={'coat': .9})
        self.assertIsNone(self.dressed(PIECE, painted))                             # named, not made yet
        HairMeshCase.strands(self)
        self.assertEqual(self.dressed(PIECE, painted)['tint'], {'coat': .9})
        self.assertIsNone(self.dressed(PIECE, {'bake': {'normal': 'n.png'}}))
        self.assertIsNone(self.dressed('01-Cleaver', painted))

    def test_a_model_with_other_fur_is_another_model(self):
        self.note(strands='lod0.npz')
        strands = HairMeshCase.strands(self)
        src = {'blend': self.glb, 'maps': {}}
        fur = {**src, 'hair': portal.strands(self.root)}
        bald, first = portal.model_key(src), portal.model_key(fur)
        self.assertNotEqual(bald, first)
        strands.write_bytes(strands.read_bytes() + b' ')
        self.assertNotEqual(portal.model_key(fur), first)
        self.assertEqual(portal.model_key(src), bald)

    def test_a_variant_may_tint_the_strands_in_its_own_way(self):
        look = self.root / 'Pink'
        (look / 'maps').mkdir(parents=True)
        (look / 'maps/Body_BaseColor.png').write_bytes(self.picture.read_bytes())
        base = {'blend': self.glb, 'maps': {'Body': {'basecolor': 'body.png'}}, 'label': 'paint', 'hair': {'strands': 'lod0.npz', 'tint': {'crest': .42, 'tail': .8}, 'share': 1, 'wide': 1}}
        with patch.object(portal, 'attempt_dirs', return_value=[]), patch.object(portal, 'rel', side_effect=str):
            for note, crest in (({}, .42), ({'hair_tint': {'crest': .95}}, .95)):
                (look / 'variant.json').write_text(json.dumps(note), encoding='utf8')
                self.assertEqual(portal.variant_source(None, PIECE, look, base)['hair']['tint'], {'crest': crest, 'tail': .8})
        self.assertEqual(base['hair']['tint']['crest'], .42)                        # the original keeps its own

    def test_fur_that_does_not_fit_leaves_the_model_without_it(self):
        path = HairMeshCase.strands(self, up=1.)                                    # moves with the skin in x and y, not in height
        with np.load(path) as z:
            data = dict(z)
        data['co'] = data['co'] * 3
        np.savez(path, **data)
        bald, out, log = self.root / 'k-bald.glb', self.root / 'k.glb', self.root / 'k.log'
        bald.write_bytes(self.glb.read_bytes())
        bald.with_suffix('.json').write_text('{"triangles": 800}', encoding='utf8')
        src = {'maps': {'Body': {'basecolor': str(self.picture)}}, 'hair': {'strands': str(path), 'tint': {}, 'share': 1, 'wide': 1}}
        portal.grow(bald, src, out, log)
        self.assertTrue(portal.ready(out))
        self.assertFalse(bald.exists())
        self.assertIn('HAIR LEFT OUT', log.read_text(encoding='utf8'))
        self.assertEqual(json.loads(out.with_suffix('.json').read_text(encoding='utf8')), {'triangles': 800})


if __name__ == '__main__':
    unittest.main()
