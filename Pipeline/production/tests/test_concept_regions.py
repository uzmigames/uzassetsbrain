import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import concept_regions as module


class RegionalConceptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        concept = self.root / 'Concept'
        concept.mkdir()
        rng = np.random.default_rng(42)
        self.sheet = concept / 'sheet.png'
        Image.fromarray(rng.integers(0, 255, (60, 80, 3), dtype=np.uint8)).save(self.sheet)
        with Image.open(self.sheet) as image:
            image.crop((0, 0, 30, 60)).save(concept / 'palm.png')
            image.crop((40, 0, 80, 60)).save(concept / 'dorsal.png')
        for view in ('front', 'back', 'side'):
            Image.new('RGB', (20, 30), 'gray').save(concept / f'{view}.png')
        self.contract = concept / 'contract.json'
        self.contract.write_text(json.dumps({'height_m': 1.76, 'anatomy_scope': {
            'mode': 'visible_regions', 'visible_regions': ['head_neck', 'hands']}}))
        self.manifest = concept / 'reference-package.json'
        self.package = {'contract': 'Concept/contract.json',
                        'anatomy': {v: f'Concept/{v}.png' for v in ('front', 'back', 'side')},
                        'details': {'hand_front': 'Concept/palm.png', 'hand_back': 'Concept/dorsal.png'},
                        'owner_decision': {'approved_image': 'Concept/sheet.png', 'sha256': module.sha(self.sheet)}}
        self.manifest.write_text(json.dumps(self.package))
        self.base = self.root / 'base.blend'
        self.base.write_bytes(b'fixture only')
        self.receipt = self.root / 'bind-receipt.json'
        self.receipt.write_text(json.dumps({'status': 'pass', 'rest_matrices_unchanged_after_scale': True,
                                          'selection': {'region': 'hands'}, 'height_m': 1.76,
                                          'bone_count': 100, 'measured_hand_length_m': {'l': .2, 'r': .2}}))
        self.mock = patch.object(module, 'Production')
        self.production = self.mock.start().return_value
        self.production.events = [{'action': 'references', 'data': {'manifest': 'Concept/reference-package.json'}}]

    def tearDown(self):
        self.mock.stop()
        self.tmp.cleanup()

    def build(self):
        return module.build(self.root / 'out', self.manifest, self.base, self.receipt)

    def test_exact_copies_and_honest_bind_mapping(self):
        result = self.build()
        self.assertFalse(result['pose_alignment_performed'])
        self.assertFalse(result['pixel_alignment_performed'])
        self.assertEqual(result['images']['hand-palmar']['owner_sheet_crop_box'], [0, 0, 30, 60])
        for item in result['images'].values():
            self.assertEqual(Path(item['source']).read_bytes(), Path(item['path']).read_bytes())
        self.assertEqual(self.production.require_references.call_count, 2)
        self.assertEqual(result['native_crop_pixel_difference'], 0)
        with Image.open(result['reference_provenance']['board']) as board, Image.open(self.sheet) as sheet:
            self.assertEqual(board.crop((0, 0, *sheet.size)).tobytes(), sheet.convert('RGB').tobytes())

    def test_changed_crop_rejected_before_writes(self):
        Image.new('RGB', (30, 60), 'red').save(self.root / 'Concept/palm.png')
        with self.assertRaisesRegex(ValueError, 'unchanged native crop'):
            self.build()
        self.assertFalse((self.root / 'out').exists())

    def test_unregistered_or_full_body_or_failed_base_rejected(self):
        self.production.events[0]['data']['manifest'] = 'Concept/other.json'
        with self.assertRaisesRegex(ValueError, 'registered reference'):
            self.build()
        self.production.events[0]['data']['manifest'] = 'Concept/reference-package.json'
        self.contract.write_text(json.dumps({'height_m': 1.76, 'anatomy_scope': {'mode': 'full_body'}}))
        with self.assertRaisesRegex(ValueError, 'head_neck and hands'):
            self.build()

    def test_owner_sheet_hash_change_rejected(self):
        Image.new('RGB', (80, 60), 'blue').save(self.sheet)
        with self.assertRaisesRegex(ValueError, 'approved image hash changed'):
            self.build()

    def test_failed_base_rejected(self):
        data = json.loads(self.receipt.read_text())
        data['status'] = 'fail'
        self.receipt.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'passed regional donor'):
            self.build()

    def test_stale_package_rejected(self):
        self.production.require_references.side_effect = ValueError('stale package')
        with self.assertRaisesRegex(ValueError, 'stale package'):
            self.build()
        self.assertFalse((self.root / 'out').exists())


if __name__ == '__main__':
    unittest.main()
