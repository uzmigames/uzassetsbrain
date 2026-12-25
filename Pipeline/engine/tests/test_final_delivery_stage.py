"""Final/ step: the checked delivery set copied into a creature folder only with --final, with a provenance manifest,
and refused whenever the set or its receipts are not a complete, passed delivery - the UzEngine set included."""
import json
from pathlib import Path
import struct
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from Pipeline.engine import final_delivery_stage as stage  # noqa: E402

UZPAINTER_SHA = 'a' * 64
TOOLBOX_SHA = 'd' * 64


def write(deliver, rel, data):
    path = deliver / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return entry(deliver, rel)


def entry(deliver, rel):
    path = deliver / rel
    return {'path': rel, 'sha256': stage.sha256(path), 'bytes': path.stat().st_size}


def cook_report(folder, glb_sha, material='Body', name='X', derived=False):
    """A delivery.cook_uzengine report of the shape Toolbox/src/ops_delivery.cpp writes, its cooked files written into
    folder (placeholder bytes, real hashes): the passing case each knob of the tests breaks. No real cook runs. derived:
    the toolbox rewrote UzPainter's .uzmat from the delivery material (panel option B, as the real cook did on a
    Blender GLB with doubleSided true): sha256 keeps UzPainter's receipt hash, final_sha256 is the shipped file."""
    folder.mkdir(parents=True, exist_ok=True)

    def cooked(file, data):
        (folder / file).write_bytes(data)
        return stage.sha256(folder / file)

    items = [{'path': f'{material}_{b}.uztexture', 'format': 'uztexture', 'verified': True, 'mismatches': [],
              'sha256': cooked(f'{material}_{b}.uztexture', f'UZTX {b}'.encode()),
              'receipt': {'uztexture': {'binding': b}}} for b in ('albedo', 'normal', 'orm', 'emissive')]
    items.append({'path': f'{material}.uzmat', 'format': 'uzmat', 'verified': True, 'mismatches': [],
                  'sha256': cooked(f'{material}.uzmat', b'{"twoSided":false,"version":1}\n'), 'receipt': {'uzmat': {}}})
    contract = None
    if derived:
        items[-1]['final_sha256'] = cooked(f'{material}.uzmat', b'{"twoSided":true,"version":1}\n')
        contract = {'ok': True, 'changed': ['/twoSided'], 'mismatches': [], 'uzpainter_sha256': items[-1]['sha256'],
                    'final_sha256': items[-1]['final_sha256']}
    mesh, skeleton = f'SKM_{name}.uzmesh', f'SK_{name}.uzskel'
    return {'operation': 'delivery.cook_uzengine', 'diagnostics_pass': True,
            'source_files': [{'path': f'C:/attempt/export/SKM_{name}.glb', 'sha256': glb_sha},
                             {'path': 'C:/attempt/work/uzengine-cook.json', 'sha256': 'c' * 64}],
            'engine_contract': {'checked': True, 'drift': False, 'commit': 'bb5b5565',
                                'headers': [{'path': 'engine/animation/skeleton_io.h', 'matches': True}]},
            'mesh': {'file': mesh, 'sha256': cooked(mesh, b'UZMS'), 'skinned': True, 'reread_ok': True,
                     'skeleton_path': skeleton},
            'skeleton': {'file': skeleton, 'sha256': cooked(skeleton, b'UZSK'), 'reread_ok': True},
            'textures': {'requested': True, 'ok': True, 'cooker': {'sha256': UZPAINTER_SHA, 'verb': 'cook-uzengine'},
                         'materials': [{'name': material, 'cook': {'verified': True, 'files': items},
                                        **({'uzmat_contract': contract} if contract else {})}]},
            'files': [mesh, skeleton] + [i['path'] for i in items]}


def uzengine_record(material='Body'):
    return {'schema': 'uzengine-set-v1', 'made': True, 'pass': True, 'problems': [],
            'materials': {material: {b: f'uzengine_{material}_{b}'
                                     for b in ('albedo', 'normal', 'orm', 'emissive', 'material')}},
            'toolbox': {'path': 'C:/candidates/UzAsset3D.exe', 'sha256': TOOLBOX_SHA},
            'uzpainter': {'path': 'C:/UzPainter.exe', 'sha256': UZPAINTER_SHA},
            'format_discrepancies':[{'item': 'skeleton', 'renamed': False, 'documented': {'name': '.uzskeleton'},
                                      'delivered': {'name': 'SK_X.uzskel'}}],
            'pending': 'the UzEngine load and harmonisation are a later step'}


def make_attempt(attempt, lods=((1, True), (2, True), (3, True)), maps=('BaseColor', 'Normal', 'ORM'), px=(2048, 4096),
                 engine_status='pass', unreal=True, byte_identical=True, missing=(), uzengine=True, cook=None,
                 record=None, glb_ok=True, derived=False, lod_pin=TOOLBOX_SHA):
    """An engine_check attempt folder: deliver/ with its manifest (the UzEngine set cooked into deliver/uzengine/),
    export/engine-receipt.json and, when unreal, the Unreal receipt; every knob makes one way a delivery can be wrong
    (cook and record are functions that break the cook report or the manifest's uzengine record; lod_pin is the
    toolbox SHA-256 every LOD level names, None for a level without its toolbox record)."""
    deliver = attempt / 'deliver'
    files = {}
    for key, name in (('low_fbx', 'SKM_X.fbx'), ('low_glb', 'SKM_X.glb'), ('high_fbx', 'X_High.fbx'),
                      ('spp', 'X.spp'), ('skm_rest', 'skm_rest.json')):
        files[key] = write(deliver, name, name.encode())
    for n, ok in lods:
        if ok:
            for kind in ('fbx', 'glb'):
                files[f'lod{n}_{kind}'] = write(deliver, f'SKM_X_LOD{n}.{kind}', f'lod{n}{kind}'.encode())
    for channel in maps:
        item = write(deliver, f'T_X_Body_{channel}.png', f'{channel} small'.encode())
        item['px'] = [px[0], px[0]]
        item['master'] = {**write(deliver, f'master/T_X_Body_{channel}.png', f'{channel} master'.encode()),
                          'px': [px[1], px[1]]}
        files[f'texture_{channel}'] = item
    uz = None
    if uzengine:
        report = cook_report(deliver / 'uzengine', files['low_glb']['sha256'], derived=derived)
        if cook:
            cook(report)
        write(deliver, 'uzengine/cook-report.json', json.dumps(report).encode())
        files['uzengine_cook_report'] = entry(deliver, 'uzengine/cook-report.json')
        files['uzengine_mesh'] = entry(deliver, 'uzengine/SKM_X.uzmesh')
        files['uzengine_skeleton'] = entry(deliver, 'uzengine/SK_X.uzskel')
        for b in ('albedo', 'normal', 'orm', 'emissive'):
            files[f'uzengine_Body_{b}'] = entry(deliver, f'uzengine/Body_{b}.uztexture')
        files['uzengine_Body_material'] = entry(deliver, 'uzengine/Body.uzmat')
        uz = uzengine_record()
        if record:
            record(uz, files)
    (deliver / 'deliver-manifest.json').write_text(json.dumps(
        {'schema': 'delivery-set-v4', 'name': 'X', 'texture_set': 'Body', 'delivery_px': 2048, 'files': files,
         'missing': list(missing), 'pending': {'uzengine_harmonisation': 'later', 'assembly_blend': 'none'},
         'glb_textures': {'pass': glb_ok, 'problems': [] if glb_ok else ['orm: channels R (AO) differ']},
         'uzengine': uz,
         'lods': [{'level': n, 'pass': ok, 'failures': [] if ok else ['UV overlap'],
                   **({'toolbox': {'path': 'C:/candidates/UzAsset3D.exe', 'sha256': lod_pin}} if lod_pin is not None
                      else {})} for n, ok in lods]}))
    fbx_sha = files['low_fbx']['sha256']
    (attempt / 'export').mkdir(parents=True)
    (attempt / 'export/engine-receipt.json').write_text(json.dumps(
        {'status': engine_status, 'failures': [] if engine_status == 'pass' else ['x'],
         'delivered_fbx': {'sha256': fbx_sha}, 'lods': {'expected': 3}}))
    if unreal:
        (attempt / 'unreal/export').mkdir(parents=True)
        (attempt / 'unreal/export/engine-receipt.json').write_text(json.dumps(
            {'status': 'pass', 'delivered_fbx': {'sha256': fbx_sha}, 'lineage': {'byte_identical': byte_identical}}))
    return deliver


class FinalDelivery(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)
        self.creature = self.dir / 'Creatures/Humanoids/Fixture'
        self.creature.mkdir(parents=True)
        self.deliver = make_attempt(self.dir / 'a1')

    def final(self, deliver, *extra):
        return stage.main(['--deliver', str(deliver), '--creature', str(self.creature),
                           '--attempt', '00-Body/engine_check a1', '--final', *extra])

    def test_nothing_without_the_final_flag(self):
        code = stage.main(['--deliver', str(self.deliver), '--creature', str(self.creature), '--attempt', 'a1'])
        self.assertEqual(code, 3)
        self.assertFalse((self.creature / 'Final').exists())

    def test_final_copies_the_set_with_provenance(self):
        self.assertEqual(self.final(self.deliver / 'deliver-manifest.json', '--require-unreal'), 0)
        final = self.creature / 'Final'
        self.assertEqual(sorted(p.name for p in final.iterdir()),
                         sorted(['SKM_X.fbx', 'SKM_X.glb', 'X_High.fbx', 'X.spp', 'skm_rest.json', 'master', 'uzengine',
                                 'final-manifest.json', 'T_X_Body_BaseColor.png', 'T_X_Body_Normal.png',
                                 'T_X_Body_ORM.png'] + [f'SKM_X_LOD{n}.{k}' for n in (1, 2, 3) for k in ('fbx', 'glb')]))
        self.assertEqual((final / 'master/T_X_Body_ORM.png').read_bytes(), b'ORM master')
        self.assertEqual(sorted(p.name for p in (final / 'uzengine').iterdir()),
                         sorted(['SKM_X.uzmesh', 'SK_X.uzskel', 'Body.uzmat', 'cook-report.json']
                                + [f'Body_{b}.uztexture' for b in ('albedo', 'normal', 'orm', 'emissive')]))
        record = json.loads((final / 'final-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual((record['creature'], record['runner_attempt'], record['name']),
                         ('Fixture', '00-Body/engine_check a1', 'X'))
        self.assertEqual(record['source_manifest_sha256'], stage.sha256(self.deliver / 'deliver-manifest.json'))
        self.assertEqual({k: v['status'] for k, v in record['receipts'].items()}, {'engine': 'pass', 'unreal': 'pass'})
        for f in record['files']:
            self.assertEqual(stage.sha256(self.creature / f['final_path']), f['sha256'])
        # the skeleton is delivered in the runtime's binary format, recorded against the documented JSON, never renamed
        self.assertEqual([(d['item'], d['documented']['name'], d['delivered']['name'], d['renamed'])
                          for d in record['uzengine']['format_discrepancies']],
                         [('skeleton', '.uzskeleton', 'SK_X.uzskel', False)])
        self.assertIn('uzengine_harmonisation', record['pending'])
        self.assertEqual(record['uzengine']['toolbox']['sha256'], TOOLBOX_SHA)
        self.assertTrue(record['glb_textures']['pass'])
        self.assertEqual(self.final(self.deliver), 1)                       # no overwrite without --replace
        record_copy = self.dir / 'runner/a1/final-manifest.json'
        self.assertEqual(self.final(self.deliver, '--replace', '--record', str(record_copy)), 0)
        self.assertEqual(json.loads(record_copy.read_text(encoding='utf-8'))['schema'], 'final-delivery-v2')

    def assertRefused(self, deliver, words, *extra):
        manifest, files, problems, _ = stage.plan(deliver, require_unreal='--require-unreal' in extra)
        self.assertTrue(any(words in p for p in problems), problems)
        self.assertEqual(self.final(deliver, *extra), 1)
        self.assertFalse((self.creature / 'Final').exists())

    def test_reviewer_repro_failed_lod_and_missing_maps_refused(self):
        # the reviewer's case: a failed LOD and no Normal or ORM map, yet publication succeeded before the fix
        bad = make_attempt(self.dir / 'repro', lods=((1, False),), maps=('BaseColor',))
        manifest, files, problems, _ = stage.plan(bad)
        joined = ' '.join(problems)
        for words in ('LOD1 failed', 'required map Normal', 'required map ORM', '1 LOD levels in the set, 3 requested'):
            self.assertIn(words, joined)
        self.assertEqual(self.final(bad), 1)
        self.assertFalse((self.creature / 'Final').exists())

    def test_every_incomplete_or_unaccepted_set_refused(self):
        cases = [
            (dict(missing=['spp']), 'incomplete'),
            (dict(lods=((1, True), (2, False), (3, True))), 'LOD2 failed'),
            (dict(lods=((1, True), (2, True))), '2 LOD levels in the set, 3 requested'),
            (dict(px=(1024, 4096)), 'the class size is 2048'),
            (dict(engine_status='fail'), 'engine receipt did not pass'),
            (dict(byte_identical=False), 'lineage.byte_identical'),
        ]
        for i, (knobs, words) in enumerate(cases):
            with self.subTest(words=words):
                self.assertRefused(make_attempt(self.dir / f'bad{i}', **knobs), words)

    def test_every_uzengine_gap_refused(self):
        def textures(**values):
            return lambda r: r['textures'].update(values)

        def drop_uzmat(r):
            items = r['textures']['materials'][0]['cook']['files']
            r['textures']['materials'][0]['cook']['files'] = [i for i in items if i['format'] != 'uzmat']
            r['files'].remove('Body.uzmat')

        def drop_file(key):
            return lambda uz, files: files.pop(key)

        cases = [
            (dict(uzengine=False), 'no UzEngine record'),
            (dict(uzengine=False), 'required file uzengine_mesh is not in the delivery set'),
            (dict(cook=textures(requested=False)), 'the textures were not requested'),
            (dict(cook=textures(ok='not requested')), 'the textures did not cook'),
            (dict(cook=lambda r: r.update(diagnostics_pass=False)), 'its own diagnostics'),
            (dict(cook=lambda r: r['mesh'].update(skinned=False)), '.uzmesh is not skinned'),
            (dict(cook=lambda r: r['mesh'].update(reread_ok=False)), '.uzmesh did not reread'),
            (dict(cook=lambda r: r['skeleton'].update(reread_ok=False)), '.uzskel did not reread'),
            (dict(cook=lambda r: r['engine_contract'].update(drift=True)), 'handshake'),
            (dict(cook=lambda r: r['engine_contract'].update(checked=False)), 'handshake'),
            (dict(cook=lambda r: r['source_files'][0].update(sha256='0' * 64)), 'not the delivered GLB'),
            (dict(cook=textures(cooker={'sha256': 'b' * 64})), 'another UzPainter'),
            (dict(cook=drop_uzmat), 'without a verified .uzmat'),
            (dict(cook=lambda r: r['mesh'].update(sha256='0' * 64)), 'differ from the SHA-256 the report records'),
            (dict(record=lambda uz, files: uz.update({'pass': False, 'problems': ['x']})), 'cook did not pass'),
            (dict(record=lambda uz, files: uz.update(format_discrepancies=[])), 'skeleton format record'),
            # the toolbox pin refused at Final as well, not only by the export stage
            (dict(record=lambda uz, files: uz['toolbox'].update(sha256='')), 'no toolbox pin SHA-256'),
            (dict(record=lambda uz, files: uz.pop('toolbox')), 'no toolbox pin SHA-256'),
            (dict(record=drop_file('uzengine_Body_emissive')), 'cooked files not in the delivery set'),
            (dict(record=drop_file('uzengine_Body_orm')), 'UzEngine Body orm is not in the delivery set'),
            # the cook receipt alone missing: refused as a required file and by the cook re-check itself
            (dict(record=drop_file('uzengine_cook_report')),
             'required file uzengine_cook_report is not in the delivery set'),
            (dict(record=drop_file('uzengine_cook_report')), 'the UzEngine cook report is not in the delivery set'),
            (dict(glb_ok=False), 'glb_textures did not pass'),
        ]
        for i, (knobs, words) in enumerate(cases):
            with self.subTest(words=words):
                self.assertRefused(make_attempt(self.dir / f'uz{i}', **knobs), words)

    def test_a_set_made_without_the_engine_is_complete(self):
        # no UzEngine on the machine: the manifest says so and the rest is published; a stray cooked file is refused
        def without(path, **change):
            deliver = make_attempt(self.dir / path, uzengine=False)
            manifest = json.loads((deliver / 'deliver-manifest.json').read_text())
            manifest['uzengine'] = {'schema': 'uzengine-set-v1', 'made': False, 'pass': None, 'reason': 'no engine'}
            manifest.update(change)
            (deliver / 'deliver-manifest.json').write_text(json.dumps(manifest))
            return deliver, manifest
        deliver, manifest = without('plain')
        self.assertEqual(stage.plan(deliver)[2], [])
        stray, _ = without('stray', files={**manifest['files'], 'uzengine_mesh': manifest['files']['low_fbx']})
        self.assertTrue(any('uzengine_mesh' in p for p in stage.plan(stray)[2]))
        unchecked, _ = without('unchecked', glb_textures={'pass': False})
        self.assertRefused(unchecked, 'glb_textures did not pass')

    def test_derived_uzmat_checked_by_its_shipped_hash(self):
        # the real cook rewrote Body.uzmat from the GLB's doubleSided: the shipped file is gated by
        # final_sha256 and its uzmat_contract, never by UzPainter's receipt hash alone
        materials = lambda r: r['textures']['materials'][0]                                           # noqa: E731
        for i, (cook, words) in enumerate((
                (lambda r: materials(r)['uzmat_contract'].update(ok=False), '.uzmat derivation failed'),
                (lambda r: materials(r)['cook']['files'][-1].pop('final_sha256'),
                 "differ from the SHA-256 the report records: ['Body.uzmat']"))):
            with self.subTest(words=words):
                self.assertRefused(make_attempt(self.dir / f'derived{i}', derived=True, cook=cook), words)
        self.assertEqual(self.final(make_attempt(self.dir / 'derived', derived=True)), 0)

    def with_emissive(self, folder, cooked='e' * 64, px=2048):
        deliver = self.dir / folder / 'deliver'

        def record(uz, files):
            files['texture_Emissive'] = {**write(deliver, 'T_X_Body_Emissive.png', b'Emissive small'), 'px': [px, px],
                                         'master': {**write(deliver, 'master/T_X_Body_Emissive.png', b'Emissive master'),
                                                    'px': [4096, 4096]}}

        def cook(report):
            report['textures']['materials'][0]['embedded_images'] = {'emissive': {'sha256': cooked}} if cooked else {}
        make_attempt(self.dir / folder, record=record, cook=cook)
        manifest = json.loads((deliver / 'deliver-manifest.json').read_text())
        manifest['glb_textures']['materials'] = [{'material': 'Body', 'slots': {'emissive': {'sha256': 'e' * 64}}}]
        (deliver / 'deliver-manifest.json').write_text(json.dumps(manifest))
        return deliver

    def test_emissive_map_delivered_and_cooked(self):
        self.assertRefused(self.with_emissive('black', cooked=None), 'emissive was not cooked from the delivered')
        self.assertRefused(self.with_emissive('other', cooked='0' * 64), 'emissive was not cooked from the delivered')
        self.assertRefused(self.with_emissive('small', px=1024), 'the class size is 2048')
        self.assertEqual(self.final(self.with_emissive('glow')), 0)
        self.assertEqual((self.creature / 'Final/master/T_X_Body_Emissive.png').read_bytes(), b'Emissive master')

    def with_clips(self, folder, checked=None, drop=None):
        deliver = make_attempt(self.dir / folder)
        manifest = json.loads((deliver / 'deliver-manifest.json').read_text())
        manifest['files']['animation_walk'] = write(deliver, 'animations/A_X_walk.fbx', b'walk')
        manifest['files']['animation_clips'] = write(deliver, 'animations/clips.json', b'{}')
        manifest['animations'] = {'clips_json': 'animation_clips', 'clips': {'walk': {'key': 'animation_walk'}}}
        if drop:
            del manifest['files'][drop]
        (deliver / 'deliver-manifest.json').write_text(json.dumps(manifest))
        path = self.dir / folder / 'unreal/export/engine-receipt.json'
        receipt = json.loads(path.read_text())
        sha = stage.sha256(deliver / 'animations/A_X_walk.fbx')
        receipt['clips'] = checked(sha) if checked else {'status': 'pass', 'clips': {'walk': {'fbx_sha256': sha}}}
        path.write_text(json.dumps(receipt))
        return deliver

    def test_clips_published_only_as_unreal_passed_them(self):
        words = 'did not pass the delivered animation clips'
        for folder, checked in (('unchecked', lambda sha: {}),
                                ('failed', lambda sha: {'status': 'fail', 'clips': {'walk': {'fbx_sha256': sha}}}),
                                ('changed', lambda sha: {'status': 'pass', 'clips': {'walk': {'fbx_sha256': '0' * 64}}})):
            with self.subTest(folder):
                self.assertRefused(self.with_clips(folder, checked), words)
        self.assertRefused(self.with_clips('nofile', drop='animation_walk'), 'animation files not in the delivery set')
        self.assertEqual(self.final(self.with_clips('clips'), '--require-unreal'), 0)
        self.assertEqual((self.creature / 'Final/animations/A_X_walk.fbx').read_bytes(), b'walk')
        record = json.loads((self.creature / 'Final/final-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(list(record['animations']['clips']), ['walk'])

    def test_cook_checks_name_every_gate(self):
        folder = self.dir / 'cook'
        report = cook_report(folder, 'f' * 64)
        checks = stage.cook_checks(report, folder, 'f' * 64, UZPAINTER_SHA)
        self.assertEqual(checks['problems'], [])
        self.assertEqual((checks['materials'], checks['outputs'], checks['outputs_missing'],
                          checks['output_hash_mismatches']), (1, 7, 0, 0))
        none = stage.cook_checks(None, folder, 'f' * 64, UZPAINTER_SHA)
        self.assertEqual(none['problems'][0], 'no readable cook report')
        self.assertFalse(any(none[k] for k in stage.COOK_WORDS if k != 'cooker_matches_pin'))
        (folder / 'SK_X.uzskel').unlink()
        self.assertIn("cooked files missing: ['SK_X.uzskel']", stage.cook_checks(report, folder, 'f' * 64)['problems'])

    def test_unreal_receipt_required_on_request(self):
        no_unreal = make_attempt(self.dir / 'nounreal', unreal=False)
        self.assertRefused(no_unreal, 'the import is required', '--require-unreal')
        self.assertEqual(self.final(no_unreal), 0)                          # checked whenever present, required on request

    def test_lod_without_its_toolbox_pin_refused(self):
        # a LOD level is traceable only to the pinned toolbox it ran on: no record or an empty pin is refused
        for i, pin in enumerate((None, '', 'not-a-sha')):
            with self.subTest(pin=pin):
                self.assertRefused(make_attempt(self.dir / f'lodpin{i}', lod_pin=pin),
                                   'LOD1 names no pinned toolbox SHA-256')

    def test_attempt_defaults_to_the_attempt_folder_of_the_deliver_set(self):
        # the tracked final stage names the accepted engine_check attempt only through its deliver manifest
        code = stage.main(['--deliver', str(self.deliver / 'deliver-manifest.json'), '--creature', str(self.creature),
                           '--final', '--require-unreal'])
        self.assertEqual(code, 0)
        record = json.loads((self.creature / 'Final/final-manifest.json').read_text(encoding='utf-8'))
        self.assertEqual(record['runner_attempt'], str((self.dir / 'a1').resolve()))   # outside the repository: full path
        self.assertEqual(record['source_deliver'], str(self.deliver.resolve()))

    def test_lod_listed_as_passed_without_its_files_refused(self):
        deliver = make_attempt(self.dir / 'nolodfile')
        manifest = json.loads((deliver / 'deliver-manifest.json').read_text())
        del manifest['files']['lod3_glb']
        (deliver / 'deliver-manifest.json').write_text(json.dumps(manifest))
        self.assertRefused(deliver, 'LOD3 GLB is not in the delivery set')

    def test_changed_file_or_receipt_mismatch_refused(self):
        (self.deliver / 'SKM_X.fbx').write_bytes(b'changed after the manifest')
        self.assertRefused(self.deliver, 'changed since the manifest')
        other = make_attempt(self.dir / 'otherfbx')
        receipt = json.loads((self.dir / 'otherfbx/export/engine-receipt.json').read_text())
        receipt['delivered_fbx']['sha256'] = '0' * 64
        (self.dir / 'otherfbx/export/engine-receipt.json').write_text(json.dumps(receipt))
        self.assertRefused(other, 'engine receipt names another delivered FBX')
        cooked = make_attempt(self.dir / 'cookedchanged')
        (cooked / 'uzengine/SKM_X.uzmesh').write_bytes(b'edited after the cook')
        self.assertRefused(cooked, 'uzengine_mesh: uzengine/SKM_X.uzmesh changed since the manifest')



def bc7_uztexture(alpha):
    """A BC7 .uztexture (format 4) of the 4 x 4 blocks of alpha {0..255 per block}, one mip: solid mode-6 blocks."""
    blocks = b''
    for row in alpha:
        for code in row:
            bits, at = 1 << 6, 7                                       # mode 6
            for value in (90, 90, 60, 60, 40, 40, code >> 1, code >> 1):
                bits |= value << at
                at += 7
            blocks += (bits | (code & 1) << 63 | (code & 1) << 64).to_bytes(16, 'little')
    width, height = 4 * len(alpha[0]), 4 * len(alpha)
    return (b'UTXZ' + struct.pack('<6I', 1, width, height, 1, 4, 1)).ljust(64, b'\0') + \
        struct.pack('<QQII', 88, len(blocks), width, height) + blocks


class MaskOfTheCookedSet(unittest.TestCase):
    def test_the_cut_is_read_back_from_a_bc7_albedo(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            codes = [[0, 60, 84, 85], [120, 255, 0, 255]]                # the cutoff 0.333 lies between 84 and 85
            uzmat = {'blendMode': 'Masked', 'twoSided': True, 'expressions': [
                {'id': 1, 'type': 'PBROutput', 'floatParams': {'alphaClipThreshold': 0.333},
                 'inputs': [{'pin': 5, 'srcExpr': 2, 'srcPin': 4}]},
                {'id': 2, 'type': 'TextureSample', 'stringParams': {'texturePath': 'Body_albedo.uztexture'}}]}
            (folder / 'Body.uzmat').write_text(json.dumps(uzmat), encoding='utf-8')
            (folder / 'Body_albedo.uztexture').write_bytes(bc7_uztexture(codes))
            mask = np.kron(np.array(codes, np.uint8), np.ones((4, 4), np.uint8))
            np.testing.assert_array_equal(stage.uztexture_alpha(folder / 'Body_albedo.uztexture')[0], mask)
            Image.fromarray(mask).save(folder / 'opacity.png')
            record = stage.mask_checks(folder, 'Body', folder / 'opacity.png')
            self.assertEqual((record['problems'], record['mask_kept'], record['mips_kept'], record['texels_changed_side']),
                             ([], 0.5, [0.5], 0))
            # a block that changes side near the cutoff is block compression, one far from it is another mask
            for block, code, changed, lost in ((3, 80, 16, 0), (1, 255, 16, 0), (0, 255, 16, 16)):
                other = [list(row) for row in codes]
                other[0][block] = code
                (folder / 'Body_albedo.uztexture').write_bytes(bc7_uztexture(other))
                record = stage.mask_checks(folder, 'Body', folder / 'opacity.png')
                self.assertEqual((record['texels_changed_side'], record['texels_changed_beyond_tolerance'],
                                  len(record['problems'])), (changed, lost, 1 if lost else 0), block)
            Image.fromarray(mask[:4]).save(folder / 'opacity.png')
            self.assertIn('px, the Opacity map', stage.mask_checks(folder, 'Body', folder / 'opacity.png')['problems'][0])


if __name__ == '__main__':
    unittest.main()
