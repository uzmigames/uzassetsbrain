"""python -m unittest discover -s Pipeline/scene/tests : the GLB of a scene document. A strip of two materials on four bones and a blade in the hand, made here."""
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import glb  # noqa: E402
from glb import Rotation, hair_mesh  # noqa: E402


def frame(turn, place):
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = Rotation.from_euler('xyz', turn, degrees=True).as_matrix(), place
    return m


def scene(many=2):
    """`many`: bones on the last point."""
    bones = [{'name': n, 'parent': p, 'deform': d} for n, p, d in (('root', -1, False), ('hold', 0, False), ('pelvis', 1, True), ('leg_l', 2, True), ('leg_r', 2, True), ('toe_l', 3, True), ('toe_r', 4, True), ('socket', 2, False))]
    rest = np.array([frame((0, 0, 180), (0, 0, 0)), frame((10, 0, 0), (0, 0, .5)), frame((90, 5, 0), (0, .02, 1)), frame((-85, 0, 12), (.1, 0, .9)), frame((-85, 0, -12), (-.1, 0, .9)),
                     frame((-20, 0, 0), (.1, -.1, .1)), frame((-20, 0, 0), (-.1, -.1, .1)), frame((0, 0, 0), (0, 0, 1))])
    co = np.array([(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1), (0, 0, 2), (1, 0, 2)], float)
    tri = np.array([(0, 1, 2), (0, 2, 3), (3, 2, 5), (3, 5, 4)])
    flat = np.tile((0, -1., 0), (12, 1))
    flat[6:] = (.6, -.8, 0)                                                      # the edge between the materials is hard
    skins = [((2,), (1.,))] * 5 + [((2, 3, 4, 5, 6)[:many], (.1, .2, .3, .15, .25)[:many])]
    skin = {'offsets': np.r_[0, np.cumsum([len(b) for b, _ in skins])].astype(np.uint32), 'bones': np.concatenate([b for b, _ in skins]).astype(np.uint32), 'weights': np.concatenate([w for _, w in skins])}
    strip = {'name': 'Strip', 'node': 'SKM_Strip', 'positions': co, 'corners': tri.ravel(), 'corner_normals': flat, 'uv': [{'name': 'UVMap', 'values': (co[tri.ravel()][:, [0, 2]] / 2).astype('f4')}],
             'materials': [0, 1], 'face_materials': np.array([0, 0, 1, 1]), 'skin': skin, 'properties': {'specular': '{"Hair": 0.15}'}}
    blade = {'name': 'Blade', 'positions': co[:4] + 3, 'face_sizes': np.array([4]), 'corners': np.arange(4), 'vertex_normals': np.tile((0, 0, 1.), (4, 1)), 'materials': [0], 'face_materials': np.array([0])}
    looks = [{'name': 'Body', 'base_color_map': 'maps/b.png', 'normal_map': 'maps/n.png', 'orm_map': 'maps/o.png', 'emissive_map': 'maps/e.png', 'emissive_color': [1, 1, 1], 'emissive_factor': 1.},
             {'name': 'Hair', 'base_color_map': 'maps/b.png', 'alpha_cutoff': .333, 'two_sided': True, 'roughness': .4, 'metallic': 0.}]
    return {'schema': 'uzasset.source/2', 'name': 'Test', 'materials': looks, 'bones': bones, 'rest': rest, 'meshes': [strip, blade], 'clips': []}


def png(value):
    chunk = lambda kind, data: struct.pack('>I', len(data)) + kind + data + struct.pack('>I', zlib.crc32(kind + data))
    return b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', 1, 1, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(bytes([0, value, value, value]))) + chunk(b'IEND', b'')


class Written(unittest.TestCase):
    def setUp(self):
        self.room = tempfile.TemporaryDirectory(dir=Path(__file__).parent, prefix='.glb-')
        self.addCleanup(self.room.cleanup)
        self.folder = Path(self.room.name)
        (self.folder / 'maps').mkdir()
        for k, name in enumerate('bnoe'):
            (self.folder / f'maps/{name}.png').write_bytes(png(40 * k))

    def file(self, made, **more):
        told = glb.write(made, self.folder / 'out.glb', **more)
        return (*hair_mesh.read(self.folder / 'out.glb'), told)

    def values(self, doc, blob, mesh=0, primitive=0):
        p = doc['meshes'][mesh]['primitives'][primitive]
        return {k: hair_mesh.values(doc, blob, at) for k, at in p['attributes'].items()}, hair_mesh.values(doc, blob, p['indices']).ravel()

    def test_points_and_sections(self):
        made = scene()
        doc, blob, told = self.file(made)
        self.assertEqual([n['name'] for n in doc['nodes'] if 'mesh' in n], ['SKM_Strip', 'Blade'])
        self.assertEqual([len(m['primitives']) for m in doc['meshes']], [2, 1])
        mesh = made['meshes'][0]
        for k, corners in enumerate((range(6), range(6, 12))):
            v, index = self.values(doc, blob, 0, k)
            at = mesh['corners'][list(corners)]
            np.testing.assert_allclose(v['POSITION'][index], mesh['positions'][at][:, [0, 2, 1]] * (1, 1, -1), atol=1e-7)
            np.testing.assert_allclose(v['NORMAL'][index], mesh['corner_normals'][list(corners)][:, [0, 2, 1]] * (1, 1, -1), atol=1e-7)
            np.testing.assert_allclose(v['TEXCOORD_0'][index], mesh['uv'][0]['values'][list(corners)] * (1, -1) + (0, 1), atol=1e-7)
            self.assertEqual(len(v['POSITION']), 4)
        v, index = self.values(doc, blob, 1)
        self.assertEqual(index.tolist(), [0, 1, 2, 0, 2, 3])                      # the square as a fan
        self.assertEqual(told, {'bones': 7, 'vertices': 12, 'triangles': 6})

    def test_bones_stand_where_they_stood(self):
        made = scene()
        for all_bones in (False, True):
            doc, blob, _ = self.file(made, all_bones=all_bones)
            nodes, joints = doc['nodes'], doc['skins'][0]['joints']
            self.assertEqual('socket' in [nodes[j]['name'] for j in joints], all_bones)
            self.assertIn('hold', [nodes[j]['name'] for j in joints])            # it does not deform but carries the pelvis
            bind = hair_mesh.values(doc, blob, doc['skins'][0]['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1)
            above = {c: i for i, n in enumerate(nodes) for c in n.get('children', ())}
            for j, inverse in zip(joints, bind):
                world, i = np.eye(4), j
                while i is not None:
                    own = np.eye(4)
                    own[:3, :3], own[:3, 3] = Rotation.from_quat(nodes[i].get('rotation', (0, 0, 0, 1))).as_matrix(), nodes[i].get('translation', (0, 0, 0))
                    world, i = own @ world, above.get(i)
                np.testing.assert_allclose(inverse @ world, np.eye(4), atol=1e-6)
                old = made['rest'][[b['name'] for b in made['bones']].index(nodes[j]['name'])]
                np.testing.assert_allclose(world[:3, 3], glb.UP @ old[:3, 3], atol=1e-6)
            self.assertEqual(len(doc['skins']), 1)

    def test_blade_without_weights_stands_alone(self):
        doc, _, _ = self.file(scene())
        blade = next(i for i, n in enumerate(doc['nodes']) if n['name'] == 'Blade')
        self.assertNotIn('skin', doc['nodes'][blade])
        self.assertIn(blade, doc['scenes'][0]['nodes'])

    def test_five_bones_on_a_point(self):
        doc, blob, _ = self.file(scene(5))
        v, index = self.values(doc, blob, 0, 1)
        names = [doc['nodes'][j]['name'] for j in doc['skins'][0]['joints']]
        at = index[4]                                                             # its corner on point 5
        held = {names[j]: w for s in (0, 1) for j, w in zip(v[f'JOINTS_{s}'][at], v[f'WEIGHTS_{s}'][at]) if w}
        for name, weight in {'pelvis': .1, 'leg_l': .2, 'leg_r': .3, 'toe_l': .15, 'toe_r': .25}.items():
            self.assertAlmostEqual(held[name], weight, 6)
        self.assertNotIn('JOINTS_1', self.values(doc, blob, 0, 0)[0])
        doc, blob, _ = self.file(scene(5), most=4)
        v, index = self.values(doc, blob, 0, 1)
        self.assertNotIn('JOINTS_1', v)
        np.testing.assert_allclose(v['WEIGHTS_0'][index[4]], np.array([.3, .25, .2, .15]) / .9, atol=1e-7)
        doc, blob, _ = self.file(scene(5), least=.12)                             # the lightest, .1, goes
        v, index = self.values(doc, blob, 0, 1)
        self.assertNotIn('JOINTS_1', v)
        self.assertAlmostEqual(float(v['WEIGHTS_0'][index[4]].min()), .15 / .9, 6)

    def test_materials(self):
        doc, blob, _ = self.file(scene(), pictures=self.folder)
        body, hair = doc['materials']
        self.assertEqual(len(doc['images']), 4)                                   # the colour that both wear is stored once
        self.assertEqual(body['pbrMetallicRoughness']['baseColorTexture'], hair['pbrMetallicRoughness']['baseColorTexture'])
        self.assertEqual((hair['alphaMode'], hair['alphaCutoff'], hair['doubleSided']), ('MASK', .333, True))
        self.assertAlmostEqual(hair['extensions']['KHR_materials_specular']['specularFactor'], .3)
        self.assertEqual(doc['extensionsUsed'], ['KHR_materials_specular'])
        self.assertEqual((body['emissiveFactor'], 'alphaMode' in body, 'doubleSided' in body, 'extensions' in body), ([1, 1, 1], False, False, False))
        view = doc['bufferViews'][doc['images'][doc['textures'][body['normalTexture']['index']]['source']]['bufferView']]
        self.assertEqual(bytes(blob[view['byteOffset']:view['byteOffset'] + view['byteLength']]), (self.folder / 'maps/n.png').read_bytes())
        self.assertNotIn('images', self.file(scene())[0])

    def test_colours_and_tangents(self):
        made = scene()
        made['meshes'][0]['colors'] = [{'name': 'ID', 'values': np.tile((.5, 0, 1, 1), (12, 1))}]
        made['meshes'][0]['corner_tangents'] = np.tile((0, 0, 1., -1), (12, 1))
        doc, blob, _ = self.file(made)
        v, _ = self.values(doc, blob)
        self.assertTrue((v['COLOR_0'] == 1).all())
        np.testing.assert_allclose(v['COLOR_1'][0], (.21404, 0, 1, 1), atol=1e-4)
        np.testing.assert_allclose(v['TANGENT'][0], (0, 1, 0, -1), atol=1e-7)

    def test_refused(self):
        lost, bare, wild = scene(), scene(), scene()
        lost['meshes'][0]['corners'] = lost['meshes'][0]['corners'] + 5
        bare['meshes'][0]['skin']['weights'] = bare['meshes'][0]['skin']['weights'] * 0
        wild['meshes'][0]['corner_normals'][3, 1] = np.nan
        for made in (lost, bare, wild):
            self.assertRaises(glb.Refused, glb.write, made, self.folder / 'bad.glb')
        (self.folder / 'maps/o.png').unlink()
        self.assertRaises(glb.Refused, glb.write, scene(), self.folder / 'bad.glb', pictures=self.folder)
        self.assertFalse((self.folder / 'bad.glb').exists())


    def back(self, made):
        glb.write(made, self.folder / 'out.glb', pictures=self.folder)
        return glb.read(self.folder / 'out.glb', self.folder / 'read')

    def test_read_gives_what_was_written(self):
        """Positions, normals and UV at every corner, the sections, the maps byte by byte; the skin stands where the document stood."""
        made = scene()
        again = self.back(made)
        self.assertEqual({m['node'] for m in again['meshes']}, {'SKM_Strip', 'Blade'})
        strip, old = next(m for m in again['meshes'] if m['node'] == 'SKM_Strip'), made['meshes'][0]
        np.testing.assert_allclose(strip['positions'][strip['corners']], old['positions'][old['corners']], atol=1e-6)
        np.testing.assert_allclose(strip['corner_normals'], old['corner_normals'], atol=1e-6)
        np.testing.assert_allclose(strip['uv'][0]['values'], old['uv'][0]['values'], atol=1e-6)
        self.assertEqual([again['materials'][strip['materials'][s]]['name'] for s in strip['face_materials']], ['Body', 'Body', 'Hair', 'Hair'])
        for key in ('base_color_map', 'normal_map', 'orm_map', 'emissive_map'):
            self.assertEqual((self.folder / 'read' / again['materials'][0][key]).read_bytes(), (self.folder / made['materials'][0][key]).read_bytes(), key)
        self.assertEqual((again['materials'][1]['two_sided'], round(again['materials'][1]['alpha_cutoff'], 3)), (True, .333))

    def test_read_multiplies_the_map_with_the_factors(self):
        """As glTF says: a metallic factor of 0 is no metal whatever the map holds, half the roughness factor is half the map; occlusion stays, factors of 1 leave the file alone."""
        made = scene()
        glb.write(made, self.folder / 'out.glb', pictures=self.folder)
        doc, blob = hair_mesh.read(self.folder / 'out.glb')
        old = np.asarray(Image.open(self.folder / made['materials'][0]['orm_map']).convert('RGB')).astype(float)
        self.assertGreater(old[..., 2].max(), 0)
        for factors, expected in (((.5, 0), (1, .5, 0)), ((1, .25), (1, 1, .25))):
            doc['materials'][0]['pbrMetallicRoughness'].update(zip(('roughnessFactor', 'metallicFactor'), factors))
            hair_mesh.write(self.folder / 'out.glb', doc, blob)
            again = glb.read(self.folder / 'out.glb', self.folder / 'read')['materials'][0]
            np.testing.assert_allclose(np.asarray(Image.open(self.folder / 'read' / again['orm_map']).convert('RGB')), old * expected, atol=.51)

    def test_read_takes_the_pose_of_the_nodes(self):
        """Every joint under a turned root: the whole skin turns, the mesh without a skin stays."""
        made = scene()
        glb.write(made, self.folder / 'out.glb')
        doc, blob = hair_mesh.read(self.folder / 'out.glb')
        top = next(n for n in doc['nodes'] if n['name'] == 'Armature')
        top['rotation'], top['translation'] = Rotation.from_euler('y', 90, degrees=True).as_quat().tolist(), [0, 1, 0]
        hair_mesh.write(self.folder / 'out.glb', doc, blob)
        again = glb.read(self.folder / 'out.glb', self.folder / 'read')
        turn = Rotation.from_euler('z', 90, degrees=True).as_matrix()
        for new, old, expected in ((m, o, p) for m in again['meshes'] for o, p in ((made['meshes'][0], made['meshes'][0]['positions'] @ turn.T + (0, 0, 1)), (made['meshes'][1], made['meshes'][1]['positions'])) if m['node'] == o.get('node', o['name'])):
            np.testing.assert_allclose(np.unique(new['positions'].round(4) + 0., axis=0), np.unique(expected.round(4) + 0., axis=0), atol=2e-4)

    def test_read_refuses_what_it_cannot_carry(self):
        glb.write(scene(), self.folder / 'out.glb')
        doc, blob = hair_mesh.read(self.folder / 'out.glb')
        for change in ({'extensionsRequired': ['KHR_draco_mesh_compression']}, {'meshes': [{'primitives': [{**doc['meshes'][0]['primitives'][0], 'mode': 1}]}]}):
            hair_mesh.write(self.folder / 'bad.glb', {**doc, **change}, blob)
            with self.assertRaises(glb.Refused):
                glb.read(self.folder / 'bad.glb', self.folder / 'read')


if __name__ == '__main__':
    unittest.main()
