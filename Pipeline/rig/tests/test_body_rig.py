"""The rig of a body without Blender. Run: python -m unittest discover -s Pipeline/rig/tests -p test_body_rig.py"""
import json
import shutil
import sys
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[3]), str(HERE.parents[1]), str(HERE.parents[2] / 'scene'), str(HERE.parents[2] / 'creature')]
import body_rig  # noqa: E402
import low_from_packed  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402
from Pipeline.rig import body_rig_stage  # noqa: E402

CO = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 2)], float) / 10
TRI = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])
LEGEND = {'layers': [{'rgb': [255, 0, 40]}, {'rgb': [0, 200, 90]}]}
RULES = {'up': [[['root', 'tail'], [0, 0, 1]], [[''], [0, -1, 0]]], 'deform': ['mane_']}

# stands in for the measuring script of a body: the upper half hangs on `chest`, listed after two children of `pelvis`; BREAK says what it gets wrong
SCRIPT = '''import json, sys
from pathlib import Path
import numpy as np
mesh, out, *more = sys.argv[1:]
plan = json.loads(Path(more[more.index('--plan') + 1]).read_text()) if '--plan' in more else {}
z = np.load(mesh)
V, out = z['V'], Path(out)
bones = [dict(name='root', head=[0, 0, 0], tail=[0, -.3, 0], parent=None, deform=False), dict(name='pelvis', head=[0, 0, 0], tail=[0, .01, .1], parent='root', deform=True),
         dict(name='tail_01', head=[0, .05, .05], tail=[0, .2, .05], parent='pelvis', deform=False), dict(name='chest', head=[0, 0, .1], tail=[0, 0, .2], parent='pelvis', deform=True),
         dict(name='mane_01', head=[0, .06, .05], tail=[0, .1, .15], parent='tail_01', deform=False)]
if plan.get('break') == 'bone':
    bones = [b for b in bones if b['name'] != 'pelvis']
if plan.get('break') == 'exchanged':
    bones[1], bones[2] = bones[2], bones[1]
rows = np.arange(len(V)) if plan.get('break') != 'weight' else np.arange(1, len(V))
cols = (V[rows, 2] > .1).astype(int)
np.savez(out / 'weights.npz', rows=rows, cols=cols, vals=np.ones(len(rows)))
(out / 'skeleton.json').write_text(json.dumps(dict(bones=bones, bone_count=len(bones), deform_bones=['pelvis', 'chest'], measurement={'height': .2})))
'''

# the same for a chain quadruped: three ribs, a bone too short to be one, and what the mesh and the arguments said
CHAINED = '''import json, sys
from pathlib import Path
import numpy as np
mesh, out, *more = sys.argv[1:]
z, out = np.load(mesh), Path(out)
bones = [dict(name='root', head=[0, 0, 0], tail=[0, -.3, 0], parent=None, deform=False), dict(name='spine', head=[0, 0, 0], tail=[0, .1, 0], parent='root', deform=True),
         dict(name='toe_l', head=[0, 0, .1], tail=[0, 0, .1], parent='spine', deform=False)]
n = len(z['V'])
np.savez(out / 'weights.npz', rows=np.arange(n), cols=np.zeros(n, int), vals=np.ones(n), ribs=np.array([1, 4, 5]))
told = dict.fromkeys(('chain_cut_z', 'mean_edge_m', 'blend_width_m', 'folds', 'mouth_z', 'chains', 'legs', 'plan_joints', 'ratios'), 0)
(out / 'skeleton.json').write_text(json.dumps(dict(bones=bones, bone_count=3, deform_bones=['spine'], rigid={'seen': sorted(z.files), 'points': np.flatnonzero(z['rigid']).tolist() if 'rigid' in z.files else None}, **{**told, 'folds': more})))
'''


def has_export():
    try:
        return bool(toolbox.program('export.blend'))
    except FileNotFoundError:
        return False


def bone(name, parent, head=(0, 0, 0), tail=(0, .1, 0)):
    return {'name': name, 'head': list(head), 'tail': list(tail), 'parent': parent, 'deform': True}


class Frame(unittest.TestCase):
    def test_y_runs_along_the_bone_and_z_looks_to_the_direction(self):
        m, length = body_rig.rest_frame('a', [1, 2, 3], [1, 2, 3.5], (0, -1, 0))
        self.assertAlmostEqual(length, .5)
        np.testing.assert_allclose(m, [[1, 0, 0, 1], [0, 0, -1, 2], [0, 1, 0, 3], [0, 0, 0, 1]], atol=1e-12)
        m, _ = body_rig.rest_frame('b', [0, 0, 0], [.3, -.2, .9], (0, -1, 0))
        np.testing.assert_allclose(m[:3, :3].T @ m[:3, :3], np.eye(3), atol=1e-12)
        self.assertAlmostEqual(np.linalg.det(m[:3, :3]), 1)
        self.assertAlmostEqual(m[:3, 0] @ [0, -1, 0], 0)                        # nothing of the direction is left over sideways
        self.assertGreater(m[:3, 2] @ [0, -1, 0], 0)

    def test_a_bone_along_its_direction_gets_the_shortest_turn_from_world_y(self):
        for tail, up, z in (((0, 0, 1), (0, 0, 1), (0, -1, 0)), ((0, 0, -1), (0, 0, 1), (0, 1, 0)), ((0, -1, 0), (0, -1, 0), (0, 0, 1)), ((0, 1, 0), (0, -1, 0), (0, 0, 1)), ((.0003, 0, 1), (0, 0, 1), (0, -1, 0))):
            m, _ = body_rig.rest_frame('a', [0, 0, 0], tail, up)
            np.testing.assert_allclose(m[:3, 2], z, atol=5e-4)                 # what Blender gave: sac_top, sac_low and position_marker of the Hexapod
            np.testing.assert_allclose(m[:3, 1], np.array(tail) / np.linalg.norm(tail), atol=1e-9)
            np.testing.assert_allclose(m[:3, :3].T @ m[:3, :3], np.eye(3), atol=1e-9)
            self.assertAlmostEqual(np.linalg.det(m[:3, :3]), 1)
        m, _ = body_rig.rest_frame('a', [0, 0, 0], [.0006, 0, 1], (0, 0, 1))           # a little further off the direction counts again
        np.testing.assert_allclose(m[:3, 2], [-1, 0, 0], atol=1e-3)

    def test_a_bone_that_has_no_length_is_refused(self):
        with self.assertRaisesRegex(body_rig.Refused, 'without length'):
            body_rig.rest_frame('a', [1, 1, 1], [1, 1, 1], (0, 0, 1))


class Skeleton(unittest.TestCase):
    def test_a_bone_comes_before_all_that_hangs_on_it_and_that_before_its_neighbour(self):
        bones, rest = body_rig.skeleton([bone('root', None), bone('a', 'root'), bone('b', 'root', (0, 1, 0), (0, 2, 0)), bone('a1', 'a'), bone('mane_', 'b')], {'up': [[[''], [0, 0, 1]]]})
        self.assertEqual([b['name'] for b in bones], ['root', 'a', 'a1', 'b', 'mane_'])
        self.assertEqual([b['parent'] for b in bones], [-1, 0, 1, 0, 3])
        self.assertEqual(rest[3, :3, 3].tolist(), [0, 1, 0])

    def test_bad_skeletons_are_refused(self):
        for bones, why in (([bone('a', 'root')], 'missing'), ([bone('a', 'b'), bone('b', None)], 'comes after'), ([bone('a', None), bone('a', None)], 'two bones')):
            with self.assertRaisesRegex(body_rig.Refused, why):
                body_rig.skeleton(bones, body_rig.RULES)
        with self.assertRaisesRegex(body_rig.Refused, 'no direction'):
            body_rig.skeleton([bone('a', None)], {'up': [[['b'], [0, 0, 1]]]})

    def test_the_rules_of_the_old_builder_are_the_default(self):
        bones, rest = body_rig.skeleton([bone('spine', None), bone('jaw_l', 'spine', (0, 0, 0), (0, 0, .1))], body_rig.RULES)
        self.assertEqual(rest[0, :3, 2].tolist(), [0, 0, 1])
        self.assertEqual(rest[1, :3, 2].tolist(), [0, -1, 0])

    def test_a_bone_that_names_its_own_direction_keeps_it(self):
        _, rest = body_rig.skeleton([bone('spine', None), {**bone('hook1_01', 'spine'), 'up': [1, 0, 0]}], body_rig.RULES)
        self.assertEqual(rest[1, :3, 2].tolist(), [1, 0, 0])

    def test_every_body_has_the_directions_of_its_old_builder(self):
        front, up = [0, -1, 0], [0, 0, 1]
        for body, name, way in (('hexapod', 'coxa_front_l', front), ('hexapod', 'hand_l', up), ('chain_quadruped', 'hand_l', front), ('chain_quadruped', 'chain_01_l_01', front), ('chain_quadruped', 'spine_01', up),
                                ('winged_biped', 'hock_l', front), ('winged_biped', 'tail_01', up), ('tailed_biped', 'toe1_l', front), ('tailed_biped', 'jaw', up)):
            _, rest = body_rig.skeleton([bone(name, None, tail=(.1, 0, 0))], body_rig.BODIES[body][1])
            self.assertEqual(rest[0, :3, 2].tolist(), way, f'{body} {name}')

    def test_a_wing_bone_looks_out_of_the_skin_of_its_own_wing(self):
        with mock.patch.object(body_rig, 'Wings', lambda measured: mock.Mock(plane={'l': (0, 0, [1, 0, 0]), 'r': (0, 0, [0, 1, 0])})):
            rules = body_rig.wing_directions({'bones': [bone('hand_l', None), bone('web1_r', None), bone('thigh_l', None)]})
        self.assertEqual(rules, [[('hand_l',), [1, 0, 0]], [('web1_r',), [0, 1, 0]]])

    def test_a_bone_too_short_stands_up_with_the_least_length(self):
        bones, short = body_rig.lengthened([bone('a', None), bone('b', 'a', (1, 2, 3), (1, 2, 3.001))], .01)
        self.assertEqual((short, bones[0]['tail'], bones[1]['tail']), (['b'], [0, .1, 0], [1, 2, 3.01]))


class Skin(unittest.TestCase):
    BONES = [{'name': 'root'}, {'name': 'b'}, {'name': 'a'}]

    def test_weights_go_to_their_bones_vertex_by_vertex(self):
        s = body_rig.skin({'rows': [1, 0, 1], 'cols': [1, 0, 0], 'vals': [.25, 1., .75]}, ['a', 'b'], self.BONES, 2)
        self.assertEqual((s['offsets'].tolist(), s['bones'].tolist(), s['weights'].tolist()), ([0, 1, 3], [2, 2, 1], [1, .75, .25]))

    def test_bad_weights_are_refused(self):
        for rows, cols, vals, why in (([0], [0], [1.], '1 vertices without'), ([0, 1], [0, 0], [1., .5], '1 vertices without'), ([0, 1, 2], [0, 0, 0], [1.] * 3, 'does not exist'), ([0, 1], [0, 2], [1.] * 2, 'does not exist'),
                                      ([0, 1], [0, 0], [1., np.nan], 'no number'), ([0, 0, 1], [0, 0, 0], [.5, .5, 1.], 'two weights')):
            with self.assertRaisesRegex(body_rig.Refused, why):
                body_rig.skin({'rows': rows, 'cols': cols, 'vals': vals}, ['a', 'b'], self.BONES, 2)
        with self.assertRaisesRegex(body_rig.Refused, 'not in the skeleton'):
            body_rig.skin({'rows': [0], 'cols': [0], 'vals': [1.]}, ['c'], self.BONES, 1)


class Build(unittest.TestCase):
    def setUp(self):
        self.at = HERE.parent / 'body_rig.scratch'      # inside the project
        self.at.mkdir()
        self.addCleanup(shutil.rmtree, self.at)
        (self.at / 'measure.py').write_text(SCRIPT)
        z = {'co': CO + [.3, .1, 0], 'tri': TRI, 'part': np.repeat([0, 1], 6), 'names': np.array(['Skin', 'Horn']), 'mat': np.array([1, 0]), 'uv': np.random.default_rng(0).random((12, 3, 2))}
        self.low = self.at / 'low.uzsource'
        low_from_packed.write(low_from_packed.scene(z, LEGEND, 'Box_Low', 'Body'), self.low)

    def build(self, **plan):
        (self.at / 'plan.json').write_text(json.dumps(plan))
        return body_rig.build(self.low, self.at / 'rig', self.at / 'measure.py', self.at / 'plan.json', 4, RULES)

    @unittest.skipUnless(has_export(), 'no UzAsset3D.exe with export.blend')
    def test_a_body_from_its_low_to_the_files_of_the_rig(self):
        doc = uzsource.read(self.low)
        doc['meshes'][0]['vertex_normals'] = np.tile([0., 0, 1], (8, 1))                 # as the converter writes a smooth low of Blender
        uzsource.write(self.low, doc)
        report = self.build()
        made = self.at / 'rig'
        self.assertEqual(sorted(p.name for p in made.iterdir()), ['rig-report.json', 'rig.blend', 'rig.uzsource', 'work'])
        self.assertEqual((report['bone_count'], report['deform_bone_count'], report['max_influences'], report['ground_translation_m']), (5, 2, 1, [-.35, -.15, 0]))
        doc = uzsource.read(made / 'rig.uzsource')
        low = doc['meshes'][0]
        self.assertNotIn('vertex_normals', low)
        self.assertEqual([b['name'] for b in doc['bones']], ['root', 'pelvis', 'tail_01', 'mane_01', 'chest'])
        self.assertEqual([b['deform'] for b in doc['bones']], [False, True, False, True, True])
        self.assertEqual(low['skin']['bones'].tolist(), np.where(CO[:, 2] > .1, 4, 1).tolist())
        np.testing.assert_allclose(low['positions'].min(0), [-.05, -.05, 0], atol=1e-7)
        self.assertEqual(json.loads(low['properties']['part_names']), ['Skin', 'Horn'])
        with np.load(made / 'work/mesh.npz') as z:
            self.assertEqual(z['part'].tolist(), [0] * 6 + [1] * 6)
        with self.assertRaisesRegex(body_rig.Refused, 'nothing is overwritten'):
            self.build()

    @unittest.skipUnless(has_export(), 'no UzAsset3D.exe with export.blend')
    def test_a_chain_quadruped_gets_its_ribs_its_rigid_points_and_its_report(self):
        (self.at / 'chained.py').write_text(CHAINED)
        (self.at / 'plan.json').write_text(json.dumps({'rigid_layers': [1]}))
        report = body_rig.build(self.low, self.at / 'rig', self.at / 'chained.py', self.at / 'plan.json', body='chain_quadruped', chains=4, chain_bones=5)
        doc = uzsource.read(self.at / 'rig/rig.uzsource')
        ribs = next(a for a in doc['meshes'][0]['attributes'] if a['name'] == 'rib_cage')
        self.assertEqual((ribs['domain'], ribs['values'].tolist()), ('vertex', [0, 1, 0, 0, 1, 1, 0, 0]))
        self.assertEqual(report['rigid'], {'layers': [1], 'seen': ['T', 'V', 'rigid'], 'points': np.unique(TRI[:6]).tolist()})        # layer 1 lies on the first six triangles
        self.assertEqual((report['short_bones_lengthened'], report['chain_count'], report['chain_bones'], report['deform_share']), (['toe_l'], 4, 5, .3333))
        self.assertEqual(report['measurement']['folds'], ['--influences', '8', '--plan', str(self.at / 'plan.json'), '--chains', '4', '--chain-bones', '5'])
        self.assertNotIn('deform_bones_without_vertices', report)
        self.assertAlmostEqual(doc['bones'][2]['length'], .001)                          # 0.005 of 0.2 m

    def test_only_some_bodies_need_a_part_map(self):
        bare = {'meshes': [{**uzsource.read(self.low)['meshes'][0], 'properties': {}}]}
        self.assertIsNone(body_rig.the_low(bare, mapped=False)[3])
        self.assertEqual([b for b, (_, _, mapped, _) in body_rig.BODIES.items() if mapped], ['hexapod', 'winged_biped'])

    def test_what_the_measuring_script_gets_wrong_is_refused_and_leaves_no_rig(self):
        for fault, why in (('bone', 'pelvis is missing'), ('exchanged', 'pelvis is missing or comes after'), ('weight', '1 vertices without')):
            with self.assertRaisesRegex(body_rig.Refused, why):
                self.build(**{'break': fault})
            self.assertEqual([p.name for p in (self.at / 'rig').iterdir()], ['work'])

    def test_a_low_without_its_part_map_or_with_two_meshes_is_refused(self):
        doc = uzsource.read(self.low)
        with self.assertRaisesRegex(body_rig.Refused, 'no part map'):
            body_rig.the_low({'meshes': [{**doc['meshes'][0], 'properties': {}}]})
        with self.assertRaisesRegex(body_rig.Refused, 'one mesh'):
            body_rig.the_low({'meshes': doc['meshes'] * 2})


class Stage(unittest.TestCase):
    def test_every_stage_calls_an_old_builder_that_the_new_one_knows(self):
        import importlib
        for body in body_rig_stage.STAGES:
            name = importlib.import_module(f'Pipeline.rig.{body}_rig_stage').BUILD.name
            self.assertTrue(name.endswith(body_rig_stage.OLD))
            self.assertIn(name.removesuffix(body_rig_stage.OLD), body_rig.BODIES)

    def test_only_the_build_goes_to_the_new_tool_and_blender_is_given_back(self):
        from Pipeline.rig import hexapod_rig_stage, rig_stage
        before, seen = rig_stage.blender, []

        def stage(argv):
            for script in (hexapod_rig_stage.BUILD, hexapod_rig_stage.ROM):
                rig_stage.blender(None, script, ['--low', 'a b.blend'], self.log, 1)
            return argv

        self.log = HERE.parent / 'body_rig_stage.log'
        self.addCleanup(self.log.unlink)
        run = mock.Mock(returncode=0)
        with mock.patch.object(hexapod_rig_stage, 'main', stage), mock.patch.object(body_rig_stage, 'by_blender', lambda *a: seen.append(a[1].name)), \
                mock.patch.object(body_rig_stage.subprocess, 'Popen', return_value=run) as started:
            self.assertEqual(body_rig_stage.main(['hexapod', '--out', 'X']), ['--out', 'X'])
            self.assertEqual(started.call_args.args[0], [sys.executable, str(body_rig_stage.NEW), '--body', 'hexapod', '--low', 'a b.blend'])
            self.assertEqual(seen, ['quadruped_rom_blender.py'])
            self.assertIs(rig_stage.blender, body_rig_stage.by_blender)
            run.returncode = 1
            with self.assertRaisesRegex(rig_stage.Failed, 'body_rig.py failed'):
                body_rig_stage.build(None, hexapod_rig_stage.BUILD, [], self.log, 1)
        rig_stage.blender = before
        self.assertEqual(body_rig_stage.main(['spider']), 2)

    @unittest.skipUnless(has_export(), 'no UzAsset3D.exe with export.blend')
    def test_a_document_is_taken_only_when_it_is_the_low(self):
        from Pipeline.rig import hexapod_rig_stage
        at = HERE.parent / 'body_rig_stage.scratch'
        at.mkdir()
        self.addCleanup(shutil.rmtree, at)
        self.addCleanup(setattr, body_rig_stage, 'document', None)
        z = {'co': CO, 'tri': TRI, 'part': np.repeat([0, 1], 6), 'names': np.array(['Skin', 'Horn']), 'mat': np.array([1, 0]), 'uv': np.random.default_rng(0).random((12, 3, 2))}
        for name, co in (('low', CO), ('other', CO * 1.001)):
            low_from_packed.write(low_from_packed.scene({**z, 'co': co}, LEGEND, 'Box_Low', 'Body'), at / f'{name}.uzsource')
        low_from_packed.write(uzsource.read(at / 'low.uzsource'), at / 'low.blend')
        argv = ['hexapod', '--out', str(at / 'out'), '--low', str(at / 'low.blend'), '--document']
        with mock.patch.object(hexapod_rig_stage, 'main', side_effect=lambda rest: rest) as stage:
            self.assertEqual(body_rig_stage.main([*argv, str(at / 'other.uzsource')]), 2)
            stage.assert_not_called()
            self.assertEqual(body_rig_stage.main([*argv, str(at / 'low.uzsource')]), argv[1:-1])
        run = mock.Mock(returncode=0)
        with mock.patch.object(body_rig_stage.subprocess, 'Popen', return_value=run) as started:
            body_rig_stage.build(None, hexapod_rig_stage.BUILD, ['--low', at / 'low.blend', '--out', at], at / 'log', 1)
        self.assertEqual(started.call_args.args[0][4:6], ['--low', str(at / 'low.uzsource')])


if __name__ == '__main__':
    unittest.main()
