"""python -m unittest discover -s Pipeline/knowledge/tests      without the model and without a network: a small stand-in makes the vectors, a folder plays the release"""
import json
import os
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import knowledge as K
import server as S

SCRATCH = K.ROOT / '_tmp/knowledge-test'
CARD = '<!-- LESSON_JSON_BEGIN\n%s\nLESSON_JSON_END -->\n# %s\n\n%s\n'


def write(place, text):
    path = SCRATCH / 'clone' / place
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding='utf-8')


def card(name, title, body, status='active'):
    write(f'Docs/Lessons/{name}.md', CARD % (json.dumps({'id': name, 'title': title, 'stages': ['bake'], 'status': status}), title, body))


class Stand:
    """Two directions: what speaks of wool, and everything else."""
    def __init__(self):
        self.asked = 0

    def __call__(self, texts, kind):
        import numpy
        self.asked += len(texts)
        return numpy.array([[1, 0] if 'wool' in t or 'ovelha' in t else [0, 1] for t in texts], 'float32')


class Scratch(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(SCRATCH, ignore_errors=True)
        self.db = SCRATCH / 'release/brain.db'
        card('bake-dark-seam', 'A dark seam after the bake', '**Symptom.** A line along the leg.\n\n**Cause.** The padding was too small.')
        card('hair-wool', 'The wool looks like noodles', 'Curls need a core.')
        card('old-one', 'A dark seam, the old belief', 'Wrong.', status='superseded')
        write('Docs/Lessons/README.md', '# Lessons\n\n```\n' + CARD % ('{"id": "example", "title": "x", "status": "active"}', 'x', 'y') + '```\n')
        write('Docs/Bake-Guide.md', '# Bake\n\nFirst words.\n\n## The seam (short)\n\nA dark seam needs padding.\n\n```\n## not a heading\n```\n\n## Long\n\n### One\n\n' + 'a ' * 4000 + '\n\n### Two\n\nEnd.\n')
        write('Docs/Gates/bake.md', '# Checks: bake\n\nLook at the dark seam.\n')
        write('.claude/skills/bake/SKILL.md', '---\nname: bake\n---\n# How to bake\n\n## Seam\n\nPad it.\n')

    def tearDown(self):
        shutil.rmtree(SCRATCH, ignore_errors=True)

    def build(self, embed=None):
        return K.build(self.db, SCRATCH / 'clone', embed)


class KnowledgeTest(Scratch):
    def test_the_readme_and_overturned_cards_stay_out(self):
        self.assertEqual(self.build()['lesson'], 2)

    def test_documents_are_divided_at_their_headings_and_not_in_code(self):
        self.build()
        self.assertEqual([i for _, i, _ in K.Knowledge(self.db).contents()],
                         ['bake-guide', 'bake-guide/the-seam', 'bake-guide/long', 'bake-guide/long-one', 'bake-guide/long-two', 'skill-bake', 'skill-bake/seam', 'checks-bake'])

    def test_words_alone_answer_without_a_model(self):
        self.build()
        know = K.Knowledge(self.db)
        self.assertEqual(know.search('dark seams'), ['bake-dark-seam'])
        self.assertIn('bake-guide/the-seam', know.search('dark seams', lessons=False))
        self.assertNotIn('checks-bake', know.search('dark seams', lessons=False))
        self.assertIn('padding', know.read('bake-dark-seam'))
        self.assertIsNone(know.read('nothing'))
        self.assertEqual(know.search('" OR ( * a'), [])

    def test_sense_finds_what_shares_no_word(self):
        stand = Stand()
        self.build(stand)
        self.assertEqual(K.Knowledge(self.db, stand).search('ovelha estranha')[0], 'hair-wool')

    def test_only_changed_text_is_embedded_again(self):
        stand = Stand()
        self.build(stand)
        card('bake-dark-seam', 'A dark seam after the bake', 'The padding was one texel.')
        self.assertEqual(self.build(stand)['new vectors'], 1)
        self.assertEqual(self.build()['without vector'], 0)

    def test_in_a_clone_the_file_follows_its_sources(self):
        clone = SCRATCH / 'clone'
        K.follow(self.db, clone)
        first = self.db.stat().st_mtime_ns
        K.follow(self.db, clone)
        self.assertEqual(self.db.stat().st_mtime_ns, first)
        card('rig-new', 'A new lesson of the rig', 'Text.')
        os.utime(clone / 'Docs/Lessons/rig-new.md', (first / 1e9 + 5, first / 1e9 + 5))
        K.follow(self.db, clone)
        self.assertEqual(K.Knowledge(self.db).search('new rig lesson')[0], 'rig-new')

    def test_every_question_names_a_lesson_that_exists(self):
        ids = {c['id'] for c in K.cards()}
        questions = json.loads(K.QUESTIONS.read_text(encoding='utf-8'))
        self.assertEqual([q['id'] for q in questions if q['id'] not in ids or not all(q.get(w) for w in ('en', 'pt', 'asked'))], [])

    def test_no_two_pages_of_this_repository_share_an_id(self):
        ids = [p['id'] for p in K.pages()]
        self.assertEqual(sorted(ids), sorted(set(ids)))


class ServerTest(Scratch):
    """The server as a plugin runs it, with a folder in place of the release."""

    def talk(self, *calls):
        lines = [{'method': 'initialize', 'params': {'protocolVersion': '2025-06-18'}}, {'method': 'tools/list'}] + [{'method': 'tools/call', 'params': {'name': n, 'arguments': a}} for n, a in calls]
        text = '{"jsonrpc":"2.0","method":"notifications/initialized"}\n' + ''.join(json.dumps({'jsonrpc': '2.0', 'id': i, **m}) + '\n' for i, m in enumerate(lines))
        env = {**os.environ, 'UZ_KNOWLEDGE_HOME': str(SCRATCH / 'home'), 'UZ_KNOWLEDGE_FROM': (SCRATCH / 'release').as_uri() + '/'}
        done = subprocess.run([sys.executable, str(HERE / 'server.py')], input=text.encode(), capture_output=True, env=env, timeout=60)
        replies = [json.loads(line) for line in done.stdout.decode('utf-8').splitlines()]
        self.assertEqual([r['id'] for r in replies], list(range(len(lines))), done.stderr.decode('utf-8', 'replace'))
        return [r['result'] for r in replies][2:]

    def test_it_fetches_searches_and_reads(self):
        self.build()
        found, page, one, contents, wrong = self.talk(('search', {'query': 'dark seam'}), ('read', {'ids': ['bake-dark-seam', 'none']}), ('read', {'ids': 'lesson hair-wool'}), ('contents', {}), ('search', {}))
        self.assertTrue(found['content'][0]['text'].startswith('lesson bake-dark-seam: '))
        self.assertIn('| seen: A line along the leg.\n', found['content'][0]['text'])
        self.assertIn('too small', page['content'][0]['text'])
        self.assertIn('no such page', page['content'][0]['text'])
        self.assertIn('Curls', one['content'][0]['text'])
        self.assertIn('checks-bake', contents['content'][0]['text'])
        self.assertTrue(wrong['isError'])

    def test_a_newer_release_is_taken_after_a_day_and_a_damaged_one_is_not(self):
        home = SCRATCH / 'home/brain.db'

        def start():
            store = S.Store()
            store.thread.join(30)
            return store.know.read('bake-dark-seam')

        with mock.patch.multiple(K, DB=home, MODEL=SCRATCH / 'none'), mock.patch.multiple(S, PLUGIN=True, FROM=self.db.parent.as_uri() + '/'):
            self.build()
            self.assertIn('too small', start())
            card('bake-dark-seam', 'A dark seam after the bake', 'The padding was one texel.')
            self.build()
            self.assertIn('too small', start())
            os.utime(home.with_suffix('.json'), (0, 0))
            self.assertIn('one texel', start())
            card('bake-dark-seam', 'A dark seam after the bake', 'Another text.')
            self.build()
            self.db.write_bytes(self.db.read_bytes()[:-1])
            os.utime(home.with_suffix('.json'), (0, 0))
            self.assertIn('one texel', start())
        self.assertEqual(sorted(x.name for x in home.parent.iterdir()), ['brain.db', 'brain.json'])

    def test_without_a_network_it_says_so(self):
        self.assertTrue(self.talk(('search', {'query': 'dark seam'}))[0]['isError'])


if __name__ == '__main__':
    unittest.main()
