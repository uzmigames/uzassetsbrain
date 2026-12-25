import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[1]))
import ue_metahuman_base as base  # noqa: E402


def probe(**over):
    bones = {b: {'head': [0.0, 0.0, 0.9], 'tail': [0.0, 0.0, 1.0], 'parent': 'root'} for b in base.REQUIRED_BONES}
    bones['root'] = {'head': [0.0, 0.0, 0.0], 'tail': [0.0, 0.0, 0.1], 'parent': None}
    objects = {n: {'material': 'M_' + n, 'vertices': 100, 'triangles': 200, 'uv_layers': ['UVMap'], 'weight_coverage': 1.0,
                   'vertex_groups': 60, 'armature_modifier': True} for n in ('Body', 'Head', 'Eyes', 'Teeth', 'Eyelashes')}
    data = {'import_scale': [0.01, 0.01, 0.01], 'armature_identity': True, 'bone_count': len(bones), 'bones': bones, 'objects': objects,
            'bbox_m': {'min': [-0.9, -0.2, 0.0], 'max': [0.9, 0.2, 1.78]}, 'height_m': 1.78, 'front_axis': '-Y',
            'renders': {v: f'/x/rest-pose-{v}.png' for v in ('front', 'back', 'side')}}
    data.update(over)
    return data


class ReceiptCase(unittest.TestCase):
    def test_pass(self):
        r = base.receipt_from(probe(), {'unreal_s': 200.0, 'blender_s': 30.0}, True)
        self.assertEqual(r['status'], 'pass', r['failures'])
        self.assertEqual(r['joint_positions_m']['root'], [0.0, 0.0, 0.0])
        self.assertEqual(r['timings_s'], {'unreal_s': 200.0, 'blender_s': 30.0})

    def test_failures_are_named(self):
        cases = {
            'skeleton': probe(bones={k: v for k, v in probe()['bones'].items() if k != 'hand_l'}),
            'identity_root': probe(armature_identity=False),
            'units': probe(height_m=1.78 * 100, bbox_m={'min': [0, 0, 0], 'max': [0, 0, 178]}),
            'weights': probe(objects={**probe()['objects'], 'Head': {**probe()['objects']['Head'], 'weight_coverage': 0.9}}),
            'separate_parts': probe(objects={k: v for k, v in probe()['objects'].items() if k != 'Teeth'}),
            'facing': probe(front_axis=None),
        }
        for failure, data in cases.items():
            r = base.receipt_from(data, {}, True)
            self.assertEqual(r['status'], 'fail', failure)
            self.assertEqual(r['failures'], [failure])
        r = base.receipt_from(probe(), {}, False)
        self.assertEqual(r['failures'], ['renders'])

    def test_main_refuses_missing_fbx_and_writes_a_failed_receipt_on_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            none = os.path.join(tmp, 'none.fbx')
            self.assertEqual(base.main(['--out', tmp, '--fbx-body', none, '--fbx-head', none]), 2)
            body, head = Path(tmp) / 'MH_X_Body.fbx', Path(tmp) / 'MH_X_Head.fbx'
            body.write_bytes(b'not an fbx')
            head.write_bytes(b'not an fbx')
            self.assertEqual(base.main(['--out', tmp, '--fbx-body', str(body)]), 2)
            old = base.BLENDER
            base.BLENDER = Path(tmp) / 'no-blender.exe'
            try:
                self.assertEqual(base.main(['--out', tmp, '--fbx-body', str(body), '--fbx-head', str(head)]), 2)
            finally:
                base.BLENDER = old


class PartNameCase(unittest.TestCase):
    def test_metahuman_materials_map_to_parts(self):
        sys.path.insert(0, str(HERE.parents[1]))
        source = (HERE.parents[1] / 'base_probe_blender.py').read_text(encoding='utf8')
        namespace = {}
        exec(source.split('def args():')[0].replace('import bpy\nfrom mathutils import Vector\n', ''), namespace)
        part_name = namespace['part_name']
        for material, part in (('M_Head', 'Head'), ('M_Body_Skin', 'Body'), ('M_Teeth', 'Teeth'), ('M_EyeLeft', 'Eyes'),
                               ('M_EyeRight', 'Eyes'), ('M_Eyelashes', 'Eyelashes'), ('M_EyeShell', 'EyeShell'),
                               ('M_Saliva', 'Saliva'), ('M_Cartilage', 'Cartilage'), ('', 'Part'), ('M_GrayTexture_Head', 'Head'),
                               ('M_GrayTexture_Teeth', 'Teeth'), ('M_GrayTexture_Eyes_4', 'Eyes'), ('M_Hide_5', 'Hidden')):
            self.assertEqual(part_name(material), part, material)


class RegisteredDonorCase(unittest.TestCase):
    def fixture(self, root):
        creature = root / 'Creature'
        project = creature / 'Project'
        project.mkdir(parents=True)
        (project / 'production.json').write_text('{}')
        concept = creature / 'Concept'
        concept.mkdir()
        (concept / 'reference-package.json').write_text(json.dumps({'contract': 'Concept/contract.json'}))
        donor = root / 'Donor/MH_Base.blend'
        donor.parent.mkdir()
        for path in (donor, donor.with_name('MH_Base_Body.fbx'), donor.with_name('MH_Base_Head.fbx')):
            path.write_bytes(b'immutable fixture')
        (concept / 'contract.json').write_text(json.dumps({'rig_donor': {'file': str(donor)}}))
        return project / '00-Body/Stages/01-base/a1', donor

    def test_registered_donor_skips_unreal_and_records_preservation(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, donor = self.fixture(Path(tmp))
            def fake_probe(body, head, destination, name, timeout):
                folder = destination / 'base'
                folder.mkdir(parents=True)
                renders = {}
                for view in ('front', 'back', 'side'):
                    image = folder / f'{view}.png'
                    image.write_bytes(b'render fixture')
                    renders[view] = str(image)
                return probe(renders=renders), 0.1
            with patch.object(base, 'BLENDER', donor), patch.object(base, 'blender_probe', side_effect=fake_probe), \
                    patch.object(base, 'unreal_export') as unreal_export:
                self.assertEqual(base.main(['--out', str(out)]), 0)
                unreal_export.assert_not_called()
            receipt = json.loads((out / 'base/bind-receipt.json').read_text())
            self.assertTrue(receipt['source']['registered_donor']['preserved'])
            self.assertEqual(len(receipt['source']['registered_donor']['files']), 3)
            self.assertEqual(receipt['source']['fbx_body'], str(donor.with_name('MH_Base_Body.fbx')))

    def test_missing_declared_fbx_never_falls_back_to_unreal(self):
        with tempfile.TemporaryDirectory() as tmp:
            out, donor = self.fixture(Path(tmp))
            donor.with_name('MH_Base_Head.fbx').unlink()
            with patch.object(base, 'unreal_export') as unreal_export, patch.object(base, 'blender_probe') as blender_probe:
                self.assertEqual(base.main(['--out', str(out)]), 1)
                unreal_export.assert_not_called()
                blender_probe.assert_not_called()
            receipt = json.loads((out / 'base/bind-receipt.json').read_text())
            self.assertIn('donor input missing', receipt['failures'][0])

    def test_nonproduction_explicit_fbx_mode_stays_available(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(base.registered_donor(Path(tmp).resolve()))


if __name__ == '__main__':
    unittest.main()
