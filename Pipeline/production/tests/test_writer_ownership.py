import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import run
import writer_ownership as own


class OwnershipTests(unittest.TestCase):
    def setUp(self):
        scratch = Path(__file__).resolve().parents[3] / '_tmp'
        self.tmp = tempfile.TemporaryDirectory(dir=scratch)
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.creature = self.root / 'Creature'
        (self.creature / 'Project').mkdir(parents=True)

    def test_modes_nesting_marker_and_move(self):
        with own.lease(self.creature, self.root):
            with own.lease(self.creature, self.root):
                pass
            with self.assertRaises(own.OwnershipBlocked):
                with own.lease(self.creature, self.root, exclusive=True):
                    pass
        with own.lease(self.creature, self.root, exclusive=True):
            (self.creature / 'Project').rename(self.creature / 'Archive')
        (self.creature / 'Project').mkdir()
        marker = self.creature / 'Project/production.writer.json'
        for contents in ('', '{broken', '{"schema":"production-writer-v1"}'):
            marker.write_text(contents)
            with self.assertRaises(own.OwnershipBlocked):
                with own.lease(self.creature, self.root):
                    self.fail('entered native project')

    def test_refusal_precedes_init_restart_and_method_effects(self):
        marker = self.creature / 'Project/production.writer.json'
        marker.write_text('{broken')
        with patch.object(run, 'ROOT', self.root):
            for fn, args in ((run.init, (self.creature, 'missing', [], [])),
                             (run.restart, (self.creature, 'quote'))):
                with self.assertRaises(run.Blocked):
                    fn(*args)
            p = object.__new__(run.Production)
            p.creature = self.creature
            for method in ('open_next', 'review', 'set_aside_orphan', 'verify'):
                with self.assertRaises(run.Blocked):
                    getattr(p, method)()
            for fn in (run.resume_block.register, run.shared_equipment.register,
                       run.reconstruction.resume, run.equipment_scope.extend):
                with self.assertRaises(run.Blocked):
                    fn(p)
        self.assertEqual(list((self.creature / 'Project').iterdir()), [marker])

    def test_containment(self):
        with self.assertRaises(own.OwnershipBlocked):
            with own.lease(self.root.parent, self.root):
                pass

    def test_hardlinked_lease_refused(self):
        target = self.root / 'other'
        target.touch()
        os.link(target, self.creature / '.production-ownership.lock')
        with self.assertRaises(own.OwnershipBlocked):
            with own.lease(self.creature, self.root):
                pass

    def test_timeout_preserves_output(self):
        with self.assertRaises(subprocess.TimeoutExpired) as caught:
            own.run([sys.executable, '-c', 'import time; print("evidence",flush=True); time.sleep(30)'],
                    capture_output=True, text=True, timeout=.5)
        self.assertIn('evidence', caught.exception.stdout)

    def test_captured_helper_import_still_guarded(self):
        (self.creature / 'Project/production.writer.json').write_text('malformed')
        code = f'''
from Pipeline.production.equipment_scope import extend
from Pipeline.production import run
p = object.__new__(run.Production)
p.creature = __import__('pathlib').Path({str(self.creature)!r})
try:
    extend(p)
except run.Blocked:
    print('BLOCKED')
else:
    raise AssertionError('captured API bypassed ownership')
'''
        proc = self.launch(code)
        stdout, stderr = proc.communicate(timeout=10)
        self.assertEqual(proc.returncode, 0, stderr)
        self.assertEqual(stdout.strip(), 'BLOCKED')

    def launch(self, script):
        code = 'import sys; sys.path.insert(0, ' + repr(str(Path(own.__file__).parent)) + '); ' + script
        proc = subprocess.Popen([sys.executable, '-c', code], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        def cleanup():
            if proc.poll() is None:
                proc.kill(); proc.wait()
            proc.stdout.close(); proc.stderr.close()
        self.addCleanup(cleanup)
        return proc

    def test_parallel_readers_and_crash(self):
        script = f'import writer_ownership as w,time; ctx=w.lease({str(self.creature)!r},{str(self.root)!r}); ctx.__enter__(); print("READY",flush=True); time.sleep(30)'
        proc = self.launch(script)
        self.assertEqual(proc.stdout.readline().strip(), 'READY')
        with own.lease(self.creature, self.root):
            pass
        with self.assertRaises(own.OwnershipBlocked):
            with own.lease(self.creature, self.root, exclusive=True):
                pass
        proc.kill(); proc.wait()
        with own.lease(self.creature, self.root, exclusive=True):
            pass

    @unittest.skipUnless(os.name == 'nt', 'Windows kill-on-close job lifecycle')
    def test_launcher_death_kills_mutating_child(self):
        ready, late = self.root / 'ready', self.root / 'late'
        child = f'import pathlib,time; pathlib.Path({str(ready)!r}).touch(); time.sleep(2); pathlib.Path({str(late)!r}).touch(); time.sleep(20)'
        launcher = self.launch(f'import writer_ownership as w,time; p=w.ProtectedPopen([sys.executable,"-c",{child!r}]); time.sleep(30)')
        deadline = time.monotonic() + 10
        while not ready.exists() and launcher.poll() is None and time.monotonic() < deadline:
            time.sleep(.02)
        self.assertTrue(ready.exists(), launcher.stderr.read() if launcher.poll() is not None else 'child not ready')
        launcher.kill(); launcher.wait()
        time.sleep(2.2)
        self.assertFalse(late.exists(), 'orphan child mutated after launcher death')


if __name__ == '__main__':
    unittest.main()
