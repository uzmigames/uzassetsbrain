import copy
import json
import tempfile
import unittest
from unittest.mock import patch

from Pipeline.production.tests import test_run as fixtures
from Pipeline.production.equipment_scope import extend

run = fixtures.run


class EquipmentScopeTests(unittest.TestCase):
    write_recipe = fixtures.RunCase.write_recipe
    init = fixtures.RunCase.init
    prod = fixtures.RunCase.prod

    def setUp(self):
        scratch = run.ROOT / '_tmp'
        scratch.mkdir(exist_ok=True)
        original = tempfile.TemporaryDirectory
        with patch.object(tempfile, 'TemporaryDirectory', side_effect=lambda: original(dir=scratch)):
            fixtures.RunCase.setUp(self)
        self.recipe['required_pieces'] = {}
        self.write_recipe()
        self.init(pieces=('00-Body:body:G_Body',))
        self.prod().open_next('00-Body')
        self.candidate = copy.deepcopy(self.recipe)
        self.candidate['assembly_kind'] = 'assembly'
        self.candidate['assembled_high_checkpoint'] = {
            'stage': 'assembled_high', 'prerequisites': {'body': 'high', 'hard_part': 'fit'}}
        self.candidate['kinds']['hard_part'] = {'stages': [
            {'id': 'source', 'mode': 'missing', 'time_box_h': 2, 'outputs': {'high': 'high/*.blend'}},
            {'id': 'fit', 'mode': 'missing', 'time_box_h': 2, 'outputs': {'placed': 'fit/*.blend'}},
            {'id': 'low_uv', 'mode': 'missing', 'time_box_h': 1.5, 'outputs': {'low': 'low/*.blend'}}]}
        self.candidate['kinds']['assembly'] = {'stages': [{
            'id': 'assembled_high', 'mode': 'interactive', 'time_box_h': 2,
            'outputs': {'scene': 'assembly.blend', 'board': 'board.png', 'report': 'report.json'},
            'gates': [{'id': 'fit', 'verdict': '{out}/report.json', 'pass': [{'key': 'status', 'equals': 'pass'}]}],
            'review': {'images': ['ref:canonical', 'output:board'], 'checklist': ['Complete fitted high']}}]}
        self.candidate['owner_pre_slice_sources'] = {'hard_part': 'source'}
        self.path = self.recipes / 'equipment.json'
        self.save_candidate()

    def tearDown(self):
        fixtures.RunCase.tearDown(self)

    def save_candidate(self):
        self.path.write_text(json.dumps(self.candidate))

    def extend(self, pieces=None, refs=(), quote=fixtures.OWNER[2]):
        return extend(self.prod(), str(self.path), pieces or ['Saddle:hard_part:Leather,Metal'], refs, quote)

    def package(self):
        original = self.creature / 'Concept/reference-package.json'
        data = json.loads(original.read_text())
        fixtures.image(self.creature / 'Concept/saddle.png', (10, 100, 30))
        data['pieces']['Saddle'] = {'image': 'Concept/saddle.png', 'side': 'paired', 'placement': 'on back'}
        path = self.creature / 'Concept/equipment-package.json'
        path.write_text(json.dumps(data))
        return 'Concept/equipment-package.json'

    def test_extension_is_append_only_and_requires_new_references(self):
        before = copy.deepcopy(self.prod().events)
        state = self.prod().state('00-Body', 'high')
        self.extend()
        p = self.prod()
        self.assertEqual(p.events[:len(before)], before)
        self.assertEqual(p.state('00-Body', 'high'), state)
        self.assertEqual([part['id'] for part in p.pieces], ['00-Body', 'Saddle', 'Assembly'])
        self.assertFalse(p.reference_status()['ready'])
        with self.assertRaises(run.Blocked):
            p.open_next('Saddle')
        self.assertEqual(p.owner_pre_slice_sources(), {'hard_part': 'source'})

    def test_additive_reference_review_preserves_body(self):
        state = self.prod().state('00-Body', 'high')
        self.extend()
        result = self.prod().references(self.package(), fixtures.OWNER[2])
        self.assertIn('AUTHORIZED BY OWNER', result)
        p = self.prod()
        self.assertTrue(p.reference_status()['ready'])
        self.assertEqual(p.state('00-Body', 'high'), state)
        self.assertIn(('Saddle', 'source'), [(piece, stage) for piece, stage, _ in p.available()])
        with self.assertRaises(run.Blocked):
            p.require_assembled('Saddle', 'low_uv')

    def test_added_checkpoint_gates_only_the_equipment(self):
        self.extend()
        self.prod().references(self.package(), fixtures.OWNER[2])
        p = self.prod()
        self.assertTrue(p.events[-2]['data']['equipment_extension']['scoped_checkpoint'])
        self.assertEqual(p.checkpoint_scope(), {'Saddle'})
        lanes = [(piece, stage) for piece, stage, _ in p.available()]
        self.assertIn(('00-Body', 'low_uv'), lanes)
        self.assertIn(('Saddle', 'source'), lanes)
        self.assertNotIn('Assembly', [piece for piece, _ in lanes])
        p.require_assembled('00-Body', 'low_uv')
        with self.assertRaises(run.Blocked):
            p.require_assembled('Saddle', 'low_uv')

    def test_owner_continued_creature_is_support_for_the_equipment_checkpoint(self):
        self.extend()
        self.prod().references(self.package(), fixtures.OWNER[2])
        p = self.prod()
        original = p.state

        def state(piece, stage):
            st = original(piece, stage)
            return dict(st, owner_continued=True) if (piece, stage) == ('00-Body', 'high') else st
        with patch.object(p, 'state', side_effect=state):
            with self.assertRaisesRegex(run.Blocked, 'Saddle/source'):
                p.assembled_inputs()

    def test_changed_body_contract_still_invalidates(self):
        self.extend()
        package = self.package()
        contract = self.creature / 'Concept/contract.json'
        data = json.loads(contract.read_text())
        data['construction'] = 'Changed body shape, not additive equipment'
        contract.write_text(json.dumps(data))
        self.prod().references(package, fixtures.OWNER[2])
        self.assertNotEqual(self.prod().state('00-Body', 'high')['status'], 'done')

    def test_unknown_quote_has_no_effect(self):
        before = self.prod().path.read_bytes()
        with self.assertRaises(run.Blocked):
            self.extend(quote='invented authorization for equipment')
        self.assertEqual(self.prod().path.read_bytes(), before)

    def test_existing_stage_change_rejected(self):
        self.candidate['kinds']['body']['stages'][0]['time_box_h'] = 9
        self.save_candidate()
        with self.assertRaisesRegex(run.Invalid, 'existing kind'):
            self.extend()

    def test_budget_and_attempts_not_reset(self):
        p = self.prod()
        p.append('decision', '00-Body', 'low_uv', by='owner', quote=fixtures.OWNER[1], attempts=1, hours=0)
        before = p.state('00-Body', 'low_uv')
        self.extend()
        self.assertEqual(self.prod().state('00-Body', 'low_uv'), before)
        decision = self.prod().events[-1]['data']
        self.assertEqual((decision['attempts'], decision['hours']), (0, 0))

    def test_missing_equipment_reference_rejected(self):
        self.extend()
        with self.assertRaises(ValueError):
            self.prod().references('Concept/reference-package.json', fixtures.OWNER[2])

    def test_existing_policy_cannot_be_changed(self):
        self.candidate['owner_checkpoint_after'] = 'high'
        self.save_candidate()
        with self.assertRaisesRegex(run.Invalid, 'production policy'):
            self.extend()

    def test_missing_assembly_checkpoint_rejected(self):
        del self.candidate['assembled_high_checkpoint']
        self.save_candidate()
        with self.assertRaisesRegex(run.Invalid, 'checkpoint'):
            self.extend()

    def test_duplicate_piece_and_texture_names_rejected(self):
        for pieces in (['00-Body:hard_part:L'], ['Saddle:hard_part:G_Body'],
                       ['Saddle:hard_part:L,L'], ['Saddle:body:L'], ['../Saddle:hard_part:L']):
            with self.subTest(pieces=pieces), self.assertRaises(run.Invalid):
                self.extend(pieces)

    def test_required_piece_without_exemption_rejected(self):
        self.candidate['required_pieces'] = {'separate_part': ['nails']}
        self.save_candidate()
        with self.assertRaisesRegex(run.Invalid, 'nails'):
            self.extend()

    def test_references_cannot_replace_body_or_escape_concept(self):
        for refs in (['canonical=Concept/front.png'], ['outside=Project/production.json']):
            with self.subTest(refs=refs), self.assertRaises(run.Invalid):
                self.extend(refs=refs)

    def test_cli_loads_registry_and_pins_new_refs(self):
        path = self.creature / 'Concept/saddle-contract.json'
        path.write_text('{"construction":"saddle"}')
        args = ['extend-equipment', str(self.creature), '--recipe', str(self.path),
                '--piece', 'Saddle:hard_part:Leather,Metal', '--ref', 'saddle_contract=Concept/saddle-contract.json',
                '--quote', fixtures.OWNER[2]]
        self.assertEqual(run.main(args), 0)
        self.prod().references(self.package(), fixtures.OWNER[2])
        path.write_text('{"construction":"changed"}')
        self.assertFalse(self.prod().reference_status()['ready'])


class NotApplicableExtensionTests(EquipmentScopeTests):
    """A required piece the init exempted with a reason (--not-applicable) does not block an equipment extension."""

    def setUp(self):
        original = run.init
        with patch.object(run, 'init', lambda c, r, p, refs: original(c, r, p, refs, ['nails=nails are part of the hand source'])):
            EquipmentScopeTests.setUp(self)

    def test_required_piece_without_exemption_rejected(self):
        self.candidate['required_pieces'] = {'separate_part': ['nails']}
        self.save_candidate()
        self.extend()
        self.assertIn('Saddle', [part['id'] for part in self.prod().pieces])


if __name__ == '__main__':
    unittest.main()
