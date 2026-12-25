import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import occurrences  # noqa: E402


class OccurrenceCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.creature = self.root / 'Creatures/Humanoids/Test'
        (self.creature / 'Docs').mkdir(parents=True)
        (self.creature / 'Temp').mkdir()
        (self.creature / 'Project').mkdir()
        self.patch = patch.object(occurrences, 'ROOT', self.root)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def run_cli(self, *argv):
        out = io.StringIO()
        with redirect_stdout(out):
            occurrences.main(list(argv))
        return out.getvalue().strip()

    def test_current_follows_the_newest_candidate_then_the_resolution(self):
        c = 'Creatures/Humanoids/Test'
        oid = self.run_cli('open', c, '--piece', '04-Hands', '--title', 'hand fix', '--owner-quote', 'essa mao')
        self.assertEqual(oid, 'OCC-0001')
        self.assertIn('OPEN without a candidate', self.run_cli('current', c, '--piece', '04-Hands'))
        wip = self.creature / 'Temp/hands-v2.blend'
        wip.write_text('v2')
        self.run_cli('wip', c, '--id', oid, '--path', str(wip), '--note', 'second try')
        current = self.run_cli('current', c, '--piece', '04-Hands')
        self.assertIn('IN PROGRESS OCC-0001', current)
        self.assertIn('Temp/hands-v2.blend  [ok]', current)
        wip.write_text('edited after registering')
        self.assertIn('CHANGED since registered', self.run_cli('current', c, '--piece', '04-Hands'))
        with self.assertRaises(SystemExit):           # a resolution is never a Temp file
            self.run_cli('resolve', c, '--id', oid, '--result', str(wip), '--note', 'done')
        final = self.creature / 'Project/hands.blend'
        final.write_text('final')
        self.assertIn('RESOLVED OCC-0001', self.run_cli('resolve', c, '--id', oid, '--result', str(final), '--note', 'fit a6'))
        current = self.run_cli('current', c, '--piece', '04-Hands')
        self.assertIn('last resolution OCC-0001', current)
        self.assertIn('Project/hands.blend  [ok]', current)
        self.assertEqual(self.run_cli('show', c), 'no open occurrences')
        self.assertIn('OCC-0001 [resolved]', self.run_cli('show', c, '--all'))
        with self.assertRaises(SystemExit):           # a resolved occurrence takes no new candidate
            self.run_cli('wip', c, '--id', oid, '--path', str(final), '--note', 'late')

    def test_hook_lists_open_items_and_stays_silent_without_them(self):
        with patch('sys.stdin', io.StringIO('{"hook_event_name": "UserPromptSubmit"}')):
            self.assertEqual(self.run_cli('hook'), '')
        self.run_cli('open', 'Creatures/Humanoids/Test', '--piece', '12-Chest', '--title', 'sleeves to MH wrists')
        with patch('sys.stdin', io.StringIO('{"hook_event_name": "UserPromptSubmit"}')):
            data = json.loads(self.run_cli('hook'))
        text = data['hookSpecificOutput']['additionalContext']
        self.assertEqual(data['hookSpecificOutput']['hookEventName'], 'UserPromptSubmit')
        self.assertIn('OCC-0001 [open] 12-Chest: sleeves to MH wrists', text)


if __name__ == '__main__':
    unittest.main()
