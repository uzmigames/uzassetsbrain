import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from Pipeline.generation import part_high_stage as stage


class SourcePlanTests(unittest.TestCase):
    def test_single_view_uses_single_image_endpoint(self):
        image = stage.ROOT / 'front.png'
        cmd = stage.command({}, [image], 'part')
        self.assertIn('image', cmd)
        self.assertNotIn('images', cmd)

    def test_multi_view_keeps_order_and_has_no_mirror_inference(self):
        images = [stage.ROOT / 'front.png', stage.ROOT / 'back.png']
        self.assertEqual(stage.command({}, images, 'part')['images'], ['front.png', 'back.png'])

    def test_bad_or_duplicated_views_fail_before_any_generation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image = root / 'image.png'
            image.write_bytes(b'png')
            plan = root / 'plan.json'
            plan.write_text(json.dumps({'pieces': {'p': {'method': 'meshy', 'images': ['image.png', 'image.png'],
                                                        'views': ['front', 'front']}}}))
            with patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p: root / p):
                with self.assertRaisesRegex(ValueError, 'distinct view'):
                    stage.load_plan(plan, 'p')

    def test_repair_record_changes_the_inputs_of_repair_attempts_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('front.png', 'back.png', 'side.png'):
                (root / name).write_bytes(b'png')
            plan = root / 'plan.json'
            plan.write_text(json.dumps({'pieces': {'p': {'method': 'meshy', 'images': ['front.png', 'back.png', 'side.png'],
                                                        'views': ['front', 'back', 'side']}}}))
            (root / 'repairs').mkdir()
            repair = {'failed_check': 'one hand instead of the pair', 'change': 'drop the side view',
                      'entry': {'method': 'meshy', 'images': ['front.png', 'back.png'], 'views': ['front', 'back']}}
            (root / 'repairs/p-a2.json').write_text(json.dumps(repair))
            with patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p: root / p):
                self.assertIsNone(stage.repair_input(plan, 'p', 1))
                self.assertIsNone(stage.repair_input(plan, 'p', 3))
                item, images, record = stage.repair_input(plan, 'p', 2)
                self.assertEqual(item['views'], ['front', 'back'])
                self.assertEqual(record['change'], 'drop the side view')
                (root / 'repairs/p-a2.json').write_text(json.dumps(dict(repair, failed_check='')))
                with self.assertRaisesRegex(ValueError, 'failed_check'):
                    stage.repair_input(plan, 'p', 2)

    def test_repair_replaces_an_invalid_registered_entry(self):
        # dummy 01-Eyes: the registered entry had an unsupported method; the repair of attempt 2 must be read
        # before the registered entry is validated, or every attempt fails on the same entry
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'eyes.png').write_bytes(b'png')
            plan = root / 'plan.json'
            plan.write_text(json.dumps({'pieces': {'e': {'method': 'modelled', 'images': [], 'views': []}}}))
            (root / 'repairs').mkdir()
            repair = {'failed_check': 'unsupported method', 'change': 'donor eyes',
                      'entry': {'method': 'donor', 'kind': 'eyes', 'images': ['eyes.png'], 'views': ['front']}}
            (root / 'repairs/e-a2.json').write_text(json.dumps(repair))
            with patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p: root / p):
                with self.assertRaisesRegex(ValueError, 'Unsupported source method'):
                    stage.source_input(plan, 'e', 1)
                item, images, record, supplement = stage.source_input(plan, 'e', 2)
                self.assertEqual(item['method'], 'donor')
                self.assertEqual(record['change'], 'donor eyes')
                self.assertIsNone(supplement)

    def test_owner_extension_piece_takes_registered_views_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            creature = Path(tmp)
            parts = creature / 'Concept/Parts'
            (parts / 'source-inputs').mkdir(parents=True)
            for name in ('Front.png', 'Left.png', 'Other.png'):
                (parts / name).write_bytes(b'png')
            plan = parts / 'parts-plan-v1.json'
            plan.write_text(json.dumps({'pieces': {}}))
            (creature / 'Concept/ref.json').write_text(json.dumps({'pieces': {'15-Pins': {
                'image': 'Concept/Parts/Front.png', 'views': {'left': 'Concept/Parts/Left.png'}}}}))
            production = type('Production', (), {
                'creature': creature, 'refs': {'parts_plan': 'Concept/Parts/parts-plan-v1.json'},
                'pieces': [{'id': '15-Pins', 'kind': 'hard_part'}],
                'events': [{'action': 'references', 'data': {'passed': True, 'manifest': 'Concept/ref.json'}},
                           {'action': 'decision', 'data': {'equipment_extension': {'added_ids': ['15-Pins']}}}]})()
            entry = {'method': 'meshy', 'images': ['Front.png', 'Left.png'], 'views': ['front', 'side']}
            inputs = parts / 'source-inputs/15-Pins.json'
            inputs.write_text(json.dumps({'piece': '15-Pins', 'entry': entry}))
            with patch.object(stage.meshy_session, 'workspace_path', side_effect=lambda p: parts / p):
                item, images, record = stage.supplemental_input(plan, '15-Pins', production)
                self.assertEqual(item['views'], ['front', 'side'])
                self.assertIn('extension', record['scope'])
                inputs.write_text(json.dumps({'piece': '15-Pins', 'entry': dict(entry, images=['Front.png', 'Other.png'])}))
                with self.assertRaisesRegex(ValueError, 'registered views'):
                    stage.supplemental_input(plan, '15-Pins', production)
                production.events = production.events[:1]                # not an extension piece: old rules apply
                with self.assertRaises(ValueError):
                    stage.supplemental_input(plan, '15-Pins', production)

    def test_task_name_is_the_creature_and_the_piece(self):
        production = type('Production', (), {'creature': Path('E:/x/Creatures/Undead/Walker')})()
        self.assertEqual(stage.task_name(production, '11-Robe'), 'Walker-11-Robe')

    def test_task_name_sanitizes_creature_spaces_for_meshy(self):
        production = type('Production', (), {'creature': Path('E:/x/Creatures/Undead/Saddled Quadruped')})()
        name = stage.task_name(production, '01-Saddle')
        self.assertEqual(name, 'Saddled-Quadruped-01-Saddle')
        self.assertEqual(stage.meshy_session.valid_name(name), name)

    def test_task_name_preserves_existing_safe_names(self):
        for creature in ('Walker', 'Robed-Skeleton', 'Creature_v2'):
            production = type('Production', (), {'creature': Path(creature)})()
            name = stage.task_name(production, '01-Part_v2')
            self.assertEqual(name, f'{creature}-01-Part_v2')
            self.assertEqual(stage.meshy_session.valid_name(name), name)

    def test_generate_submits_once_then_finishes_in_one_run(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            out = root / 'a1'
            (out / 'high').mkdir(parents=True)
            (out / 'high/import-report.json').write_text(json.dumps({'blend': 'part.blend', 'renders': {}}))
            production = type('Production', (), {'creature': root / 'Walker'})()
            state = {'deadline': (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat(), 'attempt': 1}
            submitted = []

            class Session:
                def __init__(self, key, output_dir, journal):
                    self.state = {'tasks': {}}

                def submit(self, cmd):
                    if cmd['name'] in self.state['tasks']:
                        return
                    submitted.append(cmd['name'])
                    self.state['tasks'][cmd['name']] = {'id': 't1', 'status': 'SUCCEEDED'}

                def download(self, cmd):
                    glb = out / 'meshy' / cmd['name'] / 'model.glb'
                    glb.parent.mkdir(parents=True, exist_ok=True)
                    glb.write_bytes(b'glb')

            item = {'method': 'meshy', 'views': ['front'], 'height_m': 1.0}
            image = stage.ROOT / 'Pipeline/generation/part_high_stage.py'
            with patch.object(stage, 'authorize', return_value=(production, state)), \
                    patch.object(stage, 'load_plan', return_value=(item, [image])), \
                    patch.object(stage.meshy_session, 'MeshySession', Session), \
                    patch.object(stage.meshy_session, 'read_dotenv_key', return_value='key'), \
                    patch.object(stage.meshy_run, 'wait_for', side_effect=lambda s, name, *a: s.state['tasks'][name]):
                code = stage.main(['--out', str(out), '--piece', str(root / 'Project/11-Robe'),
                                   '--manifest', 'plan.json', '--generate'])
            self.assertEqual(code, 0)
            self.assertEqual(submitted, ['Walker-11-Robe'])
            report = json.loads((out / 'high/report.json').read_text())
            self.assertEqual((report['status'], report['meshy']['id']), ('pass', 't1'))


if __name__ == '__main__':
    unittest.main()
