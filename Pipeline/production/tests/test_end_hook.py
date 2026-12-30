"""python -m unittest discover -s Pipeline/production/tests -p test_end_hook.py"""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE)]
import end_hook as E  # noqa: E402

ENDS = 'End of this order: Final/ holds the saddle with its levels, the catalogue says finished.\n'


def order(prompt, name='horse-saddle-1', kind='producer'):
    return {'subagent_type': kind, 'name': name, 'prompt': prompt}


class AnOrderHasAnEnd(unittest.TestCase):
    def test_a_maker_without_an_end_does_not_start(self):
        self.assertIn('End of this order', E.reason(order('Make the saddle better.')))

    def test_an_empty_end_is_no_end(self):
        self.assertIsNotNone(E.reason(order('End of this order: good')))

    def test_with_an_end_it_starts(self):
        self.assertIsNone(E.reason(order(ENDS)))
        self.assertIsNone(E.reason(order('- **End of this order:** the row says finished and the owner was told.')))

    def test_the_end_may_stand_in_the_brief(self):
        with tempfile.TemporaryDirectory(dir=HERE / 'tests') as d:
            brief = Path(d) / 'briefs' / 'saddle.md'
            brief.parent.mkdir()
            brief.write_text('# saddle\n' + ENDS, encoding='utf8')
            self.assertIsNone(E.reason(order(f'Do the brief {brief.as_posix()}. Work from there.')))
            self.assertIsNone(E.reason(order('Do the brief briefs/saddle.md.'), root=d))
            brief.write_text('# saddle\nmore rounds', encoding='utf8')
            self.assertIsNotNone(E.reason(order(f'Do the brief {brief.as_posix()}.')))

    def test_a_rule_file_that_speaks_of_the_end_is_no_brief(self):
        self.assertIsNotNone(E.reason(order('Read Docs/Rules/Working.md and go on with the saddle.')))

    def test_the_fourth_agent_of_a_piece_says_why(self):
        self.assertIsNone(E.reason(order(ENDS, 'horse-saddle-3')))
        self.assertIn('number 30', E.reason(order(ENDS, 'kirin-hair-30')))
        self.assertIsNone(E.reason(order(ENDS + 'Named by the owner: "ta muito claro comparado a pintura"', 'kirin-hair-30')))
        self.assertIsNone(E.reason(order(ENDS + '**Seen at game framing:** the strap goes through the neck.', 'horse-saddle-4')))

    def test_who_looks_or_searches_needs_no_end(self):
        for kind in ('art-critic', 'Explore', 'routine', 'web-fetch', None):
            self.assertIsNone(E.reason(order('Look at the saddle.', 'look-9', kind)))

    def test_as_the_hook_is_called(self):
        def run(text):
            return subprocess.run([sys.executable, str(HERE / 'end_hook.py')], input=text.encode('utf8'), capture_output=True, timeout=20).stdout.decode()
        out = json.loads(run(json.dumps({'tool_name': 'Agent', 'tool_input': order('Make it better.')})))
        self.assertEqual(out['hookSpecificOutput']['permissionDecision'], 'deny')
        self.assertEqual(run(json.dumps({'tool_name': 'Agent', 'tool_input': order(ENDS)})), '')
        self.assertEqual(run(json.dumps({'tool_name': 'Bash', 'tool_input': {'command': 'ls'}})), '')
        self.assertEqual(run('no json'), '')


if __name__ == '__main__':
    unittest.main()
