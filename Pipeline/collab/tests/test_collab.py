"""The lock and the messages between sessions."""
import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import collab  # noqa: E402


class Collab(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home = mock.patch.object(collab, 'HOME', Path(folder.name) / '.collab')
        home.start()
        self.addCleanup(home.stop)

    def call(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = collab.main(list(argv))
        answer = json.loads(out.getvalue())
        self.assertEqual(code == 0, answer['ok'])
        return answer

    def test_a_fresh_folder_needs_no_preparation(self):
        self.assertEqual(self.call('lock', 'status')['result'], [])
        self.assertEqual(self.call('inbox', '--for', 'claude/a')['result'], [])

    def test_only_one_holds_it_and_the_other_reads_who(self):
        mine = self.call('lock', 'acquire', '--resource', 'Unreal', '--owner', 'Claude/a', '--task', 'rig check')['result']
        refused = self.call('lock', 'acquire', '--resource', 'unreal', '--owner', 'claude/b')
        self.assertIn('claude/a', refused['error'])
        self.assertIn('rig check', refused['error'])
        self.assertEqual([h['owner'] for h in self.call('lock', 'status')['result']], ['claude/a'])
        self.assertNotIn('token', self.call('lock', 'status', '--resource', 'unreal')['result'][0])
        self.assertFalse(self.call('lock', 'release', '--resource', 'unreal', '--token', 'wrong')['ok'])
        self.assertTrue(self.call('lock', 'release', '--resource', 'unreal', '--token', mine['token'])['ok'])
        self.assertTrue(self.call('lock', 'acquire', '--resource', 'unreal', '--owner', 'claude/b')['ok'])

    def test_the_lock_of_a_program_ends_with_it(self):
        child = subprocess.Popen([sys.executable, '-c', 'input()'], stdin=subprocess.PIPE)
        try:
            collab.acquire('unreal', 'claude/a', pid=child.pid)
            with self.assertRaises(collab.Refused):
                collab.acquire('unreal', 'claude/b')
        finally:
            child.communicate(b'\n')
        self.assertEqual(collab.acquire('unreal', 'claude/b')['owner'], 'claude/b')

    def test_another_process_with_the_same_number_does_not_keep_it(self):
        collab.acquire('unreal', 'claude/a', pid=os.getpid())
        with mock.patch.object(collab, 'born', lambda pid: 'later'):
            self.assertEqual(collab.status('unreal'), [])

    def test_a_lock_taken_by_hand_ends_after_its_time(self):
        collab.acquire('unreal', 'claude/a', minutes=0)
        self.assertEqual(collab.acquire('unreal', 'claude/b')['owner'], 'claude/b')

    def test_of_many_at_once_one_gets_it(self):
        got = []

        def one(i):
            try:
                got.append(collab.acquire('unreal', f'claude/{i}')['owner'])
            except collab.Refused:
                pass
        threads = [threading.Thread(target=one, args=(i,)) for i in range(8)]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(len(got), 1)

    def test_a_message_is_new_once_and_never_for_its_sender(self):
        self.call('say', '--from', 'claude/a', '--to', 'all', 'the rig is ready')
        self.call('say', '--from', 'claude/a', '--to', 'claude/b', 'only for you')
        self.assertEqual(self.call('inbox', '--for', 'claude/a')['result'], [])
        self.assertEqual(len(self.call('inbox', '--for', 'claude/b', '--keep')['result']), 2)
        self.assertEqual([m['text'] for m in self.call('inbox', '--for', 'claude/b')['result']], ['the rig is ready', 'only for you'])
        self.assertEqual(self.call('inbox', '--for', 'claude/b')['result'], [])
        self.assertEqual(len(self.call('inbox', '--for', 'codex/c')['result']), 1)

    def test_names_cannot_leave_the_folder(self):
        for name in ('../x', '', 'a b', '/x'):
            self.assertFalse(self.call('lock', 'acquire', '--resource', name or ' ', '--owner', 'claude/a')['ok'], name)


if __name__ == '__main__':
    unittest.main()
