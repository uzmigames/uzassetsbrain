"""Launch timeout tests; no real Codex session or production state is created."""
import argparse
import contextlib
from datetime import datetime, timedelta, timezone
import io
from pathlib import Path
import subprocess
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import MagicMock, patch

from Pipeline.mcp import codex_run


class TimeoutTests(unittest.TestCase):
    def test_timeout_configuration_rejects_nonfinite_zero_negative_and_over_cap(self):
        for value in ('nan', 'inf', '-inf', '0', '-1', '180.1', 'invalid'):
            with self.subTest(value=value), self.assertRaises(argparse.ArgumentTypeError):
                codex_run.timeout_minutes(value)
        self.assertEqual(codex_run.timeout_minutes('180'), 180)
        self.assertEqual(codex_run.timeout_minutes('0.5'), 0.5)

    def test_model_override_is_optional_and_leaves_the_default_command_unchanged(self):
        default = codex_run.command([], False)
        self.assertFalse([a for a in default if a.startswith('model')])
        cmd = codex_run.command([], False, model='kimi/kimi-k3', effort='high')
        self.assertIn('model="kimi/kimi-k3"', cmd)
        self.assertIn('model_reasoning_effort="high"', cmd)
        self.assertEqual(cmd[-1], '-')

    def test_production_deadline_clamps_launch_limit(self):
        near = datetime.now(timezone.utc) + timedelta(minutes=4)
        self.assertEqual(codex_run.launch_deadline(30, near.isoformat()), near)
        far = datetime.now(timezone.utc) + timedelta(hours=2)
        self.assertLess(codex_run.launch_deadline(30, far.isoformat()), far)

    def test_timeout_kills_only_launched_tree_and_returns_124(self):
        proc = MagicMock()
        proc.communicate.side_effect = subprocess.TimeoutExpired('codex', 12)
        with patch.object(codex_run.subprocess, 'Popen', return_value=proc) as launch, \
             patch.object(codex_run, 'kill_tree') as kill:
            result = codex_run.run_session(['codex'], input=b'task', stdout=io.BytesIO(),
                                           stderr=subprocess.STDOUT, cwd=Path('.'), timeout=12)
        self.assertEqual(result.returncode, 124)
        proc.communicate.assert_called_once_with(input=b'task', timeout=12)
        kill.assert_called_once_with(proc)
        self.assertEqual(launch.call_args.kwargs['start_new_session'], codex_run.os.name != 'nt')
        proc.stdin.close.assert_called_once()

    def test_success_does_not_kill_process(self):
        proc = MagicMock(returncode=0)
        with patch.object(codex_run.subprocess, 'Popen', return_value=proc), \
             patch.object(codex_run, 'kill_tree') as kill:
            result = codex_run.run_session(['codex'], input=b'task', stdout=io.BytesIO(),
                                           stderr=subprocess.STDOUT, cwd=Path('.'), timeout=12)
        self.assertEqual(result.returncode, 0)
        kill.assert_not_called()

    def test_interruption_also_cleans_launched_tree(self):
        proc = MagicMock()
        proc.communicate.side_effect = KeyboardInterrupt
        with patch.object(codex_run.subprocess, 'Popen', return_value=proc), \
             patch.object(codex_run, 'kill_tree') as kill, self.assertRaises(KeyboardInterrupt):
            codex_run.run_session(['codex'], input=b'task', stdout=io.BytesIO(),
                                   stderr=subprocess.STDOUT, cwd=Path('.'), timeout=12)
        kill.assert_called_once_with(proc)

    def test_legacy_default_is_bounded_and_reports_timeout_in_prompt_and_log(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            prompt = root / 'task.md'
            prompt.write_text('Scoped task', encoding='utf8')
            with patch.object(codex_run, 'ROOT', root), \
                 patch.object(codex_run, 'load_directives', return_value=('Rules', {})), \
                 patch.object(codex_run, 'locate', return_value=('legacy', None)), \
                 patch.object(codex_run, 'run_session', return_value=SimpleNamespace(returncode=124)) as launch, \
                 contextlib.redirect_stdout(io.StringIO()) as output:
                result = codex_run.main(['--scope', str(root), '--prompt', str(prompt)])
            self.assertEqual(result, 124)
            self.assertGreater(launch.call_args.kwargs['timeout'], 0)
            self.assertLessEqual(launch.call_args.kwargs['timeout'], 1800)
            sent = launch.call_args.kwargs['input'].decode()
            self.assertIn('LAUNCH TIMEBOX', sent)
            self.assertIn('Never restart', sent)
            self.assertIn('STOP: launch timed out', next(root.glob('log-*.txt')).read_text())
            self.assertIn('"timed_out": true', output.getvalue())

    def test_production_launch_uses_remaining_stage_deadline(self):
        import run as production
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            attempt = root / 'attempt'
            attempt.mkdir()
            prompt = root / 'task.md'
            prompt.write_text('Task', encoding='utf8')
            stage_deadline = datetime.now(timezone.utc) + timedelta(seconds=90)
            prod = MagicMock()
            prod.attempt_dir.return_value = attempt
            prod.open_lane.return_value = ('Body', 'low_uv', {'attempt': 1})
            prod.state.return_value = {'deadline': stage_deadline.isoformat()}
            with patch.object(codex_run, 'ROOT', root), \
                 patch.object(codex_run, 'load_directives', return_value=('Rules', {})), \
                 patch.object(codex_run, 'locate', return_value=('production', root / 'Project/production.json')), \
                 patch.object(production, 'Production', return_value=prod), \
                 patch.object(codex_run, 'run_session', return_value=SimpleNamespace(returncode=0)) as launch, \
                 contextlib.redirect_stdout(io.StringIO()):
                result = codex_run.main(['--scope', str(attempt), '--prompt', str(prompt),
                                        '--piece', 'Body', '--stage', 'low_uv'])
            self.assertEqual(result, 0)
            self.assertGreater(launch.call_args.kwargs['timeout'], 0)
            self.assertLessEqual(launch.call_args.kwargs['timeout'], 90)
            self.assertIn(stage_deadline.isoformat(), launch.call_args.kwargs['input'].decode())
            prod.reserve_codex.assert_called_once_with('Body', 'low_uv')


if __name__ == '__main__':
    unittest.main()
