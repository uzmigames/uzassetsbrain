"""Reference prerequisite regressions; fake local panel only, no generation jobs."""
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import test_run as fixture
from test_run import image, run
import reference_gate


class ReferenceTests(unittest.TestCase):
    setUp = fixture.RunCase.setUp
    tearDown = fixture.RunCase.tearDown
    write_recipe = fixture.RunCase.write_recipe
    prod = fixture.RunCase.prod

    def register(self):
        fixture.RunCase.init(self)

    def test_owner_authorization_records_readiness_not_panel_approval(self):
        self.register()
        p = self.prod()
        with patch.object(p, 'panel', side_effect=AssertionError('owner authorization must not run panel')):
            result = p.references('Concept/reference-package.json', fixture.OWNER[0])
        self.assertIn('AUTHORIZED BY OWNER', result)
        data = self.prod().events[-1]['data']
        self.assertEqual(data['by'], 'owner')
        self.assertEqual(data['quote'], fixture.OWNER[0])
        self.assertEqual(data['scope'], 'modeling_readiness_only')
        self.assertFalse(data['artistic_approval'])
        self.assertEqual(data['verdicts'], {})
        self.assertTrue(self.prod().reference_status()['ready'])
        image(self.creature / 'Concept/anatomy-back.png', (1, 2, 3))
        self.assertFalse(self.prod().reference_status()['ready'])

    def test_owner_authorization_rejects_unverified_quote(self):
        self.register()
        p = self.prod()
        count = len(p.events)
        with self.assertRaisesRegex(run.Blocked, 'quote not found'):
            p.references('Concept/reference-package.json', 'invented owner approval')
        self.assertEqual(len(self.prod().events), count)

    def test_owner_authorization_still_requires_complete_package(self):
        self.register()
        path = self.creature / 'Concept/reference-package.json'
        data = json.loads(path.read_text())
        del data['anatomy']['back']
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            self.prod().references('Concept/reference-package.json', fixture.OWNER[0])
        self.assertFalse(self.prod().reference_status()['ready'])

    def test_codex_owner_events_require_interactive_project_session(self):
        folder = self.dir / 'codex'
        folder.mkdir()
        quote = 'approved reference, start modeling'
        meta = {'type': 'session_meta', 'payload': {'cwd': str(self.dir), 'source': 'vscode'}}
        user = {'type': 'event_msg', 'payload': {'type': 'user_message', 'message': quote}}
        assistant = {'type': 'event_msg', 'payload': {'type': 'agent_message', 'message': 'assistant echo'}}
        system = {'type': 'response_item', 'payload': {'role': 'system', 'content': quote}}
        response = {'type': 'response_item', 'payload': {'role': 'user', 'content': 'not an owner event'}}
        path = folder / 'session.jsonl'
        def write(entries):
            path.write_text('\n'.join(json.dumps(e) for e in entries))
        write([meta, assistant, system, response, user])
        self.assertEqual(list(run.codex_owner_messages(folder, self.dir)), [quote])
        self.assertEqual(list(run.codex_owner_messages(folder, self.dir / 'another-project')), [])
        for source in ('exec', {'subagent': {'thread_spawn': {}}}):
            write([{'type': 'session_meta', 'payload': {'cwd': str(self.dir), 'source': source}}, meta, user])
            self.assertEqual(list(run.codex_owner_messages(folder, self.dir)), [])

    def test_transcript_test_override_does_not_read_codex_account(self):
        with patch.object(run, 'codex_owner_messages', side_effect=AssertionError('test override must isolate history')):
            self.assertTrue(run.owner_said(fixture.OWNER[0]))

    def test_fenced_reference_verdict_is_read_as_json(self):
        verdict = '{"pass": true, "differences": []}'
        self.assertEqual(json.loads(run.strip_fence('```json\n' + verdict + '\n```\n')), {'pass': True, 'differences': []})
        self.assertEqual(run.strip_fence(' ' + verdict + '\n'), verdict)
        with self.assertRaises(json.JSONDecodeError):
            json.loads(run.strip_fence('Verdict:\n```json\n' + verdict + '\n```'))

    def test_reference_pass_without_item_evidence_is_refused(self):
        self.register()
        with patch.dict(os.environ, REFERENCE_RAW_VERDICT='1', REVIEW_VERDICT='{"pass":true,"differences":[]}'):
            result = self.prod().references('Concept/reference-package.json')
        self.assertIn('REFERENCES FAILED', result)
        self.assertIn('missing per-item', result)
        self.assertFalse(self.prod().reference_status()['ready'])

    def test_reference_rechecks_evidence_after_panel_return(self):
        self.register()
        p = self.prod()
        votes = {who: {'pass': True, 'differences': []} for who in self.recipe['reviewers_default']}
        with patch.object(p, 'panel', return_value=(True, votes, [], self.creature / 'Project/Panel/test')):
            self.assertIn('REFERENCES FAILED', p.references('Concept/reference-package.json'))

    def test_recipe_reference_reviewers_and_checklist_drive_the_review(self):
        self.recipe['reference_reviewers'] = self.recipe['reviewers_default'][:1]
        self.recipe['reference_checklist'] = 'ROUTE C REFERENCE CHECKLIST'
        self.write_recipe()
        self.register()
        p = self.prod()
        calls = []

        def fake(piece, stage, question, images, label, **kw):
            calls.append((question, kw.get('reviewers')))
            return False, {}, ['stop'], self.creature / 'Project/Panel/test'
        with patch.object(p, 'panel', side_effect=fake):
            result = p.references('Concept/reference-package.json')
        self.assertIn('REFERENCES FAILED', result)
        self.assertTrue(calls)
        for question, reviewers in calls:
            self.assertTrue(question.startswith('ROUTE C REFERENCE CHECKLIST'))
            self.assertNotIn(reference_gate.CHECKLIST, question)
            self.assertEqual(reviewers, self.recipe['reviewers_default'][:1])
        self.assertIn(f'{self.recipe["reviewers_default"][0]}: no passing reference verdict', result)
        self.assertNotIn(f'{self.recipe["reviewers_default"][1]}: no passing', result)

    def test_reference_evidence_exact_batch_pairs_and_observations(self):
        labels = ['canonical', 'details:hand_front', 'piece:Robe']
        records = [dict(r, observation='Visible finger separation or garment boundary matches declared construction')
                   for r in reference_gate.evidence_requirements(labels)]
        self.assertEqual(reference_gate.validate_evidence({'checked': records}, labels), [])
        variants = [records[:-1], records + [records[0]],
                    [dict(records[0], observation='   ')] + records[1:],
                    [dict(records[0], observation='All checks pass')] + records[1:],
                    [dict(records[0], check='wrong')] + records[1:],
                    [dict(records[0], label='anatomy:back')] + records[1:],
                    [dict(records[0], observation=None)] + records[1:]]
        for record_set in variants:
            with self.subTest(records=record_set):
                self.assertTrue(reference_gate.validate_evidence({'checked': record_set}, labels))
        # Evidence for another batch cannot fill the current batch's missing view.
        self.assertTrue(reference_gate.validate_evidence({'checked': records}, ['canonical', 'anatomy:back']))

    def initialize_without_references(self):
        run.init(str(self.creature), 'humanoid', ['00-Body:body:G_Body', 'Eyes:separate_part:G_Eyes'],
                 ['canonical=Concept/front.png'])

    def visible_package(self):
        self.register()
        path = self.creature / 'Concept/reference-package.json'
        data = json.loads(path.read_text())
        image(self.creature / 'Concept/robe.png', (3, 101, 205))
        data['pieces']['Robe'] = {'image': 'Concept/robe.png', 'placement': 'covers clothed regions', 'side': 'both'}
        data['details']['face'] = data['anatomy']['front']
        data['details']['face_profile'] = data['anatomy']['side']
        path.write_text(json.dumps(data))
        contract_path = self.creature / data['contract']
        contract = json.loads(contract_path.read_text())
        contract['anatomy_scope'] = {'mode': 'visible_regions', 'visible_regions': ['head_neck', 'hands'],
                                    'covered_regions': {name: ['Robe'] for name in ('torso', 'arms', 'pelvis', 'legs', 'feet')}}
        contract_path.write_text(json.dumps(contract))
        pieces = self.prod().pieces + [{'id': 'Robe', 'kind': 'garment'}]
        return path, data, contract_path, contract, pieces

    def test_visible_regions_allows_exact_head_face_aliases(self):
        path, data, contract_path, contract, pieces = self.visible_package()
        result = reference_gate.validate(self.creature, str(path), self.creature / 'Concept/front.png', pieces)
        self.assertEqual(result['contract']['anatomy_scope']['mode'], 'visible_regions')
        self.assertIn('details:face_profile', result['labels'])
        contract['anatomy_scope'] = {'mode': 'full_body'}
        contract_path.write_text(json.dumps(contract))
        with self.assertRaisesRegex(ValueError, 'duplicate image content'):
            reference_gate.validate(self.creature, str(path), self.creature / 'Concept/front.png', pieces)

    def test_whole_character_anatomy_repeats_the_same_named_equipped_view_only(self):
        self.register()
        path = self.creature / 'Concept/reference-package.json'
        data = json.loads(path.read_text())
        data['equipped'] = dict(data['anatomy'])
        path.write_text(json.dumps(data))
        canonical, pieces = self.creature / 'Concept/front.png', self.prod().pieces
        with self.assertRaisesRegex(ValueError, 'duplicate image content'):
            reference_gate.validate(self.creature, str(path), canonical, pieces)
        result = reference_gate.validate(self.creature, str(path), canonical, pieces, whole_character=True)
        self.assertIn('anatomy:side', result['labels'])
        data['equipped'] = {'front': data['anatomy']['back'], 'back': data['anatomy']['front'],
                            'side': data['anatomy']['side']}
        path.write_text(json.dumps(data))
        with self.assertRaisesRegex(ValueError, 'duplicate image content'):
            reference_gate.validate(self.creature, str(path), canonical, pieces, whole_character=True)

    def test_visible_regions_cannot_omit_coverage_or_reference_unknown_parts(self):
        path, data, contract_path, contract, pieces = self.visible_package()
        original = json.dumps(contract)
        for variant in ('missing_region', 'empty', 'unknown', 'hard_part', 'missing_hands', 'duplicate_garment'):
            with self.subTest(variant=variant):
                contract = json.loads(original)
                scope = contract['anatomy_scope']
                actual_pieces = pieces
                if variant == 'missing_region':
                    del scope['covered_regions']['feet']
                elif variant == 'empty':
                    scope['covered_regions']['feet'] = []
                elif variant == 'unknown':
                    scope['covered_regions']['feet'] = ['Unknown']
                elif variant == 'hard_part':
                    actual_pieces = [dict(p, kind='hard_part') if p['id'] == 'Robe' else p for p in pieces]
                elif variant == 'missing_hands':
                    scope['visible_regions'] = ['head_neck']
                else:
                    scope['covered_regions']['feet'] = ['Robe', 'Robe']
                contract_path.write_text(json.dumps(contract))
                with self.assertRaises(ValueError):
                    reference_gate.validate(self.creature, str(path), self.creature / 'Concept/front.png', actual_pieces)

    def test_visible_regions_does_not_allow_duplicate_hands_or_copied_head_alias(self):
        path, data, contract_path, contract, pieces = self.visible_package()
        original = json.dumps(data)
        for variant in ('hands', 'copied_face'):
            with self.subTest(variant=variant):
                data = json.loads(original)
                if variant == 'hands':
                    data['details']['hand_back'] = data['details']['hand_front']
                else:
                    copied = self.creature / 'Concept/copied-face.png'
                    copied.write_bytes((self.creature / data['anatomy']['front']).read_bytes())
                    data['details']['face'] = 'Concept/copied-face.png'
                path.write_text(json.dumps(data))
                with self.assertRaisesRegex(ValueError, 'duplicate image content'):
                    reference_gate.validate(self.creature, str(path), self.creature / 'Concept/front.png', pieces)

    def test_visible_hands_can_include_explicit_distal_forearm_coverage(self):
        path, data, contract_path, contract, pieces = self.visible_package()
        scope = contract['anatomy_scope']
        scope['hand_extent'] = {'includes': 'exposed_distal_forearms', 'ends_at': 'sleeve_cuffs',
                                'concealed_overlap': 'Continue under both cuffs; verify supported poses.'}
        scope['arm_coverage_exception'] = {'exposed_region': 'distal_forearms', 'included_in': 'hands',
                                           'cuff_garments': ['Robe']}
        contract_path.write_text(json.dumps(contract))
        result = reference_gate.validate(self.creature, str(path), self.creature / 'Concept/front.png', pieces)
        self.assertEqual(result['contract']['anatomy_scope'], scope)

    def test_distal_forearm_extension_rejects_inconsistent_or_missing_declarations(self):
        path, data, contract_path, contract, pieces = self.visible_package()
        scope = contract['anatomy_scope']
        scope['hand_extent'] = {'includes': 'exposed_distal_forearms', 'ends_at': 'sleeve_cuffs',
                                'concealed_overlap': 'Hidden continuation beneath cuffs.'}
        scope['arm_coverage_exception'] = {'exposed_region': 'distal_forearms', 'included_in': 'hands',
                                           'cuff_garments': ['Robe']}
        original = json.dumps(contract)
        changes = [
            lambda s: s.pop('hand_extent'),
            lambda s: s.pop('arm_coverage_exception'),
            lambda s: s.update(hand_extent=None),
            lambda s: s.update(arm_coverage_exception=None),
            lambda s: s['hand_extent'].update(includes='full_arms'),
            lambda s: s['hand_extent'].update(ends_at='elbows'),
            lambda s: s['hand_extent'].update(concealed_overlap='  '),
            lambda s: s['hand_extent'].update(concealed_overlap=1),
            lambda s: s['arm_coverage_exception'].update(exposed_region='upper_arms'),
            lambda s: s['arm_coverage_exception'].update(included_in='head_neck'),
            lambda s: s['arm_coverage_exception'].update(cuff_garments=[]),
            lambda s: s['arm_coverage_exception'].update(cuff_garments=['Unknown']),
            lambda s: s['arm_coverage_exception'].update(cuff_garments=['Eyes']),
            lambda s: s['arm_coverage_exception'].update(cuff_garments=['Robe', 'Robe']),
            lambda s: s['arm_coverage_exception'].update(cuff_garments='Robe'),
            lambda s: s['arm_coverage_exception'].update(cuff_garments=[{}]),
        ]
        for index, change in enumerate(changes):
            with self.subTest(index=index):
                candidate = json.loads(original)
                change(candidate['anatomy_scope'])
                contract_path.write_text(json.dumps(candidate))
                with self.assertRaises(ValueError):
                    reference_gate.validate(self.creature, str(path), self.creature / 'Concept/front.png', pieces)

    def test_cuff_attachment_must_be_in_arm_coverage_even_if_garment_exists(self):
        path, data, contract_path, contract, pieces = self.visible_package()
        image(self.creature / 'Concept/other.png', (5, 103, 207))
        data['pieces']['Other'] = {'image': 'Concept/other.png', 'placement': 'covers torso', 'side': 'both'}
        path.write_text(json.dumps(data))
        pieces.append({'id': 'Other', 'kind': 'garment'})
        scope = contract['anatomy_scope']
        scope['hand_extent'] = {'includes': 'exposed_distal_forearms', 'ends_at': 'sleeve_cuffs',
                                'concealed_overlap': 'Under cuffs.'}
        scope['arm_coverage_exception'] = {'exposed_region': 'distal_forearms', 'included_in': 'hands',
                                           'cuff_garments': ['Other']}
        contract_path.write_text(json.dumps(contract))
        with self.assertRaisesRegex(ValueError, 'arm-covering garments'):
            reference_gate.validate(self.creature, str(path), self.creature / 'Concept/front.png', pieces)

    def test_existing_log_without_registration_blocks_every_advance(self):
        self.initialize_without_references()
        p = self.prod()
        count = len(p.events)
        calls = [p.open_next, p.submit, p.review, p.accept, p.verify,
                 lambda: p.decide(panel=True, attempts=1),
                 lambda: p.can('00-Body', 'high'), lambda: p.reserve_codex('00-Body', 'high')]
        for call in calls:
            with self.subTest(call=call), self.assertRaises(run.Blocked):
                call()
        self.assertEqual(len(p.events), count)
        self.assertEqual(p.state('00-Body', 'high')['attempts_used'], 0)
        self.assertFalse(p.reference_status()['ready'])
        self.assertIn('references prerequisite', p.status())
        self.assertEqual(len(p.events), count)

    def test_registration_and_images_are_bound(self):
        self.register()
        p = self.prod()
        self.assertTrue(p.reference_status()['ready'])
        event = [e for e in p.events if e['action'] == 'references'][-1]
        self.assertTrue(event['data']['passed'])
        proxies = event['data']['review_proxies']
        self.assertTrue(proxies['mapping'])
        for item in proxies['mapping']:
            self.assertEqual(reference_gate.sha(item['source']), item['source_sha256'])
            self.assertEqual(reference_gate.sha(item['proxy']), item['proxy_sha256'])
        for batch in proxies['batches']:
            self.assertLessEqual(batch['base64_bytes'] + proxies['text_and_envelope_budget_bytes'], 4_000_000)
        anatomy_batches = [batch for batch in proxies['batches'] if 'anatomy:front' in batch['labels']]
        self.assertEqual(len(anatomy_batches), 1)
        self.assertTrue({'anatomy:front', 'anatomy:back', 'anatomy:side'} <= set(anatomy_batches[0]['labels']))
        self.assertEqual(set(event['data']['verdicts']), set(self.recipe['reviewers_default']))
        image(self.creature / 'Concept/anatomy-back.png', (251, 1, 1))
        self.assertFalse(p.reference_status()['ready'])
        with self.assertRaises(run.Blocked):
            p.open_next()
        self.assertEqual(p.state('00-Body', 'high')['attempts_used'], 0)

    def test_proxies_batch_without_mutating_originals_or_shrinking_detail(self):
        folder = self.creature / 'Concept'
        images = []
        for index in range(8):
            path = folder / f'noise-{index}.png'
            Image.effect_noise((512, 512), 80).convert('RGB').save(path)
            images.append(path)
        hashes = {str(path.relative_to(self.creature)): reference_gate.sha(path) for path in images}
        package = {'creature': str(self.creature), 'images': list(map(str, images)),
                   'labels': ['canonical'] + [f'details:hand-{i}' for i in range(7)], 'hashes': hashes}
        record = reference_gate.review_proxies(package, self.dir / 'proxies', raw_budget=400_000)
        self.assertGreater(len(record['batches']), 1)
        for item in record['mapping']:
            self.assertEqual(item['source_sha256'], reference_gate.sha(item['source']))
            with Image.open(item['proxy']) as proxy:
                self.assertEqual(proxy.size, (512, 554))
        for batch in record['batches']:
            self.assertLessEqual(batch['raw_bytes'], 400_000)
            self.assertEqual(batch['labels'][0], 'canonical')
        self.assertEqual(hashes, {str(path.relative_to(self.creature)): reference_gate.sha(path) for path in images})

    def test_checkpoint_reference_race_cannot_record_acceptance(self):
        self.register()
        p = self.prod()
        before = len([e for e in p.events if e['action'] == 'accept'])
        state = {'status': 'awaiting_owner', 'artifacts': {}}
        def tamper(*args):
            image(self.creature / 'Concept/details-face.png', (8, 6, 4))
            return True, {}, [], self.creature / 'Project/Panel/test'
        with patch.object(p, 'current', return_value=('00-Body', 'paint', state)), \
             patch.object(p, 'panel', side_effect=tamper), self.assertRaises(run.Blocked):
            p.accept(panel=True)
        self.assertEqual(len([e for e in p.events if e['action'] == 'accept']), before)

    def test_failed_panel_revokes_previous_readiness(self):
        self.register()
        with patch.dict(os.environ, REVIEW_VERDICT='{"pass": false, "differences": ["hand anatomy unclear"]}'):
            self.assertIn('REFERENCES FAILED', self.prod().references('Concept/reference-package.json'))
        self.assertFalse(self.prod().reference_status()['ready'])

    def test_additional_face_and_equipment_views_are_reviewed_and_hashed(self):
        self.register()
        p = self.prod()
        path = self.creature / 'Concept/reference-package.json'
        package = json.loads(path.read_text())
        image(self.creature / 'Concept/face-profile.png', (41, 42, 43))
        image(self.creature / 'Concept/hood-front.png', (51, 52, 53))
        image(self.creature / 'Concept/hood-back.png', (61, 62, 63))
        package['details']['face_profile'] = 'Concept/face-profile.png'
        package['pieces']['Hood'] = {'image': 'Concept/hood-front.png', 'views': {'back': 'Concept/hood-back.png'},
                                     'side': 'bilateral', 'placement': 'head'}
        path.write_text(json.dumps(package))
        checked = reference_gate.validate(self.creature, path, self.creature / 'Concept/front.png',
                                          p.pieces + [{'id': 'Hood', 'kind': 'garment'}])
        self.assertIn('details:face_profile', checked['labels'])
        self.assertIn('piece:Hood:back', checked['labels'])
        self.assertIn(str(Path('Concept/hood-back.png')), checked['hashes'])

    def test_canonical_change_rejected_even_on_reregistration(self):
        self.register()
        image(self.creature / 'Concept/front.png', (1, 2, 3))
        p = self.prod()
        self.assertIn('initialized reference changed', p.reference_status()['reason'])
        with self.assertRaises(run.Blocked):
            p.references('Concept/reference-package.json')

    def test_references_changed_during_panel_cannot_pass(self):
        self.register()
        p = self.prod()
        def changed(*args, **kwargs):
            image(self.creature / 'Concept/details-face.png', (7, 8, 9))
            return True, {}, [], self.creature / 'Project/Panel/test'
        with patch.object(p, 'panel', side_effect=changed):
            self.assertIn('REFERENCES FAILED', p.references('Concept/reference-package.json'))
        self.assertFalse(p.reference_status()['ready'])

    def test_first_registration_invalidates_premature_stage_without_refund(self):
        self.register()
        p = self.prod()
        p.open_next()
        events = [e for e in p.events if e['action'] != 'references']
        previous = None
        for index, event in enumerate(events):
            event.update(seq=index, prev=previous)
            event['hash'] = run.event_hash(event)
            previous = event['hash']
        p.path.write_text(json.dumps({'schema': 'production-v1', 'events': events}))
        p = self.prod()
        attempts = p.state('00-Body', 'high')['attempts_used']
        started = p.state('00-Body', 'high')['started']
        p.references('Concept/reference-package.json')
        self.assertNotEqual(p.state('00-Body', 'high')['status'], 'done')
        self.assertEqual(p.state('00-Body', 'high')['attempts_used'], attempts)
        self.assertEqual(p.state('00-Body', 'high')['started'], started)

    def test_manifest_rejects_duplicate_pixels_invalid_images_missing_details_and_escape(self):
        self.register()
        path = self.creature / 'Concept/reference-package.json'
        original = json.loads(path.read_text())
        for variant in ('duplicate', 'invalid_image', 'details', 'escape', 'contract'):
            with self.subTest(variant=variant):
                data = json.loads(json.dumps(original))
                if variant == 'duplicate':
                    data['anatomy']['back'] = data['anatomy']['front']
                elif variant == 'invalid_image':
                    bad = self.creature / 'Concept/bad.png'
                    bad.write_text('not image data')
                    data['anatomy']['back'] = 'Concept/bad.png'
                elif variant == 'details':
                    del data['details']['hand_back']
                elif variant == 'escape':
                    outside = self.dir / 'outside.png'
                    image(outside)
                    data['anatomy']['back'] = str(outside)
                else:
                    (self.creature / 'Concept/bad-contract.json').write_text('{"height_m":NaN,"construction":"test"}')
                    data['contract'] = 'Concept/bad-contract.json'
                path.write_text(json.dumps(data))
                with self.assertRaises((ValueError, OSError)):
                    reference_gate.validate(self.creature, 'Concept/reference-package.json',
                                            self.creature / 'Concept/front.png', self.prod().pieces)

    def test_recipe_details_replace_the_humanoid_set(self):
        self.register()
        path = self.creature / 'Concept/reference-package.json'
        data = json.loads(path.read_text())
        data['details'] = {'skull': data['details'].pop('face'), 'hooves': data['details'].pop('hand_front'),
                           'hooves_back': data['details'].pop('hand_back')}
        path.write_text(json.dumps(data))
        with self.assertRaises(ValueError):
            reference_gate.validate(self.creature, 'Concept/reference-package.json',
                                    self.creature / 'Concept/front.png', self.prod().pieces)
        checked = reference_gate.validate(self.creature, 'Concept/reference-package.json', self.creature / 'Concept/front.png',
                                          self.prod().pieces, required_details=('skull', 'hooves', 'hooves_back'))
        self.assertIn('details:skull', checked['labels'])


if __name__ == '__main__':
    unittest.main()
