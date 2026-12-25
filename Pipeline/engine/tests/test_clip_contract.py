"""The animation clips in the engine check: the stage folder, the sampled targets and the judge, without Blender or Unreal."""
import copy
import json
import math
from pathlib import Path
import tempfile
import unittest

from Pipeline.engine import clip_contract as contract

RIG = 'a' * 64


def moved(x=0.0, y=0.0, z=0.0, turn=0.0):
    c, s = math.cos(turn), math.sin(turn)
    return [[c, -s, 0, x], [s, c, 0, y], [0, 0, 1, z], [0, 0, 0, 1]]


def anim_folder(folder, rig_sha256, name='X'):
    """A passed output folder of the animation stage: two clips, placeholder files with real hashes."""
    folder = Path(folder)
    (folder / 'fbx').mkdir(parents=True)
    clips = [{'name': 'walk', 'fps': 30, 'frames': 30, 'loop': True,
              'markers': [{'name': 'footstep_fl', 'frame': 0}, {'name': 'footstep_fr', 'frame': 15}], 'failures': []},
             {'name': 'bite', 'fps': 30, 'frames': 20, 'loop': False, 'markers': [{'name': 'contact', 'frame': 9}],
              'failures': []}]
    for clip in clips:
        (folder / 'fbx' / f'A_{name}_{clip["name"]}.fbx').write_bytes(clip['name'].encode())
    (folder / 'animations.blend').write_bytes(b'blend')
    (folder / 'clips.json').write_text(json.dumps(
        {'schema': contract.SCHEMA, 'name': name, 'rig_sha256': rig_sha256, 'clips': clips}))
    (folder / 'anim-report.json').write_text(json.dumps({'status': 'pass', 'failures': [], 'rig_sha256': rig_sha256}))
    return folder


def payload(frames=(0, 8, 15, 22, 30)):
    """A walk of two bones: the spine 1 m up, moving along +Y Blender and turning about Z."""
    return {'schema': contract.PAYLOAD, 'bones': {'root': {'parent': None, 'rest_world_m': moved()},
                                                  'spine': {'parent': 'root', 'rest_world_m': moved(z=1)}},
            'clips': {'walk': {'frames': {str(f): {'root': moved(), 'spine': moved(y=f / 100, z=1, turn=f / 100)}
                                          for f in frames}}}}


def imported():
    still = {'rotation_xyzw': [0, 0, 0, 1], 'scale': [1, 1, 1]}
    return {'root': {'parent': None, 'translation_cm': [0, 0, 0], **still},
            'spine': {'parent': 'root', 'translation_cm': [0, 0, 100], **still}}


def observed(clip, frames=(0, 8, 15, 22, 30)):
    """A clean Unreal read-back of clip (engine_clips_editor.read_clip)."""
    return {'sequence': f'/Game/X/A_X_{clip["name"]}', 'skeleton_matches': True, 'frames': clip['frames'],
            'seconds': clip['frames'] / clip['fps'], 'tracks': ['root', 'spine'], 'loop': clip['loop'],
            'notifies': [{'name': m['name'], 'time': m['frame'] / clip['fps']} for m in clip['markers']],
            'samples': {str(f): {'position_cm': 0.0, 'rotation_rad': 0.0, 'worst_bone': 'root', 'bones': 2} for f in frames}}


class LoadClips(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = anim_folder(Path(self.tmp.name) / 'anim', RIG)

    def edit(self, file, change):
        data = json.loads((self.folder / file).read_text())
        change(data)
        (self.folder / file).write_text(json.dumps(data))

    def test_passed_stage_folder(self):
        result = contract.load_clips(self.folder, 'X', RIG)
        self.assertEqual([c['name'] for c in result['clips']], ['walk', 'bite'])
        self.assertEqual(result['clips'][0]['fbx_sha256'], contract.sha(self.folder / 'fbx/A_X_walk.fbx'))

    def test_every_gap_refused(self):
        def clip(**values):
            return lambda: self.edit('clips.json', lambda d: d['clips'][0].update(values))
        cases = [(lambda: self.edit('anim-report.json', lambda d: d.update(status='fail')), 'did not pass'),
                 (lambda: self.edit('clips.json', lambda d: d.update(name='Y')), "'Y'"),
                 (lambda: self.edit('clips.json', lambda d: d.update(rig_sha256='b' * 64)), 'another rig'),
                 (lambda: (self.folder / 'animations.blend').unlink(), 'animations.blend'),
                 (lambda: (self.folder / 'fbx/A_X_bite.fbx').unlink(), 'no clip FBX'),
                 (lambda: (self.folder / 'fbx/A_X_bite.fbx').write_bytes(b''), 'no clip FBX'),
                 (clip(name='../walk'), 'no clip FBX'), (clip(failures=['x']), 'not a passed clip'),
                 (clip(markers=[{'name': 'contact', 'frame': 31}]), 'outside the clip'), (clip(fps=24), 'one frame rate'),
                 (clip(name='bite'), 'no clip twice'),
                 (lambda: self.edit('clips.json', lambda d: d.update(clips=[])), 'at least one clip')]
        for i, (change, words) in enumerate(cases):
            with self.subTest(words=words):
                self.folder = anim_folder(Path(self.tmp.name) / f'case{i}', RIG)
                change()
                with self.assertRaisesRegex(ValueError, words):
                    contract.load_clips(self.folder, 'X', RIG)
        with self.assertRaisesRegex(ValueError, 'another rig'):
            contract.load_clips(anim_folder(Path(self.tmp.name) / 'norig', RIG), 'X', None)


class Layout(unittest.TestCase):
    def test_sample_frames_hold_both_ends(self):
        self.assertEqual(contract.sample_frames(72), [0, 18, 36, 54, 72])
        self.assertEqual(contract.sample_frames(2), [0, 1, 2])

    def test_contact_tiles_never_share_a_sequence_frame_or_touch_the_rom(self):
        clips = [{'name': n, 'frames': f} for n, f in (('flinch', 15), ('walk', 27), ('idle', 72), ('run', 15))]
        layout = contract.contact_layout(clips)
        self.assertEqual([c['name'] for c in contract.contact_clips(clips)], ['idle', 'walk', 'run'])
        frames = [at for _, _, at in layout]
        self.assertEqual(len(frames), len(set(frames)))
        self.assertGreaterEqual(min(frames), contract.CONTACT_START)
        lengths = {c['name']: c['frames'] for c in clips}
        self.assertTrue(all(frame < lengths[name] for name, frame, _ in layout))
        self.assertEqual([c['name'] for c in contract.contact_clips([{'name': 'roar', 'frames': 9}])], ['roar'])


class Targets(unittest.TestCase):
    def test_mapped_to_unreal_centimetres_with_y_mirrored(self):
        spine = contract.clip_targets(payload(), imported())['walk'][30]['spine']
        self.assertEqual([round(spine[i][3], 6) for i in range(3)], [0, -30, 100])
        self.assertAlmostEqual(math.atan2(spine[1][0], spine[0][0]), -0.3)

    def test_other_rest_hierarchy_or_bones_refused(self):
        for change, words in ((lambda b: b['spine'].update(translation_cm=[0, 0, 101]), 'rest position'),
                              (lambda b: b['spine'].update(parent=None), 'hierarchy'),
                              (lambda b: b.update(extra=b['spine']), 'absent'), (lambda b: b.clear(), 'absent')):
            bones = imported()
            change(bones)
            with self.subTest(words=words), self.assertRaisesRegex(ValueError, words):
                contract.clip_targets(payload(), bones)
        with self.assertRaisesRegex(ValueError, 'payload'):
            contract.clip_targets({'schema': 'other'}, imported())


class Judge(unittest.TestCase):
    CLIP = {'name': 'walk', 'fps': 30, 'frames': 30, 'loop': True,
            'markers': [{'name': 'footstep_fl', 'frame': 0}, {'name': 'footstep_fr', 'frame': 15}]}

    def judged(self, change=lambda o: None):
        data = copy.deepcopy(observed(self.CLIP))
        change(data)
        return contract.judge_clip(self.CLIP, contract.clip_targets(payload(), imported())['walk'], data, imported())

    def test_clean_readback_passes(self):
        self.assertEqual(self.judged(), [])

    def test_every_miss_fails(self):
        for change, words in (
                (lambda o: o.update(sequence=None), 'no sequence'), (lambda o: o.update(skeleton_matches=False), 'no sequence'),
                (lambda o: o.update(frames=29), '29 frames'), (lambda o: o.update(seconds=1.25), '1.25 s'),
                (lambda o: o['tracks'].remove('spine'), r"missing \['spine'\]"),
                (lambda o: o['tracks'].append('tail'), r"extra \['tail'\]"),
                (lambda o: o['samples'].pop('30'), 'sampled frames'),
                (lambda o: o['samples']['15'].update(position_cm=0.2), '0.2000 cm'),
                (lambda o: o['samples']['15'].update(rotation_rad=0.01), '0.01000 rad'),
                (lambda o: o['samples']['15'].update(position_cm=float('nan')), 'nan cm'),
                (lambda o: o['samples']['15'].update(bones=1), '1 bones'),
                (lambda o: o.update(loop=False), 'loop False'), (lambda o: o['notifies'].pop(), 'notifies'),
                (lambda o: o['notifies'][0].update(name='contact'), 'notifies'),
                (lambda o: o['notifies'][1].update(time=0.6), 'notifies')):
            with self.subTest(words=words):
                self.assertRegex(' '.join(self.judged(change)), words)


if __name__ == '__main__':
    unittest.main()
