"""The writing of the clips without Blender. Run: python -m unittest discover -s Pipeline/rig/tests -p test_body_clips.py"""
import json
import shutil
import sys
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parents[2] / 'scene')]
import body_anim_stage  # noqa: E402
import body_clips  # noqa: E402
import fbx  # noqa: E402
import toolbox  # noqa: E402
import uzsource  # noqa: E402

ROOT = HERE.parents[3]
CO = np.array([[x, y, z] for x in (0, 1) for y in (0, 1) for z in (0, 2)], float) / 10
TRI = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6], [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]])


def spin(axis, degrees):
    """Turn, w first."""
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    return np.r_[np.cos(np.radians(degrees) / 2), np.sin(np.radians(degrees) / 2) * axis]


def rig():
    """root, pelvis, chest on the pelvis, a tail on the pelvis, a hand on the chest: in the order of the tree, which is not the one of bones.json."""
    turn = [body_clips.matrices(spin(*t)) for t in (((0, 0, 1), 0), ((1, 0, 0), 90), ((1, .3, 0), 80), ((0, 1, 1), 40), ((.2, 1, .4), 130))]
    rest = np.tile(np.eye(4), (5, 1, 1))
    rest[:, :3, :3], rest[:, :3, 3] = turn, [[0, 0, 0], [0, 0, .05], [0, 0, .1], [.05, 0, .15], [0, .05, .05]]
    bones = [{'name': n, 'parent': p, 'deform': d, 'length': .1} for n, p, d in (('root', -1, False), ('pelvis', 0, True), ('chest', 1, True), ('hand', 2, True), ('tail', 1, True))]
    scene = toolbox.triangles('Body_Low', CO, TRI, attributes=[{'name': 'rib_cage', 'domain': 'vertex', 'values': np.arange(8, dtype=np.uint8) % 2}])
    count = np.full(8, 2)
    scene['meshes'][0]['skin'] = {'offsets': np.r_[0, np.cumsum(count)].astype(np.uint32), 'bones': np.tile([1, 2], 8).astype(np.uint32), 'weights': np.tile([.25, .75], 8)}
    scene.update(bones=bones, rest=rest, name='Body')
    return scene


class BodyClips(unittest.TestCase):
    def setUp(self):
        self.out = ROOT / '_tmp/blender-free-clips' / f'test-{self._testMethodName}'
        shutil.rmtree(self.out, ignore_errors=True)
        self.out.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.out, True)
        uzsource.write(self.out / 'rig.uzsource', rig())
        self.clips = [{'name': 'nod', 'fps': 30, 'frames': 3, 'loop': True, 'markers': [{'name': 'step', 'frame': 2}]}, {'name': 'hop', 'fps': 30, 'frames': 2, 'loop': False, 'markers': []}]
        still = np.tile([1., 0, 0, 0], (4, 5, 1))
        nod, hop = still.copy(), still[:3].copy()
        for f in range(4):                                     # bones.json: root, pelvis, chest, tail, hand
            nod[f, 2], nod[f, 4] = spin((1, 0, 0), 70 * f), spin((0, 1, 0), 15)
        nod[2] *= -1                                           # the same turn written the other way round
        self.arrays = {'nod__turn': nod, 'nod__shift': np.zeros((4, 5, 3)), 'hop__turn': hop, 'hop__move': np.array([[0, 0, 0], [0, .1, .2], [0, 0, 0]])}
        self.arrays['nod__shift'][1:, 3] = 0, 0, .03

    def make(self, **change):
        (self.out / 'clips.json').write_text(json.dumps({'clips': self.clips}))
        np.savez(self.out / 'clips.npz', **{k: v for k, v in {**self.arrays, **change}.items() if v is not None})
        body_clips.apply(self.out / 'rig.uzsource', self.out / 'made', self.out / 'clips.json', self.out / 'clips.npz', 'Body')
        return self.out / 'made'

    def by_hand(self, name):
        """(heads, turns) of every bone of bones.json, frame by frame, straight from the arrays: turns in the axes of the world."""
        scene = rig()
        order = body_clips.levels(scene)
        names, head = [scene['bones'][i]['name'] for i in order], scene['rest'][order, :3, 3]
        parent = [order.index(scene['bones'][i]['parent']) if i else -1 for i in order]
        turn = self.arrays[name + '__turn']
        shift = self.arrays.get(name + '__shift')
        if shift is None:
            shift = np.zeros((*turn.shape[:2], 3))
            shift[:, names.index('pelvis')] = self.arrays[name + '__move']
        at, spun = np.zeros_like(shift), np.zeros((*turn.shape[:2], 3, 3))
        for f in range(len(turn)):
            for b, p in enumerate(parent):
                own = body_clips.matrices(turn[f, b])
                at[f, b] = head[b] + shift[f, b] if p < 0 else at[f, p] + spun[f, p] @ (head[b] - head[p] + shift[f, b])
                spun[f, b] = own if p < 0 else spun[f, p] @ own
        return names, at, spun

    def test_dump_tells_the_rig_in_the_order_of_the_arrays(self):
        body_clips.dump(self.out / 'rig.uzsource', self.out)
        bones, z = json.loads((self.out / 'bones.json').read_text()), np.load(self.out / 'rig.npz')
        self.assertEqual(list(bones), ['root', 'pelvis', 'chest', 'tail', 'hand'])
        self.assertEqual((bones['hand']['parent'], bones['root']['parent'], bones['root']['deform'], bones['tail']['deform']), ('chest', None, False, True))
        np.testing.assert_allclose(np.linalg.norm(np.subtract(bones['hand']['tail'], bones['hand']['head'])), .1)
        self.assertEqual(z['groups'].tolist(), ['pelvis', 'chest', 'hand', 'tail'])
        np.testing.assert_array_equal(z['T'], TRI)
        np.testing.assert_array_equal(z['cage'], np.arange(8) % 2 == 1)
        np.testing.assert_allclose(z['vals'][z['cols'] == 1], .75)

    @unittest.skipUnless(any(p.is_file() for p in fbx.places()), 'UzToolbox is not built')
    def test_the_bones_stand_where_the_arrays_put_them(self):
        out = self.make()
        back, scene = np.load(out / 'readback.npz'), uzsource.read(out / 'animations.uzsource')
        for name in ('nod', 'hop'):
            np.testing.assert_allclose(back[name], self.by_hand(name)[1], atol=1e-9)
        spins = scene['clips'][0]['rotation']
        self.assertGreater((spins[1:] * spins[:-1]).sum(-1).min(), 0)                        # no turn jumps to its other sign
        told = json.loads((out / 'readback.json').read_text())
        self.assertEqual((told['nod']['dense_rotation_bones'], told['nod']['markers'], told['hop']['fbx']), (1, [['step', 2]], 'A_Body_hop.fbx'))
        self.assertTrue((out / 'animations.blend').is_file())

    @unittest.skipUnless(any(p.is_file() for p in fbx.places()), 'UzToolbox is not built')
    def test_the_fbx_puts_them_there_too(self):
        """Read back by import.fbx; the turn of a bone is laid against the one of the arrays, so a wrong axis is seen as well."""
        out = self.make()
        for name in ('nod', 'hop'):
            read = self.out / f'read-{name}'
            fbx.run([toolbox.program('import.fbx'), 'op', 'import.fbx', out / 'fbx' / f'A_Body_{name}.fbx', '--output-dir', read], 'import.fbx')
            scene = uzsource.read(next(read.glob('*.uzsource')))
            order, (names, at, spun), rest = body_clips.levels(scene), self.by_hand(name), rig()
            clip = scene['clips'][0]
            have = [scene['bones'][i]['name'] for i in order]
            turned = body_clips.matrices(clip['rotation'][..., [3, 0, 1, 2]])
            for i in order:
                parent = scene['bones'][i]['parent']
                turned[:, i] = turned[:, parent] @ turned[:, i] if parent >= 0 else turned[:, i]
            places = body_clips.heads(scene, order, clip)
            at_rest = {b['name']: m[:3, :3] for b, m in zip(rest['bones'], rest['rest'])}
            self.assertEqual(set(have), {'root', 'pelvis', 'chest', 'tail', 'hand'})
            for k, bone in enumerate(have):
                b = names.index(bone)
                np.testing.assert_allclose(places[:, k], at[:, b], atol=1e-6, err_msg=f'{name} {bone}')
                if bone != 'root':
                    np.testing.assert_allclose(turned[:, order[k]], spun[:, b] @ at_rest[bone], atol=1e-6, err_msg=f'{name} {bone}')

    @unittest.skipUnless(any(p.is_file() for p in fbx.places()), 'UzToolbox is not built')
    def test_it_writes_over_an_older_set(self):
        self.make()
        self.arrays['hop__move'][1] = 0, 0, .4
        np.testing.assert_allclose(np.load(self.make() / 'readback.npz')['hop'][1, 0], [0, 0, 0], atol=1e-9)
        np.testing.assert_allclose(np.load(self.out / 'made/readback.npz')['hop'][1, 1], [0, 0, .45], atol=1e-9)

    @unittest.skipUnless(any(p.is_file() for p in fbx.places()), 'UzToolbox is not built')
    def test_without_fbx_everything_else_is_the_same(self):
        whole = self.make()
        with self.assertRaises(body_clips.Refused):              # the FBX of the set before would stand beside the new clips
            body_clips.apply(self.out / 'rig.uzsource', whole, self.out / 'clips.json', self.out / 'clips.npz', 'Body', with_fbx=False)
        bare = self.out / 'bare'
        body_clips.main(['apply', '--rig', str(self.out / 'rig.uzsource'), '--out', str(bare), '--clips', str(self.out / 'clips.json'), '--arrays', str(self.out / 'clips.npz'), '--name', 'Body', '--no-fbx'])
        self.assertEqual(sorted(p.name for p in bare.iterdir()), sorted(p.name for p in whole.iterdir() if p.name != 'fbx'))
        self.assertEqual((bare / 'animations.uzsource').read_bytes(), (whole / 'animations.uzsource').read_bytes())
        self.assertEqual({r['fbx'] for r in json.loads((bare / 'readback.json').read_text()).values()}, {None})
        self.assertGreaterEqual((bare / 'animations.uzsource').stat().st_mtime, (bare / 'animations.blend').stat().st_mtime)    # else the catalogue takes it for outdated

    def test_arrays_that_cannot_be_right_are_refused_before_a_file_is_written(self):
        gone, none, flat = self.arrays['nod__turn'].copy(), self.arrays['nod__turn'].copy(), self.arrays['nod__shift'][:3]
        gone[1, 1], none[1, 1, 0] = 0, np.nan
        for change in ({'nod__turn': gone}, {'nod__turn': none}, {'nod__shift': flat}, {'nod__turn': self.arrays['nod__turn'][:, :4]}, {'nod__turn': None}, {'hop__move': None}, {'hop__move': np.zeros((9, 3))}):
            with self.subTest(list(change)), self.assertRaises(body_clips.Refused):
                self.make(**change)
        self.clips.append(self.clips[0])
        with self.assertRaises(body_clips.Refused):
            self.make()
        self.assertEqual([p.name for p in (self.out / 'made').iterdir()], [])

    def test_the_stage_gives_only_the_writing_to_the_new_tool(self):
        log, seen, held = self.out / 'log', [], body_anim_stage.in_blender
        body_anim_stage.in_blender = lambda *a: seen.append(a)
        self.addCleanup(setattr, body_anim_stage, 'in_blender', held)
        body_anim_stage.written(None, body_anim_stage.HERE / 'quadruped_rom_blender.py', ['--rig', 'x'], log, 1)
        self.assertEqual(len(seen), 1)
        body_anim_stage.written(None, body_anim_stage.OLD, ['dump', '--rig', self.out / 'rig.blend', '--out', self.out], log, 1)      # the .uzsource beside it is read
        self.assertTrue((self.out / 'bones.json').is_file())
        for args in (['dump', '--rig', self.out / 'none.blend', '--out', self.out], ['apply', '--rig', self.out / 'rig.blend', '--out', self.out, '--review', self.out]):
            with self.assertRaises(body_anim_stage.common.Failed):
                body_anim_stage.written(None, body_anim_stage.OLD, args, log, 1)
        self.assertEqual(len(seen), 1)
        with self.assertRaises(SystemExit):
            body_anim_stage.main(['chain_quadruped'])

    def test_a_rig_that_is_a_document_gives_the_clips_its_own_hash(self):
        import hexapod_anim_stage as stage
        given, held = [], stage.main

        def run(argv):
            given.append(argv)
            for name in ('clips.json', 'anim-report.json'):
                (self.out / name).write_text(json.dumps({'rig_sha256': 'of the blend', 'clips': [], **({'rig': 'rig.blend'} if name != 'clips.json' else {})}))
            return 0
        stage.main = run
        self.addCleanup(setattr, stage, 'main', held)
        self.addCleanup(setattr, body_anim_stage.common, 'blender', body_anim_stage.common.blender)
        told = lambda: [json.loads((self.out / n).read_text())['rig_sha256'] for n in ('clips.json', 'anim-report.json')]
        argv = ['hexapod', '--rig', str(self.out / 'rig.uzsource'), '--out', str(self.out), '--name', 'Body']
        with self.assertRaises(SystemExit):                      # no rig.blend beside it
            body_anim_stage.main(argv)
        (self.out / 'rig.blend').write_bytes(b'blend')
        self.assertEqual(body_anim_stage.main(argv), 0)
        self.assertEqual((given[-1][1], told()), (str(self.out / 'rig.blend'), [stage.base.digest(self.out / 'rig.uzsource')] * 2))
        body_anim_stage.main(['hexapod', '--rig', str(self.out / 'rig.blend'), '--out', str(self.out), '--name', 'Body'])
        self.assertEqual(told(), ['of the blend'] * 2)


if __name__ == '__main__':
    unittest.main()
