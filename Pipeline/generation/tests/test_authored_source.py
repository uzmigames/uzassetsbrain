"""authored_glb sources: a hand-built GLB (solid hair clumps) is hash-pinned, imported without recentring or rescaling,
never reads the Meshy credential."""
import hashlib
import shutil
import unittest
import uuid
from pathlib import Path

REPO = next(p for p in Path(__file__).resolve().parents if (p / 'AGENTS.md').is_file())
import sys
sys.path.insert(0, str(REPO))
from Pipeline.generation import part_high_stage as stage          # noqa: E402


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class AuthoredSourceCase(unittest.TestCase):
    def setUp(self):
        self.root = REPO / '_tmp' / ('authored-' + uuid.uuid4().hex)
        self.root.mkdir(parents=True)
        self.addCleanup(shutil.rmtree, self.root, True)
        self.glb = self.root / 'hair.glb'
        self.glb.write_bytes(b'glTF fixture bytes')
        self.refs = []
        for view in ('front', 'back', 'side', 'three_quarter'):
            path = self.root / f'{view}.png'
            path.write_bytes(b'\x89PNG\r\n\x1a\n' + view.encode())
            self.refs.append(str(path.relative_to(REPO)))
        self.item = {'method': 'authored_glb', 'name': 'Head_Hair', 'glb': str(self.glb.relative_to(REPO)),
                     'glb_sha256': sha(self.glb), 'images': self.refs,
                     'views': ['front', 'back', 'side', 'three_quarter'], 'height_m': 0.32}

    def test_hash_path_and_type_are_checked_before_any_use(self):
        stage.check_item(self.item)
        for change in ({'glb_sha256': '0' * 64}, {'glb': '../outside.glb'}, {'glb': str(self.root / 'hair.glb')},
                       {'glb': self.refs[0]}, {'mirror_pair': True}, {'glb': ''}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                stage.check_item(dict(self.item, **change))

    def test_several_parts_in_one_piece_are_refused(self):
        with self.assertRaisesRegex(ValueError, 'Every part is a high of its own'):
            stage.check_item({'method': 'composite', 'components': [dict(self.item, name='Head_Skin'), self.item]})

    def test_bad_close_views_are_refused(self):
        good = {'name': 'foot', 'azimuth': 0, 'elevation': 0, 'width_m': .3, 'at': [0, 0, 0]}
        self.assertEqual(stage.detail_views({}), [])
        self.assertEqual(stage.detail_views({'details': [good]}), [good])
        for bad in ([dict(good, name='../x')], [dict(good, width_m=0)], [dict(good, at=[0, 0])], [good, good],
                    [dict(good, azimuth=float('nan'))], [dict(good, name=str(i)) for i in range(11)], 'foot',
                    [{'name': 'foot'}]):
            with self.assertRaises(ValueError):
                stage.detail_views({'details': bad})

    def test_counts_on_a_copy_are_optional_and_checked(self):
        self.assertEqual(stage.count_triangles({}), 0)
        self.assertEqual(stage.check_item(dict(self.item, count_triangles=300000))[0]['count_triangles'], 300000)
        for bad in (True, 5000, -1, 3e5, '300000'):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                stage.check_item(dict(self.item, count_triangles=bad))


if __name__ == '__main__':
    unittest.main()
