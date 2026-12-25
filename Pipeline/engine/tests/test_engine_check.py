"""Engine receipt checks without Blender, Unreal, or shared-application access."""
import contextlib
import ast
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from PIL import Image

from Pipeline.engine import engine_check as check


def fixture():
    source = {'bones': {'root': {'parent': None, 'head': [0, 0, 0]},
                        'pelvis': {'parent': 'root', 'head': [0, -0.1, 1]}},
              'bbox_m': {'min': [-0.5, -0.2, 0], 'max': [0.5, 0.2, 2]}}
    textures = {'Body': {c: {'sha256': c + '-hash'} for c in check.CHANNELS}}
    observed = {'result': 'ok', 'bones': {
        'root': {'parent': None, 'translation_cm': [0, 0, 0], 'scale': [1, 1, 1], 'rotation_xyzw': [0, 0, 0, 1]},
        'pelvis': {'parent': 'root', 'translation_cm': [0, 10, 100]}},
        'dimensions_cm': [100, 40, 200], 'skeleton': '/Game/Test/Skeleton', 'physics_asset': '/Game/Test/Physics',
        'material_slots': [{'slot': 'Body', 'assigned': True, 'material': '/Game/Test/MI_Body'}],
        'textures': {'Body': {c: {'assigned': True, 'asset': '/Game/Test/T_' + c,
            'source_sha256': c + '-hash', 'srgb': c == 'BaseColor', 'flip_green': c == 'Normal',
            'compression': 'TextureCompressionSettings.' + {'BaseColor': 'TC_DEFAULT', 'Normal': 'TC_NORMALMAP', 'ORM': 'TC_MASKS'}[c]}
            for c in check.CHANNELS}}}
    return source, observed, textures


class JudgeTests(unittest.TestCase):
    def setUp(self):
        self.source, self.observed, self.textures = fixture()

    def rejected(self):
        verdict = check.judge(self.source, self.observed, self.textures)
        self.assertEqual(verdict['status'], 'fail', verdict)
        self.assertTrue(verdict['failures'])

    def test_valid_engine_readback_and_equivalent_root_quaternion(self):
        self.assertEqual(check.judge(*fixture())['status'], 'pass')
        self.observed['bones']['root']['rotation_xyzw'][-1] = -1
        self.assertEqual(check.judge(self.source, self.observed, self.textures)['status'], 'pass')

    def test_missing_extra_and_reparented_bones(self):
        for action in ('missing', 'extra', 'parent'):
            with self.subTest(action=action):
                self.setUp()
                if action == 'missing':
                    del self.observed['bones']['pelvis']
                elif action == 'extra':
                    self.observed['bones']['unexpected'] = copy.deepcopy(self.observed['bones']['pelvis'])
                else:
                    self.observed['bones']['pelvis']['parent'] = None
                self.rejected()

    def test_bone_axis_and_position_mismatch(self):
        self.observed['bones']['pelvis']['translation_cm'][1] = -10
        self.rejected()

    def test_root_rotation_scale_position_and_nonfinite(self):
        for field, value in [('rotation_xyzw', [0, 0, 0.1, 1]), ('scale', [100, 100, 100]),
                             ('translation_cm', [0.01, 0, 0]), ('rotation_xyzw', [0, 0, 0, float('nan')]),
                             ('scale', [1, float('inf'), 1]), ('translation_cm', [0, 0, float('nan')])]:
            with self.subTest(field=field, value=value):
                self.setUp()
                self.observed['bones']['root'][field] = value
                self.rejected()

    def test_dimensions_reject_scale_mismatch_and_nan(self):
        for value in ([10000, 4000, 20000], [100, 40, float('nan')], [100, 40]):
            with self.subTest(value=value):
                self.observed['dimensions_cm'] = value
                self.rejected()

    def test_missing_engine_assets(self):
        for key in ('skeleton', 'physics_asset'):
            with self.subTest(key=key):
                self.setUp()
                self.observed[key] = None
                self.rejected()

    def test_missing_fresh_process_observation_cannot_pass(self):
        verdict = check.judge(self.source, {}, self.textures)
        self.assertEqual(verdict['status'], 'fail')
        self.assertIn('material slot set mismatch', verdict['failures'])

    def test_material_map_hash_assignment_and_colour_space(self):
        for channel in check.CHANNELS:
            for field, value in [('source_sha256', 'wrong-source'), ('assigned', False), ('asset', ''),
                                 ('srgb', channel != 'BaseColor')]:
                with self.subTest(channel=channel, field=field):
                    self.setUp()
                    self.observed['textures']['Body'][channel][field] = value
                    self.rejected()

    def test_opengl_normal_must_convert_green(self):
        self.observed['textures']['Body']['Normal']['flip_green'] = False
        self.rejected()

    def test_missing_map_set_and_material_assignment(self):
        for mutation in ('map', 'set', 'slot', 'assignment'):
            with self.subTest(mutation=mutation):
                self.setUp()
                if mutation == 'map':
                    del self.observed['textures']['Body']['ORM']
                elif mutation == 'set':
                    self.observed['textures'] = {}
                elif mutation == 'slot':
                    self.observed['material_slots'][0]['slot'] = 'Wrong'
                else:
                    self.observed['material_slots'][0]['assigned'] = False
                self.rejected()

    def test_nonfinite_source_cannot_certify_engine(self):
        for location in ('head', 'bbox'):
            with self.subTest(location=location):
                self.setUp()
                if location == 'head':
                    self.source['bones']['pelvis']['head'][0] = float('nan')
                else:
                    self.source['bbox_m']['max'][0] = float('nan')
                self.rejected()

    def test_normal_and_masks_compression(self):
        for channel in ('Normal', 'ORM'):
            with self.subTest(channel=channel):
                self.setUp()
                self.observed['textures']['Body'][channel]['compression'] = 'TextureCompressionSettings.TC_DEFAULT'
                self.rejected()


class ManifestTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.manifest = self.root / 'textures.json'
        self.data = {'Body': {c: f'Body_{c}.png' for c in check.CHANNELS}}
        for c in check.CHANNELS:
            Image.new('RGB', (2, 2), (127, 127, 255)).save(self.root / f'Body_{c}.png')
        self.args = SimpleNamespace(texture_manifest=str(self.manifest), maps=None, sets=['Body'])

    def load(self):
        self.manifest.write_text(json.dumps(self.data), encoding='utf8')
        return check.textures_for(self.args)

    def test_relative_paths_bound_to_manifest_and_computed_hashes(self):
        result = self.load()
        for c in check.CHANNELS:
            path = self.root / f'Body_{c}.png'
            self.assertEqual(result['Body'][c], {'path': str(path.resolve()), 'sha256': check.sha(path)})

    def test_reject_missing_or_extra_sets_and_channels(self):
        for variation in ('extra_set', 'missing_set', 'extra_channel', 'missing_channel'):
            with self.subTest(variation=variation):
                original = copy.deepcopy(self.data)
                if variation == 'extra_set':
                    self.data['Extra'] = self.data['Body']
                elif variation == 'missing_set':
                    self.data = {}
                elif variation == 'extra_channel':
                    self.data['Body']['AO'] = 'Body_ORM.png'
                else:
                    del self.data['Body']['ORM']
                with self.assertRaises(ValueError):
                    self.load()
                self.data = original

    def test_optional_emissive_only_from_the_manifest(self):
        Image.new('RGB', (2, 2), (0, 200, 0)).save(self.root / 'Body_Emissive.png')
        self.assertNotIn('Emissive', self.load()['Body'])
        self.data['Body']['Emissive'] = 'Body_Emissive.png'
        self.assertEqual(self.load()['Body']['Emissive']['sha256'], check.sha(self.root / 'Body_Emissive.png'))

    def test_missing_or_fake_png_rejected(self):
        path = self.root / 'Body_ORM.png'
        path.unlink()
        with self.assertRaises(ValueError):
            self.load()
        path.write_text('not a PNG', encoding='utf8')
        with self.assertRaises((ValueError, OSError)):
            self.load()

    def test_existing_receipt_never_overwritten_on_refusal(self):
        source = self.root / 'stable.blend'
        source.write_bytes(b'not opened during this test')
        out = self.root / 'attempt'
        receipt = out / 'export/engine-receipt.json'
        receipt.parent.mkdir(parents=True)
        previous = b'{"status":"pass","immutable_evidence":"preserve me"}\n'
        receipt.write_bytes(previous)
        argv = ['--source', str(source), '--name', 'Test', '--out', str(out), '--sets', 'Body', '--maps', str(self.root)]
        with patch.object(check, 'ROOT', self.root), patch.object(check, 'run_step') as runner, contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check.main(argv), 1)
            runner.assert_not_called()
        self.assertEqual(receipt.read_bytes(), previous)

    def test_masked_set_requires_opacity_and_rejects_unknown_set(self):
        self.args.masked_sets = ['Body']
        with self.assertRaisesRegex(ValueError, 'Opacity'):
            self.load()
        self.data['Body']['Opacity'] = 'Body_Opacity.png'
        with self.assertRaisesRegex(ValueError, 'missing PNG'):
            self.load()
        Image.new('L', (2, 2), 128).save(self.root / 'Body_Opacity.png')
        self.assertIn('Opacity', self.load()['Body'])
        self.args.masked_sets = ['Unknown']
        with self.assertRaisesRegex(ValueError, 'declared texture sets'):
            self.load()

    def test_maps_directory_supports_masked_set(self):
        self.args.texture_manifest = None
        self.args.maps = str(self.root)
        self.args.masked_sets = ['Body']
        Image.new('L', (2, 2), 128).save(self.root / 'Body_Opacity.png')
        self.assertIn('Opacity', check.textures_for(self.args)['Body'])

    def test_translucent_sets_are_masked_sets(self):
        self.data['Body']['Opacity'] = 'Body_Opacity.png'
        Image.new('L', (2, 2), 128).save(self.root / 'Body_Opacity.png')
        self.args.masked_sets, self.args.translucent_sets = ['Body'], ['Body']
        self.assertIn('Opacity', self.load()['Body'])
        self.args.masked_sets = []
        with self.assertRaisesRegex(ValueError, 'translucent sets must be masked sets'):
            self.load()

    def test_cli_marks_the_translucent_sets_only(self):
        source = self.root / 'stable.blend'
        source.write_bytes(b'not opened during this test')
        for s in ('Body', 'Hair'):
            for channel in (*check.CHANNELS, 'Opacity'):
                Image.new('L' if channel == 'Opacity' else 'RGB', (2, 2)).save(self.root / f'{s}_{channel}.png')
        out = self.root / 'attempt'
        argv = ['--source', str(source), '--name', 'Test', '--out', str(out), '--sets', 'Body', 'Hair', '--maps', str(self.root),
                '--masked-sets', 'Body', 'Hair', '--translucent-sets', 'Body']
        with patch.object(check, 'ROOT', self.root), patch.object(check, 'run_step', side_effect=RuntimeError('test stop')), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check.main(argv), 1)
        config = json.loads((out / 'engine-config.json').read_text())
        self.assertEqual(config['materials'], {'Body': {'masked': True, 'translucent': True}, 'Hair': {'masked': True}})

    def test_cli_marks_the_two_sided_sets_only(self):
        source = self.root / 'stable.blend'
        source.write_bytes(b'not opened during this test')
        for s in ('Body', 'Head'):
            for channel in check.CHANNELS:
                Image.new('RGB', (2, 2)).save(self.root / f'{s}_{channel}.png')
        out = self.root / 'attempt'
        argv = ['--source', str(source), '--name', 'Test', '--out', str(out), '--sets', 'Body', 'Head', '--maps', str(self.root), '--two-sided-sets', 'Body']
        with patch.object(check, 'ROOT', self.root), patch.object(check, 'run_step', side_effect=RuntimeError('test stop')), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check.main(argv), 1)
        config = json.loads((out / 'engine-config.json').read_text())
        self.assertEqual(config['materials'], {'Body': {'masked': False, 'two_sided': True}, 'Head': {'masked': False}})
        self.args.two_sided_sets = ['Unknown']
        with self.assertRaisesRegex(ValueError, 'two-sided sets must be declared'):
            check.textures_for(self.args)

    def test_cli_writes_explicit_material_settings(self):
        source = self.root / 'stable.blend'
        source.write_bytes(b'not opened during this test')
        Image.new('L', (2, 2), 128).save(self.root / 'Body_Opacity.png')
        out = self.root / 'attempt'
        argv = ['--source', str(source), '--name', 'Test', '--out', str(out), '--sets', 'Body',
                '--masked-sets', 'Body', '--maps', str(self.root)]
        with patch.object(check, 'ROOT', self.root), patch.object(check, 'run_step', side_effect=RuntimeError('test stop')), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(check.main(argv), 1)
        config = json.loads((out / 'engine-config.json').read_text())
        self.assertEqual(config['materials'], {'Body': {'masked': True}})
        self.assertIn('Opacity', config['textures']['Body'])


class MaskedReceiptTests(unittest.TestCase):
    def setUp(self):
        self.source, self.observed, self.textures = fixture()
        self.settings = {'Body': {'masked': True}}
        self.textures['Body']['Opacity'] = {'sha256': 'opacity-hash'}
        self.observed['textures']['Body']['Opacity'] = {
            'assigned': True, 'asset': '/Game/Test/T_Opacity', 'source_sha256': 'opacity-hash',
            'srgb': False, 'compression': 'TextureCompressionSettings.TC_MASKS'}
        self.observed['materials'] = {'Body': {'blend_mode': 'masked', 'two_sided': True,
            'opacity_parameter': 'Opacity', 'opacity_output': 'R', 'opacity_mask_clip_value': 0.333}}

    def verdict(self):
        return check.judge(self.source, self.observed, self.textures, self.settings)

    def test_masked_readback_passes(self):
        self.assertEqual(self.verdict()['status'], 'pass')

    def test_missing_or_wrong_material_evidence_fails(self):
        for key, value in [('blend_mode', 'opaque'), ('two_sided', False), ('opacity_parameter', None),
                           ('opacity_output', 'A'), ('opacity_output', None),
                           ('opacity_mask_clip_value', None), ('opacity_mask_clip_value', float('nan')),
                           ('opacity_mask_clip_value', 0.5)]:
            with self.subTest(key=key, value=value):
                self.setUp()
                self.observed['materials']['Body'][key] = value
                self.assertEqual(self.verdict()['status'], 'fail')
        self.observed['materials'] = {}
        self.assertEqual(self.verdict()['status'], 'fail')

    def test_translucent_skin_is_read_back(self):
        seen = {'shading_model': 'two_sided_foliage', 'subsurface_inputs': ['MembraneLight', 'BaseColor'],
                'membrane_light': [1.5, 0.6000000238418579, 0.45], 'package_membrane_light': [1.5, 0.6, 0.45]}
        self.assertEqual(self.verdict()['status'], 'pass')                     # not asked for: nothing more is required
        self.settings['Body']['translucent'] = True
        self.assertEqual(self.verdict()['status'], 'fail')                     # asked for: a default lit skin is refused
        self.observed['materials']['Body'].update(seen)
        self.assertEqual(self.verdict()['status'], 'pass')
        for key, value in [('shading_model', 'default_lit'), ('subsurface_inputs', ['BaseColor']), ('subsurface_inputs', None),
                           ('membrane_light', None), ('membrane_light', [1.5, 0.6]), ('membrane_light', [1.5, 0.6, float('nan')]),
                           ('membrane_light', [0.0, 0.0, 0.0]), ('package_membrane_light', None)]:
            with self.subTest(key=key, value=value):
                self.observed['materials']['Body'] = {**self.observed['materials']['Body'], **seen, key: value}
                self.assertEqual(self.verdict()['status'], 'fail')

    def test_opacity_hash_assignment_colour_space_and_compression(self):
        for key, value in [('source_sha256', 'wrong'), ('assigned', False), ('srgb', True),
                           ('compression', 'TC_DEFAULT')]:
            with self.subTest(key=key):
                self.setUp()
                self.observed['textures']['Body']['Opacity'][key] = value
                self.assertEqual(self.verdict()['status'], 'fail')
        del self.observed['textures']['Body']['Opacity']
        self.assertEqual(self.verdict()['status'], 'fail')
        del self.textures['Body']['Opacity']
        self.assertEqual(self.verdict()['status'], 'fail')

    def test_opaque_material_readback(self):
        source, observed, textures = fixture()
        observed['materials'] = {'Body': {'blend_mode': 'opaque', 'two_sided': False}}
        self.assertEqual(check.judge(source, observed, textures, {'Body': {'masked': False}})['status'], 'pass')


class EmissiveReceiptTests(unittest.TestCase):
    """The optional Emissive map: sRGB, multiplied by EmissiveIntensity into emissive colour, read back from Unreal."""
    def setUp(self):
        self.source, self.observed, self.textures = fixture()
        self.settings = {'Body': {'masked': False, 'emissive_intensity': 2.5}}
        self.textures['Body']['Emissive'] = {'sha256': 'emissive-hash'}
        self.observed['textures']['Body']['Emissive'] = {'assigned': True, 'asset': '/Game/Test/T_Emissive',
            'source_sha256': 'emissive-hash', 'srgb': True, 'compression': 'TextureCompressionSettings.TC_DEFAULT'}
        self.observed['materials'] = {'Body': {'blend_mode': 'opaque', 'two_sided': False,
            'emissive_inputs': ['Emissive', 'EmissiveIntensity'], 'emissive_intensity': 2.5}}

    def verdict(self):
        return check.judge(self.source, self.observed, self.textures, self.settings)['status']

    def test_readback_passes(self):
        self.assertEqual(self.verdict(), 'pass')

    def test_wrong_map_or_wiring_fails(self):
        for where, key, value in [('textures', 'srgb', False), ('textures', 'assigned', False),
                                  ('textures', 'source_sha256', 'other'), ('materials', 'emissive_inputs', []),
                                  ('materials', 'emissive_inputs', ['Emissive']), ('materials', 'emissive_intensity', 1.0),
                                  ('materials', 'emissive_intensity', None), ('materials', 'emissive_intensity', float('nan'))]:
            with self.subTest(key=key, value=value):
                self.setUp()
                entry = self.observed[where]['Body']
                (entry['Emissive'] if where == 'textures' else entry)[key] = value
                self.assertEqual(self.verdict(), 'fail')


class ClipReceiptTests(unittest.TestCase):
    """judge_clips and clip_boards on the read-back of the import and the fresh render process."""
    def setUp(self):
        from Pipeline.engine.tests.test_clip_contract import imported, observed, payload
        self.bones, self.payload = imported(), payload()
        clip = {'name': 'walk', 'fps': 30, 'frames': 30, 'loop': True, 'markers': [{'name': 'contact', 'frame': 12}],
                'fbx_sha256': 'f' * 64}
        self.set = {'clips_json': 'c', 'clips_sha256': 'c', 'rig_sha256': 'r', 'blend': 'b', 'blend_sha256': 'b',
                    'clips': [clip]}
        self.imported = {'clips': {'fresh_process': False, 'clips': {'walk': observed(clip)}}}
        self.rendered = {'clips': {'fresh_process': True, 'clips': {'walk': observed(clip)}}}

    def judged(self, rendered=True):
        return check.judge_clips(self.set, self.payload, self.bones, self.imported, self.rendered if rendered else None)

    def test_both_processes_agree(self):
        for rendered in (False, True):
            record, failures = self.judged(rendered)
            self.assertEqual((record['status'], record['count'], record['failed'], failures), ('pass', 1, 0, []))
        walk = record['clips']['walk']
        self.assertEqual((walk['frames'], walk['tracks'], walk['loop'], walk['fbx_sha256']), (30, 2, True, 'f' * 64))

    def test_a_miss_in_either_process_fails(self):
        for edit in (lambda: self.rendered['clips']['clips'].clear(), lambda: self.rendered.clear(),
                     lambda: self.rendered['clips'].update(fresh_process=False),
                     lambda: self.imported['clips']['clips']['walk'].update(loop=False)):
            self.setUp()
            edit()
            record, failures = self.judged()
            self.assertEqual((record['status'], record['failed']), ('fail', 1))
            self.assertTrue(failures)

    def test_boards_need_every_frame_and_motion(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            (folder / 'frames').mkdir()
            tiles = [['walk', 0, 1000], ['walk', 15, 1015]]

            def tile(at, x):
                image = Image.new('RGB', (80, 60), (40, 40, 40))
                image.paste((220, 200, 180), (x, 10, x + 30, 50))
                image.save(folder / f'frames/clip-{at:04d}.png')
            tile(1000, 5)
            with self.assertRaisesRegex(RuntimeError, 'clip-1015'):
                check.clip_boards(tiles, folder)
            tile(1015, 5)
            with self.assertRaisesRegex(RuntimeError, 'identical'):
                check.clip_boards(tiles, folder)
            tile(1015, 40)
            boards = check.clip_boards(tiles, folder)
            self.assertEqual(boards['walk']['frames'], [0, 15])
            with Image.open(folder / 'walk.png') as board:
                self.assertEqual(board.size, (240, 60))


class CombinedMeshTests(unittest.TestCase):
    """G2 a3 point 3: the receipt states one imported SkeletalMesh and one Preview SkeletalMeshActor, fail closed."""
    MESH = '/Game/X/Checks/t/Meshes/SKM_X.SKM_X'

    def setUp(self):
        inventory = {'mesh': self.MESH, 'namespace': '/Game/X/Checks/t', 'skeletal_mesh_assets': [self.MESH],
                     'material_slot_count': 1, 'lod_count': 1, 'lod0_section_count': 1}
        self.observed, self.persisted = dict(inventory), dict(inventory)
        self.preview = {'level': '/Game/X/Scenes/Preview',
                        'skeletal_mesh_actors': [{'actor': '/Game/X/Scenes/Preview.Preview:PersistentLevel.A', 'mesh': self.MESH}]}

    def verdict(self):
        return check.combined_mesh(self.observed, self.persisted, self.preview, 1)

    def test_one_asset_one_actor_passes_with_explicit_counts(self):
        record, failures = self.verdict()
        self.assertEqual(failures, [])
        self.assertEqual((record['status'], record['skeletal_mesh_assets_imported'], record['skeletal_mesh_actors_in_preview'],
                          record['mesh'], record['material_slot_count'], record['lod_count']),
                         ('pass', 1, 1, self.MESH, 1, 1))

    def test_more_or_missing_assets_actors_or_counts_fail(self):
        other = '/Game/X/Checks/t/Meshes/SKM_Y.SKM_Y'
        cases = {
            'two assets': lambda: self.observed.update(skeletal_mesh_assets=[self.MESH, other]),
            'no render inventory': lambda: self.persisted.pop('skeletal_mesh_assets'),
            'wrong asset': lambda: self.persisted.update(skeletal_mesh_assets=[other]),
            'two actors': lambda: self.preview['skeletal_mesh_actors'].append({'actor': 'B', 'mesh': other}),
            'no actor': lambda: self.preview.update(skeletal_mesh_actors=[]),
            'actor of another mesh': lambda: self.preview['skeletal_mesh_actors'][0].update(mesh=other),
            'missing preview': lambda: self.preview.clear(),
            'slot count': lambda: self.observed.update(material_slot_count=2),
            'zero lods': lambda: self.observed.update(lod_count=0),
            'lod mismatch': lambda: self.persisted.update(lod_count=2),
            'bool lod': lambda: self.persisted.update(lod_count=True),
        }
        for name, change in cases.items():
            with self.subTest(name):
                self.setUp()
                change()
                record, failures = self.verdict()
                self.assertTrue(failures)
                self.assertEqual(record['status'], 'fail')


class EditorInventoryAndCaptureTests(unittest.TestCase):
    """Editor helpers for G2 a3 points 1 and 3, executed against API doubles without Unreal."""

    def setUp(self):
        class SkeletalMeshActor:
            def __init__(self, path, mesh):
                self.path = path
                self.skeletal_mesh_component = SimpleNamespace(get_skeletal_mesh_asset=lambda: mesh)
            def get_path_name(self):
                return self.path
        self.Actor = SkeletalMeshActor
        mesh_asset = SimpleNamespace(get_path_name=lambda: '/Game/X/M.M', get_editor_property=lambda name: ['slot'])
        self.mesh = mesh_asset
        data = [SimpleNamespace(package_name='/Game/X/M', asset_name='M', asset_class_path=SimpleNamespace(asset_name='SkeletalMesh')),
                SimpleNamespace(package_name='/Game/X/T', asset_name='T', asset_class_path=SimpleNamespace(asset_name='Texture2D'))]
        self.registry = Mock()
        self.registry.get_assets_by_path.return_value = data
        subsystem = SimpleNamespace(get_lod_count=lambda mesh: 3)
        unreal = SimpleNamespace(SkeletalMeshActor=SkeletalMeshActor,
            AssetRegistryHelpers=SimpleNamespace(get_asset_registry=lambda: self.registry),
            SkeletalMeshEditorSubsystem=subsystem,
            get_editor_subsystem=lambda cls: SimpleNamespace(get_num_sections=lambda mesh, lod: 2))
        self.scope = {'unreal': unreal, 'NAMESPACE': '/Game/X'}
        path = Path(check.__file__).with_name('engine_check_editor.py')
        tree = ast.parse(path.read_text(encoding='utf8'))
        nodes = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in ('mesh_inventory', 'preview_inventory', 'rom_shots', 'rom_end')]
        nodes += [n for n in tree.body if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == 'ROM_WARM_UP' for t in n.targets)]
        exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec'), self.scope)

    def test_mesh_inventory_reads_registry_slots_lods_sections(self):
        self.assertEqual(self.scope['mesh_inventory'](self.mesh),
                         {'namespace': '/Game/X', 'skeletal_mesh_assets': ['/Game/X/M.M'], 'material_slot_count': 1,
                          'lod_count': 3, 'lod0_section_count': 2})
        self.registry.scan_paths_synchronous.assert_called_once_with(['/Game/X'], True)

    def test_preview_inventory_lists_every_skeletal_actor(self):
        actors = [self.Actor('A', self.mesh), object(), self.Actor('B', None)]
        self.assertEqual(self.scope['preview_inventory'](actors, '/Game/X/Scenes/Preview'),
                         {'level': '/Game/X/Scenes/Preview', 'skeletal_mesh_actors': [{'actor': 'A', 'mesh': '/Game/X/M.M'},
                                                                                       {'actor': 'B', 'mesh': None}]})

    def test_the_rom_sequence_ends_after_the_last_pose_of_every_set(self):
        # the serpent set has eight poses: a fixed 210-frame end dropped the eighth shot
        from Pipeline.engine.rom_contract import HOLD, POSE_SETS
        for name, poses in POSE_SETS.items():
            with self.subTest(name):
                shots = self.scope['rom_shots'](len(poses), HOLD, self.scope['ROM_WARM_UP'])
                end = self.scope['rom_end'](len(poses), HOLD)
                self.assertLess(shots[-1][1], end)
                self.assertEqual(end, len(poses) * HOLD)

    def test_rom_shots_one_frame_per_pose_with_warm_up_inside_the_hold(self):
        from Pipeline.engine.rom_contract import POSES, HOLD
        warm_up = self.scope['ROM_WARM_UP']
        shots = self.scope['rom_shots'](len(POSES), HOLD, warm_up)
        self.assertEqual(shots, [(i * HOLD + HOLD // 2, i * HOLD + HOLD // 2 + 1) for i in range(len(POSES))])
        for i, (start, _) in enumerate(shots):
            self.assertGreaterEqual(start - warm_up - 1, i * HOLD)   # MRQ backs up warm-up + one frame
        with self.assertRaisesRegex(ValueError, 'leave the pose hold'):
            self.scope['rom_shots'](len(POSES), HOLD, HOLD // 2)


class EditorMaterialTests(unittest.TestCase):
    """Execute editor functions against an API double, without importing Unreal."""

    def setUp(self):
        class Asset:
            def __init__(self, name='node'):
                self.name = name
                self.props = {'opacity_mask_clip_value': 0.333}
                self.inputs = {}
            def set_editor_property(self, name, value):
                self.props[name] = value
            def get_editor_property(self, name):
                return self.props[name]
            def get_path_name(self):
                return '/Game/Test/' + self.name
        self.Asset = Asset
        props = SimpleNamespace(**{name: name for name in ('MP_BASE_COLOR', 'MP_NORMAL', 'MP_AMBIENT_OCCLUSION',
            'MP_ROUGHNESS', 'MP_METALLIC', 'MP_OPACITY_MASK', 'MP_EMISSIVE_COLOR', 'MP_SUBSURFACE_COLOR')})
        class Multiply(Asset):
            pass
        class Scalar(Asset):
            pass
        class Vector(Asset):
            pass
        unreal = SimpleNamespace(Material=Asset, MaterialFactoryNew=Asset, MaterialInstanceConstant=Asset,
            MaterialInstanceConstantFactoryNew=Asset, MaterialExpressionTextureSampleParameter2D=Asset,
            MaterialExpressionMultiply=Multiply, MaterialExpressionScalarParameter=Scalar, MaterialExpressionVectorParameter=Vector,
            MaterialShadingModel=SimpleNamespace(MSM_TWO_SIDED_FOLIAGE='foliage'),
            LinearColor=lambda r, g, b, a: SimpleNamespace(r=r, g=g, b=b, a=a),
            BlendMode=SimpleNamespace(BLEND_MASKED='masked', BLEND_OPAQUE='opaque'),
            MaterialSamplerType=SimpleNamespace(SAMPLERTYPE_COLOR='color', SAMPLERTYPE_NORMAL='normal', SAMPLERTYPE_MASKS='masks'),
            MaterialProperty=props, MaterialUsage=SimpleNamespace(MATUSAGE_SKELETAL_MESH='skeletal'))
        def node(master, cls, *args):
            result = cls()
            result.master = master
            return result
        def connect_nodes(source, pin, target, target_pin):
            target.inputs[target_pin] = source
            return True
        def connect(node, pin, prop):
            node.master.inputs[prop] = (node, pin)
            return True
        self.mel = Mock()
        self.mel.create_material_expression.side_effect = node
        self.mel.connect_material_property.side_effect = connect
        self.mel.connect_material_expressions.side_effect = connect_nodes
        self.mel.get_inputs_for_material_expression.side_effect = lambda master, node: list(node.inputs.values())
        self.mel.set_material_instance_parent.side_effect = lambda instance, master: instance.set_editor_property('parent', master)
        self.mel.get_material_property_input_node.side_effect = lambda master, prop: master.inputs.get(prop, (None, None))[0]
        self.mel.get_material_property_input_node_output_name.side_effect = lambda master, prop: master.inputs.get(prop, (None, None))[1]
        self.scope = {'unreal': unreal, 'MEL': self.mel, 'EAL': Mock(), 'NAME': 'Test', 'NAMESPACE': '/Game/Test',
            'CONFIG': {'materials': {'Hair': {'masked': True}, 'Bone': {'masked': False}}},
            'new_asset': lambda name, *args: Asset(name)}
        path = Path(check.__file__).with_name('engine_check_editor.py')
        tree = ast.parse(path.read_text(encoding='utf8'))
        names = {'membrane_light', 'material_master', 'materials', 'inspect_materials', 'save_asset', 'import_stage', 'render_stage'}
        code = ast.Module(body=[n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names], type_ignores=[])
        exec(compile(code, str(path), 'exec'), self.scope)

    def test_distinct_opaque_and_masked_masters_and_opacity_r_wiring(self):
        textures = {name: {c: self.Asset(c) for c in channels} for name, channels in
                    [('Bone', check.CHANNELS), ('Hair', check.CHANNELS + ('Opacity',))]}
        instances = self.scope['materials'](textures)
        bone, hair = (instances[name].get_editor_property('parent') for name in ('Bone', 'Hair'))
        self.assertIsNot(bone, hair)
        self.assertEqual(bone.props['blend_mode'], 'opaque')
        self.assertFalse(bone.props['two_sided'])
        self.assertNotIn('MP_OPACITY_MASK', bone.inputs)
        opacity, pin = hair.inputs['MP_OPACITY_MASK']
        self.assertEqual(pin, 'R')
        self.assertEqual(opacity.props['parameter_name'], 'Opacity')
        self.assertEqual(opacity.props['sampler_type'], 'masks')
        self.mel.set_material_instance_texture_parameter_value.assert_any_call(instances['Hair'], 'Opacity', textures['Hair']['Opacity'])
        actual = self.scope['inspect_materials'](instances)
        self.assertEqual(actual['Hair']['opacity_parameter'], 'Opacity')
        self.assertEqual(actual['Hair']['opacity_output'], 'R')
        self.assertEqual(actual['Hair']['blend_mode'], 'masked')
        self.assertTrue(actual['Hair']['two_sided'])
        self.assertEqual(actual['Hair']['opacity_mask_clip_value'], 0.333)

    def test_an_opaque_set_can_be_drawn_from_both_sides(self):
        self.scope['CONFIG']['materials'] = {'Body': {'masked': False, 'two_sided': True}, 'Head': {'masked': False}}
        textures = {name: {c: self.Asset(c) for c in check.CHANNELS} for name in ('Body', 'Head')}
        instances = self.scope['materials'](textures)
        body, head = (instances[name].get_editor_property('parent') for name in ('Body', 'Head'))
        self.assertIsNot(body, head)
        self.assertEqual((body.props['blend_mode'], body.props['two_sided']), ('opaque', True))
        self.assertEqual((head.props['blend_mode'], head.props['two_sided']), ('opaque', False))

    def test_light_goes_through_a_translucent_skin_only(self):
        self.scope['CONFIG']['materials'] = {'Wing': {'masked': True, 'translucent': True}, 'Hair': {'masked': True}}
        inside = patch.dict(sys.modules, {'unreal': Mock()})                    # ue_creature_import.py as the editor imports it
        inside.start()
        self.addCleanup(inside.stop)
        from Pipeline.engine.ue_creature_import import Creature
        light = list(Creature('Test').membrane)
        self.mel.get_material_instance_vector_parameter_value.side_effect = lambda instance, name: next(
            n.props['default_value'] for n in instance.get_editor_property('parent').inputs['MP_SUBSURFACE_COLOR'][0].inputs.values()
            if n.props['parameter_name'] == name)
        textures = {name: {c: self.Asset(c) for c in check.CHANNELS + ('Opacity',)} for name in ('Wing', 'Hair')}
        instances = self.scope['materials'](textures)
        wing, hair = (instances[name].get_editor_property('parent') for name in ('Wing', 'Hair'))
        self.assertIsNot(wing, hair)
        self.assertEqual(wing.props['shading_model'], 'foliage')
        self.assertNotIn('shading_model', hair.props)
        self.assertNotIn('MP_SUBSURFACE_COLOR', hair.inputs)
        self.assertEqual(hair.name, 'M_Test_MaskedMaster')
        actual = self.scope['inspect_materials'](instances)
        self.assertEqual((actual['Wing']['shading_model'], sorted(actual['Wing']['subsurface_inputs']), actual['Wing']['membrane_light']),
                         ('two_sided_foliage', ['BaseColor', 'MembraneLight'], light))
        self.assertEqual(actual['Wing']['package_membrane_light'], light)
        self.assertEqual(set(actual['Hair']), {'parent', 'blend_mode', 'two_sided', 'opacity_mask_clip_value', 'opacity_parameter', 'opacity_output'})
        self.mel.connect_material_property.side_effect = lambda node, pin, prop: prop != 'MP_SUBSURFACE_COLOR'
        with self.assertRaisesRegex(RuntimeError, 'MembraneLight'):
            self.scope['materials'](textures)

    def test_emissive_times_the_intensity_parameter(self):
        self.scope['CONFIG']['materials'] = {'Body': {'masked': False, 'emissive_intensity': 2.5}, 'Bone': {'masked': False}}
        self.mel.get_material_instance_scalar_parameter_value.return_value = 2.5
        textures = {name: {c: self.Asset(c) for c in channels} for name, channels in
                    [('Bone', check.CHANNELS), ('Body', check.CHANNELS + ('Emissive',))]}
        instances = self.scope['materials'](textures)
        bone, body = (instances[name].get_editor_property('parent') for name in ('Bone', 'Body'))
        self.assertIsNot(bone, body)
        self.assertNotIn('MP_EMISSIVE_COLOR', bone.inputs)
        self.mel.set_material_instance_scalar_parameter_value.assert_called_once_with(instances['Body'], 'EmissiveIntensity', 2.5)
        actual = self.scope['inspect_materials'](instances)
        self.assertEqual((actual['Body']['emissive_inputs'], actual['Body']['emissive_intensity']),
                         (['Emissive', 'EmissiveIntensity'], 2.5))
        self.assertNotIn('emissive_inputs', actual['Bone'])

    def test_editor_refuses_missing_opacity(self):
        with self.assertRaisesRegex(RuntimeError, 'requires Opacity'):
            self.scope['materials']({'Hair': {c: self.Asset(c) for c in check.CHANNELS}})

    def test_failed_connection_never_succeeds(self):
        self.mel.connect_material_property.side_effect = lambda node, pin, prop: prop != 'MP_OPACITY_MASK'
        with self.assertRaisesRegex(RuntimeError, 'cannot connect Opacity'):
            self.scope['materials']({'Hair': {c: self.Asset(c) for c in check.CHANNELS + ('Opacity',)}})

    def test_save_forced_and_failure_propagated(self):
        asset = self.Asset('mesh')
        self.scope['EAL'].save_loaded_asset.return_value = True
        self.scope['save_asset'](asset)
        self.scope['EAL'].save_loaded_asset.assert_called_once_with(asset, only_if_is_dirty=False)
        self.scope['EAL'].save_loaded_asset.return_value = False
        with self.assertRaisesRegex(RuntimeError, 'asset save failed'):
            self.scope['save_asset'](asset)

    def test_mesh_modified_before_slot_assignment_and_saved(self):
        events = []
        slot = self.Asset('slot')
        slot.props['material_slot_name'] = 'Body'
        original_set = slot.set_editor_property
        def assign(name, value):
            events.append('assign')
            original_set(name, value)
        slot.set_editor_property = assign
        mesh = self.Asset('mesh')
        mesh.props['materials'] = [slot]
        mesh.modify = lambda: events.append('modify')
        self.scope.update(import_textures=lambda: {}, materials=lambda textures: {'Body': self.Asset('MI')},
                          import_skeletal=lambda: mesh, inspect_mesh=lambda *args: {}, REPORT={})
        self.scope['EAL'].does_directory_exist.return_value = False
        self.scope['EAL'].save_loaded_asset.side_effect = lambda *args, **kwargs: events.append('save') or True
        self.scope['import_stage']()
        self.assertEqual(events, ['modify', 'assign', 'save'])

    def test_render_reloads_before_level_or_material_mutation(self):
        observed = {'mesh': '/Game/Test/Mesh'}
        mesh = self.Asset('Mesh')
        self.scope['unreal'].SkeletalMesh = self.Asset
        self.scope['unreal'].load_asset = Mock(return_value=mesh)
        self.scope['unreal'].LevelEditorSubsystem = object
        self.scope['unreal'].get_editor_subsystem = Mock(side_effect=RuntimeError('stop before level'))
        self.scope['CONFIG']['textures'] = {'Body': {'BaseColor': {}}}
        report = {}
        self.scope.update(json=json, OUT=Mock(), REPORT=report, inspect_mesh=Mock(return_value=observed))
        self.scope['OUT'].__truediv__ = Mock(return_value=SimpleNamespace(read_text=lambda **kwargs: json.dumps(observed)))
        with self.assertRaisesRegex(RuntimeError, 'stop before level'):
            self.scope['render_stage']()
        self.assertEqual(report['persisted_observed'], dict(observed, result='ok'))
        self.assertEqual(self.scope['unreal'].load_asset.call_count, 3)
        self.scope['EAL'].save_loaded_asset.assert_not_called()


if __name__ == '__main__':
    unittest.main()
