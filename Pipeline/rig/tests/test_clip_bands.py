"""clip_bands.py on a figure of four joints whose blow is known. Needs numpy."""
import json
import struct
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import clip_bands as cb  # noqa: E402

NAMES = ['pelvis', 'spine_01', 'upperarm_r', 'lowerarm_r', 'hand_r', 'head', 'foot_r']
PARENT = [-1, 0, 1, 2, 3, 1, 0]
PLACE = [(0, 1, 0), (0, .3, 0), (.2, .2, 0), (.3, 0, 0), (.3, 0, 0), (0, .5, 0), (0, -1, 0)]


def swing(seconds, start, end, degrees):
    """The upper arm waits, turns between two moments, waits again."""
    n = round(seconds * 30) + 1
    x = np.clip((np.linspace(0, seconds, n) - start) / (end - start), 0, 1)
    half = np.radians(degrees) * x * x * (3 - 2 * x) / 2
    return np.stack([0 * half, np.sin(half), 0 * half, np.cos(half)], 1).astype('<f4')


def glb(path, clips):
    blob, views, accessors, animations = b'', [], [], []

    def put(a, kind):
        nonlocal blob
        views.append({'buffer': 0, 'byteOffset': len(blob), 'byteLength': a.nbytes})
        accessors.append({'bufferView': len(views) - 1, 'componentType': 5126, 'count': len(a), 'type': kind})
        blob += a.tobytes()
        return len(accessors) - 1

    for name, (seconds, turns) in clips.items():
        times = np.linspace(0, seconds, len(turns)).astype('<f4')
        animations.append({'name': name, 'samplers': [{'input': put(times, 'SCALAR'), 'output': put(turns, 'VEC4')}], 'channels': [{'sampler': 0, 'target': {'node': 2, 'path': 'rotation'}}]})
    nodes = [{'name': n, 'translation': PLACE[i], 'children': [c for c, p in enumerate(PARENT) if p == i]} for i, n in enumerate(NAMES)]
    doc = json.dumps({'asset': {'version': '2.0'}, 'nodes': nodes, 'accessors': accessors, 'bufferViews': views, 'buffers': [{'byteLength': len(blob)}], 'animations': animations}).encode()
    doc += b' ' * (-len(doc) % 4)
    Path(path).write_bytes(struct.pack('<III', 0x46546C67, 2, 28 + len(doc) + len(blob)) + struct.pack('<II', len(doc), 0x4E4F534A) + doc + struct.pack('<II', len(blob), 0x004E4942) + blob)


class ClipBands(unittest.TestCase):
    def setUp(self):
        self.file = Path(__file__).with_name(f'_clip_bands_{self._testMethodName}.glb')
        self.addCleanup(self.file.unlink, missing_ok=True)

    def test_blow_is_found_where_it_was_put(self):
        glb(self.file, {'attack_1': (1.5, swing(1.5, .5, .8, 100))})
        figure, clips = cb.read(self.file)
        r = cb.measure(figure, *clips['attack_1'], 'attack')
        self.assertEqual(r['blow_by'], 'hand_r')
        self.assertAlmostEqual(r['blow_at'] * 1.5, .65, delta=.04)
        self.assertAlmostEqual(r['windup_s'], .5, delta=.07)
        self.assertAlmostEqual(r['blow_s'], .3, delta=.1)
        self.assertAlmostEqual(r['windup_s'] + r['blow_s'] + r['recovery_s'], 1.5, delta=.04)
        self.assertGreater(r['turn_shoulder'], 45)

    def test_a_slow_blow_is_outside(self):
        glb(self.file, {'attack_1': (3.0, swing(3.0, .3, 2.7, 100))})
        figure, clips = cb.read(self.file)
        bands = json.loads(cb.BANDS.read_text(encoding='utf-8'))
        got = {g[0]: g[3] for g in cb.compare(cb.measure(figure, *clips['attack_1'], 'attack'), cb.band_for(bands, 'attack', 'biped', 'man'))}
        self.assertEqual(got['blow_s'], 'high')
        self.assertEqual(got['seconds'], 'high')

    def test_a_still_clip_has_only_its_length(self):
        glb(self.file, {'idle': (1.0, swing(1.0, 0, 1, 0))})
        figure, clips = cb.read(self.file)
        self.assertEqual(cb.measure(figure, *clips['idle'], 'idle'), {'seconds': 1.0})

    def test_kinds_by_name(self):
        for name, kind in {'attack_bite': 'attack', 'hit_front': 'hit', 'death': 'death', 'walk': 'walk', 'walk_start': None, 'run_to_walk': None, 'knockdown_back': 'knockdown', 'idle_look': 'emote', 'idle': 'idle', 'idle_02': 'idle', 'jump_land': None, 'white': None}.items():
            self.assertEqual(cb.kind_of(name), kind, name)

    def test_joints_by_name(self):
        for name, role in {'hip_jnt': 'pelvis', 'mixamorig:Hips': 'pelvis', 'l_hip': 'other', 'chip': 'other', 'L_elbow_jnt': 'elbow', 'l_knee_attachment': 'loose', 'thigh_twist_01_l': 'loose', 'calf_l': 'leg', 'spine_05': 'spine'}.items():
            self.assertEqual(cb.role(name), role, name)

    def test_bands_are_in_order(self):
        bands = json.loads(cb.BANDS.read_text(encoding='utf-8'))
        for part in (bands['body'], bands['size']):
            for who, kinds in part.items():
                for kind, rows in kinds.items():
                    for name, (lo, mid, hi) in rows.items():
                        self.assertTrue(lo <= mid <= hi, (who, kind, name))

    def test_time_comes_from_the_size(self):
        bands = json.loads(cb.BANDS.read_text(encoding='utf-8'))
        small, giant = (cb.band_for(bands, 'attack', 'biped', s) for s in ('small', 'giant'))
        self.assertLess(small['windup_s'][1], giant['windup_s'][1])
        self.assertEqual(small['turn_leg'], giant['turn_leg'])


if __name__ == '__main__':
    unittest.main()
