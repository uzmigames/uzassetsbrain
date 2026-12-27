"""python -m unittest Pipeline.scene.tests.test_glb_clips : clips of a small made document put into a small made GLB, read back and posed by hand."""
import copy
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent), str(HERE.parents[1] / 'creature')]
import eyes  # noqa: E402
import glb_clips  # noqa: E402
import uzsource  # noqa: E402


def about(axis, angle):
    return np.r_[np.sin(angle / 2) * np.eye(3)[axis], np.cos(angle / 2)]


def frame(q, at):
    m = np.eye(4)
    m[:3, :3], m[:3, 3] = eyes.turned(q), at
    return m


def made():
    """Three bones, the last a helper; a clip `sway` in which the second one moves, a clip `still`."""
    root, arm = frame(about(0, .3), (0, 0, 1)), frame(about(2, .5), (0, .4, 0))
    rest = np.stack([root, root @ arm, root @ arm @ frame(about(1, .2), (0, .1, 0))])
    bones = [{'name': 'root', 'parent': -1, 'deform': False}, {'name': 'arm', 'parent': 0}, {'name': 'tip', 'parent': 1, 'deform': False}]
    links = [root, arm, frame(about(1, .2), (0, .1, 0))]

    def clip(name, frames, moved):
        place = np.repeat(np.stack([m[:3, 3] for m in links])[None], frames + 1, 0)
        turn = np.repeat(np.stack([eyes.quaternion(m[:3, :3]) for m in links])[None], frames + 1, 0)
        if moved:
            turn[:, 1] = [eyes.quaternion(eyes.turned(about(0, .1 * k)) @ arm[:3, :3]) for k in range(frames + 1)]
            place[:, 0, 0] = np.arange(frames + 1) * .01
        return {'name': name, 'fps': 30, 'frames': frames, 'translation': place, 'rotation': turn, 'markers': []}
    return {'schema': 'uzasset.source/2', 'units': 'metres', 'frame': 'z_up', 'name': 'Made', 'materials': [], 'meshes': [], 'bones': bones, 'rest': rest, 'clips': [clip('sway', 6, True), clip('still', 4, False)]}


def body(scene, bones=(0, 1, 2)):
    """A GLB of the skeleton alone, as a writer of meshes leaves it."""
    up = np.eye(4)
    up[:3, :3] = eyes.TO_GLB
    nodes = []
    for i in bones:
        p = scene['bones'][i]['parent']
        m = up @ scene['rest'][i] if p < 0 else np.linalg.inv(scene['rest'][p]) @ scene['rest'][i]
        nodes.append({'name': scene['bones'][i]['name'], 'translation': m[:3, 3].tolist(), 'rotation': eyes.quaternion(m[:3, :3]).tolist(), 'children': [bones.index(k) for k in bones if scene['bones'][k]['parent'] == i]})
    nodes = [{k: v for k, v in n.items() if v != []} for n in nodes] + [{'name': 'Armature', 'children': [0]}]
    return {'asset': {'version': '2.0'}, 'scene': 0, 'scenes': [{'nodes': [len(nodes) - 1]}], 'nodes': nodes, 'skins': [{'joints': list(range(len(bones)))}], 'accessors': [], 'bufferViews': []}, bytearray()


class Clips(unittest.TestCase):
    def setUp(self):
        self.scene = made()
        self.doc, self.blob = body(self.scene)

    def keys(self, clip, bone, path):
        a = next(a for a in self.doc['animations'] if a['name'] == clip)
        c = next((c for c in a['channels'] if self.doc['nodes'][c['target']['node']]['name'] == bone and c['target']['path'] == path), None)
        if c is None:
            return None
        s = a['samplers'][c['sampler']]
        return [eyes.values(self.doc, self.blob, s[k]).astype(float) for k in ('input', 'output')]

    def test_every_frame_stands_where_the_document_puts_it(self):
        self.assertEqual(glb_clips.add(self.doc, self.blob, self.scene), 2)
        clip = self.scene['clips'][0]
        for f in range(7):
            here, want = np.eye(4), np.eye(4)
            want[:3, :3] = eyes.TO_GLB
            for k, bone in enumerate(('root', 'arm', 'tip')):
                values = {}
                for path in ('translation', 'rotation'):
                    t, v = self.keys('sway', bone, path)
                    self.assertAlmostEqual(float(t[-1, 0]), 6 / 30, 6)
                    values[path] = v[f] if len(v) == 7 else v[0]
                here = here @ frame(values['rotation'], values['translation'])
                want = want @ frame(clip['rotation'][f, k], clip['translation'][f, k])
                np.testing.assert_allclose(here, want, atol=2e-7)

    def test_what_stands_gets_two_keys_and_no_scale(self):
        glb_clips.add(self.doc, self.blob, self.scene)
        self.assertEqual([len(self.keys('sway', b, 'rotation')[1]) for b in ('root', 'arm', 'tip')], [2, 7, 2])
        self.assertEqual(len(self.keys('sway', 'root', 'translation')[1]), 7)
        t, v = self.keys('still', 'arm', 'rotation')
        np.testing.assert_allclose(t[:, 0], [0, 4 / 30], atol=1e-7)
        self.assertEqual(len(v), 2)
        self.assertIsNone(self.keys('sway', 'arm', 'scale'))
        self.scene['clips'][0].update(name='grown', scale=np.where(np.arange(7)[:, None, None] == 3, 1.5, 1) * np.ones((7, 3, 3)))
        self.scene['clips'] = self.scene['clips'][:1]
        glb_clips.add(self.doc, self.blob, self.scene)
        self.assertEqual(self.keys('grown', 'arm', 'scale')[1][:, 0].tolist(), [1, 1, 1, 1.5, 1, 1, 1])

    def test_a_helper_that_the_glb_lacks_is_left_out(self):
        self.doc, self.blob = body(self.scene, (0, 1))
        glb_clips.add(self.doc, self.blob, self.scene)
        self.assertIsNone(self.keys('sway', 'arm', 'scale'))
        self.assertEqual(len(self.doc['animations'][0]['channels']), 4)

    def test_what_cannot_be_right_is_refused(self):
        def refused(says, change):
            doc, blob, scene = copy.deepcopy(self.doc), bytearray(self.blob), copy.deepcopy(self.scene)
            change(doc, scene)
            with self.assertRaisesRegex(glb_clips.Refused, says):
                glb_clips.add(doc, blob, scene)
        refused('does not have', lambda d, s: d['nodes'][1].update(name='leg'))
        refused('otherwise at rest', lambda d, s: d['nodes'][1].update(translation=[0, .401, 0]))
        refused('otherwise at rest', lambda d, s: d['nodes'][2].update(rotation=[0, 0, 0, 1]))
        refused('does not hang on', lambda d, s: (d['nodes'][1].pop('children'), d['nodes'][0]['children'].append(2)))
        refused('moved or turned', lambda d, s: d['nodes'][3].update(translation=[0, .01, 0]))
        refused('has already', lambda d, s: d.update(animations=[{'name': 'still', 'channels': [], 'samplers': []}]))
        refused('no clip', lambda d, s: s.update(clips=[]))
        refused('one skeleton', lambda d, s: d.pop('skins'))

    def test_a_refusal_leaves_no_file(self):
        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            folder = Path(folder)
            self.scene['clips'] = []
            uzsource.write(folder / 'a.uzsource', self.scene)
            eyes.save(folder / 'body.glb', self.doc, self.blob or bytearray(4))
            with self.assertRaisesRegex(SystemExit, 'GLB refused'):
                glb_clips.main([str(folder / 'a.uzsource'), str(folder / 'out.glb'), '--onto', str(folder / 'body.glb')])
            self.assertEqual(sorted(p.name for p in folder.iterdir()), ['a.uzsource', 'body.glb'])


if __name__ == '__main__':
    unittest.main()
