"""Focused validation for omitted donor source entries; no Blender or paid generation."""
import hashlib
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from Pipeline.generation import part_high_stage as stage


class SupplementalDonorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.plan = self.root / 'plan.json'
        self.record = self.root / 'source-inputs/01-Eyes.json'
        self.record.parent.mkdir()
        self.plan.write_text(json.dumps({'pieces': {}}))
        (self.root / 'face.png').write_bytes(b'registered face')
        (self.root / 'other.png').write_bytes(b'other image')
        (self.root / 'donor.blend').write_bytes(b'immutable donor')
        (self.root / 'contract.json').write_text(json.dumps({'separate_parts': {'01-Eyes': 'separate'}, 'rig_donor': {'file': 'donor.blend'}}))
        (self.root / 'package.json').write_text(json.dumps({'contract': 'contract.json', 'details': {'face': 'face.png'}}))
        self.production = SimpleNamespace(creature=self.root, refs={'parts_plan': 'plan.json'}, pieces=[{'id': '01-Eyes', 'kind': 'separate_part'}], events=[{'action': 'references', 'data': {'passed': True, 'manifest': 'package.json'}}])
        paths = {'parts_plan': 'plan.json', 'contract': 'contract.json', 'reference_package': 'package.json', 'donor': 'donor.blend', 'face': 'face.png'}
        self.data = {'piece': '01-Eyes', 'entry': {'method': 'donor', 'kind': 'eyes', 'donor': 'donor.blend', 'images': ['face.png'], 'views': ['front']}, 'bound_sha256': {k: hashlib.sha256((self.root / v).read_bytes()).hexdigest() for k, v in paths.items()}}
        self.root_patch = patch.object(stage, 'ROOT', self.root)
        self.path_patch = patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p: (self.root / p).resolve())
        self.root_patch.start(); self.path_patch.start()
        self.addCleanup(self.root_patch.stop); self.addCleanup(self.path_patch.stop)

    def load(self):
        self.record.write_text(json.dumps(self.data))
        return stage.supplemental_input(self.plan, '01-Eyes', self.production)

    def test_declared_donor_has_complete_provenance(self):
        item, images, record = self.load()
        self.assertEqual(item['kind'], 'eyes')
        self.assertEqual(record['bound_sha256'], self.data['bound_sha256'])
        self.assertEqual(record['sha256'], hashlib.sha256(self.record.read_bytes()).hexdigest())

    def test_existing_entry_cannot_be_overridden(self):
        self.plan.write_text(json.dumps({'pieces': {'01-Eyes': {}}}))
        with self.assertRaisesRegex(ValueError, 'cannot replace'):
            self.load()

    def test_method_kind_and_donor_must_match_contract(self):
        for field, value in [('method', 'meshy'), ('kind', 'teeth'), ('donor', 'other.blend')]:
            original = self.data['entry'][field]
            self.data['entry'][field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, 'conflicts'):
                self.load()
            self.data['entry'][field] = original

    def test_unregistered_image_is_rejected(self):
        self.data['entry']['images'] = ['other.png']
        with self.assertRaisesRegex(ValueError, 'registered face'):
            self.load()

    def test_changed_donor_is_rejected(self):
        (self.root / 'donor.blend').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'hashes changed'):
            self.load()

    def test_undeclared_piece_kind_is_rejected(self):
        self.production.pieces[0]['kind'] = 'garment'
        with self.assertRaisesRegex(ValueError, 'declared eyes or teeth'):
            self.load()


class DonorBoardTests(unittest.TestCase):
    def test_all_saved_donor_views_get_boards_without_fake_part_references(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            (out / 'review').mkdir()
            context = out / 'face.png'
            Image.new('RGB', (32, 32), 'red').save(context)
            renders = {}
            for view in ('front', 'back', 'side', 'three_quarter'):
                image = out / f'{view}.png'
                Image.new('RGB', (64, 64), 'gray').save(image)
                renders[view] = {'render': str(image), 'image': str(context) if view == 'front' else None}
            report = {'donor': 'donor.blend', 'kind': 'teeth', 'renders': renders,
                      'components': [{'name': 'Teeth', 'vertices': 4, 'triangles': 2,
                                      'material_faces': [{'name': 'Dental', 'polygons': 2}]}]}
            boards = stage.source_boards(out, report)
            self.assertEqual(len(boards), 4)
            self.assertEqual({Path(p).name for p in boards}, {f'source-board-{v}.png' for v in renders})
            self.assertIsNone(renders['side']['image'])
            for path in boards:
                with Image.open(path) as board:
                    self.assertEqual(board.size, (1600, 1450))
            report.update(kind='eyes', bbox_m={'min': [0,0,0], 'max': [1,1,1]},
                          pair_evidence={'donor': 'saved donor.blend', 'donor_sha256': 'a'*64,
                                         'geometry_uv_digest': 'b'*64, 'eyes': {
                                             'left': {'diameters_xyz_mm': [27.6]*3, 'centre_m': [.03,0,1.6]},
                                             'right': {'diameters_xyz_mm': [27.6]*3, 'centre_m': [-.03,0,1.6]}}})
            for path in stage.source_boards(out, report):
                with Image.open(path) as board:
                    self.assertEqual(board.size, (1600, 2050))


if __name__ == '__main__':
    unittest.main()
