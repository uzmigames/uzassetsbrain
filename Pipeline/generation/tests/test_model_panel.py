"""model_panel: who is asked through the command line, who through the router, and what is written for the runner."""
import json
import os
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import model_panel as mp  # noqa: E402

WORK = mp.ROOT / '_tmp/test-model-panel'


class PanelCase(unittest.TestCase):
    def setUp(self):
        WORK.mkdir(parents=True, exist_ok=True)
        (WORK / 'prompt.md').write_text('Is it good?', encoding='utf-8')
        (WORK / 'a.png').write_bytes(b'x')

    def tearDown(self):
        for f in WORK.iterdir():
            f.unlink()
        WORK.rmdir()

    def run_panel(self, *argv, reply=(0, '{"pass": true, "differences": []}', '')):
        done = subprocess.CompletedProcess([], *reply)
        with mock.patch.object(mp.subprocess, 'run', return_value=done) as cli, mock.patch.object(mp, 'env', side_effect=AssertionError('router')), \
                mock.patch.object(sys, 'argv', ['model_panel.py', str(WORK / 'prompt.md'), str(WORK), *argv]):
            mp.main()
        return cli, json.loads((WORK / '_status.json').read_text(encoding='utf-8'))

    def test_claude_models_never_touch_the_router_and_only_read(self):
        cli, status = self.run_panel('claude-fable-5-2', 'claude-opus-5-6', '--img', str(WORK / 'a.png'))
        self.assertEqual({m: s['status'] for m, s in status.items()}, {'claude-fable-5-2': 'ok', 'claude-opus-5-6': 'ok'})
        command, given = cli.call_args[0][0], cli.call_args[1]['input']
        self.assertEqual(command[command.index('--tools') + 1], 'Read')
        self.assertIn('--safe-mode', command)
        self.assertLess(given.index('1. ' + (WORK / 'a.png').resolve().as_posix()), given.index('Is it good?'))
        self.assertEqual((WORK / 'claude-fable-5-2.md').read_text(encoding='utf-8'), '{"pass": true, "differences": []}')

    def test_a_relative_output_folder_reaches_the_command_line_as_a_full_path(self):
        done = subprocess.CompletedProcess([], 0, 'fine', '')
        with mock.patch.object(mp.subprocess, 'run', return_value=done) as cli, \
                mock.patch.object(sys, 'argv', ['model_panel.py', str(WORK / 'prompt.md'), os.path.relpath(WORK), 'claude-fable-5-2']):
            mp.main()
        command = cli.call_args[0][0]
        self.assertEqual(Path(command[command.index('--system-prompt-file') + 1]), WORK / '_claude-system.md')

    def test_a_refused_call_is_a_failure_with_its_reason(self):
        _, status = self.run_panel('claude-fable-5-2', reply=(1, '', 'not logged in'))
        self.assertEqual(status['claude-fable-5-2']['status'], 'failed')
        self.assertIn('not logged in', (WORK / 'claude-fable-5-2.md').read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
